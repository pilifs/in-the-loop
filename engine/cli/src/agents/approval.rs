//! Codex runs a hook only after its user has approved it, and says nothing about those it leaves out.
use serde_json::{json, Value};
use std::{
    io::{BufRead, BufReader, Read, Write}, iter, path::Path, process::{Command, Stdio}, sync::mpsc, thread,
    time::{Duration, Instant},
};

/// What keeps Codex from running this line, if it says so.
pub fn missing(codex: &Path, root: &Path, line: &str) -> Option<&'static str> {
    let Some(hooks) = list(codex, root) else { return Some("did not say whether you approved the hook. Type /hooks there") };
    let ours: Vec<_> = hooks.iter().filter(|hook| hook["command"] == line).collect();
    if ours.iter().any(|hook| matches!(hook["trustStatus"].as_str(), Some("untrusted" | "modified"))) {
        return Some("waits for your approval of the hook. It asks when you next start codex, or type /hooks there");
    }
    let runs = !ours.is_empty() && ours.iter().all(|hook| hook["enabled"] == true);
    (!runs).then_some("has the hook switched off. Type /hooks there")
}

/// The hooks that Codex knows for a folder. It starts no conversation and no hook for this.
fn list(codex: &Path, root: &Path) -> Option<Vec<Value>> {
    // JSON cannot represent a non-UTF-8 worktree. Never ask about a lossy replacement.
    let root = root.to_str()?;
    let mut child = Command::new(codex).arg("app-server").current_dir(root)
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn().ok()?;
    let (mut input, output) = (child.stdin.take()?, child.stdout.take()?);
    let (send, answers) = mpsc::sync_channel(2);
    thread::spawn(move || {
        // Bound the whole response stream, even a line with no terminator.
        for line in BufReader::new(output.take(8 * 1024 * 1024)).lines().map_while(|line| line.ok()) {
            let Ok(answer) = serde_json::from_str::<Value>(&line) else { continue };
            if answer.get("id").is_some() && send.send(answer).is_err() { break; }
        }
    });
    // Codex can hang, but not itl.
    let until = Instant::now() + Duration::from_secs(10);
    let next = || answers.recv_timeout(until.checked_duration_since(Instant::now())?).ok();
    let answer = |id: u32| iter::from_fn(next).find(|answer| answer["id"] == id);
    let mut ask = |message: Value| writeln!(input, "{message}").ok();
    let hooks = (|| {
        ask(json!({"id": 0, "method": "initialize", "params": {"clientInfo": {"name": "itl", "version": env!("CARGO_PKG_VERSION")}}}))?;
        answer(0)?;
        ask(json!({"method": "initialized"}))?;
        ask(json!({"id": 1, "method": "hooks/list", "params": {"cwds": [root]}}))?;
        answer(1)?["result"]["data"][0]["hooks"].as_array().cloned()
    })();
    // It ends by itself once nobody can ask any more.
    drop(input);
    while next().is_some() {}
    let _ = child.kill();
    let _ = child.wait();
    hooks
}
