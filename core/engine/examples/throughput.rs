//! Predecoded replay of the synthetic lease and retry workload from
//! durable-workflow-throughput.md. No journal writes or external dispatch.
mod workload;

use itl_engine::{Event, Owner};
use workload::{generate, mix, Decision, Run, Scheduler, Tick};
use std::mem::size_of;
use std::time::{Duration, Instant};

// Split columns avoid padding each observed outcome to 16 bytes.
#[derive(PartialEq)]
struct Trace {
    decisions: Vec<Decision>,
    intents: Vec<u64>,
}

impl Trace {
    fn new(events: usize) -> Self {
        Self {
            decisions: Vec::with_capacity(events),
            intents: Vec::with_capacity(events),
        }
    }
}

struct Partition {
    stream: Vec<Event<Tick>>,
    expected: Trace,
    observed: Trace,
    owner: Owner<Scheduler>,
}

impl Partition {
    fn replay(&mut self) {
        self.owner
            .replay(0, &self.stream, |_, decision, effects| {
                self.observed.decisions.push(decision);
                assert_eq!(effects.len(), usize::from(decision != Decision::Idle));
                self.observed.intents.extend_from_slice(effects);
            })
            .unwrap();
    }
}

fn trial(parts: &mut [Partition], reference: &[Run]) -> Duration {
    let owners = parts.len();
    for (id, part) in parts.iter_mut().enumerate() {
        part.owner = Owner::new(Scheduler, (reference.len() - id).div_ceil(owners));
        part.observed.decisions.clear();
        part.observed.intents.clear();
    }
    let start = Instant::now();
    if let [part] = parts {
        part.replay();
    } else {
        std::thread::scope(|scope| {
            for part in &mut *parts {
                scope.spawn(|| part.replay());
            }
        });
    }
    let elapsed = start.elapsed();
    for (id, part) in parts.iter().enumerate() {
        assert!(
            part.observed == part.expected,
            "owner {id} emitted different outcomes"
        );
    }
    for (id, run) in reference.iter().enumerate() {
        assert_eq!(
            parts[id % owners].owner.state((id / owners) as u32),
            Some(run),
            "run {id}"
        );
    }
    elapsed
}

fn main() -> Result<(), &'static str> {
    const USAGE: &str =
        "usage: throughput [events>0 [runs>0 [hot-percent=0..100 [owners=1..runs [trials>0]]]]]";
    let mut args = [1_000_000usize, 262_144, 0, 1, 5];
    for (index, arg) in std::env::args().skip(1).enumerate() {
        *args.get_mut(index).ok_or(USAGE)? = arg.parse().map_err(|_| USAGE)?;
    }
    let [events, runs, hot, owners, trials] = args;
    if events == 0
        || runs > u32::MAX as usize
        || hot > 100
        || owners == 0
        || owners > runs
        || trials == 0
    {
        return Err(USAGE);
    }

    // Count first so even a heavily skewed workload needs only one input copy.
    let inputs = || (1..=events as u64).map(|seq| generate(seq, runs, hot));
    let mut depth = vec![0usize; runs];
    let mut counts = vec![0usize; owners];
    for tick in inputs() {
        depth[tick.run as usize] += 1;
        counts[tick.run as usize % owners] += 1;
    }
    let longest = depth.into_iter().max().unwrap();
    let busiest = *counts.iter().max().unwrap();
    let mut parts: Vec<_> = counts
        .into_iter()
        .map(|n| Partition {
            stream: Vec::with_capacity(n),
            expected: Trace::new(n),
            observed: Trace::new(n),
            owner: Owner::new(Scheduler, 0),
        })
        .collect();

    // Untimed scalar oracle in global order, independent of Owner and replay.
    let mut reference = vec![Run::default(); runs];
    let mut outputs = 0;
    for input in inputs() {
        let id = input.run as usize;
        let run = &mut reference[id];
        let decision = run.step(&input);
        let part = &mut parts[id % owners];
        part.expected.decisions.push(decision);
        if decision != Decision::Idle {
            part.expected.intents.push(run.intent);
            outputs = mix(outputs ^ run.intent);
        }
        outputs = mix(outputs ^ input.seq ^ ((decision as u64) << 62));
        part.stream.push(Event {
            run: (id / owners) as u32,
            input,
        });
    }
    let intents: usize = parts.iter().map(|p| p.expected.intents.len()).sum();
    let state = reference
        .iter()
        .enumerate()
        .fold(0u64, |h, (id, run)| h.wrapping_add(run.digest(id)));
    // An independent Python translation of the original workload pins the port.
    match (events, runs, hot) {
        (10_000, 256, 0) => assert_eq!(state, 0x52b6_dcc6_2c73_7c1b),
        (10_000, 256, 50) => assert_eq!(state, 0xefae_0e38_f5b5_cad6),
        (100_000, 4096, 0) => assert_eq!(state, 0x112d_14d6_9f31_eea0),
        (100_000, 4096, 50) => assert_eq!(state, 0xce2f_2602_4095_a9ce),
        (100_000, 1, 0) => assert_eq!(state, 0xbc01_6b31_4797_a923),
        (1_000_000, 262_144, 0) => {
            assert_eq!(state, 0xfbdc_234f_2393_ad69);
            assert_eq!(outputs, 0xec6c_94cd_42e6_397b);
        }
        _ => {}
    }

    trial(&mut parts, &reference); // Warm up and fault in the output buffers.
    let mut samples: Vec<_> = (0..trials)
        .map(|_| trial(&mut parts, &reference).as_secs_f64())
        .collect();
    samples.sort_by(f64::total_cmp);
    let median = (samples[(trials - 1) / 2] + samples[trials / 2]) / 2.0;
    println!(
        "replay events={events} runs={runs} hot_pct={hot} owners={owners} trials={trials} intents={intents} \
         longest_chain={longest} busiest_events={busiest} event_bytes={} run_bytes={} \
         median_ms={:.3} ns/event={:.2} Mevents/s={:.2} state={state:016x} outputs={outputs:016x}",
        size_of::<Event<Tick>>(),
        size_of::<Run>(),
        median * 1e3,
        median * 1e9 / events as f64,
        events as f64 / median / 1e6
    );
    Ok(())
}
