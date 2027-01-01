"""The design of concrete, steel and timber by the Eurocodes: the whole way – a model, the internal forces, the combinations, the check – against
calculations written here from the text of the codes; where possible by another method (the section integrated in layers, curvatures
integrated twice, characteristic equations)."""
from fem_common import *
import kayenn_bars as KB
import kayenn_cold as KC
import kayenn_combos as CB
import kayenn_pattern as PT
import kayenn_punch as PU
import kayenn_rc as RC
import kayenn_rcbar as RB
import kayenn_rcdetail as RD
import kayenn_steel as ST
import kayenn_timber as TM
OUT = []
COMBOS = [dict(name="U", ls="str", f=dict(G=1.35, Q=1.5)), dict(name="C", ls="char", f=dict(G=1.0, Q=1.0)), dict(name="S", ls="quasi", f=dict(G=1.0, Q=0.3))]
FCK, FCD, FCTM, ECM = 30e3, 30e3 / 1.4, 0.30 * 30 ** (2 / 3) * 1e3, 22e6 * 3.8 ** 0.3        # C30/37: PN-EN 1992-1-1, Table 3.1, NA γC = 1.4
FYD, ES = 500e3 / 1.15, 200e6
UP1, UP2 = [1, 1, 1, 1, 0, 1], [0, 1, 1, 1, 0, 1]


def model(h, g=0.0):
    s = new(h, g)
    s["cases"][0].update(kind="G")
    s["cases"].append(dict(name="Q", gravity=0.0, kind="A"))
    s["combos"] = [dict(c) for c in COMBOS]
    return s


def study(s, mod):
    low = M.compile_model(s)
    _, fe, res = K.solve_model(low)
    return mod.Study(s, low, fe, res)


def layers(As, b, h, d, N=0.0, n=4000):
    """The moment resistance of a rectangular section by strips: the parabola–rectangle diagram of concrete (3.17), steel with a horizontal branch."""
    z = (np.arange(n) + 0.5) * h / n

    def sums(x):
        e = 3.5e-3 * (1 - z / x)
        sc = np.where(e <= 0, 0, np.where(e < 2e-3, FCD * (1 - (1 - np.clip(e, 0, 2e-3) / 2e-3) ** 2), FCD)) * b * h / n
        ss = min(max(3.5e-3 * (d - x) / x * ES, -FYD), FYD) * As
        return sc.sum() - ss - N, (sc * (h / 2 - z)).sum() + ss * (d - h / 2)
    x = bisect(lambda x: sums(x)[0], 1e-4, h)
    return sums(x)[1]


# ------------------------------------------------ K1: a one-way slab
e = Example("K1", "Płyta żelbetowa jednokierunkowa", "One-way reinforced concrete slab").text("data",
    "Pasmo 5 × 1 m, t = 0,20 m, C30/37, B500, otulina 25 mm, ⌀10; g = 8 kN/m² (z ciężarem), q = 4 kN/m²; φ = 2, bez skurczu.",
    "A strip 5 × 1 m, t = 0.20 m, C30/37, B500, cover 25 mm, ⌀10; g = 8 kN/m² (with the self weight), q = 4 kN/m²; φ = 2, no shrinkage.").text("hand",
    "Zbrojenie: nośność przekroju scałkowana w 4000 warstw z wykresem parabola–prostokąt (program: blok prostokątny). Ugięcie: krzywizny (7.18) scałkowane wzdłuż pasma. VRd,c (6.2), rysa (7.8)–(7.11).",
    "Reinforcement: the resistance integrated in 4000 strips with the parabola–rectangle diagram (the program: the rectangular block). Deflection: the curvatures (7.18) integrated along the strip. VRd,c (6.2), the crack (7.8)–(7.11).")
L, h_, d, q = 5.0, 0.20, 0.17, 1.35 * 8 + 1.5 * 4
s = model(0.25)
i = plate(s, [(0, 0, 0), (L, 0, 0), (L, 1, 0), (0, 1, 0)], h_, dict(mat="C30/37", nu=0.0))
sup(s, edge(s, i, 0, 0.0), [1, 0, 1, 0, 0, 0]), sup(s, edge(s, i, 0, L), [0, 0, 1, 0, 0, 0]), sup(s, f"{i}/v1", [1, 1, 1, 0, 0, 0])
load(s, i, 0, 0, -8), load(s, i, 0, 0, -4, case="Q")
s["rc"] = dict(els={i: dict(phi=2.0, ecs=0.0, cb=25.0, fb=10.0, full=False, cmin=False, avgw=0.0, shift=False)}, bars=[], spans=[], punch=[])
st = study(s, RC)
st.design()
k = [j for j in range(len(st.C)) if abs(st.C[j, 0] - L / 2) < 0.13]
xm = np.mean([st.C[j, 0] * (L - st.C[j, 0]) / 2 for j in k])
As = bisect(lambda a: layers(a, 1.0, h_, d) - q * xm, 1e-5, 5e-3)
req = st.des["ten"][k, 0].mean()
e.cmp("zbrojenie w środku przęsła", "reinforcement in the middle of the span", As * 1e6, req * 1e6, "mm²/m", 0.02)
st.set_bars([dict(nr=1, on=[i], side="b", dir="x", fi=10.0, s=90.0, p=None)])
st.check()
A, n = math.pi * 25e-6 / 0.09, ES / (ECM / 3)
x = -n * A + math.sqrt((n * A) ** 2 + 2 * n * A * d)
I2, I1 = x ** 3 / 3 + n * A * (d - x) ** 2, h_ ** 3 / 12 + (n - 1) * A * (d - h_ / 2) ** 2
ss, rho = n * 9.2 * xm * (d - x) / I2, A / min(2.5 * 0.03, (h_ - x) / 3)
w = (3.4 * 0.025 + 0.425 * 0.8 * 0.5 * 0.01 / rho) * max(ss - 0.4 * FCTM / rho * (1 + ES / ECM * rho), 0.6 * ss) / ES * 1e3
e.cmp("szerokość rysy, ⌀10 co 90 mm", "crack width, ⌀10 at 90 mm", w, st.sls["w"][k, 0].mean(), "mm", 0.03)
f = 0.0
for j in range(2000):
    z = (j + .5) * L / 2000
    Mq, Mr = 9.2 * z * (L - z) / 2, FCTM * h_ ** 2 / 6
    ze = 1 - .5 * min(Mr / Mq, 1) ** 2 if 12 / 9.2 * Mq > Mr else 0.0
    f += 3 * Mq / ECM * (ze / I2 + (1 - ze) / I1) * min(z, L - z) / 2 * L / 2000
q_ = st.deflect()["S"]
e.cmp("ugięcie długotrwałe (stan zarysowany)", "long-term deflection (cracked)", f * 1e3, abs(q_["slabs"][0]["f"]) * 1e3, "mm", 0.04)
st.punching()
j = [m for m in range(len(st.C)) if 0.3 < st.C[m, 0] < 0.6]
vv = q * np.mean([L / 2 - st.C[m, 0] for m in j])
e.cmp("siła poprzeczna przy podporze (średnia)", "shear near the support (mean)", vv, (st.shear["v"][j] * st.shear["d"][j]).mean() * 1e3, "kN/m", 0.03)
r1 = min(A / d, 0.02)
e.cmp("vRd,c (6.2a)", "vRd,c (6.2a)", max(0.18 / 1.4 * 2 * (100 * r1 * 30) ** (1 / 3), 0.035 * 2 ** 1.5 * 30 ** .5), st.shear["vc"][j].mean(), "MPa", 0.01)
OUT.append(e)

# ------------------------------------------------ K2: punching
e = Example("K2", "Przebicie płyty przy słupie środkowym", "Punching at an inner column").text("data",
    "Słup 0,4 × 0,4 m pod środkiem płyty 6 × 6 m, t = 0,25 m, C30/37, ⌀16 co 125 mm górą w obu kierunkach (otulina 25 mm), q = 15 kN/m² obliczeniowo, obciążenie symetryczne.",
    "A column 0.4 × 0.4 m under the middle of a slab 6 × 6 m, t = 0.25 m, C30/37, ⌀16 at 125 mm at the top both ways (cover 25 mm), a design load of 15 kN/m², symmetrical.").text("hand",
    "vEd = V/(u₁d), u₁ = 4c + 4πd; vRd,c (6.47) z ρ = √(ρxρy); obwód słupa vRd,max = 0,4ν·fcd.", "vEd = V/(u₁d), u₁ = 4c + 4πd; vRd,c (6.47) with ρ = √(ρxρy); at the column vRd,max = 0.4ν·fcd.")
s = model(0.25)
i = plate(s, [(-3, -3, 3), (3, -3, 3), (3, 3, 3), (-3, 3, 3)], 0.25, dict(mat="C30/37"))
c = bar(s, (0, 0, 0), (0, 0, 3), rect(.4, .4), dict(mat="C30/37"))
sup(s, f"{c}/v1", FIX), load(s, i, 0, 0, -15 / 1.5, case="Q")
s["combos"] = [dict(name="U", ls="str", f=dict(G=1.0, Q=1.5)), *s["combos"][1:]]
s["rc"] = dict(els={i: dict(ct=25.0, ft=16.0, full=False, cmin=False)}, bars=[dict(nr=1, on=[i], side="t", dir=a, fi=16.0, s=125.0, p=None) for a in "xy"], spans=[], punch=[])
st = study(s, RC)
st.design()
st.set_bars(s["rc"]["bars"])
p = PU.check(st)[0]
dx, dy, A = .25 - .025 - .008, .25 - .025 - .024, math.pi * 64e-6 / .125
d = (dx + dy) / 2
u1 = 1.6 + 4 * math.pi * d
e.cmp("siła przebijająca", "punching force", 15 * 36, p["V"], "kN", 0.01)
e.cmp("obwód kontrolny u₁", "control perimeter u₁", u1, p["u1"], "m", 0.005)
e.cmp("β przy symetrii", "β with symmetry", 1.0, p["beta"], "", 0.005)
e.cmp("naprężenie na obwodzie u₁", "stress on u₁", 540 / u1 / d / 1e3, p["v1"], "MPa", 0.005)
rl = A / math.sqrt(dx * dy)
e.cmp("vRd,c", "vRd,c", .18 / 1.4 * (1 + math.sqrt(.2 / d)) * (100 * rl * 30) ** (1 / 3), p["vc"], "MPa", 0.005)
e.cmp("vRd,max przy słupie", "vRd,max at the column", .4 * .6 * (1 - 30 / 250) * 30 / 1.4, p["vmax"], "MPa", 0.005)
OUT.append(e)

# ------------------------------------------------ K3: a reinforced concrete beam
e = Example("K3", "Belka żelbetowa", "Reinforced concrete beam").text("data",
    "Belka 6 m, 0,3 × 0,5 m, C30/37, otulina 25 mm, strzemiona ⌀8, pręty ⌀20 (d = 0,457 m), g = 20, q = 10 kN/m; φ = 2.", "A beam of 6 m, 0.3 × 0.5 m, C30/37, cover 25 mm, stirrups ⌀8, bars ⌀20 (d = 0.457 m), g = 20, q = 10 kN/m; φ = 2."
    ).text("hand", "Zginanie – przekrój w warstwach; strzemiona (6.8) z cot θ = 2; ugięcie – krzywizny scałkowane dwukrotnie.", "Bending – the section in strips; stirrups (6.8) with cot θ = 2; deflection – the curvatures integrated twice.")
L, b, h_, d = 6.0, .3, .5, .457
s = model(0.5)
i = bar(s, (0, 0, 0), (L, 0, 0), rect(b, h_), dict(mat="C30/37"))
sup(s, f"{i}/v1", UP1), sup(s, f"{i}/v2", UP2), load(s, i, 0, 0, -20), load(s, i, 0, 0, -10, case="Q")
s["rcb"] = dict(els={i: dict(c=25.0, fb=20.0, ft=12.0, fs=8.0, cmin=False, phi=2.0, ecs=0.0, w=0.4)}, bars=[dict(nr=1, on=[i], a=None, b=None, pos="b", n=5, fi=20.0)], stirrups=[])
st = study(s, RB)
st.design()
st.set_bars(s["rcb"]["bars"], [])
st.check()
mid = int(np.argmin(abs(st.u - L / 2)))
MEd, V = 42 * L * L / 8, 42 * L / 2
e.cmp("zbrojenie w środku przęsła", "reinforcement in the middle of the span", bisect(lambda a: layers(a, b, h_, d) - MEd, 1e-5, 9e-3) * 1e6, st.des["req"][mid, 0] * 1e6, "mm²", 0.02)
e.cmp("strzemiona przy podporze Asw/s", "stirrups at the support Asw/s", V / (.9 * d * FYD * 2) * 1e6, st.des["az"][0] * 1e6, "mm²/m", 0.01)
A, n = 5 * math.pi * 1e-4, ES / (ECM / 3)
x = (-n * A + math.sqrt((n * A) ** 2 + 2 * b * n * A * d)) / b
I2, I1, kap = b * x ** 3 / 3 + n * A * (d - x) ** 2, b * h_ ** 3 / 12 + (n - 1) * A * (d - h_ / 2) ** 2, []
xs = (np.arange(4000) + .5) * L / 4000
for z in xs:
    m_, Mr = 23 * z * (L - z) / 2, FCTM * b * h_ ** 2 / 6
    ze = max(1 - .5 * (Mr / m_) ** 2, 0) if 30 / 23 * m_ > Mr else 0.0
    kap.append(3 * m_ / ECM * (ze / I2 + (1 - ze) / I1))
sl = np.cumsum(kap) * L / 4000
y = np.cumsum(sl) * L / 4000
f = (y[-1] * xs / L - y).max()
e.cmp("ugięcie długotrwałe", "long-term deflection", f * 1e3, abs(st.deflect()["S"]["spans"][0]["f"]) * 1e3, "mm", 0.03)
OUT.append(e)

# ------------------------------------------------ K4: a slender concrete column
e = Example("K4", "Smukły słup wspornikowy", "Slender cantilever column").text("data",
    "Słup 4 m, 0,3 × 0,3 m, C30/37, N = 400 kN, H = 10 kN u góry (obliczeniowe), ⌀20, strzemiona ⌀8, otulina 25 mm; l₀ = 2l, φef = 0.",
    "A column of 4 m, 0.3 × 0.3 m, C30/37, N = 400 kN, H = 10 kN at the top (design values), ⌀20, stirrups ⌀8, cover 25 mm; l₀ = 2l, φef = 0.").text("hand",
    "Metoda nominalnej krzywizny, 5.8.8: 1/r₀ = εyd/(0,45d), e₂ = (1/r)·l₀²/10.", "The nominal curvature, 5.8.8: 1/r₀ = εyd/(0.45d), e₂ = (1/r)·l₀²/10.")
s = model(0.5)
i = bar(s, (0, 0, 0), (0, 0, 4), rect(.3, .3), dict(mat="C30/37"))
sup(s, f"{i}/v1", FIX), load(s, f"{i}/v2", 10 / 1.35, 0, -400 / 1.35)
s["rcb"] = dict(els={i: dict(bety=2.0, betz=2.0, phi=0.0, ecs=0.0, cmin=False, c=25.0, fb=20.0, fs=8.0)}, bars=[], stirrups=[])
st = study(s, RB)
st.design(), st.set_bars([], []), st.check()
e2 = FYD / ES / (.45 * .257) * 64 / 10
e.cmp("smukłość", "slenderness", 8 / (.3 / math.sqrt(12)), max(st.chk["lam"][0, 0], st.chk["lam"][0, 2]), "", 0.001)
e.cmp("mimośród e₂", "eccentricity e₂", e2 * 1e3, min(st.chk["e2"][0, :2]) * 1e3, "mm", 0.005)
e.cmp("moment II rzędu u podstawy", "second-order moment at the foot", 40 + 400 * e2, st.chk["gov"][0, 1], "kNm", 0.005)
OUT.append(e)

# ------------------------------------------------ K5: detailing and fire of concrete
e = Example("K5", "Zakotwienie prętów i odporność ogniowa", "Anchorage of bars and fire resistance").text("data",
    "C30/37, pręt ⌀12 w pełni wykorzystany, otulina 25 mm, rozstaw 200 mm, dobre warunki; płyta jednokierunkowa i płyta na słupach REI 120.",
    "C30/37, a bar ⌀12 fully used, cover 25 mm, spacing 200 mm, good conditions; a one-way slab and a flat slab REI 120.").text("hand",
    "(8.2)–(8.4), (8.10): fbd = 2,25·0,7·fctm/1,4, lb,rqd = ⌀·fyd/(4fbd); tablice 5.8 i 5.9 PN-EN 1992-1-2.", "(8.2)–(8.4), (8.10): fbd = 2.25·0.7·fctm/1.4, lb,rqd = ⌀·fyd/(4fbd); Tables 5.8 and 5.9 of PN-EN 1992-1-2.")
fbd = 2.25 * .7 * FCTM / 1e3 / 1.4
lr = 12 * 500 / 1.15 / 4 / fbd
q_ = RD.lengths(RD.bond(30.0, FCTM / 1e3, False, 12), 500.0, 12, 25.0, 200.0, 100.0)
e.cmp("fbd", "fbd", fbd, RD.bond(30.0, FCTM / 1e3, False, 12), "MPa", 1e-3)
e.cmp("lbd pręta prostego", "lbd of a straight bar", lr * (1 - .15 * 13 / 12), q_["bd"], "mm", 2e-3)
e.cmp("długość zakładu (100 %)", "lap length (100 %)", lr * (1 - .15 * 13 / 12) * 1.5, q_["lap"], "mm", 2e-3)
for (pl, en), kind, want in ((("płyta jednokierunkowa", "one-way slab"), "one", (120, 40)), (("płyta na słupach", "flat slab"), "flat", (200, 35))):
    got = RD.required(dict(fck=30.0), dict(RC.DEFAULTS, fire=120), kind, False, False)
    e.cmp(f"REI 120, {pl}: grubość", f"REI 120, {en}: thickness", want[0], got[0], "mm", 1e-6), e.cmp(f"REI 120, {pl}: a", f"REI 120, {en}: a", want[1], got[1], "mm", 1e-6)
OUT.append(e)


def prof(n):
    g, q = K.library().profile(n)
    return dict(typ="profil stalowy", nazwa=n, grupa=g, **{k: v for k, v in q.items() if k != "m"})


# ------------------------------------------------ M1: a steel beam – lateral-torsional buckling
e = Example("M1", "Belka stalowa IPE 300 – zwichrzenie", "Steel beam IPE 300 – lateral-torsional buckling").text("data",
    "S235, L = 6 m, g = q = 5 kN/m na pasie górnym, podparcie widełkowe na końcach.", "S235, L = 6 m, g = q = 5 kN/m on the upper flange, fork supports at the ends.").text("hand",
    "Mcr z równania różniczkowego zwichrzenia EIω·θ⁗ − GIt·θ″ − (M²/EIz)·θ − q·zg·θ = 0, różnice skończone (200 przedziałów); χLT wg 6.3.2.3; wartości przekroju z katalogu.",
    "Mcr from the differential equation of lateral-torsional buckling EIω·θ⁗ − GIt·θ″ − (M²/EIz)·θ − q·zg·θ = 0, finite differences (200 intervals); χLT by 6.3.2.3; the section from the catalogue.")
L, E, G = 6.0, 210e6, 210e6 / 2.6
Iy, Iz, It, Iw, Wpl = 8356e-8, 603.8e-8, 20.12e-8, 125.9e-9, 628.4e-6
n = 200
hh = L / n
I_ = np.eye(n - 1)
D2 = (np.diag(np.full(n - 2, 1.0), 1) + np.diag(np.full(n - 2, 1.0), -1) - 2 * I_) / hh ** 2
xs = np.arange(1, n) * hh
m0 = 4 * xs * (L - xs) / L ** 2


def load_level(mu):
    """The least eigenvalue of the operator at the largest moment mu (q = 8 mu / L²)."""
    A = E * Iw * D2 @ D2 - G * It * D2 - np.diag((mu * m0) ** 2 / E / Iz) - np.eye(n - 1) * 8 * mu / L ** 2 * .15
    return np.linalg.eigvalsh(A)[0]


Mcr = bisect(load_level, 1, 500)
s = model(0.5)
i = bar(s, (0, 0, 0), (L, 0, 0), prof("IPE 300"), dict(mat="S235"))
sup(s, f"{i}/v1", UP1), sup(s, f"{i}/v2", UP2), load(s, i, 0, 0, -5), load(s, i, 0, 0, -5, case="Q")
s["steel"] = dict(els={i: {}})
st = study(s, ST)
st.check(), st.deflect()
lam = math.sqrt(Wpl * 235e3 / Mcr)
ph = .5 * (1 + .34 * (lam - .4) + .75 * lam ** 2)
xi = 1 / (ph + math.sqrt(ph ** 2 - .75 * lam ** 2))
xi = min(xi / (1 - .5 * .06 * (1 - 2 * (lam - .8) ** 2)), 1, 1 / lam ** 2)
Me = (1.35 + 1.5) * 5 * L * L / 8
e.cmp("wykorzystanie nośności przekroju", "use of the section", Me / Wpl / 235e3, st.use["sec"].max(), "", 0.01)
e.cmp("wykorzystanie przy zwichrzeniu", "use in lateral-torsional buckling", Me / (xi * Wpl * 235e3), st.use["stab"].max(), "", 0.02)
e.cmp("ugięcie", "deflection", 5 * 10 * L ** 4 / 384 / E / Iy * 1e3, abs(st.spans()[0]["f"]) * 1e3, "mm", 0.04)
e.text("note", "Ugięcie programu zawiera ścinanie środnika (ok. 2–3 %).", "The deflection of the program has the shear of the web (about 2–3 %).")
OUT.append(e)

# ------------------------------------------------ M2: a portal with sway – the lengths of buckling
e = Example("M2", "Słup ramy przechyłowej HEB 200", "Column of a sway frame, HEB 200").text("data",
    "Rama 8 × 5 m, słupy HEB 200 przegubowe u dołu, rygiel IPE 400, S355, siły 500 kN (obl.) na słupach; z płaszczyzny ramy stężona w węzłach.",
    "A frame 8 × 5 m, columns HEB 200 pinned at the feet, a beam IPE 400, S355, forces of 500 kN (design) on the columns; held out of its plane at the nodes.").text("hand",
    "Długość wyboczeniowa z równania x·tg x = 6(Ib/b)/(Ic/h), Lcr = πh/x; χ z krzywej b.", "The length of buckling from the equation x·tan x = 6(Ib/b)/(Ic/h), Lcr = πh/x; χ of the curve b.")
Ic, Ib, A, H, B = 5696e-8, 23130e-8, 78.08e-4, 5.0, 8.0
x = bisect(lambda x: x * math.sin(x) - 6 * (Ib / B) / (Ic / H) * math.cos(x), .1, 1.57)
Lc = math.pi * H / x
s = model(0.5)
c1, c2 = (bar(s, (x_, 0, 0), (x_, 0, H), prof("HEB 200"), dict(mat="S355")) for x_ in (0, B))
b_ = bar(s, (0, 0, H), (B, 0, H), prof("IPE 400"), dict(mat="S355"))
for c in (c1, c2):
    sup(s, f"{c}/v1", [1, 1, 1, 1, 0, 1]), sup(s, f"{c}/v2", [0, 1, 0, 1, 0, 1]), load(s, f"{c}/v2", 0, 0, -500 / 1.35)
s["steel"] = dict(els={c1: {}})
st = study(s, ST)
st.check()
lb = max(float(g["Lr"][0]) for w_ in st.mem[0]["seg"] for g in st.mem[0]["seg"][w_] if "Lr" in g)
e.cmp("długość wyboczeniowa w płaszczyźnie ramy", "length of buckling in the plane of the frame", Lc, lb, "m", 0.02)
lam = Lc * math.sqrt(A * 355e3 / Ic / 210e6) / math.pi
ph = .5 * (1 + .34 * (lam - .2) + lam ** 2)
Nb = A * 355e3 / (ph + math.sqrt(ph ** 2 - lam ** 2))
e.cmp("wykorzystanie na wyboczenie", "use in buckling", 500 / Nb, st.use["stab"].max(), "", 0.03)
OUT.append(e)

# ------------------------------------------------ M3: a cold-formed channel
e = Example("M3", "Ceownik zimnogięty z półkami usztywnionymi", "Cold-formed lipped channel").text("data",
    "C 200 × 70 × 20 × 2 mm, S350GD, r = 3 mm: ściskanie osiowe; oraz zwykły ceownik 200 × 70 × 2 mm – wycinkowy moment bezwładności i środek ścinania.",
    "C 200 × 70 × 20 × 2 mm, S350GD, r = 3 mm: pure compression; and a plain channel 200 × 70 × 2 mm – the warping constant and the shear centre.").text("hand",
    "PN-EN 1993-1-3, 5.5.3.2: iteracja χd sprężyny półki z usztywnieniem, szerokości efektywne wg PN-EN 1993-1-5; Iω = tb³h²(3b + 2h)/(12(6b + h)), e = 3b²/(h + 6b).",
    "PN-EN 1993-1-3, 5.5.3.2: the iteration of χd of the edge stiffener on its spring, the effective widths by PN-EN 1993-1-5; Iω = tb³h²(3b + 2h)/(12(6b + h)), e = 3b²/(h + 6b).")
t, h_, b = .002, .198, .069
q = ST.section(dict(typ="profil stalowy", ksztalt="CZ", h=200, b=70, t=2, ri=3, nazwa="C"))
e.cmp("Iω zwykłego ceownika", "Iω of the plain channel", t * b ** 3 * h_ * h_ / 12 * (3 * b + 2 * h_) / (6 * b + h_) * 1e12, q["Iw"] * 1e12, "cm⁶", 0.002)
e.cmp("położenie środka ścinania od środnika", "the shear centre from the web", 3 * b * b / (h_ + 6 * b) * 1e3, abs(q["y0"] - q["N"][1][0]) * 1e3, "mm", 0.002)
q = ST.section(dict(typ="profil stalowy", ksztalt="CP", h=200, b=70, c=20, t=2, ri=3, nazwa="C 200×70×20×2"))
fy, ep, gr = 350e3, math.sqrt(235 / 350), .004 * (math.tan(math.pi / 4) - math.sin(math.pi / 4))
Hw, Bf, Cl = .198 - 2 * gr, .068 - 2 * gr, .019 - gr
rw = lambda lp: 1.0 if lp <= .673 else (lp - .22) / lp ** 2
ro = lambda lp: 1.0 if lp <= .748 else (lp - .188) / lp ** 2
ks = .5 if Cl / Bf <= .35 else .5 + .83 * (Cl / Bf - .35) ** (2 / 3)
x = 1.0
for _ in range(60):
    e2_ = .5 * Bf * rw(Bf / t / (56.8 * ep) * math.sqrt(x))
    ce = Cl * ro(Cl / t / (28.4 * ep * math.sqrt(ks)) * math.sqrt(x))
    z = ce * (gr + ce / 2) / (e2_ + ce)
    Is = t * (e2_ * t * t / 12 + e2_ * z * z + ce ** 3 / 12 + ce * (gr + ce / 2 - z) ** 2)
    b1 = .068 - e2_ * (gr + e2_ / 2) / (e2_ + ce)
    kk = 210e6 * t ** 3 / (4 * .91) / (b1 * b1 * .198 + b1 ** 3 + .5 * b1 * b1 * .198)
    l_ = math.sqrt(fy * t * (e2_ + ce) / (2 * math.sqrt(kk * 210e6 * Is)))
    x = 1.0 if l_ <= .65 else 1.47 - .723 * l_ if l_ < 1.38 else .66 / l_
e1_ = .5 * Bf * rw(Bf / t / (56.8 * ep) * math.sqrt(x))
gone = Hw * (1 - rw(Hw / t / (56.8 * ep))) * t + 2 * t * (Bf - e1_ - e2_ + Cl - ce + (1 - x) * (e2_ + ce + 2 * gr))
# the gross area: the middle line with round corners of the radius r + t/2
Ag = t * ((.198 - .008) + 2 * (.068 - .008) + 2 * (.019 - .004) + 4 * math.pi / 2 * .004)
got = KC.effective(q, fy, 210e6)
e.cmp("χd usztywnienia", "χd of the stiffener", x, got["flanges"][0]["chi"], "", 0.005)
e.cmp("Aeff przy ściskaniu", "Aeff in compression", (Ag - gone) * 1e6, got["A"] * 1e6, "mm²", 0.005)
OUT.append(e)

# ------------------------------------------------ T1: timber
e = Example("T1", "Belka i słup z drewna", "Timber beam and column").text("data",
    "Belka C24 100 × 240 mm, 5 m, g = 1, q = 2 kN/m, klasa użytkowania 1; słup GL24h 160 × 160 mm, 4 m, N = 100 kN (obl., średniotrwałe), klasa 3.",
    "A beam C24 100 × 240 mm, 5 m, g = 1, q = 2 kN/m, service class 1; a column GL24h 160 × 160 mm, 4 m, N = 100 kN (design, medium-term), class 3.").text("hand",
    "PN-EN 1995-1-1: (6.11), (6.13) z kcr = 0,67, (6.25)–(6.29), (2.3), (2.4).", "PN-EN 1995-1-1: (6.11), (6.13) with kcr = 0.67, (6.25)–(6.29), (2.3), (2.4).")
L, b, h_ = 5.0, .1, .24
s = model(0.5)
i = bar(s, (0, 0, 0), (L, 0, 0), rect(b, h_), dict(mat="C24"))
sup(s, f"{i}/v1", UP1), sup(s, f"{i}/v2", UP2), load(s, i, 0, 0, -1), load(s, i, 0, 0, -2, case="Q")
s["timber"] = dict(els={i: {}})
st = study(s, TM)
st.check(), st.deflect()
q = 1.35 + 3
e.cmp("zginanie", "bending", q * L * L / 8 / (b * h_ ** 2 / 6) / (24e3 * .8 / 1.3), st.use["sec"].max(), "", 0.005)
e.cmp("ścinanie", "shear", 1.5 * q * L / 2 / (.67 * b * h_) / (4e3 * .8 / 1.3), st.use["shear"].max(), "", 0.005)
w = [5 * v * L ** 4 / 384 / 11e6 / (b * h_ ** 3 / 12) + v * L * L / 8 / (11e6 / 16 * 5 / 6 * b * h_) for v in (1, 2)]
S = {r_["kind"]: r_["spans"][0]["f"] for r_ in st.defl.values()}
e.cmp("winst", "winst", sum(w) * 1e3, abs(S["inst"]) * 1e3, "mm", 0.005)
e.cmp("wfin", "wfin", (w[0] * 1.6 + w[1] * (1 + .3 * .6)) * 1e3, abs(S["fin"]) * 1e3, "mm", 0.005)
s = model(0.5)
i = bar(s, (0, 0, 0), (0, 0, 4), rect(.16, .16), dict(mat="GL24h"))
sup(s, f"{i}/v1", [1, 1, 1, 0, 0, 1]), sup(s, f"{i}/v2", [1, 1, 0, 0, 0, 1]), load(s, f"{i}/v2", 0, 0, -100 / 1.5, case="Q")
s["timber"] = dict(els={i: dict(cls=3)})
st = study(s, TM)
st.check()
lr = 4 / (.16 / math.sqrt(12)) / math.pi * math.sqrt(24 / 9600)
kk = .5 * (1 + .1 * (lr - .3) + lr ** 2)
e.cmp("wyboczenie słupa", "buckling of the column", 100 / .0256 / (24e3 * .65 / 1.25) * (kk + math.sqrt(kk ** 2 - lr ** 2)), st.use["stab"].max(), "", 0.005)
OUT.append(e)

# ------------------------------------------------ O1: combinations and arrangements
e = Example("O1", "Kombinacje i ustawienia obciążenia użytkowego", "Combinations and arrangements of imposed loads").text("data",
    "G, Q (kat. B), S, W – kombinacje (6.10a/b); belka czteroprzęsłowa 4 × 6 m z q = 10 kN/m w dowolnych przęsłach.", "G, Q (cat. B), S, W – the combinations (6.10a/b); a four-span beam 4 × 6 m with q = 10 kN/m on any spans."
    ).text("hand", "Największa suma γψF z wypisanych ręcznie wariantów; belka – obwiednia wszystkich 16 ustawień z równania trzech momentów.",
           "The largest sum γψF of the variants written by hand; the beam – the envelope of all 16 arrangements by the theorem of three moments.")
F = dict(G=40.0, Q=25.0, S=12.0, W=8.0)
g = CB.generate(dict(cases=[dict(name=k, kind=v) for k, v in (("G", "G"), ("Q", "B"), ("S", "S"), ("W", "W"))], combo_auto=dict(on=True, sets=["str"])))
p0 = dict(Q=.7, S=.5, W=.6)
hand = max([1.35 * F["G"] + 1.5 * sum(p0[k] * F[k] for k in p0)] + [1.15 * F["G"] + 1.5 * (F[a] + sum(p0[k] * F[k] for k in p0 if k != a)) for a in p0])
e.cmp("największa wartość STR (6.10a/b)", "largest STR value (6.10a/b)", hand, max(sum(c["f"].get(k, 0) * F[k] for k in F) for c in g), "kN", 1e-9)
n, L, q = 4, 6.0, 10.0
Mb = []
for bits in range(16):
    on = [bits >> k & 1 for k in range(n)]
    A = np.diag([4 * L] * 3) + np.diag([L] * 2, 1) + np.diag([L] * 2, -1)
    X = np.linalg.solve(A, [-q * L ** 3 / 4 * (on[k] + on[k + 1]) for k in range(3)])
    X = [0, *X, 0]
    x = np.linspace(0, L, 601)
    Mb.append(np.concatenate([X[k] * (1 - x / L) + X[k + 1] * x / L + on[k] * q * x * (L - x) / 2 for k in range(n)]))
Mb = np.array(Mb)
s = new(0.1)
s["cases"][0]["kind"] = "G"
s["cases"].append(dict(name="Q", gravity=0.0, kind="B"))
s["pattern"] = dict(on=True)
i = bar(s, (0, 0, 0), (24, 0, 0), rect(.3, .3), own(E_ , 0.2))
load(s, i, 0, 0, -q, case="Q")
for k in range(5):
    sup(s, spot(s, (6 * k, 0, 0)), [1, 1, 1, 1, 0, 1])
s["combo_auto"] = dict(on=True, rule="ab", sets=["char"], skip=[])
CB.update(s)
_, fe, res = K.solve_model(M.compile_model(s))
R = [r_ for r_ in res if r_.name == "Q" or PT.MARK in r_.name]
My = np.array([[fe.beam_forces(r_, k, 0.0)["My"] for k in range(len(fe.beams))] for r_ in R])
e.cmp("największy moment przęsłowy", "largest span moment", Mb.max(), My.max(), "kNm", 0.01)
e.cmp("największy moment podporowy", "largest support moment", Mb.min(), My.min(), "kNm", 0.01)
OUT.append(e)
sys.exit(finish("design", OUT) > 0)
