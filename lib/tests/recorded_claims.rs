//! Replay benchmark verdicts and recorded JVM calls on the native checker.
//! The inputs are a single snapshot. See lib/tools/record_checker_cases.py.
use jvmcontract::classpath::ClassPath;
use jvmcontract::interp::{Fault, Machine, Value};
use jvmcontract::{bmc, digest, equivalence, jimage::JImage, property, Engine, Verdict};
use serde::Deserialize;
use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};

#[derive(Deserialize)]
struct Snapshot {
    classes: BTreeMap<String, String>,
    cases: Vec<Case>,
    calls: Vec<Call>,
    conflict: String,
}

#[derive(Deserialize)]
struct Case {
    id: String,
    target: String,
    expected: Verdict,
    #[serde(rename = "nativeStrict")]
    previous: Option<Verdict>,
    #[serde(flatten)]
    claim: Claim,
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "lowercase")]
enum Claim {
    Property {
        classes: Option<String>,
        assume: Option<String>,
        assert: String,
        throws: Vec<String>,
    },
    Regression {
        before: String,
        after: String,
        #[serde(rename = "unchangedUnless")]
        unless: Option<String>,
    },
}

#[derive(Deserialize)]
struct Call {
    target: String,
    args: Vec<i32>,
    expected: String,
    check: String,
    gap: Option<String>,
    unwind: Option<u32>,
}

impl Case {
    fn run(&self, jars: &BTreeMap<String, PathBuf>, work: PathBuf) -> Result<(Verdict, Option<String>), jvmcontract::Error> {
        match &self.claim {
            Claim::Property { classes, assume, assert, throws } => {
                let input = &jars[classes.as_deref().unwrap_or("conformance")];
                let mut o = property::Options::new(std::slice::from_ref(input), &self.target);
                o.engine = Engine::Native;
                o.contract_library = false;
                o.work = Some(work);
                o.assume = assume.clone();
                o.assert = Some(assert.clone());
                o.throws = throws.clone();
                let answer = property::run(&o)?;
                Ok((answer.verdict, answer.problem))
            }
            Claim::Regression { before, after, unless } => {
                let mut o = equivalence::Options::new(&jars[before], &jars[after], &self.target);
                o.engine = Engine::Native;
                o.contract_library = false;
                o.work = Some(work);
                o.unchanged_unless = unless.clone();
                let answer = equivalence::run(&o)?;
                Ok((answer.verdict, answer.problem))
            }
        }
    }
}

// Check both consumers of the JVM records. The interpreter must return the
// recorded value (or exact exception), and the checker must prove the
// concrete assertion compiled with that value by the recorder.
fn interpret(cp: &ClassPath, call: &Call) -> String {
    let (name, method) = call.target.split_once('#').unwrap();
    let class = name.replace('.', "/");
    let definition = cp.application(&class).unwrap().unwrap();
    let signature = &definition.methods.iter().find(|m| m.name == method).unwrap().descriptor;
    let mut vm = Machine::new(cp);
    // As for counterexample replay, exercise the call, including its static
    // writes, in a new machine. We aren't asking whether the method is pure.
    vm.monitor = false;
    let args: Vec<_> = call.args.iter().copied().map(Value::Int).collect();
    match vm.call_static(&class, method, signature, args) {
        Ok(Some(Value::Int(n))) if signature.ends_with(")Z") => format!("bool {}", n != 0),
        Ok(Some(Value::Int(n))) => format!("int {n}"),
        Err(Fault::Throw(r)) => format!("throws {}", vm.class_of(r).replace('/', ".")),
        Err(Fault::Unsupported(why)) => format!("unsupported {why}"),
        other => format!("{other:?}"),
    }
}

// The checker reads classes from the JDK image. Make only the data available,
// so a new dependency on compiling Java or launching a JVM cannot go unnoticed.
// This binary has just one test. Nothing else in the suite inherits its environment.
fn image_only(work: &Path) {
    let home = JImage::find_java_home().expect("the checker needs a JDK image");
    let image = work.join("jdk");
    std::fs::create_dir_all(image.join("lib")).unwrap();
    for file in ["lib/modules", "release"] {
        std::os::unix::fs::symlink(home.join(file).canonicalize().unwrap(), image.join(file)).unwrap();
    }
    std::env::set_var("JAVA_HOME", &image);
    std::env::set_var("PATH", image.join("bin"));
}

#[test]
fn saved_claims_and_concrete_calls_match_their_jvm_records() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("benchmark/recorded");
    let snapshot: Snapshot = serde_json::from_slice(&std::fs::read(root.join("cases.json")).unwrap()).unwrap();
    assert_eq!((snapshot.cases.len(), snapshot.calls.len()), (189, 47));
    let jars: BTreeMap<_, _> = snapshot.classes.into_iter().map(|(name, hash)| {
        let path = root.join(format!("{name}.jar"));
        assert_eq!(digest::sha256_hex(&std::fs::read(&path).unwrap()), hash, "{name}");
        (name, path)
    }).collect();
    let work = tempfile::tempdir().unwrap();
    image_only(work.path());
    let mut wrong = Vec::new();
    let mut gaps = Vec::new();
    let mut ids = BTreeSet::new();
    let mut known = Vec::new();
    // This snapshot precedes 4eb86b6eeee1. Only that decoder, which conflates
    // boolean[] and byte[], can report the already recorded opposite answers.
    let old = digest::sha256_hex(include_bytes!("../src/classfile/bytecode.rs"))
        == "7d6efff691fe1ac69d540cb9e86c054b5dfd1f173d9ec5b96b440a650c681c20";
    // Only the input records are shared. Each worker builds its own checker
    // and each claim has its own work folder. Report in stable case order.
    let workers = std::thread::available_parallelism().map_or(1, |n| n.get().min(4));
    let answers = std::thread::scope(|scope| {
        let tasks: Vec<_> = (0..workers).map(|offset| {
            let jobs = snapshot.cases.iter().enumerate().skip(offset).step_by(workers);
            let (jars, root) = (&jars, work.path());
            scope.spawn(move || jobs.map(|(i, c)| (i, c.run(jars, root.join(i.to_string())))).collect::<Vec<_>>())
        }).collect();
        tasks.into_iter().flat_map(|t| t.join().unwrap()).collect::<BTreeMap<_, _>>()
    });
    for (i, answer) in answers {
        let case = &snapshot.cases[i];
        assert!(ids.insert(&case.id), "duplicate {}", case.id);
        match answer {
            Ok((v, _)) if v == case.expected => (),
            Ok((Verdict::Unverifiable, _)) if case.previous == Some(Verdict::Unverifiable) => gaps.push(&case.id),
            Ok((Verdict::Violation, _)) if old && case.id == "conformance/flags/1" => {
                known.push(format!("{}: JVM verified, checker violation", case.id));
            }
            Ok((v, why)) => wrong.push(format!("{}: JVM {:?}, got {v:?} {why:?}", case.id, case.expected)),
            Err(e) => wrong.push(format!("{}: {e}", case.id)),
        }
    }

    let mut cp = ClassPath::new();
    for group in ["samples", "failures", "conformance", "slips"] {
        cp.add(&jars[group]).unwrap();
    }
    let cp = cp.with_default_jdk();
    // Both was compiled before Right acquired a competing default. The JVM
    // reports a linkage error. Neither implementation can be selected.
    assert_eq!(snapshot.conflict, "throws java.lang.IncompatibleClassChangeError");
    for owner in ["Slips$Left", "Right"] {
        assert!(cp.checker_method(owner, "side", "()I").is_some(), "missing {owner}.side");
    }
    assert!(cp.application("Slips$Both").unwrap().is_some());
    if cp.checker_method("Slips$Both", "side", "()I").is_some() {
        wrong.push("Slips#conflict: selected a method despite conflicting defaults".into());
    }
    for call in &snapshot.calls {
        let value = interpret(&cp, call);
        let (class, method) = call.check.split_once('#').unwrap();
        let mut options = bmc::Options::default();
        if let Some(bound) = call.unwind {
            options.unwind = bound;
        }
        let answer = bmc::check(&cp, class, method, &options).unwrap();
        if value != call.expected || answer.verdict != Verdict::Verified {
            let line = format!("{}{:?}: JVM {}, interpreter {value}, checker {:?} {:?}", call.target,
                               call.args, call.expected, answer.verdict, answer.problem);
            let problem = answer.problem.as_deref().unwrap_or("");
            if old && call.target == "conformance.Conformance#flags"
                && value == "throws java.lang.ClassCastException"
                && answer.verdict == Verdict::Unverifiable && problem.contains("ClassCastException") {
                known.push(line);
            } else if call.gap.as_ref().is_some_and(|name| {
                (value == call.expected || (value.starts_with("unsupported ") && value.contains(name)))
                    && (answer.verdict == Verdict::Verified ||
                        (answer.verdict == Verdict::Unverifiable && problem.contains(name)))
            }) {
                gaps.push(&call.check);
            } else {
                wrong.push(line);
            }
        }
    }
    println!("checker replays: {} claims, {} calls, one default conflict, {} unresolved, {} known differences before 4eb86b6eeee1",
             ids.len(), snapshot.calls.len(), gaps.len(), known.len());
    println!("checker replays: unresolved {gaps:?}");
    for line in known {
        println!("checker replays: known difference {line}");
    }
    assert!(wrong.is_empty(), "unexpected checker answers:\n{}", wrong.join("\n"));
}
