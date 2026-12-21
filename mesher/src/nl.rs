//! The event-to-event analysis of one load of a model with nonlinear bars (cables, compression-only bars, strengths): the
//! load grows in proportion (λ = 0 → 1), between two events the model is linear, so the next event is found exactly.
//! A broken bar is removed and its forces released onto the model (μ = 0 → 1), which may break further bars.

use crate::elem::*;
use crate::fem::*;

pub const EL: u8 = 0;
pub const SLACK: u8 = 1;
pub const YIELD: u8 = 2;
pub const HINGE: u8 = 3;
pub const BROKEN: u8 = 4;
/// the bar behaviour: 0 a bar, 1 a pinned bar, a cable, a compression-only bar
pub const CABLE: u8 = 2;
pub const STRUT: u8 = 3;
const MAX_EVENTS: usize = 3000;
/// the moment hinges: the first end My, Mz, the second end My, Mz → the local DOF
const HDOF: [usize; 4] = [4, 5, 10, 11];
pub const N_T: [&str; 2] = ["zerwanie – rozciąganie", "zniszczenie – ściskanie"];
pub const Y_T: [&str; 2] = ["uplastycznienie – rozciąganie", "uplastycznienie – ściskanie"];
pub const UNLOAD: &str = "odciążenie (sprężysty)";

/// The nonlinear data of a bar: the behaviour, the strengths Nt, Nc, My, Mz (0 – none), yielding (otherwise failure).
#[derive(Clone, Copy)]
pub struct Nl { pub work: u8, pub lim: [f64; 4], pub yields: bool }
impl Nl {
    /// +1 a cable, −1 a compression-only bar, 0 – works both ways
    pub fn one_way(&self) -> f64 { match self.work { CABLE => 1.0, STRUT => -1.0, _ => 0.0 } }
}

pub type Event = (f64, usize, &'static str);
/// Called after every event with (λ, the number of events); Err – stop.
pub type Report<'a> = &'a mut dyn FnMut(f64, usize) -> Result<(), String>;
/// What stops the analysis: the structure falls apart (the results stay) or an error / the user.
pub enum Stop { Collapse(&'static str), Error(String) }
impl From<String> for Stop { fn from(s: String) -> Stop { Stop::Error(s) } }

struct B { st: u8, rel: u16, hinge: [f64; 4], ysign: f64, gone: bool, f: [f64; 12], delta: f64, ke: Sq<12>, fle: [f64; 12] }

struct Rates { du: Vec<f64>, df: Vec<[f64; 12]>, dd: Vec<f64> }
#[derive(Clone, Copy)]
enum Ev { Slack, Taut, N(bool), M(usize, f64) }

/// f – the local end forces of the bars, load – the load reached (global), r – the reactions, gone – broken bars (their
/// loads act no longer), hinges – the sign of the plastic moment at HDOF.
pub struct Out { pub u: Vec<f64>, pub f: Vec<[f64; 12]>, pub lam: f64, pub state: Vec<u8>, pub hinges: Vec<[f64; 4]>,
                 pub gone: Vec<bool>, pub events: Vec<Event>, pub collapse: Option<&'static str>, pub r: Vec<f64>, pub load: Vec<f64> }

pub struct Inc<'a> { m: &'a mut Fem, nl: &'a [Nl], f0: &'a [f64], fl: &'a [[f64; 12]], base: Vec<f64>, b: Vec<B>, u: Vec<f64>,
                     lam: f64, events: Vec<Event>, size: f64, report: Report<'a> }

/// My, Mz at the first and the second end from the end forces f and the uniform load q (both local).
fn end_moments(f: &[f64; 12], q: &[f64; 3], l: f64) -> [f64; 4] {
    [f[4], -f[5], f[4] + l * f[2] + l * l * q[2] / 2.0, -f[5] + l * f[1] + l * l * q[1] / 2.0]
}
fn mean_n(f: &[f64; 12]) -> f64 { (f[6] - f[0]) / 2.0 }

impl<'a> Inc<'a> {
    /// f0 – the load without the bar loads (λ = 1), fl – the equivalent local end loads of the bars.
    pub fn run(m: &'a mut Fem, nl: &'a [Nl], f0: &'a [f64], fl: &'a [[f64; 12]], report: Report<'a>) -> Result<Out, String> {
        let base = m.values();
        let b = (0..m.bars.len()).map(|i| B { st: EL, rel: 0, hinge: [0.0; 4], ysign: 0.0, gone: false, f: [0.0; 12], delta: 0.0,
                                              ke: m.kl[i], fle: fl[i] }).collect();
        let (n, size) = (f0.len(), m.size());
        m.ready = false;
        let mut s = Inc { m, nl, f0, fl, base, b, u: vec![0.0; n], lam: 0.0, events: Vec::new(), size, report };
        let collapse = match s.advance(None) {
            Ok(()) => None,
            Err(Stop::Collapse(c)) => Some(c),
            Err(Stop::Error(e)) => return Err(e),
        };
        let mut load: Vec<f64> = f0.iter().map(|v| v * s.lam).collect();
        let r = s.m.reactions(&s.u, &load, |_| None, |_| None, |b| s.b[b].f);
        for (i, b) in s.b.iter().enumerate() { if !b.gone { s.m.bar_add(&mut load, i, &fl[i], s.lam); } }
        Ok(Out { r, load, f: s.b.iter().map(|b| b.f).collect(), lam: s.lam, state: s.b.iter().map(|b| b.st).collect(),
                 hinges: s.b.iter().map(|b| b.hinge).collect(), gone: s.b.iter().map(|b| b.gone).collect(), events: s.events, collapse, u: s.u })
    }

    fn event(&mut self, b: usize, what: &'static str) -> Result<(), Stop> {
        if self.events.len() >= MAX_EVENTS { return Err(Stop::Collapse("zbyt wiele zmian stanu")); }
        self.events.push((self.lam, b, what));
        Ok((self.report)(self.lam, self.events.len())?)
    }

    /// The stiffness and the equivalent load of a bar after a change of its state.
    fn refresh(&mut self, i: usize) {
        let b = &mut self.b[i];
        self.m.ready = false;
        if b.st == BROKEN { b.ke = [[0.0; 12]; 12]; b.fle = [0.0; 12]; return; }
        b.ke = self.m.kl[i];
        b.fle = self.fl[i];
        let mut k = b.ke;
        for d in 0..12 { if b.rel >> d & 1 == 1 {
            release(&mut b.ke, None, d);
            if d != 6 { release(&mut k, Some(&mut b.fle), d); }      // (a released axial DOF keeps the load of both ends)
        } }
        if b.rel >> 6 & 1 == 1 { b.fle[0] = self.fl[i][0]; b.fle[6] = self.fl[i][6]; }
    }
    fn set(&mut self, i: usize, st: u8, axial_released: bool) {
        self.b[i].st = st;
        if axial_released { self.b[i].rel |= 1 << 6 } else { self.b[i].rel &= !(1 << 6) }
        self.refresh(i);
    }

    /// The rates of the displacements and the bar forces for dλ = 1 (or for the released forces ex, dμ = 1).
    fn rates(&mut self, ex: Option<&[f64]>) -> Result<Rates, Stop> {
        if !self.m.ready {
            let mut v = self.base.clone();
            let b = &self.b;
            self.m.add_bars(&mut v, |i| if b[i].st == BROKEN { None } else { Some(b[i].ke) });
            self.m.stabilise(&mut v, false);
            if !self.m.factor(&v)? { return Err(Stop::Collapse(MECH)); }
        }
        let df = match ex {
            Some(e) => e.to_vec(),
            None => {
                let mut f = self.f0.to_vec();
                for i in 0..self.b.len() { self.m.bar_add(&mut f, i, &self.b[i].fle, 1.0); }
                f
            }
        };
        let big = df.iter().fold(1e-12, |a: f64, v| a.max(v.abs()));
        let lost = |d: usize| !self.m.fix[d] && { let k = self.m.pat.fi[d]; k == NONE || self.m.dead[k as usize] };
        if (0..df.len()).any(|d| df[d].abs() > 1e-9 * big && lost(d)) { return Err(Stop::Collapse("część konstrukcji odpadła")); }
        let du = self.m.solve(&df);
        if umax(&du) > 1e4 * self.size { return Err(Stop::Collapse(MECH)); }
        let mut o = Rates { du, df: Vec::with_capacity(self.b.len()), dd: Vec::with_capacity(self.b.len()) };
        for (i, b) in self.b.iter().enumerate() {
            let d = self.m.bar_u(i, &o.du);
            let mut f = mul(&b.ke, &d);
            if ex.is_none() { for c in 0..12 { f[c] -= b.fle[c]; } }
            o.df.push(f);
            o.dd.push(d[6] - d[0]);
        }
        Ok(o)
    }

    /// The changes that happen at once (a cable at N = 0 being compressed, a slack cable stretched at δ = 0, a yielded
    /// bar unloading); true – something changed.
    fn immediate(&mut self, r: &Rates) -> Result<bool, Stop> {
        let mut ch = false;
        for i in 0..self.b.len() {
            if self.b[i].st == BROKEN { continue; }
            let sg = self.nl[i].one_way();
            if sg != 0.0 {
                let (n, dn) = (mean_n(&self.b[i].f), mean_n(&r.df[i]));
                if self.b[i].st == EL && sg * n <= 1e-9 * n.abs().max(1.0) && sg * dn < -1e-12 {
                    self.set(i, SLACK, true);
                    self.event(i, "luzuje się")?;
                    ch = true;
                } else if self.b[i].st == SLACK && sg * self.b[i].delta >= -1e-12 * self.m.bars[i].l && sg * r.dd[i] > 1e-15 {
                    self.set(i, EL, false);
                    self.event(i, "napina się")?;
                    ch = true;
                }
            }
            if self.b[i].ysign != 0.0 && self.b[i].ysign * r.dd[i] < -1e-15 {
                self.b[i].ysign = 0.0;
                let st = if self.b[i].hinge == [0.0; 4] { EL } else { HINGE };
                self.set(i, st, false);
                self.event(i, UNLOAD)?;
                ch = true;
            }
        }
        Ok(ch)
    }

    /// The nearest event within the rest of the step.
    fn nearest(&self, r: &Rates, load: bool, rest: f64) -> (f64, Option<(usize, Ev)>) {
        let mut best = (rest, None);
        for (i, b) in self.b.iter().enumerate() {
            if b.st == BROKEN { continue; }
            let nl = &self.nl[i];
            let mut hit = |s: f64, e: Ev| if s < best.0 { best = (s.max(0.0), Some((i, e))); };
            let sg = nl.one_way();
            let (n, dn) = (mean_n(&b.f), mean_n(&r.df[i]));
            if sg != 0.0 {
                if b.st == EL && sg * dn < 0.0 && sg * n > 0.0 { hit(-n / dn, Ev::Slack); }
                if b.st == SLACK && sg * r.dd[i] > 0.0 && sg * b.delta < 0.0 { hit(-b.delta / r.dd[i], Ev::Taut); }
            }
            if nl.lim == [0.0; 4] || b.st == SLACK { continue; }
            if b.ysign == 0.0 {
                for (n, dn) in [(-b.f[0], -r.df[i][0]), (b.f[6], r.df[i][6])] {
                    if nl.lim[0] > 0.0 && dn > 0.0 { hit((nl.lim[0] - n) / dn, Ev::N(true)); }
                    if nl.lim[1] > 0.0 && dn < 0.0 { hit((-nl.lim[1] - n) / dn, Ev::N(false)); }
                }
            }
            if nl.work == 0 {
                let l = self.m.bars[i].l;
                let q = |s: f64| if b.gone { [0.0; 3] } else { [0, 1, 2].map(|c| (self.fl[i][c] + self.fl[i][c + 6]) / l * s) };
                let m = end_moments(&b.f, &q(self.lam), l);
                let dm = end_moments(&r.df[i], &q(if load { 1.0 } else { 0.0 }), l);
                for k in 0..4 {
                    let ml = nl.lim[2 + k % 2];
                    if ml > 0.0 && b.hinge[k] == 0.0 && dm[k] != 0.0 { let s = dm[k].signum(); hit((s * ml - m[k]) / dm[k], Ev::M(k, s)); }
                }
            }
        }
        best
    }

    /// From 0 to 1 of the load (ex None) or of the released forces, event by event.
    fn advance(&mut self, ex: Option<&[f64]>) -> Result<(), Stop> {
        let load = ex.is_none();
        let mut t = 0.0;
        while t < 1.0 - 1e-12 {
            let mut r = self.rates(ex)?;
            let mut it = 1;
            while self.immediate(&r)? {
                if it == 60 { return Err(Stop::Collapse("stany cięgien nie ustalają się")); }
                it += 1;
                r = self.rates(ex)?;
            }
            let (s, ev) = self.nearest(&r, load, 1.0 - t);
            for (u, d) in self.u.iter_mut().zip(&r.du) { *u += s * d; }
            for (i, b) in self.b.iter_mut().enumerate() {
                for c in 0..12 { b.f[c] += s * r.df[i][c]; }
                b.delta += s * r.dd[i];
            }
            if load { self.lam += s; }
            t += s;
            let Some((i, ev)) = ev else { break };
            let mut broke = false;
            match ev {
                Ev::Slack => {
                    self.set(i, SLACK, true);
                    let m = mean_n(&self.b[i].f);                   // the mean force is zero now
                    self.b[i].f[0] += m;
                    self.b[i].f[6] -= m;
                    self.event(i, "luzuje się")?;
                }
                Ev::Taut => { self.set(i, EL, false); self.event(i, "napina się")?; }
                Ev::N(tension) => {
                    let k = !tension as usize;
                    if self.nl[i].yields {
                        self.b[i].ysign = if tension { 1.0 } else { -1.0 };
                        self.set(i, YIELD, true);
                        self.event(i, Y_T[k])?;
                    } else { self.event(i, N_T[k])?; broke = true; }
                }
                Ev::M(k, sg) => {
                    if self.nl[i].yields {
                        self.b[i].hinge[k] = sg;
                        if self.b[i].st == EL { self.b[i].st = HINGE; }
                        self.b[i].rel |= 1 << HDOF[k];
                        self.refresh(i);
                        self.event(i, ["przegub plastyczny My (początek pręta)", "przegub plastyczny Mz (początek pręta)",
                                       "przegub plastyczny My (koniec pręta)", "przegub plastyczny Mz (koniec pręta)"][k])?;
                    } else { self.event(i, ["zniszczenie – moment My", "zniszczenie – moment Mz"][k % 2])?; broke = true; }
                }
            }
            if broke {                                              // its forces released onto the rest of the model
                let mut rv = vec![0.0; self.u.len()];
                self.m.bar_add(&mut rv, i, &self.b[i].f, 1.0);
                let b = &mut self.b[i];
                b.st = BROKEN;
                b.gone = true;
                b.f = [0.0; 12];
                self.refresh(i);
                self.advance(Some(&rv))?;
            }
        }
        Ok(())
    }
}
