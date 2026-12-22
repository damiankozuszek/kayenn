"""Claddings of a model of the structure (no Qt): surfaces without a material, a thickness and a weight that only catch the loads
[kN/m²] and hand them over to the bars they lie on. They are not meshed: `bar_loads` turns their loads into loads on the bars.

An element with the role "okładziny" (kayenn_model): g "face", p – the contour and the openings, way – 2: every place gives its load
to the nearest bar (a field between four beams – triangles and trapezoids), 1: the load goes along `span` (a vector in the plane) to
the bars met on both sides, as in a simply supported sheet; bars – only these bars take it (none – all bending bars in its plane)."""

import hashlib
import json
import math

import numpy as np

import kayenn_envelope as V
import kayenn_fem as K
import kayenn_model as M

ROLE = "okładziny"
NEAR, FAR = 0.05, 0.35       # the bars taking the load: those nearest to the plane and up to NEAR farther, not beyond FAR [m]
CELLS = 14000                # the cells a cladding is divided into (of at least 0.1 m)


def frame(e):
    """(a point, the normal, h – the horizontal direction in the plane (a level one – X), s – the one up the slope)."""
    c, n, _, _, _ = K._plane(e["p"][0])
    k = int(np.argmax(np.abs(n)))
    n = n if n[k] > 0 else -n
    if n[2] < 0 and abs(n[2]) > 1e-6:
        n = -n
    if abs(n[2]) > 1 - 1e-9:
        h = np.array([1.0, 0.0, 0.0])
        h = h - (h @ n) * n
    else:
        h = np.cross([0.0, 0.0, 1.0], n)
        j = int(np.argmax(np.abs(h) > 0.7 * np.abs(h).max()))
        h = h if h[j] > 0 else -h
    h = h / np.linalg.norm(h)
    s = np.cross(n, h)
    return np.asarray(c, float), n, h, s if s[2] > -1e-9 else -s


def angle(e):
    """The direction of a one-way cladding as an angle [°] in its plane: 0 – level (on a flat roof along X), 90 – up the slope."""
    _, _, h, s = frame(e)
    d = np.asarray(e["span"], float)
    a = math.degrees(math.atan2(float(d @ s), float(d @ h))) % 180.0
    return 0.0 if a > 180 - 1e-6 else round(a, 4) + 0.0


def direction(e, deg):
    _, _, h, s = frame(e)
    a = math.radians(float(deg))
    return [round(float(c), 9) + 0.0 for c in math.cos(a) * h + math.sin(a) * s]


# ------------------------------------------------------------------------------------------------ the bars under a cladding
def _inside(P, loops):
    """Which of the points (n, 2) lie in the contour without its openings."""
    out = np.zeros(len(P), bool)
    x, y = P[:, 0], P[:, 1]
    for lp in loops:
        a, b = lp, np.roll(lp, -1, axis=0)
        for (x0, y0), (x1, y1) in zip(a, b):
            if y0 != y1:
                k = (y0 > y) != (y1 > y)
                out[k] ^= x[k] < (x1 - x0) * (y[k] - y0) / (y1 - y0) + x0
    return out


def _edge_dist(P, loops):
    best = np.full(len(P), np.inf)
    for lp in loops:
        for a, b in zip(lp, np.roll(lp, -1, axis=0)):
            d = b - a
            t = np.clip((P - a) @ d / max(float(d @ d), 1e-30), 0, 1)
            best = np.minimum(best, np.linalg.norm(a + t[:, None] * d - P, axis=1))
    return best


def _candidates(m, e, segs=None):
    """The straight parts of the bars that can take the load: [(bar, from its start [m], a, b – in the axes of the plane)]."""
    c, n, u, v = frame(e)
    E = m["els"]
    only = [i for i in e.get("bars") or () if i in E and E[i].get("role") == "pręty"]
    if segs is None:
        segs = bar_segs(m)
    f = lambda Q: np.stack([(Q - c) @ u, (Q - c) @ v], axis=-1)
    lps = [f(np.asarray(lp, float)) for lp in e["p"]]
    ids, s0, A, B = segs
    if not len(ids):
        return []
    use = np.array([i in only for i in ids]) if only else np.array([E[i].get("praca", "pręt") == "pręt" for i in ids])
    za, zb = np.abs((A - c) @ n), np.abs((B - c) @ n)
    far = np.maximum(za, zb)
    use &= (far <= FAR) & (np.abs((B - A) @ n) <= 0.09 * np.linalg.norm(B - A, axis=1))
    got = []
    for k in np.nonzero(use)[0]:
        a, b = f(A[k]), f(B[k])
        q = a + np.linspace(0, 1, 42)[1:-1, None] * (b - a)
        if np.any(_inside(q, lps)) or np.count_nonzero(_edge_dist(q, lps) < NEAR) > 2:
            got.append((ids[k], float(s0[k]), a, b, far[k]))
    if got:
        lim = min(g[4] for g in got) + NEAR
        got = [g[:4] for g in got if g[4] <= lim]
    return got


def bar_segs(m):
    """The straight parts of all bars: (their numbers, the distance from the start of the bar, both ends)."""
    ids, s0, A, B = [], [], [], []
    for i in M.ids(m):
        e = m["els"][i]
        if e.get("role") == "pręty":
            P, s = M._path(e)
            for a, b, t in zip(P[:-1], P[1:], s):
                if math.dist(a, b) > 1e-6:
                    ids.append(i)
                    s0.append(float(t))
                    A.append(a)
                    B.append(b)
    return ids, np.array(s0), np.asarray(A, float).reshape(-1, 3), np.asarray(B, float).reshape(-1, 3)


def default_span(m, e):
    """The direction of a cladding that becomes one-way: across the bars it has the most of, else along its shorter side."""
    c, n, u, v = frame(e)
    got = _candidates(m, e)
    if got:
        d = np.array([g[3] - g[2] for g in got])
        ln = np.linalg.norm(d, axis=1)
        d /= ln[:, None]
        k = int(np.argmax([(ln * (np.abs(d @ q) > 0.985)).sum() for q in d]))
        d = np.array([-d[k][1], d[k][0]])
    else:
        P = np.asarray(e["p"][0], float)
        s = np.roll(P, -1, axis=0) - P
        k = int(np.argmin(np.linalg.norm(s, axis=1)))
        d = np.array([s[k] @ u, s[k] @ v])
    d = d / np.linalg.norm(d)
    return [round(float(x), 9) + 0.0 for x in d[0] * u + d[1] * v]


# ------------------------------------------------------------------------------------------------ the way of the load to the bars
class Carry:
    """The way of the loads of one cladding: P, A – the centres and the areas of its cells, W – the sparse matrix (pieces of the bars ×
    cells) of the parts of their forces, rows – [(bar, the first piece, the number of pieces, the length of a piece)]."""

    def __init__(self, m, e, got):
        self.c, self.n, self.u, self.v = frame(e)
        self.loops = [self.flat(lp) for lp in e["p"]]
        self.got = got
        self.way = int(e.get("way") or 2)
        area = M.area(e["p"])
        if self.way == 1:
            d = np.asarray(e.get("span") or default_span(m, e), float)
            self.d = np.array([d @ self.u, d @ self.v])
            self.d /= np.linalg.norm(self.d)
        else:                                            # (the cells along the longest side of the contour)
            s = np.roll(self.loops[0], -1, axis=0) - self.loops[0]
            s = s[int(np.argmax(np.linalg.norm(s, axis=1)))]
            self.d = s / np.linalg.norm(s)
        t = np.array([-self.d[1], self.d[0]])
        h = max(0.1, math.sqrt(area / CELLS))
        q = self.loops[0] @ np.column_stack([self.d, t])
        lo, L = q.min(axis=0), np.ptp(q, axis=0)
        N = np.maximum(np.ceil(L / h - 1e-6).astype(int), 4)
        self.h = L / N
        i, j = np.meshgrid(np.arange(N[0]) + 0.5, np.arange(N[1]) + 0.5, indexing="ij")
        C = lo + np.column_stack([i.ravel(), j.ravel()]) * self.h
        k = (np.arange(6) + 0.5) / 6 - 0.5
        self.sub = np.array([(a, b) for a in k for b in k]) * self.h
        self.R = np.column_stack([self.d, t]).T
        S = (C[:, None] + self.sub[None]).reshape(-1, 2) @ self.R
        ok = _inside(S, self.loops).reshape(len(C), -1)
        cov = ok.mean(axis=1)
        use = cov > 0
        S = S.reshape(len(C), -1, 2)[use]
        ok, cov = ok[use], cov[use]
        self.Q = (S * ok[..., None]).sum(axis=1) / ok.sum(axis=1)[:, None]
        self.A = cov * float(np.prod(self.h))
        self.A *= area / self.A.sum()
        self.P = self.space(self.Q)
        self.rows = []
        n0 = 0
        ln = {}
        for b in dict.fromkeys(g[0] for g in self.got):
            x = m["els"][b]
            ln[b] = M.length(x["p"], x.get("c"))
            n = max(int(math.ceil(ln[b] / max(float(self.h.min()), 0.05) - 1e-6)), 1)
            self.rows.append((b, n0, n, ln[b] / n))
            n0 += n
        self.size = n0
        self.W = self.to_bars(self.Q, self.h[0] * self.d, self.h[1] * t) if self.got else None

    def flat(self, P):
        P = np.asarray(P, float).reshape(-1, 3) - self.c
        return np.column_stack([P @ self.u, P @ self.v])

    def space(self, Q):
        return self.c + Q[:, :1] * self.u + Q[:, 1:] * self.v

    @property
    def bars(self):
        """The bars that take some load."""
        r = np.asarray(self.W.sum(axis=1)).ravel() if self.W is not None else np.zeros(0)
        return [b for b, a, n, _ in self.rows if r[a:a + n].any()]

    def to_bars(self, Q, *sides):
        """The matrix (pieces of the bars × points) for forces at the points Q spread over the parallelograms of the sides."""
        from scipy.sparse import coo_matrix
        a, b = np.array([g[2] for g in self.got]), np.array([g[3] for g in self.got])
        e = b - a
        ln = np.linalg.norm(e, axis=1)
        e = e / ln[:, None]
        I, J, X, S = [], [], [], []                      # the part of the bar, the point, the share, the place along it
        rest = np.arange(len(Q))
        if self.way == 1:
            d = self.d
            den = d[0] * e[:, 1] - d[1] * e[:, 0]
            k = np.nonzero(np.abs(den) > 0.1)[0]
            lps = [(x, np.roll(x, -1, axis=0) - x) for x in self.loops]
            ea = np.vstack([x for x, _ in lps])
            eb = np.vstack([y for _, y in lps])
            left = []
            for r in range(0, len(Q), 3000):
                q = np.arange(r, min(r + 3000, len(Q)))
                if not len(k):
                    left.append(q)
                    continue

                def cross(o, g, dn):
                    w = o[None] - Q[q][:, None]
                    with np.errstate(divide="ignore", invalid="ignore"):
                        return (w[..., 0] * g[:, 1] - w[..., 1] * g[:, 0]) / dn, (w[..., 0] * d[1] - w[..., 1] * d[0]) / dn
                t, s = cross(a[k], e[k], den[k])
                t = np.where((s >= -1e-6) & (s <= ln[k] + 1e-6), t, np.nan)
                # the sheet ends at its edge or at an opening
                dn = d[0] * eb[:, 1] - d[1] * eb[:, 0]
                te, se = cross(ea, eb, np.where(np.abs(dn) > 1e-9, dn, np.nan))
                te = np.where((se >= 0) & (se <= 1), te, np.nan)
                up = np.nanmin(np.where(te > 0, te, np.inf), axis=1) + NEAR
                dw = np.nanmax(np.where(te < 0, te, -np.inf), axis=1) - NEAR
                t = np.where((t <= up[:, None]) & (t >= dw[:, None]), t, np.nan)
                tp = np.nanmin(np.where(t >= -1e-9, t, np.inf), axis=1)
                tm = np.nanmax(np.where(t <= 1e-9, t, -np.inf), axis=1)
                hp, hm = np.isfinite(tp), np.isfinite(tm)
                both = hp & hm
                with np.errstate(invalid="ignore", divide="ignore"):
                    wp = np.where(both, np.where(tp - tm > 1e-9, -tm / (tp - tm), 0.5), np.where(hp, 1.0, 0.0))
                wm = np.where(both, 1.0 - wp, np.where(hm, 1.0, 0.0))
                for lim, w in ((tp, wp), (tm, wm)):
                    with np.errstate(invalid="ignore"):
                        hit = np.abs(t - lim[:, None]) < 1e-6
                    num = np.maximum(hit.sum(axis=1), 1)
                    y, z = np.nonzero(hit & (w[:, None] > 0))
                    I.append(k[z])
                    J.append(q[y])
                    X.append(w[y] / num[y])
                    S.append(s[y, z])
                left.append(q[~hp & ~hm])
            rest = np.concatenate(left) if left else rest[:0]
        for r in range(0, len(rest), 3000):              # to the nearest bar
            q = rest[r:r + 3000]
            w = Q[q][:, None] - a[None]
            s = np.clip(np.einsum("pkc,kc->pk", w, e), 0, ln)
            f = np.linalg.norm(w - s[..., None] * e[None], axis=2)
            hit = f < f.min(axis=1)[:, None] + 1e-6
            y, z = np.nonzero(hit)
            I.append(z)
            J.append(q[y])
            X.append(1.0 / hit.sum(axis=1)[y])
            S.append(s[y, z])
        I, J, X, S = (np.concatenate(x) if x else np.zeros(0) for x in (I, J, X, S))
        I, J = I.astype(int), J.astype(int)
        # the length of the bar under the parallelogram
        wide = np.zeros(len(a))
        for g in sides:
            if self.way == 1:
                den = np.abs(self.d[0] * e[:, 1] - self.d[1] * e[:, 0])
                wide += np.abs(self.d[0] * g[1] - self.d[1] * g[0]) / np.maximum(den, 0.1)
            else:
                wide += np.abs(e @ g)
        wide = np.minimum(np.maximum(wide, 1e-3), ln)
        lo = np.clip(S - wide[I] / 2, 0, ln[I] - wide[I])
        run = np.array([g[1] for g in self.got])[I]
        num = {b: k for k, (b, _, _, _) in enumerate(self.rows)}
        r = np.array([num[g[0]] for g in self.got])[I]
        n0, n, ds = (np.array([x[k] for x in self.rows])[r] for k in (1, 2, 3))
        lo = (lo + run) / ds
        hi = lo + wide[I] / ds
        c0 = np.clip(lo.astype(int), 0, n - 1)
        out = [[], [], []]
        for k in range(int(np.max(np.ceil(hi).astype(int) - c0, initial=1))):
            p = c0 + k
            part = (np.minimum(hi, np.where(p >= n - 1, np.inf, p + 1)) - np.maximum(lo, p)) / (hi - lo)
            ok = (p < n) & (part > 1e-12)
            out[0].append((n0 + p)[ok])
            out[1].append(J[ok])
            out[2].append((X * part)[ok])
        return coo_matrix((np.concatenate(out[2]), (np.concatenate(out[0]), np.concatenate(out[1]))), shape=(self.size, len(Q))).tocsr()

    def cover(self, poly):
        """The part of every cell inside the polygon."""
        q = self.flat(poly)
        lo, hi = q.min(axis=0), q.max(axis=0)
        far = np.linalg.norm(self.h)
        out = np.zeros(len(self.Q))
        k = np.nonzero(np.all((self.Q > lo - far) & (self.Q < hi + far), axis=1))[0]
        S = (self.Q[k][:, None] + (self.sub @ self.R)[None]).reshape(-1, 2)
        out[k] = _inside(S, [q]).reshape(len(k), -1).mean(axis=1)
        return out


_KEEP = {}


def carry(m, i, segs=None):
    """Carry of the cladding i (kept until the cladding or the bars under it change)."""
    e = m["els"][i]
    got = _candidates(m, e, segs)
    ln = [M.length(m["els"][g[0]]["p"], m["els"][g[0]].get("c")) for g in got]
    key = hashlib.md5(json.dumps([e["p"], e.get("way"), e.get("span"), ln, [[g[0], g[1], g[2].tolist(), g[3].tolist()] for g in got]]).encode()).digest()
    if key not in _KEEP:
        while len(_KEEP) >= 300:
            _KEEP.pop(next(iter(_KEEP)))
        _KEEP[key] = Carry(m, e, got)
    return _KEEP[key]


def clads(m):
    return [i for i in M.ids(m) if m["els"][i].get("role") == ROLE]


def _forces(m, T, e, x):
    """The forces (n, 3) of a load on a part at the cells of T, or (points, their forces, sides) of a line or a point."""
    kind = x["kind"]
    want = M.part_total(m, x)
    if kind in ("area", "map"):
        if kind == "area":
            P = M.part_poly(e, x)
            k = abs(float(T.n[2])) if x.get("plan") else 1.0
            w = T.cover(P) if x.get("p") is not None else np.ones(len(T.A))
            v = np.asarray(x["v"][:3], float)
            g = M.part_grad(x, P)
            val = np.broadcast_to(v, (len(T.A), 3))
            if g is not None:
                a, d = np.asarray(g[0], float), np.subtract(g[1], g[0])
                val = v + (np.asarray(x["w"], float) - v) * ((T.P - a) @ d / float(d @ d))[:, None]
            F = val * (T.A * w * k)[:, None]
        else:
            o, du, dv = (np.asarray(x[q], float) for q in ("o", "du", "dv"))
            nu, nv = x["n"]
            i = np.clip(((T.P - o) @ du / float(du @ du)).astype(int), 0, nu - 1)
            j = np.clip(((T.P - o) @ dv / float(dv @ dv)).astype(int), 0, nv - 1)
            F = (V.unpack(x["q"])[i + nu * j] * T.A)[:, None] * np.asarray(x["dir"], float)
        got = F.sum(axis=0)
        k = int(np.argmax(np.abs(want)))
        big = float(np.abs(F[:, k]).sum())
        if big > 0 and abs(got[k]) > 0.3 * big and 0.9 < want[k] / got[k] < 1.1:       # (the edges of the area between the cells)
            F = F * (want[k] / got[k])
        return None, F, ()
    P = np.asarray(x["p"], float)
    if len(P) == 1:
        return P, np.asarray(x["v"][:3], float)[None], ()
    v, w = np.asarray(x["v"][:3], float), np.asarray(x.get("w") or x["v"][:3], float)
    return _line(T, P[0], P[1], v, w)


def _line(T, a, b, v, w):
    n = max(int(math.ceil(math.dist(a, b) / float(T.h.min()))), 1)
    t = ((np.arange(n) + 0.5) / n)[:, None]
    return a + t * (b - a), (v + (w - v) * t) * math.dist(a, b) / n, (T.flat(b)[0] - T.flat(a)[0],) if n == 1 else (
        (T.flat(b)[0] - T.flat(a)[0]) / n,)


def bar_loads(m):
    """The loads of the claddings on the bars: ([the parts for kayenn_model.compile_model], {the claddings with a load but without
    bars}, {the references of `loads` taken over})."""
    E = m["els"]
    mine = clads(m)
    if not mine:
        return [], [], set()
    on = {i: [] for i in mine}
    took = set()
    for x in m["loads"]:
        i, s, n = M.parse_ref(x["on"])
        if i in on and any(x["v"][:3]) and not any(x["v"][3:]):
            on[i].append((x["case"], x["on"], x["v"][:3]))
            took.add(x["on"])
    for x in m.get("parts") or ():
        if x["on"] in on:
            on[x["on"]].append((x["case"], None, x))
    segs = None
    acc, lost = {}, []
    for i in mine:
        if not on[i]:
            continue
        if segs is None:
            segs = bar_segs(m)
        e = E[i]
        T = carry(m, i, segs)
        if T.W is None:
            lost.append(i)
            continue
        by = {}
        for case, ref, x in on[i]:
            P, F = None, None
            if ref is None:
                P, F, sides = _forces(m, T, e, x)
            else:
                q = M.ref_geo(m, ref)
                v = np.asarray(x, float)
                if q[0] == "face":
                    F = v * T.A[:, None]
                elif q[0] == "point":
                    P, F, sides = np.asarray([q[1]], float), v[None], ()
                else:
                    P, F, sides = _line(T, np.asarray(q[1][0], float), np.asarray(q[1][-1], float), v, v)
            G = by.setdefault(case, np.zeros((T.size, 3)))
            if P is None:
                G += T.W @ F
            else:
                G += T.to_bars(T.flat(P), *sides) @ F
        for case, G in by.items():
            for b, a, n, ds in T.rows:
                f = G[a:a + n]
                if np.abs(f).max() > 1e-9:
                    acc.setdefault((b, case), []).append((n, f))
    out = []
    for (b, case), lst in acc.items():
        n = max(k for k, _ in lst)
        F = np.zeros((n, 3))
        for k, f in lst:
            if k == n:
                F += f
            else:
                C = np.vstack([np.zeros(3), np.cumsum(f, axis=0)])
                F += np.diff(np.stack([np.interp(np.linspace(0, 1, n + 1), np.linspace(0, 1, k + 1), C[:, j]) for j in range(3)], axis=1), axis=0)
        e = E[b]
        q = F / (M.length(e["p"], e.get("c")) / n)
        out.append(dict(on=b, case=case, kind="map", v=[0.0] * 6, w=None, n=[n], q=V.pack(q), path=e["p"], closed=bool(e.get("c"))))
    return out, lost, took


# ------------------------------------------------------------------------------------------------ polygons of triangles
def loops_of(P, T, tol=1e-6):
    """The outlines of the triangles T (indices of the points P (n, 2)): [[contour, openings …]] – indices, without the points on
    straight sides."""
    a = P[T]
    s = (a[:, 1, 0] - a[:, 0, 0]) * (a[:, 2, 1] - a[:, 0, 1]) - (a[:, 1, 1] - a[:, 0, 1]) * (a[:, 2, 0] - a[:, 0, 0])
    T = np.where((s < 0)[:, None], T[:, ::-1], T)
    E = [(int(t[k]), int(t[(k + 1) % 3])) for t in T for k in range(3)]
    have = set(E)
    nxt = {}
    for p, q in E:
        if (q, p) not in have:
            nxt.setdefault(p, []).append(q)
    loops = []
    while nxt:
        p0 = p = next(iter(nxt))
        lp, back = [], None
        while True:
            Q = nxt[p]
            if back is None or len(Q) == 1:
                q = Q[0]
            else:                                        # (touching in a corner: the sharpest turn to the inside)
                ang = lambda q: (math.atan2(*(P[q] - P[p])[::-1]) - math.atan2(*(P[back] - P[p])[::-1])) % (2 * math.pi)
                q = max(Q, key=ang)
            Q.remove(q)
            if not Q:
                del nxt[p]
            lp.append(p)
            back, p = p, q
            if p == p0:
                break
        loops.append(lp)

    def straight(lp):
        ch = True
        while ch and len(lp) > 3:
            ch = False
            for k in range(len(lp)):
                a, b, c = P[lp[k - 1]], P[lp[k]], P[lp[(k + 1) % len(lp)]]
                d = c - a
                n = np.linalg.norm(d)
                if n > 0 and abs(d[0] * (b - a)[1] - d[1] * (b - a)[0]) / n < tol and (b - a) @ d > 0 and (c - b) @ d > 0:
                    lp = lp[:k] + lp[k + 1:]
                    ch = True
                    break
        return lp
    loops = [straight(lp) for lp in loops]
    ar = [K._poly_area2d(P[lp]) for lp in loops]
    sg = [float(np.sum(P[lp][:, 0] * np.roll(P[lp][:, 1], -1) - np.roll(P[lp][:, 0], -1) * P[lp][:, 1])) for lp in loops]
    out = [[lp] for lp, x in zip(loops, sg) if x > 0]
    size = [abs(a) for a, x in zip(ar, sg) if x > 0]
    for lp, x in zip(loops, sg):
        if x < 0:
            c = P[lp].mean(axis=0) if len(lp) == 3 else P[lp[0]] * 0.999999 + P[lp].mean(axis=0) * 1e-6
            k = [j for j, o in enumerate(out) if _inside(np.array([c]), [P[o[0]]])[0]]
            if k:
                out[min(k, key=lambda j: size[j])].append(lp)
    return out


# ------------------------------------------------------------------------------------------------ the claddings made automatically
def auto(m, els=(), walls=True, ground=None):
    """The contours [[p, …]] of claddings round the bars (els – these, else all): the roof over the highest ones and the walls down to
    the ground; places that already have a cladding are left out."""
    use = [i for i in (els or M.ids(m)) if m["els"][i].get("role") == "pręty"]
    if not use:
        raise K.FemError("zaznacz pręty szkieletu – okładziny opierają się na prętach")
    if ground is None:
        ground = V.ground_level(m, use)
    out = []
    have = []
    for i in clads(m):
        c, n, _, _ = frame(m["els"][i])
        have.append((m["els"][i], c, n))
    for _, T in V.cladding(m, use, ground, walls=walls):
        T = np.asarray(T, float).reshape(-1, 3, 3)
        X = T.reshape(-1, 3)
        key = np.round(X / 1e-4).astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        X, F = X[first], inv.reshape(-1, 3)
        F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
        for G in _flat(X, F):
            Y = X[np.unique(G)]
            c, n, u, v, _ = K._plane(Y)
            Q = np.column_stack([(X - c) @ u, (X - c) @ v])
            mid = X[G].mean(axis=1)
            w = np.linalg.norm(np.cross(X[G[:, 1]] - X[G[:, 0]], X[G[:, 2]] - X[G[:, 0]]), axis=1)
            for e, c1, n1 in have:                       # (already covered)
                if abs(float(n @ n1)) > 0.999 and abs(float((c - c1) @ n1)) < FAR:
                    _, _, h, s = frame(e)
                    f = lambda Z: np.column_stack([(np.asarray(Z, float) - c1) @ h, (np.asarray(Z, float) - c1) @ s])
                    w = np.where(_inside(f(mid), [f(e["p"][0])]), 0.0, w)
            if w.sum() < 0.5 * np.linalg.norm(np.cross(X[G[:, 1]] - X[G[:, 0]], X[G[:, 2]] - X[G[:, 0]]), axis=1).sum():
                continue
            for g in loops_of(Q, G, 2e-3):
                P = [[[round(float(z), 5) + 0.0 for z in X[k]] for k in lp] for lp in g]
                if M.area(P) > 0.01:
                    out.append(P)
    return out


def _flat(X, F, dev=0.004):
    """The triangles in groups lying in one plane each (up to dev)."""
    left = np.ones(len(F), bool)
    n = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
    ar = np.linalg.norm(n, axis=1)
    n = n / np.maximum(ar, 1e-30)[:, None]
    while left.any():
        k = np.nonzero(left)[0]
        s = k[int(np.argmax(ar[k]))]
        d = np.abs((X[F] - X[F[s, 0]]) @ n[s]).max(axis=1)
        ok = left & (d < dev)
        ok[s] = True
        # those joined with the first one
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        q = np.nonzero(ok)[0]
        c = coo_matrix((np.ones(3 * len(q)), (np.repeat(np.arange(len(q)), 3), F[q].ravel())), shape=(len(q), len(X))).tocsr()
        lab = connected_components(c @ c.T, directed=False)[1]
        g = q[lab == lab[int(np.nonzero(q == s)[0][0])]]
        left[g] = False
        yield F[g]


# ------------------------------------------------------------------------------------------------ cutting
def _conform(P, S):
    """The Delaunay triangulation with the segments S (pairs of points) as its edges: (points, triangles, {the edges of S})."""
    from scipy.spatial import Delaunay
    P = np.asarray(P, float)
    S = {tuple(sorted(s)) for s in S if s[0] != s[1]}
    size = float(np.ptp(P, axis=0).max())
    for _ in range(80):
        T = Delaunay(P, qhull_options="Qbb Qc Qz Q12").simplices
        E = {tuple(sorted((int(t[k]), int(t[(k + 1) % 3])))) for t in T for k in range(3)}
        miss = [s for s in S if s not in E]
        if not miss:
            return P, T, S
        new = []
        for a, b in miss:
            if np.linalg.norm(P[a] - P[b]) < 1e-5 * size:
                raise K.FemError("tego kształtu nie da się wyciąć – linie leżą zbyt blisko siebie")
            new.append((P[a] + P[b]) / 2)
            k = len(P) + len(new) - 1
            S.remove((a, b))
            S |= {tuple(sorted((a, k))), tuple(sorted((k, b)))}
        P = np.vstack([P, new])
    raise K.FemError("tego kształtu nie da się wyciąć")


def _split(S, tol):
    """The segments (n, 2, 2) cut at their crossings: (points, pairs)."""
    S = np.asarray(S, float).reshape(-1, 2, 2)
    cuts = [[0.0, 1.0] for _ in S]
    for i in range(len(S)):
        a, d = S[i, 0], S[i, 1] - S[i, 0]
        L = np.linalg.norm(d)
        for j in range(len(S)):
            if i == j:
                continue
            b, g = S[j, 0], S[j, 1] - S[j, 0]
            den = d[0] * g[1] - d[1] * g[0]
            w = b - a
            if abs(den) > 1e-9 * L * np.linalg.norm(g):
                t, s = (w[0] * g[1] - w[1] * g[0]) / den, (w[0] * d[1] - w[1] * d[0]) / den
                if -tol / L <= t <= 1 + tol / L and -tol / np.linalg.norm(g) <= s <= 1 + tol / np.linalg.norm(g):
                    cuts[i].append(t)
            for q in S[j]:
                t = float((q - a) @ d) / L ** 2
                if 0 < t < 1 and np.linalg.norm(a + t * d - q) <= tol:
                    cuts[i].append(t)
    P, at, out = [], {}, set()

    def node(q):
        k = tuple(np.round(q / tol).astype(int))
        for x in range(-1, 2):
            for y in range(-1, 2):
                z = at.get((k[0] + x, k[1] + y))
                if z is not None and np.linalg.norm(P[z] - q) <= tol:
                    return z
        at[k] = len(P)
        P.append(q)
        return at[k]
    for i in range(len(S)):                              # (the drawn corners keep their coordinates)
        node(S[i, 0]), node(S[i, 1])
    for i, c in enumerate(cuts):
        c = sorted(min(max(t, 0.0), 1.0) for t in c)
        k = [node(S[i, 0] + t * (S[i, 1] - S[i, 0])) for t in c]
        out |= {tuple(sorted(x)) for x in zip(k[:-1], k[1:]) if x[0] != x[1]}
    return np.array(P), out


def lines_on(m, i, els=None, bars=False):
    """The lines lying on the cladding i that can cut it: geometry without a function and drawn openings; bars – also the bars."""
    c, n, u, v = frame(m["els"][i])
    out = []
    for j in (els if els is not None else m["els"]):
        e = m["els"][j]
        if j == i or e["g"] not in ("line", "face") or (e.get("role") or "") not in (("pręty",) if bars else ("", "otwory")):
            continue
        for q, closed in M.edges(e):
            Q = np.asarray(q, float) - c
            if np.abs(Q @ n).max() < 3e-3:
                out.append(np.column_stack([Q @ u, Q @ v]))
    return out


def region(m, i, q=None, contours=(), els=None):
    """What to cut off the cladding i: the part round the point q between the lines lying on it (none – between the bars), or what lies
    in the contours: (points (n, 2), triangles left, triangles cut)."""
    e = m["els"][i]
    c, n, u, v = frame(e)
    f = lambda P: np.column_stack([(np.asarray(P, float) - c) @ u, (np.asarray(P, float) - c) @ v])
    lps = [f(lp) for lp in e["p"]]
    own = [np.stack([a, b]) for lp in lps for a, b in zip(lp, np.roll(lp, -1, axis=0))]
    sets = [[np.stack([a, b]) for lp in contours for a, b in zip(f(lp), np.roll(f(lp), -1, axis=0))]] if contours else \
        [lines_on(m, i, els), lines_on(m, i, els) + lines_on(m, i, els, True)]
    for cut in sets:
        if not cut:
            continue
        P, S = _split(own + cut, 1e-3)
        P, T, S = _conform(P, S)
        mid = P[T].mean(axis=1)
        ar = np.abs(np.cross(np.append(P[T[:, 1]] - P[T[:, 0]], np.zeros((len(T), 1)), axis=1),
                             np.append(P[T[:, 2]] - P[T[:, 0]], np.zeros((len(T), 1)), axis=1))[:, 2]) / 2
        ins = _inside(mid, lps) & (ar > 1e-10)
        if contours:
            gone = ins & np.any([_inside(mid, [f(lp)]) for lp in contours], axis=0)
        else:
            x = f([q])[0]
            a, b, d = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
            s = lambda p, r: (r[:, 0] - p[:, 0]) * (x[1] - p[:, 1]) - (r[:, 1] - p[:, 1]) * (x[0] - p[:, 0])
            z = np.stack([s(a, b), s(b, d), s(d, a)])
            hit = np.nonzero(ins & (np.all(z >= -1e-9, axis=0) | np.all(z <= 1e-9, axis=0)))[0]
            if not len(hit):
                raise K.FemError("kliknij część okładziny, którą chcesz wyciąć")
            by = {}
            for k in np.nonzero(ins)[0]:
                for j in range(3):
                    by.setdefault(tuple(sorted((int(T[k][j]), int(T[k][(j + 1) % 3])))), []).append(int(k))
            seen, todo = {int(hit[0])}, [int(hit[0])]
            while todo:
                k = todo.pop()
                for j in range(3):
                    s_ = tuple(sorted((int(T[k][j]), int(T[k][(j + 1) % 3]))))
                    if s_ in S:
                        continue
                    for r in by[s_]:
                        if r not in seen:
                            seen.add(r)
                            todo.append(r)
            gone = np.zeros(len(T), bool)
            gone[list(seen)] = True
        if ar[gone].sum() > 1e-6 and ar[ins & ~gone].sum() > 1e-6:
            return P, T[ins & ~gone], T[gone]
        if contours:
            raise K.FemError("ten kontur nie leży na okładzinie" if ar[gone].sum() <= 1e-6 else "kontur obejmuje całą okładzinę – usuń ją")
    raise K.FemError("na tej okładzinie nie ma linii, które wydzielałyby część do wycięcia – narysuj na niej kontur otworu")


def shapes(m, i, P, T):
    """The contours in space [[p, openings …]] of the triangles T of `region`."""
    c, _, u, v = frame(m["els"][i])
    old = [q for lp in m["els"][i]["p"] for q in lp]
    X = c + P[:, :1] * u + P[:, 1:] * v

    def pt(k):
        q = X[k]
        o = next((o for o in old if math.dist(o, q) < 1e-6), None)
        return list(o) if o is not None else [round(float(z), 6) + 0.0 for z in q]
    return [[[pt(k) for k in lp] for lp in g] for g in loops_of(P, T)]


def cut(m, i, q=None, contours=(), els=None):
    """A part of the cladding i cut off (see `region`); what is left in several pieces – several claddings with the same properties,
    loads and groups. Returns their numbers."""
    P, left, _ = region(m, i, q, contours, els)
    G = sorted(shapes(m, i, P, left), key=lambda g: -M.area(g))      # (the largest one keeps the number)
    e = m["els"][i]
    whole = [x for x in m["loads"] if x["on"] == i]
    mine = M.parts(m, on=(i,))
    base = {k: v for k, v in e.items() if k not in ("p", "key", "no", "own", "src")}
    M._own(e)
    e["p"] = G[0]
    out = [i]
    new = []
    for g in G[1:]:
        n = M.add(m, dict(json.loads(json.dumps(base)), p=g, src=""))
        out.append(n)
        for r in m["groups"]:
            if i in r["els"]:
                r["els"].append(n)
        m["loads"] += [dict(json.loads(json.dumps(x)), on=n) for x in whole]
        new += [dict(json.loads(json.dumps(x)), on=n) for x in mine if x["kind"] in ("area", "map")]
    M._new_parts(m, new)
    M.normalize(m)
    return out
