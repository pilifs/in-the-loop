//! Compare peak memory in separate processes. Write one new synthetic
//! journal, retain its final pin, then compare stdout from all four readers.
use itl_engine::journal::{history, EffectId, Head, Identity, Journal, Local, Recovered, Replica, SnapshotPin};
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

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let rule = StepProgress::new(1.0, f64::INFINITY, 1.0).unwrap();
    let start = Instant::now();
    match args.as_slice() {
        [mode, path] | [mode, path, _] | [mode, path, _, _] if mode == "create" => {
            let mut log = Journal::create(Local::create(path)?, ID, rule)?.track_pending()?;
            let mut events = Vec::new();
            let mut boundary = None;
            for round in 0..ROUNDS {
                events.clear();
                let first = log.head().next;
                for run in 0..ID.slots {
                    let requested_at = first + events.len() as u64;
                    events.push(Event { run, input: Input::Poll(f64::from(round) + 2.0) });
                    // Leave one in four requests pending in the last two groups.
                    if round + 2 < ROUNDS || run % 4 != round % 2 {
                        let input = Input::Sample { requested_at, cpu: None, bytes: 0 };
                        events.push(Event { run, input });
                    }
                }
                // A repeated poll while awaiting a sample is refused.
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
            "usage: pending create NEW_FILE [NEW_SNAPSHOT [NEW_TAIL]] | resume FILE HEAD [SNAPSHOT PIN] ",
            "| replica TAIL HEAD SNAPSHOT PIN | audit FILE HEAD",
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
