//! Shared work through the exact binary, with its Python client.
use std::{process::{Command, Stdio}, time::{Duration, Instant}};

#[test]
fn checkouts_share_work_and_every_failure_stops_the_caller() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let status = Command::new("python3").args(["-E", "-s", "-B", "../python/check_work.py", env!("CARGO_BIN_EXE_itl")])
        .status().expect("run Python client");
    assert!(status.success());
}

// guards: esc-847a50f0cd5d484cba3e21677b4e5454
#[test]
fn why_can_find_a_full_commit_only_the_shared_journal_knows() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use std::{fs, io::Write};
    use serde_json::{json, Value};

    let home = tempfile::tempdir().unwrap();
    let root = home.path().join("checkout");
    fs::create_dir_all(root.join(".itl/events")).unwrap();
    let command = |bin: &str, args: &[&str]| {
        let mut run = Command::new(bin);
        run.current_dir(&root).env_clear().env("HOME", home.path()).env("PATH", "/usr/bin:/bin")
            .env("GIT_CONFIG_NOSYSTEM", "1").args(args);
        run
    };
    let cli = env!("CARGO_BIN_EXE_itl");
    let ask = |args: &[&str], ok: bool| {
        let answer = command(cli, args).output().unwrap();
        assert_eq!(answer.status.success(), ok, "{args:?} {answer:?}");
        answer
    };
    assert!(command("git", &["init", "-q", "--template="]).status().unwrap().success());
    let id = "c".repeat(40);
    ask(&["why", &id], false);
    ask(&["work", "init"], true);
    fs::write(root.join(".itl/events/landing.toml"), r#"
schema = "itl-events/v1"
[Prepared]
version = 1
role = "input"
facts = { candidate = "git" }
keys = { commit = "candidate" }
[CommitLanded]
version = 1
role = "outcome"
facts = { line = "git" }
keys = { commit = "line" }
"#).unwrap();
    ask(&["work", "kinds", "update", "--by", "person"], true);
    let request = json!({"id":"observe","by":{"kind":"service","id":"writer","known":"process"},
        "changes":[{"record":{"id":"prepare","kind":"Prepared","version":1,"item":"item","inputs":[],
            "actor":{"kind":"unknown"},"data":{"candidate":"d".repeat(40)}}},
            {"record":{"id":"land","kind":"CommitLanded","version":1,"item":"item","inputs":["prepare"],
            "actor":{"kind":"unknown"},"data":{"line":id}}}]});
    let mut child = command(cli, &["work", "apply"]).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    child.stdin.take().unwrap().write_all(request.to_string().as_bytes()).unwrap();
    assert!(child.wait().unwrap().success());

    let text = ask(&["why", &id], true);
    assert!(String::from_utf8_lossy(&text.stdout).contains("itl work show prepare"));
    assert!(String::from_utf8_lossy(&text.stdout).contains("itl work show land"));
    assert!(String::from_utf8_lossy(&text.stderr).contains("local revision unavailable"));
    let report: Value = serde_json::from_slice(&ask(&["why", &id, "--json"], true).stdout).unwrap();
    assert_eq!(report["commit"], id);
    assert_eq!(report["shared"]["events"][0]["event"]["id"], "prepare");
    let v2 = ask(&["why", &id, "--json=v2"], true).stdout;
    let snapshot: Value = serde_json::from_slice(&v2).unwrap();
    // A missing Git object leaves the local facts explicitly unknown.
    assert_eq!(snapshot.get("git"), Some(&Value::Null));
    assert_eq!(snapshot["landings"][0]["shared"]["id"], "prepare");
    assert_eq!(snapshot["landings"][1]["shared"]["id"], "land");
    assert_eq!(snapshot["landings"][1]["shared"]["in"], snapshot["snapshot"]["shared"]["id"]);
    assert!(snapshot["gaps"].as_array().unwrap().iter().any(|gap|
        gap["scope"] == "git" && gap["id"] == id && gap["reason"] == "object-unavailable"), "{snapshot}");
    fs::write(root.join("saved.json"), &v2).unwrap();
    assert_eq!(ask(&["why", &id, "--as-of", "saved.json"], true).stdout, v2);
    ask(&["why", &id[..12]], false);
    ask(&["why", &id[..12], "--json=v2"], false);
    ask(&["why", &"b".repeat(40), "--json=v2"], false);
    ask(&["why", &"b".repeat(40), "--json"], false);
    ask(&["events", "--commit", &id], false);
    ask(&["run", "--", "true"], true);
    let head = String::from_utf8(ask(&["impact", "--head"], true).stdout).unwrap();
    let past = ask(&["why", &id, "--json", "--at", head.trim()], true);
    assert!(serde_json::from_slice::<Value>(&past.stdout).unwrap().get("shared").is_none());

    // A broken local detail must preserve its own diagnostic whether or
    // not this checkout ever observed the now unavailable commit.
    assert!(command("git", &["-c", "user.name=A", "-c", "user.email=a@example.invalid",
        "commit", "-q", "--allow-empty", "-m", "local"]).status().unwrap().success());
    let original = String::from_utf8(command("git", &["rev-parse", "HEAD"]).output().unwrap().stdout).unwrap();
    let local = original.trim();
    ask(&["run", "--label", "local", "--", "true"], true);
    let dir = String::from_utf8(ask(&["path"], true).stdout).unwrap();
    let detail = fs::read_dir(dir.trim()).unwrap().flatten().find(|f| f.file_name().to_string_lossy().starts_with("data-")).unwrap();
    fs::rename(root.join(".git/objects").join(&local[..2]).join(&local[2..]), home.path().join("held")).unwrap();
    ask(&["why", local, "--json"], true);
    fs::remove_file(detail.path()).unwrap();
    for target in [&*id, local] {
        let failure = ask(&["why", target, "--json"], false);
        let error = String::from_utf8_lossy(&failure.stderr);
        assert!(failure.stdout.is_empty() && error.contains("missing extension payload")
                && !error.contains("showing recorded history"), "{error}");
    }
}

/// Syncs cost nothing in memory, so that much happens in a short time.
fn memory() -> &'static str { ["/dev/shm", "/tmp"].into_iter().find(|folder| std::path::Path::new(folder).is_dir()).unwrap() }

/// The control acts as if no sync had done anything. Finding nothing then
/// would mean that the tool sees nothing.
#[test]
#[cfg(target_os = "linux")]
fn a_power_cut_takes_nothing_that_was_confirmed() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let cuts: [(&[&str], bool); 8] = [
        (&["write", "--kills", "--fails"], true), (&["init", "rebuild", "restore"], true), (&["write", "--ignore-syncs"], false),
        (&["checkout/first", "checkout/append"], true), (&["one-file/append", "one-file/downgrade"], true),
        // Each begins with a run without trouble. After that nobody finishes what was interrupted, and an ordinary write comes next.
        (&["one-file/upgrade", "--kills", "--leave"], true), (&["packed/again", "--fails", "--leave"], true),
        (&["checkout/append", "one-file/append", "--ignore-syncs"], false),
    ];
    let start = |args| Command::new("python3").args(["-E", "-s", "-B", "../tools/power_cut.py", env!("CARGO_BIN_EXE_itl"), "--tries", "1", "--threads", "6"])
        .args(args).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().expect("run power_cut.py");
    for ((args, kept), done) in cuts.map(|(args, kept)| ((args, kept), start(args))) {
        let done = done.wait_with_output().unwrap();
        let said = String::from_utf8_lossy(&done.stdout);
        let scenarios: Vec<_> = args.iter().copied().take_while(|arg| !arg.starts_with("--")).collect();
        let reports: Vec<serde_json::Value> = said.lines().map(serde_json::from_str).collect::<Result<_, _>>().unwrap();
        assert_eq!(done.status.code(), Some(if kept { 0 } else { 1 }), "{args:?}: {said}{}", String::from_utf8_lossy(&done.stderr));
        assert_eq!(reports.len(), scenarios.len(), "{args:?}: {said}{}", String::from_utf8_lossy(&done.stderr));
        for (scenario, report) in scenarios.into_iter().zip(reports) {
            assert_eq!(report["scenario"], scenario);
            assert!(report["disks"].as_u64().unwrap() > 0);
            if args.contains(&"--kills") { assert!(report["kills"].as_u64().unwrap() > 0); }
            if args.contains(&"--fails") { assert!(report["fails"].as_u64().unwrap() > 0); }
            // A setup failure is not evidence that ignoring syncs loses data.
            assert_eq!(report["lost"].as_u64().unwrap() == 0, kept, "{report}");
        }
    }
}

/// Nothing else would ever free that memory.
#[test]
#[cfg(target_os = "linux")]
fn a_simulator_that_is_stopped_takes_its_disks_with_it() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    // The first one works in several processes, the second in several threads.
    for scenario in ["one-file/append", "write"] {
        let folder = tempfile::tempdir_in(memory()).unwrap();
        let run = Command::new("python3").args(["-E", "-s", "-B", "../tools/power_cut.py", env!("CARGO_BIN_EXE_itl"), scenario, "--kills", "--threads", "3", "--folder"])
            .arg(folder.path()).stdout(Stdio::null()).stderr(Stdio::piped()).spawn().expect("run power_cut.py");
        let (start, at_work) = (Instant::now(), || !Command::new("find").arg(folder.path()).args(["-name", "log-KILL-1"]).output().unwrap().stdout.is_empty());
        while !at_work() {
            assert!(start.elapsed() < Duration::from_secs(60), "{scenario} does not begin");
            std::thread::sleep(Duration::from_millis(20));
        }
        assert!(Command::new("kill").arg(run.id().to_string()).status().unwrap().success());
        let done = run.wait_with_output().unwrap();
        assert_eq!((done.status.code(), String::from_utf8_lossy(&done.stderr).as_ref()), (Some(143), ""), "{scenario}");
        assert_eq!(std::fs::read_dir(folder.path()).unwrap().count(), 0, "{scenario}");
    }
}

/// Every answer has to be right, also if whoever wrote it for others is killed,
/// and while somebody compresses the history.
#[test]
#[cfg(target_os = "linux")]
fn a_crowd_of_programs_hears_what_became_of_each_event() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let crowds = [&["1"][..], &["2", "--pack"]].map(|format| Command::new("python3")
        .args(["-E", "-s", "-B", "../tools/crowd.py", env!("CARGO_BIN_EXE_itl"), "8", "--seconds", "2", "--kill", "30", "--folder", memory(), "--format"]).args(format)
        .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().expect("run crowd.py"));
    for crowd in crowds {
        let done = crowd.wait_with_output().unwrap();
        let said = format!("{}{}", String::from_utf8_lossy(&done.stdout), String::from_utf8_lossy(&done.stderr));
        assert!(done.status.success(), "{said}");
        let report: serde_json::Value = serde_json::from_slice(&done.stdout).unwrap();
        assert!(report["answered"].as_u64().unwrap() > 0 && report["killed"].as_u64().unwrap() > 0, "{said}");
    }
}
