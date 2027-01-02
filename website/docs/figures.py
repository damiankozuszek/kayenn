"""The drawings of the documentation: inline SVG in the colours of the page (docs.css, classes of .fig). ![caption](svg:name) in the texts; T(pl, en) – both languages."""
import math, html

L = "en"
def T(pl, en): return pl if L == "pl" else en
def num(x, d=None):
    s = f"{x:g}" if d is None else f"{x:.{d}f}"
    return s.replace(".", ",") if L == "pl" else s

class S:
    """A drawing; classes: k – line, a – accent, r – red, m – thin grey, d – dashed; f… – fills."""
    def __init__(s, w, h): s.w, s.h, s.o = w, h, []
    def add(s, x): s.o.append(x); return s
    def line(s, x1, y1, x2, y2, c="k", arrow=""):
        return s.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" class="{c}"/>') if not arrow else s.line(x1, y1, x2, y2, c).tips(x1, y1, x2, y2, c, arrow)
    def tips(s, x1, y1, x2, y2, c, arrow):
        for on, (ax, ay, bx, by) in ((">" in arrow, (x1, y1, x2, y2)), ("<" in arrow, (x2, y2, x1, y1))):
            if on:
                a = math.atan2(by - ay, bx - ax); p = [(bx, by)] + [(bx - 9 * math.cos(a + e), by - 9 * math.sin(a + e)) for e in (.38, -.38)]
                s.poly(p, "f" + c[0])
        return s
    def poly(s, P, c="k", close=True): return s.add(f'<{"polygon" if close else "polyline"} points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in P)}" class="{c}"/>')
    def path(s, P, c="a"): return s.poly(P, c + " n", False)
    def rect(s, x, y, w, h, c="k n"): return s.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" class="{c}"/>')
    def dot(s, x, y, r=4, c="fk"): return s.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" class="{c}"/>')
    def text(s, x, y, t, c="", at="start"):
        t = html.escape(t); import re
        t = re.sub(r"_\{([^}]*)\}|_(\w)", lambda q: f'<tspan class="sub" dy="4">{q[1] or q[2]}</tspan><tspan dy="-4">\u200b</tspan>', t)
        return s.add(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{at}" class="{c}">{t}</text>')
    def dim(s, x1, y1, x2, y2, t, off=-7, side=0):
        s.line(x1, y1, x2, y2, "m", "<>"); return s.text((x1 + x2) / 2 + side, (y1 + y2) / 2 + off, t, "", "middle" if not side else "start" if side > 0 else "end")
    def svg(s, title): return f'<svg class="fig" viewBox="0 0 {s.w} {s.h}" role="img" aria-label="{html.escape(title, True)}">{"".join(s.o)}</svg>'

def chart(w, h, X, Y, xt, yt, curves, x0=64, y0=22, nx=6, ny=5, right=150):
    """Axes and curves [(points, class, name)]; the name stands at the end of the curve."""
    s = S(w, h); W, H = w - x0 - right, h - y0 - 46
    fx = lambda x: x0 + (x - X[0]) / (X[1] - X[0]) * W; fy = lambda y: y0 + H - (y - Y[0]) / (Y[1] - Y[0]) * H
    for i in range(nx + 1):
        v = X[0] + (X[1] - X[0]) * i / nx; s.line(fx(v), y0, fx(v), y0 + H, "g"); s.text(fx(v), y0 + H + 19, num(round(v, 3)), "mu", "middle")
    for i in range(ny + 1):
        v = Y[0] + (Y[1] - Y[0]) * i / ny; s.line(x0, fy(v), x0 + W, fy(v), "g"); s.text(x0 - 8, fy(v) + 5, num(round(v, 3)), "mu", "end")
    s.line(x0, y0 + H, x0 + W, y0 + H).line(x0, y0, x0, y0 + H); s.text(x0 + W / 2, h - 6, xt, "", "middle"); s.text(8, 14, yt)
    last = []
    for P, c, n in curves:
        s.path([(fx(x), fy(y)) for x, y in P], c); ye = fy(P[-1][1]) + 5
        while any(abs(ye - q) < 16 for q in last): ye += 4
        last.append(ye); s.text(fx(P[-1][0]) + 8, ye, n)
    s.fx, s.fy = fx, fy
    return s

def snow_mu():
    m1 = [(0, .8), (30, .8), (60, 0)]; m2 = [(0, .8), (30, 1.6), (60, 1.6)]
    return chart(720, 300, (0, 60), (0, 2), T("kąt połaci α [°]", "slope α [°]"), "μ", [(m1, "a", T("μ₁ – połać", "μ₁ – slope")), (m2, "r", T("μ₂ – kosz", "μ₂ – valley"))], ny=5)

def snow_taller():
    s = S(720, 300); s.line(30, 262, 690, 262); s.poly([(90, 262), (90, 92), (190, 52), (290, 92), (290, 262)], "k ft"); s.poly([(290, 262), (290, 190), (620, 190), (620, 262)], "k ft")
    s.poly([(290, 190), (290, 116), (480, 172), (620, 172), (620, 190)], "a fa"); s.line(480, 172, 480, 214, "m")
    s.dim(290, 208, 480, 208, "l_s = 2h (5–15 m)", 18); s.dim(90, 284, 290, 284, "b₁"); s.dim(290, 284, 620, 284, "b₂"); s.line(290, 92, 672, 92, "d"); s.line(620, 190, 672, 190, "d"); s.dim(660, 92, 660, 190, "h", 5, 10)
    s.text(300, 110, "μ₂ = μ_s + μ_w"); s.text(530, 164, "μ₁ = 0,8" if L == "pl" else "μ₁ = 0.8"); s.line(228, 50, 292, 76, "r", ">"); return s.text(236, 44, T("śnieg zsuwający się, μ_s", "sliding snow, μ_s"))

def snow_shelter():
    s = S(720, 260); s.line(30, 232, 690, 232); s.poly([(60, 232), (60, 90), (270, 90), (270, 232)], "k ft"); s.poly([(270, 232), (270, 190), (650, 190), (650, 232)], "k ft")
    s.poly([(270, 190), (270, 120), (550, 190)], "a fa"); s.poly([(60, 90), (60, 84), (230, 84), (262, 90)], "a fa")
    for y, l in ((30, 170), (48, 150), (66, 120)): s.line(70, y, 70 + l, y, "r", ">")
    s.text(300, 74, T("wiatr zwalnia, śnieg zostaje", "the wind slows down, the snow stays"))
    s.text(74, 120, T("wywiany śnieg", "snow blown off")); s.text(430, 148, "1:4"); return s.text(300, 180, T("zaspa", "drift"))

def wind_ce():
    zz = [1, 2, 3, 4, 5, 7, 10, 14, 20, 30, 40, 50, 60, 80, 100]; C = []
    for n, a, b, z0, c in (("0", 3.0, .17, 1, "m2"), ("I", 2.8, .19, 1, "a"), ("II", 2.3, .24, 2, "k"), ("III", 1.9, .26, 5, "r"), ("IV", 1.5, .29, 10, "d2")):
        C.append(([(a * (max(z, z0) / 10) ** b, z) for z in zz], c, n))
    s = chart(720, 360, (0, 5), (0, 100), T("współczynnik ekspozycji cₑ(z)", "exposure factor cₑ(z)"), "z [m]", [(P, c, "") for P, c, _ in C], nx=5)
    for k, (P, c, n) in enumerate(C): s.line(586, 40 + 24 * k, 616, 40 + 24 * k, c); s.text(624, 45 + 24 * k, T("teren ", "terrain ") + n)
    return s

def wind_zones():
    s = S(720, 330); x, y, w, h = 150, 60, 420, 190; e10, e2, e4 = 19, 95, 47.5
    s.rect(x, y, e10, e4, "k fr2"); s.rect(x, y + h - e4, e10, e4, "k fr2"); s.rect(x, y + e4, e10, h - 2 * e4, "k fr1"); s.rect(x + e10, y, e2 - e10, h, "k fa"); s.rect(x + e2, y, w - e2, h, "k ft")
    for t, a, b in (("F", x + 9.5, y + 29), ("G", x + 9.5, y + h / 2 + 5), ("F", x + 9.5, y + h - 18), ("H", x + 57, y + h / 2 + 5), ("I", x + 257, y + h / 2 + 5)): s.text(a, b, t, "b", "middle")
    s.text(x - 14, y + h / 2 + 5, "D", "b", "end"); s.text(x + w + 14, y + h / 2 + 5, "E", "b"); s.line(x, y - 12, x + w, y - 12, "m")
    for v in (0, 38, 190, w): s.line(x + v, y - 17, x + v, y - 7, "m")
    for t, v in (("A", 19), ("B", 114), ("C", 305)): s.text(x + v, y - 22, t, "b", "middle")
    for k in range(3): s.line(26, y + 45 + 50 * k, 90, y + 45 + 50 * k, "r", ">")
    s.text(26, y + 20, T("wiatr", "wind")); s.line(x, 272, x + e10, 272, "m", "<>"); s.text(x + e10 + 8, 277, "e/10"); s.line(x, 306, x + e2, 306, "m", "<>"); s.text(x + e2 + 8, 311, "e/2")
    s.line(x + w + 50, y, x + w + 50, y + e4, "m", "<>"); s.text(x + w + 58, y + 29, "e/4"); s.text(x + 200, 277, T("A: do e/5, B: do e, C: dalej", "A: to e/5, B: to e, C: beyond"), "mu")
    return s.text(x + 200, 311, T("F–I – dach, A–E – ściany; e = min(b; 2h)", "F–I – roof, A–E – walls; e = min(b; 2h)"), "mu")

def imposed_alpha():
    A = [10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 130, 160, 200]; p0 = .7
    a = [(x, min(1, 5 / 7 * p0 + 10 / x)) for x in A]; return chart(720, 280, (0, 200), (0, 1.2), T("powierzchnia A [m²]", "area A [m²]"), "α_A", [(a, "a", "ψ₀ = " + num(.7))], nx=5, ny=6)

def pattern():
    s = S(720, 214); on = [[lambda i, j: True, T("całość", "all spans")], [lambda i, j: i % 2 == 0, T("co drugi rząd", "every other row")], [lambda i, j: (i + j) % 2 == 0, T("szachownica", "chequerboard")], [lambda i, j: i in (1, 2), T("dwa rzędy przy podporze", "two rows at a support")]]
    for k, (f, t) in enumerate(on):
        for i in range(4):
            for j in range(3): s.rect(16 + 178 * k + 38 * i, 20 + 44 * j, 38, 44, "k " + ("fa" if f(i, j) else "n"))
        s.text(16 + 178 * k + 76, 176, t, "", "middle")
    s.rect(250, 194, 16, 12, "k fa"); return s.text(274, 205, T("przęsło obciążone", "loaded span"))

def mesh_conform():
    s = S(720, 290); P = lambda u, v: (70 + 62 * u + 30 * v, 200 - 30 * v + 0 * u); Q = lambda u, w: (70 + 62 * u + 60, 140 + 26 * w)
    s.poly([P(0, 0), P(7, 0), P(7, 4), P(0, 4)], "m ft")
    for i in range(8): s.line(*P(i, 0), *P(i, 4), "m")
    for j in range(5): s.line(*P(0, j), *P(7, j), "m")
    s.poly([Q(0, 0), Q(7, 0), Q(7, 4), Q(0, 4)], "a fa")
    for i in range(8): s.line(*Q(i, 0), *Q(i, 4), "a1")
    for j in range(1, 4): s.line(*Q(0, j), *Q(7, j), "a1")
    for i in range(8): s.dot(*P(i, 2))
    s.line(*P(3, 4), P(3, 4)[0], 20, "r w"); s.dot(*P(3, 4), 5, "fr"); s.text(P(3, 4)[0] + 10, 36, T("słup", "column")); s.text(590, 76, T("strop", "slab")); s.text(574, 236, T("ściana", "wall"))
    s.dot(80, 272); return s.text(92, 277, T("węzły wspólne dla stropu i ściany", "nodes shared by the slab and the wall"))

def elements():
    s = S(720, 230); N = lambda P, r=4.5: [s.dot(x, y, r, "fa2") for x, y in P]
    s.line(30, 130, 160, 70, "k w"); N([(30, 130), (160, 70)]); s.line(160, 70, 196, 53, "r", ">"); s.line(160, 70, 160, 30, "r", ">"); s.line(160, 70, 190, 92, "r", ">")
    q = [(230, 130), (330, 150), (360, 70), (250, 50)]; s.poly(q, "k ft"); N(q); t = [(410, 140), (520, 130), (450, 50)]; s.poly(t, "k ft"); N(t)
    a, b, c, d = (560, 130), (650, 160), (700, 100), (620, 36); s.poly([a, b, d], "k ft"); s.poly([b, c, d], "k ft"); s.line(*a, *c, "d"); mid = lambda u, v: ((u[0] + v[0]) / 2, (u[1] + v[1]) / 2)
    N([a, b, c, d]); N([mid(*e) for e in ((a, b), (b, c), (a, c), (a, d), (b, d), (c, d))], 3)
    for x, t1, t2 in ((95, T("pręt", "bar"), T("2 węzły", "2 nodes")), (295, T("płyta", "plate"), "MITC4"), (462, T("płyta", "plate"), "DKT"), (632, T("bryła", "solid"), "TET10")): s.text(x, 196, t1, "b", "middle"); s.text(x, 216, t2, "mu", "middle")
    return s

def tied():
    s = S(720, 300); x0, w, n = 60, 600, 10; f = lambda u: 4 * u * (1 - u); V = lambda u: 1 - 2 * u
    s.text(x0, 22, T("siły z węzłów siatki: wykres ze skokami", "forces at the nodes of the mesh: a diagram with jumps")); y = 90; P = []
    for i in range(n): v = V((i + .5) / n); P += [(x0 + w * i / n, y - 48 * v), (x0 + w * (i + 1) / n, y - 48 * v)]
    s.poly([(x0, y)] + P + [(x0 + w, y)], "r fr1"); s.line(x0, y, x0 + w, y)
    s.text(x0, 172, T("to samo obciążenie rozłożone na długości: wykres ciągły", "the same load spread along the bar: a continuous diagram")); y = 234
    s.poly([(x0, y), (x0, y - 48), (x0 + w, y + 48), (x0 + w, y)], "a fa"); s.line(x0, y, x0 + w, y)
    for i in range(n + 1): s.dot(x0 + w * i / n, 90, 3); s.dot(x0 + w * i / n, 234, 3)
    return s

def signs():
    s = S(720, 250); f = lambda x, a=1: 120 + a * 46 * (1 - ((x - 190) / 150) ** 2)
    X = [40 + 10 * i for i in range(31)]; s.poly([(x, f(x, .55) - 15) for x in X] + [(x, f(x, .55) + 15) for x in reversed(X)], "k ft"); s.path([(x, f(x, .55) + 8) for x in X], "r w")
    for x in (40, 340): s.poly([(x, 136), (x - 11, 156), (x + 11, 156)], "k n")
    s.line(190, 50, 190, 112, "a", ">"); s.text(200, 62, T("obciążenie", "load")); s.text(190, 196, T("rozciągany dół: moment dodatni", "tension at the bottom: positive moment"), "", "middle")
    x0 = 420; s.line(x0, 70, x0 + 270, 70); s.poly([(x0 + 270 * i / 20, 70 + 80 * 4 * (i / 20) * (1 - i / 20)) for i in range(21)], "r fr1"); return s.text(x0 + 135, 196, T("wykres leży po stronie rozciąganej", "the diagram lies on the stretched side"), "", "middle")

def newton():
    s = S(720, 320); x0, y0 = 70, 270; g = lambda u: 215 * (1 - math.exp(-u / 130)); d = lambda u: 215 / 130 * math.exp(-u / 130); s.line(x0, y0, 640, y0, "k", ">"); s.line(x0, y0, x0, 20, "k", ">"); s.text(648, y0 + 5, "u"); s.text(x0 + 10, 26, "λF₀")
    s.path([(x0 + 5 * i, y0 - g(5 * i)) for i in range(105)], "a w"); F = 190; s.line(x0, y0 - F, 620, y0 - F, "d"); s.text(x0 + 14, y0 - F - 10, T("zadane obciążenie", "the given load")); u = 0
    for k in range(4):
        v = u + (F - g(u)) / d(u); s.line(x0 + u, y0 - g(u), x0 + v, y0 - F, "r"); s.line(x0 + v, y0 - F, x0 + v, y0 - g(v), "m"); s.dot(x0 + v, y0 - g(v), 4, "fr"); s.line(x0 + v, y0, x0 + v, y0 + 5, "k") if k < 3 else None
        if k < 3: s.text(x0 + v, y0 + 22, "u" + "₁₂₃"[k], "", "middle")
        u = v
    return s.text(390, 150, T("czerwone: styczna sztywność", "red: the tangent stiffness"))

def mises():
    s = S(720, 260); x0, y0 = 70, 215; s.line(x0, y0, 420, y0, "k", ">"); s.line(x0, y0, x0, 20, "k", ">"); s.text(428, y0 + 5, "ε"); s.text(x0 + 10, 26, "σ"); s.path([(x0, y0), (x0 + 70, 90), (400, 62)], "a w"); s.line(x0, 90, x0 + 70, 90, "d"); s.text(x0 - 10, 95, "f_y", "", "end"); s.text(300, 56, "H"); s.text(130, 160, "E"); s.line(300, 70.5, 219, 215, "r"); s.text(270, 160, T("odciążenie", "unloading")); s.dim(x0, 236, 219, 236, "ε_p", 18)
    for i in range(8): s.rect(490, 50 + 20 * i, 180, 20, "k " + ("fr2" if i in (0, 7) else "fr1" if i in (1, 6) else "ft"))
    return s.text(580, 236, T("płyta: 8 warstw", "a plate: 8 layers"), "", "middle")

def mohr():
    s = S(720, 290); x0, y0 = 90, 245; s.line(30, y0, 680, y0, "k", ">"); s.line(x0, y0, x0, 20, "k", ">"); s.text(688, y0 + 5, "σ"); s.text(x0 + 10, 26, "τ"); c, t = 45, math.tan(math.radians(20)); s.line(x0, y0 - c, 580, y0 - c - t * (580 - x0), "r w")
    s.text(x0 - 10, y0 - c + 5, "c", "", "end"); s.line(x0, y0 - c, x0 + 190, y0 - c, "d"); s.text(x0 + 130, y0 - c - 14, "φ")
    for m, full in ((330, True), (470, False)):
        r = (c + t * (m - x0)) * math.cos(math.radians(20)) * (1 if full else .6); s.path([(m - r * math.cos(math.pi * i / 40), y0 - r * math.sin(math.pi * i / 40)) for i in range(41)], "a w" if full else "m2")
        if full: s.dot(m - r * math.sin(math.radians(20)), y0 - r * math.cos(math.radians(20)), 5, "fr")
    s.text(226, 272, T("koło styczne: grunt się uplastycznia", "a touching circle: the soil yields")); return s.text(470, 225, T("bezpiecznie", "safe"), "", "middle")

def crack_order():
    s = S(720, 230); s.rect(50, 50, 620, 90, "k ft"); s.line(50, 126, 670, 126, "r w")
    for x in (60, 660): s.poly([(x, 140), (x - 10, 160), (x + 10, 160)], "k n")
    for x in (270, 450): s.line(x, 16, x, 48, "a", ">")
    for k, (x, h) in enumerate(((360, 62), (290, 56), (430, 56), (222, 42), (498, 42))): s.path([(x, 140), (x + 3, 140 - h * .4), (x - 2, 140 - h * .7), (x + 1, 140 - h)], "k w"); s.text(x, 166, str(k + 1), "b", "middle")
    s.line(324, 186, 396, 186, "m", "<>"); return s.text(360, 210, T("obok rysy beton jest odciążony", "beside a crack the concrete is relieved"), "", "middle")

def contact():
    s = S(720, 240); s.rect(60, 120, 260, 80, "k ft"); s.poly([(110, 116), (270, 98), (262, 38), (102, 56)], "k fa"); s.line(186, 2, 186, 42, "a", ">"); s.text(284, 112, T("szczelina", "gap"))
    for i in range(4): s.line(112 + 14 * i, 158 - 8 * i, 112 + 14 * i, 124, "r", ">") if i < 3 else None
    s.text(64, 190, T("docisk p", "pressure p")); x0, y0 = 430, 190; s.line(x0, y0, 680, y0, "k", ">"); s.line(x0, y0, x0, 20, "k", ">"); s.text(686, y0 + 5, "p"); s.text(x0 + 8, 26, "|τ|"); s.poly([(x0, y0), (660, 60), (660, y0)], "a fa"); s.text(560, 82, "μp", "", "middle"); return s.text(590, 160, T("trzyma", "sticks"), "", "middle").text(480, 76, T("ślizga się", "slides"), "", "middle")

def bond():
    s = S(720, 270); x0, y0 = 80, 220; s.line(x0, y0, 660, y0, "k", ">"); s.line(x0, y0, x0, 20, "k", ">"); s.text(668, y0 + 5, "s"); s.text(x0 + 10, 26, "τ"); a, b, c = 110, 220, 420
    s.path([(x0 + a * i / 30, y0 - 150 * (i / 30) ** .4) for i in range(31)] + [(x0 + b, 70), (x0 + c, 160), (640, 160)], "a w")
    for x, t in ((a, "s₁"), (b, "s₂"), (c, "s₃")): s.line(x0 + x, y0, x0 + x, 70 if x < c else 160, "d"); s.text(x0 + x, y0 + 20, t, "", "middle")
    s.line(x0, 70, x0 + a, 70, "d"); s.text(x0 - 8, 75, "τ_{max}", "", "end"); s.text(x0 - 8, 165, "τ_f", "", "end"); s.line(x0, 160, x0 + c, 160, "d"); return s.text(x0 + c + 20, 150, T("tarcie", "friction"))

def corot():
    s = S(720, 270); s.line(70, 215, 300, 215, "k w"); s.dot(70, 215); s.dot(300, 215); s.text(150, 240, T("położenie początkowe", "the initial position")); a = math.radians(-38); P = lambda t, e=0: (340 + 230 * t * math.cos(a) - e * math.sin(a), 200 + 230 * t * math.sin(a) + e * math.cos(a))
    s.line(*P(0), *P(1), "d"); s.path([P(i / 20, 16 * math.sin(math.pi * i / 20)) for i in range(21)], "a w"); s.dot(*P(0)); s.dot(*P(1)); s.line(*P(0), *P(.3), "r", ">"); q = P(0, -62); s.line(*P(0), *q, "r", ">"); s.text(P(.3)[0] + 4, P(.3)[1] - 12, "x′"); s.text(q[0] - 8, q[1] - 6, "z′", "", "end")
    s.text(P(.55)[0] + 30, P(.55)[1] + 36, T("małe odkształcenia", "small strains")); s.text(P(.55)[0] + 30, P(.55)[1] + 56, T("w osiach elementu", "in the axes of the element")); return s

def stages():
    s = S(720, 200); D = lambda x, x0, k: k * ((x - x0) / 150) ** 2
    for c, t in ((20, T("etap 1", "stage 1")), (260, T("etap 2: ugięty wspornik", "stage 2: the deflected part")), (490, T("etap 3: nowy odcinek", "stage 3: a new segment"))):
        k = 0 if c == 20 else 22; s.rect(c, 50, 14, 110, "k ft"); x0 = c + 14; s.path([(x0 + 6 * i, 70 + D(x0 + 6 * i, x0, k)) for i in range(21)], "k w"); s.text(c, 188, t); s.line(x0, 70, x0 + (120 if c < 490 else 200), 70, "d")
        if c == 490: x1, y1 = x0 + 120, 70 + D(x0 + 120, x0, k); sl = 2 * k * 120 / 150 ** 2; s.line(x1, y1, x1 + 76, y1 + 76 * sl, "r w"); s.dot(x1, y1); s.text(x1 - 30, y1 + 48, T("stycznie", "tangent"))
        if c == 260: s.line(x0 + 120, 34, x0 + 120, 78, "a", ">")
    return s

def lcr():
    s = S(720, 300); H = 200; yb = 250
    for c, t, f, top, bot in ((90, "L_{cr} = L", lambda u: math.sin(math.pi * u), 0, 0), (290, "L_{cr} ≈ 0,7 L", lambda u: 1.32 * (math.sin(4.4934 * u) - 4.4934 * math.cos(4.4934) * u) / 1.72 if 0 else 1.1 * (1 - math.cos(2 * math.pi * u)) * (1 - .35 * u) / 2, 0, 0), (480, "L_{cr} = 2L", lambda u: 1.6 * (1 - math.cos(math.pi * u / 2)), 0, 0)):
        t = t if L == "pl" else t.replace(",", "."); s.line(c, yb, c, yb - H, "d"); s.path([(c + 36 * f(i / 30), yb - H * i / 30) for i in range(31)], "a w"); ex = c + 36 * f(1); s.line(ex, yb - H - 42, ex, yb - H - 6, "r", ">"); s.text(c + 20, 290, t, "", "middle")
        if c == 90: s.dot(c, yb, 5); s.dot(c, yb - H, 5)
        elif c == 290: s.rect(c - 22, yb, 44, 8, "k ft"); s.dot(ex, yb - H, 5)
        else: s.rect(c - 22, yb, 44, 8, "k ft"); s.dim(c, yb - H - 54 + 40, ex, yb - H - 14, "", 0) if 0 else None
    return s.text(580, 120, T("węzły", "joints")).text(580, 140, T("przesuwne", "that sway"))

def bishop():
    s = S(720, 320); cx, cy, R = 330, 20, 235; g = lambda x: 250 if x < 210 else 250 - (x - 210) * .62 if x < 440 else 107.4; arc = lambda x: cy + math.sqrt(R * R - (x - cx) ** 2)
    s.poly([(40, 250), (210, 250), (440, 107.4), (690, 107.4), (690, 300), (40, 300)], "k ft"); xs = [x for x in range(150, 566) if arc(x) >= g(x) and abs(x - cx) < R]; a, b = xs[0], xs[-1]
    s.poly([(x, g(x)) for x in range(a, b + 1, 4)] + [(x, arc(x)) for x in range(b, a - 1, -4)], "a fa"); n = 9
    for i in range(1, n): x = a + (b - a) * i / n; s.line(x, g(x), x, arc(x), "a1")
    i = 6; x1, x2 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n; s.poly([(x1, g(x1)), (x2, g(x2)), (x2, arc(x2)), (x1, arc(x1))], "r fr1"); xm = (x1 + x2) / 2; s.line(xm, (g(xm) + arc(xm)) / 2 - 20, xm, arc(xm) - 8, "r", ">"); s.text(xm + 10, arc(xm) - 52, "W"); s.dot(cx, cy, 4); s.line(cx, cy, xm, arc(xm), "d"); s.line(cx, cy, cx, arc(cx), "d"); s.text(cx + 14, cy + 76, "α"); s.dim(x1, 90, x2, 90, "b"); return s.text(84, 285, T("jeden pasek przekroju", "one slice of the section")).line(246, 281, x1 + 4, arc(x1) + 6, "m")

def cfd():
    s = S(720, 310); s.line(30, 280, 690, 280)
    for x0, x1, y0, d, c in ((40, 680, 20, 40, "g"), (190, 560, 80, 20, "g"), (270, 470, 130, 10, "g")):
        x = x0
        if c == "g": s.rect(x0, y0, x1 - x0, 280 - y0, "m n")
        while x <= x1: s.line(x, y0, x, 280, "g"); x += d
        y = 280
        while y >= y0: s.line(x0, y, x1, y, "g"); y -= d
    s.rect(330, 170, 80, 110, "k ft")
    for z in (20, 60, 110, 170, 230): l = 90 * (z / 230) ** .2 + 6 * math.sin(z); s.line(48, 280 - z, 48 + l, 280 - z, "r", ">")
    for y, k in ((158, 30), (146, 20)): s.path([(300, y + 30), (330, y), (380, y - 12), (430, y - 4), (480, y + 14)], "a")
    s.text(48, 40, T("porywisty wiatr", "gusty wind")); return s.text(478, 126, T("komórki coraz drobniejsze", "cells finer and finer")).text(478, 146, T("przy budynku", "near the building"))

def layers():
    s = S(720, 230); x, w = 60, 300; s.rect(x, 50, w, 36, "k fa"); s.rect(x, 86, w, 48, "k ft"); s.rect(x, 134, w, 36, "k fa")
    for y in (66, 152): s.line(x, y, x + w, y, "r w"); [s.dot(x + 20 + 40 * i, y + 8, 4.5, "fr") for i in range(7)]
    s.line(440, 68, 560, 68, "a", "<"); s.line(440, 152, 560, 152, "r", ">"); s.text(572, 73, T("ściskanie", "compression")); s.text(572, 157, T("rozciąganie", "tension")); s.text(390, 114, "m_x"); s.line(420, 68, 420, 152, "m", "<>")
    s.text(x, 36, T("warstwa górna: beton i pręty w dwóch kierunkach", "upper layer: concrete and bars in two directions")); return s.text(x, 196, T("warstwa dolna", "lower layer"))

def zeta():
    s = S(720, 280); x0, y0 = 70, 230; s.line(x0, y0, 620, y0, "k", ">"); s.line(x0, y0, x0, 20, "k", ">"); s.text(626, y0 + 5, T("krzywizna", "curvature")); s.text(x0 + 10, 26, "M"); k1, k2, Mr = .36, 2.3, 70
    s.line(x0, y0, x0 + 190 * k1, y0 - 190, "m2"); s.line(x0, y0, x0 + 200 * k2, y0 - 200, "m2"); P = [(x0, y0), (x0 + Mr * k1, y0 - Mr)]
    for M in range(Mr, 201, 5): z = 1 - .5 * (Mr / M) ** 2; P.append((x0 + M * (z * k2 + (1 - z) * k1), y0 - M))
    s.path(P, "a w"); s.line(x0, y0 - Mr, x0 + Mr * k1, y0 - Mr, "d"); s.text(x0 - 8, y0 - Mr + 5, "M_{cr}", "", "end"); s.text(x0 + 76, 50, T("bez rys", "uncracked")); s.text(330, 190, T("z rysą, bez betonu rozciąganego", "cracked, no concrete in tension")); return s.text(250, 62, T("przyjęte: pomiędzy", "adopted: in between"))

def punching():
    s = S(720, 330); cx, cy, a, d = 210, 165, 30, 46; r = 2 * d
    s.rect(20, 14, 380, 302, "m ft"); import math as M
    def off(r, n=10):
        P = []
        for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)): P += [(cx + sx * a + r * M.cos(M.radians(a0 + 90 * i / n)), cy + sy * a + r * M.sin(M.radians(a0 + 90 * i / n))) for i in range(n + 1)]
        return P
    s.poly(off(r), "r w n"); s.rect(cx - a, cy - a, 2 * a, 2 * a, "k fk2")
    for q in range(12):
        t = 2 * M.pi * q / 12; u, v = M.cos(t), M.sin(t); m = a / max(abs(u), abs(v))
        for k in range(3): rr = m + d * (.4 + .6 * k); s.dot(cx + rr * u, cy + rr * v, 3.6, "fa2")
    s.dim(cx + a, cy, cx + a + r, cy, "2d"); s.text(cx, cy - a - r - 8, "u₁", "b", "middle"); s.text(440, 60, T("obwód kontrolny u₁", "control perimeter u₁")); s.line(420, 55, 436, 55, "r w"); s.dot(428, 85, 4, "fa2"); s.text(440, 90, T("trzpienie lub strzemiona", "studs or stirrups"))
    y = 210; s.rect(440, y, 250, 26, "k ft"); s.rect(540, y + 26, 46, 70, "k ft"); s.line(540, y + 26, 486, y, "r w"); s.line(586, y + 26, 640, y, "r w"); return s.text(440, y - 12, T("stożek przebicia", "the cone of punching"))

def truss():
    s = S(720, 240); s.rect(40, 40, 640, 120, "k ft"); s.line(40, 146, 680, 146, "r w"); s.line(40, 54, 680, 54, "k w")
    for i in range(9): x = 90 + 66 * i; s.line(x, 54, x, 146, "a w"); s.line(x, 146, x + 132, 54, "d2") if x + 132 < 690 else None
    s.text(122, 138, "θ"); s.dim(222, 184, 288, 184, "s", 20); s.text(60, 222, T("niebieskie: strzemiona rozciągane, przerywane: ściskane krzyżulce betonowe", "blue: stirrups in tension, dashed: concrete struts in compression")); s.poly([(60, 160), (50, 178), (70, 178)], "k n"); return s

def column2():
    s = S(720, 290); x, yb, H = 150, 250, 190; s.line(x, yb, x, yb - H, "d"); s.path([(x + 54 * math.sin(math.pi * i / 30), yb - H * i / 30) for i in range(31)], "a w"); s.line(x, 20, x, 54, "r", ">"); s.text(x + 10, 34, "N_{Ed}"); s.dot(x, yb, 5); s.dot(x, yb - H, 5); s.line(x, 155, x + 54, 155, "m", "<>"); s.text(x + 64, 160, "e_i + e₂"); s.dim(70, 60, 70, 250, "l₀", 5, -12)
    b = 330
    for k, (w, c, t) in enumerate(((90, "k ft", T("M₀ – z modelu", "M₀ – from the model")), (26, "k fr1", T("N·e_i – imperfekcja", "N·e_i – imperfection")), (52, "r fr2", T("N·e₂ – drugi rząd", "N·e₂ – second order")))): s.rect(b, 110, w * 1.4, 46, c); s.line(b + w * .7, 156, b + w * .7, 186 + 24 * k, "m"); s.text(b + w * .7 + 6, 192 + 24 * k, t); b += w * 1.4
    return s.text(330, 96, "M_{Ed}", "b")

def chi():
    C = []
    for n, a, c in (("a₀", .13, "m2"), ("a", .21, "a"), ("b", .34, "k"), ("c", .49, "r"), ("d", .76, "d2")):
        P = []
        for i in range(0, 61): l = i / 20; f = .5 * (1 + a * (l - .2) + l * l); P.append((l, 1 if l <= .2 else min(1, 1 / (f + math.sqrt(f * f - l * l)))))
        C.append((P, c, n))
    s = chart(720, 320, (0, 3), (0, 1), T("smukłość względna λ̄", "relative slenderness λ̄"), "χ", [(P, c, "") for P, c, _ in C])
    for k, (P, c, n) in enumerate(C): s.line(600, 40 + 24 * k, 630, 40 + 24 * k, c); s.text(640, 45 + 24 * k, n)
    return s

def charring():
    s = S(720, 270); s.rect(150, 30, 150, 200, "k fr2"); s.rect(172, 30, 106, 178, "d fb"); s.rect(172, 30, 106, 178, "d ft"); s.rect(180, 30, 90, 170, "k fb"); s.rect(180, 30, 90, 170, "k fa"); s.rect(130, 14, 190, 16, "k ft"); s.text(330, 27, T("strop chroni górę", "the deck protects the top"))
    for x, y, u, v in ((96, 80, 44, 0), (96, 170, 44, 0), (354, 80, -44, 0), (354, 170, -44, 0), (190, 264, 0, -26), (262, 264, 0, -26)): s.line(x, y, x + u, y + v, "r", ">")
    for y, c, t in ((90, "k fr2", T("zwęglone: β_n·t", "charred: β_n·t")), (122, "k ft", T("bez wytrzymałości: do 7 mm", "without strength: up to 7 mm")), (154, "k fa", T("przekrój, który zostaje", "the section that is left"))): s.rect(420, y - 13, 22, 16, c); s.text(452, y, t)
    return s

FIGS = {k.replace("_", "-"): f for k, f in list(globals().items()) if callable(f) and getattr(f, "__code__", None) and f.__code__.co_argcount == 0}

def figure(name, lang, title):
    global L
    L = lang
    return FIGS[name]().svg(title)

if __name__ == "__main__":                      # a sheet of all the drawings: figures.py out.html
    import sys
    css = open("website/site/docs/docs.css", encoding="utf8").read()
    open(sys.argv[1], "w", encoding="utf8").write(f"<meta charset=utf8><style>{css} body{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;padding:10px}}</style>" + "".join(f"<div>{k}{figure(k, sys.argv[2] if len(sys.argv) > 2 else 'pl', k)}</div>" for k in FIGS))
