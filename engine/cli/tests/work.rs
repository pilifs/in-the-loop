//! Shared work through the exact binary, with its Python client.
use std::process::Command;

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
    for (args, kept) in [
        (["write", "--kills", "--fails"].as_slice(), true), (&["init", "rebuild", "restore"], true), (&["write", "--ignore-syncs"], false),
        (&["checkout/first", "checkout/append"], true), (&["checkout/append", "--ignore-syncs"], false),
    ] {
        let done = Command::new("python3").args(["-E", "-s", "-B", "../tools/power_cut.py", env!("CARGO_BIN_EXE_itl"), "--tries", "1"]).args(args)
            .output().expect("run power_cut.py");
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
