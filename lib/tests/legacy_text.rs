//! Compare the symbolic byte slice with every CESU-8 surrogate on the selected JVM.
//! Some of the checker's models of the JDK's text and collections hold for one JDK alone. Those are asked under that JDK:
//! an atomic array of references under Temurin 21.0.13, literal replacement, form conversion and the views of
//! collections under Temurin 8u512.
use std::{path::Path, process::Command};

mod temurin_21;

/// The fixture, compiled by the Java of this process. Its `main` has tried on the JVM what holds there.
fn text_probe() -> tempfile::TempDir {
    let work = tempfile::tempdir().unwrap();
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/legacy-text/TextProbe.java");
    let compiled = Command::new("javac").current_dir(work.path())
        .args(["-parameters", "-proc:none", "-d", "."]).arg(fixture).output().unwrap();
    assert!(compiled.status.success(), "{}", String::from_utf8_lossy(&compiled.stderr));
    let jvm = Command::new("java").current_dir(work.path()).args(["-cp", ".", "TextProbe"]).output().unwrap();
    assert!(jvm.status.success(), "{}", String::from_utf8_lossy(&jvm.stderr));
    assert_eq!(jvm.stdout, b"2048\n");
    work
}

fn prove(work: &tempfile::TempDir, method: &str, guard: &str, post: &str, expected: &str) -> serde_json::Value {
    let result = Command::new(env!("CARGO_BIN_EXE_jvmcontract")).current_dir(work.path())
        .args(["prove", &format!("TextProbe#{method}"), "--classes", ".", "--engine", "native", "--gaps", "strict",
               "--assume", guard, "--assert", post, "--json"]).output().unwrap();
    let rows: serde_json::Value = serde_json::from_slice(&result.stdout)
        .unwrap_or_else(|_| panic!("{}", String::from_utf8_lossy(&result.stderr)));
    assert_eq!(rows[0]["verdict"], expected, "{method}: {}", rows[0]["problem"]);
    if expected == "verified" {
        assert_eq!(rows[0]["stated"]["vacuity"]["status"], "non-vacuous");
        assert_eq!(rows[0]["stated"]["bounds"]["complete"], true);
    }
    rows[0].clone()
}

/// Refused for the call of this method and for nothing else.
fn refuse(work: &tempfile::TempDir, method: &str, post: &str, call: &str) {
    let row = prove(work, method, "n == 0", post, "unverifiable");
    let problem = row["problem"].as_str().unwrap();
    assert!(problem.contains("met 1 gap,") && problem.contains(&format!("({call} at TextProbe.{method}:")), "{method}: {problem}");
}

#[test]
fn selected_jvm_and_native_agree_on_surrogate_groups() {
    jvmcontract::tool_tier!();
    prove(&text_probe(), "surrogate", "index >= 0 && index < 2048", "result", "verified");
}

#[test]
fn java_21_and_native_agree_on_an_exchange_in_an_atomic_array() {
    jvmcontract::tool_tier!();
    if !temurin_21::here("java_21_and_native_agree_on_an_exchange_in_an_atomic_array") {
        return;
    }
    let work = text_probe();
    prove(&work, "exchange", "index >= 0 && index < 2", "result", "verified");
    prove(&work, "exchange", "index == 1", "false", "violation");
    refuse(&work, "copied", "result", "java.util.concurrent.atomic.AtomicReferenceArray.<init>(java.lang.Object[])");
}

#[test]
fn java_8_and_native_agree_on_legacy_text_and_collections() {
    jvmcontract::tool_tier!();
    if !temurin_21::JAVA_8.here("java_8_and_native_agree_on_legacy_text_and_collections") {
        return;
    }
    let work = text_probe();
    prove(&work, "collections", "n == 0", "result", "verified");
    prove(&work, "form", "n == 0", "result", "verified");
    prove(&work, "form", "n == 0", "false", "violation");
    refuse(&work, "malformed", "result != null", "java.net.URLDecoder.decode(java.lang.String, java.lang.String)");
}

// guards: esc-1774fe349dca4d4481cd7a93d0ac09cd
#[test]
fn neither_java_is_left_out_without_a_word() {
    jvmcontract::tool_tier!();
    temurin_21::never_left_out_without_a_word(&["java_21_and_native_agree_on_an_exchange_in_an_atomic_array"]);
    temurin_21::JAVA_8.never_left_out_without_a_word(&["java_8_and_native_agree_on_legacy_text_and_collections"]);
}
