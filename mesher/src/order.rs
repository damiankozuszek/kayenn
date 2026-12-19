//! The order of elimination of the unknowns: nested dissection of the graph of the model (cuts by planes along its
//! principal directions, the smallest vertex separator of every cut – a minimum vertex cover of the cut edges), the small
//! parts by the approximate minimum degree. Good separators make independent parts – the factorisation runs in parallel.

use crate::elem::eig3;
use crate::geom::{HashMap, V3};
use dyn_stack::{MemBuffer, MemStack};
use faer::sparse::linalg::amd;
use faer::sparse::SymbolicSparseColMatRef;
use rayon::prelude::*;
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};

/// A symmetric graph without loops (compressed neighbours), the weights (unknowns) and the places of the vertices.
pub struct Graph { pub ptr: Vec<usize>, pub adj: Vec<u32>, pub w: Vec<u32>, pub x: Vec<V3> }
impl Graph {
    pub fn len(&self) -> usize { self.w.len() }
    pub fn of(&self, v: u32) -> &[u32] { &self.adj[self.ptr[v as usize]..self.ptr[v as usize + 1]] }
}

const LEAF: usize = 150;
const NONE: u32 = u32::MAX;

/// Minimum degree: the vertices in the order of elimination.
pub fn min_degree(ptr: &[usize], adj: &[usize]) -> Result<Vec<u32>, String> {
    let n = ptr.len() - 1;
    let a = SymbolicSparseColMatRef::new_unsorted_checked(n, n, ptr, None, adj);
    let (mut p, mut q) = (vec![0usize; n], vec![0usize; n]);
    let mut buf = MemBuffer::new(amd::order_maybe_unsorted_scratch::<usize>(n, adj.len()));
    amd::order_maybe_unsorted(&mut p, &mut q, a, Default::default(), MemStack::new(&mut buf)).map_err(|e| format!("{e:?}"))?;
    Ok(p.into_iter().map(|v| v as u32).collect())
}

/// Nested dissection: the vertices in the order of elimination.
pub fn dissect(g: &Graph) -> Result<Vec<u32>, String> {
    let n = g.len();
    let nd = Nd { g, part: (0..n).map(|_| AtomicU32::new(0)).collect(), rank: (0..n).map(|_| AtomicU32::new(0)).collect(), next: AtomicU32::new(1) };
    nd.run((0..n as u32).collect(), 0)
}

/// part – the number of the part a vertex belongs to now, rank – its place in the part (disjoint parts are divided at
/// the same time).
struct Nd<'a> { g: &'a Graph, part: Vec<AtomicU32>, rank: Vec<AtomicU32>, next: AtomicU32 }

impl Nd<'_> {
    fn run(&self, v: Vec<u32>, id: u32) -> Result<Vec<u32>, String> {
        if v.len() <= LEAF { return self.leaf(&v, id); }
        let Some((a, b, s)) = self.cut(&v, id) else { return self.leaf(&v, id) };
        drop(v);
        let (ia, ib, is) = (self.next.fetch_add(1, Relaxed), self.next.fetch_add(1, Relaxed), self.next.fetch_add(1, Relaxed));
        for (p, i) in [(&a, ia), (&b, ib), (&s, is)] { for &v in p { self.part[v as usize].store(i, Relaxed); } }
        let (x, y) = rayon::join(|| self.run(a, ia), || self.run(b, ib));
        let mut x = x?;
        x.extend(y?);
        x.extend(s);
        Ok(x)
    }

    fn leaf(&self, v: &[u32], id: u32) -> Result<Vec<u32>, String> {
        for (k, &i) in v.iter().enumerate() { self.rank[i as usize].store(k as u32, Relaxed); }
        let (mut ptr, mut adj) = (vec![0], Vec::new());
        for &i in v {
            for &j in self.g.of(i) { if self.part[j as usize].load(Relaxed) == id { adj.push(self.rank[j as usize].load(Relaxed) as usize); } }
            ptr.push(adj.len());
        }
        Ok(min_degree(&ptr, &adj)?.into_iter().map(|k| v[k as usize]).collect())
    }

    /// The best cut of a part: (one side, the other side, the separator).
    fn cut(&self, v: &[u32], id: u32) -> Option<(Vec<u32>, Vec<u32>, Vec<u32>)> {
        let g = self.g;
        let n = v.len();
        let mut c = [0.0; 3];
        for &i in v { for k in 0..3 { c[k] += g.x[i as usize][k] / n as f64; } }
        let mut s = [0.0; 6];
        for &i in v {
            let p = g.x[i as usize];
            let d = [p[0] - c[0], p[1] - c[1], p[2] - c[2]];
            for (k, (a, b)) in [(0, 0), (1, 1), (2, 2), (0, 1), (1, 2), (2, 0)].into_iter().enumerate() { s[k] += d[a] * d[b]; }
        }
        let (l, ax) = eig3(&s);
        let total: u64 = v.iter().map(|&i| g.w[i as usize] as u64).sum();
        // the principal directions and the global axes (a square plan has no unique principal ones)
        let mut dirs: Vec<V3> = Vec::new();
        for d in [ax[0], ax[1], ax[2], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]] {
            let dot = |a: &V3| a[0] * d[0] + a[1] * d[1] + a[2] * d[2];
            let var: f64 = (0..3).map(|k| l[k] * dot(&ax[k]).powi(2)).sum();
            // (a direction five times shorter – no good cut)
            if var > 0.04 * l[0] && dirs.iter().all(|e| dot(e).abs() < 0.999) { dirs.push(d); }
        }
        for (k, &i) in v.iter().enumerate() { self.rank[i as usize].store(k as u32, Relaxed); }
        // every direction: the vertices in its order (numbers within the part), its best cut
        let of = |d: V3| -> Option<(f64, Vec<u32>, usize, Vec<u32>)> {
            let mut o: Vec<(f64, u32)> = v.iter().enumerate().map(|(k, &i)| { let p = g.x[i as usize]; (p[0] * d[0] + p[1] * d[1] + p[2] * d[2], k as u32) }).collect();
            o.sort_unstable_by(|a, b| a.0.total_cmp(&b.0).then(v[a.1 as usize].cmp(&v[b.1 as usize])));
            let tie = 1e-7 * (o[n - 1].0 - o[0].0);
            let ids: Vec<u32> = o.iter().map(|x| v[x.1 as usize]).collect();
            let mut pos = vec![0u32; n];
            for (r, x) in o.iter().enumerate() { pos[x.1 as usize] = r as u32; }
            let rank = |i: u32| pos[self.rank[i as usize].load(Relaxed) as usize] as usize;
            let mut best: Option<(f64, usize, Vec<u32>)> = None;
            let fr: &[f64] = if n > 30000 { &[0.5] } else { &[0.5, 0.42, 0.58] };
            for f in fr {
                let mut acc = 0u64;
                let mut p = ids.iter().position(|&i| { acc += g.w[i as usize] as u64; acc as f64 >= f * total as f64 }).unwrap_or(n / 2).clamp(1, n - 1);
                let e = (p + n / 12).min(n - 1);                       // a layer of nodes stays on one side
                if let Some(q) = (p..e).find(|&q| o[q].0 - o[q - 1].0 > tie) { p = q; }
                let sep = self.separator(&ids, p, id, &rank);
                let sw: u64 = sep.iter().map(|&i| g.w[i as usize] as u64).sum();
                let (mut a, mut b) = (0i64, 0i64);
                for (r, &i) in ids.iter().enumerate() { if r < p { a += g.w[i as usize] as i64 } else { b += g.w[i as usize] as i64 } }
                for &i in &sep { if rank(i) < p { a -= g.w[i as usize] as i64 } else { b -= g.w[i as usize] as i64 } }
                if a <= 0 || b <= 0 { continue; }
                let score = sw as f64 * (1.0 + (a - b).abs() as f64 / (a + b) as f64);
                if best.as_ref().is_none_or(|x| score < x.0) { best = Some((score, p, sep)); }
            }
            best.map(|(s, p, sep)| (s, ids, p, sep))
        };
        let all: Vec<_> = if n > 2000 { dirs.par_iter().map(|&d| of(d)).collect() } else { dirs.iter().map(|&d| of(d)).collect() };
        let mut best = None;                                          // (the first of equal ones – always the same)
        for c in all.into_iter().flatten() { if best.as_ref().is_none_or(|b: &(f64, Vec<u32>, usize, Vec<u32>)| c.0 < b.0) { best = Some(c); } }
        let (_, ids, p, sep) = best?;
        for &i in &sep { self.part[i as usize].store(NONE, Relaxed); }
        let side = |s: &[u32]| -> Vec<u32> { s.iter().copied().filter(|&i| self.part[i as usize].load(Relaxed) != NONE).collect() };
        let (a, b) = (side(&ids[..p]), side(&ids[p..]));
        Some((a, b, sep))
    }

    /// The fewest vertices that cover every edge between ids[..p] and ids[p..]: a maximum matching (Hopcroft–Karp) and the
    /// theorem of Kőnig.
    fn separator(&self, ids: &[u32], p: usize, id: u32, rank: &dyn Fn(u32) -> usize) -> Vec<u32> {
        let inside = |i: u32| self.part[i as usize].load(Relaxed) == id;
        let (mut left, mut ptr, mut adj) = (Vec::new(), vec![0], Vec::new());
        let mut num = HashMap::default();
        let mut right = Vec::new();
        for &i in &ids[..p] {
            let s = adj.len();
            for &j in self.g.of(i) {
                if inside(j) && rank(j) >= p { adj.push(*num.entry(j).or_insert_with(|| { right.push(j); right.len() as u32 - 1 })); }
            }
            if adj.len() > s { left.push(i); ptr.push(adj.len()); }
        }
        let nl = left.len();
        let (mut ml, mut mr) = (vec![NONE; nl], vec![NONE; right.len()]);
        for u in 0..nl {                                              // a greedy start
            if let Some(&r) = adj[ptr[u]..ptr[u + 1]].iter().find(|&&r| mr[r as usize] == NONE) { ml[u] = r; mr[r as usize] = u as u32; }
        }
        let mut level = vec![NONE; nl];
        let mut q: Vec<u32> = Vec::new();
        loop {
            // the layers from the free left vertices
            level.fill(NONE);
            q.clear();
            for u in 0..nl { if ml[u] == NONE { level[u] = 0; q.push(u as u32); } }
            let (mut h, mut found) = (0, false);
            while h < q.len() {
                let u = q[h] as usize;
                h += 1;
                for &r in &adj[ptr[u]..ptr[u + 1]] {
                    let w = mr[r as usize];
                    if w == NONE { found = true; } else if level[w as usize] == NONE { level[w as usize] = level[u] + 1; q.push(w); }
                }
            }
            if !found { break; }
            // disjoint augmenting paths along the layers
            let mut it: Vec<usize> = ptr[..nl].to_vec();
            for s in 0..nl {
                if ml[s] != NONE { continue; }
                let mut st = vec![s];
                while let Some(&u) = st.last() {
                    if it[u] == ptr[u + 1] { level[u] = NONE; st.pop(); if let Some(&t) = st.last() { it[t] += 1; } continue; }
                    let r = adj[it[u]] as usize;
                    let w = mr[r];
                    if w == NONE {
                        for &t in &st { let r = adj[it[t]]; ml[t] = r; mr[r as usize] = t as u32; }
                        break;
                    }
                    if level[w as usize] != NONE && level[u] != NONE && level[w as usize] == level[u] + 1 { st.push(w as usize); } else { it[u] += 1; }
                }
                for &t in &st { level[t] = NONE; }                    // (the path is used up)
            }
        }
        // reached from the free left vertices: the cover = the left ones not reached and the right ones reached
        let mut rr = vec![false; right.len()];
        for u in 0..nl { if level[u] != NONE { for &r in &adj[ptr[u]..ptr[u + 1]] { rr[r as usize] = true; } } }
        (0..nl).filter(|&u| level[u] == NONE).map(|u| left[u]).chain((0..right.len()).filter(|&r| rr[r]).map(|r| right[r])).collect()
    }
}
