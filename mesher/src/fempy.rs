//! The finite element model for Python: numpy arrays in and out as bytes. The computation runs without the GIL; a panic
//! becomes an exception.

use crate::{buck, crack, elem, fem, gnl, nl};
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

fn nlin(work: &[u8], lim: &[u8], yields: &[u8]) -> Vec<nl::Nl> {
    rows::<f64, 4>(lim).into_iter().zip(work).zip(yields).map(|((lim, &work), &y)| nl::Nl { work, lim, yields: y != 0 }).collect()
}

/// The model: x – nodes (f64 ×3), bn – the nodes of the bars (u32 ×2), bp – their data (f64 ×22, elem::Bar::new), sn – the
/// nodes of the shells (u32 ×4, the last 0xFFFFFFFF – a triangle), sp – E ν t drill (f64 ×4), tn – TET10 (u32 ×10), tp – E ν
/// (f64 ×2), fix – the held DOF (u8, 6 per node), spring – f64, 6 per node; rel – the hinges of the bars (f64 ×12, elem::hinges;
/// empty – none), jn, jk – joints of two nodes (u32 ×2, f64 ×36).
#[pyclass]
pub struct Model { m: fem::Fem }

#[pymethods]
impl Model {
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(py: Python<'_>, x: &[u8], bn: &[u8], bp: &[u8], sn: &[u8], sp: &[u8], tn: &[u8], tp: &[u8], fix: &[u8], spring: &[u8],
           rel: &[u8], jn: &[u8], jk: &[u8]) -> PyResult<Model> {
        let m = run(py, || {
            let bars = rows::<f64, 22>(bp).iter().map(|p| Bar::new(p)).collect();
            let sp = rows::<f64, 4>(sp).into_iter().map(|[e, nu, t, drill]| ShellP { e, nu, t, drill }).collect();
            let tm = rows::<f64, 2>(tp).into_iter().map(|[e, nu]| elem::lame(e, nu)).collect();
            fem::Fem::new(rows(x), rows(bn), bars, rows(sn), sp, rows(tn), tm, fix.iter().map(|&b| b != 0).collect(), nums(spring), rows(rel),
                          rows(jn), rows::<f64, 36>(jk).into_iter().map(|k| std::array::from_fn(|i| std::array::from_fn(|j| k[6 * i + j]))).collect())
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

    /// The buckling modes (buck.rs) of the axial forces of the bars n (f64), the membrane forces of the shells s (f64 ×3), the
    /// stresses of the solids sig (f64 ×60): [(μ = 1/α, the global displacements)], descending.
    fn buckling<'py>(&self, py: Python<'py>, n: &[u8], s: &[u8], sig: &[u8], nev: usize) -> PyResult<Vec<(f64, Bound<'py, PyByteArray>)>> {
        let m = &self.m;
        if !m.ready || n.len() != 8 * m.bars.len() || s.len() != 24 * m.sn.len() || sig.len() != 480 * m.tn.len() { return Err(PyValueError::new_err("buckling")); }
        let r = run(py, || Ok(buck::modes(m, &buck::geometric(m, &nums(n), &rows(s), &nums(sig)), nev)))?;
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
