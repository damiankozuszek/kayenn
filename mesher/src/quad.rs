//! Quadrilaterals: pairs of triangles recombined (the best quadrilaterals first), then every element split into
//! quadrilaterals (a quadrilateral into 4, a triangle into 3 – an all-quad mesh); smoothing with a quality guard.

use crate::geom::*;
use crate::seq::{levels, pass};
use crate::tri::{ek, Mesh2, NONE};

/// An element: 3 or 4 nodes (the fourth NONE for a triangle), counter-clockwise, and its region.
pub type Elem = ([u32; 4], u32);

#[inline]
fn nn(e: &[u32; 4]) -> usize { if e[3] == NONE { 3 } else { 4 } }

/// The quality: a triangle – 4√3·A / Σl² (1 – equilateral); a quadrilateral – the smallest sine of its corner angles
/// (1 – a rectangle); ≤ 0 – inverted.
pub fn quality(p: &[V2], e: &[u32; 4]) -> f64 { quality_of(&|v| p[v as usize], e) }

/// The same for the positions given by a function.
#[inline]
fn quality_of(p: &impl Fn(u32) -> V2, e: &[u32; 4]) -> f64 {
    let n = nn(e);
    if n == 3 {
        let (a, b, c) = (p(e[0]), p(e[1]), p(e[2]));
        let ar = 0.5 * cross2(sub2(b, a), sub2(c, a));
        let s = dot2(sub2(b, a), sub2(b, a)) + dot2(sub2(c, b), sub2(c, b)) + dot2(sub2(a, c), sub2(a, c));
        if s <= 0.0 { return -1.0; }
        4.0 * 3f64.sqrt() * ar / s
    } else {
        let mut q = f64::INFINITY;
        for i in 0..4 {
            let o = p(e[i]);
            let a = sub2(p(e[(i + 1) % 4]), o);
            let b = sub2(p(e[(i + 3) % 4]), o);
            let la = dot2(a, a).sqrt();
            let lb = dot2(b, b).sqrt();
            if la <= 0.0 || lb <= 0.0 { return -1.0; }
            q = q.min(cross2(a, b) / (la * lb));
        }
        q
    }
}

/// The kept triangles of the mesh recombined into quadrilaterals: a matching of the triangle pairs – the best
/// quadrilaterals first (greedy), then augmenting paths pair the triangles left over (a pair is allowed when its
/// quadrilateral has the smallest corner sine above qmin); returns the elements (the remaining triangles too).
/// tri_reg – the regions left as triangles.
pub fn recombine(m: &Mesh2, qmin: f64, tri_reg: &[bool]) -> Vec<Elem> {
    let nt = m.t.len();
    let mut adj: Vec<Vec<(u32, f64)>> = vec![Vec::new(); nt];
    let quad_of = |t: u32, y: u32| -> Option<[u32; 4]> {
        let k = (0..3).find(|&k| m.nb[t as usize][k] == y)?;
        let (a, b) = m.edge(t, k);
        let p1 = m.t[t as usize][k];
        let wy = m.t[y as usize];
        let p2 = (0..3).map(|j| wy[j]).find(|&v| v != a && v != b)?;
        Some([p1, a, p2, b])
    };
    let mut cand: Vec<(f64, u32, u32)> = Vec::new();
    for t in 0..nt as u32 {
        if !m.alive[t as usize] { continue; }
        for k in 0..3 {
            let y = m.nb[t as usize][k];
            if y == NONE || !m.alive[y as usize] || m.reg[y as usize] != m.reg[t as usize] { continue; }
            if tri_reg.get(m.reg[t as usize] as usize).copied().unwrap_or(false) { continue; }
            let (a, b) = m.edge(t, k);
            if m.is_cons(a, b) { continue; }
            if let Some(q) = quad_of(t, y) {
                let qq = quality(&m.p, &q);
                if qq > qmin {
                    adj[t as usize].push((y, qq));
                    if y > t { cand.push((qq, t, y)); }
                }
            }
        }
    }
    cand.sort_by(|x, y| y.0.partial_cmp(&x.0).unwrap_or(std::cmp::Ordering::Equal));
    let mut mate = vec![NONE; nt];
    for &(_, t, y) in &cand {
        if mate[t as usize] == NONE && mate[y as usize] == NONE { mate[t as usize] = y; mate[y as usize] = t; }
    }
    // augmenting paths from every unmatched triangle (BFS, alternating; no blossoms – a heuristic)
    let mut seen = vec![0u32; nt];
    let mut par = vec![NONE; nt];
    let mut stamp = 0u32;
    for s0 in 0..nt as u32 {
        if !m.alive[s0 as usize] || mate[s0 as usize] != NONE || adj[s0 as usize].is_empty() { continue; }
        stamp += 1;
        seen[s0 as usize] = stamp;
        let mut q = std::collections::VecDeque::new();
        q.push_back((s0, 0u32));
        let mut end = NONE;
        'b: while let Some((u, depth)) = q.pop_front() {
            if depth > 40 { break; }
            for &(v, _) in &adj[u as usize] {
                if seen[v as usize] == stamp { continue; }
                seen[v as usize] = stamp;
                par[v as usize] = u;
                let w = mate[v as usize];
                if w == NONE { end = v; break 'b; }
                if seen[w as usize] == stamp { continue; }
                seen[w as usize] = stamp;
                par[w as usize] = v;
                q.push_back((w, depth + 1));
            }
        }
        if end == NONE { continue; }
        // flip along the path: an inner triangle v takes the outer u that reached it; u's old mate goes on
        let mut v = end;
        loop {
            let u = par[v as usize];
            let next = mate[u as usize];
            mate[u as usize] = v;
            mate[v as usize] = u;
            if u == s0 || next == NONE { break; }
            v = next;
        }
    }
    let mut out = Vec::new();
    for t in 0..nt {
        if !m.alive[t] { continue; }
        let y = mate[t];
        if y == NONE {
            let w = m.t[t];
            out.push(([w[0], w[1], w[2], NONE], m.reg[t]));
        } else if (t as u32) < y {
            if let Some(q) = quad_of(t as u32, y) { out.push((q, m.reg[t])); }
        }
    }
    out
}

/// Every element split into quadrilaterals: the edge midpoints (`fixed_mid` – given ones, on the constrained
/// edges) and the centre.
pub fn subdivide(p: &mut Vec<V2>, el: &[Elem], fixed_mid: &HashMap<(u32, u32), u32>) -> Vec<Elem> {
    let mut mids: HashMap<(u32, u32), u32> = HashMap::default();
    let mut out = Vec::with_capacity(el.len() * 4);
    for (e, r) in el {
        let n = nn(e);
        let mut m = [0u32; 4];
        for i in 0..n {
            let (a, b) = (e[i], e[(i + 1) % n]);
            let key = ek(a, b);
            m[i] = if let Some(&x) = fixed_mid.get(&key) { x } else if let Some(&x) = mids.get(&key) { x } else {
                let pa = p[a as usize];
                let pb = p[b as usize];
                p.push([(pa[0] + pb[0]) * 0.5, (pa[1] + pb[1]) * 0.5]);
                let x = (p.len() - 1) as u32;
                mids.insert(key, x);
                x
            };
        }
        let mut c = [0.0, 0.0];
        for i in 0..n { c[0] += p[e[i] as usize][0]; c[1] += p[e[i] as usize][1]; }
        p.push([c[0] / n as f64, c[1] / n as f64]);
        let o = (p.len() - 1) as u32;
        for i in 0..n {
            out.push(([e[i], m[i], o, m[(i + n - 1) % n]], *r));
        }
    }
    out
}

/// Smoothing: every free node moved to improve the worst element around it – the candidates: the area-weighted
/// centre of its elements, the centre of its neighbours, half steps to them; the best one taken when it is better.
pub fn smooth(p: &mut [V2], el: &[Elem], fixed: &[bool], iters: u32) {
    let mut adj: Vec<Vec<u32>> = vec![Vec::new(); p.len()];
    for (i, (e, _)) in el.iter().enumerate() {
        for j in 0..nn(e) { adj[e[j] as usize].push(i as u32); }
    }
    let list: Vec<u32> = (0..p.len()).filter(|&v| !fixed.get(v).copied().unwrap_or(true) && !adj[v].is_empty()).map(|v| v as u32).collect();
    let lev = levels(&list, p.len(), |k, f| for &i in &adj[list[k] as usize] { let e = &el[i as usize].0; for &u in &e[..nn(e)] { f(u); } });
    let best = |p: &[V2], k: usize| -> V2 {
        let v = list[k];
        let ids = &adj[v as usize];
        // the worst element around with the vertex at c
        let worst = |c: V2| ids.iter().map(|&i| quality_of(&|u| if u == v { c } else { p[u as usize] }, &el[i as usize].0)).fold(f64::INFINITY, f64::min);
        let old = p[v as usize];
        let mut s = [0.0, 0.0];
        let mut w = 0.0;
        let mut nbc = [0.0, 0.0];
        let mut nbn = 0.0;
        for &i in ids {
            let e = &el[i as usize].0;
            let n = nn(e);
            let mut c = [0.0, 0.0];
            let mut a = 0.0;
            for j in 0..n {
                let x = p[e[j] as usize];
                let y = p[e[(j + 1) % n] as usize];
                c[0] += x[0];
                c[1] += x[1];
                a += x[0] * y[1] - x[1] * y[0];
                if e[j] != v { nbc[0] += x[0]; nbc[1] += x[1]; nbn += 1.0; }
            }
            let a = (0.5 * a).abs().max(1e-300);
            s[0] += c[0] / n as f64 * a;
            s[1] += c[1] / n as f64 * a;
            w += a;
        }
        let c1 = [s[0] / w, s[1] / w];
        let c2 = [nbc[0] / nbn, nbc[1] / nbn];
        let mut best = (worst(old), old);
        for c in [c1, c2, [(old[0] + c1[0]) * 0.5, (old[1] + c1[1]) * 0.5], [(old[0] + c2[0]) * 0.5, (old[1] + c2[1]) * 0.5]] {
            let q = worst(c);
            if q > best.0 + 1e-9 { best = (q, c); }
        }
        best.1
    };
    for _ in 0..iters { if pass(p, &list, &lev, best) == 0 { break; } }
}
