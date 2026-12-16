//! Time local group commit separately from verified recovery and warm fork.
//! Use a new file on the device under study. The example leaves it intact.
mod workload;

use itl_engine::journal::{recover, recover_from_snapshot, Identity, Journal, Local};
use itl_engine::Event;
use std::fs::File;
use std::io::Cursor;
use std::time::Instant;
use workload::{generate, Run, Scheduler};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args().skip(1);
    let usage = "usage: storage NEW_FILE [events [group_size]]";
    let path = args.next().ok_or(usage)?;
    let count: usize = args.next().as_deref().unwrap_or("65536").parse()?;
    let group: usize = args.next().as_deref().unwrap_or("1024").parse()?;
    if count == 0 || group == 0 || args.next().is_some() {
        return Err(usage.into());
    }

    const RUNS: usize = 4096;
    let id = Identity { stream: "synthetic", revision: "lease/v1", slots: RUNS as u32 };
    let mut log = Journal::create(Local::create(&path)?, id, Scheduler)?;
    let mut buffer = Vec::with_capacity(group.min(count));
    let mut times = Vec::new();
    let cut = (count.div_ceil(group) - 1) * group;
    let mut snapshot = Vec::new();
    let mut saved = None;
    let start = Instant::now();
    for first in (0..count).step_by(group) {
        if first == cut {
            let begin = Instant::now();
            let pin = log.snapshot(&mut snapshot)?;
            saved = Some((pin, begin.elapsed()));
        }
        let begin = Instant::now();
        buffer.clear();
        for seq in first..first.saturating_add(group).min(count) {
            let input = generate(seq as u64 + 1, RUNS, 0);
            buffer.push(Event { run: input.run, input });
        }
        log = log.commit(first as u64, &buffer)?.0;
        times.push(begin.elapsed());
    }
    let (snapshot_pin, save) = saved.unwrap();
    let elapsed = start.elapsed() - save;
    let pin = log.head().clone();
    drop(log);

    let read = Instant::now();
    let (owner, _) = recover(File::open(&path)?, id, Scheduler, Some(&pin))?;
    let recovery = read.elapsed();
    let begin = Instant::now();
    let fork = owner.fork();
    let fork_time = begin.elapsed();
    let read = Instant::now();
    let (restored, _) = recover_from_snapshot(
        File::open(&path)?, id, Scheduler, Cursor::new(&snapshot), &snapshot_pin, &pin,
    )?;
    let catch_up = read.elapsed();

    let mut reference = vec![Run::default(); RUNS];
    for seq in 1..=count as u64 {
        let tick = generate(seq, RUNS, 0);
        reference[tick.run as usize].step(&tick);
    }
    let mut state = 0u64;
    for (i, run) in reference.iter().enumerate() {
        assert_eq!(fork.state(i as u32), Some(run));
        assert_eq!(restored.state(i as u32), Some(run));
        state = state.wrapping_add(run.digest(i));
    }
    assert_eq!(fork.next_offset(), count as u64);
    times.sort_unstable();
    let p99 = times[(99 * times.len()).div_ceil(100) - 1];
    println!(
        "local events={count} runs={RUNS} group={group} syncs={} bytes={} events/s={:.0} \
         group_p99_us={} commit_ms={:.2} recover_ms={:.2} fork_us={} \
         snapshot_bytes={} snapshot_ms={:.2} tail_events={} catch_up_ms={:.2} state={state:016x}",
        times.len(),
        std::fs::metadata(path)?.len(),
        count as f64 / elapsed.as_secs_f64(),
        p99.as_micros(),
        elapsed.as_secs_f64() * 1e3,
        recovery.as_secs_f64() * 1e3,
        fork_time.as_micros(),
        snapshot.len(),
        save.as_secs_f64() * 1e3,
        count - cut,
        catch_up.as_secs_f64() * 1e3,
    );
    Ok(())
}
