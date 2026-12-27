//! `itl agents`: the switch that says whether agents working in this repository are recorded, and what
//! has arrived from them.
mod approval;
pub(crate) mod git;
mod settings;

use crate::{events::hooks::{self, Client, CLIENTS}, inference::to_reader, sessions::timestamp, Result};
use itl_local::{agents::{checkout, Switch}, Store};
use serde::Deserialize;
use settings::{line, Settings};
use std::{
    cell::{LazyCell, OnceCell}, cmp::Reverse, collections::{BTreeMap, HashMap, HashSet}, env, fs, io::Write, os::unix::fs::MetadataExt,
    path::{Path, PathBuf}, process::{Command, Stdio},
};

const HELP: &str = "usage: itl agents [on | off | session | git [on | off]]

Record the agents that work in this repository: Claude Code, Codex and agy. They start the usual way.

  itl agents           Show whether it is on, and what arrives from each agent
  itl agents on        Add itl's hook to the settings of each agent on your PATH and switch it on here
  itl agents off       Switch off both agent and Git recording here
  itl agents session   Print the session of the agent that runs this command, or say why there is none
  itl agents git       Show Git recording coverage in this repository
  itl agents git on    Add Git hooks for commits, reference transactions and rewrites in all linked worktrees
  itl agents git off   Disable Git recording and remove only the hooks itl installed unchanged

Git recording is a separate opt-in. It requires the default hooks directory and vacant hook names.
The Git and hooks folders must belong to you. Group writes require a private enclosing
folder or a verified private primary group with no additional access ACL.
The hooks run the installed itl by its absolute path. Recorded history survives switching off.

What an agent runs with itl run joins its session, and so does what its programs send to itl events append.
A sandbox can keep them from the history, as that of Codex does unless ~/.codex/config.toml allows the folder:
  [sandbox_workspace_write]
  writable_roots = [\"~/.local/state/itl\"]

To leave out one session, start it with ITL_HOOKS=off claude or ITL_HOOKS=off agy. The windows of Codex
share one process, so there it takes ITL_HOOKS=off codex --no-daemon.

It keeps the times of sessions, turns, subagents and tool calls, and the kind and result of each call.
It never keeps prompts, answers, commands, file names or output.";

fn runs(file: &Path) -> bool { fs::metadata(file).is_ok_and(|meta| meta.is_file() && meta.mode() & 0o111 != 0) }

/// The first program of this name on the PATH, outside the given folder.
pub fn on_path(name: &str, except: Option<&Path>) -> Option<PathBuf> {
    env::split_paths(&env::var_os("PATH")?).filter(|dir| dir.is_absolute() && !except.is_some_and(|root| dir.starts_with(root)))
        .map(|dir| dir.join(name)).find(|file| runs(file))
}

const NONE: &str = "itl can record Claude Code, Codex and agy, and none of them is on your PATH";

/// The agents on the PATH.
fn found() -> Vec<(&'static Client, PathBuf)> {
    CLIENTS.iter().filter_map(|client| Some((client, on_path(client.name, None)?))).collect()
}

/// Whether there is something to offer in a checkout: an agent is here, and the switch is off.
pub fn offer(root: &Path) -> bool {
    !found().is_empty()
        && checkout(root).and_then(|(root, git)| Switch::of(&root, &git)).is_ok_and(|switch| !switch.is_on())
}

/// What the user should know before the hook goes into a client's settings.
fn note(client: &Client) -> Option<&'static str> {
    match client.name {
        "codex" => Some("Codex runs it only after you have approved it there"),
        "agy" => Some("The Antigravity apps use this file too, so what they do here is recorded as well"),
        _ => None,
    }
}

fn row(out: &mut dyn Write, client: &Client, lines: &[&str]) -> Result<()> {
    for (i, line) in lines.iter().enumerate() { writeln!(out, "  {:<11}  {line}", if i == 0 { client.title } else { "" })?; }
    Ok(())
}

/// The text comes once everything is done. A reader that stops early, such as head, cannot cut that short.
pub fn run(args: &[&str]) -> Result<()> { to_reader(|out| act(args, out)) }

fn act(args: &[&str], out: &mut dyn Write) -> Result<()> {
    if matches!(args, ["--help" | "-h"] | ["git", "--help" | "-h"]) { writeln!(out, "{HELP}")?; return Ok(()); }
    let (root, git) = checkout(&env::current_dir()?)?;
    if let ["git", rest @ ..] = args { return git::run(&root, &git, rest, out); }
    let switch = Switch::of(&root, &git)?;
    let answer: Result<()> = match args {
        [] if switch.is_on() => show(out, &root, &git, &BTreeMap::new()),
        [] if found().is_empty() => { writeln!(out, "Off in this repository. {NONE}.")?; Ok(()) }
        [] => {
            writeln!(out, "Off in this repository. To record the agents that work here, ask the user first. Then run\n  \
                      itl agents on\n")?;
            writeln!(out, "It adds itl's hook to the user's own settings of each agent on the PATH:")?;
            for (client, _) in found() {
                let path = Settings::of(client)?.path().display().to_string();
                row(out, client, &[&*path].into_iter().chain(note(client)).collect::<Vec<_>>())?;
            }
            writeln!(out, "\nThey then call itl in every project, but itl keeps something only where this is on: here and in\n\
                      this repository's other worktrees, for this user only.\n")?;
            writeln!(out, "{}", HELP.rsplit("\n\n").next().expect("the last part"))?;
            Ok(())
        }
        ["on"] => {
            let own = installed(&root)?;
            let (mut added, mut problems) = (Vec::new(), BTreeMap::new());
            for (client, program) in found() {
                match enable(client, &program, &own) {
                    Ok(text) => added.push(text),
                    Err(error) => { problems.insert(client.name, error.to_string()); }
                }
            }
            if added.is_empty() {
                let why = problems.into_values().collect::<Vec<_>>().join("\n");
                return Err(if why.is_empty() { NONE.into() } else { why }.into());
            }
            // One that does not work holds up neither the others nor the switch.
            switch.turn_on()?;
            for text in added { writeln!(out, "{text}")?; }
            show(out, &root, &git, &problems)?;
            writeln!(out, "Start them as usual. An open session joins when it next does something. If it doesn't, reopen it.")?;
            Ok(())
        }
        ["off"] => {
            // What waits was reported while it was on.
            let waiting = hooks::write(&root);
            switch.turn_off()?;
            let removed = git::off(&root, &git, out);
            writeln!(out, "Off in this repository. What was recorded stays.")?;
            if let Err(error) = waiting { writeln!(out, "The last events could not be written ({error}).")?; }
            let others = switch.others()?;
            if !others.is_empty() {
                writeln!(out, "The hook stays in the agents' settings, because this is still on in")?;
                for git in others { writeln!(out, "  {}", if git.ends_with(".git") { git.parent().unwrap_or(&git) } else { &git }.display())?; }
                return removed;
            }
            let mut problems: Vec<_> = removed.err().map(|error| error.to_string()).into_iter().collect();
            for client in &CLIENTS {
                let settings = Settings::of(client)?;
                match settings.change(None) {
                    Ok(true) => writeln!(out, "Took itl's hook out of {}.", settings.path().display())?,
                    Ok(false) => {}
                    Err(error) => problems.push(error.to_string()),
                }
            }
            if problems.is_empty() { Ok(()) } else { Err(problems.join("\n").into()) }
        }
        ["session"] => {
            let caller = hooks::caller(&root)?;
            Store::may_write(&root)?;
            writeln!(out, "{}", caller.session)?;
            Ok(())
        }
        _ => Err("expected itl agents [on | off | session | git [on | off]]".into()),
    };
    answer?;
    if args.is_empty() { git::status(&root, &git, out)?; }
    Ok(())
}

/// Put the hook into the settings of one client. Returns what there is to tell.
fn enable(client: &'static Client, program: &Path, own: &Path) -> Result<String> {
    recent(client, program)?;
    let settings = Settings::of(client)?;
    if !settings.change(Some(&line(client, own)?))? {
        return Ok(format!("itl's hook is already in {}.", settings.path().display()));
    }
    let note = note(client).map(|note| format!(" {note}.")).unwrap_or_default();
    Ok(format!("Added itl's hook to {}.{note}", settings.path().display()))
}

/// An older client can refuse the user's whole file over a hook that it does not know.
fn recent(client: &Client, program: &Path) -> Result<()> {
    let title = client.title;
    let out = Command::new(program).arg("--version").stdin(Stdio::null()).output()?;
    if !out.status.success() { return Err(format!("could not check the {title} version").into()); }
    let text = String::from_utf8_lossy(&out.stdout).trim().to_owned();
    // The number stands alone, before the name or after it, and can have an ending such as -alpha.2.
    let number = |word: &str| -> Option<[u32; 3]> {
        word.split(['.', '-']).take(3).map_while(|part| part.parse().ok()).collect::<Vec<_>>().try_into().ok()
    };
    if text.split_whitespace().find_map(number).is_some_and(|found| found >= client.oldest) { return Ok(()); }
    let oldest = client.oldest.map(|part| part.to_string()).join(".");
    Err(format!("itl needs {title} {oldest} or later, and this one says {text:?}. Update it, then run this again").into())
}

/// The itl to put into the settings: the one on the PATH, so that updates reach the hook by themselves.
fn installed(root: &Path) -> Result<PathBuf> {
    let own = env::current_exe()?.canonicalize()?;
    if own.starts_with(root) { return Err("install itl outside this checkout before enabling the hook".into()); }
    let found = on_path("itl", Some(root))
        .ok_or_else(|| format!("itl is not on your PATH. Put it there first, it is at {}", own.display()))?;
    if found.canonicalize()? != own {
        return Err(format!("your PATH has another itl, {}. Use that one for this", found.display()).into());
    }
    Ok(found)
}

/// A status request shares the verified journal between clients. Read it
/// only if a working hook has a row to report.
struct Worktree<'a> {
    root: &'a Path,
    history: OnceCell<Result<Store>>,
}

impl<'a> Worktree<'a> {
    fn new(root: &'a Path) -> Self { Self { root, history: OnceCell::new() } }

    fn read(&self) -> Result<&Store> {
        self.history.get_or_init(|| Store::read(self.root)).as_ref().map_err(|error| error.to_string().into())
    }
}

/// What arrives from each agent. The problems are those of setting one up just now.
fn show(out: &mut dyn Write, root: &Path, git: &Path, problems: &BTreeMap<&str, String>) -> Result<()> {
    writeln!(out, "On in this repository and its other worktrees, for this user.")?;
    if let Some(events) = hooks::unwritten(root)? { writeln!(out, "  {events}")?; }
    let current = Worktree::new(root);
    let heard = LazyCell::new(|| current.read().map(hooks::heard));
    let found = found();
    if found.is_empty() { writeln!(out, "  {NONE}.")?; }
    for (client, program) in found {
        let last = || vec![match heard.as_ref().and_then(|times| times.get(client.name).map(Result::as_ref).transpose()) {
            Ok(Some(heard)) => format!("last event in this worktree {heard}"),
            Ok(None) => "no event in this worktree so far".into(),
            Err(error) => format!("cannot read what has arrived ({error})"),
        }];
        let hook = problems.get(client.name).map_or_else(|| hook(client, &program), |problem| Err(problem.as_str().into()));
        let lines = match hook {
            Err(problem) => vec![problem.to_string()],
            Ok(line) => match client.name {
                "claude" => sessions(git, &current),
                "codex" => approval::missing(&program, root, &line).map_or_else(last, |problem| vec![problem.into()]),
                _ => last(),
            },
        };
        row(out, client, &lines.iter().map(String::as_str).collect::<Vec<_>>())?;
    }
    Ok(())
}

/// The line that a client runs. If there is none, or not a good one, nothing arrives from it.
fn hook(client: &'static Client, program: &Path) -> Result<String> {
    let settings = Settings::of(client)?;
    let repair = "so nothing is recorded. Run itl agents on";
    let Some(own) = settings.program()? else {
        recent(client, program)?;
        return Err(format!("the hook is missing from {}, {repair}", settings.path().display()).into());
    };
    if !runs(&own) { return Err(format!("the hook cannot run {}, {repair}", own.display()).into()); }
    line(client, &own)
}

/// One session in Claude Code's own list of what is running.
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Running { cwd: PathBuf, session_id: String, started_at: u64 }

struct RunningList { rows: Vec<Running>, incomplete: bool }

fn running() -> Option<RunningList> {
    let out = Command::new(on_path("claude", None)?).args(["agents", "--json"]).stdin(Stdio::null()).output().ok()?;
    if !out.status.success() { return None; }
    // Read each object directly. Going through Value would silently keep
    // the last of two conflicting cwd or sessionId fields.
    let list: Vec<&serde_json::value::RawValue> = serde_json::from_slice(&out.stdout).ok()?;
    let total = list.len();
    let rows: Vec<_> = list.into_iter().map(|row| row.get()).filter(|text| text.starts_with('{'))
        .filter_map(|text| serde_json::from_str::<Running>(text).ok())
        .filter(|row| row.cwd.is_absolute() && !row.session_id.trim().is_empty()).collect();
    if total > 0 && rows.is_empty() { return None; }
    Some(RunningList { incomplete: rows.len() != total, rows })
}

/// No Git marker anywhere means a session outside a repository. An unreadable
/// marker could belong to a linked worktree, so keep that uncertainty.
fn session_root(cwd: &Path, git: &Path) -> Result<Option<PathBuf>> {
    let cwd = cwd.canonicalize()?;
    for dir in cwd.ancestors() {
        match dir.join(".git").symlink_metadata() {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => continue,
            Err(e) => return Err(e.into()),
            Ok(_) => {
                let (root, shared) = checkout(dir)?;
                return Ok((shared == git).then_some(root));
            }
        }
    }
    Ok(None)
}

/// When each running session of Claude Code was last heard from. That it was once does not mean that it
/// still is, so this leaves the judgment to the reader.
fn sessions(git: &Path, current: &Worktree) -> Vec<String> {
    let Some(RunningList { rows, mut incomplete }) = running() else {
        return vec!["cannot list its running sessions (claude agents --json)".into()];
    };
    // A conversation stays with the worktree it started in, and that is the folder Claude Code lists.
    let mut here = Vec::new();
    for row in rows {
        match session_root(&row.cwd, git) {
            Ok(Some(root)) => here.push(((root, hooks::session("claude", &row.session_id)), row)),
            Ok(None) => (),
            Err(_) => incomplete = true,
        }
    }
    if here.is_empty() {
        return vec![if incomplete {
            "incomplete session list (some entries or checkouts could not be read)"
        } else {
            "no session is running here"
        }.into()];
    }
    here.sort_by_key(|(_, row)| Reverse(row.started_at));
    // One conversation can be open twice. In another worktree it has another history.
    let mut seen = HashSet::new();
    here.retain(|(session, _)| seen.insert(session.clone()));
    let ids = seen.iter().map(|(_, id)| *id).collect();
    let (mut heard, mut silent) = (HashMap::new(), 0);
    let mut lines: Vec<_> = here.iter().map(|((root, id), row)| {
        let start = timestamp(row.started_at);
        let times = heard.entry(root).or_insert_with(|| {
            // Keep just the times for each other worktree.
            let other = Worktree::new(root);
            let tree = if root == current.root { current } else { &other };
            hooks::reported(root, tree.read()?, &ids)
        });
        let last = match times.as_ref().and_then(|times| times.get(id).map(Result::as_ref).transpose()) {
            Ok(Some(heard)) if heard.at >= start => format!("last event {heard}"),
            Ok(heard) => {
                silent += 1;
                heard.map_or("no event yet".into(), |heard| format!("no event since, the last one {heard}"))
            }
            Err(error) => format!("cannot read what has arrived ({error})"),
        };
        format!("  started {start} in {}, {last}", row.cwd.display())
    }).collect();
    let mut summary = format!("{} running", here.len());
    if incomplete { summary = format!("incomplete session list, at least {summary}"); }
    if silent > 0 {
        summary += &format!(", {silent} without an event since the start");
        lines.push("Such a session joins when it next does something. If it doesn't, restart it.".into());
    }
    lines.insert(0, summary);
    lines
}
