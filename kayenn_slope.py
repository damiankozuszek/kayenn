# -*- coding: utf-8 -*-
"""KAYENN FEM – the stability of a slope: a vertical section of soil layers (plates in plane strain) → the factor of safety by strength
reduction (φ–c reduction). The numerics – Rust (mesher/src/slope.rs); here the section is made of the mesh: six-node triangles (the
straight three-node ones are far too stiff for plastic flow – an unsafe factor), the supports, the loads, the strength of the soils.

The method: c / F and tan φ / F; the largest F with an equilibrium = FS (Griffiths, Lane 1999, Géotechnique 49(3); Matsui, San 1992). The
soil – elastic, perfectly plastic, Mohr–Coulomb, the angle of dilation ψ of its own (0 by default – the safe side).

Checked (tests: fem_slope): the bearing capacity of Prandtl (φ = 0 and φ = 20°, ψ = φ and ψ = 0) within 1.5 %, the slopes of Griffiths and
Lane and of ACADS within 1–5 %, a slope of dry sand – tan φ / tan β."""
import math

import numpy as np

import kayenn_combos as C
import kayenn_fem as K
import kayenn_mats as mats

FS_MIN, FS_MAX = 0.05, 20.0            # the range of the search
FS_ACC = 0.005                         # the accuracy of FS (relative)
GAMMA_W = 10.0                         # [kN/m³] the unit weight of water (as in γ′ = γ − 10)
TOL, ITER = 5e-3, 300                 # the relative unbalanced force of an equilibrium; the most iterations
DIFFER = 0.10                          # Bishop against the finite elements: a larger difference – a warning
# PN-EN 1997-1:2008/Ap2:2010, NA.2.6 and Table NA.2: the overall stability – design approach 3, the sets A2 + M2 + R3: the partial factors of
# tan φ, c, cu, of the permanent and the variable actions (unfavourable; a favourable variable one is left out), of the resistance
EC7 = dict(phi=1.25, c=1.25, cu=1.4, G=1.0, Q=1.3, R=1.0)
# the reinforcement of the soil: the strain at its full strength [–] (the stiffness of the finite elements; the limit state does not depend on it) and
# the part of the strength of the soil on the surface of a geosynthetic when not given – assumptions of the program
TIE_STRAIN, TIE_GRIP = 0.005, 0.67
TIES = {"geo": "geosyntetyk", "nail": "gwóźdź", "anchor": "kotwa"}
ALL_LOADS = ""                         # the load: all cases together, characteristic values


def strength(pr, water=False):
    """The soil of a layer: dict(c [kPa], phi [°], psi [°], src – „own” | „norm”, und – undrained (c = cu, φ = 0), gamma, gsat [kN/m³] – above
    and below the water table); None – not a soil (elastic). water – there is a water table (the buoyancy „Poniżej wody” not used then)."""
    if not K.is_soil(pr):
        return None
    g = K.soil_of(pr)
    if g is None:
        raise K.FemError(f"„{pr.get('mat')}” nie ma kąta tarcia i spójności – wybierz grunt z bazy")
    try:
        q = mats.soil_params(g)
    except mats.MatError as ex:
        raise K.FemError(f"{pr.get('mat')}: {ex}") from ex
    w = dict(gamma=q["gamma_n"] if water else q["gamma"], gsat=q["gsat"] if water else q["gamma"], und=q["undrained"],
             buoy=bool(g.get("woda")))
    if q["undrained"]:
        if q["sund"] is None:
            raise K.FemError(f"grunt „{pr.get('mat')}” bez odpływu – podaj wytrzymałość cᵤ")
        return dict(w, c=q["sund"], phi=0.0, psi=0.0, src="own")
    if q["sphi"] is None or q["sc"] is None:
        raise K.FemError(f"grunt „{pr.get('mat')}” – podaj kąt tarcia φ i spójność c")
    if q["sphi"] <= 0 and q["sc"] <= 0:
        raise K.FemError(f"grunt „{pr.get('mat')}” – kąt tarcia i spójność nie mogą być jednocześnie zerowe")
    return dict(w, c=q["sc"], phi=q["sphi"], psi=q["spsi"], src="own" if q["own_strength"] else "norm")


class Section:
    """The section of the model: P – the 2D nodes (horizontal, vertical), T – six-node triangles, own – the shell of every one, mid –
    the middle node of every edge (i < j), fix, h – the horizontal axis in space."""

    def __init__(self, fe):
        if len(fe.tets):
            raise K.FemError("stateczność zbocza liczy się na razie w przekroju – narysuj go płytami, bez brył")
        if fe.beams:
            raise K.FemError("stateczność zbocza: pręty nie są uwzględniane – geosiatki, gwoździe i kotwy rysuj narzędziem Zbrojenie gruntu, pręty usuń z przekroju")
        if not fe.shells:
            raise K.FemError("stateczność zbocza: narysuj przekrój gruntu płytami")
        X, self.fe = fe.X, fe
        used = np.unique(np.concatenate([s["n"] for s in fe.shells]))
        c = X[used].mean(axis=0)
        _, sv, V = np.linalg.svd(X[used] - c, full_matrices=False)
        n = V[2]
        size = float(np.ptp(X[used], axis=0).max())
        if np.abs((X[used] - c) @ n).max() > 1e-4 * size:
            raise K.FemError("stateczność zbocza: wszystkie płyty muszą leżeć w jednej płaszczyźnie – przekroju")
        if abs(n[2]) > 1e-3:
            raise K.FemError("stateczność zbocza: przekrój musi stać pionowo (np. w płaszczyźnie XZ) – obróć go o 90° wokół osi poziomej")
        h = np.array([n[1], -n[0], 0.0])
        h /= np.linalg.norm(h)
        self.h = -h if h[int(np.argmax(np.abs(h)))] < 0 else h
        self.P = np.column_stack((X @ self.h, X[:, 2]))
        T, own = [], []
        P = self.P
        cross = lambda a, b, c: (P[b, 0] - P[a, 0]) * (P[c, 1] - P[a, 1]) - (P[c, 0] - P[a, 0]) * (P[b, 1] - P[a, 1])
        for k, s in enumerate(fe.shells):
            q = list(s["n"])
            if len(q) == 4:                              # a quad – by its shorter diagonal
                d = np.linalg.norm(P[q[0]] - P[q[2]]) <= np.linalg.norm(P[q[1]] - P[q[3]])
                tt = [(q[0], q[1], q[2]), (q[0], q[2], q[3])] if d else [(q[0], q[1], q[3]), (q[1], q[2], q[3])]
            else:
                tt = [tuple(q)]
            for a, b, c_ in tt:
                T.append((a, b, c_) if cross(a, b, c_) > 0 else (a, c_, b))
                own.append(k)
        T = np.array(T, np.int64)
        E = np.sort(np.stack((T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]), axis=1).reshape(-1, 2), axis=1)
        self.edges, inv, cnt = np.unique(E, axis=0, return_inverse=True, return_counts=True)
        nn = len(X)
        self.T = np.column_stack((T, nn + inv.reshape(-1, 3)))
        self.P = np.vstack((P, P[self.edges].mean(axis=1)))
        self.own, self.nn = np.array(own), nn
        self.mid = {(int(a), int(b)): nn + k for k, (a, b) in enumerate(self.edges)}
        self.outer = np.nonzero(cnt == 1)[0]             # the edges of the boundary
        self._fix(used)

    def _fix(self, used):
        """The supports: those of the model; none – the usual ones of a soil section: the bottom held, the sides – horizontally."""
        fe, P, nn = self.fe, self.P, self.nn
        F = np.zeros((len(P), 2), bool)
        if fe.spring:
            raise K.FemError("stateczność zbocza: podpory sprężyste nie są uwzględniane – użyj sztywnych")
        self.auto = not fe.fix
        E = self.edges[self.outer]
        if self.auto:
            lo, hi = P[used].min(axis=0), P[used].max(axis=0)
            tol = 1e-6 * float((hi - lo).max())
            for k, (a, b) in zip(self.outer, E):
                nd = [a, b, nn + k]
                if np.all(P[nd, 1] < lo[1] + tol):
                    F[nd] = True
                if np.all(P[nd, 0] < lo[0] + tol) or np.all(P[nd, 0] > hi[0] - tol):
                    F[nd, 0] = True
        else:
            at = [i for i in range(3) if abs(self.h[i]) > 1e-6]
            fx = fe.fix.items() if isinstance(fe.fix, dict) else enumerate(np.asarray(fe.fix).reshape(-1, 6))
            for n, f in fx:
                F[int(n)] = all(f[i] for i in at), bool(f[2])
            F[nn + self.outer] = F[E[:, 0]] & F[E[:, 1]]
        self.fix = F
        if not F[:, 0].any() or not F[:, 1].any():
            raise K.FemError("stateczność zbocza: przekrój nie jest podparty – podeprzyj dół i boki albo usuń podpory, a program przyjmie "
                             "je sam")

    def table(self, lines):
        """The water table from its lines (3D points): [(horizontal, height)] from the left; None – no water."""
        P = np.array([[float(np.dot(q, self.h)), float(q[2])] for ln in lines or () for q in ln], float).reshape(-1, 2)
        if not len(P):
            return None
        n = np.cross(self.h, [0.0, 0.0, 1.0])
        d = [float(np.dot(q, n)) for ln in lines for q in ln]
        at = float(np.dot(self.fe.X[self.T[0, 0]], n))
        if max(abs(v - at) for v in d) > 1e-3 * max(float(np.ptp(self.P)), 1.0):
            raise K.FemError("zwierciadło wody musi leżeć w płaszczyźnie przekroju")
        for ln in lines:
            x = np.diff([float(np.dot(q, self.h)) for q in ln])
            if np.any(x > 1e-9) and np.any(x < -1e-9):
                raise K.FemError("zwierciadło wody nie może zawracać – rysuj je od jednej strony przekroju do drugiej")
        P = P[np.lexsort((P[:, 1], P[:, 0]))]
        keep = np.r_[True, np.any(np.abs(np.diff(P, axis=0)) > 1e-6, axis=1)]
        P = P[keep]
        if np.any((np.diff(P[:, 0]) < 1e-6) & (np.diff(P[:, 1]) > 1e-3)):
            raise K.FemError("zwierciadło wody ma w jednym miejscu dwie wysokości – narysuj jedną ciągłą linię")
        return P

    def bonds(self, ties, t):
        """The reinforcement (compile_model, „ties”): n×9 – the head and the far end in the plane, the strength, the constant resistance to pulling out per
        metre, the part of the strength of the soil on both faces, the free length, is the head held; t – the thickness of the section."""
        n = np.cross(self.h, [0.0, 0.0, 1.0])
        at = float(np.dot(self.fe.X[self.T[0, 0]], n))
        E = self.edges[self.outer]
        E = E[~(self.fix[E].all(axis=2).all(axis=1))]    # (the ground, not the bottom of the section)
        A, B = self.P[E[:, 0]], self.P[E[:, 1]]

        def far(q):
            s = np.clip(((q - A) * (B - A)).sum(axis=1) / ((B - A) ** 2).sum(axis=1), 0, 1)
            return float(np.linalg.norm(A + s[:, None] * (B - A) - q, axis=1).min())
        out, self.per = np.zeros((len(ties), 9)), np.ones(len(ties))
        for k, x in enumerate(ties):
            name = f"zbrojenie gruntu {x['id']}"
            P = np.asarray(x["p"], float)
            if max(abs(float(np.dot(q, n)) - at) for q in P) > 1e-3 * max(float(np.ptp(self.P)), 1.0):
                raise K.FemError(f"{name} musi leżeć w płaszczyźnie przekroju")
            a, b = (np.array([float(np.dot(q, self.h)), float(q[2])]) for q in P)
            if far(b) < far(a) - 1e-9:
                a, b = b, a
            v = {i: float(x.get(i) or 0) for i in ("R", "q", "a", "free")}
            if v["R"] <= 0:
                raise K.FemError(f"{name}: podaj nośność na rozciąganie")
            geo = x["kind"] == "geo"
            if not geo and v["q"] <= 0:
                raise K.FemError(f"{name}: podaj opór na wyciąganie")
            per = t / (1.0 if geo else v["a"] or 1.0)    # (a nail – one every so many metres along the slope)
            free = v["free"] if x["kind"] == "anchor" else 0.0
            if free >= np.linalg.norm(b - a) - 1e-6:
                raise K.FemError(f"{name}: długość wolna nie zostawia miejsca na buławę")
            self.per[k] = per
            out[k] = (*a, *b, v["R"] * per, 0.0 if geo else v["q"] * per, 2 * float(x.get("k") or TIE_GRIP) if geo else 0.0, free,
                      float(x["kind"] == "anchor" or bool(x.get("head"))))
        return out

    def standing(self, W, t):
        """The pressure of the water standing over the surface (n×2 nodal forces); t – the thickness of every triangle."""
        f = np.zeros((len(self.P), 2))
        T, P = self.T, self.P
        E = np.sort(np.stack((T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]), axis=1).reshape(-1, 2), axis=1)
        nr = {tuple(e): k for k, e in enumerate(E.tolist())}   # (an outer edge has one triangle)
        out = [(self.nn + int(k), nr[tuple(self.edges[k].tolist())]) for k in self.outer]
        A, B = P[self.edges[self.outer, 0]], P[self.edges[self.outer, 1]]
        eps = 1e-6 * float(np.ptp(P[:, 0]))
        g, w = np.polynomial.legendre.leggauss(6)
        s, w = (g + 1) / 2, w / 2
        N = np.stack(((1 - s) * (1 - 2 * s), s * (2 * s - 1), 4 * s * (1 - s)))
        for mid, k in out:
            a, b = int(T[k // 3, k % 3]), int(T[k // 3, (k % 3 + 1) % 3])
            d = P[b] - P[a]                              # (anticlockwise – the soil on the left)
            Q = P[a] + s[:, None] * d
            p = GAMMA_W * np.maximum(np.interp(Q[:, 0], W[:, 0], W[:, 1]) - Q[:, 1], 0.0)
            if not p.any():
                continue
            c = (P[a] + P[b]) / 2 + np.array([d[1], -d[0]]) / np.linalg.norm(d) * 10 * eps
            lo, hi = np.minimum(A[:, 0], B[:, 0]), np.maximum(A[:, 0], B[:, 0])
            on = (lo < c[0]) & (hi > c[0])
            if np.any(A[on, 1] + (B[on, 1] - A[on, 1]) * (c[0] - A[on, 0]) / (B[on, 0] - A[on, 0]) > c[1] + eps):
                continue                                 # (soil above – the bottom, an opening)
            for n, q in zip((a, b, mid), N @ (p * w) * t[k // 3]):
                f[n] += q * np.array([-d[1], d[0]])
        return f

    def area(self):
        p = self.P[self.T[:, :3]]
        a, b = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
        return 0.5 * (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])

    def at(self, Q):
        """The shape functions at points of the plane: (nodes n×6, values n×6) of the nearest triangle."""
        p = self.P[self.T[:, :3]]
        nd, w = np.zeros((len(Q), 6), np.int64), np.zeros((len(Q), 6))
        A2 = 2 * self.area()
        for k, q in enumerate(Q):
            L = np.stack([((p[:, (i + 1) % 3, 0] - q[0]) * (p[:, (i + 2) % 3, 1] - q[1]) -
                           (p[:, (i + 2) % 3, 0] - q[0]) * (p[:, (i + 1) % 3, 1] - q[1])) / A2 for i in range(3)], axis=1)
            e = int(np.argmax(L.min(axis=1)))
            l = np.clip(L[e], 0, 1)
            l = l / l.sum()
            nd[k] = self.T[e]
            w[k] = [l[0] * (2 * l[0] - 1), l[1] * (2 * l[1] - 1), l[2] * (2 * l[2] - 1), 4 * l[0] * l[1], 4 * l[1] * l[2], 4 * l[2] * l[0]]
        return nd, w

    def loads(self, spec, md, factors):
        """The nodal forces (n×2) of the cases with their factors, without the self weight; the part square to the section is left out."""
        L, fe = spec["layers"], self.fe
        f3 = np.zeros((len(self.P), 3))
        rest = K.LoadCase("")                            # (the other loads – to the corner nodes)
        on = {}
        for si, lay in enumerate(fe.layer_of_shell):
            on.setdefault(lay, []).append(si)
        for name, k in factors.items():
            if not k:
                continue
            for lay, pr in L.items():
                v = (pr.get("loads") or {}).get(name) if pr.get("role") == "obciążenia" else None
                if not v or lay not in md.layer_nodes:
                    continue
                v = k * np.array([float(x or 0) for x in (list(v) + [0] * 3)[:3]])
                ln = md.layer_nodes[lay]
                for n in ln["points"]:
                    f3[n] += v
                for pairs, w in ln["lines"]:
                    for a, b in pairs:
                        l_ = float(np.linalg.norm(fe.X[a] - fe.X[b]))
                        m = self.mid.get((min(a, b), max(a, b)))
                        if m is None:
                            f3[a] += v * l_ / 2
                            f3[b] += v * l_ / 2
                        else:
                            f3[a] += v * l_ / 6
                            f3[b] += v * l_ / 6
                            f3[m] += v * l_ * 2 / 3
                for n, a in ln["areas"].items():
                    f3[n] += v * a
            for x in spec.get("parts") or ():
                if x["case"] != name:
                    continue
                if x["kind"] in ("line", "point"):
                    v = k * np.array([float(c or 0) for c in (list(x["v"]) + [0] * 3)[:3]])
                    if x["kind"] == "line":
                        a, b = (np.asarray(q, float) for q in x["p"])
                        w = k * np.array([float(c or 0) for c in (x.get("w") or x["v"][:3])])
                        ln = float(np.linalg.norm(b - a))
                        n = max(20, int(math.ceil(20 * ln / max(fe.info["mesh_size"], 1e-6))))
                        s = (np.arange(n) + 0.5) / n
                        Q, V = a + s[:, None] * (b - a), (v + s[:, None] * (w - v)) * ln / n
                    else:
                        Q, V = np.asarray(x["p"], float).reshape(1, 3), v.reshape(1, 3)
                    nd, w = self.at(np.column_stack((Q @ self.h, Q[:, 2])))
                    for c in range(6):
                        np.add.at(f3, nd[:, c], w[:, c, None] * V)
                else:
                    lc = K.LoadCase("")
                    K._part_load(x, md, fe, lc, on)
                    for n, v in lc.nodal.items():
                        f3[n] += k * v[:3]
                    if lc.shell_q:
                        rest.shell_q += [(i, tuple(k * np.asarray(q, float))) for i, q in lc.shell_q]
        if rest.shell_q:
            f3[:self.nn] += np.asarray(fe.case_loads(fe._model(), rest)[1]).reshape(-1, 6)[:, :3]
        return np.column_stack((f3 @ self.h, f3[:, 2]))


def _soils(M, weight):
    """The materials as bishop.rs reads them."""
    return np.column_stack((weight, M[:, 2] * M[:, 5], np.tan(M[:, 3]), M[:, 6]))


def bishop(s, mat, M, weight, F, W=None, ties=None):
    """The check independent of the finite elements: the simplified method of Bishop (1955), the worst circle (mesher/src/bishop.rs). s – Section,
    mat – the material of every triangle, M – the materials (solve), weight – [kN/m] of 1 m² of the section: above, below the water
    table, the pressure of the water per metre – in the pores, standing on the soil; W – the table, F – the nodal loads without the
    self weight, ties – the reinforcement (n×205: its ends, its largest tension along it). dict(fs, c – the centre, r, x – the ends of the arc) or None – no circle fits (e.g. the slope is cut by the side of the section)."""
    at = np.nonzero(np.any(np.abs(F) > 1e-9, axis=1))[0]
    L = np.zeros((0, 5))
    if len(at):                                      # the force of a node – spread over its part of the edge (a third at a corner, two at the middle)
        E = s.edges[s.outer]
        dx = np.abs(s.P[E[:, 0], 0] - s.P[E[:, 1], 0])
        wd = np.zeros(len(s.P))
        np.add.at(wd, E.reshape(-1), np.repeat(dx / 12, 2))
        wd[s.nn + s.outer] = dx / 3
        L = np.column_stack((s.P[at], F[at], wd[at]))
    q = _soils(M, weight)
    with K._rust():
        r = K._kayenn_mesh().slope_bishop(K._b(s.P), K._b(s.T[:, :3], np.uint32), K._b(mat, np.uint32), K._b(q), K._b(L),
                                          K._b(np.zeros((0, 2)) if W is None else W), K._b(np.zeros((0, 205)) if ties is None else ties))
    return None if r is None else dict(fs=r[0], c=(r[1], r[2]), r=r[3], x=(r[4], r[5]))


def load_sets(spec):
    """What the stability can be computed for: [(key, name, {case: factor})] – all cases together, the cases with the self weight, the
    combinations."""
    cs = spec.get("cases") or ()
    out = [(ALL_LOADS, "wszystkie przypadki razem", {c["name"]: 1.0 for c in cs})]
    if len(cs) > 1:
        out += [(c["name"], c["name"], {c["name"]: 1.0}) for c in cs if c.get("gravity")]
    out += [(c["name"], c["name"], dict(c.get("f") or {})) for c in spec.get("combos") or ()]
    return out


def designs(spec):
    """The combinations of the check of Eurocode 7 – [(factors, limit state)] – and what is missing (a text, None). All cases or the cases
    of the chosen combination: every combination GEO (set A2, the leading variable action in turn, without the favourable ones) and
    accidental; a combination GEO / accidental chosen – this one."""
    sl = spec.get("slope") or {}
    key = sl.get("load") or ALL_LOADS
    _, _, fac = next((x for x in load_sets(spec) if x[0] == key), None) or load_sets(spec)[0]
    heavy = {c["name"] for c in spec["cases"] if c.get("gravity")}
    if (sl.get("ls") or {}).get(key) in ("geo", "acc"):
        return [(fac, sl["ls"][key])], None
    acts = [c for c in sl.get("acts") or () if fac.get(c["name"])]
    try:
        out = C.generate(dict(cases=acts, combo_auto=dict(sets=["geo", "acc"])))
    except C.ComboError as ex:
        return [], str(ex)
    out = [(c["f"], c["ls"]) for c in out if any(n in heavy for n in c["f"])]
    return out, None if out else "żadna kombinacja nie zawiera ciężaru własnego"


def study(spec, md, fe, progress=None):
    """[solve] with the characteristic values and – with the check of Eurocode 7 – with the design ones for the worst combination (found by the method
    of Bishop; no circle in the section – the heaviest one)."""
    out = [solve(spec, md, fe, progress)]
    if not (spec.get("slope") or {}).get("ec7", True):
        return out
    todo, miss = designs(spec)
    if miss:
        out[0]["ec7_miss"] = miss
        return out
    p = Problem(spec, fe, True)
    seen, best = {}, None
    for i, (f, ls) in enumerate(todo):
        K.say(progress, "slope", f"PN-EN 1997-1: kombinacja {i + 1} z {len(todo)} metodą Bishopa", None)
        q = p.forces(spec, md, f)
        k = np.round(np.append(q[0], q[1]), 6).tobytes()
        if k in seen:                                # (a case without loads on the section)
            continue
        b = p.bishop(*q)
        seen[k] = b and b["fs"]
        x = (b["fs"] if b else math.inf, float(q[0][:, 1].sum()))
        if best is None or x < best[0]:
            best = (x, f, ls)
    d = solve(spec, md, fe, progress, design=(p, best[1]))
    d["ec7"].update(f=best[1], ls=best[2], n=len(seen))
    return out + [d]


class Problem:
    """The section with its soils: M – (E, ν, c, φ, ψ, t, elastic) of every material, gam – its unit weights above and below the water table and 1 / 0
    – pore pressure; design – the strength divided by the partial factors of the set M2."""

    def __init__(self, spec, fe, design=False):
        s = self.s = Section(fe)
        L, order = spec["layers"], {}
        self.W = s.table(spec.get("water"))
        self.design = design
        M, gam, soils, self.elastic = [], [], {}, []
        for lay in fe.layer_of_shell:
            if lay in order:
                continue
            order[lay] = len(M)
            pr = L[lay]
            m = K.layer_material(pr)
            st = strength(pr, self.W is not None)
            t = float(pr.get("t", 0.2) or 0.2)
            nu = min(float(m["nu"]), 0.49)
            c, phi, psi = (st["c"], st["phi"], st["psi"]) if st else (0.0, 0.0, 0.0)
            if design and st:
                c /= EC7["cu"] if st["und"] else EC7["c"]
                phi = math.degrees(math.atan(math.tan(math.radians(phi)) / EC7["phi"]))
                psi = min(psi, phi)
            M.append((float(m["E"]), nu, c, math.radians(phi), math.radians(psi), t, 0.0 if st else 1.0))
            # the unit weight above and below the water table, the pore pressure (1 / 0)
            gam.append((st["gamma"], st["gsat"], float(self.W is not None and not st["und"])) if st else (m["gamma"], m["gamma"], 0.0))
            if st:
                soils.setdefault((pr.get("mat"), c, phi, psi, st["src"], st["gamma"], st["gsat"], st["und"], st["buoy"]), []).append(lay)
            else:
                self.elastic.append(lay)
        if not soils:
            raise K.FemError("stateczność zbocza: żadna płyta nie jest gruntem – przypisz im grunty z bazy")
        self.soils = [dict(mat=k[0], c=k[1], phi=k[2], psi=k[3], src=k[4], gamma=k[5], gsat=k[6], und=k[7], buoy=k[8], els=v)
                      for k, v in soils.items()]
        self.mat = np.array([order[lay] for lay in fe.layer_of_shell])[s.own]
        self.M, self.gam = np.array(M, float), np.array(gam, float)
        self.ids = [(x["id"], x["kind"]) for x in spec.get("ties") or ()]
        self.ties = np.zeros((0, 205))
        self.bonds = np.zeros((0, 9))
        if self.ids:                                 # (the largest tensions: the soil under its own weight alone)
            t = sorted({float(q) for q in self.M[self.mat, 5]})
            if len(t) > 1:
                raise K.FemError("stateczność zbocza: przy zbrojeniu gruntu wszystkie płyty przekroju muszą mieć tę samą grubość")
            B = self.bonds = s.bonds(spec["ties"], t[0])
            with K._rust():
                r = K._kayenn_mesh().slope_ties(K._b(s.P), K._b(s.T[:, :3], np.uint32), K._b(self.mat, np.uint32), K._b(_soils(self.M, self.weight(1.0))),
                                                K._b(np.zeros((0, 2)) if self.W is None else self.W), K._b(B))
            self.ties = np.column_stack((B[:, :4], K._a(r, -1, 201)))

    def forces(self, spec, md, fac):
        """(The nodal loads without the self weight and the water, the factor of the self weight) of the cases with their factors."""
        g = sum(k * float(next((c.get("gravity") or 0 for c in spec["cases"] if c["name"] == n), 0)) for n, k in fac.items())
        return self.s.loads(spec, md, fac), g

    def weight(self, g):
        M, gam = self.M, self.gam
        return np.column_stack((g * gam[:, 0], g * gam[:, 1], GAMMA_W * gam[:, 2], np.full(len(M), GAMMA_W))) * M[:, 5:6]

    def bishop(self, F, g):
        return bishop(self.s, self.mat, self.M, self.weight(g), np.where(self.s.fix, 0.0, F), self.W, self.ties)

    def tied(self, N, bi):
        """The reinforcement in the results: [dict(id, p – the ends in the section, r – the strength, cap – the largest tension, n – the tension at the
        collapse of the finite elements, b – at the circle of Bishop (None – not crossed), why – what limits it there: „strength” | „bond”)]."""
        out = []
        for k, (i, kind) in enumerate(self.ids):         # (forces of one nail, one anchor, 1 m of a geosynthetic)
            u = 1.0 / self.s.per[k]
            a, b, cap = self.ties[k, :2], self.ties[k, 2:4], self.ties[k, 4:] * u
            L, n = float(np.linalg.norm(b - a)), N[N[:, 0] == k]
            x = dict(id=i, kind=kind, p=(a.tolist(), b.tolist()), r=float(self.bonds[k, 4]) * u, cap=float(cap.max()), n=float(n[:, 2].max()) * u if len(n) else 0.0, b=None, why=None)
            if bi:
                d, c = (b - a) / L, np.array(bi["c"])
                h = float((a - c) @ d)
                e = h * h - float((a - c) @ (a - c)) + bi["r"] ** 2
                for s in (-h - math.sqrt(e), -h + math.sqrt(e)) if e > 0 else ():
                    q = a + s * d
                    if 0 <= s <= L and bi["x"][0] < q[0] < bi["x"][1] and q[1] < c[1]:
                        v = float(np.interp(s / L, np.linspace(0, 1, len(cap)), cap))
                        if x["b"] is None or v > x["b"]:
                            x["b"], x["why"] = v, "strength" if v > 0.999 * x["r"] else "bond"
            out.append(x)
        return out


def solve(spec, md, fe, progress=None, tol=TOL, most=ITER, acc=FS_ACC, design=None):
    """The factor of safety of the section: dict(fs (None – unstable at once), over (an equilibrium up to FS_MAX), load, U – the
    displacements (nodes × 2) of the collapse, us – of the last equilibrium, shear – at the corners of the shells, notes, log).
    design – (Problem with the design strength, the factors of the cases) of the check of Eurocode 7: FS ≥ 1 – the condition met."""
    key = (spec.get("slope") or {}).get("load") or ALL_LOADS
    _, name, fac = next((x for x in load_sets(spec) if x[0] == key), None) or load_sets(spec)[0]
    K.say(progress, "slope", "przekrój gruntu", None)
    q = Problem(spec, fe)
    if design:
        (q, fac), name = design, "PN-EN 1997-1"
    s, W, M, gam, mat = q.s, q.W, q.M, q.gam, q.mat
    F, g = q.forces(spec, md, fac)
    if g <= 0:
        raise K.FemError(f"stateczność zbocza: obciążenie „{name}” nie zawiera ciężaru własnego – zaznacz go w jednym z przypadków")
    pond = np.zeros_like(F) if W is None else s.standing(W, M[mat, 5])
    f = F + pond
    Q = np.array([[4, 1, 1], [1, 4, 1], [1, 1, 4]]) / 6          # the points of integration
    Q = np.einsum("pc,tcx->tpx", Q, s.P[s.T[:, :3]])
    h = np.zeros(Q.shape[:2]) if W is None else np.maximum(np.interp(Q[..., 0], W[:, 0], W[:, 1]) - Q[..., 1], 0.0)
    body = np.stack((g * np.where(h > 0, gam[mat, 1:2], gam[mat, 0:1]), GAMMA_W * h * gam[mat, 2:3]), axis=2)
    par = [FS_MIN, FS_MAX, float(acc), float(tol), float(most)]
    tell = None
    if progress:
        def tell(a, b, i):
            K.say(progress, "slope", (f"stateczne przy F = {a:.3f}" if a else "szukanie równowagi") +
                  (f", niestateczne przy F = {b:.3f}" if b else ""), None)
    with K._rust():
        r = K._kayenn_mesh().slope_srm(K._b(s.P), K._b(s.T, np.uint32), K._b(mat, np.uint32), K._b(M), K._b(s.fix, np.uint8),
                                       K._b(f), K._b(body), K._b(np.column_stack((q.ties[:, :4], q.bonds[:, 4] / TIE_STRAIN, q.ties[:, 4:]))), par, tell)
    fs, ff = r.get("fs"), r.get("ff")
    K.say(progress, "slope", "sprawdzenie metodą Bishopa", None)
    bi = q.bishop(F, g)
    if bi:                                           # the arc in space: the points on the plane of the section
        x = bi["c"][0] + bi["r"] * np.sin(np.linspace(*(math.asin(max(-1.0, min(1.0, (q - bi["c"][0]) / bi["r"]))) for q in bi["x"]), 81))
        z = bi["c"][1] - np.sqrt(np.maximum(bi["r"] ** 2 - (x - bi["c"][0]) ** 2, 0))
        bi["len"] = math.hypot(x[-1] - x[0], z[-1] - z[0])
        bi["deep"] = bi["r"] - math.sqrt(max(bi["r"] ** 2 - bi["len"] ** 2 / 4, 0.0))      # the thickness of the slide
        # thinner than an element of the mesh – a slide of the surface the finite elements cannot show
        bi["skin"] = bi["deep"] < math.sqrt(2.0 * float(np.median(s.area())))
        o = fe.X[s.T[0, 0]]
        bi["arc"] = o + (x - o @ s.h)[:, None] * s.h + (z - o[2])[:, None] * np.array([0.0, 0.0, 1.0])
    a2 = lambda q: None if q is None else K._a(q, -1, 2)
    us, uf = a2(r.get("us")), a2(r.get("uf"))
    # the collapse: the growth of the displacements between the last equilibrium and the failing state
    U = uf - us if uf is not None and us is not None else uf if uf is not None else us
    gm = K._a(r["gf"] if "gf" in r else r["gs"], -1, 3)
    if "gf" in r and "gs" in r:
        gm = np.maximum(gm - K._a(r["gs"], -1, 3), 0.0)
    # at the corners of the triangles (extrapolated from the three points), the mean of the triangles at every node
    E3 = np.array([[5, -1, -1], [-1, 5, -1], [-1, -1, 5]]) / 3
    A = s.area()
    v, w = np.zeros(s.nn), np.zeros(s.nn)
    for c in range(3):
        np.add.at(v, s.T[:, c], np.maximum(gm @ E3[c], 0) * A)
        np.add.at(w, s.T[:, c], A)
    v = v / np.maximum(w, 1e-30)
    big = float(v.max())
    ts = sorted({float(q) for q in M[:, 5]})
    return dict(fs=fs, over=ff is None, ff=ff, load=name, U=U, us=us, shear=v / big if big > 0 else v, h=s.h, nn=s.nn, soils=q.soils, elastic=q.elastic, auto=s.auto,
        t=ts, bishop=bi, water=W is not None, pond=float(np.abs(np.where(s.fix, 0.0, pond)).sum()) > 1e-6 * float(np.abs(body[..., 0]).max()) * s.area().sum(), log=r["log"], elems=len(s.T), uel=r["uel"], ec7={} if design else None,
        ties=q.tied(K._a(r["tie"], -1, 4), bi))
