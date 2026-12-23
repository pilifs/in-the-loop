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
    for (args, kept) in [(["write", "--kills"].as_slice(), true), (&["init", "rebuild", "restore"], true), (&["write", "--ignore-syncs"], false)] {
        let done = Command::new("python3").args(["-E", "-s", "-B", "../tools/power_cut.py", env!("CARGO_BIN_EXE_itl"), "--tries", "1"]).args(args)
            .output().expect("run power_cut.py");
        let said = String::from_utf8_lossy(&done.stdout);
        assert_eq!((done.status.success(), said.contains("\"lost\": 0")), (kept, kept), "{args:?}: {said}{}", String::from_utf8_lossy(&done.stderr));
    }
}
