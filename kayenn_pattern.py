"""KAYENN – the arrangements of imposed loads (pattern loading). No Qt.

PN-EN 1991-1-1, 6.2.1(1)P: within one storey an imposed load is a free action – it acts on the part of the floor that is the least
favourable; 6.2.1(2): the loads of the other storeys may be uniformly distributed (all of them there); 6.2.2(1): for columns and walls –
the whole load on every storey (the arrangement „everything”, always there: the load case itself).

  zones          the spans: a floor cut by its supports (walls, columns, supports of the model – the main ones; beams, stays – the
                 fine division), from columns and ends of walls – lines to the next support or to the edge; a beam – between its supports
  arrangements   of one storey, in both directions of the grid and for both divisions: every other row (two), a checkerboard (two), two
                 rows beside a support line loaded and then every other one – also only in every other row of the other direction

The model keeps only `pattern`: {on, join: [[point, point]], cut: [[point, point]]}; a load case with `whole` is not divided. The zones
are made anew from the model (of(m), remembered). „Own assumptions” of the program: which bars are supports, the lines from columns, the
smallest zones joined with their neighbours."""
import json
import math

import numpy as np

import kayenn_combos as C
import kayenn_fem as K
import kayenn_model as M

FLAT = 0.7                                               # a floor: the vertical part of its normal
BELOW = 0.3                                              # a support reaches at least this far under the floor [m]
STEEP = 0.8                                              # a column: its rise to its length
CONE = math.tan(math.radians(30))                        # the next column in the direction of the grid
THIN = 0.15                                              # a zone narrower than this × the usual one – joined with its neighbour
MANY = 80                                                # so many arrangements at most in their full form
MARK = "\u2063"                                          # „the case⁣key” – the name of the part of a case in an arrangement


def divided(m):
    """The names of the load cases that are divided."""
    if not (m.get("pattern") or {}).get("on"):
        return []
    return [c["name"] for c in m["cases"] if can_divide(c) and not c.get("whole")]


def can_divide(c):
    k = C.kind(c)
    return bool(k) and C.KINDS[k][3] == "I" and k != "H"


def _loaded(m, names):
    """The elements loaded in these cases."""
    from kayenn_clad import bar_loads
    parts, _, took = bar_loads(m)
    out = {M.parse_ref(x["on"])[0] for x in m["loads"] if x["case"] in names and x["on"] not in took}
    return out | {x["on"] for x in (*(m.get("parts") or ()), *parts) if x["case"] in names and (m["els"].get(x["on"]) or {}).get("role") != M.CLAD}


_memo = {}


def of(m):
    """The zones and the arrangements of a model: dict(cells – [dict(nr, z, tris / line, plates …)], plates {element: (triangles,
    their cells)}, bars {element: [(s0, s1, cell)]}, layouts {key: (the cells loaded, storey)}, storeys) – None: nothing to divide."""
    names = divided(m)
    if not names:
        return None
    L = [x for x in m["loads"] if x["case"] in names]
    P = [x for x in m.get("parts") or () if x["case"] in names]
    key = json.dumps([m["els"], m["sup"], m["pattern"], names, L, P], default=str)
    if key not in _memo:
        while len(_memo) > 3:
            _memo.pop(next(iter(_memo)))
        _memo[key] = _make(m, _loaded(m, names))
    return _memo[key]


# ------------------------------------------------------------------------------------------------ the supports
class _Model:
    """The bars, plates and solids of a model as the supports of its floors."""

    def __init__(self, m):
        self.m, self.tol = m, max(M._tol(m), 1e-3)
        self.bars, self.plates, self.solids = [], [], []
        for i, e in m["els"].items():
            r = e.get("role")
            if r == "pręty":
                self.bars += [(i, np.asarray(a, float), np.asarray(b, float), e.get("praca", "pręt")) for (a, b), _ in M.edges(e)]
            elif r == "płyty" and e["g"] == "face":
                P = [np.asarray(lp, float) for lp in e["p"]]
                self.plates.append((i, P, K._plane(np.concatenate(P))[1]))
            elif r == "bryły":
                q = np.asarray(M.points(e), float)
                if e["g"] == "cyl":
                    h = float(e["p"][2])
                    q = np.concatenate([q + np.array(d) * h for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))])
                self.solids.append((i, q))
        self.points, self.lines, self.areas = [], [], []
        for ref, v in m["sup"].items():
            if not ((v.get("fix") or [0] * 6)[2] or (v.get("k") or [0] * 6)[2]):
                continue
            g = M.ref_geo(m, ref)
            if g is None:
                continue
            if g[0] == "point":
                self.points.append(np.asarray(g[1], float))
            elif g[0] == "line":
                q = [np.asarray(x, float) for x in g[1]]
                self.lines += list(zip(q[:-1], q[1:])) + ([(q[-1], q[0])] if g[2] else [])
            elif g[0] == "face":
                self.areas.append([np.asarray(lp, float) for lp in g[1]])
        self._down = {}
        B = self.bars
        self.lo = np.array([np.minimum(b[1], b[2]) for b in B]).reshape(-1, 3) - self.tol
        self.hi = np.array([np.maximum(b[1], b[2]) for b in B]).reshape(-1, 3) + self.tol

    def at(self, q):
        """The bars whose box holds the point q."""
        return np.nonzero(((self.lo <= q) & (self.hi >= q)).all(axis=1))[0]

    def on(self, k, q):
        """Is the point q on the bar k."""
        _, a, b, _ = self.bars[k]
        d = b - a
        t = min(max(float((q - a) @ d) / float(d @ d), 0.0), 1.0)
        return float(np.linalg.norm(a + t * d - q)) <= 2 * self.tol

    def column(self, k):
        """Does the bar k carry down to a support, a plate or a solid under it (alone or by the steep bars that go on from it)."""
        if k in self._down:
            return self._down[k]
        self._down[k] = False
        _, a, b, w = self.bars[k]
        lo, hi = (a, b) if a[2] < b[2] else (b, a)
        L = float(np.linalg.norm(b - a))
        if (hi[2] - lo[2]) / L < STEEP or w == "cięgno":
            return False
        t = 2 * self.tol
        ok = any(np.linalg.norm(p - lo) <= t for p in self.points) or any(_near_line(lo, *s) <= t for s in self.lines)
        ok = ok or any(abs((lo - P[0][0]) @ n) <= t and _inside(P, n, lo) for _, P, n in self.plates) or any(
            abs((lo - P[0][0]) @ (n := K._plane(P[0])[1])) <= t and _inside(P, n, lo) for P in self.areas)
        ok = ok or any((q.min(axis=0) - t <= lo).all() and (q.max(axis=0) + t >= lo).all() for _, q in self.solids)
        ok = ok or any(j != k and min(self.bars[j][1][2], self.bars[j][2][2]) < lo[2] - t and self.on(j, lo) and self.column(j) for j in self.at(lo))
        self._down[k] = ok
        return ok


def _near_line(q, a, b):
    d = b - a
    t = min(max(float((q - a) @ d) / max(float(d @ d), 1e-30), 0.0), 1.0)
    return float(np.linalg.norm(a + t * d - q))


def _frame(n):
    u = np.cross([0.0, 1.0, 0.0], n)
    if np.linalg.norm(u) < 0.1:
        u = np.cross(n, [1.0, 0.0, 0.0])
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def _inside(loops, n, q):
    """Is the point q of the plane in the loops (or at their edge)."""
    u, v = _frame(n)
    uv = [np.column_stack([lp @ u, lp @ v]) for lp in loops]
    p = (float(q @ u), float(q @ v))
    if any(_near_line(q, a, b) < 1e-3 for lp in loops for a, b in zip(lp, np.roll(lp, -1, axis=0))):
        return True
    return K._inside2d(p, uv[0]) and not any(K._inside2d(p, h) for h in uv[1:])


# ------------------------------------------------------------------------------------------------ the cells
def _make(m, loaded):
    W = _Model(m)
    floors, seen = [], set()
    flat = [(i, P, n if n[2] > 0 else -n) for i, P, n in W.plates if abs(n[2]) > FLAT]
    for i, P, n in flat:                                 # the floors: the plates of one plane
        if i in seen or i not in loaded:
            continue
        g = [(j, Q) for j, Q, k in flat if n @ k > 0.9998 and abs((Q[0][0] - P[0][0]) @ n) <= 10 * W.tol]
        seen |= {j for j, _ in g}
        floors.append((n, P[0][0], g))
    cells, plates, bars = [], {}, {}
    for n, o, g in floors:
        _floor(W, n, o, g, loaded, cells, plates)
    _beams(W, loaded, floors, cells, plates, bars)
    use = [c for c in cells if c["loaded"]]
    if not use:
        return None
    # the storeys, the order of the zones
    zs = sorted({round(c["z"], 3) for c in use})
    st = [zs[0]]
    for z in zs[1:]:
        if z - st[-1] > 0.6:
            st.append(z)
    for c in use:
        c["st"] = max(k for k, z in enumerate(st) if z <= c["z"] + 1e-3)
    order = sorted(range(len(use)), key=lambda k: (use[k]["st"], use[k]["comp"], use[k]["ix"][0][1], use[k]["ix"][0][0], k))
    for nr, k in enumerate(order, 1):
        use[k]["nr"] = nr
    num = {id(c): c["nr"] for c in use}
    for c in use:
        c["near"] = {num[id(cells[k])] for k in c["by"] if id(cells[k]) in num}
    nr = np.array([num.get(id(c), 0) for c in cells] + [0])
    out = dict(cells={c["nr"]: c for c in use}, plates={i: (T, nr[k]) for i, (T, k) in plates.items()},
               bars={i: [(a, b, int(nr[k])) for a, b, k in v] for i, v in bars.items()}, storeys=st, layouts={})
    every, got = frozenset(c["nr"] for c in use), set()
    for s in range(len(st)):
        mine = [c for c in use if c["st"] == s]
        rest = every - {c["nr"] for c in mine}
        for h in (0, 1):
            for key, pick in _arrangements([c["ix"][h] for c in mine]):
                on = frozenset(c["nr"] for c in mine if pick(*c["ix"][h]))
                if on and len(on) < len(mine) and on | rest not in got:
                    got.add(on | rest)
                    out["layouts"][f"{s}{'ab'[h]}{key}"] = (sorted(on | rest), s)
        for key, on in _missing({c["nr"]: c["near"] & {x["nr"] for x in mine} for c in mine}, [set(v[0]) - rest for v in out["layouts"].values() if v[1] == s]):
            got.add(on | rest)
            out["layouts"][f"{s}n{key}"] = (sorted(on | rest), s)
    if len(out["layouts"]) > MANY:                       # (those of a part of the rows, around the columns – left out)
        out["layouts"] = {k: v for k, v in out["layouts"].items() if k[2] != "p" and k[-1] not in "xy"}
        out["few"] = True
    return out if out["layouts"] else None


def _arrangements(ix):
    """[(key, is the zone of the rows (i, j) loaded)] – the arrangements of a storey with zones in these rows."""
    I = [sorted({k[0] for k in ix}), sorted({k[1] for k in ix})]
    out = []
    ax = [a for a in (0, 1) if len(I[a]) > 1]
    for a in ax:
        out += [(f"{'uv'[a]}{p}", lambda i, j, a=a, p=p: (i, j)[a] % 2 == p) for p in (0, 1)]
    if len(ax) == 2:
        out += [(f"c{p}", lambda i, j, p=p: (i + j) % 2 == p) for p in (0, 1)]
    beside = lambda x, k: (k - x) % 2 == 0 if x <= k else (x - k - 1) % 2 == 0
    for a in ax:
        for k in I[a][:-1]:
            out.append((f"{'uv'[a]}s{k}", lambda i, j, a=a, k=k: beside((i, j)[a], k)))
            if len(ax) == 2:
                out += [(f"{'uv'[a]}s{k}{'xy'[p]}", lambda i, j, a=a, k=k, p=p: beside((i, j)[a], k) and (i, j)[1 - a] % 2 == p) for p in (0, 1)]
    if len(ax) == 2:                                     # around a crossing of two support lines (a column)
        out += [(f"p{k}.{j_}", lambda i, j, k=k, j_=j_: beside(i, k) and beside(j, j_)) for k in I[0][:-1] for j_ in I[1][:-1]]
    return out


def _missing(near, have):
    """Arrangements of an irregular plan: near – {zone: its neighbours}, have – the sets of loaded zones so far. Every zone is once loaded with no
    neighbour (the span), every two neighbours – once without the other ones (the support); what is not there yet – loaded at even distances."""
    out = []

    def add(key, seed):
        d, q = {x: 0 for x in seed}, list(seed)
        for x in q:
            for y in sorted(near[x]):
                if y not in d:
                    d[y] = d[x] + 1
                    q.append(y)
        on = frozenset(x for x, k in d.items() if k % 2 == 0)
        if len(on) < len(near) and on not in have:
            have.append(on)
            out.append((key, on))
    for a in near:
        if near[a] and not any(a in h and not near[a] & h for h in have):
            add(f"{a}", [a])
    for a in near:
        for b in near[a]:
            if a < b and not any({a, b} <= h and not ((near[a] - near[b]) | (near[b] - near[a])) - {a, b} & h for h in have):
                add(f"{a}.{b}", [a, b])
    return out


def _rows(n, adj):
    """The numbers of the rows (i, j) of n cells joined by adj = [(weight, a, b, axis, step from a to b)] – by the strongest links."""
    up = list(range(n))
    at = [[0, 0] for _ in range(n)]
    group = [[k] for k in range(n)]
    for _, a, b, ax, s in sorted(adj, key=lambda x: -x[0]):
        ra, rb = up[a], up[b]
        if ra == rb:
            continue
        d = [at[a][0] - at[b][0], at[a][1] - at[b][1]]
        d[ax] += s
        for k in group[rb]:
            at[k] = [at[k][0] + d[0], at[k][1] + d[1]]
            up[k] = ra
        group[ra] += group[rb]
    for r in set(up):
        lo = [min(at[k][c] for k in group[r]) for c in (0, 1)]
        for k in group[r]:
            at[k] = [at[k][0] - lo[0], at[k][1] - lo[1]]
    return [tuple(x) for x in at]


def _direction(segs):
    """The main direction of the segments in the plane (the angle modulo 90°, by their lengths)."""
    d = segs[:, 1] - segs[:, 0]
    z = (np.hypot(d[:, 0], d[:, 1]) * np.exp(4j * np.arctan2(d[:, 1], d[:, 0]))).sum()
    a = float(np.angle(z)) / 4
    return np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])


def _supports(W, n, o, g, uv, inside):
    """The supports under a floor in its plane: (points, segments) of the main division, those of the fine one."""
    ids = {i for i, _ in g}
    h = lambda q: float((q - o) @ n)
    t = 2 * W.tol
    P, S, Pf, Sf = [], [], [], []
    for k, (i, a, b, w) in enumerate(W.bars):
        ha, hb = h(a), h(b)
        if abs(ha) <= t and abs(hb) <= t:
            Sf.append((uv(a), uv(b)))
            continue
        if min(ha, hb) > t or max(ha, hb) < -t:
            continue
        q = a + (b - a) * (ha / (ha - hb))
        if not inside(q):
            continue
        if min(ha, hb) < -BELOW and W.column(k):
            P.append(uv(q))
        elif max(ha, hb) > BELOW and w == "cięgno":
            Pf.append(uv(q))
    for i, L, k in W.plates:
        if i in ids or abs(k @ n) > 0.9:
            continue
        H = [h(q) for q in L[0]]
        if min(H) > -BELOW or max(H) < -t:
            continue
        X = [q for q, x in zip(L[0], H) if abs(x) <= t]
        X += [a + (b - a) * (x / (x - y)) for a, b, x, y in zip(L[0], np.roll(L[0], -1, axis=0), H, H[1:] + H[:1]) if x * y < 0 and min(abs(x), abs(y)) > t]
        if len(X) > 1:
            X = np.array(X)
            d = X[np.argmax(np.linalg.norm(X - X[0], axis=1))] - X[0]
            if np.linalg.norm(d) > t:
                s = X @ d
                S.append((uv(X[s.argmin()]), uv(X[s.argmax()])))
    for i, q in W.solids:
        H = (q - o) @ n
        if H.min() > -BELOW or H.max() < -t:
            continue
        f = np.array([uv(x) for x in q])
        lo, hi = f.min(axis=0), f.max(axis=0)
        c, d = (lo + hi) / 2, hi - lo
        if max(d) > 3 * min(d) and max(d) > 1.5:         # a wall
            e = np.array([1.0, 0.0] if d[0] > d[1] else [0.0, 1.0]) * max(d) / 2
            S.append((c - e, c + e))
        elif max(d) < 3.0:
            P.append(c)
        else:
            z = [lo, np.array([hi[0], lo[1]]), hi, np.array([lo[0], hi[1]])]
            S += list(zip(z, z[1:] + z[:1]))
    P += [uv(q) for q in W.points if abs(h(q)) <= t and inside(q)]
    S += [(uv(a), uv(b)) for a, b in W.lines if abs(h(a)) <= t and abs(h(b)) <= t]
    return P, S, Pf, Sf


def _dist2(p, S):
    """The distances of the point p from the segments S (k×2×2)."""
    if not len(S):
        return np.zeros(0)
    d = S[:, 1] - S[:, 0]
    s = np.clip(((p - S[:, 0]) * d).sum(axis=1) / np.maximum((d * d).sum(axis=1), 1e-30), 0, 1)
    return np.linalg.norm(S[:, 0] + s[:, None] * d - p, axis=1)


def _hit(p, d, S, far):
    """The distance from p in the direction d to the first of the segments S (beyond the start)."""
    if not len(S):
        return far
    a, e = S[:, 0] - p, S[:, 1] - S[:, 0]
    den = d[0] * e[:, 1] - d[1] * e[:, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        s = (a[:, 0] * e[:, 1] - a[:, 1] * e[:, 0]) / den
        t = (a[:, 0] * d[1] - a[:, 1] * d[0]) / den
    ok = (np.abs(den) > 1e-9) & (t > -1e-6) & (t < 1 + 1e-6) & (s > 0.02)
    return min(float(s[ok].min()), far) if ok.any() else far


def _rays(P, S, far, edges, ends=True):
    """The lines of the grid: between neighbouring columns (the shortest first), from the points P and the free ends of the segments S to the
    next support, line or edge. A line ends at the first one it meets."""
    out = []
    S = np.array(S, float).reshape(-1, 2, 2)
    P = [p for k, p in enumerate(P) if not (_dist2(p, S) < 0.05).any() and not any(np.linalg.norm(p - q) < 0.05 for q in P[:k])]
    Q = np.array(P, float).reshape(-1, 2)
    lines = lambda: np.concatenate([S, np.array(out, float).reshape(-1, 2, 2)])

    def reach(p, d, L=far, own=None):
        """How far the line from p goes."""
        return min(L, _hit(p, d, edges, far), _hit(p, d, lines() if own is None else np.delete(lines(), own, axis=0), far))

    def beside(p, d):
        """[(the distance, the number)] of the columns in the direction d, the nearest first."""
        r = Q - p
        s, w = r @ d, np.abs(r @ np.array([-d[1], d[0]]))
        ok = np.nonzero((s > 0.05) & (w <= CONE * s))[0]
        return sorted((float(np.hypot(s[k], 2 * w[k])), int(k)) for k in ok)

    def served(p, d):
        """Does a line leave p in the direction d already."""
        for x in out:
            for a, b in (x, x[::-1]):
                e = b - a
                L = np.linalg.norm(e)
                if np.linalg.norm(a - p) < 0.02 and L > 0 and (e / L) @ d > 0.85:
                    return True
        return False
    dirs = np.array([[1.0, 0], [-1, 0], [0, 1], [0, -1]])
    near = sorted((*x[0], k, j) for k, p in enumerate(P) for j, d in enumerate(dirs) if (x := beside(p, d)))
    for L, q, k, j in near:
        if served(P[k], dirs[j]) or served(P[q], -dirs[j]):
            continue
        e = P[q] - P[k]
        L = float(np.linalg.norm(e))
        if reach(P[k], e / L) > L - 0.05:
            out.append((P[k], P[q]))
    for p in P:
        for d in dirs:
            if not served(p, d) and not (_dist2(p + 0.05 * d, edges) < 0.02).any():
                out.append((p, p + reach(p, d) * d))
    for k, (a, b) in enumerate(S if ends else ()):
        L = np.linalg.norm(b - a)
        if L < 0.05:
            continue
        for p, d in ((a, (a - b) / L), (b, (b - a) / L)):
            if (_dist2(p + 0.1 * d, np.delete(lines(), k, axis=0)) < 0.05).any() or (_dist2(p, edges) < 0.05).any():
                continue                                 # (it goes on; the edge of the floor)
            x = reach(p, d, own=k)
            q = next((Q[j] for s, j in beside(p, d) if s < x + 0.05), None)
            out.append((p, p + x * d if q is None or np.linalg.norm(q - p) > x else q))
    return out


def _floor(W, n, o, g, loaded, cells, plates):
    """The cells of a floor – the plates g of one plane."""
    u, v = _frame(n)
    raw = np.array([[(a - o) @ np.array([u, v]).T, (b - o) @ np.array([u, v]).T] for _, L in g for lp in L[:1] for a, b in zip(lp, np.roll(lp, -1, axis=0))])
    D = _direction(raw)
    if abs(D[0, 0]) < math.cos(math.pi / 4) - 1e-9:      # (the first direction – the nearest to X)
        D = np.array([-D[1], D[0]])
    u, v = D[0, 0] * u + D[0, 1] * v, D[1, 0] * u + D[1, 1] * v
    ax = np.array([u, v])
    uv = lambda q: ax @ (np.asarray(q, float) - o)
    back = lambda q: (o + q[0] * u + q[1] * v).tolist()
    inside = lambda q: any(_inside(L, n, q) for _, L in g)
    if any(abs((A[0][0] - o) @ n) <= 2 * W.tol and inside(A[0].mean(axis=0)) for A in W.areas):
        return                                           # (a slab on the ground)
    P, S, Pf, Sf = _supports(W, n, o, g, uv, inside)
    E = np.array([[uv(a), uv(b)] for _, L in g for lp in L for a, b in zip(lp, np.roll(lp, -1, axis=0))])
    cnt = {}
    for k, (a, b) in enumerate(E):                       # (the common edges of two plates – not the edge of the floor)
        cnt.setdefault(tuple(sorted((tuple(np.round(a, 3)), tuple(np.round(b, 3))))), []).append(k)
    E = E[[k[0] for k in cnt.values() if len(k) == 1]]
    far = 2 * float(np.ptp(E.reshape(-1, 2), axis=0).max()) if len(E) else 0.0
    own = []
    for a, b in (W.m.get("pattern") or {}).get("cut") or ():
        a, b = np.asarray(a, float), np.asarray(b, float)
        if abs((a - o) @ n) < BELOW and abs((b - o) @ n) < BELOW:
            own.append((uv(a), uv(b)))
    main = S + _rays(P, S, far, E)
    for a, b in own:                                     # (the borders of the user: to the next line, when they end within a zone)
        L, G = float(np.linalg.norm(b - a)), np.array(main, float).reshape(-1, 2, 2)
        if L > 0.05:
            d = (b - a) / L
            free = [not (_dist2(p, G) < 0.05).any() and not (_dist2(p, E) < 0.05).any() for p in (a, b)]
            main.append(tuple(p + min(_hit(p, e, E, far), _hit(p, e, G, far)) * e if f else p for p, e, f in ((a, -d, free[0]), (b, d, free[1]))))
    fine = Sf + (_rays(Pf, main + Sf, far, E, False) if Pf else [])
    geo = dict(lines=[], polys=[], faces=[(i, [lp.tolist() for lp in L]) for i, L in g], solids=[], cyls=[], breps=[], points=[], layers={})
    lay = {i: dict(role="płyty", t=0.1) for i, _ in g}
    for k, L in (("|a", main), ("|b", fine)):
        lay[k] = dict(role="pręty")
        geo["lines"] += [(k, back(a), back(b)) for a, b in L if np.linalg.norm(np.subtract(b, a)) > 0.02]
    size = float(np.ptp(E.reshape(-1, 2), axis=0).max())
    md = K.build_mesh_kayenn(dict(geom=geo, layers=lay, mesh=dict(size=max(size, 0.1), quads=False, features=False, tol=W.tol)))
    X = np.asarray(md.X, float)
    T = np.array([t[:3] for t, _ in md.shells] + [(t[0], t[2], t[3]) for t, _ in md.shells if len(t) == 4], np.int64)
    own = [x for _, x in md.shells] + [x for t, x in md.shells if len(t) == 4]
    Y = (X - o) @ ax.T
    cut = [set(), {(min(i, j), max(i, j)) for i, j, _ in md.beams}]
    G = np.array([x for x in main if np.linalg.norm(np.subtract(x[1], x[0])) > 0.02], float).reshape(-1, 2, 2)
    cut[0] = {(i, j) for i, j in cut[1] if (_dist2((Y[i] + Y[j]) / 2, G) < 2 * W.tol).any()}
    side = {}
    for t, q in enumerate(T):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            side.setdefault((min(q[a], q[b]), max(q[a], q[b])), []).append(t)
    e, f = Y[T[:, 1]] - Y[T[:, 0]], Y[T[:, 2]] - Y[T[:, 0]]
    A = 0.5 * np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0])
    join = [(np.asarray(a, float), np.asarray(b, float)) for a, b in (W.m.get("pattern") or {}).get("join") or ()]
    cof = []
    for h in (0, 1):
        lab = _parts(len(T), [t for e, t in side.items() if len(t) > 1 and e not in cut[h]])
        cof.append(_thin(lab, A, side, Y))
    lab = cof[1]
    pick = lambda q: next((k for k, t in enumerate(T) if abs((q - o) @ n) < BELOW and _in_tri(ax @ (q - o), Y[t])), None)
    for a, b in join:
        ka, kb = pick(a), pick(b)
        if ka is not None and kb is not None:
            for x in cof:
                x[x == x[kb]] = x[ka]
    names = np.unique(lab)
    rows = []
    for h in (0, 1):
        q = np.unique(cof[h])
        rows.append((q, _rows(len(q), _links(cof[h], q, side, Y, A))))
    base = len(cells)
    comp = base
    by = {int(k): set() for k in names}
    for (a, b), (L, _, _) in _borders(lab, side, Y).items():
        if L > 0.1:
            by[a].add(base + int(np.searchsorted(names, b)))
            by[b].add(base + int(np.searchsorted(names, a)))
    for k in names:
        on = np.nonzero(lab == k)[0]
        big = on[A[on].argmax()]
        ix = [rows[h][1][int(np.searchsorted(rows[h][0], cof[h][big]))] for h in (0, 1)]
        c = (Y[T[on]].mean(axis=1) * A[on, None]).sum(axis=0) / A[on].sum()
        inner = on[np.linalg.norm(Y[T[on]].mean(axis=1) - c, axis=1).argmin()]
        c = c if any(_in_tri(c, Y[T[t]]) for t in on) else Y[T[inner]].mean(axis=0)
        cells.append(dict(z=float(back(c)[2]), at=back(c), tris=X[T[on]], n=n, area=float(A[on].sum()), ix=[ix[1], ix[0]], comp=comp, by=by[int(k)],
                          loaded=any(own[t] in loaded for t in on), rim=_rim(on, T, X)))
    num = base + np.searchsorted(names, lab)
    own = np.array(own, object)
    for i, _ in g:
        on = np.nonzero(own == i)[0]
        plates[i] = (X[T[on]], num[on])


def _parts(n, pairs):
    up = np.arange(n)

    def root(a):
        while up[a] != a:
            up[a] = up[up[a]]
            a = up[a]
        return a
    for t in pairs:
        for b in t[1:]:
            up[root(b)] = root(t[0])
    return np.array([root(k) for k in range(n)])


def _borders(lab, side, Y):
    """{(cell, cell): [(length, the direction along x, y)]} – the common edges of the cells."""
    out = {}
    for (i, j), t in side.items():
        q = {int(lab[k]) for k in t}
        if len(q) == 2:
            d = Y[j] - Y[i]
            b = out.setdefault(tuple(sorted(q)), [0.0, 0.0, 0.0])
            b[0] += float(np.hypot(*d))
            b[1] += abs(float(d[0]))
            b[2] += abs(float(d[1]))
    return out


def _thin(lab, A, side, Y):
    """The cells much narrower than the others joined with the neighbour of the longest common edge."""
    lab = lab.copy()
    while True:
        q, inv = np.unique(lab, return_inverse=True)
        if len(q) < 2:
            return lab
        a = np.bincount(inv, A)
        rim = np.zeros(len(q))
        for (i, j), t in side.items():
            k = {int(inv[x]) for x in t}
            if len(t) == 1 or len(k) > 1:
                for x in k:
                    rim[x] += float(np.hypot(*(Y[j] - Y[i])))
        w = 2 * a / rim
        usual = math.sqrt(float(np.median(a[a > 0.2 * a.max()])))
        B = _borders(lab, side, Y)
        for k in np.argsort(w):
            if w[k] >= THIN * usual:
                return lab
            near = [(b[0], x if y == q[k] else y) for (x, y), b in B.items() if q[k] in (x, y)]
            if near:
                lab[lab == q[k]] = max(near)[1]
                break
        else:
            return lab


def _links(lab, q, side, Y, A):
    """The neighbours of the cells for _rows."""
    out = []
    for (a, b), (L, x, y) in _borders(lab, side, Y).items():
        ax = 1 if x > y else 0                           # (the common edge along x – neighbours in y)
        out.append((max(x, y), int(np.searchsorted(q, a)), int(np.searchsorted(q, b)), ax, 1))
    if out:
        T = {}
        for (i, j), t in side.items():
            for k in t:
                T.setdefault(k, set()).update((i, j))
        m = np.array([Y[list(T[k])].mean(axis=0) for k in range(len(lab))])
        inv = np.searchsorted(q, lab)
        c = np.stack([np.bincount(inv, A * m[:, k]) / np.bincount(inv, A) for k in (0, 1)], axis=1)
        out = [(w, a, b, ax, 1 if c[b, ax] > c[a, ax] else -1) for w, a, b, ax, _ in out]
    return out


def _in_tri(p, t):
    d = [(t[(k + 1) % 3][0] - t[k][0]) * (p[1] - t[k][1]) - (t[(k + 1) % 3][1] - t[k][1]) * (p[0] - t[k][0]) for k in range(3)]
    return min(d) >= -1e-9 or max(d) <= 1e-9


def _rim(on, T, X):
    """The edge of a cell: [(a, b)] in space."""
    s = {}
    for t in on:
        for a, b in ((0, 1), (1, 2), (2, 0)):
            k = (min(T[t][a], T[t][b]), max(T[t][a], T[t][b]))
            s[k] = s.get(k, 0) + 1
    return X[np.array([k for k, c in s.items() if c == 1], np.int64).reshape(-1, 2)]


def _height(e):
    """The height of the section of a bar (which of two crossing beams carries the other one)."""
    s = e.get("sec") or {}
    return max([float(s.get(k) or 0) for k in ("h", "d", "b") if not isinstance(s.get(k), str)] or [0.0])


def _beams(W, loaded, floors, cells, plates, bars):
    """The cells of the loaded beams: those in a floor – the cells of the floor, the others – the spans between their supports."""
    m, t = W.m, 2 * W.tol
    segs, at = [], {}
    for k, (i, a, b, w) in enumerate(W.bars):
        s = at.get(i, 0.0)
        at[i] = s + float(np.linalg.norm(b - a))
        if i not in loaded or w == "cięgno" or abs(b[2] - a[2]) > FLAT * np.linalg.norm(b - a):
            continue
        f = next((g for n, o, g in floors if abs((a - o) @ n) <= t and abs((b - o) @ n) <= t and any(_inside(L, n, (a + b) / 2) for _, L in g)
                  and any(j in plates for j, _ in g)), None)
        if f is None:
            segs.append((k, s))
            continue
        n = next(n for n, o, g in floors if g is f)
        u, v = _frame(n)
        x = (np.arange(200) + 0.5) / 200
        Q = a + x[:, None] * (b - a)
        Q = np.column_stack([Q @ u, Q @ v])
        c = np.full(200, -1)
        for j, _ in f:
            TT, own = plates[j]
            F = np.stack([TT @ u, TT @ v], axis=2)
            for q, z in zip(F, own):
                d = np.stack([(q[(r + 1) % 3][0] - q[r][0]) * (Q[:, 1] - q[r][1]) - (q[(r + 1) % 3][1] - q[r][1]) * (Q[:, 0] - q[r][0]) for r in range(3)])
                c[(d.min(axis=0) >= -1e-9) | (d.max(axis=0) <= 1e-9)] = z
        L = float(np.linalg.norm(b - a))
        for r in np.split(np.arange(200), np.nonzero(np.diff(c))[0] + 1):
            if c[r[0]] >= 0:
                bars.setdefault(i, []).append((s + r[0] / 200 * L, s + (r[-1] + 1) / 200 * L, int(c[r[0]])))
                cells[c[r[0]]]["loaded"] = True
    if not segs:
        return
    # the supports along every beam
    cuts = {}
    for k, s in segs:
        i, a, b, _ = W.bars[k]
        d = b - a
        L = float(np.linalg.norm(d))
        d = d / L
        box = np.minimum(a, b) - t, np.maximum(a, b) + t
        x = {0: [], 1: []}
        whole = False
        put = lambda q, h: x[h].append(float((q - a) @ d)) if np.linalg.norm(q - a - ((q - a) @ d) * d) <= t and -t <= (q - a) @ d <= L + t else None
        for q in W.points:
            put(q, 0)
        for p, q in W.lines:
            if _near_line(a, p, q) <= t and _near_line(b, p, q) <= t:
                whole = True
            elif _near_line(p, a, b) <= t or _near_line(q, a, b) <= t:
                put(p, 0), put(q, 0)
        for j in np.nonzero((W.lo <= box[1]).all(axis=1) & (W.hi >= box[0]).all(axis=1))[0]:
            if j == k:
                continue
            i2, p, q, w2 = W.bars[j]
            e = (q - p) / np.linalg.norm(q - p)
            if abs(e @ d) > 0.985:
                continue
            r = np.linalg.lstsq(np.column_stack([d, -e]), p - a, rcond=None)[0]     # (the nearest points of both lines)
            X = a + r[0] * d
            if np.linalg.norm(X - p - r[1] * e) > t or not -t <= r[0] <= L + t or not -t <= r[1] <= np.linalg.norm(q - p) + t:
                continue
            if abs(e[2]) > 0.3:
                if min(p[2], q[2]) < X[2] - BELOW and W.column(j):
                    x[0].append(float(r[0]))
                elif max(p[2], q[2]) > X[2] + BELOW and w2 == "cięgno":
                    x[1].append(float(r[0]))
            elif i2 not in loaded or _height(m["els"][i2]) > _height(m["els"][i]) + 1e-6:
                x[1].append(float(r[0]))
        for i2, P, n in W.plates:
            h = [(q - a) @ n for q in P[0]]
            if abs(n[2]) > FLAT or min(q[2] for q in P[0]) > min(a[2], b[2]) - BELOW:
                continue
            ha, hb = (a - P[0][0]) @ n, (b - P[0][0]) @ n
            if abs(ha) <= t and abs(hb) <= t:
                whole = whole or _inside(P, n, (a + b) / 2)
            elif ha * hb <= t * t:
                q = a + (b - a) * min(max(ha / (ha - hb), 0.0), 1.0)
                if _inside(P, n, q):
                    put(q, 0)
        for _, q in W.solids:
            lo, hi = q.min(axis=0) - t, q.max(axis=0) + t
            if lo[2] < min(a[2], b[2]) - BELOW:
                z = np.linspace(0, L, 201)
                on = ((a + z[:, None] * d >= lo) & (a + z[:, None] * d <= hi)).all(axis=1)
                if on.all():
                    whole = True
                elif on.any():
                    x[0].append(float(z[on].mean()))
        if not whole:
            cuts[k] = (s, x)
    spans = []                                           # (bar, s0, s1 – along the element, the ends in space, the main support at its start / end, any)
    for k, (s, x) in cuts.items():
        i, a, b, _ = W.bars[k]
        L = float(np.linalg.norm(b - a))
        q = sorted({round(min(max(v, 0.0), L), 4) for v in x[0] + x[1]} | {0.0, round(L, 4)})
        q = [v for j, v in enumerate(q) if j == 0 or v - q[j - 1] > 0.05]
        P = lambda v: a + (b - a) * v / L
        is_ = lambda v, h: any(abs(v - w) < 0.06 for w in x[0] + (x[1] if h else []))
        spans += [dict(i=i, s=(s + p, s + r), a=P(p), b=P(r), sup=[(is_(p, 0), is_(p, 1)), (is_(r, 0), is_(r, 1))]) for p, r in zip(q[:-1], q[1:])]
    if not spans:
        return
    ends = [(k, e, s["ab"[e]]) for k, s in enumerate(spans) for e in (0, 1)]
    dirs = [(s["b"] - s["a"]) / np.linalg.norm(s["b"] - s["a"]) for s in spans]
    pairs = []                                           # (span, span, does a support lie between them: main, any)
    pos = {}
    for k, e, q in ends:
        pos.setdefault(tuple(np.round(q / 0.01).astype(int)), []).append((k, e))
    for v in pos.values():
        for n_, (k, e) in enumerate(v):
            for k2, e2 in v[n_ + 1:]:
                if k != k2 and abs(dirs[k] @ dirs[k2]) > 0.9:
                    sup = [spans[k]["sup"][e][h] or spans[k2]["sup"][e2][h] for h in (0, 1)]
                    pairs.append((k, k2, sup))
    seg2 = np.array([[s["a"][:2], s["b"][:2]] for s in spans])
    D = _direction(seg2)
    if abs(D[0, 0]) < math.cos(math.pi / 4) - 1e-9:
        D = np.array([-D[1], D[0]])
    lev = [_parts(len(spans), [(a, b) for a, b, s in pairs if not s[h]]) for h in (0, 1)]
    done = []
    Q = seg2 @ D.T
    for h in (0, 1):
        q = np.unique(lev[h])
        lo = np.array([Q[lev[h] == k].reshape(-1, 2).min(axis=0) for k in q])
        hi = np.array([Q[lev[h] == k].reshape(-1, 2).max(axis=0) for k in q])
        z = np.array([np.mean([spans[k]["a"][2] for k in np.nonzero(lev[h] == c)[0]]) for c in q])
        ax = (hi - lo).argmax(axis=1)
        at_ = lambda k: int(np.searchsorted(q, lev[h][k]))
        adj = []
        for a, b, s in pairs:
            a, b = at_(a), at_(b)
            if a != b:
                c = ax[a]
                adj.append((1e6, a, b, int(c), 1 if lo[b, c] + hi[b, c] > lo[a, c] + hi[a, c] else -1))
        for a in range(len(q)):                          # the parallel beams beside each other
            c = ax[a]
            ov = np.minimum(hi[:, c], hi[a, c]) - np.maximum(lo[:, c], lo[a, c])
            gap = lo[:, 1 - c] - hi[a, 1 - c]
            ok = np.nonzero((ax == c) & (ov > 0.3 * (hi[a, c] - lo[a, c])) & (gap > 0.05) & (np.abs(z - z[a]) < 0.6))[0]
            if len(ok):
                near = ok[gap[ok] < gap[ok].min() + 0.05]
                b = int(near[ov[near].argmax()])
                adj.append((float(ov[b]), a, b, int(1 - c), 1))
        done.append((q, _rows(len(q), adj)))
    comp = len(cells)
    by = [set() for _ in q]
    for _, a, b, *_ in adj:                              # (of the fine division – the last one)
        by[a].add(comp + b)
        by[b].add(comp + a)
    for c in np.unique(lev[1]):
        on = np.nonzero(lev[1] == c)[0]
        ix = [done[h][1][int(np.searchsorted(done[h][0], lev[h][on[0]]))] for h in (0, 1)]
        L = [float(np.linalg.norm(spans[k]["b"] - spans[k]["a"])) for k in on]
        big = spans[on[int(np.argmax(L))]]
        for k in on:
            bars.setdefault(spans[k]["i"], []).append((*spans[k]["s"], len(cells)))
        cells.append(dict(z=float((big["a"] + big["b"])[2] / 2), at=((big["a"] + big["b"]) / 2).tolist(), tris=np.zeros((0, 3, 3)), n=np.array([0, 0, 1.0]),
                          area=0.0, length=sum(L), ix=[ix[1], ix[0]], comp=comp, by=by[len(cells) - comp], loaded=True, rim=np.array([[spans[k]["a"], spans[k]["b"]] for k in on])))


def zones_at(p, Q):
    """The numbers of the zones at the points Q (n×3) of the view (0 – none within half a metre)."""
    Q = np.asarray(Q, float).reshape(-1, 3)
    best, out = np.full(len(Q), 0.5), np.zeros(len(Q), int)
    for n, c in p["cells"].items():
        if len(c["tris"]):
            N, T = c["n"] / np.linalg.norm(c["n"]), np.asarray(c["tris"], float)
            u, v = _frame(N)
            t, q = np.stack([T @ u, T @ v], axis=2), np.column_stack([Q @ u, Q @ v])[:, None, :]
            d = np.stack([(t[None, :, (k + 1) % 3, 0] - t[None, :, k, 0]) * (q[:, :, 1] - t[None, :, k, 1]) -
                          (t[None, :, (k + 1) % 3, 1] - t[None, :, k, 1]) * (q[:, :, 0] - t[None, :, k, 0]) for k in range(3)], axis=2)
            h = np.where(((d >= -1e-9).all(axis=2) | (d <= 1e-9).all(axis=2)).any(axis=1), np.abs((Q - T[0][0]) @ N), 1e9)
        else:
            h = np.array([min(_near_line(x, a, b) for a, b in c["rim"]) for x in Q])
        on = h < best - 1e-9
        best[on], out[on] = h[on], n
    return out


# ------------------------------------------------------------------------------------------------ names
def ranges(k):
    """1–3, 5."""
    k, out = sorted(k), []
    for x in k:
        if out and x == out[-1][1] + 1:
            out[-1][1] = x
        else:
            out.append([x, x])
    return ", ".join(str(a) if a == b else f"{a}, {b}" if b == a + 1 else f"{a}–{b}" for a, b in out)


def label(p, key):
    """„strefy 1, 3” (Polish)."""
    if p is None or key not in p["layouts"]:
        return ""
    return "strefy " + ranges(p["layouts"][key][0])


# ------------------------------------------------------------------------------------------------ the calculation
def compiled(m, out):
    """The data of the arrangements in the input of kayenn_fem (compile_model): the parts of the cases in the used arrangements."""
    p = of(m)
    use = list(dict.fromkeys(c["pat"] for c in m.get("combos") or () if c.get("pat")))
    if p is None or not use:
        return
    names = set(divided(m))
    out["pattern"] = dict(plates={i: (np.round(T, 6).tolist(), [int(x) for x in k]) for i, (T, k) in p["plates"].items()},
                          bars={i: [list(x) for x in v] for i, v in p["bars"].items()})
    need = {}
    for c, x in zip(m["combos"], out["combos"]):
        if c.get("pat") in p["layouts"]:
            for n in names & set(x["f"]):
                x["f"][n + MARK + c["pat"]] = x["f"].pop(n)
                need[(n, c["pat"])] = 1
    out["cases"] += [dict(name=n + MARK + k, gravity=0.0, of=n, zones=p["layouts"][k][0]) for n, k in need]


class Shares:
    """The parts of the loads of an element model in the zones (build_fe)."""

    def __init__(self, spec, md, fe):
        self.md, self.fe, self.p = md, fe, spec["pattern"]
        self.n = 1 + max([0, *(max(k) for _, k in self.p["plates"].values() if k), *(x[2] for v in self.p["bars"].values() for x in v)])
        self.shells, self.at = {}, {}
        for k, i in enumerate(fe.layer_of_shell):
            self.shells.setdefault(i, []).append(k)
        self.path = {i: g for i, *g in _paths(spec["geom"]) if i in self.p["bars"]}
        self.beam = np.zeros(len(fe.beams), np.int64)
        X = np.asarray(md.X, float)
        on = {}
        for si, (a, b, i) in enumerate(md.beams):
            if i in self.p["bars"]:
                on.setdefault(i, []).append((fe.seg_beam[si], a, b))
        self.ends = {}
        for i, L in on.items():
            s = K.along(*self.path[i], [(X[a] + X[b]) / 2 for _, a, b in L])
            for (bi, a, b), s_ in zip(L, s):
                z = next((c for p, q, c in self.p["bars"][i] if p - 1e-6 <= s_ <= q + 1e-6), 0)
                self.beam[bi] = z
                h = float(np.linalg.norm(X[b] - X[a]))
                for n in (a, b, *(fe.bar_node(bi, x) for x in (a, b))):
                    self.ends.setdefault(i, {}).setdefault(int(n), {})[z] = h

    def nodes(self, i):
        """{node: the shares of the zones} of the loads of the element i – None: it is not divided."""
        if i in self.at:
            return self.at[i]
        d = None
        if i in self.p["plates"] and self.p["plates"][i][0] and i in self.shells:
            d = self._plate(i)
        elif i in self.ends:
            d = {}
            for n, q in self.ends[i].items():
                w = np.zeros(self.n)
                for z, h in q.items():
                    w[z] += h
                d[n] = w / w.sum()
        self.at[i] = d
        return d

    def _plate(self, i):
        """The zones of a node by the areas of the elements around it (an element across the border of zones – by its parts)."""
        fe = self.fe
        T, cell = np.asarray(self.p["plates"][i][0], float), np.asarray(self.p["plates"][i][1], np.int64)
        c = T.reshape(-1, 3).mean(axis=0)
        _, sv, vt = np.linalg.svd(T.reshape(-1, 3) - c, full_matrices=False)
        ax = vt[:2].T
        T2 = (T - c) @ ax
        nd = np.array([(*n, n[2]) if len(n) == 3 else n for n in (fe.shells[k]["n"] for k in self.shells[i])], np.int64)
        X = np.asarray(fe.X, float)
        Q = (X[nd] - c) @ ax
        r = Q[:, 2] - Q[:, 0], Q[:, 3] - Q[:, 1]
        A = 0.5 * np.abs(r[0][:, 0] * r[1][:, 1] - r[0][:, 1] * r[1][:, 0])

        def zone(P):
            z = np.full(len(P), -1)
            for t, k in zip(T2, cell):
                ok = np.nonzero((z < 0) & (P >= t.min(axis=0) - 1e-9).all(axis=1) & (P <= t.max(axis=0) + 1e-9).all(axis=1))[0]
                if len(ok):
                    q = P[ok]
                    d = np.stack([(t[(s + 1) % 3][0] - t[s][0]) * (q[:, 1] - t[s][1]) - (t[(s + 1) % 3][1] - t[s][1]) * (q[:, 0] - t[s][0]) for s in range(3)])
                    z[ok[(d.min(axis=0) >= -1e-9) | (d.max(axis=0) <= 1e-9)]] = k
            return np.maximum(z, 0)
        m = Q.mean(axis=1)
        z = np.column_stack([zone(m), *(zone(m + 0.999 * (Q[:, k] - m)) for k in range(4))])
        W = np.zeros((len(Q), self.n))
        one = (z == z[:, :1]).all(axis=1)
        W[np.nonzero(one)[0], z[one, 0]] = 1.0
        mix = np.nonzero(~one)[0]
        if len(mix):
            g = (np.arange(8) + 0.5) / 8
            a, b = (x.reshape(-1) for x in np.meshgrid(g, g))
            N = np.stack([(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b], axis=1)
            tri = nd[mix, 2] == nd[mix, 3]
            w = np.where(tri[:, None], (1 - b)[None], 1.0)   # (a triangle as a folded quadrilateral)
            zz = zone(np.einsum("pk,ekc->epc", N, Q[mix]).reshape(-1, 2)).reshape(len(mix), -1)
            for p in range(64):
                np.add.at(W, (mix, zz[:, p]), w[:, p])
            W[mix] /= W[mix].sum(axis=1, keepdims=True)
        used, inv = np.unique(nd, return_inverse=True)
        inv = inv.reshape(nd.shape)
        S = np.zeros((len(used), self.n))
        last = nd[:, 2] == nd[:, 3]
        for k in range(4):
            v = (W * A[:, None])[~last] if k == 3 else W * A[:, None]
            np.add.at(S, inv[:, k][~last] if k == 3 else inv[:, k], v)
        S /= np.maximum(S.sum(axis=1, keepdims=True), 1e-300)
        return {int(n): s for n, s in zip(used, S)}

    def part(self, lc, name, zones):
        """The load case lc in the zones (what is not divided – whole)."""
        out = K.LoadCase(name, 0.0)
        out.temp, out.heat, out.water, out.part = lc.temp, lc.heat, lc.water, True
        on = np.zeros(self.n, bool)
        on[[z for z in zones if z < self.n]] = True
        on[0] = True
        out.beam_q = [x for x in lc.beam_q if on[self.beam[x[0]]]]
        out.beam_lin = [x for x in lc.beam_lin if on[self.beam[x[0]]]]
        out.shell_q = list(lc.shell_q)
        for src, d in lc.of.items():
            q = self.nodes(src)
            out.src = src
            for n, v in d.items():
                f = 1.0 if q is None or n not in q else float(q[n][on].sum())
                if f:
                    out.add_force(n, np.asarray(v) * f)
                    if (src, n) in lc.points:
                        out.points[src, n] = lc.points[src, n] * f
        return out


def _paths(geo):
    """(element, its points, closed) of the lines of the geometry."""
    for i, a, b in geo["lines"]:
        yield i, [a, b], False
    for i, p, c in geo["polys"]:
        yield i, p, c
