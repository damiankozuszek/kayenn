"""Buckling, natural vibrations and large displacements against characteristic equations and integrated differential equations."""
from fem_common import *
OUT = []
steel = own(210e6, 0.3)
ONE = [0, 1, 0, 1, 0, 1]                                             # held out of the plane x–z

# ------------------------------------------------ U1: columns – the transcendental equations
e = Example("U1", "Wyboczenie słupów o różnym podparciu", "Buckling of columns with different ends").text("data",
    "Słup stalowy 5 m, przekrój 0,1 × 0,1 m: utwierdzony–przegubowy, utwierdzony–swobodny, z obrotową sprężyną u dołu (k = 1500 kNm/rad).",
    "A steel column of 5 m, section 0.1 × 0.1 m: fixed–pinned, fixed–free, with a rotational spring at its foot (k = 1500 kNm/rad), pinned at the top.").text("hand",
    "Równania przestępne: tg(kL) = kL; cos(kL) = 0; dla sprężyny tg(x) = x·c/(c + x²), gdzie c = kL/EI.",
    "The transcendental equations: tan(kL) = kL; cos(kL) = 0; with the spring tan(x) = x·c/(c + x²), c = kL/EI.")
L, E, I = 5.0, 210e6, 0.1 ** 4 / 12
EI = E * I
c = 1500 * L / EI
roots = (bisect(lambda x: math.sin(x) - x * math.cos(x), 3.5, 4.7), math.pi / 2, bisect(lambda x: math.sin(x) * (c + x * x) - x * c * math.cos(x), math.pi * 1.0001, 4.49))
for x, lo, top, k, (pl, en) in zip(roots, (FIX, FIX, [1, 1, 1, 1, 0, 1]), ([1, 1, 0, 1, 0, 1], ONE, [1, 1, 0, 1, 0, 1]), (0, 0, 1500.0),
                                   (("utwierdzony–przegubowy", "fixed–pinned"), ("utwierdzony–swobodny", "fixed–free"), ("sprężyna–przegub", "spring–pinned"))):
    s = new(0.25)
    i = bar(s, (0, 0, 0), (0, 0, L), rect(0.1, 0.1), steel)
    for q in np.arange(0.25, L, 0.25):
        sup(s, spot(s, (0, 0, q)), ONE)
    sup(s, f"{i}/v1", lo, [0, 0, 0, 0, k, 0]), sup(s, f"{i}/v2", top)
    load(s, f"{i}/v2", 0, 0, -100)
    s["analyses"] = dict(buckling=1)
    fe, res = solve(s, "buckling")
    a = next(r_.buckling["alpha"] for r_ in res if getattr(r_, "buckling", None))
    e.cmp(f"Ncr, słup {pl}", f"Ncr, the column {en}", x * x * EI / L / L, a * 100, "kN", 0.01)
OUT.append(e)

# ------------------------------------------------ U2: a portal with sway
e = Example("U2", "Wyboczenie przechyłowe ramy", "Sway buckling of a portal").text("data",
    "Słupy 4 m przegubowe u dołu, rygiel 6 m; wszystkie pręty 0,1 × 0,1 m, stal; siły pionowe na obu słupach.",
    "Columns of 4 m pinned at the feet, a beam of 6 m; all bars 0.1 × 0.1 m, steel; vertical forces on both columns.").text("hand",
    "Równanie wyboczenia antysymetrycznego: x·tg x = 6·(Ib/b)/(Ic/h), x = h√(N/EI).", "The equation of the antisymmetric mode: x·tan x = 6·(Ib/b)/(Ic/h), x = h√(N/EI).")
H, B = 4.0, 6.0
x = bisect(lambda x: x * math.sin(x) - 6 * (1 / B) / (1 / H) * math.cos(x), 0.1, 1.57)
s = new(0.25)
b = [bar(s, (0, 0, 0), (0, 0, H), rect(.1, .1), steel), bar(s, (B, 0, 0), (B, 0, H), rect(.1, .1), steel), bar(s, (0, 0, H), (B, 0, H), rect(.1, .1), steel)]
for q in np.arange(0.5, H + .1, 0.5):
    sup(s, spot(s, (0, 0, q)), ONE), sup(s, spot(s, (B, 0, q)), ONE)
for q in np.arange(0.5, B, 0.5):
    sup(s, spot(s, (q, 0, H)), ONE)
for i in b[:2]:
    sup(s, f"{i}/v1", [1, 1, 1, 1, 0, 1]), load(s, f"{i}/v2", 0, 0, -50)
s["analyses"] = dict(buckling=1)
fe, res = solve(s, "buckling")
e.cmp("Ncr słupa", "Ncr of a column", x * x * EI / H / H, next(r_.buckling["alpha"] for r_ in res if getattr(r_, "buckling", None)) * 50, "kN", 0.01)
OUT.append(e)

# ------------------------------------------------ U3: a plate in shear
e = Example("U3", "Wyboczenie płyt ściskanych i ścinanych", "Buckling of plates in compression and in shear").text("data",
    "Blacha 1 × 1 m, t = 10 mm, podparta przegubowo na obwodzie; raz ściskanie nx = 100 kN/m, raz czyste ścinanie nxy = 100 kN/m.",
    "A steel plate 1 × 1 m, t = 10 mm, simply supported round it; compression nx = 100 kN/m, then pure shear nxy = 100 kN/m.").text("hand",
    "Ściskanie: k = 4. Ścinanie: metoda Ritza z 12 × 12 funkcjami sinus (dokładnie k = 9,32).", "Compression: k = 4. Shear: the Ritz method with 12 × 12 sine functions (exactly k = 9.32).")
t_ = 0.01
D = E * t_ ** 3 / 12 / (1 - 0.09)


def ritz(n=12):
    import scipy.linalg as la
    idx = [(m_, n_) for m_ in range(1, n + 1) for n_ in range(1, n + 1)]
    KE = np.diag([(m_ * m_ + n_ * n_) ** 2 * math.pi ** 4 / 4 for m_, n_ in idx])
    g = lambda a, b: 0.0 if (a + b) % 2 == 0 else 2 * a / (a * a - b * b) / math.pi     # ∫ sin(aπx) cos(bπx) dx
    KG = math.pi ** 2 * np.array([[m_ * g(p, m_) * q * g(n_, q) + p * g(m_, p) * n_ * g(q, n_) for p, q in idx] for m_, n_ in idx])
    mu = la.eigh(KG, KE, eigvals_only=True)
    return 1 / max(abs(mu)) / math.pi ** 2


for kind, kk in (("ściskanie", 4.0), ("ścinanie", ritz())):
    s = new(0.03)
    i = plate(s, [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], t_, steel)
    for k in range(1, 5):
        sup(s, f"{i}/e{k}", [0, 0, 1, 0, 0, 0])
    sup(s, f"{i}/v1", [1, 1, 1, 0, 0, 0]), sup(s, f"{i}/v2", [0, 1, 1, 0, 0, 0])
    if kind == "ściskanie":
        load(s, f"{i}/e2", -100), load(s, f"{i}/e4", 100)
    else:
        load(s, f"{i}/e1", -100), load(s, f"{i}/e2", 0, 100), load(s, f"{i}/e3", 100), load(s, f"{i}/e4", 0, -100)
    s["analyses"] = dict(buckling=1)
    fe, res = solve(s, "buckling")
    e.cmp(f"współczynnik k, {kind}", f"coefficient k, {'compression' if kk == 4 else 'shear'}", kk,
          next(r_.buckling["alpha"] for r_ in res if getattr(r_, "buckling", None)) * 100 / (math.pi ** 2 * D), "", 0.015)
OUT.append(e)

# ------------------------------------------------ D1: vibrations
e = Example("D1", "Drgania własne belek", "Natural vibrations of beams").text("data",
    "Belka stalowa 6 m, 0,1 × 0,12 m (drgania w pionie): utwierdzona obustronnie; utwierdzona–przegubowa; wspornik z masą 1 t na końcu.",
    "A steel beam of 6 m, 0.1 × 0.12 m (vertical vibrations): fixed at both ends; fixed–pinned; a cantilever with a mass of 1 t at its tip.").text("hand",
    "Równania częstości: cos β·ch β = 1; tg β = th β; 1 + cos β·ch β = μβ(sin β·ch β − cos β·sh β), μ – stosunek mas.",
    "The frequency equations: cos β·cosh β = 1; tan β = tanh β; 1 + cos β·cosh β = μβ(sin β·cosh β − cos β·sinh β), μ – the ratio of the masses.")
L, I, A = 6.0, 0.1 * 0.12 ** 3 / 12, 0.012
m_ = 78.5 * A / 9.81
mu = 1.0 / (m_ * L)
b1 = bisect(lambda b: math.cos(b) * math.cosh(b) - 1, 4, 5), bisect(lambda b: math.cos(b) * math.cosh(b) - 1, 7, 8)
b2 = bisect(lambda b: math.tan(b) - math.tanh(b), 3.3, 4.5), bisect(lambda b: math.tan(b) - math.tanh(b), 6.5, 7.7)
b3 = bisect(lambda b: 1 + math.cos(b) * math.cosh(b) - mu * b * (math.sin(b) * math.cosh(b) - math.cos(b) * math.sinh(b)), 0.1, 1.8),
for (pl, en), bb, end, mass in zip((("utwierdzona obustronnie", "fixed at both ends"), ("utwierdzona–przegubowa", "fixed–pinned"), ("wspornik z masą", "cantilever with a mass")),
                                   (b1, b2, b3), (FIX, [0, 1, 1, 1, 0, 1], ONE), (0, 0, 1)):
    s = new(0.25, 1.0)
    i = bar(s, (0, 0, 0), (L, 0, 0), rect(0.1, 0.12), own(210e6, 0.3, 78.5))
    for q in np.arange(0.25, L, 0.25):
        sup(s, spot(s, (q, 0, 0)), ONE)
    sup(s, f"{i}/v1", FIX), sup(s, f"{i}/v2", end)
    s["mass"] = {"G": 1.0}
    if mass:
        load(s, f"{i}/v2", 0, 0, -9.81)
    s["analyses"] = dict(modal=len(bb))
    fe, res = solve(s, "modal")
    f = [r_.modal["freq"] for r_ in res if getattr(r_, "modal", None)]
    for k, b_ in enumerate(bb):
        e.cmp(f"f{k + 1}, {pl}", f"f{k + 1}, {en}", b_ * b_ / 2 / math.pi * math.sqrt(210e6 * I / m_ / L ** 4), f[k], "Hz", 0.015)
e.text("note", "Program uwzględnia podatność na ścinanie, pominiętą w równaniach Eulera–Bernoulliego – stąd częstości mniejsze do około 1 %.",
       "The program takes the shear deformation into account; the Euler–Bernoulli equations leave it out – hence frequencies lower by up to about 1 %.")
OUT.append(e)

# ------------------------------------------------ G1: large displacements – the elastica integrated
e = Example("G1", "Duże przemieszczenia wspornika", "Large displacements of a cantilever").text("data",
    "Wspornik 10 m, 0,4 × 0,2 m, E = 210 GPa, siła pionowa P na końcu o stałym kierunku, PL²/EI = 2 i 8.",
    "A cantilever of 10 m, 0.4 × 0.2 m, E = 210 GPa, a vertical force P at the tip keeping its direction, PL²/EI = 2 and 8.").text("hand",
    "Równanie elastyki EIθ″ = −P·cos θ całkowane metodą Rungego–Kutty ze strzałem na warunek θ′(L) = 0.",
    "The equation of the elastica EIθ″ = −P·cos θ integrated by Runge–Kutta, shooting at the condition θ′(L) = 0.")
L, EI = 10.0, 210e6 * 0.4 * 0.2 ** 3 / 12


def elastica(a, n=4000):
    def go(k0):
        y, h = np.array([0.0, k0, 0.0, 0.0]), 1 / n
        f = lambda y: np.array([y[1], -a * math.cos(y[0]), math.cos(y[0]), math.sin(y[0])])
        for _ in range(n):
            p = f(y); q = f(y + h / 2 * p); r = f(y + h / 2 * q); z = f(y + h * r)
            y = y + h / 6 * (p + 2 * q + 2 * r + z)
        return y
    lo, hi = 0.0, a
    for _ in range(60):
        m = (lo + hi) / 2
        if go(m)[1] > 0:
            hi = m
        else:
            lo = m
    return go(lo)


for a in (2.0, 8.0):
    y = elastica(a)
    s = new(0.5, large=True)
    i = bar(s, (0, 0, 0), (L, 0, 0), rect(0.4, 0.2), own(210e6, 0.0))
    sup(s, f"{i}/v1", FIX), load(s, f"{i}/v2", 0, 0, -a * EI / L ** 2)
    fe, (r,) = solve(s)
    u = r.U[at(fe, (L, 0, 0))]
    e.cmp(f"ugięcie końca / L, PL²/EI = {a:g}", f"deflection of the tip / L, PL²/EI = {a:g}", y[3], -u[2] / L, "", 0.005)
    e.cmp(f"zbliżenie końca / L, PL²/EI = {a:g}", f"shortening / L, PL²/EI = {a:g}", 1 - y[2], -u[0] / L, "", 0.005)
OUT.append(e)

# ------------------------------------------------ G2: a shallow truss – the snap-through
e = Example("G2", "Przeskok płaskiej kratownicy", "Snap-through of a shallow truss").text("data",
    "Dwa pręty przegubowe ⌀50 mm, rozpiętość 2 × 5 m, strzałka 0,5 m, siła pionowa w kluczu.", "Two pinned bars ⌀50 mm, span 2 × 5 m, rise 0.5 m, a vertical force at the crown."
    ).text("hand", "Równowaga w położeniu odkształconym; maksimum P(w) znalezione numerycznie.", "The equilibrium in the deformed position; the maximum of P(w) found numerically.")
EA, a, h = 210e6 * math.pi * 0.025 ** 2, 5.0, 0.5
l0 = math.hypot(a, h)
w = np.linspace(0, h, 200001)
l_ = np.hypot(a, h - w)
Pm = (2 * EA * (l0 - l_) / l0 * (h - w) / l_).max()
s = new(100.0, large=True, limit="load")
c = dict(typ="koło", d=0.05)
b1, b2 = bar(s, (-a, 0, 0), (0, 0, h), c, own(210e6, 0), praca="przegubowy"), bar(s, (0, 0, h), (a, 0, 0), c, own(210e6, 0), praca="przegubowy")
sup(s, f"{b1}/v1", PIN), sup(s, f"{b2}/v2", PIN), sup(s, f"{b1}/v2", [0, 1, 0, 0, 0, 0])
load(s, f"{b1}/v2", 0, 0, -100)
fe, res = solve(s)
e.cmp("siła przeskoku", "the snap-through force", Pm, res[0].lam_u * 100, "kN", 0.01)
OUT.append(e)
sys.exit(finish("stability", OUT) > 0)
