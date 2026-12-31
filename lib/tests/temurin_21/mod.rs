//! Questions that the checker answers of one image alone, on a machine whose default Java is another.
//!
//! The checker reads the JDK of its own process, and the JVM beside it is that process's `java`. So a test with such a
//! question runs once more, alone, in a process whose Java is the image, and takes that run's answer. A test that only
//! left the question out would pass without having asked it (`esc-1774fe349dca4d4481cd7a93d0ac09cd`).
//!
//! Nearly all such questions are for Java 21, and [`here`] asks for it. [`JAVA_8`] is the other image.

// Each file of tests uses its own part of this.
#![allow(dead_code)]

use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

const SKIP: &str = "JVMCONTRACT_SKIP_MISSING_TOOLS";

/// Set in a process that [`Image::here`] started, to the image it was started under.
pub const STARTED: &str = "JVMCONTRACT_TEST_UNDER";

/// One JDK image that models of the checker hold for.
pub struct Image {
    name: &'static str,
    /// What `java -version` says of this build and of no other.
    build: &'static str,
    /// Where it is under $HOME.
    home: &'static str,
    /// What a test needs beside `java`, each with the switch that asks for its version.
    tools: &'static [(&'static str, &'static str)],
}

const JAVA_21: Image = Image {
    name: "Java 21",
    build: "Temurin-21.0.13+9",
    home: ".sdkman/candidates/java/21.0.13.0+9-tem",
    tools: &[("javac", "--version"), ("jar", "--version")],
};

/// Its `javac` knows one dash only. Its `jar` has no such switch, and no test needs it.
pub const JAVA_8: Image = Image {
    name: "Java 8",
    build: "(Temurin)(build 1.8.0_512-b09)",
    home: ".sdkman/candidates/java/8.0.512.0+9-tem",
    tools: &[("javac", "-version")],
};

/// [`Image::here`] for Java 21.
pub fn here(test: &str) -> bool {
    JAVA_21.here(test)
}

/// [`Image::never_left_out_without_a_word`] for Java 21.
pub fn never_left_out_without_a_word(tests: &[&str]) {
    JAVA_21.never_left_out_without_a_word(tests);
}

impl Image {
    /// Whether this process has the image with its tools. If it has not, TEST, the test that asks, has passed under the
    /// image in a process of its own, or this fails. It fails as well where the image is missing. With
    /// `JVMCONTRACT_SKIP_MISSING_TOOLS=1` it says that the questions were skipped instead.
    ///
    /// A test asks for one image only. In a process started for another image this fails.
    pub fn here(&self, test: &str) -> bool {
        let Image { name, build, home, tools } = self;
        // The checker looks at JAVA_HOME first, and a test starts the tools on the PATH.
        let first = std::env::var_os("JAVA_HOME").map(|home| PathBuf::from(home).join("bin/java"));
        if self.is(Path::new("java")) && first.is_none_or(|java| self.is(&java)) && tools.iter().all(|(tool, version)| runs(tool, version)) {
            return true;
        }
        if let Ok(started) = std::env::var(STARTED) {
            panic!("the process started for {started} has another Java, or not all its tools: {test} needs {build}");
        }
        let jdk = std::env::var_os("HOME").map(|user| PathBuf::from(user).join(home))
            .filter(|jdk| tools.iter().map(|(tool, _)| *tool).chain(["java"]).all(|tool| jdk.join("bin").join(tool).is_file()));
        let Some(jdk) = jdk else {
            let tools: Vec<&str> = tools.iter().map(|(tool, _)| *tool).collect();
            let reason = format!("{test} needs {build} with {}, as the default Java or in $HOME/{home}", tools.join(" and "));
            assert!(std::env::var(SKIP).is_ok_and(|v| v == "1"), "{reason}");
            // Not `eprintln!`, which the test harness keeps to itself where the test passes.
            #[allow(clippy::explicit_write)]
            writeln!(std::io::stderr(), "skipped: what is asked under {name}, because {reason}").unwrap();
            return false;
        };
        let path = std::env::var_os("PATH").unwrap_or_default();
        let path = std::env::join_paths(std::iter::once(jdk.join("bin")).chain(std::env::split_paths(&path))).unwrap();
        // Nothing may be skipped there: what that process says is heard only where it fails.
        let started = Command::new(std::env::current_exe().unwrap()).args(["--exact", test, "--nocapture"])
            .env("JAVA_HOME", &jdk).env("PATH", path).env(STARTED, name).env_remove(SKIP)
            .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        let files = files_of(started.id());
        let ran = started.wait_with_output().unwrap();
        let said = format!("{}{}", String::from_utf8_lossy(&ran.stdout), String::from_utf8_lossy(&ran.stderr));
        assert!(ran.status.success() && said.contains("test result: ok. 1 passed"), "{test} under {}:\n{said}", jdk.display());
        let _ = std::fs::remove_dir_all(files);
        false
    }

    /// The control for TESTS, which begin with [`Image::here`]. Each starts alone where the image is missing and the default
    /// Java is another. It fails and names what it needs, and with the switch on it says that it was skipped.
    pub fn never_left_out_without_a_word(&self, tests: &[&str]) {
        let without = tempfile::tempdir().unwrap();
        jvmcontract::test_tier::program(&without.path().join("java"), "#!/bin/sh\necho another Java >&2\n");
        for test in tests {
            let needs = format!("{test} needs {}", self.build);
            for (skip, passes, says) in [("0", false, needs.clone()), ("1", true, format!("skipped: what is asked under {}, because {needs}", self.name))] {
                // Without `--nocapture`, so that a skip counts only if an ordinary run shows it.
                let ran = Command::new(std::env::current_exe().unwrap()).args(["--exact", test])
                    .env("PATH", without.path()).env("HOME", without.path()).env(SKIP, skip).env_remove("JAVA_HOME").env_remove(STARTED)
                    .output().unwrap();
                let said = format!("{}{}", String::from_utf8_lossy(&ran.stdout), String::from_utf8_lossy(&ran.stderr));
                assert!(ran.status.success() == passes && said.contains(&says), "{test} without {}, skip {skip}:\n{said}", self.name);
            }
        }
    }

    fn is(&self, java: &Path) -> bool {
        Command::new(java).arg("-version").output()
            .is_ok_and(|said| said.status.success() && String::from_utf8_lossy(&said.stderr).contains(self.build))
    }
}

/// Where a test keeps its files: cargo's folder for them. A process that [`Image::here`] started has one of its own, because
/// the others are using theirs at the same time, with classes from another compiler. It stays where the test failed.
pub fn tmp() -> PathBuf {
    match std::env::var_os(STARTED) {
        Some(_) => files_of(std::process::id()),
        None => PathBuf::from(env!("CARGO_TARGET_TMPDIR")),
    }
}

fn files_of(process: u32) -> PathBuf {
    PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join(format!("under-another-java-{process}"))
}

fn runs(tool: &str, version: &str) -> bool {
    Command::new(tool).arg(version).output().is_ok_and(|said| said.status.success())
}
