"""KAYENN – scalar fields in the model of the calculation: the flow of heat (steady and in time) and of water in the ground. The same equation
div(k grad u) + q = c du/dt on the mesh of the statics (solids, plates, bars; scalar.rs), what differs are the materials, the conditions and what the
result does to the structure: the strain α·ΔT, the pressure of the water in the pores.

Units: W, m, °C, s (times given in hours); water: m, s, the head h = z + p / γw.

The conditions (spec "conds"): dict(field "heat" | "seep", kind, on – the reference, layer – its nodes in md.layer_nodes, v – the value …):
heat: temp (v [°C]), exch (h [W/(m²K)], v – the temperature of the surroundings, eps – radiation), flux (v [W/m²], a point [W]), source (v [W/m³]);
side "top" | "bottom" – one face of a plate; tab [[t [h], v]] – the value in time. seep: head (v – the level of the water z [m]; above it the water
can only leave), drain (the water can leave), flux (v [m/s] into the ground; a point [m³/s])."""

import numpy as np

import kayenn_fem as K
import kayenn_mats as mats

HOUR = 3600.0
SIGMA = 5.670374e-8                    # [W/(m²K⁴)] Stefan–Boltzmann
GAMMA_W = 10.0                         # [kN/m³] as in kayenn_slope
NO = K.NO_NODE
STEPS = 24                             # the results in time, when not given
STEPS_MAX = 200
STIFF = 1e4                            # a held temperature of one face of a plate: the exchange with STIFF · k/t
KINDS = {"heat": ("temp", "exch", "flux", "source"), "seep": ("head", "drain", "flux")}
# λ [W/(mK)], c [J/(kgK)], α [1/K], where from
THERMAL = {"Beton": (2.0, 1000.0, 1e-5, "λ i c wg PN-EN ISO 10456, α wg PN-EN 1992-1-1"), "Stal": (50.0, 450.0, 1.2e-5, "λ i c wg PN-EN ISO 10456, α wg PN-EN 1993-1-1"),
           "Drewno": (0.13, 1600.0, 5e-6, "λ i c wg PN-EN ISO 10456, α – wartość typowa wzdłuż włókien"), "Mur": (0.8, 1000.0, 8e-6, "wartości typowe"),
           "Aluminium": (160.0, 880.0, 2.3e-5, "λ i c wg PN-EN ISO 10456, α wg PN-EN 1999-1-1")}
# soils: λ [W/(mK)], ρc [J/(m³K)] – PN-EN ISO 13370
THERMAL_SOIL = {"n": (2.0, 2.0e6), "s": (1.5, 3.0e6), "rock": (3.5, 2.0e6), "other": (1.0, 3.0e6)}
# the coefficient of permeability [m/s] – typical orders of magnitude (own assumption)
FILTER = {"Ż": 1e-2, "Po": 5e-3, "Pr": 5e-4, "Ps": 2e-4, "Pd": 5e-5, "Pπ": 1e-5, "Żg": 1e-5, "Pog": 1e-5, "Pg": 1e-6, "Πp": 1e-6, "Π": 5e-7, "Gp": 1e-7, "G": 1e-8,
          "Gπ": 1e-8, "Gpz": 1e-9, "Gz": 1e-10, "Gπz": 1e-10, "Ip": 1e-10, "I": 1e-11, "Iπ": 1e-11, "T": 1e-6, "Nm": 1e-7, "Gy": 1e-7}


def thermal(pr):
    """The thermal properties of a layer: dict(lam [W/(mK)], cv [J/(m³K)], c [J/(kgK)], alpha [1/K], src) – typed (key "heat"), else of the kind of
    the material; None – not known."""
    own = pr.get("heat") or {}
    q = K.layer_material(pr)
    rho = q["gamma"] * 1000 / 9.80665
    g = K.soil_of(pr)
    lam = c = al = None
    src = ""
    if g is not None:
        rho = mats.soil_params(g)["gamma_n"] * 1000 / 9.80665
        sym = g.get("sym")
        kind = mats.SOIL_TYPES.get(sym, ("", "", 0))[1] if sym not in ("Sk",) else "rock"
        lam, cv = THERMAL_SOIL.get(kind, THERMAL_SOIL["other"])
        c, al, src = cv / rho, 0.0, "λ i ρc wg PN-EN ISO 13370, bez rozszerzalności (założenie twórcy programu)"
    else:
        fam = pr.get("rodzina") or next((f for f, d in K.library().families.items() if pr.get("mat", K.MATERIAL_DEFAULT) in d), None)
        if pr.get("mat") != K.OWN_MAT and fam in THERMAL:
            lam, c, al, src = THERMAL[fam]
    v = [mats.num(own.get(k)) for k in ("lam", "c", "alpha")]
    if any(x is not None for x in v):
        src = "wpisane" if all(x is not None for x in v) else (src + ", część wpisana").strip(", ")
    lam, c, al = (a if a is not None else b for a, b in zip(v, (lam, c, al)))
    return dict(lam=lam, c=c, cv=None if c is None else c * rho, alpha=al, src=src, rho=rho)


def permeability(pr):
    """(k horizontally, vertically [m/s], typed) of a layer (key "filt"), a soil – typical; None – no water flows through it."""
    f = pr.get("filt") or {}
    k = mats.num(f.get("k"))
    typed = k is not None
    if k is None:
        g = K.soil_of(pr)
        k = FILTER.get((g or {}).get("sym"))
    if not k or k <= 0:
        return None
    kv = mats.num(f.get("kv"))
    return k, kv if kv and kv > 0 else k, typed


def _names(lst, most=6):
    lst = sorted(set(lst), key=lambda s: (len(s), s))
    return ", ".join(lst[:most]) + (" …" if len(lst) > most else "")


class Field:
    """The unknowns of a field on the model fe (nodes of parts in contact and of bars with a slip – those of the place they lie in)."""

    def __init__(self, spec, md, fe, kind):
        self.spec, self.md, self.fe, self.kind = spec, md, fe, kind
        L = spec["layers"]
        nn = len(fe.X)
        rep = np.arange(nn)
        pairs = [(a, b) for a, b, _ in fe.joints] + [(n, k) for n, q in fe.own.items() for k, _ in q]
        if fe.touch:
            pairs += list(zip(fe.touch["n"][:, :6].reshape(-1).tolist(), fe.touch["n"][:, 6:].reshape(-1).tolist()))
        if pairs:
            from scipy.sparse import coo_matrix
            from scipy.sparse.csgraph import connected_components
            p = np.array(pairs)
            _, lab = connected_components(coo_matrix((np.ones(len(p)), (p[:, 0], p[:, 1])), (nn, nn)), directed=False)
            first = np.full(lab.max() + 1, nn)
            np.minimum.at(first, lab, rep)
            rep = first[lab]
        heat = kind == "heat"
        par, lack = {}, []

        def of(la):
            if la not in par:
                pr = L[la]
                if heat:
                    t = thermal(pr)
                    if t["lam"] is None or t["cv"] is None and self.timed:
                        lack.append(la)
                        t = dict(t, lam=t["lam"] or 1.0, cv=t["cv"] or 1.0)
                    par[la] = (t["lam"], t["lam"], t["lam"], t["cv"] or 0.0)
                else:
                    k = permeability(pr) if pr.get("role") != "pręty" else None
                    par[la] = (0.0,) * 4 if k is None else (k[0], k[0], k[1], 0.0)
            return par[la]
        self.timed = heat and (spec.get("heat") or {}).get("mode") == "time"
        self.par = par
        tp = np.array([of(la) for la in getattr(fe, "layer_of_tet", ())], float).reshape(-1, 4)
        sp = np.array([(s["p"]["t"], *of(la)) for s, la in zip(fe.shells, fe.layer_of_shell)], float).reshape(-1, 5)
        self.sec = {la: K.section_props(L[la]["sec"])["A"] for la in dict.fromkeys(fe.layer_of_beam)} if heat else {}
        bp = np.array([(self.sec[la] * of(la)[0], self.sec[la] * of(la)[3]) for la in fe.layer_of_beam], float).reshape(-1, 2) if heat else np.zeros((0, 2))
        if lack:
            raise K.FemError(f"element {_names(lack)}: podaj właściwości cieplne materiału (λ" + (", c" if self.timed else "") + ")")
        # the elements the field lives in
        self.ti = np.nonzero(tp[:, 0] > 0)[0]
        self.si = np.nonzero(sp[:, 1] > 0)[0]
        self.bi = np.arange(len(bp))
        if not len(self.ti) and not len(self.si) and not len(self.bi):
            raise K.FemError("woda płynie tylko w gruncie – wybierz grunt jako materiał bryły albo płyty przekroju lub wpisz współczynnik filtracji")
        T = rep[fe.tets[self.ti]] if len(self.ti) else np.zeros((0, 10), np.int64)
        SN = np.array([(*s["n"], -1)[:4] for s in fe.shells], np.int64).reshape(-1, 4)[self.si]
        S = np.where(SN >= 0, rep[SN], -1)
        B = np.array([[rep[n] for n in fe.mesh_nodes(b)] for b in self.bi], np.int64).reshape(-1, 2)
        used = np.unique(np.concatenate((T.reshape(-1), S[S >= 0], B.reshape(-1))))
        self.at = np.full(nn, -1)                        # node → its unknown
        self.at[used] = np.arange(len(used))
        self.at = self.at[rep]
        nu = len(used)
        num = np.full(nn + 1, -1)
        num[used] = np.arange(nu)
        x = [fe.X[used]]
        # the half difference of the faces of a plate: per node and plate
        th = np.full((len(S), 4), -1)
        self.half = {}
        if heat:
            for k, si in enumerate(self.si):
                la = fe.layer_of_shell[si]
                for c in range(4):
                    if S[k, c] >= 0:
                        th[k, c] = self.half.setdefault((int(S[k, c]), la), nu + len(self.half))
            x.append(fe.X[[n for n, _ in self.half]].reshape(-1, 3))
        self.rep, self.nu = rep, nu
        self.T, self.S, self.B, self.TH = num[T], np.where(S >= 0, num[S], -1), num[B], th
        self.x = np.concatenate(x)
        self.n = len(self.x)
        u4 = np.where(self.S >= 0, self.S, NO)
        with K._rust():
            self.s = K._kayenn_mesh().Scalar(K._b(self.x), K._b(self.T, np.uint32), K._b(tp[self.ti]), K._b(np.hstack((u4, np.where(th >= 0, th, NO))), np.uint32), K._b(sp[self.si]),
                                             K._b(self.B, np.uint32), K._b(bp))
        self.tp, self.sp, self.bp = tp[self.ti], sp[self.si], bp
        self.conds = [c for c in spec.get("conds") or () if c["field"] == kind]

    def places(self, c):
        """The nodes of a condition: {unknown: the area [m²] (a line, a point without a size – 0)}, what the place is: "face", "edge", "bar", "line", "point"; the plate."""
        L, el = self.spec["layers"], c["on"].partition("/")[0]
        ln = self.md.layer_nodes.get(c["layer"])
        out = {}
        if ln is None:
            return out, "none", el
        role = (L.get(el) or {}).get("role")
        if ln["areas"]:
            for n, a in ln["areas"].items():
                u = int(self.at[n])
                if u >= 0:
                    out[u] = out.get(u, 0.0) + a
            return out, "face", el
        if ln["lines"]:
            k, what = 1.0, "line"
            if role == "płyty" and "/e" in c["on"]:
                k, what = float(L[el].get("t") or 0.0), "edge"
            elif role == "pręty":
                k, what = K.perimeter(L[el]["sec"]) if self.kind == "heat" else 1.0, "bar"
            for _, w in ln["lines"]:
                for n, l_ in w.items():
                    u = int(self.at[n])
                    if u >= 0:
                        out[u] = out.get(u, 0.0) + l_ * k
            return out, what, el
        for n in ln["points"]:
            if self.at[n] >= 0:
                out[int(self.at[n])] = 1.0
        return out, "point", el

    def at_nodes(self, un):
        """The nodes of the unknowns un."""
        ok = np.zeros(self.n + 1, bool)
        ok[list(un)] = True
        return ok[self.at]

    def volumes(self):
        """unknown → its part of the volume, per element: a function (layer → {unknown: m³})."""
        with K._rust():
            v = [K._a(b, -1, n) for b, n in zip(self.s.volumes(), (10, 4, 2))]
        fe = self.fe

        def of(la):
            q = np.zeros(self.n)
            for V, conn, idx, lay, k in ((v[0], self.T, self.ti, getattr(fe, "layer_of_tet", ()), 1.0), (v[1], self.S, self.si, fe.layer_of_shell, 1.0),
                                         (v[2], self.B, self.bi, fe.layer_of_beam, self.sec.get(la, 0.0))):
                on = np.array([lay[i] == la for i in idx], bool)
                if on.any():
                    c, w = conn[on].reshape(-1), V[on].reshape(-1) * k
                    np.add.at(q, c[c >= 0], w[c >= 0])
            return q
        return of

    def loose(self, held):
        """The parts of the model not joined to any of the unknowns held."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        e = [np.column_stack((q[:, 0], q[:, i])) for q in (self.T, self.S, self.B) if len(q) for i in range(1, q.shape[1])]
        e = np.concatenate(e)
        e = e[(e >= 0).all(axis=1)]
        _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (self.nu, self.nu)), directed=False)
        ok = np.zeros(lab.max() + 1, bool)
        ok[lab[[u for u in held if u < self.nu]]] = True
        return np.nonzero(~ok[lab])[0]

    def nodes(self, v):
        """Values of the unknowns at all nodes of the model (NaN – nothing there)."""
        out = np.where(self.at >= 0, np.asarray(v)[np.maximum(self.at, 0)], np.nan)
        for n, (a, b, t) in (getattr(self.fe, "dropped", None) or {}).items():
            out[n] = (1 - t) * out[a] + t * out[b]
        return out

    def flows(self, v):
        """The flow at the nodes (the mean of the elements): nn×3, that of the bars along them."""
        with K._rust():
            q = [K._a(b, *s) for b, s in zip(self.s.flow(K._b(v), self.kind == "seep"), ((-1, 10, 3), (-1, 4), (-1,)))]
        sm, w = np.zeros((self.n, 3)), np.zeros(self.n)
        np.add.at(sm, self.T.reshape(-1), q[0].reshape(-1, 3))
        np.add.at(w, self.T.reshape(-1), 1.0)
        for c in range(4):
            on = self.S[:, c] >= 0
            np.add.at(sm, self.S[on, c], q[1][on, :3])
            np.add.at(w, self.S[on, c], 1.0)
        A = np.array([self.sec[la] for la in self.fe.layer_of_beam], float) if len(self.B) else np.zeros(0)
        alone = w[self.B].min(axis=1) == 0 if len(self.B) else np.zeros(0, bool)     # (a bar beside a solid says nothing about it)
        for k in np.nonzero(alone)[0]:
            a, b = self.B[k]
            d = (self.x[b] - self.x[a]) / np.linalg.norm(self.x[b] - self.x[a])
            for u in (a, b):
                if w[u] == 0 or u in getattr(self, "_bar_only", {}):
                    self._bar_only = getattr(self, "_bar_only", {})
                    self._bar_only[u] = self._bar_only.get(u, 0) + 1
                    sm[u] += q[2][k] / A[k] * d
        for u, n in getattr(self, "_bar_only", {}).items():
            w[u] = n
        self._bar_only = {}
        sm /= np.maximum(w, 1.0)[:, None]
        out = np.full((len(self.fe.X), 3), np.nan)
        on = self.at >= 0
        out[on] = sm[self.at[on]]
        return out, q


def _result(fe, name, val, **info):
    r = K._mode_shape(fe, np.zeros((len(fe.X), 6)), name)
    r.field = dict(val=val, **info)
    return r


def _table(c):
    """The signal of a condition: [(t [s], value)]."""
    tab = c.get("tab")
    if tab:
        return [(float(t) * HOUR, float(v)) for t, v in sorted(tab)]
    return [(0.0, float(c.get("v") or 0.0))]


def _at(sig, t):
    return float(np.interp(t, *zip(*sig)))


def solve_heat(spec, md, fe, progress=None):
    """The temperatures: [Results] – the steady state or one per time; r.field = dict(kind, t [h] or None, val – per node: T, Tt, Tb – the faces of plates, q – the flow
    [W/m²], flow (held, exchange, given, stored), T0 …)."""
    o = spec.get("heat") or {}
    K.say(progress, "matrix", "przepływ ciepła: budowanie układu równań")
    f = Field(spec, md, fe, "heat")
    fix, flux, face, sig, by = {}, [], [], [], []
    vol = None
    if not f.conds:
        raise K.FemError("przepływ ciepła: brak warunków – zaznacz ściany, krawędzie albo elementy i podaj temperaturę, wymianę ciepła lub strumień")
    for c in f.conds:
        s = _table(c)
        k = len(sig)
        name = f"warunek cieplny na {c['on']}"
        if c["kind"] == "source":
            sig.append(s)
            vol = vol or f.volumes()
            q = vol(c["on"])
            if not q.any():
                raise K.FemError(f"{name}: źródło ciepła podaje się na elemencie")
            flux += [(int(u), float(q[u]), k) for u in np.nonzero(q)[0]]
            by.append((c, [], (len(flux) - np.count_nonzero(q), len(flux)), (0, 0)))
            continue
        pl, what, el = f.places(c)
        if not pl and c["kind"] == "temp" and "/" not in c["on"]:       # (a whole solid)
            pl, what = {int(u): 0.0 for u in np.nonzero(f.volumes()(c["on"]))[0]}, "solid"
        if not pl:
            raise K.FemError(f"{name}: w tym miejscu nie ma elementów, które przewodzą ciepło")
        side = {"top": 1.0, "bottom": -1.0}.get(c.get("side")) if what == "face" else None
        half = {}
        if what == "face" and (spec["layers"].get(el) or {}).get("role") == "płyty":
            half = {int(f.at[n]): v for (n, la), v in f.half.items() if la == el}
        sig.append(s)
        n0 = len(flux), len(face)
        if c["kind"] == "temp":
            if side is None:
                if half:                                 # (both faces the same)
                    sig.append([(0.0, 0.0)])
                    fix.update({half[u]: k + 1 for u in pl if u in half})
                fix.update(dict.fromkeys(pl, k))
            else:
                i = next(i for i in range(len(f.si)) if fe.layer_of_shell[f.si[i]] == el)
                h = STIFF * f.sp[i, 1] / f.sp[i, 0]
                face += [(u, half[u], side, a, h, 0.0, k) for u, a in pl.items() if a]
        elif c["kind"] == "exch":
            if what in ("point", "line"):
                raise K.FemError(f"{name}: wymianę ciepła podaje się na ścianie, krawędzi płyty albo pręcie")
            h, e = float(c.get("h") or 0.0), float(c.get("eps") or 0.0) * SIGMA
            if h <= 0 and e <= 0:
                raise K.FemError(f"{name}: podaj współczynnik przejmowania ciepła albo emisyjność")
            if half:
                for sd in (1.0, -1.0) if side is None else (side,):
                    face += [(u, half[u], sd, a, h, e, k) for u, a in pl.items() if a]
            else:
                face += [(u, NO, 0.0, a, h, e, k) for u, a in pl.items() if a]
        else:
            for u, a in pl.items():
                n_ = 2.0 if half and side is None else 1.0             # (both faces of a plate)
                flux.append((u, a * n_, k))
                if half and side is not None:
                    flux.append((half[u], a * side, k))
        by.append((c, list(pl) if c["kind"] == "temp" and side is None else [], (n0[0], len(flux)), (n0[1], len(face))))
    timed = f.timed
    if not timed:
        gone = f.loose(set(fix) | {p[0] for p in face})
        if len(gone):
            p = f.x[gone[0]]
            raise K.FemError(f"przepływ ciepła: część modelu w okolicy x = {p[0]:.2f}, y = {p[1]:.2f}, z = {p[2]:.2f} m nie ma ani podanej temperatury, ani wymiany ciepła – "
                             "jej temperatura ustalona nie istnieje")
        times = []
    else:
        end, n = float(o.get("end") or 24.0), min(max(int(o.get("n") or STEPS), 1), STEPS_MAX)
        times = [end * HOUR * (i + 1) / n for i in range(n)]
    T0 = float(o.get("T0") if o.get("T0") not in (None, "") else 20.0)
    u0 = np.zeros(f.n)
    u0[:f.nu] = T0
    K.say(progress, "solve", f"przepływ ciepła ({f.n} niewiadomych)", 0.0)
    with K._rust():
        got, fl = f.s.heat(list(fix.items()), flux, face, sig, K._b(u0), times, 2, progress and (lambda a, *_: K.say(progress, "solve", f"przepływ ciepła: {a * 100:.0f} % czasu", a)))
    out = []
    n_half = np.array([n for n, _ in f.half], np.int64)
    held = {u: i for i, u in enumerate(fix)}
    for i, (u, (w, at_)) in enumerate(zip(got, fl)):
        u = K._a(u, -1)
        now, taken, per = times[i] if timed else 0.0, set(), []
        for c, pl, (a, b), (d, e) in by:                 # the heat coming in by every condition [W] (a flow into the half difference – no heat)
            q = sum(at_[held[u_]] for u_ in pl if u_ not in taken and u_ < f.nu)
            taken.update(pl)
            q += sum(v * _at(sig[s], now) for u_, v, s in flux[a:b] if u_ < f.nu)
            for i_, j, sd, ar, h, ep, s in face[d:e]:
                t0, t1 = _at(sig[s], now), u[i_] + (sd * u[j] if j != NO else 0.0)
                q += ar * (h * (t0 - t1) + ep * ((t0 + 273.15) ** 4 - (t1 + 273.15) ** 4))
            per.append((c["on"], c["kind"], float(q), c.get("side")))
        T = f.nodes(u[:f.nu])
        q, el = f.flows(u)
        val = dict(T=T, hq=np.linalg.norm(q, axis=1), hqx=q[:, 0], hqy=q[:, 1], hqz=q[:, 2])
        th = None
        if len(f.si):
            d = np.where(f.TH >= 0, u[np.maximum(f.TH, 0)], np.nan)      # per plate element and corner
            th = np.zeros((len(fe.shells), 4))
            th[f.si] = np.nan_to_num(d)
            m = np.zeros(len(fe.X)), np.zeros(len(fe.X))
            np.add.at(m[0], n_half, u[f.nu:])
            np.add.at(m[1], n_half, 1.0)
            half = (m[0] / np.maximum(m[1], 1))[f.rep]
            if np.abs(half).max() > 1e-6 * max(np.nanmax(T) - np.nanmin(T), 1.0):
                val.update(Tt=T + half, Tb=T - half)
        t = times[i] / HOUR if timed else None
        name = "Temperatura ustalona" if t is None else f"t = {t:g} h" if round(t, 3) == t else f"t = {t:.3f} h"
        out.append(_result(fe, name.replace(".", ","), val, kind="heat", t=t, half=th, flow=per, sums=dict(zip(("held", "exch", "given", "stored"), w)), T0=T0, vec=q,
                           lo=float(np.nanmin(T)), hi=float(np.nanmax(T))))
    return out


def solve_seep(spec, md, fe, progress=None):
    """The steady flow of water: [Results]; r.field: val – head [m], pw – the pressure in the pores [kPa] (0 above the free surface), v – the velocity of
    filtration [m/s], grad – the hydraulic gradient; flow – per condition the inflow [m³/s]."""
    K.say(progress, "matrix", "filtracja: budowanie układu równań")
    f = Field(spec, md, fe, "seep")
    if not f.conds:
        raise K.FemError("filtracja: brak warunków – zaznacz ściany gruntu albo krawędzie przekroju i podaj poziom wody")
    z = f.x[:, 2]
    fix, drain, flux, by, tops = {}, [], [], [], []
    opened = np.zeros(len(fe.X), bool)                   # the nodes the water stands at
    for c in f.conds:
        name = f"warunek wodny na {c['on']}"
        pl, what, _ = f.places(c)
        if not pl:
            raise K.FemError(f"{name}: w tym miejscu nie ma gruntu, w którym płynie woda")
        v = float(c.get("v") or 0.0)
        if c["kind"] == "head":
            eps = 1e-6 * max(float(np.ptp(z)), 1.0)
            wet = [u for u in pl if z[u] <= v + eps]
            if not wet and what != "point":
                raise K.FemError(f"{name}: poziom wody z = {v:g} m leży poniżej tego miejsca")
            for u in wet or pl:
                fix.setdefault(u, v)
            drain += [u for u in pl if u not in wet]
            tops.append(v)
            opened[f.at_nodes(pl)] = True
        elif c["kind"] == "drain":
            drain += list(pl)
        else:
            flux += [(u, a * v) for u, a in pl.items()]
            if v > 0 and what in ("face", "edge"):
                drain += list(pl)
        by.append((c, set(pl)))
    if not fix:
        raise K.FemError("filtracja: podaj poziom wody co najmniej w jednym miejscu")
    gone = f.loose(fix)
    if len(gone):
        p = f.x[gone[0]]
        raise K.FemError(f"filtracja: część gruntu w okolicy x = {p[0]:.2f}, y = {p[1]:.2f}, z = {p[2]:.2f} m nie łączy się z miejscem o podanym poziomie wody")
    free = (spec.get("seep") or {}).get("free") is not False
    drain = sorted(set(drain) - set(fix))
    K.say(progress, "solve", f"filtracja ({f.n} niewiadomych)", 0.0)
    with K._rust():
        u, q, its, ok = f.s.seep([(int(a), float(b)) for a, b in fix.items()], [int(a) for a in drain], [(int(a), float(b)) for a, b in flux], max(tops), free,
                                 progress and (lambda a, *_: K.say(progress, "solve", "filtracja: położenie zwierciadła wody", min(a, 0.95))))
    u, q = K._a(u, -1), K._a(q, -1)
    given = np.zeros(f.n)
    for a, b in flux:
        given[a] += b
    q = q + given
    h = f.nodes(u)
    p = np.maximum(h - fe.X[:, 2], 0.0) * GAMMA_W
    vel, el = f.flows(u)
    # the gradient in the wet ground
    g = np.zeros((f.n, 2))
    with np.errstate(divide="ignore", invalid="ignore"):
        for conn, w, k in ((f.T, el[0], f.tp[:, None, :3]), (f.S, np.repeat(el[1][:, None, :3], 4, axis=1), f.sp[:, None, 1:4])):
            if len(conn):
                m = np.linalg.norm(w / k, axis=2)
                on = conn >= 0
                np.add.at(g[:, 0], conn[on], m[on])
                np.add.at(g[:, 1], conn[on], 1.0)
    grad = f.nodes((g[:, 0] / np.maximum(g[:, 1], 1.0))[:f.nu])
    dry = h < fe.X[:, 2] - 1e-6 * max(float(np.ptp(z)), 1.0)
    grad = np.where(dry & ~np.isnan(h), 0.0, grad)
    val = dict(head=h, pw=np.where(np.isnan(h), np.nan, p), v=np.linalg.norm(vel, axis=1), vx=vel[:, 0], vy=vel[:, 1], vz=vel[:, 2], grad=grad)
    seen, flow = set(), []
    for c, pl in by:
        flow.append((c["on"], c["kind"], float(sum(q[i] for i in pl - seen)), None))
        seen |= pl
    typed = sorted({la for la in f.par if f.par[la][0] and not permeability(spec["layers"][la])[2]}, key=lambda s: (len(s), s))
    tot = float(np.maximum(q, 0).sum()), float(-np.minimum(q, 0).sum())
    return [_result(fe, "Filtracja ustalona", val, kind="seep", t=None, flow=flow, total=tot, its=its, ok=ok, free=free, typical=typed, vec=vel, open=opened, lo=float(np.nanmin(h)), hi=float(np.nanmax(h)))]


def flow_paths(fe, r, seeds=260, steps=300):
    """The ways of the water particles of a steady flow: [(points n×3, times n [s] from the start of the way)] – along the velocity of filtration in the wet ground,
    evenly spread over it. Every particle moves with the calculated velocity at its place."""
    from scipy.spatial import cKDTree
    X, V, h = np.asarray(fe.X, float), np.asarray(r.field["vec"], float), np.asarray(r.field["val"]["head"], float)
    sh = np.array([(*s["n"], -1)[:4] for s in fe.shells], np.int64).reshape(-1, 4)
    flat = np.concatenate([sh[:, :3], sh[sh[:, 3] >= 0][:, [0, 2, 3]]])
    out = []
    for conn in (flat, np.asarray(fe.tets, np.int64)[:, :4] if len(fe.tets) else np.zeros((0, 4), np.int64)):
        conn = conn[~np.isnan(h[conn]).any(axis=1)] if len(conn) else conn
        conn = conn[(h[conn] >= X[conn][:, :, 2]).any(axis=1)] if len(conn) else conn      # (the wet ones)
        if not len(conn):
            continue
        P0, C = X[conn[:, 0]], X[conn].mean(axis=1)
        inv = np.linalg.pinv(np.swapaxes(X[conn[:, 1:]] - P0[:, None], 1, 2))
        tree, k = cKDTree(C), min(24, len(conn))
        size = float(np.linalg.norm(np.ptp(X[np.unique(conn)], axis=0)))
        ds, v0 = size / 150, np.linalg.norm(V[np.unique(conn)], axis=1).max()
        if not v0 > 0:
            continue

        def at(p):
            """The velocity at the points p, are they in the wet ground."""
            e = tree.query(p, k)[1].reshape(len(p), k)
            w = np.einsum("nkij,nkj->nki", inv[e], p[:, None] - P0[e])
            w = np.concatenate([1 - w.sum(axis=2, keepdims=True), w], axis=2)
            j = np.argmax(w.min(axis=2), axis=1)
            n = np.arange(len(p))
            w, c = w[n, j], conn[e[n, j]]
            v = np.einsum("nk,nkj->nj", w, V[c])
            return v, (w.min(axis=1) > -1e-3) & (np.einsum("nk,nk->n", w, h[c]) >= p[:, 2] - 1e-3 * ds) & (np.linalg.norm(v, axis=1) > 1e-6 * v0)
        cell = size / 16
        while True:                                      # (one start in every cell of a grid, as many as asked at most)
            _, i = np.unique(np.floor(C / cell).astype(np.int64), axis=0, return_index=True)
            if len(i) <= seeds:
                break
            cell *= 1.15
        start, half = C[i], []
        for sg in (-1.0, 1.0):
            p, live = start.copy(), np.arange(len(start))
            way, T, t = [[(q, 0.0)] for q in start], np.zeros(len(start)), 0
            for _ in range(steps):
                if not len(live):
                    break
                q = p[live]
                v, ok = at(q)
                live, q, v = live[ok], q[ok], v[ok]
                if not len(live):
                    break
                a = np.linalg.norm(v, axis=1)
                v2, ok = at(q + sg * v / a[:, None] * ds / 2)
                live, q, v2 = live[ok], q[ok], v2[ok]
                if not len(live):
                    break
                a = np.linalg.norm(v2, axis=1)
                p[live] = q + sg * v2 / a[:, None] * ds
                T[live] += ds / a
                for u in live:
                    way[u].append((p[u].copy(), T[u]))
            half.append(way)
        seen = set()
        ways = [(list(reversed(a)), b[1:]) for a, b in zip(*half)]
        for a, b in sorted(ways, key=lambda q: -len(q[0]) - len(q[1])):
            if len(a) + len(b) < 6:
                continue
            P = np.array([q for q, _ in a] + [q for q, _ in b])
            T = np.array([-s for _, s in a] + [s for _, s in b])
            c = {tuple(q) for q in np.floor(P / (cell / 2)).astype(np.int64)}
            if len(c - seen) < 0.5 * len(c):             # (beside another way)
                continue
            seen |= c
            out.append((P, T - T[0]))
    return out


def solve(spec, md, fe, kind, progress=None):
    return (solve_heat if kind == "heat" else solve_seep)(spec, md, fe, progress)


def key(spec, kind):
    """Everything the field depends on beside the model."""
    return [spec.get(kind) or {}, [c for c in spec.get("conds") or () if c["field"] == kind]]


# ------------------------------------------------------------------------------------------------ what the fields do to the structure
def free_strain(spec, md, fe, case, field=None):
    """The free strains of a case: (bars nb×3 – ε, the curvatures about y and z; plates ns×2 – ε, κ; solids nt×10 – ε at the nodes) or None. case.temp: {element: (ΔT,
    the difference of the faces: that at +z less that at −z)}; field – the result of the flow of heat, Tref – the temperature without strains."""
    L = spec["layers"]
    if not case.temp and field is None:
        return None
    nb, ns, nt = len(fe.beams), len(fe.shells), len(fe.tets)
    tb, ts, tt = np.zeros((nb, 3)), np.zeros((ns, 2)), np.zeros((nt, 10))
    al, lack = {}, []

    def alpha(la):
        if la not in al:
            al[la] = thermal(L[la])["alpha"]
            if al[la] is None:
                lack.append(la)
                al[la] = 0.0
        return al[la]
    if field is not None:
        Tref = float((spec.get("heat") or {}).get("T0") if (spec.get("heat") or {}).get("T0") not in (None, "") else 20.0)
        d = np.nan_to_num(field.field["val"]["T"] - Tref)
        for i, b in enumerate(fe.beams):
            tb[i, 0] += alpha(fe.layer_of_beam[i]) * d[list(fe.mesh_nodes(i))].mean()
        half = field.field.get("half")
        for i, s in enumerate(fe.shells):
            a = alpha(fe.layer_of_shell[i])
            ts[i, 0] += a * d[list(s["n"])].mean()
            if half is not None:
                ts[i, 1] += a * 2 * half[i, :len(s["n"])].mean() / s["p"]["t"]
        if nt:
            tt += np.array([alpha(la) for la in fe.layer_of_tet])[:, None] * d[fe.tets]
    if case.temp:
        prop = {}
        for i, la in enumerate(fe.layer_of_beam):
            v = case.temp.get(la)
            if v:
                if la not in prop:
                    prop[la] = K.section_props(L[la]["sec"])["h"]
                tb[i] += alpha(la) * np.array([v[0], v[1] / prop[la], 0.0])
        for i, la in enumerate(fe.layer_of_shell):
            v = case.temp.get(la)
            if v:
                ts[i] += alpha(la) * np.array([v[0], v[1] / fe.shells[i]["p"]["t"]])
        for i, la in enumerate(getattr(fe, "layer_of_tet", ())):
            v = case.temp.get(la)
            if v:
                tt[i] += alpha(la) * v[0]
    if lack:
        raise K.FemError(f"element {_names(lack)}: podaj współczynnik rozszerzalności cieplnej materiału")
    return tb, ts, tt


def load_cases(spec, md, fe, progress=None):
    """The free strains and the water of the load cases (once): the flow of heat and of water solved for them."""
    if getattr(fe, "cases_ready", False):
        return
    heat = seep = None
    for c in fe.cases:
        field = None
        if c.heat:
            heat = heat or solve_heat(spec, md, fe, progress)
            field = heat[-1]
            if field.field["t"] is not None and not isinstance(c.heat, (bool, str)):
                field = min(heat, key=lambda r: abs(r.field["t"] - float(c.heat)))
        c.warm = free_strain(spec, md, fe, c, field)
        c.warm_of = None if field is None else field.name
        if c.water:
            seep = seep or solve_seep(spec, md, fe, progress)[0]
            c.nodal_water = pore_forces(spec, fe, seep)
    fe.cases_ready = True


def pore_forces(spec, fe, r):
    """The forces of the flowing water on the ground (nn×6): the pressure in the pores, that of the water standing over the surface, the weight of the water in the pores."""
    L = spec["layers"]
    flows = {la: permeability(L[la]) is not None for la in dict.fromkeys(getattr(fe, "layer_of_tet", ()))}
    if not any(flows.values()):
        raise K.FemError("ciśnienie wody z filtracji działa na bryły gruntu – w tym modelu nie ma takiej bryły")
    on = np.array([flows[la] for la in fe.layer_of_tet], bool)
    more = {}
    for la, ok in flows.items():
        g = K.soil_of(L[la]) if ok else None
        more[la] = mats.soil_params(g)["gsat"] - K.layer_material(L[la])["gamma"] if g is not None else 0.0
    p = np.nan_to_num(r.field["val"]["pw"])[fe.tets] * on[:, None]
    with K._rust():
        return K._a(fe._model().pore(K._b(p), K._b([more[la] for la in fe.layer_of_tet]), K._b(r.field["open"], np.uint8)), -1, 6)
