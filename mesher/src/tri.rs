//! A 2D constrained Delaunay triangulation: Bowyer–Watson insertion with exact predicates (Shewchuk), the recovery
//! of constrained edges by flips (Sloan), the regions between the constraints, the frontal–Delaunay point insertion
//! (Rebay: every new point makes an ideal triangle on the front – regular, „crystal” triangles), smoothing.

use std::collections::BinaryHeap;
use std::cmp::Ordering;
use robust::{incircle, orient2d, Coord};
use crate::geom::*;

pub const NONE: u32 = u32::MAX;

#[inline] fn co(p: V2) -> Coord<f64> { Coord { x: p[0], y: p[1] } }
#[inline] pub fn ek(a: u32, b: u32) -> (u32, u32) { if a < b { (a, b) } else { (b, a) } }

pub struct Mesh2 {
    pub p: Vec<V2>,
    pub t: Vec<[u32; 3]>,
    pub nb: Vec<[u32; 3]>,           // nb[k] – across the edge opposite the vertex k
    pub alive: Vec<bool>,
    pub reg: Vec<u32>,
    pub vt: Vec<u32>,                // a triangle at every vertex
    pub cons: HashSet<(u32, u32)>,
    free: Vec<u32>,
    mark: Vec<u32>,
    stamp: u32,
    pub hint: u32,
    pub new_tris: Vec<u32>,
}

impl Mesh2 {
    pub fn new(lo: V2, hi: V2) -> Mesh2 {
        let cx = 0.5 * (lo[0] + hi[0]);
        let cy = 0.5 * (lo[1] + hi[1]);
        let r = (hi[0] - lo[0]).max(hi[1] - lo[1]).max(1e-9) * 10.0;
        Mesh2 {
            p: vec![[cx - 20.0 * r, cy - 10.0 * r], [cx + 20.0 * r, cy - 10.0 * r], [cx, cy + 20.0 * r]],
            t: vec![[0, 1, 2]], nb: vec![[NONE; 3]], alive: vec![true], reg: vec![0], vt: vec![0, 0, 0],
            cons: HashSet::default(), free: Vec::new(), mark: vec![0], stamp: 0, hint: 0, new_tris: Vec::new(),
        }
    }

    #[inline] pub fn orient(&self, a: u32, b: u32, c: u32) -> f64 {
        orient2d(co(self.p[a as usize]), co(self.p[b as usize]), co(self.p[c as usize]))
    }
    #[inline] fn orient_q(&self, a: u32, b: u32, q: V2) -> f64 {
        orient2d(co(self.p[a as usize]), co(self.p[b as usize]), co(q))
    }
    #[inline] pub fn is_cons(&self, a: u32, b: u32) -> bool { self.cons.contains(&ek(a, b)) }
    #[inline] pub fn edge(&self, t: u32, k: usize) -> (u32, u32) {
        let v = self.t[t as usize];
        (v[(k + 1) % 3], v[(k + 2) % 3])
    }

    fn add_tri(&mut self, v: [u32; 3], n: [u32; 3], reg: u32) -> u32 {
        let i = if let Some(i) = self.free.pop() {
            let iu = i as usize;
            self.t[iu] = v;
            self.nb[iu] = n;
            self.alive[iu] = true;
            self.reg[iu] = reg;
            i
        } else {
            self.t.push(v);
            self.nb.push(n);
            self.alive.push(true);
            self.reg.push(reg);
            self.mark.push(0);
            (self.t.len() - 1) as u32
        };
        for &x in &v { self.vt[x as usize] = i; }
        i
    }
    fn kill(&mut self, i: u32) { self.alive[i as usize] = false; self.free.push(i); }

    fn kopp(&self, t: u32, a: u32, b: u32) -> Option<usize> {
        let v = self.t[t as usize];
        (0..3).find(|&k| { let (x, y) = (v[(k + 1) % 3], v[(k + 2) % 3]); (x == a && y == b) || (x == b && y == a) })
    }
    #[inline] fn idx(&self, t: u32, v: u32) -> usize {
        let w = self.t[t as usize];
        if w[0] == v { 0 } else if w[1] == v { 1 } else { 2 }
    }

    fn any_alive(&self) -> Option<u32> { (0..self.t.len()).find(|&i| self.alive[i]).map(|i| i as u32) }

    fn locate_brute(&self, q: V2) -> Option<u32> {
        for i in 0..self.t.len() {
            if !self.alive[i] { continue; }
            let v = self.t[i];
            if (0..3).all(|k| self.orient_q(v[(k + 1) % 3], v[(k + 2) % 3], q) >= 0.0) { return Some(i as u32); }
        }
        None
    }

    /// The triangle containing q – a walk from `start`; with stop_at_cons the walk does not cross a constrained edge
    /// (None – q is not reachable inside the region).
    pub fn locate(&self, q: V2, start: u32, stop_at_cons: bool) -> Option<u32> {
        let mut t = if start != NONE && (start as usize) < self.t.len() && self.alive[start as usize] { start }
                    else { self.any_alive()? };
        let lim = 4 * self.t.len() + 1000;
        let mut steps = 0usize;
        loop {
            steps += 1;
            if steps > lim { return if stop_at_cons { None } else { self.locate_brute(q) }; }
            let v = self.t[t as usize];
            let mut moved = false;
            for j in 0..3 {
                let k = (j + steps) % 3;
                let (a, b) = (v[(k + 1) % 3], v[(k + 2) % 3]);
                if self.orient_q(a, b, q) < 0.0 {
                    let nt = self.nb[t as usize][k];
                    if nt == NONE || (stop_at_cons && self.is_cons(a, b)) { return None; }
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
            for k in 0..3 {
                let y = self.nb[x as usize][k];
                if y != NONE && self.mark[y as usize] == old {
                    self.mark[y as usize] = st;
                    out.push(y);
                    stack.push(y);
                }
            }
        }
        out
    }

    /// Bowyer–Watson: inserts q (the cavity does not cross constrained edges); an existing vertex nearer than dup is
    /// returned instead. new_tris – the triangles made.
    pub fn insert(&mut self, q: V2, start: u32, stop_at_cons: bool, dup: f64) -> Result<u32, &'static str> {
        let t0 = self.locate(q, start, stop_at_cons).ok_or("outside")?;
        for &v in &self.t[t0 as usize] {
            if dist2(self.p[v as usize], q) <= dup { return Ok(v); }
        }
        let pi = self.p.len() as u32;
        self.p.push(q);
        self.vt.push(NONE);
        self.stamp += 1;
        let st = self.stamp;
        let mut cav = vec![t0];
        self.mark[t0 as usize] = st;
        let mut stack = vec![t0];
        while let Some(x) = stack.pop() {
            for k in 0..3 {
                let y = self.nb[x as usize][k];
                if y == NONE || self.mark[y as usize] == st { continue; }
                let (a, b) = self.edge(x, k);
                if self.is_cons(a, b) { continue; }
                let w = self.t[y as usize];
                if incircle(co(self.p[w[0] as usize]), co(self.p[w[1] as usize]), co(self.p[w[2] as usize]), co(q)) > 0.0 {
                    self.mark[y as usize] = st;
                    cav.push(y);
                    stack.push(y);
                }
            }
        }
        let mut bnd: Vec<(u32, u32, u32)> = Vec::new();
        let mut guard = 0;
        loop {
            guard += 1;
            if guard > 200 { self.p.pop(); self.vt.pop(); return Err("cavity"); }
            bnd.clear();
            let cur = self.stamp;
            let mut fix: Option<(u32, u32)> = None;          // (triangle, neighbour to add or NONE – drop it)
            'o: for &x in &cav {
                for k in 0..3 {
                    let y = self.nb[x as usize][k];
                    if y != NONE && self.mark[y as usize] == cur { continue; }
                    let (a, b) = self.edge(x, k);
                    let o = self.orient(a, b, pi);
                    if o > 0.0 { bnd.push((a, b, y)); continue; }
                    fix = Some((x, if o == 0.0 && y != NONE && !self.is_cons(a, b) { y } else { NONE }));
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
        let reg = self.reg[t0 as usize];
        for &x in &cav { self.kill(x); }
        self.new_tris.clear();
        let mut made: Vec<(u32, u32, u32)> = Vec::with_capacity(bnd.len());
        for &(a, b, y) in &bnd {
            let nt = self.add_tri([a, b, pi], [NONE, NONE, y], reg);
            if y != NONE {
                if let Some(ky) = self.kopp(y, a, b) { self.nb[y as usize][ky] = nt; }
            }
            made.push((a, b, nt));
        }
        for i in 0..made.len() {
            let (a, b, nt) = made[i];
            let n0 = made.iter().find(|m| m.0 == b).map(|m| m.2).unwrap_or(NONE);
            let n1 = made.iter().find(|m| m.1 == a).map(|m| m.2).unwrap_or(NONE);
            self.nb[nt as usize][0] = n0;
            self.nb[nt as usize][1] = n1;
            self.new_tris.push(nt);
        }
        self.hint = made[0].2;
        Ok(pi)
    }

    /// The triangles around a vertex.
    pub fn around(&self, v: u32, out: &mut Vec<u32>) {
        out.clear();
        let t0 = self.vt[v as usize];
        if t0 == NONE || !self.alive[t0 as usize] { return; }
        let mut t = t0;
        loop {
            out.push(t);
            let i = self.idx(t, v);
            let nt = self.nb[t as usize][(i + 2) % 3];
            if nt == NONE { break; }
            if nt == t0 || out.len() > 100000 { return; }
            t = nt;
        }
        let mut t = t0;
        loop {
            let i = self.idx(t, v);
            let nt = self.nb[t as usize][(i + 1) % 3];
            if nt == NONE || nt == t0 || out.len() > 100000 { return; }
            out.push(nt);
            t = nt;
        }
    }

    pub fn find_edge(&self, a: u32, b: u32) -> Option<(u32, usize)> {
        let mut ts = Vec::new();
        self.around(a, &mut ts);
        for t in ts {
            if let Some(k) = self.kopp(t, a, b) { return Some((t, k)); }
        }
        None
    }

    /// Flips the edge opposite the vertex k of t (the quadrilateral must be convex).
    pub fn flip(&mut self, t1: u32, k1: usize) -> Option<(u32, u32)> {
        let t2 = self.nb[t1 as usize][k1];
        if t2 == NONE { return None; }
        let v1 = self.t[t1 as usize];
        let p1 = v1[k1];
        let u = v1[(k1 + 1) % 3];
        let v = v1[(k1 + 2) % 3];
        let k2 = self.kopp(t2, u, v)?;
        let p2 = self.t[t2 as usize][k2];
        let n_a = self.nb[t1 as usize][(k1 + 1) % 3];          // edge (v, p1)
        let n_b = self.nb[t1 as usize][(k1 + 2) % 3];          // edge (p1, u)
        let w2 = self.t[t2 as usize];
        // in t2 the shared edge is (v, u); the other two
        let i_u = (0..3).find(|&i| w2[i] == u).unwrap();
        let i_v = (0..3).find(|&i| w2[i] == v).unwrap();
        let m_up2 = self.nb[t2 as usize][i_v];                   // edge (u, p2) – opposite v
        let m_p2v = self.nb[t2 as usize][i_u];                   // edge (p2, v) – opposite u
        self.t[t1 as usize] = [p1, u, p2];
        self.nb[t1 as usize] = [m_up2, t2, n_b];
        self.t[t2 as usize] = [p2, v, p1];
        self.nb[t2 as usize] = [n_a, t1, m_p2v];
        if m_up2 != NONE { if let Some(k) = self.kopp(m_up2, u, p2) { self.nb[m_up2 as usize][k] = t1; } }
        if n_a != NONE { if let Some(k) = self.kopp(n_a, v, p1) { self.nb[n_a as usize][k] = t2; } }
        self.vt[p1 as usize] = t1;
        self.vt[u as usize] = t1;
        self.vt[p2 as usize] = t2;
        self.vt[v as usize] = t2;
        Some((t1, t2))
    }

    fn crosses(&self, a: u32, b: u32, x: u32, y: u32) -> bool {
        let o1 = self.orient(a, b, x);
        let o2 = self.orient(a, b, y);
        let o3 = self.orient(x, y, a);
        let o4 = self.orient(x, y, b);
        o1 * o2 < 0.0 && o3 * o4 < 0.0
    }

    /// Makes (a, b) an edge of the triangulation and marks it constrained; a vertex lying on it splits it.
    pub fn recover(&mut self, a: u32, b: u32) -> Result<(), String> {
        let mut todo = vec![(a, b)];
        let mut guard = 0;
        while let Some((a, b)) = todo.pop() {
            guard += 1;
            if guard > 10000 { return Err("zbyt wiele podziałów krawędzi".into()); }
            if a == b { continue; }
            if self.find_edge(a, b).is_some() { self.cons.insert(ek(a, b)); continue; }
            // the triangle at a through which the segment leaves
            let mut ts = Vec::new();
            self.around(a, &mut ts);
            let mut start: Option<(u32, u32, u32)> = None;
            let mut on: Option<u32> = None;
            for &t in &ts {
                let i = self.idx(t, a);
                let w = self.t[t as usize];
                let (u, v) = (w[(i + 1) % 3], w[(i + 2) % 3]);
                let ou = self.orient(a, b, u);
                let ov = self.orient(a, b, v);
                for (x, o) in [(u, ou), (v, ov)] {
                    if o == 0.0 {
                        let d = sub2(self.p[b as usize], self.p[a as usize]);
                        let e = sub2(self.p[x as usize], self.p[a as usize]);
                        if dot2(d, e) > 0.0 && dot2(e, e) < dot2(d, d) { on = Some(x); }
                    }
                }
                if ou < 0.0 && ov > 0.0 { start = Some((t, v, u)); }      // (the other way round – the ray backwards)
            }
            if let Some(x) = on { todo.push((x, b)); todo.push((a, x)); continue; }
            let (mut t, mut l, mut r) = start.ok_or_else(|| "nie odnaleziono krawędzi".to_string())?;
            // the crossing edges
            let mut q: std::collections::VecDeque<(u32, u32)> = std::collections::VecDeque::new();
            let mut split: Option<u32> = None;
            loop {
                if self.is_cons(l, r) { return Err("przecinające się krawędzie wiązane".into()); }
                q.push_back((l, r));
                let k = self.kopp(t, l, r).ok_or("krawędź")?;
                let y = self.nb[t as usize][k];
                if y == NONE { return Err("krawędź poza obszarem".into()); }
                let ky = self.kopp(y, l, r).ok_or("krawędź")?;
                let w = self.t[y as usize][ky];
                if w == b { break; }
                let o = self.orient(a, b, w);
                if o == 0.0 { split = Some(w); break; }
                if o > 0.0 { l = w; } else { r = w; }
                t = y;
            }
            if let Some(w) = split { todo.push((w, b)); todo.push((a, w)); }
            let (ta, tb) = if let Some(w) = split { (a, w) } else { (a, b) };
            let mut it = 0usize;
            let lim = 50 * q.len() * q.len() + 100;
            while let Some((x, y)) = q.pop_front() {
                it += 1;
                if it > lim { return Err("nie udało się odtworzyć krawędzi".into()); }
                let (t1, k1) = match self.find_edge(x, y) { Some(e) => e, None => continue };
                let i_x = self.idx(t1, x);
                let i_y = self.idx(t1, y);
                let k = 3 - i_x - i_y;
                let t2 = self.nb[t1 as usize][k];
                if t2 == NONE { return Err("krawędź poza obszarem".into()); }
                let _ = k1;
                let p1 = self.t[t1 as usize][k];
                let k2 = self.kopp(t2, x, y).ok_or("krawędź")?;
                let p2 = self.t[t2 as usize][k2];
                if self.crosses(p1, p2, x, y) {
                    self.flip(t1, k);
                    if p1 != ta && p1 != tb && p2 != ta && p2 != tb && self.crosses(ta, tb, p1, p2) {
                        q.push_back((p1, p2));
                    }
                } else {
                    q.push_back((x, y));
                }
            }
            if split.is_none() {
                if self.find_edge(a, b).is_some() { self.cons.insert(ek(a, b)); }
                else { todo.push((a, b)); }
            }
        }
        Ok(())
    }

    /// Regions: the triangles joined across edges that are not constrained. Returns the region of every triangle.
    pub fn regions(&self) -> (Vec<u32>, u32) {
        let mut r = vec![NONE; self.t.len()];
        let mut n = 0u32;
        for s in 0..self.t.len() {
            if !self.alive[s] || r[s] != NONE { continue; }
            r[s] = n;
            let mut stack = vec![s as u32];
            while let Some(x) = stack.pop() {
                for k in 0..3 {
                    let y = self.nb[x as usize][k];
                    if y == NONE || r[y as usize] != NONE { continue; }
                    let (a, b) = self.edge(x, k);
                    if self.is_cons(a, b) { continue; }
                    r[y as usize] = n;
                    stack.push(y);
                }
            }
            n += 1;
        }
        (r, n)
    }

    /// Removes the triangles with keep == false; vt recomputed.
    pub fn drop_tris(&mut self, keep: &[bool]) {
        for i in 0..self.t.len() {
            if self.alive[i] && !keep[i] {
                for k in 0..3 {
                    let y = self.nb[i][k];
                    if y != NONE {
                        if let Some(ky) = (0..3).find(|&j| self.nb[y as usize][j] == i as u32) { self.nb[y as usize][ky] = NONE; }
                    }
                }
                self.kill(i as u32);
            }
        }
        self.fix_vt();
    }

    pub fn fix_vt(&mut self) {
        for v in self.vt.iter_mut() { *v = NONE; }
        for i in 0..self.t.len() {
            if self.alive[i] { for &x in &self.t[i] { self.vt[x as usize] = i as u32; } }
        }
    }

    pub fn circum(&self, t: u32) -> (V2, f64) {
        let w = self.t[t as usize];
        let (a, b, c) = (self.p[w[0] as usize], self.p[w[1] as usize], self.p[w[2] as usize]);
        let bx = b[0] - a[0]; let by = b[1] - a[1];
        let cx = c[0] - a[0]; let cy = c[1] - a[1];
        let d = 2.0 * (bx * cy - by * cx);
        if d.abs() < 1e-300 { return (a, f64::INFINITY); }
        let b2 = bx * bx + by * by;
        let c2 = cx * cx + cy * cy;
        let ux = (cy * b2 - by * c2) / d;
        let uy = (bx * c2 - cx * b2) / d;
        ([a[0] + ux, a[1] + uy], (ux * ux + uy * uy).sqrt())
    }

    pub fn centroid(&self, t: u32) -> V2 {
        let w = self.t[t as usize];
        let (a, b, c) = (self.p[w[0] as usize], self.p[w[1] as usize], self.p[w[2] as usize]);
        [(a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0]
    }

    /// Frontal–Delaunay refinement (Rebay): every triangle is accepted when its circumradius is near the radius of
    /// the equilateral triangle of the local size; the new point is put on the front so that it makes the ideal
    /// triangle on an accepted edge. size(q, region) – the local edge length.
    /// cross – the direction field for quadrilaterals (the angle of the local axes): the points are then put so
    /// that the triangles are right-angled and isosceles along the field (pairs of them – squares).
    /// tri_reg – the regions meshed with triangles only (the cross field not used there).
    pub fn frontal(&mut self, size: &dyn Fn(V2, u32) -> f64, cross: Option<&dyn Fn(V2) -> f64>, tri_reg: &[bool],
                   max_pts: usize) -> usize {
        const LIMIT: f64 = 1.4;
        let quad_at = |r: u32| cross.is_some() && !tri_reg.get(r as usize).copied().unwrap_or(false);
        let ideal_of = |r: u32| if quad_at(r) { 2f64.sqrt() } else { 3f64.sqrt() };   // h / circumradius of the ideal
        #[derive(PartialEq)]
        struct It(f64, u32, u32);
        impl Eq for It {}
        impl PartialOrd for It { fn partial_cmp(&self, o: &Self) -> Option<Ordering> { Some(self.cmp(o)) } }
        impl Ord for It { fn cmp(&self, o: &Self) -> Ordering { self.0.partial_cmp(&o.0).unwrap_or(Ordering::Equal) } }
        let s3 = 3f64.sqrt();
        let mut acc: Vec<bool> = vec![false; self.t.len()];
        let mut ver: Vec<u32> = vec![0; self.t.len()];
        let mut rat: Vec<f64> = vec![0.0; self.t.len()];
        let ratio = |m: &Mesh2, t: u32| -> f64 {
            let (_, r) = m.circum(t);
            r / (size(m.centroid(t), m.reg[t as usize]) / ideal_of(m.reg[t as usize]))
        };
        for i in 0..self.t.len() {
            if self.alive[i] { rat[i] = ratio(self, i as u32); acc[i] = rat[i] < LIMIT; }
        }
        let active = |m: &Mesh2, acc: &Vec<bool>, t: u32| -> bool {
            if acc[t as usize] { return false; }
            (0..3).any(|k| {
                let y = m.nb[t as usize][k];
                let (a, b) = m.edge(t, k);
                y == NONE || m.is_cons(a, b) || acc[y as usize]
            })
        };
        let mut heap = BinaryHeap::new();
        for i in 0..self.t.len() {
            if self.alive[i] && active(self, &acc, i as u32) { heap.push(It(rat[i], i as u32, ver[i])); }
        }
        let mut added = 0usize;
        while let Some(It(_, t, v)) = heap.pop() {
            let tu = t as usize;
            if !self.alive[tu] || ver[tu] != v || acc[tu] { continue; }
            if added >= max_pts || (added % 256 == 0 && cancelled()) { break; }
            // the front edge: the one beside an accepted triangle / the boundary, its length nearest the size
            let c = self.centroid(t);
            let h = size(c, self.reg[tu]);
            let mut best: Option<(f64, usize)> = None;
            for k in 0..3 {
                let y = self.nb[tu][k];
                let (a, b) = self.edge(t, k);
                if y == NONE || self.is_cons(a, b) || acc[y as usize] {
                    let l = dist2(self.p[a as usize], self.p[b as usize]);
                    let e = (l - h).abs();
                    if best.map_or(true, |bb| e < bb.0) { best = Some((e, k)); }
                }
            }
            let k = match best { Some(b) => b.1, None => { acc[tu] = true; continue; } };
            let (a, b) = self.edge(t, k);
            let pa = self.p[a as usize];
            let pb = self.p[b as usize];
            let m = [(pa[0] + pb[0]) * 0.5, (pa[1] + pb[1]) * 0.5];
            let e = sub2(pb, pa);
            let pl = dot2(e, e).sqrt();
            let n = [-e[1] / pl, e[0] / pl];                 // (a, b) counter-clockwise in t: the inside is on the left
            let (cc, _) = self.circum(t);
            let qd = dot2(sub2(cc, m), n);
            let hm = size(m, self.reg[tu]);
            let x = if let (Some(cf), true) = (cross, quad_at(self.reg[tu])) {
                // along the field: an edge on an axis – the right angle at its end (a leg of the size); a diagonal
                // edge – the right angle at the new point
                let th = cf(m);
                let mut phi = e[1].atan2(e[0]) - th;
                let q4 = std::f64::consts::FRAC_PI_2;
                phi = phi.rem_euclid(q4);
                if phi > q4 / 2.0 { phi -= q4; }
                // the axes of the field at the edge: u – the one nearest the edge, w – across it, into the inside
                // (the new points go along the field, not along the normal of the edge: a slightly turned edge does
                // not pass its turn on – the front comes back to the field instead of drifting)
                let u = { let a = e[1].atan2(e[0]) - phi; [a.cos(), a.sin()] };
                let mut w = [-u[1], u[0]];
                if dot2(w, n) < 0.0 { w = [-w[0], -w[1]]; }
                if phi.abs() < q4 / 4.0 {
                    let leg = hm.min(2.0 * pl).max(0.5 * pl);
                    let xa = [pa[0] + w[0] * leg, pa[1] + w[1] * leg];
                    let xb = [pb[0] + w[0] * leg, pb[1] + w[1] * leg];
                    // the end whose candidate is farther from the existing points
                    let free = |q: V2| -> f64 {
                        match self.locate(q, t, true) {
                            Some(tl) => self.t[tl as usize].iter().map(|&v| dist2(self.p[v as usize], q)).fold(f64::INFINITY, f64::min),
                            None => -1.0,
                        }
                    };
                    if free(xa) >= free(xb) { xa } else { xb }
                } else {
                    // a diagonal edge: the corner of the field square over it – from a along one axis, from b along
                    // the other (the one on the inside)
                    let c1 = [pa[0] + u[0] * dot2(e, u), pa[1] + u[1] * dot2(e, u)];
                    let c2 = [pa[0] + w[0] * dot2(e, w), pa[1] + w[1] * dot2(e, w)];
                    let h1 = dot2(sub2(c1, m), n);
                    let h2 = dot2(sub2(c2, m), n);
                    let (x, hh) = if h1 >= h2 { (c1, h1) } else { (c2, h2) };
                    if hh > 0.45 * pl { x } else { [m[0] + n[0] * pl / 2.0, m[1] + n[1] * pl / 2.0] }
                }
            } else {
                let rhat = hm / s3;
                let mut rho = rhat.max(pl / 2.0);
                if qd > 1e-12 * pl { rho = rho.min((pl * pl / 4.0 + qd * qd) / (2.0 * qd)); }
                let d = rho + (rho * rho - pl * pl / 4.0).max(0.0).sqrt();
                [m[0] + n[0] * d, m[1] + n[1] * d]
            };
            if !(x[0].is_finite() && x[1].is_finite()) { acc[tu] = true; continue; }
            // not too near an existing point
            let tl = match self.locate(x, t, true) { Some(tl) => tl, None => { acc[tu] = true; continue; } };
            let hx = size(x, self.reg[tl as usize]);
            let mut near = false;
            let mut chk = vec![tl];
            for kk in 0..3 { let y = self.nb[tl as usize][kk]; if y != NONE { chk.push(y); } }
            'c: for &ct in &chk {
                for &vv in &self.t[ct as usize] {
                    if dist2(self.p[vv as usize], x) < 0.5 * hx { near = true; break 'c; }
                }
            }
            if near { acc[tu] = true; continue; }
            match self.insert(x, tl, true, 1e-12 * hx) {
                Ok(pi) if (pi as usize) == self.p.len() - 1 => {
                    added += 1;
                    let nts = self.new_tris.clone();
                    for &nt in &nts {
                        let ni = nt as usize;
                        if ni >= acc.len() { acc.resize(ni + 1, false); ver.resize(ni + 1, 0); rat.resize(ni + 1, 0.0); }
                        ver[ni] += 1;
                        rat[ni] = ratio(self, nt);
                        acc[ni] = rat[ni] < LIMIT;
                    }
                    for &nt in &nts {
                        let mut cand = vec![nt];
                        for kk in 0..3 { let y = self.nb[nt as usize][kk]; if y != NONE { cand.push(y); } }
                        for c in cand {
                            if active(self, &acc, c) { heap.push(It(rat[c as usize], c, ver[c as usize])); }
                        }
                    }
                }
                _ => { acc[tu] = true; }
            }
        }
        added
    }

    /// Lawson flips of the edges that are not constrained until the triangulation is Delaunay.
    pub fn delaunay_flips(&mut self) {
        for _ in 0..20 {
            let mut n = 0;
            for t in 0..self.t.len() as u32 {
                if !self.alive[t as usize] { continue; }
                for k in 0..3 {
                    let y = self.nb[t as usize][k];
                    if y == NONE || y < t { continue; }
                    let (a, b) = self.edge(t, k);
                    if self.is_cons(a, b) || self.reg[y as usize] != self.reg[t as usize] { continue; }
                    let ky = match self.kopp(y, a, b) { Some(k) => k, None => continue };
                    let p2 = self.t[y as usize][ky];
                    let w = self.t[t as usize];
                    let p1 = w[k];
                    if incircle(co(self.p[w[0] as usize]), co(self.p[w[1] as usize]), co(self.p[w[2] as usize]),
                                co(self.p[p2 as usize])) > 0.0 && self.crosses(p1, p2, a, b) {
                        self.flip(t, k);
                        n += 1;
                        break;
                    }
                }
            }
            if n == 0 { break; }
        }
    }
}
