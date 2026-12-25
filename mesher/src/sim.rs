//! The common nonlinear analysis: the whole model (solids, shells, bars, joints, springs) with a law of the material at every point of integration.
//! The internal forces = the elastic ones of the whole model less, at the points that left the elastic state, the difference
//! between the elastic stress and that of the law; so a new law, a new kind of element or a contact is one more term of the same sum.
//! The analysis goes along a parameter in steps with the history of every point kept (the plastic strains): first the load
//! λ = 0 → until, then – when asked for – the strength divided by F = 1 → … at the constant load (the strength reduction of
//! the whole model). A step: Newton's method with the consistent tangent; the equations – GMRES (the bars and the
//! contacts to come need not be symmetric) guided by a factorised symmetric matrix, factorised again only when it guides badly. A step without an equilibrium is halved; at
//! the smallest one – the collapse.
//!
//! The laws (small strains, isotropic elasticity, the return in the space of the principal stresses, tension positive): von Mises with
//! linear isotropic hardening; Mohr–Coulomb with its own angle of dilation, the return to a plane, an edge, the
//! apex (de Souza Neto, Perić, Owen, Computational Methods for Plasticity, 2008, ch. 7–8). The flow with ψ ≠ φ has no unique solution
//! and stalls: as in slope.rs a sequence of associated problems (Krabbenhøft et al. 2012) – the planes sloped by ψ, their
//! cohesion such that at the present mean stress of the point the strength is that of c, φ; at the end both agree.
//!
//! Bars in solids with a slip: a bar has its own nodes, joined to those of the solid (Fem::jn – an elastic joint); a `Bond` limits the force along the bar:
//! the shear on its surface follows a curve over the slip (plastic slip, a softening allowed), its strength may grow with the
//! pressure of the solid on the bar; the end of a bar bears on the solid in compression only, up to a strength.
//!
//! Stages of construction (`Phase`): every stage – the elements there, the supports, the loads, the bars being tensioned. The displacements go on
//! from stage to stage; an element strains from the displacements of the moment it came (Past), so it comes without stresses; the loads of a stage
//! go from the forces the kept elements carry at its start to its own load, so what a removed element (support) carried passes to the rest.
//!
//! Bars and shells that yield, all the elements with large displacements (`Flex`): elements with an own internal force and tangent (cell.rs) – taken out of the
//! elastic model. The solids with large displacements: the strains of Green, the second Piola–Kirchhoff stresses – the laws for small strains hold at any
//! turn. An equilibrium at which the tangent is not positive definite is unstable: the step is halved like one without an equilibrium, so the
//! load factor of a buckling or a snap-through is found, not what comes after it.
//!
//! Contact of parts (Fem::touch – the elastic layer between two faces): no tension, the shear up to μ · the pressure (Coulomb; the
//! limit of the shear follows the pressure as the strengths of the planes above), the place where the parts slide kept; a gap closes first.

use crate::cell::{moment, BarLaw, CBar, CShell, Ev, Fibre, Layers, Section};
use crate::elem::*;
use crate::fem::*;
use crate::geom::V3;
use crate::nl::{Event, Nl, BROKEN, EL, N_T, SLACK, YIELD, Y_T};
use crate::prof::stage;
use rayon::prelude::*;

#[derive(Clone, Copy, Debug)]
pub enum Law {
    Elastic,
    /// the yield strength, the hardening modulus
    Mises { fy: f64, h: f64 },
    /// the cohesion, tan φ, tan ψ
    Coulomb { c: f64, phi: f64, psi: f64 },
}

impl Law {
    pub fn new(p: &[f64; 4]) -> Law {
        match p[0] as i32 { 1 => Law::Mises { fy: p[1], h: p[2] }, 2 => Law::Coulomb { c: p[1], phi: p[2].tan(), psi: p[3].tan() }, _ => Law::Elastic }
    }
    /// The law with the strength divided by f.
    fn over(&self, f: f64) -> Law {
        match *self {
            Law::Mises { fy, h } => Law::Mises { fy: fy / f, h: h / f },
            Law::Coulomb { c, phi, psi } => Law::Coulomb { c: c / f, phi: phi / f, psi: psi.min(phi / f) },
            Law::Elastic => Law::Elastic,
        }
    }
    /// The strength of the planes sloped by ψ equal to that of c, φ at the sum σ1 + σ3 of a point (Coulomb).
    fn at(&self, sum: f64) -> f64 {
        let Law::Coulomb { c, phi, psi } = *self else { return 0.0 };
        let h = phi.hypot(1.0);
        (2.0 * c / h - (phi / h - psi / psi.hypot(1.0)) * sum).max(0.0)
    }
    fn own(&self) -> bool { matches!(*self, Law::Coulomb { phi, psi, .. } if psi < phi * (1.0 - 1e-9)) }
}

/// No principal stress over the apex of the pyramid c, φ.
fn under(ap: f64, s: V3, mut j: M3) -> (V3, M3, f64) {
    for i in 0..3 { if s[i] > ap { j[i] = [0.0; 3]; } }
    (s.map(|v| v.min(ap)), j, 0.0)
}

type M3 = Sq<3>;
const ONE: M3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]];

/// The return of the principal trial stresses s (descending): the stresses, their derivatives over the trial ones, the growth of the
/// equivalent plastic strain (von Mises); None – elastic. al – the equivalent plastic strain so far, k – the strength of the planes (Law::at).
fn back(law: &Law, (la, mu): (f64, f64), al: f64, k: f64, s: V3) -> Option<(V3, M3, f64)> {
    match *law {
        Law::Elastic => None,
        Law::Mises { fy, h } => {
            let p = (s[0] + s[1] + s[2]) / 3.0;
            let d = s.map(|v| v - p);
            let q = (1.5 * (d[0] * d[0] + d[1] * d[1] + d[2] * d[2])).sqrt();
            let f = q - fy - h * al;
            if f <= 1e-10 * fy { return None; }
            let g = f / (3.0 * mu + h);
            let th = 1.0 - 3.0 * mu * g / q;
            let k = -3.0 * mu * (1.0 / (3.0 * mu + h) - g / q) / q * 1.5 / q;
            let j = std::array::from_fn(|a| std::array::from_fn(|b| 1.0 / 3.0 + th * (ONE[a][b] - 1.0 / 3.0) + k * d[a] * d[b]));
            Some((d.map(|v| p + th * v), j, g))
        }
        Law::Coulomb { c, phi, psi } => {
            let sf = psi / psi.hypot(1.0);
            let ap = if phi > 1e-9 { c / phi } else { f64::INFINITY };
            let big = s[0].abs().max(s[2].abs()).max(k);
            if (s[0] - s[2]) + (s[0] + s[2]) * sf - k <= 1e-10 * big {
                if s[0] <= ap + 1e-10 * big { return None; }
                return Some(under(ap, s, ONE));
            }
            // a plane: σ of i the larger, of j the smaller one
            let pl = |i: usize, j: usize, x: f64| -> V3 { let mut v = [0.0; 3]; v[i] = 1.0 + x; v[j] = x - 1.0; v };
            let de = |v: V3| -> V3 { let t = la * (v[0] + v[1] + v[2]); v.map(|x| t + 2.0 * mu * x) };
            let dt = |a: &V3, b: &V3| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
            let tol = 1e-9 * big;
            let (a, b) = (pl(0, 2, sf), de(pl(0, 2, sf)));
            let m = dt(&a, &b);
            let g = (dt(&a, &s) - k) / m;
            let o: V3 = std::array::from_fn(|i| s[i] - g * b[i]);
            if o[0] >= o[1] - tol && o[1] >= o[2] - tol {
                return Some(under(ap, o, std::array::from_fn(|i| std::array::from_fn(|j| ONE[i][j] - b[i] * a[j] / m))));
            }
            // an edge: two planes
            let (i, j) = if o[1] > o[0] { (1, 2) } else { (0, 1) };
            let (a2, b2) = (pl(i, j, sf), de(pl(i, j, sf)));
            let (m11, m12, m21, m22) = (m, dt(&a, &b2), dt(&a2, &b), dt(&a2, &b2));
            let dm = m11 * m22 - m12 * m21;
            let (f1, f2) = (dt(&a, &s) - k, dt(&a2, &s) - k);
            let (g1, g2) = ((m22 * f1 - m12 * f2) / dm, (m11 * f2 - m21 * f1) / dm);
            let o: V3 = std::array::from_fn(|i| s[i] - g1 * b[i] - g2 * b2[i]);
            if o[0] >= o[1] - tol && o[1] >= o[2] - tol {
                let r1: V3 = std::array::from_fn(|j| (m22 * a[j] - m12 * a2[j]) / dm);
                let r2: V3 = std::array::from_fn(|j| (m11 * a2[j] - m21 * a[j]) / dm);
                return Some(under(ap, o, std::array::from_fn(|i| std::array::from_fn(|j| ONE[i][j] - b[i] * r1[j] - b2[i] * r2[j]))));
            }
            let m = (s[0] + s[1] + s[2]) / 3.0;
            Some(([if sf < 1e-9 { m } else { (k / (2.0 * sf)).min(m) }.min(ap); 3], [[0.0; 3]; 3], 0.0))
        }
    }
}

/// A point that left the elastic state: the stress, the growth of the equivalent plastic strain, its principal frame (rows), dσ/dσtr
/// between the principal stresses, the stiffness of the shears 12, 23, 31 of this frame.
struct Hit { s: [f64; 6], al: f64, q: M3, j: M3, g: V3 }

/// The stress of the law at the elastic trial stress t; None – elastic.
fn hit(law: &Law, m: (f64, f64), al: f64, k: f64, t: &[f64; 6]) -> Option<Hit> {
    if let Law::Elastic = law { return None; }
    let (p, q) = eig3(t);
    let (s, j, da) = back(law, m, al, k, p)?;
    let g = std::array::from_fn(|i| {
        let k = (i + 1) % 3;
        let d = p[i] - p[k];
        if d.abs() > 1e-7 * (p[0].abs() + p[2].abs()) { m.1 * (s[i] - s[k]) / d } else { m.1 * (j[i][i] - j[i][k]).max(0.0) }
    });
    let mut o = [0.0; 6];
    for (n, (a, b)) in VO.into_iter().enumerate() { o[n] = (0..3).map(|i| s[i] * q[i][a] * q[i][b]).sum(); }
    Some(Hit { s: o, al: da, q, j, g })
}
/// The stress within the law at the trial stress t, the strength of the planes agreeing with it.
fn within(law: &Law, m: (f64, f64), al: f64, t: &[f64; 6]) -> [f64; 6] {
    let mut s = *t;
    for _ in 0..if law.own() { 30 } else { 1 } { s = hit(law, m, al, law.at(sum13(&s)), t).map_or(*t, |h| h.s); }
    s
}
fn sum13(s: &[f64; 6]) -> f64 { let p = eig3(s).0; p[0] + p[2] }
const VO: [(usize, usize); 6] = [(0, 0), (1, 1), (2, 2), (0, 1), (1, 2), (2, 0)];

/// The matrix of strains γ to the frame q (rows): ε′ = T ε; stresses back: σ = Tᵀ σ′.
fn turn(q: &M3) -> Sq<6> {
    std::array::from_fn(|r| {
        let (a, b) = VO[r];
        std::array::from_fn(|c| {
            let (i, j) = VO[c];
            if r < 3 { q[a][i] * q[a][j] } else if c < 3 { 2.0 * q[a][i] * q[b][i] } else { q[a][i] * q[b][j] + q[a][j] * q[b][i] }
        })
    })
}
fn global(q: &M3, n: &M3, g: &V3) -> Sq<6> {
    let t = turn(q);
    let mut l = [[0.0; 6]; 6];
    for i in 0..3 { for j in 0..3 { l[i][j] = n[i][j]; } l[i + 3][i + 3] = g[i]; }
    let mut o = [[0.0; 6]; 6];
    for i in 0..6 { for j in 0..6 { if l[i][j] != 0.0 { for r in 0..6 { let x = t[i][r] * l[i][j]; for c in 0..6 { o[r][c] += x * t[j][c]; } } } } }
    o
}

impl Hit {
    /// De − the tangent, global.
    fn loss(&self, (la, mu): (f64, f64)) -> Sq<6> {
        // J · De of the principal directions
        let n: M3 = std::array::from_fn(|i| { let s: f64 = self.j[i].iter().sum(); std::array::from_fn(|k| la * s + 2.0 * mu * self.j[i][k]) });
        self.less((la, mu), &n, &self.g)
    }
    fn less(&self, (la, mu): (f64, f64), n: &M3, g: &V3) -> Sq<6> {
        let d: M3 = std::array::from_fn(|i| std::array::from_fn(|k| la + 2.0 * mu * ONE[i][k] - n[i][k]));
        global(&self.q, &d, &g.map(|v| mu - v))
    }
    /// De − the symmetric positive definite matrix guiding GMRES: the symmetric part of the tangent, against the elastic one between lo and 1.
    fn guide(&self, (la, mu): (f64, f64), lo: f64) -> Sq<6> {
        let (a, b) = ((3.0 * la + 2.0 * mu).sqrt(), (2.0 * mu).sqrt());
        // De^½ = a·1/3 + b·(I − 1/3); De^-½ · sym(J De) · De^-½ = sym(De^-½ J De^½)
        let r = |x: f64, y: f64| -> M3 { std::array::from_fn(|i| std::array::from_fn(|j| (x - y) / 3.0 + y * ONE[i][j])) };
        let mm = |p: &M3, q: &M3| -> M3 { std::array::from_fn(|i| std::array::from_fn(|j| (0..3).map(|k| p[i][k] * q[k][j]).sum())) };
        let w = r(a, b);
        let c = mm(&mm(&r(1.0 / a, 1.0 / b), &self.j), &w);
        let (l, v) = eig3(&[c[0][0], c[1][1], c[2][2], 0.5 * (c[0][1] + c[1][0]), 0.5 * (c[1][2] + c[2][1]), 0.5 * (c[0][2] + c[2][0])]);
        let c: M3 = std::array::from_fn(|i| std::array::from_fn(|j| (0..3).map(|k| l[k].clamp(lo, 1.0) * v[k][i] * v[k][j]).sum()));
        self.less((la, mu), &mm(&mm(&w, &c), &w), &self.g.map(|g| g.clamp(lo * mu, mu)))
    }
}

/// The displacements the elements strain from: those of the moment they came, on[n − 1] – of the number n of an element (0 – from the start).
#[derive(Default)]
struct Past { on: Vec<Vec<f64>>, t: Vec<u16>, s: Vec<u16>, b: Vec<u16>, j: Vec<u16> }
impl Past {
    fn of<'a>(&'a self, v: &[u16], e: usize) -> Option<&'a [f64]> { match v.get(e) { Some(&n) if n > 0 => Some(&self.on[n as usize - 1]), _ => None } }
    fn tet(&self, m: &Fem, e: usize, u: &[f64]) -> [V3; 10] {
        let mut o = m.tet_u(e, u);
        if let Some(p) = self.of(&self.t, e) { let q = m.tet_u(e, p); for n in 0..10 { for c in 0..3 { o[n][c] -= q[n][c]; } } }
        o
    }
    fn bar(&self, m: &Fem, b: usize, u: &[f64]) -> [f64; 12] {
        let mut o = m.bar_u(b, u);
        if let Some(p) = self.of(&self.b, b) { let q = m.bar_u(b, p); for c in 0..12 { o[c] -= q[c]; } }
        o
    }
}

/// A stage of construction: which bars, shells, solids, joints, contacts are there; the bonds (0 – none: no joint, 1 – no strength, 2 – there); the
/// supports, the whole load (f0 without the bar loads, fl – their equivalent end loads), the force the bars are tensioned to (NaN – not in this stage).
pub struct Phase { pub bars: Vec<bool>, pub shells: Vec<bool>, pub tets: Vec<bool>, pub joints: Vec<bool>, pub bonds: Vec<u8>, pub touch: Vec<bool>, pub fix: Vec<bool>,
                   pub spring: Vec<f64>, pub f0: Vec<f64>, pub fl: Vec<[f64; 12]>, pub pull: Vec<f64>, pub warm: Option<Warm>, /// the displacements counted from the start of this stage
                   pub zero: bool }
/// The free strains at the start and at the end of a stage, the forces of the elastic model holding them (Fem::warm_force).
type Held = (Vec<f64>, Vec<[f64; 12]>, Vec<[f64; 8]>, Vec<[f64; 60]>);
struct Heat { w: (Warm, Warm), a: Held, b: Held }
impl Heat {
    fn now<'a, const N: usize>(&self, lam: f64, a: &'a [[f64; N]], b: &'a [[f64; N]]) -> impl Iterator<Item = f64> + 'a { let k = lam.min(1.0); a.iter().flatten().zip(b.iter().flatten()).map(move |(a, b)| a + k * (b - a)) }
    fn free(&self, lam: f64) -> Vec<f64> { let k = lam.min(1.0); self.a.0.iter().zip(&self.b.0).map(|(a, b)| a + k * (b - a)).collect() }
}
/// A stage with parts nothing holds: (the number of the stage, Fem::rigid_free).
pub type Loose = (usize, Vec<(usize, V3, Vec<([f64; 6], f64)>)>);

/// A solid with a law: its number, the gradients and the weights of its points, the state kept: plastic strains, their equivalent.
#[derive(Clone)]
struct Pt { g: Dn, w: f64, ep: [f64; 6], al: f64, /// the free strain now
            et: f64 }
/// big – with large displacements.
#[derive(Clone)]
struct Tet { big: bool, e: usize, law: Law, m: (f64, f64), p: [Pt; 4] }
/// A bar with a limited axial force: the stiffness, the limits of the force, the elongation kept (plastic).
/// pull – being tensioned: the force at the start of the stage, at its end, the elongation at the start.
#[derive(Clone)]
struct Axis { b: usize, k: f64, lo: f64, hi: f64, slack: f64, yields: bool, dp: f64, gone: bool, pull: Option<V3>, /// the free elongation now
              dt: f64 }
/// The part of its stiffness a bar being tensioned keeps.
const PULLED: f64 = 1e-6;

impl Axis {
    /// The force at the elongation d (at – the part of the stage done), is it on a limit.
    fn force(&self, d: f64, at: f64) -> (f64, u8) {
        if let Some([a, b, d0]) = self.pull { return (a + (b - a) * at + PULLED * self.k * (d - d0), EL); }
        let n = self.k * (d - self.dp);
        if self.slack * n < 0.0 { (0.0, SLACK) } else if self.yields && n > self.hi { (self.hi, YIELD) } else if self.yields && n < self.lo { (self.lo, YIELD) } else { (n, EL) }
    }
}

/// The gradient of the position F at a point of a solid.
fn grad_f(g: &Dn, u: &[V3; 10]) -> Sq<3> {
    std::array::from_fn(|i| std::array::from_fn(|j| (i == j) as u8 as f64 + (0..10).map(|n| u[n][i] * g[n][j]).sum::<f64>()))
}
/// The strains of Green (γ as engineering strains).
fn green(f: &Sq<3>) -> [f64; 6] {
    let c = |i: usize, j: usize| f[0][i] * f[0][j] + f[1][i] * f[1][j] + f[2][i] * f[2][j];
    [0.5 * (c(0, 0) - 1.0), 0.5 * (c(1, 1) - 1.0), 0.5 * (c(2, 2) - 1.0), c(0, 1), c(1, 2), c(2, 0)]
}
/// The true stress of the second Piola–Kirchhoff one: F S Fᵀ / det F.
fn cauchy(f: &Sq<3>, s: &[f64; 6]) -> [f64; 6] {
    let sm = [[s[0], s[3], s[5]], [s[3], s[1], s[4]], [s[5], s[4], s[2]]];
    let a: Sq<3> = std::array::from_fn(|i| std::array::from_fn(|j| (0..3).map(|k| f[i][k] * sm[k][j]).sum()));
    let j = f[0][0] * (f[1][1] * f[2][2] - f[1][2] * f[2][1]) - f[0][1] * (f[1][0] * f[2][2] - f[1][2] * f[2][0]) + f[0][2] * (f[1][0] * f[2][1] - f[1][1] * f[2][0]);
    VO.map(|(r, c)| (0..3).map(|k| a[r][k] * f[c][k]).sum::<f64>() / j)
}

/// The bars and shells that yield: the sections of fibres, per bar the number of its section, its hinges (rel); per shell the yield strength (0 – elastic)
/// and the hardening; large – large displacements of the whole model.
#[derive(Default)]
pub struct Flex { pub large: bool, pub secs: Vec<Section>, pub bars: Vec<Option<usize>>, pub rel: Vec<[f64; 12]>, pub shells: Vec<[f64; 2]> }

pub const NC: usize = 12;
/// The bond of a half of a bar element, or the bearing of its end (base): the joint (its solid node 0, bar node 1), the direction t – along the bar
/// (base: out of its end), the area a, the elastic stiffness k [kPa/m], the strength c + f · the pressure on the bar (red – divided by F),
/// times the curve: (the plastic slip, the part of the strength) – linear between the points, constant after the last one.
#[derive(Clone)]
pub struct Bond { pub j: usize, pub t: V3, pub a: f64, pub k: f64, pub c: f64, pub f: f64, pub red: bool, pub base: bool, pub curve: [(f64, f64); NC] }
/// off – the solid beside it is not there (no strength), s0 – the slip of the moment the bar came.
#[derive(Clone)]
struct Slip { b: Bond, n: [usize; 2], around: Vec<u32>, tm: f64, sp: f64, al: f64, off: bool, s0: f64 }
/// The stress, the tangent stiffness, the plastic slip, its growth.
struct Hold { s: f64, k: f64, sp: f64, da: f64 }

impl Slip {
    /// The bond at the slip s, the strength / fr; None – elastic (no slip kept).
    fn hold(&self, s: f64, fr: f64) -> Option<Hold> {
        if self.off { return Some(Hold { s: 0.0, k: 0.0, sp: self.sp, da: 0.0 }); }
        let (k, tm) = (self.b.k, if self.b.red { self.tm / fr } else { self.tm });
        let t = k * (s - self.sp);
        if self.b.base {
            return if t < 0.0 { Some(Hold { s: 0.0, k: 0.0, sp: self.sp, da: 0.0 }) } else if t > tm { Some(Hold { s: tm, k: 0.0, sp: s - tm / k, da: s - tm / k - self.sp }) }
                else if self.sp != 0.0 { Some(Hold { s: t, k, sp: self.sp, da: 0.0 }) } else { None };
        }
        let c = &self.b.curve;
        let at = |al: f64| { let i = (1..NC).find(|&i| c[i].0 >= al).unwrap_or(NC - 1);
                             if al >= c[NC - 1].0 || c[i].0 <= c[i - 1].0 { c[i].1 } else { c[i - 1].1 + (c[i].1 - c[i - 1].1) * (al - c[i - 1].0) / (c[i].0 - c[i - 1].0) } };
        if t.abs() <= tm * at(self.al) * (1.0 + 1e-12) { return (self.sp != 0.0).then_some(Hold { s: t, k, sp: self.sp, da: 0.0 }); }
        // |t| − k Δ = tm · curve(al + Δ): the first piece where the curve is met
        let g = |al: f64| t.abs() - k * (al - self.al) - tm * at(al);
        let mut a = self.al;
        for i in 1..NC {
            if c[i].0 <= a { continue; }
            if g(c[i].0) <= 0.0 {
                let h = tm * (at(c[i].0) - at(a)) / (c[i].0 - a);
                let d = g(a) / (k + h).max(1e-9 * k);
                let s_ = tm * at(a) + h * d;
                let da = a + d - self.al;
                return Some(Hold { s: s_ * t.signum(), k: k * h / (k + h).max(1e-9 * k), sp: self.sp + da * t.signum(), da });
            }
            a = c[i].0;
        }
        let r = tm * c[NC - 1].1;
        let da = (t.abs() - r) / k;
        Some(Hold { s: r * t.signum(), k: 0.0, sp: self.sp + da * t.signum(), da })
    }
    fn slip(&self, u: &[f64]) -> f64 { self.rate(u) - self.s0 }
    fn rate(&self, u: &[f64]) -> f64 { (0..3).map(|c| self.b.t[c] * (u[6 * self.n[1] + c] - u[6 * self.n[0] + c])).sum() }
    /// v += the force x along the bar on its node, −x on the solid.
    fn put(&self, v: &mut [f64], x: f64) { for c in 0..3 { v[6 * self.n[1] + c] += x * self.b.t[c]; v[6 * self.n[0] + c] -= x * self.b.t[c]; } }
    /// The elastic force less the true one.
    fn missing(&self, u: &[f64], fr: f64) -> f64 { let s = self.slip(u); self.hold(s, fr).map_or(0.0, |h| self.b.a * (self.b.k * s - h.s)) }
}
/// The law of a contact: the coefficient of friction, the gap; per point the slip kept and the limit of the shear.
/// Coulomb's friction is not associated either (sliding does not lift): the balance is found with the limits fixed – a problem with an energy to be
/// least – and the limits follow the pressure after every step (balance, agree).
const LEFT_N: f64 = 1e-4;
const LEFT_T: f64 = 1e-4;
const FREE: Sq<3> = [[0.0; 3]; 3];
/// d0 – the jump of the moment the parts came together.
#[derive(Clone)]
struct Rub { mu: f64, gap: f64, sp: [[f64; 2]; TQ], m: [f64; TQ], d0: [V3; TQ] }
impl Rub {
    /// The stresses at the jump d (the normal one, tension positive), their derivatives; is the elastic layer whole.
    fn at(&self, t: &Touch, p: usize, d: &V3) -> (V3, Sq<3>, bool) {
        if t.kn == 0.0 { return ([0.0; 3], FREE, true); }
        let n = t.kn * (d[0] + self.gap);
        let (n, kn) = if n > 0.0 { (0.0, 0.0) } else { (n, t.kn) };
        let s = [t.kt * (d[1] - self.sp[p][0]), t.kt * (d[2] - self.sp[p][1])];
        let (l, m) = (s[0].hypot(s[1]), self.m[p]);
        if l <= m * (1.0 + 1e-12) || l == 0.0 && kn != 0.0 { return ([n, s[0], s[1]], [[kn, 0.0, 0.0], [0.0, t.kt, 0.0], [0.0, 0.0, t.kt]], kn != 0.0); }
        let l = l.max(1e-300);
        let (e, r) = ([s[0] / l, s[1] / l], t.kt * m / l);
        ([n, m * e[0], m * e[1]], [[kn, 0.0, 0.0], [0.0, r * (1.0 - e[0] * e[0]), -r * e[0] * e[1]], [0.0, -r * e[0] * e[1], r * (1.0 - e[1] * e[1])]], false)
    }
    /// The jump since the parts came together.
    fn jump(&self, t: &Touch, p: usize, u: &[f64], f: &[f64; 6]) -> V3 { let d = t.jump(u, f); std::array::from_fn(|c| d[c] - self.d0[p][c]) }
    /// The limit of the shear at the jump d, the strength / fr.
    fn limit(&self, t: &Touch, d: &V3, fr: f64) -> f64 {
        let n = t.kn * (d[0] + self.gap);
        (-self.mu * n / fr).max(0.0)
    }
}
/// The connections off their elastic state: (number, the stiffness lost) of the bars (axes) and of the bonds.
#[derive(Default)]
struct Soft { bars: Vec<(usize, f64)>, bonds: Vec<(usize, f64)>, touch: Vec<(usize, Box<[Sq<3>; TQ]>)> }

/// lam_max – the load factor to go to (at least 1), fs – reduce the strength afterwards, tol – the relative unbalanced force, acc – the
/// smallest step (the accuracy of the collapse load, of F).
#[derive(Clone, Copy)]
pub struct Par { pub lam_max: f64, pub fs: bool, pub tol: f64, pub acc: f64 }

/// Called with (λ, F, the points yielding).
pub type Report<'a> = &'a mut dyn FnMut(f64, f64, usize) -> Result<(), String>;

/// The results at the full load (or the last equilibrium below it) – lam; lam_u, fs – the last equilibrium of all (fs 0 – not looked for), pu – the
/// equivalent plastic strains there; over – no collapse up to the end; uc – the displacements of the collapse (their growth beyond the last equilibrium); s – the stresses at the nodes of the solids, pe – the equivalent plastic strain there; steps – (λ, F, the largest displacement, the
/// points yielding, iterations).
pub struct Out {
    pub u: Vec<f64>, pub r: Vec<f64>, pub f: Vec<[f64; 12]>, pub sh: Vec<[f64; 8]>, pub s: Vec<[f64; 60]>, pub pe: Vec<[f64; 10]>, pub lam: f64, pub fs: f64,
    pub over: bool, pub uc: Vec<f64>, pub state: Vec<u8>, pub gone: Vec<bool>, pub events: Vec<Event>, pub load: Vec<f64>, pub steps: Vec<(f64, f64, f64, usize, usize)>,
    pub lam_el: f64, pub factors: usize, pub lam_u: f64, pub pu: Vec<[f64; 10]>,
    /// per bond: the slip, the stress, the strength, the plastic slip summed; the same at the last equilibrium of all
    pub bonds: Vec<[f64; 4]>, pub bonds_u: Vec<[f64; 4]>,
    /// per contact at the six nodes: the pressure, the shear, the opening, the slip; then the mean pressure, shear, the share of the area
    /// pressed, sliding; the same at the last equilibrium of all
    pub touch: Vec<[f64; 28]>, pub touch_u: Vec<[f64; 28]>,
    /// the faces of the yielding shells, bars at λ; at the last equilibrium of all; lost – the stability was lost (large displacements)
    pub faces: Faces, pub faces_u: Faces, pub lost: bool,
    /// the displacements the stage is counted from (stages)
    pub from: Vec<f64>,
}
#[derive(Default)]
pub struct Faces { /// per shell that has yielded (else NaN): the stresses x y xy and the plastic strain of the lower, of the upper face
                   pub shells: Vec<[f64; 8]>, /// per bar of fibres (else NaN): the least, the largest stress of both ends, the largest plastic strain
                   pub bars: Vec<[f64; 5]> }
impl Out { pub fn collapsed(&self) -> bool { self.lam < 1.0 - 1e-9 } }

const MAX_IT: usize = 25;
const MAX_OWN: usize = 150;                                  // the iterations with ψ ≠ φ; without a better balance for STALL of them – the end
const STALL: usize = 12;
const KRY: usize = 60;                                       // the most steps of GMRES in one iteration
const TIRED: usize = 14;                                     // more steps of GMRES – the guiding matrix factorised again
const F_MAX: f64 = 20.0;
const MAX_BIG: usize = 40;                                   // the iterations with large displacements (Newton's method, then with a line search)
const PLAIN: usize = 14;
/// A jump to another shape (snap-through)? The displacements of a step so many times larger than expected and this part of the size of the model: the step
/// is repeated shorter – a jump stays as large, a growth that only got faster falls (below the third number).
const JUMP: (f64, f64, f64) = (3.0, 1e-3, 0.75);

pub struct Sim<'a> {
    /// f1 – the whole load, fa – that at the start of the stage; fl, fla – the same of the bars
    m: &'a mut Fem, f1: Vec<f64>, fa: Vec<f64>, fl: Vec<[f64; 12]>, fla: Vec<[f64; 12]>, tets: Vec<Tet>, axes: Vec<Axis>, slips: Vec<Slip>, rubs: Vec<Rub>,
    /// the matrix of the elastic model
    k0: Vec<f64>,
    fnorm: f64, tired: bool, factors: usize, size: f64,
    /// the strength of the planes of every point (Law::at), any point with ψ ≠ φ
    ks: Vec<f64>, own: bool,
    /// the part of the stage done (tensioned bars); the stages: what the elements strain from, its forces – of the elements, of the springs
    at: f64, past: Past, zero: Vec<f64>, off: Vec<f64>, offs: Vec<f64>,
    /// the load factor now; the elements with an own tangent (bars, shells), all the elements with large displacements; the matrix with their tangents,
    /// the first one; the nodes with a moment as a load; was the last equilibrium found unstable
    lam: f64, big: bool, cb: Vec<CBar>, cs: Vec<CShell>, kt: Vec<f64>, ke: Vec<f64>, turned: Vec<usize>, lost: bool, heat: Option<Box<Heat>>,
}

/// The model with everything there (stages).
struct Whole<'a> { kl: Vec<Sq<12>>, sp: Vec<ShellP>, tm: Vec<(f64, f64)>, jk: Vec<Sq<6>>, touch: Vec<(f64, f64)>, area: Vec<f64>, laws: &'a [Law] }

/// The state of all the points at a displacement.
/// cells – the points of the bars and shells yielding.
struct State { hits: Vec<Option<Box<Hit>>>, r: Vec<f64>, res: f64, cells: usize }

fn dotp(a: &[f64], b: &[f64]) -> f64 { a.iter().zip(b).map(|(x, y)| x * y).sum() }
fn axpy(y: &mut [f64], a: f64, x: &[f64]) { y.iter_mut().zip(x).for_each(|(y, x)| *y += a * x); }

impl<'a> Sim<'a> {
    /// f0 – the load without the bar loads (λ = 1), fl – the equivalent local end loads of the bars, laws – per solid.
    #[allow(clippy::too_many_arguments)]
    pub fn run(m: &'a mut Fem, f0: &[f64], fl: &[[f64; 12]], laws: &[Law], nl: &[Nl], bonds: &[Bond], touch: &[[f64; 2]], flex: &Flex, warm: Option<&Warm>, par: Par, report: Report<'_>) -> Result<Out, String> {
        let kept = (m.kl.clone(), m.sp.clone(), m.tm.clone());
        let o = Sim::one(m, f0, fl, laws, nl, bonds, touch, flex, warm, par, report);
        (m.kl, m.sp, m.tm) = kept;
        o
    }
    #[allow(clippy::too_many_arguments)]
    fn one(m: &mut Fem, f0: &[f64], fl: &[[f64; 12]], laws: &[Law], nl: &[Nl], bonds: &[Bond], touch: &[[f64; 2]], flex: &Flex, warm: Option<&Warm>, par: Par, report: Report<'_>) -> Result<Out, String> {
        let nf = warm.map_or(0.0, |w| m.warm_norm(w));
        let mut s = Sim::new(m, laws, nl, bonds, touch, &[], flex);
        s.k0 = s.m.values();
        { let kl = &s.m.kl; s.m.add_bars(&mut s.k0, |b| Some(kl[b])); }
        s.set_load(f0, fl);
        s.warm(warm);
        s.fnorm = if f0.iter().all(|v| *v == 0.0) && fl.iter().flatten().all(|v| *v == 0.0) && nf > 0.0 { nf } else { s.fnorm.max(nf) };
        let mut x = vec![0.0; s.m.pat.n];
        s.first_factor(&x)?;
        s.go(&mut x, par, false, report)
    }

    /// The stages of construction one after another, each from the state the previous one ended in; the results after every stage (the last one may
    /// be a collapse), a stage with loose parts. The model m – with the supports common to all the stages. report(stage, λ, F, points yielding).
    #[allow(clippy::too_many_arguments, clippy::type_complexity)]
    pub fn stages(m: &'a mut Fem, phases: &[Phase], laws: &[Law], nl: &[Nl], bonds: &[Bond], touch: &[[f64; 2]], flex: &Flex, par: Par,
                  report: &mut dyn FnMut(usize, f64, f64, usize) -> Result<(), String>) -> Result<(Vec<Out>, Option<Loose>), String> {
        let pulled: Vec<bool> = (0..nl.len()).map(|b| phases.iter().any(|p| p.pull[b].is_finite())).collect();
        let nf: Vec<f64> = phases.iter().map(|p| p.warm.as_ref().map_or(0.0, |w| m.warm_norm(w))).collect();
        let mut s = Sim::new(m, laws, nl, bonds, touch, &pulled, flex);
        let full = Whole { kl: s.m.kl.clone(), sp: s.m.sp.clone(), tm: s.m.tm.clone(), jk: s.m.jk.clone(), touch: s.m.touch.iter().map(|t| (t.kn, t.kt)).collect(), area: bonds.iter().map(|b| b.a).collect(), laws };
        let mut x = vec![0.0; s.m.pat.n];
        let mut out = Vec::new();
        let mut most = 0.0f64;
        for (n, p) in phases.iter().enumerate() {
            let free = s.enter(&mut x, p, if n > 0 { Some(&phases[n - 1]) } else { None }, &full);
            if !free.is_empty() { return Ok((out, Some((n, free)))); }
            // (a stage that takes everything away: measured by what acted before it)
            s.fnorm = s.fnorm.max(nf[..=n].iter().fold(0.0, |a: f64, b| a.max(*b))).max(1e-3 * most);
            most = most.max(s.fnorm);
            s.first_factor(&x)?;
            s.tired = s.axes.iter().any(|a| a.pull.is_some());
            let mut o = s.go(&mut x, par, true, &mut |a, b, c| report(n, a, b, c))?;
            let end = o.collapsed();
            o.from = if s.zero.is_empty() { Vec::new() } else { s.spread(&s.zero) };
            out.push(o);
            if end { break; }
            s.lock(&x);
        }
        Ok((out, None))
    }

    fn new(m: &'a mut Fem, laws: &[Law], nl: &[Nl], bonds: &[Bond], touch: &[[f64; 2]], pulled: &[bool], flex: &Flex) -> Sim<'a> {
        let tb = tab();
        let big = flex.large;
        let tets = (0..m.tn.len()).into_par_iter().filter(|&e| big || !matches!(laws[e], Law::Elastic)).map(|e| {
            let x = m.tet_x(e);
            Tet { big, e, law: laws[e], m: m.tm[e], p: std::array::from_fn(|q| { let (g, d) = tet_grad(&x, &tb.gp[q]); Pt { g, w: d / 24.0, ep: [0.0; 6], al: 0.0, et: 0.0 } }) }
        }).collect();
        let axes: Vec<Axis> = nl.iter().enumerate().filter(|(b, n)| n.one_way() != 0.0 || n.lim[0] > 0.0 || n.lim[1] > 0.0 || pulled.get(*b) == Some(&true)).map(|(b, n)| Axis {
            b, k: m.kl[b][0][0], lo: if n.lim[1] > 0.0 { -n.lim[1] } else { f64::NEG_INFINITY }, hi: if n.lim[0] > 0.0 { n.lim[0] } else { f64::INFINITY },
            slack: n.one_way(), yields: n.yields, dp: 0.0, gone: false, pull: None, dt: 0.0 }).collect();
        let size = m.size();
        let mut near: std::collections::HashMap<u32, Vec<u32>> = bonds.iter().filter(|b| b.f > 0.0).map(|b| (m.jn[b.j][0], Vec::new())).collect();
        if !near.is_empty() { for (e, n) in m.tn.iter().enumerate() { for i in n { if let Some(v) = near.get_mut(i) { v.push(e as u32); } } } }
        let slips = bonds.iter().map(|b| { let n = m.jn[b.j]; Slip { b: b.clone(), n: n.map(|i| i as usize), around: near.get(&n[0]).cloned().unwrap_or_default(), tm: b.c, sp: 0.0, al: 0.0, off: false, s0: 0.0 } }).collect();
        // the bars and shells with an own tangent – out of the elastic model
        let limited: std::collections::HashMap<usize, usize> = axes.iter().enumerate().map(|(i, a)| (a.b, i)).collect();
        let fib = |b: usize| flex.bars.get(b).copied().flatten().filter(|_| !limited.contains_key(&b));
        let cb: Vec<CBar> = (0..m.bars.len()).filter(|&b| big || fib(b).is_some()).map(|b| CBar { b, on: true, kl: m.kl[b], hc: m.hc[b].clone(), d0: [0.0; 12], law: match (fib(b), limited.get(&b)) {
            (Some(s), _) => BarLaw::Fibre(Box::new(Fibre::new(flex.secs[s].clone(), flex.rel.get(b).copied()))),
            (_, Some(&i)) => BarLaw::Axis(i),
            _ => BarLaw::Elastic } }).collect();
        let ys = |e: usize| flex.shells.get(e).filter(|v| v[0] > 0.0).map(|v| Layers::new(v[0], v[1]));
        let cs: Vec<CShell> = (0..m.sn.len()).into_par_iter().filter(|&e| big || ys(e).is_some()).map(|e| CShell::new(m, e, ys(e))).collect();
        for c in &cb { m.kl[c.b] = [[0.0; 12]; 12]; }
        for c in &cs { m.sp[c.e].e = 0.0; }
        if big { for t in m.tm.iter_mut() { *t = (0.0, 0.0); } }
        let mut s = Sim { m, f1: Vec::new(), fa: Vec::new(), fl: Vec::new(), fla: Vec::new(), tets, axes, slips, rubs: touch.iter().map(|t| Rub { mu: t[0], gap: t[1], sp: [[0.0; 2]; TQ], m: [0.0; TQ], d0: [[0.0; 3]; TQ] }).collect(), k0: Vec::new(), fnorm: 1.0, tired: false, factors: 0, size, ks: Vec::new(), own: false,
                          at: 1.0, past: Past::default(), zero: Vec::new(), off: Vec::new(), offs: Vec::new(), lam: 0.0, big, cb, cs, kt: Vec::new(), ke: Vec::new(), turned: Vec::new(), lost: false, heat: None };
        s.own = s.tets.iter().any(|t| t.law.own()) || !s.rubs.is_empty();
        s.ks = s.tets.iter().flat_map(|t| [t.law.at(0.0); 4]).collect();
        s
    }
    fn first_factor(&mut self, x: &[f64]) -> Result<(), String> {
        if self.cells() {
            let st = self.state(x, &vec![0.0; x.len()], 1.0);
            self.tangent(x, &st, 1.0);
            self.ke = self.kt.clone();
        }
        let mut v = self.base().clone();
        self.m.stabilise(&mut v, false);
        self.factors += 1;
        self.tired = false;
        if self.m.factor(&v)? { Ok(()) } else { Err(MECH.into()) }
    }
    /// The free strains at the end of the stage; those before – at its start.
    fn warm(&mut self, w: Option<&Warm>) {
        let was = self.heat.take().map(|h| h.w.1);
        if w.is_some() || was.is_some() {
            let zero = || Warm { b: vec![[0.0; 12]; self.m.bars.len()], s: vec![[0.0; 24]; self.m.sn.len()], t: vec![[0.0; 10]; self.m.tn.len()] };
            let w = (was.unwrap_or_else(zero), w.cloned().unwrap_or_else(zero));
            self.heat = Some(Box::new(Heat { a: self.m.warm_force(&w.0), b: self.m.warm_force(&w.1), w }));
        }
        self.set_lam(0.0);
    }
    /// The part of the load: the free strains of the elements follow it (up to the whole one).
    fn set_lam(&mut self, lam: f64) {
        self.lam = lam;
        let Some(h) = &self.heat else { return };
        let k = lam.min(1.0);
        let at = |a: f64, b: f64| a + k * (b - a);
        self.tets.par_iter_mut().for_each(|t| { let (a, b) = (&h.w.0.t[t.e], &h.w.1.t[t.e]); for q in 0..4 { t.p[q].et = (0..10).map(|n| tab().n[q][n] * at(a[n], b[n])).sum(); } });
        for a in &mut self.axes { a.dt = at(h.w.0.b[a.b][6], h.w.1.b[a.b][6]); }
        for c in &mut self.cb { c.d0 = std::array::from_fn(|i| at(h.w.0.b[c.b][i], h.w.1.b[c.b][i])); }
        for c in &mut self.cs { c.d0 = std::array::from_fn(|i| at(h.w.0.s[c.e][i], h.w.1.s[c.e][i])); }
    }
    fn cells(&self) -> bool { self.big || !self.cb.is_empty() || !self.cs.is_empty() }
    /// The matrix of the elastic model with the tangents of the elements that have an own one.
    fn base(&self) -> &Vec<f64> { if self.cells() { &self.kt } else { &self.k0 } }
    /// The whole load from nothing (one stage).
    fn set_load(&mut self, f0: &[f64], fl: &[[f64; 12]]) {
        self.f1 = f0.to_vec();
        self.fl = fl.to_vec();
        for b in 0..fl.len() { if fl[b] != [0.0; 12] { self.m.bar_add(&mut self.f1, b, &fl[b], 1.0); } }
        self.fa = vec![0.0; f0.len()];
        self.fla = vec![[0.0; 12]; fl.len()];
        let f: Vec<f64> = self.m.pat.free.iter().map(|&d| self.f1[d as usize]).collect();
        self.fnorm = dotp(&f, &f).sqrt();
        if self.fnorm == 0.0 { self.fnorm = 1.0; }
        if self.big { self.turned = (0..f0.len() / 6).filter(|&n| self.f1[6 * n + 3..6 * n + 6].iter().any(|&v| v != 0.0)).collect(); }
    }

    /// The displacements of the nodes of a bar, a shell since it came.
    fn bar12(&self, b: usize, u: &[f64]) -> [f64; 12] {
        let w = self.past.of(&self.past.b, b);
        std::array::from_fn(|i| { let d = 6 * self.m.bn[b][i / 6] as usize + i % 6; u[d] - w.map_or(0.0, |w| w[d]) })
    }
    fn shell24(&self, e: usize, u: &[f64]) -> [f64; 24] {
        let mut o = self.m.shell_u(e, u);
        if let Some(w) = self.past.of(&self.past.s, e) { let w = self.m.shell_u(e, w); for c in 0..24 { o[c] -= w[c]; } }
        o
    }
    /// The equivalent end loads of a bar now.
    fn span(&self, b: usize) -> [f64; 12] {
        if self.fl.is_empty() { return [0.0; 12]; }
        let was = (1.0 - self.lam).max(0.0);
        std::array::from_fn(|c| self.fl[b][c] * self.lam + self.fla[b][c] * was)
    }
    /// The force of a bar with limits at the elongation d, its stiffness.
    fn axis(&self, i: usize, d: f64) -> (f64, f64) {
        let a = &self.axes[i];
        if a.gone { return (0.0, 0.0); }
        let (n, s) = a.force(d, self.at);
        (n, if a.pull.is_some() { PULLED * a.k } else if s == EL { a.k } else { 0.0 })
    }
    fn eval_bar(&self, c: &CBar, u: &[f64], red: f64, tan: bool) -> Ev<12> {
        c.eval(self.m, self.big, &self.bar12(c.b, u), &self.span(c.b), red, &|i, d| self.axis(i, d), tan)
    }
    /// v += s · the forces of the bars and shells with an own tangent; the points yielding, None – a state not found.
    fn push(&self, v: &mut [f64], s: f64, u: &[f64], red: f64) -> Option<usize> {
        let (mut n, mut ok) = (0, true);
        let b: Vec<Ev<12>> = self.cb.par_iter().with_min_len(16).filter(|c| c.on).map(|c| self.eval_bar(c, u, red, false)).collect();
        for (c, e) in self.cb.iter().filter(|c| c.on).zip(&b) {
            n += e.hits;
            ok &= e.ok;
            for (a, &i) in self.m.bn[c.b].iter().enumerate() { for d in 0..6 { v[6 * i as usize + d] += s * e.f[6 * a + d]; } }
        }
        let b: Vec<([f64; 24], usize, bool)> = self.cs.par_iter().with_min_len(16).filter(|c| c.on).map(|c| { let e = c.eval(self.m, self.big, &self.shell24(c.e, u), red, false); (e.f, e.hits, e.ok) }).collect();
        for (c, e) in self.cs.iter().filter(|c| c.on).zip(&b) {
            n += e.1;
            ok &= e.2;
            for (a, &i) in shell_nodes(&self.m.sn[c.e]).iter().enumerate() { for d in 0..6 { v[6 * i as usize + d] += s * e.0[6 * a + d]; } }
        }
        ok.then_some(n)
    }
    /// The matrix with the tangents of the elements that have an own one at the state (self.kt).
    fn tangent(&mut self, x: &[f64], st: &State, red: f64) {
        let _s = stage("sim: tangents");
        let u = self.spread(x);
        let mut v = std::mem::take(&mut self.kt);
        v.clone_from(&self.k0);
        const CH: usize = 4096;
        for c in self.cb.chunks(CH) {
            let k: Vec<(usize, Box<Sq<12>>)> = c.par_iter().with_min_len(8).filter(|c| c.on).map(|c| (c.b, self.eval_bar(c, &u, red, true).k.unwrap())).collect();
            self.m.pat.scatter(&mut v, k.len(), 6, |e| &self.m.bn[k[e].0][..], |e, a, b, r, c| k[e].1[6 * a + r][6 * b + c]);
        }
        for c in self.cs.chunks(CH) {
            let k: Vec<(usize, Box<Sq<24>>)> = c.par_iter().with_min_len(8).filter(|c| c.on).map(|c| (c.e, c.eval(self.m, self.big, &self.shell24(c.e, &u), red, true).k.unwrap())).collect();
            self.m.pat.scatter(&mut v, k.len(), 6, |e| shell_nodes(&self.m.sn[k[e].0]), |e, a, b, r, c| k[e].1[6 * a + r][6 * b + c]);
        }
        if self.big {
            for (o, ts) in self.tets.chunks(CH).enumerate() {
                let ke: Vec<Tri30> = ts.par_iter().enumerate().map(|(i, t)| {
                    let ue = self.m.tet_u(t.e, &u);
                    let mut k = [0.0; 495];
                    for q in 0..4 {
                        let h = &st.hits[4 * (o * CH + i) + q];
                        let mut d = iso_d(t.m);
                        if let Some(h) = h { let l = h.loss(t.m); for r in 0..6 { for c in 0..6 { d[r][c] -= 0.5 * (l[r][c] + l[c][r]); } } }
                        let s = match h { Some(h) => h.s, None => Self::trial(t, q, &ue).0 };
                        add_big(&mut k, &t.p[q].g, &grad_f(&t.p[q].g, &ue), &d, &s, t.p[q].w);
                    }
                    k
                }).collect();
                self.m.pat.scatter(&mut v, ts.len(), 3, |e| &self.m.tn[ts[e].e][..], |e, a, b, r, q| ke[e][blk(a, b) + 3 * r + q]);
            }
            if !self.turned.is_empty() {
                let g = self.full_load(self.lam);
                let k: Vec<([u32; 1], Sq<3>)> = self.turned.iter().map(|&n| ([n as u32], moment([u[6 * n + 3], u[6 * n + 4], u[6 * n + 5]], [g[6 * n + 3], g[6 * n + 4], g[6 * n + 5]]).1)).collect();
                self.m.pat.scatter(&mut v, k.len(), 6, |e| &k[e].0[..], |e, _, _, r, c| if r > 2 && c > 2 { -k[e].1[r - 3][c - 3] } else { 0.0 });
            }
        }
        self.kt = v;
    }

    /// The model of the next stage at the displacements x: what comes strains from now on, what goes takes its state with it. The parts nothing holds.
    #[allow(clippy::type_complexity)]
    /// The places where something comes now: the new bars and shells go on from the deformed structure (its displacements and turns at the joint
    /// carried on without stresses, a cable – only between its ends); in new solids and at the supports – the place of the model.
    fn extend(&mut self, x: &mut [f64], p: &Phase, was: &Phase) {
        let nn = self.m.x.len();
        let m = &*self.m;
        let used = |q: &Phase| {
            let mut o = vec![false; nn];
            for b in 0..m.bars.len() { if q.bars[b] { for &i in &m.bn[b] { o[i as usize] = true; } } }
            for e in 0..m.sn.len() { if q.shells[e] { for &i in shell_nodes(&m.sn[e]) { o[i as usize] = true; } } }
            for e in 0..m.tn.len() { if q.tets[e] { for &i in &m.tn[e] { o[i as usize] = true; } } }
            o
        };
        let (a, b) = (used(was), used(p));
        let mut new: Vec<bool> = (0..nn).map(|i| b[i] && !a[i]).collect();
        let mut zero = std::mem::take(&mut self.zero);           // (the displacements the results are counted from – carried on in the same way)
        for (k, &d) in m.pat.free.iter().enumerate() { if new[d as usize / 6] { x[k] = 0.0; if !zero.is_empty() { zero[k] = 0.0; } } }
        for e in 0..m.tn.len() { if p.tets[e] { for &i in &m.tn[e] { new[i as usize] = false; } } }
        if !new.iter().any(|n| *n) { self.zero = zero; return; }
        // the elements that touch the new places
        let mut v = vec![0.0; m.pat.idx.len()];
        let at = |n: &[u32]| n.iter().any(|&i| new[i as usize]);
        m.add_bars(&mut v, |b| (p.bars[b] && at(&m.bn[b])).then(|| { let w = if m.bars[b].axial { 1e-6 } else { 1.0 }; m.kl[b].map(|r| r.map(|c| w * c)) }));
        let sh: Vec<usize> = (0..m.sn.len()).filter(|&e| p.shells[e] && at(shell_nodes(&m.sn[e]))).collect();
        for c in sh.chunks(4096) {
            let ke: Vec<Sq<24>> = c.par_iter().map(|&e| m.sg[e].stiff(&m.sp[e], None)).collect();
            m.pat.scatter(&mut v, c.len(), 6, |e| shell_nodes(&m.sn[c[e]]), |e, a, b, r, q| ke[e][6 * a + r][6 * b + q]);
        }
        let js: Vec<usize> = (0..m.jn.len()).filter(|&j| p.joints[j] && at(&m.jn[j])).collect();
        m.pat.scatter(&mut v, js.len(), 6, |e| &m.jn[js[e]][..], |e, a, b, r, c| if a == b { m.jk[js[e]][r][c] } else { -m.jk[js[e]][r][c] });
        let held: Vec<bool> = m.pat.free.iter().map(|&d| !new[d as usize / 6] || p.fix[d as usize]).collect();
        let force = |x: &[f64]| -> Vec<f64> {
            let mut f = vec![0.0; 6 * nn];
            for ((r, h), &d) in m.pat.mul(&v, x, 1).iter().zip(&held).zip(&m.pat.free) { if !h { f[d as usize] = -r; } }
            f
        };
        let (f, fz) = (force(x), if zero.is_empty() { None } else { Some(force(&zero)) });
        self.m.held = held;
        self.m.stabilise(&mut v, false);
        if self.m.factor(&v).unwrap_or(false) {
            let m = &*self.m;
            let add = |x: &mut [f64], f: &[f64]| { let u = m.solve(f); for (k, &d) in m.pat.free.iter().enumerate() { if !m.held[k] { x[k] += u[d as usize]; } } };
            add(x, &f);
            if let Some(f) = &fz { add(&mut zero, f); }
        }
        self.zero = zero;
    }
    fn enter(&mut self, x: &mut [f64], p: &Phase, was: Option<&Phase>, full: &Whole<'_>) -> Vec<(usize, V3, Vec<([f64; 6], f64)>)> {
        let nn = self.m.x.len();
        let tag = if was.is_some() { self.past.on.len() as u16 + 1 } else { 0 };
        let come = |on: &[bool], old: Option<&[bool]>, e: usize| on[e] && !old.is_some_and(|o| o[e]);
        let z = &mut self.past;
        if was.is_none() { (z.t, z.s, z.b, z.j) = (vec![0; p.tets.len()], vec![0; p.shells.len()], vec![0; p.bars.len()], vec![0; p.joints.len()]); }
        for e in 0..p.tets.len() { self.m.tm[e] = if p.tets[e] { full.tm[e] } else { (0.0, 0.0) }; if come(&p.tets, was.map(|w| &w.tets[..]), e) { z.t[e] = tag; } }
        for e in 0..p.shells.len() { self.m.sp[e].e = if p.shells[e] { full.sp[e].e } else { 0.0 }; if come(&p.shells, was.map(|w| &w.shells[..]), e) { z.s[e] = tag; } }
        for b in 0..p.bars.len() { self.m.kl[b] = if p.bars[b] { full.kl[b] } else { [[0.0; 12]; 12] }; if come(&p.bars, was.map(|w| &w.bars[..]), b) { z.b[b] = tag; } }
        for j in 0..p.joints.len() { self.m.jk[j] = if p.joints[j] { full.jk[j] } else { [[0.0; 6]; 6] }; if come(&p.joints, was.map(|w| &w.joints[..]), j) { z.j[j] = tag; } }
        if p.zero { self.zero = x.to_vec(); }
        if let Some(w) = was { self.extend(x, p, w); }
        let u = self.spread(x);
        if tag > 0 { self.past.on.push(u.clone()); }
        let x = &*x;
        for (i, t) in self.tets.iter_mut().enumerate() {
            let e = t.e;
            if p.tets[e] == was.is_some_and(|w| w.tets[e]) && was.is_some() { continue; }
            t.m = self.m.tm[e];
            t.law = if p.tets[e] { full.laws[e] } else { Law::Elastic };
            for q in &mut t.p { q.ep = [0.0; 6]; q.al = 0.0; }
            for q in 0..4 { self.ks[4 * i + q] = t.law.at(0.0); }
        }
        for c in &mut self.cb { c.on = p.bars[c.b]; if come(&p.bars, was.map(|w| &w.bars[..]), c.b) { c.reset(); } }
        for c in &mut self.cs { c.on = p.shells[c.e]; if come(&p.shells, was.map(|w| &w.shells[..]), c.e) { c.reset(); } }
        for a in &mut self.axes {
            if p.bars[a.b] != was.is_some_and(|w| w.bars[a.b]) || was.is_none() { (a.dp, a.gone, a.pull) = (0.0, false, None); }
            a.k = self.m.kl[a.b][0][0];
        }
        for (i, b) in self.slips.iter_mut().enumerate() {
            let now = p.bonds[i];
            let old = was.map_or(0, |w| w.bonds[i]);
            b.off = now != 2;
            b.b.a = if now == 0 { 0.0 } else { full.area[i] };
            if now > 0 && old == 0 { (b.sp, b.al, b.s0) = (0.0, 0.0, b.rate(&u)); }
            if now == 2 && old == 1 { (b.sp, b.al) = (b.slip(&u), 0.0); }       // (the solid came later than the bar)
        }
        let pt = touch_points();
        for (i, r) in self.rubs.iter_mut().enumerate() {
            let t = &mut self.m.touch[i];
            (t.kn, t.kt) = if p.touch[i] { full.touch[i] } else { (0.0, 0.0) };
            if come(&p.touch, was.map(|w| &w.touch[..]), i) || !p.touch[i] {
                (r.sp, r.m) = ([[0.0; 2]; TQ], [0.0; TQ]);
                r.d0 = std::array::from_fn(|q| t.jump(&u, &pt[q].0));
            }
        }
        // the supports; a spring comes without a force
        if self.offs.is_empty() { self.offs = vec![0.0; 6 * nn]; }
        for d in 0..6 * nn {
            let (a, b) = (self.m.spring[d] * was.is_some() as u8 as f64, p.spring[d]);
            if b > a { self.offs[d] += (b - a) * u[d]; } else if b < a { self.offs[d] *= b / a; }
        }
        self.m.spring.clone_from(&p.spring);
        self.m.fix.clone_from(&p.fix);
        self.m.held = self.m.pat.free.iter().map(|&d| p.fix[d as usize]).collect();
        self.k0 = self.m.values();
        { let kl = &self.m.kl; self.m.add_bars(&mut self.k0, |b| Some(kl[b])); }
        self.warm(p.warm.as_ref());
        if self.cells() { let st = self.state(x, &vec![0.0; x.len()], 1.0); self.tangent(x, &st, 1.0); }
        let free = self.m.rigid_free(self.base());
        // the forces of the displacements the elements strain from
        let m = &*self.m;
        let z = &self.past;
        let mut g = vec![0.0; 6 * nn];
        for b in 0..m.bars.len() { if let (true, Some(w)) = (p.bars[b], z.of(&z.b, b)) { m.bar_add(&mut g, b, &mul(&m.kl[b], &m.bar_u(b, w)), 1.0); } }
        let sf: Vec<(usize, [f64; 24])> = (0..m.sn.len()).into_par_iter().filter(|&e| p.shells[e])
            .filter_map(|e| z.of(&z.s, e).map(|w| (e, mul(&m.sg[e].stiff(&m.sp[e], None), &m.shell_u(e, w))))).collect();
        for (e, q) in &sf { for (a, &i) in shell_nodes(&m.sn[*e]).iter().enumerate() { for c in 0..6 { g[6 * i as usize + c] += q[6 * a + c]; } } }
        let tf: Vec<(usize, [V3; 10])> = (0..m.tn.len()).into_par_iter().filter(|&e| p.tets[e])
            .filter_map(|e| z.of(&z.t, e).map(|w| (e, tet_force(&m.tet_x(e), &iso_d(m.tm[e]), &m.tet_u(e, w))))).collect();
        for (e, q) in &tf { for n in 0..10 { for c in 0..3 { g[6 * m.tn[*e][n] as usize + c] += q[n][c]; } } }
        for j in 0..m.jn.len() {
            if let (true, Some(w)) = (p.joints[j], z.of(&z.j, j)) {
                let (a, b) = (6 * m.jn[j][0] as usize, 6 * m.jn[j][1] as usize);
                for r in 0..6 { let f: f64 = (0..6).map(|c| m.jk[j][r][c] * (w[a + c] - w[b + c])).sum(); g[a + r] += f; g[b + r] -= f; }
            }
        }
        self.off = g;
        // the loads: of the places with something there only
        let mut used = vec![false; nn];
        for b in 0..m.bars.len() { if p.bars[b] { for &i in &m.bn[b] { used[i as usize] = true; } } }
        for e in 0..m.sn.len() { if p.shells[e] { for &i in shell_nodes(&m.sn[e]) { used[i as usize] = true; } } }
        for e in 0..m.tn.len() { if p.tets[e] { for &i in &m.tn[e] { used[i as usize] = true; } } }
        let gone: std::collections::HashSet<usize> = self.axes.iter().filter(|a| a.gone).map(|a| a.b).collect();
        let keep = |fl: &[[f64; 12]]| -> Vec<[f64; 12]> { fl.iter().enumerate().map(|(b, f)| if p.bars[b] && !gone.contains(&b) { *f } else { [0.0; 12] }).collect() };
        let fl = keep(&p.fl);
        let mut f1: Vec<f64> = p.f0.iter().enumerate().map(|(d, &v)| if used[d / 6] { v } else { 0.0 }).collect();
        for (b, f) in fl.iter().enumerate() { if *f != [0.0; 12] { m.bar_add(&mut f1, b, f, 1.0); } }
        self.fla = if was.is_some() { keep(&self.fl) } else { vec![[0.0; 12]; fl.len()] };
        let old = std::mem::replace(&mut self.f1, f1);
        self.fl = fl;
        // what the elements carry now: the load the stage begins with
        for i in 0..self.axes.len() {
            let a = &self.axes[i];
            let (d, to) = (self.stretch(a, &u), p.pull[a.b]);
            self.axes[i].pull = if p.bars[a.b] && !a.gone && to.is_finite() { Some([a.force(d, 1.0).0, to, d]) } else { None };
        }
        self.at = 0.0;
        self.fnorm = 1.0;
        self.m.dead = self.m.held.clone();
        let r = self.state(x, &vec![0.0; x.len()], 1.0).r;
        self.fa = if old.is_empty() { vec![0.0; 6 * nn] } else { old };
        for (d, v) in self.fa.iter_mut().enumerate() { if !used[d / 6] { *v = 0.0; } }
        for (k, &d) in self.m.pat.free.iter().enumerate() { if !self.m.held[k] { self.fa[d as usize] = -r[k]; } }
        let (mut a, mut b) = (0.0, 0.0);
        for (k, &d) in self.m.pat.free.iter().enumerate() { if !self.m.held[k] { let d = d as usize; a += self.f1[d].powi(2); b += (self.f1[d] - self.fa[d]).powi(2); } }
        for a in &self.axes { if let Some([_, t, _]) = a.pull { b += t * t; } }
        self.fnorm = f64::max(a, b).sqrt();
        if self.fnorm == 0.0 { self.fnorm = 1.0; }
        free
    }
    /// The end of a stage: the tensioned bars fixed with their force.
    fn lock(&mut self, x: &[f64]) {
        let u = self.spread(x);
        for i in 0..self.axes.len() {
            let d = self.stretch(&self.axes[i], &u);
            let a = &mut self.axes[i];
            if a.pull.is_some() { a.dp = d - a.force(d, 1.0).0 / a.k; a.pull = None; }
        }
    }

    /// The load of the free DOF at λ (a broken bar – without its load).
    fn load(&self, lam: f64) -> Vec<f64> {
        let g = self.full_load(lam);
        self.m.pat.free.iter().zip(&self.m.dead).map(|(&d, &x)| if x { 0.0 } else { g[d as usize] }).collect()
    }
    fn full_load(&self, lam: f64) -> Vec<f64> {
        let (a, b) = ((1.0 - lam).max(0.0), lam);
        let mut g: Vec<f64> = self.fa.iter().zip(&self.f1).map(|(p, q)| a * p + b * q).collect();
        for a in &self.axes { if a.gone && self.fl[a.b] != [0.0; 12] { self.m.bar_add(&mut g, a.b, &self.fl[a.b], -b); } }
        g
    }
    fn tet_rel(&self, e: usize, u: &[f64]) -> [V3; 10] { self.past.tet(self.m, e, u) }
    fn spread(&self, x: &[f64]) -> Vec<f64> {
        let mut u = vec![0.0; 6 * self.m.x.len()];
        for (&d, &v) in self.m.pat.free.iter().zip(x) { u[d as usize] = v; }
        u
    }

    /// The trial stress of a point (elastic from the strain less the plastic one) and the elastic stress of the whole strain.
    fn trial(t: &Tet, q: usize, u: &[V3; 10]) -> ([f64; 6], [f64; 6]) {
        let e = if t.big { green(&grad_f(&t.p[q].g, u)) } else { tet_eps(&t.p[q].g, u) };
        let (la, mu) = t.m;
        let et = t.p[q].et;
        let e: [f64; 6] = std::array::from_fn(|i| if i < 3 { e[i] - et } else { e[i] });
        let el = |e: &[f64; 6]| { let v = la * (e[0] + e[1] + e[2]); [v + 2.0 * mu * e[0], v + 2.0 * mu * e[1], v + 2.0 * mu * e[2], mu * e[3], mu * e[4], mu * e[5]] };
        (el(&std::array::from_fn(|i| e[i] - t.p[q].ep[i])), el(&e))
    }

    /// Σ over the solids with a law of ∫ Bᵀ s(q) dV, added to the free DOF of y; s – None: nothing.
    fn gather(&self, y: &mut [f64], sg: f64, s: impl Fn(usize, usize, &[V3; 10]) -> Option<[f64; 6]> + Sync, u: &[f64]) {
        let all: Vec<f64> = { let mut a = vec![0.0; 0]; self.nodal(&mut a, s, u, sg > 0.0); a };
        for (k, &d) in self.m.pat.free.iter().enumerate() { if !self.m.dead[k] { y[k] += sg * all[d as usize]; } }
    }
    /// rel – the displacements of a solid since it came.
    fn nodal(&self, all: &mut Vec<f64>, s: impl Fn(usize, usize, &[V3; 10]) -> Option<[f64; 6]> + Sync, u: &[f64], rel: bool) {
        const CH: usize = 256;
        let part: Vec<Vec<(usize, [V3; 10])>> = self.tets.par_chunks(CH).enumerate().map(|(c, ts)| {
            ts.iter().enumerate().filter_map(|(i, t)| {
                let ue = if rel { self.tet_rel(t.e, u) } else { self.m.tet_u(t.e, u) };
                let mut o = [[0.0; 3]; 10];
                let mut any = false;
                for q in 0..4 {
                    let Some(s) = s(c * CH + i, q, &ue) else { continue };
                    any = true;
                    let fg = t.big.then(|| grad_f(&t.p[q].g, &ue));
                    for n in 0..10 { let mut f = bt_s(&t.p[q].g[n], &s); if let Some(g) = &fg { f = mul(g, &f); } for k in 0..3 { o[n][k] += t.p[q].w * f[k]; } }
                }
                any.then_some((t.e, o))
            }).collect()
        }).collect();
        all.clear();
        all.resize(6 * self.m.x.len(), 0.0);
        for (e, o) in part.iter().flatten() { for n in 0..10 { for k in 0..3 { all[6 * self.m.tn[*e][n] as usize + k] += o[n][k]; } } }
    }

    fn stretch(&self, a: &Axis, u: &[f64]) -> f64 { if self.big { return self.cb[a.b].stretch(self.m, &self.bar12(a.b, u)); } let v = self.past.bar(self.m, a.b, u); v[6] - v[0] - a.dt }
    /// The elastic end forces of a bar less the true ones.
    fn missing(&self, a: &Axis, u: &[f64]) -> Option<[f64; 12]> {
        if a.gone { let mut v = self.past.bar(self.m, a.b, u); v[6] -= a.dt; return Some(mul(&self.m.kl[a.b], &v)); }
        let d = self.stretch(a, u);
        let x = a.k * d - a.force(d, self.at).0;               // (the free strain is in both)
        if x == 0.0 { return None; }
        let mut o = [0.0; 12];
        o[0] = -x;
        o[6] = x;
        Some(o)
    }

    /// The state at the displacements x (free DOF): f – the load, red – the strength divided by it.
    fn state(&self, x: &[f64], f: &[f64], red: f64) -> State {
        let u = self.spread(x);
        let hits: Vec<[Option<Box<Hit>>; 4]> = self.tets.par_iter().enumerate().with_min_len(64).map(|(i, t)| {
            let law = t.law.over(red);
            let ue = self.tet_rel(t.e, &u);
            std::array::from_fn(|q| hit(&law, t.m, t.p[q].al, self.ks[4 * i + q], &Self::trial(t, q, &ue).0).map(Box::new))
        }).collect();
        let hits: Vec<Option<Box<Hit>>> = hits.into_iter().flatten().collect();
        // f − K₀x + ∫ Bᵀ (De ε − σ)
        let mut r: Vec<f64> = self.m.pat.mul(&self.k0, x, 1).iter().zip(f).map(|(a, b)| b - a).collect();
        self.gather(&mut r, 1.0, |i, q, ue| {
            let (t, e) = Self::trial(&self.tets[i], q, ue);
            if self.big { return Some(match &hits[4 * i + q] { Some(h) => h.s, None => t }.map(|v| -v)); }
            match &hits[4 * i + q] {
                Some(h) => Some(std::array::from_fn(|c| e[c] - h.s[c])),
                None if self.tets[i].p[q].ep != [0.0; 6] => Some(std::array::from_fn(|c| e[c] - t[c])),
                None => None,
            }
        }, &u);
        let mut cells = Some(0);
        if self.cells() {
            let mut g = vec![0.0; u.len()];
            cells = self.push(&mut g, -1.0, &u, red);
            if !self.turned.is_empty() {
                let p = self.full_load(self.lam);
                for &n in &self.turned {
                    let m = [p[6 * n + 3], p[6 * n + 4], p[6 * n + 5]];
                    let t = moment([u[6 * n + 3], u[6 * n + 4], u[6 * n + 5]], m).0;
                    for c in 0..3 { g[6 * n + 3 + c] += t[c] - m[c]; }
                }
            }
            for (k, &d) in self.m.pat.free.iter().enumerate() { r[k] += g[d as usize]; }
        }
        if !self.axes.is_empty() && !self.big {
            let mut g = vec![0.0; u.len()];
            for a in &self.axes { if let Some(q) = self.missing(a, &u) { self.m.bar_add(&mut g, a.b, &q, 1.0); } }
            for (k, &d) in self.m.pat.free.iter().enumerate() { r[k] += g[d as usize]; }
        }
        if !self.slips.is_empty() {
            let mut g = vec![0.0; u.len()];
            for b in &self.slips { b.put(&mut g, b.missing(&u, red)); }
            for (k, &d) in self.m.pat.free.iter().enumerate() { r[k] += g[d as usize]; }
        }
        if !self.rubs.is_empty() {
            let mut g = vec![0.0; u.len()];
            self.untouched(&mut g, &u);
            for (k, &d) in self.m.pat.free.iter().enumerate() { r[k] += g[d as usize]; }
        }
        if let Some(h) = &self.heat { let g = h.free(self.lam); for (k, &d) in self.m.pat.free.iter().enumerate() { r[k] += g[d as usize]; } }
        if !self.off.is_empty() { for (k, &d) in self.m.pat.free.iter().enumerate() { r[k] += self.off[d as usize] + self.offs[d as usize]; } }
        for (k, &d) in self.m.dead.iter().enumerate() { if d { r[k] = 0.0; } }
        let res = dotp(&r, &r).sqrt() / self.fnorm;
        State { hits, r, res: if res.is_finite() && cells.is_some() { res } else { f64::INFINITY }, cells: cells.unwrap_or(0) }
    }

    /// g += the forces of the elastic layers of the contacts less the true ones.
    fn untouched(&self, g: &mut [f64], u: &[f64]) {
        let pt = touch_points();
        for (t, r) in self.m.touch.iter().zip(&self.rubs) {
            for (p, (f, w)) in pt.iter().enumerate() {
                let d = t.jump(u, f);
                let s = r.at(t, p, &r.jump(t, p, u, f)).0;
                t.put(g, f, *w, &[t.kn * d[0] - s[0], t.kt * d[1] - s[1], t.kt * d[2] - s[2]]);
            }
        }
    }

    /// The limits of the shear in the contacts agreeing with the pressure and their mean relative change.
    fn agree_touch(&self, x: &[f64], red: f64) -> (Vec<[f64; TQ]>, f64) {
        if self.rubs.is_empty() { return (Vec::new(), 0.0); }
        let u = self.spread(x);
        let pt = touch_points();
        let m: Vec<[f64; TQ]> = self.m.touch.iter().zip(&self.rubs).map(|(t, r)| std::array::from_fn(|p| r.limit(t, &r.jump(t, p, &u, &pt[p].0), red))).collect();
        let (mut a, mut b) = (0.0, 1e-3 * self.fnorm);
        for ((t, r), m) in self.m.touch.iter().zip(&self.rubs).zip(&m) { for p in 0..TQ { a += t.a * pt[p].1 * (m[p] - r.m[p]).abs(); b += t.a * pt[p].1 * m[p]; } }
        (m, a / b)
    }

    /// The strengths of the planes agreeing with the stresses of the state and their mean relative change.
    fn agree(&self, x: &[f64], st: &State, red: f64) -> (Vec<f64>, f64) {
        let u = self.spread(x);
        let ks: Vec<[f64; 4]> = self.tets.par_iter().enumerate().with_min_len(64).map(|(i, t)| {
            let law = t.law.over(red);
            let ue = self.tet_rel(t.e, &u);
            std::array::from_fn(|q| law.at(sum13(&match &st.hits[4 * i + q] { Some(h) => h.s, None => Self::trial(t, q, &ue).0 })))
        }).collect();
        let (mut a, mut b) = (0.0, 0.0);
        for (i, t) in self.tets.iter().enumerate() { for q in 0..4 { let k = ks[i][q]; a += t.p[q].w * (k - self.ks[4 * i + q]).abs(); b += t.p[q].w * k; } }
        (ks.into_iter().flatten().collect(), a / b.max(1e-300))
    }

    /// The strength of every bond at the state: the pressure on the bar – the mean normal stress across it in the solids around the node.
    fn grip(&self, x: &[f64], st: &State) -> Vec<f64> {
        if self.slips.iter().all(|b| b.b.f <= 0.0) { return self.slips.iter().map(|b| b.b.c).collect(); }
        let u = self.spread(x);
        let at: std::collections::HashMap<usize, usize> = self.tets.iter().enumerate().map(|(i, t)| (t.e, i)).collect();
        let tb = tab();
        self.slips.par_iter().map(|b| {
            if b.b.f <= 0.0 { return b.b.c; }
            let (mut p, mut w) = (0.0, 0.0);
            for &e in &b.around {
                let e = e as usize;
                if self.m.tm[e] == (0.0, 0.0) { continue; }
                let ue = self.tet_rel(e, &u);
                let mut one = |s: &[f64; 6], v: f64| {
                    let t = &b.b.t;
                    let n = t[0] * t[0] * s[0] + t[1] * t[1] * s[1] + t[2] * t[2] * s[2] + 2.0 * (t[0] * t[1] * s[3] + t[1] * t[2] * s[4] + t[2] * t[0] * s[5]);
                    p -= 0.5 * v * (s[0] + s[1] + s[2] - n);
                    w += v;
                };
                if let Some(&i) = at.get(&e) {
                    let t = &self.tets[i];
                    for q in 0..4 { one(&match &st.hits[4 * i + q] { Some(h) => h.s, None => Self::trial(t, q, &ue).0 }, t.p[q].w); }
                } else {
                    let (x, d) = (self.m.tet_x(e), iso_d(self.m.tm[e]));
                    for q in 0..4 { let (g, v) = tet_grad(&x, &tb.gp[q]); one(&mul(&d, &tet_eps(&g, &ue)), v / 24.0); }
                }
            }
            b.b.c + b.b.f * (p / w.max(1e-300)).max(0.0)
        }).collect()
    }

    /// The tangent · v.
    fn times(&self, loss: &[Option<Box<Sq<6>>>], soft: &Soft, v: &[f64]) -> Vec<f64> {
        let mut y = self.m.pat.mul(self.base(), v, 1);
        let u = self.spread(v);
        if !self.big { self.gather(&mut y, -1.0, |i, q, ue| loss[4 * i + q].as_ref().map(|d| mul(d, &tet_eps(&self.tets[i].p[q].g, ue))), &u); }
        if !soft.touch.is_empty() {
            let mut g = vec![0.0; u.len()];
            let pt = touch_points();
            for (i, d) in &soft.touch {
                let t = &self.m.touch[*i];
                for (p, (f, w)) in pt.iter().enumerate() { if d[p] != FREE { t.put(&mut g, f, -w, &mul(&d[p], &t.jump(&u, f))); } }
            }
            for (k, &d) in self.m.pat.free.iter().enumerate() { y[k] += g[d as usize]; }
        }
        if !soft.bars.is_empty() || !soft.bonds.is_empty() {
            let mut g = vec![0.0; u.len()];
            for &(i, k) in &soft.bonds { let b = &self.slips[i]; b.put(&mut g, -k * b.rate(&u)); }
            for &(i, k) in &soft.bars {
                let a = &self.axes[i];
                let q = if a.gone { mul(&self.m.kl[a.b], &self.m.bar_u(a.b, &u)) } else { let v = self.m.bar_u(a.b, &u); let x = k * (v[6] - v[0]); let mut o = [0.0; 12]; o[0] = -x; o[6] = x; o };
                self.m.bar_add(&mut g, a.b, &q, -1.0);
            }
            for (k, &d) in self.m.pat.free.iter().enumerate() { y[k] += g[d as usize]; }
        }
        for (k, &d) in self.m.dead.iter().enumerate() { if d { y[k] = v[k]; } }
        y
    }

    fn soft(&self, x: &[f64], red: f64) -> Soft {
        if self.axes.is_empty() && self.slips.is_empty() && self.rubs.is_empty() { return Soft::default(); }
        let u = self.spread(x);
        let bonds = self.slips.iter().enumerate().filter_map(|(i, b)| b.hold(b.slip(&u), red).map(|h| (i, b.b.a * (b.b.k - h.k)))).filter(|q| q.1 != 0.0).collect();
        let bars = self.axes.iter().enumerate().filter(|(_, a)| !self.big && (a.gone || a.pull.is_some() || a.force(self.stretch(a, &u), self.at).1 != EL)).map(|(i, a)| (i, if a.pull.is_some() { a.k * (1.0 - PULLED) } else { a.k })).collect();
        let pt = touch_points();
        let touch = self.m.touch.iter().zip(&self.rubs).enumerate().filter_map(|(i, (t, r))| {
            let mut any = false;
            let d = Box::new(std::array::from_fn(|p| {
                let (_, d, st) = r.at(t, p, &r.jump(t, p, &u, &pt[p].0));
                if st { return FREE; }
                any = true;
                // (a small part of the stiffness left: parts sliding or apart, held by nothing else)
                std::array::from_fn(|a| std::array::from_fn(|b| (1.0 - if a == 0 { LEFT_N } else { LEFT_T }) * (if a == b { if a == 0 { t.kn } else { t.kt } } else { 0.0 } - d[a][b])))
            }));
            any.then_some((i, d))
        }).collect();
        Soft { bars, bonds, touch }
    }

    /// Factorises the guiding matrix of the state.
    fn refactor(&mut self, st: &State, soft: &Soft) -> Result<(), String> {
        let _s = stage("sim: guide");
        for lo in [0.0, 1e-3, 0.03, 0.3, 1.0] {
            if lo == 0.0 && !self.big || lo == 1.0 && !self.cells() { continue; }
            let mut v = self.base().clone();
            if self.cells() && lo > 0.0 { v.iter_mut().zip(&self.ke).for_each(|(v, k)| *v += lo * (k - *v)); }
            const CH: usize = 4096;
            let el: Vec<usize> = (0..self.tets.len()).filter(|&i| !self.big && st.hits[4 * i..4 * i + 4].iter().any(|h| h.is_some())).collect();
            for c in el.chunks(CH) {
                let ke: Vec<Tri30> = c.par_iter().map(|&i| {
                    let t = &self.tets[i];
                    let mut o = [0.0; 495];
                    for q in 0..4 { if let Some(h) = &st.hits[4 * i + q] { add_k(&mut o, &t.p[q].g, &h.guide(t.m, lo), t.p[q].w); } }
                    o
                }).collect();
                self.m.pat.scatter(&mut v, c.len(), 3, |e| &self.m.tn[self.tets[c[e]].e][..], |e, a, b, r, q| -ke[e][blk(a, b) + 3 * r + q]);
            }
            if !soft.bonds.is_empty() {
                let q: Vec<([u32; 2], V3, f64)> = soft.bonds.iter().map(|&(i, k)| { let b = &self.slips[i]; (self.m.jn[b.b.j], b.b.t, k.min((1.0 - 0.1 * lo) * b.b.k * b.b.a)) }).collect();
                self.m.pat.scatter(&mut v, q.len(), 3, |e| &q[e].0[..], |e, a, b, r, c| { let x = q[e].2 * q[e].1[r] * q[e].1[c]; if a == b { -x } else { x } });
            }
            if !soft.touch.is_empty() {
                // the symmetric part, no direction softer than lo
                let ts: Vec<&Touch> = soft.touch.iter().map(|(i, _)| &self.m.touch[*i]).collect();
                let ke: Vec<_> = soft.touch.par_iter().zip(&ts).map(|((_, d), t)| t.k(|p| {
                    let o: Sq<3> = std::array::from_fn(|a| std::array::from_fn(|b| -d[p][a][b] * (1.0 - 0.1 * lo)));
                    o
                })).collect();
                add_touch(&self.m.pat, &mut v, &ts, &ke);
            }
            if !soft.bars.is_empty() {
                let mut on = vec![None; self.m.bars.len()];
                for &(i, k) in &soft.bars {
                    let a = &self.axes[i];
                    let mut q = [[0.0; 12]; 12];
                    if a.gone { for r in 0..12 { for c in 0..12 { q[r][c] = -(1.0 - lo) * self.m.kl[a.b][r][c]; } } }
                    else { for (r, c, s) in [(0, 0, -1.0), (6, 6, -1.0), (0, 6, 1.0), (6, 0, 1.0)] { q[r][c] = s * (1.0 - lo) * k; } }
                    on[a.b] = Some(q);
                }
                self.m.add_bars(&mut v, |b| on[b]);
            }
            let dead = self.m.dead.clone();
            self.m.stabilise(&mut v, false);
            self.m.dead = dead;
            self.factors += 1;
            if self.m.factor(&v)? { self.tired = false; return Ok(()); }
        }
        Err(MECH.into())
    }
    fn guide(&self, r: &[f64]) -> Vec<f64> {
        let mut x = r.to_vec();
        self.m.llt.as_ref().unwrap().solve(&mut x, 1);
        for (k, &d) in self.m.dead.iter().enumerate() { if d { x[k] = 0.0; } }
        x
    }

    /// GMRES: the tangent · dx = r to the relative tolerance tol; (dx, the steps made).
    fn gmres(&self, loss: &[Option<Box<Sq<6>>>], soft: &Soft, b: &[f64], tol: f64) -> (Vec<f64>, usize) {
        let be = dotp(b, b).sqrt();
        let (mut v, mut z): (Vec<Vec<f64>>, Vec<Vec<f64>>) = (vec![b.iter().map(|x| x / be).collect()], Vec::new());
        let (mut h, mut g, mut rot): (Vec<Vec<f64>>, Vec<f64>, Vec<(f64, f64)>) = (Vec::new(), vec![be], Vec::new());
        for j in 0..KRY {
            let p = self.guide(&v[j]);
            let mut w = self.times(loss, soft, &p);
            z.push(p);
            let mut c = Vec::with_capacity(j + 2);
            for q in &v { let a = dotp(&w, q); axpy(&mut w, -a, q); c.push(a); }
            let n = dotp(&w, &w).sqrt();
            for (i, &(cs, sn)) in rot.iter().enumerate() { let (a, b) = (c[i], c[i + 1]); c[i] = cs * a + sn * b; c[i + 1] = cs * b - sn * a; }
            let r = c[j].hypot(n);
            if !(r > 1e-14) { z.pop(); break; }
            let (cs, sn) = (c[j] / r, n / r);
            c[j] = r;
            rot.push((cs, sn));
            let t = g[j];
            g[j] = cs * t;
            g.push(-sn * t);
            h.push(c);
            if g[j + 1].abs() <= tol * be || n <= 1e-14 { break; }
            v.push(w.iter().map(|x| x / n).collect());
        }
        let m = h.len();
        let mut y = vec![0.0; m];
        for i in (0..m).rev() { y[i] = (g[i] - (i + 1..m).map(|j| h[j][i] * y[j]).sum::<f64>()) / h[i][i]; }
        let mut x = vec![0.0; b.len()];
        for (z, y) in z.iter().zip(&y) { axpy(&mut x, *y, z); }
        (x, m)
    }

    /// The equilibrium with the strengths ks from x (changed) for the load f and the strength / red; the state, the iterations; Err(iterations) – none.
    #[allow(clippy::type_complexity)]
    fn settle(&mut self, x: &mut Vec<f64>, f: &[f64], red: f64, tol: f64, tick: &mut dyn FnMut() -> Result<(), String>) -> Result<Result<(State, usize), usize>, String> {
        let mut st = self.state(x, f, red);
        let (mut mark, mut since) = (st.res, 0);
        for it in 0..MAX_IT {
            tick()?;
            if st.res <= tol { return Ok(Ok((st, it))); }
            if !st.res.is_finite() || since > if self.cells() { 16 } else { 8 } { return Ok(Err(it)); }
            if self.cells() { self.tangent(x, &st, red); }
            let soft = self.soft(x, red);
            if self.tired { self.refactor(&st, &soft)?; }
            let loss: Vec<Option<Box<Sq<6>>>> = st.hits.par_iter().enumerate().with_min_len(256).map(|(i, h)| h.as_ref().map(|h| Box::new(h.loss(self.tets[i / 4].m)))).collect();
            let (dx, n) = self.gmres(&loss, &soft, &st.r, (0.1 * st.res.sqrt()).clamp(1e-4, 0.05));
            if n > TIRED { self.tired = true; }
            // the length of the step: the unbalanced force must fall; the least one of those tried when it does not
            let mut best: Option<(f64, Vec<f64>, State)> = None;
            let mut s = 1.0;
            if self.cells() {
                // (bars and plates: their faces yield one after another – the unbalanced force may grow for a while, its work must not)
                let w0 = dotp(&dx, &st.r);
                let mut least = f64::INFINITY;
                for _ in 0..7 {
                    let mut y = x.clone();
                    axpy(&mut y, s, &dx);
                    let q = self.state(&y, f, red);
                    let w = dotp(&dx, &q.r);
                    if q.res.is_finite() && w.abs() < least || best.is_none() { least = w.abs(); best = Some((s, y, q)); }
                    if w0 <= 0.0 || w.is_finite() && (w >= 0.0 || -w <= 0.8 * w0) { break; }
                    s *= if w.is_finite() { (w0 / (w0 - w)).clamp(0.1, 0.7) } else { 0.3 };
                }
            }
            for _ in 0..if self.cells() { 0 } else { 5 } {
                let mut y = x.clone();
                axpy(&mut y, s, &dx);
                let q = self.state(&y, f, red);
                let good = q.res < (1.0 - 0.2 * s) * st.res;
                if best.as_ref().is_none_or(|b| q.res < b.2.res) { best = Some((s, y, q)); }
                if good { break; }
                s *= 0.4;
            }
            let (_, y, q) = best.unwrap();
            *x = y;
            st = q;
            since += 1;
            if st.res < 0.7 * mark { mark = st.res; since = 0; }
        }
        Ok(if st.res <= tol { Ok((st, MAX_IT)) } else { Err(MAX_IT) })
    }

    /// The equilibrium with large displacements: Newton's method, when it fails – with a line search on the work of the unbalanced forces. An unstable
    /// equilibrium (the tangent not positive definite) is none.
    #[allow(clippy::type_complexity)]
    fn follow(&mut self, x: &mut Vec<f64>, f: &[f64], red: f64, tol: f64, tick: &mut dyn FnMut() -> Result<(), String>) -> Result<Result<(State, usize), usize>, String> {
        let start = x.clone();
        let mut its = 0;
        for plain in [true, false] {
            x.clone_from(&start);
            let mut st = self.state(x, f, red);
            let first = st.res;
            for it in 0..if plain { PLAIN } else { MAX_BIG } {
                tick()?;
                its += 1;
                if !st.res.is_finite() || plain && st.res > 1e8 * first.max(1.0) { break; }
                self.tangent(x, &st, red);
                let soft = Soft::default();
                if st.res <= tol {
                    let mut v = self.kt.clone();
                    let dead = self.m.dead.clone();
                    self.m.stabilise(&mut v, false);
                    self.m.dead = dead;
                    self.factors += 1;
                    self.tired = false;
                    if self.m.factor(&v)? { return Ok(Ok((st, its))); }
                    self.tired = true;
                    self.lost = true;
                    return Ok(Err(its));
                }
                if self.tired { self.refactor(&st, &soft)?; }
                let none = Vec::new();
                let (mut dx, n) = self.gmres(&none, &soft, &st.r, (0.1 * st.res).clamp(1e-6, 1e-3));
                if n > TIRED { self.tired = true; }
                let mut w0 = dotp(&dx, &st.r);
                if w0 <= 0.0 && !plain { dx = self.guide(&st.r); w0 = dotp(&dx, &st.r); }
                let far = umax(&self.spread(&dx));
                if !far.is_finite() { break; }
                if far > 0.5 * self.size { let c = 0.5 * self.size / far; for v in dx.iter_mut() { *v *= c; } w0 *= c; }
                let mut s = 1.0;
                let mut got: Option<(f64, Vec<f64>, State)> = None;
                for _ in 0..if plain { 1 } else { 7 } {
                    let mut y = x.clone();
                    axpy(&mut y, s, &dx);
                    let q = self.state(&y, f, red);
                    let w = dotp(&dx, &q.r);
                    if q.res.is_finite() && got.as_ref().is_none_or(|g| w.abs() < g.0) { got = Some((w.abs(), y, q)); }
                    if w.is_finite() && (w >= 0.0 || -w <= 0.8 * w0) && got.is_some() { break; }
                    s *= if w.is_finite() { (w0 / (w0 - w)).clamp(0.1, 0.7) } else { 0.3 };
                }
                let Some((_, y, q)) = got else { break };
                *x = y;
                st = q;
                if it > 25 && st.res > 0.1 { break; }
            }
            self.tired = true;
        }
        Ok(Err(its))
    }

    /// As settle, the strengths of the planes agreeing with the stresses (ψ ≠ φ): Newton's method of the associated problem damped by a part of the
    /// elastic stiffness, the step – to the least energy along its direction, after it the strengths changed.
    #[allow(clippy::type_complexity)]
    fn balance(&mut self, x: &mut Vec<f64>, f: &[f64], red: f64, tol: f64, tick: &mut dyn FnMut() -> Result<(), String>) -> Result<Result<(State, usize), usize>, String> {
        if self.big { self.ks = self.tets.iter().flat_map(|t| [t.law.over(red).at(0.0); 4]).collect(); 
            if !self.tets.iter().any(|t| t.law.own()) { return self.follow(x, f, red, tol, tick); }
            // (ψ ≠ φ: the strengths of the planes agreed with the stresses from balance to balance)
            let mut its = 0;
            for _ in 0..40 {
                let (st, n) = match self.follow(x, f, red, tol, tick)? { Ok(q) => q, Err(n) => return Ok(Err(its + n)) };
                its += n;
                let (k, dk) = self.agree(x, &st, red);
                if dk <= 1e-3 { return Ok(Ok((st, its))); }
                self.ks = k;
            }
            return Ok(Err(its));
        }
        if !self.own {
            if red != 1.0 { self.ks = self.tets.iter().flat_map(|t| [t.law.over(red).at(0.0); 4]).collect(); }
            return self.settle(x, f, red, tol, tick);
        }
        let mut dk = 0.0;
        let mut st = self.state(x, f, red);
        for _ in 0..3 { let k; (k, dk) = self.agree(x, &st, red); self.ks = k; let (m, d) = self.agree_touch(x, red); dk = dk.max(d); for (r, m) in self.rubs.iter_mut().zip(m) { r.m = m; } st = self.state(x, f, red); }
        let (mut ot, mut dt) = (1.0f64, f64::INFINITY);                    // (the relaxation of the limits of friction, their last change)
        let (mut om, mut cap, mut be) = (1.0f64, 1.0f64, 0.1f64);        // (the relaxation of the strengths, its largest value; the part of the elastic stiffness)
        let (mut mark, mut since) = (f64::INFINITY, 0);
        for it in 0..MAX_OWN {
            tick()?;
            if st.res <= tol && dk <= 5.0 * tol { return Ok(Ok((st, it))); }
            if !st.res.is_finite() { return Ok(Err(it)); }
            let now = st.res.max(0.2 * dk);
            if now < 0.8 * mark { mark = now; since = 0; } else { since += 1; }
            if since >= STALL {
                if cap < 0.1 || now > 0.3 { return Ok(Err(it)); }
                (cap, since, mark) = (cap * 0.3, 0, now);
                om = cap;
            }
            if self.cells() { self.tangent(x, &st, red); }
            let soft = self.soft(x, red);
            if self.tired { self.refactor(&st, &soft)?; }
            let loss: Vec<Option<Box<Sq<6>>>> = st.hits.par_iter().enumerate().with_min_len(256).map(|(i, h)| h.as_ref().map(|h| {
                let mut d = h.loss(self.tets[i / 4].m);
                for r in d.iter_mut() { for v in r.iter_mut() { *v *= 1.0 - be; } }
                Box::new(d)
            })).collect();
            let (mut dx, n) = self.gmres(&loss, &soft, &st.r, if self.rubs.is_empty() { 0.03 } else { 1e-3 });
            if n > TIRED { self.tired = true; }
            if dotp(&dx, &st.r) <= 0.0 { dx = self.guide(&st.r); }
            let w0 = dotp(&dx, &st.r);
            let (mut lo, mut hi, mut s) = (0.0f64, f64::INFINITY, 1.0f64);
            let (mut wl, mut wh) = (w0, 0.0);
            let mut got: Option<(f64, Vec<f64>, State)> = None;
            for _ in 0..8 {
                let mut y = x.clone();
                axpy(&mut y, s, &dx);
                let q = self.state(&y, f, red);
                let w = dotp(&dx, &q.r);
                if !w.is_finite() { hi = s; wh = -w0; s *= 0.1; continue; }
                let done = w.abs() <= 0.5 * w0 || s >= 8.0;
                got = Some((s, y, q));
                if done { break; }
                if w > 0.0 { lo = s; wl = w; } else { hi = s; wh = w; }
                s = if hi.is_infinite() { 2.0 * s } else { lo + (hi - lo) * (wl / (wl - wh)).clamp(0.1, 0.9) };
            }
            let Some((s, y, q)) = got else { return Ok(Err(it)) };
            *x = y;
            let old = st.res;
            let k;
            (k, dk) = self.agree(x, &q, red);
            for (a, b) in self.ks.iter_mut().zip(&k) { *a += om * (b - *a); }
            let (m, d) = self.agree_touch(x, red);
            dk = dk.max(d);
            if d > 0.0 && q.res <= (0.1 * d).max(tol) {
                // (the balance at these limits found well enough – the new ones)
                ot = if d < 0.7 * dt { (1.3 * ot).min(1.0) } else { (0.6 * ot).max(0.1) };
                if d < 0.9 * dt { since = 0; }
                dt = d;
                for (r, m) in self.rubs.iter_mut().zip(&m) { for p in 0..TQ { r.m[p] += ot * (m[p] - r.m[p]); } }
            }
            st = self.state(x, f, red);
            be = if s < 0.5 { be * 4.0 } else { be * 0.3 }.clamp(1e-4, 1.0);
            om = if st.res > old { (om * 0.6).max(0.1 * cap) } else { (om * 1.1).min(cap) };
        }
        Ok(Err(MAX_OWN))
    }

    /// Keeps the plastic strains of an equilibrium.
    fn keep(&mut self, x: &[f64], st: &State, red: f64) {
        let u = self.spread(x);
        if self.cells() {
            let b: Vec<_> = self.cb.iter().map(|c| (self.bar12(c.b, &u), self.span(c.b))).collect();
            let s: Vec<_> = self.cs.iter().map(|c| if c.law.is_some() { self.shell24(c.e, &u) } else { [0.0; 24] }).collect();
            let (m, big) = (&*self.m, self.big);
            self.cb.par_iter_mut().zip(&b).with_min_len(16).for_each(|(c, (u, f))| if c.on { c.keep(m, big, u, f, red) });
            self.cs.par_iter_mut().zip(&s).with_min_len(16).for_each(|(c, u)| if c.on { c.keep(m, big, u, red) });
        }
        let (m, past) = (&*self.m, &self.past);
        self.tets.par_iter_mut().enumerate().for_each(|(i, t)| {
            let ue = past.tet(m, t.e, &u);
            for q in 0..4 {
                if let Some(h) = &st.hits[4 * i + q] {
                    let (tr, _) = Self::trial(t, q, &ue);
                    let (la, mu) = t.m;
                    let d: [f64; 6] = std::array::from_fn(|c| tr[c] - h.s[c]);        // De · Δεp
                    let k = la * (d[0] + d[1] + d[2]) / (3.0 * la + 2.0 * mu);
                    let de: [f64; 6] = std::array::from_fn(|c| if c < 3 { (d[c] - k) / (2.0 * mu) } else { d[c] / mu });
                    for c in 0..6 { t.p[q].ep[c] += de[c]; }
                    t.p[q].al += if let Law::Mises { .. } = t.law { h.al } else { equiv(&de) };
                }
            }
        });
        for i in 0..self.axes.len() {
            let d = self.stretch(&self.axes[i], &u);
            let a = &mut self.axes[i];
            if !a.gone && a.force(d, 1.0).1 == YIELD { a.dp = d - a.force(d, 1.0).0 / a.k; }
        }
        for b in self.slips.iter_mut() { if let Some(h) = b.hold(b.slip(&u), red) { b.sp = h.sp; b.al += h.da; } }
        let pt = touch_points();
        for (t, r) in m.touch.iter().zip(self.rubs.iter_mut()) {
            for (p, (f, _)) in pt.iter().enumerate() {
                let d = r.jump(t, p, &u, f);
                let (s, _, st) = r.at(t, p, &d);
                if !st { r.sp[p] = [d[1] - s[1] / t.kt, d[2] - s[2] / t.kt]; }
            }
        }
    }

    /// Does any point leave the elastic state at the displacements x0 + λ · full.
    fn yields_at(&mut self, x0: &[f64], full: &[f64], lam: f64) -> bool {
            self.set_lam(lam);
            let mut v = x0.to_vec();
            axpy(&mut v, lam, full);
            self.tets.par_iter().any(|t| { if let Law::Elastic = t.law { return false; } let d = self.tet_rel(t.e, &v); (0..4).any(|q| {
                let p = eig3(&Self::trial(t, q, &d).0).0;
                back(&t.law, t.m, t.p[q].al, t.law.at(p[0] + p[2]), p).is_some()
            }) }) || self.axes.iter().any(|a| { a.pull.is_none() && !a.gone && { let k = a.k * (self.stretch(a, &v) - a.dp); k * a.slack < 0.0 || k > a.hi || k < a.lo } })
                || self.slips.iter().any(|b| !b.off && b.b.a > 0.0 && !b.b.base && b.b.f <= 0.0 && b.hold(b.slip(x0) + lam * b.rate(full), 1.0).is_some_and(|h| h.da > 0.0))
                || lam > 0.0 && self.rubs.iter().any(|r| r.gap > 0.0)
        || if self.cb.is_empty() && self.cs.is_empty() { false } else {
            self.push(&mut vec![0.0; v.len()], 1.0, &v, 1.0) != Some(0)
        }
    }

    /// One stage: the load from that of its start to the whole one, then what par asks for; x – the displacements at its start, changed to those at the
    /// whole load. back – the state after it is that at the whole load, too.
    fn go(&mut self, x_: &mut Vec<f64>, par: Par, back_: bool, report: Report<'_>) -> Result<Out, String> {
        let n = self.m.pat.n;
        let mut x = x_.clone();
        let x0 = self.spread(&x);
        let grown = |s: &Sim<'_>, x: &[f64]| { let mut u = s.spread(x); axpy(&mut u, -1.0, &x0); umax(&u) };
        let (mut lam, mut fs) = (0.0, 1.0);
        let mut events: Vec<Event> = Vec::new();
        let mut steps = Vec::new();
        let mut last = 0usize;
        // the load the first point yields at: the elastic solution scaled
        self.at = 1.0;
        self.set_lam(1.0);
        self.lost = false;
        let ue = self.guide(&self.state(&x, &self.load(1.0), 1.0).r);
        let full = self.spread(&ue);
        let mut lam_el = if self.big { 0.0 } else if !self.yields_at(&x0, &full, par.lam_max) { par.lam_max } else {
            let (mut a, mut b) = (0.0, par.lam_max);
            for _ in 0..24 { let c = 0.5 * (a + b); if self.yields_at(&x0, &full, c) { b = c; } else { a = c; } }
            a
        };
        let few = if self.own { 30 } else if self.big { 7 } else { 4 };                 // (iterations of an easy step)
        let mut full: Option<Out> = None;                          // (the results at λ = 1)
        #[allow(clippy::type_complexity)]
        let mut kept: Option<(Vec<f64>, Vec<Tet>, Vec<Axis>, Vec<Slip>, Vec<Rub>, Vec<f64>, Vec<CBar>, Vec<CShell>)> = None;     // (the state then)
        let mut over = true;
        let mut uc = vec![0.0; n];
        for stage_ in 0..2 {
            if stage_ == 1 && (!par.fs || !over) { break; }
            // the parameter of the stage: from – to; the first step, the longest one
            let end = if stage_ == 0 { par.lam_max } else { F_MAX };
            let mut t = if stage_ == 0 { 0.0 } else { 1.0 };
            let mut dt = if stage_ == 0 { if self.big { 0.05 } else if lam_el >= end { end } else if lam_el > par.acc { lam_el } else { 0.05 } } else { 0.1 };
            let mut prev: Option<(f64, Vec<f64>)> = None;            // (the last growth of the displacements)
            let mut rate: Option<f64> = None;                        // (its size over the parameter)
            let mut jump: Option<(f64, f64)> = None;                 // (the step refused as a jump, its displacements)
            while t < end * (1.0 - 1e-12) {
                let to = if stage_ == 0 && t < 1.0 { (t + dt).min(1.0) } else { (t + dt).min(end) };
                let (l, fr) = if stage_ == 0 { (to, 1.0) } else { (lam, to) };
                self.at = l.min(1.0);
                self.set_lam(l);
                let f = self.load(l);
                let start = x.clone();
                let was_k = self.ks.clone();
                let was_m: Vec<_> = self.rubs.iter().map(|r| r.m).collect();
                let was_t: Vec<f64> = self.slips.iter().map(|b| b.tm).collect();
                let mut turns = 0;
                if let Some((d, g)) = &prev {                   // the growth goes on – when that is nearer to the balance
                    let mut y = x.clone();
                    axpy(&mut y, (to - t) / d, g);
                    if self.state(&y, &f, fr).res < self.state(&x, &f, fr).res { x = y; }
                } else if stage_ == 0 && t == 0.0 {
                    let mut y = x.clone();
                    axpy(&mut y, to, &ue);
                    if !self.big || self.state(&y, &f, fr).res < self.state(&x, &f, fr).res { x = y; }
                }
                if self.slips.iter().any(|b| b.b.f > 0.0) {
                    let st = self.state(&x, &f, fr);
                    for (s, g) in self.grip(&x, &st).into_iter().enumerate() { self.slips[s].tm = g; }
                }
                let mut its = 0;
                let ok = loop {
                    let got = self.balance(&mut x, &f, fr, par.tol, &mut || report(lam, fs, last))?;
                    let mut far = umax(&self.spread(&x)) > if self.big { 20.0 } else { 0.5 } * self.size;     // (far beyond small displacements)
                    if self.big && got.is_ok() {
                        // a jump to another shape: the balance beyond a snap-through
                        let by = |d: &[f64]| umax(&self.spread(d));
                        let mut g = x.clone();
                        axpy(&mut g, -1.0, &start);
                        let g = by(&g);
                        if g > JUMP.0 * (to - t) * rate.unwrap_or(by(&ue)) && g > JUMP.1 * self.size && !jump.is_some_and(|(d, q)| to - t < d && g <= JUMP.2 * q) {
                            jump = Some((to - t, g));
                            far = true;
                            self.lost = true;
                        }
                    }
                    match got {
                        Ok((st, i)) if !far => {
                            its += i;
                            // a bar that breaks: the first over its strength the most; the balance again without it
                            let u = self.spread(&x);
                            let b = self.axes.iter().enumerate().filter(|(_, a)| !a.gone && !a.yields).map(|(i, a)| {
                                let k = if a.pull.is_some() { 0.0 } else { a.force(self.stretch(a, &u), 1.0).0 };
                                (i, if k > a.hi { k / a.hi } else if k < a.lo { k / a.lo } else { 0.0 })
                            }).filter(|b| b.1 > 1.0 + 1e-9).max_by(|a, b| a.1.total_cmp(&b.1));
                            if let Some((i, _)) = b {
                                if dt > par.acc && t > 0.0 && l > t + par.acc && stage_ == 0 { break None; }   // (nearer to its load first)
                                let k = self.stretch(&self.axes[i], &u) > 0.0;
                                self.axes[i].gone = true;
                                self.tired = true;
                                events.push((l, self.axes[i].b, N_T[!k as usize]));
                                let f = self.load(l);
                                match self.balance(&mut x, &f, fr, par.tol, &mut || report(lam, fs, last))? { Ok(_) => continue, Err(_) => { over = false; break None; } }
                            }
                            // the strength of the bonds agreeing with the pressure on the bars
                            let g = self.grip(&x, &st);
                            let (mut a, mut b) = (0.0, 0.0);
                            for (s, g) in self.slips.iter().zip(&g) { a += s.b.a * (s.tm - g).abs(); b += s.b.a * g; }
                            if a > 2e-3 * b && turns < 12 {
                                turns += 1;
                                for (s, g) in self.slips.iter_mut().zip(&g) { s.tm = if turns < 5 { *g } else { 0.5 * (s.tm + g) }; }
                                continue;
                            }
                            break Some(st);
                        }
                        _ => break None,
                    }
                };
                match ok {
                    Some(st) => {
                        last = st.hits.iter().filter(|h| h.is_some()).count() + st.cells;
                        self.lost = false;
                        if self.big && stage_ == 0 && last == 0 && lam_el == t { lam_el = to; }
                        let was: Vec<bool> = self.axes.iter().map(|a| a.dp != 0.0).collect();
                        self.keep(&x, &st, fr);
                        for (a, w) in self.axes.iter().zip(was) { if a.dp != 0.0 && !w { events.push((l, a.b, Y_T[(a.dp < 0.0) as usize])); } }
                        let mut g = x.clone();
                        axpy(&mut g, -1.0, &start);
                        uc = g.clone();
                        rate = Some(umax(&self.spread(&g)) / (to - t));
                        jump = None;
                        prev = Some((to - t, g));
                        t = to;
                        if stage_ == 0 { lam = t } else { fs = t }
                        steps.push((lam, if stage_ == 0 { 0.0 } else { fs }, grown(self, &x), last, its));
                        report(lam, fs, last)?;
                        if stage_ == 0 && t == 1.0 && (par.fs || par.lam_max > 1.0) { full = Some(self.results(&x, lam, 1.0)); }
                        if stage_ == 0 && t == 1.0 && back_ { kept = Some((x.clone(), self.tets.clone(), self.axes.clone(), self.slips.clone(), self.rubs.clone(), self.ks.clone(), self.cb.clone(), self.cs.clone())); }
                        if self.big { dt *= if its <= few { 1.6 } else if its > 2 * few { 0.6 } else { 1.0 }; }
                        else if stage_ == 0 && last > 0 && t <= lam_el * 1.000001 { dt = ((end.min(1.0) - lam_el) / 8.0).max(4.0 * par.acc); }
                        else if stage_ == 0 && t <= lam_el * 1.000001 { dt = ((1.0 - lam_el).abs() / 8.0).max(0.1 * lam_el).max(4.0 * par.acc); }
                        else if its <= few { dt *= 1.6; } else if its > 3 * few { dt *= 0.7; }
                        dt = dt.min(if stage_ == 0 { 0.25 * t.max(0.4) } else { 0.2 });
                    }
                    None => {
                        let mut g = x.clone();
                        axpy(&mut g, -1.0, &start);
                        x = start;
                        self.ks = was_k;
                        for (r, m) in self.rubs.iter_mut().zip(was_m) { r.m = m; }
                        for (s, t) in self.slips.iter_mut().zip(was_t) { s.tm = t; }
                        self.tired = true;
                        prev = None;
                        if !over || dt.min(to - t) <= par.acc * t.max(0.2) * 1.0001 { 
                            over = false;
                            let far = umax(&self.spread(&g));
                            if far.is_finite() && !self.rubs.is_empty() && far > self.size { for v in g.iter_mut() { *v *= self.size / far; } }    // (parts sliding away)
                            if far.is_finite() && (far < 1e3 * self.size || !self.rubs.is_empty()) { uc = g; }
                            break;
                        }
                        dt = (0.4 * dt.min(to - t)).max(par.acc * t.max(0.2));
                    }
                }
            }
        }
        self.at = lam.min(1.0);
        self.set_lam(lam);
        let end = self.results(&x, lam, fs);
        let (pu, bonds_u, touch_u) = (end.pe.clone(), end.bonds.clone(), end.touch.clone());
        let faces_u = Faces { shells: end.faces.shells.clone(), bars: end.faces.bars.clone() };
        let o = full.unwrap_or(end);
        if let Some((x, t, a, s, r, k, b, c)) = kept { (*x_, self.tets, self.axes, self.slips, self.rubs, self.ks, self.cb, self.cs) = (x, t, a, s, r, k, b, c); self.tired = true; } else { *x_ = x; }
        Ok(Out { fs: if par.fs { fs } else { 0.0 }, over, uc: self.spread(&uc), events, steps, lam_el, factors: self.factors, lam_u: lam, pu, bonds_u, touch_u, faces_u, lost: self.lost && !over, ..o })
    }

    /// The state x at the load λ, the strength / red.
    fn results(&self, x: &[f64], lam: f64, red: f64) -> Out {
        let u = self.spread(x);
        let m = &*self.m;
        let gone: Vec<bool> = { let mut g = vec![false; m.bars.len()]; for a in &self.axes { g[a.b] = a.gone; } g };
        let was = (1.0 - lam).max(0.0);
        let fl: Vec<[f64; 12]> = self.fl.iter().zip(&self.fla).zip(&gone).map(|((f, a), &g)| if g { [0.0; 12] } else { std::array::from_fn(|c| f[c] * lam + a[c] * was) }).collect();
        let (mut f, mut sh, mut s) = m.post(&u, &fl, |_| None, |_| None);
        if let Some(h) = &self.heat {
            for (o, q) in f.iter_mut().flatten().zip(h.now(lam, &h.a.1, &h.b.1)) { *o -= q; }
            for (o, q) in sh.iter_mut().flatten().zip(h.now(lam, &h.a.2, &h.b.2)) { *o -= q; }
            for (o, q) in s.iter_mut().flatten().zip(h.now(lam, &h.a.3, &h.b.3)) { *o -= q; }
        }
        let z = &self.past;
        for b in 0..f.len() { if let Some(w) = z.of(&z.b, b) { let q = mul(&m.kl[b], &m.bar_u(b, w)); for c in 0..12 { f[b][c] -= q[c]; } } }
        sh.par_iter_mut().enumerate().for_each(|(e, o)| if let Some(w) = z.of(&z.s, e) { let q = m.sg[e].forces(&m.sp[e], &m.shell_u(e, w), None).0; for c in 0..8 { o[c] -= q[c]; } });
        s.par_iter_mut().enumerate().for_each(|(e, o)| if let Some(w) = z.of(&z.t, e) { let q = tet_stress(&m.tet_x(e), &iso_d(m.tm[e]), &m.tet_u(e, w)); for c in 0..60 { o[c] -= q[c]; } });
        let mut state = vec![EL; m.bars.len()];
        // the elements with an own tangent
        let nan = f64::NAN;
        let mut faces = Faces::default();
        if self.cells() {
            faces.bars = vec![[nan; 5]; m.bars.len()];
            faces.shells = vec![[nan; 8]; m.sn.len()];
            let b: Vec<_> = self.cb.par_iter().map(|c| c.on.then(|| (self.eval_bar(c, &u, red, false).g, c.stresses(m, red)))).collect();
            for (c, e) in self.cb.iter().zip(b) {
                let Some((g, s)) = e else { f[c.b] = [0.0; 12]; continue };
                let q = if gone[c.b] { [0.0; 12] } else { self.span(c.b) };
                f[c.b] = std::array::from_fn(|k| g[k] - q[k]);
                if let Some(s) = s { faces.bars[c.b] = s; if s[4] > 0.0 { state[c.b] = YIELD; } }
            }
            let s: Vec<_> = self.cs.par_iter().map(|c| c.on.then(|| c.forces(m, self.big, &self.shell24(c.e, &u), red))).collect();
            for (c, e) in self.cs.iter().zip(s) {
                let Some((g, s)) = e else { sh[c.e] = [0.0; 8]; continue };
                sh[c.e] = g;
                if let Some(s) = s { faces.shells[c.e] = s; }
            }
        }
        for a in &self.axes {
            if let (false, Some(q)) = (self.big, self.missing(a, &u)) { for c in 0..12 { f[a.b][c] -= q[c]; } }
            state[a.b] = if a.gone { BROKEN } else { a.force(self.stretch(a, &u), self.at).1 };
        }
        // the reactions: of the elastic model less what the laws take away
        let load = self.full_load(lam);
        let held = match &self.heat { Some(h) => load.iter().zip(h.free(lam)).map(|(a, b)| a + b).collect(), None => load.clone() };
        let mut r = m.reactions(&u, &held, |_| None, |_| None, |b| mul(&m.kl[b], &m.bar_u(b, &u)));
        let mut g = Vec::new();
        self.nodal(&mut g, |i, q, ue| {
            let t = &self.tets[i];
            let (tr, e) = Self::trial(t, q, ue);
            let s = hit(&t.law.over(red), t.m, t.p[q].al, self.ks[4 * i + q], &tr).map_or(tr, |h| h.s);
            Some(std::array::from_fn(|c| if self.big { -s[c] } else { e[c] - s[c] }))
        }, &u, true);
        if self.cells() { self.push(&mut g, -1.0, &u, red); }
        if !self.big { for a in &self.axes { if let Some(q) = self.missing(a, &u) { m.bar_add(&mut g, a.b, &q, 1.0); } } }
        for b in &self.slips { b.put(&mut g, b.missing(&u, red)); }
        self.untouched(&mut g, &u);
        // the values of the points carried to the nodes: the linear function nearest to them
        let pt = touch_points();
        let touch = m.touch.par_iter().zip(&self.rubs).map(|(t, r)| {
            let v: [[f64; 4]; TQ] = std::array::from_fn(|p| {
                let d = r.jump(t, p, &u, &pt[p].0);
                let s = r.at(t, p, &d).0;
                if t.kn == 0.0 { [0.0; 4] } else { [-s[0], s[1].hypot(s[2]), (d[0] + r.gap).max(0.0), d[1].hypot(d[2])] }
            });
            let l: [V3; TQ] = std::array::from_fn(|p| { let f = &pt[p].0; [f[0] + 0.5 * (f[3] + f[5]), f[1] + 0.5 * (f[3] + f[4]), f[2] + 0.5 * (f[4] + f[5])] });
            let mut o = [0.0; 28];
            for q in 0..4 {
                let m = v.iter().zip(&pt).map(|(v, p)| v[q] * p.1).sum::<f64>();
                let s: f64 = l.iter().zip(&pt).map(|(l, p)| p.1 * (l[0] - 1.0 / 3.0).powi(2)).sum::<f64>() * 1.5;      // Σ (Li − ⅓)(Lj − ⅓) = s (δij − ⅓)
                let c: V3 = std::array::from_fn(|i| m + v.iter().zip(&l).zip(&pt).map(|((v, l), p)| p.1 * (v[q] - m) * (l[i] - 1.0 / 3.0)).sum::<f64>() / s);
                for (n, x) in [c[0], c[1], c[2], 0.5 * (c[0] + c[1]), 0.5 * (c[1] + c[2]), 0.5 * (c[2] + c[0])].into_iter().enumerate() { o[4 * n + q] = x.max(0.0); }
            }
            for (p, (v, (_, w))) in v.iter().zip(&pt).enumerate() {
                o[24] += w * v[0];
                o[25] += w * v[1];
                if v[0] > 0.0 { o[26] += w; if v[1] >= r.m[p] * (1.0 - 1e-6) { o[27] += w; } }
            }
            o
        }).collect();
        let bonds = self.slips.iter().map(|b| { let s = b.slip(&u); let (t, da) = b.hold(s, red).map_or((b.b.k * s, 0.0), |h| (h.s, h.da));
                                                [s, t, if b.b.red { b.tm / red } else { b.tm }, b.al + da] }).collect();
        for d in 0..r.len() { if m.fix[d] { r[d] -= g[d]; } }
        if !self.off.is_empty() { for d in 0..r.len() { if m.fix[d] { r[d] -= self.off[d]; } r[d] += self.offs[d]; } }
        // the stresses of the points carried to the nodes, there kept within the law
        let mut pe = vec![[0.0; 10]; m.tn.len()];
        const A: f64 = 0.585_410_196_624_968_5;
        const B: f64 = 0.138_196_601_125_010_5;
        let part: Vec<(usize, [f64; 60], [f64; 10])> = self.tets.par_iter().enumerate().map(|(i, t)| {
            let ue = self.tet_rel(t.e, &u);
            let law = t.law.over(red);
            let sp: [[f64; 6]; 4] = std::array::from_fn(|q| { let tr = Self::trial(t, q, &ue).0; hit(&law, t.m, t.p[q].al, self.ks[4 * i + q], &tr).map_or(tr, |h| h.s) });
            let sp: [[f64; 6]; 4] = if t.big { std::array::from_fn(|q| cauchy(&grad_f(&t.p[q].g, &ue), &sp[q])) } else { sp };
            let al: [f64; 4] = std::array::from_fn(|q| t.p[q].al);
            let top = al.iter().fold(0.0, |a: f64, b| a.max(*b));
            let (mut o, mut p) = ([0.0; 60], [0.0; 10]);
            for n in 0..10 {
                let mut l = [0.0; 4];
                if n < 4 { l[n] = 1.0; } else { let (i, j) = TET_E[n - 4]; l[i] = 0.5; l[j] = 0.5; }
                let c = l.map(|v| (v - B) / (A - B));
                let v: [f64; 6] = std::array::from_fn(|k| (0..4).map(|q| c[q] * sp[q][k]).sum());
                let v = within(&law, t.m, top, &v);
                o[6 * n..6 * n + 6].copy_from_slice(&v);
                p[n] = (0..4).map(|q| c[q] * al[q]).sum::<f64>().clamp(0.0, top);
            }
            (t.e, o, p)
        }).collect();
        for (e, o, p) in part { s[e] = o; pe[e] = p; }
        Out { u, r, f, sh, s, pe, lam, fs: 0.0, over: true, uc: Vec::new(), state, gone, events: Vec::new(), load, steps: Vec::new(), lam_el: 0.0, factors: 0, lam_u: lam, pu: Vec::new(), bonds, bonds_u: Vec::new(), touch, touch_u: Vec::new(), faces, faces_u: Faces::default(), lost: false, from: Vec::new() }
    }
}

/// The equivalent strain √(2/3 e:e) of the deviator (γ as engineering strains).
fn equiv(e: &[f64; 6]) -> f64 {
    let m = (e[0] + e[1] + e[2]) / 3.0;
    let d = [e[0] - m, e[1] - m, e[2] - m];
    (2.0 / 3.0 * (d[0] * d[0] + d[1] * d[1] + d[2] * d[2] + 0.5 * (e[3] * e[3] + e[4] * e[4] + e[5] * e[5]))).sqrt()
}

/// o += w (Bᵀ d B + g · S g) of a point with the gradient of the position f, the stress s (large displacements).
fn add_big(o: &mut Tri30, g: &Dn, f: &Sq<3>, d: &Sq<6>, s: &[f64; 6], w: f64) {
    let b: [[V3; 6]; 10] = std::array::from_fn(|n| {
        let g = &g[n];
        [std::array::from_fn(|i| f[i][0] * g[0]), std::array::from_fn(|i| f[i][1] * g[1]), std::array::from_fn(|i| f[i][2] * g[2]),
         std::array::from_fn(|i| f[i][0] * g[1] + f[i][1] * g[0]), std::array::from_fn(|i| f[i][1] * g[2] + f[i][2] * g[1]), std::array::from_fn(|i| f[i][2] * g[0] + f[i][0] * g[2])]
    });
    for n in 0..10 {
        let db: [V3; 6] = std::array::from_fn(|r| std::array::from_fn(|j| w * (0..6).map(|c| d[r][c] * b[n][c][j]).sum::<f64>()));
        let sg = bt_s(&g[n], s);
        for a in n..10 {
            let k = &mut o[blk(a, n)..blk(a, n) + 9];
            let v = w * (g[a][0] * sg[0] + g[a][1] * sg[1] + g[a][2] * sg[2]);
            for i in 0..3 { for j in 0..3 { k[3 * i + j] += (0..6).map(|r| b[a][r][i] * db[r][j]).sum::<f64>() + if i == j { v } else { 0.0 }; } }
        }
    }
}

/// o += w Bᵀ d B of one point (the blocks a ≥ b).
fn add_k(o: &mut Tri30, g: &Dn, d: &Sq<6>, w: f64) {
    for b in 0..10 {
        let gb = &g[b];
        let mut db = [[0.0; 6]; 3];
        for i in 0..6 {
            db[0][i] = w * (d[i][0] * gb[0] + d[i][3] * gb[1] + d[i][5] * gb[2]);
            db[1][i] = w * (d[i][1] * gb[1] + d[i][3] * gb[0] + d[i][4] * gb[2]);
            db[2][i] = w * (d[i][2] * gb[2] + d[i][4] * gb[1] + d[i][5] * gb[0]);
        }
        for a in b..10 {
            let k = &mut o[blk(a, b)..blk(a, b) + 9];
            for c in 0..3 { let f = bt_s(&g[a], &db[c]); for r in 0..3 { k[3 * r + c] += f[r]; } }
        }
    }
}
