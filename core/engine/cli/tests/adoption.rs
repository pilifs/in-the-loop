//! An ordinary project outside this checkout. No live agents or user Git config.
use std::{
    collections::{BTreeMap, BTreeSet}, fs, io::{BufRead, BufReader, Read, Write},
    os::unix::{fs::{symlink, DirBuilderExt, PermissionsExt}, process::ExitStatusExt},
    path::{Path, PathBuf}, process::{Command, Output, Stdio},
};
use tempfile::TempDir;

fn command(repo: &Path, program: &str) -> Command {
    let mut cmd = Command::new(program);
    let home = repo.parent().unwrap();
    cmd.current_dir(repo).env_clear().env("PATH", "/usr/bin:/bin")
        .env("HOME", home).env("XDG_STATE_HOME", home.join("state"))
        .env("GIT_CONFIG_NOSYSTEM", "1").env("GIT_CONFIG_GLOBAL", "/dev/null");
    cmd
}

fn good(out: Output) -> String {
    assert!(out.status.success(), "{out:?}");
    String::from_utf8(out.stdout).unwrap()
}

fn git(repo: &Path, args: &[&str]) -> String {
    good(command(repo, "git").args(args).output().unwrap())
}

fn script(path: &Path, body: &str) {
    // Keep the executable's writable descriptor out of the test process.
    // A concurrent fork can otherwise inherit it and our first exec gets ETXTBSY.
    let mut install = command(path.parent().unwrap(), "install").args(["-m", "700", "/dev/stdin"])
        .arg(path).stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::null()).spawn().unwrap();
    writeln!(install.stdin.take().unwrap(), "#!/bin/sh\n{body}").unwrap();
    assert!(install.wait().unwrap().success());
}

fn dirty() -> (TempDir, PathBuf) {
    let tmp = tempfile::tempdir().unwrap();
    let repo = tmp.path().join("existing project");
    fs::create_dir(&repo).unwrap();
    git(&repo, &["init", "-q", "-b", "main"]);
    let mut import = command(&repo, "git").args(["fast-import", "--quiet"])
        .stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::null()).spawn().unwrap();
    import.stdin.take().unwrap().write_all(b"commit refs/heads/main\ncommitter A <a@example.invalid> 1 +0000\ndata 4\nbase\nM 100644 inline tracked\ndata 3\nold\n\ndone\n").unwrap();
    assert!(import.wait().unwrap().success());
    git(&repo, &["read-tree", "--reset", "-u", "HEAD"]);
    fs::write(repo.join("tracked"), "staged").unwrap();
    git(&repo, &["add", "tracked"]);
    fs::write(repo.join("tracked"), "unstaged").unwrap();
    fs::write(repo.join("untracked"), "private instruction bytes").unwrap();
    git(&repo, &["config", "core.hooksPath", "hooks"]);
    fs::create_dir(repo.join("hooks")).unwrap();
    script(&repo.join("hooks/post-index-change"), "echo ran >> hook-log");
    (tmp, repo)
}

fn itl(repo: &Path, args: &[&str]) -> Command {
    let mut cmd = command(repo, env!("CARGO_BIN_EXE_itl"));
    cmd.args(args);
    cmd
}

fn read(repo: &Path, args: &[&str]) -> String {
    good(itl(repo, args).output().unwrap())
}

fn snapshot(root: &Path) -> BTreeMap<PathBuf, (u32, Vec<u8>)> {
    let mut files = BTreeMap::new();
    for entry in fs::read_dir(root).unwrap() {
        let path = entry.unwrap().path();
        let bytes = if path.is_dir() { files.extend(snapshot(&path)); vec![] } else { fs::read(&path).unwrap() };
        files.insert(path.clone(), (path.metadata().unwrap().permissions().mode(), bytes));
    }
    files
}

fn session(out: &Output) -> String {
    let line = std::str::from_utf8(&out.stderr).unwrap();
    assert!(line.starts_with("itl: session "), "{line}");
    line.split_whitespace().nth(2).unwrap().to_owned()
}

#[test]
fn dirty_project_adopts_compares_replays_and_removes_without_a_trace() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let executable = tmp.path().join("codex");
    script(&executable, r#"printf '%s' "$1"; cat; echo output-note >&2; exit 17"#);
    let binary = tmp.path().join("itl");
    let before = snapshot(&repo);
    // A concurrent test can fork while fs::copy holds a writable file
    // and briefly inherit it, preventing our first exec (ETXTBSY).
    good(command(&repo, "cp").arg(env!("CARGO_BIN_EXE_itl")).arg(&binary).output().unwrap());
    let cli = |args: &[&str]| good(command(&repo, binary.to_str().unwrap()).args(args).output().unwrap());
    assert!(cli(&["log"]).contains("no session evidence"));
    let empty: serde_json::Value = serde_json::from_str(&cli(&["why", "--json"])).unwrap();
    assert_eq!(empty["assertions"], serde_json::json!([]));
    assert!(empty["head"].is_null());
    assert!(!tmp.path().join("state").exists());
    let mut child = command(&repo, binary.to_str().unwrap())
        .args(["run", "--instructions", "untracked", "--", executable.to_str().unwrap(), "private argument"])
        .env("EXAMPLE", "private setting").stdin(Stdio::piped())
        .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    child.stdin.take().unwrap().write_all(b"private input").unwrap();
    let first = child.wait_with_output().unwrap();
    assert_eq!(first.status.code(), Some(17));
    assert_eq!(first.stdout, b"private argumentprivate input");
    assert!(first.stderr.ends_with(b"output-note\n"));
    let one = session(&first);
    assert!(cli(&["why", "HEAD"]).contains("no active session evidence"));
    let other = itl(&repo, &["run", "--instructions", "tracked", "--", "true"]).output().unwrap();
    let two = session(&other);
    let diff = cli(&["compare"]);
    assert!(diff.contains("instruction file changed  starting commit same  client unknown  outcome changed"));
    let assertion = cli(&["link", &one, "HEAD"]).split_whitespace().nth(1).unwrap().to_owned();
    let path = PathBuf::from(cli(&["path"]).trim_end());
    let stored = snapshot(&path);
    assert!(cli(&["link", &one]).contains(&assertion));
    assert_eq!(snapshot(&path), stored);
    cli(&["link", &two]);
    let why = cli(&["why"]);
    assert!(why.contains(&one) && why.contains(&two) && why.contains(&format!("  assertion {assertion}  session {one}")));
    cli(&["withdraw", &assertion]);
    let links: serde_json::Value = serde_json::from_str(&cli(&["why", "HEAD", "--json"])).unwrap();
    let claims = links["assertions"].as_array().unwrap();
    assert_eq!(claims.len(), 2);
    assert!(claims.iter().all(|r| r["scope"] == "session" && r.get("invocation").is_none()));
    assert!(claims.iter().find(|r| r["id"] == assertion).unwrap()["withdrawn_by"].is_string());
    assert_eq!(links["invocations"].as_array().unwrap().len(), 1);
    assert_eq!(links["invocations"][0]["session"], two);
    let report = cli(&["log"]);
    assert!(!report.contains(&one) && report.contains(&two));
    let replay = cli(&["replay"]);
    assert!(replay.contains("withdrawn by") && replay.contains("Exit(17)"));
    let offline = command(tmp.path(), binary.to_str().unwrap()).arg("replay").arg(&path)
        .env("PATH", "").output().unwrap();
    assert_eq!(good(offline), replay);
    for (_, (mode, bytes)) in snapshot(&path) {
        assert_eq!(mode & 0o077, 0);
        for needle in ["private", "existing project", "output-note", "untracked", "EXAMPLE"] {
            assert!(!bytes.windows(needle.len()).any(|s| s == needle.as_bytes()));
        }
    }
    fs::remove_file(binary).unwrap();
    assert_eq!(snapshot(&repo), before);
    assert!(path.join("events").is_file());
    git(&repo, &["add", "untracked"]);
    assert_eq!(fs::read_to_string(repo.join("hook-log")).unwrap(), "ran\n");
}

#[test]
fn recorder_failures_do_not_change_the_command_or_redirect_state_into_the_project() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let baseline = snapshot(&repo);
    symlink(&repo, tmp.path().join("alias")).unwrap();
    for root in [repo.join("inside"), tmp.path().join("alias/redirected")] {
        let output = itl(&repo, &["run", "--", "sh", "-c", "echo once; exit 23"])
            .env("XDG_STATE_HOME", root).output().unwrap();
        assert_eq!(output.status.code(), Some(23));
        assert_eq!(output.stdout, b"once\n");
        assert!(String::from_utf8(output.stderr).unwrap().contains("capture gap"));
    }
    assert_eq!(snapshot(&repo), baseline);
    let empty = tmp.path().join("empty");
    fs::create_dir(&empty).unwrap();
    fs::set_permissions(&empty, fs::Permissions::from_mode(0o700)).unwrap();
    assert!(!itl(&repo, &["replay"]).arg(empty).output().unwrap().status.success());
    let failed = itl(&repo, &["run", "--", "/missing-itl-test-command"]).output().unwrap();
    assert_eq!(failed.status.code(), Some(127));
    assert!(read(&repo, &["replay"]).contains("LaunchFailed"));
    let events = PathBuf::from(read(&repo, &["path"]).trim()).join("events");
    let mut bytes = fs::read(&events).unwrap();
    bytes.pop();
    fs::write(&events, &bytes).unwrap();
    assert!(!itl(&repo, &["replay"]).output().unwrap().status.success());
    assert!(!itl(&repo, &["impact", "--head"]).output().unwrap().status.success());
    assert!(!itl(&repo, &["impact", "--export", "--offline"]).arg(events.parent().unwrap())
        .output().unwrap().status.success());
    assert_eq!(PathBuf::from(read(&repo, &["path"]).trim()).join("events"), events);
    let out = itl(&repo, &["run", "--", "echo", "ok"]).output().unwrap();
    assert!(String::from_utf8_lossy(&out.stderr).contains("capture gap"));
    assert_eq!(good(out), "ok\n");
    assert_eq!(fs::read(events).unwrap(), bytes);
}

#[test]
fn concurrent_sessions_preserve_incomplete_evidence_and_direct_signals() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let mut first = itl(&repo, &["run", "--", "sh", "-c", "echo ready; exec sleep 4"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let mut ready = String::new();
    BufReader::new(first.stdout.take().unwrap()).read_line(&mut ready).unwrap();
    assert_eq!(ready, "ready\n");
    let during = read(&repo, &["replay"]);
    assert!(during.contains("completion unknown"));
    let other = itl(&repo, &["run", "--", "true"]).output().unwrap();
    let id = session(&other);
    read(&repo, &["run", "--session", &id, "--", "true"]);
    // SAFETY: first is our unreaped child.
    assert_eq!(unsafe { libc::kill(first.id() as i32, libc::SIGTERM) }, 0);
    let status = first.wait().unwrap();
    assert_eq!(status.signal(), Some(libc::SIGTERM));
    let after = read(&repo, &["replay"]);
    assert!(after.contains("Signal(15)") && !after.contains("completion unknown"));
    assert_eq!(after.matches(&id).count(), 2);
}

#[test]
fn a_command_starts_and_ends_on_record_although_another_writer_takes_its_time() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let run = |args: &[&str]| itl(&repo, &["run"]).args(args)
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let mut first = run(&["--", "cat"]);
    first.stdin.as_mut().unwrap().write_all(b"x").unwrap();
    first.stdout.as_mut().unwrap().read_exact(&mut [0]).unwrap();
    // The other writer needs longer than a view or a hook would wait. Meanwhile the first command ends,
    // and the second one must not start without its record.
    let history = fs::File::open(read(&repo, &["path"]).trim()).unwrap();
    history.lock().unwrap();
    drop(first.stdin.take());
    let second = run(&["--events", "--", "true"]);
    std::thread::sleep(std::time::Duration::from_millis(2300));
    drop(history);
    for command in [first, second] { good(command.wait_with_output().unwrap()); }
    let shown = read(&repo, &["sessions"]);
    assert_eq!(shown.matches("  Exit(0)").count(), 2, "{shown}");
}

#[test]
fn recording_reconciles_an_identical_lost_reply_before_accepting_more_work() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use itl_engine::journal::{history, Head};
    use itl_standard::Archive;
    let (_tmp, repo) = dirty();
    let session_id = session(&itl(&repo, &["run", "--", "true"]).output().unwrap());
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let tip = dir.join("tip");
    let before: serde_json::Value = serde_json::from_slice(&fs::read(&tip).unwrap()).unwrap();
    let journal = dir.join("events");
    let prefix = fs::read(&journal).unwrap();
    read(&repo, &["link", &session_id]);
    let committed = fs::read(&journal).unwrap();
    let after: serde_json::Value = serde_json::from_slice(&fs::read(&tip).unwrap()).unwrap();
    let pin: Head = serde_json::from_value(after["head"].clone()).unwrap();
    let identity = Archive::identity(dir.file_name().unwrap().to_str().unwrap());
    let saved = history(fs::File::open(dir.join("events")).unwrap(), identity, Archive, &pin).unwrap();
    let pending = saved.groups().last().unwrap().0;
    let intent = serde_json::json!({"head": before["head"], "pending": pending});
    fs::write(&tip, serde_json::to_vec(&intent).unwrap()).unwrap();
    let destination = repo.parent().unwrap().join("private copy");
    fs::DirBuilder::new().mode(0o700).create(&destination).unwrap();
    // A command that may not write there refuses and says what to do.
    let allow = |mode| fs::set_permissions(&dir, fs::Permissions::from_mode(mode)).unwrap();
    allow(0o500);
    for args in [&["replay"][..], &["impact", "--head"], &["events", "changes"], &["snapshot", destination.to_str().unwrap()]] {
        let blocked = itl(&repo, args).output().unwrap();
        assert!(!blocked.status.success(), "{args:?}");
        assert!(String::from_utf8(blocked.stderr).unwrap().contains("itl events append"), "{args:?}");
    }
    allow(0o700);
    assert_eq!(fs::read_dir(&destination).unwrap().count(), 0);
    assert_eq!(serde_json::from_slice::<serde_json::Value>(&fs::read(&tip).unwrap()).unwrap(), intent);
    // Any other one finishes the write before it answers.
    for (args, bytes) in [(&["impact", "--head"][..], &committed), (&["events", "changes"], &prefix), (&["snapshot", destination.to_str().unwrap()], &prefix)] {
        fs::write(&journal, bytes).unwrap();
        fs::write(&tip, serde_json::to_vec(&intent).unwrap()).unwrap();
        let shown = read(&repo, args);
        if args[0] == "snapshot" { fs::remove_dir_all(shown.trim()).unwrap(); } else { assert!(shown.contains(&pin.sha256), "{args:?}"); }
        assert_eq!(fs::read(&journal).unwrap(), committed);
        assert_eq!(serde_json::from_slice::<serde_json::Value>(&fs::read(&tip).unwrap()).unwrap(), after);
    }
    // Reconcile both an already written group and an intent that never
    // reached the journal. Neither needs an application anchor or Git HEAD.
    git(&repo, &["symbolic-ref", "HEAD", "refs/heads/unborn"]);
    for bytes in [&committed, &prefix] {
        fs::write(&journal, bytes).unwrap();
        fs::write(&tip, serde_json::to_vec(&intent).unwrap()).unwrap();
        let mut child = itl(&repo, &["events", "append"]).stdin(Stdio::piped())
            .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(b"[]").unwrap();
        assert_eq!(good(child.wait_with_output().unwrap()).trim(), r#"{"added":[]}"#);
        assert_eq!(fs::read(&journal).unwrap(), committed);
        assert_eq!(serde_json::from_slice::<serde_json::Value>(&fs::read(&tip).unwrap()).unwrap(), after);
    }
    git(&repo, &["symbolic-ref", "HEAD", "refs/heads/main"]);
    fs::write(&tip, serde_json::to_vec(&intent).unwrap()).unwrap();
    assert!(read(&repo, &["link", &session_id]).contains("existing assertion"));
    assert_eq!(read(&repo, &["impact", "--head"]).trim(), pin.sha256);
    assert_eq!(serde_json::from_slice::<serde_json::Value>(&fs::read(&tip).unwrap()).unwrap(), after);
    assert_eq!(read(&repo, &["why"]).matches("  assertion ").count(), 1);
}

#[test]
fn a_history_with_one_file_for_all_payloads_answers_the_same_and_can_go_back() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let append = |key: &str| {
        let mut child = itl(&repo, &["events", "append"]).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        let event = serde_json::json!([{"source": "test", "key": key, "kind": "Noted", "version": 1, "inputs": [], "data": {"key": key}}]);
        child.stdin.take().unwrap().write_all(event.to_string().as_bytes()).unwrap();
        good(child.wait_with_output().unwrap());
    };
    let changes = || read(&repo, &["events", "changes", "--stream"]);
    assert!(read(&repo, &["history"]).contains("Nothing is recorded"));
    append("a");
    read(&repo, &["run", "--label", "first", "--", "true"]);
    let before = (changes(), read(&repo, &["replay"]), read(&repo, &["show"]));
    let head = read(&repo, &["impact", "--head"]);
    assert!(read(&repo, &["history", "upgrade"]).contains(head.trim()));
    assert_eq!((changes(), read(&repo, &["replay"]), read(&repo, &["show"])), before);
    append("b");
    read(&repo, &["run", "--label", "second", "--", "true"]);
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    // Every older version stops at the tip and prints the name of the field that it does not know.
    assert!(fs::read_to_string(dir.join("tip")).unwrap().contains("this history needs a newer itl"));
    let state: serde_json::Value = serde_json::from_str(&read(&repo, &["history", "--json"])).unwrap();
    assert_eq!((&state["format"], state["head"].as_str().unwrap()), (&2.into(), read(&repo, &["impact", "--head"]).trim()));
    // A write that stopped before it was confirmed leaves nothing that a question would show.
    let shown = (changes(), read(&repo, &["replay"]), read(&repo, &["show"]));
    fs::OpenOptions::new().append(true).open(dir.join("events")).unwrap().write_all(b"half a group").unwrap();
    assert_eq!((changes(), read(&repo, &["replay"]), read(&repo, &["show"])), shown);
    let safe = tmp.path().join("safe");
    fs::DirBuilder::new().mode(0o700).create(&safe).unwrap();
    let copy = PathBuf::from(read(&repo, &["snapshot", safe.to_str().unwrap()]).trim());
    // Only the hint at the end names the copy.
    let but_last = |text: &str| text.trim_end().rsplit_once('\n').unwrap().0.to_owned();
    let same = |copy: &Path| assert_eq!(but_last(&read(&repo, &["replay", copy.to_str().unwrap()])), but_last(&shown.1));
    same(&copy);

    // Whole blocks of 64 KB of events get compressed. All answers stay the same, also from a copy.
    let many = |name: &str| for n in 0..3 { append(&format!("{name}{n}{}", "x".repeat(900))); };
    many("before");
    let event = |n: u32| serde_json::json!({"source": "many", "key": n.to_string(), "kind": "Noted", "version": 1, "inputs": [], "data": {"n": n}});
    let batch = serde_json::Value::Array((0..600).map(event).collect()).to_string();
    let mut child = itl(&repo, &["events", "append"]).stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::null()).spawn().unwrap();
    child.stdin.take().unwrap().write_all(batch.as_bytes()).unwrap();
    assert!(child.wait().unwrap().success());
    let shown = (changes(), read(&repo, &["replay"]), read(&repo, &["show"]));
    let same = |copy: &Path| assert_eq!(but_last(&read(&repo, &["replay", copy.to_str().unwrap()])), but_last(&shown.1));
    assert!(read(&repo, &["history", "pack"]).contains("1 part compressed") && read(&repo, &["history"]).contains("is there twice"));
    assert!(!read(&repo, &["history", "pack", "--free"]).contains("twice"));
    assert_eq!((changes(), read(&repo, &["replay"]), read(&repo, &["show"])), shown);
    assert!(read(&repo, &["history", "check"]).starts_with("Everything is there and unchanged"));
    fs::remove_dir_all(&copy).unwrap();
    let copy = PathBuf::from(read(&repo, &["snapshot", safe.to_str().unwrap()]).trim());
    same(&copy);
    assert!(read(&safe, &["history", "check", copy.to_str().unwrap()]).contains("1 compressed part"));
    let pack = fs::read_dir(&copy).unwrap().map(|file| file.unwrap().path()).find(|path| path.file_name().unwrap().to_string_lossy().starts_with("pack-")).unwrap();
    let mut bytes = fs::read(&pack).unwrap();
    let middle = bytes.len() / 2;
    bytes[middle] ^= 1;
    fs::write(&pack, bytes).unwrap();
    let damaged = itl(&repo, &["history", "check", copy.to_str().unwrap()]).output().unwrap();
    assert!(!damaged.status.success() && String::from_utf8_lossy(&damaged.stderr).contains(pack.file_name().unwrap().to_str().unwrap()));
    // All histories of this person: only this one here.
    assert_eq!(read(&repo, &["history", "check", "--all"]).lines().count(), 1);
    let all: serde_json::Value = serde_json::from_str(&read(&repo, &["history", "--json", "--all"])).unwrap();
    assert_eq!((all["history"].as_str(), &all["packs"]), (dir.file_name().unwrap().to_str(), &1.into()));
    read(&repo, &["history", "downgrade"]);
    assert_eq!((changes(), read(&repo, &["replay"]), read(&repo, &["show"])), shown);
    append("c");
    assert!(!dir.join("payloads").exists() && read(&repo, &["history"]).starts_with("Format 1"));
}

#[test]
fn replace_an_observed_output_without_reusing_the_old_review() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let run = |args: &[&str]| {
        let out = itl(&repo, &["run"]).args(args).output().unwrap();
        assert!(out.status.success());
        let log = std::str::from_utf8(&out.stderr).unwrap();
        log.split_whitespace().skip_while(|&s| s != "invocation").nth(1).unwrap().to_string()
    };
    let setup = run(&["--output", "artifact", "--", "sh", "-c", "echo bytes > artifact"]);
    let test = run(&["--input", &setup, "artifact", "--", "test", "-s", "artifact"]);
    let before_review = read(&repo, &["impact", "--head"]);
    let review = run(&["--uses", &setup, "--uses", &test, "--", "true"]);
    let other = run(&["--output", "artifact", "--", "sh", "-c", "printf 'bytes\\n' > artifact"]);
    fs::write(repo.join("artifact"), b"changed").unwrap();
    let gap = run(&["--input", &setup, "artifact", "--", "true"]);
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let before = snapshot(&dir);
    let paths = read(&repo, &["inference", "--bypass", &setup, &test, &review]);
    assert!(!itl(&repo, &["inference", "--bypass", &setup, &test, &review, "--at", before_review.trim()])
        .output().unwrap().status.success());
    assert!(paths.contains(&format!("→ file → {test}\n  → context → {review}")), "{paths}");
    assert!(paths.contains(&format!("Around handoff {test}\n  {setup}\n  → context → {review}")));
    let blocked = read(&repo, &["inference", "--bypass", &setup, &test, &gap]);
    assert_eq!(blocked.matches("No recorded path").count(), 2);
    assert!(blocked.contains("Capture gaps in this journal · 1"), "{blocked}");
    let query = |args: &[&str]| {
        let mut cmd = command(tmp.path(), env!("CARGO_BIN_EXE_itl"));
        let data = good(cmd.env("PATH", "").args(["impact", "--offline"]).arg(&dir)
                        .args(["--json", &setup]).args(args).output().unwrap());
        serde_json::from_str::<serde_json::Value>(&data).unwrap()
    };
    let single = query(&["--protect", &test]);
    let focus = &single["protection"];
    assert_eq!(focus["experiments"]["minimum"], serde_json::json!([setup]));
    assert_eq!(focus["experiments"]["gains"], serde_json::json!([[setup, 1]]));
    assert_eq!(focus["outcomes"][0]["changes"], serde_json::json!([{"ids":[setup, test],"via":["bytes"]}]));
    let both = query(&["--protect", &test, "--protect", &review, "--protect", &gap]);
    let focus = &both["protection"];
    assert_eq!(focus["experiments"]["minimum"], serde_json::Value::Null);
    assert_eq!(focus["outcomes"][1]["bypass"], serde_json::json!({"ids":[setup, review],"via":["context"]}));
    assert_eq!(focus["outcomes"][2]["gaps"], serde_json::json!([{"ids":[gap],"via":[]}]));
    assert_eq!(focus["outcomes"][2]["status"], "unknown");
    let matched = query(&["--protect", &test, "--replace", &other]);
    assert_eq!(matched["protection"]["outcomes"][0]["status"], "supported");
    assert!(matched["protection"].get("experiments").is_none());
    assert!(read(&repo, &["impact", &setup, "--protect", &review]).contains("even with every offered file matched"));
    for args in [vec![&setup[..], "--protect", &test, "--protect", &test],
                 vec!["--head", "--protect", &test], vec!["--export", "--protect", &test]] {
        assert!(!itl(&repo, &["impact"]).args(args).output().unwrap().status.success());
    }
    let original = query(&[]);
    let candidate = query(&["--replace", &other]);
    assert_eq!(original["affected"], serde_json::json!([setup, test, review]));
    assert_eq!(candidate["affected"], serde_json::json!([setup, review]));
    assert_eq!(candidate["first"], serde_json::json!([setup]));
    assert_eq!(candidate["retained"], serde_json::json!([test]));
    assert_eq!(candidate["dependencies"], serde_json::json!([
        {"consumer":review, "via":"context", "producer":setup}
    ]));
    assert_eq!(candidate["transferred"], serde_json::json!([[setup, other]]));
    assert_eq!(candidate["incomplete"], serde_json::json!([gap]));
    assert_eq!(candidate["revision"], original["revision"]);
    assert_eq!(candidate["total"], 5);
    assert!(!itl(&repo, &["impact", &setup, "--replace", &review]).output().unwrap().status.success());
    assert_eq!(before, snapshot(&dir));
    let saved = read(&repo, &["impact", "--export"]);
    assert!(!saved.contains("artifact") && !saved.contains("printf"));
}

#[test]
fn later_evidence_restores_only_supported_parent_outcomes() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let run = |args: &[&str]| {
        let out = itl(&repo, &["run"]).args(args).output().unwrap();
        assert!(out.status.success());
        let log = std::str::from_utf8(&out.stderr).unwrap();
        log.split_whitespace().skip_while(|&s| s != "invocation").nth(1).unwrap().to_string()
    };
    let setup = run(&["--output", "tracked", "--", "true"]);
    let test = run(&["--input", &setup, "tracked", "--output", "tracked", "--", "true"]);
    let citation = run(&["--input", &test, "tracked", "--", "true"]);
    let review = run(&["--uses", &setup, "--", "true"]);
    let gap = run(&["--instructions", "missing", "--uses", &test, "--", "true"]);
    let parent = read(&repo, &["impact", "--head"]);
    let before = read(&repo, &["impact", &setup, "--json"]);
    let different = run(&["--output", "untracked", "--", "true"]);
    let contaminated = run(&["--uses", &review, "--output", "tracked", "--", "true"]);
    let helper = run(&["--", "true"]);
    let other = run(&["--uses", &helper, "--output", "tracked", "--", "true"]);
    let head = read(&repo, &["impact", "--head"]);
    // A matching file can recover the citation. The identity of the
    // setup and the missing instructions remain independent obstacles.
    let price = |args: &[&str]| {
        let out = itl(&repo, &["impact", &setup, "--json"]).args(args).output().unwrap();
        serde_json::from_str::<serde_json::Value>(&good(out)).unwrap()["file_plan"].clone()
    };
    let first = price(&["--at", parent.trim(), "--file-budget", "1"]);
    assert_eq!(first, serde_json::json!({"budget":1, "total":5, "incomplete":1, "supported":0,
        "offered":2, "outputs":[setup], "potential":[test, citation], "curve":[[0,0],[1,2]]}));
    assert_eq!(price(&["--at", parent.trim(), "--file-budget", "0"])["curve"], serde_json::json!([[0,0]]));
    let partial = price(&["--since", parent.trim(), "--match", &test, &other,
                         "--file-budget", "1", "--protect", &citation, "--protect", &test, "--protect", &gap]);
    assert_eq!(partial, serde_json::json!({"budget":1, "total":3, "incomplete":1, "supported":1,
        "offered":1, "outputs":[setup], "potential":[test], "curve":[[0,0],[1,1]]}));
    let done = price(&["--since", parent.trim(), "--replace", &other, "--file-budget", "1"]);
    assert_eq!(done["potential"], serde_json::json!([]));
    assert_eq!(done["supported"], 2);
    let diff = price(&["--since", parent.trim(), "--replace", &different, "--file-budget", "1"]);
    assert_eq!(diff, first);
    for bad in [vec!["--file-budget", "1"], vec!["--file-budget", "1", "--protect", &test],
                vec![&setup, "--file-budget", "-1"], vec![&setup, "--file-budget", "1", "--file-budget", "2"],
                vec!["--file-budget", "1", "--head"], vec!["--file-budget", "1", "--export"]] {
        assert!(!itl(&repo, &["impact"]).args(bad).output().unwrap().status.success());
    }
    let query = ["impact", &setup, "--replace", &other, "--since", parent.trim(), "--json"];
    let mut focus = query.to_vec();
    focus.extend(["--protect", &citation]);
    let restored: serde_json::Value = serde_json::from_str(&read(&repo, &focus)).unwrap();
    assert_eq!(restored["protection"]["outcomes"][0]["status"], "supported");
    *focus.last_mut().unwrap() = &other;
    assert!(!itl(&repo, &focus).output().unwrap().status.success());
    let answer = read(&repo, &query);
    let trial: serde_json::Value = serde_json::from_str(&answer).unwrap();
    assert_eq!(trial["revision"], head.trim());
    assert_eq!(trial["total"], 5);
    assert_eq!(trial["trial"]["before"], serde_json::json!([setup, test, citation, review, gap]));
    assert_eq!(trial["trial"]["restored"], serde_json::json!([test, citation]));
    assert_eq!(trial["trial"]["evidence"], serde_json::json!([helper, other]));
    assert_eq!(trial["trial"]["excluded_starts"], 2);
    assert_eq!(trial["affected"], serde_json::json!([setup, review]));
    assert_eq!(trial["incomplete"], serde_json::json!([gap]));
    // The changed invocation and the output to check can differ.
    let match_file = ["impact", &setup, "--match", &test, &other, "--since", parent.trim(),
                      "--protect", &citation, "--json"];
    let later: serde_json::Value = serde_json::from_str(&read(&repo, &match_file)).unwrap();
    assert_eq!(later["trial"]["restored"], serde_json::json!([citation]));
    assert_eq!(later["transferred"], serde_json::json!([[test, other]]));
    assert_eq!(later["protection"]["outcomes"][0]["status"], "supported");
    assert_eq!(later["first"], serde_json::json!([setup]));
    assert_eq!(later["affected"], serde_json::json!([setup, test, review, gap]));
    for bad in [vec!["--replace", &other], vec!["--match", &test, &other], vec!["--match", &helper, &other]] {
        assert!(!itl(&repo, &match_file).args(bad).output().unwrap().status.success());
    }
    let two: serde_json::Value = serde_json::from_str(&read(&repo, &[
        "impact", &setup, &test, "--match", &setup, &different, "--match", &test, &other,
        "--since", parent.trim(), "--json"])).unwrap();
    assert_eq!(two["different"], serde_json::json!([[setup, different]]));
    assert_eq!(two["transferred"], serde_json::json!([[test, other]]));
    assert_eq!(two["trial"]["evidence"], serde_json::json!([different, helper, other]));
    assert_eq!(two["trial"]["restored"], serde_json::json!([citation]));
    let mismatch = read(&repo, &["impact", &setup, "--replace", &different, "--since", parent.trim()]);
    assert!(mismatch.contains("0 of 5") && mismatch.contains("different output"));
    for alt in [&contaminated, &setup, &helper] {
        assert!(!itl(&repo, &["impact", &setup, "--replace", alt, "--since", parent.trim()])
            .output().unwrap().status.success());
    }
    run(&["--uses", &other, "--", "true"]);
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let snapshot_before = snapshot(&dir);
    let replay = |args: &[&str], at: &str| good(command(tmp.path(), env!("CARGO_BIN_EXE_itl"))
        .env("PATH", "").args(args).args(["--at", at, "--offline"]).arg(&dir).output().unwrap());
    assert_eq!(replay(&["impact", &setup, "--json"], parent.trim()), before);
    assert_eq!(serde_json::from_str::<serde_json::Value>(&replay(&match_file, head.trim())).unwrap(), later);
    assert_eq!(replay(&query, head.trim()), answer);
    let offline = replay(&["impact", &setup, "--file-budget", "1", "--json"], parent.trim());
    assert_eq!(serde_json::from_str::<serde_json::Value>(&offline).unwrap()["file_plan"], first);
    let client = Path::new(env!("CARGO_MANIFEST_DIR")).join("../python/check_queries.py");
    good(command(tmp.path(), "python3").args(["-E", "-s", "-B"]).arg(client)
        .arg(env!("CARGO_BIN_EXE_itl")).arg(&dir)
        .args([parent.trim(), head.trim(), &setup, &other, &different, &contaminated, &helper]).output().unwrap());
    assert_eq!(snapshot(&dir), snapshot_before);
}

#[test]
fn choose_from_a_committed_prefix_and_follow_both_consumers_offline() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let run = |args: &[&str]| {
        let out = itl(&repo, &["run"]).args(args).output().unwrap();
        assert!(out.status.success());
        let log = std::str::from_utf8(&out.stderr).unwrap();
        log.split_whitespace().skip_while(|&s| s != "invocation").nth(1).unwrap().to_string()
    };
    let mut late = itl(&repo, &["run", "--output", "absent", "--", "sh", "-c", "read x"])
        .stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::piped()).spawn().unwrap();
    let mut note = String::new();
    let mut stderr = BufReader::new(late.stderr.take().unwrap());
    stderr.read_line(&mut note).unwrap();
    let waiting = note.split_whitespace().nth(4).unwrap();
    let first = run(&["--output", "tracked", "--", "true"]);
    let second = run(&["--output", "tracked", "--", "true"]);
    let stable = "0123456789abcdef0123456789abcdef";
    let pick = ["pick", waiting, &second, &first, "--id", stable, "--json"];
    let original = read(&repo, &pick);
    let chosen: serde_json::Value = serde_json::from_str(&original).unwrap();
    assert_eq!(chosen["winner"], first);
    assert_eq!(chosen["pick"]["id"], stable);
    assert!(chosen["pick"]["candidates"][0]["outcome"].is_null());
    let check = run(&["--input", stable, "tracked", "--", "true"]);
    let review = run(&["--uses", stable, "--", "true"]);
    let pending = read(&repo, &["impact", "--head"]);
    late.stdin.take().unwrap().write_all(b"done\n").unwrap();
    assert!(late.wait().unwrap().success());
    let end = read(&repo, &["impact", "--head"]);
    assert_eq!(read(&repo, &pick), original);
    assert!(!itl(&repo, &["pick", &first, &second, "--id", stable]).output().unwrap().status.success());
    assert_eq!(read(&repo, &["impact", "--head"]), end);
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let frozen = snapshot(&dir);
    // The late candidate has now succeeded. The handoff still goes through
    // the winner at the pick, in both directions, with no Git on replay.
    let show = |number| good(command(tmp.path(), env!("CARGO_BIN_EXE_itl")).env("PATH", "")
        .args(["show", number, "--offline"]).arg(&dir).output().unwrap());
    let winner = show("4");
    let session = winner.split_whitespace().nth(1).unwrap();
    assert!(winner.contains(&format!("selected for pick {stable}")));
    assert!(winner.contains(&format!("matching file declared by {check}")));
    assert!(winner.contains(&format!("context declared by {review}")));
    for (number, role) in [("1", "context"), ("2", "matching file")] {
        let downstream = show(number);
        assert!(downstream.contains(&format!("{role} from pick {stable}  selected {first}  → itl show {session} --offline")));
        let child = if role == "context" { &review } else { &check };
        assert!(winner.contains(&format!("session {}  → itl show {child} --offline", downstream.split_whitespace().nth(1).unwrap())));
        assert!(show(child).contains(&format!("from pick {stable}  selected {first}")));
    }
    let others = [show("3"), show("5")];
    for other in &others {
        assert!(other.contains(&format!("candidate for pick {stable}")));
        assert!(!other.contains(&check) && !other.contains(&review));
    }
    let query = |at: &str, args: &[&str]| {
        let out = command(tmp.path(), env!("CARGO_BIN_EXE_itl")).env("PATH", "")
            .args(["impact", "--offline"]).arg(&dir).args(["--at", at.trim(), "--json"])
            .args(args).output().unwrap();
        serde_json::from_str::<serde_json::Value>(&good(out)).unwrap()
    };
    for at in [&pending, &end] {
        let current = query(at, &["--protect", &check]);
        let evidence = &current["protection"]["evidence"];
        assert_eq!(evidence.as_array().unwrap().len(), 5);
        assert_eq!(evidence[0]["start_only"], true);
        assert!(evidence[0].get("outcome").is_none() && evidence[0].get("sha256").is_none());
        assert_eq!(evidence[0]["gap"], false);
        assert_eq!(evidence[1]["sha256"].as_str().unwrap().len(), 64);
        assert!(evidence[2].get("sha256").is_none());
        assert_eq!(evidence[3]["pick"], chosen["pick"]);
        assert_eq!(evidence[4]["inputs"], serde_json::json!([stable]));
        assert_eq!(current["protection"]["outcomes"][0]["status"], "supported");
        assert!(current["protection"].get("experiments").is_none());
        let answer = query(at, &["--order", "listed"]);
        assert_eq!(answer["total"], 6);
        assert_eq!(answer["first"], serde_json::json!([stable]));
        assert_eq!(answer["affected"], serde_json::json!([stable, review]));
        assert_eq!(answer["incomplete"], serde_json::json!([waiting]));
        assert_eq!(answer["retained"], serde_json::json!([check]));
        assert_eq!(answer["transferred"], serde_json::json!([[stable, second]]));
        assert_eq!(answer["picks"][0]["proposed"], second);
        let budget = query(at, &["--order", "listed", "--file-budget", "1"]);
        assert_eq!(budget["file_plan"], serde_json::json!({"total":6, "supported":3, "incomplete":1,
            "budget":1, "outputs":[], "offered":0, "potential":[], "curve":[[0,0]]}));
        let changed = query(at, &[waiting]);
        assert_eq!(changed["affected"], serde_json::json!([waiting, stable, check, review]));
        assert_eq!(query(at, &["--order", "earliest"])["affected"], serde_json::json!([]));
    }
    let client = Path::new(env!("CARGO_MANIFEST_DIR")).join("../python/check_queries.py");
    good(command(tmp.path(), "python3").args(["-E", "-s", "-B"]).arg(client)
        .args(["pick", env!("CARGO_BIN_EXE_itl")]).arg(&dir)
        .args([stable, waiting, pending.trim(), end.trim()]).output().unwrap());
    assert_eq!(snapshot(&dir), frozen);

    // Both candidates for the next decision relied on the first
    // selection's bytes. Matching those bytes enables a second match.
    let a = run(&["--input", stable, "tracked", "--output", "tracked", "--", "true"]);
    let b = run(&["--input", stable, "tracked", "--output", "tracked", "--", "true"]);
    let next = read(&repo, &["pick", &b, &a]);
    let consumer = run(&["--input", next.trim(), "tracked", "--", "true"]);
    let open = run(&["--uses", next.trim(), "--", "true"]);
    let head = read(&repo, &["impact", "--head"]);
    let chained = query(&head, &["--order", "listed"]);
    assert_eq!(chained["affected"], serde_json::json!([stable, review, next.trim(), open]));
    assert_eq!(chained["retained"], serde_json::json!([check, a, b, consumer]));
    assert_eq!(chained["transferred"].as_array().unwrap().len(), 2);
    assert_eq!(chained["picks"][1]["proposed"], b);

    // A domain event can consume the choice itself. The first listed
    // candidate finished later. Its session must not inherit the consumer.
    let failed = read(&repo, &["id"]);
    assert_eq!(itl(&repo, &["run", "--once", failed.trim(), "--", "false"]).output().unwrap().status.code(), Some(1));
    let empty = read(&repo, &["id"]);
    assert_eq!(itl(&repo, &["pick", failed.trim(), "--id", empty.trim()]).output().unwrap().status.code(), Some(1));
    // Reprinting the same decision to a closed reader must preserve
    // its no-winner status as well as the recorded occurrence.
    let (reader, writer) = std::io::pipe().unwrap();
    drop(reader);
    let no_winner = itl(&repo, &["pick", failed.trim(), "--id", empty.trim(), "--json"])
        .stdout(writer).output().unwrap();
    assert_eq!(no_winner.status.code(), Some(1));
    let mut append = itl(&repo, &["events", "append"]).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let records = serde_json::json!([
        {"source":"checks","kind":"Chosen","key":"one","version":1,"data":{},"inputs":[stable,stable]},
        {"source":"checks","kind":"Skipped","key":"two","version":1,"data":{},"inputs":[empty.trim()]}
    ]);
    append.stdin.take().unwrap().write_all(records.to_string().as_bytes()).unwrap();
    let ids: serde_json::Value = serde_json::from_str(&good(append.wait_with_output().unwrap())).unwrap();
    let chosen = ids["added"][0].as_str().unwrap();
    let skipped = ids["added"][1].as_str().unwrap();
    let frozen = snapshot(&dir);
    let winner = show(session);
    assert!(winner.contains(&format!("application references to the pick 1  → itl events --from {stable} --offline")));
    assert!(winner.contains(&format!("itl events inspect {chosen} --offline")));
    let rejected = show("1");
    assert!(rejected.contains(&format!("candidate for pick {}", empty.trim())));
    assert!(!rejected.contains(skipped));
    for previous in &others {
        let other = show(previous.split_whitespace().nth(1).unwrap());
        assert!(!other.contains(chosen));
    }
    let offline = |args: &[&str]| good(command(tmp.path(), env!("CARGO_BIN_EXE_itl")).env("PATH", "")
        .args(["events"]).args(args).arg("--offline").arg(&dir).output().unwrap());
    let link = format!("pick {stable}  selected {first}  → itl show {session} --offline");
    assert!(offline(&["inspect", chosen]).contains(&link));
    assert!(offline(&["--from", stable]).contains(&link));
    assert!(offline(&["inspect", skipped]).contains(&format!("pick {}  no selection", empty.trim())));
    assert_eq!(offline(&["--json", "--from", &first]).trim(), "[]");
    assert_eq!(snapshot(&dir), frozen);
}

#[test]
fn waiting_for_one_choice_stops_before_the_next_success() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let blocked = |file| {
        let id = read(&repo, &["id"]).trim().to_owned();
        let mut child = itl(&repo, &["run", "--once", &id, "--output", file, "--", "sh", "-c", "read x"])
            .stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::piped()).spawn().unwrap();
        let mut note = String::new();
        BufReader::new(child.stderr.take().unwrap()).read_line(&mut note).unwrap();
        assert!(note.contains(&id));
        (child, id)
    };
    let (mut slow, last) = blocked("untracked");
    let (mut fast, target) = blocked("tracked");
    let id = || read(&repo, &["id"]).trim().to_owned();
    let (first, check, review) = (id(), id(), id());
    read(&repo, &["run", "--once", &first, "--output", "tracked", "--", "true"]);
    let recorded = read(&repo, &["pick", &last, &target, &first, "--order", "listed"]);
    let key = recorded.trim();
    read(&repo, &["run", "--once", &check, "--input", key, "tracked", "--", "true"]);
    read(&repo, &["run", "--once", &review, "--uses", key, "--", "true"]);
    let query = |args: &[&str]| {
        let raw = good(itl(&repo, &["impact", "--json"]).args(args).output().unwrap());
        serde_json::from_str::<serde_json::Value>(&raw).unwrap()
    };
    let wait = ["--wait", key, &target];
    assert_eq!(query(&wait)["picks"][0]["status"], "unknown");
    fast.stdin.take().unwrap().write_all(b"go\n").unwrap();
    assert!(fast.wait().unwrap().success());
    let one = query(&wait);
    assert_eq!(one["transferred"], serde_json::json!([[key, target]]));
    assert_eq!(one["affected"], serde_json::json!([key, review]));
    assert_eq!(one["incomplete"], serde_json::json!([last]));
    assert_eq!(query(&["--wait-all"])["picks"][0]["status"], "unknown");
    slow.stdin.take().unwrap().write_all(b"go\n").unwrap();
    assert!(slow.wait().unwrap().success());
    let again = query(&wait);
    assert_eq!(again["picks"], one["picks"]);
    assert_eq!(again["incomplete"], serde_json::json!([]));
    assert_eq!(again["retained"], serde_json::json!([check]));
    let all = query(&["--wait-all"]);
    assert_eq!(all["different"], serde_json::json!([[key, last]]));
    assert_eq!(all["affected"], serde_json::json!([key, check, review]));
    assert_eq!(query(&["--wait-all", "--order", "earliest"])["affected"], serde_json::json!([]));
    assert!(!itl(&repo, &["impact", "--wait", key, &first]).output().unwrap().status.success());
    assert!(!itl(&repo, &["impact", "--wait", key, &target, "--wait-all"]).output().unwrap().status.success());
}

#[test]
fn one_instruction_edit_finds_all_matching_starts_at_the_selected_head() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let run = |args: &[&str]| {
        let out = itl(&repo, &["run"]).args(args).args(["--", "true"]).output().unwrap();
        assert!(out.status.success());
        let log = std::str::from_utf8(&out.stderr).unwrap();
        log.split_whitespace().skip_while(|&s| s != "invocation").nth(1).unwrap().to_string()
    };
    let file = repo.join("AGENTS.md");
    fs::copy(repo.join("untracked"), &file).unwrap();
    let first = run(&["--instructions", "AGENTS.md", "--output", "tracked"]);
    let second = run(&["--instructions", "untracked", "--uses", &first]);
    let other = run(&["--instructions", "tracked"]);
    let check = run(&["--input", &first, "tracked"]);
    let pick = read(&repo, &["pick", &other, &second]);
    let review = run(&["--uses", pick.trim()]);
    let gap = run(&["--instructions", "absent"]);
    let parent = read(&repo, &["impact", "--head"]);
    let query = ["impact", "--instructions", "AGENTS.md"];
    let raw = read(&repo, &["impact", "--instructions", "AGENTS.md", "--json"]);
    assert!(!raw.contains("AGENTS") && !raw.contains("private instruction"));
    let answer: serde_json::Value = serde_json::from_str(&raw).unwrap();
    assert_eq!(answer["instructions"], serde_json::json!({
        "matched": [first, second], "other": 1, "unobserved": 3, "picks": 1
    }));
    assert_eq!(answer["first"], serde_json::json!([first]));
    assert_eq!(answer["affected"], serde_json::json!([first, second, check, pick.trim(), review]));
    assert_eq!(answer["incomplete"], serde_json::json!([gap]));
    let focus = ["impact", "--instructions", "AGENTS.md", "--protect", &review, "--protect", &check, "--json"];
    let focused: serde_json::Value = serde_json::from_str(&read(&repo, &focus)).unwrap();
    let goals = &focused["protection"]["outcomes"];
    assert_eq!(goals[0]["changes"], serde_json::json!([{"ids":[first, second, pick.trim(), review],"via":["context","candidate","context"]}]));
    assert_eq!(goals[0]["bypass"], serde_json::json!({"ids":[second, pick.trim(), review],"via":["candidate","context"]}));
    assert_eq!(focused["protection"]["experiments"]["gains"], serde_json::json!([[first, 1]]));
    assert!(read(&repo, &query).contains("matched 2 of 6 starts"));
    let limited = read(&repo, &["impact", "--instructions-of", &first, "--file-budget", "1"]);
    assert!(limited.contains("Up to 1 more") && limited.contains(&format!("could recover    {check}")));
    assert!(!read(&repo, &["impact", "--export"]).contains("instructions"));
    fs::write(&file, "different").unwrap();
    assert!(read(&repo, &query).contains("No matching edit"));
    assert!(!itl(&repo, &focus).output().unwrap().status.success());
    let latest = run(&["--instructions", "AGENTS.md"]);
    let producer = run(&["--instructions", "untracked", "--output", "tracked"]);
    let peer = run(&["--input", &producer, "tracked"]);
    let cut = read(&repo, &["impact", "--head"]);
    let alternate = run(&["--output", "tracked"]);
    let result: serde_json::Value = serde_json::from_str(&read(&repo, &[
        "impact", "--instructions-of", &first, "--match", &first, &alternate,
        "--match", &producer, &alternate, "--since", cut.trim(), "--json"])).unwrap();
    assert_eq!(result["instructions"]["matched"], serde_json::json!([first, second, producer]));
    assert_eq!(result["instructions"]["unobserved"], 4);
    assert_eq!(result["trial"]["restored"], serde_json::json!([check, peer]));
    assert_eq!(result["trial"]["evidence"], serde_json::json!([alternate]));
    let dir = read(&repo, &["path"]);
    let replay = |id: &str| command(tmp.path(), env!("CARGO_BIN_EXE_itl")).env("PATH", "")
        .args(["impact", "--offline", dir.trim(), "--at", parent.trim(), "--instructions-of", id, "--json"])
        .output().unwrap();
    assert_eq!(good(replay(&second)), raw);
    for invalid in [&latest, &gap, pick.trim()] { assert!(!replay(invalid).status.success()); }
    for flag in ["--instructions-of", "--order", "--replace"] {
        assert!(!itl(&repo, &query).args([flag, &first]).output().unwrap().status.success());
    }
    symlink("AGENTS.md", repo.join("link")).unwrap();
    assert!(!itl(&repo, &["impact", "--instructions", "link"]).output().unwrap().status.success());
}

#[test]
fn a_reserved_launch_survives_races_lost_receipts_and_recording_failure() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use itl_engine::journal::{history, Head};
    use itl_standard::Archive;
    let (tmp, repo) = dirty();
    let id = good(command(tmp.path(), env!("CARGO_BIN_EXE_itl")).env("PATH", "").arg("id").output().unwrap());
    let id = id.trim();
    assert_eq!(id.len(), 32);
    let mut first = itl(&repo, &["run", "--once", id, "--", "sh", "-c",
        "echo first >> calls; echo running; read x; exit 17"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let mut ready = String::new();
    BufReader::new(first.stdout.take().unwrap()).read_line(&mut ready).unwrap();
    assert_eq!(ready, "running\n");
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let tip = dir.join("tip");
    let before: serde_json::Value = serde_json::from_slice(&fs::read(&tip).unwrap()).unwrap();
    let retry = |key: &str| {
        let out = itl(&repo, &["run", "--once", key, "--", "sh", "-c", "echo repeated >> calls"])
            .output().unwrap();
        assert_eq!(out.status.code(), Some(2));
        assert!(out.stdout.is_empty());
        String::from_utf8(out.stderr).unwrap()
    };
    assert!(retry(id).contains("completion unknown"));
    assert_eq!(serde_json::from_slice::<serde_json::Value>(&fs::read(&tip).unwrap()).unwrap(), before);
    first.stdin.take().unwrap().write_all(b"done\n").unwrap();
    let completed = first.wait_with_output().unwrap();
    assert_eq!(completed.status.code(), Some(17));

    // The completion committed, but its writer did not clear the pending tip.
    let after: serde_json::Value = serde_json::from_slice(&fs::read(&tip).unwrap()).unwrap();
    let pin: Head = serde_json::from_value(after["head"].clone()).unwrap();
    let identity = Archive::identity(dir.file_name().unwrap().to_str().unwrap());
    let saved = history(fs::File::open(dir.join("events")).unwrap(), identity, Archive, &pin).unwrap();
    let pending = saved.groups().last().unwrap().0;
    let intent = serde_json::json!({"head": before["head"], "pending": pending});
    fs::write(&tip, serde_json::to_vec(&intent).unwrap()).unwrap();
    assert!(retry(id).contains("Exit(17)"));
    assert_eq!(serde_json::from_slice::<serde_json::Value>(&fs::read(&tip).unwrap()).unwrap(), after);
    assert!(retry(&session(&completed)).contains("different kind"));
    // A pending start with no frame can be recovered before any process
    // had the chance to launch. That uncertainty must also block a retry.
    use itl_standard::{Fact, Record, Source};
    let uncertain = read(&repo, &["id"]);
    let start = Record::new(uncertain.trim().parse().unwrap(), Source::Harness, Fact::Started {
        session: session(&completed).parse().unwrap(), at_ms: 1, base: None, instructions: None,
    });
    let intent = serde_json::json!({"head": after["head"], "pending": [itl_engine::Event { run: 0, input: start }]});
    fs::write(&tip, serde_json::to_vec(&intent).unwrap()).unwrap();
    assert!(retry(uncertain.trim()).contains("completion unknown"));
    assert!(retry(uncertain.trim()).contains("completion unknown"));
    assert!(read(&repo, &["show"]).contains("1970-01-01 00:00:00.001 UTC"));
    let failed = read(&repo, &["id"]);
    let launch = itl(&repo, &["run", "--once", failed.trim(), "--", "/missing-itl-command"]).output().unwrap();
    assert_eq!(launch.status.code(), Some(127));
    assert!(retry(failed.trim()).contains("LaunchFailed"));
    let next = read(&repo, &["id"]);
    read(&repo, &["run", "--once", next.trim(), "--uses", id, "--", "true"]);
    assert!(read(&repo, &["impact", id]).contains(next.trim()));
    assert!(retry(next.trim()).contains("Exit(0)"));
    let blocked = itl(&repo, &["run", "--once", read(&repo, &["id"]).trim(), "--", "sh", "-c", "echo again >> calls"])
        .env("XDG_STATE_HOME", &repo).output().unwrap();
    assert_eq!(blocked.status.code(), Some(2));
    assert_eq!(fs::read_to_string(repo.join("calls")).unwrap(), "first\n");
}

#[test]
fn completion_stays_with_its_own_journal_if_a_worktree_is_replaced() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let id = read(&repo, &["id"]);
    let id = id.trim();
    let start = || {
        let mut child = itl(&repo, &["run", "--once", id, "--", "sh", "-c", "echo ready; read x"])
            .stdout(Stdio::piped()).stdin(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        let mut ready = String::new();
        BufReader::new(child.stdout.take().unwrap()).read_line(&mut ready).unwrap();
        assert_eq!(ready, "ready\n");
        child
    };
    let mut old = start();
    let first_dir = read(&repo, &["path"]);
    fs::rename(repo.join(".git"), tmp.path().join("original")).unwrap();
    git(&repo, &["init", "-q", "-b", "main"]);
    let mut new = start();
    assert_ne!(first_dir, read(&repo, &["path"]));
    old.stdin.take().unwrap().write_all(b"done\n").unwrap();
    let out = old.wait_with_output().unwrap();
    assert!(out.status.success());
    assert!(String::from_utf8(out.stderr).unwrap().contains("completion unconfirmed"));
    assert!(read(&repo, &["replay"]).contains("completion unknown"));
    new.stdin.take().unwrap().write_all(b"done\n").unwrap();
    assert!(new.wait().unwrap().success());
    assert!(read(&repo, &["replay"]).contains("Exit(0)"));
    assert!(read(&repo, &["replay", first_dir.trim()]).contains("completion unknown"));
}

#[test]
fn identical_start_rows_do_not_transfer_a_completion_after_an_input_is_dropped() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use itl_engine::{journal::{Journal, Local}, Event};
    use itl_standard::{Archive, Fact};
    let (_tmp, repo) = dirty();
    let producer = read(&repo, &["id"]);
    read(&repo, &["run", "--once", producer.trim(), "--", "true"]);
    let mut child = itl(&repo, &["run", "--uses", producer.trim(), "--", "sh", "-c", "echo ready; read x"])
        .stdout(Stdio::piped()).stdin(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let mut ready = String::new();
    BufReader::new(child.stdout.take().unwrap()).read_line(&mut ready).unwrap();
    assert_eq!(ready, "ready\n");
    let stream = PathBuf::from(read(&repo, &["path"]).trim());
    let history = itl_local::Store::offline_history(stream.clone()).unwrap();
    let id = Archive::identity(stream.file_name().unwrap().to_str().unwrap());
    fs::rename(stream.join("events"), stream.join("original")).unwrap();
    let mut writer = Journal::create(Local::create(stream.join("events")).unwrap(), id, Archive).unwrap();
    let mut removed = 0;
    for (group, _) in history.groups() {
        let rows: Vec<_> = group.iter().filter_map(|e| match e.input.fact {
            Fact::Extension { .. } => { removed += 1; None }
            _ => Some(Event { run: 0, input: e.input.clone() }),
        }).collect();
        let offset = writer.head().next;
        writer = writer.commit(offset, &rows).unwrap().0;
    }
    let tip = serde_json::json!({"head": writer.head(), "pending": []});
    fs::write(stream.join("tip"), serde_json::to_vec(&tip).unwrap()).unwrap();
    drop(writer);
    assert_eq!(removed, 1);
    let replacement = read(&repo, &["impact", "--head"]);
    assert_ne!(replacement.trim(), history.head().sha256);
    child.stdin.take().unwrap().write_all(b"done\n").unwrap();
    let out = child.wait_with_output().unwrap();
    assert!(out.status.success());
    assert!(String::from_utf8(out.stderr).unwrap().contains("completion unconfirmed"));
    assert_eq!(read(&repo, &["impact", "--head"]), replacement);
    assert!(read(&repo, &["replay"]).contains("completion unknown"));
}

#[test]
fn equal_cost_starts_avoid_a_changed_retained_input() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let check = Path::new(env!("CARGO_MANIFEST_DIR")).join("../python/check_queries.py");
    good(command(&repo, "python3").args(["-E", "-s", "-B"]).arg(check)
        .args(["equal-cost", env!("CARGO_BIN_EXE_itl")]).output().unwrap());
}

#[test]
fn a_declared_conversation_survives_a_pick_a_split_and_a_later_trial() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let id = || read(&repo, &["id"]).trim().to_owned();
    let a = id();
    let mut child = itl(&repo, &["run", "--once", &a, "--", "sh", "-c", "read x"])
        .stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::piped()).spawn().unwrap();
    let mut note = String::new();
    BufReader::new(child.stderr.take().unwrap()).read_line(&mut note).unwrap();
    assert!(note.contains(&a));
    let pick = id();
    assert_eq!(itl(&repo, &["pick", &a, "--id", &pick]).output().unwrap().status.code(), Some(1));
    let pending = read(&repo, &["impact", "--head"]);
    for parent in [a.as_str(), pick.trim(), &id()] {
        let denied = itl(&repo, &["run", "--context-from", parent, "--", "touch", "unexpected"]).output().unwrap();
        assert_eq!(denied.status.code(), Some(2));
    }
    assert!(!repo.join("unexpected").exists());
    assert_eq!(read(&repo, &["impact", "--head"]), pending);
    child.stdin.take().unwrap().write_all(b"done\n").unwrap();
    assert!(child.wait().unwrap().success());
    let [b, c, mixed, file, trial] = [(); 5].map(|_| id());
    read(&repo, &["run", "--once", &b, "--context-from", &a, "--output", "tracked", "--", "true"]);
    read(&repo, &["run", "--once", &c, "--context-from", &b, "--output", "tracked", "--", "true"]);
    read(&repo, &["run", "--once", &mixed, "--uses", &b, "--context-from", &b, "--", "true"]);
    read(&repo, &["run", "--once", &file, "--context-from", &b, "--input", &b, "tracked", "--", "true"]);
    let parent = read(&repo, &["impact", "--head"]);
    read(&repo, &["run", "--once", &trial, "--context-from", &a, "--output", "tracked", "--", "true"]);
    let data = read(&repo, &["impact", &a, "--protect", &mixed, "--json"]);
    let value = serde_json::from_str::<serde_json::Value>(&data).unwrap();
    assert_eq!(value["protection"]["outcomes"][0]["changes"][0]["via"],
               serde_json::json!(["conversation", "conversation+uses"]));
    let isolate = |target: &str| {
        let json = read(&repo, &["impact", &b, "--at", parent.trim(), "--protect", target, "--json"]);
        serde_json::from_str::<serde_json::Value>(&json).unwrap()["protection"]["isolation"].clone()
    };
    let plan = isolate(&c);
    assert_eq!(plan["minimum"], serde_json::json!([c]));
    assert_eq!(plan["adoption"], serde_json::json!([c]));
    assert_eq!(plan["exposed"], serde_json::json!([b, mixed, file]));
    assert_eq!(isolate(&file)["bypass"]["via"], serde_json::json!(["bytes"]));
    assert_eq!(isolate(&mixed)["bypass"]["via"], serde_json::json!(["conversation+uses"]));
    let data = read(&repo, &["impact", "--protect", &mixed, "--json"]);
    let value = serde_json::from_str::<serde_json::Value>(&data).unwrap();
    assert_eq!(value["protection"]["evidence"][2]["conversation"],
               serde_json::json!({"previous":b, "also_used":true}));
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let client = Path::new(env!("CARGO_MANIFEST_DIR")).join("../python/check_queries.py");
    good(command(tmp.path(), "/usr/bin/python3").env("PATH", "").args(["-E", "-s", "-B"]).arg(client)
        .args(["context", env!("CARGO_BIN_EXE_itl")]).arg(dir)
        .args([parent.trim(), &a, &b, &c, &mixed, &file, &trial]).output().unwrap());
}

#[test]
fn fresh_starts_check_actual_inputs_before_using_equal_files() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let run = |options: &[&str]| {
        let id = read(&repo, &["id"]).trim().to_owned();
        good(itl(&repo, &["run", "--once", &id]).args(options).args(["--", "true"]).output().unwrap());
        id
    };
    let packet = run(&["--output", "tracked"]);
    let edit = run(&["--input", &packet, "tracked"]);
    let data = run(&["--output", "tracked"]);
    let a = run(&["--context-from", &edit, "--input", &data, "tracked", "--uses", &data,
                  "--instructions", "untracked", "--output", "tracked"]);
    let b = run(&["--context-from", &edit, "--input", &a, "tracked", "--output", "tracked"]);
    let first = run(&["--input", &a, "tracked"]);
    let second = run(&["--input", &b, "tracked"]);
    let parent = read(&repo, &["impact", "--head"]);
    let parent = parent.trim();
    let again = |producer: &str, file: &str| run(&["--input", producer, "tracked", "--output", file]);
    let retry = |instructions: &str| run(&["--uses", &data, "--input", &data, "tracked",
                                           "--instructions", instructions, "--output", "tracked"]);
    let given = run(&["--input", &packet, "tracked", "--input", &data, "tracked", "--uses", &data,
                      "--instructions", "untracked", "--output", "tracked"]);
    let good_a = retry("untracked");
    let good_b = again(&good_a, "tracked");
    let diff_b = again(&good_a, "untracked");
    let bad_a = retry("tracked");
    let bad_b = again(&bad_a, "tracked");
    let stale_b = again(&a, "tracked");
    let gap_b = run(&["--input", &good_a, "untracked", "--output", "tracked"]);
    let continued = run(&["--context-from", &data, "--input", &data, "tracked",
                          "--instructions", "untracked", "--output", "tracked"]);
    let failed = read(&repo, &["id"]).trim().to_owned();
    let launch = itl(&repo, &["run", "--once", &failed, "--input", &good_a, "tracked",
                             "--", "./missing"]).output().unwrap();
    assert_eq!(launch.status.code(), Some(127));
    for opts in [vec!["--fresh", &a, &good_a], vec!["--since", parent, "--fresh", &data, &good_a],
                 vec!["--since", parent, "--fresh", &a, &good_a, "--fresh", &b, &good_a],
                 vec!["--since", parent, "--fresh", &a, &good_a, "--fresh", &a, &good_b],
                 vec!["--since", parent, "--fresh", &a, &good_a, "--match", &b, &good_b]] {
        assert!(!itl(&repo, &["impact", &edit]).args(opts).output().unwrap().status.success());
    }
    let text = read(&repo, &["impact", &edit, "--fresh", &a, &good_a, "--since", parent, "--protect", &first]);
    assert!(text.contains("declarations match") && text.contains("instructions same") && text.contains("restored"));
    let example = read(&repo, &["impact", &edit, "--protect", &first, "--at", parent]);
    assert!(example.contains(&format!("--since {parent}")) && example.contains(&format!("--handoff {a} {packet}")));
    let proposed = read(&repo, &["impact", &edit, "--protect", &first, "--at", parent, "--json"]);
    let proposal: serde_json::Value = serde_json::from_str(&proposed).unwrap();
    assert_eq!(proposal["protection"]["isolation"]["handoffs"][&a], serde_json::json!({"count":1,"example":packet}));
    let offer = |change: &str, turn: &str, source: &str| itl(&repo, &["impact", change, "--since", parent,
        "--fresh", turn, &given, "--handoff", turn, source]).output().unwrap();
    assert!(good(offer(&edit, &a, &packet)).contains("declarations match"));
    assert!(!offer(&packet, &a, &packet).status.success());
    assert!(!offer(&edit, &a, &data).status.success());
    assert!(!offer(&edit, &b, &data).status.success());
    assert!(!offer(&edit, &b, &good_a).status.success());
    let before = read(&repo, &["impact", "--head"]);
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let client = Path::new(env!("CARGO_MANIFEST_DIR")).join("../python/check_queries.py");
    good(command(tmp.path(), "/usr/bin/python3").env("PATH", "").args(["-E", "-s", "-B"]).arg(client)
        .args(["fresh", env!("CARGO_BIN_EXE_itl")]).arg(dir)
        .args([parent, before.trim(), &edit, &data, &a, &b, &first, &second, &good_a, &good_b, &diff_b,
               &bad_a, &bad_b, &stale_b, &gap_b, &continued, &failed, &packet, &given]).output().unwrap());
    assert_eq!(before, read(&repo, &["impact", "--head"]));
}

#[test]
fn snapshot_preserves_one_private_trial_without_collecting_other_files() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let before = snapshot(&repo);
    let destination = tmp.path().join("private copy");
    fs::DirBuilder::new().mode(0o700).create(&destination).unwrap();
    let setup = read(&repo, &["id"]);
    let alternative = read(&repo, &["id"]);
    let capture = |id: &str| {
        read(&repo, &["run", "--once", id.trim(), "--output", "tracked", "--", "true"]);
    };
    capture(&setup);
    read(&repo, &["run", "--input", setup.trim(), "tracked", "--", "true"]);
    let parent = read(&repo, &["impact", "--head"]);
    capture(&alternative);
    let head = read(&repo, &["impact", "--head"]);
    let query = ["impact", setup.trim(), "--replace", alternative.trim(), "--since", parent.trim(), "--json"];
    let trial = read(&repo, &query);
    let original = PathBuf::from(read(&repo, &["path"]).trim());
    fs::write(original.join("unrelated"), "leave this behind").unwrap();
    let archive = snapshot(&original);
    let save = |pin: &str| itl(&repo, &["snapshot"]).arg(&destination).args(["--at", pin.trim()])
        .env("PATH", "").output().unwrap();
    assert!(!save(&parent).status.success());
    assert_eq!(fs::read_dir(&destination).unwrap().count(), 0);
    let saved = save(&head);
    assert!(String::from_utf8_lossy(&saved.stderr).contains(head.trim()));
    let copy = PathBuf::from(good(saved).trim());
    assert_eq!(copy, destination.join(original.file_name().unwrap()));
    assert_eq!(fs::read_dir(&destination).unwrap().count(), 1);
    assert_eq!(fs::read_dir(&copy).unwrap().count(), 2);
    assert_eq!(copy.metadata().unwrap().permissions().mode() & 0o077, 0);
    for name in ["events", "tip"] {
        let file = copy.join(name);
        assert_eq!(file.metadata().unwrap().permissions().mode() & 0o077, 0);
        assert_eq!(fs::read(file).unwrap(), fs::read(original.join(name)).unwrap());
    }
    assert_eq!(snapshot(&original), archive);
    read(&repo, &["run", "--", "true"]);
    let offline = |args: &[&str]| good(itl(tmp.path(), args).arg("--offline").arg(&copy)
        .env("PATH", "").output().unwrap());
    assert_eq!(offline(&["impact", "--head"]), head);
    assert_eq!(offline(&query), trial);
    assert_eq!(snapshot(&repo), before);
}

#[test]
fn snapshot_refuses_redirected_or_occupied_destinations_and_damaged_sources() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let destination = tmp.path().join("copy");
    fs::DirBuilder::new().mode(0o700).create(&destination).unwrap();
    let save = |path: &Path| itl(&repo, &["snapshot"]).arg(path).output().unwrap();
    assert!(!save(&destination).status.success());
    read(&repo, &["run", "--", "true"]);
    let original = PathBuf::from(read(&repo, &["path"]).trim());
    let inside = repo.join("private");
    fs::DirBuilder::new().mode(0o700).create(&inside).unwrap();
    let alias = tmp.path().join("alias");
    symlink(tmp.path(), &alias).unwrap();
    let open = tmp.path().join("open");
    fs::create_dir(&open).unwrap();
    fs::set_permissions(&open, fs::Permissions::from_mode(0o755)).unwrap();
    for path in [&inside, &alias.join("copy"), &open, &original, &tmp.path().join("missing")] {
        assert!(!save(path).status.success());
    }
    let target = destination.join(original.file_name().unwrap());
    fs::create_dir(&target).unwrap();
    assert!(!save(&destination).status.success());
    assert_eq!(fs::read_dir(&target).unwrap().count(), 0);
    fs::remove_dir(&target).unwrap();
    symlink(&inside, &target).unwrap();
    assert!(!save(&destination).status.success());
    assert!(target.is_symlink());
    assert_eq!(fs::read_dir(&inside).unwrap().count(), 0);
    fs::remove_file(&target).unwrap();
    let events = original.join("events");
    let mut bytes = fs::read(&events).unwrap();
    bytes.pop();
    fs::write(&events, &bytes).unwrap();
    assert!(!save(&destination).status.success());
    assert_eq!(fs::read(&events).unwrap(), bytes);
    assert_eq!(fs::read_dir(&destination).unwrap().count(), 0);
}

#[test]
fn guard_competing_experiments_and_reconcile_every_attempt_at_its_own_head() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let check = Path::new(env!("CARGO_MANIFEST_DIR")).join("../python/check_queries.py");
    good(command(&repo, "python3").args(["-E", "-s", "-B"]).arg(check)
        .args(["supplies", env!("CARGO_BIN_EXE_itl")]).output().unwrap());
}

#[test]
fn failed_file_dependencies_require_an_explicit_checked_successor() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let check = Path::new(env!("CARGO_MANIFEST_DIR")).join("../python/check_queries.py");
    good(command(&repo, "python3").args(["-E", "-s", "-B"]).arg(check)
        .args(["recovery", env!("CARGO_BIN_EXE_itl")]).output().unwrap());
}

#[test]
fn prepared_experiments_check_the_pinned_plan_before_launch_and_on_return() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let check = Path::new(env!("CARGO_MANIFEST_DIR")).join("../python/check_queries.py");
    good(command(&repo, "python3").args(["-E", "-s", "-B"]).arg(check)
        .args(["request", env!("CARGO_BIN_EXE_itl")]).output().unwrap());
}

#[test]
fn check_competing_suppliers_and_carry_partial_results_into_the_next_allocation() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let run = |args: &[&str]| {
        let id = read(&repo, &["id"]).trim().to_string();
        good(itl(&repo, &["run", "--once", &id]).args(args).args(["--", "true"]).output().unwrap());
        id
    };
    let file = ["--output", "tracked"];
    let left = run(&file);
    let right = run(&file);
    let report = run(&["--uses", &left, "--uses", &right, "--output", "tracked"]);
    let publish = run(&["--input", &report, "tracked"]);
    let human = run(&["--uses", &report]);
    let parent = read(&repo, &["impact", "--head"]);
    let from_left = run(&["--input", &left, "tracked", "--output", "tracked"]);
    let different = run(&["--uses", &right, "--output", "untracked"]);
    let missing = run(&["--uses", &right]);
    let extra = run(&["--uses", &right, "--uses", &left, "--output", "tracked"]);
    let from_right = run(&["--uses", &right, "--output", "tracked"]);
    let first = read(&repo, &["impact", "--head"]);
    let later = run(&file);
    let hidden = run(&["--uses", &missing, "--output", "tracked"]);
    let last = read(&repo, &["impact", "--head"]);
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let saved = snapshot(&dir);
    let client = Path::new(env!("CARGO_MANIFEST_DIR")).join("../python/check_queries.py");
    good(command(tmp.path(), "python3").args(["-E", "-s", "-B"]).arg(client)
        .args(["returns", env!("CARGO_BIN_EXE_itl")]).arg(&dir)
        .args([parent.trim(), first.trim(), last.trim(), &left, &right, &report, &publish, &human,
               &from_left, &different, &missing, &extra, &from_right, &later, &hidden]).output().unwrap());
    assert_eq!(snapshot(&dir), saved);
}

#[test]
fn demo_replays_every_stage_outside_a_project_without_a_search_path() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let tmp = tempfile::tempdir().unwrap();
    let dir = tmp.path().join("first review");
    let invoke = |root: &Path, args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_itl")).env_clear().env("PATH", "")
            .current_dir(root).args(args).output().unwrap()
    };
    let run = |args: &[&str]| invoke(tmp.path(), args);
    let demo = ["demo", "first review"];
    let out = good(run(&demo));
    assert!(out.contains("Synthetic history") && out.contains("review.html"));
    assert_eq!(fs::read_dir(tmp.path()).unwrap().count(), 1);
    let saved = snapshot(&dir);
    assert_eq!(saved.len(), 8); // seven files and their history directory
    assert!(saved.values().all(|(mode, _)| *mode & 0o077 == 0));
    let id = |n: u8| format!("{n:032x}");
    let pin = itl_engine::journal::sha256_hex(&fs::read(dir.join("request.json")).unwrap());
    let mut revisions = std::collections::BTreeSet::new();
    for (index, name) in ["review", "draft", "audit"].iter().enumerate() {
        use serde_json::{json, Value};
        let page = fs::read_to_string(dir.join(format!("{name}.html"))).unwrap();
        let raw = page.split_once("id=\"facts\">").unwrap().1.split_once("</script>").unwrap().0;
        let facts: Value = serde_json::from_str(raw).unwrap();
        assert_eq!(facts["lesson"], index);
        assert_eq!(facts["request"], pin);
        let at = facts["revision"].as_str().unwrap();
        assert!(revisions.insert(at.to_owned()));
        let exported = good(invoke(&dir, &["inference", "--offline", "history", "--at", at, "--json"]));
        let projection: Value = serde_json::from_str(&exported).unwrap();
        assert_eq!(projection["revision"], at);
        assert_eq!(projection["records"].as_array().unwrap().len(), 10 + index);
        let uses = good(invoke(&dir, &["inference", "--offline", "history", "--at", at, "--source", &id(3)]));
        assert!(uses.contains(at) && uses.contains(&format!(
            "4 direct uses in 4 attempts · {} later attempts · 0 capture gaps", 7 + index)), "{uses}");
        assert!(uses.contains(&format!("{} · position 2 · file", id(4))));
        assert!(uses.contains(&format!("{} · position 1 · context", id(10))));
        assert!(!uses.contains(&id(7)));
        let paths = good(invoke(&dir, &["inference", "--offline", "history", "--at", at,
                                        "--bypass", &id(1), &id(3), &id(4)]));
        assert!(paths.contains(at) && paths.contains("Provider delivery and influence remain unknown"));
        assert!(paths.contains(&format!("Through handoff {}\n  {}\n  → file → {}\n  → file → {}",
                                        id(3), id(1), id(3), id(4))), "{paths}");
        assert!(paths.contains(&format!("Around handoff {}\n  {}\n  → file → {}\n  → conversation → {}",
                                        id(3), id(1), id(2), id(4))), "{paths}");
        if index == 0 {
            let empty = good(invoke(&dir, &["inference", "--source", &id(10), "--offline", "history", "--at", at]));
            assert!(empty.contains("No later attempts"));
            let (one, two, three) = (id(1), id(2), id(3));
            for tail in [vec!["--json"], vec!["--source", &one], vec![one.as_str(), &two]] {
                let mut args = vec!["inference", "--offline", "history", "--source", &three];
                args.extend(tail);
                assert!(!invoke(&dir, &args).status.success());
            }
            assert!(!invoke(&dir, &["inference", "--offline", "history", "--source", &id(99)]).status.success());
            for tail in [vec!["--json"], vec!["--source", &one], vec![one.as_str(), &two],
                         vec!["--bypass", &one, &two, &three]] {
                let mut args = vec!["inference", "--offline", "history", "--bypass", &one, &two, &three];
                args.extend(tail);
                assert!(!invoke(&dir, &args).status.success());
            }
            for target in [&one, &id(99)] {
                assert!(!invoke(&dir, &["inference", "--offline", "history", "--bypass",
                                        &one, &two, target]).status.success());
            }
        }
        let report = good(invoke(&dir, &["inference", "--offline", "history", "--at", at]));
        assert!(report.contains("provider request") && report.contains("Declared file producers"));
        if index == 2 {
            assert!(report.contains("First only · 0\n  Second only · 1"));
            assert!(report.contains(&format!("different routes · {}", id(1))));
            assert!(report.contains(&format!("--bypass {} {} {}", id(1),
                projection["records"][10]["id"].as_str().unwrap(), projection["records"][11]["id"].as_str().unwrap())));
            let roles = good(invoke(&dir, &["inference", "--offline", "history", &id(6), &id(10)]));
            assert!(roles.contains("First difference in declared inputs · position"), "{roles}");
            let same = good(invoke(&dir, &["inference", "--offline", "history", &id(6), &id(6)]));
            assert!(same.contains("Declared input order and roles match."), "{same}");
            assert!(roles.contains(&format!("different routes · {}\n  First · file\n  Second · context", id(3))),
                    "{roles}");
            assert!(report.contains(&format!("Both · 1 · latest {}", id(1))));
        }
        assert!(!invoke(&dir, &["inference", "--offline", "history", "--at", "missing"]).status.success());
        let budget = (2 - index).to_string();
        let args = ["impact", "--offline", "history", "--request", "request.json", &pin, "--at", at,
                    "--budget", &budget, "--json"];
        let answer: Value = serde_json::from_str(&good(invoke(&dir, &args))).unwrap();
        assert_eq!(answer["interim"]["total"], 10);
        assert_eq!(answer["interim"]["incomplete"], json!([]));
        assert_eq!(answer["proposal"]["needs"], facts["needs"]);
        assert_eq!(answer["proposal"]["potential"], facts["best"]);
        assert_eq!(answer["proposal"]["curve"], facts["curve"]);
        assert_eq!(facts["recovered"], if index == 2 { json!([id(7)]) } else { json!([]) });
        match index {
            0 => {
                assert!(out.contains(at) && out.contains(&pin));
                assert_eq!(facts["best"], json!([id(6), id(7), id(8)]));
                assert_eq!(facts["needs"][id(7)]["starts"], json!([id(3), id(4)]));
                assert_eq!(facts["needs"][id(7)]["matches"], json!([id(4)]));
                assert_eq!(facts["needs"][id(10)]["blocked"], json!([[id(3), "direct dependency"]]));
            }
            1 => {
                assert_eq!(facts["needs"][id(6)]["blocked"], json!([[id(3), "different output"]]));
                assert_eq!(facts["needs"][id(7)]["starts"], json!([id(4)]));
                assert_eq!(facts["best"].as_array().unwrap().len(), 1);
            }
            _ => assert_eq!(facts["best"], json!([])),
        }
    }
    good(invoke(&dir, &["replay", "history"]));
    assert!(!run(&demo).status.success());
    assert_eq!(snapshot(&dir), saved);
    symlink(&dir, tmp.path().join("redirect")).unwrap();
    assert!(!run(&["demo", "redirect/new"]).status.success());
    assert!(!dir.join("new").exists());
}

#[test]
fn inspect_a_refresh_path_in_the_live_index_before_and_after_a_hold() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let tmp = tempfile::tempdir().unwrap();
    let mut child = itl(tmp.path(), &["inference", "--stdio"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    child.stdin.take().unwrap().write_all(br#"{"append":[["external",[]],["derived",[0]],["external",[1]]]}
{"plan":{"head":3,"edits":[0],"hold":[]}}
{"explain":{"head":3,"edits":[0],"hold":[],"target":2}}
{"explain":{"head":3,"edits":[0],"hold":[1],"target":2}}
{"append":[["opaque",[0]]]}
{"explain":{"head":3,"edits":[0],"hold":[],"target":2}}
{"routes":{"head":4,"edits":[0],"hold":[1],"targets":[3,2,3,1]}}
{"routes":{"head":3,"edits":[0],"hold":[],"targets":[2,1]}}
{"origins":{"head":4,"left":2,"right":3,"hold":[1]}}
{"origins":{"head":3,"left":1,"right":2,"hold":[]}}
"#).unwrap();
    let output = good(child.wait_with_output().unwrap());
    let rows: Vec<serde_json::Value> = output.lines().map(|line| serde_json::from_str(line).unwrap()).collect();
    assert_eq!(serde_json::Value::Array(rows), serde_json::json!([
        {"head":3}, {"refresh":[1],"stops":[[2,"external"]],"held":[]},
        {"path":[0,1,2]}, {"path":[]}, {"head":4}, {"path":[0,1,2]},
        {"parents":[[0,null],[3,0],[1,0]]}, {"parents":[[0,null],[1,0],[2,1]]},
        {"inputs":[[1,2,null]],"stops":[[3,"opaque"]],"held":[1]},
        {"inputs":[[0,1,1],[1,null,2]],"stops":[],"held":[]}
    ]));
}

#[test]
fn one_inert_catalog_per_git_worktree_including_nested_and_linked_projects() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let it = |dir: &Path, args: &[&str]| {
        itl(dir, args).env("HOME", tmp.path()).env("XDG_STATE_HOME", tmp.path().join("state"))
            .env("GIT_DIR", tmp.path().join("wrong")).env("PYTHONPATH", &repo)
            .output().unwrap()
    };
    let a = repo.join("services/a");
    let b = repo.join("services/b");
    fs::create_dir_all(a.join(".itl")).unwrap();
    fs::create_dir_all(&b).unwrap();
    fs::write(a.join(".itl/project.toml"), "broken").unwrap();
    fs::write(repo.join("sitecustomize.py"), "open('unexpected', 'w')").unwrap();
    let list = ["questions", "list", "--json"];
    let untouched = snapshot(&repo);
    assert!(!it(&a, &list).status.success());
    assert_eq!(snapshot(&repo), untouched);
    good(it(&b, &["init"]));
    let root = repo.join(".itl");
    assert_eq!(fs::read_dir(&root).unwrap().count(), 2);
    fs::write(root.join("README.md"), "our guide").unwrap();
    let initialized = snapshot(&repo);
    good(it(&a, &["init"]));
    assert_eq!(snapshot(&repo), initialized);
    fs::create_dir(root.join("questions")).unwrap();
    let question = r#"{"operation":"overview","title":"Count","schema":"itl-question/v1"}"#;
    let shared = root.join("questions/count.json");
    fs::write(&shared, question).unwrap();
    let before = snapshot(&repo);
    let catalog = good(it(&repo, &list));
    assert!(catalog.contains("global/count"));
    assert_eq!(good(it(&a, &list)), catalog);
    assert_eq!(good(it(&b, &list)), catalog);
    let from_service = good(it(&a, &["questions", "list"]));
    assert!(from_service.contains("This project's guide is ../../.itl/README.md"));
    assert!(from_service.contains("../../.itl/questions/count.json"));
    assert_eq!(snapshot(&repo), before);
    assert!(!tmp.path().join("state").exists());
    assert!(!repo.join("hook-log").exists());

    // Both a submodule and a nested repository stop at their own Git root.
    git(&b, &["init", "-q", "vendor"]);
    assert!(!it(&b.join("vendor"), &list).status.success());
    git(&repo, &["-c", "protocol.file.allow=always", "submodule", "add", "-q",
                 repo.to_str().unwrap(), "module"]);
    assert!(repo.join("module/.git").is_file());
    assert!(!it(&repo.join("module"), &list).status.success());

    let linked = tmp.path().join("linked");
    let fork = tmp.path().join("fork");
    git(&repo, &["worktree", "add", "--detach", linked.to_str().unwrap(), "HEAD"]);
    git(tmp.path(), &["clone", "--local", repo.to_str().unwrap(), fork.to_str().unwrap()]);
    let mut paths = std::collections::BTreeSet::new();
    for dir in [&repo, &linked, &fork] {
        if dir != &repo {
            assert!(!it(dir, &list).status.success());
            good(it(dir, &["init"]));
            fs::create_dir(dir.join(".itl/questions")).unwrap();
            fs::copy(&shared, dir.join(".itl/questions/count.json")).unwrap();
        }
        assert_eq!(good(it(dir, &list)), catalog);
        let saved = good(it(dir, &["questions", "copy", "global/count", "local"]));
        assert!(paths.insert(saved.trim().to_string()));
        assert_eq!(fs::read_to_string(saved.trim()).unwrap(), question);
        assert!(!it(dir, &["questions", "copy", "global/count", "local"]).status.success());
    }
}

#[test]
fn version_names_the_build_outside_a_project() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let tmp = tempfile::tempdir().unwrap();
    let version = read(tmp.path(), &["--version"]);
    assert_eq!(version, concat!("itl ", env!("CARGO_PKG_VERSION"), " (", env!("ITL_SOURCE"), ")\n"));
    assert_eq!(read(tmp.path(), &["version"]), version);
    assert_eq!(read(tmp.path(), &["-V"]), version);
}

#[test]
fn every_command_explains_itself_without_running() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    // Outside a project, because some commands create the folder they are given.
    let tmp = tempfile::tempdir().unwrap();
    let here = tmp.path().join("here");
    fs::create_dir(&here).unwrap();
    let all = read(&here, &["help"]);
    assert_eq!((read(&here, &["--help"]), read(&here, &[])), (all.clone(), all.clone()));
    let commands: BTreeSet<_> = all.lines().filter_map(|line| line.strip_prefix("  itl ")?.split(' ').next())
        .filter(|name| *name != "COMMAND").collect();
    assert!(commands.len() > 20 && commands.contains("demo") && commands.contains("run"), "{commands:?}");
    assert_eq!(commands.contains("swarm"), cfg!(feature = "swarm"));
    for name in commands {
        let text = read(&here, &[name, "--help"]);
        assert!(text.contains(&format!("itl {name}")) && text.lines().count() < all.lines().count() / 2, "{text}");
        assert_eq!((read(&here, &["help", name]), read(&here, &[name, "-h"])), (text.clone(), text));
    }
    assert!(snapshot(&here).is_empty());

    let link = read(&here, &["link", "--help"]);
    assert!(link.starts_with("  itl link --invocation ID"), "{link}");
    if cfg!(feature = "jj") {
        assert!(link.ends_with("in a colocated checkout.\n"), "{link}");
    } else {
        assert!(!link.contains("jj:"), "{link}");
    }
    let append = read(&here, &["events", "append", "-h"]);
    assert!(append.starts_with("  itl events append") && append.lines().count() == 5
        && append.contains("over 8 MiB ends the stream with exit 3"), "{append}");
    assert!(read(&here, &["run", "--help"]).contains("--label TEXT"));
    assert_eq!(read(&here, &["show", "3", "--help"]), read(&here, &["show", "--help"]));
    assert_eq!(itl(&here, &["nonsense", "--help"]).output().unwrap().status.code(), Some(2));
    // The program's own flag stays with the program.
    assert_eq!(read(&here, &["run", "--", "sh", "-c", "echo $1", "sh", "--help"]), "--help\n");
}

#[test]
fn init_checks_both_destinations_before_creating_either_file() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let folder = repo.join(".itl");
    fs::create_dir(&folder).unwrap();
    for (name, other) in [("project.toml", "README.md"), ("README.md", "project.toml")] {
        let file = folder.join(name);
        let rejected = || {
            let out = itl(&repo, &["init"]).output().unwrap();
            assert!(!out.status.success() && String::from_utf8_lossy(&out.stderr).contains(name), "{out:?}");
            assert!(!folder.join(other).exists());
        };
        fs::create_dir(&file).unwrap();
        rejected();
        fs::remove_dir(&file).unwrap();
        symlink(tmp.path().join("absent"), &file).unwrap();
        rejected();
        assert!(file.is_symlink() && !file.exists());
        fs::remove_file(&file).unwrap();
        fs::hard_link(repo.join("tracked"), &file).unwrap();
        rejected();
        fs::remove_file(&file).unwrap();
    }
    assert_eq!(fs::read(repo.join("tracked")).unwrap(), b"unstaged");
}

fn save_setup(repo: &Path, files: &[&str]) {
    git(repo, &[&["add"], files].concat());
    git(repo, &[&["-c", "user.name=A", "-c", "user.email=a@example.invalid", "commit", "-qm", "setup", "--"], files].concat());
}

#[test]
fn init_adds_two_files_then_lists_what_is_left_until_a_check_supports_a_commit() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let below = repo.join("src");
    fs::create_dir(&below).unwrap();
    let untouched = snapshot(&repo);
    let bare = good(itl(&repo, &["init"]).current_dir(&below).output().unwrap());
    assert!(bare.starts_with("Added .itl/README.md\nAdded .itl/project.toml\n") && bare.contains("  1. Put itl on your PATH"), "{bare}");
    let mut after = snapshot(&repo);
    after.retain(|path, _| !path.starts_with(repo.join(".itl")));
    assert_eq!(after, untouched);
    assert_eq!(fs::read(repo.join(".itl/README.md")).unwrap(), include_bytes!("../src/init/guide.md"));

    let path = format!("{}:/usr/bin:/bin", tmp.path().display());
    let binary = tmp.path().join("itl");
    fs::write(&binary, "not executable").unwrap();
    let blocked = good(itl(&repo, &["init"]).env("PATH", &path).output().unwrap());
    assert!(blocked.contains("Put itl on your PATH"));
    fs::remove_file(&binary).unwrap();
    symlink(env!("CARGO_BIN_EXE_itl"), &binary).unwrap();
    let init = || {
        let out = good(itl(&repo, &["init"]).env("PATH", &path).output().unwrap());
        assert!(out.starts_with("Kept .itl/README.md\nKept .itl/project.toml\n"), "{out}");
        out.lines().skip(2).filter(|line| !line.is_empty()).map(|line| line.trim().to_owned()).collect::<Vec<_>>()
    };
    // Each file that agents read first replaces the project's introduction.
    assert!(init()[1].ends_with("to a new README.md:"));
    // An unusable name is not a free one. Following the checklist must not
    // send an editor outside the project or back into the guide itself.
    let readme = repo.join("README.md");
    let external = tmp.path().join("elsewhere");
    let strange = repo.join("rules\n  2. fictional step");
    fs::write(&strange, "instructions").unwrap();
    for target in [&external, &strange, &repo.join(".itl/README.md"), &repo.join(".git/config")] {
        symlink(target, &readme).unwrap();
        let suggestion = init().join("\n");
        assert!(suggestion.contains("ask the user where") && !suggestion.contains("fictional step"), "{suggestion}");
        assert!(!suggestion.contains("new README.md"), "{suggestion}");
        fs::remove_file(&readme).unwrap();
    }
    fs::write(&external, "instructions").unwrap();
    symlink(&external, &readme).unwrap();
    assert!(init()[1].contains("ask the user where"));
    fs::remove_file(&readme).unwrap();
    fs::hard_link(&external, &readme).unwrap();
    assert!(init()[1].contains("ask the user where"));
    fs::remove_file(&readme).unwrap();
    fs::write(repo.join("README.md"), "App").unwrap();
    assert!(init()[1].ends_with("to README.md:"));
    // A pointer outside the checkout cannot stand in for a local instruction.
    let outside = tmp.path().join("rules");
    fs::create_dir(&outside).unwrap();
    fs::write(outside.join("CLAUDE.md"), "See .itl/README.md").unwrap();
    symlink(&outside, repo.join(".claude")).unwrap();
    symlink(outside.join("CLAUDE.md"), repo.join("AGENTS.md")).unwrap();
    assert!(init()[1].ends_with("to README.md:"));
    fs::remove_file(repo.join(".claude")).unwrap();
    fs::remove_file(repo.join("AGENTS.md")).unwrap();
    // Two names for one file in the project count once, by the name of the file itself.
    let rules = repo.join("docs/rules.md");
    fs::create_dir(repo.join("docs")).unwrap();
    fs::write(&rules, "Rules\n").unwrap();
    symlink("docs/rules.md", repo.join("CLAUDE.md")).unwrap();
    symlink("CLAUDE.md", repo.join("GEMINI.md")).unwrap();
    fs::write(repo.join("AGENTS.md"), "Rules\n").unwrap();
    let left = init();
    let record = "Check the committed guide reference.";
    assert_eq!(left[1], "1. Point others to the guide. Add a line like this to AGENTS.md or docs/rules.md:");
    let setup = "Commit only .itl/README.md, .itl/project.toml and";
    assert_eq!(left[0], "Left to do:");
    assert!(left[3].contains("required checks before committing"));
    assert_eq!(left[4], format!("3. {setup} the line that points to the guide. This checkout uses Git, on branch main."));
    assert!(left[5].contains(record) && left[7].ends_with("':(top,literal)AGENTS.md'"));
    let question = "Which changed files did this run exercise?";
    assert_eq!(left[8], format!("5. {question}"));
    assert!(left[9].contains("Link only a run that supported this commit"));
    assert_eq!(left[10], "itl link --invocation INVOCATION HEAD");

    // Follow the list. Only Git keeps a branch checked out in a checkout set up for both.
    fs::write(&rules, format!("Rules\n{}\n", left[2])).unwrap();
    let commit = |tool| format!("2. {setup} the line in docs/rules.md. This checkout uses {tool}.");
    assert_eq!(init()[2], commit("Git, on branch main"));
    git(&repo, &["checkout", "-q", "--detach"]);
    assert_eq!(init()[2], commit("Git, with no branch checked out"));
    fs::create_dir(repo.join(".jj")).unwrap();
    let left = init();
    assert_eq!(left[2], commit("jj"));
    assert!(left[5].ends_with("':(top,literal)docs/rules.md'") && left[6].ends_with(question));
    assert!(left[7].contains("HEAD as shown, it is jj's @-"));
    git(&repo, &["checkout", "-q", "main"]);
    let save = |files: &[&str]| save_setup(&repo, files);
    save(&[".itl/README.md", "CLAUDE.md", "docs"]);
    assert_eq!(init()[2], commit("Git, on branch main"));
    // A check from just before a commit counts for that commit, but not for the ones after it.
    let check = |label| { read(&repo, &["run", "--label", label, "--", "true"]); };
    check("first");
    assert!(init().iter().any(|line| line.contains("label \"first\"")));
    save(&["README.md"]);
    assert!(!init().join("\n").contains("candidate"));
    check("second");
    save(&[".itl"]);
    assert!(init()[2].contains("label \"second\""));
    save(&["AGENTS.md"]);
    assert!(init()[1].contains(record));

    // A check that fails is recorded, but there is nothing to link yet.
    assert!(!itl(&repo, &["run", "--", "false"]).output().unwrap().status.success());
    assert!(init()[1].contains(record));
    good(itl(&repo, &["run", "--label", "type check", "--", "true"]).output().unwrap());
    let left = init();
    assert!(left[1].contains("Inspect this candidate") && left[2].contains("label \"type check\""));
    assert!(left[4].contains("try this instead") && left[8].ends_with(question));
    let candidate = left[3].strip_prefix("itl show ").unwrap();
    let link = || read(&repo, &["link", "--invocation", candidate, "HEAD"]);
    let assertion = link();
    let head = git(&repo, &["rev-parse", "--short=12", "HEAD"]);
    let ready = init();
    assert!(ready[0].starts_with("Ready.") && ready[0].contains(head.trim()));
    assert!(!ready.iter().any(|line| line.contains(question)));
    assert!(ready[1].contains("exit 0") && ready[1].contains("label \"type check\""));
    assert!(ready[2].contains(&format!("links directly to commit {}", head.trim())));
    // Moving the pointer locally must not hide the one in HEAD.
    fs::write(&rules, "Rules\n").unwrap();
    fs::write(repo.join("README.md"), "See .itl/README.md").unwrap();
    assert_eq!(init(), ready);
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let before = snapshot(&dir);
    read(&repo, &["withdraw", assertion.split_whitespace().nth(1).unwrap()]);
    assert_eq!(init(), left);
    // A missing detail may hide the withdrawal. Linking this invocation would fail.
    let marker = snapshot(&dir).into_keys().find(|p|
        p.file_name().unwrap().as_encoded_bytes().starts_with(b"data-") && !before.contains_key(p)).unwrap();
    fs::rename(&marker, tmp.path().join("missing")).unwrap();
    let incomplete = init().join("\n");
    assert!(incomplete.contains("Incomplete session details") && incomplete.contains(record)
        && incomplete.contains(question) && incomplete.contains("itl link --invocation INVOCATION HEAD"), "{incomplete}");
    fs::rename(tmp.path().join("missing"), &marker).unwrap();
    assert_eq!(init(), left);
    // An explicit link keeps naming its original commit after the branch advances.
    link();
    save(&["README.md"]);
    let advanced = init();
    let current = git(&repo, &["rev-parse", "--short=12", "HEAD"]);
    assert_ne!(current, head);
    assert!(advanced[0].starts_with("Ready.") && advanced[0].contains(current.trim()));
    assert_eq!(advanced[1], ready[1]);
    assert!(advanced[2].contains(head.trim()) && advanced[2].contains("different from HEAD"));

    // Nothing is written through a link that leaves the project.
    fs::rename(repo.join(".itl"), tmp.path().join("outside")).unwrap();
    symlink("../outside", repo.join(".itl")).unwrap();
    fs::remove_file(tmp.path().join("outside/README.md")).unwrap();
    assert!(!itl(&repo, &["init"]).output().unwrap().status.success());
    assert!(!tmp.path().join("outside/README.md").exists());
}

#[test]
fn init_offers_a_committed_reference_check_and_keeps_pre_commit_runs_as_candidates() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let rules = "team's rules.md";
    fs::write(repo.join(rules), "Run the converter test before committing.\n").unwrap();
    symlink(rules, repo.join("AGENTS.md")).unwrap();
    let below = repo.join("src");
    fs::create_dir(&below).unwrap();
    // The printed commands work below the root, with only Git and itl on PATH.
    symlink(env!("CARGO_BIN_EXE_itl"), tmp.path().join("itl")).unwrap();
    symlink("/usr/bin/git", tmp.path().join("git")).unwrap();
    let init = || good(itl(&repo, &["init"]).current_dir(&below).env("PATH", tmp.path()).output().unwrap());
    let shell = |line: &str| command(&repo, "/bin/sh").current_dir(&below).env("PATH", tmp.path())
        .args(["-c", line]).output().unwrap();
    let first = init();
    let check = first.lines().map(str::trim).find(|s| s.starts_with("itl run ")).unwrap();
    assert!(first.contains("only that the file at HEAD mentions .itl/README.md"));
    assert!(first.contains("unfinished edits") && first.contains("Link only a run that supported this commit"));
    fs::write(repo.join(rules), "See .itl/README.md\n").unwrap();
    assert_eq!(shell(check).status.code(), Some(1)); // Still only in the working copy.
    read(&repo, &["run", "--label", "converter test", "--", "sh", "-c", "test $((100 * 9 / 5 + 32)) = 212"]);
    let candidate = init();
    assert!(candidate.contains("candidate") && candidate.contains("label \"converter test\""));
    assert!(candidate.contains("itl show ") && candidate.contains("itl link --invocation INVOCATION HEAD"));
    assert!(candidate.contains(check) && !candidate.contains("Ready."));

    let before = git(&repo, &["rev-parse", "HEAD"]);
    let prior = itl(&repo, &["run", "--label", "local reference", "--", "grep", "-Fq", ".itl/README.md", rules]).output().unwrap();
    let invocation = std::str::from_utf8(&prior.stderr).unwrap().split_whitespace().nth(4).unwrap();
    save_setup(&repo, &[".itl", "AGENTS.md", rules]);
    let head = git(&repo, &["rev-parse", "HEAD"]);
    let after = init();
    assert!(after.contains(&format!("itl show {invocation}")) && after.contains(&before[..12]) && after.contains(&head[..12]));
    let link = first.lines().map(str::trim).find(|s| s.starts_with("itl link ")).unwrap();
    good(shell(&link.replace("INVOCATION", invocation)));
    let ready = init();
    assert!(ready.contains(&format!("starting HEAD {}", &before[..12])));
    assert!(ready.contains(&format!("links directly to commit {}", &head[..12])));
    fs::write(repo.join(rules), "unfinished edit\n").unwrap();
    good(shell(check)); // The same command now succeeds on the committed file.
    assert_eq!(git(&repo, &["show", ":tracked"]), "staged");
    assert_eq!(fs::read(repo.join("tracked")).unwrap(), b"unstaged");
    assert_eq!(fs::read(repo.join("untracked")).unwrap(), b"private instruction bytes");
}

#[test]
fn init_separates_direct_and_session_targets_even_when_a_withdrawal_is_missing() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    symlink(env!("CARGO_BIN_EXE_itl"), tmp.path().join("itl")).unwrap();
    let path = format!("{}:/usr/bin:/bin", tmp.path().display());
    let init = || good(itl(&repo, &["init"]).env("PATH", &path).output().unwrap());
    fs::write(repo.join("README.md"), "See .itl/README.md\n").unwrap();
    init();
    save_setup(&repo, &[".itl", "README.md"]);
    let a = git(&repo, &["rev-parse", "HEAD"]);
    let step = itl(&repo, &["run", "--label", "guide", "--", "git", "grep", "-Fq", ".itl/README.md", "HEAD", "--", "README.md"])
        .output().unwrap();
    let session = session(&step);
    let id = std::str::from_utf8(&step.stderr).unwrap().split_whitespace().nth(4).unwrap();
    let direct = || read(&repo, &["link", "--invocation", id, "HEAD"]).split_whitespace().nth(1).unwrap().to_owned();
    let first = direct();
    read(&repo, &["link", &session, "HEAD"]);
    fs::write(repo.join("next"), "later change").unwrap();
    save_setup(&repo, &["next"]);
    let b = git(&repo, &["rev-parse", "HEAD"]);
    let second = direct();
    read(&repo, &["link", &session, "HEAD"]);
    let both = init();
    for kind in ["links directly", "whole session"] {
        let line = both.lines().find(|s| s.contains(kind)).unwrap();
        assert!(line.contains(&a[..12]) && line.contains(&b[..12]) && line.contains("including HEAD"), "{both}");
    }
    read(&repo, &["withdraw", &second]);
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let before = snapshot(&dir);
    read(&repo, &["withdraw", &first]);
    let marker = snapshot(&dir).into_keys().find(|p|
        p.file_name().unwrap().as_encoded_bytes().starts_with(b"data-") && !before.contains_key(p)).unwrap();
    fs::rename(&marker, tmp.path().join("held")).unwrap();
    let partial = init();
    assert!(partial.contains("Ready.") && partial.contains("whole session") && partial.contains("Direct links for this run are unknown"));
    assert!(!partial.contains("links directly") && !partial.contains("No direct link"));
    fs::rename(tmp.path().join("held"), &marker).unwrap();
    assert!(init().contains("No direct link for this run."));
    read(&repo, &["run", "--session", &session, "--label", "unrelated", "--", "true"]);
    let later = init();
    assert!(later.contains("label \"unrelated\"") && later.contains("No direct link for this run."));
    assert!(later.contains(&format!("whole session {session}")) && !later.contains("links directly"));
}

#[test]
fn every_command_in_the_project_guide_works_as_written() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    read(&repo, &["init"]);
    let guide = fs::read_to_string(repo.join(".itl/README.md")).unwrap();
    let (mut commands, mut block) = (Vec::new(), false);
    for line in guide.lines() {
        if line.starts_with("```") { block = !block; }
        else if block { commands.push(line); }
        else if line.starts_with("| ") { commands.extend(line.split('`').skip(1).step_by(2)); }
    }
    assert!(commands.len() > 12 && commands.iter().all(|c| c.contains("itl ")), "{commands:?}");

    symlink(env!("CARGO_BIN_EXE_itl"), tmp.path().join("itl")).unwrap();
    for (client, stream) in [
        ("claude", r#"{"type":"system","subtype":"init","session_id":"a"}
{"type":"result","session_id":"a","subtype":"success"}"#),
        ("codex", r#"{"type":"turn.started"}
{"type":"turn.completed"}"#),
        ("agy", r#"{"event":"init","conversation_id":"a"}
{"event":"result","result":{"conversation_id":"a","status":"SUCCESS"}}"#),
    ] { script(&tmp.path().join(client), &format!("cat <<'END'\n{stream}\nEND")); }
    let path = format!("{}:/usr/bin:/bin", tmp.path().display());
    // The guide names its placeholders in capitals. Earlier commands print the IDs.
    let mut names = vec![("COMMAND", "true".to_owned()), ("PROMPT", "hello".to_owned())];
    for written in commands {
        let line = names.iter().fold(written.to_owned(), |line, (name, value)| line.replace(name, value));
        let out = command(&repo, "sh").args(["-c", &line]).env("PATH", &path).output().unwrap();
        let notes = String::from_utf8_lossy(&out.stderr).into_owned();
        assert!(out.status.success() && !notes.contains("capture"), "{line}\n{out:?}");
        let printed = String::from_utf8(out.stdout).unwrap();
        let words = |text: &str, at| text.split_whitespace().nth(at).unwrap().to_owned();
        if written.contains("COMMAND") && names.len() == 2 {
            names.extend([("SESSION", words(&notes, 2)), ("INVOCATION", words(&notes, 4)), ("ID", words(&notes, 4))]);
        } else if written.starts_with("itl link") {
            names.push(("ASSERTION", words(&printed, 1)));
        } else if written.starts_with("itl why") {
            assert!(printed.contains("unit tests"), "{printed}");
        } else if written.starts_with("itl events --from") {
            assert!(printed.contains("StartupMeasured"), "{printed}");
        }
    }
    assert_eq!(names.len(), 6);
    let runs = read(&repo, &["sessions"]);
    for client in ["Claude", "Codex"] { assert!(runs.contains(client), "{runs}"); }
}

#[test]
fn a_git_that_cannot_disable_lazy_fetches_still_records_and_fetches_nothing() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    // Git 2.43.0 rejects the option and ignores the variable.
    let bin = tmp.path().join("bin");
    fs::create_dir(&bin).unwrap();
    script(&bin.join("git"), "case \" $* \" in *' --no-lazy-fetch '*) exit 129;; esac\nunset GIT_NO_LAZY_FETCH\nexec /usr/bin/git \"$@\"");
    let old = |dir: &Path, args: &[&str]| {
        itl(dir, args).env("PATH", format!("{}:/usr/bin:/bin", bin.display())).output().unwrap()
    };
    session(&old(&repo, &["run", "--", "true"]));

    // The clone lacks the file. Its remote and its bundle address both offer it.
    let part = tmp.path().join("part");
    let bundle = tmp.path().join("bundle");
    git(&repo, &["config", "uploadpack.allowFilter", "true"]);
    git(&repo, &["bundle", "create", "-q", bundle.to_str().unwrap(), "--all"]);
    git(tmp.path(), &["clone", "-q", "--no-checkout", "--filter=blob:none",
                      &format!("file://{}", repo.display()), "part"]);
    git(&part, &["config", "fetch.bundleURI", bundle.to_str().unwrap()]);
    let lookup = ["why", "--file", "tracked"];
    let before = snapshot(&part);
    assert!(!old(&part, &lookup).status.success());
    assert!(snapshot(&part) == before);
    git(&part, &["cat-file", "-e", "HEAD:tracked"]);
    good(old(&part, &lookup));
}

#[test]
fn inference_offers_a_first_capture_and_only_reports_the_one_observed_start() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let start = read(&repo, &["inference"]);
    assert!(start.contains("itl run") && start.contains("itl demo"));
    read(&repo, &["run", "--output", "tracked", "--", "true"]);
    let one = read(&repo, &["inference"]);
    assert!(one.contains("One attempt") && one.contains("Declared file producers"));
    assert!(one.contains("provider request unobserved") && !one.contains("between these attempts"));
    read(&repo, &["run", "--", "true"]);
    assert!(read(&repo, &["inference"]).contains("between these attempts"));
}

#[test]
fn catalog_replays_picks_at_their_own_cutoffs_and_never_reuses_a_late_finish() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let json = |args: &[&str]| serde_json::from_str::<serde_json::Value>(&read(&repo, args)).unwrap();
    // Python can close its input before it gets the program. That is a setup failure
    // even when it returns zero. Only a closed output reader is harmless.
    script(&tmp.path().join("python3"), "exit \"$CODE\"");
    let early = |code: &str| itl(&repo, &["init", "--history"]).env("CODE", code)
        .env("PATH", format!("{}:/usr/bin:/bin", tmp.path().display())).output().unwrap();
    assert_eq!(early("23").status.code(), Some(23));
    let incomplete = early("0");
    assert!(!incomplete.status.success() && String::from_utf8_lossy(&incomplete.stderr).contains("python3 ended"), "{incomplete:?}");
    assert!(!repo.join(".itl/questions").exists());
    let (reader, writer) = std::io::pipe().unwrap();
    drop(reader);
    let setup = itl(&repo, &["init", "--history"]).stdout(writer).output().unwrap();
    assert!(setup.status.success() && setup.stderr.is_empty(), "{setup:?}");
    assert!(repo.join(".itl/questions/outcomes.json").is_file());
    let questions = snapshot(&repo.join(".itl"));
    assert!(read(&repo, &["questions", "list"]).contains("global/picks"));
    assert!(!tmp.path().join("state").exists());
    let id = || read(&repo, &["id"]).trim().to_owned();
    let (fast, slow, failed, late, none) = (id(), id(), id(), id(), id());
    read(&repo, &["run", "--once", &fast, "--", "true"]);
    read(&repo, &["run", "--once", &slow, "--uses", &fast, "--", "true"]);
    let exit = itl(&repo, &["run", "--once", &failed, "--", "sh", "-c", "exit 3", "private argument"])
        .output().unwrap();
    assert_eq!(exit.status.code(), Some(3));
    let mut pending = itl(&repo, &["run", "--once", &late, "--", "sh", "-c", "echo ready; read x"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn().unwrap();
    let mut note = String::new();
    BufReader::new(pending.stdout.take().unwrap()).read_line(&mut note).unwrap();
    assert_eq!(note, "ready\n");
    let first = json(&["pick", &late, &failed, &fast, "--json"]);
    assert_eq!(first["winner"], fast);
    let empty = itl(&repo, &["pick", &late, &failed, "--id", &none]).output().unwrap();
    assert_eq!(empty.status.code(), Some(1));
    let head = read(&repo, &["impact", "--head"]);
    pending.stdin.take().unwrap().write_all(b"done\n").unwrap();
    assert!(pending.wait().unwrap().success());
    let priority = json(&["pick", &slow, &fast, "--order", "listed", "--json"]);
    assert_eq!(priority["winner"], slow);
    let path = PathBuf::from(read(&repo, &["path"]).trim());
    let journal = snapshot(&path);

    // Read the old revision for the first time *after* the pending exit.
    let early = json(&["ask", "global/outcomes", "--local", "--at", head.trim(), "--save", "early", "--json"]);
    assert_eq!(early["results"][0]["unexpected_ids"], serde_json::json!([failed]));
    assert_eq!(early["results"][0]["unresolved_ids"], serde_json::json!([late]));
    let current = json(&["ask", "global/outcomes", "--local", "--save", "later", "--json"]);
    assert_eq!(current["results"][0]["counts"]["expected"], 3);
    let choices = json(&["ask", "global/picks", "--local", "--save", "choices", "--json"]);
    let rows = &choices["results"][0];
    assert_eq!(rows["expected"], current["results"][0]["expected"]);
    let first_id = first["pick"]["id"].as_str().unwrap();
    let last_id = priority["pick"]["id"].as_str().unwrap();
    assert_eq!(rows["unexpected_ids"], serde_json::json!([last_id]));
    assert_eq!(rows["unresolved_ids"], serde_json::json!([none]));
    let context = |key: &str| &rows["cases"][key]["records"][0]["context"];
    assert_eq!(context(first_id)["alternative"]["winner"], fast);
    assert_eq!(context(first_id)["pick"]["candidates"], first["pick"]["candidates"]);
    assert_eq!(context(last_id)["alternative"]["winner"], fast);
    assert_eq!(context(last_id)["pick"]["winner"], slow);
    let refs = json(&["ask", "global/references", "--local", "--id", &fast, "--json"]);
    assert_eq!(refs["results"][0]["occurrences"], 3);
    let before = json(&["questions", "where", &late, "--local", "--at", head.trim(), "--json"]);
    let after = json(&["questions", "where", &late, "--local", "--json"]);
    assert_eq!(before["lookup"]["revision"], early["results"][0]["revision"]);
    assert_eq!(after["lookup"]["revision"], rows["revision"]);
    assert_eq!(before["lookup"]["studies"]["global/outcomes"]["matches"][0]["state"], "unresolved");
    assert_eq!(after["lookup"]["studies"]["global/outcomes"]["matches"][0]["state"], "expected");
    let picks = &after["lookup"]["studies"]["global/picks"]["matches"];
    let prior = &before["lookup"]["studies"]["global/picks"]["matches"];
    assert_eq!(prior.as_array().unwrap().len(), 2);
    assert_eq!(picks.as_array().unwrap().len(), 2);
    assert_eq!(picks[0]["case"], first_id);
    assert_eq!(picks[1]["case"], none);
    assert_eq!(picks[1]["state"], "unresolved");
    for (i, hit) in picks.as_array().unwrap().iter().enumerate() {
        assert_eq!(hit["record"]["context"], prior[i]["record"]["context"]);
        assert_eq!(hit["direct"], true);
        assert_eq!(hit["path"], "unreached");
        assert!(hit["record"]["context"]["pick"]["candidates"][0]["finished"].is_null());
    }
    let check = json(&["questions", "verify", "early", "--pin", early["saved"]["sha256"].as_str().unwrap(),
                       "--local", "--json"]);
    assert_eq!(check["journal_head"], head.trim());
    assert_eq!(snapshot(&path), journal);
    assert_eq!(snapshot(&repo.join(".itl")), questions);
    assert!(!itl(&repo, &["ask", "global/outcomes", "--local", "--at", &"0".repeat(64)])
            .output().unwrap().status.success());

    // Replay and comparison use only the two retained projections.
    fs::rename(&path, tmp.path().join("detached")).unwrap();
    // Ask about picks on an outcome answer's prefix. The late finish
    // and the pick made after that finish are both outside this input.
    let cursor = json(&["ask", "global/picks", "--answer", "early", "--save", "cursor", "--json"]);
    assert_eq!(cursor["results"][0]["source_id"], head.trim());
    assert_eq!(cursor["results"][0]["unresolved_ids"], serde_json::json!([none]));
    assert!(cursor["results"][0]["cases"].get(last_id).is_none());
    let verify = json(&["questions", "verify", "cursor", "--json"]);
    assert_eq!(verify["inventory_answer_sha256"], early["saved"]["sha256"]);
    let diff = json(&["questions", "compare", "early", "later", "--json"]);
    assert_eq!(diff["comparison"]["gained"], serde_json::json!([late]));
    assert_eq!(diff["comparison"]["citation_only"].as_array().unwrap().len(), 3);
    // A received answer is normally standalone. Only a named draft needs
    // this worktree's private files. No journal access or import is needed.
    let paths = json(&["questions", "inspect", "--json"]);
    let file = Path::new(paths["paths"]["answers"].as_str().unwrap()).join("early.json");
    let inventory = Path::new(paths["paths"]["inventories"].as_str().unwrap())
        .join(format!("{}.jsonl", early["results"][0]["revision"].as_str().unwrap()));
    // Inspection of a received packet can run outside Git. The later
    // completion is absent even when inspecting a record directly.
    let outside = tmp.path().join("recipient");
    fs::create_dir(&outside).unwrap();
    let record: serde_json::Value = serde_json::from_str(&read(&outside,
        &["questions", "fields", "--file", file.to_str().unwrap(), "--pin", early["saved"]["sha256"].as_str().unwrap(),
          "--inventory", inventory.to_str().unwrap(), "--id", &late, "--json"])).unwrap();
    assert_eq!(record["scope"]["source_id"], head.trim());
    assert_eq!(record["detail"]["record"]["gaps"]["outcome"], "completion not recorded");
    let proposed = json(&["questions", "fields", "--file", file.to_str().unwrap(),
                          "--pin", early["saved"]["sha256"].as_str().unwrap(), "--inventory", inventory.to_str().unwrap(),
                          "--template", "attempt", "outcome", "--by", "record", "--expect", r#"{"Exit":0}"#,
                          "--draft", "global/exits", "private", "--json"]);
    assert!(Path::new(proposed["created"].as_str().unwrap()).is_file());
    assert_eq!(proposed["scope"]["answer"]["comparable"], true);
    let draft = read(&repo, &["questions", "copy", "global/outcomes", "edits"]);
    let mut spec: serde_json::Value = serde_json::from_slice(&fs::read(draft.trim()).unwrap()).unwrap();
    spec["expected"] = serde_json::json!([{"Exit": 0}, {"Exit": 3}]);
    fs::write(draft.trim(), serde_json::to_vec(&spec).unwrap()).unwrap();
    let saved = json(&["questions", "challenge", "--file", file.to_str().unwrap(),
                       "--inventory", inventory.to_str().unwrap(), "--pin", early["saved"]["sha256"].as_str().unwrap(),
                       "--draft", "global/outcomes", "edits", "--case", &failed, "--save", "edited", "--json"]);
    assert_eq!(saved["case"]["after"]["state"], "expected");
    let checked = json(&["questions", "verify", "edited", "--pin", saved["saved"]["sha256"].as_str().unwrap(),
                         "--show", "--json"]);
    assert_eq!(checked["verification"]["challenge_sha256"], early["saved"]["sha256"]);
    assert_eq!(checked["report"]["results"][0]["unresolved_ids"], serde_json::json!([late]));
    assert_eq!(checked["report"]["results"][0]["source_id"], head.trim());
    assert_eq!(snapshot(&repo.join(".itl")), questions);
    assert!(read(&repo, &["questions", "verify", "choices", "--show"]).contains("Hypothetical earliest"));
    assert!(!itl(&repo, &["questions", "verify", "choices", "--local"]).output().unwrap().status.success());
    for (_, (mode, bytes)) in snapshot(&tmp.path().join("state/itl")) {
        assert_eq!(mode & 0o077, 0);
        assert!(!bytes.windows(16).any(|b| b == b"private argument"));
    }
}

#[test]
fn changed_files_match_only_the_parent_where_the_bytes_changed() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let root = git(&repo, &["rev-parse", "HEAD"]);
    let save = |parents: &[&str]| {
        let tree = git(&repo, &["write-tree"]);
        let mut cmd = command(&repo, "git");
        cmd.args(["-c", "user.name=Demo", "-c", "user.email=demo@example.invalid",
                  "commit-tree", tree.trim(), "-m", "test"]);
        for parent in parents { cmd.args(["-p", parent]); }
        let id = good(cmd.output().unwrap()).trim().to_string();
        git(&repo, &["update-ref", "HEAD", &id]);
        id
    };
    let observe = || session(&itl(&repo, &["run", "--output", "--changed", "--", "true"]).output().unwrap());
    fs::write(repo.join("--changed"), "same bytes").unwrap();
    git(&repo, &["add", "--", "--changed"]);
    let left = save(&[root.trim()]);
    let unchanged = observe();
    git(&repo, &["update-index", "--force-remove", "--", "--changed"]);
    let right = save(&[root.trim()]);
    let added = observe();
    git(&repo, &["add", "--", "--changed"]);
    git(&repo, &["update-index", "--chmod=+x", "--", "--changed"]);
    let merge = save(&[&left, &right]);
    // The literal lookup accepts both parents. The tree difference
    // excludes the parent where only the executable bit changed.
    let literal = read(&repo, &["why", "--file", "--changed"]);
    assert!(literal.contains(&unchanged) && literal.contains(&added));
    let report = read(&repo, &["why", &merge, "--changed"]);
    assert!(report.contains(&added) && report.contains(&right) && report.contains("\"--changed\""));
    assert!(!report.contains(&unchanged) && !report.contains(&left));
    let link = read(&repo, &["link", &added]);
    assert!(read(&repo, &["why", "--changed"]).contains("No new matches"));
    read(&repo, &["withdraw", link.split_whitespace().nth(1).unwrap()]);
    assert!(read(&repo, &["why", "--changed"]).contains("No new matches"));
}

#[test]
fn overlapping_commit_assertions_keep_each_start_once_in_order() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let cli = |args: &[&str]| read(&repo, args);
    let first = cli(&["id"]);
    let middle = cli(&["id"]);
    let owner = session(&itl(&repo, &["run", "--once", first.trim(), "--label", "start", "--", "true"]).output().unwrap());
    cli(&["run", "--once", middle.trim(), "--label", "middle", "--", "true"]);
    cli(&["run", "--session", &owner, "--label", "return", "--", "true"]);
    let link = |args: &[&str]| cli(args).split_whitespace().nth(1).unwrap().to_owned();
    let whole = link(&["link", &owner]);
    let middle_id = link(&["link", "--invocation", middle.trim()]);
    let single = link(&["link", "--invocation", first.trim()]);
    let check = |expected: &[&str]| {
        let text = cli(&["why"]);
        let report: serde_json::Value = serde_json::from_str(&cli(&["why", "--json"])).unwrap();
        let labels = text.lines().filter_map(|line| line.split_once("label \"")?.1.split('"').next());
        assert_eq!(labels.collect::<Vec<_>>(), expected);
        let calls = report["invocations"].as_array().unwrap();
        assert_eq!(calls.iter().map(|row| row["label"].as_str().unwrap()).collect::<Vec<_>>(), expected);
        for assertion in report["assertions"].as_array().unwrap() {
            assert_eq!(text.matches(assertion["id"].as_str().unwrap()).count(), 1);
        }
    };
    check(&["start", "middle", "return"]);
    cli(&["withdraw", &single]);
    check(&["start", "middle", "return"]);
    let mixed = cli(&["link", "--invocation", middle.trim(), "--invocation", first.trim()]);
    assert!(mixed.starts_with(&format!("existing assertion {middle_id} ")));
    assert!(mixed.lines().nth(1).unwrap().starts_with("assertion "));
    assert!(!mixed.contains(&single));
    cli(&["withdraw", &whole]);
    check(&["start", "middle"]);
}

#[test]
fn scoped_contributions_keep_the_handoff_and_exclude_later_steps() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let run = |args: &[&str], code| {
        let output = itl(&repo, args).output().unwrap();
        assert_eq!(output.status.code(), Some(code), "{output:?}");
        let invocation = std::str::from_utf8(&output.stderr).unwrap().split_whitespace().nth(4).unwrap();
        (session(&output), invocation.to_owned())
    };
    let save = |file: &str| {
        git(&repo, &["add", file]);
        let tree = git(&repo, &["write-tree"]);
        let tip = good(command(&repo, "git").args(["-c", "user.name=Demo", "-c", "user.email=demo@example.invalid",
            "commit-tree", tree.trim(), "-p", "HEAD", "-m", file]).output().unwrap());
        git(&repo, &["update-ref", "HEAD", tip.trim()]);
        tip.trim().to_owned()
    };
    let (a, example) = run(&["run", "--label", "write expected", "--file-names", "--output", "expected", "--",
        "sh", "-c", "echo 2 > expected"], 0);
    let (_, fail) = run(&["run", "--session", &a, "--label", "check before", "--", "test", "1", "=", "2"], 1);
    let (c, _) = run(&["run", "--label", "unrelated", "--", "sh", "-c", "echo docs > manual"], 0);
    fs::create_dir(repo.join("private-dir")).unwrap();
    fs::copy(repo.join("expected"), repo.join("private-dir/copied example")).unwrap();
    fs::copy(repo.join("untracked"), repo.join("private-dir/rules.md")).unwrap();
    let (b, fix) = run(&["run", "--label", "check rounding", "--file-names", "--instructions", "private-dir/rules.md",
        "--input", &example, "private-dir/copied example", "--input", &example, "expected", "--output", "rule", "--",
        "sh", "-c", "echo 2 > rule && cmp expected rule"], 0);
    assert!(read(&repo, &["sessions"]).contains("itl show 3"));
    assert!(read(&repo, &["show", "2"]).contains("unrelated"));
    let producer = read(&repo, &["show", &a]);
    assert!(producer.contains("Exit(1)") && producer.contains(" UTC"));
    assert!(producer.contains(&format!(r#"matching file "copied example" declared by {fix} "check rounding"  Exit(0)  session {b}  → itl show {fix}"#)));
    assert!(!producer.contains(&c));
    assert!(producer.contains(r#"observed output "expected""#));
    let picked = read(&repo, &["pick", &fix, &fail]);
    assert!(read(&repo, &["show", &b]).contains(&format!("selected for pick {}", picked.trim())));
    assert!(read(&repo, &["show", &a]).contains(&format!("candidate for pick {}", picked.trim())));
    symlink("expected", repo.join("alias")).unwrap();
    fs::write(repo.join("large"), vec![0u8; 1024 * 1024 + 1]).unwrap();
    fs::create_dir(repo.join("cases")).unwrap();
    fs::write(repo.join("cases/a[*]"), b"2\n").unwrap();
    git(&repo, &["add", "expected", "alias", "large", "cases"]);
    let first = save("rule");
    let unlinked = read(&repo, &["why"]);
    assert!(unlinked.contains("no active session evidence") && unlinked.contains("--file PATH") && unlinked.contains("--changed"));
    fs::write(repo.join("expected"), "different now").unwrap();
    let head = read(&repo, &["impact", "--head"]);
    let possible = read(&repo, &["why", "--file", "expected"]);
    assert!(possible.contains("Output bytes match") && possible.contains("may have existed"));
    assert_eq!(possible.matches("itl link --invocation").count(), 2);
    for (id, session) in [(&example, &a), (&fix, &b)] {
        assert!(possible.contains(&format!("itl link --invocation {id} {first}")));
        assert!(possible.contains(&format!("session {session}")));
        assert!(possible.contains(&format!("itl show {id}")));
    }
    assert!(!possible.contains(&c) && !possible.contains(&fail));
    let changed = good(itl(&repo, &["why", "--changed"]).current_dir(repo.join("cases")).output().unwrap());
    assert!(changed.contains("4 path comparisons") && changed.contains("1 over 1 MiB skipped"));
    assert!(changed.contains("\"expected\"") && changed.contains("\"cases/a[*]\"") && changed.contains("\"rule\""));
    assert!(!changed.contains(&c) && !changed.contains(&fail) && !changed.contains("tracked"));
    assert_eq!(changed.matches("itl link --invocation").count(), 2);
    assert!(changed.contains("repeat --invocation ID"));
    for id in [&example, &fix] {
        assert!(changed.contains(&format!("itl link --invocation {id} {first}")));
    }
    for args in [vec!["why", "--changed", "--json"], vec!["why", &first, "--changed", "--at", head.trim()],
                 vec!["why", "--tools", "--changed"], vec!["why", &first, "--tools", "--tools"]] {
        let output = itl(&repo, &args).output().unwrap();
        assert!(!output.status.success() && output.stdout.is_empty());
    }
    let nested = itl(&repo, &["why", &first, "--file", "cases/a[*]"])
        .current_dir(repo.join("cases")).output().unwrap();
    assert!(good(nested).contains(&example));
    assert!(read(&repo, &["why", "--file", "tracked"]).contains("No new matches"));
    for invalid in ["alias", "large", "cases", "../expected", "/expected", "cases/*", ":(glob)*"] {
        let rejected = itl(&repo, &["why", "--file", invalid]).output().unwrap();
        assert!(!rejected.status.success() && rejected.stdout.is_empty(), "{invalid}");
    }
    assert_eq!(head, read(&repo, &["impact", "--head"]));
    assert_eq!(unlinked, read(&repo, &["why"]));
    // A session ID cannot substitute for a selected invocation. Neither a
    // bad last step nor a missing argument may confirm the earlier ones.
    for args in [vec!["link", "--invocation", &fix, "--invocation", &a, &first],
                 vec!["link", "--invocation", &example, "--invocation"],
                 vec!["link", "--invocation", &example, "HEAD", "--invocation", &fix]] {
        let result = itl(&repo, &args).output().unwrap();
        assert!(!result.status.success() && result.stdout.is_empty());
        assert_eq!(head, read(&repo, &["impact", "--head"]));
    }
    let reply = read(&repo, &["link", "--invocation", &fix, "--invocation", &fail,
                              "--invocation", &example, "--invocation", &fix, &first]);
    let ids = reply.lines().map(|s| s.split_whitespace().nth(3).unwrap()).collect::<Vec<_>>();
    assert_eq!(ids, [fix.as_str(), fail.as_str(), example.as_str()]);
    let log = read(&repo, &["log"]);
    assert!(!log.contains("extension at") && log.contains("itl replay"));
    assert!(read(&repo, &["replay"]).contains("extension at"));
    assert_eq!(log.matches(&a).count(), 1);
    assert_eq!(log.matches(&b).count(), 1);
    let linked_at = read(&repo, &["impact", "--head"]);
    let page: serde_json::Value = serde_json::from_str(&read(&repo,
        &["events", "changes", "--after", head.trim(), "--groups", "1"])).unwrap();
    assert_eq!(page["through"], linked_at.trim());
    assert_ne!(linked_at, head);
    let retry = read(&repo, &["link", "--invocation", &example, "--invocation", &fail, "--invocation", &fix]);
    for (old, new) in reply.lines().rev().zip(retry.lines()) {
        assert_eq!(new, format!("existing {old}"));
    }
    assert_eq!(retry.lines().count(), 3);
    assert_eq!(read(&repo, &["impact", "--head"]), linked_at);
    let evidence: serde_json::Value = serde_json::from_str(&read(&repo, &["why", "--json"])).unwrap();
    let calls = evidence["invocations"].as_array().unwrap();
    assert_eq!(evidence["assertions"].as_array().unwrap().len(), 3);
    assert_eq!(evidence["commit"], first);
    assert_eq!(evidence["head"], linked_at.trim());
    assert_eq!(calls.len(), 3);
    assert_eq!(calls[0]["id"], example);
    assert_eq!(calls[1]["outcome"]["Exit"], 1);
    assert_eq!(calls[2]["id"], fix);
    assert_eq!(calls[2]["files"], serde_json::json!([example, example]));
    assert_eq!(calls[2]["label"], "check rounding");
    assert!(evidence["assertions"].as_array().unwrap().iter().all(|a|
        a["source"] == "Operator" && a["scope"] == "invocation" && a["withdrawn_by"].is_null()));
    let why = read(&repo, &["why"]);
    assert!(why.contains("declared matching file") && why.contains(&a) && why.contains(&b));
    assert!(why.contains("check rounding") && !why.contains(&c));
    assert!(why.contains(r#"selected instructions "rules.md""#));
    assert!(why.contains(r#"observed output "rule""#));
    assert!(why.contains(&format!(r#"matching file "copied example" from {example}"#)));
    assert!(why.contains(&format!(r#"matching file "expected" from {example}"#)));
    assert!(why.find("write expected").unwrap() < why.find("check before").unwrap());
    assert!(why.find("check before").unwrap() < why.find("check rounding").unwrap());
    let (_, later) = run(&["run", "--session", &b, "--label", "notes", "--file-names", "--uses", &fix, "--input", picked.trim(), "rule", "--output", "rule",
                           "--", "sh", "-c", "echo done > notes"], 0);
    let second = save("notes");
    read(&repo, &["link", "--invocation", &later]);
    assert!(read(&repo, &["why", &second]).contains(&format!(r#"matching file "rule" from pick {}  selected {fix}  → itl show {b}"#, picked.trim())));
    assert_eq!(read(&repo, &["why", &first]), why);
    let show = read(&repo, &["show"]);
    assert!(show.contains(&first) && show.contains(&second) && show.contains("notes"));
    assert!(show.contains(&format!("context declared by {later}")));
    let step = read(&repo, &["show", &fix]);
    assert!(step.contains(&first) && !step.contains(&second) && !step.contains(&later));
    assert!(!step.contains(picked.trim()));
    let link = read(&repo, &["link", "--invocation", &fix, &first]);
    read(&repo, &["withdraw", link.split_whitespace().nth(2).unwrap()]);
    assert!(!read(&repo, &["why", &first]).contains("check rounding"));
    let edited: serde_json::Value = serde_json::from_str(&read(&repo, &["why", &first, "--json"])).unwrap();
    assert!(edited["invocations"].as_array().unwrap().iter().all(|s| s["session"] != b));
    let dropped = edited["assertions"].as_array().unwrap().iter().find(|a| a["invocation"] == fix).unwrap();
    assert!(dropped["withdrawn_by"].is_string());
    assert_eq!(dropped["id"], link.split_whitespace().nth(2).unwrap());
    let corrected = read(&repo, &["why", &first, "--file", "rule"]);
    assert!(corrected.contains("No new matches") && !corrected.contains(&later));
    let corrected = read(&repo, &["why", &first, "--changed"]);
    assert!(corrected.contains("No new matches") && !corrected.contains(&later));
    read(&repo, &["python", "--events", "."]);
    let (owner, start) = (&a, &example);
    let note = r#"
from itl_events import Events, event
import sys
owner, start = sys.argv[1:]
h, _ = Events.launched()
h.append([event("docs", "opened", "Opened", {}, inputs=[start]),
          event("docs", "thread", "Discussed", {}, inputs=[owner,owner])])
assert [r["kind"] for r in h.read(focus=owner)] == ["Discussed"]
assert [r["kind"] for r in h.read(focus=start)] == ["Opened"]
"#;
    let before = read(&repo, &["why", &first]);
    good(itl(&repo, &["run", "--events", "--", "python3", "-c", note, owner, start]).output().unwrap());
    assert_eq!(read(&repo, &["why", &first]), before);
    let copy = tmp.path().join("discussion");
    fs::DirBuilder::new().mode(0o700).create(&copy).unwrap();
    let path = read(&repo, &["snapshot", copy.to_str().unwrap()]);
    for suffix in [vec![], vec!["--offline", path.trim()]] {
        let show = good(itl(&repo, &["show", owner]).args(&suffix).output().unwrap());
        assert!(show.contains(&format!("references to the session 1  → itl events --from {owner}")));
        assert!(show.contains(&format!("application references 1  → itl events --from {start}")));
        assert!(show.contains(r#""Discussed"  → itl events inspect "#));
        assert!(show.contains(r#""Opened"  → itl events inspect "#));
        let step = good(itl(&repo, &["show", start]).args(&suffix).output().unwrap());
        assert!(step.contains("Opened") && !step.contains("Discussed") && !step.contains(&fail));
        let back = good(itl(&repo, &["events", "--from", owner]).args(&suffix).output().unwrap());
        assert!(back.contains(&format!("session {owner}  → itl show {owner}")));
    }
    // Names are opt-in and accompany only available fingerprints. A missing
    // name must not shift the association of any subsequent file.
    fs::write(repo.join("unselected-name"), "2\n").unwrap();
    run(&["run", "--instructions", "unselected-name", "--input", &fix, "unselected-name",
          "--output", "unselected-name", "--", "true"], 0);
    run(&["run", "--file-names", "--output", "failed-output", "--", "false"], 1);
    good(itl(&repo, &["run", "--file-names", "--input", &fix, "missing-input", "--input", &fix, "rule",
                       "--", "true"]).output().unwrap());
    let gap = read(&repo, &["show"]);
    assert!(gap.contains("capture gap") && gap.contains(r#"matching file "rule""#));
    let dest = tmp.path().join("today's snapshot");
    fs::DirBuilder::new().mode(0o700).create(&dest).unwrap();
    let copy = read(&repo, &["snapshot", dest.to_str().unwrap()]);
    let outside = tmp.path();
    let after_withdrawal = read(&repo, &["show", &b]);
    assert!(after_withdrawal.contains(r#"selected instructions "rules.md""#));
    for (_, (_, bytes)) in snapshot(Path::new(copy.trim())) {
        for private in ["private-dir", "private instruction bytes", "unselected-name", "failed-output", "missing-input"] {
            assert!(!bytes.windows(private.len()).any(|w| w == private.as_bytes()), "{private}");
        }
    }
    // The first commit is still the base of the later invocation.
    assert!(!after_withdrawal.contains(&format!("itl why {first}")));
    assert!(after_withdrawal.contains(&format!("itl why {second}")));
    let live_sessions = read(&repo, &["sessions"]);
    let live_why = read(&repo, &["why", &first]);
    run(&["run", "--session", &b, "--label", "after snapshot", "--", "true"], 0);
    let suffix = format!(" --offline '{}'", copy.trim().replace('\'', "'\\''"));
    for (cmd, live) in [(vec!["show", &b], &after_withdrawal), (vec!["sessions"], &live_sessions),
                        (vec!["why", &first], &live_why)] {
        let frozen = good(itl(outside, &cmd).args(["--offline", copy.trim()]).env("PATH", "").output().unwrap());
        assert!(!frozen.contains("itl link") && !frozen.contains("itl withdraw"));
        assert!(frozen.lines().filter(|l| l.contains("itl ")).all(|l| l.contains(&suffix)));
        assert_eq!(frozen.replace(&suffix, "").lines().collect::<Vec<_>>(),
                   live.lines().filter(|l| !l.contains("itl link") && !l.contains("itl withdraw")).collect::<Vec<_>>());
    }
    assert!(!itl(outside, &["why", "HEAD", "--offline", copy.trim()]).output().unwrap().status.success());
    // A single snapshot contains the link, later activity and a correction.
    // Pin every hop to the stage where both sessions still contributed.
    for options in [vec![], vec!["--offline", copy.trim()]] {
        let at = |args: &[&str], pin: &str| good(itl(&repo, args).args(&options).args(["--at", pin]).output().unwrap());
        let earlier = at(&["show", "1"], linked_at.trim());
        assert!(earlier.contains(&b) && earlier.contains(&first) && !earlier.contains(&later));
        assert!(!earlier.contains("itl link") && !earlier.contains("itl withdraw"));
        assert!(at(&["sessions"], linked_at.trim()).contains("itl show 3 --at"));
        let original: serde_json::Value = serde_json::from_str(&at(&["why", &first, "--json"], linked_at.trim())).unwrap();
        assert_eq!(original, evidence);
        let linked = at(&["why", &first], linked_at.trim());
        assert!(linked.contains(&fix) && !linked.contains(&later) && !linked.contains("withdrawn"));
        assert!(linked.contains(&format!("itl show {fix} --at {}", linked_at.trim())));
        let step = at(&["show", &fix], linked_at.trim());
        assert!(step.contains(&format!("full session → itl show {b} --at {}", linked_at.trim())));
        assert!(step.contains(&format!("itl show {example} --at {}", linked_at.trim())));
        assert!(step.contains(&first) && !step.contains(&later));
        assert!(!itl(&repo, &["show", &later, "--at", linked_at.trim()]).args(&options).output().unwrap().status.success());
        assert!(!at(&["why", &first], head.trim()).contains(&fix));
        assert!(!at(&["show", &a], linked_at.trim()).contains("Discussed"));
    }
    for args in [vec!["show", "--at", &first], vec!["sessions", "--at", head.trim(), "--at", head.trim()],
                 vec!["why", "HEAD", "--at", head.trim()], vec!["why", &first, "--at", head.trim(), "--file", "rule"]] {
        let rejected = itl(&repo, &args).output().unwrap();
        assert!(!rejected.status.success() && rejected.stdout.is_empty());
    }
    // Simulate a rewritten branch whose old tip has since been pruned.
    let linked = read(&repo, &["why", &second]);
    git(&repo, &["update-ref", "HEAD", &first, &second]);
    let object = repo.join(".git/objects").join(&second[..2]).join(&second[2..]);
    fs::rename(object, tmp.path().join("old tip")).unwrap();
    let recorded = itl(&repo, &["why", &second]).output().unwrap();
    assert!(String::from_utf8_lossy(&recorded.stderr).contains("showing recorded history"));
    assert_eq!(good(recorded), linked);
    let pruned: serde_json::Value = serde_json::from_str(&read(&repo, &["why", &second, "--json"])).unwrap();
    assert_eq!(pruned["invocations"][0]["id"], later);
    assert_eq!(read(&repo, &["events", "reactions", "--commit", &second, "--json"]).trim(), "[]");
    assert_eq!(read(&repo, &["why", "HEAD"]), live_why);
    assert!(!itl(&repo, &["why", &second, "--file", "notes"]).output().unwrap().status.success());
    assert!(!itl(&repo, &["why", &"f".repeat(second.len())]).output().unwrap().status.success());
    let data = fs::read_dir(copy.trim()).unwrap().flatten().find(|f| f.file_name().to_string_lossy().starts_with("data-")).unwrap();
    fs::write(Path::new(read(&repo, &["path"]).trim()).join(data.file_name()), "changed").unwrap();
    assert!(!itl(&repo, &["show"]).output().unwrap().status.success());
}

#[test]
fn optional_events_choose_one_launch_before_dispatch() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let outside = tmp.path();
    let id = read(&repo, &["id"]);
    let flag = "--events-if-available";
    for flags in [
        vec!["--events"], vec!["--tools", "claude"], vec![flag, "--once", id.trim()],
        vec![flag, "--context-from", id.trim()], vec!["--events", flag], vec![flag, flag],
    ] {
        let out = itl(outside, &["run"]).args(flags).args(["--", "touch", "calls"]).output().unwrap();
        assert_eq!(out.status.code(), Some(2));
    }
    assert!(!outside.join("calls").exists());
    let run = |root| itl(root, &["run", flag, "--tools", "codex", "--", "sh", "-c", r#"
        echo called >> calls
        if test -n "$ITL_EVENT_INVOCATION"; then
            test -x "$ITL_EVENT_CLI" || exit 91
            test "${#ITL_EVENT_SESSION}" = 32 || exit 93
            echo "$ITL_EVENT_INVOCATION" > step
        else
            env | grep -q '^ITL_EVENT_' && exit 92
        fi
        echo '{"type":"turn.started"}'
        echo '{"type":"turn.completed"}'
        exit 2
    "#]).env("ITL_EVENT_CLI", "/missing").env("ITL_EVENT_LEG", "other")
        .env("ITL_EVENT_INPUT", "other").env("ITL_EVENT_INVOCATION", "other").output().unwrap();
    let gap = run(outside);
    assert_eq!(gap.status.code(), Some(2));
    assert!(String::from_utf8_lossy(&gap.stderr).contains("continuing without recording"));
    assert_eq!(gap.stdout, b"{\"type\":\"turn.started\"}\n{\"type\":\"turn.completed\"}\n");
    assert_eq!(fs::read(outside.join("calls")).unwrap(), b"called\n");
    assert!(!outside.join("step").exists());
    let recorded = run(&repo);
    assert_eq!(recorded.status.code(), Some(2));
    assert_eq!(recorded.stdout, gap.stdout);
    assert_eq!(fs::read(repo.join("calls")).unwrap(), b"called\n");
    let step = fs::read_to_string(repo.join("step")).unwrap();
    let detail = read(&repo, &["show", step.trim()]);
    assert!(detail.contains("Exit(2)") && detail.contains("observed stdout"), "{detail}");
}

#[test]
fn launched_writes_require_the_original_start_even_when_an_id_repeats() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let other = repo.with_file_name("sibling");
    git(&repo, &["worktree", "add", "--quiet", "--detach", other.to_str().unwrap(), "HEAD"]);
    let id = read(&repo, &["id"]);
    read(&other, &["run", "--once", id.trim(), "--", "true"]);
    let before = read(&other, &["impact", "--head"]);
    read(&repo, &["python", "--events", "."]);
    let script = r#"
import os, sys
from itl_events import Events, LaunchUnavailable, event
h, step = Events.launched()
foreign, same = Events.launched(sys.argv[1])
assert step == same and h.changes()["head"] == os.environ["ITL_EVENT_START"]
calls = []
foreign.subscribe("app", "Check", "refresh", lambda *_: calls.append(True) or {})
row = event("app", "check", "Check", {}, inputs=[step])
for write in (foreign.append, foreign.append_batches, foreign.emit_many):
    try: write([row])
    except LaunchUnavailable: pass
    else: raise AssertionError("accepted a different start")
assert not calls
assert h.append([row])
# A later head includes the start, but is not its own group.
os.environ["ITL_EVENT_START"] = h.changes()["head"]
try: Events.launched()[0].append([row])
except LaunchUnavailable: pass
else: raise AssertionError("accepted a later group")
assert not h.append([row])
h.subscribe("app", "Next", "refresh", lambda *_: {"count":1})
trigger = h.emit(event("app", "next", "Next", {}, inputs=[step]))
assert h.reaction(trigger, "refresh")["outcome"]["data"] == {"count":1}
"#;
    read(&repo, &["run", "--events", "--once", id.trim(), "--", "python3", "-c", script, other.to_str().unwrap()]);
    assert_eq!(read(&other, &["impact", "--head"]), before);
    assert_eq!(read(&other, &["events", "--json"]).trim(), "[]");
}

#[test]
fn application_import_has_no_dispatch_authority() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    read(&repo, &["python", "--events", "."]);
    fs::write(repo.join("word_count.py"), include_str!("../../python/word_count.py")).unwrap();
    let empty = read(&repo, &["events", "changes"]);
    assert_eq!(empty, read(&repo, &["events", "changes", "--stream"]));
    assert_eq!(serde_json::from_str::<serde_json::Value>(&empty).unwrap(),
               serde_json::json!({"events": [], "head": null, "through": null}));
    let child = r#"
from itl_events import Events, event
h, start = Events.launched()
h.append([event("docs","start","Opened",{},inputs=[start])])
print(start)
"#;
    let output = itl(&repo, &["run", "--events", "--label", "open guide", "--", "python3", "-c", child])
        .env("ITL_EVENT_INVOCATION", "inherited").env("ITL_EVENT_CLI", "unset").output().unwrap();
    let owner = session(&output);
    let start = good(output);
    assert!(read(&repo, &["show"]).contains(&format!("itl events --from {}", start.trim())));
    assert!(read(&repo, &["events", "--from", start.trim()]).contains(
        &format!("session {owner}  → itl show {}", start.trim())));
    assert!(!itl(tmp.path(), &["run","--events","--","touch","launched"]).output().unwrap().status.success());
    assert!(!tmp.path().join("launched").exists());
    let copy = tmp.path().join("guide's copy");
    fs::DirBuilder::new().mode(0o700).create(&copy).unwrap();
    let script = r#"
from itl_events import Events, OccurrenceConflict, event, identity
import sys, subprocess, json
h = Events(executable=sys.argv[1])
calls = []
def count(e, token):
    calls.append(token)
    return {"words":2}
h.subscribe("docs", "Edition", "count", count)
opened, = h.read()
start, = opened["inputs"]
a = event("docs", "1", "Edition", {}, inputs=[opened["id"]])
b = event("docs", "2", "Edition", {"value":"\u009b31m", "separator":"\u2028"}, inputs=[identity("docs","1")], occurred="local\nclock")
assert h.append([a,a]) == [identity("docs","1")]
assert h.emit(a) == identity("docs","1") and not calls
assert h.emit(b) == h.emit(b)
assert len(calls) == 1
rows = h.read()
assert len(rows) == 5 and rows[-1]["inputs"] == calls and rows[-1]["data"]["words"] == 2
assert h.append([a,b]) == []
fresh = event("docs","4","Edition",{})
for original, extra in [(a,[fresh]), (fresh,[fresh])]:
    bad = [*extra,dict(original,data={"changed":True})]
    ident = identity("docs",original["key"])
    refused = subprocess.run([sys.argv[1],"events","append"],input=json.dumps(bad),capture_output=True,text=True)
    assert refused.returncode == 5 and not refused.stdout and refused.stderr.strip().endswith(ident)
    try: h.emit_many(bad)
    except OccurrenceConflict as error:
        assert error.ident == ident
        assert h.lookup([error.ident]) == ({ident: rows[1]} if original is a else {})
    else: raise AssertionError()
try: h.append([fresh,dict(b,key="3",inputs=["9"*32])])
except ValueError as error: assert not isinstance(error, OccurrenceConflict)
else: raise AssertionError()
assert rows == h.read() and len(calls) == 1
# Stable identities do not depend on pack size, order or a retry's boundary.
from pathlib import Path
store = Path(subprocess.check_output([sys.argv[1],"path"], text=True).strip())
before = set(store.glob("data-*"))
batch = [event("docs", "x"*700 + str(i), "Edition", {"i": i}) for i in range(10, 110)]
assert len(h.append(batch)) == len(batch)
packed, = set(store.glob("data-*")) - before
assert not h.append(reversed(batch[3:30]))
assert len(h.append([batch[0], event("docs","110","Edition",{})])) == 1
rows = h.read()
assert [r["data"]["i"] for r in rows[5:-1]] == list(range(10,110))
# An accepted event still fits when the reader unwraps the pack and entry.
value = [-(1 << 63), (1 << 63) - 1]
for _ in range(123):
    value = [value]
deep = event("docs", "deep", "Edition", {"value": value})
assert h.append([deep]) and not h.append([deep])
rows = h.read()
assert rows[-1]["data"] == deep["data"]
for wide in [-(1 << 63) - 1, 1 << 63, 1 << 64, (1 << 64) + 1]:
    try: h.emit(event("docs", "wide", "Edition", {"nested":[wide]}))
    except ValueError: pass
    else: raise AssertionError()
    # A direct caller can bypass the Python client. Reject the whole group
    # before two adjacent integer keys in the payload can round to one float.
    raw = [event("docs", "ok", "Edition", {}), event("docs", "wide", "Edition", {"nested":[wide]})]
    proc = subprocess.run([sys.argv[1], "events", "append"], input=json.dumps(raw), capture_output=True, text=True)
    assert proc.returncode and "signed 64-bit" in proc.stderr
assert rows == h.read() and len(calls) == 1
# No serialization step can collapse two fields to one before an import or dispatch.
raw = [event("docs","ok","Edition",{}), event("docs","bad","Edition",{"array":["marker"]})]
for write in (h.append, h.emit_many):
    try: write([raw[0],dict(raw[1],data={"array":[{1:"one","1":"other"}]})])
    except TypeError: pass
    else: raise AssertionError()
wire = json.dumps(raw).replace('"marker"',r'{"name":1,"\u006eame":2}')
proc = subprocess.run([sys.argv[1],"events","append"],input=wire,capture_output=True,text=True)
assert proc.returncode == 3 and "duplicate event data key" in proc.stderr
assert rows == h.read() and len(calls) == 1
numbers = event("docs", "numbers", "Edition", {"values": ['"\\18446744073709551617', 1.25e25, 0.003,
    {"$serde_json::private::RawValue":"42"}, {"name":1}, {"name":2}, None, False]})
assert h.append([numbers]) and not h.append([numbers])
rows = h.read()
assert rows[-1]["data"] == numbers["data"]
# Neither a shared prerequisite nor a multi-input result makes a sibling causal.
branch, = h.append([event("docs","other","Sibling",{}, inputs=[rows[1]["id"]])])
join, = h.append([event("docs","join","Indexed",{}, inputs=[branch, rows[4]["id"]])])
rows = h.read()
focused = rows[:5] + rows[-1:]
assert h.read(focus=rows[2]["id"]) == focused
assert h.read(focus=start) == rows[:5] + rows[-2:]
assert h.read(focus=join) == rows[:5] + rows[-2:]
assert h.read(focus=rows[63]["id"]) == [rows[63]]
assert h.read(focus=branch) == rows[:2] + rows[-2:]
try: h.read(focus="f"*32)
except ValueError: pass
else: raise AssertionError()
path = subprocess.check_output([sys.argv[1],"snapshot",sys.argv[2]], text=True).strip()
assert rows == Events(executable=sys.argv[1]).read(offline=path) and len(calls) == 1
assert h.read(focus=rows[2]["id"],offline=path) == focused
assert (Path(path)/packed.name).read_bytes() == packed.read_bytes()
# Follow printed commands from the snapshot, without Git or the checkout.
import fcntl, os, shlex, json
def follow(*args):
    report = subprocess.check_output([sys.argv[1],*args], cwd=sys.argv[2], env={"PATH":""}, text=True)
    line = next(line for line in report.splitlines() if "→ itl " in line)
    cmd = shlex.split(line.split("→ ",1)[1])
    assert cmd[0] == "itl" and cmd[-2:] == ["--offline",path], cmd
    return cmd[1:]
opened = follow("show","--offline",path)
assert opened[:3] == ["events","--from",start]
back = follow(*opened)
assert back[:2] == ["show",start] and follow(*back) == opened
assert follow("replay",path) == back
# Open only the selected result. Follow its exact inputs from a saved
# snapshot while keeping unrelated payloads out of the display.
def inspect(row, *args):
    return subprocess.check_output([sys.argv[1],"events","inspect",row["id"],*args], text=True)
assert h.inspect(rows[63]["id"]) == rows[63]
assert h.inspect(rows[63]["id"],offline=path) == rows[63]
# One set lookup, independent of input order, duplicates or absent IDs.
wanted = [rows[i] for i in (1, 3, 4, 6, 63, 100, -1)]
ids = [r["id"] for r in wanted]
assert list(h.lookup([*reversed(ids), ids[1], "f"*32], offline=path).values()) == wanted
assert h.lookup([]) == {}
assert h.reaction(rows[2]["id"], "count", offline=path) == {"request":rows[3], "outcome":rows[4]}
assert h.reaction(rows[1]["id"], "count") is None
def reactions(*args):
    return json.loads(subprocess.check_output([sys.argv[1],"events","reactions","--json",*args],text=True))
summary = dict(trigger=rows[2]["id"],kind="Edition",handler="count",request=rows[3]["id"],
               status="Completed",outcome=rows[4]["id"])
assert reactions() == reactions("--from",start,"--offline",path) == [summary]
assert reactions("--from",rows[2]["id"]) == [summary]
assert reactions("--from",branch) == reactions("--from",join) == []
assert follow("events","reactions","--offline",path) == ["events","inspect",rows[4]["id"],"--offline",path]
assert subprocess.run([sys.argv[1],"events","reactions","--from","f"*32],capture_output=True).returncode != 0
preview = subprocess.check_output([sys.argv[1],"show","--offline",path],text=True)
assert 'reaction "count" on "Edition"  completed  → itl events inspect '+summary["outcome"] in preview
assert "words" not in preview
for check in [lambda: h.lookup(["oops"]), lambda: h.lookup([start,ids[0]]),
              lambda: h.lookup([ids[0]]*4097), lambda: h.reaction("f"*32,"count")]:
    try: check()
    except ValueError: pass
    else: raise AssertionError()
assert json.loads(inspect(rows[4],"--offline",path,"--json")) == rows[4]
result = inspect(rows[4])
assert 'data {"words":2}' in result and join not in result
edition = inspect(rows[2])
assert r'occurred "local\nclock" (source)' in edition and " UTC" in edition
assert r'\u009b31m' in edition and "\u009b" not in edition and h.inspect(rows[2]["id"]) == rows[2]
assert "Open one event with itl events inspect ID" in subprocess.check_output(
    [sys.argv[1],"events","--from",rows[4]["id"]], text=True)
joined = inspect(rows[-1])
assert joined.index(branch) < joined.index(rows[4]["id"]) and "words" not in joined
assert follow("events","inspect",rows[0]["id"],"--offline",path) == back
request = follow("events","inspect",rows[4]["id"],"--offline",path)
assert request == ["events","inspect",rows[3]["id"],"--offline",path]
assert follow(*request) == ["events","inspect",rows[2]["id"],"--offline",path]
for invalid in [[start], ["f"*32], [join,"--from",start]]:
    result = subprocess.run([sys.argv[1],"events","inspect",*invalid], capture_output=True)
    assert result.returncode and not result.stdout
assert h.read() == rows and len(calls) == 1
# A stopped reader cannot block the recorder, even with an undrained pipe.
fd = os.open(store, os.O_DIRECTORY)
streaming = ["events","changes","--stream","--groups","1"]
try:
    for args in [["events","--json"],["events"],["replay"],streaming]:
        reader,writer = os.pipe()
        size = fcntl.fcntl(writer, fcntl.F_SETPIPE_SZ, 4096)
        with os.fdopen(reader,"rb") as stream, subprocess.Popen([sys.argv[1],*args],stdout=writer) as proc:
            os.close(writer)
            first = os.read(reader, 1)
            try:
                assert first and proc.poll() is None
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                fcntl.flock(fd,fcntl.LOCK_UN)
            finally:
                data = first + stream.read()
            assert len(data) > size and proc.wait() == 0
            if "--json" in args: assert json.loads(data) == rows
            if args == streaming:
                expected = [json.loads(line) for line in data.splitlines()]
                assert [row for page in expected for row in page["events"]] == rows
finally:
    os.close(fd)
# A pipeline consumer can stop before the producer writes its first line.
reader, writer = os.pipe()
os.close(reader)
try:
    for cmd in [["events"], ["events","--json"], ["show"], ["why"], ["replay"], streaming]:
        result = subprocess.run([sys.argv[1], *cmd], stdout=writer, stderr=subprocess.PIPE)
        assert result.returncode == 0 and not result.stderr, result
finally:
    os.close(writer)
# Pages never split a source batch. Empty standard-only groups still
# advance the cursor. An append during iteration waits for the next read.
pages = h.pages(groups=1)
first = next(pages)
assert first["events"] == [] and first["head"] != first["through"]
after = first["head"]
assert after == subprocess.check_output([sys.argv[1],"impact","--head"],text=True).strip()
tail = event("docs", "tail", "Later", {}, inputs=[join])
assert h.append([tail])
from unittest.mock import patch
with patch("subprocess.Popen", side_effect=AssertionError("second journal read")):
    rest = list(pages)
assert [first, *rest] == expected
assert [r for page in rest for r in page["events"]] == rows
assert rest[-1]["head"] == rest[-1]["through"] == after
assert all(page["head"] == after for page in rest)
# Filters select a union, leaving offsets, input IDs and even the
# boundaries of pages without a match intact.
for copy in [None, path]:
    pinned = dict(offline=copy, at=after)
    # Keep following both directions through hidden inputs and outcomes,
    # even if the selected row itself is hidden. Never include a sibling.
    kinds = ("Opened", "Sibling", "Indexed")
    options = dict(sources=("docs", "docs"), source_prefixes="doc", kinds=kinds)
    assert h.read(**pinned, **options) == [rows[0], *rows[-2:]]
    for focus in (rows[2]["id"], rows[3]["id"], rows[4]["id"]):
        assert h.read(focus=focus, **pinned, **options) == [rows[0], rows[-1]]
    assert h.read(focus=join, kinds="Completed", **pinned) == [rows[4]]
    assert h.read(focus=start, sources="docs", kinds="Completed", **pinned) == []
    assert h.read(focus=start, source_prefixes="reaction/", kinds="Completed", **pinned) == [rows[4]]
    assert h.changes(**pinned, **options)["events"] == [rows[0], *rows[-2:]]
    assert list(h.pages(groups=1, **options, **pinned)) == [
        dict(p, events=[r for r in p["events"] if r["kind"] in kinds]) for p in expected]
    flags = ["--offline",path] if copy else []
    text = subprocess.check_output([sys.argv[1],"events","--kind","Opened","--from",rows[3]["id"],
        "--kind","Indexed","--source","docs","--at",after,*flags], text=True)
    assert "Opened" in text and "Indexed" in text and "Requested" not in text and "Edition" not in text
    assert h.read(focus=join, sources="--offline", kinds="--at", **pinned) == []
    filtered = list(h.pages(groups=1, source_prefixes=("reaction/", "reaction/c"), **pinned))
    assert filtered == [dict(p,events=[r for r in p["events"] if r["source"]=="reaction/count"])
                        for p in expected]
    assert [r for p in filtered for r in p["events"]] == rows[3:5]
    assert not h.changes(sources="reaction/", **pinned)["events"]
    assert h.changes(sources=("docs", "docs"), source_prefixes="reaction/", **pinned) == dict(
        head=after, through=after, events=[r for r in rows if r["source"] in ("docs","reaction/count")])
    assert list(h.pages(first["through"],groups=1,sources="docs",**pinned)) == [
        dict(p,events=[r for r in p["events"] if r["source"]=="docs"]) for p in rest]
for bad in ["", "   ", "name\n", "ø"*513]:
    result = subprocess.run([sys.argv[1],"events","changes","--source",bad], capture_output=True)
    assert result.returncode and not result.stdout
# Cross from a turn to a reaction and back without seeing later results.
assert h.read(at=first["through"]) == []
assert h.read(focus=start,at=first["through"]) == []
assert h.read(at=after) == rows
assert h.read(focus=rows[2]["id"],at=after) == focused
cut = next(page["through"] for page in rest if page["events"] == [rows[3]])
for copy in [None,path]:
    earlier = dict(at=cut,offline=copy)
    assert h.read(**earlier) == rows[:4]
    assert h.inspect(rows[3]["id"],**earlier) == rows[3]
    assert h.lookup([rows[4]["id"]],**earlier) == {}
    assert h.reaction(rows[2]["id"],"count",**earlier) == {"request":rows[3],"outcome":None}
    for check in [lambda: h.inspect(rows[4]["id"],**earlier), lambda: h.read(focus=join,**earlier),
                  lambda: h.read(at="f"*64,offline=copy)]:
        try: check()
        except ValueError: pass
        else: raise AssertionError()
pinned = follow("events","inspect",rows[0]["id"],"--offline",path,"--at",cut)
assert pinned[-4:] == ["--at",cut,"--offline",path]
assert follow(*follow(*pinned)) == pinned
before = ["--at",cut,"--offline",path]
assert reactions("--from",start,*before) == [dict(summary,status="Unknown",outcome=None)]
assert follow("events","reactions",*before) == ["events","inspect",summary["request"],*before]
preview = subprocess.check_output([sys.argv[1],"show",*before],text=True)
session = preview.split()[1]
assert h.reactions(session=session, at=cut, offline=path) == [dict(summary,status="Unknown",outcome=None)]
assert h.reactions(focus=session, offline=path) == []
assert follow("events","reactions","--session",session,*before) == ["events","inspect",summary["request"],*before]
assert "outcome unknown  → itl events inspect "+summary["request"]+" --at "+cut in preview
assert summary["outcome"] not in preview
assert "completion unknown" in subprocess.check_output(
    [sys.argv[1],"show","--at",first["through"],"--offline",path],text=True)

assert any(page["events"] == rows[5:105] for page in rest)
assert h.changes(after, offline=path) == dict(head=after,through=after,events=[])
assert list(h.pages(after, at=after.encode(), offline=path)) == [h.changes(after, offline=path)]
assert [r for page in h.pages(first["through"],offline=path,groups=3) for r in page["events"]] == rows
# A long-lived reader can reopen a snapshot after losing its checkout.
# Its live operations must never switch to the caller's current repository.
gone = Events(Path(sys.argv[2]) / "removed-checkout", sys.argv[1])
saved = dict(offline=path, at=after)
assert gone.read(focus=start, **saved) == rows[:5] + rows[-2:]
assert gone.inspect(join, **saved) == rows[-1]
assert list(gone.lookup(ids, **saved).values()) == wanted
assert gone.reactions(session=session, **saved) == [summary]
assert gone.reaction(rows[2]["id"], "count", **saved)["outcome"] == rows[4]
assert [e for page in gone.pages(**saved) for e in page["events"]] == rows
for operation in (lambda: gone.read(at=after), lambda: gone.append([tail])):
    try: operation()
    except FileNotFoundError: pass
    else: raise AssertionError("live operation lost its worktree")
delta = h.changes(after)
assert [r["key"] for r in delta["events"]] == ["tail"]
assert delta["head"] == delta["through"] and delta["head"] != after
for kwargs in [dict(sources=[]),dict(sources=["ok",""]),dict(source_prefixes="\n"),dict(kinds=[""]),
               dict(after=join),dict(at="f"*64),dict(after=delta["head"],at=after),
               dict(at=delta["head"],offline=path),dict(groups=0)]:
    for read in (h.changes, lambda **opts: next(h.pages(**opts))):
        try: read(**kwargs)
        except ValueError: pass
        else: raise AssertionError()
assert len(calls) == 1
rows += delta["events"]
# Independent live subscribers get the same committed input even if a
# sibling mutates its copy, changes subscriptions or raises an exception.
seen = []
def respond(row, token):
    assert row["data"] == {}
    seen.append((row["key"],token))
    return {"ok":True}
def publish(row, token):
    h.subscribe("pages", "Saved", "late", respond)
    row["data"]["extra"] = True
    raise LookupError("keep exception messages private")
h.subscribe("pages", "Saved", "publish", publish)
h.subscribe("pages", "Saved", "render", respond)
def page(key):
    return event("pages",key,"Saved",{})
live = [page("first"),page("first"),page("second")]
try: h.emit_many([*live, dict(a, data={"changed": True})])
except ValueError: pass
else: raise AssertionError()
assert h.read() == rows and not seen
try: h.emit_many([a,*live])
except ExceptionGroup as errors:
    assert [type(e) for e in errors.exceptions] == [LookupError,LookupError]
else: raise AssertionError()
assert [k for k,_ in seen] == ["first","second"]
for name, token in seen:
    history = h.read(focus=identity("pages", name))
    assert [r["kind"] for r in history] == ["Saved","Requested","Requested","Failed","Completed"]
    assert history[3]["data"] == {"error":"LookupError"} and history[3]["inputs"] == [history[1]["id"]]
    assert history[4]["inputs"] == [token] and token == history[2]["id"]
    assert h.reaction(history[0]["id"],"publish") == dict(request=history[1],outcome=history[3])
    assert h.reaction(history[0]["id"],"render") == dict(request=history[2],outcome=history[4])
    failed,done = reactions("--from",history[0]["id"])
    assert failed["status"] == "Failed" and failed["outcome"] == history[3]["id"]
    assert done["status"] == "Completed" and done["outcome"] == history[4]["id"]
assert h.emit_many(live) == [] and len(seen) == 2
try: h.emit(page("third"))
except LookupError: pass
else: raise AssertionError()
assert [k for k,_ in seen] == ["first","second","third","third"]
assert h.emit_many([*live,dict(page("new"),version=2)]) == [identity("pages","new")]
assert h.append([page("import")]) and not h.emit_many([page("import")]) and len(seen) == 4
h.subscribe("pages", "Saved", "publish", lambda row, token: None)
try: h.emit(page("invalid"))
except TypeError: pass
else: raise AssertionError()
invalid = h.read(focus=identity("pages","invalid"))
assert invalid[-3]["data"] == {"error":"TypeError"} and len(seen) == 6
# Definite payload refusals are isolated. Unknown journal errors still stop dispatch.
from itl_events import InvalidPayload
for name,result,reason in [("big",{"text":"x"*1048576},InvalidPayload),("key",{"list":[{1:0}]},TypeError)]:
    h.subscribe("pages","Saved","publish",lambda row,token: result)
    try: h.emit(page(name))
    except reason: pass
    else: raise AssertionError()
    tail = h.read(focus=identity("pages",name))[-3:]
    assert [r["kind"] for r in tail] == ["Failed","Completed","Completed"]
    assert tail[0]["data"] == {"error":reason.__name__}
def conflict(row, token):
    h.append([event("reaction/publish",token,"Completed",{},inputs=[token])])
    return {"changed":True}
h.subscribe("pages","Saved","publish",conflict)
try: h.emit(page("conflict"))
except OccurrenceConflict as error: assert h.inspect(error.ident)["kind"] == "Completed"
else: raise AssertionError()
assert [r["kind"] for r in h.read(focus=identity("pages","conflict"))] == ["Saved","Requested","Requested","Requested","Completed"]
incomplete = h.reaction(identity("pages","conflict"),"render")
assert incomplete["request"]["kind"] == "Requested" and incomplete["outcome"] is None
assert h.reaction(identity("pages","import"),"render") is None
assert len(seen) == 10
assert h.read(offline=path) == rows[:-1]
# The example identifies the exact file edition and the selected
# reaction. Another consumer can cite the same request.
from word_count import refresh, outcome
document = Path("guide")
document.write_bytes(b"one two\r\n")
crlf = refresh(document, h)
assert refresh(document, h) == crlf
document.write_bytes(b"one two\n")
lf = refresh(document, h)
assert lf != crlf
request = identity("reaction/word-count",lf)
h.append([event("index","copy","Indexed",{},inputs=[request])])
for edition in (lf,crlf):
    result = outcome(h,edition)
    assert result["kind"] == "Completed" and result["data"]["words"] == 2
    assert result["data"]["edition"] == next(r["key"] for r in h.read(focus=edition) if r["id"] == edition)
assert sum(1 for r in h.read() if r["source"] == "reaction/word-count" and r["kind"] == "Completed") == 2
# Occupying the expected IDs does not establish the declared chain.
for label in ["wrong request", "wrong handler", "wrong result", "wrong links"]:
    trigger, = h.append([event("docs",label,"Edition",{})])
    name = "reaction/word-count"
    req, = h.append([event(name,trigger,"Unrelated" if label=="wrong request" else "Requested",
                           {"handler":"other" if label=="wrong handler" else "word-count"}, inputs=[trigger])])
    h.append([event(name,req,"Completed",{"words":4242}, version=2 if label=="wrong result" else 1,
                    inputs=[req,trigger] if label=="wrong links" else [req])])
    try: outcome(h,trigger)
    except ValueError: pass
    else: raise AssertionError(label)
    found = reactions("--from",trigger)
    if label in ("wrong request", "wrong handler"): assert not found
    else: assert len(found) == 1 and found[0]["status"] == "Invalid" and found[0]["outcome"] is None
assert reactions("--from",start) == [summary]
packed.write_bytes(b"[]")
assert h.read(at=cut) == rows[:4]
assert h.reaction(rows[2]["id"],"count")["outcome"] == rows[4]
assert outcome(h,lf)["data"]["words"] == 2
rejected = subprocess.run([sys.argv[1],"events","lookup"],input=json.dumps(ids),capture_output=True,text=True)
assert rejected.returncode and not rejected.stdout
# A verified journal interval needs only the payloads in that interval.
assert h.changes(after,at=delta["head"]) == delta
assert list(h.pages(after,at=delta["head"])) == [delta]
prefix = []
try: prefix.extend(h.pages(groups=1,at=after))
except ValueError as error: assert "does not match journal" in str(error)
else: raise AssertionError()
assert [r for p in prefix for r in p["events"]] == rows[:5]
assert prefix == expected[:len(prefix)] and prefix[-1]["through"] != after
# A skipped source is still checked before advancing through its group.
skipped = []
try: skipped.extend(h.pages(groups=1, sources="absent", at=after))
except ValueError as error: assert "does not match journal" in str(error)
else: raise AssertionError()
assert skipped == [dict(p,events=[]) for p in prefix]
try: h.changes(at=after)
except ValueError: pass
else: raise AssertionError()
assert json.loads(inspect(rows[4],"--json")) == rows[4]
for cmd in [["replay"], ["events","--from",join], ["events","inspect",rows[63]["id"]],
            ["events","--kind","Completed","--from",join], ["events","--source","absent","--json"]]:
    result = subprocess.run([sys.argv[1], *cmd], capture_output=True)
    assert result.returncode != 0 and not result.stdout
for check in [h.read, lambda: h.read(focus=join), lambda: h.append([batch[-1]])]:
    try: check()
    except ValueError: pass
    else: raise AssertionError()
# Unlike a later payload, trailing journal corruption invalidates every read.
with (store / "events").open("ab") as file: file.write(b"x")
try: next(h.pages(groups=1,at=cut))
except ValueError: pass
else: raise AssertionError()
try: h.read(at=cut)
except ValueError: pass
else: raise AssertionError()
"#;
    good(command(&repo, "python3").args(["-c",script,env!("CARGO_BIN_EXE_itl")]).arg(copy).output().unwrap());
}


#[test]
fn declared_codex_turns_keep_only_metadata_and_pair_explicit_tool_calls() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let cli = |args: &[&str]| read(&repo, args);
    let step = cli(&["id"]);
    let step = step.trim();
    let client = tmp.path().join("codex");
    script(&client, "cat; exit 17");
    let send = |args: &[&str], bytes: &[u8]| {
        let mut child = itl(&repo, args).stdin(Stdio::piped()).stdout(Stdio::piped())
            .stderr(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(bytes).unwrap();
        child.wait_with_output().unwrap()
    };
    let turn = r#"{"type":"thread.started","thread_id":"private-thread"}
{"type":"turn.started"}
{"type":"item.started","item":{"id":"private-id","type":"command_execution","command":"private-command"}}
{"type":"item.completed","item":{"type":"agent_message","text":"private-reply"}}
{"type":"error","message":"private-retry"}
{"type":"item.completed","item":{"type":"file_change","status":"completed","changes":[{"path":"private-path"}]}}
{"type":"item.completed","item":{"id":"private-id","type":"command_execution","exit_code":1,"status":"failed","aggregated_output":"private-output"}}
{"type":"item.started","item":{"id":"same","type":"web_search","query":"private-query"}}
{"type":"item.started","item":{"id":"same","type":"web_search"}}
{"type":"item.completed","item":{"id":"same","type":"web_search","exit_code":true,"status":"private-status"}}
{"type":"turn.completed"}
"#;
    let child = send(&["run","--once",step,"--",client.to_str().unwrap(),"exec","--json"], turn.as_bytes());
    assert_eq!(child.status.code(), Some(17));
    let owner = session(&child);
    let args = ["events","import-codex",step];
    assert!(!cli(&["show"]).contains("Codex turn"));
    let absent = cli(&["id"]);
    let missing = itl(&repo, &["run","--once",absent.trim(),"--","./missing"]).output().unwrap();
    assert_eq!(missing.status.code(), Some(127));
    let head = cli(&["impact","--head"]);
    for bad in [format!("{turn}{turn}"), turn.replace("private-command\"", "private-command\",\"command\":true"),
                turn.replace("turn.completed", "turn.started"), turn.replace("private-retry\"", "private-retry")] {
        let refused = send(&args, bad.as_bytes());
        assert!(!refused.status.success());
        assert!(!String::from_utf8_lossy(&refused.stderr).contains("private-"));
    }
    assert!(!send(&["events","import-codex",&owner],&child.stdout).status.success());
    assert!(!send(&["events","import-codex",absent.trim()],&child.stdout).status.success());
    assert_eq!(cli(&["impact","--head"]), head);
    let added = good(send(&args, &child.stdout));
    assert!(added.contains("7 new events") && added.contains(&format!("itl show {step}")));
    let head = cli(&["impact","--head"]);
    assert!(good(send(&args, &child.stdout)).contains("0 new events"));
    assert!(!send(&args, turn.replace("private-reply", "another reply").as_bytes()).status.success());
    assert_eq!(cli(&["impact","--head"]), head);
    let rows: Vec<serde_json::Value> = serde_json::from_str(&cli(&["events","--json","--from",step])).unwrap();
    assert_eq!(rows[0]["data"]["lines"], 11);
    assert_eq!(rows[0]["data"]["sha256"], itl_engine::digest_hex(itl_engine::sha256(turn.as_bytes())));
    assert_eq!(rows[3]["inputs"][1], rows[1]["id"]);
    assert_eq!(rows[3]["data"]["line"], 7);
    assert_eq!(rows[6]["inputs"], serde_json::json!([rows[0]["id"]]));
    assert_eq!(rows[6]["data"], serde_json::json!({"tool":"web_search","line":10}));
    let short = cli(&["show",&owner]);
    assert!(short.contains("Exit(17)") && short.contains("Codex turn (declared import)  completed"));
    assert!(short.contains("command_execution  failed  exit 1") && short.contains("file_change  completed  no recorded start"));
    assert!(short.contains(&format!("itl show {step} --tools")));
    let full = cli(&["show",&owner,"--tools"]);
    assert_eq!(full.matches("web_search  no recorded finish").count(), 2);
    assert!(full.contains("web_search  finished, result not reported  no recorded start"));
    assert!(full.contains(&format!("itl events inspect {}", rows[3]["id"].as_str().unwrap())));
    let summary = cli(&["show",step,"--tool-summary"]);
    assert!(summary.contains("1 unknown status  ·  2 missing finish  ·  2 missing start"), "{summary}");
    assert_eq!(summary.matches("web_search  missing finish").count(), 2);
    assert!(summary.contains("web_search  unknown status  missing start"));
    assert!(summary.contains("wrapper Exit(17)") && !summary.contains("private-"));
    for row in [&rows[3], &rows[4], &rows[5], &rows[6]] {
        assert!(summary.contains(&format!("itl events inspect {} --at {}", row["id"].as_str().unwrap(), head.trim())));
    }

    // A second turn under the same wrapper session has its own edition.
    let next = cli(&["id"]);
    let next = next.trim();
    let partial = b"{\"type\":\"turn.started\"}\n";
    send(&["run","--once",next,"--session",&owner,"--",client.to_str().unwrap()], partial);
    good(send(&["events","import-codex",next], partial));
    let dest = tmp.path().join("export");
    fs::DirBuilder::new().mode(0o700).create(&dest).unwrap();
    let copy = cli(&["snapshot",dest.to_str().unwrap()]);
    for (_, (_, bytes)) in snapshot(Path::new(copy.trim())) {
        assert!(!bytes.windows(8).any(|w| w == b"private-"));
    }
    let offline = good(itl(tmp.path(), &["show",&owner,"--tools","--offline",copy.trim()]).env("PATH","").output().unwrap());
    assert!(offline.contains("Codex turn (declared import)  outcome unknown"));
    assert_eq!(offline.matches("Codex turn").count(), 2);
    assert_eq!(offline.matches("web_search").count(), 3);
    let first = good(itl(tmp.path(), &["show",step,"--tools","--offline",copy.trim()]).env("PATH","").output().unwrap());
    assert!(first.contains(&format!("full session → itl show {owner} --offline")));
    assert_eq!(first.matches("web_search").count(), 3);
    assert_eq!(first.matches("Codex turn").count(), 1);
    assert!(!first.contains(next) && !first.contains("outcome unknown"));
    let second = cli(&["show",next]);
    assert!(second.contains("outcome unknown") && !second.contains(step) && !second.contains("web_search"));
    assert!(offline.lines().filter(|l| l.contains("itl ")).all(|l| l.contains(" --offline '")));
}

#[test]
fn observed_client_turns_keep_tools_results_and_exits_with_their_provider() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    read(&repo, &["python", "--events", "."]);
    let child = r#"
from itl_events import Events, event, identity
h, invocation = Events.launched()
rows = []
def add(client, key, kind, *inputs, **data):
    source = "agent-client/" + client
    rows.append(event(source, key, kind, dict(data, attempt="same"), inputs=inputs))
    return identity(source, key)
def launch(client):
    selection = add(client, "select", "ContextSelected", invocation, invocation=invocation)
    return add(client, "argv", "ContextSupplied", selection)
agy, codex = launch("agy"), launch("codex")
read = add("agy", "read", "ToolStarted", agy, tool="file_read")
add("codex", "wrong", "ToolFinished", agy, read, tool="command_execution", status="completed")
add("agy", "finish", "ToolFinished", agy, read, tool="file_read", status="failed")
add("agy", "orphan", "ToolFinished", agy, tool="command_execution", status="cancelled")
result = add("agy", "result", "ClientAttempt", agy, outcome="error_during_execution", exit=0)
add("codex", "other", "ClientAttempt", agy, outcome="success", exit=9)
late = add("agy", "late", "ThreadBound", agy, thread="too late")
add("agy", "replacement", "ClientAttempt", late, outcome="success", exit=9)
add("agy", "duplicate", "ClientAttempt", agy, outcome="success", exit=9)
add("codex", "ambiguous", "ClientAttempt", codex, agy, outcome="error_cancelled", exit=9)
add("codex", "same/interruption", "TurnObservationInterrupted", codex, stage="unexpected", reason="unconfirmed-identity")
add("codex", "result", "ClientAttempt", codex, outcome="success", exit=0)
selected = add("agy", "again", "ContextSelected", invocation, invocation=invocation)
supplied = add("agy", "again/argv", "ContextSupplied", selected)
add("agy", "again/first", "ToolStarted", supplied, tool="file_read")
stop = add("agy", "same/interruption", "TurnObservationInterrupted", supplied, stage="result", reason="unconfirmed-identity")
add("agy", "again/late", "ClientAttempt", supplied, outcome="success", exit=9)
for client in ("codex", "agy"):
    selected = add(client, "new", "ContextSelected", invocation, invocation=invocation)
    supplied = add(client, "new/argv", "ContextSupplied", selected)
    add(client, "new/binding", "ThreadBound", supplied, thread="private-thread")
h.append(rows)
rows.clear()
head = h.changes()["head"]
for client in ("codex", "agy"):
    parent = "new/binding" if client == "codex" else "new/argv"
    add(client, "new/result", "ClientAttempt", identity("agent-client/" + client, parent), outcome="success")
h.append(rows)
print(result, stop, head)
"#;
    let ids = read(&repo, &["run", "--events", "--", "python3", "-c", child]);
    let (result, stop) = ids.trim().split_once(' ').unwrap();
    let (stop, head) = stop.split_once(' ').unwrap();
    let dest = tmp.path().join("copy");
    fs::DirBuilder::new().mode(0o700).create(&dest).unwrap();
    let copy = read(&repo, &["snapshot", dest.to_str().unwrap()]);
    let seen = good(itl(tmp.path(), &["show", "--tools", "--offline", copy.trim()]).env("PATH", "").output().unwrap());
    assert!(seen.contains(&format!("agy turn (client adapter)  failed  ·  tool entries 2  ·  child exit 0  → itl events inspect {} --offline", result.trim())));
    assert!(seen.contains("file_read  failed  → itl events inspect"));
    assert!(seen.contains("command_execution  cancelled  no recorded start"));
    assert!(seen.contains("Codex turn (client adapter)  success  ·  tool entries 0"));
    assert!(seen.contains("agy turn (client adapter)  outcome unknown  ·  tool entries 1"));
    assert!(seen.contains(&format!("observation stopped at result · client identity unconfirmed  → itl events inspect {stop} --offline")));
    assert!(seen.contains("tools observed on the process only"));
    assert_eq!(seen.matches("observation stopped").count(), 1);
    assert!(!seen.contains("exit 9"));
    let tools = read(&repo, &["show", "--tools", "--json"]);
    assert!(!tools.contains("same") && !tools.contains("too late"));
    let selected: serde_json::Value = serde_json::from_str(&tools).unwrap();
    let turns = &selected["invocations"][0]["turns"];
    assert_eq!(turns[0]["basis"], "client");
    assert_eq!(turns[0]["result"], result);
    assert!(turns[0]["binding"].is_null());
    assert_eq!(turns[0]["tools"][0]["status"], "failed");
    assert!(turns[0]["tools"][1]["start"].is_null());
    assert_eq!(turns[1]["source"], "agent-client/codex");
    assert_eq!(turns[2]["interruption"]["event"], stop);
    assert!(turns[2]["tools"][0]["finish_offset"].is_null() && turns[2]["result"].is_null());
    let id = selected["invocations"][0]["id"].as_str().unwrap();
    let summary = read(&repo, &["show",id,"--tool-summary"]);
    assert!(summary.contains("Observation interrupted at result") && summary.contains(&format!("itl events inspect {stop}")));
    assert!(summary.contains("tools observed on the process only"));
    assert!(summary.contains("Turn failed") && summary.contains(&format!("itl events inspect {result}")));
    assert!(summary.contains("command_execution  cancelled  missing start") && summary.contains("file_read  missing finish"));
    assert!(!summary.contains("private-") && !summary.contains("exit 9"));
    let before = good(itl(tmp.path(), &["show", "--tools", "--json", "--at", head, "--offline", copy.trim()])
        .env("PATH", "").output().unwrap());
    assert!(!before.contains("private-thread") && !tools.contains("private-thread"));
    let prior: serde_json::Value = serde_json::from_str(&before).unwrap();
    let early = &prior["invocations"][0]["turns"];
    for i in [3, 4] {
        assert!(early[i]["binding"].is_string() && early[i]["result"].is_null());
        assert!(turns[i]["result"].is_string());
    }
    assert_eq!(turns[3]["binding"], early[3]["binding"]);
    assert!(turns[4]["binding"].is_null());
}

#[test]
fn declared_agy_stream_drops_private_fields_and_cannot_replace_a_codex_turn() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let step = read(&repo, &["id"]);
    let step = step.trim();
    let owner = session(&itl(&repo, &["run", "--once", step, "--", "true"]).output().unwrap());
    let send = |name: &str, id: &str, bytes: &str| {
        let mut child = itl(&repo, &["events", name, id]).stdin(Stdio::piped())
            .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(bytes.as_bytes()).unwrap();
        child.wait_with_output().unwrap()
    };
    let turn = r#"{"event":"init","init":{"conversation_id":"private-id","cwd":"private-directory"}}
{"event":"step_update","step_update":{"step_type":"user_input","text_delta":"private-text"}}
{"event":"step_update","step_update":{"step_type":"tool","tool_name":"run_command","state":"ACTIVE","step_index":0}}
{"event":"step_update","step_update":{"step_type":"tool","tool_name":"run_command","state":"DONE","step_index":false,"tool_info":{"output":"Command exited with code 1.\n\nprivate-output"}}}
{"event":"step_update","step_update":{"step_type":"tool","tool_name":"run_command","state":"DONE","step_index":0,"tool_info":{"error":{"message":"private-denial"},"output":"Command exited with code 0."}}}
{"event":"step_update","step_update":{"step_type":"tool","tool_name":"edit_file","state":"ACTIVE","step_index":2}}
{"event":"step_update","step_update":{"step_type":"tool","tool_name":"write_file","state":"CANCELED","step_index":2}}
{"event":"step_update","step_update":{"step_type":"tool","tool_info":{"name":"view_file","parameters":{"Path":"private-file"}},"state":"DONE","step_index":3}}
{"event":"step_update","step_update":{"step_type":"tool","tool_name":"private-plugin","state":"ACTIVE","step_index":4}}
{"event":"step_update","step_update":{"step_type":"tool","tool_name":"manage_task","state":"ACTIVE","step_index":5}}
{"event":"step_update","step_update":{"step_type":"tool","tool_info":{"name":"manage_task","parameters":{"title":"private-task"}},"state":"DONE","step_index":5}}
{"event":"result","result":{"conversation_id":"private-id","status":"SUCCESS","response":"private-reply"}}
"#;
    let agy = |text: &str| send("import-agy", step, text);
    let earlier = read(&repo, &["impact", "--head"]);
    for bad in [format!("{turn}{turn}"), turn.replacen("private-id", "private-other", 1),
                turn.replace("private-directory\"", "private-directory\",\"cwd\":false"),
                turn.replace("\"step_type\":\"user_input\"", "\"conversation_id\":\"private-other\",\"step_type\":\"user_input\""),
                turn.replace("private-reply\"", "private-reply")] {
        let rejected = agy(&bad);
        assert!(!rejected.status.success());
        assert!(!String::from_utf8_lossy(&rejected.stderr).contains("private-"));
    }
    assert_eq!(read(&repo, &["impact", "--head"]), earlier);
    assert!(good(agy(turn)).contains("9 new events"));
    let recorded = read(&repo, &["impact", "--head"]);
    assert!(good(agy(turn)).contains("0 new events"));
    assert!(!agy(&turn.replace("private-reply", "different")).status.success());
    let codex = "{\"type\":\"turn.started\"}\n";
    assert!(!send("import-codex", step, codex).status.success());
    assert_eq!(read(&repo, &["impact", "--head"]), recorded);
    let rows: Vec<serde_json::Value> = serde_json::from_str(&read(&repo, &["events", "--json"])).unwrap();
    assert_eq!(rows[0]["data"]["lines"], 12);
    assert_eq!(rows[0]["data"]["sha256"], itl_engine::digest_hex(itl_engine::sha256(turn.as_bytes())));
    assert_eq!(rows[3]["inputs"][1], rows[1]["id"]);
    assert_eq!(rows[3]["data"]["line"], 5);
    let next = read(&repo, &["id"]);
    read(&repo, &["run", "--once", next.trim(), "--", "true"]);
    good(send("import-codex", next.trim(), codex));
    assert!(!send("import-agy", next.trim(), turn).status.success());
    let dest = tmp.path().join("copy");
    fs::DirBuilder::new().mode(0o700).create(&dest).unwrap();
    let copy = read(&repo, &["snapshot", dest.to_str().unwrap()]);
    for (_, (_, bytes)) in snapshot(Path::new(copy.trim())) {
        assert!(!bytes.windows(8).any(|w| w == b"private-"));
    }
    let show = |at: &str| good(itl(tmp.path(), &["show", &owner, "--tools", "--at", at.trim(),
        "--offline", copy.trim()]).env("PATH", "").output().unwrap());
    assert!(!show(&earlier).contains("agy turn"));
    let full = show(&recorded);
    assert!(full.contains("agy turn (declared import)  completed  ·  tool entries 6"));
    assert!(full.contains("manage_task  completed  →"));
    assert!(full.contains("command_execution  failed  →") && !full.contains("exit 0"));
    // To agy itself a command that ran is no error, whatever its exit status was.
    assert!(full.contains("command_execution  failed  no recorded start"));
    assert!(full.contains("file_change  no recorded finish"));
    assert!(full.contains("file_change  cancelled  no recorded start"));
    assert!(full.contains("file_read  completed  no recorded start"));
}

#[test]
fn agy_checks_late_identity_and_isolates_foreign_tool_updates() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let send = |args: &[&str], bytes: &str| {
        let mut child = itl(&repo, args).stdin(Stdio::piped())
            .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(bytes.as_bytes()).unwrap();
        child.wait_with_output().unwrap()
    };
    let init = r#"{"event":"init","conversation_id":"private-main"}"#;
    let start = r#"{"event":"step_update","step_update":{"step_type":"tool","tool_name":"read_file","step_index":1,"state":"ACTIVE"}}"#;
    let finish = r#"{"event":"step_update","step_update":{"conversation_id":"private-main","step_type":"tool","tool_name":"read_file","step_index":1,"state":"DONE"}}"#;
    let other = finish.replace("private-main", "private-other").replace("DONE", "ERROR");
    let outer_foreign = start.replace("\"event\"", "\"conversation_id\":\"private-other\",\"event\"");
    let result = r#"{"event":"result","result":{"conversation_id":"private-main","status":"SUCCESS"}}"#;
    let id = read(&repo, &["id"]);
    let id = id.trim();
    read(&repo, &["run", "--once", id, "--", "true"]);
    let declare = |turn: &str| send(&["events", "import-agy", id], turn);
    let before = read(&repo, &["impact", "--head"]);
    for bad in [format!("{start}\n{finish}"), format!("{start}\n{init}\n{result}"),
                format!("{start}\n{other}\n{result}"), format!("{finish}\n{other}\n{result}"),
                format!("{start}\n{{\"event\":\"result\",\"conversation_id\":\"private-main\",\"result\":{{\"status\":\"SUCCESS\"}}}}")] {
        let reply = declare(&bad);
        assert!(!reply.status.success() && !String::from_utf8_lossy(&reply.stderr).contains("private-"));
    }
    assert_eq!(before, read(&repo, &["impact", "--head"]));
    let late = format!("{start}\n{finish}\n{result}");
    assert!(good(declare(&late)).contains("3 new events"));
    assert!(good(declare(&late)).contains("0 new events"));
    assert!(read(&repo, &["show", id]).contains("file_read  completed  →"));

    for (turn, count) in [
        (format!("{{\"event\":\"init\"}}\n{late}"), 0),
        (format!("{init}\n{start}\n{other}\n{outer_foreign}\n{finish}\n{result}"), 2),
    ] {
        let step = read(&repo, &["id"]);
        let step = step.trim();
        assert_eq!(good(send(&["run", "--once", step, "--tools", "agy", "--", "cat"], &turn)), turn);
        let bytes = read(&repo, &["events", "--from", step, "--json"]);
        assert!(!bytes.contains("private-"));
        let rows: Vec<serde_json::Value> = serde_json::from_str(&bytes).unwrap();
        assert_eq!(rows.len(), 3);
        assert_eq!(rows[0]["kind"], "TurnObserved");
        assert_eq!(rows[2]["inputs"][1], rows[1]["id"]);
        assert_eq!(rows[2]["data"]["line"], 3 + count);
        assert_eq!(rows[2]["data"]["status"], "completed");
        let args = ["events", "import-agy", step];
        assert!(good(send(&args, &turn)).contains("0 new events"));
        if count == 0 {
            assert!(rows[0]["data"].get("skippedForeignSteps").is_none());
        } else {
            assert_eq!(rows[0]["data"]["skippedForeignSteps"], count);
            assert!(read(&repo, &["show", step]).contains("other conversation tool updates skipped 2"));
            assert!(!send(&args, &turn.replace("private-other", "private-edited")).status.success());
        }
    }
}

#[test]
fn commit_reactions_follow_assertions_at_their_declared_scopes() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    read(&repo, &["python", "--events", "."]);
    let script = r#"
import os, shlex, subprocess, sys
from itl_events import Events, event
cli, folder = sys.argv[1:]
def run(*args):
    return subprocess.check_output([cli,*args], text=True).strip()
def rejected(**args):
    for query in (h.reactions, h.read):
        try: query(**args)
        except ValueError: continue
        raise AssertionError(args)
def completed(**args):
    return [r["id"] for r in h.read(source_prefixes="reaction/", kinds="Completed", **args)]
h = Events(executable=cli)
assert h.sessions() == {"schema":"itl-sessions/v1", "head":None, "sessions":[]}
a, b, later = [run("id") for _ in range(3)]
run("run", "--once", a, "--label", "rounding", "--", "true")
owner = h.tools(a)["session"]
failed = run("id")
assert subprocess.run([cli,"run","--once",failed,"--session",owner,"--","false"]).returncode == 1
run("run", "--once", b, "--", "true")
before = h.sessions()
assert before["sessions"][1]["id"] == owner
run("run", "--once", later, "--session", owner, "--", "true")
pick = run("pick", a, later, "--order", "listed")
rejected(commit="HEAD")
link = run("link", "--invocation", a).split()[1]
second = run("link", "--invocation", b).split()[1]
assert h.reactions(commit="HEAD") == h.read(commit="HEAD") == []
seen = []
h.subscribe("docs", "Updated", "build", lambda row, request: seen.append(request) or {})
h.emit_many(event("docs", str(i), "Updated", {}, inputs=refs) for i, refs in enumerate(
    [[a,b], [link], [second], [later], [owner], [pick], []]))
early = h.contributions()
commit = early["commit"]
shared, first_link, second_link, resumed, session, choice, unrelated = h.reactions()
small = [shared, first_link, second_link]
assert h.reactions(commit="HEAD") == small
assert completed(commit="HEAD") == [r["outcome"] for r in small]
assert h.read(session=1) == h.read(session=owner)
assert h.read(session=2, sources="docs") == h.read(focus=b, sources="docs")
assert h.reactions(session=1) == [shared, resumed, session, choice]
assert h.read(focus=owner, sources="docs") == [h.inspect(session["trigger"])]
# The check cites an unrelated build too. Its input remains readable
# without expanding the selection to that build or its other consumers.
inputs = [shared["outcome"], unrelated["outcome"]]
check = h.emit(event("checks", "shared", "Checked", {}, inputs=inputs))
rows = h.read(commit=commit)
assert rows[-1]["id"] == check and rows[-1]["inputs"] == inputs
assert {r["id"] for r in rows[:-1]} == {r[k] for r in small for k in ("trigger","request","outcome")}
assert h.read(session=owner, sources="checks") == rows[-1:]
assert h.reactions(focus=a) == [shared]
whole = run("link", owner).split()[1]
trigger = h.emit(event("docs", "session", "Updated", {}, inputs=[whole]))
whole_link, = h.reactions(focus=whole)
all_links = small + [resumed, session, choice, whole_link]
empty = run("id")
assert subprocess.run([cli,"pick",failed,"--id",empty]).returncode == 1
refs = [check, owner, a, pick, empty, link, whole, check]
bundle = h.emit(event("checks","combined","Checked",{"private":"data"},inputs=refs))
declared = h.inputs(bundle)
assert declared == dict(schema="itl-inputs/v1", head=h.sessions()["head"], event=bundle, inputs=[
    dict(id=check, type="event"), dict(id=owner, type="session"),
    dict(id=a, type="invocation", session=owner),
    dict(id=pick, type="pick", invocation=a, session=owner),
    dict(id=empty, type="pick", invocation=None, session=None),
    dict(id=link, type="assertion", scope="invocation", commit=commit),
    dict(id=whole, type="assertion", scope="session", commit=commit),
    dict(id=check, type="event")])
assert h.inspect(bundle)["inputs"] == refs
events = [r["id"] for r in declared["inputs"] if r["type"] == "event"]
assert h.lookup(events, at=declared["head"]) == {check: rows[-1]}
assert h.inputs(unrelated["trigger"])["inputs"] == []
for query in (lambda: h.lookup(refs), lambda: h.inputs(a), lambda: h.inputs(bundle, at=early["head"])):
    try: query()
    except ValueError: continue
    raise AssertionError("unexpected input resolution")
head = h.contributions()["head"]
index = h.sessions()
recent, other = index["sessions"]
assert index["head"] == head and recent["id"] == owner
assert recent["commits"] == other["commits"] == [commit]
assert [i["id"] for i in recent["invocations"]] == [a,failed,later]
assert recent["invocations"][0]["label"] == "rounding"
assert recent["invocations"][1]["outcome"] == {"Exit":1}
assert recent["invocations"][2]["label"] is None
line = run("sessions").splitlines()[0]
assert '3 steps  · step 1 label "rounding"  · step 2 Exit(1)  · linked commits 1' in line
assert h.reactions(commit=commit) == all_links
assert completed(commit=commit) == [r["outcome"] for r in all_links]
run("withdraw", link)
assert h.sessions()["sessions"] == index["sessions"]
assert h.reactions(commit=commit) == [r for r in all_links if r != first_link]
assert completed(commit=commit) == [r["outcome"] for r in all_links if r != first_link]
run("withdraw", whole)
assert [s["commits"] for s in h.sessions()["sessions"]] == [[], [commit]]
assert h.reactions(commit=commit) == [shared, second_link]
assert completed(commit=commit) == [shared["outcome"], second_link["outcome"]]
run("withdraw", second)
rejected(commit=commit)
withdrawal, = [r["withdrawn_by"] for r in h.contributions()["assertions"] if r["id"] == whole]
correction = h.emit(event("checks","correction","Noted",{},inputs=[withdrawal]))
assert h.inputs(correction)["inputs"] == [dict(id=withdrawal, type="observation")]
for opts in [dict(session=owner), dict(focus=a), dict(at=head)]:
    rejected(commit="HEAD", **opts)
for args in [["--commit","HEAD","--from",a], ["--session",owner,"--commit","HEAD"], ["--commit","HEAD"]*2]:
    for command in ([], ["reactions"], ["inspect", check]):
        bad = subprocess.run([cli,"events",*command,*args], capture_output=True)
        assert bad.returncode == 2 and not bad.stdout
for invalid in (a, 0, True, 3):
    rejected(session=invalid)
copy = run("snapshot", folder)
os.environ["PATH"] = ""
assert h.sessions(offline=copy, at=head) == index
assert h.inputs(bundle, offline=copy, at=head) == declared
assert h.inputs(bundle, offline=copy)["inputs"] == declared["inputs"]
assert h.sessions(offline=copy, at=before["head"]) == before
assert not any(s["commits"] for s in h.sessions(offline=copy)["sessions"])
assert h.reactions(commit=commit, offline=copy, at=early["head"]) == small
assert h.reactions(commit=commit, offline=copy, at=head) == all_links
assert completed(commit=commit, offline=copy, at=early["head"]) == [r["outcome"] for r in small]
assert completed(commit=commit, offline=copy, at=head) == [r["outcome"] for r in all_links]
args = ["--at", head, "--offline", copy]
for command, flag, ident in [(["show", "1"], "--session", owner), (["why", commit], "--commit", commit)]:
    hint, = [s for s in run(*command,*args).splitlines() if "itl events "+flag in s]
    follow = shlex.split(hint.split("→ ")[1])
    assert follow == ["itl", "events", flag, ident, *args]
    trace = run(*follow[1:], "--kind", "Updated")
    assert f"pick {pick}  selected {a}  → itl show {owner} --at {head} --offline" in trace
    assert unrelated["trigger"] not in trace and trace.count(shared["trigger"]) == 1
for scope, assertion, ref in [("invocation",link,first_link["trigger"]), ("session",whole,trigger)]:
    inspection = run("events", "inspect", ref, *args)
    line, = [s for s in inspection.splitlines() if f"{scope} assertion {assertion}" in s]
    why = shlex.split(line.split("→ ")[1])
    assert why == ["itl", "why", commit, *args]
    hint, = [s for s in run(*why[1:]).splitlines() if "events reactions" in s]
    assert shlex.split(hint.split("→ ")[1]) == ["itl", "events", "reactions", "--commit", commit, *args]
    assert "withdrawn assertion "+assertion in run("why", commit, "--offline", copy)
assert len(seen) == 8
"#;
    let copy = tmp.path().join("today's copy");
    fs::DirBuilder::new().mode(0o700).create(&copy).unwrap();
    good(command(&repo, "python3").args(["-c", script, env!("CARGO_BIN_EXE_itl")]).arg(copy).output().unwrap());
}

#[test]
fn only_fresh_handler_completions_start_their_configured_followups() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    read(&repo, &["python", "--events", "."]);
    let script = r#"
from itl_events import Events, event, identity
h,start = Events.launched()
def build(key):
    return event("docs",key,"Build",{},version=3,inputs=[start])
seen = []
def format_page(row, token):
    seen.append("format")
    if row["key"] == "stopped": raise ValueError("private reason")
    formatting.then("late",observe)
    return {"words":(2,3)}
def observe(row, token):
    request = h.inspect(token)
    seen.append(request["data"]["handler"])
    assert request["inputs"] == [identity(row["source"],row["key"])]
    assert row["kind"] == "Completed" and row["data"] == {"words":[2,3]}
    row["data"]["words"].clear()
    return {"ok":True}
def broken(row, token):
    observe(row,token)
    raise RuntimeError()
def forbidden(*args): raise AssertionError()
formatting = h.subscribe("docs","Build","format",format_page,version=3)
formatting.then("bad",broken).then("skip",forbidden)
formatting.then("good",observe).then("final",lambda row,t: {"ack":row["data"]["ok"]})
h.subscribe("docs","Build","independent",lambda r,t:{},version=3)
items = [build("one"),build("stopped"),build("two")]
try: h.emit_many(items+[items[0]])
except ExceptionGroup as group:
    assert [type(e) for e in group.exceptions] == [RuntimeError,ValueError,RuntimeError]
else: raise AssertionError()
assert seen == ["format","bad","good","format","format","bad","good"]
assert h.emit_many(items) == []
def chain(key):
    return h.reactions(focus=identity("docs",key))
assert [(r["handler"],r["status"]) for r in chain("one")] == [
    ("format","Completed"),("independent","Completed"),("bad","Failed"),("good","Completed"),("final","Completed")]
assert [r["status"] for r in chain("stopped")] == ["Failed","Completed"]
path = h.read(focus=chain("two")[-1]["outcome"])
assert [r["kind"] for r in path] == ["Build"]+["Requested","Completed"]*3
assert path[-1]["data"] == {"ack":True}
assert all(r["inputs"] == [prior["id"]] for prior,r in zip(path,path[1:]))
try: h.emit(build("more"))
except RuntimeError: pass
else: raise AssertionError()
assert seen[-4:] == ["format","bad","good","late"]
assert h.append([build("past")]) and not h.emit_many([build("past")])
assert not chain("past")
# A row with the right source and kind is not a callback's fresh result.
other = h.emit(event("reaction/format","invented","Completed",{}))
assert h.reactions(focus=other) == []
def race(row,token):
    h.append([event("reaction/race",token,"Completed",{},inputs=[token])])
    return {}
h.subscribe("docs","Other","race",race).then("skip",forbidden)
ident = h.emit(event("docs","race","Other",{}))
assert [r["kind"] for r in h.read(focus=ident)] == ["Other","Requested","Completed"]
# A definite refusal inside a group isolates the bad result. Preserve
# successful siblings and never dispatch on another recorder's completion.
from itl_events import InvalidPayload
checked, indexed = [], []
def check(row, token):
    key = row["key"]
    checked.append(key)
    if key == "failed": raise LookupError()
    if key == "large": return {"text":"x"*1048576}
    if key == "raced":
        h.append([event("reaction/check",token,"Completed",{"page":key},inputs=[token])])
    return {"page":key}
def index(row, token):
    indexed.append(row["data"]["page"])
    return {}
h.subscribe("docs","Page","check",check).then("index",index)
pages = [event("docs",key,"Page",{},inputs=[start]) for key in ("ok","failed","large","raced","last")]
try: h.emit_many(pages, reaction_batch_size=5)
except ExceptionGroup as group:
    assert [type(e) for e in group.exceptions] == [LookupError,InvalidPayload]
else: raise AssertionError()
assert not h.emit_many(pages, reaction_batch_size=1)
assert checked == [p["key"] for p in pages] and indexed == ["ok","last"]
for key, statuses in [("ok",["Completed"]*2), ("failed",["Failed"]), ("large",["Failed"]),
                      ("raced",["Completed"]), ("last",["Completed"]*2)]:
    assert [r["status"] for r in chain(key)] == statuses
"#;
    let step = read(&repo, &["id"]);
    let step = step.trim();
    let output = itl(&repo, &["run","--once",step,"--events","--","python3","-c",script]).output().unwrap();
    let owner = session(&output);
    good(output);
    let next = read(&repo, &["id"]);
    read(&repo, &["run","--session",&owner,"--once",next.trim(),"--","true"]);
    let first = read(&repo, &["show",step]);
    assert!(first.contains(&format!("itl events reactions --from {step}")));
    assert!(!first.contains(next.trim()));
    assert!(!read(&repo, &["show",next.trim()]).contains("Reactions downstream"));
    let at = read(&repo, &["impact","--head"]);
    let preview = read(&repo, &["show","--at",at.trim()]);
    assert!(preview.contains(&format!("itl events reactions --session {owner} --at {}", at.trim())));
    assert!(!preview.contains("private reason"));
    let other = read(&repo, &["id"]);
    let second = session(&itl(&repo, &["run","--once",other.trim(),"--","true"]).output().unwrap());
    let pick = read(&repo, &["pick",other.trim(),step]);
    // The first process to finish won. One shared trigger reaches both
    // sessions, once each, even through multiple inputs in the first.
    let check = r#"
from itl_events import Events, event
import sys
h = Events(executable=sys.argv[1])
owner, step, later, other, second, pick, at = sys.argv[2:]
original = h.reactions(focus=step)
assert original and h.reactions(session=owner) == original
h.subscribe("work","Check","review",lambda row, req: {})
h.emit_many([event("work",key,"Check",{},inputs=inputs) for key, inputs in [
    ("shared",[owner,step,later,other]), ("decision",[pick]), ("separate",[other]), ("discussion",[owner])]])
shared, chosen, separate, discussion = h.reactions()[-4:]
assert h.reactions(session=owner, at=at) == original
assert h.reactions(session=owner) == original + [shared,chosen,discussion]
assert h.reactions(focus=owner) == [shared,discussion]
assert h.reactions(focus=step) == original + [shared]
assert h.reactions(session=second) == [shared,separate]
assert h.read(session=1) == h.read(session=second)
assert h.read(session=2) == h.read(session=owner)
assert h.read(session=1, at=at) == h.read(session=owner, at=at)
assert [r["id"] for r in h.read(session=2,sources="work")] == [x["trigger"] for x in (shared,chosen,discussion)]
for args in [dict(focus=step,session=owner),dict(session=step),dict(session=second,at=at)]:
    try: h.reactions(**args)
    except ValueError: pass
    else: raise AssertionError(args)
"#;
    good(command(&repo, "python3").args(["-c",check,env!("CARGO_BIN_EXE_itl"),&owner,step,next.trim(),
        other.trim(),&second,pick.trim(),at.trim()]).output().unwrap());
    for options in [["--from",step,"--session",&owner], ["--session",&owner,"--from",step]] {
        assert!(!itl(&repo, &["events","reactions"]).args(options).output().unwrap().status.success());
    }
}

#[test]
fn declared_claude_turn_pairs_parallel_blocks_only_with_top_level_results() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let step = read(&repo, &["id"]);
    let step = step.trim();
    let owner = session(&itl(&repo, &["run", "--once", step, "--", "true"]).output().unwrap());
    let send = |format: &str, text: &str| {
        let mut child = itl(&repo, &["events", format, step]).stdin(Stdio::piped())
            .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(text.as_bytes()).unwrap();
        child.wait_with_output().unwrap()
    };
    let turn = r#"{"type":"system","subtype":"hook_started"}
{"type":"system","subtype":"init","session_id":"private-main","cwd":"private-dir"}
{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"private-text"},{"type":"tool_use","name":"Read","id":"private-a","input":{"file_path":"private-file"}},{"type":"tool_use","name":"Bash","id":"private-b","input":{"command":"private-command"}}]}}
{"type":"user","parent_tool_use_id":"private-parent","session_id":"private-child","message":{"content":[{"type":"tool_result","tool_use_id":"private-a","is_error":true}]}}
{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"private-b","content":"private-output exit 0","is_error":true},{"type":"tool_result","tool_use_id":"private-a","is_error":false}]}}
{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Write","id":"private-reused"},{"type":"tool_use","name":"private-custom","id":"private-reused"}]}}
{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"private-reused"}]}}
{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","id":"private-dispatch","input":{"run_in_background":true}}]}}
{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"private-dispatch","is_error":false}]}}
{"type":"result","session_id":"private-main","subtype":"success","is_error":true,"result":"private-reply"}
"#;
    let claude = |text: &str| send("import-claude", text);
    let earlier = read(&repo, &["impact", "--head"]);
    for bad in [format!("{turn}{turn}"), turn.replacen("private-main","private-other",1),
                turn.replace("\"init\"", "\"init\",\"client\":\"codex\""),
                turn.replace("\"init\"", "\"init\",\"client\":\"agy\""),
                turn.replace("\"role\":\"assistant\"", "\"role\":\"user\""),
                turn.replace("\"is_error\":true", "\"is_error\":1"),
                turn.replace("\"init\"", "\"other\""), turn.replace("private-reply\"", "private-reply")] {
        let out = claude(&bad);
        assert!(!out.status.success());
        assert!(!String::from_utf8_lossy(&out.stderr).contains("private-"));
    }
    assert_eq!(read(&repo, &["impact", "--head"]), earlier);
    assert!(good(claude(turn)).contains("10 new events"));
    let head = read(&repo, &["impact", "--head"]);
    assert!(good(claude(turn)).contains("0 new events"));
    assert!(!claude(&turn.replace("private-text","changed")).status.success());
    assert!(!send("import-codex", r#"{"type":"turn.started"}"#).status.success());
    assert!(!send("import-agy", r#"{"event":"init","conversation_id":"private"}"#).status.success());
    assert_eq!(read(&repo, &["impact", "--head"]), head);
    let rows: Vec<serde_json::Value> = serde_json::from_str(&read(&repo, &["events", "--json"])).unwrap();
    assert_eq!(rows[0]["data"]["sha256"], itl_engine::digest_hex(itl_engine::sha256(turn.as_bytes())));
    assert_eq!(rows[1]["data"], serde_json::json!({"tool":"file_read","line":3,"block":2}));
    assert_eq!(rows[2]["key"], format!("{step}/3/3"));
    assert_eq!(rows[3]["inputs"][1], rows[2]["id"]);
    assert_eq!(rows[4]["inputs"][1], rows[1]["id"]);
    assert_eq!(rows[7]["inputs"], serde_json::json!([rows[0]["id"]]));
    let dest = tmp.path().join("copy");
    fs::DirBuilder::new().mode(0o700).create(&dest).unwrap();
    let copy = read(&repo, &["snapshot", dest.to_str().unwrap()]);
    for (_, (_, bytes)) in snapshot(Path::new(copy.trim())) {
        assert!(!bytes.windows(8).any(|w| w == b"private-"));
    }
    let show = |at: &str| good(itl(tmp.path(), &["show", &owner, "--tools", "--at", at.trim(),
        "--offline", copy.trim()]).env("PATH", "").output().unwrap());
    assert!(!show(&earlier).contains("Claude turn"));
    let full = show(&head);
    assert!(full.contains("Claude turn (declared import)  failed  ·  tool entries 6"));
    assert!(full.contains("file_read  completed") && full.contains("command_execution  failed  →"));
    assert!(full.contains("background_dispatch  completed"));
    assert!(full.contains("file_change  no recorded finish") && full.contains("tool  no recorded finish"));
    assert!(full.contains("tool  finished, result not reported  no recorded start") && !full.contains("exit 0"));
}

#[test]
fn claude_background_results_share_one_stream_but_keep_their_own_tools() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let id = read(&repo, &["id"]);
    let step = id.trim();
    let send = |args: &[&str], text: &str| {
        let mut child = itl(&repo, args).stdin(Stdio::piped())
            .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(text.as_bytes()).unwrap();
        child.wait_with_output().unwrap()
    };
    // The first call stays open. Its handle cannot complete in the next turn.
    let text = r#"{"type":"system","subtype":"init","session_id":"private-main"}
{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Read","id":"private-a"},{"type":"tool_use","name":"Bash","id":"private-b","input":{"run_in_background":true}}]}}
{"type":"system","subtype":"task_started","task_id":"private-job","session_id":"private-main"}
{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"private-b","is_error":false}]}}
{"type":"result","subtype":"success","session_id":"private-main"}
{"type":"system","subtype":"task_updated","task_id":"private-job"}
{"type":"system","subtype":"task_notification","task_id":"private-job","session_id":"private-main"}
{"type":"system","subtype":"background_tasks_changed"}
{"type":"system","subtype":"init","session_id":"private-main"}
{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"private-a"}]}}
{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","id":"private-b"}]}}
{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"private-b","is_error":true}]}}
{"type":"system","subtype":"task_started","task_id":"private-next"}
{"type":"result","subtype":"error_during_execution"}
{"type":"system","subtype":"task_notification","task_id":"private-next","session_id":"private-main"}
{"type":"system","subtype":"init","session_id":"private-main"}
{"type":"result","subtype":"success"}
"#;
    let run = send(&["run","--events","--tools","claude","--once",step,"--","cat"], text);
    assert_eq!(good(run), text);
    let tools = |id: &str| serde_json::from_str::<serde_json::Value>(
        &read(&repo, &["show",id,"--tools","--json"])).unwrap();
    let view = tools(step);
    let process = &view["invocations"][0];
    assert_eq!(process["outcome"], serde_json::json!({"Exit":0}));
    assert!(process["capture_failure"].is_null());
    let turns = process["turns"].as_array().unwrap();
    assert_eq!(turns.len(), 3);
    assert_eq!(turns.iter().map(|t| t["outcome"].as_str().unwrap()).collect::<Vec<_>>(),
               ["completed","failed","completed"]);
    assert_eq!(turns[0]["tools"][1]["tool"], "background_dispatch");
    assert!(turns[0]["tools"][0]["finish"].is_null() && turns[1]["tools"][0]["start"].is_null());
    assert_eq!(turns[1]["tools"][1]["status"], "failed");
    assert_eq!(turns[2]["tools"], serde_json::json!([]));
    let raw = read(&repo, &["events","--json"]);
    assert!(!raw.contains("private-"));
    let rows: Vec<serde_json::Value> = serde_json::from_str(&raw).unwrap();
    assert_eq!(rows.len(), 7);
    let root = &rows[0];
    assert_eq!(root["kind"], "TurnObserved");
    assert_eq!(root["data"]["sha256"], itl_engine::digest_hex(itl_engine::sha256(text.as_bytes())));
    assert_eq!(root["data"]["outcome"], "failed");
    assert_eq!(root["data"]["turns"][1], serde_json::json!({"initLine":9,"resultLine":14,"outcome":"failed"}));
    assert!(rows[1..].iter().all(|r| r["inputs"][0] == root["id"] && r["stdout"] == step));
    assert!(good(send(&["events","import-claude",step], text)).contains("0 new events"));

    let other = read(&repo, &["id"]);
    let other = other.trim();
    read(&repo, &["run","--once",other,"--","true"]);
    let declare = |body: &str| send(&["events","import-claude",other], body);
    let before = read(&repo, &["impact","--head"]);
    for bad in [text.replace("task_notification", "task_updated"),
                text.replacen("private-job", "private-other", 1),
                text.replacen("private-main", "private-other", 1),
                text.replace(r#""subtype":"init","session_id":"private-main""#,
                             r#""subtype":"init","session_id":"private-other""#),
                text.replace(r#""subtype":"task_notification""#,
                             r#""subtype":"task_notification","parent_tool_use_id":"child""#),
                text.replace(r#""type":"system","subtype":"task_updated""#, r#""type":"result","subtype":"success""#)] {
        let q = declare(&bad);
        assert!(!q.status.success() && !String::from_utf8_lossy(&q.stderr).contains("private-"));
    }
    assert_eq!(before, read(&repo, &["impact","--head"]));
    let partial = text.split_inclusive('\n').take(11).collect::<String>();
    good(declare(&partial));
    let imported = tools(other);
    let second = &imported["invocations"][0]["turns"][1];
    assert_eq!(second["basis"], "declared");
    assert!(second["outcome"].is_null() && second["tools"][1]["finish"].is_null());
}


#[test]
fn claude_compaction_can_report_rate_limits_before_init() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let body = r#"{"type":"system","subtype":"status","session_id":"private-main"}
{"type":"rate_limit_event","session_id":"private-main","rate_limit_info":{"status":"private-limit"}}
{"type":"system","subtype":"init","session_id":"private-main"}
{"type":"system","subtype":"compact_boundary","session_id":"private-main"}
{"type":"result","subtype":"success","num_turns":0}
"#;
    for (stream, ok) in [(body.to_owned(), true), (body.replace("rate_limit_event","assistant"), false),
                          (body.replacen("private-main","private-other",1), false)] {
        let out = itl(&repo, &["run","--tools","claude","--","printf","%s",&stream]).output().unwrap();
        let owner = session(&out);
        assert_eq!(good(out), stream);
        let report = read(&repo, &["show",&owner,"--tools"]);
        assert_eq!(report.contains("Claude turn (observed stdout)  completed"), ok);
        assert_ne!(report.contains("tool capture unavailable"), ok);
    }
    assert!(!read(&repo, &["events","--json"]).contains("private-"));
}

#[test]
fn foreground_tools_share_the_exit_group_and_relay_the_original_stream() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use std::io::Read;
    let (tmp, repo) = dirty();
    let cli = |args: &[&str]| read(&repo, args);
    let step = cli(&["id"]);
    let step = step.trim();
    let mut child = itl(&repo, &["run", "--events", "--once", step, "--tools", "codex", "--",
        "sh", "-c", r#"echo "$ITL_EVENT_INVOCATION" >&2; cat; exit 17"#])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let mut input = child.stdin.take().unwrap();
    let prefix = br#"{"type":"turn.started"}"#;
    input.write_all(prefix).unwrap();
    let mut echoed = vec![0; prefix.len()];
    child.stdout.as_mut().unwrap().read_exact(&mut echoed).unwrap();
    assert_eq!(echoed, prefix);
    let earlier = cli(&["impact","--head"]);
    assert!(cli(&["show",step]).contains("completion unknown"));
    let rest = b"\r\n{\"type\":\"item.completed\",\"item\":{\"type\":\"command_execution\",\"command\":\"private-check\",\"exit_code\":1,\"status\":\"failed\"}}\n{\"type\":\"turn.completed\"}";
    input.write_all(rest).unwrap();
    drop(input);
    let finished = child.wait_with_output().unwrap();
    assert_eq!(finished.status.code(), Some(17));
    assert_eq!(finished.stdout, rest);
    assert_eq!(String::from_utf8(finished.stderr).unwrap().lines().last(), Some(step));
    let head = cli(&["impact","--head"]);
    let page: serde_json::Value = serde_json::from_str(&cli(&["events","changes","--after",earlier.trim(),"--groups","1"])).unwrap();
    assert_eq!(page["through"], head.trim());
    let rows = page["events"].as_array().unwrap();
    assert_eq!(rows.len(), 2);
    assert_eq!(rows[0]["kind"], "TurnObserved");
    let turn = [prefix.as_slice(), rest].concat();
    assert_eq!(rows[0]["data"]["sha256"], itl_engine::digest_hex(itl_engine::sha256(&turn)));
    assert!(rows.iter().all(|r| r["stdout"] == step));
    let send = |args: &[&str], bytes: &[u8]| {
        let mut child = itl(&repo, args).stdin(Stdio::piped()).stdout(Stdio::piped())
            .stderr(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(bytes).unwrap();
        child.wait_with_output().unwrap()
    };
    let import = ["events","import-codex",step];
    assert!(good(send(&import, &turn)).contains("0 new events"));
    assert!(!send(&import, prefix).status.success());
    assert!(!send(&["events","import-agy",step], br#"{"event":"init","conversation_id":"other"}"#).status.success());
    assert_eq!(cli(&["impact","--head"]), head);
    // Only records bound to this invocation by the harness can extend the turn.
    let extra = serde_json::json!([{"source": "codex-exec", "kind":"ToolStarted", "key":"another",
        "version":1,"inputs":[rows[0]["id"]], "data":{"tool":"web_search"}}]);
    good(send(&["events","append"], extra.to_string().as_bytes()));
    let dest = tmp.path().join("copy");
    fs::DirBuilder::new().mode(0o700).create(&dest).unwrap();
    let copy = cli(&["snapshot", dest.to_str().unwrap()]);
    let show = |at: &str| good(itl(tmp.path(), &["show",step,"--tools","--at",at.trim(),"--offline",copy.trim()])
        .env("PATH","").output().unwrap());
    assert!(!show(&earlier).contains("Codex turn"));
    let view = show(&cli(&["impact","--head"]));
    assert!(view.contains("Exit(17)") && view.contains("Codex turn (observed stdout)  completed  ·  tool entries 1"));
    assert!(view.contains("command_execution  failed  exit 1") && !view.contains("web_search"));
    let tools: serde_json::Value = serde_json::from_str(&cli(&["show", step, "--tools", "--json"])).unwrap();
    let turn = &tools["invocations"][0]["turns"][0];
    assert_eq!(turn["tools"].as_array().unwrap().len(), 1);
    assert_eq!(turn["tools"][0]["finish"], rows[1]["id"]);
    assert!(turn["tools"][0]["start"].is_null());
    for (_, bytes) in snapshot(&dest).values() {
        assert!(!bytes.windows(8).any(|part| part == b"private-"));
    }
}

#[test]
fn failed_stdout_observation_preserves_a_usable_output_and_the_import_slot() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (_tmp, repo) = dirty();
    let cli = |args: &[&str]| read(&repo, args);
    let invalid = itl(&repo, &["run","--tools","unknown","--","touch","reran"]).output().unwrap();
    assert_eq!(invalid.status.code(), Some(2));
    assert!(!repo.join("reran").exists());
    let step = cli(&["id"]);
    let step = step.trim();
    let reply = itl(&repo, &["run","--tools","claude","--once",step,"--file-names","--output","result",
        "--","sh","-c",r#"echo sample > result; printf '%s\n' '{"type":"system","subtype":"init","session_id":"private-id"}' 'private-invalid'"#])
        .output().unwrap();
    assert!(reply.status.success());
    let diagnostic = String::from_utf8(reply.stderr).unwrap();
    assert!(diagnostic.contains("tool capture unavailable") && !diagnostic.contains("private-"));
    let report = cli(&["show"]);
    assert!(report.contains("Exit(0)") && report.contains("tool capture unavailable"));
    assert!(report.contains("observed output \"result\"") && !report.contains("capture gap"));
    let rows: Vec<serde_json::Value> = serde_json::from_str(&cli(&["events","--json"])).unwrap();
    assert_eq!(rows.len(), 1);
    assert_eq!(rows[0]["kind"], "ToolCaptureFailed");
    assert!(!rows[0].to_string().contains("private-"));
    cli(&["run","--input",step,"result","--","true"]);
    assert!(cli(&["show"]).contains(step));
    let mut later = itl(&repo, &["events","import-claude",step])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    later.stdin.take().unwrap().write_all(reply.stdout.split_inclusive(|&b| b == b'\n').next().unwrap()).unwrap();
    good(later.wait_with_output().unwrap());
    let view = cli(&["show",step]);
    assert!(view.contains("tool capture unavailable") && view.contains("Claude turn (declared import)"));
    assert!(!view.contains("observed stdout"));
    let report: serde_json::Value = serde_json::from_str(&cli(&["show", step, "--tools", "--json"])).unwrap();
    let process = &report["invocations"][0];
    assert_eq!(process["capture_failure"], rows[0]["id"]);
    assert_eq!(process["turns"][0]["basis"], "declared");
    assert!(process["turns"][0]["outcome"].is_null());
    let summary = cli(&["show",step,"--tool-summary"]);
    assert!(summary.contains("Capture failed") && summary.contains(rows[0]["id"].as_str().unwrap()));
    assert!(summary.contains("Turn outcome unknown") && !summary.contains("No recorded turn"));
    cli(&["link", "--invocation", step]);
    let linked: serde_json::Value = serde_json::from_str(&cli(&["why", "--tools", "--json"])).unwrap();
    assert_eq!(linked["invocations"][0]["capture_failure"], rows[0]["id"]);
    assert_eq!(linked["invocations"][0]["turns"], process["turns"]);
}

#[test]
fn tool_summary_finds_late_failures_and_pins_each_inspection_to_the_same_head() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let cli = |args: &[&str]| read(&repo, args);
    let record = |id: &str, exits: &[i32]| {
        let mut child = itl(&repo, &["run","--once",id,"--label","private-label","--tools","codex","--","cat"])
            .stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::piped()).spawn().unwrap();
        let mut input = child.stdin.take().unwrap();
        writeln!(input, r#"{{"type":"turn.started"}}"#).unwrap();
        for (n, exit) in exits.iter().enumerate() {
            let mut item = serde_json::json!({"id":format!("private-{n}"),"type":"command_execution","command":"private-command"});
            writeln!(input, "{}", serde_json::json!({"type":"item.started","item":item})).unwrap();
            item["exit_code"] = (*exit).into();
            item["status"] = (if *exit == 0 { "completed" } else { "failed" }).into();
            item["aggregated_output"] = "private-output".into();
            writeln!(input, "{}", serde_json::json!({"type":"item.completed","item":item})).unwrap();
        }
        writeln!(input, r#"{{"type":"turn.completed"}}"#).unwrap();
        drop(input);
        good(child.wait_with_output().unwrap());
    };
    let step = cli(&["id"]);
    let step = step.trim();
    record(step, &[0,0,0,7,0]);
    let full = cli(&["show",step,"--tools","--json"]);
    let view: serde_json::Value = serde_json::from_str(&full).unwrap();
    let head = view["head"].as_str().unwrap();
    let session = view["session"].as_str().unwrap();
    let tools = view["invocations"][0]["turns"][0]["tools"].as_array().unwrap();
    let finish = |i: usize| tools[i]["finish"].as_str().unwrap();
    let shown = cli(&["show",session,"--tool-summary"]);
    assert!(!cli(&["show",step]).contains(finish(3)));
    assert!(shown.contains("5  ·  1 failed or nonzero") && shown.contains("4 routine completions"), "{shown}");
    assert!(shown.contains("command_execution  failed  exit 7") && shown.contains("wrapper Exit(0)"));
    assert!(shown.contains("Next recorded success") && shown.contains("usage unavailable"));
    assert!(!shown.contains("private-") && !shown.contains("retry") && !shown.contains("resolved"));
    for i in 0..5 {
        let link = format!("itl events inspect {} --at {head}", finish(i));
        assert_eq!(shown.contains(&link),i >= 3);
    }
    let inspected: serde_json::Value = serde_json::from_str(&cli(&["events","inspect",finish(3),"--at",head,"--json"])).unwrap();
    assert_eq!(inspected["data"]["status"],"failed");
    assert_eq!(inspected["offset"],tools[3]["finish_offset"]);
    assert_eq!(cli(&["show",step,"--tools","--json"]),full);
    let absent = cli(&["id"]);
    cli(&["run","--once",absent.trim(),"--session",session,"--","true"]);
    let now = cli(&["show",session,"--tool-summary"]);
    assert!(now.contains("No recorded turn") && now.contains(absent.trim()) && now.contains(finish(3)));
    assert!(!cli(&["show",step,"--tool-summary"]).contains(absent.trim()));
    assert_eq!(cli(&["show",session,"--tool-summary","--at",head]),shown);
    let clean = cli(&["id"]);
    record(clean.trim(), &[0,0]);
    let ok = cli(&["show",clean.trim(),"--tool-summary"]);
    assert!(ok.contains("2 routine completions") && !ok.contains("events inspect") && !ok.contains("No recorded turn"));
    let dest = tmp.path().join("private copy");
    fs::DirBuilder::new().mode(0o700).create(&dest).unwrap();
    let copy = cli(&["snapshot", dest.to_str().unwrap()]);
    let offline = good(itl(tmp.path(), &["show",session,"--tool-summary","--at",head,"--offline",copy.trim()])
        .env("PATH","").output().unwrap());
    assert_eq!(offline.replace(&format!(" --offline '{}'",copy.trim()),""),shown);
    for args in [vec!["show","--tool-summary"],vec!["show",step,"--tool-summary","--json"],
                 vec!["show",absent.trim(),"--tool-summary","--at",head], vec!["show",step,"--tool-summary","--at","missing"]] {
        let refused = itl(&repo,&args).output().unwrap();
        assert!(!refused.status.success() && refused.stdout.is_empty());
    }
}

#[test]
fn programs_follow_tool_calls_and_reversed_finishes_at_one_head() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let itl_path = env!("CARGO_BIN_EXE_itl");
    read(&repo, &["python", "--events", "."]);
    let script = r#"
from itl_events import Events
from pathlib import Path
import json, os, subprocess, sys

exe, dest = sys.argv[1:]
def run(*args, raw=""):
    return subprocess.check_output([exe, *args], input=raw, text=True).strip()

h = Events(executable=exe)
empty = h.tools()
assert empty == dict(schema="itl-tools/v1", head=None, session=None, invocations=[])
step = run("id")
stream = [
    dict(type="turn.started"),
    dict(type="item.started", item=dict(type="command_execution", id="private-a")),
    dict(type="item.started", item=dict(type="file_change", id="private-b")),
    dict(type="item.completed", item=dict(type="file_change", id="private-b", status="failed")),
    dict(type="item.completed", item=dict(type="command_execution", id="private-a", status="failed", exit_code=9)),
    dict(type="turn.completed"),
]
raw = "".join(json.dumps(row) + "\n" for row in stream)
run("run", "--once", step, "--label", "private-label", "--tools", "codex", "--", "cat", raw=raw)
first = h.tools(step)
assert first == h.tools(1) == h.tools(first["session"]) == h.tools()
assert "private-" not in json.dumps(first)
process, = first["invocations"]
turn, = process["turns"]
assert process["id"] == step and process["outcome"] == {"Exit": 0}
assert turn["basis"] == "stdout" and turn["outcome"] == "completed"
a, b = turn["tools"]
assert a["tool"] == "command_execution" and a["exit"] == 9 and a["status"] == "failed"
assert b["tool"] == "file_change" and b["finish_offset"] < a["finish_offset"]
for call in (a, b):
    end = h.inspect(call["finish"], at=first["head"])
    assert end["offset"] == call["finish_offset"]
    assert end["inputs"] == [turn["result"], call["start"]]

next_step = run("id")
run("run", "--once", next_step, "--session", first["session"], "--", "cat")
run("events", "import-codex", next_step, raw=raw)
both = h.tools()
assert [p["id"] for p in both["invocations"]] == [step, next_step]
assert both["invocations"][1]["turns"][0]["basis"] == "declared"
assert h.tools(step) == dict(first, head=both["head"])

other = run("id")
run("run", "--once", other, "--", "true")
run("link", "--invocation", other, "--invocation", step)
linked = h.contributions(tools=True)
commit = linked["commit"]
plain = h.contributions()
assert [i["id"] for i in linked["invocations"]] == [step, other]
for row, original in zip(linked["invocations"], plain["invocations"]):
    assert "turns" not in original and "capture_failure" not in original
    detail, = h.tools(row["id"], at=linked["head"])["invocations"]
    assert row == dict(original, **detail)
assert "private-a" not in json.dumps(linked) and "private-b" not in json.dumps(linked)
assert "declared import" not in run("why", "--tools")
whole = run("link", first["session"]).split()[1]
broad = h.contributions(tools=True)
assert [i["id"] for i in broad["invocations"]] == [step, next_step, other]
assert [t["basis"] for row in broad["invocations"] for t in row["turns"]] == ["stdout", "declared"]
run("withdraw", whole)
corrected = h.contributions(tools=True)
assert corrected["invocations"] == linked["invocations"]
assert any(a["id"] == whole and a["withdrawn_by"] for a in corrected["assertions"])
Path(dest).mkdir(mode=0o700)
copy = run("snapshot", dest)
os.environ["PATH"] = ""
assert h.tools(offline=copy, at=both["head"]) == both
assert h.tools(offline=copy, at=first["head"]) == first
for bad in (next_step, "--offline", 0, 2):
    try:
        h.tools(bad, offline=copy, at=first["head"])
    except ValueError:
        continue
    raise AssertionError(bad)
for report in (linked, broad, corrected):
    assert h.contributions(commit, tools=True, offline=copy, at=report["head"]) == report
    text = run("why", commit, "--tools", "--at", report["head"], "--offline", copy)
    assert text.count("Codex turn (observed stdout)") == 1
    assert text.count("declared import") == int(report == broad)
    assert "command_execution  failed  exit 9" in text
    assert "itl events inspect " + b["finish"] + " --at " + report["head"] + " --offline" in text
assert h.contributions(commit, tools=True, at=both["head"], offline=copy)["invocations"] == []
for pack in Path(copy).glob("data-*"):
    if pack.read_bytes().startswith(b"["):
        pack.unlink()
assert h.contributions(commit, offline=copy, at=linked["head"]) == plain
text = run("why", commit, "--tools", "--offline", copy)
assert "Tools omitted" in text and step in text and "Codex turn" not in text
result = subprocess.run([exe,"why",commit,"--json","--tools","--offline",copy],capture_output=True)
assert result.returncode and not result.stdout
result = subprocess.run([exe,"show",step,"--tool-summary","--offline",copy],capture_output=True)
assert result.returncode and not result.stdout
"#;
    good(command(&repo, "python3").args(["-c", script, itl_path]).arg(tmp.path().join("copy")).output().unwrap());
}

#[test]
fn foreground_relay_forwards_termination_with_a_full_output_pipe() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use std::io::Read;
    let (_tmp, repo) = dirty();
    let graceful = "import os, signal
signal.signal(signal.SIGTERM, lambda *_: os._exit(143))
while True: os.write(1, b'x'*4096)";
    for (cmd, outcome) in [(&["yes"][..], "Signal(15)"), (&["python3","-c",graceful][..], "Exit(143)")] {
        let mut child = itl(&repo, &["run","--tools","agy","--"]).args(cmd)
            .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        let mut reader = child.stdout.take().unwrap();
        reader.read_exact(&mut [0; 1]).unwrap();
        // Pause the consumer. Keep its descriptor open until after the wait.
        std::thread::sleep(std::time::Duration::from_millis(50));
        // SAFETY: child is our unreaped process.
        assert_eq!(unsafe { libc::kill(child.id() as i32, libc::SIGTERM) }, 0);
        for _ in 0..200 {
            if child.try_wait().unwrap().is_some() { break; }
            std::thread::sleep(std::time::Duration::from_millis(10));
        }
        let before_close = child.try_wait().unwrap();
        drop(reader);
        let status = child.wait().unwrap();
        assert!(before_close.is_some());
        assert_eq!(status.signal(), (outcome == "Signal(15)").then_some(libc::SIGTERM));
        assert!(read(&repo, &["show"]).contains(outcome));
    }
}

#[test]
fn missing_private_files_keep_process_history_without_reviving_a_withdrawn_link() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let cli = |args: &[&str]| read(&repo, args);
    let first = cli(&["id"]);
    let second = cli(&["id"]);
    let (a, b) = (first.trim(), second.trim());
    let owner = session(&itl(&repo, &["run", "--once", a, "--output", "tracked",
                                       "--label", "producer", "--", "true"]).output().unwrap());
    cli(&["run", "--once", b, "--input", a, "tracked", "--", "true"]);
    let link = |args: &[&str]| cli(args).split_whitespace().nth(1).unwrap().to_owned();
    let whole = link(&["link", &owner]);
    let fixed = link(&["link", "--invocation", a]);
    let withdrawn = link(&["link", "--invocation", b]);
    let head = cli(&["impact", "--head"]);
    let dir = PathBuf::from(cli(&["path"]).trim());
    let before = snapshot(&dir);
    cli(&["withdraw", &withdrawn]);
    let marker = snapshot(&dir).into_keys().find(|p|
        p.file_name().unwrap().as_encoded_bytes().starts_with(b"data-") && !before.contains_key(p)).unwrap();
    fs::rename(&marker, tmp.path().join("missing")).unwrap();
    let commit = git(&repo, &["rev-parse", "HEAD"]);
    let why = cli(&["why"]);
    assert!(why.contains("Incomplete session details") && why.contains(&fixed) && why.contains(&whole));
    assert!(!why.contains(&withdrawn));
    assert!(!why.contains("events reactions --commit"));
    assert!(cli(&["why", commit.trim(), "--at", head.trim()]).contains(&withdrawn));
    assert!(cli(&["show", b]).contains("matching file"));
    assert!(!cli(&["show", b]).contains("itl why"));
    assert!(cli(&["sessions"]).lines().any(|s| s.contains("incomplete links") && !s.contains("linked commits")));
    for args in [vec!["sessions", "--json"], vec!["withdraw", &withdrawn], vec!["link", "--invocation", b],
                 vec!["link", "--invocation", a, "--invocation", b],
                 vec!["why", "--json"], vec!["events", "reactions", "--commit", "HEAD"], vec!["replay"]] {
        let result = itl(&repo, &args).output().unwrap();
        assert!(!result.status.success() && result.stdout.is_empty());
    }
    cli(&["withdraw", &whole]);
    cli(&["withdraw", &fixed]);
    assert!(cli(&["why"]).contains(&format!("withdrawn assertion {fixed}")));
    assert!(cli(&["log"]).contains("no visible session evidence"));
    assert!(cli(&["why", "--changed"]).contains("No new matches among steps with complete details"));
    fs::rename(tmp.path().join("missing"), &marker).unwrap();
    assert!(cli(&["why"]).contains(&format!("withdrawn assertion {withdrawn}")));

    // Copies made before attachment support included just the journal and tip.
    let row = format!(r#"[{{"source":"docs","kind":"Edited","version":1,"key":"1","inputs":["{b}"],"data":{{}}}}]"#);
    let mut child = itl(&repo, &["events", "append"]).stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::null()).spawn().unwrap();
    child.stdin.take().unwrap().write_all(row.as_bytes()).unwrap();
    assert!(child.wait().unwrap().success());
    let legacy = tmp.path().join(dir.file_name().unwrap());
    fs::DirBuilder::new().mode(0o700).create(&legacy).unwrap();
    for name in ["events", "tip"] { fs::copy(dir.join(name), legacy.join(name)).unwrap(); }
    let offline = |args: &[&str]| good(itl(tmp.path(), args).arg("--offline").arg(&legacy)
                                       .env("PATH", "").output().unwrap());
    assert!(offline(&["sessions"]).contains(&owner));
    let view = offline(&["show", b]);
    assert!(view.contains("Incomplete application history") && view.contains("Incomplete session details"));
    assert!(view.contains(a) && view.contains("matching file") && view.contains("Exit(0)"));
    assert!(!view.contains("Edited") && !view.contains("itl why"));
    assert!(cli(&["show", b]).contains("Edited"));
}

#[test]
fn plugins_are_explained_from_the_root_without_loading_a_provider() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let nested = repo.join("services/deep");
    fs::create_dir_all(&nested).unwrap();
    assert!(read(&nested, &["plugins", "list"]).contains("No plugins are exposed here"));
    for (path, text) in [
        (".itl/project.toml", "schema = \"itl-project/v1\"\n[projects.docs]\n"),
        (".itl/plugins.toml", r#"schema = "itl-plugins/v1"
[interfaces."word-review/v1"]
contract = "tools/word-review.toml"
[providers."docs.words"]
manifest = "tools/component.toml"
[projects.docs]
bindings = { "word-review/v1" = "docs.words" }
[projects.docs.defaults."word-review/v1"]
limit = 8
"#),
        ("tools/word-review.toml", r#"schema = "itl-interface/v1"
id = "word-review/v1"
summary = "Count words."
operations = ["count"]
[settings.limit]
type = "integer"
summary = "Entries."
default = 12
"#),
        ("tools/component.toml", r#"schema = "itl-component/v1"
id = "docs.words"
version = "0.1.0"
owner = "docs"
provides = ["word-review/v1"]
public = ["words.count"]
[[external]]
name = "absent-tool"
for = ["count"]
optional = false
on_missing = "unavailable"
"#),
        // Importing the provider or a module beside it would leave this file behind.
        ("tools/words.py", "open('unexpected', 'w')"),
        ("sitecustomize.py", "open('unexpected', 'w')"),
        ("tomllib.py", "open('unexpected', 'w')"),
    ] {
        fs::create_dir_all(repo.join(path).parent().unwrap()).unwrap();
        fs::write(repo.join(path), text).unwrap();
    }
    let before = snapshot(&repo);
    let explain = ["plugins", "explain", "--interface", "word-review/v1", "--project", "docs", "--json"];
    let answer = read(&repo, &explain);
    assert_eq!(read(&nested, &explain), answer);
    let answer: serde_json::Value = serde_json::from_str(&answer).unwrap();
    assert_eq!((&answer["id"], &answer["version"]), (&"docs.words".into(), &"0.1.0".into()));
    assert_eq!(answer["settings"]["limit"]["value"], 8);
    assert_eq!(answer["settings"]["limit"]["source"], "project");
    assert_eq!(answer["external"][0]["found"], "unknown");
    assert_eq!(answer["answers"]["available"], "unknown");
    assert!(read(&nested, &["plugins", "check"]).contains("problems 0"));
    let unlisted = itl(&nested, &["plugins", "explain", "docs.other", "--json"]).output().unwrap();
    assert_eq!(unlisted.status.code(), Some(1), "{unlisted:?}");
    assert_eq!(serde_json::from_slice::<serde_json::Value>(&unlisted.stdout).unwrap()["answers"]["registered"], "no");
    assert_eq!(snapshot(&repo), before);
    assert!(!tmp.path().join("state").exists());

    // The exported client gives the same answer without the binary.
    let client = tmp.path().join("client");
    fs::create_dir(&client).unwrap();
    read(&repo, &["python", "--plugins", client.to_str().unwrap()]);
    let script = "import json, sys; sys.path.insert(0, sys.argv[1]); from itl_plugins import load
print(json.dumps(load('.').resolve(interface='word-review/v1', project='docs')))";
    let library = good(command(&repo, "/usr/bin/python3").args(["-I", "-B", "-c", script]).arg(&client).output().unwrap());
    assert_eq!(serde_json::from_str::<serde_json::Value>(&library).unwrap(), answer);

    // An application outside this checkout supplies its own code, and a replay outlives the catalog.
    let script = "import json, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1])
from itl_plugins import Gaps, Implementation, digests, fingerprint, inspect, load, record, replay
def words(): return dict(count=lambda text, limit: len(text.split()[:limit]))
mine = {'docs.words': Implementation(words, ('tools/words.py',), {'absent-tool': '1'})}
Path('draft.md').write_text('a ' * 20)
chosen = load('.').attach(mine, interface='word-review/v1', project='docs')
count = lambda selection: selection.operations['count'](Path('draft.md').read_text(), selection.settings['limit'])
assert count(chosen) == 8
saved = record('.', chosen, 'count', inputs=digests('.', ['draft.md']), result=count(chosen))
Path('.itl/plugins.toml').unlink()
assert load('.').explain('docs.words')['answers']['registered'] == 'no'
saved, one = json.loads(json.dumps(saved)), dict(interface='word-review/v1')
assert fingerprint(count(replay('.', saved, mine, **one))) == saved['result']
Path('tools/words.py').write_text('changed')
assert not inspect('.', saved, mine, **one)['exact']
try: replay('.', saved, {'docs.words': Implementation(None, ('tools/words.py',), {'absent-tool': '1'})}, **one)
except Gaps as exc: print([row['reason'] for row in exc.gaps])";
    let gaps = good(command(&repo, "/usr/bin/python3").args(["-I", "-B", "-c", script]).arg(&client).output().unwrap());
    assert!(gaps.contains("tools/words.py has changed"), "{gaps}");
    assert!(!repo.join("unexpected").exists());
}

#[test]
fn offline_opencode_and_pi_streams_match_after_restart_and_reject_substitutions() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let (tmp, repo) = dirty();
    let send = |args: &[&str], bytes: &str| {
        let mut child = itl(&repo, args).stdin(Stdio::piped())
            .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(bytes.as_bytes()).unwrap();
        child.wait_with_output().unwrap()
    };
    let marker = format!("{}-{}", "sk", read(&repo, &["id"]).trim().replace('-', ""));
    let oc = r#"{"type":"step_start","sessionID":"private-session","part":{"sessionID":"private-session","type":"step-start","messageID":"a"}}
{"type":"tool_use","sessionID":"private-session","part":{"sessionID":"private-session","messageID":"a","id":"private-call","tool":"private-extension","type":"tool","state":{"status":"error","error":"private-body"}}}
{"type":"step_finish","sessionID":"private-session","part":{"sessionID":"private-session","type":"step-finish","messageID":"a","tokens":{"input":10,"output":5,"reasoning":2,"cache":{"read":3,"write":4}}}}
{"type":"error","sessionID":"private-session","error":{"type":"aborted","message":"private-body"}}
"#.replace("private-body", &marker);
    let pi = r#"{"type":"session","version":3,"id":"private-session","cwd":"private-folder"}
{"type":"agent_start"}
{"type":"turn_start"}
{"type":"message_end","message":{"role":"user","content":"private-instruction"}}
{"type":"message_end","message":{"role":"assistant","stopReason":"toolUse","usage":{"input":6,"cacheRead":2,"cacheWrite":0,"output":3}}}
{"type":"tool_execution_start","toolName":"bash","toolCallId":"private-command","args":{"command":"private-body"}}
{"type":"tool_execution_start","toolName":"read","toolCallId":"private-read"}
{"type":"tool_execution_end","toolName":"read","toolCallId":"private-read","isError":false}
{"type":"tool_execution_end","toolName":"bash","toolCallId":"private-command","isError":true,"result":{"content":"private-body"}}
{"type":"turn_end"}
{"type":"turn_start"}
{"type":"message_end","message":{"role":"assistant","stopReason":"error","errorMessage":"private-body","usage":{"input":4,"cacheRead":2,"cacheWrite":0,"output":4}}}
{"type":"agent_end","willRetry":false}
{"type":"agent_settled","aborted":false}
"#.replace("private-body", &marker).replace("private-instruction", "private-line\u{2028}separator");
    let mut snapshots = vec![];
    for (format, stream, other, other_stream) in [("opencode", &oc, "pi", &pi), ("pi", &pi, "opencode", &oc)] {
        let key = read(&repo, &["id"]);
        let id = key.trim();
        let args = ["events", &format!("import-{format}"), id];
        let launch = if format == "pi" {
            send(&["run", "--once", id, "--tools", format, "--", "cat"], stream)
        } else {
            itl(&repo, &["run", "--once", id, "--", "true"]).output().unwrap()
        };
        let owner = session(&launch);
        if format == "pi" {
            assert_eq!(good(launch), *stream);
        } else {
            assert!(good(send(&args, stream)).contains("2 new events"));
        }
        let head = read(&repo, &["impact", "--head"]);
        assert!(good(send(&args, stream)).contains("0 new events"));
        assert!(!send(&args, &stream.replace(&marker, "changed")).status.success());
        assert!(!send(&["events", &format!("import-{other}"), id], other_stream).status.success());
        assert_eq!(head, read(&repo, &["impact", "--head"]));
        let answer = read(&repo, &["show", &owner, "--tools", "--json"]);
        let doc: serde_json::Value = serde_json::from_str(&answer).unwrap();
        let turns = doc["invocations"][0]["turns"].as_array().unwrap();
        assert_eq!(turns.len(), 1);
        let turn = &turns[0];
        assert_eq!(turn["source"], format!("{format}-stream"));
        assert_eq!(turn["usage"]["input_tokens"], 10);
        assert_eq!(turn["usage"]["output_tokens"], 7);
        let tools = turn["tools"].as_array().unwrap();
        assert_eq!(tools[0]["status"], "failed");
        let summary = read(&repo,&["show",id,"--tool-summary"]);
        assert!(!summary.contains("private-") && !summary.contains(&marker) && !summary.contains("cost"));
        assert!(summary.contains("fresh input 10") && summary.contains("output 7"),"{summary}");
        assert!(summary.contains(tools[0]["finish"].as_str().unwrap()));
        if format == "pi" {
            assert!(summary.contains("cache writes 0  ·  cache reads 4") && summary.contains("2 steps"));
            assert!(!summary.contains("Next recorded success")); // the successful call finished first
            assert_eq!(turn["basis"], "stdout");
            assert_eq!(turn["outcome"], "failed");
            assert_eq!(tools.len(), 2);
            assert_eq!(tools[1]["status"], "completed");
            assert!(tools.iter().all(|tool| tool["start"].is_string() && tool["finish"].is_string()));
        } else {
            assert!(summary.contains("cache writes 4  ·  cache reads 3") && summary.contains("includes reasoning 2"));
            assert!(summary.contains("0 missing start  ·  1 completion only"));
            assert_eq!(turn["outcome"], "cancelled");
            assert_eq!(turn["basis"], "declared");
            assert_eq!(tools.len(), 1);
            assert!(tools[0]["start"].is_null());
        }
        snapshots.push((owner, head, answer));
    }
    // An export repeats the worker's conversation. Each of its turns counts for one invocation only.
    let worker = |turns: &[&str]| {
        let usage = r#"{"steps":1,"incomplete_steps":1,"steps_without_usage":0,"input_tokens":5,"output_tokens":null,"cache_read_input_tokens":null,"cache_creation_input_tokens":null,"reasoning_output_tokens":null,"known_usage":{"input_tokens":5,"output_tokens":null,"cache_read_input_tokens":null,"cache_creation_input_tokens":null,"reasoning_output_tokens":null},"reported_cost_usd":null,"provider_cost_usd":null}"#;
        let body: String = turns.iter().map(|turn| format!("{{\"type\":\"turn_start\",\"operation\":\"prompt\",\"turn\":\"{}\",\"usage\":{usage}}}\n{{\"type\":\"turn_end\",\"phase\":\"settled\"}}\n", turn.repeat(64))).collect();
        format!("{{\"type\":\"itl-offline-stream\",\"version\":1,\"client\":\"pi\",\"turns\":{},\"checkpoint\":\"{}\",\"sha256\":\"{}\"}}\n{body}",
                turns.len(), "0".repeat(64), itl_engine::journal::sha256_hex(body.as_bytes()))
    };
    let ids = [0; 2].map(|_| read(&repo, &["id"]).trim().to_owned());
    for id in &ids { good(itl(&repo, &["run", "--once", id, "--", "true"]).output().unwrap()); }
    let import = |i: usize, turns: &[&str]| send(&["events", "import-pi", &ids[i], "--checkpoints"], &worker(turns));
    assert!(good(import(0, &["a", "b"])).contains("3 new events"));
    assert!(good(import(0, &["a", "b"])).contains("0 new events"));
    for (i, turns) in [(0, &["a", "b", "c"][..]), (1, &["a", "b", "c"]), (1, &["b"])] {
        let refused = import(i, turns);
        assert!(!refused.status.success() && String::from_utf8_lossy(&refused.stderr).contains("--last-turn"));
    }
    assert!(good(import(1, &["c"])).contains("2 new events"));
    let turns = ids.each_ref().map(|id| {
        let doc: serde_json::Value = serde_json::from_str(&read(&repo, &["show", id, "--tools", "--json"])).unwrap();
        doc["invocations"][0]["turns"].as_array().unwrap().len()
    });
    assert_eq!(turns, [2, 1]);
    let partial = read(&repo,&["show",&ids[0],"--tool-summary"]);
    assert!(partial.contains("2/2 turns  ·  2 steps, 2 incomplete, 0 without usage"));
    assert!(partial.contains("fresh input 10  ·  cache writes ?  ·  cache reads ?  ·  output ?"));
    // A partial step and a step without usage leave known subtotals.
    // Output already includes the reasoning from the first step.
    let incomplete = oc.replace(r#"{"type":"error","sessionID""#, r#"{"type":"step_finish","sessionID":"private-session","part":{"sessionID":"private-session","type":"step-finish","messageID":"b","tokens":{"input":7,"cache":{"read":0}}}}
{"type":"step_finish","sessionID":"private-session","part":{"sessionID":"private-session","type":"step-finish","messageID":"c"}}
{"type":"error","sessionID""#);
    let key = read(&repo, &["id"]);
    good(send(&["run","--once",key.trim(),"--tools","opencode","--","cat"], &incomplete));
    let partial = read(&repo,&["show",key.trim(),"--tool-summary"]);
    assert!(partial.contains("3 steps, 2 incomplete, 1 without usage"), "{partial}");
    for field in ["fresh input ? (17 known", "output ? (7 known", "includes reasoning ? (2 known",
                  "cache reads ? (3 known", "cache writes ? (4 known"] {
        assert!(partial.contains(field), "{partial}");
    }
    let dest = tmp.path().join("saved");
    fs::DirBuilder::new().mode(0o700).create(&dest).unwrap();
    let copy = read(&repo, &["snapshot", dest.to_str().unwrap()]);
    for (_, (_, bytes)) in snapshot(Path::new(copy.trim())) {
        assert!(!bytes.windows(8).any(|w| w == b"private-"));
        assert!(!bytes.windows(marker.len()).any(|w| w == marker.as_bytes()));
    }
    for (owner, head, answer) in snapshots {
        let offline = good(itl(tmp.path(), &["show", &owner, "--tools", "--json", "--at", head.trim(),
            "--offline", copy.trim()]).env("PATH", "").output().unwrap());
        assert_eq!(offline, answer);
    }
}

#[test]
fn an_exported_reader_explains_the_turns_of_two_clients_and_a_cut_trace_without_a_project() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let tmp = TempDir::new().unwrap();
    good(itl(tmp.path(), &["python", "--turns", "."]).output().unwrap());
    let traces = Path::new(env!("CARGO_MANIFEST_DIR")).join("../python/turns");
    let explain = |name: &str| -> serde_json::Value {
        fs::copy(traces.join(name), tmp.path().join(name)).unwrap();
        let mut reader = command(tmp.path(), "/usr/bin/python3");
        serde_json::from_str(&good(reader.args(["-I", "-S", "-B", "itl_turns.py", name, "--json"]).output().unwrap())).unwrap()
    };
    for client in ["codex", "agy"] {
        let report = explain(&format!("{client}.jsonl"));
        let ends: Vec<_> = report["attempts"].as_array().unwrap().iter().map(|a| a["end"].as_str().unwrap()).collect();
        assert_eq!(ends, ["confirmed", "interrupted", "confirmed"]);
        assert_eq!(report["attempts"][1]["client"], client);
        assert_eq!(report["used"]["tokens"]["input"], 3500);
        assert_eq!(report["gaps"].as_array().unwrap().len(), 0);
    }
    let cut = explain("cut.jsonl");
    assert_eq!(cut["attempts"][1]["end"], "open");
    assert_eq!(cut["used"]["complete"], false);
}
#[test]
fn minimal_distribution_exercises_list_explain_selection_replay_and_missing_provider() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let tmp = TempDir::new().unwrap();
    let dist_bin = tmp.path().join("dist/bin");
    let dist_py = tmp.path().join("dist/python");
    let dist_cases = tmp.path().join("dist/cases");
    let repo = tmp.path().join("external");
    for dir in [&dist_bin, &dist_py, &dist_cases, &repo] {
        fs::create_dir_all(dir).unwrap();
    }
    git(&repo, &["init", "-q", "-b", "main"]);
    let binary = dist_bin.join("itl");
    good(command(&repo, "cp").arg(env!("CARGO_BIN_EXE_itl")).arg(&binary).output().unwrap());
    let cli = |args: &[&str]| command(&repo, binary.to_str().unwrap()).args(args).output().unwrap();
    good(cli(&["python", "--plugins", dist_py.to_str().unwrap()]));
    assert!(dist_py.join("itl_plugins.py").is_file());
    fs::write(dist_cases.join("contract_cases.py"), r#"
def problems(evaluate):
    out = evaluate({"committed": False, "response": "none", "unwatched": 0}, {"limit": 2})
    return [] if out == {"decision": "stop", "basis": "timeout", "unwatched": 1, "disposition": "attention"} else [f"bad: {out!r}"]
"#).unwrap();
    for (path, text) in [
        (".itl/project.toml", "schema = \"itl-project/v1\"\n[projects.demo]\n"),
        (".itl/plugins.toml", r#"schema = "itl-plugins/v1"
[interfaces."cycle-decision/v1"]
contract = "contracts/cycle-decision.toml"
[providers."demo.cycle"]
manifest = "providers/component.toml"
[projects.demo]
bindings = { "cycle-decision/v1" = "demo.cycle" }
[projects.demo.defaults."cycle-decision/v1"]
limit = 2
"#),
        ("contracts/cycle-decision.toml", r#"schema = "itl-interface/v1"
id = "cycle-decision/v1"
summary = "Cycle decision contract."
operations = ["evaluate"]
[settings.limit]
type = "integer"
summary = "Consecutive unanswered cycles."
default = 3
minimum = 1
"#),
        ("providers/component.toml", r#"schema = "itl-component/v1"
id = "demo.cycle"
version = "1.0.0"
owner = "demo"
provides = ["cycle-decision/v1"]
public = ["rule.evaluate"]
effects = ["read-observations"]
"#),
        ("providers/rule.py", r#"
def evaluate(obs, pol):
    unwatched = obs["unwatched"] + 1
    if not obs["committed"]:
        return {"decision": "stop", "basis": "timeout", "unwatched": unwatched, "disposition": "attention"}
    end = unwatched >= pol["limit"]
    return {"decision": "stop" if end else "continue", "basis": "timeout", "unwatched": unwatched, "disposition": "end" if end else "continue"}
"#),
    ] {
        fs::create_dir_all(repo.join(path).parent().unwrap()).unwrap();
        fs::write(repo.join(path), text).unwrap();
    }
    let listed = good(cli(&["plugins", "list"]));
    assert!(listed.contains("demo.cycle"), "{listed}");
    assert!(good(cli(&["plugins", "check"])).contains("problems 0"));
    let explained_raw = good(cli(&["plugins", "explain", "--interface", "cycle-decision/v1", "--project", "demo", "--json"]));
    let explained: serde_json::Value = serde_json::from_str(&explained_raw).unwrap();
    assert_eq!(explained["id"], "demo.cycle");
    assert_eq!(explained["settings"]["limit"]["value"], 2);
    assert_eq!(explained["settings"]["limit"]["source"], "project");

    let saved_file = tmp.path().join("saved-call.json");
    let run_script = r#"
import importlib.util, json, sys
from pathlib import Path

dist_py, dist_cases, repo, saved_file = sys.argv[1:]
sys.path.insert(0, dist_py)
import itl_plugins
assert "contract_cases" not in sys.modules

def load_rule():
    spec = importlib.util.spec_from_file_location("demo_rule", Path(repo) / "providers/rule.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return {"evaluate": mod.evaluate}

impls = {"demo.cycle": itl_plugins.Implementation(load_rule, ("providers/rule.py",))}
catalog = itl_plugins.load(repo)
assert catalog.check()["problems"] == []
chosen = catalog.attach(impls, interface="cycle-decision/v1", project="demo")
obs = {"committed": True, "response": "none", "unwatched": 1}
(Path(repo) / "inputs").mkdir(exist_ok=True)
(Path(repo) / "inputs/observation.json").write_text(json.dumps(obs, sort_keys=True))
answer = chosen.operations["evaluate"](obs, chosen.settings)
assert answer == {"decision": "stop", "basis": "timeout", "unwatched": 2, "disposition": "end"}
saved = json.loads(json.dumps(itl_plugins.record(
    repo, chosen, {"obs": "inputs/observation.json"},
    inputs=itl_plugins.digests(repo, ["inputs/observation.json"]),
    result=answer,
)))
Path(saved_file).write_text(json.dumps(saved))
again = itl_plugins.replay(repo, saved, impls, interface="cycle-decision/v1")
assert itl_plugins.fingerprint(again.operations["evaluate"](json.loads((Path(repo) / "inputs/observation.json").read_text()), again.settings)) == saved["result"]

sys.path.insert(0, dist_cases)
import contract_cases
assert contract_cases.problems(chosen.operations["evaluate"]) == []
"#;
    good(command(&repo, "/usr/bin/python3")
        .args(["-I", "-S", "-B", "-c", run_script])
        .args([&dist_py, &dist_cases, &repo, &saved_file])
        .output().unwrap());

    // Remove the provider and verify both CLI and library diagnostics without loading anything.
    fs::remove_file(repo.join("providers/rule.py")).unwrap();
    fs::remove_file(repo.join("providers/component.toml")).unwrap();
    let bad_check = cli(&["plugins", "check"]);
    assert!(!bad_check.status.success(), "{bad_check:?}");
    let bad_check_text = String::from_utf8_lossy(&bad_check.stdout) + String::from_utf8_lossy(&bad_check.stderr);
    assert!(bad_check_text.contains("providers/component.toml"), "{bad_check_text}");
    let bad_explain = cli(&["plugins", "explain", "--interface", "cycle-decision/v1", "--project", "demo", "--json"]);
    assert!(!bad_explain.status.success(), "{bad_explain:?}");
    let bad_doc: serde_json::Value = serde_json::from_slice(&bad_explain.stdout).unwrap();
    assert!(bad_doc["problems"].as_array().unwrap().iter().any(|p| p.as_str().unwrap().contains("providers/component.toml")), "{bad_doc}");

    let removed_script = r#"
import json, sys
from pathlib import Path

dist_py, repo, saved_file = sys.argv[1:]
sys.path.insert(0, dist_py)
import itl_plugins

saved = json.loads(Path(saved_file).read_text())
loaded = []
impls = {"demo.cycle": itl_plugins.Implementation(lambda: loaded.append(1), ("providers/rule.py",))}
gaps = itl_plugins.inspect(repo, saved, impls, interface="cycle-decision/v1")["gaps"]
reasons = [row["reason"] for row in gaps]
assert any("providers/component.toml" in r for r in reasons), reasons
assert any("providers/rule.py" in r for r in reasons), reasons
try:
    itl_plugins.replay(repo, saved, impls, interface="cycle-decision/v1")
except itl_plugins.Gaps:
    assert not loaded
else:
    raise AssertionError("expected Gaps after removing provider")
"#;
    good(command(&repo, "/usr/bin/python3")
        .args(["-I", "-S", "-B", "-c", removed_script])
        .args([&dist_py, &repo, &saved_file])
        .output().unwrap());
    assert!(!tmp.path().join("state").exists());
}

// guards: esc-cd5613e600894d7ba14f1b24aa5d6eb3
#[test]
fn an_interrupted_session_export_never_exposes_a_partial_package() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    // Limit only the child. Try a returned write error and a signal that prevents cleanup.
    let script = r#"
import os, resource, signal, sys
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_FSIZE, (64, 64))
signal.signal(signal.SIGXFSZ, signal.SIG_IGN if sys.argv[2] == 'error' else signal.SIG_DFL)
os.execv(sys.argv[1], [sys.argv[1], 'python', '--sessions', '.'])
"#;
    for mode in ["error", "signal"] {
        let tmp = TempDir::new().unwrap();
        let here = tmp.path();
        let result = command(here, "/usr/bin/python3")
            .args(["-ISB", "-c", script, env!("CARGO_BIN_EXE_itl"), mode]).output().unwrap();
        if mode == "error" {
            assert_eq!(result.status.code(), Some(2), "{result:?}");
            assert!(snapshot(here).is_empty());
        } else {
            assert_eq!(result.status.signal(), Some(libc::SIGXFSZ), "{result:?}");
        }
        assert!(!here.join("itl_sessions").exists());
        read(here, &["python", "--sessions", "."]);
        assert!(here.join("itl_sessions/__init__.py").is_file());
    }
}

// guards: esc-9fa8c14ff6a5435f9ec727cee907fb8c
#[test]
fn exported_session_readers_work_without_a_checkout_hooks_or_a_provider() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let tmp = TempDir::new().unwrap();
    let here = tmp.path();
    assert!(read(here, &["python", "--help"]).contains("--sessions"));
    let export = ["python", "--sessions", "."];
    assert!(!itl(here, &export[..2]).output().unwrap().status.success());
    fs::write(here.join("itl_sessions.py"), "existing client").unwrap();
    assert!(!itl(here, &export).output().unwrap().status.success());
    assert!(!here.join("itl_sessions").exists());
    fs::remove_file(here.join("itl_sessions.py")).unwrap();
    for name in ["itl_sessions.py", "itl_sessions"] {
        symlink("missing", here.join(name)).unwrap();
        let blocked = itl(here, &export).output().unwrap();
        assert!(!blocked.status.success());
        assert!(String::from_utf8_lossy(&blocked.stderr).contains(&format!("{name} already exists")));
        assert_eq!(fs::read_link(here.join(name)).unwrap(), Path::new("missing"));
        fs::remove_file(here.join(name)).unwrap();
        assert!(snapshot(here).is_empty());
    }
    fs::create_dir(here.join("itl_sessions")).unwrap();
    assert!(!itl(here, &export).output().unwrap().status.success());
    fs::remove_dir(here.join("itl_sessions")).unwrap();

    read(here, &export);
    let before = snapshot(here);
    assert!(!itl(here, &export).output().unwrap().status.success());
    let script = r#"
import sys
sys.path.insert(0, '.')
from itl_sessions import claude, codex, compare, read_jsonl
assert not any(n == 'factory' or n.startswith('factory.') for n in sys.modules)
import json
scope = dict(stream='worktree-a', generation=1, policy='trial')
meta = dict(type='session_meta', payload=dict(id='trial-session'))
item = dict(type='CommandExecution', id='trial-call', exit_code=7)
effect = dict(type='event_msg', payload=dict(type='item_completed', item=item))
lines = b''.join(json.dumps(row).encode() + b'\n' for row in [meta, effect])
start = read_jsonl('codex', 'trial-session', lines[:-1], **scope)
assert start.pending_bytes and not start.snapshot.observations
end = read_jsonl('codex', 'trial-session', lines, previous=start, **scope)
assert end.snapshot == codex('trial-session', [meta, effect])
assert compare(end.snapshot)['counts'] == {'native-only': 1}
hook = dict(tool='command_execution', start='d3b67c6f0e24e9eca51e6ca0de0dcf44',
            finish='502fe0741e506116073089f937615303', status=None)
turn = dict(basis='hooks', source='hook/codex', tools=[hook])
report = dict(schema='itl-tools/v1', session='8775a70aaa849c89673ba03e67fc083d', head='1'*64,
              invocations=[dict(id='2'*32, gap=False, turns=[turn])])
tool, = compare(end.snapshot, report)['tools']
assert tool['state'] == 'partial' and tool['native'][0]['exit'] == 7
block = dict(type='tool_use', id='trial-call', name='Read')
row = dict(type='assistant', sessionId='trial-session', message=dict(content=[block]))
assert claude('trial-session', [row]).observations[0].tool == 'file_read'
"#;
    good(command(here, "/usr/bin/python3").args(["-ISB", "-c", script]).env("PATH", "").output().unwrap());
    // Run the same consumer as the source test, with only this export and
    // the standard library. Import the package first in a fresh interpreter.
    let consumer = concat!(
        "import sys\nsys.path.insert(0, '.')\n",
        include_str!("../../python/test_session_package.py"),
        "\nassert not {'factory', 'build', 'core'} & sys.modules.keys()\nunittest.main()\n",
    );
    good(command(here, "/usr/bin/python3").args(["-ISB", "-c", consumer])
         .env("PATH", "").env("TMPDIR", here).output().unwrap());
    assert_eq!(snapshot(here), before);
}
