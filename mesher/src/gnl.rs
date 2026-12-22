//! Large displacements of the axial bars (cables, compression-only and pinned bars): one load solved by Newton's
//! method with a line search on the total potential energy. An axial bar is a corotational truss – its force follows
//! the present length and direction (N = EA/L₀ · (l − L₀); a cable only in tension, a compression-only bar only in
//! compression; a bar that yields keeps its strength). The other elements stay linear (small displacements). The
//! energy of such a model is convex in the displacements, so the solution is unique and Newton's method with the line
//! search reaches it from any start – also a straight cable with no tension, which the linear analysis cannot carry
//! (its stiffness across is zero: it carries a load only after it has sagged).
//! The load grows in steps; a bar that reaches a strength it does not yield at – the analysis stops at that load
//! (found by bisection): the collapse.

use crate::elem::*;
use crate::fem::*;
use crate::nl::{Nl, Out, Event, Report, CABLE, STRUT, EL, SLACK, YIELD, N_T};

const STEPS: [f64; 4] = [0.25, 0.5, 0.75, 1.0];
const MAX_IT: usize = 200;
/// the tension of the tangent across a bar, at least this part of EA (a straight cable with no force: the first step)
const N_FLOOR: f64 = 1e-6;

struct Ax { b: usize, i: usize, j: usize, k: f64, l0: f64, sg: f64, nt: f64, nc: f64, yields: bool }

/// The state of an axial bar at the displacements u: length, direction, force, the energy, the tangent along it.
fn state(m: &Fem, a: &Ax, u: &[f64]) -> (f64, [f64; 3], f64, f64, f64) {
    let (xi, xj) = (m.x[a.i], m.x[a.j]);
    let d: [f64; 3] = std::array::from_fn(|c| xj[c] + u[6 * a.j + c] - xi[c] - u[6 * a.i + c]);
    let l = (d[0] * d[0] + d[1] * d[1] + d[2] * d[2]).sqrt().max(1e-12 * a.l0);
    let e = [d[0] / l, d[1] / l, d[2] / l];
    let s = l - a.l0;
    let mut n = a.k * s;
    let mut w = 0.5 * a.k * s * s;
    let mut kt = a.k;
    if a.sg > 0.0 && n < 0.0 || a.sg < 0.0 && n > 0.0 { n = 0.0; w = 0.0; kt = 0.0; }    // (a slack cable)
    if a.yields {
        if a.nt > 0.0 && n > a.nt { w = a.nt * a.nt / (2.0 * a.k) + a.nt * (s - a.nt / a.k); n = a.nt; kt = 0.0; }
        if a.nc > 0.0 && n < -a.nc { w = a.nc * a.nc / (2.0 * a.k) - a.nc * (s + a.nc / a.k); n = -a.nc; kt = 0.0; }
    }
    (l, e, n, w, kt)
}

pub fn run(m: &mut Fem, nl: &[Nl], f0: &[f64], fl: &[[f64; 12]], report: Report<'_>) -> Result<Out, String> {
    let nb = m.bars.len();
    let ax: Vec<Ax> = (0..nb).filter(|&b| nl[b].work != 0).map(|b| {
        let bar = &m.bars[b];
        Ax { b, i: m.bn[b][0] as usize, j: m.bn[b][1] as usize, k: bar.e * bar.a / bar.l, l0: bar.l,
             sg: match nl[b].work { CABLE => 1.0, STRUT => -1.0, _ => 0.0 }, nt: nl[b].lim[0], nc: nl[b].lim[1], yields: nl[b].yields }
    }).collect();
    let is_ax: Vec<bool> = { let mut v = vec![false; nb]; for a in &ax { v[a.b] = true; } v };
    // the linear part: every element but the axial bars
    let mut lin = m.values();
    {
        let kl = &m.kl;
        m.add_bars(&mut lin, |b| if is_ax[b] { None } else { Some(kl[b]) });
    }
    // the load at λ = 1: the nodal one and the bar loads (the axial bars – their forces at the nodes, no moments)
    let mut fr = f0.to_vec();                          // (at the nodes – what the reactions are measured against)
    for b in 0..nb {
        if is_ax[b] {
            let mut q = fl[b];
            for c in [3, 4, 5, 9, 10, 11] { q[c] = 0.0; }
            m.bar_add(&mut fr, b, &q, 1.0);
        }
    }
    let mut f = fr.clone();
    for b in 0..nb { if !is_ax[b] { m.bar_add(&mut f, b, &fl[b], 1.0); } }
    let n = m.pat.n;
    let free = m.pat.free.clone();
    let fmax = f.iter().fold(0.0f64, |a, v| a.max(v.abs())).max(1e-12);
    let size = m.size();
    let mut u = vec![0.0; 6 * m.x.len()];
    let mut events: Vec<Event> = Vec::new();

    // the energy and the residual (free DOF) at u for the load λ
    let energy = |m: &Fem, u: &[f64], lam: f64| -> f64 {
        let x: Vec<f64> = free.iter().map(|&d| u[d as usize]).collect();
        let y = m.pat.mul(&lin, &x, 1);
        let mut e = 0.5 * x.iter().zip(&y).map(|(a, b)| a * b).sum::<f64>();
        for a in &ax { e += state(m, a, u).3; }
        e - lam * free.iter().map(|&d| f[d as usize] * u[d as usize]).sum::<f64>()
    };
    let residual = |m: &Fem, u: &[f64], lam: f64| -> Vec<f64> {
        let x: Vec<f64> = free.iter().map(|&d| u[d as usize]).collect();
        let mut g = m.pat.mul(&lin, &x, 1);
        let mut fc = vec![0.0; u.len()];
        for a in &ax {
            let (_, e, nn, _, _) = state(m, a, u);
            for c in 0..3 { fc[6 * a.i + c] -= nn * e[c]; fc[6 * a.j + c] += nn * e[c]; }
        }
        for (k, &d) in free.iter().enumerate() { g[k] += fc[d as usize] - lam * f[d as usize]; }
        g
    };

    // Newton at the load λ from the present u; false – no convergence
    let solve_at = |m: &mut Fem, u: &mut Vec<f64>, lam: f64| -> Result<bool, String> {
        for _ in 0..MAX_IT {
            let g = residual(m, u, lam);
            // the tangent: the linear part and every axial bar (along – its tangent, across – N / l, at least the floor)
            let mut v = lin.clone();
            let blocks: Vec<([u32; 2], Sq<3>)> = ax.iter().map(|a| {
                let (l, e, nn, _, kt) = state(m, a, u);
                let ng = nn.max(N_FLOOR * a.k * a.l0) / l;
                let kb: Sq<3> = std::array::from_fn(|r| std::array::from_fn(|c| kt * e[r] * e[c] + ng * ((r == c) as u8 as f64 - e[r] * e[c])));
                ([a.i as u32, a.j as u32], kb)
            }).collect();
            m.pat.scatter(&mut v, blocks.len(), 3, |e| &blocks[e].0[..], |e, a, b, r, c| if a == b { blocks[e].1[r][c] } else { -blocks[e].1[r][c] });
            m.stabilise(&mut v, false);              // (the DOF with no stiffness now – held)
            let gmax = (0..n).filter(|&k| !m.dead[k]).map(|k| g[k].abs()).fold(0.0, f64::max);
            if gmax <= 1e-9 * fmax.max(1e-9) { return Ok(true); }
            if !m.factor(&v)? { return Err(MECH.into()); }
            let mut rhs = vec![0.0; u.len()];
            for (k, &d) in free.iter().enumerate() { rhs[d as usize] = -g[k]; }
            let du = m.solve(&rhs);
            // the line search: the energy must go down
            let e0 = energy(m, u, lam);
            let slope: f64 = free.iter().enumerate().map(|(k, &d)| g[k] * du[d as usize]).sum();
            let mut s = 1.0;
            let mut ok = false;
            for _ in 0..40 {
                let t: Vec<f64> = u.iter().zip(&du).map(|(a, b)| a + s * b).collect();
                if energy(m, &t, lam) <= e0 + 1e-4 * s * slope + 1e-14 * e0.abs() { *u = t; ok = true; break; }
                s *= 0.5;
            }
            if !ok { return Ok(false); }
            let dmax = du.iter().fold(0.0f64, |a, v| a.max(v.abs())) * s;
            if dmax > 1e6 * size { return Err(MECH.into()); }
            if dmax <= 1e-13 * size { return Ok(true); }
        }
        Ok(false)
    };

    // a strength reached that the bar does not yield at: the first one
    let broken = |m: &Fem, u: &[f64]| -> Option<(usize, bool)> {
        for a in &ax {
            if a.yields { continue; }
            let nn = state(m, a, u).2;
            if a.nt > 0.0 && nn > a.nt { return Some((a.b, true)); }
            if a.nc > 0.0 && nn < -a.nc { return Some((a.b, false)); }
        }
        None
    };
    let mut lam = 0.0;
    let mut collapse: Option<&'static str> = None;
    for &target in &STEPS {
        let u0 = u.clone();
        if !solve_at(m, &mut u, target)? { collapse = Some("brak zbieżności (duże przemieszczenia)"); u = u0; break; }
        if let Some((b, t)) = broken(m, &u) {
            // the load at which the bar fails: bisection
            let (mut lo, mut hi) = (lam, target);
            let mut ul = u0.clone();
            for _ in 0..30 {
                let mid = 0.5 * (lo + hi);
                let mut um = ul.clone();
                if !solve_at(m, &mut um, mid)? { break; }
                if broken(m, &um).is_some() { hi = mid; } else { lo = mid; ul = um; }
                if hi - lo < 1e-6 { break; }
            }
            u = ul;
            lam = lo;
            events.push((lam, b, N_T[!t as usize]));
            report(lam, events.len())?;
            collapse = Some(N_T[!t as usize]);
            solve_at(m, &mut u, lam)?;
            break;
        }
        lam = target;
        report(lam, events.len())?;
    }
    // the results
    let mut out_f = vec![[0.0; 12]; nb];
    let mut st = vec![EL; nb];
    let mut fc = vec![0.0; u.len()];
    for a in &ax {
        let (l, e, nn, _, _) = state(m, a, &u);
        out_f[a.b][0] = -nn;
        out_f[a.b][6] = nn;
        if a.sg != 0.0 && nn == 0.0 && l < a.l0 { st[a.b] = SLACK; }
        if a.yields && (a.nt > 0.0 && nn >= a.nt * (1.0 - 1e-9) || a.nc > 0.0 && nn <= -a.nc * (1.0 - 1e-9)) { st[a.b] = YIELD; }
        for c in 0..3 { fc[6 * a.i + c] -= nn * e[c]; fc[6 * a.j + c] += nn * e[c]; }
    }
    for b in 0..nb {
        if is_ax[b] { continue; }
        let d = m.bar_u(b, &u);
        let mut q = mul(&m.kl[b], &d);
        for c in 0..12 { q[c] -= lam * fl[b][c]; }
        out_f[b] = q;
    }
    let load: Vec<f64> = f.iter().map(|v| v * lam).collect();
    let at: Vec<f64> = fr.iter().map(|v| v * lam).collect();
    let mut r = m.reactions(&u, &at, |_| None, |_| None, |b| if is_ax[b] { [0.0; 12] } else { out_f[b] });
    for d in 0..r.len() { if m.fix[d] { r[d] += fc[d]; } }
    Ok(Out { u, f: out_f, lam, state: st, hinges: vec![[0.0; 4]; nb], gone: vec![false; nb], events, collapse, r, load })
}
