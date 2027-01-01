//! Reinforced concrete shells by EN 1992-1-1:2004+AC:2008 with the Polish National Annex: the required reinforcement of the four
//! layers (x, y at the bottom, x, y at the top), crack widths, stresses, the stiffness of cracked sections and the deflection of
//! the model with it. Units: m, kN, kPa. The local axes of a shell: z up, the bottom at −h/2; a strain at z is ε − z·κ, so a
//! positive moment stretches the bottom (as the forces of the shells).

use crate::elem::*;
use crate::fem::{shell_nodes, Fem};
use rayon::prelude::*;

type V6 = [f64; 6];

/// A shell element: the section, the directions and levels of the bars, the materials, the settings of the design.
#[derive(Clone, Copy, Default)]
pub struct Sec {
    pub h: f64,
    /// the direction of the x bars in the local axes (cos, sin)
    pub cs: [f64; 2],
    /// the distance of the bar axes from their surface, the diameters: xb, yb, xt, yt
    pub a: [f64; 4],
    pub fi: [f64; 4],
    pub fck: f64, pub fctm: f64, pub ecm: f64, pub creep: f64, pub fyk: f64, pub es: f64,
    /// the crack widths allowed at the bottom, at the top
    pub w: [f64; 2],
    /// minimum reinforcement on both whole surfaces, compression reinforcement allowed, the vertical bars of a wall (0 none, 1 x, 2 y),
    /// the minimum for crack control
    pub full: bool, pub comp: bool, pub vert: u8, pub cmin: bool,
}
pub const NSEC: usize = 23;
impl Sec {
    pub fn new(p: &[f64; NSEC]) -> Sec {
        Sec { h: p[0], cs: [p[1], p[2]], a: [p[3], p[4], p[5], p[6]], fi: [p[7], p[8], p[9], p[10]], fck: p[11], fctm: p[12], ecm: p[13],
              creep: p[14], fyk: p[15], es: p[16], w: [p[17], p[18]], full: p[19] != 0.0, comp: p[20] != 0.0, vert: p[21] as u8, cmin: p[22] != 0.0 }
    }
    /// The level z of the bars of a layer.
    fn z(&self, k: usize) -> f64 { if k < 2 { self.a[k] - self.h / 2.0 } else { self.h / 2.0 - self.a[k] } }
    fn bar(&self, k: usize) -> f64 { std::f64::consts::PI * self.fi[k] * self.fi[k] / 4.0 }
    fn eceff(&self) -> f64 { self.ecm / (1.0 + self.creep) }
}

/// Forces nx ny nxy mx my mxy (tension, the bottom stretched – positive) in axes turned by the angle (cos, sin).
pub fn turn(s: &V6, [c, d]: [f64; 2]) -> V6 {
    let f = |x: f64, y: f64, t: f64| [c * c * x + d * d * y + 2.0 * c * d * t, d * d * x + c * c * y - 2.0 * c * d * t, c * d * (y - x) + (c * c - d * d) * t];
    let (n, m) = (f(s[0], s[1], s[2]), f(s[3], s[4], s[5]));
    [n[0], n[1], n[2], m[0], m[1], m[2]]
}

/// The larger principal value of a plane tensor.
fn prin(x: f64, y: f64, t: f64) -> f64 { (x + y) / 2.0 + ((x - y) * (x - y) / 4.0 + t * t).sqrt() }

/// The stresses x, y, xy of the uncracked section at a face (0 – bottom, 1 – top).
fn at_face(s: &V6, h: f64, face: usize) -> [f64; 3] {
    let (a, w) = (1.0 / h, if face == 0 { 6.0 } else { -6.0 } / (h * h));
    std::array::from_fn(|i| s[i] * a + w * s[3 + i])
}

/// The largest tensile stress of the uncracked section at the surfaces.
pub fn sigma1(s: &V6, h: f64) -> f64 {
    let f = |q: usize| { let [x, y, t] = at_face(s, h, q); prin(x, y, t) };
    f(0).max(f(1))
}

// ------------------------------------------------------------------------------------------------ ultimate limit state
/// The rectangular stress block (3.1.7(3)): λ, η, εcu3, εc3.
pub fn block(fck: f64) -> (f64, f64, f64, f64) {
    let f = fck / 1000.0;
    if f <= 50.0 { return (0.8, 1.0, 3.5e-3, 1.75e-3); }
    let g = (90.0 - f) / 100.0;
    (0.8 - (f - 50.0) / 400.0, 1.0 - (f - 50.0) / 200.0, 1e-3 * (2.6 + 35.0 * g.powi(4)), 1e-3 * (1.75 + 0.55 * (f - 50.0) / 40.0))
}

/// Design strengths.
#[derive(Clone, Copy)]
pub struct Mat { pub fcd: f64, pub fyd: f64, pub es: f64, pub fck: f64 }

/// One strip 1 m wide: the axial force n (tension +), the moment m stretching the considered face; d – the depth of the bars of that
/// face, d2 – of the bars of the other face from the compressed surface. (the bars of the face – negative when they
/// are compressed, the bars of the other face, the use of the concrete without compression reinforcement).
pub fn strip(n: f64, m: f64, h: f64, d: f64, d2: f64, q: &Mat) -> (f64, f64, f64) {
    let (la, eta, ecu, ec3) = block(q.fck);
    let fc = eta * q.fcd;
    let (z1, z2) = (d - h / 2.0, h / 2.0 - d2);
    let e0 = (h / 30.0).max(0.02);                              // 6.1(4)
    let m = if n < 0.0 { m.max(-n * e0) } else { m };
    let ms = m - n * z1;
    if ms <= 0.0 {                                              // the whole section in tension: no concrete
        return (((m + n * z2) / (z1 + z2) / q.fyd).max(0.0), 0.0, 0.0);
    }
    let xb = ecu / (ecu + q.fyd / q.es) * d;                    // the bars still yield
    let yb = la * xb;
    let mb = fc * yb * (d - yb / 2.0);
    if n < 0.0 {                                                // compression: the concrete alone
        let y0 = -n / fc;
        let lev = h - 2.0 * m / -n;
        if lev > 0.0 && y0 <= lev { return (0.0, 0.0, y0 / lev); }
    }
    if ms <= mb {
        let y = d - (d * d - 2.0 * ms / fc).max(0.0).sqrt();
        return (((fc * y + n) / q.fyd).max(0.0), 0.0, ms / mb);
    }
    // compression reinforcement: the neutral axis at the limit of yielding
    let steel = |e: f64| (q.es * e).clamp(-q.fyd, q.fyd);
    let s2 = steel(ecu * (xb - d2) / xb);
    let us = ms / mb;
    if s2 > 0.0 {
        let a2 = (ms - mb) / (s2 * (d - d2));
        let a1 = (fc * yb + a2 * s2 + n) / q.fyd;
        if a1 >= 0.0 { return (a1, a2, us); }
    }
    // mostly compressed: the strain state with the least reinforcement (6.1, Figure 6.1)
    let lim = |x: f64| if x <= h { ecu } else { ec3 * x / (x - (1.0 - ec3 / ecu) * h) };
    let mut best = (f64::INFINITY, 0.0, 0.0);
    for i in 0..=240 {
        let x = xb * (20.0 * h / xb).powf(i as f64 / 240.0);
        let e = lim(x);
        let (e1, e2) = (e * (x - d) / x, e * (x - d2) / x);     // compression +
        let y = (la * x).min(h);
        let (s1, s2) = (steel(e1), steel(e2));
        let (rn, rm) = (-n - fc * y, m - fc * y * (h - y) / 2.0);
        // A1 s1 + A2 s2 = rn, −A1 s1 z1 + A2 s2 z2 = rm
        let f2 = (rm + rn * z1) / (z1 + z2);
        let f1 = rn - f2;
        let a = |f: f64, s: f64| if f.abs() < 1e-9 * fc * h { 0.0 } else { f / s };
        let (a1, a2) = (a(f1, s1), a(f2, s2));
        if a1 >= 0.0 && a2 >= 0.0 && a1 + a2 < best.0 { best = (a1 + a2, a1 * -s1.signum(), a2); }
    }
    let y0 = -n / fc;
    let u = (y0 / (h - 2.0 * m / -n).max(1e-3 * h)).max(us);
    if best.0.is_finite() { (best.1, best.2, u) } else { (0.0, 0.0, u) }
}

/// The tension the bars of the directions x, y must carry in a membrane layer (Annex F, the optimum θ = 45°).
fn membrane(nx: f64, ny: f64, t: f64) -> [f64; 2] {
    let a = t.abs();
    if nx >= -a && ny >= -a { return [nx + a, ny + a]; }
    if nx <= ny { [0.0, (ny + t * t / -nx).max(0.0)] } else { [(nx + t * t / -ny).max(0.0), 0.0] }
}

/// What a combination of the ultimate limit state needs: the bars in tension, in compression, the use of the concrete.
struct Uls { ten: [f64; 4], com: [f64; 4], use_: f64, strut: f64 }

fn uls(s: &V6, e: &Sec, q: &Mat) -> Uls {
    let h = e.h;
    let z = 0.9 * (h - (e.a[0] + e.a[1] + e.a[2] + e.a[3]) / 4.0);
    let lay = |g: f64| [s[0] / 2.0 + g * s[3] / z, s[1] / 2.0 + g * s[4] / z, s[2] / 2.0 + g * s[5] / z];
    let (b, t) = (lay(1.0), lay(-1.0));
    let (fb, ft) = (membrane(b[0], b[1], b[2]), membrane(t[0], t[1], t[2]));
    let mut o = Uls { ten: [0.0; 4], com: [0.0; 4], use_: 0.0, strut: 0.0 };
    let twist = b[2] * t[2] < 0.0;                              // opposite shears of the faces: a twisting moment
    for i in 0..2 {
        // the addition of the shear to the force of a face; common to both faces – an axial force, the rest – a moment
        let (db, dt) = (if fb[i] > 0.0 { fb[i] - b[i] } else { 0.0 }, if ft[i] > 0.0 { ft[i] - t[i] } else { 0.0 });
        let c = if twist { 0.0 } else { db.min(dt) };
        let n = s[i] + 2.0 * c;
        for (f, m, d) in [(0, s[3 + i], db), (1, -s[3 + i], dt)] {
            let m = m + (d - c) * z;
            if m <= 0.0 && n <= 0.0 && !(m == 0.0 && n < 0.0) { continue; }
            let (k, r) = (2 * f + i, 2 * (1 - f) + i);
            let (a1, a2, u) = strip(n, m, h, h - e.a[k], e.a[r], q);
            if a1 < 0.0 { o.com[k] = o.com[k].max(-a1); } else { o.ten[k] = o.ten[k].max(a1); }
            o.com[r] = o.com[r].max(a2);
            o.use_ = o.use_.max(u);
        }
    }
    // the inclined compression between the cracks (F.4): ν·fcd
    let nu = 0.6 * (1.0 - e.fck / 250_000.0);
    for (l, g) in [(b, 1.0), (t, -1.0)] {
        let a = l[2].abs();
        if l[0] >= -a && l[1] >= -a {
            let sc = 2.0 * (s[2] / h + g * s[5] / (z * (h - z))).abs();
            o.strut = o.strut.max(sc / (nu * q.fcd));
        }
    }
    o
}

// ------------------------------------------------------------------------------------------------ cracked section
const NL: usize = 40;

/// No-tension concrete with cracks turning with the principal strains, layers at zs of the thickness t: the stiffness (secant =
/// tangent) in N, M over ε, κ for the strains e.
fn concrete(e: &V6, h: f64, ec: f64, k: &mut Sq<6>) {
    let t = h / NL as f64;
    for l in 0..NL {
        let z = -h / 2.0 + (l as f64 + 0.5) * t;
        let (x, y, g) = (e[0] - z * e[3], e[1] - z * e[4], e[2] - z * e[5]);
        let (m, dx) = ((x + y) / 2.0, (x - y) / 2.0);
        let r = (dx * dx + g * g / 4.0).sqrt();
        let (e1, e2) = (m + r, m - r);
        const SOFT: f64 = 1e-6;
        let (s1, s2) = (if e1 < 0.0 { ec } else { SOFT * ec }, if e2 < 0.0 { ec } else { SOFT * ec });
        let (c2, sc) = if r > 1e-30 { (0.5 + 0.5 * dx / r, 0.25 * g / r) } else { (1.0, 0.0) };
        let s2_ = 1.0 - c2;
        let gg = if r > 1e-30 { (s1 * e1 - s2 * e2) / (2.0 * (e1 - e2)) } else { 0.25 * (s1 + s2) };
        let (p1, p2, p3) = ([c2, s2_, sc], [s2_, c2, -sc], [-2.0 * sc, 2.0 * sc, c2 - s2_]);
        for i in 0..3 { for j in 0..3 {
            let v = t * (s1 * p1[i] * p1[j] + s2 * p2[i] * p2[j] + gg * p3[i] * p3[j]);
            k[i][j] += v;
            k[i][j + 3] -= z * v;
            k[i + 3][j] -= z * v;
            k[i + 3][j + 3] += z * z * v;
        } }
    }
}

fn steel(e: &Sec, asx: &[f64; 4], es: f64, k: &mut Sq<6>) {
    for l in 0..4 {
        let (i, z, ea) = (l % 2, e.z(l), es * asx[l]);
        k[i][i] += ea; k[i][i + 3] -= z * ea; k[i + 3][i] -= z * ea; k[i + 3][i + 3] += z * z * ea;
    }
}

/// The uncracked section: concrete with ν and the bars.
fn stiff1(e: &Sec, asx: &[f64; 4], ec: f64, nu: f64) -> Sq<6> {
    let d = plane_d(ec, nu);
    let mut k = [[0.0; 6]; 6];
    for i in 0..3 { for j in 0..3 { k[i][j] = d[i][j] * e.h; k[i + 3][j + 3] = d[i][j] * e.h.powi(3) / 12.0; } }
    steel(e, asx, e.es - ec, &mut k);
    k
}

/// The inverse of a symmetric positive matrix (Gauss–Jordan).
fn inv6(a: &Sq<6>) -> Option<Sq<6>> {
    let mut m = *a;
    let mut o = [[0.0; 6]; 6];
    for (i, r) in o.iter_mut().enumerate() { r[i] = 1.0; }
    for c in 0..6 {
        let p = m[c][c];
        if !(p > 0.0) || !p.is_finite() { return None; }
        for j in 0..6 { m[c][j] /= p; o[c][j] /= p; }
        for r in 0..6 {
            if r == c { continue; }
            let f = m[r][c];
            if f != 0.0 { for j in 0..6 { m[r][j] -= f * m[c][j]; o[r][j] -= f * o[c][j]; } }
        }
    }
    Some(o)
}

fn dot6(a: &V6, b: &V6) -> f64 { (0..6).map(|i| a[i] * b[i]).sum() }

/// The strains of the cracked section under the forces s (the least energy – Newton's method; the secant stiffness is the tangent one)
/// and its stiffness. None – no balance (no bars in tension).
pub fn cracked(e: &Sec, asx: &[f64; 4], s: &V6, ec: f64) -> Option<(V6, Sq<6>)> {
    let k_of = |x: &V6| { let mut k = [[0.0; 6]; 6]; concrete(x, e.h, ec, &mut k); steel(e, asx, e.es, &mut k); k };
    let en = |k: &Sq<6>, x: &V6| 0.5 * dot6(x, &mul(k, x)) - dot6(s, x);
    let mut x = mul(&inv6(&stiff1(e, asx, ec, 0.0))?, s);
    let mut k = k_of(&x);
    let mut w = en(&k, &x);
    for _ in 0..60 {
        let y = mul(&inv6(&k)?, s);
        let dx: V6 = std::array::from_fn(|i| y[i] - x[i]);
        let size = (0..3).map(|i| y[i].abs() + e.h * y[i + 3].abs()).sum::<f64>();
        let step = (0..3).map(|i| dx[i].abs() + e.h * dx[i + 3].abs()).sum::<f64>();
        if step <= 1e-7 * size { return (size < 0.5).then_some((x, k)); }
        let mut f = 1.0;
        loop {
            let q: V6 = std::array::from_fn(|i| x[i] + f * dx[i]);
            let kq = k_of(&q);
            let wq = en(&kq, &q);
            if wq < w || f < 1e-4 { (x, k, w) = (q, kq, wq); break; }
            f *= 0.5;
        }
    }
    let size = (0..3).map(|i| x[i].abs() + e.h * x[i + 3].abs()).sum::<f64>();
    (size < 0.5).then_some((x, k))
}

/// The crack width at a face (0 – bottom, 1 – top) for the strains x of the cracked section (7.3.4, long-term load) and the direction
/// of the tension (cos, sin to the x bars). sp – the spacing of the bars.
pub fn crack_width(e: &Sec, asx: &[f64; 4], sp: &[f64; 4], x: &V6, face: usize) -> (f64, [f64; 2]) {
    let h = e.h;
    let (k, sg) = (2 * face, if face == 0 { -1.0 } else { 1.0 });
    let am = 0.5 * (e.a[k] + e.a[k + 1]);
    let at = |z: f64| (x[0] - z * x[3], x[1] - z * x[4], x[2] - z * x[5]);
    let (ex, ey, g) = at(sg * (h / 2.0 - am));
    let th = 0.5 * g.atan2(ex - ey);
    let (c, s) = (th.cos(), th.sin());
    let along = |z: f64| { let (a, b, g) = at(z); a * c * c + b * s * s + g * c * s };
    // the level of the steel that crosses the crack: the layers weighted by their stiffness across it (not the mean of both layers)
    let (wx, wy) = (asx[k] * c.powi(4), asx[k + 1] * s.powi(4));
    let am = if wx + wy > 0.0 { (e.a[k] * wx + e.a[k + 1] * wy) / (wx + wy) } else { am };
    let e1 = along(sg * (h / 2.0 - am));
    if e1 <= 0.0 { return (0.0, [c, s]); }
    let (eb, eo) = (along(sg * h / 2.0), along(-sg * h / 2.0));
    let (xc, k2) = if eo < 0.0 { (h * -eo / (eb - eo), 0.5) } else { (0.0, (eb + eo) / (2.0 * eb.max(eo))) };
    let mut hc = (2.5 * am).min(h / 2.0);
    if eo < 0.0 { hc = hc.min((h - xc) / 3.0); }
    let far = 1.3 * (h - xc);
    let sr = |i: usize| {
        let (fi, cov) = (e.fi[k + i], e.a[k + i] - e.fi[k + i] / 2.0);
        let rho = asx[k + i] / hc;
        if asx[k + i] <= 0.0 || sp[k + i] > 5.0 * (cov + fi / 2.0) { return far; }
        3.4 * cov + 0.8 * k2 * 0.425 * fi / rho
    };
    let (ca, sa) = (c.abs(), s.abs());
    const S15: f64 = 0.258_819_045_102_520_76;
    let srm = if sa <= S15 { sr(0) } else if ca <= S15 { sr(1) } else { 1.0 / (ca / sr(0) + sa / sr(1)) };
    let rho = (asx[k] * c.powi(4) + asx[k + 1] * s.powi(4)) / hc;
    let ae = e.es / e.ecm;
    let d = if rho > 0.0 { e1 - 0.4 * e.fctm / (e.es * rho) * (1.0 + ae * rho) } else { 0.0 };
    (srm * d.max(0.6 * e1), [c, s])
}

// ------------------------------------------------------------------------------------------------ the forces of combinations
/// The forces of the load cases (case after case, 6 per element) and the factors of the combinations.
pub struct Combos { pub nc: usize, pub f: Vec<f64> }
impl Combos {
    fn len(&self) -> usize { if self.nc == 0 { 0 } else { self.f.len() / self.nc } }
    fn get(&self, s: &[V6], n: usize, e: usize, c: usize) -> V6 {
        let mut o = [0.0; 6];
        for (k, &f) in self.f[c * self.nc..(c + 1) * self.nc].iter().enumerate() {
            if f != 0.0 { let v = &s[k * n + e]; for i in 0..6 { o[i] += f * v[i]; } }
        }
        o
    }
}

pub struct Load { pub s: Vec<V6>, pub n: usize, pub uls: Combos, pub acc: Vec<bool>, pub chr: Combos, pub qp: Combos }

/// The serviceability of a section with given bars.
#[derive(Clone, Copy, Default)]
pub struct Sls {
    /// the crack widths (bottom, top), the direction of the tension at the widest one
    pub w: [f64; 2],
    pub dir: [[f64; 2]; 2],
    /// the largest stress of the bars and of the concrete under the characteristic, the concrete under the quasi-permanent combinations
    pub ss: f64, pub sc: f64, pub scq: f64,
    /// the largest tensile stress of the uncracked concrete / fctm: characteristic (or quasi-permanent), quasi-permanent
    pub cr: f64, pub crq: f64,
    pub fail: bool,
}

const TOL: f64 = 1.0 + 1e-9;

fn conc_max(e: &Sec, x: &V6, ec: f64) -> f64 {
    let f = |z: f64| { let (a, b, g) = (x[0] - z * x[3], x[1] - z * x[4], x[2] - z * x[5]); prin(-a, -b, g / 2.0) };
    ec * f(e.h / 2.0).max(f(-e.h / 2.0)).max(0.0)
}

/// crk – the cracks of the faces: the directions of the tension above fctm, under any combination.
struct Forces { chr: Vec<V6>, qp: Vec<V6>, cr: f64, crq: f64, crk: [Vec<[f64; 2]>; 2] }

fn forces(l: &Load, i: usize, e: &Sec) -> Forces {
    let get = |c: &Combos| -> Vec<V6> { (0..c.len()).map(|k| turn(&c.get(&l.s, l.n, i, k), e.cs)).collect() };
    let (chr, qp) = (get(&l.chr), get(&l.qp));
    let m = |v: &[V6]| v.iter().map(|s| sigma1(s, e.h) / e.fctm).fold(0.0, f64::max);
    let crq = m(&qp);
    let crk = std::array::from_fn(|q| chr.iter().chain(&qp).filter_map(|s| {
        let [x, y, t] = at_face(s, e.h, q);
        let th = 0.5 * (2.0 * t).atan2(x - y);
        (prin(x, y, t) > e.fctm).then(|| [th.cos(), th.sin()])
    }).collect());
    Forces { cr: m(&chr).max(crq), crq, chr, qp, crk }
}

/// The faces with open cracks under the forces s (x – the strains of the cracked section): a face cracks only by its own tension above
/// fctm; the crack is open while s stretches it. The other face – only when the crack goes through (the whole section in tension);
/// otherwise it is the compression zone, and the small tension across it is carried by the uncracked concrete.
fn open(e: &Sec, f: &Forces, s: &V6, x: &V6) -> [bool; 2] {
    let own: [bool; 2] = std::array::from_fn(|q| {
        let [a, b, t] = at_face(s, e.h, q);
        f.crk[q].iter().any(|&[c, d]| a * c * c + b * d * d + 2.0 * t * c * d > 0.0)
    });
    let through = |q: usize| {
        let z = if q == 0 { e.h / 2.0 } else { -e.h / 2.0 };    // (the opposite surface)
        let [a, b, t] = at_face(s, e.h, q);
        let th = 0.5 * (2.0 * t).atan2(a - b);
        let (c, d) = (th.cos(), th.sin());
        let y: [f64; 3] = std::array::from_fn(|i| x[i] - z * x[3 + i]);
        y[0] * c * c + y[1] * d * d + y[2] * c * d > 0.0
    };
    [own[0] || own[1] && through(1), own[1] || own[0] && through(0)]
}

/// Cracks, stresses of a section with the bars asx at the spacings sp.
fn sls(e: &Sec, asx: &[f64; 4], sp: &[f64; 4], f: &Forces) -> Sls {
    let mut o = Sls { cr: f.cr, crq: f.crq, dir: [[1.0, 0.0]; 2], ..Default::default() };
    if f.cr <= 1.0 {                                            // never cracked: the stresses of the whole section
        for (v, q) in [(&f.chr, false), (&f.qp, true)] { for s in v {
            let c = sigma1(&s.map(|x| -x), e.h).max(0.0);
            if q { o.scq = o.scq.max(c); } else { o.sc = o.sc.max(c); }
        } }
        return o;
    }
    let long = e.eceff();
    for s in &f.qp {
        let Some((x, _)) = cracked(e, asx, s, long) else { o.fail = true; continue };
        let op = open(e, f, s, &x);
        for q in 0..2 {
            if !op[q] { continue; }
            let (w, d) = crack_width(e, asx, sp, &x, q);
            if w > o.w[q] { o.w[q] = w; o.dir[q] = d; }
        }
        o.scq = o.scq.max(conc_max(e, &x, long));
    }
    for s in &f.chr {
        // the bars – with creep, the concrete – without it (the less favourable of both)
        match cracked(e, asx, s, long) {
            Some((x, _)) => for l in 0..4 { if asx[l] > 0.0 { o.ss = o.ss.max(e.es * (x[l % 2] - e.z(l) * x[3 + l % 2])); } },
            None => { o.fail = true; continue }
        }
        if let Some((x, _)) = cracked(e, asx, s, e.ecm) { o.sc = o.sc.max(conc_max(e, &x, e.ecm)); }
    }
    o
}

// ------------------------------------------------------------------------------------------------ design
pub const R_ULS: u8 = 1;
pub const R_MIN: u8 = 2;
pub const R_SPACE: u8 = 3;
pub const R_CMIN: u8 = 4;
pub const R_CRACK: u8 = 5;
pub const R_STRESS: u8 = 6;
pub const R_COMP: u8 = 7;
pub const F_CONC: u8 = 1;
pub const F_MAX: u8 = 2;
pub const F_SLS: u8 = 4;

/// The design of an element: the required bars [m²/m] of the layers, those of the ultimate limit state alone (tension), those in
/// compression, what decides, the use of the concrete, the flags (F_…).
#[derive(Clone, Copy, Default)]
pub struct Des { pub req: [f64; 4], pub ten: [f64; 4], pub com: [f64; 4], pub why: [u8; 4], pub use_: f64, pub flag: u8, pub sls: Sls }

/// Table 7.2N: the largest diameter φ* [mm] over the stress [MPa] for wk = 0.4, 0.3, 0.2 mm.
const T72: [(f64, [f64; 3]); 8] = [(160.0, [40.0, 32.0, 25.0]), (200.0, [32.0, 25.0, 16.0]), (240.0, [20.0, 16.0, 12.0]), (280.0, [16.0, 12.0, 8.0]),
    (320.0, [12.0, 10.0, 6.0]), (360.0, [10.0, 8.0, 5.0]), (400.0, [8.0, 6.0, 4.0]), (450.0, [6.0, 5.0, 3.0])];

/// The stress of the bars [kPa] allowed for the diameter φ* [m] and the crack width w [m].
pub fn stress72(fi: f64, w: f64) -> f64 {
    let w = (w * 1000.0).min(0.4);
    let at = |r: &[f64; 3]| if w >= 0.3 { r[1] + (r[0] - r[1]) * (w - 0.3) / 0.1 } else if w >= 0.2 { r[2] + (r[1] - r[2]) * (w - 0.2) / 0.1 } else { r[2] * w / 0.2 };
    let f = fi * 1000.0;
    if f >= at(&T72[0].1) { return 160e3 * (at(&T72[0].1) / f).sqrt(); }
    for p in T72.windows(2) {
        let (a, b) = (at(&p[0].1), at(&p[1].1));
        if f >= b { return 1e3 * (p[0].0 + (p[1].0 - p[0].0) * (a - f) / (a - b)); }
    }
    450e3
}

/// The axial tension of a slab that counts, a part of fctm (7.3.3(1): „without significant axial tension” – an own assumption).
const AXIAL: f64 = 0.05;

/// The minimum bars for crack control (7.3.2) of a strip: n, m – the quasi-permanent forces (m stretches the face). Pure tension (kc = 1)
/// only when the axial tension counts: at the lines of zero moments of a slab a trace of it is not a tie; there – (7.2), bending.
pub fn crack_min(e: &Sec, k: usize, n: f64, m: f64) -> f64 {
    let h = e.h;
    let kf = (1.0 - 0.35 * (h - 0.3) / 0.5).clamp(0.65, 1.0);
    let sn = n / h;
    let fct = e.fctm;
    let w = e.w[k / 2];
    let a = e.a[k];
    let (kc, act, f) = if sn > AXIAL * fct && m.abs() <= n * h / 6.0 {
        (1.0, h / 2.0, fct / 2900.0 * h / (8.0 * a))
    } else {
        let hs = h.min(1.0);
        let k1 = if n < 0.0 { 1.5 } else { 2.0 * hs / (3.0 * h) };
        let kc = (0.4 * (1.0 + sn / (k1 * (h / hs) * fct))).clamp(0.0, 1.0);
        let hcr = if sn < fct { (h * fct / (2.0 * (fct - sn))).min(h) } else { h };
        (kc, hcr, fct / 2900.0 * kc * hcr / (2.0 * a))
    };
    if kc <= 0.0 { return 0.0; }
    kc * kf * fct * act / stress72(e.fi[k] / f, w).min(e.fyk)
}

fn design1(l: &Load, i: usize, e: &Sec) -> Des {
    let h = e.h;
    let mut o = Des::default();
    let mut strut = 0.0f64;
    for c in 0..l.uls.len() {
        let s = turn(&l.uls.get(&l.s, l.n, i, c), e.cs);
        let (gc, gs) = if l.acc[c] { (1.2, 1.0) } else { (1.4, 1.15) };      // NA to 2.4.2.4
        let u = uls(&s, e, &Mat { fcd: e.fck / gc, fyd: e.fyk / gs, es: e.es, fck: e.fck });
        for k in 0..4 { o.ten[k] = o.ten[k].max(u.ten[k]); o.com[k] = o.com[k].max(u.com[k]); }
        o.use_ = o.use_.max(u.use_);
        strut = strut.max(u.strut);
    }
    if strut > 1.0 || o.use_ > 1.0 + 1e-9 && (!e.comp || o.com.iter().all(|&a| a <= 0.0)) { o.flag |= F_CONC; }
    o.use_ = o.use_.max(strut);
    let f = forces(l, i, e);
    let raise = |o: &mut Des, k: usize, a: f64, r: u8| if a > o.req[k] * TOL { o.req[k] = a; o.why[k] = r; };
    for k in 0..4 { let a = o.ten[k]; if a > 1e-9 { raise(&mut o, k, a, R_ULS); } }
    if e.comp { for k in 0..4 { let a = o.com[k]; if a > 1e-9 { raise(&mut o, k, a, R_COMP); } } }
    // the faces in tension: under any combination
    let mut tens = [false; 4];
    for k in 0..4 {
        let sg = if k < 2 { 1.0 } else { -1.0 };
        let j = k % 2;
        tens[k] = o.ten[k] > 1e-9 || f.chr.iter().chain(&f.qp).any(|s| s[j] / h + sg * 6.0 * s[3 + j] / (h * h) + (s[2] / h + sg * 6.0 * s[5] / (h * h)).abs() > 1e-6 * e.fctm);
    }
    // the minimum reinforcement: 9.3.1.1(1) with 9.2.1.1(1), (2) – a secondary direction, 9.6 – walls
    let amin = |k: usize| (0.26 * e.fctm / e.fyk).max(0.0013) * (h - e.a[k]);
    for k in 0..4 {
        if tens[k] || e.full && e.vert == 0 { raise(&mut o, k, amin(k), R_MIN); }
        else if tens[k ^ 1] { let a = 0.2 * o.req[k ^ 1].max(amin(k ^ 1)); raise(&mut o, k, a, R_MIN); }
        if e.vert > 0 {
            let v = 2 * (k / 2) + e.vert as usize - 1;
            if k == v { raise(&mut o, k, 0.001 * h, R_MIN); }
        }
    }
    if e.vert > 0 { for q in 0..2 { let v = 2 * q + e.vert as usize - 1; let a = (0.25 * o.req[v]).max(0.0005 * h); raise(&mut o, v ^ 1, a, R_MIN); } }
    // the minimum for crack control where the face can crack (7.3.2; slabs up to 200 mm without tension – 7.3.3(1))
    if e.cmin {
        for k in 0..4 {
            if !tens[k] { continue; }
            let (j, sg) = (k % 2, if k < 2 { 1.0 } else { -1.0 });
            let a = f.qp.iter().filter(|s| !(h <= 0.2 + 1e-9 && s[j] / h <= AXIAL * e.fctm)).map(|s| crack_min(e, k, s[j], sg * s[3 + j])).fold(0.0, f64::max);
            raise(&mut o, k, a, R_CMIN);
        }
    }
    // the largest spacing (9.3.1.1(3), 9.6.2(3), 9.6.3(2)): the main direction of a face – that of the larger bars
    for k in 0..4 {
        if o.req[k] <= 0.0 { continue; }
        let main = o.ten[k] >= o.ten[k ^ 1] || o.ten[k] > 0.2 * o.ten[k ^ 1];
        let s = if e.vert > 0 || main { (3.0 * h).min(0.4) } else { (3.5 * h).min(0.45) };
        raise(&mut o, k, e.bar(k) / s, R_SPACE);
    }
    // cracks and stresses: more bars where they are too wide / too large
    let spac = |a: &[f64; 4]| -> [f64; 4] { std::array::from_fn(|k| if a[k] > 0.0 { e.bar(k) / a[k] } else { 1e9 }) };
    let cap = 0.04 * h;
    let ratio = |q: &Sls| if q.fail { 1e3 } else { (q.w[0] / e.w[0]).max(q.w[1] / e.w[1]).max(q.ss / (0.8 * e.fyk)) };
    let mut cur = sls(e, &o.req, &spac(&o.req), &f);
    if f.cr > 1.0 && ratio(&cur) > 1.0 + 1e-3 {
        for k in 0..4 { if tens[k] && o.req[k] <= 0.0 { let a = amin(k); raise(&mut o, k, a, R_MIN); } }
        cur = sls(e, &o.req, &spac(&o.req), &f);
        for _ in 0..60 {
            if ratio(&cur) <= 1.0 + 1e-3 { break; }
            let old = o.req;
            let mut why = R_STRESS;
            let g = |r: f64| if r > 1.0 { (r.min(4.0).powf(0.8) - 1.0).clamp(0.002, 1.0) } else { 0.0 };
            let st = g(cur.ss / (0.8 * e.fyk)).max(if cur.fail { 0.5 } else { 0.0 });
            for q in 0..2 {
                let wr = g(cur.w[q] / e.w[q]);
                if wr > 0.0 { why = R_CRACK; }
                let d = cur.dir[q];
                for j in 0..2 {
                    let k = 2 * q + j;
                    let share = (2.0 * d[j] * d[j]).min(1.0);
                    let up = (wr * if share > 0.14 { share } else { 0.0 }).max(if tens[k] { st } else { 0.0 });
                    if up > 0.0 { o.req[k] = (o.req[k] * (1.0 + up)).min(cap); if o.req[k] > old[k] { o.why[k] = why; } }
                }
            }
            if o.req == old { break; }
            let new = sls(e, &o.req, &spac(&o.req), &f);
            if ratio(&new) <= 1.0 + 1e-3 {                      // the last step refined
                let (mut a, mut b, hi) = (0.0, 1.0, o.req);
                let mix = |t: f64| -> [f64; 4] { std::array::from_fn(|k| old[k] + t * (hi[k] - old[k])) };
                let mut good = (hi, new);
                for _ in 0..7 {
                    let t = 0.5 * (a + b);
                    let v = mix(t);
                    let q = sls(e, &v, &spac(&v), &f);
                    if ratio(&q) <= 1.0 + 1e-3 { b = t; good = (v, q); } else { a = t; }
                }
                o.req = good.0;
                cur = good.1;
                break;
            }
            cur = new;
        }
        if ratio(&cur) > 1.0 + 2e-3 { o.flag |= F_SLS; }
    }
    if cur.sc > e.fck * (1.0 + 1e-6) { o.flag |= F_SLS; }
    if (0..2).any(|j| o.req[j] + o.req[j + 2] > cap * (1.0 + 1e-9)) { o.flag |= F_MAX; }
    o.sls = cur;
    o
}

pub fn design(l: &Load, e: &[Sec]) -> Vec<Des> { e.par_iter().enumerate().with_min_len(8).map(|(i, s)| design1(l, i, s)).collect() }

/// Cracks and stresses with the given bars (their area and spacing).
pub fn check(l: &Load, e: &[Sec], asx: &[[f64; 4]], sp: &[[f64; 4]]) -> Vec<Sls> {
    e.par_iter().enumerate().with_min_len(8).map(|(i, s)| sls(s, &asx[i], &sp[i], &forces(l, i, s))).collect()
}

// ------------------------------------------------------------------------------------------------ deflection
/// The mean stiffness of a section between cracks (7.4.3): the strains α = ζ·αII + (1 − ζ)·αI under the same forces.
struct Mean { dm: Sq<3>, db: Sq<3>, k0: [f64; 3], zeta: f64 }

fn mean(e: &Sec, asx: &[f64; 4], s: &V6, was: bool, beta: f64, ecs: f64) -> Option<Mean> {
    let ec = e.eceff();
    let f1 = inv6(&stiff1(e, asx, ec, 0.2))?;
    let r = sigma1(s, e.h) / e.fctm;
    let zeta = if r > 1.0 { 1.0 - beta / (r * r) } else if was { 1.0 - beta } else { 0.0 };
    // the free shrinkage of the concrete held by the bars (7.4.3(6))
    let mut p = [0.0; 6];
    for l in 0..4 { let v = asx[l] * e.es * ecs; p[l % 2] += v; p[3 + l % 2] -= v * e.z(l); }
    let mut f = f1;
    let mut q = mul(&f1, &p);
    if zeta > 0.0 {
        let f2 = inv6(&cracked(e, asx, s, ec)?.1)?;
        let q2 = mul(&f2, &p);
        for i in 0..6 { q[i] = zeta * q2[i] + (1.0 - zeta) * q[i]; for j in 0..6 { f[i][j] = zeta * f2[i][j] + (1.0 - zeta) * f1[i][j]; } }
    }
    // the bending stiffness for given axial forces, their curvature as an initial one; the membrane stiffness for given curvatures
    let k = inv6(&f)?;
    let dm = std::array::from_fn(|i| std::array::from_fn(|j| k[i][j]));
    let mut g = [[0.0; 6]; 6];
    for i in 0..3 { g[i + 3][i + 3] = 1.0; for j in 0..3 { g[i][j] = f[i + 3][j + 3]; } }
    let g = inv6(&g)?;
    let db = std::array::from_fn(|i| std::array::from_fn(|j| g[i][j]));
    let k0 = std::array::from_fn(|i| q[i + 3] + (0..3).map(|j| f[i + 3][j] * s[j]).sum::<f64>());
    Some(Mean { dm, db, k0, zeta })
}

/// A plane matrix (stress over engineering strain) of axes turned by (cos, sin) brought back to the original axes.
fn back(d: &Sq<3>, [c, s]: [f64; 2]) -> Sq<3> {
    let t = [[c * c, s * s, c * s], [s * s, c * c, -c * s], [-2.0 * c * s, 2.0 * c * s, c * c - s * s]];     // strains in the turned axes
    let mut o = [[0.0; 3]; 3];
    for i in 0..3 { for j in 0..3 { for a in 0..3 { for b in 0..3 { o[i][j] += t[a][i] * d[a][b] * t[b][j]; } } } }
    o
}
fn back_m(m: &[f64; 3], [c, s]: [f64; 2]) -> [f64; 3] {
    [c * c * m[0] + s * s * m[1] - 2.0 * c * s * m[2], s * s * m[0] + c * c * m[1] + 2.0 * c * s * m[2], c * s * (m[0] - m[1]) + (c * c - s * s) * m[2]]
}

pub struct Defl { pub u: Vec<f64>, pub u1: Vec<f64>, pub s: Vec<[f64; 8]>, pub zeta: Vec<f64>, pub ratio: Vec<f64>, pub its: usize, pub settled: bool, pub rest: f64, pub fail: usize }

/// The displacements under the load f with the elements el cracked (sections e, bars asx; was – cracked before by a larger load), beta
/// (0.5 long-term, 1 short), ecs – the shrinkage. The stiffness and the forces agree after the iterations.
#[allow(clippy::too_many_arguments)]
pub fn deflect(m: &mut Fem, f: &[f64], el: &[u32], e: &[Sec], asx: &[[f64; 4]], was: &[bool], beta: f64, ecs: &[f64],
               cb: &mut (dyn FnMut(usize, f64) -> Result<(), String> + Send)) -> Result<Defl, String> {
    let mut of = vec![crate::fem::NONE; m.sn.len()];
    for (k, &i) in el.iter().enumerate() { of[i as usize] = k as u32; }
    let nn = m.x.len();
    let solve = |m: &mut Fem, st: &[(Sq<3>, Sq<3>, [f64; 3])]| -> Result<Vec<f64>, String> {
        let sk = |i: usize| (of[i] != crate::fem::NONE).then(|| { let s = &st[of[i] as usize]; (s.0, s.1) });
        let mut v = m.values_with(sk);
        let kl = &m.kl;
        m.add_bars(&mut v, |b| Some(kl[b]));
        m.stabilise(&mut v, false);
        if !m.factor(&v)? { return Err(crate::fem::MECH.into()); }
        let mut g = f.to_vec();
        for (k, &i) in el.iter().enumerate() {
            if st[k].2 == [0.0; 3] { continue; }
            let q = m.sg[i as usize].bend_load(&st[k].2);
            for (a, &nd) in shell_nodes(&m.sn[i as usize]).iter().enumerate() { for c in 0..6 { g[6 * nd as usize + c] += q[6 * a + c]; } }
        }
        Ok(m.solve(&g))
    };
    // the stiffness in the local axes of the elements: membrane, bending, the moments of the initial curvature
    let pack = |k: usize, q: &Mean| {
        let cs = e[k].cs;
        (back(&q.dm, cs), back(&q.db, cs), back_m(&mul(&q.db, &q.k0), cs))
    };
    let mut fail = 0;
    let mut st: Vec<(Sq<3>, Sq<3>, [f64; 3])> = (0..el.len()).into_par_iter()
        .map(|k| mean(&e[k], &asx[k], &[0.0; 6], false, beta, ecs[k]).map(|q| pack(k, &q)).ok_or("przekrój")).collect::<Result<_, _>>()?;
    let d0: Vec<f64> = st.iter().map(|s| s.1[0][0] + s.1[1][1]).collect();
    let mut u = solve(m, &st)?;
    let u1 = u.clone();
    let mut zeta = vec![0.0; el.len()];
    let mut was = was.to_vec();                          // (a crack does not heal)
    let size = |u: &[f64]| (0..nn).flat_map(|i| (0..3).map(move |c| 6 * i + c)).map(|d| u[d].abs()).fold(0.0, f64::max);
    let (mut its, mut settled) = (0, false);
    let sec_forces = |m: &Fem, u: &[f64], st: &[(Sq<3>, Sq<3>, [f64; 3])], k: usize| {
        let i = el[k] as usize;
        let mut r = m.sg[i].forces_ab(&m.sp[i], &m.shell_u(i, u), Some(st[k].0), Some(st[k].1)).0;
        for c in 0..3 { r[3 + c] -= st[k].2[c]; }
        r
    };
    let (mut w, mut last, mut rest) = (0.7, f64::INFINITY, 1.0);        // (the step shrinks when the change does not)
    for it in 1..=150 {
        its = it;
        let mm: &Fem = m;
        let got: Vec<Option<(Mean, (Sq<3>, Sq<3>, [f64; 3]))>> = (0..el.len()).into_par_iter().with_min_len(16).map(|k| {
            let r = sec_forces(mm, &u, &st, k);
            let s = turn(&[r[0], r[1], r[2], r[3], r[4], r[5]], e[k].cs);
            mean(&e[k], &asx[k], &s, was[k], beta, ecs[k]).map(|q| { let p = pack(k, &q); (q, p) })
        }).collect();
        fail = got.iter().filter(|g| g.is_none()).count();
        for (k, g) in got.into_iter().enumerate() {
            let Some((q, p)) = g else { continue };
            zeta[k] = q.zeta;
            was[k] |= q.zeta > 0.0;
            for i in 0..3 {
                for j in 0..3 { st[k].0[i][j] += w * (p.0[i][j] - st[k].0[i][j]); st[k].1[i][j] += w * (p.1[i][j] - st[k].1[i][j]); }
                st[k].2[i] += w * (p.2[i] - st[k].2[i]);
            }
        }
        let new = solve(m, &st)?;
        let dif: Vec<f64> = new.iter().zip(&u).map(|(a, b)| a - b).collect();
        let r = size(&dif) / size(&new).max(1e-12);
        u = new;
        cb(it, r)?;
        rest = r / w;                                      // (the change of a whole step)
        if r < 1e-3 * w.max(0.3) { settled = true; break; }
        if r > 0.8 * last { w = (w * 0.75f64).max(0.05); }
        last = r;
    }
    let mm: &Fem = m;
    let s = (0..el.len()).into_par_iter().map(|k| sec_forces(mm, &u, &st, k)).collect();
    let ratio = st.iter().zip(&d0).map(|(s, d)| (s.1[0][0] + s.1[1][1]) / d).collect();
    Ok(Defl { u, u1, s, zeta, ratio, its, settled: settled || rest < 0.01, rest, fail })
}

/// The span and the deflection of every point of a plate: p – the points in its plane, w – the displacements across it, sup – the
/// supported points. A point between two supports A, B (the angle APB ≥ 130°) – the shortest A–P–B, the deflection from the chord; else a
/// cantilever – from the nearest support. (the span, the deflection, A, B – 0xFFFFFFFF for a cantilever).
pub fn spans(p: &[[f64; 2]], w: &[f64], sup: &[u32]) -> Vec<(f64, f64, u32, u32)> {
    const NS: usize = 48;
    let cosl = (130f64).to_radians().cos();
    p.par_iter().enumerate().with_min_len(32).map(|(i, q)| {
        let mut near = [(f64::INFINITY, u32::MAX); NS];
        for &s in sup {
            let (dx, dy) = (p[s as usize][0] - q[0], p[s as usize][1] - q[1]);
            let d = dx.hypot(dy);
            if d < 1e-6 { return (0.0, 0.0, s, s); }
            let k = (((dy.atan2(dx) / std::f64::consts::TAU + 0.5) * NS as f64) as usize).min(NS - 1);
            if d < near[k].0 { near[k] = (d, s); }
        }
        let mut best = (f64::INFINITY, u32::MAX, u32::MAX);
        for a in 0..NS {
            if near[a].1 == u32::MAX { continue; }
            for b in a + 1..NS {
                if near[b].1 == u32::MAX || near[a].0 + near[b].0 >= best.0 { continue; }
                let (pa, pb) = (p[near[a].1 as usize], p[near[b].1 as usize]);
                let c = ((pa[0] - q[0]) * (pb[0] - q[0]) + (pa[1] - q[1]) * (pb[1] - q[1])) / (near[a].0 * near[b].0);
                if c <= cosl { best = (near[a].0 + near[b].0, near[a].1, near[b].1); }
            }
        }
        if best.0.is_finite() {
            let (a, b) = (best.1 as usize, best.2 as usize);
            let da = (p[a][0] - q[0]).hypot(p[a][1] - q[1]);
            let t = da / best.0;
            return (best.0, w[i] - (w[a] * (1.0 - t) + w[b] * t), best.1, best.2);
        }
        match near.iter().min_by(|a, b| a.0.total_cmp(&b.0)) {
            Some(&(d, s)) if s != u32::MAX => (d, w[i] - w[s as usize], s, u32::MAX),
            _ => (0.0, 0.0, u32::MAX, u32::MAX),
        }
    }).collect()
}

/// The level of the supports under a plate smoothed over the length len: u − len²·Δu = r with u = r at the fixed points (linear
/// triangles; a plane level stays as it is, a jump between two spans is spread). p – the points, tri – the triangles.
pub fn level(p: &[[f64; 2]], tri: &[[u32; 3]], r: &[f64], fixed: &[bool], len: f64) -> Vec<f64> {
    let n = p.len();
    let mut m = vec![0.0; n];
    let mut e: std::collections::BTreeMap<(u32, u32), f64> = Default::default();
    for t in tri {
        let q = t.map(|i| p[i as usize]);
        let a = 0.5 * ((q[1][0] - q[0][0]) * (q[2][1] - q[0][1]) - (q[1][1] - q[0][1]) * (q[2][0] - q[0][0])).abs();
        if a <= 0.0 { continue; }
        for k in 0..3 {
            m[t[k] as usize] += a / 3.0;
            let (i, j) = ((k + 1) % 3, (k + 2) % 3);
            let dot = (q[i][0] - q[k][0]) * (q[j][0] - q[k][0]) + (q[i][1] - q[k][1]) * (q[j][1] - q[k][1]);
            *e.entry((t[i].min(t[j]), t[i].max(t[j]))).or_default() += len * len * dot / (4.0 * a);
        }
    }
    let e: Vec<(usize, usize, f64)> = e.into_iter().map(|((i, j), c)| (i as usize, j as usize, c)).collect();
    let mut d = m.clone();
    for &(i, j, c) in &e { d[i] += c; d[j] += c; }
    let free: Vec<bool> = (0..n).map(|i| !fixed[i] && d[i] > 0.0).collect();
    let mul = |x: &[f64]| { let mut y: Vec<f64> = d.iter().zip(x).map(|(a, b)| a * b).collect(); for &(i, j, c) in &e { y[i] -= c * x[j]; y[j] -= c * x[i]; } y };
    // conjugate gradients from u = r, the diagonal as the preconditioner
    let mut u = r.to_vec();
    let au = mul(&u);
    let mut g: Vec<f64> = (0..n).map(|i| if free[i] { m[i] * r[i] - au[i] } else { 0.0 }).collect();
    let z = |g: &[f64]| -> Vec<f64> { (0..n).map(|i| if free[i] { g[i] / d[i] } else { 0.0 }).collect() };
    let dot = |a: &[f64], b: &[f64]| a.iter().zip(b).map(|(x, y)| x * y).sum::<f64>();
    let mut h = z(&g);
    let (mut s, mut rz) = (h.clone(), dot(&g, &h));
    let rz0 = rz;
    for _ in 0..2000 {
        if rz <= 1e-14 * rz0 || rz <= 0.0 { break; }
        let mut q = mul(&s);
        for i in 0..n { if !free[i] { q[i] = 0.0; } }
        let a = rz / dot(&s, &q);
        if !a.is_finite() { break; }
        for i in 0..n { u[i] += a * s[i]; g[i] -= a * q[i]; }
        h = z(&g);
        let new = dot(&g, &h);
        let b = new / rz;
        for i in 0..n { s[i] = h[i] + b * s[i]; }
        rz = new;
    }
    u
}
