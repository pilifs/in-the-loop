//! Compare exact first-divergence queries with scalar prefix replay.
//! Input generation, checking, formatting and startup are outside the timer.
use itl_engine::resources::ledger::{Change, Entry, Index, Prefix};
use std::hint::black_box;
use std::time::Instant;

fn scan(rows: &[Entry], limit: u64) -> Prefix {
    let mut retained = 0;
    for (kept, &Entry(reserve, paid)) in rows.iter().enumerate() {
        let fits = reserve <= limit - retained;
        if fits != paid.is_some() {
            let change = if fits { Change::Fresh } else { Change::Stopped };
            return Prefix { kept, retained, change: Some(change) };
        }
        retained += paid.unwrap_or(0);
    }
    Prefix { kept: rows.len(), retained, change: None }
}

fn timed<T>(times: &mut Vec<f64>, call: impl FnOnce() -> T) -> T {
    let start = Instant::now();
    let result = black_box(call());
    times.push(start.elapsed().as_secs_f64() * 1e3);
    result
}

fn main() {
    // Every seventh request sets a new maximum. Smaller later minima
    // cannot become the first change on any prefix of this account.
    let n = 200_000;
    let ceiling = n + 100;
    let mut rows: Vec<_> = (0..n).map(|i| Entry(100 - i % 7 * 7, Some(1))).collect();
    rows.push(Entry(101, None));
    let proposals: Vec<_> = (0..300).map(|i| i * (ceiling + 1) / 299).collect();
    let [mut build, mut replay, mut seek, mut all] = std::array::from_fn(|_| Vec::new());
    let mut count = 0;
    for _ in 0..11 {
        let ledger = timed(&mut build, || Index::new(ceiling, black_box(&rows)).unwrap());
        let expected = timed(&mut replay, || {
            proposals.iter().map(|&cap| scan(black_box(&rows), cap)).collect::<Vec<_>>()
        });
        let actual = timed(&mut seek, || {
            proposals.iter().map(|&cap| ledger.compare(cap, None).unwrap()).collect::<Vec<_>>()
        });
        let ranges = timed(&mut all, || ledger.ranges(u64::MAX));
        count = ranges.len();
        assert_eq!(actual, expected);
        assert_eq!(ranges[0].start, 0);
        assert_eq!(ranges.last().unwrap().end, u64::MAX);
        assert!(ranges.windows(2).all(|p| p[0].end + 1 == p[1].start && p[0].prefix != p[1].prefix));
        for range in ranges {
            assert_eq!(ledger.compare(range.start, None).unwrap(), range.prefix);
            assert_eq!(ledger.compare(range.end, None).unwrap(), range.prefix);
        }
    }
    for trials in [&mut build, &mut replay, &mut seek, &mut all] {
        trials.sort_by(f64::total_cmp);
    }
    println!("{} entries, {} proposals, {count} ranges, 11 trials", rows.len(), proposals.len());
    println!("median ms · build {:.4} · scalar {:.4} · indexed {:.4} · ranges {:.4}",
             build[5], replay[5], seek[5], all[5]);
}
