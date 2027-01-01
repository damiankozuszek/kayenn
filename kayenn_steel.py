"""KAYENN – the design of steel bars of a calculation by PN-EN 1993-1-1:2006 (EN 1993-1-1:2005 + AC) with the values of the national annex: the
classes of the sections (Table 5.2; class 4 – the effective sections of PN-EN 1993-1-5), the resistance (6.2), flexural, torsional and lateral-
torsional buckling (6.3.1–6.3.3, Annex B), the deflection, the lightest section of a series that is enough. Thin-walled cold-formed sections –
kayenn_cold (PN-EN 1993-1-3). No Qt.

The model keeps spec["steel"] = dict(els={bar element: parameters}). Units: m, kN, kPa."""
import math
import re

import numpy as np

import kayenn_cold as cold
import kayenn_fem as K
import kayenn_mats as mats
from kayenn_bars import NX, Data, Study as Bars, shape

ALPHA = dict(a0=0.13, a=0.21, b=0.34, c=0.49, d=0.76)    # Table 6.1
THICK = {235: 215, 275: 255, 355: 335, 420: 390, 460: 430}     # Table 3.1: fy of t ≤ 40 mm → 40 < t ≤ 80 mm
DEFAULTS = dict(gm0=1.0, gm1=1.0, tube=None, tors=True, ss=None)
LIMITS = dict(gm0=(1.0, 1.5, "współczynnik γM0 – od 1,0 do 1,5"), gm1=(1.0, 1.5, "współczynnik γM1 – od 1,0 do 1,5"),
              ss=(5, 1000, "długość docisku – od 5 do 1000 mm"))
CHOICES = dict(tube=(None, "hot", "cold"))
S3 = math.sqrt(3)
SHAPES = ("I", "IS", "C", "CS", "T", "L", "Z", "RP", "RO", "PO")


def grade(e):
    """fy [MPa] of a steel element; None – not a structural steel."""
    if e.get("rodzina") not in (None, "Stal") or str(e.get("mat", "")).startswith("B"):
        return None
    par = e.get("mat_par") or {}
    fy = par.get("fy") if par.get("nazwa") == e.get("mat") else None
    if fy is None:
        fam, m = K.library().find(e.get("mat", ""))
        fy = m.get("fy") if m is not None and fam == "Stal" else None
    return float(fy) if fy else None


def fits(e):
    """Can this element be designed: a bar of structural steel."""
    s = e.get("sec") or {}
    return (e.get("role") == "pręty" and grade(e) is not None and s.get("typ", "prostokąt") != "własny")


DATA = Data("steel", DEFAULTS, LIMITS, CHOICES, fits)
data, bars, params, check_param, clean = DATA.data, DATA.bars, DATA.params, DATA.check_param, DATA.clean


# ------------------------------------------------------------------------------------------------ the section
def _cut(P, a, c):
    """The part of the polygon P with a·p ≥ c."""
    d, out = P @ a - c, []
    for i in range(len(P)):
        j = (i + 1) % len(P)
        if d[i] >= 0:
            out.append(P[i])
        if (d[i] >= 0) != (d[j] >= 0):
            out.append(P[i] + (P[j] - P[i]) * d[i] / (d[i] - d[j]))
    return np.array(out) if len(out) > 2 else np.zeros((3, 2))


def _plastic(loops, a):
    """The plastic modulus of outlines [centred at the centroid] for bending with the lever along a."""
    def part(c):
        A = S = 0.0
        for i, q in enumerate(loops):
            v = mats.poly_props(_cut(q, a, c))
            sg = np.sign(mats.poly_props(q)[0]) * (1 if i == 0 else -1)
            A, S = A + sg * v[0], S + sg * (v[2] * a[0] + v[1] * a[1])
        return A, S
    x = np.concatenate([q @ a for q in loops])
    lo, hi = x.min(), x.max()
    tot = part(lo - 1)[0]
    for _ in range(60):
        c = (lo + hi) / 2
        lo, hi = (c, hi) if part(c)[0] > tot / 2 else (lo, c)
    A, S = part(c)
    return abs(2 * (S - c * A) + c * tot)                # (the static moments about the plastic axis; the centroid at 0)


def section(sec):
    """The numbers of a section [m]: kind (I, C, T, L, Z, RP, RO, PO, R), rolled, the properties, parts – the plates [(c, t, what, p0, p1)]:
    what "web" (held at both edges), "wall" (a horizontal one of a tube), "tip" (free at p1); in the principal axes."""
    typ = sec.get("typ", "prostokąt")
    pr = dict(K.section_props(sec))
    loops = K.section_loops(sec)
    if loops is None:
        raise K.FemError("przekrój „własny” nie ma kształtu – wybierz profil albo przekrój z wymiarami")
    g = lambda k: float(sec.get(k) or 0.0)
    if typ == "profil stalowy":
        s = sec["ksztalt"]
        if s in cold.SHAPES:
            return cold.section(sec)
        kind, rolled = {"IS": "I", "CS": "C"}.get(s, s), True
        h, b, tw, tf, t, r = (g(k) / 1000 for k in ("h", "b", "tw", "tf", "t", "r"))
        if kind in ("RO", "PO"):
            h = b = g("d") / 1000
        c0 = np.array([pr["yc"], pr["zc"]])
    else:
        kind, rolled = {"prostokąt": "R", "koło": "PO", "rura": "RO", "dwuteownik": "I", "rura prostokątna": "RP"}[typ], False
        h, b, tw, tf, t, r = pr["h"], pr["b"], sec.get("tw", 0.0071), sec.get("tf", 0.0107), sec.get("t", 0.01 if kind == "RO" else 0.008), 0.0
        c0 = np.zeros(2)
    al = pr.get("alpha", 0.0)
    T = np.array([[math.cos(al), -math.sin(al)], [math.sin(al), math.cos(al)]])
    loops = [(np.asarray(q) - c0) @ T for q in loops]
    P = np.vstack(loops)
    to = lambda y, z: (np.array([y, z]) - c0) @ T
    A, Iy, Iz = pr["A"], pr["Iy"], pr["Iz"]
    q = dict(kind=kind, cold=False, rolled=rolled, h=h, b=b, tw=tw, tf=tf, t=t, r=r, A=A, Iy=Iy, Iz=Iz, J=pr["J"], Asz=pr["Asz"], alpha=al, P=P, zt=P[:, 1].max(), zb=-P[:, 1].min(),
             Wely=Iy / np.abs(P[:, 1]).max(), Welz=Iz / np.abs(P[:, 0]).max(), elastic=kind in "TLZ", Iw=0.0, y0=0.0, z0=0.0)
    q["Wply"], q["Wplz"] = _plastic(loops, np.array([0.0, 1.0])), _plastic(loops, np.array([1.0, 0.0]))
    if kind in ("RO", "PO"):                             # (the outline is a polygon)
        d0 = h - 2 * t if kind == "RO" else 0.0
        q["Wply"] = q["Wplz"] = (h ** 3 - d0 ** 3) / 6
        q["Wely"] = q["Welz"] = Iy / (h / 2)
    hw = h - 2 * tf
    q["hw"], q["Aw"] = hw, hw * tw
    parts, q["tmax"], q["tmin"] = [], max(tw, tf), min(tw, tf)
    if kind == "I":
        q["Iw"] = Iz * (h - tf) ** 2 / 4
        c, z = hw - 2 * r, (h - tf) / 2
        parts = [(c, tw, "web", to(0, c / 2), to(0, -c / 2))]
        parts += [((b - tw) / 2 - r, tf, "tip", to(s * (tw / 2 + r), u * z), to(s * b / 2, u * z)) for s in (1, -1) for u in (1, -1)]
        q["Avz"] = max(A - 2 * b * tf + (tw + 2 * r) * tf, q["Aw"]) if rolled else q["Aw"]
        q["Avy"] = A - q["Aw"]
    elif kind == "C":
        b1, h1 = b - tw / 2, h - tf
        u = (np.arange(200) + 0.5) / 200 * b1            # along the flange from the middle of the web; its thickness – a sloped inner face
        tu = tf + (g("s") / 100 if sec.get("ksztalt") == "CS" else 0.0) * (b1 / 2 - u)
        du = b1 / 200
        e = h1 ** 2 / 2 * (tu * u).sum() * du / (h1 ** 3 * tw / 12 + h1 ** 2 / 2 * tu.sum() * du)
        q["Iw"] = h1 ** 2 / 2 * (tu * (u - e) ** 2).sum() * du + tw * e ** 2 * h1 ** 3 / 12
        q["y0"], q["z0"] = to(tw / 2 - e, 0.0)
        c = hw - 2 * r
        parts = [(c, tw, "web", to(tw / 2, c / 2), to(tw / 2, -c / 2))]
        parts += [(b - tw - r, tf, "tip", to(tw + r, u * h1 / 2), to(b, u * h1 / 2)) for u in (1, -1)]
        q["Avz"], q["Avy"] = A - 2 * b * tf + (tw + r) * tf, 2 * b * tf
    elif kind == "Z":
        b1, h1 = b - tw / 2, h - tf
        q["Iw"] = b1 ** 3 * h1 ** 2 * tf / 12 * (b1 * tf + 2 * h1 * tw) / (2 * b1 * tf + h1 * tw)
        c = hw - 2 * r
        parts = [(c, tw, "web", to(0, c / 2), to(0, -c / 2))]
        parts += [(b - tw - r, tf, "tip", to(u * (tw / 2 + r), -u * h1 / 2), to(u * (b - tw / 2), -u * h1 / 2)) for u in (1, -1)]
        q["Avz"], q["Avy"] = A - 2 * b * tf + (tw + r) * tf, 2 * b * tf
    elif kind == "T":                                    # (the flange at the bottom of the outline)
        q["y0"], q["z0"] = to(0.0, t / 2)
        parts = [(h - t - r, t, "tip", to(0, t + r), to(0, h))]
        parts += [((b - t) / 2 - r, t, "tip", to(s * (t / 2 + r), t / 2), to(s * b / 2, t / 2)) for s in (1, -1)]
        q["Avz"], q["Avy"] = 0.9 * (A - b * t), b * t
        q["tmax"] = q["tmin"] = t
    elif kind == "L":
        q["y0"], q["z0"] = to(t / 2, t / 2)
        parts = [(h, t, "tip", to(t / 2, 0), to(t / 2, h)), (b, t, "tip", to(0, t / 2), to(b, t / 2))]
        q["Avz"], q["Avy"] = 2 / 3 * h * t, 2 / 3 * b * t      # (elastic: the largest stress 1.5 V / (h t))
        q["tmax"] = q["tmin"] = t
    elif kind == "RP":
        c, u = h - 3 * t, b - 3 * t
        parts = [(c, t, "web", to(s * (b - t) / 2, c / 2), to(s * (b - t) / 2, -c / 2)) for s in (1, -1)]
        parts += [(u, t, "wall", to(-u / 2, s * (h - t) / 2), to(u / 2, s * (h - t) / 2)) for s in (1, -1)]
        q["Avz"], q["Avy"] = A * h / (b + h), A * b / (b + h)
        q["tmax"] = q["tmin"] = q["tw"] = q["tf"] = t
        q["hw"] = h - 2 * t
    elif kind == "RO":
        q["Avz"] = q["Avy"] = 2 * A / math.pi
        q["tmax"] = q["tmin"] = t
    else:                                                # solid sections: the elastic shear stress
        k = 2 / 3 if kind == "R" else 3 / 4
        q["Avz"] = q["Avy"] = k * A
        q["tmax"] = q["tmin"] = min(b, h)
    q["parts"] = parts
    # torsion: the largest shear stress of T = 1
    if kind == "RP":
        q["tau"] = 1 / (2 * (b - t) * (h - t) * t)
    elif kind in ("RO", "PO"):
        q["tau"] = h / 2 / pr["J"]
    elif kind == "R":
        q["tau"] = (3 + 1.8 * min(b, h) / max(b, h)) / (max(b, h) * min(b, h) ** 2)
    else:
        q["tau"] = q["tmax"] / pr["J"]
    # the unevenness of the section (monosymmetric ones): zj = z0 − ∫ z (y² + z²) dA / (2 Iy), + for the larger flange above
    q["zj"] = 0.0
    if kind in "TL":
        F = K.section_fibres(sec)
        F = F[:, :3]
        q["zj"] = float(q["z0"] - 0.5 / Iy * (F[:, 2] * F[:, 1] * (F[:, 0] ** 2 + F[:, 1] ** 2)).sum())
        if kind == "L" and abs(h - b) < 1e-9:
            q["zj"] = 0.0
    return q


def _rho_int(lp, psi):
    """(4.2) of PN-EN 1993-1-5."""
    return 1.0 if lp <= 0.673 or 3 + psi < 0 else min(1.0, (lp - 0.055 * (3 + psi)) / lp ** 2)


def effective(q, fy, state):
    """The effective section of class 4 (PN-EN 1993-1-5, 4.4): state – (a direction of the lever (y, z) compressed) or None – even compression.
    (A, the shift of the centroid (y, z), the elastic modulus about the axis across the direction)."""
    eps = math.sqrt(235e3 / fy)
    G = np.array([q["A"], 0.0, 0.0])
    I0 = None if state is None else (q["Iy"] if state[1] else q["Iz"])
    a = None if state is None else np.array(state, float)
    c = np.zeros(2)
    for _ in range(30):
        gone = []                                        # the parts left out: (p0, p1, t)
        for w, t, what, p0, p1 in q["parts"]:
            p0, p1 = np.asarray(p0), np.asarray(p1)
            s0, s1 = (1.0, 1.0) if a is None else ((p0 - c) @ a, (p1 - c) @ a)
            if max(s0, s1) <= 1e-9 or w <= 0:
                continue
            at = lambda x: p0 + (p1 - p0) * x            # (0–1 along the part)
            if what == "tip":
                if s1 >= s0:                             # the largest compression at the free edge
                    psi = s0 / s1
                    ks = 0.43 if psi > 0.999 else 0.57 - 0.21 * max(psi, -3) + 0.07 * max(psi, -3) ** 2
                    bc = 1.0 if psi >= 0 else 1 / (1 - psi)
                else:
                    psi = s1 / s0
                    ks = 0.578 / (psi + 0.34) if psi >= 0 else 1.7 - 5 * max(psi, -1) + 17.1 * max(psi, -1) ** 2
                    bc = 1.0 if psi >= 0 else 1 / (1 - psi)
                lp = w / t / (28.4 * eps * math.sqrt(ks))
                rho = 1.0 if lp <= 0.748 else min(1.0, (lp - 0.188) / lp ** 2)
                if rho < 1:
                    x = (1 - bc * (1 - rho), 1.0) if s1 >= s0 else (rho * bc, bc)
                    gone.append((at(x[0]), at(x[1]), t))
                continue
            if s1 > s0:
                p0, p1, s0, s1 = p1, p0, s1, s0
            psi = s1 / s0
            ks = 8.2 / (1.05 + psi) if psi >= 0 else 7.81 - 6.29 * psi + 9.78 * psi ** 2 if psi > -1 else 5.98 * (1 - max(psi, -3)) ** 2
            rho = _rho_int(w / t / (28.4 * eps * math.sqrt(ks)), psi)
            if rho < 1:
                bc = 1.0 if psi >= 0 else 1 / (1 - psi)
                be = rho * bc
                e1 = 2 * be / (5 - psi) if psi >= 0 else 0.4 * be
                gone.append((at(e1), at(bc - (be - e1)), t))
        A, S = q["A"], np.zeros(2)
        for u, v, t in gone:
            dA = np.linalg.norm(v - u) * t
            A, S = A - dA, S - dA * (u + v) / 2
        new = S / A
        if np.abs(new - c).max() < 1e-7 or a is None:
            c = new
            break
        c = new
    if a is None:
        return A, c, None
    I = I0 - A * (c @ a) ** 2
    for u, v, t in gone:
        L, n = np.linalg.norm(v - u), (v - u) @ a
        m = (u + v) / 2 @ a
        I -= L * t * (m * m + n * n / 12 + t * t / 12 * (1 - (n / max(L, 1e-12)) ** 2))
    return A, c, I / np.abs((q["P"] - c) @ a).max()


def curves(q, fy, tube):
    """The buckling curves (y, z) of Table 6.2."""
    hi = fy >= 459e3
    k = q["kind"]
    if k == "I" and q["rolled"]:
        if q["h"] / q["b"] > 1.2:
            t = "a0 a0" if hi else "a b"
            if q["tf"] > 0.04:
                t = "a a" if hi else "b c"
        else:
            t = ("a a" if hi else "b c") if q["tf"] <= 0.1 else ("c c" if hi else "d d")
        return tuple(t.split())
    if k == "I":
        return ("b", "c") if q["tf"] <= 0.04 else ("c", "d")
    if k in ("RP", "RO"):
        return ("c", "c") if tube == "cold" else ("a0", "a0") if hi else ("a", "a")
    return ("b", "b") if k == "L" else ("c", "c")


def chi(lam, al):
    f = 0.5 * (1 + al * (lam - 0.2) + lam * lam)
    return np.where(lam <= 0.2, 1.0, np.minimum(1.0, 1 / (f + np.sqrt(np.maximum(f * f - lam * lam, 0.0)))))


def moment_factor(M):
    """Cm of Table B.3 (the larger one of the even and the point load) for the diagrams M (rows × places)."""
    mh, psi, ms, load = shape(M)
    a, b = np.abs(mh), np.abs(ms)
    lin = np.maximum(0.6 + 0.4 * psi, 0.4)
    al = np.divide(ms, mh, out=np.zeros(len(M)), where=a > 1e-9)             # αs – the ends larger
    s = np.where(al >= 0, 0.2 + 0.8 * al, np.where(psi >= 0, 0.1 - 0.8 * al, np.maximum(0.1 * (1 - psi) - 0.8 * al, -0.2 * psi - 0.8 * al)))
    ah = np.divide(mh, ms, out=np.zeros(len(M)), where=b > 1e-9)             # αh – the middle larger
    k = np.where((ah < 0) & (psi < 0), ah * (1 + 2 * psi), ah)
    h = np.maximum(0.95 + 0.05 * k, 0.90 + 0.10 * k)
    return np.where(load, np.where(a >= b, np.maximum(s, 0.4), h), lin)


def kc_factor(M):
    """kc of Table 6.6 (the even load – the larger values)."""
    mh, psi, ms, load = shape(M)
    a, b = np.abs(mh), np.abs(ms)
    ends = np.abs(M[:, [0, -1]]) > 0.05 * np.maximum(a, b)[:, None]
    other = (M[:, [0, -1]] * ms[:, None] < 0) & ends
    same = (M[:, [0, -1]] * ms[:, None] > 0) & ends
    t = np.where(other.all(axis=1), 0.90, np.where(other.any(axis=1), 0.91, 0.94))
    return np.where(load, np.where(same.any(axis=1), 1.0, t), 1 / (1.33 - 0.33 * psi))


def _growth(my, mz, a, b):
    """How many times too large the moments are: k with (my / k)^a + (mz / k)^b = 1 (k ≤ 1 – (6.41) satisfied)."""
    lo, hi = np.maximum(my, mz), my + mz                 # (a, b ≥ 1)
    for _ in range(24):
        k = np.maximum((lo + hi) / 2, 1e-12)
        out = (my / k) ** a + (mz / k) ** b > 1
        lo, hi = np.where(out, k, lo), np.where(out, hi, k)
    return hi


class Study(Bars):
    """use: sec – the resistance of the section to N, My, Mz with the shear (6.2.3–6.2.10), shear – shear and torsion (6.2.6, 6.2.7, PN-EN 1993-1-5
    chapter 5), stab – buckling and lateral-torsional buckling (6.3), web – the local forces on the web of a cold-formed section (PN-EN 1993-1-3, 6.1.7,
    6.1.11; only with the length of the bearing given)."""
    DATA = DATA
    CHECKS = ("sec", "shear", "stab", "web")

    def element(self, i, e, p):
        fy = grade(e)
        if fy is None:
            raise K.FemError(f"pręt {i}: materiał „{e.get('mat')}” nie jest stalą konstrukcyjną z granicą plastyczności – wybierz stal z bazy materiałów")
        try:
            q = section(e.get("sec") or {})
        except K.FemError as ex:
            raise K.FemError(f"pręt {i}: {ex}") from ex
        m = K.layer_material(e)
        if q["tmax"] > 0.04 + 1e-9:                      # Table 3.1
            lo = THICK.get(int(round(fy)))
            if lo is None or q["tmax"] > 0.08 + 1e-9:
                raise K.FemError(f"pręt {i}: ścianka {q['tmax'] * 1000:.0f} mm – PN-EN 1993-1-1 (Tablica 3.1) podaje granicę plastyczności do 80 mm")
            fy = float(lo)
        if q["cold"] and q["t"] < 0.003 and re.fullmatch(r"S\d{3}(N|NL|M|ML)?", str(e.get("mat")).replace(" ", "")):
            fy *= 0.9                                    # PN-EN 1993-1-3, Table 3.1a, note 1
        tube = p["tube"]
        if tube is None and q["kind"] in ("RP", "RO"):
            s = e.get("sec") or {}
            grp = s.get("grupa") or (K.library().profile(s["nazwa"])[0] if s.get("nazwa") else "") or ""
            tube = "hot" if s.get("typ") == "profil stalowy" and "na zimno" not in grp else "cold"
        d = dict(q, p=p, fy=fy * 1000, E=m["E"], G=m["G"], Ecr=m["E"], Gcr=m["G"], As=q["Asz"], tube=tube, work=e.get("praca", "pręt"), name=(e.get("sec") or {}).get("nazwa"))
        f = d["fy"]
        d["eps"] = math.sqrt(235e3 / f)
        if q["cold"]:
            return cold.element(q, d)
        d["Aeff"], shift, _ = effective(q, f, None)
        d["eN"] = np.abs(shift)
        d["Weffy"] = min(effective(q, f, (0, 1))[2], effective(q, f, (0, -1))[2])
        d["Weffz"] = min(effective(q, f, (1, 0))[2], effective(q, f, (-1, 0))[2])
        cy, cz = curves(q, f, tube)
        d["curves"], d["al"] = (cy, cz), (ALPHA[cy], ALPHA[cz])
        slim = q["h"] / q["b"] > 2 if q["b"] else False
        d["clt"] = ("c" if slim else "b") if q["kind"] == "I" and q["rolled"] else ("d" if slim else "c") if q["kind"] == "I" else "d"
        return d

    # --- the class of the section
    def classes(self, d, N, My, Mz):
        """The class (Table 5.2) under forces: N – compression +, [kN, kNm]. The stress of the webs – at the proportional growth of all the forces to the
        resistance."""
        k, f, e = d["kind"], d["fy"], d["eps"]
        if d["cold"]:
            return np.full(np.broadcast(N, My, Mz).shape, 3 if all(d["full"]) else 4)
        n, my, mz = N / (d["A"] * f), np.abs(My) / (d["Wply"] * f), np.abs(Mz) / (d["Wplz"] * f)
        tot = np.maximum(np.abs(n) + my + mz, 1e-12)
        comp = (n > 1e-6) | (my > 1e-6) | (mz > 1e-6)
        out = np.ones(np.broadcast(N, My, Mz).shape, int)
        lim3 = lambda r, a: np.where(r <= a[0], 1, np.where(r <= a[1], 2, np.where(r <= a[2], 3, 4)))
        if k in ("PO", "R"):
            return out
        if k == "RO":
            return np.where(comp, lim3(d["h"] / d["t"], (50 * e * e, 70 * e * e, 90 * e * e)), 1)
        if k == "L":                                     # (the whole angle – compression; bending – its legs)
            whole = d["h"] / d["t"] <= 15 * e and (d["h"] + d["b"]) / 2 / d["t"] <= 11.5 * e
            leg = max(d["h"], d["b"]) / d["t"] <= 14 * e
            return np.where(n > 0.01 * tot, 3 if whole else 4, np.where(comp, 3 if leg else 4, 3))
        for c, t, what, p0, p1 in d["parts"]:
            r = c / t
            if what == "tip":
                cl = np.where(comp, int(lim3(r, (9 * e, 10 * e, 14 * e))), 1)
            else:
                a, b = (my, mz) if what == "web" else (mz, my)
                other = b if k == "RP" else 0.0          # (the wall lies on the compressed side)
                share = d["A"] / (2 if k == "RP" else 1) / (c * t)
                al = np.clip(0.5 * (1 + (n + other) / tot * share), 0.0, 1.0)
                al = np.where(a < 1e-6 * tot, np.where(n + other > 1e-6 * tot, 1.0, 0.0), al)
                W = (d["Wely"], d["Welz"]) if what == "web" else (d["Welz"], d["Wely"])
                Wp = (d["Wply"], d["Wplz"]) if what == "web" else (d["Wplz"], d["Wply"])
                even = n + other * (Wp[1] / W[1])        # the stresses (of fy) of an elastic section
                bend = a * Wp[0] / W[0] * c / (d["h"] if what == "web" else d["b"])
                psi = np.divide(even - bend, even + bend, out=np.full(out.shape, 1.0), where=even + bend > 1e-9)
                l1 = np.where(al > 0.5, 396 * e / (13 * al - 1 + 1e-12), 36 * e / np.maximum(al, 1e-6))
                l2 = np.where(al > 0.5, 456 * e / (13 * al - 1 + 1e-12), 41.5 * e / np.maximum(al, 1e-6))
                l3 = np.where(psi > -1, 42 * e / (0.67 + 0.33 * np.maximum(psi, -1)), 62 * e * (1 - psi) * np.sqrt(np.maximum(-psi, 0)))
                cl = np.where(r <= l1, 1, np.where(r <= l2, 2, np.where(r <= l3, 3, 4)))
                cl = np.where(even + bend > 1e-9, cl, 1)
            out = np.maximum(out, cl)
        return np.maximum(out, 3) if d["elastic"] else out

    @staticmethod
    def _pick(d, cl):
        """(A, Wy, Wz) of the class."""
        if d["cold"]:
            return tuple(np.full(cl.shape, d[k]) for k in ("Aeff", "Weffy", "Weffz"))
        s = lambda a, b, c: np.where(cl <= 2, a, np.where(cl == 3, b, c))
        return np.where(cl == 4, d["Aeff"], d["A"]), s(d["Wply"], d["Wely"], d["Weffy"]), s(d["Wplz"], d["Welz"], d["Weffz"])

    # --- the resistance of the section
    def resist(self, d, F):
        """The use of the section under the forces F (…, 6): dict with sec, shear and what led to them."""
        if d["cold"]:
            return cold.resist(d, F)
        k, p, f = d["kind"], d["p"], d["fy"] / d["p"]["gm0"]
        N, Vy, Vz, T, My, Mz = (F[..., i] for i in range(6))
        if d["alpha"]:                                   # the shear along the walls of the section
            c, s = math.cos(d["alpha"]), math.sin(d["alpha"])
            Vy, Vz = c * Vy - s * Vz, s * Vy + c * Vz
        Vy, Vz = np.abs(Vy), np.abs(Vz)
        cl = self.classes(d, -N, My, Mz)
        A, Wy, Wz = self._pick(d, cl)
        ty = f / S3
        tau = np.abs(T) * d["tau"] / ty
        cut = np.sqrt(np.maximum(1 - tau / 1.25, 0.0)) if k in "ICTLZ" else np.maximum(1 - tau, 0.0)
        cut = np.maximum(cut, 1e-3)
        Rz, Ry = d["Avz"] * ty * cut, d["Avy"] * ty * cut
        uz, uy = Vz / Rz, Vy / Ry
        shear = np.maximum(np.maximum(uz, uy), tau)
        if k == "L":
            shear = np.maximum(shear, uz + uy)
        rz, ry = (np.where(u > 0.5, np.minimum((2 * u - 1) ** 2, 1.0), 0.0) for u in (uz, uy))
        # an unstiffened slender web (PN-EN 1993-1-5, 5.2–5.3, η = 1, stiffeners at the supports only, a flexible end post)
        lw = 0.0
        if k in ("I", "C", "RP", "Z") and d["hw"] / d["tw"] > 72 * d["eps"]:
            lw = d["hw"] / d["tw"] / (86.4 * d["eps"])
            Rb = min(1.0, 0.83 / lw) * d["hw"] * d["tw"] * (2 if k == "RP" else 1) * d["fy"] / S3 / p["gm1"] * cut
            ub = Vz / Rb
            shear = np.maximum(shear, ub)
            rz = np.where(ub > 0.5, np.maximum(rz, np.minimum((2 * ub - 1) ** 2, 1.0)), rz)
        # the web with the reduced yield strength
        ny = np.abs(N)
        NR = np.maximum(A - rz * d["Avz"] - ry * d["Avy"], 1e-3 * A) * f
        Mc = Wy * f
        if k in ("I", "RP"):
            n2 = 2 if k == "RP" else 1
            Aw = d["hw"] * d["tw"] * n2
            MyR = np.minimum(np.maximum(Wy - rz * Aw * Aw / (4 * d["tw"] * n2), 1e-3 * Wy) * f, Mc)
        else:
            MyR = np.maximum(1 - rz, 1e-3) * Mc
        MzR = np.maximum(1 - ry, 1e-3) * Wz * f
        if k in ("RO", "PO"):
            both = np.maximum(rz, ry)
            MyR = MzR = np.maximum(1 - both, 1e-3) * Mc
        n = ny / NR
        my, mz = np.abs(My) / MyR, np.abs(Mz) / MzR
        lin = n + my + mz                                # 6.2.1(7)
        MNy, MNz = MyR, MzR
        one = np.ones_like(n)
        rest = np.maximum(1 - n, 1e-6)
        if k == "I":
            a = min((d["A"] - 2 * d["b"] * d["tf"]) / d["A"], 0.5)
            free = (ny <= 0.25 * NR) & (ny <= 0.5 * d["Aw"] * f * (1 - rz))
            fy_ = np.where(free, 1.0, np.minimum(rest / (1 - 0.5 * a), 1.0))
            fz_ = np.where((n <= a) | (ny <= d["Aw"] * f * (1 - rz)), 1.0, np.maximum(1 - ((n - a) / (1 - a)) ** 2, 1e-6))
            pl = _growth(my / fy_, mz / fz_, 2.0, np.maximum(5 * n, 1.0))
        elif k == "RP":
            aw, af = min((d["A"] - 2 * d["b"] * d["t"]) / d["A"], 0.5), min((d["A"] - 2 * d["h"] * d["t"]) / d["A"], 0.5)
            fy_, fz_ = np.minimum(rest / (1 - 0.5 * aw), 1.0), np.minimum(rest / (1 - 0.5 * af), 1.0)
            x = np.minimum(np.divide(1.66, 1 - 1.13 * n * n, out=6 * one, where=1 - 1.13 * n * n > 0.2), 6.0)
            pl = _growth(my / fy_, mz / fz_, x, x)
        elif k == "RO":
            fy_ = fz_ = np.minimum(rest / 0.75, 1.0)
            pl = np.hypot(my / fy_, mz / fz_)
        elif k == "R":
            fy_ = fz_ = np.maximum(1 - n * n, 1e-6)
            pl = my / fy_ + mz / fz_
        else:
            fy_ = fz_ = one
            pl = lin
        plastic = cl <= 2
        MNy, MNz = np.where(plastic, MyR * fy_, MyR), np.where(plastic, MzR * fz_, MzR)
        el = lin
        if k in "TLZ":                                   # the stresses at the corners of the section
            P = d["P"][::max(len(d["P"]) // 24, 1)]
            P = np.vstack([P, d["P"][np.unique([d["P"][:, 0].argmin(), d["P"][:, 0].argmax(), d["P"][:, 1].argmin(), d["P"][:, 1].argmax()])]])
            so = lambda y, z: np.abs(N / d["A"] - My * z / d["Iy"] - Mz * y / d["Iz"])
            el = np.max([so(y, z) for y, z in P], axis=0) / f / np.maximum(1 - np.maximum(rz, ry), 1e-3)
        if d["eN"].max() > 1e-6:                         # (6.44): the shift of the centroid of the effective section
            c4 = np.maximum(-N, 0.0) * 1.0
            lin = lin + np.where(cl == 4, c4 * d["eN"][1] / MyR + c4 * d["eN"][0] / MzR, 0.0)
        sec = np.where(plastic, np.maximum(pl, n), np.where(cl == 3, el, lin))
        return dict(sec=sec, shear=shear, cl=cl, NR=NR, MyR=MyR, MzR=MzR, MNy=MNy, MNz=MNz, Ry=np.broadcast_to(Ry, n.shape), Rz=np.broadcast_to(Rz, n.shape), tau=tau, lw=lw, rho=rz,
                    n=n, my=my, mz=mz, uy=uy, uz=uz)

    # --- stability
    def euler(self, d, Ly, Lz, Lt):
        """The critical forces (y, z, the least one of torsional / torsional-flexural buckling – inf: a section that does not twist); Ly, Lz – numbers or arrays."""
        pi2 = math.pi ** 2 * d["E"]
        Ny, Nz = pi2 * d["Iy"] / Ly ** 2, pi2 * d["Iz"] / Lz ** 2
        if d["kind"] in ("RO", "RP", "PO", "R") or not d["p"]["tors"]:
            return Ny, Nz, math.inf
        y0, z0 = d["y0"], d["z0"]
        i2 = (d["Iy"] + d["Iz"]) / d["A"] + y0 * y0 + z0 * z0
        Nt = (d["G"] * d["J"] + pi2 * d["Iw"] / Lt ** 2) / i2
        s = math.sqrt(i2)
        M = np.array([[1, 0, z0 / s], [0, 1, -y0 / s], [z0 / s, -y0 / s, 1.0]])
        Ny, Nz = np.broadcast_arrays(np.asarray(Ny, float), np.asarray(Nz, float))
        # (bending that the twisting is not joined with – the shear centre on that axis – is flexural buckling with its own curve, 6.3.1.4)
        free = np.full(Ny.shape, math.inf)
        v = np.stack([Nz if abs(z0) > 1e-4 * s else free, Ny if abs(y0) > 1e-4 * s else free, np.full(Ny.shape, Nt)], axis=-1) ** -0.5       # det(D − N·M) = 0 → the least N
        return Ny, Nz, 1 / np.linalg.eigvalsh(v[..., None] * M * v[..., None, :])[..., -1]

    def buckle(self, d, q, tri, rows):
        """The stability of the part of a member between the places held: tri – (the numbers of the parts y, z, of the upper, of the lower side compressed)."""
        p, fy = d["p"], d["fy"] / d["p"]["gm1"]
        gy, gz, gs, gt = q["seg"]["y"][tri[0]], q["seg"]["z"][tri[1]], q["seg"]["s"][tri[2]], q["seg"]["t"][tri[3]]
        Ny_, My_, _, my_, _ = self.along(gy, rows)
        Nz_, Myz, Mz_, myz, mz_ = self.along(gz, rows)
        _, _, _, _, mzy = self.along(gy, rows)
        N = np.maximum(Ny_, Nz_)
        Mz = np.maximum(mz_, mzy)
        # lateral-torsional buckling
        closed = d["kind"] in ("RO", "PO") or d["kind"] == "RP" and abs(d["h"] - d["b"]) < 1e-6
        safe = not p["ltb"] or p["hold"] == "both" or closed
        zg = {"top": d["zt"], "mid": d["z0"], "bottom": -d["zb"]}[p["zg"]] - d["z0"]
        sides = [] if safe else [(gt, 1)] if p["hold"] == "top" else [(gs, 0), (gt, 1)] if q["plates"] else [(gs, 0)]
        nr = len(rows)
        Mcr = np.full(nr, np.inf)
        _, Mg, _, mlt, _ = self.along(gs, rows)
        M = np.maximum(np.maximum(my_, myz), mlt)
        cl = self.classes(d, N, M, Mz)
        A, Wy, Wz = self._pick(d, cl)
        lam, xlt, kc = np.zeros(nr), np.ones(nr), np.ones(nr)
        CmLT = moment_factor(Mg) if gs["full"] and not gs["cant"] else np.ones(nr)
        for g, low in sides:
            _, D, _, _, _ = self.along(g, rows)
            cr = self.moment_crit(d, g, D, low, zg)
            top = np.abs(np.minimum(D, 0.0) if low else D).max(axis=1)
            l = np.sqrt(np.divide(Wy * d["fy"], cr, out=np.zeros(nr), where=np.isfinite(cr) & (cr > 0)))
            if d["kind"] == "I":                         # 6.3.2.3 with λLT,0 = 0.4, β = 0.75
                al = ALPHA[d["clt"]]
                ph = 0.5 * (1 + al * (l - 0.4) + 0.75 * l * l)
                x = np.minimum(1 / (ph + np.sqrt(np.maximum(ph * ph - 0.75 * l * l, 1e-12))), np.minimum(1.0, 1 / np.maximum(l * l, 1e-9)))
                if g["full"] and not g["cant"] and not low:
                    c = kc_factor(D)
                    kf = np.minimum(1 - 0.5 * (1 - c) * (1 - 2 * (l - 0.8) ** 2), 1.0)
                    x = np.minimum(np.minimum(x / kf, 1.0), 1 / np.maximum(l * l, 1e-9))
                    kc = np.where(x < xlt, c, kc)
            else:                                        # 6.3.2.2
                x = chi(l, ALPHA[d["clt"]])
            x = np.where((l <= 0.4) | (top <= 0.16 * cr), 1.0, x)                # 6.3.2.2(4)
            new = x < xlt
            xlt, lam, Mcr = np.where(new, x, xlt), np.where(new | (lam == 0), l, lam), np.where(new | np.isinf(Mcr), cr, Mcr)
        # flexural buckling
        Lt = gt["L"] if p["hold"] != "both" else 1e-3
        (Ly, wy), (Lz, wz) = self.held(gy, rows), self.held(gz, rows)
        if p["hold"] == "both":
            Lz, wz = np.full(nr, 1e-3), np.zeros(nr, bool)
        Ey, Ez, Et = self.euler(d, Ly, Lz, max(Lt, 1e-3))
        NRk = A * fy
        ly, lz = np.sqrt(A * d["fy"] / Ey), np.sqrt(A * d["fy"] / Ez)
        lt = np.sqrt(A * d["fy"] / Et)
        xy, xz, xt = chi(ly, d["al"][0]), chi(lz, d["al"][1]), chi(lt, d["al"][1])
        small = N <= 0.04 * np.minimum(np.minimum(Ey, Ez), Et)              # 6.3.1.2(4)
        xy, xz, xt = (np.where(small, 1.0, x) for x in (xy, xz, xt))
        xz = np.minimum(xz, xt)
        ny, nz = N / (xy * NRk), N / (xz * NRk)
        MyR, MzR = Wy * fy, Wz * fy
        dMy, dMz = np.where(cl == 4, N * d["eN"][1], 0.0), np.where(cl == 4, N * d["eN"][0], 0.0)
        # Annex B
        Cy = np.where(wy, 0.9, moment_factor(My_) if gy["full"] else 1.0)    # (the ends move – Table B.3)
        Cz = np.where(wz, 0.9, moment_factor(Mz_) if gz["full"] else 1.0)
        pl = (cl <= 2) & (d["kind"] in ("I", "RP", "RO"))
        k3 = lambda C, l, n: np.minimum(C * (1 + 0.6 * l * n), C * (1 + 0.6 * n))
        k1 = lambda C, l, n: np.minimum(C * (1 + np.maximum(l - 0.2, 0) * n), C * (1 + 0.8 * n))
        kyy = np.where(pl, k1(Cy, ly, ny), k3(Cy, ly, ny))
        kzi = np.minimum(Cz * (1 + np.maximum(2 * lz - 0.6, 0) * nz), Cz * (1 + 1.4 * nz)) if d["kind"] == "I" else k1(Cz, lz, nz)
        kzz = np.where(pl, kzi, k3(Cz, lz, nz))
        kyz = np.where(pl, 0.6 * kzz, kzz)
        if safe:                                         # Table B.1 – no twisting
            kzy = np.where(pl, 0.6 * kyy, 0.8 * kyy)
        else:                                            # Table B.2
            c = np.maximum(CmLT - 0.25, 0.1)
            a = np.maximum(1 - 0.1 * lz / c * nz, 1 - 0.1 / c * nz)
            a = np.where(lz < 0.4, np.minimum(0.6 + lz, 1 - 0.1 * lz / c * nz), a)
            kzy = np.clip(np.where(pl, a, np.maximum(1 - 0.05 * lz / c * nz, 1 - 0.05 / c * nz)), 0.0, 1.0)
        m1, m2 = (M + dMy) / (xlt * MyR), (Mz + dMz) / MzR
        press = N > 1e-9
        u1 = np.where(press, ny + kyy * m1 + kyz * m2, 0.0)
        u2 = np.where(press, nz + kzy * m1 + kzz * m2, 0.0)
        ltb = M / (xlt * MyR)                            # (6.54)
        if not safe:                                     # (bending about both axes without compression – the same sum with k = 1 for My)
            ltb = np.where(press | (mz_ < 1e-9), ltb, ltb + np.where(pl, 0.6, 1.0) * Mz / MzR)
        if d["cold"]:                                    # PN-EN 1993-1-3, (6.36); the growth of the forces to the limit
            n, m = np.maximum(ny, nz), m1 + m2
            u1 = u2 = np.where(press, (n ** 0.8 + m ** 0.8) ** 1.25, 0.0)
            ltb = np.where(press, 0.0, m)
        use = np.maximum(np.maximum(u1, u2), np.maximum(np.maximum(ny, nz), 0.0 if safe else ltb))
        return dict(use=use, u1=u1, u2=u2, ltb=ltb, N=N, M=M, Mz=Mz, cl=cl, xy=xy, xz=xz, xt=xt, ly=ly, lz=lz, lt=lt, xlt=xlt, llt=lam, Mcr=Mcr, Ly=Ly, Lz=Lz, Lt=Lt, NRk=NRk, MyR=MyR,
                    MzR=MzR, kyy=kyy, kyz=kyz, kzy=kzy, kzz=kzz, Cy=Cy, Cz=Cz, CmLT=CmLT, Ncr=(Ey, Ez, Et), safe=safe, cant=gy["cant"] or gz["cant"], full=gy["full"] and gz["full"])

    def triples(self, q):
        """The different sets of parts of a member and the number of the set of every station."""
        return np.unique(np.column_stack([q["on"][k] for k in "yzst"]), axis=0, return_inverse=True)

    def evaluate(self, j, d, rows, stop=None):
        q = self.mem[j]
        n = q["at"].stop - q["at"].start
        out = {c: [np.zeros(n), np.zeros(n, int)] for c in self.CHECKS}

        def put(c, u, r):
            k = u > out[c][0]
            out[c][0], out[c][1] = np.where(k, u, out[c][0]), np.where(k, r, out[c][1])
        for R in self._blocks(rows, n):
            x = self.resist(d, self.forces(R, q["at"]))
            for c in ("sec", "shear"):
                k = x[c].argmax(axis=0)
                put(c, x[c][k, np.arange(n)], R[k])
        tri, on = self.triples(q)
        on = np.ravel(on)
        for m, t in enumerate(tri):
            for R in self._blocks(rows, 40 * len(q["seg"]["y"][t[0]]["idx"]) // 6 + 6):
                u = self.buckle(d, q, t, R)["use"]
                k = int(u.argmax())
                put("stab", np.where(on == m, u[k], 0.0), R[k])
        if d["cold"] and d["p"]["ss"]:
            for k, end, F, m in self.web(j, d, rows):
                u = self.web_use(d, end, F, m)[0]
                r = int(u.argmax())
                if u[r] > out["web"][0][k]:
                    out["web"][0][k], out["web"][1][k] = u[r], rows[r]
        return {c: (u, r) for c, (u, r) in out.items()}

    def web_use(self, d, end, F, m):
        """(the use of the web under the local force F with the use m of the bending, Rw,Rd)."""
        R = cold.web_force(d, d["p"]["ss"] / 1000, end)
        if R is None:
            return np.zeros(len(F)), None
        return np.maximum(F / R, np.where(F > 1e-3 * R, (m + F / R) / 1.25, 0.0)), R         # 6.1.7.1, (6.28)

    def web(self, j, d, rows):
        """The places of the local forces along the web of the member j – a jump of the shear, the ends of the bar: [(the station in the member, at an
        end of the bar?, the force – rows, the use of the bending – rows)]."""
        q, fe = self.mem[j], self.fe
        s, c = math.sin(d["alpha"]), math.cos(d["alpha"])
        k0, k1 = q["at"].start, q["at"].stop

        def at(k):
            F = self.forces(rows, slice(k, k + 1))[:, 0]
            m = (np.abs(F[:, 4]) / d["Weffy"] + np.abs(F[:, 5]) / d["Weffz"]) / (d["fy"] / d["p"]["gm0"])
            return s * F[:, 1] + c * F[:, 2], m

        def hinge(b, n):                                 # does the finite element b end with a hinge at the node n
            v = fe.rel.get(b)
            e = 0 if int(fe.joint_nodes(b)[0]) == n else 6
            return v is not None and (v[e + 4] == 0 or v[e + 5] == 0)
        x, length = q["cs"], q["chain"]["s"][-1]
        reach = 1.5 * d["hw"] + d["p"]["ss"] / 2000
        near = lambda k: min(x[k - k0], length - x[k - k0]) <= reach
        out = []
        for k in range(k0, k1):
            i = k - k0
            b = int(self.bar[k])
            if k + 1 < k1 and self.bar[k + 1] != b:      # between two finite elements
                o = int(self.bar[k + 1])
                n = next(iter(set(map(int, fe.joint_nodes(b))) & set(map(int, fe.joint_nodes(o)))))
                (V0, m0), (V1, m1) = at(k), at(k + 1)
                if hinge(b, n) or hinge(o, n):
                    out += [(i, True, np.abs(V0), m0), (i + 1, True, np.abs(V1), m1)]
                else:
                    out.append((i, near(k), np.abs(V1 - V0), np.maximum(m0, m1)))
            elif k in (k0, k1 - 1):                      # an end of the member: the bar may go on in another one
                V, m = at(k)
                n = q["n0"] if k == k0 else q["n1"]
                there = [z for z in self.mem if z is not q and z["chain"] is q["chain"] and n in (z["n0"], z["n1"])]
                if there and not hinge(b, n):
                    z = there[0]
                    k2 = z["at"].start if z["n0"] == n else z["at"].stop - 1
                    F = self.forces(rows, slice(k2, k2 + 1))[:, 0]
                    V2 = (s * F[:, 1] + c * F[:, 2]) * (1.0 if z["z"] @ q["z"] > 0 else -1.0) * (1.0 if z["x"] @ q["x"] > 0 else -1.0)
                    out.append((i, near(k), np.abs(V2 - V), m))
                else:
                    out.append((i, True if hinge(b, n) else near(k), np.abs(V), m))
        return out

    # --- the deflection
    def _sag(self, f):
        """(7.1(3) of PN-EN 1993-1-3: the stiffness of a cold-formed bar falls with the largest moment)"""
        ka, sh = super()._sag(f)
        for q in self.mem:
            d = self.bd[q["id"]]
            if d["cold"]:
                M = np.abs(ka[q["at"]]).max() * d["E"] * d["Iy"]
                ka[q["at"]] *= d["Iy"] / np.interp(M, *d["fic"])
        return ka, sh

    def station(self, k, check=None):
        """Everything about the station k for the report: dict(check, combo, F – the forces, sec – resist(), stab – buckle())."""
        c = check or self.CHECKS[self.gov[k]]
        j = int(self.el[k])
        q, d = self.mem[j], self.bd[self.mem[j]["id"]]
        r = np.array([self.row[c][k]])
        F = self.forces(r, slice(k, k + 1))
        tri, on = self.triples(q)
        s = self.buckle(d, q, tri[np.ravel(on)[k - q["at"].start]], r)
        flat = lambda x: {a: (float(np.ravel(b)[0]) if isinstance(b, np.ndarray) else b) for a, b in x.items()}
        web = None
        if d["cold"] and d["p"]["ss"] and self.use["web"][k] > 0:
            for i, end, V, m in self.web(j, d, r):
                if i == k - q["at"].start:
                    u, R = self.web_use(d, end, V, m)
                    if web is None or u[0] > web["use"]:
                        web = dict(use=float(u[0]), F=float(V[0]), R=R, end=end, m=float(m[0]))
        return dict(check=c, combo=self.uname[int(r[0])], web=web, F=F[0, 0], sec=flat(self.resist(d, F)), stab=flat(s), d=d, use={x: float(self.use[x][k]) for x in self.CHECKS})

    def check(self, progress=None):
        super().check(progress)
        self.cls = np.ones(len(self.el), int)            # the highest class of every station
        for q in self.mem:
            for R in self._blocks(np.arange(len(self.U)), q["at"].stop - q["at"].start):
                F = self.forces(R, q["at"])
                self.cls[q["at"]] = np.maximum(self.cls[q["at"]], self.classes(self.bd[q["id"]], -F[..., 0], F[..., 4], F[..., 5]).max(axis=0))

    def values(self, what):
        """A value of every station for the picture: use, sec, shear, stab [%], cls, f [mm], fr [%]; NaN – nothing there."""
        if what == "use":
            return self.total * 100
        if what in ("ly", "lz"):
            return self.lbuck[:, "yz".index(what[1])]
        if what in self.CHECKS:
            return self.use[what] * 100
        if what == "cls":
            return self.cls.astype(float)
        r, f = self.envelope()
        return np.abs(f) * 1000 if what == "f" else r * 100

    def candidates(self, i):
        s = self.m["els"][i].get("sec") or {}
        if s.get("typ") != "profil stalowy" or not s.get("nazwa"):
            raise K.FemError(f"pręt {i}: dobór działa dla profili z katalogu – wybierz profil stalowy z listy")
        lib = K.library()
        g = s.get("grupa") if s.get("grupa") in lib.profiles else lib.profile(s["nazwa"])[0]
        out = []
        for name, q in lib.profiles.get(g, {}).items():
            sec = dict(typ="profil stalowy", nazwa=name, grupa=g, **{k: v for k, v in q.items() if k != "m"})
            try:
                out.append((K.section_props(sec)["A"], name, sec))
            except K.FemError:
                continue
        return [(sec, name) for _, name, sec in sorted(out, key=lambda x: x[0])]
