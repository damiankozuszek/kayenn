"""KAYENN – materials, soils and steel profiles of the calculation module (no Qt).

One text file holds the database of the whole program (`kayenn_materials_pl.txt` and the copies of the user): an item
that can also be used in the calculations has a marker at the end of its line:

    beton C30/37 ; 25,0 ; kN/m³ ; PN-EN 1992-1-1, … ; MES | rodzina: Beton | nazwa: C30/37 | E: 33000 | v: 0,2 | ft: 2,9
    Ps – piasek średni ; 16,7 ; kN/m³ ; PN-81/B-03020 ; MES | rodzina: Grunty | symbol: Ps | ID: 0,50
    IPE 200 ; 0,2197 ; kN/m ; W. Bogucki, … ; MES | profil: I | h: 200 | b: 100 | tw: 5,6 | tf: 8,5 | r: 12

materials – rodzina (the family), nazwa (the name in the lists; empty – the name of the item), E [MPa], v (ν), ft
[MPa] (tensile strength), fy [MPa], opis (a note); the unit weight γ is the value of the item (the upper limit of a
range). Soils – symbol and the default parameters (see `soil_params`). Profiles – the shape and its dimensions [mm].
"""
import math

import numpy as np

MARK = "MES |"
OWN = "Własny"                                        # the last family of the list: parameters typed by hand
SOILS = "Grunty"
FAMILY_ORDER = ("Beton", "Stal", "Drewno", "Mur", "Aluminium", SOILS)
MARK_KEYS = ("rodzina", "nazwa", "profil", "symbol", "met", "ID", "IL", "kons", "wilg", "woda", "M0", "M", "E", "v",
             "ft", "fy", "gamma", "phi", "c", "psi", "gsat", "bezodp", "cu", "opis")


class MatError(ValueError):
    pass


def num(s, default=None):
    """A number written with a comma or a point."""
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        return float(s)
    try:
        v = float(str(s).strip().replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        return default
    return v if math.isfinite(v) else default


def fmt(v):
    """A number for the marker: the decimal comma, no needless zeros."""
    return f"{float(v):.7g}".replace(".", ",")


def split_mark(src):
    """The source field of a database line → (the source, the marker without „MES |” or „”)."""
    i = src.rfind(MARK)
    if i < 0 or src[:i].strip() and not src[:i].rstrip().endswith(";"):
        return src.strip(), ""
    return src[:i].rstrip().rstrip(";").strip(), src[i + len(MARK):].strip()


def parse_mark(s):
    """„rodzina: Beton | E: 33000” → dict."""
    out = {}
    for part in str(s or "").split("|"):
        k, sep, v = part.partition(":")
        if sep and k.strip() and v.strip():
            out[k.strip()] = v.strip()
    return out


def make_mark(d):
    clean = lambda t: str(t).replace(";", ",").replace("|", "/").replace("\n", " ").strip()
    return " | ".join(f"{k}: {fmt(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else clean(v)}"
                      for k, v in d.items() if v not in (None, ""))


def upper(value):
    """The value of an item: a number or the upper limit of „od … do …”."""
    s = str(value).lower()
    if "do" in s:
        s = s.split("do")[-1]
    return num(s.replace("od", ""))


def read_items(path):
    """The marked items of a database file: [dict(name, value, unit, cat, mes=dict)]."""
    out, cat = [], ""
    with open(path, encoding="utf-8-sig") as f:
        for ln in f:
            ln = ln.strip()
            if ln.startswith("[") and ln.endswith("]"):
                cat = ln[1:-1].strip()
            elif ln and not ln.startswith("#") and MARK in ln:
                p = [x.strip() for x in ln.split(";")]
                if len(p) >= 4:
                    out.append(dict(name=p[0], value=p[1], unit=p[2], cat=cat,
                                    mes=parse_mark(split_mark(";".join(p[3:]))[1])))
    return out


class Library:
    """Materials by families, soils and profiles of the database files (the first file wins for the same name)."""

    def __init__(self, paths):
        self.families = {}                              # family → {name: dict(E, nu, gamma, ft, fy, opis)} [kPa, kN/m³]
        self.soils = {}                                 # name → dict(sym, the default parameters)
        self.profiles = {}                              # group → {name: dict(ksztalt, dims [mm], m)}
        for path in paths:
            try:
                items = read_items(path)
            except (OSError, UnicodeDecodeError):
                continue
            for it in items:
                self._add(it)
        fams = [f for f in FAMILY_ORDER if f in self.families or f == SOILS and self.soils]
        self.family_names = fams + sorted(f for f in self.families if f not in fams)

    def _add(self, it):
        m = it["mes"]
        if m.get("profil"):
            dims = {k: num(v) for k, v in m.items() if k != "profil" and num(v) is not None}
            g = it["cat"].split(" / ")
            g = f"{g[-1]} (gięte na zimno)" if "na zimno" in g[0] and "na zimno" not in g[-1] else g[-1]
            self.profiles.setdefault(g, {}).setdefault(it["name"], dict(ksztalt=m["profil"], **dims))
            return
        fam = m.get("rodzina")
        if not fam or fam == OWN:
            return
        name = m.get("nazwa") or it["name"]
        if fam == SOILS and m.get("symbol") in SOIL_TYPES:
            d = {k: (num(v) if k in ("ID", "IL", "M0", "M", "E", "v", "gamma", "ft", "phi", "c", "psi", "gsat", "cu") else v) for k, v in m.items()
                 if k not in ("rodzina", "nazwa", "symbol")}
            for k in ("woda", "bezodp"):
                d[k] = str(m.get(k, "")).lower() in ("tak", "1", "true")
            self.soils.setdefault(name, dict(sym=m["symbol"], **d))
            return
        E, nu, g = num(m.get("E")), num(m.get("v")), upper(it["value"])
        if E is None or E <= 0 or nu is None or not -1 < nu < 0.5:
            return
        self.families.setdefault(fam, {}).setdefault(name, dict(
            E=E * 1000.0, nu=nu, gamma=g or 0.0, ft=num(m.get("ft")), fy=num(m.get("fy")), opis=m.get("opis", "")))

    def names(self, family):
        return list(self.families.get(family, {})) + (list(self.soils) if family == SOILS else [])

    def find(self, name, family=None):
        """(family, dict) of a material or a soil; (None, None) – not in the database."""
        for f in ([family] if family else self.family_names):
            if name in self.families.get(f, {}):
                return f, self.families[f][name]
            if f == SOILS and name in self.soils:
                return f, self.soils[name]
        return None, None

    def profile(self, name):
        for g, d in self.profiles.items():
            if name in d:
                return g, d[name]
        return None, None


# ----------------------------------------------------------------------------------------------------------------
# soils – PN-81/B-03020 (method B: the correlations with ID / IL)
# ----------------------------------------------------------------------------------------------------------------

# symbol → (name, kind, row of the curves / of Table 2); kind: „n” – non-cohesive (ID), „s” – cohesive (IL), „o” –
# other soils (organic, fills, rock): the standard has no correlation – the moduli from tests
SOIL_TYPES = {
    "Ż": ("żwir", "n", 0), "Po": ("pospółka", "n", 0), "Pr": ("piasek gruboziarnisty", "n", 1),
    "Ps": ("piasek średnioziarnisty", "n", 1), "Pd": ("piasek drobnoziarnisty", "n", 2),
    "Pπ": ("piasek pylasty", "n", 2),
    "Żg": ("żwir gliniasty", "s", 0), "Pog": ("pospółka gliniasta", "s", 0), "Pg": ("piasek gliniasty", "s", 1),
    "Πp": ("pył piaszczysty", "s", 2), "Π": ("pył", "s", 3), "Gp": ("glina piaszczysta", "s", 4),
    "G": ("glina", "s", 5), "Gπ": ("glina pylasta", "s", 6), "Gpz": ("glina piaszczysta zwięzła", "s", 7),
    "Gz": ("glina zwięzła", "s", 8), "Gπz": ("glina pylasta zwięzła", "s", 9), "Ip": ("ił piaszczysty", "s", 10),
    "I": ("ił", "s", 11), "Iπ": ("ił pylasty", "s", 12),
    "nB": ("nasyp budowlany", "o", 0), "nN": ("nasyp niekontrolowany", "o", 0), "Gb": ("gleba", "o", 0),
    "Ph": ("grunt próchniczny", "o", 0), "Nm": ("namuł", "o", 0), "T": ("torf", "o", 0), "Gy": ("gytia", "o", 0),
    "Kr": ("kreda", "o", 0), "Sk": ("skała", "o", 0),
}
SOIL_METHODS = ("stan", "M0", "M", "E")               # from ID / IL, from the oedometer, the modulus given
SOIL_MOIST = ("mało wilgotny", "wilgotny", "nawodniony")
# Table 1: the density [t/m³] of non-cohesive soils – rows: gravels, coarse and medium sands, fine and silty sands;
# columns: the moisture; in each – dense, medium dense, loose
_RHO_N = (((1.85, 1.75, 1.70), (2.00, 1.90, 1.85), (2.10, 2.05, 2.00)),
          ((1.80, 1.70, 1.65), (1.90, 1.85, 1.80), (2.05, 2.00, 1.95)),
          ((1.70, 1.65, 1.60), (1.85, 1.75, 1.70), (2.00, 1.90, 1.85)))
# Table 2: the density of cohesive soils at the natural moisture: IL < 0, 0–0.25, 0.25–0.50, 0.50–1.0
_RHO_S = ((2.25, 2.20, 2.10, 2.05), (2.20, 2.15, 2.10, 2.05), (2.15, 2.10, 2.05, 2.00), (2.10, 2.05, 2.00, 1.95),
          (2.25, 2.20, 2.10, 2.00), (2.20, 2.15, 2.05, 1.95), (2.15, 2.10, 2.00, 1.90), (2.25, 2.15, 2.05, 1.95),
          (2.20, 2.10, 2.00, 1.90), (2.15, 2.00, 1.90, 1.80), (2.20, 2.10, 1.95, 1.80), (2.15, 2.00, 1.85, 1.75),
          (2.05, 1.90, 1.80, 1.70))
# Tables 1, 2: the natural moisture wn [%] – the rows and columns as above – and the density of the solid particles [t/m³]
_WN_N = (((3, 4, 5), (10, 12, 15), (14, 18, 23)), ((4, 5, 6), (12, 14, 16), (18, 22, 25)),
         ((5, 6, 7), (14, 16, 19), (22, 24, 28)))
_WN_S = ((6, 9, 15, 18), (10, 13, 16, 19), (14, 18, 20, 22), (18, 22, 24, 26), (9, 12, 17, 24), (13, 16, 21, 27),
         (17, 20, 25, 32), (11, 14, 20, 30), (15, 18, 24, 35), (18, 22, 28, 42), (14, 18, 25, 40), (19, 27, 34, 50),
         (25, 33, 42, 50))
_RHOS_N = 2.65
_RHOS_S = (2.65, 2.65, 2.66, 2.67, 2.67, 2.67, 2.68, 2.68, 2.69, 2.71, 2.70, 2.72, 2.75)
# Table 3: ν and β = E0/E = M0/M
_NU_N, _BETA_N = (0.20, 0.25, 0.30), (1.0, 0.90, 0.80)
_NU_S = dict(A=0.25, B=0.29, C=0.32, D=0.37)
_BETA_S = dict(A=0.90, B=0.75, C=0.60, D=0.80)
# Fig. 6, 7: M0 [MPa]; Fig. 4, 5: cu [kPa], φ [°] – read off the curves
_ID = (0.2, 0.4, 0.6, 0.8, 0.95, 1.0)
_M0_N = ((99.6, 135.7, 175.5, 219.6, 256.5, 268.0), (55.3, 81.9, 112.9, 151.4, 189.7, 205.0),
         (35.8, 53.0, 74.1, 101.7, 129.8, 141.0))
_PHI_N = ((36.3, 42.2), (31.0, 36.2), (29.0, 33.0))                        # ID 0.2 → 1.0, linear
_IL = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.75)
_M0_S = dict(A=(81.1, 59.7, 45.6, 35.8, 28.5, 23.0, 18.8, 14.2), B=(64.3, 47.6, 36.9, 29.4, 23.9, 19.7, 16.3, 12.2),
             C=(48.1, 37.0, 29.0, 23.2, 18.9, 15.6, 13.0, 9.9), D=(40.3, 31.2, 24.3, 19.3, 15.6, 12.6, 10.2, 7.5))
_CU_S = dict(A=(50.2, 44.5, 39.4, 34.9, 31.0, 27.5, 24.4, 20.2), B=(40.2, 35.4, 31.4, 27.8, 24.7, 21.8, 19.1, 15.4),
             C=(30.0, 21.4, 16.8, 13.4, 10.9, 8.9, 7.3, 5.4), D=(60.1, 54.3, 48.9, 43.9, 39.2, 34.9, 30.9, 25.4))
_PHI_S = dict(A=(25.0, 12.0), B=(22.0, 8.0), C=(18.0, 6.0), D=(13.0, 3.0))  # IL 0 → 0.75, linear
SOIL_CONS = {"A": "A – morenowe skonsolidowane", "B": "B – inne skonsolidowane, morenowe nieskonsolidowane",
             "C": "C – inne nieskonsolidowane", "D": "D – iły, niezależnie od pochodzenia"}
G_SOIL = 9.81


def _curve(xs, ys, x):
    """Monotone cubic interpolation (Fritsch–Carlson) of a curve of the standard."""
    x = min(max(x, xs[0]), xs[-1])
    h = np.diff(xs)
    d = np.diff(ys) / h
    m = np.empty(len(xs))
    for i in range(1, len(xs) - 1):
        w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
        m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i]) if d[i - 1] * d[i] > 0 else 0.0
    m[0], m[-1] = d[0], d[-1]
    i = min(int(np.searchsorted(xs, x, side="right")) - 1, len(h) - 1)
    t = (x - xs[i]) / h[i]
    return float(ys[i] * (1 + 2 * t) * (1 - t) ** 2 + m[i] * h[i] * t * (1 - t) ** 2
                 + ys[i + 1] * t * t * (3 - 2 * t) + m[i + 1] * h[i] * t * t * (t - 1))


def soil_defaults(sym):
    kind = SOIL_TYPES[sym][1]
    if kind == "n":
        return dict(met="stan", ID=0.5, wilg="mało wilgotny")
    if kind == "s":
        return dict(met="stan", IL=0.2, kons="D" if sym[0] == "I" else "C")
    return dict(met="M0", M0=5.0)


def soil_params(g):
    """The parameters of a soil layer for the calculation and for a comparison with the geotechnical report.

    g: sym – the symbol; met – „stan” (from the state: ID or IL and the consolidation group kons A–D – PN-81/B-03020,
    method B), „M0” (the primary oedometric modulus [MPa]), „M” (the secondary one), „E” (the modulus of deformation
    given); wilg – the moisture of non-cohesive soils; woda – below the water table (the buoyant unit weight); v, gamma
    – own values instead of the ones of the standard.
    Returns dict(E, nu, gamma [kPa, kN/m³], M0, E0 [MPa], gamma_n, phi, cu, rho_s, rho [t/m³], wn [%], notes, mod –
    the four moduli M0, M, E0, E [MPa], those that can be told)."""
    sym = g.get("sym")
    if sym not in SOIL_TYPES:
        raise MatError(f"nieznany rodzaj gruntu „{sym}”")
    name, kind, row = SOIL_TYPES[sym]
    dflt = soil_defaults(sym)
    get = lambda k: num(g.get(k), dflt.get(k))
    kons = g.get("kons") if g.get("kons") in SOIL_CONS else dflt.get("kons", "C")
    met = g.get("met") if g.get("met") in SOIL_METHODS else dflt["met"]
    if kind == "o" and met == "stan":
        met = "M0"
    notes, phi, cu, M0n, rho_s, wn = [], None, None, None, None, None
    ID, IL = get("ID"), get("IL")
    if kind == "n":
        nu, beta = _NU_N[row], _BETA_N[row]
        if not 0 <= ID <= 1:
            raise MatError("stopień zagęszczenia ID – od 0 do 1")
        if ID < 0.2:
            notes.append("ID < 0,20 – poza zakresem normy (przyjęto wartości jak dla ID = 0,20)")
        x = max(ID, 0.2)
        M0n = _curve(_ID, _M0_N[row], x)
        phi = _PHI_N[row][0] + (_PHI_N[row][1] - _PHI_N[row][0]) * (x - 0.2) / 0.8
        w = SOIL_MOIST.index(g.get("wilg")) if g.get("wilg") in SOIL_MOIST else 0
        if g.get("woda"):
            w = 2
        c = 0 if ID > 0.67 else 1 if ID > 0.33 else 2
        gam, wn, rho_s = _RHO_N[row][w][c] * G_SOIL, _WN_N[row][w][c], _RHOS_N
    elif kind == "s":
        nu, beta = _NU_S[kons], _BETA_S[kons]
        if IL > 1:
            raise MatError("stopień plastyczności IL – najwyżej 1")
        if IL > 0.75:
            notes.append("IL > 0,75 – poza zakresem normy (przyjęto wartości jak dla IL = 0,75)")
        x = min(max(IL, 0.0), 0.75)
        M0n, cu = _curve(_IL, _M0_S[kons], x), _curve(_IL, _CU_S[kons], x)
        phi = _PHI_S[kons][0] + (_PHI_S[kons][1] - _PHI_S[kons][0]) * x / 0.75
        c = 0 if IL < 0 else 1 if IL <= 0.25 else 2 if IL <= 0.5 else 3
        gam, wn, rho_s = _RHO_S[row][c] * G_SOIL, _WN_S[row][c], _RHOS_S[row]
    else:
        nu, beta, gam = 0.3, 1.0, {"T": 11.0, "Nm": 15.0, "Gy": 14.0, "Kr": 17.0, "Gb": 17.0, "Ph": 17.0,
                                   "Sk": 24.0}.get(sym, 18.0)
        notes.append("norma nie podaje zależności dla tego gruntu – wpisz wartości z badań")
    v = num(g.get("v"))
    if v is not None:
        if not 0 <= v < 0.5:
            raise MatError("współczynnik Poissona ν – od 0 do 0,5")
        nu = v
    delta = (1 + nu) * (1 - 2 * nu) / (1 - nu)         # E0 / M0 = E / M
    if met == "stan":
        M0 = M0n
        E0 = delta * M0
    else:
        val = get(met)
        if val is None or val <= 0:
            raise MatError("podaj moduł " + {"M0": "M0", "M": "M", "E": "E"}[met] + " gruntu")
        E0 = val if met == "E" else delta * val
        M0 = val if met == "M0" else None if met == "M" else E0 / delta
    own = num(g.get("gamma"))
    if own is not None and own >= 0:
        gam = own
    gam_n = gam
    if g.get("woda"):
        gam = max(gam - 10.0, 0.0)
    # the strength for the stability: own values (from the geotechnical report) before those of the standard
    sphi, sc, spsi = num(g.get("phi")), num(g.get("c")), num(g.get("psi"), 0.0)
    own_s = sphi is not None or sc is not None
    if sphi is None:
        sphi = phi
    if sc is None:
        sc = 0.0 if kind == "n" else cu
    if sphi is not None and not 0 <= sphi < 60:
        raise MatError("kąt tarcia wewnętrznego φ – od 0 do 60°")
    if sc is not None and sc < 0:
        raise MatError("spójność c – nie mniej niż 0")
    if not 0 <= spsi <= max(sphi or 0.0, 0.0):
        raise MatError("kąt dylatancji ψ – od 0 do φ")
    # below the water table: saturated (the pores of the soil from ρs, wn, γ full of water)
    gsat = num(g.get("gsat"))
    if gsat is None:
        e = rho_s * G_SOIL * (1 + wn / 100) / gam_n - 1 if rho_s and wn is not None and gam_n else None
        gsat = max(gam_n, (rho_s * G_SOIL + e * 10.0) / (1 + e)) if e and e > 0 else gam_n
    elif gsat < 10:
        raise MatError("ciężar gruntu nasyconego γsr – co najmniej 10 kN/m³")
    und = num(g.get("cu"))
    if und is not None and und <= 0:
        raise MatError("wytrzymałość bez odpływu cᵤ – większa od zera")
    # the primary and the secondary moduli: E0 = δ·M0, E = δ·M, β = M0/M = E0/E (no β in the standard for other soils)
    if kind == "o":
        mod = dict(M=val, E=E0) if met == "M" else dict(M0=M0, E0=E0)
    else:
        m0 = beta * val if met == "M" else M0
        mod = dict(M0=m0, M=m0 / beta, E0=delta * m0, E=delta * m0 / beta)
    return dict(E=E0 * 1000.0, nu=nu, gamma=gam, M0=M0, M0n=M0n, E0=E0, gamma_n=gam_n, phi=phi, cu=cu, beta=beta,
                delta=delta, sphi=sphi, sc=sc, spsi=spsi, own_strength=own_s, gsat=gsat, undrained=bool(g.get("bezodp")), sund=und, kind=kind, met=met, kons=kons, notes=notes, name=name, rho_s=rho_s, wn=wn,
                rho=gam_n / G_SOIL, mod=mod)


def soil_table(g):
    """The parameters of a soil as a table: [(heading, [(description, symbol (HTML), value, decimals | None, unit)])]."""
    q = soil_params(g)
    m = q["mod"]
    sec = q["met"] == "M"                              # the secondary modulus given – the calculation uses E
    calc = [("Moduł wtórnego odkształcenia" if sec else "Moduł pierwotnego odkształcenia", "E" if sec else "E<sub>0</sub>",
             q["E"] / 1000, None, "MPa"),
            ("Współczynnik Poissona", "ν", q["nu"], 2, "–"),
            ("Ciężar objętościowy z wyporem wody" if g.get("woda") else "Ciężar objętościowy",
             "γ′" if g.get("woda") else "γ", q["gamma"], 2, "kN/m³")]
    phys = [("Gęstość właściwa", "ρ<sub>s</sub>", q["rho_s"], 2, "t/m³"),
            ("Gęstość objętościowa", "ρ", q["rho"], 2, "t/m³"),
            ("Wilgotność naturalna", "w<sub>n</sub>", q["wn"], 0, "%")]
    if g.get("woda"):
        phys.append(("Ciężar objętościowy bez wyporu", "γ", q["gamma_n"], 2, "kN/m³"))
    if g.get("bezodp"):
        strength = [("Wytrzymałość bez odpływu wody", "c<sub>u</sub>", q["sund"], 1, "kPa")]
    else:
        strength = [("Kąt tarcia wewnętrznego", "φ", q["sphi"], 1, "°"),
                    ("Współczynnik tarcia wewnętrznego", "tg φ", None if q["sphi"] is None else math.tan(math.radians(q["sphi"])),
                     2, "–"),
                    ("Spójność", "c", q["sc"], 1, "kPa"),
                    ("Kąt dylatancji", "ψ", None if q["sphi"] is None else q["spsi"], 1, "°")]
    strength.append(("Ciężar objętościowy poniżej zwierciadła wody", "γ<sub>sr</sub>", q["gsat"], 2, "kN/m³"))
    mods = [("Edometryczny moduł ściśliwości pierwotnej", "M<sub>0</sub>", m.get("M0"), None, "MPa"),
            ("Edometryczny moduł ściśliwości wtórnej", "M", m.get("M"), None, "MPa"),
            ("Moduł pierwotnego odkształcenia", "E<sub>0</sub>", m.get("E0"), None, "MPa"),
            ("Moduł wtórnego odkształcenia", "E", m.get("E"), None, "MPa")]
    if q["met"] != "stan" and q["M0n"]:
        mods.append(("Moduł M0 z korelacji normy (do porównania)", "M<sub>0,PN</sub>", q["M0n"], None, "MPa"))
    out = [("Przyjęte do obliczeń", calc), ("Cechy fizyczne", phys), ("Odkształcalność", mods),
           ("Wytrzymałość (tylko do stateczności zbocza; statyka jest sprężysta)", strength)]
    return [(h, [r for r in rows if r[2] is not None]) for h, rows in out if any(r[2] is not None for r in rows)]


# ----------------------------------------------------------------------------------------------------------------
# steel profiles – the outline with fillets → the geometric properties
# ----------------------------------------------------------------------------------------------------------------

def round_poly(pts, n=8):
    """The polygon [(y, z, r)] with the corners rounded with the radii r."""
    out = []
    k = len(pts)
    for i in range(k):
        p = np.array(pts[i][:2], float)
        r = float(pts[i][2]) if len(pts[i]) > 2 else 0.0
        if r <= 0:
            out.append(p)
            continue
        a = np.array(pts[i - 1][:2], float) - p
        b = np.array(pts[(i + 1) % k][:2], float) - p
        a /= np.linalg.norm(a)
        b /= np.linalg.norm(b)
        half = 0.5 * math.acos(max(-1.0, min(1.0, float(a @ b))))
        d = r / math.tan(half)                          # from the corner to the points of tangency
        c = p + (a + b) / np.linalg.norm(a + b) * (r / math.sin(half))
        u, v = p + a * d - c, p + b * d - c
        w = math.acos(max(-1.0, min(1.0, float(u @ v) / (r * r))))
        for j in range(n + 1):
            t = j / n
            out.append(c + (math.sin((1 - t) * w) * u + math.sin(t * w) * v) / math.sin(w))
    return np.array(out)


def poly_props(p):
    """Signed area, first and second moments of a polygon (y, z): A, Sy, Sz, Iy = ∫z², Iz = ∫y², Iyz = ∫yz."""
    y, z = p[:, 0], p[:, 1]
    y1, z1 = np.roll(y, -1), np.roll(z, -1)
    c = y * z1 - y1 * z
    return np.array([c.sum() / 2, ((z + z1) * c).sum() / 6, ((y + y1) * c).sum() / 6,
                     ((z * z + z * z1 + z1 * z1) * c).sum() / 12, ((y * y + y * y1 + y1 * y1) * c).sum() / 12,
                     ((y * z1 + 2 * y * z + 2 * y1 * z1 + y1 * z) * c).sum() / 24])


def _band(path, t, ri):
    """The outline of a strip of the thickness t bent along the outer polyline path (the strip on its left side),
    the inner bend radius ri."""
    P = [np.array(q, float) for q in path]
    n = len(P)
    nrm = []
    for i in range(n - 1):
        d = (P[i + 1] - P[i]) / np.linalg.norm(P[i + 1] - P[i])
        nrm.append(np.array([-d[1], d[0]]))
    other = [P[0] + nrm[0] * t]
    turn = [0]
    for i in range(1, n - 1):
        a, b = nrm[i - 1], nrm[i]
        other.append(P[i] + (a + b) * t / (1 + a @ b))
        turn.append(1 if a[0] * b[1] - a[1] * b[0] > 0 else -1)      # 1 – the strip inside the bend
    other.append(P[-1] + nrm[-1] * t)
    turn.append(0)
    out = [(*P[i], 0 if not turn[i] else ri + t if turn[i] > 0 else ri) for i in range(n)]
    out += [(*other[i], 0 if not turn[i] else ri if turn[i] > 0 else ri + t) for i in range(n - 1, -1, -1)]
    return round_poly(out)


# the shape of a profile → (its dimensions in the marker, label)
SHAPES = {"I": ("h", "b", "tw", "tf", "r"), "IS": ("h", "b", "tw", "tf", "r", "r1"), "C": ("h", "b", "tw", "tf", "r"),
          "CS": ("h", "b", "tw", "tf", "r", "r1", "s"), "L": ("h", "b", "t", "r", "r1"),
          "T": ("h", "b", "t", "r", "r1", "r2"), "Z": ("h", "b", "tw", "tf", "r", "r1"), "RO": ("d", "t"),
          "RP": ("h", "b", "t", "r", "ri"), "PO": ("d",), "CZ": ("h", "b", "t", "ri"), "CP": ("h", "b", "c", "t", "ri"),
          "LZ": ("h", "b", "t", "ri"), "ZZ": ("h", "b", "b2", "t", "ri"), "ZP": ("h", "b", "b2", "c", "t", "ri")}


def outline(p):
    """The outlines [mm] of a profile dict(ksztalt, dims): [outer, holes…] in the axes y (right), z (up)."""
    s = p["ksztalt"]
    if s not in SHAPES:
        raise MatError(f"nieznany kształt profilu „{s}”")
    g = lambda k: float(p.get(k) or 0.0)
    h, b, tw, tf, t, r, r1, ri = (g(k) for k in ("h", "b", "tw", "tf", "t", "r", "r1", "ri"))
    if s == "I":
        q = [(b / 2, -h / 2, 0), (b / 2, -h / 2 + tf, 0), (tw / 2, -h / 2 + tf, r), (tw / 2, h / 2 - tf, r),
             (b / 2, h / 2 - tf, 0), (b / 2, h / 2, 0)]
        return [round_poly(q + [(-y, z, r_) for y, z, r_ in reversed(q)])]
    if s == "IS":                                       # the inner faces of the flanges sloped 14 %, tf at b/4
        e, w = tf - 0.14 * b / 4, tf + 0.14 * (b / 4 - tw / 2)
        q = [(b / 2, -h / 2, 0), (b / 2, -h / 2 + e, r1), (tw / 2, -h / 2 + w, r), (tw / 2, h / 2 - w, r),
             (b / 2, h / 2 - e, r1), (b / 2, h / 2, 0)]
        return [round_poly(q + [(-y, z, r_) for y, z, r_ in reversed(q)])]
    if s in ("C", "CS"):                                # CS – the slope s [%], tf in the middle of the flange
        sl = g("s") / 100
        if h > 300 or sl > 0.08:                        # …of its clear part (DIN 1026-1 for h > 300, CE)
            e, w = tf - sl * (b - tw) / 2, tf + sl * (b - tw) / 2
        else:
            e, w = tf - sl * b / 2, tf + sl * (b / 2 - tw)
        return [round_poly([(0, -h / 2, 0), (b, -h / 2, 0), (b, -h / 2 + e, r1), (tw, -h / 2 + w, r),
                            (tw, h / 2 - w, r), (b, h / 2 - e, r1), (b, h / 2, 0), (0, h / 2, 0)])]
    if s == "L":
        return [round_poly([(0, 0, 0), (b, 0, 0), (b, t, r1), (t, t, r), (t, h, r1), (0, h, 0)])]
    if s == "T":                                        # the flange at the bottom, sloped 2 % like the web
        r2 = g("r2")
        e, w = t - 0.02 * b / 4, t + 0.02 * (b / 4 - t / 2)
        a, c = t / 2 - 0.01 * h, t / 2 + 0.01 * h
        q = [(b / 2, 0, 0), (b / 2, e, r1), (c, w, r), (a, h, r2)]
        return [round_poly(q + [(-y, z, r_) for y, z, r_ in reversed(q)])]
    if s == "Z":
        return [round_poly([(-tw / 2, -h / 2, 0), (b - tw / 2, -h / 2, 0), (b - tw / 2, -h / 2 + tf, r1),
                            (tw / 2, -h / 2 + tf, r), (tw / 2, h / 2, 0), (tw / 2 - b, h / 2, 0),
                            (tw / 2 - b, h / 2 - tf, r1), (-tw / 2, h / 2 - tf, r)])]
    if s == "RP":
        box = lambda u, v, q: round_poly([(-u, -v, q), (u, -v, q), (u, v, q), (-u, v, q)])
        return [box(b / 2, h / 2, r), box(b / 2 - t, h / 2 - t, ri)]
    if s in ("RO", "PO"):
        d = g("d")
        a = np.linspace(0, 2 * math.pi, 73)[:-1]
        k = math.sqrt(2 * math.pi / 72 / math.sin(2 * math.pi / 72))      # (the area of the circle)
        c = lambda q: np.column_stack([q * k * np.cos(a), q * k * np.sin(a)])
        return [c(d / 2)] + ([c(d / 2 - t)] if s == "RO" else [])
    return [_band(_cold_path(p), t, ri)]


def _cold_path(p):
    """The outer line [mm] of a cold-formed profile – the strip on its left side."""
    s = p["ksztalt"]
    h, b, b2, c, t = (float(p.get(k) or 0.0) for k in ("h", "b", "b2", "c", "t"))
    if s == "CZ":
        return [(b, -h / 2), (0, -h / 2), (0, h / 2), (b, h / 2)][::-1]
    if s == "CP":
        return [(b, -h / 2 + c), (b, -h / 2), (0, -h / 2), (0, h / 2), (b, h / 2), (b, h / 2 - c)][::-1]
    if s == "LZ":
        return [(0, h), (0, 0), (b, 0)]
    # cold-formed Z: the web in the middle, the lower flange b to the right, the upper one b2 to the left
    web = [(b - t / 2, -h / 2), (-t / 2, -h / 2), (-t / 2, h / 2 - t), (t / 2 - b2, h / 2 - t)]
    if s == "ZP":
        web = [(b - t / 2, -h / 2 + c)] + web + [(t / 2 - b2 + t, h / 2 - c)]
        web[-2] = (t / 2 - b2 + t, h / 2 - t)
    return web[::-1]


def cold_middle(p):
    """The middle line [mm] of a cold-formed profile with sharp corners: the nodes from one free edge to the other."""
    P, t = np.array(_cold_path(p), float), float(p["t"])
    d = np.diff(P, axis=0) / np.linalg.norm(np.diff(P, axis=0), axis=1)[:, None]
    n = np.column_stack([-d[:, 1], d[:, 0]]) * t / 2
    return np.vstack([P[:1] + n[:1], [P[i] + (n[i - 1] + n[i]) / (1 + n[i - 1] @ n[i] / (t * t / 4)) for i in range(1, len(P) - 1)], P[-1:] + n[-1:]])


def _torsion(p, A):
    """The torsion constant [mm⁴]: open rolled sections with the circles in the junctions (EN 10365 / the catalogue
    formulas), closed ones – EN 10210-2 Annex A, thin cold-formed ones – A t² / 3."""
    s = p["ksztalt"]
    g = lambda k: float(p.get(k) or 0.0)
    h, b, tw, tf, t, r = (g(k) for k in ("h", "b", "tw", "tf", "t", "r"))
    if s in ("I", "IS"):
        al = (-0.042 + 0.2204 * tw / tf + 0.1355 * r / tf - 0.0865 * tw * r / tf ** 2 - 0.0725 * tw ** 2 / tf ** 2)
        D = ((tf + r) ** 2 + tw * (r + tw / 4)) / (2 * r + tf)
        return 2 / 3 * b * tf ** 3 * (1 - 0.63 * tf / b) + (h - 2 * tf) * tw ** 3 / 3 + 2 * al * D ** 4
    if s in ("C", "CS", "Z"):
        al = (-0.0908 + 0.2621 * tw / tf + 0.1231 * r / tf - 0.0752 * tw * r / tf ** 2 - 0.0945 * (tw / tf) ** 2)
        D = 2 * ((3 * r + tw + tf) - math.sqrt(2 * (2 * r + tw) * (2 * r + tf)))
        return 2 / 3 * b * tf ** 3 * (1 - 0.315 * tf / b) + (h - 2 * tf) * tw ** 3 / 3 + 2 * max(al, 0.0) * D ** 4
    if s in ("L", "T"):
        al = 0.07 + 0.076 * r / t
        if s == "T":
            al = 0.0909 + 0.0909 * r / t * 0.5
        D = (2 * ((3 * r + 2 * t) - math.sqrt(2) * (2 * r + t)) if s == "L" else
             ((t + r) ** 2 + t * (r + t / 4)) / (2 * r + t))
        return b * t ** 3 / 3 * (1 - 0.315 * t / b) + (h - t) * t ** 3 / 3 + al * D ** 4
    if s in ("RO", "PO"):
        d = g("d")
        return math.pi * (d ** 4 - ((d - 2 * t) ** 4 if s == "RO" else 0.0)) / 32
    if s == "RP":
        Rc = (r + g("ri")) / 2
        hh = 2 * ((b - t) + (h - t)) - 2 * Rc * (4 - math.pi)
        Ah = (b - t) * (h - t) - Rc * Rc * (4 - math.pi)
        return t ** 3 * hh / 3 + 2 * (2 * Ah * t / hh) * Ah
    return A * t * t / 3


_prop_cache = {}


def profile_props(p):
    """The properties of a steel profile in metres for a bar: A, Iy, Iz, J, Asy, Asz, h, b, in the principal axes;
    alpha [rad] – the turn of the principal axes from the drawn ones (angles and Z sections – otherwise 0)."""
    key = tuple(sorted((k, v) for k, v in p.items() if isinstance(v, (int, float, str)) and k not in ("nazwa", "typ",
                                                                                                        "grupa")))
    if key in _prop_cache:
        return dict(_prop_cache[key])
    loops = outline(p)
    v = np.zeros(6)
    for i, q in enumerate(loops):
        a = poly_props(q)
        v += np.sign(a[0]) * a * (1 if i == 0 else -1)
    A, Sy, Sz, Iy, Iz, Iyz = v
    yc, zc = Sz / A, Sy / A
    Iy, Iz, Iyz = Iy - A * zc * zc, Iz - A * yc * yc, Iyz - A * yc * zc
    P = loops[0]
    h, b = float(np.ptp(P[:, 1])), float(np.ptp(P[:, 0]))
    g = lambda k: float(p.get(k) or 0.0)
    s = p["ksztalt"]
    t = g("t")
    if s in ("I", "IS", "C", "CS", "Z"):
        Asy, Asz = 2 * b * g("tf") * 5 / 6 * (0.5 if s == "Z" else 1), h * g("tw")
    elif s in ("L", "LZ", "T"):
        Asy, Asz = 5 / 6 * b * t, 5 / 6 * h * t
    elif s in ("RO", "PO"):
        Asy = Asz = (0.5 if s == "RO" else 0.9) * A
    elif s == "RP":
        Asy, Asz = 2 * b * t, 2 * h * t
    else:
        Asy, Asz = 5 / 6 * (b + g("b2") if s in ("ZZ", "ZP") else 2 * b) * t, h * t
    al = 0.0
    if abs(Iyz) > 1e-6 * (Iy + Iz):
        al = 0.5 * math.atan2(2 * Iyz, Iz - Iy)
        al -= math.pi / 2 * round(al / (math.pi / 2))    # the smallest turn (45° – equal angles)
        if abs(abs(al) - math.pi / 4) < 1e-6:            # equal angles: y – the strong axis
            al = math.copysign(math.pi / 4, Iyz) * -1
        c, q = math.cos(al), math.sin(al)
        Iy, Iz = (c * c * Iy + q * q * Iz - 2 * c * q * Iyz, q * q * Iy + c * c * Iz + 2 * c * q * Iyz)
        Asy, Asz = c * c * Asy + q * q * Asz, q * q * Asy + c * c * Asz
    out = dict(A=A * 1e-6, Iy=Iy * 1e-12, Iz=Iz * 1e-12, J=_torsion(p, A) * 1e-12, Asy=Asy * 1e-6, Asz=Asz * 1e-6,
               h=h * 1e-3, b=b * 1e-3, alpha=al, yc=float(yc) * 1e-3, zc=float(zc) * 1e-3)
    _prop_cache[key] = out
    return dict(out)
