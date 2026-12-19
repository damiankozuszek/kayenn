//! The analysis with cracking of the material (solids and the membrane state of the shells): a smeared, fixed crack in
//! every element perpendicular to σ1, localised (the candidates beside a fresh crack wait for the next solution); the
//! load goes from crack to crack, every state is solved with its secant stiffness. The description of the method and the
//! meaning of the results: kayenn_fem.py.

use crate::elem::*;
use crate::fem::*;
use crate::geom::{dist, dot, sub, V3};
use crate::group::Group;
use crate::nl::{Event, Nl, BROKEN, EL, N_T, SLACK, UNLOAD, YIELD, Y_T};
use crate::prof::stage;
use rayon::prelude::*;

const SHEAR3: [&[usize]; 3] = [&[3, 5], &[3, 4], &[4, 5]];     // the shear terms involving a direction (xy, yz, zx)
const SHEAR2: [&[usize]; 2] = [&[2], &[2]];

/// beta – the shear retention of a crack, eta – the residual stiffness of an open one, zone – the reach of the relief
/// of a crack in element sizes, flips – a crack switched open / closed this many times at a load level stays open,
/// maxit – iterations of a level, h0 – the mesh size of the model (0 – unknown).
pub struct Par { pub beta: f64, pub eta: f64, pub zone: f64, pub flips: u32, pub maxit: usize, pub h0: f64 }

/// The cracks of an element with D directions: cracked, open, the switches at this level, kept open.
#[derive(Clone, Copy)]
struct Cr<const D: usize> { cr: [bool; D], op: [bool; D], nf: [u32; D], lock: [bool; D] }
impl<const D: usize> Cr<D> {
    const NEW: Cr<D> = Cr { cr: [false; D], op: [false; D], nf: [0; D], lock: [false; D] };
    fn any(&self) -> bool { self.cr.iter().any(|&c| c) }

    /// The material matrix in the frame of the cracks.
    fn d<const M: usize>(&self, d0: &Sq<M>, e: f64, p: &Par, shear: &[&[usize]]) -> Sq<M> {
        let mut d = *d0;
        let mut red = [false; M];
        for i in 0..D {
            if self.op[i] { for j in 0..M { d[i][j] = 0.0; d[j][i] = 0.0; } d[i][i] = p.eta * e; }
            if self.cr[i] { for &j in shear[i] { red[j] = true; } }        // (reduced once, not β²)
        }
        for j in 0..M { if red[j] {
            let v = d[j][j];
            for i in 0..M { d[j][i] *= p.beta; d[i][j] *= p.beta; }
            d[j][j] = v * p.beta;
        } }
        d
    }

    /// Opening / closing and further cracks from the strains and stresses in the frame; true – a change.
    fn step(&mut self, eps: &[f64], sig: &[f64], fct: f64, p: &Par) -> bool {
        let mut ch = false;
        let old = *self;
        for i in 0..D {
            if old.cr[i] {
                let op = eps[i] > 0.0 || old.lock[i];
                if op != old.op[i] {
                    self.op[i] = op;
                    self.nf[i] += 1;
                    self.lock[i] = self.nf[i] >= p.flips;
                    ch = true;
                }
            } else if sig[i] > fct { self.cr[i] = true; self.op[i] = true; ch = true; }
        }
        ch
    }
}

/// A nonlinear bar: the factor of the axial stiffness, the state, the constant axial force of a yielded one.
#[derive(Clone, Copy)]
struct BarS { kf: f64, st: u8, ny: f64 }

#[derive(Clone)]
struct State { tq: Vec<Sq<3>>, tc: Vec<Cr<3>>, scs: Vec<[f64; 2]>, sc: Vec<Cr<2>>, bars: Vec<BarS>, events: usize }

struct TetE { e: usize, e0: f64, fct: f64, d0: Sq<6>, g: Dn, cent: V3, hc: f64 }
struct ShE { e: usize, fct: f64, d0: Sq<3>, cent: V3, hc: f64 }

/// hist – (λ, cracked elements, the largest translation) of every level, warn – the levels whose states did not settle,
/// bars / shell / solid – the forces and stresses, tq tc to – the frames, cracks, open cracks of the solids, sv sc so –
/// the crack normals (global), cracks, open cracks of the shells.
pub struct Out { pub u: Vec<f64>, pub r: Vec<f64>, pub lam: f64, pub lam_cr: f64, pub collapse: Option<&'static str>,
                 pub hist: Vec<(f64, usize, f64)>, pub events: Vec<Event>, pub warn: Vec<f64>, pub state: Vec<u8>, pub bars: Vec<[f64; 12]>,
                 pub shell: Vec<[f64; 8]>, pub solid: Vec<[f64; 60]>, pub tq: Vec<Sq<3>>, pub tc: Vec<[bool; 3]>, pub to: Vec<[bool; 3]>,
                 pub sv: Vec<[V3; 2]>, pub sc: Vec<[bool; 2]>, pub so: Vec<[bool; 2]> }

/// Called during the analysis with (λ reached, λ solved now, cracked elements); Err – stop.
pub type Report<'a> = &'a mut (dyn FnMut(f64, f64, usize) -> Result<(), String> + Send + Sync);

/// base – the values of the uncracked stiffness, bars – the numbers of the nonlinear bars.
pub struct Cracking<'a> { m: &'a mut Fem, nl: &'a [Nl], f: &'a [f64], p: Par, base: Vec<f64>, tets: Vec<TetE>, shells: Vec<ShE>,
                          bars: Vec<usize>, zone: f64, size: f64, s: State, events: Vec<Event>, lam: f64, report: Report<'a>, v: Vec<f64>,
                          kt: Vec<Change<3, Tri30>>, ks: Vec<Change<2, Sq<24>>>, threads: std::sync::Arc<Group> }

/// The change of the stiffness of a cracked element and the state (cracked, open) it belongs to (the frame of the cracks
/// is set once).
type Change<const D: usize, K> = Option<Box<(([bool; D], [bool; D]), K)>>;

/// The strain transformation (engineering shears) to the frame q (rows – the axes).
fn voigt3(q: &Sq<3>) -> Sq<6> {
    const SH: [(usize, usize); 3] = [(0, 1), (1, 2), (0, 2)];
    let mut t = [[0.0; 6]; 6];
    for k in 0..6 {
        let l = |i: usize, j: usize| if k < 3 { q[i][k] * q[j][k] } else {
            let (a, b) = SH[k - 3];
            0.5 * (q[i][a] * q[j][b] + q[i][b] * q[j][a])
        };
        for i in 0..3 { t[i][k] = l(i, i); let (a, b) = SH[i]; t[3 + i][k] = 2.0 * l(a, b); }
    }
    t
}
fn voigt2([c, s]: [f64; 2]) -> Sq<3> { [[c * c, s * s, c * s], [s * s, c * c, -c * s], [-2.0 * c * s, 2.0 * c * s, c * c - s * s]] }

/// σ1, σ2 and the angle of σ1 of a plane stress state
fn principal2(s: &[f64; 3]) -> (f64, f64, f64) {
    let (c, d) = (0.5 * (s[0] + s[1]), 0.5 * (s[0] - s[1]));
    let r = d.hypot(s[2]);
    (c + r, c - r, 0.5 * (2.0 * s[2]).atan2(s[0] - s[1]))
}

fn median(mut v: Vec<f64>) -> f64 {
    if v.is_empty() { return 0.0; }
    v.sort_by(f64::total_cmp);
    let n = v.len();
    if n % 2 == 1 { v[n / 2] } else { 0.5 * (v[n / 2 - 1] + v[n / 2]) }
}

/// An element that has reached the strength: its number, σ1 / fct, the centre, the size, the normal of the crack, the
/// frame (a solid) or the angle (a shell), the directions cracking at once.
struct Cand { shell: bool, k: usize, ratio: f64, cent: V3, hc: f64, n: V3, q: Sq<3>, cs: [f64; 2], cr: [bool; 3] }

impl<'a> Cracking<'a> {
    /// f – the load at λ = 1, fl – the equivalent local end loads of the bars, tfct / sfct – the tensile strength of every
    /// solid / shell [kPa] (0 – does not crack).
    #[allow(clippy::too_many_arguments)]
    pub fn run(m: &'a mut Fem, nl: &'a [Nl], f: &'a [f64], fl: &[[f64; 12]], tfct: &[f64], sfct: &[f64], p: Par, report: Report<'a>) -> Result<Out, String> {
        m.analyse()?;
        let threads = std::sync::Arc::new(Group::new(m.llt.as_ref().map_or(0.0, |l| l.ops())));
        let tets: Vec<TetE> = (0..m.tn.len()).into_par_iter().filter(|&e| tfct[e] > 0.0).map(|e| {
            let x = m.tet_x(e);
            let mut c = [0.0; 3];
            for i in 0..4 { for k in 0..3 { c[k] += x[i][k] / 4.0; } }
            let hc = TET_E.iter().map(|&(i, j)| dist(x[i], x[j])).sum::<f64>() / 6.0;
            let (la, mu) = m.tm[e];
            TetE { e, e0: mu * (3.0 * la + 2.0 * mu) / (la + mu), fct: tfct[e], d0: iso_d(m.tm[e]), g: tet_grad(&x, &tab().mid).0, cent: c, hc }
        }).collect();
        let shells: Vec<ShE> = (0..m.sn.len()).filter(|&e| sfct[e] > 0.0).map(|e| {
            let x: Vec<V3> = shell_nodes(&m.sn[e]).iter().map(|&i| m.x[i as usize]).collect();
            let k = x.len();
            let mut c = [0.0; 3];
            for q in &x { for i in 0..3 { c[i] += q[i] / k as f64; } }
            let hc = (0..k).map(|i| dist(x[i], x[(i + 1) % k])).sum::<f64>() / k as f64;
            ShE { e, fct: sfct[e], d0: plane_d(m.sp[e].e, m.sp[e].nu), cent: c, hc }
        }).collect();
        let bars: Vec<usize> = (0..nl.len()).filter(|&b| nl[b].one_way() != 0.0 || nl[b].lim != [0.0; 4]).collect();
        let h = median(tets.iter().map(|t| t.hc).chain(shells.iter().map(|s| s.hc)).collect());
        let zone = p.zone * h.max(p.h0);
        let mut base = m.values();
        { let kl = &m.kl; m.add_bars(&mut base, |b| Some(kl[b])); }
        m.stabilise(&mut base, true);
        let s = State { tq: vec![[[0.0; 3]; 3]; tets.len()], tc: vec![Cr::NEW; tets.len()], scs: vec![[1.0, 0.0]; shells.len()],
                        sc: vec![Cr::NEW; shells.len()], bars: vec![BarS { kf: 1.0, st: EL, ny: 0.0 }; bars.len()], events: 0 };
        let size = m.size();
        let (kt, ks) = (tets.iter().map(|_| None).collect(), shells.iter().map(|_| None).collect());
        Cracking { threads, v: Vec::new(), kt, ks, m, nl, f, p, base, tets, shells, bars, zone, size, s, events: Vec::new(), lam: 0.0, report }.solve(fl)
    }

    /// The local stiffness of a nonlinear bar in its state.
    fn bar_k(&self, k: usize) -> Sq<12> {
        let mut kl = self.m.kl[self.bars[k]];
        let b = &self.s.bars[k];
        if b.st == BROKEN { for r in kl.iter_mut() { for v in r.iter_mut() { *v *= self.p.eta; } } }
        else if b.kf != 1.0 { for i in [0, 6] { for j in [0, 6] { kl[i][j] *= b.kf; } } }
        kl
    }
    /// The local end forces of the constant axial force of a yielded bar.
    fn yield_f(&self, k: usize) -> [f64; 12] { let mut f = [0.0; 12]; f[0] = -self.s.bars[k].ny; f[6] = self.s.bars[k].ny; f }

    /// The global material matrix of a cracked solid, the transformation, the matrix in the frame.
    fn tet_d(&self, k: usize) -> (Sq<6>, Sq<6>, Sq<6>) {
        let t = &self.tets[k];
        let v = voigt3(&self.s.tq[k]);
        let dl = self.s.tc[k].d(&t.d0, t.e0, &self.p, &SHEAR3);
        (congr(&dl, &v), v, dl)
    }
    /// The same for the membrane of a shell (the first matrix × t).
    fn shell_d(&self, k: usize) -> (Sq<3>, Sq<3>, Sq<3>) {
        let t = &self.shells[k];
        let v = voigt2(self.s.scs[k]);
        let dl = self.s.sc[k].d(&t.d0, self.m.sp[t.e].e, &self.p, &SHEAR2);
        (congr(&dl, &v).map(|r| r.map(|x| x * self.m.sp[t.e].t)), v, dl)
    }

    /// The displacements for the load lam · f with the stiffness of the present state; None – it falls apart.
    fn displacements(&mut self, lam: f64) -> Result<Option<Vec<f64>>, String> {
        let _t = stage("crack: stiffness");
        let mut v = std::mem::take(&mut self.v);                   // (the memory of the last solution)
        v.resize(self.base.len(), 0.0);
        v.par_chunks_mut(1 << 16).zip(self.base.par_chunks(1 << 16)).for_each(|(v, b)| v.copy_from_slice(b));
        let (mut kt, mut ks) = (std::mem::take(&mut self.kt), std::mem::take(&mut self.ks));
        let m = &*self.m;
        let this = &*self;
        kt.par_iter_mut().enumerate().with_min_len(64).for_each(|(k, c)| {
            let t = &this.s.tc[k];
            if !t.any() || c.as_ref().is_some_and(|c| c.0 == (t.cr, t.op)) { return; }
            let e = this.tets[k].e;
            let x = m.tet_x(e);
            let (mut a, b) = (tet_k(&x, &this.tet_d(k).0), tet_k_iso(&x, m.tm[e]));
            for i in 0..495 { a[i] -= b[i]; }
            *c = Some(Box::new(((t.cr, t.op), a)));
        });
        ks.par_iter_mut().enumerate().with_min_len(64).for_each(|(k, c)| {
            let t = &this.s.sc[k];
            if !t.any() || c.as_ref().is_some_and(|c| c.0 == (t.cr, t.op)) { return; }
            let e = this.shells[k].e;
            let (mut a, b) = (m.sg[e].stiff(&m.sp[e], Some(this.shell_d(k).0)), m.sg[e].stiff(&m.sp[e], None));
            for i in 0..24 { for j in 0..24 { a[i][j] -= b[i][j]; } }
            *c = Some(Box::new(((t.cr, t.op), a)));
        });
        let ct: Vec<(usize, &Tri30)> = (0..self.tets.len()).filter(|&k| self.s.tc[k].any()).map(|k| (self.tets[k].e, &kt[k].as_ref().unwrap().1)).collect();
        m.pat.scatter(&mut v, ct.len(), 3, |i| &m.tn[ct[i].0][..], |i, a, b, r, c| ct[i].1[blk(a, b) + 3 * r + c]);
        let cs: Vec<(usize, &Sq<24>)> = (0..self.shells.len()).filter(|&k| self.s.sc[k].any()).map(|k| (self.shells[k].e, &ks[k].as_ref().unwrap().1)).collect();
        m.pat.scatter(&mut v, cs.len(), 6, |i| shell_nodes(&m.sn[cs[i].0]), |i, a, b, r, c| cs[i].1[6 * a + r][6 * b + c]);
        let mut of = vec![NONE; m.bars.len()];
        for (k, &b) in self.bars.iter().enumerate() { if self.s.bars[k].kf != 1.0 || self.s.bars[k].st == BROKEN { of[b] = k as u32; } }
        m.add_bars(&mut v, |b| (of[b] != NONE).then(|| {
            let mut k = self.bar_k(of[b] as usize);
            for i in 0..12 { for j in 0..12 { k[i][j] -= m.kl[b][i][j]; } }
            k
        }));
        let mut f: Vec<f64> = self.f.iter().map(|x| x * lam).collect();
        for k in 0..self.bars.len() { if self.s.bars[k].ny != 0.0 { m.bar_add(&mut f, self.bars[k], &self.yield_f(k), -1.0); } }
        (self.kt, self.ks) = (kt, ks);
        drop(_t);
        let ok = self.m.factor(&v);
        self.v = v;
        if !ok? { return Ok(None); }
        let u = self.m.solve(&f);
        Ok(umax(&u).is_finite().then_some(u))
    }

    fn cracked(&self) -> usize { self.s.tc.iter().filter(|c| c.any()).count() + self.s.sc.iter().filter(|c| c.any()).count() }

    /// The strain at the centre of a solid and the stress of the uncracked material.
    fn tet_state(&self, k: usize, u: &[f64]) -> ([f64; 6], [f64; 6]) {
        let t = &self.tets[k];
        let e = tet_eps(&t.g, &self.m.tet_u(t.e, u));
        (e, mul(&t.d0, &e))
    }
    fn shell_eps(&self, k: usize, u: &[f64]) -> [f64; 3] {
        let e = self.shells[k].e;
        self.m.sg[e].forces(&self.m.sp[e], &self.m.shell_u(e, u), None).1
    }

    /// The load factor of the next crack of an uncracked element (u – the solution at λ = 1 with the present stiffness).
    fn first_crack(&self, u: &[f64]) -> f64 {
        let _s = stage("crack: next level");
        let f = |fct: f64, s1: f64| if s1 > 0.0 { fct / s1 } else { f64::INFINITY };
        let a = (0..self.tets.len()).into_par_iter().filter(|&k| !self.s.tc[k].any())
            .map(|k| f(self.tets[k].fct, eig3(&self.tet_state(k, u).1).0[0])).reduce(|| f64::INFINITY, f64::min);
        let b = (0..self.shells.len()).into_par_iter().filter(|&k| !self.s.sc[k].any())
            .map(|k| f(self.shells[k].fct, principal2(&mul(&self.shells[k].d0, &self.shell_eps(k, u))).0)).reduce(|| f64::INFINITY, f64::min);
        a.min(b)
    }

    /// The candidates that crack now: in the order of σ1 / fct one is taken and holds back the candidates beside its crack
    /// (along the normal farther than half an element, nearer than the zone), not those in the plane of the crack.
    fn pick(&self, mut c: Vec<Cand>) -> Vec<Cand> {
        let _s = stage("crack: choice");
        c.sort_by(|a, b| b.ratio.total_cmp(&a.ratio));
        let mut free = vec![true; c.len()];
        for i in 0..c.len() {
            if !free[i] { continue; }
            for j in i + 1..c.len() {
                let d = sub(c[j].cent, c[i].cent);
                if free[j] && dot(d, d) <= self.zone * self.zone && dot(d, c[i].n).abs() > 0.5 * c[i].hc { free[j] = false; }
            }
        }
        let mut k = 0;
        c.retain(|_| { k += 1; free[k - 1] });
        c
    }

    /// New cracks, opening / closing, the states of the bars from a solution; true – something changed.
    fn update(&mut self, u: &[f64]) -> bool {
        let _s = stage("crack: states");
        const REACHED: f64 = 1.0 - 1e-6;                            // (the load level is found for σ1 = fct)
        let mut cand: Vec<Cand> = (0..self.tets.len()).into_par_iter().filter(|&k| !self.s.tc[k].any()).filter_map(|k| {
            let t = &self.tets[k];
            let (w, q) = eig3(&self.tet_state(k, u).1);
            (w[0] / t.fct > REACHED).then(|| Cand { shell: false, k, ratio: w[0] / t.fct, cent: t.cent, hc: t.hc, n: q[0], q, cs: [0.0; 2],
                                                   cr: [true, w[1] > t.fct, w[2] > t.fct] })
        }).collect();
        cand.par_extend((0..self.shells.len()).into_par_iter().filter(|&k| !self.s.sc[k].any()).filter_map(|k| {
            let t = &self.shells[k];
            let (s1, s2, th) = principal2(&mul(&t.d0, &self.shell_eps(k, u)));
            (s1 / t.fct > REACHED).then(|| {
                let (c, s) = (th.cos(), th.sin());
                let r = &self.m.sg[t.e].r;
                Cand { shell: true, k, ratio: s1 / t.fct, cent: t.cent, hc: t.hc, n: [0, 1, 2].map(|i| c * r[0][i] + s * r[1][i]), q: *r,
                       cs: [c, s], cr: [true, s2 > t.fct, false] }
            })
        }));
        let new = self.pick(cand);
        // the elements cracked before
        let tc: Vec<(usize, Cr<3>)> = (0..self.tets.len()).into_par_iter().filter(|&k| self.s.tc[k].any()).filter_map(|k| {
            let (_, v, dl) = self.tet_d(k);
            let e = mul(&v, &self.tet_state(k, u).0);
            let mut c = self.s.tc[k];
            c.step(&e, &mul(&dl, &e), self.tets[k].fct, &self.p).then_some((k, c))
        }).collect();
        let sc: Vec<(usize, Cr<2>)> = (0..self.shells.len()).into_par_iter().filter(|&k| self.s.sc[k].any()).filter_map(|k| {
            let (_, v, dl) = self.shell_d(k);
            let e = mul(&v, &self.shell_eps(k, u));
            let mut c = self.s.sc[k];
            c.step(&e, &mul(&dl, &e), self.shells[k].fct, &self.p).then_some((k, c))
        }).collect();
        let mut ch = !(new.is_empty() && tc.is_empty() && sc.is_empty());
        for (k, c) in tc { self.s.tc[k] = c; }
        for (k, c) in sc { self.s.sc[k] = c; }
        for c in new {
            if c.shell {
                self.s.scs[c.k] = c.cs;
                let cr = [c.cr[0], c.cr[1]];
                self.s.sc[c.k].cr = cr;
                self.s.sc[c.k].op = cr;
            } else { self.s.tq[c.k] = c.q; self.s.tc[c.k].cr = c.cr; self.s.tc[c.k].op = c.cr; }
        }
        for k in 0..self.bars.len() { ch |= self.bar_step(k, u); }
        ch
    }

    fn bar_step(&mut self, k: usize, u: &[f64]) -> bool {
        let b = self.bars[k];
        let old = self.s.bars[k];
        if old.st == BROKEN { return false; }
        let nl = self.nl[b];
        let d = self.m.bar_u(b, u);
        let dl = d[6] - d[0];                                       // the elongation
        let n = self.m.kl[b][6][6] * dl;                            // the elastic axial force
        let side = (n <= 0.0) as usize;
        let mut s = BarS { kf: 1.0, st: EL, ny: 0.0 };
        if nl.one_way() * dl < 0.0 { s = BarS { kf: self.p.eta, st: SLACK, ny: 0.0 }; }
        else if nl.lim[side] > 0.0 && n.abs() > nl.lim[side] * (1.0 + 1e-9) {
            if !nl.yields {
                self.s.bars[k] = BarS { kf: 1.0, st: BROKEN, ny: 0.0 };
                self.events.push((self.lam, b, N_T[side]));
                return true;
            }
            // N = k·δ up to the strength, then constant: no axial stiffness, the force on the nodes – the same law as a
            // secant stiffness, but settled at once
            s = BarS { kf: self.p.eta, st: YIELD, ny: if side == 0 { nl.lim[0] } else { -nl.lim[1] } };
        }
        if s.st != old.st {
            self.events.push((self.lam, b, match s.st { SLACK => "luzuje się", YIELD => Y_T[side],
                                                        _ => if nl.one_way() > 0.0 { "napina się" } else { UNLOAD } }));
        }
        self.s.bars[k] = s;
        s.st != old.st || s.ny != old.ny
    }

    /// Iterations at the load lam · f from the present state (ok – the level reached): the solution and whether the states
    /// settled; None – the structure falls apart.
    fn solve_at(&mut self, lam: f64, ok: f64) -> Result<Option<(Vec<f64>, bool)>, String> {
        self.lam = lam;
        for c in &mut self.s.tc { c.nf = [0; 3]; c.lock = [false; 3]; }
        for c in &mut self.s.sc { c.nf = [0; 2]; c.lock = [false; 2]; }
        let mut last = Vec::new();
        let threads = self.threads.clone();
        for _ in 0..self.p.maxit {
            let Some(u) = threads.run(|| self.displacements(lam))? else { return Ok(None) };
            if umax(&u) > 0.25 * self.size { return Ok(None); }
            if !threads.run(|| self.update(&u)) { return Ok(Some((u, true))); }
            let n = self.cracked();
            (self.report)(ok, lam, n)?;
            last = u;
        }
        Ok(Some((last, false)))
    }

    fn solve(mut self, fl: &[[f64; 12]]) -> Result<Out, String> {
        const VARIABLE: &str = "model jest geometrycznie zmienny (za mało podpór lub nie połączone elementy)";
        let u1 = self.displacements(1.0)?.ok_or(VARIABLE)?;
        if umax(&u1) > 1e3 * self.size { return Err(VARIABLE.into()); }
        let lam_cr = self.first_crack(&u1);
        let (mut hist, mut warn, mut collapse) = (Vec::new(), Vec::new(), None);
        let mut ok = 0.0;
        let mut saved = self.s.clone();
        // between two cracks nothing changes under a proportional load – the next level is exact and a failure there is
        // final; only the strengths of the bars need a search for the level
        let exact = self.bars.iter().all(|&b| self.nl[b].lim == [0.0; 4]);
        let mut lam = lam_cr.min(1.0);
        loop {
            match self.solve_at(lam, ok)? {
                None => {
                    self.s = saved.clone();
                    self.events.truncate(saved.events);
                    if !exact && lam - ok > 2e-3 { lam = ok + 0.5 * (lam - ok); continue; }
                    collapse = Some(MECH);
                    if exact { ok = lam * (1.0 - 1e-9); }
                    break;
                }
                Some((u, settled)) => {
                    if !settled { warn.push(lam); }
                    ok = lam;
                    self.s.events = self.events.len();
                    saved = self.s.clone();
                    let n = self.cracked();
                    hist.push((lam, n, umax(&u)));
                    (self.report)(ok, lam, n)?;
                    if lam >= 1.0 { break; }
                    let nxt = if lam > 0.0 { self.threads.run(|| self.first_crack(&u)) * lam * (1.0 + 1e-7) } else { lam_cr };
                    lam = nxt.max(lam + 1e-4).min(1.0);
                }
            }
        }
        let lam = if collapse.is_some() { ok } else { 1.0 };
        let u = if lam > 0.0 { self.displacements(lam)?.ok_or(MECH)? } else { vec![0.0; self.f.len()] };
        // the results in the final state
        let (nt, ns, nb) = (self.m.tn.len(), self.m.sn.len(), self.m.bars.len());
        let (mut ti, mut si, mut bi) = (vec![NONE; nt], vec![NONE; ns], vec![NONE; nb]);
        for (k, t) in self.tets.iter().enumerate() { ti[t.e] = k as u32; }
        for (k, t) in self.shells.iter().enumerate() { si[t.e] = k as u32; }
        for (k, &b) in self.bars.iter().enumerate() { bi[b] = k as u32; }
        let s = &self;
        let td = |e: usize| (ti[e] != NONE && s.s.tc[ti[e] as usize].any()).then(|| s.tet_d(ti[e] as usize).0);
        let sd = |e: usize| (si[e] != NONE).then(|| s.shell_d(si[e] as usize).0);
        let bf = |b: usize| {
            let d = s.m.bar_u(b, &u);
            if bi[b] == NONE { return mul(&s.m.kl[b], &d); }
            let k = bi[b] as usize;
            let (mut f, y) = (mul(&s.bar_k(k), &d), s.yield_f(k));
            for c in 0..12 { f[c] += y[c]; }
            f
        };
        let load: Vec<f64> = s.f.iter().map(|x| x * lam).collect();
        let r = s.m.reactions(&u, &load, td, sd, bf);
        let (_, shell, solid) = s.m.post(&u, fl, td, sd);
        let bars = (0..nb).map(|b| { let mut f = bf(b); for c in 0..12 { f[c] -= fl[b][c] * lam; } f }).collect();
        let mut o = Out { u: Vec::new(), r, lam, lam_cr, collapse, hist, events: s.events.clone(), warn, bars, shell, solid, state: vec![EL; nb],
                          tq: vec![[[0.0; 3]; 3]; nt], tc: vec![[false; 3]; nt], to: vec![[false; 3]; nt],
                          sv: vec![[[0.0; 3]; 2]; ns], sc: vec![[false; 2]; ns], so: vec![[false; 2]; ns] };
        for (k, &b) in s.bars.iter().enumerate() { o.state[b] = s.s.bars[k].st; }
        for (k, t) in s.tets.iter().enumerate() { o.tq[t.e] = s.s.tq[k]; o.tc[t.e] = s.s.tc[k].cr; o.to[t.e] = s.s.tc[k].op; }
        for (k, t) in s.shells.iter().enumerate() {
            let ([c, d], r) = (s.s.scs[k], &s.m.sg[t.e].r);
            o.sv[t.e] = [[0, 1, 2].map(|i| c * r[0][i] + d * r[1][i]), [0, 1, 2].map(|i| c * r[1][i] - d * r[0][i])];
            o.sc[t.e] = s.s.sc[k].cr;
            o.so[t.e] = s.s.sc[k].op;
        }
        o.u = u;
        Ok(o)
    }
}
