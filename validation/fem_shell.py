"""Linear statics of shells and solids, ribs, claddings: against solutions of the differential equations and of elasticity."""
from fem_common import *
OUT = []

# ------------------------------------------------ S1: a water tank – a beam on an elastic foundation
e = Example("P1", "Ściana zbiornika walcowego", "Wall of a cylindrical tank").text("data",
    "Ściana utwierdzona w dnie, promień 5 m, wysokość 4 m, t = 0,2 m, ν = 0,2, parcie wody 10 kN/m³; ćwiartka zbiornika z warunkami symetrii, 24 płaskie pasy powłoki.",
    "A wall fixed in the base, radius 5 m, height 4 m, t = 0.2 m, ν = 0.2, water 10 kN/m³; a quarter of the tank with the conditions of symmetry, 24 flat strips of a shell."
    ).text("hand", "Równanie pasma ściany jako belki Timoszenki na sprężystym podłożu Et/R² (M′ = V, V′ = p(z) − Et/R²·w), warunki brzegowe utwierdzenia i brzegu swobodnego – metoda strzałów (Runge–Kutta).",
           "A strip of the wall as a Timoshenko beam on an elastic foundation Et/R² (M′ = V, V′ = p(z) − Et/R²·w), a clamped and a free edge – the shooting method (Runge–Kutta).")
R_, H, t_ = 5.0, 4.0, 0.2
D, kw, Sv = E_ * t_ ** 3 / 12 / (1 - NU ** 2), E_ * t_ / R_ ** 2, 5 / 6 * E_ / 2.4 * t_


def shoot(m0, v0, part=True, n=4000):
    y, h, out = np.array([0.0, 0.0, m0, v0]), H / n, []
    f = lambda z, y: np.array([y[1] - y[3] / Sv, y[2] / D, y[3], (10 * (H - z) if part else 0.0) - kw * y[0]])     # w, φ, M, V
    out.append(y)
    for i in range(n):
        z = i * h
        a = f(z, y); b = f(z + h / 2, y + h / 2 * a); c = f(z + h / 2, y + h / 2 * b); d = f(z + h, y + h * c)
        y = y + h / 6 * (a + 2 * b + 2 * c + d)
        out.append(y)
    return np.array(out)


p0, p1, p2 = shoot(0, 0), shoot(1, 0, False), shoot(0, 1, False)
c = np.linalg.solve(np.column_stack([p1[-1, 2:], p2[-1, 2:]]), -p0[-1, 2:])
Y = p0 + c[0] * p1 + c[1] * p2
m0, hoop = Y[0, 2], E_ * t_ / R_ * Y[:, 0]
s, n_, els = new(0.1), 24, []
for k in range(n_):
    a0, a1 = k * math.pi / 2 / n_, (k + 1) * math.pi / 2 / n_
    A, B = [R_ * math.cos(a0), R_ * math.sin(a0)], [R_ * math.cos(a1), R_ * math.sin(a1)]
    i = plate(s, [(*A, 0), (*B, 0), (*B, H), (*A, H)], t_)
    els.append(i)
    sup(s, f"{i}/e1", FIX)
    nr = [math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2)]
    M.add_part(s, i, "G", "area", [10 * H * nr[0], 10 * H * nr[1], 0], w=[0, 0, 0], g="z")
sup(s, f"{els[0]}/e4", [0, 1, 0, 1, 0, 1]), sup(s, f"{els[-1]}/e2", [1, 0, 0, 0, 1, 1])
fe, (r,) = solve(s)
Z = fe.X[:, 2]
mid = int(np.argmax(hoop)) * H / 4000
C = np.array([fe.X[list(sh["n"])].mean(axis=0) for sh in fe.shells])
u = np.array([np.hypot(*(fe.X[k, :2] + r.U[k, :2])) - np.hypot(*fe.X[k, :2]) for k in range(len(fe.X))])
lev = Z[np.argmin(abs(Z - mid))]
rim = np.abs(Z - lev) < 1e-6
e.cmp("największe rozsunięcie promieniste", "largest radial displacement", np.interp(lev, np.linspace(0, H, 4001), Y[:, 0]) * 1e3, u[rim].mean() * 1e3, "mm", 0.02)
z1 = C[:, 2].min()
low = np.abs(C[:, 2] - z1) < 0.03
e.cmp(f"moment południkowy na wysokości {z1:.2f} m".replace(".", ","), f"meridional moment at the height {z1:.2f} m", abs(np.interp(z1, np.linspace(0, H, 4001), Y[:, 2])),
      np.abs(r.shell[low][:, 3:5]).max(axis=1).mean(), "kNm/m", 0.03)
e.cmp("moment utwierdzenia z reakcji na obwodzie", "clamping moment from the reactions, per metre", abs(m0),
      np.hypot(r.R[Z < 1e-9, 3], r.R[Z < 1e-9, 4]).sum() / (math.pi / 2 * R_), "kNm/m", 0.03)
OUT.append(e)

# ------------------------------------------------ S2: a thick tube – Lamé
e = Example("P2", "Rura grubościenna pod ciśnieniem (bryły)", "Thick tube under pressure (solids)").text("data",
    "Promienie 0,5 i 1,0 m, ciśnienie wewnętrzne 1 MPa, płaski stan odkształcenia, ν = 0,3; ćwiartka z brył TET10.",
    "Radii 0.5 and 1.0 m, an internal pressure of 1 MPa, plane strain, ν = 0.3; a quarter of TET10 solids.").text("hand",
    "Rozwiązanie Lamégo.", "The solution of Lamé.")
a, b, p, E, nu, n_ = 0.5, 1.0, 1000.0, 210e6, 0.3, 12
s = new(0.06)
an = np.linspace(0, math.pi / 2, n_ + 1)
ring = [(a * math.cos(q), a * math.sin(q), 0) for q in an][::-1] + [(b * math.cos(q), b * math.sin(q), 0) for q in an]
i = prism(s, ring, (0, 0, 0.1), own(E, nu))
for ax, v in ((0, 0.0), (1, 0.0), (2, 0.0), (2, 0.1)):
    sup(s, face(s, i, ax, v), [int(k == ax) for k in range(3)] + [0, 0, 0])
for k, f in enumerate(M.faces(s["els"][i]), 1):
    P = np.array(f[0])
    rr = np.hypot(P[:, 0], P[:, 1])
    if abs(rr - a).max() < 1e-9:
        m_ = P.mean(axis=0)
        load(s, f"{i}/f{k}", *(p * m_[:2] / np.hypot(*m_[:2])))
fe, (r,) = solve(s)
rn = np.hypot(fe.X[:, 0], fe.X[:, 1])
# the chords: the pressure acts on the same projections; the mean of the corners and the middles of the chords
ur = lambda x: (1 + nu) * p * a * a / E / (b * b - a * a) * ((1 - 2 * nu) * x + b * b / x)
g = lambda k: (r.U[k, 0] * fe.X[k, 0] + r.U[k, 1] * fe.X[k, 1]) / rn[k]
inn, outn = np.nonzero(abs(rn - a) < 1e-6)[0], np.nonzero(abs(rn - b) < 1e-6)[0]
e.cmp("przemieszczenie powierzchni wewnętrznej", "displacement of the inner surface", ur(a) * 1e6, np.mean([g(k) for k in inn]) * 1e6, "µm", 0.02)
e.cmp("przemieszczenie powierzchni zewnętrznej", "displacement of the outer surface", ur(b) * 1e6, np.mean([g(k) for k in outn]) * 1e6, "µm", 0.02)
T = fe.X[fe.tets].reshape(-1, 3)
S = r.solid.reshape(-1, 6)
cut = (abs(T[:, 1]) < 1e-9)
for x in (0.6, 0.8):
    near = cut & (abs(T[:, 0] - x) < 0.04)
    want = p * a * a / (b * b - a * a) * (1 + b * b / T[near, 0] ** 2)
    e.cmp(f"naprężenie obwodowe przy r ≈ {x:g} m".replace(".", ","), f"hoop stress at r ≈ {x:g} m", want.mean(), S[near, 1].mean(), "kPa", 0.03)
e.text("note", "Okrąg zastąpiono łamaną z 12 cięciw na ćwiartkę.", "The circle is replaced by 12 chords in the quarter.")
OUT.append(e)

# ------------------------------------------------ S3: a T section – a rib under a plate
e = Example("P3", "Belka teowa: żebro pod płytą", "T beam: a rib under a plate").text("data",
    "Rozpiętość 8 m, płyta 1,2 × 0,12 m (powłoka, ν = 0), żebro 0,3 × 0,4 m pod płytą (pręt), q = 20 kN/m, E = 30 GPa.",
    "Span 8 m, a plate 1.2 × 0.12 m (shell, ν = 0), a rib 0.3 × 0.4 m under the plate (bar), q = 20 kN/m, E = 30 GPa.").text("hand",
    "Przekrój teowy jako całość (twierdzenie Steinera), ugięcie od zginania i ścinania środnika.",
    "The T section as a whole (the parallel axis theorem), the deflection from bending and the shear of the web.")
L, b, hf, bw, hw, q = 8.0, 1.2, 0.12, 0.3, 0.4, 20.0
A1, A2 = b * hf, bw * hw
yc = (A1 * hf / 2 + A2 * (hf + hw / 2)) / (A1 + A2)
I = b * hf ** 3 / 12 + A1 * (yc - hf / 2) ** 2 + bw * hw ** 3 / 12 + A2 * (hf + hw / 2 - yc) ** 2
f = 5 * q * L ** 4 / 384 / E_ / I + q * L * L / 8 / (E_ / 2 * bw * (hf + hw) * 5 / 6)
MM = q * L * L / 8
s = new(0.2)
pl = plate(s, [(0, -b / 2, 0), (L, -b / 2, 0), (L, b / 2, 0), (0, b / 2, 0)], hf, own(E_, 0.0))
rb = bar(s, (0, 0, 0), (L, 0, 0), rect(bw, hw), own(E_, 0.0), ez=-(hf + hw) / 2)
sup(s, f"{rb}/v1", [1, 1, 1, 1, 0, 1]), sup(s, f"{rb}/v2", [0, 1, 1, 1, 0, 1])
load(s, pl, 0, 0, -q / b)
fe, (r,) = solve(s)
v = force(fe, r, rb, L / 2)
e.cmp("ugięcie w środku", "deflection in the middle", f * 1e3, -r.U[at(fe, (L / 2, 0, 0)), 2] * 1e3, "mm", 0.03)
e.cmp("siła rozciągająca żebro", "tension of the rib", MM / I * (hf + hw / 2 - yc) * A2, v["N"], "kN", 0.02)
e.cmp("moment własny żebra", "own moment of the rib", MM * (bw * hw ** 3 / 12) / I, v["My"], "kNm", 0.03)
OUT.append(e)

# ------------------------------------------------ S4: a circular plate
e = Example("P4", "Płyta okrągła utwierdzona", "Clamped circular plate").text("data",
    "Promień 2 m, t = 0,1 m, p = 10 kN/m², ν = 0,2; wielokąt o 48 bokach.", "Radius 2 m, t = 0.1 m, p = 10 kN/m², ν = 0.2; a polygon of 48 sides."
    ).text("hand", "Rozwiązanie zamknięte: w₀ = pR⁴/64D + pR²/4κGt, m₀ = (1+ν)pR²/16, mR = −pR²/8.",
           "The closed solution: w₀ = pR⁴/64D + pR²/4κGt, m₀ = (1+ν)pR²/16, mR = −pR²/8.")
R_, t_, p = 2.0, 0.1, 10.0
D = E_ * t_ ** 3 / 12 / (1 - NU ** 2)
s = new(0.15)
P = [(R_ * math.cos(2 * math.pi * k / 48), R_ * math.sin(2 * math.pi * k / 48), 0) for k in range(48)]
i = plate(s, P, t_)
for k in range(1, 49):
    sup(s, f"{i}/e{k}", FIX)
spot(s, (0, 0, 0))
load(s, i, 0, 0, -p)
fe, (r,) = solve(s)
k0 = int(np.argmin(np.linalg.norm(fe.X, axis=1)))
e.cmp("ugięcie środka", "deflection of the middle", (p * R_ ** 4 / 64 / D + p * R_ ** 2 / 4 / (5 / 6 * E_ / 2.4 * t_)) * 1e3, -r.U[k0, 2] * 1e3, "mm", 0.02)
C = np.array([fe.X[list(sh["n"])].mean(axis=0) for sh in fe.shells])
c0 = np.linalg.norm(C, axis=1) < 0.3
rc = np.linalg.norm(C[c0], axis=1)
e.cmp("moment w środku (średnia do r = 0,3 m)", "moment in the middle (the mean to r = 0.3 m)", (p / 16 * (2 * 1.2 * R_ ** 2 - 4 * 1.2 * rc ** 2) / 2).mean(),
      np.abs(r.shell[c0][:, 3:5]).mean(), "kNm/m", 0.02)
edge_ = [k for k in range(len(fe.X)) if np.hypot(*fe.X[k, :2]) > R_ - 0.01]
e.cmp("moment utwierdzenia z reakcji", "clamping moment from the reactions", p * R_ ** 2 / 8, np.hypot(r.R[edge_, 3], r.R[edge_, 4]).sum() / (2 * math.pi * R_), "kNm/m", 0.03)
OUT.append(e)

# ------------------------------------------------ S5: a cladding – the tributary areas
e = Example("P5", "Okładzina na czterech belkach", "Cladding on four beams").text("data",
    "Ruszt prostokątny 6 × 4 m na czterech narożach, okładzina dwukierunkowa z obciążeniem 5 kN/m².",
    "A rectangular frame 6 × 4 m on its four corners, a two-way cladding with a load of 5 kN/m².").text("hand",
    "Koperta: trapezy na belkach 6 m, trójkąty na belkach 4 m.", "The envelope of tributary areas: trapezoids on the 6 m beams, triangles on the 4 m ones.")
s = new(0.1)
P = [(0, 0, 0), (6, 0, 0), (6, 4, 0), (0, 4, 0)]
B = [bar(s, P[k], P[(k + 1) % 4], rect(0.2, 0.3)) for k in range(4)]
for b_ in B:
    M.set_hinge(s, b_, "1", [-1, -1, -1, -1, 0, 0]), M.set_hinge(s, b_, "2", [-1, -1, -1, -1, 0, 0])
for p_ in P:
    sup(s, spot(s, p_), FIX)
c = M.new(s, "face", [[list(map(float, q)) for q in P]], M.CLAD, {})
load(s, c, 0, 0, -5)
fe, (r,) = solve(s)
x = np.linspace(0, 6, 60001)
w = 5 * np.minimum(np.minimum(x, 6 - x), 2)
Rb = w.sum() * (x[1] - x[0]) / 2
e.cmp("moment w belce 6 m", "moment in the 6 m beam", Rb * 3 - (w * (3 - x))[x <= 3].sum() * (x[1] - x[0]), force(fe, r, B[0], 3)["My"], "kNm", 0.01)
e.cmp("moment w belce 4 m", "moment in the 4 m beam", 10 * 4 ** 2 / 12, force(fe, r, B[1], 2)["My"], "kNm", 0.01)
OUT.append(e)
sys.exit(finish("shell", OUT) > 0)
