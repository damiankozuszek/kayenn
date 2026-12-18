//! KAYENN mesher – a Python module (PyO3). The computation runs without the GIL; a panic is caught and returned as
//! an error (the program never crashes on a bad drawing).

pub mod geom;
pub mod kd;
pub mod mesh;
pub mod quad;
pub mod size;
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
/// size_pts [(x, y, z, size)]. Returns a dict: X (bytes f64 ×3), bars (u32 ×3: a, b, region), faces (u32 ×5: 4
/// nodes – the fourth 0xFFFFFFFF for a triangle, region), points (u32 ×2), regions [[owner]], warnings, stats.
#[pyfunction]
#[pyo3(signature = (lines, polys, points, owner_size, refine, size_pts, h, tol, growth=0.3, quads=true, full_quad=false, features=true, smooth=5))]
#[allow(clippy::too_many_arguments)]
fn mesh_surfaces<'py>(py: Python<'py>, lines: Vec<(V3, V3, i64)>, polys: Vec<(Vec<Vec<V3>>, i64, bool)>,
                      points: Vec<(V3, i64)>, owner_size: Vec<f64>, refine: Vec<(u8, Vec<V3>, f64, f64)>,
                      size_pts: Vec<[f64; 4]>, h: f64, tol: f64, growth: f64, quads: bool, full_quad: bool, features: bool,
                      smooth: u32) -> PyResult<Bound<'py, PyDict>> {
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
    let inp = mesh::Input { lines, polys, points, owner_size, refine: rf, size_pts, h, tol, growth, quads, full_quad, features, smooth };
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
    d.set_item("regions", out.regions)?;
    d.set_item("warnings", out.warnings)?;
    d.set_item("stats", out.stats)?;
    Ok(d)
}

#[pymodule]
fn kayenn_mesh(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(mesh_surfaces, m)?)?;
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}
