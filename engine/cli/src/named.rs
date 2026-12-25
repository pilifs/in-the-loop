//! The sessions that a commit's message names. An agent, or a tool that commits for it, can put the client's ID of the
//! conversation there, or the one that `itl agents session` prints, for example in a trailer. Nobody has to say which
//! word it is, because only a conversation that was recorded on this machine has such an ID.
use crate::{events::{hooks::{self, Client, During, CLIENTS}, window}, provenance, report::offline, sessions::timestamp, Result};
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
    seconds: u64,
    during: Option<During>,
    /// A missing selection means the recordings could not be distinguished.
    source: Option<Journal>,
    exact: bool,
}

type Journal = Option<Rc<Store>>;

fn history<'a>(local: &'a Store, source: &'a Journal) -> &'a Store { source.as_deref().unwrap_or(local) }

/// What `itl why --json` has of it.
#[derive(Serialize)]
pub struct Report<'a> {
    session: Id,
    client: &'a str,
    commits: &'a [String],
    #[serde(skip_serializing_if = "unprintable")]
    journal: Option<Option<&'a Path>>,
    /// What the session did when the first of these commits was made.
    #[serde(flatten)]
    during: Option<&'a During>,
}

// Null means this checkout. Omit the field when no journal can be
// selected or its path cannot be represented in JSON.
fn unprintable(path: &Option<Option<&Path>>) -> bool {
    path.is_none_or(|chosen| chosen.is_some_and(|path| path.to_str().is_none()))
}

/// The sessions that a commit names, and if it merges others, those that these name.
pub fn behind(store: &Store, commit: &Oid) -> Result<Vec<Named>> {
    let here = env::current_dir()?;
    // Git can have lost a commit that the history still knows.
    let Ok(selected) = git::resolve(&here, &commit.to_string()) else { return Ok(vec![]) };
    let messages = git::messages(&here, &git::merged(&here, &selected, COMMITS)).unwrap_or_default();
    sessions(store, &messages, Some(&here))
}

/// The same for several commits, without the details. One that names no session itself gets those that it brings in.
pub fn each(store: &Store, commits: &[Commit]) -> Result<Vec<Vec<Id>>> {
    let here = env::current_dir()?;
    let brought: Vec<_> = commits.iter().map(|commit| git::merged(&here, commit, COMMITS)).collect();
    let named = sessions(store, &git::messages(&here, &brought.concat())?, None)?;
    let by = |of: &[Commit]| named.iter().filter(|named| of.iter().any(|commit| named.commits.contains(&commit.id)))
        .map(|named| named.session).collect::<Vec<_>>();
    Ok(brought.iter().map(|all| Some(by(&all[..1])).filter(|own| !own.is_empty()).unwrap_or_else(|| by(all))).collect())
}

/// The recorded sessions that these messages name, in the order in which they come up.
fn sessions(store: &Store, messages: &[Message], selected: Option<&Path>) -> Result<Vec<Named>> {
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
    let ids = wanted.keys().copied().collect::<Vec<_>>();
    let mut sources: HashMap<Id, Vec<Journal>> = HashMap::new();
    // A conversation can resume in another checkout. Keep every journal
    // that actually recorded it, independent of where the reader started.
    let mut look = |store: &Store, other: Journal| {
        let ids = wanted.keys().copied().filter(|&id| store.view().session(id).is_some()).collect::<HashSet<_>>();
        if ids.is_empty() { return; }
        for session in hooks::recorded(store, &ids).0 {
            if store.view().session(session).and_then(|a| hooks::conversation(session, a)).is_some() {
                sources.entry(session).or_default().push(other.clone());
            }
        }
    };
    look(store, None);
    let journals = mentions(&env::current_dir()?, &ids).map(|(_, journals)| journals).unwrap_or_default();
    for dir in journals.into_iter().filter(|dir| dir != store.path()) {
        if let Ok(other) = Store::offline(dir).map(Rc::new) { look(&other, Some(other.clone())); }
    }
    let mut found = Vec::new();
    let calls = selected.and_then(|root| {
        let targets = sources.iter().filter(|(_, journals)| journals.len() > 1)
            .map(|(id, _)| wanted[id].1[0].id.as_str()).collect();
        provenance::calls(root, &targets).ok()
    });
    for (session, journals) in sources {
        let (order, by) = &wanted[&session];
        let records = journals.iter().map(|one| history(store, one)).collect::<Vec<_>>();
        let Some(client) = records[0].view().session(session).and_then(|a| hooks::conversation(session, a)) else { continue };
        let commits = by.iter().map(|message| message.id.clone()).collect();
        let (mut choice, mut exact) = (Some(0), false);
        let mut during = None;
        if let Some(root) = selected {
            if records.len() == 1 {
                during = hooks::during(records[0], session, by[0].seconds).ok().flatten();
            } else {
                // Never transfer a merge's call to an incoming message. A
                // qualified marker wins over the Git second in either checkout.
                let markers = calls.as_ref().map(|all| all.get(&by[0].id).into_iter().flatten()
                    .filter(|b| b.session == session).collect::<Vec<_>>());
                choice = None;
                match markers.as_deref() {
                    Some([]) => {
                        if let Ok((index, hint)) = hooks::across(&records, session, by[0].seconds) {
                            choice = index;
                            during = hint;
                        }
                    }
                    Some([one, rest @ ..]) if rest.iter().all(|b| b == one) && window::verified(root, one) => {
                        choice = records.iter().position(|s| s.path().ends_with(&one.journal));
                        if let Some(i) = choice {
                            exact = true;
                            during = hooks::through(records[i], one).ok().flatten();
                        }
                    }
                    _ => (),
                }
            }
        }
        let source = choice.map(|i| journals[i].clone());
        found.push((*order, Named { session, client, commits, seconds: by[0].seconds, during, source, exact }));
    }
    found.sort_unstable_by_key(|(order, _)| *order);
    Ok(found.into_iter().map(|(_, named)| named).collect())
}

impl Named {
    pub fn report(&self) -> Report<'_> {
        Report {
            session: self.session, client: self.client.name, commits: &self.commits,
            journal: self.source.as_ref().map(|selected| selected.as_ref().map(|s| s.path())),
            during: self.during.as_ref(),
        }
    }

    pub fn write(&self, commit: &Oid, out: &mut Vec<u8>) -> io::Result<()> {
        let Self { session, commits, .. } = self;
        let (first, own) = (&commits[0][..12], commits[0] == commit.to_string());
        let how = match commits.len() {
            _ if own => "its message names".to_owned(),
            1 => format!("it brings in {first}, whose message names"),
            n => format!("it brings in {first} and {} more whose messages name", n - 1),
        };
        let Some(source) = &self.source else {
            writeln!(out, "  {how} {} session {session}  ·  turn unresolved across checkouts", self.client.title)?;
            return Ok(());
        };
        let place = source.as_deref().map(offline).unwrap_or_default();
        writeln!(out, "  {how} {} session {session}  → itl show {session}{place}", self.client.title)?;
        let Some(During { recorded_since, turn }) = &self.during else { return Ok(()) };
        let made = if own { "made".to_owned() } else { format!("{first} was made") };
        if let Some(turn) = turn {
            let calls = if turn.tool_calls == 1 { "call" } else { "calls" };
            if self.exact {
                writeln!(out, "    recorded call in the turn of {}  ·  {} tool {calls} through that call", turn.began, turn.tool_calls)?;
            } else {
                writeln!(out, "    {made} in the turn of {}, which had made {} tool {calls} by then", turn.began, turn.tool_calls)?;
            }
        } else if recorded_since > &timestamp(self.seconds * 1000 + 999) {
            writeln!(out, "    {made} before {recorded_since}, when the recording of this session began")?;
        }
        Ok(())
    }
}
