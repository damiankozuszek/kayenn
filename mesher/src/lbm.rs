//! Wind flow around buildings: large eddy simulation with the lattice Boltzmann method (D3Q27, cumulants relaxed to the
//! equilibrium above the second order – Geier et al. 2015, a small Smagorinsky viscosity) on nested boxes of cells, every
//! next one twice finer (volumetric coupling, mass and momentum kept – Rohde et al. 2006). The walls are triangles of any
//! position, also thin ones with air on both sides (interpolated bounce-back – Bouzidi et al. 2001) with the logarithmic
//! law of a rough wall; the ground z = 0 – the roughness of the terrain. The wind blows along +x.
//! Lattice units of a level: its cell and its time step; the populations are stored after the collision, less their weights.

use crate::geom::CANCEL;
use rayon::prelude::*;
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};

pub const Q: usize = 27;
const L: usize = 8;
const NONE: u32 = u32::MAX;
pub type P3 = [f64; 3];

const DIR: [[i64; 3]; Q] = { let mut d = [[0; 3]; Q]; let mut q = 0; while q < Q {
    d[q] = [(q % 3) as i64 - 1, (q / 3 % 3) as i64 - 1, (q / 9) as i64 - 1]; q += 1; } d };
const W: [f32; Q] = { let mut w = [0.0; Q]; let mut q = 0; while q < Q {
    let c = DIR[q];
    w[q] = [8.0f32 / 27.0, 2.0 / 27.0, 1.0 / 54.0, 1.0 / 216.0][(c[0] * c[0] + c[1] * c[1] + c[2] * c[2]) as usize]; q += 1; } w };
#[inline(always)]
pub fn dir(q: usize) -> [i64; 3] { DIR[q] }
#[inline(always)]
pub fn weight(q: usize) -> f32 { W[q] }

// ------------------------------------------------------------------ eight numbers at once
#[derive(Clone, Copy)]
#[repr(align(32))]
struct V([f32; L]);
macro_rules! op { ($t:ident, $f:ident, $o:tt) => { impl std::ops::$t for V { type Output = V;
    #[inline(always)] fn $f(self, b: V) -> V { let mut r = [0f32; L]; for i in 0..L { r[i] = self.0[i] $o b.0[i]; } V(r) } } } }
op!(Add, add, +);
op!(Sub, sub, -);
op!(Mul, mul, *);
op!(Div, div, /);
#[inline(always)]
fn v(x: f32) -> V { V([x; L]) }
impl V {
    #[inline(always)] fn sqrt(self) -> V { let mut r = self.0; for x in &mut r { *x = x.sqrt(); } V(r) }
}

/// The collision of eight cells: f – the arrived populations less the weights → after the collision; tau0 – the relaxation time
/// of the molecular viscosity, cs – 18·√2·Cs².
#[inline(always)]
fn collide(f: &mut [V; Q], tau0: V, cs: V) {
    // the moments up to the second order, summed along x, y, z
    let mut a = [[v(0.0); 3]; 9];
    for (k, a) in a.iter_mut().enumerate() {
        let (m, o, p) = (f[3 * k], f[3 * k + 1], f[3 * k + 2]);
        let s = m + p;
        *a = [s + o, p - m, s];
    }
    let mut b = [[v(0.0); 6]; 3];                         // per z: 1, x, y, xx, xy, yy
    for (k, b) in b.iter_mut().enumerate() {
        let (m, o, p) = (a[3 * k], a[3 * k + 1], a[3 * k + 2]);
        let s = m[0] + p[0];
        *b = [s + o[0], m[1] + o[1] + p[1], p[0] - m[0], m[2] + o[2] + p[2], p[1] - m[1], s];
    }
    let [m, o, p] = b;
    let third = v(1.0 / 3.0);
    let rho = v(1.0) + (m[0] + o[0] + p[0]);
    let ir = v(1.0) / rho;
    let (jx, jy, jz) = (m[1] + o[1] + p[1], m[2] + o[2] + p[2], p[0] - m[0]);
    let (ux, uy, uz) = (jx * ir, jy * ir, jz * ir);
    // central second moments
    let kxx = m[3] + o[3] + p[3] + third - jx * ux;
    let kyy = m[5] + o[5] + p[5] + third - jy * uy;
    let kzz = m[0] + p[0] + third - jz * uz;
    let kxy = m[4] + o[4] + p[4] - jx * uy;
    let kxz = p[1] - m[1] - jx * uz;
    let kyz = p[2] - m[2] - jy * uz;
    let tr = (kxx + kyy + kzz) * third;
    let (dx, dy, dz) = (kxx - tr, kyy - tr, kzz - tr);
    let qq = (dx * dx + dy * dy + dz * dz + v(2.0) * (kxy * kxy + kxz * kxz + kyz * kyz)).sqrt();
    let tau = v(0.5) * (tau0 + (tau0 * tau0 + cs * qq * ir).sqrt());
    let g = v(1.0) - v(1.0) / tau;
    let e = rho * third;                                  // (the trace – to the equilibrium: a large bulk viscosity)
    let (xx, yy, zz, xy, xz, yz) = (e + g * dx, e + g * dy, e + g * dz, g * kxy, g * kxz, g * kyz);
    // the central moments of a Gaussian of these second moments (all higher cumulants zero)
    let two = v(2.0);
    let z0 = v(0.0);
    let mut c = [z0; Q];                                  // the moment x^a y^b z^c at a + 3b + 9c
    c[0] = rho;
    c[2] = xx;
    c[6] = yy;
    c[18] = zz;
    c[4] = xy;
    c[10] = xz;
    c[12] = yz;
    c[8] = (xx * yy + two * xy * xy) * ir;
    c[20] = (xx * zz + two * xz * xz) * ir;
    c[24] = (yy * zz + two * yz * yz) * ir;
    c[14] = (xx * yz + two * xy * xz) * ir;
    c[16] = (yy * xz + two * xy * yz) * ir;
    c[22] = (zz * xy + two * xz * yz) * ir;
    c[26] = (xx * yy * zz + two * (xx * yz * yz + yy * xz * xz + zz * xy * xy) + v(8.0) * xy * xz * yz) * ir * ir;
    // back to the populations: a line of three central moments → three populations
    let half = v(0.5);
    macro_rules! back { ($u:expr, $s:expr, $i:expr) => {{
        let (u, s, i) = ($u, $s, $i);
        let (k0, k1, k2) = (c[i], c[i + s], c[i + 2 * s]);
        let r = k0 * u * u + two * u * k1 + k2;
        let t = k0 * u + k1;
        c[i] = half * (r - t);
        c[i + s] = k0 - r;
        c[i + 2 * s] = half * (r + t);
    }} }
    for i in 0..9 { back!(uz, 9, i); }
    for z in 0..3 { for x in 0..3 { back!(uy, 3, 9 * z + x); } }
    for i in 0..9 { back!(ux, 1, 3 * i); }
    for q in 0..Q { f[q] = c[q] - v(weight(q)); }
}

pub struct Level {
    pub n: [usize; 3],              // cells with the ghost ones
    pub g: [usize; 3],              // the ghost layers at the low side of x, y, z (at the high side the same; the ground – one, unused)
    pub lo: P3,                     // the corner of the first proper cell [m]
    pub dx: f64,
    f: Vec<f32>,
    h: Vec<f32>,
    tau0: f32,
    sponge: Vec<f32>,               // the relaxation time along x (0-level: grows at the outlet)
    hole: Option<[[usize; 2]; 3]>,  // the cells under the finer level (indices with ghosts)
    walls: Vec<Wall>,
    wall_of: Vec<u32>,              // rows (y, z) → the first wall cell of the row (sorted by cell)
}

/// The nearest a wall may lie to the centre of a cell (parts of the link) in the exchange of momentum. A cell nearly on a wall has half of its
/// volume inside: it takes the whole of the wind blowing at the wall and lets out too little – mean pressures twice the stagnation pressure.
const NEAR: f32 = 0.5;

/// A cell beside a wall: q – the part of the link up to the wall (> 1 none), t – its triangle (NONE – the ground).
#[derive(Clone)]
pub struct Wall { pub cell: u32, pub dead: bool, stick: bool, pub q: [f32; Q], pub t: [u32; Q], uw: [[f32; 3]; Q] }

/// The angles of the table of the forces of a bar.
pub const TURN: usize = 64;

/// The bars thinner than the cells: pieces whose drag slows the air down (the forces of a body put in the cells round it).
#[derive(Default)]
pub struct Rods {
    pub cells: Vec<u32>,             // the cells of the finest level near any bar
    pub first: Vec<u32>,             // of every piece: its places in at, w
    pub at: Vec<u32>,                // the places in cells
    pub w: Vec<f32>,                 // the weights of the cells (their sum 1)
    pub axes: Vec<[f32; 6]>,         // y and z of the section
    pub drag: Vec<[f32; 2]>,         // TURN angles of the wind from y to z per piece: the force along y and z for a unit velocity
}

pub struct Flow {
    pub rods: Rods,
    pub lev: Vec<Level>,
    nrm: Vec<[f32; 3]>,             // the normals of the triangles
    pub tri: Vec<[P3; 3]>,
    cs: f32,
    z0: f64,
    z0w: f64,
    prof: Vec<f32>,                 // the mean velocity at the inlet at every height of the level 0 (lattice)
    sigs: Vec<Vec<f32>>,            // the deviation of the gusts at the heights of the cells of every level
    modes: Vec<Vec<[f32; 7]>>,      // the waves of every level: k [1/cell of the level], the amplitude, the phase
    turb: Vec<[Vec<[f32; 3]>; 2]>,
    pub step: u64,
    pub samples: u64,
    sum: Vec<f64>,                  // of the finest level: ρ − 1, u, |u|², (ρ − 1)² per cell
    pub hist: Vec<f32>,             // the density at the wall cells of the finest level, averages of blocks of steps
    pub hist_every: u32,
    block: (Vec<f64>, u32),
    pub far: [[usize; 2]; 3],        // the undisturbed air: a box of cells of the level 0 – the mean of its ρ − 1 (far_sum)
    far_sum: f64,
}

const TURB_EVERY: u64 = 8;

struct Ptr(*mut f32);
unsafe impl Sync for Ptr {}
unsafe impl Send for Ptr {}
impl Ptr { #[inline(always)] fn at(&self) -> *mut f32 { self.0 } }

impl Level {
    pub fn walls(&self) -> &[Wall] { &self.walls }
    pub fn cells(&self) -> usize { self.n[0] * self.n[1] * self.n[2] }
    #[inline(always)]
    pub fn id(&self, i: usize, j: usize, k: usize) -> usize { i + self.n[0] * (j + self.n[1] * k) }
    /// The proper cells of an axis.
    fn range(&self, a: usize) -> std::ops::Range<usize> { self.g[a]..self.n[a] - self.g[a] }
    pub fn centre(&self, i: usize, j: usize, k: usize) -> P3 {
        let c = [i, j, k];
        std::array::from_fn(|a| self.lo[a] + (c[a] as f64 - self.g[a] as f64 + 0.5) * self.dx)
    }
    /// The place of a population: the 27 of a row of cells lie together.
    #[inline(always)]
    pub fn at(&self, q: usize, c: usize) -> usize { let x = self.n[0]; c / x * (Q * x) + q * x + c % x }
    /// The same step in the array of the populations.
    fn jump(&self, q: usize) -> isize {
        let c = dir(q);
        c[0] as isize + (Q * self.n[0]) as isize * (c[1] as isize + self.n[1] as isize * c[2] as isize)
    }
    fn shift(&self, q: usize) -> isize {
        let c = dir(q);
        c[0] as isize + self.n[0] as isize * (c[1] as isize + self.n[1] as isize * c[2] as isize)
    }
    /// One time step of the proper cells outside the hole.
    fn advance(&mut self, cs: f32, z0: f64, z0w: f64, nrm: &[[f32; 3]]) {
        self.wall_velocity(z0, z0w, nrm);
        let n = self.n;
        let sh: [isize; Q] = std::array::from_fn(|q| self.jump(q));
        let (rx, ry, rz) = (self.range(0), self.range(1), self.range(2));
        let dst = Ptr(self.h.as_mut_ptr());
        let me: &Level = self;
        rz.into_par_iter().for_each(|k| for j in ry.clone() {
            let row = j + n[1] * k;
            let mut seg = [[rx.start, rx.end], [0, 0]];
            if let Some(h) = &me.hole {
                if (h[1][0]..h[1][1]).contains(&j) && (h[2][0]..h[2][1]).contains(&k) {
                    seg = [[rx.start, h[0][0]], [h[0][1], rx.end]];
                }
            }
            let w = &me.walls[me.wall_of[row] as usize..me.wall_of[row + 1] as usize];
            for s in seg {
                if s[1] > s[0] {
                    // SAFETY: every row writes its own cells of the second array; the sources lie within the ghosts
                    unsafe { me.row(dst.at(), row, s[0], s[1], &sh, cs, w) }
                }
            }
        });
        std::mem::swap(&mut self.f, &mut self.h);
    }
    #[allow(clippy::too_many_arguments)]
    unsafe fn row(&self, dst: *mut f32, row: usize, a: usize, b: usize, sh: &[isize; Q], cs: f32, w: &[Wall]) {
        #[cfg(target_arch = "x86_64")]
        {
            #[target_feature(enable = "avx2,fma")]
            #[allow(clippy::too_many_arguments)]
            unsafe fn fast(s: &Level, dst: *mut f32, row: usize, a: usize, b: usize, sh: &[isize; Q], cs: f32, w: &[Wall]) {
                s.row_any(dst, row, a, b, sh, cs, w)
            }
            if is_x86_feature_detected!("avx2") && is_x86_feature_detected!("fma") {
                return fast(self, dst, row, a, b, sh, cs, w);
            }
        }
        self.row_any(dst, row, a, b, sh, cs, w)
    }
    #[inline(always)]
    #[allow(clippy::too_many_arguments)]
    unsafe fn row_any(&self, dst: *mut f32, row: usize, a: usize, b: usize, sh: &[isize; Q], cs: f32, w: &[Wall]) {
        let nx = self.n[0];
        let base = nx * row;
        let src = self.f.as_ptr().add(base * Q);
        let dst = dst.add(base * Q);
        let mut wi = 0;
        while wi < w.len() && (w[wi].cell as usize) < base + a { wi += 1; }
        let mut x = a;
        while x < b {
            let r = (b - x).min(L);
            let c0 = base + x;
            let mut f = [v(0.0); Q];
            for q in 0..Q {
                let p = src.offset((q * nx + x) as isize - sh[q]);
                f[q] = V(std::ptr::read_unaligned(p as *const [f32; L]));      // (at the end of a row – some more, unused)
            }
            let first = wi;
            while wi < w.len() && (w[wi].cell as usize) < c0 + r {
                let (wl, i) = (&w[wi], w[wi].cell as usize - c0);
                if !wl.dead { self.bounce(wl, &mut f, i, x + i, base * Q); }
                wi += 1;
            }
            let mut tau = [self.tau0; L];
            if !self.sponge.is_empty() { tau[..r].copy_from_slice(&self.sponge[x..x + r]); }
            collide(&mut f, V(tau), v(cs));
            for wl in &w[first..wi] {
                if wl.dead { for g in f.iter_mut() { g.0[wl.cell as usize - c0] = 0.0; } }
            }
            for q in 0..Q {
                let p = dst.add(q * nx + x);
                let mut t = f[q].0;
                if r < L {
                    let old = std::ptr::read_unaligned(p as *const [f32; L]);
                    for i in 0..L { t[i] = if i < r { t[i] } else { old[i] }; }
                }
                std::ptr::write_unaligned(p as *mut [f32; L], t);
            }
            x += r;
        }
    }
    /// The populations coming back from the walls (Bouzidi's linear interpolation, the velocity of the wall uw).
    #[inline(always)]
    unsafe fn bounce(&self, w: &Wall, f: &mut [V; Q], i: usize, x: usize, base: usize) {
        let at = |q: usize| base + q * self.n[0] + x;
        let f0 = |p: usize| unsafe { *self.f.get_unchecked(p) };
        for q in 0..Q {
            let d = w.q[q];
            if d > 1.0 { continue; }
            let o = Q - 1 - q;                            // q – towards the wall, o – back from it
            let e = dir(q);
            let u = &w.uw[q];
            let cu = 6.0 * weight(q) * (e[0] as f32 * u[0] + e[1] as f32 * u[1] + e[2] as f32 * u[2]);
            let d = if w.q[o] <= 1.0 { 0.5 } else { d.max(NEAR) };
            f[o].0[i] = (f0(at(q)) + (2.0 * d - 1.0) * f0(at(o)) - cu) / (2.0 * d);
        }
    }
    /// The slip of the walls: such a velocity of the wall that the stress is that of the logarithmic law (the exchange of
    /// momentum at a wall takes ρ(u − uw)/3 off a cell beside it).
    fn wall_velocity(&mut self, z0: f64, z0w: f64, nrm: &[[f32; 3]]) {
        let (nx, dx) = (self.n[0], self.dx);
        let f = &self.f;
        self.walls.par_iter_mut().with_min_len(256).for_each(|w| {
            if w.dead { return; }
            let c = w.cell as usize;
            let at = c / nx * (Q * nx) + c % nx;
            let a = sums(&std::array::from_fn(|q| f[at + q * nx]));
            let u = [a[1], a[2], a[3]];
            let mut last = (NONE - 1, [0.0f32; 3]);
            for q in 0..Q {
                if w.q[q] > 1.0 { continue; }
                if last.0 != w.t[q] {
                    let ground = w.t[q] == NONE;
                    let n = if ground { [0.0, 0.0, 1.0] } else { nrm[w.t[q] as usize] };
                    let un = u[0] * n[0] + u[1] * n[1] + u[2] * n[2];
                    let t: [f32; 3] = std::array::from_fn(|a| u[a] - un * n[a]);
                    let s = (t[0] * t[0] + t[1] * t[1] + t[2] * t[2]).sqrt();
                    let c = dir(q);
                    let d = (w.q[q].max(NEAR) * (c[0] as f32 * n[0] + c[1] as f32 * n[1] + c[2] as f32 * n[2]).abs()).max(0.1) as f64 * dx;
                    let z = if ground { z0 } else { z0w };
                    let cf = (0.4 / (d / z + 1.0).ln()).powi(2) as f32;
                    let k = if w.stick && !ground { 0.0 } else { 1.0 - (3.0 * cf * s).min(1.0) };
                    last = (w.t[q], t.map(|x| x * k));
                }
                w.uw[q] = last.1;
            }
        });
    }
    /// ρ − 1 and the velocity of a cell.
    pub fn macros(&self, c: usize) -> [f32; 4] {
        let at = self.at(0, c);
        let f = &self.f[at..at + 26 * self.n[0] + 1];
        sums(&std::array::from_fn(|q| f[q * self.n[0]]))
    }
}

/// ρ − 1 and the velocity of the populations of a cell.
#[inline(always)]
fn sums(f: &[f32; Q]) -> [f32; 4] {
    let l: [[f32; 2]; 9] = std::array::from_fn(|k| [f[3 * k] + f[3 * k + 1] + f[3 * k + 2], f[3 * k + 2] - f[3 * k]]);
    let r = l.iter().map(|a| a[0]).sum::<f32>();
    let i = 1.0 / (1.0 + r);
    [r, l.iter().map(|a| a[1]).sum::<f32>() * i, (l[2][0] + l[5][0] + l[8][0] - l[0][0] - l[3][0] - l[6][0]) * i,
     (l[6][0] + l[7][0] + l[8][0] - l[0][0] - l[1][0] - l[2][0]) * i]
}

pub fn feq(q: usize, r: f32, u: [f32; 3]) -> f32 {
    // the product form of the equilibrium, less the weight; r = ρ − 1
    let c = dir(q);
    let p = |a: usize| { let x = u[a]; let s = 1.0 / 3.0 + x * x; match c[a] { 0 => 1.0 - s, e => 0.5 * (s + e as f32 * x) } };
    (1.0 + r) * p(0) * p(1) * p(2) - weight(q)
}

pub struct Setup {
    pub dx: f64,                      // the cell of the level 0 [m]
    pub lo: P3,                       // the corner of the domain
    pub n: [usize; 3],                // its cells
    pub boxes: Vec<[[usize; 2]; 3]>,  // the finer levels: cells of the coarser one [from, to) – z from 0
    pub tri: Vec<[P3; 3]>,
    pub grow: f64,                    // the gaps between the walls closed when looking for the inside of a building [m]
    pub prof: Vec<f32>,
    pub sig: Vec<f32>,
    pub modes: Vec<Vec<[f32; 7]>>,
    pub nu: f64,                      // the viscosity in cells of the level 0
    pub smag: f64,
    pub z0: f64,
    pub z0w: f64,
    pub sponge: usize,                // the cells of the layer at the outlet damping the waves
}

impl Flow {
    pub fn new(s: Setup) -> Result<Flow, String> {
        let mut lev: Vec<Level> = Vec::new();
        let mut lo = s.lo;
        let mut dx = s.dx;
        let mut n = s.n;
        let mut nu = s.nu;
        for l in 0..=s.boxes.len() {
            if l > 0 {
                let b = s.boxes[l - 1];
                if b[2][0] != 0 || (0..3).any(|a| b[a][1] <= b[a][0] + 1 || b[a][1] + 1 >= n[a] || a < 2 && b[a][0] < 2) {
                    return Err("zagęszczona siatka nie mieści się w obszarze obliczeń".into());
                }
                let g = lev[l - 1].g;
                lev[l - 1].hole = Some(std::array::from_fn(|a| [b[a][0] + g[a], b[a][1] + g[a]]));
                lo = std::array::from_fn(|a| lo[a] + b[a][0] as f64 * dx);
                n = std::array::from_fn(|a| 2 * (b[a][1] - b[a][0]));
                dx *= 0.5;
                nu *= 2.0;
            }
            let g = if l == 0 { [1; 3] } else { [2; 3] };
            let t: [usize; 3] = std::array::from_fn(|a| n[a] + 2 * g[a]);
            let m = t[0] * t[1] * t[2];
            if m >= NONE as usize { return Err("za dużo komórek siatki".into()); }
            let tau0 = (3.0 * nu + 0.5) as f32;
            let mut sponge = Vec::new();
            if l == 0 && s.sponge > 0 {
                sponge = (0..t[0] + L).map(|i| {
                    let d = (i as f64 - (t[0] as f64 - 1.0 - s.sponge as f64)) / s.sponge as f64;
                    tau0 + (0.25 * d.clamp(0.0, 1.0).powi(2)) as f32
                }).collect();
            }
            lev.push(Level { n: t, g, lo, dx, f: vec![0.0; m * Q + L], h: vec![0.0; m * Q + L], tau0, sponge, hole: None, walls: Vec::new(), wall_of: Vec::new() });
        }
        let nrm: Vec<[f32; 3]> = s.tri.iter().map(|t| {
            let (a, b): (P3, P3) = (std::array::from_fn(|i| t[1][i] - t[0][i]), std::array::from_fn(|i| t[2][i] - t[0][i]));
            let c = cross(a, b);
            let l = dot(c, c).sqrt().max(1e-300);
            c.map(|x| (x / l) as f32)
        }).collect();
        let last = lev.len() - 1;
        for (l, v_) in lev.iter_mut().enumerate() { walls(v_, if l == last { &s.tri } else { &[] }, s.grow)?; }
        edges(&mut lev[last], &nrm);
        let cells = lev[last].cells();
        let nw = lev[last].walls.len();
        let mut f = Flow { rods: Rods::default(), lev, nrm, tri: s.tri, cs: (18.0 * std::f64::consts::SQRT_2 * s.smag * s.smag) as f32, z0: s.z0, z0w: s.z0w,
                           prof: s.prof, sigs: vec![s.sig], modes: s.modes, turb: Vec::new(), step: 0, samples: 0,
                           sum: vec![0.0; 6 * cells], hist: Vec::new(), hist_every: 0, block: (vec![0.0; nw], 0), far: [[0, 1]; 3], far_sum: 0.0 };
        if f.prof.len() != s.n[2] || f.sigs[0].len() != s.n[2] { return Err("profil wiatru".into()); }
        f.start();
        f.modes.resize(f.lev.len(), Vec::new());
        for l in 1..f.lev.len() {
            let v = &f.lev[l];
            let g: Vec<f32> = (v.g[2]..v.n[2] - v.g[2]).map(|k| {
                let z = (v.centre(0, 0, k)[2] - f.lev[0].lo[2]) / f.lev[0].dx - 0.5;
                let a = z.clamp(0.0, s.n[2] as f64 - 1.001);
                let (i, w) = (a as usize, (a - a.floor()) as f32);
                f.sigs[0][i] * (1.0 - w) + f.sigs[0][i + 1] * w
            }).collect();
            f.sigs.push(g);
        }
        for l in 0..f.lev.len() { let t = [f.gusts(l, 0), f.gusts(l, 1)]; f.turb.push(t); }
        Ok(f)
    }

    /// At the beginning – the undisturbed wind everywhere outside the buildings.
    fn start(&mut self) {
        let (z0, dz, prof) = (self.lev[0].lo[2], self.lev[0].dx, &self.prof);
        for l in self.lev.iter_mut() {
            let n = l.n;
            let dead: std::collections::HashSet<u32> = l.walls.iter().filter(|w| w.dead).map(|w| w.cell).collect();
            for k in 0..n[2] {
                let z = (l.centre(0, 0, k)[2] - z0) / dz - 0.5;
                let i = z.floor().clamp(0.0, prof.len() as f64 - 1.0) as usize;
                let t = (z - i as f64).clamp(0.0, 1.0) as f32;
                let u = prof[i] * (1.0 - t) + prof[(i + 1).min(prof.len() - 1)] * t;
                for q in 0..Q {
                    let e = feq(q, 0.0, [u, 0.0, 0.0]);
                    for j in 0..n[1] { let a = l.at(q, l.id(0, j, k)); l.f[a..a + n[0]].fill(e); }
                }
            }
            for c in dead { for q in 0..Q { let a = l.at(q, c as usize); l.f[a] = 0.0; } }
            l.h.copy_from_slice(&l.f);
        }
    }

    /// The gusts at the inlet of the level l (the finer ones – the eddies too small for the level before) at the time of its k-th
    /// update (every TURB_EVERY >> l steps of the level 0): velocities per proper cell of its face (y, z).
    fn gusts(&self, l: usize, k: u64) -> Vec<[f32; 3]> {
        let v = &self.lev[l];
        let (ny, nz) = (v.n[1] - 2 * v.g[1], v.n[2] - 2 * v.g[2]);
        let (modes, sig) = (&self.modes[l], &self.sigs[l]);
        // the waves pass the inlet with the mean wind
        let um = self.prof[self.prof.len() / 2] as f64 * (1u32 << l) as f64;
        let t = (k * (TURB_EVERY >> l)) as f64;
        let mut g: Vec<[f32; 3]> = (0..ny * nz).into_par_iter().map(|c| {
            let (y, z) = ((c % ny) as f32, (c / ny) as f32);
            let mut u = [0.0f32; 3];
            for m in modes {
                let ph = (m[0] as f64 * um * t).rem_euclid(std::f64::consts::TAU) as f32;
                let s = (m[1] * y + m[2] * z - ph + m[6]).cos();
                for a in 0..3 { u[a] += m[3 + a] * s; }
            }
            let s = sig[c / ny];
            [u[0] * s, u[1] * s, u[2] * s * (z / 4.0).min(1.0)]
        }).collect();
        // the same air through the inlet at any time (else the whole domain is pumped like by a piston)
        let k = g.iter().map(|u| u[0] as f64).sum::<f64>() / sig.iter().map(|&s| s as f64 * ny as f64).sum::<f64>().max(1e-12);
        for (c, u) in g.iter_mut().enumerate() { u[0] -= k as f32 * sig[c / ny]; }
        g
    }

    /// The ghost cells of the level 0: the inlet, the outlet (a given pressure), the sides and the top without friction.
    fn faces(&mut self) {
        for l in 0..self.lev.len() {
            let every = TURB_EVERY >> l;
            if self.step > 0 && self.step % every == 0 && !self.modes[l].is_empty() {
                let new = self.gusts(l, self.step / every + 1);
                self.turb[l].swap(0, 1);
                self.turb[l][1] = new;
            }
        }
        let t = (self.step % TURB_EVERY) as f32 / TURB_EVERY as f32;
        let l = &self.lev[0];
        let n = l.n;
        let mut put: Vec<(usize, [f32; Q])> = Vec::with_capacity(2 * n[1] * n[2]);
        (1..n[2] - 1).into_par_iter().flat_map_iter(|k| (1..n[1] - 1).flat_map(move |j| [(0usize, 1usize, j, k), (n[0] - 1, n[0] - 2, j, k)]))
            .map(|(g, i, j, k)| {
                let c = l.id(i, j, k);
                let a = l.macros(c);
                let u = [a[1], a[2], a[3]];
                let (r1, u1) = if g == 0 {
                    let e = (j - 1) + (n[1] - 2) * (k - 1);
                    let (p, q) = (self.turb[0][0][e], self.turb[0][1][e]);
                    (a[0], [self.prof[k - 1] + p[0] * (1.0 - t) + q[0] * t, p[1] * (1.0 - t) + q[1] * t, p[2] * (1.0 - t) + q[2] * t])
                } else { (0.0, [u[0].max(0.0), u[1], u[2]]) };
                (l.id(g, j, k), std::array::from_fn(|q| l.f[l.at(q, c)] - feq(q, a[0], u) + feq(q, r1, u1)))
            }).collect_into_vec_(&mut put);
        let l = &mut self.lev[0];
        for (c, f) in put { for q in 0..Q { let a = l.at(q, c); l.f[a] = f[q]; } }
        let flip = |q: usize, a: usize| { let c = dir(q)[a]; (q as i64 - 2 * c * [1, 3, 9][a]) as usize };
        for k in 1..n[2] - 1 { for (g, j) in [(0, 1), (n[1] - 1, n[1] - 2)] {
            for q in 0..Q { let (a, b) = (l.at(q, l.id(0, g, k)), l.at(flip(q, 1), l.id(0, j, k))); l.f.copy_within(b..b + n[0], a); }
        } }
        let k = n[2] - 1;
        for j in 0..n[1] { for q in 0..Q {
            let (a, b) = (l.at(q, l.id(0, j, k)), l.at(flip(q, 2), l.id(0, j, k - 1)));
            l.f.copy_within(b..b + n[0], a);
        } }
    }

    /// The populations of the coarser level spread into the ghost cells of the level l.
    fn explode(&mut self, l: usize) {
        let (a, b) = self.lev.split_at_mut(l);
        let (c, f) = (&a[l - 1], &mut b[0]);
        let h = c.hole.unwrap();
        let n = f.n;
        let (rf, rc) = (Q * n[0], Q * c.n[0]);
        let (small, turb, every) = (&self.modes[l], &self.turb[l], TURB_EVERY >> l);
        let t = (self.step % every) as f32 / every as f32;
        f.f[..rf * n[1] * n[2]].par_chunks_mut(rf).enumerate().for_each(|(row, d)| {
            let (j, k) = (row % n[1], row / n[1]);
            if k < 2 { return; }
            let all = k >= n[2] - 2 || j < 2 || j >= n[1] - 2;
            let (kc, jc) = (h[2][0] + k / 2 - 1, h[1][0] + j / 2 - 1);
            let r0 = rc * (jc + c.n[1] * kc) + h[0][0] - 1;
            for q in 0..Q {
                let (d, s) = (&mut d[q * n[0]..(q + 1) * n[0]], &c.f[r0 + q * c.n[0]..][..n[0] / 2]);
                if all { for (d, s) in d.chunks_exact_mut(2).zip(s) { d.fill(*s); } } else {
                    let (m, e) = (d.len(), s[s.len() - 1]);
                    d[0] = s[0];
                    d[1] = s[0];
                    d[m - 2] = e;
                    d[m - 1] = e;
                }
            }
            // the eddies too small for the coarser level come in with the wind
            if !small.is_empty() && k < n[2] - 2 && j >= 2 && j < n[1] - 2 {
                let e = (j - 2) + (n[1] - 4) * (k - 2);
                let (a, b) = (turb[0][e], turb[1][e]);
                let u: [f32; 3] = std::array::from_fn(|i| a[i] * (1.0 - t) + b[i] * t);
                for q in 0..Q {
                    let c = dir(q);
                    let x = 3.0 * weight(q) * (c[0] as f32 * u[0] + c[1] as f32 * u[1] + c[2] as f32 * u[2]);
                    d[q * n[0]] += x;
                    d[q * n[0] + 1] += x;
                }
            }
        });
    }

    /// The ghost cells of the level l: the populations move on without a collision (before the swap of the arrays).
    fn drift(&mut self, l: usize) {
        let v_ = &mut self.lev[l];
        let n = v_.n;
        let sh: [isize; Q] = std::array::from_fn(|q| v_.jump(q));
        let f = &v_.f;
        let rf = Q * n[0];
        v_.h[..rf * n[1] * n[2]].par_chunks_mut(rf).enumerate().for_each(|(row, d)| {
            let (j, k) = (row % n[1], row / n[1]);
            if k < 2 { return; }
            let all = k >= n[2] - 2 || j < 2 || j >= n[1] - 2;
            for q in 0..Q {
                let c = dir(q);
                let ok = |x: usize, a: usize| { let s = x as i64 - c[a]; s >= 0 && s < n[a] as i64 };
                // just above the ground – off it like at a wall without slip
                let off = k == 2 && c[2] > 0;
                if !off && (!ok(k, 2) || !ok(j, 1)) { continue; }
                let (p, s) = if off { (row * rf + (Q - 1 - q) * n[0], 0) } else { (row * rf + q * n[0], sh[q]) };
                let e = if off { 0 } else { c[0] };           // (without the sources beyond the ends of the row)
                let (i0, i1) = (e.max(0) as usize, (n[0] as i64 + e.min(0)) as usize);
                let (d, s) = (&mut d[q * n[0]..][i0..i1], &f[((p + i0) as isize - s) as usize..][..i1 - i0]);
                let m = i1 - i0;
                if all { d.copy_from_slice(s); } else if m > 4 && s.len() == m && d.len() == m {
                    d[0] = s[0];
                    if i0 == 0 { d[1] = s[1]; }
                    d[m - 1] = s[m - 1];
                    if i1 == n[0] { d[m - 2] = s[m - 2]; }
                }
            }
        });
    }

    /// The populations that left the level l gathered for the coarser one (in its cells under the finer level).
    fn gather(&mut self, l: usize) {
        let (a, b) = self.lev.split_at_mut(l);
        let (c, f) = (&mut a[l - 1], &b[0]);
        let h = c.hole.unwrap();
        let (nc, nf) = (c.n, f.n);
        let rf = Q * nf[0];
        c.f[..Q * nc[0] * nc[1] * nc[2]].par_chunks_mut(Q * nc[0]).enumerate().for_each(|(row, d)| {
            let (j, k) = (row % nc[1], row / nc[1]);
            if j < h[1][0] || j >= h[1][1] || k < h[2][0] || k >= h[2][1] { return; }
            let all = k + 1 == h[2][1] || j == h[1][0] || j + 1 == h[1][1];
            for q in 0..Q {
                let e = dir(q);
                let mut one = |i: usize| {
                    let to = [i as i64 + e[0], j as i64 + e[1], k as i64 + e[2]];
                    if to[2] < 1 || (0..3).all(|a| to[a] >= h[a][0] as i64 && to[a] < h[a][1] as i64) { return; }
                    let g: [usize; 3] = std::array::from_fn(|a| (2 * (to[a] - h[a][0] as i64) + 2) as usize);
                    let mut t = 0.0;
                    for z in 0..2 { for y in 0..2 { for x in 0..2 { t += f.f[rf * (g[1] + y + nf[1] * (g[2] + z)) + q * nf[0] + g[0] + x]; } } }
                    d[q * nc[0] + i] = t * 0.125;
                };
                if all { for i in h[0][0]..h[0][1] { one(i); } } else { one(h[0][0]); one(h[0][1] - 1); }
            }
        });
    }

    fn level_step(&mut self, l: usize, avg: bool) {
        if l + 1 < self.lev.len() {
            self.explode(l + 1);
            self.level_step(l + 1, avg);
            self.level_step(l + 1, avg);
            self.gather(l + 1);
        }
        if l > 0 { self.drift(l); }
        let (cs, z0, z0w) = (self.cs, self.z0, self.z0w);
        self.lev[l].advance(cs, z0, z0w, &self.nrm);
        if l + 1 == self.lev.len() && !self.rods.cells.is_empty() { self.drag(); }
    }

    /// The drag of the bars taken off the air of the finest level.
    fn drag(&mut self) {
        let r = &self.rods;
        let l = self.lev.last_mut().unwrap();
        let u: Vec<[f32; 4]> = r.cells.par_iter().with_min_len(256).map(|&c| l.macros(c as usize)).collect();
        let part: Vec<[f32; 3]> = r.axes.par_iter().enumerate().with_min_len(64).map(|(i, a)| {
            let mut v = [0.0f32; 3];
            for k in r.first[i] as usize..r.first[i + 1] as usize {
                let q = &u[r.at[k] as usize];
                for j in 0..3 { v[j] += r.w[k] * q[j + 1]; }
            }
            let (y, z) = (v[0] * a[0] + v[1] * a[1] + v[2] * a[2], v[0] * a[3] + v[1] * a[4] + v[2] * a[5]);
            let t = z.atan2(y).rem_euclid(std::f32::consts::TAU) / std::f32::consts::TAU * TURN as f32;
            let (k, s) = (t as usize % TURN, t.fract());
            let (p, q) = (r.drag[i * TURN + k], r.drag[i * TURN + (k + 1) % TURN]);
            let g = y * y + z * z;
            let (fy, fz) = (g * (p[0] * (1.0 - s) + q[0] * s), g * (p[1] * (1.0 - s) + q[1] * s));
            std::array::from_fn(|j| -(fy * a[j] + fz * a[j + 3]))
        }).collect();
        let mut force = vec![[0.0f32; 3]; r.cells.len()];
        for (i, p) in part.iter().enumerate() {
            for k in r.first[i] as usize..r.first[i + 1] as usize {
                let f = &mut force[r.at[k] as usize];
                for j in 0..3 { f[j] += r.w[k] * p[j]; }
            }
        }
        for ((&c, u), f) in r.cells.iter().zip(&u).zip(&force) {
            let uf = u[1] * f[0] + u[2] * f[1] + u[3] * f[2];
            for q in 0..Q {
                let e = dir(q).map(|x| x as f32);
                let (cf, cu) = (e[0] * f[0] + e[1] * f[1] + e[2] * f[2], e[0] * u[1] + e[1] * u[2] + e[2] * u[3]);
                let a = l.at(q, c as usize);
                l.f[a] += weight(q) * (3.0 * cf + 9.0 * cf * cu - 3.0 * uf);
            }
        }
    }

    /// n steps of the level 0; avg – the averages are gathered.
    pub fn run(&mut self, n: usize, avg: bool, done: &AtomicU32) -> Result<(), String> {
        for _ in 0..n {
            if CANCEL.load(Relaxed) { return Err("przerwano".into()); }
            self.faces();
            self.level_step(0, avg);
            self.step += 1;
            if avg { self.sample(); }
            done.fetch_add(1, Relaxed);
            if self.step % 64 == 0 {
                let l = &self.lev[self.lev.len() - 1];
                let c = l.macros(l.id(l.n[0] / 2, l.n[1] / 2, l.n[2] - 3));
                if !c.iter().all(|x| x.is_finite()) || c[1].abs() > 0.6 { return Err("obliczenia przepływu stały się niestabilne".into()); }
            }
        }
        Ok(())
    }

    fn sample(&mut self) {
        let l = &self.lev[self.lev.len() - 1];
        let nn = l.n[0] * l.n[1];
        self.sum.par_chunks_mut(6 * nn).enumerate().for_each(|(k, s)| {
            if !(l.g[2]..l.n[2] - l.g[2]).contains(&k) { return; }
            for (c, s) in s.chunks_exact_mut(6).enumerate() {
                let a = l.macros(k * nn + c).map(|x| x as f64);
                for i in 0..4 { s[i] += a[i]; }
                s[4] += a[1] * a[1] + a[2] * a[2] + a[3] * a[3];
                s[5] += a[0] * a[0];
            }
        });
        self.samples += 1;
        self.far_sum += self.probe(self.far)[0];
        if self.hist_every > 0 {
            for (w, b) in l.walls.iter().zip(self.block.0.iter_mut()) { if !w.dead { *b += l.macros(w.cell as usize)[0] as f64; } }
            self.block.1 += 1;
            if self.block.1 == self.hist_every {
                let k = 1.0 / self.block.1 as f64;
                self.hist.extend(self.block.0.iter().map(|x| (x * k) as f32));
                self.block.0.fill(0.0);
                self.block.1 = 0;
            }
        }
    }

    /// The averages of the finest level: ρ − 1, u (3), the mean |u|², the variance of ρ – per cell with the ghosts.
    pub fn mean(&self) -> Vec<f32> {
        let k = 1.0 / self.samples.max(1) as f64;
        self.sum.par_chunks(6).flat_map_iter(|s| {
            let m: [f64; 6] = std::array::from_fn(|i| s[i] * k);
            [m[0], m[1], m[2], m[3], m[4], (m[5] - m[0] * m[0]).max(0.0)].map(|x| x as f32)
        }).collect()
    }
    pub fn far_mean(&self) -> f64 { self.far_sum / self.samples.max(1) as f64 }
    /// Forgets the averages.
    pub fn clear(&mut self) { self.sum.fill(0.0); self.samples = 0; self.far_sum = 0.0; self.hist.clear(); self.block.0.fill(0.0); self.block.1 = 0; }
    pub fn walls(&self) -> &[Wall] { &self.lev[self.lev.len() - 1].walls }
    /// The mean ρ − 1 and u over the box [lo, hi) of cells of the level 0 now.
    pub fn probe(&self, b: [[usize; 2]; 3]) -> [f64; 4] {
        let l = &self.lev[0];
        let (mut s, mut n) = ([0.0; 4], 0.0);
        for k in b[2][0]..b[2][1] { for j in b[1][0]..b[1][1] { for i in b[0][0]..b[0][1] {
            let a = l.macros(l.id(i + 1, j + 1, k + 1));
            for x in 0..4 { s[x] += a[x] as f64; }
            n += 1.0;
        } } }
        s.map(|x| x / n)
    }
}

trait Into_ { type T; fn collect_into_vec_(self, v: &mut Vec<Self::T>); }
impl<I: ParallelIterator> Into_ for I { type T = I::Item; fn collect_into_vec_(self, v: &mut Vec<I::Item>) { v.par_extend(self); } }

pub fn cross(a: P3, b: P3) -> P3 { [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]] }
pub fn dot(a: P3, b: P3) -> f64 { a[0] * b[0] + a[1] * b[1] + a[2] * b[2] }

/// The walls beside sharp edges (two cells) get no slip: there the flow leaves the building – with the slip of the logarithmic law
/// it would follow the walls round the edges.
fn edges(l: &mut Level, nrm: &[[f32; 3]]) {
    let own: std::collections::HashMap<u32, Vec<[f32; 3]>> = l.walls.iter().filter(|w| !w.dead).map(|w| {
        let mut v: Vec<[f32; 3]> = Vec::new();
        for q in 0..Q {
            if w.q[q] > 1.0 || w.t[q] == NONE { continue; }
            let (e, mut n) = (dir(q), nrm[w.t[q] as usize]);
            if e[0] as f32 * n[0] + e[1] as f32 * n[1] + e[2] as f32 * n[2] > 0.0 { n = n.map(|x| -x); }
            if v.iter().all(|m| m[0] * n[0] + m[1] * n[1] + m[2] * n[2] < 0.999) { v.push(n); }
        }
        (w.cell, v)
    }).collect();
    let (sx, sy) = (l.n[0] as i64, (l.n[0] * l.n[1]) as i64);
    l.walls.par_iter_mut().for_each(|w| {
        let Some(a) = own.get(&w.cell) else { return };
        w.stick = (0..125).any(|k| {
            let c = w.cell as i64 + (k % 5 - 2) + sx * (k / 5 % 5 - 2) + sy * (k / 25 - 2);
            c >= 0 && own.get(&(c as u32)).is_some_and(|b| b.iter().any(|m| a.iter().any(|n| m[0] * n[0] + m[1] * n[1] + m[2] * n[2] < 0.9)))
        });
    });
}

/// Where the segment p + t·d (0 ≤ t ≤ 1) meets the triangle grown by g [m] in its plane.
fn meet(t: &[P3; 3], p: P3, d: P3, g: f64) -> Option<f64> {
    let (a, b): (P3, P3) = (std::array::from_fn(|i| t[1][i] - t[0][i]), std::array::from_fn(|i| t[2][i] - t[0][i]));
    let n = cross(a, b);
    let l = dot(n, n).sqrt();
    let dn = dot(d, n);
    if dn.abs() < 1e-9 * l * dot(d, d).sqrt() || l < 1e-300 { return None; }
    let w: P3 = std::array::from_fn(|i| t[0][i] - p[i]);
    let s = dot(w, n) / dn;
    if !(0.0..=1.0).contains(&s) { return None; }
    let x: P3 = std::array::from_fn(|i| p[i] + s * d[i]);
    for i in 0..3 {
        let (u, w) = (t[i], t[(i + 1) % 3]);
        let e: P3 = std::array::from_fn(|k| w[k] - u[k]);
        let r: P3 = std::array::from_fn(|k| x[k] - u[k]);
        // the distance of x from the edge, inwards
        let h = dot(cross(e, r), n) / (l * dot(e, e).sqrt().max(1e-300));
        if h < -g - 1e-9 { return None; }
    }
    Some(s)
}

/// The cells beside the walls: the links cut by the triangles and the ground, the inside of closed buildings.
fn walls(l: &mut Level, tri: &[[P3; 3]], grow: f64) -> Result<(), String> {
    let (n, dx) = (l.n, l.dx);
    let mut map: std::collections::HashMap<u32, Wall> = Default::default();
    let blank = |c: u32| Wall { cell: c, dead: false, stick: false, q: [2.0; Q], t: [NONE; Q], uw: [[0.0; 3]; Q] };
    let mut shut: std::collections::HashSet<(u32, u8)> = Default::default();       // (the links closed for the flood)
    for (it, t) in tri.iter().enumerate() {
        let r: [[usize; 2]; 3] = std::array::from_fn(|a| {
            let (lo, hi) = t.iter().fold((f64::MAX, f64::MIN), |s, p| (s.0.min(p[a]), s.1.max(p[a])));
            let f = |x: f64, e: f64| (((x - l.lo[a]) / dx - 0.5 + l.g[a] as f64 + e).floor().max(l.g[a] as f64) as usize).min(n[a] - l.g[a]);
            [f(lo - grow, -1.0), f(hi + grow, 2.0)]
        });
        for k in r[2][0]..r[2][1] { for j in r[1][0]..r[1][1] { for i in r[0][0]..r[0][1] {
            let (p, c) = (l.centre(i, j, k), l.id(i, j, k));
            for q in 14..Q {
                let e = dir(q);
                let d = e.map(|x| x as f64 * dx);
                let o = (c as isize + l.shift(q)) as usize;
                if (e[0].abs() + e[1].abs() + e[2].abs()) == 1 && meet(t, p, d, grow).is_some() {
                    shut.insert((c as u32, q as u8));
                }
                if let Some(s) = meet(t, p, d, 0.0) {
                    for (c, q, s) in [(c, q, s), (o, Q - 1 - q, 1.0 - s)] {
                        let w = map.entry(c as u32).or_insert_with(|| blank(c as u32));
                        if (s as f32) < w.q[q] { w.q[q] = (s as f32).max(0.02); w.t[q] = it as u32; }
                    }
                }
            }
        } } }
    }
    if !tri.is_empty() {
        // what the wind reaches – from the outside of the box through the faces of the cells
        let m = l.cells();
        let mut seen = vec![false; m];
        let r: [std::ops::Range<usize>; 3] = std::array::from_fn(|a| l.range(a));
        let mut todo = vec![l.id(r[0].start, r[1].start, r[2].end - 1)];
        seen[todo[0]] = true;
        while let Some(c) = todo.pop() {
            let p = [c % n[0], c / n[0] % n[1], c / n[0] / n[1]];
            for q in [4usize, 10, 12, 14, 16, 22] {
                let e = dir(q);
                let x: [i64; 3] = std::array::from_fn(|a| p[a] as i64 + e[a]);
                if (0..3).any(|a| !r[a].contains(&(x[a].max(0) as usize))) { continue; }
                let o = l.id(x[0] as usize, x[1] as usize, x[2] as usize);
                let key = if q > 13 { (c as u32, q as u8) } else { (o as u32, (Q - 1 - q) as u8) };
                if !seen[o] && !shut.contains(&key) { seen[o] = true; todo.push(o); }
            }
        }
        for k in r[2].clone() { for j in r[1].clone() { for i in r[0].clone() {
            let c = l.id(i, j, k);
            if seen[c] { continue; }
            map.entry(c as u32).or_insert_with(|| blank(c as u32)).dead = true;
            for q in 0..Q {                               // (a gap between the walls – closed)
                let o = (c as isize + l.shift(q)) as usize;
                if q == 13 || !seen[o] { continue; }
                let w = map.entry(o as u32).or_insert_with(|| blank(o as u32));
                let b = Q - 1 - q;
                if w.q[b] > 1.0 { w.q[b] = 0.5; w.t[b] = NONE - 2; }
            }
        } } }
        for w in map.values_mut() {                       // the wall of a closed gap – the nearest one known
            let known = w.t.iter().copied().find(|&t| t < NONE - 2);
            for q in 0..Q { if w.t[q] == NONE - 2 { w.t[q] = known.unwrap_or(0); } }
        }
    }
    let k = l.g[2];
    for j in l.range(1) { for i in l.range(0) {
        let c = l.id(i, j, k);
        let w = map.entry(c as u32).or_insert_with(|| blank(c as u32));
        for q in 0..9 { if w.q[q] > 1.0 { w.q[q] = 0.5; w.t[q] = NONE; } }
    } }
    l.walls = map.into_values().collect();
    l.walls.sort_unstable_by_key(|w| w.cell);
    l.wall_of = vec![0; n[1] * n[2] + 1];
    for w in &l.walls { l.wall_of[w.cell as usize / n[0] + 1] += 1; }
    for i in 1..l.wall_of.len() { l.wall_of[i] += l.wall_of[i - 1]; }
    Ok(())
}
