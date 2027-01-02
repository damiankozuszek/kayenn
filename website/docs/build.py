"""Builds the documentation of kayenn.org: website/docs/content/<lang>/*.md + data/<lang>.json → website/site/docs, website/site/pl/docs.

    python website/docs/build.py            (only the standard library)

A content file holds pages; a page begins with a line   === slug | Title | other words people use for it
then   > one sentence – what the page is about.   Sections:   ## Title {#id kind topic topic}
kind: way (a way of doing it) · howto · where · concept · algo (how it is calculated) · limit · ref; the first sentence of a section is its
summary in the search. Marks: **bold**, *slanted*, `code`, [text](slug#id), {Name in the program} – the Polish text of the interface (the English
pages get its translation; an unknown name stops the build), $formula$, $$formula$$ (small LaTeX → MathML), ![caption](shot) or ![caption](svg:drawing)
(several in one line – side by side: a, b …), | tables | (a line ^ Caption before; else the title of the section), (@name) – the number of the
equation $$…$$ {name}, (@fig:picture) – of a figure, [@key] or [@key, 6.2] – a citation of content/refs.json (the list stands at the end of the page),
- lists, 1. lists, > notes, @@block – a part written from the data of the program."""
import html
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figures  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SITE = os.path.join(ROOT, "website", "site")
KINDS = ("way", "howto", "where", "concept", "algo", "limit", "ref")
ERR = []
USED = set()                                 # the pictures used in the texts
esc = lambda s: html.escape(s, quote=False)

WORDS = {
    "en": dict(docs="Documentation", search="Search or ask a question", clear="Clear", menu="Contents", home="Home", here="On this page", prev="Previous", next="Next",
               lang="Polski", lc="pl", key="Key", command="Command", usage="Arguments", what="What it does", name="Name", unit="Unit", word="In commands", fig="Fig.", tab="Table", refs="References", note="Note.",
               quantity="Quantity", taken="What was taken", basis="Basis", group="Group", skip="Skip to the content", version="For KAYENN", dl="Download",
               desc="The knowledge base of KAYENN: how to use the program and how its results are calculated."),
    "pl": dict(docs="Dokumentacja", search="Szukaj albo zadaj pytanie", clear="Wyczyść", menu="Spis treści", home="Strona główna", here="Na tej stronie", prev="Poprzednia",
               next="Następna", lang="English", lc="en", key="Skrót", command="Polecenie", usage="Argumenty", what="Co robi", name="Nazwa", unit="Jednostka",
               word="W poleceniach", fig="Rys.", tab="Tab.", refs="Bibliografia", note="Uwaga.", quantity="Wielkość", taken="Co przyjęto", basis="Podstawa", group="Grupa", skip="Przejdź do treści", version="Dla KAYENN", dl="Pobierz",
               desc="Baza wiedzy KAYENN: jak używać programu i skąd biorą się jego wyniki.")}

# ------------------------------------------------------------------ formulas: a small LaTeX → MathML
SYM = dict(alpha="α", beta="β", gamma="γ", delta="δ", epsilon="ε", varepsilon="ε", zeta="ζ", eta="η", theta="θ", kappa="κ", lam="λ", mu="μ", nu="ν", xi="ξ", pi="π", rho="ρ",
           sigma="σ", tau="τ", phi="φ", varphi="φ", chi="χ", psi="ψ", omega="ω", Gamma="Γ", Delta="Δ", Theta="Θ", Lambda="Λ", Sigma="Σ", Phi="Φ", Psi="Ψ", Omega="Ω")
SYM["lambda"] = SYM.pop("lam")
OPS = dict(cdot="·", times="×", le="≤", ge="≥", ne="≠", approx="≈", pm="±", mp="∓", to="→", infty="∞", partial="∂", nabla="∇", sum="∑", int="∫", ll="≪", gg="≫",
           dots="…", quad=" ", perp="⊥", parallel="∥", circ="°", iff="⇔", implies="⇒", langle="⟨", rangle="⟩", prod="∏", lbrace="{", rbrace="}")
FUN = ("min", "max", "sin", "cos", "tan", "cot", "ln", "exp", "log", "det", "arctan")
ACC = dict(bar="‾", hat="^", tilde="~", dot="˙", ddot="¨", vec="→")


def mathml(src, block=False):
    tok, i = [], 0

    def atom():
        nonlocal i
        t = tok[i]
        i += 1
        if t == "{":
            r = row("}")
            i += 1
            return r
        if t == "\\frac":
            a, b = atom(), atom()
            return f"<mfrac>{a}{b}</mfrac>"
        if t == "\\sqrt":
            return f"<msqrt>{atom()}</msqrt>"
        if t.startswith("\x01"):
            return f"<mtext>{esc(texts[int(t[1:])])}</mtext>"
        if t == "\\mathbf":
            a = tok[i]
            i += 1
            if a == "{":
                a = ""
                while tok[i] != "}":
                    a += SYM.get(tok[i][1:], tok[i])
                    i += 1
                i += 1
            return f'<mi mathvariant="bold">{esc(SYM.get(a[1:], a) if a[0] == chr(92) else a)}</mi>'
        if t[0] == "\\":
            n = t[1:]
            if n in ACC:
                return f'<mover accent="true">{atom()}<mo>{ACC[n]}</mo></mover>'
            if n in SYM:
                return f"<mi>{SYM[n]}</mi>"
            if n in FUN:
                return f'<mspace width=".15em"/><mi mathvariant="normal">{n}</mi>'
            if n in OPS:
                return '<mspace width="1em"/>' if n == "quad" else f"<mo>{OPS[n]}</mo>"
            if n == "left":
                a = nxt()
                r = row("\\right")
                i += 1
                return f'<mrow><mo stretchy="true">{esc(a)}</mo>{r}<mo stretchy="true">{esc(nxt())}</mo></mrow>'
            if n == "right":
                return f'<mo stretchy="true">{esc(nxt())}</mo>'
            if n in "{}|":
                return f"<mo>{n}</mo>"
            if n in ",; ":
                return '<mspace width=".25em"/>'
            raise ValueError("unknown \\" + n)
        if t[0].isdigit():
            return f"<mn>{t}</mn>"
        if t.isalpha():
            return f"<mi>{esc(t)}</mi>"
        if t in "+-" and (i < 2 or tok[i - 2] in ("(", "[", "{", "=", ",", "\\pm", "|")):
            return f'<mo form="prefix" lspace="0" rspace="0">{t.replace("-", "−")}</mo>'
        return f'<mo{" stretchy=" + chr(34) + "false" + chr(34) if t in "()[]|" else ""}>{esc(t.replace("-", "−").replace("*", "·"))}</mo>'

    def nxt():
        nonlocal i
        i += 1
        return tok[i - 1].replace("\\{", "{").replace("\\}", "}").replace(".", "")

    def row(end):
        nonlocal i
        out = []
        while i < len(tok) and tok[i] != end:
            big = tok[i] in ("\\sum", "\\prod")
            a = atom()
            sub = sup = None
            while i < len(tok) and tok[i] in "_^'":
                c = tok[i]
                i += 1
                if c == "'":
                    sup = "<mo>′</mo>"
                elif c == "_":
                    sub = atom()
                else:
                    sup = atom()
            if sub or sup:
                u = "munder mover munderover" if big and block else "msub msup msubsup"
                n = u.split()[2 if sub and sup else 0 if sub else 1]
                a = f"<{n}>{a}{sub or ''}{sup or ''}</{n}>"
            out.append(a)
        return f"<mrow>{''.join(out)}</mrow>"

    texts = []

    def keep(q):
        texts.append(q[1])
        return f" \x01{len(texts) - 1} "
    s2 = re.sub(r"\\(?:text|mathrm)\{([^}]*)\}", keep, src)
    tok = re.findall(r"\x01\d+|\\[a-zA-Z]+|\\[{},;| ]|\d+(?:[.,]\d+)?|[^\s]", s2)
    try:
        r = row(None)
    except (IndexError, ValueError) as e:
        ERR.append(f"formula {src!r}: {e}")
        return esc(src)
    return f'<math{" display=" + chr(34) + "block" + chr(34) if block else ""}>{r}</math>'


# ------------------------------------------------------------------ the pages
class Lang:
    def __init__(self, L):
        self.L, self.W = L, WORDS[L]
        self.base = "/docs/" if L == "en" else "/pl/docs/"
        self.data = json.load(open(os.path.join(HERE, "data", L + ".json"), encoding="utf-8"))
        self.pages, self.order = {}, []
        d = os.path.join(HERE, "content", L)
        for f in sorted(os.listdir(d)):
            if f.endswith(".md"):
                self.read(open(os.path.join(d, f), encoding="utf-8").read(), f)

    def read(self, text, f):
        for part in re.split(r"(?m)^=== ", text)[1:]:
            head, _, body = part.partition("\n")
            h = [x.strip() for x in head.split("|")] + ["", ""]
            body = body.strip()
            q = re.match(r"> (.+)\n?", body)
            if not q:
                ERR.append(f"{f}: {h[0]} – no summary")
                continue
            if h[0] in self.pages:
                ERR.append(f"{f}: {h[0]} twice")
            self.pages[h[0]] = dict(slug=h[0], title=h[1], words=h[2], sum=q[1], body=body[q.end():].strip(), secs=[])

    # the names of the interface
    def ui(self, s):
        out = []
        for p in s.split(" → "):
            if self.L == "en" and p in TRANS:
                out.append(TRANS[p].replace("&", ""))
            elif p in TRANS or p in SAME:
                out.append(p)
            else:
                ERR.append(f"{self.L} {self.at}: no such name in the program: {p!r}")
                out.append(p)
        return f'<b class="ui">{" → ".join(esc(x.rstrip("…") if len(out) > 1 else x) for x in out)}</b>'

    def cite(self, q):
        out = []
        for c in q[1].split(";"):
            k, _, where = c.strip().lstrip("@").partition(",")
            if k not in REFS:
                ERR.append(f"{self.L} {self.at}: no such reference {k}")
                continue
            if k not in self.refs:
                self.refs.append(k)
            n = self.refs.index(k) + 1
            out.append(f'<a class="cite" href="#ref-{n}">{n}</a>' + (f", {esc(where.strip())}" if where else ""))
        return "[" + "; ".join(out) + "]"

    def number(self, q):
        k = q[1]
        if k not in self.nums:
            ERR.append(f"{self.L} {self.at}: no equation or figure {k}")
            return "?"
        if k.startswith("fig:"):
            return f'<a href="#fig-{self.nums[k].rstrip("abcdef")}">{self.W["fig"]} {self.nums[k]}</a>'
        return f'<a href="#eq-{self.nums[k]}">({self.nums[k]})</a>'

    def count(self, p):
        """The numbers of the equations and figures of a page – before its text, which may refer to them."""
        self.nums, self.refs, self.n_eq, self.n_fig, self.n_tab, e, f = {}, [], 0, 0, 0, 0, 0
        for l in p["body"].split("\n"):
            if re.search(r"\$\$(?: \{[\w-]+\})?\s*$", l) and not l.strip() == "$$":
                e += 1
                if q := re.search(r"\$\$ \{([\w-]+)\}\s*$", l):
                    self.nums[q[1]] = str(e)
            if l.startswith("!["):
                f += 1
                N = re.findall(r"\]\(([\w:-]+)\)(?= !\[|$)", l.rstrip())
                for i, n in enumerate(N):
                    self.nums["fig:" + n.replace("svg:", "")] = str(f) + ("abcdefghijklmnopqrstuvwxyz"[i] if len(N) > 1 else "")

    def inline(self, s):
        keep = []
        def k(x):
            keep.append(x)
            return f"\x02{len(keep) - 1}\x02"
        s = re.sub(r"`([^`]+)`", lambda q: k(f"<code>{esc(q[1])}</code>"), s)
        s = re.sub(r"\$([^$]+)\$", lambda q: k(mathml(q[1])), s)
        s = re.sub(r"\{([^{}]+)\}", lambda q: k(self.ui(q[1])), s)
        if self.L == "pl":                        # no one-letter words at the ends of lines
            s = re.sub(r"(?<![\w`$])([aiouwzAIOUWZ]) (?=\S)", "\\1\u00a0", s)
        s = re.sub(r"\[(@[^\]]+)\]", lambda q: k(self.cite(q)), s)
        s = re.sub(r"\(@([\w:-]+)\)", lambda q: k(self.number(q)), s)
        s = esc(s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda q: self.link(q[1], q[2]), s)
        while "\x02" in s:
            s = re.sub(r"\x02(\d+)\x02", lambda q: keep[int(q[1])], s)
        return s

    def link(self, t, to):
        if to.startswith(("http", "/")):
            return f'<a href="{to}">{t}</a>'
        slug, _, sec = to.partition("#")
        LINKS.append((self.L, self.at, slug or self.at, sec))
        return f'<a href="{(self.base + slug + "/") if slug else ""}{"#" + sec if sec else ""}">{t}</a>'

    def picture(self, cap, name, label=""):
        """A picture of the program (img/<name>_<language>.webp) or a drawing (svg:<name> – figures.py) with its caption. Narrow ones keep their size;
        several in one line stand side by side – the widths by their shapes, so that the heights agree."""
        cap = self.inline(cap)
        alt = html.escape(text_of(cap))
        cap = (f"<b>{label}</b> " if label else "") + cap
        if name.startswith("svg:"):
            if name[4:] not in figures.FIGS:
                return ""
            return f'<figure>{figures.figure(name[4:], self.L, html.unescape(alt))}<figcaption>{cap}</figcaption></figure>'
        f = f"{name}_{self.L}.webp"
        if not os.path.exists(os.path.join(SITE, "docs", "img", f)):
            return ""
        USED.add(f)
        w, h = webp_size(os.path.join(SITE, "docs", "img", f))
        return (f'<figure style="--w:{w // 2 if w > 600 else w}px;--r:{w / h:.3f}"><a href="/docs/img/{f}"><img src="/docs/img/{f}" width="{w}" height="{h}" loading="lazy" alt="{alt}"></a>'
                f'<figcaption>{cap}</figcaption></figure>')

    def table(self, rows, head, cls=""):
        h = "".join(f"<th>{x}</th>" for x in head)
        b = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows)
        cap = ""
        if cls != "cmds":
            self.n_tab += 1
            cap, self.cap = f'<caption><b>{self.W["tab"]} {self.n_tab}.</b> {self.cap or self.sect}</caption>', ""
        return f'<div class="tab {cls}"><table>{cap}<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'

    def block(self, arg):
        D, W, a = self.data, self.W, arg.split()
        E = lambda s: esc(s).replace("|", "|<wbr>")
        if a[0] == "commands":
            out = []
            for g in dict.fromkeys(c["group"] for c in D["commands"]):
                i = "g-" + slug(g)
                self.toc.append((i, g))
                rows = [[f'<code id="{c["name"]}">{c["name"]}</code>', f'{E(c["doc"])}' + (f'<br><code class="use">{c["name"]} {E(c["usage"])}</code>' if c["usage"] else "")]
                        for c in D["commands"] if c["group"] == g]
                out.append(f'<h2 id="{i}">{esc(g)}</h2>' + self.table(rows, [W["command"], W["what"]], "cmds"))
            return "".join(out)
        if a[0] == "shortcuts":
            return self.table([[" · ".join(f"<kbd>{k}</kbd>" for k in c["keys"]), esc(c["doc"]), f'<a href="{self.base}commands/#{c["name"]}"><code>{c["name"]}</code></a>']
                               for c in D["commands"] if c["keys"]], [W["key"], W["what"], W["command"]])
        if a[0] == "params":
            return self.table([[esc(r[0]) + (f" [{esc(r[1])}]" if r[1] and len(r[1]) < 6 else ""), esc(r[2]) + (f"<br><em>{esc(r[1])}</em>" if len(r[1]) >= 6 else ""),
                                f"<code>{r[3]}</code>"] for r in D["params"][a[1]]], [W["name"], W["what"], W["word"]])
        if a[0] == "maps":
            return self.table([[esc(r[0]), esc(r[1]), f"<code>{r[2]}</code>"] for k in a[1:] for r in D["maps"][k]], [W["quantity"], W["unit"], W["word"]])
        if a[0] == "quants":
            return self.table([[esc(r[0]), esc(r[1]), f"<code>{r[2]}</code>"] for k in a[1:] for r in D["quants"][k]], [W["quantity"], W["unit"], W["word"]])
        if a[0] == "basis":
            return self.table([[esc(x) for x in r] for r in D["basis"][a[1]]], [W["quantity"], W["taken"], W["basis"]], "basis")
        if a[0] == "validation":
            t = open(os.path.join(ROOT, "validation", "validation_fem_en.md" if self.L == "en" else "walidacja_mes_pl.md"), encoding="utf-8").read()
            rows = [[esc(x.strip()) for x in l.strip("| \n").split("|")] for l in t.split("\n") if re.match(r"\| [A-Z]\d+ \|", l)]
            h = next(l for l in t.split("\n") if l.startswith("| N") or l.startswith("| Nr"))
            return self.table(rows, [esc(x.strip()) for x in h.strip("| \n").split("|")])
        ERR.append(f"{self.at}: unknown block {arg}")
        return ""

    def body(self, p):
        """The HTML of a page; fills its sections for the search."""
        self.at, self.toc = p["slug"], []
        self.cap, self.sect, no = "", esc(p["title"]), 0
        self.count(p)
        out, sec = [], dict(id="", title=p["title"], kind="concept", topics=[], text=[])
        p["secs"] = [sec]
        L = p["body"].split("\n")
        i = 0
        while i < len(L):
            l = L[i].rstrip()
            i += 1
            if not l:
                continue
            q = re.match(r"(##+) (.+?)(?: \{#([\w-]+)([^}]*)\})?$", l)
            if q:
                t = self.inline(q[2])
                plain = text_of(t)
                sid = q[3] or slug(plain)
                n = len(q[1])
                num = ""
                if n == 2:
                    no += 1
                    num = f'<span class="no">{p["no"]}.{no}</span>'
                self.sect = t
                out.append(f'<h{n} id="{sid}">{num}{t}<a class="anchor" href="#{sid}" aria-hidden="true" tabindex="-1">#</a></h{n}>')
                if n == 2:
                    self.toc.append((sid, f'{p["no"]}.{no} {plain}'))
                w = (q[4] or "").split()
                sec = dict(id=sid, title=plain, kind=w[0] if w and w[0] in KINDS else sec["kind"] if n > 2 else "concept", topics=w[1:] if w and w[0] in KINDS else w, text=[])
                if w and w[0] not in KINDS:
                    ERR.append(f"{self.L} {self.at}#{sid}: kind {w[0]!r}")
                p["secs"].append(sec)
                continue
            if l.startswith("@@"):
                h = self.block(l[2:])
            elif l.startswith("$$"):
                s = l[2:]
                while not re.search(r"\$\$(?: \{[\w-]+\})?\s*$", s):
                    s += " " + L[i]
                    i += 1
                self.n_eq += 1
                s = re.sub(r"\$\$(?: \{[\w-]+\})?\s*$", "", s)
                h = f'<div class="eq" id="eq-{self.n_eq}"><div>{mathml(s, True)}</div><span>({self.n_eq})</span></div>'
                out.append(h)
                continue
            elif l.startswith("^ "):
                self.cap = self.inline(l[2:])
                continue
            elif l.startswith("!["):
                self.n_fig += 1
                Q = re.findall(r"!\[(.*?)\]\(([\w:-]+)\)(?= !\[|$)", l)
                f = [self.picture(*q, label=(f'{self.W["fig"]} {self.n_fig}{chr(97 + j)}.' if len(Q) > 1 else f'{self.W["fig"]} {self.n_fig}.')) for j, q in enumerate(Q)]
                if len(f) != l.count("![") or not all(f):
                    ERR.append(f"{self.L} {self.at}: pictures {l[:80]}")
                    continue
                out.append(f'<div class="figs" id="fig-{self.n_fig}">{"".join(f)}</div>' if len(f) > 1 else f[0].replace("<figure", f'<figure id="fig-{self.n_fig}"', 1))
                continue
            elif l.startswith("|"):
                rows = [l]
                while i < len(L) and L[i].startswith("|"):
                    rows.append(L[i].rstrip())
                    i += 1
                c = [[self.inline(x.strip()) for x in r.strip("|").split(" | ")] for r in (r.strip() for r in rows) if not re.match(r"\|[\s|:-]+$", r)]
                if len({len(r) for r in c}) > 1:
                    ERR.append(f"{self.L} {self.at}: a table with rows of different lengths: {rows[0]}")
                h = self.table([[x.strip("| ") for x in r] for r in c[1:]], [x.strip("| ") for x in c[0]])
            elif re.match(r"(- |\d+\. )", l):
                ol = l[0] != "-"
                items = [re.sub(r"^(- |\d+\. )", "", l)]
                while i < len(L) and (re.match(r"(- |\d+\. )", L[i]) or L[i].startswith("  ")):
                    if L[i].startswith("  "):
                        items[-1] += " " + L[i].strip()
                    else:
                        items.append(re.sub(r"^(- |\d+\. )", "", L[i]))
                    i += 1
                n = "ol" if ol else "ul"
                h = f"<{n}>" + "".join(f"<li>{self.inline(x.strip())}</li>" for x in items) + f"</{n}>"
            elif l.startswith("> "):
                s = [l[2:]]
                while i < len(L) and L[i].startswith("> "):
                    s.append(L[i][2:].rstrip())
                    i += 1
                h = f'<p class="note"><b>{self.W["note"]}</b> {self.inline(" ".join(s))}</p>'
            elif l.startswith("```"):
                s = []
                while not L[i].startswith("```"):
                    s.append(L[i])
                    i += 1
                i += 1
                h = f'<pre><code>{esc(chr(10).join(s))}</code></pre>'
            else:
                s = [l]
                while i < len(L) and L[i].strip() and not re.match(r"(#|\||- |\d+\. |> |@@|\$\$|!\[|```)", L[i]):
                    s.append(L[i].rstrip())
                    i += 1
                h = f"<p>{self.inline(' '.join(s))}</p>"
            out.append(h)
            if not (l.startswith("@@commands") or l.startswith("@@shortcuts")):
                sec["text"].append(text_of(h))
        if self.refs:
            out.append(f'<h2 class="refs" id="references">{self.W["refs"]}</h2><ol class="refs">' + "".join(f'<li id="ref-{n + 1}">{self.ref(k)}</li>' for n, k in enumerate(self.refs)) + "</ol>")
        return "\n".join(out)

    def ref(self, k):
        r = REFS[k]
        t = r if isinstance(r, str) else r[self.L]
        t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", esc(t))
        return re.sub(r"doi:(\S+[^\s.])", r'<a href="https://doi.org/\1">doi:\1</a>', t)


def text_of(h):
    h = re.sub(r"<caption>.*?</caption>|\[(?:<a class=\"cite\".*?)\]", "", h, flags=re.S)
    h = re.sub(r"<math.*?</math>", lambda q: re.sub("<[^>]+>", "", q[0]), h, flags=re.S)
    h = re.sub(r"</(td|th|li|p|tr|h\d)>|<br>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()


def slug(s):
    s = s.lower().translate(str.maketrans("ąćęłńóśźż", "acelnoszz"))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def webp_size(f):
    b = open(f, "rb").read(40)
    if b[12:16] == b"VP8 ":
        return int.from_bytes(b[26:28], "little") & 0x3fff, int.from_bytes(b[28:30], "little") & 0x3fff
    if b[12:16] == b"VP8L":
        n = int.from_bytes(b[21:25], "little")
        return (n & 0x3fff) + 1, ((n >> 14) & 0x3fff) + 1
    return int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1


LINKS = []
REFS = json.load(open(os.path.join(HERE, "content", "refs.json"), encoding="utf-8"))
TRANS = {k: v for k, v in json.load(open(os.path.join(ROOT, "kayenn_lang_en.json"), encoding="utf-8")).items() if isinstance(v, str)}
_src = open(os.path.join(ROOT, "kayenn.pyw"), encoding="utf-8").read()
SAME = set(re.findall(r'"([^"\n]{1,80})"', _src))


def tree_html(G, tree, cur):
    """The contents: groups (details) with pages; the group of the current page open."""
    def node(x):
        if isinstance(x, str):
            p = G.pages[x]
            c = ' aria-current="page"' if x == cur else ""
            return f'<li><a href="{G.base}{x}/"{c}><span class="no">{p["no"]}</span><span>{esc(p["title"])}</span></a></li>'
        inside = any(cur == y or (isinstance(y, dict) and cur in y["items"]) for y in x["items"])
        k = slug(x["en"])
        return (f'<li><details data-k="{k}"{" open" if inside else ""}><summary>{f'<span class="no">{x["no"]}</span>' if "no" in x else ""}{esc(x[G.L])}</summary><ul>' + "".join(node(y) for y in x["items"]) + "</ul></details></li>")
    return "<ul>" + "".join(node(x) for x in tree) + "</ul>"


def numbered(tree):
    """page → its number: chapter.page, the pages counted through the subgroups of the chapter."""
    return {s: f"{c}.{n}" for c, x in enumerate(tree, 1) for n, s in enumerate(flat([x]), 1)}


def flat(tree):
    for x in tree:
        if isinstance(x, str):
            yield x
        else:
            yield from flat(x["items"])


def crumbs(G, tree, cur):
    def find(t, path):
        for x in t:
            if x == cur:
                return path
            if isinstance(x, dict) and (r := find(x["items"], path + [x[G.L]])) is not None:
                return r
    return find(tree, []) or []


def main():
    tree = json.load(open(os.path.join(HERE, "content", "tree.json"), encoding="utf-8"))
    order = list(flat(tree))
    Gs = {L: Lang(L) for L in ("en", "pl")}
    for L, G in Gs.items():
        for s in order:
            if s not in G.pages:
                ERR.append(f"{L}: no page {s}")
        for s in G.pages:
            if s not in order:
                ERR.append(f"{L}: {s} is not in tree.json")
    if any("no page" in e for e in ERR) and "--part" not in sys.argv:
        print("\n".join(ERR))
        return 1
    for G in Gs.values():
        for s, n in numbered(tree).items():
            if s in G.pages:
                G.pages[s]["no"] = n
    for c, x in enumerate(tree, 1):
        x["no"] = c
    tpl = open(os.path.join(HERE, "page.html"), encoding="utf-8").read()
    want = set()
    ver = str(int(os.path.getmtime(os.path.join(SITE, "docs", "docs.css"))) % 10 ** 7 + int(os.path.getmtime(os.path.join(SITE, "docs", "docs.js"))) % 10 ** 7)

    def part(t, G):
        return [x if isinstance(x, str) else dict(x, items=part(x["items"], G)) for x in t if isinstance(x, dict) or x in G.pages]
    for L, G in Gs.items():
        W, t = G.W, part(tree, G)
        seq = list(flat(t))
        out = os.path.join(SITE, *([] if L == "en" else ["pl"]), "docs")
        for n, s in enumerate(seq):
            p = G.pages[s]
            b = G.body(p)
            toc = "" if len(G.toc) < 2 else f'<nav class="toc" aria-label="{W["here"]}"><b>{W["here"]}</b><ul>' + "".join(f'<li><a href="#{i}">{esc(x)}</a></li>' for i, x in G.toc) + "</ul></nav>"
            go = ""
            for k, c in ((n - 1, "prev"), (n + 1, "next")):
                if 0 <= k < len(seq):
                    go += f'<a class="{c}" rel="{c}" href="{G.base}{seq[k]}/"><small>{W[c]}</small>{esc(G.pages[seq[k]]["title"])}</a>'
            first = s == order[0]
            path = "" if first else s + "/"
            r = dict(L=L, TITLE=esc(p["title"]), NO=p["no"], SUM=esc(text_of(G.inline(p["sum"]))), SUMH=G.inline(p["sum"]), TREE=tree_html(G, t, s), BODY=b, TOC=toc, GO=go, BASE=G.base,
                     PATH=path, OTHER=(WORDS and ("/pl/docs/" if L == "en" else "/docs/")) + path, CRUMBS="".join(f"<span>{esc(x)}</span>" for x in crumbs(G, tree, s)), V=ver,
                     HOMEURL="/" if L == "en" else "/pl/", VERSION=G.data["version"], **{"W_" + k.upper(): v for k, v in W.items()})
            h = re.sub(r"\[\[(\w+)\]\]", lambda q: r[q[1]], tpl)
            if first:
                h = h.replace(f'href="{G.base}{s}/"', f'href="{G.base}"')
            else:
                h = h.replace(f'href="{G.base}{order[0]}/"', f'href="{G.base}"')
            f = os.path.join(out, *([s] if not first else []), "index.html")
            want.add(f)
            write(f, h)
        # the data of the search: every section
        S = []
        for s in seq:
            p = G.pages[s]
            for c in p["secs"]:
                if c["id"] == "" and not c["text"]:
                    c["text"] = [text_of(G.inline(p["sum"]))]
                tx = " ".join(c["text"])
                if c["id"] == "":
                    tx = text_of(G.inline(p["sum"])) + " " + tx if not tx.startswith(text_of(G.inline(p["sum"]))) else tx
                S.append([s if s != order[0] else "", c["id"], p["title"], c["title"], KINDS.index(c["kind"]), " ".join(c["topics"]), tx, p["words"] if c["id"] == "" else ""])
        for c in G.data["commands"]:
            S.append(["commands", c["name"], G.pages["commands"]["title"] if "commands" in G.pages else "", c["name"], 6, "", c["doc"], ""])
        q = json.load(open(os.path.join(HERE, "content", "ask.json"), encoding="utf-8"))
        f = os.path.join(SITE, "docs", f"search_{L}.js")
        write(f, "window.KDOCS=" + json.dumps(dict(base=G.base, s=S, ask=dict(q["common"], **q[L])), ensure_ascii=False, separators=(",", ":")) + ";")
        print(L, len(seq), "pages,", len(S), "sections,", sum(len(x[6].split()) for x in S), "words,", os.path.getsize(f) // 1024, "KB of the search")
    ids = {(L, s): {c["id"] for c in G.pages[s]["secs"]} | ({c["name"] for c in G.data["commands"]} if s == "commands" else set()) for L, G in Gs.items() for s in G.pages}
    for L, at, s, sec in LINKS:
        if (L, s) not in ids:
            ERR.append(f"{L} {at}: a link to {s}, which is not there")
        elif sec and sec not in ids[(L, s)]:
            ERR.append(f"{L} {at}: a link to {s}#{sec}, which is not there")
    for s in order:                               # both languages – the same sections
        if all(s in G.pages for G in Gs.values()):
            a, b = ([(c["id"], c["kind"], " ".join(c["topics"])) for c in Gs[L].pages[s]["secs"]] for L in ("en", "pl"))
            if a != b:
                ERR.append(f"{s}: sections differ: {[x for x in a if x not in b]} / {[x for x in b if x not in a]}")
    for d in ("docs", os.path.join("pl", "docs")):      # pages of removed slugs
        for r, _, fs in os.walk(os.path.join(SITE, d)):
            for f in fs:
                if f == "index.html" and os.path.join(r, f) not in want:
                    os.remove(os.path.join(r, f))
                    if not os.listdir(r):
                        os.rmdir(r)
    urls = [u + ("" if s == order[0] else s + "/") for u in ("https://kayenn.org/docs/", "https://kayenn.org/pl/docs/") for s in order]
    write(os.path.join(SITE, "sitemap.xml"), '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
          "".join(f"<url><loc>{u}</loc></url>\n" for u in ["https://kayenn.org/", "https://kayenn.org/pl/"] + urls) + "</urlset>\n")
    print("\n".join(sorted(set(ERR))) or "no errors")
    return 1 if ERR else 0


def write(f, s):
    os.makedirs(os.path.dirname(f), exist_ok=True)
    if not os.path.exists(f) or open(f, encoding="utf-8").read() != s:
        open(f, "w", encoding="utf-8", newline="\n").write(s)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
