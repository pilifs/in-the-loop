//! Claims written in Java beyond the tool's own expression compiler, and what the own checker needs to run them:
//! String and `String[]` parameters, the String and StringBuilder methods a library's string code calls, lambdas
//! and the stream models, `java.util.regex` as far as a claim states a glob or a hash's shape with it, text as
//! bytes and digits, proofs by induction and checked summaries (`lib/src/claim.rs`, `lib/src/summary.rs`,
//! `lib/src/bmc/strings.rs`, `lib/src/bmc/regex.rs`, `lib/src/bmc/bytes.rs`).
//!
//! Each fixture method under `tests/fixtures/claims` returns whether the JDK's answer is the one a definition
//! written out over `charAt` gives, so a proof of `result` is a proof that the model and the definition agree on
//! every input of the bound; the same methods hold on a JVM by sampling, which `claims.Samples` does for the
//! methods of `B` (`lib/README.md`).

use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::OnceLock;

use jvmcontract::property::{self, Outcome};
use jvmcontract::{bmc, Engine, Verdict};

mod temurin_21;

const NO_JBMC: &str = "/nonexistent/jbmc";

fn has(program: &str) -> bool {
    let found = Command::new(program).arg("--version").output().map(|o| o.status.success()).unwrap_or(false);
    if !found {
        let skip = std::env::var("JVMCONTRACT_SKIP_MISSING_TOOLS").is_ok_and(|v| v == "1");
        assert!(skip, "{program} not found: put it on the PATH, or set JVMCONTRACT_SKIP_MISSING_TOOLS=1 to skip the tests that need it");
    }
    found
}

/// The fixtures, compiled once with their parameter names.
fn classes() -> Option<&'static Path> {
    static OUT: OnceLock<Option<PathBuf>> = OnceLock::new();
    OUT.get_or_init(|| {
        if !has("javac") || !has("java") {
            return None;
        }
        let sources = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/claims/claims");
        let out = temurin_21::tmp().join("claims-classes");
        let _ = std::fs::remove_dir_all(&out);
        std::fs::create_dir_all(&out).unwrap();
        let mut files: Vec<PathBuf> = std::fs::read_dir(&sources).unwrap().map(|e| e.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "java")).collect();
        files.sort();
        let status = Command::new("javac").args(["-g", "-proc:none", "-d"]).arg(&out).args(files).status().expect("javac runs");
        assert!(status.success(), "the claims fixtures compile");
        Some(out)
    })
    .as_deref()
}

/// Whether the JDK at hand is one of the two images used for the platform controls.
fn known_temurin_image() -> bool {
    let version = Command::new("java").arg("-version").output().unwrap();
    let release = String::from_utf8_lossy(&version.stderr);
    ["Temurin-21.0.13+9", "Temurin-25.0.5+8"].iter().any(|image| release.contains(image))
}

fn options(classes: &Path, target: &str, bound: u32, work: &str) -> property::Options {
    let mut o = property::Options::new(&[classes.to_path_buf()], target);
    o.engine = Engine::Native;
    o.jbmc = NO_JBMC.into();
    o.max_array_length = bound;
    o.work = Some(temurin_21::tmp().join("claims").join(work));
    o
}

fn run(o: &property::Options) -> Outcome {
    property::run(o).unwrap()
}

fn proved(classes: &Path, target: &str, bound: u32) {
    let o = run(&options(classes, target, bound, &target.replace(['.', '#'], "-")));
    assert_eq!(o.verdict, Verdict::Verified, "{target}: {}", o.output);
}

/// The fixtures for a test with a question for Java 21. Where that is this process's Java, they have to be there: the
/// test would leave its question out without a word.
fn classes_or_fail(pinned: bool) -> Option<&'static Path> {
    let classes = classes();
    assert!(!pinned || classes.is_some(), "Java 21 is here, but java or javac did not answer --version, so there are no fixtures");
    classes
}

/// Refuse only for this gap in this initializer, independently of line numbers in the fixture.
fn refused_only_for(o: &Outcome, gap: &str, table: &str) {
    let met: Vec<_> = o.search.iter().flat_map(|search| &search.gaps).collect();
    let site = format!("claims.ClassTableChecks${table}.<clinit>:");
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}: {}", o.target, o.output);
    assert!(matches!(met.as_slice(), [g] if g.id == gap && g.treatment == Some(bmc::gaps::GapTreatment::Refused)
        && matches!(g.sites.as_slice(), [s] if s.starts_with(&site))), "{}: {}", o.target, o.output);
    assert!(o.proof.is_none() && o.counterexample.is_none(), "{}: {}", o.target, o.output);
}

// guards: esc-1774fe349dca4d4481cd7a93d0ac09cd
/// A question for Java 21 that is made up for this, asked with stand-ins for every Java. It is asked under the image, or
/// the test fails, or says that it was skipped. None of the tests below that have such a question is started here.
#[test]
fn a_question_for_java_21_never_goes_unasked_without_a_word() {
    jvmcontract::tool_tier!();
    const NAME: &str = "a_question_for_java_21_never_goes_unasked_without_a_word";
    const ANSWER: &str = "JVMCONTRACT_TEST_ANSWER";
    if let Some(answer) = std::env::var_os(ANSWER) {
        // Started below, in the place of a test with a question.
        if temurin_21::here(NAME) {
            assert!(Path::new(&answer).parent().unwrap().is_dir(), "the question fails");
            let Some(_) = classes_or_fail(true) else { return };
            std::fs::write(answer, "asked").unwrap();
        }
        return;
    }
    let scratch = tempfile::tempdir().unwrap();
    let stand_ins = |bin: &Path, tools: &[(&str, &str)]| {
        std::fs::create_dir_all(bin).unwrap();
        for (tool, text) in tools {
            jvmcontract::test_tier::program(&bin.join(tool), &format!("#!/bin/sh\n{text}\n"));
        }
    };
    let (is_25, is_21) = ("echo Temurin-25.0.5+8 >&2", "echo Temurin-21.0.13+9 >&2");
    stand_ins(&scratch.path().join("25"), &[("java", is_25), ("javac", ""), ("jar", "")]);
    stand_ins(&scratch.path().join("21 without javac"), &[("java", is_21), ("jar", "")]);
    // It gives its version to the first question for it and not to the one before the fixtures are compiled.
    stand_ins(&scratch.path().join("21 that stops"), &[("java", &format!("[ $1 = -version ] && {is_21}")), ("javac", ""), ("jar", "")]);
    for (home, java, javac) in [("whole", is_21, ""), ("other", "echo Temurin-21.0.12+8 >&2", ""), ("broken javac", is_21, "exit 1"),
                                ("broken java", "echo Temurin-21.0.13+9 >&2; exit 1", "")] {
        stand_ins(&scratch.path().join(home).join(".sdkman/candidates/java/21.0.13.0+9-tem/bin"), &[("java", java), ("javac", javac), ("jar", "")]);
    }
    let (skipped, needs, not_it) = ("skipped: what is asked under Java 21", "needs Temurin-21.0.13+9", "has another Java, or not all its tools");
    for (default, home, skip, passes, says) in [
        ("25", "whole", "0", true, ""),
        ("25", "missing", "0", false, needs),
        ("25", "missing", "1", true, skipped),
        ("25", "other", "1", false, not_it),
        ("25", "broken javac", "1", false, not_it),
        ("25", "broken java", "1", false, not_it),
        ("21 without javac", "whole", "1", true, ""),
        ("21 without javac", "missing", "0", false, needs),
        ("21 without javac", "missing", "1", true, skipped),
        ("21 that stops", "missing", "1", false, "there are no fixtures"),
        // The question itself fails under the image, because its answer has no folder. No files are made before that.
        ("25", "whole", "no folder", false, "the question fails"),
    ] {
        let case = format!("default {default}, home {home}, skip {skip}");
        let answer = scratch.path().join(if skip == "no folder" { "none/answer" } else { "answer" });
        let _ = std::fs::remove_file(&answer);
        // Without `--nocapture`, so that a skip counts only if an ordinary run shows it.
        let ran = Command::new(std::env::current_exe().unwrap()).args(["--exact", NAME])
            .env("PATH", scratch.path().join(default)).env("HOME", scratch.path().join(home)).env("JVMCONTRACT_SKIP_MISSING_TOOLS", skip)
            .env(ANSWER, &answer).env_remove("JAVA_HOME").env_remove(temurin_21::STARTED).output().unwrap();
        let said = format!("{}{}", String::from_utf8_lossy(&ran.stdout), String::from_utf8_lossy(&ran.stderr));
        assert_eq!((ran.status.success(), answer.is_file()), (passes, passes && says.is_empty()), "{case}:\n{said}");
        assert!(said.contains(says), "{case}:\n{said}");
    }
}

// guards: esc-7e8672444dff4391b6a8ec2060fc3ec5
#[test]
fn class_lookup_folds_and_local_resource_order_match_the_launch() {
    jvmcontract::tool_tier!();
    let pinned = temurin_21::here("class_lookup_folds_and_local_resource_order_match_the_launch");
    let Some(classes) = classes_or_fail(pinned) else { return };
    let scratch = tempfile::tempdir().unwrap();
    let entry = "META-INF/ordinal.fixture";
    std::fs::create_dir(scratch.path().join("META-INF")).unwrap();
    let mut jars = Vec::new();
    for (name, bytes) in [("first.jar", &[254, 17][..]), ("second.jar", &[34][..])] {
        let jar = scratch.path().join(name);
        std::fs::write(scratch.path().join(entry), bytes).unwrap();
        let mut pack = Command::new("jar");
        pack.arg("cf").arg(&jar).arg("-C").arg(scratch.path()).arg(entry);
        if name == "first.jar" {
            for (file, body) in [("META-INF/good.fixture", "# comment\r\nAa=1\nBB=1\\\r\n  2\nAa=second"),
                                 ("META-INF/bad.fixture", "bad=\\u00xx\nunread=yes\nlast=value")] {
                std::fs::write(scratch.path().join(file), body).unwrap();
                pack.arg("-C").arg(scratch.path()).arg(file);
            }
        }
        assert!(pack.status().unwrap().success());
        jars.push(jar);
    }
    let cp = std::env::join_paths(std::iter::once(classes).chain(jars.iter().map(PathBuf::as_path))).unwrap();
    for args in [&[][..], &["-XX:+UnlockExperimentalVMOptions", "-XX:hashCode=2"][..]] {
        let mut java = Command::new("java");
        java.args(args).arg("-cp").arg(&cp).arg("claims.ClassTableChecks");
        if !args.is_empty() { java.arg("collide"); }
        assert!(java.status().unwrap().success());
    }
    if !pinned { return; }
    for (method, gap) in [("properties", None), ("abandonedRefill", Some("physical cursor")), ("externalRefill", Some("bulk"))] {
        let mut o = options(classes, &format!("claims.ClassTableChecks#{method}"), 8192, method);
        o.classpath = jars.clone();
        o.unwind = 128;
        let result = run(&o);
        if let Some(reason) = gap {
            assert_eq!(result.verdict, Verdict::Unverifiable, "{method}: {}", result.output);
            assert!(result.output.contains(reason), "{method}: {}", result.output);
        } else {
            assert_eq!(result.verdict, Verdict::Verified, "{method}: {}", result.output);
        }
    }
    let check = |method: &str| {
        let mut o = options(classes, &format!("claims.ClassTableChecks#{method}"), 64, method);
        o.classpath = jars.clone();
        run(&o)
    };
    for method in ["lookups", "classSet", "orderedSet", "resources", "genericInterfaces", "nestedArgument"] {
        let result = check(method);
        assert_eq!(result.verdict, Verdict::Verified, "{method}: {}", result.output);
    }
    let wrong = check("wrongLookup");
    assert_eq!(wrong.verdict, Verdict::Violation, "wrongLookup: {}", wrong.output);

    let entries = "jdk-reference-method:java.util.Map.entrySet()Ljava/util/Set;@jdk-21.0.13";
    let values = "jdk-reference-method:java.util.Map.values()Ljava/util/Collection;@jdk-21.0.13";
    for (method, table) in [("lastWriter", "Tied"), ("reversedWriter", "Reversed"), ("lostEntry", "Changed"),
                            ("lostNull", "NullValue"), ("equalNames", "OtherMap")] {
        refused_only_for(&check(method), entries, table);
    }
    refused_only_for(&check("staleView"), values, "Viewed");

    // This time initialization must succeed. Only the attempt to iterate the result is unsupported.
    let order = check("exportedOrder");
    assert_eq!(order.verdict, Verdict::Unverifiable, "exportedOrder: {}", order.output);
    assert!(order.problem.as_deref().is_some_and(|p| p.contains("IdentityHashMap.entrySet()") &&
        p.contains("outside the unordered class lookup table")), "exportedOrder: {}", order.output);
    let mut reversed = options(classes, "claims.ClassTableChecks#resources", 64, "reversed-resources");
    reversed.classpath = jars.into_iter().rev().collect();
    assert_eq!(run(&reversed).verdict, Verdict::Violation);
}

#[test]
fn spring_cache_entries_writers_and_zones_follow_the_original_jvm() {
    jvmcontract::tool_tier!();
    let pinned = temurin_21::here("spring_cache_entries_writers_and_zones_follow_the_original_jvm");
    let Some(classes) = classes_or_fail(pinned) else { return };
    for settings in [&["-XX:-CompactStrings"][..], &["-Dline.separator=\r\n"], &["-Dline.separator=|"]] {
        assert!(Command::new("java").args(settings).arg("-cp").arg(classes).arg("claims.SpringStartup").status().unwrap().success());
    }
    proved(classes, "claims.SpringStartup#indexSize", 32);
    proved(classes, "claims.SpringStartup#cacheKeys", 32);
    proved(classes, "claims.SpringStartup#mapCallbacks", 32);
    if pinned {
        for method in ["queueState", "queueDelivery", "arrayForEach", "nestedHolds", "zones", "writeRanges", "guardedLines"] {
            proved(classes, &format!("claims.SpringStartup#{method}"), 128);
        }
        let custom = run(&options(classes, "claims.SpringStartup#excludesCRLF", 16, "platform-separator"));
        assert_eq!(custom.verdict, Verdict::Unverifiable, "{}", custom.output);
        assert!(custom.output.contains("initial line separator"), "{}", custom.output);
        let result = run(&options(classes, "claims.SpringStartup#registeredQueue", 16, "registered-reference"));
        assert_eq!(result.verdict, Verdict::Unverifiable, "{}", result.output);
        assert!(result.output.contains("reachabilityFence"), "{}", result.output);
    }
}

#[test]
fn fresh_thread_local_and_declared_member_metadata_match_the_selected_jvm() {
    jvmcontract::tool_tier!();
    let pinned = temurin_21::here("fresh_thread_local_and_declared_member_metadata_match_the_selected_jvm");
    let Some(classes) = classes_or_fail(pinned) else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.SpringStartup").status().unwrap().success());
    proved(classes, "claims.SpringStartup#split", 16);
    proved(classes, "claims.SpringStartup#locks", 16);
    let keys = known_temurin_image();
    if keys {
        proved(classes, "claims.SpringStartup#writer", 32);
        proved(classes, "claims.SpringStartup#membership", 8);
    }
    for (method, known, boundary) in [("metadata", pinned, "java.lang.Class.getMethod"), ("bindings", keys, "java.lang.ThreadLocal.<init>"),
                                      ("overridingInitialValue", keys, "java.lang.ThreadLocal.<init>"), ("supplied", keys, "java.lang.ThreadLocal.<init>")] {
        let result = run(&options(classes, &format!("claims.SpringStartup#{method}"), 16, method));
        if known {
            assert_eq!(result.verdict, Verdict::Verified, "{}", result.output);
        } else {
            assert_eq!(result.verdict, Verdict::Unverifiable, "{}", result.output);
            assert!(result.output.contains(boundary), "{}", result.output);
        }
    }
}

#[test]
fn the_string_and_builder_methods_are_the_definitions_written_out_over_char_at() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for method in ["indexOfString", "indexOfChar", "lastIndexOfPoint", "substring", "endsWith", "lower", "builder", "deleteClamps", "longBuilder"] {
        proved(classes, &format!("claims.T#{method}"), 3);
    }
    proved(classes, "claims.S#ends", 3);
    proved(classes, "claims.T#builderSlice", 3);
    let version = Command::new("java").arg("-version").output().unwrap();
    let release = String::from_utf8_lossy(&version.stderr);
    if release.contains("Temurin-21.0.13+9") || release.contains("Temurin-25.0.5+8") {
        proved(classes, "claims.T#integerText", 3);
    }
    // `toLowerCase` reads the default locale: the proof says which it takes for granted.
    let o = run(&options(classes, "claims.T#lower", 2, "lower-stated"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let stated = o.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text.contains("the default locale's language is not Turkish, Azeri or Lithuanian")), "{:?}", stated.assumptions);
    // A method of a builder the engine has no model of is the JDK call it was: refused under strict, and under
    // assume the builder's content is no longer the engine's to read, whatever the gap is assumed to do.
    let mut assumed = options(classes, "claims.T#reversed", 2, "reversed-assumed");
    assumed.gaps = jvmcontract::bmc::gaps::GapMode::Assume;
    for (o, why) in [(run(&options(classes, "claims.T#reversed", 2, "reversed")), "java.lang.StringBuilder.reverse()"), (run(&assumed), "on a builder made or changed by a call the engine does not model")] {
        assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
        assert!(o.output.contains(why), "{}", o.output);
    }
}

#[test]
fn a_string_array_parameter_is_strings_of_their_own_or_null_and_a_witness_runs_on_a_jvm() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let mut o = options(classes, "claims.S#count", 2, "count");
    o.assert = Some("result == 0".into());
    let o = run(&o);
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    let witness = o.counterexample.as_ref().expect("a witness");
    assert!(witness.input.contains("\"\""), "an array with an empty String: {}", witness.input);
    assert!(o.domain.as_deref().unwrap_or_default().contains("a: String[] of length ≤ 2, not null, each element a String of ≤ 2 code units of its own or null"), "{:?}", o.domain);
}

#[test]
fn lambdas_method_references_and_the_stream_models_run_as_the_loops_they_stand_for() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for method in ["lambda", "streams", "chars", "range", "mapped", "optional", "boxedCallbacks", "emptyCollections", "ignoredLambdaClass", "reflectiveRows", "whitespace", "reverseList"] {
        proved(classes, &format!("claims.L#{method}"), 3);
    }
    let image = Command::new("java").arg("-cp").arg(classes).args(["claims.L", "cache-image"]).output().unwrap();
    assert!(image.status.success());
    if matches!(image.stdout.as_slice(),
        b"72bfbbe1f2885dbd5565cf63195e776a2ca3fc3807a8d8292f50bc8a06a927aa"
        | b"b9dd4690cd66026e282baa47deb2d5f60e9cffd843b34027cda4898da3d1141b") {
        for (high, expected) in [("127", "false/false"), ("407", "true/false"), ("512", "true/true")] {
            let actual = Command::new("java").arg(format!("-XX:AutoBoxCacheMax={high}"))
                .arg("-cp").arg(classes).arg("claims.L").output().unwrap();
            assert!(actual.status.success());
            assert_eq!(String::from_utf8_lossy(&actual.stdout), expected);
        }
        proved(classes, "claims.L#optionalIntegerCache", 3);
        proved(classes, "claims.L#symbolicBoxes", 3);
        for method in ["alwaysCached407", "neverCached407"] {
            let outcome = run(&options(classes, &format!("claims.L#{method}"), 3, method));
            assert_ne!(outcome.verdict, Verdict::Verified, "the VM can choose either identity");
        }
    }
}

#[test]
fn a_glob_stated_with_the_regex_library_matches_as_the_matcher_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for method in ["parts", "constant", "exact", "ignoringCase", "caseRanges"] {
        proved(classes, &format!("claims.R#{method}"), 3);
    }
}

/// What a password check does with a hash's text (`lib/src/bmc/bytes.rs`, the constant regexes of
/// `lib/src/bmc/regex.rs`, a builder's appends): each model is its definition written out, on every input of the
/// bound, and each definition is the JDK's method on a JVM, on samples.
#[test]
fn text_as_bytes_and_digits_and_a_hashs_shape_are_the_definitions_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for method in ["utf8", "named", "equal", "copied", "parsed", "appended", "digits", "excluded"] {
        proved(classes, &format!("claims.B#{method}"), 3);
    }
    for method in ["shaped", "anchored"] {
        proved(classes, &format!("claims.B#{method}"), 9);
    }
    let sampled = Command::new("java").arg("-cp").arg(classes).args(["claims.Samples", "20000"]).output().expect("java runs");
    assert!(sampled.status.success(), "{}", String::from_utf8_lossy(&sampled.stderr));
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "all hold on 20000 samples");
    // What the models do not say stays the JDK's call: another charset's object, a digit outside ASCII.
    for (method, why) in [("latin", "reads static field java.nio.charset.StandardCharsets.ISO_8859_1"), ("latinNamed", "java.lang.String.getBytes"), ("unicodeDigits", "jdk-static-method:java.lang.Integer.parseInt(Ljava/lang/String;)I")] {
        let o = run(&options(classes, &format!("claims.B#{method}"), 3, method));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
        assert!(o.output.contains(why), "{}", o.output);
    }
}

/// Lower-casing under a locale that is an input (`lib/src/bmc/locale.rs`): the default locale a path sets is state,
/// a Locale picked from a table at a computed index is a choice among its cells and splits no path, and Turkish and
/// Azeri lower `I` to the dotless i. Each model is its definition written out, on every index and every ASCII String
/// of the bound, and each definition is the JDK's on a JVM, on samples (`Samples`, with the bytes' definitions).
/// What the model does not say is refused by name.
#[test]
fn lower_casing_under_a_locale_that_is_an_input_is_the_definition_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for method in ["given", "underTheDefault", "nulls", "itself"] {
        let o = run(&options(classes, &format!("claims.C#{method}"), 3, &format!("C-{method}")));
        assert_eq!(o.verdict, Verdict::Verified, "{method}: {}", o.output);
        // The locale is read from what the path set: nothing is assumed of the JVM's own default.
        let assumed = o.stated.as_ref().is_some_and(|s| s.assumptions.iter().any(|a| a.text.contains("the default locale's language is not Turkish")));
        assert!(!assumed, "{method}: {:?}", o.stated.map(|s| s.assumptions));
    }
    // A wrong claim is refuted on a Turkish or Azeri locale, and the witness is run on a JVM.
    let mut wrong = options(classes, "claims.C#given", 3, "C-given-wrong");
    wrong.assume = Some("k >= 0 && k < 8".into());
    wrong.assert = Some("result && (!s.equals(\"I\") || s.toLowerCase(claims.C.LOCALES[k]).equals(\"i\"))".into());
    let o = run(&wrong);
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    assert!(o.output.contains("run on a JVM") && ["k=2", "k=3", "k=6"].iter().any(|k| o.output.contains(k)), "{}", o.output);
    // Whether two Locales are one object is refused by name; a Locale another constructor made is one the engine
    // knows nothing of, and with that constructor assumed, `toLowerCase()` under it is the JDK's call, a gap.
    let o = run(&options(classes, "claims.C#identical", 3, "C-identical"));
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.output.contains("a comparison of two Locale objects by reference"), "{}", o.output);
    for (method, gap) in [("underAnUnknownDefault", "jdk-constructor:java.util.Locale.<init>(Ljava/lang/String;)V"), ("outsideAscii", "jdk-reference-method:java.lang.String.toLowerCase(Ljava/util/Locale;)Ljava/lang/String;")] {
        let o = run(&options(classes, &format!("claims.C#{method}"), 3, &format!("C-{method}")));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
        assert!(o.output.contains(gap), "{}", o.output);
    }
    let mut assumed = options(classes, "claims.C#underAnUnknownDefault", 3, "C-unknown-assumed");
    assumed.gaps = jvmcontract::bmc::gaps::GapMode::Assume;
    let o = run(&assumed);
    assert!(o.output.contains("java.lang.String.toLowerCase()") && o.output.contains("java.util.Locale.<init>"), "{}", o.output);
}

/// The one gap example 286's fixed protected-state task meets on its real path under the frozen claim (job
/// 20261117-222610; the example's `records/refusals/fixed-protected-state-mutation-beside-route.json`):
/// `field.toLowerCase()` in `DataBinder.isAllowed` of a String with a unit outside ASCII, which the checker leaves
/// the JDK's call (`lib/src/bmc/strings.rs`). `claims.C#loweredToAge` is the decision that call serves, true for
/// every String on a JVM: no code point outside ASCII lowers to `a`, `g` or `e` under any locale of the table (the
/// fixture's `main` sweeps them all). Over ASCII Strings it is proved, under the locale assumption. The gap is closed
/// when the first check below is proved, with no assumption beyond the locale's: then rerun 286's task at bound 8.
#[test]
fn lowering_outside_ascii_is_the_one_gap_286s_fixed_protected_state_task_stops_at() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let swept = Command::new("java").args(["-XX:-UsePerfData", "-cp"]).arg(classes).arg("claims.C").output().expect("java runs");
    assert!(swept.status.success(), "{}", String::from_utf8_lossy(&swept.stderr));
    assert_eq!(String::from_utf8_lossy(&swept.stdout).trim(), "no code point outside ASCII lowers to a, g or e");
    let o = run(&options(classes, "claims.C#loweredToAge", 3, "C-loweredToAge"));
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.output.contains("jdk-reference-method:java.lang.String.toLowerCase()Ljava/lang/String;"), "{}", o.output);
    let mut ascii = options(classes, "claims.C#loweredToAge", 3, "C-loweredToAge-ascii");
    ascii.assume = Some("s.chars().allMatch(c -> c < 128)".into());
    let o = run(&ascii);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let stated = o.stated.map(|s| s.assumptions).unwrap_or_default();
    assert!(stated.iter().any(|a| a.text == jvmcontract::bmc::strings::LOCALE_ASSUMPTION), "{stated:?}");
}

/// A protective pattern that is an input (`Engine::literal_then_any` in `lib/src/bmc/regex.rs`): characters that
/// stand for themselves followed by `.*`, under each combination of `CASE_INSENSITIVE` and `DOTALL`, either chosen by
/// an input, on any String, line terminators and surrogates included. Each model is its definition written out, on
/// every input of the bound, and each definition is the JDK's on a JVM, on samples (`Samples`). The rule is taken
/// only where the solver shows the pattern to be of the family: any other pattern, and any other flag, is the
/// JDK's call, refused by name. With it, what such a claim asks besides: whether an ASCII char is a letter, and
/// that a logger logs nothing below `INFO`, which the run states as an assumption.
#[test]
fn a_literal_followed_by_any_that_is_an_input_matches_as_the_definition_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for method in ["exact", "exactDotall", "folded", "foldedDotall", "chosen", "constant"] {
        let o = run(&options(classes, &format!("claims.P#{method}"), 4, &format!("P-{method}")));
        assert_eq!(o.verdict, Verdict::Verified, "{method}: {}", o.output);
    }
    // A wrong claim is refuted on a line terminator after the literal, and the witness is run on a JVM.
    let mut wrong = options(classes, "claims.P#exact", 4, "P-exact-wrong");
    wrong.assume = Some("p.equals(\"/a.*\")".into());
    wrong.assert = Some("result && (!s.startsWith(\"/a\") || java.util.regex.Pattern.compile(p, 0).matcher(s).matches())".into());
    let o = run(&wrong);
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    assert!(o.output.contains("run on a JVM"), "{}", o.output);
    for method in ["anyPattern", "anyBeforeTheDot", "anotherFlag"] {
        let o = run(&options(classes, &format!("claims.P#{method}"), 4, &format!("P-{method}")));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{method}: {}", o.output);
        assert!(o.output.contains("jdk-static-method:java.util.regex.Pattern.compile(Ljava/lang/String;I)Ljava/util/regex/Pattern;"), "{method}: {}", o.output);
    }
    let o = run(&options(classes, "claims.P#dotInside", 4, "P-dotInside"));
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.output.contains("jdk-primitive-method:java.lang.String.matches(Ljava/lang/String;)Z"), "{}", o.output);
    for (method, jdk) in [("letter", "isLetter"), ("letterOrDigit", "isLetterOrDigit")] {
        proved(classes, &format!("claims.P#{method}"), 3);
        let outside = format!("{method}OutsideAscii");
        let o = run(&options(classes, &format!("claims.P#{outside}"), 3, &format!("P-{outside}")));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
        assert!(o.output.contains(&format!("jdk-static-method:java.lang.Character.{jdk}(C)Z")), "{}", o.output);
    }
    let o = run(&options(classes, "claims.P#quiet", 3, "P-quiet"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let stated = o.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text.contains("nothing below INFO is logged")), "{:?}", stated.assumptions);
}

/// A line logged at WARNING as Spring's logging adapter logs one (example 287's encoder, for a stored hash that is
/// empty or not bcrypt's) returns normally under the default logging configuration, which the result states. What
/// would make logging observable stops the proof where it is set up: a level, a filter or a handler set on a
/// logger, and a record that writes elsewhere when the handler formats it. On a JVM each of those four returns false
/// or throws, where a model that took logging for granted would prove it true.
#[test]
fn a_line_logged_at_warning_returns_normally_and_what_would_make_logging_observable_stops_the_proof() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for method in ["loud", "warned", "nulls"] {
        let o = run(&options(classes, &format!("claims.Logged#{method}"), 3, &format!("Logged-{method}")));
        assert_eq!(o.verdict, Verdict::Verified, "{method}: {}", o.output);
        let stated = o.stated.as_ref().expect("a statement");
        if method != "nulls" {
            assert!(stated.assumptions.iter().any(|a| a.text.contains("true for INFO, WARNING and SEVERE")), "{method}: {:?}", stated.assumptions);
        }
        if method == "warned" {
            assert!(stated.assumptions.iter().any(|a| a.text.contains("no logger has a filter, a handler of its own or a resource bundle")), "{:?}", stated.assumptions);
        }
    }
    for (method, stop) in [
        ("off", "java.util.logging.Level.OFF"),
        ("counted", "java.util.logging.Logger.log(Ljava/util/logging/LogRecord;)V"),
        ("levelled", "java.util.logging.Logger.setLevel"),
        ("filtered", "java.util.logging.Logger.setFilter"),
        ("handled", "java.util.logging.Handler.<init>"),
    ] {
        let o = run(&options(classes, &format!("claims.Logged#{method}"), 3, &format!("Logged-{method}")));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{method}: {}", o.output);
        assert!(o.output.contains(stop), "{method}: {}", o.output);
    }
    let described = run(&options(classes, "claims.Logged#described", 3, "Logged-described"));
    assert_eq!(described.verdict, Verdict::Violation, "{}", described.output);
}

/// A throws clause's condition is Java as the assumption and the assertion are: one over a String's bytes is
/// compiled by javac, proved, and a wrong one refuted on a witness the harness fails on a JVM.
#[test]
fn a_throws_clause_over_a_strings_bytes_is_compiled_by_javac_and_checked() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let bytes = "s.getBytes(java.nio.charset.StandardCharsets.UTF_8).length";
    let mut o = options(classes, "claims.B#guarded", 3, "guarded");
    o.assert = Some("result <= 2".into());
    o.throws = vec![format!("java.lang.IllegalArgumentException when {bytes} > 2")];
    let o = run(&o);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(o.output.contains(&format!("throws java.lang.IllegalArgumentException when {bytes} > 2")), "{}", o.output);
    let mut wrong = options(classes, "claims.B#guarded", 3, "guarded-wrong");
    wrong.assert = Some("true".into());
    wrong.throws = vec![format!("java.lang.IllegalArgumentException when {bytes} > 3")];
    let o = run(&wrong);
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    assert!(o.output.contains("run on a JVM"), "{}", o.output);
}

/// What a library asks of the JVM before anything else, as far as Spring Security's encoder does: a String's own
/// What a registry that looks through a servlet context's registrations asks of the JDK (`claims.M`, example 290):
/// a stream over an int array, a number in a name, a `LinkedHashMap`'s values in order with their fail-fast
/// iterator, the list `Arrays.asList` makes of an array, a class by its name with its initialization, whether one class is below another, and the thread's
/// context class loader, each against its definition on every input of the bound.
#[test]
fn registrations_in_order_and_classes_by_name_are_the_definitions_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for method in ["ints", "numbered", "ordered", "failsFast", "listed", "emptied", "loaded", "erroneous", "assignable"] {
        proved(classes, &format!("claims.M#{method}"), 3);
    }
    let o = run(&options(classes, "claims.M#threaded", 3, "threaded"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let stated = o.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text.contains("whose context class loader is the class loader of the check's class path")), "{:?}", stated.assumptions);
}

/// An initializer the checker cannot finish (`claims.Tables`: an `IdentityHashMap` and a load factor) is a gap,
/// and with `--observed-initializer` the state a JVM left: what the observation holds is read as the JVM has it,
/// the result says what it rests on, and a field it holds no value of is refused by name. A class it initialized
/// that holds a lambda (`claims.Hooked`) is bound as it is alone, whatever address the JVM put in the lambda's name.
#[test]
fn an_observed_initializer_gives_the_state_a_jvm_left_and_the_result_says_so() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let unobserved = run(&options(classes, "claims.M#observed", 3, "unobserved"));
    assert_eq!(unobserved.verdict, Verdict::Unverifiable, "{}", unobserved.output);
    assert!(unobserved.output.contains("class-initializer:claims.Tables.<clinit>()V")
        || (unobserved.output.contains("jdk-constructor:java.util.HashMap.<init>(IF)V") && unobserved.output.contains("at claims.Tables.<clinit>")),
        "{}", unobserved.output);

    let observing = |target: &str, work: &str, class: &str| {
        let mut o = options(classes, target, 3, work);
        o.observed_initializers = vec![class.to_string()];
        o
    };
    let o = run(&observing("claims.M#observed", "observed", "claims.Tables"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let stated = o.stated.as_ref().expect("a statement");
    let rests_on = "the class initializer of claims.Tables was not run by the checker: its static state is the one a JVM (JDK ";
    assert!(stated.assumptions.iter().any(|a| a.text.starts_with(rests_on) && a.text.contains("it is taken to leave that state in every run")), "{:?}", stated.assumptions);

    let unheld = run(&observing("claims.M#unheld", "unheld", "claims.Tables"));
    assert_eq!(unheld.verdict, Verdict::Unverifiable, "{}", unheld.output);
    assert!(unheld.output.contains("reads the static field claims.Tables.WRAPPERS, which the class's observed initializer left as an object of java.util.IdentityHashMap"), "{}", unheld.output);

    // A class of a JDK package on the class path: the JDK's to the checker, and its statics no check's to read,
    // unless its initializer is observed, which a class below it then waits for.
    let taken_for_the_jdks = run(&options(classes, "claims.M#served", 3, "served-unobserved"));
    assert_eq!(taken_for_the_jdks.verdict, Verdict::Unverifiable, "{}", taken_for_the_jdks.output);
    let served = run(&observing("claims.M#served", "served", "javax.claims.Library"));
    assert_eq!(served.verdict, Verdict::Verified, "{}", served.output);
    assert!(served.stated.as_ref().expect("a statement").assumptions.iter().any(|a| a.text.starts_with("the class initializer of javax.claims.Library was not run by the checker")), "{}", served.output);

    // An initializer that throws on the JVM, and a class the class path does not have, are no observation.
    let threw = property::run(&observing("claims.M#thrown", "thrown", "claims.Fails")).unwrap_err().to_string();
    assert!(threw.contains("--observed-initializer claims.Fails: on the JVM the class's initialization threw java.lang.IllegalStateException"), "{threw}");
    let absent = property::run(&observing("claims.M#thrown", "absent", "claims.Absent")).unwrap_err().to_string();
    assert!(absent.contains("--observed-initializer claims.Absent") && absent.contains("java.lang.ClassNotFoundException"), "{absent}");
    // An initializer that initializes a class holding a lambda: the lambda's hidden class is named alike in the
    // observation and in the run of that class alone, though the JVM's address in its name is not.
    let hooked = run(&observing("claims.Hooking#hooked", "hooked", "claims.Hooked"));
    assert_eq!(hooked.verdict, Verdict::Verified, "{}", hooked.output);
    let mut cached = observing("claims.M#observed", "cached", "claims.Tables");
    cached.cache = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("claims").join("no-cache"));
    assert!(property::run(&cached).unwrap_err().to_string().contains("--observed-initializer with --cache"));
}

/// An observation made with a relative `--work`, from a directory other than the class path's: the observer's JVM
/// runs in the work folder, so the log of its class initializations, and the path the observer is given to read it,
/// must not be taken relative to that folder (job `20261117-181750`: "Invalid -Xlog option", no observation).
#[test]
fn an_observed_initializer_is_observed_with_a_relative_work_folder() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let here = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("claims").join("relative-work");
    let _ = std::fs::remove_dir_all(&here);
    std::fs::create_dir_all(&here).unwrap();
    let out = Command::new(env!("CARGO_BIN_EXE_jvmcontract"))
        .current_dir(&here)
        .args(["prove", "claims.M#observed", "--observed-initializer", "claims.Tables", "--engine", "native", "--jbmc", NO_JBMC, "--max-array-length", "3", "--details", "--work", "work/observed", "--classes"])
        .arg(classes)
        .output()
        .unwrap();
    let said = String::from_utf8_lossy(&out.stdout).to_string() + &String::from_utf8_lossy(&out.stderr);
    assert!(said.starts_with("✓") && said.contains("the class initializer of claims.Tables was not run by the checker"), "{said}");
    assert!(here.join("work/observed/observed/claims.Tables.init.log").is_file(), "the log is in the work folder: {said}");
}

#[test]
fn utf16_encoding_preserves_code_units_and_rejects_invalid_points_before_writing() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.UnicodePoints").status().unwrap().success());
    for method in ["encoding", "block"] {
        proved(classes, &format!("claims.UnicodePoints#{method}"), 3);
    }
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut interpreter = Machine::new(&cp);
    for c in [-1, 0, 0xd800, 0xdc00, 0xffff, 0x10000, 0x2070e, 0x10ffff, 0x110000] {
        assert_eq!(interpreter.call_static("claims/UnicodePoints", "encoding", "(I)Z", vec![Value::Int(c)]).unwrap(), Some(Value::Int(1)));
    }
}

/// The interpreter replays witnesses, so it answers for `Character` and for texts compared whatever their case as a JVM
/// does, or not at all: past U+00FF the answers are in the tables of the JDK's Unicode version.
#[test]
fn the_interpreter_says_of_a_character_what_a_jvm_says_or_nothing() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Fault, Machine, Value};
    let Some(classes) = classes() else { return };
    let jvm = Command::new("java").arg("-cp").arg(classes).arg("claims.Characters").output().unwrap();
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut interpreter = Machine::new(&cp);
    let mut wrong = Vec::new();
    let answers = String::from_utf8(jvm.stdout).unwrap();
    assert_eq!(answers.lines().count(), 15 * 262);
    for line in answers.lines() {
        let [question, unit, said] = line.split(' ').map(|n| n.parse::<i32>().unwrap()).collect::<Vec<_>>()[..] else { panic!("{line}") };
        match interpreter.call_static("claims/Characters", "answer", "(II)I", vec![Value::Int(question), Value::Int(unit)]) {
            Ok(Some(Value::Int(n))) if n == said => {}
            Err(Fault::Unsupported(_)) if unit > 0xFF => {}
            other => wrong.push(format!("question {question} of U+{unit:04X}: a JVM says {said}, the interpreter {other:?}")),
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

#[test]
fn enum_order_checks_the_declaring_class_on_the_jvm_in_proof_and_in_replay() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.EnumOrder").status().unwrap().success());
    proved(classes, "claims.EnumOrder#order", 3);
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut interpreter = Machine::new(&cp);
    for pick in [0, 1] {
        assert_eq!(interpreter.call_static("claims/EnumOrder", "order", "(Z)Z", vec![Value::Int(pick)]).unwrap(), Some(Value::Int(1)));
    }
}

#[test]
fn a_single_threaded_registry_preserves_aliases_values_and_null_exceptions() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let model = "java.util.concurrent.ConcurrentHashMap";
    for key in ["true", "false"] {
        assert!(Command::new("java").arg("-cp").arg(classes).args(["claims.Registries", key]).status().unwrap().success());
    }
    let check = |method: &str, observe: bool, select: bool| {
        let mut o = options(classes, &format!("claims.Registries#{method}"), 3, &format!("registry-{method}-{select}"));
        if observe { o.observed_initializers.push("claims.Registries$State".into()); }
        if select { o.requested_models.push(model.into()); }
        run(&o)
    };
    let held = check("register", true, true);
    assert_eq!(held.verdict, Verdict::Verified, "{}", held.output);
    let assumptions = &held.stated.unwrap().assumptions;
    for text in ["the class initializer of claims.Registries", "single-threaded ConcurrentHashMap"] {
        assert!(assumptions.iter().any(|a| a.text.contains(text)), "{assumptions:?}");
    }
    let capacity = check("nullsAndCapacity", false, true);
    assert_eq!(capacity.verdict, Verdict::Verified, "{}", capacity.output);
    for (method, observed, selected, reason) in [
        ("register", true, false, "needs --model"),
        ("readPopulated", true, true, "an object of java.util.concurrent.ConcurrentHashMap"),
        ("nonStringKey", false, true, "outside the single-threaded String-key model"),
    ] {
        let out = check(method, observed, selected);
        assert_eq!(out.verdict, Verdict::Unverifiable, "{}", out.output);
        assert!(out.output.contains(reason), "{}", out.output);
    }
}

/// The lists a registry collects its matchers in (`claims.M`, example 290). `java.util.ArrayList` is the JDK's,
/// each of its calls a gap, until a check asks for the model (`--model java.util.ArrayList`): then the model is
/// its definition written out on every input of the bound, the result says what it rests on, and a method the
/// model does not keep is still the JDK call it names. `Arrays.copyOf` of an array of references, which the model
/// grows by, is modelled for every check, and so is a `ConcurrentHashMap` made empty, the cache a matcher's
/// constructor makes and these paths never ask.
#[test]
fn an_array_list_is_the_jdks_until_a_check_asks_for_the_model_which_is_its_definition_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let unasked = run(&options(classes, "claims.M#collected", 3, "collected-unasked"));
    assert_eq!(unasked.verdict, Verdict::Unverifiable, "{}", unasked.output);
    assert!(unasked.output.contains("jdk-constructor:java.util.ArrayList.<init>(I)V"), "{}", unasked.output);

    let asking = |target: &str, work: &str, model: &str| {
        let mut o = options(classes, target, 3, work);
        o.requested_models = vec![model.to_string()];
        o
    };
    for method in ["collected", "filled", "appended", "swept", "removed"] {
        let o = run(&asking(&format!("claims.M#{method}"), &format!("M-{method}"), "java.util.ArrayList"));
        assert_eq!(o.verdict, Verdict::Verified, "{method}: {}", o.output);
        let stated = o.stated.as_ref().expect("a statement");
        assert!(stated.assumptions.iter().any(|a| a.text.starts_with("java.util.ArrayList is the tool's model of the class wherever the check runs it (--model), not the JDK's code")), "{method}: {:?}", stated.assumptions);
    }
    proved(classes, "claims.M#recopied", 3);
    proved(classes, "claims.M#cached", 3);
    // A check that asks for the model and runs none of it does not rest on it.
    let unused = run(&asking("claims.M#recopied", "M-recopied-asking", "java.util.ArrayList"));
    assert_eq!(unused.verdict, Verdict::Verified, "{}", unused.output);
    assert!(!unused.stated.as_ref().expect("a statement").assumptions.iter().any(|a| a.text.contains("the tool's model of the class")), "{}", unused.output);

    // Boxing selects the same objects as the two JDK constants, including through a path merge.
    proved(classes, "claims.M#truths", 3);
    proved(classes, "claims.M#truthTold", 3);

    // A String's class, as Spring's `ClassUtils.getDescriptiveType` names a value (example 286): the literal of
    // `String`, its type name its name, and no proxy class; `Proxy.isProxyClass(null)` throws.
    proved(classes, "claims.M#typed", 3);
    proved(classes, "claims.M#unproxied", 1);

    let left_out = run(&asking("claims.M#contained", "M-contained", "java.util.ArrayList"));
    assert_eq!(left_out.verdict, Verdict::Unverifiable, "{}", left_out.output);
    assert!(left_out.output.contains("java.util.ArrayList.contains(Ljava/lang/Object;)Z"), "{}", left_out.output);

    let none = property::run(&asking("claims.M#swept", "M-none", "java.util.Vector")).unwrap_err().to_string();
    assert!(none.contains("--model java.util.Vector: no model on request of that class; there is one of java.util.ArrayList, java.util.ArrayDeque, java.util.HashSet, java.util.LinkedHashSet, java.util.StringJoiner, java.beans.PropertyChangeEvent"), "{none}");
    let mut cached = asking("claims.M#swept", "M-cached", "java.util.ArrayList");
    cached.cache = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("claims").join("no-cache"));
    assert!(property::run(&cached).unwrap_err().to_string().contains("--model with --cache"));
}

/// A stack of `java.util.ArrayDeque`, as Spring's `AbstractErrors` keeps its nested paths (`claims.Deques`, example
/// 286): the JDK's until a check asks for the model (`--model java.util.ArrayDeque`); then
/// the model is the definition written out on every input of the bound, and a method it does not keep (`offer`) is
/// still the JDK call it names. The same methods hold on a JVM, over sampled inputs, on the JDK's deque.
#[test]
fn an_array_deque_is_the_jdks_until_a_check_asks_for_the_model_which_is_its_definition_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-cp").arg(classes).args(["claims.Deques", "5000"]).output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "ok", "{}", String::from_utf8_lossy(&sampled.stderr));

    let unasked = run(&options(classes, "claims.Deques#stacked", 3, "Deques-unasked"));
    assert_eq!(unasked.verdict, Verdict::Unverifiable, "{}", unasked.output);
    // The original deque now constructs its array and reports its size before the first peek.
    assert!(unasked.output.contains("java.util.Deque.peek()Ljava/lang/Object;") || unasked.output.contains("java.util.ArrayDeque.<init>()V"),
            "{}", unasked.output);

    let asking = |method: &str| {
        let mut o = options(classes, &format!("claims.Deques#{method}"), 3, &format!("Deques-{method}"));
        o.requested_models = vec!["java.util.ArrayDeque".to_string()];
        o
    };
    for method in ["stacked", "refused", "cleared"] {
        let o = run(&asking(method));
        assert_eq!(o.verdict, Verdict::Verified, "{method}: {}", o.output);
        let stated = o.stated.as_ref().expect("a statement");
        assert!(stated.assumptions.iter().any(|a| a.text.starts_with("java.util.ArrayDeque is the tool's model of the class wherever the check runs it (--model)")), "{method}: {:?}", stated.assumptions);
    }
    let left_out = run(&asking("offered"));
    assert_eq!(left_out.verdict, Verdict::Unverifiable, "{}", left_out.output);
    assert!(left_out.output.contains("java.util.Deque.offer(Ljava/lang/Object;)Z") || left_out.output.contains("java.util.ArrayDeque.offer(Ljava/lang/Object;)Z"), "{}", left_out.output);
}

/// A `java.beans.PropertyChangeEvent`, as Spring's bean wrapper makes one for a value it cannot convert
/// (`claims.Events`, example 286): the JDK's, its constructor a gap, until a check asks for the model (`--model
/// java.beans.PropertyChangeEvent`, which runs the model of `java.util.EventObject` with it); then the model is the
/// definition written out on every input of the bound, and `toString`, which it does not keep, is still the JDK call
/// it names. The same methods hold on a JVM, over sampled inputs, on the JDK's event.
#[test]
fn a_property_change_event_is_the_jdks_until_a_check_asks_for_the_model_which_is_its_definition_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-cp").arg(classes).args(["claims.Events", "5000"]).output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "ok", "{}", String::from_utf8_lossy(&sampled.stderr));

    let unasked = run(&options(classes, "claims.Events#made", 3, "Events-unasked"));
    assert_eq!(unasked.verdict, Verdict::Unverifiable, "{}", unasked.output);
    assert!(unasked.output.contains("java.beans.PropertyChangeEvent.<init>(Ljava/lang/Object;Ljava/lang/String;Ljava/lang/Object;Ljava/lang/Object;)V"), "{}", unasked.output);

    let asking = |method: &str| {
        let mut o = options(classes, &format!("claims.Events#{method}"), 3, &format!("Events-{method}"));
        o.requested_models = vec!["java.beans.PropertyChangeEvent".to_string()];
        o
    };
    let o = run(&asking("made"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let stated = o.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text.starts_with("java.beans.PropertyChangeEvent is the tool's model of the class wherever the check runs it (--model)")), "{:?}", stated.assumptions);
    let left_out = run(&asking("described"));
    assert_eq!(left_out.verdict, Verdict::Unverifiable, "{}", left_out.output);
    assert!(left_out.output.contains("java.beans.PropertyChangeEvent.toString()"), "{}", left_out.output);

}

/// A `java.util.HashSet` of names, as Spring's `AbstractBindingResult` records suppressed fields (`claims.Sets`,
/// example 286): the JDK's until a check asks for the model (`--model java.util.HashSet`), then the keys of the
/// `HashMap` model, which is the definition written out over `equals` on every input of the bound; `remove`, which
/// it does not keep, is still the JDK call it names. The same methods hold on a JVM over sampled names.
#[test]
fn a_hash_set_is_the_jdks_until_a_check_asks_for_the_model_which_is_its_definition_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-cp").arg(classes).args(["claims.Sets", "5000"]).output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "ok", "{}", String::from_utf8_lossy(&sampled.stderr));

    let unasked = run(&options(classes, "claims.Sets#added", 2, "Sets-unasked"));
    assert_eq!(unasked.verdict, Verdict::Verified, "{}", unasked.output);
    assert!(!unasked.stated.as_ref().unwrap().assumptions.iter().any(|a| a.text.contains("--model java.util.HashSet")));

    let asking = |method: &str| {
        let mut o = options(classes, &format!("claims.Sets#{method}"), 2, &format!("Sets-{method}"));
        o.requested_models = vec!["java.util.HashSet".to_string()];
        o
    };
    let o = run(&asking("added"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let stated = o.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text.starts_with("java.util.HashSet is the tool's model of the class wherever the check runs it (--model)")), "{:?}", stated.assumptions);
    let left_out = run(&asking("removed"));
    assert_eq!(left_out.verdict, Verdict::Unverifiable, "{}", left_out.output);
    assert!(left_out.output.contains("remove(Ljava/lang/Object;)Z"), "{}", left_out.output);
}

#[test]
fn copied_hash_sets_preserve_key_callbacks_collisions_and_independent_membership() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.CopiedSets").status().unwrap().success());
    for method in ["independent", "callbacks", "nullSource", "retainsDuplicates"] {
        let mut opts = options(classes, &format!("claims.CopiedSets#{method}"), 32, method);
        opts.unwind = 64;
        let result = run(&opts);
        let expected = if method == "retainsDuplicates" { Verdict::Violation } else { Verdict::Verified };
        assert_eq!(result.verdict, expected, "{method}: {}", result.output);
    }
}

#[test]
fn literal_unit_replacement_preserves_utf16_content_and_selected_jdk_identity() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for flag in ["-XX:+CompactStrings", "-XX:-CompactStrings"] {
        assert!(Command::new("java").arg(flag).arg("-cp").arg(classes).arg("claims.LiteralReplacement").status().unwrap().success());
    }
    for (method, expected) in [("contentsAndIdentity", Verdict::Verified), ("takesReplacementIdentity", Verdict::Violation), ("callback", Verdict::Unverifiable)] {
        let o = run(&options(classes, &format!("claims.LiteralReplacement#{method}"), 3, method));
        assert_eq!(o.verdict, expected, "{method}: {}", o.output);
        if method == "callback" { assert!(o.output.contains("java.lang.String.replace"), "{}", o.output); }
    }
}

/// A `java.util.LinkedHashSet` of names, as Spring's `DefaultMessageCodesResolver` collects a binding error's message
/// codes (`claims.LinkedSets`, example 286): the JDK's until a check asks for the model (`--model
/// java.util.LinkedHashSet`, which runs the `HashSet` model above it too), then the definition written out over
/// `equals` on every input of the bound, the elements in the order first added; `iterator`, which it does not keep,
/// is still the JDK call it names. The same methods hold on a JVM over sampled names.
#[test]
fn a_linked_hash_set_is_the_jdks_until_a_check_asks_for_the_model_which_is_its_definition_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-XX:-UsePerfData").arg("-cp").arg(classes).args(["claims.LinkedSets", "5000"]).output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "ok", "{}", String::from_utf8_lossy(&sampled.stderr));

    let unasked = run(&options(classes, "claims.LinkedSets#iterated", 2, "LinkedSets-unasked"));
    assert_eq!(unasked.verdict, Verdict::Verified, "{}", unasked.output);
    assert!(!unasked.stated.as_ref().unwrap().assumptions.iter().any(|a| a.text.contains("--model")));

    let asking = |method: &str| {
        let mut o = options(classes, &format!("claims.LinkedSets#{method}"), 3, &format!("LinkedSets-{method}"));
        o.requested_models = vec!["java.util.LinkedHashSet".to_string()];
        o
    };
    let o = run(&asking("ordered"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let stated = o.stated.as_ref().expect("a statement");
    for model in ["java.util.LinkedHashSet", "java.util.HashSet"] {
        assert!(stated.assumptions.iter().any(|a| a.text.starts_with(&format!("{model} is the tool's model of the class wherever the check runs it (--model)"))), "{model}: {:?}", stated.assumptions);
    }
    let left_out = run(&asking("iterated"));
    assert_eq!(left_out.verdict, Verdict::Unverifiable, "{}", left_out.output);
    assert!(left_out.output.contains("iterator()Ljava/util/Iterator;"), "{}", left_out.output);
}

/// A `java.util.StringJoiner`, as Spring's `DefaultMessageCodesResolver.Format.toDelimitedString` joins a message
/// code (`claims.Joiners`, example 286): the JDK's until a check asks for the model (`--model
/// java.util.StringJoiner`), then the definition written out over `charAt` on every input of the bound; an empty
/// join, which the model leaves to the JDK's `new String()`, is still that JDK call. The same methods hold on a JVM
/// over sampled Strings.
#[test]
fn a_string_joiner_is_the_jdks_until_a_check_asks_for_the_model_which_is_its_definition_written_out() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-XX:-UsePerfData").arg("-cp").arg(classes).args(["claims.Joiners", "5000"]).output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "ok", "{}", String::from_utf8_lossy(&sampled.stderr));

    let unasked = run(&options(classes, "claims.Joiners#addedNull", 2, "Joiners-unasked"));
    assert_eq!(unasked.verdict, Verdict::Unverifiable, "{}", unasked.output);
    assert!(unasked.output.contains("java.util.StringJoiner.<init>(Ljava/lang/CharSequence;)V"), "{}", unasked.output);

    let asking = |method: &str| {
        let mut o = options(classes, &format!("claims.Joiners#{method}"), 2, &format!("Joiners-{method}"));
        o.requested_models = vec!["java.util.StringJoiner".to_string()];
        o
    };
    for method in ["joined", "addedNull"] {
        let o = run(&asking(method));
        assert_eq!(o.verdict, Verdict::Verified, "{method}: {}", o.output);
        let stated = o.stated.as_ref().expect("a statement");
        assert!(stated.assumptions.iter().any(|a| a.text.starts_with("java.util.StringJoiner is the tool's model of the class wherever the check runs it (--model)")), "{method}: {:?}", stated.assumptions);
    }
    let left_out = run(&asking("empty"));
    assert_eq!(left_out.verdict, Verdict::Unverifiable, "{}", left_out.output);
    assert!(left_out.output.contains("java.lang.String.<init>()V"), "{}", left_out.output);
}

/// `Class.isArray()` of a class literal, as Spring's `ObjectUtils.isArray` asks it of a rejected value's class
/// (`claims.Arrayed`, example 286): whether the literal names an array class. On a class the engine holds no literal
/// of, it and `isAssignableFrom` stay the JDK calls they are, and under `--gaps assume` too, since no assumption makes
/// up a primitive result: the run is refused by name, where a JVM answers true.
#[test]
fn a_class_literal_says_whether_it_is_an_array_class_and_another_class_is_the_jdks_to_say() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let jvm = Command::new("java").arg("-XX:-UsePerfData").arg("-cp").arg(classes).arg("claims.Arrayed").output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&jvm.stdout).trim(), "true true true true true true true true true true true", "{}", String::from_utf8_lossy(&jvm.stderr));
    for method in ["arrayed", "ofAnArray", "assignableOfAnArray", "opaqueIsArray", "opaqueAssignable", "boxedClass", "classCasts"] { proved(classes, &format!("claims.Arrayed#{method}"), 2); }
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = jvmcontract::interp::Machine::new(&cp);
    for flag in [0, 1] {
        use jvmcontract::interp::Value;
        assert_eq!(machine.call_static("claims/Arrayed", "classCasts", "(Z)Z", vec![Value::Int(flag)]).unwrap(), Some(Value::Int(1)));
    }
    for method in ["factoryIsArray", "factoryAssignable"] {
        // The VM supplies the protection domain. Its declared type leaves its runtime class open.
        for (mode, stop) in [(jvmcontract::bmc::gaps::GapMode::Strict, "getProtectionDomain"), (jvmcontract::bmc::gaps::GapMode::Assume, "getClass")] {
            let mut o = options(classes, &format!("claims.Arrayed#{method}"), 1, &format!("Arrayed-{method}-{mode:?}"));
            o.gaps = mode;
            let o = run(&o);
            assert_eq!(o.verdict, Verdict::Unverifiable, "{method} {mode:?}: {}", o.output);
            assert!(o.output.contains(stop), "{method} {mode:?}: {}", o.output);
        }
    }
}

/// An exception's message and cause, kept from the JDK's constructor that set them (`lib/src/bmc/throwables.rs`,
/// `claims.Thrown`, example 286's binding error): `getMessage`, `getCause`, `getLocalizedMessage` (an application's
/// `getMessage` runs in its place), `toString`, `getClass()`, and a builder's `StringBuilder(int)` and
/// `append(Object)`, each proved as `Throwable`'s Javadoc gives it and true on a JVM. What the engine does not know
/// stays the JDK's, each where a JVM breaks the statement: an application's `fillInStackTrace()`, which the JVM runs
/// inside the constructor, is refused by name; a JDK constructor that does more than pass its arguments up
/// (`UnknownFormatConversionException(null)` throws) is the gap it is, as are `toString()` where the class overrides
/// the message. Appending an exception with a concrete toString override runs its callback.
/// An exception made of its cause alone takes the cause's text for its message: of a cause the JVM made, the cause is
/// kept and the text is a gap, and a cause with a message method of its own is refused by name.
#[test]
fn an_exceptions_message_and_cause_are_kept_from_the_jdks_constructor() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let jvm = Command::new("java").arg("-XX:-UsePerfData").arg("-cp").arg(classes).arg("claims.Thrown").output().expect("java runs");
    assert_eq!(
        String::from_utf8_lossy(&jvm.stdout).trim(),
        "kept=true true shown=true true nested=true appended=true wrapped=true wrapsTheJvms=true wrappedText=false wrapsSilently=false countsNothing=false nullConversion=false shownAppended=false nestedShown=false",
        "{}",
        String::from_utf8_lossy(&jvm.stderr)
    );
    for method in ["kept", "shown", "nested", "appended", "reentrantAppend", "wrapped", "wrapsTheJvms"] {
        proved(classes, &format!("claims.Thrown#{method}"), 3);
    }
    let overridden = run(&options(classes, "claims.Thrown#shownAppended", 1, "overridden-append"));
    assert_eq!(overridden.verdict, Verdict::Violation, "{}", overridden.output);
    for (method, why) in [
        ("countsNothing", "whose claims.Thrown$Counting.fillInStackTrace() the JVM runs inside the constructor"),
        ("nullConversion", "java.util.UnknownFormatConversionException.<init>"),
        ("nestedShown", "jdk-reference-method:claims.Thrown$Nested.toString()"),
        ("wrappedText", "java.lang.RuntimeException.getMessage()"),
        ("wrapsSilently", "a cause of class claims.Thrown$Asked, whose getMessage() the JVM runs inside the constructor"),
    ] {
        let o = run(&options(classes, &format!("claims.Thrown#{method}"), 1, &format!("Thrown-{method}")));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{method}: {}", o.output);
        assert!(o.output.contains(why), "{method}: {}", o.output);
    }
}

/// Where two paths meet and only one has asked an object for what the JVM or the JDK keeps of it from the first
/// asking on (`claims.Later`: a `ThreadLocal`'s binding, an exception's suppressed ones, an identity hash), the other
/// has not asked, which is neither null nor zero. The merge once gave every missing key of an application's object
/// Java's default for a field, and proved each of the four false statements here. The search for a loop's invariant did
/// the same with an iteration that sets a binding to null, and took it for one that changes nothing.
#[test]
fn what_no_path_asked_for_yet_is_no_default_where_paths_meet() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let jvm = Command::new("java").arg("-XX:-UsePerfData").arg("-cp").arg(classes).arg("claims.Later").output().expect("java runs");
    assert_eq!(
        String::from_utf8_lossy(&jvm.stdout).trim(),
        "keepsSuppressed=true losesSuppressed=false keepsInitial=true losesInitial=false losesSupplied=false hashIsZero=false keepsInitialInLoop=false staysNullInLoop=true",
        "{}",
        String::from_utf8_lossy(&jvm.stderr)
    );
    for method in ["keepsSuppressed", "keepsInitial", "staysNullInLoop"] {
        proved(classes, &format!("claims.Later#{method}"), 1);
    }
    // Past one iteration the loop is an invariant's to cover. A binding set to null is another structure, and not what it was.
    let mut past = options(classes, "claims.Later#keepsInitialInLoop", 1, "Later-keepsInitialInLoop");
    past.unwind = 1;
    let o = run(&past);
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    assert_eq!(o.counterexample.map(|w| w.input).as_deref(), Some("keepsInitialInLoop(n=6)"));
    for method in ["losesSuppressed", "losesInitial", "losesSupplied", "keepsInitialInLoop"] {
        let o = run(&options(classes, &format!("claims.Later#{method}"), 1, &format!("Later-{method}")));
        assert_eq!(o.verdict, Verdict::Violation, "{method}: {}", o.output);
    }
    let o = run(&options(classes, "claims.Later#hashIsZero", 1, "Later-hashIsZero"));
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.output.contains("a path with a JVM-chosen identity hash"), "{}", o.output);
}

/// Under `--gaps assume` a JDK call that returns an object returns one of its declared class or of any below it
/// (`claims.Cloned`: `Object.clone()` of a `Cloned` is one). The engine does not know which, so a virtual call on it
/// (the class's override runs on a JVM) and a type test the declared class does not settle are refused by name, and
/// what the declared class settles is proved. `tests/rule_countermodels.rs` has the challenge stream's cases.
#[test]
fn an_object_a_jdk_call_returns_under_assume_is_of_a_class_the_engine_does_not_know() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let jvm = Command::new("java").arg("-cp").arg(classes).arg("claims.Cloned").output().expect("java runs");
    let strict = run(&options(classes, "claims.Cloned#shallow", 2, "Cloned-shallow"));
    assert_eq!(strict.verdict, Verdict::Verified, "{}", strict.output);
    let strict = run(&options(classes, "claims.Cloned#printsNothing", 2, "Cloned-callback"));
    assert_eq!(strict.verdict, Verdict::Violation, "{}", strict.output);
    assert!(strict.replay.is_some_and(|r| r.reproduced));
    assert_eq!(String::from_utf8_lossy(&jvm.stdout).trim(), "printsNothing=false notCloneable=false anObject=true", "{}", String::from_utf8_lossy(&jvm.stderr));
    let assumed = |method: &str| {
        let mut o = options(classes, &format!("claims.Cloned#{method}"), 2, &format!("Cloned-{method}"));
        o.gaps = jvmcontract::bmc::gaps::GapMode::Assume;
        run(&o)
    };
    for (method, why) in [("printsNothing", "a call of java.lang.Object.toString()"), ("notCloneable", "an instanceof java.lang.Cloneable")] {
        let o = assumed(method);
        assert_eq!(o.verdict, Verdict::Unverifiable, "{method}: {}", o.output);
        assert!(o.output.contains(why) && o.output.contains("may be of any class below that one"), "{method}: {}", o.output);
    }
    let o = assumed("anObject");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
}

/// `toString()`, the class of an object the run made, and an initializer that keeps a method reference for the
/// logging library the class path has (the reference it does not keep is never called, and is not walked).
#[test]
fn an_objects_class_a_strings_to_string_and_an_initializer_that_keeps_a_method_reference_run() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    proved(classes, "claims.B#itself", 3);
    let o = run(&options(classes, "claims.B#adapted", 3, "adapted"));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let stated = o.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text.contains("the classes of the check's class path are loaded by one class loader")), "{:?}", stated.assumptions);
}

#[test]
fn an_expression_the_tools_compiler_does_not_take_is_compiled_by_javac_and_run_as_bytecode() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    // A stream, lambdas and a library call in the assumption and the assertion.
    let mut holds = options(classes, "claims.S#count", 2, "count-javac");
    holds.assume = Some("java.util.Arrays.stream(a).noneMatch(s -> s != null && s.isEmpty())".into());
    holds.assert = Some("result == 0 && java.util.Arrays.stream(a).allMatch(s -> s == null || s.length() > 0)".into());
    let o = run(&holds);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(o.output.contains("compiled them as they are written"), "{}", o.output);
    assert!(o.output.contains("not vacuous"), "the probe has the claim's class too: {}", o.output);
    // The statement a reader is shown keeps the expressions as given.
    let statement = std::fs::read_to_string(o.statement.as_ref().unwrap()).unwrap();
    assert!(statement.contains("noneMatch(s -> s != null && s.isEmpty())"), "{statement}");

    let mut fails = options(classes, "claims.S#count", 2, "count-javac-refuted");
    fails.assert = Some("java.util.Arrays.stream(a).allMatch(s -> s == null) || result > 0".into());
    let o = run(&fails);
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    // The tool's evaluator does not read an assertion javac compiled: the witness is run in the harness on a JVM,
    // where Java's own libraries say that the assertion fails on it.
    assert!(o.output.contains("run on a JVM") && o.output.contains("where the harness fails on it too"), "{}", o.output);
    assert!(o.replay.as_ref().is_some_and(|r| r.by == "jvm" && r.reproduced), "{:?}", o.replay);

    // What neither compiler takes is refused with javac's own diagnostic.
    let mut wrong = options(classes, "claims.S#count", 2, "count-javac-wrong");
    wrong.assert = Some("java.util.Arrays.stream(a).noSuchMethod()".into());
    let o = run(&wrong);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.problem.as_deref().unwrap_or_default().contains("javac does not take the expressions as Java either"), "{}", o.output);
}

const GLOB: &str = "result == java.util.regex.Pattern.compile(String.join(\".*\", java.util.Arrays.stream(pattern.split(\"\\\\*\", -1)).map(java.util.regex.Pattern::quote).toArray(String[]::new)), java.util.regex.Pattern.DOTALL).matcher(text).matches()";
const ASCII: &str = "pattern.chars().allMatch(c -> c < 128) && text.chars().allMatch(c -> c < 128)";

#[test]
fn a_method_that_calls_itself_is_proved_by_induction_on_a_measure_that_decreases() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let mut by_induction = options(classes, "claims.Glob#matches", 3, "glob-induction");
    by_induction.assume = Some(ASCII.into());
    by_induction.assert = Some(GLOB.into());
    by_induction.decreases = Some("pattern.length()".into());
    let o = run(&by_induction);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(o.output.contains("by induction on `pattern.length()`"), "{}", o.output);

    // A measure the calls do not decrease proves nothing: the first call of `*` keeps the text.
    let mut no_measure = by_induction.clone();
    no_measure.decreases = Some("text.length()".into());
    no_measure.work = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("claims").join("glob-no-measure"));
    let o = run(&no_measure);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.problem.as_deref().unwrap_or_default().contains("the induction does not go through"), "{}", o.output);

    // A hypothesis that says more than the method does is refuted, not assumed.
    let mut wrong = by_induction.clone();
    wrong.assert = Some("result == pattern.equals(text)".into());
    wrong.work = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("claims").join("glob-wrong"));
    let o = run(&wrong);
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
}

fn lemma_file(name: &str, target: &str, assertion: &str) -> PathBuf {
    let dir = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("claims").join("lemmas");
    std::fs::create_dir_all(&dir).unwrap();
    let file = dir.join(name);
    std::fs::write(&file, format!("# a lemma\n{target}\n  assume: {ASCII}\n  assert: {assertion}\n  decreases: pattern.length()\n")).unwrap();
    file
}

#[test]
fn a_lemma_is_proved_first_and_its_summary_stands_in_for_the_calls_of_its_method() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let claim = |work: &str, lemmas: PathBuf| {
        let mut o = options(classes, "claims.Glob#any", 3, work);
        o.assume = Some("field.chars().allMatch(c -> c < 128) && java.util.Arrays.stream(patterns).allMatch(p -> p == null || p.chars().allMatch(c -> c < 128))".into());
        o.assert = Some("result == claims.Glob.anyByRegex(patterns, field)".into());
        o.lemmas = Some(lemmas);
        o
    };
    let o = run(&claim("any-lemma", lemma_file("glob.contract", "claims.Glob#matches", GLOB)));
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(o.output.contains("lemma: ✓ claims.Glob#matches"), "the lemma's own proof is shown: {}", o.output);
    assert!(o.output.contains("note: lemma, proved above by induction on `pattern.length()`"), "{}", o.output);
    let stated = o.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text.contains("claims.Glob#matches satisfies") && a.text.contains("proved beside this check")), "{:?}", stated.assumptions);

    // A lemma that is not true is refuted, and the check that would rest on it is refused.
    let o = run(&claim("any-false-lemma", lemma_file("false.contract", "claims.Glob#matches", "result == pattern.equals(text)")));
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.problem.as_deref().unwrap_or_default().contains("is not proved"), "{}", o.output);

    // A method that counts in a static field (which it reads first, to add one), writes one, or compares its
    // arguments by identity, is no method a summary states.
    for (target, why) in [("claims.Glob#counted", "reads the static field claims.Glob.calls"), ("claims.Glob#marked", "writes a static field"), ("claims.Glob#unlessSame", "compares an object it was given by identity")] {
        let o = run(&claim(&format!("any-{}", &target[12..]), lemma_file(&format!("{}.contract", &target[12..]), target, "result == result")));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{target}: {}", o.output);
        assert!(o.problem.as_deref().unwrap_or_default().contains(why), "{target}: {}", o.output);
    }
}

fn lemmas(name: &str, text: &str) -> PathBuf {
    let dir = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("claims").join("lemmas");
    std::fs::create_dir_all(&dir).unwrap();
    let file = dir.join(name);
    std::fs::write(&file, text).unwrap();
    file
}

/// The countermodels of `claims.Effects`: each property below is false on a JVM (`Effects.main`), so a `Verified`
/// here is a false proof.
#[test]
fn a_proof_by_induction_is_not_of_a_method_whose_calls_of_itself_write_or_throw() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    // The hypothesis states a result: a call it stands in for must leave nothing else behind. `counting(1)` is 2.
    let mut counting = options(classes, "claims.Effects#counting", 3, "effects-counting");
    counting.assume = Some("n >= 0 && n <= 3".into());
    counting.assert = Some("result == 1".into());
    counting.decreases = Some("n".into());
    let o = run(&counting);
    assert_ne!(o.verdict, Verdict::Verified, "{}", o.output);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.problem.as_deref().unwrap_or_default().contains("writes a static field"), "{}", o.output);

    // The hypothesis returns: where the property says a call throws, it does not stand in for the call.
    // `throwing(1)` throws, and the property says it returns 1.
    let mut throwing = options(classes, "claims.Effects#throwing", 3, "effects-throwing");
    throwing.assume = Some("n >= 0 && n <= 3".into());
    throwing.assert = Some("result == n".into());
    throwing.throws = vec!["java.lang.IllegalStateException when n == 0".into()];
    throwing.decreases = Some("n".into());
    let o = run(&throwing);
    assert_ne!(o.verdict, Verdict::Verified, "{}", o.output);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.problem.as_deref().unwrap_or_default().contains("the induction does not go through"), "{}", o.output);

    // A throws clause no call of the method by itself meets leaves the induction as it was.
    let mut checked = options(classes, "claims.Effects#checked", 3, "effects-checked");
    checked.assume = Some("n <= 3".into());
    checked.assert = Some("result == n".into());
    checked.throws = vec!["java.lang.IllegalArgumentException when n < 0".into()];
    checked.decreases = Some("n".into());
    let o = run(&checked);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);

    // What the method reads is no obstacle to its own induction: its calls of itself are made in the state of the
    // call under proof, which nothing it runs may write. (A summary of it would be refused: the test below.)
    let mut depth = options(classes, "claims.Effects#depth", 3, "effects-depth");
    depth.assume = Some("n >= 0 && n <= 3".into());
    depth.assert = Some("result == n".into());
    depth.decreases = Some("n".into());
    let o = run(&depth);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let mut as_lemma = options(classes, "claims.Effects#setThenLevel", 3, "effects-depth-lemma");
    as_lemma.assert = Some("result == v".into());
    as_lemma.lemmas = Some(lemmas("depth.contract", "claims.Effects#depth\n  assume: n >= 0 && n <= 3\n  assert: result == n\n  decreases: n\n"));
    let o = run(&as_lemma);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.problem.as_deref().unwrap_or_default().contains("reads the static field claims.Effects.level"), "{}", o.output);
}

#[test]
fn a_summary_is_not_of_a_method_that_reads_what_a_caller_can_change() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    // Each getter returns 0 from the state its lemma is proved in, and the caller writes before it calls.
    for (caller, getter, why) in [
        ("setThenLevel", "level", "reads the static field claims.Effects.level"),
        ("setThenLevelIndirectly", "levelIndirectly", "reads the static field claims.Effects.level"),
        ("setThenFirst", "first", "reads the static field claims.Effects.table"),
        ("setThenFixedFirst", "fixedFirst", "reads an array that was there before the call"),
    ] {
        let mut o = options(classes, &format!("claims.Effects#{caller}"), 3, &format!("effects-{caller}"));
        o.assert = Some("result == 0".into());
        o.lemmas = Some(lemmas(&format!("{getter}.contract"), &format!("claims.Effects#{getter}\n  assert: result == 0\n")));
        let o = run(&o);
        assert_ne!(o.verdict, Verdict::Verified, "{caller}: {}", o.output);
        assert_eq!(o.verdict, Verdict::Unverifiable, "{caller}: {}", o.output);
        let problem = o.problem.as_deref().unwrap_or_default();
        assert!(problem.contains(why) && problem.contains("which a caller can change before it calls"), "{caller}: {}", o.output);
    }

    // The lemma's own words are read again at every call the summary stands in for, in the state of that call:
    // `zero()` returns 0 and the field is 0 where the lemma is proved, so "the result is the field" holds there,
    // and after the caller's write it would make the call return what was written.
    let mut worded = options(classes, "claims.Effects#setThenZero", 3, "effects-worded");
    worded.assert = Some("result == v".into());
    worded.lemmas = Some(lemmas("zero.contract", "claims.Effects#zero\n  assert: result == claims.Effects.level()\n"));
    let o = run(&worded);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.problem.as_deref().unwrap_or_default().contains("in its assumption or its assertion, reads the static field claims.Effects.level"), "{}", o.output);

    // The default locale is such a state too: the lemma holds where no default was set, and the caller sets one.
    let mut turkish = options(classes, "claims.Effects#turkishThenLowers", 3, "effects-turkish");
    turkish.assert = Some("result".into());
    turkish.lemmas = Some(lemmas("lowers.contract", "claims.Effects#lowersToI\n  assume: text.equals(\"I\")\n  assert: result\n"));
    let o = run(&turkish);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.problem.as_deref().unwrap_or_default().contains("reads the default locale"), "{}", o.output);
    // Without the lemma the checker runs the call in the state the caller left, and refutes the claim.
    turkish.lemmas = None;
    turkish.work = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("claims").join("effects-turkish-run"));
    let o = run(&turkish);
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);

    // A final static field of a primitive is written by its class's initializer alone: a summary may read it.
    let mut limit = options(classes, "claims.Effects#twiceLimit", 3, "effects-limit");
    limit.assert = Some("result == 14".into());
    limit.lemmas = Some(lemmas("limit.contract", "claims.Effects#limit\n  assert: result == 7\n"));
    let o = run(&limit);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(o.output.contains("lemma: ✓ claims.Effects#limit"), "{}", o.output);
}

/// A write set (`prove --writes`) on the beans of `claims.Frames`, the state stream's first effect contract: "the
/// setter writes `displayName` and nothing else". The frame is part of the assertion, so the adversarial setter's
/// write of `admin` is refuted with a witness the JVM replays; its honest twin, and a setter that puts the field
/// back, meet it. Without the write set the same check says nothing of `admin`.
#[test]
fn a_write_set_tells_the_setter_that_writes_a_protected_field_from_its_honest_twin() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let framed = |bean: &str, writes: &[&str], tag: &str| {
        let mut o = options(classes, &format!("claims.Frames${bean}#setDisplayName"), 8, &format!("frames-{tag}"));
        o.writes = Some(writes.iter().map(|w| w.to_string()).collect());
        run(&o)
    };
    let adversarial = framed("Adversarial", &["this.displayName"], "adversarial");
    assert_eq!(adversarial.verdict, Verdict::Violation, "{}", adversarial.output);
    // What was checked is the frame, conjoined to the assertion (none here).
    assert_eq!(adversarial.assert.as_deref(), Some("this.admin == \\old(this.admin)"), "{}", adversarial.output);
    assert!(adversarial.output.contains("frame: setDisplayName writes this.displayName; after the call, this.admin == \\old(this.admin)"), "{}", adversarial.output);
    assert!(adversarial.output.contains("violated: `this.admin == \\old(this.admin)`"), "{}", adversarial.output);
    assert_eq!(adversarial.replay.as_ref().map(|r| (r.by.as_str(), r.reproduced)), Some(("jvm", true)), "{}", adversarial.output);
    for bean in ["Honest", "Restoring"] {
        let o = framed(bean, &["this.displayName"], bean);
        assert_eq!(o.verdict, Verdict::Verified, "{bean}: {}", o.output);
    }
    // Named, the protected field is the setter's to write.
    let both = framed("Adversarial", &["this.displayName", "this.admin"], "adversarial-both");
    assert_eq!(both.verdict, Verdict::Verified, "{}", both.output);
    // With no write set the check states nothing about what the setter leaves.
    let mut plain = options(classes, "claims.Frames$Adversarial#setDisplayName", 8, "frames-plain");
    plain.assert = Some("true".into());
    assert_eq!(run(&plain).verdict, Verdict::Verified);
    // A reference is kept by identity: a String of the same content is another object, and a write.
    let copying = framed("Copying", &["this.displayName"], "copying");
    assert_eq!(copying.verdict, Verdict::Violation, "{}", copying.output);
    assert!(copying.output.contains("violated: `this.title == \\old(this.title)`"), "{}", copying.output);
    assert_eq!(copying.replay.as_ref().map(|r| (r.by.as_str(), r.reproduced)), Some(("jvm", true)), "{}", copying.output);
}

/// The side conditions of a write set: the harness reads the inputs' fields after the call and nothing else, so the
/// own checker refuses inside the call a write to anything else that was there before it, each by name, and a
/// write set that names no field is refused. Each setter here
/// writes what `Frames.main` shows on a JVM, so a `Verified` would be a false proof.
#[test]
fn a_write_set_refuses_every_write_its_frame_does_not_read() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let framed = |bean: &str, writes: &[&str], tag: &str| {
        let mut o = options(classes, &format!("claims.Frames${bean}#setDisplayName"), 3, &format!("frames-{tag}"));
        o.writes = Some(writes.iter().map(|w| w.to_string()).collect());
        run(&o)
    };
    for (bean, writes, why) in [
        ("Remembering", &["this.displayName"][..], "writes a static field, outside its write set"),
        ("Auditing", &["this.displayName"][..], "initializes the class claims.Frames, outside its write set"),
        ("Counting", &["this.displayName"][..], "writes a field of an object made before it was called and none of its inputs, outside its write set"),
        // The field is named, the object behind it is not.
        ("Counting", &["this.displayName", "this.audit"][..], "writes a field of an object made before it was called and none of its inputs"),
        ("Filling", &["this.displayName"][..], "stores into an array made before it was called and none of its inputs"),
    ] {
        let o = framed(bean, writes, &format!("{bean}-{}", writes.len()));
        assert_ne!(o.verdict, Verdict::Verified, "{bean}: {}", o.output);
        assert_eq!(o.verdict, Verdict::Unverifiable, "{bean}: {}", o.output);
        assert!(o.problem.as_deref().unwrap_or_default().contains(why), "{bean}: {}", o.output);
    }
    // The frame is of locations, over inputs that may be one object: `link` writes `other.admin`, which it names, and
    // its own name where `other` is itself, which a check of two distinct accounts would not see.
    let mut linking = options(classes, "claims.Frames$Linking#link", 3, "frames-linking");
    linking.writes = Some(vec!["other.admin".into()]);
    let linking = run(&linking);
    assert_eq!(linking.verdict, Verdict::Violation, "{}", linking.output);
    assert!(linking.output.contains("violated: `this.displayName == \\old(this.displayName) && (this == other || this.admin == \\old(this.admin)) && other.displayName == \\old(other.displayName)`"), "{}", linking.output);
    assert!(linking.output.contains("this and other may be the same object"), "{}", linking.output);
    assert_eq!(linking.replay.as_ref().map(|r| (r.by.as_str(), r.reproduced)), Some(("jvm", true)), "{}", linking.output);
    let unknown = framed("Honest", &["this.name"], "unknown");
    assert!(unknown.problem.as_deref().unwrap_or_default().contains("this.name is no field of the receiver or an object parameter; a write set names some of this.displayName, this.admin"), "{}", unknown.output);
}

/// What the write-set tests call writes are writes on a JVM.
#[test]
fn the_frame_countermodels_are_what_a_jvm_says_they_are() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let out = Command::new("java").arg("-cp").arg(classes).arg("claims.Frames").output().expect("java runs");
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    assert_eq!(
        String::from_utf8_lossy(&out.stdout).trim(),
        "adversarial.admin=true honest.admin=false restoring.admin=false copying.title.same=false copying.title.equal=true lastName=x audit.writes=1 counting.audit.same=true held.writes=1 seen[0]=1 rename.admin=true honest.rename=true lengthy.admin=true promoted.admin=true matched.admin=true sneaky.admin=true trusted.admin=true linked.name=self remapping.extras.same=false stashing.extras.size=1 mapped.rename=true peeked.rename=false"
    );
}

/// An effect contract of `bean`'s setter: it writes `displayName` and leaves it the name it is given, plus `more`.
fn effect_contract(bean: &str, more: &str) -> PathBuf {
    lemmas(&format!("effect-{bean}.contract"), &format!("claims.Frames${bean}#setDisplayName\n  writes: this.displayName\n  assert: this.displayName == name\n{more}"))
}

/// The application-level statement through an allowed field name (`claims.Frames`, the state stream's step 5): a
/// rename makes no account an admin. The honest setter's effect contract is proved and stands in for its call; the
/// adversarial setter's is refuted, so the check that would rest on it is refused, and without it the statement is
/// refuted by a rename to `admin:`, which replays.
#[test]
fn an_effect_contract_stands_in_for_the_honest_setter_and_the_adversarial_one_is_refuted() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let app = |entry: &str, assertion: &str, contract: Option<PathBuf>, tag: &str| {
        let mut o = options(classes, &format!("claims.Frames#{entry}"), 8, &format!("effects-{tag}"));
        o.assert = Some(assertion.into());
        o.lemmas = contract;
        run(&o)
    };
    let honest = app("honestRename", "result", Some(effect_contract("Honest", "")), "honest");
    assert_eq!(honest.verdict, Verdict::Verified, "{}", honest.output);
    assert!(honest.output.contains("effect: ✓ claims.Frames$Honest#setDisplayName satisfies `(this.displayName == name) && this.admin == \\old(this.admin)`, and writes this.displayName and nothing else that was there before the call"), "{}", honest.output);
    let stated = honest.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text == "the effect contract of claims.Frames$Honest.setDisplayName(Ljava/lang/String;)V, proved beside this check"), "the contract stood in for the call: {:?}", stated.assumptions);
    let refuted = app("adminAfterRename", "!result", Some(effect_contract("Adversarial", "")), "adversarial");
    assert_eq!(refuted.verdict, Verdict::Unverifiable, "{}", refuted.output);
    assert!(refuted.problem.as_deref().unwrap_or_default().contains("the effect contract of claims.Frames$Adversarial#setDisplayName") && refuted.output.contains("effect: ✗ Property of claims.Frames$Adversarial#setDisplayName violated"), "{}", refuted.output);
    let app_level = app("adminAfterRename", "!result", None, "adversarial-app");
    assert_eq!(app_level.verdict, Verdict::Violation, "{}", app_level.output);
    assert_eq!(app_level.replay.as_ref().map(|r| r.reproduced), Some(true), "{}", app_level.output);
    assert!(app_level.output.contains("adminAfterRename(name=\"admin:\")"), "{}", app_level.output);
    // A contract over an object parameter of a nested class (`Frames$Honest mentee`), which the stub names as javac
    // takes it, stands in for a call with an argument of exactly that class.
    let mentor = lemmas("effect-mentor.contract", "claims.Frames$Mentor#adopt\n  writes: mentee.displayName\n  assert: mentee.displayName == name\n");
    let adopted = app("adoptedRename", "result", Some(mentor), "mentor");
    assert_eq!(adopted.verdict, Verdict::Verified, "{}", adopted.output);
    let stated = adopted.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text.starts_with("the effect contract of claims.Frames$Mentor.adopt(")), "the contract stood in for the call: {:?}", stated.assumptions);
    // A written String field the assertion gives no parameter: the stub has no object to give it.
    let copying = lemmas("effect-copying.contract", "claims.Frames$Copying#setDisplayName\n  writes: this.displayName, this.title\n  assert: this.displayName == name\n");
    let o = app("honestRename", "result", Some(copying), "copying");
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.problem.as_deref().unwrap_or_default().contains("this.title is written and the assertion gives it no parameter's value"), "{}", o.output);
}

/// The side conditions of an effect contract's use: each setter here grants admin on a JVM (`Frames.main`), through
/// what the contract's proof did not cover: a name longer than its bound, a field of the receiver a caller set, a
/// static field, the identity of a literal, a subclass's hook. A `Verified` would be a false proof; each was one with
/// its rule switched off.
// guards: esc-33e45205d4394d1fb34cd37ab9b6a890
#[test]
fn an_effect_contract_is_not_used_where_the_call_is_outside_what_it_was_proved_of() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let app = |entry: &str, bean: &str, more: &str| {
        let mut o = options(classes, &format!("claims.Frames#{entry}"), 8, &format!("effects-{bean}"));
        o.assert = Some("!result".into());
        o.lemmas = Some(effect_contract(bean, more));
        run(&o)
    };
    // The bounded proof does not authorize the conditional write on arbitrary states.
    // Input search can now find the longer name before the solver needs a JVM replay.
    let lengthy = app("lengthyAdminAfterRename", "Lengthy", "  arrays: 3\n");
    assert_eq!(lengthy.verdict, Verdict::Violation, "{}", lengthy.output);
    assert!(lengthy.output.contains("Lengthy#setDisplayName was checked on constructed inputs only") &&
        lengthy.output.contains("calls run as written"), "{}", lengthy.output);
    assert!(lengthy.replay.as_ref().is_some_and(|r| r.reproduced), "{}", lengthy.output);
    // The base's setter, run on a subclass's object, calls the subclass's hook.
    let sneaky = app("sneakyAfterRename", "Base", "");
    assert_eq!(sneaky.verdict, Verdict::Violation, "{}", sneaky.output);
    assert!(sneaky.output.contains("Base#setDisplayName was checked on constructed inputs only"), "{}", sneaky.output);
    assert!(sneaky.replay.as_ref().is_some_and(|r| r.reproduced), "{}", sneaky.output);
    for (entry, bean, why) in [
        ("promotedAfterRename", "Promoting", "reads the field role of an object that was there before the call"),
        ("trustedAfterRename", "Trusting", "reads the static field claims.Frames$Switch.trusting"),
        ("matchedAfterRename", "Matching", "compares an object that was there before the call by identity"),
    ] {
        let o = app(entry, bean, "");
        assert_eq!(o.verdict, Verdict::Unverifiable, "{bean}: {}", o.output);
        let problem = o.problem.as_deref().unwrap_or_default();
        assert!(problem.contains("is not proved") && problem.contains(why) && problem.contains("it is not a method an effect contract can stand in for"), "{bean}: {}", o.output);
    }
}

/// What the two tests above call false is false on a JVM: the fixture says what each method returns there.
#[test]
fn the_countermodels_are_what_a_jvm_says_they_are() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let out = Command::new("java").arg("-cp").arg(classes).arg("claims.Effects").output().expect("java runs");
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    assert_eq!(
        String::from_utf8_lossy(&out.stdout).trim(),
        "counting(1)=2 throwing(1)=IllegalStateException checked(2)=2 depth(3)=3 setThenLevel(7)=7 setThenLevelIndirectly(8)=8 setThenFirst(9)=9 setThenFixedFirst(10)=10 twiceLimit()=14 lowersToI(I)=true turkishThenLowers()=false"
    );
}

/// A field of a type the check makes no object of (`java.util.Map extras` in `claims.Frames`, as example 286's
/// `ProtectedBean.someMap`): under a write set it is framed by identity, where any other check refuses it as before.
/// So a setter of such a bean has a write set and an effect contract: the honest one is proved and stands in for its
/// call, one that puts another map in the field is refuted with a witness a JVM replays, one that puts into the map
/// is refused for that write, and the contract of one that reads the map is refused for that read. Each refuted or
/// refused bean does on a JVM what `Frames.main` shows.
#[test]
fn a_write_set_frames_a_field_of_a_type_the_check_makes_no_object_of_by_identity() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let framed = |bean: &str, tag: &str| {
        let mut o = options(classes, &format!("claims.Frames${bean}#setDisplayName"), 3, &format!("frames-map-{tag}"));
        o.writes = Some(vec!["this.displayName".into()]);
        run(&o)
    };
    let mapped = framed("Mapped", "mapped");
    assert_eq!(mapped.verdict, Verdict::Verified, "{}", mapped.output);
    assert_eq!(mapped.assert.as_deref(), Some("this.admin == \\old(this.admin) && this.extras == \\old(this.extras)"), "{}", mapped.output);
    let remapping = framed("Remapping", "remapping");
    assert_eq!(remapping.verdict, Verdict::Violation, "{}", remapping.output);
    assert!(remapping.output.contains("violated: `this.extras == \\old(this.extras)`"), "{}", remapping.output);
    assert_eq!(remapping.replay.as_ref().map(|r| (r.by.as_str(), r.reproduced)), Some(("jvm", true)), "{}", remapping.output);
    let stashing = framed("Stashing", "stashing");
    assert_eq!(stashing.verdict, Verdict::Unverifiable, "{}", stashing.output);
    assert!(stashing.problem.as_deref().unwrap_or_default().contains("writes a field of an object made before it was called and none of its inputs"), "{}", stashing.output);
    // The plain property observes the assigned name. Its unrelated Map stays on the real receiver.
    let mut plain = options(classes, "claims.Frames$Mapped#setDisplayName", 3, "frames-map-plain");
    plain.assert = Some("this.displayName == name".into());
    let plain = run(&plain);
    assert_eq!(plain.verdict, Verdict::Verified, "{}", plain.output);
    // The effect contract at a call: proved, and named among what the result rests on.
    let app = |entry: &str, bean: &str| {
        let mut o = options(classes, &format!("claims.Frames#{entry}"), 3, &format!("effects-map-{bean}"));
        o.assert = Some("result".into());
        o.lemmas = Some(effect_contract(bean, ""));
        run(&o)
    };
    let renamed = app("mappedRename", "Mapped");
    assert_eq!(renamed.verdict, Verdict::Verified, "{}", renamed.output);
    let stated = renamed.stated.as_ref().expect("a statement");
    assert!(stated.assumptions.iter().any(|a| a.text == "the effect contract of claims.Frames$Mapped.setDisplayName(Ljava/lang/String;)V, proved beside this check"), "the contract stood in for the call: {:?}", stated.assumptions);
    // The map is a field of the receiver, which the contract's proof does not read: a caller filled it.
    let peeked = app("peekedRename", "Peeking");
    assert_eq!(peeked.verdict, Verdict::Unverifiable, "{}", peeked.output);
    assert!(peeked.problem.as_deref().unwrap_or_default().contains("the effect contract of claims.Frames$Peeking#setDisplayName"), "{}", peeked.output);
    assert!(peeked.output.contains("extras"), "the refusal names the read: {}", peeked.output);
}

/// Construction of final object constants follows reachable branches, including a
/// constructor that fails and a class that is erroneous on its second use.
#[test]
fn static_value_constructors_keep_reachable_gaps_and_erroneous_state() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.ValueConstants").status().unwrap().success());
    for name in ["kept", "parses", "failureState"] {
        proved(classes, &format!("claims.ValueConstants#{name}"), 2);
    }
    let o = run(&options(classes, "claims.ValueConstants#parsesHex", 2, "value-constant-hex"));
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.output.contains("Double.parseDouble"), "{}", o.output);
}

#[test]
fn decimal_text_rounds_at_its_width_and_preserves_the_unscaled_integer() {
    jvmcontract::tool_tier!();
    let pinned = temurin_21::here("decimal_text_rounds_at_its_width_and_preserves_the_unscaled_integer");
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes_or_fail(pinned) else { return };
    let mut jvm = Command::new("java");
    jvm.arg("-cp").arg(classes).arg("claims.DecimalText");
    if pinned { jvm.arg("check-format-identity"); }
    assert!(jvm.status().unwrap().success());
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    let mut methods = vec!["rounding", "byteRange", "compilesBlock"];
    if pinned { methods.extend(["formatting", "coefficient"]); }
    for name in methods {
        let mut o = options(classes, &format!("claims.DecimalText#{name}"), 2048, name);
        o.unwind = 128;
        let result = run(&o);
        assert_eq!(result.verdict, Verdict::Verified, "{name}: {}", result.output);
        let mark = machine.begin_case();
        assert_eq!(machine.call_static("claims/DecimalText", name, "()Z", vec![]).unwrap(), Some(Value::Int(1)), "{name}");
        machine.end_case(mark);
    }
    let mark = machine.begin_case();
    let stopped = machine.call_static("claims/DecimalText", "initializeLater", "()I", vec![]).unwrap_err();
    assert!(matches!(&stopped, jvmcontract::interp::Fault::Unsupported(reason) if reason.contains("Pattern.compile")));
    machine.end_case(mark);
    for method in ["initializeLater", "observedStage"] {
        assert_eq!(machine.call_static("claims/DecimalText", method, "()I", vec![]), Err(stopped.clone()));
    }
    let mut fresh = Machine::new(&cp);
    assert_eq!(fresh.call_static("claims/DecimalText", "observedStage", "()I", vec![]), Ok(Some(Value::Int(0))));
}

#[test]
fn regex_captures_and_signed_decimal_limits_agree_with_the_jvm() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let jvm = Command::new("java").arg("-cp").arg(classes).arg("claims.CapturedNumbers").output().unwrap();
    assert!(jvm.status.success(), "{}", String::from_utf8_lossy(&jvm.stderr));
    for name in ["span", "state", "decimal"] {
        proved(classes, &format!("claims.CapturedNumbers#{name}"), 24);
    }
    for (name, why) in [("ambiguous", "determined boundaries"), ("optional", "determined boundaries"), ("unicodeDigit", "Long.parseLong")] {
        let o = run(&options(classes, &format!("claims.CapturedNumbers#{name}"), 24, name));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
        assert!(o.output.contains(why), "{}", o.output);
    }
    let counter = run(&options(classes, "claims.CapturedNumbers#wrong", 24, "wrong-group"));
    assert_eq!(counter.verdict, Verdict::Violation, "{}", counter.output);
}

#[test]
fn selected_jdk_lists_keep_capacity_growth_typed_arrays_and_partial_stores() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    let jvm = Command::new("java").arg("-cp").arg(classes).arg("claims.ListConversions").output().unwrap();
    assert!(jvm.status.success(), "{}", String::from_utf8_lossy(&jvm.stderr));
    for name in ["snapshots", "storesPrefix", "shortCircuit", "digits", "liveIterator", "nestedView", "arrayView", "callbacks", "bulkAppend", "failedBulkAppend"] {
        let o = run(&options(classes, &format!("claims.ListConversions#{name}"), 4, &format!("list-image-{name}")));
        assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
        assert!(!o.stated.unwrap().assumptions.iter().any(|a| a.text.contains("java.util.ArrayList is the tool's model")));
    }
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    for sized in [0, 1] {
        assert_eq!(machine.call_static("claims/ListConversions", "snapshots", "(Z)Z", vec![Value::Int(sized)]).unwrap(), Some(Value::Int(1)));
        assert_eq!(machine.call_static("claims/ListConversions", "liveIterator", "(Z)Z", vec![Value::Int(sized)]).unwrap(), Some(Value::Int(1)));
        assert_eq!(machine.call_static("claims/ListConversions", "callbacks", "(Z)Z", vec![Value::Int(sized)]).unwrap(), Some(Value::Int(1)));
        assert_eq!(machine.call_static("claims/ListConversions", "bulkAppend", "(Z)Z", vec![Value::Int(sized)]).unwrap(), Some(Value::Int(1)));
        assert_eq!(machine.call_static("claims/ListConversions", "failedBulkAppend", "(Z)Z", vec![Value::Int(sized)]).unwrap(), Some(Value::Int(1)));
        assert_eq!(machine.call_static("claims/ListConversions", "nestedView", "(Z)Z", vec![Value::Int(sized)]).unwrap(), Some(Value::Int(1)));
    }
    assert_eq!(machine.call_static("claims/ListConversions", "storesPrefix", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    assert_eq!(machine.call_static("claims/ListConversions", "arrayView", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    assert_eq!(machine.call_static("claims/ListConversions", "viewEquality", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    let o = run(&options(classes, "claims.ListConversions#wrong", 4, "wrong-typed-copy"));
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    let snapshot = run(&options(classes, "claims.ListConversions#snapshotIterator", 4, "wrong-snapshot-iterator"));
    assert_eq!(snapshot.verdict, Verdict::Violation, "{}", snapshot.output);
    assert!(snapshot.replay.is_some_and(|r| r.reproduced));
}

#[test]
fn char_array_fill_snapshots_and_concat_preserve_jvm_units_and_identity() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.StringPadding").status().unwrap().success());
    for name in ["copy", "boundaries"] { proved(classes, &format!("claims.StringPadding#{name}"), 3); }
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    for a in [0, 1] {
        for b in [0, 1] {
            assert_eq!(machine.call_static("claims/StringPadding", "copy", "(ZZ)Z", vec![Value::Int(a), Value::Int(b)]).unwrap(), Some(Value::Int(1)));
        }
    }
    assert_eq!(machine.call_static("claims/StringPadding", "boundaries", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    let o = run(&options(classes, "claims.StringPadding#wrong", 3, "wrong-char-fill"));
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
}

#[test]
fn boxed_characters_and_array_observations_match_the_jvm() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.CharacterFormats").status().unwrap().success());
    proved(classes, "claims.CharacterFormats#cachedLong", 6);
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    for name in ["boxed", "arrays", "cached"] {
        proved(classes, &format!("claims.CharacterFormats#{name}"), 4);
        let descriptor = if name == "cached" { "(I)Z" } else { "(Z)Z" };
        for i in [0, 1] {
            assert_eq!(machine.call_static("claims/CharacterFormats", name, descriptor, vec![Value::Int(i)]).unwrap(), Some(Value::Int(1)));
        }
    }
    let o = run(&options(classes, "claims.CharacterFormats#wrong", 4, "distinct-boxes"));
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    proved(classes, "claims.CharacterFormats#separator", 4);
    proved(classes, "claims.CharacterFormats#hashContract", 4);
    proved(classes, "claims.CharacterFormats#copiesAndFills", 4);
    proved(classes, "claims.CharacterFormats#tableStartup", 4);
    for fail in ["false", "true"] {
        assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.CharacterFormats").arg(fail).status().unwrap().success());
    }
    let mut latin = options(classes, "claims.CharacterFormats#latinIdentifiers", 4, "latin-identifiers");
    latin.assume = Some("ch <= 255".into());
    let o = run(&latin);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let outside = run(&options(classes, "claims.CharacterFormats#outsideLatin1", 4, "outside-latin-table"));
    assert_ne!(outside.verdict, Verdict::Verified, "{}", outside.output);
    proved(classes, "claims.CharacterFormats#clockSeed", 4);
    proved(classes, "claims.CharacterFormats#decoder", 4);
    proved(classes, "claims.CharacterFormats#emptyIterator", 4);
    let mut text_result = options(classes, "claims.CharacterFormats#optionalText", 4, "string-result");
    text_result.assert = Some("present ? result.equals(\"selected\") : result == null".into());
    assert_eq!(run(&text_result).verdict, Verdict::Verified);
    text_result.assert = Some("result != null".into());
    assert_eq!(run(&text_result).verdict, Verdict::Violation);
    let invalid = run(&options(classes, "claims.CharacterFormats#invalidBase64", 4, "malformed-base64"));
    assert_eq!(invalid.verdict, Verdict::Unverifiable, "{}", invalid.output);
    for (method, reason) in [("sameTime", "wall-clock reading"), ("copiedHash", "identity hash")] {
        let result = run(&options(classes, &format!("claims.CharacterFormats#{method}"), 4, method));
        assert_eq!(result.verdict, Verdict::Unverifiable, "{}", result.output);
        assert!(result.output.contains(reason), "{}", result.output);
    }
    let collision = run(&options(classes, "claims.CharacterFormats#assumesDistinctHashes", 4, "identity-hash-collision"));
    assert_eq!(collision.verdict, Verdict::Unverifiable, "{}", collision.output);
    assert!(collision.output.contains("JVM-chosen identity hash"), "{}", collision.output);
    for method in ["expectsUnixContents", "expectsInternedIdentity"] {
        let o = run(&options(classes, &format!("claims.CharacterFormats#{method}"), 4, method));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
        assert!(o.output.contains("initial line separator"), "{}", o.output);
    }
}

#[test]
fn live_hash_map_views_share_bucket_order_nodes_and_iterator_removal() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.LiveMapViews").status().unwrap().success());
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    for mode in [0, 1] {
        assert_eq!(machine.call_static("claims/LiveMapViews", "remove", "(Z)Z", vec![Value::Int(mode)]).unwrap(), Some(Value::Int(1)));
        assert_eq!(machine.call_static("claims/LiveMapViews", "packedValue", "(Z)Z", vec![Value::Int(mode)]).unwrap(), Some(Value::Int(1)));
    }
    assert_eq!(machine.call_static("claims/LiveMapViews", "collisions", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    assert_eq!(machine.call_static("claims/LiveMapViews", "copies", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    for name in ["backedSets", "concurrentViews", "initialProperties", "synchronizedBacking"] {
        assert_eq!(machine.call_static("claims/LiveMapViews", name, "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    }
    for name in ["remove", "collisions", "mixed", "packedValue", "backedSets", "concurrentViews", "initialProperties", "synchronizedBacking"] {
        let mut options = options(classes, &format!("claims.LiveMapViews#{name}"), 3, name);
        options.unwind = 30;
        let o = run(&options);
        assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    }
    let o = run(&options(classes, "claims.LiveMapViews#insertionOrder", 3, "unordered-hashmap"));
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    let o = run(&options(classes, "claims.LiveMapViews#losesNonEmptyProperties", 4, "populated-properties-copy"));
    assert_ne!(o.verdict, Verdict::Verified, "{}", o.output);
    let mut removed = options(classes, "claims.LiveMapViews#removeInheritedProperty", 64, "removed-inherited-property");
    removed.unwind = 64;
    let o = run(&removed);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let mut explicit = options(classes, "claims.LiveMapViews#installedProperties", 4, "installed-properties");
    explicit.unwind = 30;
    let o = run(&explicit);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    machine.monitor = false;
    assert_eq!(machine.call_static("claims/LiveMapViews", "installedProperties", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
}

#[test]
fn radix_parsing_preserves_signed_limits_and_refuses_unqualified_digits() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Fault, Machine, Value};
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.Radix").status().unwrap().success());
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    assert_eq!(machine.call_static("claims/Radix", "limits", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    let original = Command::new("java").arg("-XX:-UsePerfData").arg("-cp").arg(classes)
        .args(["claims.Radix", "messages"]).output().unwrap();
    assert!(original.status.success());
    let mut replay = Vec::new();
    for missing in [0, 1] {
        for wide in [0, 1] {
            let result = machine.call_static("claims/Radix", "malformed", "(ZZ)J", vec![Value::Int(missing), Value::Int(wide)]);
            let Err(Fault::Throw(exception)) = result else { panic!("expected NumberFormatException, got {result:?}") };
            assert_eq!(machine.class_of(exception), "java/lang/NumberFormatException");
            let message = machine.call_virtual(Value::Ref(exception), "java/lang/Throwable", "getMessage", "()Ljava/lang/String;", vec![]).unwrap().unwrap();
            replay.push(machine.str_of(message).unwrap());
        }
    }
    assert_eq!(replay.join("\n") + "\n", String::from_utf8(original.stdout).unwrap());
    proved(classes, "claims.Radix#limits", 4);
    proved(classes, "claims.Radix#hex", 4);
    let unicode = run(&options(classes, "claims.Radix#unicode", 4, "unicode-radix"));
    assert_eq!(unicode.verdict, Verdict::Unverifiable, "{}", unicode.output);
    assert!(unicode.output.contains("parseInt"), "{}", unicode.output);
    let wrong = run(&options(classes, "claims.Radix#wrong", 4, "wrong-radix-sign"));
    assert_eq!(wrong.verdict, Verdict::Violation, "{}", wrong.output);
}

#[test]
fn tokenizers_replay_cursor_history_changed_delimiters_and_supplementary_characters() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.Tokens").status().unwrap().success());
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    for flag in [0, 1] {
        assert_eq!(machine.call_static("claims/Tokens", "history", "(Z)Z", vec![Value::Int(flag)]).unwrap(), Some(Value::Int(1)));
    }
    proved(classes, "claims.Tokens#history", 8);
    for name in ["returnsDelimiters", "edgeCases"] {
        assert_eq!(machine.call_static("claims/Tokens", name, "()Z", vec![]).unwrap(), Some(Value::Int(1)));
        proved(classes, &format!("claims.Tokens#{name}"), 8);
    }
    let wrong = run(&options(classes, "claims.Tokens#wrong", 8, "incorrect-token-count"));
    assert_eq!(wrong.verdict, Verdict::Violation, "{}", wrong.output);
}

#[test]
fn jdk_readers_and_listener_lists_execute_their_shared_state() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.ReaderAndListeners").status().unwrap().success());
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    for name in ["chars", "listeners", "outputSlices", "pushedBack"] {
        proved(classes, &format!("claims.ReaderAndListeners#{name}"), 4);
        for flag in [0, 1] {
            assert_eq!(machine.call_static("claims/ReaderAndListeners", name, "(Z)Z", vec![Value::Int(flag)]).unwrap(), Some(Value::Int(1)));
        }
    }
    for name in ["mirrors", "beans", "cursor"] {
        proved(classes, &format!("claims.ReaderAndListeners#{name}"), 4);
        assert_eq!(machine.call_static("claims/ReaderAndListeners", name, "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    }
    proved(classes, "claims.ReaderAndListeners#buffered", 4);
    assert_eq!(machine.call_static("claims/ReaderAndListeners", "buffered", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    proved(classes, "claims.ReaderAndListeners#dataInput", 16);
    assert_eq!(machine.call_static("claims/ReaderAndListeners", "dataInput", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    proved(classes, "claims.ReaderAndListeners#propertyChanges", 4);
    machine.monitor = false;
    proved(classes, "claims.ReaderAndListeners#nestedLock", 4);
    proved(classes, "claims.ReaderAndListeners#queueConstruction", 4);
    proved(classes, "claims.ReaderAndListeners#propertyEquality", 4);
    assert_eq!(machine.call_static("claims/ReaderAndListeners", "nestedLock", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    for flag in [0, 1] {
        assert_eq!(machine.call_static("claims/ReaderAndListeners", "propertyChanges", "(Z)Z", vec![Value::Int(flag)]).unwrap(), Some(Value::Int(1)));
    }
    let unknown = run(&options(classes, "claims.ReaderAndListeners#unknownProperty", 4, "unbound-property"));
    assert_eq!(unknown.verdict, Verdict::Unverifiable, "{}", unknown.output);
    let wrong = run(&options(classes, "claims.ReaderAndListeners#wrong", 4, "wrong-first-character"));
    assert_eq!(wrong.verdict, Verdict::Violation, "{}", wrong.output);
    let stale = run(&options(classes, "claims.ReaderAndListeners#wrongSnapshot", 4, "wrong-output-alias"));
    assert_eq!(stale.verdict, Verdict::Violation, "{}", stale.output);
    let bad = run(&options(classes, "claims.ReaderAndListeners#invalidRange", 4, "invalid-char-destination"));
    assert_eq!(bad.verdict, Verdict::Unverifiable, "{}", bad.output);
    assert!(bad.output.contains("destination range"), "{}", bad.output);
}

#[test]
fn enum_tables_and_sequential_collectors_use_the_actual_iterator() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.IteratorCollection").status().unwrap().success());
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    for name in ["emptyQueues", "enums", "collected", "erased", "erroneous"] {
        proved(classes, &format!("claims.IteratorCollection#{name}"), 4);
        assert_eq!(machine.call_static("claims/IteratorCollection", name, "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    }
    for name in ["discard", "reset"] {
        proved(classes, &format!("claims.IteratorCollection#{name}"), 4);
        for n in [0, 1] { assert_eq!(machine.call_static("claims/IteratorCollection", name, "(Z)Z", vec![Value::Int(n)]).unwrap(), Some(Value::Int(1))); }
    }
    proved(classes, "claims.IteratorCollection#stackFrames", 16);
    for n in [0, 1] {
        assert_eq!(machine.call_static("claims/IteratorCollection", "stackFrames", "(Z)Z", vec![Value::Int(n)]).unwrap(), Some(Value::Int(1)));
    }
    let wrong = run(&options(classes, "claims.IteratorCollection#wrong", 4, "iterator-bulk-override"));
    assert_eq!(wrong.verdict, Verdict::Violation, "{}", wrong.output);
}

#[test]
fn trim_keeps_utf16_units_and_the_original_unchanged_receiver() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.Trimmed").status().unwrap().success());
    proved(classes, "claims.Trimmed#edges", 4);
    proved(classes, "claims.Trimmed#samples", 4);
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    assert_eq!(machine.call_static("claims/Trimmed", "samples", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    assert!(machine.call_static("claims/Trimmed", "changedIdentity", "()Z", vec![]).is_err());
    let pool = run(&options(classes, "claims.Trimmed#freshPoolIdentity", 4, "string-pool-identity"));
    assert_eq!(pool.verdict, Verdict::Unverifiable, "{}", pool.output);
    assert!(machine.call_static("claims/Trimmed", "freshPoolIdentity", "(C)Z", vec![Value::Int(97)]).is_err());
    let unknown = run(&options(classes, "claims.Trimmed#changedIdentity", 4, "trim-identity"));
    assert_eq!(unknown.verdict, Verdict::Unverifiable, "{}", unknown.output);
}

#[test]
fn wrapped_byte_buffers_keep_the_backing_array_and_the_absolute_limit() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let jvm = Command::new("java").arg("-cp").arg(classes).arg("claims.WrappedBuffers").output().unwrap();
    assert!(jvm.status.success(), "{}", String::from_utf8_lossy(&jvm.stderr));
    for name in ["window", "whole", "invalid", "duplicate", "readOnly", "transfer", "indexedTransfer", "rejectedTransfer"] {
        proved(classes, &format!("claims.WrappedBuffers#{name}"), 4);
    }
    let corrupted = run(&options(classes, "claims.WrappedBuffers#wrongTransfer", 4, "overlapping-heap-buffers"));
    assert_eq!(corrupted.verdict, Verdict::Violation, "{}", corrupted.output);
    let wrong = run(&options(classes, "claims.WrappedBuffers#wrongSharedCursor", 4, "heap-buffer-cursor"));
    assert_eq!(wrong.verdict, Verdict::Violation, "{}", wrong.output);
}

#[test]
fn byte_decimals_keep_the_signed_magnitude_and_scale_of_the_selected_window() {
    jvmcontract::tool_tier!();
    let pinned = temurin_21::here("byte_decimals_keep_the_signed_magnitude_and_scale_of_the_selected_window");
    let Some(classes) = classes_or_fail(pinned) else { return };
    let java = Command::new("java").arg("-cp").arg(classes).arg("claims.DecimalBytes").output().unwrap();
    assert!(java.status.success(), "{}", String::from_utf8_lossy(&java.stderr));
    for name in ["exact", "empty"] {
        proved(classes, &format!("claims.DecimalBytes#{name}"), 4);
    }
    for name in ["small", "digits"] {
        let mut o = options(classes, &format!("claims.DecimalBytes#{name}"), 4, name);
        o.assume = Some("n >= -128 && n < 128".into());
        let o = run(&o);
        // The objects a class keeps for small values are known of the images whose initializer was read.
        if pinned {
            assert_eq!(o.verdict, Verdict::Verified, "{name}: {}", o.output);
        } else {
            assert_ne!(o.verdict, Verdict::Violation, "{name}: {}", o.output);
        }
    }
    let wrong = run(&options(classes, "claims.DecimalBytes#wrongSign", 4, "signed-decimal"));
    assert_eq!(wrong.verdict, Verdict::Violation, "{}", wrong.output);
}

#[test]
fn array_list_subclasses_canonical_names_and_duration_execute_their_selected_jdk_behavior() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(classes) = classes() else { return };
    let java = Command::new("java").arg("-cp").arg(classes).arg("claims.QuickWins").output().unwrap();
    assert!(java.status.success(), "{}", String::from_utf8_lossy(&java.stderr));
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    for flag in [0, 1] {
        assert_eq!(machine.call_static("claims/QuickWins", "arrayListSubclass", "(Z)Z", vec![Value::Int(flag)]).unwrap(), Some(Value::Int(1)));
    }
    assert_eq!(machine.call_static("claims/QuickWins", "arrayListSubclassNegativeCapacity", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    assert_eq!(machine.call_static("claims/QuickWins", "canonicalTopLevel", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    assert_eq!(machine.call_static("claims/QuickWins", "durationConcrete", "()Z", vec![]).unwrap(), Some(Value::Int(1)));
    for ms in [-500, 0, 1200] {
        assert_eq!(machine.call_static("claims/QuickWins", "durationMillis", "(I)Z", vec![Value::Int(ms)]).unwrap(), Some(Value::Int(1)));
    }
    proved(classes, "claims.QuickWins#arrayListSubclass", 4);
    proved(classes, "claims.QuickWins#arrayListSubclassNegativeCapacity", 4);
    proved(classes, "claims.QuickWins#canonicalTopLevel", 4);
    proved(classes, "claims.QuickWins#durationConcrete", 4);
    proved(classes, "claims.QuickWins#durationMillis", 4);
    for (method, label) in [("canonicalNested", "nested-canonical"), ("canonicalArray", "array-canonical")] {
        let gap = run(&options(classes, &format!("claims.QuickWins#{method}"), 4, label));
        assert_eq!(gap.verdict, Verdict::Unverifiable, "{}", gap.output);
        assert!(gap.output.contains("getCanonicalName"), "{}", gap.output);
    }
    let wrong_list = run(&options(classes, "claims.QuickWins#wrongSubclassList", 4, "wrong-subclass-list"));
    assert_eq!(wrong_list.verdict, Verdict::Violation, "{}", wrong_list.output);
    let wrong_duration = run(&options(classes, "claims.QuickWins#wrongDuration", 4, "wrong-duration"));
    assert_eq!(wrong_duration.verdict, Verdict::Violation, "{}", wrong_duration.output);
}

/// An array whose size an input gives is followed past the bound by its length and what was done to it: what is inside it and what
/// is not is known, and what its cells hold is as long as there were not too many writes.
#[test]
fn an_array_as_large_as_the_input_says_has_its_length_and_what_was_written() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.Allocated").status().unwrap().success());
    for name in ["decoded", "ranges", "copied", "fixed", "zero", "kept", "vast"] {
        let o = run(&options(classes, &format!("claims.Allocated#{name}"), 4, &format!("allocated-{name}")));
        assert_eq!(o.verdict, Verdict::Verified, "{name}: {}", o.output);
        assert!(o.stated.as_ref().is_some_and(|s| s.assumptions.iter().any(|a| a.text.contains("the JVM has the memory for every array"))), "{:?}", o.stated);
        assert!(o.search.as_ref().and_then(|s| s.native.as_ref()).is_some_and(|n| n.large_arrays.iter().any(|at| at.starts_with("claims.Allocated."))), "{}", o.output);
    }
    let o = run(&property::Options { unwind: 80, ..options(classes, "claims.Allocated#rewritten", 4, "allocated-rewritten") });
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.output.contains("larger than the tool's own checker holds cells for (in claims.Allocated.rewritten)"), "{}", o.output);
    let small = run(&options(classes, "claims.Allocated#small", 4, "allocated-small"));
    assert_eq!(small.verdict, Verdict::Violation, "{}", small.output);
    // A witness larger than the interpreter holds is a JVM's to run, and none where that JVM has too little memory,
    // which the claim assumes.
    let heavy = run(&options(classes, "claims.Allocated#heavy", 4, "allocated-heavy"));
    assert_eq!(heavy.verdict, Verdict::Violation, "{}", heavy.output);
    assert!(heavy.replay.as_ref().is_some_and(|r| r.by == "jvm" && r.reproduced), "{}", heavy.output);
    let lacking = run(&options(classes, "claims.Allocated#lacking", 4, "allocated-lacking"));
    assert_eq!(lacking.verdict, Verdict::Unverifiable, "{}", lacking.output);
    assert!(lacking.output.contains("more than the interpreter holds") && lacking.output.contains("more memory than that run has"), "{}", lacking.output);
    // What no JVM grants is no matter of its memory.
    let granted = run(&options(classes, "claims.Allocated#granted", 4, "allocated-granted"));
    assert_eq!(granted.verdict, Verdict::Violation, "{}", granted.output);
    assert!(granted.counterexample.as_ref().is_some_and(|w| w.input.contains("214748364")), "{}", granted.output);
}

/// The bound that is none: a JVM gives no array more elements.
const ANY_LENGTH: u32 = i32::MAX as u32;

/// Of a caller's array of any length, what a read, a write and a copy do is what the language and the JDK's documentation say, at
/// whatever place. The bound is above the one that a JVM has, so that a proof says it of every array.
#[test]
fn what_an_array_of_any_length_holds_is_known_wherever_it_is_read() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-cp").arg(classes).arg("claims.Lengths").output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "ok", "{}", String::from_utf8_lossy(&sampled.stderr));
    for name in ["oneValue", "written", "shifted", "resized", "made", "cut", "piece", "copied", "flags", "cloned", "filled", "taken", "given", "outside", "unsigned", "wide", "read"] {
        proved(classes, &format!("claims.Lengths#{name}"), ANY_LENGTH);
    }
    // The interpreter, which repeats a witness, throws where no JVM makes the copy, and makes none it is not willing to hold.
    use jvmcontract::interp::{Fault, Machine, Value};
    let cp = jvmcontract::witness::classpath([classes]).unwrap();
    let mut machine = Machine::new(&cp);
    for n in [0, 1] {
        let result = machine.call_static("claims/Lengths$Wrong", "mixed", "(I)Z", vec![Value::Int(n)]).unwrap();
        assert!(matches!(result, Some(Value::Int(0))), "boolean[] to byte[] at length {n}: {result:?}");
    }
    let text = machine.new_array(jvmcontract::classfile::Type::Byte, 0).unwrap();
    let mut copied = |length: i32| machine.call_static("claims/Lengths$Wrong", "resized", "([BI)Z", vec![text, Value::Int(length)]).unwrap_err();
    let (thrown, held) = (copied(i32::MAX), copied(2_000_000_000));
    assert!(matches!(&held, Fault::Unsupported(why) if why.contains("more than the interpreter holds")), "{held:?}");
    let Fault::Throw(error) = thrown else { panic!("{thrown:?}") };
    assert_eq!(machine.class_of(error), "java/lang/OutOfMemoryError");
}

/// What does not hold of every array is refuted, by one that is written down with its elements.
#[test]
fn a_false_claim_about_an_array_of_any_length_is_refuted_by_a_short_one() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    for name in ["constant", "kept", "shifted", "shared", "twoTexts", "resized", "read", "mixed"] {
        let o = run(&options(classes, &format!("claims.Lengths$Wrong#{name}"), ANY_LENGTH, &format!("lengths-wrong-{name}")));
        assert_eq!(o.verdict, Verdict::Violation, "{name}: {}", o.output);
        assert!(o.replay.as_ref().is_some_and(|r| r.reproduced), "{name}: {}", o.output);
        assert!(o.counterexample.as_ref().is_some_and(|w| w.input.len() < 200), "{name}: {}", o.output);
    }
}

/// Where the first way in which a claim fails takes an array too long to be written down, the others are looked at, and where all of
/// them do, the reason says so and how long it has to be. An array of 40,000 elements is written down, and made again on a JVM.
#[test]
fn a_counterexample_too_long_to_write_down_is_no_reason_to_miss_a_short_one() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let asked = |name: &str| run(&options(classes, &format!("claims.Lengths$Wrong#{name}"), ANY_LENGTH, &format!("lengths-wrong-{name}")));
    let short = asked("summed");
    assert_eq!(short.verdict, Verdict::Violation, "{}", short.output);
    assert!(short.counterexample.as_ref().is_some_and(|w| w.input.contains("n=7")), "{}", short.output);
    let long = asked("overflows");
    assert_eq!(long.verdict, Verdict::Unverifiable, "{}", long.output);
    let problem = long.problem.as_deref().unwrap_or_default();
    assert!(problem.starts_with(bmc::TOO_LONG), "{problem}");
    // The shortest that overflows, by the greatest `n` there may be: 100 less than 2^31.
    assert!(problem.contains("One has arrays of 2147483548 elements"), "{problem}");
    let late = asked("late");
    assert_eq!(late.verdict, Verdict::Violation, "{}", late.output);
    assert!(late.replay.as_ref().is_some_and(|r| r.reproduced), "{}", late.output);
}

/// What a library's streams keep and tell beside what they read is no obstacle to a claim about them: a limit in a box, which is
/// another object for each number, a listener told boxed numbers, a buffer of characters called as a sequence, and a pattern
/// that an initializer compiles.
#[test]
fn a_boxed_limit_a_listener_and_a_buffer_called_as_a_sequence_are_followed() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-cp").arg(classes).arg("claims.Limits").output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "ok", "{}", String::from_utf8_lossy(&sampled.stderr));
    let asked = |name: &str, assume: Option<&str>| {
        let mut o = options(classes, &format!("claims.Limits#{name}"), 4, &format!("limits-{name}"));
        o.assume = assume.map(str::to_string);
        run(&o)
    };
    let ends = Some("end >= 0 && end <= 40");
    for (name, assume) in [("boxed", ends), ("unboxed", ends), ("told", None), ("heard", None), ("viewed", None), ("aside", None), ("ends", None), ("refusesNone", None)] {
        let o = asked(name, assume);
        assert_eq!(o.verdict, Verdict::Verified, "{name}: {}", o.output);
        let native = o.search.as_ref().and_then(|s| s.native.as_ref()).expect("the own checker's record");
        assert_eq!(native.loops.is_empty(), !matches!(name, "boxed" | "unboxed"), "{name}: {}", o.output);
        assert!(name != "told" || native.paths < 40, "a path for each number that is told: {}", native.paths);
    }
    for (name, assume) in [("goesOn", ends), ("misheard", None), ("viewedWhole", Some("from >= 0 && from <= text.length"))] {
        let o = asked(name, assume);
        assert_eq!(o.verdict, Verdict::Violation, "{name}: {}", o.output);
    }
}

/// A number boxed in each round of a loop leaves a box that nothing holds, which is no part of the state the next round begins in.
/// One that is held stays the box it is. Where a claim about a box fails for a caller's text of any length, a short text shows it.
#[test]
fn a_box_that_nothing_holds_is_no_part_of_a_loops_state() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let asked = |name: &str, assume: &str| {
        let mut o = options(classes, &format!("claims.Limits#{name}"), ANY_LENGTH, &format!("boxes-{name}"));
        (o.unwind, o.assume) = (1, Some(assume.to_string()));
        run(&o)
    };
    for (name, assume) in [("boxes", "times >= 0"), ("sameBox", "first >= -128 && first <= 127"), ("anyBox", "true")] {
        let o = asked(name, assume);
        assert_eq!(o.verdict, Verdict::Verified, "{name}: {}", o.output);
        assert!(o.search.as_ref().and_then(|s| s.native.as_ref()).is_some_and(|n| !n.loops.is_empty()), "{name}: {}", o.output);
    }
    for (name, assume, shown) in [("sameBox", "first < -128", "first=-"), ("oneMore", "text != null && end >= 0", "end=2147483647")] {
        let o = asked(name, assume);
        assert_eq!(o.verdict, Verdict::Violation, "{name}: {}", o.output);
        assert!(o.counterexample.as_ref().is_some_and(|w| w.input.contains(shown) && w.input.len() < 200), "{name}: {}", o.output);
    }
}

/// A message that `String.format` puts together is followed as far as anyone may know it: nobody reads it, and the claim is
/// decided. What reads its text is refused by name, and an argument whose own text is the application's code is the JDK call it was.
#[test]
fn a_formatted_message_that_no_one_reads_is_no_obstacle_and_its_text_is_not_known() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    proved(classes, "claims.Limits#complains", 4);
    let o = run(&options(classes, "claims.Limits#neverComplains", 4, "limits-never-complains"));
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    assert!(o.replay.as_ref().is_some_and(|r| r.reproduced) && o.counterexample.as_ref().is_some_and(|w| w.input.contains("-7")), "{}", o.output);
    for (name, why) in [("readsIt", "whose text depends on the default locale"), ("asksIt", "java.lang.String.format")] {
        let o = run(&options(classes, &format!("claims.Limits#{name}"), 4, &format!("limits-{name}")));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{name}: {}", o.output);
        assert!(o.output.contains(why), "{name}: {}", o.output);
    }
}

/// An exception that a method declares and lets out is no result of it, whichever engine is asked.
#[test]
fn a_declared_exception_that_leaves_the_method_fails_the_claim() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let o = run(&options(classes, "claims.Limits#refuses", 4, "limits-refuses"));
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    assert!(o.output.contains("IOException(\"40\")") && o.counterexample.as_ref().is_some_and(|w| w.input.contains("40")), "{}", o.output);
}

/// The wrappers of `java.io` run as the JDK's own bytecode over the stream they wrap: a buffer that is refilled and
/// marked, numbers put together from bytes, a byte put back, a decoder of UTF-8.
#[test]
fn a_wrapped_stream_gives_the_bytes_in_order_and_takes_back_what_was_marked() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.Wrappers").status().unwrap().success());
    for name in ["buffered", "marked", "drained", "longs", "ints", "pushedBack", "decoded"] {
        proved(classes, &format!("claims.Wrappers#{name}"), if matches!(name, "longs" | "ints") { 8 } else { 5 });
    }
    let forever = run(&options(classes, "claims.Wrappers#marksForever", 5, "wrappers-forever"));
    assert_eq!(forever.verdict, Verdict::Violation, "{}", forever.output);
}

/// The encoder of UTF-8 runs as the JDK's own bytecode: for every character, every two and every room of up to four bytes it
/// writes what the encoding says, and takes nothing of what it does not write. Of a String it writes what it does of an array.
#[test]
fn an_encoder_writes_the_bytes_of_every_character_and_pair_or_none_of_them() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.Encoders").status().unwrap().success());
    for name in ["unit", "two", "room", "overText"] {
        proved(classes, &format!("claims.Encoders#{name}"), 8);
    }
    for name in ["unitIsByte", "takesAnyway"] {
        let o = run(&options(classes, &format!("claims.Encoders#{name}"), 8, name));
        assert_eq!(o.verdict, Verdict::Violation, "{name}: {}", o.output);
    }
}

/// Both ends of a deque that grows from room for one, as Spring keeps the buffers of a stream, and a map whose keys are
/// compared without their case, as Commons IO keeps its charsets by name, run as the JDK's own bytecode. A stream compared with
/// `System.in`, as in fastutil, is another one. A false claim beside each is refuted.
#[test]
fn a_deque_and_a_map_without_case_do_what_their_definitions_say() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    let sampled = Command::new("java").arg("-cp").arg(classes).args(["claims.Sorted", "2000"]).output().expect("java runs");
    assert_eq!(String::from_utf8_lossy(&sampled.stdout).trim(), "ok", "{}", String::from_utf8_lossy(&sampled.stderr));
    proved(classes, "claims.Deques#ended", 3);
    for (name, bound) in [("caseless", 2), ("named", 3), ("listed", 3), ("viewed", 3), ("notTheInput", 2)] {
        proved(classes, &format!("claims.Sorted#{name}"), bound);
    }
    for target in ["claims.Deques#oldestFirst", "claims.Sorted#apart"] {
        let o = run(&options(classes, target, 3, &target.replace(['.', '#'], "-")));
        assert_eq!(o.verdict, Verdict::Violation, "{target}: {}", o.output);
    }
}

// guards: esc-2a534052918b4c659351a90467391415 esc-0a12b62e0ea6407d9fffe19ad1234068
/// What a library asks of the JVM it runs on is any answer the JVM may give, and one that code only stores (the byte order
/// every buffer keeps, the assertion setting every class keeps) does not split the path. Characters in a buffer, and two
/// texts compared whatever their case, are what the JVM makes of them.
#[test]
fn what_a_library_asks_of_the_jvm_is_any_answer_it_may_give() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.Platform").status().unwrap().success());
    for name in ["figures", "modest", "either", "asserted", "chars", "ignoresCase"] {
        proved(classes, &format!("claims.Platform#{name}"), 8);
    }
    let modest = run(&options(classes, "claims.Platform#modest", 8, "platform-modest"));
    assert!(modest.stated.as_ref().is_some_and(|s| s.assumptions.iter().any(|a| a.text.contains("at least 64 KiB of total"))), "{:?}", modest.stated);
    let kept = run(&options(classes, "claims.Platform#kept", 8, "platform-kept"));
    assert_eq!(kept.verdict, Verdict::Verified, "{}", kept.output);
    assert_eq!(kept.search.as_ref().and_then(|s| s.native.as_ref()).map(|n| n.paths), Some(1), "{}", kept.output);
    if known_temurin_image() {
        let small = Command::new("java").args(["-Xmx2m", "-XX:+UseSerialGC", "-cp"]).arg(classes)
            .args(["claims.Platform", "mem"]).output().unwrap();
        assert!(small.status.success(), "{}", String::from_utf8_lossy(&small.stderr));
        assert_eq!(String::from_utf8_lossy(&small.stdout).trim(), "0");
    }
    let mut mem = options(classes, "claims.Platform#mem", 8, "platform-mem");
    mem.assert = Some("result == 1".into());
    assert_eq!(run(&mem).verdict, Verdict::Unverifiable);
    // What only some JVMs or machines break is no violation of the method, and no proof of it either.
    for name in ["granted", "more", "most", "free", "small", "settled", "little", "unnoticed"] {
        let o = run(&options(classes, &format!("claims.Platform#{name}"), 8, &format!("platform-{name}")));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{name}: {}", o.output);
    }
    // A unit past the first 256 may have a case among them.
    let kelvin = run(&options(classes, "claims.Platform#ascii", 8, "platform-ascii"));
    assert_eq!(kelvin.verdict, Verdict::Unverifiable, "{}", kelvin.output);
    assert!(kelvin.output.contains("equalsIgnoreCase"), "{}", kelvin.output);
}

// guards: esc-b732fc3dd50948328176ecf50914c6d4
/// The atomic numbers, the read-write lock and a concurrent set run as the JDK's own bytecode, whose raw operations on
/// a field have one meaning where one thread executes. The wall clock may also read the epoch.
#[test]
fn atomics_locks_and_the_clock_are_what_one_thread_sees_of_them() {
    jvmcontract::tool_tier!();
    let Some(classes) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(classes).arg("claims.OneThread").status().unwrap().success());
    for name in ["ints", "longs", "flags", "clock"] {
        proved(classes, &format!("claims.OneThread#{name}"), 8);
    }
    // The lock counts its holds in a thread local, which is known of the images whose class was read. The two locks
    // keep their state differently: in an int, and in a long through another synchronizer.
    let locks = known_temurin_image();
    for (name, known) in [("counted", true), ("taken", locks)] {
        let mut o = options(classes, &format!("claims.OneThread#{name}"), 8, &format!("one-thread-{name}"));
        o.unwind = 1;
        let o = run(&o);
        if known {
            assert_eq!(o.verdict, Verdict::Verified, "{name}: {}", o.output);
            assert!(o.stated.as_ref().is_some_and(|s| s.assumptions.iter().any(|a| a.text.contains("the one executing thread"))), "{:?}", o.stated);
        } else {
            assert_ne!(o.verdict, Verdict::Violation, "{name}: {}", o.output);
        }
    }
    let wraps = run(&options(classes, "claims.OneThread#grows", 8, "one-thread-grows"));
    assert_eq!(wraps.verdict, Verdict::Violation, "{}", wraps.output);
    assert!(wraps.counterexample.as_ref().is_some_and(|w| w.input.contains("2147483647")), "{}", wraps.output);
    // What only some readings of the clock break is no violation of the method, and no proof of it either.
    for name in ["stands", "alwaysFresh"] {
        let o = run(&options(classes, &format!("claims.OneThread#{name}"), 8, &format!("one-thread-{name}")));
        assert_eq!(o.verdict, Verdict::Unverifiable, "{name}: {}", o.output);
    }
    for name in ["guarded", "unbalanced", "registered"] {
        let o = run(&options(classes, &format!("claims.OneThread#{name}"), 8, name));
        if locks {
            assert_eq!(o.verdict, Verdict::Verified, "{name}: {}", o.output);
        } else {
            assert_ne!(o.verdict, Verdict::Violation, "{name}: {}", o.output);
        }
    }
}

// guards: esc-cd6d2fba527749288b475963e64c0da1
/// An earlier allocation or a summarized loop can leave stale bytes in the backing vector.
#[test]
fn base64_needs_the_current_bytes_even_after_an_unrelated_allocation() {
    jvmcontract::tool_tier!();
    let Some(c) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(c).arg("claims.Encoded").status().unwrap().success());
    for (name, guard, unwind) in [
        ("b64loop", "n >= 30 && n <= 60", 16),
        ("b64loop", "n >= 30 && n <= 60", 64),
        ("b64", "n >= 100 && n <= 1000000 && i >= 0 && i < 6", 16),
    ] {
        let mut o = options(c, &format!("claims.Encoded#{name}"), 8, &format!("{name}-{unwind}"));
        o.assume = Some(guard.into());
        o.assert = Some("result == 1".into());
        o.unwind = unwind;
        let answer = run(&o);
        assert_ne!(answer.verdict, Verdict::Verified, "{name}: {}", answer.output);
        if unwind == 64 {
            assert_eq!(answer.verdict, Verdict::Violation, "{}", answer.output);
        }
    }
}

// guards: esc-06ee01ca1161432097de61a078f90a30
#[test]
fn boolean_allocations_keep_their_class_through_casts_and_slices() {
    jvmcontract::tool_tier!();
    let Some(c) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(c).arg("claims.Flags").status().unwrap().success());
    for (method, want) in [
        ("boolIsByte", Verdict::Violation), ("castOk", Verdict::Violation),
        ("boolIsBool", Verdict::Verified), ("byteIsBool", Verdict::Violation), ("byteIsByte", Verdict::Verified),
        // Both arrays cloned and copied, for every n: each keeps its class, and the two never count as one.
        ("flagsHold", Verdict::Verified), ("octetsHold", Verdict::Verified), ("oneClass", Verdict::Violation),
    ] {
        let answer = run(&options(c, &format!("claims.Flags#{method}"), 8, method));
        assert_eq!(answer.verdict, want, "{method}: {}", answer.output);
    }
    let answer = run(&options(c, "claims.Flags#slice", 100000, "boolean-slice"));
    assert_eq!(answer.verdict, Verdict::Verified, "{}", answer.output);
}

// guards: esc-7a426ce48c144b6a9a6186f69632d55a esc-0a12b62e0ea6407d9fffe19ad1234068
/// The default charset is the JVM's choice at its start. What only keeps it is decided, and nothing that depends on the choice is.
#[test]
fn the_default_charset_is_not_a_constant() {
    jvmcontract::tool_tier!();
    let Some(c) = classes() else { return };
    for method in ["charsetUtf8", "isrDefault", "same", "equal", "fromField", "fromArray", "chosen", "missing", "encoded", "printed", "captured"] {
        let answer = run(&options(c, &format!("claims.Defaults#{method}"), 8, method));
        assert_eq!(answer.verdict, Verdict::Unverifiable, "{method}: {}", answer.output);
    }
    // Other images still cannot construct an opaque default encoder.
    let version = Command::new("java").arg("-version").output().unwrap();
    if !String::from_utf8_lossy(&version.stderr).contains("Temurin-21.0.13+9") {
        let answer = run(&options(c, "claims.Defaults#replaced", 8, "unqualified-encoder"));
        assert_eq!(answer.verdict, Verdict::Unverifiable, "{}", answer.output);
    }
    for method in ["kept", "named", "given"] {
        proved(c, &format!("claims.Defaults#{method}"), 8);
    }
    let whole = run(&options(c, "claims.Defaults#whole", 8, "default-whole"));
    assert_eq!(whole.verdict, Verdict::Violation, "{}", whole.output);
    assert!(whole.replay.as_ref().is_some_and(|r| r.reproduced), "{}", whole.output);
    if cfg!(target_os = "linux") {
        for (encoding, want) in [("UTF-8", "true"), ("COMPAT", "false")] {
            let jvm = Command::new("java").env("LC_ALL", "C").arg(format!("-Dfile.encoding={encoding}"))
                .arg("-cp").arg(c).arg("claims.Defaults").output().unwrap();
            assert!(jvm.status.success(), "{}", String::from_utf8_lossy(&jvm.stderr));
            let said = String::from_utf8_lossy(&jvm.stdout);
            assert_eq!(said.split_whitespace().collect::<Vec<_>>(), [want; 11], "{encoding}: {jvm:?}");
        }
    }
}

/// A fresh default encoder can be stored and then replaced, irrespective of the startup charset.
#[test]
fn the_default_encoder_can_be_replaced_but_not_inspected() {
    jvmcontract::tool_tier!();
    if !temurin_21::here("the_default_encoder_can_be_replaced_but_not_inspected") { return; }
    let c = classes_or_fail(true).unwrap();
    for method in [
        "different", "passedOn", "charsetType", "charsetCast", "charsetClass", "encoderType", "encoderCast", "encoderClass",
        "maximum", "average", "questionMark", "illegalByte", "canEncode", "encode", "flush", "reset", "owner", "fallback",
        "encoderString", "encoderEqual", "encoderHash", "encoderSame", "malformedNull", "unmappableNull", "malformedMaybe", "unmappableMaybe",
        "unnamedRead", "fallbackRead", "malformedDuringSetup", "unmappableDuringSetup", "reconfigure",
    ] {
        let answer = run(&options(c, &format!("claims.Defaults#{method}"), 8, method));
        assert_eq!(answer.verdict, Verdict::Unverifiable, "{method}: {}", answer.output);
        if matches!(method, "illegalByte" | "questionMark" | "owner" | "reconfigure") {
            assert!(answer.output.contains("encoder of the JVM's default charset"), "{method}: {}", answer.output);
        }
    }
    let replaced = run(&options(c, "claims.Defaults#replaced", 8, "default-replaced"));
    assert_eq!(replaced.verdict, Verdict::Verified, "{}", replaced.output);
    assert!(replaced.stated.unwrap().assumptions.iter().any(|a| a.text.contains("all startup charset choices")));
    let all = Command::new("java").args(["--limit-modules", "java.base", "-cp"]).arg(c)
        .args(["claims.Defaults", "all"]).output().unwrap();
    assert!(all.status.success(), "{all:?}");
    assert_eq!(String::from_utf8_lossy(&all.stdout).trim(), "60");
    let other = run(&options(c, "claims.Defaults#unrelated", 8, "default-unrelated"));
    assert_eq!(other.verdict, Verdict::Unverifiable, "{}", other.output);
    assert!(other.output.contains("zone offset"), "{}", other.output);
    let mut change = options(c, "claims.Defaults$Existing#change", 8, "default-frame");
    change.writes = Some(vec!["this.count".into()]);
    let framed = run(&change);
    assert_eq!(framed.verdict, Verdict::Unverifiable, "{}", framed.output);
    assert!(framed.output.contains("encoder of the JVM's default charset"), "{}", framed.output);
    if cfg!(target_os = "linux") {
        // UTF-8 and ASCII agree on both replacement checks. Each of these other defaults breaks one.
        for (encoding, replacements) in [
            ("UTF-8", "UTF-8 true true"), ("COMPAT", "US-ASCII true true"),
            ("ISO-8859-1", "ISO-8859-1 false true"), ("UTF-16LE", "UTF-16LE true false"),
        ] {
            let jvm = Command::new("java").env("LC_ALL", "C").arg(format!("-Dfile.encoding={encoding}"))
                .arg("-cp").arg(c).args(["claims.Defaults", "profile"]).output().unwrap();
            assert!(jvm.status.success(), "{}", String::from_utf8_lossy(&jvm.stderr));
            let said = String::from_utf8_lossy(&jvm.stdout);
            let mut want = [if encoding == "UTF-8" { "true" } else { "false" }; 11];
            if encoding == "UTF-16LE" { want[8] = "true"; } // é is two bytes here too
            assert_eq!(said.lines().collect::<Vec<_>>(), [want.join(" ").as_str(), replacements], "{encoding}: {jvm:?}");
        }
    }
}

/// The override decides whether the stream needs a charset. It still runs, including writes and throws.
#[test]
fn a_virtual_call_can_carry_the_default_charset_to_an_existing_reader() {
    jvmcontract::tool_tier!();
    if !temurin_21::here("a_virtual_call_can_carry_the_default_charset_to_an_existing_reader") { return; }
    let c = classes_or_fail(true).unwrap();
    for method in ["characters", "exception"] {
        proved(c, &format!("claims.CharsetTransport#{method}"), 8);
    }
    for (method, site) in [
        ("bytes", "$Origin.reader"), ("tracking", "$Page.<init>"), ("inspected", "$Inspect.reader"),
        ("mixed", "$Inspect.reader"), ("missing", ".missing"), ("inherited", ".inherited"), ("returned", ".returned"),
    ] {
        let target = format!("claims.CharsetTransport#{method}");
        let answer = run(&options(c, &target, 8, &format!("virtual-charset-{method}")));
        assert_eq!(answer.verdict, Verdict::Unverifiable, "{target}: {}", answer.output);
        let location = format!("in claims.CharsetTransport{site})");
        assert!(answer.output.contains("Charset.defaultCharset()") && answer.output.contains(&location),
            "{target}: {}", answer.output);
    }
    for (encoding, expected) in [("UTF-8", "true"), ("ISO-8859-1", "false")] {
        let jvm = Command::new("java").env("LC_ALL", "C").arg(format!("-Dfile.encoding={encoding}"))
            .arg("-cp").arg(c).arg("claims.CharsetTransport").output().unwrap();
        assert!(jvm.status.success(), "{encoding}: {jvm:?}");
        assert_eq!(String::from_utf8_lossy(&jvm.stdout).trim(), expected, "{encoding}: {jvm:?}");
    }
}

// guards: esc-fbcb488d15674bc0ae3b57da6f94a620
/// Exercise the process boundary. A read from a SAT solver without a current
/// model used to abort the whole process, losing every outcome in the batch.
#[test]
fn oversized_witnesses_are_reported_without_reading_an_unset_model() {
    jvmcontract::tool_tier!();
    let Some(c) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(c).arg("claims.LongWitness").status().unwrap().success());
    for bound in ["100000", "2147483647"] {
        let out = Command::new(env!("CARGO_BIN_EXE_jvmcontract"))
            .args(["prove", "claims.LongWitness#a1", "--engine", "native", "--json", "--assert", "result == 0",
                   "--timeout", "20", "--max-array-length", bound, "--classes"])
            .arg(c).output().unwrap();
        assert_eq!(out.status.code(), Some(1), "{}", String::from_utf8_lossy(&out.stderr));
        let rows: Vec<serde_json::Value> = serde_json::from_slice(&out.stdout).unwrap();
        assert_eq!(rows.len(), 1);
        assert_eq!(rows[0]["verdict"], "unverifiable");
        let reason = rows[0]["problem"].as_str().unwrap();
        assert!(reason.starts_with(bmc::TOO_LONG) && reason.contains("One has arrays of 70001 elements"), "{reason}");
    }
}

// guards: esc-fca929818b71473e9aaf6be26e1e42eb
#[test]
fn replay_refuses_overloads_that_change_the_array_operation() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Fault, Machine};
    let Some(c) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(c).arg("claims.ReplayChecks").status().unwrap().success());
    let cp = jvmcontract::witness::classpath([c]).unwrap();
    for method in ["range", "comparator", "copiedClass", "slicedClass"] {
        let result = Machine::new(&cp).call_static("claims/ReplayChecks", method, "()Z", vec![]);
        assert!(matches!(&result, Err(Fault::Unsupported(reason)) if reason.contains("Arrays.")), "{method}: {result:?}");
    }
}

// guards: esc-fca929818b71473e9aaf6be26e1e42eb
#[test]
fn replay_preserves_the_values_observed_by_java() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Machine, Value};
    let Some(c) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(c).arg("claims.ReplayChecks").status().unwrap().success());
    let cp = jvmcontract::witness::classpath([c]).unwrap();
    for method in ["signedZeros", "nanPayloads", "flagHashes", "boxed"] {
        let result = Machine::new(&cp).call_static("claims/ReplayChecks", method, "()Z", vec![]);
        assert_eq!(result, Ok(Some(Value::Int(1))), "{method}");
    }
}

// guards: esc-fca929818b71473e9aaf6be26e1e42eb
#[test]
fn list_search_replays_the_queries_in_jvm_order() {
    jvmcontract::tool_tier!();
    use jvmcontract::interp::{Fault, Machine, Value};
    let Some(c) = classes() else { return };
    assert!(Command::new("java").arg("-cp").arg(c).arg("claims.ListSearch").status().unwrap().success());
    let cp = jvmcontract::witness::classpath([c]).unwrap();
    let interpret = |method| Machine::new(&cp).call_static("claims/ListSearch", method, "()Z", vec![]);
    for method in ["search", "changed"] {
        assert_eq!(interpret(method), Ok(Some(Value::Int(1))), "{method}");
    }
    assert!(matches!(interpret("structural"), Err(Fault::Unsupported(why)) if why.contains("structural change")));
}
