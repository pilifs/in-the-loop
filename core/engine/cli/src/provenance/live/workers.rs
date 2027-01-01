//! Match only actual action receipts under the report's journal boundaries.
use super::{cache, discover, links, sha256_hex, Gather, Location, Lookup, Path, Pins, Result, Value, RULES, SCHEMA};
use crate::events::worker::{self, Pending};
use serde_json::json;
use std::collections::BTreeMap;

pub(super) fn complete(root: &Path, pins: &Pins, row: &mut Value, tools: bool) -> Result<()> {
    let p: Pending = serde_json::from_value(row["receipt"]["caller"].clone())?;
    let tip = pins.sources.get(&p.journal).and_then(Option::as_ref).ok_or("unregistered worker")?;
    let store = Lookup::registered(root, &p.journal)?.ok_or("no worker recording")?;
    if store.revision(&tip.sha256)?.as_ref() != Some(tip) || p.offset > tip.next
        || store.revision(&p.head)?.is_none_or(|h| h.next != p.offset) { return Err("unverified launch".into()); }
    let at = row["offset"].as_u64().unwrap_or(p.offset);
    let caller = worker::resolve(&store, &p.journal, tip, p.launch, p.call, at)?;
    if caller["session"] != json!(p.session) || caller["client"] != p.client || caller["attempt"] != json!(p.attempt) {
        return Err("unverified attempt".into());
    }
    row["extent"] = "committing-call".into();
    row["turns"] = json!([caller["turn"]]);
    if tools {
        row["tools"] = json!([{"id":caller["call"], "launch":p.launch, "turn":caller["turn"],
            "offset":caller["offset"], "finish":caller["finish"], "status":caller["status"], "exit":caller["exit"]}]);
    }
    row["receipt"]["caller"] = caller;
    Ok(())
}

pub(super) fn job(at: &Location, name: &str) -> Result<Value> {
    let root = &at.root;
    let mut found = Gather::default();
    let streams = if at.internal_owner.is_some() { vec![] } else {
        discover(root).unwrap_or_else(|_| {
            found.behind("registry", "", "discovery-incomplete");
            cache::sources(root).unwrap_or_default()
        })
    };
    let dir = cache::directory(root, true)?;
    let mut pins = Pins { repository:cache::repository(root)?, rules:RULES, registry:sha256_hex(&serde_json::to_vec(&streams)?),
        record:None, descriptor:None, control:None, shared:None, sources:BTreeMap::new() };
    let mut submissions = vec![];
    for stream in &streams {
        let store = match Lookup::registered(root, stream) {
            Ok(Some(store)) => store,
            Ok(None) => { pins.sources.insert(stream.clone(), None); continue; }
            Err(_) => { found.behind("journal", stream, "unavailable"); continue; }
        };
        pins.sources.insert(stream.clone(), store.head().cloned());
        let Some(head) = store.head() else { continue; };
        let Ok(rows) = links::submissions(&dir, &store, stream, name) else {
            found.behind("submission", stream, "unverified-suffix");
            continue;
        };
        for job in rows {
            let Ok(caller) = worker::resolve(&store, stream, head, job.launch, job.start, job.offset) else {
                found.gap("submission", &job.submission.to_string(), "worker-link-not-on-record");
                continue;
            };
            submissions.push(json!({"journal":stream, "offset":job.offset, "attempt":job.attempt, "caller":caller,
                "submission":job.submission, "resolution":job.resolution, "action":job.disposition}));
        }
    }
    let gaps: Vec<_> = found.gaps.into_iter().map(|(scope,id,reason)| json!({"scope":scope,"id":id,"reason":reason})).collect();
    Ok(json!({"schema":SCHEMA, "job":name, "snapshot":pins, "submissions":submissions, "assertions":[], "tools":false,
        "gaps":gaps, "coverage":{"submitter":if submissions.is_empty() {"not on record"} else {"recorded"},
            "freshness":if found.incomplete {"incomplete"} else {"current"}}}))
}
