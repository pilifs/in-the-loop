//! Questions that the checker answers of one image alone, on a machine whose default Java is another.
//!
//! The checker reads the JDK of its own process, and the JVM beside it is that process's `java`. So a test with such a
//! question runs once more, alone, in a process whose Java is the image, and takes that run's answer. A test that only
//! left the question out would pass without having asked it (`esc-1774fe349dca4d4481cd7a93d0ac09cd`).

use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

const IMAGE: &str = "Temurin-21.0.13+9";
const HOME: &str = ".sdkman/candidates/java/21.0.13.0+9-tem";
const SKIP: &str = "JVMCONTRACT_SKIP_MISSING_TOOLS";

/// Set in a process that [`here`] started.
pub const STARTED: &str = "JVMCONTRACT_TEST_UNDER_21";

/// Whether this process has the image with its tools. If it has not, TEST, the test that asks, has passed under the
/// image in a process of its own, or this fails. It fails as well where the image is missing. With
/// `JVMCONTRACT_SKIP_MISSING_TOOLS=1` it says that the questions were skipped instead.
pub fn here(test: &str) -> bool {
    // The checker looks at JAVA_HOME first, and a test starts the tools on the PATH.
    let home = std::env::var_os("JAVA_HOME").map(|home| PathBuf::from(home).join("bin/java"));
    if is_the_image(Path::new("java")) && home.is_none_or(|java| is_the_image(&java)) && runs("javac") && runs("jar") {
        return true;
    }
    assert!(std::env::var_os(STARTED).is_none(), "the process started for {IMAGE} has another Java, or not all its tools");
    let jdk = std::env::var_os("HOME").map(|home| PathBuf::from(home).join(HOME))
        .filter(|jdk| ["java", "javac", "jar"].iter().all(|tool| jdk.join("bin").join(tool).is_file()));
    let Some(jdk) = jdk else {
        let reason = format!("{test} needs {IMAGE} with javac and jar, as the default Java or in $HOME/{HOME}");
        assert!(std::env::var(SKIP).is_ok_and(|v| v == "1"), "{reason}");
        // Not `eprintln!`, which the test harness keeps to itself where the test passes.
        writeln!(std::io::stderr(), "skipped: what is asked under Java 21, because {reason}").unwrap();
        return false;
    };
    let path = std::env::var_os("PATH").unwrap_or_default();
    let path = std::env::join_paths(std::iter::once(jdk.join("bin")).chain(std::env::split_paths(&path))).unwrap();
    // Nothing may be skipped there: what that process says is heard only where it fails.
    let started = Command::new(std::env::current_exe().unwrap()).args(["--exact", test, "--nocapture"])
        .env("JAVA_HOME", &jdk).env("PATH", path).env(STARTED, "1").env_remove(SKIP)
        .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let files = files_of(started.id());
    let ran = started.wait_with_output().unwrap();
    let said = format!("{}{}", String::from_utf8_lossy(&ran.stdout), String::from_utf8_lossy(&ran.stderr));
    assert!(ran.status.success() && said.contains("test result: ok. 1 passed"), "{test} under {}:\n{said}", jdk.display());
    let _ = std::fs::remove_dir_all(files);
    false
}

/// Where a test keeps its files: cargo's folder for them. A process that [`here`] started has one of its own, because
/// the others are using theirs at the same time, with classes from another compiler. It stays where the test failed.
pub fn tmp() -> PathBuf {
    match std::env::var_os(STARTED) {
        Some(_) => files_of(std::process::id()),
        None => PathBuf::from(env!("CARGO_TARGET_TMPDIR")),
    }
}

fn files_of(process: u32) -> PathBuf {
    PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join(format!("under-java-21-{process}"))
}

fn is_the_image(java: &Path) -> bool {
    Command::new(java).arg("-version").output()
        .is_ok_and(|said| said.status.success() && String::from_utf8_lossy(&said.stderr).contains(IMAGE))
}

fn runs(tool: &str) -> bool {
    Command::new(tool).arg("--version").output().is_ok_and(|said| said.status.success())
}
