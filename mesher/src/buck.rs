//! Linear buckling: (K + α·K_G) φ = 0. The largest μ = 1/α of −K_G φ = μ K φ by the block Lanczos method in the inner
//! product of K (full orthogonalisation, thick restarts); the factorisation of K comes from the linear solution. The natural
//! vibrations – the same solver with the mass matrix.

use crate::elem::*;
use crate::fem::*;
use crate::prof::stage;
use faer::{Mat, Side};
use rayon::prelude::*;

const BLOCK: usize = 4;
const TOL: f64 = 1e-8;

/// The values of the geometric stiffness: n – the axial forces of the bars (+ tension), s – nx ny nxy of the shells, sig
/// – the stresses of the solids (60 each).
pub fn geometric(m: &Fem, n: &[f64], s: &[[f64; 3]], sig: &[f64]) -> Vec<f64> {
    let _s = stage("buckling: geometric stiffness");
    let mut v = vec![0.0; m.pat.idx.len()];
    m.add_bars(&mut v, |b| (n[b].abs() >= 1e-12).then(|| { let k = m.bars[b].kg(n[b]); match &m.hc[b] { Some(c) => congr(&k, c), None => k } }));
    let g: Vec<Sq<4>> = m.sg.par_iter().zip(s).map(|(g, s)| g.kg(*s)).collect();
    m.pat.scatter(&mut v, g.len(), 3, |e| shell_nodes(&m.sn[e]), |e, a, b, r, c| if r == c { g[e][a][b] } else { 0.0 });
    let g: Vec<Sq<10>> = (0..m.tn.len()).into_par_iter().map(|e| tet_kg(&m.tet_x(e), &sig[60 * e..60 * e + 60])).collect();
    m.pat.scatter(&mut v, g.len(), 3, |e| &m.tn[e][..], |e, a, b, r, c| if r == c { g[e][a][b] } else { 0.0 });
    v
}

/// −M: the consistent mass matrix (K φ = ω² M φ is the same problem with K_G = −M: μ = 1/ω²); b – the mass of 1 m of the
/// bars, s – of 1 m² of the shells, t – of 1 m³ of the solids, p – the masses at the nodes.
pub fn minus_mass(m: &Fem, b: &[f64], s: &[f64], t: &[f64], p: &[f64]) -> Vec<f64> {
    let _s = stage("modes: mass matrix");
    let mut v = vec![0.0; m.pat.idx.len()];
    m.add_bars(&mut v, |i| (b[i] > 0.0).then(|| { let k = m.bars[i].mass(-b[i]); match &m.hc[i] { Some(c) => congr(&k, c), None => k } }));
    let g: Vec<Sq<4>> = m.sg.par_iter().zip(s).map(|(g, s)| g.mass(-s)).collect();
    m.pat.scatter(&mut v, g.len(), 3, |e| shell_nodes(&m.sn[e]), |e, a, b, r, c| if r == c { g[e][a][b] } else { 0.0 });
    let g: Vec<Sq<10>> = (0..m.tn.len()).into_par_iter().map(|e| tet_mass(&m.tet_x(e), -t[e])).collect();
    m.pat.scatter(&mut v, g.len(), 3, |e| &m.tn[e][..], |e, a, b, r, c| if r == c { g[e][a][b] } else { 0.0 });
    for (k, &d) in m.pat.free.iter().enumerate() { if d % 6 < 3 { v[m.pat.ptr[k]] -= p[d as usize / 6]; } }      // (the diagonal comes first)
    v
}

fn dot(a: &[f64], b: &[f64]) -> f64 { a.iter().zip(b).map(|(x, y)| x * y).sum() }
fn axpy(y: &mut [f64], a: f64, x: &[f64]) { for (y, x) in y.iter_mut().zip(x) { *y += a * x; } }

/// A vector and its product with K.
struct Pair { v: Vec<f64>, k: Vec<f64> }
impl Pair {
    /// Takes away the part along the basis (K-orthogonality), twice; the coefficients are added to h.
    fn orth(&mut self, q: &[Pair], h: &mut [f64]) {
        for _ in 0..2 {
            let c: Vec<f64> = q.par_iter().map(|b| dot(&b.v, &self.k)).collect();
            rayon::join(|| for (b, c) in q.iter().zip(&c) { axpy(&mut self.v, -c, &b.v); },
                        || for (b, c) in q.iter().zip(&c) { axpy(&mut self.k, -c, &b.k); });
            for (h, c) in h.iter_mut().zip(&c) { *h += c; }
        }
    }
}

/// The at most nev largest positive μ with the global displacements φ; kg – the values of K_G.
pub fn modes(m: &Fem, kg: &[f64], nev: usize) -> Vec<(f64, Vec<f64>)> {
    let p = &m.pat;
    let n = p.n;
    let live: Vec<usize> = (0..n).filter(|&k| !m.dead[k]).collect();
    if live.is_empty() || nev == 0 { return Vec::new(); }
    let bl = BLOCK.min(live.len());
    let nev = nev.min(live.len());
    let mmax = (8 * nev).max(100);
    let hold = |x: &mut [f64]| for c in x.chunks_mut(n) { for k in 0..n { if m.dead[k] { c[k] = 0.0; } } };
    let inv = |k: Vec<f64>| -> Vec<Pair> {
        let _s = stage("buckling: solutions");
        let mut v = k.clone();
        m.llt.as_ref().unwrap().solve(&mut v, k.len() / n);
        hold(&mut v);
        v.chunks(n).zip(k.chunks(n)).map(|(v, k)| Pair { v: v.to_vec(), k: k.to_vec() }).collect()
    };
    // new vectors made orthonormal to the basis and each other; h[j] – the coefficients along the basis, r[j] – along the new ones
    let extend = |q: &[Pair], w: Vec<Pair>| -> (Vec<Pair>, Vec<Vec<f64>>, Vec<Vec<f64>>) {
        let _s = stage("buckling: orthogonalisation");
        let (mut new, mut hs, mut rs): (Vec<Pair>, _, _) = (Vec::new(), Vec::new(), Vec::new());
        for mut x in w {
            let size = dot(&x.v, &x.k).max(0.0).sqrt();
            let (mut h, mut r) = (vec![0.0; q.len()], vec![0.0; new.len()]);
            x.orth(q, &mut h);
            x.orth(&new, &mut r);
            let l = dot(&x.v, &x.k).max(0.0).sqrt();
            if l > 1e-13 * size && l > 0.0 {
                for a in x.v.iter_mut().chain(x.k.iter_mut()) { *a /= l; }
                r.push(l);
                new.push(x);
            }
            hs.push(h);
            rs.push(r);
        }
        (new, hs, rs)
    };
    let mut seed = 0x9E37_79B9_7F4A_7C15u64;
    let mut x0 = vec![0.0; n * bl];
    for x in x0.iter_mut() { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; *x = (seed >> 11) as f64 / (1u64 << 53) as f64 - 0.5; }
    hold(&mut x0);
    let (mut cur, _, _) = extend(&[], inv(x0));
    let mut q: Vec<Pair> = Vec::new();
    let mut h: Vec<Vec<f64>> = Vec::new();                        // the projection (full symmetric)
    let mut total = 0;
    loop {
        // the basis grows by the block cur
        let m0 = q.len();
        total += cur.len();
        let x: Vec<f64> = cur.iter().flat_map(|c| c.v.iter().copied()).collect();
        let _t = stage("buckling: products");
        let mut w = p.mul(kg, &x, cur.len());
        for a in w.iter_mut() { *a = -*a; }
        hold(&mut w);
        drop(_t);
        q.append(&mut cur);
        let mm = q.len();
        for r in h.iter_mut() { r.resize(mm, 0.0); }
        h.resize(mm, vec![0.0; mm]);
        let (new, hs, rs) = extend(&q, inv(w));
        for (j, c) in hs.iter().enumerate() { for i in 0..mm { h[i][m0 + j] = c[i]; if i < m0 { h[m0 + j][i] = c[i]; } } }
        let _s = stage("buckling: projection");
        let e = match Mat::from_fn(mm, mm, |i, j| 0.5 * (h[i][j] + h[j][i])).self_adjoint_eigen(Side::Lower) { Ok(e) => e, Err(_) => return Vec::new() };
        let th: Vec<f64> = (0..mm).rev().map(|i| e.S().column_vector()[i]).collect();       // descending
        let vec = |i: usize, j: usize| e.U()[(i, mm - 1 - j)];
        let res = |j: usize| -> f64 {
            (0..new.len()).map(|a| (0..rs.len()).map(|c| rs[c].get(a).copied().unwrap_or(0.0) * vec(m0 + c, j)).sum::<f64>().powi(2)).sum::<f64>().sqrt()
        };
        let top = th[0].abs().max(th[mm - 1].abs());
        let k = nev.min(mm);
        let done = new.is_empty() || total >= 4000.min(20 * live.len())
            || mm >= nev && (0..k).all(|j| res(j) <= if th[j] > 0.0 { TOL * th[j] } else { 1e-6 * top });
        let comb = |j: usize, full: bool| {
            let (mut v, mut kv) = (vec![0.0; n], vec![0.0; if full { n } else { 0 }]);
            for i in 0..mm { let s = vec(i, j); axpy(&mut v, s, &q[i].v); if full { axpy(&mut kv, s, &q[i].k); } }
            Pair { v, k: kv }
        };
        if done {
            return (0..k).filter(|&j| th[j] > 1e-12 && res(j) <= 1e-4 * th[j]).map(|j| {
                let x = comb(j, false).v;
                let mut u = vec![0.0; 6 * m.x.len()];
                for (a, &d) in x.iter().zip(&p.free) { u[d as usize] = *a; }
                (th[j], u)
            }).collect();
        }
        if mm + BLOCK > mmax {                                    // restart with the best half of the basis
            let keep = (mmax / 2).max(2 * nev).min(mm - 1);
            let nq: Vec<Pair> = (0..keep).into_par_iter().map(|j| comb(j, true)).collect();
            q = nq;
            h = (0..keep).map(|i| { let mut r = vec![0.0; keep]; r[i] = th[i]; r }).collect();
        }
        cur = new;
    }
}
