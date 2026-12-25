//! Elements with an own internal force and tangent (sim.rs): bars and shells that yield and – with large displacements – every bar and shell.
//!
//! Large displacements: the corotational way – the axes of an element follow it, in them the displacements and the rotations of its nodes stay small
//! and the usual element works. The rotation of a node is a rotation vector θ, R = exp θ; the forces come from the virtual work of the local ones
//! (`pull`), so they are the gradient of the energy over (u, θ) and the tangent is symmetric. The part of the tangent from the turning
//! axes – `pull` computed with dual numbers. The strains are small.
//!
//! Bars that yield: fibres of the section at 5 points of Gauss–Lobatto along the bar, uniaxial stresses, sections staying plane; the forces along the bar
//! follow from the balance with its loads (a force-based element – Spacone, Filippou, Taucer 1996), so a plastic hinge
//! forms where the moment is the largest, also at an end. The shear and the torsion stay elastic.
//!
//! Shells that yield: layers across the thickness in plane stress, von Mises with linear hardening (de Souza Neto, Perić, Owen 2008, ch. 9) at the
//! points of integration of the element; the shear across the thickness stays elastic. The weights of the layers give exactly the elastic
//! bending stiffness and the plastic moment of the section.

use crate::elem::*;
use crate::fem::*;
use crate::geom::V3;
use std::ops::{Add, Mul, Neg, Sub};

// ------------------------------------------------------------------------------------------------ dual numbers

pub trait Num: Copy + Add<Output = Self> + Sub<Output = Self> + Mul<Output = Self> + Neg<Output = Self> {
    fn c(v: f64) -> Self;
    fn v(self) -> f64;
    /// A function of the number: its value f, its derivative d.
    fn fun(self, f: f64, d: f64) -> Self;
    fn times(self, s: f64) -> Self;
    fn sqrt(self) -> Self { let r = self.v().max(1e-300).sqrt(); self.fun(r, 0.5 / r) }
    fn inv(self) -> Self { let r = 1.0 / self.v(); self.fun(r, -r * r) }
}
impl Num for f64 {
    fn c(v: f64) -> f64 { v }
    fn v(self) -> f64 { self }
    fn fun(self, f: f64, _: f64) -> f64 { f }
    fn times(self, s: f64) -> f64 { self * s }
}
#[derive(Clone, Copy)]
struct Du<const N: usize> { v: f64, d: [f64; N] }
impl<const N: usize> Add for Du<N> { type Output = Self; fn add(mut self, o: Self) -> Self { self.v += o.v; for i in 0..N { self.d[i] += o.d[i]; } self } }
impl<const N: usize> Sub for Du<N> { type Output = Self; fn sub(mut self, o: Self) -> Self { self.v -= o.v; for i in 0..N { self.d[i] -= o.d[i]; } self } }
impl<const N: usize> Neg for Du<N> { type Output = Self; fn neg(self) -> Self { self.times(-1.0) } }
impl<const N: usize> Mul for Du<N> {
    type Output = Self;
    fn mul(mut self, o: Self) -> Self { for i in 0..N { self.d[i] = self.d[i] * o.v + self.v * o.d[i]; } self.v *= o.v; self }
}
impl<const N: usize> Num for Du<N> {
    fn c(v: f64) -> Self { Du { v, d: [0.0; N] } }
    fn v(self) -> f64 { self.v }
    fn fun(mut self, f: f64, d: f64) -> Self { for x in self.d.iter_mut() { *x *= d; } self.v = f; self }
    fn times(mut self, s: f64) -> Self { for x in self.d.iter_mut() { *x *= s; } self.v *= s; self }
}
fn seeds<const N: usize>(u: &[f64; N]) -> [Du<N>; N] { std::array::from_fn(|i| { let mut d = [0.0; N]; d[i] = 1.0; Du { v: u[i], d } }) }

type W<T> = [T; 3];
fn lift<T: Num>(a: &V3) -> W<T> { a.map(T::c) }
fn add<T: Num>(a: W<T>, b: W<T>) -> W<T> { [a[0] + b[0], a[1] + b[1], a[2] + b[2]] }
fn sub<T: Num>(a: W<T>, b: W<T>) -> W<T> { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] }
fn mulv<T: Num>(a: W<T>, s: T) -> W<T> { [a[0] * s, a[1] * s, a[2] * s] }
fn mulc<T: Num>(a: W<T>, s: f64) -> W<T> { a.map(|v| v.times(s)) }
fn dot<T: Num>(a: W<T>, b: W<T>) -> T { a[0] * b[0] + a[1] * b[1] + a[2] * b[2] }
fn cross<T: Num>(a: W<T>, b: W<T>) -> W<T> { [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]] }
fn unit<T: Num>(a: W<T>) -> (W<T>, T) { let l = dot(a, a).sqrt(); (mulv(a, l.inv()), l) }
/// E · v, E – rows; Eᵀ · v.
fn into<T: Num>(e: &[W<T>; 3], v: W<T>) -> W<T> { [dot(e[0], v), dot(e[1], v), dot(e[2], v)] }
fn out_of<T: Num>(e: &[W<T>; 3], v: W<T>) -> W<T> { add(add(mulv(e[0], v[0]), mulv(e[1], v[1])), mulv(e[2], v[2])) }

// ------------------------------------------------------------------------------------------------ finite rotations

/// sin θ/θ, (1 − cos θ)/θ², (θ − sin θ)/θ³ of t = θ².
fn abc<T: Num>(t: T) -> [T; 3] {
    let x = t.v();
    let (v, d) = if x < 0.01 {
        ([1.0 - x / 6.0 + x * x / 120.0 - x * x * x / 5040.0, 0.5 - x / 24.0 + x * x / 720.0 - x * x * x / 40320.0, 1.0 / 6.0 - x / 120.0 + x * x / 5040.0 - x * x * x / 362880.0],
         [-1.0 / 6.0 + x / 60.0 - x * x / 1680.0, -1.0 / 24.0 + x / 360.0 - x * x / 13440.0, -1.0 / 120.0 + x / 2520.0 - x * x / 120960.0])
    } else {
        let q = x.sqrt();
        let (a, b) = (q.sin() / q, (1.0 - q.cos()) / x);
        let c = (1.0 - a) / x;
        let da = (q.cos() - a) / (2.0 * x);
        ([a, b, c], [da, (0.5 * a - b) / x, (-da - c) / x])
    };
    std::array::from_fn(|i| t.fun(v[i], d[i]))
}
/// (1 − θ/2 · cot θ/2)/θ² of t = θ².
fn eta<T: Num>(t: T) -> T {
    let x = t.v();
    if x < 0.01 { return t.fun(1.0 / 12.0 + x / 720.0 + x * x / 30240.0 + x * x * x / 1209600.0, 1.0 / 720.0 + x / 15120.0 + x * x / 403200.0); }
    let h = 0.5 * x.sqrt();
    let c = h.cos() / h.sin();
    let v = (1.0 - h * c) / x;
    t.fun(v, (-(c - h / h.sin().powi(2)) / (8.0 * h) - v) / x)
}
/// exp(θ) as a matrix (rows).
fn exp<T: Num>(th: W<T>) -> [W<T>; 3] {
    let [a, b, _] = abc(dot(th, th));
    let mut r: [W<T>; 3] = std::array::from_fn(|i| std::array::from_fn(|j| b * th[i] * th[j]));
    let c = T::c(1.0) - b * dot(th, th);
    for i in 0..3 { r[i][i] = r[i][i] + c; }
    let s = mulv(th, a);
    r[0][1] = r[0][1] - s[2]; r[1][0] = r[1][0] + s[2];
    r[0][2] = r[0][2] + s[1]; r[2][0] = r[2][0] - s[1];
    r[1][2] = r[1][2] - s[0]; r[2][1] = r[2][1] + s[0];
    r
}
/// The spatial moment m as the force conjugate to the rotation vector: Tᵀ(θ) m, δω = T δθ.
fn conj<T: Num>(th: W<T>, m: W<T>) -> W<T> {
    let [_, b, c] = abc(dot(th, th));
    let x = cross(th, m);
    add(sub(m, mulv(x, b)), mulv(cross(th, x), c))
}
/// T⁻ᵀ(θ) m.
fn conj_inv<T: Num>(th: W<T>, m: W<T>) -> W<T> {
    let x = cross(th, m);
    add(add(m, mulc(x, 0.5)), mulv(cross(th, x), eta(dot(th, th))))
}
/// The rotation vector of E R E0ᵀ (the rotation of a node against the axes of the element).
fn rel_rot<T: Num>(e: &[W<T>; 3], r: &[W<T>; 3], e0: &Sq<3>) -> W<T> {
    // R E0ᵀ – the columns: the axes of the node
    let ax: [W<T>; 3] = std::array::from_fn(|j| { let v = lift::<T>(&e0[j]); [dot(r[0], v), dot(r[1], v), dot(r[2], v)] });
    let q = |i: usize, j: usize| dot(e[i], ax[j]);
    let w4 = (q(0, 0) + q(1, 1) + q(2, 2) + T::c(1.0)).fun_max(1e-8).sqrt().times(2.0);     // 4 w
    let s = mulv([q(2, 1) - q(1, 2), q(0, 2) - q(2, 0), q(1, 0) - q(0, 1)], w4.inv());
    let p = dot(s, s);
    let x = p.v().min(1.0 - 1e-9);
    let (v, d) = if x < 1e-4 { (2.0 + x / 3.0 + 0.15 * x * x, 1.0 / 3.0 + 0.3 * x) } else {
        let r = x.sqrt();
        let v = 2.0 * r.asin() / r;
        (v, 1.0 / (x * (1.0 - x).sqrt()) - v / (2.0 * x))
    };
    mulv(s, p.fun(v, d))
}
trait Floor: Num { fn fun_max(self, m: f64) -> Self { if self.v() < m { Self::c(m) } else { self } } }
impl<T: Num> Floor for T {}

/// The moment m of a load that keeps its direction as the force conjugate to the rotation vector θ, its derivative over θ (symmetric part).
pub fn moment(th: V3, m: V3) -> (V3, Sq<3>) {
    let d = conj(seeds(&th), lift(&m));
    (d.map(|v| v.v), std::array::from_fn(|i| std::array::from_fn(|j| 0.5 * (d[i].d[j] + d[j].d[i]))))
}

// ------------------------------------------------------------------------------------------------ the axes of the elements

/// A shell: its local axes (as in ShellG: the normal, in the plane the turn nearest to the first shape), the corners from the centre, the edges
/// the normal comes from, the length of their product.
struct Plane<T> { e: [W<T>; 3], r: [W<T>; 4], a: W<T>, b: W<T>, l: T }
fn plane_of<T: Num>(g: &ShellG, x: &[W<T>; 4]) -> Plane<T> {
    let k = g.k;
    let mut c = lift::<T>(&[0.0; 3]);
    for p in &x[..k] { c = add(c, *p); }
    let c = mulc(c, 1.0 / k as f64);
    let mut r = [lift::<T>(&[0.0; 3]); 4];
    for i in 0..k { r[i] = sub(x[i], c); }
    let (a, b) = if k == 3 { (sub(x[1], x[0]), sub(x[2], x[0])) } else { (sub(x[2], x[0]), sub(x[3], x[1])) };
    let (n, l) = unit(cross(a, b));
    let t1 = unit(sub(a, mulv(n, dot(a, n)))).0;
    let t2 = cross(n, t1);
    let (mut cc, mut ss) = (T::c(0.0), T::c(0.0));
    for i in 0..k {
        let (p, q) = (dot(t1, r[i]), dot(t2, r[i]));
        cc = cc + p.times(g.x[i]) + q.times(g.y[i]);
        ss = ss + q.times(g.x[i]) - p.times(g.y[i]);
    }
    let h = (cc * cc + ss * ss).sqrt().inv();
    let e1 = add(mulv(t1, cc * h), mulv(t2, ss * h));
    Plane { e: [e1, cross(n, e1), n], r, a, b, l }
}

/// The global forces (6 per corner, over u and θ) of the local ones f at the displacements u; z – the corners out of the plane at the start.
fn shell_pull<T: Num>(g: &ShellG, x0: &[V3; 4], u: &[T; 24], f: &[f64; 24]) -> [T; 24] {
    let k = g.k;
    let x: [W<T>; 4] = std::array::from_fn(|i| if i < k { add(lift(&x0[i]), [u[6 * i], u[6 * i + 1], u[6 * i + 2]]) } else { lift(&[0.0; 3]) });
    let p = plane_of(g, &x);
    let e = &p.e;
    let mut n = [lift::<T>(&[0.0; 3]); 4];
    let mut o = [T::c(0.0); 24];
    let (mut mm, mut sum) = (lift::<T>(&[0.0; 3]), lift::<T>(&[0.0; 3]));
    let (mut d, mut zx, mut zy) = (T::c(0.0), T::c(0.0), T::c(0.0));
    for i in 0..k {
        let th = [u[6 * i + 3], u[6 * i + 4], u[6 * i + 5]];
        n[i] = out_of(e, lift(&[f[6 * i], f[6 * i + 1], f[6 * i + 2]]));
        let m = out_of(e, conj_inv(rel_rot(e, &exp(th), &g.r), lift(&[f[6 * i + 3], f[6 * i + 4], f[6 * i + 5]])));
        mm = add(mm, add(cross(p.r[i], n[i]), m));
        sum = add(sum, n[i]);
        let c = conj(th, m);
        o[6 * i + 3..6 * i + 6].copy_from_slice(&c);
        let q = into(e, p.r[i]);
        d = d + q[0].times(g.x[i]) + q[1].times(g.y[i]);
        zx = zx + q[2].times(g.x[i]);
        zy = zy + q[2].times(g.y[i]);
    }
    // the work of the turn of the axes
    let ml = into(e, mm);
    let w = ml[2] * d.inv();
    let mp = add(mulv(e[0], ml[0] + w * zx), mulv(e[1], ml[1] + w * zy));
    let t = mulv(cross(mp, e[2]), p.l.inv());
    let (ga, gb) = (cross(p.b, t), cross(t, p.a));
    let sum = mulc(sum, 1.0 / k as f64);
    for i in 0..k {
        let mut q = sub(n[i], sum);
        q = sub(q, mulv(sub(mulc(e[1], g.x[i]), mulc(e[0], g.y[i])), w));
        let s = if k == 3 { [(-1.0, -1.0), (1.0, 0.0), (0.0, 1.0)][i] } else { [(-1.0, 0.0), (0.0, -1.0), (1.0, 0.0), (0.0, 1.0)][i] };
        q = sub(q, add(mulc(ga, s.0), mulc(gb, s.1)));
        o[6 * i..6 * i + 3].copy_from_slice(&q);
    }
    o
}
/// The local displacements of a shell.
fn shell_local(g: &ShellG, x0: &[V3; 4], u: &[f64; 24]) -> [f64; 24] {
    let k = g.k;
    let x: [V3; 4] = std::array::from_fn(|i| if i < k { std::array::from_fn(|c| x0[i][c] + u[6 * i + c]) } else { [0.0; 3] });
    let (p, p0) = (plane_of(g, &x), plane_of(g, x0));
    let mut o = [0.0; 24];
    for i in 0..k {
        let (q, z) = (into(&p.e, p.r[i]), dot(g.r[2], p0.r[i]));
        o[6 * i] = q[0] - g.x[i];
        o[6 * i + 1] = q[1] - g.y[i];
        o[6 * i + 2] = q[2] - z;
        let t = rel_rot(&p.e, &exp([u[6 * i + 3], u[6 * i + 4], u[6 * i + 5]]), &g.r);
        o[6 * i + 3..6 * i + 6].copy_from_slice(&t);
    }
    o
}

/// A bar: its axes (x – the chord of its axis, y – the mean turn of the ends), the ends of the axis, the turned y and offsets of the ends.
struct Chord<T> { e: [W<T>; 3], l: T, r: [[W<T>; 3]; 2], q: [W<T>; 2], o: [W<T>; 2], y: W<T> }
fn chord_of<T: Num>(b: &Bar, x0: &[V3; 2], u: &[T; 12]) -> Chord<T> {
    let r: [[W<T>; 3]; 2] = std::array::from_fn(|i| exp([u[6 * i + 3], u[6 * i + 4], u[6 * i + 5]]));
    let q: [W<T>; 2] = std::array::from_fn(|i| into(&r[i], lift(&b.r[1])));
    let o: [W<T>; 2] = std::array::from_fn(|i| into(&r[i], lift(&b.off)));
    let p: [W<T>; 2] = std::array::from_fn(|i| add(add(lift(&x0[i]), [u[6 * i], u[6 * i + 1], u[6 * i + 2]]), o[i]));
    let (e1, l) = unit(sub(p[1], p[0]));
    let y = mulc(add(q[0], q[1]), 0.5);
    let e3 = unit(cross(e1, y)).0;
    Chord { e: [e1, cross(e3, e1), e3], l, r, q, o, y }
}
fn bar_pull<T: Num>(b: &Bar, x0: &[V3; 2], u: &[T; 12], f: &[f64; 12]) -> [T; 12] {
    let c = chord_of(b, x0, u);
    let e = &c.e;
    let n: [W<T>; 2] = std::array::from_fn(|i| out_of(e, lift(&[f[6 * i], f[6 * i + 1], f[6 * i + 2]])));
    let m: [W<T>; 2] = std::array::from_fn(|i| out_of(e, conj_inv(rel_rot(e, &c.r[i], &b.r), lift(&[f[6 * i + 3], f[6 * i + 4], f[6 * i + 5]]))));
    let half = mulv(e[0], c.l.times(0.5));
    let mm = into(e, add(add(m[0], m[1]), cross(half, sub(n[1], n[0]))));
    let (q1, q2) = (dot(c.y, e[0]), dot(c.y, e[1]).inv());
    let w = mm[0] * q2;
    let mp = add(mulv(e[1], mm[1] + w * q1), mulv(e[2], mm[2]));
    let t = mulv(cross(mp, e[0]), c.l.inv());
    let mean = mulc(add(n[0], n[1]), 0.5);
    let mut o = [T::c(0.0); 12];
    for i in 0..2 {
        let q = sub(n[i], mean);
        let q = if i == 0 { add(q, t) } else { sub(q, t) };
        let s = add(sub(m[i], mulv(cross(c.q[i], e[2]), w.times(0.5))), cross(c.o[i], q));
        o[6 * i..6 * i + 3].copy_from_slice(&q);
        o[6 * i + 3..6 * i + 6].copy_from_slice(&conj([u[6 * i + 3], u[6 * i + 4], u[6 * i + 5]], s));
    }
    o
}
fn bar_local(b: &Bar, x0: &[V3; 2], u: &[f64; 12]) -> [f64; 12] {
    let c = chord_of(b, x0, u);
    let mut o = [0.0; 12];
    o[6] = 0.5 * (c.l - b.l);
    o[0] = -o[6];
    for i in 0..2 { o[6 * i + 3..6 * i + 6].copy_from_slice(&rel_rot(&c.e, &c.r[i], &b.r)); }
    o
}

/// Bᵀ K B + the turn of the axes, B – the derivatives of the local displacements; pull(f) = Bᵀ f, turn – the derivatives of pull(f) at the forces.
fn tangent<const N: usize>(k: &Sq<N>, m: usize, pull: impl Fn(&[f64; N]) -> [f64; N], turn: &[Du<N>; N]) -> Box<Sq<N>> {
    let mut bt = [[0.0; N]; N];                                  // (rows – the local displacements)
    for i in 0..m { let mut e = [0.0; N]; e[i] = 1.0; bt[i] = pull(&e); }
    let mut o = Box::new([[0.0; N]; N]);
    for i in 0..m {
        let mut kb = [0.0; N];
        for j in 0..m { let v = k[i][j]; if v != 0.0 { for c in 0..m { kb[c] += v * bt[j][c]; } } }
        for r in 0..m { let v = bt[i][r]; if v != 0.0 { for c in 0..m { o[r][c] += v * kb[c]; } } }
    }
    for r in 0..m { for c in 0..m { o[r][c] += 0.5 * (turn[r].d[c] + turn[c].d[r]); } }
    o
}

// ------------------------------------------------------------------------------------------------ bars

/// The fibres of a section: y, z, the area; the yield strength, the hardening modulus.
#[derive(Clone)]
pub struct Section { pub f: Vec<V3>, pub fy: f64, pub h: f64 }
/// The least hardening (parts of E): the stiffness of a fully yielded section stays regular.
const SOFT: f64 = 1e-6;
const NL: usize = 5;
/// Gauss–Lobatto: the points on 0…1, the weights.
const LOB: [(f64, f64); NL] = [(0.0, 0.05), (0.172_673_164_646_011_4, 49.0 / 180.0), (0.5, 16.0 / 45.0), (0.827_326_835_353_988_6, 49.0 / 180.0), (1.0, 0.05)];

/// A bar of fibres: the section, the state kept – per point the strains of the axis and the curvatures, the end forces; per point and fibre the
/// plastic strain, their sum. rel – the hinges.
#[derive(Clone)]
pub struct Fibre { pub s: Section, rel: Option<[f64; 12]>, e: [V3; NL], q: [f64; 5], ep: Vec<[f64; 2]> }
struct Bent { q: [f64; 5], e: [V3; NL], k: Sq<5>, hits: usize, ok: bool }

/// The solution of a x = b with a symmetric positive definite; on – the unknowns used.
fn solve_n<const N: usize>(a: &Sq<N>, b: &mut [[f64; N]], on: &[bool; N]) -> bool {
    let mut a = *a;
    for i in 0..N { if !on[i] { for j in 0..N { a[i][j] = 0.0; a[j][i] = 0.0; } a[i][i] = 1.0; for v in b.iter_mut() { v[i] = 0.0; } } }
    for i in 0..N {
        let p = a[i][i];
        if !(p > 0.0) || !p.is_finite() { return false; }
        for r in i + 1..N {
            let c = a[r][i] / p;
            if c == 0.0 { continue; }
            for j in i..N { a[r][j] -= c * a[i][j]; }
            for v in b.iter_mut() { v[r] -= c * v[i]; }
        }
    }
    for v in b.iter_mut() { for i in (0..N).rev() { let mut s = v[i]; for j in i + 1..N { s -= a[i][j] * v[j]; } v[i] = s / a[i][i]; } }
    true
}

impl Fibre {
    pub fn new(s: Section, rel: Option<[f64; 12]>) -> Fibre {
        let n = NL * s.f.len();
        Fibre { s, rel, e: [[0.0; 3]; NL], q: [0.0; 5], ep: vec![[0.0; 2]; n] }
    }
    fn hinge(&self, d: usize) -> f64 { self.rel.map_or(-1.0, |r| r[d]) }
    /// A fibre: the stress, the tangent, the growth of its plastic strain.
    fn fibre(&self, e: f64, p: usize, i: usize, eps: f64, red: f64) -> (f64, f64, f64) {
        let [ep, al] = self.ep[p * self.s.f.len() + i];
        let h = (self.s.h / red).max(SOFT * e);
        let t = e * (eps - ep);
        let y = t.abs() - self.s.fy / red - h * al;
        if y <= 1e-12 * self.s.fy { return (t, e, 0.0); }
        let g = y / (e + h);
        (t - e * g * t.signum(), e * h / (e + h), g * t.signum())
    }
    fn strain(e: &V3, f: &V3) -> f64 { e[0] - f[0] * e[1] + f[1] * e[2] }
    /// N, Mz, My of a point, the stiffness, any fibre yielding.
    fn section(&self, em: f64, p: usize, e: &V3, red: f64) -> (V3, Sq<3>, bool) {
        let (mut s, mut k, mut any) = ([0.0; 3], [[0.0; 3]; 3], false);
        for (i, f) in self.s.f.iter().enumerate() {
            let (t, d, g) = self.fibre(em, p, i, Self::strain(e, f), red);
            any |= g != 0.0;
            let b = [1.0, -f[0], f[1]];
            for r in 0..3 { s[r] += t * f[2] * b[r]; for c in 0..3 { k[r][c] += d * f[2] * b[r] * b[c]; } }
        }
        (s, k, any)
    }
    /// The forces along the bar at ξ of the end forces q (N of the end 2, Mz1, Mz2, My1, My2) – the matrix.
    fn shape(x: f64) -> [[f64; 5]; 3] { [[1.0, 0.0, 0.0, 0.0, 0.0], [0.0, x - 1.0, x, 0.0, 0.0], [0.0, 0.0, 0.0, x - 1.0, x]] }
    /// The same of the loads ql: the mean values and the halves of the differences of the ends (local x y z).
    fn span(l: f64, ql: &[f64; 6], x: f64) -> V3 {
        let m = |c: usize| l * l * (-0.5 * ql[c] * x * (1.0 - x) + ql[3 + c] * (x * x * x / 3.0 - x * x / 2.0 + x / 6.0));
        [l * (ql[0] * (1.0 - x) + ql[3] * (x - x * x)), m(1), -m(2)]
    }
    /// The flexibility of the shear and the hinges, the end forces not released.
    fn extra(&self, b: &Bar) -> (Sq<5>, [bool; 5]) {
        let (mut f, mut on) = ([[0.0; 5]; 5], [true; 5]);
        for (i, a) in [(1, b.asy), (3, b.asz)] { if a > 0.0 { let v = 1.0 / (b.g * a * b.l); for r in i..i + 2 { for c in i..i + 2 { f[r][c] += v; } } } }
        for (i, d) in [(0, 0), (0, 6), (1, 5), (2, 11), (3, 4), (4, 10)] { let k = self.hinge(d); if k > 0.0 { f[i][i] += 1.0 / k; } else if k == 0.0 { on[i] = false; } }
        (f, on)
    }
    /// The state at the end deformations v (the elongation, the turns of the ends from the chord) and the loads ql.
    fn bend(&self, b: &Bar, v: &[f64; 5], ql: &[f64; 6], red: f64) -> Bent {
        let (fx, on) = self.extra(b);
        let top = self.s.f.iter().fold([0.0f64; 2], |a, f| [a[0].max(f[0].abs()), a[1].max(f[1].abs())]);
        let fy = self.s.fy / red;
        // (the measures of the forces of a section, of the deformations of the bar)
        let sc = [fy * b.a, fy * b.iz / top[0].max(1e-9), fy * b.iy / top[1].max(1e-9)];
        let vs = [fy / b.e * b.l, fy / b.e * b.l / top[0].max(1e-9), fy / b.e * b.l / top[1].max(1e-9)];
        let run = |v: &[f64; 5], e: &mut [V3; NL], q: &mut [f64; 5]| -> Option<(Sq<5>, usize)> {
            for it in 0..40 {
                let mut f = fx;
                let mut r: [f64; 5] = std::array::from_fn(|i| v[i] - (0..5).map(|j| fx[i][j] * q[j]).sum::<f64>());
                let (mut bad, mut hits) = (0.0f64, 0);
                let mut inv = [([[0.0; 3]; 3], [0.0; 3]); NL];
                for (p, &(x, w)) in LOB.iter().enumerate() {
                    let (s, k, any) = self.section(b.e, p, &e[p], red);
                    hits += any as usize;
                    let (sh, sp) = (Self::shape(x), Self::span(b.l, ql, x));
                    let d: V3 = std::array::from_fn(|c| (0..5).map(|j| sh[c][j] * q[j]).sum::<f64>() + sp[c] - s[c]);
                    for c in 0..3 { bad = bad.max(d[c].abs() / sc[c]); }
                    let mut m = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], d];
                    if !solve_n(&k, &mut m, &[true; 3]) { return None; }
                    let i3 = [m[0], m[1], m[2]];
                    let lw = b.l * w;
                    for i in 0..5 {
                        let bi: V3 = std::array::from_fn(|c| (0..3).map(|a| sh[a][i] * i3[a][c]).sum());
                        r[i] -= lw * (0..3).map(|c| sh[c][i] * (e[p][c] + m[3][c])).sum::<f64>();
                        for j in 0..5 { f[i][j] += lw * (0..3).map(|c| bi[c] * sh[c][j]).sum::<f64>(); }
                    }
                    inv[p] = (i3, m[3]);
                }
                let mut dq = [r];
                if !solve_n(&f, &mut dq, &on) { return None; }
                let dq = dq[0];
                let mut far = 0.0f64;
                for (p, &(x, _)) in LOB.iter().enumerate() {
                    let sh = Self::shape(x);
                    let t: V3 = std::array::from_fn(|c| (0..5).map(|j| sh[c][j] * dq[j]).sum());
                    for c in 0..3 { let de = inv[p].1[c] + (0..3).map(|a| inv[p].0[a][c] * t[a]).sum::<f64>(); e[p][c] += de; far = far.max(de.abs() * b.l / vs[c]); }
                }
                for i in 0..5 { q[i] += dq[i]; }
                if !far.is_finite() || far > 1e9 { return None; }
                if bad < 1e-10 && far < 1e-8 && it > 0 {
                    let mut k = [[0.0; 5]; 5];
                    for i in 0..5 { k[i][i] = 1.0; }
                    if !solve_n(&f, &mut k, &on) { return None; }
                    return Some((k, hits));
                }
            }
            None
        };
        let (mut e, mut q) = (self.e, self.q);
        if let Some((k, hits)) = run(v, &mut e, &mut q) { return Bent { q, e, k, hits, ok: true }; }
        // (in smaller steps from the state kept)
        for parts in [4, 16, 64] {
            let (mut e, mut q) = (self.e, self.q);
            let v0 = self.turns(b);
            let mut last = None;
            for n in 1..=parts {
                let t = n as f64 / parts as f64;
                last = run(&std::array::from_fn(|i| v0[i] + t * (v[i] - v0[i])), &mut e, &mut q);
                if last.is_none() { break; }
            }
            if let Some((k, hits)) = last { return Bent { q, e, k, hits, ok: true }; }
        }
        Bent { q: self.q, e: self.e, k: [[0.0; 5]; 5], hits: 0, ok: false }
    }
    /// The end deformations of the state kept.
    fn turns(&self, b: &Bar) -> [f64; 5] {
        let fx = self.extra(b).0;
        let mut v: [f64; 5] = std::array::from_fn(|i| (0..5).map(|j| fx[i][j] * self.q[j]).sum());
        for (p, &(x, w)) in LOB.iter().enumerate() { let sh = Self::shape(x); for i in 0..5 { v[i] += b.l * w * (0..3).map(|c| sh[c][i] * self.e[p][c]).sum::<f64>(); } }
        v
    }
}

/// The deformations of a bar over its local end displacements: rows of [δ, φz1, φz2, φy1, φy2, the twist].
fn basic(l: f64) -> [[f64; 12]; 6] {
    let mut a = [[0.0; 12]; 6];
    a[0][0] = -1.0; a[0][6] = 1.0;
    for (r, t) in [(1, 5), (2, 11)] { a[r][t] = 1.0; a[r][1] = 1.0 / l; a[r][7] = -1.0 / l; }
    for (r, t) in [(3, 4), (4, 10)] { a[r][t] = 1.0; a[r][2] = -1.0 / l; a[r][8] = 1.0 / l; }
    a[5][3] = -1.0; a[5][9] = 1.0;
    a
}

/// The loads along a bar (the mean, half the difference of the ends; local) of their equivalent end forces.
pub fn span_load(l: f64, f: &[f64; 12]) -> [f64; 6] {
    let (y, z) = ((f[1] + f[7]) / l, (f[2] + f[8]) / l);
    [(f[0] + f[6]) / l, y, z, 3.0 * (f[6] - f[0]) / l, 6.0 * (f[5] + f[11] + l * f[7]) / (l * l) - 3.0 * y, 6.0 * (l * f[8] - f[4] - f[10]) / (l * l) - 3.0 * z]
}

#[derive(Clone)]
pub enum BarLaw { Elastic, /// the number of the axis with limits (sim::Axis)
                  Axis(usize), Fibre(Box<Fibre>) }
#[derive(Clone)]
/// d0 – the free strains now (local displacements)
pub struct CBar { pub b: usize, pub on: bool, pub kl: Sq<12>, pub hc: Option<Box<Sq<12>>>, pub law: BarLaw, pub d0: [f64; 12] }
/// An element at a state: the global forces, the tangent, the local forces, the points yielding, was the state found.
pub struct Ev<const N: usize> { pub f: [f64; N], pub k: Option<Box<Sq<N>>>, pub g: [f64; N], pub hits: usize, pub ok: bool }
/// The stiffness across a bar without a force, along a slack one (parts of EA/L).
const FLOOR: f64 = 1e-6;

impl CBar {
    /// Does the bar join the translations of the nodes only.
    pub fn truss(&self, m: &Fem) -> bool { let b = &m.bars[self.b]; b.axial && b.off == [0.0; 3] }
    /// The elongation with large displacements.
    pub fn stretch(&self, m: &Fem, u: &[f64; 12]) -> f64 {
        let d = bar_local(&m.bars[self.b], &self.ends(m), u);
        d[6] - d[0] - self.d0[6] + self.bow(m, &d).map_or(0.0, |b| b.0)
    }
    fn ends(&self, m: &Fem) -> [V3; 2] { m.bn[self.b].map(|i| m.x[i as usize]) }
    /// The elongation of the axis bent between its ends: ½∫(v′² + w′²), its derivatives (over the local displacements), the second ones.
    #[allow(clippy::type_complexity)]
    fn bow(&self, m: &Fem, d: &[f64; 12]) -> Option<(f64, [f64; 12], Sq<12>)> {
        let b = &m.bars[self.b];
        if b.axial { return None; }
        let c: [f64; 12] = match &self.hc { Some(c) => mul(c, d), None => *d };
        let (mut e, mut g, mut h) = (0.0, [0.0; 12], [[0.0; 12]; 12]);
        let f = b.l / 30.0;
        for (i, j) in [(4, 10), (5, 11)] {
            e += f * (2.0 * c[i] * c[i] - c[i] * c[j] + 2.0 * c[j] * c[j]);
            g[i] = f * (4.0 * c[i] - c[j]);
            g[j] = f * (4.0 * c[j] - c[i]);
            h[i][i] = 4.0 * f; h[j][j] = 4.0 * f; h[i][j] = -f; h[j][i] = -f;
        }
        Some(match &self.hc { Some(c) => (e, tmul(c, &g), congr(&h, c)), None => (e, g, h) })
    }
    /// u – the global displacements of the nodes (since the bar came), fl – its equivalent end loads now, axis(δ) – the force of a bar with limits, its stiffness.
    pub fn eval(&self, m: &Fem, large: bool, u: &[f64; 12], fl: &[f64; 12], red: f64, axis: &dyn Fn(usize, f64) -> (f64, f64), tan: bool) -> Ev<12> {
        let b = &m.bars[self.b];
        let x = self.ends(m);
        if large && self.truss(m) {
            let d: V3 = std::array::from_fn(|c| x[1][c] + u[6 + c] - x[0][c] - u[c]);
            let (e, l) = unit(d);
            let k0 = self.kl[0][0];
            let s = l - b.l - self.d0[6];
            let (n, kt) = match self.law { BarLaw::Axis(i) => axis(i, s), _ => (k0 * s, k0) };
            let lo = FLOOR * k0;
            let (kt, ng) = (kt.max(lo), if (n / l).abs() < lo { lo } else { n / l });
            let mut o = Ev { f: [0.0; 12], k: None, g: [0.0; 12], hits: 0, ok: l > 1e-9 * b.l };
            for c in 0..3 { o.f[c] = -n * e[c]; o.f[6 + c] = n * e[c]; }
            (o.g[0], o.g[6]) = (-n, n);
            if tan {
                let mut k = Box::new([[0.0; 12]; 12]);
                for r in 0..3 { for c in 0..3 {
                    let v = kt * e[r] * e[c] + ng * ((r == c) as u8 as f64 - e[r] * e[c]);
                    k[r][c] = v; k[6 + r][6 + c] = v; k[r][6 + c] = -v; k[6 + r][c] = -v;
                } }
                o.k = Some(k);
            }
            return o;
        }
        let mut d = if large { bar_local(b, &x, u) } else { mul(&m.t[self.b], u) };
        let bow = if large { self.bow(m, &d) } else { None };
        if let Some(q) = &bow { d[6] += q.0; }
        for c in 0..12 { d[c] -= self.d0[c]; }
        let (mut g, mut k, hits, ok) = self.local(b, &d, fl, red, axis, tan);
        if let Some((_, e, h)) = &bow {
            // (J = 1 + e6 eᵀ: g ← Jᵀ g, K ← Jᵀ K J + g6 h)
            let n = g[6];
            for c in 0..12 { g[c] += n * e[c]; }
            if tan {
                let k6 = k[6];
                for r in 0..12 { let v = k[r][6]; for c in 0..12 { k[r][c] += v * e[c]; } }
                let w: [f64; 12] = std::array::from_fn(|c| k6[c] + k6[6] * e[c]);
                for r in 0..12 { for c in 0..12 { k[r][c] += e[r] * w[c] + n * h[r][c]; } }
            }
        }
        if large {
            let k = tan.then(|| tangent(&k, 12, |f| bar_pull(b, &x, u, f), &bar_pull(b, &x, &seeds(u), &g)));
            Ev { f: bar_pull(b, &x, u, &g), k, g, hits, ok }
        } else {
            Ev { f: tmul(&m.t[self.b], &g), k: tan.then(|| Box::new(congr(&k, &m.t[self.b]))), g, hits, ok }
        }
    }
    /// The end deformations of the local displacements.
    fn deform(b: &Bar, d: &[f64; 12]) -> [f64; 6] { mul(&basic(b.l), d) }
    #[allow(clippy::type_complexity)]
    fn local(&self, b: &Bar, d: &[f64; 12], fl: &[f64; 12], red: f64, axis: &dyn Fn(usize, f64) -> (f64, f64), tan: bool) -> ([f64; 12], Sq<12>, usize, bool) {
        match &self.law {
            BarLaw::Elastic => (mul(&self.kl, d), self.kl, 0, true),
            BarLaw::Axis(i) => {
                let (n, kt) = axis(*i, d[6] - d[0]);
                let (mut g, mut k) = (mul(&self.kl, d), self.kl);
                (g[0], g[6]) = (-n, n);
                let kt = kt.max(FLOOR * self.kl[0][0]);
                for (r, c, s) in [(0, 0, 1.0), (6, 6, 1.0), (0, 6, -1.0), (6, 0, -1.0)] { k[r][c] = s * kt; }
                (g, k, 0, true)
            }
            BarLaw::Fibre(f) => {
                let ql = span_load(b.l, fl);
                let v = Self::deform(b, d);
                let t = f.bend(b, &std::array::from_fn(|i| v[i]), &ql, red);
                let mut gt = b.g * b.j / b.l;
                for i in [3, 9] { let k = f.hinge(i); if k == 0.0 { gt = 0.0; } else if k > 0.0 { gt = gt * k / (gt + k); } }
                let a = basic(b.l);
                let q: [f64; 6] = std::array::from_fn(|i| if i < 5 { t.q[i] } else { gt * v[5] });
                let mut g = tmul(&a, &q);
                g[0] -= b.l * ql[0];
                for c in [1, 2] { g[c] += b.l * (ql[3 + c] / 6.0 - 0.5 * ql[c]); g[6 + c] -= b.l * (ql[3 + c] / 6.0 + 0.5 * ql[c]); }
                for c in 0..12 { g[c] += fl[c]; }
                let mut k = [[0.0; 12]; 12];
                if tan {
                    let mut kb = [[0.0; 6]; 6];
                    for r in 0..5 { for c in 0..5 { kb[r][c] = 0.5 * (t.k[r][c] + t.k[c][r]); } }
                    kb[5][5] = gt;
                    btdb(&mut k, &a, &kb, 1.0);
                }
                (g, k, t.hits, t.ok)
            }
        }
    }
    /// The local displacements the law sees.
    fn seen(&self, m: &Fem, large: bool, u: &[f64; 12]) -> [f64; 12] {
        let mut d = if large { bar_local(&m.bars[self.b], &self.ends(m), u) } else { mul(&m.t[self.b], u) };
        if large { if let Some(q) = self.bow(m, &d) { d[6] += q.0; } }
        for c in 0..12 { d[c] -= self.d0[c]; }
        d
    }
    /// Keeps the state of a balance.
    pub fn keep(&mut self, m: &Fem, large: bool, u: &[f64; 12], fl: &[f64; 12], red: f64) {
        if !matches!(self.law, BarLaw::Fibre(_)) { return; }
        let b = &m.bars[self.b];
        let v = Self::deform(b, &self.seen(m, large, u));
        let BarLaw::Fibre(f) = &mut self.law else { return };
        let t = f.bend(b, &std::array::from_fn(|i| v[i]), &span_load(b.l, fl), red);
        if !t.ok { return; }
        let nf = f.s.f.len();
        for p in 0..NL { for i in 0..nf {
            let g = f.fibre(b.e, p, i, Fibre::strain(&t.e[p], &f.s.f[i]), red).2;
            let a = &mut f.ep[p * nf + i];
            a[0] += g;
            a[1] += g.abs();
        } }
        (f.e, f.q) = (t.e, t.q);
    }
    /// The bar as new (stages).
    pub fn reset(&mut self) { if let BarLaw::Fibre(f) = &mut self.law { **f = Fibre::new(f.s.clone(), f.rel); } }
    /// The least and the largest stress of the fibres at both ends, the largest plastic strain of the bar.
    pub fn stresses(&self, m: &Fem, red: f64) -> Option<[f64; 5]> {
        let BarLaw::Fibre(f) = &self.law else { return None };
        let b = &m.bars[self.b];
        let mut o = [0.0; 5];
        for (k, p) in [(0, 0), (2, NL - 1)] {
            let s = (0..f.s.f.len()).map(|i| f.fibre(b.e, p, i, Fibre::strain(&f.e[p], &f.s.f[i]), red).0);
            let (a, c) = s.fold((f64::INFINITY, f64::NEG_INFINITY), |q, v| (q.0.min(v), q.1.max(v)));
            (o[k], o[k + 1]) = (a, c);
        }
        o[4] = f.ep.iter().fold(0.0, |a: f64, p| a.max(p[1]));
        Some(o)
    }
}

// ------------------------------------------------------------------------------------------------ shells

const NZ: usize = 8;
/// The layers of a unit thickness (z, weight): Σw = 1, Σw|z| = ¼, Σw z² = 1/12 exactly.
fn layers() -> &'static [(f64, f64); NZ] {
    static L: std::sync::OnceLock<[(f64, f64); NZ]> = std::sync::OnceLock::new();
    L.get_or_init(|| {
        let z: [f64; NZ] = std::array::from_fn(|i| (i as f64 + 0.5) / NZ as f64 - 0.5);
        // the smallest change of the equal weights: w = 1/N + a + b|z| + c z²
        let p = |z: f64| [1.0, z.abs(), z * z];
        let mut a = [[0.0; 3]; 3];
        let mut r = [1.0, 0.25, 1.0 / 12.0];
        for z in z { let q = p(z); for i in 0..3 { r[i] -= q[i] / NZ as f64; for j in 0..3 { a[i][j] += q[i] * q[j]; } } }
        let mut b = [r];
        solve_n(&a, &mut b, &[true; 3]);
        std::array::from_fn(|i| { let q = p(z[i]); (z[i], 1.0 / NZ as f64 + b[0][0] + b[0][1] * q[1] + b[0][2] * q[2]) })
    })
}

/// von Mises in plane stress: the trial stress t (x, y, xy), the plastic strain so far al; None – elastic, else the stress, the growth of al, of the
/// plastic strains (γ as an engineering strain), the tangent.
fn plane(e: f64, nu: f64, fy: f64, h: f64, al: f64, t: &V3) -> Option<(V3, f64, V3, Sq<3>)> {
    let (a, b, c) = (t[0] + t[1], t[1] - t[0], t[2]);
    let x0 = a * a / 6.0 + 0.5 * b * b + 2.0 * c * c;
    let y0 = fy + h * al;
    if 0.5 * x0 - y0 * y0 / 3.0 <= 1e-12 * fy * fy { return None; }
    let g2 = e / (1.0 + nu);
    let k = e / (3.0 * (1.0 - nu));
    let mut g = 0.0;
    let mut xi = x0;
    for _ in 0..60 {
        let (p, q) = (1.0 + k * g, 1.0 + g2 * g);
        let (u, v) = (a * a / 6.0 / (p * p), (0.5 * b * b + 2.0 * c * c) / (q * q));
        xi = u + v;
        let r = (2.0 * xi / 3.0).sqrt();
        let y = y0 + h * g * r;
        let f = 0.5 * xi - y * y / 3.0;
        if f.abs() <= 1e-13 * y0 * y0 { break; }
        let dx = -2.0 * (u * k / p + v * g2 / q);
        let d = 0.5 * dx - 2.0 / 3.0 * y * h * (r + g * dx / (3.0 * r));
        g = (g - f / d).max(0.0);
    }
    let (p, q) = (1.0 / (1.0 + k * g), 1.0 / (1.0 + g2 * g));
    let s = [0.5 * (a * p - b * q), 0.5 * (a * p + b * q), c * q];
    let ps = [(2.0 * s[0] - s[1]) / 3.0, (2.0 * s[1] - s[0]) / 3.0, 2.0 * s[2]];
    // [C⁻¹ + γ P]⁻¹ in the same directions: the sum and the difference of the normal stresses, the shear
    let (d1, d2) = (e / (1.0 - nu) * p, g2 * q);
    let em = [[0.5 * (d1 + d2), 0.5 * (d1 - d2), 0.0], [0.5 * (d1 - d2), 0.5 * (d1 + d2), 0.0], [0.0, 0.0, 0.5 * d2]];
    let ep = mul(&em, &ps);
    let w = 1.0 / (ps[0] * ep[0] + ps[1] * ep[1] + ps[2] * ep[2] + 2.0 * xi * h / (3.0 - 2.0 * h * g));
    Some((s, g * (2.0 * xi / 3.0).sqrt(), ps.map(|v| g * v), std::array::from_fn(|i| std::array::from_fn(|j| em[i][j] - w * ep[i] * ep[j]))))
}

/// The layers of a shell that yields: the strength, the hardening, the state kept per point and layer – the plastic strains, their equivalent.
#[derive(Clone)]
pub struct Layers { pub fy: f64, pub h: f64, p: [[[f64; 4]; NZ]; 4] }
#[derive(Clone)]
pub struct CShell { pub e: usize, pub on: bool, pub p: ShellP, km: Sq<12>, kb: Sq<12>, pub law: Option<Box<Layers>>, pub d0: [f64; 24] }

/// A point of a shell: the matrices of the membrane strains (in the plane and of the modes of the quadrilateral), of the curvatures, the weight.
struct Gp { bm: [[f64; 12]; 3], ba: [[f64; 4]; 3], bk: [[f64; 12]; 3], w: f64 }
const MI: [usize; 3] = [0, 1, 5];
const BI: [usize; 3] = [2, 3, 4];

fn points(g: &ShellG) -> Vec<Gp> {
    let (x, y) = (&g.x, &g.y);
    let wide = |b: &[[f64; 9]; 3], s: f64| -> [[f64; 12]; 3] { std::array::from_fn(|r| std::array::from_fn(|c| if c < 9 { s * b[r][c] } else { 0.0 })) };
    if g.k == 3 {
        let (t, c) = (allman_t(x, y), dkt_coef(x, y));
        let (a, b) = (2.0 / 3.0, 1.0 / 6.0);
        return [[a, b, b], [b, a, b], [b, b, a]].iter().map(|&l| {
            let (bm, _, a2) = lst_bt(x, y, l, &t);
            Gp { bm: wide(&bm, 1.0), ba: [[0.0; 4]; 3], bk: wide(&dkt_b(x, y, l[1], l[2], &c).0, -1.0), w: a2 / 6.0 }
        }).collect();
    }
    let (_, _, j0, dj0, _) = q4(x, y, 0.0, 0.0);
    let ji = inv2(&j0);
    Q4_GP.iter().map(|&(xi, et)| {
        let (_, _, _, dj, d) = q4(x, y, xi, et);
        let mut o = Gp { bm: [[0.0; 12]; 3], ba: [[0.0; 4]; 3], bk: [[0.0; 12]; 3], w: dj };
        for i in 0..4 {
            o.bm[0][3 * i] = d[0][i]; o.bm[1][3 * i + 1] = d[1][i]; o.bm[2][3 * i] = d[1][i]; o.bm[2][3 * i + 1] = d[0][i];
            o.bk[0][3 * i + 2] = -d[0][i]; o.bk[1][3 * i + 1] = d[1][i]; o.bk[2][3 * i + 2] = -d[1][i]; o.bk[2][3 * i + 1] = d[0][i];
        }
        let f = dj0 / dj;
        for (m, s) in [(0, -2.0 * xi), (1, -2.0 * et)] {
            let (px, py) = (ji[0][m] * s * f, ji[1][m] * s * f);
            o.ba[0][2 * m] = px; o.ba[1][1 + 2 * m] = py; o.ba[2][2 * m] = py; o.ba[2][1 + 2 * m] = px;
        }
        o
    }).collect()
}

impl Layers {
    pub fn new(fy: f64, h: f64) -> Layers { Layers { fy, h, p: [[[0.0; 4]; NZ]; 4] } }
    fn law(&self, p: &ShellP, red: f64) -> (f64, f64) { (self.fy / red, (self.h / red).max(SOFT * p.e)) }
    /// The elastic forces of a section less the true ones (n, m) at the strains and curvatures, D elastic less the true one, any layer yielding.
    fn less(&self, p: &ShellP, q: usize, e: &V3, k: &V3, red: f64, tan: bool) -> ([f64; 6], Sq<6>, bool) {
        let (mut s, mut d, mut any) = ([0.0; 6], [[0.0; 6]; 6], false);
        let dp = plane_d(p.e, p.nu);
        let (fy, h) = self.law(p, red);
        for (i, &(z, w)) in layers().iter().enumerate() {
            let (z, w) = (z * p.t, w * p.t);
            let st = &self.p[q][i];
            let el: V3 = std::array::from_fn(|c| e[c] + z * k[c]);
            let tr = mul(&dp, &std::array::from_fn(|c| el[c] - st[c]));
            let hit = plane(p.e, p.nu, fy, h, st[3], &tr);
            any |= hit.is_some();
            if hit.is_none() && st[3] == 0.0 { continue; }
            let full = mul(&dp, &el);
            let t = hit.as_ref().map_or(tr, |h| h.0);
            for c in 0..3 { let v = w * (full[c] - t[c]); s[c] += v; s[3 + c] += z * v; }
            if let (true, Some(h)) = (tan, &hit) {
                for r in 0..3 { for c in 0..3 { let v = w * (dp[r][c] - h.3[r][c]); d[r][c] += v; d[r][3 + c] += z * v; d[3 + r][c] += z * v; d[3 + r][3 + c] += z * z * v; } }
            }
        }
        (s, d, any)
    }
}

/// The state of the layers of a shell at local displacements: per point the strains, the curvatures.
struct Bending { gp: Vec<Gp>, e: Vec<(V3, V3)>, bt: Vec<[[f64; 12]; 3]>, jac: Sq<4>, ok: bool }

impl CShell {
    pub fn new(m: &Fem, e: usize, law: Option<Layers>) -> CShell {
        let (g, p) = (&m.sg[e], m.sp[e]);
        let mut s = CShell { e, on: true, p, km: [[0.0; 12]; 12], kb: [[0.0; 12]; 12], law: law.map(Box::new), d0: [0.0; 24] };
        let k = g.stiff_local(&p);
        for i in 0..3 * g.k { for j in 0..3 * g.k {
            s.km[i][j] = k[6 * (i / 3) + MI[i % 3]][6 * (j / 3) + MI[j % 3]];
            s.kb[i][j] = k[6 * (i / 3) + BI[i % 3]][6 * (j / 3) + BI[j % 3]];
        } }
        s
    }
    fn corners(&self, m: &Fem) -> [V3; 4] { let n = shell_nodes(&m.sn[self.e]); std::array::from_fn(|i| if i < n.len() { m.x[n[i] as usize] } else { [0.0; 3] }) }
    fn split(d: &[f64; 24]) -> ([f64; 12], [f64; 12]) { (std::array::from_fn(|i| d[6 * (i / 3) + MI[i % 3]]), std::array::from_fn(|i| d[6 * (i / 3) + BI[i % 3]])) }
    fn see(&self, m: &Fem, large: bool, u: &[f64; 24]) -> [f64; 24] {
        let g = &m.sg[self.e];
        let mut o = if large { shell_local(g, &self.corners(m), u) } else { [0.0; 24] };
        if !large { for b in 0..2 * g.k { for i in 0..3 { for j in 0..3 { o[3 * b + i] += g.r[i][j] * u[3 * b + j]; } } } }
        for c in 0..24 { o[c] -= self.d0[c]; }
        o
    }

    /// The strains with the modes of the quadrilateral in balance.
    fn strains(&self, g: &ShellG, y: &Layers, um: &[f64; 12], ub: &[f64; 12], red: f64) -> Bending {
        let gp = points(g);
        let kap: Vec<V3> = gp.iter().map(|q| mul(&q.bk, ub)).collect();
        if g.k == 3 {
            let bt: Vec<_> = gp.iter().map(|q| q.bm).collect();
            return Bending { e: bt.iter().zip(&kap).map(|(b, k)| (mul(b, um), *k)).collect(), bt, gp, jac: [[0.0; 4]; 4], ok: true };
        }
        // B̃ = B − Bα Kαα⁻¹ Kαu: the strains of the elastic element
        let dm = plane_d(self.p.e, self.p.nu).map(|r| r.map(|v| v * self.p.t));
        let (mut kaa, mut kau) = ([[0.0; 4]; 4], [[0.0; 4]; 12]);
        for q in &gp {
            btdb(&mut kaa, &q.ba, &dm, q.w);
            for c in 0..12 { let s = mul(&dm, &[q.bm[0][c], q.bm[1][c], q.bm[2][c]]); for a in 0..4 { kau[c][a] += q.w * (0..3).map(|r| q.ba[r][a] * s[r]).sum::<f64>(); } }
        }
        solve_n(&kaa, &mut kau, &[true; 4]);
        let bt: Vec<[[f64; 12]; 3]> = gp.iter().map(|q| std::array::from_fn(|r| std::array::from_fn(|c| q.bm[r][c] - (0..4).map(|a| q.ba[r][a] * kau[c][a]).sum::<f64>()))).collect();
        let e0: Vec<V3> = bt.iter().map(|b| mul(b, um)).collect();
        let mut be = [0.0; 4];
        let (mut jac, mut ok) = (kaa, false);
        let mut e = e0.clone();
        let size = self.p.t * y.law(&self.p, red).0 * gp.iter().map(|q| q.w).sum::<f64>().sqrt();
        for _ in 0..30 {
            let mut r: [f64; 4] = mul(&kaa, &be).map(|v| -v);
            jac = kaa;
            for (i, q) in gp.iter().enumerate() {
                let (s, d, any) = y.less(&self.p, i, &e[i], &kap[i], red, true);
                for a in 0..4 { r[a] += q.w * (0..3).map(|c| q.ba[c][a] * s[c]).sum::<f64>(); }
                if any { btdb(&mut jac, &q.ba, &std::array::from_fn(|a| std::array::from_fn(|b| d[a][b])), -q.w); }
            }
            if r.iter().all(|v| v.abs() <= 1e-9 * size) { ok = true; break; }
            let mut x = [r];
            if !solve_n(&jac, &mut x, &[true; 4]) { break; }
            for a in 0..4 { be[a] += x[0][a]; }
            for (i, q) in gp.iter().enumerate() { let s = mul(&q.ba, &be); for c in 0..3 { e[i][c] = e0[i][c] + s[c]; } }
        }
        Bending { e: e.into_iter().zip(kap).collect(), bt, gp, jac, ok }
    }

    pub fn eval(&self, m: &Fem, large: bool, u: &[f64; 24], red: f64, tan: bool) -> Ev<24> {
        let g = &m.sg[self.e];
        let d = self.see(m, large, u);
        let (um, ub) = Self::split(&d);
        let (mut fm, mut fb) = (mul(&self.km, &um), mul(&self.kb, &ub));
        let mut k = [[0.0; 24]; 24];
        if tan { for i in 0..12 { for j in 0..12 {
            k[6 * (i / 3) + MI[i % 3]][6 * (j / 3) + MI[j % 3]] = self.km[i][j];
            k[6 * (i / 3) + BI[i % 3]][6 * (j / 3) + BI[j % 3]] = self.kb[i][j];
        } } }
        let (mut hits, mut ok) = (0, true);
        if let Some(y) = &self.law {
            let b = self.strains(g, y, &um, &ub, red);
            ok = b.ok;
            let mut q4 = [[0.0; 24]; 4];
            for (i, q) in b.gp.iter().enumerate() {
                let (s, dd, any) = y.less(&self.p, i, &b.e[i].0, &b.e[i].1, red, tan);
                hits += any as usize;
                for c in 0..12 { for r in 0..3 { fm[c] -= q.w * b.bt[i][r][c] * s[r]; fb[c] -= q.w * q.bk[r][c] * s[3 + r]; } }
                if tan && any {
                    let mut bb = [[0.0; 24]; 6];
                    for r in 0..3 { for c in 0..12 { bb[r][6 * (c / 3) + MI[c % 3]] = b.bt[i][r][c]; bb[3 + r][6 * (c / 3) + BI[c % 3]] = q.bk[r][c]; } }
                    btdb(&mut k, &bb, &dd, -q.w);
                    if g.k == 4 { for a in 0..4 { let v = tmul(&dd, &std::array::from_fn(|r| if r < 3 { q.ba[r][a] } else { 0.0 })); let v = tmul(&bb, &v); for c in 0..24 { q4[a][c] += q.w * v[c]; } } }
                }
            }
            if tan && g.k == 4 && hits > 0 {
                let mut x: Vec<[f64; 4]> = (0..24).map(|c| std::array::from_fn(|a| q4[a][c])).collect();
                solve_n(&b.jac, &mut x, &[true; 4]);
                for r in 0..24 { for c in 0..24 { k[r][c] -= (0..4).map(|a| q4[a][r] * x[c][a]).sum::<f64>(); } }
            }
        }
        let mut l = [0.0; 24];
        for i in 0..12 { l[6 * (i / 3) + MI[i % 3]] = fm[i]; l[6 * (i / 3) + BI[i % 3]] = fb[i]; }
        let n = 6 * g.k;
        if large {
            let x = self.corners(m);
            let k = tan.then(|| if g.k == 3 {
                // (18 of the 24 numbers: a smaller dual number)
                let u8_: [f64; 24] = *u;
                let s: [f64; 18] = std::array::from_fn(|i| u8_[i]);
                let su = seeds(&s);
                let d = shell_pull(g, &x, &std::array::from_fn(|i| if i < 18 { su[i] } else { Du::c(0.0) }), &l);
                let t: [Du<24>; 24] = std::array::from_fn(|i| { let mut o = [0.0; 24]; o[..18].copy_from_slice(&d[i].d); Du { v: d[i].v, d: o } });
                tangent(&k, n, |f| shell_pull(g, &x, u, f), &t)
            } else { tangent(&k, n, |f| shell_pull(g, &x, u, f), &shell_pull(g, &x, &seeds(u), &l)) });
            Ev { f: shell_pull(g, &x, u, &l), k, g: l, hits, ok }
        } else {
            let mut f = [0.0; 24];
            for b in 0..2 * g.k { for i in 0..3 { for j in 0..3 { f[3 * b + j] += g.r[i][j] * l[3 * b + i]; } } }
            let k = tan.then(|| {
                let mut o = Box::new([[0.0; 24]; 24]);
                for a in 0..2 * g.k { for b in 0..2 * g.k {
                    let t: Sq<3> = std::array::from_fn(|i| std::array::from_fn(|j| (0..3).map(|c| k[3 * a + i][3 * b + c] * g.r[c][j]).sum()));
                    for i in 0..3 { for j in 0..3 { o[3 * a + i][3 * b + j] = (0..3).map(|c| g.r[c][i] * t[c][j]).sum(); } }
                } }
                o
            });
            Ev { f, k, g: l, hits, ok }
        }
    }
    pub fn keep(&mut self, m: &Fem, large: bool, u: &[f64; 24], red: f64) {
        if self.law.is_none() { return; }
        let (um, ub) = Self::split(&self.see(m, large, u));
        let y = self.law.as_ref().unwrap();
        let b = self.strains(&m.sg[self.e], y, &um, &ub, red);
        let (dp, (fy, h), p) = (plane_d(self.p.e, self.p.nu), y.law(&self.p, red), self.p);
        let y = self.law.as_mut().unwrap();
        for (q, (e, k)) in b.e.iter().enumerate() {
            for (i, &(z, _)) in layers().iter().enumerate() {
                let st = &mut y.p[q][i];
                let tr = mul(&dp, &std::array::from_fn(|c| e[c] + z * p.t * k[c] - st[c]));
                if let Some((_, da, de, _)) = plane(p.e, p.nu, fy, h, st[3], &tr) { for c in 0..3 { st[c] += de[c]; } st[3] += da; }
            }
        }
    }
    pub fn reset(&mut self) { if let Some(y) = &mut self.law { **y = Layers::new(y.fy, y.h); } }
    /// The forces nx ny nxy mx my mxy qx qy at the centre; the stresses x y xy and the plastic strain of the lower and of the upper face (a shell with a law).
    pub fn forces(&self, m: &Fem, large: bool, u: &[f64; 24], red: f64) -> ([f64; 8], Option<[f64; 8]>) {
        let g = &m.sg[self.e];
        let d = self.see(m, large, u);
        let mut ue = [0.0; 24];
        for b in 0..2 * g.k { for i in 0..3 { for j in 0..3 { ue[3 * b + j] += g.r[i][j] * d[3 * b + i]; } } }
        let mut o = g.forces(&self.p, &ue, None).0;
        let Some(y) = &self.law else { return (o, None) };
        let (um, ub) = Self::split(&d);
        let b = self.strains(g, y, &um, &ub, red);
        let area: f64 = b.gp.iter().map(|q| q.w).sum();
        let dm = plane_d(self.p.e, self.p.nu);
        let (mut face, mut any, mut dq) = ([0.0; 8], false, [0.0; 2]);
        let (mut n, mut mo) = ([0.0; 3], [0.0; 3]);
        let (fy, h) = y.law(&self.p, red);
        for (i, q) in b.gp.iter().enumerate() {
            let (s, _, a) = y.less(&self.p, i, &b.e[i].0, &b.e[i].1, red, false);
            any |= a || s != [0.0; 6];
            let w = q.w / area;
            let (e, k) = (mul(&dm, &b.e[i].0), mul(&dm, &b.e[i].1));
            for c in 0..3 { n[c] += w * (self.p.t * e[c] - s[c]); mo[c] += w * (self.p.t.powi(3) / 12.0 * k[c] - s[3 + c]); }
            if g.k == 3 {
                let (bx, by, _) = tri_bc(&g.x, &g.y);
                dq[0] += 2.0 * (s[3] * bx[i] + s[5] * by[i]);
                dq[1] += 2.0 * (s[5] * bx[i] + s[4] * by[i]);
            }
            for (f, l) in [(0, 0), (4, NZ - 1)] {
                let (z, st) = (layers()[l].0 * self.p.t, &y.p[i][l]);
                let tr = mul(&dm, &std::array::from_fn(|c| b.e[i].0[c] + z * b.e[i].1[c] - st[c]));
                let t = plane(self.p.e, self.p.nu, fy, h, st[3], &tr).map_or(tr, |h| h.0);
                for c in 0..3 { face[f + c] += w * t[c]; }
                face[f + 3] = f64::max(face[f + 3], st[3]);
            }
        }
        if !any { return (o, Some(std::array::from_fn(|_| f64::NAN))); }
        for c in 0..3 { o[c] = n[c]; o[3 + c] = mo[c]; }
        if g.k == 3 { o[6] -= dq[0]; o[7] -= dq[1]; }
        (o, Some(face))
    }
}
