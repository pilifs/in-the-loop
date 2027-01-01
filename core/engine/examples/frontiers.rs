//! Count overlapping changes in a chain with a second path to every successor.
use itl_engine::dependencies::Graph;
use std::hint::black_box;
use std::time::Instant;

fn main() {
    const VERTICES: u32 = 65_536;
    const WEIGHT: u32 = 16;
    let parents: Vec<_> = (0..VERTICES).map(|i| match i {
        0 => vec![],
        1 => vec![0],
        _ => vec![i - 1, i - 2],
    }).collect();
    let graph = Graph::new(&parents).unwrap();
    let changes: Vec<_> = (0..VERTICES).step_by(16).map(|i| vec![i, i + 1, VERTICES - 1]).collect();
    let observations: Vec<_> = (0..VERTICES).flat_map(|id| {
        (0..WEIGHT).map(move |i| (id, [true, i % 4 == 0]))
    }).collect();

    let mut times = Vec::new();
    for _ in 0..8 {
        let start = Instant::now();
        let results = graph.frontiers(black_box(&changes), black_box(&observations)).unwrap();
        times.push(start.elapsed());
        assert_eq!(results.len(), changes.len());
        for (result, edits) in results.iter().zip(&changes) {
            // The first root shadows both later roots. The union is one suffix.
            let n = ((VERTICES - edits[0]) * WEIGHT) as usize;
            assert_eq!(result.active, 1);
            assert_eq!(result.reached, [n, n / 4]);
        }
    }
    times[1..].sort_unstable();
    println!("vertices={VERTICES} edges={} choices={} observations={} first={:?} median={:?}",
             parents.iter().map(Vec::len).sum::<usize>(), changes.len(), observations.len(), times[0], times[4]);
}
