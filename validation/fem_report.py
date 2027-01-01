"""Writes the validation documents of the calculation module from the results of the scripts fem_*.py:
validation_fem_en.md and walidacja_mes_pl.md. Run the scripts first (all of them, in any order)."""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = sys.argv[1] if len(sys.argv) > 1 else re.search(r'^APP_VERSION = "([^"]+)"', open(os.path.join(HERE, "..", "kayenn.pyw"), encoding="utf-8").read(), re.M).group(1)
PARTS = [("linear", "Statyka liniowa", "Linear statics"), ("shell", "Powłoki, bryły, żebra, okładziny", "Shells, solids, ribs, claddings"),
         ("stability", "Wyboczenie, drgania, duże przemieszczenia", "Buckling, vibrations, large displacements"),
         ("nonlinear", "Plastyczność, zarysowanie, poślizg, kontakt, cięgna, etapy", "Yielding, cracking, slip, contact, cables, stages"),
         ("ground", "Zbocza, woda, ciepło, temperatura", "Slopes, water, heat, temperature"),
         ("design", "Wymiarowanie: beton, stal, drewno; kombinacje", "Design: concrete, steel, timber; combinations"),
         ("wind", "Wiatr i śnieg z symulacji opływu (CFD)", "Wind and snow from the flow simulation (CFD)")]
T = json.load(open(os.path.join(HERE, "fem_text.json"), encoding="utf-8"))


def num(v, pl):
    if isinstance(v, bool):
        return ("tak" if v else "nie") if pl else ("yes" if v else "no")
    if not isinstance(v, float) and not isinstance(v, int):
        return str(v)
    s = "0" if abs(v) < 1e-12 else f"{v:.4g}" if 1e-3 <= abs(v) < 1e4 else f"{v:.0f}" if abs(v) >= 1e4 else f"{v:.3e}"
    s = s.replace("-", "−")
    return s.replace(".", ",") if pl else s


def esc(s):
    return s.replace("|", "\\|").replace("*", "\\*").replace("_", "\\_")


def write(lang, path):
    pl, t, groups, n, bad, out = lang == "pl", T[lang], [], 0, 0, []
    for key, a, b in PARTS:
        E = []
        for f in glob.glob(os.path.join(HERE, f"fem_{key}*_out.json")):
            E += json.load(open(f, encoding="utf-8"))
        E = list({e["nr"]: e for e in E}.values())
        E.sort(key=lambda e: (e["nr"].rstrip("0123456789"), int(re.search(r"\d+$", e["nr"]).group())))
        assert E, key
        groups.append((a if pl else b, E))
        n += sum(len(e["rows"]) for e in E)
        bad += sum(not r["ok"] for e in E for r in e["rows"])
    N = sum(len(E) for _, E in groups)
    out += [f"# {t['title']}", "", t["by"], "", *t["intro"].format(v=VERSION).split("\n"), "", f"## {t['summary']}", "",
            t["count"].format(n=n, N=N, bad=bad), "", t["head"], "| --- | --- | --- | --- | --- |"]
    for _, E in groups:
        for e in E:
            d = [r for r in e["rows"] if r["rel"] is not None]
            w = max(d, key=lambda r: abs(r["rel"]) / r["tol"]) if d else None
            out.append(f"| {e['nr']} | {esc(e['title'][lang])} | {len(e['rows'])} | " + (f"{num(100 * abs(w['rel']), pl) if abs(w['rel']) >= 5e-5 else num(0.0, pl)} % (≤ {num(100 * w['tol'], pl)} %)" if w else "–")
                       + f" | {t['ok'] if all(r['ok'] for r in e['rows']) else t['bad']} |")
    for g, E in groups:
        out += ["", f"## {g}"]
        for e in E:
            out += ["", f"### {e['nr']} {e['title'][lang]}", ""]
            for k in ("data", "hand"):
                out += [f"**{t[k]}:** {esc(e[k][lang])}", ""]
            out += [t["cols"], "| --- | --- | --- | --- | --- |"]
            for r in e["rows"]:
                u = f" {r['unit']}" if r["unit"] else ""
                rel = "–" if r["rel"] is None else (("+" if r["rel"] >= 0 else "") + f"{100 * r['rel']:.2f}".replace("-", "−")).replace(".", "," if pl else ".") + (f" % (≤ {num(100 * r['tol'], pl)} %)" if r["tol"] > 1e-5 else " % (dokładnie)" if pl else " % (exact)")
                out.append(f"| {esc(r[lang])} | {num(r['hand'], pl)}{u} | {num(r['prog'], pl)}{u} | {rel} | {t['ok'] if r['ok'] else t['bad']} |")
            if e["note"][lang]:
                out += ["", f"*{t['note']}:* {esc(e['note'][lang])}"]
    out += ["", f"## {t['limits']}", "", *t["limit_list"], ""]
    open(os.path.join(HERE, path), "w", encoding="utf-8", newline="\n").write("\n".join(out))
    print(path, N, "examples", n, "comparisons", bad, "beyond the tolerance")


write("pl", "walidacja_mes_pl.md")
write("en", "validation_fem_en.md")
