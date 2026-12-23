//! `itl agents`: the switch that says whether agents working in this repository are recorded, and which
//! of those running now are.
mod settings;

use crate::{events::hooks::{self, claude::{HOOKS, OLDEST}}, sessions::timestamp, Result};
use itl_local::agents::{checkout, Switch};
use serde::Deserialize;
use settings::{line, Registration, Settings};
use std::{env, fs, os::unix::fs::MetadataExt, path::{Path, PathBuf}, process::{Command, Stdio}};

const HELP: &str = "usage: itl agents [on | off]

Record the agents that work in this repository. They start the usual way, for now Claude Code only.

  itl agents       Show the switch and the last hook event for each running session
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
            println!("Check for recent hook events with itl agents.");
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
    println!("The itl switch is on for this repository and its other worktrees.");
    let repair = "Run itl agents on to repair this.";
    match settings.registration(&events())? {
        Registration::Disabled =>
            println!("  {} sets disableAllHooks to true. Check the settings in effect for this session.", settings.path().display()),
        Registration::Missing => println!("But the hook is missing from {}. {repair}", settings.path().display()),
        Registration::Installed(program) if !fs::metadata(&program).is_ok_and(|m| m.is_file() && m.mode() & 0o111 != 0) =>
            println!("  The hook cannot run {}. {repair}", program.display()),
        Registration::Installed(_) => {}
    }
    if let Some(events) = hooks::unwritten(root)? { println!("  {events}"); }
    // A conversation stays with the worktree it started in, and that is the folder Claude Code lists.
    let Some(list) = running() else {
        println!("  Claude Code  cannot list its running sessions (claude agents --json)");
        return Ok(());
    };
    let mut here: Vec<_> = list.into_iter().filter_map(|row| {
        let (root, shared) = checkout(&row.cwd).ok()?;
        (shared == git).then_some((root, row))
    }).collect();
    // One conversation can be open in several worktrees, each with its own history.
    here.sort_by(|(a, x), (b, y)| a.cmp(b).then(x.session_id.cmp(&y.session_id)).then(y.started_at.cmp(&x.started_at)));
    here.dedup_by(|(a, x), (b, y)| a == b && x.session_id == y.session_id);
    if here.is_empty() {
        println!("  Claude Code  no session is running here");
        return Ok(());
    }
    println!("  Claude Code  {} running", here.len());
    for group in here.chunk_by(|(a, _), (b, _)| a == b) {
        let ids: Vec<_> = group.iter().map(|(_, row)| hooks::session("claude", &row.session_id)).collect();
        let last = hooks::reported(&group[0].0, ids.iter().copied());
        for ((_, row), id) in group.iter().zip(ids) {
            let start = timestamp(row.started_at);
            let detail = match last.as_ref().map(|times| times.get(&id)) {
                Ok(Some(Some(at))) if at < &start => format!("last hook event {at}, before this start"),
                Ok(Some(Some(at))) => format!("last hook event {at}"),
                Ok(None) => "no hook event yet".into(),
                _ => "history unavailable".into(),
            };
            println!("    started {start} in {}  ·  {detail}", row.cwd.display());
        }
    }
    Ok(())
}
