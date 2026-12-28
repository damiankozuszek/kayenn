//! Snow carried by the wind around a building: the concentration of the falling snow in the mean flow (advection, eddy
//! diffusion, the fall), its exchange with the surfaces below (settling, erosion above the threshold of the friction velocity),
//! then what happens on the roofs: sliding down, falling on lower roofs, the angle of repose.

use crate::cfdpy::{guard, out, rows};
use pyo3::prelude::*;
use pyo3::types::PyByteArray;

pub const X: u8 = 1; // a wall between the cell and the next one along x
pub const Y: u8 = 2;
pub const Z: u8 = 4;
pub const SOLID: u8 = 8;
pub const BED: u8 = 16; // a surface right under the cell

/// The steady concentration (1 – in the undisturbed snowfall): n – the cells of the size d [m], u – the velocity and the eddy
/// diffusivity [m/s, m²/s], fall – the falling speed, e – the erosion a surface could give in units of the snowfall.
/// Returns what stays on the surface under every cell (1 – the snowfall itself).
pub fn drift(n: [usize; 3], d: f64, u: &[[f32; 4]], flag: &[u8], e: &[f32], fall: f64, most: usize) -> Result<Vec<f32>, String> {
    let m = n[0] * n[1] * n[2];
    if u.len() != m || flag.len() != m || e.len() != m { return Err("pole prędkości śniegu".into()); }
    let st = [1, n[0], n[0] * n[1]];
    // coefficients: the inflow from the six neighbours, the sum with what leaves
    let mut c = vec![[0.0f32; 8]; m];
    let mut c0 = vec![0.0f32; m];                        // (the inflow of the undisturbed snow)
    for k in 0..n[2] { for j in 0..n[1] { for i in 0..n[0] {
        let p = i + n[0] * j + st[2] * k;
        if flag[p] & SOLID != 0 { continue; }
        let at = [i, j, k];
        let mut s = 0.0;
        for a in 0..3 {
            for (sg, side) in [(-1.0, 0usize), (1.0, 1usize)] {
                let edge = if side == 0 { at[a] == 0 } else { at[a] + 1 == n[a] };
                let wall = if side == 1 { flag[p] & (1 << a) != 0 } else { !edge && flag[p - st[a]] & (1 << a) != 0 };
                if wall { continue; }
                if edge {
                    if a == 2 && side == 0 { continue; }              // the ground
                    if a == 0 && side == 1 { continue; }              // the outlet
                    let mut g = (-sg * u[p][a] as f64).max(0.0) + u[p][3] as f64 / d;
                    if a == 2 { g += fall; }
                    c0[p] += g as f32;
                    s += g;
                    continue;
                }
                let q = if side == 0 { p - st[a] } else { p + st[a] };
                if flag[q] & SOLID != 0 { continue; }
                let v = 0.5 * (u[p][a] + u[q][a]) as f64;
                let mut g = (-sg * v).max(0.0) + 0.5 * (u[p][3] + u[q][3]) as f64 / d;
                if a == 2 && side == 1 { g += fall; }
                c[p][2 * a + side] = g as f32;
                s += g;
            }
        }
        // the fall: all of it leaves downwards, what came from above has been counted in
        let above = k + 1 == n[2] || (flag[p] & Z == 0 && flag[p + st[2]] & SOLID == 0);
        c[p][6] = (s + if above { 0.0 } else { fall }) as f32;
        c[p][7] = if flag[p] & BED != 0 { fall as f32 } else { 0.0 };
    } } }
    let mut f = vec![1.0f32; m];
    let go = |f: &mut [f32], back: bool| -> f32 {
        let mut far = 0.0f32;
        for k in (0..n[2]).rev() { for jj in 0..n[1] {
            let j = if back { n[1] - 1 - jj } else { jj };
            for ii in 0..n[0] {
                let i = if back { n[0] - 1 - ii } else { ii };
                let p = i + n[0] * j + st[2] * k;
                let a = &c[p];
                if a[6] <= 0.0 { continue; }
                let mut r = c0[p];
                if a[0] > 0.0 { r += a[0] * f[p - 1]; }
                if a[1] > 0.0 { r += a[1] * f[p + 1]; }
                if a[2] > 0.0 { r += a[2] * f[p - st[1]]; }
                if a[3] > 0.0 { r += a[3] * f[p + st[1]]; }
                if a[4] > 0.0 { r += a[4] * f[p - st[2]]; }
                if a[5] > 0.0 { r += a[5] * f[p + st[2]]; }
                // a surface gives back at most what falls on it: x·s = r + v·min(e, x)
                let mut x = (r + a[7] * e[p]) / a[6];
                if a[7] > 0.0 && x < e[p] { x = r / (a[6] - a[7]).max(1e-3 * a[6]); }
                far = far.max((x - f[p]).abs());
                f[p] = x;
            }
        } }
        far
    };
    for it in 0..most {
        if crate::geom::cancelled() { return Err(crate::geom::CANCELLED.into()); }
        if go(&mut f, it % 2 == 1) < 2e-4 { break; }
    }
    Ok((0..m).map(|p| if flag[p] & BED != 0 && flag[p] & SOLID == 0 { (f[p] - e[p]).max(0.0) } else { 0.0 }).collect())
}

/// Snow blown along the surfaces in plan (saltation) while it falls: q – the transport in the gusts towards +x, −x, +y, −y [kg/ms],
/// land – the falling snow that reaches the surface (1 – all of it), wall – the top of the walls on the faces towards +x, +y (parapets;
/// 0 – none), lee – 0 in the open wind, 1 – in the back flow, 2 – where the wind has left the surface; total – the snowfall [kg/m²]
/// coming at `rate` [kg/m²s], dens – [kg/m³], trap – the part of the snow carried over an edge or a ridge that stays behind it.
/// Over an edge it falls on the surface below, a wall stops it. Returns what lies on every cell [kg/m²].
#[allow(clippy::too_many_arguments)]
pub fn blow(nx: usize, ny: usize, d: f64, h: &[f32], tan: &[f32], q: &[[f32; 4]], land: &[f32], wall: &[[f32; 2]], lee: &[u8],
            total: f64, rate: f64, dens: f64, trap: f64) -> Result<Vec<f32>, String> {
    let m = nx * ny;
    let roof = |p: usize| h[p] > 0.3;
    // the faces: from a cell to where its snow goes
    struct Way { from: u32, to: u32, q: f64, keep: f64, wall: f64, spread: Vec<(u32, f32)> }
    let mut ways: Vec<Way> = Vec::new();
    for p in 0..m {
        if !roof(p) { continue; }
        let (i, j) = ((p % nx) as isize, (p / nx) as isize);
        for (a, e) in [[1isize, 0isize], [-1, 0], [0, 1], [0, -1]].into_iter().enumerate() {
            let v = q[p][a] as f64;
            let (x, y) = (i + e[0], j + e[1]);
            if v <= 0.0 || x < 0 || y < 0 || x >= nx as isize || y >= ny as isize { continue; }
            let t = x as usize + nx * y as usize;
            let up = 0.3 + 1.5 * d as f32 * tan[p].max(if roof(t) { tan[t] } else { 0.0 });
            if h[t] - h[p] > up { continue; }                                  // (a wall)
            let b = wall[if a % 2 == 0 { p } else { t }][a / 2];
            let keep = if lee[p] == 0 && lee[t] == 2 { trap } else { 1.0 };
            let mut w = Way { from: p as u32, to: t as u32, q: v, keep, wall: b as f64, spread: Vec::new() };
            if h[p] - h[t] > up {
                if roof(t) {                                   // falls: a triangle as long as twice the step
                    let ls = (2.0 * (h[p] - h[t]) as f64).clamp(2.0 * d, 15.0) / d;
                    let k = ls.ceil() as isize;
                    for r in 0..k {
                        let (x, y) = (x + r * e[0], y + r * e[1]);
                        if x < 0 || y < 0 || x >= nx as isize || y >= ny as isize { break; }
                        let z = x as usize + nx * y as usize;
                        let g = (1.0 - (r as f64 + 0.5) / ls).max(0.0) as f32;
                        if !roof(z) || (h[z] - h[t]).abs() > 0.5 + (r as f32 + 1.5) * d as f32 * tan[t] { break; }
                        w.spread.push((z as u32, g));
                    }
                    let all: f32 = (0..k).map(|r| (1.0 - (r as f64 + 0.5) / ls).max(0.0) as f32).sum();
                    for x in w.spread.iter_mut() { x.1 *= trap as f32 / all; }  // (what lands beyond the roof is lost)
                }
                w.to = u32::MAX;
            }
            ways.push(w);
        }
    }
    let n = 600;
    let dt = total / rate / n as f64;
    let mut s = vec![0.0f64; m];
    let (mut out, mut have) = (vec![0.0f64; m], vec![0.0f64; m]);
    for _ in 0..n {
        if crate::geom::cancelled() { return Err(crate::geom::CANCELLED.into()); }
        for p in 0..m { if roof(p) { s[p] += land[p] as f64 * rate * dt; } }
        out.fill(0.0);
        for w in &ways { out[w.from as usize] += w.q * dt / d; }
        for p in 0..m { have[p] = if out[p] > s[p] { s[p] / out[p] } else { 1.0 }; }
        for w in &ways {
            let p = w.from as usize;
            let g = w.q * dt / d * have[p];
            let top = h[p] as f64 + s[p] / dens;
            if w.wall > top + 0.05 { continue; }                                // (a parapet not buried yet)
            if w.to != u32::MAX {
                let t = w.to as usize;
                // (uphill over a drift steeper than the angle of repose – no way)
                if h[t] as f64 + s[t] / dens > top + (0.4 + tan[p] as f64) * d + 0.05 { continue; }
                s[t] += g * w.keep;
            }
            s[p] -= g;
            for &(t, k) in &w.spread { s[t as usize] += g * k as f64; }
        }
        for x in s.iter_mut() { *x = x.max(0.0); }
    }
    Ok(s.into_iter().map(|x| x as f32).collect())
}

const RISE: f32 = 0.25; // the slope of the snow of a drift against the roof (a drift – about four times as long as high)
const REACH: f32 = 0.125; // the shelter of an obstacle ends eight heights from it

/// The drifts as the wind shapes them: snow blown into the shelter of a wall or into a valley goes on to its deepest place and fills it from there,
/// with the slope RISE; no drift is steeper than that nor higher than what makes it. The amount of the snow does not change (besides what stands
/// over the shelter).
#[allow(clippy::too_many_arguments)]
fn shape(nx: usize, ny: usize, d: f32, h: &[f32], down: &[[f32; 3]], keep: &[f32], wall: &[[f32; 2]], s: &mut [f32], free: f32, g: f32) {
    let m = nx * ny;
    let roof = |p: usize| h[p] > 0.3;
    let one = |p: usize, q: usize| roof(p) && roof(q) && (h[p] - h[q]).abs() <= 0.3 + 1.5 * d * down[p][2].max(down[q][2]);
    let next = |p: usize| [(if p % nx + 1 < nx { p + 1 } else { p }, 0usize), (if p + nx < m { p + nx } else { p }, 1)];
    // the walls at the cells, what stands beside them
    let (mut foot, mut top, mut hill) = (vec![0.0f32; m], h.to_vec(), h.to_vec());
    for p in 0..m { for (q, a) in next(p) {
        if q == p { continue; }
        let w = wall[p][a].max(h[p]).max(h[q]);
        for (c, e) in [(p, q), (q, p)] {
            if roof(c) && w - h[c] > 0.3 && (!one(c, e) || wall[p][a] - h[c] > 0.3) { foot[c] = foot[c].max(w - h[c]); }
        }
        if roof(p) { top[p] = top[p].max(wall[p][a]); }
        if roof(q) { top[q] = top[q].max(wall[p][a]); }
    } }
    // their reach: along the roof, over everything
    let ring: [(isize, isize, f32); 4] = [(-1, 0, 1.0), (0, -1, 1.0), (-1, -1, 1.414), (1, -1, 1.414)];
    for _ in 0..3 { for back in [false, true] { for n in 0..m {
        let p = if back { m - 1 - n } else { n };
        let (i, j, sg) = ((p % nx) as isize, (p / nx) as isize, if back { -1 } else { 1 });
        for (a, b, l) in ring {
            let (x, y) = (i + sg * a, j + sg * b);
            if x < 0 || y < 0 || x >= nx as isize || y >= ny as isize { continue; }
            let q = x as usize + nx * y as usize;
            top[p] = top[p].max(top[q] - l * d * REACH);
            if one(p, q) {
                foot[p] = foot[p].max(foot[q] - l * d * REACH);
                hill[p] = hill[p].max(hill[q] - l * d * REACH);
            }
        }
    } } }
    // valleys: something higher on both sides
    let mut deep = foot;
    let mut line = |at: &dyn Fn(usize) -> usize, n: usize| {
        let (mut a, mut b) = (vec![0.0f32; n], vec![0.0f32; n]);
        for k in 0..n { a[k] = h[at(k)].max(if k > 0 { a[k - 1] - d * REACH } else { 0.0 }); }
        for k in (0..n).rev() { b[k] = h[at(k)].max(if k + 1 < n { b[k + 1] - d * REACH } else { 0.0 }); }
        for k in 0..n { let p = at(k); if roof(p) { deep[p] = deep[p].max(a[k].min(b[k]) - h[p]); } }
    };
    for j in 0..ny { line(&|k| j * nx + k, nx); }
    for i in 0..nx { line(&|k| k * nx + i, ny); }
    let sl = RISE * d * g;
    for it in 0..4000 {
        let mut far = 0.0f32;
        for n in 0..m {
            let p = if it % 2 == 0 { n } else { m - 1 - n };
            for (q, _) in next(p) {
                if q == p || !one(p, q) { continue; }
                let z = deep[q] - deep[p];
                // the difference q − p the place asks for
                let (lo, hi) = if z > 0.02 * d { (sl, sl) } else if z < -0.02 * d { (-sl, -sl) } else { (-sl, sl) };
                let e = s[q] - s[p];
                let (a, b, v, blown) = if e < lo { (p, q, 0.5 * (lo - e), e >= -sl) } else if e > hi { (q, p, 0.5 * (e - hi), e <= sl) } else { continue };
                let v = v.min(if blown { s[a] - free * keep[a] } else { s[a] });      // (the even cover stays where it fell)
                if v <= 0.0 { continue; }
                s[a] -= v;
                s[b] += v;
                far = far.max(v);
            }
        }
        if far < 2e-4 * free { break; }
    }
    // up to the top of the wall; behind a ridge – with the snow lying on it
    for p in 0..m { if roof(p) { s[p] = s[p].min((g * (top[p] - h[p])).max(free + g * (hill[p] - h[p]))); } }
}

/// The snow s [kN/m²] on the cells in plan (nx × ny of the size d): h – the height of the surface (the ground – 0), down – the
/// direction of the steepest fall and the slope tan α, keep – the part that a roof so steep keeps. free – the snow on the ground
/// sk (the drift higher than the steps and the walls beside it is blown away), wall – the top of the walls on the faces towards +x, +y, g – the weight density.
#[allow(clippy::too_many_arguments)]
pub fn settle(nx: usize, ny: usize, d: f64, h: &[f32], down: &[[f32; 3]], keep: &[f32], wall: &[[f32; 2]], s: &mut [f32], free: f32, g: f32) {
    let roof = |p: usize| h[p] > 0.3;
    // sliding: down to a roof under the edge
    let mut add = vec![0.0f32; s.len()];
    for p in 0..s.len() {
        if !roof(p) || down[p][2] < 0.26 || s[p] <= 0.0 { continue; }                          // (up to 15° – nothing slides)
        let slid = (s[p] * (1.0 - keep[p])).max(0.5 * s[p]);                                      // (5.3.6(1): a half of it)
        let (mut x, mut y, mut q) = ((p % nx) as f32 + 0.5, (p / nx) as f32 + 0.5, p);
        let mut v = [down[p][0], down[p][1]];
        for _ in 0..4 * (nx + ny) {
            x += 0.5 * v[0];
            y += 0.5 * v[1];
            if x < 0.0 || y < 0.0 || x >= nx as f32 || y >= ny as f32 { break; }
            let t = x as usize + nx * y as usize;
            if t == q { continue; }
            let fall = h[q] - h[t];
            if fall > (1.6 * d as f32 * down[q][2]).max(0.0) + 0.5 {
                if roof(t) {                              // on a lower roof: a triangle ls = 2h, 5–15 m (5.8)
                    let ls = (2.0 * fall).clamp(5.0, 15.0) / d as f32;
                    let k = (ls * 2.0) as usize;
                    for r in 0..k {
                        let z = (r as f32 + 0.5) / k as f32;
                        let (a, b) = (x + z * ls * v[0], y + z * ls * v[1]);
                        if a < 0.0 || b < 0.0 || a >= nx as f32 || b >= ny as f32 { break; }
                        let w = a as usize + nx * b as usize;
                        if (h[w] - h[t]).abs() > 0.5 + ls * d as f32 * down[t][2] { break; }
                        add[w] += slid * 2.0 * (1.0 - z) / k as f32;
                    }
                }
                break;
            }
            if fall < -0.6 * d as f32 { break; }              // (against a wall, up a slope)
            q = t;
            if down[t][2] > 0.02 { v = [down[t][0], down[t][1]]; }
        }
    }
    for p in 0..s.len() { s[p] = s[p] * keep[p] + add[p]; }
    shape(nx, ny, d as f32, h, down, keep, wall, s, free, g);
    // the angle of repose of about 50°
    let lim = 1.2 * d as f32;
    for _ in 0..400 {
        let mut far = 0.0f32;
        for p in 0..s.len() {
            for q in [if p % nx + 1 < nx { p + 1 } else { p }, p + nx] {
                if q == p || q >= s.len() || (h[p] - h[q]).abs() > lim || !roof(p) || !roof(q) { continue; }
                let z = (h[p] + s[p] / g) - (h[q] + s[q] / g);
                if z.abs() <= lim + 1e-3 { continue; }
                let (a, b) = if z > 0.0 { (p, q) } else { (q, p) };
                let m = ((z.abs() - lim) * 0.5 * g).min(s[a]);
                s[a] -= m;
                s[b] += m;
                far = far.max(m);
            }
        }
        if far < 1e-3 * free { break; }
    }
}

/// u – f32 ×4 per cell, flag – u8, e – f32; → what stays on the surfaces under the cells (f32).
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn snow_drift<'py>(py: Python<'py>, n: [usize; 3], d: f64, u: &[u8], flag: &[u8], e: &[u8], fall: f64, most: usize)
                       -> PyResult<Bound<'py, PyByteArray>> {
    let (u, e) = (rows::<f32, 4>(u), rows::<f32, 1>(e).into_iter().map(|[x]| x).collect::<Vec<f32>>());
    Ok(out(py, &guard(py, move || drift(n, d, &u, flag, &e, fall, most))?))
}

/// h, tan, land – f32 per cell in plan, q – f32 ×4, wall – f32 ×2, lee – u8; → the snow lying on the cells [kg/m²] (f32).
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn snow_blow<'py>(py: Python<'py>, nx: usize, ny: usize, d: f64, h: &[u8], tan: &[u8], q: &[u8], land: &[u8], wall: &[u8], lee: &[u8],
                      total: f64, rate: f64, dens: f64, trap: f64) -> PyResult<Bound<'py, PyByteArray>> {
    let one = |b: &[u8]| rows::<f32, 1>(b).into_iter().map(|[x]| x).collect::<Vec<f32>>();
    let (h, tan, land, q, wall) = (one(h), one(tan), one(land), rows::<f32, 4>(q), rows::<f32, 2>(wall));
    if [h.len(), tan.len(), land.len(), q.len(), wall.len(), lee.len()].iter().any(|&x| x != nx * ny) {
        return Err(pyo3::exceptions::PyRuntimeError::new_err("śnieg w rzucie"));
    }
    Ok(out(py, &guard(py, move || blow(nx, ny, d, &h, &tan, &q, &land, &wall, lee, total, rate, dens, trap))?))
}

/// h, keep, s – f32 per cell in plan, wall – f32 ×2, down – f32 ×3; → the settled snow (f32).
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn snow_settle<'py>(py: Python<'py>, nx: usize, ny: usize, d: f64, h: &[u8], down: &[u8], keep: &[u8], wall: &[u8], s: &[u8], free: f32,
                        g: f32) -> PyResult<Bound<'py, PyByteArray>> {
    let one = |b: &[u8]| rows::<f32, 1>(b).into_iter().map(|[x]| x).collect::<Vec<f32>>();
    let (h, keep, wall, mut s, down) = (one(h), one(keep), rows::<f32, 2>(wall), one(s), rows::<f32, 3>(down));
    if [h.len(), keep.len(), wall.len(), s.len(), down.len()].iter().any(|&x| x != nx * ny) {
        return Err(pyo3::exceptions::PyRuntimeError::new_err("śnieg w rzucie"));
    }
    Ok(out(py, &guard(py, move || { settle(nx, ny, d, &h, &down, &keep, &wall, &mut s, free, g); Ok(s) })?))
}
