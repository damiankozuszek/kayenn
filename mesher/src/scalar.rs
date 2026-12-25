//! A scalar field in the model: div(k grad u) + q = c du/dt – the flow of heat (u – the temperature) and of water in a soil (u – the
//! hydraulic head). One unknown per node of solids (TET10), plates (the mean value over the thickness and, as a second unknown of the node,
//! half of the difference between the faces) and bars; the caller numbers the unknowns, so parts in contact can share them.
//! In time: SDIRK2 (two implicit stages with one matrix, L-stable, the second order). Water: the free surface – the conductivity falls to
//! KMIN above it (a fixed mesh), the faces water can leave by – h = z where it flows out, closed elsewhere.

use crate::chol::Llt;
use crate::elem::{tab, tet_grad, tet_mass};
use crate::geom::V3;
use crate::order::Graph;
use rayon::prelude::*;

const NONE: u32 = u32::MAX;
/// The conductivity of the ground above the free surface (a part of the full one).
pub const KMIN: f64 = 1e-3;
const G: f64 = 1.0 - std::f64::consts::FRAC_1_SQRT_2;
const KELVIN: f64 = 273.15;

/// A value in time: (time, value), linear between, constant beyond.
pub type Signal = Vec<(f64, f64)>;
pub fn at(s: &Signal, t: f64) -> f64 {
    let k = s.partition_point(|p| p.0 <= t);
    if k == 0 { return s[0].1; }
    if k == s.len() { return s[k - 1].1; }
    let ((a, u), (b, v)) = (s[k - 1], s[k]);
    u + (v - u) * (t - a) / (b - a)
}

/// The exchange with the surroundings at a node: the value there u[i] + s·u[j]; the area, the coefficient, ε·σ, the signal of the surroundings.
#[derive(Clone)]
pub struct Face { pub i: u32, pub j: u32, pub s: f64, pub a: f64, pub h: f64, pub e: f64, pub sig: u32 }
/// The conditions: the held unknowns (with a signal), the inflows (the unknown, a factor, a signal), the exchange.
#[derive(Clone, Default)]
pub struct Cond { pub fix: Vec<(u32, u32)>, pub flux: Vec<(u32, f64, u32)>, pub face: Vec<Face>, pub sig: Vec<Signal> }

/// tets – the unknowns, kx ky kz, c; shells – the mean values and the half differences (NONE – no such unknown), the thickness, kx ky kz, c; bars – the unknowns, kA, cA.
pub struct Scalar {
    pub n: usize, x: Vec<V3>, tets: Vec<[u32; 10]>, tp: Vec<[f64; 4]>, shells: Vec<[u32; 8]>, sp: Vec<[f64; 5]>, bars: Vec<[u32; 2]>, bp: Vec<[f64; 2]>,
    ptr: Vec<usize>, idx: Vec<usize>, tpos: Vec<[u32; 55]>, spos: Vec<[u32; 36]>, bpos: Vec<[u32; 3]>, llt: Option<Llt>,
}

fn sub(a: V3, b: V3) -> V3 { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] }
fn cross(a: V3, b: V3) -> V3 { [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]] }
fn dot(a: V3, b: V3) -> f64 { a[0] * b[0] + a[1] * b[1] + a[2] * b[2] }

/// A point of a plate: the functions of the nodes, their gradients (global, in the plane), the weight.
struct Sq { n: [f64; 4], g: [V3; 4], w: f64 }
fn shell_points(x: &[V3; 4], k: usize) -> Vec<Sq> {
    let one = |n: [f64; 4], d: [[f64; 2]; 4], w: f64| {
        let (mut a, mut b) = ([0.0; 3], [0.0; 3]);
        for i in 0..k { for c in 0..3 { a[c] += d[i][0] * x[i][c]; b[c] += d[i][1] * x[i][c]; } }
        let m = cross(a, b);
        let j = dot(m, m).sqrt();
        let (p, q) = (cross(b, m), cross(m, a));                   // (the reciprocal base · j²)
        let g = std::array::from_fn(|i| std::array::from_fn(|c| (d[i][0] * p[c] + d[i][1] * q[c]) / (j * j)));
        Sq { n, g, w: w * j }
    };
    if k == 3 {
        let d = [[-1.0, -1.0], [1.0, 0.0], [0.0, 1.0], [0.0, 0.0]];
        return [[2.0 / 3.0, 1.0 / 6.0, 1.0 / 6.0], [1.0 / 6.0, 2.0 / 3.0, 1.0 / 6.0], [1.0 / 6.0, 1.0 / 6.0, 2.0 / 3.0]].iter().map(|l| one([l[0], l[1], l[2], 0.0], d, 1.0 / 6.0)).collect();
    }
    let p = 1.0 / 3f64.sqrt();
    let (sx, sy) = ([-1.0, 1.0, 1.0, -1.0], [-1.0, -1.0, 1.0, 1.0]);
    (0..4).map(|q| {
        let (r, s) = (p * sx[q], p * sy[q]);
        one(std::array::from_fn(|i| 0.25 * (1.0 + r * sx[i]) * (1.0 + s * sy[i])),
            std::array::from_fn(|i| [0.25 * sx[i] * (1.0 + s * sy[i]), 0.25 * sy[i] * (1.0 + r * sx[i])]), 1.0)
    }).collect()
}

impl Scalar {
    #[allow(clippy::too_many_arguments)]
    pub fn new(x: Vec<V3>, tets: Vec<[u32; 10]>, tp: Vec<[f64; 4]>, shells: Vec<[u32; 8]>, sp: Vec<[f64; 5]>, bars: Vec<[u32; 2]>, bp: Vec<[f64; 2]>) -> Result<Scalar, String> {
        let n = x.len();
        if tets.len() != tp.len() || shells.len() != sp.len() || bars.len() != bp.len()
            || tets.iter().flatten().chain(bars.iter().flatten()).chain(shells.iter().flatten().filter(|&&i| i != NONE)).any(|&i| i as usize >= n) {
            return Err("błędny opis pola".into());
        }
        let mut near: Vec<Vec<u32>> = vec![Vec::new(); n];         // (the lower triangle: the column → rows)
        let mut link = |v: &[u32]| for &a in v { for &b in v { if a != NONE && b != NONE && b >= a { near[a as usize].push(b); } } };
        for t in &tets { link(t); }
        for s in &shells { link(&s[..4]); link(&s[4..]); }
        for b in &bars { link(b); }
        near.par_iter_mut().enumerate().for_each(|(i, v)| { v.push(i as u32); v.sort_unstable(); v.dedup(); });
        let mut ptr = vec![0; n + 1];
        for i in 0..n { ptr[i + 1] = ptr[i] + near[i].len(); }
        let idx: Vec<usize> = near.iter().flatten().map(|&i| i as usize).collect();
        let pos = |a: u32, b: u32| -> u32 {
            if a == NONE || b == NONE { return NONE; }
            let (c, r) = (a.min(b) as usize, a.max(b) as usize);
            (ptr[c] + idx[ptr[c]..ptr[c + 1]].partition_point(|&v| v < r)) as u32
        };
        let tpos = tets.par_iter().map(|t| { let mut o = [0; 55]; let mut k = 0; for a in 0..10 { for b in 0..=a { o[k] = pos(t[a], t[b]); k += 1; } } o }).collect();
        let spos = shells.par_iter().map(|s| {
            // (the mean values: 10 pairs, the half differences: 10 pairs)
            let mut o = [NONE; 36]; let mut k = 0;
            for f in [0, 4] { for a in 0..4 { for b in 0..=a { o[k] = pos(s[f + a], s[f + b]); k += 1; } } }
            o
        }).collect();
        let bpos = bars.iter().map(|b| [pos(b[0], b[0]), pos(b[1], b[0]), pos(b[1], b[1])]).collect();
        Ok(Scalar { n, x, tets, tp, shells, sp, bars, bp, ptr, idx, tpos, spos, bpos, llt: None })
    }

    fn sx(&self, s: &[u32; 8]) -> ([V3; 4], usize) {
        let k = if s[3] == NONE { 3 } else { 4 };
        (std::array::from_fn(|i| if i < k { self.x[s[i] as usize] } else { [0.0; 3] }), k)
    }
    fn tx(&self, t: &[u32; 10]) -> [V3; 10] { t.map(|i| self.x[i as usize]) }

    /// The matrix of the conductivity; kr – the heads, for water: less conductivity above the free surface.
    fn stiff(&self, kr: Option<&[f64]>) -> Vec<f64> {
        let mut v = vec![0.0; self.idx.len()];
        let te: Vec<[f64; 55]> = self.tets.par_iter().zip(&self.tp).map(|(t, p)| {
            let mut o = [0.0; 55];
            if p[0] == 0.0 { return o; }
            let x = self.tx(t);
            let w = kr.map_or(0.0, |_| band(&x));
            for (q, dn) in tab().gp.iter().enumerate() {
                let (g, d) = tet_grad(&x, dn);
                let r = kr.map_or(1.0, |u| left((0..10).map(|n| tab().n[q][n] * (u[t[n] as usize] - x[n][2])).sum(), w));
                let mut k = 0;
                for a in 0..10 { for b in 0..=a { o[k] += r * d.abs() / 24.0 * (0..3).map(|c| p[c] * g[a][c] * g[b][c]).sum::<f64>(); k += 1; } }
            }
            o
        }).collect();
        for (o, p) in te.iter().zip(&self.tpos) { for k in 0..55 { v[p[k] as usize] += o[k]; } }
        let se: Vec<[f64; 36]> = self.shells.par_iter().zip(&self.sp).map(|(s, p)| {
            let mut o = [0.0; 36];
            if p[1] == 0.0 { return o; }
            let (x, m) = self.sx(s);
            let w = kr.map_or(0.0, |_| band(&x[..m]));
            // the conductivity across the plate
            let nrm = cross(sub(x[1], x[0]), sub(x[2], x[0]));
            let l2 = dot(nrm, nrm);
            let kn = (0..3).map(|c| p[1 + c] * nrm[c] * nrm[c]).sum::<f64>() / l2;
            for q in shell_points(&x, m) {
                let r = kr.map_or(1.0, |u| left((0..m).map(|n| q.n[n] * (u[s[n] as usize] - x[n][2])).sum(), w));
                let mut k = 0;
                for a in 0..4 { for b in 0..=a {
                    let c = q.w * p[0] * r * (0..3).map(|c| p[1 + c] * q.g[a][c] * q.g[b][c]).sum::<f64>();
                    o[k] += c;
                    o[k + 10] += c / 3.0 + q.w * 4.0 * kn / p[0] * q.n[a] * q.n[b];
                    k += 1;
                } }
            }
            o
        }).collect();
        for (o, p) in se.iter().zip(&self.spos) { for k in 0..20 { if p[k] != NONE { v[p[k] as usize] += o[k]; } } }
        for ((b, p), q) in self.bars.iter().zip(&self.bp).zip(&self.bpos) {
            let d = sub(self.x[b[1] as usize], self.x[b[0] as usize]);
            let k = p[0] / dot(d, d).sqrt();
            v[q[0] as usize] += k; v[q[1] as usize] -= k; v[q[2] as usize] += k;
        }
        v
    }
    /// The matrix of the capacity.
    fn mass(&self) -> Vec<f64> {
        let mut v = vec![0.0; self.idx.len()];
        let te: Vec<_> = self.tets.par_iter().zip(&self.tp).map(|(t, p)| tet_mass(&self.tx(t), p[3])).collect();
        for (o, p) in te.iter().zip(&self.tpos) { let mut k = 0; for a in 0..10 { for b in 0..=a { v[p[k] as usize] += o[a][b]; k += 1; } } }
        for ((s, p), q) in self.shells.iter().zip(&self.sp).zip(&self.spos) {
            let (x, m) = self.sx(s);
            for g in shell_points(&x, m) {
                let mut k = 0;
                for a in 0..4 { for b in 0..=a {
                    let c = g.w * p[0] * p[4] * g.n[a] * g.n[b];
                    if q[k] != NONE { v[q[k] as usize] += c; }
                    if q[k + 10] != NONE { v[q[k + 10] as usize] += c / 3.0; }
                    k += 1;
                } }
            }
        }
        for ((b, p), q) in self.bars.iter().zip(&self.bp).zip(&self.bpos) {
            let d = sub(self.x[b[1] as usize], self.x[b[0] as usize]);
            let c = p[1] * dot(d, d).sqrt() / 6.0;
            v[q[0] as usize] += 2.0 * c; v[q[1] as usize] += c; v[q[2] as usize] += 2.0 * c;
        }
        v
    }
    /// The integrals of the functions of the nodes: per solid ×10, per plate ×4 (· the thickness), per bar ×2 (the length halved).
    pub fn volumes(&self) -> (Vec<[f64; 10]>, Vec<[f64; 4]>, Vec<[f64; 2]>) {
        (self.tets.par_iter().map(|t| { let x = self.tx(t); let mut o = [0.0; 10]; for q in 0..4 { let d = tet_grad(&x, &tab().gp[q]).1.abs() / 24.0; for n in 0..10 { o[n] += d * tab().n[q][n]; } } o }).collect(),
         self.shells.iter().zip(&self.sp).map(|(s, p)| { let (x, m) = self.sx(s); let mut o = [0.0; 4]; for q in shell_points(&x, m) { for n in 0..4 { o[n] += q.w * p[0] * q.n[n]; } } o }).collect(),
         self.bars.iter().map(|b| { let d = sub(self.x[b[1] as usize], self.x[b[0] as usize]); [0.5 * dot(d, d).sqrt(); 2] }).collect())
    }

    fn mul(&self, a: &[f64], x: &[f64]) -> Vec<f64> {
        let mut y = vec![0.0; self.n];
        for j in 0..self.n {
            let mut t = 0.0;
            for q in self.ptr[j]..self.ptr[j + 1] { let i = self.idx[q]; if i == j { t += a[q] * x[j]; } else { y[i] += a[q] * x[j]; t += a[q] * x[i]; } }
            y[j] += t;
        }
        y
    }
    /// The factorisation with the held unknowns left out.
    fn factor(&mut self, mut a: Vec<f64>, held: &[bool]) -> Result<(), String> {
        let big = (0..self.n).map(|j| a[self.ptr[j]]).fold(0.0, f64::max);
        if big <= 0.0 { return Err("w modelu nic nie przewodzi".into()); }
        for j in 0..self.n {
            for q in self.ptr[j]..self.ptr[j + 1] { if held[j] || held[self.idx[q]] { a[q] = 0.0; } }
            let d = &mut a[self.ptr[j]];
            if held[j] || *d <= 1e-14 * big { *d += big; }
        }
        if self.llt.is_none() {
            let mut adj: Vec<Vec<u32>> = vec![Vec::new(); self.n];
            for j in 0..self.n { for q in self.ptr[j] + 1..self.ptr[j + 1] { let i = self.idx[q]; adj[j].push(i as u32); adj[i].push(j as u32); } }
            let mut ptr = vec![0];
            for v in &mut adj { v.sort_unstable(); ptr.push(ptr[ptr.len() - 1] + v.len()); }
            let g = Graph { ptr, adj: adj.concat(), w: vec![1; self.n], x: self.x.clone() };
            self.llt = Some(Llt::new(self.n, &self.ptr, &self.idx, &g, &(0..self.n as u32).collect::<Vec<_>>())?);
        }
        if self.llt.as_mut().unwrap().factor(&a)? { Ok(()) } else { Err("układ równań pola jest osobliwy".into()) }
    }

    /// The inflow at the time t and the state u: the vector, its derivative (− the exchange).
    fn inflow(&self, c: &Cond, t: f64, u: &[f64]) -> Vec<f64> {
        let mut q = vec![0.0; self.n];
        for &(i, w, s) in &c.flux { q[i as usize] += w * at(&c.sig[s as usize], t); }
        for f in &c.face {
            let v = f.a * f.out(u, at(&c.sig[f.sig as usize], t)).0;
            q[f.i as usize] -= v;
            if f.j != NONE { q[f.j as usize] -= f.s * v; }
        }
        q
    }
    fn add_face(&self, a: &mut [f64], c: &Cond, t: f64, u: &[f64], w: f64) {
        for f in &c.face {
            let k = w * f.a * f.out(u, at(&c.sig[f.sig as usize], t)).1;
            a[self.ptr[f.i as usize]] += k;
            // (the coupling of the mean value and the half difference is left to the iterations)
            if f.j != NONE { a[self.ptr[f.j as usize]] += k; }
        }
    }

    /// The balance: M/(γ dt) (u − was) + K u = q(t, u) (m – 1/(γ dt), 0 – steady); u – the first guess, then the solution.
    #[allow(clippy::too_many_arguments)]
    fn balance(&mut self, k: &[f64], ms: &[f64], m: f64, was: &[f64], c: &Cond, t: f64, u: &mut Vec<f64>, held: &[bool], key: &mut f64) -> Result<usize, String> {
        for &(i, s) in &c.fix { u[i as usize] = at(&c.sig[s as usize], t); }
        let hot = c.face.iter().any(|f| f.e > 0.0);
        let span = |u: &[f64]| { let (a, b) = u.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |p, &v| (p.0.min(v), p.1.max(v))); (b - a).max(1e-3) };
        let mut last = f64::INFINITY;
        let mut fresh = false;
        // conjugate gradients with the last factorisation – for the coupling of both faces and a changed matrix
        for it in 0..60 {
            let mut r = self.inflow(c, t, u);
            for (a, b) in r.iter_mut().zip(self.mul(k, u)) { *a -= b; }
            if m > 0.0 { let d: Vec<f64> = u.iter().zip(was).map(|(a, b)| m * (a - b)).collect(); for (a, b) in r.iter_mut().zip(self.mul(ms, &d)) { *a -= b; } }
            for (i, h) in held.iter().enumerate() { if *h { r[i] = 0.0; } }
            if *key != m || !fresh && hot && it > 0 && last > 1e-4 * span(u) {
                let mut a: Vec<f64> = k.iter().zip(ms).map(|(k, v)| k + m * v).collect();
                self.add_face(&mut a, c, t, u, 1.0);
                self.factor(a, held)?;
                *key = m;
                fresh = true;
            }
            // the linear system of this step
            let kd: Vec<(u32, u32, f64, f64)> = c.face.iter().map(|f| (f.i, f.j, f.s, f.a * f.out(u, at(&c.sig[f.sig as usize], t)).1)).collect();
            let am = |p: &[f64]| -> Vec<f64> {
                let mut y = self.mul(k, p);
                if m > 0.0 { for (a, b) in y.iter_mut().zip(self.mul(ms, p)) { *a += m * b; } }
                for &(i, j, s, g) in &kd {
                    let v = g * (p[i as usize] + if j != NONE { s * p[j as usize] } else { 0.0 });
                    y[i as usize] += v;
                    if j != NONE { y[j as usize] += s * v; }
                }
                for (i, h) in held.iter().enumerate() { if *h { y[i] = 0.0; } }
                y
            };
            let llt = self.llt.as_ref().unwrap();
            let dt = |a: &[f64], b: &[f64]| a.iter().zip(b).map(|(a, b)| a * b).sum::<f64>();
            let mut d = vec![0.0; self.n];
            let mut z = r.clone();
            llt.solve(&mut z, 1);
            let mut p = z.clone();
            let mut rz = dt(&r, &z);
            let rz0 = rz;
            let mut done = rz0 <= 0.0;
            for _ in 0..200 {
                if done { break; }
                let y = am(&p);
                let al = rz / dt(&p, &y);
                if !al.is_finite() { return Err("układ równań pola nie ma rozwiązania".into()); }
                for i in 0..self.n { d[i] += al * p[i]; r[i] -= al * y[i]; }
                z.copy_from_slice(&r);
                llt.solve(&mut z, 1);
                let q = dt(&r, &z);
                if q <= 1e-22 * rz0 { done = true; break; }
                let b = q / rz;
                rz = q;
                for i in 0..self.n { p[i] = z[i] + b * p[i]; }
            }
            if !done { *key = f64::NAN; if fresh { return Err("rozwiązanie pola nie zbiega się".into()); } continue; }
            last = d.iter().fold(0.0, |a: f64, v| a.max(v.abs()));
            for i in 0..self.n { u[i] += d[i]; }
            if !last.is_finite() { return Err("rozwiązanie pola nie zbiega się".into()); }
            if !hot || last <= 1e-9 * span(u) { return Ok(it + 1); }
        }
        Err("rozwiązanie pola z promieniowaniem nie zbiega się".into())
    }

    /// Heat: steady (times empty) or in time from u0 – at the times; sub – the steps between them (the first interval – 4 times as many). Per time: the field; the flow – (through the
    /// held places, the exchange, the given inflows [the unit of kA·u/L], the heat stored since the start; that at every held unknown).
    #[allow(clippy::type_complexity)]
    pub fn heat(&mut self, c: &Cond, u0: &[f64], times: &[f64], sub: usize, report: &mut dyn FnMut(f64) -> Result<(), String>) -> Result<(Vec<Vec<f64>>, Vec<([f64; 4], Vec<f64>)>), String> {
        let mut held = vec![false; self.n];
        for f in &c.fix { held[f.0 as usize] = true; }
        let k = self.stiff(None);
        let ms = if times.is_empty() { Vec::new() } else { self.mass() };
        let ms = if ms.is_empty() { vec![0.0; k.len()] } else { ms };
        let mut u = u0.to_vec();
        let mut key = f64::NAN;
        let flows = |s: &Scalar, u: &[f64], du: Option<&[f64]>, t: f64, first: &[f64]| -> ([f64; 4], Vec<f64>) {
            let mut r = s.mul(&k, u);                       // what must come in at the held places
            if let Some(d) = du { for (a, b) in r.iter_mut().zip(s.mul(&ms, d)) { *a += b; } }
            for (a, b) in r.iter_mut().zip(s.inflow(c, t, u)) { *a -= b; }
            let fx = (0..s.n).filter(|&i| held[i]).map(|i| r[i]).sum();
            let ex = c.face.iter().map(|f| -f.a * f.out(u, at(&c.sig[f.sig as usize], t)).0).sum();
            let gi = c.flux.iter().map(|&(_, w, g)| w * at(&c.sig[g as usize], t)).sum();
            let d: Vec<f64> = u.iter().zip(first).map(|(a, b)| a - b).collect();
            ([fx, ex, gi, if times.is_empty() { 0.0 } else { s.mul(&ms, &d).iter().zip(&s.ones()).map(|(a, b)| a * b).sum() }], c.fix.iter().map(|&(i, _)| r[i as usize]).collect())
        };
        if times.is_empty() {
            self.balance(&k, &ms, 0.0, &u.clone(), c, 0.0, &mut u, &held, &mut key)?;
            let f = flows(self, &u, None, 0.0, &u);
            return Ok((vec![u], vec![f]));
        }
        let first = u.clone();
        let (mut out, mut fl) = (Vec::new(), Vec::new());
        let mut t = 0.0;
        for (n, &to) in times.iter().enumerate() {
            let m = if n == 0 { 4 * sub } else { sub };
            let dt = (to - t) / m as f64;
            let mut rate = vec![0.0; self.n];
            for s in 0..m {
                report((t + s as f64 * dt) / times[times.len() - 1])?;
                let t0 = t + s as f64 * dt;
                let g = 1.0 / (G * dt);
                let y0 = u.clone();
                self.balance(&k, &ms, g, &y0, c, t0 + G * dt, &mut u, &held, &mut key)?;
                // the second stage: M Y₂ = M y₀ + dt ((1 − γ) F₁ + γ F₂), F₁ = M (Y₁ − y₀) / (γ dt)
                let b: Vec<f64> = u.iter().zip(&y0).map(|(a, y)| y + (1.0 - G) / G * (a - y)).collect();
                self.balance(&k, &ms, g, &b, c, t0 + dt, &mut u, &held, &mut key)?;
                rate = u.iter().zip(&b).map(|(a, y)| g * (a - y)).collect();
            }
            t = to;
            fl.push(flows(self, &u, Some(&rate), t, &first));
            out.push(u.clone());
        }
        Ok((out, fl))
    }
    /// 1 for the unknowns that are values at a node, 0 for the half differences.
    fn ones(&self) -> Vec<f64> { let mut o = vec![1.0; self.n]; for s in &self.shells { for &i in &s[4..] { if i != NONE { o[i as usize] = 0.0; } } } o }

    /// Water: the heads fix (unknown, value), the places it can leave by, the inflows. The heads, the inflow per unknown, the iterations, settled.
    #[allow(clippy::type_complexity)]
    pub fn seep(&mut self, fix: &[(u32, f64)], drain: &[u32], flux: &[(u32, f64)], h0: f64, free: bool, report: &mut dyn FnMut(f64) -> Result<(), String>) -> Result<(Vec<f64>, Vec<f64>, usize, bool), String> {
        let n = self.n;
        let mut fixed = vec![false; n];
        let mut u = vec![h0; n];
        for &(i, h) in fix { fixed[i as usize] = true; u[i as usize] = h; }
        let drain: Vec<usize> = drain.iter().map(|&i| i as usize).filter(|&i| !fixed[i]).collect();
        let mut open = vec![false; n];                             // the water leaves here now
        let mut flips = vec![0u8; n];
        let mut q = vec![0.0; n];
        for &(i, v) in flux { q[i as usize] += v; }
        let (lo, hi) = self.x.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |p, x| (p.0.min(x[2]), p.1.max(x[2])));
        let top = u.iter().fold(hi, |a, &v| a.max(v));
        let tol = 1e-6 * (top - lo).max(1e-3);
        let mut w = 1.0;
        let mut last = f64::INFINITY;
        const MOST: usize = 150;
        for it in 0..MOST {
            report(it as f64 / 40.0)?;
            let a = self.stiff(if free && it > 0 { Some(&u) } else { None });
            let held: Vec<bool> = (0..n).map(|i| fixed[i] || open[i]).collect();
            let mut v = vec![0.0; n];
            for i in 0..n { if fixed[i] { v[i] = u[i]; } else if open[i] { v[i] = self.x[i][2]; } }
            let mut r: Vec<f64> = q.iter().zip(self.mul(&a, &v)).map(|(a, b)| a - b).collect();
            for i in 0..n { if held[i] { r[i] = 0.0; } }
            self.factor(a.clone(), &held)?;
            self.llt.as_ref().unwrap().solve(&mut r, 1);
            for i in 0..n { if !held[i] { v[i] = r[i]; } }
            if v.iter().any(|x| !x.is_finite()) { return Err("rozwiązanie filtracji nie zbiega się".into()); }
            let far = v.iter().zip(&u).fold(0.0, |m: f64, (a, b)| m.max((a - b).abs()));
            // what flows in at the held places
            let f: Vec<f64> = self.mul(&a, &v).iter().zip(&q).map(|(a, b)| a - b).collect();
            let big = f.iter().fold(0.0, |m: f64, x| m.max(x.abs())).max(1e-300);
            let mut turned = 0;
            for &i in &drain {
                if flips[i] > 12 { continue; }
                if open[i] && f[i] > 1e-9 * big { open[i] = false; } else if !open[i] && v[i] > self.x[i][2] + tol { open[i] = true; } else { continue; }
                flips[i] += 1;
                turned += 1;
            }
            if far > 0.9 * last && it > 6 { w = f64::max(0.7 * w, 0.15); }
            last = far;
            if turned == 0 && (far <= 20.0 * tol || !free && it > 0) || it + 1 == MOST {
                return Ok((v, f, it + 1, it + 1 < MOST));
            }
            for i in 0..n { u[i] = if held[i] || it == 0 { v[i] } else { u[i] + w * (v[i] - u[i]) }; }
        }
        unreachable!()
    }

    /// The flow −k grad u: of the solids at their nodes (×10×3), of the plates in the middle (along the plate ×3, across it), along the bars (/A);
    /// water – less where the ground is dry.
    pub fn flow(&self, u: &[f64], water: bool) -> (Vec<[f64; 30]>, Vec<[f64; 4]>, Vec<f64>) {
        let t = self.tets.par_iter().zip(&self.tp).map(|(t, p)| {
            let x = self.tx(t);
            let w = if water { band(&x) } else { 0.0 };
            let mut o = [0.0; 30];
            for (n, dn) in tab().node.iter().enumerate() {
                let g = tet_grad(&x, dn).0;
                let r = if water { left(u[t[n] as usize] - x[n][2], w) } else { 1.0 };
                for c in 0..3 { o[3 * n + c] = -r * p[c] * (0..10).map(|a| g[a][c] * u[t[a] as usize]).sum::<f64>(); }
            }
            o
        }).collect();
        let s = self.shells.iter().zip(&self.sp).map(|(s, p)| {
            let (x, m) = self.sx(s);
            let mut o = [0.0; 4];
            let pts = shell_points(&x, m);
            let mid = (0..m).map(|n| u[s[n] as usize] - x[n][2]).sum::<f64>() / m as f64;
            let r = if water { left(mid, band(&x[..m])) } else { 1.0 };
            for q in &pts { for c in 0..3 { o[c] -= r * p[1 + c] * (0..m).map(|a| q.g[a][c] * u[s[a] as usize]).sum::<f64>() / pts.len() as f64; } }
            if s[4] != NONE {
                let nrm = cross(sub(x[1], x[0]), sub(x[2], x[0]));
                let kn = (0..3).map(|c| p[1 + c] * nrm[c] * nrm[c]).sum::<f64>() / dot(nrm, nrm);
                o[3] = -kn * 2.0 / p[0] * (0..m).map(|a| u[s[4 + a] as usize]).sum::<f64>() / m as f64;
            }
            o
        }).collect();
        let b = self.bars.iter().zip(&self.bp).map(|(b, p)| {
            let d = sub(self.x[b[1] as usize], self.x[b[0] as usize]);
            -p[0] * (u[b[1] as usize] - u[b[0] as usize]) / dot(d, d).sqrt()
        }).collect();
        (t, s, b)
    }
}

impl Face {
    /// The flow out per 1 m² and its derivative.
    fn out(&self, u: &[f64], amb: f64) -> (f64, f64) {
        let v = u[self.i as usize] + if self.j != NONE { self.s * u[self.j as usize] } else { 0.0 };
        if self.e == 0.0 { return (self.h * (v - amb), self.h); }
        let (a, b) = ((v + KELVIN).max(0.0), (amb + KELVIN).max(0.0));
        (self.h * (v - amb) + self.e * (a.powi(4) - b.powi(4)), self.h + 4.0 * self.e * a.powi(3))
    }
}

/// The height over which the conductivity falls above the free surface: half of that of the element.
fn band(x: &[V3]) -> f64 {
    let (a, b) = x.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |p, v| (p.0.min(v[2]), p.1.max(v[2])));
    0.5 * (b - a).max(1e-6)
}
/// The part of the conductivity left at the pressure head p.
fn left(p: f64, w: f64) -> f64 { (1.0 + (1.0 - KMIN) * p / w).clamp(KMIN, 1.0) }
