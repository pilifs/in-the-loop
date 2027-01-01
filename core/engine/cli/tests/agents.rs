//! Agent sessions recorded through the hooks of an ordinary client. A script stands in for each client.
//! Each call goes through the very line that `itl agents on` puts into its settings.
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

/// Claude Code as far as itl asks it: its version, and the sessions that run. It also runs a command.
fn client(version: &str) -> String {
    format!("#!/bin/sh\ncase $1 in --version) echo '{version} (Claude Code)';; agents) cat \"$HOME/running\";; run) shift; \"$@\";; esac")
}

impl Machine {
    fn path(&self, name: &str) -> PathBuf { self.home.path().canonicalize().unwrap().join(name) }

    /// A shell writes it. A program that this process had open for writing could not start yet.
    fn script(&self, name: &str, body: &str) {
        self.shell("rm -f \"bin/$1\"; printf '%s' \"$2\" > \"bin/$1\" && chmod 700 \"bin/$1\"", &[name, body]);
    }

    fn shell(&self, line: &str, args: &[&str]) {
        good(self.command(self.home.path(), "sh").args(["-c", line, "sh"]).args(args).output().unwrap());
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

    /// For a reader that has left, like head once it has enough. itl still does everything, and doesn't complain.
    fn unread(&self, repo: &Path, args: &[&str]) {
        let (reader, writer) = std::io::pipe().unwrap();
        drop(reader);
        let out = self.command(repo, "itl").args(args).stdout(writer).stderr(Stdio::piped()).output().unwrap();
        assert!(out.status.success() && out.stderr.is_empty(), "{out:?}");
    }

    fn json(&self, repo: &Path, args: &[&str]) -> Value { serde_json::from_str(&self.read(repo, args)).unwrap() }

    // Render the very report whose fields the test checked.
    fn collaboration(&self, repo: &Path, report: &Value) -> String {
        let saved = self.path("reading.json");
        fs::write(&saved, report.to_string()).unwrap();
        self.read(repo, &["why", report["commit"].as_str().unwrap(), "--collaboration", "--as-of", saved.to_str().unwrap()])
    }

    fn settings(&self) -> String { fs::read_to_string(self.path(".claude/settings.json")).unwrap() }

    /// One hook call as Claude Code makes it.
    fn hook(&self, line: &str, start: &Path, conversation: &str, hook: &str, more: Value) {
        let call = json!({"session_id": conversation, "hook_event_name": hook, "cwd": "/tmp", "prompt": "a private word"});
        self.call(self.command(Path::new("/"), "sh").env("CLAUDE_PROJECT_DIR", start), line, call, more);
    }

    /// The client hands its message to a shell. That must succeed without a word.
    fn call(&self, shell: &mut Command, line: &str, mut message: Value, more: Value) {
        message.as_object_mut().unwrap().extend(more.as_object().unwrap().clone());
        let mut child = shell.args(["-c", line])
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        let _ = child.stdin.take().unwrap().write_all(message.to_string().as_bytes());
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

    /// What waits to be written, in any worktree.
    fn queue(&self) -> Vec<PathBuf> {
        self.state().into_keys().filter(|path| path.parent().unwrap().ends_with("queue")).collect()
    }

    /// As if ten seconds had passed.
    fn later(&self) { self.clock(10); }

    /// Set the clock forward, as seen by what is in the queue. Each file has its time in the name.
    fn clock(&self, seconds: i64) {
        for path in self.queue() {
            let (time, rest) = path.file_name().unwrap().to_str().unwrap().split_once('-').unwrap();
            let time = time.parse::<i64>().unwrap() - seconds * 1_000_000_000;
            fs::rename(&path, path.with_file_name(format!("{time:020}-{rest}"))).unwrap();
        }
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
    let cursor = pinned["head"].as_str().unwrap();
    assert_eq!(machine.json(&repo, &["sessions", "--json", "--at", cursor]), pinned);
    // Filtered Python reads use the paged view. Only a live page may drain the queue.
    let at = machine.json(&repo, &["events", "changes", "--at", cursor, "--source", "hook/claude"]);
    assert_eq!((&at["head"], at["events"].as_array().unwrap().len()), (&pinned["head"], 1));
    assert_eq!(waiting(), queued);
    let page = machine.json(&repo, &["events", "changes", "--after", cursor, "--stream", "--source", "hook/claude"]);
    assert_eq!(page["events"].as_array().unwrap().len(), queued.len());
    assert_eq!(page["through"], page["head"]);
    assert!(waiting().is_empty());
    assert_eq!((&sessions()[0]["invocations"][0]["agent"]["tools"], waiting().len()), (&json!(2), 0));
    // A write that broke off before it emptied the queue adds nothing twice. The first itl with a queue
    // used format 1, and that is still read.
    for (path, bytes) in &queued {
        fs::write(path, std::str::from_utf8(bytes).unwrap().replacen("\"format\":2", "\"format\":1", 1)).unwrap();
        fs::set_permissions(path, fs::Permissions::from_mode(0o600)).unwrap();
    }
    // A second delivery from the client gets its own queue file, too.
    hook("UserPromptSubmit", json!({"prompt_id": "p1"}));
    hook("Stop", json!({"prompt_id": "p1"}));
    hook("SessionEnd", json!({"prompt_id": "p1", "reason": "prompt_input_exit"}));
    assert_eq!(waiting(), []);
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
    assert!(shown.contains("application references 1") && shown.contains("TurnStopped"), "{shown}");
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
    // Recording can begin in the middle of a conversation, and says so. An end alone is not worth a session.
    machine.hook(&line, &repo, "conversation-2", "SessionEnd", json!({}));
    assert_eq!(sessions().as_array().unwrap().len(), 1);
    machine.hook(&line, &repo, "conversation-2", "Stop", json!({}));
    assert_eq!(sessions()[0]["invocations"][0]["gap"], true);
    // A later launch does not make the first one's missing start disappear.
    machine.hook(&line, &repo, "conversation-2", "SessionStart", json!({"source": "resume"}));
    let resumed = machine.read(&repo, &["sessions"]);
    assert!(resumed.lines().next().unwrap().contains("step 1 recorded from the middle on"), "{resumed}");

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
    // Even an empty file can look like an enabled switch.
    let full = machine.command(&off, "sh").args(["-c", &format!("{FULL_DISK} itl agents on")]).output().unwrap();
    assert!(!full.status.success());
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
    assert!(shown.contains(&format!("Events that wait for it: 2 in {}\n", history.join("queue").display())), "{shown}");
    assert!(shown.contains("1 running\n") && shown.contains("cannot read what has arrived ("), "{shown}");
}

/// No file can get a single byte, but there can be new ones.
const FULL_DISK: &str = "trap '' XFSZ; ulimit -f 0;";

#[test]
fn an_event_that_gets_lost_leaves_a_gap_whatever_the_cause() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let (repo, linked) = (machine.repository("payments"), machine.path("linked"));
    machine.git(&repo, &["worktree", "add", "-q", linked.to_str().unwrap()]);
    machine.read(&repo, &["agents", "on"]);
    let line = machine.line();
    let sessions = [("disk", &linked), ("message", &repo), ("stopped", &repo)];
    let running: Vec<_> = sessions.iter().chain(&[("middle", &repo), ("new", &repo)])
        .map(|(id, dir)| json!({"cwd": dir, "sessionId": id, "startedAt": 1})).collect();
    fs::write(machine.path("running"), json!(running).to_string()).unwrap();
    let hook = |line: &str, dir: &Path, session: &str, name: &str| machine.hook(line, dir, session, name, json!({}));
    for (session, dir) in sessions { hook(&line, dir, session, "SessionStart"); }
    // Neither a call with nothing to keep nor a session that was running before has lost anything.
    machine.hook(&line, &repo, "message", "SessionStart", json!({"source": "compact"}));
    hook(&line, &repo, "middle", "Stop");

    hook(&format!("{FULL_DISK} {line}"), &linked, "disk", "UserPromptSubmit");
    let truncated = || {
        let mut child = machine.command(&repo, "sh").env("CLAUDE_PROJECT_DIR", &repo).args(["-c", &line]).stdin(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(br#"{"session_id":"message","hook_event_name":"PostToolUse","tool_response":"brea"#).unwrap();
        assert!(child.wait().unwrap().success());
    };
    truncated();
    // The client ends a hook that takes too long, here while it asks Git for the commit.
    machine.script("git", "#!/bin/sh\nkill -9 $PPID");
    hook(&line, &repo, "stopped", "SessionStart");
    machine.shell("rm bin/git", &[]);

    // For ten seconds, each of them could still arrive.
    let steps = |dir: &Path, session: &str| {
        let id = good(machine.command(dir, "claude").env("CLAUDE_CODE_SESSION_ID", session).args(["run", "itl", "agents", "session"]).output().unwrap());
        let list = machine.json(dir, &["sessions", "--json"])["sessions"].clone();
        let steps = list.as_array().unwrap().iter().find(|row| row["id"] == id.trim()).unwrap()["invocations"].clone();
        steps.as_array().unwrap().iter().map(|step| (step["gap"].as_bool().unwrap(), step["agent"]["lost"].as_u64().unwrap())).collect::<Vec<_>>()
    };
    for (session, dir) in sessions { assert_eq!(steps(dir, session), [(false, 0)], "{session}"); }
    let shown = machine.read(&repo, &["agents"]);
    assert!(shown.contains("5 running, 1 without an event") && !shown.contains("lost") && !shown.contains("damaged"), "{shown}");
    assert_eq!(machine.queue().len(), 3);

    machine.later();
    let tip = PathBuf::from(machine.read(&repo, &["path"]).trim()).join("tip");
    let healthy = fs::read(&tip).unwrap();
    fs::write(&tip, "?").unwrap();
    let shown = machine.read(&repo, &["agents"]);
    assert!(shown.contains("The history cannot be written (") && !shown.contains("Events that wait for it"), "{shown}");
    assert!(shown.contains("  Some events were lost, the first at 2"), "{shown}");
    // Once it can be written, it has them for good. The queue of the other worktree still waits.
    fs::write(&tip, &healthy).unwrap();
    assert_eq!(machine.read(&repo, &["agents"]).matches(", some events were lost, the last at 2").count(), 3);
    assert_eq!(machine.queue().len(), 1);
    for (session, dir) in sessions {
        assert_eq!(steps(dir, session), [(true, 1)], "{session}");
        assert!(machine.read(dir, &["sessions"]).contains("  some events were lost"));
    }

    // A full queue takes no more events, and one place for each session that loses some, also for a new one.
    let queue = tip.with_file_name("queue");
    // The last available place is still being written. Its empty file cannot stand for a later loss.
    hook(&line, &repo, "message", "UserPromptSubmit");
    let [writing]: [PathBuf; 1] = machine.queue().try_into().unwrap();
    let contents = fs::read(&writing).unwrap();
    fs::write(&writing, "").unwrap();
    for i in 0..9_999 { symlink("gone", queue.join(i.to_string())).unwrap(); }
    for session in ["message", "message", "new", "message", "new"] { hook(&line, &repo, session, "UserPromptSubmit"); }
    truncated();
    fs::write(&writing, contents).unwrap();
    for i in 0..9_999 { fs::remove_file(queue.join(i.to_string())).unwrap(); }
    assert_eq!(machine.queue().len(), 3);
    // Nobody has to wait for these, since their hooks gave up. A session was heard of even if nothing else arrived.
    assert_eq!((steps(&repo, "message"), steps(&repo, "new")), (vec![(true, 2)], vec![(true, 1)]));
    let shown = machine.read(&repo, &["agents"]);
    assert!(shown.contains("5 running\n") && shown.matches(", some events were lost, the last at 2").count() == 4, "{shown}");

    // A resume cannot overtake an earlier reservation. Other sessions still progress.
    hook(&line, &repo, "first", "SessionStart");
    hook(&format!("{FULL_DISK} {line}"), &repo, "first", "UserPromptSubmit");
    hook(&line, &repo, "first", "SessionStart");
    hook(&line, &repo, "second", "SessionStart");
    assert_eq!(steps(&repo, "second"), [(false, 0)]);
    assert_eq!(steps(&repo, "first"), [(false, 0)]);
    machine.later();
    assert_eq!(steps(&repo, "first"), [(true, 1), (false, 0)]);
    // Nor does one hold up its session for an hour after the clock was set back by that much.
    hook(&format!("{FULL_DISK} {line}"), &repo, "second", "UserPromptSubmit");
    machine.clock(-3600);
    hook(&line, &repo, "second", "Stop");
    assert_eq!((steps(&repo, "second"), machine.queue().len()), (vec![(true, 1)], 0));

    // Neither a stray filename nor an unusable event key can hold up a healthy hook.
    hook(&line, &repo, "first", "UserPromptSubmit");
    machine.later();
    let [path]: [PathBuf; 1] = machine.queue().try_into().unwrap();
    let name = path.file_name().unwrap().to_str().unwrap();
    let stray = path.with_file_name(name.replacen(name.split('-').nth(1).unwrap(), "unrelated", 1));
    fs::write(&stray, "").unwrap();
    let mut invalid: Value = serde_json::from_slice(&fs::read(&path).unwrap()).unwrap();
    invalid["event"]["key"] = json!("");
    fs::write(&path, invalid.to_string()).unwrap();
    hook(&line, &repo, "healthy", "SessionStart");
    assert_eq!(steps(&repo, "healthy"), [(false, 0)]);
    assert!(path.exists() && stray.exists());
    assert!(machine.read(&repo, &["agents"]).contains("Events damaged or from a newer itl: 2"));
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
    for command in [&["version"][..], &["id"], &["path"], &["init", "--help"], &["help", "init"], &["questions", "--help"]] {
        machine.unread(&two, command);
    }
    machine.unread(&two, &["init"]);
    assert_eq!(fs::read_dir(two.join(".itl")).unwrap().count(), 2);
    assert!(machine.read(&one, &["agents"]).starts_with("Off in this repository."));
    assert_eq!((machine.settings().as_str(), machine.state().len()), (OWN, 0));
    // Settings that are a link stay one.
    fs::rename(machine.path(".claude/settings.json"), machine.path("dotfiles.json")).unwrap();
    symlink("../dotfiles.json", machine.path(".claude/settings.json")).unwrap();
    machine.read(&one, &["agents", "on"]);
    let added = machine.settings();
    machine.read(&one, &["agents", "on"]);
    machine.unread(&two, &["agents", "on"]);
    assert_eq!(machine.settings(), added);
    assert!(machine.path(".claude/settings.json").is_symlink());
    assert!(!machine.read(&one, &["init"]).contains(offer));

    machine.hook(&machine.line(), &one, "seen", "SessionStart", json!({"source": "startup"}));
    // That a session was heard from once does not mean that it still is. So the status names the time, and
    // counts those that have been silent since they started, here in 2026 or 2100.
    let linked = machine.path("linked");
    machine.git(&one, &["worktree", "add", "-q", linked.to_str().unwrap()]);
    let row = |id: &str, dir: &Path, start: u64| json!({"cwd": dir, "sessionId": id, "startedAt": start, "kind": "interactive"});
    let (early, late) = (1796562515128, 4102444800000);
    let response = |text: &str| {
        fs::write(machine.path("running"), text).unwrap();
        let out = machine.itl(&one, &["agents"]);
        assert!(out.stderr.is_empty());
        good(out)
    };
    let status = |rows: Value| response(&rows.to_string());
    let empty = status(json!([]));
    assert!(empty.contains("no session is running here") && !empty.contains("incomplete"));
    let elsewhere = row("elsewhere", &two, early);
    assert_eq!(status(json!([elsewhere, row("outside", &machine.path(""), early)])), empty);
    let shown = status(json!([row("seen", &one, early), row("seen", &one, early), row("elsewhere", &two, early)]));
    assert!(shown.contains("1 running\n") && shown.contains("last event 2"), "{shown}");
    let bad = json!({"cwd": one.join("private-path"), "sessionId": "private-id", "startedAt": "private-value"});
    assert_eq!(status(json!([row("seen", &one, early), bad])), shown.replace("1 running", "incomplete session list, at least 1 running"));
    let shown = status(json!([row("seen", &one, early), row("seen", &linked, early), row("missed", &one.join("src"), late)]));
    assert!(shown.contains("3 running, 2 without an event since the start\n") && shown.contains("one/src"), "{shown}");
    assert_eq!((shown.matches("no event yet").count(), shown.matches("last event 2").count()), (2, 1), "{shown}");
    let shown = status(json!([row("seen", &one, late)]));
    assert!(shown.contains("1 running, 1 without an event since the start\n") && shown.contains("one, no event since, the last one 2"), "{shown}");
    // A rejected row could be local. Neither it nor a failed checkout may
    // disappear into a confident empty result or expose its private values.
    let unavailable = status(json!("unavailable"));
    assert!(unavailable.contains("cannot list its running sessions") && !unavailable.contains("private-"));
    assert_eq!(status(json!([bad])), unavailable);
    let broken = machine.path("private-broken");
    fs::create_dir(&broken).unwrap();
    fs::write(broken.join(".git"), "gitdir: private-missing").unwrap();
    let uncertain = status(json!([elsewhere, bad]));
    assert!(uncertain.contains("incomplete session list") && !uncertain.contains("no session is running here")
        && !uncertain.contains("private-") && !uncertain.contains("0 running"), "{uncertain}");
    let conflict = format!(r#"[{elsewhere}, {{"cwd":{}, "cwd":{}, "sessionId":"private-id", "startedAt":1}}]"#, json!(one), json!(two));
    assert_eq!(response(&conflict), uncertain);
    assert_eq!(status(json!([elsewhere, [one, "private-id", early]])), uncertain);
    for rejected in [row("private-id", &broken, early), row("private-id", &one.join("private-gone"), early),
                     row("private-id", Path::new("src"), early), row("", &one, early)] {
        assert_eq!(status(json!([elsewhere, rejected])), uncertain);
    }
    let partial = status(json!([row("seen", &one, early), bad, row("seen", &linked, early),
                                row("seen", &one.join("src"), late), bad, row("private-id", &broken, early)]));
    assert!(partial.contains("incomplete session list, at least 2 running, 2 without an event since the start"), "{partial}");
    assert_eq!(partial.matches("incomplete").count(), 1);
    assert_eq!(partial.matches("started ").count(), 2);
    assert!(partial.find("one/src").unwrap() < partial.find("linked,").unwrap() && !partial.contains("private-"));
    machine.script("claude", "#!/bin/sh\necho '[]'\necho private-error >&2\nexit 1");
    assert_eq!(status(json!([])), unavailable);
    machine.script("claude", &client("2.1.1000"));
    let hooks = added.replacen('{', "{\"disableAllHooks\": true,", 1);
    fs::write(machine.path("dotfiles.json"), &hooks).unwrap();
    let shown = status(json!([row("seen", &one, early)]));
    assert!(shown.contains("switches all hooks off (disableAllHooks), so nothing is recorded") && !shown.contains("running"), "{shown}");
    fs::write(machine.path("dotfiles.json"), &added).unwrap();

    let left = machine.read(&one, &["agents", "off"]);
    assert!(left.contains(&format!("  {}\n", two.display())), "{left}");
    assert_eq!(machine.settings(), added);
    // A repository that is gone does not hold the hook back.
    machine.read(&one, &["agents", "on"]);
    fs::remove_dir_all(&two).unwrap();
    machine.unread(&one, &["agents", "off"]);
    assert_eq!(machine.settings(), OWN);
    // Without the hook the switch alone records nothing, and says so.
    machine.read(&one, &["agents", "on"]);
    fs::write(machine.path("dotfiles.json"), OWN).unwrap();
    assert!(machine.read(&one, &["agents"]).contains("the hook is missing"));
}

/// Codex as far as itl asks it: its version, and which hooks it knows and the user has approved.
const CODEX: &str = r#"#!/bin/sh
case $1 in
--version) echo 'codex-cli 0.150.0' ;;
app-server) read hello; echo '{"id": 0, "result": {}}'; read ready; read question; cat "$HOME/listed" ;;
esac"#;

#[test]
fn codex_and_agy_are_recorded_the_same_way_and_a_failed_command_never_looks_fine() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    machine.script("codex", CODEX);
    machine.script("agy", "#!/bin/sh\necho 1.5.21");
    // agy leaves empty files in its folder.
    let settings = [machine.path(".codex/hooks.json"), machine.path(".gemini/config/hooks.json")];
    fs::create_dir_all(settings[1].parent().unwrap()).unwrap();
    fs::write(&settings[1], "").unwrap();
    let repo = machine.repository("payments");
    let read = |file: &Path| serde_json::from_str::<Value>(&fs::read_to_string(file).unwrap()).unwrap();
    // One agent that cannot be set up does not hold up the others, and the reason stays in sight.
    fs::write(machine.path("listed"), "").unwrap();
    let on = machine.read(&repo, &["agents", "on"]);
    assert!(on.contains("itl needs agy 1.5.22 or later") && on.contains("did not say whether you approved the hook"), "{on}");
    machine.script("agy", "#!/bin/sh\necho 1.5.22");
    let writable = |mode| fs::set_permissions(settings[1].parent().unwrap(), fs::Permissions::from_mode(mode)).unwrap();
    writable(0o500);
    let on = machine.read(&repo, &["agents", "on"]);
    assert!(on.contains(&format!("cannot change {}", settings[1].display())), "{on}");
    assert_eq!(fs::read_to_string(&settings[1]).unwrap(), "");
    writable(0o700);
    // A group that the user switched off stays off if it has commands of their own.
    let disabled = r#"{"itl":{"enabled":false,"Stop":[{"command":"mine"}]}}"#;
    fs::write(&settings[1], disabled).unwrap();
    let partial = machine.read(&repo, &["agents", "on"]);
    assert!(partial.contains("disabled itl group"), "{partial}");
    assert_eq!(fs::read_to_string(&settings[1]).unwrap(), disabled);
    fs::write(&settings[1], "").unwrap();
    machine.read(&repo, &["agents", "on"]);
    let codex = read(&settings[0])["hooks"]["Stop"][0]["hooks"][0]["command"].as_str().unwrap().to_owned();
    let agy = read(&settings[1])["itl"]["Stop"][0]["command"].as_str().unwrap().to_owned();
    for (trust, enabled, said) in [("untrusted", true, "waits for your approval"), ("trusted", false, "switched off"), ("trusted", true, "no event")] {
        let answer = json!({"id": 1, "result": {"data": [{"hooks": [{"command": codex, "trustStatus": trust, "enabled": enabled}]}]}});
        fs::write(machine.path("listed"), format!("{answer}\n")).unwrap();
        let shown = machine.read(&repo, &["agents"]);
        assert!(shown.lines().any(|line| line.contains("  Codex ") && line.contains(said)), "{shown}");
    }

    // Codex starts the hook in the folder of the session, and names each turn.
    let message = |hook: &str| json!({"session_id": "private-1", "hook_event_name": hook, "turn_id": "private-2", "cwd": "/tmp", "prompt": "a private word"});
    let hook = |hook: &str, more: Value| machine.call(&mut machine.command(&repo.join("src"), "sh"), &codex, message(hook), more);
    let bash = |agent: Option<&str>, id: &str| for end in ["PreToolUse", "PostToolUse"] {
        let mut more = json!({"tool_name": "Bash", "tool_use_id": id, "tool_input": {"command": "a private word"}, "tool_response": ""});
        if let Some(agent) = agent { more["agent_id"] = json!(agent); }
        hook(end, more);
    };
    hook("SessionStart", json!({"source": "startup"}));
    hook("UserPromptSubmit", json!({}));
    bash(None, "private-4");
    // The stop of a subagent does not end the turn of its parent, even under the same turn ID.
    let sub = json!({"agent_id": "private-5"});
    for name in ["SubagentStart", "UserPromptSubmit"] { hook(name, sub.clone()); }
    bash(Some("private-5"), "private-6");
    hook("SubagentStop", sub);
    let partial = machine.json(&repo, &["show", "--tools", "--json"]);
    let turns = &partial["invocations"][0]["turns"];
    assert!(turns[0]["outcome"].is_null() && turns[1]["outcome"] == "completed", "{turns}");
    hook("Stop", json!({}));
    hook("SessionStart", json!({"source": "resume"}));
    let sessions = || machine.json(&repo, &["sessions", "--json"])["sessions"].clone();
    let (session, steps) = (sessions()[0].clone(), sessions()[0]["invocations"].clone());
    assert_eq!((&session["client"], steps.as_array().unwrap().len()), (&json!("Codex"), 2));
    for (name, count) in [("prompts", 1), ("tools", 2), ("failed", 0), ("unknown", 2), ("subagents", 1)] {
        assert_eq!(steps[0]["agent"][name], count, "{name} in {steps}");
    }
    let shown = machine.read(&repo, &["show", steps[0]["id"].as_str().unwrap(), "--tools"]);
    for part in ["Codex turn (hooks)  completed  ·  tool entries 1", "Codex subagent turn (hooks)  completed  ·  tool entries 1"] {
        assert!(shown.contains(part), "{shown}");
    }
    assert_eq!(shown.matches("command_execution  finished, result not reported").count(), 2, "{shown}");

    // A result can arrive under another turn, and is none by itself.
    hook("PreToolUse", json!({"tool_name":"Bash","tool_use_id":"later"}));
    hook("PostToolUse", json!({"tool_name":"Bash","tool_use_id":"later","turn_id":"delivery"}));
    let late = machine.json(&repo, &["show", steps[1]["id"].as_str().unwrap(), "--tools", "--json"]);
    let turns = late["invocations"][0]["turns"].as_array().unwrap();
    assert_eq!(turns.len(), 1);
    assert!(turns[0]["tools"][0]["finish"].is_string());

    // agy starts it elsewhere, names the folder in its message, and only says when a turn starts. Its
    // command goes on in the background, and ends during the next turn.
    let message = |hook: &str| json!({"conversationId": "private-7", "rootConversationId": "private-7", "hookEventName": hook,
                                      "cwd": repo.join("src"), "lastUserInput": "a private word"});
    let hook = |hook: &str, more: Value| machine.call(&mut machine.command(Path::new("/"), "sh"), &agy, message(hook), more);
    let tool = |name: &str, more: Value| {
        let mut call = json!({"toolCall": {"id": "private-8", "name": "run_command", "args": {"CommandLine": "a private word"}}});
        call.as_object_mut().unwrap().extend(more.as_object().unwrap().clone());
        hook(name, call);
    };
    hook("SessionStart", json!({}));
    for turn in 0..2 {
        for request in 0..2 { hook("PreInvocation", json!({"invocationNum": request})); }
        if turn == 0 { tool("PreToolUse", json!({})); } else {
            tool("PostToolUse", json!({"error": "", "result": "Duration: 6s\nCommand exited with code 1.\n\na private word"}));
        }
        hook("Stop", json!({"terminationReason": "NO_TOOL_CALL"}));
    }
    let step = sessions()[0]["invocations"][0].clone();
    assert_eq!((&step["agent"]["client"], &step["agent"]["turns"], &step["agent"]["failed"]), (&json!("agy"), &json!(2), &json!(1)));
    assert!(step["agent"].get("prompts").is_none());
    let turns = machine.json(&repo, &["show", step["id"].as_str().unwrap(), "--tools", "--json"])["invocations"][0]["turns"].clone();
    assert_eq!((turns.as_array().unwrap().len(), &turns[0]["tools"][0]["status"], &turns[1]["tools"]), (2, &json!("failed"), &json!([])));
    assert!(machine.read(&repo, &["sessions"]).contains("agy  2 turns, 1 tool call (1 failed), last active 2"));

    // One flush holds A, B, A. The last event of A is the last one for the client.
    hook("PreInvocation", json!({"invocationNum": 0}));
    hook("PreInvocation", json!({"invocationNum": 0, "conversationId": "private-9", "rootConversationId": "private-9"}));
    hook("Stop", json!({"terminationReason": "NO_TOOL_CALL"}));
    let shown = machine.read(&repo, &["agents"]);
    let events = machine.json(&repo, &["events", "--source", "hook/agy", "--json"]);
    let last = events.as_array().unwrap().iter().rev().find(|e| e["kind"] == "TurnStopped").unwrap();
    assert!(shown.lines().any(|line| line.contains("agy ") && line.ends_with(last["occurred"].as_str().unwrap())), "{shown}");

    // Its project is known only from the message, so what there is of one has to do.
    let broken = format!(r#"printf %s '{{"conversationId":"private-7","cwd":"{}","result":"a private wo' | {{ {agy}; }}"#, repo.display());
    for _ in 0..2 { machine.call(&mut machine.command(Path::new("/"), "sh"), &broken, json!({}), json!({})); }
    // The row has all conversations with agy. Whether another one reports before the loss is known or after, its
    // event is the last one, and the loss keeps a time of its own.
    for conversation in ["private-10", "private-11"] {
        hook("SessionStart", json!({"conversationId": conversation, "rootConversationId": conversation}));
        machine.later();
        let shown = machine.read(&repo, &["agents"]);
        assert_eq!(shown.matches("last event in this worktree 2").count(), 2, "{shown}");
        let events = machine.json(&repo, &["events", "--source", "hook/agy", "--json"]);
        let last = |kind: &str| events.as_array().unwrap().iter().rev().find(|e| e["kind"] == kind).unwrap()["occurred"].clone();
        let row = format!("last event in this worktree {}, some events were lost, the last at {}\n",
                          last("SessionStarted").as_str().unwrap(), last("EventLost").as_str().unwrap());
        assert!(shown.contains(&row), "{row}{shown}");
    }
    // Each row in the status uses its own last event. A missing payload in
    // one session leaves the other session and the other clients readable.
    let directory = PathBuf::from(machine.read(&repo, &["path"]).trim());
    let claude = machine.line();
    machine.hook(&claude, &repo, "healthy", "SessionStart", json!({}));
    let before = machine.state();
    machine.hook(&claude, &repo, "missing", "Stop", json!({}));
    let added = machine.state();
    let payload = added.keys().find(|path| path.parent() == Some(directory.as_path())
        && path.file_name().unwrap().to_string_lossy().starts_with("data-") && !before.contains_key(*path)).unwrap();
    fs::remove_file(payload).unwrap();
    let running = ["healthy", "missing"].map(|session| json!({"cwd":repo, "sessionId":session, "startedAt":1}));
    fs::write(machine.path("running"), json!(running).to_string()).unwrap();
    let shown = machine.read(&repo, &["agents"]);
    assert_eq!(shown.matches("cannot read what has arrived").count(), 1, "{shown}");
    assert_eq!(shown.matches("last event ").count(), 3, "{shown}");
    // Once that session goes on, its row is back, and what cannot be read counts as lost.
    machine.hook(&claude, &repo, "missing", "Stop", json!({}));
    let shown = machine.read(&repo, &["agents"]);
    assert_eq!(shown.matches(", some events were lost, the last at an unknown time\n").count(), 1, "{shown}");
    for (path, bytes) in machine.state() {
        for secret in ["private", "payments/src"] {
            assert!(!bytes.windows(secret.len()).any(|part| part == secret.as_bytes()), "{secret} in {path:?}");
        }
    }
    machine.read(&repo, &["agents", "off"]);
    for file in &settings { assert_eq!(read(file), json!({})); }
    assert_eq!(machine.settings(), OWN);

    // JSON cannot name every path, and then Codex cannot be asked about it.
    use std::os::unix::ffi::OsStrExt;
    let raw = machine.path("").join(std::ffi::OsStr::from_bytes(b"project-\xff"));
    fs::create_dir(&raw).unwrap();
    machine.git(&raw, &["init", "-q"]);
    let on = machine.read(&raw, &["agents", "on"]);
    assert!(on.contains("did not say whether you approved"), "{on}");
    machine.read(&raw, &["agents", "off"]);
}

/// A command finds the session by itself. Neither the agent nor the user has to pass it on.
#[test]
fn what_an_agent_runs_joins_its_session_and_nobody_elses() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let repo = machine.repository("payments");
    let run = |client: &str, variables: &[(&str, &str)], command: &[&str]| machine.command(&repo, client)
        .envs(variables.iter().copied()).args(command).output().unwrap();
    let own = ("CLAUDE_CODE_SESSION_ID", "conversation-1");
    let ask = ["run", "itl", "agents", "session"];
    assert!(!run("claude", &[own], &ask).status.success());
    machine.read(&repo, &["agents", "on"]);
    let session = good(run("claude", &[own], &ask)).trim().to_owned();

    // What a program records stays as the program declared it, so a retry from elsewhere still matches.
    let append = |key: &str| format!("echo '{}' | itl events append",
        json!([{"source": "jobs", "key": key, "kind": "JobSubmitted", "version": 1, "inputs": [], "data": {}}]));
    good(run("claude", &[own], &["run", "sh", "-c", &append("one")]));
    assert_eq!(good(run("sh", &[], &["-c", &append("one")])), "{\"added\":[]}\n");
    // Any of these can be the first that this history hears of the conversation.
    assert!(machine.read(&repo, &["show", &session]).contains("  1 event recorded by its commands"));
    good(run("claude", &[own], &["run", "itl", "run", "--label", "check", "--", "true"]));
    for name in ["UserPromptSubmit", "Stop"] { machine.hook(&machine.line(), &repo, "conversation-1", name, json!({"prompt_id": "p"})); }
    let sessions = machine.json(&repo, &["sessions", "--json"])["sessions"].clone();
    let steps = sessions[0]["invocations"].as_array().unwrap();
    assert_eq!((sessions.as_array().unwrap().len(), sessions[0]["id"].as_str().unwrap()), (1, session.as_str()));
    assert_eq!((&steps[0]["label"], &steps[0]["agent"], &steps[1]["agent"]["prompts"]), (&json!("check"), &Value::Null, &json!(1)));

    // Codex and agy also name the call, as their hooks do. An agent that another one started is the nearer one.
    // In its sandbox, agy runs under another name.
    machine.script("codex", &client(""));
    machine.shell("mkdir sandbox && cp /bin/sh sandbox/agy && ln -s agy sandbox/exe", &[]);
    let codex = json!({"session_id": "conversation-2", "turn_id": "t", "hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_use_id": "call-2"});
    let agy = json!({"conversationId": "conversation-3", "hookEventName": "PreToolUse", "cwd": repo, "toolCall": {"id": "call-3", "name": "run_command"}});
    for (line, message) in [("itl hook codex", codex), ("itl hook agy", agy)] {
        machine.call(&mut machine.command(&repo, "sh"), line, message, json!({}));
    }
    let submitted = good(run("claude", &[own, ("CODEX_SESSION_ID", "conversation-2"), ("CODEX_TOOL_CALL_ID", "call-2")],
             &["run", "codex", "run", "sh", "-c", &append("two")]));
    good(run(machine.path("sandbox/exe").to_str().unwrap(),
             &[own, ("ANTIGRAVITY_CONVERSATION_ID", "conversation-3"),
               ("ANTIGRAVITY_SOURCE_METADATA", r#"{"tool":{"toolCall":{"id":"call-3"}}}"#)], &["-c", &append("three")]));
    // A job can already have a result when the hook's tool start is still queued.
    let job = serde_json::from_str::<Value>(&submitted).unwrap()["added"][0].clone();
    let result = json!([{"source":"jobs", "key":"result", "kind":"Finished", "version":1, "inputs":[job], "data":{}}]);
    let added = good(run("sh", &[], &["-c", &format!("echo '{result}' | itl events append")]));
    let result = serde_json::from_str::<Value>(&added).unwrap()["added"][0].clone();
    let events = |args: &[&str]| machine.json(&repo, &[&["events", "--json"], args].concat()).as_array().unwrap().clone();
    let jobs = events(&["--kind", "JobSubmitted"]);
    assert_eq!(jobs.iter().map(|job| (&job["key"], &job["inputs"])).collect::<Vec<_>>(),
               [(&json!("one"), &json!([])), (&json!("two"), &json!([])), (&json!("three"), &json!([]))]);
    assert_eq!((&jobs[0]["session"], &jobs[0]["call"]), (&json!(session), &Value::Null));
    for (job, source) in [(&jobs[1], "hook/codex"), (&jobs[2], "hook/agy")] {
        // The start of the call waits in the queue, so it comes after the job.
        let lineage = events(&["--from", job["id"].as_str().unwrap()]);
        let last = lineage.last().unwrap();
        assert_eq!((&lineage[0], &last["source"], &last["id"]), (job, &json!(source), &job["call"]));
        if source == "hook/codex" {
            assert_eq!((lineage.len(), &lineage[1]["id"]), (3, &result));
            assert_eq!(events(&["--from", result.as_str().unwrap(), "--kind", "ToolStarted"]), std::slice::from_ref(last));
        } else {
            assert_eq!(lineage.len(), 2);
        }
        assert_eq!(events(&["--session", job["session"].as_str().unwrap()]), lineage);
    }
    let shown = machine.read(&repo, &["show", &session]);
    assert!(shown.contains("  ·  Claude  ·  ") && shown.contains("  label \"check\"  Exit(0)")
        && shown.contains("  1 event recorded by its commands"), "{shown}");
    // The command itself is no agent, whoever ran it.
    let clients: Vec<_> = machine.json(&repo, &["inference", "--json"])["records"].as_array().unwrap().iter()
        .map(|step| step["client"].clone()).collect();
    assert_eq!(clients, [Value::Null, json!("Claude"), json!("Codex"), Value::Null]);

    // The variables also reach what the agent starts. They alone prove nothing.
    assert!(!run("claude", &[own, ("ITL_HOOKS", "off")], &ask).status.success());
    assert!(!run("claude", &[own], &[&["run", "codex"], &ask[..]].concat()).status.success());
    // An agent that itl run starts is no command of the other one.
    for started in [&["--", "claude", "--version"][..], &["--tools", "claude", "--", "true"]] {
        good(run("claude", &[own], &[&["run", "itl", "run"], started].concat()));
    }
    assert_eq!(machine.json(&repo, &["sessions", "--json"])["sessions"].as_array().unwrap().len(), 5);
    // A long conversation shows its latest commands. Anybody can add one by hand.
    for _ in 0..11 { machine.read(&repo, &["run", "--session", &session, "--", "true"]); }
    let shown = machine.read(&repo, &["show", &session]);
    assert_eq!((shown.matches("Exit(0)").count(), shown.matches("  2 earlier commands").count()), (10, 1), "{shown}");
    assert_eq!(machine.read(&repo, &["show", &session, "--tools"]).matches("Exit(0)").count(), 12);

    // A full batch has no room for the session itself, and the largest event none for the note. Neither fails for that.
    let other = machine.repository("orders");
    machine.read(&other, &["agents", "on"]);
    let event = |key: String, text: String| json!({"source": "s", "key": key, "kind": "K", "version": 1, "occurred": null, "inputs": [], "data": {"t": text}});
    let frame = json!([{"recorded_ms": 1_000_000_000_000_u64, "event": event("large".into(), String::new())}]).to_string().len();
    let large = event("large".into(), "x".repeat(1024 * 1024 - frame));
    for batch in [(0..4095).map(|i| event(i.to_string(), String::new())).collect(), vec![large]] {
        fs::write(other.join("batch.json"), json!(batch).to_string()).unwrap();
        good(machine.command(&other, "claude").env(own.0, own.1).args(["run", "sh", "-c", "itl events append < batch.json"]).output().unwrap());
    }

    // A command without an exit yet is still a command. A pinned view must
    // distinguish it from the client's own launch even after the exit arrives.
    let during = good(run("claude", &[own], &["run", "itl", "run", "--", "itl", "inference", "--json"]));
    let during: Value = serde_json::from_str(&during).unwrap();
    let records = during["records"].as_array().unwrap();
    assert_eq!(records.last().unwrap()["client"], Value::Null);
    assert_eq!(records[1]["client"], "Claude");
    assert_eq!(machine.json(&repo, &["inference", "--at", during["revision"].as_str().unwrap(), "--json"]), during);

    // Without a recorded start the ID is just a hint. A different kind
    // of observation that uses it later does not become this job's caller.
    let added = good(run("codex", &[("CODEX_SESSION_ID", "conversation-2"), ("CODEX_TOOL_CALL_ID", "missing")],
                         &["run", "sh", "-c", &append("unconfirmed")]));
    let added: Value = serde_json::from_str(&added).unwrap();
    let id = added["added"][0].as_str().unwrap();
    let job = machine.json(&repo, &["events", "inspect", id, "--json"]);
    let missing = job["call"].as_str().unwrap();
    machine.read(&repo, &["run", "--once", missing, "--", "true"]);
    assert!(events(&["--from", missing]).is_empty());
    assert!(!machine.read(&repo, &["events", "inspect", id]).contains("its tool call"));

    let state = machine.state();
    assert!(!state.values().any(|bytes| String::from_utf8_lossy(bytes).contains("conversation-")));
    // A sandbox can keep a command from the history. If Codex reads that in the words of the system, it hides
    // whatever else a failed test has printed.
    let histories: Vec<_> = state.keys().filter(|path| path.ends_with("writer.lock")).map(|path| path.parent().unwrap()).collect();
    let writable = |mode| for dir in &histories { fs::set_permissions(dir, fs::Permissions::from_mode(mode)).unwrap(); };
    // A writable directory without search permission and a non-private
    // directory both fail the writer's own checks.
    for mode in [0o600, 0o755] {
        writable(mode);
        assert!(!run("claude", &[own], &ask).status.success());
    }
    writable(0o500);
    let refused = [run("claude", &[own], &ask), run("claude", &[own], &["run", "itl", "run", "--", "false"])];
    writable(0o700);
    for out in refused {
        let said = String::from_utf8_lossy(&out.stderr);
        assert!(!out.status.success() && said.contains("may not write to ") && !said.contains("os error"), "{said}");
    }
}

/// Kinds of a project's own. Nothing about a commit is built in.
const KINDS: &str = r#"
schema = "itl-events/v1"
[Asked]
version = 1
role = "input"
says = "Somebody asks for it"
facts = { made = "git" }
keys = { commit = "made" }
[Refused]
version = 1
role = "outcome"
facts = { reason = ["checks", "paused"] }
[Landed]
version = 1
role = "outcome"
facts = { line = "git" }
keys = { commit = "line" }
"#;

#[test]
fn shared_links_check_the_journal_and_the_kind_of_record() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let repo = machine.repository("project");
    let head = machine.git(&repo, &["rev-parse", "HEAD"]).trim().to_owned();
    machine.read(&repo, &["agents", "on"]);
    machine.hook(&machine.line(), &repo, "here", "SessionStart", json!({}));
    let session = machine.json(&repo, &["sessions", "--json"])["sessions"][0]["id"].clone();
    // A command in this checkout happens to have the ID of a different conversation.
    let other = good(machine.command(&repo, "claude").env("CLAUDE_CODE_SESSION_ID", "elsewhere")
        .args(["run", "itl", "agents", "session"]).output().unwrap());
    machine.read(&repo, &["run", "--once", other.trim(), "--", "true"]);

    machine.read(&repo, &["work", "init"]);
    fs::create_dir_all(repo.join(".itl/events")).unwrap();
    fs::write(repo.join(".itl/events/test.toml"), format!(r#"{KINDS}
[Named]
version = 1
role = "input"
facts = {{ label = "name" }}
keys = {{ commit = "label" }}
"#)).unwrap();
    machine.read(&repo, &["work", "kinds", "update", "--by", "person"]);
    let request = json!({"id":"one", "by":{"kind":"service","id":"worker","known":"process"}, "changes":[
        {"record":{"id":"ask","kind":"Asked","version":1,"item":"same","inputs":[],"data":{"made":head},
                   "actor":{"kind":"agent","id":"elsewhere","client":"claude","known":"session"}}},
        {"record":{"id":"foreign","kind":"Refused","version":1,"item":"same","inputs":[{"in":"another","id":"ask"}],
                   "data":{"reason":"paused"},"actor":{"kind":"unknown"}}},
        {"record":{"id":"local","kind":"Refused","version":1,"item":"same","inputs":["ask"],
                   "data":{"reason":"checks"},"actor":{"kind":"unknown"}}},
        {"record":{"id":"ambiguous","kind":"Named","version":1,"item":"another","inputs":[],
                   "data":{"label":"--help"},"actor":{"kind":"agent","id":"here","known":"stated"}}}
    ]});
    let mut child = machine.command(&repo, "itl").args(["work", "apply"])
        .env("ITL_EVENT_INVOCATION", session.as_str().unwrap()).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    child.stdin.take().unwrap().write_all(request.to_string().as_bytes()).unwrap();
    good(child.wait_with_output().unwrap());
    let why = machine.read(&repo, &["why", &head]);
    assert!(why.contains("itl work show local") && !why.contains("itl work show foreign"), "{why}");
    assert!(!why.contains(&format!("itl show {}", other.trim())) && !why.contains("from this command"), "{why}");
    let report = machine.json(&repo, &["why", &head, "--json"]);
    assert_eq!(report["shared"]["events"].as_array().unwrap().len(), 2);
    let shown = machine.read(&repo, &["show", session.as_str().unwrap()]);
    assert!(shown.contains("ambiguous") && shown.contains("client not recorded"), "{shown}");
    assert!(!shown.contains("itl why --help"), "{shown}");
}

// guards: esc-e5515bfbb4874edd8309c3e3582822f5
#[test]
fn a_call_waiting_in_another_checkout_stays_pending_until_its_own_hook_writes_it() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let (reader, producer) = (machine.repository("project"), machine.path("producer"));
    let foreign = machine.repository("elsewhere");
    machine.git(&reader, &["worktree", "add", "-q", "--detach", producer.to_str().unwrap()]);
    for repo in [&reader, &foreign] { machine.read(repo, &["agents", "on"]); }
    machine.script("codex", &client(""));
    machine.read(&reader, &["work", "init"]);
    fs::create_dir_all(reader.join(".itl/events")).unwrap();
    fs::write(reader.join(".itl/events/test.toml"), KINDS).unwrap();
    machine.read(&reader, &["work", "kinds", "update", "--by", "person"]);
    let commit = machine.git(&reader, &["rev-parse", "HEAD"]).trim().to_owned();
    let actor = json!({"kind":"agent","client":"codex","id":"worker","known":"session"});
    let request = json!({"id":"ask-once","by":actor,"changes":[{"record":{
        "id":"ask","kind":"Asked","version":1,"item":"change","inputs":[],"actor":actor,"data":{"made":commit}
    }}]});
    let hook = |at: &Path, name: &str| machine.call(&mut machine.command(at, "sh"), "itl hook codex",
        json!({"session_id":"worker","turn_id":"turn","hook_event_name":name,"tool_name":"Bash","tool_use_id":"cmd"}), json!({}));
    // An earlier event names the agent but was recorded by a service.
    let prior = json!({"id":"before","by":{"kind":"service","id":"worker","known":"process"},
        "changes":[{"record":{"id":"earlier","kind":"Asked","version":1,"item":"another",
        "inputs":[],"actor":actor,"data":{"made":commit}}}]});
    let mut child = machine.command(&reader, "itl").args(["work", "apply"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    child.stdin.take().unwrap().write_all(prior.to_string().as_bytes()).unwrap();
    good(child.wait_with_output().unwrap());
    hook(&foreign, "PreToolUse");
    good(machine.command(&producer, "codex").env("CODEX_SESSION_ID", "worker").env("CODEX_TOOL_CALL_ID", "cmd")
        .args(["run", "sh", "-c", &format!("echo '{request}' | itl work apply")]).output().unwrap());
    let why = || machine.read(&reader, &["why", &commit]);
    assert!(!why().contains("tool call pending"));
    hook(&foreign, "Stop");
    assert!(!why().contains("itl events inspect"));
    let unrelated = machine.json(&reader, &["why", &commit, "--json=v2"]);
    assert_eq!(unrelated["calls"].as_array().unwrap().len(), 1);
    assert_eq!(unrelated["calls"][0]["state"], "unresolved");
    assert!(unrelated["calls"][0].get("journal").is_none());
    hook(&producer, "PreToolUse");
    let journal = PathBuf::from(machine.read(&producer, &["path"]).trim());
    let queue = journal.join("queue");
    let before = machine.files(&queue);
    assert_eq!(before.len(), 1);
    let waiting = why();
    assert!(waiting.contains("tool call pending") && !waiting.contains("none of the") && !waiting.contains("itl events inspect"), "{waiting}");
    let live = || machine.read(&reader, &["why", &commit, "--json=v2"]);
    let saved = machine.path("pending.json");
    let first = live();
    fs::write(&saved, &first).unwrap();
    let report: Value = serde_json::from_str(&first).unwrap();
    assert_eq!(report["calls"].as_array().unwrap().len(), 1);
    assert_eq!(report["calls"][0]["state"], "pending", "{report}");
    assert_eq!(report["calls"][0]["journal"], journal.file_name().unwrap().to_str().unwrap());
    assert!(report["calls"][0]["id"].is_string());
    assert_eq!(report["calls"][0]["id"], unrelated["calls"][0]["id"]);
    assert_eq!(report["coverage"]["freshness"], "incomplete");
    assert_eq!(live(), first);
    assert_eq!(machine.files(&queue), before);
    hook(&producer, "Stop");
    let ready = why();
    assert!(!ready.contains("tool call pending") && ready.matches("itl events inspect").count() == 1, "{ready}");
    let recorded: Value = serde_json::from_str(&live()).unwrap();
    assert_eq!(recorded["calls"].as_array().unwrap().len(), 1);
    assert_eq!(recorded["calls"][0]["state"], "recorded", "{recorded}");
    assert_eq!(recorded["calls"][0]["id"], report["calls"][0]["id"]);
    assert_eq!(recorded["calls"][0]["journal"], report["calls"][0]["journal"]);
    // Advance the shared journal too. The saved observation stays provisional.
    let later = json!({"id":"unrelated", "by":actor,"changes":[{"put":{"name":"later","value":true,"expect":0}}]});
    let mut child = machine.command(&reader, "itl").args(["work", "apply"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    child.stdin.take().unwrap().write_all(later.to_string().as_bytes()).unwrap();
    good(child.wait_with_output().unwrap());
    assert_eq!(machine.read(&reader, &["why", &commit, "--as-of", saved.to_str().unwrap()]), first);
    machine.git(&reader, &["worktree", "remove", producer.to_str().unwrap()]);
    let retained: Value = serde_json::from_str(&live()).unwrap();
    assert_eq!(retained["calls"], recorded["calls"]);
}

#[test]
fn pinned_provenance_checks_repository_and_withdrawals_across_worktrees() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let (a, b) = (machine.repository("checkout"), machine.path("linked"));
    machine.git(&a, &["worktree", "add", "-q", "--detach", b.to_str().unwrap()]);
    let commit = machine.git(&a, &["rev-parse", "HEAD"]).trim().to_owned();
    let live = |repo: &Path| machine.read(repo, &["why", &commit, "--json=v2"]);
    let saved = machine.path("answer.json");
    let replay = |repo: &Path| machine.itl(repo, &["why", &commit, "--as-of", saved.to_str().unwrap()]);
    let withheld = || {
        for refused in [replay(&a), machine.itl(&a, &["why", &commit, "--collaboration", "--as-of", saved.to_str().unwrap()]),
                        machine.itl(&b, &["why", &commit, "--review-since", saved.to_str().unwrap(), "--json"])] {
            assert_eq!(refused.status.code(), Some(3));
            assert!(refused.stdout.is_empty() && String::from_utf8_lossy(&refused.stderr).contains("withheld"));
        }
    };
    machine.read(&b, &["run", "--label", "private-label", "--", "true", "private-argument"]);
    let sessions = machine.json(&b, &["sessions", "--json"]);
    let session = &sessions["sessions"][0];
    machine.read(&b, &["link", session["id"].as_str().unwrap(), &commit]);
    let first = live(&a);
    assert_eq!(first, live(&b));
    let one: Value = serde_json::from_str(&first).unwrap();
    assert_eq!(one["assertions"].as_array().unwrap().len(), 1, "{one}");
    let broad = machine.collaboration(&a, &one);
    assert!(broad.contains("whole session") && !broad.contains("command "));
    assert!(broad.contains("No writer record") && broad.contains("Maker      not on record"));
    fs::write(&saved, &first).unwrap();
    let invocation = session["invocations"][0]["id"].as_str().unwrap();
    let link = || machine.read(&b, &["link", "--invocation", invocation, &commit]);
    link();
    let second = live(&a);
    let mut two: Value = serde_json::from_str(&second).unwrap();
    assert_eq!(two["assertions"].as_array().unwrap().len(), 2, "{two}");
    assert_eq!(good(replay(&b)), first);
    assert_eq!(replay(&machine.repository("foreign")).status.code(), Some(2));
    two["snapshot"]["sources"] = json!({"../../untrusted":null});
    fs::write(&saved, two.to_string()).unwrap();
    assert_eq!(replay(&a).status.code(), Some(2));
    fs::write(&saved, &second).unwrap();
    let direct = two["assertions"][1]["id"].as_str().unwrap();
    machine.read(&b, &["withdraw", direct]);
    let now: Value = serde_json::from_str(&live(&a)).unwrap();
    assert_eq!(now["assertions"][0], one["assertions"][0]);
    let withdrawal = now["assertions"][1]["withdrawn_by"].as_str().unwrap();
    let text = machine.collaboration(&a, &now);
    assert_eq!(text, machine.read(&a, &["why", &commit, "--collaboration"]));
    assert!(text.contains("1 active  ·  1 withdrawn") && !text.contains("private-"), "{text}");
    assert!(text.lines().any(|s| s.contains("active") && s.contains("whole session") && s.contains(&session["id"].as_str().unwrap()[..12])));
    assert!(text.lines().any(|s| s.contains(&direct[..12]) && s.contains("withdrawn") && s.contains(&invocation[..12])
        && s.contains(&withdrawal[..12])), "{text}");
    assert_eq!(machine.collaboration(&a, &one), broad);
    withheld();

    machine.read(&b, &["run", "--", "true"]);
    assert_eq!(machine.collaboration(&b, &now), text);
    link();
    let again: Value = serde_json::from_str(&live(&a)).unwrap();
    let fresh = &again["assertions"][2];
    assert_eq!(fresh["invocation"], invocation);
    assert_ne!(fresh["id"], direct);
    let relinked = machine.collaboration(&a, &again);
    assert!(relinked.lines().any(|s| s.contains("active") && s.contains(&fresh["id"].as_str().unwrap()[..12])));
    assert!(relinked.lines().any(|s| s.contains("withdrawn") && s.contains(&direct[..12])));
    assert_eq!(machine.collaboration(&a, &now), text);
    withheld();
    fs::write(&saved, &first).unwrap();
    machine.read(&b, &["withdraw", one["assertions"][0]["id"].as_str().unwrap()]);
    assert!(machine.json(&a, &["why", &commit, "--json=v2"])["assertions"][0]["withdrawn_by"].is_string());
    withheld();
}

#[test]
fn a_commit_and_a_session_show_what_the_shared_journal_has_of_them() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    for name in ["codex", "agy"] { machine.script(name, &client("")); }
    let (one, two) = (machine.repository("payments"), machine.path("other"));
    machine.git(&one, &["worktree", "add", "-q", two.to_str().unwrap()]);
    let commit = |name: &str| {
        machine.git(&one, &["-c", "user.name=A", "-c", "user.email=a@example.invalid", "commit", "-q", "--allow-empty", "-m", name]);
        machine.git(&one, &["rev-parse", "HEAD"]).trim().to_owned()
    };
    let (made, landed, from_a_run, from_nowhere) = (commit("made"), commit("landed"), commit("from a run"), commit("from nowhere"));

    // Claude Code works in one checkout and Codex in the other.
    machine.read(&one, &["agents", "on"]);
    for hook in ["UserPromptSubmit", "Stop"] { machine.hook(&machine.line(), &one, "claude-1", hook, json!({"prompt_id": "p"})); }
    for hook in ["PreToolUse", "Stop"] {
        let call = json!({"session_id": "codex-1", "turn_id": "t", "hook_event_name": hook, "tool_name": "Bash", "tool_use_id": "call-1"});
        machine.call(&mut machine.command(&two, "sh"), "itl hook codex", call, json!({}));
    }
    let session = |dir: &Path| machine.json(dir, &["sessions", "--json"])["sessions"][0]["id"].as_str().unwrap().to_owned();
    let (claude, codex) = (session(&one), session(&two));

    // Without such a journal nobody hears of it. Neither does a reader if it has nothing to say.
    let why = |dir: &Path, commit: &str| machine.read(dir, &["why", commit]);
    let (plain, open) = (why(&one, &made), machine.read(&one, &["show", &claude]));
    let report = || machine.json(&one, &["why", &made, "--json"]);
    assert!(report().get("shared").is_none());
    let shared = PathBuf::from(machine.json(&one, &["work", "init"])["path"].as_str().unwrap());
    assert_eq!((why(&one, &made), machine.read(&one, &["show", &claude])), (plain.clone(), open.clone()));
    assert_eq!(report()["shared"], json!({"events": [], "more": 0}));
    fs::create_dir_all(one.join(".itl/events")).unwrap();
    fs::write(one.join(".itl/events/test.toml"), KINDS).unwrap();
    machine.read(&one, &["work", "kinds", "update", "--by", "person"]);

    let record = |dir: &Path, variables: &[(&str, &str)], run: &str, id: &str, kind: &str, item: &str, inputs: &[&str], data: Value| {
        let (conversation, client) = (variables[0].1, variables[0].1.split('-').next().unwrap());
        let actor = json!({"kind": "agent", "client": client, "id": conversation, "known": "session"});
        let event = json!({"id": id, "kind": kind, "version": 1, "item": item, "actor": actor, "inputs": inputs, "data": data});
        let request = json!({"id": format!("request-{id}"), "by": actor, "changes": [{"record": event}]});
        good(machine.command(dir, client).envs(variables.iter().copied())
            .args(["run", "sh", "-c", &format!("echo '{request}' | {run} itl work apply")]).output().unwrap());
    };
    let by_claude = [("CLAUDE_CODE_SESSION_ID", "claude-1")];
    let by_codex = [("CODEX_SESSION_ID", "codex-1"), ("CODEX_TOOL_CALL_ID", "call-1")];
    let by_agy = [("ANTIGRAVITY_CONVERSATION_ID", "agy-1"), ("ITL_HOOKS", "off")];
    record(&one, &by_claude, "", "ask-1", "Asked", "landing/1", &[], json!({"made": made}));
    record(&one, &by_claude, "", "no-1", "Refused", "landing/1", &["ask-1"], json!({"reason": "checks"}));
    record(&two, &by_codex, "", "ask-2", "Asked", "landing/1", &["no-1"], json!({"made": made}));
    record(&two, &by_codex, "", "yes-1", "Landed", "landing/1", &["ask-2"], json!({"line": landed}));
    record(&two, &by_agy, "itl run --events --", "$(ask)", "Asked", "landing/2", &[], json!({"made": from_a_run}));
    record(&two, &by_agy, "", "ask-4", "Asked", "landing/3", &[], json!({"made": from_nowhere}));
    // Something that was made after two landings. It has an item of its own and is no part of either.
    record(&one, &by_claude, "", "page", "Landed", "page/costs", &["yes-1", "$(ask)"], json!({"line": landed}));

    // Both commits of a landing tell the same story, from the first request to what came of the last.
    let story = |commit: &str| why(&one, commit).split_once("In the shared journal\n").unwrap().1.to_owned();
    let first = story(&made);
    assert_eq!(story(&landed), format!("{first}  1 more event names this commit  → itl work list --key commit={landed}\n"));
    let ids: Vec<_> = first.lines().filter_map(|line| line.split_once("  → itl work show ")).map(|(_, id)| id).collect();
    assert_eq!(ids, ["ask-1", "no-1", "ask-2", "yes-1"]);
    for part in ["  Asked  Somebody asks for it  → ", &format!("\n    commit {made}\n"), &format!("\n    commit {landed}\n"), "\n    reason checks\n",
                 &format!("\n    by Claude Code in session {claude}  → itl show {claude}\n")] {
        assert!(first.contains(part), "{part:?} is missing: {first}");
    }

    // This checkout knows Codex from a note and a command. The other has the actual conversation.
    let note = json!([{"source": "s", "key": "k", "kind": "Noted", "version": 1, "inputs": [], "data": {}}]);
    good(machine.command(&one, "codex").envs(by_codex).args(["run", "sh", "-c", &format!("echo '{note}' | itl events append")]).output().unwrap());
    good(machine.command(&one, "codex").envs(by_codex).args(["run", "itl", "run", "--", "true"]).output().unwrap());
    let first = story(&made);
    let follow = |text: &str, line: &str| {
        let line = text.lines().find(|other| other.contains(line)).unwrap_or_else(|| panic!("{line:?} is missing: {text}"));
        good(machine.command(&one, "sh").args(["-c", line.split_once("  → ").unwrap().1]).output().unwrap())
    };
    let opened = follow(&first, &format!("by Codex in session {codex}"));
    assert!(opened.starts_with(&format!("session {codex}  ·  Codex  ·  ")) && opened.contains(", 1 tool call") && !opened.contains("Noted"), "{opened}");
    assert!(follow(&first, "from this command").contains("\"ToolStarted\""));
    // Nobody recorded this conversation, but the run around the command.
    let (run, nowhere) = (story(&from_a_run), story(&from_nowhere));
    assert!(follow(&run, "from this command").contains("  Exit(0)\n") && follow(&run, "Asked").contains(&from_a_run) && !run.contains("so far"), "{run}");
    assert!(nowhere.contains("  ·  none of the 2 journals here has it so far\n") && !nowhere.contains("from this command"), "{nowhere}");

    // A session shows what it did there, and leads on to the commit.
    good(machine.command(&two, "agy").env("ANTIGRAVITY_CONVERSATION_ID", "agy-1").args(["run", "itl", "run", "--", "true"]).output().unwrap());
    for (dir, id, events) in [(&one, claude.clone(), &["ask-1", "no-1", "page"][..]), (&two, codex, &["ask-2", "yes-1"]), (&two, session(&two), &["-- '$(ask)'", "ask-4"])] {
        let shown = machine.read(dir, &["show", &id]);
        let ids: Vec<_> = shown.lines().filter_map(|line| line.split_once("  → itl work show ")).map(|(_, id)| id).collect();
        assert_eq!(ids, events, "{shown}");
        assert!(follow(&shown, "      commit ").contains("In the shared journal\n"));
    }
    let events = report()["shared"]["events"].clone();
    assert_eq!((&events[0]["event"]["id"], &events[0]["session"], events.as_array().unwrap().len()), (&json!("ask-1"), &json!(claude), 4));

    // An earlier moment of this checkout says nothing about the other journal.
    let head = machine.read(&one, &["impact", "--head"]);
    let at = |args: &[&str]| machine.read(&one, &[args, &["--at", head.trim()]].concat());
    assert!(at(&["why", &made]).ends_with("\nThe shared journal is left out, because it has no state that goes with --at or --offline\n"));
    assert!(!at(&["why", &made, "--json"]).contains("shared"));
    // If it is damaged, all the rest stays.
    machine.shell("find \"$1\" -type f | while read -r file; do echo damaged > \"$file\"; done", &[shared.join("events").to_str().unwrap()]);
    for (now, before) in [(why(&one, &made), &plain), (machine.read(&one, &["show", &claude]), &open)] {
        let problem = now.lines().find(|line| line.starts_with("itl cannot read the shared journal (")).unwrap_or_else(|| panic!("{now}"));
        assert_eq!(now.replace(&format!("{problem}\n"), ""), *before);
    }
    assert!(report()["shared"]["error"].as_str().unwrap().starts_with("cannot read the shared journal ("));
}

#[test]
fn a_commit_leads_to_the_recorded_session_that_its_message_names() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let repo = machine.repository("payments");
    machine.read(&repo, &["agents", "on"]);
    let conversation = "90000000-0000-4000-8000-000000000001";
    let hook = |name: &str, more: Value| machine.hook(&machine.line(), &repo, conversation, name, more);
    let call = |name: &str, id: &str| hook(name, json!({"prompt_id": "p", "tool_name": "Bash", "tool_use_id": id}));
    let git = |made: &str, args: &[&str]| {
        good(machine.command(&repo, "git").env("GIT_COMMITTER_DATE", made)
            .args(["-c", "user.name=A", "-c", "user.email=a@example.invalid"]).args(args).output().unwrap());
        machine.git(&repo, &["rev-parse", "HEAD"]).trim().to_owned()
    };
    let commit = |message: &str, made: &str| git(made, &["commit", "-q", "--allow-empty", "-m", message]);
    let trailer = format!("Fix rounding\n\nTrace: {conversation} sha256:{}", "a".repeat(64));

    // The agent commits in its second call. Until then nothing here has such a name.
    hook("UserPromptSubmit", json!({"prompt_id": "p"}));
    for name in ["PreToolUse", "PostToolUse"] { call(name, "t1"); }
    call("PreToolUse", "t2");
    let made = commit(&trailer, "");
    call("PostToolUse", "t2");
    hook("Stop", json!({"prompt_id": "p"}));
    let session = machine.json(&repo, &["sessions", "--json"])["sessions"][0]["id"].as_str().unwrap().to_owned();
    let why = |of: &str| machine.read(&repo, &["why", of]);
    let first = why(&made[..12]);
    let named = format!("commit {made}\n  its message names Claude Code session {session}  → itl show {session}\n    made in the turn of ");
    assert!(first.starts_with(&named) && first.ends_with(" UTC, which had made 2 tool calls by then\n"), "{first}");
    let report = machine.json(&repo, &["why", &made, "--json"])["named"].take();
    assert_eq!((&report[0]["session"], &report[0]["client"], &report[0]["commits"]), (&json!(session), &json!("claude"), &json!([made])));
    assert_eq!((&report[0]["journal"], &report[0]["turn"]["tool_calls"]), (&Value::Null, &json!(2)));

    // It names itself by the ID that itl gave it. What the session does later changes no answer.
    hook("UserPromptSubmit", json!({"prompt_id": "q"}));
    call("PreToolUse", "t3");
    let late = commit(&format!("Session: {session}"), "4000000000 +0000");
    hook("Stop", json!({"prompt_id": "q"}));
    assert_eq!(why(&made), first);
    assert_eq!(why(&late), format!("commit {late}\n  its message names Claude Code session {session}  → itl show {session}\n"));
    // Several agents can have a part in a commit.
    let codex = "20000000-0000-4000-8000-000000000002";
    for name in ["UserPromptSubmit", "Stop"] {
        let message = json!({"session_id": codex, "turn_id": "t", "hook_event_name": name});
        machine.call(&mut machine.command(&repo, "sh"), "itl hook codex", message, json!({}));
    }
    let both = commit(&format!("Trace: {codex}\nTrace: {conversation}"), "4000000000 +0000");
    let clients = machine.json(&repo, &["why", "--json"])["named"].as_array().unwrap().iter().map(|one| one["client"].clone()).collect::<Vec<_>>();
    assert_eq!(clients, ["codex", "claude"]);
    // The start of an ID is no name of a branch.
    machine.git(&repo, &["branch", "cafe123"]);
    assert!(!machine.itl(&repo, &["why", "cafe123"]).status.success());
    let early = commit(&trailer, "1600000000 +0000");
    assert!(why(&early).contains("\n    made before 2") && why(&early).ends_with(", when the recording of this session began\n"), "{}", why(&early));

    // A merge without a name of its own leads to the commits that it brings in. Other words are no sessions.
    machine.git(&repo, &["checkout", "-q", "-b", "side", "main~4"]);
    let other = commit(&format!("Not {} and {}", conversation.replace('9', "8"), "f".repeat(32)), "");
    assert!(why(&other).contains("no active session evidence"));
    let merge = git("", &["merge", "-q", "--no-ff", "-m", "Land it", "main"]);
    assert!(why(&merge).contains(&format!("\n  it brings in {} and 3 more whose messages name Claude Code session {session}  → ", &early[..12])), "{}", why(&merge));
    let log = machine.read(&repo, &["log"]);
    for (commit, label) in [(&merge, &*format!("{session} {}", machine.json(&repo, &["why", &both, "--json"])["named"][0]["session"].as_str().unwrap())), (&other, "no session evidence"), (&made, &session)] {
        assert!(log.contains(&format!("{commit}  {label}\n")), "{log}");
    }

    // Another checkout finds the journal, even if it doesn't have the history behind the merge.
    let clone = machine.path("clone");
    machine.git(&repo, &["checkout", "-q", "main"]);
    let last = git("", &["merge", "-q", "--no-ff", "-m", &trailer, &other]);
    assert_eq!(machine.json(&repo, &["why", "--json"])["named"][0]["commits"], json!([last]));
    machine.git(&machine.path(""), &["clone", "-q", "--depth=1", &format!("file://{}", repo.display()), "clone"]);
    let there = machine.read(&clone, &["why"]);
    let (_, open) = there.lines().nth(1).unwrap().split_once("  → ").unwrap();
    assert!(open.starts_with(&format!("itl show {session} --offline '")), "{there}");
    assert!(good(machine.command(&clone, "sh").args(["-c", open]).output().unwrap()).contains("3 tool calls"));
    let head = machine.read(&repo, &["impact", "--head"]);
    assert!(!machine.read(&repo, &["why", &made, "--at", head.trim()]).contains("names"));
}

#[test]
fn a_non_utf8_journal_path_does_not_hide_a_named_session() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use std::{ffi::OsStr, os::unix::ffi::OsStrExt};
    let machine = machine();
    let repo = machine.repository("test");
    let name = "recorded-conversation";
    let id = machine.git(&repo, &["-c", "user.name=A", "-c", "user.email=a@example.invalid",
        "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", name]);
    let args = ["why", id.trim(), "--json"];
    assert!(machine.json(&repo, &args).get("named").is_none());
    assert!(!machine.path(".local/state/itl").exists());

    machine.read(&repo, &["agents", "on"]);
    machine.hook(&machine.line(), &repo, name, "SessionStart", json!({}));
    let here = machine.json(&repo, &args);
    assert!(here["named"][0].get("journal").unwrap().is_null());
    let other = machine.path("other");
    machine.git(&repo, &["worktree", "add", "-q", "--detach", other.to_str().unwrap(), "HEAD"]);
    let state = machine.path("").join(OsStr::from_bytes(b"state-\xff"));
    good(machine.command(&repo, "cp").arg("-a").arg(machine.path(".local/state")).arg(&state).output().unwrap());
    let output = good(machine.command(&other, "itl").env("XDG_STATE_HOME", state).args(args).output().unwrap());
    let report: Value = serde_json::from_str(&output).unwrap();
    assert_eq!(report["commit"], id.trim());
    assert_eq!(report["named"][0]["session"], here["named"][0]["session"]);
    assert!(report["named"][0].get("journal").is_none());
}

#[test]
fn recorded_commit_origins_stop_at_their_own_call() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let (source, linked) = (machine.repository("project"), machine.path("linked"));
    machine.git(&source, &["worktree", "add", "-q", "--detach", linked.to_str().unwrap()]);
    let elsewhere = machine.repository("different");
    for dir in [&source, &elsewhere] { machine.read(dir, &["agents", "on"]); }
    machine.script("codex", &client(""));

    let hook = |session: &str, turn: &str, name: &str| {
        let message = json!({"session_id":session, "hook_event_name":name, "source":"startup",
                             "tool_name":"Bash", "turn_id":turn, "tool_use_id":turn});
        machine.call(&mut machine.command(&source, "sh"), "itl hook codex", message, json!({}));
    };
    // The client and its hook stay in the first checkout. The command works in another.
    let observe_in = |dir: &Path, session: &str, call: &str, extra: &[(&str, &str)]| -> Value {
        let text = good(machine.command(&source, "codex").env("CODEX_SESSION_ID", session).env("CODEX_TOOL_CALL_ID", call)
            .envs(extra.iter().copied()).args(["run", "sh", "-c", "cd \"$1\" && itl events origin", "sh"])
            .arg(dir).output().unwrap());
        assert!(!text.contains(session) && !text.contains("project"), "{text}");
        serde_json::from_str(&text).unwrap()
    };
    let observe = |session: &str, call: &str, extra: &[(&str, &str)]| observe_in(&linked, session, call, extra);
    let (worker, other) = ("private-worker", "private-other");
    for who in [worker, other] { hook(who, "", "SessionStart"); }
    let begin = |who: &str, turn: &str| {
        hook(who, turn, "UserPromptSubmit");
        hook(who, turn, "PreToolUse");
        let caller = observe(who, turn, &[]);
        assert_eq!(caller["basis"], "observed-call", "{caller}");
        assert!(caller["turn"].is_string() && caller["offset"].is_number() && caller.get("gap").is_none());
        caller
    };
    let first = begin(worker, "first");
    assert_eq!(observe_in(&elsewhere, worker, "first", &[])["basis"], "unavailable");
    assert_eq!(observe(worker, "missing", &[])["basis"], "observed-session");
    assert_eq!(observe(worker, "first", &[("CODEX_THREAD_ID", "child")])["basis"], "observed-session");
    for setting in [("ITL_HOOKS", "off"), ("ITL_WRITER_SERVICE", "worker"), ("ITL_EVENT_INPUT", "selected")] {
        assert_eq!(observe(worker, "first", &[setting])["basis"], "unavailable");
    }
    hook(worker, "first", "Stop");
    let unrelated = begin(other, "first");
    assert_ne!(first["call"], unrelated["call"]);
    hook(other, "first", "Stop");
    // This turn has no tools, but is part of the worker's interval.
    for name in ["UserPromptSubmit", "Stop"] { hook(worker, "middle", name); }
    let prompts = machine.json(&source, &["events", "--kind", "PromptSubmitted", "--json"]);
    let middle = &prompts[2]["data"]["turn"];
    assert!(middle.is_string());
    let second = begin(worker, "last");

    // Emulate the private records in the same Git store. No trailers, relay or running watcher.
    let base = machine.git(&source, &["rev-parse", "HEAD"]).trim().to_owned();
    let mut prepare = writer(&machine, &source);
    let (one, first_record) = prepare(1, worker, &first, &base);
    prepare(2, other, &unrelated, &base);
    let (two, second_record) = prepare(3, worker, &second, &one);
    let why = |root: &Path, oid: &str| {
        let answer = machine.json(root, &["why", oid, "--origins", "--json"]);
        assert_eq!(answer["origins"].as_array().unwrap().len(), 1, "{answer}");
        answer["origins"][0].clone()
    };
    let live = why(&source, &two);
    assert_eq!(live["record"], second_record);
    assert_eq!(live["after"], first_record);
    assert_eq!(live["turns"], json!([middle, second["turn"]]));
    assert_eq!(live["receipt"]["caller"], second);
    assert_eq!(why(&linked, &two), live);
    let report = machine.read(&linked, &["why", &two, "--origins"]);
    assert!(report.contains("2 after record") && !report.contains(worker) && !report.contains(other), "{report}");
    hook(worker, "last", "Stop");
    for name in ["UserPromptSubmit", "Stop"] { hook(worker, "later", name); }
    assert_eq!(why(&source, &two)["turns"], live["turns"]);
    assert_eq!(why(&source, &one)["turns"], json!([first["turn"]]));
    hook(worker, "", "SessionStart");
    assert_eq!(observe(worker, "last", &[]), second);
}

#[test]
fn linked_commands_find_their_hooks_despite_another_sessions_backlog() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let (source, linked) = (machine.repository("project"), machine.path("linked"));
    machine.git(&source, &["worktree", "add", "-q", "--detach", linked.to_str().unwrap()]);
    machine.read(&source, &["agents", "on"]);
    machine.script("agy", &client(""));
    let observe = |from: &Path, client: &str, variables: &[(&str, &str)]| -> Value {
        let out = machine.command(from, client).envs(variables.iter().copied())
            .args(["run", "sh", "-c", "cd \"$1\" && itl events origin", "sh"]).arg(&linked).output().unwrap();
        serde_json::from_str(&good(out)).unwrap()
    };
    // Claude can identify its session without knowing the command's tool ID.
    let own = ("CLAUDE_CODE_SESSION_ID", "claude-1");
    machine.hook(&machine.line(), &source, own.1, "SessionStart", json!({}));
    let claude = observe(&source, "claude", &[own]);
    assert_eq!(claude["basis"], "observed-session");
    assert_eq!(observe(&linked, "claude", &[own, ("CLAUDE_PROJECT_DIR", source.to_str().unwrap())]), claude);

    let hook = |dir: &Path, who: &str, name: &str, call: &str| {
        let data = json!({"conversationId":who, "hookEventName":name, "cwd":dir, "toolCall":{"name":"run_command","id":call}});
        machine.call(&mut machine.command(dir, "sh"), "itl hook agy", data, json!({}));
    };
    let agy_at = |from: &Path, id: &str| {
        let metadata = json!({"tool":{"toolCall":{"id":id}}}).to_string();
        observe(from, "agy", &[("ANTIGRAVITY_CONVERSATION_ID", "agy-1"), ("ANTIGRAVITY_SOURCE_METADATA", &metadata)])
    };
    let agy = |id: &str| agy_at(&source, id);
    for dir in [&source, &linked] { hook(dir, "agy-1", "SessionStart", ""); }
    // A batch of 800 older slots for someone else must not hide our start.
    hook(&source, "someone-else", "PreToolUse", "theirs");
    let [file]: [PathBuf; 1] = machine.queue().try_into().unwrap();
    let (_, rest) = file.file_name().unwrap().to_str().unwrap().split_once('-').unwrap();
    for n in 0..800 { fs::hard_link(&file, file.with_file_name(format!("{n:020}-{rest}"))).unwrap(); }
    hook(&source, "agy-1", "PreToolUse", "here");
    let here = agy("here");
    assert_eq!(here["basis"], "observed-call", "{here}");
    assert_eq!(here["journal"], claude["journal"]);
    assert_eq!(fs::read_dir(file.parent().unwrap()).unwrap().count(), 801);
    hook(&linked, "agy-1", "PreToolUse", "there");
    let there = agy("there");
    assert_eq!(there["basis"], "observed-call", "{there}");
    assert_ne!(there["journal"], here["journal"]);
    // agy's process can start outside the command's repository. Only
    // the destination can supply evidence in that case.
    assert_eq!(agy_at(machine.home.path(), "there"), there);
    let unrelated = machine.repository("unrelated");
    machine.read(&unrelated, &["agents", "on"]);
    hook(&unrelated, "agy-1", "SessionStart", "");
    hook(&unrelated, "agy-1", "PreToolUse", "their-call");
    assert_eq!(agy_at(&unrelated, "there"), there);
    assert_eq!(agy_at(&unrelated, "their-call")["basis"], "observed-session");
    // Neither two sessions nor two matching calls admit a unique answer.
    assert_eq!(agy("unknown")["basis"], "unavailable");
    hook(&linked, "agy-1", "PreToolUse", "here");
    assert_eq!(agy("here")["gap"], "session-unconfirmed");
}

// guards: esc-0ffe4faad3094a1bbfcce8161d3c8311
/// VF-154.3. The first checkout has an interrupted turn with four calls.
/// The same session resumes and commits during its first call in the second.
#[test]
fn same_session_in_two_checkouts_leads_to_the_committing_turn_from_either() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    for interrupted_first in [true, false] {
        committing_turn_from_either(interrupted_first);
    }
}

fn committing_turn_from_either(interrupted_first: bool) {
    let machine = machine();
    let (a, b) = (machine.repository("old"), machine.path("continued"));
    machine.git(&a, &["worktree", "add", "-q", "--detach", b.to_str().unwrap()]);
    machine.read(&a, &["agents", "on"]);
    machine.script("codex", &client(""));
    let who = "same-session-in-both";
    let hook = |root: &Path, event: &str, turn: &str, call: &str| {
        let message = json!({"session_id":who, "turn_id":turn,"hook_event_name":event, "tool_name":"Bash",
                             "source":if root == a { "startup" } else { "resume" }, "tool_use_id":call});
        machine.call(&mut machine.command(root, "sh"), "itl hook codex", message, json!({}));
    };
    // The checkout histories can arrive in either order. The writer names
    // the committing journal even though both calls use the same tool ID.
    let interrupted = || {
        for name in ["SessionStart", "UserPromptSubmit"] { hook(&a, name, "old", ""); }
        for call in ["a", "b", "c", "commit"] { hook(&a, "PreToolUse", "old", call); }
        hook(&a, "Interrupt", "old", "");
    };
    if interrupted_first { interrupted(); }
    for name in ["SessionStart", "UserPromptSubmit"] { hook(&b, name, "new", ""); }
    hook(&b, "PreToolUse", "new", "commit");
    if !interrupted_first { interrupted(); }
    let out = machine.command(&b, "codex").env("CODEX_SESSION_ID", who).env("CODEX_TOOL_CALL_ID", "commit")
        .args(["run", "itl", "events", "origin"]).output().unwrap();
    let caller: Value = serde_json::from_str(&good(out)).unwrap();
    assert_eq!(caller["basis"], "observed-call");
    let base = machine.git(&b, &["rev-parse", "HEAD"]);
    let (made, _) = writer(&machine, &b)(1, who, &caller, base.trim());
    let check = |repo: &Path, revision: &str| {
        let report = machine.json(repo, &["why", revision, "--json"]);
        let named = &report["named"][0];
        assert_eq!(named["turn"]["tool_calls"], 1, "{report}");
        assert_eq!(named["journal"].is_null(), repo == b);
        let text = machine.read(repo, &["why", revision]);
        assert!(text.contains("1 tool call") && !text.contains("4 tool calls"), "{text}");
        named["turn"].clone()
    };
    assert_eq!(check(&a, &made), check(&b, &made));
    let origins = |repo: &Path| machine.json(repo, &["why", &made, "--origins", "--json"]);
    let report = origins(&a);
    assert_eq!(report, origins(&b));
    assert_eq!(report["origins"][0]["turns"], json!([caller["turn"]]));
    assert_eq!(report["origins"][0]["receipt"]["caller"], caller);
    let v2 = machine.json(&a, &["why", &made, "--json=v2", "--tools"]);
    assert_eq!(v2["origins"][0]["tools"][0]["id"], caller["call"], "{v2}");
    assert_eq!(v2["origins"][0]["turns"], report["origins"][0]["turns"]);
    assert_eq!(v2, machine.json(&b, &["why", &made, "--json=v2", "--tools"]));

    // A timestamp strictly after the interrupt leaves only B's call
    // open. No sleep or dependency on a second boundary in this fixture.
    let legacy = good(machine.command(&b, "git").env("GIT_COMMITTER_DATE", "4000000000 +0000")
        .args(["-c", "user.name=A", "-c", "user.email=a@example.invalid",
               "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", who]).output().unwrap());
    assert_eq!(check(&a, legacy.trim()), check(&b, legacy.trim()));
    // If both journals have a plausible turn, neither has priority.
    hook(&a, "UserPromptSubmit", "other", "");
    hook(&a, "PreToolUse", "other", "another");
    for repo in [&a, &b] {
        let row = &machine.json(repo, &["why", legacy.trim(), "--json"])["named"][0];
        assert!(row["turn"].is_null() && row.get("journal").is_none() && row["recorded_since"].is_string(), "{row}");
        assert!(machine.read(repo, &["why", legacy.trim()]).contains("turn unresolved"));
    }
    hook(&b, "PreToolUse", "new", "later");
    hook(&b, "Stop", "new", "");
    let merge = machine.git(&a, &["-c", "user.name=A", "-c", "user.email=a@example.invalid",
        "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-p", &made, "-m", "integrate"]);
    // The merge brings in a message. Only that exact commit owns the call.
    let direct = check(&a, &made);
    for repo in [&a, &b] {
        assert_eq!(check(repo, &made), direct);
        assert_eq!(check(repo, merge.trim()), direct);
    }
}

// Private writer records in this repository's Git store. No trailers or relay.
fn writer<'a>(machine: &'a Machine, repo: &'a Path) -> impl FnMut(usize, &str, &Value, &str) -> (String, String) + 'a {
    let base = machine.git(repo, &["rev-parse", "HEAD"]).trim().to_owned();
    let tree = machine.git(repo, &["rev-parse", "HEAD^{tree}"]).trim().to_owned();
    let commit = move |parent: Option<&str>, message: &str| {
        let mut args = vec!["-c", "user.name=A", "-c", "user.email=a@example.invalid", "commit-tree", "HEAD^{tree}", "-m", message];
        if let Some(parent) = parent { args.extend(["-p", parent]); }
        machine.git(repo, &args).trim().to_owned()
    };
    let mut tip = commit(None, &json!({
        "schema":"itl-landing-record/v1", "version":1, "kind":"LandingRecordStarted", "actor":{"kind":"unknown"},
        "journal":base, "inputs":[], "data":{"landing":base, "line":base},
    }).to_string());
    move |n: usize, who: &str, caller: &Value, parent: &str| {
        let candidate = commit(Some(parent), &format!("change {n} by {who}"));
        let record = json!({
            "schema":"itl-landing-record/v1", "version":1, "kind":"CommitPrepared", "inputs":[], "journal":base,
            "actor":if caller["basis"]=="worker-start" {json!({"kind":"unknown"})}
                else {json!({"kind":"agent", "known":"session", "id":who, "client":caller["client"]})},
            "data":{"submission":format!("commit/{n}"), "before":parent, "attempt":format!("test-{n}"),
                    "candidate":candidate, "request":base},
            "origin":{"version":1, "repository":"1".repeat(64), "workspace":"2".repeat(64), "operation":format!("{n:032x}"),
                      "occurrence":0, "candidate":candidate, "snapshot":candidate, "source":candidate, "parents":[parent],
                      "tree":tree, "selected":"3".repeat(64), "generated":"4".repeat(64), "caller":caller},
        });
        tip = commit(Some(&tip), &record.to_string());
        machine.git(repo, &["update-ref", "refs/itl/writer/v1/record", &tip]);
        (candidate, tip.clone())
    }
}

#[test]
fn only_a_closed_launch_can_contribute_turns_to_a_resume() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let repo = machine.repository("resumed");
    machine.read(&repo, &["run", "--label", "unrelated", "--", "true"]);
    let detail = machine.state().into_keys().find(|p| p.file_name().unwrap().to_string_lossy().starts_with("data-")).unwrap();
    machine.read(&repo, &["agents", "on"]);
    machine.script("codex", &client(""));
    let worker = "worker";
    let hook = |name: &str, more| {
        let message = json!({"session_id":worker, "hook_event_name":name, "tool_name":"Bash"});
        machine.call(&mut machine.command(&repo, "sh"), "itl hook codex", message, more);
    };
    let begin = |mode: &str| hook("SessionStart", json!({"source":mode}));
    let close = || hook("SessionEnd", json!({"reason":"resume"}));
    let call = |turn: &str| -> Value {
        hook("UserPromptSubmit", json!({"turn_id":turn}));
        hook("PreToolUse", json!({"turn_id":turn, "tool_use_id":turn}));
        let out = machine.command(&repo, "codex").env("CODEX_SESSION_ID", worker).env("CODEX_TOOL_CALL_ID", turn)
            .args(["run", "itl", "events", "origin"]).output().unwrap();
        let answer: Value = serde_json::from_str(&good(out)).unwrap();
        assert_eq!(answer["basis"], "observed-call", "{answer}");
        hook("Stop", json!({"turn_id":turn}));
        answer
    };
    let mut prepare = writer(&machine, &repo);
    let why = |oid: &str| machine.json(&repo, &["why", oid, "--origins", "--json"]);
    let base = machine.git(&repo, &["rev-parse", "HEAD"]);
    begin("startup");
    let (one, record) = prepare(1, worker, &call("first"), base.trim());
    let pending = call("not-committed");
    // The old raw distance limit lost this interval in a busy checkout.
    // Unrelated application work must not consume the session's turn budget.
    for batch in [0, 1] {
        let rows: Vec<_> = (0..2050).map(|i| json!({"source":"other","kind":"Noted","key":format!("{batch}/{i}"),
            "version":1,"inputs":[],"data":{}})).collect();
        let mut child = machine.command(&repo, "itl").args(["events","append"])
            .stdin(Stdio::piped()).stdout(Stdio::null()).spawn().unwrap();
        serde_json::to_writer(child.stdin.take().unwrap(), &rows).unwrap();
        assert!(child.wait().unwrap().success());
    }
    close();
    begin("resume");
    hook("PreToolUse", json!({"turn_id":"child", "tool_use_id":"child", "agent_id":"child"}));
    let after = call("continued");
    let (two, _) = prepare(2, worker, &after, &one);
    // An unrelated invocation label cannot invalidate a cold hook index.
    let saved = machine.path("held-label");
    fs::rename(&detail, &saved).unwrap();
    let joined = why(&two);
    assert_eq!(joined["origins"][0]["after"], record, "{joined}");
    assert_eq!(joined["origins"][0]["turns"], json!([pending["turn"], after["turn"]]));
    let indexed = machine.json(&repo, &["why", &two, "--json=v2", "--tools"]);
    assert_eq!(indexed["origins"][0]["turns"], joined["origins"][0]["turns"]);
    assert_eq!(indexed["origins"][0]["tools"].as_array().unwrap().len(), 2);
    assert!(indexed["gaps"].as_array().unwrap().iter().any(|gap| gap["scope"] == "assertions"));
    fs::rename(saved, detail).unwrap();
    let restored = machine.json(&repo, &["why", &two, "--json=v2"]);
    assert_eq!(restored["gaps"], json!([]));
    assert_eq!(indexed["assertions"], json!([]));
    assert_eq!(restored["assertions"], json!([]));
    let partial = machine.collaboration(&repo, &indexed);
    let complete = machine.collaboration(&repo, &restored);
    assert!(partial.contains("lookup incomplete") && partial.contains("Could not check journal"), "{partial}");
    assert!(!complete.contains("lookup incomplete") && complete.contains("none found in available records"));
    for text in [partial, complete] {
        assert!(text.contains(&format!("committing call {}", &after["call"].as_str().unwrap()[..12])), "{text}");
    }

    // A stopped turn is not evidence that the earlier client exited.
    begin("resume");
    let (three, _) = prepare(3, worker, &call("overlap"), &two);
    let overlap = why(&three);
    assert!(overlap["origins"][0]["after"].is_null() && overlap["gaps"] != json!([]), "{overlap}");

    // A fork can report its own turns but must never inherit the earlier interval.
    close();
    begin("fork");
    let fork = call("independent");
    let (four, _) = prepare(4, worker, &fork, &three);
    let fresh = why(&four);
    assert!(fresh["origins"][0]["after"].is_null() && fresh["gaps"] != json!([]), "{fresh}");
    assert_eq!(fresh["origins"][0]["turns"], json!([fork["turn"]]));

    // Losing a hook between successful boundaries breaks the chain.
    let lose = || {
        hook("UserPromptSubmit", json!({"turn_id":"pending"}));
        let [file]: [PathBuf; 1] = machine.queue().try_into().unwrap();
        fs::write(file, "").unwrap();
        machine.later();
    };
    lose();
    close();
    begin("resume");
    let (five, _) = prepare(5, worker, &call("after-loss"), &four);
    let lost = why(&five);
    assert!(lost["origins"][0]["after"].is_null() && lost["gaps"] != json!([]), "{lost}");
    // A loss before the prior marker is outside the interval. The receipt
    // still disqualifies that launch for a resume. A fork starts afresh.
    let mut parent = five;
    for (n, mode) in [(6, "fork"), (8, "resume")] {
        lose();
        let incomplete = call(&format!("incomplete-{mode}"));
        assert_eq!(incomplete["gap"], "launch-incomplete");
        let (prior, _) = prepare(n, worker, &incomplete, &parent);
        close();
        begin(mode);
        let next = call(&format!("clean-{mode}"));
        assert!(next.get("gap").is_none());
        parent = prepare(n + 1, worker, &next, &prior).0;
        let result = why(&parent);
        assert!(result["origins"][0]["after"].is_null(), "{result}");
        let (turns, gap) = if mode == "fork" {
            (json!([next["turn"]]), "previous-boundary-unknown")
        } else {
            (json!([]), "continuation-unverified")
        };
        assert_eq!(result["origins"][0]["turns"], turns, "{result}");
        assert_eq!(result["gaps"], json!([gap]), "{result}");
    }
    assert_eq!(why(&two)["origins"], joined["origins"]);
}

#[test]
fn a_managed_attempt_needs_the_live_launch_and_its_delivered_thread() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    machine.script("codex", &client(""));
    let repo = machine.repository("managed");
    let script = r#"
import json, os, subprocess
cli, launch, wrapper, start = (os.environ['ITL_EVENT_' + name] for name in ('CLI', 'INVOCATION', 'SESSION', 'START'))
thread, actor = 'private-codex-thread', 'private-factory-session'
attempt, digest = 'a' * 32, 'b' * 64

def append(source, key, kind, inputs, **data):
    row = dict(source=source, key=key, kind=kind, version=1, inputs=inputs, data=data)
    out = subprocess.check_output([cli, 'events', 'append', '--launch', launch, start], input=json.dumps([row]).encode())
    return json.loads(out)['added'][0]

def add(suffix, kind, inputs, **data):
    return append('agent-client/codex', attempt + '/' + suffix, kind, inputs, attempt=attempt, **data)

def ask(prefix=('codex','run'), **changes):
    env = dict(os.environ, CODEX_SESSION_ID=thread, CODEX_THREAD_ID=thread, CODEX_TOOL_CALL_ID='private-call',
               ITL_EVENT_INPUT=selection)
    raw = subprocess.check_output([*prefix, cli, 'events', 'origin'], env=env | changes)
    assert b'private' not in raw and digest.encode() not in raw and b'/' not in raw
    return json.loads(raw)

leg = append('writer-run/repo', 'cmd', 'AgentLegBound', [], repository='repo', command='cmd',
             session=actor, run='run', phase='domain')
selection = add('selection', 'ContextSelected', [launch, leg], invocation=launch, session=actor,
                itlSession=wrapper, legBinding=leg, run='run', phase='domain', promptSha256=digest)
supplied = add('argv', 'ContextSupplied', [selection], via='argv', promptSha256=digest)
assert ask()['basis'] == 'unavailable'
binding = add('binding', 'ThreadBound', [supplied], thread=thread)
found = ask()
assert found['basis'] == 'managed-attempt' and found['gap'] == 'turn-unavailable', found
assert (found['selection'], found['supplied'], found['binding']) == (selection, supplied, binding)
assert (found['launch'], found['wrapper_session'], found['start']) == (launch, wrapper, start)
assert found['attempt'] == attempt and 'call' not in found and 'turn' not in found
assert found['session'] != wrapper and found['head'] != start and found['offset'] > 0
for changes in [dict(prefix=()), dict(prefix=('codex','run','codex','run')), dict(ITL_EVENT_CLI='/not-the-wrapper'),
                dict(ITL_EVENT_START=found['head']), dict(ITL_EVENT_SESSION=launch), dict(ITL_EVENT_INPUT=supplied),
                dict(ITL_EVENT_NATIVE='codex'), dict(ITL_WRITER_SERVICE='worker'), dict(CODEX_THREAD_ID='child'),
                dict(CODEX_SESSION_ID='other', CODEX_THREAD_ID='other')]:
    assert ask(**changes)['basis'] == 'unavailable', changes
import hashlib
key = hashlib.sha256(json.dumps(['repo', 'AgentLegEnded', 'run/run', 'cmd'], separators=(',', ':')).encode()).hexdigest()
append('writer/repo', key, 'AgentLegEnded', [leg])
assert ask()['basis'] == 'unavailable'

leg = append('writer-run/repo', 'next', 'AgentLegBound', [], repository='repo', command='next',
             session=actor, run='run')
for attempt, phase, basis in [('c' * 32, None, 'managed-attempt'), ('d' * 32, 'review', 'unavailable')]:
    selection = add('selection', 'ContextSelected', [launch, leg], invocation=launch, session=actor,
                    itlSession=wrapper, legBinding=leg, run='run', phase=phase, promptSha256=digest)
    supplied = add('argv', 'ContextSupplied', [selection], via='argv', promptSha256=digest)
    add('binding', 'ThreadBound', [supplied], thread=thread)
    assert ask()['basis'] == basis, phase
"#;
    good(machine.command(&repo, "itl").env("ITL_HOOKS", "off")
        .args(["run", "--events", "--", "python3", "-c", script]).output().unwrap());
}

#[test]
fn same_session_agy_counts_from_the_recorded_turn_start_through_the_call() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let (a, b) = (machine.repository("first"), machine.path("next"));
    machine.git(&a, &["worktree", "add", "-q", "--detach", b.to_str().unwrap()]);
    machine.read(&a, &["agents", "on"]);
    machine.script("agy", &client(""));
    let who = "an-agy-session-in-both";
    let hook = |repo: &Path, name: &str, call: &str| {
        let message = json!({"conversationId":who, "hookEventName":name, "cwd":repo, "invocationNum":0,
                             "toolCall":{"name":"run_command","id":call}});
        machine.call(&mut machine.command(repo, "sh"), "itl hook agy", message, json!({}));
    };
    for repo in [&a, &b] {
        hook(repo, "SessionStart", "");
        hook(repo, "PreInvocation", "");
        hook(repo, "PreToolUse", "earlier");
        hook(repo, "Stop", "");
    }
    let head = machine.git(&b, &["rev-parse", "HEAD"]);
    let mut prepare = writer(&machine, &b);
    for (i, turn) in [false, true].into_iter().enumerate() {
        if turn { hook(&b, "PreInvocation", ""); }
        let call = format!("commit-{i}");
        hook(&b, "PreToolUse", &call);
        let caller: Value = serde_json::from_str(&good(machine.command(&b, "agy")
            .env("ANTIGRAVITY_CONVERSATION_ID", who)
            .env("ANTIGRAVITY_SOURCE_METADATA", json!({"tool":{"toolCall":{"id":call}}}).to_string())
            .args(["run", "itl", "events", "origin"]).output().unwrap())).unwrap();
        assert_eq!(caller["basis"], "observed-call");
        assert!(caller.get("turn").is_none());
        let (commit, _) = prepare(i, who, &caller, head.trim());
        hook(&b, "PreToolUse", &format!("late-{i}"));
        hook(&b, "Stop", "");
        for repo in [&a, &b] {
            let named = &machine.json(repo, &["why", &commit, "--json"])["named"][0];
            assert!(named["recorded_since"].is_string(), "{named}");
            if turn { assert_eq!(named["turn"]["tool_calls"], 1, "{named}"); }
            else { assert!(named["turn"].is_null(), "{named}"); }
        }
    }
}

#[test]
fn the_writer_index_follows_its_pinned_chain_and_rebuilds_after_damage_or_rewind() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let (repo, linked) = (machine.repository("project"), machine.path("linked"));
    machine.git(&repo, &["worktree", "add", "-q", "--detach", linked.to_str().unwrap()]);
    let base = machine.git(&repo, &["rev-parse", "HEAD"]);
    let mut prepare = writer(&machine, &repo);
    let caller = json!({"version":1,"basis":"unavailable","gap":"unavailable"});
    let (first, start) = prepare(1, "one", &caller, base.trim());
    let why = |dir: &Path, oid: &str| machine.read(dir, &["why", oid, "--json=v2"]);
    let initial = why(&repo, &first);
    let report: Value = serde_json::from_str(&initial).unwrap();
    assert_eq!(report["snapshot"]["record"], start);
    assert_eq!(report["origins"][0]["record"], start);
    let dir = machine.path(".local/state/itl/provenance-v2").join(report["snapshot"]["repository"].as_str().unwrap()).join("writer-v1");
    let tip = dir.join("tip");
    let before = fs::read(&tip).unwrap();

    // Check what Git actually had to read. A silent full replay would
    // otherwise give the same answers when this cache is broken.
    let reads = machine.path("reads");
    machine.script("git", r#"#!/bin/sh
case " $* " in *" rev-list "*) printf '%s\n' "$*" >> "${0%/*}/../reads";; esac
exec /usr/bin/git "$@"
"#);
    assert_eq!(why(&linked, &first), initial);
    assert!(!fs::read_to_string(&reads).unwrap().contains("--first-parent"));
    let (_, other) = prepare(2, "another", &caller, base.trim());
    let (last, end) = prepare(3, "one", &caller, &first);
    let current = why(&linked, &last);
    let report: Value = serde_json::from_str(&current).unwrap();
    assert_eq!(report["snapshot"]["record"], end);
    assert_eq!(report["origins"][0]["record"], end);
    assert!(fs::read_to_string(&reads).unwrap().contains(&format!("^{start}")));
    assert_ne!(fs::read(&tip).unwrap(), before);
    fs::write(&reads, "").unwrap();
    assert_eq!(why(&repo, &last), current);
    let warm = fs::read_to_string(&reads).unwrap();
    assert!(!warm.contains("--first-parent") && !warm.contains(&other), "{warm}");

    // Corrupt an indexed block, then remove the checkpoint. Either way
    // rebuilding the same prefix must reproduce the exact serialized report.
    for path in machine.files(&dir).into_keys().filter(|p| p.extension().is_some_and(|e| e == "table")) {
        fs::write(path, "cut short").unwrap();
    }
    assert_eq!(why(&repo, &last), current);
    fs::remove_file(&tip).unwrap();
    assert_eq!(why(&repo, &last), current);
    assert!(tip.is_file());
    machine.git(&repo, &["update-ref", "refs/itl/writer/v1/record", &start, &end]);
    assert_eq!(why(&linked, &first), initial);
    let rewound: Value = serde_json::from_str(&why(&repo, &last)).unwrap();
    assert_eq!(rewound["snapshot"]["record"], start);
    assert_eq!(rewound["origins"], json!([]));
}

#[test]
fn the_shared_copy_only_joins_a_matching_writer_occurrence() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let machine = machine();
    let repo = machine.repository("project");
    let base = machine.git(&repo, &["rev-parse", "HEAD"]);
    let mut prepare = writer(&machine, &repo);
    machine.read(&repo, &["work", "init"]);
    fs::create_dir_all(repo.join(".itl/events")).unwrap();
    fs::write(repo.join(".itl/events/test.toml"), r#"
schema = "itl-events/v1"
[CommitPrepared]
version = 1
role = "input"
keys = { commit = "candidate" }
facts = { submission = "name", attempt = "name", request = "git", candidate = "git", before = "git" }
"#).unwrap();
    machine.read(&repo, &["work", "kinds", "update", "--by", "person"]);
    for n in [1, 2] {
        let caller = json!({"client":"codex","version":1,"basis":"unavailable","gap":"unavailable"});
        let (candidate, oid) = prepare(n, "one", &caller, base.trim());
        let read = || machine.json(&repo, &["why", &candidate, "--json=v2"]);
        let before = read();
        let event = json!({"id":format!("landing-record/{oid}"),"kind":"CommitPrepared","version":1,
            "item":format!("landing/commit/{n}"),"inputs":[],
            "actor":{"kind":"agent","known":"session","client":"codex","id":"one"},
            "data":{"candidate":candidate,"before":base.trim(),"request":base.trim(),
                    "attempt":"test-1","submission":format!("commit/{n}")}});
        let request = json!({"id":oid,"by":{"kind":"service","id":"landing-relay","known":"process"},
                             "changes":[{"record":event}]});
        for _ in 0..2 {
            let mut child = machine.command(&repo, "itl").args(["work", "apply"])
                .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
            child.stdin.take().unwrap().write_all(request.to_string().as_bytes()).unwrap();
            good(child.wait_with_output().unwrap());
        }
        let after = read();
        assert_eq!(before["origins"], after["origins"]);
        assert_eq!(after["landings"].as_array().unwrap().len(), n, "{after}");
        if n == 1 {
            assert_eq!(after["landings"][0]["shared"]["id"], event["id"]);
        } else {
            assert!(after["gaps"].as_array().unwrap().iter().any(|gap| gap["reason"] == "conflicting-relay"));
        }
    }
}

#[path = "agents/collaboration.rs"]
mod collaboration;

// guards: esc-b5ae3976eb1648809414670931007059
#[test]
fn same_role_checkpoint_declines_survive_replay_at_the_right_cutoff() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use collaboration::*;
    for (from, role, seat) in [(REVIEWER, "reviewer", "Checker"), (WORKER, "worker", "Maker")] {
        let m = machine();
        let p = Pair::new(&m);
        let second = p.join("Second", role, "private-second", "day-1");
        let other = p.join("Third", role, "private-third", "day-2");
        let revision = p.commit(&[&p.base], "subject");
        let head = p.commit(&[&revision], "reviewed head");
        p.status(WORKER, "handoff", "one", &p.base, &head);
        let review = p.status(REVIEWER, "reviewed", "one", &p.base, &head);

        // A complete chain from another round is still too early at a checkpoint.
        let early = p.suggest(from, (&other, "private-third"), "cross-round", &revision, "checkpoint");
        p.offer(&early, "checkpoint");
        p.answer(&early, &revision, "decline");
        let peer = (second.as_str(), "private-second");
        for (limit, point) in [("handoff", "checkpoint"), ("stop", "handoff")] {
            let later = p.suggest(from, peer, limit, &revision, limit);
            p.offer(&later, point);
            p.answer(&later, &revision, "decline");
        }
        let note = p.suggest(from, peer, "change", &revision, "checkpoint");
        p.offer(&note, "checkpoint");
        let held = p.suggest(from, peer, "private-held", &revision, "checkpoint");
        let before = p.why(&revision);
        assert_eq!(before["coverage"]["review"], "in reviewed range");
        assert_eq!(before["reviews"][0]["event"], review);
        assert_eq!(before["advice"], json!([]));

        p.answer(&note, &revision, "decline");
        let after = p.why(&revision);
        let decisions = after["advice"].as_array().unwrap();
        assert_eq!(decisions.len(), 1, "{decisions:?}");
        let decision = &decisions[0];
        assert_eq!(decision["event"], format!("decision-{}", note.id));
        assert_eq!(decision["advice"], note.id);
        assert_eq!(decision["boundary"], note.boundary);
        assert_eq!(decision["offer"], note.offer);
        assert_eq!(decision["sender"], seat);
        assert_eq!(decision["recipient"], "Second");
        assert_eq!(decision["sender_assignment"], p.member(from));
        assert_eq!(decision["recipient_assignment"], second);
        assert_eq!(decision["decision"], "decline");
        assert_eq!(decision["scope"], "revision");
        for field in ["revision", "advice_revision", "decision_revision"] {
            assert_eq!(decision[field], revision);
        }
        assert_eq!(after["reviews"], before["reviews"]);
        assert_eq!(after["coverage"]["maker"], "not on record");
        for field in ["contributions", "corrections", "origins", "landings"] {
            assert_eq!(after[field], json!([]));
        }
        let text = p.text(&revision);
        assert!(text.contains(&format!("{seat} → Second  ·  decline")), "{text}");
        assert!(!text.contains("accepted fix") && !text.contains(&held.id[..12]));
        for (name, report) in [("before", &before), ("after", &after)] {
            let raw = report.to_string();
            assert!(!raw.contains(&held.id) && !raw.contains(&early.id) && !raw.contains("private-"));
            let path = m.path(name);
            fs::write(&path, raw).unwrap();
            assert_eq!(&m.json(&p.repo, &["why", &revision, "--as-of", path.to_str().unwrap()]), report);
        }
        assert!(!m.collaboration(&p.repo, &before).contains("decline"));
        assert_eq!(m.collaboration(&p.repo, &after), text);
    }
}

// guards: esc-b5ae3976eb1648809414670931007059
#[test]
fn same_role_checkpoints_do_not_turn_independent_preparations_into_fixes() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use collaboration::*;
    for (from, role) in [(WORKER, "worker"), (REVIEWER, "reviewer")] {
        let m = machine();
        let p = Pair::new(&m);
        let second = p.join("Second", role, "private-second", "day-1");
        let peer = (second.as_str(), "private-second");
        let mut prepare = writer(&m, &p.repo);
        let caller = json!({"version":1,"client":"codex","basis":"unavailable","gap":"unavailable"});
        let (first, _) = prepare(1, from, &caller, &p.base);
        let (last, _) = prepare(2, peer.1, &caller, &first);
        p.status(WORKER, "handoff", "one", &p.base, &last);
        p.status(REVIEWER, "reviewed", "one", &p.base, &last);
        let before = p.why(&last);
        assert_eq!(before["contributions"].as_array().unwrap().len(), 2);
        for (decision, revision) in [("adopt", &first), ("adapt", &last)] {
            let note = p.suggest(from, peer, decision, &first, "checkpoint");
            p.offer(&note, "checkpoint");
            p.answer(&note, revision, decision);
        }
        let after = p.why(&last);
        assert_eq!(after["advice"].as_array().unwrap().len(), 2);
        assert_eq!(after["corrections"], json!([]));
        for field in ["contributions", "reviews", "origins", "landings"] {
            assert_eq!(after[field], before[field]);
        }
    }
}

#[test]
fn a_later_review_closes_only_the_added_range_and_the_earlier_answer_stays_pinned() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use collaboration::*;
    let m = machine();
    let p = Pair::new(&m);
    let mut prepare = writer(&m, &p.repo);
    let caller = json!({"version":1,"client":"codex","basis":"unavailable","gap":"unavailable"});
    let (first, _) = prepare(1, WORKER, &caller, &p.base);
    p.status(WORKER, "handoff", "one", &p.base, &first);
    let check = p.status(REVIEWER, "reviewed", "one", &p.base, &first);
    let (fix, _) = prepare(2, REVIEWER, &caller, &first);
    let (last, _) = prepare(3, WORKER, &caller, &fix);
    p.status(WORKER, "handoff", "two", &first, &last);
    p.decision("change", &fix, &fix, "adopt", true);
    p.decision("other", &fix, &last, "decline", true);
    p.decision("later", &fix, &last, "adapt", true);
    let held = p.decision("private-held", &last, &last, "adopt", false);
    let raw = m.read(&p.repo, &["why",&last,"--json=v2"]);
    let before: Value = serde_json::from_str(&raw).unwrap();
    assert!(!raw.contains(&held) && !raw.contains("private-"));
    assert_eq!(before["coverage"]["review"], "not on record");
    assert_eq!(before["reviews"][0]["event"], check);
    assert_eq!(before["changes"][0]["uncovered"], json!([fix,last]));
    assert_eq!(before["advice"][0]["decision"], "adopt");
    assert_eq!(before["advice"][1]["decision"], "decline");
    assert_eq!(before["corrections"][0]["earlier"], fix);
    assert_eq!(before["corrections"][0]["commit"], last);
    assert_eq!(before["corrections"][0]["seat"], "Maker");
    assert_eq!(before["contributions"][1]["kind"], "accepted-fix");
    assert_eq!(before["contributions"][1]["seat"], "Checker");
    let text = p.text(&last);
    assert!(text.contains("Uncovered") && text.contains("accepted fix") && text.contains("decline"), "{text}");
    let path = m.path("prior.json");
    fs::write(&path, &raw).unwrap();
    let later = p.status(REVIEWER, "reviewed", "two", &first, &last);
    let since = m.json(&p.repo, &["why",&last,"--review-since",path.to_str().unwrap(),"--json"]);
    assert_eq!(since["relation"], "same");
    assert_eq!(since["added"], json!([]));
    assert_eq!(since["uncovered"], json!([]));
    assert_eq!(since["new_review_events"], json!([later]));
    assert_eq!(since["newly_covered"], json!(std::collections::BTreeSet::from([&fix,&last])));
    assert_eq!(since["current"]["advice"], before["advice"]);
    assert!(!since.to_string().contains(&held));
    let now = p.why(&last);
    assert_eq!(now["reviews"][1]["event"], later);
    assert_eq!(now["reviews"][1]["base"], first);
    assert_eq!(now["changes"][0]["uncovered"], json!([]));
    assert_eq!(now["changes"][0]["later_reviews"], json!([later]));
    assert_eq!(p.why(&fix)["coverage"]["review"], "in reviewed range");
    let early = p.why(&first);
    assert_eq!(early["followups"][0]["commit"], fix);
    assert_eq!(early["followups"][1]["commit"], last);
    assert_eq!(m.read(&p.repo, &["why",&last,"--as-of",path.to_str().unwrap()]),raw);
    assert_eq!(m.read(&p.repo, &["why",&last,"--collaboration","--as-of",path.to_str().unwrap()]),text);
    assert!(m.json(&p.repo, &["why",&last,"--json"]).get("reviews").is_none());
}

#[test]
fn review_since_separates_new_commits_from_reports_and_preserves_each_assignment() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use collaboration::*;
    let m = machine();
    let p = Pair::new(&m);
    let one = p.commit(&[&p.base], "original");
    let two = p.commit(&[&one], "next");
    p.status(WORKER,"handoff","one",&p.base,&one);
    let original = p.status(REVIEWER,"reviewed","one",&p.base,&one);
    let raw = m.read(&p.repo,&["why",&one,"--json=v2"]);
    let saved: Value = serde_json::from_str(&raw).unwrap();
    let path = m.path("private.json");
    let file = path.to_str().unwrap();
    fs::write(file, &raw).unwrap();
    let delta = |head: &str| m.json(&p.repo,&["why",head,"--review-since",file,"--pin",saved["digest"].as_str().unwrap(),"--json"]);
    let same = delta(&one);
    assert_eq!(same["schema"], "itl-review-since/v1");
    assert_eq!(same["relation"], "same");
    assert_eq!(same["before"],same["current"]);
    for field in ["added","newly_covered","uncovered","unverified","new_review_events"] {
        assert_eq!(same[field], json!([]), "{field}");
    }
    p.status(WORKER,"handoff","two",&one,&two);
    let blocked = p.status(REVIEWER,"blocked","two",&one,&two);
    p.decision("change",&two,&two,"adopt",true);
    let open = delta(&two);
    assert_eq!(open["relation"],"descendant");
    for field in ["added","uncovered","newly_uncovered"] { assert_eq!(open[field], json!([two])); }
    assert_eq!(open["before"]["scope"][0]["events"],json!([original]));
    assert_eq!(open["new_activity_events"],json!([blocked]));
    assert_eq!(open["new_advice_events"][0], p.why(&two)["advice"][0]["event"]);
    assert!(open["new_advice_events"][0].is_string());
    let shown = m.read(&p.repo,&["why",&two,"--review-since",file]);
    assert!(shown.contains(&format!("Review missing (1)  {two}")) && !shown.contains("private-"), "{shown}");
    let seat = p.join("Next","reviewer","private-replacement","day-1");
    let result = p.report("private-replacement",&seat,"reviewed","two",&one,&two);
    let covered = delta(&two);
    assert_eq!(covered["new_review_events"],json!([result]));
    assert_eq!(covered["newly_covered"],json!([two]));
    assert_eq!(covered["uncovered"], json!([]));
    assert_eq!(covered["current"]["reviews"],p.why(&two)["reviews"]);
    let reports = &covered["current"]["reviews"];
    assert_eq!(reports[0]["assignment"],p.reviewer);
    assert_eq!(reports[1]["assignment"],seat);
    assert_eq!(reports[1]["reviewer"],"Next");
    assert_eq!(reports[1]["phase"],"two");
    assert_eq!(reports[1]["base"],one);
    assert_eq!(reports[1]["head"],two);
    assert_eq!(delta(&one)["current"]["scope"],same["before"]["scope"]);
    assert_eq!(m.read(&p.repo,&["why",&one,"--as-of",file]),raw);
    assert_eq!(fs::read_to_string(file).unwrap(),raw);
    for refused in [
        m.itl(&p.repo,&["why",&two,"--review-since",file,"--pin",&"0".repeat(64)]),
        m.itl(&p.repo,&["why","--review-since",file]),
        m.itl(&p.repo,&["why",&two,"--review-since",file,"--as-of",file]),
        m.itl(&m.repository("foreign-review"),&["why","HEAD","--review-since",file]),
    ] {
        assert_eq!(refused.status.code(),Some(2));
        assert!(refused.stdout.is_empty());
    }
}

#[test]
fn a_rewrite_needs_its_own_range_and_the_reviewers_own_report() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use collaboration::*;
    let m = machine();
    let p = Pair::new(&m);
    let old = p.commit(&[&p.base], "first version");
    let new = p.commit(&[&p.base], "same patch");
    p.status(WORKER,"handoff","one",&p.base,&old);
    p.status(REVIEWER,"reviewed","one",&p.base,&old);
    let saved = m.path("old.json");
    fs::write(&saved, p.why(&old).to_string()).unwrap();
    p.status(WORKER,"handoff","one",&p.base,&new);
    for head in [&new, &p.commit(&[], "other root"), &p.base] {
        let delta = m.json(&p.repo,&["why",head,"--review-since",saved.to_str().unwrap(),"--json"]);
        assert_eq!(delta["relation"],"reopen");
        assert_eq!(delta["uncovered"],json!([head]));
        assert!(delta["newly_covered"].is_null());
    }
    assert!(m.read(&p.repo,&["why",&new,"--review-since",saved.to_str().unwrap()]).contains("Reopen the full current change"));
    let answer = p.why(&new);
    assert_eq!(answer["coverage"]["review"], "not on record");
    assert_eq!(answer["reviews"], json!([]));
    assert_eq!(answer["review_history"][0]["head"], old);
    assert!(!p.text(&new).contains("this head"));
    assert_eq!(p.why(&p.base)["coverage"]["review"],"not on record");
    p.status(REVIEWER,"blocked","one",&p.base,&new);
    p.status(WORKER,"reviewed","bad-role",&p.base,&new);
    p.status(REVIEWER,"reviewed","wrong-base",&old,&new);
    p.emit(WORKER, "PairHandoff", &"a".repeat(32), &[&p.reviewer], json!({"state":"reviewed","phase":"other",
        "member":p.reviewer,"base":p.base,"revision":new,"report":{"in":"pairs","id":"e".repeat(64)},"digest":"e".repeat(64)}));
    p.emit(REVIEWER, "PairHandoff", &"b".repeat(32), &[&p.reviewer], json!({"state":"reviewed","phase":"one",
        "member":p.reviewer,"base":p.base,"revision":new,"report":{"in":"pairs","id":"c".repeat(64)},"digest":"d".repeat(64)}));
    let incomplete = p.why(&new);
    assert_eq!(incomplete["reviews"], json!([]));
    assert_eq!(incomplete["coverage"]["review"], "unverified");
    assert_eq!(incomplete["review_activity"][0]["state"], "blocked");
    let delta = m.json(&p.repo,&["why",&new,"--review-since",saved.to_str().unwrap(),"--json"]);
    assert_eq!(delta["unverified"],json!([new]));
    assert_eq!(delta["uncovered"],json!([]));
    p.status(REVIEWER,"reviewed","one",&p.base,&new);
    assert_eq!(p.why(&new)["reviews"].as_array().unwrap().len(),1);
}

#[test]
fn a_reviewed_incoming_change_does_not_certify_a_recorded_merge_resolution() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use collaboration::*;
    let m = machine();
    let p = Pair::new(&m);
    let incoming = p.commit(&[&p.base], "worker");
    let line = p.commit(&[&p.base], "integration line");
    let resolution = p.commit(&[&line,&incoming], "resolution");
    let other = p.commit(&[&line], "line moved again");
    let merged = p.commit(&[&other,&resolution], "generated");
    p.status(WORKER,"handoff","work",&p.base,&incoming);
    p.status(REVIEWER,"reviewed","work",&p.base,&incoming);
    let saved = m.path("incoming.json");
    fs::write(&saved, p.why(&incoming).to_string()).unwrap();
    let since = || m.json(&p.repo,&["why",&merged,"--review-since",saved.to_str().unwrap(),"--json"]);
    let start = p.commit(&[], &json!({"schema":"itl-landing-record/v1","version":1,"kind":"LandingRecordStarted",
        "actor":{"kind":"unknown"},"inputs":[],"data":{"landing":p.base,"line":p.base}}).to_string());
    let requested = p.commit(&[&start], &json!({"schema":"itl-landing-record/v1","version":1,"kind":"LandingRequested",
        "actor":{"kind":"unknown"},"inputs":[],"data":{"submission":"merge","attempt":"one","candidate":merged,
        "before":other,"request":p.base},"integration":{"version":1,"incoming":incoming,"resolutions":[resolution],
        "generated":true,"candidate":merged}}).to_string());
    m.git(&p.repo, &["update-ref","refs/itl/writer/v1/record",&requested]);
    let result = p.why(&merged);
    assert_eq!(result["coverage"]["review"],"not on record");
    assert_eq!(result["reviews"][0]["head"],incoming);
    assert_eq!(result["changes"],json!([]));
    assert_eq!(result["merges"].as_array().unwrap().len(),2);
    assert!(result["merges"].as_array().unwrap().iter().all(|m| m["review"] == "not on record"));
    let text = m.collaboration(&p.repo, &result);
    assert!(text.contains("recorded merge resolution") && text.contains("incoming change"), "{text}");
    assert!(text.contains("Review status  not on record") && text.contains("Maker      not on record"));
    let open = since();
    assert_eq!(open["added"],json!([resolution,merged]));
    assert_eq!(open["joined"],json!([line,other]));
    assert_eq!(open["uncovered"],json!(std::collections::BTreeSet::from([&resolution,&merged])));
    let later = p.status(REVIEWER,"reviewed","resolve",&line,&resolution);
    let delta = since();
    assert_eq!(delta["uncovered"],json!([merged]));
    assert_eq!(delta["newly_covered"],json!([resolution]));
    let scope = &delta["current"]["scope"];
    assert_eq!(scope[0]["merge"],"writer-generated");
    let found = scope.as_array().unwrap().iter().find(|c| c["commit"] == resolution).unwrap();
    assert_eq!(found["merge"],"recorded-resolution");
    assert_eq!(found["events"],json!([later]));
    let result = p.why(&merged);
    assert_eq!(result["coverage"]["review"],"not on record");
    let covered = result["merges"].as_array().unwrap().iter().find(|r| r["commit"] == resolution).unwrap();
    assert_eq!(covered["review"],"reviewed");
    assert_eq!(p.why(&line)["reviews"],json!([]));
}

#[test]
fn a_sibling_is_not_a_followup_and_a_late_narrow_review_keeps_the_wider_one() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use collaboration::*;
    let m = machine();
    let p = Pair::new(&m);
    let left = p.commit(&[&p.base],"left");
    let right = p.commit(&[&p.base],"right");
    let merge = p.commit(&[&left,&right],"combined");
    p.status(WORKER,"handoff","both",&p.base,&merge);
    p.status(REVIEWER,"reviewed","both",&p.base,&merge);
    p.status(REVIEWER,"reviewed","left",&p.base,&left);
    let result = p.why(&left);
    assert_eq!(result["followups"].as_array().unwrap().len(), 1);
    assert_eq!(result["followups"][0]["commit"],merge);
    assert_eq!(result["changes"][0]["uncovered"],json!([]));
    assert_eq!(p.why(&merge)["changes"][0]["uncovered"],json!([]));
    assert_eq!(p.why(&right)["coverage"]["review"],"in reviewed range");
}

#[test]
fn a_review_call_in_another_checkout_is_pending_until_its_hook_finishes() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use collaboration::*;
    let m = machine();
    let p = Pair::new(&m);
    let reviewer = m.path("reviewer");
    m.git(&p.repo, &["worktree", "add", "-q", "--detach", reviewer.to_str().unwrap()]);
    m.read(&p.repo, &["agents", "on"]);
    m.script("codex", &client(""));
    let head = p.commit(&[&p.base], "change");
    p.status(WORKER, "handoff", "one", &p.base, &head);
    let hook = |name: &str| m.call(&mut m.command(&reviewer, "sh"), "itl hook codex",
        json!({"session_id":REVIEWER, "hook_event_name":name, "source":"startup",
               "turn_id":"turn", "tool_name":"Bash", "tool_use_id":"review"}), json!({}));
    hook("SessionStart");
    hook("PreToolUse");

    // Only the review names this call. No landing event references it.
    let actor = json!({"kind":"agent", "client":"codex", "id":REVIEWER, "known":"session"});
    let (id, digest) = ("a".repeat(32), "b".repeat(64));
    let request = json!({"id":"review","by":actor,"changes":[{"record":{
        "kind":"PairHandoff","version":1,"actor":actor,"id":id,"item":format!("pairs/{id}"),"inputs":[p.reviewer],
        "data":{"member":p.reviewer,"phase":"one","revision":head,"base":p.base,"state":"reviewed",
                "digest":digest,"report":{"in":"pairs","id":digest}}}}]});
    let mut child = m.command(&reviewer, "codex").env("CODEX_SESSION_ID", REVIEWER).env("CODEX_TOOL_CALL_ID", "review")
        .args(["run","itl","work","apply"]).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    serde_json::to_writer(child.stdin.take().unwrap(), &request).unwrap();
    good(child.wait_with_output().unwrap());

    let queue = PathBuf::from(m.read(&reviewer, &["path"]).trim()).join("queue");
    let before = m.files(&queue);
    assert_eq!(before.len(), 1);
    let waiting = p.why(&head);
    let pending = &waiting["calls"][0];
    assert_eq!(pending["state"], "pending", "{waiting}");
    assert_eq!(waiting["reviews"][0]["call"], pending["id"]);
    assert_eq!(waiting["coverage"]["freshness"], "incomplete");
    assert_eq!(m.files(&queue), before);
    hook("Stop");
    let ready = p.why(&head);
    let recorded = &ready["calls"][0];
    assert_eq!(recorded["state"], "recorded", "{ready}");
    assert_eq!(recorded["id"], pending["id"]);
    assert_eq!(recorded["journal"], pending["journal"]);
    assert!(recorded["turn"].is_string());
    let text = m.collaboration(&p.repo, &ready);
    assert!(text.contains("Review status  reviewed") && text.contains("Maker      not on record"), "{text}");
    assert!(!text.contains(&recorded["id"].as_str().unwrap()[..12]));
}

#[test]
fn unreported_additions_stop_at_a_landed_head_in_either_parent_order() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use collaboration::*;
    let m = machine();
    let p = Pair::new(&m);
    let head = p.commit(&[&p.base],"reviewed");
    p.status(WORKER,"handoff","work",&p.base,&head);
    p.status(REVIEWER,"reviewed","work",&p.base,&head);
    let first = p.commit(&[&head],"change");
    let last = p.commit(&[&first],"another change");
    assert_eq!(p.why(&last)["changes"][0]["uncovered"],json!([first,last]));
    let line = p.commit(&[&p.base],"trunk");
    for parents in [[&head[..],&line[..]],[&line[..],&head[..]]] {
        let merge = p.commit(&parents,"resolution");
        let tip = p.commit(&[&merge],"tip");
        let answer = p.why(&merge);
        assert_eq!(answer["changes"][0]["uncovered"],json!([merge]));
        p.status(WORKER,"handoff","integration",&line,&tip);
        let later = p.why(&tip);
        assert_eq!(later["merges"][0]["commit"],merge);
        assert_eq!(later["merges"][0]["review"],"not on record");
        assert_eq!(later["changes"][0]["uncovered"],json!([merge,tip]));
    }
    // This very same local graph now continues past a recorded landing.
    let start = p.commit(&[], &json!({"schema":"itl-landing-record/v1","version":1,"kind":"LandingRecordStarted",
        "actor":{"kind":"unknown"},"inputs":[],"data":{"landing":p.base,"line":p.base}}).to_string());
    let landed = p.commit(&[&start], &json!({"schema":"itl-landing-record/v1","version":1,"kind":"CommitLanded",
        "actor":{"kind":"unknown"},"inputs":[],"data":{"line":head,"landing":head}}).to_string());
    m.git(&p.repo,&["update-ref","refs/itl/writer/v1/record",&landed]);
    for id in [&first, &last] {
        let answer = p.why(id);
        assert_eq!(answer["reviews"],json!([]));
        assert_eq!(answer["changes"],json!([]));
    }

    // An incoming merge can reach an old review by a different path.
    // Exclude the full baseline, including work behind its first parent.
    let old = p.commit(&[&p.base],"earlier subject");
    let trunk = p.commit(&[&old],"new baseline");
    let side = p.commit(&[&old],"branched before the baseline");
    let incoming = p.commit(&[&trunk,&side],"incoming merge");
    let newer = p.commit(&[&trunk],"later on the line");
    let generated = p.commit(&[&newer,&incoming],"generated");
    p.status(REVIEWER, "reviewed", "earlier", &p.base, &old);
    let request = p.commit(&[&landed], &json!({"schema":"itl-landing-record/v1","version":1,
        "kind":"LandingRequested","actor":{"kind":"unknown"},"inputs":[],
        "data":{"before":newer,"candidate":generated,"request":p.base,"submission":"merge","attempt":"two"},
        "integration":{"version":1,"incoming":incoming,"resolutions":[],"candidate":generated,"generated":true}}).to_string());
    m.git(&p.repo,&["update-ref","refs/itl/writer/v1/record",&request]);
    let answer = p.why(&generated);
    assert_eq!(answer["reviews"],json!([]));
    assert!(answer["merges"].as_array().unwrap().iter().any(|m| m["commit"] == incoming && m["review"] == "not on record"));
}

#[test]
fn an_oversized_or_crowded_round_does_not_hide_a_valid_review() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use collaboration::*;
    let m = machine();
    let p = Pair::new(&m);
    let mut load = m.command(&p.repo, "git").args(["fast-import","--quiet"]).stdin(Stdio::piped()).spawn().unwrap();
    let mut commits = std::io::BufWriter::new(load.stdin.take().unwrap());
    for i in 0..8250 {
        let parent = if i == 0 { format!("from {}\n",p.base) } else { String::new() };
        writeln!(commits, "commit refs/heads/long\ncommitter A <a@example.invalid> 1000000000 +0000\ndata 1\nx\n{parent}").unwrap();
    }
    drop(commits);
    assert!(load.wait().unwrap().success());
    let log = m.git(&p.repo, &["rev-list","--reverse","main..long"]);
    let ids: Vec<_> = log.lines().collect();
    assert_eq!(ids.len(),8250);
    let reviewed = ids[11];
    p.status(WORKER,"working","large",&p.base,ids[8249]);
    let review = p.status(REVIEWER,"reviewed","one",&p.base,reviewed);
    assert_eq!(p.why(reviewed)["reviews"][0]["event"],review);
    // Place more than one batch on the same round. These are independent
    // one-commit scopes, all valid and none a new review.
    let actor = json!({"kind":"agent","client":"codex","id":WORKER,"known":"session"});
    let changes = (1..=260).map(|i| {
        let id = format!("{i:032x}");
        json!({"record":{"actor":actor,"kind":"PairHandoff","id":id,"item":format!("pairs/{id}"),
              "inputs":[p.worker],"version":1,"data":{"member":p.worker,"phase":"busy","state":"working",
              "base":ids[i-1],"revision":ids[i]}}})
    }).collect::<Vec<_>>();
    let mut child = m.command(&p.repo, "itl").args(["work","apply"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    serde_json::to_writer(child.stdin.take().unwrap(), &json!({"id":"many","by":actor,"changes":changes})).unwrap();
    good(child.wait_with_output().unwrap());
    let result = p.why(reviewed);
    assert_eq!(result["coverage"]["review"],"reviewed");
    assert_eq!(result["reviews"][0]["event"],review);
}

#[cfg(feature = "jj")]
#[path = "agents/noncolocated.rs"]
mod noncolocated;

#[cfg(feature = "jj")]
#[test]
fn provenance_uses_the_registered_jj_workspace_and_its_saved_parent() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    noncolocated::run(machine());
}

#[path = "agents/git_opt.rs"]
mod git_opt;

#[test]
fn provenance_git_observation_requires_an_independent_opt_in() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    git_opt::run(machine());
}

#[path = "agents/git_observation.rs"]
mod git_observation;

#[test]
fn provenance_observes_native_git_without_inheriting_reviews_or_makers() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    git_observation::run(machine());
}

#[path = "agents/commit_race.rs"]
mod commit_race;

#[test]
fn provenance_git_commit_keeps_its_target_when_head_moves() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    commit_race::run(machine());
}

#[path = "agents/line_move.rs"]
mod line_move;

#[test]
fn provenance_requires_an_authorized_writer_line_replacement() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    line_move::run(machine());
}

#[cfg(feature = "jj")]
#[test]
fn provenance_uses_full_ids_in_fresh_and_merge_jj_workspaces() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    noncolocated::explicit(machine());
}

#[path = "agents/worker.rs"]
mod worker;

#[test]
fn opencode_actions_need_the_host_checkpoint_and_declared_turn() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    worker::run(machine(), "opencode", false);
}

#[test]
fn pi_actions_need_the_host_checkpoint_and_declared_turn() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    worker::run(machine(), "pi", false);
}

#[test]
fn worker_actions_need_the_host_checkpoint_even_with_an_identical_tool_pair() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    worker::run(machine(), "pi", true);
}
