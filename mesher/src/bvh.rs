//! A tree of bounding boxes: the boxes overlapping a box, the boxes a ray passes through.

use crate::geom::*;

const LEAF: usize = 6;
const NIL: u32 = u32::MAX;

struct Node { bb: Bbox, start: u32, end: u32, left: u32, right: u32 }

pub struct Bvh { bb: Vec<Bbox>, idx: Vec<u32>, nodes: Vec<Node> }

impl Bvh {
    pub fn new(bb: Vec<Bbox>) -> Bvh {
        let n = bb.len();
        let mut t = Bvh { bb, idx: (0..n as u32).collect(), nodes: Vec::new() };
        if n > 0 { t.build(0, n); }
        t
    }
    fn mid(&self, i: u32, k: usize) -> f64 { let b = &self.bb[i as usize]; b.lo[k] + b.hi[k] }
    fn build(&mut self, s: usize, e: usize) -> u32 {
        let mut bb = Bbox::empty();
        let mut cb = Bbox::empty();
        for &i in &self.idx[s..e] {
            let b = self.bb[i as usize];
            bb.add(b.lo);
            bb.add(b.hi);
            cb.add(add(b.lo, b.hi));
        }
        let id = self.nodes.len() as u32;
        self.nodes.push(Node { bb, start: s as u32, end: e as u32, left: NIL, right: NIL });
        if e - s > LEAF {
            let ax = (0..3).max_by(|&a, &b| (cb.hi[a] - cb.lo[a]).total_cmp(&(cb.hi[b] - cb.lo[b]))).unwrap();
            let m = (s + e) / 2;
            let mut v: Vec<u32> = self.idx[s..e].to_vec();
            v.select_nth_unstable_by(m - s, |&a, &b| self.mid(a, ax).total_cmp(&self.mid(b, ax)));
            self.idx[s..e].copy_from_slice(&v);
            let l = self.build(s, m);
            let r = self.build(m, e);
            self.nodes[id as usize].left = l;
            self.nodes[id as usize].right = r;
        }
        id
    }
    fn walk(&self, hit: &dyn Fn(&Bbox) -> bool, f: &mut dyn FnMut(u32) -> bool) {
        if self.nodes.is_empty() { return; }
        let mut st = vec![0u32];
        while let Some(i) = st.pop() {
            let n = &self.nodes[i as usize];
            if !hit(&n.bb) { continue; }
            if n.left == NIL {
                for &k in &self.idx[n.start as usize..n.end as usize] {
                    if hit(&self.bb[k as usize]) && !f(k) { return; }
                }
            } else {
                st.push(n.left);
                st.push(n.right);
            }
        }
    }
    /// Every box overlapping q; f returns false to stop.
    pub fn query(&self, q: &Bbox, f: &mut dyn FnMut(u32) -> bool) { self.walk(&|b| b.overlaps(q), f) }
    /// Every box the ray p + t·d (t ≥ 0) passes through; f returns false to stop.
    pub fn ray(&self, p: V3, d: V3, f: &mut dyn FnMut(u32) -> bool) {
        let hit = |b: &Bbox| -> bool {
            let (mut t0, mut t1) = (0.0f64, f64::INFINITY);
            for k in 0..3 {
                if d[k] == 0.0 {
                    if p[k] < b.lo[k] || p[k] > b.hi[k] { return false; }
                } else {
                    let (a, c) = ((b.lo[k] - p[k]) / d[k], (b.hi[k] - p[k]) / d[k]);
                    t0 = t0.max(a.min(c));
                    t1 = t1.min(a.max(c));
                }
            }
            t0 <= t1
        };
        self.walk(&hit, f)
    }
}
