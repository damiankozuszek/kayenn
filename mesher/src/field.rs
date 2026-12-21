//! Loads on parts of plates: a polygon (flat, also concave) with a load linear over it, laid on the elements of the plate
//! along a direction. The nodal forces are the exact integrals over the common part – the mesh needs no edges there.

use crate::fem::shell_nodes;
use crate::geom::V3;
use rayon::prelude::*;

type P2 = [f64; 2];
fn dot(a: &V3, b: &V3) -> f64 { a[0] * b[0] + a[1] * b[1] + a[2] * b[2] }
fn cross(a: &V3, b: &V3) -> V3 { [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]] }
fn area(a: &P2, b: &P2, c: &P2) -> f64 { 0.5 * ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) }

/// A simple polygon cut into triangles (ear clipping), all counter-clockwise.
fn triangles(p: &[P2]) -> Vec<[P2; 3]> {
    let n = p.len();
    let s: f64 = (0..n).map(|i| { let (a, b) = (p[i], p[(i + 1) % n]); a[0] * b[1] - b[0] * a[1] }).sum();
    let mut v: Vec<P2> = p.to_vec();
    if s < 0.0 { v.reverse(); }
    let eps = 1e-12 * s.abs();
    let mut out = Vec::new();
    while v.len() > 3 {
        let n = v.len();
        let ear = (0..n).find(|&i| {
            let (a, b, c) = (v[(i + n - 1) % n], v[i], v[(i + 1) % n]);
            area(&a, &b, &c) > eps && v.iter().all(|q| *q == a || *q == b || *q == c
                || area(&a, &b, q) < -eps || area(&b, &c, q) < -eps || area(&c, &a, q) < -eps)
        });
        // no ear: a flat corner is left out
        let i = ear.unwrap_or_else(|| (0..n).min_by(|&i, &j| {
            let f = |i: usize| area(&v[(i + n - 1) % n], &v[i], &v[(i + 1) % n]).abs();
            f(i).total_cmp(&f(j))
        }).unwrap());
        if ear.is_some() { out.push([v[(i + n - 1) % n], v[i], v[(i + 1) % n]]); }
        v.remove(i);
    }
    if v.len() == 3 && area(&v[0], &v[1], &v[2]) > eps { out.push([v[0], v[1], v[2]]); }
    out
}

/// The part of a convex polygon inside a counter-clockwise triangle.
fn clip(mut p: Vec<P2>, t: &[P2; 3]) -> Vec<P2> {
    for k in 0..3 {
        let (a, b) = (t[k], t[(k + 1) % 3]);
        let mut o = Vec::with_capacity(p.len() + 2);
        for i in 0..p.len() {
            let (q, r) = (p[i], p[(i + 1) % p.len()]);
            let (dq, dr) = (area(&a, &b, &q), area(&a, &b, &r));
            if dq >= 0.0 { o.push(q); }
            if (dq >= 0.0) != (dr >= 0.0) { let s = dq / (dq - dr); o.push([q[0] + s * (r[0] - q[0]), q[1] + s * (r[1] - q[1])]); }
        }
        p = o;
        if p.len() < 3 { return Vec::new(); }
    }
    p
}

/// The load of one polygon: poly – its corners, dir – the direction it is laid along (the load is per area seen along it),
/// v – the load [kN/m²] at p0, dv – its change over the vector g (linear), 0 – constant.
pub struct Area { pub poly: Vec<V3>, pub dir: V3, pub v: V3, pub p0: V3, pub g: V3, pub dv: V3 }

/// The nodal forces (3 per node) on the elements sn.
pub fn forces(x: &[V3], sn: &[[u32; 4]], a: &Area) -> Vec<V3> {
    let mut f = vec![[0.0; 3]; x.len()];
    let l = dot(&a.dir, &a.dir).sqrt();
    if l == 0.0 || a.poly.len() < 3 { return f; }
    let n = a.dir.map(|c| c / l);
    let h: V3 = if n[0].abs() < 0.6 { [1.0, 0.0, 0.0] } else { [0.0, 1.0, 0.0] };
    let e = cross(&n, &h);
    let el = dot(&e, &e).sqrt();
    let u = e.map(|c| c / el);
    let w = cross(&n, &u);
    let o = a.poly[0];
    let flat = |p: &V3| -> P2 { let d = [p[0] - o[0], p[1] - o[1], p[2] - o[2]]; [dot(&d, &u), dot(&d, &w)] };
    let tri = triangles(&a.poly.iter().map(flat).collect::<Vec<_>>());
    let bb = |p: &[P2]| p.iter().fold([f64::MAX, f64::MAX, f64::MIN, f64::MIN], |b, q| [b[0].min(q[0]), b[1].min(q[1]), b[2].max(q[0]), b[3].max(q[1])]);
    let tb: Vec<[f64; 4]> = tri.iter().map(|t| bb(t)).collect();
    let g2 = dot(&a.g, &a.g);
    let part: Vec<(usize, [V3; 4])> = sn.par_iter().enumerate().filter_map(|(e, nd)| {
        let nd = shell_nodes(nd);
        let q: Vec<P2> = nd.iter().map(|&i| flat(&x[i as usize])).collect();
        let b = bb(&q);
        let mut r = [[0.0; 3]; 4];
        let mut any = false;
        // a quadrilateral – both ways of cutting it into triangles, half of each
        let cuts: &[([usize; 3], f64)] = if nd.len() == 3 { &[([0, 1, 2], 1.0)] } else { &[([0, 1, 2], 0.5), ([0, 2, 3], 0.5), ([0, 1, 3], 0.5), ([1, 2, 3], 0.5)] };
        for (k, half) in cuts {
            let c = k.map(|i| q[i]);
            let ca = area(&c[0], &c[1], &c[2]);
            if ca.abs() < 1e-14 { continue; }
            for (t, tb) in tri.iter().zip(&tb) {
                if b[0] > tb[2] || b[2] < tb[0] || b[1] > tb[3] || b[3] < tb[1] { continue; }
                let p = clip(c.to_vec(), t);
                for i in 1..p.len().saturating_sub(1) {
                    let s = [p[0], p[i], p[i + 1]];
                    let sa = area(&s[0], &s[1], &s[2]).abs();
                    if sa == 0.0 { continue; }
                    for m in 0..3 {                              // the midpoints of the sides – exact for a square
                        let (g, h) = (s[m], s[(m + 1) % 3]);
                        let mp = [0.5 * (g[0] + h[0]), 0.5 * (g[1] + h[1])];
                        let sh = [area(&mp, &c[1], &c[2]) / ca, area(&c[0], &mp, &c[2]) / ca, area(&c[0], &c[1], &mp) / ca];
                        let mut lam = 0.0;
                        if g2 > 0.0 {
                            for j in 0..3 { let y = x[nd[k[j]] as usize]; lam += sh[j] * dot(&[y[0] - a.p0[0], y[1] - a.p0[1], y[2] - a.p0[2]], &a.g); }
                            lam /= g2;
                        }
                        for j in 0..3 { for d in 0..3 { r[k[j]][d] += half * sa / 3.0 * sh[j] * (a.v[d] + lam * a.dv[d]); } }
                        any = true;
                    }
                }
            }
        }
        any.then_some((e, r))
    }).collect();
    for (e, r) in part { for (k, &i) in shell_nodes(&sn[e]).iter().enumerate() { for d in 0..3 { f[i as usize][d] += r[k][d]; } } }
    f
}

/// The shares of the nodes of the element nearest to every point (see fempy::point_load).
pub fn shares(x: &[V3], sn: &[[u32; 4]], pts: &[V3], tol: f64) -> (Vec<[u32; 4]>, Vec<[f64; 4]>) {
    let bb: Vec<(V3, V3)> = sn.iter().map(|n| shell_nodes(n).iter().fold(([f64::MAX; 3], [f64::MIN; 3]), |(lo, hi), &i| {
        let q = x[i as usize];
        (std::array::from_fn(|c| lo[c].min(q[c])), std::array::from_fn(|c| hi[c].max(q[c])))
    })).collect();
    pts.par_iter().map(|p| {
        let mut best = (f64::MAX, [u32::MAX; 4], [0.0; 4]);
        for (e, nd) in sn.iter().enumerate() {
            let (lo, hi) = &bb[e];
            if (0..3).any(|c| p[c] < lo[c] - tol || p[c] > hi[c] + tol) { continue; }
            let nd = shell_nodes(nd);
            let cuts: &[[usize; 3]] = if nd.len() == 3 { &[[0, 1, 2]] } else { &[[0, 1, 2], [0, 2, 3], [0, 1, 3], [1, 2, 3]] };
            // each way of cutting a quadrilateral – the triangle the point lies in
            for pair in cuts.chunks(2) {
                for k in pair {
                    let c = k.map(|i| x[nd[i] as usize]);
                    let d = |a: &V3, b: &V3| -> V3 { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] };
                    let (u, v, w) = (d(&c[1], &c[0]), d(&c[2], &c[0]), d(p, &c[0]));
                    let (uu, uv, vv, wu, wv) = (dot(&u, &u), dot(&u, &v), dot(&v, &v), dot(&w, &u), dot(&w, &v));
                    let det = uu * vv - uv * uv;
                    if det <= 1e-28 { continue; }
                    let (a, b) = ((wu * vv - wv * uv) / det, (wv * uu - wu * uv) / det);
                    // outside the triangle – moved to its nearest corner or side
                    let mut s = [(1.0 - a - b).max(0.0), a.max(0.0), b.max(0.0)];
                    let t: f64 = s.iter().sum();
                    s = s.map(|q| q / t);
                    let r: V3 = std::array::from_fn(|i| s[0] * c[0][i] + s[1] * c[1][i] + s[2] * c[2][i] - p[i]);
                    let far = dot(&r, &r).sqrt();
                    if far < best.0 - 1e-12 {
                        let (mut n, mut q) = ([u32::MAX; 4], [0.0; 4]);
                        for (i, &j) in nd.iter().enumerate() { n[i] = j; }
                        for j in 0..3 { q[k[j]] = s[j]; }
                        best = (far, n, q);
                    }
                }
            }
        }
        if best.0 <= tol { (best.1, best.2) } else { ([u32::MAX; 4], [0.0; 4]) }
    }).unzip()
}
