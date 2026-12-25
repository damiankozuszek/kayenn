"""KAYENN – the combinations of actions of PN-EN 1990 (with AC:2010, Ap1, Ap2 and the national annex) made from the load
cases of a model. No Qt.

A load case has: kind – the kind of the action (KINDS), grp – a group (a text), psi – own [ψ0, ψ1, ψ2] (kind „V”).
What acts together:
  permanent          always all; one source – γG,sup or γG,inf for all of them (Table A1.2(B), note 3); different groups –
                     different sources, each with its own γG
  imposed A–H        one action (PN-EN 1991-1-1, 3.3.1(2)P): all of it leads or accompanies, every case with the ψ of its
                     category; the cases are free – each may be absent; one group – act together, different groups – never
                     together; category H (roofs) never together with snow or wind (3.3.2(1))
  snow, wind, temp.  one action each: only one case (or group of cases) at a time
  other variable     every case (or group) – an action of its own
  arrangements       the divided imposed cases (kayenn_pattern) – also only in the zones of an arrangement: `pat` of a combination
  accidental         one case (group) at a time, only in the accidental combinations
A combination list of a linear model needs only the combinations that can govern: those lying between others are left out
(6.10a with γG,inf only; 6.10b with ξγG and no variable action)."""
import itertools

# key: (the text in the table, the full name, the keyword of the console, the class, (ψ0, ψ1, ψ2) of Table A1.1)
KINDS = {
    "G": ("stałe", "Stałe – ciężar własny, warstwy, wyposażenie stałe", "PERMANENT", "G", None),
    "A": ("użytkowe A", "Użytkowe, kategoria A – powierzchnie mieszkalne", "A", "I", (0.7, 0.5, 0.3)),
    "B": ("użytkowe B", "Użytkowe, kategoria B – powierzchnie biurowe", "B", "I", (0.7, 0.5, 0.3)),
    "C": ("użytkowe C", "Użytkowe, kategoria C – miejsca zebrań", "C", "I", (0.7, 0.7, 0.6)),
    "D": ("użytkowe D", "Użytkowe, kategoria D – powierzchnie handlowe", "D", "I", (0.7, 0.7, 0.6)),
    "E": ("użytkowe E", "Użytkowe, kategoria E – powierzchnie magazynowe", "E", "I", (1.0, 0.9, 0.8)),
    "F": ("użytkowe F", "Użytkowe, kategoria F – ruch pojazdów do 30 kN", "F", "I", (0.7, 0.7, 0.6)),
    "P": ("użytkowe G", "Użytkowe, kategoria G – ruch pojazdów ponad 30 kN do 160 kN", "G", "I", (0.7, 0.5, 0.3)),
    "H": ("dach H", "Użytkowe, kategoria H – dachy", "H", "I", (0.0, 0.0, 0.0)),
    "S": ("śnieg", "Śnieg – miejscowość do 1000 m n.p.m.", "SNOW", "S", (0.5, 0.2, 0.0)),
    "SH": ("śnieg > 1000", "Śnieg – miejscowość powyżej 1000 m n.p.m.", "SNOWHIGH", "S", (0.7, 0.5, 0.2)),
    "W": ("wiatr", "Wiatr", "WIND", "W", (0.6, 0.2, 0.0)),
    "T": ("temperatura", "Temperatura (nie pożarowa)", "TEMPERATURE", "T", (0.6, 0.5, 0.0)),
    "V": ("inne zmienne", "Inne zmienne – własne współczynniki ψ", "OTHER", "V", (1.0, 1.0, 1.0)),
    "X": ("wyjątkowe", "Wyjątkowe", "ACCIDENTAL", "X", None),
    "XS": ("śnieg wyj.", "Śnieg wyjątkowy (PN-EN 1991-1-3)", "SNOWACC", "X", None),
    "N": ("pomiń", "Bez kombinacji – tylko osobny przypadek", "NONE", "N", None),
}
# the limit states: key: (prefix of the names, the title of the list, the keyword, SLS?)
SETS = {
    "str": ("SGN", "SGN – nośność (STR)", "STR", False),
    "equ": ("SGN EQU", "SGN – równowaga statyczna (EQU)", "EQU", False),
    "geo": ("SGN GEO", "SGN – podłoże (GEO, zestaw C)", "GEO", False),
    "acc": ("SGN wyj.", "SGN – sytuacja wyjątkowa", "ACC", False),
    "char": ("SGU char.", "SGU – kombinacja charakterystyczna", "CHAR", True),
    "freq": ("SGU częsta", "SGU – kombinacja częsta", "FREQ", True),
    "quasi": ("SGU quasi", "SGU – kombinacja quasi-stała", "QUASI", True),
}
RULES = {"ab": ("6.10a i 6.10b", "6.10AB"), "610": ("6.10", "6.10")}
DEFAULT_SETS = ("str", "acc", "char", "freq", "quasi")
MOST = 5000                                              # the longest list made
XI_G = 1.15                                              # ξ γG,sup = 0.85 · 1.35 ≅ 1.15 (Table A1.2(B), note 2)


class ComboError(ValueError):
    pass


def kind(c):
    """The kind of a load case (None – not chosen); the case with the self weight of the structure is permanent."""
    k = c.get("kind")
    return k if k in KINDS else "G" if c.get("gravity") else None


def psi(c):
    """(ψ0, ψ1, ψ2) of a load case – None: not a variable action."""
    k = kind(c)
    if k == "V" and c.get("psi"):
        return tuple(float(x) for x in c["psi"])
    return KINDS[k][4] if k else None


def settings(m):
    a = m.get("combo_auto") or {}
    return dict(on=bool(a.get("on")), rule=a.get("rule") if a.get("rule") in RULES else "ab",
                sets=[k for k in SETS if k in (a["sets"] if a.get("sets") is not None else DEFAULT_SETS)],
                skip=a.get("skip") or [])


def _units(cases):
    """The cases by groups: [names acting together] – a case without a group stands alone; the order kept."""
    out, at = [], {}
    for c in cases:
        g = (c.get("grp") or "").strip().lower()
        if g and g in at:
            at[g].append(c["name"])
        else:
            out.append([c["name"]])
            if g:
                at[g] = out[-1]
    return out


def _check(cases):
    bad = [c["name"] for c in cases if kind(c) is None]
    if bad:
        raise ComboError("wybierz rodzaj " + ("przypadku: " if len(bad) == 1 else "przypadków: ") + ", ".join(bad))
    c = next((c for c in cases if c.get("gravity") and kind(c) not in ("G", "N")), None)
    if c is not None:
        raise ComboError(f"ciężar własny konstrukcji jest w przypadku „{c['name']}”, który nie jest stały")


def _actions(cases):
    """The variable actions: [[a set of cases acting at the same time, …]]."""
    of = lambda cl: [c for c in cases if KINDS[kind(c)][3] == cl]
    out = []
    imp = of("I")
    if imp:
        free = [c["name"] for c in imp if not (c.get("grp") or "").strip()]
        groups = _units([c for c in imp if (c.get("grp") or "").strip()])
        n = 2 ** len(free) * (len(groups) + 1)
        if n > 4 * MOST:
            raise ComboError(f"{len(imp)} przypadków użytkowych działających niezależnie daje za dużo kombinacji – nadaj "
                             "grupy przypadkom, które działają razem albo nigdy nie działają razem")
        opts = []
        for bits in itertools.product((1, 0), repeat=len(free)):
            on = [f for f, b in zip(free, bits) if b]
            opts += [on + g for g in ([], *groups) if on or g]
        out.append(opts)
    for cl in "SWT":
        u = _units(of(cl))
        if u:
            out.append(u)
    return out + [[u] for u in _units(of("V"))]


def generate(m):
    """The combinations of the settings of the model: [dict(name, f, ls, eq, auto)]; ComboError – what is missing."""
    cases, st = m["cases"], settings(m)
    _check(cases)
    if not st["sets"]:
        raise ComboError("wybierz przynajmniej jeden rodzaj kombinacji")
    K = {c["name"]: KINDS[kind(c)][3] for c in cases}
    roof = {c["name"] for c in cases if kind(c) == "H"}
    P = {c["name"]: psi(c) for c in cases}
    perm = {}
    for c in cases:
        if K[c["name"]] == "G":
            perm.setdefault((c.get("grp") or "").strip().lower(), []).append(c["name"])
    perm = list(perm.values())
    acts = _actions(cases)
    n = 2 ** len(perm) if len(perm) < 20 else MOST * 10
    for a in acts:
        n *= len(a) + 1
    if n > 20 * MOST:
        raise ComboError("te przypadki dają za dużo kombinacji – zmniejsz ich liczbę grupami albo rodzajem „pomiń”")
    sels = []
    for q in itertools.product(*[[None, *a] for a in acts]):
        s = [x for x in q if x]
        names = {x for u in s for x in u}
        if not (names & roof and any(K[x] in "SW" for x in names)):
            sels.append(s)
    sels.sort(key=len)
    acc = _units([c for c in cases if K[c["name"]] == "X"])
    snow = {c["name"] for c in cases if kind(c) == "XS"}
    out, seen = [], set()
    skip = {(x[0], tuple(sorted(x[1].items())), x[2] if len(x) > 2 else "") for x in st["skip"]}
    part, lay = _arranged(m)
    now = ""
    used = {c["name"] for c in m.get("combos") or () if not c.get("auto")}
    count = {}

    def put(ls, eq, f):
        f = {c["name"]: round(f[c["name"]], 4) for c in cases if round(f.get(c["name"], 0.0), 4)}
        if now and not part & set(f):
            return
        key = (ls, tuple(sorted(f.items())), now)
        if not f or key in seen:
            return
        seen.add(key)
        if key in skip:
            return
        while True:
            count[ls] = count.get(ls, 0) + 1
            name = f"{SETS[ls][0]} {count[ls]}"
            if name not in used:
                break
        out.append(dict(name=name, f=f, ls=ls, eq=eq, auto=True, **({"pat": now} if now else {})))
        if len(out) > MOST:
            raise ComboError(f"kombinacji jest ponad {MOST} – zmniejsz ich liczbę grupami albo rodzajem „pomiń”")

    def permanent(sup, inf):
        """The factors of the permanent cases: every source unfavourable or favourable; (factors, how many sup)."""
        for bits in itertools.product((1, 0), repeat=len(perm)) if sup != inf else [(1,) * len(perm)]:
            yield {x: sup if b else inf for u, b in zip(perm, bits) for x in u}, sum(bits)

    def variable(s, lead, first, rest):
        """The factors of the variable cases: first(ψ) of the leading action, rest(ψ) of the others."""
        return {x: (first if i == lead else rest)(P[x]) for i, u in enumerate(s) for x in u}

    def fundamental(ls, eq, sup, inf, q):
        for s in sels:
            for g, _ in permanent(sup, inf):
                for lead in range(max(len(s), 1)):
                    put(ls, eq, {**g, **variable(s, lead, lambda p: q, lambda p: q * p[0])})

    for ls in st["sets"]:
        for now in ("", *lay):
            if ls == "str" and st["rule"] == "ab":
                for s in sels:
                    for g, k in permanent(1.35, 1.0):        # 6.10a
                        if k:
                            put(ls, "6.10a", {**g, **variable(s, -1, None, lambda p: 1.5 * p[0])})
                    for g, k in permanent(XI_G, 1.0):        # 6.10b
                        for lead in range(len(s)):
                            put(ls, "6.10b", {**g, **variable(s, lead, lambda p: 1.5, lambda p: 1.5 * p[0])})
                        if not s and not k:
                            put(ls, "6.10b", g)
            elif ls == "str":
                fundamental(ls, "6.10", 1.35, 1.0, 1.5)
            elif ls == "equ":
                fundamental(ls, "6.10", 1.1, 0.9, 1.5)
            elif ls == "geo":
                fundamental(ls, "6.10", 1.0, 1.0, 1.3)
            elif ls == "acc":
                for a in acc:
                    for s in sels:
                        names = {x for u in s for x in u}
                        if set(a) & snow and (names & roof or any(K[x] == "S" for x in names)):
                            continue                         # (the exceptional snow lies instead of the usual one)
                        for lead in range(max(len(s), 1)):
                            put(ls, "6.11b", {**next(permanent(1.0, 1.0))[0], **{x: 1.0 for x in a},
                                              **variable(s, lead, lambda p: p[1], lambda p: p[2])})
            else:
                for s in sels:
                    for lead in range(max(len(s), 1)):
                        g = next(permanent(1.0, 1.0))[0]
                        first, rest, eq = dict(char=(lambda p: 1.0, lambda p: p[0], "6.14b"),
                                               freq=(lambda p: p[1], lambda p: p[2], "6.15b"),
                                               quasi=(lambda p: p[2], lambda p: p[2], "6.16b"))[ls]
                        put(ls, eq, {**g, **variable(s, lead, first, rest)})
    return out


def skipped(c):
    """An automatic combination as an entry of the list of those left out."""
    return [c["ls"], dict(c["f"])] + ([c["pat"]] if c.get("pat") else [])


def _arranged(m):
    """(the divided imposed cases, the keys of the arrangements)."""
    if not (m.get("pattern") or {}).get("on"):
        return set(), []
    import kayenn_pattern as P
    p = P.of(m)
    return (set(P.divided(m)), list(p["layouts"])) if p else (set(), [])


def update(m):
    """The automatic list made again (when it is on): None – done, a text – why it cannot be (the old list stays)."""
    if not settings(m)["on"]:
        return None
    try:
        new = generate(m)
    except ComboError as ex:
        return str(ex)
    m["combos"] = new + [c for c in m.get("combos") or () if not c.get("auto")]
    return None


def clear(m):
    m["combos"] = [c for c in m.get("combos") or () if not c.get("auto")]
    if m.get("combo_auto"):
        m["combo_auto"].update(on=False, skip=[])


def remove(m, name):
    """A combination taken away; an automatic one does not come back with the next list."""
    c = next(c for c in m["combos"] if c["name"] == name)
    m["combos"].remove(c)
    if c.get("auto"):
        m["combo_auto"].setdefault("skip", []).append(skipped(c))


def rename(m, old, new):
    """The new name of a load case in the combinations."""
    for f in [c.get("f") or {} for c in m.get("combos") or ()] + [x[1] for x in settings(m)["skip"]]:
        if old in f:
            f[new] = f.pop(old)


def formula(c, cases, fmt, note=None):
    """1,15 · Ciężar własny + 1,5 · Użytkowe; fmt – a number as a text; note – {case: a text after its name}."""
    out = ""
    for x in cases:
        v = float((c.get("f") or {}).get(x["name"]) or 0)
        if v:
            n = x["name"] + (note or {}).get(x["name"], "")
            t = n if abs(v) == 1 else f"{fmt(abs(v))} · {n}"
            out += (" − " if out else "−") + t if v < 0 else (" + " if out else "") + t
    return out
