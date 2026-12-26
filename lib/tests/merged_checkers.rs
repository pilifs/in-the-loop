//! The cases of the independent review of the two checkers that were merged (proof-01-arithmetic and
//! proof-03-stateful-io), each asked of the merged checker. A JVM contradicts every claim here that is expected to be
//! refuted or left open, and one of the two checkers alone proved six of them. The merged checker must be as good as
//! the better of the two on every one: it refutes or refuses, and it never proves.
//!
//! The programs are in `tests/fixtures/merged-checkers`. One case of the review is not here, because it takes about
//! forty seconds: a loop that ends on a product of two ints (`L#g36`). Its control `L#g6` is.

use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::OnceLock;

use jvmcontract::property::{self, Outcome};
use jvmcontract::{equivalence, Engine, Verdict};

const NO_JBMC: &str = "/nonexistent/jbmc";

fn has(program: &str) -> bool {
    let found = Command::new(program).arg("--version").output().map(|o| o.status.success()).unwrap_or(false);
    if !found {
        let skip = std::env::var("JVMCONTRACT_SKIP_MISSING_TOOLS").is_ok_and(|v| v == "1");
        assert!(skip, "{program} not found: put it on the PATH, or set JVMCONTRACT_SKIP_MISSING_TOOLS=1 to skip the tests that need it");
    }
    found
}

fn tmp(part: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("merged-checkers").join(part)
}

fn compile(sources: &Path, out: &Path) {
    let _ = std::fs::remove_dir_all(out);
    std::fs::create_dir_all(out).unwrap();
    let files: Vec<PathBuf> = std::fs::read_dir(sources).unwrap().map(|entry| entry.unwrap().path()).filter(|path| path.extension().is_some_and(|e| e == "java")).collect();
    let status = Command::new("javac").args(["-g", "-parameters", "-proc:none", "-nowarn", "-d"]).arg(out).args(&files).status().expect("the tests need javac");
    assert!(status.success(), "{} compiles", sources.display());
}

/// The programs, compiled once with their parameter names: all of them, and the two versions of `P`.
fn classes() -> Option<&'static [PathBuf; 3]> {
    static OUT: OnceLock<Option<[PathBuf; 3]>> = OnceLock::new();
    OUT.get_or_init(|| {
        if !has("javac") {
            return None;
        }
        let fixtures = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/merged-checkers");
        let out = [tmp("classes"), tmp("before"), tmp("after")];
        compile(&fixtures, &out[0]);
        compile(&fixtures.join("before"), &out[1]);
        compile(&fixtures.join("after"), &out[2]);
        Some(out)
    })
    .as_ref()
}

struct Asked<'a> {
    target: &'a str,
    assume: Option<&'a str>,
    assert: &'a str,
    unwind: Option<u32>,
    max_array_length: Option<u32>,
}

fn of<'a>(target: &'a str, assert: &'a str) -> Asked<'a> {
    Asked { target, assume: None, assert, unwind: None, max_array_length: None }
}

fn ask(classes: &Path, asked: &Asked, work: &str) -> Outcome {
    let mut o = property::Options::new(&[classes.to_path_buf()], asked.target);
    o.engine = Engine::Native;
    o.jbmc = NO_JBMC.into();
    o.timeout_seconds = 60;
    o.assume = asked.assume.map(str::to_string);
    o.assert = Some(asked.assert.into());
    if let Some(unwind) = asked.unwind {
        o.unwind = unwind;
    }
    if let Some(most) = asked.max_array_length {
        o.max_array_length = most;
    }
    o.work = Some(tmp("work").join(work));
    property::run(&o).unwrap()
}

/// Three divisions with two units and a cycle (`U1#h`, `N1#n6`) and a sum of four longs times -2^63 (`W#f`): the arithmetic
/// checker's shortcuts proved false claims about them before its review. Each is refuted, and a true claim is still proved.
#[test]
fn claims_about_units_and_cycles_that_a_jvm_contradicts_are_refuted() {
    jvmcontract::tool_tier!();
    let Some([classes, ..]) = classes() else { return };
    let wrong = [
        ("W#f", "result != -4611686018427387904L || ((a + b + c + e) & 3) == 1"),
        ("U1#h", "t != -1"),
        ("N1#n6", "t != -1"),
        ("U1#h", "t != 0"),
        ("U1#h", "t >= 0"),
        ("U1#h", "result != 5"),
        ("U1#h", "t != -9223372036854775808L"),
        ("U1#h", "result != 12"),
    ];
    for (k, (target, assert)) in wrong.into_iter().enumerate() {
        let o = ask(classes, &of(target, assert), &format!("units-{k}"));
        assert_eq!(o.verdict, Verdict::Violation, "{target} with {assert}: {}", o.output);
    }
    let o = ask(classes, &of("U1#h", "result >= 0 && result <= 12"), "units-true");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
}

/// What the stream checker corrected or refuses and the arithmetic checker still proved: bytes that a covered loop wrote
/// (Base64), a `boolean[]` taken for a `byte[]`, the JVM's default charset and its memory. None is proved.
#[test]
fn what_a_loop_wrote_and_what_the_jvm_decides_is_never_proved() {
    jvmcontract::tool_tier!();
    let Some([classes, ..]) = classes() else { return };
    let open = [
        Asked { assume: Some("n >= 30 && n <= 60"), ..of("F1#b64loop", "result == 1") },
        Asked { assume: Some("n >= 100 && n <= 1000000 && i >= 0 && i < 6"), ..of("F1#b64", "result == 1") },
        of("F1#mem", "result == 1"),
        of("J#charsetUtf8", "result"),
        of("U#isrDefault", "result"),
    ];
    for (k, asked) in open.iter().enumerate() {
        let o = ask(classes, asked, &format!("jvm-{k}"));
        assert_ne!(o.verdict, Verdict::Verified, "{}: {}", asked.target, o.output);
    }
    for (target, verdict) in [("J#boolIsByte", Verdict::Violation), ("J#castOk", Verdict::Violation), ("J#boolIsBool", Verdict::Verified)] {
        let o = ask(classes, &of(target, "result"), target);
        assert_eq!(o.verdict, verdict, "{target}: {}", o.output);
    }
}

/// Loops past the bound. A condition that changes in a late round is refuted on a real input (the arithmetic checker's
/// counterexample did not replay, so it left these open), a `continue` to an outer loop is not covered by an invariant that
/// forgets the rest of the round, and a loop that ends on a product still leaves by its exit.
#[test]
fn a_late_round_of_a_loop_is_refuted_or_left_open() {
    jvmcontract::tool_tier!();
    let Some([classes, ..]) = classes() else { return };
    let late = "q >= 0 && q <= 65536 && n >= 0 && n <= 1000000";
    for target in ["L#f2", "L#f3"] {
        let o = ask(classes, &Asked { assume: Some(late), unwind: Some(2), ..of(target, "result == 0") }, target);
        assert_eq!(o.verdict, Verdict::Violation, "{target}: {}", o.output);
    }
    for (k, unwind) in [Some(2), None].into_iter().enumerate() {
        let o = ask(classes, &Asked { assume: Some("n >= 0 && n < 1000000"), unwind, ..of("L#f", "result == 0") }, &format!("continue-{k}"));
        assert_ne!(o.verdict, Verdict::Verified, "L#f: {}", o.output);
    }
    let o = ask(classes, &Asked { unwind: Some(1), ..of("L#g6", "result == 0") }, "exit");
    assert_eq!(o.verdict, Verdict::Violation, "L#g6: {}", o.output);
}

/// A counterexample that only an array of more than 65,536 elements shows ends with an answer that says so. The arithmetic
/// checker was killed at 4 GB there.
#[test]
fn an_array_too_long_to_write_down_ends_with_an_answer() {
    jvmcontract::tool_tier!();
    let Some([classes, ..]) = classes() else { return };
    let o = ask(classes, &Asked { max_array_length: Some(100_000), ..of("C#a1", "result == 0") }, "long-array");
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.problem.as_ref().is_some_and(|p| p.contains("70001 elements")), "{:?}", o.problem);
}

fn compared(before: &Path, after: &Path, target: &str, work: &str) -> equivalence::Options {
    let mut o = equivalence::Options::new(before, after, target);
    o.engine = Engine::Native;
    o.jbmc = NO_JBMC.into();
    o.timeout_seconds = 30;
    o.work = Some(tmp("work").join(work));
    o
}

/// Two versions that return `0.0` and `-0.0` differ, as `Double.equals` and a division by the result show.
#[test]
fn two_versions_that_differ_in_the_sign_of_zero_are_not_proved_equal() {
    jvmcontract::tool_tier!();
    let Some([_, before, after]) = classes() else { return };
    let answer = equivalence::run(&compared(before, after, "P#zero", "zero")).unwrap();
    assert_eq!(answer.verdict, Verdict::Violation, "{}", answer.output);
}

/// The seam between the arithmetic checker's box of a number that is no constant and the stream checker's loops: two boxes of
/// a loop's counter are one object for the first 128 rounds only (`Boxes#same` gives 128 and 200 for 200 rounds). In a pair of
/// versions, where an invariant covers the loop, such a box is refused, and the pair is never proved equal.
#[test]
fn a_box_made_in_a_covered_loop_of_two_versions_is_refused() {
    jvmcontract::tool_tier!();
    let Some([_, before, after]) = classes() else { return };
    for unwind in [3, 16] {
        let mut o = compared(before, after, "Boxes#same", &format!("boxes-{unwind}"));
        o.assume = Some("n >= 0 && n <= 1000".into());
        o.unwind = unwind;
        let answer = equivalence::run(&o).unwrap();
        assert_eq!(answer.verdict, Verdict::Unverifiable, "{}", answer.output);
        let problem = answer.problem.clone().unwrap_or_default();
        assert!(problem.contains("a java.lang.Integer of any value boxed in a pair of versions where a loop is covered by an invariant"), "{problem}");
    }
}
