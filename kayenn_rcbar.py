"""KAYENN – the design of reinforced concrete bars (beams, columns) of a calculation by PN-EN 1992-1-1:2008 (EN 1992-1-1:2004 + AC:2008) with
the national annex: the longitudinal bars, the stirrups, second-order effects of columns, cracks, the deflection with cracked concrete, a
proposal of whole bars, the check of the bars of the user. The numbers of the sections – Rust (mesher/src/rcbar.rs). No Qt.

The model keeps spec["rcb"] = dict(els={bar element: parameters}, bars=[…], stirrups=[…]):
  bars      dict(nr, on=[elements], pos "b" (bottom) | "t" (top) | "o" (the whole perimeter – columns, circles), n, nh (columns: n along b, nh
            along h, with the corners), fi [mm], a, b [m along the element, None – to its end]); the bars of a beam lying in one place add up
  stirrups  dict(nr, on, fi, legs, legsy, s [mm], a, b)
Bottom – the side opposite to the local axis z (of a beam – always the lower one)."""
import copy
import math

import numpy as np

import kayenn_fem as K
from kayenn_rc import CEMENTS, DIAMETERS, ES, bar_area, clear_spacing, combinations, concrete, creep, grade, shrinkage

KINDS = ("belka", "słup")
DEFAULTS = dict(kind=None, fyk=500.0, c=30.0, fb=20.0, ft=16.0, fs=8.0, legs=2.0, legsy=2.0, w=0.3, cot=2.0, torsion=True, cmin=True,
                legd=True, tors=True, ends=True,         # recommendations of detailing that can be left out: 9.2.2(8), 9.2.3(3), 9.5.3(4)
                bety=1.0, betz=1.0, swayy=False, swayz=False, rh=50.0, t0=28.0, cem="N", phi=None, ecs=None, dg=16.0, limit=250.0)
STIRRUPS = (6, 8, 10, 12, 14, 16)
# number: (the least, the largest value), the message
LIMITS = dict(fyk=(400, 600, "granica plastyczności stali – od 400 do 600 MPa (PN-EN 1992-1-1, 3.2.2(3)P)"),
              c=(5, 150, "otulina strzemion – od 5 do 150 mm"),
              fb=(6, 40, "średnica prętów podłużnych – od 6 do 40 mm"), ft=(6, 40, "średnica prętów podłużnych – od 6 do 40 mm"),
              fs=(6, 20, "średnica strzemion – od 6 do 20 mm"), legs=(2, 40, "liczba ramion strzemion – od 2 do 40"),
              legsy=(2, 40, "liczba ramion strzemion – od 2 do 40"), w=(0.05, 0.4, "szerokość rysy – od 0,05 do 0,4 mm"),
              cot=(1, 2, "cot θ – od 1 do 2 (załącznik krajowy do 6.2.3(2))"),
              bety=(0.5, 20, "współczynnik długości wyboczeniowej – od 0,5 do 20"), betz=(0.5, 20, "współczynnik długości wyboczeniowej – od 0,5 do 20"),
              rh=(20, 100, "wilgotność względna – od 20 do 100 %"), t0=(1, 10000, "wiek betonu przy obciążeniu – od 1 dnia"),
              phi=(0, 10, "współczynnik pełzania – od 0 do 10"), ecs=(0, 2, "odkształcenie skurczowe – od 0 do 2 ‰"),
              dg=(4, 63, "wymiar kruszywa – od 4 do 63 mm"), limit=(100, 1000, "ugięcie graniczne – od L/100 do L/1000"))
WHY = {0: "–", 1: "nośność (SGN)", 2: "zbrojenie minimalne", 3: "skręcanie", 4: "zbrojenie minimalne ze względu na zarysowanie", 5: "szerokość rys",
       6: "naprężenie w zbrojeniu", 7: "ściskanie (SGN)"}
F_CONC, F_MAX, F_SLS, F_STRUT, F_DENSE = 1, 2, 4, 8, 16
NMEM = 28


def data(m):
    """The design data of the model (made when missing)."""
    d = m.setdefault("rcb", {})
    for k, v in (("els", {}), ("bars", []), ("stirrups", [])):
        d.setdefault(k, v)
    return d


def bars(m):
    """The bar elements chosen for the design, in the order of the model."""
    els = (m.get("rcb") or {}).get("els") or {}
    return sorted((i for i in els if (m["els"].get(i) or {}).get("role") == "pręty"), key=int)


def params(m, i):
    return {**DEFAULTS, **((m.get("rcb") or {}).get("els") or {}).get(i, {})}


def check_param(key, v):
    """A value of a parameter as it is kept; FemError – out of the range."""
    if key == "kind":
        ok = v is None or v in KINDS
    elif key == "cem":
        ok = v in CEMENTS
    elif key in ("torsion", "cmin", "swayy", "swayz", "legd", "tors", "ends"):
        return bool(v)
    else:
        if v is None and key in ("phi", "ecs"):
            return None
        lo, hi, text = LIMITS[key]
        if v is None or not lo <= float(v) <= hi:
            raise K.FemError(text)
        return float(round(v)) if key in ("legs", "legsy") else float(v)
    if not ok:
        raise K.FemError(f"nieznana wartość: {v}")
    return v


def clean(m):
    """The data of elements that are gone dropped."""
    d = m.get("rcb")
    if not d:
        return
    d["els"] = {i: p for i, p in d.get("els", {}).items() if (m["els"].get(i) or {}).get("role") == "pręty"}
    for key in ("bars", "stirrups"):
        for b in d.get(key, []):
            b["on"] = [i for i in b["on"] if i in d["els"]]
        d[key] = [b for b in d.get(key, []) if b["on"]]
    if not d["els"]:
        m.pop("rcb")


def fits(e):
    """Can this element be designed: a concrete bar with a rectangular or circular section."""
    return (e.get("role") == "pręty" and grade(e.get("mat", K.MATERIAL_DEFAULT)) is not None and
            (e.get("sec") or {}).get("typ", "prostokąt") in ("prostokąt", "koło") and e.get("praca", "pręt") in ("pręt", "przegubowy"))


def section(e):
    """(b, h [m], a circle) of an element."""
    s = e.get("sec") or {}
    if s.get("typ", "prostokąt") == "koło":
        d = float(s.get("d", 0.3) or 0.3)
        return d, d, True
    return float(s.get("b", 0.3) or 0.3), float(s.get("h", 0.5) or 0.5), False


def _n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def unfit(m, i):
    """Why the bars with their covers do not fit in the section; None – they do."""
    p, (b, h, circ) = params(m, i), section(m["els"][i])
    f = max(p["fb"], p["ft"])
    across = 2 * (p["c"] + p["fs"]) + f + clear_spacing(f, p["dg"])
    along = 2 * (p["c"] + p["fs"]) + p["fb"] + p["ft"] + max(f, p["dg"] + 5, 20.0)
    if across <= b * 1000 + 1e-6 and along <= h * 1000 + 1e-6:
        return None
    return (f"pręt {i}: dwa pręty z otuliną i strzemionami wymagają {_n(across)} × {_n(along)} mm, a przekrój to {_n(b * 1000)} × {_n(h * 1000)} mm "
            f"– zmniejsz otulinę albo średnicę, albo zwiększ przekrój")


def bar_data(m, i, fit=True):
    """The numbers of an element for the design [m, MPa]; FemError – what is missing."""
    p, e = params(m, i), m["els"][i]
    fck = grade(e.get("mat", K.MATERIAL_DEFAULT))
    if fck is None:
        raise K.FemError(f"pręt {i}: materiał „{e.get('mat')}” nie jest betonem klasy C…/… – wybierz beton z bazy materiałów")
    if (e.get("sec") or {}).get("typ", "prostokąt") not in ("prostokąt", "koło"):
        raise K.FemError(f"pręt {i}: wymiarowanie obejmuje przekroje prostokątne i kołowe")
    if e.get("praca", "pręt") not in ("pręt", "przegubowy"):
        raise K.FemError(f"pręt {i}: wymiarowanie obejmuje pręty zwykłe i przegubowe – nie cięgna ani pręty tylko ściskane")
    b, h, circ = section(e)
    if fit and unfit(m, i):
        raise K.FemError(unfit(m, i))
    ac, u = (math.pi * h * h / 4, math.pi * h) if circ else (b * h, 2 * (b + h))
    h0 = 2 * ac / u
    phi = p["phi"] if p["phi"] is not None else creep(fck, h0, p["rh"], p["t0"], p["cem"])
    ecs = p["ecs"] * 1e-3 if p["ecs"] is not None else shrinkage(fck, h0, p["rh"], p["cem"])
    return dict(p=p, b=b, h=h, circ=circ, ac=ac, u=u, creep=phi, ecs=ecs, **concrete(fck))


def anchorage(fi, d, top=False):
    """The design anchorage length lbd [m] of a bar φ [mm] at its full stress (8.4.2–8.4.4, all α = 1); top – poor bond in a beam deeper than 250 mm."""
    fctd = 0.7 * min(d["fctm"], concrete(60)["fctm"]) / 1.4
    fbd = 2.25 * (0.7 if top and d["h"] > 0.25 else 1.0) * (1.0 if fi <= 32 else (132 - fi) / 100) * fctd
    lb = fi / 4 * d["p"]["fyk"] / 1.15 / fbd
    return max(lb, 10 * fi, 100.0) / 1000


DEEP = 0.3                                               # bars whose centre would lie deeper do not fit in the section (F_DENSE)


def per_layer(d, fi):
    """How many bars φ [mm] fit in one layer of a beam."""
    p, g = d["p"], max(fi, d["p"]["dg"] + 5, 20.0)
    return max(int((d["b"] * 1000 - 2 * (p["c"] + p["fs"]) + g) / (fi + g) + 1e-6), 1)


def level(d, fi, n):
    """(the distance of the centre of n bars φ [mm] from the surface [m] – not more than DEEP of the depth, the number of their layers)."""
    p, k = d["p"], per_layer(d, fi)
    n = max(int(n), 1)
    rows = -(-n // k)
    mean = sum((j // k) for j in range(n)) / n
    return min((p["c"] + p["fs"] + fi / 2 + mean * (fi + max(fi, p["dg"] + 5, 20.0))) / 1000, max(DEEP * d["h"], (p["c"] + p["fs"] + fi / 2) / 1000)), rows


class Study:
    """The design of the chosen bars on the results of a calculation: spec – the model, low – its compiled form, fe, res – the finite element
    model with the results of the load cases. The members: straight pieces of the elements (a column – from storey to storey); the
    stations along them: el – the member, u [m] – the place along the element, P – the points."""

    def __init__(self, spec, low, fe, res):
        self.m = {"els": spec["els"], "rcb": copy.deepcopy(data(copy.deepcopy({"rcb": spec.get("rcb") or {}})))}
        self.fe = fe
        self.ids = bars(self.m)
        if not self.ids:
            raise K.FemError("wskaż pręty do wymiarowania: zaznacz je i kliknij Wymiaruj zaznaczone")
        self.bd = {i: bar_data(self.m, i) for i in self.ids}
        self._members()
        self._forces(low, res)
        self.des = self.chk = None
        self.defl = {}

    # --- the members
    def _members(self):
        fe = self.fe
        of = {i: [] for i in self.ids}
        meet = {}                                        # node → what meets there: (the element, a direction, a bar?)
        for k, (b, lay) in enumerate(zip(fe.beams, fe.layer_of_beam)):
            if lay in of:
                of[lay].append(k)
            for q in fe.joint_nodes(k):
                meet.setdefault(int(q), []).append((lay, b["R"][0], True))
        for s, lay in zip(fe.shells, fe.layer_of_shell):
            nrm = None
            for q in s["n"]:
                if q in meet:
                    if nrm is None:
                        nrm = K.shell_axes(fe.X[list(s["n"])])[0][2]
                    meet[int(q)].append((lay, nrm, False))
        if len(fe.tets):
            tn = set(np.unique(fe.tets).tolist())
            for q in set(meet) & tn:
                meet[q].append(("bryła", np.zeros(3), False))
        self.meet = meet
        self.mem = []
        bi, sl, mi, uu, sg, xi = [], [], [], [], [], []
        for i in self.ids:
            if not of[i]:
                raise K.FemError(f"pręt {i} nie ma elementów siatki – oblicz model")
            d, at = self.bd[i], 0.0
            for path in self._paths(of[i]):
                x0 = self._axis(path[0])
                kind = d["p"]["kind"] or ("słup" if abs(x0[2]) > 0.7 else "belka")
                parts = self._storeys(path) if kind == "słup" else [path]
                for part in parts:
                    L = sum(fe.beams[k]["L"] for k, _ in part)
                    x = self._axis(part[0])
                    R = fe.beams[part[0][0]]["R"]
                    up = -1.0 if R[2, 2] < -1e-6 and abs(x[2]) <= 0.7 else 1.0      # (the bottom of a beam – always the lower side)
                    y0, z0 = up * R[1], up * R[2]
                    j = len(self.mem)
                    self.mem.append(dict(id=i, kind=kind, L=L, a=at, bars=part, x=x, y=y0, z=z0,
                                         n0=self._end(part[0], 0), n1=self._end(part[-1], 1)))
                    s0 = 0.0
                    for k, fwd in part:
                        q = fe.beams[k]
                        n = int(np.clip(math.ceil(q["L"] / max(min(0.5 * d["h"], L / 16), 0.02)) + 1, 3, 41))
                        t = np.linspace(0.0, q["L"], n)
                        sx, sy, sz = 1.0 if fwd else -1.0, float(np.sign(q["R"][1] @ y0)), float(np.sign(q["R"][2] @ z0))
                        bi += [k] * n
                        sl += (t if fwd else q["L"] - t).tolist()
                        mi += [j] * n
                        uu += (at + s0 + t).tolist()
                        xi += ((s0 + t) / L).tolist()
                        sg += [(1.0, sx * sy, sx * sz, 1.0, sz, sy)] * n
                        s0 += q["L"]
                    at += L
            d["L"] = at
        self.bar, self.s, self.el, self.u = np.array(bi, np.int64), np.array(sl), np.array(mi, np.int64), np.array(uu)
        self.sg, self.xi = np.array(sg), np.clip(np.array(xi), 0.0, 1.0)
        X = fe.X
        a = X[[fe.beams[k]["n"][0] for k in bi]]
        ax = np.array([fe.beams[k]["R"][0] for k in bi])
        self.P = a + ax * self.s[:, None] + np.array([fe.beams[k]["e"] for k in bi])
        first = np.searchsorted(self.el, np.arange(len(self.mem)))
        for j, q in enumerate(self.mem):
            q["at"] = slice(int(first[j]), int(first[j + 1]) if j + 1 < len(self.mem) else len(self.el))

    def _axis(self, step):
        k, fwd = step
        return self.fe.beams[k]["R"][0] * (1.0 if fwd else -1.0)

    def _end(self, step, side):
        n = self.fe.joint_nodes(step[0])
        return int(n[side] if step[1] else n[1 - side])

    def _paths(self, ks):
        """The straight runs of the finite elements ks: [[(the bar, along its direction)]]."""
        fe, at = self.fe, {}
        for k in ks:
            for n in fe.joint_nodes(k):
                at.setdefault(int(n), []).append(k)

        def nxt(k, n):
            """The bar going straight on from the bar k at its node n."""
            if len(at[n]) != 2:
                return None
            o = at[n][0] if at[n][1] == k else at[n][1]
            return o if abs(fe.beams[o]["R"][0] @ fe.beams[k]["R"][0]) > 0.9999 else None
        left, out = dict.fromkeys(ks), []
        while left:
            k = next(iter(left))
            n = int(fe.joint_nodes(k)[0])
            seen = {k}
            while (o := nxt(k, n)) is not None and o not in seen:                # back to the start
                seen.add(o)
                a, b = map(int, fe.joint_nodes(o))
                k, n = o, b if a == n else a
            path = []
            while k is not None and k in left:
                a, b = map(int, fe.joint_nodes(k))
                left.pop(k)
                path.append((k, a == n))
                n = b if a == n else a
                k = nxt(k, n)
            out.append(path)
        return out

    def _storeys(self, path):
        """A column cut at the places held across it: by plates, bars from the side, supports."""
        out, cur, x = [], [], self._axis(path[0])
        for q in path:
            cur.append(q)
            n = self._end(q, 1)
            f = self.fe.fix.get(n)
            held = f is not None and any(f[:3]) or n in self.fe.spring
            held = held or any((abs(v @ x) < 0.9 if bar else abs(v @ x) > 0.3) for _, v, bar in self.meet[n])
            if held:
                out.append(cur)
                cur = []
        return out + ([cur] if cur else [])

    # --- the forces
    def _forces(self, low, res):
        self.res, self.sets, self.linear = combinations(low, res)
        res, sets = self.res, self.sets
        allc = sets["str"] + sets["char"] + sets["quasi"]
        if self.linear:
            names = [r.name for r in res]
            S = np.stack([self.station_forces(r) for r in res])
            F = np.array([[float((c.get("f") or {}).get(n) or 0.0) for n in names] for c in allc])
        else:                                            # (each combination – a solution of its own)
            S = np.stack([self.station_forces(K.combine(self.fe, res, c["name"], c.get("f") or {})) for c in allc])
            F = np.eye(len(allc))
        a, b = len(sets["str"]), len(sets["str"]) + len(sets["char"])

        def rows(q, L):
            """The different rows and the names of the first combinations with them."""
            v, at = np.unique(q, axis=0, return_index=True)
            return v, [L[k]["name"] for k in at]
        acc = np.array([c.get("ls") == "acc" for c in sets["str"]], float)
        U, self.uname = rows(np.column_stack([acc, F[:a]]), sets["str"])
        self.S, self.acc, self.U = S, U[:, 0].astype(np.uint8), U[:, 1:]
        self.Ch, self.cname = rows(F[a:b], sets["char"])
        self.Q, self.qname = rows(F[b:], sets["quasi"])

    def station_forces(self, r):
        """N, Vy, Vz, T, My, Mz [kN, kNm] of a result at the stations, in the axes of the members."""
        t = self.fe.line_loads(r)
        f = K.bar_forces(r.beam_end[self.bar], r.beam_q[self.bar][:, :3], self.s, None if t is None else t[self.bar], np.array([b["L"] for b in self.fe.beams])[self.bar])
        return np.column_stack([f[k] for k in ("N", "Vy", "Vz", "T", "My", "Mz")]) * self.sg

    @staticmethod
    def least_legs(d, a):
        """The legs across the width of a beam needed for their distance: at most 0.75 d and 600 mm (9.2.2(8)); a – the axis of the bottom bars.
        Two when the user does not require it."""
        if not d["p"]["legd"]:
            return 2
        return max(math.ceil((d["b"] - (2 * d["p"]["c"] + d["p"]["fs"]) / 1000) / min(0.75 * (d["h"] - a), 0.6) - 1e-6) + 1, 2)

    # --- the rows for Rust
    def rows(self, fb=None, ft=None, nb=None, nt=None):
        """The members for Rust; fb, ft – the diameters [mm], nb, nt – the numbers of the bars that set their levels (per member)."""
        out = np.zeros((len(self.mem), NMEM))
        self.layers = np.ones((len(self.mem), 2), int)
        for j, q in enumerate(self.mem):
            d, p = self.bd[q["id"]], self.bd[q["id"]]["p"]
            col = q["kind"] == "słup"
            ring = col or d["circ"]
            f = [float(fb[j]) if fb is not None else p["fb"], float(ft[j]) if ft is not None else p["ft"]]
            if ring:
                f[1] = f[0]
                a = [(p["c"] + p["fs"] + f[0] / 2) / 1000] * 2
            else:
                got = [level(d, f[0], nb[j] if nb is not None else 1), level(d, f[1], nt[j] if nt is not None else 1)]
                a, self.layers[j] = [g[0] for g in got], [g[1] for g in got]
            side = (p["c"] + p["fs"] + (f[0] if ring else max(f)) / 2) / 1000
            l0 = [p["bety"] * q["L"], p["betz"] * q["L"]] if col else [0.0, 0.0]
            legs = p["legs"] if ring else max(p["legs"], self.least_legs(d, a[0]))
            out[j] = (col, d["circ"], d["b"], d["h"], *a, side, f[0] / 1000, f[1] / 1000, legs, 2 if d["circ"] else p["legsy"], d["fck"] * 1000,
                      d["fctm"] * 1000, d["Ecm"] * 1000, d["creep"], p["fyk"] * 1000, ES, p["w"] / 1000, p["cot"], *l0,
                      p["swayy"] or p["bety"] > 1, p["swayz"] or p["betz"] > 1,      # (l0 > l – only where the ends move, 5.8.3.2)
                      p["torsion"], p["cmin"], q["at"].start, q["at"].stop, d["ecs"])
        return out

    def _call(self, name, mem, *more):
        with K._rust():
            r = getattr(K._kayenn_mesh(), name)(K._b(mem), K._b(self.S), K._b(self.xi), *more)
        return np.frombuffer(r, float).reshape(len(self.el), -1).copy()

    def _loads(self):
        return K._b(self.U), K._b(self.acc, np.uint8), K._b(self.Ch), K._b(self.Q)

    def _most(self, x):
        """The largest value of every member."""
        return np.array([x[q["at"]].max() for q in self.mem])

    def _design(self, fb=None, ft=None):
        """The design with the levels of the bars that follow from their number (more layers – a smaller depth)."""
        n = np.ones((len(self.mem), 2))
        mem = self.rows(fb, ft, n[:, 0], n[:, 1])
        for _ in range(6):
            r = self._call("rc_bar_design", mem, *self._loads())
            f = mem[self.el, 7:9]
            need = np.ceil(r[:, :2] / (math.pi * f * f / 4) - 1e-6)
            n = np.maximum(np.column_stack([self._most(need[:, 0]), self._most(need[:, 1])]), n)
            new = self.rows(fb, ft, n[:, 0], n[:, 1])
            if np.allclose(new, mem, rtol=0, atol=1e-6):
                break
            mem = new
        flag = r[:, 15].astype(int)
        for j, q in enumerate(self.mem):                 # (more layers than fit in the depth)
            if not self.ring(j) and (new[j, 4:6] > DEEP * new[j, 3] - 1e-9).any() and self.layers[j].max() > 1:
                flag[q["at"]] |= F_DENSE
        return dict(mem=mem, layers=self.layers.copy(), req=r[:, :2], uls=r[:, 2:4], why=r[:, 4:6].astype(int), az=r[:, 6], ay=r[:, 7], strut=r[:, 8], cot=r[:, 9],
                    calc=r[:, 10] > 0, al=r[:, 11], V=r[:, 12:15], flag=flag, n=r[:, 16:18].astype(int),
                    lam=r[:, 18:22], e2=r[:, 22:24], gov=r[:, 24:27], combo=r[:, 27].astype(int))

    def design(self):
        """The required bars [m²] and stirrups [m²/m] with the diameters of the parameters."""
        self.des = self.base = self._design()
        self.set_bars(self.m["rcb"]["bars"], self.m["rcb"]["stirrups"])
        return self.des

    def ring(self, j):
        """Bars along the whole perimeter (columns, circles)."""
        return self.mem[j]["kind"] == "słup" or self.bd[self.mem[j]["id"]]["circ"]

    # --- the bars of the user
    def covered(self, b):
        """The stations with the bars (stirrups) b."""
        out = np.zeros(len(self.el), bool)
        for j, q in enumerate(self.mem):
            if q["id"] in b["on"]:
                u, at = self.u[q["at"]], np.arange(len(self.el))[q["at"]]
                out[at] = (u >= (b.get("a") or 0.0) - 1e-6) & (u <= (b["b"] if b.get("b") is not None else 1e9) + 1e-6)
        return out

    def _held(self, b, j):
        """The part of the strength of the bars b anchored at the stations of the member j (9.2.1.3(3))."""
        q, d = self.mem[j], self.bd[self.mem[j]["id"]]
        u = self.u[q["at"]]
        lb = anchorage(b["fi"], d, b["pos"] == "t")
        r = np.ones(len(u))
        a, e = b.get("a") or 0.0, b["b"] if b.get("b") is not None else 1e9
        if a > q["a"] + 1e-3:
            r = np.minimum(r, (u - a) / lb)
        if e < q["a"] + q["L"] - 1e-3:
            r = np.minimum(r, (e - u) / lb)
        return np.clip(r, 0.0, 1.0)

    def set_bars(self, bars, stirrups):
        """The bars of the user added up; eff – the bars taken for the check: where the user's are too few – the calculated ones."""
        self.m["rcb"]["bars"], self.m["rcb"]["stirrups"] = copy.deepcopy(bars), copy.deepcopy(stirrups)
        n, nm = len(self.el), len(self.mem)
        A, N, F2 = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros((n, 2))
        lay = {}                                         # a member with bars along the perimeter → (n, nh, φ)
        for b in bars:
            for j, q in enumerate(self.mem):
                if q["id"] not in b["on"]:
                    continue
                if self.ring(j):
                    if b["pos"] == "o":
                        lay[j] = (int(b["n"]), int(b.get("nh") or 0), float(b["fi"]))
                    continue
                if b["pos"] == "o":
                    continue
                k, c = "bt".index(b["pos"]), self.covered(dict(b, on=[q["id"]]))[q["at"]]
                at = np.arange(n)[q["at"]][c]
                A[at, k] += b["n"] * bar_area(b["fi"]) * self._held(b, j)[c]
                N[at, k] += b["n"]
                F2[at, k] += b["n"] * b["fi"]
        self.user = dict(A=A, n=N, fi=np.where(N > 0, F2 / np.maximum(N, 1e-9), self.base["mem"][self.el, 7:9] * 1000), lay=lay)
        # the need for the diameters of the user: other levels of the bars, other cracks
        fb, ft = self.base["mem"][:, 7] * 1000, self.base["mem"][:, 8] * 1000
        big = self.user["fi"] * (N > 0)
        fb2, ft2 = np.where(self._most(big[:, 0]) > 0, self._most(big[:, 0]), fb), np.where(self._most(big[:, 1]) > 0, self._most(big[:, 1]), ft)
        for j, (_, _, f) in lay.items():
            fb2[j] = ft2[j] = f
        self.des = self.base if np.allclose(fb, fb2) and np.allclose(ft, ft2) else self._design(fb2, ft2)
        req = self.des["req"]
        f = self.des["mem"][self.el, 7:9]
        has = N > 0
        less = has & (A < req * (1 - 2e-3) - 1e-9)
        self.short = np.where(less, req - A, 0.0)
        eff = np.where(has, np.maximum(A, req), req)
        num = np.where(has & ~less, N, np.maximum(np.ceil(eff / (math.pi * f * f / 4) - 1e-6), 2))
        fi = np.where(has & ~less, self.user["fi"] / 1000, f)
        for j, q in enumerate(self.mem):                 # a column – whole bars, the same along it
            if self.ring(j):
                nn = self.des["n"][q["at"].start]
                eff[q["at"], 0], eff[q["at"], 1], num[q["at"]] = self.total(j, nn) * math.pi * f[q["at"].start, 0] ** 2 / 4, 0.0, nn
                fi[q["at"]] = f[q["at"].start, 0]
        self.eff, self.num, self.fi = eff, num, fi
        self.chk = None
        if lay:
            own = [a.copy() for a in (eff, num, fi)]
            for j, (a, b, q) in lay.items():
                at = self.mem[j]["at"]
                own[0][at, 0], own[1][at], own[2][at] = self.total(j, (a, b)) * bar_area(q), (a, b), q / 1000
            c = self._check(*own)
            for j in lay:
                at, d = self.mem[j]["at"], self.bd[self.mem[j]["id"]]
                least = np.where(self.des["why"][at, 0] == 2, req[at, 0], 0.0).max()
                bad = (c["use"][at] > 1.002).any() or own[0][at, 0].max() < least * 0.998 or (c["w"][at] > d["p"]["w"] * 1.01).any()
                self.user["A"][at, 0], self.user["n"][at], self.user["fi"][at] = own[0][at, 0], own[1][at], own[2][at] * 1000
                if bad:
                    self.short[at, 0] = np.maximum(req[at, 0] - own[0][at, 0], 0.01 * own[0][at, 0])
                else:
                    self.eff[at], self.num[at], self.fi[at] = own[0][at], own[1][at], own[2][at]
        # the stirrups
        Sz, Sy, S, one, most = np.zeros(n), np.zeros(n), np.full(n, np.inf), np.zeros(n), np.zeros(n)
        for b in stirrups:
            c, q = self.covered(b), 1000.0 / b["s"] * bar_area(b["fi"])
            Sz[c] += q * b["legs"]
            Sy[c] += q * (b.get("legsy") or 2)
            S[c] = np.minimum(S[c], b["s"] / 1000)
            one[c] += q
            most[c] = np.maximum(most[c], b["legs"])
        self.stir = dict(az=Sz, ay=Sy, s=S, legs=most)
        self.smax = self._smax()
        self.sreq = self._sreq()
        has = Sz > 0
        # what these stirrups need: only the legs at the perimeter carry the torsion, so with more legs the whole area grows
        az, ay = self.des["az"].copy(), self.des["ay"].copy()
        if has.any() and (self.des["al"][has] > 0).any():
            legs = np.round(np.column_stack([Sz, Sy]) / np.maximum(one, 1e-12)[:, None], 3)
            now = self.des["mem"][self.el][:, 9:11]
            for L in np.unique(legs[has & (np.abs(legs - now) > 1e-6).any(axis=1)], axis=0):
                mem = self.des["mem"].copy()
                mem[:, 9:11] = L
                r, c = self._call("rc_bar_design", mem, *self._loads()), has & (legs == L).all(axis=1)
                az[c], ay[c] = r[c, 6], r[c, 7]
        self.stir.update(naz=az, nay=ay, far=np.zeros(n, bool))
        for j, q in enumerate(self.mem):                 # the legs too far from each other (9.2.2(8))
            if q["kind"] == "belka" and not self.bd[q["id"]]["circ"]:
                at = q["at"]
                self.stir["far"][at] = has[at] & (most[at] < self.least_legs(self.bd[q["id"]], self.des["mem"][j, 4]))
        with np.errstate(divide="ignore", invalid="ignore"):
            self.stir["use"] = np.where(has, np.maximum(np.maximum(az / Sz, ay / Sy), S / self.smax), 0.0)
        self.sshort = has & (self.stir["use"] > 1.002)
        self.defl = {}

    def total(self, j, n):
        """The number of the bars of a layout along the perimeter."""
        return int(n[0]) if self.bd[self.mem[j]["id"]]["circ"] else 2 * int(n[0]) + 2 * int(n[1]) - 4

    def _smax(self):
        """The largest spacing of the stirrups [m]: 9.2.2(6), 9.2.3(3), 9.5.3(3), (4)."""
        out = np.zeros(len(self.el))
        for j, q in enumerate(self.mem):
            d, at = self.bd[q["id"]], q["at"]
            low = min(d["b"], d["h"])
            deep = d["h"] - max(self.des["mem"][j, 4:6])
            s = np.full(at.stop - at.start, 0.75 * deep if q["kind"] == "belka" or self.des["calc"][at].any() else np.inf)
            if q["kind"] == "słup":
                lim = min(20 * float(self.fi[at].min()), low, 0.4)
                u = self.u[at] - q["a"]
                big = max(d["b"], d["h"])
                s = np.minimum(s, np.where((u < big + 1e-6) | (u > q["L"] - big - 1e-6), 0.6 * lim if d["p"]["ends"] else lim, lim))
            if d["p"]["torsion"] and d["p"]["tors"]:
                s = np.where(self.des["al"][at] > 0, np.minimum(s, min(d["u"] / 8, low)), s)
            out[at] = s
        return out

    def _sreq(self, fi=None):
        """The spacing of the stirrups φ of the parameters (fi – of these, mm) that is needed [m] (not rounded)."""
        a = bar_area(np.array([fi or self.bd[q["id"]]["p"]["fs"] for q in self.mem])[self.el])
        legs = self.des["mem"][self.el]
        with np.errstate(divide="ignore"):
            s = np.minimum(legs[:, 9] * a / np.maximum(self.des["az"], 1e-12), legs[:, 10] * a / np.maximum(self.des["ay"], 1e-12))
        return np.minimum(s, self.smax)

    # --- the check
    def _bars(self, eff, num, fi):
        """The bars for Rust and the members with their levels."""
        mem = self.des["mem"].copy()
        for j, q in enumerate(self.mem):
            if not self.ring(j):
                d = self.bd[q["id"]]
                f = fi[q["at"]].max(axis=0) * 1000
                n = num[q["at"]].max(axis=0)
                mem[j, 4], mem[j, 5] = level(d, f[0], n[0])[0], level(d, f[1], n[1])[0]
        return mem, np.column_stack([eff, num, fi])

    def _check(self, eff, num, fi):
        mem, rows = self._bars(eff, num, fi)
        r = self._call("rc_bar_check", mem, *self._loads(), K._b(rows))
        return dict(use=r[:, 0], combo=r[:, 1].astype(int), gov=r[:, 2:5], strut=r[:, 7], w=r[:, 14:16] * 1000, ss=r[:, 16] / 1000, sc=r[:, 17] / 1000,
                    scq=r[:, 18] / 1000, cr=r[:, 19], fail=r[:, 20] > 0, lam=r[:, 21:25], e2=r[:, 25:27])

    def check(self):
        """The use of the resistance, the cracks and the stresses with the bars taken."""
        self.chk = self._check(self.eff, self.num, self.fi)
        return self.chk

    # --- the deflection
    def lines(self):
        """The beams lying one after another in one line: [[(the member, along its direction)]]."""
        J = [j for j, q in enumerate(self.mem) if q["kind"] == "belka" and abs(q["x"][2]) < 0.7]
        at = {}
        for j in J:
            for n in (self.mem[j]["n0"], self.mem[j]["n1"]):
                at.setdefault(n, []).append(j)

        def nxt(j, n):
            o = [k for k in at[n] if k != j and abs(self.mem[k]["x"] @ self.mem[j]["x"]) > 0.9999]
            return o[0] if len(o) == 1 else None
        left, out = dict.fromkeys(J), []
        while left:
            j = next(iter(left))
            n, seen = self.mem[j]["n0"], {j}
            while (o := nxt(j, n)) is not None and o not in seen:
                seen.add(o)
                q = self.mem[o]
                j, n = o, q["n1"] if q["n0"] == n else q["n0"]
            line = []
            while j is not None and j in left:
                left.pop(j)
                q = self.mem[j]
                line.append((j, q["n0"] == n))
                n = q["n1"] if q["n0"] == n else q["n0"]
                j = nxt(j, n)
            out.append(line)
        return out

    def _props(self, line):
        """What holds a line of beams: [(the place along it, rigid?, beams from the side?)] at its nodes."""
        fe, out, s = self.fe, [], 0.0
        x = self.mem[line[0][0]]["x"]
        mine = {self.mem[j]["id"] for j, _ in line}
        steps = [(k, f == fwd) for j, fwd in line for k, f in (self.mem[j]["bars"] if fwd else self.mem[j]["bars"][::-1])]
        for i in range(len(steps) + 1):
            k, f = steps[min(i, len(steps) - 1)]
            n = int(fe.joint_nodes(k)[(0 if f else 1) if i < len(steps) else (1 if f else 0)])
            fx, sp = fe.fix.get(n), fe.spring.get(n)
            hard = fx is not None and bool(fx[2]) or sp is not None and sp[2] > 0
            soft = False
            for lay, v, bar in self.meet[n]:
                if bar:
                    hard = hard or abs(v[2]) > 0.5
                    soft = soft or abs(v @ x) < 0.99 and abs(v[2]) <= 0.5 and lay not in mine
                else:                                    # a wall under (over) the beam; a slab does not hold it
                    hard = hard or lay == "bryła" or abs(v[2]) < 0.3 and abs(v @ x) > 0.3
            out.append((s, hard, soft))
            if i < len(steps):
                s += fe.beams[k]["L"]
        return out

    def deflect(self, progress=None):
        """The deflection of the beams under every quasi-permanent combination: the mean curvatures (7.4.3) integrated between the supports."""
        if self.chk is None:
            self.check()
        mem, rows = self._bars(self.eff, self.num, self.fi)
        self.defl = {}
        L = [(line, self._props(line)) for line in self.lines()]
        for k, name in enumerate(self.qname):
            K.say(progress, "solve", f"{name}", k / len(self.qname))
            c = self._call("rc_bar_curv", mem, K._b(self.Q), K._b(rows), K._b(self.chk["cr"]), k)
            q = dict(name=name, f=np.full(len(self.el), np.nan), r=np.zeros(len(self.el)), zeta=c[:, 2], spans=[], loose=[])
            for line, props in L:
                self._line(q, c[:, 0], line, props)
            self.defl[name] = q
        K.say(progress, "solve", "", 1.0)
        return self.defl

    def _line(self, q, kap, line, props, shear=None, key="limit"):
        """The deflections of a line of beams with the curvatures kap; shear – the deflection of shear M / (G·As) [m], key – the parameter with the limit."""
        at = np.concatenate([np.arange(len(self.el))[self.mem[j]["at"]][::1 if f else -1] for j, f in line])
        s, s0 = [], 0.0
        for j, f in line:
            m = self.mem[j]
            u = self.u[m["at"]] - m["a"]
            s.append(s0 + (u if f else (m["L"] - u)[::-1]))
            s0 += m["L"]
        s, ka = np.concatenate(s), kap[at]
        lim = max(self.bd[self.mem[j]["id"]]["p"][key] for j, _ in line)
        ids = list(dict.fromkeys(self.mem[j]["id"] for j, _ in line))
        ds = np.diff(s)
        th = np.concatenate([[0.0], np.cumsum(0.5 * (ka[1:] + ka[:-1]) * ds)])                       # the slope, w″ = κ (a sag – upwards curved)
        w = np.concatenate([[0.0], np.cumsum(th[:-1] * ds + (2 * ka[:-1] + ka[1:]) * ds * ds / 6)])
        if shear is not None:
            w = w - shear[at]
        end = props[-1][0]
        hard = [x for x, h, _ in props if h]
        free = lambda x: not next(h or o for y, h, o in props if y == x)
        ends = [x for x in (0.0, end) if not free(x)]
        best = {}
        for sup in (sorted(set(hard + ([] if hard else ends))), sorted(set(hard + [x for x, _, o in props if o]))):
            if not sup:
                continue
            W, T = np.interp(sup, s, w), np.interp(sup, s, th)
            cuts = list(zip(sup, sup[1:]))
            for a, b in cuts:
                i, j = sup.index(a), sup.index(b)
                c = (s >= a - 1e-9) & (s <= b + 1e-9)
                f = W[i] + (W[j] - W[i]) * (s[c] - a) / (b - a) - w[c]
                self._span(q, best, at[c], s[c], f, b - a, lim, ids, False)
            for x, e, i in ((sup[0], 0.0, 0), (sup[-1], end, -1)):
                if abs(x - e) < 1e-6:
                    continue
                # an overhang: from the chord of the next span, fixed – without one
                if len(sup) > 1:
                    y, m = (sup[1], 1) if i == 0 else (sup[-2], len(sup) - 2)
                    chord = (W[m] - W[i]) / (y - x)
                else:
                    chord = T[i]
                c = (s >= min(x, e) - 1e-9) & (s <= max(x, e) + 1e-9)
                f = W[i] + chord * (s[c] - x) - w[c]
                self._span(q, best, at[c], s[c], f, abs(e - x), lim, ids, True)
        if best:
            q["spans"] += [best[k] for k in sorted(best)]
        else:
            q["loose"].append(ids)

    def _span(self, q, best, at, s, f, L, lim, ids, over):
        """A span: the deflection f [m] (down +) at the stations at; of two sets of supports the worse one stays."""
        r = (np.maximum(f, 0.0) if over else np.abs(f)) * lim / L        # (an overhang lifted by its support does not sag)
        i = int(np.argmax(r)) if r.max() > 0 else int(np.argmin(f))      # (lifted along its whole length – f < 0)
        new = np.isnan(q["f"][at]) | (r > q["r"][at])
        q["f"][at[new]] = f[new]
        q["r"][at[new]] = r[new]
        key = (round(float(s[0]), 4), round(float(s[-1]), 4))
        best[key] = dict(ids=ids, at=int(at[i]), f=float(f[i]), L=float(L), lim=lim, ratio=float(r[i]), over=over, A=int(at[0]), B=int(at[-1]))

    def worst(self):
        """The name of the combination with the largest use of the deflection."""
        if not self.defl:
            return None
        return max(self.defl.values(), key=lambda q: max([x["ratio"] for x in q["spans"]] + [0.0]))["name"]

    # --- a proposal of whole bars
    def propose(self, ids):
        """Whole bars and stirrups that cover the need of the elements: (bars, stirrups) – as in the data, without numbers."""
        B, S = [], []
        for j, q in enumerate(self.mem):
            if q["id"] not in ids:
                continue
            d, p, at = self.bd[q["id"]], self.bd[q["id"]]["p"], q["at"]
            if self.ring(j):
                if not any(b["on"] == [q["id"]] for b in B):      # (one layout for the whole element – of its hardest part)
                    J = [k for k, o in enumerate(self.mem) if o["id"] == q["id"]]
                    n = np.max([self.base["n"][self.mem[k]["at"].start] for k in J], axis=0)
                    B.append(dict(on=[q["id"]], pos="o", n=int(n[0]), nh=int(n[1]), fi=p["fb"], a=None, b=None))
            else:
                for k, pos in enumerate("bt"):
                    B += self._propose_face(j, k, pos)
            S += self._propose_stirrups(j)
        return B, S

    def _range(self, q, a, b):
        """The range along the element as it is kept (None – to its end)."""
        whole = self.bd[q["id"]]["L"]
        a, b = max(a, q["a"]), min(b, q["a"] + q["L"])
        return dict(a=None if a < 1e-3 else round(float(a), 3), b=None if b > whole - 1e-3 else round(float(b), 3))

    def _propose_face(self, j, k, pos):
        q = self.mem[j]
        d, at = self.bd[q["id"]], q["at"]
        fi = d["p"]["fb" if k == 0 else "ft"]
        a1 = float(bar_area(fi))
        need = np.maximum(np.ceil(self.base["req"][at, k] / a1 - 2e-3), 0)
        u, top = self.u[at], int(need.max())
        lb = anchorage(fi, d, pos == "t")
        # through bars: at least 2 (the corners of the stirrups), a quarter of the span ones over the supports (9.2.1.4(1))
        least = max(2, math.ceil(top / 4))
        best = None
        for n0 in range(least, max(top, least) + 1):
            zones = []
            for i in np.nonzero(need > n0)[0]:
                a, b = u[max(i - 1, 0)] - lb, u[min(i + 1, len(u) - 1)] + lb
                if zones and a < zones[-1][1] + lb:
                    zones[-1] = [zones[-1][0], max(b, zones[-1][1]), max(zones[-1][2], int(need[i]) - n0)]
                else:
                    zones.append([a, b, int(need[i]) - n0])
            clip = lambda z: (max(math.floor(z[0] / 0.05 + 1e-6) * 0.05, q["a"]), min(math.ceil(z[1] / 0.05 - 1e-6) * 0.05, q["a"] + q["L"]))
            cost = n0 * q["L"] + sum(z[2] * (clip(z)[1] - clip(z)[0]) for z in zones)
            if best is None or cost < best[0] - 1e-6:
                best = (cost, n0, [(*clip(z), z[2]) for z in zones])
        mk = lambda n, a, b: dict(on=[q["id"]], pos=pos, n=int(n), fi=fi, **self._range(q, a, b))
        return [mk(best[1], q["a"], q["a"] + q["L"])] + [mk(n, a, b) for a, b, n in best[2]]

    def propose_stirrups(self, ids, fi=None):
        """Only the stirrups of these bars; fi – their diameter [mm], None – that of the parameters."""
        return [x for j, q in enumerate(self.mem) if q["id"] in ids for x in self._propose_stirrups(j, fi)]

    def _propose_stirrups(self, j, fi=None):
        q = self.mem[j]
        p, at = self.bd[q["id"]]["p"], q["at"]
        s = (self.sreq if fi is None else self._sreq(fi))[at] * 1000
        step = np.where(s >= 100, np.floor(s / 25 + 1e-6) * 25, np.maximum(np.floor(s / 10 + 1e-6) * 10, 10))
        step = np.minimum(step, 400.0)
        u, z = self.u[at], []
        for a, b, v in zip(u[:-1], u[1:], np.minimum(step[:-1], step[1:])):
            if b - a < 1e-9:
                continue
            if z and z[-1][2] == v:
                z[-1][1] = b
            else:
                z.append([a, b, v])
        while len(z) > 1:                                # short zones – joined with the denser neighbour, or taken over by it
            i = min(range(len(z)), key=lambda i: z[i][1] - z[i][0])
            if z[i][1] - z[i][0] >= min(0.6, 0.2 * q["L"]) and len(z) <= 5:
                break
            near = [k for k in (i - 1, i + 1) if 0 <= k < len(z)]
            k = min(near, key=lambda k: abs(z[k][2] - z[i][2]))
            a, b = min(i, k), max(i, k)
            z[a:b + 1] = [[z[a][0], z[b][1], min(z[a][2], z[b][2])]]
            i = 0
            while i < len(z) - 1:
                if z[i][2] == z[i + 1][2]:
                    z[i:i + 2] = [[z[i][0], z[i + 1][1], z[i][2]]]
                else:
                    i += 1
        return [dict(on=[q["id"]], fi=float(fi or p["fs"]), legs=int(self.des["mem"][j, 9]), legsy=int(self.des["mem"][j, 10]), s=float(v), **self._range(q, a, b)) for a, b, v in z]

    # --- the maps
    def values(self, what, side="b", cmb=None):
        """A value of every station: as [mm²], n, why, short [mm²] (side b, t), asw [mm²/m], sw [mm], use, strut, lam [%], w [mm] (side), ss, sc [MPa],
        f [mm], fr [%]; NaN – nothing there."""
        k = 0 if side == "b" else 1
        ring = np.array([self.ring(j) for j in range(len(self.mem))])[self.el]
        only = lambda x: np.where(ring & (k == 1), np.nan, x)
        if what == "as":
            return only(self.des["req"][:, k] * 1e6)
        if what == "own":
            return only(self.eff[:, k] * 1e6)
        if what == "why":
            return only(self.des["why"][:, k].astype(float))
        if what == "short":
            return only(self.short[:, k] * 1e6)
        if what == "asw":
            return self.des["az"] * 1e6
        if what == "sw":
            return np.where(np.isfinite(self.stir["s"]) & ~self.sshort, self.stir["s"], self.sreq) * 1000
        if what == "strut":
            return self.des["strut"] * 100
        if what == "lam":
            r = np.maximum(self.chk["lam"][:, 0] / np.maximum(self.chk["lam"][:, 1], 1e-9), self.chk["lam"][:, 2] / np.maximum(self.chk["lam"][:, 3], 1e-9))
            col = np.array([q["kind"] == "słup" for q in self.mem])[self.el]
            return np.where(col & (self.chk["lam"][:, 1] > 0), r * 100, np.nan)
        if what == "w":
            return only(np.where(ring, self.chk["w"].max(axis=1), self.chk["w"][:, k]))
        if what in ("use", "ss", "sc"):
            return self.chk[what] * (100 if what == "use" else 1)
        q = self.defl.get(cmb) or self.defl[self.worst()]
        return np.abs(q["f"]) * 1000 if what == "f" else np.where(np.isnan(q["f"]), np.nan, q["r"] * 100)

    def at(self, p):
        """The nearest station to the point p of the space, None – farther than the section."""
        d = np.linalg.norm(self.P - np.asarray(p, float), axis=1)
        k = int(np.argmin(d))
        q = self.bd[self.mem[self.el[k]]["id"]]
        j = self.mem[self.el[k]]["at"]
        step = float(np.diff(self.u[j]).max(initial=0.0))
        return k if d[k] < max(q["b"], q["h"]) + step else None
