//! The finite element model in Rust: the sparse pattern of the free degrees of freedom, the parallel assembly of the
//! stiffness matrix, the solution, the reactions and the forces of the elements. The Python side (kayenn_fem.py) keeps
//! the description of the model and the meaning of the results. Numbers go in and out as bytes (numpy arrays).

use crate::chol::Llt;
use crate::elem::*;
use crate::geom::V3;
use crate::order::Graph;
use crate::prof::stage;
use rayon::prelude::*;
use std::sync::Arc;

pub const NONE: u32 = u32::MAX;
const NR: u8 = 255;
pub const MECH: &str = "mechanizm";
/// the elements below which the assembly works on one thread
const FEW: usize = 200;

/// The lower triangle of the matrix of the free DOF (compressed columns). The neighbours i > j of every node j
/// (adj, sorted) – coupled in all 6 DOF (f6: bars, shells) or in the translations only (solids, axial bars).
#[derive(Default)]
pub struct Pat {
    pub n: usize,
    pub fi: Vec<u32>,
    pub free: Vec<u32>,
    rank: Vec<u8>,
    nf: Vec<u8>,
    ap: Vec<usize>,
    adj: Vec<u32>,
    f6: Vec<bool>,
    off3: Vec<u32>,
    off6: Vec<u32>,
    pub ptr: Vec<usize>,
    pub idx: Vec<usize>,
    /// the nodes divided into ranges of similar numbers of entries (the parallel assembly)
    cuts: Vec<usize>,
    /// the range of every node
    part: Vec<u32>,
}

impl Pat {
    /// e3 / e6 – the node lists of the elements coupling the translations / all DOF; act – DOF with a stiffness, free.
    fn new(nn: usize, act: &[bool], e3: &[&[u32]], e6: &[&[u32]]) -> Pat {
        // node → elements
        let csr = |el: &[&[u32]]| {
            let mut p = vec![0usize; nn + 1];
            for e in el { for &a in *e { p[a as usize + 1] += 1; } }
            for i in 0..nn { p[i + 1] += p[i]; }
            let mut q = p.clone();
            let mut v = vec![0u32; p[nn]];
            for (k, e) in el.iter().enumerate() { for &a in *e { v[q[a as usize]] = k as u32; q[a as usize] += 1; } }
            (p, v)
        };
        let (p3, v3) = csr(e3);
        let (p6, v6) = csr(e6);
        let parts: Vec<(Vec<usize>, Vec<u64>)> = (0..nn.div_ceil(1024)).into_par_iter().map(|c| {
            let (mut cnt, mut out, mut t) = (Vec::new(), Vec::new(), Vec::new());
            for j in c * 1024..((c + 1) * 1024).min(nn) {
                t.clear();
                for (p, v, el, f) in [(&p6, &v6, e6, 0u64), (&p3, &v3, e3, 1)] {
                    for &k in &v[p[j]..p[j + 1]] { for &i in el[k as usize] { if i as usize > j { t.push((i as u64) << 1 | f); } } }
                }
                t.sort_unstable();
                t.dedup_by_key(|x| *x >> 1);                 // (the stronger coupling comes first)
                cnt.push(t.len());
                out.extend_from_slice(&t);
            }
            (cnt, out)
        }).collect();
        let mut s = Pat { rank: vec![NR; 6 * nn], nf: vec![0; nn], fi: vec![NONE; 6 * nn], ..Default::default() };
        let mut nf3 = vec![0u8; nn];
        for d in 0..6 * nn {
            if act[d] {
                let j = d / 6;
                s.rank[d] = s.nf[j];
                s.nf[j] += 1;
                if d % 6 < 3 { nf3[j] += 1; }
                s.fi[d] = s.free.len() as u32;
                s.free.push(d as u32);
            }
        }
        s.n = s.free.len();
        s.ap.push(0);
        for (cnt, v) in &parts {
            for &c in cnt { s.ap.push(s.ap[s.ap.len() - 1] + c); }
            for &x in v { s.adj.push((x >> 1) as u32); s.f6.push(x & 1 == 0); }
        }
        s.ptr.push(0);
        for j in 0..nn {
            let (mut a, mut b) = (0u32, 0u32);
            for e in s.ap[j]..s.ap[j + 1] {
                s.off3.push(a);
                s.off6.push(b);
                let i = s.adj[e] as usize;
                if s.f6[e] { a += s.nf[i] as u32; b += s.nf[i] as u32; } else { a += nf3[i] as u32; }
            }
            for c in 0..6 {
                let r = s.rank[6 * j + c];
                if r != NR { s.ptr.push(s.ptr[s.ptr.len() - 1] + (s.nf[j] - r) as usize + if c < 3 { a } else { b } as usize); }
            }
        }
        let nnz = s.ptr[s.n];
        let parts = 4 * rayon::current_num_threads();
        s.cuts.push(0);
        let mut first = 0;                                   // the first free column of the node
        for j in 0..nn {
            if s.ptr[first] * parts >= nnz * s.cuts.len() && j > s.cuts[s.cuts.len() - 1] && s.cuts.len() < parts { s.cuts.push(j); }
            first += s.nf[j] as usize;
        }
        s.cuts.push(nn);
        s.part = vec![0; nn];
        for (k, w) in s.cuts.windows(2).enumerate() { s.part[w[0]..w[1]].fill(k as u32); }
        let mut idx = vec![0usize; nnz];
        s.split(&mut idx).into_par_iter().for_each(|(lo, hi, _, v)| {
            let mut k = 0;
            for j in lo..hi { for c in 0..6 {
                if s.rank[6 * j + c] == NR { continue; }
                for r in c..6 { if s.rank[6 * j + r] != NR { v[k] = s.fi[6 * j + r] as usize; k += 1; } }
                for e in s.ap[j]..s.ap[j + 1] {
                    if c >= 3 && !s.f6[e] { continue; }
                    let i = s.adj[e] as usize;
                    for r in 0..if s.f6[e] { 6 } else { 3 } { if s.rank[6 * i + r] != NR { v[k] = s.fi[6 * i + r] as usize; k += 1; } }
                }
            } }
        });
        s.idx = idx;
        s
    }

    /// The graph of the matrix for the order of elimination: a vertex – the free translations or the free rotations of a
    /// node (together when they have the same neighbours); and the vertex of every unknown.
    pub fn graph(&self, x: &[V3]) -> (Graph, Vec<u32>) {
        let nn = self.nf.len();
        let mut both = vec![true; nn];                       // no neighbour is coupled by the translations only
        for j in 0..nn { for e in self.ap[j]..self.ap[j + 1] { if !self.f6[e] { both[j] = false; both[self.adj[e] as usize] = false; } } }
        let (mut tv, mut rv) = (vec![NONE; nn], vec![NONE; nn]);
        let mut g = Graph { ptr: vec![0], adj: Vec::new(), w: Vec::new(), x: Vec::new() };
        let mut group = vec![0u32; self.n];
        for (k, &d) in self.free.iter().enumerate() {
            let (j, c) = (d as usize / 6, d as usize % 6);
            let t = if c < 3 || both[j] { &mut tv[j] } else { &mut rv[j] };
            if *t == NONE { *t = g.w.len() as u32; g.w.push(0); g.x.push(x[j]); }
            g.w[*t as usize] += 1;
            group[k] = *t;
        }
        let mut pairs: Vec<(u32, u32)> = Vec::new();
        let mut add = |a: u32, b: u32| if a != NONE && b != NONE { pairs.push((a, b)); };
        for j in 0..nn {
            add(tv[j], rv[j]);
            for e in self.ap[j]..self.ap[j + 1] {
                let i = self.adj[e] as usize;
                add(tv[i], tv[j]);
                if self.f6[e] { add(tv[i], rv[j]); add(rv[i], tv[j]); add(rv[i], rv[j]); }
            }
        }
        let m = g.w.len();
        let mut p = vec![0usize; m + 1];
        for &(a, b) in &pairs { p[a as usize + 1] += 1; p[b as usize + 1] += 1; }
        for i in 0..m { p[i + 1] += p[i]; }
        let mut q = p.clone();
        g.adj = vec![0; 2 * pairs.len()];
        for &(a, b) in &pairs { for (a, b) in [(a, b), (b, a)] { g.adj[q[a as usize]] = b; q[a as usize] += 1; } }
        g.ptr = p;
        (g, group)
    }

    /// The first value of the node's columns.
    fn start(&self, j: usize) -> usize {
        for d in 6 * j..self.fi.len() { if self.fi[d] != NONE { return self.ptr[self.fi[d] as usize]; } }
        self.ptr[self.n]
    }

    /// The values divided between the ranges of nodes: (from, to, the offset of the part, the part).
    fn split<'a, T>(&self, mut v: &'a mut [T]) -> Vec<(usize, usize, usize, &'a mut [T])> {
        let mut out = Vec::new();
        let mut o = 0;
        for w in self.cuts.windows(2) {
            let e = self.start(w[1]);
            let (a, b) = v.split_at_mut(e - o);
            out.push((w[0], w[1], o, a));
            v = b;
            o = e;
        }
        out
    }

    /// Adds the block k(r, c) of the node i (rows, DOF 0..m) and the node j ≤ i (columns) to the part of the values
    /// beginning at o.
    #[inline]
    fn add(&self, v: &mut [f64], o: usize, i: usize, j: usize, m: usize, k: impl Fn(usize, usize) -> f64) {
        if i == j {
            for c in 0..m {
                let rc = self.rank[6 * j + c];
                if rc == NR { continue; }
                let p = self.ptr[self.fi[6 * j + c] as usize] - o;
                for r in c..m { let rr = self.rank[6 * j + r]; if rr != NR { v[p + (rr - rc) as usize] += k(r, c); } }
            }
            return;
        }
        let e = self.ap[j] + self.adj[self.ap[j]..self.ap[j + 1]].partition_point(|&x| (x as usize) < i);
        let m = if self.f6[e] { m } else { 3 };              // (an axial bar – zero blocks of the rotations)
        for c in 0..m {
            let rc = self.rank[6 * j + c];
            if rc == NR { continue; }
            let p = self.ptr[self.fi[6 * j + c] as usize] - o + (self.nf[j] - rc) as usize
                + if c < 3 { self.off3[e] } else { self.off6[e] } as usize;
            for r in 0..m { let rr = self.rank[6 * i + r]; if rr != NR { v[p + rr as usize] += k(r, c); } }
        }
    }

    /// Adds symmetric element matrices: the element e has the nodes nodes(e) and the blocks blk(e, a, b, r, c) (m DOF
    /// per node) for a ≥ b. Every range of columns is filled by one thread in the order of the elements – the result
    /// does not depend on the number of threads.
    pub fn scatter<'b>(&self, v: &mut [f64], ne: usize, m: usize, nodes: impl Fn(usize) -> &'b [u32] + Sync,
                       f: impl Fn(usize, usize, usize, usize, usize) -> f64 + Sync) {
        // the elements of every range – those with a node in it
        let mut of: Vec<Vec<u32>> = vec![Vec::new(); self.cuts.len() - 1];
        for e in 0..ne { for &i in nodes(e) {
            let p = &mut of[self.part[i as usize] as usize];
            if p.last() != Some(&(e as u32)) { p.push(e as u32); }
        } }
        let one = |((lo, hi, o, v), el): ((usize, usize, usize, &mut [f64]), Vec<u32>)| {
            for e in el {
                let e = e as usize;
                let nd = nodes(e);
                for a in 0..nd.len() { for b in 0..=a {
                    let (i, j) = (nd[a] as usize, nd[b] as usize);
                    let lowest = i.min(j);
                    if lowest < lo || lowest >= hi { continue; }
                    if i >= j { self.add(v, o, i, j, m, |r, c| f(e, a, b, r, c)); } else { self.add(v, o, j, i, m, |r, c| f(e, a, b, c, r)); }
                } }
            }
        };
        let work = self.split(v).into_iter().zip(of).filter(|w| !w.1.is_empty());
        if ne < FEW { work.for_each(one); } else { work.collect::<Vec<_>>().into_par_iter().for_each(one); }
    }

    /// y = A x for the symmetric matrix of the values a (k vectors, column after column)
    pub fn mul(&self, a: &[f64], x: &[f64], k: usize) -> Vec<f64> {
        let n = self.n;
        let mut y = vec![0.0; n * k];
        y.par_chunks_mut(n.max(1)).zip(x.par_chunks(n.max(1))).for_each(|(y, x)| {
            for j in 0..n {
                let (s, e) = (self.ptr[j], self.ptr[j + 1]);
                let xj = x[j];
                let mut t = a[s] * xj;
                for q in s + 1..e { let i = self.idx[q]; y[i] += a[q] * xj; t += a[q] * x[i]; }
                y[j] += t;
            }
        });
        y
    }
}

/// A piece of a contact: the quadratic triangle of one part (nodes 0–5: corners, then the middles of 01, 12, 20) and the same one of the other part
/// (6–11) at the same place; the axes – the normal from the first part to the second one, two tangents; the stiffness along the normal
/// and across it [kPa/m], the area. Fem holds it as an elastic layer (both directions); the law – sim.rs.
#[derive(Clone)]
pub struct Touch { pub n: [u32; 12], pub q: Sq<3>, pub kn: f64, pub kt: f64, pub a: f64 }
pub const TQ: usize = 6;
/// The points of a triangle exact to the degree 4: the functions of the six nodes, the weights (their sum 1).
pub fn touch_points() -> [([f64; 6], f64); TQ] {
    let (a, wa, b, wb) = (0.445_948_490_915_965, 0.223_381_589_678_011, 0.091_576_213_509_771, 0.109_951_743_655_322);
    std::array::from_fn(|i| {
        let (c, w) = if i < 3 { (a, wa) } else { (b, wb) };
        let mut l = [c; 3];
        l[i % 3] = 1.0 - 2.0 * c;
        ([l[0] * (2.0 * l[0] - 1.0), l[1] * (2.0 * l[1] - 1.0), l[2] * (2.0 * l[2] - 1.0), 4.0 * l[0] * l[1], 4.0 * l[1] * l[2], 4.0 * l[2] * l[0]], w)
    })
}
impl Touch {
    /// The displacement of the second part less that of the first one, in the axes, at the point with the functions f.
    pub fn jump(&self, u: &[f64], f: &[f64; 6]) -> V3 {
        let mut d = [0.0; 3];
        for i in 0..6 { for c in 0..3 { d[c] += f[i] * (u[6 * self.n[i + 6] as usize + c] - u[6 * self.n[i] as usize + c]); } }
        std::array::from_fn(|r| (0..3).map(|c| self.q[r][c] * d[c]).sum())
    }
    /// v += the forces of the stresses t (in the axes) at the point: on the second part, against – on the first one.
    pub fn put(&self, v: &mut [f64], f: &[f64; 6], w: f64, t: &V3) {
        let g: V3 = std::array::from_fn(|c| w * self.a * (0..3).map(|r| self.q[r][c] * t[r]).sum::<f64>());
        for i in 0..6 { for c in 0..3 { v[6 * self.n[i + 6] as usize + c] += f[i] * g[c]; v[6 * self.n[i] as usize + c] -= f[i] * g[c]; } }
    }
    /// The matrix of the layer with the stiffness d(point) in the axes.
    pub fn k(&self, d: impl Fn(usize) -> Sq<3>) -> Box<[Sq<3>; 36]> {
        let mut o = Box::new([[[0.0; 3]; 3]; 36]);
        for (p, (f, w)) in touch_points().iter().enumerate() {
            let d = d(p);
            let mut g = [[0.0; 3]; 3];
            for r in 0..3 { for c in 0..3 { for i in 0..3 { for j in 0..3 { g[r][c] += w * self.a * self.q[i][r] * d[i][j] * self.q[j][c]; } } } }
            // (a node common to both parts – the end of the contact – does not move apart)
            let f: [f64; 6] = std::array::from_fn(|i| if self.n[i] == self.n[i + 6] { 0.0 } else { f[i] });
            for i in 0..6 { for j in 0..6 { for r in 0..3 { for c in 0..3 { o[6 * i + j][r][c] += f[i] * f[j] * g[r][c]; } } } }
        }
        o
    }
}
/// v += the matrices of the contacts (numbers in ts, blocks of Touch::k).
pub fn add_touch(pat: &Pat, v: &mut [f64], ts: &[&Touch], ke: &[Box<[Sq<3>; 36]>]) {
    pat.scatter(v, ts.len(), 3, |e| &ts[e].n[..], |e, a, b, r, c| { let x = ke[e][6 * (a % 6) + b % 6][r][c]; if (a < 6) == (b < 6) { x } else { -x } });
}

/// The model: nodes, bars (nodes, data, local stiffness, transformation), shells (nodes, data, axes), solids (nodes, Lamé
/// constants), the held DOF, springs, the pattern and the factorisation of the matrix.
#[derive(Clone)]
pub struct Fem {
    pub x: Vec<V3>,
    pub bn: Vec<[u32; 2]>,
    pub bars: Vec<Bar>,
    pub kl: Vec<Sq<12>>,
    pub t: Vec<Sq<12>>,
    /// bars with hinges: the displacements of the ends = hc · those of the nodes (local)
    pub hc: Vec<Option<Box<Sq<12>>>>,
    /// joints of two nodes at one place: the stiffness between them (global)
    pub jn: Vec<[u32; 2]>,
    pub jk: Vec<Sq<6>>,
    pub touch: Vec<Touch>,
    pub sn: Vec<[u32; 4]>,
    pub sp: Vec<ShellP>,
    pub sg: Vec<ShellG>,
    pub tn: Vec<[u32; 10]>,
    pub tm: Vec<(f64, f64)>,
    pub fix: Vec<bool>,
    pub spring: Vec<f64>,
    pub pat: Arc<Pat>,
    pub llt: Option<Llt>,
    /// free DOF of the pattern with no stiffness now (a node of a broken bar): held
    pub dead: Vec<bool>,
    /// free DOF of the pattern held by a support now (stages of construction; empty – none)
    pub held: Vec<bool>,
    pub ready: bool,
}

/// The free strains of the elements (Fem::warm).
#[derive(Clone, Default)]
pub struct Warm { pub b: Vec<[f64; 12]>, pub s: Vec<[f64; 24]>, pub t: Vec<[f64; 10]> }

pub fn shell_nodes(n: &[u32; 4]) -> &[u32] { if n[3] == NONE { &n[..3] } else { &n[..] } }

/// The eigenvalues and eigenvectors (columns) of a symmetric 6 × 6 matrix (cyclic Jacobi).
pub fn jacobi6(mut a: [[f64; 6]; 6]) -> ([f64; 6], [[f64; 6]; 6]) {
    let mut v = [[0.0; 6]; 6];
    for (i, r) in v.iter_mut().enumerate() { r[i] = 1.0; }
    for _ in 0..100 {
        let off: f64 = (0..6).flat_map(|i| (0..6).filter(move |&j| j != i).map(move |j| (i, j))).map(|(i, j)| a[i][j] * a[i][j]).sum();
        let tot: f64 = (0..6).map(|i| a[i][i] * a[i][i]).sum::<f64>() + off;
        if off <= 1e-30 * tot.max(1e-300) { break; }
        for p in 0..6 { for q in p + 1..6 {
            if a[p][q].abs() < 1e-300 { continue; }
            let th = (a[q][q] - a[p][p]) / (2.0 * a[p][q]);
            let t = th.signum() / (th.abs() + (th * th + 1.0).sqrt());
            let t = if th == 0.0 { 1.0 } else { t };
            let c = 1.0 / (t * t + 1.0).sqrt();
            let s = t * c;
            for k in 0..6 {
                let (akp, akq) = (a[k][p], a[k][q]);
                a[k][p] = c * akp - s * akq;
                a[k][q] = s * akp + c * akq;
            }
            for k in 0..6 {
                let (apk, aqk) = (a[p][k], a[q][k]);
                a[p][k] = c * apk - s * aqk;
                a[q][k] = s * apk + c * aqk;
            }
            for k in 0..6 {
                let (vkp, vkq) = (v[k][p], v[k][q]);
                v[k][p] = c * vkp - s * vkq;
                v[k][q] = s * vkp + c * vkq;
            }
        } }
    }
    (std::array::from_fn(|i| a[i][i]), v)
}

impl Fem {
    #[allow(clippy::too_many_arguments)]
    pub fn new(x: Vec<V3>, bn: Vec<[u32; 2]>, bars: Vec<Bar>, sn: Vec<[u32; 4]>, sp: Vec<ShellP>, tn: Vec<[u32; 10]>,
               tm: Vec<(f64, f64)>, fix: Vec<bool>, spring: Vec<f64>, rel: Vec<[f64; 12]>, jn: Vec<[u32; 2]>, jk: Vec<Sq<6>>, touch: Vec<Touch>) -> Result<Fem, String> {
        let nn = x.len();
        if bn.len() != bars.len() || sn.len() != sp.len() || tn.len() != tm.len() || fix.len() != 6 * nn || spring.len() != 6 * nn
            || !(rel.is_empty() || rel.len() == bars.len()) || jn.len() != jk.len()
            || bn.iter().flatten().chain(jn.iter().flatten()).chain(tn.iter().flatten()).chain(touch.iter().flat_map(|t| &t.n)).any(|&i| i as usize >= nn)
            || sn.iter().any(|n| shell_nodes(n).iter().any(|&i| i as usize >= nn)) {
            return Err("błędny opis modelu".into());
        }
        let _s = stage("fem: model");
        let (mut kl, t): (Vec<Sq<12>>, Vec<Sq<12>>) = bars.par_iter().map(|b| (b.k(), b.t())).unzip();
        let mut hc = vec![None; bars.len()];
        for (b, r) in rel.iter().enumerate() {
            if !bars[b].axial && r.iter().any(|&v| v >= 0.0) { hc[b] = Some(Box::new(hinges(&mut kl[b], r))); }
        }
        let sg: Vec<ShellG> = sn.par_iter().map(|n| {
            let p: Vec<V3> = shell_nodes(n).iter().map(|&i| x[i as usize]).collect();
            ShellG::new(&p)
        }).collect();
        // an axial bar without an offset couples the translations only
        let (mut e3, mut e6): (Vec<&[u32]>, Vec<&[u32]>) = (tn.iter().map(|n| &n[..]).collect(), Vec::new());
        for (b, n) in bars.iter().zip(&bn) { if b.axial && b.off == [0.0; 3] { e3.push(n) } else { e6.push(n) } }
        for (n, k) in jn.iter().zip(&jk) { if k[3..].iter().flatten().all(|&v| v == 0.0) { e3.push(n) } else { e6.push(n) } }
        for t in &touch { e3.push(&t.n); }
        for n in &sn { e6.push(shell_nodes(n)); }
        let mut act: Vec<bool> = spring.iter().map(|&k| k != 0.0).collect();
        for (el, m) in [(&e3, 3), (&e6, 6)] { for e in el { for &i in *e { for c in 0..m { act[6 * i as usize + c] = true; } } } }
        for d in 0..6 * nn { act[d] &= !fix[d]; }
        let pat = Arc::new(Pat::new(nn, &act, &e3, &e6));
        let dead = vec![false; pat.n];
        Ok(Fem { x, bn, bars, kl, t, hc, jn, jk, touch, sn, sp, sg, tn, tm, fix, spring, pat, llt: None, dead, held: Vec::new(), ready: false })
    }

    pub fn tet_x(&self, e: usize) -> [V3; 10] { self.tn[e].map(|i| self.x[i as usize]) }
    pub fn tet_u(&self, e: usize, u: &[f64]) -> [V3; 10] {
        self.tn[e].map(|i| { let d = 6 * i as usize; [u[d], u[d + 1], u[d + 2]] })
    }
    pub fn shell_u(&self, e: usize, u: &[f64]) -> [f64; 24] {
        let mut o = [0.0; 24];
        for (a, &i) in shell_nodes(&self.sn[e]).iter().enumerate() { o[6 * a..6 * a + 6].copy_from_slice(&u[6 * i as usize..6 * i as usize + 6]); }
        o
    }
    /// The local displacements of the axis of a bar.
    pub fn bar_u(&self, b: usize, u: &[f64]) -> [f64; 12] {
        let mut o = [0.0; 12];
        for (a, &i) in self.bn[b].iter().enumerate() { o[6 * a..6 * a + 6].copy_from_slice(&u[6 * i as usize..6 * i as usize + 6]); }
        mul(&self.t[b], &o)
    }
    /// v += f · Tᵀ (local end forces) of a bar
    pub fn bar_add(&self, v: &mut [f64], b: usize, f: &[f64; 12], s: f64) {
        let g = tmul(&self.t[b], f);
        for (a, &i) in self.bn[b].iter().enumerate() { for c in 0..6 { v[6 * i as usize + c] += s * g[6 * a + c]; } }
    }

    /// The values of the stiffness matrix of the shells, solids and springs (the linear part without the bars).
    pub fn values(&self) -> Vec<f64> { self.values_with(|_| None) }
    /// As values, the shells with own membrane and bending matrices sk(e).
    pub fn values_with(&self, sk: impl Fn(usize) -> Option<(Sq<3>, Sq<3>)> + Sync) -> Vec<f64> {
        let _s = stage("fem: stiffness");
        let mut v = vec![0.0; self.pat.idx.len()];
        const CH: usize = 8192;
        for (c, t) in self.tn.chunks(CH).enumerate() {
            let ke: Vec<Tri30> = (0..t.len()).into_par_iter().map(|e| tet_k_iso(&self.tet_x(c * CH + e), self.tm[c * CH + e])).collect();
            self.pat.scatter(&mut v, t.len(), 3, |e| &t[e][..], |e, a, b, r, q| ke[e][blk(a, b) + 3 * r + q]);
        }
        for (c, s) in self.sn.chunks(CH / 2).enumerate() {
            let o = c * CH / 2;
            let ke: Vec<Sq<24>> = (0..s.len()).into_par_iter().map(|e| { let (dm, db) = sk(o + e).unzip(); self.sg[o + e].stiff_ab(&self.sp[o + e], dm, db) }).collect();
            self.pat.scatter(&mut v, s.len(), 6, |e| shell_nodes(&s[e]), |e, a, b, r, q| ke[e][6 * a + r][6 * b + q]);
        }
        self.pat.scatter(&mut v, self.jn.len(), 6, |e| &self.jn[e][..], |e, a, b, r, c| if a == b { self.jk[e][r][c] } else { -self.jk[e][r][c] });
        if !self.touch.is_empty() {
            let ke: Vec<_> = self.touch.par_iter().map(|t| t.k(|_| [[t.kn, 0.0, 0.0], [0.0, t.kt, 0.0], [0.0, 0.0, t.kt]])).collect();
            add_touch(&self.pat, &mut v, &self.touch.iter().collect::<Vec<_>>(), &ke);
        }
        for (k, &d) in self.pat.free.iter().enumerate() { v[self.pat.ptr[k]] += self.spring[d as usize]; }
        v
    }

    /// The rigid-body motions no support resists – a certain check, the same for every mesh and node order (the
    /// factorisation of such a matrix succeeds or fails by round-off). Every connected part of the model (the nodes joined
    /// by elements and joints): its six rigid motions (translations X Y Z, rotations about X Y Z through its centre,
    /// scaled by its size) R, the matrix G = Rᵀ K R + the held DOF (a large stiffness), its eigenvalues; a motion with
    /// an energy below FREE_TOL × the stiffest DOF is free. v – the values of K without the tiny springs of stabilise.
    /// Returns per part with a free motion: (nodes, centre, [(the motion – 6 coefficients, the share of translations)]).
    pub fn rigid_free(&self, v: &[f64]) -> Vec<(usize, V3, Vec<([f64; 6], f64)>)> {
        const FREE_TOL: f64 = 1e-9;
        let _s = stage("fem: rigid motions");
        let nn = self.x.len();
        let p = &self.pat;
        // the parts
        let mut up: Vec<u32> = (0..nn as u32).collect();
        fn root(up: &mut [u32], mut a: u32) -> u32 {
            while up[a as usize] != a { let g = up[up[a as usize] as usize]; up[a as usize] = g; a = g; }
            a
        }
        let join = |up: &mut Vec<u32>, ns: &[u32]| {
            if let Some(&a) = ns.first() { for &b in &ns[1..] { let (ra, rb) = (root(up, a), root(up, b)); if ra != rb { up[ra as usize] = rb; } } }
        };
        let mut used = vec![false; nn];
        // (an element without a stiffness – not there in this stage of the construction)
        for (n, k) in self.bn.iter().zip(&self.kl) { if k.iter().flatten().any(|&v| v != 0.0) { join(&mut up, n); for &i in n { used[i as usize] = true; } } }
        for (n, p) in self.sn.iter().zip(&self.sp) { if p.e != 0.0 { let s = shell_nodes(n); join(&mut up, s); for &i in s { used[i as usize] = true; } } }
        for (n, m) in self.tn.iter().zip(&self.tm) { if *m != (0.0, 0.0) { join(&mut up, n); for &i in n { used[i as usize] = true; } } }
        for (n, k) in self.jn.iter().zip(&self.jk) { if k.iter().flatten().any(|&v| v != 0.0) { join(&mut up, n); for &i in n { used[i as usize] = true; } } }
        for t in &self.touch { if t.kn != 0.0 { join(&mut up, &t.n); } }
        let mut part = vec![NONE; nn];
        let mut np = 0usize;
        let mut rid = vec![NONE; nn];
        for i in 0..nn {
            if !used[i] { continue; }
            let r = root(&mut up, i as u32) as usize;
            if rid[r] == NONE { rid[r] = np as u32; np += 1; }
            part[i] = rid[r];
        }
        if np == 0 { return Vec::new(); }
        // the centre and the size of every part
        let mut cen = vec![[0.0f64; 3]; np];
        let mut cnt = vec![0usize; np];
        let mut lo = vec![[f64::INFINITY; 3]; np];
        let mut hi = vec![[f64::NEG_INFINITY; 3]; np];
        for i in 0..nn {
            let q = part[i];
            if q == NONE { continue; }
            let q = q as usize;
            cnt[q] += 1;
            for d in 0..3 { cen[q][d] += self.x[i][d]; lo[q][d] = lo[q][d].min(self.x[i][d]); hi[q][d] = hi[q][d].max(self.x[i][d]); }
        }
        let mut all_lo = [f64::INFINITY; 3];
        let mut all_hi = [f64::NEG_INFINITY; 3];
        for q in 0..np { for d in 0..3 { all_lo[d] = all_lo[d].min(lo[q][d]); all_hi[d] = all_hi[d].max(hi[q][d]); } }
        let big = (0..3).map(|d| all_hi[d] - all_lo[d]).fold(0.0, f64::max).max(1e-9);
        let size: Vec<f64> = (0..np).map(|q| (0..3).map(|d| hi[q][d] - lo[q][d]).fold(0.0, f64::max).max(1e-3 * big)).collect();
        for q in 0..np { for d in 0..3 { cen[q][d] /= cnt[q] as f64; } }
        // the rigid motions: the component d of the motion k at the node i
        let mode = |i: usize, k: usize, d: usize| -> f64 {
            let q = part[i] as usize;
            if k < 3 { return if d == k { 1.0 } else { 0.0 }; }
            let a = k - 3;
            let s = size[q];
            if d >= 3 { return if d - 3 == a { 1.0 / s } else { 0.0 }; }
            let r = [self.x[i][0] - cen[q][0], self.x[i][1] - cen[q][1], self.x[i][2] - cen[q][2]];
            // (e_a × r)_d / s
            let e = [(a == 0) as u8 as f64, (a == 1) as u8 as f64, (a == 2) as u8 as f64];
            let c = [e[1] * r[2] - e[2] * r[1], e[2] * r[0] - e[0] * r[2], e[0] * r[1] - e[1] * r[0]];
            c[d] / s
        };
        let n = p.n;
        let mut x = vec![0.0; 6 * n];
        for (f, &dof) in p.free.iter().enumerate() {
            let (i, d) = (dof as usize / 6, dof as usize % 6);
            if part[i] == NONE { continue; }
            for k in 0..6 { x[k * n + f] = mode(i, k, d); }
        }
        let y = p.mul(v, &x, 6);
        let scale = (0..n).map(|k| v[p.ptr[k]].abs()).fold(0.0, f64::max).max(1e-300);
        let mut g = vec![[[0.0f64; 6]; 6]; np];
        let mut tsum = vec![[[0.0f64; 6]; 6]; np];        // Rᵀ R of the translations
        let mut asum = vec![[[0.0f64; 6]; 6]; np];        // Rᵀ R of all the components
        for (f, &dof) in p.free.iter().enumerate() {
            let i = dof as usize / 6;
            if part[i] == NONE { continue; }
            let q = part[i] as usize;
            for k in 0..6 { for l in 0..6 { g[q][k][l] += x[k * n + f] * y[l * n + f]; } }
        }
        for i in 0..nn {
            if part[i] == NONE { continue; }
            let q = part[i] as usize;
            for d in 0..6 {
                let m: [f64; 6] = std::array::from_fn(|k| mode(i, k, d));
                for k in 0..6 { for l in 0..6 {
                    let w = m[k] * m[l];
                    asum[q][k][l] += w;
                    if d < 3 { tsum[q][k][l] += w; }
                    if self.fix[6 * i + d] { g[q][k][l] += scale * w; }
                } }
            }
        }
        let mut out = Vec::new();
        for q in 0..np {
            let mut a = g[q];
            for k in 0..6 { for l in 0..k { let s = 0.5 * (a[k][l] + a[l][k]); a[k][l] = s; a[l][k] = s; } }
            let (lam, vec) = jacobi6(a);
            let mut free = Vec::new();
            for j in 0..6 {
                if lam[j] < FREE_TOL * scale {
                    let c: [f64; 6] = std::array::from_fn(|k| vec[k][j]);
                    let quad = |m: &[[f64; 6]; 6]| (0..6).map(|k| (0..6).map(|l| c[k] * m[k][l] * c[l]).sum::<f64>()).sum::<f64>();
                    let all = quad(&asum[q]).max(1e-300);
                    free.push((c, quad(&tsum[q]) / all));
                }
            }
            if !free.is_empty() { out.push((cnt[q], cen[q], free)); }
        }
        out
    }

    /// Adds the bars with the local stiffness k(b) (None – nothing).
    pub fn add_bars(&self, v: &mut [f64], k: impl Fn(usize) -> Option<Sq<12>> + Sync) {
        let _s = stage("fem: bars");
        let ke: Vec<(usize, Sq<12>)> = (0..self.bars.len()).into_par_iter().with_min_len(64)
            .filter_map(|b| k(b).map(|k| (b, congr(&k, &self.t[b])))).collect();
        self.pat.scatter(v, ke.len(), 6, |e| &self.bn[ke[e].0][..], |e, a, b, r, c| ke[e].1[6 * a + r][6 * b + c]);
    }

    /// Holds the DOF without a stiffness and gives every rotation a tiny spring (a rotation no element resists, e.g. the
    /// twist of a bar lying on solids – the matrix stays regular); all – relative to the stiffest DOF, otherwise to the
    /// stiffest rotation.
    pub fn stabilise(&mut self, v: &mut [f64], all: bool) {
        let _s = stage("fem: stabilise");
        let p = &self.pat;
        if !self.held.is_empty() {
            let h = &self.held;
            for j in 0..p.n { for q in p.ptr[j]..p.ptr[j + 1] { if h[j] || h[p.idx[q]] { v[q] = 0.0; } } }
        }
        let d = |k: usize| v[p.ptr[k]].abs();
        // the joints are stiffer than the structure by orders – the scale is that of the elements
        let mut jd = vec![0.0; if self.jn.is_empty() { 0 } else { 6 * self.x.len() }];
        for (n, k) in self.jn.iter().zip(&self.jk) {
            for &n in n { for r in 0..6 { jd[6 * n as usize + r] += k[r][r]; } }
        }
        let own = |k: usize| if jd.is_empty() { d(k) } else { (d(k) - jd[p.free[k] as usize]).max(0.0) };
        let scale = (0..p.n).map(own).fold(1.0, f64::max);
        self.dead = (0..p.n).map(|k| d(k) <= 1e-12 * scale).collect();
        let eps = 1e-9 * if all { scale } else {
            (0..p.n).filter(|&k| p.free[k] % 6 >= 3 && !self.dead[k]).map(own).fold(0.0, f64::max)
        };
        for k in 0..p.n {
            if self.dead[k] { v[p.ptr[k]] += scale; } else if p.free[k] % 6 >= 3 { v[p.ptr[k]] += eps; }
        }
    }

    /// The analysis of the pattern (once; the copies of the model share it).
    pub fn analyse(&mut self) -> Result<(), String> {
        if self.llt.is_none() {
            let _s = stage("chol: analysis");
            let p = &self.pat;
            let (g, v) = p.graph(&self.x);
            self.llt = Some(Llt::new(p.n, &p.ptr, &p.idx, &g, &v)?);
        }
        Ok(())
    }

    /// The numeric factorisation (the symbolic one once); false – a mechanism.
    pub fn factor(&mut self, v: &[f64]) -> Result<bool, String> {
        self.ready = false;
        self.analyse()?;
        let _s = stage("chol: factorisation");
        self.ready = self.llt.as_mut().unwrap().factor(v)?;
        Ok(self.ready)
    }

    /// The global displacements for the global load f (all 6 nn DOF).
    pub fn solve(&self, f: &[f64]) -> Vec<f64> {
        let _s = stage("chol: solution");
        let p = &self.pat;
        let mut x: Vec<f64> = (0..p.n).map(|k| if self.dead[k] { 0.0 } else { f[p.free[k] as usize] }).collect();
        self.llt.as_ref().unwrap().solve(&mut x, 1);
        let mut u = vec![0.0; 6 * self.x.len()];
        for k in 0..p.n { if !self.dead[k] { u[p.free[k] as usize] = x[k]; } }
        u
    }

    /// The reactions: at the supports – the forces of the elements less the load f, at the springs −k·u. The state of the
    /// elements: the material matrix of a solid, the membrane matrix of a shell, the local end forces of a bar.
    pub fn reactions(&self, u: &[f64], f: &[f64], td: impl Fn(usize) -> Option<Sq<6>> + Sync,
                     sd: impl Fn(usize) -> Option<Sq<3>> + Sync, bf: impl Fn(usize) -> [f64; 12]) -> Vec<f64> {
        let _s = stage("fem: reactions");
        let held: Vec<bool> = self.fix.chunks(6).map(|c| c.iter().any(|&b| b)).collect();
        let h = |n: &[u32]| n.iter().any(|&i| held[i as usize]);
        let mut r = vec![0.0; 6 * self.x.len()];
        let tf: Vec<(usize, [V3; 10])> = (0..self.tn.len()).into_par_iter().filter(|&e| h(&self.tn[e]))
            .map(|e| (e, tet_force(&self.tet_x(e), &td(e).unwrap_or_else(|| iso_d(self.tm[e])), &self.tet_u(e, u)))).collect();
        for (e, q) in &tf { for n in 0..10 { for c in 0..3 { r[6 * self.tn[*e][n] as usize + c] += q[n][c]; } } }
        let sf: Vec<(usize, [f64; 24])> = (0..self.sn.len()).into_par_iter().filter(|&e| h(shell_nodes(&self.sn[e])))
            .map(|e| (e, mul(&self.sg[e].stiff(&self.sp[e], sd(e)), &self.shell_u(e, u)))).collect();
        for (e, q) in &sf { for (a, &i) in shell_nodes(&self.sn[*e]).iter().enumerate() { for c in 0..6 { r[6 * i as usize + c] += q[6 * a + c]; } } }
        for (n, k) in self.jn.iter().zip(&self.jk) {
            if h(n) {
                let (a, b) = (6 * n[0] as usize, 6 * n[1] as usize);
                for r_ in 0..6 { let f: f64 = (0..6).map(|c| k[r_][c] * (u[a + c] - u[b + c])).sum(); r[a + r_] += f; r[b + r_] -= f; }
            }
        }
        for t in &self.touch {
            if h(&t.n) { for (f, w) in touch_points() { let d = t.jump(u, &f); t.put(&mut r, &f, w, &[t.kn * d[0], t.kt * d[1], t.kt * d[2]]); } }
        }
        for b in 0..self.bars.len() { if h(&self.bn[b]) { self.bar_add(&mut r, b, &bf(b), 1.0); } }
        for d in 0..r.len() { r[d] = if self.fix[d] { r[d] - f[d] } else { 0.0 } - self.spring[d] * u[d]; }
        r
    }

    /// The load vector: nodal forces, uniform bar loads qb (global, kN/m), shell loads qs (global, kN/m²), the weight of the
    /// solids gt [kN/m³] down; and the equivalent end loads of the bars (local, 12 each).
    pub fn loads(&self, mut f: Vec<f64>, qb: &[[f64; 6]], qs: &[V3], gt: &[f64]) -> (Vec<f64>, Vec<[f64; 12]>) {
        let _s = stage("fem: loads");
        let fl: Vec<[f64; 12]> = self.bars.iter().zip(qb).zip(&self.hc).map(|((b, q), c)| {
            let d = [q[3], q[4], q[5]];
            let mut f = b.load([q[0], q[1], q[2]]);
            if d != [0.0; 3] { for (a, v) in f.iter_mut().zip(b.load_lin(d)) { *a += v; } }
            match c { Some(c) => tmul(c, &f), None => f }
        }).collect();
        for (b, v) in fl.iter().enumerate() { if qb[b] != [0.0; 6] { self.bar_add(&mut f, b, v, 1.0); } }
        for (e, q) in qs.iter().enumerate() {
            if *q == [0.0; 3] { continue; }
            let a = self.sg[e].areas();
            for (k, &i) in shell_nodes(&self.sn[e]).iter().enumerate() { for c in 0..3 { f[6 * i as usize + c] += q[c] * a[k]; } }
        }
        let w: Vec<[f64; 10]> = gt.par_iter().enumerate().map(|(e, &g)| {
            let mut w = [0.0; 10];
            if g == 0.0 { return w; }
            let x = self.tet_x(e);
            for q in 0..4 {
                let d = tet_det(&x, &tab().gp[q]).1.abs() * g / 24.0;
                for n in 0..10 { w[n] += d * tab().n[q][n]; }
            }
            w
        }).collect();
        for (e, w) in w.iter().enumerate() { for n in 0..10 { f[6 * self.tn[e][n] as usize + 2] -= w[n]; } }
        (f, fl)
    }

    /// Free strains: per bar the strain, the curvatures (the warmer side at +z, at +y: strain / m); per shell the strain, the curvature (the warmer face at +z); per
    /// solid the strain at its nodes – as the displacements the elements would take when nothing held them (a bar, a shell – local axes).
    pub fn warm(&self, tb: &[V3], ts: &[[f64; 2]], tt: &[[f64; 10]]) -> Warm {
        Warm {
            b: tb.iter().zip(&self.bars).map(|(t, b)| {
                let l = b.l;
                let mut o = [0.0; 12];
                (o[6], o[8], o[10], o[7], o[11]) = (t[0] * l, -t[1] * l * l / 2.0, t[1] * l, -t[2] * l * l / 2.0, -t[2] * l);
                o
            }).collect(),
            s: ts.iter().zip(&self.sg).map(|(t, g)| {
                let mut o = [0.0; 24];
                for a in 0..g.k {
                    let (x, y) = (g.x[a], g.y[a]);
                    o[6 * a..6 * a + 5].copy_from_slice(&[t[0] * x, t[0] * y, -t[1] * (x * x + y * y) / 2.0, -t[1] * y, t[1] * x]);
                }
                o
            }).collect(),
            t: tt.to_vec(),
        }
    }
    /// The nodal forces of the pressure of water p in the pores (at the nodes of every solid; tension of the soil skeleton +): on the skeleton from inside, on the outer
    /// faces with all nodes in open – that of the water beside them; between parts in contact it presses both of them apart. g – the weight added where p > 0.
    pub fn pore(&self, p: &[[f64; 10]], g: &[f64], open: &[bool]) -> Vec<f64> {
        const FACE: [[usize; 6]; 4] = [[0, 1, 2, 4, 5, 6], [0, 3, 1, 7, 9, 4], [1, 3, 2, 9, 8, 5], [2, 3, 0, 8, 7, 6]];
        let mut f = vec![0.0; 6 * self.x.len()];
        let key = |n: [u32; 3]| { let mut n = n; n.sort_unstable(); n };
        let mut outer: std::collections::HashMap<[u32; 3], (usize, usize)> = std::collections::HashMap::new();
        for (e, n) in self.tn.iter().enumerate() { for (k, c) in FACE.iter().enumerate() {
            let q = key([n[c[0]], n[c[1]], n[c[2]]]);
            if outer.remove(&q).is_none() { outer.insert(q, (e, k)); }
        } }
        let part: Vec<[V3; 10]> = p.par_iter().enumerate().map(|(e, d)| {
            let mut q = [[0.0; 3]; 10];
            if d.iter().all(|&v| v == 0.0) { return q; }
            let x = self.tet_x(e);
            for (i, dn) in tab().gp.iter().enumerate() {
                let (b, dj) = tet_grad(&x, dn);
                let v = (0..10).map(|n| tab().n[i][n] * d[n]).sum::<f64>();
                let w = dj.abs() / 24.0;
                for n in 0..10 { for c in 0..3 { q[n][c] += w * v * b[n][c]; } if v > 0.0 { q[n][2] -= w * g[e] * tab().n[i][n]; } }
            }
            q
        }).collect();
        for (e, q) in part.iter().enumerate() { for n in 0..10 { for c in 0..3 { f[6 * self.tn[e][n] as usize + c] += q[n][c]; } } }
        // the pressure on a face from outside; to – the nodes of the other part it presses
        let mut press = |e: usize, k: usize, to: Option<[u32; 6]>| {
            let c = FACE[k];
            let n = c.map(|i| self.tn[e][i]);
            let x = n.map(|i| self.x[i as usize]);
            let mut a = crate::geom::cross(crate::geom::sub(x[1], x[0]), crate::geom::sub(x[2], x[0])).map(|v| 0.5 * v);
            let inside = self.x[self.tn[e][6 - c[0] - c[1] - c[2]] as usize];
            if crate::geom::dot(a, crate::geom::sub(inside, x[0])) > 0.0 { a = a.map(|v| -v); }
            for (h, w) in touch_points() {
                let v: f64 = w * (0..6).map(|i| h[i] * p[e][c[i]]).sum::<f64>();
                for i in 0..6 { for d in 0..3 { f[6 * n[i] as usize + d] -= v * h[i] * a[d]; if let Some(t) = &to { f[6 * t[i] as usize + d] += v * h[i] * a[d]; } } }
            }
        };
        for t in &self.touch {
            for s in [0, 6] {
                let (a, b): ([u32; 6], [u32; 6]) = (std::array::from_fn(|i| t.n[s + i]), std::array::from_fn(|i| t.n[6 - s + i]));
                let Some((e, k)) = outer.remove(&key([a[0], a[1], a[2]])) else { continue };
                let to = FACE[k].map(|i| { let j = self.tn[e][i]; b[a.iter().position(|&v| v == j).unwrap_or(0)] });
                press(e, k, Some(to));
            }
        }
        let mut left: Vec<(usize, usize)> = outer.into_values().filter(|&(e, k)| FACE[k].iter().all(|&i| open[self.tn[e][i] as usize])).collect();
        left.sort_unstable();
        for (e, k) in left { press(e, k, None); }
        f
    }
    /// The size of the forces of the free strains held (all elements).
    pub fn warm_norm(&self, w: &Warm) -> f64 { self.warm_force(w).0.iter().map(|v| v * v).sum::<f64>().sqrt() }
    /// The forces of the free strains held: the nodal forces, those of the bars (local ends), of the shells (×8), the stresses of the solids at their nodes.
    #[allow(clippy::type_complexity)]
    pub fn warm_force(&self, w: &Warm) -> (Vec<f64>, Vec<[f64; 12]>, Vec<[f64; 8]>, Vec<[f64; 60]>) {
        let mut f = vec![0.0; 6 * self.x.len()];
        let b: Vec<[f64; 12]> = w.b.iter().enumerate().map(|(b, d)| mul(&self.kl[b], d)).collect();
        for (k, v) in b.iter().enumerate() { if *v != [0.0; 12] { self.bar_add(&mut f, k, v, 1.0); } }
        let s: Vec<([f64; 24], [f64; 8])> = w.s.par_iter().enumerate().map(|(e, d)| {
            let (g, p) = (&self.sg[e], &self.sp[e]);
            if *d == [0.0; 24] || p.e == 0.0 { return ([0.0; 24], [0.0; 8]); }
            let mut u = [0.0; 24];
            for b in 0..2 * g.k { for i in 0..3 { for j in 0..3 { u[3 * b + j] += g.r[i][j] * d[3 * b + i]; } } }
            (mul(&g.stiff(p, None), &u), g.forces(p, &u, None).0)
        }).collect();
        for (e, (q, _)) in s.iter().enumerate() { for (a, &i) in shell_nodes(&self.sn[e]).iter().enumerate() { for c in 0..6 { f[6 * i as usize + c] += q[6 * a + c]; } } }
        let t: Vec<([V3; 10], [f64; 60])> = w.t.par_iter().enumerate().map(|(e, d)| {
            let (mut q, mut o) = ([[0.0; 3]; 10], [0.0; 60]);
            let k = 3.0 * self.tm[e].0 + 2.0 * self.tm[e].1;
            if *d == [0.0; 10] || k == 0.0 { return (q, o); }
            let x = self.tet_x(e);
            for (p, dn) in tab().gp.iter().enumerate() {
                let (g, dj) = tet_grad(&x, dn);
                let v = k * dj / 24.0 * (0..10).map(|n| tab().n[p][n] * d[n]).sum::<f64>();
                for n in 0..10 { for c in 0..3 { q[n][c] += v * g[n][c]; } }
            }
            for n in 0..10 { for c in 0..3 { o[6 * n + c] = k * d[n]; } }
            (q, o)
        }).collect();
        for (e, (q, _)) in t.iter().enumerate() { for n in 0..10 { for c in 0..3 { f[6 * self.tn[e][n] as usize + c] += q[n][c]; } } }
        (f, b, s.into_iter().map(|s| s.1).collect(), t.into_iter().map(|t| t.1).collect())
    }

    /// The end forces of the bars (less the equivalent loads fl), the forces of the shells (8 each), the stresses of the
    /// solids (10 × 6 each).
    pub fn post(&self, u: &[f64], fl: &[[f64; 12]], td: impl Fn(usize) -> Option<Sq<6>> + Sync,
                sd: impl Fn(usize) -> Option<Sq<3>> + Sync) -> (Vec<[f64; 12]>, Vec<[f64; 8]>, Vec<[f64; 60]>) {
        let _s = stage("fem: forces");
        let b = (0..self.bars.len()).map(|b| {
            let mut f = mul(&self.kl[b], &self.bar_u(b, u));
            for c in 0..12 { f[c] -= fl[b][c]; }
            f
        }).collect();
        let s = (0..self.sn.len()).into_par_iter().map(|e| self.sg[e].forces(&self.sp[e], &self.shell_u(e, u), sd(e)).0).collect();
        let t = (0..self.tn.len()).into_par_iter()
            .map(|e| tet_stress(&self.tet_x(e), &td(e).unwrap_or_else(|| iso_d(self.tm[e])), &self.tet_u(e, u))).collect();
        (b, s, t)
    }

    /// The largest size of the model (a measure for displacements of a mechanism).
    pub fn size(&self) -> f64 {
        let mut b = crate::geom::Bbox::empty();
        for &p in &self.x { b.add(p); }
        (0..3).map(|k| b.hi[k] - b.lo[k]).fold(1e-3, f64::max)
    }
}

/// The largest translation; infinity when the solution is not finite.
pub fn umax(u: &[f64]) -> f64 {
    let mut m = 0.0f64;
    for c in u.chunks(6) {
        if c.iter().any(|v| !v.is_finite()) { return f64::INFINITY; }
        for v in &c[..3] { m = m.max(v.abs()); }
    }
    m
}
