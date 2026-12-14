//! Compare the symbolic byte slice with every CESU-8 surrogate on the selected JVM.
//! The additional literal replacement and form conversion calls are bound to Temurin 8u512.
use std::{path::Path, process::Command};

#[test]
fn selected_jvm_and_native_agree_on_surrogate_groups_and_legacy_text() {
    jvmcontract::tool_tier!();
    let work = tempfile::tempdir().unwrap();
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/legacy-text/TextProbe.java");
    let dir = work.path();
    let compiled = Command::new("javac").current_dir(dir)
        .args(["-parameters", "-proc:none", "-d", "."]).arg(fixture).output().unwrap();
    assert!(compiled.status.success(), "{}", String::from_utf8_lossy(&compiled.stderr));
    let jvm = Command::new("java").current_dir(dir).args(["-cp", ".", "TextProbe"]).output().unwrap();
    assert!(jvm.status.success(), "{}", String::from_utf8_lossy(&jvm.stderr));
    assert_eq!(jvm.stdout, b"2048\n");
    let prove = |target: &str, guard: &str, post: &str, expected: &str| {
        let result = Command::new(env!("CARGO_BIN_EXE_jvmcontract")).current_dir(dir)
            .args(["prove", target, "--classes", ".", "--engine", "native", "--gaps", "strict",
                   "--assume", guard, "--assert", post, "--json"]).output().unwrap();
        let rows: serde_json::Value = serde_json::from_slice(&result.stdout)
            .unwrap_or_else(|_| panic!("{}", String::from_utf8_lossy(&result.stderr)));
        assert_eq!(rows[0]["verdict"], expected, "{target}: {}", rows[0]["problem"]);
        if expected == "verified" {
            assert_eq!(rows[0]["stated"]["vacuity"]["status"], "non-vacuous");
            assert_eq!(rows[0]["stated"]["bounds"]["complete"], true);
        }
    };
    prove("TextProbe#surrogate", "index >= 0 && index < 2048", "result", "verified");
    let release = Command::new("java").arg("-version").output().unwrap();
    if String::from_utf8_lossy(&release.stderr).contains("21.0.13") {
        prove("TextProbe#exchange", "index >= 0 && index < 2", "result", "verified");
        prove("TextProbe#exchange", "index == 1", "false", "violation");
        prove("TextProbe#copied", "n == 0", "result", "unverifiable");
    }
    if String::from_utf8_lossy(&release.stderr).contains("1.8.0_512") {
        prove("TextProbe#collections", "n == 0", "result", "verified");
        prove("TextProbe#form", "n == 0", "result", "verified");
        prove("TextProbe#form", "n == 0", "false", "violation");
        prove("TextProbe#malformed", "n == 0", "result != null", "unverifiable");
    }
}
