//! The finite elements: the Timoshenko bar, flat shells (triangle – DKT + Allman membrane, quadrilateral – MITC4 +
//! QM6 membrane with drilling) and the TET10 solid – stiffness, equivalent loads, forces, geometric stiffness.
//! Units m, kN, kPa; 6 DOF per node (ux uy uz rx ry rz), solids use the first three.

use crate::geom::V3;
use std::sync::OnceLock;

pub type Sq<const N: usize> = [[f64; N]; N];

/// k += w · Bᵀ D B
#[inline]
pub fn btdb<const N: usize, const S: usize>(k: &mut Sq<N>, b: &[[f64; N]; S], d: &Sq<S>, w: f64) {
    let mut db = [[0.0; N]; S];
    for i in 0..S {
        for l in 0..S {
            let f = d[i][l] * w;
            if f != 0.0 { for j in 0..N { db[i][j] += f * b[l][j]; } }
        }
    }
    for l in 0..S {
        for i in 0..N {
            let f = b[l][i];
            if f != 0.0 { for j in 0..N { k[i][j] += f * db[l][j]; } }
        }
    }
}

#[inline]
pub fn mul<const R: usize, const C: usize>(a: &[[f64; C]; R], v: &[f64; C]) -> [f64; R] {
    let mut o = [0.0; R];
    for i in 0..R { for j in 0..C { o[i] += a[i][j] * v[j]; } }
    o
}

/// Aᵀ v
#[inline]
pub fn tmul<const R: usize, const C: usize>(a: &[[f64; C]; R], v: &[f64; R]) -> [f64; C] {
    let mut o = [0.0; C];
    for i in 0..R { for j in 0..C { o[j] += a[i][j] * v[i]; } }
    o
}

/// Tᵀ K T
pub fn congr<const N: usize>(k: &Sq<N>, t: &Sq<N>) -> Sq<N> {
    let mut o = [[0.0; N]; N];
    btdb(&mut o, t, k, 1.0);
    o
}

fn scaled<const N: usize>(d: &Sq<N>, f: f64) -> Sq<N> { let mut o = *d; for r in o.iter_mut() { for v in r.iter_mut() { *v *= f; } } o }

// ------------------------------------------------------------------------------------------------ bars

/// A bar: the section, the length, the axes (rows x, y, z) and the offset of the axis from the nodes (global);
/// axial – only the axial force (pinned bars, cables).
#[derive(Clone)]
pub struct Bar { pub e: f64, pub g: f64, pub a: f64, pub iy: f64, pub iz: f64, pub j: f64, pub asy: f64, pub asz: f64,
                 pub l: f64, pub off: V3, pub r: Sq<3>, pub axial: bool }

impl Bar {
    /// 22 numbers: E G A Iy Iz J Asy Asz L, offset (3), axes (9), axial (0 / 1)
    pub fn new(p: &[f64]) -> Bar {
        let mut r = [[0.0; 3]; 3];
        for i in 0..9 { r[i / 3][i % 3] = p[12 + i]; }
        Bar { e: p[0], g: p[1], a: p[2], iy: p[3], iz: p[4], j: p[5], asy: p[6], asz: p[7], l: p[8],
              off: [p[9], p[10], p[11]], r, axial: p[21] != 0.0 }
    }

    /// The local stiffness (Timoshenko when the shear areas are given).
    pub fn k(&self) -> Sq<12> {
        let mut k = [[0.0; 12]; 12];
        let l = self.l;
        let ea = self.e * self.a / l;
        k[0][0] = ea; k[6][6] = ea; k[0][6] = -ea; k[6][0] = -ea;
        if self.axial { return k; }
        let gj = self.g * self.j / l;
        k[3][3] = gj; k[9][9] = gj; k[3][9] = -gj; k[9][3] = -gj;
        // (the moment of inertia, the shear area, u, θ at both ends, the sign of the coupling)
        for (i, asx, u, t, u2, t2, s) in [(self.iz, self.asy, 1, 5, 7, 11, 1.0), (self.iy, self.asz, 2, 4, 8, 10, -1.0)] {
            let f = if asx > 0.0 { 12.0 * self.e * i / (self.g * asx * l * l) } else { 0.0 };
            let c = self.e * i / (l * l * l * (1.0 + f));
            k[u][u] = 12.0 * c; k[u2][u2] = 12.0 * c; k[u][u2] = -12.0 * c; k[u2][u] = -12.0 * c;
            for th in [t, t2] {
                k[u][th] = s * 6.0 * l * c; k[th][u] = k[u][th];
                k[u2][th] = -s * 6.0 * l * c; k[th][u2] = k[u2][th];
            }
            k[t][t] = (4.0 + f) * l * l * c; k[t2][t2] = k[t][t];
            k[t][t2] = (2.0 - f) * l * l * c; k[t2][t] = k[t][t2];
        }
        k
    }

    /// Global node DOF → local DOF of the axis: the turn and the offset (u + θ × e).
    pub fn t(&self) -> Sq<12> {
        let [ex, ey, ez] = self.off;
        let s = [[0.0, ez, -ey], [-ez, 0.0, ex], [ey, -ex, 0.0]];
        let mut t = [[0.0; 12]; 12];
        for b in [0, 6] {
            for i in 0..3 {
                for j in 0..3 {
                    t[b + i][b + j] = self.r[i][j];
                    t[b + 3 + i][b + 3 + j] = self.r[i][j];
                    t[b + i][b + 3 + j] = (0..3).map(|m| self.r[i][m] * s[m][j]).sum();
                }
            }
        }
        t
    }

    /// The equivalent nodal loads (local) of a uniform load q (global, kN/m); an axial bar – no moments.
    pub fn load(&self, q: V3) -> [f64; 12] {
        let l = self.l;
        let [qx, qy, qz] = mul(&self.r, &q);
        let mut f = [0.0; 12];
        for b in [0, 6] { f[b] = qx * l / 2.0; f[b + 1] = qy * l / 2.0; f[b + 2] = qz * l / 2.0; }
        if !self.axial {
            f[5] = qy * l * l / 12.0; f[11] = -f[5];
            f[4] = -qz * l * l / 12.0; f[10] = -f[4];
        }
        f
    }

    /// The part of a load linear along the bar left after its mean: from −d at the start to +d at the end (global, kN/m).
    pub fn load_lin(&self, d: V3) -> [f64; 12] {
        let l = self.l;
        let d = mul(&self.r, &d);
        let mut f = [0.0; 12];
        f[0] = -d[0] * l / 6.0; f[6] = -f[0];
        let c = if self.axial { 1.0 / 6.0 } else { 0.2 };
        for k in [1, 2] { f[k] = -d[k] * l * c; f[6 + k] = -f[k]; }
        if !self.axial {
            f[5] = -d[1] * l * l / 60.0; f[11] = f[5];
            f[4] = d[2] * l * l / 60.0; f[10] = f[4];
        }
        f
    }

    /// The geometric stiffness (local) of the axial force n (+ tension): cubic deflection + the twist term; an axial
    /// bar – the matrix of the straight chord.
    pub fn kg(&self, n: f64, twist: bool) -> Sq<12> {
        let mut k = [[0.0; 12]; 12];
        let l = self.l;
        if self.axial {
            for d in [1, 2] { let c = n / l; k[d][d] = c; k[6 + d][6 + d] = c; k[d][6 + d] = -c; k[6 + d][d] = -c; }
            return k;
        }
        let c = n / (30.0 * l);
        let m = [[36.0, 3.0 * l, -36.0, 3.0 * l], [3.0 * l, 4.0 * l * l, -3.0 * l, -l * l],
                 [-36.0, -3.0 * l, 36.0, -3.0 * l], [3.0 * l, -l * l, -3.0 * l, 4.0 * l * l]];
        let sg = [1.0, -1.0, 1.0, -1.0];
        for i in 0..4 {
            for j in 0..4 {
                k[[1, 5, 7, 11][i]][[1, 5, 7, 11][j]] = m[i][j] * c;
                k[[2, 4, 8, 10][i]][[2, 4, 8, 10][j]] = m[i][j] * c * sg[i] * sg[j];
            }
        }
        if twist && self.a > 0.0 {
            let w = n * (self.iy + self.iz) / self.a / l;
            k[3][3] = w; k[9][9] = w; k[3][9] = -w; k[9][3] = -w;
        }
        k
    }

    /// The consistent mass matrix, m – the mass of 1 m (the translations only: no inertia of the twist about the axis – a
    /// bar held against the twist by nothing but the tiny spring of stabilise would get a false mode).
    pub fn mass(&self, m: f64) -> Sq<12> {
        let mut k = [[0.0; 12]; 12];
        let l = self.l;
        let c = m * l / 6.0;
        for d in if self.axial { 0..3 } else { 0..1 } { k[d][d] = 2.0 * c; k[6 + d][6 + d] = 2.0 * c; k[d][6 + d] = c; k[6 + d][d] = c; }
        if self.axial { return k; }
        let c = m * l / 420.0;
        let h = [[156.0, 22.0 * l, 54.0, -13.0 * l], [22.0 * l, 4.0 * l * l, 13.0 * l, -3.0 * l * l],
                 [54.0, 13.0 * l, 156.0, -22.0 * l], [-13.0 * l, -3.0 * l * l, -22.0 * l, 4.0 * l * l]];
        let sg = [1.0, -1.0, 1.0, -1.0];
        for i in 0..4 { for j in 0..4 {
            k[[1, 5, 7, 11][i]][[1, 5, 7, 11][j]] = h[i][j] * c;
            k[[2, 4, 8, 10][i]][[2, 4, 8, 10][j]] = h[i][j] * c * sg[i] * sg[j];
        } }
        k
    }
}

// ------------------------------------------------------------------------------------------------ shells

/// The material of a shell: E, ν, t, the drilling factor.
#[derive(Clone, Copy)]
pub struct ShellP { pub e: f64, pub nu: f64, pub t: f64, pub drill: f64 }
const KSHEAR: f64 = 5.0 / 6.0;

/// The local axes (rows e1, e2, e3) and the corners in them.
#[derive(Clone)]
pub struct ShellG { pub k: usize, pub r: Sq<3>, pub x: [f64; 4], pub y: [f64; 4] }

pub fn plane_d(e: f64, nu: f64) -> Sq<3> {
    let f = e / (1.0 - nu * nu);
    [[f, f * nu, 0.0], [f * nu, f, 0.0], [0.0, 0.0, f * (1.0 - nu) / 2.0]]
}

impl ShellG {
    pub fn new(p: &[V3]) -> ShellG {
        use crate::geom::{cross, dot, norm, sub};
        let k = p.len();
        let mut c = [0.0; 3];
        for q in p { for i in 0..3 { c[i] += q[i] / k as f64; } }
        let n = if k == 3 { cross(sub(p[1], p[0]), sub(p[2], p[0])) } else { cross(sub(p[2], p[0]), sub(p[3], p[1])) };
        let l = norm(n);
        let n = [n[0] / l, n[1] / l, n[2] / l];
        let rf = if n[0].abs() > 0.95 { [0.0, 1.0, 0.0] } else { [1.0, 0.0, 0.0] };
        let d = dot(rf, n);
        let e = [rf[0] - n[0] * d, rf[1] - n[1] * d, rf[2] - n[2] * d];
        let l = norm(e);
        let e1 = [e[0] / l, e[1] / l, e[2] / l];
        let e2 = cross(n, e1);
        let (mut x, mut y) = ([0.0; 4], [0.0; 4]);
        for i in 0..k { let q = sub(p[i], c); x[i] = dot(q, e1); y[i] = dot(q, e2); }
        ShellG { k, r: [e1, e2, n], x, y }
    }

    /// The share of the area of every corner (consistent).
    pub fn areas(&self) -> [f64; 4] {
        let (x, y) = (&self.x, &self.y);
        let mut a = [0.0; 4];
        if self.k == 3 {
            let f = ((x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])).abs() / 6.0;
            return [f, f, f, 0.0];
        }
        for (xi, eta) in Q4_GP {
            let (n, _, _, dj, _) = q4(x, y, xi, eta);
            for i in 0..4 { a[i] += n[i] * dj; }
        }
        a
    }

    /// ∫ ∂Nᵢ/∂xₐ Sₐᵦ ∂Nⱼ/∂xᵦ dA for the membrane forces nx, ny, nxy – the geometric stiffness of u, v, w.
    pub fn kg(&self, s: [f64; 3]) -> Sq<4> {
        let sm = [[s[0], s[2]], [s[2], s[1]]];
        let mut g = [[0.0; 4]; 4];
        let mut add = |d: &[[f64; 4]; 2], w: f64, k: usize| {
            for i in 0..k { for j in 0..k { for a in 0..2 { for b in 0..2 { g[i][j] += w * d[a][i] * sm[a][b] * d[b][j]; } } } }
        };
        let (x, y) = (&self.x, &self.y);
        if self.k == 3 {
            let (b, c, a2) = tri_bc(x, y);
            add(&[[b[0], b[1], b[2], 0.0], [c[0], c[1], c[2], 0.0]], a2.abs() / 2.0, 3);
        } else {
            for (xi, eta) in Q4_GP { let (_, _, _, dj, d) = q4(x, y, xi, eta); add(&d, dj.abs(), 4); }
        }
        g
    }

    /// The consistent mass of the translations (the same for each direction), m – the mass of 1 m².
    pub fn mass(&self, m: f64) -> Sq<4> {
        let (x, y) = (&self.x, &self.y);
        let mut g = [[0.0; 4]; 4];
        if self.k == 3 {
            let c = tri_bc(x, y).2.abs() / 2.0 * m / 12.0;
            for i in 0..3 { for j in 0..3 { g[i][j] = if i == j { 2.0 * c } else { c }; } }
        } else {
            for (xi, eta) in Q4_GP { let (n, _, _, dj, _) = q4(x, y, xi, eta); for i in 0..4 { for j in 0..4 { g[i][j] += m * dj.abs() * n[i] * n[j]; } } }
        }
        g
    }

    /// The global stiffness 6k × 6k (in the corner of 24 × 24); dm – an own membrane matrix (a cracked wall).
    pub fn stiff(&self, p: &ShellP, dm: Option<Sq<3>>) -> Sq<24> { self.stiff_ab(p, dm, None) }
    /// The elastic stiffness in the local axes.
    pub fn stiff_local(&self, p: &ShellP) -> Sq<24> { self.local_ab(p, None, None) }
    fn local_ab(&self, p: &ShellP, dm: Option<Sq<3>>, db: Option<Sq<3>>) -> Sq<24> {
        let d = plane_d(p.e, p.nu);
        let g = p.e / (2.0 * (1.0 + p.nu));
        let dm = dm.unwrap_or_else(|| scaled(&d, p.t));
        let db = db.unwrap_or_else(|| scaled(&d, p.t * p.t * p.t / 12.0));
        let mut kl = [[0.0; 24]; 24];
        const MI: [usize; 3] = [0, 1, 5];
        const BI: [usize; 3] = [2, 3, 4];
        let k = self.k;
        if k == 3 {
            let (km, kb) = tri_k(&self.x, &self.y, &dm, &db, g * p.t, p.drill);
            for i in 0..9 { for j in 0..9 {
                kl[6 * (i / 3) + MI[i % 3]][6 * (j / 3) + MI[j % 3]] = km[i][j];
                kl[6 * (i / 3) + BI[i % 3]][6 * (j / 3) + BI[j % 3]] = kb[i][j];
            } }
        } else {
            let ds = [[KSHEAR * g * p.t, 0.0], [0.0, KSHEAR * g * p.t]];
            let (km, kb) = quad_k(&self.x, &self.y, &dm, &db, &ds, g * p.t, p.drill);
            for i in 0..12 { for j in 0..12 {
                kl[6 * (i / 3) + MI[i % 3]][6 * (j / 3) + MI[j % 3]] = km[i][j];
                kl[6 * (i / 3) + BI[i % 3]][6 * (j / 3) + BI[j % 3]] = kb[i][j];
            } }
        }
        kl
    }
    /// As stiff, also with an own bending matrix db (a cracked slab).
    pub fn stiff_ab(&self, p: &ShellP, dm: Option<Sq<3>>, db: Option<Sq<3>>) -> Sq<24> {
        let kl = self.local_ab(p, dm, db);
        let k = self.k;
        let r = &self.r;
        let mut o = [[0.0; 24]; 24];
        for a in 0..2 * k { for b in 0..2 * k {
            let mut t = [[0.0; 3]; 3];
            for i in 0..3 { for j in 0..3 { for m in 0..3 { t[i][j] += kl[3 * a + i][3 * b + m] * r[m][j]; } } }
            for i in 0..3 { for j in 0..3 { for m in 0..3 { o[3 * a + i][3 * b + j] += r[m][i] * t[m][j]; } } }
        } }
        o
    }

    /// nx ny nxy mx my mxy qx qy at the centre for the global displacements ue (6 per corner) and the membrane strains.
    pub fn forces(&self, p: &ShellP, ue: &[f64; 24], dm: Option<Sq<3>>) -> ([f64; 8], [f64; 3]) { self.forces_ab(p, ue, dm, None) }
    pub fn forces_ab(&self, p: &ShellP, ue: &[f64; 24], dm: Option<Sq<3>>, db: Option<Sq<3>>) -> ([f64; 8], [f64; 3]) {
        let k = self.k;
        let mut ul = [0.0; 24];
        for b in 0..2 * k { for i in 0..3 { for j in 0..3 { ul[3 * b + i] += self.r[i][j] * ue[3 * b + j]; } } }
        let (mut um, mut ub) = ([0.0; 12], [0.0; 12]);
        for i in 0..k {
            um[3 * i] = ul[6 * i]; um[3 * i + 1] = ul[6 * i + 1]; um[3 * i + 2] = ul[6 * i + 5];
            for j in 0..3 { ub[3 * i + j] = ul[6 * i + 2 + j]; }
        }
        let d = plane_d(p.e, p.nu);
        let dm = dm.unwrap_or_else(|| scaled(&d, p.t));
        let db = db.unwrap_or_else(|| scaled(&d, p.t * p.t * p.t / 12.0));
        let g = p.e / (2.0 * (1.0 + p.nu));
        let (x, y) = (&self.x, &self.y);
        let (em, kap, q);
        if k == 3 {
            let u9: [f64; 9] = um[..9].try_into().unwrap();
            let b9: [f64; 9] = ub[..9].try_into().unwrap();
            let bt = lst_bt(x, y, [1.0 / 3.0; 3], &allman_t(x, y)).0;
            em = mul(&bt, &u9);
            let c = dkt_coef(x, y);
            let (bb, a2) = dkt_b(x, y, 1.0 / 3.0, 1.0 / 3.0, &c);
            let kp = mul(&bb, &b9);
            kap = [-kp[0], -kp[1], -kp[2]];
            // thin plate: the shear from the gradient of the moments (linear in ξ, η – the difference is exact)
            let h = 1e-3;
            let grad = |dx: f64, dy: f64| {
                let a = mul(&dkt_b(x, y, 1.0 / 3.0 + dx, 1.0 / 3.0 + dy, &c).0, &b9);
                let b = mul(&dkt_b(x, y, 1.0 / 3.0 - dx, 1.0 / 3.0 - dy, &c).0, &b9);
                let m = mul(&db, &[a[0] - b[0], a[1] - b[1], a[2] - b[2]]);
                [m[0] / (2.0 * h), m[1] / (2.0 * h), m[2] / (2.0 * h)]
            };
            let (mx, me) = (grad(h, 0.0), grad(0.0, h));
            let (x31, x12, y31, y12) = (x[2] - x[0], x[0] - x[1], y[2] - y[0], y[0] - y[1]);
            let dx = |i: usize| -(mx[i] * y31 + me[i] * y12) / a2;
            let dy = |i: usize| (mx[i] * x31 + me[i] * x12) / a2;
            q = [dx(0) + dy(2), dx(2) + dy(1)];
        } else {
            let (_, _, j, _, d0) = q4(x, y, 0.0, 0.0);
            let (mut e, mut kp) = ([0.0; 3], [0.0; 3]);
            for i in 0..4 {
                e[0] += d0[0][i] * um[3 * i];
                e[1] += d0[1][i] * um[3 * i + 1];
                e[2] += d0[1][i] * um[3 * i] + d0[0][i] * um[3 * i + 1];
                kp[0] -= d0[0][i] * ub[3 * i + 2];
                kp[1] += d0[1][i] * ub[3 * i + 1];
                kp[2] += d0[0][i] * ub[3 * i + 1] - d0[1][i] * ub[3 * i + 2];
            }
            em = e; kap = kp;
            let cov = |a: usize, xi: f64, eta: f64| -> f64 {
                let g = q4_cov(x, y, xi, eta, a);
                (0..12).map(|i| g[i] * ub[i]).sum()
            };
            let g0 = 0.5 * (cov(0, 0.0, 1.0) + cov(0, 0.0, -1.0));
            let g1 = 0.5 * (cov(1, -1.0, 0.0) + cov(1, 1.0, 0.0));
            let ji = inv2(&j);
            let f = KSHEAR * g * p.t;
            q = [f * (ji[0][0] * g0 + ji[0][1] * g1), f * (ji[1][0] * g0 + ji[1][1] * g1)];
        }
        let n = mul(&dm, &em);
        let m = mul(&db, &kap);
        ([n[0], n[1], n[2], m[0], m[1], m[2], q[0], q[1]], em)
    }

    /// The global nodal forces (6 per corner) of the moments m0 = D·κ0 of an initial curvature κ0.
    pub fn bend_load(&self, m0: &[f64; 3]) -> [f64; 24] {
        let (x, y) = (&self.x, &self.y);
        let mut ub = [0.0; 12];
        if self.k == 3 {
            let c = dkt_coef(x, y);
            for (xi, eta) in [(0.5, 0.0), (0.5, 0.5), (0.0, 0.5)] {
                let (bb, a2) = dkt_b(x, y, xi, eta, &c);
                for i in 0..9 { for r in 0..3 { ub[i] -= bb[r][i] * m0[r] * a2 / 6.0; } }
            }
        } else {
            for (xi, eta) in Q4_GP {
                let (_, _, _, dj, d) = q4(x, y, xi, eta);
                for i in 0..4 {
                    ub[3 * i + 1] += (d[1][i] * m0[1] + d[0][i] * m0[2]) * dj;
                    ub[3 * i + 2] -= (d[0][i] * m0[0] + d[1][i] * m0[2]) * dj;
                }
            }
        }
        let mut o = [0.0; 24];
        for a in 0..self.k {
            let l = [[0.0, 0.0, ub[3 * a]], [ub[3 * a + 1], ub[3 * a + 2], 0.0]];
            for b in 0..2 { for j in 0..3 { for i in 0..3 { o[6 * a + 3 * b + j] += self.r[i][j] * l[b][i]; } } }
        }
        o
    }
}

/// The derivatives of the area coordinates (over x, over y) and 2A.
pub fn tri_bc(x: &[f64; 4], y: &[f64; 4]) -> ([f64; 3], [f64; 3], f64) {
    let a2 = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]);
    ([(y[1] - y[2]) / a2, (y[2] - y[0]) / a2, (y[0] - y[1]) / a2],
     [(x[2] - x[1]) / a2, (x[0] - x[2]) / a2, (x[1] - x[0]) / a2], a2)
}

const TRI_E: [(usize, usize); 3] = [(0, 1), (1, 2), (2, 0)];

/// The midside translations of the 6-node triangle from the corner translations and drilling rotations (Allman):
/// 12 × 9 (u1 v1 … u6 v6 from u v θz of every corner).
pub fn allman_t(x: &[f64; 4], y: &[f64; 4]) -> [[f64; 9]; 12] {
    let mut t = [[0.0; 9]; 12];
    for i in 0..3 { t[2 * i][3 * i] = 1.0; t[2 * i + 1][3 * i + 1] = 1.0; }
    let (xc, yc) = ((x[0] + x[1] + x[2]) / 3.0, (y[0] + y[1] + y[2]) / 3.0);
    for (m, (i, j)) in TRI_E.into_iter().enumerate() {
        let (dx, dy) = (x[j] - x[i], y[j] - y[i]);
        let l = dx.hypot(dy);
        let (mut nx, mut ny) = (dy / l, -dx / l);
        if (x[i] + dx / 2.0 - xc) * nx + (y[i] + dy / 2.0 - yc) * ny < 0.0 { nx = -nx; ny = -ny; }
        let r = 6 + 2 * m;
        t[r][3 * i] = 0.5; t[r][3 * j] = 0.5;
        t[r + 1][3 * i + 1] = 0.5; t[r + 1][3 * j + 1] = 0.5;
        t[r][3 * i + 2] = -l / 8.0 * nx; t[r][3 * j + 2] = l / 8.0 * nx;
        t[r + 1][3 * i + 2] = -l / 8.0 * ny; t[r + 1][3 * j + 2] = l / 8.0 * ny;
    }
    t
}

/// The membrane strain matrix of the triangle at the area coordinates l (3 × 9), the row of the rotation
/// ½(∂v/∂x − ∂u/∂y) and 2A.
pub fn lst_bt(x: &[f64; 4], y: &[f64; 4], l: [f64; 3], t: &[[f64; 9]; 12]) -> ([[f64; 9]; 3], [f64; 9], f64) {
    let (b, c, a2) = tri_bc(x, y);
    let (mut dx, mut dy) = ([0.0; 6], [0.0; 6]);
    for i in 0..3 { dx[i] = (4.0 * l[i] - 1.0) * b[i]; dy[i] = (4.0 * l[i] - 1.0) * c[i]; }
    for (m, (i, j)) in TRI_E.into_iter().enumerate() {
        dx[3 + m] = 4.0 * (l[i] * b[j] + l[j] * b[i]);
        dy[3 + m] = 4.0 * (l[i] * c[j] + l[j] * c[i]);
    }
    let (mut o, mut r) = ([[0.0; 9]; 3], [0.0; 9]);
    for i in 0..6 { for j in 0..9 {
        let (u, v) = (t[2 * i][j], t[2 * i + 1][j]);
        o[0][j] += dx[i] * u;
        o[1][j] += dy[i] * v;
        o[2][j] += dy[i] * u + dx[i] * v;
        r[j] += 0.5 * (dx[i] * v - dy[i] * u);
    } }
    (o, r, a2)
}

pub type Dkt = [[f64; 3]; 4];

pub fn dkt_coef(x: &[f64; 4], y: &[f64; 4]) -> Dkt {
    let mut c = [[0.0; 3]; 4];
    for (m, (i, j)) in [(1, 2), (2, 0), (0, 1)].into_iter().enumerate() {         // edges 23, 31, 12 (k = 4, 5, 6)
        let (dx, dy) = (x[i] - x[j], y[i] - y[j]);
        let l2 = dx * dx + dy * dy;
        c[0][m] = -6.0 * dx / l2; c[1][m] = 3.0 * dx * dy / l2; c[2][m] = 3.0 * dy * dy / l2; c[3][m] = -6.0 * dy / l2;
    }
    c
}

/// The curvature matrix of DKT (Batoz, Bathe, Ho 1980) at (ξ, η) – 3 × 9 and 2A; DOF w, θx, θy of every corner.
pub fn dkt_b(x: &[f64; 4], y: &[f64; 4], xi: f64, eta: f64, c: &Dkt) -> ([[f64; 9]; 3], f64) {
    let [[p4, p5, p6], [q4, q5, q6], [r4, r5, r6], [t4, t5, t6]] = *c;
    let (a, b) = (1.0 - 2.0 * xi, 1.0 - 2.0 * eta);
    let s = xi + eta;
    let hxx = [p6 * a + (p5 - p6) * eta, q6 * a - (q5 + q6) * eta, -4.0 + 6.0 * s + r6 * a - eta * (r5 + r6),
               -p6 * a + eta * (p4 + p6), q6 * a - eta * (q6 - q4), -2.0 + 6.0 * xi + r6 * a + eta * (r4 - r6),
               -eta * (p5 + p4), eta * (q4 - q5), -eta * (r5 - r4)];
    let hyx = [t6 * a + eta * (t5 - t6), 1.0 + r6 * a - eta * (r5 + r6), -q6 * a + eta * (q5 + q6),
               -t6 * a + eta * (t4 + t6), -1.0 + r6 * a + eta * (r4 - r6), -q6 * a - eta * (q4 - q6),
               -eta * (t4 + t5), eta * (r4 - r5), -eta * (q4 - q5)];
    let hxe = [-p5 * b - xi * (p6 - p5), q5 * b - xi * (q5 + q6), -4.0 + 6.0 * s + r5 * b - xi * (r5 + r6),
               xi * (p4 + p6), xi * (q4 - q6), -xi * (r6 - r4),
               p5 * b - xi * (p4 + p5), q5 * b + xi * (q4 - q5), -2.0 + 6.0 * eta + r5 * b + xi * (r4 - r5)];
    let hye = [-t5 * b - xi * (t6 - t5), 1.0 + r5 * b - xi * (r5 + r6), -q5 * b + xi * (q5 + q6),
               xi * (t4 + t6), xi * (r4 - r6), -xi * (q4 - q6),
               t5 * b - xi * (t4 + t5), -1.0 + r5 * b + xi * (r4 - r5), -q5 * b - xi * (q4 - q5)];
    let (x31, x12, y31, y12) = (x[2] - x[0], x[0] - x[1], y[2] - y[0], y[0] - y[1]);
    let a2 = x31 * y12 - x12 * y31;
    let mut o = [[0.0; 9]; 3];
    for j in 0..9 {
        o[0][j] = (y31 * hxx[j] + y12 * hxe[j]) / a2;
        o[1][j] = (-x31 * hyx[j] - x12 * hye[j]) / a2;
        o[2][j] = (-x31 * hxx[j] - x12 * hxe[j] + y31 * hyx[j] + y12 * hye[j]) / a2;
    }
    (o, a2)
}

fn tri_k(x: &[f64; 4], y: &[f64; 4], dm: &Sq<3>, db: &Sq<3>, gt: f64, drill: f64) -> (Sq<9>, Sq<9>) {
    let t = allman_t(x, y);
    let (mut km, mut kb) = ([[0.0; 9]; 9], [[0.0; 9]; 9]);
    let (a, b) = (2.0 / 3.0, 1.0 / 6.0);
    for l in [[a, b, b], [b, a, b], [b, b, a]] {
        let (bt, _, a2) = lst_bt(x, y, l, &t);
        btdb(&mut km, &bt, dm, a2 / 6.0);
    }
    let (_, r, a2) = lst_bt(x, y, [1.0 / 3.0; 3], &t);
    drilling(&mut km, &r, drill * gt * a2 / 6.0);
    let c = dkt_coef(x, y);
    for (xi, eta) in [(0.5, 0.0), (0.5, 0.5), (0.0, 0.5)] {
        let (bb, a2) = dkt_b(x, y, xi, eta, &c);
        btdb(&mut kb, &bb, db, a2 / 6.0);
    }
    (km, kb)
}

/// A penalty w on the difference of every drilling rotation and the rotation r of the membrane at the centre.
fn drilling<const N: usize>(km: &mut Sq<N>, r: &[f64; N], w: f64) {
    for i in 0..N / 3 {
        let mut g = r.map(|v| -v);
        g[3 * i + 2] += 1.0;
        for a in 0..N { for b in 0..N { km[a][b] += w * g[a] * g[b]; } }
    }
}

const G2: f64 = 0.577_350_269_189_625_8;
pub const Q4_GP: [(f64, f64); 4] = [(-G2, -G2), (G2, -G2), (G2, G2), (-G2, G2)];
const Q4_N: [(f64, f64); 4] = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)];

pub fn inv2(j: &Sq<2>) -> Sq<2> {
    let d = j[0][0] * j[1][1] - j[0][1] * j[1][0];
    [[j[1][1] / d, -j[0][1] / d], [-j[1][0] / d, j[0][0] / d]]
}

/// N, dN (∂ξ, ∂η), J, det J, ∂N/∂(x, y) of the bilinear quadrilateral.
#[allow(clippy::type_complexity)]
pub fn q4(x: &[f64; 4], y: &[f64; 4], xi: f64, eta: f64) -> ([f64; 4], [[f64; 4]; 2], Sq<2>, f64, [[f64; 4]; 2]) {
    let (mut n, mut dn, mut j, mut d) = ([0.0; 4], [[0.0; 4]; 2], [[0.0; 2]; 2], [[0.0; 4]; 2]);
    for (i, (a, b)) in Q4_N.into_iter().enumerate() {
        n[i] = 0.25 * (1.0 + a * xi) * (1.0 + b * eta);
        dn[0][i] = 0.25 * a * (1.0 + b * eta);
        dn[1][i] = 0.25 * b * (1.0 + a * xi);
        for r in 0..2 { j[r][0] += dn[r][i] * x[i]; j[r][1] += dn[r][i] * y[i]; }
    }
    let dj = j[0][0] * j[1][1] - j[0][1] * j[1][0];
    let ji = inv2(&j);
    for i in 0..4 { for r in 0..2 { d[r][i] = ji[r][0] * dn[0][i] + ji[r][1] * dn[1][i]; } }
    (n, dn, j, dj, d)
}

/// The covariant shear strain γ = w,a − (βx x,a + βy y,a) at a tying point (βx = −θy, βy = θx).
fn q4_cov(x: &[f64; 4], y: &[f64; 4], xi: f64, eta: f64, a: usize) -> [f64; 12] {
    let (n, dn, j, _, _) = q4(x, y, xi, eta);
    let mut g = [0.0; 12];
    for i in 0..4 { g[3 * i] = dn[a][i]; g[3 * i + 1] = -n[i] * j[a][1]; g[3 * i + 2] = n[i] * j[a][0]; }
    g
}

fn quad_k(x: &[f64; 4], y: &[f64; 4], dm: &Sq<3>, db: &Sq<3>, ds: &Sq<2>, gt: f64, drill: f64) -> (Sq<12>, Sq<12>) {
    let (_, _, j0, dj0, d0) = q4(x, y, 0.0, 0.0);
    let j0i = inv2(&j0);
    let (ga, gc) = (q4_cov(x, y, 0.0, 1.0, 0), q4_cov(x, y, 0.0, -1.0, 0));
    let (gb, gd) = (q4_cov(x, y, -1.0, 0.0, 1), q4_cov(x, y, 1.0, 0.0, 1));
    let mut ku = [[0.0; 12]; 12];                     // 8 translations + 4 incompatible modes
    let mut kb = [[0.0; 12]; 12];
    for (xi, eta) in Q4_GP {
        let (_, _, j, dj, d) = q4(x, y, xi, eta);
        let mut b = [[0.0; 12]; 3];
        for i in 0..4 {
            b[0][2 * i] = d[0][i]; b[1][2 * i + 1] = d[1][i];
            b[2][2 * i] = d[1][i]; b[2][2 * i + 1] = d[0][i];
        }
        let f = dj0 / dj;
        for (m, s) in [(0, -2.0 * xi), (1, -2.0 * eta)] {
            let (px, py) = (j0i[0][m] * s * f, j0i[1][m] * s * f);
            b[0][8 + 2 * m] = px; b[1][9 + 2 * m] = py;
            b[2][8 + 2 * m] = py; b[2][9 + 2 * m] = px;
        }
        btdb(&mut ku, &b, dm, dj);
        let mut bb = [[0.0; 12]; 3];
        for i in 0..4 {
            bb[0][3 * i + 2] = -d[0][i];
            bb[1][3 * i + 1] = d[1][i];
            bb[2][3 * i + 2] = -d[1][i];
            bb[2][3 * i + 1] = d[0][i];
        }
        btdb(&mut kb, &bb, db, dj);
        let ji = inv2(&j);
        let mut bs = [[0.0; 12]; 2];
        for i in 0..12 {
            let gx = 0.5 * (1.0 + eta) * ga[i] + 0.5 * (1.0 - eta) * gc[i];
            let ge = 0.5 * (1.0 + xi) * gd[i] + 0.5 * (1.0 - xi) * gb[i];
            for r in 0..2 { bs[r][i] = ji[r][0] * gx + ji[r][1] * ge; }
        }
        btdb(&mut kb, &bs, ds, dj);
    }
    for r in (8..12).rev() { release(&mut ku, None, r); }
    let mut km = [[0.0; 12]; 12];
    let ix = |i: usize| 3 * (i / 2) + i % 2;
    for i in 0..8 { for j in 0..8 { km[ix(i)][ix(j)] = ku[i][j]; } }
    let mut r = [0.0; 12];
    for i in 0..4 { r[3 * i] = -0.5 * d0[1][i]; r[3 * i + 1] = 0.5 * d0[0][i]; }
    drilling(&mut km, &r, drill * gt * dj0);
    (km, kb)
}

/// The hinges of a bar: rel – per local DOF: < 0 rigid, 0 a hinge, > 0 a spring [kN/m, kNm/rad] between the node and the end of
/// the bar. k becomes the stiffness seen by the nodes; returns c: the displacements of the bar ends = c · those of the nodes.
pub fn hinges(k: &mut Sq<12>, rel: &[f64; 12]) -> Sq<12> {
    let mut c = [[0.0; 12]; 12];
    for i in 0..12 { c[i][i] = 1.0; }
    for d in 0..12 {
        let ks = rel[d];
        if ks < 0.0 || ks.is_nan() { continue; }
        let p = k[d][d] + ks;
        let mut t = [[0.0; 12]; 12];
        for i in 0..12 { t[i][i] = 1.0; }
        for j in 0..12 { t[d][j] = if p <= 0.0 { 0.0 } else if j == d { ks / p } else { -k[d][j] / p }; }
        *k = congr(k, &t);
        if ks > 0.0 {
            let mut g = t[d].map(|v| -v);
            g[d] += 1.0;
            for i in 0..12 { for j in 0..12 { k[i][j] += ks * g[i] * g[j]; } }
        } else { for i in 0..12 { k[i][d] = 0.0; k[d][i] = 0.0; } }
        let mut n = [[0.0; 12]; 12];
        for i in 0..12 { for m in 0..12 { if c[i][m] != 0.0 { for j in 0..12 { n[i][j] += c[i][m] * t[m][j]; } } } }
        c = n;
    }
    c
}

/// The DOF r released (static condensation – its force stays zero); f – the load vector condensed with it.
pub fn release<const N: usize>(k: &mut Sq<N>, f: Option<&mut [f64; N]>, r: usize) {
    let p = k[r][r];
    let row = k[r];
    if p > 0.0 {
        for i in 0..N {
            if i == r || row[i] == 0.0 { continue; }
            let c = row[i] / p;
            for j in 0..N { k[i][j] -= c * row[j]; }
        }
        if let Some(f) = f {
            for i in 0..N { if i != r { f[i] -= row[i] / p * f[r]; } }
            f[r] = 0.0;
        }
    } else if let Some(f) = f { f[r] = 0.0; }
    for i in 0..N { k[i][r] = 0.0; k[r][i] = 0.0; }
}

// ------------------------------------------------------------------------------------------------ solids

pub const TET_E: [(usize, usize); 6] = [(0, 1), (1, 2), (2, 0), (0, 3), (2, 3), (1, 3)];
const A: f64 = 0.585_410_196_624_968_5;
const B: f64 = 0.138_196_601_125_010_5;
const TET_GP: [[f64; 4]; 4] = [[A, B, B, B], [B, A, B, B], [B, B, A, B], [B, B, B, A]];
pub type Dn = [[f64; 3]; 10];
/// 3×3 blocks (a ≥ b) of a 30×30 symmetric matrix, rows a, columns b: the block (a, b) at 9·(a(a+1)/2 + b)
pub type Tri30 = [f64; 495];

/// The derivatives of the shape functions (over L1, L2, L3; L0 = 1 − …) at the Gauss points, the nodes, the centre;
/// the shape functions at the Gauss points.
pub struct TetTab { pub gp: [Dn; 4], pub node: [Dn; 10], pub mid: Dn, pub n: [[f64; 10]; 4] }

pub fn tab() -> &'static TetTab {
    static T: OnceLock<TetTab> = OnceLock::new();
    T.get_or_init(|| {
        let dn = |l: [f64; 4]| {
            let mut d = [[0.0; 4]; 10];
            for i in 0..4 { d[i][i] = 4.0 * l[i] - 1.0; }
            for (m, (i, j)) in TET_E.into_iter().enumerate() { d[4 + m][i] = 4.0 * l[j]; d[4 + m][j] = 4.0 * l[i]; }
            let mut o = [[0.0; 3]; 10];
            for n in 0..10 { for k in 0..3 { o[n][k] = d[n][k + 1] - d[n][0]; } }
            o
        };
        let mut t = TetTab { gp: TET_GP.map(dn), node: [[[0.0; 3]; 10]; 10], mid: dn([0.25; 4]), n: [[0.0; 10]; 4] };
        for i in 0..4 { let mut l = [0.0; 4]; l[i] = 1.0; t.node[i] = dn(l); }
        for (m, (i, j)) in TET_E.into_iter().enumerate() { let mut l = [0.0; 4]; l[i] = 0.5; l[j] = 0.5; t.node[4 + m] = dn(l); }
        for (g, l) in TET_GP.iter().enumerate() {
            for i in 0..4 { t.n[g][i] = l[i] * (2.0 * l[i] - 1.0); }
            for (m, (i, j)) in TET_E.into_iter().enumerate() { t.n[g][4 + m] = 4.0 * l[i] * l[j]; }
        }
        t
    })
}

pub fn tet_det(x: &[V3; 10], dn: &Dn) -> (Sq<3>, f64) {
    let mut j = [[0.0; 3]; 3];
    for n in 0..10 { for a in 0..3 { for b in 0..3 { j[a][b] += dn[n][a] * x[n][b]; } } }
    let d = j[0][0] * (j[1][1] * j[2][2] - j[1][2] * j[2][1]) - j[0][1] * (j[1][0] * j[2][2] - j[1][2] * j[2][0])
        + j[0][2] * (j[1][0] * j[2][1] - j[1][1] * j[2][0]);
    (j, d)
}

/// ∂N/∂x of the 10 nodes and det J.
pub fn tet_grad(x: &[V3; 10], dn: &Dn) -> (Dn, f64) {
    let (j, d) = tet_det(x, dn);
    let mut v = [[0.0; 3]; 3];
    for a in 0..3 { for b in 0..3 {
        let (a1, a2, b1, b2) = ((b + 1) % 3, (b + 2) % 3, (a + 1) % 3, (a + 2) % 3);
        v[a][b] = (j[a1][b1] * j[a2][b2] - j[a1][b2] * j[a2][b1]) / d;
    } }
    let mut g = [[0.0; 3]; 10];
    for n in 0..10 { for a in 0..3 { g[n][a] = v[a][0] * dn[n][0] + v[a][1] * dn[n][1] + v[a][2] * dn[n][2]; } }
    (g, d)
}

pub fn lame(e: f64, nu: f64) -> (f64, f64) { (e * nu / ((1.0 + nu) * (1.0 - 2.0 * nu)), e / (2.0 * (1.0 + nu))) }

/// The isotropic material matrix; strains εx εy εz γxy γyz γzx.
pub fn iso_d((la, mu): (f64, f64)) -> Sq<6> {
    let mut d = [[0.0; 6]; 6];
    for i in 0..3 { for j in 0..3 { d[i][j] = la; } d[i][i] += 2.0 * mu; d[i + 3][i + 3] = mu; }
    d
}

#[inline]
pub fn blk(a: usize, b: usize) -> usize { 9 * (a * (a + 1) / 2 + b) }

/// The stiffness of an isotropic TET10.
pub fn tet_k_iso(x: &[V3; 10], (la, mu): (f64, f64)) -> Tri30 {
    let mut o = [0.0; 495];
    for dn in &tab().gp {
        let (g, dj) = tet_grad(x, dn);
        let w = dj / 24.0;
        for a in 0..10 { for b in 0..=a {
            let (ga, gb) = (&g[a], &g[b]);
            let s = w * mu * (ga[0] * gb[0] + ga[1] * gb[1] + ga[2] * gb[2]);
            let k = &mut o[blk(a, b)..blk(a, b) + 9];
            for r in 0..3 {
                for c in 0..3 { k[3 * r + c] += w * (la * ga[r] * gb[c] + mu * ga[c] * gb[r]); }
                k[4 * r] += s;
            }
        } }
    }
    o
}

/// Bᵀ of one node times a stress: [∂x, ∂y, ∂z] and σ = (xx yy zz xy yz zx)
#[inline]
pub fn bt_s(g: &V3, s: &[f64; 6]) -> V3 {
    [g[0] * s[0] + g[1] * s[3] + g[2] * s[5], g[1] * s[1] + g[0] * s[3] + g[2] * s[4], g[2] * s[2] + g[1] * s[4] + g[0] * s[5]]
}

/// The stiffness of a TET10 with the material matrix d (a cracked one).
pub fn tet_k(x: &[V3; 10], d: &Sq<6>) -> Tri30 {
    let mut o = [0.0; 495];
    for dn in &tab().gp {
        let (g, dj) = tet_grad(x, dn);
        let w = dj / 24.0;
        for b in 0..10 {
            // D · B of the node b, column by column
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
    o
}

/// The strains from the gradients of the shape functions and the node displacements.
#[inline]
pub fn tet_eps(g: &Dn, u: &[V3; 10]) -> [f64; 6] {
    let mut t = [[0.0; 3]; 3];
    for n in 0..10 { for a in 0..3 { for b in 0..3 { t[a][b] += g[n][a] * u[n][b]; } } }
    [t[0][0], t[1][1], t[2][2], t[1][0] + t[0][1], t[2][1] + t[1][2], t[2][0] + t[0][2]]
}

/// The stresses at the 10 nodes.
pub fn tet_stress(x: &[V3; 10], d: &Sq<6>, u: &[V3; 10]) -> [f64; 60] {
    let mut o = [0.0; 60];
    for (n, dn) in tab().node.iter().enumerate() {
        o[6 * n..6 * n + 6].copy_from_slice(&mul(d, &tet_eps(&tet_grad(x, dn).0, u)));
    }
    o
}

/// The nodal forces of the stresses.
pub fn tet_force(x: &[V3; 10], d: &Sq<6>, u: &[V3; 10]) -> [V3; 10] {
    let mut o = [[0.0; 3]; 10];
    for dn in &tab().gp {
        let (g, dj) = tet_grad(x, dn);
        let s = mul(d, &tet_eps(&g, u));
        for n in 0..10 { let f = bt_s(&g[n], &s); for k in 0..3 { o[n][k] += dj / 24.0 * f[k]; } }
    }
    o
}

/// ∫ ∂Nᵢ/∂xₐ Sₐᵦ ∂Nⱼ/∂xᵦ dV for the stresses at the 10 nodes – the geometric stiffness of u, v, w.
pub fn tet_kg(x: &[V3; 10], sig: &[f64]) -> Sq<10> {
    let mut o = [[0.0; 10]; 10];
    let t = tab();
    for q in 0..4 {
        let mut s = [0.0; 6];
        for n in 0..10 { for c in 0..6 { s[c] += t.n[q][n] * sig[6 * n + c]; } }
        let (g, dj) = tet_grad(x, &t.gp[q]);
        for b in 0..10 {
            let f = bt_s(&g[b], &s);                  // S · ∇N (symmetric S)
            for a in 0..10 { o[a][b] += dj / 24.0 * (g[a][0] * f[0] + g[a][1] * f[1] + g[a][2] * f[2]); }
        }
    }
    o
}

/// The consistent mass of a TET10 (the same for each direction), rho – the mass of 1 m³ (exact for straight edges).
pub fn tet_mass(x: &[V3; 10], rho: f64) -> Sq<10> {
    let c = rho * tab().gp.iter().map(|d| tet_det(x, d).1).sum::<f64>().abs() / 24.0 / 420.0;
    let ends = |n: usize| if n < 4 { [n, n] } else { let (i, j) = TET_E[n - 4]; [i, j] };
    let mut o = [[0.0; 10]; 10];
    for a in 0..10 { for b in 0..10 {
        let (p, q) = (ends(a), ends(b));
        let met = p.contains(&q[0]) || p.contains(&q[1]);
        o[a][b] = c * match (a < 4, b < 4) {
            (true, true) => if a == b { 6.0 } else { 1.0 },
            (false, false) => if a == b { 32.0 } else if met { 16.0 } else { 8.0 },
            _ => if met { -4.0 } else { -6.0 },
        };
    } }
    o
}

/// The eigenvalues (descending) and the eigenvectors (rows) of a symmetric 3×3 tensor given as xx yy zz xy yz zx.
pub fn eig3(s: &[f64; 6]) -> (V3, Sq<3>) {
    let mut a = [[s[0], s[3], s[5]], [s[3], s[1], s[4]], [s[5], s[4], s[2]]];
    let mut v = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]];        // rows
    for _ in 0..50 {
        let off = a[0][1] * a[0][1] + a[0][2] * a[0][2] + a[1][2] * a[1][2];
        let d = a[0][0] * a[0][0] + a[1][1] * a[1][1] + a[2][2] * a[2][2];
        if off <= 1e-32 * d || off == 0.0 { break; }
        for (p, q) in [(0, 1), (0, 2), (1, 2)] {
            if a[p][q] == 0.0 { continue; }
            let th = (a[q][q] - a[p][p]) / (2.0 * a[p][q]);
            let t = if th >= 0.0 { 1.0 } else { -1.0 } / (th.abs() + (th * th + 1.0).sqrt());
            let c = 1.0 / (t * t + 1.0).sqrt();
            let sn = t * c;
            for k in 0..3 { let (x, y) = (a[k][p], a[k][q]); a[k][p] = c * x - sn * y; a[k][q] = sn * x + c * y; }
            for k in 0..3 { let (x, y) = (a[p][k], a[q][k]); a[p][k] = c * x - sn * y; a[q][k] = sn * x + c * y; }
            for k in 0..3 { let (x, y) = (v[p][k], v[q][k]); v[p][k] = c * x - sn * y; v[q][k] = sn * x + c * y; }
        }
    }
    let mut ix = [0, 1, 2];
    ix.sort_by(|&i, &j| a[j][j].total_cmp(&a[i][i]));
    (ix.map(|i| a[i][i]), ix.map(|i| v[i]))
}
