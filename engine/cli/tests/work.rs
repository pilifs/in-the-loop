//! Shared work through the exact binary, with its Python client.
use std::process::{Command, Stdio};

#[test]
fn checkouts_share_work_and_every_failure_stops_the_caller() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let status = Command::new("python3").args(["-E", "-s", "-B", "../python/check_work.py", env!("CARGO_BIN_EXE_itl")])
        .status().expect("run Python client");
    assert!(status.success());
}

/// The control acts as if no sync had done anything. Finding nothing then
/// would mean that the tool sees nothing.
#[test]
#[cfg(target_os = "linux")]
fn a_power_cut_takes_nothing_that_was_confirmed() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let cuts: [(&[&str], bool); 8] = [
        (&["write", "--kills", "--fails"], true), (&["init", "rebuild", "restore"], true), (&["write", "--ignore-syncs"], false),
        (&["checkout/first", "checkout/append"], true), (&["one-file/append", "one-file/upgrade", "one-file/downgrade"], true),
        (&["packed/again"], true), (&["pack-write", "--fails"], true),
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

/// Every answer has to be right, also if whoever wrote it for others is killed,
/// and while somebody compresses the history.
#[test]
#[cfg(target_os = "linux")]
fn a_crowd_of_programs_hears_what_became_of_each_event() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    // Syncs cost nothing in memory, so that there are many answers in a short time.
    let folder = ["/dev/shm", "/tmp"].into_iter().find(|folder| std::path::Path::new(folder).is_dir()).unwrap();
    let crowds = [&["1"][..], &["2", "--pack"]].map(|format| Command::new("python3")
        .args(["-E", "-s", "-B", "../tools/crowd.py", env!("CARGO_BIN_EXE_itl"), "8", "--seconds", "2", "--kill", "30", "--folder", folder, "--format"]).args(format)
        .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().expect("run crowd.py"));
    for crowd in crowds {
        let done = crowd.wait_with_output().unwrap();
        let said = format!("{}{}", String::from_utf8_lossy(&done.stdout), String::from_utf8_lossy(&done.stderr));
        assert!(done.status.success(), "{said}");
        let report: serde_json::Value = serde_json::from_slice(&done.stdout).unwrap();
        assert!(report["answered"].as_u64().unwrap() > 0 && report["killed"].as_u64().unwrap() > 0, "{said}");
    }
}
