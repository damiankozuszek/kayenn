"""KAYENN – the design of thin-walled cold-formed bars by PN-EN 1993-1-3:2008 (EN 1993-1-3:2006 + AC): channels, angles and Z sections with and
without lips. The effective section – local buckling of the walls (5.5.2, PN-EN 1993-1-5) and the distortion of flanges with lips (5.5.3.2); the
resistance of the section (6.1), the local forces on the web (6.1.7.2, 6.1.11), stability (6.2), the stiffness for the deflection (7.1). Used by
kayenn_steel. No Qt. Units: m, kN, kPa."""
import math

import numpy as np

import kayenn_fem as K
import kayenn_mats as mats

SHAPES = {"CZ": "C", "CP": "C", "LZ": "L", "ZZ": "Z", "ZP": "Z"}
NU = 0.3
S3 = math.sqrt(3)
T_RANGE = (0.45e-3, 15e-3)                               # 3.2.4(1)


# ------------------------------------------------------------------------------------------------ the section
def section(sec):
    """The numbers of a cold-formed section [m] in the principal axes: N – the nodes of the middle line, W – the walls [(what, node, node)] with what:
    "web", "flange" (with a lip at the second node), "tip" (free at the second node), "lip" (free at the second node), g – 5.1(3), and those of
    kayenn_steel.section."""
    g = lambda k: float(sec.get(k) or 0.0) / 1000
    s, t, ri = sec["ksztalt"], g("t"), g("ri")
    pr = K.section_props(sec)
    mid = mats.cold_middle(sec) / 1000
    al = pr.get("alpha", 0.0)
    T = np.array([[math.cos(al), -math.sin(al)], [math.sin(al), math.cos(al)]])
    c0 = np.array([pr["yc"], pr["zc"]])
    P = (np.asarray(K.section_loops(sec)[0]) - c0) @ T
    n = len(mid)
    limits(s, sec, t, ri)
    lips = n == 6
    if lips and min(g("c") / x for x in (g("b"), g("b2") or g("b"))) < 0.2:   # 5.2(5): such a lip does not stiffen
        lips = False
    if n == 6:
        walls = [("lip" if lips else "none", 1, 0), ("flange" if lips else "tip", 2, 1), ("web", 2, 3), ("flange" if lips else "tip", 3, 4), ("lip" if lips else "none", 4, 5)]
    elif n == 4:
        walls = [("tip", 1, 0), ("web", 1, 2), ("tip", 2, 3)]
    else:
        walls = [("tip", 1, 0), ("tip", 1, 2)]
    N = (mid - c0) @ T
    y0, z0, Iw = shear_centre(N, t)
    A, Iy, Iz = pr["A"], pr["Iy"], pr["Iz"]
    h = g("h")
    q = dict(kind=SHAPES[s], cold=True, lips=lips, rolled=False, h=h, b=max(g("b"), g("b2")), tw=t, tf=t, t=t, r=ri, A=A, Iy=Iy, Iz=Iz, J=pr["J"], Asz=pr["Asz"], alpha=al, P=P,
             zt=P[:, 1].max(), zb=-P[:, 1].min(), Wely=Iy / np.abs(P[:, 1]).max(), Welz=Iz / np.abs(P[:, 0]).max(), elastic=True, Iw=Iw, y0=y0, z0=z0, N=N, W=walls,
             g=(ri + t / 2) * (math.tan(math.pi / 4) - math.sin(math.pi / 4)), tmax=t, tmin=t, parts=[], tau=t / pr["J"], hw=h - t, zj=0.0)
    q["Aw"] = q["hw"] * t
    q["Wply"], q["Wplz"] = q["Wely"], q["Welz"]          # (the elastic resistance only – 6.1.4 on the safe side)
    if q["kind"] == "L":
        F = K.section_fibres(sec)[:, :3]
        q["zj"] = float(z0 - 0.5 / Iy * (F[:, 2] * F[:, 1] * (F[:, 0] ** 2 + F[:, 1] ** 2)).sum()) if abs(h - q["b"]) > 1e-9 else 0.0
    return q


def limits(s, sec, t, ri):
    """The range of the code: 3.2.4, 5.1(6), Table 5.1, (5.2a); FemError outside of it."""
    g = lambda k: float(sec.get(k) or 0.0) / 1000
    out = lambda x: K.FemError(f"przekrój cienkościenny poza zakresem PN-EN 1993-1-3: {x} – nośność tylko z badań")
    if not T_RANGE[0] - 1e-9 <= t <= T_RANGE[1] + 1e-9:
        raise out(f"grubość {t * 1000:g} mm, dopuszczalna od 0,45 do 15 mm (3.2.4)")
    B = [g("b"), g("b2") or g("b")] if s != "LZ" else [g("b"), g("h")]
    lip = s in ("CP", "ZP")
    if max(B) / t > (60 if lip else 50):
        raise out(f"b/t = {max(B) / t:.0f} > {60 if lip else 50} (Tablica 5.1)")
    if s != "LZ" and g("h") / t > 500:
        raise out(f"h/t = {g('h') / t:.0f} > 500 (Tablica 5.1)")
    if lip:
        if g("c") / t > 50:
            raise out(f"c/t = {g('c') / t:.0f} > 50 (Tablica 5.1)")
        if g("c") / min(B) > 0.6 + 1e-9:
            raise out(f"c/b = {g('c') / min(B):.2f} > 0,6 (5.2a)".replace(".", ",", 1))


def shear_centre(N, t):
    """(y0, z0 of the shear centre, the warping constant) of an open middle line N [centred, principal axes] of an even thickness – the sectorial
    coordinates (Annex C)."""
    a, b = N[:-1], N[1:]
    L = np.linalg.norm(b - a, axis=1)
    w = np.concatenate([[0.0], np.cumsum(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])])       # ω about the centroid at the nodes
    dA = L * t
    both = lambda u, v: float((dA * (2 * u[:-1] * v[:-1] + 2 * u[1:] * v[1:] + u[:-1] * v[1:] + u[1:] * v[:-1]) / 6).sum())
    one = np.ones(len(N))
    A = both(one, one)
    y, z = N[:, 0] - both(N[:, 0], one) / A, N[:, 1] - both(N[:, 1], one) / A
    w = w - both(w, one) / A
    D = np.array([[both(z, z), -both(y, z)], [both(y, z), -both(y, y)]])                # (the axes of the middle line – nearly principal)
    y0, z0 = np.linalg.solve(D, [both(w, z), both(w, y)])
    v = w - y0 * z + z0 * y
    return float(y0), float(z0), max(both(v, v), 0.0)


def rho_int(lp, psi):
    return 1.0 if lp <= 0.673 or 3 + psi < 0 else min(1.0, (lp - 0.055 * (3 + psi)) / lp ** 2)


def rho_out(lp):
    return 1.0 if lp <= 0.748 else min(1.0, (lp - 0.188) / lp ** 2)


def internal(b, t, eps, s0, s1, chi=1.0):
    """The effective widths of a wall held at both edges with the stresses s0, s1 there: (from the edge 0, from the edge 1), the tension zone included."""
    if s1 > s0:
        u, v = internal(b, t, eps, s1, s0, chi)
        return v, u
    if s0 <= 1e-9:
        return b, 0.0
    psi = max(s1 / s0, -3.0)
    ks = 8.2 / (1.05 + psi) if psi >= 0 else 7.81 - 6.29 * psi + 9.78 * psi ** 2 if psi > -1 else 5.98 * (1 - psi) ** 2
    rho = rho_int(b / t / (28.4 * eps * math.sqrt(ks)) * math.sqrt(chi), psi)
    bc = b if psi >= 0 else b / (1 - psi)
    be = rho * bc
    e1 = 2 * be / (5 - psi) if psi >= 0 else 0.4 * be
    return e1, be - e1 + (b - bc)


def outstand(b, t, eps, s0, s1):
    """The effective zones of a wall held at the edge 0, free at the edge 1: [(from, to)] of what is left out (0–b)."""
    if max(s0, s1) <= 1e-9:
        return []
    if s1 >= s0:                                         # the largest compression at the free edge
        psi = max(s0 / s1, -3.0)
        ks = 0.43 if psi > 0.999 else 0.57 - 0.21 * psi + 0.07 * psi * psi
        bc = 1.0 if psi >= 0 else 1 / (1 - psi)
        rho = rho_out(b / t / (28.4 * eps * math.sqrt(ks)))
        return [((1 - bc * (1 - rho)) * b, b)] if rho < 1 else []
    psi = max(s1 / s0, -1.0)
    ks = 0.578 / (psi + 0.34) if psi >= 0 else 1.7 - 5 * psi + 17.1 * psi * psi
    bc = 1.0 if psi >= 0 else 1 / (1 - psi)
    rho = rho_out(b / t / (28.4 * eps * math.sqrt(ks)))
    return [(rho * bc * b, bc * b)] if rho < 1 else []


def lip(bp, c, B, t, g, eps, sw, sl, fy, E, hw, other):
    """A flange with a lip in compression at the lip (5.5.3.2): bp – its width, c – of the lip, B – between the middle lines; sw, sl – the stresses at the web
    and at the lip; other – (b2, As2) of the second flange, None – in tension. dict(e1, e2 – the effective widths at the web, at the lip, c – of the lip, chi, As, b1)."""
    r = c / bp
    ks = 0.5 if r <= 0.35 else 0.5 + 0.83 * (min(r, 0.6) - 0.35) ** (2 / 3)
    chi = 1.0
    for _ in range(30):
        e1, e2 = internal(bp, t, eps, sw, sl, chi)
        ce = c * rho_out(c / t / (28.4 * eps * math.sqrt(ks)) * math.sqrt(chi))
        As = t * (e2 + ce)
        zc = ce * (g + ce / 2) / (e2 + ce)
        Is = t * (e2 * t * t / 12 + e2 * zc ** 2 + ce ** 3 / 12 + ce * (g + ce / 2 - zc) ** 2)
        b1 = B - e2 * (g + e2 / 2) / (e2 + ce)
        b2, As2 = other if other else (0.0, 0.0)
        k = E * t ** 3 / (4 * (1 - NU ** 2)) / (b1 ** 2 * hw + b1 ** 3 + 0.5 * b1 * b2 * hw * (As2 / As))
        cr = 2 * math.sqrt(k * E * Is) / As
        ld = math.sqrt(fy / cr)
        new = 1.0 if ld <= 0.65 else 1.47 - 0.723 * ld if ld < 1.38 else 0.66 / ld
        if abs(new - chi) < 1e-5:
            break
        chi = new
    return dict(e1=e1, e2=e2, c=ce, chi=new, As=As, b1=b1, ld=ld, cr=cr)


def effective(q, fy, E, state=None):
    """The effective section at the largest stress fy: state – the direction (y, z) of the compressed side, None – even compression. dict(A, c – the
    centroid, I, W – about the axis across the direction, flanges – [lip()])."""
    eps, t, g = math.sqrt(235e3 / fy), q["t"], q["g"]
    a = None if state is None else np.array(state, float)
    N, c = q["N"], np.zeros(2)
    I0 = None if a is None else (q["Iy"] if state[1] else q["Iz"])
    long = {i: np.linalg.norm(N[v] - N[u]) for i, (_, u, v) in enumerate(q["W"])}
    fl = {}
    for it in range(60):
        gone, got = [], {}                               # what is left out: (p0, p1, the thickness)
        st = lambda p: 1.0 if a is None else float((p - c) @ a)
        for i, (what, u, v) in enumerate(q["W"]):
            p, d, L = N[u], (N[v] - N[u]) / long[i], long[i]
            if what == "none":                           # (a lip too short to count – it carries nothing in compression)
                if st(N[u]) > 0 or st(N[v]) > 0:
                    gone.append((p, N[v], t))
                continue
            if what == "lip":
                continue                                 # (with its flange)
            free = what == "tip"
            b = L - g * (1 if free else 2)
            s0, s1 = st(p + d * g), st(N[v] if free else N[v] - d * g)
            if free:
                gone += [(p + d * (g + x), p + d * (g + y), t) for x, y in outstand(b, t, eps, s0, s1)]
                continue
            if what == "web" or s1 <= 1e-9:
                e0, e1 = internal(b, t, eps, s0, s1)
                if e0 + e1 < b - 1e-9:
                    gone.append((p + d * (g + e0), p + d * (g + b - e1), t))
                continue
            j = i - 1 if i == 1 else i + 1               # the lip
            k = 3 if i == 1 else 1                       # the other flange
            lc, le = N[v], N[q["W"][j][2]]
            dl, C = (le - lc) / long[j], long[j] - g
            x = fl.get(k)
            f = lip(b, C, L, t, g, eps, s0, s1, fy, E, q["hw"], (x["b1"], x["As"]) if x else None)
            got[i] = f
            if f["e1"] + f["e2"] < b - 1e-9:
                gone.append((p + d * (g + f["e1"]), p + d * (g + b - f["e2"]), t))
            if f["c"] < C - 1e-9:
                gone.append((lc + dl * (g + f["c"]), le, t))
            if f["chi"] < 1:
                w = (1 - f["chi"]) * t
                gone += [(lc - d * (g + f["e2"]), lc, w), (lc, lc + dl * (g + f["c"]), w)]
        A, S = q["A"], np.zeros(2)
        for u, v, w in gone:
            dA = np.linalg.norm(v - u) * w
            A, S = A - dA, S - dA * (u + v) / 2
        new = S / A
        far = 0.0 if a is None else np.abs(new - c).max()
        same = {k: round(f["chi"], 5) for k, f in got.items()} == {k: round(f["chi"], 5) for k, f in fl.items()}
        fl, c = got, new
        if far < 1e-7 and same:
            break
    out = dict(A=A, c=c, I=None, W=None, flanges=list(fl.values()))
    if a is None:
        return out
    I = I0 - A * (c @ a) ** 2
    for u, v, w in gone:
        L, n = np.linalg.norm(v - u), (v - u) @ a
        m = (u + v) / 2 @ a
        I -= L * w * (m * m + n * n / 12)
    d = (q["P"] - c) @ a
    return {**out, "I": I, "W": I / np.abs(d).max()}


def element(q, d):
    """What the design needs in addition (d – the numbers of an element of kayenn_steel): the effective sections, the curves, the stiffness of the deflection."""
    f, E = d["fy"], d["E"]
    e = effective(q, f, E)
    d["Aeff"], d["eN"] = e["A"], np.abs(e["c"])
    if q["kind"] == "C":
        d["eN"][1] = 0.0
    d["press"] = e
    sides = {s: effective(q, f, E, s) for s in ((0, 1), (0, -1), (1, 0), (-1, 0))}
    d["Weffy"], d["Weffz"] = min(sides[0, 1]["W"], sides[0, -1]["W"]), min(sides[1, 0]["W"], sides[-1, 0]["W"])
    d["bend"] = sides
    k = "b" if q["lips"] else "c"                        # Table 6.3
    d["curves"], d["al"], d["clt"] = (k, k), (0.34, 0.34) if k == "b" else (0.49, 0.49), "b"
    d["full"] = e["A"] > 0.9999 * q["A"], d["Weffy"] > 0.9999 * q["Wely"], d["Weffz"] > 0.9999 * q["Welz"]
    # (6.27): the part of the plastic moment of the effective flanges alone
    d["mf"] = 0.0
    if q["kind"] == "C":
        fl = q["b"] * d["t"] if not sides[0, 1]["flanges"] else sides[0, 1]["flanges"][0]["As"] * sides[0, 1]["flanges"][0]["chi"] + sides[0, 1]["flanges"][0]["e1"] * d["t"]
        whole = (q["A"] - q["Aw"]) / 2 * q["hw"] + q["Aw"] * q["hw"] / 4
        d["mf"] = min(fl * q["hw"] / whole, 1.0) if sides[0, 1]["flanges"] else 0.0
    # 7.1(3): the fictitious moment of inertia against the largest moment
    M, I = [0.0], [q["Iy"]]
    for x in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        w = min((effective(q, x * f, E, s) for s in ((0, 1), (0, -1))), key=lambda y: y["I"])
        M.append(x * f * w["W"])
        I.append(q["Iy"] - M[-1] / q["Wely"] / (x * f) * (q["Iy"] - w["I"]))
    d["fic"] = np.array(M), np.minimum.accumulate(I)
    return d


# ------------------------------------------------------------------------------------------------ the resistance of the section
def shear_strength(b, t, fy, E):
    """fbv of Table 6.1 (no stiffeners at the supports)."""
    lw = 0.346 * b / t * math.sqrt(fy / E)
    return lw, (0.58 if lw <= 0.83 else 0.48 / lw if lw < 1.4 else 0.67 / lw ** 2) * fy


def resist(d, F):
    """As kayenn_steel.Study.resist: 6.1.2–6.1.6, 6.1.8–6.1.10."""
    p, f = d["p"], d["fy"] / d["p"]["gm0"]
    N, Vy, Vz, T, My, Mz = (F[..., i] for i in range(6))
    if d["alpha"]:
        c, s = math.cos(d["alpha"]), math.sin(d["alpha"])
        Vy, Vz = c * Vy - s * Vz, s * Vy + c * Vz
    Vy, Vz = np.abs(Vy), np.abs(Vz)
    lw, fbv = shear_strength(d["hw"], d["t"], d["fy"], d["E"])
    bf = d["b"] - d["t"]
    fby = shear_strength(bf, d["t"], d["fy"], d["E"])[1]
    k = 1 / 1.5 if d["kind"] == "L" else 1.0             # (an angle: the parabola of the elastic stresses)
    Rz = np.full(N.shape, k * d["Aw"] * fbv / p["gm0"])
    Ry = np.full(N.shape, k * bf * d["t"] * (1 if d["kind"] == "L" else 2) * fby / p["gm0"])
    uz, uy = Vz / Rz, Vy / Ry
    press = N < 0
    ny = np.abs(N)
    NR = np.where(press, d["Aeff"], d["A"]) * f
    MyR, MzR = np.full(N.shape, d["Weffy"] * f), np.full(N.shape, d["Weffz"] * f)
    dN = np.where(press, ny, 0.0)
    n = ny / NR
    my, mz = (np.abs(My) + dN * d["eN"][1]) / MyR, (np.abs(Mz) + dN * d["eN"][0]) / MzR
    lin = n + my + mz                                    # (6.23), (6.25)
    more = np.where(uz > 0.5, (1 - d["mf"]) * (2 * np.minimum(uz, 1.0) - 1) ** 2, 0.0)       # (6.27)
    more = more + np.where(uy > 0.5, (2 * np.minimum(uy, 1.0) - 1) ** 2, 0.0)
    sec = lin + more
    ty = f / S3
    tt = np.abs(T) * d["tau"] / ty
    tau = tt + np.hypot(Vz / (k * d["Aw"]), Vy / (k * bf * d["t"] * (1 if d["kind"] == "L" else 2))) / ty
    shear = np.maximum(np.maximum(uz, uy), np.where(tt > 1e-6, np.maximum(tau, np.sqrt(lin ** 2 + tau ** 2) / 1.1), 0.0))     # (6.11b), (6.11c)
    cl = np.full(N.shape, 3)
    cl = np.where((n > 1e-6) & press & (not d["full"][0]) | (np.abs(My) > 1e-6) & (not d["full"][1]) | (np.abs(Mz) > 1e-6) & (not d["full"][2]), 4, cl)
    return dict(sec=sec, shear=shear, cl=cl, NR=NR, MyR=MyR, MzR=MzR, MNy=MyR, MNz=MzR, Ry=Ry, Rz=Rz, tau=tt, lw=lw, rho=more, n=n, my=my, mz=mz, uy=uy, uz=uz)


def web_force(d, ss, end):
    """Rw,Rd [kN] of the web under a local force on the length ss [m] (6.1.7.2, a cross-section with one web not held against turning); None – outside of the
    range of the formulas. end – at the end of the bar (c ≤ 1.5 hw)."""
    t, h, r = d["t"], d["hw"] / d["t"], d["r"] / d["t"]
    if h > 200 or r > 6:
        return None
    s = ss / t
    k = d["fy"] / 228e3
    k1, k2, k4, k5 = 1.33 - 0.33 * k, min(max(1.15 - 0.15 * r, 0.5), 1.0), 1.22 - 0.22 * k, min(1.06 - 0.06 * r, 1.0)
    if end:
        x = k1 * k2 * ((9.04 - h / 60) * (1 + 0.01 * s) if d["lips"] else (5.92 - h / 132) * (1 + 0.01 * s if s <= 60 else 0.71 + 0.015 * s))
    else:
        x = k4 * k5 * (14.7 - h / 49.5) * (1 + 0.007 * s if s <= 60 else 0.75 + 0.011 * s)
    return x * t * t * d["fy"] / d["p"]["gm1"]
