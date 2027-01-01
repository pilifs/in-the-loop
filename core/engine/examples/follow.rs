//! Follow successive pinned cuts of one in-memory lease journal. The clocks
//! include decoding, verification and retaining the resulting history.
//! Generation, group commit, comparisons and destruction are outside them.
mod workload;

use itl_engine::journal::{history, simulation::Simulation, History, Identity};
use itl_engine::Event;
use std::io;
use std::time::{Duration, Instant};
use workload::{generate, Scheduler};

const ID: Identity = Identity { stream: "follow", revision: "lease/v1", slots: 65_536 };
const PREFIX: usize = 96 * 1024;
const UPDATES: usize = 11;
const WIDTH: usize = 64;
const ACTIVE: u32 = 16;

fn timed<T>(read: impl FnOnce() -> io::Result<T>) -> io::Result<(T, Duration)> {
    let start = Instant::now();
    let value = read()?;
    Ok((value, start.elapsed()))
}

fn check(a: &History<Scheduler>, b: &History<Scheduler>) -> u64 {
    assert_eq!(a.head(), b.head());
    assert_eq!(a.owner().next_offset(), b.owner().next_offset());
    assert_eq!(a.groups().len(), b.groups().len());
    for ((left, x), (right, y)) in a.groups().zip(b.groups()) {
        assert!(left == right);
        assert_eq!(x.head(), y.head());
        assert_eq!(x.receipts().len(), y.receipts().len());
        for (p, q) in x.receipts().iter().zip(y.receipts()) {
            assert_eq!(p.at, q.at);
            assert!(p.decision == q.decision && p.effects == q.effects);
        }
        assert!(x.requests().eq(y.requests()));
    }
    let mut digest = 0u64;
    for slot in 0..ID.slots {
        let state = a.owner().state(slot).unwrap();
        assert_eq!(Some(state), b.owner().state(slot));
        digest = digest.wrapping_add(state.digest(slot as usize));
    }
    digest
}

fn main() -> io::Result<()> {
    let mut log = Simulation::new(ID, Scheduler)?;
    for first in (0..PREFIX).step_by(1024) {
        let events: Vec<_> = (first..first + 1024).map(|i| {
            let input = generate(i as u64 + 1, ID.slots as usize, 0);
            Event { run: input.run, input }
        }).collect();
        log = log.submit(&events, None)?.0;
    }
    let (mut view, initial) = timed(|| history(log.bytes(), ID, Scheduler, log.head()))?;
    let prefix_bytes = log.bytes().len();
    let mut incremental = Vec::new();
    let mut full = Vec::new();
    let mut state = 0;
    for update in 0..UPDATES {
        let start = log.bytes().len();
        assert_eq!(view.head(), log.head());
        // Two groups revisit the same slots. Rotate the active set at each cut.
        for _ in 0..2 {
            let events: Vec<_> = (0..WIDTH).map(|i| {
                let mut input = generate(log.head().next + i as u64 + 1, ID.slots as usize, 0);
                input.run = (update as u32 * 4096 + i as u32 % ACTIVE) % ID.slots;
                Event { run: input.run, input }
            }).collect();
            log = log.submit(&events, None)?.0;
        }
        let mut follow = || timed(|| view.extend(&log.bytes()[start..], log.head())).map(|(_, time)| time);
        let scan = || timed(|| history(log.bytes(), ID, Scheduler, log.head()));
        let (delta, (reference, total)) = if update % 2 == 0 {
            (follow()?, scan()?)
        } else {
            let baseline = scan()?;
            (follow()?, baseline)
        };
        incremental.push(delta);
        full.push(total);
        assert_eq!(view.head(), log.head());
        state = check(&view, &reference);
    }
    incremental.sort_unstable();
    full.sort_unstable();
    println!(
        "prefix={PREFIX} slots={} prefix_bytes={prefix_bytes} initial_ms={:.3} updates={UPDATES} \
         events_per_update={} active={ACTIVE} suffix_bytes={} final={} state={state:016x} \
         median_follow_us={:.3} median_full_ms={:.3}",
        ID.slots, initial.as_secs_f64() * 1e3, 2 * WIDTH, log.bytes().len() - prefix_bytes,
        view.head().next, incremental[UPDATES / 2].as_secs_f64() * 1e6, full[UPDATES / 2].as_secs_f64() * 1e3,
    );
    Ok(())
}
