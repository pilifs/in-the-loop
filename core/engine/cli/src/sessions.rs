//! A scoped operator assertion is never encoded as a v1 whole-session link.
use crate::{events::{hooks::{activity, conversation, Activity}, References, ToolDetails, Turns}, observed, resolve, shared::{Report as Told, Shared}, Result};
use std::io::{self, Write};
use itl_local::{fresh, MissingPayload, Store, DETAIL};
use itl_standard::{workflow::{Step, Workflow}, Client, Id, Invocation, Oid, Outcome, Source};
use serde::{Deserialize, Serialize};
use crate::named::{self, Report as Mention};
use std::{borrow::Cow, collections::{BTreeMap, BTreeSet, HashMap, HashSet}, path::{Path, PathBuf}};

#[derive(Serialize, Deserialize)]
pub struct InputNames {
    pub instructions: Option<String>,
    // One slot per matched input in declaration order. The same producer
    // can supply two files with different names.
    pub files: Vec<Option<String>>,
}

#[derive(Serialize, Deserialize)]
pub enum Detail {
    Label(String),
    InputNames(InputNames),
    OutputName(String),
    Link(Oid),
    Withdraw(Id),
}

pub struct Link {
    pub session: Id,
    pub invocation: Id,
    pub commit: Oid,
    pub withdrawn_by: Option<Id>,
}

// A citation identifies the original assertion even after a withdrawal.
// Only `why` decides which assertions still cover work. Index commitments
// once and open just the details actually cited by application events.
enum Citation {
    Session(Oid),
    Detail([u8; 32]),
    Invocation(Oid),
    Other,
}

#[derive(Default)]
pub struct Citations(Option<HashMap<Id, Citation>>);

impl Citations {
    pub fn get(&mut self, store: &Store, id: Id) -> Result<Option<(&'static str, &Oid)>> {
        let index = self.0.get_or_insert_with(|| {
            let view = store.view();
            let claims = view.claims().map(|c| (c.id, Citation::Session(c.commit.clone())));
            let details = store.attachments(DETAIL).filter(|(_, _, cause, _)| view.invocation(*cause).is_some())
                .map(|(_, id, _, pin)| (id, Citation::Detail(pin)));
            claims.chain(details).collect()
        });
        let Some(citation) = index.get_mut(&id) else { return Ok(None) };
        if let Citation::Detail(pin) = citation {
            *citation = match serde_json::from_slice(&store.payload(*pin)?)? {
                Detail::Link(commit) if store.view().parents(&commit).is_some() => Citation::Invocation(commit),
                _ => Citation::Other,
            };
        }
        Ok(match citation {
            Citation::Session(commit) => Some(("session", commit)),
            Citation::Invocation(commit) => Some(("invocation", commit)),
            _ => None,
        })
    }
}

#[derive(Default)]
pub struct Details {
    labels: HashMap<Id, String>,
    input_names: HashMap<Id, InputNames>,
    output_names: HashMap<Id, String>,
    pub links: BTreeMap<Id, Link>,
    incomplete: HashSet<Id>,
    // Launches that an agent's hooks reported, only where a view asks for them.
    agents: HashMap<Id, Activity>,
}

enum Coverage<'a> {
    All,
    Invocations(&'a HashSet<Id>),
    Available,
}

impl Details {
    pub fn read(store: &Store) -> Result<Self> {
        Self::load(store, Coverage::All)
    }

    pub fn invocation(store: &Store, invocation: Id) -> Result<Self> {
        Self::load(store, Coverage::Invocations(&HashSet::from([invocation])))
    }

    pub fn complete(&self) -> bool { self.incomplete.is_empty() }

    pub fn complete_for(&self, invocation: Id) -> bool { !self.incomplete.contains(&invocation) }

    pub fn label(&self, invocation: Id) -> Option<&str> { self.labels.get(&invocation).map(String::as_str) }

    pub fn active<'a>(&'a self, commit: &'a Oid) -> impl Iterator<Item = (Id, Id)> + 'a {
        self.links.iter().filter(move |(_, l)| &l.commit == commit && l.withdrawn_by.is_none())
            .map(|(&id, link)| (id, link.invocation))
    }

    pub fn display(store: &Store, out: &mut Vec<u8>) -> Result<Self> {
        let details = Self::load(store, Coverage::Available)?;
        if !details.complete() {
            writeln!(out, "Incomplete session details · affected steps  {}", details.incomplete.len())?;
            writeln!(out, "  Restore the missing attachments to see links and suggestions for those steps")?;
        }
        Ok(details)
    }

    /// Add what the hooks reported. Without some of it, the numbers would be wrong, so show none.
    fn with_activity(mut self, store: &Store) -> Result<Self> {
        self.agents = match activity(store) {
            Err(e) if e.is::<MissingPayload>() => HashMap::new(),
            other => other?,
        };
        Ok(self)
    }

    fn load(store: &Store, coverage: Coverage<'_>) -> Result<Self> {
        let mut result = Self::default();
        // Consecutive assertions for one commit share a single payload.
        let mut previous = None;
        let mut bytes = Vec::new();
        for (_, id, invocation, digest) in store.attachments(DETAIL) {
            if matches!(coverage, Coverage::Invocations(ids) if !ids.contains(&invocation)) { continue; }
            let session = store.view().invocation(invocation).ok_or("detail requires an invocation")?.session;
            if previous != Some(digest) {
                bytes = match store.payload(digest) {
                    Err(e) if matches!(coverage, Coverage::Available) && e.is::<MissingPayload>() => {
                        result.incomplete.insert(invocation);
                        continue;
                    }
                    other => other?,
                };
                previous = Some(digest);
            }
            match serde_json::from_slice(&bytes)? {
                Detail::Label(text) => {
                    if result.labels.insert(invocation, text).is_some() {
                        return Err("conflicting invocation labels".into());
                    }
                }
                Detail::InputNames(names) => {
                    if result.input_names.insert(invocation, names).is_some() {
                        return Err("conflicting input names".into());
                    }
                }
                Detail::OutputName(name) => {
                    if result.output_names.insert(invocation, name).is_some() {
                        return Err("conflicting output names".into());
                    }
                }
                Detail::Link(commit) => {
                    store.view().parents(&commit).ok_or("unknown contribution commit")?;
                    result.links.insert(id, Link { session, invocation, commit, withdrawn_by: None });
                }
                Detail::Withdraw(assertion) => {
                    // Its assertion may be the missing attachment.
                    if result.incomplete.contains(&invocation) { continue; }
                    let link = result.links.get_mut(&assertion)
                        .filter(|link| link.invocation == invocation).ok_or("unknown invocation assertion")?;
                    link.withdrawn_by.get_or_insert(id);
                }
            }
        }
        // A missing detail can itself be a withdrawal. Never bring an
        // assertion back to life, or suggest confirming that step again.
        if !result.complete() {
            result.links.retain(|_, link| !result.incomplete.contains(&link.invocation));
        }
        Ok(result)
    }

    fn by_invocation(&self) -> HashMap<Id, Vec<(Id, &Link)>> {
        let mut index = HashMap::<_, Vec<_>>::new();
        for (&assertion, link) in &self.links {
            index.entry(link.invocation).or_default().push((assertion, link));
        }
        index
    }
}

pub fn link(root: &Path, mut args: &[&str]) -> Result<()> {
    let usage = "expected link --invocation ID [--invocation ID ...] [REV]";
    let mut selected = HashSet::<Id>::new();
    let mut order = Vec::new();
    while let ["--invocation", id, rest @ ..] = args {
        let invocation = id.parse()?;
        if selected.insert(invocation) { order.push(invocation); }
        args = rest;
    }
    let rev = match args {
        [] => "HEAD",
        [rev] if !rev.starts_with('-') => *rev,
        _ => return Err(usage.into()),
    };
    // Reserve one observation for a commit the journal hasn't seen.
    if order.is_empty() { return Err(usage.into()); }
    if order.len() >= itl_local::MAX_RECORDS { return Err("expected at most 4095 distinct invocations".into()); }
    let (value, source) = resolve(root, rev)?;
    let store = Store::writer(root)?;
    for &invocation in &order {
        if store.view().invocation(invocation).is_none() {
            return Err(format!("unknown invocation {invocation}, see itl show").into());
        }
    }
    let mut rows = vec![];
    let commit = observed(&store, &mut rows, value, source)?;
    let details = Details::load(&store, Coverage::Invocations(&selected))?;
    let mut existing = HashMap::new();
    for (id, invocation) in details.active(&commit) {
        existing.entry(invocation).or_insert(id);
    }
    let mut reply = Vec::new();
    let mut new = Vec::new();
    for invocation in order {
        if let Some(id) = existing.get(&invocation) {
            if selected.len() == 1 {
                writeln!(reply, "existing assertion {id}")?;
            } else {
                writeln!(reply, "existing assertion {id}  invocation {invocation}  commit {commit}")?;
            }
        } else {
            let id = fresh()?;
            new.push((id, invocation));
            writeln!(reply, "assertion {id}  invocation {invocation}  commit {commit}")?;
        }
    }
    if new.is_empty() {
        drop(store);
    } else {
        let data = serde_json::to_vec(&Detail::Link(commit))?;
        {
            let record = store.stage_attachment(DETAIL, data)?;
            rows.extend(new.into_iter().map(|(id, invocation)| record(id, invocation)));
        }
        store.append(rows)?;
    }
    io::stdout().write_all(&reply)?;
    Ok(())
}

// The journal orders observations. UTC is only a display hint, stable across machines.
pub(crate) fn timestamp(ms: u64) -> String {
    let fallback = || format!("{ms} ms since epoch");
    let Ok(seconds) = libc::time_t::try_from(ms / 1000) else { return fallback() };
    let mut tm = std::mem::MaybeUninit::uninit();
    // SAFETY: gmtime_r reads one time_t and initializes the caller's tm on success.
    let tm = unsafe {
        if libc::gmtime_r(&seconds, tm.as_mut_ptr()).is_null() { return fallback(); }
        tm.assume_init()
    };
    format!("{:04}-{:02}-{:02} {:02}:{:02}:{:02}.{:03} UTC", i64::from(tm.tm_year) + 1900,
            tm.tm_mon + 1, tm.tm_mday, tm.tm_hour, tm.tm_min, tm.tm_sec, ms % 1000)
}

fn name(value: Option<&String>) -> String {
    value.map(|s| format!(" {s:?}")).unwrap_or_default()
}

// A name only labels a matching dependency. The workflow owns the
// relationship, including whether a pick has a winner.
fn dependencies<'a>(step: &'a Step, details: &'a Details)
    -> impl Iterator<Item = (Id, Cow<'static, str>)> + 'a
{
    let names = details.input_names.get(&step.invocation).filter(|n| n.files.len() == step.inputs.len());
    step.context.iter().map(move |&id| (id, Cow::Borrowed(step.context_role(id))))
        .chain(step.inputs.iter().enumerate().map(move |(i, &id)| {
            let role = match names.and_then(|n| n.files[i].as_ref()) {
                Some(file) => Cow::Owned(format!("matching file {file:?}")),
                None => Cow::Borrowed("matching file"),
            };
            (id, role)
        }))
}

fn status(outcome: Option<Outcome>, gap: bool) -> String {
    let mut text = outcome.map_or_else(|| "completion unknown".into(), |v| format!("{v:?}"));
    if gap { text.push_str("  capture gap"); }
    text
}

/// The name of a session's agent, if it is one. The model knows two of them, the hooks also a third.
fn whose(store: &Store, session: Id) -> Option<String> {
    let agent = store.view().session(session).unwrap();
    match agent.client {
        Client::Other => conversation(session, agent).map(|client| client.name.to_owned()),
        kind => Some(format!("{kind:?}")),
    }
}

/// One process of a session. A command that an agent ran is not the agent, so it goes without the name.
fn process(store: &Store, details: &Details, row: &Invocation) -> String {
    let agent = details.agents.get(&row.id);
    let command = agent.is_none() && conversation(row.session, store.view().session(row.session).unwrap()).is_some();
    summary(details, row, whose(store, row.session).filter(|_| !command), agent)
}

fn summary(details: &Details, row: &Invocation, name: Option<String>, agent: Option<&Activity>) -> String {
    let name = name.map(|name| name + "  ").unwrap_or_default();
    let label = details.labels.get(&row.id).filter(|_| agent.is_none()).map(|s| format!("label {s:?}  ")).unwrap_or_default();
    let links = if details.incomplete.contains(&row.id) { "  step links unknown" } else { "" };
    // A hook cannot see how the process ended. Say what it did see.
    let state = match agent {
        Some(seen) => {
            let gap = if seen.lost > 0 { "  some events were lost" }
                else if row.gap && details.agents.contains_key(&row.id) { "  recorded from the middle on" }
                else { "" };
            format!("{seen}{gap}")
        }
        None => status(row.outcome, row.gap),
    };
    format!("{name}{label}{state}{links}")
}

fn render(out: &mut impl Write, store: &Store, details: &Details, steps: &HashMap<Id, &Step>, row: &Invocation, suffix: &str) -> io::Result<()> {
    writeln!(out, "  {}  {}", row.id, process(store, details, row))?;
    writeln!(out, "    started {}  on commit {}", timestamp(row.at_ms),
             row.base.as_ref().map_or_else(|| "unknown".to_owned(), ToString::to_string))?;
    let step = steps[&row.id];
    if let Some(pin) = row.instructions {
        let file = name(details.input_names.get(&row.id).and_then(|n| n.instructions.as_ref()));
        writeln!(out, "    selected instructions{file} {}", itl_engine::digest_hex(pin))?;
    }
    if let Some(pin) = step.output {
        let file = name(details.output_names.get(&row.id));
        writeln!(out, "    observed output{file} {}", itl_engine::digest_hex(pin))?;
    }
    for (id, role) in dependencies(step, details) {
        match steps[&id].session {
            Some(session) => writeln!(out, "    declared {role} from {id}  session {session}  → itl show {id}{suffix}")?,
            None => {
                let pick = steps[&id].pick.as_ref().unwrap();
                write!(out, "    declared {role} from pick {id}")?;
                if let Some(winner) = pick.winner() {
                    let session = steps[&winner].session.unwrap();
                    writeln!(out, "  selected {winner}  → itl show {session}{suffix}")?;
                } else {
                    writeln!(out, "  no selection")?;
                }
            }
        }
    }
    Ok(())
}

// Reverse only recorded dependencies. Keep consumers in journal order and out of
// commit reports, where a later handoff would change a bounded assertion.
fn successors<'a>(workflow: &'a Workflow, steps: &HashMap<Id, &Step>, session: Id, details: &Details)
    -> HashMap<Id, Vec<(&'a Step, Cow<'static, str>)>>
{
    let mut next = HashMap::<_, Vec<_>>::new();
    for step in &workflow.steps {
        for (parent, role) in dependencies(step, details) {
            // Pick candidates are always invocations. Only the saved winner
            // can lead on to a consumer of the pick's value.
            let from = steps[&parent];
            let origin = from.pick.as_ref().and_then(|p| p.winner()).unwrap_or(parent);
            if steps[&origin].session == Some(session) {
                next.entry(parent).or_default().push((step, role));
            }
        }
    }
    next
}

fn consumer(out: &mut Vec<u8>, details: &Details, step: &Step, role: &str, suffix: &str) -> io::Result<()> {
    let id = step.invocation;
    let session = step.session.unwrap();
    let label = name(details.labels.get(&id));
    let outcome = status(step.outcome, step.gap);
    writeln!(out, "    {role} declared by {id}{label}  {outcome}  session {session}  → itl show {id}{suffix}")
}

#[derive(PartialEq)]
pub enum Display { List, ListJson, Preview, Tools, ToolsJson, ToolSummary }

fn recent(view: &itl_standard::View) -> impl Iterator<Item = &Invocation> {
    let mut seen = HashSet::new();
    view.invocations().rev().filter(move |r| seen.insert(r.session))
}

// Of the application packs, read only those of agent sessions. Index each start and
// active link once, even when many sessions contributed to the same commit.
fn list(store: &Store, history: crate::report::History, json: bool, suffix: &str, out: &mut Vec<u8>) -> Result<()> {
    #[derive(Serialize)]
    struct Start<'a> {
        id: Id,
        started_ms: u64,
        label: Option<&'a str>,
        outcome: Option<Outcome>,
        gap: bool,
        #[serde(skip_serializing_if = "Option::is_none")]
        agent: Option<&'a Activity>,
    }
    #[derive(Serialize)]
    struct Session<'a> {
        id: Id,
        client: itl_standard::Client,
        invocations: Vec<Start<'a>>,
        commits: BTreeSet<&'a Oid>,
    }
    #[derive(Serialize)]
    struct Report<'a> {
        schema: &'static str,
        head: Option<String>,
        sessions: Vec<Session<'a>>,
    }
    let head = history.map(|h| h.head().sha256.clone());
    let view = store.view();
    let details = if json { Details::read(store)? } else { Details::display(store, out)? }.with_activity(store)?;
    let mut sessions = Vec::new();
    let mut positions = HashMap::new();
    for row in recent(view) {
        positions.insert(row.session, sessions.len());
        sessions.push(Session { id: row.session, client: view.session(row.session).unwrap().client,
                                invocations: vec![], commits: BTreeSet::new() });
    }
    for row in view.invocations() {
        sessions[positions[&row.session]].invocations.push(Start {
            id: row.id, started_ms: row.at_ms, label: details.labels.get(&row.id).map(String::as_str),
            outcome: row.outcome, gap: row.gap, agent: details.agents.get(&row.id),
        });
    }
    let whole = view.claims().filter(|c| c.withdrawn_by.is_none()).map(|c| (c.session, &c.commit));
    let scoped = details.links.values().filter(|l| l.withdrawn_by.is_none()).map(|l| (l.session, &l.commit));
    for (session, commit) in whole.chain(scoped) {
        if let Some(&i) = positions.get(&session) { sessions[i].commits.insert(commit); }
    }
    if json {
        serde_json::to_writer(&mut *out, &Report { schema: "itl-sessions/v1", head, sessions })?;
        writeln!(out)?;
        return Ok(());
    }
    for (i, session) in sessions.iter().enumerate() {
        let (last, earlier) = session.invocations.split_last().unwrap();
        let row = view.invocation(last.id).unwrap();
        let agent = Activity::total(session.invocations.iter().filter_map(|s| s.agent));
        write!(out, "itl show {}{suffix}  {}  {}  {}", i+1, session.id, timestamp(last.started_ms),
               summary(&details, row, whose(store, session.id), agent.as_ref()))?;
        if !earlier.is_empty() {
            write!(out, "  · {} steps", session.invocations.len())?;
            // A later launch or command cannot supply an earlier missing start.
            if let Some(n) = earlier.iter().rposition(|s| s.gap && s.agent.is_some_and(|a| a.lost == 0)) {
                write!(out, "  · step {} recorded from the middle on", n+1)?;
            }
            // A conversation is summed up as a whole, so its last step can be the one to mention.
            let (earlier, shown) = if agent.is_some() { (&session.invocations[..], None) } else { (earlier, last.label) };
            if let Some((n, label)) = earlier.iter().enumerate().rev()
                .find_map(|(n, s)| Some((n, s.label?))).filter(|(_, label)| Some(*label) != shown)
            {
                write!(out, "  · step {} label {label:?}", n+1)?;
            }
            if let Some((n, step)) = earlier.iter().enumerate().rev()
                .find(|(_, s)| s.agent.is_none() && (s.gap || s.outcome != Some(Outcome::Exit(0))))
            {
                write!(out, "  · step {} {}", n+1, status(step.outcome, step.gap))?;
            }
        }
        if session.invocations.iter().any(|s| details.incomplete.contains(&s.id)) {
            write!(out, "  · incomplete links")?;
        } else if !session.commits.is_empty() {
            write!(out, "  · linked commits {}", session.commits.len())?;
        }
        writeln!(out)?;
    }
    Ok(())
}

// Numbers always follow the order of `itl sessions` at the selected head.
// An ID can also select an invocation in `show`. Check its type at the caller.
pub fn select(view: &itl_standard::View, selector: &str, suffix: &str) -> Result<Id> {
    if selector.len() == 32 { return Ok(selector.parse()?); }
    Ok(selector.parse::<usize>()?.checked_sub(1).and_then(|i| recent(view).nth(i))
        .ok_or_else(|| format!("unknown session number, see itl sessions{suffix}"))?.session)
}

pub fn show(store: &Store, history: crate::report::History,
            selector: Option<&str>, display: Display, historical: bool, suffix: &str, out: &mut Vec<u8>) -> Result<()> {
    let view = store.view();
    if display == Display::ListJson { return list(store, history, true, suffix, out); }
    if selector.is_none() && view.invocations().next().is_none() {
        if display == Display::ToolsJson {
            return crate::events::tools(store, history, None, out);
        }
        if suffix.is_empty() {
            writeln!(out, "Record your first session with itl run -- PROGRAM [ARGS...]")?;
        } else {
            writeln!(out, "No sessions recorded in this snapshot")?;
        }
        return Ok(());
    }
    if display == Display::List { return list(store, history, false, suffix, out); }
    let selected = select(view, selector.unwrap_or("1"), suffix)?;
    let one = view.invocation(selected);
    let session = one.map_or(selected, |row| row.session);
    view.session(session).ok_or_else(|| format!("unknown session or invocation, see itl sessions{suffix}"))?;
    if display == Display::ToolsJson {
        return crate::events::tools(store, history, Some(selected), out);
    }
    if display == Display::ToolSummary {
        return crate::events::tool_summary(store, history, selected, suffix, out);
    }
    let workflow = Workflow::read(&history.ok_or("no recorded history")?)?;
    let steps = workflow.steps.iter().map(|s| (s.invocation, s)).collect();
    let scope = if one.is_some() { "one invocation" } else { "observed processes in start order" };
    let name = whose(store, session).map(|name| name + "  ·  ").unwrap_or_default();
    writeln!(out, "session {session}  ·  {name}{scope}")?;
    let details = Details::display(store, out)?.with_activity(store)?;
    let uses = match crate::events::uses(store, selected, &workflow) {
        Err(error) if error.is::<MissingPayload>() => {
            // A missing event might close a turn or change a reaction's
            // outcome. Never present a partial chain as the current one.
            writeln!(out, "  Incomplete application history · {error}")?;
            writeln!(out, "  Tools, event references and reactions omitted · restore the private attachments")?;
            crate::events::Activity::default()
        }
        other => other?,
    };
    let list = |out: &mut Vec<u8>, id, indent: &str, title: String, refs: &References| -> io::Result<()> {
        writeln!(out, "{indent}{title}  → itl events --from {id}{suffix}")?;
        for (event, kind) in &refs.examples {
            writeln!(out, "{indent}  {kind:?}  → itl events inspect {event}{suffix}")?;
        }
        Ok(())
    };
    let references = |out: &mut Vec<u8>, id, indent: &str, scope: &str| match uses.references.get(&id) {
        Some(refs) => list(out, id, indent, format!("application references{scope} {}", refs.count), refs),
        None => Ok(()),
    };
    references(out, session, "  ", " to the session")?;
    match uses.recorded.count {
        0 => {}
        n => list(out, session, "  ", format!("{n} event{} recorded by its commands", if n == 1 { "" } else { "s" }), &uses.recorded)?,
    }
    // Later consumers and picks belong to the session view. Keep a single
    // step focused on its declared inputs and direct application activity.
    let next = if one.is_some() { HashMap::new() } else { successors(&workflow, &steps, session, &details) };
    let links = details.by_invocation();
    let write_step = |out: &mut Vec<u8>, row: &Invocation| -> io::Result<()> {
        render(out, store, &details, &steps, row, suffix)?;
        for (step, role) in next.get(&row.id).into_iter().flatten() {
            let id = step.invocation;
            if let Some(pick) = &step.pick {
                let selected = pick.winner() == Some(row.id);
                let status = if selected { "selected" } else { "candidate" };
                writeln!(out, "    {status} for pick {id}")?;
                if selected {
                    references(out, id, "      ", " to the pick")?;
                    for (child, via) in next.get(&id).into_iter().flatten() {
                        write!(out, "  ")?;
                        consumer(out, &details, child, via, suffix)?;
                    }
                }
            } else {
                consumer(out, &details, step, role, suffix)?;
            }
        }
        references(out, row.id, "    ", "")?;
        uses.turns.render(out, row.id, display == Display::Tools, suffix)?;
        for (id, link) in links.get(&row.id).into_iter().flatten().filter(|(_, l)| l.withdrawn_by.is_none()) {
            writeln!(out, "    assertion {id}  → itl why {}{suffix}", link.commit)?;
        }
        Ok(())
    };
    if let Some(row) = one {
        write_step(out, row)?;
    } else {
        let rows: Vec<_> = view.invocations().filter(|r| r.session == session).collect();
        // A long conversation can have hundreds of commands.
        let command = |row: &Invocation| !details.agents.contains_key(&row.id);
        let short = display == Display::Preview && conversation(session, view.session(session).unwrap()).is_some();
        let earlier = if short { rows.iter().filter(|row| command(row)).count().saturating_sub(10) } else { 0 };
        let mut skipped = 0;
        for row in rows {
            if skipped == earlier || !command(row) { write_step(out, row)?; continue; }
            skipped += 1;
            if skipped == earlier { writeln!(out, "  {earlier} earlier commands  → itl show {session} --tools{suffix}")?; }
        }
        for claim in view.claims().filter(|c| c.session == session && c.withdrawn_by.is_none()) {
            writeln!(out, "  whole session assertion {}  → itl why {}{suffix}", claim.id, claim.commit)?;
        }
    }
    if one.is_none() && !(uses.references.is_empty() && uses.recorded.count == 0) {
        writeln!(out, "  Follow this session’s events  → itl events --session {session}{suffix}")?;
    }
    uses.reactions.preview(out, session, one.map(|row| row.id), suffix)?;
    if let (None, Some(client)) = (one, conversation(session, view.session(session).unwrap())) {
        Shared::find(historical).show(session, client, display == Display::Tools, out)?;
    }
    if one.is_some() {
        writeln!(out, "  full session → itl show {session}{suffix}")?;
    }
    if suffix.is_empty() && (details.complete() || one.is_some_and(|row| details.complete_for(row.id))) {
        let id = one.map_or_else(|| "ID".to_owned(), |row| row.id.to_string());
        writeln!(out, "To confirm one contribution use itl link --invocation {id} REV")?;
    }
    Ok(())
}

// A whole-session assertion can grow to cover an already linked step.
// Walk starts once for both reports, independent of assertion order.
fn covered<'a>(store: &'a Store, details: &Details, commit: &Oid)
    -> impl Iterator<Item = (&'a Invocation, Vec<Id>)> + 'a
{
    let view = store.view();
    let sessions: HashSet<_> = view.contributors(commit).map(|c| c.session).collect();
    let mut scoped = HashMap::<_, Vec<_>>::new();
    for (id, invocation) in details.active(commit) {
        scoped.entry(invocation).or_default().push(id);
    }
    view.invocations().filter_map(move |row| {
        let assertions = scoped.remove(&row.id).unwrap_or_default();
        (!assertions.is_empty() || sessions.contains(&row.session)).then_some((row, assertions))
    })
}

// Keep all assertions, including withdrawn ones, independent of active steps.
fn contributions<'a>(store: &Store, details: &Details, commit: &'a Oid, head: Option<&'a str>,
                     rows: impl Iterator<Item = (&'a Invocation, &'a Step)>,
                     turns: Option<&'a Turns>, named: Vec<Mention<'a>>, shared: Option<Told>) -> impl Serialize + 'a {
    use serde_json::{json, Value};
    // Serialize the selected turns directly, without copying their calls
    // into a second JSON tree. Plain reports keep the original fields.
    #[derive(Serialize)]
    struct Entry<'a> {
        #[serde(flatten)]
        process: Value,
        #[serde(flatten)]
        tools: Option<ToolDetails<'a>>,
    }
    #[derive(Serialize)]
    struct Report<'a> {
        assertions: Vec<Value>,
        commit: &'a Oid,
        head: Option<&'a str>,
        invocations: Vec<Entry<'a>>,
        /// The recorded sessions that the commit's message names, if there are any.
        #[serde(skip_serializing_if = "Vec::is_empty")]
        named: Vec<Mention<'a>>,
        schema: &'static str,
        /// How the commit came to land, if the repository has a shared journal.
        #[serde(skip_serializing_if = "Option::is_none")]
        shared: Option<Told>,
    }
    let view = store.view();
    let mut assertions = Vec::new();
    for claim in view.claims().filter(|c| &c.commit == commit) {
        assertions.push(json!({"id": claim.id, "source": claim.source, "scope": "session",
            "session": claim.session, "withdrawn_by": claim.withdrawn_by}));
    }
    for (id, link) in details.links.iter().filter(|(_, link)| &link.commit == commit) {
        assertions.push(json!({"id": id, "source": "Operator", "scope": "invocation",
            "session": link.session, "invocation": link.invocation, "withdrawn_by": link.withdrawn_by}));
    }
    let invocations = rows
        .map(|(row, step)| {
            let process = json!({"id": row.id, "session": row.session, "started_ms": row.at_ms, "base": row.base,
                "client": view.session(row.session).unwrap().client, "label": details.labels.get(&row.id),
                "outcome": row.outcome, "gap": row.gap, "instructions": row.instructions.map(itl_engine::digest_hex),
                "context": step.context, "conversation": step.conversation, "files": step.inputs,
                "output": step.output.map(itl_engine::digest_hex)});
            Entry { process, tools: turns.map(|t| t.details(row.id)) }
        }).collect();
    Report { schema: "itl-contributions/v1", commit, head, assertions, invocations, named, shared }
}

pub enum Search<'a> {
    File(&'a str),
    Changed,
}

type Pin = [u8; 32];

pub struct FileLookup {
    title: String,
    // Only a changed-file lookup needs a separate group of paths per
    // parent and digest. A literal file has one title for all parents.
    files: HashMap<Oid, HashMap<Pin, Vec<PathBuf>>>,
}

impl Search<'_> {
    pub fn lookup(self, root: &Path, commit: &itl_adapters::Commit) -> Result<FileLookup> {
        use crate::capture::LIMIT;
        use itl_adapters::git;
        let mut files = HashMap::<_, HashMap<_, Vec<_>>>::new();
        let title = match self {
            Self::File(path) => {
                let pin = itl_engine::sha256(&git::file(root, &commit.id, path, LIMIT)?);
                for parent in &commit.parents {
                    files.entry(Oid::try_from(parent.clone())?).or_default().insert(pin, vec![]);
                }
                format!("Possible contributions for {path:?} from the repository root  ·  SHA-256 {}", itl_engine::digest_hex(pin))
            }
            Self::Changed => {
                let mut compared = 0;
                let mut large = 0;
                for file in git::changed_files(root, commit, LIMIT, itl_engine::sha256)? {
                    if let Some(pin) = file.fingerprint {
                        files.entry(Oid::try_from(file.parent)?).or_default().entry(pin).or_default().push(file.path);
                        compared += 1;
                    } else {
                        large += 1;
                    }
                }
                format!("Possible contributions from changed files  ·  {compared} path comparisons  ·  {large} over 1 MiB skipped")
            }
        };
        Ok(FileLookup { title, files })
    }
}

pub enum Why {
    Contributions { json: bool, tools: bool },
    Suggestions(FileLookup),
}

pub fn why(store: &Store, history: crate::report::History, commit: &Oid,
           display: Why, shared: &Shared, suffix: &str, out: &mut Vec<u8>) -> Result<bool> {
    let view = store.view();
    let (steps, head) = match history {
        Some(history) => {
            let workflow = Workflow::read(&history)?;
            (workflow.steps, Some(workflow.revision))
        }
        None => (vec![], None),
    };
    let steps: HashMap<_, _> = steps.iter().map(|s| (s.invocation, s)).collect();
    let json = matches!(display, Why::Contributions { json: true, .. });
    let details = if json {
        Details::read(store)?
    } else {
        writeln!(out, "commit {commit}")?;
        Details::display(store, out)?.with_activity(store)?
    };
    let rows: Vec<_> = covered(store, &details, commit).collect();
    let turns = if matches!(display, Why::Contributions { tools: true, .. }) && !rows.is_empty() {
        let ids: HashSet<_> = rows.iter().map(|(r, _)| r.id).collect();
        match Turns::read(store, |r| ids.contains(&r.id)) {
            Err(e) if !json && e.is::<MissingPayload>() => {
                writeln!(out, "  Incomplete application history · {e}")?;
                writeln!(out, "  Tools omitted · restore the private attachments")?;
                None
            }
            result => Some(result?),
        }
    } else { None };
    // An earlier or a saved history does without Git.
    let named = if suffix.is_empty() { named::behind(store, commit)? } else { vec![] };
    if json {
        let selected = rows.into_iter().map(|(row, _)| (row, steps[&row.id]));
        let named = named.iter().map(|named| named.report()).collect();
        let story = shared.report(commit);
        let known = matches!(&story, Some(Told::Events { events, more }) if !events.is_empty() || *more > 0);
        let report = contributions(store, &details, commit, head.as_deref(), selected, turns.as_ref(), named, story);
        serde_json::to_writer(&mut *out, &report)?;
        writeln!(out)?;
        return Ok(known);
    }
    let mut found = false;
    for session in &named { session.write(commit, out)?; }
    for claim in view.contributors(commit) {
        found = true;
        // itl withdraw only takes back the user's links. Name the source of any other.
        let source = if claim.source == Source::Operator { String::new() } else { format!("{:?} ", claim.source) };
        writeln!(out, "  {source}assertion {}  session {}  including later work", claim.id, claim.session)?;
        writeln!(out, "    → itl show {}{suffix}", claim.session)?;
    }
    for (row, assertions) in rows {
        found = true;
        if assertions.is_empty() {
            writeln!(out, "  covered by session {}  → itl show {}{suffix}", row.session, row.id)?;
        }
        for id in assertions {
            writeln!(out, "  assertion {id}  one invocation  session {}  → itl show {}{suffix}", row.session, row.id)?;
        }
        render(out, store, &details, &steps, row, suffix)?;
        if let Some(turns) = &turns { turns.render(out, row.id, true, suffix)?; }
    }
    for (id, link) in details.links.iter().filter(|(_, l)| &l.commit == commit && l.withdrawn_by.is_some()) {
        writeln!(out, "  withdrawn assertion {id}  one invocation  session {}", link.session)?;
    }
    if !details.complete() && !found {
        writeln!(out, "no active links among the available assertions")?;
    } else if !found && !named.is_empty() {
        // The message already says where to look. Nobody has linked anything.
    } else if !suffix.is_empty() {
        if !found { writeln!(out, "no active session evidence  ·  inspect itl sessions{suffix}")?; }
    } else if !found { writeln!(out, "no active session evidence  ·  inspect itl sessions before linking a step")?; }
    else { writeln!(out, "Take back a link with itl withdraw ASSERTION")?; }
    for claim in view.claims().filter(|claim| &claim.commit == commit && claim.withdrawn_by.is_some()) {
        writeln!(out, "  withdrawn assertion {}  whole session {}", claim.id, claim.session)?;
    }
    if found && details.complete() {
        writeln!(out, "Events linked to this commit, if any  → itl events --commit {commit}{suffix}")?;
        writeln!(out, "Reactions to them, if any  → itl events reactions --commit {commit}{suffix}")?;
    }
    if let Why::Suggestions(file) = display {
        // Compare only against outputs observed on a parent. A later step
        // started on this very commit can see identical bytes by construction.
        // Suppress both existing assertions and ones the operator withdrew.
        let covered: HashSet<_> = view.claims().filter(|c| &c.commit == commit).map(|c| c.session).collect();
        let linked: HashSet<_> = details.links.values().filter(|l| &l.commit == commit).map(|l| l.invocation).collect();
        writeln!(out, "{}", file.title)?;
        let mut matches = BTreeMap::<_, Vec<_>>::new();
        for row in view.invocations() {
            if details.incomplete.contains(&row.id) || covered.contains(&row.session)
                || linked.contains(&row.id) {
                continue;
            }
            let (Some(base), Some(pin)) = (&row.base, steps[&row.id].output) else { continue; };
            if let Some(paths) = file.files.get(base).and_then(|pins| pins.get(&pin)) {
                let group = if paths.is_empty() { None } else { Some((base, pin)) };
                matches.entry(group).or_default().push(row);
            }
        }
        if matches.is_empty() && !details.complete() {
            writeln!(out, "  No new matches among steps with complete details")?;
        } else if matches.is_empty() {
            writeln!(out, "  No new matches among steps started on a parent of this commit")?;
            writeln!(out, "  To record a future output use itl run --output FILE -- PROGRAM")?;
        } else {
            writeln!(out, "  Output bytes match. The file may have existed before the command. Check each step before linking.")?;
            if matches.len() > 1 || matches.values().any(|rows| rows.len() > 1) {
                writeln!(out, "  To confirm several reviewed steps together, repeat --invocation ID before the commit.")?;
            }
        }
        for (key, rows) in matches {
            if let Some((base, pin)) = key {
                writeln!(out, "  changed since {base}  ·  SHA-256 {}", itl_engine::digest_hex(pin))?;
                for path in &file.files[base][&pin] { writeln!(out, "    {path:?}")?; }
            }
            for row in rows {
                writeln!(out, "  session {}  {}  → itl show {}", row.session, process(store, &details, row), row.id)?;
                writeln!(out, "    To confirm → itl link --invocation {} {commit}", row.id)?;
            }
        }
    } else if suffix.is_empty() && !found && named.is_empty() && details.complete() {
        writeln!(out, "Compare recorded outputs with itl why {commit} --changed or select one file with --file PATH")?;
    }
    shared.why(store, commit, out)
}

#[test]
fn a_commit_report_names_the_source_of_a_link_that_the_user_did_not_make() {
    use itl_engine::{journal::{simulation::Memory, Journal}, Event};
    use itl_standard::{Agent, Archive, Fact, Record};

    let commit = Oid::try_from("a".repeat(40)).unwrap();
    let link = |id, source| Record::new(Id(id), source, Fact::Linked { session: Id(2), commit: commit.clone() });
    let rows = [
        Record::new(Id(2), Source::Harness, Fact::Session { agent: Agent { id: Id(1), client: Client::Other } }),
        Record::new(Id(3), Source::Git, Fact::Observed { commit: commit.clone(), parents: vec![] }),
        link(4, Source::Operator), link(5, Source::Harness),
    ];
    let tmp = tempfile::tempdir().unwrap();
    let path = tmp.path().join("trace");
    let log = Journal::create(Memory::default(), Archive::identity("trace"), Archive).unwrap();
    let (log, _) = log.commit(0, &rows.map(|input| Event { run: 0, input })).unwrap();
    Store::save_simulation(&path, &log).unwrap();

    let mut out = vec![];
    let display = Why::Contributions { json: false, tools: false };
    why(&Store::offline(path).unwrap(), None, &commit, display, &Shared::Absent, "", &mut out).unwrap();
    let text = String::from_utf8(out).unwrap();
    assert!(text.contains(&format!("\n  assertion {}  ", Id(4))), "{text}");
    assert!(text.contains(&format!("\n  Harness assertion {}  ", Id(5))), "{text}");
}
