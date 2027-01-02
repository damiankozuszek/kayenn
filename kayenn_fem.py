"""KAYENN FEM – the calculation core of the module „Obliczenia” (no Qt here).

Units everywhere inside: metre, kN, kPa (= kN/m²), radian. Materials: E, G in kPa, weight γ in kN/m³.

Parts of this file:
  elements   – the axes; the stiffness and the forces are in Rust (mesher/src/elem.rs): a 3D beam (Timoshenko, eccentric
               axis), a flat shell triangle (DKT bending + Allman membrane with drilling rotations), a flat shell
               quadrilateral (MITC4 bending / shear + QM6 membrane), a quadratic tetrahedron (TET10)
  materials  – from the material database of the program (kayenn_mats: families, soils, steel profiles)
  sections   – parametric bar sections and steel profiles (A, I, J, shear areas)
  import     – the AutoCAD drawing (DXF; DWG through ODA File Converter or AutoCAD) → bars, plates, solids, points
  mesh       – the KAYENN mesher (Rust, kayenn_mesh): one conforming mesh of bars, plates and solids
  solve      – the model, supports, load cases for the solver in Rust (mesher/src/fem.rs), one factorisation for all cases
  results    – displacements, reactions, bar forces along the bars, shell forces, solid stresses, nodal averages
"""

import contextlib
import copy
import hashlib
import json
import math
import os
import pickle
import queue
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import kayenn_mats as mats

# ----------------------------------------------------------------------------------------------------------------
# elements
# ----------------------------------------------------------------------------------------------------------------


def frame_axes(a, b, angle=0.0, vertical_tol=1e-6):
    """Local axes of a bar a→b (rows x, y, z). x – along the bar; z – „up” (positive global Z component), y = z × x
    makes the right-handed set (for a horizontal bar along global X: y = global Y, z = global Z). A vertical bar:
    z – global X turned… i.e. y = global Y, z = x × y. angle – the turn of y, z about x [rad]."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    x = b - a
    L = np.linalg.norm(x)
    x = x / L
    if math.hypot(x[0], x[1]) < vertical_tol:          # vertical
        y = np.array([0.0, 1.0, 0.0])
        z = np.cross(x, y)
    else:
        y = np.cross((0.0, 0.0, 1.0), x)
        y /= np.linalg.norm(y)
        z = np.cross(x, y)
    if angle:
        c, s = math.cos(angle), math.sin(angle)
        y, z = c * y + s * z, -s * y + c * z
    return np.array([x, y, z]), L


def shell_axes(P):
    """Local axes (rows e1, e2, e3) and the centre of a flat shell element from its corner points (n×3). e3 – the
    normal (the mean plane for a warped quad), e1 – along the projection of global X on the plane (global Y when
    the plane is perpendicular to X): the directions of the results do not depend on the node order."""
    P = np.asarray(P, float)
    c = P.mean(axis=0)
    if len(P) == 3:
        n = np.cross(P[1] - P[0], P[2] - P[0])
    else:
        n = np.cross(P[2] - P[0], P[3] - P[1])
    n /= np.linalg.norm(n)
    ref = np.array([1.0, 0.0, 0.0])
    if abs(n[0]) > 0.95:
        ref = np.array([0.0, 1.0, 0.0])
    e1 = ref - n * (ref @ n)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    return np.array([e1, e2, n]), c


# --- solids: TET10 (corners 0–3, mids 4:01, 5:12, 6:20, 7:03, 8:23, 9:13)
TET10_EDGES = ((0, 1), (1, 2), (2, 0), (0, 3), (2, 3), (1, 3))


TRI6_LGP = np.array([(2 / 3, 1 / 6, 1 / 6), (1 / 6, 2 / 3, 1 / 6), (1 / 6, 1 / 6, 2 / 3)])


def tri6_weights(P):
    """∫ N dA of 6-node triangles (n×6×3: the corners, the midside nodes of the edges 0–1, 1–2, 2–0) – n×6."""
    out = np.zeros(P.shape[:2])
    for a, b, c in TRI6_LGP:
        N = np.array([a * (2 * a - 1), b * (2 * b - 1), c * (2 * c - 1), 4 * a * b, 4 * b * c, 4 * c * a])
        # the derivatives over b and c (a = 1 − b − c)
        db = np.array([1 - 4 * a, 4 * b - 1, 0, 4 * (a - b), 4 * c, -4 * c])
        dc = np.array([1 - 4 * a, 0, 4 * c - 1, -4 * b, 4 * b, 4 * (a - c)])
        J = np.linalg.norm(np.cross(np.einsum("k,nkx->nx", db, P), np.einsum("k,nkx->nx", dc, P)), axis=1)
        out += J[:, None] * N / 6
    return out


def von_mises(s):
    s = np.asarray(s)
    sx, sy, sz, txy, tyz, tzx = s[..., 0], s[..., 1], s[..., 2], s[..., 3], s[..., 4], s[..., 5]
    return np.sqrt(0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2) + 3 * (txy ** 2 + tyz ** 2 + tzx ** 2))


# ----------------------------------------------------------------------------------------------------------------
# analysis: the finite element model (nodes + elements + supports + load cases) and its solution
# ----------------------------------------------------------------------------------------------------------------
# The numbers are computed in Rust (kayenn_mesh.Model – mesher/src: elem.rs the elements, fem.rs the assembly, the
# solution, the forces, nl.rs the nonlinear bars, crack.rs the cracking, buck.rs the buckling; faer – the sparse
# Cholesky factorisation). Here: the description of the model, the loads of the cases and the meaning of the results.

MECH_NL, LOST_NL = "mechanizm", "część konstrukcji odpadła"   # (the collapses of nl.rs)
FREE_NAMES = ("przesuw X", "przesuw Y", "przesuw Z", "obrót wokół osi X", "obrót wokół osi Y", "obrót wokół osi Z")
VARIABLE = "model jest geometrycznie zmienny (za mało podpór lub nie połączone elementy)"
NO_NODE = 0xFFFFFFFF


@contextlib.contextmanager
def _rust():
    """The errors of the Rust module as FemError."""
    try:
        yield
    except ArithmeticError as e:                     # the stiffness is not positive definite – a mechanism
        raise FemError(VARIABLE) from e
    except RuntimeError as e:
        raise FemError(str(e)) from e


def _b(a, t=np.float64):
    return np.ascontiguousarray(a, t).tobytes()


def _a(b, *shape, t=np.float64):
    return np.frombuffer(b, t).reshape(shape)


class FemError(Exception):
    """A problem of the model the user must fix (the message is Polish – shown in the interface)."""


class LoadCase:
    """One load case: gravity factor (self weight of every element with γ > 0, downward), nodal forces
    {node: [Fx Fy Fz Mx My Mz]}, uniform bar loads [(beam index, (qx, qy, qz) global kN/m)], shell surface loads
    [(shell index, (px, py, pz) global kN/m²)]."""

    def __init__(self, name="", gravity=0.0):
        self.name = name
        self.gravity = gravity
        self.nodal = {}
        self.beam_q = []
        self.beam_lin = []                           # (bar, q at its start, q at its end) – global, kN/m
        self.shell_q = []
        self.temp = {}                               # element → (ΔT, the difference of its faces)
        self.heat = self.water = None                # the temperatures of the flow of heat (True, a time [h]), the pressure of the flow of water
        self.nodal_water = None                      # nn×6 – the forces of the flowing water
        self.warm = None                             # the free strains: bars ×3, shells ×2, solids ×10 (kayenn_field.free_strain)
        self.src = None                              # the element whose load is being given
        self.of = {}                                 # element → {node: its forces} (the stages of construction)
        self.part = False                            # a part of a case – an arrangement of an imposed load (kayenn_pattern)
        self.points = {}                             # (the element, the node) → its concentrated force (they are in nodal, too)

    def add_point(self, node, F):
        """A concentrated force (add_force – also the nodal forces of loads on lines and areas)."""
        v = self.points.setdefault((self.src, int(node)), np.zeros(6))
        v[:len(F)] += F
        self.add_force(node, F)

    def add_force(self, node, F):
        for d in (self.nodal, self.of.setdefault(self.src, {})):
            v = d.setdefault(int(node), np.zeros(6))
            v[:len(F)] += F


def bar_forces(f, q, s, t=None, L=None):
    """FeModel.beam_forces of many results at once: f – their end forces (n×12), q – the loads (n×3), s [m] – one place or one per row: {force: n values}.
    t – the line loads from the plate (n×12, FeModel.line_loads) of bars of the lengths L."""
    c = -f[:, :3] - q * np.reshape(s, (-1, 1))
    out = dict(N=c[:, 0], Vy=-c[:, 1], Vz=-c[:, 2], T=-f[:, 3], My=f[:, 4] + s * f[:, 2] + s * s * q[:, 2] / 2, Mz=-f[:, 5] + s * f[:, 1] + s * s * q[:, 1] / 2)
    if t is None:
        return out
    # what the line load t1 → t2 changes against its nodal forces: a force – zero on the mean of the element, the moment of a force across the
    # bar – zero at both ends (the solution of the mesh is exact there)
    a, b, s, L = t[:, :6], t[:, 6:], np.reshape(s, (-1, 1)), np.reshape(L, (-1, 1))
    g = L * (2 * a + b) / 6 - a * s - (b - a) * s * s / (2 * L)
    h = L * (2 * a + b) / 6 * s - a * s * s / 2 - (b - a) * s ** 3 / (6 * L)
    for k, v in (("N", g[:, 0]), ("Vy", -g[:, 1]), ("Vz", -g[:, 2]), ("T", g[:, 3]), ("My", -g[:, 4] - h[:, 2]), ("Mz", g[:, 5] - h[:, 1])):
        out[k] = out[k] + v
    return out


def cable_forces(N):
    """The internal forces of a cable: the axial one only. A load across it (its weight) hangs on its sag – the straight element of
    the model would show q L² / 8, a moment a cable does not have."""
    return dict(N=N, **dict.fromkeys(("Vy", "Vz", "T", "My", "Mz"), 0.0 * N))


class Results:
    """Displacements of one load case and what is derived from them (filled by FeModel.solve)."""

    def __init__(self, name, U, R):
        self.name = name
        self.U = U                                   # nn×6 global displacements / rotations
        self.R = R                                   # nn×6 reactions (0 where free)
        self.beam_end = None                         # nb×12 local end forces (forces of the nodes on the bar)
        self.shell = None                            # ns×8 nx ny nxy mx my mxy qx qy at the element centres
        self.solid = None                            # ne×10×6 stresses at the TET10 nodes


class FeModel:
    """nodes – nn×3 [m]. Elements: add_beam, add_shell (3 or 4 corners), add_tets (TET10, Gmsh node order)."""

    def __init__(self, nodes):
        self.X = np.asarray(nodes, float).reshape(-1, 3)
        self.beams = []                              # dict(n=(i, j), p=prop, R=axes, L, T=offset)
        self.shells = []                             # dict(n=tuple, p=prop)
        self.tets = np.zeros((0, 10), np.int64)
        self.tet_p = []                              # prop per tet
        self.fix = {}                                # node → 6 bools
        self.spring = {}                             # node → 6 stiffness values [kN/m, kNm/rad]
        self.rel = {}                                # bar → 12 values: −1 rigid, 0 a hinge, > 0 a spring (local axes)
        self.joints = []                             # (node a, node b, 6×6 stiffness between them) – two nodes in one place
        self.loose = []                              # (node, the own node of a bar going on through a hinge there) – joints, too
        self.sunk = []                               # bars inside solids: (bar, the layer of the solid, its unit weight) – see _sink
        self.bonds = []                              # the bonds of bars in solids: dict(bar, end, j – its joint, v – sim::Bond, …) – see _bonds
        self.touch = None                            # the contacts of parts: dict(n, p, law, …) – see _touch
        self.own = {}                                # mesh node → [(the own node of bars there, {bars})]
        self.sups = []                               # (layer, node, flags, springs) – the supports as they were given
        self.cases = []
        self.info = {}
        self.large = False                           # large displacements of the whole model
        self.pulled = set()                          # the bars tensioned in the stages of construction (the axial force alone yields)
        self._fact_m = None                         # the factorised model (Rust) of the last linear solution

    # --- elements
    def add_beam(self, i, j, p):
        """p: E, G, A, Iy, Iz, J, Asy, Asz [kPa, m², m⁴], gamma [kN/m³], angle [rad], ey, ez – offset of the axis from
        the nodes in the local y, z [m] (e.g. a rib below a slab: ez = −(h + t)/2)."""
        R, L = frame_axes(self.X[i], self.X[j], p.get("angle", 0.0))
        if L < 1e-9:
            raise FemError("pręt o zerowej długości")
        e = R.T @ np.array([0.0, p.get("ey", 0.0), p.get("ez", 0.0)])      # global offset vector
        self.beams.append(dict(n=(int(i), int(j)), p=p, R=R, L=L, e=e))
        return len(self.beams) - 1

    def add_shell(self, nodes, p):
        """p: E, nu, t [m], gamma."""
        self.shells.append(dict(n=tuple(int(k) for k in nodes), p=p))
        return len(self.shells) - 1

    def add_tets(self, conn, p):
        conn = np.asarray(conn, np.int64).reshape(-1, 10)
        self.tets = np.vstack((self.tets, conn))
        self.tet_p += [p] * len(conn)

    def support(self, node, flags=(1, 1, 1, 1, 1, 1), springs=None, layer=None):
        self.sups.append((layer, int(node), tuple(bool(v) for v in flags), springs))
        f = self.fix.setdefault(int(node), [False] * 6)
        for k in range(6):
            f[k] = f[k] or bool(flags[k])
        if springs is not None:
            s = self.spring.setdefault(int(node), np.zeros(6))
            s += np.asarray(springs, float)

    def bar_node(self, bi, n):
        """The node of the bar bi at the mesh node n (its own one – a bar with a slip in a solid)."""
        return next((k for k, bars in self.own.get(int(n), ()) if bi in bars), n)

    def joint_nodes(self, bi):
        """The nodes where a bar meets the others – also at a hinge through which it goes on (it has a node of its own there)."""
        b = self.beams[bi]
        return b.get("hn", b["n"])

    def mesh_nodes(self, bi):
        """The nodes of the mesh at the ends of a bar (its own nodes in a solid lie at the same places)."""
        b = self.beams[bi]
        return b.get("mn", b["n"])

    # --- the model in Rust
    def _model(self, held=None):
        """held – the held DOF (nn×6) instead of all the supports."""
        nn, nb = len(self.X), len(self.beams)
        bp = np.zeros((nb, 22))
        if nb:
            bp[:, :9] = [(p["E"], p["G"], p["A"], p["Iy"], p["Iz"], p["J"], p.get("Asy", 0.0), p.get("Asz", 0.0), b["L"])
                         for b in self.beams for p in (b["p"],)]
            bp[:, 9:12] = [b["e"] for b in self.beams]
            bp[:, 12:21] = np.array([b["R"] for b in self.beams]).reshape(nb, 9)
            bp[:, 21] = [b["p"].get("work", "pręt") != "pręt" for b in self.beams]     # the axial force only
        sn = [s["n"] if len(s["n"]) == 4 else (*s["n"], NO_NODE) for s in self.shells]
        sp = [(p["E"], p["nu"], p["t"], p.get("drill", 1e-2)) for s in self.shells for p in (s["p"],)]
        fix = np.zeros((nn, 6), bool)
        for n, f in self.fix.items():
            fix[n] |= np.array(f, bool)
        if held is not None:
            fix = held
        k = np.zeros((nn, 6))
        for n, v in self.spring.items():
            k[n] += v
        rel = np.full((nb if self.rel else 0, 12), -1.0)
        for b, v in self.rel.items():
            rel[b] = v
        with _rust():
            return _kayenn_mesh().Model(
                _b(self.X), _b(np.array([b["n"] for b in self.beams]).reshape(-1, 2), np.uint32), _b(bp),
                _b(np.array(sn, np.int64).reshape(-1, 4), np.uint32), _b(sp), _b(self.tets, np.uint32),
                _b([(p["E"], p["nu"]) for p in self.tet_p]), _b(fix, np.uint8), _b(k), _b(rel),
                _b(np.array([j[:2] for j in self.joints], np.int64).reshape(-1, 2), np.uint32),
                _b(np.array([j[2] for j in self.joints], float).reshape(-1, 36)),
                _b(self.touch["n"] if self.touch else [], np.uint32), _b(self.touch["p"] if self.touch else []))

    def _bar_limits(self):
        """The nonlinear bars for Rust: the behaviour, the strengths Nt, Nc, My, Mz (0 – none), yielding or failure."""
        pr = [dict(b["p"], limits=dict.fromkeys(("Nt", "Nc"), b["p"]["plast"][0] * b["p"]["A"]), fail=FAIL_MODES[1]) if i in self.pulled and b["p"].get("plast") else b["p"]
              for i, b in enumerate(self.beams)]
        lim = [[float((p.get("limits") or {}).get(k) or 0.0) for k in LIMIT_KEYS] for p in pr]
        return (_b([BAR_WORK.index(p.get("work", "pręt")) for p in pr], np.uint8), _b(lim),
                _b([p.get("fail", "zerwanie") == "uplastycznienie" for p in pr], np.uint8))

    def bar_weights(self, away=()):
        """The weight of every bar [kN/m]; inside a solid – what it weighs more than the material it takes the place of (the solid is meshed without a hole for it).
        away – the layers that are not there (a stage of construction)."""
        w = np.array([b["p"].get("gamma", 0.0) * b["p"]["A"] for b in self.beams], float)
        for bi, lay, gamma in self.sunk:
            if lay not in away:
                w[bi] -= gamma * self.beams[bi]["p"]["A"]
        return w

    def case_loads(self, m, case, on=None):
        """The load of a case: the vector without the bar loads, the whole vector, the equivalent local end loads of the
        bars (nb×12), the free strains (bars ×3, shells ×2, solids ×10; empty – none in the model). on – (bars, shells, solids, the names of the elements away): only
        the loads of what is there."""
        g = case.gravity
        F = np.zeros((len(self.X), 6))
        if case.nodal_water is not None:
            if on is not None:
                raise FemError("ciśnienie wody z filtracji nie działa jeszcze w etapach budowy")
            F += case.nodal_water
        for d in [case.nodal] if on is None else [d for e, d in case.of.items() if e not in on[3]]:
            for n, v in d.items():
                F[n] += v
        qb, qs = np.zeros((len(self.beams), 6)), np.zeros((len(self.shells), 3))
        gt = np.zeros(0)
        if g:
            qb[:, 2] = -g * self.bar_weights(on[3] if on is not None else ())
            qs[:, 2] = [-g * s["p"].get("gamma", 0.0) * s["p"]["t"] for s in self.shells]
            gt = np.array([g * p.get("gamma", 0.0) for p in self.tet_p], float)
        for bi, q in case.beam_q:
            qb[bi, :3] += np.asarray(q, float)
        for bi, a, b in case.beam_lin:                 # (the mean value, half the difference of the ends)
            a, b = np.asarray(a, float), np.asarray(b, float)
            qb[bi] += np.concatenate(((a + b) / 2, (b - a) / 2))
        for si, q in case.shell_q:
            qs[si] += np.asarray(q, float)
        if on is not None:
            qb, qs, gt = qb * on[0][:, None], qs * on[1][:, None], gt * on[2] if len(gt) else gt
        with _rust():
            F0, _ = m.loads(_b(F), _b(qb * 0.0), _b(qs), _b(gt))
            F, fl = m.loads(bytes(F0), _b(qb), _b(qs * 0.0), b"")
        return _a(F0, -1), _a(F, -1), _a(fl, -1, 12), *self._warm(case, on)

    def _warm(self, case, on=None):
        """The free strains of a case (empty arrays – no case has any)."""
        n = len(self.beams), len(self.shells), len(self.tets)
        if not self.warmed():
            return np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 10))
        w = case.warm or tuple(np.zeros((a, b)) for a, b in zip(n, (3, 2, 10)))
        return w if on is None else tuple(a * m[:, None] for a, m in zip(w, on))

    def warmed(self):
        return any(c.warm for c in self.cases)

    def _bar_q(self, fl):
        """The uniform loads of the bars in their local axes from the equivalent end loads."""
        return (fl[:, :3] + fl[:, 6:9]) / np.array([b["L"] for b in self.beams]).reshape(-1, 1)

    def _result(self, name, d, F):
        """Results from the arrays of Rust."""
        nn = len(self.X)
        r = Results(name, _a(d["U"], nn, 6), _a(d["R"], nn, 6))
        self._fill_dropped(r)
        r.F = np.asarray(F).reshape(nn, 6)
        r.beam_end, r.shell = _a(d["beam_end"], -1, 12), _a(d["shell"], -1, 8)
        r.solid = _a(d["solid"], -1, 10, 6) if len(self.tets) else None
        return r

    # --- solution
    def solve(self, progress=None, combos=()):
        """All load cases with one factorisation. Returns the list of Results. A nonlinear or cracking model: every case
        is an analysis of its own – they run at the same time; with them the combinations (combos of the spec), kept
        for combine()."""
        if not self.cases:
            raise FemError("brak przypadków obciążeń")
        crack, plast = _crack_model(self), _plast_model(self)
        nl = _nl_model(self) or plast
        if self.large and (self.touch or self.bonds and not crack or crack):
            raise FemError("duże przemieszczenia nie mogą jeszcze działać razem z " + ("pękaniem materiału" if crack else "kontaktem części" if self.touch else
                           "poślizgiem prętów w bryle") + " – wyłącz jedno z nich")
        if crack and self.warmed():
            raise FemError("temperatura i pękanie materiału nie mogą jeszcze działać w jednym modelu – wyłącz jedno z nich")
        if crack and plast:
            if self.touch:
                raise FemError("pękanie i kontakt części nie mogą jeszcze działać w jednym modelu – wyłącz jedno z nich")
            raise FemError("pękanie i uplastycznienie materiału nie mogą jeszcze działać w jednym modelu – wyłącz jedno z nich")
        say(progress, "matrix", "budowanie macierzy sztywności")
        m = self._model()
        if not m.n:
            raise FemError("model nie ma swobodnych stopni swobody")
        self.check_free(m)
        if not (crack or nl):
            say(progress, "factor", f"rozkład układu równań ({m.n} niewiadomych)")
            with _rust():
                m.factor()
            self._fact_m = m
        out = []
        self._loads, self._combos = {}, {}
        nc = len(self.cases)
        if crack or nl:
            say(progress, "solve", "analiza z pękaniem materiału" if crack else
                "analiza z dużymi przemieszczeniami" if self.large else "analiza z uplastycznieniem materiału" if plast else "analiza nieliniowa", 0.0)
            for case in self.cases:
                self._loads[case.name] = self.case_loads(m, case)
            jobs = [(case.name, self._loads[case.name]) for case in self.cases if not case.part]
            nc = len(jobs)
            keys = []
            for c in combos or ():
                k = self._combo_key(c.get("f") or {})
                if k and k not in keys:
                    keys.append(k)
                    jobs.append((c["name"], self._sum_loads(dict(k))))
            got = self._solve_jobs(m, jobs, self._one(), progress, nc)
            for r, k in zip(got, [((n, 1.0),) for n, _ in jobs[:nc]] + keys):
                if r is not None:
                    r.mix = {n: f * float(getattr(r, "lam", None) or 1.0) for n, f in k}
            self.results = got[:nc]
            self._combos = {k: r for k, r in zip(keys, got[nc:]) if r is not None}
            return self.results
        for ci, case in enumerate(self.cases):
            say(progress, "solve", "układy obciążeń użytkowych" if case.part else case.name, ci / nc)
            L = self.case_loads(m, case)
            with _rust():
                f = L[1]
                if case.warm:                        # (what holds the free strains, let go)
                    w = [_a(x, *s) for x, s in zip(m.warm(*(bytes(_b(x)) for x in L[3:6])), ((-1,), (-1, 12), (-1, 8), (-1, 10, 6)))]
                    f = f + w[0]
                d = dict(zip(("U", "R", "beam_end", "shell", "solid"), m.solve(_b(f), _b(L[2]))))
            r = self._result(case.name, d, L[1])
            if case.warm:
                r.beam_end = r.beam_end - w[1]
                r.shell = r.shell - w[2]
                r.solid = None if r.solid is None else r.solid - w[3]
            r.beam_q = self._bar_q(L[2])
            r.mix = {case.name: 1.0}
            if not np.abs(r.U[:, :3]).max() <= 1e3 * max(np.ptp(self.X, axis=0).max(), 1e-3):
                raise FemError(VARIABLE)             # a singular matrix that could still be factorised
            out.append(r)
        self.results = out
        return out

    def check_free(self, m=None, got=None, where=""):
        """The rigid-body motions no support resists (Rust rigid_free – the same answer for every mesh and order of the
        nodes): a part that can move – FemError naming its free directions. A twist about a straight line of bars alone
        (e.g. a beam on two pinned supports) is held by the tiny spring of stabilise, as before – not an error."""
        if got is None:
            m = m or self._model()
            with _rust():
                got = m.free_motions()
        bad = []
        for n, c, free in got:
            names = []
            for v, tshare in free:
                if tshare < 1e-6:                    # (a twist about the line of the bars: no load turns it)
                    continue
                v = np.asarray(v, float)
                top = np.abs(v).max()
                for k in np.argsort(-np.abs(v)):
                    if abs(v[k]) >= 0.35 * top and FREE_NAMES[k] not in names:
                        names.append(FREE_NAMES[k])
            if names:
                names.sort(key=FREE_NAMES.index)
                bad.append((n, c, names))
        if bad:
            bad.sort(key=lambda b: -b[0])
            n, c, names = bad[0]
            more = f"; podobnie {len(bad) - 1} " + ("inna część" if len(bad) == 2 else "inne części") if len(bad) > 1 else ""
            w = "węzeł" if n == 1 else "węzły" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "węzłów"
            raise FemError(f"{where}model jest geometrycznie zmienny – część konstrukcji ({n} {w}, w okolicy x = {c[0]:.2f}, "
                           f"y = {c[1]:.2f}, z = {c[2]:.2f} m) może się swobodnie przemieszczać: {', '.join(names)}{more}; "
                           f"dodaj podpory (albo połączenia) blokujące te kierunki")

    def _solve_jobs(self, m, jobs, run, progress, need):
        """Independent nonlinear analyses jobs [(name, loads)] at the same time, each with its own copy of the model m (as
        many as the threads and NL_MEMORY allow). The first need ones must succeed, a later one that fails – None."""
        n = len(jobs)
        with _rust():
            w = min(n, _kayenn_mesh().threads(), max(1, int(NL_MEMORY // max(m.memory(), 1)))) if n > 1 else 1
            models = [m] + [m.copy() for _ in range(w - 1)]
        if w == 1:
            out, halt = [], []

            def tell(i, lam, text):
                try:
                    say(progress, "solve", text, (i + lam) / n)
                except FemError:
                    halt.append(1)
                    raise
            for i, (name, L) in enumerate(jobs):
                try:
                    out.append(run(m, L, name, progress and (lambda lam, text, i=i: tell(i, lam, text))))
                except FemError:
                    if i < need or halt:
                        raise
                    out.append(None)
            return out
        done, stop = [0.0] * n, threading.Event()
        news = queue.Queue()

        def job(i):
            def report(lam, text):
                if stop.is_set():
                    raise FemError("obliczenia przerwane")
                done[i] = lam
                news.put(text)
            if stop.is_set():
                raise FemError("obliczenia przerwane")
            mo = models.pop()                        # (never empty – as many models as threads)
            try:
                return run(mo, jobs[i][1], jobs[i][0], report)
            finally:
                models.append(mo)
                done[i] = 1.0
        with ThreadPoolExecutor(w) as ex:
            fs = [ex.submit(job, i) for i in range(n)]
            for f in fs:
                f.add_done_callback(lambda f: news.put(""))
            try:
                while not all(f.done() for f in fs) and not any(f.done() and f.exception() for f in fs[:need]):
                    text = news.get()                # (a step of an analysis, or "" – one has ended)
                    if text:
                        say(progress, "solve", text, sum(done) / n)
                for f in fs[:need]:                  # (the error of the first case in their order)
                    if f.done() and f.exception():
                        raise f.exception()
            finally:
                stop.set()                           # an error or Przerwij obliczenia: the others end at their next step
        return [None if f.exception() else f.result() for f in fs]

    def _nonlinear(self, m, L, name, report=None):
        """Cables, compression-only bars and bar strengths: one load solved event by event (see below). Large
        displacements of the axial bars (gnl.rs – Newton's method): when the event by event analysis finds a mechanism a
        model with cables can carry once it has sagged (a straight cable)."""
        cb = report and (lambda lam, _, n: report(lam, f"{name}: {lam * 100:.0f} % obciążenia, zmiany stanu prętów: {n}"))
        with _rust():
            d = m.nonlinear(_b(L[0]), _b(L[2]), *self._bar_limits(), cb)
        large = d["collapse"] in (MECH_NL, LOST_NL) and any(b["p"].get("work") == "cięgno" for b in self.beams)
        if large:
            with _rust():
                d = m.large(_b(L[0]), _b(L[2]), *self._bar_limits(), cb)
        r = self._result(name, d, _a(d["F"], -1))
        r.large = large
        r.notes = (["cięgna i pręty osiowe policzone z uwzględnieniem dużych przemieszczeń (analiza zdarzeń wskazała mechanizm – proste cięgno "
                    "przenosi obciążenie dopiero po ugięciu)"] if large else []) + (
            ["nośność prętów na zginanie (My, Mz) nie jest uwzględniana przy dużych przemieszczeniach"]
            if large and any((b["p"].get("limits") or {}).keys() & {"My", "Mz"} for b in self.beams) else [])
        r.beam_q = self._bar_q(L[2]) * d["lam"] * ~_a(d["gone"], -1, 1, t=bool)
        r.nonlinear = True
        r.lam, r.collapse = d["lam"], d["collapse"]
        r.state = _a(d["state"], -1, t=np.uint8)
        r.hinges = [{k: s for k, s in zip(HINGES, h) if s} for h in _a(d["hinges"], -1, 4).tolist()]
        r.events = [dict(lam=lam, bar=bi, what=w) for lam, bi, w in d["events"]]
        return r

    def _cracked(self, m, L, name, report=None):
        """A cracking material: one load solved from crack to crack (see below)."""
        t0 = time.time()
        tf = np.array([p.get("fct") or 0.0 for p in self.tet_p], float)
        sf = np.array([s["p"].get("fct") or 0.0 for s in self.shells], float)
        par = (CRACK_BETA, CRACK_ETA, CRACK_ZONE, CRACK_FLIPS, CRACK_MAXIT, float(self.info.get("mesh_size") or 0.0))
        with _rust():
            d = m.cracking(_b(L[1]), _b(L[2]), _b(tf), _b(sf), *self._bar_limits(), par, report and (
                lambda ok, lam, n: report(ok, f"{name}: {lam * 100:.0f} % obciążenia – zarysowane elementy: {n}")))
        lam = d["lam"]
        r = self._result(name, d, L[1] * lam)
        r.beam_q = self._bar_q(L[2]) * lam
        r.nonlinear = r.cracking = True
        r.lam, r.lam_cr, r.collapse = lam, d["lam_cr"], d["collapse"]
        hist = [dict(lam=a, cracked=n, umax=u) for a, n, u in d["hist"]]
        if len(hist) > CRACK_HIST_ROWS:              # the report: the first crack, evenly sampled, the end
            hist = [hist[i] for i in np.unique(np.round(np.linspace(0, len(hist) - 1, CRACK_HIST_ROWS)).astype(int))]
        r.crack_hist = hist
        r.events = [dict(lam=a, bar=bi, what=w) for a, bi, w in d["events"]]
        r.hinges = [[] for _ in self.beams]
        r.state = _a(d["state"], -1, t=np.uint8)
        r.notes = []
        if any((b["p"].get("limits") or {}).keys() & {"My", "Mz"} for b in self.beams):
            r.notes.append("nośność prętów na zginanie (My, Mz) nie jest uwzględniana w analizie z pękaniem materiału")
        r.unsettled = d["warn"]                      # the load levels whose states did not settle
        # the cracks for the view: the frames (rows – the normals), cracked, open
        r.crack_tet = (_a(d["tq"], -1, 3, 3), _a(d["tc"], -1, 3, t=bool), _a(d["to"], -1, 3, t=bool)) if tf.any() else None
        r.crack_shell = (_a(d["sv"], -1, 2, 3), _a(d["sc"], -1, 2, t=bool), _a(d["so"], -1, 2, t=bool)) if sf.any() else None
        r.time = time.time() - t0
        return r

    def _one(self):
        """The analysis of one load of a nonlinear model."""
        return self._cracked if _crack_model(self) else self._plastic if _plast_model(self) else self._nonlinear

    def _plastic(self, m, L, name, report=None):
        """Yielding solids (sim.rs): the load λ = 0 → 1 with its history; then self.limit – "load": the load goes on growing, "strength":
        the strength is divided by F, up to the collapse. The results – at the full load; the reserve, the collapse beside them."""
        t0 = time.time()
        laws, own, par = self._sim_par()
        with _rust():
            d = m.simulate(_b(L[0]), _b(L[2]), _b(laws), *self._bar_limits(), _b([b["v"] for b in self.bonds]), _b(self.touch["law"] if self.touch else []), par,
                           report and (lambda lam, F, n: report(*self._sim_text(name, lam, F, n))), self._flex(self.large),
                           [bytes(_b(x)) for x in L[3:6]] if self.warmed() else None)
        r = self._sim_result(name, d, L[2], laws, own, self.large)
        r.time = time.time() - t0
        return r

    def shell_faces(self, r, key):
        """Per shell: "svs" – the larger reduced stress of Huber–Mises of both faces [kPa] (from the forces, a yielded one – from its layers), "ps" / "psu" –
        the larger plastic strain of the faces at the load / at the end."""
        if key != "svs":
            f = getattr(r, "face" if key == "ps" else "face_u", None)
            return np.zeros(len(self.shells)) if f is None or not len(f) else np.nan_to_num(np.maximum(f[:, 3], f[:, 7]))
        t = np.array([s["p"]["t"] for s in self.shells], float)[:, None]
        q, out = r.shell, []
        f = getattr(r, "face", None)
        for sg, c in ((-1.0, 0), (1.0, 4)):
            s = q[:, :3] / t + sg * 6 * q[:, 3:6] / t ** 2
            if f is not None and len(f):
                s = np.where(np.isfinite(f[:, c:c + 3]), f[:, c:c + 3], s)
            out.append(np.sqrt(np.maximum(s[:, 0] ** 2 - s[:, 0] * s[:, 1] + s[:, 1] ** 2 + 3 * s[:, 2] ** 2, 0.0)))
        # (the layers yield by the stress in their middle: the face just before – up to the yield strength)
        y = np.array([s["p"].get("plast") or (np.inf, 0.0) for s in self.shells], float).reshape(-1, 2)
        return np.minimum(np.maximum(*out), y[:, 0] + y[:, 1] * self.shell_faces(r, "ps"))

    def bar_plastic(self, r, bi, end=False):
        """The largest plastic strain of a bar yielding in its section (0 – none)."""
        f = getattr(r, "fibre_u" if end else "fibre", None)
        v = 0.0 if f is None or not len(f) else float(f[bi, 4])
        return v if v == v else 0.0

    def _flex(self, large=False):
        """The yielding bars and plates, large displacements for Rust (sim::Flex); None – none."""
        fib = [None if i in self.pulled else b["p"].get("fibres") for i, b in enumerate(self.beams)]
        if not large and all(f is None for f in fib) and not any(s["p"].get("plast") for s in self.shells):
            return None
        secs, no = [], {}
        for f, b in zip(fib, self.beams):
            if f is not None and id(f) not in no:
                no[id(f)] = len(secs)
                secs.append((_b(f), *map(float, b["p"]["plast"])))
        rel = np.full((len(self.beams) if self.rel else 0, 12), -1.0)
        for b, v in self.rel.items():
            rel[b] = v
        return (large, secs, _b([-1 if f is None else no[id(f)] for f in fib], np.int32), _b(rel), _b([s["p"].get("plast") or (0.0, 0.0) for s in self.shells]))

    def _sim_par(self):
        """The laws of the solids, is any with ψ < φ, the parameters of the analysis."""
        laws = np.array([p.get("law") or (0, 0, 0, 0) for p in self.tet_p], float).reshape(-1, 4)
        own = bool(np.any((laws[:, 0] == 2) & (laws[:, 3] < laws[:, 2] - 1e-9)))
        limit = getattr(self, "limit", None)
        if self.large:
            return laws, own, [LIMIT_LOAD if limit == "load" else 1.0, float(limit == "strength"), LARGE_TOL, PLAST_ACC]
        return laws, own, [LIMIT_LOAD if limit == "load" else 1.0, float(limit == "strength"), PLAST_TOL[own], PLAST_ACC]

    def _sim_text(self, name, lam, F, n):
        limit = getattr(self, "limit", None)
        return (min(lam, 1.0) * (0.5 if limit else 1.0) + (0.4 if limit and lam >= 1 else 0.0),
                f"{name}: " + (f"wytrzymałość / {F:.2f}" if F > 1 else f"{lam * 100:.0f} % obciążenia") + (f", uplastycznione punkty: {n}" if n else ""))

    def _sim_result(self, name, d, fl, laws, own, large=False):
        """Results of the common nonlinear analysis (simulate, a stage of stages)."""
        flows = bool(laws[:, 0].any()) or yielding(self)
        limit = getattr(self, "limit", None)
        r = self._result(name, d, _a(d["F"], -1))
        r.beam_q = self._bar_q(fl) * d["lam"] * ~_a(d["gone"], -1, 1, t=bool)
        r.nonlinear = r.plastic = True
        r.lam, r.lam_el, r.lam_u, r.limit, r.over = d["lam"], d["lam_el"], d["lam_u"], limit, d["over"]
        r.fs = d["fs"] if limit == "strength" and r.lam >= 1 - 1e-9 else None
        r.large, r.lost = large, d["lost"]
        r.collapse = None if r.lam >= 1 - 1e-9 else "utrata stateczności (wyboczenie albo przeskok do innego kształtu)" if r.lost else \
            "materiał uplastyczniony albo części przesuwają się – brak równowagi" if self.touch and flows else "materiał uplastyczniony – brak równowagi" if flows else \
            "części przesuwają się lub odrywają – brak równowagi" if self.touch else "pręty wysuwają się z bryły – brak równowagi" if self.bonds else "konstrukcja traci równowagę"
        if r.collapse and not r.lost and r.lam < 1e-9:
            r.collapse = "brak równowagi od początku obciążenia (mechanizm)"
        # the yielding plates: per element the stresses x y xy [kPa] and the plastic strain of the lower, of the upper face (NaN – elastic); the bars:
        # the least and the largest stress at both ends, the plastic strain; at the end of all, too
        r.face, r.face_u, r.fibre, r.fibre_u = _a(d["faces"], -1, 8), _a(d["faces_u"], -1, 8), _a(d["fibres"], -1, 5), _a(d["fibres_u"], -1, 5)
        if self.bonds:                               # per bond: slip [m], stress [kPa], strength [kPa], the slip summed; at the end of all
            r.bond, r.bond_u = _a(d["bonds"], -1, 4), _a(d["bonds_u"], -1, 4)
        if self.touch:                               # per contact × 6 nodes: the pressure, the shear [kPa], the opening, the slip [m]
            t, tu = _a(d["touch"], -1, 28), _a(d["touch_u"], -1, 28)
            r.touch, r.touch_u = (x[:, :24].reshape(-1, 6, 4) for x in (t, tu))
            r.touch_sum = t[:, 24:]                  # the mean pressure and shear, the share of the area pressed, sliding
        r.pe, r.pu = _a(d["pe"], -1, 10), _a(d["pu"], -1, 10)
        r.uc = None if d["over"] else np.array(_a(d["uc"], -1, 6))
        r.state, r.hinges = _a(d["state"], -1, t=np.uint8), [[] for _ in self.beams]
        r.events = [dict(lam=lam, bar=bi, what=w) for lam, bi, w in d["events"]]
        r.steps = [dict(lam=a, F=f, umax=u, n=n) for a, f, u, n, _ in d["steps"]]
        turn = np.linalg.norm(r.U[:, 3:], axis=1).max() if large and len(r.U) else 0.0      # (the turns kept as vectors: exact up to about half a turn)
        r.doubt = turn > 1.1 * math.pi if r.lost else not d["over"] and not _runaway(d["steps"], d["lam_el"], float(np.abs(r.uc[:, :3]).max()) if own or self.touch else None)
        r.notes = []
        if any((b["p"].get("limits") or {}).keys() & {"My", "Mz"} for b in self.beams):
            r.notes.append("nośność prętów na zginanie (My, Mz) nie jest uwzględniana w tej analizie – włącz uplastycznienie prętów w przekroju")
        if any(b["p"].get("had_limits") for b in self.beams):
            r.notes.append("pręty uplastyczniające się w przekroju: podane nośności N, My, Mz zastępuje granica plastyczności")
        if self.large and not large:
            r.notes.append("etapy budowy policzone bez dużych przemieszczeń")
        return r

    def solve_stages(self, spec, progress=None):
        """The stages of construction (sim.rs, Sim::stages): the results after every stage – r.stage; the last one may be a collapse."""
        steps = stage_states(spec.get("stages"), [k for k, p in spec["layers"].items() if p["role"] in ("pręty", "płyty", "bryły")],
                             [k for k, p in spec["layers"].items() if p["role"] == "podpory"])
        if not steps:
            raise FemError("analiza etapów budowy: dodaj co najmniej jeden etap")
        if _crack_model(self):
            raise FemError("pękanie materiału nie może jeszcze działać razem z etapami budowy – wyłącz je")
        t0 = time.time()
        nn, nb = len(self.X), len(self.beams)
        lay = [np.array(v, object) for v in (self.layer_of_beam, self.layer_of_shell, self.layer_of_tet)]
        flags, masks = [], []
        for s in steps:
            f, k = np.zeros((nn, 6), bool), np.zeros((nn, 6))
            for la, n, fx, sp in self.sups:
                if la is None or la in s["sup"]:
                    f[n] |= np.array(fx, bool)
                    if sp is not None:
                        k[n] += sp
            for n, q in self.own.items():
                for j, _ in q:
                    f[j] |= f[n]
            flags.append((f, k))
            masks.append([np.array([la not in s["away"] for la in v], bool) for v in lay])
        say(progress, "matrix", "budowanie macierzy sztywności")
        m = self._model(np.logical_and.reduce([f for f, _ in flags]))
        if not m.n:
            raise FemError("model nie ma swobodnych stopni swobody")
        laws, own, par = self._sim_par()
        ends = np.array([b["n"] for b in self.beams], np.int64).reshape(-1, 2)
        sh = [np.array([n for s in self.shells if len(s["n"]) == c for n in s["n"]], np.int64).reshape(-1, c) for c in (3, 4)]
        shi = [np.array([i for i, s in enumerate(self.shells) if len(s["n"]) == c], np.int64) for c in (3, 4)]
        jn = np.array([j[:2] for j in self.joints], np.int64).reshape(-1, 2)
        cases, phases, loads, nodes = {c.name: c for c in self.cases}, [], [], []
        heat = []
        for s, (f, k), on in zip(steps, flags, masks):
            used = np.zeros(nn, bool)
            used[ends[on[0]]] = True
            for q, i in zip(sh, shi):
                used[q[on[1][i]]] = True
            used[self.tets[on[2]]] = True
            for a, b in self.loose:                      # (a bar only resting on a support of this stage)
                if used[b] and (f[a].any() or k[a].any()):
                    used[a] = True
            joint = used[jn].all(axis=1)
            bond = np.zeros(len(self.bonds), np.uint8)
            if self.bonds:
                bond[:] = [0 if not joint[b["j"]] else 1 + int(on[0][b["bar"]]) for b in self.bonds]
                bond[(bond == 2) & ~self._beside(on[2])] = 1
            touch = np.array([a not in s["away"] and b not in s["away"] for a, b in self.touch["lay"]] if self.touch else [], bool)
            L = [np.zeros(6 * nn), np.zeros(6 * nn), np.zeros((nb, 12)), *self._warm(LoadCase())]
            for c, v in s["cases"].items():
                if c in cases:
                    L = [a + v * b for a, b in zip(L, self.case_loads(m, cases[c], (*on, s["away"])))]
            pull = np.full(nb, np.nan)
            for e, P in s["pull"].items():
                i = np.nonzero(lay[0] == e)[0]
                lim = float((self.beams[i[0]]["p"].get("limits") or {}).get("Nt") or 0.0) if len(i) else 0.0
                if e in s["away"] or not len(i):
                    raise FemError(f"etap „{s['name']}”: napinany element {e} nie jest prętem obecnym w tym etapie")
                if lim and P > lim:
                    raise FemError(f"etap „{s['name']}”: naciąg elementu {e} ({P:g} kN) przekracza jego nośność na rozciąganie ({lim:g} kN)")
                pull[i] = P
                self.pulled |= set(i.tolist())
            loads.append(L)
            nodes.append(used)
            phases.append([_b(on[0], np.uint8), _b(on[1], np.uint8), _b(on[2], np.uint8), _b(joint, np.uint8), _b(bond, np.uint8), _b(touch, np.uint8),
                           _b(f, np.uint8), _b(k), _b(L[0]), _b(L[2]), _b(pull), *self._stage_warm(L[3:6], on, heat), bytes([bool(s["zero"])])])
        if any(self.beams[i]["p"].get("fibres") is not None for i in self.pulled):
            for i in self.pulled:
                self.beams[i]["p"] = {k: v for k, v in self.beams[i]["p"].items() if k != "fibres"}
        ns = len(steps)
        say(progress, "solve", "etapy budowy", 0.0)

        def tell(i, lam, F, n):
            a, text = self._sim_text(steps[i]["name"], lam, F, n)
            say(progress, "solve", text, (i + a) / ns)
        with _rust():
            got, free = m.stages(phases, _b(laws), *self._bar_limits(), _b([b["v"] for b in self.bonds]), _b(self.touch["law"] if self.touch else []), par,
                                 progress and tell, self._flex())
        if free is not None:
            self.check_free(got=free[1], where=f"etap „{steps[free[0]]['name']}”: ")
            if len(got) < ns:
                raise FemError(f"etap „{steps[free[0]]['name']}”: {VARIABLE}")
        out = []
        for i, (d, s, on, L) in enumerate(zip(got, steps, masks, loads)):
            r = self._sim_result(s["name"], d, L[2], laws, own)
            r.beam_q *= on[0][:, None]
            if r.collapse and not laws[:, 0].any() and not yielding(self) and not self.touch and not self.bonds:
                r.collapse = "konstrukcja traci równowagę"
            r.U = np.array(r.U) - (_a(d["from"], nn, 6) if d["from"] else 0.0)
            for bi in {b["bar"] for b in self.bonds}:        # (a bar whose solid is gone: the view uses the nodes of the mesh)
                for n, j in zip(self.mesh_nodes(bi), self.beams[bi]["n"]) if on[0][bi] else ():
                    if not nodes[i][n]:
                        r.U[n] = r.U[j]
                        nodes[i][n] = True
            r.U[~nodes[i]] = 0.0                             # (nothing there)
            self._fill_dropped(r)
            r.stage = dict(n=i + 1, of=ns, name=s["name"], on=on, away=sorted(s["away"]), sup=sorted(s["sup"]), cases=dict(s["cases"]), pull=dict(s["pull"]), zero=s["zero"])
            out.append(r)
        if out:
            out[0].time = time.time() - t0
        return out

    def _stage_warm(self, w, on, was):
        """The free strains of a stage for Rust, counted from the moment every element came (was – the stages before: the strains, what was there, their beginnings)."""
        if not self.warmed():
            return [b""] * 3
        out = []
        for k in range(3):
            base = np.zeros_like(w[k])
            if was:
                old, there, b0 = was[-1]
                base = np.where((on[k] & ~there[k])[:, None], old[k], b0[k])
            out.append(base)
        # (the strains of the whole model at this stage – also where nothing is yet)
        was.append((w, on, out))
        return [bytes(_b((a - b) * m[:, None])) for a, b, m in zip(w, out, on)]

    def _beside(self, on):
        """Per bond: is a solid of those there (on) around its bar."""
        nn = len(self.X)
        T = self.tets[on]
        k = [np.minimum(T[:, c], T[:, 4 + m]) * nn + np.maximum(T[:, c], T[:, 4 + m]) for m, q in enumerate(((0, 1), (1, 2), (2, 0), (0, 3), (2, 3), (1, 3))) for c in q]
        mn = np.sort(np.array([self.mesh_nodes(b["bar"]) for b in self.bonds], np.int64), axis=1)
        return np.isin(mn[:, 0] * nn + mn[:, 1], np.unique(np.concatenate(k)) if len(T) else [])

    def _combo_key(self, factors):
        """The loads of a combination that act: ((case, factor), …) in the order of the cases."""
        return tuple((c.name, float(factors[c.name])) for c in self.cases if float(factors.get(c.name) or 0.0))

    def _sum_loads(self, factors):
        L = [np.zeros(6 * len(self.X)), np.zeros(6 * len(self.X)), np.zeros((len(self.beams), 12)), *self._warm(LoadCase())]
        for cname, f in factors.items():
            L = [a + f * b for a, b in zip(L, self._loads[cname])]
        return L

    def solve_combination(self, name, factors):
        """A combination of a nonlinear or cracking model: the sum of the loads solved as one load (solved together with
        the cases – taken from there)."""
        k = self._combo_key(factors)
        r = getattr(self, "_combos", {}).get(k)
        if r is not None:
            r = copy.copy(r)
            r.name = name
            return r
        return self._one()(self._model(), self._sum_loads(dict(k)), name)

    def _fill_dropped(self, r):
        """Nodes inside a straight cable (merged into one bar): displacements interpolated between its ends."""
        for n, (a, b, t) in getattr(self, "dropped", {}).items():
            r.U[n] = (1 - t) * r.U[a] + t * r.U[b]

    # --- bar forces along a bar
    def _bond_at(self):
        """(bar, end) → the number of its bond along the bar."""
        c = getattr(self, "_bat", None)
        if c is None:
            c = self._bat = {(b["bar"], b["end"]): k for k, b in enumerate(self.bonds) if not b["base"]}
        return c

    def bond_values(self, r, bi, s):
        """The slip [m] and the bond stress [kPa] along a bar in a solid (linear between its ends; + the bar moves to its end 2)."""
        at, B = self._bond_at(), getattr(r, "bond", None)
        out = []
        for e in (0, 1):
            k = at.get((bi, e))
            if k is None:
                out.append((0.0, 0.0))
            elif B is not None:
                out.append((B[k, 0], B[k, 1]))
            else:                                    # (elastic joints – the linear and the cracking analyses)
                v, (a, b, _) = self.bonds[k]["v"], self.joints[self.bonds[k]["j"]]
                sl = float(np.dot(v[1:4], r.U[b, :3] - r.U[a, :3]))
                out.append((sl, v[5] * sl))
        t = s / self.beams[bi]["L"]
        return dict(slip=(1 - t) * out[0][0] + t * out[1][0], tb=(1 - t) * out[0][1] + t * out[1][1])

    def beam_forces(self, r, bi, s):
        """Internal forces at the distance s [m] from the first node, local axes: N (+ tension), Vy, Vz, T, My, Mz
        (My, Mz positive – tension at the −z / −y fibres; dM/ds = V)."""
        f = r.beam_end[bi]
        q = r.beam_q[bi]
        if self.beams[bi]["p"].get("work") == "cięgno":
            return cable_forces(-f[0] - q[0] * s)
        t = self.line_loads(r)
        n = np.size(s)
        many = lambda v: np.broadcast_to(v, (n, len(v)))
        out = bar_forces(many(f), many(q[:3]), np.reshape(s, -1), None if t is None else many(t[bi]), self.beams[bi]["L"])
        return {k: np.broadcast_to(v, n).reshape(np.shape(s)) if np.ndim(s) else float(v[0]) for k, v in out.items()}

    # --- bars joined with plates: what the plate gives them, as a load along the bar
    # In the mesh a plate acts on a bar only at the nodes, so N, V, T and the moments jump there (the eccentricity, the twisting of the plate).
    # In the structure they are joined along the whole length: the line load t (force and moment per metre, linear between the nodes) is found
    # whose nodal forces are exactly those of the mesh – ∫ Nᵢ t ds = Dᵢ – and the forces of the bar follow from its equilibrium under t. The
    # resultants stay those of the solution; no averaging. Jumps stay where something concentrated acts: a point support, a force, another bar.
    # The same with bars that slip in solids: the bond acts along their whole length (the base of a bar – a force at its end).
    def _tie_plan(self):
        """The chains of the bars in the edges of plates (or on a line of supports): (the bars n×2 rows of unknowns, the nodes of the
        unknowns …) – once for a model."""
        got = getattr(self, "_fact_ties", None)
        if got is not None and got[0] == (len(self.beams), len(self.shells)):
            return got[1]
        nn = len(self.X)
        edge = set()
        for s in self.shells:
            n = s["n"]
            edge |= {(min(a, b), max(a, b)) for a, b in zip(n, n[1:] + n[:1])}
        held = np.zeros((nn, 6), bool)
        for n, f in self.fix.items():
            held[n] |= np.array(f, bool)
        for n, v in self.spring.items():
            held[n] |= np.asarray(v, float) != 0
        any_ = held.any(axis=1)
        plan = None
        bond = self._bond_at()
        slips = {b for b, _ in bond}
        ends = {}                                        # node → [(bar, end, its direction away from the node)]
        for bi, b in enumerate(self.beams):
            i, j = b["n"]
            p = b["p"]
            if p.get("work", "pręt") != "pręt" or p.get("limits") or p.get("plast") or not (bi in slips or (min(i, j), max(i, j)) in edge or any_[i] and any_[j]):
                continue
            d = (self.X[j] - self.X[i]) / b["L"]
            for e, n, u in ((0, i, d), (1, j, -d)):
                if bi in slips and (bi, e) not in bond:  # (at a plate, a bar without a slip: what they give is a force at the node)
                    continue
                if np.all(np.asarray(self.rel.get(bi, np.full(12, -1.0)))[6 * e:6 * e + 6] < 0):     # (a hinge – the end as in the mesh)
                    ends.setdefault(n, []).append((bi, e, u))
        if ends and not self.large:
            un = np.full((len(self.beams), 2), -1)       # the unknown of every end; both ends of a chain through a node – one
            at, share, line = [], [], []
            for n, L in ends.items():
                left, tot = list(L), sum(self.beams[x[0]]["L"] for x in L)
                while left:
                    a = left.pop(0)
                    b = min(left, key=lambda x: float(x[2] @ a[2]), default=None)
                    if b is not None and float(b[2] @ a[2]) < -0.94:             # straight on, or a segment of a curve (up to 20°)
                        left.remove(b)
                    else:
                        b = None
                    for x in (a, b) if b else (a,):
                        un[x[0], x[1]] = len(at)
                    far = [self.beams[x[0]]["n"][1 - x[1]] for x in ((a, b) if b else ())]
                    at.append(n)
                    share.append(sum(self.beams[x[0]]["L"] for x in ((a, b) if b else (a,))) / tot)
                    line.append(bool(far) and all((held[f] == held[n]).all() for f in far))
            k = np.nonzero((un >= 0).any(axis=1))[0]
            m = len(at)                                  # (an end not taking part – an unknown of its own with no load)
            for a, b in zip(*np.nonzero(un[k] < 0)):
                un[k[a], b] = m
                m += 1
            from scipy.sparse import coo_matrix
            from scipy.sparse.linalg import splu
            Lk = np.array([self.beams[b]["L"] for b in k])
            i, j = un[k].T
            M = coo_matrix((np.concatenate((Lk / 3, Lk / 3, Lk / 6, Lk / 6)), (np.concatenate((i, j, i, j)), np.concatenate((i, j, j, i)))), (m, m)).tocsc()
            points = {n for c in self.cases for _, n in getattr(c, "points", ())}
            plan = dict(bars=k, un=un[k], at=np.array(at), share=np.array(share), M=splu(M), m=m, line=np.array(line), n=np.array([b["n"] for b in self.beams]),
                        R=np.array([b["R"] for b in self.beams]), e=np.array([b["e"] for b in self.beams], float), L=np.array([b["L"] for b in self.beams]),
                        pt=np.isin(np.arange(nn), list(points)))
        self._fact_ties = ((len(self.beams), len(self.shells)), plan)
        return plan

    def _spread_loads(self, r, p):
        """The part of the nodal forces that comes from the loads along the bars (their weight …)."""
        out = np.zeros((len(self.X), 6))
        f = np.einsum("nki,nk->ni", p["R"], r.beam_q[:, :3] * p["L"][:, None] / 2)
        d = p["R"][:, 0]
        for a in (0, 1):
            g = np.cross(d, f) * p["L"][:, None] * (1 - 2 * a) / 6 + np.cross(p["e"], f)
            np.add.at(out, p["n"][:, a], np.hstack((f, g)))
        return out

    def line_loads(self, r):
        """The line loads on the bars from the plates (local axes): nb×12 – force and moment per metre at both ends; None – none in the model."""
        t = getattr(r, "beam_t", None)
        if t is not None:
            return t if len(t) else None
        p = self._tie_plan() if len(r.U) == len(self.X) and getattr(r, "F", None) is not None else None
        if p is None:
            r.beam_t = np.zeros((0, 12))
            return None
        nn = len(self.X)
        D = np.zeros((nn, 6))                            # what the bars take at the nodes (global, about the node)
        for a in (0, 1):
            f = np.einsum("nki,nk->ni", p["R"], r.beam_end[:, 6 * a:6 * a + 3])
            g = np.einsum("nki,nk->ni", p["R"], r.beam_end[:, 6 * a + 3:6 * a + 6]) + np.cross(p["e"], f)
            np.add.at(D, p["n"][:, a], np.hstack((f, g)))
        mix = getattr(r, "mix", None)
        P = np.zeros((nn, 6)) if mix is not None else np.where(p["pt"][:, None], r.F - self._spread_loads(r, p), 0.0)      # the concentrated forces (the factors of the cases not known – the whole load of such a node)
        for c in self.cases if mix else ():
            for (_, n), v in getattr(c, "points", {}).items():
                P[n] += mix.get(c.name, 0.0) * v
        for k, b in enumerate(self.bonds):               # the base of a bar in a solid: a force at its end
            if b["base"]:
                n, v = self.joints[b["j"]][1], b["v"]
                q = r.bond[k, 1] if getattr(r, "bond", None) is not None else v[5] * float(np.dot(v[1:4], r.U[n, :3] - r.U[self.joints[b["j"]][0], :3]))
                P[n, :3] -= q * v[4] * np.asarray(v[1:4])
        at = p["at"]
        rhs = np.zeros((p["m"], 6))
        rhs[:len(at)] = (D[at] - P[at] - np.where(p["line"][:, None], 0.0, r.R[at])) * p["share"][:, None]
        t = p["M"].solve(rhs)
        out = np.zeros((len(self.beams), 12))
        k = p["bars"]
        for a in (0, 1):
            v = t[p["un"][:, a]]
            out[k, 6 * a:6 * a + 3] = np.einsum("nik,nk->ni", p["R"][k], v[:, :3])
            out[k, 6 * a + 3:6 * a + 6] = np.einsum("nik,nk->ni", p["R"][k], v[:, 3:] - np.cross(p["e"][k], v[:, :3]))
        r.beam_t = out
        return out


# ----------------------------------------------------------------------------------------------------------------
# nonlinear analysis of the bars: cables (tension only), compression-only bars, strengths (failure or yielding)
# ----------------------------------------------------------------------------------------------------------------
# The load grows in proportion (λ = 0 → 1) and the solution goes from event to event: between two events the model
# is linear (the stiffness of the current states), so every quantity is linear in λ and the next event – a cable
# going slack or taut, a strength reached, a yielded bar unloading – is found exactly. A broken bar (failure mode
# „zerwanie”) is removed: its forces are released onto the model in a separate step (μ = 0 → 1), which may break
# further bars (progressive collapse). A mechanism stops the analysis: the load factor reached is the capacity.

BAR_WORK = ("pręt", "przegubowy", "cięgno", "ściskany")   # bar behaviour of a layer (the last three – pinned ends; a load across the bar bends
#                                                            all of them but a cable – cable_forces)
FAIL_MODES = ("zerwanie", "uplastycznienie")
LIMIT_KEYS = ("Nt", "Nc", "My", "Mz")                     # strengths: tension, compression [kN], moments [kNm]
# „fy” [MPa] – the yield strength of the steel: Nt = Nc = fy · A of each bar (when Nt / Nc are not given)

NL_MEMORY = 3e9                       # bytes for the factorisations of the analyses running at the same time

# element states
ST_EL, ST_SLACK, ST_YIELD, ST_HINGE, ST_BROKEN = 0, 1, 2, 3, 4
HINGES = ((0, "My"), (0, "Mz"), (1, "My"), (1, "Mz"))     # the moment hinges: (the end, the axis)


def _nl_model(fe):
    """True when the model needs the nonlinear (incremental) analysis."""
    return any(b["p"].get("work", "pręt") in ("cięgno", "ściskany") or b["p"].get("limits") for b in fe.beams)


# --- the progress of a calculation: the stages in their order; a stage that a model does not need is never reported
STAGES = (("mesh", "Siatkowanie"), ("matrix", "Macierz sztywności"), ("factor", "Układ równań"),
          ("solve", "Przypadki obciążeń"), ("buckling", "Wyboczenie"),
          ("modal", "Drgania własne"), ("slope", "Stateczność zbocza"))
MESH_STEPS = {1: "geometria i przecięcia elementów", 2: "podział krawędzi", 3: "siatka powierzchni",
              4: "węzły powierzchni brył", 5: "odtwarzanie powierzchni brył", 6: "wnętrze brył",
              7: "poprawa jakości elementów"}


class Progress(str):
    """A message of the calculation with its stage (STAGES) and the part of the stage done (0–1; None – unknown)."""
    stage = ""
    frac = None


def say(progress, stage, text, frac=None):
    """Reports the progress (progress – the function given by the caller, or None); it may raise FemError to stop."""
    if progress:
        m = Progress(text)
        m.stage, m.frac = stage, frac
        progress(m)


def mesh_progress():
    """The progress of the meshing going on in another thread: (the part done, what it is doing) or None."""
    step, f = _kayenn_mesh().progress()
    return (f, MESH_STEPS[step]) if step in MESH_STEPS else None


# ----------------------------------------------------------------------------------------------------------------
# cracking concrete: solids (TET10) and plates working as walls (the membrane state of the shells)
# ----------------------------------------------------------------------------------------------------------------
# A smeared, fixed crack in each element: when the largest principal stress at the centre of an uncracked element
# exceeds the tensile strength fct, the element cracks perpendicular to that direction (the frame of the principal
# directions is kept); a further crack may form in the other directions of the frame. An open crack (tensile strain
# across it) carries no normal stress (brittle – no tension softening, no tension stiffening), a closed one carries
# compression as before; the shear across a crack keeps CRACK_BETA of the shear modulus. The load grows in proportion
# in steps from the cracking load to the full load; in every step the secant stiffness is iterated until no element
# changes its state. The bars of such a model work in the same secant way: cables / compression-only bars, a strength
# reached – the force kept (yielding) or the bar removed (failure). Concrete in compression stays linear elastic.

CRACK_BETA = 0.1                      # shear retention of a crack
CRACK_ETA = 1e-5                      # the residual stiffness of an open crack / a slack or broken bar (× E)
CRACK_ZONE = 2.0                      # a new crack relieves the concrete beside it (along σ1) – within this many
                                      # nominal element sizes (the mesh size of the model, not of a refined part) no
                                      # second crack forms before the model is solved again; elements in the plane of
                                      # the crack (across σ1) crack together – the crack runs through them
CRACK_REFINE = 0                      # default passes of mesh refinement at the cracks (each: the size at the
                                      # cracked elements halved, the whole analysis again on the new mesh)
CRACK_HIST_ROWS = 24                  # load steps listed in the report (sampled)
CRACK_FLIPS = 3                       # a crack opened / closed this many times in one step stays open to its end
                                      # (an element at the border of open and closed can swap forever)
CRACK_MAXIT = 3000                    # iterations of one step (a crack grows by about one element per iteration)


# ----------------------------------------------------------------------------------------------------------------
# yielding solids: the common nonlinear analysis (mesher/src/sim.rs)
# ----------------------------------------------------------------------------------------------------------------
# The laws at every point of integration of the solids: von Mises (metals – fy, a linear hardening), Mohr–Coulomb (soils – c, φ, ψ);
# small displacements, the load in proportion with its history. The bars: cables, limited axial forces; the plates – elastic.

FIELDS = ("heat", "seep")             # the analyses of a scalar field (kayenn_field): the flow of heat, of water in the ground
LIMITS = ("load", "strength")         # beyond the full load (spec "limit"): the load / the reduction of the strength up to the collapse
LIMIT_LOAD = 100.0                    # the largest load factor tried
PLAST_TOL = (1e-4, 1e-3)              # the relative unbalanced force: ψ = φ and metals, ψ < φ
LARGE_TOL = 1e-5                      # the relative unbalanced force with large displacements
PLAST_ACC = 0.005                     # the accuracy of the load factor and of F
RUN_OWN = 0.5
RUNAWAY = 3.0                         # a collapse: the last displacements grow at least so many times faster than the elastic ones


def stage_states(stages, els, sups):
    """What is there in every stage of construction: [dict(name, away – the elements not there, sup – the supports, cases {name: factor}, pull {bar: kN}, zero)].
    A stage says what changes: add / del – elements, sup_add / sup_del – supports, cases – the loads acting from now on (their factors), off – taken off,
    pull – the bars tensioned, zero – the displacements counted from its start. What a stage first adds was not there before; the rest is there from the start."""
    stages = list(stages or ())

    def first(add, rem):
        seen, out = set(), set()
        for s in stages:
            out |= set(s.get(add) or ()) - seen
            seen |= set(s.get(add) or ()) | set(s.get(rem) or ())
        return out
    away, sup, cases, res = first("add", "del") & set(els), set(sups) - first("sup_add", "sup_del"), {}, []
    for i, s in enumerate(stages):
        away = (away - set(s.get("add") or ())) | (set(s.get("del") or ()) & set(els))
        sup = (sup | (set(s.get("sup_add") or ()) & set(sups))) - set(s.get("sup_del") or ())
        cases = {k: v for k, v in cases.items() if k not in (s.get("off") or ())}
        cases.update({k: float(v) for k, v in (s.get("cases") or {}).items()})
        res.append(dict(name=s.get("name") or f"Etap {i + 1}", away=set(away), sup=set(sup), cases=dict(cases), zero=bool(s.get("zero")) and i > 0,
                        pull={k: float(v) for k, v in (s.get("pull") or {}).items() if v is not None}))
    return res


def _runaway(steps, lam_el, uc=None):
    """Did the displacements run away before the end – a collapse, not an iteration that stalled? steps – (λ, F, umax, …).
    uc (ψ < φ) – the growth in the failed step: a true collapse runs on (2–4 × the displacements), a stalled iteration stays (0.04 ×)."""
    if len(steps) < 2:
        return True
    (l0, f0, u0, *_), (l1, f1, u1, *_) = steps[-2], steps[-1]
    s = steps[0][2] / max(steps[0][0], 1e-12)                # (elastic: per unit of the load)
    if l1 <= 1.05 * lam_el and f1 <= 1.0:
        return True                                          # (the whole model yields at once)
    if uc is not None:
        return uc >= RUN_OWN * u1
    d = (l1 - l0) if l1 > l0 else (f1 - max(f0, 1.0)) * l1
    return s <= 0 or d <= 0 or (u1 - u0) / d >= RUNAWAY * s


def _plast_model(fe):
    """The common nonlinear analysis: yielding solids, plates and bars, large displacements, contacts or bars that may slip in solids."""
    return bool(getattr(fe, "large", False)) or fe.warmed() and _nl_model(fe) and not _crack_model(fe) or any(p.get("law") for p in fe.tet_p) or yielding(fe) or bool(fe.touch) or bool(fe.bonds) and not _crack_model(fe)


def yielding(fe):
    """Do any bars or plates yield (fibres, layers)."""
    return any(b["p"].get("plast") for b in fe.beams) or any(s["p"].get("plast") for s in fe.shells)


def nonlinear_model(fe):
    """Every load of the model is an analysis of its own (no sums of results)."""
    return _nl_model(fe) or _crack_model(fe) or _plast_model(fe)


def _crack_model(fe):
    return any(p.get("fct") for p in fe.tet_p) or any(s["p"].get("fct") for s in fe.shells)


# ----------------------------------------------------------------------------------------------------------------
# materials and sections
# ----------------------------------------------------------------------------------------------------------------

MATERIAL_DEFAULT = "C30/37"
OWN_MAT = "własny"                     # the material typed by hand (layer key „mat_custom”)
# names of the first version of the module (a saved calculation may still have them): E [kPa], ν, γ [kN/m³]
OLD_MATERIALS = {"grunt – glina": (20e3, 0.35, 20.0), "grunt – piasek średni": (60e3, 0.3, 18.5),
                 "grunt – żwir": (120e3, 0.25, 20.0), "grunt – skała": (2e6, 0.25, 24.0)}
_LIB = {"paths": [os.path.join(os.path.dirname(os.path.abspath(__file__)), "kayenn_materials_pl.txt")], "lib": None}


def set_library(paths):
    """The files of the material database (the one of the user first); read again when needed."""
    _LIB.update(paths=list(paths), lib=None)


def library():
    if _LIB["lib"] is None:
        _LIB["lib"] = mats.Library(_LIB["paths"])
    return _LIB["lib"]


def material_props(E, nu, gamma, ft=None, fy=None, **_):
    return dict(E=float(E), nu=float(nu), G=float(E) / (2 * (1 + float(nu))), gamma=float(gamma or 0.0), ft=ft, fy=fy)


def soil_of(pr):
    """The soil of a layer – dict for kayenn_mats.soil_params, or None."""
    g, name = pr.get("grunt") or {}, pr.get("mat")
    if name == OWN_MAT:
        return None
    if g.get("sym") and g.get("nazwa") == name:
        return g
    return library().soils.get(name)


def is_soil(pr):
    return pr.get("mat") in OLD_MATERIALS or pr.get("mat") != OWN_MAT and pr.get("rodzina") == mats.SOILS or \
        soil_of(pr) is not None


def layer_material(pr):
    """dict E, nu, G, gamma, ft of a layer: typed by hand (mat_custom), a soil (grunt), the parameters stored when
    the material was chosen (mat_par – a project does not depend on the database), the database."""
    name = pr.get("mat", MATERIAL_DEFAULT)
    if name == OWN_MAT and pr.get("mat_custom"):
        return material_props(**{"gamma": 0.0, **pr["mat_custom"]})
    g = soil_of(pr)
    if g is not None:
        try:
            q = mats.soil_params(g)
        except mats.MatError as ex:
            raise FemError(f"{name}: {ex}") from ex
        return material_props(q["E"], q["nu"], q["gamma"], mats.num(g.get("ft")))
    par = pr.get("mat_par") or {}
    if par.get("nazwa") == name:
        return material_props(**par)
    _, m = library().find(name)
    if m is not None:
        return material_props(**m)
    if name in OLD_MATERIALS:
        return material_props(*OLD_MATERIALS[name])
    raise FemError(f"nie ma materiału „{name}” w bazie – wybierz inny materiał")


def choose_material(pr, family, name):
    """The keys of a layer after choosing a material of the database (dict to write into the layer)."""
    _, m = library().find(name, family)
    if m is None:
        raise FemError(f"nie ma materiału „{name}” w bazie")
    if "sym" in m:
        return dict(mat=name, rodzina=mats.SOILS, grunt=dict(m, nazwa=name), mat_par=None)
    return dict(mat=name, rodzina=family, grunt=None,
                mat_par=dict(nazwa=name, **{k: m[k] for k in ("E", "nu", "gamma", "ft", "fy") if m.get(k) is not None}))


PLANE_STATES = ("naprężenie", "odkształcenie")


def plane_state(pr):
    """The plane state of a plate layer in its plane (key „stan”): plane stress (walls, slabs) or plane strain (a
    slice of a long body – soil, a retaining wall); not set – plane strain for a soil."""
    return pr["stan"] if pr.get("stan") in PLANE_STATES else PLANE_STATES[1 if is_soil(pr) else 0]


SEC_PROFILE = "profil stalowy"         # a profile of the database: ksztalt, dimensions [mm] (kayenn_mats.profile_props)
SECTION_TYPES = ("prostokąt", "koło", SEC_PROFILE, "rura", "dwuteownik", "rura prostokątna", "własny")


def section_props(sec):
    """Geometric properties of a bar section dict(typ, …) in metres: A, Iy (about the local y – bending in the
    xz plane, the „strong” axis of h), Iz, J, Asy, Asz."""
    t = sec.get("typ", "prostokąt")
    if t == SEC_PROFILE:
        try:
            return mats.profile_props(sec)
        except (mats.MatError, KeyError, ZeroDivisionError) as ex:
            raise FemError("wybierz profil stalowy z listy") from ex
    g = lambda k, d=0.0: float(sec.get(k, d) or 0.0)
    if t == "prostokąt":
        b, h = g("b", 0.3), g("h", 0.5)
        a_, b_ = max(b, h), min(b, h)
        J = a_ * b_ ** 3 * (1 / 3 - 0.21 * b_ / a_ * (1 - b_ ** 4 / (12 * a_ ** 4)))
        A = b * h
        return dict(A=A, Iy=b * h ** 3 / 12, Iz=h * b ** 3 / 12, J=J, Asy=A * 5 / 6, Asz=A * 5 / 6, h=h, b=b)
    if t == "koło":
        d = g("d", 0.3)
        A = math.pi * d * d / 4
        I = math.pi * d ** 4 / 64
        return dict(A=A, Iy=I, Iz=I, J=2 * I, Asy=0.9 * A, Asz=0.9 * A, h=d, b=d)
    if t == "rura":
        D, tt = g("d", 0.2), g("t", 0.01)
        di = max(D - 2 * tt, 0.0)
        A = math.pi * (D * D - di * di) / 4
        I = math.pi * (D ** 4 - di ** 4) / 64
        return dict(A=A, Iy=I, Iz=I, J=2 * I, Asy=0.5 * A, Asz=0.5 * A, h=D, b=D)
    if t == "dwuteownik":
        h, b, tw, tf = g("h", 0.3), g("b", 0.15), g("tw", 0.0071), g("tf", 0.0107)
        hw = h - 2 * tf
        A = 2 * b * tf + hw * tw
        Iy = (b * h ** 3 - (b - tw) * hw ** 3) / 12
        Iz = 2 * tf * b ** 3 / 12 + hw * tw ** 3 / 12
        J = (2 * b * tf ** 3 + hw * tw ** 3) / 3
        return dict(A=A, Iy=Iy, Iz=Iz, J=J, Asy=2 * b * tf * 5 / 6, Asz=h * tw, h=h, b=b)
    if t == "rura prostokątna":
        h, b, tt = g("h", 0.2), g("b", 0.1), g("t", 0.008)
        A = b * h - (b - 2 * tt) * (h - 2 * tt)
        Iy = (b * h ** 3 - (b - 2 * tt) * (h - 2 * tt) ** 3) / 12
        Iz = (h * b ** 3 - (h - 2 * tt) * (b - 2 * tt) ** 3) / 12
        Am = (b - tt) * (h - tt)
        J = 4 * Am * Am * tt / (2 * ((b - tt) + (h - tt)))
        return dict(A=A, Iy=Iy, Iz=Iz, J=J, Asy=2 * b * tt, Asz=2 * h * tt, h=h, b=b)
    if t not in SECTION_TYPES:
        raise FemError(f"nieznany przekrój „{t}” – wybierz rodzaj przekroju prętów")
    A = g("A", 0.01)
    return dict(A=A, Iy=g("Iy", 1e-4), Iz=g("Iz", 1e-4), J=g("J", 1e-5), Asy=g("Asy", 0.0), Asz=g("Asz", 0.0),
                h=g("h", 0.0), b=g("b", 0.0))


def section_top(sec, dy=0.0, dz=1.0):
    """The distance [m] from the centroid of a section to its farthest fibre in the direction (dy, dz) of the axes of the
    drawn section (dz – along h)."""
    t = sec.get("typ", "prostokąt")
    if t == SEC_PROFILE:
        p = section_props(sec)
        P = np.asarray(mats.outline(sec)[0], float) * 1e-3 - (p["yc"], p["zc"])
        return float((P @ np.array([dy, dz])).max())
    p = section_props(sec)
    if t in ("koło", "rura"):
        return p["h"] / 2 * math.hypot(dy, dz)
    return (p["b"] * abs(dy) + p["h"] * abs(dz)) / 2


def section_loops(sec):
    """The outlines of a section [m] (y, z – along b, h): the outer one, the holes; None – a section given only by its numbers."""
    t = sec.get("typ", "prostokąt")
    if t == SEC_PROFILE:
        return [np.asarray(q, float) * 1e-3 for q in mats.outline(sec)]
    g = lambda k, d=0.0: float(sec.get(k, d) or 0.0)
    box = lambda b, h: np.array([(-b, -h), (b, -h), (b, h), (-b, h)]) / 2
    ring = lambda d: d / 2 * np.array([(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 97)[:-1]])
    if t == "prostokąt":
        return [box(g("b", 0.3), g("h", 0.5))]
    if t == "koło":
        return [ring(g("d", 0.3))]
    if t == "rura":
        D, tt = g("d", 0.2), g("t", 0.01)
        return [ring(D)] + ([ring(D - 2 * tt)] if D > 2 * tt else [])
    if t == "dwuteownik":
        h, b, tw, tf = g("h", 0.3), g("b", 0.15), g("tw", 0.0071), g("tf", 0.0107)
        q = [(b / 2, -h / 2), (b / 2, tf - h / 2), (tw / 2, tf - h / 2), (tw / 2, h / 2 - tf), (b / 2, h / 2 - tf), (b / 2, h / 2)]
        return [np.array(q + [(-y, z) for y, z in reversed(q)])]
    if t == "rura prostokątna":
        h, b, tt = g("h", 0.2), g("b", 0.1), g("t", 0.008)
        return [box(b, h), box(b - 2 * tt, h - 2 * tt)]
    return None


def section_edge(sec):
    """The points of the outline of a section [m] (n×2 y, z from the centroid, in the axes of the bar) for its stresses; None – a section given
    only by its numbers, without h and b."""
    loops = section_loops(sec)
    p = section_props(sec)
    if loops is None:
        b, h = p["b"] / 2, p["h"] / 2
        return np.array([(-b, -h), (b, -h), (b, h), (-b, h)]) if b > 0 and h > 0 else None
    al = p.get("alpha", 0.0)
    return (loops[0] - (p.get("yc", 0.0), p.get("zc", 0.0))) @ np.array([[math.cos(al), -math.sin(al)], [math.sin(al), math.cos(al)]])


def bar_stress(p, f, side=0):
    """The normal stress [kPa] at the edge of the section of a bar (p – its properties, f – beam_forces, bar_forces): N/A with both moments, elastic, + tension.
    side: 1 – the largest, −1 – the smallest, 0 – that of the larger absolute value."""
    a = np.asarray(f["N"], float) / p["A"]
    if p.get("edge") is None:                        # (the axial force alone)
        return a
    y, z = p["edge"].T
    s = -np.multiply.outer(np.asarray(f["My"], float), z / p["Iy"]) - np.multiply.outer(np.asarray(f["Mz"], float), y / p["Iz"])
    hi, lo = a + s.max(axis=-1), a + s.min(axis=-1)
    return hi if side > 0 else lo if side < 0 else np.where(hi >= -lo, hi, lo)


FIBRES = (16, 8)                       # the fibres of a section along h, along b (at least)


def section_fibres(sec):
    """A section as fibres: n×3 y, z, area [m, m²] in the axes of the bar, with exactly its A, Iy, Iz; None – a section without a shape."""
    loops = section_loops(sec)
    if loops is None:
        return None
    pr = section_props(sec)
    P = np.vstack(loops)
    z0, z1, b = P[:, 1].min(), P[:, 1].max(), np.ptp(P[:, 0])
    dz = (z1 - z0) / FIBRES[0]
    cut = [z0]
    for z in np.sort(P[:, 1]):                       # (strips between the corners of the outline)
        if z - cut[-1] > 0.12 * dz:
            cut.append(z)
    cut[-1] = z1
    out = []
    for a, c in zip(cut, cut[1:]):
        n = max(int(math.ceil((c - a) / dz - 1e-6)), 1)
        if len(cut) == 2:
            n = 2 * ((n + 1) // 2)
        for k in range(n):
            z = a + (c - a) * (k + 0.5) / n
            y = []
            for q in loops:
                r = np.roll(q, -1, axis=0)
                on = (q[:, 1] <= z) != (r[:, 1] <= z)
                y += (q[on, 0] + (z - q[on, 1]) * (r[on, 0] - q[on, 0]) / (r[on, 1] - q[on, 1])).tolist()
            y.sort()
            for u, v in zip(y[::2], y[1::2]):
                m = max(int(math.ceil((v - u) / (b / FIBRES[1]) - 1e-6)), 1)
                m += m > 1 and m % 2
                out += [(u + (v - u) * (i + 0.5) / m, z, (v - u) / m * (c - a) / n) for i in range(m)]
    F = np.array(out)
    F[:, :2] -= F[:, 2] @ F[:, :2] / F[:, 2].sum()
    al = pr.get("alpha", 0.0)                        # (the principal axes)
    if al:
        F[:, :2] = F[:, :2] @ np.array([[math.cos(al), -math.sin(al)], [math.sin(al), math.cos(al)]])
    # the areas changed a little: exactly A, Iy, Iz of the section
    s = max(np.abs(F[:, :2]).max(), 1e-9)
    q = np.column_stack((np.ones(len(F)), (F[:, 0] / s) ** 2, (F[:, 1] / s) ** 2))
    want = np.array([pr["A"], pr["Iz"] / s ** 2, pr["Iy"] / s ** 2])
    F[:, 2] *= 1 + q @ np.linalg.lstsq(q.T @ (q * F[:, 2:3]), want - q.T @ F[:, 2], rcond=None)[0]
    return F


def same_props(L):
    """Layer → the number of its set of properties (the same for elements with equal ones – a straight bar drawn in
    pieces works as one)."""
    d = {}
    return {k: d.setdefault(json.dumps({a: b for a, b in p.items() if a not in ("mesh", "rel")}, sort_keys=True, default=str), len(d))
            for k, p in L.items()}


def rib_offsets(md, L):
    """Żebro pod płytą: the offsets (global vectors) of the bars of the layers with `zebro` – segment of md.beams → e.
    The top of the section touches the lower face of the plate the bar lies in (the thickest one when several meet
    there); a part of a straight bar beyond the plate keeps the offset of the rest. A wall standing in the plane of
    the bar is not a plate over it; a bar without a plate – no offset."""
    rib = [i for i, (_, _, lay) in enumerate(md.beams)
           if L[lay].get("zebro") and L[lay].get("praca", "pręt") not in BAR_WORK[1:]]
    if not rib:
        return {}
    cls = same_props(L)
    X = np.asarray(md.X, float)
    want = {tuple(sorted(md.beams[i][:2])) for i in rib}
    over = {}
    for nd, lay in md.shells:
        n = None
        for k in range(len(nd)):
            e = tuple(sorted((nd[k - 1], nd[k])))
            if e in want:
                if n is None:
                    n = np.cross(X[nd[1]] - X[nd[0]], X[nd[-1]] - X[nd[0]])
                    n /= np.linalg.norm(n)
                over.setdefault(e, []).append((float(L[lay].get("t", 0.2) or 0.2), n))
    out, at, axis = {}, {}, {}
    for i in rib:
        a, b, lay = md.beams[i]
        R, _ = frame_axes(X[a], X[b])
        axis[i] = R[0]
        for n_ in (a, b):
            at.setdefault((cls[lay], n_), []).append(i)
        best = None
        for t, n in over.get(tuple(sorted((a, b))), ()):
            c = float(n @ R[2])
            if abs(c) >= 0.5 and (best is None or t > best[0]):
                best = (t, n if c > 0 else -n)
        if best is None or math.hypot(R[0][0], R[0][1]) < 1e-6:      # (no plate over a column)
            continue
        t, n = best
        ang = math.radians(float(L[lay].get("angle", 0.0) or 0.0))
        D, _ = frame_axes(X[a], X[b], ang)
        out[i] = -n * (t / 2 + section_top(L[lay].get("sec") or {}, float(n @ D[1]), float(n @ D[2])))
    todo = list(out)
    while todo:                                          # the straight continuation beyond the plate
        i = todo.pop()
        a, b, lay = md.beams[i]
        for n_ in (a, b):
            for j in at[(cls[lay], n_)]:
                if j not in out and abs(axis[i] @ axis[j]) > 0.9999:
                    out[j] = out[i]
                    todo.append(j)
    return out


# ----------------------------------------------------------------------------------------------------------------
# import of the AutoCAD drawing
# ----------------------------------------------------------------------------------------------------------------

UNITS = {"m": 1.0, "cm": 0.01, "mm": 0.001}
INSUNITS = {1: "in", 2: "ft", 4: "mm", 5: "cm", 6: "m"}


def dwg_converter():
    """The program that turns a DWG into a DXF on this computer: ('oda', path) – ODA File Converter, ('acad',
    path) – the AutoCAD console, or None."""
    import glob
    cands = []
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            cands += sorted(glob.glob(os.path.join(base, "ODA", "ODAFileConverter*", "ODAFileConverter.exe")),
                            reverse=True)
        oda = [c for c in cands if os.path.exists(c)]
        if oda:
            return ("oda", oda[0])
        acad = sorted(glob.glob(os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Autodesk",
                                             "AutoCAD 20*", "accoreconsole.exe")), reverse=True)
        if acad:
            return ("acad", acad[0])
    elif sys_platform() == "darwin":
        p = "/Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter"
        if os.path.exists(p):
            return ("oda", p)
    else:
        for p in ("/usr/bin/ODAFileConverter", "/usr/local/bin/ODAFileConverter"):
            if os.path.exists(p):
                return ("oda", p)
    return None


def sys_platform():
    import sys
    return sys.platform


def dwg_to_dxf(path, outdir):
    """DWG → DXF (2018) in outdir; returns the DXF path or raises FemError."""
    import subprocess
    conv = dwg_converter()
    if conv is None:
        raise FemError("plik DWG wymaga programu ODA File Converter (bezpłatny) albo AutoCADa na tym komputerze – "
                       "albo zapisz rysunek w AutoCADzie jako DXF")
    kind, exe = conv
    base = os.path.splitext(os.path.basename(path))[0]
    out = os.path.join(outdir, base + ".dxf")
    # (in the temporary folder: the converters write their logs into the working folder)
    kw = dict(capture_output=True, timeout=300, cwd=outdir)
    if os.name == "nt":
        kw["creationflags"] = 0x08000000
    import shutil
    src = os.path.join(outdir, "in")
    os.makedirs(src, exist_ok=True)
    copy = os.path.join(src, os.path.basename(path))      # a copy: the drawing itself never opened or locked
    shutil.copy2(path, copy)
    if kind == "oda":
        subprocess.run([exe, src, outdir, "ACAD2018", "DXF", "0", "1", os.path.basename(path)], **kw)
    else:
        scr = os.path.join(outdir, "save.scr")
        with open(scr, "w", encoding="utf-8") as f:
            f.write('(command "_.SAVEAS" "_DXF" "_V" "2018" "16" "%s")\n' % out.replace("\\", "/"))
        subprocess.run([exe, "/i", copy, "/s", scr], **kw)
    if not os.path.exists(out):
        raise FemError("nie udało się zamienić pliku DWG na DXF – zapisz rysunek w AutoCADzie jako DXF")
    return out


def read_drawing(path, units=None, flatten=0.01, progress=None):
    """The model drawing → raw geometry in metres: dict(lines=[(layer, a, b)], polys=[(layer, pts, closed)],
    faces=[(layer, [loops])], solids=[(layer, [faces])] (flat faces), cyls=[(layer, a, b, r)], breps=[(layer, brep)] (any
    other shape – kayenn_brep), points=[(layer, p)], units, insunits, layers, warnings).
    units – „m” / „cm” / „mm” (None – from $INSUNITS, metres when not set). Blocks are exploded; arcs flattened
    with the chord error `flatten` [m]."""
    import tempfile
    import ezdxf
    from ezdxf import path as ezpath
    import kayenn_brep as kb
    warnings = []
    if path.lower().endswith(".dwg"):
        tmp = tempfile.mkdtemp(prefix="kayenn_dwg_")
        path = dwg_to_dxf(path, tmp)
    try:
        doc = ezdxf.readfile(path)
    except IOError as e:
        raise FemError(f"nie można odczytać pliku: {e}") from e
    except ezdxf.DXFStructureError:
        try:
            from ezdxf import recover
            doc, _ = recover.readfile(path)
            warnings.append("plik DXF był uszkodzony – odczytano po naprawie")
        except Exception as e:
            raise FemError("plik DXF jest uszkodzony") from e
    ins = INSUNITS.get(int(doc.header.get("$INSUNITS", 0) or 0))
    if units is None:
        units = ins if ins in UNITS else "m"
    s = UNITS.get(units, 1.0)
    tol = flatten / s                                # chord error in drawing units
    raw = dict(lines=[], polys=[], faces=[], solids=[], cyls=[], breps=[], points=[], units=units, insunits=ins,
               warnings=warnings)
    msp = doc.modelspace()

    def P(v):
        return (float(v[0]) * s, float(v[1]) * s, float(v[2]) * s)

    def entities(ents, depth=0):
        for e in ents:
            if e.dxftype() == "INSERT" and depth < 8:
                try:
                    yield from entities(e.virtual_entities(), depth + 1)
                except Exception:
                    warnings.append("nie rozbito bloku " + str(e.dxf.get("name", "")))
                continue
            yield e
    n_skip = {}
    for e in entities(msp):
        t = e.dxftype()
        layer = e.dxf.get("layer", "0")
        try:
            if t == "LINE":
                a, b = P(e.dxf.start), P(e.dxf.end)
                if a != b:
                    raw["lines"].append((layer, a, b))
            elif t == "POINT":
                raw["points"].append((layer, P(e.dxf.location)))
            elif t in ("LWPOLYLINE", "POLYLINE", "CIRCLE", "ARC", "ELLIPSE", "SPLINE"):
                if t == "POLYLINE" and (e.is_poly_face_mesh or e.is_polygon_mesh):
                    from ezdxf.render import MeshBuilder
                    mb = MeshBuilder.from_polyface(e) if e.is_poly_face_mesh else None
                    if mb is None:
                        n_skip[t] = n_skip.get(t, 0) + 1
                        continue
                    _mesh_to_raw(raw, layer, [P(v) for v in mb.vertices], mb.faces)
                    continue
                pth = ezpath.make_path(e)
                pts = [P(v) for v in pth.flattening(tol)]
                closed = (t in ("CIRCLE",) or (t == "ELLIPSE" and abs(e.dxf.end_param - e.dxf.start_param -
                                                                       2 * math.pi) < 1e-9) or
                          (t in ("LWPOLYLINE", "POLYLINE") and e.is_closed) or
                          (t == "SPLINE" and e.closed))
                if len(pts) > 1 and np.linalg.norm(np.subtract(pts[0], pts[-1])) < 1e-9 * max(1.0, s):
                    closed = True
                    pts = pts[:-1]
                if len(pts) >= 2:
                    raw["polys"].append((layer, pts, closed and len(pts) >= 3))
            elif t == "3DFACE":
                vs = [P(v) for v in e.wcs_vertices()]
                loop = []
                for v in vs:
                    if not loop or np.linalg.norm(np.subtract(v, loop[-1])) > 1e-12:
                        loop.append(v)
                if len(loop) > 1 and loop[0] == loop[-1]:
                    loop.pop()
                if len(loop) >= 3:
                    raw["faces"].append((layer, [loop]))
            elif t == "MESH":
                _mesh_to_raw(raw, layer, [P(v) for v in e.vertices], list(e.faces))
            elif t in ("3DSOLID", "REGION", "BODY", "SURFACE", "PLANESURFACE"):
                b = kb.read_brep(e, s)
                if t != "3DSOLID":
                    for f in kb.planar_faces(b, flatten):
                        raw["faces"].append((layer, f))
                    continue
                cyl = kb.as_cylinder(b)
                if cyl is not None:                     # (a round solid, kept by its axis)
                    raw["cyls"].append((layer,) + cyl)
                elif kb.is_flat(b):
                    raw["solids"].append((layer, kb.flat_faces(b)))
                else:
                    raw["breps"].append((layer, b))
            else:
                n_skip[t] = n_skip.get(t, 0) + 1
        except (FemError, kb.BrepError) as ex:
            warnings.append(f"{t} na warstwie {layer}: {ex}")
        except Exception as ex:                       # one bad entity does not stop the import
            warnings.append(f"{t} na warstwie {layer}: nie odczytano ({type(ex).__name__})")
    ignored = {"TEXT", "MTEXT", "DIMENSION", "HATCH", "LEADER", "MULTILEADER", "ATTDEF", "ATTRIB", "VIEWPORT",
               "IMAGE", "WIPEOUT", "XLINE", "RAY", "TABLE", "ACAD_TABLE", "OLE2FRAME", "LIGHT", "SUN"}
    other = {k: v for k, v in n_skip.items() if k not in ignored}
    if other:
        warnings.append("pominięto: " + ", ".join(f"{k} ×{v}" for k, v in sorted(other.items())))
    layers = {}
    for key in ("lines", "polys", "faces", "solids", "cyls", "breps", "points"):
        for it in raw[key]:
            d = layers.setdefault(it[0], dict(lines=0, polys=0, closed=0, faces=0, solids=0, cyls=0, points=0))
            d["solids" if key == "breps" else key] += 1
            if key == "polys" and it[2]:
                d["closed"] += 1
    raw["layers"] = layers
    if not layers:
        why = "; ".join(dict.fromkeys(raw.get("warnings", [])))       # (what was in it and why it was not read)
        raise FemError(why[:600] or "rysunek nie zawiera elementów modelu (linii, polilinii, ścian 3D, brył, punktów)")
    return raw


def _mesh_to_raw(raw, layer, V, faces):
    """A MESH / polyface: closed (every edge in two faces) → a solid, otherwise → surface faces (plates)."""
    # coincident vertices merged (ezdxf gives every face of a polyface its own vertices)
    Va = np.asarray(V, float).reshape(-1, 3)
    if len(Va):
        q = np.round(Va / max(1e-9 * float(np.abs(Va).max()), 1e-12)).astype(np.int64)
        _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
        inv = np.asarray(inv).ravel()
        V = [V[i] for i in first]
        faces = [[int(inv[i]) for i in f] for f in faces]
        faces = [[f[i] for i in range(len(f)) if f[i] != f[i - 1]] for f in faces]
    edges = {}
    for f in faces:
        for i in range(len(f)):
            k = tuple(sorted((f[i], f[(i + 1) % len(f)])))
            edges[k] = edges.get(k, 0) + 1
    loops = [[V[i] for i in f] for f in faces if len(f) >= 3]
    if edges and all(c == 2 for c in edges.values()):
        raw["solids"].append((layer, [[lp] for lp in loops]))
    else:
        for lp in loops:
            raw["faces"].append((layer, [lp]))


ROLES = ("pręty", "płyty", "bryły", "podpory", "obciążenia", "otwory", "zagęszczenie", "pomiń")


def guess_role(name, kinds):
    """The default role of a layer from its name and the kinds of its entities."""
    n = name.lower()
    solid_only = (kinds.get("solids") or kinds.get("cyls")) and not (kinds.get("lines") or kinds.get("polys")
                                                                       or kinds.get("faces"))
    for words, role in ((("podp", "supp", "utwier"), "podpory"), (("obc", "load", "sił"), "obciążenia"),
                        (("otw", "open", "hole"), "otwory"), (("zag", "refin", "mesh"), "zagęszczenie"),
                        (("grunt", "soil", "bryl", "bryła", "solid"), "bryły"),
                        (("plyt", "płyt", "strop", "ścian", "scian", "slab", "wall", "shell"), "płyty"),
                        (("pret", "pręt", "bel", "słup", "slup", "żebr", "zebr", "beam", "colu", "bar", "rygl",
                          "zbroj", "rebar", "reinf", "strzem"), "pręty")):
        if any(w in n for w in words):
            return "bryły" if solid_only and role in ("płyty", "pręty") else role    # e.g. a wall drawn as a solid
    if kinds.get("solids") or kinds.get("cyls"):
        return "bryły"
    if kinds.get("faces") or (kinds.get("closed") and kinds.get("closed") == kinds.get("polys")
                              and not kinds.get("lines")):
        return "płyty"
    if kinds.get("lines") or kinds.get("polys"):
        return "pręty"
    return "pomiń"


# ----------------------------------------------------------------------------------------------------------------
# the model: geometry (raw from read_drawing) + layer properties → one conforming mesh → FeModel
# ----------------------------------------------------------------------------------------------------------------

SOIL_WORDS = ("grunt", "soil", "piasek", "glin", "podłoż", "podloz", "nasyp", "zasyp")
SOIL_DEFAULT = "Ps – piasek średnioziarnisty"


def default_spec(raw):
    """A new calculation: layers with the guessed roles and default properties, one load case (self weight)."""
    layers = {}
    for name, kinds in sorted(raw["layers"].items()):
        role = guess_role(name, kinds)
        layers[name] = d = layer_defaults(role)
        n = name.lower()
        if role == "bryły" and any(w in n for w in SOIL_WORDS) and SOIL_DEFAULT in library().soils:
            d.update({k: v for k, v in choose_material(d, mats.SOILS, SOIL_DEFAULT).items() if v is not None})
    soil = any(d["role"] == "bryły" and is_soil(d) for d in layers.values())
    # the element size: 0.5 m, smaller for a thin solid (about a third of its smallest dimension – a beam needs a few
    # elements through its depth), rounded down to 1 / 2 / 5 · 10ⁿ
    size = 0.5
    for layer, faces in raw.get("solids", []):
        if layers.get(layer, {}).get("role") == "bryły":
            P = np.array([q for f in faces for lp in f for q in lp], float)
            if len(P):
                size = min(size, float(np.ptp(P, axis=0).min()) / 3)
    for layer, a, b, rad in raw.get("cyls", []):
        if layers.get(layer, {}).get("role") == "bryły":
            size = min(size, 2 * rad / 3)
    for layer, b in raw.get("breps", []):
        if layers.get(layer, {}).get("role") == "bryły":
            import kayenn_brep as kb
            try:
                d = kb.display(_kayenn_mesh(), b)
            except (RuntimeError, kb.BrepError):
                continue                               # (said while meshing)
            # twice the wall of a hollow solid: 4 V / A
            size = min(size, float((d["hi"] - d["lo"]).min()) / 3, 4 * d["volume"] / max(d["area"], 1e-12) / 3)
    if size < 0.5 and size > 0:
        e = 10 ** math.floor(math.log10(size))
        size = max(m * e for m in (1, 2, 5) if m * e <= size + 1e-12)
    return dict(geom=raw, layers=layers,
                mesh=dict(size=size, quads=True, tol=0.001, order2=True),
                cases=[dict(name="Ciężar własny", gravity=1.0)],
                combos=[], auto_soil=soil)    # the boundaries of soil supported, not of a beam


def layer_defaults(role):
    d = dict(role=role)
    if role == "pręty":
        d.update(mat="C30/37", sec=dict(typ="prostokąt", b=0.3, h=0.5), angle=0.0, ey=0.0, ez=0.0, zebro=False, praca="pręt")
    elif role == "płyty":
        d.update(mat="C30/37", t=0.2)
    elif role == "bryły":
        d.update(mat="C30/37")
    elif role == "okładziny":
        d.update(way=2)
    elif role == "zbrojenie gruntu":
        d.update(tie=dict(kind="geo"))
    elif role == "podpory":
        d.update(fix=[1, 1, 1, 0, 0, 0], k=[0.0] * 6)
    elif role == "obciążenia":
        d.update(loads={})
    elif role == "zagęszczenie":
        d.update(size=0.1, radius=1.0)
    return d


def _plane(pts):
    """Best-fit plane of points: (centre, normal, u, v) and the largest distance from it."""
    P = np.asarray(pts, float)
    c = P.mean(axis=0)
    _, sv, vt = np.linalg.svd(P - c)
    n = vt[2]
    dev = np.abs((P - c) @ n).max()
    return c, n, vt[0], vt[1], dev


def _poly_area2d(uv):
    x, y = uv[:, 0], uv[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _inside2d(pt, uv):
    x, y = pt
    inside = False
    n = len(uv)
    for i in range(n):
        x1, y1 = uv[i]
        x2, y2 = uv[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


MESH_GROWTH = 0.3          # the element size grows by this part of the distance from a small feature / a crack


def plate_regions(loops, tol):
    """Closed planar loops of one layer → plates [(outer, [holes])]: loops in the same plane nested in each other –
    the odd levels are holes."""
    info = []
    for lp in loops:
        c, n, u, v, dev = _plane(lp)
        if n[2] < -1e-9 or (abs(n[2]) <= 1e-9 and (n[0] < -1e-9 or (abs(n[0]) <= 1e-9 and n[1] < 0))):
            n = -n
        info.append((lp, c, n, dev))
    out = []
    used = set()
    groups = []
    for i, (lp, c, n, dev) in enumerate(info):
        for g in groups:
            j = g[0]
            cj, nj = info[j][1], info[j][2]
            if abs(abs(n @ nj) - 1) < 1e-6 and abs((c - cj) @ nj) < max(tol, 1e-9):
                g.append(i)
                break
        else:
            groups.append([i])
    for g in groups:
        c0, n0 = info[g[0]][1], info[g[0]][2]
        ref = np.array([1.0, 0.0, 0.0]) if abs(n0[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        u = ref - n0 * (ref @ n0)
        u /= np.linalg.norm(u)
        v = np.cross(n0, u)
        uvs = {i: np.array([[(np.asarray(p) - c0) @ u, (np.asarray(p) - c0) @ v] for p in info[i][0]]) for i in g}
        area = {i: abs(_poly_area2d(uvs[i])) for i in g}
        depth = {}
        parent = {}
        order = sorted(g, key=lambda i: -area[i])
        for k, i in enumerate(order):
            par = None
            for j in order[:k]:
                if area[j] > area[i] and _inside2d(uvs[i].mean(axis=0), uvs[j]) and \
                        all(_inside2d(q, uvs[j]) for q in uvs[i][:: max(1, len(uvs[i]) // 8)]):
                    par = j                          # the smallest enclosing one wins (later in the order)
            parent[i] = par
            depth[i] = 0 if par is None else depth[par] + 1
        for i in order:
            if depth[i] % 2 == 0:
                holes = [info[j][0] for j in order if parent[j] == i and depth[j] % 2 == 1]
                out.append((info[i][0], holes))
        used.update(g)
    return out


class MeshData:
    """The result of meshing: nodes X (nn×3), elements with their layers, supports / loads on nodes, the
    display data. Built by build_mesh."""

    def __init__(self):
        self.X = None
        self.beams = []                  # (i, j, layer)
        self.shells = []                 # (nodes tuple, layer)
        self.tets = []                   # (10 nodes, layer)
        self.layer_nodes = {}            # layer → {"points": [n], "lines": [(i, j, length)], "areas": {n: area},
        #                                            "beams_on": [beam index], "shells_on": [shell index]}
        self.warnings = []
        self.stats = {}


MESH_MAX_ELEMS = 20e6       # a mesh larger than this is refused (usually wrong units of the drawing)


def _kayenn_mesh():
    """The mesher (Rust module kayenn_mesh)."""
    try:
        import kayenn_mesh
        return kayenn_mesh
    except ImportError as e:
        raise FemError("brak modułu siatkowania kayenn_mesh – zainstaluj program ponownie") from e


def build_mesh(spec, progress=None):
    """One conforming mesh of the model (the KAYENN mesher), parted along the contacts."""
    md = build_mesh_kayenn(spec, progress)
    split_contacts(spec, md)
    return md


# ----------------------------------------------------------------------------------------------------------------
# contact of parts (`rel` of a solid: {place: {mu, gap [mm], on – the loops of a face, None – the whole surface}})
# ----------------------------------------------------------------------------------------------------------------
# The mesh of touching parts has common nodes. Along a contact it is parted: every connected part gets its own nodes there, the faces of
# the solids on both sides make pairs (md.touch) joined by the law of sim.rs – the pressure, the friction, the opening. A plate lying on a solid
# is a part, too (its middle plane on the face of the solid).

TOUCH_MU = 0.3                        # the friction proposed (own assumption – the user gives the right one)
TOUCH_K = 100.0                       # the stiffness of a pressed contact: TOUCH_K · E of the softer part / the size of the element (own assumption)
TET_FACES = ((0, 1, 2, 4, 5, 6), (0, 1, 3, 4, 9, 7), (1, 2, 3, 5, 8, 9), (0, 2, 3, 6, 8, 7))    # the corners, the middles of 01, 12, 20


def _in_loops(P, loops, tol):
    """Which points P lie on a flat face (its loops)."""
    c, n, u, v, _ = _plane([q for lp in loops for q in lp])
    D = P - c
    ok = np.abs(D @ n) <= tol
    x, y, inside = D @ u, D @ v, np.zeros(len(P), bool)
    for lp in loops:
        Q = np.array([[(np.asarray(q, float) - c) @ u, (np.asarray(q, float) - c) @ v] for q in lp])
        for (xa, ya), (xb, yb) in zip(Q, np.roll(Q, -1, axis=0)):
            if ya != yb:
                inside ^= ((ya > y) != (yb > y)) & (x < xa + (y - ya) * (xb - xa) / (yb - ya))
    return ok & inside


def split_contacts(spec, md):
    """Parts the mesh along the contacts; md.touch – [(nodes of the first part ×6, of the second ×6, layers of both, the law)]."""
    L = spec["layers"]
    rel = {k: p["rel"] for k, p in L.items() if p["role"] == "bryły" and p.get("rel")}
    md.touch = []
    if not rel or not md.tets:
        return
    T, lay = np.array([t for t, _ in md.tets], np.int64), [la for _, la in md.tets]
    X = np.asarray(md.X, float)
    tol = max(float((spec.get("mesh") or {}).get("tol", 0.001) or 0.001), 1e-6)
    names = sorted(set(lay))
    num = {k: i for i, k in enumerate(names)}
    lc = np.array([num[k] for k in lay])
    # the faces of the tetrahedra in pairs
    F = np.concatenate([T[:, list(f)] for f in TET_FACES])
    E = np.tile(np.arange(len(T)), 4)
    K = np.sort(F[:, :3], axis=1)
    o = np.lexsort(K.T[::-1])
    same = np.zeros(len(o), bool)
    same[:-1] = (K[o[:-1]] == K[o[1:]]).all(axis=1)
    A, twin = np.concatenate((o[:-1][same[:-1]], o[~same & ~np.roll(same, 1)])), np.full(len(o), -1)
    twin[o[:-1][same[:-1]]] = o[1:][same[:-1]]
    twin[o[1:][same[:-1]]] = o[:-1][same[:-1]]
    sh = {tuple(sorted(n)): k for k, (n, _) in enumerate(md.shells)}
    law = np.full(len(F), -1)                            # the law on the side of every face
    laws = []
    for k, r in rel.items():
        if k not in num:
            continue
        f = np.nonzero((lc[E] == num[k]) & ((twin < 0) | (lc[E[twin]] != num[k])))[0]
        C = X[F[f, :3]].mean(axis=1)
        for at in sorted(r, key=lambda q: q != "all"):   # (a face – over the whole surface)
            on = f if r[at].get("on") is None else f[_in_loops(C, r[at]["on"], 10 * tol)]
            law[on] = len(laws)
            laws.append({q: float(r[at].get(q) or 0.0) for q in ("mu", "gap")})
    cut, glue, plate = [], [], {}                        # the contacts (face a, face b or None, plate or None, law); the faces staying joined
    for a in A[(law[A] >= 0) | (twin[A] >= 0) & (law[twin[A]] >= 0)].tolist():
        b = int(twin[a])
        n = F[a]
        s = sh.get(tuple(sorted((n[0], n[3], n[5]))))
        sides = [q for q in (a, b) if q >= 0]
        if s is not None:
            for q in sides:
                if law[q] >= 0:
                    cut.append((q, None, s, laws[law[q]]))
                else:
                    glue.append((q, s))
            plate[a] = plate[b] = s
        elif b >= 0:
            two = [laws[law[q]] for q in sides if law[q] >= 0]    # (given on both sides – the weaker friction, the larger gap)
            cut.append((a, b, None, dict(mu=min(x["mu"] for x in two), gap=max(x["gap"] for x in two))))
    if not cut:
        return
    N = np.unique(np.concatenate([F[c[0]] for c in cut]))
    here = np.zeros(len(X), bool)
    here[N] = True
    for a in A[here[F[A]].any(axis=1)].tolist():         # (plates lying on the solids beside the contacts)
        if a not in plate and int(twin[a]) not in plate:
            s = sh.get(tuple(sorted((F[a][0], F[a][3], F[a][5]))))
            if s is not None:
                glue += [(q, s) for q in (a, int(twin[a])) if q >= 0]
    # the elements at every node of the contacts
    at = {int(n): dict(t=[], s=[], b=[]) for n in N}
    for e, j in zip(*np.nonzero(here[T])):
        at[int(T[e, j])]["t"].append(int(e))
    for k, (n, _) in enumerate(md.shells):
        for q in n:
            if here[q]:
                at[int(q)]["s"].append(k)
    for k, (i, j, _) in enumerate(md.beams):
        for q in (i, j):
            if here[q]:
                at[int(q)]["b"].append(k)
    apart = {(E[a], E[b]) for a, b, _, _ in cut if b is not None}
    apart |= {(b, a) for a, b in apart}
    cutf = {}                                            # node → the parts at a contact there
    for a, b, s, _ in cut:
        for n in F[a].tolist():
            cutf.setdefault(n, set()).update({("t", int(E[a])), ("s", 0) if s is not None else ("t", int(E[b]))})
    joined = {}
    for q, s in glue:
        for n in F[q].tolist():
            joined.setdefault(n, []).append(int(E[q]))
    tmap, bmap, copies = {}, {}, {}
    new, nn = [], len(X)
    shells_at = {}
    for n, v in at.items():
        up = {("t", e): ("t", e) for e in v["t"]}
        if v["s"]:
            up["s", 0] = ("s", 0)                        # (the plates at a node stay joined)

        def root(q):
            while up[q] != q:
                q = up[q]
            return q

        def join(p, q):
            p, q = root(p), root(q)
            if p != q:
                up[max(p, q)] = min(p, q)
        mine = set(v["t"])
        for e in v["t"]:
            for i in range(4):
                f = i * len(T) + e
                g = int(twin[f])
                if n in F[f] and g >= 0 and E[g] in mine and (e, int(E[g])) not in apart and f not in plate and g not in plate:
                    join(("t", e), ("t", int(E[g])))
        for e in joined.get(n, ()):
            join(("t", e), ("s", 0))
        busy = {root(q) for q in cutf.get(n, ())}
        rest = [q for q in {root(q) for q in up} if q not in busy]
        for q in rest[1:]:                               # (parts away from the contact – joined as they were)
            join(rest[0], q)
        if ("s", 0) in up and root(("s", 0)) not in busy and not any(q[0] == "t" and root(q) == root(("s", 0)) for q in up):
            nb = {m for k in v["s"] for m in md.shells[k][0]} - {n}      # a plate ending here – with the part it goes into
            e = next((e for e in v["t"] if nb & set(T[e].tolist())), v["t"][0])
            join(("t", e), ("s", 0))
        parts = sorted({root(q) for q in up}, key=lambda q: (q[0] != "t", q[1]))
        node = {p: n if k == 0 else nn + len(new) + k - 1 for k, p in enumerate(parts)}
        new += [n] * (len(parts) - 1)
        for e in v["t"]:
            tmap[e, n] = node[root(("t", e))]
        if v["s"]:
            shells_at[n] = node[root(("s", 0))]
        # the bars: with the plates, else with the part they lie in; through the contact – a node of their own
        go = set()
        for k in v["b"]:
            i, j, _ = md.beams[k]
            m = j if i == n else i
            go |= {tmap[e, n] for e in v["t"] if m in T[e]}
        if v["b"]:
            if v["s"]:
                k_ = shells_at[n]
            elif len(go) > 1 and len(v["b"]) > 1:
                k_ = nn + len(new)
                new.append(n)
            else:
                k_ = min(go) if go else n
            for k in v["b"]:
                bmap[k, n] = k_
        # which node an element has here (its supports and loads)
        for e in v["t"]:
            copies.setdefault(n, {}).setdefault(lay[e], tmap[e, n])
        for k in v["s"]:
            copies.setdefault(n, {}).setdefault(md.shells[k][1], shells_at[n])
        for k in v["b"]:
            copies.setdefault(n, {}).setdefault(md.beams[k][2], bmap[k, n])
    md.X = np.vstack([X, X[new]]) if new else X
    for a, b, s, w in cut:
        fa = F[a].tolist()
        na = [tmap[int(E[a]), n] for n in fa]
        nb = [shells_at[n] if b is None else tmap[int(E[b]), n] for n in fa]
        q = X[T[E[a], :4]].mean(axis=0) - X[fa[0]]
        if np.dot(np.cross(X[fa[1]] - X[fa[0]], X[fa[2]] - X[fa[0]]), q) > 0:      # (the normal out of the first part)
            na, nb = ([x[i] for i in (0, 2, 1, 5, 4, 3)] for x in (na, nb))
        md.touch.append((na, nb, lay[E[a]], md.shells[s][1] if b is None else lay[E[b]], w))
    for e in {e for e, _ in tmap}:
        md.tets[e] = (tuple(tmap.get((e, n), n) for n in md.tets[e][0]), md.tets[e][1])
    for k in {k for v in at.values() for k in v["s"]}:
        md.shells[k] = (tuple(shells_at.get(n, n) for n in md.shells[k][0]), md.shells[k][1])
    for k in {k for k, _ in bmap}:
        i, j, la = md.beams[k]
        md.beams[k] = (bmap.get((k, i), i), bmap.get((k, j), j), la)
    # the supports and loads: to the nodes of their element; a support of a place alone – to every part there
    on = {x["layer"]: x["on"] for x in spec.get("parts") or () if x.get("layer")}
    count = {}
    for n in new:
        count.setdefault(n, [n])
    for d in (tmap, bmap):
        for (_, n), k in d.items():
            if k not in count.setdefault(n, [n]):
                count[n].append(k)
    for n, k in shells_at.items():
        if k not in count.setdefault(n, [n]):
            count[n].append(k)
    for layer, ln in md.layer_nodes.items():
        el = on.get(layer) or layer.partition(":")[2].partition("/")[0]
        every = L.get(layer, {}).get("role") == "podpory"

        def to(n):
            c = copies.get(n)
            return [n] if c is None else [c[el]] if el in c else count[n] if every else [shells_at.get(n, n)]    # (a load drawn over a plate on a solid – on the plate)
        ln["points"] = [k for n in ln["points"] for k in to(n)]
        ln["lines"] = [([(to(i)[0], to(j)[0]) for i, j in pq], {k: x / len(to(n)) for n, x in w.items() for k in to(n)}) for pq, w in ln["lines"]]
        ln["areas"] = {k: x / len(to(n)) for n, x in ln["areas"].items() for k in to(n)}
    md.stats["nodes"] = len(md.X)


def _touch(md, fe):
    """The contacts of the mesh for Rust: the nodes, the axes with the stiffness, the laws."""
    if not getattr(md, "touch", None):
        return
    n = np.array([a + b for a, b, *_ in md.touch], np.int64)
    X = np.asarray(md.X, float)
    P = X[n[:, :3]]
    u = P[:, 1] - P[:, 0]
    w = np.cross(u, P[:, 2] - P[:, 0])
    A = np.linalg.norm(w, axis=1) / 2
    w /= 2 * A[:, None]
    u /= np.linalg.norm(u, axis=1)[:, None]
    stiff = {}
    for p, la in list(zip(fe.tet_p, fe.layer_of_tet)) + [(s["p"], la) for s, la in zip(fe.shells, fe.layer_of_shell)]:
        stiff.setdefault(la, p["E"])
    size = {}                                        # (one stiffness of a pair of parts: the pressure must not follow the size of a triangle)
    for (_, _, a, b, _), s in zip(md.touch, np.sqrt(2 * A).tolist()):
        size.setdefault(frozenset((a, b)), []).append(s)
    kn = np.array([TOUCH_K * min(stiff[a], stiff[b]) / (sum(size[frozenset((a, b))]) / len(size[frozenset((a, b))])) for _, _, a, b, _ in md.touch])
    fe.touch = dict(n=n, p=np.column_stack([w, u, np.cross(w, u), kn, kn / 2, A]), law=np.array([[v["mu"], v["gap"] * 1e-3] for *_, v in md.touch]),
                    lay=[(a, b) for _, _, a, b, _ in md.touch])


def cancel_mesh():
    """Interrupts a meshing in progress (another thread): it ends with FemError „przerwano”."""
    try:
        _kayenn_mesh().cancel()
    except Exception:
        pass


def _orient_shells(md):
    """The shell normals along +Z (horizontal), else +X, else +Y."""
    X = md.X
    for kk in (3, 4):
        ks = [k for k, (nd, _) in enumerate(md.shells) if len(nd) == kk]
        if not ks:
            continue
        P = X[np.array([md.shells[k][0] for k in ks])]
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) if kk == 3 else np.cross(P[:, 2] - P[:, 0],
                                                                                 P[:, 3] - P[:, 1])
        a = np.abs(n)
        j = np.where(a[:, 2] >= 0.7 * a.max(axis=1), 2, np.where(a[:, 0] >= a[:, 1], 0, 1))
        for k in np.asarray(ks)[n[np.arange(len(ks)), j] < 0]:
            nd, layer = md.shells[k]
            md.shells[k] = (tuple(reversed(nd)) if len(nd) == 3 else (nd[0], nd[3], nd[2], nd[1]), layer)


def _tet10_detj(X, T):
    """det J of every TET10 at its 4 Gauss points (ne×4)."""
    return _a(_kayenn_mesh().tet_detj(_b(X), _b(T, np.uint32)), -1, 4)


def _mesh_error(ex, layer="", hint=""):
    if str(ex) == "przerwano":
        return FemError("obliczenia przerwane")
    where = f" – element {layer}" if layer else ""
    return FemError(f"siatkowanie nie powiodło się ({ex}{where}) – sprawdź geometrię lub zmień rozmiar elementu{hint}")


def build_mesh_kayenn(spec, progress=None):
    """The own mesher (kayenn_mesh, Rust): bars and plates of every layer in one conforming mesh – the plates
    grouped by planes, the intersection lines of plates, the crossings of bars and edges, points on lines / in plates
    joined; openings removed; the size field of the layers, the refinements, the local feature size and the cracks;
    frontal–Delaunay plates, quadrilaterals along the boundary directions; solids – quadratic tetrahedra (TET10)
    with the bars inside them embedded. Returns MeshData."""
    import kayenn_brep as kb
    km = _kayenn_mesh()
    km.reset_cancel()
    say(progress, "mesh", "geometria i przecięcia elementów", 0.0)
    raw, L, mo = spec["geom"], spec["layers"], spec["mesh"]
    tol = float(mo.get("tol", 0.001) or 0.001)
    h = float(mo.get("size", 0.5) or 0.5)
    md = MeshData()
    warn = md.warnings

    def role(layer):
        return L.get(layer, {}).get("role", "pomiń")
    owners = []                                       # (kind, layer, mass)

    def owner(kind, layer, mass):
        owners.append((kind, layer, float(mass)))
        return len(owners) - 1
    lines, polys, points, refine, solids = [], [], [], [], []

    def ref_size(layer):
        pr = L[layer]
        return min(float(pr.get("size", h / 4) or h / 4), h), max(float(pr.get("radius", 1.0) or 0.0), 0.0)
    # lines: bars, line supports / loads; refinement lines
    segs = []
    for layer, a, b in raw["lines"]:
        segs.append((layer, a, b))
    for layer, p_, closed in raw["polys"]:
        r = role(layer)
        if r == "pręty" or (r in ("podpory", "obciążenia", "zagęszczenie") and not closed):
            for i in range(len(p_) - (0 if closed else 1)):
                segs.append((layer, p_[i], p_[(i + 1) % len(p_)]))
    for layer, a, b in segs:
        r = role(layer)
        a, b = tuple(map(float, a)), tuple(map(float, b))
        if r == "zagęszczenie":
            s_, rad = ref_size(layer)
            refine.append((1, [a, b], s_, rad))
        elif r in ("pręty", "podpory", "obciążenia"):
            kind = {"pręty": "bar", "podpory": "sup", "obciążenia": "load"}[r]
            lines.append((a, b, owner(kind, layer, np.linalg.norm(np.subtract(b, a)))))
    # areas: plates, surface supports / loads, openings; refinement areas
    loops_by = {}
    for layer, p_, closed in raw["polys"]:
        if closed and role(layer) in ("płyty", "podpory", "obciążenia", "otwory", "zagęszczenie"):
            loops_by.setdefault(layer, []).append(p_)
    regions = []
    for layer, lps in loops_by.items():
        for outer, holes in plate_regions(lps, tol):
            regions.append((layer, [outer] + holes))
    for layer, loops in raw["faces"]:
        if role(layer) in ("płyty", "podpory", "obciążenia", "otwory", "zagęszczenie"):
            regions.append((layer, loops))
    for layer, loops in regions:
        c, n, u, v, dev = _plane([q for lp in loops for q in lp])
        if dev > 10 * tol:
            warn.append(f"element {layer}: pominięto powierzchnię (wielokąt nie jest płaski)")
            continue
        lps = [[tuple(float(x) for x in (np.asarray(q, float) - n * ((np.asarray(q, float) - c) @ n))) for q in lp]
               for lp in loops]
        r = role(layer)
        if r == "zagęszczenie":
            s_, rad = ref_size(layer)
            refine.append((2, lps[0], s_, rad))
            continue
        uv = np.array([[(np.asarray(q) - c) @ u, (np.asarray(q) - c) @ v] for q in lps[0]])
        area = abs(_poly_area2d(uv))
        kind = {"płyty": "plate", "podpory": "sup", "obciążenia": "load", "otwory": "open"}[r]
        polys.append((lps, owner(kind, layer, area), kind == "open"))
    for layer, p_ in raw["points"]:
        r = role(layer)
        p_ = tuple(map(float, p_))
        if r == "zagęszczenie":
            s_, rad = ref_size(layer)
            refine.append((0, [p_], s_, rad))
        elif r in ("podpory", "obciążenia"):
            points.append((p_, owner({"podpory": "sup", "obciążenia": "load"}[r], layer, 0.0)))
    for layer, faces in raw.get("solids", []):
        if role(layer) != "bryły":
            continue
        P = np.array([q for f in faces for lp in f for q in lp], float)
        fl = [[[tuple(map(float, q)) for q in lp] for lp in f] for f in faces]
        solids.append((fl, owner("solid", layer, float(np.prod(np.ptp(P, axis=0)))), []))
    # solids with curved faces: divided into flat facets of about the element size, the nodes moved onto the true
    # surfaces after meshing
    curved = []                                       # (brep, owner, size)
    round_ = [(layer, kb.cylinder_brep(a, b, float(rad))) for layer, a, b, rad in raw.get("cyls", [])
              if role(layer) == "bryły" and np.linalg.norm(np.subtract(b, a)) > tol and rad > tol]
    round_ += [(layer, b) for layer, b in raw.get("breps", []) if role(layer) == "bryły"]
    for layer in L:                                   # 3D solids are meshed only as solids
        if role(layer) in ("pręty", "płyty") and any(q[0] == layer for k in ("solids", "cyls", "breps")
                                                       for q in raw.get(k) or []):
            warn.append(f"bryły 3D warstwy „{layer}” pominięte – warstwa ma rolę „{role(layer)}”; aby je policzyć, "
                        "zmień rolę na „bryły”")
    for layer, b in round_:
        try:
            vol = kb.display(km, b)["volume"]
        except (RuntimeError, kb.BrepError) as ex:
            raise _mesh_error(ex, layer) from ex
        curved.append((b, owner("solid", layer, vol), min(h, float(L[layer].get("mesh") or h)), layer))
    if not any(k in ("bar", "plate", "solid") for k, *_ in owners):
        raise FemError("model nie zawiera elementów konstrukcji – zaznacz geometrię i wybierz Pręt, Płyta lub Bryła")
    osize = [float(L[o[1]].get("mesh") or 0.0) if o[0] in ("bar", "plate", "solid") else 0.0 for o in owners]
    est = sum(o[2] / max(min(h, osize[i] or h), 1e-9) ** 2 for i, o in enumerate(owners) if o[0] == "plate") + \
        sum(o[2] / max(min(h, osize[i] or h), 1e-9) for i, o in enumerate(owners) if o[0] == "bar") + \
        sum(6 * o[2] / max(min(h, osize[i] or h), 1e-9) ** 3 for i, o in enumerate(owners) if o[0] == "solid")
    if est > MESH_MAX_ELEMS:
        raise FemError(f"siatka miałaby około {est:,.0f} elementów – rozmiar elementu jest za mały względem modelu "
                       "(sprawdź jednostki rysunku)".replace(",", " "))
    cp = mo.get("_crack_pts")
    size_pts = [tuple(map(float, q)) for q in np.asarray(cp, float).reshape(-1, 4)] if cp else []
    say(progress, "mesh", "geometria i przecięcia elementów", 0.0)
    NO = 0xFFFFFFFF
    best = None                                       # ((elements left on flat facets, straight edges), result, X, faces, tets)
    # again: finer on the curves; the short intersections of overlapping curved solids kept (a smaller tolerance)
    for fine, tf in ((1.0, 1.0), (0.8, 1e-3), (0.6, 1e-3), (0.36, 1e-3)) if curved else ((1.0, 1.0),):
        surf, sol, sizes, tl = [], list(solids), list(size_pts), tol      # surf – the true surfaces of the facets
        try:
            fl = kb.solid_facets(km, [(b, hl) for b, _, hl, _ in curved], fine) if curved else []
            for (b, o, _, _), fs in zip(curved, fl):
                sol.append(([f for f, _ in fs], o, [len(surf) + b["f"][i][0] for _, i in fs]))
                surf += [km.Surface(k, d) for k, d in b["s"]]
                e = min(float(np.linalg.norm(np.array(lp) - np.roll(np.array(lp), -1, axis=0), axis=1).min())
                        for f, _ in fs for lp in f)
                tl = min(tl, max(e / 5 * tf, 1e-7))
                planes = {i for i, f in enumerate(b["f"]) if b["s"][f[0]][0] == "plane"}
                sizes += [tuple(q) for q in kb.strip_sizes([f for f in fs if f[1] not in planes], h).tolist()]
            if 30 * len(sizes) > MESH_MAX_ELEMS:
                raise kb.BrepError("zbyt wiele elementów przy zakrzywionych ścianach")
            res = km.mesh_surfaces(lines, polys, points, osize, refine, sizes, h, tl, growth=MESH_GROWTH,
                                   quads=bool(mo.get("quads", True)), full_quad=bool(mo.get("full_quad", False)),
                                   features=bool(mo.get("features", True)), smooth=5, solids=sol)
            if curved and 0 < len(res["tets"]) and dict(res["stats"]).get("tet quality min", 1.0) < 1e-6:
                raise kb.BrepError("zdegenerowane elementy przy zakrzywionych ścianach")
        except Exception as ex:
            if best is not None and str(ex) != "przerwano":
                break
            if str(ex) == "przerwano" or not curved or fine < 0.5:
                hint = " – bryły, które nachodzą na siebie, połącz lub odejmij w AutoCADzie" if len(curved) + len(solids) > 1 \
                    and str(ex) != "przerwano" else ""
                raise _mesh_error(ex, ", ".join(sorted({c[3] for c in curved})), hint) from ex
            continue
        X = np.frombuffer(res["X"], np.float64).reshape(-1, 3).copy()
        faces = np.frombuffer(res["faces"], np.uint32).reshape(-1, 8)
        tets = np.frombuffer(res["tets"], np.uint32).reshape(-1, 11)
        left, stiff = 0, 0.0
        if surf and len(tets):
            rs = [[-10 - o for o in ow if o <= -10] for ow in res["regions"]]      # the surfaces of the solid faces
            on = np.array([len(x) for x in rs])[faces[:, 7]] * (faces[:, 4] != NO)
            ks = np.nonzero(on)[0]
            rows = np.repeat(ks, on[ks])
            left, stiff = kb.project_mesh(surf, X, tets[:, :10].astype(np.int64),
                                   faces[rows][:, [0, 1, 2, 4, 5, 6]].astype(np.int64),
                                   np.array([k for i in ks for k in rs[faces[i, 7]]], np.int64), _tet10_detj, TET10_EDGES)
        bad = (left, stiff if stiff > 0.02 else 0.0)
        if best is None or bad < best[0]:
            best = (bad, res, X, faces, tets)
        if left <= 0.02 * len(tets) and stiff <= 0.02:
            break
    (left, _), res, X, faces, tets = best
    if left:
        warn.append(f"zakrzywione ściany: {left} elementów pozostawiono z płaskimi ścianami (zmniejsz rozmiar elementu)")
    say(progress, "mesh", f"{len(X)} węzłów", 1.0)
    bars = np.frombuffer(res["bars"], np.uint32).reshape(-1, 4)
    pts = np.frombuffer(res["points"], np.uint32).reshape(-1, 2)
    regs = [[o for o in ow if o >= 0] for ow in res["regions"]]
    warn.extend(res["warnings"])
    md.X = X

    def ln_of(layer):
        return md.layer_nodes.setdefault(layer, dict(points=[], lines=[], areas={}, beams_on=[], shells_on=[]))
    rbar, rline = {}, {}
    for i, ow in enumerate(regs):
        cand = [owners[o] for o in ow if owners[o][0] == "bar"]
        if cand:
            rbar[i] = min(cand, key=lambda c: c[2])
        rline[i] = [owners[o][1] for o in ow if owners[o][0] in ("sup", "load")]
    for a, b, c, r in bars.tolist():
        if r in rbar:
            for p_, q_ in ([(a, b)] if c == NO else [(a, c), (c, b)]):     # on a tet edge – two bars
                md.beams.append((p_, q_, rbar[r][1]))
        for layer in rline.get(r, ()):
            l_ = float(np.linalg.norm(X[a] - X[b]))
            if c == NO:
                ln_of(layer)["lines"].append(([(a, b)], {a: l_ / 2, b: l_ / 2}))
            else:                                    # LINE3: consistent weights 1/6, 2/3, 1/6
                ln_of(layer)["lines"].append(([(a, c), (c, b)], {a: l_ / 6, c: 2 * l_ / 3, b: l_ / 6}))
    rplate, rarea = {}, {}
    for i, ow in enumerate(regs):
        cand = [owners[o] for o in ow if owners[o][0] == "plate"]
        if cand:
            rplate[i] = min(cand, key=lambda c: c[2])[1]
        rarea[i] = [owners[o][1] for o in ow if owners[o][0] in ("sup", "load")]
    tri = faces[:, 3] == NO
    quad6 = tri & (faces[:, 4] != NO)                 # a triangle on a solid face: TRI6
    fr = faces[:, 7].astype(np.int64)
    for k, f in enumerate(faces[:, :7].tolist()):
        layer = rplate.get(fr[k])
        if layer is None:
            continue
        if quad6[k]:
            n6 = f[:3] + f[4:7]
            for sub in ((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5)):
                md.shells.append((tuple(n6[j] for j in sub), layer))
        else:
            md.shells.append((tuple(f[:3]) if tri[k] else tuple(f[:4]), layer))
    if any(rarea.values()):                          # surface supports / loads: the area per node
        q4 = np.where(tri[:, None], faces[:, [0, 1, 2, 0]], faces[:, :4]).astype(np.int64)
        P = X[q4]
        A = np.where(tri, 0.5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1),
                     0.5 * np.linalg.norm(np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1]), axis=1))
        for r, layers in rarea.items():
            if not layers:
                continue
            sel = np.nonzero(fr == r)[0]
            for k in sel:
                if quad6[k]:                         # TRI6 of a solid face: consistent weights – flat: corners 0, mids A/3
                    nd = faces[k, [0, 1, 2, 4, 5, 6]].astype(np.int64)
                    w = tri6_weights(X[nd][None])[0]
                    w[np.abs(w) <= 1e-9 * A[k]] = 0.0        # (the corners stay: a support holds them, too)
                else:
                    nd = q4[k, :3] if tri[k] else q4[k]
                    w = np.full(len(nd), A[k] / len(nd))
                for layer in layers:
                    aw = ln_of(layer)["areas"]
                    for qn, wq in zip(nd.tolist(), w.tolist()):
                        aw[qn] = aw.get(qn, 0.0) + wq
    for n_, r in pts:
        for o in regs[int(r)]:
            if owners[o][0] in ("sup", "load"):
                ln_of(owners[o][1])["points"].append(int(n_))
    rsolid = {}
    for i, ow in enumerate(regs):
        cand = [owners[o] for o in ow if owners[o][0] == "solid"]
        if cand:
            rsolid[i] = min(cand, key=lambda c: c[2])[1]
    for row in tets.tolist():
        layer = rsolid.get(row[10])
        if layer is not None:
            md.tets.append((tuple(row[:10]), layer))
    _orient_shells(md)
    st = dict(res["stats"])
    md.stats = dict(nodes=len(X), beams=len(md.beams), shells=len(md.shells), tets=len(md.tets),
                    order2=bool(len(md.tets)), engine="kayenn", time=st.get("total", 0.0))
    if len(md.tets):
        md.stats["tet_quality"] = (round(st.get("tet quality min", 0.0), 3), round(st.get("tet quality mean", 0.0), 3))
    return md


def layer_fct(pr):
    """The tensile strength [MPa] of a layer of a cracking material (key „pekanie”: on, fct – empty → ft of the
    material), or None."""
    pk = pr.get("pekanie") or {}
    if not pk.get("on"):
        return None
    v = pk.get("fct")
    if v in (None, ""):
        try:
            v = layer_material(pr).get("ft")
        except FemError:
            v = None
    v = mats.num(v)
    return v if v and v > 0 else None


def layer_fy(pr):
    """The yield strength [MPa] of the material of a solid: typed (key „plast”: fy), else of the material; None – not known."""
    v = mats.num((pr.get("plast") or {}).get("fy"))
    if v is None:
        v = mats.num(layer_material(pr).get("fy"))
        if v is None and pr.get("mat") != OWN_MAT:       # (chosen before the strength was kept with it)
            v = mats.num((library().find(pr.get("mat"))[1] or {}).get("fy"))
    return v


def layer_law(pr):
    """The law of a yielding solid, plate or bar (key „plast”: on, fy, H [MPa]) for sim.rs: (1, fy, H, 0) – von Mises, (2, c, φ, ψ) – Mohr–Coulomb [kPa, rad];
    None – elastic."""
    pl = pr.get("plast") or {}
    if pr.get("role") not in ("bryły", "płyty", "pręty") or not pl.get("on"):
        return None
    g, name = soil_of(pr), pr.get("mat", MATERIAL_DEFAULT)
    if pr["role"] != "bryły" and (g is not None or pr["role"] == "płyty" and plane_state(pr) == PLANE_STATES[1]):
        raise FemError(f"{name}: uplastycznienie płyty w płaskim stanie odkształcenia (gruntu) – zamodeluj ją jako bryłę" if pr["role"] == "płyty" else
                       f"{name}: uplastycznienie pręta wymaga materiału z granicą plastyczności fy")
    if g is not None:
        try:
            q = mats.soil_params(g)
        except mats.MatError as ex:
            raise FemError(f"{name}: {ex}") from ex
        if q["undrained"]:
            if q["sund"] is None:
                raise FemError(f"{name}: grunt bez odpływu – podaj wytrzymałość cu")
            return (2, q["sund"], 0.0, 0.0)
        if q["sphi"] is None or q["sc"] is None:
            raise FemError(f"{name}: do uplastycznienia podaj kąt tarcia φ i spójność c gruntu")
        if q["sphi"] == 0 and q["sc"] == 0:
            raise FemError(f"{name}: grunt bez wytrzymałości (φ = 0 i c = 0)")
        return (2, q["sc"], math.radians(q["sphi"]), math.radians(q["spsi"]))
    fy = layer_fy(pr)
    if fy is None or fy <= 0:
        raise FemError(f"{name}: do uplastycznienia podaj granicę plastyczności fy")
    return (1, fy * 1000.0, max(mats.num(pl.get("H"), 0.0), 0.0) * 1000.0, 0.0)


# ----------------------------------------------------------------------------------------------------------------
# bars in solids with a slip (key „bond” of a bar: on, own, tau [kPa], mu, s [mm], k, warunki, base [kPa])
# ----------------------------------------------------------------------------------------------------------------
# The bar gets its own nodes at the mesh nodes along it, joined to those of the solid: across the bar – stiffly, along it – by the shear on its surface
# (perimeter · length) after a curve over the slip. The strength: typed – tau + mu · σn, any two materials; ribbed bars in concrete – fib Model Code 2010, Table 6.1-1 (pull-out);
# in a soil – k · (c + σn · tan φ) with the pressure σn of the soil on the bar. The end of a bar inside a solid may bear on it (base).

BOND_K = 2 / 3                        # the part of the strength of the soil on the surface of a bar (own assumption)
BOND_G = 10.0                         # the stiffness of the bond in a soil: BOND_G · G / d (own assumption: its slip small against the soil's)
BOND_BASE = 30.0                      # the same of the base
BOND_S = 0.1                          # [mm] the slip at a typed strength (outside soils)
BOND_ACROSS = 10.0                    # the stiffness across the bar, times that along it
BOND_COND = ("dobre", "inne")         # the bond conditions of Table 6.1-1
MC_S = (0.01, 0.03, 0.08, 0.2, 0.4, 0.7, 1.0)    # the points of the rising branch, parts of s1


def mc_bond(fcm, d, cond="dobre"):
    """The bond of ribbed bars, fib Model Code 2010, Table 6.1-1, pull-out: (the strength [kPa], [(slip [m], part of it)])."""
    good = cond != BOND_COND[1]
    tm, s1, s2 = (2.5 if good else 1.25) * math.sqrt(fcm) * 1000.0, *((1.0, 2.0) if good else (1.8, 3.6))
    s3 = max(0.6 * d * 1000.0, s2 + 2.0)             # the clear distance of the ribs ~ 0.6 d (own assumption)
    return tm, [(x * s1 * 1e-3, x ** 0.4) for x in MC_S] + [(s2 * 1e-3, 1.0), (s3 * 1e-3, 0.4)]


def perimeter(sec):
    """The perimeter of a section on which a solid holds it [m]: a circle, otherwise the rectangle around the section."""
    p = section_props(sec)
    return math.pi * p["h"] if sec.get("typ", "prostokąt") in ("koło", "rura") else 2 * (p["h"] + p["b"])


def own_bond(pr):
    """Is the strength of the bond given by the user (the adhesion, the friction), not taken from the materials?"""
    b = pr.get("bond") or {}
    return bool(b.get("own")) or any(mats.num(b.get(q)) is not None for q in ("tau", "mu"))


def bond_law(pr, solid):
    """The bond of a bar in a solid (layer properties): dict(k – elastic stiffness [kPa/m], c [kPa], f, red, curve [(plastic slip, part)], src, d)."""
    b, sec = pr.get("bond") or {}, pr.get("sec") or {}
    per = perimeter(sec)
    if per <= 0:
        raise FemError("przyczepność pręta: podaj wymiary przekroju")
    d = per / math.pi
    tau, s = mats.num(b.get("tau")), mats.num(b.get("s"))
    m, name, g = layer_material(solid), solid.get("mat", MATERIAL_DEFAULT), soil_of(solid)
    G = m["G"]
    flat = [(0.0, 1.0)]
    if own_bond(pr):
        tau, mu = max(tau or 0.0, 0.0), max(mats.num(b.get("mu"), 0.0), 0.0)
        if tau + mu <= 0:
            raise FemError(f"połączenie pręta z bryłą ({pr.get('mat')} – {name}): podaj przyczepność albo współczynnik tarcia")
        k = tau / (s * 1e-3) if s and tau else BOND_G * G / d if g is not None or mu else tau / (BOND_S * 1e-3)
        return dict(k=k, c=tau, f=mu, red=False, curve=flat, src="typed", d=d, G=G)
    if g is not None:
        _, c, phi, _ = layer_law(dict(solid, plast=dict(on=True)))
        r = mats.num(b.get("k"), BOND_K)
        return dict(k=BOND_G * G / d, c=r * c, f=r * math.tan(phi), red=True, curve=flat, src="soil", d=d, G=G, part=r)
    x = re.match(r"C(\d+)/\d+", str(name))
    ribbed = re.match(r"B\d", str(pr.get("mat", "")))
    if not x or not ribbed:
        raise FemError(f"połączenie pręta z bryłą ({pr.get('mat')} – {name}): program nie zna wytrzymałości na styku tych materiałów – podaj własną: "
                       "przyczepność i współczynnik tarcia")
    tm, P = mc_bond(float(x[1]) + 8.0, d, b.get("warunki"))
    k = tm * P[0][1] / P[0][0]
    curve = [(max(sl - tm * f / k, 0.0), f) for sl, f in P]
    return dict(k=k, c=tm, f=0.0, red=False, curve=curve, src="mc", d=d, G=G,
                soft=0.5 * tm / (0.5 ** 2.5 * P[6][0]))       # (the secant at a half of the strength – for the cracking analysis)


TET_MID = ((0, 1), (1, 2), (2, 0), (0, 3), (2, 3), (1, 3))       # the edges of TET10 in the order of their midside nodes


def _sink(md, fe):
    """The bars inside solids (fe.sunk) – on an edge of the mesh that is not on the surface of the solids."""
    if not len(fe.tets) or not fe.beams:
        return
    T, own = fe.tets, {}
    for m, (a, b) in enumerate(TET_MID):                 # midside node → its edge, a solid
        k, i = np.unique(T[:, 4 + m], return_index=True)
        for q, e in zip(k.tolist(), i.tolist()):
            own.setdefault(q, (int(T[e, a]), int(T[e, b]), e))
    F = [((0, 1, 2), (4, 5, 6)), ((0, 1, 3), (4, 9, 7)), ((1, 2, 3), (5, 8, 9)), ((0, 2, 3), (6, 8, 7))]
    C = np.sort(np.concatenate([T[:, list(c)] for c, _ in F]), axis=1)
    _, at, cnt = np.unique(C, axis=0, return_index=True, return_counts=True)
    skin = set(np.concatenate([T[:, list(m)] for _, m in F])[at[cnt == 1]].reshape(-1).tolist())
    for bi, b in enumerate(fe.beams):
        for n, c in (b["n"], b["n"][::-1]):
            e = own.get(n)
            if e is not None and c in e[:2] and n not in skin:
                fe.sunk.append((bi, fe.layer_of_tet[e[2]], float(fe.tet_p[e[2]].get("gamma", 0.0))))
                break


def _bonds(spec, md, fe):
    """Own nodes of the bars with a slip in solids, their joints and bonds. At a node: the parts of a straight bar belong together, ends of bars – too;
    bars that only cross each other are not connected. A bar joined there to a plate or to a bar held by the solid without a slip keeps the node of the mesh."""
    L = spec["layers"]
    if not len(fe.tets) or not any(pr["role"] == "pręty" and (pr.get("bond") or {}).get("on") for pr in L.values()):
        return
    T, X = fe.tets, np.asarray(md.X, float)
    edge, nn = {}, len(X)
    for m, (a, b) in enumerate(((0, 1), (1, 2), (2, 0), (0, 3), (2, 3), (1, 3))):
        for c in (a, b):
            k, i = np.unique(np.minimum(T[:, c], T[:, 4 + m]) * nn + np.maximum(T[:, c], T[:, 4 + m]), return_index=True)
            for q, e in zip(k.tolist(), i.tolist()):
                edge.setdefault(q, e)
    inside = lambda i, j: edge.get(min(i, j) * nn + max(i, j))
    at, bonded, held = {}, {}, set()
    for si, (i, j, lay) in enumerate(md.beams):
        bi = fe.seg_beam[si]
        i, j = fe.beams[bi]["n"]
        if (bi, i) in at.get(i, ()):
            continue                                     # (a segment of a merged cable)
        for n in (i, j):
            at.setdefault(n, []).append((bi, n))
        e = inside(i, j)
        if e is not None:
            if (L[lay].get("bond") or {}).get("on"):
                bonded[bi] = e
            else:
                held.add(bi)
    if not bonded:
        return
    # the surface of the solids (a bar ending there does not bear on them)
    F = np.sort(np.concatenate([T[:, list(f)] for f in ((0, 1, 2), (0, 1, 3), (1, 2, 3), (0, 2, 3))]), axis=1)
    u, cnt = np.unique(F, axis=0, return_counts=True)
    skin, plates = set(np.unique(u[cnt == 1]).tolist()), {n for s in fe.shells for n in s["n"]}
    away = lambda bi, n: X[fe.beams[bi]["n"][1] if fe.beams[bi]["n"][0] == n else fe.beams[bi]["n"][0]] - X[n]
    new, laws, base, moves = [], {}, [], []
    for n, q in sorted(at.items()):
        bars = [b for b, _ in q]
        if n in plates or not any(b in bonded for b in bars):
            continue
        dirs = {b: away(b, n) / fe.beams[b]["L"] for b in bars}
        left, runs = list(bars), []
        while left:
            b = left.pop(0)
            o = next((c for c in left if float(dirs[b] @ dirs[c]) < -1 + 1e-6), None)
            if o is not None:
                left.remove(o)
                runs.append([b, o])
            else:
                runs.append([b])
        ends = [r[0] for r in runs if len(r) == 1]
        groups = [r for r in runs if len(r) == 2]
        if ends:
            if groups:
                groups[0] += ends
            else:
                groups.append(ends)
        for g in groups:
            on = [b for b in g if b in bonded]
            if not on or any(b in held for b in g):
                continue
            k = nn + len(new)
            new.append(n)
            fe.own.setdefault(n, []).append((k, set(g)))
            moves += [(b, n, k) for b in g]
            for b in on:
                base.append((b, n, k, len(g) == 1 and n not in skin))
    fe.X = np.vstack([fe.X, X[new]])
    crack = _crack_model(fe)
    j0 = len(fe.joints)
    K = np.zeros((len(new), 3, 3))
    lay_of = fe.layer_of_beam
    for b, n, k, tip in base:
        lay, sol = lay_of[b], fe.layer_of_tet[bonded[b]]
        if (lay, sol) not in laws:
            laws[lay, sol] = bond_law(L[lay], L[sol])
        w, bm = laws[lay, sol], fe.beams[b]
        t = (X[bm["n"][1]] - X[bm["n"][0]]) / bm["L"]
        per = math.pi * w["d"]
        a, k0 = per * bm["L"] / 2, w["soft"] if crack and w.get("soft") else w["k"]
        tt = np.outer(t, t)
        K[k - nn] += a * k0 * (tt + BOND_ACROSS * (np.eye(3) - tt))
        cv = (w["curve"] + [w["curve"][-1]] * 12)[:12]
        fe.bonds.append(dict(bar=b, end=int(bm["n"][1] == n), j=j0 + k - nn, base=False, src=w["src"],
                             v=[j0 + k - nn, *t, a, k0, w["c"], w["f"], w["red"], 0.0, *[v for p in cv for v in p]]))
        qb = mats.num((L[lay].get("bond") or {}).get("base"))
        if tip and qb:
            A, o = bm["p"]["A"], -t if bm["n"][0] == n else t
            kb = BOND_BASE * w["G"] / w["d"]
            K[k - nn] += A * kb * tt
            fe.bonds.append(dict(bar=b, end=int(bm["n"][1] == n), j=j0 + k - nn, base=True, src="base",
                                 v=[j0 + k - nn, *o, A, kb, qb, 0.0, 0.0, 1.0, *[0.0, 1.0] * 12]))
    for k, n in enumerate(new):
        k6 = np.zeros((6, 6))
        k6[:3, :3] = K[k]
        fe.joints.append((n, nn + k, k6))
    for b, n, k in moves:
        fe.beams[b]["mn"] = fe.beams[b].get("mn", fe.beams[b]["n"])
        fe.beams[b]["n"] = tuple(k if v == n else v for v in fe.beams[b]["n"])
    # the soil within a pile stays elastic (its line would yield the soil at once in a fine mesh)
    C = X[T[:, :4]].mean(axis=1)
    if any(p.get("law", (0,))[0] == 2 for p in fe.tet_p):
        stiff = {}
        for b in bonded:
            bm = fe.beams[b]
            i, j = bm.get("mn", bm["n"])
            r = laws.get((lay_of[b], fe.layer_of_tet[bonded[b]]), dict(d=0.0))["d"] / 2
            t = np.clip((C - X[i]) @ (X[j] - X[i]) / bm["L"] ** 2, 0, 1)
            for e in np.nonzero(np.linalg.norm(C - X[i] - t[:, None] * (X[j] - X[i]), axis=1) < r)[0].tolist():
                p = fe.tet_p[e]
                if p.get("law", (0,))[0] == 2:
                    fe.tet_p[e] = stiff.setdefault(id(p), {k_: v for k_, v in p.items() if k_ != "law"})


def crack_points(fe, results):
    """(x, y, z, size) of the cracked elements of the results – where the next mesh is refined (the size halved)."""
    out = {}
    X = fe.X
    for r in results:
        ct = getattr(r, "crack_tet", None)
        if ct is not None:
            for e in np.nonzero(ct[1].any(axis=1))[0]:
                P = X[np.asarray(fe.tets[e])[:4]]
                h = np.mean([np.linalg.norm(P[i] - P[j]) for i in range(4) for j in range(i + 1, 4)])
                out[("t", int(e))] = (*P.mean(axis=0), 0.5 * h)
        cs = getattr(r, "crack_shell", None)
        if cs is not None:
            for e in np.nonzero(cs[1].any(axis=1))[0]:
                P = X[list(fe.shells[e]["n"])]
                h = np.mean([np.linalg.norm(P[i] - P[(i + 1) % len(P)]) for i in range(len(P))])
                out[("s", int(e))] = (*P.mean(axis=0), 0.5 * h)
    return [list(map(float, v)) for v in out.values()]


# ---------------------------------------------------------------------------------------------- linear buckling
# (K + α·K_G(σ)) φ = 0: K_G – the geometric stiffness of the forces of a linear solution (bars: the axial force,
# shells: the membrane forces, solids: the stresses); α_cr – the factor of that load at which the structure buckles
# (EN 1993-1-1 5.2.1: αcr), φ – the buckling mode. Solved as the largest μ = 1/α of −K_G φ = μ K φ (K positive
# definite – Lanczos with the factorised K).
MODES = 3                                          # the number of modes of the buckling / vibration analysis by default
MODES_MAX = 50
# the kinds of the analysis are separate: spec["analysis"] = "buckling" | "modal" (none – the statics) – what is computed;
# spec["analyses"] = {"buckling" | "modal": the number of modes}; spec["mass"] – load_masses
GRAVITY = 9.81                                     # [m/s²] the masses from the unit weights


def _mode_shape(fe, phi, name):
    """Results of a mode: the shape phi with the largest translation 1 mm, no forces."""
    nn, nb, ns = len(fe.X), len(fe.beams), len(fe.shells)
    U6 = _a(phi, nn, 6)
    big = np.sqrt((U6[:, :3] ** 2).sum(axis=1).max())
    if big > 0:
        U6 = U6 * (1e-3 / big)
        i = np.unravel_index(np.argmax(np.abs(U6[:, :3])), (nn, 3))
        if U6[i] < 0:
            U6 = -U6
    r = Results(name, U6.copy(), np.zeros((nn, 6)))
    r.F = np.zeros((nn, 6))
    r.beam_end = np.zeros((nb, 12))
    r.beam_q = np.zeros((nb, 3))
    r.shell = np.zeros((ns, 8))
    r.solid = None if not len(fe.tets) else np.zeros((len(fe.tets), 10, 6))
    fe._fill_dropped(r)
    return r


def buckling(fe, loads, nmodes=3, progress=None):
    """The buckling modes of every load: loads – [Results] (cases and combinations of a linear solution). Returns
    [Results] of the modes: U – the mode (the largest translation 1 mm), r.buckling = dict(alpha, load, mode);
    a load with no compression – no modes (r.buckling of a None alpha)."""
    say(progress, "buckling", "przygotowanie", 0.0)
    m = fe._fact_m
    if m is None or not m.ready:
        m = fe._model()
        with _rust():
            m.factor()
    L = np.array([b["L"] for b in fe.beams])
    out = []
    for ri, r in enumerate(loads):
        say(progress, "buckling", r.name, ri / len(loads))
        N = -r.beam_end[:, 0] - r.beam_q[:, 0] * L / 2.0             # the mean axial forces (+ tension)
        with _rust():
            modes = m.buckling(_b(N), _b(r.shell[:, :3]), _b(r.solid) if len(fe.tets) else b"", int(max(nmodes, 1)))
        for got, (mu, phi) in enumerate(modes, 1):
            out_r = _mode_shape(fe, phi, f"αcr,{got} – {r.name}")
            out_r.buckling = dict(alpha=1.0 / mu, load=r.name, mode=got)
            out.append(out_r)
        if not modes:
            fe.buckling_none = getattr(fe, "buckling_none", []) + [r.name]
    return out


# ------------------------------------------------------------------------------------------------ natural vibrations
def load_masses(fe, factors):
    """The masses of the vertical loads of the cases, factors {case name: factor} – the self weight of a case left out (the
    mass of the elements is always whole): (of 1 m of the bars, of 1 m² of the shells, at the nodes, upward) [t]. The loads
    of one place are summed first; what then acts upwards has no mass (upward – True, there was such a load)."""
    qb, qs, P = np.zeros(len(fe.beams)), np.zeros(len(fe.shells)), np.zeros(len(fe.X))
    for c in fe.cases:
        k = float(factors.get(c.name, 0.0) or 0.0)
        if not k:
            continue
        for bi, q in c.beam_q:
            qb[bi] -= k * q[2]
        for bi, a, b in c.beam_lin:                      # (a trapezoid – to the ends of the bar)
            i, j = fe.beams[bi]["n"]
            L = fe.beams[bi]["L"]
            P[i] -= k * L * (2 * a[2] + b[2]) / 6
            P[j] -= k * L * (a[2] + 2 * b[2]) / 6
        for si, q in c.shell_q:
            qs[si] -= k * q[2]
        for n, v in c.nodal.items():
            P[n] -= k * v[2]
    top = max((float(np.abs(a).max()) for a in (qb, qs, P) if len(a)), default=0.0)
    up = any(bool(np.any(a < -1e-9 * top)) for a in (qb, qs, P))
    return (*(np.maximum(a, 0.0) / GRAVITY for a in (qb, qs, P)), up)


class NoMass(FemError):
    """The vibrations of a model without a mass."""


def modal(fe, nmodes=MODES, progress=None, factors=None):
    """The natural vibrations K φ = ω² M φ (undamped, the unloaded structure): M – the consistent mass of the elements
    from their unit weights and of the vertical loads of the cases (factors – load_masses). fe.mass = (the mass of the
    elements, of the loads) [t]. Returns [Results] of the modes, the lowest first: U – the shape (the largest translation
    1 mm), r.modal = dict(freq [Hz], omega [rad/s], period [s], mode)."""
    say(progress, "modal", "macierze sztywności i mas", 0.0)
    m = fe._fact_m if fe._fact_m is not None else fe._model()
    if not m.n:
        raise FemError("model nie ma swobodnych stopni swobody")
    mb = np.maximum(fe.bar_weights(), 0.0) / GRAVITY
    ms = np.array([s["p"].get("gamma", 0.0) * s["p"]["t"] / GRAVITY for s in fe.shells], float)
    mt = np.array([p.get("gamma", 0.0) / GRAVITY for p in fe.tet_p], float)
    lb, ls, mp, up = load_masses(fe, factors or {})
    if not any(np.any(a > 0) for a in (mb, ms, mt, lb, ls, mp)):
        raise NoMass("drgania własne: model nie ma masy – podaj ciężar objętościowy materiału albo masę z obciążeń")
    own = -float(fe.case_loads(m, LoadCase("", 1.0))[1].reshape(-1, 6)[:, 2].sum()) / GRAVITY
    extra = LoadCase("")
    extra.beam_q = [(i, (0, 0, -v)) for i, v in enumerate(lb) if v]
    extra.shell_q = [(i, (0, 0, -v)) for i, v in enumerate(ls) if v]
    fe.mass = (own, float(mp.sum()) - float(fe.case_loads(m, extra)[1].reshape(-1, 6)[:, 2].sum()))
    mb, ms = mb + lb, ms + ls
    if not m.ready:
        fe.check_free(m)
        say(progress, "modal", f"rozkład układu równań ({m.n} niewiadomych)", 0.1)
        with _rust():
            m.factor()
    say(progress, "modal", "częstotliwości i postacie drgań", 0.4)
    with _rust():
        got = m.modal(_b(mb), _b(ms), _b(mt), _b(mp), int(max(nmodes, 1)))
    if not got:
        raise NoMass("drgania własne: nie znaleziono postaci drgań")
    out = []
    for k, (mu, phi) in enumerate(got, 1):
        om = 1.0 / math.sqrt(mu)
        f = om / (2 * math.pi)
        r = _mode_shape(fe, phi, f"f{k}")
        r.modal = dict(freq=f, omega=om, period=1.0 / f, mode=k)
        out.append(r)
    notes = []
    if any(b["p"].get("work", "pręt") in ("cięgno", "ściskany") for b in fe.beams):
        notes.append("cięgna i pręty tylko ściskane – jak zwykłe pręty osiowe (pracują w obie strony, bez wstępnego "
                     "naciągu)")
    if _crack_model(fe):
        notes.append("materiał niezarysowany")
    if _plast_model(fe):
        notes.append("materiał sprężysty – bez uplastycznienia")
    if fe.touch:
        notes.append("części w kontakcie – jak połączone sprężyście (nie odrywają się i nie przesuwają)")
    if up:
        notes.append("obciążenia skierowane w górę nie dają masy – pominięte")
    fe.modal_notes = notes
    return out


def solve_model(spec, md=None, progress=None, done=None):
    """Mesh (unless md is given), build and solve the model: (md, fe, results). Only the analysis spec["analysis"] is computed
    (the statics by default): the vibrations need no statics, the buckling – the statics of a linear model first. done =
    (fe, results) of this model solved before: its results stay, only what is missing is computed. The results: the load
    cases, then the modes."""
    kind = spec.get("analysis") or "static"
    fe, res = done or (None, [])
    if fe is None:
        _check_bare(spec)
        if md is None:
            md = build_mesh(spec, progress)
        say(progress, "matrix", f"model: {len(md.X)} węzłów")
        fe = build_fe(spec, md)
        fe.large, fe.limit = bool(spec.get("large")), spec.get("limit")
        fe.extra_done, fe.static_done = {}, False
    res = settle(spec, fe, res)
    if kind not in ("slope", *FIELDS):
        _check_supports(fe)
    if kind not in FIELDS:
        import kayenn_field
        kayenn_field.load_cases(spec, md, fe, progress)
    try:
        if not getattr(fe, "static_done", True) and (kind == "static" or kind == "buckling" and not
                                                     nonlinear_model(fe)):
            fe0 = fe
            md, fe, stat = _solve_static(spec, md, progress, fe)
            if fe is not fe0:                        # (another mesh – refined at the cracks: the modes are to be computed again)
                fe.extra_done, res = {}, []
            fe.static_done, res = True, stat + res
        return md, fe, _add_analyses(spec, fe, res, progress, md)
    finally:
        fe._fact_m = None                            # (the factorisation of a large model takes gigabytes)


def slope_of(spec, fe, md, progress=None):
    """The stability of a soil section (kayenn_slope): [Results] – the shape of the collapse, r.slope – the factor of safety and the
    rest."""
    import kayenn_slope
    out = []
    for d in kayenn_slope.study(spec, md, fe, progress):     # (the characteristic values, the design ones of Eurocode 7)
        phi = np.zeros((len(fe.X), 6))
        phi[:, :3] = d["U"][:d["nn"], :1] * d["h"] + d["U"][:d["nn"], 1:] * np.array([0.0, 0.0, 1.0])
        r = _mode_shape(fe, phi.reshape(-1), "EC7 – stateczność" if d["ec7"] else f"FS – {d['load']}")
        if float((r.U * phi).sum()) < 0:             # (a collapse has a direction)
            r.U = -r.U
        r.slope = {k: v for k, v in d.items() if k not in ("U", "us")}
        out.append(r)
    return out


def computed(spec, fe, res):
    """Are the results of the chosen analysis (spec["analysis"]) there."""
    kind = spec.get("analysis") or "static"
    if kind == "static":
        return bool(getattr(fe, "static_done", True)) and bool(res)
    return (getattr(fe, "extra_done", None) or {}).get(kind) == wanted(spec).get(kind)


def wanted(spec):
    """The analyses with modes and everything their results depend on: {kind: a text}."""
    out = {}
    for k, n in sorted((spec.get("analyses") or {}).items()):
        out[k] = json.dumps([int(n), sorted((spec.get("mass") or {}).items()) if k == "modal" else
                             [[c["name"], sorted((c.get("f") or {}).items())] for c in _buckling_combos(spec)]])
    load = (spec.get("slope") or {}).get("load") or ""
    sl = dict(spec.get("slope") or {})
    sl["ls"] = (sl.get("ls") or {}).get(load)            # (the other combinations do not matter)
    out["stages"] = json.dumps(spec.get("stages") or [])
    for k in FIELDS:
        out[k] = json.dumps([spec.get(k) or {}, [c for c in spec.get("conds") or () if c["field"] == k]])
    out["slope"] = json.dumps([spec.get("water"), spec.get("ties"), sl, next((sorted((c.get("f") or {}).items()) for c in spec.get("combos") or () if c["name"] == load), None)])
    return out


def _buckling_combos(spec):
    """The combinations the buckling is computed for – not those of the serviceability limit states."""
    return [c for c in spec.get("combos") or () if c.get("ls") not in ("char", "freq", "quasi") and not c.get("pat")]


def combos_ready(fe, spec):
    """Are the combinations of the spec there without a new solution: a linear model – always (sums of the cases), a
    nonlinear or cracking one – those solved together with the cases."""
    if not nonlinear_model(fe) or not getattr(fe, "static_done", True):
        return {c["name"] for c in spec["cases"]} <= {c.name for c in fe.cases}
    keys = {fe._combo_key(c.get("f") or {}) for c in spec.get("combos") or ()} - {()}
    return keys <= set(getattr(fe, "_combos", None) or {})


def settle(spec, fe, res):
    """The results without the modes computed with other data."""
    want = wanted(spec)
    fe.extra_done = {k: v for k, v in (getattr(fe, "extra_done", None) or {}).items() if want.get(k) == v}
    return [r for r in res if not (getattr(r, "buckling", None) and "buckling" not in fe.extra_done or
                                   getattr(r, "modal", None) and "modal" not in fe.extra_done or
                                   getattr(r, "slope", None) and "slope" not in fe.extra_done or
                                   getattr(r, "stage", None) and "stages" not in fe.extra_done or
                                   getattr(r, "field", None) and r.field["kind"] not in fe.extra_done)]


def _add_analyses(spec, fe, res, progress=None, md=None):
    """The results res with the missing modes of the chosen analysis. What cannot be analysed (a nonlinear model – no buckling, no mass – no
    vibrations) – a note (fe.buckling_none, fe.modal_error), the statics stay."""
    want, n = wanted(spec), spec.get("analyses") or {}
    stat = [r for r in res if not any(getattr(r, k, None) for k in ("buckling", "modal", "slope", "stage", "field"))]
    got = {k: [r for r in res if getattr(r, k, None)] for k in ("buckling", "modal", "slope", "stage")}
    field = {k: [r for r in res if getattr(r, "field", None) and r.field["kind"] == k] for k in FIELDS}
    k = spec.get("analysis")
    if k in FIELDS and k not in fe.extra_done:
        import kayenn_field
        field[k] = kayenn_field.solve(spec, md, fe, k, progress)
        fe.extra_done[k] = want[k]
    if spec.get("analysis") == "stages" and "stages" not in fe.extra_done:
        got["stage"] = fe.solve_stages(spec, progress)
        fe.extra_done["stages"] = want["stages"]
    if spec.get("analysis") == "slope" and "slope" not in fe.extra_done:
        got["slope"] = slope_of(spec, fe, md, progress)
        fe.extra_done["slope"] = want["slope"]
    for k in ("buckling", "modal"):
        if k != spec.get("analysis") or k not in want or k in fe.extra_done:
            continue
        nm = min(max(int(n[k]), 1), MODES_MAX)
        if k == "buckling":
            fe.buckling_none = []
            if nonlinear_model(fe):
                fe.buckling_none = ["nonlinear"]
            else:
                got[k] = _buckling_of(spec, fe, stat, nm, progress)
        else:
            fe.modal_error = None
            try:
                got[k] = modal(fe, nm, progress, spec.get("mass"))
            except NoMass as ex:
                fe.modal_error = str(ex)
        fe.extra_done[k] = want[k]
    return stat + got["buckling"] + got["modal"] + got["slope"] + got["stage"] + [r for k in FIELDS for r in field[k]]


def _check_supports(fe):
    if not fe.fix and not fe.spring:
        raise FemError("model nie ma podpór – zaznacz punkty, krawędzie lub ściany i wybierz Podpora albo włącz podparcie brzegów brył")


def _check_bare(spec):
    if spec.get("bare"):
        n = ", ".join(str(i) for i in spec["bare"][:8]) + (" …" if len(spec["bare"]) > 8 else "")
        raise FemError(f"okładzina {n} ma obciążenie, ale nie leży na żadnym pręcie, który mógłby je przejąć – dodaj w jej płaszczyźnie "
                       "rygle albo płatwie")


def _solve_static(spec, md=None, progress=None, ready=None):
    """The load cases: (md, fe, results). A model with cracking concrete is
    solved again on a mesh refined at the cracks of the previous pass (spec mesh "crack_refine" passes; the size at
    the cracked elements halved each time) – the cracks localise in small elements. ready – the element model of md."""
    _check_bare(spec)
    mo = spec.setdefault("mesh", {})
    passes = int(mo.get("crack_refine", CRACK_REFINE) or 0)
    for k in range(passes + 1):
        if md is None:
            md = build_mesh(spec, progress)
        say(progress, "matrix", f"model: {len(md.X)} węzłów" + (f" (zagęszczenie przy rysach {k}/{passes})" if k else ""))
        fe = ready if k == 0 and ready is not None else build_fe(spec, md)
        fe.large, fe.limit = bool(spec.get("large")), spec.get("limit")
        import kayenn_field
        kayenn_field.load_cases(spec, md, fe, progress)
        res = fe.solve(progress, spec.get("combos") if k == passes else ())
        if k == passes or not _crack_model(fe):
            return md, fe, res
        pts = crack_points(fe, [r for r in res if getattr(r, "cracking", False)])
        if not pts:
            return md, fe, res
        spec = dict(spec, mesh=dict(mo, _crack_pts=pts))
        mo = spec["mesh"]
        md = None
    return md, fe, res


# ---------------------------------------------------------------------------------------------- the results cache
# A solved model (mesh, element model, results) is kept on the disk under a key made of the model spec and the code
# of this module: opening a calculation that was solved before and not changed since shows the results at once.
CACHE_VER = "9"


def _code_tag():
    try:
        sha = hashlib.sha256()
        for name in (__file__, mats.__file__,
                     *(os.path.join(os.path.dirname(os.path.abspath(__file__)), n) for n in ("kayenn_brep.py", "kayenn_slope.py", "kayenn_field.py")),
                     _kayenn_mesh().__file__):
            with open(name, "rb") as f:
                sha.update(f.read())
        return sha.hexdigest()[:16]
    except Exception:
        return "v" + CACHE_VER


def cache_key(spec):
    """The key of the results of a model: the spec (sorted JSON) and the code that solves it."""
    # (what is left out – settle, combos_ready; the conditions of a field – unless a load case takes its result)
    used = {f for c in spec.get("cases") or () for k, f in (("heat", "heat"), ("water", "seep")) if c.get(k)}
    conds = [c for c in spec.get("conds") or () if c["field"] in used]
    spec = {k: v for k, v in spec.items() if k not in ("analysis", "analyses", "mass", "combos", "slope", "stages", "water", "ties", "conds") and
            not (k in FIELDS and k not in used)}
    if conds:
        spec["conds"] = conds
    spec = dict(spec, cases=sorted(spec.get("cases") or (), key=lambda c: c["name"]))    # (their order changes nothing)
    txt = json.dumps(spec, sort_keys=True, default=str, ensure_ascii=False)
    for name, pr in sorted((spec.get("layers") or {}).items()):     # (a material may come from the database)
        if pr.get("role") in ("pręty", "płyty", "bryły"):
            try:
                txt += f"|{name}:{sorted(layer_material(pr).items(), key=str)}"
            except FemError:
                pass
    return hashlib.sha256((CACHE_VER + _code_tag() + txt).encode("utf-8")).hexdigest()[:32]


def _plain(obj):
    """A copy of an object without the attributes that cannot be stored (the solver, the cracking state)."""
    o = object.__new__(type(obj))
    for k, v in vars(obj).items():
        if k.startswith("_fact"):
            o.__dict__[k] = None
            continue
        try:
            pickle.dumps(v, protocol=5)
        except Exception:
            continue
        setattr(o, k, v)
    return o


def cache_save(folder, spec, md, fe, res, limit=2 * 1024 ** 3):
    """Store the solved model; the oldest files go when the folder grows over limit bytes."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, cache_key(spec) + ".pkl")
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        pickle.dump(dict(ver=CACHE_VER, md=md, fe=_plain(fe), res=res), f, protocol=5)
    os.replace(tmp, path)
    files = []
    for n in os.listdir(folder):
        q = os.path.join(folder, n)
        try:
            st = os.stat(q)
            files.append((st.st_mtime, st.st_size, q))
        except OSError:
            pass
    tot = sum(s for _, s, _ in files)
    for _, s, q in sorted(files):
        if tot <= limit or q == path:
            continue
        try:
            os.remove(q)
            tot -= s
        except OSError:
            pass
    return path


def cache_load(folder, spec):
    """(md, fe, res) of the spec solved before, or None."""
    path = os.path.join(folder, cache_key(spec) + ".pkl")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as f:
            d = pickle.load(f)
        if d.get("ver") != CACHE_VER:
            return None
        if not combos_ready(d["fe"], spec):
            return None
        os.utime(path)                                  # (recently used – kept longest)
        return d["md"], d["fe"], settle(spec, d["fe"], d["res"])
    except Exception:
        return None


def _buckling_of(spec, fe, res, nm, progress=None):
    """The buckling modes of every case and combination (res – the results of the cases)."""
    loads = list(res)
    for cmb in _buckling_combos(spec):
        try:
            loads.append(combine(fe, res, cmb["name"], cmb.get("f") or {}))
        except Exception:
            pass
    return buckling(fe, loads, nm, progress)


def build_fe(spec, md):
    """The finite element model of the mesh: element properties from the layers, supports, load cases."""
    L = spec["layers"]
    fe = FeModel(md.X)
    fe.layer_of_beam = []
    fe.layer_of_shell = []
    fe.layer_of_tet = []
    cache = {}

    def props(layer):
        sec = L[layer].get("sec") or {}
        key = layer
        if key in cache:
            return cache[key]
        pr = L[layer]
        m = layer_material(pr)
        r = pr["role"]
        if r == "pręty":
            sp = section_props(sec)
            turn = sp.pop("alpha", 0.0)                # the principal axes of an angle / a Z section
            sp = {k: sp[k] for k in ("A", "Iy", "Iz", "J", "Asy", "Asz", "h", "b")}
            work = pr.get("praca", "pręt")
            if work not in BAR_WORK:
                work = "pręt"
            truss = work != "pręt"
            p = dict(E=m["E"], G=m["G"], gamma=m["gamma"], angle=math.radians(float(pr.get("angle", 0.0) or 0.0)) + turn,
                     ey=0.0 if truss else float(pr.get("ey", 0.0) or 0.0),
                     ez=0.0 if truss else float(pr.get("ez", 0.0) or 0.0), work=work, edge=section_edge(sec), **sp)
            ns = pr.get("nosnosc") or {}
            lim = {k: float(ns[k]) for k in LIMIT_KEYS if ns.get(k) not in (None, "") and float(ns[k]) > 0}
            if ns.get("fy") not in (None, "") and float(ns["fy"]) > 0:      # the yield strength [MPa] → N [kN]
                for k in ("Nt", "Nc"):
                    lim.setdefault(k, float(ns["fy"]) * 1000.0 * sp["A"])
            if truss:
                lim.pop("My", None)
                lim.pop("Mz", None)
            if lim:
                p["limits"] = lim
                p["fail"] = ns.get("po") if ns.get("po") in FAIL_MODES else "zerwanie"
            law = layer_law(pr)
            if law:
                N = law[1] * sp["A"]
                p["plast"] = (law[1], law[2])
                if truss:                              # (the axial force alone)
                    p["limits"] = {k: min(lim.get(k) or N, N) for k in ("Nt", "Nc")}
                    if p["limits"] == dict(Nt=N, Nc=N):
                        p["fail"] = FAIL_MODES[1]
                else:
                    p["fibres"] = section_fibres(sec)
                    if p["fibres"] is None:
                        raise FemError("uplastycznienie pręta: przekrój „własny” nie ma kształtu – wybierz przekrój o znanym kształcie")
                    p["had_limits"] = bool(p.pop("limits", None))
        elif r == "płyty":
            E, nu = m["E"], m["nu"]
            if plane_state(pr) == PLANE_STATES[1]:      # plane strain: the plane-stress formulas with E', ν'
                E, nu = E / (1 - nu * nu), nu / (1 - nu)
            p = dict(E=E, nu=nu, t=float(pr.get("t", 0.2) or 0.2), gamma=m["gamma"])
        else:
            p = dict(E=m["E"], nu=m["nu"], gamma=m["gamma"])
        if r in ("płyty", "bryły"):
            fct = layer_fct(pr)
            if fct:
                p["fct"] = fct * 1000.0                 # [kPa]
        if r != "pręty":
            law = layer_law(pr)
            if law:
                p["law" if r == "bryły" else "plast"] = law if r == "bryły" else (law[1], law[2])
        cache[key] = p
        return p
    fe.seg_beam = []                                  # md.beams segment → fe bar
    fe.dropped = {}                                   # node inside a straight cable → (end a, end b, t)
    chains = _truss_chains(md, L, lambda lay: props(lay).get("work", "pręt") != "pręt")
    ribs = rib_offsets(md, L)
    rib_p = {}

    def bar_props(si, i, j, layer):
        """The properties of a bar; a rib under a plate – with the offset of its place."""
        p = props(layer)
        if si not in ribs:
            return p if not L[layer].get("zebro") or p["work"] != "pręt" else rib_p.setdefault(layer, dict(p, ez=0.0))
        R, _ = frame_axes(md.X[i], md.X[j], p["angle"])
        e = R @ ribs[si]
        key = (layer, round(float(e[1]), 9), round(float(e[2]), 9))
        if key not in rib_p:
            rib_p[key] = dict(p, ey=p["ey"] + float(e[1]), ez=float(e[2]))
        return rib_p[key]
    for si, (i, j, layer) in enumerate(md.beams):
        if (i, j, layer) in chains["skip"]:
            fe.seg_beam.append(chains["skip"][(i, j, layer)])
            continue
        fe.seg_beam.append(len(fe.beams))
        fe.add_beam(i, j, bar_props(si, i, j, layer))
        fe.layer_of_beam.append(layer)
    for (a, b, layer), segs in chains["merged"].items():
        k = len(fe.beams)
        fe.add_beam(a, b, props(layer))
        fe.layer_of_beam.append(layer)
        for sg in segs:
            fe.seg_beam[sg] = k
    for n, v in chains["dropped"].items():
        fe.dropped[n] = v
    for nd, layer in md.shells:
        fe.add_shell(nd, props(layer))
        fe.layer_of_shell.append(layer)
    if md.tets:
        by = {}
        for nd, layer in md.tets:
            by.setdefault(layer, []).append(nd)
        fe.layer_of_tet = []
        for layer, conn in by.items():
            fe.add_tets(conn, props(layer))
            fe.layer_of_tet += [layer] * len(conn)
    fe.info["mesh_size"] = float((spec.get("mesh") or {}).get("size") or 0.0)
    _touch(md, fe)
    _sink(md, fe)
    _bonds(spec, md, fe)
    _hinges(spec, md, fe)
    own_of = {}                                      # (an element, a mesh node) → the own node of this bar there
    for n, q in fe.own.items():
        for k, bars in q:
            for b in bars:
                own_of[fe.layer_of_beam[b], n] = k

    def to_bar(layer, n):
        """The place of a point load or support given on a bar: the node of the bar."""
        return own_of.get((layer.partition(":")[2].partition("/")[0], n), n)
    # supports
    for layer, pr in L.items():
        if pr.get("role") != "podpory" or layer not in md.layer_nodes:
            continue
        ln = md.layer_nodes[layer]
        fix = [bool(v) for v in (pr.get("fix") or [1, 1, 1, 0, 0, 0])]
        k = np.array([float(v or 0.0) for v in (pr.get("k") or [0.0] * 6)])
        springs = np.any(k > 0)
        for n in ln["points"]:
            fe.support(to_bar(layer, n), fix, k if springs else None, layer)
        trib = {}
        for _, w in ln["lines"]:
            for n, l_ in w.items():
                trib[n] = trib.get(n, 0.0) + l_
        for n, l_ in trib.items():
            fe.support(n, fix, k * l_ if springs else None, layer)
        for n, a in ln["areas"].items():
            fe.support(n, fix, k * a if springs else None, layer)
    if spec.get("auto_soil") and len(fe.tets):
        tn = np.unique(fe.tets.reshape(-1))
        P = md.X[tn]
        lo, hi = P.min(axis=0), P.max(axis=0)
        tol = max(float(spec["mesh"].get("tol", 0.001)), 1e-6 * float(np.ptp(P, axis=0).max()))
        for n, p in zip(tn, P):
            f = [False] * 6
            if p[2] - lo[2] < tol:
                f[0] = f[1] = f[2] = True
            if p[0] - lo[0] < tol or hi[0] - p[0] < tol:
                f[0] = True
            if p[1] - lo[1] < tol or hi[1] - p[1] < tol:
                f[1] = True
            if any(f):
                fe.support(int(n), f)
    given = len(fe.sups)
    for n, q in fe.own.items():                      # (a support of the place holds the bars in it, too)
        for k, _ in q:
            if n in fe.fix:
                fe.support(k, fe.fix[n])
    del fe.sups[given:]
    if spec.get("analysis") not in ("slope", *FIELDS):   # (a soil section without supports – the usual ones are assumed)
        _check_supports(fe)
    # load cases
    on_layer = {}                                    # layer → its segments of md.beams / its shells
    if spec.get("parts"):
        for si, (_, _, layer) in enumerate(md.beams):
            on_layer.setdefault(layer, []).append(si)
        for si, layer in enumerate(fe.layer_of_shell):
            on_layer.setdefault(layer, []).append(si)
    beam_pairs, zones = {}, None
    for si, (i, j, _) in enumerate(md.beams):
        beam_pairs[(i, j)] = beam_pairs[(j, i)] = fe.seg_beam[si]
    for c in spec["cases"]:
        if c.get("of"):                              # a part of a case in some zones
            import kayenn_pattern
            zones = zones or kayenn_pattern.Shares(spec, md, fe)
            fe.cases.append(zones.part(next(x for x in fe.cases if x.name == c["of"]), c["name"], c["zones"]))
            continue
        lc = LoadCase(c["name"], float(c.get("gravity", 0.0) or 0.0))
        lc.temp, lc.heat, lc.water = dict(c.get("temp") or {}), c.get("heat"), c.get("water")
        for layer, pr in L.items():
            if pr.get("role") != "obciążenia" or layer not in md.layer_nodes:
                continue
            v = (pr.get("loads") or {}).get(c["name"])
            if not v or not any(float(x or 0.0) for x in v):
                continue
            v = np.array([float(x or 0.0) for x in (list(v) + [0.0] * 6)[:6]])
            ln = md.layer_nodes[layer]
            lc.src = layer.partition(":")[2].partition("/")[0]
            for n in ln["points"]:                   # (a separate point at a bar – the bar is loaded)
                k = to_bar(layer, n)
                lc.add_point(k if k != n or n not in fe.own else fe.own[n][0][0], v)
            for pairs, w in ln["lines"]:
                bis = [beam_pairs.get(pq) for pq in pairs]
                if all(bi is not None for bi in bis):
                    lc.beam_q += [(bi, v[:3]) for bi in dict.fromkeys(bis)]
                else:
                    for n, l_ in w.items():
                        lc.add_force(n, np.concatenate((v[:3] * l_, [0, 0, 0])))
            for n, a in ln["areas"].items():
                if a:
                    lc.add_force(n, np.concatenate((v[:3] * a, [0, 0, 0])))
        for x in spec.get("parts") or ():
            if x["case"] == c["name"]:
                lc.src = x["on"]
                _part_load(x, md, fe, lc, on_layer)
        for n, (a, b, t) in fe.dropped.items():     # a force on a node inside a straight cable → its ends
            if lc.nodal.pop(n, None) is not None:
                for lc.src, d in list(lc.of.items()):
                    v = d.pop(n, None)
                    if v is not None:
                        lc.add_force(a, (1 - t) * v)
                        lc.add_force(b, t * v)
        fe.cases.append(lc)
    return fe


RIGID = 1e4            # the stiffness of a joint across its free directions, times that of the plate


def _hinges(spec, md, fe):
    """Hinges and springs of bars at their nodes (`rel` of a layer: {place: {at, k: 6 values, thru}}, −1 rigid; inside a bar – on both sides of
    the node; thru – the bar goes on, it gets its own node joined with the one of the model) and along the edges of plates (`rel`: [{p: (a, b), k}] – the rotation about the edge free or on a spring [kNm/rad per m]): the elements of the plate
    get their own nodes there, joined with those of the model."""
    L, X = spec["layers"], np.asarray(md.X, float)
    tol = max(float((spec.get("mesh") or {}).get("tol", 0.001) or 0.001), 1e-6)
    bars = {lay: [e for e in pr["rel"].values()] for lay, pr in L.items() if pr["role"] == "pręty" and pr.get("rel")}
    if bars:
        meet = {}                                        # node → how many things hold it: inside a bar alone – released on one side
        for b in fe.beams:
            for n in b["n"]:
                meet[n] = meet.get(n, 0) + 1
        for s in fe.shells:
            for n in s["n"]:
                meet[n] = 9
        for lay, pr in L.items():
            if pr.get("role") == "podpory" and lay in md.layer_nodes:
                ln = md.layer_nodes[lay]
                for n in [*ln["points"], *ln["areas"], *(n for _, w in ln["lines"] for n in w)]:
                    meet[int(n)] = 9
        done = set()
        through = {}                                     # the node of the model → [(the bar, its end, the values)] going on there
        for si, (i, j, lay) in enumerate(md.beams):
            for e in bars.get(lay, ()):
                for k, n in ((0, i), (6, j)):
                    if np.linalg.norm(X[n] - e["at"]) <= tol and fe.beams[fe.seg_beam[si]]["p"]["work"] == "pręt":
                        if e.get("thru"):
                            through.setdefault(int(fe.beams[fe.seg_beam[si]]["n"][k // 6]), []).append((fe.seg_beam[si], k // 6, lay, e["k"]))
                        elif (n, id(e)) not in done or meet.get(n, 0) > 2:
                            done.add((n, id(e)))
                            fe.rel.setdefault(fe.seg_beam[si], np.full(12, -1.0))[k:k + 6] = e["k"]
        _through(fe, through)
    for lay, pr in L.items():
        if pr["role"] != "płyty" or not pr.get("rel"):
            continue
        mine = [s for s, l_ in zip(fe.shells, fe.layer_of_shell) if l_ == lay]
        nodes = np.array(sorted({n for s in mine for n in s["n"]}), int)
        if not len(nodes):
            continue
        p = mine[0]["p"]
        free = {}                                       # node → [(the axis of the edge, spring)]
        for h in pr["rel"]:
            a, b = (np.asarray(q, float) for q in h["p"])
            d = b - a
            ln = float(np.linalg.norm(d))
            u = d / ln
            t = (X[nodes] - a) @ u
            on = (np.linalg.norm(X[nodes] - a - t[:, None] * u, axis=1) <= tol) & (t >= -tol) & (t <= ln + tol)
            k = np.nonzero(on)[0]
            k = k[np.argsort(t[k])]
            s = t[k]
            w = np.zeros(len(k))
            w[:-1] += np.diff(s) / 2
            w[1:] += np.diff(s) / 2
            for n, w_ in zip(nodes[k], w):
                free.setdefault(int(n), []).append((u, float(h["k"] or 0.0) * w_))
        new = {n: len(fe.X) + k for k, n in enumerate(free)}
        fe.X = np.vstack([fe.X, X[list(new)]])
        for s in mine:
            s["n"] = tuple(new.get(n, n) for n in s["n"])
        kt, kr = RIGID * p["E"] * p["t"], RIGID * p["E"] * p["t"] ** 3
        for n, ax in free.items():
            K = np.zeros((6, 6))
            K[:3, :3] = kt * np.eye(3)
            q, sv, _ = np.linalg.svd(np.array([u for u, _ in ax]).T, full_matrices=False)
            q = q[:, sv > 1e-6]
            K[3:, 3:] = kr * (np.eye(3) - q @ q.T) + sum(k * np.outer(u, u) for u, k in ax)
            fe.joints.append((n, new[n], K))


def _through(fe, through):
    """The bars going on through a hinge: an own node of the bar, joined with the node of the model by the values of the hinge in the axes of
    the bar. The segments of one element belong together, those of two (a bar divided there) – when one goes straight on into the other."""
    new = []
    for n, L in through.items():
        out = lambda q: fe.beams[q[0]]["R"][0] * (1 - 2 * q[1])      # (its direction away from the node)
        groups = []
        for q in L:
            g = next((g for g in groups if any(x[2] == q[2] or out(x) @ out(q) < -0.9999 for x in g)), None)
            if g is None:
                groups.append([q])
            else:
                g.append(q)
        for g in groups:
            b, _, _, v = g[0]
            bm = fe.beams[b]
            p, L_ = bm["p"], min(fe.beams[q[0]]["L"] for q in g)
            hard = np.repeat([RIGID * p["E"] * p["A"] / L_, RIGID * 4 * p["E"] * max(p["Iy"], p["Iz"]) / L_], 3)
            v = np.asarray(v, float)
            T = np.kron(np.eye(2), bm["R"])
            own = len(fe.X) + len(new)
            new.append(fe.X[n])
            fe.joints.append((n, own, T.T @ np.diag(np.where(v < 0, hard, v)) @ T))
            fe.loose.append((n, own))
            for q in g:
                bm = fe.beams[q[0]]
                bm["hn"], bm["mn"] = bm.get("hn", bm["n"]), bm.get("mn", bm["n"])
                bm["n"] = tuple(own if e == q[1] else x for e, x in enumerate(bm["n"]))
    if new:
        fe.X = np.vstack([fe.X, new])


def along(path, closed, P):
    """The distances along a line (its points) of the points P."""
    A = np.asarray(path, float)
    if closed:
        A = np.vstack([A, A[:1]])
    d = np.diff(A, axis=0)
    ln = np.linalg.norm(d, axis=1)
    s = np.concatenate(([0.0], np.cumsum(ln)))
    P = np.asarray(P, float).reshape(-1, 3)
    t = np.clip(np.einsum("pkc,kc->pk", P[:, None] - A[None, :-1], d) / ln ** 2, 0.0, 1.0)
    far = np.linalg.norm(A[None, :-1] + t[:, :, None] * d - P[:, None], axis=2)
    k = far.argmin(axis=1)
    r = np.arange(len(P))
    return s[k] + t[r, k] * ln[k]


def _map_load(x, md, fe, lc, on_layer):
    """The pressures of a computed wind / snow (kayenn_envelope: "map") on a bar or a plate."""
    from kayenn_envelope import map_values
    P, q, a = map_values(x)
    seg = on_layer.get(x["on"], [])
    if not seg:
        return
    if P is None:                                        # a bar: every segment of the mesh its mean load
        X = np.asarray(md.X, float)
        ij = np.array([md.beams[si][:2] for si in seg])
        h = np.linalg.norm(X[ij[:, 1]] - X[ij[:, 0]], axis=1)
        L = float(h.sum())
        m = along(x["path"], x.get("closed"), (X[ij[:, 0]] + X[ij[:, 1]]) / 2)
        s = np.linspace(0, L, len(q) + 1)
        C = np.vstack([np.zeros(3), np.cumsum(q * L / len(q), axis=0)])
        at = lambda t: np.stack([np.interp(t, s, C[:, j]) for j in range(3)], axis=1)
        Q = (at(m + h / 2) - at(m - h / 2)) / h[:, None]
        for si, (i, j), v, l_ in zip(seg, ij, Q, h):
            bi = fe.seg_beam[si]
            if fe.beams[bi]["p"]["work"] != "pręt":
                for n in (i, j):
                    lc.add_force(n, np.concatenate((v * l_ / 2, [0, 0, 0])))
            else:
                lc.beam_q.append((bi, v))
        return
    # a plate: the cells cut into pieces not larger than a half of the finite elements
    du, dv = np.asarray(x["du"], float), np.asarray(x["dv"], float)
    k = max(int(math.ceil(2 * max(np.linalg.norm(du), np.linalg.norm(dv)) / max(fe.info["mesh_size"], 1e-6))), 1)
    k = min(k, 12)
    t = (np.arange(k) + 0.5) / k - 0.5
    P = (P[:, None] + np.stack([b * du + c * dv for b in t for c in t])[None]).reshape(-1, 3)
    F = np.repeat(q * (a / k ** 2)[:, None], k * k, axis=0)
    on = np.any(F != 0, axis=1)
    P, F = P[on], F[on]
    sn = np.array([(*n, NO_NODE) if len(n) == 3 else n for n in (fe.shells[i]["n"] for i in seg)], np.int64)
    used, inv = np.unique(sn[sn != NO_NODE], return_inverse=True)
    lo = np.full(sn.shape, NO_NODE, np.int64)
    lo[sn != NO_NODE] = inv.reshape(-1)
    X = np.asarray(fe.X, float)[used]
    with _rust():
        nd, sh = _kayenn_mesh().point_load(_b(X), _b(lo, np.uint32), _b(P), 0.01)
    nd, sh = _a(nd, -1, 4, t=np.uint32).astype(np.int64), _a(sh, -1, 4)
    ok = nd != NO_NODE
    out = np.zeros((len(used), 3))
    for c in range(4):
        i = ok[:, c]
        np.add.at(out, nd[i, c], sh[i, c, None] * F[i])
    miss = np.nonzero(~np.any(ok, axis=1) | (np.abs(np.where(ok, sh, 0).sum(axis=1)) < 1e-9))[0]
    if len(miss):                                        # over an opening, beyond the edge – to the nearest node
        from scipy.spatial import cKDTree
        np.add.at(out, cKDTree(X).query(P[miss])[1], F[miss])
    for n in np.nonzero(np.any(out != 0, axis=1))[0]:
        lc.add_force(int(used[n]), np.concatenate((out[n], [0, 0, 0])))


def _part_load(x, md, fe, lc, on_layer):
    """A load on a part of an element (compile_model of kayenn_model: `parts`)."""
    v = np.array([float(c or 0.0) for c in (list(x["v"]) + [0.0] * 6)[:6]])
    kind = x["kind"]
    if kind == "map":
        return _map_load(x, md, fe, lc, on_layer)
    if kind == "bar":
        w = np.array([float(c or 0.0) for c in (x.get("w") or v[:3])])
        s0, s1 = x["s"]
        X = np.asarray(md.X, float)
        seg = on_layer.get(x["on"], [])
        if not seg:
            return
        ij = np.array([md.beams[si][:2] for si in seg])
        sa, sb = along(x["path"], x.get("closed"), X[ij[:, 0]]), along(x["path"], x.get("closed"), X[ij[:, 1]])
        sm = along(x["path"], x.get("closed"), (X[ij[:, 0]] + X[ij[:, 1]]) / 2)
        h = np.linalg.norm(X[ij[:, 1]] - X[ij[:, 0]], axis=1)
        for si, (i, j), a, b, m, l_ in zip(seg, ij, sa, sb, sm, h):
            up = b > a if abs(abs(b - a) - l_) < 0.5 * l_ else b < a     # (over the start of a closed line)
            a, b = (m - l_ / 2, m + l_ / 2) if up else (m + l_ / 2, m - l_ / 2)
            lo, hi = max(min(a, b), s0), min(max(a, b), s1)
            if hi - lo <= 1e-6:
                continue
            at = lambda s: v[:3] + (w - v[:3]) * min(max((s - s0) / max(s1 - s0, 1e-12), 0.0), 1.0)
            if hi - lo < l_ * (1 - 1e-3):                      # (no node at the end of the load – its mean value)
                qa = qb = (at(lo) + at(hi)) / 2 * (hi - lo) / l_
            else:
                qa, qb = at(a), at(b)
            bi = fe.seg_beam[si]
            if fe.beams[bi]["p"]["work"] != "pręt":            # cables, pinned bars – to the nodes
                lc.add_force(fe.bar_node(bi, i), np.concatenate(((2 * qa + qb) * l_ / 6, [0, 0, 0])))
                lc.add_force(fe.bar_node(bi, j), np.concatenate(((qa + 2 * qb) * l_ / 6, [0, 0, 0])))
            elif np.allclose(qa, qb):
                lc.beam_q.append((bi, qa))
            else:
                lc.beam_lin.append((bi, qa, qb))
        return
    if kind == "force":
        for n in (md.layer_nodes.get(x["layer"]) or {}).get("points", ())[:1]:
            bi = next((fe.seg_beam[s] for s in on_layer.get(x.get("on"), ()) if n in md.beams[s][:2]), None)
            lc.add_point(fe.bar_node(bi, n), v)
        return
    shells = on_layer.get(x["on"], [])
    if not shells:
        return
    sn = np.array([(*n, NO_NODE) if len(n) == 3 else n for n in (fe.shells[k]["n"] for k in shells)], np.int64)
    used, inv = np.unique(sn[sn != NO_NODE], return_inverse=True)
    lo = np.full(sn.shape, NO_NODE, np.int64)
    lo[sn != NO_NODE] = inv.reshape(-1)
    X = np.asarray(fe.X, float)[used]
    M = _kayenn_mesh()
    if kind == "area":
        w = np.array([float(c or 0.0) for c in (x.get("w") or v[:3])])
        g0, g1 = (np.asarray(q, float) for q in x.get("g") or ((0, 0, 0), (0, 0, 0)))
        with _rust():
            f = _a(M.area_load(_b(X), _b(lo, np.uint32), _b(x["p"]), list(x["dir"]), v[:3].tolist(), g0.tolist(),
                               (g1 - g0).tolist(), (w - v[:3]).tolist()), -1, 3)
        for k in np.nonzero(np.any(f != 0, axis=1))[0]:
            lc.add_force(int(used[k]), np.concatenate((f[k], [0, 0, 0])))
        return
    if kind == "line":
        a, b = (np.asarray(q, float) for q in x["p"])
        w = np.array([float(c or 0.0) for c in (x.get("w") or v[:3])])
        ln = float(np.linalg.norm(b - a))
        n = max(8, int(math.ceil(4 * ln / max(fe.info["mesh_size"], 1e-6))))
        c = (np.arange(n)[:, None] + 0.5 + np.array([-1, 1]) * 0.5 / math.sqrt(3)).reshape(-1) / n
        P = a + c[:, None] * (b - a)
        V = np.zeros((2 * n, 6))
        V[:, :3] = (v[:3] + c[:, None] * (w - v[:3])) * ln / (2 * n)
    else:
        P, V = np.asarray(x["p"], float).reshape(1, 3), v.reshape(1, 6)
    with _rust():
        nd, sh = M.point_load(_b(X), _b(lo, np.uint32), _b(P), 0.01)
    nd, sh = _a(nd, -1, 4, t=np.uint32), _a(sh, -1, 4)
    for k in range(len(P)):
        for n, w_ in zip(nd[k], sh[k]):
            if n != NO_NODE and w_:
                lc.add_force(int(used[n]), w_ * V[k])


def _truss_chains(md, L, is_truss):
    """Straight runs of pinned bars / cables of one layer whose inner nodes touch nothing else: one bar each (a chain
    of pinned bars would be a mechanism across its axis). Runs crossing at a node where only such straight runs meet
    (X bracing) pass each other – they are not connected there. Returns skip – {segment: None (filled later)},
    merged – {(first node, last node, layer): [segment indices]}, dropped – {inner node: (a, b, t)}."""
    cls = same_props(L)
    cls = {k: (v, k if L[k].get("staged") else "") for k, v in cls.items()}
    deg = {}
    for i, j, _ in md.beams:
        deg[i] = deg.get(i, 0) + 1
        deg[j] = deg.get(j, 0) + 1
    busy = set()
    for nd, _ in md.shells:
        busy |= set(nd)
    for nd, _ in md.tets:
        busy |= set(nd)
    for layer, pr in L.items():
        if pr.get("role") in ("podpory", "obciążenia") and layer in md.layer_nodes:   # (a load point – a node of its own)
            ln = md.layer_nodes[layer]
            busy |= set(ln["points"]) | set(ln["areas"]) | {n for _, w in ln["lines"] for n in w}
    by_node = {}
    for si, (i, j, lay) in enumerate(md.beams):
        if is_truss(lay):
            by_node.setdefault(i, []).append(si)
            by_node.setdefault(j, []).append(si)
    X = md.X

    def other(si, n):
        a, b, _ = md.beams[si]
        return b if a == n else a

    def unit(si, n):                                  # the direction of a segment away from the node n
        d = X[other(si, n)] - X[n]
        return d / max(float(np.linalg.norm(d)), 1e-30)
    partner = {}                                      # node → {segment: the segment straight across the node}
    for n, segs in by_node.items():
        if n in busy or deg.get(n, 0) != len(segs) or len(segs) % 2:
            continue
        pairs = {}
        for a in segs:
            if a in pairs:
                continue
            for b in segs:
                if b != a and b not in pairs and cls[md.beams[a][2]] == cls[md.beams[b][2]] and \
                        float(np.dot(unit(a, n), unit(b, n))) < -1 + 1e-6:
                    pairs[a], pairs[b] = b, a
                    break
        if len(pairs) == len(segs):
            partner[n] = pairs
    used = set()
    out = dict(skip={}, merged={}, dropped={})
    for si, (i, j, lay) in enumerate(md.beams):
        if si in used or not is_truss(lay) or (i not in partner and j not in partner):
            continue
        used.add(si)
        ends = []
        for start in (i, j):
            n, prev, path = start, si, []
            while n in partner and prev in partner[n]:
                nxt = partner[n][prev]
                if nxt in used:
                    break
                used.add(nxt)
                path.append((n, nxt))
                n, prev = other(nxt, n), nxt
            ends.append((n, path))
        (ea, pa), (eb, pb) = ends
        if ea == eb:
            continue
        segs = [x for _, x in reversed(pa)] + [si] + [x for _, x in pb]
        La = float(np.linalg.norm(X[eb] - X[ea]))
        for n in [m for m, _ in pa] + [m for m, _ in pb]:
            if n not in out["dropped"]:
                out["dropped"][n] = (ea, eb, float(np.linalg.norm(X[n] - X[ea])) / max(La, 1e-30))
        out["merged"][(ea, eb, lay)] = segs
        for x in segs:
            out["skip"][md.beams[x]] = None
    return out


def combine(fe, results, name, factors):
    """A combination: the sum of the results of the cases with factors {case name: factor} (linear analysis); a model
    with nonlinear bars solves the summed load instead."""
    if results and getattr(results[0], "nonlinear", False):
        return fe.solve_combination(name, factors)
    out = None
    for r in results:
        f = float(factors.get(r.name, 0.0) or 0.0)
        if not f:
            continue
        if out is None:
            out = Results(name, r.U * f, r.R * f)
            out.F = r.F * f
            whole = all(getattr(x, "mix", None) is not None for x in results)
            out.beam_end = r.beam_end * f
            out.beam_q = r.beam_q * f
            out.shell = r.shell * f
            out.solid = None if r.solid is None else r.solid * f
            continue
        out.U = out.U + r.U * f
        out.R = out.R + r.R * f
        out.F = out.F + r.F * f
        out.beam_end = out.beam_end + r.beam_end * f
        out.beam_q = out.beam_q + r.beam_q * f
        out.shell = out.shell + r.shell * f
        if r.solid is not None:
            out.solid = out.solid + r.solid * f
    if out is not None:
        out.mix = None
        if whole:
            out.mix = {}
            for r in results:
                for n, v in r.mix.items():
                    out.mix[n] = out.mix.get(n, 0.0) + float(factors.get(r.name, 0.0) or 0.0) * v
    if out is None:
        r = results[0]
        out = Results(name, r.U * 0, r.R * 0)
        out.F, out.beam_end, out.beam_q, out.shell = r.F * 0, r.beam_end * 0, r.beam_q * 0, r.shell * 0
        out.solid = None if r.solid is None else r.solid * 0
    return out


def analyse(spec, progress=None):
    """Mesh + model + solution: (MeshData, FeModel, [Results])."""
    _check_bare(spec)
    md = build_mesh(spec, progress)
    fe = build_fe(spec, md)
    if progress:
        progress(f"model: {len(md.X)} węzłów, {len(fe.beams)} prętów, {len(fe.shells)} elementów płytowych, "
                 f"{len(fe.tets)} elementów bryłowych")
    res = fe.solve(progress)
    return md, fe, res
