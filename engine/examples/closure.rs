//! Alternatives sharing observations. Recover the exact schedule of
//! withdrawals without evaluating every candidate subset or every price.
use itl_engine::dependencies::closure::Problem;
use std::time::Instant;

fn main() {
    const BLOCKS: u32 = 16_384;
    let mut weights = Vec::new();
    let mut edges = Vec::new();
    for i in 0..BLOCKS {
        // Each pair pays once for a shared observation. A second, indirect
        // path reaches it through a shared input, also needed by the previous
        // pair. The later observation stays charged until BOTH pairs go.
        let benefit = i % 128 + 1;
        let a = i * 4;
        weights.extend([(benefit, 0), (benefit, 0), (0, 0), (0, 2)]);
        edges.extend([(a, a + 2), (a + 1, a + 2), (a + 2, a + 3), (a, a + 3)]);
        if i % 128 != 0 {
            edges.push((a - 4, a + 2));
        }
    }
    let problem = Problem::new(&weights, &edges).unwrap();
    let mut times = Vec::new();
    for _ in 0..6 {
        let start = Instant::now();
        let steps = problem.steps();
        times.push(start.elapsed());
        assert_eq!(steps.len(), 128);
        for (n, step) in steps.iter().enumerate() {
            assert_eq!(step.cost, 256);
            assert_eq!(step.benefit, 256 * (n + 1) as u64);
            assert_eq!(step.removed.len(), 512);
            assert!(step.removed.iter().all(|&id| (id / 4 % 128) as usize == n));
        }
        if times.len() == 1 {
            println!("vertices={} implications={} steps={}", weights.len(), edges.len(), steps.len());
        }
    }
    // Cross-check all interval boundaries by single-price solves.
    for (choice, step) in problem.frontier().zip(problem.steps()) {
        assert_eq!(choice, problem.select(step.benefit, step.cost).unwrap());
    }
    times[1..].sort_unstable();
    println!("first={:?} median={:?}", times[0], times[3]);
}
