//! The time spent in the stages of the computation (kayenn_mesh.timings) – to see which of them use all the cores. Cheap:
//! two clock readings per stage.

use std::collections::BTreeMap;
use std::sync::Mutex;
use std::time::Instant;

static SUM: Mutex<BTreeMap<&'static str, (f64, usize)>> = Mutex::new(BTreeMap::new());

/// The stage goes on until the value is dropped; stages inside another one are counted in both.
pub struct Stage(&'static str, Instant);
pub fn stage(name: &'static str) -> Stage { Stage(name, Instant::now()) }
impl Drop for Stage {
    fn drop(&mut self) {
        let t = self.1.elapsed().as_secs_f64();
        if let Ok(mut m) = SUM.lock() { let e = m.entry(self.0).or_insert((0.0, 0)); e.0 += t; e.1 += 1; }
    }
}

/// (the stage, seconds, calls) since the last call; the counters start again.
pub fn take() -> Vec<(&'static str, f64, usize)> {
    SUM.lock().map(|mut m| std::mem::take(&mut *m)).unwrap_or_default().into_iter().map(|(k, (t, n))| (k, t, n)).collect()
}
