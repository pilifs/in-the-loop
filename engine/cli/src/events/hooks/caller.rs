//! The recorded conversation that a command belongs to. Nobody has to pass it on, because each client names
//! the conversation in the variables of the commands that it starts.
use super::{claude, identity, left_out, session, within, Client, CLIENTS};
use itl_local::{agents::{checkout, Switch}, Known};
use itl_standard::{Agent, Fact, Id, Record, Source};
use serde::{Deserialize, Serialize};
use std::{env, ffi::OsStr, fs, iter, path::Path};

/// The agent that runs this command.
#[derive(Clone, Copy, Serialize, Deserialize)]
pub(crate) struct Caller {
    pub agent: Agent,
    pub session: Id,
    /// The event that started the tool call, if the client names the call.
    pub call: Option<Id>,
}

impl Caller {
    /// The record of its session, unless this history has one.
    pub fn introduced(&self, store: &impl Known) -> crate::Result<Option<Record>> {
        Ok(store.session(self.session)?.is_none()
            .then(|| Record::new(self.session, Source::Harness, Fact::Session { agent: self.agent })))
    }
}

pub(super) fn variable(name: &str) -> Option<String> { env::var(name).ok().filter(|text| !text.is_empty()) }

/// The name of a process and its parent, from its line in /proc. A name can contain anything, also a parenthesis.
fn process(stat: &str) -> Option<(&str, &str)> {
    let (name, rest) = stat.split_once('(')?.1.rsplit_once(") ")?;
    Some((name, rest.split(' ').nth(1)?))
}

/// The names and PIDs of the parent processes, nearest first.
pub(in crate::events) fn parents() -> impl Iterator<Item = (String, String)> {
    let mut next = Some("self".to_owned());
    iter::from_fn(move || {
        let id = next.take()?;
        let stat = fs::read(format!("/proc/{id}/stat")).ok()?;
        let stat = String::from_utf8_lossy(&stat);
        let (name, parent) = process(&stat)?;
        next = (parent != "0").then(|| parent.to_owned());
        // For its sandbox agy starts itself again through a link with this name.
        let file = if name == "exe" { fs::read_link(format!("/proc/{id}/exe")).ok() } else { None };
        let file = file.as_deref().and_then(Path::file_name).and_then(OsStr::to_str);
        Some((file.unwrap_or(name).to_owned(), id))
    }).skip(1)
}

/// An agent's variables also reach another agent that it starts, and programs that outlive it. So the nearest
/// agent among the parent processes decides, and without one the command belongs to nobody. Only the sandbox
/// of Claude Code hides the parents. Nothing in it outlives the command, so there its variables are enough.
fn nearest(parents: impl IntoIterator<Item = (String, String)>, sandbox: bool) -> Option<(&'static Client, Option<String>)> {
    parents.into_iter().find_map(|(name, pid)| CLIENTS.iter().find(|client| client.name == name).map(|client| (client, Some(pid))))
        .or_else(|| sandbox.then_some((&claude::CLIENT, None)))
}

/// The agent that runs this command, as its client names it. Whether itl
/// records the conversation is another question.
pub(crate) struct Asker {
    pub client: &'static Client,
    pid: Option<String>,
    pub conversation: String,
    /// The event that starts the tool call, if the client names the call. It
    /// has the same ID in whichever checkout's journal the hooks record it.
    pub call: Option<Id>,
}

impl Asker {
    /// A nested agent or a detached service can inherit a launcher's variables.
    /// Its live wrapper must still enclose this client in the same checkout.
    pub(in crate::events) fn launched_by(&self, wrapper: &Path, root: &Path) -> bool {
        if !wrapper.is_absolute() || wrapper.starts_with(root) { return false; }
        let mut lineage = parents();
        if !lineage.any(|(_, pid)| Some(&pid) == self.pid.as_ref()) { return false; }
        for (name, pid) in lineage {
            if CLIENTS.iter().any(|other| other.name == name) { return false; }
            if fs::read_link(format!("/proc/{pid}/exe")).is_ok_and(|exe| exe == wrapper) {
                return fs::read_link(format!("/proc/{pid}/cwd")).ok().and_then(|cwd| checkout(&cwd).ok())
                    .is_some_and(|(dir, _)| dir == root);
            }
        }
        false
    }
}

/// None if no agent runs it. One that cannot be named is an error.
pub(crate) fn asker() -> Result<Option<Asker>, String> {
    let Some((client, pid)) = nearest(parents(), variable("SANDBOX_RUNTIME").is_some()) else { return Ok(None) };
    let (conversation, call) = (client.inside)()
        .ok_or_else(|| format!("{} does not name its conversation here", client.title))?;
    let started = |id: String| identity(client.source, &format!("{}/start", within(session(client.name, &conversation), "call", &id)));
    Ok(Some(Asker { client, call: call.map(started), conversation, pid }))
}

/// The agent that runs this command, if itl records its conversation in this checkout.
pub(crate) fn caller(start: &Path) -> Result<Caller, String> { Ok(caller_process(start)?.0) }

/// Also keep the process that named the caller, to locate its recording worktree.
pub(in crate::events) fn caller_process(start: &Path) -> Result<(Caller, Option<String>), String> {
    if left_out() { return Err("this session is left out of the recording".into()); }
    let Asker { client, conversation, call, pid } = asker()?.ok_or("no agent runs this command")?;
    if !checkout(start).and_then(|(root, git)| Switch::of(&root, &git)).is_ok_and(|switch| switch.is_on()) {
        return Err("recording is off in this repository, see itl agents".into());
    }
    let session = session(client.name, &conversation);
    Ok((Caller { agent: client.agent(session), session, call }, pid))
}

#[test]
fn only_the_nearest_agent_among_the_parents_counts() {
    assert_eq!(process("12 (claude) S 7 12 12 0"), Some(("claude", "7")));
    assert_eq!(process("12 (a) b (c) R 1 12"), Some(("a) b (c", "1")));
    assert_eq!(process("no line of a process"), None);
    let found = |names: &[&str], sandbox| nearest(names.iter().map(|name| (name.to_string(), "1".into())), sandbox).map(|(client, _)| client.name);
    assert_eq!(found(&["bash", "codex", "bash", "claude"], false), Some("codex"));
    assert_eq!(found(&["bash", "tmux: server", "systemd"], false), None);
    assert_eq!((found(&["bash"], true), found(&["bash", "codex"], true)), (Some("claude"), Some("codex")));
}
