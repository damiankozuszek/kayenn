"""Writes website/docs/data/<lang>.json – the parts of the documentation taken straight from the program: the commands, the shortcuts, the
quantities of the results, the parameters of the design and the tables with the basis of the calculations. Run it after a change of the program
(from any folder), then build.py."""
import importlib.util
import json
import os
import re
import sys
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, ROOT)
from importlib.machinery import SourceFileLoader

spec = importlib.util.spec_from_loader("kayenn", SourceFileLoader("kayenn", os.path.join(ROOT, "kayenn.pyw")))
m = importlib.util.module_from_spec(spec)
sys.modules["kayenn"] = m
spec.loader.exec_module(m)


class Any(dict):
    """Parameters whose every switch is on."""
    def __missing__(self, k):
        return 1


def basis():
    """Every row the tables of the basis can have – made with a calculation that uses everything."""
    punch = [dict(state="ok", pos="wend", flux=True, kind="siła skupiona", members=[1, 2], beams=1), dict(state="bars", pos="in", kind="słup", members=None, flux=None)]
    p1, p2 = Any(hook="90", shift=True, fire=60), Any(hook="180", shift=False, fire=0)
    rc = NS(strips=[dict(w=.75)], redis=[dict(got=.8)], walls=NS(at=[1]), punch=punch, m=dict(rc=dict(studs=[1], bars=[dict(p=[1])])), shear=1,
            pd={1: dict(p=p1), 2: dict(p=p2)}, ids=[1, 2], fire=dict(kind={1: "flat"}), defl=1, ends=None)
    rcb = NS(mem=[dict(kind="belka"), dict(kind="słup")], defl=1, pd={}, ids=[], m={})
    st = NS(bd={1: dict(p=dict(gm0=1.0, gm1=1.0, ss=100), cold=True, kind="C"), 2: dict(p=dict(gm0=1.0, gm1=1.0, ss=None), cold=False, kind="T")}, defl=1)
    tm = NS(bd={1: dict(p=dict(fire=30))}, defl=1)
    wind = dict(p=dict(quality="normal", cat="II", zone=1, A=200), qp=.85, skin=1, inside=True)
    snow = dict(p=dict(quality="normal", cat="II", zone=2, A=200, sk=.9, guard=False), qp=.85, skin=0, inside=False)
    return dict(rc=m.rc_basis(rc), rcb=m.rcb_basis(rcb), steel=m.steel_basis(st), timber=m.timber_basis(tm),
                wind=m.flow_basis("wiatr", wind, True, dict(sharp=8, rect=4, round=6)), snow=m.flow_basis("śnieg", snow, True, {}))


def params(rows, flags=(), choices=()):
    out = [[r[1], r[2], r[4], r[5]] for r in rows]
    out += [[r[1], "", r[3], r[4]] for r in flags]
    return out + [[r[1], " / ".join(m.tr(str(x)) for x in r[3].values()), r[4], r[5]] for r in choices]


def data():
    B = m.FEM_BARS
    q = lambda Q: [[r[1], r[2], r[-1]] for r in Q]
    cmds = [dict(name=k, usage=v.usage, doc=v.doc, keys=list(v.keys), group=v.group) for k, v in m.COMMANDS.items()]
    kinds = {}
    for r in m.FEM_QUANTS:
        kinds.setdefault(r[2], []).append([r[1], r[3], r[0]])
    return dict(version=m.APP_VERSION, commands=cmds, quants=kinds, basis=basis(),
                params=dict(rc=params(m.FEM_RC_PARAMS), rcb=params(m.FEM_RCB_PARAMS, m.FEM_RCB_FLAGS), **{k: params(v["params"], v["flags"], v["choices"]) for k, v in B.items()}),
                maps=dict(rc=q(m.FEM_RC_QUANTS), rcb=q(m.FEM_RCB_QUANTS), **{k: q(v["quants"]) for k, v in B.items()}),
                examples=[list(x) for x in m.EXAMPLES] if isinstance(m.EXAMPLES, (list, tuple)) else [[k, v] for k, v in m.EXAMPLES.items()])


def walk(x):
    if isinstance(x, str):
        return m.tr(x)
    if isinstance(x, dict):
        return {k: (v if k in ("name", "keys", "version") else walk(v)) for k, v in x.items()}
    return [walk(v) for v in x] if isinstance(x, (list, tuple)) else x


if __name__ == "__main__":
    m._tr_load()
    for L in ("pl", "en"):
        m.LANG = L
        m._TR_CACHE.clear()
        with open(os.path.join(HERE, "data", L + ".json"), "w", encoding="utf-8", newline="\n") as f:
            D = data()
            json.dump(walk(D), f, ensure_ascii=False, indent=0)
    m.LANG = "en"
    left = sorted({s for s in re.findall(r'"((?:[^"\\]|\\.)*)"', open(os.path.join(HERE, "data", "en.json"), encoding="utf-8").read()) if re.search("[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]", s)})
    print("commands", len(D["commands"]), "· Polish left in English:", len(left), *left[:20], sep="\n")
    sys.stdout.flush()
    os._exit(0)
