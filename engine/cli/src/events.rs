//! A source occurrence has one identity across retries, independent of
//! arrival time and batch boundaries. Only producers interpret the data.
use crate::Result;
use itl_adapters::git;
use itl_engine::sha256;
use itl_local::{Store, APPLICATION};
use itl_standard::{Fact, Id, Oid, Record, Source};
use serde::{Deserialize, Serialize};
use serde_json::{json, Map, Value};
use std::{collections::HashMap, env, io::Read, path::Path, time::{SystemTime, UNIX_EPOCH}};

#[derive(Serialize, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
struct Event {
    source: String,
    key: String,
    kind: String,
    version: u32,
    occurred: Option<String>,
    inputs: Vec<Id>,
    data: Map<String, Value>,
}

#[derive(Serialize, Deserialize)]
struct Entry {
    recorded_ms: u64,
    event: Event,
}

impl Event {
    fn id(&self) -> Result<Id> {
        if self.version == 0 || [&self.source, &self.key, &self.kind].iter()
            .any(|s| s.trim().is_empty() || s.len() > 1024 || s.contains(char::is_control)) {
            return Err("expected an event source, key, kind and positive version".into());
        }
        let hash = sha256(format!("itl-event/v1\0{}\0{}", self.source, self.key).as_bytes());
        Ok(Id(u128::from_be_bytes(hash[..16].try_into().unwrap())))
    }
}

// V1 requires a standard observation as the cause. Observe the checkout
// once as the stream anchor. Only 'inputs' conveys application causality.
fn anchor(store: &Store, root: &Path, rows: &mut Vec<Record>) -> Result<Id> {
    let id = Id(u128::from_be_bytes(*b"itl-app-scope-v1"));
    match store.view().record(id).map(|r| &r.fact) {
        Some(Fact::Observed { .. }) => (),
        Some(_) => return Err("application anchor ID in use".into()),
        None => {
            let value = git::resolve(root, "HEAD")?;
            let commit = Oid::try_from(value.id)?;
            let parents = value.parents.into_iter().map(Oid::try_from).collect::<std::result::Result<_, _>>()?;
            rows.push(Record::new(id, Source::Git, Fact::Observed { commit, parents }));
        }
    }
    Ok(id)
}

fn append(root: &Path) -> Result<()> {
    const MAX: u64 = 8 * 1024 * 1024;
    let mut bytes = Vec::new();
    std::io::stdin().take(MAX + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX { return Err("event batch exceeds 8 MiB".into()); }
    let events: Vec<Event> = serde_json::from_slice(&bytes)?;
    if events.len() >= itl_local::MAX_RECORDS {
        return Err("at most 4095 application events per group".into());
    }
    let store = Store::writer(root)?;
    let mut rows = Vec::new();
    let scope = anchor(&store, root, &mut rows)?;
    let recorded_ms = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis().try_into()?;
    let mut pending = HashMap::new();
    let mut added = vec![];
    for event in events {
        let id = event.id()?;
        if let Some(record) = store.view().record(id) {
            if let Fact::Extension { topic: APPLICATION, sha256, cause } = record.fact {
                let previous: Entry = serde_json::from_slice(&store.payload(sha256)?)?;
                if cause == scope && previous.event == event { continue; }
            }
            return Err(format!("conflicting occurrence {id}").into());
        }
        if let Some(first) = pending.get(&id) {
            if first != &event { return Err(format!("conflicting occurrence {id}").into()); }
            continue;
        }
        for input in &event.inputs {
            if !pending.contains_key(input) && store.view().record(*input).is_none() {
                return Err(format!("unknown earlier input {input}").into());
            }
        }
        let entry = Entry { recorded_ms, event };
        rows.push(store.attachment(APPLICATION, id, scope, &serde_json::to_vec(&entry)?)?);
        pending.insert(id, entry.event);
        added.push(id);
    }
    if !added.is_empty() { store.append(rows)?; }
    println!("{}", json!({"added":added}));
    Ok(())
}

pub fn read(store: &Store, json: bool) -> Result<()> {
    let mut entries = vec![];
    for (offset, id, _, pin) in store.attachments(APPLICATION) {
        let entry: Entry = serde_json::from_slice(&store.payload(pin)?)?;
        let event = entry.event;
        if event.id()? != id { return Err("application identity differs from journal".into()); }
        if json {
            let mut item = serde_json::to_value(event)?;
            item["offset"] = json!(offset);
            item["id"] = json!(id);
            item["recorded_ms"] = json!(entry.recorded_ms);
            entries.push(item);
        } else {
            println!("{offset}  {id}  {}  {} v{}  {}  inputs {}",
                event.source, event.kind, event.version, event.key, json!(event.inputs));
        }
    }
    if json { println!("{}", serde_json::to_string(&entries)?); }
    Ok(())
}

pub fn run(args: &[&str]) -> Result<()> {
    let root = || git::root(&env::current_dir()?);
    match args {
        ["append"] => append(&root()?),
        [] | ["--json"] => read(&Store::read(&root()?)?, !args.is_empty()),
        ["--offline", path] | ["--json", "--offline", path] =>
            read(&Store::offline(path.into())?, args.len() == 3),
        _ => Err("expected events [append | [--json] [--offline DIRECTORY]]".into()),
    }
}

