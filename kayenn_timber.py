"""KAYENN – the design of timber bars of a calculation by PN-EN 1995-1-1:2010 (EN 1995-1-1:2004 + AC + A1): the strength of rectangular and round
sections of solid timber and glulam (6.1–6.2), buckling and lateral-torsional buckling (6.3), the instantaneous and the final deflection (7.2);
fire by the reduced cross-section (PN-EN 1995-1-2, 4.2.2). No Qt.

The model keeps spec["timber"] = dict(els={bar element: parameters}). Units: m, kN, kPa."""
import math
import re

import numpy as np

import kayenn_combos
import kayenn_fem as K
from kayenn_bars import NX, Data, Study as Bars

# fm, ft0, fc0, fv [MPa], E0,05 [GPa], ρk [kg/m³]
SOLID = {                                                # PN-EN 338:2016, Tables 1 and 3
    "C14": (14, 7.2, 16, 3.0, 4.7, 290), "C16": (16, 8.5, 17, 3.2, 5.4, 310), "C18": (18, 10, 18, 3.4, 6.0, 320), "C20": (20, 11.5, 19, 3.6, 6.4, 330),
    "C22": (22, 13, 20, 3.8, 6.7, 340), "C24": (24, 14.5, 21, 4.0, 7.4, 350), "C27": (27, 16.5, 22, 4.0, 7.7, 360), "C30": (30, 19, 24, 4.0, 8.0, 380),
    "C35": (35, 22.5, 25, 4.0, 8.7, 390), "C40": (40, 26, 27, 4.0, 9.4, 400), "C45": (45, 30, 29, 4.0, 10.1, 410), "C50": (50, 33.5, 30, 4.0, 10.7, 430),
    "D30": (30, 18, 24, 3.9, 9.2, 530), "D35": (35, 21, 25, 4.1, 10.1, 540), "D40": (40, 24, 27, 4.2, 10.9, 550), "D50": (50, 30, 30, 4.5, 11.8, 620),
    "D60": (60, 36, 33, 4.8, 14.3, 700), "D70": (70, 42, 36, 5.0, 16.8, 800)}
GLULAM = {                                               # PN-EN 14080:2013, Tables 4 and 5
    "GL24h": (24, 19.2, 24, 3.5, 9.6, 385), "GL28h": (28, 22.3, 28, 3.5, 10.5, 425), "GL32h": (32, 25.6, 32, 3.5, 11.8, 440),
    "GL24c": (24, 17, 21.5, 3.5, 9.1, 365), "GL28c": (28, 19.5, 24, 3.5, 10.4, 390), "GL32c": (32, 19.5, 24.5, 3.5, 11.2, 400)}
DURATIONS = ("stałe", "długotrwałe", "średniotrwałe", "krótkotrwałe", "chwilowe")             # Table 2.1
KMOD = {1: (0.6, 0.7, 0.8, 0.9, 1.1), 2: (0.6, 0.7, 0.8, 0.9, 1.1), 3: (0.5, 0.55, 0.65, 0.7, 0.9)}          # Table 3.1
KDEF = {1: 0.6, 2: 0.8, 3: 2.0}                          # Table 3.2
FIRE = (0, 15, 30, 45, 60, 90, 120)
DEFAULTS = dict(cls=1, gm=None, kcr=0.67, snow="medium", wind="short", kh=True, fire=0, fsides=None, eta=0.6, limit=300.0, limfin=250.0)
LIMITS = dict(gm=(1.0, 2.0, "współczynnik γM – od 1,0 do 2,0"), kcr=(0.3, 1.0, "współczynnik kcr – od 0,3 do 1,0"),
              eta=(0.1, 1.0, "poziom obciążenia w pożarze ηfi – od 0,1 do 1,0"), limfin=(50, 1000, "ugięcie graniczne – od L/50 do L/1000"))
CHOICES = dict(cls=(1, 2, 3), snow=("medium", "short"), wind=("short", "instant"), fire=FIRE, fsides=(None, 3, 4))


def grade(e):
    """The strength class of a timber element; None – another material."""
    if e.get("rodzina") not in (None, "Drewno"):
        return None
    s = re.sub(r"\s", "", str(e.get("mat", "")))
    return s if s in SOLID or s in GLULAM else None


def fits(e):
    """Can this element be designed: a timber bar with a rectangular or round section."""
    return e.get("role") == "pręty" and grade(e) is not None and (e.get("sec") or {}).get("typ", "prostokąt") in ("prostokąt", "koło")


DATA = Data("timber", DEFAULTS, LIMITS, CHOICES, fits)
data, bars, params, check_param, clean = DATA.data, DATA.bars, DATA.params, DATA.check_param, DATA.clean


def charring(d):
    """βn [mm/min] of Table 3.1 of PN-EN 1995-1-2."""
    if d["hard"]:
        r = d["rho"]
        return 0.7 if r <= 290 else 0.55 if r >= 450 else 0.7 - 0.15 * (r - 290) / 160
    return 0.7 if d["glulam"] else 0.8


def numbers(typ, b, h):
    """The properties of a solid section [m]; typ „prostokąt” or „koło” (d = b = h)."""
    if typ == "koło":
        A, I = math.pi * h * h / 4, math.pi * h ** 4 / 64
        return dict(A=A, Iy=I, Iz=I, J=2 * I, Wy=2 * I / h, Wz=2 * I / h, Wt=4 * I / h, As=0.9 * A, kv=4 / 3, kshape=1.2, km=1.0)
    u, v = max(b, h), min(b, h)
    A = b * h
    return dict(A=A, Iy=b * h ** 3 / 12, Iz=h * b ** 3 / 12, J=u * v ** 3 * (1 / 3 - 0.21 * v / u * (1 - v ** 4 / (12 * u ** 4))), Wy=b * h * h / 6, Wz=h * b * b / 6,
                Wt=u * v * v / (3 + 1.8 * v / u), As=5 / 6 * A, kv=1.5, kshape=min(1 + 0.15 * u / v, 2.0), km=0.7)


class Study(Bars):
    """use: sec – bending with the axial force (6.1.2–6.1.6, 6.2.3, 6.2.4), shear – shear and torsion (6.1.7, 6.1.8), stab – 6.3.2, 6.3.3, fire – all of
    them for the reduced section."""
    DATA = DATA
    CHECKS = ("sec", "shear", "stab", "fire")

    def element(self, i, e, p):
        g = grade(e)
        if g is None:
            raise K.FemError(f"pręt {i}: materiał „{e.get('mat')}” nie jest drewnem klasy C…, D… ani GL… – wybierz drewno z bazy materiałów")
        s = e.get("sec") or {}
        typ = s.get("typ", "prostokąt")
        if typ not in ("prostokąt", "koło"):
            raise K.FemError(f"pręt {i}: wymiarowanie drewna obejmuje przekroje prostokątne i kołowe")
        fm, ft, fc, fv, E05, rho = (SOLID.get(g) or GLULAM.get(g))
        h = float(s.get("d", 0.3) or 0.3) if typ == "koło" else float(s.get("h", 0.5) or 0.5)
        b = h if typ == "koło" else float(s.get("b", 0.3) or 0.3)
        E = K.layer_material(e)["E"]
        glu = g in GLULAM
        G = 650e3 if glu else E / 16
        d = dict(p=p, typ=typ, b=b, h=h, E=E, G=G, Ecr=E05 * 1e6, Gcr=540e3 if glu else E05 * 1e6 / 16, Iw=0.0, zj=0.0, z0=0.0, zt=h / 2, zb=h / 2, grade=g, glulam=glu,
                 hard=g.startswith("D"), rho=rho, fm=fm * 1e3, ft=ft * 1e3, fc=fc * 1e3, fv=fv * 1e3, gm=p["gm"] or (1.25 if glu else 1.3), bc=0.1 if glu else 0.2,
                 kmod=KMOD[p["cls"]], kdef=KDEF[p["cls"]], kfi=1.0, burn=False, **numbers(typ, b, h))
        d["khy"], d["khz"], d["kht"] = self._kh(d, h), self._kh(d, b), self._kh(d, max(b, h))
        d["hot"] = self._burnt(d) if p["fire"] else None
        return d

    @staticmethod
    def _kh(d, h):
        """(3.1), (3.2): the influence of the size of a rectangular section."""
        if not d["p"]["kh"] or d["typ"] != "prostokąt":
            return 1.0
        h = h * 1000
        if d["glulam"]:
            return min((600 / h) ** 0.1, 1.1) if h < 600 else 1.0
        return min((150 / h) ** 0.2, 1.3) if h < 150 and d["rho"] <= 700 else 1.0

    @staticmethod
    def _burnt(d):
        """The numbers of the section after the fire; its strengths – 20 % fractiles, γ = 1, kmod = 1. "gone" – nothing is left."""
        p = d["p"]
        t = p["fire"]
        dn = charring(d) * t
        de = (dn + min(t / 20, 1.0) * 7) / 1000
        sides = p["fsides"]                              # None – beams from three sides, columns from four
        kf = 1.15 if d["glulam"] else 1.25
        out = {}
        for n in (3, 4) if sides is None else (sides,):
            b, h = (d["b"] - 2 * de, d["h"] - (1 if n == 3 else 2) * de) if d["typ"] == "prostokąt" else (d["h"] - 2 * de,) * 2
            if min(b, h) < 0.005:
                out[n] = dict(gone=True, de=de, b=max(b, 0), h=max(h, 0))
                continue
            f = {k: d[k] * kf for k in ("fm", "ft", "fc", "fv", "Ecr", "Gcr")}
            out[n] = {**d, **numbers(d["typ"], b, h), **f, "b": b, "h": h, "gm": 1.0, "burn": True, "gone": False, "de": de, "zt": h / 2, "zb": h / 2,
                      "khy": 1.0, "khz": 1.0, "kht": 1.0}
        return out

    # --- the combinations with the duration of the loads
    def _forces(self, low, res):
        super()._forces(low, res)
        cases = self.cases
        kind = {c["name"]: kayenn_combos.kind(c) for c in self._cases(cases)}
        self.kinds = [kind.get(r.name) for r in self.res]
        psi = {c["name"]: kayenn_combos.psi(c) for c in self._cases(cases)}
        self.psi2 = np.array([(psi.get(r.name) or (0, 0, 1.0))[2] if kind.get(r.name) not in ("X", "XS", "N") else 0.0 for r in self.res])
        self.guess = [r.name for r, k in zip(self.res, self.kinds) if k is None]
        p = self.bd[self.ids[0]]["p"]                    # (the loads act on the whole model)
        rank = {"G": 0, "E": 1, "S": 3 if p["snow"] == "short" else 2, "SH": 2, "W": 4 if p["wind"] == "instant" else 3, "T": 3, "X": 4, "XS": 4}
        dur = np.array([rank.get(k, 2 if k else 0) for k in self.kinds])
        self.dur_case = dur
        if not self.linear:                              # (a combination is a solution of its own – its shortest load)
            of = {c["name"]: c.get("f") or {} for c in low["combos"]}
            self.dur = np.array([max([rank.get(kind.get(n), 2 if kind.get(n) else 0) for n, v in of[m].items() if v] + [0]) for m in self.uname])
            return
        rows, names, acc, ks = [], [], [], []
        seen = set()
        for u, name, a in zip(self.U, self.uname, self.acc):
            for k in range(5):
                f = np.where(dur <= k, u, 0.0)
                if k and not (np.abs(u[dur == k]) > 0).any():
                    continue
                key = (a, k, f.tobytes())
                if key in seen or not f.any():
                    continue
                seen.add(key)
                rows.append(f)
                names.append(name if (f == u).all() else f"{name} – bez obciążeń krótszych niż {DURATIONS[k]}")
                acc.append(a)
                ks.append(k)
        self.U, self.uname, self.acc, self.dur = np.array(rows), names, np.array(acc), np.array(ks)

    @staticmethod
    def _cases(cases):
        """The load cases with the kinds – a part of a divided case has the kind of the whole."""
        of = {c["name"]: c for c in cases}
        return [{**of.get(c["of"], {}), "name": c["name"]} if c.get("of") else c for c in cases]

    def _k(self, d, rows):
        """(kmod, γM) of the combinations."""
        if d["burn"]:
            return np.ones(len(rows)), 1.0
        return np.array(d["kmod"])[self.dur[rows]], np.where(self.acc[rows] > 0, 1.0, d["gm"])

    # --- the strength of the section
    def resist(self, d, F, k):
        """k – kmod / γM, broadcast with the forces."""
        N, Vy, Vz, T, My, Mz = (F[..., i] for i in range(6))
        fmy, fmz = d["fm"] * d["khy"] * k, d["fm"] * d["khz"] * k
        ft, fc, fv = d["ft"] * d["kht"] * k, d["fc"] * k, d["fv"] * k
        sy, sz = np.abs(My) / d["Wy"] / fmy, np.abs(Mz) / d["Wz"] / fmz
        st, sc = np.maximum(N, 0) / d["A"] / ft, np.maximum(-N, 0) / d["A"] / fc
        ax = st + sc * sc
        km = d["km"]
        m = np.maximum(sy + km * sz, km * sy + sz) if d["typ"] == "prostokąt" else np.hypot(sy, sz)
        sec = np.maximum(ax + m, sc)
        kcr = d["p"]["kcr"]
        ty, tz = (d["kv"] * np.abs(V) / (d["A"] * kcr) / fv for V in (Vy, Vz))
        tt = np.abs(T) / d["Wt"] / (d["kshape"] * fv)
        shear = np.hypot(ty, tz)
        shear = np.maximum(shear, tt + shear * shear)
        return dict(sec=sec, shear=shear, sy=sy, sz=sz, st=st, sc=sc, ty=ty, tz=tz, tt=tt, fmy=fmy, fmz=fmz, ft=ft, fc=fc, fv=fv)

    # --- stability
    def buckle(self, d, q, tri, rows, eta=1.0):
        p = d["p"]
        km_, gm = self._k(d, rows)
        k = km_ / gm
        gy, gz, gs, gt = q["seg"]["y"][tri[0]], q["seg"]["z"][tri[1]], q["seg"]["s"][tri[2]], q["seg"]["t"][tri[3]]
        Ny, _, _, my, mzy = self.along(gy, rows)
        Nz, _, _, myz, mz = self.along(gz, rows)
        _, _, _, mlt, _ = self.along(gs, rows)
        N, My, Mz = eta * np.maximum(Ny, Nz), eta * np.maximum(np.maximum(my, myz), mlt), eta * np.maximum(mz, mzy)
        fmy, fmz, fc = d["fm"] * d["khy"] * k, d["fm"] * d["khz"] * k, d["fc"] * k
        Ly, Lz = self.held(gy, rows)[0], self.held(gz, rows)[0] if p["hold"] != "both" else np.full(len(rows), 1e-3)
        out = []
        for L, I in ((Ly, d["Iy"]), (Lz, d["Iz"])):
            lam = L / math.sqrt(I / d["A"])
            rel = lam / math.pi * math.sqrt(d["fc"] / d["Ecr"])
            kk = 0.5 * (1 + d["bc"] * (rel - 0.3) + rel * rel)
            out.append((lam, rel, np.where(rel <= 0.3, 1.0, 1 / (kk + np.sqrt(np.maximum(kk * kk - rel * rel, 0.0))))))
        (lay, rely, kcy), (laz, relz, kcz) = out
        sc, sy, sz = N / d["A"] / fc, My / d["Wy"] / fmy, Mz / d["Wz"] / fmz
        km = d["km"]
        u = np.where((rely <= 0.3) & (relz <= 0.3), sc * sc + np.maximum(sy + km * sz, km * sy + sz),        # 6.3.2(2)
                     np.maximum(sc / kcy + sy + km * sz, sc / kcz + km * sy + sz))
        # lateral-torsional buckling
        round_ = d["typ"] == "koło"
        safe = not p["ltb"] or p["hold"] == "both" or round_ or d["Iz"] >= d["Iy"]
        zg = {"top": d["zt"], "mid": 0.0, "bottom": -d["zb"]}[p["zg"]]
        sides = [] if safe else [(gt, 1)] if p["hold"] == "top" else [(gs, 0), (gt, 1)] if q["plates"] else [(gs, 0)]
        kcrit, relm, crit = np.ones(len(rows)), np.zeros(len(rows)), np.full(len(rows), np.inf)
        for g, low in sides:
            D = self.along(g, rows)[1]
            c = self.moment_crit(d, g, D, low, zg) / d["Wy"]
            r = np.sqrt(np.divide(d["fm"], c, out=np.zeros(len(rows)), where=np.isfinite(c) & (c > 0)))
            x = np.where(r <= 0.75, 1.0, np.where(r <= 1.4, 1.56 - 0.75 * r, 1 / np.maximum(r * r, 1e-9)))
            new = (x < kcrit) | (relm == 0)
            kcrit, relm, crit = np.where(new, x, kcrit), np.where(new, r, relm), np.where(new, c, crit)
        lt = sy / kcrit                                  # (6.33)
        l2 = lt * lt + sc / kcz                          # (6.35)
        ltb = np.where(N > 1e-9, np.maximum(lt, l2), lt) if not safe else np.zeros(len(rows))
        return dict(use=np.maximum(u, ltb), u=u, ltb=ltb, N=N, My=My, Mz=Mz, Ly=Ly, Lz=Lz, lay=lay, laz=laz, rely=rely, relz=relz, kcy=kcy, kcz=kcz, kcrit=kcrit, relm=relm, crit=crit,
                    sc=sc, sy=sy, sz=sz, fmy=fmy, fmz=fmz, fc=fc, safe=safe, Lt=gs["L"], cant=gy["cant"] or gz["cant"], full=gy["full"] and gz["full"])

    def triples(self, q):
        return np.unique(np.column_stack([q["on"][k] for k in "yzst"]), axis=0, return_inverse=True)

    def hot(self, d, q):
        """The numbers of the member after the fire; None – no fire."""
        return d["hot"] and d["hot"].get(d["p"]["fsides"] or (4 if q["kind"] == "słup" else 3))

    def evaluate(self, j, d, rows, stop=None):
        q = self.mem[j]
        n = q["at"].stop - q["at"].start
        out = {c: [np.zeros(n), np.zeros(n, int)] for c in self.CHECKS}

        def put(c, u, r):
            k = u > out[c][0]
            out[c][0], out[c][1] = np.where(k, u, out[c][0]), np.where(k, r, out[c][1])
        tri, on = self.triples(q)
        on = np.ravel(on)
        hot = self.hot(d, q)
        for x, eta in ((d, 1.0), (hot, d["p"]["eta"])):
            if x is None:
                continue
            if x.get("gone"):
                put("fire", np.full(n, 99.0), np.zeros(n, int))
                continue
            name = (lambda c: "fire") if x is hot else (lambda c: c)
            for R in self._blocks(rows, n):
                km, gm = self._k(x, R)
                r = self.resist(x, self.forces(R, q["at"]) * eta, (km / gm)[:, None])
                for c in ("sec", "shear"):
                    k = r[c].argmax(axis=0)
                    put(name(c), r[c][k, np.arange(n)], R[k])
            for m, t in enumerate(tri):
                for R in self._blocks(rows, 40 * len(q["seg"]["y"][t[0]]["idx"]) // 6 + 6):
                    u = self.buckle(x, q, t, R, eta)["use"]
                    k = int(u.argmax())
                    put(name("stab"), np.where(on == m, u[k], 0.0), R[k])
        return {c: (u, r) for c, (u, r) in out.items()}

    # --- the deflection
    def sags(self, k):
        """winst – the characteristic combination; wfin (2.2)–(2.5): the permanent loads · (1 + kdef), the variable ones · (1 or ψ0 + ψ2 kdef)."""
        f = self.Ch[k]
        out = [("inst", f)]
        if self.linear:
            for c in sorted({d["kdef"] for d in self.bd.values()}):
                out.append(("fin" if len({d["kdef"] for d in self.bd.values()}) == 1 else f"fin{c}", f + c * np.where(np.abs(f) > 0, np.sign(f), 0) * self.psi2 *
                            np.where(np.array(self.kinds, object) == "G", np.abs(f), 1.0)))
        return out

    def limit_key(self, kind):
        return "limit" if kind == "inst" else "limfin"

    def station(self, k, check=None):
        """Everything about the station k for the report: dict(check, combo, F, sec, stab, d, kmod)."""
        c = check or self.CHECKS[self.gov[k]]
        j = int(self.el[k])
        q, d = self.mem[j], self.bd[self.mem[j]["id"]]
        eta = 1.0
        if c == "fire" and (h := self.hot(d, q)) is not None:
            d, eta = h, d["p"]["eta"]
        r = np.array([self.row[c][k]])
        F = self.forces(r, slice(k, k + 1)) * eta
        out = dict(check=c, combo=self.uname[int(r[0])], F=F[0, 0], d=d, use={x: float(self.use[x][k]) for x in self.CHECKS}, sec=None, stab=None, kmod=1.0, gm=1.0,
                   duration=DURATIONS[int(self.dur[r[0]])])
        if d.get("gone"):
            return out
        km, gm = self._k(d, r)
        tri, on = self.triples(q)
        s = self.buckle(d, q, tri[np.ravel(on)[k - q["at"].start]], r, eta)
        flat = lambda x: {a: (float(np.ravel(b)[0]) if isinstance(b, np.ndarray) else b) for a, b in x.items()}
        return {**out, "sec": flat(self.resist(d, F, (km / gm)[:, None])), "stab": flat(s), "kmod": float(km[0]), "gm": float(np.ravel(gm)[0])}

    def values(self, what):
        """A value of every station for the picture: use, sec, shear, stab, fire [%], f [mm], fr [%]; NaN – nothing there."""
        if what == "use":
            return self.total * 100
        if what == "fire":
            on = np.array([self.bd[q["id"]]["p"]["fire"] > 0 for q in self.mem])[self.el]
            return np.where(on, self.use["fire"] * 100, np.nan)
        if what in ("ly", "lz"):
            return self.lbuck[:, "yz".index(what[1])]
        if what in self.CHECKS:
            return self.use[what] * 100
        r, f = self.envelope()
        return np.abs(f) * 1000 if what == "f" else r * 100

    def candidates(self, i):
        e = self.m["els"][i]
        s, glu = e.get("sec") or {}, self.bd[i]["glulam"]
        n = lambda v: f"{v * 1000:.0f}"
        if s.get("typ", "prostokąt") == "koło":
            return [(dict(s, d=d / 1000), f"⌀{d}") for d in range(80, 501, 10)]
        b = self.bd[i]["b"]
        step, top = (40, 2400) if glu else (20, 400)
        return [(dict(s, typ="prostokąt", b=b, h=h / 1000), f"{n(b)} × {h}") for h in range(80, top + 1, step)]
