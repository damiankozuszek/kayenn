"""KAYENN – the reinforcement of designed slabs and walls for punching and shear laid by the user or by the program: double-headed studs or vertical
stirrups, by PN-EN 1992-1-1, 6.4.5, 9.4.3 (round a place of punching) and 6.2.3, 9.3.2 (in an area). No Qt.

spec["rc"]["studs"] = [dict(nr, kind "stud"|"stirrup", fi [mm], on=[plates], auto, …)]:
  at=[x, y, z], n, rows, s0, sr [mm]   round the place of punching at this point: n on every perimeter, rows perimeters, the first one s0 from the
                                       loaded area, the others every sr
  p=[corners], dir, s, t [mm]          in an area: every s along the bars x / y (dir), every t across them
auto – laid by the program: laid anew with every calculation until the user changes it. What the user removes does not come back by itself:
spec["rc"]["nostud"] = [dict(on, at) | dict(on, p)].
The studs are calculated as vertical stirrups (kmax = 1.5); the higher resistance of a technical approval of a product is not used."""
import math

import numpy as np

import kayenn_rcshear as V
from kayenn_rc import bar_area

SIZES = (10, 12, 14, 16, 20, 25)
KINDS = (("stud", "Trzpienie", "STUDS"), ("stirrup", "Strzemiona", "STIRRUPS"))
SAME = 0.05                                              # the place of punching of an item is found within [m]
FULL = 0.6                                               # the least share of a proposed rectangle where the reinforcement is needed
CLOSE = 3.0                                              # heads of studs: the diameter 3φ – they must not touch (own assumption)
TOL = 1e-6


def items(m):
    return (m.get("rc") or {}).get("studs") or []


def problem(x):
    """What is wrong with the data of an item (Polish), None – nothing."""
    if not 6 <= x["fi"] <= 25:
        return "średnica zbrojenia na ścinanie – od 6 do 25 mm"
    if x.get("at"):
        if not (x["n"] == int(x["n"]) and 2 <= x["n"] <= 100):
            return "liczba na obwodzie – od 2 do 100"
        if not (x["rows"] == int(x["rows"]) and 2 <= x["rows"] <= 40):
            return "liczba obwodów – od 2 (9.4.3(1)) do 40"
        if not (10 <= x["s0"] <= 1000 and 20 <= x["sr"] <= 1000):
            return "odległość obwodów – od 20 do 1000 mm"
    elif not (40 <= x["s"] <= 1000 and 40 <= x["t"] <= 2000):
        return "rozstaw – od 40 do 1000 mm wzdłuż i do 2000 mm w poprzek"
    return None


def spread(M, l, n):
    """n points evenly along a perimeter given by its points M and their lengths l."""
    c = np.cumsum(l)
    return M[np.minimum(np.searchsorted(c, (np.arange(n) + 0.5) / n * c[-1]), len(M) - 1)]


def _least(r, fi, s0, sr, rows):
    """The least number on every perimeter: the strength (6.52), the spacing along it (9.4.3(1)), the least area (9.11); [m], (strength, all)."""
    a, d = float(bar_area(fi)), r["d"]
    n = k = max(int(math.ceil(r["need"] * sr / a - 1e-6)), 2)
    t = 1.5 * a / (0.08 * math.sqrt(r["fck"]) / r["fyk"] * sr)
    for i in range(rows):
        s = s0 + i * sr
        n = max(n, int(math.ceil(r["ring"](s)[2] / min(1.5 * d if s <= 2 * d + 1e-9 else 2 * d, t) - 1e-6)))
    return k, n


def place(r, x):
    """The item x round the place of punching r: dict(nr, ok, use, why, rows – the points of every perimeter)."""
    a, d, s0, sr = float(bar_area(x["fi"])), r["d"], x["s0"] / 1000, x["sr"] / 1000
    out = dict(nr=x["nr"], ok=True, use=r["use"], why="", rows=[])
    for i in range(int(x["rows"])):
        M, l, u = r["ring"](s0 + i * sr)
        if len(M):
            out["rows"].append(spread(M, l, int(x["n"])))
    if r["state"] != "bars":
        out["ok"] = r["state"] == "ok"
        return out
    A = x["n"] * a
    vcs = 0.75 * r["vc"] + 1.5 * A / sr * r["fyw"] / r["u1"]
    short = r["need"] * sr / A
    out["use"] = max(r["use0"], r["v1"] / vcs, short if short > 1 + TOL else 0.0)
    strength, n = _least(r, x["fi"], s0, sr, int(x["rows"]))
    last, mm = s0 + (x["rows"] - 1) * sr, lambda v: f"{math.floor(v * 1000 + 1e-6)}"
    for bad, why in ((r["thin"], "płyta cieńsza niż 200 mm (9.3.2(1))"),
                     (short > 1 + TOL, f"za mało – na obwodzie potrzeba {strength} φ{x['fi']:g}"),
                     (last < r["stir"]["out"] - 1.5 * d - TOL, f"za mały zasięg – ostatni obwód co najmniej {math.ceil((r['stir']['out'] - 1.5 * d) * 1000 - 1e-6)} mm od pola nacisku (9.4.3(1))"),
                     (not 0.3 * d - TOL <= s0 <= 0.5 * d + TOL, f"pierwszy obwód – od {math.ceil(300 * d - 1e-6)} do {mm(0.5 * d)} mm od pola nacisku (9.4.3)"),
                     (sr > 0.75 * d + TOL, f"rozstaw obwodów – najwyżej {mm(0.75 * d)} mm (9.4.3(1))"),
                     (x["n"] < n, f"za rzadko wzdłuż obwodu – potrzeba co najmniej {n} (9.4.3(1), (2))"),
                     (r["ring"](s0)[2] / x["n"] < CLOSE * x["fi"] / 1000 - TOL, "za gęsto na pierwszym obwodzie – zwiększ średnicę")):
        if bad:
            out.update(ok=False, why=why)
            break
    return out


def check(s):
    """What is laid against what is needed: r["laid"] of every place of punching (None – nothing laid), s.shear: laid, left [m²/m²], loose – a wrong
    spacing for the direction of the shear."""
    L = items(s.m)
    s.punch = [dict(r, laid=None) for r in s.punch or ()]
    for r in s.punch:
        x = next((x for x in L if x.get("at") and math.dist(x["at"], r["p"]) < SAME), None)
        if x is not None and r.get("ring") is not None:
            r["laid"] = place(r, x)
    q = s.shear = dict(s.shear)
    n = len(s.el)
    laid, loose = np.zeros(n), np.zeros(n, bool)
    main = np.abs(np.cos(q["phi"])) >= math.sqrt(0.5) - 1e-9
    for x in L:
        if x.get("at"):
            continue
        c = s.covered(x)
        along = np.where(main == (x["dir"] == "x"), x["s"], x["t"]) / 1000
        ok = (along <= 0.75 * q["d"] + TOL) & (x["s"] * x["t"] / 1e6 / along <= 1.5 * q["d"] + TOL)
        laid[c & ok] += float(bar_area(x["fi"])) / (x["s"] * x["t"] / 1e6)
        loose |= c & ~ok
    need = np.where(q["thin"] | q["fail"], 0.0, q["asw"])
    q.update(laid=laid, left=np.where(need > laid * (1 + 2e-3) + 1e-12, need - laid, 0.0), loose=loose & (need > 0))
    with np.errstate(divide="ignore", invalid="ignore"):
        q["used"] = np.where((need > 0) & (laid > 0), np.maximum(need / laid, q["strut"]), q["use"])


# ------------------------------------------------------------------------------------------------ the proposal of the program
def _down(v):
    return math.floor(v * 100 + 1e-6) / 100


def round_place(r, fw):
    """The reinforcement round a place of punching – None: none fits (the slab too thin, the concrete overloaded)."""
    if r["state"] != "bars" or r["thin"]:
        return None
    z, best = r["stir"], None
    s0, sr, rows = z["s0"], z["sr"], z["n"]
    if s0 < 0.3 * r["d"]:                                # (rounded down in a thin slab)
        s0 = math.floor(500 * r["d"]) / 1000
    for fi in [f for f in SIZES if f >= fw - TOL] or [fw]:
        n, few = _least(r, fi, s0, sr, rows)[1], _least(dict(r, need=0.0), fi, s0, sr, rows)[1]
        if r["pos"] == "in":
            n += n % 2
        x = dict(nr=0, kind="stud", fi=float(fi), auto=True, at=[round(float(c), 4) + 0.0 for c in r["p"]], n=n, rows=rows, s0=round(s0 * 1000), sr=round(sr * 1000))
        if place(r, x)["ok"]:
            best = x
            if n <= 1.5 * few + 1:                       # (thicker ones would hardly be fewer – the spacing decides)
                break
    return best


def _boxes(Q, z, A):
    """Rectangles along the axes holding the elements with the centres Q, half sizes z, areas A – split where they would be mostly empty."""
    lo, hi = (Q - z[:, None]).min(axis=0), (Q + z[:, None]).max(axis=0)
    size = lambda c: float(np.prod((Q[c] + z[c, None]).max(axis=0) - (Q[c] - z[c, None]).min(axis=0)))
    whole, best = float(np.prod(hi - lo)), None
    if len(Q) > 3 and A.sum() < FULL * whole:
        for k in (0, 1):
            v = np.unique(np.round(Q[:, k], 4))
            for c in ((v[1:] + v[:-1]) / 2)[::max(len(v) // 40, 1)]:
                a = Q[:, k] < c
                q = size(a) + size(~a)
                if best is None or q < best[0]:
                    best = q, a
    if best is None or best[0] > 0.9 * whole:
        return [(lo, hi)]
    a = best[1]
    return _boxes(Q[a], z[a], A[a]) + _boxes(Q[~a], z[~a], A[~a])


def _grid(asw, d, fw, way):
    """(φ, s, t [m]) for asw [m²/m²]; way – the shear runs along s; False – along both directions: a square grid. None – too dense."""
    got = None
    for fi in [f for f in SIZES if f >= fw - TOL] or [fw]:
        if way:
            q = V.layout(asw, d, fi)
        else:
            q = _down(min(0.75 * d, math.sqrt(float(bar_area(fi)) / asw)))
            q = (q, q) if q >= 0.05 else None
        if q is None or min(q) < CLOSE * fi / 1000:
            continue
        got = fi, *q
        if min(q) >= 0.1 - 1e-9:
            break
    return got


def in_areas(s, i, fw):
    """The reinforcement for the shear of the plate i: the rectangles where it is missing, along the axes of its bars."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    k, q = s.ids.index(i), s.shear
    at = (s.pl == k) & (q["left"] > 0)
    for x in s.m["rc"].get("nostud") or ():
        if x.get("p"):
            at &= ~s.covered(x)
    at = np.nonzero(at)[0]
    if not len(at):
        return []
    o = int(np.nonzero(s.pl == k)[0][0])
    Q, A = s.flat(i, s.C[at]), s.areas()[at]
    z = np.sqrt(A) / 2
    R = s.flat(i, s.fe.X[sorted({int(n) for e in s.el[s.pl == k] for n in s.fe.shells[e]["n"]})])
    ends = R.min(axis=0), R.max(axis=0)
    P = cKDTree(Q).query_pairs(3.2 * z.max(), output_type="ndarray")
    of = connected_components(coo_matrix((np.ones(len(P)), (P[:, 0], P[:, 1])), shape=(len(at), len(at))), directed=False)[1]
    out = []
    for c in range(of.max() + 1):
        g = np.nonzero(of == c)[0]
        for lo, hi in _boxes(Q[g], z[g], A[g]):
            e = at[g[((Q[g] >= lo) & (Q[g] <= hi)).all(axis=1)]]
            d, need = float(q["d"][e].min()), float(q["asw"][e].max())
            main = np.average(np.abs(np.cos(q["phi"][e])) >= math.sqrt(0.5) - 1e-9, weights=s.areas()[e])
            way = main in (0.0, 1.0)
            r = _grid(need, d, fw, way)
            if r is None:
                continue
            m, w = (lo + hi) / 2, np.maximum(hi - lo, 1.5 * d) / 2
            m, w = (np.maximum(m - w, ends[0]) + np.minimum(m + w, ends[1])) / 2, (np.minimum(m + w, ends[1]) - np.maximum(m - w, ends[0])) / 2
            C = [s.C[o] + (m[0] + a * w[0]) * s.bx[o] + (m[1] + b * w[1]) * s.by[o] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            out.append(dict(nr=0, kind="stud", fi=float(r[0]), auto=True, on=[i], dir="x" if main >= 0.5 else "y", s=round(r[1] * 1000), t=round(r[2] * 1000),
                            p=[[round(float(v), 4) + 0.0 for v in c_] for c_ in C]))
    return out


def state(r):
    """The state of a place of punching with what is laid: studs – enough, few – not enough; else that of the place."""
    return r["state"] if r["state"] != "bars" or r.get("laid") is None else "studs" if r["laid"]["ok"] else "few"


def plate_of(s, r):
    """The plate a place of punching lies on."""
    k = s.at(r["p"])
    if k is None:
        k = int(np.argmin(np.linalg.norm(s.C - np.asarray(r["p"], float), axis=1)))
    return s.ids[s.pl[k]]


def propose(s):
    """The items for every place where the concrete alone is not enough and nothing is laid (in an area – not enough)."""
    out, busy = [], [r["p"] for r in s.punch if r["state"] == "bars" and not r.get("members")]
    gone = [x["at"] for x in s.m["rc"].get("nostud") or () if x.get("at")]
    for r in s.punch:
        if r["state"] != "bars" or r["laid"] is not None or any(math.dist(r["p"], q) < SAME for q in gone):
            continue
        if r.get("members") and any(math.dist(a, b) < SAME for a in r["members"] for b in busy):
            continue                                     # (its columns have their own – two sets in one place do not fit)
        i = plate_of(s, r)
        x = round_place(r, s.pd[i]["p"]["fw"])
        if x is not None:
            out.append(dict(x, on=[i]))
    for i in s.ids:
        out += in_areas(s, i, s.pd[i]["p"]["fw"])
    return out


def free_number(d):
    """The next number of the reinforcement of the user – the bars and the studs have one numbering."""
    return 1 + max([x["nr"] for k in ("bars", "studs") for x in d.get(k) or ()], default=0)


def lay(s):
    """The program lays (anew) its studs in s.m where the punching or the shear needs them; then – what is laid against what is needed."""
    d = s.m["rc"]
    old = [x for x in items(s.m) if x.get("auto")]
    d["studs"] = [x for x in items(s.m) if not x.get("auto")]
    check(s)
    L = propose(s)
    same = lambda x: {k: v for k, v in x.items() if k != "nr"}
    for x in L:                                          # (the same ones keep their numbers)
        x["nr"] = next((y["nr"] for y in old if same(y) == same(x)), 0)
    used = {x["nr"] for x in L}
    n = free_number(d)
    for x in L:
        if not x["nr"]:
            while n in used:
                n += 1
            x["nr"] = n
            used.add(n)
    d["studs"] = sorted(d["studs"] + L, key=lambda x: x["nr"])
    if L:
        check(s)


def drop(d, nr):
    """The item nr (ALL – every one) taken away by the user: the program does not lay it again."""
    for x in d.get("studs") or ():
        if nr in ("ALL", x["nr"]):
            d.setdefault("nostud", []).append({k: x[k] for k in ("on", "at", "p") if x.get(k)})
    d["studs"] = [x for x in d.get("studs") or () if nr not in ("ALL", x["nr"])]


def points(s, x):
    """The places of the pieces of an item in an area (n×3), in the middle plane of the plate."""
    from kayenn_rc import inside
    i = next((i for i in x["on"] if i in s.ids), None)
    if i is None:
        return np.zeros((0, 3))
    o = int(np.nonzero(s.pl == s.ids.index(i))[0][0])
    P = s.flat(i, x["p"])
    a, b = (x["s"], x["t"]) if x["dir"] == "x" else (x["t"], x["s"])
    lo, hi = P.min(axis=0), P.max(axis=0)
    g = []
    for k, q in enumerate((a / 1000, b / 1000)):
        n = max(int(math.ceil((hi[k] - lo[k]) / q - 1e-6)), 1)
        g.append((lo[k] + hi[k]) / 2 + (np.arange(n) - (n - 1) / 2) * q)
    Q = np.stack(np.meshgrid(*g), axis=-1).reshape(-1, 2)
    Q = Q[inside(Q, P)]
    return s.C[o] + Q[:, :1] * s.bx[o] + Q[:, 1:] * s.by[o]


def number(s, x):
    """How many pieces."""
    return int(x["n"] * x["rows"]) if x.get("at") else len(points(s, x))
