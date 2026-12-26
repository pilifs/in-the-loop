//! Loops that go round more often than `--unwind`, covered by invariants the own checker finds and proves
//! (`lib/src/bmc/loops.rs`): the proof holds of every iteration and names the loops, a defect past such a loop is
//! refuted on the least input, run before it is believed, and what only the invariant admits is no verdict.
//!
//! The fixture (`tests/fixtures/loops/loops/Rounds.java`) is a hash in the shape of bcrypt's: `2^cost` rounds over
//! a state, each a pass two words at a time, each word looked up in a table of 128 at an index the state computes,
//! the key read round and round with `% length`. Every check runs at `--unwind 3`, which no loop of it is within.

use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::OnceLock;

use jvmcontract::classpath::ClassPath;
use jvmcontract::property::{self, Outcome};
use jvmcontract::{bmc, Engine, Verdict};

const NO_JBMC: &str = "/nonexistent/jbmc";

/// What `digest` throws, and exactly when.
const THROWS: &str = "java.lang.IllegalArgumentException when key.length > 8 || cost < 4 || cost > 30";

fn has(program: &str) -> bool {
    let found = Command::new(program).arg("--version").output().map(|o| o.status.success()).unwrap_or(false);
    if !found {
        let skip = std::env::var("JVMCONTRACT_SKIP_MISSING_TOOLS").is_ok_and(|v| v == "1");
        assert!(skip, "{program} not found: put it on the PATH, or set JVMCONTRACT_SKIP_MISSING_TOOLS=1 to skip the tests that need it");
    }
    found
}

/// The fixture, compiled once with its parameter names.
fn classes() -> Option<&'static Path> {
    static OUT: OnceLock<Option<PathBuf>> = OnceLock::new();
    OUT.get_or_init(|| {
        if !has("javac") || !has("java") {
            return None;
        }
        let fixtures = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/loops/loops");
        let out = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("loops-classes");
        let _ = std::fs::remove_dir_all(&out);
        std::fs::create_dir_all(&out).unwrap();
        let status = Command::new("javac").args(["-g", "-proc:none", "-d"]).arg(&out).arg(fixtures.join("Rounds.java")).arg(fixtures.join("Table.java")).arg(fixtures.join("Cursors.java")).arg(fixtures.join("Buffers.java")).arg(fixtures.join("Slices.java")).arg(fixtures.join("Skips.java")).status().expect("javac runs");
        assert!(status.success(), "the loops fixture compiles");
        Some(out)
    })
    .as_deref()
}

fn options(classes: &Path, method: &str, assert: &str, work: &str) -> property::Options {
    let mut o = property::Options::new(&[classes.to_path_buf()], &format!("loops.Rounds#{method}"));
    o.engine = Engine::Native;
    o.jbmc = NO_JBMC.into();
    o.unwind = 3;
    o.max_array_length = 12;
    o.assert = Some(assert.into());
    o.work = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("loops").join(work));
    o
}

fn run(o: &property::Options) -> Outcome {
    property::run(o).unwrap()
}

/// What the attempts at a claim were: what became of the loops, under which bound, and whether the answer stood.
fn attempts(o: &Outcome) -> Vec<(&'static str, u32, bool)> {
    o.search.as_ref().expect("a search").runs.iter().filter_map(|run| run.attempt.as_ref()).map(|a| (a.loops, a.unwind, a.answered)).collect()
}

const UP: &str = "given up at the bound";
const ENTRY: &str = "covered from their entry";
const PAST: &str = "covered past the bound";

/// The hash with its length check is proved to throw exactly as stated and nothing else, through `2^cost` rounds of
/// nested loops, the table and the key read cyclically; the verdict names the loop an invariant covers. The two loops
/// inside it have a few rounds each, and are followed to their ends.
#[test]
fn a_loop_beyond_the_bound_is_covered_by_an_invariant_and_named_in_the_verdict() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let mut o = options(classes, "digest", "true", "digest");
    o.assume = Some("key != null".into());
    o.throws = vec![THROWS.into()];
    let o = run(&o);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(o.output.contains("loops unwound 3 times with unwinding assertions; 1 loop beyond the bound covered by an invariant the checker found and proved (loops.Rounds.mixed at pc 52)"), "{}", o.output);
    assert_eq!(attempts(&o), [(UP, 3, false), (ENTRY, 3, true)]);
    // Each loop has a local that grows: nothing is taken for granted about their ending.
    let stated = o.stated.as_ref().expect("a statement");
    assert!(!stated.assumptions.iter().any(|a| a.text.contains("ends")), "{:?}", stated.assumptions);

    // What an invariant keeps of a number is its bounds and its low bits: a count kept in a field and a static
    // stays even, whatever the iterations.
    let o = run(&options(classes, "counted", "(result & 1) == 0", "counted-even"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
}

/// The same hash without the length check is refuted: the witness is the least input the violating path has (the
/// lowest cost, where the solver's first was the highest of its stage), and it is run before it is reported.
#[test]
fn a_defect_past_a_summarized_loop_is_refuted_on_the_least_input_and_replayed() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let mut o = options(classes, "unchecked", "true", "unchecked");
    o.assume = Some("key != null".into());
    o.throws = vec![THROWS.into()];
    let o = run(&o);
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    let witness = o.counterexample.as_ref().expect("a witness");
    assert!(witness.input.contains("cost=4"), "the fewest rounds: {}", witness.input);
    assert!(o.output.contains("replayed in the interpreter"), "{}", o.output);

    // A pass that steps past the state's end throws in the loop's body, which the path past the invariant runs.
    let mut o = options(classes, "overrun", "true", "overrun");
    o.assume = Some("key != null".into());
    o.throws = vec!["java.lang.IllegalArgumentException when key.length > 8".into()];
    let o = run(&o);
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    assert!(o.output.contains("replayed in the interpreter"), "{}", o.output);
}

/// An invariant loses the exact count for the symbolic loop. The initializer still fills all 128 cells.
#[test]
fn what_only_the_invariant_admits_is_no_verdict_and_names_the_loop() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let o = run(&options(classes, "counted", "n <= 0 ? result == 0 : result == 2 * n", "counted-exact"));
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.output.contains("does not reproduce"), "{}", o.output);
    assert!(o.output.contains("goes past a loop the tool's own checker covers by an invariant (loops.Rounds.counted at pc 10)"), "{}", o.output);
    assert!(o.output.contains("A larger --unwind follows more iterations exactly"), "{}", o.output);

    // The 128 concrete initializer steps leave the same table under both bounds.
    let o = run(&options(classes, "table", "result", "table"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(!o.output.contains("beyond the bound"), "{}", o.output);
    let mut within = options(classes, "table", "result", "table-within");
    within.unwind = 130;
    let o = run(&within);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(!o.output.contains("beyond the bound"), "{}", o.output);
}

/// A loop that no invariant covers stays the unwound loop it was, with why: one that fills a text, and one whose head is in
/// another structure after every iteration. And a loop in which no local grows is proved of the runs in which it ends, which
/// the statement says.
#[test]
fn a_loop_that_is_not_covered_says_why_and_one_not_shown_to_end_is_stated() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    // One attempt of the engine, since the ones a claim gets take turns by the clock.
    let mut cp = ClassPath::new();
    cp.add(classes).unwrap();
    let cp = cp.with_default_jdk();
    for (claim, at) in [("gathers", "gathered"), ("chains", "chained")] {
        let out = bmc::check(&cp, "loops/Rounds", claim, &bmc::Options { unwind: 3, past: bmc::Past::Covered, ..Default::default() }).unwrap();
        let problem = out.problem.unwrap_or_default();
        assert_eq!(out.verdict, Verdict::Unverifiable, "{claim}: {problem}");
        assert!(problem.starts_with(&format!("a loop was not fully unwound with --unwind 3 (loops.Rounds.{at} at pc ")), "{problem}");
        assert!(problem.contains("no invariant was found that covers its further iterations: an iteration changes "), "{problem}");
    }
    // An array that takes the place of another like it is no such change.
    let o = run(&options(classes, "renewed", "result == 1", "renewed"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert_eq!(attempts(&o), [(UP, 3, false), (ENTRY, 3, true)]);

    let o = run(&options(classes, "stuck", "true", "stuck"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let stated = o.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text.contains("the loop of loops.Rounds.stuck at pc 4 ends")), "{:?}", stated.assumptions);
}

/// `loops.Table#METHOD` at `--unwind UNWIND`, with strict gaps as a project's caller is checked.
fn table(classes: &Path, method: &str, assume: &str, assert: &str, unwind: u32) -> Outcome {
    let mut o = property::Options::new(&[classes.to_path_buf()], &format!("loops.Table#{method}"));
    o.engine = Engine::Native;
    o.jbmc = NO_JBMC.into();
    o.unwind = unwind;
    o.max_array_length = 12;
    o.assume = Some(assume.into());
    o.assert = Some(assert.into());
    o.work = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("loops").join(format!("table-{method}-{unwind}")));
    run(&o)
}

/// An ordinary helper fills a table in 65 iterations (Commons Codec #455's `QuotedPrintableCodec`, at the project
/// worker's `--unwind 32`). Past the bound the table's cells are any value, so a call the checker has no model of is
/// reached that no run reaches. A larger bound decides it, which the checker tries by itself, up to 1,024 iterations. Where
/// that is not enough the first stop is the loop, not the call: the reason begins with the exhausted unwinding, with its
/// class, method and line, how often it goes round, and the bound that covers it; the gap follows as what was met only past
/// it; and at the offered bound the claim is proved.
#[test]
fn an_exhausted_unwinding_is_the_first_stop_with_its_trip_count_and_a_covering_bound() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let o = table(classes, "written", "b >= 62 && b <= 126", "true", 32);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert_eq!(attempts(&o), [(UP, 32, false), (ENTRY, 32, false), (UP, 64, false), (UP, 128, true)]);
    assert!(o.output.contains("loops unwound 128 times with unwinding assertions"), "{}", o.output);
    // The bound of the search is the one asked for.
    assert_eq!(o.search.as_ref().map(|s| s.unwind), Some(32));

    let o = table(classes, "writtenWide", "b >= 0 && b < 1500", "true", 256);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert_eq!(attempts(&o), [(UP, 256, false), (ENTRY, 256, false), (UP, 512, false), (UP, 1024, false), (PAST, 256, false)]);
    let problem = o.problem.clone().expect("a reason");
    assert!(problem.starts_with("the unwinding of 1 loop was exhausted at --unwind 256, and that is the first stop: loops.Table.fillWide (line 22, pc 2), which goes round 1500 times: --unwind 1500 covers it. "), "{problem}");
    let gap_at = problem.find("jdk-static-method:java.lang.Character.getNumericValue(I)I").expect("the gap is still named");
    assert!(problem.find("loops.Table.fillWide").unwrap() < gap_at, "{problem}");
    assert!(problem.ends_with("Run it again with --unwind 1500 before closing anything else: with every iteration unwound, what follows may not be reached"), "{problem}");
    let search = o.search.as_ref().expect("a run");
    assert_eq!(jvmcontract::jbmc::Ending::of_native(Verdict::Unverifiable, Some(&problem)), jvmcontract::jbmc::Ending::UnwindingFailure, "the run ended at the unwinding, not at a gap");
    let exhausted = &search.native.as_ref().expect("the own checker's numbers").exhausted_unwinding;
    assert_eq!(exhausted.len(), 1, "{exhausted:?}");
    assert_eq!((exhausted[0].class.as_str(), exhausted[0].method.as_str(), exhausted[0].line, exhausted[0].unwind, exhausted[0].trips, exhausted[0].covering_unwind), ("loops.Table", "fillWide", Some(22), 256, Some(1500), Some(1500)), "{exhausted:?}");

    // The offered bound covers the loop in one attempt, and one less does not.
    let o = table(classes, "writtenWide", "b >= 0 && b < 1500", "true", 1500);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(!o.output.contains("beyond the bound") && attempts(&o).is_empty(), "{}", o.output);
    assert!(o.search.as_ref().unwrap().native.as_ref().unwrap().exhausted_unwinding.is_empty());
    let o = table(classes, "writtenWide", "b >= 0 && b < 1500", "true", 1499);
    assert_eq!(attempts(&o)[0], (UP, 1499, false), "{}", o.output);
}

/// The same loop where what stops the proof past it is a witness no run reproduces: the reason names the exhausted
/// unwinding as the first stop and offers the same bound.
#[test]
fn a_witness_past_an_exhausted_unwinding_names_the_loop_and_the_covering_bound() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let o = table(classes, "plainWide", "b >= 0 && b < 1500", "result == b", 256);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.output.contains("does not reproduce"), "{}", o.output);
    assert!(o.output.contains("The first stop is that the unwinding of 1 loop was exhausted at --unwind 256: loops.Table.fillWide (line 22, pc 2), which goes round 1500 times: --unwind 1500 covers it. Run it again with --unwind 1500, which follows every iteration exactly"), "{}", o.output);
    let o = table(classes, "plain", "b >= 62 && b <= 126", "result == b", 65);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(attempts(&o).is_empty(), "{}", o.output);
}

/// A loop whose end is the caller's has no constant trip count: the exhausted unwinding is still the first stop,
/// and the reason says that no bound is offered for it and why, beside the bound of the loop that has one.
#[test]
fn an_exhausted_unwinding_with_no_constant_trip_count_offers_no_bound_and_says_so() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let o = table(classes, "marked", "n >= 1100 && n <= 4096", "true", 256);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    let problem = o.problem.clone().expect("a reason");
    assert!(problem.starts_with("the unwinding of 2 loops was exhausted at --unwind 256, and that is the first stop: "), "{problem}");
    assert!(problem.contains("loops.Table.fillWide (line 22, pc 2), which goes round 1500 times: --unwind 1500 covers it"), "{problem}");
    assert!(problem.contains("loops.Table.marked (line 70, pc 11), for which no bound is offered: how often it goes round is no constant the checker reads off its code"), "{problem}");
    assert!(problem.ends_with("A larger --unwind follows more iterations exactly, and what follows may not be reached then"), "{problem}");
    assert!(!problem.contains("Run it again with --unwind"), "{problem}");
}

/// One helper has different budgets when called by an initializer and by ordinary code.
/// The JVM independently reads the value refuting the false assertion.
#[test]
fn only_concrete_initializers_have_the_extra_loop_budget() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let jvm = Command::new("java").arg("-cp").arg(classes).arg("loops.Table").output().unwrap();
    assert!(jvm.status.success());
    assert_eq!(jvm.stdout, b"128\n");
    for (method, post) in [("known", "result == 128"), ("failed", "result"), ("name", "result")] {
        let o = table(classes, method, "n == 0", post, 3);
        assert_eq!(o.verdict, Verdict::Verified, "{method}: {}", o.output);
        assert!(attempts(&o).is_empty(), "{method}: {:?}", attempts(&o));
    }
    let after_loose = table(classes, "afterLoose", "n >= 0 && n <= 10", "true", 3);
    assert_eq!(after_loose.verdict, Verdict::Verified, "afterLoose: {}", after_loose.output);
    let bad = table(classes, "known", "n == 0", "result == 127", 3);
    assert_eq!(bad.verdict, Verdict::Violation, "{}", bad.output);
    // Any other loop has the bound asked for, and runs out of it in the first attempt.
    for (method, post, verdict) in [
        ("variable", "result == 128", Verdict::Violation),
        ("late", "result == 128", Verdict::Violation),
        ("ordinary", "result == 128", Verdict::Verified),
        ("longLoop", "result == -763575777", Verdict::Unverifiable),
    ] {
        let o = table(classes, method, "n >= 50 && n <= 100", post, 3);
        assert_eq!(attempts(&o).first(), Some(&(UP, 3, false)), "{method}: {}", o.output);
        assert_eq!(o.verdict, verdict, "{method}: {}", o.output);
        if method == "longLoop" {
            let exhausted = &o.search.as_ref().unwrap().native.as_ref().unwrap().exhausted_unwinding;
            assert_eq!(exhausted[0].covering_unwind, Some(1025));
            assert!(o.output.contains("concrete initializer limit"), "{}", o.output);
        }
    }
    for method in ["encode", "decode"] {
        let o = table(classes, method, "n == 0", "true", 3);
        assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
        assert!(o.output.contains("UTF_16"), "{}", o.output);
    }
}

#[test]
fn total_integer_diagnostics_only_establish_the_exception_class() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for (method, post) in [("reported", "result"), ("content", "result != null")] {
        let out = table(classes, method, "true", post, 3);
        assert_eq!(out.verdict, Verdict::Verified, "{method}: {}", out.output);
    }
    for (method, post) in [("invalid", "result"), ("content", "result.length() > 3")] {
        let out = table(classes, method, "true", post, 3);
        assert_eq!(out.verdict, Verdict::Unverifiable, "{method}: {}", out.output);
    }
}

/// `loops.Cursors#METHOD` at `--unwind 1`: every operation but the first is one an invariant covers.
fn cursors(classes: &Path, method: &str, assume: &str) -> Outcome {
    let mut o = property::Options::new(&[classes.to_path_buf()], &format!("loops.Cursors#{method}"));
    o.engine = Engine::Native;
    o.jbmc = NO_JBMC.into();
    o.unwind = 1;
    o.assume = Some(assume.into());
    o.assert = Some("result".into());
    o.work = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("loops").join(format!("cursors-{method}")));
    run(&o)
}

/// A wrapper's count and its source's position are kept equal through any number of operations, of any limit, length
/// and progress per call, although no constructor sets the count; the record names the relation the proof rests on.
/// One search covers them all, from the loop's entry.
#[test]
fn two_numbers_that_move_together_are_related_through_any_number_of_iterations() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let o = cursors(classes, "together", "limit >= 0 && length >= limit && most >= 1 && steps >= 0");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let native = o.search.as_ref().and_then(|s| s.native.as_ref()).expect("the own checker's search");
    assert!(native.relations.iter().any(|r| r == "loops.Cursors.together at pc 26: Source.at = Limited.count"), "{:?}", native.relations);
    assert_eq!(attempts(&o), [(UP, 1, false), (ENTRY, 1, true)]);

    // The count that takes a request for what was given parts from the source when the source gives less.
    let o = cursors(classes, "parted", "limit >= 0 && length >= limit && most >= 1 && steps >= 0 && n >= 0");
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    let witness = o.counterexample.as_ref().expect("a witness");
    assert!(witness.input.contains("steps=0") && witness.input.contains("n=2"), "the least request that is not met: {}", witness.input);
}

/// A loop that copies an array is followed to its end where the solver says that the array is short, whatever becomes of the
/// others: what it copied is known in the loop after it, which goes round any number of times and is covered.
#[test]
fn a_short_copy_is_known_in_the_loop_after_it() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let o = cursors(classes, "copied", "mask == 255 && steps >= 0");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert_eq!(attempts(&o), [(UP, 1, false), (ENTRY, 1, true)]);
    let o = cursors(classes, "copied", "mask == 127 && steps >= 0");
    assert_eq!(o.verdict, Verdict::Violation, "a negative byte is another number: {}", o.output);
}

/// How far a position is into the last of many pieces is a difference that the code computes. It stays within the piece's room
/// through any number of steps, which no relation of two of the three numbers says.
#[test]
fn a_difference_is_related_to_a_third_number() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let o = cursors(classes, "inPieces", "room >= 0 && room <= 1024 && steps >= 0 && steps <= 1000000");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let native = o.search.as_ref().and_then(|s| s.native.as_ref()).expect("the own checker's search");
    assert!(native.relations.iter().any(|r| r == "loops.Cursors.inPieces at pc 11: Pieces.count - Pieces.start <= Pieces.room"), "{:?}", native.relations);
}

/// A wrapper that goes on counting once its source has ended keeps its relation with what holds instead: the count is
/// the position, or the position is the source's length. A flag that remembers the end is set only there.
#[test]
fn a_relation_that_ends_with_its_source_is_kept_with_what_holds_instead() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for (method, assume, kept) in [
        ("pastTheEnd", "limit >= 0 && length >= 0 && most >= 1 && steps >= 0", "loops.Cursors.pastTheEnd at pc 26: Source.at = Limited.count or Source.at >= pastTheEnd's local 1"),
        ("latched", "length >= 0 && steps >= 0", "loops.Cursors.latched at pc 22: Latched.ended <= 0 or Source.at >= latched's local 0"),
    ] {
        let o = cursors(classes, method, assume);
        assert_eq!(o.verdict, Verdict::Verified, "{method}: {}", o.output);
        let native = o.search.as_ref().and_then(|s| s.native.as_ref()).expect("the own checker's search");
        assert!(native.relations.iter().any(|r| r == kept), "{method}: {:?}", native.relations);
    }
    // A class with nothing to run when it is initialized may be met first in a late iteration.
    let o = cursors(classes, "metLate", "true");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
}

/// An array that is let go with its last unit has one left to give for as long as it is held: the place stays strictly below
/// the end, which comes before the array's own, through any number of reads. Let go one read later, it is read past the end.
#[test]
fn what_is_let_go_with_its_last_unit_has_one_left_while_it_is_held() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let room = "end >= 1 && end <= room && room <= 1000 && steps >= 0";
    let o = cursors(classes, "handed", &format!("{room} && late == 0"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let native = o.search.as_ref().and_then(|s| s.native.as_ref()).expect("the own checker's search");
    assert!(native.relations.iter().any(|r| r.ends_with(": Handed.at < Handed.end")), "{:?}", native.relations);
    let o = cursors(classes, "handed", &format!("{room} && late == 1"));
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
}

/// What a buffer holds is a piece of the text it was filled from. The invariant says which, for a text of any length, a buffer of any
/// room up to 1,000 and any number of reads. A buffer that is emptied at the end still holds the bytes, so that the reader is where
/// its source is as soon as nothing is left in the buffer.
#[test]
fn a_buffer_holds_a_piece_of_its_text_through_any_number_of_reads() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-cp").arg(classes).arg("loops.Buffers").output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "ok", "{}", String::from_utf8_lossy(&sampled.stderr));
    for (method, class) in [("reads", "Buffered"), ("empties", "Emptied")] {
        let mut o = property::Options::new(&[classes.to_path_buf()], &format!("loops.Buffers#{method}"));
        o.engine = Engine::Native;
        o.jbmc = NO_JBMC.into();
        o.unwind = 1;
        o.max_array_length = i32::MAX as u32;
        o.assume = Some("text != null && room >= 1 && room <= 1000 && steps >= 0".into());
        o.assert = Some("result".into());
        o.work = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("loops").join(format!("buffers-{method}")));
        let o = run(&o);
        assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
        let native = o.search.as_ref().and_then(|s| s.native.as_ref()).expect("the own checker's search");
        let kept = format!("loops.Buffers.{method} at pc 16: where the text in {class}.buffer begins = {class}.taken - how much text {class}.buffer holds");
        assert!(native.relations.contains(&kept), "{:?}", native.relations);
    }
}

/// A claim of a fixture whose texts, arrays and paces are of any length.
fn of_any_length(classes: &Path, target: &str, assume: &str, work: &str) -> Outcome {
    let mut o = property::Options::new(&[classes.to_path_buf()], &format!("loops.{target}"));
    o.engine = Engine::Native;
    o.jbmc = NO_JBMC.into();
    o.unwind = 1;
    o.max_array_length = i32::MAX as u32;
    o.assume = Some(assume.into());
    o.assert = Some("result".into());
    o.work = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("loops").join(work));
    run(&o)
}

/// What the invariants say that a proof rests on.
fn relations(o: &Outcome) -> Vec<String> {
    o.search.as_ref().and_then(|s| s.native.as_ref()).expect("the own checker's search").relations.clone()
}

/// Asks each claim of `loops.Slices` for the slice as the loop leaves it, which is proved, and with each of its flaws, which is refuted.
fn slices(classes: &Path, claims: &[(&str, &str, &[i32])]) {
    for (method, guard, flaws) in claims {
        for flaw in [&[0], *flaws].concat() {
            let o = of_any_length(classes, &format!("Slices#{method}"), &format!("{guard} && flaw == {flaw}"), &format!("slices-{}-{flaw}", &method[..6]));
            assert_eq!(o.verdict, if flaw == 0 { Verdict::Verified } else { Verdict::Violation }, "{method}, flaw {flaw}: {}", o.output);
        }
    }
}

/// Which slice of the array is asked for, which cell of it is looked at, and where in the text a reader stands.
const PLACE: &str = "p >= 0 && p <= text.length && off >= 0 && off <= into.length && len >= 0 && len <= into.length - off && cell >= 0 && cell < into.length";

/// What a loop lays down in a slice of the caller's array is one piece of the text, however many rounds it takes, and every other
/// place of the array is as it was. So it is of letters that are made of the text's bytes by a loop inside the loop. A flaw of one
/// length or place out of all is found: that a piece begins with what was laid down before the loop, and that it goes on without a
/// gap, are each proved and not read off samples.
#[test]
fn a_slice_is_one_piece_of_the_text_however_it_is_laid_down() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-cp").arg(classes).arg("loops.Slices").output().expect("java runs");
    assert!(String::from_utf8_lossy(&sampled.stdout).starts_with("ok"), "{}", String::from_utf8_lossy(&sampled.stderr));
    let twice = "room >= 1 && room <= 1000 && off >= 0 && off <= into.length && first >= 1 && first <= into.length - off && len >= 1 && len <= into.length - off - first && cell >= 0 && cell < into.length";
    slices(classes, &[
        ("reads(byte[], int, byte[], int, int, int, int, int)", twice, &[1, 2]),
        ("singly(byte[], int, byte[], int, int, int, int)", PLACE, &[6]),
        ("spells(byte[], int, char[], int, int, char[], int, int)", PLACE, &[7]),
    ]);
}

/// The same where each round lays down as many units as the source gives, which no two rounds need to have in common.
#[test]
fn a_slice_is_one_piece_of_the_text_however_long_its_parts_are() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    slices(classes, &[("pieces(byte[], int, byte[], int, int, char[], int, int)", PLACE, &[3, 4, 5])]);
}

/// A skip through a buffer: what is still to be skipped, the source's position, and how far the buffer's end is from its reader come to
/// one number, which the invariant names. No two of them say it. A flaw at one length out of all is found.
#[test]
fn what_three_numbers_come_to_carries_a_skip_through_a_buffer() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-cp").arg(classes).arg("loops.Skips").output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "ok true true false", "{}", String::from_utf8_lossy(&sampled.stderr));
    let method = "Skips#through(int, char[], int, long, long, boolean)";
    let guard = "length >= 0 && room >= 1 && room <= 1000 && first >= 0 && n >= 0";
    let o = of_any_length(classes, method, &format!("{guard} && !flawed"), "skips-through");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let come_to = |r: &String| ["Source.at", "skip's local 3", "(Buffer.end - Buffer.next)", " stays what it was"].iter().all(|part| r.contains(part));
    assert!(relations(&o).iter().any(come_to), "{:?}", relations(&o));
    let o = of_any_length(classes, method, &format!("{guard} && flawed"), "skips-through-flawed");
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
}

/// The loop asks whether the last skip gave nothing and whether something is left, and no state has a skip that gave something with
/// nothing left. The count that is made of both at the end is right because of that alone.
#[test]
fn what_a_loop_asks_of_two_numbers_is_said_of_both() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let method = "Skips#passes(int, char[], long, boolean)";
    let o = of_any_length(classes, method, "length >= 0 && n >= 0 && !flawed", "skips-passes");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(relations(&o).iter().any(|r| r.contains(" or ") && r.contains(" >= 1") && r.contains(" <= 0")), "{:?}", relations(&o));
    let o = of_any_length(classes, method, "length >= 0 && n >= 0 && flawed", "skips-passes-flawed");
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
}

/// A place that only goes on is never before where it was when the loop began, a number that the loop has in no local and no field. And a
/// loop is gone through once only where no input comes back to its head: one length out of all does here.
#[test]
fn a_place_that_goes_on_and_a_loop_gone_through_once() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let o = of_any_length(classes, "Skips#advances(int, char[], long, char[])", "length >= 0 && first >= 0", "skips-advances");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(relations(&o).iter().any(|r| r.ends_with("Source.at is no less than it was")), "{:?}", relations(&o));
    for (odd, verdict) in [("odd == 0", Verdict::Verified), ("odd == 977", Verdict::Violation)] {
        let o = of_any_length(classes, "Skips#once(int, int)", &format!("length >= 0 && {odd}"), "skips-once");
        assert_eq!(o.verdict, verdict, "{odd}: {}", o.output);
    }
}
