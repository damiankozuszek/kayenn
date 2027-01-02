"""The cracks as continuous lines (no Qt): traced from element to element along the surface of the mesh, broken a little like a
lightning, as wide as the crack opens. Every point of a line = weights of the three nodes of a triangle, so it stays in the surface and
follows its deformation.

The elements give the normal of the crack and its width; the direction between them – from the mean tensor of the normals at the nodes, weighted by
the width (the sign of a normal has no meaning). The lines start at the widest places, keep a distance from each other and run into one
another where they meet. They show where the cracks run and how wide they are, not their exact number."""
import math

import numpy as np

SHARE = 0.06        # a crack nearly parallel to the surface (the squared sine of the angle) is not seen on it
TURN = 0.3          # the cosine of the sharpest turn of a line between two elements
JAG = 0.34          # the sideways steps of a line to their length
TAPER = 0.8         # the ends of a line get thinner over this part of the distance of the lines
THICK = 0.65        # the widest crack drawn – to the distance of the lines


def strain_shells(X, N, U):
    """The membrane strain at the centres of the plates N (n×4, −1 – no fourth node): the displacement gradient n×3×3 (∂u_i/∂x_j in the plane), the areas."""
    tri = N[:, 3] < 0
    Q = np.where(N >= 0, N, N[:, :1])
    P, V = X[Q], U[Q]
    # the vectors between the middles of the opposite edges (a triangle – two of its edges)
    a = np.where(tri[:, None], P[:, 1] - P[:, 0], (P[:, 1] + P[:, 2] - P[:, 0] - P[:, 3]) / 2)
    b = np.where(tri[:, None], P[:, 2] - P[:, 0], (P[:, 2] + P[:, 3] - P[:, 0] - P[:, 1]) / 2)
    da = np.where(tri[:, None], V[:, 1] - V[:, 0], (V[:, 1] + V[:, 2] - V[:, 0] - V[:, 3]) / 2)
    db = np.where(tri[:, None], V[:, 2] - V[:, 0], (V[:, 2] + V[:, 3] - V[:, 0] - V[:, 1]) / 2)
    n = np.cross(a, b)
    A = np.maximum(np.linalg.norm(n, axis=1), 1e-300)
    n = n / A[:, None]
    ra, rb = np.cross(b, n) / A[:, None], np.cross(n, a) / A[:, None]          # (the dual vectors)
    return np.einsum("ni,nj->nij", da, ra) + np.einsum("ni,nj->nij", db, rb), np.where(tri, A / 2, A)


def strain_tets(X, T, U):
    """The displacement gradient at the centres of TET10 (n×3×3), their volumes."""
    E = ((0, 1), (1, 2), (2, 0), (0, 3), (2, 3), (1, 3))
    P = X[T[:, :4]]
    J = P[:, 1:] - P[:, :1]
    g = np.swapaxes(np.linalg.inv(J), 1, 2)              # the gradients of the coordinates 1, 2, 3
    g = np.concatenate([-g.sum(axis=1, keepdims=True), g], axis=1)
    H = np.zeros((len(T), 3, 3))
    for m, (i, j) in enumerate(E):                       # (at the centre the corner functions have no gradient)
        H += np.einsum("ni,nj->nij", U[T[:, 4 + m]], g[:, i] + g[:, j])
    return H, np.abs(np.linalg.det(J)) / 6


def opening(H, V, size):
    """The width of the cracks with the normals V (n×k×3): the strain across × the size of the element."""
    return np.maximum(np.einsum("nki,nij,nkj->nk", V, H, V), 0.0) * size[:, None]


class Surface:
    """Triangles (nodes T n×3 of X) of the patches grp, as the plain lists the tracing walks through."""

    def __init__(self, X, T, grp):
        self.X, self.T = np.asarray(X, float), np.asarray(T, np.int64)
        P = self.X[self.T]
        e1 = P[:, 1] - P[:, 0]
        n = np.cross(e1, P[:, 2] - P[:, 0])
        A = np.maximum(np.linalg.norm(n, axis=1), 1e-300)
        self.area, self.n = A / 2, n / A[:, None]
        e1 = e1 / np.maximum(np.linalg.norm(e1, axis=1), 1e-300)[:, None]
        self.E = np.stack([e1, np.cross(self.n, e1)], axis=1)
        # the gradients of the three weights in the plane of the triangle
        g = np.stack([np.cross(self.n, P[:, (k + 2) % 3] - P[:, (k + 1) % 3]) for k in range(3)], axis=1) / A[:, None, None]
        self.g = np.einsum("nki,nai->nka", g, self.E)
        # the nodes of every patch on their own, the neighbour over every edge (k – the one opposite to the corner k)
        m = int(self.T.max()) + 1 if len(self.T) else 1
        self.key, k = np.unique(np.asarray(grp, np.int64)[:, None] * m + self.T, return_inverse=True)
        self.K = k.reshape(-1, 3)
        e = np.sort(np.stack([self.K[:, [1, 2]], self.K[:, [2, 0]], self.K[:, [0, 1]]], axis=1).reshape(-1, 2), axis=1)
        _, inv, cnt = np.unique(e[:, 0] * (len(self.key) + 1) + e[:, 1], return_inverse=True, return_counts=True)
        o = np.argsort(inv, kind="stable")
        o = o[cnt[inv[o]] == 2].reshape(-1, 2)
        self.nb = np.full(len(e), -1)
        self.nb[o[:, 0]], self.nb[o[:, 1]] = o[:, 1] // 3, o[:, 0] // 3
        self.nb = self.nb.reshape(-1, 3)
        # an edge of the surface where it turns: a point of the line has to stay there
        t = np.repeat(np.arange(len(self.T)), 3).reshape(-1, 3)
        self.fold = (self.nb >= 0) & (np.einsum("nki,nki->nk", self.n[t], self.n[self.nb]) < 0.999)


def trace(S, normal, width, on, sep, gap, most=4000):
    """The lines on the surface S: normal (n×3), width (n), on – the cracked ones; sep – the distance of the lines, gap – the longest piece
    without a crack a line goes over. A list of (triangles, weights k×3, widths)."""
    normal, width, on = np.asarray(normal, float), np.asarray(width, float), np.asarray(on, bool)
    if not on.any():
        return []
    s2 = 1 - np.einsum("ni,ni->n", normal, S.n) ** 2
    on = on & (s2 > SHARE)
    w = S.area[on]
    wt = w * (width[on] + 1e-3 * max(float(width[on].max(initial=0.0)), 1e-9))
    k = S.K[on]
    M, W, A = np.zeros((len(S.key), 3, 3)), np.zeros(len(S.key)), np.zeros(len(S.key))
    NN = np.einsum("ni,nj->nij", normal[on], normal[on])
    for c in range(3):
        np.add.at(M, k[:, c], NN * wt[:, None, None])
        np.add.at(W, k[:, c], w * width[on])
        np.add.at(A, k[:, c], w)
    W = W / np.maximum(A, 1e-300)
    # the tensors of the corners in the plane of every triangle: a cos 2φ, sin 2φ part
    Q = np.einsum("nai,ncij,nbj->ncab", S.E, M[S.K], S.E)
    tc, ts = (Q[:, :, 0, 0] - Q[:, :, 1, 1]).tolist(), (2 * Q[:, :, 0, 1]).tolist()
    nb, g, K, E, ok = S.nb.tolist(), S.g.tolist(), S.K.tolist(), S.E.tolist(), on.tolist()
    P = S.X[S.T].tolist()
    far, near = sep * sep, 0.55 * sep
    cells = {}                                           # the points of the lines drawn: the place → [(x, y, z, line, way, triangle, weights)]

    def cell(x, y, z):
        return int(x // sep), int(y // sep), int(z // sep)

    def around(x, y, z):
        i, j, k_ = cell(x, y, z)
        for a in (i - 1, i, i + 1):
            for b in (j - 1, j, j + 1):
                for c in (k_ - 1, k_, k_ + 1):
                    yield from cells.get((a, b, c), ())

    def at(t, b):
        p, q, r = P[t]
        return [b[0] * p[i] + b[1] * q[i] + b[2] * r[i] for i in range(3)]

    def way_at(t, b, h):
        """The direction of the crack in the triangle t, on the side of h; None – it turns too much."""
        c, s = sum(x * y for x, y in zip(b, tc[t])), sum(x * y for x, y in zip(b, ts[t]))
        if c * c + s * s < 1e-60:
            return h
        f = 0.5 * math.atan2(s, c)
        d = (-math.sin(f), math.cos(f))
        if h is None:
            return d
        q = d[0] * h[0] + d[1] * h[1]
        return None if abs(q) < TURN else d if q > 0 else (-d[0], -d[1])

    def leave(t, b, d):
        """How far to the edge of the triangle, which one."""
        best, e = 1e300, -1
        for i in range(3):
            v = g[t][i][0] * d[0] + g[t][i][1] * d[1]
            if v < -1e-12 and -b[i] / v < best:
                best, e = -b[i] / v, i
        return max(best, 0.0), e

    def go(t, b, h3, line, sgn):
        """One half of a line from its seed."""
        out, way, dry, good = [], 0.0, 0.0, 0
        for _ in range(3000):
            h = (sum(x * y for x, y in zip(h3, E[t][0])), sum(x * y for x, y in zip(h3, E[t][1])))
            n_ = math.hypot(*h)
            if n_ < 0.2:
                break
            h = (h[0] / n_, h[1] / n_)
            d = way_at(t, b, h)
            if d is None:
                break
            s, e = leave(t, b, d)
            m = [b[i] + 0.5 * s * (g[t][i][0] * d[0] + g[t][i][1] * d[1]) for i in range(3)]
            d = way_at(t, m, d) or d                     # (the direction in the middle of the way)
            s, e = leave(t, b, d)
            if e < 0:
                break
            b = [max(b[i] + s * (g[t][i][0] * d[0] + g[t][i][1] * d[1]), 0.0) for i in range(3)]
            b[e] = 0.0
            q = sum(b)
            b = [max(x / q, 1e-6) if i != e else 0.0 for i, x in enumerate(b)]      # (never exactly through a node)
            way += s
            p = at(t, b)
            out.append((t, b, p, sgn * way))
            dry = 0.0 if ok[t] else dry + s
            if ok[t]:
                good = len(out)
            elif dry > gap:
                break
            h3 = [d[0] * E[t][0][i] + d[1] * E[t][1][i] for i in range(3)]
            # near another line: into it when it is ahead
            hit = None
            for x, y, z, l_, a, t_, b_ in around(*p):
                r = math.dist(p, (x, y, z))
                if r < near and (l_ != line or abs(a - sgn * way) > 3 * sep):
                    f = ((x - p[0]) * h3[0] + (y - p[1]) * h3[1] + (z - p[2]) * h3[2]) / max(r, 1e-12)
                    if hit is None or r - 0.5 * f * sep < hit[0]:
                        hit = r - 0.5 * f * sep, f, t_, b_, (x, y, z), r
            if hit:
                if hit[1] > 0.35 and good == len(out):
                    out.append((hit[2], hit[3], hit[4], sgn * (way + hit[5])))
                    good = len(out)
                break
            cells.setdefault(cell(*p), []).append((*p, line, sgn * way, t, b))      # (also for the line itself – a closed one ends where it began)
            u = nb[t][e]
            if u < 0:
                break
            have = {K[t][i]: b[i] for i in range(3)}
            b, t = [have.get(c, 0.0) for c in K[u]], u
        return out[:good]

    C = S.X[S.T].mean(axis=1)
    idx = np.nonzero(on)[0]
    lines = []
    for t in idx[np.argsort(-width[idx], kind="stable")].tolist():
        c = C[t].tolist()
        if any((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2 < far for x, y, z, *_ in around(*c)):
            continue
        b = [1 / 3] * 3
        d = way_at(t, b, None)
        if d is None:
            continue
        h3 = [d[0] * E[t][0][i] + d[1] * E[t][1][i] for i in range(3)]
        n, seed = len(lines), (t, b, c, 0.0)
        one = go(t, b, h3, n, 1.0)
        cells.setdefault(cell(*c), []).append((*c, n, 0.0, t, b))
        L = one[::-1] + [seed] + go(t, b, [-x for x in h3], n, -1.0)
        # long steps in large elements: points between, so that the others see the line
        for p, q in zip(L, L[1:]):
            m = int(math.dist(p[2], q[2]) / (0.4 * sep))
            for i in range(1, m + 1):
                f = i / (m + 1)
                x = [p[2][j] + f * (q[2][j] - p[2][j]) for j in range(3)]
                r = p if f < 0.5 else q
                cells.setdefault(cell(*x), []).append((*x, n, p[3] + f * (q[3] - p[3]), r[0], r[1]))
        if len(L) > 1:
            T, B = np.array([z[0] for z in L]), np.array([z[1] for z in L])
            if abs(L[0][3] - L[-1][3]) > 0.5 * sep:
                q = B * (A[S.K[T]] > 0)                  # (a node with no crack around does not make the line thinner)
                lines.append((T, B, (q * W[S.K[T]]).sum(axis=1) / np.maximum(q.sum(axis=1), 1e-9)))
        if len(lines) >= most:
            break
    return lines


def jagged(S, lines, step):
    """The lines broken like a lightning with steps about `step` long: (the nodes n×3, their weights n×3, the widths, the normals of the surface, the first
    point of every line, the last one is the end). The same lines – always the same picture."""
    N, B, W, R, first = [], [], [], [], [0]
    for k, (T, b, w) in enumerate(lines):
        P = np.einsum("ij,ijk->ik", b, S.X[S.T[T]])
        L = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        m = max(int(round(L[-1] / step)), 2)
        rnd = np.random.default_rng(7919 * k + len(T))
        s = (np.arange(m + 1) + np.concatenate([[0.0], rnd.uniform(-0.28, 0.28, m - 1), [0.0]])) * L[-1] / m
        edge = np.array([t != u and abs(S.n[t] @ S.n[u]) < 0.999 for t, u in zip(T[:-1], T[1:])] + [False])
        edge[[0, -1]] = False
        s = np.union1d(s, L[edge])                       # (a fold of the surface – the line bends exactly there)
        # every point in the triangle of the piece it lies on: a piece i–i+1 lies in the triangle of one of its ends
        i = np.clip(np.searchsorted(L, s, side="right") - 1, 0, len(T) - 2)
        f = np.clip((s - L[i]) / np.maximum(L[i + 1] - L[i], 1e-300), 0.0, 1.0)[:, None]
        p = P[i] * (1 - f) + P[i + 1] * f
        ww = w[i] * (1 - f[:, 0]) + w[i + 1] * f[:, 0]
        mid = (P[i] + P[i + 1]) / 2
        t = np.where(_out(S, T[i], mid) <= _out(S, T[i + 1], mid), T[i], T[i + 1])
        d = np.gradient(p, axis=0)
        v = np.cross(S.n[t], d)
        v = v / np.maximum(np.linalg.norm(v, axis=1), 1e-300)[:, None]
        sgn = np.where(np.arange(len(s)) % 2, 1.0, -1.0) * rnd.uniform(0.15, 1.0, len(s)) * JAG * step
        sgn[[0, -1]] = 0.0
        sgn[np.isin(s, L[edge])] = 0.0
        # the sideways step stays in the surface: in its triangle, or the one behind the edge lying in the same plane
        q = p + v * sgn[:, None]
        c = _weights(S, t, q)
        for _ in range(4):
            e = np.argmin(c, axis=1)
            u = S.nb[t, e]
            go = (c[np.arange(len(t)), e] < -1e-9) & (u >= 0) & ~S.fold[t, e]
            if not go.any():
                break
            t = np.where(go, u, t)
            c = _weights(S, t, q)
        c = np.maximum(c, 0.0)
        c /= c.sum(axis=1, keepdims=True)
        N.append(S.T[t])
        B.append(c)
        W.append(ww)
        R.append(S.n[t])
        first.append(first[-1] + len(t))
    if not N:
        return np.zeros((0, 3), int), np.zeros((0, 3)), np.zeros(0), np.zeros((0, 3)), np.array([0])
    return np.concatenate(N), np.concatenate(B), np.concatenate(W), np.concatenate(R), np.array(first)


def _weights(S, t, p):
    """The weights of the points p in the triangles t (negative – outside)."""
    d = np.einsum("nai,ni->na", S.E[t], p - S.X[S.T[t, 0]])
    c = np.einsum("nka,na->nk", S.g[t], d)
    c[:, 0] += 1.0
    return c


def _out(S, t, p):
    """How far the points p are from lying in the triangles t (weights outside + the distance from the plane)."""
    return np.maximum(-_weights(S, t, p).min(axis=1), 0.0) + np.abs(np.einsum("ni,ni->n", S.n[t], p - S.X[S.T[t, 0]])) / np.sqrt(S.area[t])


def ribbons(P0, P1, W, R, first, scale, taper):
    """The lines as bands in the surface, `scale` metres wide per unit of the width: P0 – the points of the model, P1 – the drawn (deformed) ones,
    the ends thinner over `taper`. (the triangles on P1, the same on P0, the pairs of points of the pieces)."""
    n = len(P0)
    a = np.ones(n, bool)
    a[first[1:] - 1] = False                             # (the last point of a line begins no piece)
    a = np.nonzero(a)[0] if n else np.zeros(0, int)
    if not len(a):
        return np.zeros((0, 3)), np.zeros((0, 3)), a
    d = np.linalg.norm(P0[a + 1] - P0[a], axis=1)
    way = np.zeros(n)
    way[a + 1] = d
    way = np.cumsum(way)
    k = np.repeat(np.arange(len(first) - 1), np.diff(first))
    s, e = way - way[first[:-1]][k], way[first[1:] - 1][k] - way
    half = 0.5 * scale * W * np.clip(np.minimum(s, e) / np.maximum(np.minimum(taper, (s + e) / 3), 1e-300), 0.0, 1.0)
    t = np.zeros((n, 3))
    u = (P0[a + 1] - P0[a]) / np.maximum(d, 1e-300)[:, None]
    t[a] += u
    t[a + 1] += u
    v = np.cross(R, t)
    v = v / np.maximum(np.linalg.norm(v, axis=1), 1e-300)[:, None] * half[:, None]
    i = np.stack([a, a, a + 1, a, a + 1, a + 1], axis=1).reshape(-1)
    sg = np.tile([1.0, -1.0, -1.0, 1.0, -1.0, 1.0], len(a))[:, None]
    off = v[i] * sg
    return P1[i] + off, P0[i] + off, a
