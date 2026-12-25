//! The stability of a soil section by the simplified method of Bishop (1955): circular slip surfaces, vertical slices, the moments about
//! the centre – independent of the finite elements (slope.rs), of which only the outline of the materials is taken. The circle: through
//! two points of the surface, with the rise of the arc below their chord; the worst one – a grid of all three, then a pattern
//! search from the best circles.

use rayon::prelude::*;

/// A material: the weight of 1 m² of the section [kN/m] above and below the water table (w, ws), c·t [kN/m], tan φ, the pore pressure
/// per metre below the table · t (uw; 0 – undrained, total stresses), that of the water standing on it (pw); hard – no slip surface through it.
#[derive(Clone, Copy)]
pub struct Mat { pub w: f64, pub ws: f64, pub uw: f64, pub pw: f64, pub c: f64, pub tan: f64, pub hard: bool }

/// A force spread evenly over x ± w (its parts act on the sliding body when they lie above the arc).
#[derive(Clone, Copy)]
pub struct Load { pub x: f64, pub z: f64, pub fx: f64, pub fz: f64, pub w: f64 }

#[derive(Clone, Copy, Debug)]
pub struct Circle { pub fs: f64, pub xc: f64, pub zc: f64, pub r: f64, pub x1: f64, pub x2: f64 }

/// A reinforcement of the soil (a geosynthetic, a nail, an anchor) from a to b: cap – the largest tension [kN] at places spaced evenly from a to b.
#[derive(Clone, Debug)]
pub struct Tie { pub a: [f64; 2], pub b: [f64; 2], pub cap: Vec<f64> }

impl Tie {
    pub fn len(&self) -> f64 { (self.b[0] - self.a[0]).hypot(self.b[1] - self.a[1]) }
    pub fn dir(&self) -> [f64; 2] { let l = self.len(); [(self.b[0] - self.a[0]) / l, (self.b[1] - self.a[1]) / l] }
    /// The largest tension at the distance s from a.
    pub fn at(&self, s: f64) -> f64 {
        let n = self.cap.len() - 1;
        let q = (s / self.len() * n as f64).clamp(0.0, n as f64);
        let i = (q as usize).min(n - 1);
        self.cap[i] + (self.cap[i + 1] - self.cap[i]) * (q - i as f64)
    }
}

/// What the tension of a reinforcement comes from: its strength [kN], the resistance to pulling it out per metre – a constant one q and k · (σ′v tan φ + c) of
/// the soil around, from the distance free from a on; head – the end a is held by a facing / a head.
#[derive(Clone, Copy)]
pub struct Bond { pub a: [f64; 2], pub b: [f64; 2], pub r: f64, pub q: f64, pub k: f64, pub free: f64, pub head: bool }

const LINES: usize = 3000;                                   // the vertical lines the section is read along
const LEAST: f64 = 0.025;                                    // the least length of a slide (of the width of the section)
const M_MIN: f64 = 0.2;                                      // the least m_α (smaller – the method gives meaningless forces)

pub struct Section { x0: f64, dx: f64, /** per line: (bottom, top, material) from the top down */ col: Vec<Vec<(f64, f64, u32)>>, mats: Vec<Mat>, /** the force; does it act on the surface */ loads: Vec<(Load, bool)>, wide: f64,
    /// the water table at every line (−∞ – none)
    zw: Vec<f64>,
    /// the horizontal force of the water standing on the surface up to every line and its moment about the height 0
    push: Vec<[f64; 2]>, pub ties: Vec<Tie> }

/// The height of a line at x (its ends go on horizontally).
fn level(p: &[[f64; 2]], x: f64) -> f64 {
    let Some(k) = p.iter().position(|q| q[0] >= x) else { return p.last().map_or(f64::NEG_INFINITY, |q| q[1]) };
    if k == 0 { return p[0][1]; }
    let (a, b) = (p[k - 1], p[k]);
    a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]).max(1e-12)
}

impl Section {
    /// x – the points, tri – the triangles (corners), mat – their materials, water – the line of the water table from the left (its ends
    /// go on horizontally; none – dry).
    pub fn new(x: &[[f64; 2]], tri: &[[u32; 3]], mat: &[u32], mats: Vec<Mat>, loads: Vec<Load>, water: &[[f64; 2]]) -> Result<Section, String> {
        let p = |i: u32| x[i as usize];
        if tri.is_empty() || tri.len() != mat.len() || tri.iter().flatten().any(|&i| i as usize >= x.len()) || mat.iter().any(|&m| m as usize >= mats.len()) {
            return Err("błędny opis przekroju".into());
        }
        let (mut lo, mut hi) = (f64::INFINITY, f64::NEG_INFINITY);
        for &i in tri.iter().flatten() { lo = lo.min(p(i)[0]); hi = hi.max(p(i)[0]); }
        let dx = (hi - lo) / LINES as f64;
        if !(dx > 0.0) { return Err("błędny opis przekroju".into()); }
        let mut col: Vec<Vec<(f64, f64, u32)>> = vec![Vec::new(); LINES];
        for (t, &m) in tri.iter().zip(mat) {
            let q = t.map(p);
            let (a, b) = (q.iter().fold(f64::INFINITY, |s, v| s.min(v[0])), q.iter().fold(f64::NEG_INFINITY, |s, v| s.max(v[0])));
            let (i0, i1) = ((((a - lo) / dx - 0.5).ceil().max(0.0)) as usize, ((b - lo) / dx - 0.5).floor());
            if i1 < 0.0 { continue; }
            for (i, col) in col.iter_mut().enumerate().take((i1 as usize + 1).min(LINES)).skip(i0) {
                let xi = lo + (i as f64 + 0.5) * dx;
                let (mut z0, mut z1) = (f64::INFINITY, f64::NEG_INFINITY);
                for k in 0..3 {
                    let (a, b) = (q[k], q[(k + 1) % 3]);
                    if (a[0] - xi) * (b[0] - xi) <= 0.0 && a[0] != b[0] {
                        let z = a[1] + (b[1] - a[1]) * (xi - a[0]) / (b[0] - a[0]);
                        z0 = z0.min(z);
                        z1 = z1.max(z);
                    }
                }
                if z1 > z0 { col.push((z0, z1, m)); }
            }
        }
        for c in &mut col {                                  // the pieces of one material joined
            c.sort_by(|a, b| b.1.total_cmp(&a.1));
            let mut o: Vec<(f64, f64, u32)> = Vec::new();
            for &(a, b, m) in c.iter() {
                match o.last_mut() { Some(l) if l.2 == m && l.0 - b < 1e-6 * (hi - lo) => l.0 = l.0.min(a), _ => o.push((a, b, m)) }
            }
            *c = o;
        }
        let mut s = Section { x0: lo, dx, col, mats, loads: Vec::new(), wide: 0.0, zw: Vec::new(), push: vec![[0.0; 2]; LINES], ties: Vec::new() };
        s.zw = (0..LINES).map(|i| level(water, lo + (i as f64 + 0.5) * dx)).collect();
        for i in 1..LINES {                                  // on the step of the surface between two lines
            let mut p = s.push[i - 1];
            if let (Some(a), Some(b)) = (s.col[i - 1].first(), s.col[i].first()) {
                let zw = 0.5 * (s.zw[i - 1] + s.zw[i]);
                if zw > a.1.min(b.1) {
                    let (d0, d1, g) = ((zw - a.1).max(0.0), (zw - b.1).max(0.0), s.mats[b.2 as usize].pw);
                    let h = 0.5 * (d0 * d0 - d1 * d1);
                    p[0] += g * h;
                    p[1] += g * (zw * h - (d0.powi(3) - d1.powi(3)) / 3.0);
                }
            }
            s.push[i] = p;
        }
        s.loads = loads.into_iter().map(|q| {
            let up = [-2.0, 0.0, 2.0].iter().filter_map(|k| s.top(q.x + k * dx)).fold(f64::INFINITY, f64::min);
            (Load { w: q.w.max(dx), ..q }, q.z > up - 0.01 * (hi - lo))
        }).collect();
        s.loads.sort_by(|a, b| a.0.x.total_cmp(&b.0.x));
        s.wide = s.loads.iter().fold(0.0, |a, q| f64::max(a, q.0.w));
        Ok(s)
    }

    fn at(&self, x: f64) -> usize { (((x - self.x0) / self.dx).max(0.0) as usize).min(LINES - 1) }
    fn line(&self, x: f64) -> &[(f64, f64, u32)] { &self.col[self.at(x)] }
    fn top(&self, x: f64) -> Option<f64> { self.line(x).first().map(|c| c.1) }

    /// k · (σ′v tan φ + c) · t at a point: the friction of the soil under its own weight (0 – no soil there, a hard body).
    fn grip(&self, p: [f64; 2]) -> f64 {
        let zw = self.zw[self.at(p[0])];
        let (mut s, mut first) = (0.0, true);
        for &(a, t, k) in self.line(p[0]) {
            if t < p[1] { break; }
            let m = &self.mats[k as usize];
            if std::mem::take(&mut first) { s += (zw - t).max(0.0) * m.pw; }
            let a0 = a.max(p[1]);
            let wet = (t.min(zw) - a0).max(0.0);
            s += (t - a0 - wet) * m.w + wet * m.ws;
            if a <= p[1] { return if m.hard { 0.0 } else { (s - m.uw * (zw - p[1]).max(0.0)).max(0.0) * m.tan + m.c }; }
        }
        0.0
    }

    /// The largest tension along a reinforcement: its strength; behind the slip surface the resistance to pulling it out (from the far end), in front of
    /// it – that of the sliding soil and of the head.
    pub fn tie(&self, d: &Bond) -> Tie {
        const N: usize = 200;
        let l = (d.b[0] - d.a[0]).hypot(d.b[1] - d.a[1]);
        let mut sum = vec![0.0; N + 1];
        for i in 0..N {
            let u = (i as f64 + 0.5) / N as f64;
            let part = (((i + 1) as f64 / N as f64 * l - d.free) / (l / N as f64)).clamp(0.0, 1.0);
            let g = if d.k > 0.0 { d.k * self.grip([d.a[0] + (d.b[0] - d.a[0]) * u, d.a[1] + (d.b[1] - d.a[1]) * u]) } else { 0.0 };
            sum[i + 1] = sum[i] + part * (d.q + g) * l / N as f64;
        }
        let all = sum[N];
        Tie { a: d.a, b: d.b, cap: sum.iter().map(|s| d.r.min(all - s).min(if d.head { f64::INFINITY } else { *s }).max(0.0)).collect() }
    }

    /// The circle through the surface at x1 < x2, the rise of its arc = s · the chord; None – outside the section, through a hard body …
    pub fn circle(&self, x1: f64, x2: f64, s: f64, n: usize) -> Option<Circle> {
        let end = self.x0 + self.dx * LINES as f64;
        if !(x1 >= self.x0 && x2 <= end && x2 - x1 > LEAST * self.dx * LINES as f64 && s > 0.0) { return None; }
        let (z1, z2) = (self.top(x1)?, self.top(x2)?);
        let l = (x2 - x1).hypot(z2 - z1);
        let d = s * l;
        let r = (l * l / 4.0 + d * d) / (2.0 * d);
        let (xc, zc) = (0.5 * (x1 + x2) - (z2 - z1) / l * (r - d), 0.5 * (z1 + z2) + (x2 - x1) / l * (r - d));
        if zc < z1.max(z2) { return None; }                   // (the arc would overhang)
        let arc = |x: f64| zc - (r * r - (x - xc) * (x - xc)).max(0.0).sqrt();
        let b = (x2 - x1) / n as f64;
        let mut w = vec![0.0; n];
        let mut base = Vec::with_capacity(n);
        for (i, w) in w.iter_mut().enumerate() {
            let x = x1 + (i as f64 + 0.5) * b;
            let z = arc(x);
            let (c, zw) = (self.line(x), self.zw[self.at(x)]);
            let mut m = None;
            if let Some(&(_, t, k)) = c.first() { *w += (zw - t).max(0.0) * self.mats[k as usize].pw * b; }
            for &(a, t, k) in c {
                if t <= z { break; }
                let (a0, k0) = (a.max(z), &self.mats[k as usize]);
                let wet = (t.min(zw) - a0).max(0.0);
                *w += ((t - a0 - wet) * k0.w + wet * k0.ws) * b;
                if a <= z { m = Some(k); break; }
            }
            let m = &self.mats[m? as usize];                  // (no soil at the arc – below the section, in an opening, over the surface)
            if m.hard { return None; }
            base.push((x, (m.c - m.uw * (zw - z).max(0.0) * m.tan) * b, m.tan));
        }
        let mut mo: f64 = w.iter().zip(&base).map(|(w, q)| w * (q.0 - xc)).sum();
        let (a, e) = (self.push[self.at(x1)], self.push[self.at(x2)]);
        mo -= zc * (e[0] - a[0]) - (e[1] - a[1]);
        let i0 = self.loads.partition_point(|q| q.0.x < x1 - self.wide);
        for (q, surf) in self.loads[i0..].iter().take_while(|q| q.0.x <= x2 + self.wide) {
            let (a, e) = ((q.x - q.w).max(x1), (q.x + q.w).min(x2));
            if e <= a { continue; }
            for (i, w) in w.iter_mut().enumerate().take((((e - x1) / b) as usize + 1).min(n)).skip(((a - x1) / b) as usize) {
                let (a, e) = (a.max(x1 + i as f64 * b), e.min(x1 + (i + 1) as f64 * b));
                let x = 0.5 * (a + e);
                if e <= a || !surf && q.z < arc(x) { continue; }
                let k = (e - a) / (2.0 * q.w);
                *w -= k * q.fz;
                mo -= k * (q.fz * (x - xc) + q.fx * (zc - q.z));
            }
        }
        let g = mo.signum();                                  // which way it slides
        if mo == 0.0 { return None; }
        for t in &self.ties {                                 // the reinforcement across the arc: its tension on the sliding body, when the slide pulls it
            let (d, l) = (t.dir(), t.len());
            let (ax, az) = (t.a[0] - xc, t.a[1] - zc);
            let (h, q) = (ax * d[0] + az * d[1], ax * ax + az * az - r * r);
            let e = h * h - q;
            if e <= 0.0 { continue; }
            for sg in [-1.0, 1.0] {
                let s = -h + sg * e.sqrt();
                let (x, z) = (t.a[0] + s * d[0], t.a[1] + s * d[1]);
                if !(0.0..=l).contains(&s) || x <= x1 || x >= x2 || z >= zc { continue; }
                let f = sg * t.at(s);                         // (out of the sliding body)
                let dm = -f * (d[1] * (x - xc) + d[0] * (zc - z));
                if dm * g >= 0.0 { continue; }
                mo += dm;
                w[(((x - x1) / b) as usize).min(n - 1)] -= f * d[1];
            }
        }
        if mo * g <= 0.0 { return None; }                     // (held by the reinforcement alone)
        let sum = |f: f64| -> Option<f64> {
            let mut t = 0.0;
            for (w, &(x, c, tan)) in w.iter().zip(&base) {
                let si = g * (x - xc) / r;
                let ma = (1.0 - si * si).max(0.0).sqrt() + si * tan / f;
                if ma < M_MIN { return None; }
                t += (c + w * tan) / ma;
            }
            Some(t * r / mo.abs())
        };
        let mut f = 1.5;
        for _ in 0..60 {
            let q = sum(f)?;
            if !(q > 0.0) || q > 1e4 { return None; }
            let e = (q - f).abs();
            f = q;
            if e < 1e-6 * f { break; }
        }
        Some(Circle { fs: f, xc, zc, r, x1, x2 })
    }

    /// The circle of the least factor of safety.
    pub fn worst(&self) -> Option<Circle> {
        const N: usize = 80;
        const D: usize = 24;
        let w = self.dx * LINES as f64;
        let at = |i: usize| self.x0 + w * (i as f64 + 0.25) / (N as f64 - 0.5);
        let rise = |k: usize| 0.01 * 50f64.powf(k as f64 / (D - 1) as f64);
        let mut all: Vec<(Circle, usize, usize, usize)> = (0..N).into_par_iter().flat_map_iter(|i| {
            (i + 1..N).flat_map(move |j| (0..D).map(move |k| (i, j, k))).filter_map(|(i, j, k)| self.circle(at(i), at(j), rise(k), 40).map(|c| (c, i, j, k))).collect::<Vec<_>>()
        }).collect();
        all.sort_by(|a, b| a.0.fs.total_cmp(&b.0.fs).then((a.1, a.2, a.3).cmp(&(b.1, b.2, b.3))));
        let mut seed: Vec<(usize, usize, usize)> = Vec::new();
        for &(_, i, j, k) in &all {
            if seed.iter().all(|s| s.0.abs_diff(i) > 2 || s.1.abs_diff(j) > 2 || s.2.abs_diff(k) > 3) { seed.push((i, j, k)); }
            if seed.len() == 40 { break; }
        }
        seed.into_par_iter().filter_map(|(i, j, k)| {
            let mut p = [at(i), at(j), rise(k).ln()];
            let of = |p: &[f64; 3]| self.circle(p[0], p[1], p[2].exp(), 200);
            let mut best = of(&p)?;
            let mut h = [w / N as f64, w / N as f64, 0.17];
            while h[0] > 2e-4 * w {
                let mut moved = false;
                for d in 0..26 {                             // all the neighbours, the diagonal ones too
                    let q = d + (d >= 13) as usize;
                    let t = [p[0] + h[0] * ((q % 3) as f64 - 1.0), p[1] + h[1] * ((q / 3 % 3) as f64 - 1.0), p[2] + h[2] * ((q / 9) as f64 - 1.0)];
                    if let Some(c) = of(&t) { if c.fs < best.fs * (1.0 - 1e-7) { best = c; p = t; moved = true; } }
                }
                if !moved { for v in &mut h { *v *= 0.5; } }
            }
            Some(best)
        }).min_by(|a, b| a.fs.total_cmp(&b.fs))
    }
}
