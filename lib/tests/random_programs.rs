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
//!
//! Some features are in a set only by name. `cursor` moves a reader's numbers about, `pieces` the start and the room of a buffer
//! among many, `deque` and `order` use an `ArrayDeque` and a `TreeMap` without case. `late` asks a yes or no after a loop that does one
//! thing more in a late round, which is what a loop's invariant can forget: with a guard of `bmc/loops.rs` taken out, its few programs
//! prove a false claim where many sets of the others, whose sums may be any number to a summary, notice nothing.

use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::Arc;
use std::time::Duration;

use jvmcontract::bmc::{self, Options, Past};
use jvmcontract::classpath::ClassPath;
use jvmcontract::Verdict;

/// How the claims are asked: the bound on iterations, after how many paths states and heaps are merged, and whether the loops that
/// run out of the bound are then given an invariant from their entry, and not from where they ran out.
const SEARCHES: [(u32, u64, u64, bool); 5] = [(2, 0, 0, false), (3, 6, 12, false), (14, 0, 0, false), (1, 512, 1024, true), (2, 0, 0, true)];

/// The columns of a table: the values of `b`, for each `a` in turn.
const COLUMNS: usize = 8;

fn has(tool: &str) -> bool {
    Command::new(tool).arg("--version").output().is_ok()
}

/// The programs of `seed` and their claims, in a folder of their own.
fn generated(seed: u64, count: u32, features: Option<&str>) -> PathBuf {
    let out = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join(format!("random-programs-{seed}-{count}"));
    let _ = std::fs::remove_dir_all(&out);
    let script = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/random-programs/generate.py");
    let made = Command::new("python3").arg("-B").arg(script).args([seed.to_string(), count.to_string()]).arg(&out).args(features).output().expect("python3 runs");
    assert!(made.status.success(), "seed {seed}: {}", String::from_utf8_lossy(&made.stderr));
    out
}

/// Every wrong answer to the claims of one set that are of the kinds asked, and how many were refuted and proved.
fn wrong_answers(folder: &Path, kinds: &[char], searches: &[(u32, u64, u64, bool)], wrong: &mut Vec<String>) -> (usize, usize) {
    let mut cp = ClassPath::new().with_default_jdk();
    cp.add(&folder.join("classes")).unwrap();
    let (mut refuted, mut proved) = (0, 0);
    for line in std::fs::read_to_string(folder.join("claims.txt")).unwrap().lines() {
        let [name, value, table] = line.split(' ').collect::<Vec<_>>()[..] else { panic!("a claim: {line}") };
        if !name.starts_with(kinds) {
            continue;
        }
        let table: Vec<&str> = table.split(',').collect();
        for &(unwind, merge_after, merge_heaps_after, entry) in searches {
            let options = Options { unwind, merge_after, merge_heaps_after, past: if entry { Past::GivenUp(std::time::Duration::MAX) } else { Past::Covered }, timeout: Duration::from_secs(1), ..Options::default() };
            let mut out = bmc::check(&cp, "Q", name, &options).unwrap();
            if entry && out.verdict == Verdict::Unverifiable && !out.exhausted.is_empty() {
                let loops = out.exhausted.iter().map(|it| (it.class.replace('.', "/"), it.method.clone(), it.pc)).collect();
                out = bmc::check(&cp, "Q", name, &Options { past: Past::FromEntry(Arc::new(loops)), ..options }).unwrap();
            }
            let asked = format!("{name} of {} at --unwind {unwind}, merged after {merge_after}{}", folder.display(), if entry { ", from the loops' entry" } else { "" });
            match out.verdict {
                Verdict::Verified if name.starts_with(['f', 'g']) => wrong.push(format!("{asked}: proved, though a JVM returns {value}")),
                Verdict::Verified => proved += 1,
                // Past a loop's invariant or in a large array a state may be one no run reaches: a run decides that.
                Verdict::Violation if !out.loops.is_empty() || !out.large_arrays.is_empty() => {}
                Verdict::Violation => {
                    let input = |i: u32| out.raw_inputs.get(&i).map_or(0, |n| n.parse::<usize>().unwrap_or(usize::MAX));
                    match input(0).checked_mul(COLUMNS).and_then(|at| table.get(at + input(1))) {
                        Some(&given) if given == value && !name.starts_with('s') => refuted += 1,
                        given => wrong.push(format!("{asked}: refuted at {:?}, where a JVM returns {given:?} and not {value}", out.raw_inputs)),
                    }
                }
                _ => {}
            }
        }
    }
    (refuted, proved)
}

/// No answer to the claims of these sets is wrong, and some of each set are refuted, and proved where true ones are asked.
fn hold(seeds: impl IntoIterator<Item = u64>, count: u32, features: Option<&str>, kinds: &[char], searches: &[(u32, u64, u64, bool)]) {
    if !has("javac") || !has("java") || !has("python3") {
        return;
    }
    let mut wrong = Vec::new();
    for seed in seeds {
        let folder = generated(seed, count, features);
        let (refuted, proved) = wrong_answers(&folder, kinds, searches, &mut wrong);
        eprintln!("seed {seed}: {refuted} refuted, {proved} proved, {} wrong so far", wrong.len());
        assert!(refuted > 0 && (proved > 0 || !kinds.contains(&'t')), "seed {seed}: nothing decided");
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

#[test]
fn no_search_proves_that_a_program_never_returns_what_a_jvm_returns() {
    jvmcontract::tool_tier!();
    let setting = |name: &str| std::env::var(name).ok();
    let seeds = setting("RANDOM_PROGRAMS").map_or(7..8, |range| {
        let (from, to) = range.split_once("..").expect("RANDOM_PROGRAMS is FROM..TO");
        from.parse().unwrap()..to.parse().unwrap()
    });
    // The searches from a loop's entry are for a longer run, and for the test below.
    let searches = if setting("RANDOM_PROGRAMS").is_some() { &SEARCHES[..] } else { &SEARCHES[..3] };
    hold(seeds, setting("RANDOM_COUNT").map_or(22, |n| n.parse().unwrap()), setting("RANDOM_FEATURES").as_deref(), &['f', 't', 'g', 's'], searches);
}

/// The same after a loop that does one thing more in a late round, asked from the loops' entry, and only of the false claims. Of
/// twelve guards of the invariant search, taken out one at a time, these two sets notice eight. The other four, and these, have
/// claims of their own (`fixtures/loop-countermodels`).
#[test]
fn no_invariant_forgets_what_a_late_round_does() {
    jvmcontract::tool_tier!();
    hold([111, 113], 12, Some("late"), &['f'], &SEARCHES[3..]);
}

/// What an array of any length holds is what was last written, copied or filled there. Every program returns for a given array
/// what a JVM returned (`v`), and no claim that is false of a short array is proved (`f`, `w`). A copy of any array gives the same
/// (`e`). Of thirteen wrong versions of the model, put in one at a time, this set gives a wrong answer for eleven. Two are for the
/// unit tests: a value past the limit of `bmc/fills.rs`, which these programs do not reach, and a lemma that says too much of two
/// reads. A longer search is `RANDOM_ARRAYS=100..140 RANDOM_COUNT=40`.
#[test]
fn no_search_forgets_what_an_array_of_any_length_holds() {
    jvmcontract::tool_tier!();
    if !has("javac") || !has("java") || !has("python3") {
        return;
    }
    let setting = |name: &str| std::env::var(name).ok();
    let seeds: Vec<u64> = setting("RANDOM_ARRAYS").map_or(vec![3], |range| {
        let (from, to) = range.split_once("..").expect("RANDOM_ARRAYS is FROM..TO");
        (from.parse().unwrap()..to.parse().unwrap()).collect()
    });
    let mut wrong = Vec::new();
    for seed in seeds {
        let folder = generated(seed, setting("RANDOM_COUNT").map_or(24, |n| n.parse().unwrap()), Some("any"));
        let mut cp = ClassPath::new().with_default_jdk();
        cp.add(&folder.join("classes")).unwrap();
        let (mut refuted, mut proved, mut open) = (0, 0, 0);
        for (nth, line) in std::fs::read_to_string(folder.join("claims.txt")).unwrap().lines().enumerate() {
            let [name, value, _] = line.split(' ').collect::<Vec<_>>()[..] else { panic!("a claim: {line}") };
            // Paths are merged from the start for every other claim.
            let merge_after = [0, 512][nth / 4 % 2];
            let options = Options { unwind: 3, merge_after, max_array_length: i32::MAX as u32, timeout: Duration::from_secs(2), ..Options::default() };
            let out = bmc::check(&cp, "Q", name, &options).unwrap();
            let asked = format!("{name} of {}, merged after {merge_after}", folder.display());
            match (out.verdict, name.starts_with(['f', 'w'])) {
                (Verdict::Verified, true) => wrong.push(format!("{asked}: proved, though a JVM returns {value}")),
                (Verdict::Violation, false) => wrong.push(format!("{asked}: refuted at {:?}, though a JVM finds it true", out.raw_inputs)),
                (Verdict::Violation, true) => refuted += 1,
                (Verdict::Verified, false) => proved += 1,
                _ => open += 1,
            }
        }
        eprintln!("seed {seed}: {refuted} refuted, {proved} proved, {open} open, {} wrong so far", wrong.len());
        assert!(!wrong.is_empty() || refuted > open && proved > open, "seed {seed}: {refuted} refuted, {proved} proved and {open} open");
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

/// What a buffer holds of a text of any length, and where a reader stands in both, through a loop that fills the buffer again and
/// does one thing more in a late round. No claim that such a round breaks is proved (`f`). Without that step most of these readers
/// are proved right, and some of the ones it does no harm to are here (`o`). A longer search is `RANDOM_REFILLS=100..140
/// RANDOM_COUNT=40`.
#[test]
fn no_invariant_forgets_what_a_late_round_does_to_a_buffer() {
    jvmcontract::tool_tier!();
    if !has("javac") || !has("java") || !has("python3") {
        return;
    }
    let setting = |name: &str| std::env::var(name).ok();
    let seeds: Vec<u64> = setting("RANDOM_REFILLS").map_or(vec![1], |range| {
        let (from, to) = range.split_once("..").expect("RANDOM_REFILLS is FROM..TO");
        (from.parse().unwrap()..to.parse().unwrap()).collect()
    });
    let mut wrong = Vec::new();
    for seed in seeds {
        let count = setting("RANDOM_COUNT").map_or(6, |n| n.parse().unwrap());
        let folder = generated(seed, count, Some("refill"));
        let mut cp = ClassPath::new().with_default_jdk();
        cp.add(&folder.join("classes")).unwrap();
        let (mut refuted, mut proved, mut open) = (0, 0, 0);
        for (nth, line) in std::fs::read_to_string(folder.join("claims.txt")).unwrap().lines().enumerate() {
            let name = line.split(' ').next().expect("a claim");
            // Paths are merged from the start for every other claim.
            let merge_after = [512, 0][nth % 2];
            let options = Options { unwind: 1, merge_after, merge_heaps_after: 2 * merge_after, max_array_length: i32::MAX as u32, past: Past::GivenUp(std::time::Duration::MAX), timeout: Duration::from_secs(4), ..Options::default() };
            let mut out = bmc::check(&cp, "Q", name, &options).unwrap();
            if out.verdict == Verdict::Unverifiable && !out.exhausted.is_empty() {
                let loops = out.exhausted.iter().map(|it| (it.class.replace('.', "/"), it.method.clone(), it.pc)).collect();
                out = bmc::check(&cp, "Q", name, &Options { past: Past::FromEntry(Arc::new(loops)), ..options }).unwrap();
            }
            match out.verdict {
                Verdict::Verified if name.starts_with('f') => wrong.push(format!("{name} of {}, merged after {merge_after}: proved, though a JVM gives a no", folder.display())),
                Verdict::Verified => proved += 1,
                Verdict::Violation => refuted += 1,
                _ => open += 1,
            }
        }
        eprintln!("seed {seed}: {refuted} refuted, {proved} proved, {open} open, {} wrong so far", wrong.len());
        if seed == 1 && count == 6 {
            assert!(refuted + proved > 0 || !wrong.is_empty(), "default refill set: no claim decided");
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}
