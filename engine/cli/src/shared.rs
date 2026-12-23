//! What the journal that all checkouts of a repository share adds to a view of this one: how a commit came to land,
//! and what a session asked for or decided there. It comes last and never costs the rest of the view.
use crate::{events::hooks::{session, Client, CLIENTS}, report::offline, sessions::timestamp, Result};
use itl_local::{agents::checkout, mentions, work::{self, Trouble}, Store};
use itl_standard::{Id, Oid, View};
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
        asked.extend(having(draft, &[("input", &shown.event.id), ("item", &shown.event.item)])?);
        events.insert(shown.seq, shown);
    }
    let more = numbers.iter().filter(|number| !events.contains_key(number)).count();
    Ok(Told { events: events.into_values().collect(), kinds, more })
}

/// What an agent did. A session cannot be turned back into the client's ID, so make the session of each ID there is.
fn deeds(draft: &Present, client: &Client, wanted: Id) -> Asked<Told> {
    let Some(id) = draft.actors()?.into_iter().find(|id| session(client.name, id) == wanted) else { return Ok(Told::default()) };
    let mut events = having(draft, &[("actor", &id)])?;
    events.retain(|shown| sessions(&shown.event.actor).contains(&wanted));
    Ok(Told { events, kinds: draft.kinds()?, more: 0 })
}

/// The session of an agent. If its client is not known, it can be one of several.
fn sessions(actor: &Actor) -> Vec<Id> {
    let Actor { kind: Who::Agent, client, id: Some(id), .. } = actor else { return vec![] };
    CLIENTS.iter().filter(|one| client.as_ref().is_none_or(|name| name == one.name)).map(|one| session(one.name, id)).collect()
}

impl Shared {
    /// The journal of the repository around this folder.
    pub fn find(historical: bool) -> Self {
        let Ok(here) = env::current_dir() else { return Self::Absent };
        // `itl work init` leaves this file. Without it nobody has set up a journal.
        if !checkout(&here).is_ok_and(|(_, git)| git.join("itl/repository").symlink_metadata().is_ok()) { return Self::Absent; }
        if historical { return Self::LeftOut; }
        work::Shared::find(&here).map_or_else(|why| Self::Unusable(why.to_string()), Self::Here)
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
    pub fn why(&self, store: &Store, commit: &Oid, out: &mut Vec<u8>) -> Result<()> {
        let Some(Told { events, kinds, more }) = self.told(out, |draft| story(draft, &commit.to_string()))? else { return Ok(()) };
        if events.is_empty() && more == 0 { return Ok(()); }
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
        Ok(())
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
    writeln!(out, "{indent}{when}  {}{says}  → itl work show {}", event.kind, typed(&event.id))?;
    let Some(kind) = kind else { return Ok(()) };
    let data = event.data.value();
    if let Some(commit) = kind.keys.get("commit").and_then(|fact| data[fact].as_str()) {
        writeln!(out, "{indent}  commit {commit}{}", if follow { format!("  → itl why {commit}") } else { String::new() })?;
    }
    for (fact, _) in kind.facts.iter().chain(&kind.optional).filter(|(_, words)| words.value().is_array()) {
        if let Some(word) = data[fact].as_str() { writeln!(out, "{indent}  {fact} {word}")?; }
    }
    Ok(())
}

/// How to open the sessions and calls behind some events. Nothing says which checkout recorded one, so this looks into the
/// journals of all, unless it is here.
struct Leads { commands: HashMap<Id, Vec<String>>, searched: String }

/// The command that opens this ID, and whether it ran in this checkout. A session can also be here only because one of
/// its commands recorded something.
fn opens(view: &View, id: Id) -> Option<(&'static str, bool)> {
    if view.session(id).is_some() { return Some(("itl show", view.invocations().any(|row| row.session == id))); }
    if view.invocation(id).is_some() { return Some(("itl show", true)); }
    view.record(id).map(|_| ("itl events inspect", true))
}

impl Leads {
    fn find(store: &Store, events: &[Shown]) -> Self {
        let ids: HashSet<_> = events.iter().flat_map(|shown| {
            let call = shown.recorded.call.iter().filter_map(|call| call.id.parse().ok());
            sessions(&shown.event.actor).into_iter().chain(sessions(&shown.recorded.by)).chain(call)
        }).collect();
        // Nothing is known of an ID with an empty list.
        let mut found: HashMap<_, Vec<_>> = ids.iter().map(|id| (*id, vec![])).collect();
        let mut look = |view: &View, id: Id, suffix: &str| if let Some((command, ran)) = opens(view, id) {
            found.entry(id).or_default().push((ran, format!("{command} {id}{suffix}")));
        };
        for &id in &ids { look(store.view(), id, ""); }
        let elsewhere: Vec<_> = ids.into_iter().filter(|id| !opens(store.view(), *id).is_some_and(|(_, ran)| ran)).collect();
        let mut searched = String::new();
        if !elsewhere.is_empty() {
            searched = match env::current_dir().map_err(Into::into).and_then(|here| mentions(&here, &elsewhere)) {
                Ok((count, journals)) => {
                    for dir in journals.into_iter().filter(|dir| dir != store.path()) {
                        let Ok(other) = Store::offline(dir) else { continue };
                        for &id in &elsewhere { look(other.view(), id, &offline(&other)); }
                    }
                    format!("none of the {count} journals here has it so far")
                }
                Err(why) => format!("cannot search the journals here ({why})"),
            };
        }
        let commands = found.into_iter().map(|(id, leads)| {
            let ran = leads.iter().any(|(ran, _)| *ran);
            (id, leads.into_iter().filter(|(here, _)| *here || !ran).map(|(_, command)| command).collect())
        }).collect();
        Self { commands, searched }
    }

    /// Who did it, and from which command. What opens a session or a command comes with its first mention.
    fn write(&mut self, out: &mut Vec<u8>, Shown { event, recorded, .. }: &Shown) -> io::Result<()> {
        let mut open = |id: Id| self.commands.remove(&id).map(|all| all.iter().map(|command| format!("  → {command}")).collect::<String>());
        let command = recorded.call.iter().filter_map(|call| open(call.id.parse().ok()?)).find(|text| !text.is_empty());
        let mut by = |how: &str, actor: &Actor| {
            let ids = sessions(actor);
            let session = if let [id] = ids[..] { format!(" in session {id}") } else { String::new() };
            let texts: Vec<_> = ids.into_iter().filter_map(&mut open).collect();
            let nowhere = command.is_none() && !texts.is_empty() && texts.iter().all(String::is_empty);
            let text = if nowhere { format!("  ·  {}", self.searched) } else { texts.concat() };
            writeln!(out, "    {how} {}{session}{text}", name(actor))
        };
        by("by", &event.actor)?;
        if recorded.by != event.actor { by("recorded by", &recorded.by)?; }
        if let Some(command) = command { writeln!(out, "    from this command{command}")?; }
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
