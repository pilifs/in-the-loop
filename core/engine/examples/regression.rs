//! Select intact groups from a generated history. Each block's four
//! equally rare labels have a redundant first choice. Protect one such
//! choice per four blocks, plus the first example per witness category.
use itl_engine::cover::regression;
use std::hint::black_box;
use std::time::Instant;

fn main() {
    const BLOCKS: u32 = 32_768;
    const EVENTS: u32 = 1 << 20;
    let mut groups = Vec::new();
    let mut required = Vec::new();
    let mut expected = Vec::new();
    for i in 0..BLOCKS {
        let k = 4 * i;
        groups.extend([vec![k, k + 1], vec![k, k + 2], vec![k + 1, k + 3],
                       vec![k + 2], vec![k + 3], vec![]]);
        if i % 4 == 0 {
            required.push(6 * i);
            expected.push(6 * i);
        }
        expected.extend([6 * i + 1, 6 * i + 2, 6 * i + 5]);
    }
    // Each first witness obliges an otherwise empty group. Subsequent
    // occurrences point to other groups and must never replace the first.
    let events = (0..EVENTS).map(|i| {
        let label = i % BLOCKS;
        (6 * label + if i < BLOCKS { 5 } else { 0 }, label)
    }).collect::<Vec<_>>();
    let mut times = Vec::new();
    for _ in 0..6 {
        let inputs = groups.clone();
        let start = Instant::now();
        let reduced = regression(inputs, black_box(&required), black_box(&events)).unwrap();
        times.push(start.elapsed());
        assert_eq!(reduced.groups, expected);
        assert!(reduced.witnesses.into_iter().eq(0..BLOCKS as usize));
    }
    times[1..].sort_unstable();
    println!("groups={} labels={} events={EVENTS} retained={} first={:?} median={:?}",
             groups.len(), 4 * BLOCKS, expected.len(), times[0], times[3]);
}
