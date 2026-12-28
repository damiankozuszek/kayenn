//! Reinforced concrete bars (beams, columns) by EN 1992-1-1:2004+AC:2008 with the Polish National Annex: the longitudinal bars under an
//! axial force with biaxial bending (6.1), second-order effects by the nominal curvature (5.8.8), stirrups for shear and torsion (6.2,
//! 6.3), the least amounts (9.2, 9.5), cracks and stresses (7.2, 7.3), curvatures for the deflection (7.4.3). Units: m, kN, kPa.
//! Axes of a section: y along the width b, z along the height h. Forces as those of the bars of the model: N – tension +, My, Mz – positive
//! when the fibres −z, −y are stretched. Inside this module the resistance is counted with compression +: then My = Σ F·z, Mz = Σ F·y.

use crate::rc;
use rayon::prelude::*;
use std::f64::consts::PI;

type P2 = [f64; 2];

/// A member: a beam (bars at the bottom and at the top) or a column (bars along the whole perimeter); stations i0..i1.
#[derive(Clone, Copy, Default)]
pub struct Mem {
    pub column: bool, pub circ: bool, pub b: f64, pub h: f64,
    /// the axes of the bars from the bottom, the top, the side surface; the diameters at the bottom, at the top, of the stirrups
    pub ab: f64, pub at: f64, pub aside: f64, pub fb: f64, pub ft: f64,
    /// the legs of the stirrups along z, along y
    pub nz: f64, pub ny: f64,
    pub fck: f64, pub fctm: f64, pub ecm: f64, pub creep: f64, pub fyk: f64, pub es: f64, pub w: f64, pub cot: f64,
    /// the effective lengths for the bending in the plane of h (My), of b (Mz); sway not prevented
    pub l0y: f64, pub l0z: f64, pub sway_y: bool, pub sway_z: bool,
    pub torsion: bool, pub cmin: bool, pub i0: usize, pub i1: usize, pub ecs: f64,
}
pub const NMEM: usize = 28;
impl Mem {
    pub fn new(p: &[f64; NMEM]) -> Mem {
        Mem { column: p[0] != 0.0, circ: p[1] != 0.0, b: p[2], h: p[3], ab: p[4], at: p[5], aside: p[6], fb: p[7], ft: p[8], nz: p[9], ny: p[10],
              fck: p[11], fctm: p[12], ecm: p[13], creep: p[14], fyk: p[15], es: p[16], w: p[17], cot: p[18], l0y: p[19], l0z: p[20],
              sway_y: p[21] != 0.0, sway_z: p[22] != 0.0, torsion: p[23] != 0.0, cmin: p[24] != 0.0, i0: p[25] as usize, i1: p[26] as usize,
              ecs: p[27] }
    }
    fn ring(&self) -> bool { self.column || self.circ }
    fn ac(&self) -> f64 { if self.circ { PI * self.h * self.h / 4.0 } else { self.b * self.h } }
    fn eceff(&self) -> f64 { self.ecm / (1.0 + self.creep) }
    fn mat(&self, acc: bool) -> Law { let (gc, gs) = if acc { (1.2, 1.0) } else { (1.4, 1.15) }; Law::new(self.fck, self.fck / gc, self.fyk / gs, self.es) }
    fn poly(&self) -> Vec<P2> {
        if self.circ {                                          // (a polygon of the same area)
            let n = 48;
            let r = (2.0 * self.ac() / (n as f64 * (2.0 * PI / n as f64).sin())).sqrt();
            return (0..n).map(|i| { let a = 2.0 * PI * (i as f64 + 0.5) / n as f64; [r * a.cos(), r * a.sin()] }).collect();
        }
        let (y, z) = (self.b / 2.0, self.h / 2.0);
        vec![[-y, -z], [y, -z], [y, z], [-y, z]]
    }
}

/// The bars of a section: a beam – the areas at the bottom, at the top with their numbers; a column – the whole area, the numbers of the
/// bars along b and along h (with the corners); a circle – the area and the number.
#[derive(Clone, Copy, Default, Debug)]
pub struct Bars { pub a: [f64; 2], pub n: [usize; 2], pub fi: [f64; 2] }

fn bar(fi: f64) -> f64 { PI * fi * fi / 4.0 }

/// The points of the bars: (y, z, the share of the area a[k], k).
fn points(m: &Mem, q: &Bars) -> Vec<(f64, f64, f64, usize)> {
    let mut o = vec![];
    let line = |n: usize, i: usize, w: f64| if n < 2 { 0.0 } else { -w + 2.0 * w * i as f64 / (n - 1) as f64 };
    if m.circ {
        let n = q.n[0].max(4);
        let r = m.h / 2.0 - m.ab;
        for i in 0..n { let a = 2.0 * PI * i as f64 / n as f64; o.push((r * a.cos(), r * a.sin(), 1.0 / n as f64, 0)); }
    } else if m.column {
        let (nb, nh) = (q.n[0].max(2), q.n[1].max(2));
        let s = 1.0 / (2 * nb + 2 * nh - 4) as f64;
        let (y, z) = (m.b / 2.0 - m.aside, m.h / 2.0 - m.ab);
        for i in 0..nb { for g in [-1.0, 1.0] { o.push((line(nb, i, y), g * z, s, 0)); } }
        for i in 1..nh - 1 { for g in [-1.0, 1.0] { o.push((g * y, line(nh, i, z), s, 0)); } }
    } else {
        let y = m.b / 2.0 - m.aside;
        for k in 0..2 {
            let n = q.n[k].clamp(2, 12);
            let z = if k == 0 { m.ab - m.h / 2.0 } else { m.h / 2.0 - m.at };
            for i in 0..n { o.push((line(n, i, y), z, 1.0 / n as f64, k)); }
        }
    }
    o
}

/// The number of the bars of a beam that make up the area.
fn count(a: f64, fi: f64) -> usize { ((a / bar(fi) - 1e-6).ceil().max(2.0) as usize).min(12) }

// ------------------------------------------------------------------------------------------------ the resistance (6.1)
/// The design laws: the concrete – the parabola and the rectangle (3.1.7(1), Table 3.1), the steel – without hardening (3.2.7(2)b).
#[derive(Clone, Copy)]
struct Law { fcd: f64, ec2: f64, ecu: f64, n: f64, fyd: f64, es: f64 }
impl Law {
    fn new(fck: f64, fcd: f64, fyd: f64, es: f64) -> Law {
        let f = fck / 1000.0;
        let (ec2, ecu, n) = if f <= 50.0 { (2.0e-3, 3.5e-3, 2.0) } else {
            let g = ((90.0 - f) / 100.0).powi(4);
            (1e-3 * (2.0 + 0.085 * (f - 50.0).powf(0.53)), 1e-3 * (2.6 + 35.0 * g), 1.4 + 23.4 * g)
        };
        Law { fcd, ec2, ecu, n, fyd, es }
    }
    fn conc(&self, e: f64) -> f64 {
        if e <= 0.0 { 0.0 } else if e >= self.ec2 { self.fcd } else {
            let r = 1.0 - e / self.ec2;
            self.fcd * (1.0 - if self.n == 2.0 { r * r } else { r.powf(self.n) })
        }
    }
    fn steel(&self, e: f64) -> f64 { (self.es * e).clamp(-self.fyd, self.fyd) }
}

const G4: [(f64, f64); 4] = [(0.069_431_844_202_973_71, 0.173_927_422_568_726_93), (0.330_009_478_207_571_9, 0.326_072_577_431_273_07),
                             (0.669_990_521_792_428_1, 0.326_072_577_431_273_07), (0.930_568_155_797_026_3, 0.173_927_422_568_726_93)];

/// A section seen along the direction u (to the most compressed fibre): the chords at the depths of its corners, the depths of the bars.
struct Dir { u: P2, top: f64, h: f64, lev: Vec<(f64, f64, f64)>, bars: Vec<(f64, f64, usize, P2)> }
impl Dir {
    fn new(poly: &[P2], pts: &[(f64, f64, f64, usize)], ang: f64) -> Dir {
        let u = [ang.cos(), ang.sin()];                         // (y, z)
        let t = |p: &P2| p[0] * u[0] + p[1] * u[1];
        let v = |p: &P2| -p[0] * u[1] + p[1] * u[0];
        let top = poly.iter().map(t).fold(f64::MIN, f64::max);
        let bot = poly.iter().map(t).fold(f64::MAX, f64::min);
        let mut d: Vec<f64> = poly.iter().map(|p| top - t(p)).collect();
        d.sort_by(f64::total_cmp);
        d.dedup_by(|a, b| (*a - *b).abs() < 1e-9 * (top - bot));
        let n = poly.len();
        let h = top - bot;
        let chord = |s: f64| {
            let (mut a, mut b) = (f64::MAX, f64::MIN);
            for i in 0..n {
                let (p, q) = (&poly[i], &poly[(i + 1) % n]);
                let (sp, sq) = (top - t(p), top - t(q));
                if (sp - s).abs() < 1e-9 * h { a = a.min(v(p)); b = b.max(v(p)); }
                if (sp - s) * (sq - s) < 0.0 { let r = (s - sp) / (sq - sp); let c = v(p) + r * (v(q) - v(p)); a = a.min(c); b = b.max(c); }
            }
            (a, b)
        };
        let lev = d.iter().map(|&s| { let (a, b) = chord(s); (s, a, b) }).collect();
        let bars = pts.iter().map(|&(y, z, w, k)| (top - t(&[y, z]), w, k, [y, z])).collect();
        Dir { u, top, h, lev, bars }
    }
    /// The strain at the depth t (compression +) of the limit state with the neutral axis s/(1 − s) heights deep (Figure 6.1).
    fn strain(&self, l: &Law, s: f64) -> (f64, f64) {           // ε = a + b·t
        if s >= 1.0 { return (l.ec2, 0.0); }
        let x = self.h * s / (1.0 - s);
        if x <= self.h { let x = x.max(1e-9 * self.h); (l.ecu, -l.ecu / x) } else {
            let c = (1.0 - l.ec2 / l.ecu) * self.h;
            (l.ec2 * x / (x - c), -l.ec2 / (x - c))
        }
    }
    /// N (compression +), My, Mz of the limit state s with the areas a.
    fn resist(&self, l: &Law, a: &[f64; 2], s: f64) -> [f64; 3] {
        let (e0, k) = self.strain(l, s);
        let (mut n, mut mt, mut mv) = (0.0, 0.0, 0.0);
        let end = if k < 0.0 { (e0 / -k).min(self.h) } else { self.h };
        let flat = if k < 0.0 { ((e0 - l.ec2) / -k).clamp(0.0, self.h) } else { self.h };
        for w in self.lev.windows(2) {
            let ((t0, a0, b0), (t1, a1, b1)) = (w[0], w[1]);
            for (lo, hi) in [(t0, t1.min(flat)), (t0.max(flat), t1.min(end))] {
                if hi <= lo { continue; }
                for (g, wt) in G4 {
                    let t = lo + g * (hi - lo);
                    let r = (t - t0) / (t1 - t0);
                    let (va, vb) = (a0 + r * (a1 - a0), b0 + r * (b1 - b0));
                    let f = l.conc(e0 + k * t) * (vb - va) * wt * (hi - lo);
                    n += f; mt += f * (self.top - t); mv += f * (va + vb) / 2.0;
                }
            }
        }
        let u = self.u;
        let (mut y, mut z) = (mt * u[0] - mv * u[1], mt * u[1] + mv * u[0]);
        for &(t, w, q, p) in &self.bars {
            let f = l.steel(e0 + k * t) * w * a[q];
            n += f; y += f * p[0]; z += f * p[1];
        }
        [n, z, y]
    }
    /// My, Mz of the limit state with the axial force n (between those of s = 0 and s = 1).
    fn at(&self, l: &Law, a: &[f64; 2], n: f64, tol: f64) -> P2 {
        let (mut lo, mut hi) = (0.0, 1.0);
        let (mut rl, mut rh) = (self.resist(l, a, lo), self.resist(l, a, hi));
        let (mut fl, mut fh) = (rl[0] - n, rh[0] - n);
        if fl >= 0.0 { return [rl[1], rl[2]]; }
        if fh <= 0.0 { return [rh[1], rh[2]]; }
        let mut side = 0;
        for i in 0..60 {
            let s = if i % 8 == 7 { 0.5 * (lo + hi) } else { (lo * fh - hi * fl) / (fh - fl) };
            let r = self.resist(l, a, s);
            let f = r[0] - n;
            if f.abs() < tol || hi - lo < 1e-13 { return [r[1], r[2]]; }
            if f < 0.0 { lo = s; fl = f; rl = r; if side == -1 { fh *= 0.5; } side = -1; } else { hi = s; fh = f; rh = r; if side == 1 { fl *= 0.5; } side = 1; }
        }
        // (a jump of the steel stress between two close states)
        let t = ((n - rl[0]) / (rh[0] - rl[0]).max(1e-12)).clamp(0.0, 1.0);
        [rl[1] + t * (rh[1] - rl[1]), rl[2] + t * (rh[2] - rl[2])]
    }
}

/// A section with a layout of the bars, ready for the checks of the resistance.
struct Sect { poly: Vec<P2>, pts: Vec<(f64, f64, f64, usize)>, dirs: Vec<Dir>, ring: bool, circ: bool, ac: f64 }
const NQ: usize = 12;                                            // directions in a quarter
impl Sect {
    fn new(m: &Mem, q: &Bars) -> Sect {
        let (poly, pts) = (m.poly(), points(m, q));
        let ring = m.ring();
        let dirs = if m.circ {                                   // (a bar at the edge, an edge between two bars)
            [0.0, PI / q.n[0].max(4) as f64].iter().map(|&a| Dir::new(&poly, &pts, a)).collect()
        } else {
            // from the compressed side (b) to the compressed top; a beam – from the compressed bottom (the other half – by the symmetry)
            let n = if ring { 0 } else { NQ };
            (0..=NQ + n).map(|i| Dir::new(&poly, &pts, PI / 2.0 * (i as f64 - n as f64) / NQ as f64)).collect()
        };
        Sect { poly, pts, dirs, ring, circ: m.circ, ac: m.ac() }
    }
    /// Is the state n (compression +), my, mz within the resistance? On the plane of this n the resistances of all the directions of the
    /// neutral axis make a closed curve: the point of the curve on the ray through the state is compared with it.
    fn holds(&self, l: &Law, a: &[f64; 2], [n, my, mz]: [f64; 3]) -> bool {
        let tol = 1e-7 * l.fcd * self.ac;
        let s = a[0] + a[1];
        if n < -l.fyd * s - tol || n > l.fcd * self.ac + l.steel(l.ec2) * s + tol { return false; }
        let last = self.dirs.len() - 1;
        let mt = 1e-6 * l.fcd * self.ac * self.dirs[0].h.max(self.dirs[last].h);
        if self.circ {
            let m = my.hypot(mz);
            return self.dirs.iter().all(|d| { let r = d.at(l, a, n, tol); m <= r[1] * d.u[0] + r[0] * d.u[1] + mt });
        }
        let mz = mz.abs();
        let up = self.dirs[last].at(l, a, n, tol)[0];
        let (my, lo) = if self.ring { (my.abs(), -up) } else { (my, self.dirs[0].at(l, a, n, tol)[0]) };
        if mz <= 1e-3 * my.abs() + mt { return my <= up + mt && my >= lo - mt; }                 // bending in the plane of h alone
        if !self.ring && (my > up + mt || my < lo - mt) { return false; }
        let c = 0.5 * (up + lo);                                 // the centre: (c, 0)
        let v = [my - c, mz];
        let size = v[0].hypot(v[1]);
        let on = |d: &Dir| { let r = d.at(l, a, n, tol); [r[0] - c, r[1].max(0.0)] };
        let ahead = |p: &P2| p[1] * v[0] - p[0] * v[1];         // > 0: the state lies farther to the top than p
        let (mut i, mut j) = (0, last);
        let (mut pi, mut pj) = (if self.ring { on(&self.dirs[0]) } else { [lo - c, 0.0] }, [up - c, 0.0]);
        if ahead(&pi) <= 0.0 { return size <= pi[0].hypot(pi[1]) + mt; }
        while j - i > 1 {
            let k = (i + j) / 2;
            let p = on(&self.dirs[k]);
            if ahead(&p) > 0.0 { i = k; pi = p; } else { j = k; pj = p; }
        }
        let step = PI / 2.0 / NQ as f64;
        let ang = |i: usize| (i as f64 + NQ as f64 - last as f64) * step;
        let (mut x, mut y) = (ang(i), ang(j));
        for _ in 0..12 {
            // the chord between both points: the state before it is held
            let (gi, gj) = (ahead(&pi), -ahead(&pj));
            let t = (gi / (gi + gj).max(1e-300)).clamp(0.0, 1.0);
            let q = [pi[0] + t * (pj[0] - pi[0]), pi[1] + t * (pj[1] - pi[1])];
            let r = q[0].hypot(q[1]);
            if size <= r + mt { return true; }
            if (pi[0] - pj[0]).hypot(pi[1] - pj[1]) < 1e-3 * r + mt { return false; }
            let z = x + t.clamp(0.1, 0.9) * (y - x);
            let p = on(&Dir::new(&self.poly, &self.pts, z));
            if ahead(&p) > 0.0 { x = z; pi = p; } else { y = z; pj = p; }
        }
        false
    }
}

// ------------------------------------------------------------------------------------------------ the loads
/// The load cases on the stations: s – N Vy Vz T My Mz (case after case), xi – the place of a station along its member (0–1).
pub struct Load { pub s: Vec<[f64; 6]>, pub n: usize, pub xi: Vec<f64>, pub uls: rc::Combos, pub acc: Vec<bool>, pub chr: rc::Combos, pub qp: rc::Combos }
fn sum(l: &Load, c: &rc::Combos, i: usize, k: usize) -> [f64; 6] {
    let mut o = [0.0; 6];
    for (j, &f) in c.f[k * c.nc..(k + 1) * c.nc].iter().enumerate() {
        if f != 0.0 { let s = &l.s[j * l.n + i]; for q in 0..6 { o[q] += f * s[q]; } }
    }
    o
}
fn len(c: &rc::Combos) -> usize { if c.nc == 0 { 0 } else { c.f.len() / c.nc } }

/// The slenderness of a member in a plane under a combination.
#[derive(Clone, Copy, Default)]
struct Slim { lam: f64, lim: f64, m2: f64, ei: f64, m0e: f64 }

/// What a member of a combination has in common: the ends, the largest moments.
struct Whole { s: Vec<Vec<[f64; 6]>>, q: Vec<Vec<[f64; 6]>>, c: Vec<Vec<[f64; 6]>> }

fn whole(m: &Mem, l: &Load) -> Whole {
    let g = |c: &rc::Combos| (0..len(c)).map(|k| (m.i0..m.i1).map(|i| sum(l, c, i, k)).collect()).collect();
    Whole { s: g(&l.uls), q: g(&l.qp), c: g(&l.chr) }
}

/// Second-order effects of a column in one plane (j = 4: My, height h; 5: Mz, height b) under the forces s along it (5.8).
fn slim(m: &Mem, s: &[[f64; 6]], qp: &[Vec<[f64; 6]>], j: usize, l: &Law, a: f64, is: f64) -> Slim {
    let h = if j == 4 || m.circ { m.h } else { m.b };
    let (l0, sway) = if j == 4 { (m.l0y, m.sway_y) } else { (m.l0z, m.sway_z) };
    let n = s.iter().map(|x| -x[0]).fold(0.0, f64::max);
    let mut o = Slim { lam: l0 / (if m.circ { h / 4.0 } else { h / 12f64.sqrt() }), ei: l0 / 400.0, lim: f64::INFINITY, ..Default::default() };
    if n <= 0.0 { o.ei = 0.0; return o; }
    let (e1, e2) = (s[0][j], s[s.len() - 1][j]);
    let (m1, m2) = if e1.abs() < e2.abs() { (e1, e2) } else { (e2, e1) };
    let top = s.iter().map(|x| x[j].abs()).fold(0.0, f64::max);
    let nr = n / (m.ac() * l.fcd);
    // the effective creep (5.19) at the largest first-order moment
    let mq = qp.iter().map(|q| q.iter().map(|x| x[j].abs() + (-x[0]).max(0.0) * o.ei).fold(0.0, f64::max)).fold(0.0, f64::max);
    let ef = m.creep * (mq / (top + n * o.ei)).min(1.0);
    let c = if sway || top > 1.05 * m2.abs() || m2.abs() < n * o.ei { 0.7 } else { 1.7 - m1 / m2 };
    o.lim = 20.0 / (1.0 + 0.2 * ef) * 1.1 * c / nr.sqrt();        // (5.13N), B = 1,1
    o.m0e = if sway { m2.abs() } else { (0.6 * m2 + 0.4 * m1).abs().max(0.4 * m2.abs()) };
    if o.lam > o.lim {
        let d = h / 2.0 + is;                                    // (5.35)
        let om = a * l.fyd / (m.ac() * l.fcd);
        let kr = ((1.0 + om - nr) / (1.0 + om - 0.4)).clamp(0.0, 1.0);
        let kf = (1.0 + (0.35 + m.fck / 200e3 - o.lam / 150.0) * ef).max(1.0);
        o.m2 = kr * kf * (l.fyd / l.es) / (0.45 * d) * l0 * l0 / 10.0;      // (e₂; × N at the station)
    }
    o
}

/// The states [n, |My|, |Mz|] a column must hold at the station i (from i0) under the combination k: imperfections in one direction at a time (5.8.9(2)).
fn col_states(m: &Mem, s: &[[f64; 6]], xi: &[f64], i: usize, sy: &Slim, sz: &Slim) -> [[f64; 3]; 2] {
    let x = &s[i];
    let n = -x[0];
    let (my, mz) = (x[4].abs(), x[5].abs());
    if n <= 0.0 { return [[n, my, mz]; 2]; }
    let mid = (0..s.len()).min_by(|&a, &b| (xi[a] - 0.5).abs().total_cmp(&(xi[b] - 0.5).abs())) == Some(i);
    let one = |v: f64, q: &Slim, sway: bool| {
        let g = if sway { 1.0 } else { (PI * xi[i]).sin().max(0.0) };
        let v = v + n * q.m2 * g;
        if mid { v.max(q.m0e + n * q.m2) } else { v }
    };
    let (ay, az) = (one(my, sy, m.sway_y), one(mz, sz, m.sway_z));
    // the least eccentricity (6.1(4)): in one plane, when the force is not that eccentric in any
    let e0 = |h: f64| n * (h / 30.0).max(0.02);
    let b = if m.circ { m.h } else { m.b };
    let (iy, iz) = (ay + n * sy.ei, az + n * sz.ei);
    let free = |y: f64, z: f64| y >= e0(m.h) || z >= e0(b);
    [[n, if free(iy, az) { iy } else { e0(m.h) }, az], [n, ay, if free(ay, iz) { iz } else { e0(b) }]]
}

// ------------------------------------------------------------------------------------------------ shear and torsion
#[derive(Clone, Copy, Default)]
pub struct Shear {
    /// the legs along z, along y with the torsion [m²/m], the use of the struts, cot θ, calculated (else the minimum), the longitudinal bars for torsion
    pub az: f64, pub ay: f64, pub strut: f64, pub cot: f64, pub calc: bool, pub al: f64, pub vz: f64, pub vy: f64, pub t: f64,
}
/// as_ – the stretched bars across z, across y.
fn shear(m: &Mem, s: &[f64; 6], l: &Law, gc: f64, asl: P2) -> Shear {
    let (vy, vz, t) = (s[1].abs(), s[2].abs(), if m.torsion { s[3].abs() } else { 0.0 });
    // a circle – a square of the same area for the concrete, its hoops carry π/4 of straight legs (own assumptions)
    let (bw, hw) = if m.circ { let q = m.ac().sqrt(); (q, q) } else { (m.b, m.h) };
    let eff = if m.circ { PI / 4.0 } else { 1.0 };
    let a = m.ab.max(m.at);
    let dz = if m.circ { m.h / 2.0 + 2.0 * (m.h / 2.0 - m.ab) / PI } else { m.h - a };
    let dy = if m.circ { dz } else { m.b - m.aside };
    let nu = 0.6 * (1.0 - m.fck / 250e3);
    let sc = (-s[0] / m.ac() / 1000.0).min(0.2 * l.fcd / 1000.0);
    let vc = |bw: f64, d: f64, asl: f64| {
        let k = (1.0 + (0.2 / d).sqrt()).min(2.0);
        let f = m.fck / 1000.0;
        let r = (asl / (bw * d)).min(0.02);
        (((0.18 / gc * k * (100.0 * r * f).cbrt()).max(0.035 * k.powf(1.5) * f.sqrt()) + 0.15 * sc) * 1000.0 * bw * d).max(0.0)
    };
    let u = if m.circ { PI * m.h } else { 2.0 * (m.b + m.h) };
    let tef = (m.ac() / u).max(2.0 * m.ab.min(m.aside));
    let (ak, uk) = if m.circ { let d = m.h - tef; (PI * d * d / 4.0, PI * d) } else { ((m.b - tef) * (m.h - tef), 2.0 * (m.b + m.h - 2.0 * tef)) };
    let fctd = 0.7 * m.fctm / gc;
    let c = vz / vc(bw, dz, asl[0]).max(1e-9) + vy / vc(hw, dy, asl[1]).max(1e-9) + t / (2.0 * ak * tef * fctd);
    let (zz, zy) = (0.9 * dz, 0.9 * dy);
    let q = vz / (nu * l.fcd * bw * zz) + vy / (nu * l.fcd * hw * zy) + t / (2.0 * nu * l.fcd * ak * tef);
    let cot = if q >= 0.5 { 1.0 } else { ((1.0 / q.max(1e-12) + (1.0 / (q * q).max(1e-24) - 4.0).sqrt()) / 2.0).min(m.cot) };
    let calc = c > 1.0;
    let mut o = Shear { strut: q * (cot + 1.0 / cot), cot, calc, vz, vy, t, ..Default::default() };
    if calc {
        let leg = t / (2.0 * ak * l.fyd * cot);
        let one = |v: f64, z: f64, n: f64| n * (v / (z * l.fyd * cot * eff) / n + leg);
        o.az = one(vz, zz, m.nz);
        o.ay = one(vy, zy, m.ny);
        o.al = t * uk * cot / (2.0 * ak * l.fyd);
    }
    o
}

// ------------------------------------------------------------------------------------------------ serviceability
/// ∫1, y, z, yy, yz, zz over a polygon.
fn moments(p: &[P2]) -> [f64; 6] {
    let mut o = [0.0; 6];
    for i in 1..p.len().max(1) - 1 {
        let t = [p[0], p[i], p[i + 1]];
        let a = 0.5 * ((t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]));
        let (sy, sz) = (t.iter().map(|q| q[0]).sum::<f64>(), t.iter().map(|q| q[1]).sum::<f64>());
        let pr = |j: usize, k: usize, a_: f64, b_: f64| a / 12.0 * (t.iter().map(|q| q[j] * q[k]).sum::<f64>() + a_ * b_);
        o[0] += a; o[1] += a * sy / 3.0; o[2] += a * sz / 3.0;
        o[3] += pr(0, 0, sy, sy); o[4] += pr(0, 1, sy, sz); o[5] += pr(1, 1, sz, sz);
    }
    o
}
/// The part of a polygon with c + a·y + b·z ≤ 0.
fn cut(p: &[P2], [c, a, b]: [f64; 3]) -> Vec<P2> {
    let f = |q: &P2| c + a * q[0] + b * q[1];
    let mut o = vec![];
    for i in 0..p.len() {
        let (q, r) = (p[i], p[(i + 1) % p.len()]);
        let (u, v) = (f(&q), f(&r));
        if u <= 0.0 { o.push(q); }
        if u * v < 0.0 { let t = u / (u - v); o.push([q[0] + t * (r[0] - q[0]), q[1] + t * (r[1] - q[1])]); }
    }
    o
}
fn solve3(k: [[f64; 3]; 3], f: [f64; 3]) -> Option<[f64; 3]> {
    let mut a = [[0.0; 4]; 3];
    for i in 0..3 { for j in 0..3 { a[i][j] = k[i][j]; } a[i][3] = f[i]; }
    let big = (0..3).map(|i| k[i][i].abs()).fold(0.0, f64::max);
    for i in 0..3 {
        let p = (i..3).max_by(|&x, &y| a[x][i].abs().total_cmp(&a[y][i].abs()))?;
        a.swap(i, p);
        if a[i][i].abs() < 1e-14 * big { return None; }
        for r in 0..3 { if r != i { let g = a[r][i] / a[i][i]; for c in i..4 { a[r][c] -= g * a[i][c]; } } }
    }
    Some([a[0][3] / a[0][0], a[1][3] / a[1][1], a[2][3] / a[2][2]])
}

/// An elastic section for the serviceability: strains e0 + e1·y + e2·z (tension +); full – the concrete carries tension; cs – the shrinkage.
struct Elastic<'a> { poly: &'a [P2], bars: Vec<(P2, f64)>, ec: f64, es: f64 }
impl Elastic<'_> {
    fn solve(&self, s: &[f64; 6], full: bool, cs: f64) -> Option<[f64; 3]> {
        let f = [s[0], -s[5], -s[4]];
        let st = |c: &[f64; 6]| -> ([[f64; 3]; 3], [f64; 3]) {
            let mut q: [f64; 6] = std::array::from_fn(|i| c[i] * self.ec);
            let load = [f[0] - cs * q[0], f[1] - cs * q[1], f[2] - cs * q[2]];
            for (p, a) in &self.bars { let k = a * self.es; for (i, v) in [1.0, p[0], p[1], p[0] * p[0], p[0] * p[1], p[1] * p[1]].iter().enumerate() { q[i] += k * v; } }
            ([[q[0], q[1], q[2]], [q[1], q[3], q[4]], [q[2], q[4], q[5]]], load)
        };
        let all = moments(self.poly);
        let (k, l) = st(&all);
        let mut e = solve3(k, l)?;
        if full { return Some(e); }
        let size = self.poly.iter().map(|p| p[0].abs().max(p[1].abs())).fold(0.0, f64::max);
        let norm = |e: &[f64; 3]| e[0].abs() + size * (e[1].abs() + e[2].abs());
        let mut relax = 1.0;
        let mut last = f64::MAX;
        for _ in 0..200 {
            let (k, l) = st(&moments(&cut(self.poly, [e[0] + cs, e[1], e[2]])));
            let n = solve3(k, l)?;
            if !n.iter().all(|x| x.is_finite()) || norm(&n) > 0.5 { return None; }
            let d = norm(&[n[0] - e[0], n[1] - e[1], n[2] - e[2]]);
            if d <= 1e-9 * norm(&n) + 1e-15 { return Some(n); }
            if d > 0.9 * last { relax = f64::max(relax * 0.6, 0.05); }
            last = d;
            for i in 0..3 { e[i] += relax * (n[i] - e[i]); }
        }
        None
    }
    fn at(e: &[f64; 3], p: &P2) -> f64 { e[0] + e[1] * p[0] + e[2] * p[1] }
    fn range(&self, e: &[f64; 3]) -> (f64, f64) { self.poly.iter().map(|p| Self::at(e, p)).fold((f64::MAX, f64::MIN), |a, v| (a.0.min(v), a.1.max(v))) }
}

#[derive(Clone, Copy, Default)]
pub struct Sls {
    /// the crack widths with the bottom / the top stretched the most, the stresses of the bars, of the concrete (characteristic, quasi-permanent),
    /// the tensile stress / fctm of the characteristic combinations
    pub w: P2, pub ss: f64, pub sc: f64, pub scq: f64, pub cr: f64, pub fail: bool,
}

/// The crack width (7.3.4) for the strains e of the cracked section: (the width, stretched the most at the top).
fn crack(m: &Mem, el: &Elastic, e: &[f64; 3], fi: &P2, n: &[usize; 2]) -> (f64, bool) {
    let g = e[1].hypot(e[2]);
    let u = if g < 1e-12 { [0.0, -1.0] } else { [e[1] / g, e[2] / g] };
    let up = u[1] > 0.0;
    let t = |p: &P2| p[0] * u[0] + p[1] * u[1];
    let (top, bot) = el.poly.iter().map(t).fold((f64::MIN, f64::MAX), |a, v| (a.0.max(v), a.1.min(v)));
    let h = top - bot;
    let (e1, e2) = (e[0] + g * top, e[0] + g * bot);
    let far = el.bars.iter().filter(|b| b.1 > 1e-9).map(|b| top - t(&b.0)).fold(f64::MAX, f64::min);     // the outermost bars
    if e1 <= 0.0 || far > h { return (0.0, up); }
    let es = e1 - g * far;
    if es <= 0.0 { return (0.0, up); }
    let (x, k2) = if e2 < 0.0 { (h * -e2 / (e1 - e2), 0.5) } else { (0.0, (e1 + e2) / (2.0 * e1)) };
    let mut hc = (2.5 * far).min(h / 2.0);
    if x > 0.0 { hc = hc.min((h - x) / 3.0); }
    let area = moments(&cut(el.poly, [top - hc, -u[0], -u[1]]))[0];
    let a: f64 = el.bars.iter().filter(|b| top - t(&b.0) <= hc.max(far) + 1e-9).map(|b| b.1).sum();
    let k = if m.ring() || !up { 0 } else { 1 };
    let (f, ax) = (fi[k], if k == 0 { m.ab } else { m.at });
    let c = (ax.min(m.aside) - f / 2.0).max(0.0);
    let rho = a / area.max(1e-12);
    let gap = if m.circ { PI * (m.h - 2.0 * m.ab) / n[0].max(4) as f64 } else if m.column && u[0].abs() > u[1].abs() { (m.h - 2.0 * m.ab) / (n[1].max(2) - 1) as f64 }
              else { (m.b - 2.0 * m.aside) / (n[k].max(2) - 1) as f64 };
    let sr = if gap > 5.0 * (c + f / 2.0) { 1.3 * (h - x) } else { 3.4 * c + 0.8 * k2 * 0.425 * f / rho };
    let d = es - 0.4 * m.fctm / (m.es * rho) * (1.0 + m.es / m.ecm * rho);
    (sr * d.max(0.6 * es), up)
}

/// The largest tensile stress of the uncracked concrete section over fctm at the most stretched fibre, and whether it is at the top.
fn tension(m: &Mem, s: &[f64; 6]) -> (f64, bool) {
    let n = s[0] / m.ac();
    if m.circ { let w = PI * m.h.powi(3) / 32.0; return ((n + s[4].hypot(s[5]) / w) / m.fctm, s[4] < 0.0); }
    ((n + 6.0 * s[4].abs() / (m.b * m.h * m.h) + 6.0 * s[5].abs() / (m.h * m.b * m.b)) / m.fctm, s[4] < 0.0)
}

fn sls(m: &Mem, sec: &Sect, q: &Bars, chr: &[[f64; 6]], qp: &[[f64; 6]]) -> Sls {
    let el = Elastic { poly: &sec.poly, bars: sec.pts.iter().map(|p| ([p.0, p.1], p.2 * q.a[p.3])).collect(), ec: m.eceff(), es: m.es };
    let mut o = Sls::default();
    let mut face = [false; 2];
    for s in chr.iter().chain(qp) {
        let (r, up) = tension(m, s);
        o.cr = o.cr.max(r);
        if r > 1.0 { face[if m.ring() { 0 } else { up as usize }] = true; }
    }
    for (i, s) in chr.iter().chain(qp).enumerate() {
        let quasi = i >= chr.len();
        let open = o.cr > 1.0 && face[if m.ring() { 0 } else { (s[4] < 0.0) as usize }];
        let Some(e) = el.solve(s, !open, 0.0) else { o.fail = true; continue; };
        let (lo, _) = el.range(&e);
        let sc = -el.ec * lo.min(0.0);
        if quasi {
            o.scq = o.scq.max(sc);
            if open {
                let (w, up) = crack(m, &el, &e, &q.fi, &q.n);
                o.w[up as usize] = o.w[up as usize].max(w);
            }
        } else {
            o.sc = o.sc.max(sc);
            if open { o.ss = o.ss.max(el.bars.iter().filter(|b| b.1 > 1e-9).map(|b| m.es * Elastic::at(&e, &b.0)).fold(0.0, f64::max)); }
        }
    }
    o
}

// ------------------------------------------------------------------------------------------------ the design
pub const R_ULS: u8 = 1;
pub const R_MIN: u8 = 2;
pub const R_TORSION: u8 = 3;
pub const R_CMIN: u8 = 4;
pub const R_CRACK: u8 = 5;
pub const R_STRESS: u8 = 6;
pub const R_COMP: u8 = 7;
pub const F_CONC: u8 = 1;
pub const F_MAX: u8 = 2;
pub const F_SLS: u8 = 4;
pub const F_STRUT: u8 = 8;
pub const F_DENSE: u8 = 16;

#[derive(Clone, Copy, Default)]
pub struct Des {
    pub a: P2, pub uls: P2, pub why: [u8; 2], pub sh: Shear, pub flag: u8, pub n: [usize; 2],
    /// slenderness and its limit in both planes, the second-order eccentricities
    pub lam: [f64; 4], pub e2: P2,
    /// the state that decides (n, My, Mz with all the additions) and its combination
    pub gov: [f64; 3], pub combo: usize,
}

/// The least stirrups of a beam (9.2.2(5)) along the width bw [m²/m].
fn min_stirrups(m: &Mem, bw: f64) -> f64 { 0.08 * (m.fck / 1000.0).sqrt() / (m.fyk / 1000.0) * bw }

fn is_of(m: &Mem, pts: &[(f64, f64, f64, usize)]) -> P2 {
    let (mut y, mut z) = (0.0, 0.0);
    for p in pts { y += p.2 * p.0 * p.0; z += p.2 * p.1 * p.1; }
    if m.circ { let r = ((y + z) / 2.0f64).sqrt(); return [r, r]; }
    [z.sqrt(), y.sqrt()]
}

/// The area of a column that holds the states of the station i, from a on; None – not up to cap.
#[allow(clippy::too_many_arguments)]
fn column_area(m: &Mem, l: &Load, w: &Whole, sec: &Sect, i: usize, a0: f64, cap: f64, o: &mut Des) -> Option<f64> {
    let is = is_of(m, &sec.pts);
    let xi = &l.xi[m.i0..m.i1];
    let mut a = a0;
    for _ in 0..25 {
        let old = a;
        for (k, s) in w.s.iter().enumerate() {
            let law = m.mat(l.acc[k]);
            let (sy, sz) = (slim(m, s, &w.q, 4, &law, a, is[0]), slim(m, s, &w.q, 5, &law, a, is[1]));
            for (j, q) in [sy, sz].iter().enumerate() {
                if q.lim.is_finite() && q.lam / q.lim > o.lam[2 * j] / o.lam[2 * j + 1].max(1e-9) { o.lam[2 * j] = q.lam; o.lam[2 * j + 1] = q.lim; }
                o.e2[j] = o.e2[j].max(q.m2);
            }
            for st in col_states(m, s, xi, i, &sy, &sz) {
                if sec.holds(&law, &[a, 0.0], st) { continue; }
                o.gov = st;
                o.combo = k;
                if !sec.holds(&law, &[cap, 0.0], st) { return None; }
                let (mut lo, mut hi) = (a, cap);
                while hi - lo > 1e-4 * hi { let c = 0.5 * (lo + hi); if sec.holds(&law, &[c, 0.0], st) { hi = c; } else { lo = c; } }
                a = hi;
            }
        }
        if a <= old * (1.0 + 5e-4) { return Some(a); }
    }
    Some(a)
}

fn design_ring(m: &Mem, l: &Load) -> Vec<Des> {
    let w = whole(m, l);
    let ns = m.i1 - m.i0;
    let (cap, one) = (0.04 * m.ac(), bar(m.fb));
    // the first layout: bars not farther than 0,35 m apart
    let (y, z) = (m.b - 2.0 * m.aside, m.h - 2.0 * m.ab);
    let far = |w: f64| (w / 0.35).ceil().max(1.0) as usize + 1;
    let mut n = if m.circ { [((PI * z / 0.35).ceil() as usize).max(6), 0] } else { [far(y), far(z)] };
    let total = |n: &[usize; 2]| if m.circ { n[0] } else { 2 * n[0] + 2 * n[1] - 4 };
    let least = m.fb + m.fb.max(0.021);
    loop {
        let sec = Sect::new(m, &Bars { a: [0.0; 2], n, fi: [m.fb; 2] });
        let nq = w.s.iter().zip(&l.acc).map(|(s, &acc)| 0.1 * s.iter().map(|x| -x[0]).fold(0.0, f64::max) / m.mat(acc).fyd).fold(0.0, f64::max);
        let amin = nq.max(0.002 * m.ac());                       // (9.12N)
        let out: Vec<Des> = (0..ns).map(|i| {
            let mut o = Des { n, why: [R_MIN, 0], ..Default::default() };
            let mut a;
            match column_area(m, l, &w, &sec, i, amin, cap, &mut o) {
                Some(x) => { a = x; if a > amin * 1.0001 { o.why[0] = R_ULS; } }
                None => { a = cap; o.why[0] = R_ULS; o.flag |= F_CONC; }
            }
            o.uls[0] = a;
            // shear: a half of the bars stretched
            let mut al = 0.0f64;
            for (k, s) in w.s.iter().enumerate() {
                let q = shear(m, &s[i], &m.mat(l.acc[k]), if l.acc[k] { 1.2 } else { 1.4 }, [a / 2.0; 2]);
                worst(&mut o.sh, &q);
                al = al.max(q.al);
            }
            if al > 0.0 { a += al; o.why[0] = R_TORSION; }
            finish_shear(m, &mut o);
            // cracks, stresses
            let (c, q): (Vec<_>, Vec<_>) = (w.c.iter().map(|s| s[i]).collect(), w.q.iter().map(|s| s[i]).collect());
            if m.cmin {
                let x = q.iter().map(|s| crack_least(m, s)).fold(0.0, f64::max);
                if 2.0 * x > a { a = 2.0 * x; o.why[0] = R_CMIN; }
            }
            let get = |a: f64| sls(m, &sec, &Bars { a: [a, 0.0], n, fi: [m.fb; 2] }, &c, &q);
            let bad = |r: &Sls| r.fail || r.w[0].max(r.w[1]) > m.w * 1.001 || r.ss > 0.8 * m.fyk * 1.001;
            let r = get(a);
            if r.cr > 1.0 && bad(&r) {
                let why = if r.w[0].max(r.w[1]) > m.w { R_CRACK } else { R_STRESS };
                if bad(&get(cap)) { o.flag |= F_SLS; } else {
                    let (mut lo, mut hi) = (a, cap);
                    while hi - lo > 1e-3 * hi { let c = 0.5 * (lo + hi); if bad(&get(c)) { lo = c; } else { hi = c; } }
                    a = hi;
                    o.why[0] = why;
                }
            }
            if get(a).sc > m.fck * (1.0 + 1e-6) { o.flag |= F_SLS; }
            if a > cap * (1.0 + 1e-9) { o.flag |= F_MAX; }
            o.a[0] = a;
            o
        }).collect();
        let need = out.iter().map(|o| o.a[0]).fold(0.0, f64::max);
        if total(&n) as f64 * one >= need * (1.0 - 1e-9) { return out; }
        let old = n;
        if m.circ { n[0] = ((need / one - 1e-9).ceil() as usize).max(n[0] + 1); if PI * z / (n[0] as f64) < least { return dense(out); } } else {
            while (total(&n) as f64) * one < need * (1.0 - 1e-9) {
                let k = if y / (n[0] - 1) as f64 >= z / (n[1] - 1) as f64 { 0 } else { 1 };
                n[k] += 1;
                if [y, z][k] / ((n[k] - 1) as f64) < least {
                    n[k] -= 1;
                    let j = 1 - k;
                    n[j] += 1;
                    if [y, z][j] / ((n[j] - 1) as f64) < least { return dense(out); }
                }
            }
        }
        if n == old { return out; }
    }
}
fn dense(mut o: Vec<Des>) -> Vec<Des> { for d in o.iter_mut() { d.flag |= F_DENSE; } o }

/// The least bars for crack control (7.3.2) of the most stretched face of a rectangle under quasi-permanent forces.
fn crack_least(m: &Mem, s: &[f64; 6]) -> f64 {
    let up = s[4] < 0.0;
    let (h, b) = if m.circ { let q = m.ac().sqrt(); (q, q) } else { (m.h, m.b) };
    let (r, _) = tension(m, s);
    if r <= 0.0 { return 0.0; }
    let (a, f) = if up && !m.ring() { (m.at, m.ft) } else { (m.ab, m.fb) };
    let e = rc::Sec { h, a: [a; 4], fi: [f; 4], fctm: m.fctm, fyk: m.fyk, w: [m.w; 2], ..Default::default() };
    b * rc::crack_min(&e, 0, s[0] / b, s[4].abs() / b)
}

fn worst(o: &mut Shear, q: &Shear) {
    let calc = o.calc || q.calc;
    let (az, ay, strut, al) = (o.az.max(q.az), o.ay.max(q.ay), o.strut.max(q.strut), o.al.max(q.al));
    if q.az + q.ay > o.az + o.ay || !o.calc && (o.cot == 0.0 || q.strut > o.strut) { *o = *q; }
    o.az = az; o.ay = ay; o.strut = strut; o.al = al; o.calc = calc;
}
fn finish_shear(m: &Mem, o: &mut Des) {
    if o.sh.strut > 1.0 + 1e-9 { o.flag |= F_STRUT; }
    if !m.column || o.sh.calc {
        let (bw, hw) = if m.circ { (m.ac().sqrt(), m.ac().sqrt()) } else { (m.b, m.h) };
        let (z, y) = (min_stirrups(m, bw), if o.sh.ay > 0.0 && m.column { min_stirrups(m, hw) } else { 0.0 });
        if o.sh.az <= z && o.sh.ay <= y { o.sh.calc = false; }
        o.sh.az = o.sh.az.max(z);
        o.sh.ay = o.sh.ay.max(y);
    }
}

/// The moments stretching the bottom (g = 1) or the top (−1) along a beam with the addition of the shear (6.2.3(7)), not over the largest one.
fn shifted(s: &[f64; 6], g: f64, top: f64, z: f64, cot: f64) -> f64 { (g * s[4] + 0.5 * s[2].abs() * cot * z).min(top) }

fn design_beam(m: &Mem, l: &Load) -> Vec<Des> {
    let w = whole(m, l);
    let ns = m.i1 - m.i0;
    let cap = 0.04 * m.ac();
    let ax = [m.ab, m.at];
    let fi = [m.fb, m.ft];
    // the faces stretched anywhere along the beam: the least bars on the whole of them
    let mut tens = [false; 2];
    for s in w.s.iter().chain(&w.c).flatten() {
        for k in 0..2 { let g = [1.0, -1.0][k]; if s[0] / m.ac() + g * 6.0 * s[4] / (m.b * m.h * m.h) > 1e-3 * m.fctm { tens[k] = true; } }
    }
    let top: Vec<P2> = w.s.iter().map(|s| std::array::from_fn(|k| s.iter().map(|x| [1.0, -1.0][k] * x[4]).fold(0.0, f64::max))).collect();
    let amin = |k: usize| (0.26 * m.fctm / m.fyk).max(0.0013) * m.b * (m.h - ax[k]);
    (0..ns).map(|i| {
        let mut o = Des::default();
        let mut a = [0.0f64; 2];
        let raise = |a: &mut P2, why: &mut [u8; 2], k: usize, v: f64, r: u8| if v > a[k] * (1.0 + 1e-9) && v > 1e-9 { a[k] = v; why[k] = r; };
        let mut al = 0.0f64;
        let mut states = vec![];
        for (k, s) in w.s.iter().enumerate() {
            let law = m.mat(l.acc[k]);
            let q = rc::Mat { fcd: law.fcd, fyd: law.fyd, es: m.es, fck: m.fck };
            let x = &s[i];
            let sh = shear(m, x, &law, if l.acc[k] { 1.2 } else { 1.4 }, [0.0; 2]);
            al = al.max(sh.al);
            let mut any = false;
            for f in 0..2 {
                let g = [1.0, -1.0][f];
                let v = shifted(x, g, top[k][f], 0.9 * (m.h - ax[f]), sh.cot);
                if v <= 0.0 && x[0] <= 0.0 && !(x[4] == 0.0 && f == 0 && x[0] < 0.0) { continue; }
                any = true;
                let (a1, a2, u) = rc::strip(x[0] / m.b, v / m.b, m.h, m.h - ax[f], ax[1 - f], &q);
                if u > 1.0 + 1e-9 && a2 <= 0.0 && a1 >= 0.0 { o.flag |= F_CONC; }
                let old = a;
                raise(&mut a, &mut o.why, f, a1.abs() * m.b, if a1 < 0.0 { R_COMP } else { R_ULS });
                raise(&mut a, &mut o.why, 1 - f, a2 * m.b, R_COMP);
                if a != old { o.gov = [-x[0], g * v, x[5]]; o.combo = k; }
                states.push((k, [-x[0], g * v.max(-x[0] * (m.h / 30.0).max(0.02)), x[5]]));
            }
            if !any && (x[5] != 0.0 || x[4] != 0.0) { states.push((k, [-x[0], x[4], x[5]])); }
        }
        // bending in both planes: more bars, in the corners
        let need = |a: &P2, st: &(usize, [f64; 3])| {
            let q = Bars { a: *a, n: [count(a[0], fi[0]), count(a[1], fi[1])], fi };
            Sect::new(m, &q).holds(&m.mat(l.acc[st.0]), a, st.1)
        };
        for st in states.iter().filter(|s| s.1[2].abs() > 1e-3 * s.1[1].abs() + 1e-3) {
            let base: P2 = std::array::from_fn(|k| a[k].max(2.0 * bar(0.006)));
            if need(&base, st) { if a[0] < base[0] || a[1] < base[1] { if !need(&a, st) { for k in 0..2 { raise(&mut a, &mut o.why, k, base[k], R_ULS); } } } continue; }
            let at = |t: f64| -> P2 { std::array::from_fn(|k| (base[k] * t).max((t - 1.0) * amin(k)).min(cap)) };
            let mut hi = 2.0;
            while hi < 200.0 && !need(&at(hi), st) { hi *= 1.6; }
            if !need(&at(hi), st) { o.flag |= F_CONC; continue; }
            let mut lo = 1.0;
            for _ in 0..14 { let c = 0.5 * (lo + hi); if need(&at(c), st) { hi = c; } else { lo = c; } }
            let v = at(hi);
            for k in 0..2 { raise(&mut a, &mut o.why, k, v[k], R_ULS); }
            o.gov = st.1;
            o.combo = st.0;
        }
        o.uls = a;
        if al > 0.0 { for k in 0..2 { a[k] += al / 2.0; if al / 2.0 > 0.5 * a[k] { o.why[k] = R_TORSION; } } }
        for k in 0..2 { if tens[k] { raise(&mut a, &mut o.why, k, amin(k), R_MIN); } }
        for (k, s) in w.s.iter().enumerate() {
            let x = &s[i];
            let q = shear(m, x, &m.mat(l.acc[k]), if l.acc[k] { 1.2 } else { 1.4 }, [if x[4] >= 0.0 { a[0] } else { a[1] }, (a[0] + a[1]) / 2.0]);
            worst(&mut o.sh, &q);
        }
        finish_shear(m, &mut o);
        let (c, q): (Vec<_>, Vec<_>) = (w.c.iter().map(|s| s[i]).collect(), w.q.iter().map(|s| s[i]).collect());
        if m.cmin { for s in &q { let k = (s[4] < 0.0) as usize; let v = crack_least(m, s); raise(&mut a, &mut o.why, k, v, R_CMIN); } }
        // cracks and stresses
        let get = |a: &P2| { let b = Bars { a: *a, n: [count(a[0], fi[0]), count(a[1], fi[1])], fi }; sls(m, &Sect::new(m, &b), &b, &c, &q) };
        let r = get(&a);
        if r.cr > 1.0 {
            for k in 0..2 {
                let bad = |r: &Sls| r.fail || r.w[k] > m.w * 1.001 || r.ss > 0.8 * m.fyk * 1.001;
                if !tens[k] || !c.iter().chain(&q).any(|s| (s[4] < 0.0) as usize == k) { continue; }
                let r = get(&a);
                if !bad(&r) { continue; }
                let with = |v: f64| { let mut x = a; x[k] = v; x };
                let why = if r.w[k] > m.w { R_CRACK } else { R_STRESS };
                if bad(&get(&with(cap))) { if r.w[k] > m.w * 1.001 || k == 1 { o.flag |= F_SLS; } continue; }
                let (mut lo, mut hi) = (a[k], cap);
                while hi - lo > 1e-3 * hi { let c = 0.5 * (lo + hi); if bad(&get(&with(c))) { lo = c; } else { hi = c; } }
                a[k] = hi;
                o.why[k] = why;
            }
        }
        if get(&a).sc > m.fck * (1.0 + 1e-6) { o.flag |= F_SLS; }
        if a[0] > cap * (1.0 + 1e-9) || a[1] > cap * (1.0 + 1e-9) { o.flag |= F_MAX; }
        o.a = a;
        o.n = [count(a[0], fi[0]), count(a[1], fi[1])];
        o
    }).collect()
}

pub fn design(l: &Load, m: &[Mem]) -> Vec<Des> { m.par_iter().map(|m| if m.ring() { design_ring(m, l) } else { design_beam(m, l) }).flatten().collect() }

// ------------------------------------------------------------------------------------------------ the check of given bars
#[derive(Clone, Copy, Default)]
pub struct Chk { pub use_: f64, pub combo: usize, pub gov: [f64; 3], pub sh: Shear, pub sls: Sls, pub lam: [f64; 4], pub e2: P2 }

/// The part of the resistance used by a state: the least μ with the state / μ still held; from – what is used already.
fn used(sec: &Sect, l: &Law, a: &P2, st: &[f64; 3], from: f64) -> f64 {
    let ok = |u: f64| sec.holds(l, a, st.map(|v| v / u));
    if ok(from) { return from; }
    let (mut lo, mut hi) = (from, from * 2.0);
    while !ok(hi) { lo = hi; hi *= 2.0; if hi > 1e3 { return hi; } }
    while hi - lo > 1e-4 * hi { let c = 0.5 * (lo + hi); if ok(c) { hi = c; } else { lo = c; } }
    hi
}

/// The bars left for the bending beside those for torsion al: a half of them at each face – as the design puts them –, what one face lacks
/// taken from the other.
fn without(m: &Mem, q: &P2, al: f64) -> P2 {
    let half = if m.ring() { [al, 0.0] } else { [al / 2.0; 2] };
    let d: P2 = std::array::from_fn(|k| half[k].min(q[k]));
    std::array::from_fn(|k| (q[k] - d[k] - (half[1 - k] - d[1 - k])).max(1e-3 * q[k]))
}

/// bars – those at every station.
pub fn check(l: &Load, m: &[Mem], bars: &[Bars]) -> Vec<Chk> {
    m.par_iter().map(|m| {
        let w = whole(m, l);
        let xi = &l.xi[m.i0..m.i1];
        (0..m.i1 - m.i0).map(|i| {
            let q = &bars[m.i0 + i];
            let sec = Sect::new(m, q);
            let mut o = Chk { use_: 1e-3, ..Default::default() };
            let is = is_of(m, &sec.pts);
            for (k, s) in w.s.iter().enumerate() {
                let law = m.mat(l.acc[k]);
                let mut st = vec![];
                let x = &s[i];
                let asl = if m.ring() { [q.a[0] / 2.0; 2] } else { [if x[4] >= 0.0 { q.a[0] } else { q.a[1] }, (q.a[0] + q.a[1]) / 2.0] };
                let sh = shear(m, x, &law, if l.acc[k] { 1.2 } else { 1.4 }, asl);
                if m.ring() {
                    let (sy, sz) = (slim(m, s, &w.q, 4, &law, q.a[0], is[0]), slim(m, s, &w.q, 5, &law, q.a[0], is[1]));
                    if m.column {
                        for (j, v) in [sy, sz].iter().enumerate() {
                            if v.lim.is_finite() && v.lam / v.lim > o.lam[2 * j] / o.lam[2 * j + 1].max(1e-9) { o.lam[2 * j] = v.lam; o.lam[2 * j + 1] = v.lim; }
                            o.e2[j] = o.e2[j].max(v.m2);
                        }
                    }
                    st.extend(col_states(m, s, xi, i, &sy, &sz));
                } else {
                    for f in 0..2 {
                        let g = [1.0, -1.0][f];
                        let top = s.iter().map(|x| g * x[4]).fold(0.0, f64::max);
                        let v = shifted(x, g, top, 0.9 * (m.h - [m.ab, m.at][f]), sh.cot);
                        if v > 0.0 || g * x[4] >= 0.0 { st.push([-x[0], g * v.max(0.0).max(-x[0] * (m.h / 30.0).max(0.02)), x[5]]); }
                    }
                }
                // the bars for torsion are not there for the bending
                let a = without(m, &q.a, sh.al);
                for s in st { let u = used(&sec, &law, &a, &s, o.use_); if u > o.use_ { o.use_ = u; o.combo = k; o.gov = s; } }
                worst(&mut o.sh, &sh);
            }
            let mut d = Des { sh: o.sh, ..Default::default() };
            finish_shear(m, &mut d);
            o.sh = d.sh;
            let (c, p): (Vec<_>, Vec<_>) = (w.c.iter().map(|s| s[i]).collect(), w.q.iter().map(|s| s[i]).collect());
            o.sls = sls(m, &sec, q, &c, &p);
            o
        }).collect::<Vec<_>>()
    }).flatten().collect()
}

/// The mean curvatures (7.18) about y and z at the stations under the quasi-permanent combination k: long-term, with the shrinkage; cr – the
/// tensile stress / fctm of the characteristic combinations (a place cracked by them stays cracked).
pub fn curvatures(l: &Load, m: &[Mem], bars: &[Bars], cr: &[f64], k: usize) -> Vec<[f64; 3]> {
    m.par_iter().map(|m| (m.i0..m.i1).map(|i| {
        let s = sum(l, &l.qp, i, k);
        let sec = Sect::new(m, &bars[i]);
        let el = Elastic { poly: &sec.poly, bars: sec.pts.iter().map(|p| ([p.0, p.1], p.2 * bars[i].a[p.3])).collect(), ec: m.eceff(), es: m.es };
        let kap = |e: [f64; 3]| [-e[2], -e[1]];
        let one = el.solve(&s, true, m.ecs).map(kap).unwrap_or([0.0; 2]);
        let r = tension(m, &s).0;
        if cr[i].max(r) <= 1.0 { return [one[0], one[1], 0.0]; }
        let z = if r > 1.0 { 1.0 - 0.5 / (r * r) } else { 0.5 };
        match el.solve(&s, false, m.ecs) {
            Some(e) => { let t = kap(e); [z * t[0] + (1.0 - z) * one[0], z * t[1] + (1.0 - z) * one[1], z] }
            None => [one[0], one[1], -1.0],
        }
    }).collect::<Vec<_>>()).flatten().collect()
}
