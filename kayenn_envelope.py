"""The outer surface of a model of the structure for the computed wind and snow (kayenn_cfd), and the loads from that surface put
on the elements (no Qt).

The surface: triangles grouped in flat panels – the claddings, the plates and the solids of the model. The loads: forces at the points
of the surface; every cladding and plate takes its own. They are kept in the model as `parts` of the kind "map" (kayenn_clad makes
of those on the claddings loads on the bars):
  a surface – o, du, dv – the corner and the sides of the cells, n = [nu, nv], dir – the direction, q – the load [kN/m²] over the part a of
         every cell covered by the element
  a bar – n – the number of equal pieces, q – 3 components of the load of each [kN/m]"""

import base64
import math
import zlib

import numpy as np

import kayenn_fem as K
import kayenn_model as M

FemError = K.FemError
SOIL = "grunt"


# ------------------------------------------------------------------------------------------------ packed numbers
def pack(a):
    """An array as a short text: 16-bit integers of a scale."""
    a = np.asarray(a, float)
    top = float(np.max(np.abs(a))) if a.size else 0.0
    s = float(f"{top / 32000:.6g}") if top > 0 else 1.0
    return [s, base64.b64encode(zlib.compress(np.round(a.reshape(-1) / s).astype("<i2").tobytes(), 9)).decode()]


def unpack(p):
    return np.frombuffer(zlib.decompress(base64.b64decode(p[1])), "<i2").astype(float) * p[0]


# ------------------------------------------------------------------------------------------------ the surface
def cell_size(S, d=0.0, n=80):
    """The cells of the loads on the plates: not finer than the cells d of the flow, about n of them along the model."""
    return round(float(max(d, 24.0 / n, S.size / n)), 3)


class Surface:
    """tri (n, 3, 3), panel (n) – the number of its flat panel, on – the element of every panel (None – the cladding), nrm – the
    normals of the panels, ground – the level of the terrain."""

    bars = None                                           # (kayenn_windbar.Bars – those with a wind of their own)

    def __init__(self, faces, ground, empty=False):
        """faces – [(element or None, [triangles of a flat face])]."""
        T, pan, on, nrm = [], [], [], []
        for e, tr in faces:
            tr = np.asarray(tr, float).reshape(-1, 3, 3)
            c = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
            a = np.linalg.norm(c, axis=1)
            ok = a > 1e-8
            if not ok.any() or tr[..., 2].max() <= ground + 0.02:      # (a floor on the ground)
                continue
            tr, c = tr[ok], c[ok]
            n = c[np.argmax(a[ok])]
            n = n / np.linalg.norm(n)
            back = c @ n < 0
            tr[back] = tr[back][:, ::-1]
            T.append(tr)
            pan += [len(on)] * len(tr)
            on.append(e)
            nrm.append(n)
        self.ground = float(ground)
        if not T and empty:
            self.tri, self.panel, self.on, self.nrm = np.zeros((0, 3, 3)), np.zeros(0, int), [], np.zeros((0, 3))
            self.area, self.out = np.zeros(0), np.zeros(0)
            return
        if not T:
            raise FemError("model nie ma powierzchni, na które może działać wiatr albo śnieg")
        self.tri, self.panel, self.on, self.nrm = np.vstack(T), np.array(pan), on, np.array(nrm)
        self.area = np.linalg.norm(np.cross(self.tri[:, 1] - self.tri[:, 0], self.tri[:, 2] - self.tri[:, 0]), axis=1) / 2
        # +1 – the normal of the panel points out of the building (WindField knows it better)
        P = self.tri.reshape(-1, 3)
        mid = (P.min(axis=0) + P.max(axis=0)) / 2
        mid[2] = ground + 0.3 * (P[:, 2].max() - ground)
        c = np.array([np.average(self.tri[self.panel == k].mean(axis=1), axis=0, weights=self.area[self.panel == k])
                      for k in range(len(on))])
        self.out = np.where(np.einsum("ij,ij->i", c - mid, self.nrm) < 0, -1.0, 1.0)

    def points(self):
        return np.vstack([self.tri.reshape(-1, 3)] + ([self.bars.a, self.bars.b] if self.bars is not None else []))

    @property
    def top(self):
        return float(self.points()[:, 2].max())

    @property
    def size(self):
        return float(np.ptp(self.points(), axis=0).max())

    def bar_sig(self):
        B = self.bars
        return None if B is None else (B.a.tobytes(), B.b.tobytes(), B.axes.tobytes(), tuple(B.kind), tuple(B.h), tuple(B.w), tuple(B.k))

    def samples(self, step):
        """Points spread over the surface at most about `step` apart: (points, areas, panels)."""
        if not len(self.tri):
            return np.zeros((0, 3)), np.zeros(0), np.zeros(0, int)
        P, A, W = [], [], []
        side = np.linalg.norm(self.tri - np.roll(self.tri, 1, axis=1), axis=2).max(axis=1)
        k = np.maximum(np.ceil(side / step).astype(int), 1)
        for n in np.unique(k):
            i = np.nonzero(k == n)[0]
            b = [(a + 1 / 3, c + 1 / 3) for a in range(n) for c in range(n - a)] + \
                [(a + 2 / 3, c + 2 / 3) for a in range(n - 1) for c in range(n - 1 - a)]
            b = np.array(b) / n
            t = self.tri[i]
            P.append((t[:, None, 0] + b[None, :, :1] * (t[:, 1] - t[:, 0])[:, None] + b[None, :, 1:] * (t[:, 2] - t[:, 0])[:, None])
                     .reshape(-1, 3))
            A.append(np.repeat(self.area[i] / n ** 2, len(b)))
            W.append(np.repeat(self.panel[i], len(b)))
        return np.vstack(P), np.concatenate(A), np.concatenate(W)

    def pieces(self, step):
        """The small triangles whose centres are the points of samples(step)."""
        if not len(self.tri):
            return np.zeros((0, 3, 3))
        T = []
        side = np.linalg.norm(self.tri - np.roll(self.tri, 1, axis=1), axis=2).max(axis=1)
        k = np.maximum(np.ceil(side / step).astype(int), 1)
        for n in np.unique(k):
            b = [((a, c), (a + 1, c), (a, c + 1)) for a in range(n) for c in range(n - a)] + \
                [((a + 1, c + 1), (a, c + 1), (a + 1, c)) for a in range(n - 1) for c in range(n - 1 - a)]
            b = np.array(b, float) / n                       # (pieces, corners, 2)
            t = self.tri[k == n]
            T.append((t[:, None, None, 0] + b[None, ..., :1] * (t[:, 1] - t[:, 0])[:, None, None] +
                      b[None, ..., 1:] * (t[:, 2] - t[:, 0])[:, None, None]).reshape(-1, 3, 3))
        return np.vstack(T)


def ground_level(m, els=None):
    """The lowest point of the bars and plates (without them – of the solids)."""
    for roles in (("pręty", "płyty"), ("bryły",)):
        z = [q[2] for i in (els or m["els"]) if m["els"][i].get("role") in roles for q in M.points(m["els"][i])]
        if z:
            return float(min(z))
    raise FemError("model jest pusty")


def _openings(m):
    return [[[float(c) for c in q] for q in lp] for e in m["els"].values() if e.get("role") == "otwory"
            for lp in (e["p"] if e["g"] == "face" else [e["p"]] if e["g"] == "line" else [])]


def plate_faces(m, els, closed=True):
    """The plates; closed – the openings (windows, gates) as if shut."""
    from ezdxf.math.triangulation import mapbox_earcut_2d
    out, holes = [], [] if closed else _openings(m)
    for i in els:
        e = m["els"][i]
        clad = e.get("role") == M.CLAD
        lp = e["p"] if e["g"] == "face" else [e["p"]]
        c, n, u, v, _ = K._plane(lp[0])
        f = lambda Q: [(float((np.asarray(q, float) - c) @ u), float((np.asarray(q, float) - c) @ v)) for q in Q]
        o = f(lp[0])
        cut = []
        if not closed:
            cut = [f(h) for h in lp[1:]] + [f(h) for h in (() if clad else holes) if max(abs(float((np.asarray(q) - c) @ n)) for q in h) < 0.02 and
                                            all(K._inside2d(q, o) for q in f(h))]
        t = mapbox_earcut_2d(o, cut or None)
        out.append((i, [[(c + p[0] * u + p[1] * v).tolist() for p in q] for q in t]))
    return out


def solid_faces(m, els):
    from ezdxf.math.triangulation import mapbox_earcut_3d
    import kayenn_brep as kb
    out = []
    for i in els:
        e = m["els"][i]
        F = e["p"] if e["g"] == "solid" else kb.display(K._kayenn_mesh(), M._brep(e))["faces"]
        for f in F:
            t = mapbox_earcut_3d([tuple(p) for p in f[0]], [[tuple(p) for p in h] for h in f[1:]] or None)
            out.append((None, [[list(p) for p in q] for q in t]))
    return out


def _bars(m, els):
    """The straight parts of the bars (a, b)."""
    out = []
    for i in els:
        P, _ = M._path(m["els"][i])
        out += [(i, np.asarray(a, float), np.asarray(b, float)) for a, b in zip(P[:-1], P[1:]) if math.dist(a, b) > 1e-6]
    return out


def cladding(m, els, ground, step=None, walls=True):
    """The faces of a cladding stretched over the bars: the roof over the highest of them, the walls from its outline to the
    ground."""
    from scipy.spatial import Delaunay
    segs = _bars(m, els)
    if not segs:
        raise FemError("model nie ma prętów, na których można rozpiąć obudowę")
    A, B = np.array([s[1] for s in segs]), np.array([s[2] for s in segs])
    lo, hi = np.minimum(A, B).min(axis=0), np.maximum(A, B).max(axis=0)
    size = float(max(hi[0] - lo[0], hi[1] - lo[1]))
    step = step or min(max(size / 45, 0.4), 2.0)
    d = B - A
    plan = np.hypot(d[:, 0], d[:, 1])
    slope = np.degrees(np.arctan2(np.abs(d[:, 2]), plan))
    ends = {}
    for k in range(len(segs)):                           # the joints with sloping bars: valleys, trusses – not a floor
        if 1.0 < slope[k] < 75.0:
            for q in (A[k], B[k]):
                ends[tuple(np.round(q, 2))] = True
    P, flat = [], []
    for k in range(len(segs)):
        n = max(int(math.ceil(plan[k] / step - 1e-6)), 1)
        q = A[k] + np.linspace(0, 1, n + 1)[:, None] * d[k]
        P.append(q)
        level = slope[k] <= 1.0 and not (tuple(np.round(A[k], 2)) in ends or tuple(np.round(B[k], 2)) in ends)
        flat.append(np.full(len(q), level))
    P, flat = np.vstack(P), np.concatenate(flat)
    # the highest point of every place in plan
    key = np.round(P[:, :2] / 0.05).astype(np.int64)
    o = np.lexsort((-P[:, 2], key[:, 1], key[:, 0]))
    first = np.concatenate(([True], np.any(np.diff(key[o], axis=0) != 0, axis=1)))
    P, flat = P[o[first]], flat[o[first]]
    keep = np.ones(len(P), bool)
    # a bar over it: covered
    big = plan > 1e-3
    a, e, l2 = A[big], d[big], plan[big] ** 2
    for k in range(0, len(P), 2000):
        q = P[k:k + 2000]
        t = ((q[:, None, 0] - a[None, :, 0]) * e[:, 0] + (q[:, None, 1] - a[None, :, 1]) * e[:, 1]) / l2
        t = np.clip(t, 0, 1)
        far = np.hypot(a[None, :, 0] + t * e[:, 0] - q[:, None, 0], a[None, :, 1] + t * e[:, 1] - q[:, None, 1])
        up = a[None, :, 2] + t * e[:, 2] - q[:, None, 2]
        keep[k:k + 2000] &= ~np.any((far < 0.25 * step) & (up > 0.3), axis=1)
    # a floor: a level bar with higher ones on every side
    top = P[keep]
    for k in np.nonzero(keep & flat)[0]:
        q = top[top[:, 2] > P[k, 2] + 1.0]
        if len(q) < 3:
            continue
        w = np.sort(np.arctan2(q[:, 1] - P[k, 1], q[:, 0] - P[k, 0]))
        if max(float(np.max(np.diff(w), initial=0.0)), float(w[0] + 2 * math.pi - w[-1])) < math.pi - 0.02:
            keep[k] = False
    P = P[keep]
    if len(P) < 3 or np.linalg.matrix_rank(P[:, :2] - P[:, :2].mean(axis=0), tol=0.05 * size) < 2:
        raise FemError("pręty modelu leżą w rzucie na jednej linii – nie da się rozpiąć na nich dachu")
    T = Delaunay(P[:, :2] - P[:, :2].mean(axis=0)).simplices
    x = P[T][:, :, :2]
    s = [np.linalg.norm(x[:, (k + 1) % 3] - x[:, (k + 2) % 3], axis=1) for k in range(3)]
    ar = np.abs((x[:, 1, 0] - x[:, 0, 0]) * (x[:, 2, 1] - x[:, 0, 1]) - (x[:, 1, 1] - x[:, 0, 1]) * (x[:, 2, 0] - x[:, 0, 0])) / 2
    good = ar > 1e-4 * step * step
    T, s, ar = T[good], [q[good] for q in s], ar[good]
    R = s[0] * s[1] * s[2] / (4 * ar)
    lim = np.unique(np.round(np.sort(R), 6))
    i, j = 0, len(lim) - 1
    while i < j:                                         # the smallest alpha shape in one piece without holes
        k = (i + j) // 2
        if _whole(T[R <= lim[k] * (1 + 1e-6)], len(P)):
            j = k
        else:
            i = k + 1
    T = T[R <= lim[j] * (1 + 1e-6)]
    # flat panels of the roof
    faces = _panels(P, T)
    if walls:
        E = np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
        E, n = np.unique(E, axis=0, return_counts=True)
        by = {}
        for a_, b_ in E[n == 1]:
            p, q = P[a_], P[b_]
            if min(p[2], q[2]) <= ground + 0.05:
                continue
            g = np.array([-(q - p)[1], (q - p)[0]])
            g /= np.linalg.norm(g)
            g = g if g[0] > 1e-6 or abs(g[0]) <= 1e-6 and g[1] > 0 else -g
            by.setdefault((round(g[0], 2), round(g[1], 2), round(float(g @ p[:2]), 1)), []).append((p, q))
        for lst in by.values():
            tr = []
            for p, q in lst:
                p0, q0 = np.array([p[0], p[1], ground]), np.array([q[0], q[1], ground])
                tr += [[p0, q0, q], [p0, q, p]]
            faces.append((None, tr))
    return faces


def _whole(T, n):
    """Are the triangles one piece without holes, with all n points in it?"""
    if not len(T) or len(np.unique(T)) < n:
        return False
    E = np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    U, c = np.unique(E, axis=0, return_counts=True)
    B = U[c == 1]
    if np.any(np.bincount(B.reshape(-1), minlength=n) > 2) or n - len(U) + len(T) != 1:      # (Euler: a disc)
        return False
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    return connected_components(coo_matrix((np.ones(len(U)), (U[:, 0], U[:, 1])), shape=(n, n)), directed=False)[0] == 1


def _panels(P, T):
    """The triangles of the roof grouped into flat panels (neighbours of one direction)."""
    c = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    c /= np.linalg.norm(c, axis=1)[:, None]
    c[c[:, 2] < 0] *= -1
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    E = np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    w = np.tile(np.arange(len(T)), 3)
    o = np.lexsort((E[:, 1], E[:, 0]))
    E, w = E[o], w[o]
    k = np.nonzero(np.all(E[1:] == E[:-1], axis=1))[0]
    a, b = w[k], w[k + 1]
    ok = np.einsum("ij,ij->i", c[a], c[b]) > 0.9998
    lab = connected_components(coo_matrix((np.ones(ok.sum()), (a[ok], b[ok])), shape=(len(T), len(T))), directed=False)[1]
    return [(None, P[T[lab == q]]) for q in range(lab.max() + 1)]


def surfaces(m, els=()):
    """The elements that stop the wind and the snow: ([claddings], [plates], [solids])."""
    E = m["els"]
    use = [i for i in M.ids(m) if E[i].get("role") and (not els or i in els)]
    return ([i for i in use if E[i]["role"] == M.CLAD], [i for i in use if E[i]["role"] == "płyty"],
            [i for i in use if E[i]["role"] == "bryły" and SOIL not in str(E[i].get("mat", "")).lower()])


def envelope(m, els=(), ground=None, closed=True, bars=False, bare=False):
    """The Surface of the model: its claddings (with their openings), plates and solids. els – only these elements; closed – the
    openings of the plates as if shut; bars – with the bars beside the surface (the wind on them: kayenn_windbar), bare – also a model
    of bars only."""
    c, p, s = surfaces(m, els)
    B = None
    if bars:
        import kayenn_windbar as R
        use = [i for i in M.ids(m) if m["els"][i].get("role") == "pręty" and (not els or i in els)]
        B = R.Bars(m, use) if use else None
        B = B if B is not None and len(B) else None
    if not (c or p or s) and not (bare and B is not None):
        raise FemError("model nie ma okładzin ani płyt, na które mógłby działać wiatr albo śnieg – obłóż szkielet okładzinami")
    if ground is None:
        ground = ground_level(m)
    S = Surface(plate_faces(m, c, False) + plate_faces(m, p, closed) + solid_faces(m, s), ground, bare and B is not None)
    S.bars = B
    return S


# ------------------------------------------------------------------------------------------------ the loads on the elements
def _covered(T, N, k=8):
    """The part of every cell of the grid N = (nu, nv) covered by the triangles T (n, 3, 2) given in cells: k × k points in each."""
    nu, nv = int(N[0]) * k, int(N[1]) * k
    hit = np.zeros((nv, nu), bool)
    for t in T * k:
        lo, hi = np.floor(t.min(axis=0)).astype(int), np.ceil(t.max(axis=0)).astype(int)
        lo, hi = np.maximum(lo, 0), np.minimum(hi, (nu, nv))
        if np.any(hi <= lo):
            continue
        x, y = np.arange(lo[0], hi[0]) + 0.5, (np.arange(lo[1], hi[1]) + 0.5)[:, None]
        e = np.roll(t, -1, axis=0) - t
        w = [e[j, 0] * (y - t[j, 1]) - e[j, 1] * (x - t[j, 0]) for j in range(3)]
        s = 1.0 if e[0, 0] * e[1, 1] - e[0, 1] * e[1, 0] > 0 else -1.0
        hit[lo[1]:hi[1], lo[0]:hi[0]] |= (s * w[0] >= -1e-9) & (s * w[1] >= -1e-9) & (s * w[2] >= -1e-9)
    return hit.reshape(int(N[1]), k, int(N[0]), k).mean(axis=(1, 3)).reshape(-1)


class Catch:
    """Which element (a cladding, a plate) takes the load of every point of a surface (P, A, W – Surface.samples)."""

    def __init__(self, m, S, P, A, W, step):
        self.m, self.S, self.A = m, S, A
        self.plates = []
        for w, on in enumerate(S.on):
            if on is None:
                continue
            k = np.nonzero(W == w)[0]
            if not len(k):
                continue
            t = S.tri[S.panel == w].reshape(-1, 3)
            n = S.nrm[w]
            e = m["els"][on]
            lp = np.asarray(e["p"][0] if e["g"] == "face" else e["p"], float)
            s = np.roll(lp, -1, axis=0) - lp             # the cells along the longest side
            u = s[np.argmax(np.linalg.norm(s, axis=1))]
            u = u - (u @ n) * n
            u /= np.linalg.norm(u)
            v = np.cross(n, u)
            a, b = t @ u, t @ v
            o = a.min() * u + b.min() * v + (t[0] @ n) * n
            L = np.array([np.ptp(a), np.ptp(b)])
            N = np.maximum(np.ceil(L / step - 1e-6).astype(int), 1)
            du, dv = L / N
            i = np.clip(((P[k] @ u - a.min()) / du).astype(int), 0, N[0] - 1)
            j = np.clip(((P[k] @ v - b.min()) / dv).astype(int), 0, N[1] - 1)
            at = i + N[0] * j
            cov = np.bincount(at, A[k], minlength=N[0] * N[1])
            part = _covered(np.stack([(t @ u - a.min()) / du, (t @ v - b.min()) / dv], axis=-1).reshape(-1, 3, 2), N)
            self.plates.append(dict(on=on, k=k, at=at, cov=cov, part=part, n=N.tolist(), o=o.tolist(), du=(du * u).tolist(), dv=(dv * v).tolist(),
                                    nrm=n, cell=float(du * dv), w=w))

    def parts(self, F, down=False):
        """The loads made of the forces F [kN] at the points (down – vertical: snow): [dict(on, kind, …)]."""
        out = []
        for g in self.plates:
            d = np.array([0, 0, -1.0]) if down else g["nrm"]
            f = np.bincount(g["at"], F[g["k"]] @ d, minlength=len(g["cov"]))
            # the load per area of the points, not of the cell: they do not fill the cells evenly
            a, has = np.where(g["part"] > 0.998, 1.0, np.where(g["part"] < 0.02, 0.0, g["part"])), g["cov"] > 0
            q = np.where(has, f / np.maximum(g["cov"], 1e-12), 0.0)
            none = np.nonzero((a > 0) & ~has)[0]
            if len(none):                                # (a cell without a point: as the nearest one)
                from scipy.spatial import cKDTree
                xy = lambda k: np.column_stack([k % g["n"][0], k // g["n"][0]])
                k = np.nonzero(has)[0]
                q[none] = q[k[cKDTree(xy(k)).query(xy(none))[1]]]
            q = np.where(a > 0, q, 0.0)
            # the sum exactly
            on = np.abs(q) @ a * g["cell"]
            if on > 0:
                q += np.abs(q) * (f.sum() - q @ a * g["cell"]) / on
            if np.max(np.abs(q)) < 1e-6:
                continue
            out.append(dict(on=g["on"], kind="map", o=_r(g["o"]), du=_r(g["du"]), dv=_r(g["dv"]), n=g["n"], dir=_r(d), q=pack(q),
                            a=None if a.min() > 0.999 else pack(a), out=None if down else float(self.S.out[g["w"]])))
        return out


def _r(v):
    return [round(float(c), 7) + 0.0 for c in v]


def cut_map(x, on, a, b, L):
    """The load of a bar of the length L on its piece from a to b, now the bar `on`."""
    import json
    n = x["n"][0]
    q = unpack(x["q"]).reshape(-1, 3) * L / n
    s = np.linspace(0, L, n + 1)
    C = np.vstack([np.zeros(3), np.cumsum(q, axis=0)])
    k = max(int(math.ceil((b - a) / (L / n) - 1e-6)), 1)
    t = np.linspace(max(a, 0.0), min(b, L), k + 1)
    F = np.stack([np.interp(t, s, C[:, j]) for j in range(3)], axis=1)
    return dict(json.loads(json.dumps(x)), on=on, n=[k], q=pack(np.diff(F, axis=0) / ((b - a) / k)))


def map_values(x):
    """A load of the kind "map" unpacked: a plate – (places (n, 3), loads (n, 3) [kN/m²], areas (n)), a bar – (None, loads per
    piece (n, 3) [kN/m], None)."""
    q = unpack(x["q"])
    if "o" not in x or x["o"] is None:
        return None, q.reshape(-1, 3), None
    nu, nv = x["n"]
    o, du, dv = (np.asarray(x[k], float) for k in ("o", "du", "dv"))
    i, j = np.meshgrid(np.arange(nu) + 0.5, np.arange(nv) + 0.5)
    P = o + i.reshape(-1, 1) * du + j.reshape(-1, 1) * dv
    a = unpack(x["a"]) if x.get("a") else np.ones(nu * nv)
    return P, q[:, None] * np.asarray(x["dir"], float), a * float(np.linalg.norm(np.cross(du, dv)))
