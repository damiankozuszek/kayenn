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
//! 6. Solids: their faces take part in 1–5 like plates (triangles only); the tetrahedra – Delaunay of the surface
//!    nodes, the bars and points inside, the boundary recovered (Steiner points shared with the plates and bars),
//!    the regions classified by the solids containing them, Delaunay refinement by the size field graded from the
//!    surface, optimisation; quadratic (TET10) – the midside nodes shared with the bars and faces on the tet edges.
//! 7. Solids with curved faces come divided into flat facets, each with the number of its surface: the facets of one
//!    solid are not intersected with each other, the edges inside a surface are not features; the triangles on them
//!    are returned with the surface (a region owner −10 − number), so that the nodes can be moved onto it.

use crate::geom::{HashMap, HashSet};
use crate::prof::stage;
use rayon::prelude::*;
use crate::bvh::Bvh;
use crate::geom::*;
use crate::kd::Kd;
use crate::quad;
use crate::size::{feature_points, Refine, SizeField};
#[allow(unused_imports)]
use crate::size::Refine as _R;
use crate::tet::{morton_order, recover, tet_quality, Mesh3, Split};
use crate::tri::{ek, Mesh2, NONE};

pub fn debug() -> bool { std::env::var_os("KAYENN_MESH_DEBUG").is_some() }

macro_rules! dbg_ {
    ($($t:tt)*) => { if debug() { eprintln!($($t)*); } };
}

pub struct Input {
    pub lines: Vec<(V3, V3, i64)>,
    pub polys: Vec<(Vec<Vec<V3>>, i64, bool)>,     // loops (outer first), owner, an opening
    pub solids: Vec<(Vec<Vec<Vec<V3>>>, i64, Vec<i64>)>, // faces (loops, outer first), owner, the surfaces of the faces (empty – none)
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
    pub bars: Vec<[u32; 4]>,          // a, b, the midside node (NONE – linear), region
    pub faces: Vec<[u32; 8]>,         // 4 nodes (NONE – a triangle), 3 midside nodes of a triangle (NONE – linear), region
    pub tets: Vec<[u32; 11]>,         // TET10 (Gmsh order, positive volume), region
    pub points: Vec<[u32; 2]>,        // node, region
    pub regions: Vec<Vec<i64>>,       // the owners of a region
    pub warnings: Vec<String>,
    pub stats: Vec<(String, f64)>,
}

struct Poly { loops2: Vec<Vec<V2>>, loops3: Vec<Vec<V3>>, owner: i64, open: bool, solid: bool, group: usize, bb: Bbox, sid: i64, body: usize }

/// A solid: its faces (a frame, the loops in it) for the inside test.
pub struct Solid { faces: Vec<(Frame, Vec<Vec<V2>>)>, tree: Bvh, bb: Bbox, pub owner: i64 }

impl Solid {
    fn new(faces: &[Vec<Vec<V3>>], owner: i64) -> Option<Solid> {
        let mut bb = Bbox::empty();
        let mut fs = Vec::new();
        let mut boxes = Vec::new();
        for loops in faces {
            if loops.is_empty() || loops[0].len() < 3 { continue; }
            let n = newell(&loops[0]);
            if norm(n) < 1e-14 { continue; }
            let f = Frame::new(loops[0][0], unit(n));
            let mut b = Bbox::empty();
            for &p in loops.iter().flatten() { bb.add(p); b.add(p); }
            boxes.push(b);
            fs.push((f, loops.iter().map(|lp| lp.iter().map(|&p| f.to2(p)).collect()).collect()));
        }
        if fs.len() < 4 { None } else { Some(Solid { faces: fs, tree: Bvh::new(boxes), bb, owner }) }
    }
    fn on_surface(&self, p: V3, tol: f64) -> bool {
        let mut on = false;
        self.tree.query(&Bbox { lo: p, hi: p }.grow(tol), &mut |i| {
            let (f, lp) = &self.faces[i as usize];
            on = f.dist(p).abs() < tol && { let q = f.to2(p); inside_loops(q, lp) || dist_loops(q, lp) < tol };
            !on
        });
        on
    }
    /// Inside (by the parity of the crossings of a ray); surface – the points on the surface count as inside.
    pub fn contains(&self, p: V3, tol: f64, surface: bool) -> bool {
        if !self.bb.grow(tol).contains(p) { return false; }
        if self.on_surface(p, tol) { return surface; }
        for d in [[0.5773502691896258, 0.6123724356957945, 0.5400617248673217],
                  [-0.31622776601683794, 0.8432740427115678, -0.4346134936801766],
                  [0.1543033499620919, -0.4629100498862757, 0.8728715609439694],
                  [0.7312724241271307, -0.2213133965101533, -0.6451893071640191]] {
            let mut n = 0;
            let mut clean = true;
            self.tree.ray(p, d, &mut |i| {
                let (f, lp) = &self.faces[i as usize];
                let den = dot(f.n, d);
                if den.abs() < 1e-12 { return true; }
                let t = dot(sub(f.c, p), f.n) / den;
                if t <= 0.0 { return true; }
                let q = f.to2(add(p, mul(d, t)));
                if dist_loops(q, lp) < tol * 1e-3 { clean = false; return false; }
                if inside_loops(q, lp) { n += 1; }
                true
            });
            if clean { return n % 2 == 1; }
        }
        false
    }
}
struct Group { f: Frame, polys: Vec<usize>, bb: Bbox }
struct Seg { a: V3, b: V3, owner: i64, soft: bool }           // soft – an edge between two facets of one surface
struct Piece { a: u32, b: u32, owners: Vec<i64>, cap: f64, soft: bool }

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
    let _g = stage("mesh: geometry");
    let tol = inp.tol;
    let h = inp.h;
    progress(1, 0.0, 0.05, 0.0);
    let sol: Vec<Solid> = inp.solids.iter().filter_map(|(f, o, _)| Solid::new(f, *o)).collect();
    let full_quad = inp.quads && inp.full_quad && sol.is_empty();      // not with solids (their faces are triangles)
    let mult = if full_quad { 2.0 } else { 1.0 };
    let mut out = Output::default();
    let warn = &mut out.warnings;
    let osize = |o: i64| -> f64 {
        if o >= 0 { inp.owner_size.get(o as usize).copied().filter(|&s| s > 0.0).unwrap_or(f64::INFINITY) }
        else { f64::INFINITY }
    };
    // 1. planes
    let mut polys: Vec<Poly> = Vec::new();
    let mut groups: Vec<Group> = Vec::new();
    // (loops, owner, opening, of a solid, surface, body – the solid of the facets, 0 – none)
    let mut sfaces: Vec<(&Vec<Vec<V3>>, i64, bool, bool, i64, usize)> = inp.polys.iter()
        .map(|(l, o, op)| (l, *o, *op, false, -1, 0)).collect();
    for (k, (fs, o, sid)) in inp.solids.iter().enumerate() {
        for (i, l) in fs.iter().enumerate() {
            sfaces.push((l, *o, false, true, sid.get(i).copied().unwrap_or(-1), if sid.is_empty() { 0 } else { k + 1 }));
        }
    }
    // the planes by their normals (a grid on the sphere of the directions)
    let cell = |n: V3| -> [i32; 3] { n.map(|x| (x * 500.0).floor() as i32) };
    let mut gmap: HashMap<[i32; 3], Vec<usize>> = HashMap::default();
    for &(loops, owner, open, solid, sid, body) in &sfaces {
        if loops.is_empty() || loops[0].len() < 3 { continue; }
        let n = newell(&loops[0]);
        if norm(n) < 1e-14 { warn.push("pominięto zdegenerowany wielokąt".into()); continue; }
        let n = unit(n);
        let mut gi: Option<usize> = None;
        for m in [n, mul(n, -1.0)] {
            let c = cell(m);
            for d in 0..27 {
                let key = [c[0] + d % 3 - 1, c[1] + d / 3 % 3 - 1, c[2] + d / 9 - 1];
                for &k in gmap.get(&key).map(|v| v.as_slice()).unwrap_or(&[]) {
                    let g: &Group = &groups[k];
                    if gi.map_or(true, |b| k < b) && dot(g.f.n, n).abs() > 1.0 - 1e-9
                        && loops.iter().flatten().all(|&p| g.f.dist(p).abs() < tol) { gi = Some(k); }
                }
            }
        }
        let gi = match gi { Some(i) => i, None => {
            groups.push(Group { f: Frame::new(loops[0][0], n), polys: Vec::new(), bb: Bbox::empty() });
            gmap.entry(cell(n)).or_default().push(groups.len() - 1);
            groups.len() - 1
        }};
        let g = &mut groups[gi];
        let mut bb = Bbox::empty();
        for &p in loops.iter().flatten() { bb.add(p); g.bb.add(p); }
        let loops2 = loops.iter().map(|lp| lp.iter().map(|&p| g.f.to2(p)).collect()).collect();
        g.polys.push(polys.len());
        polys.push(Poly { loops2, loops3: loops.clone(), owner, open, solid, group: gi, bb: bb.grow(tol), sid, body });
    }
    for g in groups.iter_mut() { g.bb = g.bb.grow(tol); }
    // 2. lines: the bars, the plate edges, the intersection lines of plates
    let mut segs: Vec<Seg> = Vec::new();
    for &(a, b, o) in &inp.lines {
        if dist(a, b) > tol { segs.push(Seg { a, b, owner: o, soft: false }); }
    }
    // the edges of the facets: an edge between two facets of one surface – once, soft
    let bits = |p: V3| p.map(|x| (x + 0.0).to_bits());
    let ekey = |a: V3, b: V3| { let (x, y) = (bits(a), bits(b)); if x < y { (x, y) } else { (y, x) } };
    let mut fe: HashMap<(usize, [u64; 3], [u64; 3]), (u32, i64, bool)> = HashMap::default();
    let pedges = |p: &Poly| -> Vec<(V3, V3)> { p.loops3.iter().flat_map(|lp| (0..lp.len()).map(move |i| (lp[i], lp[(i + 1) % lp.len()]))).collect() };
    for p in polys.iter().filter(|p| p.sid >= 0) {
        for (a, b) in pedges(p) {
            let (x, y) = ekey(a, b);
            let e = fe.entry((p.body, x, y)).or_insert((0, p.sid, true));
            e.0 += 1;
            e.2 &= e.1 == p.sid;
        }
    }
    let mut seen: HashSet<(usize, [u64; 3], [u64; 3])> = HashSet::default();
    for p in &polys {
        for (a, b) in pedges(p) {
            if dist(a, b) <= tol { continue; }
            let mut soft = false;
            if p.sid >= 0 {
                let (x, y) = ekey(a, b);
                if !seen.insert((p.body, x, y)) { continue; }
                soft = matches!(fe.get(&(p.body, x, y)), Some(&(2, _, true)));
            }
            segs.push(Seg { a, b, owner: -1, soft });
        }
    }
    let ptree = Bvh::new(polys.iter().map(|p| p.bb).collect());
    for i in 0..polys.len() {
        let mut cand: Vec<usize> = Vec::new();
        ptree.query(&polys[i].bb, &mut |j| { if j as usize > i { cand.push(j as usize); } true });
        cand.sort_unstable();
        for j in cand {
            let (pi, pj) = (&polys[i], &polys[j]);
            if pi.group == pj.group || (pi.body > 0 && pi.body == pj.body) { continue; }
            if pi.sid >= 0 && pi.sid == pj.sid { continue; }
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
                        segs.push(Seg { a: add(o, mul(t, s0)), b: add(o, mul(t, s1)), owner: -1, soft: false });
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
    let gtree = Bvh::new(groups.iter().map(|g| g.bb).collect());
    let near_groups = |b: &Bbox| -> Vec<usize> {
        let mut v = Vec::new();
        gtree.query(b, &mut |k| { v.push(k as usize); true });
        v.sort_unstable();
        v
    };
    for (i, s) in segs.iter().enumerate() {
        let len = dist(s.a, s.b);
        for gi in near_groups(&boxes[i]) {
            let g = &groups[gi];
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
        for gi in near_groups(&Bbox { lo: p, hi: p }) {
            let g = &groups[gi];
            if g.f.dist(p).abs() < tol && inside_group(g, &polys, p, tol) { embeds[gi].push(p); }
        }
    }
    // 4. pieces
    let mut verts = Verts::new(tol);
    let mut pieces: Vec<Piece> = Vec::new();
    let mut pmap: HashMap<(u32, u32), usize> = HashMap::default();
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
                pieces.push(Piece { a: w[0], b: w[1], owners: Vec::new(), cap: f64::INFINITY, soft: true });
                pieces.len() - 1
            });
            pieces[k].soft &= s.soft;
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
        let mut pbx = Bbox::empty();
        pbx.add(pa);
        pbx.add(pb);
        for gi in near_groups(&pbx) {
            let g = &groups[gi];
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
    drop(_g);
    let _g = stage("mesh: size field");
    // 5. the size field
    let t1 = std::time::Instant::now();
    let mut sp: Vec<(V3, f64)> = inp.size_pts.iter().map(|q| ([q[0], q[1], q[2]], q[3])).collect();
    if inp.features {
        // the pieces inside a solid (bars in concrete) are not features – the cover would refine the mesh
        // (nor the edges between the facets of one surface)
        let pv: Vec<(V3, V3, u32, u32)> = pieces.iter().filter(|p| !p.soft)
            .map(|p| (verts.p[p.a as usize], verts.p[p.b as usize], p.a, p.b))
            .filter(|q| sol.is_empty() || !sol.iter().any(|s| s.contains(lerp(q.0, q.1, 0.5), tol, false))).collect();
        sp.extend(feature_points(&pv, h, (h / 12.0).max(20.0 * tol)));
    }
    let kd = Kd::new(sp.iter().map(|x| x.0).collect(), sp.iter().map(|x| x.1).collect());
    let field = SizeField { h, g: inp.growth, refine, kd };
    out.stats.push(("size field".into(), t1.elapsed().as_secs_f64()));
    drop(_g);
    let _g = stage("mesh: edges");
    // 6. the pieces divided (in parallel)
    progress(2, 0.05, 0.1, 0.0);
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
    let in_solid = |p: V3| sol.iter().any(|s| s.contains(p, tol, false));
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
    let mut mid: HashMap<(u32, u32), u32> = HashMap::default();
    if full_quad {
        for c in &chains {
            for w in c.windows(2) {
                x.push(lerp(x[w[0] as usize], x[w[1] as usize], 0.5));
                mid.insert(ek(w[0], w[1]), (x.len() - 1) as u32);
            }
        }
    }
    out.stats.push(("edges".into(), t2.elapsed().as_secs_f64()));
    dbg_!("edges: {} nodes", x.len());
    if cancelled() { return Err(CANCELLED.into()); }
    drop(_g);
    let _g = stage("mesh: planes");
    // 7. the planes, in parallel
    let t3 = std::time::Instant::now();
    let jobs: Vec<usize> = (0..groups.len()).collect();
    let hi3 = if sol.is_empty() { 0.95 } else { 0.3 };                 // (the solids take most of the time)
    progress(3, 0.1, hi3, 0.0);
    let ndone = std::sync::atomic::AtomicUsize::new(0);
    let results: Vec<Result<FaceOut, String>> = jobs.par_iter().map(|&gi| {
        let r = mesh_plane(&groups[gi], &polys, &gcons[gi], &gemb[gi], &pieces, &chains, &x, &mid, &field, inp, mult, full_quad,
                           &in_solid);
        let n = ndone.fetch_add(1, std::sync::atomic::Ordering::Relaxed) + 1;
        progress(3, 0.1, hi3, n as f64 / jobs.len() as f64);
        r
    }).collect();
    out.stats.push(("planes".into(), t3.elapsed().as_secs_f64()));
    if cancelled() { return Err(CANCELLED.into()); }
    drop(_g);
    let _g = stage("mesh: output");
    // 8. the output
    let mut rmap: HashMap<Vec<i64>, u32> = HashMap::default();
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
            if full_quad {
                let m = mid[&ek(w[0], w[1])];
                out.bars.push([w[0], m, NONE, r]);
                out.bars.push([m, w[1], NONE, r]);
            } else {
                out.bars.push([w[0], w[1], NONE, r]);
            }
        }
    }
    let mut face_solid: Vec<bool> = Vec::new();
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
            out.faces.push([g[0], g[1], g[2], g[3], NONE, NONE, NONE, rid[r as usize]]);
            face_solid.push(fo.reg_tri.get(r as usize).copied().unwrap_or(false));
        }
    }
    for (i, &(_, o)) in inp.points.iter().enumerate() {
        if o >= 0 {
            let r = region(vec![o], &mut regions);
            out.points.push([point_nodes[i], r]);
        }
    }
    drop(_g);
    // 9. solids
    if !sol.is_empty() {
        let t4 = std::time::Instant::now();
        mesh_solids(&mut out, &mut x, &face_solid, &sol, &field, inp, &mut regions, &mut region)?;
        out.stats.push(("solids".into(), t4.elapsed().as_secs_f64()));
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
    reg_tri: Vec<bool>,                 // a region on / in a solid – triangles, constrained in the tetrahedra
    warnings: Vec<String>,
}

#[allow(clippy::too_many_arguments)]
fn mesh_plane(g: &Group, polys: &[Poly], cons: &[usize], emb: &[u32], pieces: &[Piece], chains: &[Vec<u32>],
              x: &[V3], mid: &HashMap<(u32, u32), u32>, field: &SizeField, inp: &Input, mult: f64, full_quad: bool,
              in_solid: &(dyn Fn(V3) -> bool + Sync)) -> Result<FaceOut, String> {
    let mut warnings = Vec::new();
    // the nodes: the chains of the constrained pieces and the embedded points
    let mut gl: Vec<u32> = Vec::new();                 // local node → global
    let mut lmap: HashMap<u32, u32> = HashMap::default();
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
    if gl.is_empty() { return Ok(FaceOut { new_pts: vec![], elems: vec![], reg_owners: vec![], reg_tri: vec![], warnings }); }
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
    // the regions on a solid face or inside a solid: triangles
    let mut reg_tri: Vec<bool> = vec![false; reg_polys.len()];
    for r in 0..nreg as usize {
        if let Some(k) = rkeep[r] {
            let ps = &reg_polys[k as usize];
            reg_tri[k as usize] = ps.iter().any(|&pi| polys[pi].solid) || in_solid(g.f.to3(m.centroid(rep[r])));
        }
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
    let cv: Vec<(f64, f64)> = cv.iter().map(|&t: &f64| ((4.0 * t).cos(), (4.0 * t).sin())).collect();
    let ckd = Kd::new(cp.clone(), vec![0.0; cp.len()]);
    let cross_f = |p: V2| -> f64 {
        let x3 = [p[0], p[1], 0.0];
        let d0 = match ckd.nearest(x3) { Some((_, d)) => d, None => return 0.0 };
        let (mut c, mut s) = (0.0, 0.0);
        ckd.within(x3, 2.0 * d0 + 1e-12, &mut |i, d| {
            let w = 1.0 / (d * d + 1e-6 * d0 * d0 + 1e-300);
            c += w * cv[i as usize].0;
            s += w * cv[i as usize].1;
        });
        s.atan2(c) / 4.0
    };
    let _q = stage("plane: frontal");
    if inp.quads { m.frontal(&size, Some(&cross_f), &reg_tri, max_pts); } else { m.frontal(&size, None, &reg_tri, max_pts); }
    dbg_!("plane: frontal done, {} points", m.p.len());
    if cancelled() { return Err(CANCELLED.into()); }
    drop(_q);
    let _q = stage("plane: flips");
    m.delaunay_flips();
    drop(_q);
    let _q = stage("plane: quadrilaterals");
    // the elements
    let mut p2: Vec<V2> = m.p.clone();
    let mut fixed: Vec<bool> = (0..p2.len()).map(|i| i < nfix).collect();
    let mut el: Vec<quad::Elem> = if inp.quads {
        quad::recombine(&m, 0.5, &reg_tri)
    } else {
        (0..m.t.len()).filter(|&t| m.alive[t]).map(|t| { let w = m.t[t]; ([w[0], w[1], w[2], NONE], m.reg[t]) }).collect()
    };
    drop(_q);
    let mut gid: Vec<Option<u32>> = vec![None; p2.len()];
    for (j, &v) in mv.iter().enumerate() { gid[v as usize] = Some(gl[j]); }
    // mesh vertex of a local node: mv; the constrained midpoints (quads)
    let mut fmid: HashMap<(u32, u32), u32> = HashMap::default();
    if full_quad {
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
    let _q = stage("plane: smoothing");
    if inp.smooth > 0 { quad::smooth(&mut p2, &el, &fixed, inp.smooth); }
    drop(_q);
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
    let reg_owners = reg_polys.iter().map(|ps| {
        let mut o: Vec<i64> = ps.iter().filter(|&&pi| !polys[pi].solid).map(|&pi| polys[pi].owner).filter(|&o| o >= 0).collect();
        o.extend(ps.iter().map(|&pi| polys[pi].sid).filter(|&k| k >= 0).map(|k| -10 - k));
        o
    }).collect();
    Ok(FaceOut { new_pts, elems, reg_owners, reg_tri, warnings })
}

/// The tetrahedra of the solids: the surface triangles (faces on / in solids), the bars and points inside as the
/// constraints; the boundary recovered (the Steiner points split the bars and faces that share them), the regions
/// classified, refined by the size field graded from the surface, optimised; TET10 with the midside nodes shared
/// with the bars and faces lying on tet edges.
#[allow(clippy::too_many_arguments)]
/// The points added in the refinement of solids per (volume / size³) – for the progress only.
const REFINE_POINTS: f64 = 1.45;

fn mesh_solids<R: FnMut(Vec<i64>, &mut Vec<Vec<i64>>) -> u32>(
        out: &mut Output, x: &mut Vec<V3>, face_solid: &[bool], sol: &[Solid], field: &SizeField, inp: &Input,
        regions: &mut Vec<Vec<i64>>, region: &mut R) -> Result<(), String> {
    let _g = stage("tets: surface nodes");
    let tol = inp.tol;
    // the constraints (global nodes)
    let mut cf: Vec<([u32; 3], u32)> = Vec::new();
    let mut keepf = vec![true; out.faces.len()];
    for (i, f) in out.faces.iter().enumerate() {
        if !face_solid.get(i).copied().unwrap_or(false) { continue; }
        keepf[i] = false;
        cf.push(([f[0], f[1], f[2]], f[7]));
        if f[3] != NONE { cf.push(([f[0], f[2], f[3]], f[7])); }
    }
    let mut ce: Vec<(u32, u32, u32)> = Vec::new();
    let mut keepb = vec![true; out.bars.len()];
    for (i, b) in out.bars.iter().enumerate() {
        let m = lerp(x[b[0] as usize], x[b[1] as usize], 0.5);
        if sol.iter().any(|s| s.contains(m, tol, true)) { ce.push((b[0], b[1], b[3])); keepb[i] = false; }
    }
    let mut gv: Vec<u32> = Vec::new();
    {
        let mut seen: HashSet<u32> = HashSet::default();
        for (f, _) in &cf { for &v in f { if seen.insert(v) { gv.push(v); } } }
        for &(a, b, _) in &ce { for v in [a, b] { if seen.insert(v) { gv.push(v); } } }
        for pt in &out.points {
            let v = pt[0];
            if !seen.contains(&v) && sol.iter().any(|s| s.contains(x[v as usize], tol, false)) { seen.insert(v); gv.push(v); }
        }
    }
    if gv.len() < 4 { return Err("bryła bez powierzchni – sprawdź warstwy brył".into()); }
    let pts: Vec<V3> = gv.iter().map(|&g| x[g as usize]).collect();
    let mut bb = Bbox::empty();
    for &p in &pts { bb.add(p); }
    let scale = bb.diag().max(1e-9);
    let mut m = Mesh3::new(bb.lo, bb.hi);
    let mut m2g: Vec<u32> = vec![NONE; 4];
    let mut g2m: HashMap<u32, u32> = HashMap::with_capacity_and_hasher(gv.len(), Default::default());
    for (n, i) in morton_order(&pts).into_iter().enumerate() {
        if n % 4096 == 0 {
            if cancelled() { return Err(CANCELLED.into()); }
            progress(4, 0.3, 0.4, n as f64 / pts.len() as f64);
        }
        let v = m.insert(pts[i], m.hint, false, 1e-12 * scale).map_err(|e| format!("bryły: wstawianie węzła ({e})"))?;
        if v as usize >= m2g.len() { m2g.resize(v as usize + 1, NONE); }
        if m2g[v as usize] == NONE { m2g[v as usize] = gv[i]; }
        g2m.insert(gv[i], v);
    }
    if cancelled() { return Err(CANCELLED.into()); }
    let tt = std::time::Instant::now();
    dbg_!("solids: {} nodes inserted, {} faces, {} edges", gv.len(), cf.len(), ce.len());
    let mut cfm: Vec<([u32; 3], u32)> = cf.iter().map(|(f, t)| (f.map(|v| g2m[&v]), *t)).collect();
    let mut cem: Vec<(u32, u32, u32)> = ce.iter().map(|&(a, b, t)| (g2m[&a], g2m[&b], t)).collect();
    let max_splits = 5 * (cfm.len() + cem.len()) + 1000;
    // the edges shared with the faces and bars that are not constraints here stay
    let mut fixed: HashSet<(u32, u32)> = HashSet::default();
    {
        let mut fix = |a: u32, b: u32| {
            if let (Some(&p), Some(&q)) = (g2m.get(&a), g2m.get(&b)) { fixed.insert((p.min(q), p.max(q))); }
        };
        for (i, f) in out.faces.iter().enumerate() {
            if !keepf[i] { continue; }
            let k = if f[3] == NONE { 3 } else { 4 };
            for j in 0..k { fix(f[j], f[(j + 1) % k]); }
        }
        for b in &out.bars { fix(b[0], b[1]); }
    }
    drop(_g);
    let _g = stage("tets: boundary recovery");
    progress(5, 0.4, 0.45, 0.0);
    let splits = recover(&mut m, &mut cem, &mut cfm, &fixed, max_splits)?;
    dbg_!("solids: recovered, {} Steiner points  {:.2} s", splits.len(), tt.elapsed().as_secs_f64());
    // the Steiner points: global nodes; the bars and faces outside the constraints that share a split edge
    m2g.resize(m.p.len(), NONE);
    for sp in &splits {
        let mi = match *sp { Split::Edge(_, _, mi) => mi, Split::Face(_, _, _, mi) => mi };
        x.push(m.p[mi as usize]);
        m2g[mi as usize] = (x.len() - 1) as u32;
    }
    {
        let mut fmap: HashMap<(u32, u32), Vec<usize>> = HashMap::default();
        let mut bmap: HashMap<(u32, u32), Vec<usize>> = HashMap::default();
        let nn = |f: &[u32; 8]| if f[3] == NONE { 3 } else { 4 };
        for (i, f) in out.faces.iter().enumerate() {
            if !keepf[i] { continue; }
            let n = nn(f);
            for j in 0..n { fmap.entry(ek(f[j], f[(j + 1) % n])).or_default().push(i); }
        }
        for (i, b) in out.bars.iter().enumerate() { if keepb[i] { bmap.entry(ek(b[0], b[1])).or_default().push(i); } }
        for sp in &splits {
            let (a, b, mi) = match *sp { Split::Edge(a, b, mi) => (m2g[a as usize], m2g[b as usize], m2g[mi as usize]), _ => continue };
            for i in bmap.remove(&ek(a, b)).unwrap_or_default() {
                let bar = out.bars[i];
                out.bars[i] = [bar[0], mi, NONE, bar[3]];
                out.bars.push([mi, bar[1], NONE, bar[3]]);
                keepb.push(true);
                bmap.entry(ek(bar[0], mi)).or_default().push(i);
                bmap.entry(ek(mi, bar[1])).or_default().push(out.bars.len() - 1);
            }
            for i in fmap.remove(&ek(a, b)).unwrap_or_default() {
                let f = out.faces[i];
                let n = nn(&f);
                let j = match (0..n).find(|&j| ek(f[j], f[(j + 1) % n]) == ek(a, b)) { Some(j) => j, None => continue };
                for jj in 0..n { if let Some(l) = fmap.get_mut(&ek(f[jj], f[(jj + 1) % n])) { l.retain(|&k| k != i); } }
                let c = |k: usize| f[(j + k) % n];
                let parts: Vec<[u32; 3]> = if n == 3 { vec![[c(0), mi, c(2)], [mi, c(1), c(2)]] }
                                           else { vec![[c(0), mi, c(3)], [mi, c(1), c(2)], [mi, c(2), c(3)]] };
                for (k, t) in parts.iter().enumerate() {
                    let row = [t[0], t[1], t[2], NONE, NONE, NONE, NONE, f[7]];
                    let idx = if k == 0 { out.faces[i] = row; i } else { out.faces.push(row); keepf.push(true); out.faces.len() - 1 };
                    for jj in 0..3 { fmap.entry(ek(t[jj], t[(jj + 1) % 3])).or_default().push(idx); }
                }
            }
        }
    }
    // the regions: the solids containing them (the largest tetrahedron of a region as its sample)
    let (reg, nreg) = m.regions();
    let mut best: Vec<(f64, u32)> = vec![(-1.0, NONE); nreg as usize];
    for t in 0..m.t.len() {
        if !m.alive[t] { continue; }
        let w = m.t[t];
        if w.iter().any(|&v| v < 4) { best[reg[t] as usize] = (f64::INFINITY, NONE); continue; }
        let q = m.quality(w);
        let r = reg[t] as usize;
        if best[r].0 != f64::INFINITY && q > best[r].0 { best[r] = (q, t as u32); }
    }
    let mut rsol: Vec<Option<(u32, f64)>> = vec![None; nreg as usize];    // output region, the size cap
    for r in 0..nreg as usize {
        let t = best[r].1;
        if t == NONE { continue; }
        let c = m.centroid(t);
        let mut ow: Vec<i64> = sol.iter().filter(|s| s.contains(c, tol, false)).map(|s| s.owner).collect();
        if ow.is_empty() { continue; }
        ow.sort();
        ow.dedup();
        let cap = ow.iter().map(|&o| inp.owner_size.get(o as usize).copied().filter(|&s| s > 0.0).unwrap_or(f64::INFINITY))
            .fold(f64::INFINITY, f64::min);
        rsol[r] = Some((region(ow, regions), cap));
    }
    let keep: Vec<bool> = (0..m.t.len()).map(|t| m.alive[t] && rsol[reg[t] as usize].is_some()).collect();
    let mut lreg: Vec<(u32, f64)> = Vec::new();                         // local region → (output region, cap)
    let mut lmap: HashMap<u32, u32> = HashMap::default();
    for t in 0..m.t.len() {
        if keep[t] {
            let (orr, cap) = rsol[reg[t] as usize].unwrap();
            let l = *lmap.entry(orr).or_insert_with(|| { lreg.push((orr, cap)); (lreg.len() - 1) as u32 });
            m.reg[t] = l;
        }
    }
    m.drop_tets(&keep);
    if lreg.is_empty() { return Err("nie znaleziono wnętrza bryły – sprawdź, czy bryły są zamknięte".into()); }
    drop(_g);
    let _g = stage("tets: size");
    // the size: the field, the caps of the solids, graded from the surface segments
    let nfix = m.p.len();
    let mut bl: HashMap<u32, (f64, u32)> = HashMap::default();
    for (f, _) in &cfm {
        for j in 0..3 {
            let (a, b) = (f[j], f[(j + 1) % 3]);
            let l = dist(m.p[a as usize], m.p[b as usize]);
            for v in [a, b] { let e = bl.entry(v).or_insert((0.0, 0)); e.0 += l; e.1 += 1; }
        }
    }
    let (bp, bv): (Vec<V3>, Vec<f64>) = bl.iter().map(|(&v, &(l, n))| (m.p[v as usize], l / n as f64)).unzip();
    let bkd = Kd::new(bp, bv);
    let gr = inp.growth;
    let caps: Vec<f64> = lreg.iter().map(|x| x.1).collect();
    let size = |p: V3| -> f64 { bkd.min_graded(p, gr, field.eval(p)) };
    let cap = |r: u32| -> f64 { caps.get(r as usize).copied().unwrap_or(f64::INFINITY) };
    // the points to add: about 1.45 per size³, the size at the middle of every tetrahedron cut by its vertices (the
    // long ones of the start: the mean of 1/size³ over a few points)
    let est: f64 = (0..m.t.len()).filter(|&t| m.alive[t]).map(|t| {
        let w = m.t[t].map(|v| m.p[v as usize]);
        let v6 = dot(sub(w[1], w[0]), cross(sub(w[2], w[0]), sub(w[3], w[0]))).abs();
        let c = m.centroid(t as u32);
        let s: f64 = [c, lerp(c, w[0], 0.5), lerp(c, w[1], 0.5), lerp(c, w[2], 0.5), lerp(c, w[3], 0.5)].iter()
            .map(|&p| size(p).min(cap(m.reg[t])).max(1e-9).powi(-3)).sum::<f64>() / 5.0;
        v6 / 6.0 * s
    }).sum::<f64>() * REFINE_POINTS;
    let vol: f64 = (0..m.t.len()).filter(|&t| m.alive[t]).map(|t| {
        let w = m.t[t];
        let (a, b, c, d) = (m.p[w[0] as usize], m.p[w[1] as usize], m.p[w[2] as usize], m.p[w[3] as usize]);
        dot(sub(b, a), cross(sub(c, a), sub(d, a))).abs() / 6.0
    }).sum();
    let hmin = (inp.h / 64.0).max(tol * 4.0);
    let max_pts = ((vol / (hmin * hmin * hmin)) as usize).clamp(1000, 50_000_000);
    m.cedges = cem.iter().map(|&(a, b, _)| crate::tet::ekey(a, b)).collect();
    drop(_g);
    let _g = stage("tets: refinement");
    let added = m.refine(&size, &cap, max_pts, false, est);
    dbg_!("solids: points expected {:.0}", est);
    dbg_!("solids: refined, {} points  {:.2} s", added, tt.elapsed().as_secs_f64());
    if cancelled() { return Err(CANCELLED.into()); }
    drop(_g);
    let _g = stage("tets: optimisation");
    let cedges = m.cedges.clone();
    m.optimise(nfix, &cedges, inp.smooth.clamp(2, 5));
    // the flat tetrahedra left (across a wall thinner than the size): a point inside, optimised again
    if m.refine(&size, &cap, max_pts, true, 0.0) > 0 { m.optimise(nfix, &cedges, 2); }
    dbg_!("solids: optimised  {:.2} s", tt.elapsed().as_secs_f64());
    if cancelled() { return Err(CANCELLED.into()); }
    drop(_g);
    let _g = stage("tets: output");
    // the new nodes, TET10
    m2g.resize(m.p.len(), NONE);
    for v in nfix..m.p.len() {
        if m.vt[v] == NONE { continue; }
        x.push(m.p[v]);
        m2g[v] = (x.len() - 1) as u32;
    }
    let mut mids: HashMap<(u32, u32), u32> = HashMap::default();
    let mut mid = |a: u32, b: u32, x: &mut Vec<V3>| -> u32 {
        *mids.entry(ek(a, b)).or_insert_with(|| { x.push(lerp(x[a as usize], x[b as usize], 0.5)); (x.len() - 1) as u32 })
    };
    let (mut qmin, mut qsum, mut nq) = (f64::INFINITY, 0.0, 0usize);
    for t in 0..m.t.len() {
        if !m.alive[t] { continue; }
        let w = m.t[t];
        let q = m.quality(w);
        qmin = qmin.min(q);
        qsum += q;
        nq += 1;
        let c = [m2g[w[0] as usize], m2g[w[2] as usize], m2g[w[1] as usize], m2g[w[3] as usize]];   // positive det J
        if c.iter().any(|&v| v == NONE) { return Err("element bryły na wierzchołku pomocniczym".into()); }
        let mut e = [0u32; 11];
        e[..4].copy_from_slice(&c);
        for (k, (i, j)) in [(0, 1), (1, 2), (2, 0), (0, 3), (2, 3), (1, 3)].into_iter().enumerate() { e[4 + k] = mid(c[i], c[j], x); }
        e[10] = lreg[m.reg[t] as usize].0;
        out.tets.push(e);
    }
    let _ = tet_quality;
    // the faces and bars: the constrained ones quadratic where they lie on tet edges
    let mut faces: Vec<[u32; 8]> = out.faces.iter().zip(keepf.iter()).filter(|(_, &k)| k).map(|(f, _)| *f).collect();
    for (f, tag) in &cfm {
        let g = f.map(|v| m2g[v as usize]);
        let mm = |a: u32, b: u32| mids.get(&ek(a, b)).copied().unwrap_or(NONE);
        let row = [g[0], g[1], g[2], NONE, mm(g[0], g[1]), mm(g[1], g[2]), mm(g[2], g[0]), *tag];
        if regions.get(*tag as usize).map_or(true, |o| o.is_empty()) { continue; }   // a bare solid face
        faces.push(row);
    }
    out.faces = faces;
    let mut bars: Vec<[u32; 4]> = out.bars.iter().zip(keepb.iter()).filter(|(_, &k)| k).map(|(b, _)| *b).collect();
    for &(a, b, tag) in &cem {
        let (ga, gb) = (m2g[a as usize], m2g[b as usize]);
        bars.push([ga, gb, mids.get(&ek(ga, gb)).copied().unwrap_or(NONE), tag]);
    }
    out.bars = bars;
    out.stats.push(("tets".into(), nq as f64));
    out.stats.push(("tet quality min".into(), qmin));
    out.stats.push(("tet quality mean".into(), qsum / nq.max(1) as f64));
    out.stats.push(("steiner".into(), splits.len() as f64));
    Ok(())
}
