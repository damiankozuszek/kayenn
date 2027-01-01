"""The stability of slopes, the flow of heat and of water, the action of temperature."""
from fem_common import *
OUT = []


def soil(phi, c, psi=0.0, gam=20.0, **k):
    return dict(t=1.0, mat="g", rodzina="Grunty", grunt=dict(nazwa="g", sym="Pd", met="E", E=100.0, v=0.3, gamma=gam, phi=phi, c=c, psi=psi, **k))


def spiral(phi, c, gam, H, beta):
    """The height factor of the slope through its toe by a rigid rotation along a logarithmic spiral (the upper bound of the limit analysis):
    the strength divided by F so that the rate of the work of the weight equals the dissipation; the least F over the spirals."""
    def factor(F, A, B):
        """(dissipation − work) least over the spirals given by the angles A < B from the centre to the crest and to the toe."""
        t = math.tan(phi) / F
        E1 = np.exp((B - A) * t)
        h = np.sin(B) * E1 - np.sin(A)                                 # H / r0
        Lc = (np.cos(A) - np.cos(B) * E1) - h / math.tan(beta)     # the crest: from the edge of the slope to the spiral / r0
        ok = (h > 1e-3) & (Lc > 1e-3)
        # the moments of the weights / (γ r0³): the sector of the spiral, the triangles centre–crest and centre–slope
        f1 = ((3 * t * np.cos(B) + np.sin(B)) * np.exp(3 * (B - A) * t) - 3 * t * np.cos(A) - np.sin(A)) / 3 / (1 + 9 * t * t)
        f2 = Lc * (2 * np.cos(A) - Lc) * np.sin(A) / 6
        xs, xt = np.cos(A) - Lc, np.cos(B) * E1                            # the edge of the slope, the toe (from the centre)
        ys, yt = np.sin(A), np.sin(B) * E1
        f3 = (xs * yt - xt * ys) / 2 * (xs + xt) / 3
        work = gam * (f1 - f2 - f3)
        diss = c / F * ((np.exp(2 * (B - A) * t) - 1) / 2 / t if t > 1e-9 else (B - A))
        r0 = H / np.where(ok, h, 1)
        return np.where(ok & (work > 0), diss - work * r0, np.inf).min()
    a = np.radians(np.linspace(1, 89, 353))
    A, B = np.meshgrid(a, np.radians(np.linspace(20, 130, 441)))
    return bisect(lambda F: factor(F, A, np.maximum(B, A + 1e-3)), 0.3, 6)


def slope(P, pr, h, lines=()):
    s = new(h, 1.0)
    plate(s, [(x, 0, z) for x, z in P], 1.0, pr)
    for ln in lines:
        M.new(s, "line", [[x, 0.0, z] for x, z in ln], M.WATER, None)
    return solve(s, "slope")[1][0].slope


e = Example("Z1", "Stateczność zbocza – analiza graniczna", "Stability of a slope – limit analysis").text("data",
    "Wysokość 8 m, γ = 20 kN/m³: nachylenie 60°, φ = 20°, c = 20 kPa; nachylenie 45°, φ = 25°, c = 15 kPa; nachylenie 70°, φ = 0, c = 40 kPa. ψ = φ.",
    "Height 8 m, γ = 20 kN/m³: slope 60°, φ = 20°, c = 20 kPa; slope 45°, φ = 25°, c = 15 kPa; slope 70°, φ = 0, c = 40 kPa. ψ = φ.").text("hand",
    "Twierdzenie kinematyczne: obrót bryły po spirali logarytmicznej przez podstawę skarpy, najmniejsze F z 155 000 spiral.",
    "The kinematic theorem: a rotation along a logarithmic spiral through the toe, the least F of 155 000 spirals.")
H = 8.0
for be, ph, c in ((60, 20.0, 20.0), (45, 25.0, 15.0), (70, 0.0, 40.0)):
    a = H / math.tan(math.radians(be))
    F = spiral(math.radians(ph), c, 20.0, H, math.radians(be))
    b = slope([(-12, -4), (a + 18, -4), (a + 18, H), (a, H), (0, 0), (-12, 0)], soil(ph, c, ph), 0.5)
    e.cmp(f"FS, MES, β = {be}°, φ = {ph:g}°", f"FS, FEM, β = {be}°, φ = {ph:g}°", F, b["fs"], "", 0.03)
    e.cmp(f"FS, Bishop, β = {be}°, φ = {ph:g}°", f"FS, Bishop, β = {be}°, φ = {ph:g}°", F, b["bishop"]["fs"], "", 0.03)
e.text("note", "Rozwiązanie kinematyczne jest oszacowaniem od góry. Wynik MES maleje z zagęszczaniem siatki (β = 45°: 0,8 m – 1,434; 0,5 m – 1,416; 0,35 m – 1,404), jest więc zawyżony o 1–3 %, po stronie niebezpiecznej; dlatego program podaje obok wynik Bishopa.", "The kinematic solution is an upper bound. The FEM result falls with a finer mesh (β = 45°: 0.8 m – 1.434; 0.5 m – 1.416; 0.35 m – 1.404), so it is 1–3 % too high, on the unsafe side; that is why the program gives the result of Bishop beside it.")
OUT.append(e)

e = Example("Z2", "Zbocze z wodą w poziomie terenu", "Slope with the water table at its surface").text("data",
    "Nachylenie 1:2, grunt niespoisty φ = 40°, γsr = 20 kN/m³, zwierciadło w powierzchni zbocza (rozkład hydrostatyczny od zwierciadła).",
    "Slope 1:2, a cohesionless soil φ = 40°, γsat = 20 kN/m³, the water table at the surface (hydrostatic below the table).").text("hand",
    "Zbocze nieskończone: F = (1 − γw/(γ·cos²β))·tg φ / tg β.", "The infinite slope: F = (1 − γw/(γ·cos²β))·tan φ / tan β.")
b = slope([(-10, -3), (30, -3), (30, 10), (20, 10), (0, 0), (-10, 0)], soil(40.0, 0.0, 0.0, gsat=20.0), 2.0, [[(-10, 0), (0, 0), (20, 10), (30, 10)]])
e.cmp("FS, Bishop", "FS, Bishop", (1 - .5 / .8) * math.tan(math.radians(40)) * 2, b["bishop"]["fs"], "", 0.02)
OUT.append(e)


def mat(lam=2.0, E=E_, nu=0.0, **k):
    return dict(own(E, nu, 9.80665), heat=dict(lam=lam, c=1000.0, alpha=1e-5), **k)


def cond(s, on, kind, field="heat", **k):
    M.set_cond(s, on, dict(field=field, kind=kind, **k))


e = Example("C1", "Ściana dwuwarstwowa – przenikanie ciepła", "Two-layer wall – heat transfer").text("data",
    "Warstwy 0,2 m (λ = 1,7) i 0,1 m (λ = 0,04 W/mK), +20 °C z α = 7,7 i −20 °C z α = 25 W/m²K.", "Layers of 0.2 m (λ = 1.7) and 0.1 m (λ = 0.04 W/mK), +20 °C with h = 7.7 and −20 °C with h = 25 W/m²K."
    ).text("hand", "Suma oporów cieplnych.", "The sum of the thermal resistances.")
s = new(0.1)
sq = lambda x: [(x, 0, 0), (x, .2, 0), (x, .2, .2), (x, 0, .2)]
a, b = prism(s, sq(0), (.2, 0, 0), mat(1.7)), prism(s, sq(.2), (.1, 0, 0), mat(0.04))
cond(s, face(s, a, 0, 0.0), "exch", h=7.7, v=20.0), cond(s, face(s, b, 0, .3), "exch", h=25.0, v=-20.0)
fe, res = solve(s, "heat")
q = 40 / (1 / 7.7 + .2 / 1.7 + .1 / .04 + 1 / 25)
T = res[0].field["val"]["T"]
e.cmp("temperatura powierzchni wewnętrznej", "temperature of the inner surface", 20 - q / 7.7, T[at(fe, (0, 0, 0))], "°C", 1e-4)
e.cmp("temperatura styku warstw", "temperature between the layers", 20 - q * (1 / 7.7 + .2 / 1.7), T[at(fe, (.2, 0, 0))], "°C", 1e-4)
OUT.append(e)

e = Example("C2", "Ochładzanie ściany – przepływ nieustalony", "Cooling of a wall – transient flow").text("data",
    "Ściana 0,4 m, λ = 2 W/mK, ρc = 1 MJ/m³K, z 100 °C, obie strony omywane powietrzem 0 °C, α = 10 W/m²K (Bi = 1).",
    "A wall of 0.4 m, λ = 2 W/mK, ρc = 1 MJ/m³K, from 100 °C, air of 0 °C on both sides, h = 10 W/m²K (Bi = 1).").text("hand",
    "Szereg Fouriera z pierwiastkami β·tg β = Bi.", "The Fourier series with the roots β·tan β = Bi.")
s = new(0.05)
i = prism(s, sq(0), (.4, 0, 0), mat())
for x in (0, .4):
    cond(s, face(s, i, 0, x), "exch", h=10.0, v=0.0)
s["heat"] = dict(mode="time", T0=100.0, end=12.0, n=24)
fe, res = solve(s, "heat")
B = [bisect(lambda b: b * math.sin(b) - math.cos(b), k * math.pi + 1e-9, k * math.pi + math.pi / 2) for k in range(30)]
for r in res:
    t = r.field["t"] * 3600
    if any(abs(t / 3600 - h) < 1e-6 for h in (3, 6, 12)):
        want = [100 * sum(4 * math.sin(b) / (2 * b + math.sin(2 * b)) * math.exp(-b * b * 2e-6 * t / .04) * math.cos(b * x) for b in B) for x in (0, 1)]
        e.cmp(f"środek po {t / 3600:g} h", f"the middle after {t / 3600:g} h", want[0], r.field["val"]["T"][at(fe, (.2, 0, 0))], "°C", 0.01)
        e.cmp(f"powierzchnia po {t / 3600:g} h", f"the surface after {t / 3600:g} h", want[1], r.field["val"]["T"][at(fe, (0, 0, 0))], "°C", 0.01)
OUT.append(e)

e = Example("C3", "Filtracja pod budowlą piętrzącą", "Seepage under a dam").text("data",
    "Warstwa przepuszczalna 6 m, k = 10⁻⁴ m/s, płaskie szczelne dno 8 m, różnica poziomów wody 5 m; obszar 30 m na każdą stronę.",
    "A pervious layer of 6 m, k = 10⁻⁴ m/s, a flat impervious base of 8 m, a difference of the water levels of 5 m; the region of 30 m on each side.").text("hand",
    "Odwzorowanie konforemne: Q = k·ΔH·K(√(1−m²))/(2K(m)), m = tgh(πB/4T) (Harr).", "The conformal mapping: Q = k·ΔH·K(√(1−m²))/(2K(m)), m = tanh(πB/4T) (Harr).")


def Kell(m):
    a, b = 1.0, math.sqrt(1 - m * m)
    while abs(a - b) > 1e-15:
        a, b = (a + b) / 2, math.sqrt(a * b)
    return math.pi / 2 / a


m_ = math.tanh(math.pi * 8 / 4 / 6)
s = new(0.5)
gr = dict(soil(30.0, 5.0), filt=dict(k=1e-4))
i = plate(s, [(-34, 0, 0), (34, 0, 0), (34, 0, 6), (4, 0, 6), (-4, 0, 6), (-34, 0, 6)], 1.0, gr)
E = {round(sum(p[0] for p in q) / 2, 3): f"{i}/e{k}" for k, (q, _) in enumerate(M.edges(s["els"][i]), 1) if all(abs(p[2] - 6) < 1e-9 for p in q)}
for v in (-4, 4):
    s["ref"][f"{i}/v{next(k for k, p in enumerate(M.points(s['els'][i]), 1) if abs(p[0] - v) < 1e-9 and p[2] == 6)}"] = dict(size=0.05, radius=0.2)
cond(s, E[-19.0], "head", "seep", v=11.0), cond(s, E[19.0], "head", "seep", v=6.0)
fe, res = solve(s, "seep")
e.cmp("wydatek na 1 m", "discharge per metre", 1e-4 * 5 * Kell(math.sqrt(1 - m_ * m_)) / 2 / Kell(m_) * 86400, abs(res[0].field["total"][0]) * 86400, "m³/d", 0.02)
OUT.append(e)

e = Example("C4", "Temperatura: rama i belka utwierdzona", "Temperature: a frame and a clamped beam").text("data",
    "Belka utwierdzona obustronnie 6 m, 0,2 × 0,4 m, ogrzana o 30 K z różnicą 20 K między krawędziami; portal o słupach utwierdzonych (b = 6, h = 4 m, pręty 0,3 × 0,3 m), rygiel ogrzany o 40 K.",
    "A beam of 6 m fixed at both ends, 0.2 × 0.4 m, heated by 30 K with a difference of 20 K between its edges; a portal with fixed columns (b = 6, h = 4 m, bars 0.3 × 0.3 m), the beam heated by 40 K."
    ).text("hand", "N = −EA·αΔT, M = EI·αΔT/h; rama – metoda przemieszczeń z wydłużeniem rygla αΔT·b.", "N = −EA·αΔT, M = EI·αΔT/h; the frame – the displacement method with the elongation αΔT·b.")
s = new(1.0)
i = bar(s, (0, 0, 0), (6, 0, 0), rect(.2, .4), mat())
sup(s, f"{i}/v1", FIX), sup(s, f"{i}/v2", FIX), M.set_temp(s, i, "G", (30.0, 20.0))
fe, (r,) = solve(s)
v = force(fe, r, i, 2.5)
e.cmp("siła podłużna", "axial force", -E_ * .08 * 3e-4, v["N"], "kN", 0.002)
e.cmp("moment zginający", "bending moment", E_ * .2 * .4 ** 3 / 12 * 1e-5 * 20 / .4, abs(v["My"]), "kNm", 0.002)
EI, EA, d = E_ * .3 ** 4 / 12, E_ * .09, 1e-5 * 40 * 6 / 2
# a half of the symmetric frame: the column (h), a half of the beam with its slope 0 in the middle; unknown: φ of the corner, its shift u
h_, b_ = 4.0, 6.0
A = np.array([[4 * EI / h_ + 2 * EI / b_, -6 * EI / h_ ** 2], [-6 * EI / h_ ** 2, 12 * EI / h_ ** 3 + 2 * EA / b_]])
f_, u_ = np.linalg.solve(A, [0, 2 * EA / b_ * d])
Mf = 6 * EI / h_ ** 2 * u_ - 2 * EI / h_ * f_
s = new(0.5)
c1, b1, c2 = bar(s, (0, 0, 0), (0, 0, h_), rect(.3, .3), mat()), bar(s, (0, 0, h_), (b_, 0, h_), rect(.3, .3), mat()), bar(s, (b_, 0, h_), (b_, 0, 0), rect(.3, .3), mat())
sup(s, f"{c1}/v1", FIX), sup(s, f"{c2}/v2", FIX), M.set_temp(s, b1, "G", (40.0, 0.0))
fe, (r,) = solve(s)
e.cmp("rama: moment u podstawy słupa", "the frame: moment at the foot of a column", Mf, abs(force(fe, r, c1, 0)["My"]), "kNm", 0.02)
OUT.append(e)
sys.exit(finish("ground", OUT) > 0)
