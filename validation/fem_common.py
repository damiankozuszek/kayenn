"""Common helpers of the validation of the calculation module: building small models through the same interface the window
uses (kayenn_model → kayenn_fem, no window), comparison records, the text of every example in Polish and in English.

The hand side of an example uses no function of the program: only the formulas written in the script."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import numpy as np                                                                  # noqa: E402
import kayenn_fem as K                                                              # noqa: E402
import kayenn_model as M                                                            # noqa: E402

E_, NU = 30e6, 0.2
FIX, PIN = [1] * 6, [1, 1, 1, 0, 0, 0]


class Example:
    """One example: what is calculated, by which hand method, the compared values with the tolerance stated in advance."""

    def __init__(self, nr, pl, en):
        self.d = dict(nr=nr, title=dict(pl=pl, en=en), data=dict(pl="", en=""), hand=dict(pl="", en=""), note=dict(pl="", en=""), rows=[])

    def text(self, key, pl, en):
        self.d[key] = dict(pl=pl.strip(), en=en.strip())
        return self

    def cmp(self, pl, en, hand, prog, unit="", tol=0.01, side=None):
        """tol – the relative tolerance; side: "safe" – the program may be on the safe side by more (stated in the note)."""
        hand, prog = float(hand), float(prog)
        rel = (prog - hand) / abs(hand) if abs(hand) > 1e-12 else prog - hand
        self.d["rows"].append(dict(pl=pl, en=en, hand=hand, prog=prog, unit=unit, rel=rel, tol=tol, ok=bool(abs(rel) <= tol)))

    def yes(self, pl, en, hand, prog):
        """A yes / no fact (a collapse, a class of a section …)."""
        self.d["rows"].append(dict(pl=pl, en=en, hand=hand, prog=prog, unit="", rel=None, tol=None, ok=hand == prog))


def finish(name, examples):
    L = [e.d for e in examples]
    json.dump(L, open(os.path.join(HERE, f"fem_{name}_out.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    bad = 0
    for e in L:
        print(f"=== {e['nr']} {e['title']['en']}")
        for r in e["rows"]:
            bad += not r["ok"]
            if r["rel"] is None:
                print(f"   {'OK ' if r['ok'] else 'BAD'} {r['en']:<62} hand {r['hand']}  program {r['prog']}")
            else:
                print(f"   {'OK ' if r['ok'] else 'BAD'} {r['en']:<62} hand {r['hand']:>12.5g}  program {r['prog']:>12.5g} {r['unit']:<8} "
                      f"{100 * r['rel']:+.2f} % (≤ {100 * r['tol']:g} %)")
    print(f"{name}: {sum(len(e['rows']) for e in L)} comparisons, {bad} beyond the tolerance")
    return bad


# ---------------------------------------------------------------- building a model
def new(h=0.5, g=0.0, **kw):
    s = M.new_model()
    s["cases"] = [dict(name="G", gravity=g)]
    s["mesh"].update(size=h)
    s.update(kw)
    return s


def own(E=E_, nu=NU, gamma=0.0):
    return dict(mat=K.OWN_MAT, mat_custom=dict(E=E, nu=nu, gamma=gamma))


def rect(b, h):
    return dict(typ="prostokąt", b=b, h=h)


def bar(s, p, q, sec, mat=None, **k):
    return M.new(s, "line", [list(map(float, p)), list(map(float, q))], "pręty", dict(mat or own(), sec=sec, **k))


def plate(s, P, t, mat=None, **k):
    return M.new(s, "face", [[list(map(float, p)) for p in P]], "płyty", dict(mat or own(), t=t, **k))


def prism(s, A, v, mat=None, **k):
    """A solid: the polygon A (counter-clockwise seen against v) drawn along v."""
    A = [list(map(float, p)) for p in A]
    C = [[a + b for a, b in zip(p, v)] for p in A]
    n = len(A)
    return M.new(s, "solid", [[A[::-1]], [C]] + [[[A[i], A[(i + 1) % n], C[(i + 1) % n], C[i]]] for i in range(n)], "bryły", dict(mat or own(), **k))


def face(s, i, ax, v):
    """The reference of the face of a solid lying in the plane ax = v."""
    return next(f"{i}/f{k}" for k, q in enumerate(M.faces(s["els"][i]), 1) if all(abs(p[ax] - v) < 1e-9 for p in q[0]))


def edge(s, i, ax, v):
    return next(f"{i}/e{k}" for k, (e, _) in enumerate(M.edges(s["els"][i]), 1) if all(abs(p[ax] - v) < 1e-9 for p in e))


def sup(s, ref, fix, k=(0,) * 6):
    s["sup"][ref] = dict(fix=list(fix), k=list(k))


def load(s, ref, *v, case="G"):
    M.set_load(s, ref, case, list(map(float, v)) + [0.0] * (6 - len(v)))


def spot(s, p):
    """A point of the model for a support or a force."""
    return M.new(s, "point", list(map(float, p)), "", None)


def area(s, P):
    """A drawn area for a load on a part of a surface."""
    return M.new(s, "face", [[list(map(float, p)) for p in P]], "", None)


def solve(s, kind=None):
    if kind:
        s["analysis"] = kind
    md, fe, res = K.solve_model(M.compile_model(s))
    r = res[0]
    if kind is None and not getattr(r, "collapse", None):
        out = np.abs(r.R[:, :3].sum(axis=0) + r.F[:, :3].sum(axis=0)).max()
        assert out <= 2e-3 * max(np.abs(r.F[:, :3]).sum(), 1e-3), f"no equilibrium: {out}"
    return fe, res


def at(fe, p):
    d = np.linalg.norm(fe.X - np.array(p, float), axis=1)
    k = int(np.argmin(d))
    assert d[k] < 1e-6, f"no node at {p}: {d[k]}"
    return k


def force(fe, r, i, s=0.0):
    """The internal forces of the element i of the model at the distance s from its first node: {N, My, …}."""
    L = 0.0
    bs = [b for b, l_ in enumerate(fe.layer_of_beam) if l_ == str(i)]
    for b in bs:
        Lb = fe.beams[b]["L"]
        if s <= L + Lb + 1e-9:
            return fe.beam_forces(r, b, min(max(s - L, 0.0), Lb))
        L += Lb
    raise ValueError(f"{s} beyond the bar {i}")


def bisect(f, a, b):
    fa = f(a)
    for _ in range(200):
        m = (a + b) / 2
        if (f(m) > 0) == (fa > 0):
            a = m
        else:
            b = m
    return (a + b) / 2
