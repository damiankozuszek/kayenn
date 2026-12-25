//! The stability of a soil section: strength reduction in plane strain. The soil – elastic, perfectly plastic (Mohr–Coulomb
//! with its own angle of dilation), six-node triangles with three points of integration. For a factor F the strength
//! c / F, tan φ / F is taken and the equilibrium under the whole load is sought from the unstressed state (one step); the
//! largest F with an equilibrium is the factor of safety. The flow with ψ ≠ φ: a sequence of associated
//! problems (Krabbenhøft, Karim, Lyamin, Sloan 2012, Int. J. Numer. Meth. Eng. 90) – the yield planes sloped by ψ, their cohesion such
//! that at the present mean stress of the point the strength is that of c, φ; at the end both agree. The equilibrium: the Newton method
//! damped by a part of the elastic stiffness, the step – to the least energy along its direction; the equations – GMRES guided by the
//! factorised symmetric part of the tangent.
//! Tension is positive; strains: εx, εy, γxy.

use crate::bishop::Tie;
use crate::chol::Llt;
use crate::elem::eig3;
use crate::order::Graph;
use rayon::prelude::*;

/// A soil (c, sin φ …) or an elastic body (elastic = true).
#[derive(Clone, Copy)]
pub struct Mat { pub e: f64, pub nu: f64, pub c: f64, pub phi: f64, pub psi: f64, pub t: f64, pub elastic: bool }

/// The strength reduced by F.
#[derive(Clone, Copy)]
struct Red { la: f64, mu: f64, k: f64, sf: f64, sp: f64, ap: f64, elastic: bool }

impl Mat {
    fn red(&self, f: f64) -> Red {
        let phi = (self.phi.tan() / f).atan();
        let psi = self.psi.min(phi);                         // (never more dilation than friction)
        Red { la: self.e * self.nu / ((1.0 + self.nu) * (1.0 - 2.0 * self.nu)), mu: self.e / (2.0 * (1.0 + self.nu)), k: 2.0 * self.c / f * phi.cos(),
              sf: phi.sin(), sp: psi.sin(), ap: if phi > 1e-9 { self.c / f / phi.tan() } else { f64::INFINITY }, elastic: self.elastic }
    }
}

impl Red {
    /// The strength of the planes sloped by ψ equal to that of c, φ at the sum σ1 + σ3 of a point.
    fn at(&self, sum: f64) -> f64 { (self.k - (self.sf - self.sp) * sum).max(0.0) }
}

/// The return of the sorted principal stresses s1 ≥ s2 ≥ s3 to the Mohr–Coulomb pyramid (Clausen et al. 2006; de Souza Neto
/// et al. 2008, ch. 8). None – elastic.
fn back(m: &Red, k: f64, s: [f64; 3]) -> Option<[f64; 3]> {
    let f = (s[0] - s[2]) + (s[0] + s[2]) * m.sp - k;
    let eps = 1e-12 * (k + s[0].abs() + s[2].abs());
    if f <= eps && s[0] <= m.ap + eps { return None; }
    let q = if f <= eps { s } else { planes(m, k, f, s) };
    // no principal stress over the apex of the pyramid c, φ (continuous; the strength at the apex falls to zero – Red::at)
    Some(q.map(|v| v.min(m.ap)))
}

fn planes(m: &Red, k: f64, f: f64, s: [f64; 3]) -> [f64; 3] {
    let (la, mu, sp) = (m.la, m.mu, m.sp);
    let d = |g: [f64; 3]| { let t = la * (g[0] + g[1] + g[2]); [t + 2.0 * mu * g[0], t + 2.0 * mu * g[1], t + 2.0 * mu * g[2]] };
    let dot = |a: &[f64; 3], b: &[f64; 3]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    let n1 = [1.0 + sp, 0.0, sp - 1.0];
    let g1 = d(n1);
    let l = f / dot(&n1, &g1);
    let r = [s[0] - l * g1[0], s[1] - l * g1[1], s[2] - l * g1[2]];
    let tol = 1e-10 * (k + s[0].abs() + s[2].abs());
    if r[0] >= r[1] - tol && r[1] >= r[2] - tol { return r; }
    // an edge: the second plane – (2, 3) when σ1 = σ2, (1, 2) when σ2 = σ3
    let n2 = if r[1] > r[0] { [0.0, 1.0 + sp, sp - 1.0] } else { [1.0 + sp, sp - 1.0, 0.0] };
    let g2 = d(n2);
    let f2 = dot(&n2, &s) - k;
    let (a, b, c, e) = (dot(&n1, &g1), dot(&n1, &g2), dot(&n2, &g1), dot(&n2, &g2));
    let det = a * e - b * c;
    let (l1, l2) = ((f * e - b * f2) / det, (a * f2 - c * f) / det);
    [s[0] - l1 * g1[0] - l2 * g2[0], s[1] - l1 * g1[1] - l2 * g2[1], s[2] - l1 * g1[2] - l2 * g2[2]]
}

/// The stress σx, σy, τ, σz for the strain; whether it yields; σ1 + σ3. k – the strength of the planes (Red::at).
fn stress(m: &Red, k: f64, e: [f64; 3]) -> ([f64; 4], bool, f64) {
    let tr = m.la * (e[0] + e[1]);
    let s = [tr + 2.0 * m.mu * e[0], tr + 2.0 * m.mu * e[1], m.mu * e[2], tr];
    if m.elastic { return (s, false, 0.0); }
    let (cn, r) = (0.5 * (s[0] + s[1]), (0.25 * (s[0] - s[1]).powi(2) + s[2] * s[2]).sqrt());
    let (p1, p2) = (cn + r, cn - r);
    // the place of σz among the principal stresses
    let (v, z) = if s[3] >= p1 { ([s[3], p1, p2], 0) } else if s[3] >= p2 { ([p1, s[3], p2], 1) } else { ([p1, p2, s[3]], 2) };
    let Some(w) = back(m, k, v) else { return (s, false, v[0] + v[2]) };
    let (q1, q2, sz) = match z { 0 => (w[1], w[2], w[0]), 1 => (w[0], w[2], w[1]), _ => (w[0], w[1], w[2]) };
    let (cn, rn) = (0.5 * (q1 + q2), 0.5 * (q1 - q2));
    let (c2, s2) = if r > 0.0 { (0.5 * (s[0] - s[1]) / r, s[2] / r) } else { (1.0, 0.0) };
    ([cn + rn * c2, cn - rn * c2, rn * s2, sz], true, w[0].max(w[1]) + w[2].min(w[1]))
}

/// The elastic matrix of the material.
fn elastic(m: &Red) -> [[f64; 3]; 3] { [[m.la + 2.0 * m.mu, m.la, 0.0], [m.la, m.la + 2.0 * m.mu, 0.0], [0.0, 0.0, m.mu]] }

/// The tangent of a point (differences of the stress) with be of the elastic matrix added; None – the point is elastic.
fn tangent(m: &Red, k: f64, e: [f64; 3], be: f64) -> Option<[[f64; 3]; 3]> {
    let (s, y, _) = stress(m, k, e);
    if !y { return None; }
    let h = 1e-7 * (e[0].abs() + e[1].abs() + e[2].abs()).max(1e-12);
    let mut d = elastic(m);
    for j in 0..3 {
        let mut q = e;
        q[j] += h;
        let (t, _, _) = stress(m, k, q);
        for i in 0..3 { d[i][j] = be * d[i][j] + (1.0 - be) * (t[i] - s[i]) / h; }
    }
    Some(d)
}

/// The strength of the planes agreeing with the stress they give (the true law of c, φ, ψ).
fn agree(m: &Red, mut k: f64, e: [f64; 3]) -> f64 {
    if m.elastic || m.sf - m.sp < 1e-12 { return m.k; }
    for _ in 0..30 {
        let q = m.at(stress(m, k, e).2);
        let d = (q - k).abs();
        k = q;
        if d <= 1e-10 * (k + m.k) { break; }
    }
    k
}

/// The tangent of the true law (unsymmetric); None – the point is elastic.
fn true_tangent(m: &Red, k: f64, e: [f64; 3], be: f64) -> Option<[[f64; 3]; 3]> {
    let (s, y, _) = stress(m, k, e);
    if !y { return None; }
    let h = 1e-6 * (e[0].abs() + e[1].abs() + e[2].abs()).max(1e-12);
    let mut d = elastic(m);
    for j in 0..3 {
        let mut q = e;
        q[j] += h;
        let (t, _, _) = stress(m, agree(m, k, q), q);
        for i in 0..3 { d[i][j] = be * d[i][j] + (1.0 - be) * (t[i] - s[i]) / h; }
    }
    Some(d)
}

/// The symmetric positive definite matrix guiding GMRES: the symmetric part of d, its stiffness against the elastic one kept
/// between lo and 1.
fn guide(m: &Red, d: &[[f64; 3]; 3], lo: f64) -> [[f64; 3]; 3] {
    // the elastic matrix = Q diag Qᵀ (the volume, two shears); in L = Q √diag the tangent is close to 0…1
    let r2 = 0.5f64.sqrt();
    let q = [[r2, r2, 0.0], [r2, -r2, 0.0], [0.0, 0.0, 1.0]];
    let w = [(2.0 * (m.la + m.mu)).sqrt(), (2.0 * m.mu).sqrt(), m.mu.sqrt()];
    let mut a = [[0.0; 3]; 3];
    for i in 0..3 { for j in 0..3 {
        let mut v = 0.0;
        for k in 0..3 { for l in 0..3 { v += q[k][i] * 0.5 * (d[k][l] + d[l][k]) * q[l][j]; } }
        a[i][j] = v / (w[i] * w[j]);
    } }
    let (l, v) = eig3(&[a[0][0], a[1][1], a[2][2], a[0][1], a[1][2], a[0][2]]);      // (the vectors – rows)
    let mut o = [[0.0; 3]; 3];
    for k in 0..3 {
        let lk = l[k].clamp(lo, 1.0);
        let c: [f64; 3] = std::array::from_fn(|i| (0..3).map(|n| q[i][n] * w[n] * v[k][n]).sum());
        for i in 0..3 { for j in 0..3 { o[i][j] += lk * c[i] * c[j]; } }
    }
    o
}

/// The derivatives of the shape functions at the three points and their weights (corners 0–2, middles 01, 12, 20).
struct Geo { b: [[[f64; 2]; 6]; 3], w: f64 }
const GP: [[f64; 3]; 3] = [[2.0 / 3.0, 1.0 / 6.0, 1.0 / 6.0], [1.0 / 6.0, 2.0 / 3.0, 1.0 / 6.0], [1.0 / 6.0, 1.0 / 6.0, 2.0 / 3.0]];

fn geo(p: [[f64; 2]; 3], t: f64) -> Geo {
    let a2 = (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[2][0] - p[0][0]) * (p[1][1] - p[0][1]);
    let g: [[f64; 2]; 3] = std::array::from_fn(|i| { let (j, k) = ((i + 1) % 3, (i + 2) % 3); [(p[j][1] - p[k][1]) / a2, (p[k][0] - p[j][0]) / a2] });
    let b = GP.map(|l| std::array::from_fn(|n| std::array::from_fn(|c| {
        if n < 3 { (4.0 * l[n] - 1.0) * g[n][c] } else { let (i, j) = (n - 3, (n - 2) % 3); 4.0 * (l[i] * g[j][c] + l[j] * g[i][c]) }
    })));
    Geo { b, w: a2 / 6.0 * t }
}

pub struct Slope {
    tri: Vec<[u32; 6]>,
    mat: Vec<u32>,
    mats: Vec<Mat>,
    g: Vec<Geo>,
    /// the unknown of every displacement (u32::MAX – held)
    fi: Vec<u32>,
    n: usize,
    llt: Llt,
    /// the place of every pair of unknowns of an element (12 × 12, NO – none / the upper triangle) in the values
    at: Vec<[u32; 144]>,
    nv: usize,
    f: Vec<f64>,
    fnorm: f64,
    /// the reinforcement: its points of integration
    ties: Vec<Rod>,
    /// the largest displacement of the elastic solution
    pub uel: f64,
}

/// A point of a reinforcement in the triangle e: its strain = b · the displacements of the triangle, w – its length, ea – the stiffness, cap – the
/// largest tension. Bonded to the soil; the slip on the soil is in cap (bishop.rs, Tie). No compression.
struct Rod { e: usize, b: [f64; 12], w: f64, ea: f64, cap: f64, tie: usize, s: f64 }

impl Rod {
    fn strain(&self, v: &[f64; 12]) -> f64 { self.b.iter().zip(v).map(|(b, v)| b * v).sum() }
}

/// The points of the reinforcement: every one cut into its pieces inside the triangles, two points in each.
fn rods(x: &[[f64; 2]], tri: &[[u32; 6]], ties: &[(Tie, f64)]) -> Vec<Rod> {
    let mut o = Vec::new();
    for (nr, (t, ea)) in ties.iter().enumerate() {
        let (d, l) = (t.dir(), t.len());
        let tol = 1e-9 * l.max(1.0);
        let mut part: Vec<(f64, f64, usize)> = Vec::new();
        for (e, q) in tri.iter().enumerate() {
            let p: [[f64; 2]; 3] = std::array::from_fn(|i| x[q[i] as usize]);
            let (mut a, mut b) = (0.0f64, l);
            for i in 0..3 {                                  // (inside – on the left of every side)
                let (u, v) = (p[i], p[(i + 1) % 3]);
                let n = [u[1] - v[1], v[0] - u[0]];
                let h = n[0].hypot(n[1]);
                let (c, k) = (((t.a[0] - u[0]) * n[0] + (t.a[1] - u[1]) * n[1]) / h, (d[0] * n[0] + d[1] * n[1]) / h);
                if k.abs() < 1e-9 { if c < -1e-7 * l.max(1.0) { b = -1.0; } } else if k > 0.0 { a = a.max(-c / k); } else { b = b.min(-c / k); }
            }
            if b > a + tol { part.push((a, b, e)); }
        }
        part.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.total_cmp(&b.1)).then(a.2.cmp(&b.2)));
        let mut end = 0.0;                                   // (along a side of two triangles – only one of them)
        for (a, b, e) in part {
            let a = f64::max(a, end);
            if b <= a + tol { continue; }
            end = b;
            let q = tri[e].map(|i| x[i as usize]);
            let a2 = (q[1][0] - q[0][0]) * (q[2][1] - q[0][1]) - (q[2][0] - q[0][0]) * (q[1][1] - q[0][1]);
            for k in [-1.0, 1.0] {
                let s = 0.5 * (a + b) + k * 0.5 * (b - a) / 3f64.sqrt();
                let p = [t.a[0] + s * d[0], t.a[1] + s * d[1]];
                let sh: [(f64, f64); 3] = std::array::from_fn(|i| {   // the area coordinate and its derivative along the reinforcement
                    let (u, v) = (q[(i + 1) % 3], q[(i + 2) % 3]);
                    (((u[0] - p[0]) * (v[1] - p[1]) - (v[0] - p[0]) * (u[1] - p[1])) / a2, ((u[1] - v[1]) * d[0] + (v[0] - u[0]) * d[1]) / a2)
                });
                let b12 = std::array::from_fn(|c| {
                    let n = c / 2;
                    let g = if n < 3 { (4.0 * sh[n].0 - 1.0) * sh[n].1 } else { let (i, j) = (n - 3, (n - 2) % 3); 4.0 * (sh[i].0 * sh[j].1 + sh[j].0 * sh[i].1) };
                    g * d[c % 2]
                });
                o.push(Rod { e, b: b12, w: 0.5 * (b - a), ea: *ea, cap: t.at(s), tie: nr, s });
            }
        }
    }
    o
}

/// One search for the equilibrium.
pub struct Try { pub f: f64, pub ok: bool, pub it: usize, pub res: f64, pub umax: f64 }

const KRY: usize = 40;                                       // the most steps of GMRES in one iteration
const STALL: usize = 30;                                     // no equilibrium: so many iterations without a real progress
const STILL: f64 = 5.0;                                      // displacements up to so many times those of the elastic body – nothing slides
const FAR: f64 = 100.0;                                      // … or displacements so many times those of the elastic body

/// The matrices of the elements: k(e) = Σ w Bᵀ d B.
fn elements(tri: &[[u32; 6]], g: &[Geo], d: impl Fn(usize, usize) -> [[f64; 3]; 3] + Sync) -> Vec<[f64; 144]> {
    (0..tri.len()).into_par_iter().with_min_len(128).map(|e| {
        let mut k = [0.0; 144];
        for p in 0..3 {
            let (d, b) = (d(e, p), &g[e].b[p]);
            // the columns of D B
            let db: [[f64; 3]; 12] = std::array::from_fn(|s| { let v = b[s / 2]; std::array::from_fn(|i|
                if s % 2 == 0 { d[i][0] * v[0] + d[i][2] * v[1] } else { d[i][1] * v[1] + d[i][2] * v[0] }) });
            for q in 0..12 {
                let v = b[q / 2];
                for s in 0..12 { k[12 * q + s] += g[e].w * if q % 2 == 0 { v[0] * db[s][0] + v[1] * db[s][2] } else { v[1] * db[s][1] + v[0] * db[s][2] }; }
            }
        }
        k
    }).collect()
}
fn gather(k: &[[f64; 144]], at: &[[u32; 144]], nv: usize) -> Vec<f64> {
    let mut o = vec![0.0; nv];
    for (at, k) in at.iter().zip(k) { for (&a, &k) in at.iter().zip(k) { if a != u32::MAX { o[a as usize] += k; } } }
    o
}
/// k += c · w · b bᵀ of a point of the reinforcement.
fn stiffen(k: &mut [f64; 144], q: &Rod, c: f64) {
    for i in 0..12 { for j in 0..12 { k[12 * i + j] += c * q.w * q.b[i] * q.b[j]; } }
}
fn dot(a: &[f64], b: &[f64]) -> f64 { a.iter().zip(b).map(|(x, y)| x * y).sum() }

impl Slope {
    /// body – at every point of integration the unit weight and the pore pressure (the stresses are effective: σ = σ′ − u); load – the
    /// forces of the nodes.
    pub fn new(x: &[[f64; 2]], tri: Vec<[u32; 6]>, mat: Vec<u32>, mats: Vec<Mat>, fix: &[bool], load: &[f64], body: &[[f64; 2]], ties: &[(Tie, f64)]) -> Result<Slope, String> {
        let nn = x.len();
        if tri.len() != mat.len() || fix.len() != 2 * nn || body.len() != 3 * tri.len() || load.len() != 2 * nn || tri.iter().flatten().any(|&i| i as usize >= nn)
            || mat.iter().any(|&m| m as usize >= mats.len()) { return Err("błędny opis przekroju".into()); }
        let g: Vec<Geo> = tri.iter().zip(&mat).map(|(t, &m)| geo([x[t[0] as usize], x[t[1] as usize], x[t[2] as usize]], mats[m as usize].t)).collect();
        if g.iter().any(|g| !(g.w > 0.0)) { return Err("odwrócony element przekroju".into()); }
        let mut used = vec![false; nn];
        for &i in tri.iter().flatten() { used[i as usize] = true; }
        let mut fi = vec![u32::MAX; 2 * nn];
        let mut n = 0;
        for d in 0..2 * nn { if used[d / 2] && !fix[d] { fi[d] = n; n += 1; } }
        let n = n as usize;
        if n == 0 { return Err("przekrój nie ma swobodnych węzłów".into()); }
        // the nodes joined by elements
        let mut nb: Vec<Vec<u32>> = vec![Vec::new(); nn];
        for t in &tri { for &a in t { for &b in t { if a != b { nb[a as usize].push(b); } } } }
        for v in &mut nb { v.sort_unstable(); v.dedup(); }
        let (mut ptr, mut idx) = (vec![0usize], Vec::new());
        for j in 0..nn { for c in 0..2 {
            let k = fi[2 * j + c];
            if k == u32::MAX { continue; }
            idx.push(k as usize);
            if c == 0 && fi[2 * j + 1] != u32::MAX { idx.push(fi[2 * j + 1] as usize); }
            for &i in nb[j].iter().filter(|&&i| i as usize > j) { for r in 0..2 { let q = fi[2 * i as usize + r]; if q != u32::MAX { idx.push(q as usize); } } }
            ptr.push(idx.len());
        } }
        let mut gr = Graph { ptr: vec![0], adj: Vec::new(), w: Vec::new(), x: Vec::new() };
        let mut vx = vec![u32::MAX; nn];
        let mut group = vec![0u32; n];
        for j in 0..nn {
            let w = (0..2).filter(|&c| fi[2 * j + c] != u32::MAX).count();
            if w == 0 { continue; }
            vx[j] = gr.w.len() as u32;
            gr.w.push(w as u32);
            gr.x.push([x[j][0], x[j][1], 0.0]);
            for c in 0..2 { if fi[2 * j + c] != u32::MAX { group[fi[2 * j + c] as usize] = vx[j]; } }
        }
        for j in 0..nn { if vx[j] != u32::MAX { gr.adj.extend(nb[j].iter().map(|&i| vx[i as usize]).filter(|&i| i != u32::MAX)); gr.ptr.push(gr.adj.len()); } }
        let mut at = vec![[u32::MAX; 144]; tri.len()];
        for (t, at) in tri.iter().zip(&mut at) { for q in 0..12 { for s in 0..12 {
            let (i, j) = (fi[2 * t[q / 2] as usize + q % 2], fi[2 * t[s / 2] as usize + s % 2]);
            if i == u32::MAX || j == u32::MAX || i < j { continue; }
            let c = &idx[ptr[j as usize]..ptr[j as usize + 1]];
            at[12 * q + s] = (ptr[j as usize] + c.binary_search(&(i as usize)).map_err(|_| "macierz")?) as u32;
        } } }
        let mut llt = Llt::new(n, &ptr, &idx, &gr, &group)?;
        let ties = rods(x, &tri, ties);
        let mut el = elements(&tri, &g, |e, _| elastic(&mats[mat[e] as usize].red(1.0)));
        for q in &ties { stiffen(&mut el[q.e], q, q.ea); }
        let el = gather(&el, &at, idx.len());
        if !llt.factor(&el)? { return Err("mechanizm".into()); }
        let mut f = vec![0.0; n];
        for d in 0..2 * nn { if fi[d] != u32::MAX { f[fi[d] as usize] = load[d]; } }
        for (e, t) in tri.iter().enumerate() { for p in 0..3 {
            let ([ga, u], l) = (body[3 * e + p], GP[p]);
            for (a, &i) in t.iter().enumerate() {
                let n = if a < 3 { l[a] * (2.0 * l[a] - 1.0) } else { 4.0 * l[a - 3] * l[(a - 2) % 3] };
                for c in 0..2 {
                    let k = fi[2 * i as usize + c];
                    if k != u32::MAX { f[k as usize] += g[e].w * (g[e].b[p][a][c] * u - if c == 1 { n * ga } else { 0.0 }); }
                }
            }
        } }
        let fnorm = f.iter().map(|a| a * a).sum::<f64>().sqrt();
        if fnorm == 0.0 { return Err("brak obciążenia przekroju".into()); }
        let mut u = f.clone();
        llt.solve(&mut u, 1);
        let uel = umax(&u);
        Ok(Slope { nv: idx.len(), at, tri, mat, mats, g, fi, n, llt, f, fnorm, uel, ties })
    }

    fn strain(&self, e: usize, p: usize, u: &[f64]) -> [f64; 3] {
        let mut s = [0.0; 3];
        for (a, &i) in self.tri[e].iter().enumerate() {
            let g = self.g[e].b[p][a];
            let v = |c: usize| { let k = self.fi[2 * i as usize + c]; if k == u32::MAX { 0.0 } else { u[k as usize] } };
            let (ux, uy) = (v(0), v(1));
            s[0] += g[0] * ux;
            s[1] += g[1] * uy;
            s[2] += g[1] * ux + g[0] * uy;
        }
        s
    }

    fn local(&self, e: usize, u: &[f64]) -> [f64; 12] {
        std::array::from_fn(|q| { let k = self.fi[2 * self.tri[e][q / 2] as usize + q % 2]; if k == u32::MAX { 0.0 } else { u[k as usize] } })
    }

    /// The matrices of the elements with the reinforcement at the displacements u; be – the part of the stiffness left where it does not work (torn,
    /// pulled out, compressed).
    fn tied(&self, mut k: Vec<[f64; 144]>, u: &[f64], be: f64) -> Vec<[f64; 144]> {
        for q in &self.ties {
            let n = q.ea * q.strain(&self.local(q.e, u));
            stiffen(&mut k[q.e], q, if n > 0.0 && n < q.cap { q.ea } else { be * q.ea });
        }
        k
    }

    /// The tension of the reinforcement: (its number, the distance from its beginning, the force, the largest one).
    pub fn tension(&self, u: &[f64]) -> Vec<[f64; 4]> {
        self.ties.iter().map(|q| [q.tie as f64, q.s, (q.ea * q.strain(&self.local(q.e, u))).clamp(0.0, q.cap), q.cap]).collect()
    }

    /// The strengths of the points at the displacements u; and their mean relative change.
    fn strengths(&self, red: &[Red], ks: &[f64], u: &[f64]) -> (Vec<f64>, f64) {
        let v: Vec<f64> = ks.par_iter().enumerate().with_min_len(512).map(|(q, &k)| {
            let m = &red[self.mat[q / 3] as usize];
            if m.elastic || m.sf - m.sp < 1e-12 { return k; }
            m.at(stress(m, k, self.strain(q / 3, q % 3, u)).2)
        }).collect();
        let (mut a, mut b) = (0.0, 0.0);
        for (q, (x, y)) in v.iter().zip(ks).enumerate() { let w = self.g[q / 3].w; a += w * (x - y).abs(); b += w * x; }
        (v, a / b.max(1e-300))
    }

    /// The unbalanced forces f − ∫ Bᵀ σ.
    fn unbalanced(&self, red: &[Red], ks: &[f64], u: &[f64]) -> Vec<f64> {
        const CH: usize = 512;
        let part: Vec<Vec<[f64; 12]>> = (0..self.tri.len().div_ceil(CH)).into_par_iter().map(|c| {
            (c * CH..((c + 1) * CH).min(self.tri.len())).map(|e| {
                let (m, g) = (&red[self.mat[e] as usize], &self.g[e]);
                let mut o = [0.0; 12];
                for p in 0..3 {
                    let (s, _, _) = stress(m, ks[3 * e + p], self.strain(e, p, u));
                    for a in 0..6 {
                        o[2 * a] += g.w * (g.b[p][a][0] * s[0] + g.b[p][a][1] * s[2]);
                        o[2 * a + 1] += g.w * (g.b[p][a][1] * s[1] + g.b[p][a][0] * s[2]);
                    }
                }
                o
            }).collect()
        }).collect();
        let mut r = self.f.clone();
        for (t, o) in self.tri.iter().zip(part.iter().flatten()) { for a in 0..12 {
            let k = self.fi[2 * t[a / 2] as usize + a % 2];
            if k != u32::MAX { r[k as usize] -= o[a]; }
        } }
        for q in &self.ties {
            let n = (q.ea * q.strain(&self.local(q.e, u))).clamp(0.0, q.cap) * q.w;
            for a in 0..12 { let k = self.fi[2 * self.tri[q.e][a / 2] as usize + a % 2]; if k != u32::MAX { r[k as usize] -= n * q.b[a]; } }
        }
        r
    }

    /// y = K x of the matrices of the elements.
    fn times(&self, k: &[[f64; 144]], x: &[f64]) -> Vec<f64> {
        let part: Vec<[f64; 12]> = k.par_iter().zip(&self.tri).with_min_len(256).map(|(k, t)| {
            let v: [f64; 12] = std::array::from_fn(|s| { let i = self.fi[2 * t[s / 2] as usize + s % 2]; if i == u32::MAX { 0.0 } else { x[i as usize] } });
            std::array::from_fn(|q| (0..12).map(|s| k[12 * q + s] * v[s]).sum())
        }).collect();
        let mut y = vec![0.0; self.n];
        for (t, o) in self.tri.iter().zip(&part) { for q in 0..12 { let i = self.fi[2 * t[q / 2] as usize + q % 2]; if i != u32::MAX { y[i as usize] += o[q]; } } }
        y
    }

    /// GMRES for K x = b, guided (from the right) by the factorised matrix.
    fn gmres(&self, k: &[[f64; 144]], b: &[f64], tol: f64) -> Vec<f64> {
        let be = dot(b, b).sqrt();
        let (mut v, mut z): (Vec<Vec<f64>>, Vec<Vec<f64>>) = (vec![b.iter().map(|x| x / be).collect()], Vec::new());
        let (mut h, mut g, mut rot): (Vec<Vec<f64>>, Vec<f64>, Vec<(f64, f64)>) = (Vec::new(), vec![be], Vec::new());
        for j in 0..KRY {
            let mut p = v[j].clone();
            self.llt.solve(&mut p, 1);
            let mut w = self.times(k, &p);
            z.push(p);
            let mut c = Vec::with_capacity(j + 2);
            for q in &v { let a = dot(&w, q); w.par_iter_mut().zip(q).with_min_len(4096).for_each(|(w, q)| *w -= a * q); c.push(a); }
            let n = dot(&w, &w).sqrt();
            for (i, &(cs, sn)) in rot.iter().enumerate() { let (a, b) = (c[i], c[i + 1]); c[i] = cs * a + sn * b; c[i + 1] = cs * b - sn * a; }
            let r = c[j].hypot(n);
            if r <= 1e-14 * be { z.pop(); break; }
            let (cs, sn) = (c[j] / r, n / r);
            c[j] = r;
            rot.push((cs, sn));
            let t = g[j];
            g[j] = cs * t;
            g.push(-sn * t);
            h.push(c);
            if g[j + 1].abs() <= tol * be || n <= 1e-14 * be { break; }
            v.push(w.iter().map(|x| x / n).collect());
        }
        let m = h.len();
        let mut y = vec![0.0; m];
        for i in (0..m).rev() { y[i] = (g[i] - (i + 1..m).map(|j| h[j][i] * y[j]).sum::<f64>()) / h[i][i]; }
        let mut x = vec![0.0; self.n];
        for (z, y) in z.iter().zip(&y) { for (x, z) in x.iter_mut().zip(z) { *x += y * z; } }
        x
    }

    /// The equilibrium at the factor F, from the displacements u (changed): the relative unbalanced force below tol
    /// within most iterations.
    pub fn balance(&mut self, fac: f64, u: &mut Vec<f64>, tol: f64, most: usize, tick: &mut dyn FnMut(usize) -> Result<(), String>) -> Result<Try, String> {
        let red: Vec<Red> = self.mats.iter().map(|m| m.red(fac)).collect();
        let norm = |s: &Self, r: &[f64]| dot(r, r).sqrt() / s.fnorm;
        let own = red.iter().any(|m| !m.elastic && m.sf - m.sp > 1e-12);      // (ψ < φ)
        let mut ks: Vec<f64> = (0..3 * self.tri.len()).map(|q| red[self.mat[q / 3] as usize].k).collect();
        let mut dk = 0.0;
        let mut polish = 3;
        let mut om = 1.0f64;                                 // (the relaxation of the strengths: smaller when the balance gets worse)
        let mut cap = 1.0f64;                                // (its largest value: smaller when the iterations stall without a slide)
        if own { for _ in 0..3 { (ks, dk) = self.strengths(&red, &ks, u); } }
        let mut r = self.unbalanced(&red, &ks, u);
        let mut res = norm(self, &r);
        let mut be = 0.1f64;                                 // the part of the elastic stiffness
        let (mut mark, mut since) = (res, 0);
        for it in 0..most {
            tick(it)?;
            if res < tol && dk < 5.0 * tol { return Ok(Try { f: fac, ok: true, it, res, umax: umax(u) }); }
            if since >= STALL && own && cap > 0.05 && res < 0.1 && umax(u) < STILL * self.uel {
                (cap, since, mark) = (cap * 0.3, 0, res);
                om = cap;
            }
            if since >= STALL || umax(u) > FAR * self.uel { return Ok(Try { f: fac, ok: false, it, res, umax: umax(u) }); }
            since += 1;
            let d: Vec<Option<[[f64; 3]; 3]>> = (0..3 * self.tri.len()).into_par_iter().with_min_len(256)
                .map(|q| tangent(&red[self.mat[q / 3] as usize], ks[q], self.strain(q / 3, q % 3, u), be)).collect();
            let gd = self.tied(elements(&self.tri, &self.g, |e, p| { let m = &red[self.mat[e] as usize]; match &d[3 * e + p] { Some(d) => guide(m, d, be.max(1e-4)), None => elastic(m) } }), u, be.max(1e-4));
            let v = gather(&gd, &self.at, self.nv);
            if !self.llt.factor(&v)? { be = (be * 10.0).min(1.0); continue; }
            // near the balance (ψ < φ): a Newton step of the true law, taken only when it makes the unbalanced force clearly smaller
            if own && res < 0.1 && it >= polish {
                let agreed = |s: &Self, u: &[f64]| -> Vec<f64> {
                    ks.par_iter().enumerate().with_min_len(256).map(|(q, &k)| agree(&red[s.mat[q / 3] as usize], k, s.strain(q / 3, q % 3, u))).collect()
                };
                let k0 = agreed(self, u);
                let r0 = self.unbalanced(&red, &k0, u);
                let n0 = norm(self, &r0);
                let k = self.tied(elements(&self.tri, &self.g, |e, p| { let m = &red[self.mat[e] as usize]; true_tangent(m, k0[3 * e + p], self.strain(e, p, u), 1e-3).unwrap_or_else(|| elastic(m)) }), u, 1e-3);
                let dx = self.gmres(&k, &r0, 0.01);
                let mut st = 1.0;
                let mut ok = false;
                for _ in 0..4 {
                    let q: Vec<f64> = u.iter().zip(&dx).map(|(a, b)| a + st * b).collect();
                    let kq = agreed(self, &q);
                    let rq = self.unbalanced(&red, &kq, &q);
                    let n = norm(self, &rq);
                    if n < (1.0 - 0.3 * st) * n0.min(2.0 * res) { (*u, ks, r, res, dk, ok) = (q, kq, rq, n, 0.0, true); break; }
                    st *= 0.4;
                }
                if ok { if res < 0.8 * mark { mark = res; since = 0; } continue; }
                polish = it + 5;
            }
            let k = self.tied(elements(&self.tri, &self.g, |e, p| d[3 * e + p].unwrap_or_else(|| elastic(&red[self.mat[e] as usize]))), u, be);
            let mut dx = self.gmres(&k, &r, 0.03);
            if dot(&dx, &r) <= 0.0 { dx.clone_from(&r); self.llt.solve(&mut dx, 1); }
            // the length of the step: the work of the unbalanced forces on dx falls to about zero (the least energy along dx when ψ = φ)
            let w0 = dot(&dx, &r);
            let (mut lo, mut hi, mut st) = (0.0f64, f64::INFINITY, 1.0f64);
            let (mut wl, mut wh) = (w0, 0.0);
            let mut got: Option<(f64, Vec<f64>)> = None;
            for _ in 0..8 {
                let q: Vec<f64> = u.iter().zip(&dx).map(|(a, b)| a + st * b).collect();
                let rq = self.unbalanced(&red, &ks, &q);
                let w = dot(&dx, &rq);
                if !w.is_finite() { hi = st; wh = -w0; st *= 0.1; continue; }
                let done = w.abs() <= 0.5 * w0 || st >= 8.0;
                got = Some((st, rq));
                if done { break; }
                if w > 0.0 { lo = st; wl = w; } else { hi = st; wh = w; }
                st = if hi.is_infinite() { 2.0 * st } else { lo + (hi - lo) * (wl / (wl - wh)).clamp(0.1, 0.9) };
            }
            let Some((st, rq)) = got else { return Ok(Try { f: fac, ok: false, it, res, umax: umax(u) }) };
            for (a, b) in u.iter_mut().zip(&dx) { *a += st * b; }
            r = rq;
            if own {
                let kn;
                (kn, dk) = self.strengths(&red, &ks, u);
                for (a, b) in ks.iter_mut().zip(&kn) { *a += om * (b - *a); }
                r = self.unbalanced(&red, &ks, u);
            }
            be = if st < 0.5 { be * 4.0 } else { be * 0.3 }.clamp(if own { 0.01 } else { 1e-4 }, 1.0);
            let old = res;
            res = norm(self, &r);
            om = if res > old { (om * 0.6).max(0.1 * cap) } else { (om * 1.1).min(cap) };
            if res.max(0.2 * dk) < 0.8 * mark { mark = res.max(0.2 * dk); since = 0; }
        }
        Ok(Try { f: fac, ok: false, it: most, res, umax: umax(u) })
    }

    /// The factor of safety: (F with an equilibrium, its displacements, F without one, its displacements, the course). None as the
    /// lower one – no equilibrium down to lo; as the upper one – an equilibrium up to hi.
    #[allow(clippy::type_complexity)]
    pub fn search(&mut self, lo: f64, hi: f64, acc: f64, tol: f64, most: usize, tick: &mut dyn FnMut(f64, f64, usize) -> Result<(), String>)
                  -> Result<(Option<(f64, Vec<f64>)>, Option<(f64, Vec<f64>)>, Vec<Try>), String> {
        let mut u0 = self.f.clone();
        self.llt.solve(&mut u0, 1);
        let (mut a, mut b): (Option<(f64, Vec<f64>)>, Option<(f64, Vec<f64>)>) = (None, None);
        let mut log = Vec::new();
        let mut f = 1.0f64.clamp(lo, hi);
        loop {
            let mut u = a.as_ref().map(|x| x.1.clone()).unwrap_or_else(|| u0.clone());
            let (la, lb) = (a.as_ref().map_or(0.0, |x| x.0), b.as_ref().map_or(0.0, |x| x.0));
            let t = self.balance(f, &mut u, tol, most, &mut |i| tick(la, lb, i))?;
            let ok = t.ok;
            log.push(t);
            if ok { a = Some((f, u)); } else { b = Some((f, u)); }
            f = match (&a, &b) {
                (Some(x), Some(y)) => { if y.0 - x.0 <= acc * x.0 { break; } 0.5 * (x.0 + y.0) }
                (Some(x), None) => { if x.0 >= hi { break; } (x.0 * 1.3).min(hi) }
                (None, Some(y)) => { if y.0 <= lo { break; } (y.0 / 1.3).max(lo) }
                _ => break,
            };
        }
        Ok((a, b, log))
    }

    /// The displacements of the nodes.
    pub fn full(&self, u: &[f64]) -> Vec<[f64; 2]> {
        self.fi.chunks(2).map(|f| std::array::from_fn(|c| if f[c] == u32::MAX { 0.0 } else { u[f[c] as usize] })).collect()
    }
    /// The largest shear strain γ of the displacements at the points of integration.
    pub fn shear(&self, u: &[f64]) -> Vec<[f64; 3]> {
        (0..self.tri.len()).into_par_iter().map(|e| std::array::from_fn(|p| { let s = self.strain(e, p, u); ((s[0] - s[1]).powi(2) + s[2] * s[2]).sqrt() })).collect()
    }
    /// The stresses σx, σy, τ, σz (tension positive) at the points of integration and 1 where the soil yields.
    pub fn state(&self, fac: f64, u: &[f64]) -> Vec<[[f64; 5]; 3]> {
        let red: Vec<Red> = self.mats.iter().map(|m| m.red(fac)).collect();
        (0..self.tri.len()).into_par_iter().map(|e| std::array::from_fn(|p| {
            let (m, x) = (&red[self.mat[e] as usize], self.strain(e, p, u));
            let mut k = m.k;
            for _ in 0..20 { k = m.at(stress(m, k, x).2); }
            let (s, y, _) = stress(m, k, x);
            [s[0], s[1], s[2], s[3], y as u8 as f64]
        })).collect()
    }
}

fn umax(u: &[f64]) -> f64 { u.iter().fold(0.0, |a, b| f64::max(a, b.abs())) }
