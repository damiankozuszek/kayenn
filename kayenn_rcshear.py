"""KAYENN – the shear of designed slabs and walls outside the zones of punching: PN-EN 1992-1-1, 6.2 and 9.3.2. No Qt, the numbers – numpy.

In every element and every combination of the ultimate states the principal shear v = √(vx² + vy²) is compared with vRd,c (6.2) of the section
across its direction: the bars of the side in tension there, their share cos² of the direction, the axial force along it. Nearer to the face of a
support than d only vRd,max is checked (6.2.1(8)) and the stirrups of the place at d go on to the support. Where punching is checked – kayenn_punch. The
peaks of the finite elements at free edges and at the corners of openings grow without end with a finer mesh: v is the mean over 4d across it."""
import math

import numpy as np

import kayenn_fem as K

K1, SMAX = 0.15, 0.2                                     # 6.2.2(1)
COT = 2.0                                                # the largest cot θ (NA: 1 … 2)
THIN = 0.2                                               # the least thickness of a slab with stirrups [m] (9.3.2(1))
SPREAD = 2.0                                             # the shear is a mean over ± SPREAD · d across its direction (own assumption)
TURNS = 8                                                # the directions of these means, in the half of the circle
FREE, NEAR, PUNCH = 0, 1, 2                              # the zones: checked, nearer than d to a support, the zone of punching


def resist(d, rho, fck, scp, gc):
    """(vRd,c (6.2) [MPa], vmin (6.3N) [MPa])."""
    k = np.minimum(1 + np.sqrt(0.2 / d), 2.0)
    low = 0.035 * k ** 1.5 * np.sqrt(fck)
    v = np.maximum(0.18 / gc * k * np.cbrt(100 * np.minimum(rho, 0.02) * fck), low)
    return np.maximum(v + K1 * np.minimum(scp, SMAX * fck / gc), 0.0), low


def struts(v, d, fck, fyk, gc, gs):
    """(the use of the struts at 45°, cot θ, the stirrups [m²/m²]) for the shear v [MN/m]; vertical stirrups, z = 0.9d."""
    q = v / (0.9 * d * 0.6 * (1 - fck / 250) * fck / gc)
    r = 1 / np.maximum(q, 1e-9)
    cot = np.where(q >= 0.5, 1.0, np.minimum((r + np.sqrt(np.maximum(r * r - 4, 0))) / 2, COT))
    return 2 * q, cot, np.maximum(v / (0.9 * d * fyk / gs * cot), 0.08 * np.sqrt(fck) / fyk)


def layout(asw, d, fw):
    """Vertical bars fw [mm] for asw [m²/m²]: (the spacing along the shear, across it) [m], None – too dense; 9.3.2(4), (5)."""
    a = math.pi * (fw / 1000) ** 2 / 4
    down = lambda x: math.floor(x / 0.01 + 1e-6) * 0.01
    s = down(0.75 * d)
    while s >= 0.05 - 1e-9:
        t = down(min(1.5 * d, a / (asw * s)))
        if t >= min(s, 0.1) - 1e-9:
            return s, t
        s -= 0.01
    return None


def shears(s, res):
    """qx, qy of all the shells [kN/m] in their axes, results × shells × 2. The shear of a triangle of the thin-plate theory standing among
    quadrilaterals is worthless (its moments are good) – taken from the quadrilaterals across its free edges."""
    fe = s.fe
    q = np.stack([r.shell[:, 6:8] for r in res])
    if getattr(s, "_tri", None) is None:
        edges, bars = {}, {frozenset(int(x) for x in b.get("mn", b["n"])) for b in fe.beams}
        for k, h in enumerate(fe.shells):
            c = [int(x) for x in h["n"]]
            for a, b in zip(c, c[1:] + c[:1]):
                edges.setdefault(frozenset((a, b)), []).append(k)
        R, _, A = s.geo
        got = []
        left = {k for k, h in enumerate(fe.shells) if len(h["n"]) == 3}
        good = set(range(len(fe.shells))) - left
        by = {k: set() for k in left}
        for e, L in edges.items():
            if len(L) == 2 and e not in bars and abs(R[L[0], 2] @ R[L[1], 2]) > 0.9999:
                for a, b in (L, L[::-1]):
                    if a in by:
                        by[a].add(b)
        for _ in range(3):                               # (triangles among triangles – from those already set)
            now = {k: [j for j in by[k] if j in good] for k in left}
            now = {k: L for k, L in now.items() if L}
            for k, L in now.items():
                got.append((k, L, A[L] / A[L].sum() * np.sign(R[L, 2] @ R[k, 2])))
            good |= set(now)
            left -= set(now)
        s._tri = got
    R = s.geo[0]
    for k, L, w in s._tri:
        v = np.einsum("nja,jab,j->nb", q[:, L], R[L, :2], w)
        q[:, k] = v @ R[k, :2].T
    return q


def supports(s, el):
    """The lines carrying a slab – the elements el (indices of s.el) – as points along them: [(points, half the width of the support)]."""
    import kayenn_punch as P
    fe, n = s.fe, s.R[el[0], 2]
    mine = set(int(e) for e in s.el[el])
    nd = set(int(q) for e in mine for q in fe.shells[e]["n"])
    ax = int(np.argmax(np.abs(n)))

    def held(q):
        f, k = fe.fix.get(q), fe.spring.get(q)
        return bool(f is not None and f[ax]) or bool(k is not None and k[ax] > 0)
    H = {q for q in nd if held(q)}
    lines = {}

    def put(a, b, w):
        k = (min(a, b), max(a, b))
        lines[k] = max(w, lines.get(k, 0.0))
    normal = s.geo[0][:, 2]
    for k, h in enumerate(fe.shells):
        c = [int(q) for q in h["n"]]
        if k in mine:
            if not all(q in H for q in c):               # (an element held at all its nodes lies on the ground)
                for a, b in zip(c, c[1:] + c[:1]):
                    if a in H and b in H:
                        put(a, b, 0.0)
        elif abs(normal[k] @ n) < 0.8:
            for a, b in zip(c, c[1:] + c[:1]):
                if a in nd and b in nd:
                    put(a, b, float(h["p"]["t"]) / 2)
    t = float(s.sec[el[0], 0])
    for k, b in enumerate(fe.beams):
        a, c = (int(q) for q in b.get("mn", b["n"]))
        if a in nd and c in nd and abs(b["R"][0] @ n) <= 0.7:
            h, w = P.height(b, s.m, str(fe.layer_of_beam[k]), n)
            if h > 1.05 * t:                             # (a bar hidden in the slab – a part of it)
                put(a, c, w / 2)
    out = {}
    for (a, b), w in lines.items():
        A, B = fe.X[a], fe.X[b]
        m = max(int(math.ceil(np.linalg.norm(B - A) / (t / 4))), 1)
        out.setdefault(round(w, 4), []).append(A + (B - A) * np.linspace(0, 1, m + 1)[:, None])
    return [(np.vstack(L), w) for w, L in out.items()]


def outline_distance(P, H):
    """The distance of the points P (n×2) from the outline H; 0 – inside."""
    from kayenn_rc import inside
    A, B = H, np.roll(H, -1, axis=0)
    d = np.full(len(P), np.inf)
    for a, b in zip(A, B):
        e = b - a
        t = np.clip((P - a) @ e / max(e @ e, 1e-18), 0, 1)
        d = np.minimum(d, np.linalg.norm(P - a - t[:, None] * e, axis=1))
    return np.where(inside(P, H), 0.0, d)


def zones(s, d):
    """The zone of every element, and for those near a support – the element whose stirrups go on there (−1 – none)."""
    from scipy.spatial import cKDTree
    out, take = np.zeros(len(s.el), int), np.full(len(s.el), -1)
    size = np.sqrt(s.areas())
    for ids, el in s.groups():
        el = np.asarray(el)
        for P, w in supports(s, el):
            out[el[cKDTree(P).query(s.C[el])[0] - w < d[el]]] = NEAR
        n, o, e = s.R[el[0], 2], s.C[el[0]], s.R[el[0], :2]
        XY = (s.C[el] - o) @ e.T
        for r in s.punch or ():
            if r["state"] in ("line", "none") or abs(n @ r["n"]) < 0.99 or abs((np.asarray(r["p"]) - o) @ n) > 1e-3:
                continue
            H = r["lines"].get("area")
            H = np.asarray(r["p"], float)[None] if H is None else np.asarray(H, float)
            H = (H - o) @ e.T
            q = outline_distance(XY, H) if len(H) > 2 else np.linalg.norm(XY - H[0], axis=1)
            far = (r.get("stir") or {}).get("out", 0.0)
            if r["state"] == "fail" and not far and r.get("v1", 0) > r.get("vc", 0) > 0:
                # (overloaded in punching: as far as the perimeter grows to carry the force – said there, not twice)
                u0 = r["u0"] if np.isfinite(r["u0"]) else 0.0
                far = 2 * r["d"] + (r["v1"] / r["vc"] - 1) * r["u1"] / max((r["u1"] - u0) / (2 * r["d"]), math.pi / 2)
            out[el[q <= np.maximum(2 * d[el], far)]] = PUNCH
        a, b = el[out[el] == FREE], el[out[el] == NEAR]
        if len(a) and len(b):
            q, k = cKDTree(s.C[a]).query(s.C[b])
            ok = q < 2 * d[b] + 2 * size[b] + 0.3
            take[b[ok]] = a[k[ok]]
    return out, take


def means(s, d, zone):
    """For every direction of the shear k·π/TURNS (from the bars x) the means across it: matrices n×n over s.el; the zones of punching and the
    strips by the supports give nothing to the others."""
    from scipy.sparse import coo_matrix
    from scipy.spatial import cKDTree
    n, a = len(s.el), s.areas()
    size = np.sqrt(a)
    I, J, X, Y = [], [], [], []
    for ids, el in s.groups():
        el = np.asarray(el)
        r = SPREAD * d[el].max() + size[el].max()
        T = cKDTree(s.C[el])
        for q in range(0, len(el), 4096):
            m = cKDTree(s.C[el[q:q + 4096]]).sparse_distance_matrix(T, r, output_type="coo_matrix")
            i, j = el[m.row + q], el[m.col]
            v = s.C[j] - s.C[i]
            ok = (zone[j] == FREE) & (i != j)
            I.append(i[ok])
            J.append(j[ok])
            X.append((v * s.bx[i]).sum(axis=1)[ok])
            Y.append((v * s.by[i]).sum(axis=1)[ok])
        I.append(el)                                     # (the element itself: the distance 0 is no entry of a sparse matrix)
        J.append(el)
        X.append(np.zeros(len(el)))
        Y.append(np.zeros(len(el)))
    I, J, X, Y = (np.concatenate(q) for q in (I, J, X, Y))
    out = []
    for k in range(TURNS):
        c, z = math.cos(k * math.pi / TURNS), math.sin(k * math.pi / TURNS)
        w = a[J] * np.clip(1 - np.abs(X * c + Y * z) / size[I], 0, 1) * np.clip((SPREAD * d[I] - np.abs(Y * c - X * z)) / size[J] + 0.5, 0, 1)
        w[I == J] = a[I[I == J]]
        g = w > 0
        m = coo_matrix((w[g], (I[g], J[g])), shape=(n, n)).tocsr()
        out.append(m.multiply(1 / np.asarray(m.sum(axis=1))).tocsr())
    return out


def check(s):
    """The shear of the design s (kayenn_rc.Study) with the bars taken: arrays over s.el – zone, use (v / vRd,c of the worst combination), v, vc
    [MPa], d [m], rho, scp [MPa], phi – the direction from the bars x, row – the combination, strut (v / vRd,max), asw [m²/m²]; thin, fail."""
    n = len(s.el)
    if s.linear:
        Q = shears(s, s.res)[:, s.el]
    else:
        Q = shears(s, [K.combine(s.fe, s.res, c["name"], c.get("f") or {}) for c in s.sets["str"] + s.sets["char"] + s.sets["quasi"]])[:, s.el]
    c, z = s.cs.T
    Q = np.stack([c * Q[:, :, 0] + z * Q[:, :, 1], c * Q[:, :, 1] - z * Q[:, :, 0]], axis=1) / 1000      # MN/m in the axes of the bars
    S = s.Ss / 1000

    def turned(a):                                       # nx, ny, nxy (or m) in the axes of the bars
        x, y, t = S[:, :, a], S[:, :, a + 1], S[:, :, a + 2]
        return [x * c * c + y * z * z + 2 * t * c * z, x * z * z + y * c * c - 2 * t * c * z, (y - x) * c * z + t * (c * c - z * z)]
    h = s.sec[:, 0]
    D = h[:, None] - s.sections(s.user["fi"])[:, 3:7]    # the levels of xb, yb, xt, yt from the other face
    A = s.asl
    fck, fyk = (np.array([f(i) for i in s.ids])[s.pl] for f in (lambda i: s.pd[i]["fck"], lambda i: s.pd[i]["p"]["fyk"]))
    o = dict(use=np.zeros(n), v=np.zeros(n), vc=np.zeros(n), d=D.mean(axis=1), rho=np.zeros(n), scp=np.zeros(n), phi=np.zeros(n), row=np.zeros(n, int),
             strut=np.zeros(n), asw=np.zeros(n))
    zone, take = zones(s, o["d"])
    # rows: qx, qy | nx, ny, nxy, mx, my, mxy | the means of qx, qy across every direction
    Z = [Q[:, 0], Q[:, 1], *turned(0), *turned(3)]
    for m in means(s, o["d"], zone):
        Z += [(m @ Q[:, 0].T).T, (m @ Q[:, 1].T).T]
    Z = np.stack(Z, axis=1).astype(np.float32).reshape(len(Q), -1)
    low = {a: resist(D.min(axis=1), 0.0, fck, 0.0, a)[1] for a in (1.4, 1.2)}
    all_, step = np.arange(n), max(int(2e7 / Z.shape[1]), 1)
    for j, (acc, u) in enumerate(zip(s.acc, s.U)):
        if j % step == 0:
            F = (s.U[j:j + step].astype(np.float32) @ Z).reshape(-1, 8 + 2 * TURNS, n)
        f = F[j % step]
        gc, gs = (1.2, 1.0) if acc else (1.4, 1.15)
        r = np.hypot(f[0], f[1])
        C, T = f[0] / np.maximum(r, 1e-12), f[1] / np.maximum(r, 1e-12)
        k = np.round(np.arctan2(T, C) * TURNS / math.pi).astype(int) % TURNS
        v = np.maximum(f[8 + 2 * k, all_] * C + f[9 + 2 * k, all_] * T, 0)
        # only where this combination may be the worst one: the least vRd,c is that of the largest tension
        floor = np.maximum(low[gc] - K1 * np.abs(f[2:5]).sum(axis=0) / h, 0.1 * low[gc])
        at = np.nonzero((v > 1e-9) & (zone != PUNCH) & (v / (D.min(axis=1) * floor) > np.minimum(o["use"], 1.0)))[0]
        if not len(at):
            continue
        v, C, T, f = v[at].astype(float), C[at], T[at], f[:, at]
        along = lambda i: f[i] * C * C + f[i + 1] * T * T + 2 * f[i + 2] * C * T
        side = np.where(along(5) >= 0, 0, 2)
        d = D[at, side] * C * C + D[at, side + 1] * T * T
        rho = (A[at, side] * C * C + A[at, side + 1] * T * T) / d
        scp = -along(2) / h[at]
        vc, vm = resist(d, rho, fck[at], scp, gc)
        use = v / d / np.maximum(vc, 0.1 * vm)           # (a section wholly in tension has no resistance by (6.2) – a trace of shear does not matter)
        st, _, asw = struts(v, d, fck[at], fyk[at], gc, gs)
        o["strut"][at] = np.maximum(o["strut"][at], st)
        w = use > 1
        o["asw"][at[w]] = np.maximum(o["asw"][at[w]], asw[w])
        w = use > o["use"][at]
        for name, x in (("use", use), ("v", v / d), ("vc", vc), ("d", d), ("rho", rho), ("scp", scp), ("phi", np.arctan2(T, C))):
            o[name][at[w]] = x[w]
        o["row"][at[w]] = j
    b = zone == NEAR
    o["asw"][b] = np.where(take[b] >= 0, o["asw"][take[b]], 0.0)
    o["asw"][zone == PUNCH] = 0.0
    o.update(zone=zone, thin=(o["asw"] > 0) & (h < THIN - 1e-9), fail=o["strut"] > 1 + 1e-9)
    return o


def worst(s, k=None):
    """The element with the largest use of vRd,c (of the plate number k); None – nothing is checked."""
    x = s.shear
    at = np.nonzero((x["zone"] == FREE) & ((s.pl == k) if k is not None else True))[0]
    return int(at[np.argmax(x["use"][at])]) if len(at) else None
