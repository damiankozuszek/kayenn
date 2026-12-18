//! A static kd-tree of points with values: the graded minimum min(vᵢ + g·|p − xᵢ|) and range queries.

use crate::geom::*;

const LEAF: usize = 8;
const NONE: u32 = u32::MAX;

struct Node { lo: V3, hi: V3, minv: f64, start: u32, end: u32, left: u32, right: u32 }

pub struct Kd { pts: Vec<V3>, val: Vec<f64>, idx: Vec<u32>, nodes: Vec<Node> }

#[inline]
fn box_dist(p: V3, lo: V3, hi: V3) -> f64 {
    let mut s = 0.0;
    for k in 0..3 {
        let d = if p[k] < lo[k] { lo[k] - p[k] } else if p[k] > hi[k] { p[k] - hi[k] } else { 0.0 };
        s += d * d;
    }
    s.sqrt()
}

impl Kd {
    pub fn new(pts: Vec<V3>, val: Vec<f64>) -> Kd {
        let n = pts.len();
        let mut kd = Kd { pts, val, idx: (0..n as u32).collect(), nodes: Vec::new() };
        if n > 0 { kd.build(0, n); }
        kd
    }
    pub fn len(&self) -> usize { self.pts.len() }

    fn build(&mut self, s: usize, e: usize) -> u32 {
        let mut lo = [f64::INFINITY; 3];
        let mut hi = [f64::NEG_INFINITY; 3];
        let mut minv = f64::INFINITY;
        for &i in &self.idx[s..e] {
            let p = self.pts[i as usize];
            for k in 0..3 { lo[k] = lo[k].min(p[k]); hi[k] = hi[k].max(p[k]); }
            minv = minv.min(self.val[i as usize]);
        }
        let id = self.nodes.len() as u32;
        self.nodes.push(Node { lo, hi, minv, start: s as u32, end: e as u32, left: NONE, right: NONE });
        if e - s > LEAF {
            let ax = (0..3).max_by(|&a, &b| (hi[a] - lo[a]).partial_cmp(&(hi[b] - lo[b])).unwrap()).unwrap();
            let m = (s + e) / 2;
            let pts = &self.pts;
            self.idx[s..e].select_nth_unstable_by(m - s, |&a, &b| {
                pts[a as usize][ax].partial_cmp(&pts[b as usize][ax]).unwrap_or(std::cmp::Ordering::Equal)
            });
            let l = self.build(s, m);
            let r = self.build(m, e);
            self.nodes[id as usize].left = l;
            self.nodes[id as usize].right = r;
        }
        id
    }

    /// min(best, min over i of val[i] + g·|p − x_i|)
    pub fn min_graded(&self, p: V3, g: f64, best: f64) -> f64 {
        if self.nodes.is_empty() { return best; }
        let mut best = best;
        let mut stack = vec![0u32];
        while let Some(n) = stack.pop() {
            let nd = &self.nodes[n as usize];
            if nd.minv + g * box_dist(p, nd.lo, nd.hi) >= best { continue; }
            if nd.left == NONE {
                for &i in &self.idx[nd.start as usize..nd.end as usize] {
                    let v = self.val[i as usize] + g * dist(p, self.pts[i as usize]);
                    if v < best { best = v; }
                }
            } else {
                let (l, r) = (nd.left, nd.right);
                let dl = box_dist(p, self.nodes[l as usize].lo, self.nodes[l as usize].hi);
                let dr = box_dist(p, self.nodes[r as usize].lo, self.nodes[r as usize].hi);
                if dl < dr { stack.push(r); stack.push(l); } else { stack.push(l); stack.push(r); }
            }
        }
        best
    }

    /// Every point within the distance r of p: f(index, distance).
    pub fn within(&self, p: V3, r: f64, f: &mut impl FnMut(u32, f64)) {
        if self.nodes.is_empty() { return; }
        let mut stack = vec![0u32];
        while let Some(n) = stack.pop() {
            let nd = &self.nodes[n as usize];
            if box_dist(p, nd.lo, nd.hi) > r { continue; }
            if nd.left == NONE {
                for &i in &self.idx[nd.start as usize..nd.end as usize] {
                    let d = dist(p, self.pts[i as usize]);
                    if d <= r { f(i, d); }
                }
            } else {
                stack.push(nd.left);
                stack.push(nd.right);
            }
        }
    }

    /// The nearest point: (index, distance).
    pub fn nearest(&self, p: V3) -> Option<(u32, f64)> {
        if self.nodes.is_empty() { return None; }
        let mut best = (NONE, f64::INFINITY);
        let mut stack = vec![0u32];
        while let Some(n) = stack.pop() {
            let nd = &self.nodes[n as usize];
            if box_dist(p, nd.lo, nd.hi) >= best.1 { continue; }
            if nd.left == NONE {
                for &i in &self.idx[nd.start as usize..nd.end as usize] {
                    let d = dist(p, self.pts[i as usize]);
                    if d < best.1 { best = (i, d); }
                }
            } else {
                stack.push(nd.left);
                stack.push(nd.right);
            }
        }
        Some(best)
    }
}
