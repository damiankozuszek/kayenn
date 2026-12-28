//! The finite element model for Python: numpy arrays in and out as bytes. The computation runs without the GIL; a panic
//! becomes an exception.

use crate::{bishop, buck, cell, crack, elem, fem, gnl, nl, rc, rcbar, scalar, sim, slope};
use crate::geom::V3;
use elem::{Bar, ShellP};
use pyo3::exceptions::{PyArithmeticError, PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyByteArray, PyDict};

/// Plain numbers from bytes: rows of n numbers.
fn rows<T: Copy + Default, const N: usize>(b: &[u8]) -> Vec<[T; N]> {
    let s = std::mem::size_of::<[T; N]>();
    let mut v = vec![[T::default(); N]; b.len() / s];
    // SAFETY: plain numbers (f64, u32, u8), the length checked by the division above
    unsafe { std::ptr::copy_nonoverlapping(b.as_ptr(), v.as_mut_ptr() as *mut u8, v.len() * s); }
    v
}
fn nums(b: &[u8]) -> Vec<f64> { rows::<f64, 1>(b).into_iter().map(|[x]| x).collect() }

/// Plain numbers as a bytearray (a writable numpy array without a copy).
fn out<'py, T: Copy>(py: Python<'py>, v: &[T]) -> Bound<'py, PyByteArray> {
    // SAFETY: T – plain numbers without padding (f64, u8, bool and arrays of them)
    PyByteArray::new(py, unsafe { std::slice::from_raw_parts(v.as_ptr() as *const u8, std::mem::size_of_val(v)) })
}

/// Runs without the GIL; an error text or a panic – RuntimeError; cb – the exception of a progress function comes first.
fn run<T: Send>(py: Python<'_>, f: impl FnOnce() -> Result<T, String> + Send) -> PyResult<T> {
    match py.detach(|| std::panic::catch_unwind(std::panic::AssertUnwindSafe(f))) {
        Ok(r) => r.map_err(PyRuntimeError::new_err),
        Err(p) => {
            let t = p.downcast_ref::<String>().cloned().or_else(|| p.downcast_ref::<&str>().map(|s| s.to_string())).unwrap_or_default();
            Err(PyRuntimeError::new_err(format!("błąd wewnętrzny obliczeń: {t}")))
        }
    }
}

/// The progress function of Python called at most every 0.3 s; its exception stops the analysis and is raised again.
struct Cb { f: Option<Py<PyAny>>, last: std::time::Instant, err: Option<PyErr> }
impl Cb {
    fn new(f: Option<Py<PyAny>>) -> Cb { Cb { f, last: std::time::Instant::now(), err: None } }
    fn call(&mut self, a: f64, b: f64, n: usize) -> Result<(), String> {
        let Some(f) = &self.f else { return Ok(()) };
        if self.last.elapsed().as_secs_f64() < 0.3 { return Ok(()); }
        self.last = std::time::Instant::now();
        match Python::attach(|py| f.call1(py, (a, b, n)).map(|_| ())) {
            Ok(()) => Ok(()),
            Err(e) => { self.err = Some(e); Err("przerwano".into()) }
        }
    }
}

/// The progress of the stages of construction: cb(stage, λ, F, points yielding).
struct StageCb(Cb);
impl StageCb {
    fn call(&mut self, s: usize, a: f64, b: f64, n: usize) -> Result<(), String> {
        let Some(f) = &self.0.f else { return Ok(()) };
        if self.0.last.elapsed().as_secs_f64() < 0.3 { return Ok(()); }
        self.0.last = std::time::Instant::now();
        match Python::attach(|py| f.call1(py, (s, a, b, n)).map(|_| ())) {
            Ok(()) => Ok(()),
            Err(e) => { self.0.err = Some(e); Err("przerwano".into()) }
        }
    }
}

/// The laws, the bonds, the contacts of sim.rs from bytes.
#[allow(clippy::type_complexity)]
fn sim_in(m: &fem::Fem, laws: &[u8], bonds: &[u8], touch: &[u8]) -> Result<(Vec<sim::Law>, Vec<sim::Bond>, Vec<[f64; 2]>), String> {
    let laws = rows::<f64, 4>(laws).iter().map(sim::Law::new).collect();
    let bonds: Vec<sim::Bond> = rows::<f64, 34>(bonds).iter().map(|v| sim::Bond { j: v[0] as usize, t: [v[1], v[2], v[3]], a: v[4], k: v[5], c: v[6], f: v[7], red: v[8] != 0.0,
        base: v[9] != 0.0, curve: std::array::from_fn(|i| (v[10 + 2 * i], v[11 + 2 * i])) }).collect();
    if bonds.iter().any(|b| b.j >= m.jn.len()) { return Err("błędny opis przyczepności prętów".into()); }
    let touch: Vec<[f64; 2]> = rows(touch);
    if touch.len() != m.touch.len() { return Err("błędny opis kontaktu".into()); }
    Ok((laws, bonds, touch))
}
/// The yielding bars and shells, large displacements (sim::Flex): large, the sections [(fibres y z A – f64 ×3, fy, H)], per bar the number of its section (i32,
/// −1 – elastic), the hinges as in the model, per shell fy (0 – elastic), H (f64 ×2).
fn warm_in(m: &fem::Fem, w: &[Vec<u8>; 3]) -> Result<fem::Warm, String> {
    if w[0].len() != 24 * m.bars.len() || w[1].len() != 16 * m.sn.len() || w[2].len() != 80 * m.tn.len() { return Err("warm".into()); }
    Ok(m.warm(&rows(&w[0]), &rows(&w[1]), &rows(&w[2])))
}
type FlexIn = (bool, Vec<(Vec<u8>, f64, f64)>, Vec<u8>, Vec<u8>, Vec<u8>);
fn flex_in(m: &fem::Fem, f: Option<FlexIn>) -> Result<sim::Flex, String> {
    let Some((large, secs, bars, rel, shells)) = f else { return Ok(sim::Flex::default()) };
    let secs: Vec<_> = secs.iter().map(|(f, fy, h)| cell::Section { f: rows(f), fy: *fy, h: *h }).collect();
    let bars: Vec<Option<usize>> = rows::<i32, 1>(&bars).iter().map(|v| (v[0] >= 0).then_some(v[0] as usize)).collect();
    let shells: Vec<[f64; 2]> = rows(&shells);
    let ok = |n: usize, of: usize| n == 0 || n == of;
    let rel: Vec<[f64; 12]> = rows(&rel);
    if bars.iter().flatten().any(|&s| s >= secs.len()) || secs.iter().any(|s| s.f.is_empty() || s.fy <= 0.0) || !ok(bars.len(), m.bars.len()) || !ok(rel.len(), m.bars.len()) || !ok(shells.len(), m.sn.len()) {
        return Err("błędny opis uplastycznienia prętów i płyt".into());
    }
    Ok(sim::Flex { large, secs, bars, rel, shells })
}
fn sim_out<'py>(py: Python<'py>, o: &sim::Out) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    for (k, v) in [("U", out(py, &o.u)), ("R", out(py, &o.r)), ("F", out(py, &o.load)), ("from", out(py, &o.from)), ("beam_end", out(py, &o.f)), ("shell", out(py, &o.sh)), ("solid", out(py, &o.s)),
                   ("pe", out(py, &o.pe)), ("pu", out(py, &o.pu)), ("bonds", out(py, &o.bonds)), ("bonds_u", out(py, &o.bonds_u)), ("touch", out(py, &o.touch)), ("touch_u", out(py, &o.touch_u)), ("uc", out(py, &o.uc)), ("state", out(py, &o.state)), ("gone", out(py, &o.gone)),
                   ("faces", out(py, &o.faces.shells)), ("faces_u", out(py, &o.faces_u.shells)), ("fibres", out(py, &o.faces.bars)), ("fibres_u", out(py, &o.faces_u.bars))] { d.set_item(k, v)?; }
    for (k, v) in [("lam", o.lam), ("fs", o.fs), ("lam_el", o.lam_el), ("lam_u", o.lam_u)] { d.set_item(k, v)?; }
    d.set_item("over", o.over)?;
    d.set_item("lost", o.lost)?;
    d.set_item("events", o.events.clone())?;
    d.set_item("steps", o.steps.clone())?;
    d.set_item("factors", o.factors)?;
    Ok(d)
}

fn nlin(work: &[u8], lim: &[u8], yields: &[u8]) -> Vec<nl::Nl> {
    rows::<f64, 4>(lim).into_iter().zip(work).zip(yields).map(|((lim, &work), &y)| nl::Nl { work, lim, yields: y != 0 }).collect()
}

/// The model: x – nodes (f64 ×3), bn – the nodes of the bars (u32 ×2), bp – their data (f64 ×22, elem::Bar::new), sn – the
/// nodes of the shells (u32 ×4, the last 0xFFFFFFFF – a triangle), sp – E ν t drill (f64 ×4), tn – TET10 (u32 ×10), tp – E ν
/// (f64 ×2), fix – the held DOF (u8, 6 per node), spring – f64, 6 per node; rel – the hinges of the bars (f64 ×12, elem::hinges;
/// empty – none), jn, jk – joints of two nodes (u32 ×2, f64 ×36), cn, cp – contacts (u32 ×12, f64 ×12: the axes, kn, kt, the area – fem::Touch).
#[pyclass]
pub struct Model { m: fem::Fem }

#[pymethods]
impl Model {
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(py: Python<'_>, x: &[u8], bn: &[u8], bp: &[u8], sn: &[u8], sp: &[u8], tn: &[u8], tp: &[u8], fix: &[u8], spring: &[u8],
           rel: &[u8], jn: &[u8], jk: &[u8], cn: &[u8], cp: &[u8]) -> PyResult<Model> {
        let m = run(py, || {
            let bars = rows::<f64, 22>(bp).iter().map(|p| Bar::new(p)).collect();
            let sp = rows::<f64, 4>(sp).into_iter().map(|[e, nu, t, drill]| ShellP { e, nu, t, drill }).collect();
            let tm = rows::<f64, 2>(tp).into_iter().map(|[e, nu]| elem::lame(e, nu)).collect();
            let touch = rows::<u32, 12>(cn).into_iter().zip(rows::<f64, 12>(cp))
                .map(|(n, p)| fem::Touch { n, q: std::array::from_fn(|i| [p[3 * i], p[3 * i + 1], p[3 * i + 2]]), kn: p[9], kt: p[10], a: p[11] }).collect();
            fem::Fem::new(rows(x), rows(bn), bars, rows(sn), sp, rows(tn), tm, fix.iter().map(|&b| b != 0).collect(), nums(spring), rows(rel),
                          rows(jn), rows::<f64, 36>(jk).into_iter().map(|k| std::array::from_fn(|i| std::array::from_fn(|j| k[6 * i + j]))).collect(), touch)
        })?;
        Ok(Model { m })
    }

    /// The number of unknowns.
    #[getter]
    fn n(&self) -> usize { self.m.pat.n }
    /// The number of entries of the lower triangle.
    #[getter]
    fn nnz(&self) -> usize { self.m.pat.idx.len() }

    /// The assembly and the factorisation of the linear model; a mechanism – ArithmeticError.
    fn factor(&mut self, py: Python<'_>) -> PyResult<()> {
        let m = &mut self.m;
        let ok = run(py, || {
            let mut v = m.values();
            let kl = &m.kl;
            m.add_bars(&mut v, |b| Some(kl[b]));
            m.stabilise(&mut v, false);
            m.factor(&v)
        })?;
        if ok { Ok(()) } else { Err(PyArithmeticError::new_err(fem::MECH)) }
    }
    /// The rigid-body motions no support resists (fem::rigid_free): [(nodes of the part, its centre, [(6 coefficients:
    /// translations X Y Z, rotations about X Y Z, the share of the translations)])].
    #[allow(clippy::type_complexity)]
    fn free_motions(&mut self, py: Python<'_>) -> PyResult<Vec<(usize, [f64; 3], Vec<([f64; 6], f64)>)>> {
        let m = &mut self.m;
        run(py, || {
            let mut v = m.values();
            let kl = &m.kl;
            m.add_bars(&mut v, |b| Some(kl[b]));
            Ok(m.rigid_free(&v))
        })
    }
    /// A copy for another load at the same time; the analysis of the pattern is made once and shared.
    fn copy(&mut self, py: Python<'_>) -> PyResult<Model> {
        let m = &mut self.m;
        Ok(Model { m: run(py, || { m.analyse()?; Ok(m.clone()) })? })
    }
    /// The memory a copy needs [bytes] (the factorisation and the values of the matrix).
    fn memory(&mut self, py: Python<'_>) -> PyResult<usize> {
        let m = &mut self.m;
        run(py, || { m.analyse()?; Ok(m.llt.as_ref().unwrap().memory() + 24 * m.pat.idx.len()) })
    }
    #[getter]
    fn ready(&self) -> bool { self.m.ready }

    /// The load vector from nodal (f64, 6 per node), bar loads qb and shell loads qs (global, f64 ×3), the weight of the solids gt:
    /// (the vector, the equivalent local end loads of the bars ×12).
    fn loads<'py>(&self, py: Python<'py>, nodal: &[u8], qb: &[u8], qs: &[u8], gt: &[u8]) -> PyResult<(Bound<'py, PyByteArray>, Bound<'py, PyByteArray>)> {
        let m = &self.m;
        if nodal.len() != 48 * m.x.len() || qb.len() != 48 * m.bars.len() || qs.len() != 24 * m.sn.len() || !(gt.is_empty() || gt.len() == 8 * m.tn.len()) {
            return Err(PyValueError::new_err("loads"));
        }
        let (f, fl) = run(py, || Ok(m.loads(nums(nodal), &rows(qb), &rows(qs), &nums(gt))))?;
        Ok((out(py, &f), out(py, &fl)))
    }

    /// Free strains (bars f64 ×3 – the strain, the curvatures; shells ×2; solids ×10): the nodal forces holding them, the end forces of the bars ×12, the forces of the shells ×8,
    /// the stresses of the solids ×60 – those the held elements would have, with the opposite sign.
    fn warm<'py>(&self, py: Python<'py>, tb: Vec<u8>, ts: Vec<u8>, tt: Vec<u8>) -> PyResult<[Bound<'py, PyByteArray>; 4]> {
        let m = &self.m;
        let (f, b, s, t) = run(py, || Ok(m.warm_force(&warm_in(m, &[tb, ts, tt])?)))?;
        Ok([out(py, &f), out(py, &b), out(py, &s), out(py, &t)])
    }

    /// The nodal forces of the water in the pores (Fem::pore): p – at the nodes of the solids (f64 ×10), g – the weight added per solid, open – the nodes the water stands at (u8).
    fn pore<'py>(&self, py: Python<'py>, p: &[u8], g: &[u8], open: &[u8]) -> PyResult<Bound<'py, PyByteArray>> {
        let m = &self.m;
        if p.len() != 80 * m.tn.len() || g.len() != 8 * m.tn.len() || open.len() != m.x.len() { return Err(PyValueError::new_err("pore")); }
        let f = run(py, || Ok(m.pore(&rows(p), &nums(g), &open.iter().map(|&v| v != 0).collect::<Vec<_>>())))?;
        Ok(out(py, &f))
    }

    /// The solution of the linear model: displacements, reactions, bar end forces ×12, shells ×8, solids ×60.
    #[allow(clippy::type_complexity)]
    fn solve<'py>(&self, py: Python<'py>, f: &[u8], fl: &[u8]) -> PyResult<[Bound<'py, PyByteArray>; 5]> {
        let m = &self.m;
        if !m.ready || f.len() != 48 * m.x.len() || fl.len() != 96 * m.bars.len() { return Err(PyValueError::new_err("solve")); }
        let (u, r, (b, s, t)) = run(py, || {
            let f = nums(f);
            let u = m.solve(&f);
            let r = m.reactions(&u, &f, |_| None, |_| None, |b| elem::mul(&m.kl[b], &m.bar_u(b, &u)));
            let p = m.post(&u, &rows(fl), |_| None, |_| None);
            Ok((u, r, p))
        })?;
        Ok([out(py, &u), out(py, &r), out(py, &b), out(py, &s), out(py, &t)])
    }

    /// The analysis with nonlinear bars (nl.rs): f0 – the load without the bar loads, fl – the end loads of the bars, work (u8),
    /// lim (f64 ×4), yields (u8) per bar; cb(λ, λ, events).
    #[pyo3(signature = (f0, fl, work, lim, yields, cb=None))]
    #[allow(clippy::too_many_arguments)]
    fn nonlinear<'py>(&mut self, py: Python<'py>, f0: &[u8], fl: &[u8], work: &[u8], lim: &[u8], yields: &[u8], cb: Option<Py<PyAny>>) -> PyResult<Bound<'py, PyDict>> {
        let m = &mut self.m;
        let nb = m.bars.len();
        if f0.len() != 48 * m.x.len() || fl.len() != 96 * nb || work.len() != nb || lim.len() != 32 * nb || yields.len() != nb { return Err(PyValueError::new_err("nonlinear")); }
        let mut cb = Cb::new(cb);
        let r = run(py, || {
            let o = nl::Inc::run(m, &nlin(work, lim, yields), &nums(f0), &rows(fl), &mut |l, n| cb.call(l, l, n))?;
            let (_, s, t) = m.post(&o.u, &vec![[0.0; 12]; nb], |_| None, |_| None);
            Ok((o, s, t))
        });
        if let Some(e) = cb.err { return Err(e); }
        let (o, s, t) = r?;
        let d = PyDict::new(py);
        for (k, v) in [("U", out(py, &o.u)), ("R", out(py, &o.r)), ("F", out(py, &o.load)), ("beam_end", out(py, &o.f)), ("shell", out(py, &s)), ("solid", out(py, &t)),
                       ("state", out(py, &o.state)), ("hinges", out(py, &o.hinges)), ("gone", out(py, &o.gone))] { d.set_item(k, v)?; }
        d.set_item("lam", o.lam)?;
        d.set_item("collapse", o.collapse)?;
        d.set_item("events", o.events)?;
        Ok(d)
    }

    /// Large displacements of the axial bars (gnl.rs): the arguments and the result as nonlinear.
    #[pyo3(signature = (f0, fl, work, lim, yields, cb=None))]
    #[allow(clippy::too_many_arguments)]
    fn large<'py>(&mut self, py: Python<'py>, f0: &[u8], fl: &[u8], work: &[u8], lim: &[u8], yields: &[u8], cb: Option<Py<PyAny>>) -> PyResult<Bound<'py, PyDict>> {
        let m = &mut self.m;
        let nb = m.bars.len();
        if f0.len() != 48 * m.x.len() || fl.len() != 96 * nb || work.len() != nb || lim.len() != 32 * nb || yields.len() != nb { return Err(PyValueError::new_err("large")); }
        let mut cb = Cb::new(cb);
        let r = run(py, || {
            let o = gnl::run(m, &nlin(work, lim, yields), &nums(f0), &rows(fl), &mut |l, n| cb.call(l, l, n))?;
            let (_, s, t) = m.post(&o.u, &vec![[0.0; 12]; nb], |_| None, |_| None);
            Ok((o, s, t))
        });
        if let Some(e) = cb.err { return Err(e); }
        let (o, s, t) = r?;
        let d = PyDict::new(py);
        for (k, v) in [("U", out(py, &o.u)), ("R", out(py, &o.r)), ("F", out(py, &o.load)), ("beam_end", out(py, &o.f)), ("shell", out(py, &s)), ("solid", out(py, &t)),
                       ("state", out(py, &o.state)), ("hinges", out(py, &o.hinges)), ("gone", out(py, &o.gone))] { d.set_item(k, v)?; }
        d.set_item("lam", o.lam)?;
        d.set_item("collapse", o.collapse)?;
        d.set_item("events", o.events)?;
        Ok(d)
    }

    /// The common nonlinear analysis (sim.rs): f0 – the load without the bar loads, fl – the end loads of the bars, laws – the law of every solid (f64 ×4: 0 – elastic;
    /// 1 fy H – von Mises; 2 c φ ψ – Mohr–Coulomb [kPa, rad]), the nonlinear bars; bonds – the limited bonds of bars in solids (f64 ×34: the joint, the direction ×3, the area, k, c, f,
    /// divided by F, base, 12 × (slip, part of the strength) – sim::Bond); touch – per contact μ, the gap (f64 ×2); par – the load factor to go to, reduce the strength (1 / 0), the relative
    /// unbalanced force, the smallest step; cb(λ, F, points yielding).
    #[pyo3(signature = (f0, fl, laws, work, lim, yields, bonds, touch, par, cb=None, flex=None, warm=None))]
    #[allow(clippy::too_many_arguments)]
    fn simulate<'py>(&mut self, py: Python<'py>, f0: &[u8], fl: &[u8], laws: &[u8], work: &[u8], lim: &[u8], yields: &[u8], bonds: &[u8], touch: &[u8], par: [f64; 4],
                     cb: Option<Py<PyAny>>, flex: Option<FlexIn>, warm: Option<[Vec<u8>; 3]>) -> PyResult<Bound<'py, PyDict>> {
        let m = &mut self.m;
        let nb = m.bars.len();
        if f0.len() != 48 * m.x.len() || fl.len() != 96 * nb || laws.len() != 32 * m.tn.len() || work.len() != nb || lim.len() != 32 * nb || yields.len() != nb {
            return Err(PyValueError::new_err("simulate"));
        }
        let mut cb = Cb::new(cb);
        let r = run(py, || {
            let (laws, bonds, touch) = sim_in(m, laws, bonds, touch)?;
            let p = sim::Par { lam_max: par[0], fs: par[1] != 0.0, tol: par[2], acc: par[3] };
            let w = warm.map(|w| warm_in(m, &w)).transpose()?;
            sim::Sim::run(m, &nums(f0), &rows(fl), &laws, &nlin(work, lim, yields), &bonds, &touch, &flex_in(m, flex)?, w.as_ref(), p, &mut |a, b, n| cb.call(a, b, n))
        });
        if let Some(e) = cb.err { return Err(e); }
        sim_out(py, &r?)
    }

    /// The stages of construction (sim.rs): phases – per stage the bytes of: bars, shells, solids, joints there (u8 each), bonds (0 no joint, 1 no strength, 2 there),
    /// contacts, the held DOF (u8), springs, f0 (f64, 6 per node), fl (f64 ×12 per bar), the force the bars are tensioned to (f64, NaN – none), the free strains (three, as in warm; empty – none); the
    /// other arguments as in simulate; cb(stage, λ, F, points yielding). The results per stage and None or (the stage, its loose parts as free_motions).
    #[pyo3(signature = (phases, laws, work, lim, yields, bonds, touch, par, cb=None, flex=None))]
    #[allow(clippy::too_many_arguments, clippy::type_complexity)]
    fn stages<'py>(&mut self, py: Python<'py>, phases: Vec<Vec<Vec<u8>>>, laws: &[u8], work: &[u8], lim: &[u8], yields: &[u8], bonds: &[u8], touch: &[u8], par: [f64; 4],
                   cb: Option<Py<PyAny>>, flex: Option<FlexIn>) -> PyResult<(Vec<Bound<'py, PyDict>>, Option<sim::Loose>)> {
        let m = &mut self.m;
        let (nb, n6) = (m.bars.len(), 6 * m.x.len());
        if laws.len() != 32 * m.tn.len() || work.len() != nb || lim.len() != 32 * nb || yields.len() != nb { return Err(PyValueError::new_err("stages")); }
        let on = |b: &[u8]| -> Vec<bool> { b.iter().map(|&v| v != 0).collect() };
        let nbd = bonds.len() / (34 * 8);
        let mut ph = Vec::new();
        for p in &phases {
            if p.len() != 15 || [nb, m.sn.len(), m.tn.len(), m.jn.len(), nbd, m.touch.len(), n6, 8 * n6, 8 * n6, 96 * nb, 8 * nb].iter().zip(p).any(|(&n, v)| n != v.len()) {
                return Err(PyValueError::new_err("stages: phases"));
            }
            ph.push(sim::Phase { bars: on(&p[0]), shells: on(&p[1]), tets: on(&p[2]), joints: on(&p[3]), bonds: p[4].clone(), touch: on(&p[5]), fix: on(&p[6]),
                                 zero: p[14] == [1], spring: nums(&p[7]), f0: nums(&p[8]), fl: rows(&p[9]), pull: nums(&p[10]),
                                 warm: if p[11..14].iter().all(|v| v.is_empty()) { None } else { Some(warm_in(m, &[p[11].clone(), p[12].clone(), p[13].clone()]).map_err(PyValueError::new_err)?) } });
        }
        let mut cb = StageCb(Cb::new(cb));
        let r = run(py, || {
            let (laws, bonds, touch) = sim_in(m, laws, bonds, touch)?;
            let p = sim::Par { lam_max: par[0], fs: par[1] != 0.0, tol: par[2], acc: par[3] };
            sim::Sim::stages(m, &ph, &laws, &nlin(work, lim, yields), &bonds, &touch, &flex_in(m, flex)?, p, &mut |s, a, b, n| cb.call(s, a, b, n))
        });
        if let Some(e) = cb.0.err { return Err(e); }
        let (o, free) = r?;
        Ok((o.iter().map(|o| sim_out(py, o)).collect::<PyResult<Vec<_>>>()?, free))
    }

    /// The analysis with cracking (crack.rs): the load f with the bar loads, fl – the end loads of the bars, tfct / sfct – the
    /// strengths of the solids / shells (f64, 0 – none), the nonlinear bars; par – β, η, zone, flips, maxit, mesh size;
    /// cb(λ reached, λ solved, cracked elements).
    #[pyo3(signature = (f, fl, tfct, sfct, work, lim, yields, par, cb=None))]
    #[allow(clippy::too_many_arguments)]
    fn cracking<'py>(&mut self, py: Python<'py>, f: &[u8], fl: &[u8], tfct: &[u8], sfct: &[u8], work: &[u8], lim: &[u8], yields: &[u8],
                     par: (f64, f64, f64, u32, usize, f64), cb: Option<Py<PyAny>>) -> PyResult<Bound<'py, PyDict>> {
        let m = &mut self.m;
        let nb = m.bars.len();
        if f.len() != 48 * m.x.len() || fl.len() != 96 * nb || tfct.len() != 8 * m.tn.len() || sfct.len() != 8 * m.sn.len()
            || work.len() != nb || lim.len() != 32 * nb || yields.len() != nb { return Err(PyValueError::new_err("cracking")); }
        let p = crack::Par { beta: par.0, eta: par.1, zone: par.2, flips: par.3, maxit: par.4, h0: par.5 };
        let mut cb = Cb::new(cb);
        let r = run(py, || crack::Cracking::run(m, &nlin(work, lim, yields), &nums(f), &rows(fl), &nums(tfct), &nums(sfct), p, &mut |a, b, n| cb.call(a, b, n)));
        if let Some(e) = cb.err { return Err(e); }
        let o = r?;
        let d = PyDict::new(py);
        for (k, v) in [("U", out(py, &o.u)), ("R", out(py, &o.r)), ("beam_end", out(py, &o.bars)), ("shell", out(py, &o.shell)), ("solid", out(py, &o.solid)),
                       ("state", out(py, &o.state)), ("tq", out(py, &o.tq)), ("tc", out(py, &o.tc)), ("to", out(py, &o.to)), ("sv", out(py, &o.sv)),
                       ("sc", out(py, &o.sc)), ("so", out(py, &o.so))] { d.set_item(k, v)?; }
        d.set_item("lam", o.lam)?;
        d.set_item("lam_cr", o.lam_cr)?;
        d.set_item("collapse", o.collapse)?;
        d.set_item("events", o.events)?;
        d.set_item("hist", o.hist)?;
        d.set_item("warn", o.warn)?;
        Ok(d)
    }

    /// The deflection with cracked concrete shells (rc.rs): f – the load, el – their numbers (u32), e – the sections (f64 × rc::NSEC), a – the
    /// bars (f64 ×4), was – cracked before (u8), beta, ecs – the shrinkage (f64); cb(iteration, iteration, 0).
    #[pyo3(signature = (f, el, e, a, was, beta, ecs, cb=None))]
    #[allow(clippy::too_many_arguments)]
    fn rc_deflect<'py>(&mut self, py: Python<'py>, f: &[u8], el: &[u8], e: &[u8], a: &[u8], was: &[u8], beta: f64, ecs: &[u8], cb: Option<Py<PyAny>>) -> PyResult<Bound<'py, PyDict>> {
        let m = &mut self.m;
        let el: Vec<u32> = rows::<u32, 1>(el).into_iter().map(|[x]| x).collect();
        let n = el.len();
        if f.len() != 48 * m.x.len() || e.len() != 8 * rc::NSEC * n || a.len() != 32 * n || was.len() != n || ecs.len() != 8 * n
            || el.iter().any(|&i| i as usize >= m.sn.len()) { return Err(PyValueError::new_err("rc_deflect")); }
        let (e, was): (Vec<rc::Sec>, Vec<bool>) = (secs(e), was.iter().map(|&b| b != 0).collect());
        let mut cb = Cb::new(cb);
        let r = run(py, || rc::deflect(m, &nums(f), &el, &e, &rows(a), &was, beta, &nums(ecs), &mut |i, r| cb.call(i as f64, r, 0)));
        if let Some(e) = cb.err { return Err(e); }
        let o = r?;
        let d = PyDict::new(py);
        for (k, v) in [("U", out(py, &o.u)), ("U1", out(py, &o.u1)), ("shell", out(py, &o.s)), ("zeta", out(py, &o.zeta)), ("ratio", out(py, &o.ratio))] { d.set_item(k, v)?; }
        d.set_item("its", o.its)?;
        d.set_item("settled", o.settled)?;
        d.set_item("rest", o.rest)?;
        d.set_item("fail", o.fail)?;
        Ok(d)
    }

    /// The buckling modes (buck.rs) of the axial forces of the bars n (f64), the membrane forces of the shells s (f64 ×3), the
    /// stresses of the solids sig (f64 ×60), twist – geometric(): [(μ = 1/α, the global displacements)], descending.
    #[pyo3(signature = (n, s, sig, nev, twist = true))]
    fn buckling<'py>(&self, py: Python<'py>, n: &[u8], s: &[u8], sig: &[u8], nev: usize, twist: bool) -> PyResult<Vec<(f64, Bound<'py, PyByteArray>)>> {
        let m = &self.m;
        if !m.ready || n.len() != 8 * m.bars.len() || s.len() != 24 * m.sn.len() || sig.len() != 480 * m.tn.len() { return Err(PyValueError::new_err("buckling")); }
        let r = run(py, || Ok(buck::modes(m, &buck::geometric(m, &nums(n), &rows(s), &nums(sig), twist), nev)))?;
        Ok(r.into_iter().map(|(mu, u)| (mu, out(py, &u))).collect())
    }

    /// The natural vibrations (buck.rs) with the masses of 1 m of the bars, 1 m² of the shells, 1 m³ of the solids and at the
    /// nodes p (f64 each): [(μ = 1/ω², the global displacements)], descending.
    fn modal<'py>(&self, py: Python<'py>, b: &[u8], s: &[u8], t: &[u8], p: &[u8], nev: usize) -> PyResult<Vec<(f64, Bound<'py, PyByteArray>)>> {
        let m = &self.m;
        if p.len() != 8 * m.x.len() || !m.ready || b.len() != 8 * m.bars.len() || s.len() != 8 * m.sn.len() || t.len() != 8 * m.tn.len() { return Err(PyValueError::new_err("modal")); }
        let r = run(py, || Ok(buck::modes(m, &buck::minus_mass(m, &nums(b), &nums(s), &nums(t), &nums(p)), nev)))?;
        Ok(r.into_iter().map(|(mu, u)| (mu, out(py, &u))).collect())
    }
}

fn secs(e: &[u8]) -> Vec<rc::Sec> { rows::<f64, { rc::NSEC }>(e).iter().map(rc::Sec::new).collect() }

fn rc_load(s: &[u8], n: usize, uls: &[u8], acc: &[u8], chr: &[u8], qp: &[u8]) -> PyResult<rc::Load> {
    let nc = if n == 0 { 0 } else { s.len() / (48 * n) };
    let l = rc::Load { s: rows(s), n, uls: rc::Combos { nc, f: nums(uls) }, acc: acc.iter().map(|&b| b != 0).collect(),
                       chr: rc::Combos { nc, f: nums(chr) }, qp: rc::Combos { nc, f: nums(qp) } };
    if l.s.len() != nc * n || l.uls.f.len() != nc * l.acc.len() || nc == 0 || l.chr.f.len() % nc != 0 || l.qp.f.len() % nc != 0 { return Err(PyValueError::new_err("rc")); }
    Ok(l)
}
fn sls_row(q: &rc::Sls) -> [f64; 12] {
    [q.w[0], q.w[1], q.dir[0][0], q.dir[0][1], q.dir[1][0], q.dir[1][1], q.ss, q.sc, q.scq, q.cr, q.crq, q.fail as u8 as f64]
}

/// The required reinforcement (rc.rs): e – the sections (f64 × rc::NSEC), s – nx ny nxy mx my mxy of the load cases (f64 ×6, case after
/// case), uls / chr / qp – the factors of the combinations (f64, a row per combination), acc – accidental ones (u8). f64 ×30 per element:
/// required ×4, the ultimate limit state ×4, compression ×4, what decides ×4, the use of the concrete, flags, then as rc_check.
#[pyfunction]
pub fn rc_design<'py>(py: Python<'py>, e: &[u8], s: &[u8], uls: &[u8], acc: &[u8], chr: &[u8], qp: &[u8]) -> PyResult<Bound<'py, PyByteArray>> {
    let e = secs(e);
    let l = rc_load(s, e.len(), uls, acc, chr, qp)?;
    let r = run(py, || Ok(rc::design(&l, &e).iter().map(|d| {
        let mut o = [0.0; 30];
        for k in 0..4 { o[k] = d.req[k]; o[4 + k] = d.ten[k]; o[8 + k] = d.com[k]; o[12 + k] = d.why[k] as f64; }
        o[16] = d.use_; o[17] = d.flag as f64;
        o[18..].copy_from_slice(&sls_row(&d.sls));
        o
    }).collect::<Vec<_>>()))?;
    Ok(out(py, &r))
}

/// Cracks and stresses with the bars a (f64 ×4) at the spacings sp (f64 ×4). f64 ×12 per element: the crack widths at the bottom, top, the
/// direction of the tension ×4, the stress of the bars, of the concrete (characteristic, quasi-permanent), the tensile stress / fctm
/// (characteristic, quasi-permanent), no balance.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn rc_check<'py>(py: Python<'py>, e: &[u8], s: &[u8], chr: &[u8], qp: &[u8], a: &[u8], sp: &[u8]) -> PyResult<Bound<'py, PyByteArray>> {
    let e = secs(e);
    let l = rc_load(s, e.len(), &[], &[], chr, qp)?;
    if a.len() != 32 * e.len() || sp.len() != a.len() { return Err(PyValueError::new_err("rc_check")); }
    let r = run(py, || Ok(rc::check(&l, &e, &rows(a), &rows(sp)).iter().map(sls_row).collect::<Vec<_>>()))?;
    Ok(out(py, &r))
}

/// The spans and deflections of the points of a plate (rc::spans): p (f64 ×2), w (f64), sup (u32): f64 ×4 – the span, the deflection, A, B
/// (−1 – none).
#[pyfunction]
pub fn rc_spans<'py>(py: Python<'py>, p: &[u8], w: &[u8], sup: &[u8]) -> PyResult<Bound<'py, PyByteArray>> {
    let (p, w): (Vec<[f64; 2]>, Vec<f64>) = (rows(p), nums(w));
    let sup: Vec<u32> = rows::<u32, 1>(sup).into_iter().map(|[x]| x).collect();
    if w.len() != p.len() || sup.iter().any(|&i| i as usize >= p.len()) { return Err(PyValueError::new_err("rc_spans")); }
    let f = |i: u32| if i == u32::MAX { -1.0 } else { i as f64 };
    let r = run(py, || Ok(rc::spans(&p, &w, &sup).into_iter().map(|(l, d, a, b)| [l, d, f(a), f(b)]).collect::<Vec<_>>()))?;
    Ok(out(py, &r))
}

/// The level of the supports under a plate, smoothed (rc::level): p – the points in its plane, tri – the triangles, r – the level,
/// fixed – the points that keep it (u8), len – the length.
#[pyfunction]
pub fn rc_level<'py>(py: Python<'py>, p: &[u8], tri: &[u8], r: &[u8], fixed: &[u8], len: f64) -> PyResult<Bound<'py, PyByteArray>> {
    let (p, tri, r): (Vec<[f64; 2]>, Vec<[u32; 3]>, Vec<f64>) = (rows(p), rows(tri), nums(r));
    let fixed: Vec<bool> = fixed.iter().map(|&x| x != 0).collect();
    if r.len() != p.len() || fixed.len() != p.len() || tri.iter().flatten().any(|&i| i as usize >= p.len()) { return Err(PyValueError::new_err("rc_level")); }
    let u = run(py, || Ok(rc::level(&p, &tri, &r, &fixed, len)))?;
    Ok(out(py, &u))
}

/// The reinforcement of concrete bars (rcbar.rs): m – the members (f64 × rcbar::NMEM, their stations one after another), s – N Vy Vz T My Mz
/// of the load cases at the stations (f64 ×6, case after case), xi – the places of the stations (f64), uls, acc, chr, qp – as rc_design.
/// f64 ×28 per station: the bars required ×2, by the ultimate limit state ×2, what decides ×2, the stirrups (legs along z, y, the use of the
/// struts, cot θ, calculated, the bars for torsion, Vz, Vy, T), flags, numbers of bars ×2, λ, λlim ×2, e₂ ×2, the deciding n, My, Mz, its combination.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn rc_bar_design<'py>(py: Python<'py>, m: &[u8], s: &[u8], xi: &[u8], uls: &[u8], acc: &[u8], chr: &[u8], qp: &[u8]) -> PyResult<Bound<'py, PyByteArray>> {
    let (m, l) = bar_load(m, s, xi, uls, acc, chr, qp)?;
    let r = run(py, || Ok(rcbar::design(&l, &m).iter().map(|d| {
        let mut o = [0.0; 28];
        for k in 0..2 { o[k] = d.a[k]; o[2 + k] = d.uls[k]; o[4 + k] = d.why[k] as f64; o[16 + k] = d.n[k] as f64; o[22 + k] = d.e2[k]; }
        o[6..15].copy_from_slice(&shear_row(&d.sh));
        o[15] = d.flag as f64;
        o[18..22].copy_from_slice(&d.lam);
        o[24..27].copy_from_slice(&d.gov);
        o[27] = d.combo as f64;
        o
    }).collect::<Vec<_>>()))?;
    Ok(out(py, &r))
}
fn shear_row(q: &rcbar::Shear) -> [f64; 9] { [q.az, q.ay, q.strut, q.cot, q.calc as u8 as f64, q.al, q.vz, q.vy, q.t] }

fn bar_load(m: &[u8], s: &[u8], xi: &[u8], uls: &[u8], acc: &[u8], chr: &[u8], qp: &[u8]) -> PyResult<(Vec<rcbar::Mem>, rcbar::Load)> {
    let m: Vec<rcbar::Mem> = rows::<f64, { rcbar::NMEM }>(m).iter().map(rcbar::Mem::new).collect();
    let xi = nums(xi);
    let n = xi.len();
    let nc = if n == 0 { 0 } else { s.len() / (48 * n) };
    let c = |f: &[u8]| rc::Combos { nc, f: nums(f) };
    let l = rcbar::Load { s: rows(s), n, xi, uls: c(uls), acc: acc.iter().map(|&b| b != 0).collect(), chr: c(chr), qp: c(qp) };
    let row = m.iter().try_fold(0, |a, q| (q.i0 == a && q.i1 > a).then_some(q.i1));
    if nc == 0 || l.s.len() != nc * n || l.uls.f.len() != nc * l.acc.len() || l.chr.f.len() % nc != 0 || l.qp.f.len() % nc != 0 || row != Some(n) { return Err(PyValueError::new_err("rc_bar")); }
    Ok((m, l))
}
fn bar_rows(b: &[u8], n: usize) -> PyResult<Vec<rcbar::Bars>> {
    let r: Vec<rcbar::Bars> = rows::<f64, 6>(b).iter().map(|p| rcbar::Bars { a: [p[0], p[1]], n: [p[2] as usize, p[3] as usize], fi: [p[4], p[5]] }).collect();
    if r.len() != n || r.iter().any(|q| q.n[0] > 1000 || q.n[1] > 1000) { return Err(PyValueError::new_err("rc_bar")); }
    Ok(r)
}

/// The check of given bars – at every station (f64 ×6: the areas ×2, the numbers ×2, the diameters ×2). f64 ×27 per station: the use of the
/// resistance, its combination, n, My, Mz, the shear ×9 as in rc_bar_design, the crack widths ×2, the stress of the bars, of the concrete
/// (characteristic, quasi-permanent), the tensile stress / fctm, no balance, λ, λlim ×2, e₂ ×2.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn rc_bar_check<'py>(py: Python<'py>, m: &[u8], s: &[u8], xi: &[u8], uls: &[u8], acc: &[u8], chr: &[u8], qp: &[u8], bars: &[u8]) -> PyResult<Bound<'py, PyByteArray>> {
    let (m, l) = bar_load(m, s, xi, uls, acc, chr, qp)?;
    let b = bar_rows(bars, l.n)?;
    let r = run(py, || Ok(rcbar::check(&l, &m, &b).iter().map(|d| {
        let mut o = [0.0; 27];
        o[0] = d.use_; o[1] = d.combo as f64;
        o[2..5].copy_from_slice(&d.gov);
        o[5..14].copy_from_slice(&shear_row(&d.sh));
        let q = &d.sls;
        o[14..21].copy_from_slice(&[q.w[0], q.w[1], q.ss, q.sc, q.scq, q.cr, q.fail as u8 as f64]);
        o[21..25].copy_from_slice(&d.lam);
        o[25..27].copy_from_slice(&d.e2);
        o
    }).collect::<Vec<_>>()))?;
    Ok(out(py, &r))
}

/// The mean curvatures about y, z and ζ (f64 ×3) at the stations under the quasi-permanent combination k (rcbar::curvatures); cr (f64) – the
/// tensile stress / fctm of the check.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn rc_bar_curv<'py>(py: Python<'py>, m: &[u8], s: &[u8], xi: &[u8], qp: &[u8], bars: &[u8], cr: &[u8], k: usize) -> PyResult<Bound<'py, PyByteArray>> {
    let (m, l) = bar_load(m, s, xi, &[], &[], &[], qp)?;
    let (b, cr) = (bar_rows(bars, l.n)?, nums(cr));
    if cr.len() != l.n || (k + 1) * l.qp.nc > l.qp.f.len() { return Err(PyValueError::new_err("rc_bar")); }
    let r = run(py, || Ok(rcbar::curvatures(&l, &m, &b, &cr, k)))?;
    Ok(out(py, &r))
}

/// The nodal forces (f64 ×3) of a load on a part of plates (field.rs): x – nodes, sn – the elements (u32 ×4), poly – the corners,
/// dir – the direction of laying, v – the load at p0, dv – its change over g.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub fn area_load<'py>(py: Python<'py>, x: &[u8], sn: &[u8], poly: &[u8], dir: V3, v: V3, p0: V3, g: V3, dv: V3) -> PyResult<Bound<'py, PyByteArray>> {
    let (x, sn): (Vec<V3>, Vec<[u32; 4]>) = (rows(x), rows(sn));
    if sn.iter().any(|n| fem::shell_nodes(n).iter().any(|&i| i as usize >= x.len())) { return Err(PyValueError::new_err("area_load")); }
    let a = crate::field::Area { poly: rows(poly), dir, v, p0, g, dv };
    Ok(out(py, &run(py, || Ok(crate::field::forces(&x, &sn, &a)))?))
}

/// Points on plates: for every point p the nodes of the element it lies in (u32 ×4, 0xFFFFFFFF – none) and their shares (f64 ×4,
/// linear in every element: the resultant and its place are exact); a point farther than tol from the plates – no nodes.
#[pyfunction]
pub fn point_load<'py>(py: Python<'py>, x: &[u8], sn: &[u8], p: &[u8], tol: f64) -> PyResult<(Bound<'py, PyByteArray>, Bound<'py, PyByteArray>)> {
    let (x, sn, p): (Vec<V3>, Vec<[u32; 4]>, Vec<V3>) = (rows(x), rows(sn), rows(p));
    if sn.iter().any(|n| fem::shell_nodes(n).iter().any(|&i| i as usize >= x.len())) { return Err(PyValueError::new_err("point_load")); }
    let (n, w) = run(py, || Ok(crate::field::shares(&x, &sn, &p, tol)))?;
    Ok((out(py, &n), out(py, &w)))
}

/// det J of every TET10 (nodes x f64 ×3, t u32 ×10) at its 4 Gauss points – f64 ×4.
#[pyfunction]
pub fn tet_detj<'py>(py: Python<'py>, x: &[u8], t: &[u8]) -> PyResult<Bound<'py, PyByteArray>> {
    use rayon::prelude::*;
    let (x, t): (Vec<V3>, Vec<[u32; 10]>) = (rows(x), rows(t));
    if t.iter().flatten().any(|&i| i as usize >= x.len()) { return Err(PyValueError::new_err("tet_detj")); }
    let r = run(py, || Ok(t.par_iter().map(|n| { let p = n.map(|i| x[i as usize]); elem::tab().gp.map(|d| elem::tet_det(&p, &d).1) }).collect::<Vec<_>>()))?;
    Ok(out(py, &r))
}

/// The factor of safety of a soil section (slope.rs): x – nodes (f64 ×2), tri – six-node triangles (u32 ×6: the corners, the middles 01, 12,
/// 20; anticlockwise), mat – u32 per triangle, mats – E ν c φ ψ t elastic (f64 ×7; kPa, rad, m), fix – u8 ×2, load – f64 ×2 per node, body – the unit weight and the
/// pore pressure at every point of integration (f64 ×2, three points of a triangle: 2/3 1/6 1/6 …), par –
/// the lowest and the highest F, the accuracy of F, the tolerance of the equilibrium, the most iterations. cb(F stable, F failing, iteration).
/// ties – the reinforcement (Tie): x z of both ends, the stiffness EA, the largest tension at 201 places (f64 ×206).
/// A dict: tie – the tension of the reinforcement (number, distance, force, the largest one: f64 ×4), fs, us (stable: F, displacements), ff, uf (failing), gs, gf – the shear strains, state – the stresses of the stable state, log.
#[pyfunction]
#[pyo3(signature = (x, tri, mat, mats, fix, load, body, ties, par, cb=None))]
#[allow(clippy::too_many_arguments)]
pub fn slope_srm<'py>(py: Python<'py>, x: &[u8], tri: &[u8], mat: &[u8], mats: &[u8], fix: &[u8], load: &[u8], body: &[u8], ties: &[u8], par: [f64; 5],
                      cb: Option<Py<PyAny>>) -> PyResult<Bound<'py, PyDict>> {
    let mut cb = Cb::new(cb);
    let r = run(py, || {
        let mats = rows::<f64, 7>(mats).into_iter().map(|[e, nu, c, phi, psi, t, el]| slope::Mat { e, nu, c, phi, psi, t, elastic: el != 0.0 }).collect();
        let mut s = slope::Slope::new(&rows(x), rows(tri), rows::<u32, 1>(mat).into_iter().map(|[m]| m).collect(), mats,
                                  &fix.iter().map(|&b| b != 0).collect::<Vec<_>>(), &nums(load), &rows(body), &rows::<f64, 206>(ties).into_iter().map(|q| (tie(&q[..4], &q[5..]), q[4])).collect::<Vec<_>>())?;
        let (a, b, log) = s.search(par[0], par[1], par[2], par[3], par[4] as usize, &mut |a, b, i| cb.call(a, b, i))?;
        let full = |q: &Option<(f64, Vec<f64>)>| q.as_ref().map(|(f, u)| (*f, s.full(u), s.shear(u)));
        let st = a.as_ref().map(|(f, u)| s.state(*f, u));
        let tn = b.as_ref().or(a.as_ref()).map(|(_, u)| s.tension(u)).unwrap_or_default();
        Ok((full(&a), full(&b), st, log, s.uel, tn))
    });
    if let Some(e) = cb.err { return Err(e); }
    let (a, b, st, log, uel, tn) = r?;
    let d = PyDict::new(py);
    for (q, f, u, g) in [(&a, "fs", "us", "gs"), (&b, "ff", "uf", "gf")] {
        if let Some((v, uu, gg)) = q { d.set_item(f, v)?; d.set_item(u, out(py, uu))?; d.set_item(g, out(py, gg))?; }
    }
    if let Some(s) = st { d.set_item("state", out(py, &s))?; }
    d.set_item("tie", out(py, &tn))?;
    d.set_item("uel", uel)?;
    d.set_item("log", log.iter().map(|t| (t.f, t.ok, t.it, t.res, t.umax)).collect::<Vec<_>>())?;
    Ok(d)
}

fn tie(p: &[f64], cap: &[f64]) -> bishop::Tie { bishop::Tie { a: [p[0], p[1]], b: [p[2], p[3]], cap: cap.to_vec() } }
fn section(x: &[u8], tri: &[u8], mat: &[u8], mats: &[u8], loads: &[u8], water: &[u8]) -> Result<bishop::Section, String> {
    let mats = rows::<f64, 7>(mats).into_iter().map(|[w, ws, uw, pw, c, tan, h]| bishop::Mat { w, ws, uw, pw, c, tan, hard: h != 0.0 }).collect();
    let loads = rows::<f64, 5>(loads).into_iter().map(|[x, z, fx, fz, w]| bishop::Load { x, z, fx, fz, w }).collect();
    bishop::Section::new(&rows(x), &rows(tri), &rows::<u32, 1>(mat).into_iter().map(|[m]| m).collect::<Vec<_>>(), mats, loads, &rows(water))
}

/// The largest tension along every reinforcement at 201 places (f64 ×201; bishop.rs, Bond): the section as in slope_bishop, bonds – x z of both ends
/// (the first – the head), the strength, the resistance to pulling out per metre: constant, times that of the soil, the free length, is the head held (f64 ×9).
#[pyfunction]
pub fn slope_ties<'py>(py: Python<'py>, x: &[u8], tri: &[u8], mat: &[u8], mats: &[u8], water: &[u8], bonds: &[u8]) -> PyResult<Bound<'py, PyByteArray>> {
    let o: Vec<f64> = run(py, || {
        let s = section(x, tri, mat, mats, &[], water)?;
        Ok(rows::<f64, 9>(bonds).iter().flat_map(|q| s.tie(&bishop::Bond { a: [q[0], q[1]], b: [q[2], q[3]], r: q[4], q: q[5], k: q[6], free: q[7], head: q[8] != 0.0 }).cap).collect())
    })?;
    Ok(out(py, &o))
}

/// The least factor of safety of a section over circular slip surfaces, the simplified method of Bishop (bishop.rs): x – points (f64 ×2), tri –
/// triangles (u32 ×3), mat – u32 per triangle, mats – the weight, the one below the water, the pore pressure per metre · t (in the soil, standing on it), c·t, tan φ, hard (f64 ×7),
/// ties – as in slope_srm without EA (f64 ×205), water – the line of the water table (f64 ×2), loads – x z fx fz and half of the width (f64 ×5).
/// (FS, the centre x z, the radius, the ends x1 x2 of the arc) or None – no circle fits the section.
#[pyfunction]
pub fn slope_bishop(py: Python<'_>, x: &[u8], tri: &[u8], mat: &[u8], mats: &[u8], loads: &[u8], water: &[u8], ties: &[u8]) -> PyResult<Option<(f64, f64, f64, f64, f64, f64)>> {
    run(py, || {
        let mut s = section(x, tri, mat, mats, loads, water)?;
        s.ties = rows::<f64, 205>(ties).iter().map(|q| tie(&q[..4], &q[4..])).collect();
        Ok(s.worst().map(|c| (c.fs, c.xc, c.zc, c.r, c.x1, c.x2)))
    })
}

/// A scalar field (scalar.rs): x – the places of the unknowns (f64 ×3), solids: the unknowns (u32 ×10), kx ky kz c (f64 ×4); plates: the unknowns (u32 ×8: the mean values, the
/// half differences of the faces; 0xFFFFFFFF – none), the thickness, kx ky kz, c (f64 ×5); bars: the unknowns (u32 ×2), kA, cA (f64 ×2).
#[pyclass]
pub struct Scalar { s: scalar::Scalar }
#[pymethods]
impl Scalar {
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(py: Python<'_>, x: &[u8], tets: &[u8], tp: &[u8], shells: &[u8], sp: &[u8], bars: &[u8], bp: &[u8]) -> PyResult<Scalar> {
        Ok(Scalar { s: run(py, || scalar::Scalar::new(rows(x), rows(tets), rows(tp), rows(shells), rows(sp), rows(bars), rows(bp)))? })
    }
    /// The integrals of the functions of the nodes: per solid ×10, per plate ×4 (volumes), per bar ×2 (lengths).
    fn volumes<'py>(&self, py: Python<'py>) -> [Bound<'py, PyByteArray>; 3] {
        let (a, b, c) = self.s.volumes();
        [out(py, &a), out(py, &b), out(py, &c)]
    }
    /// Heat: fix [(unknown, signal)], flux [(unknown, factor, signal)], face [(i, j or 0xFFFFFFFF, s, area, h, εσ, signal)], the signals [[(t, value)]], u0, the times (none – steady),
    /// the steps between them. Per time: the field, (the inflow at the held places, by the exchange, the given one, the heat stored).
    #[allow(clippy::too_many_arguments, clippy::type_complexity)]
    #[pyo3(signature = (fix, flux, face, sig, u0, times, sub, cb=None))]
    fn heat<'py>(&mut self, py: Python<'py>, fix: Vec<(u32, u32)>, flux: Vec<(u32, f64, u32)>, face: Vec<(u32, u32, f64, f64, f64, f64, u32)>, sig: Vec<Vec<(f64, f64)>>, u0: &[u8],
                 times: Vec<f64>, sub: usize, cb: Option<Py<PyAny>>) -> PyResult<(Vec<Bound<'py, PyByteArray>>, Vec<([f64; 4], Vec<f64>)>)> {
        let n = self.s.n as u32;
        let ns = sig.len() as u32;
        if u0.len() != 8 * n as usize || sig.iter().any(|s| s.is_empty()) || fix.iter().any(|f| f.0 >= n || f.1 >= ns) || flux.iter().any(|f| f.0 >= n || f.2 >= ns)
            || face.iter().any(|f| f.0 >= n || f.1 != u32::MAX && f.1 >= n || f.6 >= ns) { return Err(PyValueError::new_err("heat")); }
        let c = scalar::Cond { fix, flux, sig, face: face.into_iter().map(|(i, j, s, a, h, e, sig)| scalar::Face { i, j, s, a, h, e, sig }).collect() };
        let mut cb = Cb::new(cb);
        let s = &mut self.s;
        let r = run(py, || s.heat(&c, &nums(u0), &times, sub.max(1), &mut |a| cb.call(a, 0.0, 0)));
        if let Some(e) = cb.err { return Err(e); }
        let (u, f) = r?;
        Ok((u.iter().map(|u| out(py, u)).collect(), f))
    }
    /// Water: fix [(unknown, head)], drain – the unknowns where it can leave, flux [(unknown, inflow)], h0 – the first guess, free – with a free surface. The heads, the inflow per
    /// unknown, the iterations, did they settle.
    #[allow(clippy::too_many_arguments, clippy::type_complexity)]
    #[pyo3(signature = (fix, drain, flux, h0, free, cb=None))]
    fn seep<'py>(&mut self, py: Python<'py>, fix: Vec<(u32, f64)>, drain: Vec<u32>, flux: Vec<(u32, f64)>, h0: f64, free: bool, cb: Option<Py<PyAny>>)
                 -> PyResult<(Bound<'py, PyByteArray>, Bound<'py, PyByteArray>, usize, bool)> {
        let n = self.s.n as u32;
        if fix.iter().any(|f| f.0 >= n) || flux.iter().any(|f| f.0 >= n) || drain.iter().any(|&i| i >= n) { return Err(PyValueError::new_err("seep")); }
        let mut cb = Cb::new(cb);
        let s = &mut self.s;
        let r = run(py, || s.seep(&fix, &drain, &flux, h0, free, &mut |a| cb.call(a, 0.0, 0)));
        if let Some(e) = cb.err { return Err(e); }
        let (u, f, i, ok) = r?;
        Ok((out(py, &u), out(py, &f), i, ok))
    }
    /// The flow −k grad u: solids at their nodes (×10×3), plates (×3 along, across), bars.
    fn flow<'py>(&self, py: Python<'py>, u: &[u8], water: bool) -> PyResult<[Bound<'py, PyByteArray>; 3]> {
        if u.len() != 8 * self.s.n { return Err(PyValueError::new_err("flow")); }
        let (a, b, c) = self.s.flow(&nums(u), water);
        Ok([out(py, &a), out(py, &b), out(py, &c)])
    }
}
