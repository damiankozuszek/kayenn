//! A 3D Delaunay tetrahedralisation: Bowyer–Watson insertion with exact predicates (Shewchuk), constrained faces
//! (the cavity never crosses them), the recovery of the boundary (missing edges and faces split by Steiner points –
//! the splits are returned, so the plates and bars sharing them are split the same way), the regions, Delaunay
//! refinement by the size field, quality optimisation (smoothing, 2-3 and 3-2 flips).

use std::cmp::Ordering;
use std::collections::BinaryHeap;
use rayon::prelude::*;
use robust::{insphere, orient3d, Coord3D};
use crate::geom::*;
use crate::seq::{levels, pass};

pub const NONE: u32 = u32::MAX;

#[inline] fn c3(p: V3) -> Coord3D<f64> { Coord3D { x: p[0], y: p[1], z: p[2] } }
#[inline] pub fn fkey(a: u32, b: u32, c: u32) -> [u32; 3] { let mut k = [a, b, c]; k.sort_unstable(); k }
#[inline] pub fn ekey(a: u32, b: u32) -> (u32, u32) { if a < b { (a, b) } else { (b, a) } }

/// The mean ratio of a tetrahedron: 12·(3V)^(2/3) / Σl² (1 – regular; ≤ 0 – inverted).
pub fn tet_quality(a: V3, b: V3, c: V3, d: V3) -> f64 {
    let v = dot(sub(b, a), cross(sub(c, a), sub(d, a))) / 6.0;      // > 0 for the orientation of orient3d < 0
    let v = -v;
    let s: f64 = [(a, b), (a, c), (a, d), (b, c), (b, d), (c, d)].iter().map(|&(x, y)| { let e = sub(x, y); dot(e, e) }).sum();
    if s <= 0.0 { return -1.0; }
    if v <= 0.0 { return v / s; }
    12.0 * (3.0 * v).powf(2.0 / 3.0) / s
}

/// A step of the boundary recovery: an edge (a, b) split at m, or a face (a, b, c) split at m.
#[derive(Clone, Copy, Debug)]
pub enum Split { Edge(u32, u32, u32), Face(u32, u32, u32, u32) }

pub struct Mesh3 {
    pub p: Vec<V3>,
    pub t: Vec<[u32; 4]>,              // orient3d(t0, t1, t2, t3) > 0
    pub nb: Vec<[u32; 4]>,             // across the face opposite the vertex k
    pub alive: Vec<bool>,
    pub reg: Vec<u32>,
    pub vt: Vec<u32>,
    pub cons: HashSet<[u32; 3]>,
    pub cedges: HashSet<(u32, u32)>,   // edges a refinement point must not remove (bars inside a solid)
    free: Vec<u32>,
    mark: Vec<u32>,
    stamp: u32,
    mark2: Vec<u32>,
    stamp2: u32,
    pub hint: u32,
    pub new_tets: Vec<u32>,
}

impl Mesh3 {
    pub fn new(lo: V3, hi: V3) -> Mesh3 {
        let c = mul(add(lo, hi), 0.5);
        let r = dist(lo, hi).max(1e-9);
        let s = 30.0 * r;
        let mut p = vec![add(c, [s, s, s]), add(c, [s, -s, -s]), add(c, [-s, s, -s]), add(c, [-s, -s, s])];
        if orient3d(c3(p[0]), c3(p[1]), c3(p[2]), c3(p[3])) < 0.0 { p.swap(2, 3); }
        Mesh3 {
            p, t: vec![[0, 1, 2, 3]], nb: vec![[NONE; 4]], alive: vec![true], reg: vec![0], vt: vec![0; 4],
            cons: HashSet::default(), cedges: HashSet::default(), free: Vec::new(), mark: vec![0], stamp: 0, mark2: vec![0], stamp2: 0, hint: 0,
            new_tets: Vec::new(),
        }
    }

    #[inline] fn orient_v(&self, v: [u32; 4]) -> f64 {
        orient3d(c3(self.p[v[0] as usize]), c3(self.p[v[1] as usize]), c3(self.p[v[2] as usize]), c3(self.p[v[3] as usize]))
    }
    #[inline] fn orient_rep(&self, t: u32, k: usize, q: V3) -> f64 {
        let v = self.t[t as usize];
        let mut pp = [self.p[v[0] as usize], self.p[v[1] as usize], self.p[v[2] as usize], self.p[v[3] as usize]];
        pp[k] = q;
        orient3d(c3(pp[0]), c3(pp[1]), c3(pp[2]), c3(pp[3]))
    }
    #[inline] pub fn face(&self, t: u32, k: usize) -> [u32; 3] {
        let v = self.t[t as usize];
        let mut f = [0u32; 3];
        let mut j = 0;
        for i in 0..4 { if i != k { f[j] = v[i]; j += 1; } }
        f.sort_unstable();
        f
    }
    fn kface(&self, y: u32, f: &[u32; 3]) -> Option<usize> {
        let v = self.t[y as usize];
        let k = (0..4).find(|&i| !f.contains(&v[i]))?;
        if (0..4).filter(|&i| i != k).all(|i| f.contains(&v[i])) { Some(k) } else { None }
    }

    fn add_tet(&mut self, v: [u32; 4], n: [u32; 4], reg: u32) -> u32 {
        let i = if let Some(i) = self.free.pop() {
            let iu = i as usize;
            self.t[iu] = v; self.nb[iu] = n; self.alive[iu] = true; self.reg[iu] = reg;
            i
        } else {
            self.t.push(v); self.nb.push(n); self.alive.push(true); self.reg.push(reg);
            self.mark.push(0); self.mark2.push(0);
            (self.t.len() - 1) as u32
        };
        for &x in &v { self.vt[x as usize] = i; }
        i
    }
    fn kill(&mut self, i: u32) { self.alive[i as usize] = false; self.free.push(i); }

    fn any_alive(&self) -> Option<u32> { (0..self.t.len()).find(|&i| self.alive[i]).map(|i| i as u32) }

    fn locate_brute(&self, q: V3) -> Option<u32> {
        (0..self.t.len()).find(|&i| self.alive[i] && (0..4).all(|k| self.orient_rep(i as u32, k, q) >= 0.0)).map(|i| i as u32)
    }

    pub fn locate(&self, q: V3, start: u32, stop_at_cons: bool) -> Option<u32> {
        let mut t = if start != NONE && (start as usize) < self.t.len() && self.alive[start as usize] { start } else { self.any_alive()? };
        let lim = 4 * self.t.len() + 1000;
        let mut steps = 0usize;
        loop {
            steps += 1;
            if steps > lim { return if stop_at_cons { None } else { self.locate_brute(q) }; }
            let mut moved = false;
            for j in 0..4 {
                let k = (j + steps) % 4;
                if self.orient_rep(t, k, q) < 0.0 {
                    let nt = self.nb[t as usize][k];
                    if nt == NONE || (stop_at_cons && self.cons.contains(&self.face(t, k))) { return None; }
                    t = nt;
                    moved = true;
                    break;
                }
            }
            if !moved { return Some(t); }
        }
    }

    fn reconnect(&mut self, t0: u32, old: u32) -> Vec<u32> {
        self.stamp += 1;
        let st = self.stamp;
        let mut out = vec![t0];
        self.mark[t0 as usize] = st;
        let mut stack = vec![t0];
        while let Some(x) = stack.pop() {
            for k in 0..4 {
                let y = self.nb[x as usize][k];
                if y != NONE && self.mark[y as usize] == old { self.mark[y as usize] = st; out.push(y); stack.push(y); }
            }
        }
        out
    }

    /// Bowyer–Watson insertion (the cavity does not cross constrained faces); an existing vertex nearer than dup is
    /// returned instead. new_tets – the tetrahedra made.
    pub fn insert(&mut self, q: V3, start: u32, stop_at_cons: bool, dup: f64) -> Result<u32, &'static str> {
        let t0 = self.locate(q, start, stop_at_cons).ok_or("outside")?;
        for &v in &self.t[t0 as usize] { if dist(self.p[v as usize], q) <= dup { return Ok(v); } }
        let pi = self.p.len() as u32;
        self.p.push(q);
        self.vt.push(NONE);
        self.stamp += 1;
        let st = self.stamp;
        let mut cav = vec![t0];
        self.mark[t0 as usize] = st;
        let mut stack = vec![t0];
        while let Some(x) = stack.pop() {
            for k in 0..4 {
                let y = self.nb[x as usize][k];
                if y == NONE || self.mark[y as usize] == st { continue; }
                if self.cons.contains(&self.face(x, k)) { continue; }
                let w = self.t[y as usize];
                if insphere(c3(self.p[w[0] as usize]), c3(self.p[w[1] as usize]), c3(self.p[w[2] as usize]), c3(self.p[w[3] as usize]), c3(q)) > 0.0 {
                    self.mark[y as usize] = st;
                    cav.push(y);
                    stack.push(y);
                }
            }
        }
        let mut bnd: Vec<(u32, usize, u32)> = Vec::new();
        let mut guard = 0;
        loop {
            guard += 1;
            if guard > 500 { self.p.pop(); self.vt.pop(); return Err("cavity"); }
            bnd.clear();
            let cur = self.stamp;
            let mut fix: Option<(u32, u32)> = None;
            'o: for &x in &cav {
                for k in 0..4 {
                    let y = self.nb[x as usize][k];
                    if y != NONE && self.mark[y as usize] == cur { continue; }
                    let o = self.orient_rep(x, k, q);
                    if o > 0.0 { bnd.push((x, k, y)); continue; }
                    let cf = self.cons.contains(&self.face(x, k));
                    fix = Some((x, if o == 0.0 && y != NONE && !cf { y } else { NONE }));
                    break 'o;
                }
            }
            match fix {
                None => break,
                Some((_, y)) if y != NONE => { self.mark[y as usize] = cur; cav.push(y); }
                Some((x, _)) => {
                    if x == t0 { self.p.pop(); self.vt.pop(); return Err("degenerate"); }
                    self.mark[x as usize] = 0;
                    cav = self.reconnect(t0, cur);
                }
            }
        }
        if stop_at_cons && !self.cedges.is_empty() {
            // a protected edge inside the cavity must stay an edge of its boundary
            let mut be: HashSet<(u32, u32)> = HashSet::with_capacity_and_hasher(bnd.len() * 3, Default::default());
            for &(x, k, _) in &bnd {
                let f = self.face(x, k);
                be.insert(ekey(f[0], f[1])); be.insert(ekey(f[1], f[2])); be.insert(ekey(f[0], f[2]));
            }
            for &x in &cav {
                let w = self.t[x as usize];
                for a in 0..4 {
                    for b in a + 1..4 {
                        let e = ekey(w[a], w[b]);
                        if self.cedges.contains(&e) && !be.contains(&e) { self.p.pop(); self.vt.pop(); return Err("edge"); }
                    }
                }
            }
        }
        let reg = self.reg[t0 as usize];
        let made_v: Vec<([u32; 4], usize, u32, [u32; 3])> = bnd.iter().map(|&(x, k, y)| {
            let mut v = self.t[x as usize];
            let f = self.face(x, k);
            v[k] = pi;
            (v, k, y, f)
        }).collect();
        for &x in &cav { self.kill(x); }
        self.new_tets.clear();
        let mut fmap: Vec<([u32; 3], u32, usize)> = Vec::with_capacity(made_v.len() * 2);
        for (v, k, y, f) in made_v {
            let mut n = [NONE; 4];
            n[k] = y;
            let nt = self.add_tet(v, n, reg);
            if y != NONE { if let Some(ky) = self.kface(y, &f) { self.nb[y as usize][ky] = nt; } }
            for j in 0..4 {
                if j == k { continue; }
                let key = self.face(nt, j);
                if let Some(pos) = fmap.iter().position(|x| x.0 == key) {
                    let (_, o, oj) = fmap.swap_remove(pos);
                    self.nb[nt as usize][j] = o;
                    self.nb[o as usize][oj] = nt;
                } else {
                    fmap.push((key, nt, j));
                }
            }
            self.new_tets.push(nt);
        }
        self.hint = self.new_tets[0];
        Ok(pi)
    }

    /// The tetrahedra around a vertex.
    pub fn around(&mut self, v: u32, out: &mut Vec<u32>) {
        out.clear();
        let t0 = self.vt[v as usize];
        if t0 == NONE || !self.alive[t0 as usize] || !self.t[t0 as usize].contains(&v) { return; }
        self.stamp2 += 1;
        let st = self.stamp2;
        self.mark2[t0 as usize] = st;
        out.push(t0);
        let mut i = 0;
        while i < out.len() {
            let x = out[i];
            i += 1;
            let w = self.t[x as usize];
            for k in 0..4 {
                if w[k] == v { continue; }
                let y = self.nb[x as usize][k];
                if y != NONE && self.mark2[y as usize] != st { self.mark2[y as usize] = st; out.push(y); }
            }
        }
    }

    pub fn has_edge(&mut self, a: u32, b: u32, buf: &mut Vec<u32>) -> bool {
        self.around(a, buf);
        buf.iter().any(|&t| self.t[t as usize].contains(&b))
    }
    pub fn has_face(&mut self, a: u32, b: u32, c: u32, buf: &mut Vec<u32>) -> bool {
        self.around(a, buf);
        buf.iter().any(|&t| { let w = self.t[t as usize]; w.contains(&b) && w.contains(&c) })
    }

    pub fn regions(&self) -> (Vec<u32>, u32) {
        let mut r = vec![NONE; self.t.len()];
        let mut n = 0u32;
        for s in 0..self.t.len() {
            if !self.alive[s] || r[s] != NONE { continue; }
            r[s] = n;
            let mut stack = vec![s as u32];
            while let Some(x) = stack.pop() {
                for k in 0..4 {
                    let y = self.nb[x as usize][k];
                    if y == NONE || r[y as usize] != NONE { continue; }
                    if self.cons.contains(&self.face(x, k)) { continue; }
                    r[y as usize] = n;
                    stack.push(y);
                }
            }
            n += 1;
        }
        (r, n)
    }

    pub fn drop_tets(&mut self, keep: &[bool]) {
        for i in 0..self.t.len() {
            if self.alive[i] && !keep[i] {
                for k in 0..4 {
                    let y = self.nb[i][k];
                    if y != NONE { if let Some(ky) = (0..4).find(|&j| self.nb[y as usize][j] == i as u32) { self.nb[y as usize][ky] = NONE; } }
                }
                self.kill(i as u32);
            }
        }
        self.fix_vt();
    }

    pub fn fix_vt(&mut self) {
        for v in self.vt.iter_mut() { *v = NONE; }
        for i in 0..self.t.len() { if self.alive[i] { for &x in &self.t[i] { self.vt[x as usize] = i as u32; } } }
    }

    /// The neighbours of every live tetrahedron rebuilt from the faces (after flips).
    pub fn rebuild_nb(&mut self) {
        let mut fmap: HashMap<[u32; 3], (u32, usize)> = HashMap::with_capacity_and_hasher(self.t.len() * 2, Default::default());
        for i in 0..self.t.len() {
            if !self.alive[i] { continue; }
            self.nb[i] = [NONE; 4];
            for k in 0..4 {
                let key = self.face(i as u32, k);
                if let Some((o, ok)) = fmap.remove(&key) {
                    self.nb[i][k] = o;
                    self.nb[o as usize][ok] = i as u32;
                } else {
                    fmap.insert(key, (i as u32, k));
                }
            }
        }
        self.fix_vt();
    }

    pub fn circum(&self, t: u32) -> (V3, f64) {
        let w = self.t[t as usize];
        let a = self.p[w[0] as usize];
        let b = sub(self.p[w[1] as usize], a);
        let c = sub(self.p[w[2] as usize], a);
        let d = sub(self.p[w[3] as usize], a);
        let den = 2.0 * dot(b, cross(c, d));
        if den.abs() < 1e-300 { return (a, f64::INFINITY); }
        let n = add(add(mul(cross(c, d), dot(b, b)), mul(cross(d, b), dot(c, c))), mul(cross(b, c), dot(d, d)));
        let u = mul(n, 1.0 / den);
        (add(a, u), norm(u))
    }
    pub fn centroid(&self, t: u32) -> V3 {
        let w = self.t[t as usize];
        let mut c = [0.0; 3];
        for &v in &w { c = add(c, self.p[v as usize]); }
        mul(c, 0.25)
    }
    pub fn quality(&self, v: [u32; 4]) -> f64 {
        tet_quality(self.p[v[0] as usize], self.p[v[1] as usize], self.p[v[2] as usize], self.p[v[3] as usize])
    }

    /// Delaunay refinement: a tetrahedron whose circumradius is too big for the local size gets a point at its
    /// circumcentre (inside its region; not too near an existing point).
    /// size – the size at a point (kept per vertex; a tetrahedron – the mean of its vertices), cap – the largest
    /// size in a region.
    /// slivers – only the flat tetrahedra get points (a pass after the optimisation).
    pub fn refine(&mut self, size: &dyn Fn(V3) -> f64, cap: &dyn Fn(u32) -> f64, max_pts: usize, slivers: bool, expected: f64) -> usize {
        const LIMIT: f64 = 1.25;
        const QSLIVER: f64 = 0.2;
        let ideal = 6f64.sqrt() / 4.0;                     // circumradius / edge of the regular tetrahedron
        #[derive(PartialEq)]
        struct It(f64, u32, u32);
        impl Eq for It {}
        impl PartialOrd for It { fn partial_cmp(&self, o: &Self) -> Option<Ordering> { Some(self.cmp(o)) } }
        impl Ord for It { fn cmp(&self, o: &Self) -> Ordering { self.0.partial_cmp(&o.0).unwrap_or(Ordering::Equal) } }
        let mut ver: Vec<u32> = vec![0; self.t.len()];
        let mut vs: Vec<f64> = self.p.iter().map(|&p| size(p)).collect();
        let ratio = |m: &Mesh3, vs: &Vec<f64>, t: u32| -> f64 {
            let (_, r) = m.circum(t);
            let w = m.t[t as usize];
            let h = (0.25 * w.iter().map(|&v| vs[v as usize]).sum::<f64>()).min(cap(m.reg[t as usize]));
            let q = m.quality(w);
            // a flat tetrahedron (a sliver – e.g. across a wall thinner than the size) also gets a point inside
            let s = if slivers && q < QSLIVER { LIMIT + 1.0 + QSLIVER - q } else { 0.0 };
            if slivers { s } else { r / (h * ideal) }
        };
        let mut heap = BinaryHeap::new();
        for i in 0..self.t.len() {
            if self.alive[i] { let r = ratio(self, &vs, i as u32); if r > LIMIT { heap.push(It(r, i as u32, 0)); } }
        }
        let mut added = 0usize;
        while let Some(It(_, t, v)) = heap.pop() {
            let tu = t as usize;
            if !self.alive[tu] || ver[tu] != v { continue; }
            if added >= max_pts || (added % 256 == 0 && cancelled()) { break; }
            if !slivers && added % 256 == 0 { progress(6, 0.45, 0.8, (added as f64 / expected.max(1.0)).min(0.99)); }
            let (cc, _) = self.circum(t);
            let cen = self.centroid(t);
            let sliver = slivers;
            let mut placed = None;
            let cands = if sliver { [cen, lerp(cen, cc, 0.25), lerp(cen, cc, 0.5)] } else { [cc, lerp(cen, cc, 0.5), cen] };
            for x in cands {
                if let Some(tl) = self.locate(x, t, true) {
                    if self.reg[tl as usize] == self.reg[tu] { placed = Some((x, tl)); break; }
                }
            }
            let (x, tl) = match placed { Some(p) => p, None => continue };
            let hx = size(x).min(cap(self.reg[tl as usize]));
            let gap = if sliver { 0.3 * hx } else { 0.45 * hx };   // never below a third of the size
            let mut near = false;
            let mut chk = vec![tl];
            for k in 0..4 { let y = self.nb[tl as usize][k]; if y != NONE { chk.push(y); } }
            'c: for &ct in &chk {
                for &vv in &self.t[ct as usize] {
                    if dist(self.p[vv as usize], x) < gap { near = true; break 'c; }
                }
            }
            if near { continue; }
            if let Ok(pi) = self.insert(x, tl, true, 1e-12 * hx) {
                if pi as usize != self.p.len() - 1 { continue; }
                added += 1;
                vs.push(hx);
                let nts = std::mem::take(&mut self.new_tets);
                for &nt in &nts {
                    let ni = nt as usize;
                    if ni >= ver.len() { ver.resize(ni + 1, 0); }
                    ver[ni] += 1;
                    let r = ratio(self, &vs, nt);
                    if r > LIMIT { heap.push(It(r, nt, ver[ni])); }
                }
            }
        }
        added
    }

    /// The tetrahedra around every vertex of the list (in the order of `around`).
    fn stars(&self, list: &[u32]) -> Vec<Vec<u32>> {
        list.par_iter().with_min_len(64).map(|&v| {
            let mut out = Vec::new();
            let t0 = self.vt[v as usize];
            if t0 == NONE || !self.alive[t0 as usize] || !self.t[t0 as usize].contains(&v) { return out; }
            out.push(t0);
            let mut i = 0;
            while i < out.len() {
                let x = out[i] as usize;
                i += 1;
                for k in 0..4 { let y = self.nb[x][k]; if self.t[x][k] != v && y != NONE && !out.contains(&y) { out.push(y); } }
            }
            out
        }).collect()
    }

    /// The free vertices of the list moved one after another by f(positions, the vertex, the tetrahedra around it).
    fn move_all(&mut self, list: &[u32], f: impl Fn(&[V3], u32, &[[u32; 4]]) -> V3 + Sync) {
        let st = self.stars(list);
        let t = &self.t;
        let lev = levels(list, self.p.len(), |k, g| for &x in &st[k] { for &u in &t[x as usize] { g(u); } });
        pass(&mut self.p, list, &lev, |p, k| {
            let v = list[k];
            if st[k].is_empty() { return p[v as usize]; }
            let w: Vec<[u32; 4]> = st[k].iter().map(|&x| t[x as usize]).collect();
            f(p, v, &w)
        });
    }

    fn vol6(&self, w: [u32; 4]) -> f64 {
        dot(sub(self.p[w[1] as usize], self.p[w[0] as usize]), cross(sub(self.p[w[2] as usize], self.p[w[0] as usize]), sub(self.p[w[3] as usize], self.p[w[0] as usize]))).abs()
    }

    /// New tetrahedra in place of old ones: the neighbours across the outer faces and between the new ones set.
    fn replace(&mut self, old: &[u32], new_v: &[[u32; 4]]) -> Vec<u32> {
        let reg = self.reg[old[0] as usize];
        let mut outer: Vec<([u32; 3], u32)> = Vec::with_capacity(8);
        for &o in old {
            for k in 0..4 {
                let y = self.nb[o as usize][k];
                if y != NONE && old.contains(&y) { continue; }
                outer.push((self.face(o, k), y));
            }
        }
        let mut made = Vec::with_capacity(new_v.len());
        for (i, &v) in new_v.iter().enumerate() {
            let t = if i < old.len() {
                let t = old[i];
                self.t[t as usize] = v;
                self.reg[t as usize] = reg;
                t
            } else { self.add_tet(v, [NONE; 4], reg) };
            made.push(t);
        }
        for &o in old.iter().skip(new_v.len()) { self.kill(o); }
        for &t in &made {
            self.nb[t as usize] = [NONE; 4];
            for &x in &self.t[t as usize] { self.vt[x as usize] = t; }
        }
        for i in 0..made.len() {
            let t = made[i];
            for k in 0..4 {
                let f = self.face(t, k);
                if let Some(&(_, y)) = outer.iter().find(|o| o.0 == f) {
                    self.nb[t as usize][k] = y;
                    if y != NONE { if let Some(ky) = self.kface(y, &f) { self.nb[y as usize][ky] = t; } }
                } else {
                    for &u in &made {
                        if u == t { continue; }
                        if let Some(ku) = self.kface(u, &f) { self.nb[t as usize][k] = u; self.nb[u as usize][ku] = t; }
                    }
                }
            }
        }
        made
    }

    /// The 2-3 flip of the face k of t when the worst of the tetrahedra gets better.
    fn flip23(&mut self, t: u32, k: usize) -> bool {
        let y = self.nb[t as usize][k];
        if y == NONE || self.reg[y as usize] != self.reg[t as usize] { return false; }
        let f = self.face(t, k);
        if self.cons.contains(&f) { return false; }
        let d = self.t[t as usize][k];
        let ky = match self.kface(y, &f) { Some(k) => k, None => return false };
        let e = self.t[y as usize][ky];
        let q0 = self.quality(self.t[t as usize]).min(self.quality(self.t[y as usize]));
        let mut nt = Vec::with_capacity(3);
        for (x, z) in [(f[0], f[1]), (f[1], f[2]), (f[2], f[0])] {
            let mut w = [x, z, d, e];
            if self.orient_v(w) < 0.0 { w.swap(0, 1); }
            if self.orient_v(w) <= 0.0 { return false; }
            nt.push(w);
        }
        let v0 = self.vol6(self.t[t as usize]) + self.vol6(self.t[y as usize]);
        let v1: f64 = nt.iter().map(|&w| self.vol6(w)).sum();
        if (v1 - v0).abs() > 1e-9 * v0.max(1e-300) { return false; }
        let q1 = nt.iter().map(|&w| self.quality(w)).fold(f64::INFINITY, f64::min);
        if q1 <= q0 + 1e-6 { return false; }
        self.replace(&[t, y], &nt);
        true
    }

    /// The 3-2 flip of the edge (a, b) of t (exactly three tetrahedra around it).
    fn flip32(&mut self, t: u32, a: u32, b: u32, cedges: &HashSet<(u32, u32)>) -> bool {
        if cedges.contains(&ekey(a, b)) { return false; }
        let mut ring = [t, NONE, NONE];
        let mut n = 1;
        let mut prev = NONE;
        let mut cur = t;
        loop {
            let w = self.t[cur as usize];
            let ks: Vec<usize> = (0..4).filter(|&i| w[i] != a && w[i] != b).collect();
            if ks.len() != 2 { return false; }
            let (n1, n2) = (self.nb[cur as usize][ks[0]], self.nb[cur as usize][ks[1]]);
            let next = if n1 != prev { n1 } else { n2 };
            if next == NONE { return false; }
            if next == t { break; }
            if n >= 3 { return false; }
            ring[n] = next;
            n += 1;
            prev = cur;
            cur = next;
        }
        if n != 3 { return false; }
        let reg = self.reg[t as usize];
        if ring.iter().any(|&x| self.reg[x as usize] != reg) { return false; }
        let ws: Vec<[u32; 4]> = ring.iter().map(|&x| self.t[x as usize]).collect();
        let mut r: Vec<u32> = Vec::with_capacity(3);
        for w in &ws { for &x in w { if x != a && x != b && !r.contains(&x) { r.push(x); } } }
        if r.len() != 3 { return false; }
        if r.iter().any(|&x| self.cons.contains(&fkey(a, b, x))) { return false; }
        let q0 = ws.iter().map(|&w| self.quality(w)).fold(f64::INFINITY, f64::min);
        let mut t1 = [r[0], r[1], r[2], a];
        let mut t2 = [r[0], r[1], r[2], b];
        if self.orient_v(t1) < 0.0 { t1.swap(0, 1); }
        if self.orient_v(t2) < 0.0 { t2.swap(0, 1); }
        if self.orient_v(t1) <= 0.0 || self.orient_v(t2) <= 0.0 { return false; }
        let v0: f64 = ws.iter().map(|&w| self.vol6(w)).sum();
        if (self.vol6(t1) + self.vol6(t2) - v0).abs() > 1e-9 * v0.max(1e-300) { return false; }
        let q1 = self.quality(t1).min(self.quality(t2));
        if q1 <= q0 + 1e-6 { return false; }
        self.replace(&ring, &[t1, t2]);
        true
    }

    /// The tetrahedra of a quality below q.
    fn worse(&self, q: f64) -> Vec<u32> {
        (0..self.t.len()).into_par_iter().with_min_len(4096).filter(|&t| self.alive[t] && self.quality(self.t[t]) < q).map(|t| t as u32).collect()
    }

    /// Quality optimisation: smoothing of the free vertices (index ≥ nfix; all in the first round, then those of
    /// the bad tetrahedra), 2-3 and 3-2 flips around the bad tetrahedra (not of constrained faces / edges), and
    /// a pattern search for the worst ones.
    pub fn optimise(&mut self, nfix: usize, cedges: &HashSet<(u32, u32)>, rounds: u32) {
        const QBAD: f64 = 0.7;
        for round in 0..rounds {
            if cancelled() { return; }
            let verts: Vec<u32> = if round == 0 { (nfix as u32..self.p.len() as u32).collect() } else {
                let mut v: Vec<u32> = Vec::new();
                for t in self.worse(QBAD) { for &x in &self.t[t as usize] { if x as usize >= nfix { v.push(x); } } }
                v.sort_unstable();
                v.dedup();
                v
            };
            progress(7, 0.8, 0.97, round as f64 / rounds as f64);
            self.move_all(&verts, smoothed);
            let bad = self.worse(QBAD);
            let mut changed = 0;
            for t in bad {
                if !self.alive[t as usize] || self.quality(self.t[t as usize]) >= QBAD { continue; }
                let mut done = false;
                for k in 0..4 { if self.flip23(t, k) { done = true; break; } }
                if done { changed += 1; continue; }
                let w = self.t[t as usize];
                'e: for i in 0..4 {
                    for j in i + 1..4 {
                        if self.flip32(t, w[i], w[j], cedges) { changed += 1; break 'e; }
                    }
                }
            }
            if changed == 0 && round > 0 { break; }
        }
        self.polish(nfix, 0.45, 3);
    }

    /// The worst tetrahedra: their free vertices moved by a pattern search (±x, ±y, ±z, shrinking steps) to
    /// raise the worst quality around them.
    pub fn polish(&mut self, nfix: usize, qbad: f64, rounds: u32) {
        for _ in 0..rounds {
            let mut verts: Vec<u32> = Vec::new();
            for t in self.worse(qbad) { for &v in &self.t[t as usize] { if v as usize >= nfix { verts.push(v); } } }
            verts.sort_unstable();
            verts.dedup();
            if verts.is_empty() { return; }
            self.move_all(&verts, searched);
        }
    }
}

/// The worst quality of the tetrahedra w with the vertex v at c.
fn worst(p: &[V3], w: &[[u32; 4]], v: u32, c: V3) -> f64 {
    let x = |u: u32| if u == v { c } else { p[u as usize] };
    w.iter().map(|w| tet_quality(x(w[0]), x(w[1]), x(w[2]), x(w[3]))).fold(f64::INFINITY, f64::min)
}

/// The best place of a vertex: the candidates – the volume-weighted centre of its tetrahedra, the centre of its
/// neighbours, half steps to them – when the worst tetrahedron around gets better.
fn smoothed(p: &[V3], v: u32, tets: &[[u32; 4]]) -> V3 {
    let old = p[v as usize];
    let at = |i: u32| p[i as usize];
    let mut s = [0.0; 3];
    let mut ws = 0.0;
    let mut nbc = [0.0; 3];
    let mut nn = 0.0;
    for &w in tets {
        let mut c = [0.0; 3];
        for &x in &w { c = add(c, at(x)); if x != v { nbc = add(nbc, at(x)); nn += 1.0; } }
        c = mul(c, 0.25);
        let vol = dot(sub(at(w[1]), at(w[0])), cross(sub(at(w[2]), at(w[0])), sub(at(w[3]), at(w[0])))).abs();
        s = add(s, mul(c, vol));
        ws += vol;
    }
    if ws <= 0.0 { return old; }
    let c1 = mul(s, 1.0 / ws);
    let c2 = mul(nbc, 1.0 / nn);
    let mut best = (worst(p, tets, v, old), old);
    for c in [c1, c2, lerp(old, c1, 0.5), lerp(old, c2, 0.5)] {
        let q = worst(p, tets, v, c);
        if q > best.0 + 1e-9 { best = (q, c); }
    }
    best.1
}

/// The place of a vertex found by a pattern search (±x, ±y, ±z, shrinking steps) raising the worst quality around it.
fn searched(p: &[V3], v: u32, tets: &[[u32; 4]]) -> V3 {
    let mut at = p[v as usize];
    let (mut l, mut n) = (0.0f64, 0.0f64);
    for w in tets { for &x in w { if x != v { l += dist(p[x as usize], at); n += 1.0; } } }
    let mut step = 0.1 * l / n.max(1.0);
    let mut q0 = worst(p, tets, v, at);
    for _ in 0..24 {
        let mut best = (q0, at);
        for k in 0..3 { for sgn in [-1.0, 1.0] {
            let mut c = at;
            c[k] += sgn * step;
            let q = worst(p, tets, v, c);
            if q > best.0 + 1e-9 { best = (q, c); }
        } }
        at = best.1;
        if best.0 > q0 { q0 = best.0; } else { step *= 0.5; }
        if step < 1e-4 * l / n.max(1.0) { break; }
    }
    at
}

/// The boundary recovery: every constrained edge and face made present – missing ones split by Steiner points
/// (an edge at its midpoint; a face at its circumcentre when well inside it, else at the midpoint of its longest
/// edge). The edges (a, b, tag) and faces ([a, b, c], tag) change in place (the parts keep the tag and the
/// orientation); the splits are returned in order. The recovered faces are marked constrained.
/// The diagonal of two faces in one plane is free (except the edges `fixed`): it is changed to the one the mesh has,
/// or to the Delaunay one – a divided face keeping its old diagonals would never appear in the mesh.
pub fn recover(m: &mut Mesh3, edges: &mut Vec<(u32, u32, u32)>, faces: &mut Vec<([u32; 3], u32)>,
               fixed: &HashSet<(u32, u32)>, max_splits: usize)
               -> Result<Vec<Split>, String> {
    let n0 = m.p.len();
    let mut splits: Vec<Split> = Vec::new();
    let mut buf = Vec::new();
    // the faces on every edge (for the splits)
    let mut fe: HashMap<(u32, u32), Vec<usize>> = HashMap::default();
    for (i, (f, _)) in faces.iter().enumerate() {
        for (a, b) in [(f[0], f[1]), (f[1], f[2]), (f[2], f[0])] { fe.entry(ekey(a, b)).or_default().push(i); }
    }
    let mut ee: HashMap<(u32, u32), Vec<usize>> = HashMap::default();
    for (i, e) in edges.iter().enumerate() { ee.entry(ekey(e.0, e.1)).or_default().push(i); }
    fn split_edge(m: &mut Mesh3, n0: usize, a: u32, b: u32, edges: &mut Vec<(u32, u32, u32)>, faces: &mut Vec<([u32; 3], u32)>,
                  fe: &mut HashMap<(u32, u32), Vec<usize>>, ee: &mut HashMap<(u32, u32), Vec<usize>>,
                  splits: &mut Vec<Split>) -> Result<(), String> {
        // an edge from an input vertex – split at a power of two from it (concentric shells: the edges meeting there at
        // a small angle are split at equal distances and do not split each other for ever)
        let (pa, pb) = (m.p[a as usize], m.p[b as usize]);
        let t = match ((a as usize) < n0, (b as usize) < n0) {
            (true, false) | (false, true) => {
                let l = dist(pa, pb);
                let d = 2f64.powf((0.5 * l).log2().round()) / l;
                if (a as usize) < n0 { d } else { 1.0 - d }
            }
            _ => 0.5,
        };
        let x = lerp(pa, pb, t.clamp(0.3, 0.71));
        let on = fe.remove(&ekey(a, b)).unwrap_or_default();
        for &i in &on { let f = faces[i].0; m.cons.remove(&fkey(f[0], f[1], f[2])); }
        let start = m.vt[a as usize];
        let mi = m.insert(x, start, false, 0.0).map_err(|e| format!("punkt pomocniczy na krawędzi ({e})"))?;
        if mi as usize != m.p.len() - 1 { return Err("punkt pomocniczy na krawędzi pokrywa się z węzłem".into()); }
        for i in ee.remove(&ekey(a, b)).unwrap_or_default() {
            let (e0, e1, tag) = edges[i];
            edges[i] = (e0, mi, tag);
            edges.push((mi, e1, tag));
            ee.entry(ekey(e0, mi)).or_default().push(i);
            ee.entry(ekey(mi, e1)).or_default().push(edges.len() - 1);
        }
        for i in on {
            let (f, tag) = faces[i];
            let f1 = f.map(|v| if v == b { mi } else { v });
            let f2 = f.map(|v| if v == a { mi } else { v });
            let c = *f.iter().find(|&&v| v != a && v != b).unwrap();
            // the edge (b, c) / (c, a) moves to the new faces
            for (x0, x1) in [(b, c), (c, a), (a, c), (c, b)] {
                if let Some(l) = fe.get_mut(&ekey(x0, x1)) { l.retain(|&k| k != i); }
            }
            faces[i] = (f1, tag);
            faces.push((f2, tag));
            let j = faces.len() - 1;
            for (y0, y1) in [(f1[0], f1[1]), (f1[1], f1[2]), (f1[2], f1[0])] { fe.entry(ekey(y0, y1)).or_default().push(i); }
            for (y0, y1) in [(f2[0], f2[1]), (f2[1], f2[2]), (f2[2], f2[0])] { fe.entry(ekey(y0, y1)).or_default().push(j); }
        }
        splits.push(Split::Edge(a, b, mi));
        Ok(())
    }
    // the edge of face fi changed for the other diagonal, when it may and should be
    let flip = |m: &mut Mesh3, fi: usize, faces: &mut Vec<([u32; 3], u32)>, fe: &mut HashMap<(u32, u32), Vec<usize>>,
                ee: &HashMap<(u32, u32), Vec<usize>>, buf: &mut Vec<u32>| -> bool {
        let (f, tag) = faces[fi];
        for k in 0..3 {
            let (a, b, c) = (f[k], f[(k + 1) % 3], f[(k + 2) % 3]);
            let key = ekey(a, b);
            if fixed.contains(&key) || ee.get(&key).map_or(false, |l| !l.is_empty()) { continue; }
            let gi = match fe.get(&key) { Some(l) if l.len() == 2 => if l[0] == fi { l[1] } else { l[0] }, _ => continue };
            let (g, tg) = faces[gi];
            if gi == fi || tg != tag { continue; }
            let d = match g.iter().find(|&&v| v != a && v != b) { Some(&d) if d != c => d, _ => continue };
            if fe.get(&ekey(c, d)).map_or(false, |l| !l.is_empty()) { continue; }
            // the other face turned the same way (b → a)
            if !(0..3).any(|j| g[j] == b && g[(j + 1) % 3] == a) { continue; }
            let (pa, pb, pc, pd) = (m.p[a as usize], m.p[b as usize], m.p[c as usize], m.p[d as usize]);
            let n = cross(sub(pb, pa), sub(pc, pa));
            let l = dist(pa, pb).max(dist(pc, pd));
            if dot(n, sub(pd, pa)).abs() > 1e-9 * norm(n) * l { continue; }
            let (n1, n2) = (cross(sub(pa, pc), sub(pd, pc)), cross(sub(pb, pd), sub(pc, pd)));
            let lim = 1e-3 * dot(n, n);
            if dot(n1, n) < lim || dot(n2, n) < lim { continue; }
            let cot = |o: V3, p: V3, q: V3| { let (u, v) = (sub(p, o), sub(q, o)); dot(u, v) / norm(cross(u, v)).max(1e-300) };
            let delaunay = cot(pc, pa, pb) + cot(pd, pa, pb) > -1e-9;
            let (f1, f2) = ([c, a, d], [d, b, c]);
            if delaunay && !(m.has_face(c, a, d, buf) && m.has_face(d, b, c, buf)) { continue; }
            m.cons.remove(&fkey(f[0], f[1], f[2]));
            m.cons.remove(&fkey(g[0], g[1], g[2]));
            for (i, o) in [(fi, f), (gi, g)] {
                for j in 0..3 { if let Some(l) = fe.get_mut(&ekey(o[j], o[(j + 1) % 3])) { l.retain(|&x| x != i); } }
            }
            for (i, o) in [(fi, f1), (gi, f2)] {
                faces[i].0 = o;
                for j in 0..3 { fe.entry(ekey(o[j], o[(j + 1) % 3])).or_default().push(i); }
            }
            return true;
        }
        false
    };
    let mut flips = 0usize;
    for _round in 0..50 {
        if cancelled() { return Err(CANCELLED.into()); }
        let mut any = false;
        let mut i = 0;
        while i < edges.len() {
            let (a, b, _) = edges[i];
            if a == b || m.has_edge(a, b, &mut buf) { i += 1; continue; }
            if splits.len() >= max_splits { return Err("zbyt wiele punktów pomocniczych przy odtwarzaniu krawędzi".into()); }
            split_edge(m, n0, a, b, edges, faces, &mut fe, &mut ee, &mut splits)?;
            any = true;
        }
        let mut fi = 0;
        while fi < faces.len() {
            let (f, tag) = faces[fi];
            if m.has_face(f[0], f[1], f[2], &mut buf) { m.cons.insert(fkey(f[0], f[1], f[2])); fi += 1; continue; }
            if splits.len() >= max_splits { return Err("zbyt wiele punktów pomocniczych przy odtwarzaniu ścian".into()); }
            any = true;
            if flips < 50 * max_splits && flip(m, fi, faces, &mut fe, &ee, &mut buf) { flips += 1; continue; }
            let missing = [(f[0], f[1]), (f[1], f[2]), (f[2], f[0])].into_iter().find(|&(a, b)| !m.has_edge(a, b, &mut buf));
            if let Some((a, b)) = missing {
                split_edge(m, n0, a, b, edges, faces, &mut fe, &mut ee, &mut splits)?;
                continue;
            }
            let (pa, pb, pc) = (m.p[f[0] as usize], m.p[f[1] as usize], m.p[f[2] as usize]);
            let ab = sub(pb, pa);
            let ac = sub(pc, pa);
            let n = cross(ab, ac);
            let n2 = dot(n, n);
            let cc = add(pa, mul(add(mul(cross(n, ab), dot(ac, ac)), mul(cross(ac, n), dot(ab, ab))), 1.0 / (2.0 * n2.max(1e-300))));
            let (d00, d01, d11) = (dot(ab, ab), dot(ab, ac), dot(ac, ac));
            let v0 = sub(cc, pa);
            let (d20, d21) = (dot(v0, ab), dot(v0, ac));
            let den = d00 * d11 - d01 * d01;
            let bv = (d11 * d20 - d01 * d21) / den;
            let bw = (d00 * d21 - d01 * d20) / den;
            if n2 > 0.0 && 1.0 - bv - bw > 0.15 && bv > 0.15 && bw > 0.15 {
                let start = m.vt[f[0] as usize];
                let mi = m.insert(cc, start, false, 0.0).map_err(|e| format!("punkt pomocniczy na ścianie ({e})"))?;
                if mi as usize != m.p.len() - 1 { return Err("punkt pomocniczy na ścianie pokrywa się z węzłem".into()); }
                for (a, b) in [(f[0], f[1]), (f[1], f[2]), (f[2], f[0])] {
                    if let Some(l) = fe.get_mut(&ekey(a, b)) { l.retain(|&k| k != fi); }
                }
                let parts = [[f[0], f[1], mi], [f[1], f[2], mi], [f[2], f[0], mi]];
                faces[fi] = (parts[0], tag);
                faces.push((parts[1], tag));
                faces.push((parts[2], tag));
                let n0 = faces.len();
                for (j, g) in [(fi, parts[0]), (n0 - 2, parts[1]), (n0 - 1, parts[2])] {
                    for (y0, y1) in [(g[0], g[1]), (g[1], g[2]), (g[2], g[0])] { fe.entry(ekey(y0, y1)).or_default().push(j); }
                }
                splits.push(Split::Face(f[0], f[1], f[2], mi));
            } else {
                let es = [(f[0], f[1]), (f[1], f[2]), (f[2], f[0])];
                let (a, b) = *es.iter().max_by(|x, y| {
                    dist(m.p[x.0 as usize], m.p[x.1 as usize]).partial_cmp(&dist(m.p[y.0 as usize], m.p[y.1 as usize])).unwrap()
                }).unwrap();
                split_edge(m, n0, a, b, edges, faces, &mut fe, &mut ee, &mut splits)?;
            }
        }
        if !any {
            let all_e = edges.iter().all(|&(a, b, _)| a == b || m.has_edge(a, b, &mut buf));
            let all_f = faces.iter().all(|(f, _)| m.has_face(f[0], f[1], f[2], &mut buf));
            if all_e && all_f {
                for (f, _) in faces.iter() { m.cons.insert(fkey(f[0], f[1], f[2])); }
                return Ok(splits);
            }
        }
    }
    Err("nie udało się odtworzyć powierzchni brył".into())
}

/// The Morton (z-order) of points – the insertion order (each point near the previous one).
pub fn morton_order(p: &[V3]) -> Vec<usize> {
    let mut lo = [f64::INFINITY; 3];
    let mut hi = [f64::NEG_INFINITY; 3];
    for q in p { for k in 0..3 { lo[k] = lo[k].min(q[k]); hi[k] = hi[k].max(q[k]); } }
    let s = (0..3).map(|k| hi[k] - lo[k]).fold(0.0f64, f64::max).max(1e-300);
    let spread = |mut v: u64| -> u64 {
        v &= 0x1fffff;
        v = (v | v << 32) & 0x1f00000000ffff;
        v = (v | v << 16) & 0x1f0000ff0000ff;
        v = (v | v << 8) & 0x100f00f00f00f00f;
        v = (v | v << 4) & 0x10c30c30c30c30c3;
        v = (v | v << 2) & 0x1249249249249249;
        v
    };
    let mut key: Vec<(u64, usize)> = p.iter().enumerate().map(|(i, q)| {
        let c = |k: usize| (((q[k] - lo[k]) / s) * 2097151.0).clamp(0.0, 2097151.0) as u64;
        (spread(c(0)) | spread(c(1)) << 1 | spread(c(2)) << 2, i)
    }).collect();
    key.sort_unstable();
    key.into_iter().map(|x| x.1).collect()
}
