//! Vectors, planes, bounding boxes, the vertex registry (points closer than the tolerance are one vertex).

use std::hash::{BuildHasherDefault, Hasher};

/// Maps and sets with a quick hash of small numbers (no protection against hostile keys – not needed here).
pub type HashMap<K, V> = std::collections::HashMap<K, V, BuildHasherDefault<Quick>>;
pub type HashSet<K> = std::collections::HashSet<K, BuildHasherDefault<Quick>>;
#[derive(Default, Clone, Copy)]
pub struct Quick(u64);
impl Quick { #[inline] fn mix(&mut self, x: u64) { self.0 = (self.0.rotate_left(5) ^ x).wrapping_mul(0x9E37_79B9_7F4A_7C15); } }
impl Hasher for Quick {
    #[inline] fn write(&mut self, b: &[u8]) {
        let mut c = b.chunks_exact(8);
        for w in &mut c { self.mix(u64::from_le_bytes(w.try_into().unwrap())); }
        let r = c.remainder();
        if !r.is_empty() { let mut w = [0u8; 8]; w[..r.len()].copy_from_slice(r); self.mix(u64::from_le_bytes(w)); }
    }
    #[inline] fn write_u32(&mut self, x: u32) { self.mix(x as u64); }
    #[inline] fn write_u64(&mut self, x: u64) { self.mix(x); }
    #[inline] fn write_usize(&mut self, x: usize) { self.mix(x as u64); }
    #[inline] fn finish(&self) -> u64 { self.0 ^ self.0 >> 32 }
}
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};

/// Set from another thread to interrupt a meshing (it then ends with the error „przerwano”).
pub static CANCEL: AtomicBool = AtomicBool::new(false);
#[inline] pub fn cancelled() -> bool { CANCEL.load(Ordering::Relaxed) }
pub const CANCELLED: &str = "przerwano";

/// The progress of a meshing, read from another thread: the step (1 geometry, 2 edges, 3 surfaces, 4 nodes of the
/// solids, 5 their surface recovered, 6 the inside, 7 quality, 8 output) and the part of the whole work (‰).
pub static STEP: AtomicU32 = AtomicU32::new(0);
pub static DONE: AtomicU32 = AtomicU32::new(0);
/// f – the part of this step done (0–1), lo–hi – its share of the whole work.
#[inline] pub fn progress(step: u32, lo: f64, hi: f64, f: f64) {
    STEP.store(step, Ordering::Relaxed);
    DONE.store((1000.0 * (lo + (hi - lo) * f.clamp(0.0, 1.0))) as u32, Ordering::Relaxed);
}

pub type V3 = [f64; 3];
pub type V2 = [f64; 2];

#[inline] pub fn sub(a: V3, b: V3) -> V3 { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] }
#[inline] pub fn add(a: V3, b: V3) -> V3 { [a[0] + b[0], a[1] + b[1], a[2] + b[2]] }
#[inline] pub fn mul(a: V3, s: f64) -> V3 { [a[0] * s, a[1] * s, a[2] * s] }
#[inline] pub fn dot(a: V3, b: V3) -> f64 { a[0] * b[0] + a[1] * b[1] + a[2] * b[2] }
#[inline] pub fn cross(a: V3, b: V3) -> V3 {
    [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}
#[inline] pub fn norm(a: V3) -> f64 { dot(a, a).sqrt() }
#[inline] pub fn dist(a: V3, b: V3) -> f64 { norm(sub(a, b)) }
#[inline] pub fn lerp(a: V3, b: V3, t: f64) -> V3 { add(a, mul(sub(b, a), t)) }
#[inline] pub fn unit(a: V3) -> V3 { let n = norm(a); if n > 0.0 { mul(a, 1.0 / n) } else { a } }

#[inline] pub fn sub2(a: V2, b: V2) -> V2 { [a[0] - b[0], a[1] - b[1]] }
#[inline] pub fn dot2(a: V2, b: V2) -> f64 { a[0] * b[0] + a[1] * b[1] }
#[inline] pub fn cross2(a: V2, b: V2) -> f64 { a[0] * b[1] - a[1] * b[0] }
#[inline] pub fn dist2(a: V2, b: V2) -> f64 { let d = sub2(a, b); dot2(d, d).sqrt() }

/// The normal of a planar loop (Newell's method; the length = twice the area).
pub fn newell(lp: &[V3]) -> V3 {
    let mut n = [0.0; 3];
    for i in 0..lp.len() {
        let a = lp[i];
        let b = lp[(i + 1) % lp.len()];
        n[0] += (a[1] - b[1]) * (a[2] + b[2]);
        n[1] += (a[2] - b[2]) * (a[0] + b[0]);
        n[2] += (a[0] - b[0]) * (a[1] + b[1]);
    }
    n
}

/// A plane with its own 2D axes u, v.
#[derive(Clone, Copy, Debug)]
pub struct Frame { pub c: V3, pub n: V3, pub u: V3, pub v: V3 }

impl Frame {
    pub fn new(c: V3, n: V3) -> Frame {
        let n = unit(n);
        let r = if n[0].abs() < 0.9 { [1.0, 0.0, 0.0] } else { [0.0, 1.0, 0.0] };
        let u = unit(sub(r, mul(n, dot(r, n))));
        let v = cross(n, u);
        Frame { c, n, u, v }
    }
    #[inline] pub fn to2(&self, p: V3) -> V2 { let d = sub(p, self.c); [dot(d, self.u), dot(d, self.v)] }
    #[inline] pub fn to3(&self, q: V2) -> V3 { add(self.c, add(mul(self.u, q[0]), mul(self.v, q[1]))) }
    #[inline] pub fn dist(&self, p: V3) -> f64 { dot(sub(p, self.c), self.n) }
}

#[derive(Clone, Copy, Debug)]
pub struct Bbox { pub lo: V3, pub hi: V3 }

impl Bbox {
    pub fn empty() -> Bbox { Bbox { lo: [f64::INFINITY; 3], hi: [f64::NEG_INFINITY; 3] } }
    pub fn add(&mut self, p: V3) { for k in 0..3 { self.lo[k] = self.lo[k].min(p[k]); self.hi[k] = self.hi[k].max(p[k]); } }
    pub fn grow(&self, d: f64) -> Bbox {
        Bbox { lo: [self.lo[0] - d, self.lo[1] - d, self.lo[2] - d], hi: [self.hi[0] + d, self.hi[1] + d, self.hi[2] + d] }
    }
    #[inline] pub fn overlaps(&self, o: &Bbox) -> bool {
        (0..3).all(|k| self.lo[k] <= o.hi[k] && o.lo[k] <= self.hi[k])
    }
    #[inline] pub fn contains(&self, p: V3) -> bool { (0..3).all(|k| p[k] >= self.lo[k] && p[k] <= self.hi[k]) }
    pub fn diag(&self) -> f64 { if self.lo[0] > self.hi[0] { 0.0 } else { dist(self.lo, self.hi) } }
}

/// The parameter t of the point of segment ab nearest to p (clamped to 0…1) and the distance to it.
pub fn point_seg(p: V3, a: V3, b: V3) -> (f64, f64) {
    let d = sub(b, a);
    let l2 = dot(d, d);
    let t = if l2 > 0.0 { (dot(sub(p, a), d) / l2).clamp(0.0, 1.0) } else { 0.0 };
    (t, dist(p, lerp(a, b, t)))
}

/// The nearest points of two segments (not parallel): parameters s, t and their distance.
pub fn seg_seg(a0: V3, a1: V3, b0: V3, b1: V3) -> Option<(f64, f64, f64)> {
    let d1 = sub(a1, a0);
    let d2 = sub(b1, b0);
    let r = sub(a0, b0);
    let a = dot(d1, d1);
    let e = dot(d2, d2);
    let f = dot(d2, r);
    let c = dot(d1, r);
    let b = dot(d1, d2);
    let den = a * e - b * b;
    if a <= 0.0 || e <= 0.0 || den <= 1e-12 * a * e { return None; }
    let mut s = ((b * f - c * e) / den).clamp(0.0, 1.0);
    let mut t = (b * s + f) / e;
    if t < 0.0 { t = 0.0; s = (-c / a).clamp(0.0, 1.0); } else if t > 1.0 { t = 1.0; s = ((b - c) / a).clamp(0.0, 1.0); }
    Some((s, t, dist(lerp(a0, a1, s), lerp(b0, b1, t))))
}

/// Even–odd: is q inside the loops (the outer one and its holes)?
pub fn inside_loops(q: V2, loops: &[Vec<V2>]) -> bool {
    let mut c = false;
    for lp in loops {
        let n = lp.len();
        let mut j = n - 1;
        for i in 0..n {
            let (a, b) = (lp[i], lp[j]);
            if (a[1] > q[1]) != (b[1] > q[1]) {
                let x = a[0] + (q[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]);
                if q[0] < x { c = !c; }
            }
            j = i;
        }
    }
    c
}

pub fn dist_loops(q: V2, loops: &[Vec<V2>]) -> f64 {
    let mut d = f64::INFINITY;
    for lp in loops {
        for i in 0..lp.len() {
            let a = lp[i];
            let b = lp[(i + 1) % lp.len()];
            let ab = sub2(b, a);
            let l2 = dot2(ab, ab);
            let t = if l2 > 0.0 { (dot2(sub2(q, a), ab) / l2).clamp(0.0, 1.0) } else { 0.0 };
            d = d.min(dist2(q, [a[0] + ab[0] * t, a[1] + ab[1] * t]));
        }
    }
    d
}

/// Points closer than the tolerance are the same vertex (a hash grid of the tolerance size).
pub struct Verts { pub p: Vec<V3>, grid: HashMap<[i64; 3], Vec<u32>>, tol: f64, inv: f64 }

impl Verts {
    pub fn new(tol: f64) -> Verts { Verts { p: Vec::new(), grid: HashMap::default(), tol, inv: 1.0 / tol } }
    #[inline] fn key(&self, p: V3) -> [i64; 3] {
        [(p[0] * self.inv).floor() as i64, (p[1] * self.inv).floor() as i64, (p[2] * self.inv).floor() as i64]
    }
    pub fn find(&self, p: V3) -> Option<u32> {
        let k = self.key(p);
        let mut best: Option<(f64, u32)> = None;
        for dx in -1..=1 { for dy in -1..=1 { for dz in -1..=1 {
            if let Some(v) = self.grid.get(&[k[0] + dx, k[1] + dy, k[2] + dz]) {
                for &i in v {
                    let d = dist(self.p[i as usize], p);
                    if d < self.tol && best.map_or(true, |b| d < b.0) { best = Some((d, i)); }
                }
            }
        }}}
        best.map(|b| b.1)
    }
    pub fn add(&mut self, p: V3) -> u32 {
        if let Some(i) = self.find(p) { return i; }
        let i = self.p.len() as u32;
        self.p.push(p);
        let k = self.key(p);
        self.grid.entry(k).or_default().push(i);
        i
    }
}
