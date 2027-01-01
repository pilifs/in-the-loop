//! A fleet of sensors. Each reading can explain two reports. A later
//! collision on a reading number invalidates both at the original cut.
use itl_engine::causal::Attributed;
use std::hint::black_box;
use std::time::{Duration, Instant};

fn main() {
    const SENSORS: usize = 1024;
    const ROUNDS: usize = 1024;
    const STEP: usize = 64;
    let references: Vec<_> = (0..ROUNDS / 2).step_by(8).flat_map(|round| {
        (0..SENSORS).flat_map(move |i| {
            let link = Some((round * SENSORS + i, Some(i)));
            [(link, true), (link, false)]
        })
    }).collect();
    let mut times = Vec::new();
    for _ in 0..6 {
        let start = Instant::now();
        let mut review = Attributed::new(SENSORS + 1, black_box(&references).iter().copied()).unwrap();
        let init = start.elapsed();
        let mut elapsed = Duration::ZERO;
        for cut in (STEP..=ROUNDS).step_by(STEP) {
            let start = Instant::now();
            for round in cut - STEP..cut {
                for i in 0..SENSORS {
                    // The last half reuses half the numbers from the
                    // first, with a different commitment. No tie wins.
                    let source = (round % 16 == 0 || round < ROUNDS / 2).then_some((
                        round % (ROUNDS / 2) * SENSORS + i, Some(i + round / (ROUNDS / 2)),
                    ));
                    let edits = [i + 1];
                    let offset = (round * SENSORS + i) as u64;
                    review.push(offset, &[], &[i], true, &edits[..usize::from(round == 0)], source)
                        .unwrap();
                }
            }
            let counts: Vec<_> = (0..=SENSORS).map(|i| review.lost(i).unwrap()).collect();
            elapsed += start.elapsed();
            let n = cut.min(ROUNDS / 2) / 8 - cut.saturating_sub(ROUNDS / 2) / 16;
            assert_eq!(review.linked(), n * SENSORS * 2);
            assert_eq!(review.supported(), review.linked());
            assert_eq!(counts[0], (0, 0));
            assert!(counts[1..].iter().all(|&counts| counts == (2 * n as u64, n as u64)));
        }
        times.push((elapsed, init));
    }
    let mut prepared: Vec<_> = times[1..].iter().map(|t| t.1).collect();
    prepared.sort_unstable();
    times[1..].sort_unstable();
    println!("events={} references={} choices={} cuts={} prepare={:?} replay={:?}",
             ROUNDS * SENSORS, references.len(), SENSORS + 1, ROUNDS / STEP, prepared[2], times[3].0);
}
