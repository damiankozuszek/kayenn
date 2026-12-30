"""The loads of surfaces as a map of colours (no Qt): the loads lying on one plate added up where they overlap, the scale of the colours of
what is shown. A piece – a convex polygon in the plane of the plate (n, 2) with an affine load G (3 × 3): the load at (u, v) = G @ [1, u, v]
[kN/m²], in the global axes."""
import numpy as np

from kayenn_model import clip_convex

EPS = 1e-7                      # the smallest area of a piece [m²]
PLAIN = 8                       # up to so many different values – a legend of the values, more – a scale
SIGNED = ("#1e4fa3", "#4f8fd0", "#a9cdea", "#f1f3f6", "#f8c3ad", "#e9735a", "#b3172a")      # pulls off the surface … presses on it
SNOW = ("#d9edf9", "#8fc7ea", "#4f97d6", "#4a62c4", "#6a35a8", "#8c1a75")
OTHER = ("#fdeccb", "#fbcf87", "#f4a63f", "#dd7a1c", "#ad5210", "#74330b")


def newell(P):
    """The unit normal of a flat loop."""
    P = np.asarray(P, float)
    Q = np.roll(P, -1, axis=0)
    n = np.cross(P - P[0], Q - P[0]).sum(axis=0)
    l = float(np.linalg.norm(n))
    return n / l if l > 1e-12 else np.array([0.0, 0.0, 1.0])


def frame(P):
    """(a point, the normal, u, v) of the plane of a loop."""
    P = np.asarray(P, float)
    n = newell(P)
    u = np.cross([0.0, 0.0, 1.0], n)
    u = u / np.linalg.norm(u) if np.linalg.norm(u) > 1e-6 else np.array([1.0, 0.0, 0.0])
    return P[0], n, u, np.cross(n, u)


def area(P):
    x, y = P[:, 0] - P[0, 0], P[:, 1] - P[0, 1]
    return 0.5 * float(x @ np.roll(y, -1) - y @ np.roll(x, -1))


def ccw(P):
    P = np.asarray(P, float)
    return P if area(P) >= 0 else P[::-1]


def _half(P, a, d, inside):
    """The part of the convex polygon P on the left (inside) or on the right of the line from a along d."""
    s = d[0] * (P[:, 1] - a[1]) - d[1] * (P[:, 0] - a[0])
    s = s if inside else -s
    if (s >= 0).all():
        return P
    if (s <= 0).all():
        return P[:0]
    out = []
    for i in range(len(P)):
        j = (i + 1) % len(P)
        if s[i] >= 0:
            out.append(P[i])
        if (s[i] >= 0) != (s[j] >= 0):
            out.append(P[i] + s[i] / (s[i] - s[j]) * (P[j] - P[i]))
    return np.asarray(out)


def _ok(P):
    return len(P) > 2 and area(np.asarray(P)) > EPS


def minus(P, Q):
    """The convex pieces of P outside Q (both convex, counter-clockwise)."""
    out = []
    for k in range(len(Q)):
        a, d = Q[k], Q[(k + 1) % len(Q)] - Q[k]
        R = _half(P, a, d, False)
        if _ok(R):
            out.append(R)
        P = _half(P, a, d, True)
        if not _ok(P):
            break
    return out


def overlay(layers):
    """[(a polygon, G)] that may overlap → the same loads as pieces apart, added up."""
    out = []                                             # (polygon, G, its box)
    box = lambda P: (*P.min(axis=0), *P.max(axis=0))
    for Q, G in layers:
        Q = ccw(Q)
        if not _ok(Q):
            continue
        b, rest, new = box(Q), [Q], []
        for x in out:
            P, H, a = x
            if a[0] >= b[2] - 1e-9 or b[0] >= a[2] - 1e-9 or a[1] >= b[3] - 1e-9 or b[1] >= a[3] - 1e-9:
                new.append(x)
                continue
            I = np.asarray(clip_convex(P, Q))
            if not _ok(I):
                new.append(x)
                continue
            new.append((I, H + G, box(I)))
            new += [(R, H, box(R)) for R in minus(P, Q)]
            rest = [R for r in rest for R in minus(r, P)]
        out = new + [(R, G, box(R)) for R in rest]
    return [(P, G) for P, G, _ in out]


def at(G, uv):
    """The loads (n, 3) of the affine G at the points uv."""
    uv = np.asarray(uv, float)
    return np.column_stack([np.ones(len(uv)), uv]) @ G.T


def affine(v, w=None, a=None, b=None):
    """G of a constant load v, or varying from v at the point a to w at b (uv)."""
    G = np.zeros((3, 3))
    G[:, 0] = v
    if w is not None:
        d = np.subtract(b, a)
        k = np.subtract(w, v)[:, None] * (d / float(d @ d))[None]
        G[:, 1:] = k
        G[:, 0] -= k @ np.asarray(a, float)
    return G


def signed(q, press):
    """The loads q (n, 3) as numbers: + presses on the surface (press – the direction of pressing), − pulls off it; along the surface –
    + downwards."""
    q = np.asarray(q, float).reshape(-1, 3)
    n = np.linalg.norm(q, axis=1)
    p = q @ np.asarray(press, float)
    return np.where(np.where(np.abs(p) > 0.02 * n, p, -q[:, 2]) < 0, -n, n)


def crop(P, s, lo, hi):
    """The part of the convex polygon P (n, k), with the linear values s, where lo <= s <= hi: (the polygon, the values)."""
    for lim, sg in ((lo, 1.0), (hi, -1.0)):
        d = sg * (s - lim)
        if (d >= 0).all():
            continue
        if (d <= 0).all():
            return P[:0], s[:0]
        A, B = [], []
        for i in range(len(P)):
            j = (i + 1) % len(P)
            if d[i] >= 0:
                A.append(P[i])
                B.append(s[i])
            if (d[i] >= 0) != (d[j] >= 0):
                t = d[i] / (d[i] - d[j])
                A.append(P[i] + t * (P[j] - P[i]))
                B.append(s[i] + t * (s[j] - s[i]))
        P, s = np.asarray(A), np.asarray(B)
    return P, s


class Scale:
    """The colours of the loads shown: values – all of them (an array), const – they are constant on their pieces; kind "snow" – the
    colours of the snow. A few different values – each its own colour (`vals`), else bands (`edges`)."""

    def __init__(self, values, const=True, kind=""):
        v = np.asarray(values, float)
        self.top = float(np.abs(v).max()) if len(v) else 0.0
        self.unit = 10.0 ** (np.floor(np.log10(self.top)) - 2) if self.top > 0 else 1.0      # (three digits)
        self.edges = None
        self.zero = 0.5 * self.unit
        every, v = v, v[np.abs(v) > self.zero]
        self.vals = np.unique(np.round(v / self.unit)) * self.unit
        self.signed = bool((v < 0).any())
        self.base = SIGNED if self.signed or kind == "wind" else SNOW if kind == "snow" else OTHER
        if len(v) and (not const or len(self.vals) > PLAIN):
            lo, hi = float((v if const else every).min()), float((v if const else every).max())
            if not const:
                lo, hi = min(lo, 0.0) if lo < 0.35 * hi else lo, max(hi, 0.0) if hi < 0 and hi > 0.35 * lo else hi
            step = (hi - lo) / 9 or self.top / 9
            e = 10.0 ** np.floor(np.log10(step))
            step = next(k * e for k in (1, 2, 2.5, 5, 10) if k * e >= step * 0.999)
            a, b = np.floor(lo / step + 1e-6), np.ceil(hi / step - 1e-6)
            self.edges = np.arange(a, max(b, a + 1) + 1) * step
            self.step = step
        self.n = len(self.vals) if self.edges is None else len(self.edges) - 1
        self.cols = [self._col(k) for k in range(self.n)]

    def _col(self, k):
        c = self.vals[k] if self.edges is None else (self.edges[k] + self.edges[k + 1]) / 2
        if self.base is SIGNED:
            far = self.top if self.edges is None else max(abs(self.edges[0] + self.edges[1]), abs(self.edges[-1] + self.edges[-2])) / 2
            t = 0.5 + 0.5 * np.clip(c / (far or 1.0), -1, 1) * (0.72 if self.n == 1 else 1.0)
            t = t if self.edges is not None else 0.5 + np.sign(c) * max(abs(t - 0.5), 0.12)
        elif self.n == 1:
            t = 0.42
        elif self.edges is None:
            t = float(k) / (self.n - 1) * 0.92 + 0.04
        else:
            t = k / (self.n - 1)
        C = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in self.base], float)
        x = np.linspace(0, 1, len(C))
        return "#" + "".join("%02x" % int(round(np.interp(t, x, C[:, j]))) for j in range(3))

    def of(self, v):
        """The numbers of the colours of the values (−1 – nothing there)."""
        v = np.asarray(v, float)
        if not self.n:
            return np.full(v.shape, -1)
        if self.edges is None:
            k = np.abs(v[..., None] - self.vals).argmin(axis=-1)
        else:
            k = np.clip(np.floor(v / self.step + 1e-9).astype(int) - int(round(self.edges[0] / self.step)), 0, self.n - 1)
        return np.where(np.abs(v) > self.zero, k, -1)

    def rows(self, num, unit="kN/m²"):
        """The legend from the largest value: [(colour, text)]; num(value) – the number as a text."""
        if self.edges is None:
            return [(self.cols[k], f"{num(self.vals[k])} {unit}") for k in range(self.n - 1, -1, -1)]
        return [(self.cols[k], f"{num(self.edges[k])} … {num(self.edges[k + 1])} {unit}") for k in range(self.n - 1, -1, -1)]


# ---------------------------------------------------------------------- loads of lines
def _axis(w):
    """The unit direction of a load for its sign: + downwards; a horizontal one – along X (Y)."""
    w = np.asarray(w, float) / np.linalg.norm(w)
    if abs(w[2]) > 0.02:
        return -w if w[2] > 0 else w
    return -w if w[int(np.argmax(np.abs(w) > 1e-6))] < 0 else w


def lines(pieces):
    """Loads of straight pieces of lines [(A, B, the load at A, at B [kN/m])] → those of one direction on one line added up:
    [(A, B, the direction, the value at A, at B)] – a value of one sign on a piece (down – +, up – −; horizontal ones without a sign);
    the direction None – it turns along the piece (the two loads instead of the values)."""
    out, by = [], {}
    for A, B, p, q in pieces:
        A, B, p, q = (np.asarray(x, float) for x in (A, B, p, q))
        l, np_, nq = (float(x @ x) ** 0.5 for x in (B - A, p, q))
        if l < 1e-6 or max(np_, nq) < 1e-9:
            continue
        ax = _axis(p if np_ >= nq else q)
        if max(float(x @ x) for x in (p - (p @ ax) * ax, q - (q @ ax) * ax)) > (2e-3 * max(np_, nq)) ** 2:
            out.append((A, B, None, p, q))
            continue
        d = (B - A) / l
        if d[int(np.argmax(np.abs(d) > 1e-6))] < 0:
            A, B, p, q, d = B, A, q, p, -d
        o = A - (A @ d) * d
        by.setdefault((*np.round(d, 3) + 0.0, *np.round(o, 3) + 0.0, *np.round(ax, 2) + 0.0), []).append((A @ d, B @ d, p @ ax, q @ ax, A, B, ax, d))
    for L in by.values():
        t = np.sort([x[k] for x in L for k in (0, 1)])
        t = t[np.concatenate([[True], np.diff(t) > 1e-6])]
        V = np.zeros((len(t) - 1, 2))
        on = np.zeros(len(t) - 1, bool)
        for a, b, p, q, *_ in L:
            i, j = np.searchsorted(t, [a - 2e-6, b - 2e-6])
            s = np.clip((np.stack([t[i:j], t[i + 1:j + 1]], axis=1) - a) / (b - a), 0, 1)
            V[i:j] += p + (q - p) * s
            on[i:j] = True
        A, _, ax, d = L[0][4:]
        at = lambda x: A + (x - A @ d) * d
        flat = abs(ax[2]) <= 0.02
        for k in np.nonzero(on)[0]:
            a, b = V[k]
            if max(abs(a), abs(b)) < 1e-9:
                continue
            cut = [(t[k], a), (t[k + 1], b)]
            if a * b < 0:
                cut.insert(1, (t[k] + (t[k + 1] - t[k]) * a / (a - b), 0.0))
            for (u, p), (v, q) in zip(cut[:-1], cut[1:]):
                sg = -1.0 if flat and p + q < 0 else 1.0
                out.append((at(u), at(v), sg * ax, sg * p, sg * q))
    return out


def off(q, d):
    """The unit directions of the ordinates of a diagram: from the side the loads q (n, 3) push from, over the lines of the directions d; of a load along the
    line – square to it, downwards."""
    q, d = np.asarray(q, float), np.asarray(d, float)
    n = np.linalg.norm(q, axis=1)
    out = -q / np.maximum(n, 1e-12)[:, None]
    along = np.linalg.norm(np.cross(out, d), axis=1) < 0.3
    for ax in ((0.0, 0.0, -1.0), (0.0, 1.0, 0.0)):
        v = np.asarray(ax) - (d @ np.asarray(ax))[:, None] * d
        l = np.linalg.norm(v, axis=1)
        on = along & (l > 0.3)
        out[on] = v[on] / l[on, None]
        along = along & ~on
    return out, np.linalg.norm(np.cross(-q / np.maximum(n, 1e-12)[:, None], d), axis=1) < 0.3
