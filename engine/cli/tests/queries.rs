//! Run the client against this exact binary. No installed package or shared library.
use std::process::Command;

#[test]
fn offline_client_checks_both_causes_at_joins_and_replays_a_narrower_plan() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let status = Command::new("python3").args(["-E", "-s", "-B", "../python/check_queries.py",
        env!("CARGO_BIN_EXE_itl")]).status().expect("run Python client");
    assert!(status.success());
}
