"""KAYENN – the detailing of the bars of designed slabs and walls: the shift of the tensile force by the shear (PN-EN 1992-1-1, 6.2.2(5),
9.2.1.3), the anchorage and the laps (8.4, 8.7), the ends of the bars of the user, the fire resistance by the tables of PN-EN 1992-1-2,
chapter 5. No Qt, the numbers – numpy."""
import math

import numpy as np

SHIFTED = 8                                              # the reason of the bars (kayenn_rc.WHY)
GC, GS = 1.4, 1.15


# ------------------------------------------------------------------------------------------------ the shift of the tensile force
def pairs(s, reach):
    """The neighbours in the slabs nearer than the reach: (i, j, the distance along the bars x of i, along the bars y)."""
    from scipy.spatial import cKDTree
    got = [[], [], [], []]
    for _, el in s.groups():
        el = np.asarray(el)
        T = cKDTree(s.C[el])
        for q in range(0, len(el), 4096):
            m = cKDTree(s.C[el[q:q + 4096]]).sparse_distance_matrix(T, reach, output_type="coo_matrix")
            i, j = el[m.row + q], el[m.col]
            v = s.C[j] - s.C[i]
            for L, x in zip(got, (i, j, np.abs((v * s.bx[i]).sum(axis=1)), np.abs((v * s.by[i]).sum(axis=1)))):
                L.append(x)
    return [np.concatenate(L) for L in got]


def shift(s, req, ten, sec):
    """The required bars with the tension of the ultimate states ten moved by al = d along the bars (al = 0.5·z·cot θ ≤ 0.9d of the places
    with stirrups is less); req, ten – n×4 [m²/m]. Returns (req, where the shift raised it)."""
    on = np.array([bool(s.pd[i]["p"]["shift"]) for i in s.ids])[s.pl]
    if not on.any():
        return req, np.zeros(req.shape, bool)
    size = np.sqrt(s.areas())
    al = sec[:, :1] - sec[:, 3:7]
    if getattr(s, "_pairs", None) is None:
        s._pairs = pairs(s, float((s.sec[:, 0] + 1.3 * size).max()))
    i, j, x, y = s._pairs
    out, up = req.copy(), np.zeros(req.shape, bool)
    for k in range(4):
        t, q = (x, y) if k % 2 == 0 else (y, x)
        a = al[i, k]
        g = np.nonzero((q < 0.45 * size[i]) & (t < a + size[i]) & (ten[j, k] > ten[i, k]) & on[i])[0]
        if not len(g):
            continue
        A, B = ten[i[g], k], ten[j[g], k]
        # (between the centres of the elements the force changes linearly)
        v = A + (B - A) * np.minimum(1.0, a[g] / np.maximum(t[g], 1e-9))
        top = ten[:, k].copy()
        np.maximum.at(top, i[g], v)
        up[:, k] = top > np.maximum(req[:, k], ten[:, k]) * (1 + 1e-9) + 1e-12
        out[:, k] = np.maximum(req[:, k], np.where(on, top, 0.0))
    return out, up


# ------------------------------------------------------------------------------------------------ the anchorage and the laps
def bond(fck, fctm, poor, fi):
    """fbd [MPa] (8.2) of ribbed bars fi [mm]; fctk0.05 not above that of C60/75."""
    top = 0.7 * 2.12 * math.log(1 + 68 / 10)
    e2 = 1.0 if fi <= 32 else (132 - fi) / 100
    return 2.25 * (0.7 if poor else 1.0) * e2 * min(0.7 * fctm, top) / GC


def lengths(fbd, fyk, fi, c, s, lap):
    """The lengths [mm] of bars fi with the cover c, the spacing s [mm], used up to fyd: dict(rqd (8.3), bd – straight, hook – with a hook, a bend or
    a loop (8.4), lap (8.10) for lap % of the bars lapped in one section). α3 = α4 = α5 = 1 – on the safe side."""
    rqd = fi / 4 * fyk / GS / fbd
    a = max(s - fi, 0.0) / 2
    lo = max(0.3 * rqd, 10 * fi, 100.0)
    a2 = min(max(1 - 0.15 * (min(a, c) - fi) / fi, 0.7), 1.0)
    h2 = min(max(1 - 0.15 * (a - 3 * fi) / fi, 0.7), 1.0)
    h1 = 0.7 if a > 3 * fi else 1.0
    a6 = min(max(math.sqrt(lap / 25), 1.0), 1.5)
    return dict(rqd=rqd, bd=max(a2 * rqd, lo), hook=max(h1 * h2 * rqd, lo), lap=max(a2 * a6 * rqd, 0.3 * a6 * rqd, 15 * fi, 200.0))


def poor(s, i, layer):
    """Whether the bars of a layer of the plate i lie in poor bond conditions (Fig. 8.2): the bars more than 250 mm above the bottom of the
    concrete – the upper ones of slabs, the horizontal ones of walls."""
    k = int(np.nonzero(s.pl == s.ids.index(i))[0][0])
    up = float(s.R[k, 2, 2])
    if abs(up) < 0.3:
        return abs(float((s.bx if layer[0] == "x" else s.by)[k, 2])) < math.sin(math.radians(45))
    j = ("xb", "yb", "xt", "yt").index(layer)
    return (layer[1] == "t") == (up > 0) and float(s.sec[k, 0] - s.sec[k, 3 + j]) > 0.25


def bars_of(s, i, layer, fi, sp):
    """lengths() of the bars fi co sp [mm] of a layer of the plate i, with fbd and the conditions."""
    d, p = s.pd[i], s.pd[i]["p"]
    c = p["cb" if layer[1] == "b" else "ct"]
    if layer[0] != p["outer"]:
        c += p["fb" if layer[1] == "b" else "ft"]
    bad = poor(s, i, layer)
    f = bond(d["fck"], d["fctm"], bad, fi)
    return dict(lengths(f, p["fyk"], fi, c, sp, p["lap"]), fbd=f, poor=bad, fi=fi, s=sp, layer=layer)


def table(s):
    """The anchorage and the laps of all the bars: [(plates, lengths)], equal ones together."""
    from kayenn_rc import LAYERS
    out = {}
    for k, i in enumerate(s.ids):
        at = np.nonzero(s.pl == k)[0]
        for j, lay in enumerate(LAYERS):
            got = {(b["fi"], b["s"]) for b in s.m["rc"]["bars"] if i in b["on"] and b["dir"] + b["side"] == lay}
            own = s.user["n"][at, j] > 0
            e = at[~s.only[at] & (~own | (s.short[at, j] > 0)) & (s.need[at, j] > 0)]
            if len(e):
                got.add((float(s.pd[i]["p"]["fb" if lay[1] == "b" else "ft"]), None))
            for fi, sp in sorted(got, key=lambda q: (q[0], q[1] or 0)):
                calc = sp is None
                if calc:
                    sp = math.pi * fi ** 2 / 4 / float(s.need[e, j].max() * 1e6) * 1000
                q = dict(bars_of(s, i, lay, fi, sp), calc=calc)
                key = (lay, fi, calc or sp, q["poor"], round(q["bd"]), round(q["hook"]), round(q["lap"]))
                out.setdefault(key, ([], q))[0].append(i)
    order = {x: n for n, x in enumerate(LAYERS)}
    return [out[k] for k in sorted(out, key=lambda k: (order[k[0]], k[1], str(k[2]), k[3:]))]


def crossings(Q, H):
    """From the points Q (n×2) along ± the first axis to the outline H: (the distance forwards, backwards), inf – none."""
    f, b = np.full(len(Q), np.inf), np.full(len(Q), np.inf)
    for p, q in zip(H, np.roll(H, -1, axis=0)):
        g = np.nonzero((p[1] > Q[:, 1]) != (q[1] > Q[:, 1]))[0]
        if len(g):
            t = (q[0] - p[0]) * (Q[g, 1] - p[1]) / (q[1] - p[1]) + p[0] - Q[g, 0]
            f[g] = np.where(t >= 0, np.minimum(f[g], t), f[g])
            b[g] = np.where(t <= 0, np.minimum(b[g], -t), b[g])
    return f, b


HOOKS = ("90", "180", "none")


def hook_height(kind, fi):
    """The height [mm] a hook of the bar fi takes in the thickness: the mandrel of Table 8.1N, a tail of 5φ (Fig. 8.1)."""
    m = (4 if fi <= 16 else 7) * fi
    return {"90": 6 * fi + m / 2, "180": m + 2 * fi, "none": 0.0}[kind]


def edges(s):
    """The edges of the slabs and of their openings along the bars: for x and y – [forwards, backwards] of (the distance of every element to the edge [m],
    half the thickness of the wall or the beam standing there, whether something is joined there). Cached."""
    if getattr(s, "_edges", None) is not None:
        return s._edges
    fe, normal = s.fe, s.geo[0][:, 2]
    by = {}
    for k, h in enumerate(fe.shells):
        c = [int(q) for q in h["n"]]
        for a, b in zip(c, c[1:] + c[:1]):
            by.setdefault((min(a, b), max(a, b)), []).append(k)
    bars = {}
    for b in fe.beams:
        a, c = (int(q) for q in b.get("mn", b["n"]))
        d = b["p"]
        bars[min(a, c), max(a, c)] = 0.5 * math.sqrt(float(d["A"])) if d.get("A") else 0.0
    held = lambda q: q in fe.fix or q in fe.spring
    n = len(s.el)
    out = {d: [(np.full(n, np.inf), np.zeros(n), np.zeros(n, bool)) for _ in "+-"] for d in "xy"}
    mine = {int(e): j for j, e in enumerate(s.el)}
    for ids, el in s.groups():
        nr = s.R[el[0], 2]
        L = []
        plane = {int(e) for e in s.el[el]}
        for e in list(plane):                            # (with the neighbours that are not designed)
            c = [int(q) for q in fe.shells[e]["n"]]
            for a, b in zip(c, c[1:] + c[:1]):
                K = by[min(a, b), max(a, b)]
                if sum(abs(normal[k] @ nr) > 0.9999 for k in K) == 1:
                    t = max([float(fe.shells[k]["p"]["t"]) / 2 for k in K if abs(normal[k] @ nr) < 0.8] + [bars.get((min(a, b), max(a, b)), 0.0)])
                    L.append((a, b, t, t > 0 or held(a) and held(b)))
        if not L:
            continue
        A, B = (fe.X[[q[j] for q in L]] for j in (0, 1))
        for i in ids:
            at = np.nonzero(s.pl == s.ids.index(i))[0]
            Q, a_, b_ = s.flat(i, s.C[at]), s.flat(i, A), s.flat(i, B)
            for d in "xy":
                if d == "y":
                    Q, a_, b_ = Q[:, ::-1], a_[:, ::-1], b_[:, ::-1]
                for p, q, (_, _, t, on) in zip(a_, b_, L):
                    g = np.nonzero((p[1] > Q[:, 1]) != (q[1] > Q[:, 1]))[0]
                    if not len(g):
                        continue
                    v = (q[0] - p[0]) * (Q[g, 1] - p[1]) / (q[1] - p[1]) + p[0] - Q[g, 0]
                    for sg, (x, w, j) in zip((1, -1), out[d]):
                        z = g[(v * sg >= 0) & (v * sg < x[at[g]])]
                        x[at[z]], w[at[z]], j[at[z]] = np.abs(v[np.isin(g, z)]), t, on
    s._edges = out
    return out


def at_edges(s, i, layer, fi, sp):
    """The part of the force that bars fi co sp of a layer of the plate i carry near its edges (8.4.4, 9.2.1.3(3)), and where that edge
    is supported, for the elements of the plate. The vertical and horizontal bars of walls go on at the joined edges (starter bars); the upper bars of slabs
    with hooks of 90° go down into the wall or the beam at the edge."""
    p, q = s.pd[i]["p"], bars_of(s, i, layer, fi, sp)
    at = np.nonzero(s.pl == s.ids.index(i))[0]
    bd = q["bd" if p["hook"] == "none" else "hook"] / 1000
    up = float(s.R[at[0], 2, 2])
    wall, top = abs(up) < 0.3, (layer[1] == "t") == (up > 0)
    f, sup = np.ones(len(at)), np.zeros(len(at), bool)
    for x, w, on in edges(s)[layer[0]]:
        x, w, on = x[at], w[at], on[at]
        go = on & (wall or (p["hook"] == "90" and top and w > 0))
        c = p["cb" if layer[1] == "b" else "ct"] / 1000
        v = np.where(go, 1.0, np.clip((x + w - c) / bd, 0, 1))
        f = np.minimum(f, v)
        sup |= (v < 1) & on
    return at, f, sup


def on_mesh(s, P):
    """The elements (indices of s.el) at the points P, −1 – beside the designed plates."""
    import kayenn_fem as K
    from scipy.spatial import cKDTree
    if getattr(s, "_quad", None) is None:
        s._quad = np.array([[*map(int, s.fe.shells[e]["n"]), 0xFFFFFFFF][:4] for e in s.el], np.int64)
        s._tree = cKDTree(s.C)
    nd, _ = K._kayenn_mesh().point_load(K._b(s.fe.X), K._b(s._quad, np.uint32), K._b(P), 0.02)
    return np.where(np.frombuffer(nd, np.uint32).reshape(-1, 4)[:, 0] == 0xFFFFFFFF, -1, s._tree.query(P)[1])


def ends(s, bars, need):
    """What the bars of the user laid in an area carry near their ends (9.2.1.3(3): the force grows linearly on lbd): per bar None – all of it, else
    dict(f – the part of every element, x – the distance to the nearer cut end, bd [m]).
    An end is not cut: at the edge of the slab (at_edges), where other bars of the user begin or where only the calculated bars go on (a lap)."""
    from kayenn_rc import LAYERS
    cov = [s.covered(b) for b in bars]
    lay = [LAYERS.index(b["dir"] + b["side"]) for b in bars]
    out = []
    for n, b in enumerate(bars):
        if not b.get("p") or not cov[n].any():
            out.append(None)
            continue
        same = [m for m in range(len(bars)) if m != n and lay[m] == lay[n]]
        x, bd = np.full(len(s.el), np.inf), np.ones(len(s.el))
        for i in b["on"]:
            if i not in s.ids:
                continue
            at = np.nonzero(cov[n] & (s.pl == s.ids.index(i)))[0]
            if not len(at):
                continue
            bd[at] = bars_of(s, i, LAYERS[lay[n]], b["fi"], b["s"])["bd"] / 1000
            Q, H = s.flat(i, s.C[at]), s.flat(i, b["p"])
            v = s.bx[at] if b["dir"] == "x" else s.by[at]
            if b["dir"] == "y":
                Q, H = Q[:, ::-1], H[:, ::-1]
            for t, sg in zip(crossings(Q, H), (1.0, -1.0)):
                g = np.nonzero(np.isfinite(t))[0]
                if not len(g):
                    continue
                far = on_mesh(s, s.C[at[g]] + sg * (t[g, None] + 0.05) * v[g])
                near = on_mesh(s, s.C[at[g]] + sg * np.maximum(t[g, None] - 0.05, 0) * v[g])
                near = np.where(near < 0, at[g], near)
                some, new = np.zeros(len(g), bool), np.zeros(len(g), bool)
                for m in same:
                    some |= cov[m][far]
                    new |= cov[m][far] & ~cov[m][near]
                cut = (far >= 0) & ~new & (some | (need[far, lay[n]] <= 1e-9) | s.only[far])
                x[at[g[cut]]] = np.minimum(x[at[g[cut]]], t[g[cut]])
        out.append(dict(f=np.minimum(x / bd, 1.0), x=x, bd=bd) if np.isfinite(x).any() else None)
    return out


# ------------------------------------------------------------------------------------------------ the fire
FIRE = (0, 30, 60, 90, 120, 180, 240)
# (the least thickness, the axis distance) [mm] for REI 30 … 240
ONE = ((60, 10), (80, 20), (100, 30), (120, 40), (150, 55), (175, 65))        # Table 5.8, column 3
TWO = ((60, 10), (80, 10), (100, 15), (120, 20), (150, 30), (175, 40))        # column 4: ly/lx ≤ 1.5; continuous slabs (5.7.3(1))
LONG = ((60, 10), (80, 15), (100, 20), (120, 25), (150, 40), (175, 50))       # column 5: 1.5 < ly/lx ≤ 2
FLAT = ((150, 10), (180, 15), (200, 25), (200, 35), (200, 45), (200, 50))     # Table 5.9
# Table 5.4: µfi = 0.35 heated from one side, from two sides; µfi = 0.7 so
WALLS = (((100, 10), (110, 10), (120, 20), (150, 25), (180, 40), (230, 55)), ((120, 10), (120, 10), (140, 10), (160, 25), (200, 45), (250, 55)),
         ((120, 10), (130, 10), (140, 25), (160, 35), (210, 50), (270, 60)), ((120, 10), (140, 10), (170, 25), (220, 35), (270, 55), (350, 60)))
SLABS = {"one": ONE, "two": TWO, "long": LONG, "cont": TWO, "flat": FLAT}
KINDS = ("auto", "one", "two", "long", "cont", "flat")


def strong(fck):
    """k of high strength concrete (6.4.2.1(3)): 1 up to C50/60, 1.1 to C60/75, 1.3 to C80/95; None – the tables do not apply."""
    return 1.0 if fck <= 50 else 1.1 if fck <= 60 else 1.3 if fck <= 80 else None


def flat_slabs(s):
    """The plates of the slabs standing on columns without beams."""
    import kayenn_punch as P
    return {i for q in P.places(s) if (q["col"] or q["sup"]) and not q["ribs"] and not q["arms"] and q["why"] is None for i in q["g"]["ids"]}


def required(d, p, kind, wall, both):
    """(the least thickness, the least axis distance) [mm]; None – no table."""
    n, k = FIRE.index(int(p["fire"])) - 1, strong(d["fck"])
    if k is None:
        return None
    if wall:
        lo, hi = WALLS[1 if both else 0][n], WALLS[3 if both else 2][n]
        t = min(max((p["mufi"] - 0.35) / 0.35, 0.0), 1.0)
        h, a = (x + (y - x) * t for x, y in zip(lo, hi))
    else:
        h, a = SLABS[kind][n]
        if p["redis"] < 0.85 - 1e-9:                     # (5.7.3(2), 5.7.4(1): a redistribution above 15 %)
            a = max(a, ONE[n][1])
    return h + (2 if both else 1) * (k - 1) * a, k * a


def fire(s):
    """The fire resistance of the designed plates with the bars taken: arrays over s.el – use (the larger of required / given), a, areq, h, hreq [mm] (nan –
    not checked); kind {plate: the table}, slim – walls higher than 40 thicknesses; none – the plates of concrete without a table. None – no class is asked."""
    if not any(s.pd[i]["p"]["fire"] for i in s.ids):
        return None
    n = len(s.el)
    o = {k: np.full(n, np.nan) for k in ("use", "a", "areq", "h", "hreq")}
    o.update(kind={}, none=[], slim=np.zeros(n, bool))
    sec = s.sections(s.user["fi"])
    flat = None
    for k, i in enumerate(s.ids):
        d, p = s.pd[i], s.pd[i]["p"]
        if not p["fire"]:
            continue
        at = np.nonzero(s.pl == k)[0]
        wall = bool(sec[at[0], 21])
        both = wall and p["fside"] == "both"
        kind = p["fkind"]
        if not wall and kind == "auto":
            flat = flat_slabs(s) if flat is None else flat
            kind = "flat" if i in flat else "one"
        o["kind"][i] = "both" if both else "side" if wall else kind
        r = required(d, p, kind, wall, both)
        if r is None:
            o["none"].append(i)
            continue
        if wall:                                         # the vertical bars of both faces
            j = 0 if sec[at[0], 21] == 1 else 1
            a = np.minimum(sec[at, 3 + j], sec[at, 5 + j])
            w = s.walls
            ok = np.isin(at, w.at) & (w.kind[at] < 2)
            o["slim"][at[ok]] = w.lw[at[ok]] > 40 * d["h"]
        else:                                            # the lower bars
            j = 3 if s.R[at[0], 2, 2] > 0 else 5
            a = np.minimum(sec[at, j], sec[at, j + 1])
        o["a"][at], o["h"][at], o["hreq"][at], o["areq"][at] = a * 1000, d["h"] * 1000, *r
        o["use"][at] = np.maximum(r[0] / (d["h"] * 1000), r[1] / (a * 1000))
    return o
