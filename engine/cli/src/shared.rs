//! What the journal that all checkouts of a repository share adds to a view of this one: how a commit came to land,
//! and what a session asked for or decided there. It comes last and never costs the rest of the view.
use crate::{events::hooks::{self, session, Client, CLIENTS}, report::offline, sessions::timestamp, Result};
use itl_local::{agents::checkout, mentions_in, work::{self, Trouble}, Store};
use itl_standard::{Id, Oid};
use itl_work::{Actor, Basis, Draft, Failed, Fault, Filter, Input, Kind, Reason, Role, Shown, Who};
use serde::Serialize;
use std::{collections::{BTreeMap, HashMap, HashSet}, env, io::{self, Write}};

pub enum Shared {
    /// Most repositories have none. Then there is nothing to say about it.
    Absent,
    /// It has no state that goes with an earlier or a saved history.
    LeftOut,
    Unusable(String),
    Here(work::Shared),
}

/// Some of its events in their order, and what is declared about them.
#[derive(Default)]
struct Told { events: Vec<Shown>, kinds: Vec<Kind>, more: usize }

/// What `itl why --json` has of it.
#[derive(Serialize)]
#[serde(untagged)]
pub enum Report {
    /// The events as `itl work show` prints them, and how many more only name the commit.
    Events { events: Vec<Entry>, more: usize },
    Error { error: String },
}

#[derive(Serialize)]
pub struct Entry {
    #[serde(flatten)]
    shown: Shown,
    /// The actor's session, as `itl show` takes it.
    session: Option<Id>,
}

type Asked<T> = std::result::Result<T, Fault<Trouble>>;
type Present<'a> = Draft<&'a work::View>;

fn having(draft: &Present, keys: &[(&str, &str)]) -> Asked<Vec<Shown>> {
    let keys = keys.iter().map(|(name, value)| ((*name).to_owned(), (*value).to_owned())).collect();
    draft.list(&Filter { keys, limit: usize::MAX, ..Filter::default() })
}

fn declared<'a>(kinds: &'a [Kind], shown: &Shown) -> Option<&'a Kind> {
    kinds.iter().find(|kind| kind.kind == shown.event.kind && kind.version == shown.event.version)
}

/// From each event that names the commit back to the requests behind it, then on to all that came of these. Both stay
/// with one item, such as one landing. So a page that was made after several landings does not bring in the others.
fn story(draft: &Present, commit: &str) -> Asked<Told> {
    let named = match having(draft, &[("commit", commit)]) {
        // No kind here has a commit.
        Err(Fault::Refused(Reason::Undeclared, _)) => return Ok(Told::default()),
        named => named?,
    };
    let (kinds, numbers) = (draft.kinds()?, named.iter().map(|shown| shown.seq).collect::<Vec<_>>());
    let (mut todo, mut seen, mut asked) = (named, HashSet::new(), Vec::new());
    while let Some(shown) = todo.pop() {
        if !seen.insert(shown.seq) { continue; }
        for input in &shown.event.inputs {
            let Input::Here(id) = input else { continue };
            todo.extend(draft.show(id)?.filter(|earlier| earlier.event.item == shown.event.item));
        }
        if declared(&kinds, &shown).is_some_and(|kind| kind.role == Role::Input) { asked.push(shown); }
    }
    let mut events = BTreeMap::new();
    while let Some(shown) = asked.pop() {
        if events.contains_key(&shown.seq) { continue; }
        // The input index includes references into other journals under the same bare ID.
        let next = having(draft, &[("input", &shown.event.id), ("item", &shown.event.item)])?;
        asked.extend(next.into_iter().filter(|row| row.event.inputs.iter().any(|input|
            matches!(input, Input::Here(id) if id == &shown.event.id))));
        events.insert(shown.seq, shown);
    }
    let more = numbers.iter().filter(|number| !events.contains_key(number)).count();
    Ok(Told { events: events.into_values().collect(), kinds, more })
}

/// What an agent did. A session cannot be turned back into the client's ID, so make the session of each ID there is.
fn deeds(draft: &Present, client: &Client, wanted: Id) -> Asked<Told> {
    let Some(id) = draft.actors()?.into_iter().find(|id| session(client.name, id) == wanted) else { return Ok(Told::default()) };
    let mut events = having(draft, &[("actor", &id)])?;
    // The actor index fixes the ID, but different clients and services can share it.
    events.retain(|shown| shown.event.actor.kind == Who::Agent
        && shown.event.actor.client.as_deref().is_none_or(|name| name == client.name));
    Ok(Told { events, kinds: draft.kinds()?, more: 0 })
}

/// The session of an agent. If its client is not known, it can be one of several.
pub(crate) fn sessions(actor: &Actor) -> Vec<Id> {
    let Actor { kind: Who::Agent, client, id: Some(id), .. } = actor else { return vec![] };
    CLIENTS.iter().filter(|one| client.as_ref().is_none_or(|name| name == one.name)).map(|one| session(one.name, id)).collect()
}

/// Events and the exact shared position observed in the same indexed read.
#[derive(Default)]
pub(crate) struct Snapshot {
    pub id: String,
    pub head: String,
    pub count: u64,
    pub end: u64,
    pub events: Vec<Shown>,
    pub more: usize,
}

pub(crate) fn snapshot<T>(root: &std::path::Path, commit: &Oid, extra: impl FnOnce(&Present, &work::View, &str) -> T) -> Result<Option<(Snapshot, T)>> {
    let shared = match Shared::at(root, false) {
        Shared::Here(shared) => shared,
        Shared::Absent => return Ok(None),
        _ => return Err("shared history unavailable".into()),
    };
    let (answer, _) = shared.read(|draft, view| {
        let Told { events, more, .. } = story(draft, &commit.to_string())?;
        let snapshot = Snapshot { id: shared.id().to_owned(), head: view.head().to_owned(), count: view.count(), end: view.end(), events, more };
        Ok((snapshot, extra(draft, view, shared.id())))
    }).map_err(|error| Trouble::from(error.fault))?;
    Ok(Some(answer))
}

impl Shared {
    /// The journal of the repository around this folder.
    pub fn find(historical: bool) -> Self {
        let Ok(here) = env::current_dir() else { return Self::Absent };
        Self::at(&here, historical)
    }

    fn at(here: &std::path::Path, historical: bool) -> Self {
        // `itl work init` leaves this file. Without it nobody has set up a journal.
        let Ok((_, git)) = checkout(here) else { return Self::Absent };
        if let Err(error) = git.join("itl/repository").symlink_metadata() {
            if error.kind() == io::ErrorKind::NotFound { return Self::Absent; }
            if !historical { return Self::Unusable(error.to_string()); }
        }
        if historical { return Self::LeftOut; }
        work::Shared::find(here).map_or_else(|why| Self::Unusable(why.to_string()), Self::Here)
    }

    /// None if this view has nothing to do with it.
    fn ask(&self, ask: impl Fn(&Present) -> Asked<Told>) -> Option<std::result::Result<Told, String>> {
        let answer = match self {
            Self::Absent | Self::LeftOut => return None,
            Self::Unusable(why) => Err(why.clone()),
            Self::Here(shared) => shared.read(|draft, _| ask(draft)).map_err(|Failed { fault, .. }| Trouble::from(fault).to_string()),
        };
        Some(answer.map_err(|why| format!("cannot read the shared journal ({why})")).map(|(told, warning)| {
            if let Some(warning) = warning { eprintln!("itl: warning: {warning}"); }
            told
        }))
    }

    /// How a commit came to land, for a program. A report about an earlier moment stays the same for good, so it has nothing of this.
    pub fn report(&self, commit: &Oid) -> Option<Report> {
        Some(match self.ask(|draft| story(draft, &commit.to_string()))? {
            Err(error) => Report::Error { error },
            Ok(Told { events, more, .. }) => Report::Events {
                more, events: events.into_iter().map(|shown| {
                    let session = match sessions(&shown.event.actor)[..] { [one] => Some(one), _ => None };
                    Entry { shown, session }
                }).collect(),
            },
        })
    }

    /// How a commit came to land: who asked, in which session, and what came of it.
    pub fn why(&self, store: &Store, commit: &Oid, out: &mut Vec<u8>) -> Result<bool> {
        let Some(Told { events, kinds, more }) = self.told(out, |draft| story(draft, &commit.to_string()))? else { return Ok(false) };
        if events.is_empty() && more == 0 { return Ok(false); }
        writeln!(out, "In the shared journal")?;
        let mut leads = Leads::find(store, &events);
        for shown in &events {
            write_event(out, "  ", shown, &kinds, false)?;
            leads.write(out, shown)?;
        }
        match more {
            0 => {}
            1 => writeln!(out, "  1 more event names this commit  → itl work list --key commit={commit}")?,
            _ => writeln!(out, "  {more} more events name this commit  → itl work list --key commit={commit}")?,
        }
        Ok(true)
    }

    /// What a conversation asked for or decided, the ten latest events or all.
    pub fn show(&self, wanted: Id, client: &Client, all: bool, out: &mut Vec<u8>) -> Result<()> {
        let Some(Told { events, kinds, .. }) = self.told(out, |draft| deeds(draft, client, wanted))? else { return Ok(()) };
        if events.is_empty() { return Ok(()); }
        writeln!(out, "  In the shared journal")?;
        let earlier = if all { 0 } else { events.len().saturating_sub(10) };
        if earlier > 0 { writeln!(out, "    {earlier} earlier events  → itl show {wanted} --tools")?; }
        for shown in &events[earlier..] { write_event(out, "    ", shown, &kinds, true)?; }
        Ok(())
    }

    fn told(&self, out: &mut Vec<u8>, ask: impl Fn(&Present) -> Asked<Told>) -> io::Result<Option<Told>> {
        if matches!(self, Self::LeftOut) {
            writeln!(out, "The shared journal is left out, because it has no state that goes with --at or --offline")?;
        }
        match self.ask(ask).transpose() {
            Ok(told) => Ok(told),
            Err(why) => { writeln!(out, "itl {why}")?; Ok(None) }
        }
    }
}

/// An ID for a shell. Whoever recorded an event could choose almost any.
fn typed(id: &str) -> String {
    if id.bytes().all(|b| b.is_ascii_alphanumeric() || b"-_./:=@+,".contains(&b)) {
        return if id.starts_with('-') { format!("-- {id}") } else { id.to_owned() };
    }
    format!("-- '{}'", id.replace('\'', "'\\''"))
}

/// When it happened and what it means, then the commit that it names and each fact that is one of a few words, such as why a
/// request was refused.
fn write_event(out: &mut Vec<u8>, indent: &str, shown: &Shown, kinds: &[Kind], follow: bool) -> io::Result<()> {
    let Shown { event, recorded, .. } = shown;
    let when = event.occurred.as_ref().map_or_else(|| format!("recorded {}", timestamp(recorded.at)), |at| at.replace('T', " ").replace('Z', " UTC"));
    let kind = declared(kinds, shown);
    let says = kind.and_then(|kind| kind.says.as_ref()).map(|says| format!("  {says}")).unwrap_or_default();
    let uncertain = if follow && event.actor.client.is_none() { "  (possible match, client not recorded)" } else { "" };
    writeln!(out, "{indent}{when}  {}{says}{uncertain}  → itl work show {}", event.kind, typed(&event.id))?;
    let Some(kind) = kind else { return Ok(()) };
    let data = event.data.value();
    // A project can also declare a key named commit for a value of another type.
    if let Some(commit) = kind.keys.get("commit").and_then(|fact| data[fact].as_str())
        .and_then(|value| Oid::try_from(value.to_owned()).ok()) {
        writeln!(out, "{indent}  commit {commit}{}", if follow { format!("  → itl why {commit}") } else { String::new() })?;
    }
    for (fact, _) in kind.facts.iter().chain(&kind.optional).filter(|(_, words)| words.value().is_array()) {
        if let Some(word) = data[fact].as_str() { writeln!(out, "{indent}  {fact} {word}")?; }
    }
    Ok(())
}

/// The call belongs to the recorder. A service can record an agent's work.
pub(crate) fn native_call(shown: &Shown) -> Option<(&str, Id, Id)> {
    let Actor { kind: Who::Agent, client: Some(name), id: Some(id), known: Some(Basis::Session) } = &shown.recorded.by
        else { return None };
    Some((name, session(name, id), shown.recorded.call.as_ref()?.id.parse().ok()?))
}

fn wanted(events: &[Shown]) -> HashMap<Id, (&str, HashSet<Id>)> {
    let mut wanted = HashMap::new();
    for (name, session, call) in events.iter().filter_map(native_call) {
        wanted.entry(session).or_insert_with(|| (name, HashSet::new())).1.insert(call);
    }
    wanted
}

pub(crate) fn pending_in(root: &std::path::Path, targets: &BTreeMap<(Id, Id), String>, streams: &[String]) -> hooks::Pending {
    if targets.is_empty() { return hooks::Pending::default(); }
    let mut wanted = HashMap::new();
    for (&(session, call), name) in targets {
        wanted.entry(session).or_insert_with(|| (name.as_str(), HashSet::new())).1.insert(call);
    }
    hooks::Queues::registered(root, streams).pending(&wanted)
}

/// Other checkouts of this repository can have a durable record or just a
/// pending start. The latter has no command that can open it yet.
struct Leads {
    commands: HashMap<Target, Vec<String>>,
    searched: String,
    waiting: HashSet<(Id, Id)>,
}

/// An invocation ID can be chosen by the caller. The ID alone cannot establish a session or a call.
#[derive(Clone, Copy, Eq, Hash, PartialEq)]
enum Target { Session(Id), Call(Id) }

impl Target {
    fn id(self) -> Id { match self { Self::Session(id) | Self::Call(id) => id } }
}

impl Leads {
    fn look(store: &Store, targets: &HashSet<Target>, suffix: &str, found: &mut HashMap<Target, Vec<(bool, String)>>) {
        let view = store.view();
        let ids = targets.iter().map(|target| target.id()).filter(|&id| view.record(id).is_some()).collect::<HashSet<_>>();
        if ids.is_empty() { return; }
        let (sessions, calls) = hooks::recorded(store, &ids);
        for &target in targets {
            let (command, ran) = match target {
                Target::Session(id) if view.session(id).and_then(|a| hooks::conversation(id, a)).is_some() =>
                    ("itl show", sessions.contains(&id)),
                Target::Call(id) if view.invocation(id).is_some() => ("itl show", true),
                Target::Call(id) if calls.contains(&id) => ("itl events inspect", true),
                _ => continue,
            };
            found.entry(target).or_default().push((ran, format!("{command} {}{suffix}", target.id())));
        }
    }

    fn find(store: &Store, events: &[Shown]) -> Self {
        let mut targets: HashSet<_> = events.iter().flat_map(|shown| {
            let call = shown.recorded.call.iter().filter_map(|call| call.id.parse().ok()).map(Target::Call);
            sessions(&shown.event.actor).into_iter().chain(sessions(&shown.recorded.by)).map(Target::Session).chain(call)
        }).collect();
        // Nothing is known of an ID with an empty list.
        let mut found = targets.iter().map(|&target| (target, vec![])).collect();
        Self::look(store, &targets, "", &mut found);
        targets.retain(|target| !found[target].iter().any(|(ran, _)| *ran));
        let mut searched = String::new();
        let mut pending = hooks::Pending::default();
        if !targets.is_empty() {
            let ids: Vec<_> = targets.iter().map(|target| target.id()).collect();
            searched = match env::current_dir().map_err(Into::into).and_then(|here| {
                let queues = hooks::Queues::discover(&here);
                pending = queues.pending(&wanted(events));
                mentions_in(queues.journals(), &ids)
            }) {
                Ok((count, journals)) => {
                    for dir in journals.into_iter().filter(|dir| dir != store.path()) {
                        let Ok(other) = Store::offline(dir) else { continue };
                        Self::look(&other, &targets, &offline(&other), &mut found);
                    }
                    if pending.partial { "could not check all hook queues".to_owned() }
                    else { format!("none of the {count} journals here has it so far") }
                }
                Err(why) => format!("cannot search the journals here ({why})"),
            };
        }
        let commands = found.into_iter().map(|(id, leads)| {
            let ran = leads.iter().any(|(ran, _)| *ran);
            (id, leads.into_iter().filter(|(here, _)| *here || !ran).map(|(_, command)| command).collect())
        }).collect();
        let waiting = pending.calls.into_iter().map(|(session, call, _)| (session, call)).collect();
        Self { commands, searched, waiting }
    }

    /// Who did it, and from which command. What opens a session or a command comes with its first mention.
    fn write(&mut self, out: &mut Vec<u8>, shown: &Shown) -> io::Result<()> {
        let Shown { event, recorded, .. } = shown;
        let waiting = native_call(shown).is_some_and(|(_, session, call)| self.waiting.remove(&(session, call)));
        let mut open = |target| self.commands.remove(&target).map(|all| all.iter().map(|command| format!("  → {command}")).collect::<String>());
        let command = recorded.call.iter().filter_map(|call| open(Target::Call(call.id.parse().ok()?))).find(|text| !text.is_empty());
        let mut by = |how: &str, actor: &Actor| {
            let ids = sessions(actor);
            let session = if let [id] = ids[..] { format!(" in session {id}") } else { String::new() };
            let queued = self.waiting.iter().any(|(session, _)| ids.contains(session));
            let texts: Vec<_> = ids.into_iter().map(Target::Session).filter_map(&mut open).collect();
            let nowhere = !waiting && !queued && command.is_none() && !texts.is_empty() && texts.iter().all(String::is_empty);
            let text = if nowhere { format!("  ·  {}", self.searched) } else { texts.concat() };
            writeln!(out, "    {how} {}{session}{text}", name(actor))
        };
        by("by", &event.actor)?;
        if recorded.by != event.actor { by("recorded by", &recorded.by)?; }
        if let Some(command) = command { writeln!(out, "    from this command{command}")?; }
        else if waiting { writeln!(out, "    tool call pending in a hook queue")?; }
        Ok(())
    }
}

fn name(actor: &Actor) -> String {
    let client = |name: &String| CLIENTS.iter().find(|one| one.name == name).map_or_else(|| name.clone(), |one| one.title.to_owned());
    let who = match &actor.kind {
        Who::Agent => actor.client.as_ref().map_or_else(|| "an agent".to_owned(), client),
        Who::Service => format!("service {}", actor.id.as_deref().unwrap_or("without a name")),
        Who::Person => "a person".to_owned(),
        Who::Unknown => "somebody unknown".to_owned(),
        Who::Later(kind) => kind.clone(),
    };
    // Nobody checked it. That is normal for a service, and worth knowing about an agent.
    if actor.kind == Who::Agent && actor.known != Some(Basis::Session) { format!("{who} (as stated)") } else { who }
}
