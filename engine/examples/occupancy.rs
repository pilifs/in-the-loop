//! Measure the ordered rule and a delayed-start interval cohort separately.
use itl_engine::resources::occupancy::{project, Active, Claim, Clocks, Ledger, Record};
use itl_engine::{Event, Owner};
use std::time::Instant;

const COUNT: usize = 100_000;
const WIDTH: u64 = 8;

fn main() {
    // Starts occupy exactly WIDTH ticks. Each new start replaces a
    // different set of predecessors, even across journal batch boundaries.
    let tape: Vec<_> = (1..=COUNT as u64).map(|n| Event {
        run: 0,
        input: Claim {
            group: Some(0),
            clocks: Clocks(Some(n as i64), Some(n as i64), Some((n + WIDTH) as i64)),
            own: Active(n, Some(1)),
            active: (n.saturating_sub(WIDTH - 1).max(1)..n).map(|k| Active(k, Some(1))).collect(),
        },
    }).collect();
    let mut ordered = Vec::new();
    for _ in 0..11 {
        let mut owner = Owner::new(Ledger, 1);
        let mut links = 0;
        let now = Instant::now();
        for group in tape.chunks(512) {
            owner.replay(owner.next_offset(), group, |at, result, _| {
                let seen = result.unwrap();
                let count = at.offset.min(WIDTH - 1);
                assert_eq!(seen.earliest, Some(at.offset as i64 + 1));
                assert_eq!(seen.missing, 0);
                assert!(seen.peers.iter().copied().eq(at.offset + 1 - count..at.offset + 1));
                links += seen.peers.len();
            }).unwrap();
        }
        ordered.push(now.elapsed());
        assert_eq!(links, 699_972);
    }

    // At each later admission 50,000 possible peers are still running.
    // Every one of them finishes at the delayed start, so none is forced.
    let spans: Vec<_> = (0..COUNT).map(|i| {
        let (a, s, e) = if i % 2 == 0 { (0, 0, 2) } else { (1, 2, 3) };
        Record::Interval(Some(0), Clocks(Some(a), Some(s), Some(e)))
    }).collect();
    let mut cold = Vec::new();
    for _ in 0..11 {
        let now = Instant::now();
        let result = project(&spans, 0).unwrap();
        cold.push(now.elapsed());
        assert!(result.peers.iter().all(|row| row.as_deref() == Some(&[])));
        assert_eq!(result.ties.len(), 1);
        assert!(result.ties[0].iter().copied().eq((0..COUNT as u32).step_by(2)));
        assert!(result.order.iter().copied().eq((0..COUNT as u32).step_by(2).chain((1..COUNT as u32).step_by(2))));
    }
    ordered.sort_unstable();
    cold.sort_unstable();
    println!("events={COUNT} observed_links=699972 ordered_ms={:.3} delayed_ms={:.3}",
             ordered[5].as_secs_f64() * 1e3, cold[5].as_secs_f64() * 1e3);
}
