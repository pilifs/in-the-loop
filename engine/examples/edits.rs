//! Compare one coordinated proposal against full replay on predecoded lease ticks.
mod workload;

use itl_engine::{At, Event, Owner};
use std::hint::black_box;
use std::time::Instant;
use workload::{generate, Decision, Scheduler};

const COUNT: usize = 1 << 20;
const RUNS: usize = 8192;

fn late() {
    let mut events: Vec<_> = (1..=COUNT).map(|i| {
        Event { run: 0, input: generate(i as u64 * 150_000, 1, 0) }
    }).collect();
    let mut baseline = Owner::new(Scheduler, 1);
    baseline.replay(0, &events, |_, _, _| {}).unwrap();
    let target = COUNT - 217;
    let mut expected = Owner::new(Scheduler, 1);
    let mut observations = Vec::new();
    let mut replacement = generate(1, 1, 0);
    std::mem::swap(&mut events[target].input, &mut replacement);
    expected.replay(0, &events, |at, d, fx| {
        if at.offset >= target as u64 { observations.push((at, d, fx.to_vec())); }
    }).unwrap();
    std::mem::swap(&mut events[target].input, &mut replacement);
    let prefix = Owner::new(Scheduler, 1);
    let start = Instant::now();
    let mut index = prefix.index(0, &events).unwrap();
    println!("events={COUNT} slots=1 build_ms={:.3}", start.elapsed().as_secs_f64() * 1e3);
    for stride in [0, 4096, 256] {
        let start = Instant::now();
        let saved = index.checkpoint_every(stride, |_, _| true);
        let prepared = start.elapsed();
        let work = index.work(target as u64).unwrap();
        let mut elapsed = Vec::new();
        for trial in 0..18 {
            let mut output = Vec::with_capacity(observations.len());
            let start = Instant::now();
            let edited = index.edit(target as u64, black_box(&replacement), |at, d, fx| {
                output.push((at, d, fx.to_vec()));
            }).unwrap();
            if trial > 2 { elapsed.push(start.elapsed()); }
            assert_eq!(work, edited.replayed);
            assert!(observations == output);
            assert_eq!(expected.state(0), Some(&edited.state));
            assert_ne!(baseline.state(0), Some(&edited.state));
        }
        elapsed.sort_unstable();
        println!("stride={stride} checkpoints={saved} prepare_ms={:.3} replayed={work} edit_us={:.2}",
                 prepared.as_secs_f64() * 1e3, elapsed[7].as_secs_f64() * 1e6);
    }
}

fn main() {
    if std::env::args().nth(1).as_deref() == Some("--late") {
        return late();
    }
    let source = || (1..=COUNT).map(|seq| {
        let input = generate(seq as u64, RUNS, 0);
        Event { run: input.run, input }
    }).collect::<Vec<_>>();
    let original = source();
    let owner = Owner::new(Scheduler, RUNS);
    let mut baseline = owner.fork();
    baseline.replay(0, &original, |_, _, _| {}).unwrap();
    let start = Instant::now();
    let index = owner.index(0, &original).unwrap();
    println!("events={COUNT} slots={RUNS} build_ms={:.3}", start.elapsed().as_secs_f64() * 1e3);

    for touched in [1, 8, 64, 2048, RUNS] {
        let mut changed = source();
        let mut first = vec![u64::MAX; RUNS];
        let mut occurrences = vec![0; RUNS];
        let mut edits = Vec::new();
        for (i, event) in changed.iter_mut().enumerate() {
            let run = event.run as usize;
            occurrences[run] += 1;
            if run < touched && matches!(occurrences[run], 3 | 33) {
                first[run] = first[run].min(i as u64);
                event.input.seq += 1_000_000;
                edits.push(i);
            }
        }
        assert_eq!(edits.len(), 2 * touched);
        let edits: Vec<_> = edits.into_iter().map(|i| (i as u64, &changed[i].input)).collect();
        let fold = |sum: &mut u64, at: At, d: Decision, fx: &[u64]| {
            *sum = sum.rotate_left(7) ^ at.offset ^ d as u64 ^ fx.first().copied().unwrap_or(0);
        };
        let (mut dense, mut sparse) = (Vec::new(), Vec::new());
        let mut count = 0;
        let mut checksum = 0u64;
        for trial in 0..36 {
            let (mut expected, mut actual) = (0, 0);
            let (mut cold, mut warm) = (None, None);
            for j in 0..2 {
                if (trial + j) % 2 == 0 {
                    let start = Instant::now();
                    let mut full = owner.fork();
                    full.replay(0, black_box(&changed), |at, d, fx| {
                        if at.offset >= first[at.run as usize] {
                            fold(&mut expected, at, d, fx);
                        }
                    }).unwrap();
                    if trial >= 5 { dense.push(start.elapsed()); }
                    cold = Some(full);
                } else {
                    let start = Instant::now();
                    let updated = index.edits(black_box(&edits), |at, d, fx| {
                        fold(&mut actual, at, d, fx);
                    }).unwrap();
                    if trial >= 5 { sparse.push(start.elapsed()); }
                    warm = Some(updated);
                }
            }
            let full = cold.unwrap();
            let updated = warm.unwrap();
            assert_eq!(actual, expected);
            assert_eq!(updated.len(), touched);
            count = updated.iter().map(|s| s.replayed).sum::<usize>();
            for s in updated {
                checksum = checksum.wrapping_add(s.state.digest(s.run as usize));
                assert_eq!(Some(&s.state), full.state(s.run));
            }
            for run in touched as u32..RUNS as u32 {
                assert_eq!(baseline.state(run), full.state(run));
            }
        }
        dense.sort_unstable();
        sparse.sort_unstable();
        println!("touched={touched} replayed={count} full_us={:.2} indexed_us={:.2} check={checksum:016x}",
                 dense[15].as_secs_f64() * 1e6, sparse[15].as_secs_f64() * 1e6);
    }
}
