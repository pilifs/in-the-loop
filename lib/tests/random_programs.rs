//! Random small programs whose every answer a JVM has given, held against the own checker (`fixtures/random-programs/generate.py`).
//!
//! A false claim says that a program never returns a value which it does return, so no search may prove it; a refutation must name
//! an input that gives the value, and a true claim must not be refuted. Each is asked with paths merged from the start and with a
//! bound that most loops pass, which is where a state is joined, summarized or taken for a default. On 2026-12-24 a merge that
//! gave Java's default to whatever was missing from an object proved a false claim in nearly every set of 60 programs.
//!
//! The default is one small set with a program for each feature, in which that rule is wrong four times. For a longer search, over
//! every feature or a few:
//!
//! ```sh
//! RANDOM_PROGRAMS=100..140 RANDOM_COUNT=40 RANDOM_FEATURES=reader,stream,slot cargo test --release --test random_programs -- --nocapture
//! ```

use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::Duration;

use jvmcontract::bmc::{self, Options};
use jvmcontract::classpath::ClassPath;
use jvmcontract::Verdict;

/// How the claims are asked: the bound on iterations, and after how many paths states and heaps are merged.
const SEARCHES: [(u32, u64, u64); 3] = [(2, 0, 0), (3, 6, 12), (14, 0, 0)];

/// The columns of a table: the values of `b`, for each `a` in turn.
const COLUMNS: usize = 8;

fn has(tool: &str) -> bool {
    Command::new(tool).arg("--version").output().is_ok()
}

/// The programs of `seed` and their claims, in a folder of their own.
fn generated(seed: u64, count: u32, features: Option<&str>) -> PathBuf {
    let out = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join(format!("random-programs-{seed}"));
    let _ = std::fs::remove_dir_all(&out);
    let script = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/random-programs/generate.py");
    let made = Command::new("python3").arg("-B").arg(script).args([seed.to_string(), count.to_string()]).arg(&out).args(features).output().expect("python3 runs");
    assert!(made.status.success(), "seed {seed}: {}", String::from_utf8_lossy(&made.stderr));
    out
}

/// Every wrong answer to the claims of one set, and how many of each kind were decided.
fn wrong_answers(folder: &Path, wrong: &mut Vec<String>) -> (usize, usize) {
    let mut cp = ClassPath::new().with_default_jdk();
    cp.add(&folder.join("classes")).unwrap();
    let (mut refuted, mut proved) = (0, 0);
    for line in std::fs::read_to_string(folder.join("claims.txt")).unwrap().lines() {
        let [name, value, table] = line.split(' ').collect::<Vec<_>>()[..] else { panic!("a claim: {line}") };
        let table: Vec<&str> = table.split(',').collect();
        for (unwind, merge_after, merge_heaps_after) in SEARCHES {
            let options = Options { unwind, merge_after, merge_heaps_after, timeout: Duration::from_secs(2), ..Options::default() };
            let out = bmc::check(&cp, "Q", name, &options).unwrap();
            let asked = format!("{name} of {} at --unwind {unwind}, merged after {merge_after}", folder.display());
            match out.verdict {
                Verdict::Verified if name.starts_with('f') => wrong.push(format!("{asked}: proved, though a JVM returns {value}")),
                Verdict::Verified => proved += 1,
                // Past a loop's invariant or in a large array a state may be one no run reaches: a run decides that.
                Verdict::Violation if !out.loops.is_empty() || !out.large_arrays.is_empty() => {}
                Verdict::Violation => {
                    let input = |i: u32| out.raw_inputs.get(&i).map_or(0, |n| n.parse::<usize>().unwrap_or(usize::MAX));
                    match input(0).checked_mul(COLUMNS).and_then(|at| table.get(at + input(1))) {
                        Some(&given) if given == value => refuted += 1,
                        given => wrong.push(format!("{asked}: refuted at {:?}, where a JVM returns {given:?} and not {value}", out.raw_inputs)),
                    }
                }
                _ => {}
            }
        }
    }
    (refuted, proved)
}

#[test]
fn no_search_proves_that_a_program_never_returns_what_a_jvm_returns() {
    jvmcontract::tool_tier!();
    if !has("javac") || !has("java") || !has("python3") {
        return;
    }
    let setting = |name: &str| std::env::var(name).ok();
    let seeds = setting("RANDOM_PROGRAMS").map_or(7..8, |range| {
        let (from, to) = range.split_once("..").expect("RANDOM_PROGRAMS is FROM..TO");
        from.parse().unwrap()..to.parse().unwrap()
    });
    let count = setting("RANDOM_COUNT").map_or(22, |n| n.parse().unwrap());
    let mut wrong = Vec::new();
    for seed in seeds {
        let folder = generated(seed, count, setting("RANDOM_FEATURES").as_deref());
        let (refuted, proved) = wrong_answers(&folder, &mut wrong);
        eprintln!("seed {seed}: {refuted} refuted, {proved} proved, {} wrong so far", wrong.len());
        assert!(refuted > 0 && proved > 0, "seed {seed}: nothing decided");
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}
