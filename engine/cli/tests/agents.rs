//! Agent sessions recorded through the hooks of an ordinary Claude Code. A script stands in for the
//! client. Each call goes through the very line that `itl agents on` puts into the settings.
use serde_json::{json, Value};
use std::{
    collections::BTreeMap, fs, io::Write, os::unix::fs::{symlink, PermissionsExt},
    path::{Path, PathBuf}, process::{Command, Output, Stdio},
};
use tempfile::TempDir;

struct Machine { home: TempDir }

/// A home folder with Claude Code, itl and the user's own settings.
fn machine() -> Machine {
    let this = Machine { home: tempfile::tempdir().unwrap() };
    fs::create_dir_all(this.path("bin")).unwrap();
    fs::create_dir_all(this.path(".claude")).unwrap();
    fs::write(this.path(".claude/settings.json"), OWN).unwrap();
    fs::write(this.path("running"), "[]").unwrap();
    this.script("claude", &client("2.1.335"));
    symlink(env!("CARGO_BIN_EXE_itl"), this.path("bin/itl")).unwrap();
    this
}

/// Claude Code as far as itl asks it: its version, and the sessions that run.
fn client(version: &str) -> String {
    format!("#!/bin/sh\ncase $1 in --version) echo '{version} (Claude Code)';; agents) cat \"$HOME/running\";; esac")
}

impl Machine {
    fn path(&self, name: &str) -> PathBuf { self.home.path().canonicalize().unwrap().join(name) }

    /// A shell writes it. A program that this process had open for writing could not start yet.
    fn script(&self, name: &str, body: &str) {
        let write = "rm -f \"bin/$1\"; printf '%s' \"$2\" > \"bin/$1\" && chmod 700 \"bin/$1\"";
        good(self.command(self.home.path(), "sh").args(["-c", write, "sh", name, body]).output().unwrap());
    }

    fn command(&self, dir: &Path, program: &str) -> Command {
        let mut command = Command::new(program);
        command.current_dir(dir).env_clear().env("PATH", format!("{}:/usr/bin:/bin", self.path("bin").display()))
            .env("HOME", self.path("")).env("GIT_CONFIG_NOSYSTEM", "1").env("GIT_CONFIG_GLOBAL", "/dev/null");
        command
    }

    fn repository(&self, name: &str) -> PathBuf {
        let repo = self.path(name);
        fs::create_dir_all(repo.join("src")).unwrap();
        self.git(&repo, &["init", "-q", "-b", "main"]);
        self.git(&repo, &["-c", "user.name=A", "-c", "user.email=a@example.invalid", "commit", "-q", "--allow-empty", "-m", "start"]);
        repo
    }

    fn git(&self, repo: &Path, args: &[&str]) -> String { good(self.command(repo, "git").args(args).output().unwrap()) }

    fn itl(&self, repo: &Path, args: &[&str]) -> Output { self.command(repo, "itl").args(args).output().unwrap() }

    fn read(&self, repo: &Path, args: &[&str]) -> String { good(self.itl(repo, args)) }

    fn json(&self, repo: &Path, args: &[&str]) -> Value { serde_json::from_str(&self.read(repo, args)).unwrap() }

    fn settings(&self) -> String { fs::read_to_string(self.path(".claude/settings.json")).unwrap() }

    /// One hook call as Claude Code makes it. It must succeed without a word.
    fn hook(&self, line: &str, start: &Path, conversation: &str, hook: &str, more: Value) {
        let mut call = json!({"session_id": conversation, "hook_event_name": hook, "cwd": "/tmp", "prompt": "a private word"});
        call.as_object_mut().unwrap().extend(more.as_object().unwrap().clone());
        let mut child = self.command(Path::new("/"), "sh").args(["-c", line]).env("CLAUDE_PROJECT_DIR", start)
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        let _ = child.stdin.take().unwrap().write_all(call.to_string().as_bytes());
        let out = child.wait_with_output().unwrap();
        assert!(out.status.success() && out.stdout.is_empty() && out.stderr.is_empty(), "{out:?}");
    }

    /// The line behind one hook in the user's settings. There is no other one of ours.
    fn line(&self) -> String {
        let settings: Value = serde_json::from_str(&self.settings()).unwrap();
        let groups = settings["hooks"]["PreToolUse"].as_array().unwrap();
        assert_eq!(groups[0]["hooks"][0]["command"], "check");
        assert_eq!(groups.len(), 2);
        groups[1]["hooks"][0]["command"].as_str().unwrap().into()
    }

    fn files(&self, dir: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
        let mut files = BTreeMap::new();
        for entry in fs::read_dir(dir).into_iter().flatten() {
            let path = entry.unwrap().path();
            assert_eq!(path.metadata().unwrap().permissions().mode() & 0o077, 0, "{path:?}");
            if path.is_dir() { files.extend(self.files(&path)); } else { files.insert(path.clone(), fs::read(&path).unwrap()); }
        }
        files
    }

    fn state(&self) -> BTreeMap<PathBuf, Vec<u8>> { self.files(&self.path(".local/state/itl")) }
}

const OWN: &str = r#"{
  "model": "opus",
  "hooks": {
    "PreToolUse": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "check"
          }
        ]
      }
    ]
  }
}
"#;

fn good(out: Output) -> String {
    assert!(out.status.success(), "{out:?}");
    String::from_utf8(out.stdout).unwrap()
}

#[test]
fn a_plain_claude_session_is_recorded_once_and_found_again_after_a_resume() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let repo = machine.repository("payments");
    machine.read(&repo, &["agents", "on"]);
    let line = machine.line();
    let hook = |name: &str, more: Value| machine.hook(&line, &repo.join("src"), "conversation-1", name, more);
    let tool = |name: &str, id: &str| hook(name, json!({"prompt_id": "p1", "tool_name": "Bash", "tool_use_id": id,
                                                        "tool_input": {"command": "a private word"}}));
    let sessions = || machine.json(&repo, &["sessions", "--json"])["sessions"].clone();

    hook("SessionStart", json!({"source": "startup"}));
    let pinned = machine.json(&repo, &["sessions", "--json"]);
    let head = machine.git(&repo, &["rev-parse", "HEAD"]).trim().to_owned();
    machine.git(&repo, &["-c", "user.name=A", "-c", "user.email=a@example.invalid", "commit", "-q", "--allow-empty", "-m", "later"]);
    hook("UserPromptSubmit", json!({"prompt_id": "p1"}));
    tool("PreToolUse", "t1");
    tool("PostToolUse", "t1");
    tool("PreToolUse", "t2");
    tool("PostToolUseFailure", "t2");
    // A tool call only queues, so that the agent does not wait. Whoever looks sees it all the same.
    let waiting = || machine.state().into_iter().filter(|(path, _)| path.parent().unwrap().ends_with("queue")).collect::<Vec<_>>();
    let queued = waiting();
    assert_eq!(queued.len(), 5);
    assert_eq!(machine.json(&repo, &["sessions", "--json", "--at", pinned["head"].as_str().unwrap()]), pinned);
    assert_eq!(waiting(), queued);
    assert_eq!((&sessions()[0]["invocations"][0]["agent"]["tools"], waiting().len()), (&json!(2), 0));
    // A write that broke off before it emptied the queue adds nothing twice.
    for (path, bytes) in &queued {
        fs::write(path, bytes).unwrap();
        fs::set_permissions(path, fs::Permissions::from_mode(0o600)).unwrap();
    }
    // A second delivery from the client gets its own queue file, too.
    hook("UserPromptSubmit", json!({"prompt_id": "p1"}));
    hook("Stop", json!({"prompt_id": "p1"}));
    hook("SessionEnd", json!({"prompt_id": "p1", "reason": "prompt_input_exit"}));
    let once = sessions();
    assert_eq!(once.as_array().unwrap().len(), 1);
    let agent = &once[0]["invocations"][0]["agent"];
    for (name, count) in [("prompts", 1), ("tools", 2), ("failed", 1), ("subagents", 0), ("compactions", 0)] {
        assert_eq!(agent[name], count, "{name} in {agent}");
    }
    assert_eq!((&once[0]["client"], &agent["ended"]), (&json!("Claude"), &json!(true)));

    let tools = machine.json(&repo, &["show", "--tools", "--json"]);
    let turns = &tools["invocations"][0]["turns"];
    assert_eq!((turns.as_array().unwrap().len(), &turns[0]["outcome"]), (1, &json!("completed")));
    let calls: Vec<_> = turns[0]["tools"].as_array().unwrap().iter()
        .map(|call| (call["tool"].as_str().unwrap(), call["status"].as_str().unwrap(), call["start"].is_string())).collect();
    assert_eq!(calls, [("command_execution", "completed", true), ("command_execution", "failed", true)]);
    // A general application event may name this launch and use the same
    // source. It is still a declaration, not another observed turn.
    let declared = json!([{"source":"hook/claude", "kind":"TurnStopped", "key":"own", "version":1,
                           "inputs":[once[0]["invocations"][0]["id"]], "data":{"turn":"other"}}]);
    let mut append = machine.command(&repo, "itl").args(["events", "append"])
        .stdin(Stdio::piped()).stdout(Stdio::null()).spawn().unwrap();
    append.stdin.take().unwrap().write_all(declared.to_string().as_bytes()).unwrap();
    assert!(append.wait().unwrap().success());
    assert_eq!(machine.json(&repo, &["show", "--tools", "--json"])["invocations"], tools["invocations"]);
    let shown = machine.read(&repo, &["show"]);
    // The commit is the one from the start, whatever the agent has committed since.
    assert!(shown.contains(&format!("on commit {head}")) && shown.contains("Claude  1 prompt, 2 tool calls (1 failed), ended"), "{shown}");

    // The client's own ID leads back to the same session, and compacting is no new start.
    hook("SessionStart", json!({"source": "resume"}));
    hook("SessionStart", json!({"source": "compact"}));
    hook("PostCompact", json!({"trigger": "auto"}));
    hook("Stop", json!({"prompt_id": "p2"}));
    let again = sessions();
    assert_eq!((again.as_array().unwrap().len(), &again[0]["id"]), (1, &once[0]["id"]));
    assert_eq!((again[0]["invocations"].as_array().unwrap().len(), &again[0]["invocations"][0]), (2, &once[0]["invocations"][0]));
    assert_eq!(again[0]["invocations"][1]["agent"]["compactions"], 1);
    // The list has one line for the whole conversation.
    assert!(machine.read(&repo, &["sessions"]).contains("Claude  1 prompt, 2 tool calls (1 failed), 1 compaction, last active 2"));

    // A late result stays with the call across both a resume and a manual
    // command in the same conversation. Subsequent prompts use the new launch.
    tool("PreToolUse", "late");
    tool("PreToolUse", "same-pack");
    assert_eq!(sessions()[0]["invocations"][1]["agent"]["tools"], 2);
    tool("PreToolUse", "next-pack");
    hook("SessionStart", json!({"source": "resume"}));
    let session = once[0]["id"].as_str().unwrap();
    machine.read(&repo, &["run", "--session", session, "--", "claude", "--version"]);
    tool("PostToolUse", "same-pack");
    tool("PostToolUse", "next-pack");
    tool("PostToolUseFailure", "late");
    hook("UserPromptSubmit", json!({"prompt_id": "p3"}));
    hook("Stop", json!({"prompt_id": "p3"}));
    let steps = &sessions()[0]["invocations"];
    assert_eq!((&steps[1]["agent"]["tools"], &steps[1]["agent"]["failed"]), (&json!(3), &json!(1)));
    assert_eq!((&steps[2]["agent"]["tools"], &steps[2]["agent"]["prompts"]), (&json!(0), &json!(1)));
    assert!(steps[3]["agent"].is_null());
    let calls = machine.json(&repo, &["show", steps[1]["id"].as_str().unwrap(), "--tools", "--json"]);
    let reported = calls["invocations"][0]["turns"].as_array().unwrap().iter()
        .flat_map(|t| t["tools"].as_array().unwrap()).collect::<Vec<_>>();
    assert!(reported.iter().all(|call| call["start"].is_string() && call["finish"].is_string()));
    assert_eq!(reported.iter().map(|call| call["status"].as_str().unwrap()).collect::<Vec<_>>(),
               ["failed", "completed", "completed"]);
    // Recording can begin in the middle of a conversation, and says so.
    machine.hook(&line, &repo, "conversation-2", "Stop", json!({}));
    assert_eq!(sessions()[0]["invocations"][0]["gap"], true);

    for (path, bytes) in machine.state() {
        for secret in ["a private word", "conversation-1", "payments/src"] {
            assert!(!bytes.windows(secret.len()).any(|part| part == secret.as_bytes()), "{secret} in {path:?}");
        }
    }
}

#[test]
fn a_project_that_is_off_and_an_itl_that_fails_cost_the_agent_nothing() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let (on, off) = (machine.repository("on"), machine.repository("off"));
    let (nested, linked) = (machine.repository("on/vendor/other"), machine.path("linked"));
    machine.git(&on, &["worktree", "add", "-q", linked.to_str().unwrap()]);
    machine.read(&on, &["agents", "on"]);
    let line = machine.line();
    let start = |dir: &Path, line: &str| machine.hook(line, dir, "conversation", "SessionStart", json!({"source": "startup"}));

    // A run recorded from its output keeps the hooks out by itself.
    machine.read(&off, &["run", "--tools", "claude", "--", "sh", "-c", "test $ITL_HOOKS = off"]);
    let before = machine.state();
    for elsewhere in [&off, &nested, &machine.path(""), &machine.path("gone")] { start(elsewhere, &line); }
    // The user can leave out one session.
    start(&on, &format!("export ITL_HOOKS=off; {line}"));
    // Even an empty file can look like an enabled switch. Induce write
    // failures in the child alone, with the shared hook already installed.
    let limited = |dir: &Path, args: &[&str]| {
        machine.command(dir, "sh").args(["-c", r#"trap '' XFSZ && ulimit -f 0 && exec itl "$@""#, "sh"])
            .args(args).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap()
    };
    let mut child = limited(&on, &["hook", "claude"]);
    child.stdin.take().unwrap().write_all(br#"{"session_id":"one","hook_event_name":"UserPromptSubmit"}"#).unwrap();
    assert!(child.wait().unwrap().success());
    assert!(!limited(&off, &["agents", "on"]).wait().unwrap().success());
    assert_eq!(machine.state(), before);
    // Another program, a missing one, and an itl from before there were hooks, which answers with status 2.
    fs::remove_file(machine.path("bin/itl")).unwrap();
    start(&on, &line);
    symlink("/usr/bin/false", machine.path("bin/itl")).unwrap();
    start(&on, &line);
    machine.script("itl", "#!/bin/sh\necho unknown command >&2; exit 2");
    start(&on, &line);
    assert_eq!(machine.state(), before);

    // The switch covers the repository's other worktrees. Each has its own history.
    fs::remove_file(machine.path("bin/itl")).unwrap();
    symlink(env!("CARGO_BIN_EXE_itl"), machine.path("bin/itl")).unwrap();
    start(&linked, &line);
    assert_eq!(machine.json(&linked, &["sessions", "--json"])["sessions"].as_array().unwrap().len(), 1);
    assert_eq!(machine.json(&on, &["sessions", "--json"])["sessions"], json!([]));
    // With a damaged history the agent goes on, and the status says why nothing arrives.
    let history = PathBuf::from(machine.read(&linked, &["path"]).trim());
    fs::write(history.join("tip"), "?").unwrap();
    for name in ["UserPromptSubmit", "Stop"] { machine.hook(&line, &linked, "conversation", name, json!({})); }
    fs::write(machine.path("running"), json!([{"cwd": linked, "sessionId": "conversation", "startedAt": 1}]).to_string()).unwrap();
    let shown = machine.read(&linked, &["agents"]);
    assert!(shown.contains(&format!("Events still wait to be written: 2 in {} (", history.join("queue").display())), "{shown}");
    assert!(shown.contains("1 running") && shown.contains("history unavailable"), "{shown}");
}

#[test]
fn the_switch_changes_only_its_own_lines_and_shows_which_sessions_it_misses() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let (one, two) = (machine.repository("one"), machine.repository("two"));
    let refused = |why: &str| {
        let out = machine.itl(&one, &["agents", "on"]);
        assert!(!out.status.success() && String::from_utf8_lossy(&out.stderr).contains(why), "{out:?}");
        assert_eq!((machine.settings().as_str(), machine.state().len()), (OWN, 0));
    };
    // An older Claude Code can drop a whole settings file over a hook that it does not know.
    machine.script("claude", &client("2.1.334"));
    refused("2.1.335 or later");
    machine.script("claude", "#!/bin/sh\necho 2.1.1000\nexit 1");
    refused("could not check the Claude Code version");
    machine.script("claude", &client("2.1.1000"));
    let attempted = machine.command(&one, "itl").env("XDG_STATE_HOME", one.join("state"))
        .args(["agents", "on"]).output().unwrap();
    assert!(!attempted.status.success() && !one.join("state").exists());
    assert_eq!(machine.settings(), OWN);
    fs::hard_link(machine.path(".claude/settings.json"), machine.path("alias")).unwrap();
    refused("hard link");
    fs::remove_file(machine.path("alias")).unwrap();
    fs::rename(machine.path("bin/itl"), machine.path("bin/other")).unwrap();
    fs::copy("/usr/bin/true", machine.path("bin/itl")).unwrap();
    let out = machine.command(&one, machine.path("bin/other").to_str().unwrap()).args(["agents", "on"]).output().unwrap();
    assert!(String::from_utf8_lossy(&out.stderr).contains("another itl"), "{out:?}");
    fs::rename(machine.path("bin/other"), machine.path("bin/itl")).unwrap();

    let offer = "Optional: itl can record the agents that work here.";
    assert!(machine.read(&one, &["init"]).contains(offer));
    assert!(machine.read(&one, &["agents"]).starts_with("Off in this repository."));
    assert_eq!((machine.settings().as_str(), machine.state().len()), (OWN, 0));
    // Settings that are a link stay one.
    fs::rename(machine.path(".claude/settings.json"), machine.path("dotfiles.json")).unwrap();
    symlink("../dotfiles.json", machine.path(".claude/settings.json")).unwrap();
    machine.read(&one, &["agents", "on"]);
    let added = machine.settings();
    machine.read(&one, &["agents", "on"]);
    machine.read(&two, &["agents", "on"]);
    assert_eq!(machine.settings(), added);
    assert!(machine.path(".claude/settings.json").is_symlink());
    assert!(!machine.read(&one, &["init"]).contains(offer));

    machine.hook(&machine.line(), &one, "seen", "SessionStart", json!({"source": "startup"}));
    let row = |id: &str, dir: &Path| json!({"cwd": dir, "sessionId": id, "startedAt": 1796562515128u64, "kind": "interactive"});
    fs::write(machine.path("running"), json!([row("seen", &one), row("seen", &one), row("elsewhere", &two)]).to_string()).unwrap();
    let seen = machine.read(&one, &["agents"]);
    assert!(seen.contains("1 running") && seen.contains("last hook event") && !seen.contains("all recorded"), "{seen}");
    let mut disabled: Value = serde_json::from_str(&added).unwrap();
    disabled["disableAllHooks"] = json!(true);
    fs::write(machine.path("dotfiles.json"), disabled.to_string()).unwrap();
    let warning = machine.read(&one, &["agents"]);
    assert!(warning.contains("disableAllHooks") && warning.contains("last hook event"), "{warning}");
    assert!(!warning.contains("all recorded") && !warning.contains("restart"), "{warning}");
    assert_eq!(machine.settings(), disabled.to_string());
    fs::write(machine.path("dotfiles.json"), &added).unwrap();

    // A conversation can also be open in a different worktree with no event there.
    let linked = machine.path("linked");
    machine.git(&one, &["worktree", "add", "-q", linked.to_str().unwrap()]);
    fs::write(machine.path("running"), json!([row("seen", &one), row("seen", &linked)]).to_string()).unwrap();
    let linked_view = machine.read(&one, &["agents"]);
    assert!(linked_view.contains("2 running") && linked_view.contains("last hook event")
        && linked_view.contains("no hook event") && linked_view.contains("linked"), "{linked_view}");
    fs::write(machine.path("running"), json!([row("seen", &one), row("missed", &one.join("src"))]).to_string()).unwrap();
    let shown = machine.read(&one, &["agents"]);
    assert!(shown.contains("2 running") && shown.contains("no hook event") && shown.contains("one/src"), "{shown}");
    // Losing one session's last payload does not hide another's report.
    let before = machine.state();
    machine.hook(&machine.line(), &one, "missed", "SessionStart", json!({"source": "startup"}));
    let lost = machine.state().into_keys().find(|p|
        p.file_name().unwrap().as_encoded_bytes().starts_with(b"data-") && !before.contains_key(p)).unwrap();
    fs::rename(&lost, machine.path("missing-pack")).unwrap();
    let damaged = machine.read(&one, &["agents"]);
    assert!(damaged.contains("history unavailable") && damaged.contains("last hook event"), "{damaged}");
    fs::rename(machine.path("missing-pack"), lost).unwrap();
    fs::write(machine.path("running"), "unavailable").unwrap();
    assert!(machine.read(&one, &["agents"]).contains("cannot list its running sessions"));

    let left = machine.read(&one, &["agents", "off"]);
    assert!(left.contains(&format!("  {}\n", two.display())), "{left}");
    assert_eq!(machine.settings(), added);
    // A repository that is gone does not hold the hook back.
    machine.read(&one, &["agents", "on"]);
    fs::remove_dir_all(&two).unwrap();
    machine.read(&one, &["agents", "off"]);
    assert_eq!(machine.settings(), OWN);
    // Without the hook the switch alone records nothing, and says so.
    machine.read(&one, &["agents", "on"]);
    fs::write(machine.path("dotfiles.json"), OWN).unwrap();
    assert!(machine.read(&one, &["agents"]).contains("the hook is missing"));
}
