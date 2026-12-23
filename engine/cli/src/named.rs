//! The sessions that a commit's message names. An agent, or a tool that commits for it, can put the client's ID of the
//! conversation there, or the one that `itl agents session` prints, for example in a trailer. Nobody has to say which
//! word it is, because only a conversation that was recorded on this machine has such an ID.
use crate::{events::hooks::{self, Client, During, CLIENTS}, report::offline, sessions::timestamp, Result};
use itl_adapters::{git::{self, Message}, Commit};
use itl_local::{mentions, Store};
use itl_standard::{Id, Oid};
use serde::Serialize;
use std::{collections::{HashMap, HashSet}, env, io::{self, Write}, path::Path, rc::Rc};

/// A merge can bring in a whole history.
const COMMITS: usize = 1000;

pub struct Named {
    session: Id,
    client: &'static Client,
    /// The commits whose messages name it.
    commits: Vec<String>,
    /// When the first of these was made.
    seconds: u64,
    /// The journal of the checkout that recorded it, if it was not this one.
    other: Option<Rc<Store>>,
}

/// What `itl why --json` has of it.
#[derive(Serialize)]
pub struct Report<'a> {
    session: Id,
    client: &'a str,
    commits: &'a [String],
    #[serde(skip_serializing_if = "unprintable")]
    journal: Option<&'a Path>,
    /// What the session did when the first of these commits was made.
    #[serde(flatten)]
    during: Option<During>,
}

// Null means this checkout. Omit a path that JSON cannot represent and keep the session.
fn unprintable(path: &Option<&Path>) -> bool { path.is_some_and(|path| path.to_str().is_none()) }

/// The sessions that a commit names, and if it merges others, those that these name.
pub fn behind(store: &Store, commit: &Oid) -> Result<Vec<Named>> {
    let here = env::current_dir()?;
    // Git can have lost a commit that the history still knows.
    let messages = git::resolve(&here, &commit.to_string()).and_then(|commit| git::messages(&here, &git::merged(&here, &commit, COMMITS)));
    sessions(store, &messages.unwrap_or_default())
}

/// The same for several commits, without the details. One that names no session itself gets those that it brings in.
pub fn each(store: &Store, commits: &[Commit]) -> Result<Vec<Vec<Id>>> {
    let here = env::current_dir()?;
    let brought: Vec<_> = commits.iter().map(|commit| git::merged(&here, commit, COMMITS)).collect();
    let named = sessions(store, &git::messages(&here, &brought.concat())?)?;
    let by = |of: &[Commit]| named.iter().filter(|named| of.iter().any(|commit| named.commits.contains(&commit.id)))
        .map(|named| named.session).collect::<Vec<_>>();
    Ok(brought.iter().map(|all| Some(by(&all[..1])).filter(|own| !own.is_empty()).unwrap_or_else(|| by(all))).collect())
}

/// The recorded sessions that these messages name, in the order in which they come up.
fn sessions(store: &Store, messages: &[Message]) -> Result<Vec<Named>> {
    let mut wanted = HashMap::<Id, (usize, Vec<&Message>)>::new();
    for message in messages {
        let words = message.text.split(|c: char| !c.is_ascii_alphanumeric() && c != '-' && c != '_');
        for word in words.filter(|word| (16..=128).contains(&word.len())) {
            for id in CLIENTS.iter().map(|client| hooks::session(client.name, word)).chain(word.parse().ok()) {
                let order = wanted.len();
                let (_, by) = wanted.entry(id).or_insert((order, vec![]));
                if by.last().is_none_or(|last| last.id != message.id) { by.push(message); }
            }
        }
    }
    if wanted.is_empty() { return Ok(vec![]); }
    let (ids, mut found) = (wanted.keys().copied().collect::<Vec<_>>(), Vec::new());
    // Move the sessions whose hooks reported to a journal from the wanted ones to the found ones.
    let mut look = |store: &Store, other: Option<&Rc<Store>>| {
        let ids = wanted.keys().copied().filter(|&id| store.view().session(id).is_some()).collect::<HashSet<_>>();
        if ids.is_empty() { return; }
        for session in hooks::recorded(store, &ids).0 {
            let Some(client) = store.view().session(session).and_then(|agent| hooks::conversation(session, agent)) else { continue };
            let Some((order, by)) = wanted.remove(&session) else { continue };
            let commits = by.iter().map(|message| message.id.clone()).collect();
            found.push((order, Named { session, client, commits, seconds: by[0].seconds, other: other.cloned() }));
        }
    };
    look(store, None);
    // Nothing in a message says which checkout recorded a session. So look into the journals of all, if there are any.
    let journals = mentions(&env::current_dir()?, &ids).map(|(_, journals)| journals).unwrap_or_default();
    for dir in journals.into_iter().filter(|dir| dir != store.path()) {
        if let Ok(other) = Store::offline(dir).map(Rc::new) { look(&other, Some(&other)); }
    }
    found.sort_unstable_by_key(|(order, _)| *order);
    Ok(found.into_iter().map(|(_, named)| named).collect())
}

impl Named {
    /// The rest of the answer is right without this.
    fn during(&self, store: &Store) -> Option<During> {
        hooks::during(self.other.as_deref().unwrap_or(store), self.session, self.seconds).ok().flatten()
    }

    pub fn report(&self, store: &Store) -> Report<'_> {
        Report {
            session: self.session, client: self.client.name, commits: &self.commits,
            journal: self.other.as_ref().map(|other| other.path()), during: self.during(store),
        }
    }

    pub fn write(&self, store: &Store, commit: &Oid, out: &mut Vec<u8>) -> io::Result<()> {
        let Self { session, commits, .. } = self;
        let (first, own) = (&commits[0][..12], commits[0] == commit.to_string());
        let how = match commits.len() {
            _ if own => "its message names".to_owned(),
            1 => format!("it brings in {first}, whose message names"),
            n => format!("it brings in {first} and {} more whose messages name", n - 1),
        };
        let place = self.other.as_deref().map(offline).unwrap_or_default();
        writeln!(out, "  {how} {} session {session}  → itl show {session}{place}", self.client.title)?;
        let Some(During { recorded_since, turn }) = self.during(store) else { return Ok(()) };
        let made = if own { "made".to_owned() } else { format!("{first} was made") };
        if let Some(turn) = turn {
            let calls = if turn.tool_calls == 1 { "call" } else { "calls" };
            writeln!(out, "    {made} in the turn of {}, which had made {} tool {calls} by then", turn.began, turn.tool_calls)?;
        } else if recorded_since > timestamp(self.seconds * 1000 + 999) {
            writeln!(out, "    {made} before {recorded_since}, when the recording of this session began")?;
        }
        Ok(())
    }
}
