//! KAYENN mesher – a Python module (PyO3). The computation runs without the GIL; a panic is caught and returned as
//! an error (the program never crashes on a bad drawing).

pub mod buck;
pub mod bvh;
pub mod cfdpy;
pub mod chol;
pub mod crack;
pub mod elem;
pub mod fem;
pub mod field;
pub mod fempy;
pub mod geom;
pub mod gnl;
pub mod group;
pub mod kd;
pub mod lbm;
pub mod snow;
pub mod mesh;
pub mod nl;
pub mod order;
pub mod prof;
pub mod seq;
pub mod quad;
pub mod rc;
pub mod rcbar;
pub mod size;
mod bishop;
mod cell;
mod sim;
mod scalar;
mod slope;
pub mod surf;
pub mod tess;
pub mod tet;
pub mod tri;

use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict};
use geom::{Frame, V3};

fn bytes_of<T: Copy>(v: &[T]) -> Vec<u8> {
    let n = std::mem::size_of_val(v);
    let mut out = vec![0u8; n];
    unsafe { std::ptr::copy_nonoverlapping(v.as_ptr() as *const u8, out.as_mut_ptr(), n); }
    out
}

/// Meshes bars and plates: lines [(a, b, owner)], polygons [(loops, owner, opening)], points [(p, owner)],
/// owner_size [size per owner, ≤ 0 – none], refine [(kind 0 point | 1 line | 2 area, points, size, radius)],
/// size_pts [(x, y, z, size)], solids [(faces [loops], owner, the surface number of every face – empty for a
/// polyhedron)]. A face on a surface k has the region owner −10 − k. Returns a dict: X (bytes f64 ×3), bars (u32 ×4: a,
/// b, the midside node, region), faces (u32 ×8: 4 nodes – the fourth 0xFFFFFFFF for a triangle, 3 midside nodes of a
/// triangle on a solid, region), points (u32 ×2), tets (u32 ×11: TET10, region), regions [[owner]], warnings, stats.
/// 0xFFFFFFFF – none.
#[pyfunction]
#[pyo3(signature = (lines, polys, points, owner_size, refine, size_pts, h, tol, growth=0.3, quads=true, full_quad=false, features=true, smooth=5, solids=Vec::new()))]
#[allow(clippy::too_many_arguments)]
fn mesh_surfaces<'py>(py: Python<'py>, lines: Vec<(V3, V3, i64)>, polys: Vec<(Vec<Vec<V3>>, i64, bool)>,
                      points: Vec<(V3, i64)>, owner_size: Vec<f64>, refine: Vec<(u8, Vec<V3>, f64, f64)>,
                      size_pts: Vec<[f64; 4]>, h: f64, tol: f64, growth: f64, quads: bool, full_quad: bool, features: bool,
                      smooth: u32, solids: Vec<(Vec<Vec<Vec<V3>>>, i64, Vec<i64>)>) -> PyResult<Bound<'py, PyDict>> {
    if !(h > 0.0) || !(tol > 0.0) { return Err(PyRuntimeError::new_err("rozmiar elementu i tolerancja muszą być dodatnie")); }
    let mut rf = Vec::new();
    for (k, pts, s, r) in refine {
        match (k, pts.len()) {
            (0, n) if n >= 1 => rf.push(size::Refine::Point { p: pts[0], s, r }),
            (1, n) if n >= 2 => rf.push(size::Refine::Line { a: pts[0], b: pts[1], s, r }),
            (2, n) if n >= 3 => {
                let f = Frame::new(pts[0], geom::newell(&pts));
                let lp = pts.iter().map(|&p| f.to2(p)).collect();
                rf.push(size::Refine::Area { f, loops: vec![lp], s, r });
            }
            _ => {}
        }
    }
    let inp = mesh::Input { lines, polys, solids, points, owner_size, refine: rf, size_pts, h, tol, growth, quads, full_quad, features, smooth };
    let res = py.detach(move || std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || mesh::run(inp))));
    let out = match res {
        Ok(Ok(o)) => o,
        Ok(Err(e)) => return Err(PyRuntimeError::new_err(e)),
        Err(p) => {
            let msg = p.downcast_ref::<String>().cloned()
                .or_else(|| p.downcast_ref::<&str>().map(|s| s.to_string())).unwrap_or_else(|| "?".into());
            return Err(PyRuntimeError::new_err(format!("błąd wewnętrzny siatkowania: {msg}")));
        }
    };
    let d = PyDict::new(py);
    d.set_item("X", PyBytes::new(py, &bytes_of(&out.x)))?;
    d.set_item("bars", PyBytes::new(py, &bytes_of(&out.bars)))?;
    d.set_item("faces", PyBytes::new(py, &bytes_of(&out.faces)))?;
    d.set_item("points", PyBytes::new(py, &bytes_of(&out.points)))?;
    d.set_item("tets", PyBytes::new(py, &bytes_of(&out.tets)))?;
    d.set_item("regions", out.regions)?;
    d.set_item("warnings", out.warnings)?;
    d.set_item("stats", out.stats)?;
    Ok(d)
}

/// Interrupts a meshing in progress (from another thread): it ends with the error „przerwano”.
#[pyfunction]
fn cancel() { geom::CANCEL.store(true, std::sync::atomic::Ordering::Relaxed); }

/// Clears the interruption before a new meshing.
#[pyfunction]
fn reset_cancel() {
    geom::CANCEL.store(false, std::sync::atomic::Ordering::Relaxed);
    geom::progress(0, 0.0, 0.0, 0.0);
}

/// The progress of the meshing going on (called from another thread): (the step, the part of the work 0–1).
#[pyfunction]
fn progress() -> (u32, f64) {
    let o = std::sync::atomic::Ordering::Relaxed;
    (geom::STEP.load(o), geom::DONE.load(o) as f64 / 1000.0)
}

fn points(b: &[u8]) -> Vec<V3> {
    let f = |c: &[u8]| f64::from_le_bytes(c.try_into().unwrap());
    b.chunks_exact(24).map(|c| [f(&c[0..8]), f(&c[8..16]), f(&c[16..24])]).collect()
}

/// A surface of a solid (the description: surf::Surf::new); points – bytes f64 ×3.
#[pyclass(frozen)]
struct Surface { s: surf::Surf }

#[pymethods]
impl Surface {
    #[new]
    fn new(kind: &str, data: Vec<f64>) -> PyResult<Surface> {
        Ok(Surface { s: surf::Surf::new(kind, &data).map_err(PyRuntimeError::new_err)? })
    }
    /// The nearest points of the surface.
    fn project<'py>(&self, py: Python<'py>, pts: &[u8]) -> Bound<'py, PyBytes> {
        let out: Vec<V3> = points(pts).into_iter().map(|p| self.s.at(p)).collect();
        PyBytes::new(py, &bytes_of(&out))
    }
    /// The element size the curvature asks for at the points.
    fn size(&self, pts: &[u8], h: f64, af: f64) -> Vec<f64> {
        points(pts).into_iter().map(|p| surf::curv_size(self.s.radius(self.s.project(p, None)), h, af)).collect()
    }
    /// The triangles of the face bounded by the loops of indices: (new points, triangles – bytes u32 ×3).
    #[pyo3(signature = (loops, pts, rev, h, af=1.0, growth=0.3))]
    #[allow(clippy::too_many_arguments)]
    fn tess<'py>(&self, py: Python<'py>, loops: Vec<Vec<u32>>, pts: &[u8], rev: bool, h: f64, af: f64, growth: f64)
                 -> PyResult<(Bound<'py, PyBytes>, Bound<'py, PyBytes>)> {
        let p = points(pts);
        if loops.iter().flatten().any(|&i| i as usize >= p.len()) { return Err(PyRuntimeError::new_err("indeks punktu")); }
        let r = py.detach(|| std::panic::catch_unwind(std::panic::AssertUnwindSafe(
            || tess::tess_face(&self.s, &loops, &p, rev, h, af, growth))));
        match r {
            Ok(Ok((x, t))) => Ok((PyBytes::new(py, &bytes_of(&x)), PyBytes::new(py, &bytes_of(&t)))),
            Ok(Err(e)) => Err(PyRuntimeError::new_err(e)),
            Err(_) => Err(PyRuntimeError::new_err("błąd wewnętrzny podziału ściany")),
        }
    }
}

/// The number of crossings between the facets (loops) of a solid – 0 for a correct one.
#[pyfunction]
fn crossings(py: Python<'_>, facets: Vec<Vec<Vec<V3>>>) -> usize { py.detach(|| tess::crossings(&facets)) }

/// The wall thickness (or the gap) at every facet (loops, the number of its face) – infinity where there is none.
#[pyfunction]
fn thickness(py: Python<'_>, facets: Vec<Vec<Vec<V3>>>, face: Vec<u32>) -> Vec<f64> { py.detach(|| tess::thickness(&facets, &face)) }

/// The time of the stages since the last call: [(stage, seconds, calls)].
#[pyfunction]
fn timings() -> Vec<(&'static str, f64, usize)> { prof::take() }

/// The number of threads of the computation.
#[pyfunction]
fn threads() -> usize { rayon::current_num_threads() }

#[pymodule]
fn kayenn_mesh(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(mesh_surfaces, m)?)?;
    m.add_function(wrap_pyfunction!(cancel, m)?)?;
    m.add_function(wrap_pyfunction!(reset_cancel, m)?)?;
    m.add_function(wrap_pyfunction!(progress, m)?)?;
    m.add_function(wrap_pyfunction!(timings, m)?)?;
    m.add_function(wrap_pyfunction!(threads, m)?)?;
    m.add_class::<fempy::Model>()?;
    m.add_function(wrap_pyfunction!(fempy::tet_detj, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::area_load, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::point_load, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::rc_design, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::rc_check, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::rc_spans, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::rc_level, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::rc_bar_design, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::rc_bar_check, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::rc_bar_curv, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::slope_srm, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::slope_ties, m)?)?;
    m.add_function(wrap_pyfunction!(fempy::slope_bishop, m)?)?;
    m.add_class::<Surface>()?;
    m.add_class::<cfdpy::WindFlow>()?;
    m.add_function(wrap_pyfunction!(cfdpy::flow_done, m)?)?;
    m.add_function(wrap_pyfunction!(snow::snow_drift, m)?)?;
    m.add_function(wrap_pyfunction!(snow::snow_settle, m)?)?;
    m.add_function(wrap_pyfunction!(snow::snow_blow, m)?)?;
    m.add_class::<fempy::Scalar>()?;
    m.add_function(wrap_pyfunction!(crossings, m)?)?;
    m.add_function(wrap_pyfunction!(thickness, m)?)?;
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}
