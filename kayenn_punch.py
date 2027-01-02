"""KAYENN – punching of concrete slabs by PN-EN 1992-1-1:2008, 6.4 and 9.4.3 (with AC:2010 – vRd,max = 0.4·ν·fcd, and A1:2014 – kmax = 1.5).
The places are found by the program: the columns that meet a designed slab, the point supports under it, the ends and corners of walls, the
concentrated loads; columns standing so close that their perimeters meet are checked together, too. The force of a column or a support is what
it gives to the slab at its node, so a column going through hands over only the difference of its axial forces. At a wall and at a column with
beams the force is the shear of the slab itself along the control perimeter – the wall beyond the end and the beams carry the rest. No Qt.

The control perimeters are made as in Fig. 6.13–6.15: the loaded area (its convex outline), near free edges drawn out to them, is offset by
the distance a and cut by the outline of the slab; the shortest of the possible perimeters counts; the parts behind openings go away."""
import itertools
import math

import numpy as np

import kayenn_fem as K
import kayenn_rcshear

KMAX, K1, SMAX = 1.5, 0.1, 0.2                           # A1:2014; 6.4.4(1); σcp ≤ 0.2 fcd (6.2.2(1))
BETA = {"in": 1.15, "edge": 1.4, "corner": 1.5,          # Fig. 6.21N
        "wend": 1.35, "wcor": 1.2}                       # the ends and corners of walls – DIN EN 1992-1-1/NA (the Polish annex gives none)
METHODS = ("calc", "code")
POS = {"in": "wewnętrzny", "edge": "krawędziowy", "corner": "narożny", "wend": "koniec ściany", "wcor": "naroże ściany"}
SECTOR = math.pi / 8                                     # four sectors in a quarter (DAfStb Heft 600)
BLUNT = math.radians(200)                                # a wall turning less than by 20° has no corner
MANY = 4                                                 # columns standing close checked together at most
SAME = 0.02                                              # the user's size of a place is found within [m]


# ------------------------------------------------------------------------------------------------ plane geometry
def hull(P):
    """The convex outline (counter-clockwise) of points n×2."""
    P = sorted(set(map(tuple, np.round(np.asarray(P, float), 9))))
    if len(P) < 3:
        return np.array(P)

    def half(Q):
        out = []
        for p in Q:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 1e-12:
                out.pop()
            out.append(p)
        return out[:-1]
    return np.array(half(P) + half(P[::-1]))


def offset(H, a, ds):
    """The line at the distance a round a convex outline: the pieces (their middles n×2, lengths)."""
    H = np.asarray(H, float)
    M, L = [], []
    n = len(H)
    for i in range(n):
        p, q, r = H[i], H[(i + 1) % n], H[(i + 2) % n]
        t, u = (q - p) / np.linalg.norm(q - p), (r - q) / np.linalg.norm(r - q)
        m = np.array([t[1], -t[0]])
        l = float(np.linalg.norm(q - p))
        k = max(int(math.ceil(l / ds)), 1)
        M.append(p + m * a + ((np.arange(k) + 0.5) / k)[:, None] * (q - p))
        L.append(np.full(k, l / k))
        if a > 0:
            f0, turn = math.atan2(m[1], m[0]), math.atan2(t[0] * u[1] - t[1] * u[0], t @ u)
            k = max(int(math.ceil(a * turn / ds)), 1)
            f = f0 + (np.arange(k) + 0.5) / k * turn
            M.append(q + a * np.column_stack([np.cos(f), np.sin(f)]))
            L.append(np.full(k, a * turn / k))
    return np.vstack(M), np.concatenate(L)


def within(P, E):
    """Which points n×2 lie inside the closed lines given by their edges k×2×2 (the even–odd rule)."""
    if not len(E):
        return np.ones(len(P), bool)
    a, b = E[:, 0], E[:, 1]
    y = P[:, 1:2]
    c = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        x = (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0]
    return ((c & (P[:, :1] < x)).sum(axis=1) % 2).astype(bool)


def loops(cells):
    """The outlines of joined elements (tuples of nodes): closed lists of nodes."""
    n = {}
    for c in cells:
        for p, q in zip(c, c[1:] + c[:1]):
            k = (min(p, q), max(p, q))
            n[k] = None if k in n else (p, q)
    nxt = {}
    for e in n.values():
        if e is not None:
            nxt.setdefault(e[0], []).append(e[1])
    out = []
    while nxt:
        s = next(iter(nxt))
        L, k = [s], nxt[s].pop()
        if not nxt[s]:
            del nxt[s]
        while k != s and k in nxt:
            L.append(k)
            j = nxt[k].pop()
            if not nxt[k]:
                del nxt[k]
            k = j
        if len(L) > 2:
            out.append(L)
    return out


def straight(P):
    """A closed line without the points lying on its straight parts."""
    P = np.asarray(P, float)
    a, b = P - np.roll(P, 1, axis=0), np.roll(P, -1, axis=0) - P
    c = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) > 1e-6 * np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1)
    return P[c] if c.sum() > 2 else P


def signed(P):
    x, y = P[:, 0], P[:, 1]
    return float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum() / 2)


class Slab:
    """The outline of a slab in its plane: L – the closed lines, E – all their edges, holes – the openings."""

    def __init__(self, L):
        self.L = [straight(P) for P in L]
        self.E = np.vstack([np.stack([P, np.roll(P, -1, axis=0)], axis=1) for P in self.L]) if self.L else np.zeros((0, 2, 2))
        P = max(self.L, key=lambda P: abs(signed(P)), default=None)
        self.outer = np.stack([P, np.roll(P, -1, axis=0)], axis=1) if P is not None else self.E
        self.holes = [P for P in self.L if self._hole(P)]

    def _hole(self, P):
        """Is this line inside another one."""
        a, b = P[0], P[1]
        n = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a) * 1e-5
        m = (a + b) / 2
        others = [Q for Q in self.L if Q is not P]
        E = np.vstack([np.stack([Q, np.roll(Q, -1, axis=0)], axis=1) for Q in others]) if others else np.zeros((0, 2, 2))
        return bool(len(E)) and bool(within((m + n)[None], E)[0])

    def near(self, C, r):
        """The straight free edges nearer to the point C than r: [(a point, the unit normal into the slab, the distance)] – the 4 nearest."""
        out = []
        for a, b in self.E:
            l = np.linalg.norm(b - a)
            t = (b - a) / l
            s = float(np.clip((C - a) @ t, 0, l))
            d = float(np.linalg.norm(a + s * t - C))
            if d > r or l < 0.2 * r:
                continue
            n = np.array([-t[1], t[0]])
            m = (a + b) / 2
            if not within((m + 1e-5 * n)[None], self.E)[0]:
                n = -n
            if any(abs(n @ q[1]) > 0.999 and n @ q[1] > 0 and abs((a - q[0]) @ n) < 1e-6 for q in out):
                continue
            out.append((a, n, d))
        return sorted(out, key=lambda q: q[2])[:4]


class Perimeter:
    """The control perimeter at the distance a round a loaded area H (convex): M, l – its pieces; u – the length; edges – the free edges it
    runs to; pos."""

    def __init__(self, H, a, slab, C, ds, edges=None, cuts=None):
        best, rest = None, None                          # (rest – the perimeters cut by an edge they do not run to)
        E = slab.near(C, float(np.linalg.norm(H - C, axis=1).max()) + 4.5 * a) if edges is None else edges
        for n in range(3) if edges is None else (len(edges),):
            for sub in itertools.combinations(E, n):
                P = [H]
                for p, m, _ in sub:
                    P.append(H - ((H - p) @ m)[:, None] * m)
                if n == 2:
                    (p, m, _), (q, k, _) = sub
                    D = m[0] * k[1] - m[1] * k[0]
                    if abs(D) < 0.17:                    # (two nearly parallel edges – a strip, not a corner)
                        if m @ k > 0:
                            continue
                    else:
                        x = np.array([[k[1], -m[1]], [-k[0], m[0]]]) @ np.array([p @ m, q @ k]) / D
                        P.append(x[None])
                M, l = offset(hull(np.vstack(P)), a, ds)
                on = within(M, slab.E)
                for f0, w in cuts or ():
                    f = np.arctan2(M[:, 1] - C[1], M[:, 0] - C[0])
                    on &= np.abs((f - f0 + math.pi) % (2 * math.pi) - math.pi) > w
                u = float(l[on].sum())
                # (a column flush with an edge: the same length – it stands at the edge)
                if u <= 0:
                    continue
                less = lambda b: b is None or u < b[0] * (1 + (1e-6 if n > len(b[3]) else -1e-6))
                off = ~within(M, slab.outer)
                for p, m, _ in sub:
                    off &= (M - p) @ m > 1e-9
                if off.any():
                    if less(rest):
                        rest = (u, M[on], l[on], sub)
                elif less(best):
                    best = (u, M[on], l[on], sub)
        best = best or rest
        self.a = a
        self.u, self.M, self.l, self.edges = best if best else (0.0, np.zeros((0, 2)), np.zeros(0), ())
        k = len(self.edges)
        self.pos = "in" if k == 0 else "corner" if k == 2 and abs(self.edges[0][1] @ self.edges[1][1]) < 0.985 else "edge"

    def W(self, axis, about):
        """∫|e| dl (6.40) of an eccentricity along the axis."""
        return float((np.abs((self.M - about) @ axis) * self.l).sum())

    def short(self, H, d):
        """The length of the reduced perimeter u1* (Fig. 6.20)."""
        on = np.ones(len(self.M), bool)
        for p, m, _ in self.edges:
            t = (H - p) @ m
            c = t.max() - max(t.min(), 0.0)
            on &= (self.M - p) @ m >= t.max() - min(1.5 * d, 0.5 * c) - 1e-9
        return float(self.l[on].sum())


def nearest(M, P):
    """The points of a convex outline P (counter-clockwise) nearest to the points M; the points of M inside it – themselves."""
    a, b = P, np.roll(P, -1, axis=0)
    t = np.clip(((M[:, None] - a) * (b - a)).sum(-1) / np.maximum(((b - a) ** 2).sum(-1), 1e-18), 0, 1)
    Q = a + t[..., None] * (b - a)
    d = np.linalg.norm(M[:, None] - Q, axis=2)
    k = np.argmin(d, axis=1)
    out = Q[np.arange(len(M)), k]
    into = ((b - a)[None, :, 0] * (M[:, None, 1] - a[:, 1]) - (b - a)[None, :, 1] * (M[:, None, 0] - a[:, 0]) >= 0).all(axis=1)
    return np.where(into[:, None], M, out)


class Round:
    """The perimeter at the distance a round a column and the walls (arms) at a node, without the parts beside the walls farther than their
    limits and without the beams: arms – [(the direction, half of the thickness, the length, the limit)], ribs – [(the direction, half of the
    width)]. N – the outer normals of the pieces."""

    def __init__(self, H, arms, ribs, a, slab, C, ds, cuts=None):
        side = lambda t: np.array([-t[1], t[0]])
        parts = ([H] if H is not None else []) + [np.array([C - w * side(t), C + L * t - w * side(t), C + L * t + w * side(t), C + w * side(t)])
                                                  for t, w, L, _ in arms]
        if len(arms) > 1 and H is None:                  # (the corner itself)
            parts.append(hull(np.vstack([[C + w * side(t), C - w * side(t)] for t, w, _, _ in arms] +
                                        [[C - w * t + v * side(t) * w for v in (-1, 1)] for t, w, _, _ in arms])))
        MM, LL, NN = [], [], []
        for i, P in enumerate(parts):
            M, l = offset(P, a, ds)
            on = within(M, slab.E)
            for j, Q in enumerate(parts):
                if j != i:
                    d = np.linalg.norm(M - nearest(M, Q), axis=1)
                    on &= d >= a - 1e-6 if i < j else d > a + 1e-6
            for t, w, L, lim in arms:
                x = (M - C) @ t
                on &= ~((x > lim) & (np.abs((M - C) @ side(t)) <= w + a + 1e-6))
            for t, w in ribs:
                on &= ~(((M - C) @ t > 0) & (np.abs((M - C) @ side(t)) <= w))
            for f0, w in cuts or ():
                f = np.arctan2(M[:, 1] - C[1], M[:, 0] - C[0])
                on &= np.abs((f - f0 + math.pi) % (2 * math.pi) - math.pi) > w
            MM.append(M[on])
            LL.append(l[on])
            NN.append((M[on] - nearest(M[on], P)) / a)
        self.a, self.M, self.l, self.N = a, np.vstack(MM), np.concatenate(LL), np.vstack(NN)
        self.u = float(self.l.sum())

    def sectors(self):
        """The pieces joined into sectors of about SECTOR of the perimeter: the number of the sector of every piece, how many there are."""
        n, of = 0, np.zeros(len(self.l), int)
        step = np.linalg.norm(np.diff(self.M, axis=0), axis=1) if len(self.M) > 1 else np.zeros(0)
        ends = np.nonzero(step > 1.5 * (self.l[1:] + self.l[:-1]) / 2 + 1e-9)[0] + 1
        for at in np.split(np.arange(len(self.l)), ends):
            x = np.cumsum(self.l[at]) - self.l[at] / 2
            k = max(int(round(self.l[at].sum() / (SECTOR * self.a))), 1)
            of[at] = n + np.minimum((x / self.l[at].sum() * k).astype(int), k - 1)
            n += k
        return of, n


def table_k(r):
    """Table 6.1."""
    return float(np.interp(r, (0.5, 1.0, 2.0, 3.0), (0.45, 0.60, 0.70, 0.80)))


def openings(slab, H, C, d):
    """The sectors taken away by the openings nearer than 6d (Fig. 6.14): [(the direction, half of the angle)]."""
    out = []
    for P in slab.holes:
        Q = np.vstack([p + np.linspace(0, 1, 25)[:, None] * (q - p) for p, q in zip(P, np.roll(P, -1, axis=0))])
        E = [(p, q) for p, q in zip(H, np.roll(H, -1, axis=0))]
        far = min(float(np.min(np.linalg.norm(Q - (p + np.clip((Q - p) @ (q - p) / ((q - p) @ (q - p)), 0, 1)[:, None] * (q - p)), axis=1)))
                  for p, q in E)
        if far > 6 * d:
            continue
        g = P.mean(axis=0) - C
        if np.linalg.norm(g) < 1e-6 or within(C[None], np.stack([P, np.roll(P, -1, axis=0)], axis=1))[0]:
            continue
        r = g / np.linalg.norm(g)
        s = np.array([-r[1], r[0]])
        x, y = (Q - C) @ r, (Q - C) @ s
        l1, l2 = float(np.ptp(x)), float(np.ptp(y))
        if l1 > l2 > 0:                                  # (a long opening pointing at the column – as wide as √(l1·l2))
            y = y.mean() + (y - y.mean()) * math.sqrt(l1 / l2)
        f = np.arctan2(y, x)
        f0 = math.atan2(r[1], r[0])
        out.append((f0 + (f.max() + f.min()) / 2, (f.max() - f.min()) / 2))
    return out


# ------------------------------------------------------------------------------------------------ the resistance [m, MPa, MN]
def resist(d, rho, fck, scp, gc):
    """vRd,c (6.47) [MPa]."""
    k = min(1 + math.sqrt(0.2 / d), 2.0)
    v = np.maximum(0.18 / gc * k * (100 * min(rho, 0.02) * fck) ** (1 / 3), 0.035 * k ** 1.5 * math.sqrt(fck))
    return np.maximum(v + K1 * np.minimum(scp, SMAX * fck / gc), 0.0)


def eccentric(per, H, axes, dims, circ, d, V, Mv, C):
    """β·V by 6.4.3(3)–(5) for many combinations: V > 0, Mv – V·e (n×2) in the plane of the slab; axes, dims – of the loaded area."""
    u = per.u
    if per.pos == "in":
        q = 0.0
        for i in (0, 1):
            W = per.W(axes[i], C)
            q = q + ((0.6 if circ else table_k(dims[i] / dims[1 - i])) * u / W * (Mv @ axes[i])) ** 2
        return V + np.sqrt(q)
    us = max(per.short(H, d), 1e-6)
    g = (per.M * per.l[:, None]).sum(axis=0) / u
    # a column set back from the edge: the simplified (6.44), (6.46) are made for one standing at it – the general (6.39) about the centroid of
    # the perimeter, not less than the constant β of Fig. 6.21N, when it gives less
    free = any(((H - p) @ m).min() > 1e-3 for p, m, _ in per.edges)
    low = BETA[per.pos] * V
    if per.pos == "edge":
        n = per.edges[0][1]
        if len(per.edges) == 2:                          # (a strip between two edges – no side is the inner one)
            n = n if (g - C) @ n >= 0 else -n
        t = np.array([-n[1], n[0]])
        c1, c2 = float(np.ptp(H @ n)), float(np.ptp(H @ t))
        par = (0.6 if circ else table_k(c1 / (2 * c2))) * u / per.W(t, C) * np.abs(Mv @ t)
        inner = V * u / us + par                         # (6.44)
        x = float((g - C) @ n)
        out = V + np.hypot((0.6 if circ else table_k(c1 / c2)) * u / per.W(n, g) * np.abs(Mv @ n - V * x), par)
        ok = Mv @ n >= -1e-9 * V
        if free:
            return np.where(ok, np.minimum(inner, np.maximum(out, low)), np.maximum(out, low))
        return np.where(ok, inner, np.maximum(out, inner))
    inner = V * u / us                                   # (6.46)
    ok = np.ones(len(V), bool)
    for _, n, _ in per.edges:
        ok &= Mv @ n >= -1e-9 * V
    q = 0.0
    for i in (0, 1):
        q = q + ((0.6 if circ else table_k(dims[i] / dims[1 - i])) * u / per.W(axes[i], g) * (Mv - V[:, None] * (g - C)) @ axes[i]) ** 2
    out = V + np.sqrt(q)
    if free:
        return np.where(ok, np.minimum(inner, np.maximum(out, low)), np.maximum(out, low))
    return np.where(ok, inner, np.maximum(out, inner))


def around(per, H, circ, d):
    """u0 (6.4.5(3)) with the part of the loaded area on the slab."""
    full = float(np.linalg.norm(H - np.roll(H, -1, axis=0), axis=1).sum())
    if per.pos == "in":
        return full
    E = per.edges
    part = lambda m, p: float(((H - p) @ m).max() - max(((H - p) @ m).min(), 0.0))
    if per.pos == "edge":
        p, n = E[0][0], E[0][1]
        c1, c2 = part(n, p), float(np.ptp(H @ np.array([-n[1], n[0]])))
        return min(full, c2 + 3 * d, math.pi * c1 if circ else c2 + 2 * c1)
    c = [part(m, p) for p, m, _ in E]
    return min(full, 3 * d, c[0] + c[1])


def stirrups(make, d, vc_u, need, fck, fyk, fw):
    """Vertical stirrups: need – Asw / sr [m]; make(a) – the length of the perimeter at a; vc_u – uout,ef (6.54) [m]; 9.4.3."""
    lo, hi = 2 * d, 2 * d
    while make(hi) < vc_u:
        hi += 2 * d
        if hi > 40 * d:
            return None
    for _ in range(14):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if make(m) < vc_u else (lo, m)
    out = hi
    step = 0.01 if d > 0.12 else 0.005
    down = lambda x: math.floor(x / step + 1e-6) * step
    s0, sr = max(down(0.5 * d), step), max(down(0.75 * d), step)
    n = max(int(math.ceil((out - 1.5 * d - s0) / sr - 1e-6)) + 1, 2)
    A = need * sr
    a1 = math.pi * fw ** 2 / 4
    legs = []
    for i in range(n):
        s = s0 + i * sr
        u = make(s)
        st = min(1.5 * d if s <= 2 * d + 1e-9 else 2 * d, 1.5 * a1 / (0.08 * math.sqrt(fck) / fyk * sr))
        legs.append(max(int(math.ceil(A / a1 - 1e-6)), int(math.ceil(u / st - 1e-6))))
    return dict(out=out, s0=s0, sr=sr, n=n, A=A, legs=legs, fw=fw, last=s0 + (n - 1) * sr)


# ------------------------------------------------------------------------------------------------ the places of a design
def size_of(m, lay):
    """The outline of the section of a bar in its local y, z [m] and whether it is a circle."""
    s = m["els"][lay].get("sec") or {}
    typ = s.get("typ", "prostokąt")
    if typ == "koło":
        return float(s.get("d", 0.3) or 0.3), None, True
    if typ == "prostokąt":
        return float(s.get("b", 0.3) or 0.3), float(s.get("h", 0.5) or 0.5), False
    P = np.vstack([np.asarray(q, float).reshape(-1, 2) for q in K.section_loops(s)])
    b, h = np.ptp(P, axis=0)
    return float(b), float(h), False


def rows_of(s):
    """The names of the combinations of the ultimate states as they stand in s.U."""
    out = {}
    names = [r.name for r in s.res]
    for k, c in enumerate(s.sets["str"]):
        f = [float((c.get("f") or {}).get(n) or 0.0) for n in names] if s.linear else [float(k == j) for j in range(s.U.shape[1])]
        out.setdefault((int(c.get("ls") == "acc"), *f), c["name"])
    return [out.get((int(a), *u), "") for a, u in zip(s.acc, s.U.tolist())]


def height(b, m, lay, n):
    """The height of the section of a bar along the normal n and its width [m]."""
    d1, d2, circ = size_of(m, lay)
    if circ:
        return d1, d1
    y, z = abs(b["R"][1] @ n), abs(b["R"][2] @ n)
    return (d2, d1) if z >= y else (d1, d2)


def walls(s, g, cross, normal, nd):
    """The walls on a slab: {node: [(the direction in the plane of the slab, the thickness, the length to the end of its straight part)]}."""
    fe = s.fe
    nd = set(int(q) for q in nd)
    E = {}
    for q in nd:
        for k in cross[q]:
            if abs(normal[k] @ g["n"]) < 0.8:
                c = fe.shells[k]["n"]
                for a, b in zip(c, c[1:] + c[:1]):
                    if a in nd and b in nd:
                        E[(int(a), int(b))] = E[(int(b), int(a))] = max(float(fe.shells[k]["p"]["t"]), E.get((int(a), int(b)), 0.0))
    go = {}
    for a, b in E:
        go.setdefault(a, []).append(b)
    at = {q: frame(g, fe.X[q])[0] for q in go}
    out = {}
    for a in go:
        for b in go[a]:
            t = (at[b] - at[a]) / np.linalg.norm(at[b] - at[a])
            p, q = a, b
            while np.linalg.norm(at[q] - at[a]) < 20:
                nx = [k for k in go[q] if k != p and (at[k] - at[q]) @ t > 0.94 * np.linalg.norm(at[k] - at[q])]
                if not nx:
                    break
                p, q = q, nx[0]
            out.setdefault(a, []).append((t, E[(a, b)], float(np.linalg.norm(at[q] - at[a]))))
    return out


def free_angle(arms, C, slab, r):
    """The largest angle of the slab at C between neighbouring walls [rad]."""
    f = np.arange(144) * math.pi / 72 + 0.01
    E = slab.outer if within(C[None], slab.outer)[0] else slab.E
    on = within(C + r * np.column_stack([np.cos(f), np.sin(f)]), E)
    if not on.any():
        return 0.0
    w = np.sort([math.atan2(t[1], t[0]) % (2 * math.pi) for t, _, _ in arms])
    lab = np.searchsorted(w, f % (2 * math.pi)) % max(len(w), 1)
    if on.all() and len(w) == 1:
        return 2 * math.pi
    best = run = 0
    for k in range(2 * len(f)):
        i, j = k % len(f), (k - 1) % len(f)
        cut = lab[i] != lab[j] or len(w) == 1 and (f[i] - w[0]) % (2 * math.pi) < math.pi / 72
        run = (0 if cut else run) + 1 if on[i] else 0
        best = max(best, run)
    return min(best, len(f)) * math.pi / 72


def loads(s, g):
    """The concentrated loads on a slab: [dict(p, F – (cases × 6), H – the outline of a load on an area)]; the cases – s.names."""
    low, n = s.low, g["n"]
    at = {c: k for k, c in enumerate(s.names)}
    P = {}
    half = float(s.sec[g["el"], 0].max()) / 2 + 0.05

    def put(p, case, v, H=None, key=None):
        if case not in at or abs((np.asarray(p, float) - g["o"]) @ n) > half:
            return
        k = key or tuple(round(float(c), 3) for c in p)
        q = P.setdefault(k, dict(p=np.asarray(p, float), F=np.zeros((len(at), 6)), H=H))
        q["F"][at[case]] += np.asarray((list(v) + [0.0] * 6)[:6], float)
    pts = {}
    for lay, p in (low.get("geom") or {}).get("points") or ():
        pts.setdefault(lay, []).append(p)
    for lay, L in (low.get("layers") or {}).items():
        if L.get("role") == "obciążenia" and L.get("loads"):
            for p in pts.get(lay, ()):
                for case, v in L["loads"].items():
                    put(p, case, v)
    for k, x in enumerate(low.get("parts") or ()):
        if x["kind"] == "point":
            put(x["p"], x["case"], x["v"])
        elif x["kind"] == "area":
            Q = np.asarray(x["p"], float)
            if np.abs((Q - g["o"]) @ n).max() > half:
                continue
            H = hull(frame(g, Q))
            if len(H) < 3:
                continue
            v = np.asarray((list(x["v"]) + [0.0] * 6)[:3], float)
            w = np.asarray((list(x.get("w") or x["v"]) + [0.0] * 6)[:3], float)
            v = np.where(np.abs(w) > np.abs(v), w, v) * abs(signed(H))
            c = back(g, H.mean(axis=0))
            put(c, x["case"], v, H, tuple(np.round(H, 3).ravel()))
    return [q for q in P.values() if np.abs(q["F"][:, :3] @ n).max() > 1e-6]


def places(s):
    """What presses on the designed slabs: [dict(node, g – the slab, col – its columns, sup, ribs, arms – the walls, load, why – why it is not
    checked)]."""
    if getattr(s, "_places", None) is not None:          # (they do not depend on the bars)
        return s._places
    fe = s.fe
    bars, cross = {}, {}
    for k, b in enumerate(fe.beams):
        for side, q in enumerate(b.get("mn", b["n"])):
            bars.setdefault(int(q), []).append((k, side))
    normal = s.geo[0][:, 2]
    for k, h in enumerate(fe.shells):
        for q in h["n"]:
            cross.setdefault(int(q), []).append(k)
    out = []
    seen = set()
    for ids, el in s.groups():
        n, c0 = s.R[el[0], 2], s.C[el[0]]
        nd = np.unique([q for e in s.el[el] for q in fe.shells[e]["n"]])
        ax = int(np.argmax(np.abs(n)))

        def held(q):
            f, k = fe.fix.get(int(q)), fe.spring.get(int(q))
            return bool(f is not None and f[ax]) or bool(k is not None and k[ax] > 0)
        # the whole flat slab with the plates that are not designed
        todo, cells = [int(e) for e in s.el[el]], set(int(e) for e in s.el[el])
        while todo:
            e = todo.pop()
            for q in fe.shells[e]["n"]:
                for k in cross[int(q)]:
                    if k not in cells and abs(normal[k] @ n) > 0.9999 and abs(n @ (fe.X[fe.shells[k]["n"][0]] - c0)) < 1e-3:
                        cells.add(k)
                        todo.append(k)
        g = dict(ids=ids, el=el, n=n, cells=sorted(cells), o=c0, e=s.R[el[0], :2])
        g["sl"] = sl = _slab(s, g)
        flat = abs(n[2]) > 0.7                           # (the ends of walls – at slabs only)
        W = walls(s, g, cross, normal, nd) if flat else {}
        d0 = 0.85 * float(s.sec[el, 0].min())
        for q in nd:
            q = int(q)
            if q in seen:
                continue
            col = [(k, a) for k, a in bars.get(q, ()) if abs(fe.beams[k]["R"][0] @ n) > 0.7]
            rib = [k for k, _ in bars.get(q, ()) if abs(fe.beams[k]["R"][0] @ n) <= 0.7]
            around_ = {int(j) for e in cross[q] if e in cells for j in fe.shells[e]["n"]} - {q}
            sup = held(q) and not any(held(j) for j in around_)
            arms = W.get(q) or []
            sharp = bool(arms) and free_angle(arms, frame(g, fe.X[q])[0], sl["out"], 2 * d0 + max(t for _, t, _ in arms) / 2) > BLUNT
            if not col and not sup and not sharp:
                continue
            seen.add(q)
            wall = any(abs(normal[e] @ n) < 0.8 for e in cross[q])
            # the beams deeper than the slab; a bar hidden in it – a part of the slab
            t = float(s.sec[el[0], 0])
            deep = []
            for k, a in bars.get(q, ()):
                if k in rib:
                    b = fe.beams[k]
                    h, w = height(b, s.m, str(fe.layer_of_beam[k]), n)
                    if h > 1.05 * t:
                        x = g["e"] @ b["R"][0] * (1 if a == 0 else -1)
                        deep.append((x / np.linalg.norm(x), w / 2))
            out.append(dict(node=q, g=g, col=col, sup=sup, ribs=deep, arms=arms if sharp else [], load=None,
                            why="line" if wall and not sharp else None))
        mine = [frame(g, fe.X[q["node"]])[0] for q in out if q["g"] is g]
        lines = [frame(g, fe.X[q])[0] for q in W]
        for x in loads(s, g):
            c = frame(g, x["p"])[0]
            r = 0.05 if x["H"] is None else 0.0
            near = lambda L, r: any(np.linalg.norm(c - q) <= r for q in L)
            if not within(c[None], sl["out"].E)[0] or near(mine, max(r, 0.05)) or near(lines, max(r, d0)):
                continue                                 # (beside the slab, over a column or a wall – straight into it)
            if x["H"] is not None and np.linalg.norm(x["H"] - np.roll(x["H"], -1, axis=0), axis=1).sum() > 12 * d0:
                continue                                 # (a load on a large area is not a concentrated one)
            out.append(dict(node=None, g=g, col=[], sup=False, ribs=[], arms=[], load=x, why=None))
    s._places = out
    return out


def frame(g, P):
    """Points of the space in the plane of the slab."""
    return (np.asarray(P, float).reshape(-1, 3) - g["o"]) @ g["e"].T


def back(g, P):
    return g["o"] + np.asarray(P, float) @ g["e"]


def kept(g, make):
    """ring(a) – (the points of the perimeter at the distance a in the space, their lengths, the whole length); each made once."""
    got = {}

    def ring(a):
        k = round(float(a), 5)
        if k not in got:
            p = make(k)
            got[k] = back(g, p.M), p.l, float(p.u)
        return got[k]
    return ring


def own(s, p):
    """What the user gave for the place at the point p."""
    for x in s.m["rc"].get("punch") or ():
        if math.dist(x["p"], p) < SAME:
            return x
    return {}


def check(s):
    """The punching of every place of the design s (kayenn_rc.Study) with the bars taken: a list of dict(node, p, kind, pos, state …);
    state: ok, bars – stirrups needed, fail, off, size – the size of the loaded area is missing, line – a wall on both sides, none – no force."""
    fe = s.fe
    L = places(s)
    if not L:
        return []
    names = rows_of(s)
    if s.linear:
        res = s.res
    else:
        res = [K.combine(fe, s.res, c["name"], c.get("f") or {}) for c in s.sets["str"] + s.sets["char"] + s.sets["quasi"]]
    fi = s.sections(s.user["fi"])
    out, held = [], []
    for q in L:
        g, node = q["g"], q["node"]
        X = q["load"]["p"] if q["load"] else fe.X[node]
        u = own(s, X)
        load = q["load"]
        r = dict(node=node, p=np.asarray(X, float).tolist(), n=g["n"], state=q["why"], use=0.0, lines={}, own=u, bars=[str(fe.layer_of_beam[k]) for k, _ in q["col"]],
                 kind="słup" if q["col"] else ("koniec ściany" if len(q["arms"]) == 1 else "naroże ściany") if q["arms"] else ("siła skupiona" if load["H"] is None else "obciążenie pola") if load else "podpora")
        out.append(r)
        if u.get("off"):
            r["state"] = "off"
        if r["state"]:
            continue
        n, sl = g["n"], g["sl"]
        flux = bool(q["arms"] or q["ribs"])
        if flux:                                         # the shear of the slab along the perimeter
            got = []
            for side in (1.0, -1.0):
                a = _area(s, q, g, u, side)
                if a is None and not q["arms"]:
                    r["state"] = "size"
                    break
                z = _flux_side(s, q, g, fi, a, side, res, r)
                if z is not None:
                    got.append(z)
            if r["state"]:
                continue
            if not got:
                r["state"] = "none"
                continue
            best = max(got, key=lambda z: (RANK[z["state"]], z["use"]))
            r.update(best, cmb=names[best["at"]], M=(0.0, 0.0))
            continue
        # the force on the slab at the node and its moment about the node (the end forces of a bar act in its axis)
        if load:
            F, Mg = s.Fc @ load["F"][:, :3], s.Fc @ load["F"][:, 3:]
        else:
            F, Mg = np.zeros((len(res), 3)), np.zeros((len(res), 3))
            for k, a in q["col"]:
                b = fe.beams[k]
                f = np.array([x.beam_end[k, 6 * a:6 * a + 6] for x in res])
                Fk = -f[:, :3] @ b["R"]
                F += Fk
                Mg += np.cross(np.asarray(b["e"], float), Fk) - f[:, 3:] @ b["R"]
            if q["sup"]:
                R = np.array([x.R[node] for x in res])
                F += R[:, :3]
                Mg += R[:, 3:]
            F, Mg = s.U @ F, s.U @ Mg
        V, Mxy = F @ n, Mg @ g["e"].T
        e = np.column_stack([-Mxy[:, 1], Mxy[:, 0]])     # V·e, e – where the force acts from the node
        if np.abs(V).max(initial=0.0) < 1e-6:
            r["state"] = "none"
            continue
        best = None
        for side in (1.0, -1.0):                         # the slab pushed along its normal (tension at the top) and against it
            at = np.nonzero(V * side > 1e-3 * np.abs(V).max())[0]
            if not len(at):
                continue
            area = _area(s, q, g, u, side)
            if area is None:
                r["state"] = "size"
                break
            ec = e - V[:, None] * (area[1] - frame(g, X)[0])
            z = _side(s, sl, g, fi, area, side, V[at] * side, ec[at] * side, at, r)
            z["_"] = (g, area, V, ec)
            if best is None or z["use"] > best["use"]:
                best = z
        if r["state"]:
            continue
        w = best["at"]
        r.update(best, cmb=names[w], M=(float(Mxy[w, 0]), float(Mxy[w, 1])))
        held.append(r)
    done = _together(s, held, out, fi, names)
    s_ = [r for r in out if r["state"] in ("ok", "bars", "fail") and "members" not in r]
    for a, b in itertools.combinations(s_, 2):           # the perimeters of neighbours meet and nobody checked them together
        if abs(a["n"] @ b["n"]) > 0.99 and abs((np.array(a["p"]) - b["p"]) @ a["n"]) < 1e-3:
            if math.dist(a["p"], b["p"]) < a["reach"] + b["reach"] and (id(a), id(b)) not in done and not (a.get("flux") and b.get("flux")):
                a["close"] = b["close"] = True
    for r in out:
        r.pop("_", None)
    return out


RANK = {"ok": 0, "bars": 1, "fail": 2}


def _meet(a, b):
    return a["_"][0] is b["_"][0] and a["side"] == b["side"] and math.dist(a["p"], b["p"]) < a["reach"] + b["reach"]


def _together(s, held, out, fi, names):
    """The common perimeters of places standing close: pairs, and up to MANY of them joined in a chain – the outline round all their loaded
    areas, the sum of the forces. The checks are added to out (members – the places); the pairs checked."""
    near = {i: {j for j in range(len(held)) if j != i and _meet(held[i], held[j])} for i in range(len(held))}
    sets, done = {frozenset((i, j)) for i in near for j in near[i]}, set()
    left = set(near)
    while left:
        got, todo = set(), [min(left)]
        while todo:
            i = todo.pop()
            if i not in got:
                got.add(i)
                todo += near[i]
        left -= got
        if 2 < len(got) <= MANY:
            sets.add(frozenset(got))
    found = {}
    for S in sorted(sets, key=lambda S: (len(S), sorted(S))):
        P = [held[i] for i in sorted(S)]
        g, side = P[0]["_"][0], P[0]["side"]
        for a, b in itertools.combinations(P, 2):
            done |= {(id(a), id(b)), (id(b), id(a))}
        H = hull(np.vstack([r["_"][1][0] for r in P]))
        C = np.mean([r["_"][1][1] for r in P], axis=0)
        d = (P[0]["_"][1][1] - P[-1]["_"][1][1])
        ax = d / np.linalg.norm(d)
        ax = np.array([ax, [-ax[1], ax[0]]])
        V = sum(r["_"][2] for r in P)
        e = sum(r["_"][3] + r["_"][2][:, None] * (r["_"][1][1] - C) for r in P)
        at = np.nonzero(V * side > 1e-3 * np.abs(V).max(initial=0.0))[0]
        if not len(at):
            continue
        p = back(g, C)
        i = min(range(len(P)), key=lambda i: math.dist(P[i]["p"], p))
        if math.dist(P[i]["p"], p) < 0.1:                # (over a column of the group – beside it, a place of its own)
            p = (np.asarray(P[i]["p"]) + P[0 if i else 1]["p"]) / 2
        u = own(s, p)
        r = dict(node=None, p=p.tolist(), n=g["n"], kind="wspólny obwód", state=None, use=0.0, lines={}, own=u, bars=[], members=[r["p"] for r in P])
        if u.get("off"):
            r["state"] = "off"
        else:
            z = _side(s, g["sl"], g, fi, (H, C, ax, (float(np.ptp(H @ ax[0])), float(np.ptp(H @ ax[1]))), False), side, V[at] * side, e[at] * side, at, r, heads=False)   # (their faces – checked one by one)
            r.update(z, cmb=names[z["at"]], M=(0.0, 0.0))
        found[S] = r
    # of the checks sharing a place – the worst one (a chain has its pairs in it)
    for S, r in found.items():
        if r["state"] == "off" or not any(T != S and T & S and (RANK.get(q["state"], -1), q["use"]) > (RANK[r["state"]], r["use"]) for T, q in found.items()):
            out.append(r)
    return done


def _slab(s, g):
    cells = [tuple(int(k) for k in s.fe.shells[e]["n"]) for e in g["cells"]]
    XY = frame(g, s.fe.X)
    # (every element turned the same way round)
    turn = [c if signed(XY[list(c)]) > 0 else c[::-1] for c in cells]
    t = np.array([s.fe.shells[e]["p"]["t"] for e in g["cells"]])
    return dict(out=Slab([XY[c] for c in loops(turn)]), XY=XY, turn=turn, t=t, mid=np.array([XY[list(c)].mean(axis=0) for c in turn]))


def _shear(s, g, res, M, N):
    """The shear of the slab out of the perimeter [kN/m] at the points M with the outer normals N, for every row of s.U; + a push along the
    normal of the slab."""
    from scipy.spatial import cKDTree
    if "tree" not in g:
        g["tree"] = cKDTree(g["sl"]["mid"])
        g["ax"] = s.geo[0][g["cells"], :2] @ g["e"].T
        g["q"] = kayenn_rcshear.shears(s, res)[:, g["cells"]]
        g["ns"] = s.geo[0][g["cells"], 2] @ g["n"]
    k = g["tree"].query(M)[1]
    q = np.einsum("npa,pab,pb->np", g["q"][:, k], g["ax"][k], N) * np.sign(g["ns"][k])
    return -(s.U @ q)


def _flux_side(s, q, g, fi, area, side, res, r):
    """The check at the end or corner of a wall, at a column with beams: V – the shear of the slab along the perimeter, β – from the largest
    of its sectors or constant."""
    sl = g["sl"]
    C0 = frame(g, s.fe.X[q["node"]])[0]
    H, C = (None, C0) if area is None else area[:2]
    mine = np.nonzero(np.isin(s.el, g["cells"]))[0]
    XY = frame(g, s.C[mine])
    lay = (2, 3) if side > 0 else (0, 1)
    pick = mine[int(np.argmin(np.linalg.norm(XY - C, axis=1)))]
    d_ = s.pd[s.ids[s.pl[pick]]]
    h = s.sec[pick, 0]
    dd = [h - fi[pick, 3 + k] for k in lay]
    d = float(sum(dd) / 2)
    ds = d / 40
    if q["arms"]:
        pos, circ = "wend" if len(q["arms"]) == 1 else "wcor", False
        reach = lambda t: 0.0 if H is None else float(((H - C0) @ t).max())
        arms = [(t, w / 2, max(L, reach(t)), reach(t) + min(1.5 * d, max(L - reach(t), 0.0) / 2)) for t, w, L in q["arms"]]
        P = np.vstack([[C0 + x * t + y * w * np.array([-t[1], t[0]]) for x in (0, l) for y in (-1, 1)] for t, w, _, l in arms] + ([] if H is None else [H]))
        P = hull(P)
        dims = (2 * arms[0][1], arms[0][3])
        cuts = openings(sl["out"], P, C0, d)
        make = lambda a, ds=ds: Round(H, arms, q["ribs"], a, sl["out"], C0, ds, cuts)
        per = make(2 * d)
        size = float(np.linalg.norm(P - C0, axis=1).max())
    else:
        P, dims, circ = H, area[3], area[4]
        cuts = openings(sl["out"], P, C, d)
        base = Perimeter(P, 2 * d, sl["out"], C, ds, cuts=cuts)
        pos = base.pos

        def make(a, ds=ds):
            p = Round(P, [], [], a, sl["out"], C, ds, cuts)
            b = Perimeter(P, a, sl["out"], C, ds, edges=base.edges, cuts=cuts)
            M = b.M
            on = np.ones(len(M), bool)
            for t, w in q["ribs"]:
                on &= ~(((M - C0) @ t > 0) & (np.abs((M - C0) @ np.array([-t[1], t[0]])) <= w))
            near = nearest(M, hull(np.vstack([P] + [P - ((P - e[0]) @ e[1])[:, None] * e[1] for e in base.edges])))
            v = M - near
            p.M, p.l, p.N = M[on], b.l[on], (v / np.maximum(np.linalg.norm(v, axis=1), 1e-12)[:, None])[on]
            p.u = float(p.l.sum())
            return p
        per = make(2 * d)
    if per.u <= 0:
        return None
    v = _shear(s, g, res, per.M, per.N) * side
    V = v @ per.l
    of, n = per.sectors()
    len_ = np.bincount(of, per.l, n)
    ok = len_ > 0
    S = np.stack([np.bincount(of, x * per.l, n) for x in v])[:, ok] / len_[ok]
    at = np.nonzero(V > 1e-3 * max(np.abs(V).max(), 1e-9))[0]
    if not len(at) or np.abs(V).max() < 1e-6:
        return None
    how = r["own"].get("beta") or d_["p"].get("pbeta", "calc")
    bV = np.maximum(S[at].max(axis=1) * per.u, V[at]) if how == "calc" else V[at] * (BETA[pos] if isinstance(how, str) else float(how))
    face = make(1e-3)
    full = float(np.linalg.norm(P - np.roll(P, -1, axis=0), axis=1).sum())
    u0 = face.u if q["arms"] or face.u > 0.2 * full else math.inf         # (beams round the whole column – nothing left at its face)
    t = np.abs(XY - C)
    w = np.linalg.norm(P - C, axis=1).max() + 3 * d
    ring = lambda a: make(a, 2 * ds).u
    z = _verdict(s, g, fi, mine, (t <= w).all(axis=1), pick, lay, side, at, V[at], bV, u0, per.u, ring)
    cell = float(np.sqrt(np.median(s.areas()[mine][t.max(axis=1) <= w])) if (t.max(axis=1) <= w).any() else 0.0)
    z.update(pos=pos, dims=tuple(dims), circ=circ, head=False, cut=bool(cuts), reach=float(np.linalg.norm(per.M - C, axis=1).max()), only0=False, flux=True,
             coarse=cell > 2.2 * d)
    z["lines"] = dict(area=back(g, P), u1=back(g, per.M), u1l=per.l)
    if z["stir"]:
        o = make(z["stir"]["out"])
        z["lines"].update(out=back(g, o.M), outl=o.l)
        z["ring"] = kept(g, lambda a: make(a, 2 * ds))
    return z


def _verdict(s, g, fi, mine, reg, pick, lay, side, at, V, bV, u0, u1, ring, only0=False):
    """The stresses against the resistances for the combinations at (V, β·V [kN]): reg – the elements (of mine) with the bars that count,
    pick – the element of the place, ring(a) – the length of the perimeter at the distance a."""
    d_ = s.pd[s.ids[s.pl[pick]]]
    h, fck, fyk = s.sec[pick, 0], d_["fck"], d_["p"]["fyk"]
    dd = [h - fi[pick, 3 + k] for k in lay]
    d = float(sum(dd) / 2)
    reg = np.nonzero(reg & (np.abs(s.sec[mine, 0] - h) < 1e-6))[0]
    reg = mine[reg] if len(reg) else np.array([pick])
    A = s.areas()[reg]
    rho = [float((s.eff[reg, k] * A).sum() / A.sum()) / x for k, x in zip(lay, dd)]
    rl = min(math.sqrt(rho[0] * rho[1]), 0.02)
    N = (s.S[:, reg, 0] + s.S[:, reg, 1]) @ A / A.sum() / 2
    scp = -(s.U[at] @ N) / h / 1000                      # MPa, + compression
    gc = np.where(s.acc[at] > 0, 1.2, 1.4)
    vmax = 0.4 * 0.6 * (1 - fck / 250) * fck / gc
    vc = np.array([resist(d, rl, fck, x, y) for x, y in zip(scp, gc)])
    v0, v1 = bV / u0 / d / 1000, bV / u1 / d / 1000
    x0, x1 = v0 / vmax, np.zeros(len(V)) if only0 else v1 / np.maximum(vc, 1e-9)
    k = int(np.argmax(np.maximum(x0, x1)))
    z = dict(at=int(at[k]), V=float(V[k]), beta=float(bV[k] / V[k]), u0=u0, u1=u1, d=d, h=h, rho=rl, v0=float(v0[k]), vmax=float(vmax[k]), v1=float(v1[k]),
             vc=float(vc[k]), scp=float(scp[k]), use0=float(x0.max()), use1=float(x1.max()), side=side, stir=None, thin=False)
    z["use"] = max(z["use0"], z["use1"])
    z["state"] = "ok"
    if z["use0"] > 1 + 1e-9 or z["use1"] > KMAX + 1e-9:
        z["state"] = "fail"
        z["hmin"] = _thickness(h, d, u0, ring, bV, vmax, lambda x: np.array([resist(x, rl * d / x, fck, a, b) for a, b in zip(scp, gc)]), only0)
    elif z["use1"] > 1 + 1e-9:
        z["state"] = "bars"
        z["thin"] = h < 0.2 - 1e-9                       # 9.3.2(1)
        fyw = np.where(s.acc[at] > 0, fyk, np.minimum(250 + 250 * d, fyk / 1.15))
        fyw = np.minimum(fyw, 250 + 250 * d)
        need = float((np.maximum(v1 - 0.75 * vc, 0) * u1 / 1.5 / fyw * (v1 > vc)).max())
        uo = float((bV / 1000 / np.maximum(vc, 1e-9) / d).max())
        z["stir"] = stirrups(ring, d, uo, need, fck, fyk, d_["p"].get("fw", 10.0) / 1000)
        if z["stir"] is None:
            z["state"] = "fail"
        else:
            z["stir"]["uout"] = uo
            z.update(need=need, fck=fck, fyk=fyk, fyw=float(fyw[k]))      # (for the check of what is laid – kayenn_rcstud)
    return z


def _thickness(h, d, u0, ring, bV, vmax, vc, only0):
    """About what thickness of the slab [m] is enough together with the reinforcement for punching – the same forces and bars; None – over twice
    the present one and 0.3 m more."""
    for k in range(1, int((h + 0.3) / 0.01) + 1):
        x = d + 0.01 * k
        if (bV / u0 / x / 1000 <= vmax).all() and (only0 or (bV / ring(2 * x) / x / 1000 <= KMAX * vc(x)).all()):
            return max(math.ceil((h + 0.01 * k) * 100 - 1e-6) / 100, 0.2)
    return None


def _area(s, q, g, u, side):
    """The loaded area: (the outline, its middle, the axes, the dimensions, a circle); None – the size is not known."""
    fe = s.fe
    C = frame(g, q["load"]["p"] if q["load"] else fe.X[q["node"]])[0]
    ax = np.eye(2)
    dims = None
    circ = False
    if q["col"]:
        # the column that carries: the one on the side the force comes from (−n for a push along n)
        far = lambda k, a: float((fe.X[fe.beams[k].get("mn", fe.beams[k]["n"])[1 - a]] - fe.X[q["node"]]) @ g["n"]) * side
        k, a = min(q["col"], key=lambda x: far(*x))
        b = fe.beams[k]
        C = C + g["e"] @ np.asarray(b["e"], float)
        y = g["e"] @ b["R"][1]
        y = y / np.linalg.norm(y)
        ax = np.array([y, [-y[1], y[0]]])
        d1, d2, circ = size_of(s.m, str(fe.layer_of_beam[k]))
        dims = (d1, d1 if circ else d2)
    if q["load"] and q["load"]["H"] is not None:         # (a load on an area – its own outline)
        H = q["load"]["H"]
        d = np.roll(H, -1, axis=0) - H
        x = d[int(np.argmax(np.linalg.norm(d, axis=1)))]
        x = x / np.linalg.norm(x)
        ax = np.array([x, [-x[1], x[0]]])
        return H, C, ax, (float(np.ptp(H @ ax[0])), float(np.ptp(H @ ax[1]))), False
    if u.get("b"):
        circ = not u.get("h")
        dims = (u["b"], u["b"] if circ else u["h"])
    if dims is None:
        return None
    if circ:
        f = np.arange(48) * math.pi / 24
        rr = dims[0] / 2 * math.sqrt(math.pi / 24 / math.sin(math.pi / 24))     # (the same area as the circle)
        H = C + rr * np.column_stack([np.cos(f), np.sin(f)])
    else:
        H = hull(C + np.array([[x * dims[0] / 2, y * dims[1] / 2] for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]) @ ax)
    return H, C, ax, dims, circ


def _side(s, sl, g, fi, area, side, V, e, at, r, heads=True):
    """The check for the pushes in one direction: V > 0 [kN], e – V·e, e from the middle of the loaded area."""
    H, C, ax, dims, circ = area
    mine = np.nonzero(np.isin(s.el, g["cells"]))[0]
    XY = frame(g, s.C[mine])
    lay = (2, 3) if side > 0 else (0, 1)
    near = mine[int(np.argmin(np.linalg.norm(XY - C, axis=1)))]
    # a head (a thicker part of the slab round the column): both perimeters, else the one round the head
    shapes = [(H, dims, circ, None)]
    h0 = s.sec[near, 0]
    inside = np.nonzero(np.abs(sl["t"] - h0) < 1e-6)[0]
    thin = sl["t"].min()
    if heads and thin < h0 - 1e-6 and len(inside) < len(sl["t"]):
        T = _patch(sl, inside, C)
        if len(T):
            G = hull(sl["XY"][sorted({k for j in T for k in sl["turn"][j]})])
            reach = float(np.linalg.norm(G - C, axis=1).max())
            if reach < 8 * h0 + max(dims):
                shapes.append((G, (float(np.ptp(G @ ax[0])), float(np.ptp(G @ ax[1]))), False, G))
    best = None
    for P, dm, ci, head in shapes:
        if head is None:
            pick = near
        else:                                            # the slab beside the head
            o = np.nonzero(s.sec[mine, 0] < h0 - 1e-6)[0]
            if not len(o):
                continue
            pick = mine[o[int(np.argmin(np.linalg.norm(XY[o] - C, axis=1)))]]
        d_ = s.pd[s.ids[s.pl[pick]]]
        h = s.sec[pick, 0]
        d = float(sum(h - fi[pick, 3 + k] for k in lay) / 2)
        # the bars and the axial stress on the width of the loaded area + 3d on each side
        t = (XY - C) @ ax.T
        w = np.array([np.ptp(P @ ax[0]), np.ptp(P @ ax[1])]) / 2 + 3 * d
        ds = d / 40
        cuts = openings(sl["out"], P, C, d)
        per = Perimeter(P, 2 * d, sl["out"], C, ds, cuts=cuts)
        if per.u <= 0:
            continue
        how = r["own"].get("beta") or d_["p"].get("pbeta", "calc")
        if isinstance(how, str):
            bV = eccentric(per, P, ax, dm, ci, d, V, e, C) if how == "calc" else V * BETA[per.pos]
        else:
            bV = V * float(how)
        outside = head is None and len(shapes) > 1 and not _fits(sl, inside, per)

        def ring(a):
            return Perimeter(P, a, sl["out"], C, ds * 2, cuts=cuts).u
        z = _verdict(s, g, fi, mine, (np.abs(t) <= w).all(axis=1), pick, lay, side, at, V, bV, around(per, P, ci, d) if heads else math.inf, per.u, ring, outside)
        z.update(pos=per.pos, dims=tuple(dm), circ=ci, head=head is not None, cut=bool(cuts), reach=float(np.linalg.norm(per.M - C, axis=1).max()),
                 only0=outside)
        z["lines"] = dict(area=back(g, P), u1=back(g, per.M), u1l=per.l)
        if z["stir"]:
            o = Perimeter(P, z["stir"]["out"], sl["out"], C, ds, cuts=cuts)
            z["lines"].update(out=back(g, o.M), outl=o.l)
            z["ring"] = kept(g, lambda a, P=P, ds=ds, cuts=cuts: Perimeter(P, a, sl["out"], C, ds * 2, cuts=cuts))
        if best is None or (RANK[z["state"]], z["use"]) > (RANK[best["state"]], best["use"]):
            best = z
    if best is None:
        raise K.FemError("nie da się wyznaczyć obwodu kontrolnego przebicia")
    return best


def _patch(sl, inside, C):
    """The elements of one thickness joined with the one at C."""
    if not len(inside):
        return []
    on = {}
    for j in inside:
        for k in sl["turn"][j]:
            on.setdefault(k, []).append(int(j))
    s0 = int(inside[int(np.argmin(np.linalg.norm(sl["mid"][inside] - C, axis=1)))])
    got, todo = {s0}, [s0]
    while todo:
        for k in sl["turn"][todo.pop()]:
            for j in on[k]:
                if j not in got:
                    got.add(j)
                    todo.append(j)
    return sorted(got)


def _fits(sl, inside, per):
    """Does the perimeter run wholly in the thick part."""
    E = Slab([sl["XY"][c] for c in loops([sl["turn"][j] for j in inside])]).E
    return bool(within(per.M, E).all())
