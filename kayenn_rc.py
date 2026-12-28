"""KAYENN – the design of reinforced concrete shells (slabs, walls) of a calculation by PN-EN 1992-1-1:2008 (EN 1992-1-1:2004 + AC:2008)
with the national annex: the required bars of both faces and directions, the bars of the user, cracks, the deflection with cracked
concrete, the spans found by the program. The numbers of the sections – Rust (mesher/src/rc.rs). No Qt.

The model keeps spec["rc"] = dict(els={plate: parameters}, bars=[…], spans=[…]):
  bars   dict(nr, on=[plates], side "b"|"t", dir "x"|"y", fi, s [mm], p – the corners of the area, None – the whole plates); bars lying in one
         place add up
  spans  dict(nr, p=[A, B]) – a span of the user for the deflection
Layers of bars: xb, yb, xt, yt – x, y at the bottom (the side opposite to the local axis z), x, y at the top."""
import copy
import math
import re

import numpy as np

import kayenn_fem as K

LAYERS = ("xb", "yb", "xt", "yt")
DEFAULTS = dict(fyk=500.0, cb=25.0, ct=25.0, fb=10.0, ft=10.0, outer="x", angle=0.0, wb=0.3, wt=0.3, full=True, cmin=True, comp=False,
                rh=50.0, t0=28.0, cem="N", phi=None, ecs=None, dg=16.0, limit=250.0)
ES = 200e6
DIAMETERS = (6, 8, 10, 12, 14, 16, 20, 25, 28, 32)
CEMENTS = ("S", "N", "R")
# number: (the least, the largest value), the message
LIMITS = dict(fyk=(400, 600, "granica plastyczności stali – od 400 do 600 MPa (PN-EN 1992-1-1, 3.2.2(3)P)"),
              cb=(5, 150, "otulina – od 5 do 150 mm"), ct=(5, 150, "otulina – od 5 do 150 mm"),
              fb=(4, 40, "średnica prętów – od 4 do 40 mm"), ft=(4, 40, "średnica prętów – od 4 do 40 mm"),
              wb=(0.05, 0.4, "szerokość rysy – od 0,05 do 0,4 mm"), wt=(0.05, 0.4, "szerokość rysy – od 0,05 do 0,4 mm"),
              angle=(-90, 90, "kąt prętów x – od −90 do 90°"),
              rh=(20, 100, "wilgotność względna – od 20 do 100 %"), t0=(1, 10000, "wiek betonu przy obciążeniu – od 1 dnia"),
              phi=(0, 10, "współczynnik pełzania – od 0 do 10"), ecs=(0, 2, "odkształcenie skurczowe – od 0 do 2 ‰"),
              dg=(4, 63, "wymiar kruszywa – od 4 do 63 mm"), limit=(100, 1000, "ugięcie graniczne – od L/100 do L/1000"))
WHY = {0: "–", 1: "nośność (SGN)", 2: "zbrojenie minimalne", 3: "największy rozstaw prętów", 4: "zbrojenie minimalne ze względu na zarysowanie",
       5: "szerokość rys", 6: "naprężenie w zbrojeniu", 7: "ściskanie betonu"}
F_CONC, F_MAX, F_SLS = 1, 2, 4
# what the design needs: the kinds of the combinations (kayenn_combos.SETS)
NEED = (("nośności (SGN)", ("str", "geo")), ("charakterystycznej", ("char",)), ("quasi-stałej", ("quasi",)))


def data(m):
    """The design data of the model (made when missing)."""
    d = m.setdefault("rc", {})
    for k, v in (("els", {}), ("bars", []), ("spans", [])):
        d.setdefault(k, v)
    return d


def plates(m):
    """The plates chosen for the design, in the order of the model."""
    els = (m.get("rc") or {}).get("els") or {}
    return sorted((i for i in els if (m["els"].get(i) or {}).get("role") == "płyty"), key=int)


def params(m, i):
    return {**DEFAULTS, **((m.get("rc") or {}).get("els") or {}).get(i, {})}


def check_param(key, v):
    """A value of a parameter as it is kept; FemError – out of the range."""
    if key == "outer":
        ok = v in ("x", "y")
    elif key == "cem":
        ok = v in CEMENTS
    elif key in ("full", "cmin", "comp"):
        return bool(v)
    else:
        if v is None and key in ("phi", "ecs"):
            return None
        lo, hi, text = LIMITS[key]
        if v is None or not lo <= float(v) <= hi:
            raise K.FemError(text)
        return float(v)
    if not ok:
        raise K.FemError(f"nieznana wartość: {v}")
    return v


def clean(m):
    """The data of elements that are gone dropped."""
    d = m.get("rc")
    if not d:
        return
    ok = lambda i: (m["els"].get(i) or {}).get("role") == "płyty"
    d["els"] = {i: p for i, p in d.get("els", {}).items() if ok(i)}
    for b in d.get("bars", []):
        b["on"] = [i for i in b["on"] if i in d["els"]]
    d["bars"] = [b for b in d.get("bars", []) if b["on"]]
    if not (d["els"] or d["bars"] or d.get("spans")):
        m.pop("rc")


# ------------------------------------------------------------------------------------------------ concrete
def grade(name):
    """fck [MPa] of the material name „C30/37”, None – not a concrete of the code."""
    q = re.match(r"\s*L?C\s*(\d+)\s*/\s*\d+", str(name or ""))
    return float(q[1]) if q else None


def concrete(fck):
    """Table 3.1: fcm, fctm, Ecm [MPa]."""
    fcm = fck + 8
    return dict(fck=fck, fcm=fcm, fctm=0.30 * fck ** (2 / 3) if fck <= 50 else 2.12 * math.log(1 + fcm / 10),
                Ecm=22000 * (fcm / 10) ** 0.3)


def creep(fck, h, rh, t0, cem="N"):
    """φ(∞, t0) by Annex B.1; h – the thickness [m] (h0 = 2Ac/u = h – both faces dry)."""
    fcm, h0 = fck + 8, h * 1000
    a1, a2 = ((35 / fcm) ** 0.7, (35 / fcm) ** 0.2) if fcm > 35 else (1.0, 1.0)
    rhf = (1 + (1 - rh / 100) / (0.1 * h0 ** (1 / 3)) * a1) * a2
    t = max(t0 * (9 / (2 + t0 ** 1.2) + 1) ** {"S": -1, "N": 0, "R": 1}[cem], 0.5)
    return rhf * 16.8 / math.sqrt(fcm) / (0.1 + t ** 0.20)


def shrinkage(fck, h, rh, cem="N"):
    """εcs(∞) = εcd + εca (3.1.4(6), B.2)."""
    ads1, ads2 = {"S": (3, 0.13), "N": (4, 0.12), "R": (6, 0.11)}[cem]
    brh = 1.55 * (1 - (rh / 100) ** 3)
    e0 = 0.85 * (220 + 110 * ads1) * math.exp(-ads2 * (fck + 8) / 10) * 1e-6 * brh
    kh = float(np.interp(h * 1000, (100, 200, 300, 500), (1.0, 0.85, 0.75, 0.70)))
    return kh * e0 + 2.5 * (fck - 10) * 1e-6


def unfit(m, i):
    """Why the bars of both faces with their covers do not fit in the thickness of a plate; None – they do."""
    p, h = params(m, i), float(m["els"][i].get("t", 0.2) or 0.2) * 1000
    need = p["cb"] + p["ct"] + 2 * p["fb"] + 2 * p["ft"]
    if need <= h + 1e-6:
        return None
    n = lambda v: f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",")
    return (f"płyta {i}: otuliny i pręty zajmują {n(need)} mm ({n(p['cb'])} + 2·{n(p['fb'])} + 2·{n(p['ft'])} + {n(p['ct'])}), a grubość to {n(h)} mm "
            f"– zmniejsz otulinę albo średnicę, albo zwiększ grubość")


def plate_data(m, i, fit=True):
    """The numbers of a plate for the design [m, kPa]; FemError – what is missing. fit=False – also when the bars do not fit (while the
    parameters are being changed one after another)."""
    p, e = params(m, i), m["els"][i]
    fck = grade(e.get("mat", K.MATERIAL_DEFAULT))
    if fck is None:
        raise K.FemError(f"płyta {i}: materiał „{e.get('mat')}” nie jest betonem klasy C…/… – wybierz beton z bazy materiałów")
    h = float(e.get("t", 0.2) or 0.2)
    c = concrete(fck)
    phi = p["phi"] if p["phi"] is not None else creep(fck, h, p["rh"], p["t0"], p["cem"])
    ecs = p["ecs"] * 1e-3 if p["ecs"] is not None else shrinkage(fck, h, p["rh"], p["cem"])
    if fit and unfit(m, i):
        raise K.FemError(unfit(m, i))
    return dict(p=p, h=h, creep=phi, ecs=ecs, **c)


def levels(p, fi):
    """The distances of the axes of the bars xb, yb, xt, yt from their faces [m]; fi – their diameters [mm] (n×4)."""
    fi = np.asarray(fi, float).reshape(-1, 4)
    a = np.empty_like(fi)
    o, n = (0, 1) if p["outer"] == "x" else (1, 0)
    for k, c in ((0, p["cb"]), (2, p["ct"])):
        a[:, k + o] = c + fi[:, k + o] / 2
        a[:, k + n] = c + fi[:, k + o] + fi[:, k + n] / 2
    return a / 1000


def bar_area(fi):
    """The area of a bar [m²], the diameter in mm."""
    return math.pi * (np.asarray(fi, float) / 1000) ** 2 / 4


def clear_spacing(fi, dg):
    """The least spacing of the bars [mm] (8.2(2)): the clear distance ≥ φ, dg + 5, 20 mm."""
    return fi + max(fi, dg + 5, 20.0)


def inside(P, poly):
    """Which points (n×2) lie in the polygon."""
    P, Q = np.asarray(P, float), np.asarray(poly, float)
    out = np.zeros(len(P), bool)
    for a, b in zip(Q, np.roll(Q, -1, axis=0)):
        c = (a[1] > P[:, 1]) != (b[1] > P[:, 1])
        if c.any():
            out[c] ^= P[c, 0] < (b[0] - a[0]) * (P[c, 1] - a[1]) / (b[1] - a[1]) + a[0]
    return out


def combinations(low, res):
    """What the design counts from: (the results of the load cases, {"str" – with the geotechnical and accidental ones, "char", "quasi": the
    combinations}, a linear model); FemError – what is missing."""
    combos = low.get("combos") or []
    sets = {}
    for name, keys in NEED:
        L = [c for c in combos if c.get("ls") in keys]
        if not L:
            raise K.FemError(f"brakuje kombinacji {name} – wygeneruj kombinacje według PN-EN 1990")
        sets[keys[0]] = L
    sets["str"] = sets["str"] + [c for c in combos if c.get("ls") == "acc"]
    res = [r for r in res if not getattr(r, "buckling", None) and not getattr(r, "modal", None)]
    if not res:
        raise K.FemError("najpierw oblicz model (statyka)")
    return res, sets, not (getattr(res[0], "nonlinear", False) or getattr(res[0], "cracking", False))


class Study:
    """The design of the chosen plates on the results of a calculation: spec – the model, low – its compiled form, fe, res – the finite
    element model with the results of the load cases."""

    def __init__(self, spec, low, fe, res):
        self.m = {"els": spec["els"], "rc": copy.deepcopy(data(copy.deepcopy(spec.get("rc") and {"rc": spec["rc"]} or {})))}
        self.fe = fe
        ids = plates(self.m)
        if not ids:
            raise K.FemError("wskaż płyty do wymiarowania: zaznacz je i kliknij Wymiaruj zaznaczone")
        self.ids, self.pd = ids, {i: plate_data(self.m, i) for i in ids}
        at = {i: k for k, i in enumerate(ids)}
        self.el = np.array([k for k, lay in enumerate(fe.layer_of_shell) if lay in at], np.int64)
        if not len(self.el):
            raise K.FemError("siatka nie ma elementów wskazanych płyt – oblicz model")
        self.pl = np.array([at[fe.layer_of_shell[k]] for k in self.el], np.int64)
        X = fe.X
        geo = [K.shell_axes(X[list(fe.shells[k]["n"])]) for k in self.el]
        self.R, self.C = np.array([g[0] for g in geo]), np.array([g[1] for g in geo])
        ang = np.radians([self.pd[ids[k]]["p"]["angle"] for k in self.pl])
        self.cs = np.column_stack([np.cos(ang), np.sin(ang)])
        # the directions of the bars x, y in the space
        self.bx = self.cs[:, :1] * self.R[:, 0] + self.cs[:, 1:] * self.R[:, 1]
        self.by = np.cross(self.R[:, 2], self.bx)
        self.sec = self.sections(np.array([[self.pd[ids[k]]["p"][x] for x in ("fb", "fb", "ft", "ft")] for k in self.pl]))
        self._forces(low, res)
        self.des = self.sls = self.eff = None
        self.short = None
        self.defl = {}

    # --- the forces
    def _forces(self, low, res):
        self.res, self.sets, self.linear = combinations(low, res)
        res, sets = self.res, self.sets
        allc = sets["str"] + sets["char"] + sets["quasi"]
        if self.linear:
            names = [r.name for r in res]
            S = np.stack([r.shell[self.el, :6] for r in res])
            F = np.array([[float((c.get("f") or {}).get(n) or 0.0) for n in names] for c in allc])
        else:                                            # (each combination – a solution of its own)
            S = np.stack([K.combine(self.fe, res, c["name"], c.get("f") or {}).shell[self.el, :6] for c in allc])
            F = np.eye(len(allc))
        a, b = len(sets["str"]), len(sets["str"]) + len(sets["char"])
        rows = lambda q: np.unique(q, axis=0)
        acc = np.array([c.get("ls") == "acc" for c in sets["str"]], np.uint8)
        U = np.unique(np.column_stack([acc, F[:a]]), axis=0)
        self.S, self.acc, self.U, self.Ch, self.Q = S, U[:, 0].astype(np.uint8), U[:, 1:], rows(F[a:b]), rows(F[b:])

    def sections(self, fi):
        """The rows of the sections for Rust with the diameters fi [mm] (per element, layers)."""
        out = np.zeros((len(self.el), 23))
        for k, i in enumerate(self.ids):
            at = np.nonzero(self.pl == k)[0]
            d, p = self.pd[i], self.pd[i]["p"]
            out[at, 0] = d["h"]
            out[at, 1:3] = self.cs[at]
            out[at, 3:7] = levels(p, fi[at])
            out[at, 7:11] = fi[at] / 1000
            out[at, 11:19] = (d["fck"] * 1000, d["fctm"] * 1000, d["Ecm"] * 1000, d["creep"], p["fyk"] * 1000, ES, p["wb"] / 1000, p["wt"] / 1000)
            out[at, 19], out[at, 20], out[at, 22] = p["full"], p["comp"], p["cmin"]
            wall = np.abs(self.R[at, 2, 2]) < 0.3
            out[at, 21] = np.where(wall, np.where(np.abs(self.bx[at, 2]) > np.abs(self.by[at, 2]), 1, 2), 0)
        return out

    def _design(self, sec, at=None):
        at = slice(None) if at is None else at
        sec = sec[at]
        with K._rust():
            r = K._kayenn_mesh().rc_design(K._b(sec), K._b(self.S[:, at]), K._b(self.U), K._b(self.acc, np.uint8), K._b(self.Ch), K._b(self.Q))
        r = np.frombuffer(r, float).reshape(-1, 30)
        return dict(req=r[:, :4], ten=r[:, 4:8], com=r[:, 8:12], why=r[:, 12:16].astype(int), use=r[:, 16], flag=r[:, 17].astype(int), sls=r[:, 18:])

    # --- the required bars
    def design(self):
        """The required bars [m²/m] with the basic diameters."""
        self.des = self._design(self.sec)
        self.set_bars(self.m["rc"]["bars"])
        return self.des

    # --- the bars of the user
    def flat(self, i, P):
        """Points in the plane coordinates of the plate i: the axes of the bars from its first element."""
        k = int(np.nonzero(self.pl == self.ids.index(i))[0][0])
        P = np.asarray(P, float).reshape(-1, 3) - self.C[k]
        return np.column_stack([P @ self.bx[k], P @ self.by[k]])

    def covered(self, b):
        """The elements (indices of el) with the bars b."""
        out = np.zeros(len(self.el), bool)
        for i in b["on"]:
            if i in self.ids:
                at = np.nonzero(self.pl == self.ids.index(i))[0]
                out[at] = True if not b.get("p") else inside(self.flat(i, self.C[at]), self.flat(i, b["p"]))
        return out

    def set_bars(self, bars):
        """The bars of the user: their sums, the bars taken for the check (where the user's are too few – the calculated ones)."""
        self.m["rc"]["bars"] = copy.deepcopy(bars)
        n = len(self.el)
        A, N, NF, NF2 = np.zeros((n, 4)), np.zeros((n, 4)), np.zeros((n, 4)), np.zeros((n, 4))
        for b in bars:
            k = LAYERS.index(b["dir"] + b["side"])
            c, q = self.covered(b), 1000.0 / b["s"]
            A[c, k] += q * bar_area(b["fi"])
            N[c, k] += q
            NF[c, k] += q * b["fi"]
            NF2[c, k] += q * b["fi"] ** 2
        base = self.sec[:, 7:11] * 1000
        self.user = dict(A=A, n=N, fi=np.where(N > 0, NF2 / np.maximum(NF, 1e-12), base))      # φeq (7.12)
        self.need = self.des["req"]
        if (N > 0).any():
            # the need for the diameters of the user: other levels of the bars, other cracks
            sec = self.sections(self.user["fi"])
            at = np.nonzero((np.abs(sec - self.sec) > 1e-12).any(axis=1))[0]
            self.need = self.des["req"].copy()
            if len(at):
                self.need[at] = self._design(sec, at)["req"]
        has = N > 0
        less = has & (A < self.need * (1 - 2e-3) - 1e-9)
        self.short = np.where(less, self.need - A, 0.0)
        self.eff = np.where(has, np.maximum(A, self.need), self.need)
        fi = self.user["fi"]
        with np.errstate(divide="ignore"):
            s = np.where(self.eff > 0, bar_area(fi) / np.maximum(self.eff, 1e-12), 1e9)
        self.space = np.where(has & ~less, 1 / np.maximum(N, 1e-9), s)
        self.sls = None
        self.defl = {}

    def suggest(self, on, side, dir_, fi, poly=None, step=10.0):
        """The largest spacing [mm] (a multiple of the step) of bars fi added in the place that covers the need there; None – enough
        already; 0 – too dense."""
        k = LAYERS.index(dir_ + side)
        c = self.covered(dict(on=on, p=poly))
        if not c.any():
            raise K.FemError("w tym obszarze nie ma wymiarowanej płyty")
        at = np.nonzero(c)[0]
        f = self.user["fi"].copy()
        have, n = self.user["A"][at, k], self.user["n"][at, k]
        f[at, k] = np.where(n > 0, np.maximum(f[at, k], fi), fi)
        need = self._design(self.sections(f), at)["req"][:, k]
        d = float((need - have).max())
        if d <= 1e-9:
            return None
        s = math.floor(float(bar_area(fi)) / d * 1000 / step + 1e-6) * step
        p = [self.pd[i]["p"] for i in on if i in self.pd]
        return s if s >= clear_spacing(fi, max(x["dg"] for x in p)) else 0.0

    def region(self, b):
        """What a load of bars b leaves: (the share of the area of the place still short, the largest shortage [m²/m])."""
        k = LAYERS.index(b["dir"] + b["side"])
        c = self.covered(b)
        a = self.areas()
        d = self.short[:, k] * c
        return float(a[d > 0].sum() / max(a[c].sum(), 1e-12)), float(d.max(initial=0.0))

    def gap(self):
        """The clear distance [mm] between the bars of the bottom and of the top with the final diameters, and the least one by 8.2(2);
        inf – where a face has no bars."""
        fi = self.user["fi"]
        cov = np.array([[self.pd[i]["p"][k] for k in ("cb", "ct", "dg")] for i in self.ids])[self.pl]
        g = self.sec[:, 0] * 1000 - cov[:, 0] - cov[:, 1] - fi.sum(axis=1)
        both = (self.eff[:, :2] > 0).any(axis=1) & (self.eff[:, 2:] > 0).any(axis=1)
        return np.where(both, g, np.inf), np.maximum(np.maximum(fi.max(axis=1), cov[:, 2] + 5), 20.0)

    def areas(self):
        if not hasattr(self, "_area"):
            X = self.fe.X
            out = []
            for k in self.el:
                P = X[list(self.fe.shells[k]["n"])]
                a = np.linalg.norm(np.cross(P[1] - P[0], P[2] - P[0])) / 2
                out.append(a + (np.linalg.norm(np.cross(P[2] - P[0], P[3] - P[0])) / 2 if len(P) == 4 else 0.0))
            self._area = np.array(out)
        return self._area

    def at(self, p, on=None):
        """The element (index of el) at the point p of the space, None – none."""
        d = np.linalg.norm(self.C - np.asarray(p, float), axis=1)
        if on is not None:
            d = np.where(self.pl == self.ids.index(on), d, np.inf)
        for k in np.argsort(d)[:24]:
            if not np.isfinite(d[k]):
                break
            P = self.fe.X[list(self.fe.shells[self.el[k]]["n"])] - self.C[k]
            q = np.asarray(p, float) - self.C[k]
            if abs(q @ self.R[k, 2]) < 0.05 + self.sec[k, 0] and inside((self.R[k, :2] @ q)[None], P @ self.R[k, :2].T)[0]:
                return int(k)
        k = int(np.argmin(d))                            # (on an edge)
        r = 0.75 * math.sqrt(self.areas()[k])
        return k if d[k] < r + 1e-9 else None

    def bars_at(self, k):
        """The bars of the user at the element k: {layer: [(φ, s, nr)]}."""
        out = {x: [] for x in LAYERS}
        for b in self.m["rc"]["bars"]:
            if self.covered(b)[k]:
                out[b["dir"] + b["side"]].append((b["fi"], b["s"], b["nr"]))
        return out

    # --- cracks and stresses with the final bars
    def check(self):
        """Cracks and stresses of the quasi-permanent and characteristic combinations with the bars taken."""
        sec = self.sec2 = self.sections(self.user["fi"])
        with K._rust():
            r = K._kayenn_mesh().rc_check(K._b(sec), K._b(self.S), K._b(self.Ch), K._b(self.Q), K._b(self.eff), K._b(self.space))
        r = np.frombuffer(r, float).reshape(-1, 12)
        self.sls = dict(w=r[:, :2] * 1000, dir=r[:, 2:6].reshape(-1, 2, 2), ss=r[:, 6] / 1000, sc=r[:, 7] / 1000, scq=r[:, 8] / 1000,
                        cr=r[:, 9], crq=r[:, 10], fail=r[:, 11] > 0)
        return self.sls

    def crack_lines(self, face, scale=0.7):
        """The lines of the cracks on a face (0 bottom, 1 top): (the elements, their segments n×2×3) – across the tension."""
        k = np.nonzero(self.sls["w"][:, face] > 1e-6)[0]
        d = self.sls["dir"][k, face]
        v = -d[:, 1:] * self.bx[k] + d[:, :1] * self.by[k]
        L = 0.5 * scale * np.sqrt(self.areas()[k])[:, None]
        z = (0.52 if face else -0.52) * self.sec[k, :1] * self.R[k, 2]
        return k, np.stack([self.C[k] + z - L * v, self.C[k] + z + L * v], axis=1)

    # --- the deflection
    def _long_model(self):
        """The stiffness model with the long-term modulus of every concrete element: Ec,eff = Ecm / (1 + φ) (7.20)."""
        fe = copy.copy(self.fe)
        phi = max(d["creep"] for d in self.pd.values())
        conc = {}

        def is_conc(layer, p):
            if layer not in conc:
                e = self.m["els"].get(str(layer)) or {}
                conc[layer] = grade(e.get("mat", K.MATERIAL_DEFAULT)) is not None
            return conc[layer]

        def soft(p):
            q = dict(p, E=p["E"] / (1 + phi))
            if "G" in q:
                q["G"] = p["G"] / (1 + phi)
            return q
        fe._fact_m = None
        fe.beams = [dict(b, p=soft(b["p"])) if is_conc(lay, b) else b for b, lay in zip(self.fe.beams, self.fe.layer_of_beam)]
        fe.shells = [dict(s, p=soft(s["p"])) if is_conc(lay, s) else s for s, lay in zip(self.fe.shells, self.fe.layer_of_shell)]
        fe.tet_p = [soft(p) if is_conc(lay, p) else p for p, lay in zip(self.fe.tet_p, self.fe.layer_of_tet)]
        for k, e in enumerate(self.el):
            d = self.pd[self.ids[self.pl[k]]]
            fe.shells[e] = dict(fe.shells[e], p=dict(fe.shells[e]["p"], E=d["Ecm"] * 1000 / (1 + d["creep"]), nu=0.2))
        return fe._model()

    def deflect(self, progress=None):
        """The deflection under every quasi-permanent combination with cracking (7.4.3), creep and shrinkage; the spans."""
        if not self.linear:
            raise K.FemError("ugięcie z zarysowaniem jest dostępne dla modeli liniowych – ten model ma cięgna, pręty tylko ściskane, nośności "
                             "prętów, duże przemieszczenia albo pękanie materiału w analizie")
        if self.sls is None:
            self.check()
        K.say(progress, "matrix", "przygotowanie modelu")
        m = self._long_model()
        was = (self.sls["cr"] > 1.0).astype(np.uint8)
        ecs = np.array([self.pd[self.ids[k]]["ecs"] for k in self.pl])
        self.defl = {}
        loads = {}
        for c in self.sets["quasi"]:
            f = tuple(float((c.get("f") or {}).get(r.name) or 0.0) for r in self.res)
            loads.setdefault(f, c["name"])
        for n, (f, name) in enumerate(loads.items()):
            F = sum(x * r.F for x, r in zip(f, self.res))

            def cb(it, r, _):
                if progress:
                    K.say(progress, "solve", f"{name} – iteracja {int(it)}", (n + min(it / 25, 0.95)) / len(loads))
            with K._rust():
                d = m.rc_deflect(K._b(F), K._b(self.el, np.uint32), K._b(self.sec2), K._b(self.eff), was.tobytes(), 0.5, K._b(ecs), cb)
            nn = len(self.fe.X)
            q = dict(name=name, U=np.frombuffer(d["U"], float).reshape(nn, 6), U1=np.frombuffer(d["U1"], float).reshape(nn, 6),
                     shell=np.frombuffer(d["shell"], float).reshape(-1, 8), zeta=np.frombuffer(d["zeta"], float),
                     ratio=np.frombuffer(d["ratio"], float), its=d["its"], settled=d["settled"], rest=d["rest"], fail=d["fail"])
            self.spans(q)
            self.defl[name] = q
        K.say(progress, "solve", "", 1.0)
        return self.defl

    def groups(self):
        """The slabs: chosen plates in one plane with common nodes – [(plates, elements (indices of el))]."""
        nodes = [set() for _ in self.ids]
        for k, e in zip(self.pl, self.el):
            nodes[k].update(self.fe.shells[e]["n"])
        first = [int(np.nonzero(self.pl == k)[0][0]) for k in range(len(self.ids))]
        up = list(range(len(self.ids)))

        def root(a):
            while up[a] != a:
                a = up[a]
            return a
        for a in range(len(up)):
            for b in range(a):
                na, nb = self.R[first[a], 2], self.R[first[b], 2]
                if abs(na @ nb) > 0.9999 and abs(na @ (self.C[first[a]] - self.C[first[b]])) < 1e-3 and nodes[a] & nodes[b]:
                    up[root(a)] = root(b)
        out = {}
        for k in range(len(up)):
            out.setdefault(root(k), []).append(k)
        return [([self.ids[k] for k in v], np.nonzero(np.isin(self.pl, v))[0]) for v in out.values()]

    def supports(self, nd, n):
        """What holds the nodes nd of a slab with the normal n: (columns, walls and supports; those and the beams in its plane)."""
        fe = self.fe
        at = {int(k): j for j, k in enumerate(nd)}
        rigid, beam = np.zeros(len(nd), bool), np.zeros(len(nd), bool)
        ax = int(np.argmax(np.abs(n)))
        for k, j in at.items():
            f = fe.fix.get(k)
            s = fe.spring.get(k)
            rigid[j] = bool(f is not None and f[ax]) or bool(s is not None and s[ax] > 0)
        for b in fe.beams:
            d = np.abs(b["R"][0] @ n)
            for k in b.get("mn", b["n"]):
                if k in at:
                    (rigid if d > 0.5 else beam)[at[k]] = True
        cand = getattr(self, "_cross", None)
        if cand is None:
            cand = self._cross = [(s["n"], K.shell_axes(fe.X[list(s["n"])])[0][2]) for s in fe.shells]
        for ns, m in cand:
            if abs(m @ n) < 0.8:
                for k in ns:
                    if k in at:
                        rigid[at[k]] = True
        if len(fe.tets):
            rigid |= np.isin(nd, np.unique(fe.tets))
        return rigid, beam & ~rigid

    def spans(self, q):
        """The deflections of the slabs relative to their supports at the nodes: f [m] – the map, from the columns and walls (without them
        – from the beams), continuous; the check of every place (from the columns and walls or from the beams – the worse): c [m] over the
        span L [m], cant – an overhang, r – c / cmax; the worst place of every slab; the spans of the user."""
        nn = len(self.fe.X)
        f, c, L, ra, cant = np.full(nn, np.nan), np.zeros(nn), np.zeros(nn), np.zeros(nn), np.zeros(nn, bool)
        q["slabs"] = []
        lib = K._kayenn_mesh()
        if not hasattr(self, "_slabs"):
            self._slabs = []
            for ids, el in self.groups():
                nd = np.unique([k for e in self.el[el] for k in self.fe.shells[e]["n"]])
                n = self.R[el[0], 2]
                at = {int(k): j for j, k in enumerate(nd)}
                tri = []
                for e in self.el[el]:
                    v = [at[int(k)] for k in self.fe.shells[e]["n"]]
                    tri += [v] if len(v) == 3 else [[v[0], v[1], v[2]], [v[0], v[2], v[3]]]
                self._slabs.append((ids, nd, n, np.column_stack([self.fe.X[nd] @ self.R[el[0], 0], self.fe.X[nd] @ self.R[el[0], 1]]),
                                    self.supports(nd, n), np.array(tri)))
        for ids, nd, n, P, (rigid, beam), tri in self._slabs:
            lim = max(self.pd[i]["p"]["limit"] for i in ids)
            w = q["U"][nd, :3] @ n
            best = None
            for sup in [rigid] + ([rigid | beam] if beam.any() else []):
                if not sup.any():
                    continue
                r = np.frombuffer(lib.rc_spans(K._b(P), K._b(w), K._b(np.nonzero(sup)[0], np.uint32)), float).reshape(-1, 4)
                r = r.copy()
                if np.isnan(f[nd]).all():                # the map: the level of the supports without jumps between the spans
                    lev = lib.rc_level(K._b(P), K._b(tri, np.uint32), K._b(w - r[:, 1]), sup.astype(np.uint8).tobytes(), 0.1 * float(r[:, 0].max()))
                    f[nd] = w - np.frombuffer(lev, float)
                if abs(n[2]) > 0.7:                      # (an overhang lifted by the turn of its support does not sag)
                    r[(r[:, 3] < 0) & (r[:, 1] * n[2] > 0), 1] = 0.0
                with np.errstate(divide="ignore", invalid="ignore"):
                    x = np.where(r[:, 0] > 1e-6, np.abs(r[:, 1]) * lim / r[:, 0], 0.0)
                new = (x > ra[nd]) | (L[nd] == 0)
                c[nd[new]], L[nd[new]], cant[nd[new]] = r[new, 1], r[new, 0], r[new, 3] < 0
                ra[nd] = np.maximum(ra[nd], x)
                j = int(np.argmax(x))
                if best is None or x[j] > best["ratio"]:
                    a, b = int(r[j, 2]), int(r[j, 3])
                    best = dict(ids=ids, at=int(nd[j]), f=float(r[j, 1]), L=float(r[j, 0]), lim=lim, ratio=float(x[j]),
                                A=int(nd[a]) if a >= 0 else None, B=int(nd[b]) if b >= 0 else None)
            if best is None:                             # (no support across the slab)
                best = dict(ids=ids, at=None, f=float(np.abs(w).max()), L=0.0, lim=lim, ratio=0.0, A=None, B=None)
            q["slabs"].append(best)
        q["f"], q["c"], q["L"], q["r"], q["cant"] = f, c, L, ra, cant
        q["own"] = [dict(nr=s["nr"], **self.own_span(q, s["p"])) for s in self.m["rc"]["spans"]]

    def fe_nodes(self):
        """The nodes of the designed plates."""
        if not hasattr(self, "_nodes"):
            self._nodes = np.unique([int(k) for e in self.el for k in self.fe.shells[e]["n"]])
        return self._nodes

    def own_span(self, q, p, n=61):
        """The deflection along the span A–B of the user from its chord: L, f [m], the place, the ratio."""
        A, B = np.asarray(p[0], float), np.asarray(p[1], float)
        Q = A + np.linspace(0, 1, n)[:, None] * (B - A)
        sh = [self.fe.shells[e]["n"] for e in self.el]
        N = np.array([(*s, 0xFFFFFFFF) if len(s) == 3 else s for s in sh], np.int64)
        nd, w = K._kayenn_mesh().point_load(K._b(self.fe.X), K._b(N, np.uint32), K._b(Q), 0.05)
        nd, w = np.frombuffer(nd, np.uint32).reshape(-1, 4), np.frombuffer(w, float).reshape(-1, 4)
        ok = nd[:, 0] != 0xFFFFFFFF
        L = float(np.linalg.norm(B - A))
        if not (ok[0] and ok[-1]):
            return dict(L=L, f=None, ratio=0.0, at=None, lim=0.0)
        k = self.at(Q[n // 2]) if self.at(Q[n // 2]) is not None else self.at(Q[0])
        nrm = self.R[k if k is not None else 0, 2]
        lim = self.pd[self.ids[self.pl[k if k is not None else 0]]]["p"]["limit"]
        U = q["U"][:, :3] @ nrm
        v = np.where(ok, (np.where(w != 0, U[np.where(nd == 0xFFFFFFFF, 0, nd)], 0.0) * w).sum(axis=1), np.nan)
        f = v - np.linspace(v[0], v[-1], n)
        j = int(np.nanargmax(np.abs(f)))
        return dict(L=L, f=float(f[j]), ratio=abs(float(f[j])) * lim / L if L else 0.0, at=Q[j].tolist(), lim=lim)

    def worst(self):
        """The name of the combination with the largest use of the deflection."""
        if not self.defl:
            return None
        r = lambda q: max([s["ratio"] for s in q["slabs"]] + [s["ratio"] for s in q["own"]] + [0.0])
        return max(self.defl.values(), key=r)["name"]

    # --- maps: a value of every element
    def layer_map(self, what, layer, stage="req"):
        """what: "s" [mm], "as" [mm²/m], "n" [bars/m] of a layer; stage "req" – calculated, "bars" – taken for the check, "user" – only the
        bars of the user, "short" – missing."""
        k = LAYERS.index(layer)
        A = dict(req=self.des["req"], bars=self.eff, user=self.user["A"], short=self.short)[stage][:, k]
        if what == "as":
            return A * 1e6
        fi = self.sec[:, 7 + k] * 1000 if stage == "req" else self.user["fi"][:, k]
        n = A / bar_area(fi)
        if stage == "bars":
            n = np.where(A > 0, 1 / np.maximum(self.space[:, k], 1e-9), 0.0)
        elif stage == "user":
            n = self.user["n"][:, k]
        if what == "n":
            return n
        return np.where(n > 1e-9, 1000 / np.maximum(n, 1e-9), np.nan)

    def dense(self):
        """The elements where the required bars of a layer do not fit (8.2(2))."""
        out = np.zeros(len(self.el), bool)
        for k in range(4):
            f = self.sec[:, 7 + k] * 1000
            dg = np.array([self.pd[self.ids[j]]["p"]["dg"] for j in self.pl])
            s = np.where(self.des["req"][:, k] > 0, bar_area(f) / np.maximum(self.des["req"][:, k], 1e-12) * 1000, 1e9)
            out |= s < f + np.maximum(np.maximum(f, dg + 5), 20.0)
        return out
