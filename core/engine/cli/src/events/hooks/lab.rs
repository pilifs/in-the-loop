//! Explicit opt-in shadow transport. Never installed by `agents on`.
use super::{accept, fresh, left_out, now, CLIENTS};
use crate::Result;
use itl_local::{
    agents::checkout,
    inbox::{self, Observation},
};
use std::{
    env,
    ffi::OsString,
    io::{self, Read, Write},
    process::Command,
};

const HELP: &str = "Linux shadow experiment for disposable worktrees only.
Requires existing consent. Never installs hooks or writes production history.

  itl inbox-lab init                     Enroll an ignored, untracked inbox
  itl inbox-lab capture CLIENT [--strict] Report Ignored, Queued or Staged
  itl inbox-lab hook CLIENT              Read stdin silently, even on failure
  itl inbox-lab record                   Drain until idle for five seconds
  itl inbox-lab drain                    Drain once, reporting blocked lanes
  itl inbox-lab bulk                     Accept trusted JSON batches on stdin
  itl inbox-lab export                   Emit a verified head and ordered rows
  itl inbox-lab export --after NEXT SHA256
                                         Return up to 4096 rows after a verified head

CLIENT is claude, codex or agy. Staged confirms a successful lane data sync.
Neither capture outcome is a private commit. See core/engine/tools/inbox_lab/README.md.
";

fn capture(name: &str, strict: bool, input: impl Read) -> Result<serde_json::Value> {
    let client = CLIENTS.iter().find(|c| c.name == name).ok_or("unknown client")?;
    let Some((root, report)) = (!left_out()).then(|| accept(client, input)).flatten() else {
        return Ok(serde_json::json!({"status":"Ignored"}));
    };
    let key = match report.key {
        Some(key) => key,
        None => fresh()?.to_string(),
    };
    let id = itl_engine::journal::sha256_hex(
        format!("shadow/v1\0{}\0{}\0{key}", client.name, report.session).as_bytes(),
    );
    let row = Observation {
        id: id.clone(),
        client: name.into(),
        session: report.session,
        kind: report.kind.into(),
        at_ms: now()?,
    };
    let status = inbox::submit(&root, row, strict)?;
    Ok(serde_json::json!({"status":status,"id":id}))
}

pub(crate) fn dispatch(args: &[OsString]) -> Result<i32> {
    if args.is_empty() || args.iter().any(|arg| arg == "--help" || arg == "-h") {
        io::stdout().lock().write_all(HELP.as_bytes())?;
        return Ok(0);
    }
    let args = args
        .iter()
        .map(|a| a.to_str().ok_or("invalid inbox-lab argument"))
        .collect::<std::result::Result<Vec<_>, _>>()?;
    match args.as_slice() {
        ["hook", name] => {
            let mut input = io::stdin().lock();
            let _ = capture(name, false, &mut input);
            let _ = io::copy(&mut input, &mut io::sink());
            return Ok(0);
        }
        ["capture", name] | ["capture", name, "--strict"] => {
            let receipt = capture(name, args.len() == 3, io::stdin().lock())?;
            writeln!(io::stdout().lock(), "{receipt}")?;
            return Ok(0);
        }
        _ => (),
    }
    let (root, _) = checkout(&env::current_dir()?)?;
    match args.as_slice() {
        ["init"] => {
            // Enrollment is host-side. A local ignore rule alone cannot
            // make a tracked path safe. Never invoke Git from a hook.
            let git = || {
                let mut command = Command::new("git");
                command
                    .current_dir(&root)
                    .env_remove("GIT_DIR")
                    .env_remove("GIT_COMMON_DIR")
                    .env_remove("GIT_WORK_TREE")
                    .env_remove("GIT_INDEX_FILE")
                    .args(["-c", "core.fsmonitor=false"]);
                command
            };
            let listed = git().args(["ls-files", "--", ".itl/runtime/inbox-v1/"]).output()?;
            // A wildcard can match the directory yet re-include a lane.
            let lanes: Vec<_> = inbox::lane_paths().collect();
            let mut paths = vec![".itl/runtime/inbox-v1/"];
            paths.extend(lanes.iter().map(String::as_str));
            let ignored = git().args(["check-ignore", "--"]).args(&paths).output()?;
            if !listed.status.success()
                || !listed.stdout.is_empty()
                || !ignored.status.success()
                || !std::str::from_utf8(&ignored.stdout)?.lines().eq(paths)
            {
                return Err("requires ignored and untracked .itl/runtime/inbox-v1/".into());
            }
            inbox::enroll(&root)?;
        }
        ["record"] | ["drain"] => {
            let head = inbox::record(&root, args[0] == "record")?;
            writeln!(io::stdout().lock(), "{}", serde_json::to_string(&head)?)?;
        }
        ["bulk"] => inbox::bulk(&root, io::stdin().lock(), io::stdout().lock())?,
        ["export"] => inbox::export(&root, None, io::stdout().lock())?,
        ["export", "--after", next, digest] => {
            let base = itl_engine::journal::Head { next: next.parse()?, sha256: digest.to_string() };
            inbox::export(&root, Some(base), io::stdout().lock())?;
        }
        _ => return Err(
            "expected inbox-lab init | capture CLIENT [--strict] | hook CLIENT | record | drain | bulk | export [--after NEXT SHA256]"
                .into(),
        ),
    }
    Ok(0)
}
