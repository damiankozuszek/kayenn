//! The curved surfaces of solids (cone / cylinder, sphere, torus, NURBS): evaluation, the nearest point, the
//! curvature.

use std::f64::consts::PI;
use crate::geom::*;
use crate::kd::Kd;

pub const TAU: f64 = 2.0 * PI;
const MAXP: usize = 10;                // the highest degree

pub struct Nurbs {
    pu: usize, pv: usize, ku: Vec<f64>, kv: Vec<f64>, nu: usize, nv: usize,
    c: Vec<[f64; 4]>,                 // homogeneous control points, c[j·nu + i]
    seeds: Vec<(V2, V3)>, seed_kd: Kd,
    per: [bool; 2], pole: [bool; 2], swapped: bool, pub scale: f64,
}

pub enum Surf {
    Plane(Frame),
    /// c + v·ax + (1 + k·v)(ra·cos u·e1 + rb·sin u·e2)
    Cone { c: V3, ax: V3, e1: V3, e2: V3, ra: f64, rb: f64, k: f64 },
    Sphere { c: V3, r: f64, f: Frame },
    Torus { c: V3, f: Frame, rr: f64, r: f64 },
    Nurbs(Box<Nurbs>),
}

/// The point and the derivatives up to the second order.
pub struct D2 { pub p: V3, pub u: V3, pub v: V3, pub uu: V3, pub uv: V3, pub vv: V3 }

/// The derivatives 0…2 of the non-zero basis functions at t (The NURBS Book, A2.3): the span and [d][j].
fn basis(p: usize, k: &[f64], n: usize, t: f64) -> (usize, [[f64; MAXP + 2]; 3]) {
    let mut s;
    if t >= k[n] {
        s = n - 1;
        while s > p && k[s] >= k[s + 1] { s -= 1; }
    } else {
        let (mut lo, mut hi) = (p, n);
        while hi - lo > 1 { let m = (lo + hi) / 2; if t < k[m] { hi = m } else { lo = m } }
        s = lo;
    }
    let mut nd = [[0.0f64; MAXP + 2]; MAXP + 2];
    nd[0][0] = 1.0;
    let (mut l, mut r) = ([0.0; MAXP + 2], [0.0; MAXP + 2]);
    let div = |x: f64, y: f64| if y != 0.0 { x / y } else { 0.0 };
    for j in 1..=p {
        l[j] = t - k[s + 1 - j];
        r[j] = k[s + j] - t;
        let mut sv = 0.0;
        for i in 0..j {
            nd[j][i] = r[i + 1] + l[j - i];
            let q = div(nd[i][j - 1], nd[j][i]);
            nd[i][j] = sv + r[i + 1] * q;
            sv = l[j - i] * q;
        }
        nd[j][j] = sv;
    }
    let mut d = [[0.0; MAXP + 2]; 3];
    for j in 0..=p { d[0][j] = nd[j][p]; }
    for rr in 0..=p {
        let (mut s1, mut s2) = (0usize, 1usize);
        let mut a = [[0.0; MAXP + 2]; 2];
        a[0][0] = 1.0;
        for kk in 1..=2.min(p) {
            let mut dd = 0.0;
            let rk = rr as isize - kk as isize;
            let pk = p - kk;
            if rr >= kk {
                a[s2][0] = div(a[s1][0], nd[pk + 1][rk as usize]);
                dd = a[s2][0] * nd[rk as usize][pk];
            }
            let j1 = if rk >= -1 { 1 } else { (-rk) as usize };
            let j2 = if rr as isize - 1 <= pk as isize { kk - 1 } else { p - rr };
            for j in j1..=j2 {
                let q = (rk + j as isize) as usize;
                a[s2][j] = div(a[s1][j] - a[s1][j - 1], nd[pk + 1][q]);
                dd += a[s2][j] * nd[q][pk];
            }
            if rr <= pk {
                a[s2][kk] = -div(a[s1][kk - 1], nd[pk + 1][rr]);
                dd += a[s2][kk] * nd[rr][pk];
            }
            d[kk][rr] = dd;
            std::mem::swap(&mut s1, &mut s2);
        }
    }
    let mut f = p as f64;
    for kk in 1..=2.min(p) {
        for j in 0..=p { d[kk][j] *= f; }
        f *= (p - kk) as f64;
    }
    (s, d)
}

impl Nurbs {
    pub fn new(pu: usize, pv: usize, ku: Vec<f64>, kv: Vec<f64>, c: Vec<[f64; 4]>) -> Result<Nurbs, String> {
        let bad = || "błędna powierzchnia NURBS".to_string();
        if pu < 1 || pv < 1 || pu > MAXP || pv > MAXP || ku.len() < 2 * pu + 2 || kv.len() < 2 * pv + 2 { return Err(bad()); }
        let (nu, nv) = (ku.len() - pu - 1, kv.len() - pv - 1);
        if c.len() != nu * nv || !(ku[nu] > ku[pu]) || !(kv[nv] > kv[pv]) { return Err(bad()); }
        if ku.windows(2).chain(kv.windows(2)).any(|w| w[1] < w[0]) { return Err(bad()); }
        if c.iter().any(|q| !(q[3] > 0.0) || q.iter().any(|x| !x.is_finite())) { return Err(bad()); }
        let mut bb = Bbox::empty();
        for q in &c { bb.add([q[0], q[1], q[2]]); }
        let mut s = Nurbs {
            pu, pv, ku, kv, nu, nv, c: c.iter().map(|q| [q[0] * q[3], q[1] * q[3], q[2] * q[3], q[3]]).collect(),
            seeds: vec![], seed_kd: Kd::new(vec![], vec![]), per: [false; 2], pole: [false; 2], swapped: false,
            scale: bb.diag().max(1e-12),
        };
        // the closed direction – u, the sides that are points – the ends of v
        let (cu, cv, pu0, pv0) = s.sides();
        let any = |p: [bool; 2]| p[0] || p[1];
        if (any(pu0) && !any(pv0)) || (cv && !cu && !any(pv0)) {
            let mut c2 = Vec::with_capacity(s.c.len());
            for i in 0..s.nu { for j in 0..s.nv { c2.push(s.c[j * s.nu + i]); } }
            s.c = c2;
            std::mem::swap(&mut s.pu, &mut s.pv);
            std::mem::swap(&mut s.ku, &mut s.kv);
            std::mem::swap(&mut s.nu, &mut s.nv);
            s.swapped = true;
        }
        let (cu, cv, _, pv1) = s.sides();
        s.per = [cu, cv && !any(pv1)];
        s.pole = pv1;
        let grid = |k: &[f64], p: usize, n: usize| -> Vec<f64> {
            let mut t: Vec<f64> = k[p..=n].to_vec();
            t.dedup();
            let m = (2 * p + 1).min((400 / t.len()).max(1));
            let mut g: Vec<f64> = t.windows(2)
                .flat_map(|w| { let (a, b) = (w[0], w[1]); (0..m).map(move |i| a + (b - a) * i as f64 / m as f64) }).collect();
            g.push(*t.last().unwrap());
            g
        };
        let (gu, gv) = (grid(&s.ku, s.pu, s.nu), grid(&s.kv, s.pv, s.nv));
        for &v in &gv { for &u in &gu { let p = s.d2(u, v).p; s.seeds.push(([u, v], p)); } }
        s.seed_kd = Kd::new(s.seeds.iter().map(|x| x.1).collect(), vec![0.0; s.seeds.len()]);
        Ok(s)
    }
    pub fn dom(&self) -> [f64; 4] { [self.ku[self.pu], self.ku[self.nu], self.kv[self.pv], self.kv[self.nv]] }
    /// (closed in u, closed in v, the u ends are points, the v ends are points)
    fn sides(&self) -> (bool, bool, [bool; 2], [bool; 2]) {
        let [u0, u1, v0, v1] = self.dom();
        let e = 1e-7 * self.scale;
        let n = 16;
        let (mut cu, mut cv, mut pu, mut pv) = (true, true, [true; 2], [true; 2]);
        let corner = [self.d2(u0, v0).p, self.d2(u1, v0).p, self.d2(u0, v1).p];
        for i in 0..=n {
            let t = i as f64 / n as f64;
            let (u, v) = (u0 + (u1 - u0) * t, v0 + (v1 - v0) * t);
            let (a, b) = (self.d2(u0, v).p, self.d2(u1, v).p);
            let (c, d) = (self.d2(u, v0).p, self.d2(u, v1).p);
            if dist(a, b) > e { cu = false; }
            if dist(c, d) > e { cv = false; }
            if dist(a, corner[0]) > e { pu[0] = false; }
            if dist(b, corner[1]) > e { pu[1] = false; }
            if dist(c, corner[0]) > e { pv[0] = false; }
            if dist(d, corner[2]) > e { pv[1] = false; }
        }
        (cu && !pu[0], cv && !pv[0], pu, pv)
    }
    fn d2(&self, u: f64, v: f64) -> D2 {
        let (su, bu) = basis(self.pu, &self.ku, self.nu, u);
        let (sv, bv) = basis(self.pv, &self.kv, self.nv, v);
        let mut a = [[0.0f64; 4]; 6];                   // S, u, v, uu, uv, vv
        for j in 0..=self.pv {
            let mut r = [[0.0f64; 4]; 3];
            for i in 0..=self.pu {
                let q = &self.c[(sv - self.pv + j) * self.nu + su - self.pu + i];
                for d in 0..3 { for x in 0..4 { r[d][x] += bu[d][i] * q[x]; } }
            }
            for x in 0..4 {
                a[0][x] += bv[0][j] * r[0][x];
                a[1][x] += bv[0][j] * r[1][x];
                a[2][x] += bv[1][j] * r[0][x];
                a[3][x] += bv[0][j] * r[2][x];
                a[4][x] += bv[1][j] * r[1][x];
                a[5][x] += bv[2][j] * r[0][x];
            }
        }
        let iw = 1.0 / a[0][3];
        let x3 = |q: &[f64; 4]| [q[0], q[1], q[2]];
        let p = mul(x3(&a[0]), iw);
        let du = mul(sub(x3(&a[1]), mul(p, a[1][3])), iw);
        let dv = mul(sub(x3(&a[2]), mul(p, a[2][3])), iw);
        let uu = mul(sub(sub(x3(&a[3]), mul(du, 2.0 * a[1][3])), mul(p, a[3][3])), iw);
        let uv = mul(sub(sub(sub(x3(&a[4]), mul(du, a[2][3])), mul(dv, a[1][3])), mul(p, a[4][3])), iw);
        let vv = mul(sub(sub(x3(&a[5]), mul(dv, 2.0 * a[2][3])), mul(p, a[5][3])), iw);
        D2 { p, u: du, v: dv, uu, uv, vv }
    }
}

impl Surf {
    /// kind, numbers: plane (c, n); cone (c, axis, major, ratio, dr/dz of the major radius); sphere (c, r); torus
    /// (c, axis, R, r); nurbs (pu, pv, the number of knots u, v, the knots, the control points x y z w – u faster).
    pub fn new(kind: &str, a: &[f64]) -> Result<Surf, String> {
        let need = |n: usize| -> Result<(), String> {
            if a.len() < n || a.iter().any(|x| !x.is_finite()) { Err("błędny opis powierzchni".into()) } else { Ok(()) }
        };
        let v3 = |i: usize| [a[i], a[i + 1], a[i + 2]];
        Ok(match kind {
            "plane" => { need(6)?; Surf::Plane(Frame::new(v3(0), v3(3))) }
            "cone" => {
                need(11)?;
                let (ax, mj) = (unit(v3(3)), v3(6));
                let ra = norm(mj);
                if !(ra > 0.0) || !(a[9] > 0.0) { return Err("błędny stożek".into()); }
                let e1 = mul(mj, 1.0 / ra);
                Surf::Cone { c: v3(0), ax, e1, e2: cross(ax, e1), ra, rb: ra * a[9], k: a[10] / ra }
            }
            "sphere" => { need(4)?; Surf::Sphere { c: v3(0), r: a[3].abs(), f: Frame::new(v3(0), [0.0, 0.0, 1.0]) } }
            "torus" => { need(8)?; Surf::Torus { c: v3(0), f: Frame::new(v3(0), v3(3)), rr: a[6], r: a[7].abs() } }
            "nurbs" => {
                need(4)?;
                let (pu, pv, nku, nkv) = (a[0] as usize, a[1] as usize, a[2] as usize, a[3] as usize);
                need(4 + nku + nkv)?;
                let c = a[4 + nku + nkv..].chunks_exact(4).map(|q| [q[0], q[1], q[2], q[3]]).collect();
                Surf::Nurbs(Box::new(Nurbs::new(pu, pv, a[4..4 + nku].to_vec(), a[4 + nku..4 + nku + nkv].to_vec(), c)?))
            }
            _ => return Err(format!("nieznana powierzchnia {kind}")),
        })
    }
    pub fn d2(&self, u: f64, v: f64) -> D2 {
        let z = [0.0; 3];
        let ((su, cu), (sv, cv)) = (u.sin_cos(), v.sin_cos());
        match self {
            Surf::Plane(f) => D2 { p: f.to3([u, v]), u: f.u, v: f.v, uu: z, uv: z, vv: z },
            Surf::Cone { c, ax, e1, e2, ra, rb, k } => {
                let g = 1.0 + k * v;
                let r = add(mul(*e1, ra * cu), mul(*e2, rb * su));
                let t = add(mul(*e1, -ra * su), mul(*e2, rb * cu));
                D2 { p: add(add(*c, mul(*ax, v)), mul(r, g)), u: mul(t, g), v: add(*ax, mul(r, *k)),
                     uu: mul(r, -g), uv: mul(t, *k), vv: z }
            }
            Surf::Sphere { c, r, f } => {
                let a = add(mul(f.u, cu), mul(f.v, su));
                let b = add(mul(f.u, -su), mul(f.v, cu));
                let d = add(mul(a, r * cv), mul(f.n, r * sv));
                D2 { p: add(*c, d), u: mul(b, r * cv), v: add(mul(a, -r * sv), mul(f.n, r * cv)),
                     uu: mul(a, -r * cv), uv: mul(b, -r * sv), vv: mul(d, -1.0) }
            }
            Surf::Torus { c, f, rr, r } => {
                let a = add(mul(f.u, cu), mul(f.v, su));
                let b = add(mul(f.u, -su), mul(f.v, cu));
                let g = rr + r * cv;
                D2 { p: add(*c, add(mul(a, g), mul(f.n, r * sv))), u: mul(b, g), v: add(mul(a, -r * sv), mul(f.n, r * cv)),
                     uu: mul(a, -g), uv: mul(b, -r * sv), vv: add(mul(a, -r * cv), mul(f.n, -r * sv)) }
            }
            Surf::Nurbs(n) => n.d2(u, v),
        }
    }
    /// The periods of the parameters (0 – not closed).
    pub fn periods(&self) -> V2 {
        match self {
            Surf::Plane(_) => [0.0, 0.0],
            Surf::Cone { .. } | Surf::Sphere { .. } => [TAU, 0.0],
            Surf::Torus { .. } => [TAU, TAU],
            Surf::Nurbs(n) => {
                let d = n.dom();
                [if n.per[0] { d[1] - d[0] } else { 0.0 }, if n.per[1] { d[3] - d[2] } else { 0.0 }]
            }
        }
    }
    /// The start of the period of the parameters.
    pub fn origin(&self) -> V2 { if let Surf::Nurbs(n) = self { let d = n.dom(); [d[0], d[2]] } else { [0.0, 0.0] } }
    /// The values of v (below, above) at which the surface is a point.
    pub fn poles(&self) -> [Option<f64>; 2] {
        match self {
            Surf::Cone { k, .. } if *k > 0.0 => [Some(-1.0 / k), None],
            Surf::Cone { k, .. } if *k < 0.0 => [None, Some(-1.0 / k)],
            Surf::Sphere { .. } => [Some(-PI / 2.0), Some(PI / 2.0)],
            Surf::Nurbs(n) => { let d = n.dom(); [n.pole[0].then_some(d[2]), n.pole[1].then_some(d[3])] }
            _ => [None, None],
        }
    }
    fn newton(&self, p: V3, mut q: V2, it: usize) -> (V2, bool) {
        let dom = if let Surf::Nurbs(n) = self { Some((n.dom(), n.per)) } else { None };
        let mut last = f64::INFINITY;
        for _ in 0..it {
            let d = self.d2(q[0], q[1]);
            let r = sub(p, d.p);
            let (a, b, c) = (dot(d.u, d.u), dot(d.u, d.v), dot(d.v, d.v));
            // the full Hessian when it is positive, else Gauss–Newton
            let (ha, hb, hc) = (a - dot(r, d.uu), b - dot(r, d.uv), c - dot(r, d.vv));
            let full = ha > 0.0 && hc > 0.0 && ha * hc - hb * hb > 1e-9 * a * c;
            let (a1, b1, c1) = if full { (ha, hb, hc) } else { (a, b, c) };
            let (g, h) = (dot(r, d.u), dot(r, d.v));
            let det = a1 * c1 - b1 * b1;
            let (du, dv) = if det.abs() > 1e-14 * a1 * c1 { ((g * c1 - h * b1) / det, (a1 * h - b1 * g) / det) }
                           else if c > 0.0 { (0.0, h / c) } else { (0.0, 0.0) };
            let mut st = [du, dv];
            let o = q;
            q = [q[0] + du, q[1] + dv];
            if let Some((m, per)) = dom {
                for k in 0..2 {
                    let (lo, hi) = (m[2 * k], m[2 * k + 1]);
                    if per[k] { q[k] = lo + (q[k] - lo).rem_euclid(hi - lo); }
                    else { q[k] = q[k].clamp(lo, hi); st[k] = q[k] - o[k]; }
                }
            }
            let step = norm(add(mul(d.u, st[0]), mul(d.v, st[1])));
            if step < 1e-12 * (1.0 + norm(p)) { return (q, true); }
            if step > 4.0 * last { return (q, false); }
            last = step;
        }
        (q, last < 1e-8 * (1.0 + norm(p)))
    }
    /// The parameters of the nearest point of the surface (the limits of a face are not considered).
    pub fn project(&self, p: V3, guess: Option<V2>) -> V2 {
        match self {
            Surf::Plane(f) => f.to2(p),
            Surf::Cone { c, ax, e1, e2, ra, rb, k } => {
                let d = sub(p, *c);
                let z = dot(d, *ax);
                let (x, y) = (dot(d, *e1), dot(d, *e2));
                let u = (y / rb).atan2(x / ra);
                let (s, co) = u.sin_cos();
                let re = (ra * co).hypot(rb * s);          // the radius at v = 0 in this direction, its slope k·re
                let q = [u, (z + k * re * (x.hypot(y) - re)) / (1.0 + (k * re).powi(2))];
                if (rb / ra - 1.0).abs() < 1e-12 { q } else { self.newton(p, q, 30).0 }
            }
            Surf::Sphere { c, f, .. } => {
                let d = sub(p, *c);
                let (x, y, z) = (dot(d, f.u), dot(d, f.v), dot(d, f.n));
                [y.atan2(x), z.atan2(x.hypot(y))]
            }
            Surf::Torus { c, f, rr, .. } => {
                let d = sub(p, *c);
                let (x, y, z) = (dot(d, f.u), dot(d, f.v), dot(d, f.n));
                [y.atan2(x), z.atan2(x.hypot(y) - rr)]
            }
            Surf::Nurbs(n) => {
                if let Some(g) = guess {
                    let (q, ok) = self.newton(p, g, 20);
                    if ok { return q; }
                }
                let (s, d0) = n.seed_kd.nearest(p).unwrap();
                let mut cand = vec![(d0, s)];
                n.seed_kd.within(p, d0 * 1.5 + 1e-9 * n.scale, &mut |i, d| if i != s && cand.len() < 400 { cand.push((d, i)); });
                cand.sort_by(|a, b| a.0.total_cmp(&b.0));
                let mut best = (f64::INFINITY, n.seeds[s as usize].0);
                for &(_, i) in cand.iter().take(6) {
                    let q = self.newton(p, n.seeds[i as usize].0, 40).0;
                    let d = dist(self.d2(q[0], q[1]).p, p);
                    if d < best.0 { best = (d, q); }
                    if d < 1e-9 * n.scale { break; }
                }
                best.1
            }
        }
    }
    pub fn at(&self, p: V3) -> V3 { let q = self.project(p, None); self.d2(q[0], q[1]).p }
    /// The unit normal du × dv (zero at a pole).
    pub fn normal(&self, q: V2) -> V3 {
        let d = self.d2(q[0], q[1]);
        let c = cross(d.u, d.v);
        if norm(c) > 1e-9 * norm(d.u) * norm(d.v) && norm(d.u) > 1e-12 * norm(d.v) { unit(c) } else { [0.0; 3] }
    }
    /// The parameters were swapped – du × dv is opposite to the one of the description.
    pub fn swapped(&self) -> bool { matches!(self, Surf::Nurbs(n) if n.swapped) }
    /// The smallest radius of curvature.
    pub fn radius(&self, q: V2) -> f64 {
        let d = self.d2(q[0], q[1]);
        let n = cross(d.u, d.v);
        let nn = norm(n);
        if !(nn > 1e-12 * norm(d.u) * norm(d.v)) { return f64::INFINITY; }
        let n = mul(n, 1.0 / nn);
        let (e, f, g) = (dot(d.u, d.u), dot(d.u, d.v), dot(d.v, d.v));
        let (l, m, o) = (dot(d.uu, n), dot(d.uv, n), dot(d.vv, n));
        let det = e * g - f * f;
        let mean = (e * o - 2.0 * f * m + g * l) / (2.0 * det);
        let gauss = (l * o - m * m) / det;
        let k = mean.abs() + (mean * mean - gauss).max(0.0).sqrt();
        if k > 1e-12 { 1.0 / k } else { f64::INFINITY }
    }
}

/// The element size a radius of curvature asks for: 30° per element, but not below 0.2 h while the chord is not
/// longer than the radius (60° per element); af < 1 – finer.
pub fn curv_size(r: f64, h: f64, af: f64) -> f64 { ((0.52 * r).max(r.min(0.2 * h)) * af).min(h) }
