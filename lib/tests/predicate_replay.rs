//! Cross-language CLI check for `jvmcontract replay` and `(I)Z` `prove --batch-json` specialization.
use std::path::Path;
use std::process::Command;

#[test]
fn rust_cli_and_python_readers_agree_on_boolean_replay_and_interface_specialization() {
    jvmcontract::tool_tier!();
    let repo_root = Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap();
    let temp = tempfile::tempdir().unwrap();
    let output = Command::new("python3")
        .arg("-m")
        .arg("unittest")
        .arg("targets.test_proof_output.BatchEnvelopeAndBooleanPredicates.test_sparse_guard_negative_selectors_interface_specialization_and_live_replay")
        .current_dir(repo_root.join("examples/tools"))
        .env("JVMCONTRACT", env!("CARGO_BIN_EXE_jvmcontract"))
        .env("TMPDIR", temp.path())
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "stdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
    let err = String::from_utf8_lossy(&output.stderr);
    assert!(!err.contains("skipped"), "expected live CLI execution, got:\n{err}");
}
