//! Small groups of threads for the analyses that solve a small model hundreds of times (cracking): on many cores waking
//! and joining all the threads costs more than they give. Several analyses at the same time are spread over the groups, so
//! there are never more working threads than cores.

use rayon::{ThreadPool, ThreadPoolBuilder};
use std::sync::{atomic::{AtomicUsize, Ordering::*}, OnceLock};

/// threads in a group, the operations of one factorisation from which all the threads are used
const SIZE: usize = 4;
const SMALL: f64 = 5e9;

/// The threads an analysis runs on: a group of its own or shared with other analyses, or (None) all of them.
pub struct Group(Option<&'static (ThreadPool, AtomicUsize)>);

impl Group {
    /// The least busy group for a model whose factorisation takes ops operations.
    pub fn new(ops: f64) -> Group {
        static ALL: OnceLock<Vec<(ThreadPool, AtomicUsize)>> = OnceLock::new();
        let n = rayon::current_num_threads();
        if ops >= SMALL || n < 2 * SIZE { return Group(None); }
        let all = ALL.get_or_init(|| (0..n / SIZE).map_while(|_| Some((ThreadPoolBuilder::new().num_threads(SIZE).build().ok()?, AtomicUsize::new(0)))).collect());
        let g = all.iter().min_by_key(|g| g.1.load(Relaxed));
        if let Some(g) = g { g.1.fetch_add(1, Relaxed); }
        Group(g)
    }
    /// Runs f with the parallel loops on the threads of the group.
    pub fn run<T: Send>(&self, f: impl FnOnce() -> T + Send) -> T { match self.0 { Some(g) => g.0.install(f), None => f() } }
}
impl Drop for Group { fn drop(&mut self) { if let Some(g) = self.0 { g.1.fetch_sub(1, Relaxed); } } }
