//! A receiver whose constructor takes dependencies (Phase 5 of `llm-dlc/loops/application-core.md`): each
//! dependency, an application interface, is passed null by the regression check (`equivalence`, so also the heap
//! check of a planned claim) and the property check (`prove`), which hold only of a target that never reaches one
//! (`construction::dependency_reached`); one that does is refused by name, before any proof or cache lookup. The
//! quote family's `QuoteService#fee` is such a target (`tests/application_core_joint.rs`). Each part has a correct
//! case, a planted defect replayed on a JVM, a named boundary, and its cached evidence invalidated.

use std::path::{Path, PathBuf};
use std::process::Command;

use jvmcontract::spec::cache::Reuse;
use jvmcontract::{equivalence, property, Verdict};

const NO_JBMC: &str = "/nonexistent/jbmc";

fn tmp(part: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("dependencies").join(part)
}

/// Compiles `sources` (path under the package root, Java text) into a fresh directory named `name`.
fn compile(name: &str, sources: &[(&str, String)]) -> PathBuf {
    let root = tmp(name);
    let _ = std::fs::remove_dir_all(&root);
    let src = root.join("src");
    let mut files = Vec::new();
    for (path, text) in sources {
        let file = src.join(path);
        std::fs::create_dir_all(file.parent().unwrap()).unwrap();
        std::fs::write(&file, text).unwrap();
        files.push(file);
    }
    let out = root.join("classes");
    let status = Command::new("javac").args(["-g", "-parameters", "-proc:none", "-nowarn", "-d"]).arg(&out).args(&files).status().expect("the tests need javac");
    assert!(status.success(), "{name} compiles");
    out
}

const CLOCK: &str = "package deps;\npublic interface Clock { long now(); }\n";

/// A timer with a start and a clock it was given; `body` is `since`'s body, a package-private helper as the quote
/// service's `fee` is, and `extra` more members.
fn timer(name: &str, body: &str, extra: &str) -> PathBuf {
    let timer = format!(
        "package deps;\npublic class Timer {{\n    private final long start;\n    private final Clock clock;\n    public Timer(long start, Clock clock) {{ this.start = start; this.clock = clock; }}\n    long since(long t) {{\n        {body}\n    }}\n{extra}}}\n"
    );
    compile(name, &[("deps/Clock.java", CLOCK.to_string()), ("deps/Timer.java", timer)])
}

fn options(name: &str, before: &Path, after: &Path, target: &str) -> equivalence::Options {
    let mut options = equivalence::Options::new(before, after, target);
    options.engine = jvmcontract::Engine::Native;
    options.jbmc = NO_JBMC.into();
    let work = tmp(&format!("work-{name}"));
    let _ = std::fs::remove_dir_all(&work);
    options.work = Some(work);
    options
}

fn regression(name: &str, before: &Path, after: &Path, target: &str) -> equivalence::Outcome {
    equivalence::run(&options(name, before, after, target)).unwrap()
}

// guards: esc-5343bdcf2594410eb2651e24487e1f99
#[test]
fn ordinary_equivalence_observes_original_binary_names_in_proofs_and_replayed_witnesses() {
    jvmcontract::tool_tier!();
    let build = |label: &str, body: &str| {
        let source = format!("package before.library; public class Named {{ static class Token {{}} public static String observe(boolean array) {{ return {body}; }} public static void main(String[] args) {{ System.out.println(observe(false)); System.out.println(observe(true)); }} }}");
        compile(label, &[("before/library/Named.java", source)])
    };
    // What a JVM says of one build alone, where nothing is renamed: `observe(false)`, then `observe(true)`.
    let jvm = |classes: &Path| {
        let ran = Command::new("java").args(["-XX:-UsePerfData", "-cp"]).arg(classes).arg("before.library.Named").output().unwrap();
        assert!(ran.status.success(), "{}", String::from_utf8_lossy(&ran.stderr));
        String::from_utf8(ran.stdout).unwrap().lines().map(str::to_string).collect::<Vec<_>>()
    };
    let original = build("reflect-name-original", "array ? Token[][].class.getName() : new Named().getClass().getName()");
    let equal = build("reflect-name-equal", r#"array ? "[[Lbefore.library.Named$Token;" : "before.library.Named""#);
    let changed = build("reflect-name-changed", r#"array ? "[[Lbefore.before.library.Named$Token;" : "before.before.library.Named""#);
    let target = "before.library.Named#observe";
    // The oracle: the original and the equal build print the same two names, and the changed one differs at both inputs.
    // A checker that shows the original its own renamed package agrees with the changed build instead.
    let (said, same, other) = (jvm(&original), jvm(&equal), jvm(&changed));
    assert_eq!(said, ["before.library.Named", "[[Lbefore.library.Named$Token;"]);
    assert_eq!(said, same);
    assert_eq!(other, ["before.before.library.Named", "[[Lbefore.before.library.Named$Token;"]);
    let proved = regression("reflect-name-equal-run", &original, &equal, target);
    assert_eq!(proved.verdict, Verdict::Verified, "{}", proved.output);

    let mut candidate = options("reflect-name-changed-run", &original, &changed, target);
    candidate.cache = Some(tmp("reflect-name-original/cache"));
    for warm in [false, true] {
        let result = equivalence::run(&candidate).unwrap();
        assert_eq!(result.verdict, Verdict::Violation, "{}", result.output);
        assert_eq!(result.reuse.is_some(), warm, "{}", result.output);
        assert!(result.replay.as_ref().is_some_and(|r| r.reproduced), "{}", result.output);
        let w = result.counterexample.unwrap();
        assert!(w.before.contains("before.library.Named") && !w.before.contains("before.before."), "{}", w.before);
        assert!(w.after.contains("before.before.library.Named"), "{}", w.after);
        // The witness is the JVM's own pair of answers at its input.
        let at = usize::from(matches!(w.values[..], [ref array] if array == "true" || array == "1"));
        assert!(w.before.contains(&said[at]) && w.after.contains(&other[at]), "{:?}: {} and {}", w.values, w.before, w.after);
        candidate.work = Some(tmp("reflect-name-warm-run"));
    }

    let name = "before/before/library/Named";
    let path = changed.join(format!("{name}.class"));
    std::fs::create_dir_all(path.parent().unwrap()).unwrap();
    std::fs::write(path, jvmcontract::classfile::writer::ClassWriter::new(name).to_bytes()).unwrap();
    let ambiguous = regression("reflect-name-collision", &original, &changed, target);
    assert_eq!(ambiguous.verdict, Verdict::Unverifiable, "{}", ambiguous.output);
    assert!(ambiguous.problem.unwrap().contains("collides with the relocated previous class"));
}

// guards: esc-c3b3508ac55b4eba80687b7abd7e3c08
#[test]
fn a_cached_class_lookup_cannot_hide_a_newly_available_class() {
    jvmcontract::tool_tier!();
    let caller = r#"package lookup; public class Probe {
        public static boolean present() {
            try { Class.forName("lookup.Optional"); return true; }
            catch (ClassNotFoundException missing) { return false; }
        }
        public static void main(String[] args) { System.out.println(present()); }
    }"#;
    let before = compile("dynamic-class-lookup", &[("lookup/Probe.java", caller.into())]);
    let after = tmp("dynamic-class-lookup/after");
    std::fs::create_dir_all(after.join("lookup")).unwrap();
    std::fs::copy(before.join("lookup/Probe.class"), after.join("lookup/Probe.class")).unwrap();
    let mut o = options("dynamic-class-absent", &before, &after, "lookup.Probe#present");
    o.cache = Some(tmp("dynamic-class-lookup/cache"));
    let jar = tmp("dynamic-class-lookup/resources.jar");
    let bundle = |text: &str| {
        let dir = tmp("dynamic-class-lookup");
        std::fs::write(dir.join("provider.properties"), text).unwrap();
        assert!(Command::new("jar").args(["--create", "--file"]).arg(&jar).arg("-C").arg(&dir)
            .arg("provider.properties").status().unwrap().success());
    };
    bundle("value=1");
    o.classpath.push(jar.clone());
    let absent = equivalence::run(&o).unwrap();
    assert_eq!(absent.verdict, Verdict::Verified, "{}", absent.output);
    let unchanged = equivalence::run(&o).unwrap();
    assert!(matches!(unchanged.reuse, Some(Reuse::Exact { .. })), "{}", unchanged.output);
    bundle("value=2");
    let resource_edit = equivalence::run(&o).unwrap();
    assert_eq!(resource_edit.verdict, Verdict::Verified, "{}", resource_edit.output);
    assert!(resource_edit.reuse.is_none(), "{}", resource_edit.output);
    std::fs::write(after.join("lookup/Optional.class"), jvmcontract::classfile::writer::ClassWriter::new("lookup/Optional").to_bytes()).unwrap();
    o.work = Some(tmp("dynamic-class-lookup/after-addition"));
    let added = equivalence::run(&o).unwrap();
    assert_eq!(added.verdict, Verdict::Violation, "{}", added.output);
    assert!(added.reuse.is_none(), "{}", added.output);
    let witness = added.counterexample.unwrap();
    // Asked again, the stored answer is the one just found, and not the proof from before the class was there.
    o.work = Some(tmp("dynamic-class-lookup/after-addition-again"));
    let again = equivalence::run(&o).unwrap();
    assert_eq!(again.verdict, Verdict::Violation, "{}", again.output);
    assert!(again.reuse.is_some(), "{}", again.output);
    let stored = again.counterexample.unwrap();
    assert_eq!((&stored.before, &stored.after), (&witness.before, &witness.after));
    for (build, expected, report) in [(&before, "false", &witness.before), (&after, "true", &witness.after)] {
        let replay = Command::new("java").args(["-XX:-UsePerfData", "-cp"]).arg(build).arg("lookup.Probe").output().unwrap();
        assert!(replay.status.success());
        assert_eq!(String::from_utf8(replay.stdout).unwrap().trim(), expected);
        assert_eq!(report, expected);
    }
    // A second provider in front of the first. Neither holds the class, so both JVMs answer as before, and the checker
    // does too: once found and once stored. Whether the first of the two is found anew is left open here.
    let second = tmp("dynamic-class-lookup/second.jar");
    std::fs::write(tmp("dynamic-class-lookup/second.properties"), "value=3").unwrap();
    assert!(Command::new("jar").args(["--create", "--file"]).arg(&second).arg("-C").arg(tmp("dynamic-class-lookup"))
        .arg("second.properties").status().unwrap().success());
    o.classpath = vec![second.clone(), jar.clone()];
    for (build, expected) in [(&before, "false"), (&after, "true")] {
        let cp = std::env::join_paths([build.as_path(), second.as_path(), jar.as_path()]).unwrap();
        let said = Command::new("java").args(["-XX:-UsePerfData", "-cp"]).arg(cp).arg("lookup.Probe").output().unwrap();
        assert_eq!(String::from_utf8(said.stdout).unwrap().trim(), expected);
    }
    for stored in [false, true] {
        o.work = Some(tmp(&format!("dynamic-class-lookup/reordered-{stored}")));
        let moved = equivalence::run(&o).unwrap();
        assert_eq!(moved.verdict, Verdict::Violation, "{}", moved.output);
        assert!(moved.reuse.is_some() || !stored, "{}", moved.output);
        let w = moved.counterexample.unwrap();
        assert_eq!((&w.before, &w.after), (&witness.before, &witness.after));
    }
}

/// Two providers hold a class of one name. The JVM takes the first, so their order is something the program sees.
#[test]
fn a_cached_answer_does_not_outlive_a_change_in_the_order_of_two_providers() {
    jvmcontract::tool_tier!();
    let probe = "package lookup; public class Probe { public static int which() { return Choice.value(); } public static void main(String[] args) { System.out.println(which()); } }";
    let choice = |value: u8| format!("package lookup; public class Choice {{ public static int value() {{ return {value}; }} }}");
    let before = compile("provider-order", &[("lookup/Probe.java", probe.into()), ("lookup/Choice.java", choice(1))]);
    let root = tmp("provider-order");
    // The application's own folder holds no Choice: each side finds it in a provider.
    std::fs::remove_file(before.join("lookup/Choice.class")).unwrap();
    let after = root.join("after");
    std::fs::create_dir_all(after.join("lookup")).unwrap();
    std::fs::copy(before.join("lookup/Probe.class"), after.join("lookup/Probe.class")).unwrap();
    let provider = |value: u8| {
        let name = format!("provider-order-{value}");
        let classes = compile(&name, &[("lookup/Choice.java", choice(value))]);
        let jar = root.join(format!("choice-{value}.jar"));
        assert!(Command::new("jar").args(["--create", "--file"]).arg(&jar).arg("-C").arg(&classes).arg("lookup/Choice.class").status().unwrap().success());
        jar
    };
    let (one, two) = (provider(1), provider(2));
    let mut o = options("provider-order", &before, &after, "lookup.Probe#which");
    o.cache = Some(root.join("cache"));
    o.before_classpath = Some(vec![one.clone(), two.clone()]);
    let jvm = |classes: &Path, providers: &[PathBuf]| {
        let cp = std::env::join_paths(std::iter::once(classes.to_path_buf()).chain(providers.iter().cloned())).unwrap();
        let ran = Command::new("java").args(["-XX:-UsePerfData", "-cp"]).arg(cp).arg("lookup.Probe").output().unwrap();
        assert!(ran.status.success(), "{}", String::from_utf8_lossy(&ran.stderr));
        String::from_utf8(ran.stdout).unwrap().trim().to_string()
    };
    let old = jvm(&before, &[one.clone(), two.clone()]);
    assert_eq!(old, "1");
    // Each order is asked twice: the stored answer is the one first found, and both are the JVM's.
    for (label, order, same) in [("kept", [one.clone(), two.clone()], true), ("swapped", [two, one], false)] {
        let new = jvm(&after, &order);
        assert_eq!(new == old, same, "{label}: the JVM says {old} and {new}");
        o.classpath = order.to_vec();
        for warm in [false, true] {
            o.work = Some(tmp(&format!("work-provider-order-{label}-{warm}")));
            let answer = equivalence::run(&o).unwrap();
            assert_eq!(answer.verdict, if same { Verdict::Verified } else { Verdict::Violation }, "{label}: {}", answer.output);
            // The proof of the first order is never the answer to the second.
            assert_eq!(answer.reuse.is_some(), warm, "{label}: {}", answer.output);
            if let Some(w) = answer.counterexample {
                assert_eq!((w.before, w.after), (old.clone(), new.clone()), "{label}");
            }
        }
    }
}

// guards: esc-061fb25bf3c045bf973b3fb7bae716d4 esc-1774fe349dca4d4481cd7a93d0ac09cd
#[test]
fn original_loaders_keep_resource_bytes_and_cache_keys_separate() {
    jvmcontract::tool_tier!();
    // The local JAR handler contract is qualified on this exact image.
    const NAME: &str = "original_loaders_keep_resource_bytes_and_cache_keys_separate";
    const AGAIN: &str = "JVMCONTRACT_DEPENDENCIES_UNDER_21";
    let version = Command::new("java").arg("-version").output().unwrap();
    if !String::from_utf8_lossy(&version.stderr).contains("Temurin-21.0.13+9") {
        // The checker reads the JDK of its own process, and the JVM beside it is that process's java. So with another
        // default Java the test runs once more, alone, in a process whose Java is the image. Until 2026-12-26 it
        // returned here and checked nothing.
        assert!(std::env::var_os(AGAIN).is_none(), "the process started for Temurin 21.0.13+9 runs another Java");
        let jdk = std::env::var_os("HOME").map(|home| PathBuf::from(home).join(".sdkman/candidates/java/21.0.13.0+9-tem"))
            .filter(|jdk| ["java", "javac", "jar"].iter().all(|tool| jdk.join("bin").join(tool).is_file()));
        let Some(jdk) = jdk else {
            use std::io::Write;
            let reason = "the resource checks require Temurin-21.0.13+9 on PATH or in $HOME/.sdkman/candidates/java/21.0.13.0+9-tem";
            assert!(std::env::var("JVMCONTRACT_SKIP_MISSING_TOOLS").is_ok_and(|v| v == "1"), "{reason}");
            writeln!(std::io::stderr(), "Skipping the resource checks because {reason}.").unwrap();
            return;
        };
        let path = std::env::join_paths(std::iter::once(jdk.join("bin")).chain(std::env::split_paths(&std::env::var_os("PATH").unwrap_or_default()))).unwrap();
        let ran = Command::new(std::env::current_exe().unwrap()).args(["--exact", NAME, "--nocapture"])
            .env("JAVA_HOME", &jdk).env("PATH", path).env(AGAIN, "1").output().unwrap();
        let said = format!("{}{}", String::from_utf8_lossy(&ran.stdout), String::from_utf8_lossy(&ran.stderr));
        assert!(ran.status.success() && said.contains("1 passed"), "under {}:\n{said}", jdk.display());
        return;
    }
    // A key in a folder of its own with a nested name, and the plain key of the case where the mistake was met.
    for (label, key) in [("nested", "META-INF/services/paint$Marker"), ("plain", "META-INF/paint")] {
        let source = r#"package loader;
            public class Gate {
                public static int read(boolean selected) throws Exception {
                    String key = selected ? "KEY" : "META-INF/absent";
                    var hits = Gate.class.getClassLoader().getResources(key);
                    if (!hits.hasMoreElements()) return -1;
                    try (var input = hits.nextElement().openStream()) { return input.read(); }
                }
                public static void main(String[] args) throws Exception {System.out.println(read(false) + "," + read(true));}
            }"#.replace("KEY", key);
        let before = compile(&format!("original-loader-old-{label}"), &[("loader/Gate.java", source.clone())]);
        let after = compile(&format!("original-loader-new-{label}"), &[("loader/Gate.java", source.replace("return input.read();", "return input.read() & 255;"))]);
        let resource = |classes: &Path, byte: u8| {
            let root = classes.parent().unwrap();
            std::fs::create_dir_all(root.join(key).parent().unwrap()).unwrap();
            std::fs::write(root.join(key), [byte]).unwrap();
            let jar = root.join("palette.jar");
            assert!(Command::new("jar").arg("cf").arg(&jar).arg("-C").arg(root).arg(key).status().unwrap().success());
            jar
        };
        let old_jar = resource(&before, 65);
        let new_jar = resource(&after, 65);
        let mut o = options(&format!("original-loader-resources-{label}"), &before, &after, "loader.Gate#read");
        o.before_classpath = Some(vec![old_jar.clone()]);
        o.classpath = vec![new_jar.clone()];
        o.cache = Some(before.parent().unwrap().join("proof-cache"));
        let cold = equivalence::run(&o).unwrap();
        assert_eq!(cold.verdict, Verdict::Verified, "{label}: {:?} {}", cold.problem, cold.output);
        assert!(matches!(equivalence::run(&o).unwrap().reuse, Some(Reuse::Exact { .. })), "{label}");
        resource(&after, 66);
        // The changed byte is found without the stored proof, the first time and when asked again. A refutation that only
        // a JVM can repeat is not stored, so both answers are found anew.
        for _ in 0..2 {
            let changed = equivalence::run(&o).unwrap();
            assert_eq!(changed.verdict, Verdict::Violation, "{label}: {}", changed.output);
            assert!(changed.reuse.is_none(), "{label}: {}", changed.output);
            let w = changed.counterexample.unwrap();
            assert_eq!((w.before.as_str(), w.after.as_str()), ("65", "66"), "{label}");
        }
        for (classes, jar, output) in [(&before, old_jar, "-1,65"), (&after, new_jar, "-1,66")] {
            let cp = std::env::join_paths([classes.as_path(), jar.as_path()]).unwrap();
            let jvm = Command::new("java").args(["-XX:-UsePerfData", "-cp"]).arg(cp).arg("loader.Gate").output().unwrap();
            assert!(jvm.status.success());
            assert_eq!(String::from_utf8(jvm.stdout).unwrap().trim(), output, "{label}");
        }
    }
}

fn prove(name: &str, classes: &Path, target: &str, assume: Option<&str>, assert: &str) -> property::Outcome {
    let mut options = property::Options::new(&[classes.to_path_buf()], target);
    options.engine = jvmcontract::Engine::Native;
    options.jbmc = NO_JBMC.into();
    options.assume = assume.map(str::to_string);
    options.assert = Some(assert.into());
    let work = tmp(&format!("work-{name}"));
    let _ = std::fs::remove_dir_all(&work);
    options.work = Some(work);
    property::run(&options).unwrap()
}

/// The correct case and the defect: a rewrite of `since` that never reaches the clock is proved over every start,
/// the clock passed null, and the domain says so; an off-by-one is refuted, and its witness, whose receiver is
/// made with the null clock, is run on a JVM, which can call the package-private target. The property check makes
/// the same receiver.
#[test]
fn a_target_that_never_reaches_its_dependencies_is_checked_with_each_null() {
    jvmcontract::tool_tier!();
    let before = timer("before", "return t - start;", "");
    let after = timer("after", "long d = t;\n        d -= start;\n        return d;", "");
    let o = regression("rewrite", &before, &after, "deps.Timer#since");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let domain = o.domain.clone().unwrap_or_default();
    assert!(domain.contains("clock: null, a dependency of deps.Clock"), "the domain names the null dependency: {domain}");

    let defect = timer("off-by-one", "return t - start + 1;", "");
    let o = regression("off-by-one", &before, &defect, "deps.Timer#since");
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
    let c = o.counterexample.as_ref().unwrap();
    assert!(c.input.contains("new Timer(") && c.input.contains(", null)"), "the witness makes the receiver with a null clock: {}", c.input);
    let replay = o.replay.as_ref().expect("replayed");
    assert!(replay.reproduced, "{}", o.output);
    assert!(o.output.contains("run on a JVM") && o.output.contains("where the harness fails on it too"), "an object made by its constructor is run on a JVM, which calls the package-private target: {}", o.output);

    let o = prove("property", &after, "deps.Timer#since", Some("t >= this.start && this.start >= 0"), "result >= 0");
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    let o = prove("property-defect", &defect, "deps.Timer#since", Some("t >= this.start && this.start >= 0"), "result == t - this.start");
    assert_eq!(o.verdict, Verdict::Violation, "{}", o.output);
}

/// The named boundary: a target that calls a method on a dependency, reads the field that holds it, or hands it on
/// to a helper that does is refused by name in either version and in the property check, since a null stands for
/// no object a run could have; so is a dependency that is no interface, and a plan whose dependency is misnamed.
#[test]
fn a_target_that_reaches_a_dependency_is_refused_by_name() {
    jvmcontract::tool_tier!();
    let before = timer("boundary-before", "return t - start;", "");
    let calls = timer("calls", "return clock.now() - start;", "");
    let o = regression("calls", &before, &calls, "deps.Timer#since");
    assert_eq!(o.verdict, Verdict::Unverifiable);
    let problem = o.problem.unwrap_or_default();
    assert!(problem.contains("in the new version") && problem.contains("this.clock, a deps.Clock") && problem.contains("deps.Clock.now"), "{problem}");
    let o = regression("calls-before", &calls, &before, "deps.Timer#since");
    assert!(o.problem.as_deref().unwrap_or_default().contains("in the previous version"), "{}", o.output);

    let tests = timer("tests", "return clock == null ? t - start : 0;", "");
    let o = regression("tests", &before, &tests, "deps.Timer#since");
    assert!(o.problem.as_deref().unwrap_or_default().contains("uses the field deps.Timer.clock, which holds the dependency this.clock"), "{}", o.output);

    let handed = timer("handed", "return read(clock) - start;", "    static long read(Clock c) { return c.now(); }\n");
    let o = regression("handed", &before, &handed, "deps.Timer#since");
    assert!(o.problem.as_deref().unwrap_or_default().contains("reaches"), "{}", o.output);

    let o = prove("calls-property", &calls, "deps.Timer#since", None, "true");
    assert_eq!(o.verdict, Verdict::Unverifiable);
    assert!(o.problem.as_deref().unwrap_or_default().contains("this.clock, a deps.Clock"), "{}", o.output);

    let abstract_clock = compile("abstract", &[
        ("deps/Clock.java", "package deps;\npublic abstract class Clock { public abstract long now(); }\n".into()),
        ("deps/Timer.java", "package deps;\npublic class Timer {\n    private final long start;\n    private final Clock clock;\n    public Timer(long start, Clock clock) { this.start = start; this.clock = clock; }\n    long since(long t) { return t - start; }\n}\n".into()),
    ]);
    let o = regression("abstract", &abstract_clock, &abstract_clock, "deps.Timer#since");
    assert!(o.problem.as_deref().unwrap_or_default().contains("deps.Clock is abstract"), "{}", o.output);

    // A plan names each dependency by its path from the root, as a leaf.
    let plan = |path: &str, class: &str| -> jvmcontract::construction::Plans {
        let one = serde_json::json!({
            "nodes": [{"id": 0, "class": "deps.Timer", "maker": {"kind": "constructor", "descriptor": "(JLdeps/Clock;)V"}, "args": [
                {"kind": "leaf", "path": "this.start", "type": "long"},
                {"kind": "dependency", "path": path, "class": class}
            ]}],
            "roots": [{"name": "this", "value": {"kind": "node", "id": 0}}],
            "restrictions": ["the clock is a dependency, passed null"],
            "bounds": {"nodes": 1, "max_array_length": 4, "setup_calls": 0}
        });
        serde_json::from_value(serde_json::json!({"before": one, "after": one})).unwrap()
    };
    let after = timer("plan-after", "long d = t;\n        d -= start;\n        return d;", "");
    let mut o = options("plan", &before, &after, "deps.Timer#since");
    o.plan = Some(plan("this.clock", "deps.Clock"));
    let verified = equivalence::run(&o).unwrap();
    assert_eq!(verified.verdict, Verdict::Verified, "{}", verified.output);
    let mut o = options("plan-misnamed", &before, &after, "deps.Timer#since");
    o.plan = Some(plan("this.watch", "deps.Clock"));
    let refused = equivalence::run(&o).unwrap();
    assert!(refused.problem.as_deref().unwrap_or_default().contains("which the check names this.clock"), "{}", refused.output);
    let mut o = options("plan-not-interface", &before, &after, "deps.Timer#since");
    o.plan = Some(plan("this.clock", "deps.Timer"));
    let refused = equivalence::run(&o).unwrap();
    assert!(refused.problem.as_deref().unwrap_or_default().contains("the constructor takes a deps.Clock"), "{}", refused.output);
}

/// The cached evidence: a proof over the null clock is reused by its exact rerun; a build whose target now reaches
/// the clock is refused before the lookup, never answered by the stored proof; and an edit of the constructor,
/// which stores the clock, is another claim, proved again.
#[test]
fn a_cached_proof_over_a_null_dependency_is_never_reused_once_the_target_reaches_it() {
    jvmcontract::tool_tier!();
    let cache = tmp("cache");
    let _ = std::fs::remove_dir_all(&cache);
    let before = timer("cache-before", "return t - start;", "");
    let after = timer("cache-after", "long d = t;\n        d -= start;\n        return d;", "");
    let run = |name: &str, after: &Path| {
        let mut o = options(name, &before, after, "deps.Timer#since");
        o.cache = Some(cache.clone());
        equivalence::run(&o).unwrap()
    };
    let cold = run("cache-cold", &after);
    assert_eq!(cold.verdict, Verdict::Verified, "{}", cold.output);
    assert!(cold.reuse.is_none(), "{:?}", cold.reuse);
    let rerun = run("cache-rerun", &after);
    assert_eq!(rerun.verdict, Verdict::Verified, "{}", rerun.output);
    let Some(Reuse::Exact { key, .. }) = &rerun.reuse else { panic!("the exact rerun is the stored proof: {:?}", rerun.reuse) };

    let reaches = timer("cache-reaches", "long d = t;\n        d -= start;\n        return d + (clock == null ? 0 : 1);", "");
    let o = run("cache-reaches", &reaches);
    assert_eq!(o.verdict, Verdict::Unverifiable, "{}", o.output);
    assert!(o.reuse.is_none() && o.problem.as_deref().unwrap_or_default().contains("reaches a dependency"), "{}", o.output);

    let edited = compile("cache-edited", &[
        ("deps/Clock.java", CLOCK.to_string()),
        ("deps/Timer.java", "package deps;\npublic class Timer {\n    private final long start;\n    private final Clock clock;\n    public Timer(long start, Clock clock) { this.start = start; this.clock = null; }\n    long since(long t) {\n        long d = t;\n        d -= start;\n        return d;\n    }\n}\n".into()),
    ]);
    let o = run("cache-edited", &edited);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    match &o.reuse {
        None => {}
        Some(Reuse::Exact { key: k, .. }) => assert_ne!(k, key, "an edit of the constructor is another claim"),
        Some(other) => panic!("{other:?}"),
    }
    assert!(o.reuse.is_none(), "an edit of the constructor alone is proved again: {:?}", o.reuse);
}
