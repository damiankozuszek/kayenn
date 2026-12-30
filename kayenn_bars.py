"""KAYENN – what the design of steel and of timber bars has in common (kayenn_steel, kayenn_timber): the chosen elements with their
parameters, the forces of all the combinations along the members, the lengths of buckling found in the model, the critical moment of
lateral-torsional buckling, the deflection between the supports. The members, stations and supports – kayenn_rcbar. No Qt."""
import copy
import math

import numpy as np

import kayenn_fem as K
import kayenn_lcr as lcr
import kayenn_rcbar as B

KINDS = ("belka", "słup")
HOLD = (None, "top", "both")                             # the compression flange held along the whole bar: as in the model, the upper one, both
LOAD_AT = ("top", "mid", "bottom")
# the parameters of both modules: lengths [m], by, bz – the length of buckling / the distance of the places held; None: from the model
COMMON = dict(kind=None, by=None, bz=None, ly=None, lz=None, lt=None, hold=None, zg="top", ltb=True, limit=250.0)
COMMON_LIMITS = dict(by=(0.1, 20, "współczynnik długości wyboczeniowej – od 0,1 do 20"), bz=(0.1, 20, "współczynnik długości wyboczeniowej – od 0,1 do 20"),
                     ly=(0.01, 1000, "długość wyboczeniowa – od 0,01 do 1000 m"), lz=(0.01, 1000, "długość wyboczeniowa – od 0,01 do 1000 m"),
                     lt=(0.01, 1000, "rozstaw stężeń bocznych – od 0,01 do 1000 m"), limit=(50, 1000, "ugięcie graniczne – od L/50 do L/1000"))


class Data:
    """The data of a module in the model: spec[key] = dict(els={bar element: parameters})."""

    def __init__(self, key, defaults, limits, choices, fits):
        self.key, self.defaults, self.fits = key, {**COMMON, **defaults}, fits
        self.limits = {**COMMON_LIMITS, **limits}
        self.choices = {"kind": (None, *KINDS), "hold": HOLD, "zg": LOAD_AT, **choices}

    def data(self, m):
        d = m.setdefault(self.key, {})
        d.setdefault("els", {})
        return d

    def bars(self, m):
        """The elements chosen for the design, in the order of the model."""
        els = (m.get(self.key) or {}).get("els") or {}
        return sorted((i for i in els if (m["els"].get(i) or {}).get("role") == "pręty"), key=int)

    def params(self, m, i):
        return {**self.defaults, **((m.get(self.key) or {}).get("els") or {}).get(i, {})}

    def check_param(self, key, v):
        """A value of a parameter as it is kept; FemError – out of the range."""
        if key in self.choices:
            if v not in self.choices[key]:
                raise K.FemError(f"nieznana wartość: {v}")
            return v
        if isinstance(self.defaults[key], bool):
            return bool(v)
        if v is None and self.defaults[key] is None:
            return None
        lo, hi, text = self.limits[key]
        if v is None or not lo <= float(v) <= hi:
            raise K.FemError(text)
        return float(v)

    def clean(self, m):
        """The data of elements that are gone dropped."""
        d = m.get(self.key)
        if not d:
            return
        d["els"] = {i: p for i, p in d.get("els", {}).items() if (m["els"].get(i) or {}).get("role") == "pręty"}
        if not d["els"]:
            m.pop(self.key)


# ------------------------------------------------------------------------------------------------ lateral-torsional buckling
NSIN = 6                                                 # the half-waves of the twist
NX = 33                                                  # the places of the moment along a length


def _waves():
    x = np.linspace(0, 1, NX)
    w = np.full(NX, 1.0)
    w[1:-1:2], w[2:-1:2] = 4.0, 2.0                      # Simpson
    w *= (x[1] - x[0]) / 3
    n = np.arange(1, NSIN + 1) * math.pi
    s, c = np.sin(np.outer(n, x)), np.cos(np.outer(n, x))
    p = s[:, None] * s[None]                             # φi φj
    d = (n[:, None, None] * c[:, None]) * (n[None, :, None] * c[None])        # φi′ φj′
    dd = 2 * d - (n[:, None, None] ** 2 + n[None, :, None] ** 2) * p          # (φi φj)″
    return n, p * w, d * w, dd * w


_W = _waves()


def critical(M, L, EIz, EIw, GJ, zj=0.0, zg=0.0):
    """The multiplier of the moments M (rows × NX places evenly along L, + compresses the upper side) at which a bar held at both ends of L
    against moving sideways and twisting (free to bend sideways and to warp) buckles by twisting – the classical theory of elastic stability:
    the least λ of (K + λ·A − λ²·G) φ = 0 for the twist φ as a sum of sines. zj – the unevenness of the section, positive for the
    larger flange above; zg – the height of the load over the shear centre. inf – never."""
    n, p, d, dd = _W
    M = np.atleast_2d(np.asarray(M, float))
    top = np.abs(M).max(axis=1)
    out = np.full(len(M), np.inf)
    on = top > 1e-9
    if not on.any() or L < 1e-6:
        return out
    m = M[on] / top[on, None]
    k = (EIw * (n / L) ** 4 + GJ * (n / L) ** 2) * L / 2
    q = 1 / np.sqrt(k)
    G = np.einsum("rx,ijx->rij", m * m, p) * L / EIz * q[:, None] * q
    if abs(zj) + abs(zg) < 1e-9:
        mu = np.sqrt(np.maximum(np.linalg.eigvalsh(G)[:, -1], 1e-300))
    else:
        A = (np.einsum("rx,ijx->rij", 2 * zj * m, d) + np.einsum("rx,ijx->rij", zg * m, dd)) / L * q[:, None] * q
        C = np.zeros((len(m), 2 * NSIN, 2 * NSIN))       # μ = 1 / λ: (μ² + μA − G) φ = 0
        C[:, :NSIN, NSIN:] = np.eye(NSIN)
        C[:, NSIN:, :NSIN], C[:, NSIN:, NSIN:] = G, -A
        e = np.linalg.eigvals(C)
        mu = np.where(np.abs(e.imag) < 1e-7 * (1 + np.abs(e.real)), e.real, 0.0).max(axis=1)
    out[on] = np.where(mu > 1e-150, 1 / np.maximum(mu, 1e-150), np.inf) / top[on]
    return out


def shape(M):
    """The moment diagrams M (rows × NX) of a length: (the larger end moment Mh, ψ, the moment Ms in between farthest from the line of the ends,
    loaded across?)."""
    a, b = M[:, 0], M[:, -1]
    x = np.linspace(0, 1, M.shape[1])
    off = M - (a[:, None] * (1 - x) + b[:, None] * x)
    k = np.abs(off).argmax(axis=1)
    r = np.arange(len(M))
    ms, dev = M[r, k], np.abs(off[r, k])
    big = np.abs(a) >= np.abs(b)
    mh, o = np.where(big, a, b), np.where(big, b, a)
    psi = np.divide(o, mh, out=np.ones(len(M)), where=np.abs(mh) > 1e-9)
    return mh, np.clip(psi, -1, 1), ms, dev > 0.02 * np.maximum(np.abs(M).max(axis=1), 1e-9)


# ------------------------------------------------------------------------------------------------ the study
class Study(B.Study):
    """The design of the chosen bars on the results of a calculation: spec – the model, low – its compiled form, fe, res – the finite element
    model with the results. The checks of a module: CHECKS; self.use[check] – the use of every station (1 – full), self.row[check] – the row of
    self.U (the combination) it comes from."""
    DATA = None
    CHECKS = ()

    def __init__(self, spec, low, fe, res):
        key = self.DATA.key
        self.m = {"els": spec["els"], key: copy.deepcopy(spec.get(key) or {"els": {}})}
        self.low, self.fe = low, fe
        of = {c["name"]: c for c in spec.get("cases") or ()}                 # (the compiled cases do not keep their kinds)
        self.cases = [{**of.get(c["name"], {}), **c} for c in low.get("cases") or ()]
        self.ids = self.DATA.bars(self.m)
        if not self.ids:
            raise K.FemError("wskaż pręty do wymiarowania: zaznacz je i kliknij Wymiaruj zaznaczone")
        self.bd = {i: self.element(i, self.m["els"][i], self.DATA.params(self.m, i)) for i in self.ids}
        self._members()
        self._forces(low, res)
        self._lengths()
        self.defl, self.alpha, self.sway, self.lost = {}, None, None, []

    def element(self, i, e, p):
        """The numbers of an element: dict(p, b, h, E, G, A, Iy, Iz, J …)."""
        raise NotImplementedError

    # --- the lengths of buckling
    def _chains(self):
        """Every bar of the model lies in a chain: the bars going straight on one after another. self.chain[k] = (the chain, the coordinate of its
        start along it, does it point along it); a chain = dict(steps, s – the coordinates of the nodes, n – the nodes, x)."""
        fe = self.fe
        at = {}
        for k, b in enumerate(fe.beams):
            for n in fe.joint_nodes(k):
                at.setdefault(int(n), []).append(k)
        self.bars_at, self.chain = at, {}

        def nxt(k, n):
            x = fe.beams[k]["R"][0]
            o = [q for q in at[n] if q != k and abs(fe.beams[q]["R"][0] @ x) > 0.9999]
            return o[0] if len(o) == 1 else None
        for k0 in range(len(fe.beams)):
            if k0 in self.chain:
                continue
            k, n, seen = k0, int(fe.joint_nodes(k0)[0]), {k0}
            while (o := nxt(k, n)) is not None and o not in seen:
                seen.add(o)
                a, b = map(int, fe.joint_nodes(o))
                k, n = o, b if a == n else a
            c = dict(steps=[], s=[0.0], n=[n])
            while k is not None and k not in self.chain:
                a, b = map(int, fe.joint_nodes(k))
                self.chain[k] = (c, c["s"][-1], a == n)
                c["steps"].append((k, a == n))
                n = b if a == n else a
                c["s"].append(c["s"][-1] + fe.beams[k]["L"])
                c["n"].append(n)
                k = nxt(k, n)
            c["x"] = fe.beams[c["steps"][0][0]]["R"][0] * (1 if c["steps"][0][1] else -1)

    def _anchored(self, k, n):
        """Is the bar k, leaving the node n, held somewhere on its way – a bar ending in the air holds nothing."""
        c, s, _ = self.chain[k]
        for q in c["n"]:
            if q != n and (q in self.fe.fix and any(self.fe.fix[q][:3]) or q in self.fe.spring or
                           any(not bar or abs(v @ c["x"]) < 0.9999 for _, v, bar in self.meet[q])):
                return True
        return False

    def _held(self, n, d, x, mine, up):
        """How the node n of a chain (axis x) is held against moving along d: 2 – by a support or bars, 1 – by plates only, 0 – free.
        mine – the bending stiffness of the bar itself (None: crossing bars are not looked at)."""
        fe = self.fe
        f, sp = fe.fix.get(n), fe.spring.get(n)
        if f is not None and sum(d[i] ** 2 for i in range(3) if f[i]) > 0.5 or sp is not None and sum(d[i] ** 2 for i in range(3) if sp[i] > 0) > 0.5:
            return 2
        plate = 0
        for k in self.bars_at.get(n, ()):
            b = fe.beams[k]
            v = b["R"][0]
            if abs(v @ x) > 0.9999:
                continue
            if abs(v @ d) > 0.3 and self._anchored(k, n):
                return 2
            if mine is not None and abs(v @ d) <= 0.3 and b["p"]["E"] * max(b["p"]["Iy"], b["p"]["Iz"]) > 1.5 * mine and self._anchored(k, n):
                return 2                                 # (lying on a stiffer bar)
        for _, v, bar in self.meet[n]:
            if not bar:
                if not v.any():
                    return 2                             # (in a solid)
                if abs(v @ d) < 0.7:
                    plate = 1
        return plate

    def _parts(self, c, d, x, mine=None, plates=True):
        """The lengths of a chain between the places held along d: [(from, to, a free end?)]."""
        s = c["s"]
        held = []
        for i, n in enumerate(c["n"]):
            h = self._held(n, d, x, mine, None)
            if h == 0 and i in (0, len(s) - 1):          # an end joined to anything – held
                others = [q for q in self.bars_at[n] if abs(self.fe.beams[q]["R"][0] @ x) < 0.9999]
                h = 2 if others or any(not bar for _, _, bar in self.meet[n]) else 0
            if h > (0 if plates else 1):
                held.append(s[i])
        if not held:
            return [(0.0, s[-1], True)]
        out = [(a, b, False) for a, b in zip(held, held[1:])]
        if held[0] > 1e-6:
            out.insert(0, (0.0, held[0], True))
        if held[-1] < s[-1] - 1e-6:
            out.append((held[-1], s[-1], True))
        return out

    def _lengths(self):
        """The lengths of buckling of every member: q["seg"] = {"y", "z", "s" (the upper side compressed), "t" (the lower one)}: [the part], q["on"] –
        {…: the number of the part of every station}. A part: L – the length of buckling, cant – with a free end, idx, x, fy, fz – its stations,
        their places 0–1 and the signs of My, Mz in the axes of the member; full – the design knows the forces along the whole of it."""
        self._chains()
        of = {}
        for j, q in enumerate(self.mem):
            k, fwd = q["bars"][0]
            c, s, along = self.chain[k]
            q["chain"], q["fwd"] = c, along == fwd
            s0 = s if along == fwd else s + self.fe.beams[k]["L"]
            q["c0"] = s0
            u = self.u[q["at"]] - q["a"]
            q["cs"] = s0 + (u if q["fwd"] else -u)
            of.setdefault(id(c), []).append(j)
        for j, q in enumerate(self.mem):
            c, d, p = q["chain"], self.bd[q["id"]], self.bd[q["id"]]["p"]
            mine = d["E"] * d["Iy"]
            lines = dict(y=self._parts(c, q["z"], q["x"], mine), z=self._parts(c, q["y"], q["x"]))
            lines["s"], lines["t"] = lines["z"], self._parts(c, q["y"], q["x"], plates=False)
            q["plates"] = lines["s"] != lines["t"]
            q["seg"], q["on"] = {}, {}
            for w, parts in lines.items():
                on = np.zeros(len(q["cs"]), int)
                keep = []
                for a, b, cant in parts:
                    inside = (q["cs"] >= a - 1e-6) & (q["cs"] <= b + 1e-6)
                    if not inside.any() or min(b, q["cs"].max()) - max(a, q["cs"].min()) < 1e-6:
                        continue
                    on[inside] = len(keep)
                    keep.append(self._part(q, of[id(c)], a, b, cant, w, p))
                q["seg"][w], q["on"][w] = keep, on

    def _part(self, q, J, a, b, cant, w, p):
        L = b - a
        auto = False
        if w in "yz":
            own, f = p["l" + w], p["b" + w]
            auto = own is None and f is None
            L = own if own is not None else L * f if f is not None else L * (2.0 if cant else 1.0)
        else:
            L = p["lt"] if p["lt"] is not None else L * (2.0 if cant else 1.0)
        idx, x, fy, fz, cover = [], [], [], [], 0.0
        for j in J:
            m = self.mem[j]
            s = m["cs"]
            on = np.nonzero((s >= a - 1e-6) & (s <= b + 1e-6))[0]
            got = min(b, s.max()) - max(a, s.min())
            if not len(on) or got < 1e-6:
                continue
            cover += got
            idx.append(m["at"].start + on)
            x.append(np.clip((s[on] - a) / (b - a), 0, 1))
            fy.append(np.full(len(on), 1.0 if m["z"] @ q["z"] > 0 else -1.0))
            fz.append(np.full(len(on), 1.0 if m["y"] @ q["y"] > 0 else -1.0))
        x = np.concatenate(x)
        o = np.argsort(x, kind="stable")
        return dict(a=a, b=b, L=L, auto=auto, Lr=np.full(len(self.U), L), cant=cant, full=cover > 0.999 * (b - a), x=x[o],
                    **{k: np.concatenate(v)[o] for k, v in (("idx", idx), ("fy", fy), ("fz", fz))})

    def station_forces(self, r):
        """(the compression of the bars of the model kept too – for the buckling of the whole)"""
        L = np.array([b["L"] for b in self.fe.beams])
        self.press = getattr(self, "press", [])
        st = getattr(r, "state", None)
        self.press.append((r.beam_end[:, 0] + r.beam_q[:, 0] * L / 2, None if st is None else (np.asarray(st), getattr(r, "hinges", None) or [[] for _ in L])))
        return super().station_forces(r)

    def structure(self, progress=None):
        """The lengths of buckling from the modes of the whole structure under every combination (kayenn_lcr): part["Lr"] – for the rows of self.U where
        nothing is given by hand, part["Lg"] – what the structure gives; self.alpha – the smallest multiplier of the loads of every row, self.sway – that of
        the first mode moving the ends of the bars."""
        fe, parts, of = self.fe, [], []
        for q in self.mem:
            c, d = q["chain"], self.bd[q["id"]]
            for w, ax, dr, EI in (("y", 0, q["z"], d["E"] * d["Iy"]), ("z", 1, q["y"], d["E"] * d["Iz"])):
                for g in q["seg"][w]:
                    at = [i for i, s in enumerate(c["s"]) if g["a"] - 1e-6 <= s <= g["b"] + 1e-6]
                    steps = [k for k, _ in c["steps"][at[0]:at[-1]]]
                    if any(fe.beams[k]["p"].get("work", "pręt") != "pręt" for k in steps):
                        continue                         # (a pinned bar is one bar with the whole length)
                    ends = [(c["n"][at[0]], fe.beams[steps[0]]["e"]), (c["n"][at[-1]], fe.beams[steps[-1]]["e"])]
                    axis = {k: ax if abs(fe.beams[k]["R"][1] @ q["y"]) > 0.7 else 1 - ax for k in steps}
                    N = np.maximum(-(self.U @ self.S[:, g["idx"], 0]), 0.0).max(axis=1)
                    parts.append(dict(bars=axis, a=ends[0], b=ends[1], d=dr, EI=EI, N=N, L=g["b"] - g["a"], one=len(steps) < 2))
                    of.append(g)
        N = self.U @ np.array([p for p, _ in self.press])
        st = None
        if not self.linear and any(s is not None for _, s in self.press):
            st = [self.press[int(np.argmax(u))][1] or (np.zeros(len(fe.beams), np.uint8), [[] for _ in fe.beams]) for u in self.U]
        L, self.alpha, self.sway, self.lost = lcr.find(fe, parts, N, st, progress)
        for g, x in zip(of, L):
            g["Lg"] = x
            if g["auto"]:
                g["Lr"] = np.where(np.isnan(x), g["L"], x)

    def held(self, g, rows):
        """(the lengths of buckling of a part under the combinations rows, do its ends move)."""
        L = g["Lr"][rows]
        return L, L > (g["b"] - g["a"]) * 1.0005

    # --- the forces of the combinations
    def forces(self, rows, at):
        """The forces of the combinations rows (numbers of self.U) at the stations at: rows × stations × 6 (N, Vy, Vz, T, My, Mz)."""
        return np.tensordot(self.U[rows], self.S[:, at], axes=1)

    def along(self, g, rows):
        """What acts on a part g: (the largest compression [kN] ≥ 0, My, Mz at NX places evenly along it, the largest |My|, |Mz|)."""
        F = self.forces(rows, g["idx"])
        My, Mz = F[..., 4] * g["fy"], F[..., 5] * g["fz"]
        x = np.linspace(0, 1, NX)
        u, at = np.unique(g["x"], return_index=True)
        if len(u) < 2:
            pick = lambda v: np.repeat(v[:, at[:1]], NX, axis=1)
        else:
            i = np.clip(np.searchsorted(u, x, side="right") - 1, 0, len(u) - 2)
            t = np.clip((x - u[i]) / (u[i + 1] - u[i]), 0, 1)
            pick = lambda v: v[:, at[i]] * (1 - t) + v[:, at[i + 1]] * t
        return np.maximum(-F[..., 0].min(axis=1), 0.0), pick(My), pick(Mz), np.abs(My).max(axis=1), np.abs(Mz).max(axis=1)

    def moment_crit(self, d, g, My, side, zg):
        """The critical moments [kNm] of the diagrams My on the part g (inf – no danger). side: 0 – any flange compressed, 1 – the lower one only."""
        EIz, EIw, GJ = d["Ecr"] * min(d["Iz"], d["Iy"]), d["Ecr"] * d["Iw"], d["Gcr"] * d["J"]
        M = np.minimum(My, 0.0) if side else My
        if side:
            zg = 0.0                                     # (loaded through the plate that holds the upper side)
        top = np.abs(M).max(axis=1)
        if g["cant"] or not g["full"]:
            sign = np.where(M[np.arange(len(M)), np.abs(M).argmax(axis=1)] < 0, -1.0, 1.0)
            M, zg = np.repeat((top * sign)[:, None], NX, axis=1), 0.0
        with np.errstate(invalid="ignore"):              # (no moment – no limit)
            return critical(M, g["L"], EIz, EIw, GJ, d["zj"], zg) * top

    # --- the checks
    def evaluate(self, j, d, rows, stop=None):
        """The use of the member j with the numbers d under the combinations rows: {check: (use – stations, row – stations)}."""
        raise NotImplementedError

    def check(self, progress=None):
        n = len(self.el)
        self.use = {c: np.zeros(n) for c in self.CHECKS}
        self.row = {c: np.zeros(n, int) for c in self.CHECKS}
        self.extra = {}
        self.structure(progress)
        rows = np.arange(len(self.U))
        for j, q in enumerate(self.mem):
            K.say(progress, "solve", f"pręt {q['id']}", j / len(self.mem))
            for c, (u, r) in self.evaluate(j, self.bd[q["id"]], rows).items():
                self.use[c][q["at"]], self.row[c][q["at"]] = u, r
        self.lbuck = np.full((len(self.el), 2), np.nan)  # Lcr,y, Lcr,z under the combination that decides on the stability
        for q in self.mem:
            for a, w in enumerate("yz"):
                for n, g in enumerate(q["seg"][w]):
                    k = q["at"].start + np.nonzero(q["on"][w] == n)[0]
                    self.lbuck[k, a] = g["Lr"][self.row["stab"][k]]
        self.total = np.max([self.use[c] for c in self.CHECKS], axis=0)
        self.gov = np.argmax([self.use[c] for c in self.CHECKS], axis=0)
        K.say(progress, "solve", "", 1.0)

    @staticmethod
    def _blocks(rows, width):
        """The rows in blocks small enough for the memory."""
        step = max(int(400000 / max(width, 1)), 1)
        return [rows[k:k + step] for k in range(0, len(rows), step)]

    # --- the deflection
    def _sag(self, f):
        """(the curvature, the deflection of shear) at every station under the factors f of the load cases."""
        F = np.tensordot(f, self.S[..., 4], axes=1)
        EI = np.array([self.bd[q["id"]]["E"] * self.bd[q["id"]]["Iy"] for q in self.mem])[self.el]
        GA = np.array([self.bd[q["id"]]["G"] * self.bd[q["id"]]["As"] for q in self.mem])[self.el]
        return F / EI, F / GA

    def deflect(self, progress=None):
        """The deflection of the beams between their supports under every characteristic combination: self.defl[(name, kind)]; the kinds – sags()."""
        self.defl = {}
        L = [(line, self._props(line)) for line in self.lines()]
        todo = [(k, name, kind, f) for k, name in enumerate(self.cname) for kind, f in self.sags(k)]
        for n, (k, name, kind, f) in enumerate(todo):
            if n % 20 == 0:
                K.say(progress, "solve", f"{name}", n / len(todo))
            ka, sh = self._sag(f)
            q = dict(name=name, kind=kind, f=np.full(len(self.el), np.nan), r=np.zeros(len(self.el)), spans=[], loose=[])
            for line, props in L:
                self._line(q, ka, line, props, sh, self.limit_key(kind))
            self.defl[name, kind] = q
        K.say(progress, "solve", "", 1.0)
        return self.defl

    def sags(self, k):
        """What is checked under the characteristic combination k: [(a kind, the factors of the cases)]."""
        return [("w", self.Ch[k])]

    def limit_key(self, kind):
        return "limit"

    def worst(self):
        if not self.defl:
            return None
        return max(self.defl, key=lambda k: max([x["ratio"] for x in self.defl[k]["spans"]] + [0.0]))

    def envelope(self):
        """The largest use of the deflection at every station (NaN – no beam) and the deflection [m] there."""
        r, f = np.full(len(self.el), np.nan), np.full(len(self.el), np.nan)
        for q in self.defl.values():
            new = ~np.isnan(q["f"]) & (np.isnan(r) | (q["r"] > r))
            r[new], f[new] = q["r"][new], q["f"][new]
        return r, f

    def spans(self):
        """The worst result of every span: [the span + name, kind], the most used first."""
        best = {}
        for q in self.defl.values():
            for s in q["spans"]:
                k = (tuple(s["ids"]), s["A"], s["B"])
                if k not in best or s["ratio"] > best[k]["ratio"]:
                    best[k] = {**s, "name": q["name"], "kind": q["kind"]}
        return sorted(best.values(), key=lambda s: -s["ratio"])

    def member_worst(self):
        """The worst station of every element: [(element, station, use, check)] in the order of the elements."""
        out = []
        for i in self.ids:
            at = np.nonzero(np.array([q["id"] == i for q in self.mem])[self.el])[0]
            k = int(at[np.argmax(self.total[at])])
            out.append((i, k, float(self.total[k]), self.CHECKS[self.gov[k]]))
        return out

    # --- a section that is enough
    def candidates(self, i):
        """The sections to choose from for the element i: [(sec, what to tell)], the lightest first; FemError – no list."""
        raise NotImplementedError

    def propose(self, ids, progress=None):
        """The lightest section of the list of the first of the elements ids (they have one section) that carries the present forces of all of them and
        does not sag too much (the bending stiffness): (sec, text, use) or None."""
        i = ids[0]
        e = self.m["els"][i]
        J = [j for j, q in enumerate(self.mem) if q["id"] in ids]
        J.sort(key=lambda j: -self.total[self.mem[j]["at"]].max())
        some = np.unique(np.concatenate([self.row[c][self.mem[j]["at"]] for j in J for c in self.CHECKS]))
        every = np.arange(len(self.U))
        sag = max([s["ratio"] for s in self.spans() if set(ids) & set(s["ids"])] + [0.0]) * self.bd[i]["E"] * self.bd[i]["Iy"]
        for sec, text in self.candidates(i):
            K.say(progress, "solve", text, None)
            try:
                D = {n: self.element(n, {**e, "sec": sec}, self.bd[n]["p"]) for n in ids}
            except K.FemError:
                continue
            d = D[i]
            if sag > d["E"] * d["Iy"] * 1.0001:
                continue
            use, ok = 0.0, True
            for rows in (some, every):
                for j in J:
                    use = max(use, max(float(u.max()) for u, _ in self.evaluate(j, D[self.mem[j]["id"]], rows).values()))
                    ok = use <= 1.0
                    if not ok:
                        break
                if not ok:
                    break
            if ok:
                return sec, text, max(use, sag / (d["E"] * d["Iy"]))
        return None
