"""Linear statics: bars, plates, solids against classical solutions found by other methods than finite elements."""
from fem_common import *
OUT = []
steel = own(210e6, 0.3)

# ------------------------------------------------ L1: a three-span beam – the theorem of three moments
e = Example("L1", "Belka ciągła trzyprzęsłowa", "Three-span continuous beam").text("data",
    "Przęsła 4, 6 i 5 m, przekrój 0,3 × 0,6 m, E = 30 GPa; q = 20 kN/m na całej długości i siła 50 kN w środku drugiego przęsła.",
    "Spans 4, 6 and 5 m, section 0.3 × 0.6 m, E = 30 GPa; q = 20 kN/m along the whole beam and a force of 50 kN in the middle of the second span."
    ).text("hand", "Równanie trzech momentów dla podpór B i C, przęsła z zasady superpozycji.",
           "The theorem of three moments for the supports B and C, the span moments by superposition.")
L, q, P = (4.0, 6.0, 5.0), 20.0, 50.0
a2 = q * L[1] ** 3 / 4 + 6 * P * L[1] ** 2 / 16
A = np.array([[2 * (L[0] + L[1]), L[1]], [L[1], 2 * (L[1] + L[2])]])
MB, MC = np.linalg.solve(A, [-(q * L[0] ** 3 / 4 + a2), -(a2 + q * L[2] ** 3 / 4)])
RA = q * L[0] / 2 + MB / L[0]
RB = q * L[0] / 2 - MB / L[0] + q * L[1] / 2 + P / 2 + (MC - MB) / L[1]
Mm = q * L[1] ** 2 / 8 + P * L[1] / 4 + (MB + MC) / 2
s = new(0.5)
b = [bar(s, (x, 0, 0), (x + l_, 0, 0), rect(0.3, 0.6)) for x, l_ in zip((0, 4, 10), L)]
sup(s, f"{b[0]}/v1", [1, 1, 1, 1, 0, 0])
for i in b:
    sup(s, f"{i}/v2", [0, 1, 1, 0, 0, 0])
    load(s, i, 0, 0, -q)
load(s, spot(s, (7, 0, 0)), 0, 0, -P)
fe, (r,) = solve(s)
e.cmp("moment nad podporą B", "moment at the support B", MB, force(fe, r, b[1], 0)["My"], "kNm", 0.01)
e.cmp("moment nad podporą C", "moment at the support C", MC, force(fe, r, b[2], 0)["My"], "kNm", 0.01)
e.cmp("moment w środku przęsła 2", "moment in the middle of the span 2", Mm, force(fe, r, b[1], 3)["My"], "kNm", 0.01)
e.cmp("reakcja A", "reaction A", RA, r.R[at(fe, (0, 0, 0)), 2], "kN", 0.01)
e.cmp("reakcja B", "reaction B", RB, r.R[at(fe, (4, 0, 0)), 2], "kN", 0.01)
e.text("note", "Różnica wynika z odkształceń postaciowych: program liczy belkę Timoszenki, równanie trzech momentów je pomija.",
       "The difference comes from the shear deformation: the program has a Timoshenko beam, the theorem of three moments leaves it out.")
OUT.append(e)

# ------------------------------------------------ L2: a portal frame – slope-deflection
e = Example("L2", "Rama portalowa przechyłowa", "Portal frame with sway").text("data",
    "Słupy 4 m utwierdzone w fundamentach, rygiel 6 m; słupy 0,3 × 0,3 m, rygiel 0,3 × 0,5 m; siła pozioma 30 kN w narożu i q = 15 kN/m na ryglu.",
    "Columns of 4 m fixed in the foundations, a beam of 6 m; columns 0.3 × 0.3 m, the beam 0.3 × 0.5 m; a horizontal force of 30 kN at the corner and q = 15 kN/m on the beam."
    ).text("hand", "Metoda przemieszczeń (φB, φC, Δ) ze wzorami transformacyjnymi prętów nieodkształcalnych osiowo i postaciowo.",
           "The displacement method (φB, φC, Δ) with the slope-deflection equations, without axial and shear deformation.")
H, Lb, E = 4.0, 6.0, E_
ic, ib = E * 0.3 ** 4 / 12 / H, E * 0.3 * 0.5 ** 3 / 12 / Lb
FEM_ = 15 * Lb ** 2 / 12
# M_AB = 2i(2φA + φB − 3ψ) ± FEM; the joints B, C and the shear of the storey
A = np.array([[4 * ic + 4 * ib, 2 * ib, -6 * ic / H], [2 * ib, 4 * ic + 4 * ib, -6 * ic / H], [-6 * ic / H, -6 * ic / H, 24 * ic / H ** 2]])
fB, fC, D = np.linalg.solve(A, [FEM_, -FEM_, 30.0])
MBC, MCB = 4 * ib * fB + 2 * ib * fC - FEM_, 4 * ib * fC + 2 * ib * fB + FEM_
MAB = 2 * ic * fB - 6 * ic * D / H
MDC = 2 * ic * fC - 6 * ic * D / H
s = new(0.5)
stiff = own(E_, 0.2)
c1 = bar(s, (0, 0, 0), (0, 0, H), rect(0.3, 0.3))
c2 = bar(s, (Lb, 0, 0), (Lb, 0, H), rect(0.3, 0.3))
b = bar(s, (0, 0, H), (Lb, 0, H), rect(0.3, 0.5))
sup(s, f"{c1}/v1", FIX), sup(s, f"{c2}/v1", FIX)
load(s, b, 0, 0, -15), load(s, f"{c1}/v2", 30)
fe, (r,) = solve(s)
e.cmp("przesunięcie rygla", "sway of the beam", D * 1000, r.U[at(fe, (0, 0, H)), 0] * 1000, "mm", 0.03)
e.cmp("|M| u podstawy słupa lewego", "|M| at the foot of the left column", abs(MAB), abs(force(fe, r, c1, 0)["My"]), "kNm", 0.03)
e.cmp("|M| u podstawy słupa prawego", "|M| at the foot of the right column", abs(MDC), abs(force(fe, r, c2, 0)["My"]), "kNm", 0.03)
e.cmp("|M| w narożu prawym", "|M| at the right corner", abs(MCB), abs(force(fe, r, b, Lb)["My"]), "kNm", 0.03)
e.text("note", "Metoda ręczna pomija skrócenie słupów i ścinanie, stąd różnice do 3 %.", "The hand method leaves out the shortening of the columns and the shear – hence differences up to 3 %.")
OUT.append(e)

# ------------------------------------------------ L3: a statically indeterminate truss – the force method
e = Example("L3", "Kratownica jednokrotnie statycznie niewyznaczalna", "Truss with one redundant bar").text("data",
    "Kwadrat 3 × 3 m z dwiema przekątnymi, pręty stalowe o A = 10 cm², siła pozioma 100 kN w górnym węźle.",
    "A square 3 × 3 m with both diagonals, steel bars of A = 10 cm², a horizontal force of 100 kN at the upper node."
    ).text("hand", "Metoda sił: przecięta jedna przekątna, δ₁₁ i δ₁₀ ze wzoru Maxwella–Mohra.", "The force method: one diagonal cut, δ₁₁ and δ₁₀ by the Maxwell–Mohr integral.")
a, P, c = 3.0, 100.0, math.sqrt(0.5)
#        left      right     top       bottom   AC (redundant) BD
n1 = np.array([-c, -c, -c, -c, 1, 1])
ln = np.array([a, a, a, a, a / c, a / c])
n0 = np.array([0.0, -P, -P, 0.0, P / c, 0.0])                     # with the diagonal from the lower left node to the loaded side cut out below
n0 = np.array([P, 0.0, 0.0, P, 0.0, -P / c])                       # the basic system: the compressed diagonal alone
X = -(n0 * n1 * ln).sum() / (n1 * n1 * ln).sum()
N = n0 + X * n1
s = new(5.0)
sec = dict(typ="prostokąt", b=0.02, h=0.05)
pts = dict(A=(0, 0, 0), B=(a, 0, 0), C=(a, 0, a), D=(0, 0, a))
T = {}
for nm in ("AD", "BC", "DC", "AB", "AC", "BD"):
    T[nm] = bar(s, pts[nm[0]], pts[nm[1]], sec, steel, praca="przegubowy")
sup(s, f"{T['AD']}/v1", [1, 1, 1, 0, 0, 0]), sup(s, f"{T['BC']}/v1", [0, 1, 1, 0, 0, 0])
for p in ("DC",):
    sup(s, f"{T[p]}/v1", [0, 1, 0, 0, 0, 0]), sup(s, f"{T[p]}/v2", [0, 1, 0, 0, 0, 0])
load(s, f"{T['AD']}/v2", P)
fe, (r,) = solve(s)
names = dict(AD=0, BC=1, DC=2, AB=3, AC=4, BD=5)
for nm in ("AD", "BC", "DC", "AC", "BD"):
    e.cmp(f"siła w pręcie {nm}", f"force in the bar {nm}", N[names[nm]], force(fe, r, T[nm], 0)["N"], "kN", 0.002)
OUT.append(e)

# ------------------------------------------------ L4: a grillage – compatibility of two crossing beams
e = Example("L4", "Ruszt z dwóch belek", "Grillage of two crossing beams").text("data",
    "Belki swobodnie podparte 6 m i 4 m skrzyżowane w środkach, przekrój 0,2 × 0,4 m, siła 80 kN w skrzyżowaniu.",
    "Simply supported beams of 6 m and 4 m crossing in their middles, section 0.2 × 0.4 m, a force of 80 kN at the crossing."
    ).text("hand", "Równość ugięć obu belek w skrzyżowaniu: siła dzieli się odwrotnie do L³/48EI + L/4GAₛ.",
           "Equal deflections of both beams at the crossing: the force is shared inversely to L³/48EI + L/4GAₛ.")
I, GA = 0.2 * 0.4 ** 3 / 12, E_ / 2.4 * 0.08 * 5 / 6
f = [l_ ** 3 / 48 / E_ / I + l_ / 4 / GA for l_ in (6.0, 4.0)]
P1 = 80 * f[1] / (f[0] + f[1])
s = new(0.5)
b1, b2 = bar(s, (-3, 0, 0), (3, 0, 0), rect(0.2, 0.4)), bar(s, (0, -2, 0), (0, 2, 0), rect(0.2, 0.4))
for b_, ax in ((b1, 0), (b2, 1)):
    for v in (1, 2):
        sup(s, f"{b_}/v{v}", [1, 1, 1] + ([1, 0, 0] if ax == 0 else [0, 1, 0]) if v == 1 else [0, 0, 1] + [0, 0, 0])
load(s, spot(s, (0, 0, 0)), 0, 0, -80)
fe, (r,) = solve(s)
e.cmp("ugięcie skrzyżowania", "deflection of the crossing", P1 * f[0] * 1000, -r.U[at(fe, (0, 0, 0)), 2] * 1000, "mm", 0.005)
e.cmp("reakcja belki 6 m", "reaction of the 6 m beam", P1 / 2, r.R[at(fe, (3, 0, 0)), 2], "kN", 0.005)
e.cmp("moment w belce 4 m", "moment in the 4 m beam", (80 - P1) * 4 / 4, force(fe, r, b2, 2 - 1e-6)["My"], "kNm", 0.005)
OUT.append(e)

# ------------------------------------------------ L5: a beam on an elastic support at its middle
e = Example("L5", "Belka z podporą sprężystą i przegubem", "Beam with a spring support and a hinge").text("data",
    "Belka utwierdzona z lewej, długości 8 m (0,3 × 0,5 m), q = 10 kN/m; sprężyna k = 5000 kN/m na prawym końcu. Druga belka: utwierdzona obustronnie 2 × 4 m z przegubem w środku, obciążona tylko lewa połowa.",
    "A beam fixed on the left, 8 m long (0.3 × 0.5 m), q = 10 kN/m, a spring k = 5000 kN/m at the right end. A second beam: fixed at both ends, 2 × 4 m, with a hinge in the middle, only the left half loaded."
    ).text("hand", "Metoda sił: reakcja sprężyny R = f₀ / (f₁ + 1/k); siła w przegubie z równości ugięć końców obu wsporników.",
           "The force method: the reaction of the spring R = f₀ / (f₁ + 1/k); the force in the hinge from the equal deflections of the tips of both cantilevers.")
I, GA, L_, q = 0.3 * 0.5 ** 3 / 12, E_ / 2.4 * 0.15 * 5 / 6, 8.0, 10.0
R = (q * L_ ** 4 / 8 / E_ / I + q * L_ ** 2 / 2 / GA) / (L_ ** 3 / 3 / E_ / I + L_ / GA + 1 / 5000)
s = new(0.5)
b = bar(s, (0, 0, 0), (L_, 0, 0), rect(0.3, 0.5))
sup(s, f"{b}/v1", FIX), sup(s, f"{b}/v2", [0] * 6, [0, 0, 5000, 0, 0, 0])
load(s, b, 0, 0, -q)
fe, (r,) = solve(s)
e.cmp("reakcja sprężyny", "reaction of the spring", R, r.R[at(fe, (L_, 0, 0)), 2], "kN", 0.002)
e.cmp("moment utwierdzenia", "moment at the fixed end", R * L_ - q * L_ ** 2 / 2, force(fe, r, b, 0)["My"], "kNm", 0.002)
s = new(0.5)
b1, b2 = bar(s, (0, 0, 0), (4, 0, 0), rect(0.3, 0.5)), bar(s, (4, 0, 0), (8, 0, 0), rect(0.3, 0.5))
M.set_hinge(s, b1, "2", [-1, -1, -1, -1, 0, -1])
sup(s, f"{b1}/v1", FIX), sup(s, f"{b2}/v2", FIX)
load(s, b1, 0, 0, -q)
fe, (r,) = solve(s)
# only the left half loaded: the force X in the hinge from the equal deflections of both tips
X = (q * 4 ** 4 / 8 / E_ / I + q * 16 / 2 / GA) / 2 / (64 / 3 / E_ / I + 4 / GA)
e.cmp("przegub: moment w utwierdzeniu lewym", "the hinge: moment at the left end", X * 4 - q * 8, force(fe, r, b1, 0)["My"], "kNm", 0.002)
e.cmp("przegub: moment w utwierdzeniu prawym", "the hinge: moment at the right end", -X * 4, force(fe, r, b2, 4)["My"], "kNm", 0.002)
OUT.append(e)

# ------------------------------------------------ L6: a simply supported rectangular plate – Navier's double series
e = Example("L6", "Płyta prostokątna swobodnie podparta", "Simply supported rectangular plate").text("data",
    "Płyta 6 × 4 m, t = 0,16 m, ν = 0,2, p = 10 kN/m², siatka 0,2 m, podparcie pionowe na obwodzie, w narożach bez unoszenia.",
    "A plate 6 × 4 m, t = 0.16 m, ν = 0.2, p = 10 kN/m², mesh 0.2 m, a vertical support round it, the corners held down."
    ).text("hand", "Podwójny szereg Naviera (płyta Kirchhoffa), 60 × 60 wyrazów.", "The double series of Navier (Kirchhoff plate), 60 × 60 terms.")


def navier(a, b, t, p, E, nu, n=121):
    D = E * t ** 3 / 12 / (1 - nu ** 2)
    w = mx = my = 0.0
    for m_ in range(1, n, 2):
        for n_ in range(1, n, 2):
            k = 16 * p / math.pi ** 6 / m_ / n_ / ((m_ / a) ** 2 + (n_ / b) ** 2) ** 2 * math.sin(m_ * math.pi / 2) * math.sin(n_ * math.pi / 2)
            w += k / D
            mx += k * math.pi ** 2 * ((m_ / a) ** 2 + nu * (n_ / b) ** 2)
            my += k * math.pi ** 2 * ((n_ / b) ** 2 + nu * (m_ / a) ** 2)
    return w, mx, my


def node_mean(fe, v, p):
    """The mean of an element value over the elements meeting at the point p."""
    k = at(fe, p)
    return float(np.mean([v[i] for i, sh in enumerate(fe.shells) if k in sh["n"]]))


w, mx, my = navier(6, 4, 0.16, 10, E_, 0.2)
s = new(0.2)
pl = plate(s, [(0, 0, 0), (6, 0, 0), (6, 4, 0), (0, 4, 0)], 0.16)
for k in range(1, 5):
    sup(s, f"{pl}/e{k}", [0, 0, 1, 0, 0, 0])
sup(s, f"{pl}/v1", [1, 1, 1, 0, 0, 0]), sup(s, f"{pl}/v2", [0, 1, 1, 0, 0, 0])
load(s, pl, 0, 0, -10)
fe, (r,) = solve(s)
e.cmp("ugięcie środka", "deflection of the middle", w * 1000, -r.U[at(fe, (3, 2, 0)), 2] * 1000, "mm", 0.03)
e.cmp("moment mx w środku", "moment mx in the middle", mx, abs(node_mean(fe, r.shell[:, 3], (3, 2, 0))), "kNm/m", 0.03)
e.cmp("moment my w środku", "moment my in the middle", my, abs(node_mean(fe, r.shell[:, 4], (3, 2, 0))), "kNm/m", 0.03)
e.text("note", "Element MITC4 liczy płytę Reissnera–Mindlina: przy miękkim podparciu brzegu ugięcie jest o 1–3 % większe od ugięcia płyty Kirchhoffa.",
       "The MITC4 element is a Reissner–Mindlin plate: with a soft support of the edge its deflection is 1–3 % over that of the Kirchhoff plate.")
OUT.append(e)
sys.exit(finish("linear", OUT) > 0)
