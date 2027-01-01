"""The nonlinear statics: plastic limit loads, cracking, slip of bars, contact, cables, stages – against solutions of the limit
analysis, closed formulas and integrated differential equations. The groups run one by one: fem_nonlinear.py [names]."""
from fem_common import *
OUT, WANT = [], [a for a in sys.argv[1:]]
FY = 235.0
Y = dict(on=True, fy=FY)
steel = own(210e6, 0.3)


def go(f):
    if not WANT or f.__name__ in WANT:
        f()


@go
def N1():
    e = Example("N1", "Nośność graniczna ramy portalowej", "Limit load of a portal frame").text("data",
        "Rama 6 × 4 m utwierdzona, pręty 0,1 × 0,1 m, fy = 235 MPa; siła pozioma H = 30 kN w narożu i pionowa V = 60 kN w środku rygla, mnożnik λ.",
        "A frame 6 × 4 m with fixed feet, bars 0.1 × 0.1 m, fy = 235 MPa; a horizontal force H = 30 kN at the corner and a vertical one V = 60 kN in the middle of the beam, the factor λ."
        ).text("hand", "Metoda kinematyczna: najmniejszy mnożnik z mechanizmów belkowego (4Mp), przechyłowego (4Mp) i złożonego (6Mp).",
               "The kinematic method: the least factor of the mechanisms of the beam (4Mp), of sway (4Mp) and the combined one (6Mp).")
    B, H, V, P = 6.0, 4.0, 60.0, 30.0
    Mp = 235e3 * 0.1 ** 3 / 4
    lam = min(4 * Mp / (V * B / 2), 4 * Mp / (P * H), 6 * Mp / (V * B / 2 + P * H))

    def frame(**k):
        s = new(0.5)
        b = [bar(s, p, q, rect(.1, .1), steel, **k) for p, q in (((0, 0, 0), (0, 0, H)), ((0, 0, H), (B, 0, H)), ((B, 0, H), (B, 0, 0)))]
        for q in [(0, 0, z) for z in (1, 2, 3, 4)] + [(B, 0, z) for z in (1, 2, 3, 4)] + [(x, 0, H) for x in (1, 2, 4, 5)]:
            sup(s, spot(s, q), [0, 1, 0, 1, 0, 1])
        sup(s, f"{b[0]}/v1", FIX), sup(s, f"{b[2]}/v2", FIX)
        load(s, f"{b[0]}/v2", P), load(s, spot(s, (B / 2, 0, H)), 0, 0, -V)
        return s
    s = frame(plast=Y)
    s["limit"] = "load"
    e.cmp("mnożnik graniczny, przekroje włókniste", "limit factor, sections of fibres", lam, solve(s)[1][0].lam_u, "", 0.01)
    s = frame(nosnosc=dict(My=Mp, po="uplastycznienie"))
    for l_ in s["loads"]:
        l_["v"] = [3 * x for x in l_["v"]]
    e.cmp("mnożnik graniczny, przeguby plastyczne (zadana nośność My)", "limit factor, plastic hinges (the strength My given)", lam, solve(s)[1][0].lam * 3, "", 0.005)
    OUT.append(e)


@go
def N2():
    e = Example("N2", "Przekrój prostokątny zginany z siłą podłużną", "Rectangular section in bending with an axial force").text("data",
        "Wspornik 1 m, 0,1 × 0,2 m, fy = 235 MPa, na końcu siła rozciągająca 3000 kN i moment 120 kNm rosnące razem.",
        "A cantilever of 1 m, 0.1 × 0.2 m, fy = 235 MPa, at its tip a tension of 3000 kN and a moment of 120 kNm growing together.").text("hand",
        "Krzywa interakcji M/Mp + (N/Np)² = 1.", "The interaction curve M/Mp + (N/Np)² = 1.")
    Np, Mp = FY * 1e3 * 0.02, FY * 1e3 * 0.1 * 0.2 ** 2 / 4
    lam = bisect(lambda x: x * 120 / Mp + (x * 3000 / Np) ** 2 - 1, 0, 5)
    s = new(1.0, limit="load")
    i = bar(s, (0, 0, 0), (1, 0, 0), rect(.1, .2), steel, plast=Y)
    sup(s, f"{i}/v1", FIX), load(s, f"{i}/v2", 3000, 0, 0, 0, 120, 0)
    e.cmp("mnożnik graniczny", "limit factor", lam, solve(s)[1][0].lam_u, "", 0.01)
    OUT.append(e)


@go
def N3():
    e = Example("N3", "Nośność graniczna płyty okrągłej", "Limit load of a circular plate").text("data",
        "Płyta stalowa R = 1 m, t = 20 mm, fy = 235 MPa, utwierdzona na obwodzie; ćwiartka wielokąta o 48 bokach.",
        "A steel plate R = 1 m, t = 20 mm, fy = 235 MPa, clamped round it; a quarter of a polygon of 48 sides.").text("hand",
        "Równowaga (r·m_r)′ = m_φ − p·r²/2 z warunkiem plastyczności Hubera–Misesa, całkowana od środka; p dobrane tak, że m_r(R) = −2mp/√3.",
        "The equilibrium (r·m_r)′ = m_φ − p·r²/2 with the yield condition of Huber–Mises, integrated from the centre; p such that m_r(R) = −2mp/√3.")

    def rim(p, n=4000):
        m, h = 1.0, 1 / n
        f = lambda r, m: ((m + math.sqrt(max(4 - 3 * m * m, 0))) / 2 - p * r * r / 2 - m) / r
        for k in range(1, n):
            r = k * h
            a = f(r, m); b = f(r + h / 2, m + h / 2 * a); c = f(r + h / 2, m + h / 2 * b); d = f(r + h, m + h * c)
            m += h / 6 * (a + 2 * b + 2 * c + d)
            if m <= -2 / math.sqrt(3):
                return -1.0                                            # (already before the edge: p too large)
        return 1.0
    p = bisect(rim, 5, 20)
    mp = FY * 1e3 * 0.02 ** 2 / 4
    got = []
    for h in (0.05, 0.03):
        s = new(h, limit="load")
        an = [k * math.pi / 24 for k in range(13)]
        i = plate(s, [(0, 0, 0)] + [(math.cos(a), math.sin(a), 0) for a in an], 0.02, steel, plast=Y)
        for k, (q, _) in enumerate(M.edges(s["els"][i]), 1):
            on = lambda ax: all(abs(x[ax]) < 1e-9 for x in q)
            sup(s, f"{i}/e{k}", [0, 1, 0, 1, 0, 1] if on(1) else [1, 0, 0, 0, 1, 1] if on(0) else FIX)
        load(s, i, 0, 0, -100)
        got.append(solve(s)[1][0].lam_u * 100 / mp)
    e.cmp("p·R²/mp, siatka 0,03 m", "p·R²/mp, mesh 0.03 m", p, got[1], "", 0.05)
    e.cmp("p·R²/mp, ekstrapolacja liniowa z siatek 0,05 i 0,03 m", "p·R²/mp, extrapolated from the meshes 0.05 and 0.03 m", p, got[1] - 1.5 * (got[0] - got[1]), "", 0.02)
    e.text("note", "Przegub plastyczny przy utwierdzeniu ma w modelu szerokość elementu, więc wynik jest zawyżony proporcjonalnie do boku siatki: 0,08 m – o 10 %, 0,05 m – o 7 %, 0,03 m – o 4 %. W strefach przewidywanych załomów siatkę trzeba zagęścić.",
           "The plastic hinge at the clamped edge has the width of an element, so the result is too high in proportion to the mesh: 0.08 m by 10 %, 0.05 m by 7 %, 0.03 m by 4 %. The mesh has to be refined where the yield lines are expected.")
    OUT.append(e)


@go
def N4():
    e = Example("N4", "Nośność graniczna rury grubościennej (bryły)", "Limit pressure of a thick tube (solids)").text("data",
        "Promienie 0,1 i 0,2 m, fy = 235 MPa bez wzmocnienia, płaski stan odkształcenia; ćwiartka z brył TET10.",
        "Radii 0.1 and 0.2 m, fy = 235 MPa without hardening, plane strain; a quarter of TET10 solids.").text("hand", "p = 2/√3 · fy · ln(b/a).", "p = 2/√3 · fy · ln(b/a).")
    a, b, n = 0.1, 0.2, 9
    an = np.linspace(0, math.pi / 2, n + 1)
    s = new(0.025, limit="load")
    i = prism(s, [(a * math.cos(q), a * math.sin(q), 0) for q in an][::-1] + [(b * math.cos(q), b * math.sin(q), 0) for q in an], (0, 0, 0.025), own(210e6, 0.3), plast=Y)
    for ax, v in ((0, 0.0), (1, 0.0), (2, 0.0), (2, 0.025)):
        sup(s, face(s, i, ax, v), [int(k == ax) for k in range(3)] + [0, 0, 0])
    for k, f in enumerate(M.faces(s["els"][i]), 1):
        P = np.array(f[0])
        if abs(np.hypot(P[:, 0], P[:, 1]) - a).max() < 1e-9:
            m_ = P.mean(axis=0)
            load(s, f"{i}/f{k}", *(1e5 * m_[:2] / np.hypot(*m_[:2])))
    e.cmp("ciśnienie graniczne", "limit pressure", 2 / math.sqrt(3) * 235 * math.log(2), solve(s)[1][0].lam_u * 100, "MPa", 0.02)
    OUT.append(e)


@go
def N5():
    e = Example("N5", "Nośność podłoża pod pasmem (Prandtl)", "Bearing capacity of a strip (Prandtl)").text("data",
        "Grunt nieważki φ = 0, c = 10 kPa, pasmo o szerokości 2 m; połowa układu z brył, płaski stan odkształcenia.",
        "Weightless soil φ = 0, c = 10 kPa, a strip 2 m wide; a half of it of solids, plane strain.").text("hand", "q = (2 + π)·c.", "q = (2 + π)·c.")
    s = new(0.25, limit="load")
    gr = dict(mat="g", rodzina="Grunty", plast=dict(on=True), grunt=dict(nazwa="g", sym="Pd", met="E", E=50.0, v=0.3, gamma=0.001, phi=0.0, c=10.0, psi=0.0))
    i = prism(s, [(0, 0, 0), (5, 0, 0), (5, 0, 2), (1, 0, 2), (0, 0, 2)], (0, 0.25, 0), gr)
    sup(s, face(s, i, 0, 0.0), [1, 0, 0, 0, 0, 0]), sup(s, face(s, i, 0, 5.0), [1, 0, 0, 0, 0, 0]), sup(s, face(s, i, 2, 0.0), PIN)
    sup(s, face(s, i, 1, 0.0), [0, 1, 0, 0, 0, 0]), sup(s, face(s, i, 1, 0.25), [0, 1, 0, 0, 0, 0])
    load(s, area(s, [(0, 0, 2), (1, 0, 2), (1, .25, 2), (0, .25, 2)]), 0, 0, -30)
    e.cmp("obciążenie graniczne", "limit load", (2 + math.pi) * 10, solve(s)[1][0].lam_u * 30, "kPa", 0.03)
    OUT.append(e)


@go
def N6():
    e = Example("N6", "Zarysowanie rozciąganego ściągu żelbetowego", "Cracking of a reinforced tie").text("data",
        "Ściana (powłoka) 2 × 0,2 m, t = 0,2 m, pręt ⌀20 w osi zespolony z betonem, fct = 2 MPa, E = 30 GPa, siła osiowa 150 kN na końcach pręta.",
        "A wall (shell) 2 × 0.2 m, t = 0.2 m, a bar ⌀20 in its axis bonded with the concrete, fct = 2 MPa, E = 30 GPa, an axial force of 150 kN at the ends of the bar.").text("hand",
        "W rysie całą siłę przenosi stal: N = P; wydłużenie między wydłużeniem przekroju niezarysowanego a samego pręta.",
        "In a crack the steel takes the whole force: N = P; the elongation between that of the uncracked section and that of the bare bar.")
    s = new(0.1)
    w = plate(s, [(0, 0, 0), (2, 0, 0), (2, 0, 0.2), (0, 0, 0.2)], 0.2, own(30e6, 0.0), pekanie=dict(on=True, fct=2.0))
    b = bar(s, (0, 0, 0.1), (2, 0, 0.1), dict(typ="koło", d=0.02), own(200e6, 0.3))
    sup(s, w, [0, 1, 0, 0, 0, 0]), sup(s, f"{b}/v1", FIX)
    load(s, f"{b}/v2", 150)
    fe, (r,) = solve(s)
    As = math.pi * 1e-4
    N = [force(fe, r, b, x)["N"] for x in np.linspace(0.05, 1.95, 39)]
    e.cmp("siła w stali w rysie", "force of the steel in a crack", 150, max(N), "kN", 0.05)
    u, lo, hi = r.U[at(fe, (2, 0, 0.1)), 0], 150 * 2 / (30e6 * (0.04 - As) + 200e6 * As), 150 * 2 / (200e6 * As)
    e.yes("wydłużenie między przekrojem niezarysowanym a samym prętem", "elongation between the uncracked section and the bare bar", True, bool(lo < u < hi))
    e.yes("beton zarysowany", "the concrete is cracked", True, bool(r.lam_cr is not None and r.lam_cr < 1))
    OUT.append(e)


@go
def N7():
    e = Example("N7", "Wyciąganie pręta z częściowym poślizgiem", "Pull-out of a bar with a partial slip").text("data",
        "Pręt ⌀20 mm (E = 200 GPa) w sztywnym bloku na długości 0,8 m; przyczepność sprężysto-plastyczna τ = 2 MPa przy s₁ = 1 mm; siła 75 kN.",
        "A bar ⌀20 mm (E = 200 GPa) in a rigid block along 0.8 m; an elastic-plastic bond τ = 2 MPa at s₁ = 1 mm; a force of 75 kN.").text("hand",
        "Strefa poślizgu o długości x i część sprężysta: P = τπd·x + (τπd/α)·tgh α(L−x), α² = τπd/(s₁·EA).",
        "A slipping part of the length x and an elastic one: P = τπd·x + (τπd/α)·tanh α(L−x), α² = τπd/(s₁·EA).")
    d, L, P, EA = 0.02, 0.8, 75.0, 200e6 * math.pi * 1e-4
    q = 2000 * math.pi * d
    al = math.sqrt(q / 1e-3 / EA)
    x = bisect(lambda x: q * x + q / al * math.tanh(al * (L - x)) - P, 0, L)
    u = 1e-3 + (P - q * x) * x / EA + q * x * x / 2 / EA
    s = new(0.1)
    i = prism(s, [(0, 0, 0), (.4, 0, 0), (.4, .4, 0), (0, .4, 0)], (0, 0, 1), own(1e12, 0))
    sup(s, face(s, i, 2, 0.0), PIN)
    b = bar(s, (.2, .2, .2), (.2, .2, 1), dict(typ="koło", d=d), own(200e6, .3), bond=dict(on=True, tau=2000.0, s=1.0))
    load(s, f"{b}/v2", 0, 0, P)
    fe, (r,) = solve(s)
    k = [j for j in range(len(fe.X)) if np.linalg.norm(fe.X[j] - (.2, .2, 1)) < 1e-6]
    e.cmp("wysunięcie końca pręta", "slip of the loaded end", u * 1e3, max(r.U[k, 2]) * 1e3, "mm", 0.02)
    OUT.append(e)


@go
def N8():
    e = Example("N8", "Kontakt z tarciem: poślizg i odrywanie", "Contact with friction: sliding and uplift").text("data",
        "Blok 1 × 1 × 0,5 m na bloku, μ = 0,5, nacisk 100 kPa. Poślizg przy rosnącej sile poziomej; blok sztywny z siłą na mimośrodzie 0,3 m na cienkiej podatnej warstwie.",
        "A block 1 × 1 × 0.5 m on a block, μ = 0.5, a pressure of 100 kPa. The sliding by a growing horizontal force; a rigid block with a force at an eccentricity of 0.3 m on a thin soft layer.").text("hand",
        "FS = μN/H; bryła naprężeń trójkątna na długości 3(b/2 − e), σmax = 2N/(3(b/2 − e)).", "FS = μN/H; a triangular block of stress on the length 3(b/2 − e), σmax = 2N/(3(b/2 − e)).")

    def two(H, h, L, hb, E, Eb, mu, **k):
        s = new(h, **k)
        sq = lambda z: [(0, 0, z), (1, 0, z), (1, L, z), (0, L, z)]
        a, b = prism(s, sq(-hb), (0, 0, hb), own(Eb, 0)), prism(s, sq(0), (0, 0, H), own(E, 0))
        M.set_contact(s, b, "f1", dict(mu=mu)), sup(s, f"{a}/f1", PIN)
        return s, b
    s, b = two(.5, .25, 1, .5, 1e7, 1e7, .5, limit="strength")
    load(s, area(s, [(0, 0, .5), (1, 0, .5), (1, 1, .5), (0, 1, .5)]), 30, 0, -100)
    e.cmp("zapas na poślizg przy H = 30 kN", "safety against sliding at H = 30 kN", 50 / 30, solve(s)[1][0].fs, "", 0.015)
    s, b = two(.25, .05, .05, .05, 1e8, 1e4, .3)
    load(s, area(s, [(.6, 0, .25), (1, 0, .25), (1, .05, .25), (.6, .05, .25)]), 0, 0, -50)
    fe, (r,) = solve(s)
    X, p = fe.X[fe.touch["n"][:, :6], 0], r.touch[:, :, 0]
    for x in (0.95, 0.7):
        e.cmp(f"nacisk w x = {x:g} m".replace(".", ","), f"pressure at x = {x:g} m", 2 * 1 / .05 / .6 * (x - .4) / .6, p[abs(X - x) < 1e-3].mean(), "kPa", 0.03)
    e.cmp("nacisk w części oderwanej", "pressure of the lifted part", 0, p[X < .3].max(), "kPa", 1e-6)
    OUT.append(e)


@go
def N9():
    e = Example("N9", "Lina prosta obciążona w środku", "Straight cable loaded in its middle").text("data",
        "Lina ⌀10 mm, rozpiętość 10 m, E = 200 GPa, siła 5 kN w środku, bez napięcia wstępnego.", "A cable ⌀10 mm, span 10 m, E = 200 GPa, a force of 5 kN in the middle, no initial tension."
        ).text("hand", "Równowaga w położeniu odkształconym: 2N·f/l = P, N = EA(l − l₀)/l₀.", "The equilibrium in the deformed position: 2N·f/l = P, N = EA(l − l₀)/l₀.")
    EA, l0, P = 200e6 * math.pi * 25e-6, 5.0, 5.0
    f = bisect(lambda f: 2 * EA * (math.hypot(l0, f) - l0) / l0 * f / math.hypot(l0, f) - P, 1e-6, 2)
    s = new(100, large=True)
    c = dict(typ="koło", d=.01)
    a, b = bar(s, (0, 0, 0), (5, 0, 0), c, own(200e6, .3), praca="cięgno"), bar(s, (5, 0, 0), (10, 0, 0), c, own(200e6, .3), praca="cięgno")
    sup(s, f"{a}/v1", PIN), sup(s, f"{b}/v2", PIN), sup(s, f"{a}/v2", [0, 1, 0, 0, 0, 0]), load(s, f"{a}/v2", 0, 0, -P)
    fe, (r,) = solve(s)
    e.cmp("zwis", "sag", f * 1e3, -r.U[at(fe, (5, 0, 0)), 2] * 1e3, "mm", 0.005)
    e.cmp("siła w linie", "force of the cable", EA * (math.hypot(l0, f) - l0) / l0, force(fe, r, a, 1)["N"], "kN", 0.005)
    OUT.append(e)


@go
def N10():
    e = Example("N10", "Etapy budowy: belka zespalana podporą", "Stages of construction: a prop added and taken away").text("data",
        "Belka 8 m, 0,2 × 0,4 m. Etap 1: g = 10 kN/m bez podpory; etap 2: dodana podpora w środku; etap 3: q = 15 kN/m; etap 4: podpora usunięta.",
        "A beam of 8 m, 0.2 × 0.4 m. Stage 1: g = 10 kN/m without the prop; stage 2: a support added in the middle; stage 3: q = 15 kN/m; stage 4: the support taken away.").text("hand",
        "Superpozycja: po etapie 3 M = gL²/8 − qL²/32 (z poprawką na ścinanie z metody sił), po etapie 4 – belka swobodnie podparta pod g + q.",
        "Superposition: after stage 3 M = gL²/8 and the two-span moment of q (with the shear, by the force method), after stage 4 a simple beam under g + q.")
    L, g, q, EI, GA = 8.0, 10.0, 15.0, E_ * .2 * .4 ** 3 / 12, E_ / 2.4 * .08 * 5 / 6
    w = lambda p: 5 * p * L ** 4 / 384 / EI + p * L * L / 8 / GA
    R = w(q) / (L ** 3 / 48 / EI + L / 4 / GA)
    s = new(0.5)
    s["cases"].append(dict(name="Q", gravity=0.0))
    i = bar(s, (0, 0, 0), (L, 0, 0), rect(.2, .4))
    j = spot(s, (L / 2, 0, 0))
    sup(s, f"{i}/v1", [1, 1, 1, 1, 0, 1]), sup(s, f"{i}/v2", [0, 1, 1, 1, 0, 1]), sup(s, j, [0, 0, 1, 0, 0, 0])
    load(s, i, 0, 0, -g), load(s, i, 0, 0, -q, case="Q")
    s["stages"] = []
    for k in (dict(cases={"G": 1.0}), dict(sup_add=[j]), dict(cases={"Q": 1.0}), dict(sup_del=[j])):
        M.new_stage(s).update(dict(cases={}), **k)
    fe, res = solve(s, "stages")
    n = at(fe, (L / 2, 0, 0))
    e.cmp("ugięcie po etapie 1", "deflection after the stage 1", w(g) * 1e3, -res[0].U[n, 2] * 1e3, "mm", 0.005)
    e.cmp("reakcja podpory po etapie 3", "reaction of the support after the stage 3", R, res[2].R[n, 2], "kN", 0.005)
    e.cmp("moment w środku po etapie 3", "moment in the middle after the stage 3", g * L * L / 8 + q * L * L / 8 - R * L / 4, force(fe, res[2], i, L / 2)["My"], "kNm", 0.005)
    e.cmp("ugięcie po etapie 4", "deflection after the stage 4", w(g + q) * 1e3, -res[3].U[n, 2] * 1e3, "mm", 0.005)
    OUT.append(e)


sys.exit(finish("nonlinear" + ("_" + "_".join(WANT) if WANT else ""), OUT) > 0)
