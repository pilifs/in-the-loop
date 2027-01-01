//! Join independently pinned sources. A queue observation is provisional.
//! Only the verified journal can turn that observation into a recorded call.
use super::{collaboration, links::{self, Assertion}, native, read, Link, Report};
use crate::{events::origin, shared::{self, Snapshot}, Result};
use itl_adapters::git;
use itl_engine::journal::{sha256_hex, Head};
use itl_local::{agents::checkout, provenance as cache, Known, Lookup};
use itl_standard::{Id, Oid};
use shared::native_call as caller;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{collections::{BTreeMap, BTreeSet}, path::{Path, PathBuf}};

mod replay;
mod workers;
pub(crate) use replay::run;

const SCHEMA: &str = "itl-provenance/v2";
const RULES: u32 = 3;

#[derive(Serialize, Deserialize)]
struct SharedPin { id: String, head: Head, end: u64 }

#[derive(Serialize, Deserialize)]
struct Pins {
    repository: String,
    rules: u32,
    registry: String,
    record: Option<String>,
    descriptor: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    control: Option<String>,
    shared: Option<SharedPin>,
    // None means that this source had no durable records at the cutoff.
    sources: BTreeMap<String, Option<Head>>,
}

#[derive(Default)]
struct Gather {
    gaps: BTreeSet<(&'static str, String, &'static str)>,
    incomplete: bool,
    assertions: Vec<Assertion>,
    git: Vec<native::Seen>,
    calls: BTreeMap<(Id, Id), BTreeMap<String, Value>>,
}

impl Gather {
    fn gap(&mut self, scope: &'static str, id: &str, reason: &'static str) {
        self.gaps.insert((scope, id.into(), reason));
    }

    fn behind(&mut self, scope: &'static str, id: &str, reason: &'static str) {
        self.incomplete = true;
        self.gap(scope, id, reason);
    }

    fn local(&mut self, store: &Lookup, dir: &Path, stream: &str, commit: &Oid, targets: &BTreeMap<(Id, Id), String>) {
        match links::git(dir, store, stream, commit) {
            Ok(rows) => self.git.extend(rows),
            Err(_) => self.behind("git", stream, "unverified-observations"),
        }
        match links::current(dir, store, stream, commit) {
            Ok(rows) => self.assertions.extend(rows),
            Err(_) => self.behind("assertions", stream, "unverified-suffix"),
        }
        for (&(session, call), client) in targets {
            match origin::start(store, client, session, call) {
                Ok(Some(start)) => {
                    let row = json!({"state":"recorded", "head":start.head, "offset":start.offset,
                        "launch":start.launch, "turn":start.turn, "agent":start.agent});
                    self.calls.entry((session, call)).or_default().insert(stream.to_owned(), row);
                    if start.incomplete { self.gap("call", &call.to_string(), "launch-incomplete"); }
                }
                Ok(None) => {}
                Err(_) => self.behind("call", stream, "unreadable-start"),
            }
        }
    }

    fn calls(&mut self, targets: BTreeMap<(Id, Id), String>) -> Vec<Value> {
        targets.into_keys().map(|(session, call)| {
            let mut matches = self.calls.remove(&(session, call)).unwrap_or_default();
            let mut found = match matches.len() {
                0 => json!({"state":"unresolved"}),
                1 => {
                    let (journal, mut row) = matches.pop_first().unwrap();
                    row["journal"] = journal.into();
                    row
                }
                _ => json!({"state":"ambiguous","journals":matches.into_keys().collect::<Vec<_>>()}),
            };
            match found["state"].as_str() {
                Some("pending") => self.behind("call", &call.to_string(), "pending"),
                Some("unresolved") => self.gap("call", &call.to_string(), "unresolved"),
                Some("ambiguous") => self.gap("call", &call.to_string(), "ambiguous"),
                _ => {}
            }
            found["id"] = json!(call);
            found["session"] = json!(session);
            found
        }).collect()
    }
}

// Migrate only existing recordings of the common Git store. Subsequent
// writers register their own streams, including those with only a queue.
fn discover(root: &Path) -> Result<Vec<String>> {
    if !cache::discovered(root, false)? {
        let (here, common) = checkout(root)?;
        for at in git::worktrees(&here)? {
            if checkout(&at).is_ok_and(|(actual, git)| actual == at && git == common) {
                cache::register(&at)?;
            }
        }
        cache::discovered(root, true)?;
    }
    cache::sources(root)
}

// Git sorts input OIDs together. The shared journal sorts local inputs
// before external ones. Compare the qualified names in one order, keeping
// multiplicity so duplicate aliases cannot replace a missing cause.
pub(super) fn same_inputs(source: &[Oid], shared: &[itl_work::Input]) -> bool {
    use itl_work::Input;
    if source.len() != shared.len() { return false; }
    let mut actual = Vec::with_capacity(shared.len());
    for input in shared {
        let id = match input {
            Input::Here(name) => name.strip_prefix("landing-record/"),
            Input::There(other) if other.journal == "landing-record" => Some(other.id.as_str()),
            _ => None,
        };
        let Some(id) = id else { return false; };
        actual.push(id);
    }
    let mut expected: Vec<_> = source.iter().map(ToString::to_string).collect();
    expected.sort_unstable();
    actual.sort_unstable();
    actual == expected
}

fn same_record(source: &super::Event, shown: &itl_work::Shown) -> bool {
    use itl_work::{Basis, Who};
    let event = &shown.event;
    let data = &source.relay["data"];
    let item = data["submission"].as_str().map_or_else(|| "landing-record".into(), |id| format!("landing/{id}"));
    shown.recorded.by.id.as_deref() == Some("landing-relay")
        && shown.recorded.by.kind == Who::Service && shown.recorded.by.known == Some(Basis::Process)
        && event.version == 1 && event.kind == source.relay["kind"] && event.item == item
        && source.relay["actor"] == json!(event.actor) && source.relay["occurred"] == json!(event.occurred)
        && *data == event.data.value() && same_inputs(&source.inputs, &event.inputs)
}

// The writer and the shared relay describe the same occurrence. Keep both
// evidence references on one row. Other shared IDs are local to that journal.
fn landings(shared: &Snapshot, writer: Option<&Report>, gathered: &mut Gather) -> Vec<Value> {
    let mut rows = Vec::new();
    let mut relayed = BTreeMap::new();
    for event in writer.into_iter().flat_map(|report| &report.events) {
        relayed.insert(format!("landing-record/{}", event.record), (rows.len(), event));
        rows.push(json!(event));
    }
    for shown in &shared.events {
        let event = &shown.event;
        let evidence = json!({"in":shared.id,"id":event.id,"seq":shown.seq});
        if let Some(&(index, source)) = relayed.get(&event.id) {
            if same_record(source, shown) {
                rows[index]["shared"] = evidence;
                continue;
            }
            gathered.gap("shared", &event.id, "conflicting-relay");
        }
        let who = match shared::sessions(&event.actor)[..] { [id] => Some(id), _ => None };
        let call = caller(shown).map(|(_, session, id)| json!({"session":session, "id":id}));
        rows.push(json!({"shared":evidence, "kind":event.kind, "inputs":event.inputs, "session":who, "call":call}));
    }
    rows
}

pub(crate) struct Location {
    pub root: PathBuf,
    pub revision: String,
    internal_owner: Option<PathBuf>,
}

pub(crate) fn location(rev: &str) -> Result<Location> { locate(Some(rev)) }

fn locate(rev: Option<&str>) -> Result<Location> {
    let here = std::env::current_dir()?;
    #[cfg(feature = "jj")]
    if let Some(ws) = itl_adapters::jj::workspace(&here)? {
        let revision = rev.map(|rev| ws.revision(rev)).transpose()?.unwrap_or_default().to_owned();
        let (root, internal_owner) = if ws.internal { (ws.git_dir, Some(ws.owner)) } else { (ws.owner, None) };
        return Ok(Location { root, revision, internal_owner });
    }
    let root = git::root(&here)?;
    #[cfg(not(feature = "jj"))]
    for at in here.ancestors().take_while(|at| *at != root) {
        if at.join(".jj").try_exists()? { return Err("a jj workspace requires jj support".into()); }
    }
    Ok(Location { root, revision: rev.unwrap_or_default().into(), internal_owner: None })
}

fn live(at: &Location, tools: bool) -> Result<Value> {
    let (root, rev) = (at.root.as_path(), at.revision.as_str());
    let mut found = Gather::default();
    let (commit, mut writer, missing) = match crate::resolve(root, rev) {
        Ok((object, _)) => {
            let id = Oid::try_from(object.id.clone())?;
            (id, Some(read(root, object)?), None)
        }
        Err(error) => {
            let Ok(id) = Oid::try_from(rev.to_ascii_lowercase()) else { return Err(error); };
            found.gap("git", &id.to_string(), "object-unavailable");
            (id, None, Some(error))
        }
    };
    let descriptor = git::descriptor_head(root).unwrap_or_else(|_| {
        found.behind("writer", "descriptor", "unavailable");
        None
    });
    let mut collaboration = collaboration::Evidence::unavailable();
    let snapshot = if at.internal_owner.is_some() { Ok(None) } else {
        shared::snapshot(root, &commit, |draft, view, journal|
            collaboration::read(root, &commit, writer.as_ref(), draft, view, journal))
    };
    let shared = match snapshot {
        Ok(Some((shared, extra))) => {
            match extra {
                Ok(facts) => collaboration = facts,
                Err(_) => found.behind("review", "", "pair-evidence-unavailable"),
            }
            Some(shared)
        }
        Ok(None) => {
            collaboration.status = "not on record";
            None
        }
        Err(_) => { found.behind("shared", "", "unavailable"); None }
    };
    for &reason in &collaboration.gaps { found.gap("review", "", reason); }
    let dir = cache::directory(root, true)?;
    let streams = if at.internal_owner.is_some() { vec![] } else {
        discover(root).unwrap_or_else(|_| {
            found.behind("registry", "", "discovery-incomplete");
            cache::sources(root).unwrap_or_default()
        })
    };
    let mut pins = Pins {
        repository: cache::repository(root)?, rules: RULES, registry: sha256_hex(&serde_json::to_vec(&streams)?),
        record: writer.as_ref().and_then(|report| report.record_head.clone()), descriptor, control: None,
        shared: shared.as_ref().map(|s| SharedPin { id: s.id.clone(), head: Head { next:s.count, sha256:s.head.clone() }, end:s.end }),
        sources: BTreeMap::new(),
    };
    let shared = shared.unwrap_or_default();
    let mut known = collaboration.known || !shared.events.is_empty() || shared.more > 0;
    let mut targets: BTreeMap<_, _> = shared.events.iter().filter_map(caller).map(|(client, session, call)|
        ((session, call), client.to_owned())).collect();
    targets.append(&mut collaboration.calls);
    // Look in the queues first. A concurrent flush can appear here and in
    // the durable prefix below. Its qualified start replaces this hint.
    let pending = shared::pending_in(root, &targets, &streams);
    if pending.partial { found.behind("queue", "", "incomplete"); }
    for (session, call, stream) in pending.calls {
        found.calls.entry((session, call)).or_default().insert(stream, json!({"state":"pending"}));
    }
    for stream in &streams {
        if known || missing.is_none() {
            let sessions = targets.keys().map(|&(session, _)| session);
            if let Ok(Some((head, rows))) = links::cached(root, &dir, stream, &commit, sessions) {
                pins.sources.insert(stream.clone(), Some(head));
                found.assertions.extend(rows);
                continue;
            }
        }
        match Lookup::registered(root, stream) {
            Ok(Some(store)) => {
                pins.sources.insert(stream.clone(), store.head().cloned());
                known |= store.parents(&commit).is_ok_and(|v| v.is_some());
                found.local(&store, &dir, stream, &commit, &targets);
            }
            Ok(None) => { pins.sources.insert(stream.clone(), None); }
            Err(_) => found.behind("journal", stream, "unavailable"),
        }
    }
    if let Some(error) = missing { if !known { return Err(error); } }
    let calls = found.calls(targets);
    if let Some(report) = &mut writer {
        report.expand(root, tools);
        for &reason in &report.gaps {
            if matches!(reason, "writer-record-unavailable" | "unreadable-record" | "older-records-omitted" | "unsupported-record") {
                found.behind("writer", "", reason);
            } else { found.gap("writer", "", reason); }
        }
        for origin in &mut report.origins {
            let caller = &origin.receipt.caller;
            if caller.gap.is_some() {
                found.gap("origin", &origin.record, "incomplete-caller");
            }
            let (journal, head) = match &caller.link {
                Link::ObservedCall(start) => (&start.journal, &start.head),
                Link::ObservedSession { journal, head, .. } | Link::ManagedAttempt { journal, head, .. } => (journal, head),
                Link::WorkerStart(_) | Link::Unavailable => continue,
            };
            if !covered(root, &pins, journal, head) {
                found.behind("origin", journal, "source-unverified");
                origin.turns.clear();
                origin.tools = None;
            }
        }
    }
    let landings = landings(&shared, writer.as_ref(), &mut found);
    let mut git = writer.as_ref().map(|r| json!({"tree":r.tree, "parents":r.parents}));
    let mut origins = writer.into_iter().flat_map(|r| r.origins).map(serde_json::to_value)
        .collect::<std::result::Result<Vec<_>,_>>()?;
    let mut predecessors = Vec::new();
    let records = std::mem::take(&mut found.git);
    let result = native::explain(root, &commit, git.as_mut(), &mut origins, &mut predecessors, records, tools,
        |stream, head| covered(root, &pins, stream, head));
    for gap in result { found.gap("git", "", gap); }
    origins.retain_mut(|row| {
        if row["receipt"]["caller"]["basis"] != "worker-start" { return true; }
        if workers::complete(root, &pins, row, tools).is_ok() { return true; }
        found.gap("origin", "", "worker-link-not-on-record");
        false
    });
    match native::replacements(root, &commit, pins.descriptor.as_deref(), &mut predecessors) {
        Ok(pin) => pins.control = pin,
        Err(_) => found.behind("rewrite", "", "writer-mapping-unavailable"),
    }
    #[cfg(feature = "jj")]
    native::evolution(at.internal_owner.as_deref().unwrap_or(root), &commit, &mut predecessors, &mut found.gaps);
    let maker = origins.iter().any(|row| row["receipt"]["caller"]["session"].is_string());
    let lineage = !predecessors.is_empty();
    let gaps = found.gaps.into_iter().map(|(scope, id, reason)| json!({"scope":scope,"id":id,"reason":reason})).collect::<Vec<_>>();
    let mut report = json!({
        "schema":SCHEMA, "commit":commit, "git":git, "snapshot":pins,
        "origins":origins, "predecessors":predecessors, "assertions":found.assertions, "calls":calls, "landings":landings,
        "other_mentions":shared.more, "tools":tools,
        "coverage":{"review":collaboration.status,
                    "maker":if maker {"recorded"} else {"not on record"},
                    "predecessor":if lineage {"recorded"} else {"not on record"}, "freshness":if found.incomplete {"incomplete"} else {"current"},
                    "capture":if gaps.is_empty() {"complete"} else {"partial"}},
        "gaps":gaps
    });
    report.as_object_mut().unwrap().append(serde_json::to_value(collaboration)?.as_object_mut().unwrap());
    Ok(report)
}

fn covered(root: &Path, pins: &Pins, journal: &str, head: &str) -> bool {
    let Some(Some(tip)) = pins.sources.get(journal) else { return false; };
    let Ok(Some(store)) = Lookup::registered(root, journal) else { return false; };
    store.revision(&tip.sha256).is_ok_and(|pin| pin.as_ref() == Some(tip))
        && store.revision(head).is_ok_and(|pin| pin.is_some_and(|p| p.next <= tip.next))
}
