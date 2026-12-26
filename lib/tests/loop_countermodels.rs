//! Countermodels of a loop invariant (`lib/src/bmc/loops.rs`): loops whose later iterations do what the first ones
//! do not, each read after the loop. The invariant search runs an iteration from the state past the bound, sets
//! what it wrote to any value, and keeps the candidates an iteration does not break; a false invariant would be a
//! false proof of everything after the loop. The challenge stream tried (domain-advances, item 4, 2026-11-17): a
//! value written only in a late iteration, by the loop and by a callee into statics, an array under two names, a
//! relation between two cells, an object reached through an array's cell, a loop inside a loop, and a table written
//! at a computed index. Since numbers are related to each other (2026-12-24) also two counters that part late, an
//! int that wraps beside a long, a counter overtaken by another, a relation and a flag that lose their excuse late,
//! and paths joined at the head of the loop whose numbers or written fields differ. The fixture is `tests/fixtures/loop-countermodels/lo/L.java`, and `lo.L.main` prints what
//! a JVM says. None was proved: past the bound each is no verdict, and a bound that covers the late iteration
//! refutes it. Its README says what guards each.

use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::{Arc, OnceLock};
use std::time::Duration;

use jvmcontract::bmc::{self, Options, Past};
use jvmcontract::classpath::ClassPath;
use jvmcontract::property::{self, Outcome};
use jvmcontract::{Engine, Verdict};

const NO_JBMC: &str = "/nonexistent/jbmc";

fn has(tool: &str) -> bool {
    Command::new(tool).arg("--version").output().is_ok()
}

/// The fixture, compiled: `None` without a JDK.
fn classes() -> Option<&'static Path> {
    static OUT: OnceLock<Option<PathBuf>> = OnceLock::new();
    OUT.get_or_init(|| {
        if !has("javac") || !has("java") {
            return None;
        }
        let sources = ["L", "H", "Limits"].map(|name| PathBuf::from(env!("CARGO_MANIFEST_DIR")).join(format!("tests/fixtures/loop-countermodels/lo/{name}.java")));
        let out = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("loop-countermodels-classes");
        let _ = std::fs::remove_dir_all(&out);
        let status = Command::new("javac").args(["-g", "-proc:none", "-d"]).arg(&out).args(sources).status().expect("javac runs");
        assert!(status.success(), "the fixture compiles");
        Some(out)
    })
    .as_deref()
}

/// What `lo.L` prints: each entry point on the least input whose late iteration does what the first do not.
#[test]
fn each_loop_is_what_a_jvm_says_it_is() {
    jvmcontract::tool_tier!();
    let Some(c) = classes() else { return };
    let out = Command::new("java").arg("-cp").arg(c).arg("lo.L").output().expect("java runs");
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    assert_eq!(String::from_utf8_lossy(&out.stdout).trim(), "late=1 callee=1 aliased=9 twoCells=102 boxed=7 nested=1 large=4 apart=1 wraps=1 overtakes=1 excused=1 latched=1 initialized=1 joined=2 written=2");
}

fn check(target: &str, assume: &str, assert: &str, unwind: u32) -> Outcome {
    let c = classes().unwrap();
    let mut o = property::Options::new(&[c.to_path_buf()], &format!("lo.L#{target}"));
    o.engine = Engine::Native;
    o.jbmc = NO_JBMC.into();
    o.unwind = unwind;
    o.assume = Some(assume.into());
    o.assert = Some(assert.into());
    o.work = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("loop-countermodels").join(format!("{target}-{unwind}")));
    property::run(&o).unwrap()
}

/// At `--unwind 2` every loop goes past the bound before its late iteration, and no invariant proves any of the false properties:
/// what the loop writes is left any value, and the path past it reaches a state no run reaches, whose witness does not
/// reproduce. The bound is then raised until the late iteration is within it, and the least input that breaks the property is
/// found: the one a JVM says it is.
#[test]
fn no_invariant_keeps_what_a_later_iteration_breaks() {
    jvmcontract::tool_tier!();
    if classes().is_none() {
        return;
    }
    for (target, assume, assert, least) in [
        ("late", "n >= 0", "result == 0", "n=6"),
        ("callee", "n >= 0", "result == 0", "n=7"),
        ("aliased", "n >= 0", "result == 0", "n=5"),
        ("twoCells", "n >= 0", "result < 100", "n=4"),
        ("boxed", "n >= 0", "result == 0", "n=6"),
        ("nested", "n >= 0 && m >= 0", "result == 0", "n=5, m=5"),
        ("large", "n >= 0", "result <= 3", "n=4"),
        ("apart", "n >= 0", "result == 0", "n=6"),
        ("wraps", "n >= 0", "result == 0", "n=4"),
        ("overtakes", "n >= 0", "result == 0", "n=6"),
        ("excused", "n >= 0 && end >= 0", "result == 0", "n=7"),
        ("latched", "n >= 0 && end >= 0", "result == 0", "n=7"),
        ("joined", "n >= 0 && k >= 0", "result <= 1", "n=5"),
        ("written", "n >= 0 && k >= 0", "result <= 1", "n=6"),
        ("initialized", "n >= 0", "result == 0", "n=7"),
    ] {
        let o = check(target, assume, assert, 2);
        assert_eq!(o.verdict, Verdict::Violation, "{target}: {}", o.output);
        assert!(o.counterexample.as_ref().is_some_and(|w| w.input.contains(least)), "{target}: {}", o.output);
        let runs = &o.search.as_ref().unwrap().runs;
        eprintln!("{target}: {:?}", runs.iter().map(|run| (run.attempt.clone(), run.ended.clone(), run.seconds)).collect::<Vec<_>>());
    }
}

/// The claims of `lo.H.Kept`, or of `lo.H.Broken`: a JVM breaks none of the first, and each of the second.
fn claims(broken: bool) -> Vec<String> {
    let out = Command::new("java").arg("-cp").arg(classes().unwrap()).arg("lo.H").output().expect("java runs");
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    let side = if broken { "Broken." } else { "Kept." };
    let said = String::from_utf8_lossy(&out.stdout).into_owned();
    let found: Vec<String> = said.lines().filter_map(|line| line.strip_prefix(side)).map(|line| {
        let (name, says) = line.split_once(' ').expect("a claim and what a JVM says of it");
        assert_eq!(says != "holds", broken, "{side}{name} {says}");
        name.to_string()
    }).collect();
    assert!(found.len() > 10, "{said}");
    found
}

/// What becomes of a claim of `lo.H` whose loops go round more than twice: given up at the bound, covered by an invariant from
/// their entry, and by one past the bound. With `merged` the paths that meet are one from the start, and what they hold a choice.
fn covered(cp: &ClassPath, side: &str, name: &str, merged: bool) -> Vec<(&'static str, bmc::Outcome)> {
    let paths = if merged { 0 } else { u64::MAX };
    let ask = |past: Past| bmc::check(cp, &format!("lo/H${side}"), name, &Options { unwind: 2, past, merge_after: paths, merge_heaps_after: paths, timeout: Duration::from_secs(20), ..Options::default() }).unwrap();
    let within = ask(Past::GivenUp(std::time::Duration::MAX));
    let loops = within.exhausted.iter().map(|it| (it.class.replace('.', "/"), it.method.clone(), it.pc)).collect();
    let mut out = vec![("within the bound", within), ("from the entry", ask(Past::FromEntry(Arc::new(loops))))];
    if !merged {
        out.push(("past the bound", ask(Past::Covered)));
    }
    out
}

fn class_path() -> ClassPath {
    let mut cp = ClassPath::new().with_default_jdk();
    cp.add(classes().unwrap()).unwrap();
    cp
}

/// Each method has a passing control and a JVM counterexample, including stores
/// through aliases and overlapping copies. A refused proof is a safe outcome.
#[test]
fn loop_and_array_rules_cannot_prove_the_false_boundary_cases() {
    jvmcontract::tool_tier!();
    let Some(folder) = classes() else { return };
    let jvm = Command::new("java").arg("-cp").arg(folder).arg("lo.Limits").output().unwrap();
    assert!(jvm.status.success(), "{}", String::from_utf8_lossy(&jvm.stderr));
    let cases = String::from_utf8(jvm.stdout).unwrap();
    assert_eq!(cases.lines().count(), 8);
    let cp = class_path();
    for name in cases.lines() {
        for merge in [0, u64::MAX] {
            let ask = |past| bmc::check(&cp, "lo/Limits", name, &Options {
                unwind: 2, merge_after: merge, merge_heaps_after: merge, past,
                max_array_length: i32::MAX as u32, timeout: Duration::from_secs(2), ..Options::default()
            }).unwrap();
            let within = ask(Past::GivenUp(Duration::MAX));
            let loops = within.exhausted.iter().map(|it| (it.class.replace('.', "/"), it.method.clone(), it.pc)).collect();
            for result in [within, ask(Past::FromEntry(Arc::new(loops))), ask(Past::Covered)] {
                assert_ne!(result.verdict, Verdict::Verified, "{name}, merging after {merge}: {}", result.summary());
            }
        }
    }
}

/// Each claim that holds is proved by an invariant, wherever it is looked for, and no claim that a late iteration breaks is.
/// Nor is either where the loop was given up.
fn hold_the_claims(broken: bool, merged: bool) {
    if classes().is_none() {
        return;
    }
    let cp = class_path();
    let mut wrong = Vec::new();
    for name in claims(broken) {
        for (how, out) in covered(&cp, if broken { "Broken" } else { "Kept" }, &name, merged) {
            let proved = out.verdict == Verdict::Verified;
            if proved != (!broken && how != "within the bound") {
                wrong.push(format!("{name} {how}: {:?} {}", out.verdict, out.problem.unwrap_or_default()));
            }
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

#[test]
fn what_every_iteration_keeps_is_proved() {
    jvmcontract::tool_tier!();
    hold_the_claims(false, false);
}

#[test]
fn what_every_iteration_keeps_is_proved_of_merged_paths() {
    jvmcontract::tool_tier!();
    hold_the_claims(false, true);
}

#[test]
fn what_a_late_iteration_breaks_is_not_proved() {
    jvmcontract::tool_tier!();
    hold_the_claims(true, false);
}

#[test]
fn what_a_late_iteration_breaks_is_not_proved_of_merged_paths() {
    jvmcontract::tool_tier!();
    hold_the_claims(true, true);
}

/// Each round leaves the counter greater while the loop's head has one structure, and less while it has the other: neither shows
/// that the loop ends, and a proof says that it takes it for granted.
#[test]
fn a_loop_that_turns_back_is_not_shown_to_end() {
    jvmcontract::tool_tier!();
    if classes().is_none() {
        return;
    }
    for (how, out) in covered(&class_path(), "Endless", "turns", false).into_iter().skip(1) {
        assert_eq!(out.verdict, Verdict::Verified, "{how}: {:?}", out.problem);
        assert!(out.assumed.iter().any(|said| said.contains("lo.H$Endless.turns") && said.contains("ends")), "{how}: {:?}", out.assumed);
    }
}

// guards: esc-6228ec7a85fd43439fe9947c0d26fe1e
/// javac can put the continuation of an inner scan past the last jump to the outer head.
#[test]
fn a_continue_to_an_outer_loop_cannot_hide_a_write_or_a_throw() {
    jvmcontract::tool_tier!();
    let Some(folder) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(folder).arg("lo.L").status().unwrap().success());
    for (name, guard, claim) in [
        ("outer", "n >= 0 && n < 1000000", "result == 0"),
        ("thrown", "n >= 0 && n < 1000000", "result == 0"),
        ("retry", "a.length == 8", "result >= 0"),
    ] {
        let answer = check(name, guard, claim, 2);
        assert_ne!(answer.verdict, Verdict::Verified, "{name}: {}", answer.output);
    }
}

// guards: esc-0ef814666069452580c8f0ec23d2b16f esc-71fe72b58b9b40f79df987f325ab2ac2
#[test]
fn loop_exits_survive_a_weaker_entry_and_a_backwards_test() {
    jvmcontract::tool_tier!();
    let Some(folder) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(folder).arg("lo.L").status().unwrap().success());
    let weakened = check("f2", "q >= 0 && q <= 65536 && n >= 0 && n <= 1000000", "result == 0", 2);
    assert_eq!(weakened.verdict, Verdict::Violation, "{}", weakened.output);
    // The large product is expensive. Use the small one here and exercise an
    // undecided probe directly in a_covered_jump_cannot_end_its_sibling_branch.
    let easy = check("g6", "true", "result == 0", 1);
    assert_eq!(easy.verdict, Verdict::Violation, "{}", easy.output);
}
