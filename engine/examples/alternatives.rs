//! A new edit on each independent chain, followed by joins in pairs.
//! Check every alternative at every cut without retaining the event tape.
use itl_engine::causal::{Alternatives, Choice};
use std::hint::black_box;
use std::time::{Duration, Instant};

fn main() {
    const WIDTH: usize = 1024;
    const ROUNDS: usize = 1024;
    const JOIN: usize = ROUNDS / 2;
    let mut times = Vec::new();
    for _ in 0..6 {
        let mut stream = Alternatives::new(black_box(WIDTH)).unwrap();
        let mut elapsed = Duration::ZERO;
        for start in (0..ROUNDS).step_by(64) {
            let now = Instant::now();
            for round in start..start + 64 {
                for i in 0..WIDTH {
                    let offset = (round * WIDTH + i) as u64;
                    let changes = [i];
                    let keys = [i, i ^ 1];
                    let n = usize::from(round == 0);
                    let writes = &keys[..1 + usize::from(round == JOIN)];
                    stream.push(offset, &[], writes, true, &changes[..n]).unwrap();
                }
            }
            let results: Vec<_> = (0..WIDTH).map(|i| stream.summary(i).unwrap()).collect();
            elapsed += now.elapsed();
            let end = start + 64;
            for (i, choice) in results.into_iter().enumerate() {
                // Both visits to each joined pair depend on the changed key.
                let affected = (end + end.saturating_sub(JOIN)) as u64;
                assert_eq!(choice, Choice {
                    same: stream.next_offset() - affected, changed: 1, dependent: affected - 1,
                    unknown: 0, first: Some(i as u64),
                });
            }
        }
        times.push(elapsed);
    }
    times[1..].sort_unstable();
    println!("events={} alternatives={WIDTH} cuts={} first={:?} median={:?}",
             ROUNDS * WIDTH, ROUNDS / 64, times[0], times[3]);
}
