//! Repeatedly use a deep substitution line. The only earlier success
//! sits at its far end. A traversal per poll would revisit N² entries.
use itl_engine::precedence::baseline::{project, Evidence, Observation, ResultKind, Use};
use std::time::Instant;

fn main() {
    const N: u32 = 50_000;
    let mut rows: Vec<_> = (0..N).map(|i| {
        let kind = if i + 1 == N { ResultKind::Success } else { ResultKind::Excluded };
        Observation(i.checked_sub(1), kind, None, None, Some(0), Some(2))
    }).collect();
    rows.extend((0..N).map(|_| Observation(None, ResultKind::Success, Some(1), Some(1), None, None)));
    let uses: Vec<_> = (N..2*N).map(|id| Use(id, Evidence::Matched, vec![0])).collect();
    let mut times = Vec::new();
    for _ in 0..11 {
        let start = Instant::now();
        let result = project(&rows, &uses).unwrap();
        times.push(start.elapsed());
        assert_eq!(result.relevant.len(), rows.len());
        assert_eq!(result.decisions.len(), uses.len());
        for d in result.decisions {
            assert!(d.gap.is_none() && d.violations.is_empty());
            assert_eq!(d.edges[0].provider, Some(N - 1));
            assert_eq!(d.edges[0].delay, Some(1));
            assert!(!d.edges[0].declared);
        }
    }
    times.sort_unstable();
    println!("occurrences={} uses={N} median_ms={:.3}", rows.len(), times[5].as_secs_f64() * 1e3);
}
