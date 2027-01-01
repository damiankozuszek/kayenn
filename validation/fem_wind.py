"""Wind and snow from the flow field (CFD) against the coefficients of PN-EN 1991-1-4 and PN-EN 1991-1-3. This is a comparison of a
simulation with values of the code – a check of its order and of the resultants, not of every point. One case: fem_wind.py name."""
from fem_common import *
import kayenn_cfd as C
OUT, WANT = [], sys.argv[1:]
# the terrain of category II of the Polish annex: vm(z) = 1.0 (z/10)^0.17 vb, Iv = 1/ln(z/0.05) (Table NA.3)
VB = 22.0
site = dict(vm=lambda z: VB * (max(z, 2) / 10) ** .17, iv=lambda z: 1 / math.log(max(z, 2) / .05), z0=0.05)
site["rect"], site["cyl"] = (lambda db: 2.1), (lambda Re, k: 1.2)        # cf,0 of a square (Fig. 7.23) – put into the flow as the drag of the bar
site["qp"] = lambda z: (1 + 7 * site["iv"](z)) * .5 * 1.25 * site["vm"](z) ** 2 / 1000


def box(s, x0, y0, B, D, H):
    q = lambda *P: plate(s, [tuple(map(float, p)) for p in P], .2)
    x1, y1 = x0 + B, y0 + D
    q((x0, y0, 0), (x1, y0, 0), (x1, y0, H), (x0, y0, H)), q((x0, y1, 0), (x1, y1, 0), (x1, y1, H), (x0, y1, H))
    q((x0, y0, 0), (x0, y1, 0), (x0, y1, H), (x0, y0, H)), q((x1, y0, 0), (x1, y1, 0), (x1, y1, H), (x1, y0, H))
    q((x0, y0, H), (x1, y0, H), (x1, y1, H), (x0, y1, H))


def run(s, kind, dirs=(0,), **k):
    return C.study(s, dict(kind=kind, els=list(s["els"]), ground=0.0, closed=True, axis=0.0, dirs=list(dirs), quality="normal", **k), site)


def cube(name, B, D, H, pl, en):
    if WANT and name not in WANT:
        return
    e = Example(name, pl, en).text("data", f"Budynek zamknięty: {B:g} m wzdłuż wiatru, {D:g} m w poprzek, wysokość {H:g} m, dach płaski, teren kategorii II, dokładność „normalne”.".replace("18.5", "18,5"),
        f"A closed building: {B:g} m along the wind, {D:g} m across, height {H:g} m, a flat roof, terrain II, accuracy “normal”.").text("hand",
        "PN-EN 1991-1-4: 7.2.2 (ściany D i E, tablica 7.1) działające jednocześnie, bez współczynnika korelacji z 7.2.2(3); ciśnienie wewnętrzne się znosi.",
        "PN-EN 1991-1-4: 7.2.2 (walls D and E, Table 7.1) acting together, without the correlation factor of 7.2.2(3); the internal pressure cancels out.")
    s = new(1.0)
    box(s, 0, 0, B, D, H)
    r = run(s, "wiatr")
    F = {c["key"]: c["sum"] for c in r["cases"]}
    hd = H / B
    lin = lambda a, b, x0, x1: a + (b - a) * min(max((hd - x0) / (x1 - x0), 0), 1)
    cD, cE = lin(.7, .8, .25, 1), lin(-.3, -.5, .25, 1) if hd < 1 else -.5 - .2 * min((hd - 1) / 4, 1)
    a, b = F["0/0.2"], F["0/-0.3"]
    e.cmp("siła oporu / (qp·A)", "drag / (qp·A)", cD - cE, a[0] / r["qp"] / D / H, "", 0.25)
    e.cmp("siła boczna / opór", "side force / drag", 0, a[1] / a[0], "", 0.08)
    e.cmp("wpływ ciśnienia wewnętrznego na dach / (qp·A)", "internal pressure on the roof / (qp·A)", .5, abs(b[2] - a[2]) / r["qp"] / B / D, "", 0.01)
    e.text("note", "Tolerancja 25 %: norma podaje jedną wartość dla szerokiej grupy budynków, a symulacja – pole ciśnień konkretnej bryły. Norma pozwala zmniejszyć sumę parcia i ssania ścian (0,85 dla h/d ≤ 1), bo ich wartości szczytowe nie występują w tej samej chwili; KAYENN tego zmniejszenia nie stosuje (strona bezpieczna), więc porównano wartości bez niego. Ze zmniejszeniem różnice wyniosłyby +17 % (F1), +27 % (F2) i +17 % (F3). Siła boczna powinna być zerem z symetrii; to, co zostaje, jest rozrzutem średniej ze skończonego czasu (ok. 40 h/U, kilkadziesiąt sekund wiatru). Sprawdzono to na sześcianie z innymi podmuchami (dokładność „szybkie”): opór 1,01–1,18, siła boczna 4–6 % oporu.",
           "The tolerance of 25 %: the code gives one value for a wide group of buildings, the simulation the pressures of the very shape. The code lets the sum of the pressure and the suction of the walls be reduced (0.85 for h/d ≤ 1), as their peaks do not come at the same moment; KAYENN does not reduce it (the safe side), so the values without it are compared. With the reduction the differences would be +17 % (F1), +27 % (F2) and +17 % (F3). The side force should be zero by symmetry; what remains is the scatter of an average over a limited time (about 40 h/U, tens of seconds of wind). It was checked on the cube with other gusts (accuracy “fast”): drag 1.01–1.18, side force 4–6 % of the drag.")
    OUT.append(e)


cube("F1", 12.0, 12.0, 12.0, "Wiatr CFD: budynek sześcienny", "Wind CFD: a cube")
cube("F2", 12.0, 24.0, 6.0, "Wiatr CFD: budynek niski", "Wind CFD: a low building")
cube("F3", 12.0, 12.0, 30.0, "Wiatr CFD: budynek wysoki", "Wind CFD: a tall building")
if not WANT or "F4" in WANT:
    e = Example("F4", "Wiatr CFD: pojedynczy słup", "Wind CFD: a single column").text("data", "Słup 0,3 × 0,3 m, wysokość 6 m, teren kategorii II.", "A column 0.3 × 0.3 m, height 6 m, terrain II."
        ).text("hand", "PN-EN 1991-1-4, 7.6: cf,0 = 2,1 (d/b = 1), ψr = ψλ = 1; siła Σ cf·qp(z)·b.", "PN-EN 1991-1-4, 7.6: cf,0 = 2.1 (d/b = 1), ψr = ψλ = 1; the force Σ cf·qp(z)·b.")
    s = new(1.0)
    i = bar(s, (0, 0, 0), (0, 0, 6), rect(.3, .3))
    r = run(s, "wiatr")
    z = (np.arange(600) + .5) / 100
    e.cmp("opór słupa", "drag of the column", sum(2.1 * site["qp"](x) * .3 * .01 for x in z), r["cases"][0]["sum"][0], "kN", 0.10)
    e.text("note", "cf,0 jest daną symulacji (opór pręta wprowadzany do opływu). Przykład sprawdza, czy opór, który sam spowalnia strumień, oddaje pełną siłę. Nadwyżka jest po stronie bezpiecznej. Sprawdzono, skąd się bierze: bez podmuchów program daje +6 %, a z trzema różnymi zestawami podmuchów od +4 % do +13 % – to rozrzut średniej ze skończonego czasu.",
           "cf,0 is an input of the simulation (the drag of a bar put into the flow). The example checks that a drag slowing down its own stream still gives the whole force. The excess is on the safe side. Its reason was checked: without gusts the program gives +6 %, with three different sets of gusts from +4 % to +13 % – the scatter of an average over a limited time.")
    OUT.append(e)
if not WANT or "F5" in WANT:
    e = Example("F5", "Śnieg CFD: dach przy wyższym budynku", "Snow CFD: a roof beside a taller building").text("data",
        "Dach niższy 12 × 20 m (h = 4 m) przy budynku 10 × 20 m wyższym o 4 m, sk = 0,9 kN/m², wiatr od strony budynku wyższego.",
        "A lower roof 12 × 20 m (h = 4 m) beside a building 10 × 20 m higher by 4 m, sk = 0.9 kN/m², the wind from the side of the taller one.").text("hand",
        "PN-EN 1991-1-3: 5.3.2 (μ₁ = 0,8); 5.3.6: μw = (b₁ + b₂)/2h = 2,75, nie więcej niż γh/sk i 4.", "PN-EN 1991-1-3: 5.3.2 (μ₁ = 0.8); 5.3.6: μw = (b₁ + b₂)/2h = 2.75, not more than γh/sk and 4.")
    s = new(1.0)
    q = lambda *P: plate(s, [tuple(map(float, p)) for p in P], .2)
    q((0, 0, 4), (12, 0, 4), (12, 20, 4), (0, 20, 4)), q((0, 0, 0), (0, 20, 0), (0, 20, 4), (0, 0, 4))
    q((0, 0, 0), (12, 0, 0), (12, 0, 4), (0, 0, 4)), q((0, 20, 0), (12, 20, 0), (12, 20, 4), (0, 20, 4))
    box(s, 12, 0, 10, 20, 8)
    r = run(s, "śnieg", (180,), sk=.9, guard=False)
    e.cmp("bez wiatru: suma / (sk·A)", "without wind: the sum / (sk·A)", .8, -r["cases"][0]["sum"][2] / .9 / 440, "", 0.02)
    e.cmp("największe s/sk zaspy przy uskoku", "largest s/sk of the drift at the step", 2.75, max(float(np.max(c["val"])) for c in r["cases"][1:]) / .9, "", 0.25)
    OUT.append(e)
sys.exit(finish("wind" + ("_" + "_".join(WANT) if WANT else ""), OUT) > 0)
