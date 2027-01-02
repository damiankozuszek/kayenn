/* The documentation: the tree, the contents of the page and the search. The search runs in the browser – nothing is sent anywhere.
   It reads a question in two steps: what it is about (the topics of ask.json) and what is asked (ways, how to, where, how calculated, limits …);
   then it composes the answer from the sections of the documentation, which carry their topics and their kind. */
(() => {
  "use strict";
  const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)];
  const store = (k, v) => { try { if (v === undefined) return sessionStorage.getItem(k); sessionStorage.setItem(k, v); } catch (e) { return null; } };

  // ---------------------------------------------------------------- the tree
  const side = $("#side"), open = new Set(JSON.parse(store("kd-open") || "[]")), shut = new Set(JSON.parse(store("kd-shut") || "[]"));
  for (const d of $$("details[data-k]", side)) {
    const own = !!$("[aria-current]", d);
    if (open.has(d.dataset.k)) d.open = true; else if (!own) d.open = false;
    d.addEventListener("toggle", () => { open[d.open ? "add" : "delete"](d.dataset.k); store("kd-open", JSON.stringify([...open])); });
  }
  const at = store("kd-scroll"), cur = $("[aria-current]", side);
  if (at !== null) side.scrollTop = +at;
  if (cur) { const r = cur.getBoundingClientRect(), b = side.getBoundingClientRect(); if (r.top < b.top + 80 || r.bottom > b.bottom - 20) side.scrollTop += r.top - b.top - b.height / 3; }
  addEventListener("pagehide", () => store("kd-scroll", side.scrollTop));
  const burger = $(".burger"), menu = on => { document.body.classList.toggle("menu", on); burger.setAttribute("aria-expanded", on); };
  burger.addEventListener("click", () => menu(!document.body.classList.contains("menu")));
  $("main").addEventListener("click", () => menu(false));
  $(".top .lang").addEventListener("click", e => {
    try { localStorage.setItem("kayenn-lang", e.currentTarget.dataset.lang); } catch (x) { }
    const q = box.value.trim(); if (q) e.currentTarget.search = "?q=" + encodeURIComponent(q);
  });

  // ---------------------------------------------------------------- where the reader is on the page
  const toc = $$(".toc a"), heads = toc.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1))));
  if (toc.length) {
    const mark = () => { let n = 0; heads.forEach((h, i) => { if (h && h.getBoundingClientRect().top < 130) n = i; }); toc.forEach((a, i) => a.classList.toggle("on", i === n)); };
    addEventListener("scroll", mark, { passive: true }); mark();
  }

  // ---------------------------------------------------------------- the search
  const PL = window.KLANG === "pl", KIND = ["way", "howto", "where", "concept", "algo", "limit", "ref"];
  const norm = s => s.toLowerCase().replace(/ł/g, "l").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[ₐ-ₜ₀-₉]/g, c => c.normalize("NFKC"));
  const words = s => norm(s).match(/[a-z0-9]+|[α-ω]+/g) || [];
  const END_PL = ["owaniami", "owaniach", "owania", "owaniu", "owanie", "owaniem", "owan", "eniami", "eniach", "enia", "eniu", "enie", "eniem", "aniami", "ania", "aniu", "anie", "aniem",
    "osciami", "osciach", "osci", "oscia", "osc", "owego", "owych", "owymi", "owym", "owej", "owa", "owe", "owy", "nego", "nych", "nymi", "nym", "nej", "iego", "iemu", "ami", "ach", "iem", "ego",
    "emu", "ych", "ymi", "imi", "ich", "iej", "iach", "iami", "om", "ow", "em", "ie", "ia", "iu", "ii", "ej", "ym", "im", "ac", "ic", "yc", "na", "ne", "ny", "a", "e", "i", "o", "u", "y"];
  const END_EN = ["ations", "ation", "ating", "ated", "ates", "ate", "ings", "ing", "ments", "ment", "ness", "edly", "ies", "ied", "ers", "ed", "es", "er", "ly", "s", "e", "y"];
  const stem = w => {
    if (w.length < 5 || /\d/.test(w)) return w.length === 4 && !PL && w.endsWith("s") ? w.slice(0, 3) : w;
    for (const e of PL ? END_PL : END_EN) if (w.endsWith(e) && w.length - e.length >= (PL ? 4 : 3)) return w.slice(0, -e.length);
    return w;
  };
  const near = (a, b, m) => {                                    // the distance of typing errors, at most m
    if (Math.abs(a.length - b.length) > m) return 9;
    let p = [...Array(b.length + 1).keys()], pp = null;
    for (let i = 1; i <= a.length; i++) {
      const c = [i]; let best = i;
      for (let j = 1; j <= b.length; j++) {
        c[j] = Math.min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (a[i - 1] !== b[j - 1]));
        if (pp && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) c[j] = Math.min(c[j], pp[j - 2] + 1);
        best = Math.min(best, c[j]);
      }
      if (best > m) return 9;
      pp = p; p = c;
    }
    return p[b.length];
  };

  let D = null, wait = null;
  const load = () => wait || (wait = new Promise((ok, no) => {
    const s = document.createElement("script");
    s.src = `/docs/search_${window.KLANG}.js?v=${window.KVER}`; s.onload = () => { D = index(window.KDOCS); ok(); }; s.onerror = no; document.head.append(s);
  }));

  function index(K) {
    const S = K.s.map(([slug, id, page, title, kind, topics, text, more]) => ({ slug, id, page, title, kind: KIND[kind], topics: topics ? topics.split(" ") : [], text, more }));
    const inv = new Map(), F = [3.2, 1.5, 1], len = [0, 0, 0];
    S.forEach((s, n) => {
      s.f = [s.title, s.id ? s.page : s.page + " " + s.more, s.text].map(words).map(w => w.map(stem));
      s.f.forEach((w, k) => {
        len[k] += w.length;
        for (const t of w) { let e = inv.get(t); if (!e) inv.set(t, e = new Map()); let q = e.get(n); if (!q) e.set(n, q = [0, 0, 0]); q[k]++; }
      });
    });
    const A = K.ask, rx = s => new RegExp(s);
    const top = Object.entries(A.topics).map(([id, t]) => ({ id, name: t[0], rx: rx("(?:^|[^a-z0-9])(?:" + t[1] + ")"), up: t[2] || "" }));
    const syn = new Map();
    for (const g of A.syn) { const w = g.split(" ").map(x => stem(norm(x))); for (const x of w) syn.set(x, [...(syn.get(x) || []), ...w.filter(y => y !== x)]); }
    return { K, S, inv, F, avg: len.map(x => x / S.length), top, syn, stop: new Set(A.stop.split(" ")), int: A.intents.map(([k, r]) => [k, rx(r)]), say: A.say };
  }

  function read(q) {                                             // what the question is about and what is asked
    const n = norm(q).replace(/\s+/g, " ").trim(), T = D.top.filter(t => t.rx.test(n));
    const over = new Set(T.flatMap(t => t.up ? t.up.split(" ") : []));           // a narrower topic replaces a wider one
    const kind = (D.int.find(([, r]) => r.test(n)) || [""])[0];
    return { n, kind, top: T.filter(t => !over.has(t.id)) };
  }

  function rank(q, R, live) {
    const W = words(q), last = W[W.length - 1], terms = new Map();
    const put = (t, w) => terms.set(t, Math.max(w, terms.get(t) || 0));
    const use = W.filter(w => !D.stop.has(w));
    for (const w of use.length ? use : W) {
      const t = stem(w);
      if (D.inv.has(t)) put(t, 1);
      for (const s of D.syn.get(t) || []) if (D.inv.has(s)) put(s, .55);
      if (live && w === last && w.length > 2) { let n = 0; for (const v of D.inv.keys()) if (v !== t && v.startsWith(t) && n++ < 25) put(v, .5); }
      else if (!D.inv.has(t) && t.length > 3) {
        const m = t.length > 7 ? 2 : 1; let b = m, got = [];
        for (const v of D.inv.keys()) { const d = near(t, v, m); if (d < b) { b = d; got = [v]; } else if (d === b) got.push(v); }
        got.slice(0, 4).forEach(v => put(v, .7));
      }
    }
    const score = new Float64Array(D.S.length), hit = new Int32Array(D.S.length), N = D.S.length;
    for (const [t, w] of terms) {
      const e = D.inv.get(t); if (!e) continue;
      const idf = Math.log(1 + (N - e.size + .5) / (e.size + .5));
      for (const [n, f] of e) {
        let x = 0; for (let k = 0; k < 3; k++) if (f[k]) x += D.F[k] * f[k] / (1 - (k === 2 ? .7 : .3) + (k === 2 ? .7 : .3) * (D.S[n].f[k].length || 1) / (D.avg[k] || 1));
        score[n] += w * idf * x * 2.2 / (1.2 + x); hit[n]++;
      }
    }
    const ids = R.top.map(t => t.id), out = [];
    for (let n = 0; n < N; n++) {
      const s = D.S[n], c = ids.filter(x => s.topics.includes(x)).length;
      let v = score[n] * (.55 + .45 * hit[n] / Math.max(1, Math.min(terms.size, 6)));
      if (!v && !c) continue;
      v += c * 5 * (ids.length && c === ids.length ? 1.5 : 1);
      if (R.kind && s.kind === ({ ways: "way", how: "howto", where: "where", algo: "algo", limit: "limit", what: "concept" })[R.kind]) v *= 1.35;
      if (R.kind === "how" && (s.kind === "way" || s.kind === "where")) v *= 1.2;
      if (s.slug === "commands") v *= .45;
      if (!R.kind) v *= s.kind === "limit" ? .7 : s.id ? 1 : 1.25;
      if (R.kind === "limit" && s.kind === "limit") v *= 1.3;
      out.push([v, s, c]);
    }
    return { list: out.sort((a, b) => b[0] - a[0]), terms };
  }

  const esc = s => s.replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
  const url = s => D.K.base + (s.slug ? s.slug + "/" : "") + (s.id ? "#" + s.id : "");
  const first = s => {                                           // whole sentences from the beginning, enough of them to say something
    let t = ""; for (const p of s.text.split(/(?<=[.!?]) (?=\S)/)) { if (t.length > 90 || (t && t.length + p.length > 280)) break; t += (t ? " " : "") + p; }
    return t.length > 300 ? t.slice(0, 280).replace(/\s\S*$/, "") + " …" : t;
  };
  const snip = (s, terms) => {                                   // the sentence with the most of the words asked for
    const P = s.text.split(/(?<=[.!?]) (?=\S)/); let b = -1, at = 0;
    P.forEach((p, i) => { const w = new Set(words(p).map(stem)); let v = 0; for (const [t, x] of terms) if (w.has(t)) v += x; if (v > b + .01) { b = v; at = i; } });
    let t = P.slice(at, at + 2).join(" "); return t.length > 260 ? t.slice(0, 240).replace(/\s\S*$/, "") + " …" : t;
  };
  const light = (t, terms) => esc(t).replace(/[\p{L}\d]+/gu, w => { const s = stem(norm(w)); return terms.has(s) && s.length > 2 ? `<mark>${w}</mark>` : w; });
  const from = s => `<span class="from">${esc(s.id ? s.page : D.say.page)}</span>`;
  const fill = (t, o) => t.replace(/\{(\w+)\}/g, (_, k) => o[k]);
  const item = (s, t) => `<li><a class="t" href="${url(s)}">${esc(s.title)}</a>${from(s)}<p>${t}</p></li>`;

  function answer(q, live) {
    const R = read(q), { list, terms } = rank(q, R, live), Y = D.say, ids = R.top.map(t => t.id), name = R.top.map(t => t.name).join(", ");
    const used = new Set(); let h = "";
    const about = k => {                                         // the sections of a kind about all the topics, in the order of the documentation
      if (!ids.length) return [];
      let r = D.S.filter(s => k.includes(s.kind) && ids.every(x => s.topics.includes(x)));
      if (!r.length && ids.length > 1) r = D.S.filter(s => k.includes(s.kind) && s.topics.includes(ids[0]));
      return r;
    };
    const steps = (L, head) => { L.forEach(s => used.add(s)); h += `<p class="sum">${head}</p><ol class="ways">` + L.map(s => item(s, esc(first(s)))).join("") + "</ol>"; };
    const box1 = (s, head) => { used.add(s); h += (head ? `<p class="sum">${head}</p>` : "") + `<div class="best"><a class="t" href="${url(s)}">${esc(s.title)}</a>${from(s)}<p>${esc(s.text.length > 520 ? s.text.slice(0, 500).replace(/\s\S*$/, "") + " …" : s.text)}</p></div>`; };
    const W = about(["way"]).sort((a, b) => a.topics.length - b.topics.length);   // the ways meant for this very thing first
    if (list.length || W.length) {
      const A = about(["algo"]), best = list.length ? list[0][1] : null;
      if (R.kind === "ways" && W.length > 1) steps(W, fill(Y.ways, { n: W.length, x: esc(name) }));
      else if (R.kind === "algo" && A.length) {
        const o = new Map(list.map(([v, s]) => [s, v]));
        steps(A.sort((a, b) => (o.get(b) || 0) - (o.get(a) || 0)).slice(0, 5), fill(Y.algo, { x: esc(name) }));
      } else if (R.kind === "limit") {
        if (best) box1(best, Y.best);
        const L = about(["limit"]).filter(s => !used.has(s)).slice(0, 3);
        if (L.length) { h += `<h2>${Y.limits}</h2><ul class="hits">` + L.map(s => { used.add(s); return item(s, esc(first(s))); }).join("") + "</ul>"; }
      } else if (best && (R.kind || words(q).length > 2)) {
        box1(best, R.kind ? Y.best : "");
        if (W.length > 1 && R.kind !== "what") { const L = W.filter(s => !used.has(s)).slice(0, 5); if (L.length) { h += `<h2>${fill(Y.also, { x: esc(name) })}</h2><ul class="hits">` + L.map(s => { used.add(s); return item(s, esc(first(s))); }).join("") + "</ul>"; } }
      }
      const H = list.filter(([, s]) => !used.has(s)).slice(0, h ? 8 : 14);
      if (H.length) h += (h ? `<h2>${Y.more}</h2>` : "") + '<ul class="hits">' + H.map(([, s]) => item(s, light(snip(s, terms), terms))).join("") + "</ul>";
    } else h = `<p class="sum">${Y.none}</p>`;
    if (!list.length) h += `<ul class="try">` + Y.try.map(t => `<li><a href="?q=${encodeURIComponent(t)}">${esc(t)}</a></li>`).join("") + "</ul>";
    return { html: `<h1>${esc(q)}</h1>` + h, read: R, list };
  }

  const box = $(".ask input"), out = $("#answer"), art = $("article"), toc1 = $(".toc");
  const show = async live => {
    const q = box.value.trim(), on = q.length > 1;
    if (on) { await load(); if (box.value.trim() !== q) return; out.innerHTML = answer(q, live).html; }
    out.hidden = !on; art.hidden = on; if (toc1) toc1.style.visibility = on ? "hidden" : "";
    const u = new URL(location.href); if (on) u.searchParams.set("q", q); else u.searchParams.delete("q");
    if (on) u.hash = ""; history.replaceState(null, "", u);
  };
  let t = 0;
  box.addEventListener("focus", () => load().catch(() => { }));
  box.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => { scrollTo(0, 0); show(true); }, 130); });
  $(".ask").addEventListener("submit", e => { e.preventDefault(); clearTimeout(t); scrollTo(0, 0); show(false).then(() => { if (matchMedia("(max-width:900px)").matches) { menu(false); box.blur(); } }); });
  box.addEventListener("keydown", e => { if (e.key === "Escape") { box.value = ""; show(); box.blur(); } });
  addEventListener("keydown", e => { if (e.key === "/" && !/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)) { e.preventDefault(); menu(true); box.focus(); box.select(); } });
  out.addEventListener("click", e => {                            // a hit on this very page: back to the article, to its section
    const a = e.target.closest("a"); if (!a || a.pathname !== location.pathname || !a.hash) return;
    e.preventDefault(); box.value = ""; show().then(() => { location.hash = a.hash; });
  });
  const q0 = new URLSearchParams(location.search).get("q");
  if (q0) { box.value = q0; show(false); }
  window.kdocs = { load, answer, read: q => read(q) };              // for the tests of the search
})();
