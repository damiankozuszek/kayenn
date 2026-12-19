//! Vertices improved one after another, each with the positions its neighbours have by then – done on all cores with the
//! same result as on one: a vertex waits only for its neighbours that come earlier in the list, so the vertices fall into
//! levels and the vertices of one level do not touch each other.

use rayon::prelude::*;

/// The levels: places in the list. near(k, f) – calls f with the vertices that the k-th vertex of the list sees.
pub fn levels(list: &[u32], nv: usize, near: impl Fn(usize, &mut dyn FnMut(u32))) -> Vec<Vec<u32>> {
    let mut rank = vec![u32::MAX; nv];
    for (k, &v) in list.iter().enumerate() { rank[v as usize] = k as u32; }
    let mut lev = vec![0u32; list.len()];
    let mut out: Vec<Vec<u32>> = Vec::new();
    for k in 0..list.len() {
        let mut l = 0;
        near(k, &mut |u| { let r = rank[u as usize] as usize; if r < k { l = l.max(lev[r] + 1); } });
        lev[k] = l;
        if l as usize >= out.len() { out.resize(l as usize + 1, Vec::new()); }
        out[l as usize].push(k as u32);
    }
    out
}

/// One pass: p[v] = f(p, k) for the k-th vertex v of the list; returns the number of vertices moved.
pub fn pass<P: Copy + PartialEq + Send + Sync>(p: &mut [P], list: &[u32], lev: &[Vec<u32>], f: impl Fn(&[P], usize) -> P + Sync) -> usize {
    let mut moved = 0;
    for l in lev {
        if l.len() < 64 {
            for &k in l {
                let x = f(p, k as usize);
                let v = list[k as usize] as usize;
                if x != p[v] { p[v] = x; moved += 1; }
            }
            continue;
        }
        let new: Vec<P> = { let p = &*p; l.par_iter().with_min_len(32).map(|&k| f(p, k as usize)).collect() };
        for (&k, x) in l.iter().zip(new) {
            let v = list[k as usize] as usize;
            if x != p[v] { p[v] = x; moved += 1; }
        }
    }
    moved
}
