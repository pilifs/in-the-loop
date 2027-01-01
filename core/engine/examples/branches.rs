//! Warm edit on the lease workload. The clocks include allocation, offset
//! checks, transitions and output capture. Input generation, oracle work,
//! comparison of every slot, destruction and all I/O are outside the clocks.
//! Short times include clock overhead. Pin the process to one core.
mod workload;

use itl_engine::{At, Event, Owner};
use std::hint::black_box;
use std::mem::size_of;
use std::time::Instant;
use workload::{generate, Decision, Run, Scheduler, Tick};

const RUNS: usize = 262_144;
const PREFIX: u64 = 1_000_000;
const EDITS: usize = 256;
const TRIALS: usize = 31;

type Observation = (At, Decision, Option<u64>);
type Times = [u128; 4];

fn check<'a>(expected: &[Run], state: impl Fn(u32) -> Option<&'a Run>) {
    for (id, run) in expected.iter().enumerate() {
        assert_eq!(state(id as u32), Some(run), "slot {id}");
    }
}

// Use the same two replay calls and observer for both implementations.
// The first-response and full-response timings each start before the fork.
fn measure(start: Instant, events: &[Event<Tick>], mut replay: impl FnMut(u64, &[Event<Tick>])) -> Times {
    let ready = Instant::now();
    replay(PREFIX, &events[..1]);
    let first = Instant::now();
    replay(PREFIX + 1, &events[1..]);
    let end = Instant::now();
    [
        (ready - start).as_nanos(),
        (first - start).as_nanos(),
        (end - first).as_nanos(),
        (end - start).as_nanos(),
    ]
}

fn trial(
    parent: &Owner<Scheduler>,
    events: &[Event<Tick>],
    expected: &[Run],
    outputs: &[Observation],
    touched: usize,
    sparse: bool,
) -> Times {
    let mut observed = Vec::with_capacity(events.len());
    let mut collect = |at: At, decision: Decision, effects: &[u64]| {
        assert!(effects.len() <= 1);
        observed.push((at, decision, effects.first().copied()));
    };
    let start = Instant::now();
    let times = if sparse {
        let mut branch = black_box(parent.branch());
        let times = measure(start, events, |first, rows| {
            branch.replay(first, rows, &mut collect).unwrap();
        });
        assert_eq!(branch.touched(), touched);
        assert_eq!(branch.next_offset(), PREFIX + events.len() as u64);
        check(expected, |id| branch.state(id));
        times
    } else {
        let mut fork = black_box(parent.fork());
        let times = measure(start, events, |first, rows| {
            fork.replay(first, rows, &mut collect).unwrap();
        });
        assert_eq!(fork.next_offset(), PREFIX + events.len() as u64);
        check(expected, |id| fork.state(id));
        times
    };
    assert!(observed == outputs, "different offsets, decisions or effects");
    times
}

fn compare(parent: &Owner<Scheduler>, reference: &[Run], repeated: bool) {
    // Redirect the next tick to the first slot with a different actionable
    // decision. Both layouts start with exactly the same consequential edit.
    let mut edit = generate(PREFIX + 1, RUNS, 0);
    let original = reference[edit.run as usize].clone().step(&edit);
    let target = (0..RUNS as u32)
        .find(|&run| {
            edit.run = run;
            let decision = reference[run as usize].clone().step(&edit);
            decision != original && decision != Decision::Idle
        })
        .unwrap();
    let mut events = vec![Event { run: target, input: edit }];
    for i in 1..EDITS {
        // Leave logical time for backoff even when one slot gets every tick.
        let mut input = generate(PREFIX + 1 + 8192 * i as u64, RUNS, 0);
        if repeated {
            input.run = target;
        }
        events.push(Event { run: input.run, input });
    }

    // Scalar oracle, independent of both owner implementations.
    let mut expected = reference.to_vec();
    let mut outputs = Vec::new();
    let mut slots = std::collections::BTreeSet::new();
    for (i, event) in events.iter().enumerate() {
        slots.insert(event.run);
        let run = &mut expected[event.run as usize];
        let decision = run.step(&event.input);
        let at = At { run: event.run, offset: PREFIX + i as u64 };
        outputs.push((at, decision, (decision != Decision::Idle).then_some(run.intent)));
    }
    assert!(outputs[0].1 != original);
    let touched = slots.len();
    assert_eq!(touched == 1, repeated);
    let intents = outputs.iter().filter(|row| row.2.is_some()).count();
    let state = fingerprint(&expected);
    let mut samples = [Vec::new(), Vec::new()];
    for pair in 0..=TRIALS {
        // Discard the first pair for warm-up, then alternate which runs first.
        for i in [pair % 2, 1 - pair % 2] {
            let times = trial(parent, &events, &expected, &outputs, touched, i == 1);
            assert_eq!(parent.next_offset(), PREFIX);
            check(reference, |id| parent.state(id));
            if pair != 0 {
                samples[i].push(times);
            }
        }
    }

    let shape = if repeated { "repeated" } else { "scattered" };
    for (kind, rows) in ["fork", "branch"].into_iter().zip(samples) {
        let median = |column: usize| {
            let mut times: Vec<_> = rows.iter().map(|row| row[column]).collect();
            times.sort_unstable();
            times[TRIALS / 2]
        };
        println!(
            "shape={shape} kind={kind} touched={touched} intents={intents} state={state:016x} \
             median_create_ns={} median_first_ns={} median_remaining_ns={} median_total_ns={}",
            median(0), median(1), median(2), median(3)
        );
    }
}

fn fingerprint(states: &[Run]) -> u64 {
    states.iter().enumerate().fold(0u64, |h, (id, run)| h.wrapping_add(run.digest(id)))
}

fn main() {
    let mut parent = Owner::new(Scheduler, RUNS);
    let mut reference = vec![Run::default(); RUNS];
    let mut batch = Vec::with_capacity(4096);
    for seq in 1..=PREFIX {
        let input = generate(seq, RUNS, 0);
        reference[input.run as usize].step(&input);
        batch.push(Event { run: input.run, input });
        if batch.len() == 4096 || seq == PREFIX {
            parent.replay(parent.next_offset(), &batch, |_, _, _| {}).unwrap();
            batch.clear();
        }
    }
    // Same prefix as the million-event throughput example.
    assert_eq!(fingerprint(&reference), 0xfbdc_234f_2393_ad69);
    assert_eq!(parent.next_offset(), PREFIX);
    check(&reference, |id| parent.state(id));
    println!(
        "prefix={PREFIX} runs={RUNS} run_bytes={} suffix={EDITS} trials={TRIALS}",
        size_of::<Run>()
    );
    compare(&parent, &reference, true);
    compare(&parent, &reference, false);
}
