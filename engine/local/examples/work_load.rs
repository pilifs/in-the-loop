//! Fill a repository journal with EVENTS that are each claimed and settled,
//! then time an audit and a rebuild. Prints one JSON object. Use a folder in
//! memory to build quickly, and copy it to a disk to time single commands.
//! `cargo run --release --example work_load -- FOLDER/ID EVENTS`
use itl_local::work::Shared;
use serde_json::json;
use std::{error::Error, path::PathBuf, time::Instant};

fn main() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args().skip(1);
    let (dir, events) = (PathBuf::from(args.next().ok_or("missing folder")?), args.next().ok_or("missing count")?.parse::<u64>()?);
    let shared = Shared::create(&dir)?;
    // About the median size of the factory's events.
    let text = "x".repeat(600);
    let start = Instant::now();
    let mut session = shared.session()?;
    let mut slowest = 0;
    let mut apply = |id: String, changes: serde_json::Value| {
        let at = Instant::now();
        let request = serde_json::from_value(json!({"id": id, "changes": [changes]})).unwrap();
        let done = session.apply(&request, 1).map_err(|e| format!("{e:?}"))?;
        slowest = slowest.max(at.elapsed().as_millis());
        done.warning.map_or(Ok(()), Err)
    };
    let name = |i: u64| itl_engine::journal::sha256_hex(&i.to_le_bytes());
    for i in 0..events {
        let (event, consumer) = (name(i), format!("consumer-{}", i % 18));
        apply(format!("record-{event}"), json!({"record": {"id": event, "kind": format!("Kind{}", i % 30), "item": format!("item/{}", i % 5000),
            "latest": true, "keys": {"run": format!("run-{}", i % 400)}, "consumers": [consumer], "data": {"text": text}}}))?;
        // Leave a little work open, as a busy factory does.
        if i % 500 == 7 { continue; }
        apply(format!("claim-{event}"), json!({"claim": {"consumer": consumer, "seconds": 300, "event": event}}))?;
        apply(format!("settle-{event}"), json!({"settle": {"consumer": consumer, "event": event, "claim": format!("claim-{event}"), "outcome": "done", "detail": {"ok": true}}}))?;
    }
    let built = start.elapsed();
    drop(session);
    let start = Instant::now();
    let audited = shared.audit()?;
    let audit = start.elapsed();
    let start = Instant::now();
    shared.rebuild()?;
    println!("{}", json!({"events": events, "entries": audited.entries, "segments": audited.segments, "rows": audited.rows,
        "buildSeconds": built.as_secs_f64(), "slowestRequestMs": slowest, "auditSeconds": audit.as_secs_f64(), "rebuildSeconds": start.elapsed().as_secs_f64()}));
    Ok(())
}
