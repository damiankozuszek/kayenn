"""KAYENN – the lengths of buckling of bars from the buckling of the whole structure (PN-EN 1993-1-1, 5.2.2(8)): the modes of the model under
the axial forces of every ultimate combination; a bar buckles with the first mode it takes part in: Ncr = αcr · N, Lcr = π √(EI / Ncr). Used by
the design of steel and timber bars (kayenn_bars). No Qt.

A bar takes part in a mode when its own compression does at least SHARE of the work of its bending there, and its bending at least SHARE of the
work of the compression (a pinned column leaning on the others only turns). A mode that moves the ends of the bar across it – sway – gives a
length of any size; one that does not – at most the distance of the places held. Modes over FAR are not looked for: N / Ncr ≤ 1 / FAR = 0.04 –
buckling may be left out (6.3.1.2(4))."""
import copy
import math

import numpy as np

import kayenn_fem as K

FAR = 25.0
SHARE = 0.1
SWAY = 0.05                                              # the part of the turn of the chord in ∫ v′² – a mode with sway
LEAST = 1e-6                                             # a bar with less of the work of a mode does not take part in it (rounding)
SAME = 0.01                                              # the axial forces of two combinations proportional within
STEPS = (10, 40, 120)                                    # the numbers of the modes looked for, one after another
ROOM = 1.5e9                                             # [B] of the vectors of the solver


class Bars:
    """What the bars of a model do in a mode: the work of the bending and of the axial force about both axes."""

    def __init__(self, fe):
        self.n = np.array([b["n"] for b in fe.beams], int)
        self.R = np.array([b["R"] for b in fe.beams])
        self.e = np.array([b["e"] for b in fe.beams], float)
        self.L = np.array([b["L"] for b in fe.beams])
        g = lambda k: np.array([float(b["p"].get(k) or 0.0) for b in fe.beams])
        E, G = g("E"), g("G")
        EI = np.stack([E * g("Iy"), E * g("Iz")], axis=1)                    # (about y – the deflection along z)
        GA = np.stack([G * g("Asz"), G * g("Asy")], axis=1)
        self.EI, self.ph = EI, np.divide(12 * EI, GA * self.L[:, None] ** 2, out=np.zeros_like(EI), where=GA > 0)
        self.solid = np.array([b["p"].get("work", "pręt") == "pręt" for b in fe.beams])
        self.rel = [(b, a, *(v[k] for k in ((4, 10), (5, 11))[a])) for b, v in fe.rel.items() for a in (0, 1) if max(v[4 + a], v[10 + a]) >= 0]

    def ends(self, U):
        """The displacements (bars, ends, 3) in the axes of the bars and the slopes (bars, ends, 2) of the deflections along z and y."""
        u, r = U[self.n][..., :3], U[self.n][..., 3:]
        u = np.einsum("bij,bkj->bki", self.R, u + np.cross(r, self.e[:, None]))
        r = np.einsum("bij,bkj->bki", self.R, r)
        return u, np.stack([-r[..., 1], r[..., 2]], axis=-1)

    def work(self, U):
        """(the work of bending, ∫ v′² dx, ∫ v′² of the bar bent between its ends) – bars × 2 (about y, about z)."""
        u, s = self.ends(U)
        L = self.L[:, None]
        c = np.stack([u[:, 1, 2] - u[:, 0, 2], u[:, 1, 1] - u[:, 0, 1]], axis=1) / L
        a, b = s[:, 0] - c, s[:, 1] - c
        for k, x, ka, kb in self.rel:                    # a hinge or a spring at an end: the slope of the bar itself
            p, D = self.ph[k, x], self.EI[k, x] / self.L[k] / (1 + self.ph[k, x])
            M = D * np.array([[4 + p, 2 - p], [2 - p, 4 + p]])
            t = np.array([a[k, x], b[k, x]])
            free, kk = np.array([ka >= 0, kb >= 0]), np.maximum([ka, kb], 0.0)
            S, f = M + np.diag(kk), kk * t               # M φ = k (θ − φ)
            for i in (0, 1):
                if not free[i]:
                    S[i], f[i] = np.eye(2)[i], t[i]
            a[k, x], b[k, x] = np.linalg.solve(S, f)
        even, odd = (b - a) / 2, (a + b) / 2
        Ue = self.EI / L * (4 * even ** 2 + 12 * odd ** 2 / (1 + self.ph))
        own = L / 30 * (4 * a * a + 4 * b * b - 2 * a * b)
        on = self.solid[:, None]
        return Ue * on, c * c * L + own * on, own * on


def _stiff(fe, state, hinges):
    """The model with the bars in the state of a nonlinear solution: slack, broken and yielding ones without a stiffness, hinges."""
    f = copy.copy(fe)
    f.beams, f.rel = list(fe.beams), {k: np.array(v, float) for k, v in fe.rel.items()}
    for k, s in enumerate(state):
        if s in (K.ST_SLACK, K.ST_BROKEN, K.ST_YIELD):
            b = f.beams[k]
            f.beams[k] = {**b, "p": {**b["p"], "E": b["p"]["E"] * 1e-6, "G": b["p"]["G"] * 1e-6}}
    for k, h in enumerate(hinges):
        for end, ax in h:
            f.rel.setdefault(k, np.full(12, -1.0))[6 * end + (4 if ax == "My" else 5)] = 0.0
    m = f._model()
    with K._rust():
        m.factor()
    return f, m


def _solver(fe):
    m = fe._fact_m
    if m is None or not m.ready:
        m = fe._model()
        with K._rust():
            m.factor()
    return m


def _groups(N):
    """The rows of N (combinations × bars) with proportional forces: [(the row with the largest forces, all the rows)]."""
    top = np.maximum(N.max(axis=1), 0.0)
    left, out = [r for r in np.argsort(-top, kind="stable") if top[r] > 1e-6], []
    V = N / np.maximum(top, 1e-9)[:, None]
    left = np.array(left, int)
    while len(left):
        r = left[0]
        same = np.abs(V[left] - V[r]).max(axis=1) <= SAME
        out.append((int(r), left[same]))
        left = left[~same]
    return out


def find(fe, parts, N, states=None, progress=None):
    """parts – [dict(axis 0/1 – buckling about y/z, bars – {bar of the model: the axis there}, a, b – (node, offset) of the ends, d – the direction of
    the deflection, EI, N – the largest compression in every combination, L – the distance of the places held, one – a single finite element)];
    N – the compression of the bars (combinations × bars); states – None or [(state, hinges)] of every combination.
    → (Lcr – parts × combinations, NaN – not found; α of the first mode of every combination; of the first one that moves the ends of the parts; the texts
    of what failed)."""
    nr = len(N)
    out, first, move_, bad = np.full((len(parts), nr), np.nan), np.full(nr, np.inf), np.full(nr, np.inf), []
    of = {}                                              # the combinations with one state of the bars together
    for r in range(nr):
        key = None if states is None or not states[r][0].any() else (states[r][0].tobytes(), repr(states[r][1]))
        of.setdefault(key, []).append(r)
    todo = [(rows, g) for rows in of.values() for g in _groups(N[rows])]
    done = {}
    idx = [np.array(list(p["bars"]), int) for p in parts]
    ax = [np.array(list(p["bars"].values()), int) for p in parts]
    EI = np.array([p["EI"] for p in parts])
    L0 = np.array([p["L"] for p in parts])
    one = np.array([p["one"] for p in parts], bool)
    P = np.array([p["N"] for p in parts]).reshape(len(parts), nr)
    for g, (rows, (r0, same)) in enumerate(todo):
        K.say(progress, "solve", "wyboczenie konstrukcji", g / len(todo))
        rows = np.array(rows)
        r, same = int(rows[r0]), rows[same]
        key = id(rows) if states is None else (states[r][0].tobytes(), repr(states[r][1]))
        try:
            if states is None or not states[r][0].any():
                f, m = fe, _solver(fe)
            else:
                if key not in done:
                    done.clear()
                    done[key] = _stiff(fe, *states[r])
                f, m = done[key]
        except K.FemError as e:
            bad.append(str(e))
            continue
        B = Bars(f)
        press = P[:, r] > 1e-6 * max(P[:, r].max(initial=0.0), 1e-9)
        ns, sw, last = np.full(len(parts), np.inf), np.full(len(parts), np.inf), 0.0         # α of the first mode without sway, with it
        way = np.inf                                     # α of the first mode with sway of any part
        most = max(int(ROOM / (128.0 * max(m.n, 1))), 4)
        for n in STEPS:
            n = min(n, most)
            with K._rust():
                got = m.buckling(K._b(-N[r]), K._b(np.zeros((len(fe.shells), 3))), K._b(np.zeros((len(fe.tets), 10, 6))) if len(fe.tets) else b"", n, False)
            ns[:], sw[:], way = np.inf, np.inf, np.inf
            for mu, phi in got:
                al = 1.0 / mu
                last = al
                if al > FAR:
                    break
                U = K._a(phi, len(fe.X), 6)
                Ue, W, own = B.work(U)
                total = Ue.sum()
                every = np.maximum(N[r][:, None] * W, 0.0).sum()
                for i in np.nonzero(press & (np.isinf(sw) | np.isinf(way)))[0]:
                    k, a = idx[i], ax[i]
                    p, wi = parts[i], W[k, a].sum()
                    move = [U[n_][:3] + np.cross(U[n_][3:], e) for n_, e in (p["a"], p["b"])]
                    turn = ((move[1] - move[0]) @ p["d"]) ** 2 / L0[i]
                    if np.isinf(way) and turn > 0.5 * wi and (N[r, k] * W[k, a]).sum() > SWAY * every:
                        way = al
                    if np.isfinite(sw[i]):
                        continue
                    ue, w = Ue[k, a].sum(), al * (N[r, k] * W[k, a]).sum()
                    if ue <= LEAST * total or w < SHARE * ue or ue < SHARE * w:
                        continue
                    if turn > SWAY * wi:
                        sw[i] = al
                    elif np.isinf(ns[i]):
                        ns[i] = al
            more = N[r].max() / np.maximum(N[same].max(axis=1), 1e-9)
            if len(got):
                first[same] = 1 / got[0][0] * more
            move_[same] = way * more
            if len(got) < n or last > FAR or n == most or not (press & np.isinf(sw)).any():
                last = FAR if len(got) < n else min(last, FAR)
                break
        with np.errstate(divide="ignore", invalid="ignore"):
            length = lambda al: math.pi * np.sqrt(EI / (al * np.maximum(P[:, r], 1e-12)))
            a = np.where(one, L0, np.minimum(L0, length(np.where(np.isinf(ns), last, ns))))  # (one finite element – too stiff between its ends)
            b = length(np.where(np.isinf(sw), last, sw))
        # a mode with sway not found up to the last one: no longer than of this one; over FAR – of no importance
        x = np.where(np.isinf(sw), a if last >= FAR else np.maximum(a, b), np.maximum(a, b))
        out[:, same] = np.where(press, x, L0)[:, None]
    out[:, N.max(axis=1) <= 1e-6] = L0[:, None]
    return out, first, move_, bad
