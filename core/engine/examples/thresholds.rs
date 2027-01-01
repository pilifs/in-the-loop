//! Compare every integer threshold over independent chains. Each event
//! tightens its chain's previous limit by one, with all cut points distinct.
use itl_engine::causal::{survey, Outcome, Review, State, Step, Test};
use std::hint::black_box;
use std::time::Instant;

fn main() {
    const N: u64 = 100_000;
    const CHAINS: u64 = 100;
    let steps: Vec<_> = (0..N).map(|i| Step {
        position: i + 1,
        reads: vec![],
        writes: vec![(i % CHAINS) as u32],
        test: Test::AtLeast(N - i, true),
    }).collect();
    let mut times = Vec::new();
    for _ in 0..6 {
        let start = Instant::now();
        let bands = survey(black_box(&steps), 0, u64::MAX, |_, outcome| {
            let changed = outcome == Outcome::Changed;
            (changed, [changed as u64, (outcome == Outcome::Dependent) as u64])
        }).unwrap();
        times.push(start.elapsed());
        assert_eq!(bands.len(), N as usize + 1);
        for (i, band) in bands.iter().enumerate() {
            let n = i as u64;
            assert_eq!(band.first, if n == 0 { 0 } else { n + 1 });
            assert_eq!(band.last, if n == N { u64::MAX } else { n + 1 });
            assert_eq!(band.earliest, (n > 0).then_some(N - n + 1));
            assert_eq!(band.totals, [n.min(CHAINS), n.saturating_sub(CHAINS)]);
        }
        for i in [0, 1, 99, 100, 101, 50_000, 100_000] {
            let band = &bands[i];
            let rule = Review { bound: Some(band.last) };
            let full = rule.replay(&mut State::default(), N, &steps).unwrap();
            let mut counts = [0, 0];
            let mut first = None;
            for (row, d) in steps.iter().zip(full) {
                match d {
                    itl_engine::causal::Decision::Changed => {
                        first.get_or_insert(row.position);
                        counts[0] += 1;
                    }
                    itl_engine::causal::Decision::Dependent(_) => counts[1] += 1,
                    _ => {}
                }
            }
            assert_eq!((first, counts), (band.earliest, band.totals));
        }
    }
    times[1..].sort_unstable();
    println!("events={N} chains={CHAINS} ranges={} first={:?} median={:?}", N + 1, times[0], times[3]);
}
