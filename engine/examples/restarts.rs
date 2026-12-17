//! One unsettled request per account survives an arbitrary prefix. Alternate
//! rejected charges and exact settlements after each in-memory restart.
use itl_engine::journal::{simulation::{Checkpoint, Cut, Memory}, Identity, Journal};
use itl_engine::resources::ledger::{Decision, Input::*, Invalid, Ledger};
use itl_engine::Event;
use std::{io, time::Instant};

fn main() -> io::Result<()> {
    const SLOTS: u32 = 8;
    const TRIALS: usize = 1024;
    let id = Identity { stream: "balances", revision: "ledger/v1", slots: SLOTS };
    let mut control = Journal::create(Memory::default(), id, Ledger { limit: u64::MAX })?
        .track_pending()?;
    let issues: Vec<_> = (0..SLOTS).map(|run| Event { run, input: Reserve(1) }).collect();
    let settle = |first, charge| (0..SLOTS).map(|run| Event {
        run, input: Settle { request: first + u64::from(run), charge },
    }).collect::<Vec<_>>();
    let mut prefix = 0;
    for size in [1024, 65_536, 1_048_576] {
        for _ in 0..size / 1024 {
            let first = prefix;
            let mut events = Vec::new();
            for _ in 0..64 {
                events.extend_from_slice(&issues);
                events.extend(settle(prefix, 1));
                prefix += 2 * u64::from(SLOTS);
            }
            control = control.commit(first, &events)?.0;
        }
        let (open, _) = control.commit(prefix, &issues)?;
        let start = open.committed_bytes() as usize;
        let begin = Instant::now();
        let base = Checkpoint::capture(&open)?;
        let capture = begin.elapsed();

        let bad = settle(prefix, 2);
        let good = settle(prefix, 1);
        let (next, _) = open.commit(base.head().next, &bad)?;
        let offset = next.head().next;
        control = next.commit(offset, &good)?.0;
        let mut reference = Vec::new();
        let pin = control.snapshot(&mut reference)?;
        let mut times = Vec::new();
        for _ in 0..6 {
            let begin = Instant::now();
            for trial in 0..TRIALS {
                let fault = |bit| if trial & bit == 0 { Cut::Before } else { Cut::LostReply };
                let (run, rejected) = base.start()?.submit(&bad, Some(fault(1)))?;
                assert!(rejected.iter().all(|&d| d == Err(Invalid::Overdrawn)));
                let run = run.restart()?;
                for slot in 0..SLOTS {
                    let (key, effect) = run.requests(slot).next().unwrap();
                    assert_eq!((key.batch, key.offset, effect.amount),
                               (base.head().sha256.as_str(), prefix + u64::from(slot), 1));
                }
                let (run, settled) = run.submit(&good, Some(fault(2)))?;
                assert!(settled.iter().all(|&d| d == Ok(Decision::Settled)));
                assert_eq!(run.slots().len(), 0);
                assert_eq!(run.head(), control.head());
                let mut snapshot = Vec::new();
                assert_eq!(run.snapshot(&mut snapshot)?, pin);
                assert_eq!(snapshot, reference);
                assert_eq!(run.suffix().len(), control.committed_bytes() as usize - start);
            }
            times.push(begin.elapsed());
        }
        times[1..].sort_unstable();
        println!("prefix={} bytes={start} capture={capture:?} trials={TRIALS} median={:?}",
                 base.head().next, times[3]);
        prefix = control.head().next;
    }
    Ok(())
}
