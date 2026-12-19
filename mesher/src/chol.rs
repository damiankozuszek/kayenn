//! The sparse Cholesky factorisation of the stiffness matrix on all cores – multifrontal: the unknowns are grouped in
//! supernodes forming a tree, the independent branches are factorised at the same time, the large dense blocks near the
//! root in tiles computed in parallel (the serial dense kernels – faer, MIT). The analysis (order, tree) once per pattern. Factorised again
//! with other values, only the supernodes whose values changed and those above them are computed (cracks, plastic hinges).

use crate::prof::stage;
use crate::order::{dissect, min_degree, Graph};
use dyn_stack::{MemBuffer, MemStack};
use faer::linalg::cholesky::llt::factor as llt;
use faer::linalg::matmul::{matmul, triangular::{matmul as tri_matmul, BlockStructure::*}};
use faer::linalg::triangular_solve::{solve_lower_triangular_in_place, solve_upper_triangular_in_place};
use faer::prelude::{Reborrow, ReborrowMut};
use faer::{Accum, MatMut, MatRef, Par};
use rayon::prelude::*;
use std::sync::{atomic::{AtomicBool, AtomicU32, Ordering::*}, Arc};

const NONE: u32 = u32::MAX;
/// operations of a dense block from which it is divided into tiles computed in parallel (below – one thread: waking the
/// others costs more than they give), the rows from which it is divided into tiles at all
const PAR_FLOPS: f64 = 1e8;
const TILED: usize = 300;
/// operations of the changed part of the matrix from which the branches go to many threads
const PAR_TREE: f64 = 2e7;
/// a tile: the rows, the columns of L taken at a time – one tile (TILE × DEPTH numbers, 96 KB) and the block it changes fit in
/// an L2 cache of 256 KB, whatever cache the processor reports (a virtual machine may report a false one); the tiles of a
/// column computed by one task; the columns of a panel factorised by one thread
const TILE: usize = 96;
const DEPTH: usize = 128;
const TASK: usize = 4;
const BLOCK: usize = 96;
/// the vertices from which only the nested dissection is tried (the minimum degree works on one core)
const BIG: usize = 30_000;
/// the memory for the parts kept between factorisations (numbers)
const KEEP: usize = 125_000_000;
const MEMORY: &str = "za mało pamięci na rozkład macierzy";

/// A memory written by many threads in disjoint places.
#[derive(Clone, Copy)]
struct Shared(*mut f64);
unsafe impl Send for Shared {}
unsafe impl Sync for Shared {}
impl Shared {
    /// SAFETY: the caller owns the range – no other thread touches it at the same time.
    #[allow(clippy::mut_from_ref)]
    unsafe fn at<'a>(&self, o: usize, n: usize) -> &'a mut [f64] { unsafe { std::slice::from_raw_parts_mut(self.0.add(o), n) } }
    /// SAFETY: o – inside the memory.
    unsafe fn ptr(&self, o: usize) -> *mut f64 { unsafe { self.0.add(o) } }
}

/// A supernode: the columns c0..c1 (new numbers), the rows below them (sorted), their places in the block of the parent,
/// the offset of its panel (rows × columns, column by column).
struct Sn { c0: usize, c1: usize, rows: Vec<u32>, rel: Vec<u32>, parent: u32, kids: Vec<u32>, off: usize }
impl Sn {
    fn nc(&self) -> usize { self.c1 - self.c0 }
    fn nf(&self) -> usize { self.c1 - self.c0 + self.rows.len() }
    fn flops(&self) -> f64 { flops(self.nc(), self.rows.len()) }
}
fn flops(c: usize, r: usize) -> f64 { let (c, r) = (c as f64, r as f64); c * (c * c / 3.0 + r * c + r * r) }

/// A piece of work: the supernodes a..b (a whole branch of the tree, or one supernode above the branches).
struct Task { a: usize, b: usize, parent: u32, kids: u32 }

/// The analysis of a pattern (shared by the copies of a model).
pub struct Sym {
    n: usize,
    /// old number → new number
    new: Vec<u32>,
    sn: Vec<Sn>,
    /// the values of the matrix of every supernode: from ap[s] – (the index of the value, the place in the panel)
    ap: Vec<usize>,
    ai: Vec<(u32, u32)>,
    /// the supernode of every value
    of_val: Vec<u32>,
    tasks: Vec<Task>,
    len: usize,
    keep_len: usize,
}

#[derive(Clone)]
pub struct Llt {
    s: Arc<Sym>,
    val: Vec<f64>,
    upd: Vec<Vec<f64>>,
    last: Vec<f64>,
    kept: bool,
    calls: usize,
}

/// The tree of supernodes of an order: (vertices of every supernode, rows below, parent); merged where few zeros come in.
struct Tree { cols: Vec<Vec<u32>>, rows: Vec<Vec<u32>>, parent: Vec<u32>, ops: f64, path: f64 }

/// ord – the vertices in the order of elimination; the rows are positions in the order.
fn tree(g: &Graph, ord: &[u32]) -> Tree {
    let n = ord.len();
    let mut pos = vec![0u32; n];
    for (k, &v) in ord.iter().enumerate() { pos[v as usize] = k as u32; }
    let (mut mark, mut of) = (vec![NONE; n], vec![NONE; n]);
    let (mut cols, mut rows): (Vec<Vec<u32>>, Vec<Vec<u32>>) = (Vec::new(), Vec::new());
    let mut kids: Vec<Vec<u32>> = vec![Vec::new(); n];                // the supernodes whose next row is the vertex
    for j in 0..n {
        let mut r: Vec<u32> = Vec::new();
        mark[j] = j as u32;
        let mut add = |i: u32, r: &mut Vec<u32>| if i as usize > j && mark[i as usize] != j as u32 { mark[i as usize] = j as u32; r.push(i); };
        let ks = std::mem::take(&mut kids[j]);
        for &s in &ks { for &i in &rows[s as usize] { add(i, &mut r); } }
        for &v in g.of(ord[j]) { add(pos[v as usize], &mut r); }
        // the column joins a supernode below it with the same rows
        let s = match ks.iter().find(|&&s| rows[s as usize].len() == r.len() + 1) {
            Some(&s) => s as usize,
            None => { cols.push(Vec::new()); rows.push(Vec::new()); cols.len() - 1 }
        };
        cols[s].push(j as u32);
        if let Some(&p) = r.iter().min() { kids[p as usize].push(s as u32); }
        rows[s] = r;
        of[j] = s as u32;
    }
    let m = cols.len();
    let w = |v: &[u32]| v.iter().map(|&i| g.w[ord[i as usize] as usize] as usize).sum::<usize>();
    let mut parent: Vec<u32> = rows.iter().map(|r| r.iter().min().map_or(NONE, |&p| of[p as usize])).collect();
    let mut sk: Vec<Vec<u32>> = vec![Vec::new(); m];
    for s in 0..m { if parent[s] != NONE { sk[parent[s] as usize].push(s as u32); } }
    // the supernodes with their children first
    let mut post = Vec::with_capacity(m);
    let mut st: Vec<u32> = (0..m as u32).filter(|&s| parent[s as usize] == NONE).collect();
    while let Some(s) = st.pop() { post.push(s); st.extend(&sk[s as usize]); }
    post.reverse();
    let (mut wc, wr): (Vec<usize>, Vec<usize>) = ((0..m).map(|s| w(&cols[s])).collect(), (0..m).map(|s| w(&rows[s])).collect());
    let mut zeros = vec![0usize; m];
    let mut dead = vec![false; m];
    for &p in &post {
        let p = p as usize;
        let mut q = std::mem::take(&mut sk[p]);
        q.sort_by_key(|&c| wr[c as usize]);                          // (the largest blocks first)
        let mut left = Vec::new();
        while let Some(c) = q.pop() {
            let c = c as usize;
            let h = wc[p] + wr[p];
            let z = zeros[p] + zeros[c] + wc[c] * (h - wr[c]);
            let k = wc[p] + wc[c];
            let part = z as f64 / (k as f64 * (k as f64 / 2.0 + wr[p] as f64));
            if part < if k <= 24 { 0.6 } else if k <= 60 { 0.2 } else if k <= 150 { 0.08 } else { 0.03 } {
                let mut cc = std::mem::take(&mut cols[c]);
                cc.append(&mut cols[p]);
                cols[p] = cc;
                wc[p] = k;
                zeros[p] = z;
                dead[c] = true;
                q.append(&mut sk[c]);
            } else { left.push(c as u32); }
        }
        for &c in &left { parent[c as usize] = p as u32; }
        sk[p] = left;
    }
    // the final numbering: the branches one after another
    let mut num = vec![NONE; m];
    let mut t = Tree { cols: Vec::new(), rows: Vec::new(), parent: Vec::new(), ops: 0.0, path: 0.0 };
    let mut st: Vec<(u32, bool)> = (0..m as u32).filter(|&s| parent[s as usize] == NONE).map(|s| (s, false)).collect();
    let mut order = Vec::new();
    while let Some((s, done)) = st.pop() {
        if done { num[s as usize] = order.len() as u32; order.push(s as usize); continue; }
        st.push((s, true));
        for &c in &sk[s as usize] { st.push((c, false)); }
    }
    let mut path = vec![0.0f64; order.len()];
    for (k, &s) in order.iter().enumerate() {
        let f = flops(wc[s], wr[s]);
        t.ops += f;
        path[k] += f;
        t.path = t.path.max(path[k]);
        let p = if parent[s] == NONE { NONE } else { num[parent[s] as usize] };
        if p != NONE { path[p as usize] = path[p as usize].max(path[k]); }
        t.cols.push(std::mem::take(&mut cols[s]));
        t.rows.push(std::mem::take(&mut rows[s]));
        t.parent.push(p);
    }
    t
}

impl std::ops::Deref for Llt { type Target = Sym; fn deref(&self) -> &Sym { &self.s } }

impl Llt {
    /// n, ptr, idx – the lower triangle in the compressed column form (sorted rows); group – the vertex of the graph g every
    /// unknown belongs to (the unknowns of a vertex have the same neighbours).
    pub fn new(n: usize, ptr: &[usize], idx: &[usize], g: &Graph, group: &[u32]) -> Result<Llt, String> {
        let _o = stage("chol: order");
        let (a, b) = rayon::join(
            || (g.len() <= BIG).then(|| {
                let ad: Vec<usize> = g.adj.iter().map(|&i| i as usize).collect();
                min_degree(&g.ptr, &ad).map(|o| (tree(g, &o), o))
            }).transpose(),
            || dissect(g).map(|o| (tree(g, &o), o)));
        let (a, b) = (a?, b?);
        drop(_o);
        let _s = stage("chol: pattern");
        // the time on several cores: the dense kernels of the longest path gain only a part of them
        let cores = rayon::current_num_threads() as f64;
        let time = |t: &Tree| t.ops / cores + 0.3 * t.path;
        let (t, ord) = match a { Some(a) if time(&a.0) < time(&b.0) => a, _ => b };
        // the new numbers of the unknowns
        let mut mem: Vec<Vec<u32>> = vec![Vec::new(); g.len()];
        for (d, &v) in group.iter().enumerate() { mem[v as usize].push(d as u32); }
        let mut new = vec![0u32; n];
        let mut k = 0;
        let mut sn: Vec<Sn> = Vec::with_capacity(t.cols.len());
        for (s, c) in t.cols.iter().enumerate() {
            let c0 = k;
            for &v in c { for &d in &mem[ord[v as usize] as usize] { new[d as usize] = k as u32; k += 1; } }
            sn.push(Sn { c0, c1: k, rows: Vec::new(), rel: Vec::new(), parent: t.parent[s], kids: Vec::new(), off: 0 });
        }
        let (new_, mem_, ord_) = (&new, &mem, &ord);
        sn.par_iter_mut().zip(&t.rows).for_each(|(s, r)| {
            s.rows = r.iter().flat_map(|&v| mem_[ord_[v as usize] as usize].iter().map(|&d| new_[d as usize])).collect();
            s.rows.sort_unstable();
        });
        let place = |p: &Sn, r: u32| -> u32 {
            let r_ = r as usize;
            if r_ < p.c1 { (r_ - p.c0) as u32 } else { (p.nc() + p.rows.binary_search(&r).unwrap()) as u32 }
        };
        let rel: Vec<Vec<u32>> = sn.par_iter().map(|s| if s.parent == NONE { Vec::new() } else { s.rows.iter().map(|&r| place(&sn[s.parent as usize], r)).collect() }).collect();
        let (mut len, mut keep_len) = (0, 0);
        for (s, r) in rel.into_iter().enumerate() {
            sn[s].rel = r;
            sn[s].off = len;
            if sn[s].nf() * sn[s].nc() >= NONE as usize { return Err(MEMORY.into()); }
            len += sn[s].nf() * sn[s].nc();
            keep_len += sn[s].rows.len().pow(2);
            if sn[s].parent != NONE { let p = sn[s].parent as usize; sn[p].kids.push(s as u32); }
        }
        // the values of the matrix → the panels
        if idx.len() >= NONE as usize { return Err(MEMORY.into()); }
        let mut of = vec![0u32; n];
        for (k, s) in sn.iter().enumerate() { of[s.c0..s.c1].fill(k as u32); }
        let mut ap = vec![0usize; sn.len() + 1];
        let col = |i: usize, j: usize| { let (a, b) = (new[i], new[j]); (a.max(b), a.min(b)) };
        for j in 0..n { for &i in &idx[ptr[j]..ptr[j + 1]] { ap[of[col(i, j).1 as usize] as usize + 1] += 1; } }
        for s in 0..sn.len() { ap[s + 1] += ap[s]; }
        let mut q = ap.clone();
        let mut ai = vec![(0u32, 0u32); idx.len()];
        let mut cj = vec![0u32; idx.len()];
        let mut of_val = vec![0u32; idx.len()];
        for j in 0..n { for e in ptr[j]..ptr[j + 1] {
            let (r, c) = col(idx[e], j);
            let s = of[c as usize] as usize;
            ai[q[s]] = (e as u32, r);
            of_val[e] = s as u32;
            cj[q[s]] = c;
            q[s] += 1;
        } }
        let mut rest = &mut ai[..];
        let mut parts = Vec::new();
        for s in 0..sn.len() { let (a, b) = rest.split_at_mut(ap[s + 1] - ap[s]); parts.push(a); rest = b; }
        parts.into_par_iter().enumerate().for_each(|(s, a)| {
            let p = &sn[s];
            for (x, &c) in a.iter_mut().zip(&cj[ap[s]..]) { x.1 = place(p, x.1) + ((c as usize - p.c0) * p.nf()) as u32; }
        });
        // the branches small enough for one thread
        let mut below: Vec<f64> = sn.iter().map(|s| s.flops() + 2e3).collect();
        let mut first: Vec<usize> = (0..sn.len()).collect();
        for s in 0..sn.len() { if sn[s].parent != NONE { let p = sn[s].parent as usize; below[p] += below[s]; first[p] = first[p].min(first[s]); } }
        let unit = (t.ops / (12.0 * cores)).max(1e6);
        let (mut tasks, mut task): (Vec<Task>, Vec<u32>) = (Vec::new(), vec![NONE; sn.len()]);
        for s in 0..sn.len() {
            let top = sn[s].parent == NONE || below[sn[s].parent as usize] > unit;
            if below[s] > unit { task[s] = tasks.len() as u32; tasks.push(Task { a: s, b: s + 1, parent: NONE, kids: 0 }); }
            else if top { task[s] = tasks.len() as u32; tasks.push(Task { a: first[s], b: s + 1, parent: NONE, kids: 0 }); }
        }
        for s in 0..sn.len() {
            if task[s] != NONE && sn[s].parent != NONE {
                let p = task[sn[s].parent as usize];
                tasks[task[s] as usize].parent = p;
                tasks[p as usize].kids += 1;
            }
        }
        let m = sn.len();
        Ok(Llt { s: Arc::new(Sym { n, new, sn, ap, ai, tasks, len, keep_len, of_val }), val: Vec::new(), upd: vec![Vec::new(); m], last: Vec::new(), kept: false, calls: 0 })
    }

    /// Runs f for every piece of work, the children before the parent.
    fn up(&self, f: &(dyn Fn(usize) + Sync)) {
        let left: Vec<AtomicU32> = self.tasks.iter().map(|t| AtomicU32::new(t.kids)).collect();
        if self.tasks.len() < 3 { for t in &self.tasks { for s in t.a..t.b { f(s); } } return; }
        rayon::scope(|sc| {
            for k in 0..self.tasks.len() {
                if self.tasks[k].kids > 0 { continue; }
                let left = &left;
                sc.spawn(move |_| {
                    let mut k = k;
                    loop {
                        let t = &self.tasks[k];
                        for s in t.a..t.b { f(s); }
                        if t.parent == NONE || left[t.parent as usize].fetch_sub(1, AcqRel) != 1 { break; }
                        k = t.parent as usize;
                    }
                });
            }
        });
    }

    /// Runs f for every piece of work, the parent before the children.
    fn down(&self, f: &(dyn Fn(usize) + Sync)) {
        if self.tasks.len() < 3 { for t in self.tasks.iter().rev() { for s in (t.a..t.b).rev() { f(s); } } return; }
        let mut kids: Vec<Vec<u32>> = vec![Vec::new(); self.tasks.len()];
        for (k, t) in self.tasks.iter().enumerate() { if t.parent != NONE { kids[t.parent as usize].push(k as u32); } }
        fn go<'s>(m: &'s Sym, kids: &'s [Vec<u32>], k: usize, f: &'s (dyn Fn(usize) + Sync), sc: &rayon::Scope<'s>) {
            for s in (m.tasks[k].a..m.tasks[k].b).rev() { f(s); }
            for &c in &kids[k] { sc.spawn(move |sc| go(m, kids, c as usize, f, sc)); }
        }
        rayon::scope(|sc| for (k, t) in self.tasks.iter().enumerate() { if t.parent == NONE { let kids = &kids; let m: &Sym = self; sc.spawn(move |sc| go(m, kids, k, f, sc)); } });
    }

    /// The numeric factorisation of the values a (in the order of the pattern); false – not positive definite.
    pub fn factor(&mut self, a: &[f64]) -> Result<bool, String> {
        let fresh = self.val.len() != self.len;
        if fresh { self.val = zeros(self.len).ok_or(MEMORY)?; }
        self.calls += 1;
        let keep = self.calls > 1 && self.keep_len <= KEEP;
        let _c = stage("chol: changes");
        // what has changed since the last factorisation
        let m = self.sn.len();
        let mut dirty: Vec<AtomicBool> = (0..m).map(|_| AtomicBool::new(!self.kept)).collect();
        if self.kept {
            const CH: usize = 4096;
            let of = &self.s.of_val;
            self.last.par_chunks_mut(CH).zip(a.par_chunks(CH)).enumerate().for_each(|(c, (l, a))| {
                if l == a { return; }
                for (k, (l, a)) in l.iter_mut().zip(a).enumerate() { if l != a { *l = *a; dirty[of[c * CH + k] as usize].store(true, Relaxed); } }
            });
            for s in 0..m { if *dirty[s].get_mut() && self.sn[s].parent != NONE { *dirty[self.sn[s].parent as usize].get_mut() = true; } }
        } else if keep { self.last.clear(); self.last.extend_from_slice(a); }
        let dirty: Vec<bool> = dirty.into_iter().map(|d| d.into_inner()).collect();
        drop(_c);
        let bad = AtomicBool::new(false);
        let memory = AtomicBool::new(false);
        let mut upd = std::mem::take(&mut self.upd);
        {
            let val = Shared(self.val.as_mut_ptr());
            struct Upds(*mut Vec<f64>);
            unsafe impl Sync for Upds {}
            impl Upds { #[allow(clippy::mut_from_ref)] unsafe fn at(&self, s: usize) -> &mut Vec<f64> { unsafe { &mut *self.0.add(s) } } }
            let up = Upds(upd.as_mut_ptr());
            let this = &*self;
            let work: f64 = (0..m).filter(|&s| dirty[s]).map(|s| this.sn[s].flops()).sum();
            let one = |s: usize| {
                if !dirty[s] || bad.load(Relaxed) { return; }
                let t = &this.sn[s];
                let (nc, nr, nf) = (t.nc(), t.rows.len(), t.nf());
                // SAFETY: the panel and the update block of s are written only here; those of the children are complete
                // (they ran before) and read only by their parent
                let l = unsafe { val.at(t.off, nc * nf) };
                let u = unsafe { up.at(s) };
                if !fresh { l.fill(0.0); }
                for &(e, p) in &this.ai[this.ap[s]..this.ap[s + 1]] { l[p as usize] += a[e as usize]; }
                if u.len() == nr * nr { u.fill(0.0); } else {
                    let Some(v) = zeros(nr * nr) else { memory.store(true, Relaxed); bad.store(true, Relaxed); return; };
                    *u = v;
                }
                let big = t.flops() > PAR_FLOPS;
                for &c in &t.kids {
                    let k = unsafe { up.at(c as usize) };
                    extend(l, u, nf, nc, k, &this.sn[c as usize].rel, if big { 120 } else { usize::MAX });
                    if !keep { *k = Vec::new(); }
                }
                if !if big || nf >= TILED { dense_tiles(l, u, nf, nc, big) } else { dense(l, u, nf, nc) } { bad.store(true, Relaxed); }
            };
            if work > PAR_TREE { this.up(&one); } else { (0..m).for_each(one); }
        }
        let ok = !bad.load(Relaxed);
        self.kept = ok && keep;
        if self.kept { self.upd = upd; } else { self.upd = vec![Vec::new(); m]; }
        if memory.load(Relaxed) { return Err(MEMORY.into()); }
        Ok(ok)
    }

    /// A x = b in place for k right-hand sides (column after column).
    pub fn solve(&self, x: &mut [f64], k: usize) {
        let n = self.n;
        let mut y = vec![0.0; n * k];
        for (y, x) in y.chunks_mut(n).zip(x.chunks(n)) { for i in 0..n { y[self.new[i] as usize] = x[i]; } }
        let sh = Shared(y.as_mut_ptr());
        let w: Vec<std::sync::Mutex<Vec<f64>>> = self.sn.iter().map(|_| Default::default()).collect();
        self.up(&|s| {
            let t = &self.sn[s];
            let (nc, nr, nf) = (t.nc(), t.rows.len(), t.nf());
            let l = &self.val[t.off..t.off + nc * nf];
            let mut z = vec![0.0; nf * k];
            for q in 0..k {
                // SAFETY: the unknowns of s belong to s alone
                z[q * nf..q * nf + nc].copy_from_slice(unsafe { sh.at(q * n + t.c0, nc) });
            }
            for &c in &t.kids {
                let v = std::mem::take(&mut *w[c as usize].lock().unwrap());
                let rel = &self.sn[c as usize].rel;
                for q in 0..k { for (&r, v) in rel.iter().zip(&v[q * rel.len()..]) { z[q * nf + r as usize] += v; } }
            }
            let big = nc * nf > 50_000;
            if k > 1 || big {
                let l = MatRef::from_column_major_slice(l, nf, nc);
                let (mut a, b) = MatMut::from_column_major_slice_mut(&mut z, nf, k).split_at_row_mut(nc);
                solve_lower_triangular_in_place(l.subrows(0, nc), a.rb_mut(), Par::Seq);
                matmul(b, Accum::Add, l.subrows(nc, nr), a.rb(), -1.0, Par::Seq);
            } else {
                for j in 0..nc {
                    let c = &l[j * nf..(j + 1) * nf];
                    let v = z[j] / c[j];
                    z[j] = v;
                    for (z, c) in z[j + 1..].iter_mut().zip(&c[j + 1..]) { *z -= v * c; }
                }
            }
            let mut r = Vec::with_capacity(nr * k);
            for q in 0..k {
                unsafe { sh.at(q * n + t.c0, nc) }.copy_from_slice(&z[q * nf..q * nf + nc]);
                r.extend_from_slice(&z[q * nf + nc..(q + 1) * nf]);
            }
            *w[s].lock().unwrap() = r;
        });
        self.down(&|s| {
            let t = &self.sn[s];
            let (nc, nr, nf) = (t.nc(), t.rows.len(), t.nf());
            let l = &self.val[t.off..t.off + nc * nf];
            // SAFETY: the rows below belong to the supernodes above – finished before, only read now
            let mut z = vec![0.0; nr * k];
            for q in 0..k { for (z, &r) in z[q * nr..].iter_mut().zip(&t.rows) { *z = unsafe { *sh.0.add(q * n + r as usize) }; } }
            let mut b = vec![0.0; nc * k];
            for q in 0..k { b[q * nc..(q + 1) * nc].copy_from_slice(unsafe { sh.at(q * n + t.c0, nc) }); }
            let big = nc * nf > 50_000;
            if k > 1 || big {
                let l = MatRef::from_column_major_slice(l, nf, nc);
                let mut b = MatMut::from_column_major_slice_mut(&mut b, nc, k);
                matmul(b.rb_mut(), Accum::Add, l.subrows(nc, nr).transpose(), MatRef::from_column_major_slice(&z, nr, k), -1.0, Par::Seq);
                solve_upper_triangular_in_place(l.subrows(0, nc).transpose(), b, Par::Seq);
            } else {
                for j in (0..nc).rev() {
                    let c = &l[j * nf..(j + 1) * nf];
                    let mut v = b[j];
                    for (c, b) in c[j + 1..nc].iter().zip(&b[j + 1..]) { v -= c * b; }
                    for (c, z) in c[nc..].iter().zip(&z) { v -= c * z; }
                    b[j] = v / c[j];
                }
            }
            for q in 0..k { unsafe { sh.at(q * n + t.c0, nc) }.copy_from_slice(&b[q * nc..(q + 1) * nc]); }
        });
        for (x, y) in x.chunks_mut(n).zip(y.chunks(n)) { for i in 0..n { x[i] = y[self.new[i] as usize]; } }
    }

    /// The operations of a factorisation.
    pub fn ops(&self) -> f64 { self.sn.iter().map(|s| s.flops()).sum() }

    /// The memory of a factorisation [bytes].
    pub fn memory(&self) -> usize { 8 * (self.len + if self.keep_len <= KEEP { self.keep_len } else { 0 }) }
}

/// Adds the update block k of a child (its rows at the places rel) to the panel l and the update block u of the parent.
fn extend(l: &mut [f64], u: &mut [f64], nf: usize, nc: usize, k: &[f64], rel: &[u32], par: usize) {
    let m = rel.len();
    let nr = nf - nc;
    let (l, u) = (Shared(l.as_mut_ptr()), Shared(u.as_mut_ptr()));
    let one = |j: usize| {
        let p = rel[j] as usize;
        // SAFETY: rel is increasing – every column of the child goes to another column of the parent
        let (d, o) = if p < nc { (unsafe { l.at(p * nf, nf) }, 0) } else { (unsafe { u.at((p - nc) * nr, nr) }, nc) };
        for (&r, v) in rel[j..].iter().zip(&k[j * m + j..(j + 1) * m]) { d[r as usize - o] += v; }
    };
    if m > par { (0..m).into_par_iter().with_min_len(16).for_each(one); } else { (0..m).for_each(one); }
}

/// n zeros straight from the system: a large block gets its pages only where it is written, by the thread that writes it.
fn zeros(n: usize) -> Option<Vec<f64>> {
    if n == 0 { return Some(Vec::new()); }
    let a = std::alloc::Layout::array::<f64>(n).ok()?;
    // SAFETY: the layout is that of a Vec<f64> of the capacity n; zero bytes are the number 0.0
    unsafe {
        let p = std::alloc::alloc_zeroed(a) as *mut f64;
        (!p.is_null()).then(|| Vec::from_raw_parts(p, n, n))
    }
}

/// The factorisation of the first nc columns of the block and the update of the rest; false – not positive definite.
fn dense(l: &mut [f64], u: &mut [f64], nf: usize, nc: usize) -> bool {
    let nr = nf - nc;
    let (mut a, mut b) = MatMut::from_column_major_slice_mut(l, nf, nc).split_at_row_mut(nc);
    if !potrf(a.rb_mut()) { return false; }
    if nr == 0 { return true; }
    solve_lower_triangular_in_place(a.rb(), b.rb_mut().transpose_mut(), Par::Seq);
    tri_matmul(MatMut::from_column_major_slice_mut(u, nr, nr), TriangularLower, Accum::Add, b.rb(), Rectangular, b.rb().transpose(), Rectangular, -1.0, Par::Seq);
    true
}
fn potrf(a: MatMut<f64>) -> bool {
    let mut buf = MemBuffer::new(llt::cholesky_in_place_scratch::<f64>(a.nrows(), Par::Seq, Default::default()));
    llt::cholesky_in_place(a, Default::default(), Par::Seq, MemStack::new(&mut buf), Default::default()).is_ok()
}

/// The same in tiles computed by the serial kernels, as tasks of rayon when par. No thread waits at a barrier (the parallel
/// kernels of faer do – with many threads the small blocks were slower than on one), and a free thread takes any other branch
/// of the tree. The tiles depend on the size of the block only – the same result on any number of threads.
fn dense_tiles(l: &mut [f64], u: &mut [f64], nf: usize, nc: usize, par: bool) -> bool {
    let p = Shared(l.as_mut_ptr());
    if !columns(p, nf, 0, nc, par) { return false; }
    // SAFETY: the panel is complete and only read; u is another block
    if nf > nc { unsafe { update(p, nf, (0, nc), (nc, nf), Shared(u.as_mut_ptr()), nf - nc, nc, par) }; }
    true
}

/// The columns a..b of the panel, whose updates from the columns before a are done: halves – the first one, its update of the
/// second one, the second one (updates of high rank – little traffic to the memory).
fn columns(p: Shared, nf: usize, a: usize, b: usize, par: bool) -> bool {
    if b - a > BLOCK {
        let m = a + ((b - a) / 2).next_multiple_of(BLOCK);
        if !columns(p, nf, a, m, par) { return false; }
        // SAFETY: reads the columns a..m, writes the columns m..b
        unsafe { update(p, nf, (a, m), (m, b), p, nf, 0, par) };
        return columns(p, nf, m, b, par);
    }
    // SAFETY: the triangle first; then it is only read, and every task has its own rows below
    let tri = || unsafe { MatMut::from_raw_parts_mut(p.ptr(a * nf + a), b - a, b - a, 1, nf as isize) };
    if !potrf(tri()) { return false; }
    let below = cuts(b, nf, TILE);
    each(par, below.len(), |i| unsafe {
        let (r0, r1) = below[i];
        let d = MatRef::from_raw_parts(p.ptr(a * nf + a) as *const f64, b - a, b - a, 1, nf as isize);
        let x = MatMut::from_raw_parts_mut(p.ptr(a * nf + r0), r1 - r0, b - a, 1, nf as isize);
        solve_lower_triangular_in_place(d, x.transpose_mut(), Par::Seq);
    });
    true
}

/// f(0..n), on many threads when par.
fn each(par: bool, n: usize, f: impl Fn(usize) + Sync + Send) {
    if par && n > 1 { (0..n).into_par_iter().with_max_len(1).for_each(f); } else { (0..n).for_each(f); }
}

/// The ranges of at most t numbers from a to b.
fn cuts(a: usize, b: usize, t: usize) -> Vec<(usize, usize)> { (a..b).step_by(t).map(|i| (i, (i + t).min(b))).collect() }

/// C −= L Lᵀ on the lower triangle: L – the columns k of the panel p, C – the columns c and the rows from the diagonal to nf,
/// stored in q (the length of a column ld) from the row and the column o of the block on. DEPTH columns of L at a time are
/// copied to tiles, each one in one piece of memory (a tile fits in the L2 cache, the copies serve all the threads).
/// SAFETY: the target does not overlap the columns k of the panel; nobody else uses it at the same time.
#[allow(clippy::too_many_arguments)]
unsafe fn update(p: Shared, nf: usize, k: (usize, usize), c: (usize, usize), q: Shared, ld: usize, o: usize, par: bool) {
    debug_assert!(k.1 <= c.0);
    let (t, m) = (TILE, nf - c.0);
    let rows = cuts(c.0, nf, t);
    let nj = (c.1 - c.0).div_ceil(t);
    // the columns of the target: whole tiles of it, the last one may end inside a tile of the rows
    let work: Vec<(usize, usize)> = (0..nj).flat_map(|j| (j..rows.len()).step_by(TASK).map(move |i| (j, i))).collect();
    thread_local! { static COPY: std::cell::Cell<Vec<f64>> = const { std::cell::Cell::new(Vec::new()) }; }
    let mut copy = COPY.take();
    if copy.len() < m * DEPTH.min(k.1 - k.0) { copy = vec![0.0; m * DEPTH.min(k.1 - k.0)]; }
    let w = Shared(copy.as_mut_ptr());
    for (k0, k1) in cuts(k.0, k.1, DEPTH) {
        let d = k1 - k0;
        each(par, rows.len(), |i| unsafe {
            let (r0, r1) = rows[i];
            let x = w.at((r0 - c.0) * d, (r1 - r0) * d);
            for (x, j) in x.chunks_exact_mut(r1 - r0).zip(k0..k1) { x.copy_from_slice(std::slice::from_raw_parts(p.ptr(j * nf + r0), r1 - r0)); }
        });
        let part = |r0: usize, r1: usize| unsafe { MatRef::from_raw_parts(w.ptr((r0 - c.0) * d) as *const f64, r1 - r0, d, 1, (r1 - r0) as isize) };
        each(par, work.len(), |e| unsafe {
            let (j, i0) = work[e];
            let (c0, c1) = rows[j];
            let n = c1.min(c.1) - c0;
            let b = part(c0, c1).subrows(0, n).transpose();
            for &(r0, r1) in &rows[i0..(i0 + TASK).min(rows.len())] {
                let x = MatMut::from_raw_parts_mut(q.ptr((c0 - o) * ld + r0 - o), r1 - r0, n, 1, ld as isize);
                let a = part(r0, r1);
                if r0 > c0 { matmul(x, Accum::Add, a, b, -1.0, Par::Seq); continue; }
                let (x, y) = x.split_at_row_mut(n);
                tri_matmul(x, TriangularLower, Accum::Add, a.subrows(0, n), Rectangular, b, Rectangular, -1.0, Par::Seq);
                if r1 - r0 > n { matmul(y, Accum::Add, a.subrows(n, r1 - r0 - n), b, -1.0, Par::Seq); }
            }
        });
    }
    COPY.set(copy);
}
