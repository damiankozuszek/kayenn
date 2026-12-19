//! The triangulation of a curved face – a surface trimmed by loops of nodes.
//!
//! The loops in the (u, v) plane of the surface, the interior points in rows at the element size, a constrained
//! Delaunay triangulation of the periodic copies of them (a closed surface has no artificial seam), the triangles on
//! the inner side of the loops kept; then remeshed in space (splits, collapses, flips, smoothing with every node kept
//! on the surface) to triangles close to equilateral.

use crate::geom::{HashMap, HashSet};
use crate::bvh::Bvh;
use crate::geom::*;
use crate::kd::Kd;
use crate::surf::{curv_size, Surf};
use crate::tri::{ek, Mesh2, NONE};

const MAX_PTS: usize = 3_000_000;

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> f64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        (self.0 >> 11) as f64 / (1u64 << 53) as f64 - 0.5
    }
}

/// A sphere with its poles as far from the loops as possible.
fn turn_sphere(c: V3, r: f64, loops: &[Vec<u32>], pts: &[V3]) -> Surf {
    let mut dirs: Vec<V3> = Vec::new();
    for l in loops {
        for i in 0..l.len() {
            let (a, b) = (pts[l[i] as usize], pts[l[(i + 1) % l.len()] as usize]);
            for p in [a, lerp(a, b, 0.5)] { dirs.push(unit(sub(p, c))); }
        }
    }
    let mut best = (-1.0, [0.0, 0.0, 1.0]);
    for i in 0..200 {
        let z: f64 = 1.0 - (i as f64 + 0.5) / 200.0;
        let (s, co) = (i as f64 * 2.399963229728653).sin_cos();
        let w = (1.0 - z * z).sqrt();
        let d = [co * w, s * w, z];
        let m = dirs.iter().map(|q| 1.0 - dot(*q, d).abs()).fold(2.0, f64::min);
        if m > best.0 + 1e-9 { best = (m, d); }
    }
    Surf::Sphere { c, r, f: Frame::new(c, best.1) }
}

/// Positions 0…1 dividing a cumulated measure into n equal parts.
fn divide(cum: &[(f64, f64)], x: f64, j: &mut usize) -> f64 {
    while *j + 2 < cum.len() && cum[*j + 1].0 < x { *j += 1; }
    let (a, b) = (cum[*j], cum[*j + 1]);
    a.1 + (b.1 - a.1) * if b.0 > a.0 { ((x - a.0) / (b.0 - a.0)).clamp(0.0, 1.0) } else { 0.0 }
}

/// The triangles of a face: loops – indices into pts (the face on the left of a loop seen against the outer normal);
/// rev – the outer normal is −du × dv. Returns the new points and the triangles (new points numbered after pts; seen
/// from outside – counter-clockwise).
pub fn tess_face(surf: &Surf, loops: &[Vec<u32>], pts: &[V3], rev: bool, h: f64, af: f64, growth: f64)
                 -> Result<(Vec<V3>, Vec<[u32; 3]>), String> {
    let rev = rev != surf.swapped();
    let turned;
    let s = if let Surf::Sphere { c, r, .. } = surf { turned = turn_sphere(*c, *r, loops, pts); &turned } else { surf };
    let (per, org, poles) = (s.periods(), s.origin(), s.poles());
    let nb = pts.len();
    let at_pole = |v: f64| poles.iter().flatten().any(|&p| (v - p).abs() < 1e-7 * (1.0 + p.abs()));
    let red = |mut q: V2| -> V2 { for k in 0..2 { if per[k] > 0.0 { q[k] = org[k] + (q[k] - org[k]).rem_euclid(per[k]); } } q };
    let near = |d: f64, k: usize| if per[k] > 0.0 { d - per[k] * (d / per[k]).round() } else { d };
    // the loops in the plane of the parameters; a vertex can have several nodes (a pole)
    let mut node: Vec<(u32, V2)> = Vec::new();
    let mut by: HashMap<u32, Vec<usize>> = HashMap::default();
    let mut edges: Vec<(usize, usize, [i32; 2])> = Vec::new();
    let mut wind = 0i32;
    let mut touched = false;
    for l in loops {
        let n = l.len();
        if n < 3 { return Err("pętla krawędzi ściany jest zbyt krótka".into()); }
        let uv: Vec<V2> = l.iter().map(|&i| red(s.project(pts[i as usize], None))).collect();
        let mut node_of = |id: u32, q: V2| -> usize {
            let e = by.entry(id).or_default();
            for &j in e.iter() {
                let w: V2 = node[j].1;
                if (0..2).all(|k| near(w[k] - q[k], k).abs() < 1e-7 * (1.0 + per[k])) { return j; }
            }
            node.push((id, q));
            e.push(node.len() - 1);
            node.len() - 1
        };
        for i in 0..n {
            let j = (i + 1) % n;
            let (mut a, mut b) = (uv[i], uv[j]);
            let (pa, pb) = (at_pole(a[1]), at_pole(b[1]));
            touched |= pa || pb;
            if pa && pb { continue; }
            if pa { a[0] = b[0]; }
            if pb { b[0] = a[0]; }
            let (na, nc) = (node_of(l[i], a), node_of(l[j], b));
            let sh = [0, 1].map(|k| if per[k] > 0.0 { -((b[k] - a[k]) / per[k]).round() as i32 } else { 0 });
            wind += sh[0];
            edges.push((na, nc, sh));
        }
    }
    for &(a, b, sh) in &edges {                             // (the nodes joined across the period agree with the shifts)
        for k in 0..2 {
            if per[k] > 0.0 && (node[b].1[k] + sh[k] as f64 * per[k] - node[a].1[k]).abs() > 0.51 * per[k] {
                return Err("krawędź ściany niejednoznaczna".into());
            }
        }
    }
    // the ranges of the parameters
    let (mut lo, mut hi) = ([f64::INFINITY; 2], [f64::NEG_INFINITY; 2]);
    for (_, q) in &node { for k in 0..2 { lo[k] = lo[k].min(q[k]); hi[k] = hi[k].max(q[k]); } }
    for k in 0..2 { if per[k] > 0.0 { lo[k] = org[k]; hi[k] = org[k] + per[k]; } }
    let cone = matches!(s, Surf::Cone { .. });
    let mut pole_row = [None, None];
    for k in 0..2 {
        if let Some(p) = poles[k] {
            if !cone || wind != 0 || touched {
                pole_row[k] = Some(p);
                if k == 0 { lo[1] = p; } else { hi[1] = p; }
            }
        }
    }
    if !(hi[0] > lo[0]) || !(hi[1] > lo[1]) { return Err("ściana bez wymiaru".into()); }
    // a cone with its apex, a pole on the edge of the face: polar coordinates around it (the pole – one point)
    let polar = if cone || touched {
        let used = |k: usize| pole_row[k].filter(|&p| cone || node.iter().any(|(_, q)| (q[1] - p).abs() < 1e-7 * (1.0 + p.abs())));
        used(0).map(|p| (p, -1.0)).or(used(1).map(|p| (p, 1.0)))
    } else { None };
    let span = [hi[0] - lo[0], hi[1] - lo[1]];
    // the element size on the surface: the curvature, the edges (graded away from them)
    let mut bl: HashMap<u32, (f64, u32)> = HashMap::default();
    let mut bb = Bbox::empty();
    for l in loops {
        for i in 0..l.len() {
            let (a, b) = (l[i], l[(i + 1) % l.len()]);
            bb.add(pts[a as usize]);
            let d = dist(pts[a as usize], pts[b as usize]);
            for x in [a, b] { let e = bl.entry(x).or_insert((0.0, 0)); e.0 += d; e.1 += 1; }
        }
    }
    let (bp, bv): (Vec<V3>, Vec<f64>) = bl.iter().map(|(&i, &(l, n))| (pts[i as usize], l / n as f64)).unzip();
    let bkd = Kd::new(bp, bv);
    let ext = if loops.is_empty() { if let Surf::Nurbs(n) = s { n.scale } else { f64::INFINITY } } else { bb.diag() };
    let floor = match s { Surf::Cone { .. } | Surf::Nurbs(_) => (0.15 * h).min(0.1 * ext) * af, _ => 0.0 };
    let size = |q: V2, p: V3| -> f64 { bkd.min_graded(p, growth, curv_size(s.radius(q), h, af).max(floor).min(h)) };
    // the mean scales of u and v
    let ns = 48;
    let uat = |i: usize| lo[0] + span[0] * (i as f64 + 0.5) / ns as f64;
    let (mut su, mut sv) = (0.0, 0.0);
    for i in 0..ns {
        for j in 0..8 {
            let d = s.d2(uat(i), lo[1] + span[1] * (j as f64 + 0.5) / 8.0);
            su += norm(d.u) / (8 * ns) as f64;
            sv += norm(d.v) / (8 * ns) as f64;
        }
    }
    if !(su > 0.0) || !(sv > 0.0) { return Err("powierzchnia zdegenerowana".into()); }
    // the interior points: rows of v at about the height of an equilateral triangle, each divided by the size
    let mut new: Vec<V3> = Vec::new();
    let mut nuv: Vec<V2> = Vec::new();
    let step = |v: f64| -> f64 {
        (0..ns).step_by(4).map(|i| { let d = s.d2(uat(i), v); 0.87 * size([uat(i), v], d.p) / norm(d.v).max(1e-12 * sv) })
            .fold(f64::INFINITY, f64::min)
    };
    let mut cum = vec![(0.0, lo[1])];
    while cum.last().unwrap().1 < hi[1] {
        if cum.len() > 200_000 { return Err("zbyt drobny podział ściany".into()); }
        let (c0, v) = *cum.last().unwrap();
        let s0 = step(v);
        let st = s0.min(step((v + 0.5 * s0).min(hi[1]))).max(span[1] * 1e-6);
        let dv = 0.5 * st;
        let v1 = if v + dv > hi[1] - 1e-9 * span[1] { hi[1] } else { v + dv };
        cum.push((c0 + (v1 - v) / st, v1));
    }
    let tot = cum.last().unwrap().0;
    let nrow = (tot.round() as usize).max(if per[1] > 0.0 { 6 } else { 2 });
    let mut j = 0;
    let rows: Vec<f64> = (0..=nrow).map(|k| divide(&cum, tot * k as f64 / nrow as f64, &mut j)).collect();
    let mut pole_ids: Vec<u32> = Vec::new();
    for (k, &v) in rows.iter().enumerate() {
        if per[1] > 0.0 && k == nrow { break; }
        if per[1] == 0.0 && (k == 0 || k == nrow) {
            if let Some(pv) = pole_row[if k == 0 { 0 } else { 1 }] {      // a pole: one vertex, a row of nodes
                let pp = s.d2(lo[0], pv).p;
                let id = by.keys().copied().find(|&i| dist(pts[i as usize], pp) < 1e-7 * (1.0 + norm(pp))).unwrap_or_else(|| {
                    new.push(pp);
                    nuv.push([lo[0], pv]);
                    (nb + new.len() - 1) as u32
                });
                pole_ids.push(id);
                if polar.map_or(false, |p| p.0 == pv) { node.push((id, [lo[0], pv])); continue; }
                let i0 = if per[0] > 0.0 { 0 } else { 1 };
                for i in i0..12 { node.push((id, [lo[0] + span[0] * i as f64 / 12.0, pv])); }
            }
            continue;
        }
        let m = 96;
        let mut cum = vec![(0.0, lo[0])];
        for i in 0..m {
            let u = lo[0] + span[0] * (i as f64 + 0.5) / m as f64;
            let d = s.d2(u, v);
            cum.push((cum[i].0 + norm(d.u) * span[0] / m as f64 / size([u, v], d.p), lo[0] + span[0] * (i + 1) as f64 / m as f64));
        }
        let t = cum[m].0;
        let n = (t.round() as usize).max(if per[0] > 0.0 { 6 } else { 1 });
        if new.len() + n > MAX_PTS { return Err("zbyt drobny podział ściany".into()); }
        let off = if k % 2 == 0 { 0.25 } else { 0.75 };
        let mut j = 0;
        for i in 0..n {
            let u = divide(&cum, t * (i as f64 + off) / n as f64, &mut j);
            let p = s.d2(u, v).p;
            if let Some((_, d)) = bkd.nearest(p) { if d < 0.65 * size([u, v], p) { continue; } }
            new.push(p);
            nuv.push([u, v]);
            node.push(((nb + new.len() - 1) as u32, [u, v]));
        }
    }
    // the periodic copies, triangulated (a tiny shift of every node – the same in every copy – so that no four nodes
    // lie on one circle and the copies are triangulated alike)
    let mut rng = Rng(0x9E3779B97F4A7C15);
    let nn = node.len();
    let amp = 1e-6 * h.min(su * span[0]).min(sv * span[1]);
    let jit: Vec<V2> = (0..nn).map(|_| [rng.next() * amp, rng.next() * amp]).collect();
    let copies = |p: f64| -> Vec<i32> { if p > 0.0 { vec![-1, 0, 1] } else { vec![0] } };
    // a surface with a pole not on the edges: v stretched so that the plane is locally similar to the surface (the few
    // nodes of the rows near the pole are as far apart in u as in v – otherwise the circles of the flat triangles there
    // reach beyond the copies and the copies are not triangulated alike)
    let mut iso: Vec<(f64, f64)> = Vec::new();
    if polar.is_none() && per[0] > 0.0 && per[1] == 0.0 && pole_row.iter().any(|p| p.is_some()) {
        let ratio = |v: f64| -> f64 {
            let (mut a, mut b) = (0.0, 0.0);
            for i in (0..ns).step_by(4) { let d = s.d2(uat(i), v); a += norm(d.v); b += norm(d.u); }
            a / b.max(1e-9 * a)
        };
        iso.push((rows[0], 0.0));
        for k in 0..nrow {
            let (v0, dv, w0) = (rows[k], (rows[k + 1] - rows[k]) / 8.0, iso.last().unwrap().1);
            let w: Vec<f64> = (0..8).map(|i| ratio(v0 + (i as f64 + 0.5) * dv) * dv).collect();
            let tot: f64 = w.iter().sum();
            let pole = (k == 0 && pole_row[0].is_some()) || (k == nrow - 1 && pole_row[1].is_some());
            let f = if pole { (per[0] / 6.0 / tot).min(1.0) } else { 1.0 };
            let mut c = w0;
            for i in 0..8 { c += w[i] * f; iso.push((v0 + (i + 1) as f64 * dv, c)); }
        }
    }
    let vmap = |v: f64| -> f64 {
        let i = iso.partition_point(|x| x.0 <= v).clamp(1, iso.len() - 1);
        let (a, b) = (iso[i - 1], iso[i]);
        (a.1 + (b.1 - a.1) * ((v - a.0) / (b.0 - a.0)).clamp(0.0, 1.0)) * su
    };
    let (cu, cv) = (copies(if polar.is_some() { 0.0 } else { per[0] }), copies(per[1]));
    let place = |i: usize, a: i32, b: i32| -> V2 {
        let q = node[i].1;
        if let Some((pv, sg)) = polar {
            let r = (q[1] - pv).abs() * sv;
            if r < 1e-7 * sv * (1.0 + pv.abs()) { return [0.0, 0.0]; }
            let t = sg * (q[0] - lo[0]) * if per[0] > 0.0 { crate::surf::TAU / per[0] } else { 2.0 / span[0] };
            return [r * t.cos() + jit[i][0], r * t.sin() + jit[i][1]];
        }
        if !iso.is_empty() { return [(q[0] - org[0] + a as f64 * per[0]) * su + jit[i][0], vmap(q[1]) + jit[i][1]]; }
        [(q[0] - org[0] + a as f64 * per[0]) * su + jit[i][0], (q[1] - org[1] + b as f64 * per[1]) * sv + jit[i][1]]
    };
    let (mut l2, mut h2) = ([f64::INFINITY; 2], [f64::NEG_INFINITY; 2]);
    for i in 0..nn {
        for &a in &cu { for &b in &cv {
            let q = place(i, a, b);
            for k in 0..2 { l2[k] = l2[k].min(q[k]); h2[k] = h2[k].max(q[k]); }
        }}
    }
    let mut m = Mesh2::new(l2, h2);
    let mut mv: HashMap<(usize, i32, i32), u32> = HashMap::with_capacity_and_hasher(nn * cu.len() * cv.len(), Default::default());
    let mut back: Vec<usize> = vec![0; 3];
    for &a in &cu { for &b in &cv { for i in 0..nn {
        if i % 4096 == 0 && cancelled() { return Err(CANCELLED.into()); }
        let v = m.insert(place(i, a, b), m.hint, false, 0.0).map_err(|e| format!("podział ściany: {e}"))?;
        if v as usize >= back.len() { back.push(i); }
        mv.insert((i, a, b), v);
    }}}
    for &(a, b, sh) in &edges {
        let sh = if polar.is_some() { [0, 0] } else { sh };
        for &x in &cu { for &y in &cv {
            if let (Some(&p), Some(&q)) = (mv.get(&(a, x, y)), mv.get(&(b, x + sh[0], y + sh[1]))) { m.recover(p, q)?; }
        }}
    }
    let mut tr: Vec<[u32; 3]> = Vec::new();
    for t in 0..m.t.len() {
        if !m.alive[t] || m.t[t].iter().any(|&v| v < 3) { continue; }
        let c = m.centroid(t as u32);
        if polar.is_none() && per[0] > 0.0 && !(c[0] >= 0.0 && c[0] < per[0] * su) { continue; }
        if per[1] > 0.0 && !(c[1] >= 0.0 && c[1] < per[1] * sv) { continue; }
        let g = m.t[t].map(|v| node[back[v as usize]].0);
        if g[0] != g[1] && g[1] != g[2] && g[2] != g[0] { tr.push(g); }
    }
    // the triangles on the inner side of the loops
    let mut de: HashMap<(u32, u32), u32> = HashMap::with_capacity_and_hasher(tr.len() * 3, Default::default());
    for (i, t) in tr.iter().enumerate() {
        for k in 0..3 {
            if de.insert((t[k], t[(k + 1) % 3]), i as u32).is_some() { return Err("podział ściany niejednoznaczny".into()); }
        }
    }
    let dir: HashSet<(u32, u32)> = edges.iter().map(|&(a, b, _)| {
        let (a, b) = (node[a].0, node[b].0);
        if rev { (b, a) } else { (a, b) }
    }).collect();
    let mut inner = vec![dir.is_empty(); tr.len()];
    let mut stack: Vec<u32> = Vec::new();
    for e in &dir {
        let t = *de.get(e).ok_or("krawędź ściany bez trójkąta")?;
        if !inner[t as usize] { inner[t as usize] = true; stack.push(t); }
    }
    while let Some(t) = stack.pop() {
        let w = tr[t as usize];
        for k in 0..3 {
            let (a, b) = (w[k], w[(k + 1) % 3]);
            if dir.contains(&(a, b)) || dir.contains(&(b, a)) { continue; }
            if let Some(&y) = de.get(&(b, a)) { if !inner[y as usize] { inner[y as usize] = true; stack.push(y); } }
        }
    }
    for &(a, b) in &dir {
        if dir.contains(&(b, a)) { continue; }
        if let Some(&t) = de.get(&(b, a)) { if inner[t as usize] { return Err("wnętrze ściany nieokreślone".into()); } }
    }
    let tr: Vec<[u32; 3]> = tr.into_iter().zip(inner).filter(|x| x.1).map(|x| x.0).collect();
    if tr.is_empty() { return Err("ściana bez powierzchni".into()); }
    let mut r = Remesh::new(s, pts, new, nuv, tr, &dir);
    for id in pole_ids { r.fixed[id as usize] = true; }
    r.run(&size)?;
    let (x, mut t) = r.finish(nb);
    if rev { for q in t.iter_mut() { q.swap(1, 2); } }
    Ok((x, t))
}

/// The triangles of a face improved in space; every node stays on the surface, the edges of the face stay.
struct Remesh<'a> {
    s: &'a Surf,
    p: Vec<V3>, q: Vec<V2>, n: Vec<V3>, sz: Vec<f64>, fixed: Vec<bool>, vt: Vec<Vec<u32>>,
    t: Vec<[u32; 3]>, alive: Vec<bool>,
    b: HashSet<(u32, u32)>,
}

type Size<'b> = &'b dyn Fn(V2, V3) -> f64;

impl<'a> Remesh<'a> {
    fn new(s: &'a Surf, pts: &[V3], new: Vec<V3>, nuv: Vec<V2>, t: Vec<[u32; 3]>, dir: &HashSet<(u32, u32)>) -> Remesh<'a> {
        let nb = pts.len();
        let mut p = pts.to_vec();
        p.extend(new);
        let mut q: Vec<V2> = vec![[0.0; 2]; nb];
        q.extend(nuv);
        let mut vt = vec![Vec::new(); p.len()];
        for (i, w) in t.iter().enumerate() { for &v in w { vt[v as usize].push(i as u32); } }
        for i in 0..nb { if !vt[i].is_empty() { q[i] = s.project(p[i], None); } }
        let n = (0..p.len()).map(|i| if vt[i].is_empty() { [0.0; 3] } else { s.normal(q[i]) }).collect();
        Remesh { s, n, vt, alive: vec![true; t.len()], fixed: (0..p.len()).map(|i| i < nb).collect(), sz: vec![0.0; p.len()],
                 b: dir.iter().map(|&(a, b)| ek(a, b)).collect(), p, q, t }
    }
    fn corners(&self, w: [u32; 3]) -> [V3; 3] { w.map(|v| self.p[v as usize]) }
    fn tn(&self, w: [u32; 3]) -> V3 { let [a, b, c] = self.corners(w); cross(sub(b, a), sub(c, a)) }
    /// The cosine between a triangle and the surface at its nodes.
    fn cosn(&self, w: [u32; 3]) -> f64 {
        let m = add(add(self.n[w[0] as usize], self.n[w[1] as usize]), self.n[w[2] as usize]);
        let t = self.tn(w);
        let d = norm(m) * norm(t);
        if d > 0.0 { dot(m, t) / d } else { -1.0 }
    }
    /// 1 – equilateral, 0 – degenerate.
    fn qual(&self, w: [u32; 3]) -> f64 {
        let [a, b, c] = self.corners(w);
        let l = dot(sub(b, a), sub(b, a)) + dot(sub(c, b), sub(c, b)) + dot(sub(a, c), sub(a, c));
        if l > 0.0 { 2.0 * 3f64.sqrt() * norm(cross(sub(b, a), sub(c, a))) / l } else { 0.0 }
    }
    fn on_edge(&self, a: u32, b: u32) -> Vec<u32> {
        self.vt[a as usize].iter().copied().filter(|&t| self.t[t as usize].contains(&b)).collect()
    }
    fn set(&mut self, t: u32, w: [u32; 3]) {
        for v in self.t[t as usize] { self.vt[v as usize].retain(|&x| x != t); }
        self.t[t as usize] = w;
        for v in w { self.vt[v as usize].push(t); }
    }
    fn edges(&self) -> Vec<(u32, u32)> {
        let mut e = Vec::with_capacity(3 * self.t.len());
        for i in 0..self.t.len() {
            if self.alive[i] { let w = self.t[i]; e.extend([ek(w[0], w[1]), ek(w[1], w[2]), ek(w[2], w[0])]); }
        }
        e.sort_unstable();
        e.dedup();
        e
    }
    fn len(&self, a: u32, b: u32) -> f64 { dist(self.p[a as usize], self.p[b as usize]) }
    fn place(&mut self, v: u32, p: V3) {
        let v = v as usize;
        self.q[v] = self.s.project(p, Some(self.q[v]));
        self.p[v] = self.s.d2(self.q[v][0], self.q[v][1]).p;
        self.n[v] = self.s.normal(self.q[v]);
    }
    fn split(&mut self, a: u32, b: u32, size: Size) -> bool {
        let ts = self.on_edge(a, b);
        if ts.len() != 2 { return false; }
        let v = self.p.len() as u32;
        let m = lerp(self.p[a as usize], self.p[b as usize], 0.5);
        self.p.push(m);
        self.q.push(self.q[if self.n[a as usize] != [0.0; 3] { a } else { b } as usize]);
        self.n.push([0.0; 3]);
        self.vt.push(Vec::new());
        self.fixed.push(false);
        self.sz.push(0.0);
        self.place(v, m);
        let parts: Vec<[[u32; 3]; 2]> = ts.iter().map(|&t| {
            let w = self.t[t as usize];
            [w.map(|x| if x == b { v } else { x }), w.map(|x| if x == a { v } else { x })]
        }).collect();
        if dist(self.p[v as usize], m) > self.len(a, b) || parts.iter().flatten().any(|&x| self.cosn(x) < 0.2) {
            self.p.pop();
            self.q.pop();
            self.n.pop();
            self.vt.pop();
            self.fixed.pop();
            self.sz.pop();
            return false;
        }
        for (t, [x, y]) in ts.into_iter().zip(parts) {
            self.set(t, x);
            let i = self.t.len() as u32;
            self.t.push(y);
            self.alive.push(true);
            for k in y { self.vt[k as usize].push(i); }
        }
        self.sz[v as usize] = size(self.q[v as usize], self.p[v as usize]);
        true
    }
    /// The free vertex a moved into b; strict – only when the worst triangle around gets better.
    fn collapse(&mut self, a: u32, b: u32, maxl: f64, strict: bool) -> bool {
        if self.fixed[a as usize] { return false; }
        let ts = self.on_edge(a, b);
        if ts.len() != 2 { return false; }
        let around = |v: u32| -> HashSet<u32> {
            self.vt[v as usize].iter().flat_map(|&t| self.t[t as usize]).filter(|&x| x != v).collect()
        };
        if around(a).intersection(&around(b)).count() != 2 { return false; }
        let rest: Vec<u32> = self.vt[a as usize].iter().copied().filter(|t| !ts.contains(t)).collect();
        if rest.is_empty() { return false; }
        let (mut q0, mut q1) = (1.0f64, 1.0f64);
        for &t in &ts { q0 = q0.min(self.qual(self.t[t as usize])); }
        for &t in &rest {
            let w = self.t[t as usize].map(|x| if x == a { b } else { x });
            if self.cosn(w) < 0.5 { return false; }
            q0 = q0.min(self.qual(self.t[t as usize]));
            q1 = q1.min(self.qual(w));
            if w.iter().any(|&x| x != b && self.len(x, b) > maxl) { return false; }
        }
        if (q1 < 0.3 || strict) && q1 <= q0 { return false; }
        for t in ts {
            for v in self.t[t as usize] { self.vt[v as usize].retain(|&x| x != t); }
            self.alive[t as usize] = false;
        }
        for t in rest { let w = self.t[t as usize].map(|x| if x == a { b } else { x }); self.set(t, w); }
        true
    }
    fn flip(&mut self, a: u32, b: u32) -> bool {
        if self.b.contains(&ek(a, b)) { return false; }
        let ts = self.on_edge(a, b);
        if ts.len() != 2 { return false; }
        let w = self.t[ts[0] as usize];
        let k = (0..3).find(|&k| w[k] == a).unwrap();
        let (t0, t1) = if w[(k + 1) % 3] == b { (ts[0], ts[1]) } else { (ts[1], ts[0]) };      // (a, b, c), (b, a, d)
        let opp = |t: u32| self.t[t as usize].into_iter().find(|&x| x != a && x != b).unwrap();
        let (c, d) = (opp(t0), opp(t1));
        if c == d || !self.on_edge(c, d).is_empty() { return false; }
        let (x, y) = ([a, d, c], [d, b, c]);
        let (o0, o1) = (self.t[t0 as usize], self.t[t1 as usize]);
        let (c0, c1) = (self.cosn(o0).min(self.cosn(o1)), self.cosn(x).min(self.cosn(y)));
        if c1 < 0.2 || (c1 < 0.8 && c1 < c0) { return false; }
        let (q0, q1) = (self.qual(o0).min(self.qual(o1)), self.qual(x).min(self.qual(y)));
        if q1 <= q0 + 1e-9 && !(c0 < 0.5 && c1 > c0 + 0.2) { return false; }
        self.set(t0, x);
        self.set(t1, y);
        true
    }
    fn flips(&mut self, rounds: usize) -> usize {
        let mut n = 0;
        for _ in 0..rounds {
            let mut k = 0;
            for (a, b) in self.edges() { if self.flip(a, b) { k += 1; } }
            n += k;
            if k == 0 { break; }
        }
        n
    }
    fn smooth(&mut self) {
        for v in 0..self.p.len() {
            if self.fixed[v] || self.vt[v].is_empty() { continue; }
            let ts = self.vt[v].clone();
            let (mut c, mut w) = ([0.0; 3], 0.0);
            for &t in &ts {
                let k = self.t[t as usize];
                let [x, y, z] = self.corners(k);
                let s: f64 = k.iter().map(|&i| self.sz[i as usize]).sum::<f64>().max(1e-300);
                let a = norm(self.tn(k)) / (s * s);                 // the area in the units of the size
                c = add(c, mul(add(add(x, y), z), a / 3.0));
                w += a;
            }
            if !(w > 0.0) { continue; }
            let old = (self.p[v], self.q[v], self.n[v]);
            let worst = |r: &Self| ts.iter().map(|&t| {
                let w = r.t[t as usize];
                let c = r.cosn(w);
                if c < 0.5 { c - 1.0 } else { r.qual(w) }
            }).fold(f64::INFINITY, f64::min);
            let q0 = worst(self);
            self.place(v as u32, mul(c, 1.0 / w));
            let q1 = worst(self);
            if (q1 < 0.6 && q1 < q0) || dist(self.p[v], old.0) > 2.0 * self.sz[v] {
                self.p[v] = old.0;
                self.q[v] = old.1;
                self.n[v] = old.2;
            }
        }
    }
    fn sizes(&mut self, size: Size) {
        for v in 0..self.p.len() { if !self.vt[v].is_empty() { self.sz[v] = size(self.q[v], self.p[v]); } }
    }
    fn run(&mut self, size: Size) -> Result<(), String> {
        self.sizes(size);
        for it in 0..8 {
            if cancelled() { return Err(CANCELLED.into()); }
            for (a, b) in self.edges() {
                let t = 0.5 * (self.sz[a as usize] + self.sz[b as usize]);
                if !self.b.contains(&(a, b)) && self.len(a, b) > 1.4 * t { self.split(a, b, size); }
            }
            for (a, b) in self.edges() {
                if self.vt[a as usize].is_empty() || self.vt[b as usize].is_empty() || self.b.contains(&(a, b)) { continue; }
                let t = 0.5 * (self.sz[a as usize] + self.sz[b as usize]);
                if self.len(a, b) < 0.7 * t { let _ = self.collapse(a, b, 1.4 * t, false) || self.collapse(b, a, 1.4 * t, false); }
            }
            self.flips(4);
            self.smooth();
            self.sizes(size);
            if it < 4 { continue; }
            for t in 0..self.t.len() {                                  // the bad triangles left: the shortest edge closed
                if !self.alive[t] || self.qual(self.t[t]) >= 0.35 { continue; }
                let w = self.t[t];
                let l = |k: usize| self.len(w[k], w[(k + 1) % 3]);
                let k = (0..3).min_by(|&i, &j| l(i).total_cmp(&l(j))).unwrap();
                let (a, b) = (w[k], w[(k + 1) % 3]);
                if !self.b.contains(&ek(a, b)) {
                    let _ = self.collapse(a, b, f64::INFINITY, true) || self.collapse(b, a, f64::INFINITY, true);
                }
            }
        }
        for _ in 0..4 {
            let n = self.flips(1);
            self.smooth();
            if n == 0 { break; }
        }
        if (0..self.t.len()).any(|t| self.alive[t] && self.cosn(self.t[t]) < 0.3) {
            return Err("trójkąty odwrócone względem powierzchni".into());
        }
        Ok(())
    }
    fn finish(self, nb: usize) -> (Vec<V3>, Vec<[u32; 3]>) {
        let mut id: Vec<u32> = (0..self.p.len() as u32).map(|i| if (i as usize) < nb { i } else { NONE }).collect();
        let mut x = Vec::new();
        let mut t = Vec::new();
        for i in 0..self.t.len() {
            if !self.alive[i] { continue; }
            for v in self.t[i] {
                if id[v as usize] == NONE { x.push(self.p[v as usize]); id[v as usize] = (nb + x.len() - 1) as u32; }
            }
            t.push(self.t[i].map(|v| id[v as usize]));
        }
        (x, t)
    }
}

/// The crossings between the facets (loops) of a solid: an edge of one through the inside of another, loops of one
/// facet crossing each other. 0 – a correct surface.
pub fn crossings(facets: &[Vec<Vec<V3>>]) -> usize {
    use rayon::prelude::*;
    let fr: Vec<(Frame, Vec<Vec<V2>>, Bbox)> = facets.iter().map(|f| {
        let fm = Frame::new(f[0][0], newell(&f[0]));
        let mut bb = Bbox::empty();
        for &p in f.iter().flatten() { bb.add(p); }
        (fm, f.iter().map(|l| l.iter().map(|&p| fm.to2(p)).collect()).collect(), bb)
    }).collect();
    let tree = Bvh::new(fr.iter().map(|x| x.2).collect());
    let seg_box = |a: V3, b: V3| { let mut bb = Bbox::empty(); bb.add(a); bb.add(b); bb };
    facets.par_iter().enumerate().map(|(i, f)| {
        let mut n = 0;
        for l in f {
            for k in 0..l.len() {
                let (a, b) = (l[k], l[(k + 1) % l.len()]);
                let len = dist(a, b);
                tree.query(&seg_box(a, b), &mut |j| {
                    if j as usize == i { return true; }
                    let (fm, l2, _) = &fr[j as usize];
                    let (da, db) = (fm.dist(a), fm.dist(b));
                    if da.abs() > 1e-6 * len && db.abs() > 1e-6 * len && da * db < 0.0 {
                        let q = fm.to2(lerp(a, b, da / (da - db)));
                        if inside_loops(q, l2) && dist_loops(q, l2) > 1e-4 * len { n += 1; }
                    }
                    true
                });
            }
        }
        let l2 = &fr[i].1;
        if l2.len() > 1 || l2[0].len() > 4 {
            let e: Vec<(V2, V2)> = l2.iter().flat_map(|l| (0..l.len()).map(move |k| (l[k], l[(k + 1) % l.len()]))).collect();
            let bx = |s: &(V2, V2)| seg_box([s.0[0], s.0[1], 0.0], [s.1[0], s.1[1], 0.0]);
            let tr = Bvh::new(e.iter().map(bx).collect());
            let side = |a: V2, b: V2, c: V2| cross2(sub2(b, a), sub2(c, a));
            for (x, s) in e.iter().enumerate() {
                tr.query(&bx(s), &mut |y| {
                    let t = e[y as usize];
                    if (y as usize) > x && s.0 != t.0 && s.0 != t.1 && s.1 != t.0 && s.1 != t.1
                        && side(s.0, s.1, t.0) * side(s.0, s.1, t.1) < 0.0 && side(t.0, t.1, s.0) * side(t.0, t.1, s.1) < 0.0 { n += 1; }
                    true
                });
            }
        }
        n
    }).sum()
}

/// The distance from the middle of every facet along its normal, both ways, to the nearest facet of another face
/// (`face` – the face numbers) that is roughly opposite – the thickness of a wall, a gap; infinity – none.
pub fn thickness(facets: &[Vec<Vec<V3>>], face: &[u32]) -> Vec<f64> {
    use rayon::prelude::*;
    let mut boxes = Vec::with_capacity(facets.len());
    let fr: Vec<(Frame, Vec<Vec<V2>>, V3)> = facets.iter().map(|f| {
        let fm = Frame::new(f[0][0], newell(&f[0]));
        let mut bb = Bbox::empty();
        for &p in f.iter().flatten() { bb.add(p); }
        boxes.push(bb);
        let c = mul(f[0].iter().fold([0.0; 3], |s, &p| add(s, p)), 1.0 / f[0].len() as f64);
        (fm, f.iter().map(|l| l.iter().map(|&p| fm.to2(p)).collect()).collect(), c)
    }).collect();
    let tree = Bvh::new(boxes);
    (0..facets.len()).into_par_iter().map(|i| {
        let (fm, _, c) = &fr[i];
        let mut best = f64::INFINITY;
        for d in [fm.n, mul(fm.n, -1.0)] {
            tree.ray(*c, d, &mut |j| {
                let j = j as usize;
                if face[j] == face[i] { return true; }
                let (f2, l2, _) = &fr[j];
                let den = dot(f2.n, d);
                if den.abs() < 0.7 { return true; }
                let t = dot(sub(f2.c, *c), f2.n) / den;
                if t > 0.0 && t < best && inside_loops(f2.to2(add(*c, mul(d, t))), l2) { best = t; }
                true
            });
        }
        best
    }).collect()
}
