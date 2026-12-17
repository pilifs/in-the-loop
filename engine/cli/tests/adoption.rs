//! An ordinary project outside this checkout. No live agents or user Git config.
use std::{
    collections::BTreeMap, fs, io::{BufRead, BufReader, Write},
    os::unix::{fs::{symlink, PermissionsExt}, process::ExitStatusExt},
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
    fs::write(path, format!("#!/bin/sh\n{body}\n")).unwrap();
    fs::set_permissions(path, fs::Permissions::from_mode(0o700)).unwrap();
}

fn dirty() -> (TempDir, PathBuf) {
    let tmp = tempfile::tempdir().unwrap();
    let repo = tmp.path().join("existing project");
    fs::create_dir(&repo).unwrap();
    git(&repo, &["init", "-q", "-b", "main"]);
    let mut import = command(&repo, "git").args(["fast-import", "--quiet"])
        .stdin(Stdio::piped()).spawn().unwrap();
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
    fs::copy(env!("CARGO_BIN_EXE_itl"), &binary).unwrap();
    let cli = |args: &[&str]| good(command(&repo, binary.to_str().unwrap()).args(args).output().unwrap());
    assert!(cli(&["log"]).contains("no session evidence"));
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
    assert!(why.contains(&one) && why.contains(&two) && why.contains("Operator assertion"));
    cli(&["withdraw", &assertion]);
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
fn recording_reconciles_an_identical_lost_reply_before_accepting_more_work() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use itl_engine::journal::{history, Head};
    use itl_standard::Archive;
    let (_tmp, repo) = dirty();
    let session_id = session(&itl(&repo, &["run", "--", "true"]).output().unwrap());
    let dir = PathBuf::from(read(&repo, &["path"]).trim());
    let tip = dir.join("tip");
    let before: serde_json::Value = serde_json::from_slice(&fs::read(&tip).unwrap()).unwrap();
    read(&repo, &["link", &session_id]);
    let after: serde_json::Value = serde_json::from_slice(&fs::read(&tip).unwrap()).unwrap();
    let pin: Head = serde_json::from_value(after["head"].clone()).unwrap();
    let identity = Archive::identity(dir.file_name().unwrap().to_str().unwrap());
    let saved = history(fs::File::open(dir.join("events")).unwrap(), identity, Archive, &pin).unwrap();
    let pending = saved.groups().last().unwrap().0;
    let intent = serde_json::json!({"head": before["head"], "pending": pending});
    fs::write(&tip, serde_json::to_vec(&intent).unwrap()).unwrap();
    assert!(!itl(&repo, &["replay"]).output().unwrap().status.success());
    assert!(read(&repo, &["link", &session_id]).contains("existing assertion"));
    assert_eq!(serde_json::from_slice::<serde_json::Value>(&fs::read(&tip).unwrap()).unwrap(), after);
    assert_eq!(read(&repo, &["why"]).matches("Operator assertion").count(), 1);
}
