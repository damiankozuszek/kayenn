//! The model → one conforming mesh of bars and plates.
//!
//! 1. Plates are grouped by their planes (coplanar plates, load / support areas and openings – one domain).
//! 2. The geometry is made conforming: the intersection lines of plates in different planes, the crossings of
//!    lines (bars, plate edges, intersection lines) with each other and with the planes, points lying on lines –
//!    every line split there; the pieces between the split points shared by everything that uses them.
//! 3. The size field: the global size, the refinements, the local feature size of the geometry, given points.
//! 4. Every piece divided by the size field (the same nodes for every plate and bar on it).
//! 5. Every plane meshed in parallel: constrained Delaunay of its pieces and points, the regions classified by the
//!    plates containing them (openings removed), frontal–Delaunay refinement, smoothing; quadrilaterals.

use std::collections::HashMap;
use rayon::prelude::*;
use crate::geom::*;
use crate::kd::Kd;
use crate::quad;
use crate::size::{feature_points, Refine, SizeField};
#[allow(unused_imports)]
use crate::size::Refine as _R;
use crate::tri::{ek, Mesh2, NONE};

pub fn debug() -> bool { std::env::var_os("KAYENN_MESH_DEBUG").is_some() }

macro_rules! dbg_ {
    ($($t:tt)*) => { if debug() { eprintln!($($t)*); } };
}

pub struct Input {
    pub lines: Vec<(V3, V3, i64)>,
    pub polys: Vec<(Vec<Vec<V3>>, i64, bool)>,     // loops (outer first), owner, an opening
    pub points: Vec<(V3, i64)>,
    pub owner_size: Vec<f64>,                         // ≤ 0 – no own size
    pub refine: Vec<Refine>,
    pub size_pts: Vec<[f64; 4]>,
    pub h: f64,
    pub tol: f64,
    pub growth: f64,
    pub quads: bool,
    pub full_quad: bool,                              // every element split into quadrilaterals
    pub features: bool,
    pub smooth: u32,
}

#[derive(Default)]
pub struct Output {
    pub x: Vec<V3>,
    pub bars: Vec<[u32; 3]>,          // a, b, region
    pub faces: Vec<[u32; 5]>,         // 4 nodes (NONE – a triangle), region
    pub points: Vec<[u32; 2]>,        // node, region
    pub regions: Vec<Vec<i64>>,       // the owners of a region
    pub warnings: Vec<String>,
    pub stats: Vec<(String, f64)>,
}

struct Poly { loops2: Vec<Vec<V2>>, loops3: Vec<Vec<V3>>, owner: i64, open: bool, group: usize, bb: Bbox }
struct Group { f: Frame, polys: Vec<usize>, bb: Bbox }
struct Seg { a: V3, b: V3, owner: i64 }
struct Piece { a: u32, b: u32, owners: Vec<i64>, cap: f64 }

fn inside_group(g: &Group, polys: &[Poly], p: V3, tol: f64) -> bool {
    let q = g.f.to2(p);
    g.polys.iter().any(|&i| inside_loops(q, &polys[i].loops2) || dist_loops(q, &polys[i].loops2) < tol)
}

/// The parameters along the line o + s·t where the polygon (loops in 3D) crosses the plane (c, n): pairs
/// (inside intervals of the polygon on its intersection line with the plane).
fn intervals(loops: &[Vec<V3>], c: V3, n: V3, o: V3, t: V3, tol: f64) -> Vec<(f64, f64)> {
    let mut s = Vec::new();
    for lp in loops {
        for i in 0..lp.len() {
            let p = lp[i];
            let q = lp[(i + 1) % lp.len()];
            let mut sp = dot(sub(p, c), n);
            let mut sq = dot(sub(q, c), n);
            if sp.abs() < tol { sp = 0.0; }
            if sq.abs() < tol { sq = 0.0; }
            if (sp >= 0.0) != (sq >= 0.0) {
                let x = if sp == 0.0 { p } else if sq == 0.0 { q } else { lerp(p, q, sp / (sp - sq)) };
                s.push(dot(sub(x, o), t));
            }
        }
    }
    s.sort_by(|a, b| a.partial_cmp(b).unwrap());
    s.chunks(2).filter(|c| c.len() == 2).map(|c| (c[0], c[1])).collect()
}

pub fn run(mut inp: Input) -> Result<Output, String> {
    let refine = std::mem::take(&mut inp.refine);
    let inp = &inp;
    let t_start = std::time::Instant::now();
    let tol = inp.tol;
    let h = inp.h;
    let mult = if inp.quads && inp.full_quad { 2.0 } else { 1.0 };
    let mut out = Output::default();
    let warn = &mut out.warnings;
    let osize = |o: i64| -> f64 {
        if o >= 0 { inp.owner_size.get(o as usize).copied().filter(|&s| s > 0.0).unwrap_or(f64::INFINITY) }
        else { f64::INFINITY }
    };
    // 1. planes
    let mut polys: Vec<Poly> = Vec::new();
    let mut groups: Vec<Group> = Vec::new();
    for (loops, owner, open) in &inp.polys {
        if loops.is_empty() || loops[0].len() < 3 { continue; }
        let n = newell(&loops[0]);
        if norm(n) < 1e-14 { warn.push("pominięto zdegenerowany wielokąt".into()); continue; }
        let n = unit(n);
        let gi = groups.iter().position(|g| {
            dot(g.f.n, n).abs() > 1.0 - 1e-9 && loops.iter().flatten().all(|&p| g.f.dist(p).abs() < tol)
        });
        let gi = match gi { Some(i) => i, None => {
            groups.push(Group { f: Frame::new(loops[0][0], n), polys: Vec::new(), bb: Bbox::empty() });
            groups.len() - 1
        }};
        let g = &mut groups[gi];
        let mut bb = Bbox::empty();
        for &p in loops.iter().flatten() { bb.add(p); g.bb.add(p); }
        let loops2 = loops.iter().map(|lp| lp.iter().map(|&p| g.f.to2(p)).collect()).collect();
        g.polys.push(polys.len());
        polys.push(Poly { loops2, loops3: loops.clone(), owner: *owner, open: *open, group: gi, bb: bb.grow(tol) });
    }
    for g in groups.iter_mut() { g.bb = g.bb.grow(tol); }
    // 2. lines: the bars, the plate edges, the intersection lines of plates
    let mut segs: Vec<Seg> = Vec::new();
    for &(a, b, o) in &inp.lines {
        if dist(a, b) > tol { segs.push(Seg { a, b, owner: o }); }
    }
    for p in &polys {
        for lp in &p.loops3 {
            for i in 0..lp.len() {
                let (a, b) = (lp[i], lp[(i + 1) % lp.len()]);
                if dist(a, b) > tol { segs.push(Seg { a, b, owner: -1 }); }
            }
        }
    }
    for i in 0..polys.len() {
        for j in i + 1..polys.len() {
            let (pi, pj) = (&polys[i], &polys[j]);
            if pi.group == pj.group || !pi.bb.overlaps(&pj.bb) { continue; }
            let (fi, fj) = (&groups[pi.group].f, &groups[pj.group].f);
            let c = cross(fi.n, fj.n);
            if norm(c) < 1e-9 { continue; }
            let t = unit(c);
            let di = dot(fi.n, fi.c);
            let dj = dot(fj.n, fj.c);
            let o = mul(add(mul(cross(fj.n, t), di), mul(cross(t, fi.n), dj)), 1.0 / dot(t, c));
            let ia = intervals(&pi.loops3, fj.c, fj.n, o, t, tol);
            let ib = intervals(&pj.loops3, fi.c, fi.n, o, t, tol);
            for &(a0, a1) in &ia {
                for &(b0, b1) in &ib {
                    let (s0, s1) = (a0.max(b0), a1.min(b1));
                    if s1 - s0 > tol {
                        segs.push(Seg { a: add(o, mul(t, s0)), b: add(o, mul(t, s1)), owner: -1 });
                    }
                }
            }
        }
    }
    // 3. split points: line × line, line × plane, points on lines / in planes
    let mut splits: Vec<Vec<f64>> = vec![Vec::new(); segs.len()];
    let mut embeds: Vec<Vec<V3>> = vec![Vec::new(); groups.len()];
    let boxes: Vec<Bbox> = segs.iter().map(|s| { let mut b = Bbox::empty(); b.add(s.a); b.add(s.b); b.grow(tol) }).collect();
    let mut all = Bbox::empty();
    for b in &boxes { all.add(b.lo); all.add(b.hi); }
    for p in &inp.points { all.add(p.0); }
    let ax = (0..3).max_by(|&a, &b| (all.hi[a] - all.lo[a]).partial_cmp(&(all.hi[b] - all.lo[b])).unwrap()).unwrap_or(0);
    let mut order: Vec<usize> = (0..segs.len()).collect();
    order.sort_by(|&a, &b| boxes[a].lo[ax].partial_cmp(&boxes[b].lo[ax]).unwrap());
    for ii in 0..order.len() {
        let i = order[ii];
        for jj in ii + 1..order.len() {
            let j = order[jj];
            if boxes[j].lo[ax] > boxes[i].hi[ax] { break; }
            if !boxes[i].overlaps(&boxes[j]) { continue; }
            let (a0, a1, b0, b1) = (segs[i].a, segs[i].b, segs[j].a, segs[j].b);
            let la = dist(a0, a1);
            let lb = dist(b0, b1);
            for (p, k, lk, q0, q1) in [(a0, j, lb, b0, b1), (a1, j, lb, b0, b1), (b0, i, la, a0, a1), (b1, i, la, a0, a1)] {
                let (t, d) = point_seg(p, q0, q1);
                if d < tol && t * lk > tol && (1.0 - t) * lk > tol { splits[k].push(t); }
            }
            if let Some((s, t, d)) = seg_seg(a0, a1, b0, b1) {
                if d < tol && s * la > tol && (1.0 - s) * la > tol && t * lb > tol && (1.0 - t) * lb > tol {
                    splits[i].push(s);
                    splits[j].push(t);
                }
            }
        }
    }
    for (i, s) in segs.iter().enumerate() {
        let len = dist(s.a, s.b);
        for (gi, g) in groups.iter().enumerate() {
            if !g.bb.overlaps(&boxes[i]) { continue; }
            let sa = g.f.dist(s.a);
            let sb = g.f.dist(s.b);
            if sa.abs() < tol && sb.abs() < tol { continue; }
            let (p, t) = if sa.abs() < tol { (s.a, 0.0) } else if sb.abs() < tol { (s.b, 1.0) }
                         else if sa * sb < 0.0 { let t = sa / (sa - sb); (lerp(s.a, s.b, t), t) } else { continue };
            if inside_group(g, &polys, p, tol) {
                embeds[gi].push(p);
                if t * len > tol && (1.0 - t) * len > tol { splits[i].push(t); }
            }
        }
    }
    for &(p, _) in &inp.points {
        for (i, s) in segs.iter().enumerate() {
            if !boxes[i].contains(p) { continue; }
            let len = dist(s.a, s.b);
            let (t, d) = point_seg(p, s.a, s.b);
            if d < tol && t * len > tol && (1.0 - t) * len > tol { splits[i].push(t); }
        }
        for (gi, g) in groups.iter().enumerate() {
            if g.bb.contains(p) && g.f.dist(p).abs() < tol && inside_group(g, &polys, p, tol) { embeds[gi].push(p); }
        }
    }
    // 4. pieces
    let mut verts = Verts::new(tol);
    let mut pieces: Vec<Piece> = Vec::new();
    let mut pmap: HashMap<(u32, u32), usize> = HashMap::new();
    for (i, s) in segs.iter().enumerate() {
        let len = dist(s.a, s.b);
        let mut ts = std::mem::take(&mut splits[i]);
        ts.retain(|&t| t * len > tol && (1.0 - t) * len > tol);
        ts.push(0.0);
        ts.push(1.0);
        ts.sort_by(|a, b| a.partial_cmp(b).unwrap());
        let mut ids: Vec<u32> = Vec::new();
        for &t in &ts {
            let v = verts.add(lerp(s.a, s.b, t));
            if ids.last() != Some(&v) { ids.push(v); }
        }
        for w in ids.windows(2) {
            let key = ek(w[0], w[1]);
            let k = *pmap.entry(key).or_insert_with(|| {
                pieces.push(Piece { a: w[0], b: w[1], owners: Vec::new(), cap: f64::INFINITY });
                pieces.len() - 1
            });
            if s.owner >= 0 && !pieces[k].owners.contains(&s.owner) {
                pieces[k].owners.push(s.owner);
                pieces[k].cap = pieces[k].cap.min(osize(s.owner));
            }
        }
    }
    // the pieces and the points of every plane
    let mut gcons: Vec<Vec<usize>> = vec![Vec::new(); groups.len()];
    for (k, pc) in pieces.iter_mut().enumerate() {
        let pa = verts.p[pc.a as usize];
        let pb = verts.p[pc.b as usize];
        for (gi, g) in groups.iter().enumerate() {
            if !g.bb.contains(pa) || !g.bb.contains(pb) { continue; }
            if g.f.dist(pa).abs() >= tol || g.f.dist(pb).abs() >= tol { continue; }
            let m = lerp(pa, pb, 0.5);
            let q = g.f.to2(m);
            let mut inside = false;
            for &pi in &g.polys {
                let p = &polys[pi];
                if inside_loops(q, &p.loops2) || dist_loops(q, &p.loops2) < tol {
                    inside = true;
                    pc.cap = pc.cap.min(osize(p.owner));
                }
            }
            if inside { gcons[gi].push(k); }
        }
    }
    let mut gemb: Vec<Vec<u32>> = vec![Vec::new(); groups.len()];
    for (gi, e) in embeds.iter().enumerate() {
        for &p in e {
            let v = verts.add(p);
            if !gemb[gi].contains(&v) { gemb[gi].push(v); }
        }
    }
    let point_nodes: Vec<u32> = inp.points.iter().map(|&(p, _)| verts.add(p)).collect();
    out.stats.push(("geometry".into(), t_start.elapsed().as_secs_f64()));
    dbg_!("geometry: {} groups, {} segs, {} pieces, {} verts", groups.len(), segs.len(), pieces.len(), verts.p.len());
    // 5. the size field
    let t1 = std::time::Instant::now();
    let mut sp: Vec<(V3, f64)> = inp.size_pts.iter().map(|q| ([q[0], q[1], q[2]], q[3])).collect();
    if inp.features {
        let pv: Vec<(V3, V3, u32, u32)> = pieces.iter()
            .map(|p| (verts.p[p.a as usize], verts.p[p.b as usize], p.a, p.b)).collect();
        sp.extend(feature_points(&pv, h, (h / 12.0).max(20.0 * tol)));
    }
    let kd = Kd::new(sp.iter().map(|x| x.0).collect(), sp.iter().map(|x| x.1).collect());
    let field = SizeField { h, g: inp.growth, refine, kd };
    out.stats.push(("size field".into(), t1.elapsed().as_secs_f64()));
    // 6. the pieces divided (in parallel)
    let t2 = std::time::Instant::now();
    let vp = &verts.p;
    let chains_param: Vec<Vec<f64>> = pieces.par_iter().map(|pc| {
        let a = vp[pc.a as usize];
        let b = vp[pc.b as usize];
        let len = dist(a, b);
        let hs = |t: f64| field.eval(lerp(a, b, t)).min(pc.cap) * mult;
        let mut ts = vec![0.0];
        let mut fs = vec![0.0];
        let mut t = 0.0;
        let mut f = 0.0;
        let mut h0 = hs(0.0);
        let mut guard = 0;
        while t < 1.0 && guard < 200000 {
            guard += 1;
            let dt = (h0 / 4.0 / len).max(1e-7).min(1.0 - t);
            let h1 = hs(t + dt);
            f += dt * len * 0.5 * (1.0 / h0 + 1.0 / h1);
            t += dt;
            h0 = h1;
            ts.push(t);
            fs.push(f);
        }
        let n = (f.round() as usize).max(1);
        let mut res = Vec::with_capacity(n.saturating_sub(1));
        let mut j = 0;
        for k in 1..n {
            let target = f * k as f64 / n as f64;
            while j + 1 < fs.len() && fs[j + 1] < target { j += 1; }
            let (f0, f1) = (fs[j], fs[(j + 1).min(fs.len() - 1)]);
            let (t0, t1) = (ts[j], ts[(j + 1).min(ts.len() - 1)]);
            let u = if f1 > f0 { (target - f0) / (f1 - f0) } else { 0.0 };
            res.push(t0 + (t1 - t0) * u);
        }
        res
    }).collect();
    let mut x: Vec<V3> = verts.p.clone();
    let mut chains: Vec<Vec<u32>> = Vec::with_capacity(pieces.len());
    for (pc, ps) in pieces.iter().zip(chains_param.iter()) {
        let a = x[pc.a as usize];
        let b = x[pc.b as usize];
        let mut c = vec![pc.a];
        for &t in ps { x.push(lerp(a, b, t)); c.push((x.len() - 1) as u32); }
        c.push(pc.b);
        chains.push(c);
    }
    // quadrilaterals: every segment of the pieces halved (the planes are meshed at twice the size and every
    // element split into quadrilaterals)
    let mut mid: HashMap<(u32, u32), u32> = HashMap::new();
    if inp.quads && inp.full_quad {
        for c in &chains {
            for w in c.windows(2) {
                x.push(lerp(x[w[0] as usize], x[w[1] as usize], 0.5));
                mid.insert(ek(w[0], w[1]), (x.len() - 1) as u32);
            }
        }
    }
    out.stats.push(("edges".into(), t2.elapsed().as_secs_f64()));
    dbg_!("edges: {} nodes", x.len());
    // 7. the planes, in parallel
    let t3 = std::time::Instant::now();
    let jobs: Vec<usize> = (0..groups.len()).collect();
    let results: Vec<Result<FaceOut, String>> = jobs.par_iter().map(|&gi| {
        mesh_plane(&groups[gi], &polys, &gcons[gi], &gemb[gi], &pieces, &chains, &x, &mid, &field, inp, mult)
    }).collect();
    out.stats.push(("planes".into(), t3.elapsed().as_secs_f64()));
    // 8. the output
    let mut rmap: HashMap<Vec<i64>, u32> = HashMap::new();
    let mut region = |o: Vec<i64>, regions: &mut Vec<Vec<i64>>| -> u32 {
        *rmap.entry(o.clone()).or_insert_with(|| { regions.push(o); (regions.len() - 1) as u32 })
    };
    let mut regions: Vec<Vec<i64>> = Vec::new();
    for (pc, c) in pieces.iter().zip(chains.iter()) {
        if pc.owners.is_empty() { continue; }
        let mut o = pc.owners.clone();
        o.sort();
        let r = region(o, &mut regions);
        for w in c.windows(2) {
            if inp.quads && inp.full_quad {
                let m = mid[&ek(w[0], w[1])];
                out.bars.push([w[0], m, r]);
                out.bars.push([m, w[1], r]);
            } else {
                out.bars.push([w[0], w[1], r]);
            }
        }
    }
    for res in results {
        let fo = match res { Ok(f) => f, Err(e) => { out.warnings.push(e); continue; } };
        out.warnings.extend(fo.warnings);
        let base = x.len() as u32;
        x.extend(fo.new_pts);
        let rid: Vec<u32> = fo.reg_owners.into_iter().map(|mut o| { o.sort(); o.dedup(); region(o, &mut regions) }).collect();
        for (e, r) in fo.elems {
            let mut g = [NONE; 4];
            for k in 0..4 {
                g[k] = match e[k] { NodeRef::None => NONE, NodeRef::G(i) => i, NodeRef::L(i) => base + i };
            }
            out.faces.push([g[0], g[1], g[2], g[3], rid[r as usize]]);
        }
    }
    for (i, &(_, o)) in inp.points.iter().enumerate() {
        if o >= 0 {
            let r = region(vec![o], &mut regions);
            out.points.push([point_nodes[i], r]);
        }
    }
    out.regions = regions;
    out.x = x;
    out.stats.push(("total".into(), t_start.elapsed().as_secs_f64()));
    Ok(out)
}

#[derive(Clone, Copy)]
enum NodeRef { None, G(u32), L(u32) }

struct FaceOut {
    new_pts: Vec<V3>,
    elems: Vec<([NodeRef; 4], u32)>,
    reg_owners: Vec<Vec<i64>>,
    warnings: Vec<String>,
}

#[allow(clippy::too_many_arguments)]
fn mesh_plane(g: &Group, polys: &[Poly], cons: &[usize], emb: &[u32], pieces: &[Piece], chains: &[Vec<u32>],
              x: &[V3], mid: &HashMap<(u32, u32), u32>, field: &SizeField, inp: &Input, mult: f64)
              -> Result<FaceOut, String> {
    let mut warnings = Vec::new();
    // the nodes: the chains of the constrained pieces and the embedded points
    let mut gl: Vec<u32> = Vec::new();                 // local node → global
    let mut lmap: HashMap<u32, u32> = HashMap::new();
    let mut local = |v: u32, gl: &mut Vec<u32>| -> u32 {
        *lmap.entry(v).or_insert_with(|| { gl.push(v); (gl.len() - 1) as u32 })
    };
    let mut cedges: Vec<(u32, u32)> = Vec::new();
    for &k in cons {
        let c = &chains[k];
        for w in c.windows(2) {
            let a = local(w[0], &mut gl);
            let b = local(w[1], &mut gl);
            cedges.push((a, b));
        }
    }
    let _ = pieces;
    for &v in emb { local(v, &mut gl); }
    if gl.is_empty() { return Ok(FaceOut { new_pts: vec![], elems: vec![], reg_owners: vec![], warnings }); }
    let q: Vec<V2> = gl.iter().map(|&v| g.f.to2(x[v as usize])).collect();
    let mut lo = [f64::INFINITY; 2];
    let mut hi = [f64::NEG_INFINITY; 2];
    for p in &q { for k in 0..2 { lo[k] = lo[k].min(p[k]); hi[k] = hi[k].max(p[k]); } }
    let scale = (hi[0] - lo[0]).max(hi[1] - lo[1]).max(1e-9);
    dbg_!("plane: {} nodes, {} constrained edges", q.len(), cedges.len());
    let mut m = Mesh2::new(lo, hi);
    let mut mv: Vec<u32> = Vec::with_capacity(q.len());     // local node → mesh vertex
    for &p in &q {
        let v = m.insert(p, m.hint, false, 1e-12 * scale).map_err(|e| format!("płaszczyzna: wstawianie węzła ({e})"))?;
        mv.push(v);
    }
    for &(a, b) in &cedges {
        if let Err(e) = m.recover(mv[a as usize], mv[b as usize]) {
            warnings.push(format!("krawędź płyty nie odtworzona ({e})"));
        }
    }
    dbg_!("plane: recovered");
    // the regions and their plates
    let (reg, nreg) = m.regions();
    let mut rep = vec![NONE; nreg as usize];
    for t in 0..m.t.len() { if m.alive[t] && rep[reg[t] as usize] == NONE { rep[reg[t] as usize] = t as u32; } }
    let mut rkeep: Vec<Option<u32>> = vec![None; nreg as usize];
    let mut reg_polys: Vec<Vec<usize>> = Vec::new();
    for r in 0..nreg as usize {
        let t = rep[r];
        if t == NONE { continue; }
        let w = m.t[t as usize];
        if w.iter().any(|&v| v < 3) { continue; }
        let c = m.centroid(t);
        let inside: Vec<usize> = g.polys.iter().copied().filter(|&pi| inside_loops(c, &polys[pi].loops2)).collect();
        if inside.is_empty() || inside.iter().any(|&pi| polys[pi].open) { continue; }
        rkeep[r] = Some(reg_polys.len() as u32);
        reg_polys.push(inside);
    }
    let keep: Vec<bool> = (0..m.t.len()).map(|t| m.alive[t] && rkeep[reg[t] as usize].is_some()).collect();
    for t in 0..m.t.len() { if keep[t] { m.reg[t] = rkeep[reg[t] as usize].unwrap(); } }
    m.drop_tris(&keep);
    let cap: Vec<f64> = reg_polys.iter().map(|ps| {
        ps.iter().map(|&pi| { let o = polys[pi].owner; if o >= 0 { inp.owner_size.get(o as usize).copied().filter(|&s| s > 0.0).unwrap_or(f64::INFINITY) } else { f64::INFINITY } })
          .fold(f64::INFINITY, f64::min)
    }).collect();
    // the grading from the boundary: the size of every boundary segment, growing away from it
    let nfix = m.p.len();
    let mut bl = vec![0.0f64; q.len()];
    let mut bc = vec![0u32; q.len()];
    for &(a, b) in &cedges {
        let l = dist2(q[a as usize], q[b as usize]);
        bl[a as usize] += l; bc[a as usize] += 1;
        bl[b as usize] += l; bc[b as usize] += 1;
    }
    let (bp, bv): (Vec<V3>, Vec<f64>) = (0..q.len()).filter(|&i| bc[i] > 0)
        .map(|i| ([q[i][0], q[i][1], 0.0], bl[i] / bc[i] as f64)).unzip();
    let bkd = Kd::new(bp, bv);
    let gr = inp.growth;
    let f = g.f;
    let size = |p: V2, r: u32| -> f64 {
        let s = field.eval(f.to3(p)).min(cap.get(r as usize).copied().unwrap_or(f64::INFINITY)) * mult;
        bkd.min_graded([p[0], p[1], 0.0], gr, s)
    };
    let area: f64 = (0..m.t.len()).filter(|&t| m.alive[t]).map(|t| {
        let w = m.t[t];
        0.5 * cross2(sub2(m.p[w[1] as usize], m.p[w[0] as usize]), sub2(m.p[w[2] as usize], m.p[w[0] as usize])).abs()
    }).sum();
    let hmin = (inp.h / 64.0).max(inp.tol * 4.0) * mult;
    let max_pts = ((area / (hmin * hmin)) as usize).clamp(1000, 50_000_000);
    // the cross field (quadrilaterals): the directions of the boundary edges nearby, averaged as 4θ
    let (cp, cv): (Vec<V3>, Vec<f64>) = cedges.iter().map(|&(a, b)| {
        let (pa, pb) = (q[a as usize], q[b as usize]);
        ([(pa[0] + pb[0]) * 0.5, (pa[1] + pb[1]) * 0.5, 0.0], (pb[1] - pa[1]).atan2(pb[0] - pa[0]))
    }).unzip();
    let ckd = Kd::new(cp.clone(), vec![0.0; cp.len()]);
    let cross_f = |p: V2| -> f64 {
        let x3 = [p[0], p[1], 0.0];
        let d0 = match ckd.nearest(x3) { Some((_, d)) => d, None => return 0.0 };
        let (mut c, mut s) = (0.0, 0.0);
        ckd.within(x3, 2.0 * d0 + 1e-12, &mut |i, d| {
            let w = 1.0 / (d * d + 1e-6 * d0 * d0 + 1e-300);
            c += w * (4.0 * cv[i as usize]).cos();
            s += w * (4.0 * cv[i as usize]).sin();
        });
        s.atan2(c) / 4.0
    };
    if inp.quads { m.frontal(&size, Some(&cross_f), max_pts); } else { m.frontal(&size, None, max_pts); }
    dbg_!("plane: frontal done, {} points", m.p.len());
    m.delaunay_flips();
    // the elements
    let mut p2: Vec<V2> = m.p.clone();
    let mut fixed: Vec<bool> = (0..p2.len()).map(|i| i < nfix).collect();
    let mut el: Vec<quad::Elem> = if inp.quads {
        quad::recombine(&m, 0.5)
    } else {
        (0..m.t.len()).filter(|&t| m.alive[t]).map(|t| { let w = m.t[t]; ([w[0], w[1], w[2], NONE], m.reg[t]) }).collect()
    };
    let mut gid: Vec<Option<u32>> = vec![None; p2.len()];
    for (j, &v) in mv.iter().enumerate() { gid[v as usize] = Some(gl[j]); }
    // mesh vertex of a local node: mv; the constrained midpoints (quads)
    let mut fmid: HashMap<(u32, u32), u32> = HashMap::new();
    if inp.quads && inp.full_quad {
        for &(a, b) in &cedges {
            let (ga, gb) = (gl[a as usize], gl[b as usize]);
            if let Some(&gm) = mid.get(&ek(ga, gb)) {
                let pa = p2[mv[a as usize] as usize];
                let pb = p2[mv[b as usize] as usize];
                p2.push([(pa[0] + pb[0]) * 0.5, (pa[1] + pb[1]) * 0.5]);
                fixed.push(true);
                gid.push(Some(gm));
                fmid.insert(ek(mv[a as usize], mv[b as usize]), (p2.len() - 1) as u32);
            }
        }
        if inp.smooth > 0 { quad::smooth(&mut p2, &el, &fixed, inp.smooth); }
        let n0 = p2.len();
        el = quad::subdivide(&mut p2, &el, &fmid);
        fixed.resize(p2.len(), false);
        gid.resize(p2.len(), None);
        let _ = n0;
    }
    if inp.smooth > 0 { quad::smooth(&mut p2, &el, &fixed, inp.smooth); }
    // numbering: the global nodes stay, the new ones local
    let mut lid: Vec<u32> = vec![NONE; p2.len()];
    let mut new_pts = Vec::new();
    let mut used = vec![false; p2.len()];
    for (e, _) in &el { for &v in e.iter() { if v != NONE { used[v as usize] = true; } } }
    for i in 0..p2.len() {
        if used[i] && gid[i].is_none() {
            if i < 3 { return Err("element na wierzchołku pomocniczym".into()); }
            lid[i] = new_pts.len() as u32;
            new_pts.push(f.to3(p2[i]));
        }
    }
    let elems = el.iter().map(|(e, r)| {
        let mut nr = [NodeRef::None; 4];
        for k in 0..4 {
            if e[k] == NONE { continue; }
            nr[k] = match gid[e[k] as usize] { Some(gv) => NodeRef::G(gv), None => NodeRef::L(lid[e[k] as usize]) };
        }
        (nr, *r)
    }).collect();
    let reg_owners = reg_polys.iter().map(|ps| ps.iter().map(|&pi| polys[pi].owner).filter(|&o| o >= 0).collect()).collect();
    Ok(FaceOut { new_pts, elems, reg_owners, warnings })
}
