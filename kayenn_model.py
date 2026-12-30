"""The model of a calculation as the user sees it (KAYENN FEM): elements (points, lines, surfaces, solids) with their own
properties, supports / loads / mesh refinements assigned to elements, their edges, faces and points, groups of
elements. No Qt. `compile_model` turns it into the input of kayenn_fem (a „layer” of properties per element).

The model (JSON, the file key „obliczenia”):
  ver 2, next – the number of the next element,
  els    – {id: {"g": "line" | "face" | "solid" | "cyl" | "brep" | "point", "p": geometry [m], "c": closed line,
            "role": "" | "pręty" | "płyty" | "bryły" | "otwory" | "okładziny" (only hands its loads over to the bars – kayenn_clad), the properties of the role (mat, sec, t …),
            "layer": the layer of the drawing (only for selecting), "src": the drawing, "key": [marks of its source],
            "own": {src, key, no} – the source of an element changed here (it no longer follows the drawing)}}
  sup    – {ref: {"fix": [6], "k": [6]}}      loads – [{"on": ref, "case": name, "v": [6]}]
  ref    – {ref: {"size", "radius"}}          groups – [{"name", "els": [id]}]
  mesh, cases, combos, auto_soil, buckling, file, units – as before.
A reference (ref): "12" – the element, "12/e3" – its 3rd edge, "12/v1" – its 1st point, "12/f2" – a face of a solid."""

import hashlib
import json
import math

import numpy as np

import kayenn_fem as K

VER = 2
STRUCT = ("pręty", "płyty", "bryły")
CLAD = "okładziny"
SURF = ("płyty", CLAD)                                 # the surfaces that take loads
WATER = "woda"                                         # a line – the water table of a soil section (the stability of a slope)
TIE = "zbrojenie gruntu"                               # a line – a geosynthetic, a nail, an anchor of a soil section (the stability of a slope)
ROLES_OF = {"line": ("pręty", WATER, TIE), "face": ("płyty", CLAD, "otwory"), "solid": ("bryły",), "cyl": ("bryły",),
            "brep": ("bryły",), "point": ()}
OWN_KEYS = ("g", "p", "c", "role", "layer", "src", "key", "no", "own")       # not the properties of a role


# assignments on places of the model beside the loads: {reference: …} – supports, refinement, the conditions of the flow of heat and water
# ([{field, kind, side, v, h, eps, tab}] – kayenn_field). Beside them m["temps"]: {element: {case: [ΔT, the difference of the faces]}}
MARKS = ("sup", "ref", "bc")


def _marks(m):
    return [k for k in MARKS if m.get(k)]


def new_model(case="Ciężar własny"):
    return dict(ver=VER, next=1, els={}, sup={}, loads=[], ref={}, groups=[],
                mesh=dict(size=0.5, quads=True, tol=0.001, order2=True), cases=[dict(name=case, gravity=1.0, kind="G")],
                combos=[], auto_soil=False, file="", units="")


def weight_case(m):
    """The load case with the self weight of the structure (None – no case has it)."""
    return next((c["name"] for c in m["cases"] if float(c.get("gravity") or 0)), None)


def set_weight(m, name):
    """The self weight – always the whole one – is in one load case only (None – in none)."""
    for c in m["cases"]:
        c["gravity"] = 1.0 if c["name"] == name else 0.0


def ids(m):
    """The numbers of the elements in their order (the order of the dict is lost in a sorted JSON)."""
    return sorted(m["els"], key=int)


def is_solid(e):
    return e["g"] in ("solid", "cyl", "brep")


def roles_for(e):
    """The roles an element can have (a closed line – also a plate or an opening, a surface – bars along its edges)."""
    if e["g"] == "line" and e.get("c"):
        return ("pręty", "płyty", CLAD, "otwory")
    if e["g"] == "face":
        return ("płyty", CLAD, "otwory", "pręty")
    return ROLES_OF[e["g"]]


def props(e):
    return {k: v for k, v in e.items() if k not in OWN_KEYS}


# ------------------------------------------------------------------------------------------------ geometry
def _pt(p):
    return [float(p[0]), float(p[1]), float(p[2])]


def _mark(kind, p):
    """The mark of a source entity: its geometry rounded to 0.01 mm (the same entity read again)."""
    def rnd(x):
        if isinstance(x, (list, tuple)):
            return [rnd(y) for y in x]
        return round(float(x), 5) + 0.0 if isinstance(x, (int, float)) and not isinstance(x, bool) else x
    if kind == "brep":
        p = [[q for q in p["v"]], [[e[0], e[1]] for e in p["e"]], [[s[0], s[1]] for s in p["s"]]]
    return hashlib.md5(json.dumps([kind, rnd(p)], ensure_ascii=False).encode()).hexdigest()[:16]


def elements_of(raw, path=""):
    """The entities of a drawing (kayenn_fem.read_drawing) → plain elements: geometry only, no roles."""
    out = []

    def add(g, p, layer, **kw):
        out.append(dict(g=g, p=p, role="", layer=str(layer), src=path, key=[_mark(g, p)], no=len(out), **kw))
    for layer, a, b in raw["lines"]:
        add("line", [_pt(a), _pt(b)], layer, c=False)
    for layer, pts, closed in raw["polys"]:
        add("line", [_pt(q) for q in pts], layer, c=bool(closed and len(pts) >= 3))
    for layer, loops in raw["faces"]:
        add("face", [[_pt(q) for q in lp] for lp in loops], layer)
    for layer, faces in raw.get("solids") or []:
        add("solid", [[[_pt(q) for q in lp] for lp in f] for f in faces], layer)
    for layer, a, b, r in raw.get("cyls") or []:
        add("cyl", [_pt(a), _pt(b), float(r)], layer)
    for layer, b in raw.get("breps") or []:
        add("brep", json.loads(json.dumps(b)), layer)
    for layer, p in raw["points"]:
        add("point", _pt(p), layer)
    return out


def _brep(e):
    import kayenn_brep as kb
    return kb.cylinder_brep(*e["p"]) if e["g"] == "cyl" else e["p"]


def edges(e):
    """[(points, closed)] of the edges of an element: the segments of a line, the sides of a surface, the edges of a
    solid (a curved one – a polyline)."""
    g, p = e["g"], e["p"]
    if g == "line":
        n = len(p)
        return [([p[i], p[(i + 1) % n]], False) for i in range(n if e.get("c") else n - 1)]
    if g == "face":
        return [([lp[i], lp[(i + 1) % len(lp)]], False) for lp in p for i in range(len(lp))]
    if g == "solid":
        out, seen = [], set()
        for f in p:
            for lp in f:
                for i in range(len(lp)):
                    a, b = lp[i], lp[(i + 1) % len(lp)]
                    k = tuple(sorted((tuple(round(x, 6) for x in a), tuple(round(x, 6) for x in b))))
                    if k not in seen:
                        seen.add(k)
                        out.append(([a, b], False))
        return out
    if g in ("cyl", "brep"):
        import kayenn_brep as kb
        out = []
        for E in _brep(e)["e"]:
            q = kb.curve_points(E, np.linspace(0, 1, 2 if E[0] == "line" else 49)).tolist()
            out.append((q, False))
        return out
    return []


def points(e):
    """The points of an element that can be chosen (ends, corners)."""
    g, p = e["g"], e["p"]
    if g == "point":
        return [p]
    if g == "line":
        return list(p)
    if g == "face":
        return [q for lp in p for q in lp]
    out, seen = [], set()
    if g == "solid":
        src = [q for f in p for lp in f for q in lp]
    elif g == "brep":
        src = p["v"]
    else:
        src = p[:2]
    for q in src:
        k = tuple(round(x, 6) for x in q)
        if k not in seen:
            seen.add(k)
            out.append(list(q))
    return out


def faces(e):
    """The flat faces of a solid with straight edges [[outer loop, holes …]] (for loads and supports)."""
    if e["g"] == "solid":
        return e["p"]
    if e["g"] == "brep":
        import kayenn_brep as kb
        b, out = e["p"], []
        for f in b["f"]:
            if b["s"][f[0]][0] == "plane" and all(b["e"][k][0] == "line" for lp in f[2] for k, _ in lp):
                out += kb.planar_faces(dict(b, f=[f]), 1.0)
        return out
    return []


def parse_ref(ref):
    """"12/e3" → ("12", "e", 3); "12" → ("12", "", 0)."""
    i, _, s = str(ref).partition("/")
    return (i, s[0], int(s[1:])) if s else (i, "", 0)


def ref_geo(m, ref):
    """The geometry of a reference: ("point", p) | ("line", points, closed) | ("face", loops) | ("solid", None) – None
    when there is no such element / edge / point."""
    i, s, n = parse_ref(ref)
    e = m["els"].get(i)
    if e is None:
        return None
    if not s:
        return {"point": lambda: ("point", e["p"]), "line": lambda: ("line", e["p"], bool(e.get("c"))),
                "face": lambda: ("face", e["p"])}.get(e["g"], lambda: ("solid", None))()
    lst = {"e": edges, "v": points, "f": faces}[s](e)
    if not 1 <= n <= len(lst):
        return None
    q = lst[n - 1]
    return ("line", q[0], q[1]) if s == "e" else ("point", q) if s == "v" else ("face", q)


# ------------------------------------------------------------------------------------------------ hinges
DOFS = ("ux", "uy", "uz", "φx", "φy", "φz")            # the end of a bar – in its local axes
RIGID, HINGE = -1.0, 0.0                                # a value of a direction (> 0 – a spring, kN/m, kNm/rad)


def hinge(e, at):
    """The connection of a bar at its node (the keys – see hinge_places): 6 values, or of an edge of a plate ("e3"): a value; None – rigid."""
    v = (e.get("rel") or {}).get(at)
    return v["k"] if isinstance(v, dict) else v


def hinge_type(e, at):
    """(the name of the kind of the hinge, does the bar go on through the node – free only against what it meets there)."""
    v = (e.get("rel") or {}).get(at)
    return (v.get("name"), bool(v.get("thru"))) if isinstance(v, dict) else (None, False)


def set_hinge(m, i, at, v, name=None, thru=False):
    """The connection of a bar at its node / of an edge of a plate: v None – rigid; name – its kind, thru – the bar goes on through the
    node, the connection is between it and the rest."""
    e = m["els"][i]
    rel = dict(e.get("rel") or {})
    if v is None or (isinstance(v, (list, tuple)) and all(float(x) < 0 for x in v)):
        rel.pop(at, None)
    else:
        v = [float(x) for x in v] if isinstance(v, (list, tuple)) else float(v)
        rel[at] = dict(k=v, **({"name": name} if name else {}), **({"thru": True} if thru else {})) if name or thru else v
    if rel:
        e["rel"] = rel
    else:
        e.pop("rel", None)


def hinge_places(m, i):
    """Where the element i can have hinges: [(its place, the point / the ends of the edge)]: "1", "2" – the ends of a bar, "v3" – its
    bend, "x7" ("x7.2" …) – where the element 7 crosses it (only those having a hinge; all – crossings), "e3" – an edge of a plate."""
    e = m["els"][i]
    if e.get("role") == "pręty" and e["g"] == "line":
        P, c = e["p"], bool(e.get("c"))
        out = [] if c else [("1", [P[0]]), ("2", [P[-1]])]
        out += [(f"v{n}", [q]) for n, q in enumerate(P, 1) if c or 1 < n < len(P)]
        cut = {}
        for at in e.get("rel") or {}:
            if at[0] == "x":
                j = at[1:].partition(".")[0]
                if j not in cut:
                    cut[j] = dict(crossings(m, i, [j]))
                if at in cut[j]:
                    out.append((at, [cut[j][at]]))
        return out
    if e.get("role") == "płyty" and e["g"] == "face":
        return [(f"e{n}", q) for n, (q, _) in enumerate(edges(e), 1)]
    return []


def boxes(m):
    """(the numbers of the bars and plates, their boxes n×6) – for crossings of many bars."""
    I = [i for i, e in m["els"].items() if e.get("role") == "pręty" and e["g"] == "line" or e.get("role") == "płyty" and e["g"] == "face"]
    B = np.array([np.concatenate([np.min(P, axis=0), np.max(P, axis=0)]) for P in (np.asarray(points(m["els"][i]), float) for i in I)])
    return I, B.reshape(-1, 6)


def crossings(m, i, with_=None, box=None):
    """The nodes of the bar i between its ends and bends, where other bars and plates meet it: [("x7", the point)] – in the order along the
    bar for every element. with_ – only these elements; box – boxes(m)."""
    e, tol = m["els"][i], _tol(m)
    P = np.asarray([*e["p"], e["p"][0]] if e.get("c") else e["p"], float)
    if with_ is None:
        I, B = box if box is not None else boxes(m)
        ok = np.all(B[:, :3] <= P.max(axis=0) + tol, axis=1) & np.all(B[:, 3:] >= P.min(axis=0) - tol, axis=1)
        with_ = [I[k] for k in np.nonzero(ok)[0]]
    mine, out, seen = np.asarray(e["p"], float), [], []
    for j in with_:
        x = m["els"].get(j)
        if j == i or x is None or x.get("role") not in ("pręty", "płyty"):
            continue
        got = []                                         # (the distance along the bar, the point)
        s0 = 0.0
        for a, b in zip(P[:-1], P[1:]):
            d, L = b - a, float(np.linalg.norm(b - a))
            if L < tol:
                continue
            u = d / L
            if x["g"] == "line":
                Q = np.asarray([*x["p"], x["p"][0]] if x.get("c") else x["p"], float)
                t = (Q - a) @ u                          # (its points lying on the bar)
                near = np.linalg.norm(Q - a - t[:, None] * u, axis=1) <= tol
                got += [(s0 + float(t[k]), a + t[k] * u) for k in np.nonzero(near & (t > 0) & (t < L))[0]]
                for c, f in zip(Q[:-1], Q[1:]):
                    n = np.cross(u, f - c)
                    nn = float(n @ n)
                    if nn < 1e-12 * max(float((f - c) @ (f - c)), 1e-12) or abs((c - a) @ n) > tol * math.sqrt(nn):
                        continue
                    t, w = float(np.cross(c - a, f - c) @ n) / nn, float(np.cross(c - a, u) @ n) / nn
                    if 0 < t < L and 0 <= w <= 1:
                        got.append((s0 + t, a + t * u))
            elif x["g"] == "face":
                c, n = K._plane(x["p"][0])[:2]
                h = float(u @ n)
                if abs(h) * L > tol:
                    t = float((c - a) @ n) / h
                    if 0 < t < L and _in_face(a + t * u, x["p"], n, tol):
                        got.append((s0 + t, a + t * u))
            s0 += L
        n = 0
        for _, q in sorted(got, key=lambda y: y[0]):
            if np.min(np.linalg.norm(mine - q, axis=1)) <= tol or any(k == j and np.linalg.norm(q - z) <= tol for k, z in seen):
                continue
            n += 1
            seen.append((j, q))
            out.append((f"x{j}" + (f".{n}" if n > 1 else ""), q.tolist()))
    return out


def _in_face(q, loops, n, tol):
    """Does the point q of its plane (the normal n) lie in a surface, its edges included."""
    k = int(np.argmax(np.abs(n)))
    ax, inside = [c for c in range(3) if c != k], False
    for lp in loops:
        A = np.asarray(lp, float)
        D = np.roll(A, -1, axis=0) - A
        t = np.clip(((q - A) * D).sum(axis=1) / np.maximum((D * D).sum(axis=1), 1e-30), 0, 1)
        if np.min(np.linalg.norm(A + t[:, None] * D - q, axis=1)) <= tol:
            return True
        x, y = A[:, ax[0]], A[:, ax[1]]
        x1, y1 = np.roll(x, -1), np.roll(y, -1)
        up = (y > q[ax[1]]) != (y1 > q[ax[1]])
        with np.errstate(divide="ignore", invalid="ignore"):
            inside ^= bool((up & (q[ax[0]] < (x1 - x) * (q[ax[1]] - y) / (y1 - y) + x)).sum() % 2)
    return inside


def _hinges_to(e, to):
    """The elements crossing a bar at its hinges renamed: to(number) → a number (None – the hinge goes with it)."""
    if any(k[0] == "x" for k in e.get("rel") or {}):
        out = {}
        for k, v in e["rel"].items():
            if k[0] == "x":
                j, dot, n = k[1:].partition(".")
                j = to(j)
                if j is None:
                    continue
                k = f"x{j}{dot}{n}"
            out[k] = v
        e["rel"] = out
        if not out:
            e.pop("rel")


def contact_places(m, i):
    """Where the solid i can have a contact instead of a rigid connection: ["all" – its whole surface, "f1" …]."""
    e = m["els"][i]
    return ["all"] + [f"f{n}" for n in range(1, len(faces(e)) + 1)] if e.get("role") == "bryły" else []


def contact(e, at):
    """The contact given in the place at of a solid: {mu, gap [mm]}; None – none given there (a face – as the whole surface)."""
    return (e.get("rel") or {}).get(at)


def set_contact(m, i, at, v):
    """The contact in a place of a solid: v – {mu, gap}, None – removed (a face follows the whole surface again)."""
    e = m["els"][i]
    rel = dict(e.get("rel") or {})
    if v is None:
        rel.pop(at, None)
    else:
        rel[at] = {k: float(v.get(k) or 0.0) for k in ("mu", "gap")}
    if at == "all":                                      # (the whole surface – also the faces given before)
        rel = {k: x for k, x in rel.items() if k == "all"}
    if rel:
        e["rel"] = rel
    else:
        e.pop("rel", None)


def _clean_hinges(m):
    for i, e in m["els"].items():
        if e.get("rel"):
            ok = {k for k, _ in hinge_places(m, i)} | set(contact_places(m, i))
            e["rel"] = {k: v for k, v in e["rel"].items() if k in ok}
            if not e["rel"]:
                del e["rel"]


# ------------------------------------------------------------------------------------------------ loads on parts of elements
# m["parts"]: [{"nr", "case", "on" – the element, "kind", "v" – 6 values, "w" – 3 values at the other end (varying)}] and
#   bar    "s": [from, to] – along the bar from its start [m] (to None – to its end)
#   force  "s": [where]
#   area   "p": the corners (None – the whole plate), "g": [a, b] – v at a, w at b (or "x" | "y" | "z" – across the area
#          along this axis), "plan": True – per area of the horizontal projection
#   line   "p": [a, b]
#   point  "p": [a]
#   map    on a plate or a bar: the pressures of a computed wind / snow (kayenn_envelope)
# Loads made from the cases of the project: "src" (see kayenn.pyw).
PART_ROLE = {"bar": "pręty", "force": "pręty", "area": "płyty", "line": "płyty", "point": "płyty"}
PART_UNIT = {"bar": "kN/m", "force": "kN", "area": "kN/m²", "line": "kN/m", "point": "kN", "map": "kN/m²"}


def parts(m, case=None, on=None):
    return [x for x in m.get("parts") or () if (case is None or x["case"] == case) and (on is None or x["on"] in on)]


def _takes(e, kind):
    """Can the element carry a load on a part of this kind?"""
    r = "płyty" if e.get("role") == CLAD else e.get("role")
    return r == PART_ROLE[kind] if kind != "map" else r in ("pręty", "płyty")


def part(m, nr):
    return next((x for x in m.get("parts") or () if x["nr"] == int(nr)), None)


def add_part(m, on, case, kind, v, **kw):
    """A load on a part of an element; returns it (FemError – a wrong place)."""
    e = m["els"].get(on)
    if e is None or not _takes(e, kind):
        raise K.FemError("to obciążenie można położyć tylko na " + ("pręcie" if PART_ROLE.get(kind) == "pręty" else "płycie albo na okładzinie"))
    x = dict(nr=1 + max((y["nr"] for y in m.get("parts") or ()), default=0), on=on, case=case, kind=kind,
             v=[float(c or 0) for c in (list(v) + [0] * 6)[:6]])
    x.update({k: json.loads(json.dumps(c)) for k, c in kw.items() if c is not None})
    check_part(m, x)
    m.setdefault("parts", []).append(x)
    return x


def check_part(m, x):
    e, tol = m["els"][x["on"]], _tol(m)
    if x["kind"] == "map":
        return
    if x["kind"] in ("bar", "force"):
        L, s = length(e["p"], e.get("c")), x["s"]
        if x["kind"] == "force" and not -tol <= s[0] <= L + tol:
            raise K.FemError(f"pręt {x['on']} ma długość {K_num(L)} m – siła leżałaby poza nim")
        if x["kind"] == "bar" and not (s[0] >= -tol and part_span(e, x)[1] - part_span(e, x)[0] > tol):
            raise K.FemError(f"odcinek obciążenia musi leżeć na pręcie (jego długość to {K_num(L)} m)")
        return
    P = x.get("p")
    if x["kind"] == "point" and e["role"] == CLAD and any(x["v"][3:]):
        raise K.FemError("okładzina nie przenosi momentów – przyłóż moment do pręta")
    if P is None:
        return
    c, n, u, w, _ = K._plane([q for lp in e["p"] for q in lp])
    if x["kind"] == "area":
        if len(P) < 3 or area([P]) < tol * tol or _crosses(P):
            raise K.FemError("obszar obciążenia musi mieć co najmniej trzy różne narożniki, a jego boki nie mogą się przecinać")
        if x.get("plan"):
            if abs(n[2]) < 1e-3:
                raise K.FemError("obciążenia na rzut poziomy nie można położyć na pionowej płycie")
            return
    if max(abs(float((np.asarray(q, float) - c) @ n)) for q in P) > 10 * tol:
        raise K.FemError(f"obciążenie musi leżeć w płaszczyźnie płyty {x['on']}")


def K_num(x):
    return f"{x:.3f}".rstrip("0").rstrip(".").replace(".", ",")


def part_span(e, x):
    """(from, to) of a load on a part of a bar, within the bar."""
    L = length(e["p"], e.get("c"))
    s = x["s"]
    return max(float(s[0]), 0.0), min(L if s[1] is None else float(s[1]), L)


def part_poly(e, x):
    """The corners of the loaded area (on the plate)."""
    if x.get("p") is None:
        return e["p"][0]
    if not x.get("plan"):
        return x["p"]
    c, n, _, _, _ = K._plane(e["p"][0])                      # (an area in plan – put on the plate)
    return [[q[0], q[1], float(c[2] - (n[0] * (q[0] - c[0]) + n[1] * (q[1] - c[1])) / n[2])] for q in x["p"]]


def part_grad(x, P):
    """The points between which a load varies linearly (None – constant)."""
    g = x.get("g")
    if x.get("w") is None or g is None:
        return None
    if isinstance(g, str):
        k = "xyz".index(g)
        a, b = min(P, key=lambda q: q[k]), max(P, key=lambda q: q[k])
        lo = [0.0, 0.0, 0.0]
        hi = list(lo)
        lo[k], hi[k] = a[k], b[k]
        return None if hi[k] - lo[k] < 1e-9 else [lo, hi]
    return g


def part_value(x, P, q):
    """The load (3 values) of an area at the point q."""
    v = np.asarray(x["v"][:3], float)
    g = part_grad(x, P)
    if g is None:
        return v
    a, d = np.asarray(g[0], float), np.subtract(g[1], g[0])
    return v + (np.asarray(x["w"], float) - v) * float(np.subtract(q, a) @ d) / float(d @ d)


def part_total(m, x):
    """The resultant force of a load on a part [kN] (openings of the plate not taken out)."""
    e = m["els"][x["on"]]
    v = np.asarray(x["v"][:3], float)
    if x["kind"] in ("force", "point"):
        return v
    if x["kind"] == "map":
        from kayenn_envelope import map_values
        _, q, a = map_values(x)
        return q.sum(axis=0) * length(e["p"], e.get("c")) / x["n"][0] if a is None else a @ q
    if x["kind"] in ("bar", "line"):
        w = np.asarray(x["w"], float) if x.get("w") else v
        s = part_span(e, x) if x["kind"] == "bar" else (0.0, math.dist(*x["p"]))
        return (v + w) / 2 * (s[1] - s[0])
    P = part_poly(e, x)
    c, n, u, v, _ = K._plane(e["p"][0])
    f = lambda Q: np.column_stack([(np.asarray(Q, float) - c) @ u, (np.asarray(Q, float) - c) @ v])
    k = abs(float(n[2])) if x.get("plan") else 1.0
    out = np.zeros(3)
    q, o = f(P), _tris(f(e["p"][0]))
    whole = x.get("p") is None
    if e["role"] == CLAD and len(e["p"]) > 1:            # (the openings of a cladding take nothing)
        o, whole = _tris(f(e["p"][0]), [f(h) for h in e["p"][1:]]), False
    for a in _tris(q):                                   # the area ∩ the plate, both cut into triangles
        for T in [a] if whole else [clip_convex(a, b) for b in o]:
            T = np.asarray(T, float).reshape(-1, 2)
            for j in range(1, len(T) - 1):
                d, g = T[j] - T[0], T[j + 1] - T[0]
                m_ = (T[0] + T[j] + T[j + 1]) / 3
                out += abs(d[0] * g[1] - d[1] * g[0]) / 2 * k * part_value(x, P, c + m_[0] * u + m_[1] * v)
    return out


def _tris(P, holes=()):
    """A flat polygon (2D) as triangles."""
    P = np.asarray(P, float)
    if not len(holes) and (len(P) == 3 or is_convex(P)):
        return [P[[0, j, j + 1]] for j in range(1, len(P) - 1)]
    from ezdxf.math.triangulation import mapbox_earcut_2d
    return [np.array([(p[0], p[1]) for p in t], float) for t in mapbox_earcut_2d([tuple(p) for p in P.tolist()],
                                                                                    [[tuple(p) for p in h.tolist()] for h in holes] or None)]


def move_part(x, T):
    if x.get("p") is not None:
        x["p"] = _apply(T, x["p"])
    if isinstance(x.get("g"), list):
        x["g"] = _apply(T, x["g"])
    if x["kind"] == "map" and x.get("o"):
        o, u, v = _apply(T, [x["o"], np.add(x["o"], x["du"]).tolist(), np.add(x["o"], x["dv"]).tolist()])
        x.update(o=list(o), du=np.subtract(u, o).tolist(), dv=np.subtract(v, o).tolist())


def _stage_refs(m, els=None, sup=None):
    """The stages of construction (K.stage_states): every element i named there replaced by els(i) – a list, every support r – by sup(r)."""
    for s in m.get("stages") or ():
        for k, f in (("add", els), ("del", els), ("sup_add", sup), ("sup_del", sup)):
            if f and s.get(k):
                s[k] = list(dict.fromkeys(x for r in s[k] for x in f(r)))
        if els and s.get("pull"):
            s["pull"] = {x: v for i, v in s["pull"].items() for x in els(i)}


def _clean_stages(m):
    if not m.get("stages"):
        return
    names = {c["name"] for c in m["cases"]}
    _stage_refs(m, lambda i: [i] if (m["els"].get(i) or {}).get("role") in STRUCT else [], lambda r: [r] if r in m["sup"] else [])
    for s in m["stages"]:
        s["cases"] = {k: v for k, v in (s.get("cases") or {}).items() if k in names}
        s["off"] = [k for k in s.get("off") or () if k in names]
        s["pull"] = {i: v for i, v in (s.get("pull") or {}).items() if m["els"][i]["role"] == "pręty"}


def stage_states(m):
    """What is there in every stage of construction (K.stage_states) – the numbers of the elements, the places of the supports."""
    return K.stage_states(m.get("stages"), [i for i in ids(m) if m["els"][i].get("role") in STRUCT], list(m["sup"]))


def new_stage(m, name=""):
    """One more stage at the end; the first one – with the self weight."""
    st = m.setdefault("stages", [])
    used = {s["name"] for s in (*st, *m["cases"], *(m.get("combos") or ()))}     # (the results are found by their names)
    n = len(st) + 1
    while not name or name in used:
        name = f"Etap {n}"
        n += 1
    w = weight_case(m)
    st.append(dict(name=name, add=[], cases={w: 1.0} if w and not st else {}, off=[], sup_add=[], sup_del=[], pull={}, zero=False, **{"del": []}))
    return st[-1]


def stage_change(m, k, els=(), sup=(), on=None):
    """The elements / supports in the stage k (from 0): on True – they come, False – they go, None – no change there."""
    s = m["stages"][k]
    for a, b, refs in (("add", "del", els), ("sup_add", "sup_del", sup)):
        for r in refs:
            for q in (a, b):
                s[q] = [x for x in s.get(q) or () if x != r]
            if on is not None:
                s[a if on else b].append(r)


def stage_load(m, k, case, v):
    """The factor of a load case acting from the stage k on (0 – it does not act); kept as a change to the stage before."""
    s, was = m["stages"][k], stage_states(m)[k - 1]["cases"].get(case) if k else None
    s["cases"], s["off"] = dict(s.get("cases") or {}), [c for c in s.get("off") or () if c != case]
    s["cases"].pop(case, None)
    if v and v != was:
        s["cases"][case] = float(v)
    elif not v and was is not None:
        s["off"].append(case)


def _clean_parts(m):
    if m.get("parts"):
        def ok(x):
            e = m["els"].get(x["on"])
            if e is None or not _takes(e, x["kind"]):
                return False
            if x["kind"] == "map":
                return (e["role"] in SURF) == bool(x.get("o"))
            if x["kind"] == "force":
                return x["s"][0] <= length(e["p"], e.get("c")) + _tol(m)
            if x["kind"] == "bar":
                a, b = part_span(e, x)
                return b - a > _tol(m)
            return True
        m["parts"] = [x for x in m["parts"] if ok(x)]
    if not m.get("parts"):
        m.pop("parts", None)
    if m.get("codes"):                                    # (snow and wind of the project – nothing of it left)
        have = {x.get("src") for x in m.get("parts") or ()}
        m["codes"] = [r for r in m["codes"] if r["id"] in have]
    if not m.get("codes"):
        m.pop("codes", None)


def _part_pieces(m, x, spans, L):
    """A load on a part of a bar that is now several bars: spans – [(the new bar, its start and end along the old one)]."""
    out = []
    if x.get("w") and x.get("f"):                        # (other values at the ends of the pieces)
        x = {k: q for k, q in x.items() if k != "f"}
    v = np.asarray(x["v"][:3], float)
    if x["kind"] == "map":
        from kayenn_envelope import cut_map
        return [cut_map(x, n, a, b, L) for n, a, b in spans]
    if x["kind"] == "force":
        for n, a, b in spans:
            if a - 1e-6 <= x["s"][0] <= b + 1e-6:
                return [dict(json.loads(json.dumps(x)), on=n, s=[x["s"][0] - a])]
        return []
    s0, s1 = float(x["s"][0]), L if x["s"][1] is None else float(x["s"][1])
    w = np.asarray(x["w"], float) if x.get("w") else v
    for n, a, b in spans:
        lo, hi = max(s0, a), min(s1, b)
        if x.get("w") is None and x["s"][1] is None and b >= L - 1e-6:
            hi = b
        if hi - lo <= _tol(m):
            continue
        at = lambda s: (v + (w - v) * (s - s0) / (s1 - s0)).tolist()
        y = dict(json.loads(json.dumps(x)), on=n, s=[lo - a, None if hi >= b - 1e-9 else hi - a])
        if x.get("w"):
            y["v"], y["w"] = at(lo) + y["v"][3:], at(hi)
        out.append(y)
    return out


def _new_parts(m, new):
    """Copies of loads on parts put into the model with their own numbers."""
    n = 1 + max((y["nr"] for y in m.get("parts") or ()), default=0)
    for k, x in enumerate(new):
        x["nr"] = n + k
        m.setdefault("parts", []).append(x)


REF_UNIT = {"point": "kN", "line": "kN/m", "face": "kN/m²"}


def length(pts, closed=False):
    P = np.asarray(pts, float)
    if closed:
        P = np.vstack([P, P[:1]])
    return float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())


def area(loops):
    """The area of a flat surface with holes."""
    def one(lp):
        P = np.asarray(lp, float)
        return float(np.linalg.norm(np.cross(P - P[0], np.roll(P, -1, axis=0) - P[0]).sum(axis=0))) / 2
    return one(loops[0]) - sum(one(lp) for lp in loops[1:])


def all_points(m):
    """Every point of the geometry (for the box of the model)."""
    out = []
    for e in m["els"].values():
        if e["g"] == "cyl":
            a, b, r = np.asarray(e["p"][0]), np.asarray(e["p"][1]), e["p"][2]
            u = (b - a) / max(float(np.linalg.norm(b - a)), 1e-30)
            s = r * np.sqrt(np.maximum(1 - u * u, 0))
            out += [(a - s).tolist(), (a + s).tolist(), (b - s).tolist(), (b + s).tolist()]
        elif e["g"] == "brep":
            out += [q for E, _ in edges(e) for q in E]
        else:
            out += points(e)
    return out


# ------------------------------------------------------------------------------------------------ changes
def add(m, e):
    i = str(m["next"])
    m["next"] += 1
    m["els"][i] = e
    return i


def _spot(pts):
    if len(pts) == 1:
        x, y, z = pts[0]
        return ((round(float(x), 5) + 0.0, round(float(y), 5) + 0.0, round(float(z), 5) + 0.0),)
    return tuple(sorted(tuple([round(float(c), 5) + 0.0 for c in q]) for q in pts))


def places(m):
    """{the place of a point / a straight edge: its first reference} – several elements meeting at a point or an edge
    share one assignment there."""
    at = {}
    for i in ids(m):
        e = m["els"][i]
        if e["g"] == "point":
            at.setdefault(_spot([e["p"]]), i)
            continue
        for n, q in enumerate(points(e), 1):
            at.setdefault(_spot([q]), f"{i}/v{n}")
        ed = edges(e)
        for n, (q, _) in enumerate(ed, 1):
            if len(q) == 2:
                at.setdefault(_spot(q), i if e["g"] == "line" and len(ed) == 1 else f"{i}/e{n}")
    return at


def _place(m, ref):
    q = ref_geo(m, ref)
    if q is None or q[0] not in ("point", "line") or q[0] == "line" and (len(q[1]) != 2 or q[2]):
        return None
    return _spot([q[1]] if q[0] == "point" else q[1])


def canon(m, refs):
    """The references with the points and edges shared by several elements named once (by the first element)."""
    at = places(m)
    return list(dict.fromkeys(at.get(_place(m, r), r) for r in refs))


def joined(m, vals):
    """Places with equal values that make one place: {reference: value (hashable)} → [[references]] in the order given – surfaces of one
    plane with a common piece of the boundary; straight lines one after another (overlapping ones stay apart: their loads add up)."""
    P = K.np
    refs = list(vals)
    up = {r: r for r in refs}

    def root(a):
        while up[a] != a:
            up[a] = up[up[a]]
            a = up[a]
        return a

    def side(d):
        """A direction and its opposite – one."""
        k = next((k for k in range(3) if abs(d[k]) > 1e-6), 0)
        return -d if d[k] < 0 else d
    key = lambda x, n: tuple(round(float(c), n) + 0.0 for c in x)
    segs = {}
    for r in refs:
        q = ref_geo(m, r)
        if q is None or q[0] not in ("line", "face"):
            continue
        if q[0] == "line":
            if len(q[1]) != 2 or q[2]:
                continue
            what, L = ("line",), [q[1]]
        else:
            try:
                n = side(P.asarray(K._plane(q[1][0])[1], float))
            except Exception:                            # (no plane)
                continue
            what = ("face", key(n, 3), round(float(P.asarray(q[1][0][0], float) @ n), 2) + 0.0)
            L = [(a, b) for lp in q[1] for a, b in zip(lp, list(lp[1:]) + [lp[0]])]
        for a, b in L:
            a, b = P.asarray(a, float), P.asarray(b, float)
            l = float(P.linalg.norm(b - a))
            if l < 1e-6:
                continue
            d = side((b - a) / l)
            s, t = sorted((float(a @ d), float(b @ d)))
            segs.setdefault((vals[r], what, key(d, 3), key(a - (a @ d) * d, 2)), []).append((s, t, r))
    for (_, what, _, _), L in segs.items():
        L.sort(key=lambda x: x[:2])
        for i, (s, t, a) in enumerate(L):
            for s2, t2, b in L[i + 1:]:
                if s2 > t + 1e-3:
                    break
                common = min(t, t2) - s2
                if common > 1e-3 if what[0] == "face" else common <= 1e-3:
                    up[root(b)] = root(a)
    out = {}
    for r in refs:
        out.setdefault(root(r), []).append(r)
    return list(out.values())


def bounded(m, refs):
    """The plates with every edge among the references (edges chosen instead of the plates)."""
    at = {_place(m, r) for r in refs} - {None}
    return [i for i in ids(m) if m["els"][i].get("role") in ("płyty", CLAD) and m["els"][i]["g"] == "face" and
            all(_spot(q) in at for q, _ in edges(m["els"][i]))] if at else []


def _segments(m, els, roles):
    """[(reference, both ends)] of the straight edges of the elements with one of the functions."""
    out = []
    for i in els:
        e = m["els"][i]
        if e.get("role") in roles and e["g"] != "point":
            ed = edges(e)
            out += [(i if e["g"] == "line" and len(ed) == 1 else f"{i}/e{n}", q) for n, (q, _) in enumerate(ed, 1) if len(q) == 2]
    return out


def remove(m, which, remember=True):
    """Elements removed with everything assigned to them; an assignment on a point or an edge shared with an element that
    stays – moved to it, but a support given to elements ("own" – their functions) goes with the last of them there.
    remember – the entities of the drawing do not come back when it is read again. Returns the places whose supports stay."""
    which = {i for i in which if i in m["els"]}
    here = places(dict(m, els={i: m["els"][i] for i in which}))
    sups = {r: p for r, p in ((r, _place(m, r)) for r in m["sup"]) if p in here}
    lines, tol = [], _tol(m)                             # the supports of edges given to elements that lie on them (whole or their parts)
    inside = lambda q, a, b: all(_on_seg(c, a, b, tol) for c in q)
    for r, v in m["sup"].items():
        q = ref_geo(m, r)
        if v.get("own") and q and q[0] == "line" and len(q[1]) == 2 and any(inside(z, *q[1]) for _, z in _segments(m, which, v["own"])):
            lines.append((r, q[1]))
    used = {r for k in _marks(m) for r in m[k]} | {x["on"] for x in m["loads"]}
    lost = {r: _place(m, r) for r in used if parse_ref(r)[0] in which}
    for i in which:
        e = m["els"].pop(i)
        key = e.get("key") or (e.get("own") or {}).get("key")
        if remember and key:
            m.setdefault("skip", []).extend(key)
    for e in m["els"].values():
        _clad_bars(e, lambda b: [] if b in which else [b])
    for r, q in lines:
        v = m["sup"][r]
        rest = [(n, z) for n, z in _segments(m, ids(m), v["own"]) if inside(z, *q)]
        if any(_spot(z) == _spot(q) for _, z in rest):
            continue
        m["sup"].pop(r)                                  # (only under those that stay)
        for n, _ in rest:
            m["sup"].setdefault(n, json.loads(json.dumps(v)))
        _stage_refs(m, sup=lambda x: [n for n, _ in rest] if x == r else [x])
    left = {}                                            # {a function: the places of the elements that stay}
    for r, p in sups.items():
        own = m["sup"].get(r, {}).get("own")
        for role in own or ():
            if role not in left:
                left[role] = places(dict(m, els={i: e for i, e in m["els"].items() if e.get("role") == role}))
        if own and not any(p in left[role] for role in own):
            m["sup"].pop(r)
    if any(v is not None for v in lost.values()):
        at = places(m)
        to = {r: at[v] for r, v in lost.items() if v in at}
        for k in _marks(m):
            for r, n in to.items():
                if r in m[k]:
                    m[k].setdefault(n, m[k][r])
        for x in m["loads"]:
            x["on"] = to.get(x["on"], x["on"])
        _stage_refs(m, sup=lambda r: [to.get(r, r)])
    clean(m)
    there = {_place(m, r) for r in m["sup"]}
    return [p for p in sups.values() if p in there]


def clean(m):
    """References to elements that are gone dropped; empty groups too."""
    ok = {}

    def good(ref):
        if ref not in ok:
            ok[ref] = ref_geo(m, ref) is not None
        return ok[ref]
    for k in _marks(m):
        m[k] = {r: v for r, v in m[k].items() if good(r)}
    m["loads"] = [x for x in m["loads"] if good(x["on"])]
    if m.get("temps"):
        m["temps"] = {i: v for i, v in m["temps"].items() if i in m["els"]}
    for g in m["groups"]:
        g["els"] = [i for i in g["els"] if i in m["els"]]
    m["groups"] = [g for g in m["groups"] if g["els"]]
    _clean_hinges(m)
    _clean_parts(m)
    _clean_stages(m)
    if m.get("rc"):
        from kayenn_rc import clean as clean_rc
        clean_rc(m)
    if m.get("rcb"):
        from kayenn_rcbar import clean as clean_rcb
        clean_rcb(m)
    for k in ("steel", "timber"):
        if m.get(k):
            from importlib import import_module
            import_module("kayenn_" + k).clean(m)


def set_role(m, which, role):
    """The role of the elements; the properties – the defaults of the role. Closed lines made plates: those lying inside
    another one of the same plane become its openings (one element with holes). Returns the elements that have the
    role now."""
    which = [i for i in which if i in m["els"]]
    if role:
        which = [i for i in which if role in roles_for(m["els"][i])]
    if role in SURF:
        loops = {i: m["els"][i]["p"] for i in which if m["els"][i]["g"] == "line"}
        if loops:
            tol = float(m["mesh"].get("tol", 0.001) or 0.001)
            for i, lp in loops.items():
                if K._plane(lp)[4] > 10 * tol:
                    raise K.FemError(f"kontur elementu {i} nie jest płaski – {'płyta' if role == 'płyty' else 'okładzina'} musi leżeć w jednej płaszczyźnie")
            who = {id(lp): i for i, lp in loops.items()}
            for outer, holes in K.plate_regions(list(loops.values()), tol):
                i = who[id(outer)]
                e = m["els"][i]
                e.pop("c", None)
                e.update(g="face", p=[outer] + holes)
                for h in holes:
                    j = who[id(h)]
                    e["key"] = list(e.get("key") or []) + list(m["els"][j].get("key") or [])
                    del m["els"][j]
            which = [i for i in which if i in m["els"]]
            clean(m)
    for i in which:
        e = m["els"][i]
        if e.get("role", "") == role:
            continue
        if role == "otwory" and e["g"] == "line":
            e.pop("c", None)
            e.update(g="face", p=[e["p"]])
        if role == "pręty" and e["g"] == "face":
            e.update(g="line", p=e["p"][0], c=True)
        mesh = e.get("mesh")
        for k in props(e):
            del e[k]
        e["role"] = role
        if role:
            e.update({k: v for k, v in K.layer_defaults(role).items() if k != "role"})
            if mesh and role in STRUCT:
                e["mesh"] = mesh
    clean(m)
    return which


def _scaled(e, f):
    """The geometry in another unit (a curved solid – as it is)."""
    def go(p):
        return [go(q) for q in p] if isinstance(p, (list, tuple)) else round(float(p) * f, 9)
    return e["p"] if e["g"] == "brep" else go(e["p"])


def reimport(m, new, path, scale=1.0):
    """The drawing `path` read again (or for the first time): the elements that are still there keep their number and
    everything assigned; new ones are added, those gone from the drawing removed. scale – the new unit of the
    drawing against the old one (the elements then matched by their order). Returns (kept, added, removed)."""
    old = {}
    by_no = {}
    for i in ids(m):
        e = m["els"][i]
        if e.get("src") != path:
            continue
        for k in e.get("key") or []:
            old.setdefault(k, []).append(i)
        by_no[e.get("no")] = i
    mine = [i for i in ids(m) if m["els"][i].get("src") == path]
    if not mine:
        marks = {k for e in new for k in e["key"]}
        m["skip"] = [k for k in m.get("skip") or [] if k not in marks]
    skip = list(m.get("skip") or [])                     # (removed in the program – they do not come back)
    own = {i: e["own"] for i, e in m["els"].items() if (e.get("own") or {}).get("src") == path}
    if abs(scale - 1.0) > 1e-9:                          # (the elements changed here – the new unit too)
        by_own = {o.get("no"): o for o in own.values() if len(o["key"]) == 1}
        for i in own:
            m["els"][i]["p"] = _scaled(m["els"][i], scale)
        for e in new:
            if e["no"] in by_own:
                by_own[e["no"]]["key"] = list(e["key"])
    skip += [k for o in own.values() for k in o["key"]]
    seen, added = set(), 0
    if abs(scale - 1.0) > 1e-9 and len(new) >= len(mine):
        for e in new:
            i = by_no.get(e["no"])
            if i is not None and m["els"][i]["g"] == e["g"] and len(m["els"][i].get("key") or []) == 1:
                m["els"][i].update({k: e[k] for k in ("p", "layer", "key", "no")})
                seen.add(i)
            elif e["key"][0] in skip:
                skip.remove(e["key"][0])
            else:
                add(m, e)
                added += 1
    else:
        hit = {}                                       # element → its source marks found
        rest = []
        for e in new:
            lst = old.get(e["key"][0])
            if lst:
                i = lst.pop(0)
                hit[i] = hit.get(i, 0) + 1
                m["els"][i]["layer"] = e["layer"]
                if len(m["els"][i].get("key") or []) == 1:
                    m["els"][i]["no"] = e["no"]
            elif e["key"][0] in skip:
                skip.remove(e["key"][0])
            else:
                rest.append(e)
        seen = {i for i, n in hit.items() if n >= len(m["els"][i].get("key") or [1])}
        for i in set(hit) - seen:                      # (one of the openings of a plate changed – the contours again)
            for e in new:
                if e["key"][0] in m["els"][i]["key"]:
                    rest.append(e)
        for e in sorted(rest, key=lambda e: e["no"]):
            add(m, e)
            added += 1
    gone = [i for i in mine if i not in seen]
    remove(m, gone, remember=False)
    return len(seen), added, len(gone)


def similar(m, which, how):
    """The elements like the chosen ones: how – "layer" (the layer of the drawing), "role" (the role and the kind of the
    geometry), "props" (the role, the material, the section / thickness), "parallel" (lines of the same direction,
    surfaces of parallel planes), "size" (the same length / area ± 1 %)."""
    def sig(e):
        g = "solid" if is_solid(e) else e["g"]
        if how == "layer":
            return e.get("layer")
        if how == "role":
            return (g, e.get("role"))
        if how == "props":
            return (e.get("role"), json.dumps({k: v for k, v in props(e).items() if k != "mesh"}, sort_keys=True))
        if how == "parallel":
            if g == "line":
                d = np.subtract(e["p"][1], e["p"][0])
            elif g == "face":
                d = K._plane(e["p"][0])[1]
            else:
                return (g,)
            d = np.asarray(d, float) / max(float(np.linalg.norm(d)), 1e-30)
            k = int(np.argmax(np.abs(d)))
            return (g, *(np.round(d * np.sign(d[k]), 3) + 0.0).tolist())
        return None
    if how == "size":
        def size(e):
            return length(e["p"], e.get("c")) if e["g"] == "line" else area(e["p"]) if e["g"] == "face" else None
        want = [(m["els"][i]["g"], size(m["els"][i])) for i in which]
        out = []
        for i in ids(m):
            s, g = size(m["els"][i]), m["els"][i]["g"]
            if i in which or any(g == g0 and s is not None and s0 is not None and abs(s - s0) <= 0.01 * s0
                                 for g0, s0 in want):
                out.append(i)
        return out
    want = {sig(m["els"][i]) for i in which}
    return [i for i in ids(m) if sig(m["els"][i]) in want]


# ------------------------------------------------------------------------------------------------ drawing and editing
def _tol(m):
    return max(float(m["mesh"].get("tol", 0.001) or 0.001), 1e-6)


def shift(v):
    """A transformation (R, t): x → R·x + t."""
    return np.eye(3), np.asarray(v, float)


def turn(at, axis, deg):
    """The turn by deg [°] about the axis through the point `at`."""
    k = np.asarray(axis, float)
    k = k / np.linalg.norm(k)
    a = math.radians(deg)
    X = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    R = np.eye(3) + math.sin(a) * X + (1 - math.cos(a)) * X @ X
    return R, np.asarray(at, float) - R @ np.asarray(at, float)


def mirror(at, normal):
    """The reflection in the plane through `at` with the given normal."""
    n = np.asarray(normal, float)
    n = n / np.linalg.norm(n)
    return np.eye(3) - 2 * np.outer(n, n), 2 * float(n @ np.asarray(at, float)) * n


def _apply(T, p):
    if isinstance(p[0], (list, tuple)):
        return [_apply(T, q) for q in p]
    return [round(float(c), 9) + 0.0 for c in T[0] @ np.asarray(p, float) + T[1]]


def _brep_moved(b, T):
    """A boundary representation (kayenn_brep) turned / shifted / mirrored."""
    R, t = T
    flip = np.linalg.det(R) < 0

    def P(a):
        return (np.asarray(a, float).reshape(-1, 3) @ R.T + t).ravel().tolist()

    def D(a):
        return (np.asarray(a, float).reshape(-1, 3) @ R.T).ravel().tolist()

    def poles(a):
        q = np.array(a, float).reshape(-1, 4)
        q[:, :3] = q[:, :3] @ R.T + t
        return q.ravel().tolist()

    def surf(k, d):
        if k == "nurbs":
            n = 4 + int(d[2]) + int(d[3])
            return [k, list(d[:n]) + poles(d[n:])]
        v = {"plane": 6, "cone": 9, "sphere": 3, "torus": 6}[k]
        return [k, P(d[:3]) + D(d[3:v]) + list(d[v:])]

    def edge(e):
        k, d = e[0], e[1]
        if k == "nurbs":
            n = 3 + int(d[1])
            q = list(d[:n]) + poles(d[n:])
        else:
            q = P(d) if k == "line" else P(d[:3]) + D(d[3:])
        return [k, q] + list(e[2:])

    def face(f):
        lps = f[2]
        if flip:
            lps = [[[k, int(not back)] for k, back in reversed(lp)] for lp in lps]
        return [f[0], int(bool(f[1]) != (flip and b["s"][f[0]][0] == "nurbs")), lps]
    return dict(b, s=[surf(k, d) for k, d in b["s"]], e=[edge(e) for e in b["e"]], v=[P(v) for v in b["v"]],
                f=[face(f) for f in b["f"]])


def _moved(e, T):
    """The geometry of an element after a transformation."""
    if e["g"] == "brep":
        return _brep_moved(e["p"], T)
    if e["g"] == "cyl":
        return [_apply(T, e["p"][0]), _apply(T, e["p"][1]), e["p"][2]]
    return _apply(T, e["p"])


SYMMETRIC = ("prostokąt", "koło", "rura", "dwuteownik", "rura prostokątna")


def _turn_section(e, p0, T):
    """The section of a bar turns with it: the angle about its axis such that the local z axis follows (in a mirror
    image – the eccentricity ey to the other side)."""
    if e.get("role") == CLAD and e.get("span"):
        e["span"] = [round(float(c), 9) + 0.0 for c in T[0] @ np.asarray(e["span"], float)]
    if e.get("role") != "pręty" or e["g"] != "line":
        return
    A0 = K.frame_axes(p0[0], p0[1], math.radians(float(e.get("angle", 0.0) or 0.0)))[0]
    A1 = K.frame_axes(e["p"][0], e["p"][1])[0]
    z = T[0] @ A0[2]
    a = math.degrees(math.atan2(-float(z @ A1[1]), float(z @ A1[2])))
    typ = (e.get("sec") or {}).get("typ", "prostokąt")
    ecc = any(float(e.get(k, 0.0) or 0.0) for k in ("ey", "ez"))
    if typ in SYMMETRIC and not ecc:
        a = 0.0 if typ in ("koło", "rura") else (a + 90 - 1e-7) % 180 - 90 + 1e-7
    a = round(a, 6) + 0.0
    if abs(a - float(e.get("angle", 0.0) or 0.0)) > 1e-6:
        e["angle"] = a
    if np.linalg.det(T[0]) < 0 and float(e.get("ey", 0.0) or 0.0):
        e["ey"] = -float(e["ey"])


def _own(e):
    """An element changed here no longer follows the drawing: reading the drawing again leaves it as it is (and does not
    bring the original back)."""
    if e.get("key"):
        e["own"] = dict(src=e.get("src") or "", key=e.pop("key"), no=e.pop("no", None))
        e["src"] = ""


def _used(m):
    return list(dict.fromkeys([r for k in _marks(m) for r in m[k]] + [x["on"] for x in m["loads"]]))


def _rename(m, to):
    """The assignments put on other references (two of them in one place – the first support / refinement stays)."""
    for k in _marks(m):
        out = {}
        for r, v in m[k].items():
            out.setdefault(to.get(r, r), v)
        m[k] = out
    for x in m["loads"]:
        x["on"] = to.get(x["on"], x["on"])
    _stage_refs(m, sup=lambda r: [to.get(r, r)])


def normalize(m):
    """After a change of the geometry: every assignment named by the first element of its place; the lost ones dropped."""
    clean(m)
    at = places(m)
    _rename(m, {r: at.get(_place(m, r), r) for r in _used(m)})


def _sig(x):
    """What makes two elements the same one: the function and the place (None – a solid, not compared)."""
    if x["g"] == "line":
        s = frozenset(_spot(q) for q, _ in edges(x))
    elif x["g"] in ("face", "point"):
        s = _spot(points(x))
    else:
        return None
    return x["g"], x.get("role") or "", s


def _same(m, e):
    """An element of the same function in the same place (drawn twice, it would count twice)."""
    s = _sig(e)
    if s is None:
        return None
    a, b, c = (float(v) for v in points(e)[0])
    for i, x in m["els"].items():
        if x["g"] == e["g"] and (x.get("role") or "") == (e.get("role") or "") and \
                any(abs(q[0] - a) < 2e-5 and abs(q[1] - b) < 2e-5 and abs(q[2] - c) < 2e-5 for q in points(x)) and _sig(x) == s:
            return i
    return None


def _crosses(lp):
    """Does a flat closed line cross itself?"""
    c, _, u, v, _ = K._plane(lp)
    P = np.array([[(np.asarray(q) - c) @ u, (np.asarray(q) - c) @ v] for q in lp])
    n = len(P)

    def cr(a, b):
        return a[0] * b[1] - a[1] * b[0]
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            q, r = P[j], P[(j + 1) % n]
            if cr(b - a, q - a) * cr(b - a, r - a) < 0 and cr(r - q, a - q) * cr(r - q, b - q) < 0:
                return True
    return False


def check(m, e, name=""):
    """The geometry of a line / a surface: nothing of zero length, flat, not crossing itself (FemError)."""
    tol = _tol(m)
    who = f" {name}" if name else ""
    if e["g"] == "line":
        if len(e["p"]) < 2 or any(length(q) < tol for q, _ in edges(e)):
            raise K.FemError(f"linia{who} miałaby odcinek zerowej długości")
    elif e["g"] == "face":
        for lp in e["p"]:
            if len(lp) < 3 or area([lp]) < tol * tol or any(math.dist(a, b) < tol for a, b in zip(lp, lp[1:] + lp[:1])):
                raise K.FemError(f"kontur{who} musi mieć co najmniej trzy różne narożniki, nie na jednej prostej")
        if K._plane([q for lp in e["p"] for q in lp])[4] > tol:
            raise K.FemError(f"{'okładzina' if e.get('role') == CLAD else 'płyta'}{who} musi leżeć w jednej płaszczyźnie")
        if any(_crosses(lp) for lp in e["p"]):
            raise K.FemError(f"kontur{who} przecinałby sam siebie")


def new(m, g, p, role="", props_=None, closed=False):
    """An element drawn by the user; returns its number (None – there already is one like it in this place)."""
    p = _apply((np.eye(3), np.zeros(3)), p)
    if g == "face":                                      # (corners given twice)
        p = [[q for k, q in enumerate(lp) if math.dist(q, lp[k - 1]) > _tol(m)] for lp in p]
    e = dict(g=g, p=p, role=role, layer="", src="")
    if g == "line":
        e["c"] = bool(closed and len(p) >= 3)
    if role:
        e.update({k: v for k, v in K.layer_defaults(role).items() if k != "role"})
        e.update(json.loads(json.dumps(props_ or {})))
    check(m, e)
    if _same(m, e) is not None:
        return None
    return add(m, e)                                     # (the last in the order: no assignment changes its name – no normalize)


def _sub_at(m, els):
    """{the place of a point / a straight edge: (the element, "/v1" …)} of the given elements."""
    out = {}
    for s, r in places(dict(m, els={i: m["els"][i] for i in els})).items():
        i, k, n = parse_ref(r)
        out[s] = (i, f"/{k}{n}" if k else "")
    return out


def transform(m, els, T):
    """The elements moved / turned / mirrored with what is assigned to them; an assignment in a point or an edge shared
    with an element that stays – stays there."""
    els = [i for i in els if i in m["els"]]
    mine = set(els)
    for x in list(m["loads"]) + parts(m, on=mine):
        q = ref_geo(m, x["on"]) if x.get("perp") is not None and parse_ref(x["on"])[0] in mine else None
        if q is not None and q[0] == "face":
            turn_perp(x, q[1][0][0], T)
    rest = _sub_at(m, [i for i in m["els"] if i not in mine])
    to = {}
    for r in _used(m):
        if parse_ref(r)[0] in mine:
            s = rest.get(_place(m, r))
            if s is not None:
                to[r] = s[0] + s[1]
    _rename(m, to)
    for i in els:
        e = m["els"][i]
        p0, e["p"] = e["p"], _moved(e, T)
        _turn_section(e, p0, T)
        _own(e)
    for x in parts(m, on=mine):
        move_part(x, T)
    for b in (m.get("rc") or {}).get("bars") or ():       # (the bars of an area go with their plates)
        if b.get("p") and set(b["on"]) <= mine:
            b["p"] = _apply(T, b["p"])
    if m.get("rc") and set(m["rc"]["els"]) <= mine:      # (the spans – with all the designed plates)
        for x in m["rc"]["spans"]:
            x["p"] = _apply(T, x["p"])
    normalize(m)
    return els


def _clad_bars(e, to):
    """The chosen bars of a cladding renamed: to(number) → numbers; none left – chosen by the program again."""
    if e.get("bars"):
        e["bars"] = [k for b in e["bars"] for k in to(b)]
        if not e["bars"]:
            e.pop("bars")


def copy(m, els, Ts):
    """Copies of the elements (one per transformation) with their properties, supports, loads and refinements, in the
    groups of the originals. A copy that would lie on the same element is left out. Returns the new numbers."""
    els = [i for i in els if i in m["els"]]
    at = _sub_at(m, els)
    mine, have_el = set(els), {_sig(e) for e in m["els"].values()} - {None}
    ing = [(g["els"], set(g["els"])) for g in m["groups"]]
    marks = []
    for r in _used(m):
        i, s, n = parse_ref(r)
        w = (i, f"/{s}{n}" if s else "") if i in mine else at.get(_place(m, r))
        if w is not None:
            marks.append((r, w))
    marked, loads = {k: dict(m[k]) for k in _marks(m)}, list(m["loads"])
    out, todo, own_parts, turn = [], [], [], {}
    for T in Ts:
        num = {}
        for i in els:
            e = json.loads(json.dumps({k: v for k, v in m["els"][i].items() if k not in ("key", "no", "own", "src")}))
            p0, e["p"], e["src"] = e["p"], _moved(e, T), ""
            _turn_section(e, p0, T)
            q = _sig(e)
            if q is not None and q in have_el:
                continue
            have_el.add(q)
            num[i] = add(m, e)
            if i in (m.get("temps") or {}):
                m["temps"][num[i]] = json.loads(json.dumps(m["temps"][i]))
            for lst, was in ing:
                if i in was:
                    lst.append(num[i])
        out += num.values()
        _stage_refs(m, lambda i: [i, num[i]] if i in num else [i])     # (a copy – in the stages of its original)
        for i in num:                                    # (the copy of a cladding – on the copies of its chosen bars; hinges at crossings, too)
            _clad_bars(m["els"][num[i]], lambda b: [num[b]] if b in num else [])
            _hinges_to(m["els"][num[i]], lambda b: num.get(b, b))
        todo += [(r, num[i] + s) for r, (i, s) in marks if i in num]
        turn.update({num[i] + s: T for r, (i, s) in marks if i in num})
        for x in parts(m, on=num):
            own_parts.append(dict(json.loads(json.dumps(x)), on=num[x["on"]]))
            turn_perp(own_parts[-1], points(m["els"][x["on"]])[0], T)
            move_part(own_parts[-1], T)
    _new_parts(m, own_parts)
    pl = places(m)

    def name(r):
        return pl.get(_place(m, r), r)
    have = {(name(x["on"]), x["case"]) for x in loads}
    seen = set()
    for r, n in todo:
        T, n = turn[n], name(n)
        for k, was in marked.items():
            if r in was:
                m[k].setdefault(n, json.loads(json.dumps(was[r])))
                if k == "sup":
                    _stage_refs(m, sup=lambda q: [q, n] if q == r else [q])
        for k, x in enumerate(loads):
            if x["on"] == r and (n, x["case"]) not in have and (n, k) not in seen:
                seen.add((n, k))
                m["loads"].append(dict(x, on=n, v=list(x["v"])))
                q = ref_geo(m, r) if x.get("perp") is not None else None
                if q is not None and q[0] == "face":
                    turn_perp(m["loads"][-1], q[1][0][0], T)
    normalize(m)
    return out


def move_points(m, spots, T, only=None):
    """The points moved with everything that ends in them (only – these elements alone). Returns the changed elements."""
    keys = {_spot([q]) for q in spots}

    def go(p):
        if isinstance(p[0], (list, tuple)):
            return [go(q) for q in p]
        return _apply(T, p) if _spot([p]) in keys else p
    new_p = {}
    for i in (only if only is not None else ids(m)):
        e = m["els"][i]
        if e["g"] not in ("line", "face", "point"):
            if only is not None:
                raise K.FemError("punktów brył nie można jeszcze przesuwać – przesuń całą bryłę")
            continue
        q = go(e["p"])
        if q != e["p"]:
            check(m, dict(e, p=q), i)
            new_p[i] = q
    for i, q in new_p.items():
        e = m["els"][i]
        if e["g"] == "face" and all(_spot([a]) in keys for a in points(e)):
            for x in parts(m, on=(i,)):                      # (the whole plate moved)
                move_part(x, T)
        e["p"] = q
        _own(e)
    normalize(m)
    return list(new_p)


def _on_seg(q, a, b, tol):
    a, b, q = np.asarray(a, float), np.asarray(b, float), np.asarray(q, float)
    d = b - a
    t = min(max(float((q - a) @ d) / max(float(d @ d), 1e-30), 0.0), 1.0)
    return float(np.linalg.norm(a + t * d - q)) <= tol


def replace(m, i, pieces):
    """A line replaced by its pieces [points]: the first one keeps the number; the properties, the groups and the whole
    assignments go to every piece, those of its edges and points – to the pieces they lie on."""
    e, tol = m["els"][i], _tol(m)
    subs = [(r, ref_geo(m, r)) for r in _used(m) if parse_ref(r)[0] == i]
    marked, loads = {k: m[k] for k in _marks(m)}, m["loads"]
    base = {k: v for k, v in e.items() if k not in ("p", "key", "no", "own", "src", "c", "rel")}
    spots = [(at, q[0]) for at, q in hinge_places(m, i) if at in (e.get("rel") or {})]
    others = {id(x): [(k, q[0]) for k, q in hinge_places(m, j) if k[0] == "x" and k[1:].partition(".")[0] == i]
              for j, x in m["els"].items() if any(k[0] == "x" for k in x.get("rel") or {})}
    old, rel, mine = dict(e), e.pop("rel", None) or {}, parts(m, on=(i,))
    _own(e)
    e.update(p=pieces[0], c=False)
    out = [i]
    for p in pieces[1:]:
        n = add(m, dict(json.loads(json.dumps(base)), p=p, c=False, src=""))
        out.append(n)
        if i in (m.get("temps") or {}):
            m["temps"][n] = json.loads(json.dumps(m["temps"][i]))
        for g in m["groups"]:
            if i in g["els"]:
                g["els"].append(n)
    for x in m["els"].values():
        _clad_bars(x, lambda b: out if b == i else [b])
    _stage_refs(m, lambda b: out if b == i else [b])
    for k, was in marked.items():
        m[k] = {r: v for r, v in was.items() if parse_ref(r)[0] != i}
    m["loads"] = [x for x in loads if parse_ref(x["on"])[0] != i]
    for at, q in spots:                                  # the hinges stay in their places
        for n in out:
            x = m["els"][n]
            spot = [(k, z[0]) for k, z in hinge_places(m, n)] + (crossings(m, n, [at[1:].partition(".")[0]]) if at[0] == "x" else [])
            k = next((k for k, z in spot if math.dist(z, q) <= tol), None)
            if k is None or at in ("1", "2") and k != at:
                continue
            x["rel"] = dict(x.get("rel") or {}, **{k: json.loads(json.dumps(rel[at]))})
            if at in ("1", "2") or k not in ("1", "2") or not hinge_type(x, k)[1]:
                break                                    # (a bar cut in its own hinge: released on one side, a bar going on – both parts)
    for x in m["els"].values():                          # the hinges of others where this bar crosses them
        if any(k[1:].partition(".")[0] == i for k in x.get("rel") or {} if k[0] == "x"):
            was = others[id(x)]
            keep = {k: v for k, v in x["rel"].items() if k not in {k for k, _ in was}}
            me = next(j for j, y in m["els"].items() if y is x)
            now = crossings(m, me, out)
            for k, q in was:
                k2 = next((k2 for k2, z in now if math.dist(z, q) <= tol), None)
                if k2 is not None:
                    keep[k2] = x["rel"][k]
            x["rel"] = keep
            if not keep:
                x.pop("rel")
    if mine:
        L, spans = length(old["p"], old.get("c")), []
        for n in out:
            P = m["els"][n]["p"]
            a = _along(old, P[0])[0]
            if old.get("c") and _along(old, P[0])[1] <= tol and abs(a - L) < 1e-9:
                a = 0.0
            spans.append((n, a, a + length(P)))
            if spans[-1][2] > L + tol:                   # (over the start of a closed line)
                spans.append((n, a - L, a - L + length(P)))
        nr = {x["nr"] for x in mine}
        m["parts"] = [x for x in m["parts"] if x["nr"] not in nr]
        new_ = []
        for x in mine:
            got = _part_pieces(m, x, spans, L)
            for y in got:
                if y.get("s", (0,))[0] < 0:                      # (never – the pieces start on the line)
                    y["s"][0] = 0.0
            if got:
                m["parts"].append(dict(got[0], nr=x["nr"]))
                new_ += got[1:]
        _new_parts(m, new_)
    for r, q in subs:
        s = parse_ref(r)[1]
        to = []
        for n in out:
            x = m["els"][n]
            if not s:
                to.append(n)
            elif s == "v":
                to += [f"{n}/v{k}" for k, a in enumerate(points(x), 1) if math.dist(a, q[1]) <= tol]
            else:
                to += [f"{n}/e{k}" for k, (a, _) in enumerate(edges(x), 1)
                       if all(_on_seg(c, q[1][0], q[1][-1], tol) for c in a)]
        if s == "v":
            to = to[:1]                                  # (a force in the cut – once)
        for t in to:
            for k, was in marked.items():
                if r in was:
                    m[k].setdefault(t, json.loads(json.dumps(was[r])))
                    if k == "sup":
                        _stage_refs(m, sup=lambda q: [q, *to] if q == r else [q])
            m["loads"] += [dict(z, on=t, v=list(z["v"])) for z in loads if z["on"] == r]
    normalize(m)
    return out


def _path(e):
    """The points of a line (a closed one – its start again at the end) and their distances along it."""
    P = [list(q) for q in e["p"]] + ([list(e["p"][0])] if e.get("c") else [])
    return P, np.concatenate([[0.0], np.cumsum([math.dist(a, b) for a, b in zip(P[:-1], P[1:])])])


def _along(e, q):
    """(the distance along the line of its point nearest to q, how far q lies from it)."""
    P, s = _path(e)
    best = (math.inf, 0.0)
    for k, (a, b) in enumerate(zip(P[:-1], P[1:])):
        a, d = np.asarray(a, float), np.subtract(b, a)
        t = min(max(float(np.subtract(q, a) @ d) / float(d @ d), 0.0), 1.0)
        best = min(best, (float(np.linalg.norm(a + t * d - q)), float(s[k] + t * (s[k + 1] - s[k]))))
    return best[1], best[0]


def _cut(e, s0, s1):
    """The part of a line between two distances along it (s1 ≤ s0 – over the start of a closed line)."""
    P, s = _path(e)
    if s1 <= s0:
        head = _cut(e, s0, float(s[-1]))
        return head[:-1] + _cut(e, 0.0, s1) if s1 > 1e-9 else head

    def at(x):
        k = int(min(max(np.searchsorted(s, x, side="right") - 1, 0), len(s) - 2))
        t = (x - s[k]) / (s[k + 1] - s[k])
        return [round(float(a + t * (b - a)), 9) + 0.0 for a, b in zip(P[k], P[k + 1])]
    return [at(s0)] + [P[k] for k in range(len(P)) if s0 + 1e-9 < s[k] < s1 - 1e-9] + [at(s1)]


def _line_of(m, i, what):
    e = m["els"].get(i)
    if e is None or e["g"] != "line":
        raise K.FemError(what + " można tylko pręty i linie")
    return e


def split(m, i, pts):
    """A bar / a line divided in the points (those lying on it). Returns the numbers of the parts."""
    e, tol = _line_of(m, i, "podzielić"), _tol(m)
    L = float(_path(e)[1][-1])
    s = sorted({round(a, 9) for a, d in (_along(e, q) for q in pts) if d <= tol})
    if e.get("c"):
        s = [x for k, x in enumerate(s) if x < L - tol and (k == 0 or x - s[k - 1] > tol)]
        if not s:
            raise K.FemError("punkt podziału musi leżeć na elemencie")
        return replace(m, i, [_cut(e, a, b) for a, b in zip(s, s[1:] + s[:1])])
    cut = [0.0]
    for x in s:
        if tol < x < L - tol and x - cut[-1] > tol:
            cut.append(x)
    if len(cut) == 1:
        raise K.FemError("punkt podziału musi leżeć na elemencie, między jego końcami")
    return replace(m, i, [_cut(e, a, b) for a, b in zip(cut, cut[1:] + [L])])


def split_equal(m, i, n):
    """A bar / a line divided into n equal parts."""
    e = _line_of(m, i, "podzielić")
    L = float(_path(e)[1][-1])
    return replace(m, i, [_cut(e, L * k / n, L * (k + 1) / n) for k in range(n)])


def meets(m, a, b, skip=(), els=None):
    """Where the straight line through a and b meets the other elements: the sorted distances from a (also beyond b and
    before a)."""
    tol = _tol(m)
    a, d = np.asarray(a, float), np.subtract(b, a).astype(float)
    d /= np.linalg.norm(d)
    S, out = [], []
    for i in (els if els is not None else m["els"]):
        e = m["els"][i]
        if i in skip or e.get("role") == CLAD:
            continue
        for q, closed in edges(e):
            q = list(q) + ([q[0]] if closed else [])
            S += list(zip(q[:-1], q[1:]))
        for lps in ([e["p"]] if e["g"] == "face" else faces(e) if is_solid(e) else []):
            c, n, u, v, _ = K._plane([q for lp in lps for q in lp])
            if abs(float(n @ d)) < 1e-9:
                continue
            t = float(n @ (c - a)) / float(n @ d)
            w = a + t * d - c
            uv = [np.array([[(np.asarray(q) - c) @ u, (np.asarray(q) - c) @ v] for q in lp]) for lp in lps]
            if K._inside2d((w @ u, w @ v), uv[0]) and not any(K._inside2d((w @ u, w @ v), h) for h in uv[1:]):
                out.append(t)
    if S:
        P = np.asarray(S, float)
        c, f = P[:, 0], P[:, 1] - P[:, 0]
        ff, df, w = (f * f).sum(axis=1), f @ d, c - a
        den = ff - df * df
        ok = den > 1e-12 * ff
        u = np.clip((df * (w @ d) - (w * f).sum(axis=1)) / np.where(ok, den, 1.0), 0.0, 1.0)
        for u_, k in ((u, ok), (np.zeros(len(P)), ~ok), (np.ones(len(P)), ~ok)):       # (parallel ones – their ends)
            Q = c + u_[:, None] * f - a
            t = Q @ d
            hit = k & (np.linalg.norm(Q - t[:, None] * d, axis=1) <= tol)
            out += t[hit].tolist()
    res = []
    for t in sorted(out):
        if not res or t - res[-1] > tol:
            res.append(float(t))
    return res


def _meets_along(m, i, els=None):
    """The distances along the line i where other elements meet it."""
    e, tol = m["els"][i], _tol(m)
    P, s = _path(e)
    out = []
    for k, (a, b) in enumerate(zip(P[:-1], P[1:])):
        out += [float(s[k]) + t for t in meets(m, a, b, (i,), els) if -tol <= t <= s[k + 1] - s[k] + tol]
    return sorted(out)


def neighbours(m, els=None):
    """near(i) – the elements whose boxes touch the box of i (a big model: only they can meet it)."""
    k = [i for i in (els if els is not None else m["els"]) if points(m["els"][i])]
    if not k:
        return lambda i: []
    box = [np.asarray(points(m["els"][i]), float) for i in k]
    lo, hi, tol = np.array([b.min(axis=0) for b in box]), np.array([b.max(axis=0) for b in box]), 10 * _tol(m)
    for j, i in enumerate(k):
        if is_solid(m["els"][i]):                        # (a curved one reaches beyond its corners)
            lo[j], hi[j] = -np.inf, np.inf

    def near(i):
        p = np.asarray(points(m["els"][i]), float)
        ok = (lo <= p.max(axis=0) + tol).all(axis=1) & (hi >= p.min(axis=0) - tol).all(axis=1)
        return [k[j] for j in np.nonzero(ok)[0]]
    return near


def crossing_points(m, i, els=None):
    """The points where other elements meet the line i (between its ends)."""
    e, tol = _line_of(m, i, "podzielić"), _tol(m)
    L = float(_path(e)[1][-1])
    return [_cut(e, 0.0, x)[-1] for x in _meets_along(m, i, els) if tol < x < L - tol]


def trim_part(m, i, q, els=None):
    """The part of the line i round the point q between the nearest elements meeting it: (s0, s1) along the line."""
    e, tol = _line_of(m, i, "uciąć"), _tol(m)
    L = float(_path(e)[1][-1])
    s, x = _along(e, q)[0], _meets_along(m, i, els)
    if e.get("c"):
        x = [v for v in x if v < L - tol]
        if len(x) < 2:
            raise K.FemError("nic nie przecina tego elementu w dwóch miejscach")
        return max([v for v in x if v <= s] or [x[-1]]), min([v for v in x if v > s] or [x[0]])
    x = [v for v in x if tol < v < L - tol]
    if not x:
        raise K.FemError("nic nie przecina tego elementu – nie ma gdzie go uciąć")
    return max([v for v in x if v <= s] or [0.0]), min([v for v in x if v > s] or [L])


def part_points(m, i, part):
    """The points of a part (s0, s1) of the line i."""
    return _cut(m["els"][i], *part)


def trim(m, i, q, els=None):
    """The part of a bar / a line chosen by the point q cut off at the nearest elements meeting it."""
    lo, hi = trim_part(m, i, q, els)
    e = m["els"][i]
    L = float(_path(e)[1][-1])
    if e.get("c"):
        return replace(m, i, [_cut(e, hi, lo)])
    return replace(m, i, ([_cut(e, 0.0, lo)] if lo > 0 else []) + ([_cut(e, hi, L)] if hi < L else []))


def extend_to(m, i, q, els=None):
    """(which end of the line lies nearer to q: 0 / -1, the point where its extension meets the first element)."""
    e, tol = _line_of(m, i, "wydłużyć"), _tol(m)
    if e.get("c"):
        raise K.FemError("zamkniętej linii nie można wydłużyć")
    k = 0 if math.dist(q, e["p"][0]) < math.dist(q, e["p"][-1]) else -1
    b, a = np.asarray(e["p"][k], float), np.asarray(e["p"][1 if k == 0 else -2], float)
    L = float(np.linalg.norm(b - a))
    t = [x for x in meets(m, a, b, (i,), els) if x > L + tol]
    if not t:
        raise K.FemError("na przedłużeniu tego elementu nic nie leży")
    return k, [round(float(c), 9) + 0.0 for c in a + (b - a) / L * t[0]]


def extend(m, i, q, els=None):
    """The end of a bar / a line nearer to q extended to the first element on its line."""
    k, p = extend_to(m, i, q, els)
    e = m["els"][i]
    pts = list(e["p"])
    if k == 0:                                           # (the loads on its parts stay in their places)
        for x in parts(m, on=(i,)):
            d = math.dist(p, pts[0])
            if x["kind"] == "map":
                continue
            x["s"] = [x["s"][0] + d if x["kind"] == "force" or x["s"][0] > 0 or x.get("w") else 0.0] + \
                [None if c is None else c + d for c in x["s"][1:]]
    pts[k] = p
    e["p"] = pts
    _own(e)
    normalize(m)
    return i


def offset_line(m, i, dist, normal, side=None):
    """The points of the line parallel to i at the distance (its corners stay corners): side – a point on the wanted
    side, None – to the left of its direction seen against the normal."""
    e = _line_of(m, i, "odsunąć")
    P, closed = [np.asarray(q, float) for q in e["p"]], bool(e.get("c"))
    n = np.asarray(normal, float)
    if len(P) > 2 and area([e["p"]]) > _tol(m) ** 2:
        _, q, _, _, dev = K._plane(e["p"])
        if dev > _tol(m):
            raise K.FemError("linia nie leży w jednej płaszczyźnie")
        n = q if q @ n >= 0 else -q
    seg = [(P[k], P[(k + 1) % len(P)]) for k in range(len(P) if closed else len(P) - 1)]
    left = []
    for a, b in seg:
        w = np.cross(n, b - a)
        if np.linalg.norm(w) < 1e-6 * np.linalg.norm(b - a):
            raise K.FemError("element jest prostopadły do płaszczyzny roboczej – użyj kopiowania")
        left.append(w / np.linalg.norm(w))
    if side is not None:
        q = np.asarray(side, float)
        d = [np.linalg.norm(a + min(max(float((q - a) @ (b - a) / ((b - a) @ (b - a))), 0), 1) * (b - a) - q)
             for a, b in seg]
        k = int(np.argmin(d))
        if (q - seg[k][0]) @ left[k] < 0:
            dist = -dist
    off = [(a + dist * w, b + dist * w) for (a, b), w in zip(seg, left)]
    out = []
    for k in range(len(P)):
        s1 = off[k - 1] if closed or k > 0 else None
        s2 = off[k] if closed or k < len(off) else None
        if s1 is None or s2 is None:
            out.append(s2[0] if s1 is None else s1[1])
            continue
        d1, d2 = s1[1] - s1[0], s2[1] - s2[0]
        c = np.cross(d1, d2)
        cc = float(c @ c)
        if cc < 1e-12 * float(d1 @ d1) * float(d2 @ d2):
            out.append(s1[1])
            continue
        out.append(s1[0] + float(np.cross(s2[0] - s1[0], d2) @ c) / cc * d1)
    for k, (a, b) in enumerate(seg):
        if (out[(k + 1) % len(out)] - out[k]) @ (b - a) <= 0:
            raise K.FemError("za duża odległość – odsunięta linia nie mieści się w narożach")
    return _apply((np.eye(3), np.zeros(3)), [q.tolist() for q in out])


def offset(m, i, dist, normal, side=None):
    """A parallel copy of a bar / a line (the same function and properties). Returns its number."""
    p = offset_line(m, i, dist, normal, side)
    e = m["els"][i]
    return new(m, "line", p, e.get("role") or "", props(e) if e.get("role") else None, bool(e.get("c")))


def extrude_parts(m, refs, v):
    """[(kind, geometry)] made by pulling points (bars) and straight lines and edges (walls) along the vector v."""
    v = np.asarray(v, float)
    if np.linalg.norm(v) < _tol(m):
        raise K.FemError("podaj wysokość różną od zera")
    out, seen = [], set()

    def up(q):
        return [float(c) for c in np.asarray(q, float) + v]
    for r in refs:
        q = ref_geo(m, r)
        if q is None:
            continue
        if q[0] == "point":
            if _spot([q[1]]) not in seen:
                seen.add(_spot([q[1]]))
                out.append(("line", [list(q[1]), up(q[1])]))
        elif q[0] in ("line", "face"):
            for pts, closed in ([(q[1], q[2])] if q[0] == "line" else [(lp, True) for lp in q[1]]):
                pts = list(pts) + ([pts[0]] if closed else [])
                for a, b in zip(pts[:-1], pts[1:]):
                    if _spot([a, b]) in seen:
                        continue
                    seen.add(_spot([a, b]))
                    if np.linalg.norm(np.cross(np.subtract(b, a), v)) < 1e-6 * math.dist(a, b) * np.linalg.norm(v):
                        raise K.FemError("linia równoległa do kierunku wyciągnięcia – nie powstanie z niej ściana")
                    out.append(("face", [[list(a), list(b), up(b), up(a)]]))
    if not out:
        raise K.FemError("wyciągnąć można punkty (powstaną pręty) oraz linie i krawędzie (powstaną ściany)")
    return out


def extrude(m, refs, v, bar=None, plate=None):
    """Points pulled along v – bars, lines and edges – walls. bar, plate – the properties. Returns the numbers."""
    out = [new(m, g, p, "pręty" if g == "line" else "płyty", bar if g == "line" else plate)
           for g, p in extrude_parts(m, refs, v)]
    return [i for i in out if i is not None]


# --- the axes of the building and the storeys: {"x": [positions], "y": …, "z": …}
def axis_positions(text):
    """"3x6 5,4" – the spacings [m] from 0; "@1,5 2x6" – from 1.5. None – not understood."""
    pos, out = 0.0, []
    for k, w in enumerate(str(text).replace(";", " ").split()):
        w = w.lower().replace(",", ".").replace("×", "x").replace("*", "x")
        try:
            if w.startswith("@"):
                if k:
                    return None
                pos = float(w[1:])
                continue
            n, _, d = w.rpartition("x")
            n, d = int(n) if n else 1, float(d)
        except ValueError:
            return None
        if not (0 < d < 1e5 and 0 < n <= 500):
            return None
        if not out:
            out = [pos]
        for _ in range(n):
            pos = round(pos + d, 9)
            out.append(pos)
    return out if out else [pos] if str(text).strip().startswith("@") else []


def axis_text(pos):
    """The positions as they are typed."""
    def f(v):
        return f"{v:.6g}".replace(".", ",")
    if not pos:
        return ""
    out = [] if abs(pos[0]) < 1e-9 and len(pos) > 1 else ["@" + f(pos[0])]
    d = [round(b - a, 6) for a, b in zip(pos[:-1], pos[1:])]
    k = 0
    while k < len(d):
        n = 1
        while k + n < len(d) and d[k + n] == d[k]:
            n += 1
        out.append((f"{n}x" if n > 1 else "") + f(d[k]))
        k += n
    return " ".join(out)


def axis_name(which, k):
    """The label of an axis: 1, 2, 3 … across X, A, B, C … across Y."""
    if which == "x":
        return str(k + 1)
    s = ""
    k += 1
    while k:
        k, r = divmod(k - 1, 26)
        s = chr(65 + r) + s
    return s


# ------------------------------------------------------------------------------------------------ the calculation input
def compile_model(m):
    """The input of kayenn_fem: raw geometry and „layers” – every element of the structure its own layer (its number, so
    the results know the element), every support, refinement and loaded place too (named after its reference – a change
    of the values does not need a new mesh)."""
    raw = dict(lines=[], polys=[], faces=[], solids=[], cyls=[], breps=[], points=[], layers={})
    L, out_water, ties = {}, [], []
    for i in ids(m):
        e = m["els"][i]
        role = e.get("role")
        if role == WATER:                                # (not meshed)
            out_water.append(e["p"])
        if role == TIE:
            ties += [dict(e.get("tie") or {}, id=i, p=[a, b]) for a, b in zip(e["p"][:-1], e["p"][1:])]
        if not role or role in (CLAD, WATER, TIE):
            continue
        L[i] = dict(props(e), role=role)
        if e.get("rel"):
            at = dict(hinge_places(m, i))
            fc = faces(e) if role == "bryły" else []
            L[i]["rel"] = {k: dict(v, on=None if k == "all" else fc[int(k[1:]) - 1]) for k, v in e["rel"].items()} if role == "bryły" else ({k: dict(at=at[k][0], k=hinge(e, k), thru=hinge_type(e, k)[1]) for k in e["rel"] if k in at} if role == "pręty" else
                           [dict(p=at[k], k=hinge(e, k)) for k in e["rel"] if k in at])
        g, p = e["g"], e["p"]
        if g == "line":
            if len(p) == 2:
                raw["lines"].append((i, p[0], p[1]))
            else:
                raw["polys"].append((i, p, bool(e.get("c"))))
        elif g == "face":
            raw["faces"].append((i, p))
        elif g == "solid":
            raw["solids"].append((i, p))
        elif g == "cyl":
            raw["cyls"].append((i, *p))
        elif g == "brep":
            raw["breps"].append((i, p))

    def put(name, ref):
        q = ref_geo(m, ref)
        if q is None or q[0] == "solid":
            return
        if q[0] == "point":
            raw["points"].append((name, q[1]))
        elif q[0] == "line":
            p = q[1]
            for a, b in zip(p[:-1], p[1:]):
                raw["lines"].append((name, a, b))
            if q[2]:
                raw["lines"].append((name, p[-1], p[0]))
        else:
            raw["faces"].append((name, q[1]))

    order = lambda d: sorted(d, key=lambda r: (int(parse_ref(r)[0]), r))
    for r in order(m["sup"]):
        v = m["sup"][r]
        L[f"podpora:{r}"] = dict(role="podpory", fix=[int(bool(x)) for x in v.get("fix") or [0] * 6],
                                 k=[float(x or 0) for x in v.get("k") or [0] * 6])
        put(f"podpora:{r}", r)
    for r in order(m["ref"]):
        v = m["ref"][r]
        size = v["size"]
        if v.get("deg"):                                 # (a degree of the base mesh – follows its size)
            size = float(m["mesh"].get("size", 0.5) or 0.5) / float(v["deg"])
        L[f"zagęszczenie:{r}"] = dict(role="zagęszczenie", size=size, radius=v["radius"])
        put(f"zagęszczenie:{r}", r)
    conds = []
    for r in order(m.get("bc") or {}):                   # (their values are not a part of the layers – the statics do not depend on them)
        for c in m["bc"][r]:
            conds.append(dict(c, on=r, layer=f"warunek:{r}"))
        if "/" in r or r in m["els"] and m["els"][r]["g"] not in ("solid", "cyl", "brep"):
            L[f"warunek:{r}"] = dict(role="obciążenia", loads={})
            put(f"warunek:{r}", r)
    from kayenn_clad import bar_loads
    todo, lost, took = bar_loads(m)
    by = {}
    for x in m["loads"]:                                 # (several loads of a case in one place add up)
        if x["on"] in took:
            continue
        c = by.setdefault(x["on"], {}).setdefault(x["case"], [0.0] * 6)
        for k, f in enumerate(x["v"][:6]):
            c[k] += float(f or 0)
    for r in order(by):
        L[f"obciążenie:{r}"] = dict(role="obciążenia", loads=by[r])
        put(f"obciążenie:{r}", r)
    out = dict(geom=raw, layers=L, mesh=dict(m["mesh"]), cases=[dict(name=c["name"], gravity=c.get("gravity") or 0.0) for c in m["cases"]],
               combos=[dict(name=c["name"], f=dict(c.get("f") or {}), ls=c.get("ls") or "", **({"pat": c["pat"]} if c.get("pat") else {})) for c in m.get("combos") or ()], auto_soil=bool(m.get("auto_soil")))
    if lost:                                             # (claddings with a load, but without a bar under them)
        out["bare"] = lost
    for x in m.get("parts") or ():
        e = m["els"].get(x["on"])
        if e is None or not e.get("role") or e["role"] == CLAD:
            continue
        y = {k: x.get(k) for k in ("on", "case", "kind", "v", "w")}
        if x["kind"] in ("bar", "force"):                    # nodes at the ends of the loaded part
            s = part_span(e, x) if x["kind"] == "bar" else (min(float(x["s"][0]), length(e["p"], e.get("c"))),)
            y.update(s=list(s), path=e["p"], closed=bool(e.get("c")), layer=f"odcinek:{x['nr']}")
            L[y["layer"]] = dict(role="obciążenia", loads={})
            for c in s:
                raw["points"].append((y["layer"], _cut(e, 0.0, c)[-1] if c > 1e-9 else list(e["p"][0])))
        elif x["kind"] == "area":
            P = part_poly(e, x)
            y.update(p=P, g=part_grad(x, P), dir=[0.0, 0.0, 1.0] if x.get("plan") else K._plane(e["p"][0])[1].tolist())
            if y["g"] is None:
                y["w"] = None
                y.pop("perp2", None)
        elif x["kind"] == "map":
            y.update({k: x[k] for k in ("o", "du", "dv", "n", "dir", "q", "a") if x.get(k) is not None})
            if e["g"] == "line" and e["role"] == "pręty":
                y.update(path=e["p"], closed=bool(e.get("c")))
        else:
            y["p"] = x["p"]
        todo.append(y)
    if todo:
        out["parts"] = todo
    if out_water:
        out["water"] = out_water
    if ties:
        out["ties"] = ties
    # the stability of a slope: the load, the check of Eurocode 7 with the kinds of the cases (its combinations are made of them)
    out["slope"] = dict(m.get("slope") or {}, acts=[{k: c[k] for k in ("name", "kind", "grp", "psi", "gravity") if c.get(k)} for c in m["cases"]],
                        ls={c["name"]: c["ls"] for c in m.get("combos") or () if c.get("ls")})
    if m.get("stages"):
        out["stages"] = [dict({k: s.get(k) for k in ("name", "add", "del", "cases", "off", "pull", "zero")},
                              **{k: [f"podpora:{r}" for r in s.get(k) or ()] for k in ("sup_add", "sup_del")}) for s in m["stages"]]
        for s in m["stages"]:                            # (a straight cable drawn in pieces is one bar – not when they come apart)
            for i in {*(s.get("add") or ()), *(s.get("del") or ()), *(s.get("pull") or {})}:
                if i in L and L[i]["role"] == "pręty" and L[i].get("praca", "pręt") != "pręt":
                    L[i]["staged"] = True
    if conds:
        out["conds"] = conds
    for k in ("heat", "seep"):
        if m.get(k):
            out[k] = {a: b for a, b in m[k].items() if b not in (None, "")}
    temps = m.get("temps") or {}
    for c, x in zip(m["cases"], out["cases"]):           # what else a case does: the temperatures, those of the flow of heat (their time), the water in the ground
        t = {i: v[c["name"]] for i, v in sorted(temps.items()) if any(v.get(c["name"]) or ())}
        if t:
            x["temp"] = t
        x.update({k: c[k] for k in ("heat", "water") if c.get(k)})
    if m.get("analysis") in ("buckling", "modal", "slope", "stages", "heat", "seep"):  # what is computed (none – the statics)
        out["analysis"] = m["analysis"]
    out["analyses"] = {k: int((m.get("modes") or {}).get(k) or K.MODES) for k in ("buckling", "modal")}
    mass = {c["name"]: float(m["mass"][c["name"]]) for c in m["cases"] if (m.get("mass") or {}).get(c["name"])}
    if mass:
        out["mass"] = mass
    if (m.get("pattern") or {}).get("on"):               # the arrangements of the imposed loads
        import kayenn_pattern
        kayenn_pattern.compiled(m, out)
    if m.get("large"):
        out["large"] = True
    if m.get("limit") in K.LIMITS:
        out["limit"] = m["limit"]
    return out


# ------------------------------------------------------------------------------------------------ older calculations
def is_old(spec):
    return "els" not in spec


def from_layers(old):
    """A calculation saved with roles on the layers of the drawing → the model of elements: the entities of a layer
    get its role and properties; those of the support, load and refinement layers – the assignments (on the element,
    edge or point lying exactly there, else on their own geometry). The layers of the structure – groups."""
    m = new_model()
    for k in ("mesh", "cases", "combos", "auto_soil", "buckling", "file", "units"):
        if old.get(k) is not None:
            m[k] = json.loads(json.dumps(old[k]))
    raw = old.get("geom")
    if not raw:
        return m
    L = old.get("layers") or {}
    tol = float(m["mesh"].get("tol", 0.001) or 0.001)
    path = m.get("file") or ""
    els = elements_of(json.loads(json.dumps(raw)), path)
    role = lambda e: (L.get(e["layer"]) or {}).get("role", "pomiń")
    bulk = {}
    marks = []
    for e in els:
        r = role(e)
        i = add(m, e)
        if r in ("pręty", "płyty", "bryły", "otwory") and r in roles_for(e) and not (r == "pręty" and e["g"] == "face"):
            bulk.setdefault((e["layer"], r), []).append(i)
        elif r in ("podpory", "obciążenia", "zagęszczenie") and not is_solid(e):
            marks.append((i, r))
    for (layer, r), lst in bulk.items():
        for i in set_role(m, lst, r):
            m["els"][i].update({k: json.loads(json.dumps(v)) for k, v in L[layer].items() if k != "role"})
        lst[:] = [i for i in lst if i in m["els"]]
    # areas of the assignments: closed lines of a layer nested in each other – with holes
    for lay in {m["els"][i]["layer"] for i, _ in marks}:
        loops = {i: m["els"][i]["p"] for i, _ in marks if m["els"][i]["layer"] == lay and m["els"][i].get("c")}
        who = {id(lp): i for i, lp in loops.items()}
        for outer, holes in K.plate_regions(list(loops.values()), tol) if loops else ():
            e = m["els"][who[id(outer)]]
            e.pop("c", None)
            e.update(g="face", p=[outer] + holes)
            for h in holes:
                del m["els"][who[id(h)]]
    # the element / edge / point of the structure in the same place
    at = {}
    spot = _spot
    for i in ids(m):
        e = m["els"][i]
        if not e.get("role") or e["role"] == "otwory":
            continue
        if e["g"] == "face":
            at.setdefault(("face", spot([q for lp in e["p"] for q in lp])), i)
        for n, q in enumerate(points(e), 1):
            at.setdefault(("point", spot([q])), f"{i}/v{n}")
        ed = edges(e)
        for n, (q, _) in enumerate(ed, 1):
            if len(q) == 2:
                at.setdefault(("line", spot(q)), i if e["g"] == "line" and len(ed) == 1 else f"{i}/e{n}")
    for i, r in marks:
        e = m["els"].get(i)
        if e is None:
            continue
        g = e["g"]
        pts = [e["p"]] if g == "point" else e["p"] if g == "line" else [q for lp in e["p"] for q in lp]
        ref = at.get((g, spot(pts))) if g != "line" or len(pts) == 2 else None
        if ref is not None:
            m.setdefault("skip", []).extend(e.get("key") or [])
            del m["els"][i]
        else:
            ref = i
        pr = L[e["layer"]]
        if r == "podpory":
            m["sup"][ref] = dict(fix=list(pr.get("fix") or [1, 1, 1, 0, 0, 0]), k=list(pr.get("k") or [0.0] * 6))
        elif r == "zagęszczenie":
            m["ref"][ref] = dict(size=float(pr.get("size", 0.1) or 0.1), radius=float(pr.get("radius", 1.0) or 0.0))
        else:
            for c in m["cases"]:
                v = (pr.get("loads") or {}).get(c["name"])
                if v and any(float(x or 0) for x in v):
                    m["loads"].append(dict(on=ref, case=c["name"], v=[float(x or 0) for x in (list(v) + [0] * 6)[:6]]))
    for (layer, r), lst in bulk.items():
        if lst:
            m["groups"].append(dict(name=layer, els=lst))
    return m


def guess_size(m):
    """The element size of a new model: 0.5 m, smaller for a thin solid – about a third of its smallest dimension
    (1 / 2 / 5 · 10ⁿ)."""
    import kayenn_brep as kb
    size = 0.5
    for e in m["els"].values():
        if e["g"] == "solid":
            size = min(size, float(np.ptp(np.array(points(e)), axis=0).min()) / 3)
        elif e["g"] == "cyl":
            size = min(size, 2 * e["p"][2] / 3)
        elif e["g"] == "brep":
            try:
                d = kb.display(K._kayenn_mesh(), e["p"])
            except (RuntimeError, kb.BrepError):
                continue
            size = min(size, float((d["hi"] - d["lo"]).min()) / 3, 4 * d["volume"] / max(d["area"], 1e-12) / 3)
    if 0 < size < 0.5:
        x = 10 ** math.floor(math.log10(size))
        size = max(q * x for q in (1, 2, 5) if q * x <= size + 1e-12)
    return size if size > 0 else 0.5


def support_spots(m, which):
    """Where the chosen elements can be supported – the ready choices: [(name, [ref])]."""
    out = {}
    order = ("na dolnym końcu", "na obu końcach", "na całej długości", "na dolnej krawędzi", "na krawędziach",
             "na całej powierzchni", "na dolnej ścianie", "w punkcie")
    which = [i for i in which if m["els"][i].get("role") != CLAD]
    for i in which:
        e = m["els"][i]
        g = e["g"]
        if g == "point":
            out.setdefault("w punkcie", []).append(i)
        elif g == "line":
            P = e["p"]
            z = [q[2] for q in P]
            if not e.get("c"):
                if abs(z[0] - z[-1]) > 1e-6:
                    out.setdefault("na dolnym końcu", []).append(f"{i}/v{1 if z[0] < z[-1] else len(P)}")
                out.setdefault("na obu końcach", []).extend((f"{i}/v1", f"{i}/v{len(P)}"))
            out.setdefault("na całej długości", []).append(i)
        elif g == "face":
            ed = edges(e)
            lo = min(q[2] for q in e["p"][0])
            hi = max(q[2] for q in e["p"][0])
            if hi - lo > 1e-6:
                out.setdefault("na dolnej krawędzi", []).extend(
                    f"{i}/e{n}" for n, (q, _) in enumerate(ed, 1) if all(abs(c[2] - lo) < 1e-6 for c in q))
            out.setdefault("na krawędziach", []).extend(f"{i}/e{n}" for n in range(1, len(e["p"][0]) + 1))
            out.setdefault("na całej powierzchni", []).append(i)
        else:
            fs = faces(e)
            if fs:
                lo = min(q[2] for f in fs for q in f[0])
                got = [f"{i}/f{n}" for n, f in enumerate(fs, 1) if all(abs(q[2] - lo) < 1e-6 for q in f[0])]
                if got:
                    out.setdefault("na dolnej ścianie", []).extend(got)
    # storeys: a lower end standing on another chosen element (one that reaches lower) is not supported
    at = {}
    for i in which:
        P = points(m["els"][i]) or [m["els"][i]["p"]]
        lo = min(q[2] for q in P)
        for q in P:
            k = _spot([q])
            at[k] = min(at.get(k, lo), lo)

    def ground(ref):
        q = ref_geo(m, ref)
        P = [q[1]] if q[0] == "point" else q[1] if q[0] == "line" else q[1][0]
        return any(at.get(_spot([c]), c[2]) > c[2] - 1e-6 for c in P)
    for k in ("na dolnym końcu", "na dolnej krawędzi", "na dolnej ścianie"):
        if k in out:
            out[k] = [r for r in out[k] if ground(r)]
    return [(k, out[k]) for k in order if out.get(k)]


# ------------------------------------------------------------------------------------------------ targets of the commands
def fmt_refs(refs):
    """The references as typed in a command: "1-4,7,12/e3"."""
    nums = sorted(int(r) for r in refs if "/" not in r)
    out = []
    k = 0
    while k < len(nums):
        j = k
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out += [str(x) for x in nums[k:j + 1]] if j - k < 2 else [f"{nums[k]}-{nums[j]}"]
        k = j + 1
    return ",".join(out + [r for r in refs if "/" in r])


def parse_refs(m, text):
    """The references of a target: numbers and ranges "1-4,7,12/e3", the name of a group or of a layer of the drawing.
    None – nothing like this in the model."""
    text = str(text).strip()
    g = next((g for g in m["groups"] if g["name"].casefold() == text.casefold()), None)
    if g is not None:
        return list(g["els"])
    lay = [i for i in ids(m) if m["els"][i].get("layer", "").casefold() == text.casefold()] if text else []
    if lay:
        return lay
    out = []
    for t in text.replace(";", ",").replace(" ", ",").split(","):
        if not t:
            continue
        a, sep, b = t.partition("-")
        if sep and a.isdigit() and b.isdigit():
            got = [i for i in ids(m) if int(a) <= int(i) <= int(b)]
        else:
            try:
                got = [t] if ref_geo(m, t) is not None else []
            except (ValueError, KeyError):
                got = []
        if not got:
            return None
        out += got
    return list(dict.fromkeys(out)) or None


def set_cond(m, ref, c, field=None, side=None, source=False):
    """The condition c of a field in a place (the one of the same field and side replaced; a source – beside the others); None – removed."""
    d = m.setdefault("bc", {})
    key = (field, side, source) if c is None else (c["field"], c.get("side"), c["kind"] == "source")
    lst = [x for x in d.get(ref, ()) if (x["field"], x.get("side"), x["kind"] == "source") != key and
           # (both faces of a plate or each of them)
           not (c is not None and x["field"] == key[0] and x["kind"] != "source" and not key[2] and (not x.get("side")) != (not key[1]))]
    if c is not None:
        lst.append({k: v for k, v in c.items() if v not in (None, "", [])})
    if lst:
        d[ref] = lst
    else:
        d.pop(ref, None)


def set_temp(m, i, case, v):
    """The temperature of an element in a case: [ΔT, the difference of the faces: that at +z less that at −z] [°C]; None, zeros – none."""
    d = m.setdefault("temps", {})
    t = {k: x for k, x in (d.get(i) or {}).items() if k != case}
    if v is not None and any(float(x or 0) for x in v):
        t[case] = [float(x or 0) for x in (list(v) + [0])[:2]]
    if t:
        d[i] = t
    else:
        d.pop(i, None)


def set_load(m, ref, case, v):
    """The load of a place in a case (v – 6 values, None / zeros – no load)."""
    at = next((i for i, x in enumerate(m["loads"]) if x["on"] == ref and x["case"] == case), len(m["loads"]))
    old = next((x for x in m["loads"] if x["on"] == ref and x["case"] == case), None)
    m["loads"] = [x for x in m["loads"] if not (x["on"] == ref and x["case"] == case)]
    if v is not None and any(float(c or 0) for c in v):
        x = dict(on=ref, case=case, v=[float(c or 0) for c in (list(v) + [0] * 6)[:6]])
        keep_links(old, x)
        m["loads"].insert(at, x)                         # (a changed load keeps its place on the list)


# The values taken from a case of the project (a „field”): x["f"] = {"v2": {"case": the id of the case, "name", "val": the key of the
# value, "k": the multiplier}} – "v" / "w" (the value at the end) and the number of the component
def keep_links(old, new):
    """The links to values of the project of a changed load: those of the values that stayed."""
    f = {k: q for k, q in ((old or {}).get("f") or {}).items() if new.get(k[0]) and
         abs(float(new[k[0]][int(k[1:])]) - float(old[k[0]][int(k[1:])])) < 1e-9}
    new.pop("f", None)
    if f:
        new["f"] = f


# A load perpendicular to its surface (the wind): x["perp"] [kN/m²], + presses on it, − pulls off it (x["perp2"] – at the other end); the
# values v, w in the global axes follow from it (renormal – after every change of the model)
def press_dir(m, ref):
    """The direction of pressing on a surface (a unit vector; None – no surface): downwards on a roof or a slab, towards the inside of a
    solid, on a wall – towards the middle of the model."""
    from kayenn_loadmap import newell
    P = K.np
    q = ref_geo(m, ref)
    if q is None or q[0] != "face":
        return None
    lp = P.asarray(q[1][0], float)
    n = newell(lp)
    e = m["els"][parse_ref(ref)[0]]
    if e["g"] != "face" and "/" in ref:
        s = float((P.mean(P.asarray(points(e), float), axis=0) - lp.mean(axis=0)) @ n)
    elif abs(n[2]) > 0.05:
        s = -n[2]
    else:
        Q = P.array([p for x in m["els"].values() for p in ([x["p"]] if x["g"] == "point" else points(x))], float)
        s = float(((Q.min(axis=0) + Q.max(axis=0)) / 2 - lp.mean(axis=0)) @ n)
        if abs(s) < 1e-3:                                # (a wall in the middle: along + of the axis)
            s = n[int(P.argmax(P.abs(n)))]
    return n if s >= 0 else -n


def set_perp(m, x, p, p2=None):
    """The load x made perpendicular to its surface: p [kN/m²] (p2 – at the other end)."""
    d = press_dir(m, x["on"])
    if d is None:
        raise K.FemError("prostopadle do powierzchni działa tylko obciążenie płyty, okładziny albo ściany bryły")
    x.pop("plan", None)
    x.pop("f", None)                                     # (a value of the project linked to a component)
    x["perp"], x["v"] = float(p), [round(float(c), 9) + 0.0 for c in p * d] + [0.0] * 3
    if p2 is None:
        x.pop("perp2", None)
        x.pop("w", None)
    else:
        x["perp2"], x["w"] = float(p2), [round(float(c), 9) + 0.0 for c in p2 * d]


def perp(m, ref, case):
    """The value of a load perpendicular to its surface (None – it is given in the axes)."""
    return next((x["perp"] for x in m["loads"] if x["on"] == ref and x["case"] == case and x.get("perp") is not None), None)


def put_perp(m, ref, case, p):
    """A load of a place perpendicular to its surface."""
    set_load(m, ref, case, [0, 0, -1.0])
    set_perp(m, next(x for x in m["loads"] if x["on"] == ref and x["case"] == case), p)


def renormal(m):
    """The perpendicular loads after a change of the geometry: along the present normal, on the side they were on."""
    P = K.np
    from kayenn_loadmap import newell
    for x in list(m["loads"]) + list(m.get("parts") or ()):
        if x.get("perp") is None:
            continue
        q = ref_geo(m, x["on"])
        if q is None or q[0] != "face":
            continue
        p, v = (x["perp"], x["v"][:3]) if x["perp"] else (x.get("perp2") or 0.0, x.get("w") or [0, 0, 0])
        n = newell(q[1][0])
        d = n if float(P.asarray(v, float) @ n) * p >= 0 else -n
        for a, b in (("v", x["perp"]), ("w", x.get("perp2"))):
            if b is not None and x.get(a) is not None:
                new = [round(float(c), 9) + 0.0 for c in b * d]
                if max(abs(s - t) for s, t in zip(new, x[a])) > 1e-9:
                    x[a] = new + list(x[a][3:])


def turn_perp(x, c, T):
    """A perpendicular load of a surface with the point c moved by T – the side it presses on goes with the surface."""
    if x.get("perp") is not None:
        P = K.np
        for a in ("v", "w"):
            if x.get(a):
                f = P.asarray(x[a][:3], float)
                l = float(P.linalg.norm(f))
                if l > 1e-12:
                    p, q = _apply(T, [list(c), (P.asarray(c, float) + f / l).tolist()])
                    x[a] = (l * P.subtract(q, p)).tolist() + list(x[a][3:])


def links(m):
    """[(load, "v2", the link)] – every value taken from the project."""
    return [(x, k, q) for x in list(m["loads"]) + list(m.get("parts") or ()) for k, q in (x.get("f") or {}).items()]


def get_load(m, ref, case):
    out = [0.0] * 6
    for x in m["loads"]:
        if x["on"] == ref and x["case"] == case:
            out = [a + float(b or 0) for a, b in zip(out, x["v"])]
    return out


# ------------------------------------------------------------------------------------------------ snow and wind on the model
# zones: [{"p": corners, "n": the outward normal, "v": the load at the corners or one [kN/m²], "plan": snow – per area of the
# horizontal projection, downwards; else – along the normal (+ pressure), "name"}]
def clip_convex(P, Q):
    """The part of the flat polygon P (2D) inside the convex polygon Q."""
    Q = np.asarray(Q, float)
    if K._poly_area2d(Q) < 0:
        Q = Q[::-1]
    P = [np.asarray(p, float) for p in P]
    for k in range(len(Q)):
        a, d = Q[k], Q[(k + 1) % len(Q)] - Q[k]
        side = lambda p: d[0] * (p[1] - a[1]) - d[1] * (p[0] - a[0])
        out = []
        for i, p in enumerate(P):
            q = P[(i + 1) % len(P)]
            s, t = side(p), side(q)
            if s >= 0:
                out.append(p)
            if (s >= 0) != (t >= 0):
                out.append(p + s / (s - t) * (q - p))
        P = [p for i, p in enumerate(out) if np.linalg.norm(p - out[i - 1]) > 1e-9]
        if len(P) < 3:
            return []
    return P


def is_convex(P):
    P = np.asarray(P, float)
    d = np.roll(P, -1, axis=0) - P
    e = np.roll(d, -1, axis=0)
    c = d[:, 0] * e[:, 1] - d[:, 1] * e[:, 0]
    tol = 1e-9 * max(float(np.abs(c).max()), 1e-30)
    return bool((c >= -tol).all() or (c <= tol).all())


def flat_zones(zones):
    """The zones with a load linear over them: g, v, w (kN/m²; one not linear – cut into triangles) and their planes."""
    out = []

    def put(z, P, val):
        P = np.asarray(P, float)
        n = np.asarray(z["n"], float)
        n = n / np.linalg.norm(n)
        A = np.column_stack([np.ones(len(P)), P[:, :2]]) if z.get("plan") else None
        x = dict(p=P, n=n, c=P.mean(axis=0), plan=bool(z.get("plan")), name=z.get("name", ""), v=float(val[0]), w=None, g=None)
        if np.ptp(val) > 1e-9:
            if A is None:                                # (wind – constant in every zone)
                x["v"] = float(np.mean(val))
                out.append(x)
                return True
            k, *_ = np.linalg.lstsq(A, val, rcond=None)
            if np.abs(A @ k - val).max() > 1e-6 * max(np.abs(val).max(), 1e-9):
                return False
            d = np.array([k[1], k[2], 0.0])
            t = P @ d
            a, b = P[int(t.argmin())], P[int(t.argmax())]
            u = d / float(d @ d)
            g0 = np.array([a[0], a[1], 0.0])
            x.update(g=[g0.tolist(), (g0 + u * float(t.max() - t.min())).tolist()], v=float(val.min()), w=float(val.max()))
        out.append(x)
        return True
    for z in zones:
        P, v = z["p"], np.broadcast_to(np.asarray(z["v"], float), (len(z["p"]),)).astype(float)
        if len(P) < 3 or not np.any(np.abs(v) > 1e-9):
            continue
        if not put(z, P, v):
            for k in range(1, len(P) - 1):
                put(z, [P[0], P[k], P[k + 1]], v[[0, k, k + 1]])
    return out


def match_map(pairs):
    """The building of the project fitted to the model by points: pairs – [(a point of the building, the point of the model)], at
    least three not in one line in plan. In plan – the best affine map (turned, stretched, mirrored, skewed), the heights –
    linear between the levels of the points, beyond them unstretched; verticals stay vertical. → (map(points), the largest
    distance of a mapped point from the one shown [m])."""
    if len(pairs) < 3:
        raise K.FemError("wskaż co najmniej trzy punkty na budynku i tyle samo na modelu")
    P, Q = (np.asarray([p[k] for p in pairs], float) for k in (0, 1))
    for X, what in ((P, "budynku"), (Q, "modelu")):
        d = X[:, :2] - X[:, :2].mean(axis=0)
        w = np.linalg.svd(d, compute_uv=False)
        if w[1] < 1e-3 * max(w[0], 1e-9):
            raise K.FemError(f"punkty {what} leżą w rzucie na jednej linii – wskaż też punkt obok niej")
    A = np.linalg.lstsq(np.column_stack([P[:, :2], np.ones(len(P))]), Q[:, :2], rcond=None)[0]
    lev = []
    for z in sorted(P[:, 2]):
        if not lev or z - lev[-1] > 1e-3:
            lev.append(float(z))
    to = [float(np.mean(Q[np.abs(P[:, 2] - z) <= 1e-3, 2])) for z in lev]
    if any(b - a < 1e-3 for a, b in zip(to[:-1], to[1:])):
        raise K.FemError("wysokości punktów nie pasują do siebie – punkt wyższy na budynku musi być wyższy także na modelu")

    def f(X):
        X = np.asarray(X, float).reshape(-1, 3)
        z = np.interp(X[:, 2], lev, to) + np.minimum(X[:, 2] - lev[0], 0) + np.maximum(X[:, 2] - lev[-1], 0)
        return np.column_stack([np.column_stack([X[:, :2], np.ones(len(X))]) @ A, z])
    return f, float(np.linalg.norm(f(P) - Q, axis=1).max())


def match_zones(zones, pairs):
    """The zones of a building fitted by points (match_map)."""
    f, _ = match_map(pairs)
    out = []
    for z in zones:
        P, n = np.asarray(z["p"], float), np.asarray(z["n"], float)
        R = f(P)
        n1 = K._plane(R)[1]
        c = P.mean(axis=0)                               # the outward side: a point pushed out of the building stays outside
        d = (f([c + 1e-3 * n]) - f([c]))[0]
        out.append(dict(z, p=R, n=n1 if float(n1 @ d) >= 0 else -n1))
    return out


def surfaces(zones):
    """The surfaces of the building the zones lie on: [(the outward normal, corners)] – zones of one plane together."""
    g = []
    for z in zones:
        P, n = np.asarray(z["p"], float), np.asarray(z["n"], float)
        n = n / np.linalg.norm(n)
        s = next((s for s in g if float(s[0] @ n) > 1 - 1e-6 and abs(float((P[0] - s[1]) @ n)) < 1e-3), None)
        s[2].append(P) if s else g.append((n, P[0], [P]))
    out = []
    for n, c, Ps in g:
        u = np.cross(n, [0, 0, 1.0] if abs(n[2]) < 0.9 else [0, 1.0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        X = np.vstack(Ps) - c
        q = sorted({(round(float(a @ u), 6), round(float(a @ v), 6)) for a in X})
        h = []
        for way in (q, q[::-1]):                         # the convex outline
            k = []
            for p in way:
                while len(k) > 1 and (k[-1][0] - k[-2][0]) * (p[1] - k[-2][1]) - (k[-1][1] - k[-2][1]) * (p[0] - k[-2][0]) <= 1e-6:
                    k.pop()
                k.append(p)
            h += k[:-1]
        if len(h) > 2:
            out.append((n, np.array([c + a * u + b * v for a, b in h])))
    return out


def body_points(zones, box):
    """The corners of the building of the project (to be matched with points of the model): of its roof and walls, on the ground."""
    P = [q for _, S in surfaces(zones) for q in S]
    L, B = box
    P += [np.array([x, y, 0.0]) for x in (0.0, float(L)) for y in (0.0, float(B))]
    out = []
    for q in P:
        if not any(np.linalg.norm(q - o) < 1e-3 for o in out):
            out.append(np.asarray(q, float).round(6) + 0.0)
    return out


def place_zones(zones, box, rot, at):
    """The zones of a building box = (L, B) put on the model: turned by rot [°] about the middle of its plan, the middle and the
    ground level in the point at."""
    a = math.radians(rot)
    R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]]).round(12)
    c = np.array([box[0] / 2, box[1] / 2, 0.0])
    at = np.asarray(at, float)
    return [dict(z, p=((np.asarray(z["p"], float) - c) @ R.T + at), n=R @ np.asarray(z["n"], float)) for z in zones]


def _plate_frames(m, els):
    out = []
    for i in els:
        lp = m["els"][i]["p"][0]
        c, n, u, v, _ = K._plane(lp)
        out.append((i, np.asarray(lp, float), c, n, u, v))
    return out


def zone_loads(m, zones, els, tol):
    """The loads of the zones on the elements: [dict(on, kind, v, w, p, g, plan, s, name)] – on the plates lying in the plane of a
    zone (up to tol from it) areas; the bars lying in it take the load of a strip up to half of the distance to the next bar."""
    Z = flat_zones(zones)
    out = []
    plates = _plate_frames(m, [i for i in els if m["els"][i].get("role") in SURF and m["els"][i]["g"] == "face"])
    for z in Z:
        lo, hi = z["p"].min(axis=0) - tol, z["p"].max(axis=0) + tol
        for i, lp, c, n, u, v in plates:
            if (lp.max(axis=0) < lo).any() or (lp.min(axis=0) > hi).any() or \
                    abs(float(n @ z["n"])) < (0.85 if z["plan"] else 0.985) or \
                    not z["plan"] and abs(float((c - z["c"]) @ z["n"])) > tol:
                continue
            nz = z["n"] if float(n @ z["n"]) >= 0 else -z["n"]
            if z["plan"]:
                if abs(n[2]) < 0.05:
                    continue
                q, o = z["p"][:, :2], lp[:, :2]
                back = lambda p: [p[0], p[1], float(c[2] - (n[0] * (p[0] - c[0]) + n[1] * (p[1] - c[1])) / n[2])]
            else:
                f = lambda P: np.column_stack([(P - c) @ u, (P - c) @ v])
                q, o = f(z["p"]), f(lp)
                back = lambda p: (c + p[0] * u + p[1] * v).tolist()
            if is_convex(o):
                q = clip_convex(q, o)
            elif is_convex(q):
                q = clip_convex(o, q)
            if len(q) < 3 or abs(K._poly_area2d(np.asarray(q))) < 1e-4:
                continue
            P = [[round(x, 6) + 0.0 for x in back(p)] for p in q]
            if z["plan"]:                                # snow falls from above: what counts is the height over the plate
                g = np.mean(P, axis=0)
                if abs(float((g - z["c"]) @ z["n"]) / float(z["n"][2])) > tol:
                    continue
            d = np.array([0, 0, -1.0]) if z["plan"] else -(n if float(n @ z["n"]) >= 0 else -n)
            out.append(dict(on=i, kind="area", p=P, v=(d * z["v"]).tolist(), w=None if z["w"] is None else (d * z["w"]).tolist(),
                            g=z["g"], plan=z["plan"] or None, name=z["name"],
                            press=None if z["plan"] else 1 if (z["v"] or (z["w"] or 0.0)) >= 0 else -1))      # (the outside is known here)
    bars = [i for i in els if m["els"][i].get("role") == "pręty"]
    if bars:
        out += _zone_bars(m, Z, bars, tol)
    return out


def _zone_bars(m, Z, els, tol):
    surf = []                                            # the surfaces: zones of one plane
    for z in Z:
        s = next((s for s in surf if float(s[0]["n"] @ z["n"]) > 1 - 1e-6 and s[0]["plan"] == z["plan"] and
                  abs(float((z["c"] - s[0]["c"]) @ z["n"])) < 1e-3), None)
        s.append(z) if s else surf.append([z])
    seg = []                                             # the straight parts of the bars: (bar, start along it, a, b)
    for i in els:
        P, s = _path(m["els"][i])
        seg += [(i, float(s0), np.asarray(a, float), np.asarray(b, float)) for a, b, s0 in zip(P[:-1], P[1:], s)]
    out = []
    for zs in surf:
        n, c = zs[0]["n"], zs[0]["c"]
        mine = []
        for i, s0, a, b in seg:
            ln = float(np.linalg.norm(b - a))
            if ln > 1e-9 and abs(float((b - a) @ n)) / ln < 0.09 and max(abs(float((a - c) @ n)), abs(float((b - c) @ n))) <= tol:
                mine.append((i, s0, a, b, ln))
        if abs(n[2]) < 0.3:                              # a wall: columns and girts, not the rafters along its top
            mine = [x for x in mine if abs(x[3][2] - x[2][2]) / x[4] < 0.05 or abs(x[3][2] - x[2][2]) / x[4] > 0.995]
        if not mine:
            continue
        u = max(mine, key=lambda x: x[4])
        u = u[3] - u[2]
        u -= (u @ n) * n
        u /= np.linalg.norm(u)
        if any(abs(float((b - a) @ u)) < 0.995 * ln for _, _, a, b, ln in mine):
            raise K.FemError("zaznaczone pręty jednej połaci lub ściany mają różne kierunki – zaznacz tylko te, na które "
                             "obciążenie działa bezpośrednio (np. same krokwie albo same płatwie)")
        v = np.cross(n, u)
        f = lambda P: np.column_stack([(np.asarray(P) - c) @ u, (np.asarray(P) - c) @ v])
        at = [float(f([(a + b) / 2])[0, 1]) for _, _, a, b, _ in mine]
        rows = []
        for y in sorted(at):
            if not rows or y - rows[-1] > 0.02:
                rows.append(y)
        for (i, s0, a, b, ln), y in zip(mine, at):
            k = min(range(len(rows)), key=lambda j: abs(rows[j] - y))
            y0 = (rows[k - 1] + rows[k]) / 2 if k else -1e6
            y1 = (rows[k + 1] + rows[k]) / 2 if k + 1 < len(rows) else 1e6
            xa, xb = f([a, b])[:, 0]
            strip = [(min(xa, xb), y0), (max(xa, xb), y0), (max(xa, xb), y1), (min(xa, xb), y1)]
            got = []
            for z in zs:
                P = np.asarray(clip_convex(f(z["p"]), strip))
                if len(P) < 3:
                    continue
                xs = sorted(set(P[:, 0].round(6)))
                xs = [x for j, x in enumerate(xs) if not j or x - xs[j - 1] > 1e-4]

                def q(x):                                # the load of the strip at x: the width · the mean value
                    ys = []
                    for p, r in zip(P, np.roll(P, -1, axis=0)):
                        if (p[0] - x) * (r[0] - x) < 0:
                            ys.append(p[1] + (x - p[0]) / (r[0] - p[0]) * (r[1] - p[1]))
                    if len(ys) < 2:
                        return 0.0
                    y_, w_ = (min(ys) + max(ys)) / 2, max(ys) - min(ys)
                    val = z["v"]
                    if z["w"] is not None:
                        d = np.subtract(z["g"][1], z["g"][0])
                        r = c + x * u + y_ * v
                        val += (z["w"] - z["v"]) * float((r - z["g"][0]) @ d) / float(d @ d)
                    return w_ * val
                for x0, x1 in zip(xs[:-1], xs[1:]):
                    e = 1e-6 * (x1 - x0)
                    p0, p1 = q(x0 + e), q(x1 - e)
                    if max(abs(p0), abs(p1)) > 1e-9:
                        got.append((x0, x1, p0, p1, z["name"]))
            dir_ = np.array([0, 0, -1.0]) * abs(float(n[2])) if zs[0]["plan"] else -n
            join = []
            for x0, x1, p0, p1, name in sorted(got):     # equal neighbours – one load
                o = join[-1] if join else None
                if o and abs(o[1] - x0) < 1e-6 and max(abs(o[2] - o[3]), abs(p0 - p1), abs(o[3] - p0)) < 1e-6 * abs(p0):
                    o[1] = x1
                    if name not in o[4]:
                        o[4].append(name)
                else:
                    join.append([x0, x1, p0, p1, [name]])
            for x0, x1, p0, p1, name in join:
                if xb > xa:
                    s, q0, q1 = (x0 - xa, x1 - xa), p0, p1
                else:
                    s, q0, q1 = (xa - x1, xa - x0), p1, p0
                t = [s0 + min(max(k_ * ln / abs(xb - xa), 0.0), ln) for k_ in s]
                const = abs(q0 - q1) < 1e-6 * max(abs(q0), abs(q1))
                out.append(dict(on=i, kind="bar", s=[round(k_, 6) for k_ in t], v=(dir_ * q0).tolist(),
                                w=None if const else (dir_ * q1).tolist(), name=", ".join(dict.fromkeys(name))))
    return out


def zones_total(zones):
    """The resultant of the zones [kN]."""
    out = np.zeros(3)
    for z in flat_zones(zones):
        P = z["p"]
        a = np.cross(P - P[0], np.roll(P, -1, axis=0) - P[0]) / 2
        a = np.sign(float(a.sum(axis=0) @ z["n"])) * a
        d = np.array([0, 0, -1.0]) if z["plan"] else -z["n"]
        t = a @ (np.array([0, 0, 1.0]) if z["plan"] else z["n"])
        c = (P + np.roll(P, -1, axis=0) + P[0]) / 3
        for a_, q in zip(t, c):
            val = z["v"]
            if z["w"] is not None:
                g = np.subtract(z["g"][1], z["g"][0])
                val += (z["w"] - z["v"]) * float((q - z["g"][0]) @ g) / float(g @ g)
            out += a_ * val * d
    return out


def fit_zones(m, zones, box, els, tol, body=None, more=()):
    """(rot, at, the caught part of the load 0…1) – how the building lies on the elements. zones – of the building itself, more –
    those of what stands beside it, body – the zones giving its height and plan (a drift covers only a part of the roof).
    First the middle of the plan and the top put in those of the elements; when much of the load misses them – the edges
    and the tops of single elements (e.g. a higher building drawn too)."""
    ends = [np.array(points(m["els"][i]), float) for i in els]
    P = np.vstack(ends)
    lo, hi = P.min(axis=0), P.max(axis=0)
    top = max(float(np.max(np.asarray(z["p"], float)[:, 2])) for z in body or zones)
    size = lambda zs: sum(float(np.linalg.norm(zones_total([z]))) for z in zs)
    want, extra = max(size(zones), 1e-9), max(size(more), 1e-9)

    def caught(zs, rot, at):
        try:
            got = zone_loads(m, place_zones(zs, box, rot, at), els, tol)
        except K.FemError:
            return 0.0
        return sum(float(np.linalg.norm(part_total(m, x))) for x in got)
    best = None

    def look(xs, ys, zs):
        nonlocal best
        for z in zs:
            for rot in (0, 90, 180, 270):
                L, B = box if rot % 180 == 0 else box[::-1]
                for x in xs(L):
                    for y in ys(B):
                        at = [round(float(c), 4) + 0.0 for c in (x, y, z - top)]
                        a = min(caught(zones, rot, at) / want, 1.0)
                        b = min(caught(more, rot, at) / extra, 1.0) if len(more) and a > 0.5 else 0.0
                        k = (round(a, 2), round(b, 2), -round(abs(hi[0] - lo[0] - L) + abs(hi[1] - lo[1] - B), 3))
                        if best is None or k > best[0]:
                            best = (k, rot, at, a)
    look(lambda L: [(lo[0] + hi[0]) / 2], lambda B: [(lo[1] + hi[1]) / 2], [hi[2]])
    if best[0][0] < 0.9 and len(els) <= 60:
        tops = []
        for z in sorted((float(p[:, 2].max()) for p in ends), reverse=True):
            if all(abs(z - t) > 0.05 for t in tops):
                tops.append(z)
        mid = lambda k: [(lo[k] + hi[k]) / 2]
        look(lambda L: mid(0), lambda B: mid(1), tops[1:5])
        if best[0][0] < 0.9:
            look(lambda L: mid(0), lambda B: [lo[1] + B / 2, hi[1] - B / 2], tops[:4])
        if best[0][0] < 0.9:
            look(lambda L: [lo[0] + L / 2, hi[0] - L / 2], lambda B: mid(1) + [lo[1] + B / 2, hi[1] - B / 2], tops[:4])
    return best[1], best[2], best[3]
