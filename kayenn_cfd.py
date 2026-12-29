"""Wind and snow on a building from its flow field (no Qt): the wind – a large eddy simulation around the building
(kayenn_mesh.WindFlow, the lattice Boltzmann method), the snow – falling, blown away and settling in that wind.

The wind of PN-EN 1991-1-4: at the inlet the mean wind vm(z) of the terrain with its turbulence Iv(z). The gusts that fit in the
domain are simulated, the larger ones are added by the quasi-steady theory (partial turbulence simulation: Asghari Mooneghi, Irwin,
Gan Chowdhury 2016). The characteristic pressure – the mean one and 3.5 deviations, as in qp = (1 + 7·Iv)·½ρvm² (4.8) – is given
as a coefficient of qp(h), h – the height of the building."""

import math
import threading

import numpy as np

import kayenn_envelope as V
import kayenn_windbar as R


class CfdError(Exception):
    """A message for the user (Polish, without the full stop)."""


def rust():
    import kayenn_mesh
    return kayenn_mesh


def _b(a, t):
    return np.ascontiguousarray(np.asarray(a, t)).tobytes()


U_LAT = 0.07           # the wind at the height of the building [cells per time step]
SMAG = 0.08
Z0_WALL = 0.002        # the roughness of walls and roofs [m]
LEVELS = (0.35, 1.2)   # the margins of the finer boxes round the building [heights]
SKIN = (4, 6)          # the margins of the finest box right round the walls [cells of the level before]: across, behind


class Grid:
    """The boxes of cells round the triangles T (n, 3, 3; the wind along +x, the ground z = 0); cells – of the finest level per
    height of the building; bare – only bars: the air blows through them, so the cells follow the distances of their planes and a smaller
    piece of air is enough; skin – one level more, twice finer, only right round the building, its cells about
    `skin` [m]: the maps of the pressures."""

    def __init__(self, T, cells=16, most=1.6e6, bare=False, skin=0.0):
        lo, hi = T.reshape(-1, 3).min(axis=0), T.reshape(-1, 3).max(axis=0)
        h = float(hi[2])
        B = float(hi[1] - lo[1])
        self.h, self.lo, self.hi = h, lo, hi
        s = math.sqrt(max(B, 0.2 * h) * h)
        ref = min(h, max(B, float(hi[0] - lo[0])))        # (a tower: the cells after its width)
        self.time = 1.0                                  # (the averages of a slim lattice: shorter than h/U asks for)
        if bare:
            s *= 0.6
            ref = min(max(1.8 * ref, h / 5), h)
            self.time = min(max(2 * ref / h, 0.35), 1.0)
        d = min(ref / cells, 2 * skin) if skin else ref / cells        # (a tower on a wide base: the cells after the size)
        while True:
            # the top of the building half way between the centres of cells
            d = h / max(round(h / d), 1)
            D = 4 * d
            m = max(LEVELS[0] * min(h, 1.5 * s), 5 * d)
            x0 = lo[0] - max(3 * h, 3.5 * s)
            y0 = (lo[1] + hi[1]) / 2 - B / 2 - 4.5 * s
            x0 -= 0.37 * d                               # (the walls not exactly at the centres of cells)
            y0 -= 0.37 * d
            n = [int(math.ceil((hi[0] + max(6 * h, 7 * s) - x0) / D)), int(math.ceil((hi[1] + 4.5 * s - y0) / D)),
                 int(math.ceil((h + 4.5 * s) / D))]

            def box(o, D, lim, *mg):
                r = []
                for a, (p, q) in enumerate(((lo[0] - mg[0], hi[0] + mg[1]), (lo[1] - mg[2], hi[1] + mg[2]), (0.0, h + mg[3]))):
                    i, j = int(math.floor((p - o[a]) / D + 1e-9)), int(math.ceil((q - o[a]) / D - 1e-9))
                    r.append([max(i, 2) if a < 2 else 0, min(max(j, i + 3), lim[a] - 2)])
                return r
            o = np.array([x0, y0, 0.0])
            m1 = max(LEVELS[1] * min(h, 1.5 * s), 2 * m)
            b1 = box(o, D, n, m1, 1.8 * m1, 0.8 * m1, 0.8 * m1)
            o1 = o + D * np.array([b[0] for b in b1])
            n1 = [2 * (b[1] - b[0]) for b in b1]
            b2 = box(o1, D / 2, n1, m, 1.3 * m, m, 1.2 * m)
            self.cells = [math.prod(n), math.prod(n1), 8 * math.prod(b[1] - b[0] for b in b2)]
            self.boxes = [b1, b2]
            if skin:
                o2 = o1 + D / 2 * np.array([b[0] for b in b2])
                n2 = [2 * (b[1] - b[0]) for b in b2]
                self.boxes.append(box(o2, d, n2, SKIN[0] * d, SKIN[1] * d, SKIN[0] * d, SKIN[0] * d))
                self.cells.append(8 * math.prod(b[1] - b[0] for b in self.boxes[2]))
            if self.cells[2] + self.cells[1] / 2 + self.cells[0] / 4 <= most and self.cells[-1] <= most * 1.5:
                break
            d *= 1.06
        self.close = d                                   # (the gaps of the walls – after the cells without the skin)
        self.d, self.D, self.o, self.n = d / 2 if skin else d, D, o, n
        self.per_h = h / self.d

    def work(self):
        """The updates of cells in one step of the coarsest level."""
        return sum(2 ** k * c for k, c in enumerate(self.cells))


def gust_waves(grid, L, level=0, count=None, seed=7):
    """The waves of the gusts that fit in the domain: isotropic turbulence of von Kármán of the scale L [m] with the unit
    deviation, only the part between the size of the domain and four cells of the level – on the finer ones those too small for the
    level before; the energy of the eddies too small for any cells is given to the smallest waves."""
    r = np.random.default_rng(seed + level)
    n, D = grid.n, grid.D / 2 ** level
    k0, k1 = 2 * math.pi / (min(n[1], 2 * n[2]) * D if level == 0 else 8 * D), 2 * math.pi / (4 * D)
    count = count or (180, 60, 40)[level]
    e = np.geomspace(k0, k1, count + 1)
    k = np.sqrt(e[1:] * e[:-1])
    E = 55 / (9 * math.pi) * L * (1.339 * k * L) ** 4 / 1.339 ** 4 / (1 + (1.339 * k * L) ** 2) ** (17 / 6)
    fine = np.geomspace(1e-4 / L, 1e4 / L, 4000)          # (the whole spectrum – 3/2 of the unit variance)
    Ef = 55 / (9 * math.pi) * L * (fine * L) ** 4 / (1 + (1.339 * fine * L) ** 2) ** (17 / 6)
    step = (Ef[1:] + Ef[:-1]) / 2 * np.diff(fine)
    E *= 1.5 / float(step.sum())
    E = E * np.diff(e)
    last = k > k1 / 2
    if level == 2:
        E[last] += E[last] / E[last].sum() * 1.5 * float(step[fine[1:] > k1].sum() / step.sum())
    d = r.normal(size=(count, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    a = np.cross(d, r.normal(size=(count, 3)))
    a *= (np.sqrt(2 * E) / np.linalg.norm(a, axis=1))[:, None]
    return np.column_stack([d * k[:, None] * D, a, r.uniform(0, 2 * math.pi, count)])


def flow(T, wind, cells=16, most=1.6e6, spin=1.3, time=110.0, tell=None, stop=None, grow=0.5, smag=SMAG, waves=True,
         grid=None, rods=None):
    """The flow around the triangles T. wind: dict(u – function z → the relative mean velocity, sigma – function z → the deviation
    of the gusts relative to it, L – their scale [m], z0 – the roughness of the terrain). time – of the averages in h/U. rods – the bars
    (kayenn_windbar.Rods) made for the grid."""
    M = rust()
    g = grid or Grid(np.asarray(T, float), cells, most)
    z = (np.arange(g.n[2]) + 0.5) * g.D
    uh = float(wind["u"](g.h))
    prof = np.array([float(wind["u"](x)) for x in z]) / uh * U_LAT
    sig = prof * np.array([float(wind["sigma"](x)) for x in z])
    w = [gust_waves(g, wind["L"], k) if waves else np.zeros((0, 7)) for k in range(3)]
    f = M.WindFlow(g.D, tuple(g.o), g.n, g.boxes, _b(T, np.float64), grow * g.close, _b(prof, np.float32), _b(sig, np.float32),
                   [_b(q, np.float32) for q in w], 2e-5, smag, wind["z0"], Z0_WALL,
                   max(int(1.5 * g.h / g.D), 6))
    if rods is not None:
        o, d, n = f.fine()
        dead = np.zeros(n[0] * n[1] * n[2], bool)
        dead[np.frombuffer(f.links()[2], np.uint32)] = True
        rods.place(f, o, d, n, dead)
    k = int(g.h / g.D)                                    # (the air between the inlet and the building)
    f.set_far([[max(k // 2, 2), max(int(1.5 * g.h / g.D), 4)], [1, g.n[1] - 1], [0, max(int(1.5 * g.h / g.D), 2)]])
    unit = g.h / g.D / U_LAT                              # the steps of h/U
    n0 = int(spin * g.n[0] / (U_LAT * 1.1))
    n1 = int(time * unit * g.time)
    out = []

    def job(n, avg, every=0):
        def go():
            try:
                f.run(n, avg, every)
            except Exception as ex:
                out.append(ex)
        t = threading.Thread(target=go, daemon=True)
        t.start()
        while t.is_alive():
            t.join(0.2)
            if tell is not None:
                tell(min(M.flow_done() / max(n0 + n1, 1), 1.0))
            if stop is not None and stop():
                M.cancel()
        if out:
            if "przerwano" in str(out[0]):
                raise InterruptedError
            raise CfdError(str(out[0]))
    M.reset_cancel()
    job(n0, False)
    job(n1, True, max(int(3.0 * unit), 1))
    r = Flow(f, g, np.asarray(T, float))
    r.share = sum(float((q[:, 3:6] ** 2).sum() / 6) for q in w)           # (the simulated part of the variance of the gusts)
    return r


class Flow:
    """The results: the averages of the finest level, the pressures at the walls (cp – referred to the wind at the height h)."""

    def __init__(self, f, g, T):
        self.g, self.T = g, T
        (self.o, self.d, self.n) = f.fine()
        self.o = np.array(self.o)
        m = np.frombuffer(f.mean(), np.float32).reshape(self.n[2], self.n[1], self.n[0], 6)
        q = 0.5 * U_LAT ** 2
        self.p0 = f.far()
        a, b, dead = f.links()
        a = np.frombuffer(a, np.uint32).reshape(-1, 3)
        self.at = np.frombuffer(b, np.float32).reshape(-1, 5)
        self.cell = a[:, 0].astype(int)
        self.tri, self.side, self.wall = a[:, 1].astype(int), self.at[:, 3].copy(), a[:, 2].astype(int)
        self.dead = np.zeros(self.n[2] * self.n[1] * self.n[0], bool)
        self.dead[np.frombuffer(dead, np.uint32)] = True
        self.dead = self.dead.reshape(self.n[::-1])
        r = m.reshape(-1, 6)[a[:, 0]]
        self.mean_rho = m[..., 0]
        self.u = m[..., 1:4] / U_LAT
        self.speed = np.sqrt(np.maximum(m[..., 4], 0)) / U_LAT
        self.cp = (r[:, 0] - self.p0) / 3 / q
        self.rms = np.sqrt(r[:, 5]) / 3 / q
        self.samples = f.samples
        self.air = m.reshape(-1, 6)[:, 1:5]


# ------------------------------------------------------------------------------------------------ the wind on a surface
PEAK = 3.5             # the peak factor of qp (4.8): 1 + 7·Iv = 1 + 2·3.5·Iv
QUALITY = {"fast": (9, 25.0, 0.9e6), "normal": (13, 40.0, 1.6e6), "fine": (18, 60.0, 4.0e6),   # cells per height, time [h/U], cells
           "ultra": (26, 60.0, 11.0e6)}
MAP = {"fast": 80, "normal": 120, "fine": 160, "ultra": 240}     # the cells of the maps of the loads along the model
FINEST = {"fast": 26, "normal": 36, "fine": 56, "ultra": 84}    # the cells of the air at the walls along the model (at least)


def turned(P, deg):
    """The points seen in the axes of the wind blowing towards the angle deg [°] from +X."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.asarray(P, float) @ np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def terrain_wind(vm, iv, z0):
    """The wind for `flow`: vm(z), iv(z) – the mean velocity and the intensity of the turbulence of the terrain, z0 – its roughness."""
    def make(h):
        z = max(h, 5.0)
        return dict(u=lambda q: vm(max(q, 0.0)), sigma=lambda q: iv(max(q, 0.0)), z0=z0, iv=iv(h),
                    L=300.0 * (z / 200.0) ** (0.67 + 0.05 * math.log(z0)))              # (B.1)
    return make


class WindField:
    """The wind of one direction on a Surface (kayenn_envelope): at its sample points c – the mean pressure and s – its deviation
    (referred to the mean velocity pressure at h) on the side of the normal [0] and on the other one [1], closed – the sides that
    look into the closed inside of the building."""

    def __init__(self, surf, deg, wind, quality="normal", step=None, tell=None, stop=None, site=None, skin=False):
        T = turned(surf.tri, deg)
        T[..., 2] -= surf.ground
        self.h = h = surf.top - surf.ground
        cells, time, most = QUALITY[quality]
        w = wind(h)
        self.deg, self.iv, self.map = deg, float(w["iv"]), MAP[quality]
        B = surf.bars
        box = turned(np.vstack([surf.tri.reshape(-1, 3)] + ([B.a, B.b] if B is not None else [])), deg)
        box[:, 2] -= surf.ground
        g = Grid(box, cells, most, not len(surf.tri),
                 surf.size / FINEST[quality] if skin and B is None and len(surf.tri) else 0.0)
        self.skin = len(g.boxes) > 2
        rods = self.rods = None
        if B is not None:
            i, P, L, s = B.split(g.d)
            on = ~R.covered(surf, B, i, P) & (P[:, 2] > surf.ground)
            if on.any():
                i, P, L, s = i[on], P[on], L[on], s[on]
                rods = self.rods = R.Rods(B, i, P, L, lambda v: turned(v, deg), surf.ground, site, g.d)
                self.piece = (i, P, L, s)
        f = self.flow = flow(T, w, time=time, tell=tell, stop=stop, grid=g, rods=rods)
        self.step = step or V.cell_size(surf, 0.0 if self.skin else f.d, self.map)      # (read between the cells of the air)
        self.P, self.A, self.W = surf.samples(self.step / 2.5)
        self.N = surf.nrm[self.W]
        self.slow = self.iv * math.sqrt(max(1.0 - f.share, 0.0))
        self.c, self.s, self.closed = np.zeros((2, len(self.P))), np.zeros((2, len(self.P))), np.zeros((2, len(self.P)), bool)
        if len(self.P):
            self._read(surf, f, deg)
        if not (np.isfinite(self.c).all() and np.isfinite(self.s).all()):
            raise CfdError("obliczenia przepływu stały się niestabilne – zmień dokładność obliczeń")
        if rods is not None:
            self._bars(w, site, f)

    def _bars(self, w, site, f):
        """The characteristic load of the bars [kN/m] (bar_q) from the wind at their places: the pressure qp(z) of the code changed as
        the flow changes the mean velocity and the gusts there."""
        r = self.rods
        v, dev = r.read(f.air[:, :3], f.air[:, 3], U_LAT)
        c = np.floor((r.P - f.o) / f.d).astype(int)
        shut = f.dead[tuple(np.clip(c[:, a], 0, f.n[a] - 1) for a in (2, 1, 0))]
        uh = float(w["u"](self.h))
        z = np.maximum(r.P[:, 2], 0.0)
        u0, iv, qp = (np.array([float(fn(x)) for x in z]) for fn in (lambda x: w["u"](x) / uh, w["sigma"], site["qp"]))
        # the lowest cells are slowed down by the ground more than the wind of the code: compared with the air beside the model
        side = f.u[2:, [2, 3, 4, -5, -4, -3], 2:5].mean(axis=(1, 2))[:, 0]
        zc = (np.arange(len(side)) + 0.5) * f.d
        code = np.array([float(w["u"](x)) / uh for x in zc])
        hat = np.maximum(1.0 - np.abs(zc[None] - z[:, None]) / r.half[:, None], 1e-9)       # (read as the wind at the pieces)
        a = (hat @ side) / hat.sum(axis=1) / u0 / float((side[3:7] / code[3:7]).mean())
        v /= np.where(z < 4 * f.d, np.clip(a, 0.2, 1.0), 1.0)[:, None]
        if not len(f.T):
            # bars only: the gusts of a finite time leave a mean of their own – the wind in front of the model on the same line
            p = f.u[2:-2, 2:-2, 2:5, 0].mean(axis=2)
            p = p / np.maximum(p.mean(axis=1), 1e-6)[:, None]
            from scipy.ndimage import uniform_filter
            p = uniform_filter(p, 3, mode="nearest")
            c = np.clip(((r.P[:, 1:] - f.o[1:]) / f.d - 2).astype(int), 0, np.array(p.shape)[::-1] - 1)
            v /= np.clip(p[c[:, 1], c[:, 0]], 0.75, 1.3)[:, None]
        V_ = np.linalg.norm(v, axis=1)
        s = np.maximum(np.hypot(dev, self.slow * V_), iv * V_)            # (never calmer than the undisturbed wind)
        q = qp * (V_ ** 2 + 2 * PEAK * V_ * s) / (u0 ** 2 * (1 + 2 * PEAK * iv))
        q[shut] = 0.0                                    # (inside a closed building)
        self.speed_up = V_ / u0
        self.bar_q = turned(r.force(v, q), -self.deg)

    def _read(self, surf, f, deg):
        from scipy.spatial import cKDTree
        d = f.d
        n = turned(surf.nrm, deg)
        x = f.at[:, :3].astype(float)
        far = 6.0 * d                                     # (the sides of a wall and the walls at a corner kept apart)
        side = np.einsum("ij,ij->i", n[surf.panel[f.tri]], self._tri_normals(f)[f.tri]) * f.side
        nn = n[surf.panel[f.tri]] * np.sign(side)[:, None]
        tree = cKDTree(np.hstack([x, far * nn]))
        Q = turned(self.P, deg)
        Q[:, 2] -= surf.ground
        nq = n[self.W]
        k = min(16 if self.skin else 8, len(x))
        for j, sg in enumerate((1.0, -1.0)):
            r, i = tree.query(np.hstack([Q, far * sg * nq]), k=k)
            r, i = r.reshape(len(Q), -1), i.reshape(len(Q), -1)
            w = np.exp(-(r / d) ** 2) + 1e-12
            w *= np.maximum(f.at[i, 4], 1e-6)            # (a gap narrower than a cell: only grazing links – the pressure at its mouth)
            # only the pressures of this very wall: the other face of a thin building looks the same way as the inside of this one
            off = sum(x[i, a] * nq[:, a, None] for a in range(3)) - np.einsum("ij,ij->i", Q, nq)[:, None]
            own = (np.abs(off) < 0.3 * d) & (r < 3.0 * d)
            out = ~own.any(axis=1)
            w = np.where(own, w, 0.0)
            w /= np.where(out, 1.0, w.sum(axis=1))[:, None]
            self.c[j] = (w * f.cp[i]).sum(axis=1)
            self.s[j] = (w * f.rms[i]).sum(axis=1)
            # beside the air of the closed inside?
            p = Q[out] + sg * nq[out] * 0.9 * d
            c = np.floor((p - f.o) / d).astype(int)
            ok = np.all((c >= 0) & (c < np.array(f.n)), axis=1)
            inside = np.zeros(len(p), bool)
            inside[ok] = f.dead[c[ok, 2], c[ok, 1], c[ok, 0]]
            self.closed[j, np.nonzero(out)[0]] = True
            self.shut = getattr(self, "shut", 0) + int(inside.sum())
        for w in range(len(surf.on)):                    # (the panels between the inside and the outside: which way is out)
            q = self.W == w
            a, b = self.closed[0, q].mean(), self.closed[1, q].mean()
            if max(a, b) > 0.5 and min(a, b) < 0.5:
                surf.out[w] = 1.0 if b > a else -1.0

    @staticmethod
    def _tri_normals(f):
        c = np.cross(f.T[:, 1] - f.T[:, 0], f.T[:, 2] - f.T[:, 0])
        return c / np.linalg.norm(c, axis=1)[:, None]

    def net(self, cpi=0.0, peak=True):
        """The characteristic pressure on the surface along −normal, as a coefficient of qp(h); cpi – the internal pressure (7.2.9)."""
        c = self.c * ~self.closed
        s = self.s * ~self.closed
        m = c[0] - c[1]
        k = 1.0 + 2 * PEAK * self.iv
        v = np.sqrt((2 * self.slow * m) ** 2 + s[0] ** 2 + s[1] ** 2) if peak else 2 * self.iv * np.abs(m)
        out = (m + np.sign(m) * PEAK * v) / k
        return out - cpi * (self.closed[1].astype(float) - self.closed[0])

    def forces(self, qp, cpi=0.0, peak=True):
        """The forces [kN] at the points."""
        return -(qp * self.net(cpi, peak) * self.A)[:, None] * self.N

    @property
    def has_inside(self):
        return bool(self.closed.any())


# ------------------------------------------------------------------------------------------------ the snow on a surface
FALL = 0.5             # the falling speed of snow flakes [m/s]
U_T = 0.20             # the threshold friction velocity of fresh snow [m/s]
RATE = 1.0 / 3600      # the intensity of a snowfall: 1 mm of water in an hour [kg/m²s]
Z0_SNOW = 5e-4         # the roughness of snow [m]
BLEND = 0.5            # the way over which the blown snow follows the wind (a standard deviation) [m]
BACK = 0.25            # the back flow under a wind that has left the surface: the part of the speed over it
BACK_WAY = 3.0         # the way over which the friction recovers behind it, in the lengths of the back flow
LEAVE = 0.12           # the wind leaves a surface: the part of its velocity along the normal of the surface
TRAP = 0.5             # the part of the snow carried over an edge or a ridge that stays behind it (O'Rourke: about a half)
GAMMA = 2.0            # the weight density of snow (5.3.6) [kN/m³]


def keeps(alpha):
    """The part of the snow a roof of the slope alpha [°] keeps: μ₁(α)/0.8 (Table 5.2)."""
    return np.clip((60.0 - np.asarray(alpha, float)) / 30.0, 0.0, 1.0)


def even_out(q, H, tan, roof, nx, ny, d, times):
    """The values q (columns, m) of the plan evened out `times` with the weights 1-2-1 (each – a variance of half a cell²), only between
    the columns of one roof."""
    q = np.where(roof[:, None], q, 0.0)
    i, j = np.arange(nx * ny) % nx, np.arange(nx * ny) // nx
    for st, a, n in ((1, i, nx), (nx, j, ny)):
        p = np.nonzero(a + 1 < n)[0]
        p = p[roof[p] & roof[p + st] & (np.abs(H[p] - H[p + st]) < 0.3 + 1.5 * d * np.maximum(tan[p], tan[p + st]))]
        for _ in range(times):
            g = 0.25 * (q[p + st] - q[p])
            q = q.copy()
            q[p] += g
            q[p + st] -= g
    return q


class SnowPlan:
    """The surface of a WindField in plan and the wind over it (relative to the one at the height of the building): what does not depend on the
    speed of the wind. Right behind a sharp edge or a ridge the wind leaves the surface: the cells of the air over it show the free wind,
    under it is a slow back flow – taken from the place where the wind comes back to the surface (else a bare strip as wide as the
    cells came out along every edge)."""

    def __init__(self, surf, wind):
        from scipy.ndimage import map_coordinates
        from scipy.spatial import cKDTree
        f = wind.flow
        d, n = f.d, f.n
        flag = np.zeros(n[0] * n[1] * n[2], np.uint8)
        flag[f.dead.reshape(-1)] = 8
        st = np.array([1, n[0], n[0] * n[1]])
        # the walls between the cells
        i = f.cell
        c = np.column_stack([i % n[0], i // n[0] % n[1], i // st[2]])
        e = f.at[:, :3] - (f.o + (c + 0.5) * d)
        e = np.where(np.abs(e) > 0.012 * d, np.sign(e), 0).astype(int)
        one = np.abs(e).sum(axis=1) == 1
        for a in range(3):
            q = one & (e[:, a] > 0)
            np.bitwise_or.at(flag, i[q], 1 << a)
            q = one & (e[:, a] < 0)
            np.bitwise_or.at(flag, i[q] - st[a], 1 << a)
            if a == 2:
                np.bitwise_or.at(flag, i[q], 16)
        g = 2                                            # (the ghost cells of the level)
        self.box = box = tuple(slice(g, m - g) for m in n[::-1])
        self.flag = flag = flag.reshape(n[::-1])[box].copy()
        flag[0] |= 16
        nz, ny3, nx3 = flag.shape
        # in plan: the highest surface of every column (the cells of the air divided)
        m = max(int(math.ceil(d / max(24.0 / wind.map, surf.size / (1.5 * wind.map)) - 1e-6)), 1)
        self.d = dp = d / m
        self.nx, self.ny = nx, ny = nx3 * m, ny3 * m
        self.lo = lo = f.o[:2] + g * d
        self.step = V.cell_size(surf, dp, wind.map)
        self.P, self.A, self.W = surf.samples(dp / 2.5)
        self.N = surf.nrm[self.W]
        Q = turned(self.P, wind.deg)
        Q[:, 2] -= surf.ground
        N_ = turned(self.N, wind.deg)
        N_ = N_ * np.where(N_[:, 2:] < 0, -1.0, 1.0)
        at = np.clip(((Q[:, :2] - lo) / dp).astype(int), 0, [nx - 1, ny - 1])
        col = at[:, 0] + nx * at[:, 1]
        flat = N_[:, 2] > 0.05
        h = np.zeros(nx * ny)
        np.maximum.at(h, col[flat], Q[flat, 2])
        tan = np.hypot(N_[:, 0], N_[:, 1]) / np.maximum(N_[:, 2], 1e-6)
        tol = 0.3 + 1.5 * tan * dp
        part = self.A * N_[:, 2]
        for _ in range(3):                               # (a surface over less than a half of the column – not its height)
            top = flat & (np.abs(Q[:, 2] - h[col]) < tol)
            thin = (np.bincount(col[top], part[top], minlength=nx * ny) < 0.45 * dp * dp) & (h > 0)
            if not thin.any():
                break
            low = flat & thin[col] & (Q[:, 2] <= h[col] - tol)
            h[thin] = 0.0
            np.maximum.at(h, col[low], Q[low, 2])
        top = flat & (np.abs(Q[:, 2] - h[col]) < tol) & (h[col] > 0)
        cnt = np.bincount(col[top], minlength=nx * ny)
        mean = lambda x: np.bincount(col[top], x[top], minlength=nx * ny) / np.maximum(cnt, 1)
        self.H = H = np.where(cnt > 0, mean(Q[:, 2]), 0.0)
        gx, gy = mean(N_[:, 0] / np.maximum(N_[:, 2], 1e-6)), mean(N_[:, 1] / np.maximum(N_[:, 2], 1e-6))
        self.tan = t = np.hypot(gx, gy)
        self.down = np.column_stack([gx / np.maximum(t, 1e-9), gy / np.maximum(t, 1e-9), t])
        self.roof = roof = H > 0.3
        self.at, self.col, self.top, self.flat, self.nz, self.Q, self.tan_p = at, col, top, flat, N_[:, 2], Q, tan
        # the tops of the walls on the faces of the columns (parapets)
        self.wall = np.zeros((nx * ny, 2))
        for a, size in ((0, nx), (1, ny)):
            v = np.nonzero(~flat & (np.abs(N_[:, a]) > 0.38))[0]
            c = at[v].copy()
            c[:, a] = np.round((Q[v, a] - lo[a]) / dp).astype(int) - 1
            ok = (c[:, a] >= 0) & (c[:, a] < size)
            np.maximum.at(self.wall[:, a], c[ok, 0] + nx * c[ok, 1], Q[v[ok], 2])
        i, j = np.arange(nx * ny) % nx, np.arange(nx * ny) // nx
        # where the falling snow lands: the lowest open cell over the surface
        c3 = i // m + nx3 * (j // m)
        F = flag.reshape(nz, -1)
        bed = (F & 16 != 0) & (F & 8 == 0)
        far = np.abs(np.arange(nz)[:, None] - (H / d)[None]) + np.where(bed[:, c3], 0.0, 1e6)
        kb, bad = np.argmin(far, axis=0), roof & (far.min(axis=0) > 1.6 + 1.5 * t)
        if bad.any() and (roof & ~bad).any():            # (at the edge of the building: as beside it)
            xy = lambda q: np.column_stack([i[q], j[q], 3 * H[q] / dp])
            ok = np.nonzero(roof & ~bad)[0]
            z = ok[cKDTree(xy(ok)).query(xy(np.nonzero(bad)[0]))[1]]
            kb[bad], c3[bad] = kb[z], c3[z]
        self.bed = kb * nx3 * ny3 + c3
        # the wind over the true surface (not over the steps of the cells), between the cells that are air
        air = (~f.dead[box]).astype(float)
        u, v = f.u[box], f.speed[box]
        times = int(math.ceil(2 * (0.5 * d / dp) ** 2))
        nr = np.column_stack([gx, gy, np.ones(nx * ny)]) / np.sqrt(1 + t * t)[:, None]

        def look(z):                                     # (z cells over it: the wind along it, the deviation of the gusts, the speed, the part leaving it)
            co = np.array([H / d + z * np.sqrt(1 + t * t) - 0.5, (j + 0.5) / m - 0.5, (i + 0.5) / m - 0.5])
            read = lambda a: map_coordinates(a * air, co, order=1, mode="nearest")
            q = np.column_stack([read(u[..., a]) for a in range(3)] + [read(v)]) / np.maximum(read(np.ones_like(air)), 1e-3)[:, None]
            q = even_out(q, H, t, roof, nx, ny, dp, times)
            s = np.linalg.norm(q[:, :3], axis=1)
            un = (q[:, :3] * nr).sum(axis=1)
            return ((q[:, :3] - un[:, None] * nr)[:, :2], np.sqrt(np.maximum(q[:, 3] ** 2 - s ** 2, 0.0) / 3 + (wind.slow * q[:, 3]) ** 2),
                    q[:, 3], un / np.maximum(s, 1e-9), q[:, :2])
        ut, dev, sp, leave, uh = look(1.5)
        off = roof & (leave > LEAVE)
        ut0, dev0, sp0 = ut.copy(), dev.copy(), sp
        slow = np.where(off, BACK, 1.0)
        ut[off] *= -BACK
        dev[off] *= BACK
        pos = np.column_stack([i[off], j[off]]) + 0.5
        go = uh[off] / np.maximum(np.linalg.norm(uh[off], axis=1), 1e-9)[:, None]
        cur = todo = np.nonzero(off)[0]
        land = np.full(len(todo), -1)                    # (the step at which it comes back to the surface)
        for k in range(int(3 * wind.h / dp)):
            if not len(todo):
                break
            pos = pos + go
            a, b = np.floor(pos[:, 0]).astype(int), np.floor(pos[:, 1]).astype(int)
            ok = (a >= 0) & (b >= 0) & (a < nx) & (b < ny)
            q = np.where(ok, a + nx * b, cur)
            ok &= roof[q] & (np.abs(H[q] - H[cur]) < 0.3 + 1.5 * dp * np.maximum(t[q], t[cur]))
            hit = ok & ~off[q] & (land < 0)
            land[hit] = k + 1
            p, z = todo[hit], q[hit]
            low = sp0[z] < BACK * sp0[p]                 # (a back flow slower than that)
            ut[p[low]], dev[p[low]] = ut0[z[low]], dev0[z[low]]
            # from there the friction grows from nothing: over BACK_WAY times the way it was away
            on = land > 0
            way = BACK_WAY * np.maximum(land, 2 * d / dp)
            r = BACK + (1 - BACK) * (k + 1 - land) / way
            np.minimum.at(slow, q[ok & on], np.minimum(r, 1.0)[ok & on])
            on = ok & (~on | (r < 1.0))
            todo, pos, go, cur, land = todo[on], pos[on], go[on], q[on], land[on]
        slow = np.where(ut0[:, 0] < 0, 1.0, slow)
        ut[~off] *= slow[~off, None]
        dev[~off] *= slow[~off]
        # in a back flow the fastest air is right at the surface: the largest friction of the lowest cells
        ut1, dev1, sp1, _, _ = look(0.75)
        r = math.log(1.5 * d / Z0_SNOW) / math.log(0.75 * d / Z0_SNOW)
        more = roof & ~off & (slow == 1.0) & (r * sp1 > sp0)
        ut[more], dev[more] = r * ut1[more], r * dev1[more]
        self.u, self.dev, self.lg = ut, dev, 0.4 / math.log(1.5 * d / Z0_SNOW)
        self.lee = np.where(off, 2, np.where(roof & (ut0[:, 0] < 0), 1, 0)).astype(np.uint8)

    def carry(self, U):
        """What the gusts carry towards +x, −x, +y, −y [kg/ms] – the mean over the velocities at a place (a normal distribution round the mean
        one); U – the wind at the height of the building [m/s]. The transport of a velocity: Pomeroy, Gray 1990."""
        a, w = np.polynomial.hermite_e.hermegauss(7)
        w = w / w.sum()
        out = np.zeros((len(self.H), 4))
        on = np.nonzero(self.roof)[0]
        u, s = self.u[on] * U, self.dev[on] * U
        r = np.zeros((len(on), 4))
        for ai, wi in zip(a, w):
            for aj, wj in zip(a, w):
                x, y = u[:, 0] + ai * s, u[:, 1] + aj * s
                v = np.hypot(x, y)
                ust = self.lg * v
                q = wi * wj * 0.68 * 1.25 / 9.81 * U_T / np.maximum(ust, U_T) * np.maximum(ust ** 2 - U_T ** 2, 0.0) / np.maximum(v, 1e-9)
                r += q[:, None] * np.maximum(np.column_stack([x, -x, y, -y]), 0.0)
        out[on] = r
        return out


class SnowField:
    """The snow blown by the wind of a WindField at the points P of its surface (areas A, panels W): s – the load on the horizontal
    projection as a part of the snow on the ground; v10 – the wind at 10 m during the snowfall [m/s], vm – the mean velocity of the
    terrain (its profile), sk [kN/m²]; guard – snow guards (nothing slides)."""

    def __init__(self, surf, wind, vm, v10=5.0, sk=0.9, guard=False):
        f, M = wind.flow, rust()
        g = getattr(wind, "plan", None)
        if g is None:
            g = wind.plan = SnowPlan(surf, wind)
        d, nx, ny, H, t, roof = g.d, g.nx, g.ny, g.H, g.tan, g.roof
        U = v10 * float(vm(wind.h)) / float(vm(10.0))
        u, v = f.u[g.box] * U, f.speed[g.box] * U
        dev = np.sqrt(np.maximum(v ** 2 - (u ** 2).sum(axis=-1), 0.0) / 3)
        K = 0.1 * wind.h * dev + 0.02 * v * f.d
        nz, my, mx = g.flag.shape
        r = np.frombuffer(M.snow_drift([mx, my, nz], f.d, _b(np.concatenate([u, K[..., None]], axis=-1), np.float32), g.flag.tobytes(),
                                       _b(np.zeros(g.flag.size), np.float32), FALL, 400), np.float32)
        # the snow blown along the surface; it follows the changes of the wind over some way
        times = int(math.ceil(2 * (max(BLEND, d) / d) ** 2))
        q = even_out(np.column_stack([g.carry(U), np.where(roof, r[g.bed], 0.0)]), H, t, roof, nx, ny, d, times)
        qv, s = q[:, :4], q[:, 4]
        h = np.where(roof, H, 0.0)
        s = np.frombuffer(M.snow_blow(nx, ny, d, _b(h, np.float32), _b(t, np.float32), _b(qv, np.float32), _b(s, np.float32),
                                      _b(g.wall, np.float32), g.lee.tobytes(), sk / 9.81 * 1000, RATE, GAMMA / 9.81 * 1000, TRAP),
                          np.float32) / (sk / 9.81 * 1000)
        self.raw, self.qv = s.copy(), qv
        keep, down = np.ones(nx * ny) if guard else keeps(np.degrees(np.arctan(t))), g.down
        if guard:
            down = np.column_stack([down[:, :2], np.minimum(down[:, 2], 0.2)])
        s = np.frombuffer(M.snow_settle(nx, ny, d, _b(h, np.float32), _b(down, np.float32), _b(keep, np.float32), _b(g.wall, np.float32),
                                        _b(np.where(roof, s, 0.0) * sk, np.float32), sk, GAMMA), np.float32) / sk
        s = even_out(s[:, None], H, t, roof, nx, ny, d, int(math.ceil(2 * (0.3 / d) ** 2)))[:, 0]       # (the steps of the cells)
        self.plan, self.H, self.nx, self.ny, self.lo, self.d = s, H, nx, ny, g.lo, d
        self.P, self.A, self.W, self.step, self.flat = g.P, g.A, g.W, g.step, g.nz
        self.s = np.where(g.top, s[g.col], 0.0)
        # a point beside a wall in a column of the higher roof: as in the next column of its own roof
        at, Qz, tan = g.at, g.Q[:, 2], g.tan_p
        off = np.nonzero(g.flat & ~g.top)[0]
        if len(off):
            i, j = at[off, 0], at[off, 1]
            best, val = np.full(len(off), 9.0), np.zeros(len(off))
            for b in range(-1, 2):
                for a in range(-1, 2):
                    x, y = i + a, j + b
                    ok = (x >= 0) & (y >= 0) & (x < nx) & (y < ny)
                    p = np.where(ok, x + nx * y, 0)
                    far = np.abs(H[p] - Qz[off]) + 0.01 * (a * a + b * b)
                    use = ok & roof[p] & (far < 0.3 + 1.6 * tan[off] * d) & (far < best)
                    best, val = np.where(use, far, best), np.where(use, s[p], val)
            # … when nothing covers it (more than a cell under the higher roof it is inside)
            z = np.stack([np.where((i + a >= 0) & (i + a < nx) & (j + b >= 0) & (j + b < ny), H[np.clip(i + a, 0, nx - 1) + nx * np.clip(
                j + b, 0, ny - 1)], 1e9) for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1))])
            val[~np.any(np.abs(z - Qz[off]) < 0.3 + 1.6 * tan[off] * d, axis=0)] = 0.0
            self.s[off] = val

    def forces(self, sk):
        F = np.zeros((len(self.s), 3))
        F[:, 2] = -sk * self.s * self.flat * self.A
        return F


def still_snow(surf, step, sk, guard=False):
    """The undrifted snow of the code: μ₁(α)·sk on every highest surface. Returns (the points, their areas, panels, μ, forces)."""
    P, A, W = surf.samples(step / 2.5)
    nz = np.abs(surf.nrm[W][:, 2])
    al = np.degrees(np.arccos(np.clip(nz, 0, 1)))
    mu = 0.8 * (np.where(al < 89, 1.0, 0.0) if guard else keeps(al))
    c = np.floor((P[:, :2] - P[:, :2].min(axis=0)) / step).astype(int)
    col = c[:, 0] + (c[:, 0].max() + 1) * c[:, 1]
    h = np.full(col.max() + 1, -np.inf)
    fl = nz > 0.05
    np.maximum.at(h, col[fl], P[fl, 2])
    mu = np.where(fl & (P[:, 2] > h[col] - 0.3 - 1.5 * step * np.sqrt(1 - nz ** 2) / np.maximum(nz, 1e-6)), mu, 0.0)
    F = np.zeros((len(P), 3))
    F[:, 2] = -sk * mu * nz * A
    return P, A, W, mu, F


# ------------------------------------------------------------------------------------------------ the load cases of a model
CPI = (0.2, -0.3)      # the internal pressures of 7.2.9(6)
SPEEDS = np.arange(4.0, 10.01, 0.5)    # the mean winds during the snowfalls tried [m/s at 10 m]: from the threshold of drifting (about
#                        4.5 m/s: O'Rourke et al. 2005) to a strong wind blowing through all of them


def drifts(surf, wind, vm, sk, guard=False):
    """The most unfavourable snow blown by the wind of a WindField: [(the speed, SnowField)]. A stronger wind blows more snow off the
    building, yet the drifts behind ridges, steps and parapets grow up to some speed – that one is looked for: the speed with the most
    snow above the natural cover, and another one when its deepest drift is by over 15 % higher. Without drifts – the speed that makes the snow the
    most uneven (blown off one side of a ridge, as the case of 5.3.3 (4) with a half of the snow there); [] – nor that: the undrifted snow decides."""
    got, side = [], []
    for v in SPEEDS:
        q = SnowField(surf, wind, vm, float(v), sk, guard)
        a = q.A * np.where(q.flat > 0.05, q.flat, 0.0)
        o = np.argsort(-q.s)
        c = np.cumsum(a[o])
        lim = max(0.002 * float(a.sum()), 0.5)           # (the mean of the deepest 0.5 m² or more: not a single cell)
        n = int(np.searchsorted(c, lim)) + 1
        top = float((q.s[o][:n] * a[o][:n]).sum() / max(c[min(n, len(c)) - 1], 1e-9))
        e = (q.P[:, :2] - (a[:, None] * q.P[:, :2]).sum(axis=0) / max(a.sum(), 1e-9))
        side.append(float(np.max(np.abs((a * q.s) @ e) / np.maximum(a @ np.abs(e), 1e-9))))      # (all of it on one half – 0.5)
        got.append((float((a * np.maximum(q.s - 1.0, 0.0)).sum() / max(a.sum(), 1e-9)), top, float(v), q))
    best = max(got, key=lambda g: g[0])
    deep = max(got, key=lambda g: g[1])
    if best[0] < 0.002 and deep[1] < 1.1:
        k = int(np.argmax(np.array(side) > 0.95 * max(side)))
        return [(got[k][2], got[k][3])] if side[k] > 0.1 else []
    out = [best]
    if deep[1] > 1.15 * best[1]:
        out.append(deep)
    return [(g[2], g[3]) for g in out]


def directions(axis, dirs):
    """The angles the wind blows towards, from +X [°]."""
    return [round((float(axis) + float(d)) % 360.0, 3) for d in dirs]


def study(m, p, site, tell=None, stop=None, keep=None):
    """The wind or the snow on a model for all directions. p: kind "wiatr" | "śnieg", els, ground, closed (envelope), axis, dirs,
    quality; the snow – sk, guard. site: dict(vm, iv, qp – functions of z, z0). keep – a dict of the flow fields
    already computed (kept between the wind and the snow). tell(stage, text, frac). Returns dict(S, h, qp, step, T – the pieces of
    the surface to show, cases = [dict(key, deg, cpi | v10, parts, sum, val – the load at the pieces [kN/m²])], calm – the directions without drifts])."""
    from scipy.spatial import cKDTree
    say = tell or (lambda *a: None)
    snow = p["kind"] == "śnieg"
    if snow and not any(V.surfaces(m, p.get("els") or ())):
        raise CfdError("śnieg CFD wymaga powierzchni – okładzin, płyt albo brył; konstrukcja z samych prętów nie zatrzymuje śniegu")
    S = V.envelope(m, p.get("els") or (), p.get("ground"), p.get("closed", True), bars=True, bare=not snow)
    h = S.top - S.ground
    if h < 0.5:
        raise CfdError("model jest niższy niż 0,5 m nad terenem – sprawdź poziom terenu")
    qp = float(site["qp"](h))
    wind = terrain_wind(site["vm"], site["iv"], site["z0"])
    show = max(S.size / (1.4 * MAP[p["quality"]]), 0.1)
    T, (C, _, CW) = S.pieces(show), S.samples(show)
    out = dict(S=S, bars=[], h=h, qp=qp, T=T, W=CW, cases=[], calm=[], vh=float(site["vm"](h)))

    def put(key, P, A, W, step, F, val, f=None, **kw):
        parts, total, bars = V.Catch(m, S, P, A, W, step).parts(F, down=snow) if len(P) else [], F.sum(axis=0), None
        near = cKDTree(np.hstack([P, 50.0 * W[:, None]])).query(np.hstack([C, 50.0 * CW[:, None]]))[1] if len(P) else []
        if f is not None and f.rods is not None:
            i, X, L, s = f.piece
            parts = parts + R.maps(m, S.bars, i, s, L, f.bar_q, max(f.flow.d, 0.1))
            total = total + (f.bar_q * L[:, None]).sum(axis=0)
            kinds = {(S.bars.on[k], S.bars.kind[k]) for k in i}
            out["bars"] = [(q, sorted({e for e, t in kinds if t == q})) for q in ("sharp", "rect", "round") if any(t == q for _, t in kinds)]
            bars = dict(on=[S.bars.on[k] for k in i], P=X, q=f.bar_q, L=L, speed=f.speed_up)
        out["cases"].append(dict(key=key, parts=parts, sum=total, val=val[near], bars=bars, **kw))
        out["step"] = step
    if snow:
        step = V.cell_size(S, 0.0, MAP[p["quality"]])
        P, A, W, mu, F = still_snow(S, step, p["sk"], p.get("guard"))
        put("0", P, A, W, step, F, mu * p["sk"], deg=None, v10=0.0)
    todo = directions(p["axis"], p["dirs"])
    for k, deg in enumerate(todo):
        sig = (deg, p["quality"], S.tri.tobytes(), round(site["iv"](h), 6), site["z0"], S.ground, S.bar_sig(), snow)
        f = (keep or {}).get(sig)
        stage = f"d{k}"
        if f is None:
            say(stage, "", 0.0)
            f = WindField(S, deg, wind, p["quality"], tell=lambda x: say(stage, "", x), stop=stop, site=site,
                          skin=not snow)               # (the drifts are calibrated on the cells without the skin)
            if keep is not None:
                while len(keep) >= 8:
                    keep.pop(next(iter(keep)))
                keep[sig] = f
        say(stage, "", 1.0)
        if stop is not None and stop():
            raise InterruptedError
        if snow:
            got = drifts(S, f, site["vm"], p["sk"], p.get("guard"))
            if not got:
                out["calm"].append(deg)
            for n, (v, q) in enumerate(got, 1):
                put(f"{deg:g}/{n}", q.P, q.A, q.W, q.step, q.forces(p["sk"]), q.s * p["sk"] * (q.flat > 0.05), deg=deg, v10=float(v), n=n)
        else:
            for c in CPI if f.has_inside else (None,):
                F = f.forces(qp, c or 0.0)
                put(f"{deg:g}" + ("" if c is None else f"/{c:g}"), f.P, f.A, f.W, f.step, F, qp * f.net(c or 0.0) * S.out[f.W],
                    f=f, deg=deg, cpi=c)
            out["inside"], out["skin"] = f.has_inside, f.skin
    return out
