//! Compare peak memory in separate processes. Write one new synthetic
//! journal, retain its final pin, then compare stdout from all readers.
use itl_engine::journal::{
    history, segments, Conditional, EffectId, Feed, Head, Identity, Journal, Link, Local,
    Recovered, Recovery, Replica, SnapshotPin,
};
use itl_engine::timeout::{Input, SampleRequest, StepProgress};
use itl_engine::{Event, Owner};
use std::fs::File;
use std::io::{self, Seek, SeekFrom};
use std::time::Instant;

const ID: Identity = Identity { stream: "pending-samples", revision: "clock/v1", slots: 512 };
const ROUNDS: u32 = 200;

fn show(run: u32, key: EffectId, request: &SampleRequest) {
    assert_eq!(key.offset, request.requested_at);
    println!("{run} {} {} {} {}", key.batch, key.offset, key.ordinal, request.elapsed);
}

fn display<W: AsRef<Owner<StepProgress>>>(view: &Recovered<StepProgress, W>) {
    for run in view.slots() {
        for (key, request) in view.requests(run) {
            assert_eq!(view.owner().state(run).unwrap().pending, Some(key.offset));
            show(run, key, request);
        }
    }
    assert_eq!(view.slots().len(), 256);
}

fn group(events: &mut Vec<Event<Input>>, first: u64, round: u32) {
    events.clear();
    for run in 0..ID.slots {
        let requested_at = first + events.len() as u64;
        events.push(Event { run, input: Input::Poll(f64::from(round) + 2.0) });
        // Leave one in four requests pending in the last two groups.
        // A repeated poll while awaiting a sample is refused.
        if round + 2 < ROUNDS || run % 4 != round % 2 {
            let input = Input::Sample { requested_at, cpu: None, bytes: 0 };
            events.push(Event { run, input });
        }
    }
}

// The store keeps each group as a separate record. Restart both with
// and without the penultimate checkpoint, which includes pending samples.
fn stream(rule: StepProgress) -> io::Result<()> {
    let mut writer = Conditional::new(ID, rule)?;
    let mut records = Vec::new();
    let mut events = Vec::new();
    let mut append = |writer: &mut Recovered<_, Journal<_, Conditional<_>>>, round| -> io::Result<()> {
        let first = writer.head().next;
        group(&mut events, first, round);
        writer.stage(first, &events)?;
        let (head, frame) = writer.proposal().unwrap();
        records.push(frame.to_vec());
        writer.confirm(&head.clone())?;
        Ok(())
    };
    for round in 0..ROUNDS - 1 {
        append(&mut writer, round)?;
    }
    let mut snapshot = Vec::new();
    let pin = writer.snapshot(&mut snapshot)?;
    let base = writer.head().clone();
    append(&mut writer, ROUNDS - 1)?;
    let end = writer.head();
    let expected = writer.snapshot(io::sink())?;
    println!("{} events, {} frames, {} bytes, {} outstanding slots",
             end.next, records.len(), writer.committed_bytes(), writer.slots().len());
    println!("{} snapshot bytes, {} tail bytes, {} tail events",
             snapshot.len(), records.last().unwrap().len(), end.next - base.next);
    for checkpoint in [false, true] {
        let start = Instant::now();
        let (mut recovery, from) = if checkpoint {
            let cut = Recovery::from_snapshot(ID, rule, io::Cursor::new(&snapshot), &pin, &base)?;
            (cut, records.len() - 1)
        } else {
            (Recovery::new(ID, rule)?, 0)
        };
        for frame in &records[from..] {
            recovery = recovery.push(frame)?;
        }
        let recovered = recovery.finish(end)?;
        let elapsed = start.elapsed();
        assert_eq!(recovered.committed_bytes(), writer.committed_bytes());
        assert_eq!(recovered.snapshot(io::sink())?, expected);
        for slot in 0..ID.slots {
            assert!(recovered.requests(slot).eq(writer.requests(slot)));
        }
        println!("{} frames in {:.3} ms", records.len() - from, elapsed.as_secs_f64() * 1e3);
    }
    Ok(())
}

// An external store commits one record at a time. Construct the links
// before timing, then compare every decision and outstanding effect.
fn feed(rule: StepProgress) -> io::Result<()> {
    let registration = itl_engine::sha256(&serde_json::to_vec(&(ID, rule))?);
    let mut previous = registration;
    let mut rows = Vec::new();
    let mut events = Vec::new();
    for round in 0..ROUNDS {
        group(&mut events, rows.len() as u64 + 1, round);
        for &event in &events {
            let offset = rows.len() as u64 + 1;
            let digest = itl_engine::sha256(&serde_json::to_vec(&(previous, offset, event))?);
            rows.push((Link { offset, previous, digest }, event));
            previous = digest;
        }
    }
    let mut times = [Vec::new(), Vec::new()];
    for pair in 0..12 {
        let mut results = Vec::new();
        for i in [pair % 2, 1 - pair % 2] {
            let mut view = Feed::open(rule, ID.slots, registration)?;
            let mut answers = Vec::with_capacity(rows.len());
            let start = Instant::now();
            for &(link, event) in &rows {
                let decision = if i == 0 {
                    let (accepted, decision) = view.accept(link, event)?;
                    view = accepted;
                    decision
                } else {
                    // A recorded refusal also occupies its position.
                    view.stage(link, event, |_| true)?;
                    view.confirm(link)?
                };
                answers.push(decision);
            }
            if pair != 0 { times[i].push(start.elapsed()); }
            results.push((view, answers));
        }
        let (a, left) = &results[0];
        let (b, right) = &results[1];
        assert_eq!(left, right);
        assert_eq!(a.head(), b.head());
        assert_eq!(a.slots().len(), 256);
        for slot in 0..ID.slots {
            assert_eq!(a.owner().state(slot), b.owner().state(slot));
            assert!(a.requests(slot).eq(b.requests(slot)));
        }
    }
    for (name, mut samples) in ["accepted", "staged"].into_iter().zip(times) {
        samples.sort();
        let elapsed = samples[samples.len() / 2].as_secs_f64();
        println!("{name} {} records, {:.3} ms, {:.2} million/s", rows.len(), elapsed * 1e3,
                 rows.len() as f64 / elapsed / 1e6);
    }
    Ok(())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let rule = StepProgress::new(1.0, f64::INFINITY, 1.0).unwrap();
    let start = Instant::now();
    match args.as_slice() {
        [mode] if mode == "stream" => stream(rule)?,
        [mode] if mode == "feed" => feed(rule)?,
        [mode, path] | [mode, path, _] | [mode, path, _, _] if mode == "create" => {
            let mut log = Journal::create(Local::create(path)?, ID, rule)?.track_pending()?;
            let mut events = Vec::new();
            let mut boundary = None;
            for round in 0..ROUNDS {
                let first = log.head().next;
                group(&mut events, first, round);
                log = log.commit(first, &events)?.0;
                if round + 2 == ROUNDS {
                    if let Some(name) = args.get(2) {
                        let mut out = File::create_new(name)?;
                        let pin = log.snapshot(&mut out)?;
                        boundary = Some(log.committed_bytes());
                        out.sync_all()?;
                        println!("{}", serde_json::to_string(&pin)?);
                    }
                }
            }
            if let Some(tail) = args.get(3) {
                let mut source = File::open(path)?;
                let start = boundary.unwrap();
                source.seek(SeekFrom::Start(start))?;
                let mut out = File::create_new(tail)?;
                assert_eq!(io::copy(&mut source, &mut out)?, log.committed_bytes() - start);
                out.sync_all()?;
            }
            println!("{}", serde_json::to_string(log.head())?);
        }
        [mode, path] if mode == "rotate" => {
            let mut log = segments::create(path, ID, rule)?;
            let mut events = Vec::new();
            for round in 0..ROUNDS {
                let first = log.head().next;
                group(&mut events, first, round);
                log = log.commit(first, &events)?.0;
                if round + 2 == ROUNDS {
                    let now = Instant::now();
                    let stage = log.stage()?;
                    // A real controller must durably retain the candidate
                    // and predecessor pins outside the journal directory.
                    println!("{}", serde_json::to_string(stage.generation())?);
                    log = stage.activate()?;
                    eprintln!("rotation {:.2} ms", now.elapsed().as_secs_f64() * 1e3);
                }
            }
            println!("{}", serde_json::to_string(log.head())?);
        }
        [mode, path, pin, generation] if mode == "reopen" || mode == "export" => {
            let head: Head = serde_json::from_str(pin)?;
            let generation: segments::Pin = serde_json::from_str(generation)?;
            if mode == "reopen" {
                display(&segments::resume(path, ID, rule, &generation, &head)?);
            } else {
                let source = || segments::reader(path, &generation);
                // Hold the lock and check the original states before export.
                let writer = segments::resume(path, ID, rule, &generation, &head)?;
                let (owner, _) = itl_engine::journal::recover(source()?, ID, rule, Some(&head))?;
                for run in 0..ID.slots {
                    assert_eq!(owner.state(run), writer.owner().state(run));
                }
                assert_eq!(io::copy(&mut source()?, &mut io::stdout().lock())?, writer.committed_bytes());
            }
        }
        [mode, path, pin] | [mode, path, pin, _, _] if mode == "resume" => {
            let head: Head = serde_json::from_str(pin)?;
            let view = if let [file, cut] = &args[3..] {
                let cut: SnapshotPin = serde_json::from_str(cut)?;
                Journal::resume_pending_from_snapshot(path, ID, rule, File::open(file)?, &cut, &head)?
            } else {
                Journal::resume_pending(path, ID, rule, &head)?
            };
            display(&view);
        }
        [mode, path, pin, file, cut] if mode == "replica" => {
            let head: Head = serde_json::from_str(pin)?;
            let cut: SnapshotPin = serde_json::from_str(cut)?;
            let view = Replica::open(ID, rule, File::open(file)?, &cut, File::open(path)?, &head)?;
            display(&view);
        }
        [mode, path, pin] if mode == "audit" => {
            let head: Head = serde_json::from_str(pin)?;
            let full = history(File::open(path)?, ID, rule, &head)?;
            let mut rows = Vec::new();
            for (events, group) in full.groups() {
                let first = group.head().next - events.len() as u64;
                for (key, request) in group.requests() {
                    let run = events[(key.offset - first) as usize].run;
                    if full.owner().state(run).unwrap().pending == Some(key.offset) {
                        rows.push((run, key, request));
                    }
                }
            }
            assert_eq!(rows.len(), 256);
            rows.sort_unstable_by_key(|row| row.0);
            for (run, key, request) in rows {
                show(run, key, request);
            }
        }
        _ => return Err(concat!(
            "usage: pending stream | feed | create NEW_FILE [NEW_SNAPSHOT [NEW_TAIL]] | resume FILE HEAD [SNAPSHOT PIN] ",
            "| replica TAIL HEAD SNAPSHOT PIN | audit FILE HEAD | rotate NEW_DIR ",
            "| reopen DIR HEAD GENERATION | export DIR HEAD GENERATION",
        ).into()),
    }
    eprintln!("{} {:.2} ms", args[0], start.elapsed().as_secs_f64() * 1e3);
    #[cfg(target_os = "linux")]
    if let Ok(status) = std::fs::read_to_string("/proc/self/status") {
        if let Some(line) = status.lines().find(|line| line.starts_with("VmHWM:")) {
            eprintln!("{line}");
        }
    }
    Ok(())
}
