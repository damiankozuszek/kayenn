//! The mesh size field: the global size, the refinements of the drawing (points, lines, areas with a radius), the
//! local feature size of the geometry and given size points (the cracks) – each source graded: s + g·distance.

use crate::geom::*;
use crate::kd::Kd;

pub enum Refine {
    Point { p: V3, s: f64, r: f64 },
    Line { a: V3, b: V3, s: f64, r: f64 },
    Area { f: Frame, loops: Vec<Vec<V2>>, s: f64, r: f64 },
}

impl Refine {
    fn eval(&self, p: V3, g: f64) -> f64 {
        let (d, s, r) = match self {
            Refine::Point { p: q, s, r } => (dist(p, *q), *s, *r),
            Refine::Line { a, b, s, r } => (point_seg(p, *a, *b).1, *s, *r),
            Refine::Area { f, loops, s, r } => {
                let q = f.to2(p);
                let dn = f.dist(p);
                let dp = if inside_loops(q, loops) { 0.0 } else { dist_loops(q, loops) };
                ((dn * dn + dp * dp).sqrt(), *s, *r)
            }
        };
        s + g * (d - r).max(0.0)
    }
}

pub struct SizeField { pub h: f64, pub g: f64, pub refine: Vec<Refine>, pub kd: Kd }

impl SizeField {
    /// The size at p (not above h).
    pub fn eval(&self, p: V3) -> f64 {
        let mut best = self.h;
        for r in &self.refine { best = best.min(r.eval(p, self.g)); }
        self.kd.min_graded(p, self.g, best)
    }
}

/// The local feature size: every piece sampled; at every sample the distance to the nearest piece that does not
/// touch it (a narrow strip, a short edge between two others, a bar near an edge) – (x, size) where smaller than h.
pub fn feature_points(pieces: &[(V3, V3, u32, u32)], h: f64, floor: f64) -> Vec<(V3, f64)> {
    let mut pts = Vec::new();
    let mut owner = Vec::new();
    for (k, &(a, b, _, _)) in pieces.iter().enumerate() {
        let l = dist(a, b);
        let n = ((l / (h / 4.0)).ceil() as usize).clamp(1, 4000);
        for i in 0..=n {
            pts.push(lerp(a, b, i as f64 / n as f64));
            owner.push(k as u32);
        }
    }
    if pieces.len() < 2 { return Vec::new(); }
    let val = vec![0.0; pts.len()];
    let kd = Kd::new(pts.clone(), val);
    let touch = |i: u32, j: u32| -> bool {
        let (_, _, a, b) = pieces[i as usize];
        let (_, _, c, d) = pieces[j as usize];
        a == c || a == d || b == c || b == d
    };
    let mut out = Vec::new();
    for (s, &p) in pts.iter().enumerate() {
        let c0 = owner[s];
        let mut best = f64::INFINITY;
        kd.within(p, h, &mut |j, d| {
            let c1 = owner[j as usize];
            if c1 != c0 && !touch(c0, c1) && d < best { best = d; }
        });
        if best < h { out.push((p, best.max(floor))); }
    }
    out
}
