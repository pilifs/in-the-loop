//! `itl agents`: the switch that says whether agents working in this repository are recorded, and which
//! of those running now are.
mod settings;

use crate::{events::hooks::{self, claude::{HOOKS, OLDEST}}, sessions::timestamp, Result};
use itl_local::agents::{checkout, Switch};
use serde::Deserialize;
use settings::{line, Settings};
use std::{collections::HashMap, env, fs, os::unix::fs::MetadataExt, path::{Path, PathBuf}, process::{Command, Stdio}};

const HELP: &str = "usage: itl agents [on | off]

Record the agents that work in this repository. They start the usual way, for now Claude Code only.

  itl agents       Show whether it is on, and which running sessions are recorded
  itl agents on    Add itl's hook to your Claude Code settings and switch it on here
  itl agents off   Switch it off here. After the last repository the hook goes too

To leave out one session, start it with ITL_HOOKS=off claude.

It keeps the times of sessions, turns, subagents and tool calls, and the kind and result of each call.
It never keeps prompts, answers, commands, file names or output.";

/// The first program of this name on the PATH, outside the given folder.
pub fn on_path(name: &str, except: Option<&Path>) -> Option<PathBuf> {
    let runs = |file: &PathBuf| fs::metadata(file).is_ok_and(|meta| meta.is_file() && meta.mode() & 0o111 != 0);
    env::split_paths(&env::var_os("PATH")?).filter(|dir| dir.is_absolute() && !except.is_some_and(|root| dir.starts_with(root)))
        .map(|dir| dir.join(name)).find(runs)
}

/// Whether there is something to offer in a checkout: Claude Code is here, and the switch is off.
pub fn offer(root: &Path) -> bool {
    on_path("claude", None).is_some()
        && checkout(root).and_then(|(root, git)| Switch::of(&root, &git)).is_ok_and(|switch| !switch.is_on())
}

fn events() -> Vec<&'static str> { HOOKS.iter().map(|(hook, _)| *hook).collect() }

pub fn run(args: &[&str]) -> Result<()> {
    if let ["--help" | "-h"] = args { println!("{HELP}"); return Ok(()); }
    let (root, git) = checkout(&env::current_dir()?)?;
    let switch = Switch::of(&root, &git)?;
    let settings = Settings::user()?;
    match args {
        [] if switch.is_on() => show(&root, &git, &settings),
        [] => {
            println!("Off in this repository. To record the agents that work here, ask the user first. Then run\n  \
                      itl agents on\n");
            println!("It adds itl's hook to {}. Claude Code then calls itl in every project,\n\
                      but itl keeps something only where this is on: here and in this repository's other worktrees,\n\
                      for this user only.\n", settings.path().display());
            println!("{}", HELP.rsplit("\n\n").next().expect("the last part"));
            Ok(())
        }
        ["on"] => {
            let claude = on_path("claude", None).ok_or("Claude Code is not on your PATH. It is the only agent itl can record so far")?;
            recent(&claude)?;
            let added = settings.change(&events(), Some(&line(&installed(&root)?)?))?;
            switch.turn_on()?;
            println!("On in this repository and its other worktrees, for this user.");
            println!("{} {}.", if added { "Added itl's hook to" } else { "itl's hook is already in" }, settings.path().display());
            println!("Start Claude Code as usual. A session that is already open joins when it next does something.");
            println!("See which sessions are recorded with itl agents.");
            Ok(())
        }
        ["off"] => {
            // What waits was reported while it was on.
            let waiting = hooks::write(&root);
            switch.turn_off()?;
            println!("Off in this repository. What was recorded stays.");
            if let Err(error) = waiting { println!("The last events could not be written ({error})."); }
            let others = switch.others()?;
            if !others.is_empty() {
                println!("The hook stays in {}, because this is still on in", settings.path().display());
                for git in others { println!("  {}", if git.ends_with(".git") { git.parent().unwrap_or(&git) } else { &git }.display()); }
            } else if settings.change(&events(), None)? {
                println!("Took itl's hook out of {}.", settings.path().display());
            }
            Ok(())
        }
        _ => Err("expected itl agents [on | off]".into()),
    }
}

/// An older Claude Code can refuse the user's whole settings file over a hook that it does not know.
fn recent(claude: &Path) -> Result<()> {
    let out = Command::new(claude).arg("--version").stdin(Stdio::null()).output()?;
    if !out.status.success() { return Err("could not check the Claude Code version".into()); }
    let text = String::from_utf8_lossy(&out.stdout).trim().to_owned();
    let number = text.split_whitespace().next().unwrap_or_default();
    let parts: Vec<u32> = number.split('.').map_while(|part| part.parse().ok()).collect();
    if parts.len() == 3 && parts.as_slice() >= OLDEST.as_slice() { return Ok(()); }
    let oldest = OLDEST.map(|part| part.to_string()).join(".");
    Err(format!("itl needs Claude Code {oldest} or later, and this one says {text:?}. Update it, then run this again").into())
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

/// One session in Claude Code's own list of what is running.
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Running { cwd: PathBuf, session_id: String, started_at: u64 }

fn running() -> Option<Vec<Running>> {
    let out = Command::new(on_path("claude", None)?).args(["agents", "--json"]).stdin(Stdio::null()).output().ok()?;
    if !out.status.success() { return None; }
    let list: Vec<serde_json::Value> = serde_json::from_slice(&out.stdout).ok()?;
    let empty = list.is_empty();
    let rows: Vec<_> = list.into_iter().filter_map(|row| serde_json::from_value(row).ok()).collect();
    (empty || !rows.is_empty()).then_some(rows)
}

fn show(root: &Path, git: &Path, settings: &Settings) -> Result<()> {
    println!("On in this repository and its other worktrees, for this user.");
    let repair = "Run itl agents on to repair this.";
    match settings.program(&events())? {
        None => println!("But the hook is missing from {}, so nothing is recorded. {repair}", settings.path().display()),
        Some(program) if fs::metadata(&program).is_err() =>
            println!("But the hook calls {}, which is not there, so nothing is recorded. {repair}", program.display()),
        Some(_) => {}
    }
    if let Some(events) = hooks::unwritten(root)? { println!("  {events}"); }
    // A conversation stays with the worktree it started in, and that is the folder Claude Code lists.
    let mut known = HashMap::new();
    let list = running();
    let listed = list.is_some();
    let mut here: Vec<_> = list.unwrap_or_default().into_iter().filter_map(|row| {
        let (root, shared) = checkout(&row.cwd).ok()?;
        (shared == git).then_some((root, row))
    }).collect();
    // One conversation can be open twice.
    here.sort_by(|(_, a), (_, b)| a.session_id.cmp(&b.session_id).then(a.started_at.cmp(&b.started_at)));
    here.dedup_by(|(_, a), (_, b)| a.session_id == b.session_id);
    let mut missing = Vec::new();
    for (root, row) in &here {
        // Nothing arrives in a history that cannot be read.
        if !known.contains_key(root) { known.insert(root.clone(), hooks::reported(root).unwrap_or_default()); }
        if !known[root].contains(&hooks::session("claude", &row.session_id)) { missing.push(row); }
    }
    match (here.len(), missing.len()) {
        _ if !listed => println!("  Claude Code  cannot list its running sessions (claude agents --json)"),
        (0, _) => println!("  Claude Code  no session is running here"),
        (all, 0) => println!("  Claude Code  {all} running, all recorded"),
        (all, not) => println!("  Claude Code  {all} running, {not} not recorded so far"),
    }
    for row in &missing { println!("    started {} in {}", timestamp(row.started_at), row.cwd.display()); }
    if !missing.is_empty() { println!("  Such a session joins when it next does something. If it doesn't, restart it."); }
    Ok(())
}
