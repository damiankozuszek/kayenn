//! The wind flow (lbm.rs) for Python: numpy arrays in and out as bytes, the computation without the GIL.

use crate::lbm::{self, Flow, Setup, P3, Q};
use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::PyByteArray;
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};

pub fn rows<T: Copy + Default, const N: usize>(b: &[u8]) -> Vec<[T; N]> {
    let s = std::mem::size_of::<[T; N]>();
    let mut v = vec![[T::default(); N]; b.len() / s];
    // SAFETY: plain numbers, the length checked by the division above
    unsafe { std::ptr::copy_nonoverlapping(b.as_ptr(), v.as_mut_ptr() as *mut u8, v.len() * s); }
    v
}
pub fn out<'py, T: Copy>(py: Python<'py>, v: &[T]) -> Bound<'py, PyByteArray> {
    // SAFETY: T – plain numbers without padding
    PyByteArray::new(py, unsafe { std::slice::from_raw_parts(v.as_ptr() as *const u8, std::mem::size_of_val(v)) })
}
pub fn guard<T: Send>(py: Python<'_>, f: impl FnOnce() -> Result<T, String> + Send) -> PyResult<T> {
    match py.detach(|| std::panic::catch_unwind(std::panic::AssertUnwindSafe(f))) {
        Ok(r) => r.map_err(PyRuntimeError::new_err),
        Err(_) => Err(PyRuntimeError::new_err("błąd wewnętrzny obliczeń przepływu")),
    }
}

static DONE: AtomicU32 = AtomicU32::new(0);

/// The steps of the level 0 made since the last flow_new (called from another thread).
#[pyfunction]
pub fn flow_done() -> u32 { DONE.load(Relaxed) }

/// The flow around buildings: dx – the cell of the coarsest level [m], lo – the corner of the domain (z = 0 – the ground), n – its
/// cells, boxes – the finer levels, tri – triangles (f64 ×9), prof, sig – the wind at the heights of the cells (f32, lattice
/// units), modes – the waves of the gusts for every level (f32 ×7), nu – the viscosity in cells of the level 0.
#[pyclass]
pub struct WindFlow { f: Flow }

#[pymethods]
impl WindFlow {
    #[new]
    #[pyo3(signature = (dx, lo, n, boxes, tri, grow, prof, sig, modes, nu, smag, z0, z0w, sponge))]
    #[allow(clippy::too_many_arguments)]
    fn new(py: Python<'_>, dx: f64, lo: P3, n: [usize; 3], boxes: Vec<[[usize; 2]; 3]>, tri: &[u8], grow: f64, prof: &[u8], sig: &[u8],
           modes: Vec<Vec<u8>>, nu: f64, smag: f64, z0: f64, z0w: f64, sponge: usize) -> PyResult<WindFlow> {
        let tri = rows::<f64, 9>(tri).iter().map(|t| [[t[0], t[1], t[2]], [t[3], t[4], t[5]], [t[6], t[7], t[8]]]).collect();
        let one = |b: &[u8]| rows::<f32, 1>(b).into_iter().map(|[x]| x).collect::<Vec<f32>>();
        let s = Setup { dx, lo, n, boxes, tri, grow, prof: one(prof), sig: one(sig), modes: modes.iter().map(|m| rows::<f32, 7>(m)).collect(), nu, smag, z0, z0w, sponge };
        DONE.store(0, Relaxed);
        Ok(WindFlow { f: guard(py, move || Flow::new(s))? })
    }
    /// The bars (lbm::Rods): the cells of the finest level, the places of the pieces, the weights, the axes, the drag.
    fn set_rods(&mut self, cells: &[u8], first: &[u8], at: &[u8], w: &[u8], axes: &[u8], drag: &[u8]) -> PyResult<()> {
        let one = |b: &[u8]| rows::<u32, 1>(b).into_iter().map(|[x]| x).collect::<Vec<u32>>();
        let r = lbm::Rods { cells: one(cells), first: one(first), at: one(at), w: rows::<f32, 1>(w).into_iter().map(|[x]| x).collect(),
                            axes: rows(axes), drag: rows(drag) };
        let l = &self.f.lev[self.f.lev.len() - 1];
        if r.first.len() != r.axes.len() + 1 || r.drag.len() != r.axes.len() * lbm::TURN || r.w.len() != r.at.len()
            || r.first.windows(2).any(|p| p[1] < p[0]) || r.first.last().is_none_or(|&n| n as usize != r.at.len())
            || r.at.iter().any(|&k| k as usize >= r.cells.len()) || r.cells.iter().any(|&c| c as usize >= l.cells()) {
            return Err(PyRuntimeError::new_err("niepoprawny opis prętów"));
        }
        self.f.rods = r;
        Ok(())
    }
    /// n steps of the level 0; avg – gather the averages; every – the steps in one value of the history of the wall pressure.
    #[pyo3(signature = (n, avg=false, every=0))]
    fn run(&mut self, py: Python<'_>, n: usize, avg: bool, every: u32) -> PyResult<()> {
        self.f.hist_every = every;
        let f = &mut self.f;
        guard(py, move || f.run(n, avg, &DONE))
    }
    /// The box of cells of the coarsest level with undisturbed air, whose mean density is gathered with the averages.
    fn set_far(&mut self, b: [[usize; 2]; 3]) { self.f.far = b; }
    fn far(&self) -> f64 { self.f.far_mean() }
    fn clear(&mut self) { self.f.clear(); }
    #[getter]
    fn samples(&self) -> u64 { self.f.samples }
    /// The finest level: (the corner of the first cell with the ghosts, the cell, the cells).
    fn fine(&self) -> (P3, f64, [usize; 3]) {
        let l = &self.f.lev[self.f.lev.len() - 1];
        (std::array::from_fn(|a| l.lo[a] - l.g[a] as f64 * l.dx), l.dx, l.n)
    }
    /// The averages (f32 ×6 per cell): ρ − 1, u, |u|², the variance of ρ.
    fn mean<'py>(&self, py: Python<'py>) -> Bound<'py, PyByteArray> { out(py, &py.detach(|| self.f.mean())) }
    /// The cells of the levels: [(updated, wall)].
    fn sizes(&self) -> Vec<(usize, usize)> {
        self.f.lev.iter().map(|l| ((0..3).map(|a| l.n[a] - 2 * l.g[a]).product(), l.walls().len())).collect()
    }
    /// The links cut by the triangles of the air cells of the finest level: (cell, triangle, the wall cell – u32 ×3; the place of the
    /// cut, the side of the triangle ±1, |c·n| – f32 ×5), all the cells inside closed buildings (u32).
    #[allow(clippy::type_complexity)]
    fn links<'py>(&self, py: Python<'py>) -> (Bound<'py, PyByteArray>, Bound<'py, PyByteArray>, Bound<'py, PyByteArray>) {
        let l = &self.f.lev[self.f.lev.len() - 1];
        let (mut a, mut b, mut dead) = (Vec::<[u32; 3]>::new(), Vec::<[f32; 5]>::new(), Vec::<u32>::new());
        for (i, w) in self.f.walls().iter().enumerate() {
            if w.dead { dead.push(w.cell); continue; }
            let c = w.cell as usize;
            let p = l.centre(c % l.n[0], c / l.n[0] % l.n[1], c / l.n[0] / l.n[1]);
            for q in 0..Q {
                if w.q[q] > 1.0 || w.t[q] == u32::MAX { continue; }
                let t = &self.f.tri[w.t[q] as usize];
                let e = lbm::dir(q).map(|x| x as f64);
                let n = lbm::cross(std::array::from_fn(|k| t[1][k] - t[0][k]), std::array::from_fn(|k| t[2][k] - t[0][k]));
                let s = lbm::dot(e, n) / lbm::dot(n, n).sqrt().max(1e-300);
                a.push([w.cell, w.t[q], i as u32]);
                let at: P3 = std::array::from_fn(|k| p[k] + w.q[q] as f64 * e[k] * l.dx);
                b.push([at[0] as f32, at[1] as f32, at[2] as f32, if s < 0.0 { 1.0 } else { -1.0 }, s.abs() as f32]);
            }
        }
        (out(py, &a), out(py, &b), out(py, &dead))
    }
    /// The history of ρ − 1 at the wall cells (f32, rows of all the wall cells).
    fn history<'py>(&self, py: Python<'py>) -> Bound<'py, PyByteArray> { out(py, &self.f.hist) }
    /// The mean ρ − 1 and u in a box of cells of the coarsest level now.
    fn probe(&self, b: [[usize; 2]; 3]) -> [f64; 4] { self.f.probe(b) }
}
