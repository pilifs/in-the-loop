//! Time local group commit separately from verified recovery and warm fork.
//! Use a new file on the device under study. The example leaves it intact.
mod workload;

use itl_engine::journal::{
    history, history_from_snapshot, recover, recover_from_snapshot, Head, Identity, Journal, Local,
    SnapshotPin,
};
use itl_engine::Event;
use std::fs::File;
use std::io::Cursor;
use std::time::Instant;
use workload::{generate, Run, Scheduler};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args().skip(1);
    let usage = "usage: storage NEW_FILE [events [group_size [--review]]]";
    let path = args.next().ok_or(usage)?;
    let count: usize = args.next().as_deref().unwrap_or("65536").parse()?;
    let group: usize = args.next().as_deref().unwrap_or("1024").parse()?;
    let review = match args.next().as_deref() {
        None => false,
        Some("--review") => true,
        _ => return Err(usage.into()),
    };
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
    let read = Instant::now();
    let full = Journal::resume(&path, id, Scheduler, &pin)?;
    let resume = read.elapsed();
    assert_eq!(full.head(), &pin);
    drop(full);
    let read = Instant::now();
    let writer = Journal::resume_from_snapshot(
        &path, id, Scheduler, Cursor::new(&snapshot), &snapshot_pin, &pin,
    )?;
    let restart = read.elapsed();
    assert_eq!(writer.head(), &pin);
    assert_eq!(writer.committed_bytes(), std::fs::metadata(&path)?.len());

    let mut reference = vec![Run::default(); RUNS];
    for seq in 1..=count as u64 {
        let tick = generate(seq, RUNS, 0);
        reference[tick.run as usize].step(&tick);
    }
    let mut state = 0u64;
    for (i, run) in reference.iter().enumerate() {
        assert_eq!(fork.state(i as u32), Some(run));
        assert_eq!(restored.state(i as u32), Some(run));
        assert_eq!(writer.owner().state(i as u32), Some(run));
        state = state.wrapping_add(run.digest(i));
    }
    assert_eq!(fork.next_offset(), count as u64);
    times.sort_unstable();
    let p99 = times[(99 * times.len()).div_ceil(100) - 1];
    println!(
        "local events={count} runs={RUNS} group={group} syncs={} bytes={} events/s={:.0} \
         group_p99_us={} commit_ms={:.2} recover_ms={:.2} fork_us={} \
         snapshot_bytes={} snapshot_ms={:.2} tail_events={} catch_up_ms={:.2} \
         resume_ms={:.2} snapshot_resume_ms={:.2} state={state:016x}",
        times.len(),
        std::fs::metadata(&path)?.len(),
        count as f64 / elapsed.as_secs_f64(),
        p99.as_micros(),
        elapsed.as_secs_f64() * 1e3,
        recovery.as_secs_f64() * 1e3,
        fork_time.as_micros(),
        snapshot.len(),
        save.as_secs_f64() * 1e3,
        count - cut,
        catch_up.as_secs_f64() * 1e3,
        resume.as_secs_f64() * 1e3,
        restart.as_secs_f64() * 1e3,
    );
    drop(writer);
    if review {
        let offset = (cut + (count - cut) / 2) as u64;
        compare(&path, id, &snapshot, &snapshot_pin, &pin, offset)?;
    }
    Ok(())
}

// Include verification through EOF, prefix reconstruction and the first
// candidate decision. Check the rest of the suffix outside the timers.
fn compare(
    path: &str,
    id: Identity,
    snapshot: &[u8],
    saved: &SnapshotPin,
    head: &Head,
    offset: u64,
) -> Result<(), Box<dyn std::error::Error>> {
    let mut input = generate(offset + 1, id.slots as usize, 0);
    input.seq += 1_000_000; // Change the clock on one occurrence.
    let edit = [Event { run: input.run, input }];
    let mut original = Vec::new();
    let mut restored = Vec::new();
    let start = Instant::now();
    let full = history(File::open(path)?, id, Scheduler, head)?;
    let parent = full.prefix(offset)?;
    let mut cold = parent.branch();
    cold.replay(offset, &edit, |at, d, e| original.push((at, d, e.to_vec())))?;
    let cold_time = start.elapsed();

    let start = Instant::now();
    let tail = history_from_snapshot(File::open(path)?, id, Scheduler, Cursor::new(snapshot), saved, head)?;
    let prefix = tail.prefix(offset)?;
    let mut warm = prefix.branch();
    warm.replay(offset, &edit, |at, d, e| restored.push((at, d, e.to_vec())))?;
    let warm_time = start.elapsed();

    assert!(full.groups().flat_map(|(_, group)| group.requests())
        .filter(|(key, _)| key.offset >= tail.first_offset())
        .eq(tail.groups().flat_map(|(_, group)| group.requests())));
    let mut remaining = tail.suffix(offset)?;
    for (a, receipt, batch) in full.suffix(offset)? {
        let (b, row, enclosing) = remaining.next().unwrap();
        assert!(a == b && receipt.at == row.at && batch == enclosing);
        assert!(receipt.decision == row.decision && receipt.effects == row.effects);
        if row.at.offset > offset {
            cold.replay(receipt.at.offset, std::slice::from_ref(a),
                        |at, d, e| original.push((at, d, e.to_vec())))?;
            warm.replay(row.at.offset, std::slice::from_ref(b),
                        |at, d, e| restored.push((at, d, e.to_vec())))?;
        }
    }
    assert!(remaining.next().is_none() && original == restored);
    assert_eq!(warm.next_offset(), head.next);
    assert_ne!(warm.state(edit[0].run), full.owner().state(edit[0].run));
    for run in 0..id.slots {
        assert_eq!(cold.state(run), warm.state(run));
        assert_eq!(full.owner().state(run), tail.owner().state(run));
    }
    println!(
        "review offset={offset} retained={} checked_suffix={} full_ms={:.2} snapshot_ms={:.2}",
        head.next - tail.first_offset(), original.len(),
        cold_time.as_secs_f64() * 1e3, warm_time.as_secs_f64() * 1e3,
    );
    let start = Instant::now();
    let index = full.index();
    let built = start.elapsed();
    let attempts = head.next.min(128);
    let mut replayed = 0;
    let mut indexed_time = std::time::Duration::ZERO;
    let mut replay_time = std::time::Duration::ZERO;
    for n in 0..attempts {
        let offset = n * head.next / attempts;
        let mut input = generate(offset + 1, id.slots as usize, 0);
        input.seq += 1_000_000;
        let mut proposed = Vec::new();
        let start = Instant::now();
        let edited = index.edit(offset, &input, |at, d, e| proposed.push((at, d, e.to_vec()))).unwrap();
        indexed_time += start.elapsed();
        replayed += edited.replayed;

        // Replay every input, including all other slots. Collect the same
        // observations and compare the entire final state outside the timer.
        let mut expected = Vec::new();
        let start = Instant::now();
        let mut replay = full.prefix(offset)?;
        let change = Event { run: input.run, input };
        let mut observe = |at: itl_engine::At, decision, effects: &[u64]| {
            if at.run == change.run {
                expected.push((at, decision, effects.to_vec()));
            }
        };
        replay.replay(offset, std::slice::from_ref(&change), &mut observe)?;
        for (events, group) in full.groups() {
            let first = group.head().next - events.len() as u64;
            let skip = replay.next_offset().saturating_sub(first);
            if skip < events.len() as u64 {
                replay.replay(replay.next_offset(), &events[skip as usize..], &mut observe)?;
            }
        }
        replay_time += start.elapsed();
        assert!(proposed == expected);
        assert_eq!(edited.run, change.run);
        for run in 0..id.slots {
            let state = if run == edited.run { &edited.state } else { full.owner().state(run).unwrap() };
            assert_eq!(Some(state), replay.state(run));
        }
    }
    println!(
        "edits={attempts} build_ms={:.3} indexed_events={replayed} indexed_ms={:.3} full_events={} full_ms={:.3}",
        built.as_secs_f64() * 1e3, indexed_time.as_secs_f64() * 1e3,
        attempts * head.next, replay_time.as_secs_f64() * 1e3,
    );
    Ok(())
}
