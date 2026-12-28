"""KAYENN – the forces the design of concrete plates (kayenn_rc.Study) counts with, made of those of the calculation. No Qt.

  average       the moments over columns, point supports, the ends and corners of walls: the peak of the elements is replaced by the mean on a
                strip across the bars (PN-EN 1992-1-1 leaves the width open; Pacoste, Plos, Johansson, KTH 2012, (4.11), (4.23)), between the
                faces of the support – the value of the face (5.3.2.2(3)). The moment of the whole strip stays.
  redistribute  5.5 of the code: the zones over the supports are made softer until their moments fall to δ of the elastic ones; the forces are those
                of a real solution of the model, so they balance the loads exactly. Only the ultimate states.
  Walls         5.2 and 5.8 – the imperfection l0/400 and the second-order eccentricity by the nominal curvature (5.8.8) of the vertical strips
                of walls between the floors; l0 by Table 12.1 of the code or β of the user."""
import math

import numpy as np

import kayenn_fem as K

SAMPLES = 24                                             # the points across a strip
STEPS = 12                                               # the solutions of the model looking for the stiffness of the zones


# ------------------------------------------------------------------------------------------------ the mean of the moments over a support
def spots(s):
    """The supports of the designed slabs with peaks of moments: [dict(g, C, ax – the axes of the support, c – its dimensions)]."""
    import kayenn_punch as P
    out = []
    for q in P.places(s):
        if q["load"] or q["ribs"] and not q["col"]:
            continue
        g = q["g"]
        C = P.frame(g, s.fe.X[q["node"]])[0]
        ax, c = np.eye(2), (0.0, 0.0)
        if q["col"]:
            H, C, ax, c, _ = P._area(s, q, g, {}, 1.0)
        elif q["arms"]:
            t, w, _ = q["arms"][0]
            ax, c = np.array([t, [-t[1], t[0]]]), (w, w)
        out.append(dict(g=g, C=C, ax=ax, c=c))
    return out


def width(q, all_, h, own):
    """The width of the strip [m]: (4.11) and (4.23) – min(3h, L/10), L – the mean of the two shortest distances to the neighbours; never less than 2h."""
    if own is not None:
        return own
    D = sorted(float(np.linalg.norm(p["C"] - q["C"])) for p in all_ if p is not q and p["g"] is q["g"])[:2]
    D = [d for d in D if d > 2 * h]
    return max(min(3 * h, sum(D) / len(D) / 10) if D else 3 * h, 2 * h)


def average(s):
    """(Px, Py): the operators (sparse, elements × elements) giving the moments mx, my of the directions of the bars; None – nothing to do.
    s.strips – what was averaged: [dict(p, w)]."""
    from scipy.sparse import coo_matrix, identity
    from scipy.spatial import cKDTree
    import kayenn_punch as P
    s.strips = []
    own = [s.pd[i]["p"]["avgw"] for i in s.ids]
    if all(w == 0 for w in own):
        return None
    L = spots(s)
    n = len(s.el)
    new = [{}, {}]                                       # element → {its sources: weights}
    near = np.full(n, np.inf)
    for q in L:
        g, C = q["g"], q["C"]
        at = np.nonzero(np.isin(s.el, g["cells"]))[0]
        XY = P.frame(g, s.C[at])
        if "atree" not in g:
            g["atree"] = cKDTree(XY)
        k0 = at[int(g["atree"].query(C)[1])]
        w0 = own[s.pl[k0]]
        if w0 == 0:
            continue
        h = float(s.sec[k0, 0])
        w = width(q, L, h, w0)
        dist = np.linalg.norm(XY - C, axis=1)
        for j, b in enumerate((s.bx[k0], s.by[k0])):     # the direction of the moment; the strip lies across it
            t = g["e"] @ b
            t = t / np.linalg.norm(t)
            o = np.array([-t[1], t[0]])
            c = [abs(q["ax"][0] @ v) * q["c"][0] + abs(q["ax"][1] @ v) * q["c"][1] for v in (t, o)]
            ww = max(w, c[1])
            x, y = (XY - C) @ t, (XY - C) @ o
            same = np.abs((s.bx if j == 0 else s.by)[at] @ b) > 0.9999
            zone = np.nonzero((np.abs(y) <= ww / 2) & (np.abs(x) <= c[0] / 2 + ww / 2) & same & (np.abs(s.sec[at, 0] - h) < 1e-6) & (dist < near[at] + 1e-9))[0]
            v = ((np.arange(SAMPLES) + 0.5) / SAMPLES - 0.5) * ww
            for i in zone:
                xs = x[i] if abs(x[i]) > c[0] / 2 else math.copysign(c[0] / 2, x[i])
                M = C + xs * t + v[:, None] * o
                M = M[P.within(M, g["sl"]["out"].E)]
                if not len(M):
                    continue
                src, cnt = np.unique(g["atree"].query(M)[1], return_counts=True)
                new[j][at[i]] = (at[src], cnt / len(M))
            near[at[zone]] = dist[zone]
        s.strips.append(dict(p=P.back(g, C).tolist(), w=max(w, min(q["c"]))))
    if not (new[0] or new[1]):
        return None
    out = []
    for d in new:
        keep = np.ones(n)
        keep[list(d)] = 0.0
        i = np.concatenate([np.full(len(v[0]), k) for k, v in d.items()] or [np.zeros(0, int)])
        j = np.concatenate([v[0] for v in d.values()] or [np.zeros(0, int)])
        a = np.concatenate([v[1] for v in d.values()] or [np.zeros(0)])
        I = identity(n, format="csr")
        out.append((I.multiply(keep[:, None]) + coo_matrix((a, (i, j)), shape=(n, n))).tocsr())
    return out


def smooth(s, S, A):
    """The forces S (cases × elements × 6) with the averaged moments of the directions of the bars."""
    if A is None:
        return S
    c, d = s.cs[:, 0], s.cs[:, 1]
    x, y, t = S[..., 3], S[..., 4], S[..., 5]
    mx, my, mt = c * c * x + d * d * y + 2 * c * d * t, d * d * x + c * c * y - 2 * c * d * t, c * d * (y - x) + (c * c - d * d) * t
    mx, my = (A[0] @ mx.T).T, (A[1] @ my.T).T
    S = S.copy()
    S[..., 3], S[..., 4], S[..., 5] = c * c * mx + d * d * my - 2 * c * d * mt, d * d * mx + c * c * my + 2 * c * d * mt, c * d * (mx - my) + (c * c - d * d) * mt
    return S


# ------------------------------------------------------------------------------------------------ redistribution
def zones(s):
    """The zones over the supports of the slabs with redistribution: [(δ, the elements at the support where δ is measured, the elements that get
    softer – the whole part with moments of the sign of the support, all the elements of the slab)] (indices of el)."""
    from scipy.spatial import cKDTree
    out = []
    a = s.areas()
    T = np.einsum("uc,cek->ek", s.U, s.S[:, :, 3:5]).sum(axis=1)       # (mx + my of all the combinations together)
    for ids, el in s.groups():
        delta = max(s.pd[i]["p"]["redis"] for i in ids)
        n = s.R[el[0], 2]
        if delta >= 1 or abs(n[2]) < 0.3:
            continue
        nd = np.unique([k for e in s.el[el] for k in s.fe.shells[e]["n"]])
        rigid, _ = s.supports(nd, n)
        if not rigid.any():
            continue
        on = set(int(k) for k in nd[rigid])
        # the supports: nodes joined by the sides of elements
        up = {k: k for k in on}

        def root(b):
            while up[b] != b:
                b = up[b]
            return b
        for k in el:
            q = s.fe.shells[s.el[k]]["n"]
            for b, c in zip(q, q[1:] + q[:1]):
                if b in on and c in on:
                    up[root(b)] = root(c)
        at = np.array(sorted(on))
        no = np.array([root(k) for k in at])
        d, k = cKDTree(s.fe.X[at]).query(s.C[el])
        near = no[k]
        for q in np.unique(near):
            mine = near == q
            h = float(s.sec[el, 0].max())
            r = max(1.5 * h, float(d[mine].min()) * 1.01)
            X, Y = s.fe.X[at[no == q]], s.fe.X[at[no != q]]
            if len(Y) and np.ptp(X, axis=0).max() < 3 * h:   # (a column: the peak alone falls less than the moment of the strip over it)
                r = max(r, float(np.linalg.norm(Y - X.mean(axis=0), axis=1).min()) * 0.2)
            core = el[mine & (d <= r)]
            sign = np.sign((T[core] * a[core]).sum())
            soft = el[mine & (T[el] * sign > 0)]
            if a[soft].sum() < 0.85 * a[el[mine]].sum():     # (moments of one sign all round – a free end or a moment that follows from equilibrium)
                out.append((delta, core, soft, el))
    return out


def redistribute(s):
    """The forces of the ultimate states after the redistribution (as s.S), the forces of the slabs without it – as they were. s.redis – the
    zones: [dict(at, d – δ asked, got – δ reached)]."""
    s.redis, s.redis_no = [], None
    Z = zones(s)
    if not Z:
        return s.S
    if not s.linear:
        s.redis_no = "nonlinear"
        return s.S
    if s.fe.warmed():
        s.redis_no = "temperature"
        return s.S
    a = s.areas()
    M0 = [np.einsum("uc,cek->uek", s.U, s.S[:, v, 3:]) for _, v, _, _ in Z]
    W0 = [np.einsum("uek,uek,k,e->u", m, m, (1, 1, 2), a[v]) for m, (_, v, _, _) in zip(M0, Z)]
    k = np.array([1 / d ** 2 - 1 for d, *_ in Z])          # the stiffness of a zone – 1 / (1 + k) of the whole one
    nb = len(s.fe.beams)
    fe = _copy(s.fe)
    S = s.S
    want = np.array([d for d, *_ in Z])
    best = None
    for n in range(STEPS):
        fe.shells = list(s.fe.shells)
        for x, (_, _, v, _) in zip(k, Z):
            for e in s.el[v]:
                q = s.fe.shells[e]
                fe.shells[e] = dict(q, p=dict(q["p"], E=q["p"]["E"] / (1 + x)))
        m = fe._model()
        with K._rust():
            m.factor()
            S = np.stack([K._a(m.solve(K._b(r.F), K._b(np.zeros((nb, 12))))[3], -1, 8)[s.el, :6] for r in s.res])
        got = np.ones(len(Z))
        for i, (_, v, _, _) in enumerate(Z):
            w = np.einsum("uek,uek,k,e->u", np.einsum("uc,cek->uek", s.U, S[:, v, 3:]), M0[i], (1, 1, 2), a[v])
            big = W0[i] > 0.04 * max(W0[i].max(initial=0.0), 1e-12)
            got[i] = float((w[big] / W0[i][big]).min()) if big.any() else 1.0
        # the part of the change that no zone falls below its δ with; the linear mix of two solutions balances the loads, too
        th = min(1.0, float(((1 - want) / np.maximum(1 - got, 1e-9)).min()))
        far = float((1 + th * (got - 1) - want).mean())
        if best is None or far < best[0]:
            best = far, S, got, th
        if (np.abs(got - want) < 0.004).all():
            break
        x = (1 / want - 1) / np.maximum(1 / np.maximum(got, 1e-3) - 1, 1e-3)
        k = np.clip(k * np.clip(x, 0.25, 4) ** (1.0 if n < 2 else 0.6), 1e-3, 30 * (1 / want - 1))
    _, S, got, th = best
    S, got = s.S + th * (S - s.S), 1 + th * (got - 1)
    out = s.S.copy()
    for el in {id(z[3]): z[3] for z in Z}.values():
        out[:, el] = S[:, el]
    s.redis = [dict(at=v, d=d, got=float(g)) for (d, v, _, _), g in zip(Z, got)]
    return out


def _copy(fe):
    import copy
    q = copy.copy(fe)
    q._fact_m = None
    return q


def least_delta(fck, x):
    """(5.10a), (5.10b): the least δ for xu/d = x; bars of the class B or C."""
    if fck <= 50:
        return max(0.44 + 1.25 * (0.6 + 0.0014 / 0.0035) * x, 0.7)
    e = (2.6 + 35 * ((90 - fck) / 100) ** 4) * 1e-3
    return max(0.54 + 1.25 * (0.6 + 0.0014 / e) * x, 0.7)


def redistribution_ok(s):
    """The zones where the compression zone is too high for the redistribution (5.5(4)): [(the zone, xu/d, the least δ)]."""
    out = []
    for z in s.redis:
        if z["got"] > 0.999:
            continue
        v = z["at"]
        fck = np.array([s.pd[s.ids[k]]["fck"] for k in s.pl[v]])
        fyk = np.array([s.pd[s.ids[k]]["p"]["fyk"] for k in s.pl[v]])
        la, eta = np.where(fck <= 50, 0.8, 0.8 - (fck - 50) / 400), np.where(fck <= 50, 1.0, 1 - (fck - 50) / 200)
        x = (s.des["ten"][v] * fyk[:, None] / 1.15 / (la * eta * fck / 1.4)[:, None] / (s.sec[v, :1] - s.sec[v, 3:7])).max(axis=1)
        need = np.array([least_delta(f, q) for f, q in zip(fck, x)])
        i = int(np.argmax(need))
        if need[i] > z["got"] + 0.005:
            out.append((z, float(x[i]), float(need[i])))
    return out


# ------------------------------------------------------------------------------------------------ walls
class Walls:
    """The slenderness of the walls among the designed plates. at – their elements (indices of el); for each: lw – the height between the floors,
    xi – the place in it (0 – 1), b – the distance of the crossing walls, beta, l0 [m], kind: 0 – held at both ends, 1 – a free top, 2 – held by
    nothing; lam, lim – the slenderness and its limit (of the worst combination), e – the largest eccentricity added [m]."""

    def __init__(self, s):
        self.s = s
        wall = np.abs(s.R[:, 2, 2]) < 0.3
        on = np.array([bool(s.pd[i]["p"]["wall2"]) for i in s.ids])[s.pl]
        self.at = np.nonzero(wall & on)[0]
        n = len(s.el)
        self.lw, self.xi, self.beta, self.l0, self.b = (np.zeros(n) for _ in range(5))
        self.kind = np.full(n, 2)
        self.lam, self.lim, self.e = np.zeros(n), np.full(n, np.inf), np.zeros(n)
        if len(self.at):
            self._panels()

    def _panels(self):
        s, fe = self.s, self.s.fe
        cross = {}
        normal = s.geo[0][:, 2]
        for k, q in enumerate(fe.shells):
            for a in q["n"]:
                cross.setdefault(int(a), []).append(k)
        solid = set(map(int, np.unique(fe.tets))) if len(fe.tets) else set()
        for ids, el in s.groups():
            el = el[np.isin(el, self.at)]
            if not len(el):
                continue
            n = s.R[el[0], 2]
            up = np.array([0, 0, 1.0]) - n * n[2]
            up /= np.linalg.norm(up)
            across = np.cross(up, n)
            o = s.C[el[0]]
            ax = int(np.argmax(np.abs(n)))
            t = float(s.sec[el, 0].max())

            def held(q):
                """(held across the wall, by a crossing wall stiff enough)"""
                f, k = fe.fix.get(q), fe.spring.get(q)
                if bool(f is not None and f[ax]) or bool(k is not None and k[ax] > 0) or q in solid:
                    return True, True
                got = [k for k in cross[q] if abs(normal[k] @ n) < 0.7]
                return bool(got), any(fe.shells[k]["p"]["t"] >= 0.5 * t - 1e-9 for k in got)
            # a picture of the wall: cells full of concrete, the lines that hold it
            size = float(np.sqrt(np.median(s.areas()[el])))
            c = size / 2.5
            # (every element of the plane – also of plates that are not designed)
            cells = [int(e) for e in s.el[el]]
            seen, todo = set(cells), list(cells)
            while todo:
                for a in fe.shells[todo.pop()]["n"]:
                    for k in cross[int(a)]:
                        if k not in seen and abs(normal[k] @ n) > 0.9999 and abs(n @ (fe.X[fe.shells[k]["n"][0]] - o)) < 1e-3:
                            seen.add(k)
                            todo.append(k)
                            cells.append(k)
            flat = lambda P: np.column_stack([(np.asarray(P, float) - o) @ across, (np.asarray(P, float) - o) @ up])
            nodes = sorted({int(a) for k in cells for a in fe.shells[k]["n"]})
            at = dict(zip(nodes, flat(fe.X[nodes])))
            lo = np.min(list(at.values()), axis=0)
            nx, nz = (np.ceil((np.max(list(at.values()), axis=0) - lo) / c).astype(int) + 1)
            G = np.stack(np.meshgrid(np.arange(nx) + 0.5, np.arange(nz) + 0.5, indexing="ij"), axis=-1).reshape(-1, 2) * c + lo
            N = np.array([(*q, K.NO_NODE) if len(q) == 3 else q for q in (fe.shells[k]["n"] for k in cells)], np.int64)
            Q = o + G[:, :1] * across + G[:, 1:] * up
            with K._rust():
                hit, _ = K._kayenn_mesh().point_load(K._b(fe.X), K._b(N, np.uint32), K._b(Q), 0.02)
            full = (np.frombuffer(hit, np.uint32).reshape(-1, 4)[:, 0] != K.NO_NODE).reshape(nx, nz)
            H = {q: held(q) for q in nodes}
            row, line = [], np.zeros((nx + 1, nz), bool)   # (the levels of the floors [(x0, x1, z)], the crossing walls between the columns of cells)
            for k in cells:
                q = [int(a) for a in fe.shells[k]["n"]]
                for a, b in zip(q, q[1:] + q[:1]):
                    if not (H[a][0] and H[b][0]):
                        continue
                    (xa, za), (xb, zb) = at[a] - lo, at[b] - lo
                    if abs(xb - xa) > abs(zb - za):
                        row.append((min(xa, xb), max(xa, xb), (za + zb) / 2))
                    elif H[a][1] and H[b][1]:
                        i = int(round((xa + xb) / 2 / c))
                        line[min(i, nx), int(min(za, zb) / c + 0.5):max(int(max(za, zb) / c + 0.5), int(min(za, zb) / c + 0.5) + 1)] = True
            row = np.array(sorted(set((round(a, 6), round(b, 6), round(z, 6)) for a, b, z in row))).reshape(-1, 3)
            P = flat(s.C[el]) - lo
            seen = {}                                    # the crossing walls and the concrete along the heights a – b
            for k, (x, z) in zip(el, P):
                i, j = min(int(x / c), nx - 1), min(int(z / c), nz - 1)
                on = row[(row[:, 0] <= x + 1e-9) & (row[:, 1] >= x - 1e-9), 2]

                def end(way):
                    """The nearest floor in this direction, or the free edge: (the distance, held)."""
                    free, q = None, j
                    while 0 <= q < nz and full[i, q]:
                        q += way
                    free = ((q if way > 0 else q + 1) * c - z) * way
                    d = (on - z) * way
                    d = d[d > 0]
                    d = float(d.min()) if len(d) else math.inf
                    return (d, True) if d <= free + 1.5 * c else (max(free, 0.0), False)
                (du, hu), (dd, hd) = end(1), end(-1)
                lw = du + dd
                self.lw[k], self.xi[k] = lw, (dd / lw if lw > 0 else 0.5)
                if not hu and not hd:
                    continue
                self.kind[k] = 0 if hu and hd else 1
                beta = 1.0 if hu and hd else 2.0
                if hu and not hd:
                    self.xi[k] = 1 - self.xi[k]          # (measured from the held end)
                if hu and hd:
                    # crossing walls along the whole height, no opening between
                    a, b = max(int((z - dd) / c + 0.5), 0), min(int((z + du) / c + 0.5), nz)
                    if (a, b) not in seen:
                        seen[a, b] = line[:, a:b].mean(axis=1) > 0.85, full[:, a:b].mean(axis=1) >= 2 / 3
                    stop, solid_ = seen[a, b]
                    side = []
                    for way in (-1, 1):
                        q = i if way < 0 else i + 1      # (the line at the left or right side of the cell)
                        while 0 <= q <= nx:
                            if stop[q]:
                                side.append(abs(q * c - x))
                                break
                            q += way
                            u = q if way < 0 else q - 1
                            if not (0 <= u < nx and solid_[u]):
                                break
                    edge = [self._free(full, i, j, w, nx) * c for w in (-1, 1)]
                    if len(side) == 2:
                        w = sum(side)
                        beta = 1 / (1 + (lw / w) ** 2) if w >= lw else w / (2 * lw)
                        self.b[k] = w
                    elif len(side) == 1:
                        w = max(sum(edge), side[0])
                        beta = 1 / (1 + (lw / (3 * w)) ** 2)
                        self.b[k] = w
                own = s.pd[s.ids[s.pl[k]]]["p"]["l0w"]
                self.beta[k] = beta if own is None else own
                self.l0[k] = self.beta[k] * lw

    @staticmethod
    def _free(full, i, j, way, nx):
        q = i
        while 0 <= q < nx and full[q, j]:
            q += way
        return abs(q - i)

    def forces(self, sec, k, S, Q):
        """The forces of the ultimate states of the walls k (indices of el) with the second-order moments: S – the first-order forces
        (combinations × walls × 6), Q – the quasi-permanent ones. Twice as many rows: the eccentricity to both sides."""
        s = self.s
        up = s.R[k][:, :2, 2]
        v = up / np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-9)
        a, b, c = v[:, 0] ** 2, v[:, 1] ** 2, 2 * v[:, 0] * v[:, 1]
        along = lambda F, j: a * F[..., j] + b * F[..., j + 1] + c * F[..., j + 2]
        N, M = np.maximum(-along(S, 0), 0.0), np.abs(along(S, 3))
        h, fck, fyk = sec[k, 0], sec[k, 11], sec[k, 15]
        acc = s.acc[:, None] > 0
        fcd, fyd = fck / np.where(acc, 1.2, 1.4), fyk / np.where(acc, 1.0, 1.15)
        ok = self.kind[k] < 2
        l0 = np.where(ok, self.l0[k], 0.0)
        ei = l0 / 400                                    # 5.2(9)
        m = np.maximum(-along(Q, 0), 0.0) * ei + np.abs(along(Q, 3))
        ef = sec[k, 14] * np.minimum(m.max(axis=0, initial=0.0) / np.maximum(M + N * ei, 1e-9), 1.0)       # (5.19)
        n = N / (h * fcd)
        lam = l0 * math.sqrt(12) / h
        with np.errstate(divide="ignore"):
            lim = 20 / (1 + 0.2 * ef) * 1.1 * 0.7 / np.sqrt(np.maximum(n, 1e-12))                          # (5.13N)
        vert = np.where(np.abs(s.bx[k, 2]) > np.abs(s.by[k, 2]), 0, 1)
        d = h - np.maximum(sec[k, 3 + vert], sec[k, 5 + vert])
        kf = np.maximum(1 + (0.35 + fck / 200e3 - lam / 150) * ef, 1.0)                                    # (5.37); Kr = 1
        e2 = kf * fyd / sec[k, 16] / (0.45 * d) * l0 ** 2 / 10 * (lam > lim)
        if s.fe.large:                                   # (the analysis has the second order in itself)
            e2 = 0 * e2
        sway = (self.kind[k] == 1) | (self.beta[k] > 1)
        g = np.where(sway, 1.0, np.sin(math.pi * np.clip(self.xi[k], 0, 1)))
        e = (ei + e2 * g) * (N > 0)
        r = np.where(n > 1e-9, lam / lim, 0.0)
        i = r.argmax(axis=0)
        self.lam[k], self.lim[k] = lam, np.where(r.max(axis=0) > 0, lim[i, np.arange(len(k))], np.inf)
        self.e[k] = e.max(axis=0, initial=0.0)
        T = np.concatenate([S, S])
        add = np.concatenate([N * e, -N * e])
        T[..., 3] += add * a
        T[..., 4] += add * b
        T[..., 5] += add * c / 2
        return T
