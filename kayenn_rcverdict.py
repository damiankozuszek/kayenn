"""KAYENN – the checks of a design of reinforced concrete plates (kayenn_rc.Study) gathered: for every plate a short list – fulfilled or not, the
use of the resistance, the worst place and the map that shows it. Nothing is calculated here again. No Qt."""
import numpy as np

# the key, the name (Polish source), the word of the console
CHECKS = (("bend", "Zginanie i siły podłużne", "BENDING"), ("crack", "Rysy i naprężenia", "CRACKS"), ("defl", "Ugięcie z zarysowaniem", "DEFLECTION"),
          ("shear", "Ścinanie poza przebiciem", "SHEAR"), ("punch", "Przebicie", "PUNCHING"), ("wall", "Wyboczenie ściany", "BUCKLING"),
          ("fire", "Pożar", "FIRE"), ("bars", "Ułożone pręty", "BARS"))
NAMES = {k: n for k, n, _ in CHECKS}
# ok – fulfilled, stir – shear reinforcement needed and not laid, fail, none – not checked
ORDER = {"ok": 0, "stir": 1, "none": 2, "fail": 3}
STEEL = 0.8                                              # 7.2(5): σs ≤ k3·fyk


def vertical(P):
    """Is a plate with the contour P a wall."""
    P = np.asarray(P, float)
    n = np.cross(P - P[0], np.roll(P, -1, axis=0) - P[0]).sum(axis=0)
    return bool(abs(n[2]) < 0.3 * max(np.linalg.norm(n), 1e-12))


def _row(key, state, use=None, at=None, p=None, why="", **show):
    return dict(key=key, state=state, use=use, at=at, p=p, why=why, show=show)


def tension(s):
    """The bars needed for the tension of the ultimate states alone, shifted (n×4) [m²/m]."""
    import kayenn_rcdetail as D
    t = s._raw[1]
    return D.shift(s, t, t, s.sections(s.user["fi"]))[0]


def check(s):
    """{plate: [rows]} of the design."""
    from kayenn_rc import F_CONC, F_MAX, F_SLS, LAYERS
    out, ten = {}, tension(s)
    fl, eff, own = s.des["flag"], s.eff, s.user["n"] > 0
    with np.errstate(divide="ignore", invalid="ignore"):
        steel = np.where(ten > 1e-9, ten / np.maximum(eff, 1e-12), 0.0)
        steel = np.where(steel <= 1 + 3e-3, np.minimum(steel, 1.0), steel)
    judged = own | s.only[:, None]                       # (the calculated bars are always enough)
    steel = np.where(judged, steel, 0.0)
    dense = s.dense()
    gap, least = s.gap()
    near = [s.at(r["p"]) for r in s.punch or ()]
    near = [k if k is not None else int(np.argmin(np.linalg.norm(s.C - r["p"], axis=1))) for k, r in zip(near, s.punch or ())]
    for n, i in enumerate(s.ids):
        at, d = np.nonzero(s.pl == n)[0], s.pd[i]
        p, rows = d["p"], []
        # --- bending with axial forces
        st, use = steel[at], s.des["use"][at]
        e, j = np.unravel_index(int(np.argmax(st)), st.shape)
        q = int(np.argmax(use))
        crushed, much = (fl[at] & F_CONC) > 0, (fl[at] & F_MAX) > 0
        if crushed.any():
            k = int(np.argmax(np.where(crushed, use, -1)))
            rows.append(_row("bend", "fail", max(float(use[k]), 1.0), at[k], why="beton zmiażdżony", q="use"))
        elif st[e, j] > 1:
            bare = eff[at[e], j] <= 1e-9
            rows.append(_row("bend", "fail", None if bare else float(st[e, j]), at[e], why="brak prętów" if bare else "za mało prętów", q="short", layer=LAYERS[j]))
        elif much.any():
            k = at[int(np.argmax(much))]
            j = int(np.argmax(s.des["req"][k]))
            rows.append(_row("bend", "fail", None, k, why="zbrojenie ponad 4 % przekroju", q="as", layer=LAYERS[j], stage="req"))
        elif st[e, j] > use[q]:
            rows.append(_row("bend", "ok", float(st[e, j]), at[e], q="as", layer=LAYERS[j], stage="bars"))
        else:
            rows.append(_row("bend", "ok", float(use[q]), at[q], q="use"))
        # --- cracks, the stresses of the serviceability states
        if s.sls is not None:
            bare = s.bare[at]
            w = s.sls["w"][at] / np.array([p["wb"], p["wt"]])
            ss = s.sls["ss"][at] / (STEEL * p["fyk"])
            sc = s.sls["sc"][at] / d["fck"]
            if bare.any():
                k = at[int(np.argmax(np.where(bare, s.sls["cr"][at], -1)))]
                rows.append(_row("crack", "fail", None, k, why="zarysowany beton bez prętów", q="short", layer=LAYERS[int(np.argmax(s.short[k]))]))
            else:
                best = [(float(w[:, 0].max()), int(np.argmax(w[:, 0])), dict(q="w", layer="xb"), "rysy za szerokie"),
                        (float(w[:, 1].max()), int(np.argmax(w[:, 1])), dict(q="w", layer="xt"), "rysy za szerokie"),
                        (float(ss.max()), int(np.argmax(ss)), dict(q="ss"), "naprężenie w stali ponad 0,8·fyk"),
                        (float(sc.max()), int(np.argmax(sc)), dict(q="sc"), "ściskanie betonu ponad fck")]
                x, k, show, why = max(best, key=lambda z: z[0])
                bad = x > 1.01
                if not bad and ((fl[at] & F_SLS) > 0).any() and not judged[at].any():
                    bad, why = True, "rys nie da się ograniczyć zbrojeniem"
                rows.append(_row("crack", "fail" if bad else "ok", x, at[k], why=why if bad else "", **show))
        # --- the deflection
        rows.append(_defl(s, i, at))
        # --- the shear outside the zones of punching
        x = s.shear
        if x is not None:
            g = at[x["zone"][at] == 0]
            bad = at[(x["fail"] | x["thin"])[at]]
            if len(bad):
                k = bad[int(np.argmax(np.maximum(x["strut"], x["use"])[bad]))]
                rows.append(_row("shear", "fail", float(max(x["strut"][k], x["use"][k])), k,
                                 why="krzyżulce betonowe przeciążone" if x["fail"][k] else "za cienka na zbrojenie na ścinanie", q="v"))
            elif len(g):
                left = at[x["left"][at] > 0]
                if len(left):                            # (nothing laid – or not enough)
                    some = bool((x["laid"][left] > 0).any())
                    k = left[int(np.argmax(np.where(x["laid"][left] > 0, x["used"][left], x["use"][left] * (0 if some else 1))))]
                    rows.append(_row("shear", "fail" if some else "stir", float(x["used"][k]), k, why="za mało zbrojenia na ścinanie" if some else "potrzebne zbrojenie na ścinanie", q="asw"))
                else:
                    with_ = bool((x["asw"][at] > 0).any())
                    k = g[int(np.argmax(x["used"][g]))]
                    rows.append(_row("shear", "ok", float(x["used"][k]), k, why="z ułożonym zbrojeniem na ścinanie" if with_ else "", q="v"))
        # --- the punching
        L = [r for r, k in zip(s.punch or (), near) if s.pl[k] == n and r["state"] in ("ok", "bars", "fail", "size")]
        if L:
            size = [r for r in L if r["state"] == "size"]
            r = max(L, key=lambda r: (r["state"] == "fail", r.get("use", 0.0)))
            if r["state"] == "fail":
                rows.append(_row("punch", "fail", float(r["use"]), p=r["p"], why="nośność przekroczona", q="pu"))
            elif size:
                rows.append(_row("punch", "none", None, p=size[0]["p"], why="podaj wymiary podpory", q="pu"))
            else:
                from kayenn_rcstud import state
                use = lambda r: r["laid"]["use"] if state(r) in ("studs", "few") else r["use"]
                L = sorted(L, key=lambda r: ({"few": 2, "bars": 1}.get(state(r), 0), use(r)))
                r, st = L[-1], state(L[-1])
                thin = next((r for r in L if r.get("thin")), None)
                rows.append(_row("punch", "fail" if thin or st == "few" else "stir" if st == "bars" else "ok", float(thin["use"] if thin else use(r)), p=(thin or r)["p"],
                                 why="za cienka na zbrojenie na przebicie" if thin else "ułożone zbrojenie nie wystarcza" if st == "few" else
                                 "potrzebne zbrojenie na przebicie" if st == "bars" else "z ułożonym zbrojeniem na przebicie" if any(state(q) == "studs" for q in L) else "", q="pu"))
        # --- the slenderness of a wall
        w = s.walls
        if abs(s.R[at[0], 2, 2]) < 0.3:
            g = at[np.isin(at, w.at)]
            held = g[w.kind[g] < 2]
            if not p["wall2"]:
                rows.append(_row("wall", "none", why="wyłączone w parametrach"))
            elif len(g) and len(held) < len(g):
                rows.append(_row("wall", "none", None, g[w.kind[g] == 2][0], why="brak podparcia z boku"))
            elif len(held):
                k = held[int(np.argmax(w.lam[held] / w.lim[held]))]
                rows.append(_row("wall", "ok", None, k, why="smukła – uwzględniono efekty II rzędu" if w.lam[k] > w.lim[k] else "krępa", q="lam"))
        # --- the fire
        if p["fire"]:
            x = s.fire
            if p["only"] and not own[at].any():
                rows.append(_row("fire", "none", why="brak prętów"))
            elif not x or i in x["none"]:
                rows.append(_row("fire", "none", why="beton poza tablicami normy"))
            else:
                k = at[int(np.nanargmax(x["use"][at]))]
                bad, slim = x["use"][k] > 1 + 1e-9, x["slim"][at].any()
                rows.append(_row("fire", "fail" if bad or slim else "ok", float(x["use"][k]), k, why=("grubość" if x["h"][k] < x["hreq"][k] - 1e-6 else "za mała otulina") if bad else
                                 "ściana wyższa niż 40 grubości" if slim else "", q="fire"))
        # --- the bars laid by the user
        if judged[at].any():
            sh = s.short[at]
            e, j = np.unravel_index(int(np.argmax(sh)), sh.shape)
            tight = (gap[at] < least[at] - 1e-6)
            if sh[e, j] > 0:
                loose = s.loose[at[e], j]
                rows.append(_row("bars", "fail", None, at[e], why="za słabe zakotwienie przy krawędzi" if loose else f"brakuje do {sh[e, j] * 1e6:.0f} mm²/m", q="short", layer=LAYERS[j]))
            elif tight.any():
                rows.append(_row("bars", "fail", None, at[int(np.argmax(tight))], why="za mały odstęp prętów (8.2(2))", q="s", layer="xb", stage="bars"))
            else:
                rows.append(_row("bars", "ok", q="as", layer="xb", stage="user"))
        elif dense[at].any() or (gap[at] < least[at] - 1e-6).any():
            k = at[int(np.argmax(dense[at] | (gap[at] < least[at] - 1e-6)))]
            rows.append(_row("bars", "fail", None, k, why="za mały odstęp prętów (8.2(2))", q="s", layer=LAYERS[int(np.argmax(s.des["req"][k]))], stage="req"))
        for r in rows:
            if r["p"] is None and r["at"] is not None:
                r["p"] = s.C[r["at"]]
        out[i] = rows
    return out


def _defl(s, i, at):
    if not s.linear:
        return _row("defl", "none", why="tylko dla modeli liniowych")
    if not s.defl:
        return _row("defl", "none", why="nie policzono")
    if s.bare[at].any():
        return _row("defl", "none", why="brak prętów w zarysowanym betonie", q="f")
    nd, best = np.unique([int(k) for e in s.el[at] for k in s.fe.shells[e]["n"]]), None
    lost = False
    for name, q in s.defl.items():
        r = q["r"][nd]
        k = int(np.argmax(r))
        if best is None or r[k] > best[0]:
            best = float(r[k]), s.fe.X[nd[k]], name
        lost |= any(x["at"] is None for x in q["slabs"] if i in x["ids"])
        for x, d in zip(q["own"], s.m["rc"]["spans"]):
            if x["f"] is not None and x["ratio"] > best[0]:
                m = (np.asarray(d["p"][0], float) + np.asarray(d["p"][1], float)) / 2
                if s.at(m) in at:
                    best = float(x["ratio"]), m, name
    if lost and best[0] <= 0:
        return _row("defl", "none", why="brak podpór – wskaż przęsło", q="f")
    return _row("defl", "fail" if best[0] > 1 + 1e-9 else "ok", best[0], p=best[1], why="ugięcie za duże" if best[0] > 1 + 1e-9 else "", q="fr", cmb=best[2])


def joined(V):
    """The worst row of every check over all the plates: [(plate, row)]."""
    out = []
    for k, _, _ in CHECKS:
        L = [(i, r) for i, rows in V.items() for r in rows if r["key"] == k]
        if L:
            out.append(max(L, key=lambda x: (ORDER[x[1]["state"]] if x[1]["state"] != "stir" else 1, x[1]["use"] if x[1]["use"] is not None else 1e9 if x[1]["state"] == "fail" else 0.0)))
    return out
