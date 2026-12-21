//! Shared work through the exact binary, with its Python client.
use std::process::Command;

#[test]
fn checkouts_share_work_and_every_failure_stops_the_caller() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let status = Command::new("python3").args(["-E", "-s", "-B", "../python/check_work.py", env!("CARGO_BIN_EXE_itl")])
        .status().expect("run Python client");
    assert!(status.success());
}
