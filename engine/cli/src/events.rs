//! A source occurrence has one identity across retries, independent of
//! arrival time and batch boundaries. Only producers interpret the data.
use crate::Result;
use itl_adapters::git;
use itl_engine::sha256;
use itl_local::{Store, APPLICATION, PAYLOAD_LIMIT};
use itl_standard::{Fact, Id, Oid, Record, Source};
use serde::{Deserialize, Serialize, ser::{SerializeSeq, Serializer}};
use serde_json::{json, Map, Value};
use std::{collections::HashMap, env, io::{Read, Write}, path::Path, time::{SystemTime, UNIX_EPOCH}};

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

// A pack is a JSON array of entries. Single objects written before packing
// remain valid. Index once per file, including on out-of-order retries.
fn unpack(store: &Store, pin: [u8; 32]) -> Result<HashMap<Id, Entry>> {
    let data = store.payload(pin)?;
    // Decode each entry at its own root. The pack adds a container beyond
    // the append protocol's depth limit. Older packs can already reach it.
    let entries: Vec<&serde_json::value::RawValue> = if data.starts_with(b"[") {
        serde_json::from_slice(&data)?
    } else {
        vec![serde_json::from_slice(&data)?]
    };
    let mut index = HashMap::with_capacity(entries.len());
    for raw in entries {
        let entry: Entry = serde_json::from_str(raw.get())?;
        if index.insert(entry.event.id()?, entry).is_some() {
            return Err("duplicate occurrence in application payload".into());
        }
    }
    Ok(index)
}

fn pack(store: &Store, scope: Id, rows: &mut Vec<Record>, ids: &[Id], bytes: &mut Vec<u8>) -> Result<()> {
    bytes.push(b']');
    let first = store.attachment(APPLICATION, ids[0], scope, bytes)?;
    rows.extend(ids.iter().map(|&id| Record { id, ..first.clone() }));
    bytes.clear();
    Ok(())
}

fn append(root: &Path) -> Result<()> {
    const MAX: u64 = 8 * 1024 * 1024;
    let mut bytes = Vec::new();
    std::io::stdin().take(MAX + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX { return Err("event batch exceeds 8 MiB".into()); }
    let events: Vec<Event> = serde_json::from_slice(&bytes)?;
    drop(bytes);
    if events.len() >= itl_local::MAX_RECORDS {
        return Err("at most 4095 application events per group".into());
    }
    let store = Store::writer(root)?;
    let mut rows = Vec::new();
    let scope = anchor(&store, root, &mut rows)?;
    let recorded_ms = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis().try_into()?;
    let mut pending = HashMap::new();
    let mut added = vec![];
    let mut retries = HashMap::new();
    for event in events {
        let id = event.id()?;
        if let Some(record) = store.view().record(id) {
            if let Fact::Extension { topic: APPLICATION, sha256, cause } = record.fact {
                if cause == scope {
                    retries.entry(sha256).or_insert_with(Vec::new).push((id, event));
                    continue;
                }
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
        pending.insert(id, event);
        added.push(id);
    }
    for (pin, attempts) in retries {
        let prior = unpack(&store, pin)?;
        for (id, event) in attempts {
            if prior.get(&id).is_none_or(|previous| previous.event != event) {
                return Err(format!("conflicting occurrence {id}").into());
            }
        }
    }
    let mut start = 0;
    let mut bytes = Vec::new();
    for (i, id) in added.iter().enumerate() {
        let entry = Entry { recorded_ms, event: pending.remove(id).unwrap() };
        let encoded = serde_json::to_vec(&entry)?;
        // Reserve one byte for the separator or opening bracket and one for the close.
        if encoded.len() + 2 > PAYLOAD_LIMIT {
            return Err("event and framing exceed 1 MiB".into());
        }
        if bytes.len() + encoded.len() + 2 > PAYLOAD_LIMIT {
            pack(&store, scope, &mut rows, &added[start..i], &mut bytes)?;
            start = i;
        }
        bytes.push(if bytes.is_empty() { b'[' } else { b',' });
        bytes.extend_from_slice(&encoded);
    }
    if !added.is_empty() {
        pack(&store, scope, &mut rows, &added[start..], &mut bytes)?;
        store.append(rows)?;
    }
    println!("{}", json!({"added":added}));
    Ok(())
}

#[derive(Serialize)]
struct Export {
    id: Id,
    offset: u64,
    recorded_ms: u64,
    #[serde(flatten)]
    event: Event,
}

pub fn read(store: &Store, json: bool) -> Result<()> {
    // Keep at most one decoded pack. Publish the JSON only after the
    // complete projection has been checked, including its last payload.
    let mut out = std::io::stdout().lock();
    let mut output = Vec::new();
    let mut serializer = serde_json::Serializer::new(&mut output);
    let mut entries = serializer.serialize_seq(None)?;
    let mut previous = None;
    let mut index = HashMap::new();
    for (offset, id, _, pin) in store.attachments(APPLICATION) {
        if previous != Some(pin) {
            index = unpack(store, pin)?;
            previous = Some(pin);
        }
        let entry = index.remove(&id).ok_or("application identity differs from journal")?;
        let event = entry.event;
        if json {
            entries.serialize_element(&Export { offset, id, recorded_ms: entry.recorded_ms, event })?;
        } else {
            writeln!(out, "{offset}  {id}  {}  {} v{}  {}  inputs {}",
                event.source, event.kind, event.version, event.key, json!(event.inputs))?;
        }
    }
    if json {
        entries.end()?;
        output.push(b'\n');
        out.write_all(&output)?;
    }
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

