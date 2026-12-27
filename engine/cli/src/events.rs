//! A source occurrence has one identity across retries, independent of
//! arrival time and batch boundaries. Only producers interpret the data.
mod agy;
mod checkpoints;
mod claude;
mod codex;
mod opencode;
mod pi;
mod usage;
pub(crate) mod git;
pub(crate) mod observations;
pub(crate) mod hooks;
pub(crate) mod origin;
mod reactions;
pub(crate) mod stream;
mod turns;
pub(crate) mod window;
pub(crate) mod worker;
pub use turns::{tool_summary, tools, ToolDetails, Turns};

use crate::{lines::{at_once, lines, Limit, LONGEST}, Result};
use itl_adapters::git as objects;
use itl_engine::{journal::{Head, History}, sha256};
use itl_local::{Asked, Known, Lookup, Store, Together, APPLICATION, PAYLOAD_LIMIT};
use itl_standard::{workflow::{Pick, Workflow}, Archive, Fact, Id, Oid, Record, Source};
use serde::{Deserialize, Serialize};
use serde::de::{self, Deserializer, MapAccess, SeqAccess, Visitor};
use serde_json::{json, value::RawValue, Map, Value};
use std::{collections::{HashMap, HashSet, VecDeque}, env, io::{Read, Write}, ops::Range, path::Path, time::{SystemTime, UNIX_EPOCH}};

#[derive(Serialize, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
struct Event {
    source: String,
    key: String,
    kind: String,
    version: u32,
    occurred: Option<String>,
    inputs: Vec<Id>,
    #[serde(deserialize_with = "object")]
    data: Map<String, Value>,
}

// A plain Value silently keeps the last of two identical keys. With the
// raw_value feature it also interprets a special key as serialized JSON.
// Decode application objects literally, on both append and replay.
struct Literal(Value);

impl<'de> Deserialize<'de> for Literal {
    fn deserialize<D: Deserializer<'de>>(d: D) -> std::result::Result<Self, D::Error> {
        struct Json;
        impl<'de> Visitor<'de> for Json {
            type Value = Value;
            fn expecting(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
                f.write_str("a JSON value")
            }
            fn visit_unit<E>(self) -> std::result::Result<Value, E> { Ok(Value::Null) }
            fn visit_bool<E>(self, v: bool) -> std::result::Result<Value, E> { Ok(v.into()) }
            fn visit_i64<E>(self, v: i64) -> std::result::Result<Value, E> { Ok(v.into()) }
            fn visit_u64<E>(self, v: u64) -> std::result::Result<Value, E> { Ok(v.into()) }
            fn visit_f64<E>(self, v: f64) -> std::result::Result<Value, E> { Ok(v.into()) }
            fn visit_str<E>(self, v: &str) -> std::result::Result<Value, E> { Ok(v.into()) }
            fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> std::result::Result<Value, A::Error> {
                let mut items = Vec::new();
                while let Some(Literal(value)) = seq.next_element()? {
                    items.push(value);
                }
                Ok(Value::Array(items))
            }
            fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> std::result::Result<Value, A::Error> {
                let mut items = Map::new();
                while let Some((name, Literal(value))) = map.next_entry()? {
                    if items.insert(name, value).is_some() {
                        return Err(de::Error::custom("duplicate event data key"));
                    }
                }
                Ok(Value::Object(items))
            }
        }
        d.deserialize_any(Json).map(Self)
    }
}

fn object<'de, D: Deserializer<'de>>(d: D) -> std::result::Result<Map<String, Value>, D::Error> {
    match Literal::deserialize(d)?.0 {
        Value::Object(fields) => Ok(fields),
        _ => Err(de::Error::custom("expected an event data object")),
    }
}

// Only definite wire-format refusals get this classification. In particular,
// a storage failure can leave a commit with an unknown outcome.
#[derive(Debug)]
pub struct InvalidPayload(String);

impl std::fmt::Display for InvalidPayload {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        write!(f, "invalid event payload: {}", self.0)
    }
}

impl std::error::Error for InvalidPayload {}

#[derive(Debug)]
pub struct LaunchUnavailable;

impl std::fmt::Display for LaunchUnavailable {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        f.write_str("launch unavailable in this journal")
    }
}

impl std::error::Error for LaunchUnavailable {}

// This batch was refused during staging, before the journal append.
#[derive(Debug)]
pub struct OccurrenceConflict(Id);

impl std::fmt::Display for OccurrenceConflict {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        write!(f, "conflicting occurrence {}", self.0)
    }
}

impl std::error::Error for OccurrenceConflict {}

#[derive(Serialize, Deserialize)]
struct Entry<E = Event> {
    recorded_ms: u64,
    /// The agent session whose command recorded this, and the start of the tool call that ran the command.
    /// itl notes it by itself. The event holds only what its producer declared.
    #[serde(skip_serializing_if = "Option::is_none")]
    session: Option<Id>,
    #[serde(skip_serializing_if = "Option::is_none")]
    call: Option<Id>,
    event: E,
}

fn valid_label(s: &str) -> bool {
    !s.trim().is_empty() && s.len() <= 1024 && !s.contains(char::is_control)
}

impl Event {
    fn valid_identity(&self) -> bool {
        self.version > 0 && valid_label(&self.source) && valid_label(&self.key) && valid_label(&self.kind)
    }

    fn id(&self) -> Result<Id> {
        if !self.valid_identity() {
            return Err("expected an event source, key, kind and positive version".into());
        }
        Ok(identity(&self.source, &self.key))
    }
}

/// Events as they go into the history: their text in the one form that it keeps, and what the history has to know.
struct Events { text: String, each: Vec<One> }

struct One { id: Id, inputs: Vec<Id>, at: Range<usize> }

impl Events {
    fn of(events: Vec<Event>) -> Result<Self> {
        let (mut text, mut each) = (vec![b'['], Vec::with_capacity(events.len()));
        for event in events {
            if !each.is_empty() { text.push(b','); }
            let (id, from) = (event.id()?, text.len());
            serde_json::to_writer(&mut text, &event)?;
            each.push(One { id, inputs: event.inputs, at: from..text.len() });
        }
        text.push(b']');
        Ok(Self { text: String::from_utf8(text)?, each })
    }

    fn text(&self, one: &One) -> &str { &self.text[one.at.clone()] }

    /// Whether two are the same event. A number can have two forms, as with -0.0 and 0.0.
    fn same(&self, a: &One, b: &One) -> Result<bool> {
        let (a, b) = (self.text(a), self.text(b));
        Ok(a == b || serde_json::from_str::<Event>(a)? == serde_json::from_str::<Event>(b)?)
    }
}

fn identity(source: &str, key: &str) -> Id {
    let hash = sha256(format!("itl-event/v1\0{source}\0{key}").as_bytes());
    Id(u128::from_be_bytes(hash[..16].try_into().unwrap()))
}

pub(crate) const APP_SCOPE: Id = Id(u128::from_be_bytes(*b"itl-app-scope-v1"));

// V1 requires a standard cause. General append and declared imports share
// this anchor. The foreground relay can bind directly to its own start.
fn anchor(store: &impl Known, root: &Path, rows: &mut Vec<Record>) -> Result<Id> {
    let id = APP_SCOPE;
    match store.record(id)?.map(|r| r.fact) {
        Some(Fact::Observed { .. }) => (),
        Some(_) => return Err("application anchor ID in use".into()),
        None => {
            let value = objects::resolve(root, "HEAD")?;
            let commit = Oid::try_from(value.id)?;
            let parents = value.parents.into_iter().map(Oid::try_from).collect::<std::result::Result<_, _>>()?;
            rows.push(Record::new(id, Source::Git, Fact::Observed { commit, parents }));
        }
    }
    Ok(id)
}

// A pack is a JSON array of entries. Single objects written before packing
// remain valid. Index once per file, including on out-of-order retries.
fn unpack(store: &impl Known, pin: [u8; 32]) -> Result<HashMap<Id, Entry>> {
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

fn pack(store: &impl Known, scope: Id, rows: &mut Vec<Record>, ids: &[Id], bytes: &mut Vec<u8>) -> Result<()> {
    bytes.push(b']');
    let record = store.stage_attachment(APPLICATION, std::mem::take(bytes))?;
    rows.extend(ids.iter().map(|&id| record(id, scope)));
    Ok(())
}

// Called only on valid JSON. serde_json can promote an overflowing integer
// to f64, making two different retries equal. Check the original tokens
// before committing. Decimal and exponent forms have floating-point semantics.
pub(super) fn check_integers(json: &[u8]) -> Result<()> {
    let mut i = 0;
    while i < json.len() {
        match json[i] {
            b'"' => {
                i += 1;
                while json[i] != b'"' {
                    if json[i] == b'\\' { i += 1; }
                    i += 1;
                }
                i += 1;
            }
            b'-' | b'0'..=b'9' => {
                let start = i;
                i += 1;
                while matches!(json.get(i), Some(b'0'..=b'9' | b'.' | b'e' | b'E' | b'+' | b'-')) {
                    i += 1;
                }
                let token = &json[start..i];
                if token.len() >= 19 && !token.iter().any(|b| matches!(b, b'.' | b'e' | b'E'))
                    && std::str::from_utf8(token)?.parse::<i64>().is_err()
                {
                    return Err("use a string for integers outside the signed 64-bit range".into());
                }
            }
            _ => i += 1,
        }
    }
    Ok(())
}

fn append(root: &Path, launch: Option<(Id, &str)>) -> Result<()> {
    let mut bytes = Vec::new();
    std::io::stdin().take(LONGEST as u64 + 1).read_to_end(&mut bytes)?;
    let batch = Batch::read(&bytes, launch, hooks::caller(root).ok())?;
    drop(bytes);
    let mut together = Together::at(root)?;
    let added = together.add(&[&batch], |batch| batch.posted(), |store, asked| answer(root, store, asked))?.remove(0).added()?;
    writeln!(std::io::stdout().lock(), "{}", json!({"added":added}))?;
    together.upkeep();
    Ok(())
}

/// Answer one batch per line until the input ends. Lines that are there at the same time are written together.
fn append_stream(root: &Path, launch: Option<(Id, &str)>) -> Result<()> {
    let mut output = std::io::stdout().lock();
    let (mut together, caller) = (Together::at(root)?, hooks::caller(root).ok());
    lines(Limit::EveryLine, || InvalidPayload("event batch exceeds 8 MiB".into()).into(), |lines| {
        let mut asked: VecDeque<_> = at_once(&lines, |line| Batch::read(line, launch, caller).map_err(Reply::from)).into();
        while !asked.is_empty() {
            // The answers keep the order of the lines, so what cannot be read is refused in its turn.
            let ready: Vec<_> = asked.iter().map_while(|line| line.as_ref().ok()).collect();
            let replies = if ready.is_empty() {
                asked.pop_front().and_then(std::result::Result::err).into_iter().collect()
            } else {
                let replies = together.add(&ready, |batch| batch.posted(), |store, asked| answer(root, store, asked))?;
                asked.drain(..replies.len());
                replies
            };
            let mut said = Vec::new();
            for reply in replies {
                match reply.added() {
                    Ok(added) => serde_json::to_writer(&mut said, &HashMap::from([("added", added)]))?,
                    Err(error) => serde_json::to_writer(&mut said, &json!({"error": error.to_string(), "status": status(error.as_ref())}))?,
                }
                said.push(b'\n');
            }
            output.write_all(&said)?;
            output.flush()?;
            together.upkeep_aside();
        }
        Ok(())
    })?;
    together.upkeep();
    Ok(())
}

/// The exit status of a refusal by `itl events append`.
pub fn status(error: &(dyn std::error::Error + 'static)) -> i32 {
    if error.is::<InvalidPayload>() { 3 } else if error.is::<LaunchUnavailable>() { 4 } else if error.is::<OccurrenceConflict>() { 5 } else { 2 }
}

fn answer(root: &Path, store: &mut Lookup, asked: Asked<&Batch>) -> Option<Reply> {
    let reply = match asked {
        Asked::Own(Batch { launch, caller, events, tool }) => record(root, store, *launch, caller.as_ref(), *tool, events),
        Asked::Other(text) => {
            // Another version of itl can ask in a way that this one does not know.
            let posted: Posted = serde_json::from_slice(text).ok().filter(|posted: &Posted| posted.version == 1)?;
            let launch = posted.launch.as_ref().map(|(id, at)| (*id, at.as_str()));
            serde_json::from_str(posted.events.get()).map_err(Into::into).and_then(Events::of)
                .and_then(|events| record(root, store, launch, posted.caller.as_ref(), posted.tool, &events))
        }
    };
    Some(reply.unwrap_or_else(Reply::from))
}

/// Events to record, and what only the `itl` that got them can know.
struct Batch<'a> { launch: Option<(Id, &'a str)>, caller: Option<hooks::Caller>, tool: Option<(Id, Id)>, events: Events }

/// The same for another `itl`.
#[derive(Serialize, Deserialize)]
struct Posted {
    version: u32,
    launch: Option<(Id, String)>,
    caller: Option<hooks::Caller>,
    #[serde(skip_serializing_if = "Option::is_none")]
    tool: Option<(Id, Id)>,
    events: Box<RawValue>,
}

impl<'a> Batch<'a> {
    /// Refuse what can be refused without the history.
    fn read(text: &[u8], launch: Option<(Id, &'a str)>, caller: Option<hooks::Caller>) -> Result<Self> {
        if text.len() > LONGEST { return Err(InvalidPayload("event batch exceeds 8 MiB".into()).into()); }
        let events: Vec<Event> = serde_json::from_slice(text).map_err(|e| InvalidPayload(e.to_string()))?;
        check_integers(text).map_err(|e| InvalidPayload(e.to_string()))?;
        if events.len() >= itl_local::MAX_RECORDS {
            return Err("at most 4095 application events per group".into());
        }
        let tool = launch.and_then(|(id, head)| {
            events.iter().any(|e| matches!(e.source.as_str(), "jobs/direct" | "jobs/batch"))
                .then(|| worker::action(id, head)).flatten()
        });
        Ok(Self { launch, caller, tool, events: Events::of(events)? })
    }

    fn posted(&self) -> Vec<u8> {
        let launch = self.launch.map(|(id, at)| (id, at.to_owned()));
        let events = RawValue::from_string(self.events.text.clone()).expect("events are JSON");
        serde_json::to_vec(&Posted { version: 1, launch, caller: self.caller, tool: self.tool, events }).expect("a request always encodes")
    }
}

/// Each refusal keeps its exit status.
#[derive(Serialize, Deserialize)]
enum Reply { Added(Vec<Id>), Payload(String), Launch, Conflict(Id), Other(String) }

impl Reply {
    fn added(self) -> Result<Vec<Id>> {
        Err(match self {
            Self::Added(ids) => return Ok(ids),
            Self::Payload(why) => InvalidPayload(why).into(),
            Self::Launch => LaunchUnavailable.into(),
            Self::Conflict(id) => OccurrenceConflict(id).into(),
            Self::Other(why) => why.into(),
        })
    }
}

impl From<Box<dyn std::error::Error>> for Reply {
    fn from(error: Box<dyn std::error::Error>) -> Self {
        if error.is::<LaunchUnavailable>() { return Self::Launch; }
        if let Some(OccurrenceConflict(id)) = error.downcast_ref() { return Self::Conflict(*id); }
        match error.downcast::<InvalidPayload>() {
            Ok(payload) => Self::Payload(payload.0),
            Err(error) => Self::Other(error.to_string()),
        }
    }
}

fn record(root: &Path, store: &mut Lookup, launch: Option<(Id, &str)>, caller: Option<&hooks::Caller>, tool: Option<(Id, Id)>, events: &Events) -> Result<Reply> {
    if let Some((id, at)) = launch {
        // An ID supplied with --once can occur in several worktrees.
        // Check its particular start under the same lock as the append.
        if store.position(id)?.is_none_or(|(_, head)| head.sha256 != at)
            || !store.record(id)?.is_some_and(|row| matches!(row.fact, Fact::Started { .. })) {
            return Err(LaunchUnavailable.into());
        }
    }
    let (added, mut rows) = records(root, store, caller, events)?;
    if let (Some((id, _)), Some((session, start))) = (launch, tool) {
        // Keep the ordinary job observation even if its optional link fails.
        if store.invocation(id).is_ok_and(|step| step.is_some_and(|s| s.session == session)) {
            let before = rows.len();
            if worker::jobs::stage(store, id, start, events, &mut rows).is_err() { rows.truncate(before); }
        }
    }
    if !rows.is_empty() { store.prepare(rows)?; }
    Ok(Reply::Added(added))
}

/// The new ones among these events, and all records that bring them.
fn records(root: &Path, store: &impl Known, caller: Option<&hooks::Caller>, events: &Events) -> Result<(Vec<Id>, Vec<Record>)> {
    // Opening the writer reconciles an interrupted group. An empty
    // request has nothing new to anchor to the current Git HEAD.
    if events.each.is_empty() { return Ok((vec![], vec![])); }
    let mut rows = Vec::new();
    let scope = anchor(store, root, &mut rows)?;
    let added = stage(store, scope, caller, events, &mut rows)?;
    if added.is_empty() { return Ok((added, vec![])); }
    // The hooks write to the worktree that the agent started in, so this one may not know the session yet.
    // After a batch that leaves no room, the next one can bring it.
    let room = rows.len() < itl_local::MAX_RECORDS;
    if let Some(caller) = caller.filter(|_| room) { rows.extend(caller.introduced(store)?); }
    Ok((added, rows))
}

// Stage complete packs under the caller's lock. A foreground observation
// joins the same atomic group as the process outcome and optional output.
fn stage(store: &impl Known, scope: Id, caller: Option<&hooks::Caller>, events: &Events, rows: &mut Vec<Record>) -> Result<Vec<Id>> {
    let recorded_ms = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis().try_into()?;
    let mut pending = HashMap::<Id, &One>::new();
    let mut new = vec![];
    let mut retries = HashMap::new();
    for event in &events.each {
        let id = event.id;
        if let Some(record) = store.record(id)? {
            if let Fact::Extension { topic: APPLICATION, sha256, cause } = record.fact {
                if cause == scope {
                    retries.entry(sha256).or_insert_with(Vec::new).push((id, event));
                    continue;
                }
            }
            return Err(OccurrenceConflict(id).into());
        }
        if let Some(first) = pending.get(&id) {
            if !events.same(first, event)? { return Err(OccurrenceConflict(id).into()); }
            continue;
        }
        for input in &event.inputs {
            if !pending.contains_key(input) && !rows.iter().any(|row| row.id == *input) && !store.knows(*input)? {
                return Err(format!("unknown earlier input {input}").into());
            }
        }
        pending.insert(id, event);
        new.push(event);
    }
    for (pin, attempts) in retries {
        let prior = unpack(store, pin)?;
        for (id, event) in attempts {
            let previous = prior.get(&id).ok_or("application identity differs from journal")?;
            if previous.event != serde_json::from_str(events.text(event))? {
                return Err(OccurrenceConflict(id).into());
            }
        }
    }
    let added: Vec<_> = new.iter().map(|event| event.id).collect();
    // An entry is the same for all of them up to the event.
    let front = |session, call| -> Result<Vec<u8>> {
        let mut entry = serde_json::to_vec(&Entry { recorded_ms, session, call, event: () })?;
        entry.truncate(entry.len() - "null}".len());
        Ok(entry)
    };
    let (noted, plain) = (front(caller.map(|c| c.session), caller.and_then(|c| c.call))?, front(None, None)?);
    let mut start = 0;
    let mut bytes = Vec::with_capacity(PAYLOAD_LIMIT.min(events.text.len() + (noted.len() + 2) * new.len()));
    for (i, event) in new.into_iter().enumerate() {
        let event = events.text(event).as_bytes();
        let size = |front: &[u8]| front.len() + event.len() + 1;
        // An event that only just fits counts more than the note beside it.
        let front = if size(&noted) + 2 > PAYLOAD_LIMIT { &plain } else { &noted };
        // Reserve one byte for the separator or opening bracket and one for the close.
        if size(front) + 2 > PAYLOAD_LIMIT {
            return Err(InvalidPayload("event and framing exceed 1 MiB".into()).into());
        }
        if bytes.len() + size(front) + 2 > PAYLOAD_LIMIT {
            pack(store, scope, rows, &added[start..i], &mut bytes)?;
            start = i;
        }
        bytes.push(if bytes.is_empty() { b'[' } else { b',' });
        for part in [front, event, b"}"] { bytes.extend_from_slice(part); }
    }
    if !added.is_empty() {
        pack(store, scope, rows, &added[start..], &mut bytes)?;
    }
    Ok(added)
}

#[derive(Serialize)]
struct Export {
    #[serde(skip_serializing_if = "Option::is_none")]
    stdout: Option<Id>,
    id: Id,
    offset: u64,
    recorded_ms: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    session: Option<Id>,
    #[serde(skip_serializing_if = "Option::is_none")]
    call: Option<Id>,
    #[serde(flatten)]
    event: Event,
}

impl Export {
    /// The call can still be queued, or belong to another checkout. A declaration under
    /// the same source and key cannot take its place.
    fn local_call(&self, store: &Store) -> Option<Id> {
        let (session, call) = (self.session?, self.call?);
        store.view().session(session)?;
        matches!(store.view().record(call)?.fact, Fact::Extension { topic: APPLICATION, cause, .. }
            if cause == session).then_some(call)
    }

    /// What leads to this event in the selected history.
    fn origins(&self, store: &Store) -> impl Iterator<Item = Id> + '_ {
        let session = self.session.filter(|&id| store.view().session(id).is_some());
        self.event.inputs.iter().copied().chain(session).chain(self.local_call(store))
    }

    /// The client whose hook reported this. Any program can append an event under the same source, but
    /// only our hook files it under the session of its launch.
    fn hook(&self, store: &Store) -> Option<&'static hooks::Client> {
        let client = hooks::client(&self.event.source)?;
        let view = store.view();
        let launch = view.invocation(*self.event.inputs.first()?)?;
        matches!(view.record(self.id)?.fact, Fact::Extension { topic: APPLICATION, cause, .. }
            if cause == launch.session).then_some(client)
    }
}

// Keep at most one decoded pack, so ask for the events of a pack one after the other. Check each identity.
fn entries(store: &impl Known) -> impl FnMut(Id, [u8; 32]) -> Result<Entry> + '_ {
    let mut previous = None;
    let mut index = HashMap::new();
    move |id, pin| {
        if previous != Some(pin) {
            index = unpack(store, pin)?;
            previous = Some(pin);
        }
        index.remove(&id).ok_or_else(|| "application identity differs from journal".into())
    }
}

fn visit(store: &impl Known, attachments: impl Iterator<Item = (u64, Id, Id, [u8; 32])>,
         mut accept: impl FnMut(Export) -> Result<()>) -> Result<()> {
    let mut read = entries(store);
    // Most events have the cause of the one before.
    let mut last = None;
    for (offset, id, cause, pin) in attachments {
        let entry = read(id, pin)?;
        let stdout = match last {
            Some((known, stdout)) if known == cause => stdout,
            _ => store.invocation(cause)?.map(|step| step.id),
        };
        last = Some((cause, stdout));
        let Entry { recorded_ms, session, call, event } = entry;
        // A host observation carries the invocation cause, but the host
        // did not read it from the invoked program's stdout.
        let stdout = stdout.filter(|_| !matches!(event.source.as_str(), "worker/checkpoint" | "worker-job"));
        accept(Export { stdout, offset, id, recorded_ms, session, call, event })?;
    }
    Ok(())
}

// A reference keeps its declared scope. Citing a session cannot
// identify one of its invocations, and a pick may have no winner.
#[derive(Serialize)]
#[serde(tag = "type", rename_all = "lowercase")]
enum Input {
    Event { id: Id },
    Invocation { id: Id, session: Id },
    Session { id: Id },
    Pick { id: Id, invocation: Option<Id>, session: Option<Id> },
    Assertion { id: Id, scope: &'static str, commit: Oid },
    Observation { id: Id },
}

// Share one pinned workflow between scope selection and printed pick
// links. The extension's cause is the first candidate, never a verdict.
#[derive(Default)]
struct Links {
    history: Option<History<Archive>>,
    picks: HashMap<Id, Option<Id>>,
    citations: crate::sessions::Citations,
}

impl Links {
    fn workflow(&mut self) -> Result<Workflow> {
        let workflow = Workflow::read(&self.history.take().ok_or("no recorded history")?)?;
        self.picks = workflow.steps.iter()
            .filter_map(|step| Some((step.invocation, step.pick.as_ref()?.winner()))).collect();
        Ok(workflow)
    }

    fn input(&mut self, store: &Store, id: Id) -> Result<Input> {
        let view = store.view();
        let record = view.record(id).ok_or("unknown event input")?;
        match record.fact {
            Fact::Extension { topic: APPLICATION, .. } => return Ok(Input::Event { id }),
            Fact::Started { session, .. } if view.invocation(id).is_some() =>
                return Ok(Input::Invocation { id, session }),
            Fact::Session { .. } if view.session(id).is_some() => return Ok(Input::Session { id }),
            _ => {}
        }
        if Pick::is_decision(record) {
            if self.history.is_some() { self.workflow()?; }
            let invocation = *self.picks.get(&id).ok_or("missing pick decision")?;
            let session = invocation.map(|winner|
                view.invocation(winner).map(|r| r.session).ok_or("missing selected invocation")
            ).transpose()?;
            return Ok(Input::Pick { id, invocation, session });
        }
        if matches!(record.fact, Fact::Linked { .. } | Fact::Extension { topic: itl_local::DETAIL, .. }) {
            if let Some((scope, commit)) = self.citations.get(store, id)? {
                return Ok(Input::Assertion { id, scope, commit: commit.clone() });
            }
        }
        Ok(Input::Observation { id })
    }

    fn write(&mut self, store: &Store, id: Id, detail: bool, suffix: &str, out: &mut Vec<u8>) -> Result<()> {
        let prefix = if detail { "  input " } else { "    " };
        let input = match self.input(store, id) {
            Err(e) if e.is::<itl_local::MissingPayload>() => Input::Observation { id },
            other => other?,
        };
        match input {
            Input::Session { .. } => writeln!(out, "{prefix}session {id}  → itl show {id}{suffix}")?,
            Input::Invocation { session, .. } =>
                writeln!(out, "{prefix}invocation {id}  session {session}  → itl show {id}{suffix}")?,
            Input::Assertion { scope, commit, .. } =>
                writeln!(out, "{prefix}{scope} assertion {id}  → itl why {commit}{suffix}")?,
            Input::Pick { invocation: Some(winner), session: Some(session), .. } =>
                writeln!(out, "{prefix}pick {id}  selected {winner}  → itl show {session}{suffix}")?,
            Input::Pick { .. } => writeln!(out, "{prefix}pick {id}  no selection")?,
            Input::Event { .. } if detail =>
                writeln!(out, "{prefix}event  → itl events inspect {id}{suffix}")?,
            Input::Observation { .. } if detail => writeln!(out, "{prefix}observation {id}")?,
            _ => {}
        }
        Ok(())
    }
}

#[derive(Default)]
pub struct References {
    pub count: usize,
    pub examples: Vec<(Id, String)>,
}

impl References {
    fn add(&mut self, row: &Export) {
        self.count += 1;
        if self.examples.len() < 3 { self.examples.push((row.id, row.event.kind.clone())); }
    }
}

#[derive(Default)]
pub struct Activity {
    pub references: HashMap<Id, References>,
    /// What the commands of an agent's session recorded, unless it is listed for something it cites.
    pub recorded: References,
    pub turns: turns::Turns,
    pub reactions: reactions::Reactions,
}

// Picks can only select prior invocations. Keep the decision itself as
// a distinct input and never infer a winner from the first candidate.
fn session_inputs(mut inputs: HashSet<Id>, workflow: &Workflow) -> HashSet<Id> {
    for step in &workflow.steps {
        if step.session.is_some_and(|session| inputs.contains(&session))
            || step.pick.as_ref().and_then(Pick::winner).is_some_and(|id| inputs.contains(&id)) {
            inputs.insert(step.invocation);
        }
    }
    inputs
}

fn commit_inputs(store: &Store, links: &mut Links, commit: &Oid) -> Result<HashSet<Id>> {
    let view = store.view();
    let mut roots: HashSet<_> = view.contributors(commit).map(|c| c.session).collect();
    // Expand only whole-session assertions. A linked step cannot bring
    // a later pick or another step in that session into this selection.
    if !roots.is_empty() {
        roots = session_inputs(roots, &links.workflow()?);
        roots.extend(view.contributors(commit).map(|c| c.id));
    }
    let details = crate::sessions::Details::read(store)?;
    for (assertion, invocation) in details.active(commit) {
        roots.extend([assertion, invocation]);
    }
    if roots.is_empty() {
        return Err(format!("no active contribution assertions for {commit}").into());
    }
    Ok(roots)
}

pub fn uses(store: &Store, selected: Id, workflow: &Workflow) -> Result<Activity> {
    let inputs = if store.view().session(selected).is_some() {
        session_inputs(HashSet::from([selected]), workflow)
    } else {
        HashSet::from([selected])
    };
    let mut turns = turns::Turns::default();
    let mut reactions = reactions::Reactions::default();
    let mut counts = HashMap::<Id, References>::new();
    let mut recorded = References::default();
    let mut seen = HashSet::new();
    visit(store, store.attachments(APPLICATION), |row| {
        turns.observe(store, |r| r.id == selected || r.session == selected, &row);
        seen.clear();
        let hook = row.hook(store).is_some();
        for &input in &row.event.inputs {
            // Count the decision separately. An event naming both the pick
            // and a candidate made two distinct declarations.
            // What a hook reported is shown as the launch's own turns.
            if inputs.contains(&input) && seen.insert(input) && !hook {
                counts.entry(input).or_default().add(&row);
            }
        }
        let own = row.session == Some(selected);
        if own && seen.is_empty() { recorded.add(&row); }
        reactions.observe(store, row, own || !seen.is_empty());
        Ok(())
    })?;
    Ok(Activity { references: counts, recorded, turns, reactions })
}

#[derive(Default)]
struct Filters<'a> {
    sources: HashSet<&'a str>,
    prefixes: Vec<&'a str>,
    kinds: HashSet<&'a str>,
}

impl<'a> Filters<'a> {
    const FLAGS: &'static [&'static str] = &["--source", "--source-prefix", "--kind"];

    fn add(&mut self, flag: &str, value: &'a str) -> Result<()> {
        if !valid_label(value) { return Err(format!("invalid label for {flag}").into()); }
        match flag {
            "--source" => { self.sources.insert(value); }
            "--source-prefix" => self.prefixes.push(value),
            "--kind" => { self.kinds.insert(value); }
            _ => unreachable!(),
        }
        Ok(())
    }

    fn matches(&self, event: &Event) -> bool {
        (self.kinds.is_empty() || self.kinds.contains(event.kind.as_str()))
            && ((self.sources.is_empty() && self.prefixes.is_empty())
                || self.sources.contains(event.source.as_str())
                || self.prefixes.iter().any(|&prefix| event.source.starts_with(prefix)))
    }
}

// Only a single application event can have application ancestors.
// Session and commit selections start at standard observations.
enum Roots {
    All,
    Event(Id),
    Observations(HashSet<Id>),
}

impl Roots {
    fn ids(self) -> Option<HashSet<Id>> {
        match self {
            Self::All => None,
            Self::Event(id) => Some(HashSet::from([id])),
            Self::Observations(ids) => Some(ids),
        }
    }
}

pub fn replay(store: &Store, history: crate::report::History, suffix: &str, out: &mut Vec<u8>) -> Result<()> {
    read(store, Links { history, ..Links::default() }, false, Roots::All, &Filters::default(), suffix, out)
}

fn read(store: &Store, mut links: Links, json: bool, roots: Roots,
        filters: &Filters<'_>, suffix: &str, output: &mut Vec<u8>) -> Result<()> {
    // Declared inputs point backwards. A tool start can still be queued when
    // its command writes an event. It has only a launch as its own input.
    let focus = if let Roots::Event(id) = roots { Some(id) } else { None };
    let scoped = !matches!(roots, Roots::All);
    let mut selected = roots.ids().unwrap_or_default();
    if json { output.push(b'['); }
    let base = output.len();
    let mut rows = Vec::<(Id, Vec<Id>, _)>::new();
    let mut ancestors = HashSet::<Id>::new();
    let mut past_focus = focus.is_none();
    visit(store, store.attachments(APPLICATION), |row| {
        if scoped {
            if row.origins(store).any(|id| selected.contains(&id)) { selected.insert(row.id); }
            if focus == Some(row.id) {
                // Find the calls of all earlier inputs now, so we also keep
                // those written later. Never follow them back down to siblings.
                ancestors.extend(row.origins(store));
                for (id, inputs, _) in rows.iter().rev() {
                    if ancestors.contains(id) { ancestors.extend(inputs); }
                }
                past_focus = true;
            }
            if past_focus && !selected.contains(&row.id) && !ancestors.contains(&row.id) { return Ok(()); }
        }
        // A hidden intermediate still connects the focus to earlier
        // inputs. Keep its edges for the reverse pass without rendering it.
        let inputs = if past_focus { Vec::new() } else { row.origins(store).collect() };
        if !filters.matches(&row.event) {
            if !past_focus { rows.push((row.id, inputs, 0..0)); }
            return Ok(());
        }
        if json && output.len() > base { output.push(b','); }
        let start = output.len();
        if json {
            serde_json::to_writer(&mut *output, &row)?;
        } else {
            let event = &row.event;
            writeln!(output, "{}  {}  {}  {} v{}  {}  inputs {}",
                row.offset, row.id, event.source, event.kind, event.version, event.key, json!(event.inputs))?;
            for &input in &event.inputs {
                links.write(store, input, false, suffix, output)?;
            }
        }
        if focus.is_some() {
            rows.push((row.id, inputs, start..output.len()));
        }
        Ok(())
    })?;
    if focus.is_some() {
        selected.extend(ancestors);
        // Compact selected ranges in place, preserving the replay prefix.
        // Each retained row already has space for its JSON separator.
        let mut end = base;
        for (id, _, range) in rows {
            if range.is_empty() || !selected.contains(&id) { continue; }
            if json && end != base { output[end] = b','; end += 1; }
            let length = range.len();
            if end != range.start { output.copy_within(range, end); }
            end += length;
        }
        output.truncate(end);
    }
    if json {
        output.extend_from_slice(b"]\n");
    } else if output.len() > base {
        writeln!(output, "Open one event with itl events inspect ID{suffix}")?;
    } else if scoped {
        writeln!(output, "No matching application events in this selection")?;
    }
    Ok(())
}

enum Inspection { Text, Json, Inputs }

// Open only this application pack. Resolving a cited step assertion
// also checks the private detail identified by that input.
fn inspect(store: &Store, history: Option<History<Archive>>, target: Id, format: Inspection,
           suffix: &str, output: &mut Vec<u8>) -> Result<()> {
    let missing = || format!("expected an application event ID, see itl events{suffix}");
    if !matches!(store.view().record(target).map(|r| &r.fact), Some(Fact::Extension { topic: APPLICATION, .. })) {
        return Err(missing().into());
    }
    let &(offset, ..) = store.view().issues().iter()
        .find(|&&(_, id, decision)| id == target && decision == itl_standard::Decision::Opaque)
        .ok_or_else(missing)?;
    let mut links = Links { history, ..Links::default() };
    visit(store, store.attachments_in(APPLICATION, offset..offset + 1), |row| {
        if matches!(format, Inspection::Inputs) {
            #[derive(Serialize)]
            struct Report {
                schema: &'static str,
                head: String,
                event: Id,
                inputs: Vec<Input>,
            }
            let report = Report {
                schema: "itl-inputs/v1",
                // Save the head before the first pick consumes the history.
                head: links.history.as_ref().ok_or("no recorded history")?.head().sha256.clone(),
                event: target,
                inputs: row.event.inputs.iter().map(|&id| links.input(store, id)).collect::<Result<_>>()?,
            };
            serde_json::to_writer(&mut *output, &report)?;
            output.push(b'\n');
            return Ok(());
        }
        if matches!(format, Inspection::Json) {
            serde_json::to_writer(&mut *output, &row)?;
            output.push(b'\n');
            return Ok(());
        }
        let call = row.local_call(store);
        let event = row.event;
        writeln!(output, "{:?} v{}  {target}  offset {offset}", event.kind, event.version)?;
        writeln!(output, "  source {:?}  key {:?}", event.source, event.key)?;
        if let Some(step) = row.stdout {
            writeln!(output, "  stdout of invocation {step}  → itl show {step}{suffix}")?;
        }
        if let Some(time) = event.occurred {
            writeln!(output, "  occurred {time:?} (source)")?;
        }
        write!(output, "  recorded {}", crate::sessions::timestamp(row.recorded_ms))?;
        if let Some(session) = row.session {
            write!(output, " by a command of session {session}")?;
            if store.view().session(session).is_some() { write!(output, "  → itl show {session}{suffix}")?; }
        }
        writeln!(output)?;
        if let Some(call) = call {
            writeln!(output, "  its tool call  → itl events inspect {call}{suffix}")?;
        }
        // JSON escapes ASCII controls. Keep other terminal control bytes
        // out of the human-readable report as well.
        let data = serde_json::to_string(&event.data)?;
        write!(output, "  data ")?;
        let mut rest = data.as_str();
        while let Some(i) = rest.find(char::is_control) {
            let control = rest[i..].chars().next().unwrap();
            write!(output, "{}\\u{:04x}", &rest[..i], control as u32)?;
            rest = &rest[i + control.len_utf8()..];
        }
        writeln!(output, "{rest}")?;
        for input in event.inputs {
            links.write(store, input, true, suffix, output)?;
        }
        writeln!(output, "Trace inputs and results  → itl events --from {target}{suffix}")?;
        Ok(())
    })
}

// A projection may know several occurrence IDs before it knows which
// were committed. Select their packs from the same verified journal revision.
fn lookup(args: &[&str]) -> Result<()> {
    let (selection, extra) = crate::report::Selection::parse(args)?;
    if !extra.is_empty() { return Err("expected events lookup [--at HEAD] [--offline DIRECTORY]".into()); }
    // Finish reading a possible pipeline before capturing the journal head.
    const MAX: u64 = 1024 * 1024;
    let mut bytes = Vec::new();
    std::io::stdin().take(MAX + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX { return Err("lookup exceeds 1 MiB".into()); }
    let ids: Vec<Id> = serde_json::from_slice(&bytes)?;
    if ids.len() > itl_local::MAX_RECORDS { return Err("expected at most 4096 event IDs".into()); }
    let wanted: HashSet<_> = ids.into_iter().collect();
    let observation = |id: Id| format!("expected an application event ID, found observation {id}");
    if !selection.historical() {
        // Only what the current history says about these IDs has to be read.
        let mut output = Vec::new();
        match Lookup::reader(&crate::report::live(true)?)? {
            None => output.extend_from_slice(b"[]\n"),
            Some(store) => {
                let mut selected = Vec::new();
                for &id in &wanted {
                    match store.record(id)?.map(|row| row.fact) {
                        None => continue,
                        Some(Fact::Extension { topic: APPLICATION, .. }) => {}
                        Some(_) => return Err(observation(id).into()),
                    }
                    selected.extend(store.attachment(id)?.map(|row| (row.offset, row.id, row.cause, row.sha256)));
                }
                selected.sort_unstable();
                found(&store, selected.into_iter(), &mut output)?;
            }
        }
        return Ok(crate::inference::stdout().write_all(&output)?);
    }
    selection.print(|store, _, _, output| {
        for &id in &wanted {
            if let Some(record) = store.view().record(id) {
                if !matches!(record.fact, Fact::Extension { topic: APPLICATION, .. }) { return Err(observation(id).into()); }
            }
        }
        found(store, store.attachments(APPLICATION).filter(|(_, id, ..)| wanted.contains(id)), output)
    })
}

fn found(store: &impl Known, selected: impl Iterator<Item = (u64, Id, Id, [u8; 32])>, output: &mut Vec<u8>) -> Result<()> {
    output.push(b'[');
    visit(store, selected, |row| {
        if output.len() > 1 { output.push(b','); }
        serde_json::to_writer(&mut *output, &row)?;
        if output.len() + 2 > 16 * 1024 * 1024 {
            return Err("lookup result exceeds 16 MiB, request fewer IDs".into());
        }
        Ok(())
    })?;
    output.extend_from_slice(b"]\n");
    Ok(())
}

// Resume only from a verified group boundary. An event ID can occur
// on two different histories or inside a batch. Neither is a cursor.
fn changes(mut args: &[&str]) -> Result<()> {
    let (mut offline, mut after, mut at, mut groups) = (None, None, None, None);
    let mut filters = Filters::default();
    let mut stream = false;
    while !args.is_empty() {
        args = match args {
            ["--offline", path, tail @ ..] if offline.is_none() => { offline = Some(*path); tail }
            ["--after", head, tail @ ..] if after.is_none() => { after = Some(*head); tail }
            ["--at", head, tail @ ..] if at.is_none() => { at = Some(*head); tail }
            ["--stream", tail @ ..] if !stream => { stream = true; tail }
            [flag, value, tail @ ..] if Filters::FLAGS.contains(flag) => { filters.add(flag, value)?; tail }
            ["--groups", n, tail @ ..] if groups.is_none() => {
                groups = Some(n.parse::<std::num::NonZeroUsize>()?.get());
                tail
            }
            _ => return Err("expected events changes [--stream] [--source NAME] [--source-prefix TEXT] [--kind NAME] [--after HEAD] [--at HEAD] [--groups N] [--offline DIRECTORY]".into()),
        };
    }
    let store = match offline {
        Some(path) => Some(Lookup::offline(path.into())?),
        None => Lookup::reader(&crate::report::live(at.is_none())?)?,
    };
    let Some((store, last)) = store.and_then(|store| { let last = store.head()?.clone(); Some((store, last)) }) else {
        if after.is_some() || at.is_some() { return Err("unknown revision in empty history".into()); }
        writeln!(std::io::stdout().lock(), "{}", json!({"events": [], "through": null, "head": null}))?;
        return Ok(());
    };
    let boundary = |pin: &str| -> Result<Head> { Ok(store.revision(pin)?.ok_or("unknown journal revision")?) };
    let start: Option<Head> = after.map(boundary).transpose()?;
    let target = at.map(boundary).transpose()?.unwrap_or(last);
    if start.as_ref().is_some_and(|start| start.next > target.next) {
        return Err("cursor is later than the selected revision".into());
    }
    let head = json!(target.sha256);
    let mut added = store.groups(start.as_ref())?;
    let mut through = start.unwrap_or(Head { next: 0, sha256: String::new() });
    let mut output = Vec::new();
    let mut stdout = std::io::stdout().lock();
    loop {
        // Count standard-only groups too. Even an exhausted cursor gets
        // one page, whose through and head are equal.
        let mut page = Vec::new();
        for _ in 0..groups.unwrap_or(32) {
            if through.next >= target.next { break; }
            let group = added.next().ok_or("the history ends before the selected revision")??;
            through = group.head;
            page.extend(group.attachments.into_iter().filter(|row| row.topic == APPLICATION));
        }
        output.clear();
        write!(output, "{{\"head\":{head},\"through\":{},\"events\":[", json!(through.sha256))?;
        let base = output.len();
        visit(&store, page.into_iter().map(|row| (row.offset, row.id, row.cause, row.sha256)), |row| {
            // Selection affects output only. A skipped event still has to
            // match its committed pack before this cursor can advance.
            if filters.matches(&row.event) {
                if output.len() != base { output.push(b','); }
                serde_json::to_writer(&mut output, &row)?;
            }
            Ok(())
        })?;
        // Publish only complete pages. A failed pack leaves the previous
        // cursor usable and no bytes of the failed page on stdout.
        output.extend_from_slice(b"]}\n");
        stdout.write_all(&output)?;
        if !stream || through.next == target.next { return Ok(()); }
    }
}

pub fn run(mut args: &[&str]) -> Result<()> {
    if args == ["worker-checkpoint"] { return worker::checkpoint(); }
    if args == ["origin"] { return origin::run(); }
    if let ["inputs", tail @ ..] = args {
        let usage = "expected events inputs ID [--at HEAD] [--offline DIRECTORY]";
        let [id, tail @ ..] = tail else { return Err(usage.into()) };
        let target = id.parse()?;
        let (selection, extra) = crate::report::Selection::parse(tail)?;
        if !extra.is_empty() { return Err(usage.into()); }
        return selection.print(|s, history, suffix, out|
            inspect(s, history, target, Inspection::Inputs, suffix, out));
    }
    if let ["lookup", tail @ ..] = args { return lookup(tail); }
    if let ["changes", tail @ ..] = args { return changes(tail); }
    if let ["import-codex", id] = args {
        return stream::Format::Codex.import(id.parse()?);
    }
    if let ["import-claude", id] = args {
        return stream::Format::Claude.import(id.parse()?);
    }
    if let ["import-agy", id] = args {
        return stream::Format::Agy.import(id.parse()?);
    }
    if let ["import-opencode", id] = args {
        return stream::Format::OpenCode.import(id.parse()?);
    }
    if let ["import-opencode", id, "--checkpoints"] = args {
        return stream::Format::OpenCodeWorker.import(id.parse()?);
    }
    if let ["import-pi", id, "--checkpoints"] = args {
        return stream::Format::PiWorker.import(id.parse()?);
    }
    if let ["import-pi", id] = args {
        return stream::Format::Pi.import(id.parse()?);
    }
    if let ["append", options @ ..] = args {
        let (stream, options) = match options { ["--stream", options @ ..] => (true, options), _ => (false, options) };
        let launch = match options {
            [] => None,
            ["--launch", id, head] if head.len() == 64 && head.bytes().all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
                => Some((id.parse()?, *head)),
            _ => return Err("expected events append [--stream] [--launch INVOCATION HEAD]".into()),
        };
        let root = objects::root(&env::current_dir()?)?;
        return if stream { append_stream(&root, launch) } else { append(&root, launch) };
    }
    let reactions = args.first() == Some(&"reactions");
    let mut target = None;
    if reactions {
        args = &args[1..];
    } else if let ["inspect", id, tail @ ..] = args {
        target = Some(id.parse()?);
        args = tail;
    }
    let mut filters = Filters::default();
    let flags = if reactions || target.is_some() { &[][..] } else { Filters::FLAGS };
    let (selection, options) = crate::report::Selection::parse_with_values(args, flags)?;
    let mut args = options.as_slice();
    enum Scope<'a> { From(Id), Session(&'a str), Commit(&'a str) }
    let (mut json, mut scope) = (false, None);
    while !args.is_empty() {
        args = match args {
            ["--json", tail @ ..] if !json => { json = true; tail }
            [flag, value, tail @ ..] if flags.contains(flag) => { filters.add(flag, value)?; tail }
            ["--from", id, tail @ ..] if target.is_none() && scope.is_none() => {
                scope = Some(Scope::From(id.parse()?)); tail
            }
            ["--session", selector, tail @ ..] if target.is_none() && scope.is_none() => {
                scope = Some(Scope::Session(selector)); tail
            }
            ["--commit", rev, tail @ ..] if target.is_none() && scope.is_none() && !rev.starts_with('-') => {
                scope = Some(Scope::Commit(rev)); tail
            }
            _ if reactions => return Err("expected events reactions [--from ID | --session NUMBER_OR_ID | --commit REV] [--json] [--at HEAD] [--offline DIRECTORY]".into()),
            _ if target.is_some() => return Err("expected events inspect ID [--json] [--at HEAD] [--offline DIRECTORY]".into()),
            _ => return Err("expected events [--from ID | --session NUMBER_OR_ID | --commit REV] [--source NAME] [--source-prefix TEXT] [--kind NAME] [--json] [--at HEAD] [--offline DIRECTORY]".into()),
        };
    }
    let render = |store: &Store, mut links: Links, roots: Roots, suffix: &str, out: &mut Vec<u8>| {
        if reactions {
            drop(links);
            reactions::read(store, roots.ids(), json, suffix, out)
        } else {
            if json { links.history = None; }
            read(store, links, json, roots, &filters, suffix, out)
        }
    };
    if let Some(Scope::Commit(rev)) = scope {
        return selection.commit(rev, |store, history, commit, suffix, out| {
            let mut links = Links { history, ..Links::default() };
            let roots = commit_inputs(store, &mut links, commit)?;
            render(store, links, Roots::Observations(roots), suffix, out)
        });
    }
    selection.print(|s, history, suffix, out| {
        if let Some(id) = target {
            let format = if json { Inspection::Json } else { Inspection::Text };
            return inspect(s, history.filter(|_| !json), id, format, suffix, out);
        }
        let mut links = Links { history, ..Links::default() };
        let roots = match scope {
            Some(Scope::Session(selector)) => {
                let id = crate::sessions::select(s.view(), selector, suffix)?;
                s.view().session(id).ok_or("unknown session")?;
                Roots::Observations(session_inputs(HashSet::from([id]), &links.workflow()?))
            }
            Some(Scope::From(id)) => {
                match s.view().record(id).ok_or("unknown event or observation")?.fact {
                    Fact::Extension { topic: APPLICATION, .. } => Roots::Event(id),
                    _ => Roots::Observations(HashSet::from([id])),
                }
            }
            Some(Scope::Commit(_)) => unreachable!(),
            None => Roots::All,
        };
        render(s, links, roots, suffix, out)
    })
}
