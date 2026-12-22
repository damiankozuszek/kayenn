"""The bars of a model in the computed wind (kayenn_cfd; no Qt).

A bar is thinner than the cells of the flow, so its section is not cut out of the air. Its drag – of the profile, for the direction the
air really blows from there – is taken off the air of the cells round it (the forces of the "actuator line": Sørensen, Shen 2002): the
air behind a bar slows down, so the members behind it are sheltered by the simulation itself. The load of a bar comes from the wind
found at its place.

The drag of a section: PN-EN 1991-1-4 – sharp-edged 7.7, rectangular 7.6 (Fig. 7.23), circular 7.9.2 (Fig. 7.28)."""

import math

import numpy as np

import kayenn_fem as K
import kayenn_model as M

TURN = 64              # the angles of the table of the drag (lbm.rs)
NU_AIR = 15e-6         # (7.15) [m²/s]
RHO = 1.25             # [kg/m³]
SHARP = 2.0            # cf,0 of sharp-edged sections (7.7, note 1)
THIN = 1.25            # a plate-like section d/b < 0.2 (7.6(3))
K_STEEL, K_OTHER = 0.2, 1.0            # the roughness of round bars [mm] (Table 7.13: galvanised steel, rough concrete)
WIDE = 1.5             # the half width of the air slowed down by a bar: cells …
WIDE_BAR = 1.5         # … and drags cf·b
SLOW = 0.62            # how much a bar slows the air at its own axis (the test of a single bar: `gain`)


def shape(sec):
    """("round" | "rect" | "sharp", h, b) of a bar section [m]."""
    t = sec.get("typ", "prostokąt")
    p = K.section_props(sec)
    h, b = float(p.get("h") or 0.0), float(p.get("b") or 0.0)
    if h <= 0 or b <= 0:                                 # (a section given by its numbers only)
        h = b = math.sqrt(max(p["A"], 1e-8))
    if t in ("koło", "rura") or sec.get("ksztalt") in ("RO", "PO") and t == K.SEC_PROFILE:
        return "round", h, h
    if t in ("prostokąt", "rura prostokątna", "własny") or sec.get("ksztalt") == "RP" and t == K.SEC_PROFILE:
        return "rect", h, b
    return "sharp", h, b


def coefs(kind, h, b, v, rect, cyl, k):
    """cf,0 for the wind along y (on the side h) and along z (on the side b); v – the peak velocity [m/s], rect(d/b), cyl(Re, k/b) –
    the figures of the code, k – the roughness [mm]."""
    if kind == "round":
        c = cyl(max(h * v / NU_AIR, 1.0), k / 1000.0 / h)
        return c, c
    if kind == "rect":
        f = lambda side, deep: rect(deep / side) * (THIN if deep / side < 0.2 else 1.0)
        return f(h, b), f(b, h)
    return SHARP, SHARP


def label(kind):
    return {"round": "okrągłe", "rect": "prostokątne", "sharp": "o ostrych krawędziach"}[kind]


class Bars:
    """The straight pieces of the bars in the wind: a, b – their ends, on – the element, s – the place of the middle along it, axes
    (n, 2, 3), kind, h, b, k."""

    def __init__(self, m, els):
        self.a, self.b, self.on, self.s, self.axes, self.kind, self.h, self.w, self.k = [], [], [], [], [], [], [], [], []
        self.L = {}
        for i in els:
            e = m["els"][i]
            P, _ = M._path(e)
            kind, h, b = shape(e.get("sec") or {})
            ang, at = math.radians(float(e.get("angle", 0.0) or 0.0)), 0.0
            try:
                steel = K.layer_material(e)["gamma"] > 60.0
            except K.FemError:
                steel = (e.get("sec") or {}).get("typ") == K.SEC_PROFILE
            k = K_STEEL if steel else K_OTHER
            for p, q in zip(P[:-1], P[1:]):
                p, q = np.asarray(p, float), np.asarray(q, float)
                l_ = float(np.linalg.norm(q - p))
                if l_ < 1e-6:
                    continue
                self.a.append(p)
                self.b.append(q)
                self.on.append(i)
                self.s.append(at)
                self.axes.append(K.frame_axes(p, q, ang)[0][1:])
                self.kind.append(kind)
                self.h.append(h)
                self.w.append(b)
                self.k.append(k)
                at += l_
            self.L[i] = at
        self.a, self.b = np.array(self.a, float).reshape(-1, 3), np.array(self.b, float).reshape(-1, 3)
        self.axes = np.array(self.axes, float).reshape(-1, 2, 3)

    def __len__(self):
        return len(self.on)

    def split(self, step):
        """The pieces not longer than step: (the bars, the middles, the lengths, the places along the elements)."""
        d = self.b - self.a
        L = np.linalg.norm(d, axis=1)
        n = np.maximum(np.ceil(L / step - 1e-6).astype(int), 1)
        i = np.repeat(np.arange(len(L)), n)
        t = (np.concatenate([np.arange(k) for k in n]) + 0.5) / n[i]
        return i, self.a[i] + t[:, None] * d[i], L[i] / n[i], np.array(self.s)[i] + t * L[i]


def covered(S, B, i, P):
    """Which of the points P of the bars i have no wind of their own: those lying in a surface of S (it takes the wind there) or inside
    a solid."""
    out = np.zeros(len(P), bool)
    if not len(S.tri):
        return out
    d = B.b - B.a
    d /= np.linalg.norm(d, axis=1)[:, None]
    size = np.maximum(B.h, B.w)
    for w in range(len(S.on)):
        n, T = S.nrm[w], S.tri[S.panel == w]
        near = np.abs((P - T[0, 0]) @ n) < 0.5 * size[i] + 0.05
        near &= np.abs(d[i] @ n) < 0.2
        lo, hi = T.reshape(-1, 3).min(axis=0) - 0.3, T.reshape(-1, 3).max(axis=0) + 0.3
        k = np.nonzero(near & ~out & np.all((P > lo) & (P < hi), axis=1))[0]
        if len(k):
            out[k[_over(P[k], T, n, 0.02)]] = True
    solid = S.tri[np.array([on is None for on in S.on])[S.panel]]
    if len(solid):
        n = np.array([0.0131, 0.0077, 1.0]) / math.sqrt(1 + 0.0131 ** 2 + 0.0077 ** 2)
        for c in range(0, len(P), 2000):
            q = P[c:c + 2000]
            out[c:c + 2000] |= _crossings(q, solid, n) % 2 == 1
    return out


def _over(P, T, n, tol):
    """Do the points lie over any of the triangles (seen along n)?"""
    hit = np.zeros(len(P), bool)
    for t in T:
        ok = np.ones(len(P), bool)
        s = np.sign(np.cross(t[1] - t[0], t[2] - t[0]) @ n)
        for a, b in ((0, 1), (1, 2), (2, 0)):
            e = t[b] - t[a]
            ok &= np.cross(e, P - t[a]) @ n * s >= -tol * np.linalg.norm(e)
        hit |= ok
    return hit


def _crossings(P, T, n):
    """How many of the triangles the rays from P along n cross."""
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    h = np.cross(n, e2)
    det = np.einsum("ij,ij->i", e1, h)
    ok = np.abs(det) > 1e-12
    inv = 1 / np.where(ok, det, 1.0)
    s = P[:, None] - T[None, :, 0]
    u = np.einsum("pti,ti->pt", s, h) * inv
    q = np.cross(s, e1[None])
    v = q @ n * inv
    t = np.einsum("pti,ti->pt", q, e2) * inv
    return np.sum(ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-9), axis=1)


def gain(c):
    """The undisturbed wind at a bar / the one read at its place in the flow, slowed down by its own drag; c – the drag cf·b [m] / the
    half width of the air it is put in (the momentum theory of a disc)."""
    a = (1.0 - np.sqrt(np.maximum(1.0 - SLOW * c, 0.0))) / 2
    return 1.0 / (1.0 - a)


class Rods:
    """The pieces of the bars put in the flow (lbm.rs: Rods), in the axes of the wind; turn – the function turning vectors into them."""

    def __init__(self, B, i, P, L, turn, ground, site, d):
        """i, P, L – the pieces of Bars.split that catch the wind; d – the cell of the finest level."""
        self.n = len(i)
        self.P = turn(P) - np.array([0.0, 0.0, ground])
        self.L = L
        self.axes = np.stack([turn(B.axes[i][:, 0]), turn(B.axes[i][:, 1])], axis=1)
        z = np.maximum(self.P[:, 2], 0.0)
        v = {}
        t = np.arange(TURN) * 2 * math.pi / TURN
        self.drag, self.C = np.zeros((self.n, TURN, 2)), np.zeros((self.n, 2))
        for j in range(self.n):
            b, zz = i[j], round(float(z[j]), 1)
            if zz not in v:
                v[zz] = math.sqrt(2000.0 * site["qp"](zz) / RHO)
            key = (B.kind[b], B.h[b], B.w[b], B.k[b], zz if B.kind[b] == "round" else None)
            if key not in v:
                cy, cz = coefs(B.kind[b], B.h[b], B.w[b], v[zz], site["rect"], site["cyl"], B.k[b])
                v[key] = (cy * B.h[b], cz * B.w[b])
            self.C[j] = v[key]
        self.drag = np.stack([self.C[:, :1] * np.cos(t), self.C[:, 1:] * np.sin(t)], axis=-1)       # [m]
        self.half = np.maximum(WIDE * d, WIDE_BAR * self.C.max(axis=1) / 2)
        f = np.linalg.norm(self.drag, axis=-1)
        self.g = gain(f / self.half[:, None])

    def place(self, f, o, d, n, dead):
        """Put in the flow f; o, d, n – the corner, the cell and the numbers of cells of the finest level, dead – the cells without air."""
        pc, pw, first = [], [], [0]
        for p, s in zip(self.P, self.half):
            ax = []
            for a in range(3):
                x = (p[a] - o[a]) / d - 0.5
                lo, hi = max(int(math.ceil(x - s / d)), 2), min(int(math.floor(x + s / d)), n[a] - 3)
                k = np.arange(lo, hi + 1)
                ax.append((k, np.maximum(1.0 - np.abs(k - x) * d / s, 0.0)))
            c = (ax[0][0][None, None] + n[0] * (ax[1][0][None, :, None] + n[1] * ax[2][0][:, None, None])).reshape(-1)
            w = (ax[0][1][None, None] * ax[1][1][None, :, None] * ax[2][1][:, None, None]).reshape(-1)
            ok = (w > 1e-6) & ~dead[c]
            c, w = c[ok], w[ok]
            pc.append(c)
            pw.append(w / max(w.sum(), 1e-12))
            first.append(first[-1] + len(c))
        self.cells, at = np.unique(np.concatenate(pc), return_inverse=True)
        self.at, self.w, self.first = at.reshape(-1), np.concatenate(pw), np.array(first)
        # ½·C·L·g² in cells
        q = 0.5 * self.drag / d * (self.L / d)[:, None, None] * self.g[..., None] ** 2
        b = lambda a, t: np.ascontiguousarray(np.asarray(a, t)).tobytes()
        f.set_rods(b(self.cells, np.uint32), b(self.first, np.uint32), b(self.at, np.uint32), b(self.w, np.float32),
                   b(self.axes.reshape(-1, 6), np.float32), b(q, np.float32))

    def read(self, u, uu, u0):
        """The wind at the pieces of an averaged flow: the mean velocity (n, 3) and the deviation of one component, as parts of u0
        without the slowing down by the piece itself; u (cells, 3), uu – the averages of u and |u|²."""
        i = np.repeat(np.arange(self.n), np.diff(self.first))
        c = self.cells[self.at]
        v = np.stack([np.bincount(i, self.w * u[c, k], minlength=self.n) for k in range(3)], axis=1) / u0
        s = np.bincount(i, self.w * uu[c], minlength=self.n) / u0 ** 2
        y, z = (np.einsum("ij,ij->i", v, self.axes[:, k]) for k in (0, 1))
        t = (np.arctan2(z, y) % (2 * math.pi)) / (2 * math.pi) * TURN
        g = self.g[np.arange(self.n), t.astype(int) % TURN]
        return v * g[:, None], np.sqrt(np.maximum(s - (v ** 2).sum(axis=1), 0.0) / 3) * g

    def force(self, v, q):
        """The load [kN/m] (n, 3) in the axes of the wind: v – the mean wind, q – the pressure of the whole velocity [kN/m²]."""
        y, z = (np.einsum("ij,ij->i", v, self.axes[:, k]) for k in (0, 1))
        s2 = np.maximum((v ** 2).sum(axis=1), 1e-12)
        un = np.hypot(y, z)
        fy, fz = self.C[:, 0] * y * un / s2 * q, self.C[:, 1] * z * un / s2 * q
        return fy[:, None] * self.axes[:, 0] + fz[:, None] * self.axes[:, 1]


def maps(m, B, i, s, L, F, step):
    """The loads of the elements: F (n, 3) [kN/m] of the pieces (the bars i, the places s along the elements, the lengths L)."""
    from kayenn_envelope import pack
    out = []
    on = np.array([B.on[k] for k in i])
    for e in dict.fromkeys(on.tolist()):
        k = np.nonzero(on == e)[0]
        n = max(int(math.ceil(B.L[e] / step - 1e-6)), 1)
        h = B.L[e] / n
        x = np.arange(n + 1) * h
        q = np.zeros((n, 3))
        for j in k:                                      # (a piece over the border of two cells of the load)
            a, b = s[j] - L[j] / 2, s[j] + L[j] / 2
            q += np.maximum(np.minimum(x[1:], b) - np.maximum(x[:-1], a), 0.0)[:, None] / h * F[j]
        if np.abs(q).max() > 1e-6:
            out.append(dict(on=e, kind="map", n=[n], q=pack(q)))
    return out
