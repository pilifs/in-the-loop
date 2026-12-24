//! Fill a repository journal with EVENTS that are each claimed and settled,
//! then time an audit and a rebuild. Prints one JSON object. Use a folder in
//! memory to build quickly, and copy it to a disk to time single commands.
//! A journal that exists is not filled again, only timed.
//! `cargo run --release --example work_load -- FOLDER/ID EVENTS`
use itl_local::work::Shared;
use itl_work::Request;
use serde_json::json;
use std::{error::Error, path::PathBuf, time::Instant};

fn main() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args().skip(1);
    let (dir, events) = (PathBuf::from(args.next().ok_or("missing folder")?), args.next().ok_or("missing count")?.parse::<u64>()?);
    let found = dir.exists();
    let shared = if found { Shared::open(dir)? } else { Shared::create(&dir)? };
    let start = Instant::now();
    let slowest = if found { 0 } else { fill(&shared, events)? };
    let built = start.elapsed();
    let start = Instant::now();
    let audited = shared.audit()?;
    let audit = start.elapsed();
    let start = Instant::now();
    shared.rebuild()?;
    println!("{}", json!({"events": events, "entries": audited.entries, "packs": audited.packs, "rows": audited.rows,
        "buildSeconds": built.as_secs_f64(), "slowestRequestMs": slowest, "auditSeconds": audit.as_secs_f64(), "rebuildSeconds": start.elapsed().as_secs_f64()}));
    Ok(())
}

/// Returns the milliseconds that the slowest request took.
fn fill(shared: &Shared, events: u64) -> Result<u128, Box<dyn Error>> {
    let mut writer = shared.writer();
    let mut slowest = 0;
    let service = json!({"kind": "service", "id": "load", "known": "process"});
    let mut apply = |id: String, changes: serde_json::Value| {
        let at = Instant::now();
        let request: Request = serde_json::from_value(json!({"id": id, "by": service, "code": "0123456789ab", "changes": changes})).unwrap();
        let done = writer.apply(&[request], || 1).map_err(|e| e.to_string())?.remove(0).map_err(|e| format!("{e:?}"))?;
        slowest = slowest.max(at.elapsed().as_millis());
        done.warning.or(writer.upkeep()).map_or(Ok(()), Err)
    };
    let name = |i: u64| itl_engine::journal::sha256_hex(&i.to_le_bytes());
    // Kinds with all sorts of facts, an outcome among them for each second one.
    apply("kinds".into(), (0..30).map(|n| json!({"declare": {"kind": format!("Kind{n}"), "version": 1, "latest": true, "keys": {"run": "run"},
        "role": if n % 2 == 0 { "input" } else { "outcome" }, "facts": {"run": "name", "line": "git", "finished": "time", "count": "number",
            "files": {"map": ["path", "digest"]}, "reasons": {"list": {"facts": {"reason": "name", "level": ["info", "action"]}}}}}})).collect())?;
    for i in 0..events {
        let (event, consumer) = (name(i), format!("consumer-{}", i % 18));
        // About the median size of the factory's events, and a third of them say no time.
        let files: serde_json::Map<_, _> = (0..4).map(|n| (format!("reviews/case-{}/page-{n}.md", i % 5000), json!(name(i + n)))).collect();
        let mut record = json!({"id": event, "kind": format!("Kind{}", i % 30), "version": 1, "item": format!("item/{}", i % 5000), "consumers": [consumer],
            "actor": service, "inputs": if i == 0 { json!([]) } else { json!([name(i - 1)]) },
            "data": {"run": format!("run-{}", i % 400), "line": &event[..40], "finished": "2026-12-23T03:33:20.125Z", "count": i, "files": files,
                "reasons": [{"reason": "passed", "level": "info"}]}});
        if i % 3 > 0 { record["occurred"] = json!("2026-12-23T03:33:20.125Z"); }
        apply(format!("record-{event}"), json!([{"record": record}]))?;
        // Leave a little work open, as a busy factory does.
        if i % 500 == 7 { continue; }
        apply(format!("claim-{event}"), json!([{"claim": {"consumer": consumer, "seconds": 300, "event": event}}]))?;
        apply(format!("settle-{event}"), json!([{"settle": {"consumer": consumer, "event": event, "claim": format!("claim-{event}"), "outcome": "done", "note": event}}]))?;
    }
    Ok(slowest)
}
