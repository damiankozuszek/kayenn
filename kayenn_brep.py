"""KAYENN FEM – solids of any shape from a drawing.

The ACIS data of AutoCAD solids (binary SAB of DXF 2013+, text SAT of the older ones) → a boundary representation
(brep) in metres, stored in the project file as plain lists:

    {"s": [[kind, [numbers]]],                              surfaces: plane, cone (cylinder), sphere, torus, nurbs
     "e": [[kind, [numbers], t0, t1, start, end]],         edges: line, arc (ellipse), nurbs; the vertices of the ends
     "v": [[x, y, z]],
     "f": [[surface, reversed, [[[edge, backwards], …], …]]]}   faces: loops, the face on the left seen from outside

and `facets`: the faces divided into flat facets of about the element size – the mesher works on them and the nodes are
moved onto the true surfaces afterwards (`project_mesh`). No Qt here."""

import math

import numpy as np


class BrepError(Exception):
    """A solid that cannot be read (the message – for the user)."""


# ---------------------------------------------------------------------------------------------------- ACIS records

class Ptr(int):
    """A pointer to a record."""


_WORDS = {"forward": False, "reversed": True, "single": False, "double": True, "F": False, "T": True, "I": False,
          "forward_v": False, "reverse_v": True, "open": 0, "closed": 1, "periodic": 2, "none": 0, "u": 1, "v": 2,
          "both": 3, "full": 0}


def _sab_records(data):
    """The records of a binary SAB: lists of plain values (vectors flattened, „{” / „}” – the subtypes)."""
    from ezdxf.acis import sab
    d = sab.Decoder(bytes(data))
    ver = d.read_header().version
    out = []
    for r in d.read_records():
        rec = []
        for tag, v in r:
            if tag == 12:
                rec.append(Ptr(v))
            elif tag == 15:
                rec.append("{")
            elif tag == 16:
                rec.append("}")
            elif tag in (19, 20):
                rec.extend(float(x) for x in v)
            else:
                rec.append(v)
        out.append(rec)
    return ver, out


def _sat_records(lines):
    """The records of a text SAT as of _sab_records."""
    lines = [ln.decode("latin-1") if isinstance(ln, bytes) else ln for ln in lines]
    ver = int(lines[0].split()[0])
    # the header: a line of counts, the product line, the units line
    out, rec = [], []
    for w in " ".join(lines[3:]).split():
        if w[0] == "#":                                  # (the next record can follow without a space)
            if rec:
                out.append(rec)
            rec = [w[1:]] if len(w) > 1 else []
        elif not rec:
            rec.append(w)
        elif w.startswith("$"):
            rec.append(Ptr(int(w[1:])))
        elif w.startswith("@"):
            continue                                     # the length of the text that follows
        elif w in ("{", "}"):
            rec.append(w)
        elif w in _WORDS:
            rec.append(_WORDS[w])
        else:
            try:
                rec.append(float(w) if any(c in w for c in ".eE") and w[0] in "+-.0123456789" else int(w))
            except ValueError:
                rec.append(w)
    if out and out[0][0].lstrip("-").isdigit():
        out = [r[1:] for r in out]                     # explicit record numbers
    return ver, out


class _Acis:
    """Records with the subtype table („ref n” – the n-th „{ … }” of the file)."""

    def __init__(self, entity):
        if getattr(entity, "has_binary_data", False) or getattr(entity, "sab", None):
            self.ver, self.r = _sab_records(entity.sab)
        elif getattr(entity, "sat", None):
            self.ver, self.r = _sat_records(entity.sat)
        else:
            raise BrepError("bryła bez danych geometrycznych")
        self.sub = []
        for rec in self.r:
            for i, t in enumerate(rec):
                if t == "{" and isinstance(t, str) and i + 1 < len(rec) and rec[i + 1] != "ref":
                    self.sub.append((rec, i + 1))

    def body(self, i):
        """The fields of a record after the attribute and history pointers."""
        rec = self.r[i]
        k = 1
        if k < len(rec) and isinstance(rec[k], Ptr):
            k += 1
        if self.ver >= 700:
            if k < len(rec) and not isinstance(rec[k], Ptr) and isinstance(rec[k], int):
                k += 1
            if k < len(rec) and isinstance(rec[k], Ptr) and rec[0] != "transform":
                k += 1
        return rec[k:]

    def subtype(self, f):
        """The tokens of the first subtype of the fields f (a reference followed), its nested subtypes left out."""
        return self.subtypes(f)[0]

    def subtypes(self, f):
        """The first subtype of the fields f and its nested subtypes."""
        i = f.index("{")
        rec, k = f, i + 1
        if f[k] == "ref":
            n = int(f[k + 1])
            if not 0 <= n < len(self.sub):
                raise BrepError("błędne odwołanie w danych bryły")
            rec, k = self.sub[n]
        out, st = [[]], [0]
        for t in rec[k:]:
            if isinstance(t, str) and t == "{":
                out.append([])
                st.append(len(out) - 1)
            elif isinstance(t, str) and t == "}":
                st.pop()
                if not st:
                    break
            else:
                out[st[-1]].append(t)
        return out


def _knots(tok, i, n, deg):
    k = []
    for _ in range(n):
        k += [float(tok[i])] * int(tok[i + 1])
        i += 2
    # ACIS gives the multiplicity of the end knots one lower
    return [k[0]] * (deg + 1 - sum(1 for x in k if x == k[0])) + k + [k[-1]] * (deg + 1 - sum(1 for x in k if x == k[-1])), i


def _spline_at(tok):
    for i, t in enumerate(tok):
        if isinstance(t, str) and t in ("nubs", "nurbs"):
            return i, t == "nurbs"
    raise BrepError("bryła ma powierzchnię lub krawędź opisaną w nieznany sposób")


def _nurbs_curve(tok):
    i, rat = _spline_at(tok)
    deg, closed, n = int(tok[i + 1]), int(tok[i + 2]), int(tok[i + 3])
    k, i = _knots(tok, i + 4, n, deg)
    m = len(k) - deg - 1
    w = 4 if rat else 3
    c = np.array(tok[i:i + w * m], float).reshape(m, w)
    if not rat:
        c = np.column_stack([c, np.ones(m)])
    return deg, k, c, closed == 2


def _nurbs_surface(tok):
    i, rat = _spline_at(tok)
    du, dv = int(tok[i + 1]), int(tok[i + 2])
    i += 4 if rat else 3                               # rational: u / v / both
    nu, nv = int(tok[i + 4]), int(tok[i + 5])        # after the closures and singularities of u and v
    ku, i = _knots(tok, i + 6, nu, du)
    kv, i = _knots(tok, i, nv, dv)
    mu, mv = len(ku) - du - 1, len(kv) - dv - 1
    w = 4 if rat else 3
    c = np.array(tok[i:i + w * mu * mv], float).reshape(mu * mv, w)
    if not rat:
        c = np.column_stack([c, np.ones(mu * mv)])
    return du, dv, ku, kv, c


def _helix(tok):
    """A helix: (t0, t1, centre, the radius vector at t = 0, at a quarter of a turn, the pitch vector) or None."""
    if "helix_int_cur" not in tok:
        return None
    f = [x for x in tok[tok.index("helix_int_cur") + 2:] if not isinstance(x, (bool, str))]
    if len(f) < 15 or abs(f[14]) > 1e-12:                # (a conical helix – not supported)
        return None
    a = np.array(f[2:14], float).reshape(4, 3)
    return float(f[0]), float(f[1]), a[0], a[1], a[2], a[3]


def _screw(hx, P, t):
    """The points P (n×3) carried along the helix by the angle t (an array): len(t)×n×3."""
    _, _, c, mj, mi, pt = hx
    e1, e2 = mj / np.linalg.norm(mj), mi / np.linalg.norm(mi)
    ax = np.cross(e1, e2)
    Q = np.asarray(P, float) - c
    x, y, z = Q @ e1, Q @ e2, Q @ ax
    co, si = np.cos(t)[:, None], np.sin(t)[:, None]
    return c + (co * x - si * y)[..., None] * e1 + (si * x + co * y)[..., None] * e2 + \
        (z + np.zeros_like(co))[..., None] * ax + (np.asarray(t) / (2 * math.pi))[:, None, None] * pt


def _interp(t, Y):
    """A cubic spline through the points Y (len(t)×…) – (knots, control points)."""
    from scipy.interpolate import make_interp_spline
    sp = make_interp_spline(t, Y, 3)
    return list(map(float, sp.t)), sp.c


def _helix_curve(hx):
    t = np.linspace(hx[0], hx[1], max(int((hx[1] - hx[0]) / 0.1), 8))
    k, c = _interp(t, _screw(hx, [hx[2] + hx[3]], t)[:, 0])
    return 3, k, np.column_stack([c, np.ones(len(c))]), False


def _helix_sweep(f, sub):
    """A circle / ellipse swept along a helix (AutoCAD gives no spline of such a surface) – as a NURBS surface."""
    hx = next((h for h in map(_helix, sub) if h), None)
    tok = f[f.index("{") + 1:]
    if hx is None or tok[0] != "sweep_sur" or "ellipse" not in tok:
        return None
    i = tok.index("ellipse") + 1
    g = [float(x) for x in tok[i:i + 10]]
    c, n, mj = np.array(g[:3]), np.array(g[3:6]), np.array(g[6:9])
    mi = np.cross(n, mj) * g[9]
    # the profile lies at the angle of the helix where its plane passes through the path
    q = np.linspace(hx[0], hx[1], 20001)
    tp = q[np.argmin(np.linalg.norm(_screw(hx, [hx[2] + hx[3]], q)[:, 0] - c, axis=1))]
    w = math.sqrt(0.5)
    cp = [c + a * mj + b * mi for a, b in ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1), (1, 0))]
    t = np.linspace(hx[0], hx[1], max(int((hx[1] - hx[0]) / 0.1), 8))
    kv, C = _interp(t, _screw(hx, cp, t - tp))
    ku = [0.0] * 3 + [1.0] * 2 + [2.0] * 2 + [3.0] * 2 + [4.0] * 3
    W = np.tile([1, w, 1, w, 1, w, 1, w, 1], len(C))
    return 2, 3, ku, kv, np.column_stack([C.reshape(-1, 3), W])


# ------------------------------------------------------------------------------------------------------------- brep

def _fl(*a):
    return [float(x) for v in a for x in np.ravel(v)]


def read_brep(entity, scale=1.0):
    """The brep of a 3DSOLID / REGION / BODY / SURFACE entity, in metres (scale – metres per drawing unit); the
    transformation of the block reference it comes from included."""
    A = _Acis(entity)
    R, t0, s0 = np.eye(3), np.zeros(3), 1.0
    for i, rec in enumerate(A.r):
        if rec[0] == "body":
            p = [x for x in A.body(i) if isinstance(x, Ptr)]
            if p and p[-1] >= 0 and A.r[p[-1]][0] == "transform":
                f = A.body(p[-1])
                if isinstance(f[0], str):               # (an older SAB – the numbers in one text)
                    f = f[0].split()
                f = [float(x) for x in f[:13]]
                R, t0, s0 = np.array(f[:9]).reshape(3, 3), np.array(f[9:12]), f[12] if len(f) > 12 else 1.0
            break
    R = R * s0
    tb = getattr(entity, "temporary_transformation", lambda: None)()
    mb = tb.get_matrix() if tb is not None else None
    if mb is not None:                                 # row vectors: x·R + t, then the block
        B = np.array(list(mb), float).reshape(4, 4)
        R, t0 = R @ B[:3, :3], t0 @ B[:3, :3] + B[3, :3]
    det = np.linalg.det(R)
    s0 = abs(det) ** (1 / 3)
    if s0 < 1e-12 or np.abs(R @ R.T / s0 ** 2 - np.eye(3)).max() > 1e-6:
        raise BrepError("bryła w bloku o różnej skali X, Y, Z – wstaw blok w jednakowej skali")
    mirror = det < 0
    k = s0 * scale
    M = R * scale

    def P(v):
        return np.asarray(v, float) @ M + t0 * scale

    def D(v):
        return np.asarray(v, float) @ M

    def U(v):
        w = D(v)
        return w / np.linalg.norm(w)
    out = dict(s=[], e=[], v=[], f=[])
    vid, eid, sid = {}, {}, {}

    def vertex(i):
        if i not in vid:
            pt = [x for x in A.body(i) if isinstance(x, Ptr)][-1]
            vid[i] = len(out["v"])
            out["v"].append(_fl(P(A.body(pt)[:3])))
        return vid[i]

    def edge(i):
        if i in eid:
            return eid[i]
        f = A.body(i)
        a = vertex(f[0])
        if isinstance(f[1], Ptr):                      # the old format – no parameters
            ta = tb = None
            b, crv, rev = vertex(f[1]), f[3], bool(f[4])
        else:
            ta, tb = float(f[1]), float(f[3])
            b, crv, rev = vertex(f[2]), f[5], bool(f[6])
        if crv < 0:
            eid[i] = None                              # the apex of a cone, a pole
            return None
        name, g = A.r[crv][0], A.body(crv)
        pa, pb = np.array(out["v"][a]), np.array(out["v"][b])
        if name == "straight-curve":
            e = ["line", _fl(pa, pb), 0.0, 1.0]
        elif name == "ellipse-curve":
            c, n, mj, ra = P(g[:3]), U(np.array(g[3:6])), D(g[6:9]), float(g[9])
            mi = np.cross(n, mj) * ra * (-1.0 if mirror else 1.0)
            if ta is None:
                def ang(p):
                    return math.atan2((p - c) @ mi / (mi @ mi), (p - c) @ mj / (mj @ mj))
                sg = -1.0 if rev else 1.0
                ta, tb = sg * ang(pa), sg * ang(pb)
                if tb <= ta + 1e-9:
                    tb += 2 * math.pi
            sg = -1.0 if rev else 1.0
            e = ["arc", _fl(c, mj, mi), sg * ta, sg * tb]
        elif name == "intcurve-curve":
            if bool(g[0]):
                rev = not rev
            tok = A.subtype(g)
            hx = _helix(tok)
            deg, kn, c, per = _helix_curve(hx) if hx else _nurbs_curve(tok)
            c = np.column_stack([np.array([P(q) for q in c[:, :3]]), c[:, 3]])
            sg = -1.0 if rev else 1.0
            if ta is None:
                ta, tb = sorted((sg * kn[0], sg * kn[-1]))
            e = ["nurbs", [float(deg), float(len(kn)), 1.0 if per else 0.0] + _fl(kn, c), sg * ta, sg * tb]
        else:
            raise BrepError("bryła ma krawędź nieznanego rodzaju (%s)" % name)
        # the ends as of the vertices (the sign of the parameter of some curves)
        q = curve_points(e, np.array([0.0, 1.0]))
        tol = 1e-4 * (np.linalg.norm(q).max() + 1.0) + 0.05 * np.linalg.norm(pa - pb)
        if np.linalg.norm(q[0] - pa) + np.linalg.norm(q[1] - pb) > tol:
            e2 = e[:2] + [-e[2], -e[3]]
            q2 = curve_points(e2, np.array([0.0, 1.0]))
            if np.linalg.norm(q2[0] - pa) + np.linalg.norm(q2[1] - pb) < tol:
                e = e2
            else:
                raise BrepError("krawędź bryły nie pasuje do swoich wierzchołków")
        eid[i] = len(out["e"])
        out["e"].append(e + [a, b])
        return eid[i]

    def surface(i):
        """(index, the outer normal of the surface is the opposite of the one of kayenn_mesh.Surface)"""
        if i in sid:
            return sid[i]
        name, g = A.r[i][0], A.body(i)
        fl = False
        if name == "plane-surface":
            s = ["plane", _fl(P(g[:3]), U(g[3:6]))]
        elif name == "cone-surface":
            sn, cs = float(g[12]), float(g[13])
            if abs(cs) < 1e-9:
                raise BrepError("bryła ma zdegenerowany stożek")
            s = ["cone", _fl(P(g[:3]), U(g[3:6]), D(g[6:9])) + [float(g[9]), sn / cs]]
            fl = cs < 0
        elif name == "sphere-surface":
            s = ["sphere", _fl(P(g[:3])) + [abs(float(g[3])) * k]]
            fl = float(g[3]) < 0
        elif name == "torus-surface":
            s = ["torus", _fl(P(g[:3]), U(g[3:6])) + [float(g[6]) * k, abs(float(g[7])) * k]]
            fl = float(g[7]) < 0
        elif name == "spline-surface":
            sub = A.subtypes(g)
            du, dv, ku, kv, c = _helix_sweep(["{"] + sub[0], sub[1:]) or _nurbs_surface(sub[0])
            c = np.column_stack([np.array([P(q) for q in c[:, :3]]), c[:, 3]])
            s = ["nurbs", [float(du), float(dv), float(len(ku)), float(len(kv))] + _fl(ku, kv, c)]
            fl = bool(g[0]) != mirror
        else:
            raise BrepError("bryła ma powierzchnię nieznanego rodzaju (%s)" % name)
        out["s"].append(s)
        sid[i] = (len(out["s"]) - 1, fl)
        return sid[i]

    for i, rec in enumerate(A.r):
        if rec[0] != "face":
            continue
        f = A.body(i)
        if f[4] < 0:
            raise BrepError("bryła ma ścianę bez powierzchni")
        si, fl = surface(f[4])
        loops = []
        lp = f[1]
        while lp >= 0:
            g = A.body(lp)
            ce0 = ce = g[1]
            loop = []
            while ce >= 0:
                c = A.body(ce)                         # next, previous, partner, edge, sense
                e = edge(c[3])
                if e is not None:
                    loop.append([e, int(bool(c[4]) != mirror)])
                ce = c[0]
                if ce == ce0 or len(loop) > 100000:
                    break
            if mirror:
                loop.reverse()
            if loop:
                loops.append(loop)
            lp = g[0]
        out["f"].append([si, int(bool(f[5]) != fl), loops])
    if not out["f"]:
        raise BrepError("bryła nie ma ścian")
    return out


def curve_points(e, s):
    """The points of an edge at s = 0…1 (from its start to its end)."""
    s = np.asarray(s, float)
    d, t = e[1], e[2] + (e[3] - e[2]) * s
    if e[0] == "line":
        a, b = np.array(d[:3]), np.array(d[3:6])
        return a + t[:, None] * (b - a)
    if e[0] == "arc":
        c, mj, mi = np.array(d[:3]), np.array(d[3:6]), np.array(d[6:9])
        return c + np.cos(t)[:, None] * mj + np.sin(t)[:, None] * mi
    from scipy.interpolate import BSpline
    deg, nk, per = int(d[0]), int(d[1]), d[2] > 0
    kn = np.array(d[3:3 + nk])
    c = np.array(d[3 + nk:]).reshape(-1, 4)
    if per:
        w = kn[-1] - kn[0]
        t = np.where((t < kn[0] - 1e-9 * w) | (t > kn[-1] + 1e-9 * w), kn[0] + (t - kn[0]) % w, t)
    t = np.clip(t, kn[0], kn[-1])
    q = BSpline(kn, np.column_stack([c[:, :3] * c[:, 3:], c[:, 3]]), deg)(t)
    return q[:, :3] / q[:, 3:]


def is_flat(b):
    """Flat faces and straight edges only."""
    return all(b["s"][f[0]][0] == "plane" for f in b["f"]) and all(
        b["e"][e][0] == "line" for f in b["f"] for lp in f[2] for e, _ in lp)


def flat_faces(b):
    """The faces of a flat brep: [[loop, …]] (points)."""
    out = []
    for _, _, loops in b["f"]:
        lps = []
        for lp in loops:
            pts = [tuple(b["v"][b["e"][e][5 if back == 0 else 4]]) for e, back in lp]
            if len(pts) >= 3:
                lps.append(pts)
        if lps:
            out.append(lps)
    return out


def planar_faces(b, chord):
    """The faces of a flat region / surface [[outer loop, holes…]], its arcs divided with the chord error `chord`."""
    out = []
    for si, _, loops in b["f"]:
        if b["s"][si][0] != "plane":
            raise BrepError("powierzchnia jest zakrzywiona – obsługiwane są płaskie regiony i powierzchnie oraz bryły")
        lps = []
        for lp in loops:
            pts = []
            for e, back in lp:
                E, n = b["e"][e], 1
                if E[0] != "line":
                    for n in (8, 16, 32, 64, 128, 256):
                        q = curve_points(E, np.linspace(0, 1, 2 * n + 1))
                        if np.linalg.norm(q[1::2] - 0.5 * (q[:-1:2] + q[2::2]), axis=1).max() < chord:
                            break
                q = curve_points(E, np.linspace(0, 1, n + 1))
                pts += [tuple(map(float, p)) for p in (q[::-1] if back else q)[:-1]]
            if len(pts) >= 3:
                lps.append(pts)
        if lps:
            out.append(sorted(lps, key=lambda p: -_area(np.array(p))))
    return out


def _full(e):
    """A closed arc (a circle or an ellipse)."""
    return e[0] == "arc" and abs(abs(e[3] - e[2]) - 2 * math.pi) < 1e-6


def _circle(e):
    """(centre, radius, unit normal) of a circular arc or None."""
    if e[0] != "arc":
        return None
    d = np.array(e[1])
    a, b = np.linalg.norm(d[3:6]), np.linalg.norm(d[6:9])
    if abs(a - b) > 1e-6 * a:
        return None
    n = np.cross(d[3:6], d[6:9])
    return d[:3], a, n / np.linalg.norm(n)


def as_cylinder(b):
    """A right circular cylinder: (centre of one base, of the other, radius) or None."""
    if len(b["f"]) != 3:
        return None
    kinds = [b["s"][f[0]][0] for f in b["f"]]
    if sorted(kinds) != ["cone", "plane", "plane"] or any(len(f[2]) != 1 or len(f[2][0]) != 1 for f, k in
                                                          zip(b["f"], kinds) if k == "plane"):
        return None
    cs = [_circle(b["e"][f[2][0][0][0]]) for f, k in zip(b["f"], kinds) if k == "plane"]
    if any(c is None for c in cs) or abs(cs[0][1] - cs[1][1]) > 1e-6 * cs[0][1]:
        return None
    ax = cs[1][0] - cs[0][0]
    L = np.linalg.norm(ax)
    if L <= 0 or any(abs(abs(c[2] @ ax) / L - 1) > 1e-6 for c in cs):
        return None                                    # an oblique cut
    return tuple(map(float, cs[0][0])), tuple(map(float, cs[1][0])), float(cs[0][1])


def cylinder_brep(a, b, r):
    """The brep of a right circular cylinder."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    u = (b - a) / np.linalg.norm(b - a)
    e1 = np.cross(u, (1.0, 0.0, 0.0) if abs(u[0]) < 0.9 else (0.0, 1.0, 0.0))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    return dict(s=[["cone", _fl(a, u, r * e1) + [1.0, 0.0]], ["plane", _fl(a, -u)], ["plane", _fl(b, u)]],
                v=[_fl(a + r * e1), _fl(b + r * e1)],
                e=[["arc", _fl(a, r * e1, r * e2), 0.0, 2 * math.pi, 0, 0], ["arc", _fl(b, r * e1, r * e2), 0.0, 2 * math.pi, 1, 1]],
                f=[[0, 0, [[[0, 0]], [[1, 1]]]], [1, 0, [[[0, 1]]]], [2, 0, [[[1, 0]]]]])


# ----------------------------------------------------------------------------------------------------------- facets

TURN = math.pi / 3                     # at least one segment per 60° of the turn of an edge


class _Solid:
    def __init__(self, km, b, h, caps=None):
        self.b, self.h = b, float(h)
        self.caps = caps or {}                         # face → a smaller size (a thin wall)
        self.surf = [km.Surface(k, d) for k, d in b["s"]]
        self.used = {}                                 # edge → the faces using it
        for i, f in enumerate(b["f"]):
            for lp in f[2]:
                for e, _ in lp:
                    self.used.setdefault(e, []).append(i)
        deg = {}
        for e in self.used:
            for v in set(b["e"][e][4:6]):
                deg[v] = deg.get(v, 0) + 1
        # closed circles / ellipses whose vertex belongs to no other edge: the division starts at a fixed direction
        self.free = {e for e in self.used if _full(b["e"][e]) and deg[b["e"][e][4]] == 1}

    def strip(self, i):
        """A cylinder / cone face between two arcs (full circles, or arcs joined by two straight lines) – the two
        arcs; such a face is divided into flat strips along the generators."""
        si, _, loops = self.b["f"][i]
        E = self.b["e"]
        if self.b["s"][si][0] != "cone":
            return None
        d = self.b["s"][si][1]
        u = np.array(d[3:6])
        if len(loops) == 2 and all(len(lp) == 1 and lp[0][0] in self.free for lp in loops):
            arcs = [lp[0][0] for lp in loops]
        elif len(loops) == 1 and len(loops[0]) == 4:
            ks = [E[e][0] for e, _ in loops[0]]
            if ks not in (["arc", "line"] * 2, ["line", "arc"] * 2):
                return None
            arcs = [e for e, _ in loops[0] if E[e][0] == "arc"]
            if any(_full(E[e]) for e in arcs):
                return None
        else:
            return None
        c = [_circle(E[e]) for e in arcs]
        if any(q is None or abs(abs(q[2] @ u) - 1) > 1e-9 for q in c) or arcs[0] == arcs[1]:
            return None
        return arcs

    def edge_count(self, e, af):
        """The division of an edge by the element size: (n, the cumulated measure at 65 points)."""
        E = self.b["e"][e]
        s = np.linspace(0, 1, 65)
        P = curve_points(E, s)
        d = np.diff(P, axis=0)
        l = np.linalg.norm(d, axis=1)
        mid = 0.5 * (P[1:] + P[:-1])
        z = np.full(64, self.h)
        turn = 0.0
        if E[0] != "line":
            t = d / np.maximum(l, 1e-300)[:, None]
            a = np.arccos(np.clip((t[1:] * t[:-1]).sum(axis=1), -1, 1))
            turn = float(a.sum()) * 64 / 63
            r = 0.5 * (l[1:] + l[:-1]) / np.maximum(a, 1e-12)
            r = np.concatenate([[r[0]], r, [r[-1]]])
            r = np.minimum(r[1:], r[:-1])
            z = np.minimum(z, np.maximum(0.52 * r, np.minimum(r, 0.2 * self.h)) * af)
        for i in set(self.used[e]):
            si = self.b["f"][i][0]
            if self.b["s"][si][0] in ("plane",):
                continue
            if self.b["s"][si][0] == "cone" and E[0] == "line":
                continue                               # a generator – straight
            z = np.minimum(z, self.caps.get(i, self.h))
            z = np.minimum(z, self.surf[si].size(mid.tobytes(), self.h, af))
        z = np.maximum(z, l.sum() * 1e-4)
        cum = np.concatenate([[0.0], np.cumsum(l / z)])
        n = max(int(round(cum[-1])), 1)
        if E[0] != "line":
            n = max(n, math.ceil(turn / TURN / af - 1e-6), 2 if E[4] != E[5] and turn > 0.5 else 1)
        if E[4] == E[5]:
            n = max(n, 8)
            if e in self.free:
                n = 4 * math.ceil(n / 4)
        return n, cum / cum[-1]


def _key(*a, q=1e-5):
    return tuple(int(round(float(x) / q)) for v in a for x in np.ravel(v))


def facets(km, solids, af=1.0, caps=None):
    """The faces of solids [(brep, element size)] as flat facets: per solid [(loops of points, face)] – planar faces
    as polygons with the curved edges divided, cylinders and cones between circles as strips along the generators,
    other surfaces as triangles. Edges and faces common to two solids are divided alike. af < 1 – finer on curves; caps – per solid {face: a smaller size}."""
    S = [_Solid(km, b, h, c) for (b, h), c in zip(solids, caps or [None] * len(solids))]
    # the division of the edges; equal numbers along strips, of coaxial cylinders, of common edges
    par = {}

    def root(x):
        par.setdefault(x, x)
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    def join(x, y):
        par[root(x)] = root(y)
    cnt, same = {}, {}
    for k, so in enumerate(S):
        for e in so.used:
            E = so.b["e"][e]
            cnt[k, e] = so.edge_count(e, af)
            c = _circle(E) if e in so.free else None
            if c is not None:                          # the axis of the circle, its radius
                n = c[2] * (1 if tuple(np.round(c[2], 6)) >= tuple(np.round(-c[2], 6)) else -1)
                join((k, e), ("axis",) + _key(c[0] - (c[0] @ n) * n, c[1], n))
            m = curve_points(E, np.array([0.0, 0.5, 1.0]))
            key = (_key(m[1]),) + tuple(sorted((_key(m[0]), _key(m[2])))) if e not in so.free else (E[0], _key(m[1] + m[0]))
            same.setdefault(key, []).append((k, e))
            join((k, e), ("edge", key))
        for i in range(len(so.b["f"])):
            a = so.strip(i)
            if a:
                join((k, a[0]), (k, a[1]))
    num = {}
    for x, (n, _) in cnt.items():
        r = root(x)
        num[r] = max(num.get(r, 1), n)
    # a loop needs three nodes
    for k, so in enumerate(S):
        for f in so.b["f"]:
            for lp in f[2]:
                while sum(num[root((k, e))] for e, _ in lp) < 3:
                    r = root((k, max((e for e, _ in lp), key=lambda e: cnt[k, e][0] if so.b["e"][e][0] == "line" else 1e9)))
                    num[r] += 1
    # the nodes of the edges
    done = {}

    def nodes(k, e):
        """The inner nodes of an edge (from its start); of a free closed edge – all of them."""
        if (k, e) in done:
            return done[k, e]
        so = S[k]
        E = so.b["e"][e]
        n = num[root((k, e))]
        if e in so.free:
            d = np.array(E[1])
            c, a, b = d[:3], d[3:6], d[6:9]
            ci = _circle(E)
            sg = 1.0 if E[3] > E[2] else -1.0
            if ci is not None:
                u = ci[2]
                e1 = np.cross(u, (1.0, 0.0, 0.0) if abs(u[0]) < 0.9 else (0.0, 1.0, 0.0))
                e1 /= np.linalg.norm(e1)
                a, b = ci[1] * e1, ci[1] * np.cross(u, e1)
            t = sg * 2 * math.pi * np.arange(n) / n
            q = c + np.cos(t)[:, None] * a + np.sin(t)[:, None] * b
        else:
            # a strip needs equal angles – arcs are divided evenly
            uniform = any(so.strip(i) and e in so.strip(i) for i in so.used[e])
            s = np.arange(1, n) / n
            if not uniform:
                s = np.interp(s, cnt[k, e][1], np.linspace(0, 1, 65))
            q = curve_points(E, s) if n > 1 else np.zeros((0, 3))
            if E[0] == "nurbs" and len(q):             # the spline of an intersection is approximate
                for _ in range(8):
                    for i in set(so.used[e]):
                        q = np.frombuffer(so.surf[so.b["f"][i][0]].project(q.tobytes())).reshape(-1, 3)
        done[k, e] = q
        m = curve_points(E, np.array([0.0, 1.0]))
        for k2, e2 in (same_of.get((k, e)) or ()):    # the same edge of another solid
            if (k2, e2) not in done and e2 not in S[k2].free and e not in so.free:
                m2 = curve_points(S[k2].b["e"][e2], np.array([0.0, 1.0]))
                fwd = np.linalg.norm(m2[0] - m[0]) <= np.linalg.norm(m2[0] - m[1])
                if E[4] != E[5]:
                    done[k2, e2] = q if fwd else q[::-1]
        return q
    same_of = {x: v for v in same.values() if len(v) > 1 for x in v}
    tess = {}
    out = []
    for k, so in enumerate(S):
        pts, ids, vn = [], {}, {}

        def vnode(v):
            if v not in vn:
                vn[v] = len(pts)
                pts.append(np.array(so.b["v"][v]))
            return vn[v]

        def enodes(e):
            if e not in ids:
                q = nodes(k, e)
                ids[e] = list(range(len(pts), len(pts) + len(q)))
                pts.extend(q)
            return ids[e]
        res = []
        for i, (si, rev, loops) in enumerate(so.b["f"]):
            lps = []
            for lp in loops:
                ix = []
                for e, back in lp:
                    if e in so.free:
                        ix += enodes(e)[::-1] if back else enodes(e)
                    else:
                        E = so.b["e"][e]
                        ix += [vnode(E[5])] + enodes(e)[::-1] if back else [vnode(E[4])] + enodes(e)
                lps.append(ix)
            kind = so.b["s"][si][0]
            arcs = so.strip(i)
            if kind == "plane":
                if not lps:
                    raise BrepError("bryła ma płaską ścianę bez krawędzi")
                lps.sort(key=lambda ix: -_area(np.array([pts[j] for j in ix])))
                res.append(([[tuple(map(float, pts[j])) for j in ix] for ix in lps], i))
                continue
            if arcs:
                ring = []
                for e in arcs:
                    E = so.b["e"][e]
                    ring.append(enodes(e) if e in so.free else [vnode(E[4])] + enodes(e) + [vnode(E[5])])
                A, B = (np.array([pts[j] for j in r]) for r in ring)
                if arcs[0] in so.free:
                    j0 = int(np.argmin(np.linalg.norm(_dirs(B) - _dirs(A)[0], axis=1)))
                    a1, b1 = _dirs(A)[1], _dirs(B)
                    n = len(A)
                    sg = 1 if np.linalg.norm(b1[(j0 + 1) % n] - a1) < np.linalg.norm(b1[(j0 - 1) % n] - a1) else -1
                    R = [ring[1][(j0 + sg * j) % n] for j in range(n)] + [ring[1][j0]]
                    Q = ring[0] + ring[0][:1]
                else:
                    w = B[0] - A[0]
                    same_way = np.linalg.norm(np.cross(w / np.linalg.norm(w), _gen(so.b["s"][si][1], A[0]))) < 1e-4
                    Q, R = ring[0], ring[1] if same_way else ring[1][::-1]
                d = np.array(so.b["s"][si][1])          # the strips seen from outside – counter-clockwise
                P = np.array([pts[x] for x in (Q[0], Q[1], R[0], R[1])])
                out_ = P[0] - d[:3] - ((P[0] - d[:3]) @ d[3:6]) * d[3:6]
                if (np.cross(P[1] - P[0], P[2] + P[3] - P[0] - P[1]) @ (out_ + P[1] - P[0]) > 0) == bool(rev):
                    Q, R = R, Q
                for j in range(len(Q) - 1):
                    q = [Q[j], Q[j + 1], R[j + 1], R[j]]
                    P = np.array([pts[x] for x in q])
                    q = [q[x] for x in range(4) if np.linalg.norm(P[x] - P[x - 1]) > 1e-12]
                    res.append(([[tuple(map(float, pts[x])) for x in q]], i))
                continue
            X = np.array(pts, float).reshape(-1, 3) if pts else np.zeros((0, 3))
            dkey = set()
            for ix in lps:
                for a, b in zip(ix, ix[1:] + ix[:1]):
                    dkey.add((_key(X[b]), _key(X[a])) if rev else (_key(X[a]), _key(X[b])))
            key = (frozenset(dkey), kind if dkey else _key(so.b["s"][si][1]))
            tri = None
            for P3, nrm in tess.get(key, ()):           # the common face of two solids
                q = np.frombuffer(so.surf[si].project(P3.reshape(-1, 3).tobytes())).reshape(-1, 3)
                if np.abs(q - P3.reshape(-1, 3)).max() < 1e-5:
                    tri = P3
            if tri is None:
                new, t = so.surf[si].tess([list(map(int, ix)) for ix in lps], X.tobytes(), bool(rev), so.caps.get(i, so.h), af)
                Y = np.vstack([X, np.frombuffer(new).reshape(-1, 3)])
                tri = Y[np.frombuffer(t, np.uint32).reshape(-1, 3)]
                tess.setdefault(key, []).append((tri, bool(rev)))
            res += [([[tuple(p) for p in T]], i) for T in tri.tolist()]
        out.append(res)
    return out


STRIP_ASPECT = 1.5                                     # the elements along a strip to its width


def strip_sizes(fl, h):
    """The element sizes along the flat strips of cylinders and cones narrower than the element size h (a long thin
    hole): points (x, y, z, size) – without them the triangles of a strip would be as long as h."""
    out = []
    for loops, _ in fl:
        if len(loops) != 1 or len(loops[0]) != 4:
            continue
        a, b, c, d = np.array(loops[0])                # a–b and d–c – the chords of the arcs
        w0, w1 = np.linalg.norm(b - a), np.linalg.norm(c - d)
        p, q = 0.5 * (a + b), 0.5 * (c + d)
        L = float(np.linalg.norm(q - p))
        if STRIP_ASPECT * min(w0, w1) >= h or L <= min(w0, w1):
            continue
        t, ts = 0.0, []
        while t < L:
            w = STRIP_ASPECT * max(w0 + (w1 - w0) * t / L, 0.02 * max(w0, w1))
            if w < h:
                ts.append((t, w))
            t += w
            if len(ts) > 200000:
                raise BrepError("ściana bardzo długa względem swojej szerokości")
        if ts:
            ts = np.array(ts)
            out.append(np.column_stack([p + ts[:, :1] * (q - p) / L, ts[:, 1]]))
    return np.concatenate(out) if out else np.zeros((0, 4))


def _area(P):
    return float(np.linalg.norm(np.cross(P, np.roll(P, -1, axis=0)).sum(axis=0))) if len(P) > 2 else 0.0


def _dirs(P):
    d = P - P.mean(axis=0)
    return d / np.linalg.norm(d, axis=1)[:, None]


def _gen(d, p):
    """The direction of the generator of a cone through p."""
    d = np.array(d)
    u = d[3:6]
    q = p - d[:3]
    w = q - (q @ u) * u
    g = u + d[10] * w / max(np.linalg.norm(w), 1e-300)
    return g / np.linalg.norm(g)


def _thin_caps(km, so, fl, old):
    """Faces of a curved wall thinner than the division allows: {face: the size}. The flat facets must stay closer to
    the surface than an eighth of the thickness t of the wall: size² / 8r ≤ t / 8."""
    b = so.b
    out = dict(old)
    t = np.array(km.thickness([f for f, _ in fl], [i for _, i in fl]))
    face = np.array([i for _, i in fl])
    for i in set(face[np.isfinite(t)].tolist()):
        si = b["f"][i][0]
        if b["s"][si][0] == "plane":
            continue
        k = np.nonzero((face == i) & np.isfinite(t))[0]
        c = np.array([np.mean(fl[j][0][0], axis=0) for j in k])
        r = np.array(so.surf[si].size(c.tobytes(), 1e9, 1.0))
        lim = np.sqrt(r * t[k])
        # the present size: the chord of a strip, the mean edge of a triangle
        now = np.array([np.linalg.norm(p[1] - p[0]) if len(p) == 4 else
                        np.linalg.norm(p - np.roll(p, -1, axis=0), axis=1).mean()
                        for p in (np.array(fl[j][0][0]) for j in k)])
        bad = now > 1.1 * lim
        if bad.sum() > 0.1 * (face == i).sum():
            size = old.get(i, so.h)
            out[i] = max(min(0.9 * float(np.percentile(lim[bad], 10)), 0.9 * size), 0.2 * size)
    return out


def solid_facets(km, solids, fine=1.0):
    """`facets` fine enough that the facets of a solid do not cross each other (a hole near an edge) and follow thin
    curved walls; fine < 1 – a finer division from the start."""
    msg = None
    caps = [{} for _ in solids]
    surf = [_Solid(km, b, h) for b, h in solids]
    af = fine
    for _ in range(12):
        try:
            out = facets(km, solids, af, caps)
        except RuntimeError as ex:
            if str(ex) == "przerwano":
                raise
            msg = str(ex)
            af *= 0.7
            continue
        new = [_thin_caps(km, so, fl, c) for so, fl, c in zip(surf, out, caps)]
        if new != caps:
            caps = new
            continue
        if all(km.crossings([f for f, _ in fl]) == 0 for fl in out):
            return out
        msg = "ściany przecinają się"
        af *= 0.7
    raise BrepError("nie udało się podzielić powierzchni bryły (%s)" % msg)


def volume(fl):
    """The volume enclosed by the facets of a solid (> 0 – the faces directed outwards)."""
    return _measure([f for f, _ in fl])[0]


def _measure(faces):
    """(volume, area) of closed flat faces [loops]."""
    v = a = 0.0
    for loops in faces:
        n = np.zeros(3)
        for lp in loops:
            P = np.array(lp)
            n += 0.5 * np.cross(P, np.roll(P, -1, axis=0)).sum(axis=0)
        v += float(n @ np.array(loops[0][0])) / 3.0
        a += float(np.linalg.norm(n))
    return v, a


_DISPLAY = {}


def display(km, b):
    """A coarse division of a solid – for the picture of the drawing and its size: dict(faces – flat loops, edges –
    the polylines of its edges, lo, hi, volume, area)."""
    key = hash(repr(b))
    if key in _DISPLAY:
        return _DISPLAY[key]
    used = {e for f in b["f"] for lp in f[2] for e, _ in lp}
    edges = [curve_points(b["e"][e], np.linspace(0, 1, 2 if b["e"][e][0] == "line" else 49)) for e in sorted(used)]
    P = np.concatenate(edges) if edges else np.array([b["s"][b["f"][0][0]][1][:3]])
    ext = []                                           # closed surfaces reach beyond their edges
    for si, _, _ in b["f"]:
        kind, d = b["s"][si]
        if kind == "sphere":
            ext.append(d[3])
        elif kind == "torus":
            ext.append(d[6] + d[7])
    h = max(float(np.linalg.norm(np.ptp(P, axis=0))), 2 * max(ext, default=0.0)) / 10
    faces = [f for f, _ in solid_facets(km, [(b, h)])[0]]
    Q = np.concatenate([np.array(lp) for f in faces for lp in f] + [P] * bool(edges))
    v, a = _measure(faces)
    if len(_DISPLAY) > 500:
        _DISPLAY.clear()
    out = _DISPLAY[key] = dict(faces=faces, edges=edges, lo=Q.min(axis=0), hi=Q.max(axis=0), volume=abs(v), area=a)
    return out


# ------------------------------------------------------------------------------------------- nodes on the surfaces

def _to_surfaces(surf, X, sets):
    """The points X[n] moved onto their surfaces (sets: node → a tuple of surface numbers): one surface – projected,
    more (an edge, a corner) – in turns."""
    by = {}
    for n, ks in sets.items():
        by.setdefault(ks, []).append(n)
    for ks, ns in by.items():
        ns = np.array(ns)
        q = X[ns].copy()
        for _ in range(1 if len(ks) == 1 else 60):
            q0 = q
            for k in ks:
                q = np.frombuffer(surf[k].project(np.ascontiguousarray(q).tobytes())).reshape(-1, 3)
            if np.abs(q - q0).max() < 1e-12:
                break
        X[ns] = q


def project_mesh(surf, X, T, tris, tri_surf, detj, edges):
    """The nodes of a mesh of flat facets moved onto the true surfaces: X – the nodes (changed in place), T – the
    TET10, tris (n×6: corners, midside nodes) lying on the surface tri_surf (n), detj(X, T) – det J at the Gauss
    points, edges – the node pairs of the TET10 edges. Elements turned inside out get straight edges, then the flat
    facets back. Returns (the number of the elements left on the flat facets, the part of the surface edges left straight)."""
    X0 = X.copy()
    edges = np.array(edges)

    def straighten(t):
        for k, (i, j) in enumerate(edges):
            X[t[:, 4 + k]] = 0.5 * (X[t[:, i]] + X[t[:, j]])
    cs, ms = {}, {}
    for (a, b, c, *m), k in zip(tris.tolist(), tri_surf.tolist()):
        for n in (a, b, c):
            cs.setdefault(n, set()).add(k)
        for n in m:
            ms.setdefault(n, set()).add(k)
    cs = {n: tuple(sorted(v)) for n, v in cs.items()}
    ms = {n: tuple(sorted(v)) for n, v in ms.items()}
    _to_surfaces(surf, X, cs)
    flat = np.zeros(len(X), bool)                      # corners left on the facets
    stiff = np.zeros(len(X), bool)                     # midside nodes left in the middle
    moved = X.copy()
    for step in range(40):
        X[:] = moved
        X[flat] = X0[flat]
        straighten(T)
        _to_surfaces(surf, X, {n: v for n, v in ms.items() if not stiff[n]})
        bad = (detj(X, T) <= 0).any(axis=1)
        if not bad.any():
            break
        t = T[bad]
        new = t[:, 4:][~stiff[t[:, 4:]]]
        new = new[[n in ms for n in new.tolist()]] if len(new) else new
        if len(new):
            stiff[new] = True
        else:
            flat[np.unique(t[:, :4])] = True
            stiff[np.unique(t[:, 4:])] = True
        if step > 30:
            flat[:] = True
            stiff[:] = True
    return int(flat[T[:, :4]].any(axis=1).sum()), float(stiff[list(ms)].mean()) if ms else 0.0
