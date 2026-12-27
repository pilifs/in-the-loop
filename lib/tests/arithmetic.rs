//! Arithmetic held to a JVM on all sides: every public static method of `Math`, `StrictMath` and the wrappers over
//! primitives, on the operands arithmetic goes wrong at.
//!
//! The interpreter replays the checker's witnesses and derives behavioural contracts, and the own checker computes the
//! methods by circuits of its own (`src/bmc/integers.rs`, `src/bmc/floating.rs`) or by the JDK's bytecode
//! (`gaps::runs_from_image`). A wrong model on one side is wrong everywhere, and only a JVM shows it. The methods come
//! from the JDK image, so one that gains a model is compared without being listed here.

use std::fmt::Write as _;
use std::io::Write as _;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::OnceLock;

use jvmcontract::bmc::gaps::{jdk_static_call, runs_from_image, JdkCall};
use jvmcontract::classfile::{Insn, Kind, MethodDescriptor, Type};
use jvmcontract::classpath::ClassPath;
use jvmcontract::interp::{natives, Fault, Machine, Value};
use jvmcontract::{property, Engine, Verdict};

mod temurin_21;

const OWNERS: [&str; 10] = ["java/lang/Math", "java/lang/StrictMath", "java/lang/Integer", "java/lang/Long", "java/lang/Short",
    "java/lang/Byte", "java/lang/Boolean", "java/lang/Character", "java/lang/Double", "java/lang/Float"];

/// Methods whose result Java specifies to within an error, so that two correct implementations differ. One that runs
/// from the image is held to the JVM all the same, since the image's bytecode is what the JVM runs.
const NOT_EXACT: [&str; 21] = ["sin", "cos", "tan", "asin", "acos", "atan", "atan2", "exp", "log", "log10", "pow", "cbrt", "sinh", "cosh", "tanh",
    "hypot", "expm1", "log1p", "toRadians", "toDegrees", "random"];

/// The code points for a method of one character: Latin, the borders of the blocks the interpreter answers for
/// (`settled_letters` in `src/interp/natives.rs`) and a few of every other block.
fn code_points() -> Vec<i64> {
    let borders = [0x180, 0x386, 0x482, 0x2000, 0x2070, 0x3041, 0x3097, 0x30a1, 0x30fb, 0x4e00, 0xa000, 0xac00, 0xd7a4, 0xd800, 0xf900, 0x11_0000];
    (-1..0x180).chain(borders.into_iter().flat_map(|b| b - 2..b + 2)).chain((0x180..0x11_0000).step_by(1009)).collect()
}

fn operands(ty: &Type) -> Vec<i64> {
    let floats = [0.0, -0.0, 0.5, -0.5, 1.5, 2.5, -2.5, 0.499_999_999_999_999_94, 1.0, -1.0, 1e10, 4_503_599_627_370_497.0, 9e18, -9e18, 1e300,
        f64::MIN_POSITIVE, f64::MAX, f64::MIN, f64::INFINITY, f64::NEG_INFINITY, f64::NAN, 5e-324];
    match ty {
        Type::Boolean => vec![0, 1],
        Type::Byte => vec![0, 1, -1, 7, 127, -128],
        Type::Short => vec![0, 1, -1, 255, 256, 32767, -32768],
        Type::Char => vec![0, 9, 48, 57, 65, 90, 97, 122, 0xb2, 0x660, 0xff21, 0xffff],
        Type::Int => [0, 1, -1, 2, -2, 3, 7, -7, 10, 1000, 31, 32, 33, 65535, 1 << 16, 1 << 30, (1 << 30) + 5, (1 << 30) + 10, 0x5555_5555, -0x7654_3210, i32::MIN,
            i32::MIN + 1, i32::MAX - 1, i32::MAX].map(i64::from).to_vec(),
        Type::Long => vec![0, 1, -1, 2, -2, 3, 7, -7, 1000, 63, 64, 1 << 31, 1 << 32, 0x5555_5555_0000_0000, -0x7654_3210_0123_4567, (1 << 62) + 5, (1 << 62) + 10,
            i64::from(i32::MIN), i64::from(i32::MAX) + 1, 3_037_000_499, 3_037_000_500, i64::MIN, i64::MIN + 1, i64::MAX - 1, i64::MAX],
        // With a NaN that is negative and one that is signaling.
        Type::Double => floats.iter().map(|d| d.to_bits() as i64).chain([0xfff8_0000_0000_0001_u64 as i64, 0x7ff0_0000_0000_0001]).collect(),
        Type::Float => floats.iter().map(|d| i64::from((*d as f32).to_bits()))
            .chain([i64::from(0.499_999_97f32.to_bits()), i64::from(8_388_609.0f32.to_bits()), 0xffc0_0001, 0x7f80_0001]).collect(),
        _ => Vec::new(),
    }
}

fn value(ty: &Type, bits: i64) -> Value {
    match ty {
        Type::Long => Value::Long(bits),
        Type::Double => Value::Double(f64::from_bits(bits as u64)),
        Type::Float => Value::Float(f32::from_bits(bits as u32)),
        _ => Value::Int(bits as i32),
    }
}

/// A method compared, with the operands and the JVM's answer on each: the result's bits, or the exception's class.
struct Compared {
    owner: &'static str,
    name: String,
    descriptor: String,
    types: MethodDescriptor,
    answers: Vec<(Vec<i64>, String)>,
}

impl Compared {
    fn call(&self) -> String {
        format!("{}.{}{}", self.owner, self.name, self.descriptor)
    }

    fn over_integers(&self) -> bool {
        self.types.params.iter().chain([&self.types.ret]).all(|t| matches!(t, Type::Boolean | Type::Byte | Type::Short | Type::Char | Type::Int | Type::Long))
    }

    fn exact(&self) -> bool {
        !NOT_EXACT.contains(&self.name.as_str())
    }
}

struct Jvm {
    classes: PathBuf,
    methods: Vec<Compared>,
}

fn run(command: &mut Command) -> String {
    let done = command.output().unwrap();
    assert!(done.status.success(), "{command:?}\n{}", String::from_utf8_lossy(&done.stderr));
    String::from_utf8(done.stdout).unwrap()
}

/// The JVM's answers for every method, asked once for the tests of this file.
fn jvm() -> Option<&'static Jvm> {
    static JVM: OnceLock<Option<Jvm>> = OnceLock::new();
    JVM.get_or_init(|| {
        let classes = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("arithmetic");
        let _ = std::fs::remove_dir_all(&classes);
        std::fs::create_dir_all(&classes).unwrap();
        if Command::new("javac").arg("-version").output().is_err() {
            assert!(std::env::var("JVMCONTRACT_SKIP_MISSING_TOOLS").is_ok_and(|v| v == "1"), "javac not found");
            return None;
        }
        run(Command::new("javac").args(["-proc:none", "-d"]).arg(&classes).arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/arithmetic/Reference.java")));
        let cp = ClassPath::new().with_default_jdk();
        let (mut methods, mut lines) = (Vec::new(), String::new());
        for owner in OWNERS {
            let loaded = cp.load(owner).unwrap().expect("a class of the JDK image");
            for m in loaded.class.methods.iter().filter(|m| m.is_static() && m.is_public()
                && (!NOT_EXACT.contains(&m.name.as_str()) || runs_from_image(&cp, owner, &m.name, &m.descriptor))) {
                let types = MethodDescriptor::parse(&m.descriptor).unwrap();
                if types.params.is_empty() || matches!(types.ret, Type::Void | Type::Object(_) | Type::Array(_)) || types.params.iter().any(|p| operands(p).is_empty()) {
                    continue;
                }
                // Every tuple of one or two operands. With a third, each takes a part, which keeps the count in hand.
                let step = |i: usize| match (types.params.len(), i) { (3.., 2..) => 5, (3.., _) => 2, _ => 1 };
                let mut tuples = vec![Vec::new()];
                for (i, p) in types.params.iter().enumerate() {
                    let values: Vec<i64> = match p {
                        Type::Char | Type::Int if owner == "java/lang/Character" && types.params.len() == 1 => code_points().into_iter().filter(|&c| *p == Type::Int || (0..0x1_0000).contains(&c)).collect(),
                        _ => operands(p).into_iter().step_by(step(i)).collect(),
                    };
                    tuples = tuples.iter().flat_map(|t| values.iter().map(move |&v| t.iter().copied().chain([v]).collect())).collect();
                }
                for t in &tuples {
                    let words: Vec<String> = t.iter().map(i64::to_string).collect();
                    writeln!(lines, "{owner} {} {} {}", m.name, m.descriptor, words.join(" ")).unwrap();
                }
                let answers = tuples.into_iter().map(|t| (t, String::new())).collect();
                methods.push(Compared { owner, name: m.name.clone(), descriptor: m.descriptor.clone(), types, answers });
            }
        }
        let mut java = Command::new("java").arg("-cp").arg(&classes).arg("Reference").stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
        let mut input = java.stdin.take().unwrap();
        let writer = std::thread::spawn(move || input.write_all(lines.as_bytes()).unwrap());
        let done = java.wait_with_output().unwrap();
        writer.join().unwrap();
        assert!(done.status.success());
        let text = String::from_utf8(done.stdout).unwrap();
        let mut given = text.lines();
        for answer in methods.iter_mut().flat_map(|m| &mut m.answers) {
            answer.1 = given.next().expect("an answer a line").to_string();
        }
        assert_eq!(given.next(), None);
        Some(Jvm { classes, methods })
    })
    .as_ref()
}

/// The answer of the interpreter's own model in the words of `Reference.java`, or `None` where it has none. A model
/// that panics is reported like any other wrong answer.
fn modelled(machine: &mut Machine, m: &Compared, operands: &[i64]) -> Option<String> {
    let args = m.types.params.iter().zip(operands).map(|(t, &bits)| value(t, bits)).collect();
    let answer = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| natives::invoke_static_jdk(machine, m.owner, &m.name, &m.descriptor, args)));
    Some(match answer {
        Err(_) => "a panic".into(),
        Ok(Ok(Some(Value::Int(v)))) => v.to_string(),
        Ok(Ok(Some(Value::Long(v)))) => v.to_string(),
        Ok(Ok(Some(Value::Double(v)))) => if v.is_nan() { "NaN".into() } else { (v.to_bits() as i64).to_string() },
        Ok(Ok(Some(Value::Float(v)))) => if v.is_nan() { "NaN".into() } else { (v.to_bits() as i32).to_string() },
        Ok(Err(Fault::Throw(thrown))) => machine.class_of(thrown).replace('/', "."),
        Ok(Err(Fault::Unsupported(_))) => return None,
        Ok(other) => panic!("{}: {other:?}", m.call()),
    })
}

#[test]
fn the_interpreters_models_give_the_jvms_answers() {
    jvmcontract::tool_tier!();
    let Some(jvm) = jvm() else { return };
    let cp = ClassPath::new().with_default_jdk();
    let mut machine = Machine::new(&cp);
    let (mut seen, mut wrong) = (0, Vec::new());
    for m in jvm.methods.iter().filter(|m| m.exact()) {
        let given: Vec<_> = m.answers.iter().filter_map(|(o, jvm)| Some((o, jvm, modelled(&mut machine, m, o)?))).collect();
        seen += usize::from(!given.is_empty());
        let mut differ = given.iter().filter(|(_, jvm, answer)| *jvm != answer);
        if let Some((operands, jvm, answer)) = differ.next() {
            wrong.push(format!("  {} on {operands:?}: the interpreter gives {answer}, the JVM {jvm} ({} more)", m.call(), differ.count()));
        }
    }
    assert!(wrong.is_empty(), "{} of {seen} methods differ from the JVM:\n{}", wrong.len(), wrong.join("\n"));
    assert!(seen > 150, "only {seen} methods have a model");
}

fn literal(ty: &Type, bits: &str) -> String {
    match ty {
        Type::Boolean => (bits == "1").to_string(),
        Type::Byte => format!("(byte) {bits}"),
        Type::Short => format!("(short) {bits}"),
        Type::Char => format!("(char) {bits}"),
        Type::Long => format!("{bits}L"),
        Type::Float => format!("Float.intBitsToFloat({})", bits.parse::<i64>().unwrap() as i32),
        Type::Double => format!("Double.longBitsToDouble({bits}L)"),
        _ => bits.to_string(),
    }
}

/// Compiles a class whose method `N` holds one method of the JDK to the JVM's answers, and `all(int)` any of them.
fn compile_answers(jvm: &Jvm, methods: &[&Compared], folder: &str) -> PathBuf {
    let mut java = String::from("public final class Answers {\n");
    for (i, m) in methods.iter().enumerate() {
        writeln!(java, "    static boolean m{i}() {{").unwrap();
        // The own checker models a few classifications for ASCII alone, and names a gap past it.
        let ascii = m.owner == "java/lang/Character" && jdk_static_call(m.owner, &m.name, &m.descriptor) == JdkCall::Exact;
        // The sign copied from a NaN is the JVM's choice.
        let chosen = |o: &[i64]| m.name == "copySign" && matches!(value(&m.types.params[1], o[1]), Value::Double(x) if x.is_nan())
            || m.name == "copySign" && matches!(value(&m.types.params[1], o[1]), Value::Float(x) if x.is_nan());
        let usable: Vec<_> = m.answers.iter().filter(|(o, _)| (!ascii || (0..128).contains(&o[0])) && !chosen(o)).collect();
        for (operands, answer) in usable.iter().step_by(usable.len().div_ceil(14)) {
            let args: Vec<String> = m.types.params.iter().zip(operands).map(|(t, bits)| literal(t, &bits.to_string())).collect();
            let call = format!("{}.{}({})", m.owner.rsplit('/').next().unwrap(), m.name, args.join(", "));
            let wrong = match m.types.ret {
                Type::Float | Type::Double if answer == "NaN" => format!("!Double.isNaN({call})"),
                // By its bits, since a comparison takes the two zeros for one.
                Type::Float => format!("Float.floatToIntBits({call}) != {answer}"),
                Type::Double => format!("Double.doubleToLongBits({call}) != {answer}L"),
                _ => format!("{call} != {}", literal(&m.types.ret, answer)),
            };
            if answer.contains('.') {
                writeln!(java, "        try {{ {call}; return false; }} catch ({answer} e) {{ }}").unwrap();
            } else {
                writeln!(java, "        if ({wrong}) return false;").unwrap();
            }
        }
        java += "        return true;\n    }\n";
    }
    java += "    public static boolean all(int method) {\n        return switch (method) {\n";
    for i in 0..methods.len() {
        writeln!(java, "            case {i} -> m{i}();").unwrap();
    }
    java += "            default -> true;\n        };\n    }\n}\n";
    let out = jvm.classes.join(folder);
    std::fs::create_dir_all(&out).unwrap();
    std::fs::write(out.join("Answers.java"), java).unwrap();
    run(Command::new("javac").args(["-g", "-nowarn", "-proc:none", "-d"]).arg(&out).arg(out.join("Answers.java")));
    out
}

fn claim(classes: &Path, target: &str, work: &str, seconds: u64) -> property::Outcome {
    let mut o = property::Options::new(&[classes.to_path_buf()], target);
    o.engine = Engine::Native;
    o.jbmc = "/nonexistent/jbmc".into();
    // The remainder of two doubles is taken a bit of their exponents' distance at a time.
    o.unwind = 2100;
    o.timeout_seconds = seconds;
    o.assert = Some("result".into());
    o.work = Some(PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("arithmetic-work").join(work));
    property::run(&o).unwrap()
}

/// Both of the tool's own ways to run a call of the JDK, against the JVM's answers: the interpreter as it replays a
/// witness, by its models or the JDK's bytecode, and the own checker, by its circuits or the bytecode.
fn both_reproduce(folder: &str, least: usize, chosen: impl Fn(&ClassPath, &Compared) -> bool) {
    let Some(jvm) = jvm() else { return };
    let cp = ClassPath::new().with_default_jdk();
    let reproduced: Vec<&Compared> = jvm.methods.iter().filter(|m| chosen(&cp, m)).collect();
    let classes = compile_answers(jvm, &reproduced, folder);
    let mut cp = ClassPath::new().with_default_jdk();
    cp.add(&classes).unwrap();
    let mut machine = Machine::new(&cp);
    let wrong: Vec<String> = reproduced.iter().enumerate().filter_map(|(i, m)| match machine.call_static("Answers", &format!("m{i}"), "()Z", Vec::new()) {
        Ok(Some(Value::Int(1))) => None,
        other => Some(format!("  m{i} {}: {other:?}", m.call())),
    }).collect();
    assert!(wrong.is_empty(), "the interpreter differs from the JVM:\n{}", wrong.join("\n"));
    let o = claim(&classes, "Answers#all", folder, 60);
    assert_eq!(o.verdict, Verdict::Verified, "{}", o.output);
    assert!(reproduced.len() > least, "only {} methods were compared", reproduced.len());
}

#[test]
fn the_interpreter_and_the_checker_reproduce_the_jvms_integer_methods() {
    jvmcontract::tool_tier!();
    both_reproduce("integers", 150, |cp, m| m.over_integers()
        && (jdk_static_call(m.owner, &m.name, &m.descriptor) == JdkCall::Exact || runs_from_image(cp, m.owner, &m.name, &m.descriptor)));
}

/// Those with a floating-point number, but for the ones that show how a NaN is encoded. Where Java allows an error the two
/// still give the JVM's very bits if the method runs from the image, since the JVM runs the same bytecode.
#[test]
fn the_interpreter_and_the_checker_reproduce_the_jvms_methods_of_floating_point_numbers() {
    jvmcontract::tool_tier!();
    both_reproduce("floats", 80, |cp, m| !m.over_integers() && !m.name.contains("Raw") && (runs_from_image(cp, m.owner, &m.name, &m.descriptor)
        || m.exact() && jdk_static_call(m.owner, &m.name, &m.descriptor) == JdkCall::Exact));
}

/// The method an image's method only passes its arguments on to, as each integer method of `StrictMath` does.
fn forwarded(cp: &ClassPath, m: &Compared) -> Option<String> {
    let class = cp.load(m.owner).ok()??.class;
    let insns = class.method(&m.name, &m.descriptor)?.code.as_ref()?.instructions().ok()?;
    let [loads @ .., (_, Insn::InvokeStatic(target)), (_, Insn::Return(Some(_)))] = insns.as_slice() else { return None };
    let mut slot = 0;
    for ((_, load), t) in loads.iter().zip(&m.types.params) {
        let wide = *t == Type::Long;
        if *load != Insn::Load(if wide { Kind::Long } else { Kind::Int }, slot) { return None; }
        slot += 1 + u16::from(wide);
    }
    let target = class.pool.member(*target).ok()?;
    (loads.len() == m.types.params.len() && target.descriptor == m.descriptor).then(|| format!("{}.{}{}", target.owner, target.name, target.descriptor))
}

/// Each circuit of `src/bmc/integers.rs` is the JDK's own bytecode on every operand, exceptions included: proved, not
/// sampled, against a copy of the JDK's class that the checker runs instruction by instruction.
#[test]
fn each_circuit_is_the_jdks_bytecode_on_every_operand() {
    jvmcontract::tool_tier!();
    let Some(jvm) = jvm() else { return };
    let owners = ["Math", "StrictMath", "Integer", "Long", "Boolean"];
    let out = jvm.classes.join("copies");
    run(Command::new("java").arg("-cp").arg(&jvm.classes).arg("Reference").arg(&out).args(owners));
    let circuits: Vec<&Compared> = jvm.methods.iter().filter(|m| m.over_integers() && owners.contains(&m.owner.trim_start_matches("java/lang/"))
        && jdk_static_call(m.owner, &m.name, &m.descriptor) == JdkCall::Exact).collect();
    // One that only calls another of them is settled by that one's proof.
    let cp = ClassPath::new().with_default_jdk();
    let calls: Vec<String> = circuits.iter().map(|m| m.call()).collect();
    let rows: Vec<&Compared> = circuits.iter().filter(|m| !forwarded(&cp, m).is_some_and(|f| calls.contains(&f))).copied().collect();
    let mut java = String::from("public final class Same {\n");
    for (i, m) in rows.iter().enumerate() {
        let class = m.owner.rsplit('/').next().unwrap();
        let name = |t: &Type| match t { Type::Boolean => "boolean", Type::Long => "long", _ => "int" };
        let params: Vec<String> = m.types.params.iter().enumerate().map(|(k, t)| format!("{} x{k}", name(t))).collect();
        let args: Vec<String> = (0..params.len()).map(|k| format!("x{k}")).collect();
        let (params, args, ret) = (params.join(", "), args.join(", "), name(&m.types.ret));
        writeln!(java, "    static boolean m{i}({params}) {{
        {ret} expected;
        try {{
            expected = image.{class}.{}({args});
        }} catch (ArithmeticException e) {{
            try {{ {class}.{}({args}); return false; }} catch (ArithmeticException same) {{ return true; }}
        }}
        return expected == {class}.{}({args});
    }}", m.name, m.name, m.name).unwrap();
    }
    java += "}\n";
    std::fs::write(out.join("Same.java"), java).unwrap();
    run(Command::new("javac").args(["-g", "-proc:none", "-cp"]).arg(&out).arg("-d").arg(&out).arg(out.join("Same.java")));
    let next = std::sync::atomic::AtomicUsize::new(0);
    std::thread::scope(|threads| for _ in 0..3 {
        threads.spawn(|| while let Some((i, m)) = Some(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed)).and_then(|i| Some((i, rows.get(i)?))) {
            let o = claim(&out, &format!("Same#m{i}"), &format!("same-{i}"), 60);
            assert_eq!(o.verdict, Verdict::Verified, "{}: {}", m.call(), o.output);
        });
    });
    assert!(calls.len() > 50 && rows.len() > 25, "only {} circuits, {} of them compared", calls.len(), rows.len());
}

/// `Arrays.equals` and `Arrays.hashCode` of a primitive type's arrays are the loops their Javadoc describes: proved by the
/// own checker for any two arrays of up to two elements, null and shared ones among them, and tried on a few values where
/// the types differ by a JVM and by the interpreter.
#[test]
fn equal_arrays_and_their_hashes_are_the_loops_the_javadoc_describes() {
    jvmcontract::tool_tier!();
    let Some(jvm) = jvm() else { return };
    let types = [("boolean", "Boolean", "", "true, false"), ("byte", "Byte", "", "0, -1, 127, -128"), ("char", "Character", "", "'\\0', 'a', '\\uffff'"),
        ("short", "Short", "", "0, -1, 32767, -32768"), ("int", "Integer", "", "0, -1, 1 << 30, Integer.MIN_VALUE"), ("long", "Long", "", "0, -1, 1L << 40, Long.MIN_VALUE"),
        ("float", "Float", "Float.floatToIntBits", "0f, -0f, Float.NaN, Float.intBitsToFloat(0xffc00001), 1e-40f"),
        ("double", "Double", "Double.doubleToLongBits", "0d, -0d, Double.NaN, Double.longBitsToDouble(0xfff8000000000001L), 1e-310")];
    let mut java = String::from("import java.util.Arrays;\n\npublic final class Cells {\n");
    for (t, class, bits, few) in types {
        writeln!(java, "    static boolean equal({t}[] a, {t}[] b) {{
        boolean want = a == b;
        if (a != null && b != null && a.length == b.length) {{
            want = true;
            for (int i = 0; i < a.length; i++) want &= {bits}(a[i]) == {bits}(b[i]);
        }}
        return Arrays.equals(a, b) == want;
    }}
    static boolean hashed({t}[] a) {{
        int want = a == null ? 0 : 1;
        if (a != null) for ({t} x : a) want = 31 * want + {class}.hashCode(x);
        return Arrays.hashCode(a) == want;
    }}
    static boolean {t}s() {{
        {t}[] few = {{{few}}};
        for ({t} x : few) for ({t} y : few) if (!equal(new {t}[] {{x, y}}, new {t}[] {{y, y}}) || !hashed(new {t}[] {{x, y}})) return false;
        return equal(few, few.clone()) && equal(few, new {t}[few.length]) && equal(few, new {t}[1]) && equal(few, null) && equal(({t}[]) null, null)
            && Arrays.equals(few, few.clone()) && !Arrays.equals(few, new {t}[few.length]) && hashed(few) && hashed(new {t}[0]) && hashed(({t}[]) null);
    }}").unwrap();
    }
    // An array of these is no parameter the checker gives values to, so its cells are.
    for (t, cell, of) in [("float", "int", "Float.intBitsToFloat"), ("double", "long", "Double.longBitsToDouble")] {
        writeln!(java, "    static boolean {t}Cells({cell} p, {cell} q, {cell} r, {cell} s) {{
        {t}[] a = {{{of}(p), {of}(q)}};
        return equal(a, new {t}[] {{{of}(r), {of}(s)}}) && hashed(a);
    }}").unwrap();
    }
    let all: Vec<String> = types.iter().map(|(t, ..)| format!("{t}s()")).collect();
    writeln!(java, "    public static void main(String[] args) {{\n        System.out.print({});\n    }}\n}}", all.join(" && ")).unwrap();
    let out = jvm.classes.join("cells");
    std::fs::create_dir_all(&out).unwrap();
    std::fs::write(out.join("Cells.java"), java).unwrap();
    run(Command::new("javac").args(["-g", "-parameters", "-proc:none", "-d"]).arg(&out).arg(out.join("Cells.java")));
    assert_eq!(run(Command::new("java").arg("-cp").arg(&out).arg("Cells")), "true");
    let mut cp = ClassPath::new().with_default_jdk();
    cp.add(&out).unwrap();
    let mut machine = Machine::new(&cp);
    for (t, ..) in types {
        assert_eq!(machine.call_static("Cells", &format!("{t}s"), "()Z", Vec::new()).ok(), Some(Some(Value::Int(1))), "the interpreter on {t}s");
    }
    let claims: Vec<String> = types.iter().flat_map(|(t, _, bits, _)| match *bits {
        "" => vec![format!("equal({t}[],{t}[])"), format!("hashed({t}[])"), format!("{t}s()")],
        _ => vec![format!("{t}Cells"), format!("{t}s()")],
    }).collect();
    let next = std::sync::atomic::AtomicUsize::new(0);
    std::thread::scope(|threads| for _ in 0..3 {
        threads.spawn(|| while let Some(method) = claims.get(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed)) {
            let mut o = property::Options::new(std::slice::from_ref(&out), &format!("Cells#{method}"));
            (o.engine, o.timeout_seconds, o.max_array_length) = (Engine::Native, 30, 2);
            o.assert = Some("result".into());
            if method.contains("[]") { o.nullable = vec!["a".into()]; }
            if method.starts_with("equal") {
                o.nullable.push("b".into());
                o.may_alias = vec![("a".into(), "b".into())];
            }
            let answer = property::run(&o).unwrap();
            assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output);
        });
    });
}

/// Java leaves it to the JVM whether `Math.copySign` takes the sign of a NaN or a plus, so that no claim is decided by it. What
/// holds for both signs is proved, and what a NaN becomes is a NaN.
#[test]
fn a_sign_copied_from_a_nan_is_the_jvms_choice() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Signs") else { return };
    for (method, verdict) in [("minus", Verdict::Unverifiable), ("plus", Verdict::Unverifiable), ("one", Verdict::Verified), ("strict", Verdict::Verified), ("kept", Verdict::Verified)] {
        let answer = asked(&classes, "Signs", method, "true");
        assert_eq!(answer.verdict, verdict, "{method}: {}", answer.output);
    }
}

/// A boxed number, character or boolean is compared, hashed and converted as the value in it: proved by the own checker, and
/// tried on the operands of this file by a JVM and by the interpreter. The proof is for every two values where a value has
/// one box or none is kept. Each cached box of the others is a path of its own, so that few of them are taken there.
#[test]
fn boxes_are_compared_and_converted_as_the_values_in_them() {
    jvmcontract::tool_tier!();
    let Some(jvm) = jvm() else { return };
    let types = [(Type::Byte, "Byte"), (Type::Short, "Short"), (Type::Int, "Integer"), (Type::Long, "Long"), (Type::Float, "Float"), (Type::Double, "Double"),
        (Type::Char, "Character"), (Type::Boolean, "Boolean")];
    let mut java = String::from("public final class Boxes {
    static boolean same(double x, double y) { return Double.doubleToLongBits(x) == Double.doubleToLongBits(y); }\n");
    for (ty, class) in &types {
        let t = ty.java_name();
        let few: Vec<String> = operands(ty).iter().map(|v| literal(ty, &v.to_string())).collect();
        writeln!(java, "    static boolean {t}s({t} x, {t} y) {{
        {class} a = x, b = y;
        Comparable<{class}> c = a;
        int order = {class}.compare(x, y);
        return a.equals(b) == (order == 0) && a.compareTo(b) == order && c.compareTo(b) == order && a.hashCode() == {class}.hashCode(x) && !a.equals(null) && !a.equals(\"\");
    }}
    static boolean {t}Few() {{
        for ({t} x : new {t}[] {{{few}}}) for ({t} y : new {t}[] {{{few}}}) if (!{t}s(x, y){}) return false;
        return true;
    }}", if matches!(ty, Type::Char | Type::Boolean) { "" } else { " || !of(x)" }, few = few.join(", ")).unwrap();
        if !matches!(ty, Type::Char | Type::Boolean) {
            writeln!(java, "    static boolean of({t} x) {{
        {class} a = x;
        return a.byteValue() == (byte) x && a.shortValue() == (short) x && a.intValue() == (int) x && a.longValue() == (long) x && same(a.floatValue(), (float) x) && same(a.doubleValue(), (double) x);
    }}").unwrap();
        }
    }
    let all: Vec<String> = types.iter().map(|(t, _)| format!("{}Few()", t.java_name())).collect();
    writeln!(java, "    public static void main(String[] args) {{\n        System.out.print({});\n    }}\n}}", all.join(" && ")).unwrap();
    let out = jvm.classes.join("boxes");
    std::fs::create_dir_all(&out).unwrap();
    std::fs::write(out.join("Boxes.java"), java).unwrap();
    run(Command::new("javac").args(["-g", "-parameters", "-proc:none", "-d"]).arg(&out).arg(out.join("Boxes.java")));
    assert_eq!(run(Command::new("java").arg("-cp").arg(&out).arg("Boxes")), "true");
    let mut cp = ClassPath::new().with_default_jdk();
    cp.add(&out).unwrap();
    let mut machine = Machine::new(&cp);
    for (t, _) in &types {
        assert_eq!(machine.call_static("Boxes", &format!("{}Few", t.java_name()), "()Z", Vec::new()).ok(), Some(Some(Value::Int(1))), "the interpreter on {}", t.java_name());
    }
    std::thread::scope(|threads| for (ty, _) in &types {
        let out = &out;
        threads.spawn(move || {
            let t = ty.java_name();
            let mut methods = vec![format!("{t}s({t},{t})")];
            if !matches!(ty, Type::Char | Type::Boolean) { methods.push(format!("of({t})")); }
            for method in methods {
                let answer = asked(out, "Boxes", &method, "true");
                assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output);
            }
        });
    });
}

/// A fixture of this file's folder, compiled.
fn fixture(name: &str) -> Option<PathBuf> {
    fixture_in(&format!("arithmetic-{name}"), name)
}

/// The same in a folder of its own, for a second test of one fixture.
fn fixture_in(folder: &str, name: &str) -> Option<PathBuf> {
    let classes = temurin_21::tmp().join(folder);
    let _ = std::fs::remove_dir_all(&classes);
    std::fs::create_dir_all(&classes).unwrap();
    if Command::new("javac").arg("-version").output().is_err() {
        assert!(std::env::var("JVMCONTRACT_SKIP_MISSING_TOOLS").is_ok_and(|v| v == "1"), "javac not found");
        return None;
    }
    let source = Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("tests/fixtures/arithmetic/{name}.java"));
    run(Command::new("javac").args(["-proc:none", "-parameters", "-g", "-d"]).arg(&classes).arg(source));
    Some(classes)
}

/// What the own checker says of `result` where `guard` holds, for a method of one int or two.
fn asked(classes: &PathBuf, class: &str, method: &str, guard: &str) -> property::Outcome {
    let mut options = property::Options::new(std::slice::from_ref(classes), &format!("{class}#{method}"));
    (options.engine, options.timeout_seconds) = (Engine::Native, 20);
    (options.assume, options.assert) = (Some(guard.into()), Some("result".into()));
    property::run(&options).unwrap()
}

/// `valueOf` keeps one box for each small number and makes a new one for any other, which only `==` can tell, or an `equals`
/// that compares references. The box of any number is one object to the checker, which splits no path for the 256 kept ones.
#[test]
fn a_small_number_has_one_box_and_a_large_one_a_new_box_every_time() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Boxed") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Boxed"));
    for method in ["longs", "shorts", "bytes", "chars", "before", "paths", "held", "heldAlone", "either", "mixed", "keys", "referred"] {
        let answer = asked(&classes, "Boxed", method, "true");
        assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output);
    }
    // A JVM may be told to keep more boxes of ints, and one that is told nothing keeps those up to 127.
    assert_eq!(asked(&classes, "Boxed", "ints", "x != y || x <= 127").verdict, Verdict::Verified);
    let open = asked(&classes, "Boxed", "ints", "true");
    assert!(open.verdict == Verdict::Unverifiable && open.problem.as_ref().unwrap().contains("Integer cache"), "{open:?}");
    for (method, at) in [("longsTo128", 128), ("shortsFrom129", -129), ("charsTo128", 128), ("intsTo128", 128), ("referredTwice", 128)] {
        assert_eq!(refuted_at(&asked(&classes, "Boxed", method, "true")), at, "{method}");
    }
    let open = asked(&classes, "Boxed", "referredToAMap", "true");
    assert!(open.verdict == Verdict::Unverifiable && open.problem.as_ref().unwrap().contains("boxes a number for a method of the JDK"), "{open:?}");
}

/// The first number of a counterexample that a run of the original bytecode confirmed.
fn refuted_at(answer: &property::Outcome) -> i64 {
    assert_eq!(answer.verdict, Verdict::Violation, "{}", answer.output);
    assert!(answer.replay.as_ref().unwrap().reproduced);
    let value = answer.counterexample.as_ref().unwrap().inputs[0].value.as_ref().unwrap();
    // A long is a text there.
    value.as_i64().or_else(|| value.as_str()?.parse().ok()).unwrap()
}

/// Claims a solver searches for by the hour and a sum or a table's own entries settle, over every int in their guard,
/// each beside the input at which the same claim is false.
#[test]
fn digits_read_back_from_a_table_are_the_number_where_the_table_says_so() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Digits") else { return };
    for (method, guard, wrong) in [
        ("printed", "n >= 0 && n < 100000000", None),
        // The pair that is misprinted, at whichever place the search meets it.
        ("misprinted", "n >= 0 && n < 100000000", Some(&(|n: i64| (0..4).any(|i| n / 100i64.pow(i) % 100 == 73)) as &dyn Fn(i64) -> bool)),
        ("ones", "n >= 0 && n < 10", None),
        ("ones", "n >= 0 && n < 100", Some(&|n| n >= 10)),
        ("putBack", "n >= -1147483648", None),
        ("putBack", "true", Some(&|n| n < -1_147_483_648)),
        ("halves", "n >= 0", None),
        ("halves", "true", Some(&|n| n < 0)),
    ] {
        let answer = asked(&classes, "Digits", method, guard);
        match wrong {
            None => assert_eq!(answer.verdict, Verdict::Verified, "{method} where {guard}: {}", answer.output),
            Some(wrong) => {
                let n = refuted_at(&answer);
                assert!(wrong(n), "{method} where {guard} fails at {n}");
            }
        }
    }
}

/// The JDK's dates and times run from the image, against arithmetic of the fixture's own that a JVM
/// confirms first. The day after a leap day and the 31st are found.
#[test]
fn dates_and_times_run_as_the_jdk_computes_them() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Dates") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Dates"));
    for (method, guard) in [
        ("fields", "day >= 11382 && day <= 12477"),
        ("weeks", "day >= -30 && day <= 30"),
        ("secondOfDay", "s >= 0 && s < 86400"),
        ("midnight", "minutes >= 0 && minutes < 1440"),
        ("leap", "year >= -9999 && year <= 9999"),
    ] {
        let answer = asked(&classes, "Dates", method, guard);
        assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output);
    }
    assert_eq!(refuted_at(&asked(&classes, "Dates", "fields", "day >= 11382 && day <= 12478")), 12478);
    let first = refuted_at(&asked(&classes, "Dates", "noThirtyFirst", "day >= 11382 && day <= 11440"));
    assert!([11412, 11473].contains(&first), "31 March is day 11412: {first}");
    // The clock is no bytecode's to say. The gap is the call as it is written.
    let today = asked(&classes, "Dates", "today", "true");
    assert!(today.verdict == Verdict::Unverifiable && today.problem.as_ref().unwrap().contains("java.time.LocalDate.now()"), "{today:?}");

    // An offset is made without `ZoneId`'s initializer, which builds a map the checker does not run. A use of `ZoneId` itself runs it.
    let names = asked(&classes, "Dates", "shortNames", "true");
    assert!(names.verdict == Verdict::Unverifiable && names.problem.as_ref().unwrap().contains("java.time.ZoneId.<clinit>"), "{names:?}");
}

/// The JDK keeps one offset for each quarter of an hour. The offset that is not one object is found. Asked of JDK 21.0.13,
/// because a later one keeps them in an array of atomic references, which the checker does not run.
#[test]
fn zone_offsets_run_as_the_jdk_keeps_them() {
    jvmcontract::tool_tier!();
    if !temurin_21::here("zone_offsets_run_as_the_jdk_keeps_them") {
        return;
    }
    let classes = fixture_in("arithmetic-Dates-offsets", "Dates").expect("the image has a javac");
    run(Command::new("java").arg("-cp").arg(&classes).arg("Dates"));
    let within = "a >= -64800 && a <= 64800";
    for (method, guard) in [("constantText", "true"), ("oneObject", &*format!("{within} && b >= -64800 && b <= 64800")), ("outOfRange", "true")] {
        let answer = asked(&classes, "Dates", method, guard);
        assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output);
    }
    let two = refuted_at(&asked(&classes, "Dates", "equalIsOne", within));
    assert_ne!(two % 900, 0, "a quarter of an hour is one object");
    let text = asked(&classes, "Dates", "text", within);
    assert!(text.verdict == Verdict::Unverifiable && text.problem.as_ref().unwrap().contains("the text of a zone offset"), "{text:?}");
}

/// The accessors of a heap `ByteBuffer` and of its views run from the image, beside the same bytes put together by
/// hand: every width, both orders, any place, a slice and the refusals at the end. What the machine's own order is
/// stays open, and so does nothing else about its memory.
#[test]
fn words_of_a_buffer_are_its_bytes_in_the_order_asked_for() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Buffers") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Buffers"));
    for method in ["read", "write", "views", "slice", "anywhere", "refused", "floats", "nativeOrder"] {
        let answer = asked(&classes, "Buffers", method, "true");
        assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output);
    }
    for method in ["littleByDefault", "viewFollowsTheOrder"] {
        let x = refuted_at(&asked(&classes, "Buffers", method, "true")) as i32;
        assert_ne!(x, x.swap_bytes(), "{method}: an int that reads the same either way");
    }
    let machine = asked(&classes, "Buffers", "nativeIsLittle", "true");
    assert!(machine.verdict == Verdict::Unverifiable && machine.problem.as_ref().unwrap().contains("independent JVM observation"), "{machine:?}");
}

/// Products beside another way to say the same, over every int or long: the long product, the check by division, the
/// largest square that fits and a power by squaring. The two that are false by one value are refuted at it.
#[test]
fn a_product_overflows_where_the_long_product_and_the_division_say_so() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Products") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Products"));
    for method in ["asLong", "divided", "quotient", "square", "powers"] {
        let answer = asked(&classes, "Products", method, "true");
        assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output);
    }
    assert_eq!(refuted_at(&asked(&classes, "Products", "dividedAlone", "true")), -1);
    assert_eq!(refuted_at(&asked(&classes, "Products", "squareOneMore", "true")).abs(), 3037000500);
}

/// Numbers put together from parts and taken apart again by constants. Each claim holds up to the last value that fits
/// its width, which no search over a divider's bits settles, and fails at the next one or below zero.
#[test]
fn a_number_put_together_from_parts_divides_into_them() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Quotients") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Quotients"));
    let millis = "ms >= 0 && ms < 1000";
    let time = "h >= 0 && h < 24 && m >= 0 && m < 60 && s >= 0 && s < 60";
    for (method, guard, wrong) in [
        ("seconds", format!("s >= 0 && s <= 9223372036854774L && {millis}"), None),
        ("seconds", format!("s == 9223372036854775L && {millis}"), Some(9223372036854775)),
        ("seconds", format!("s >= -1 && s <= 1000 && {millis}"), Some(-1)),
        ("secondsDown", format!("s >= -9223372036854775L && s <= 9223372036854774L && {millis}"), None),
        ("clock", format!("d >= 0 && d <= 106751991167299L && {time}"), None),
        ("clock", format!("d == 106751991167300L && {time}"), Some(106751991167300)),
        ("cycles", "c >= 0 && c <= 5000000 && y >= 0 && y < 400".into(), None),
        ("cycles", "c >= -1 && c <= 5000000 && y >= 0 && y < 400".into(), Some(-1)),
        ("steps", "true".into(), None),
        ("neverThree", "true".into(), Some(0)),
    ] {
        let answer = asked(&classes, "Quotients", method, &guard);
        match wrong {
            None => assert_eq!(answer.verdict, Verdict::Verified, "{method} where {guard}: {}", answer.output),
            Some(at) => assert_eq!(refuted_at(&answer), at, "{method} where {guard}"),
        }
    }
}

/// Claims for which a rule works with numbers that are larger than a long or than 128 bits: an offset in the units of a clock, which
/// is that large for the years of an ordinary calendar too, and the sum of four products. A rule that loses an input there proves a
/// claim that is wrong at it, and so the two that are wrong for some inputs have to be refuted at one of these.
// guards: esc-90c28bb1089a4eed8fe03fda99c91c80 esc-6efc07226d954776a818d923a46a6810
#[test]
fn a_claim_about_many_longs_is_refuted_where_it_is_wrong() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Whole") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Whole"));
    for method in ["upToTwelve", "oddAlone"] {
        let answer = asked(&classes, "Whole", method, "true");
        assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output);
    }
    for guard in ["true", "millis >= -62167219200000L && millis <= 253402300799999L"] {
        let millis = refuted_at(&asked(&classes, "Whole", "twelveIsLater", guard));
        assert!(millis < 0 && millis.rem_euclid(86_400_000) >= 84_000_000, "{millis} is in another part of its day");
    }
    refuted_at(&asked(&classes, "Whole", "oneInFour", "true"));
}

/// A claim about few inputs is decided by trying them, whatever its circuits compute: powers modulo a prime by two ways
/// to multiply, over 1,024 pairs, with the one pair that is an exception. What the JVM is free to choose, as which boxes
/// are one object, is still open beside the inputs. The last claim is about every two longs. Where the inputs are too many,
/// one of some that are drawn shows that a claim is wrong.
#[test]
fn few_inputs_are_tried_and_not_searched() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Few") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Few"));
    let pairs = "a >= 0 && a < 64 && n >= 0 && n < 16";
    for (method, guard, inputs) in [
        ("powers", pairs, 1024),
        ("narrow", "true", 512),
        ("boxes", "a >= -1000 && a <= 1000", 2001),
        ("oneBox", "a >= -128 && a <= 127", 256),
        ("relations", "true", 0),
    ] {
        let answer = asked(&classes, "Few", method, guard);
        assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output);
        assert_eq!(answer.search.unwrap().native.unwrap().inputs_tried, inputs, "{method}");
    }
    assert_eq!(refuted_at(&asked(&classes, "Few", "allButOne", pairs)), 37);
    let seven = asked(&classes, "Few", "noSeven", "true");
    refuted_at(&seven);
    assert!(seven.search.unwrap().native.unwrap().calls_drawn > 0);
    assert_eq!(refuted_at(&asked(&classes, "Few", "oneBox", "a >= 0 && a <= 200")), 128);
}

/// Calendars repeat, so a day is written as cycles and a day of one, and what is left of a claim is tried at each day of the
/// cycle. The claims hold for every day up to the last one that fits, and fail at the next. A formula that is wrong on one day
/// of a cycle, or on one day of all, is refuted there. With two inputs, or some hours beside a day, it is the same.
#[test]
fn a_calendar_is_right_on_every_day_it_can_count() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Cycles") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Cycles"));
    let days = "day >= -4611686018427387904L && day <= 2305843009213693951L";
    let dates = "day >= -365243219162L && day <= 365241780471L";
    for (method, guard, cycles, wrong) in [
        ("inItsYear", days, vec![1461], None),
        ("roundedLess", days, vec![1461], Some(&(|day: i64| day.rem_euclid(1461) == 1095) as &dyn Fn(i64) -> bool)),
        ("roundedLessOn", "day >= 0 && day <= 2305843009213693951L && inCycle >= 0 && inCycle < 1095 && day % 1461 == inCycle", vec![1461], None),
        ("roundedLessOn", "day >= 0 && day <= 2305843009213693951L && inCycle >= 0 && inCycle < 1096 && day % 1461 == inCycle", vec![1461], Some(&|day| day % 1461 == 1095)),
        ("allButOne", days, vec![1461], Some(&|day| day == 123_456_789_012_345)),
        ("allButZero", days, vec![1461], Some(&|day| day == 0)),
        ("yearFitsAnInt", "day >= -784368402432L && day <= 784368402431L", vec![1461], None),
        ("yearFitsAnInt", "day >= -784368402432L && day <= 784368402432L", vec![1461], Some(&|day| day == 784_368_402_432)),
        ("hoursOn", "day >= -100000000000000000L && day <= 90000000000000000L && hours >= -48 && hours <= 48", vec![1461], None),
        ("between", "a >= -1000000000000000000L && a <= 1000000000000000000L && b >= -1000000000000000000L && b <= 1000000000000000000L", vec![1461, 1461], None),
        ("boxed", days, vec![1461], Some(&|day| day.rem_euclid(1461) == 99)),
        ("boxedAgain", days, vec![1461], None),
        ("undivided", "day >= 1000000 && day <= 100000000000L", vec![146_097], None),
        ("undividedIsOne", "day >= 1000000 && day <= 100000000000L", vec![146_097], Some(&|day| day % 146_097 == 70_001)),
        ("dateAndBack", dates, vec![146_097], None),
        ("dayAfter", dates, vec![146_097], Some(&|day| day == 365_241_780_471)),
    ] {
        let answer = asked(&classes, "Cycles", method, guard);
        match wrong {
            None => assert_eq!(answer.verdict, Verdict::Verified, "{method} where {guard}: {}", answer.output),
            Some(wrong) => assert!(wrong(refuted_at(&answer)), "{method} where {guard}: {}", refuted_at(&answer)),
        }
        assert_eq!(answer.search.unwrap().native.unwrap().cycles, cycles, "{method} where {guard}");
    }
}

/// How long a year is depends on what it leaves by 400. Where the solver has no answer soon, the year is written as cycles of so
/// many, the least that everything it is divided by goes into, and each year of the cycle is tried. Numbers next to each other are
/// divided once, which is enough for a divisor that is too large for a cycle, and for one formula for the years before zero and
/// another for the rest: that divides by -4, -100 and -400, with the quotients of 4, 100 and 400. A span of any two years needs
/// both, and each side of zero on a path of its own.
#[test]
fn a_year_is_as_long_as_its_remainders_say() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Years") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Years"));
    for (method, guard, cycles, wrong) in [
        ("length", "true", vec![400], None),
        ("lengthAfter", "year >= 1", vec![400], None),
        ("lengthAfter", "year >= 0", vec![400], Some(0)),
        ("twoFormulas", "true", vec![], None),
        ("fourYearsLate", "true", vec![], Some(-4)),
        ("between", "true", vec![400], None),
        ("betweenLate", "years == 7", vec![400], Some(-11)),
        ("dayOfCycle", "day >= -365243219162L && day <= 365241780471L", vec![146_097], None),
        ("roundedUp", "nanos >= 0 && nanos <= 9223372035854775808L", vec![], None),
        ("lengthOfInts", "year > -2147483648", vec![400], None),
        ("lengthOfFour", "year < 2147483647", vec![4], None),
    ] {
        let answer = asked(&classes, "Years", method, guard);
        match wrong {
            None => assert_eq!(answer.verdict, Verdict::Verified, "{method} where {guard}: {}", answer.output),
            Some(year) => assert_eq!(refuted_at(&answer), year, "{method} where {guard}"),
        }
        assert_eq!(answer.search.unwrap().native.unwrap().cycles, cycles, "{method} where {guard}");
    }
}

/// Every int over a few denominators comes to lowest terms by remainders as it does by the definition, whatever the sign and
/// what it is multiplied by. A number and its size are one division, except for the least int, and a divisor of a few values
/// is as many divisions. No path is split for which box a hash reads its number from.
#[test]
fn a_fraction_is_brought_to_lowest_terms_whatever_its_numerator_is() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Fractions") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Fractions"));
    for (method, wrong) in [
        ("reduced", None),
        ("sizeDivided", None),
        ("withKnown", None),
        ("endsWith", None),
        ("ofAnyHasTheSize", None),
        ("ofAnyIsAboveZero", Some(&(|n: i64| n < 0) as &dyn Fn(i64) -> bool)),
        ("byFew", None),
        ("leftDivided", None),
        ("hashed", None),
        ("sameLeft", Some(&|n| n % 7 < 0)),
        ("thirdOfSize", Some(&|n| n == -2_147_483_648)),
        ("firstOfTwo", Some(&|n| n < 2_147_483_647)),
    ] {
        let answer = asked(&classes, "Fractions", method, "true");
        match wrong {
            None => assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output),
            Some(wrong) => assert!(wrong(refuted_at(&answer)), "{method}: {}", refuted_at(&answer)),
        }
        let search = answer.search.unwrap().native.unwrap();
        assert!(search.cycles.is_empty() && (method != "hashed" || search.paths == 1), "{method}: {search:?}");
        let at_once = ["reduced", "withKnown", "endsWith"].contains(&method);
        assert_eq!(search.common_divisors > 0, at_once, "{method}: a loop with a negative number is unwound");
    }
}

/// What a number leaves by several others is decided by what each two of these have in common, before a circuit of a division is
/// built. Where the remainders agree there is such a number, and it is found. A divisor of a few values is each of them.
#[test]
fn remainders_by_several_numbers_are_decided_by_their_common_divisors() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Remainders") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Remainders"));
    let claims: [(&str, Option<fn(i64) -> bool>); 6] = [
        ("impossible", None),
        ("possible", Some(|n| n % 17017 == 13093)),
        ("byFifteen", None),
        ("byTwelve", Some(|n| n % 4 == 0 && n % 3 != 0)),
        ("divides", None),
        ("quotient", Some(|n| [1, 2, 3, 4, 6, 12].contains(&(n / 1_000_001)))),
    ];
    for (method, wrong) in claims {
        let answer = asked(&classes, "Remainders", method, "true");
        match wrong {
            None => assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output),
            Some(wrong) => assert!(wrong(refuted_at(&answer)), "{method}: {}", refuted_at(&answer)),
        }
        let search = answer.search.unwrap().native.unwrap();
        // Proved without the circuit of a division, and refuted by a number that the solver had not chosen.
        assert!(wrong.is_some() || search.divisions_built == 0, "{method}: {} built", search.divisions_built);
        assert!(method != "possible" || search.calls_mended > 0);
    }
}

/// A claim with its guard, and where it is wrong. Then whether a loop was done at once that finds a common divisor, and one that
/// takes the twos out of a number.
type AtOnce<'a> = (&'a str, &'a str, Option<fn(i64) -> bool>, [bool; 2]);

/// Loops that find a common divisor by subtracting and halving are told by what a round does, in each of the forms that libraries
/// have, and done at once where one of the numbers has a few values. The claims hold for every int or long beside it, and
/// fail where a false one does. A loop with another step is followed round by round.
#[test]
fn a_common_divisor_is_found_by_halves_at_once() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Halves") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Halves"));
    let claims: [AtOnce; 23] = [
        ("kept", "true", None, [true, true]),
        ("keptSecond", "true", None, [true, true]),
        ("ofLongs", "true", None, [true, false]),
        ("ofBranches", "true", None, [true, true]),
        ("ofSwapped", "true", None, [true, true]),
        ("ofThree", "true", None, [true, true]),
        ("twos", "true", None, [false, true]),
        ("lowest", "true", None, [true, true]),
        ("neverFour", "true", Some(|n| n > 0 && n % 4 == 0 && n % 3 != 0), [true, false]),
        ("allButOne", "true", Some(|n| n == 1_234_567_890), [true, true]),
        ("halvedTwice", "n >= 0 && n <= 12", None, [false, false]),
        ("both", "a >= 1 && a <= 9 && b >= 1 && b <= 9", None, [true, true]),
        ("inside", "true", None, [false, true]),
        ("summed", "n >= 1 && n <= 4000", None, [false, false]),
        ("threeTwos", "true", Some(|n| n % 16 == 0), [false, false]),
        ("withoutSign", "true", None, [true, true]),
        ("ofSigns", "true", None, [true, false]),
        ("ofHalf", "true", None, [true, true]),
        ("ofEven", "n >= 1 && n <= 200 && m >= 0 && m <= 1", None, [true, true]),
        ("rareStep", "n > 200 && n < 240", Some(|n| n == 217), [false, true]),
        ("endless", "n > 200 && n < 240", None, [false, true]),
        ("endlessAtZero", "true", None, [false, false]),
        ("rareDivisor", "true", Some(|n| [77, 91, 143].iter().any(|d| n % d == 0)), [true, true]),
    ];
    std::thread::scope(|scope| {
        for (method, guard, wrong, at_once) in claims {
            let classes = &classes;
            scope.spawn(move || {
                let answer = asked(classes, "Halves", method, guard);
                match wrong {
                    None => assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output),
                    Some(wrong) => assert!(wrong(refuted_at(&answer)), "{method}: {}", refuted_at(&answer)),
                }
                let search = answer.search.unwrap().native.unwrap();
                assert_eq!([search.common_divisors > 0, search.odd_parts > 0], at_once, "{method} where {guard}");
                // Where the JVM never ends, the answer names the loop, which says nothing of whether it does.
                assert_eq!(!search.loops.is_empty(), method.starts_with("endless"), "{method}: {:?}", search.loops);
            });
        }
    });
}

/// A loop goes round as often as a small input says. With all of its values together the checker needs an invariant, which
/// says too little. So it takes them one after the other, and then the inputs that none of them has. There are some of these
/// where the guard leaves the small input more values on another path, and they are taken in parts again.
#[test]
fn a_few_choices_of_an_input_are_taken_one_by_one() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Choices") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Choices"));
    for (method, guard, parts, wrong) in [
        ("all", "choice >= 0 && choice <= 3", 5, None),
        ("butTwo", "choice >= 0 && choice <= 3", 3, Some(2)),
        ("butThree", "choice >= 0 && (choice <= 1 && !more || choice <= 3 && more)", 9, Some(3)),
        ("remainder", "choice >= 2 && choice <= 3", 0, Some(3)),
    ] {
        let answer = asked(&classes, "Choices", method, guard);
        let verdict = if wrong.is_some() { Verdict::Violation } else { Verdict::Verified };
        assert_eq!(answer.verdict, verdict, "{method}: {}", answer.output);
        if let Some(wrong) = wrong {
            refuted_at(&answer);
            assert_eq!(answer.counterexample.as_ref().unwrap().inputs[1].value, Some(wrong.into()), "{method}");
        }
        // Since the merge with proof-03's attempts the first one stays within the bound. Where it finds the input by itself, nothing
        // is taken in parts. No attempt is recorded then ([`jvmcontract::attempts`]).
        let within = answer.search.as_ref().unwrap().runs.iter().all(|run| run.attempt.is_none());
        let found = answer.search.unwrap().native.unwrap().parts;
        assert!(found == parts || within && found == 0, "{method}: {found} parts");
    }
}

/// An exception whose message `String.format` makes is thrown like any other, where the pattern and the arguments leave nothing
/// that can go wrong. What reads the text stays open, and so does a call that can throw.
#[test]
fn a_formatted_message_is_a_string_that_nothing_reads() {
    jvmcontract::tool_tier!();
    let Some(classes) = fixture("Messages") else { return };
    run(Command::new("java").arg("-cp").arg(&classes).arg("Messages"));
    for method in ["thrown", "anew"] {
        let answer = asked(&classes, "Messages", method, "true");
        assert_eq!(answer.verdict, Verdict::Verified, "{method}: {}", answer.output);
    }
    let answer = asked(&classes, "Messages", "butOne", "true");
    refuted_at(&answer);
    assert_eq!(answer.counterexample.as_ref().unwrap().inputs[1].value, Some("-5".into()), "{}", answer.output);
    for (method, reason) in [("read", "the text that String.format makes"), ("missing", "String.format"), ("ofText", "String.format"), ("empty", "String.format")] {
        let answer = asked(&classes, "Messages", method, "true");
        assert_eq!(answer.verdict, Verdict::Unverifiable, "{method}: {}", answer.output);
        assert!(answer.output.contains(reason), "{method}: {}", answer.output);
    }
    // A class path with a provider of its own for a number's symbols, which the JVM may run.
    let service = classes.join("META-INF/services/java.text.spi.DecimalFormatSymbolsProvider");
    std::fs::create_dir_all(service.parent().unwrap()).unwrap();
    std::fs::write(&service, "Own").unwrap();
    let answer = asked(&classes, "Messages", "anew", "true");
    std::fs::remove_file(service).unwrap();
    assert_eq!(answer.verdict, Verdict::Unverifiable, "{}", answer.output);
}

/// A claim of the `Stamps` fixture with its guard, how many of its values a cycle has, and where it is wrong.
type Claim<'a> = (&'a str, &'a str, i64, Option<fn(i64) -> bool>);

/// Runs the fixture on the JVM and then the claims, side by side. Asked of JDK 21.0.13, because a later one keeps its zone
/// offsets in an array of atomic references, which the checker does not run.
fn stamps(claims: &[Claim]) {
    let work = tempfile::tempdir().unwrap();
    let source = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/arithmetic/Stamps.java");
    run(Command::new("javac").args(["-proc:none", "-parameters", "-g", "-d"]).arg(work.path()).arg(source));
    run(Command::new("java").arg("-cp").arg(work.path()).arg("Stamps"));
    std::thread::scope(|scope| {
        for claim in claims {
            scope.spawn(|| stamp(work.path(), claim));
        }
    });
}

fn stamp(classes: &Path, &(method, guard, cycle, wrong): &Claim) {
    let mut command = Command::new(env!("CARGO_BIN_EXE_jvmcontract"));
    command.args(["prove", &format!("Stamps#{method}"), "--classes"]).arg(classes);
    command.args(["--assume", guard, "--assert", "result", "--engine", "native", "--gaps", "strict", "--timeout", "20", "--json"]);
    let answer: serde_json::Value = serde_json::from_slice(&command.output().unwrap().stdout).unwrap();
    let answer = &answer[0];
    match wrong {
        None => assert_eq!(answer["verdict"], "verified", "{method}: {answer}"),
        Some(wrong) => {
            assert!(answer["verdict"] == "violation" && answer["replay"]["reproduced"] == true, "{method}: {answer}");
            let value = &answer["counterexample"]["inputs"][0]["value"];
            // A long is a text there.
            assert!(wrong(value.as_i64().or_else(|| value.as_str()?.parse().ok()).unwrap()), "{method}: {value}");
        }
    }
    assert_eq!(answer["search"]["native"]["cycles"], serde_json::json!([cycle]), "{method}");
}

/// A day may be an int, or come out of the JDK's table of boxes. Every int is a day, and only the last has no next one. An
/// int of seconds is less than one cycle of them.
#[test]
fn a_day_may_be_an_int_or_in_a_box() {
    jvmcontract::tool_tier!();
    if !temurin_21::here("a_day_may_be_an_int_or_in_a_box") {
        return;
    }
    stamps(&[
        ("ofInt", "true", 146_097, None),
        ("nextInt", "true", 146_097, Some(|day| day == 2_147_483_647)),
        ("ofBox", "day >= -365243219162L && day <= 365241780471L", 146_097, None),
        ("secondsOfInt", "true", 12_622_780_800, None),
    ]);
}

/// A day may be computed from seconds or milliseconds, in a zone some seconds away. The input is then written in all of
/// these units. Every long of milliseconds is a time, and every second that has a date is one at every offset. The claims
/// that are false on one input or before 1970 are refuted there.
#[test]
fn a_timestamp_is_a_day_and_a_time_of_it_in_any_zone() {
    jvmcontract::tool_tier!();
    if !temurin_21::here("a_timestamp_is_a_day_and_a_time_of_it_in_any_zone") {
        return;
    }
    let seconds = "second >= -31557014135532000L && second <= 31556889832715999L && offset >= -64800 && offset <= 64800";
    stamps(&[
        ("atOffset", seconds, 12_622_780_800, None),
        ("atAllButOne", seconds, 12_622_780_800, Some(|second| second == 1_234_567_890_123)),
        ("andBack", "true", 12_622_780_800_000, None),
        ("dayByDivision", "true", 12_622_780_800_000, Some(|millis| millis < 0 && millis % 86_400_000 != 0)),
    ]);
}

// guards: esc-1774fe349dca4d4481cd7a93d0ac09cd
#[test]
fn offsets_and_stamps_are_not_left_out_without_a_word() {
    jvmcontract::tool_tier!();
    temurin_21::never_left_out_without_a_word(&["zone_offsets_run_as_the_jdk_keeps_them", "a_day_may_be_an_int_or_in_a_box",
        "a_timestamp_is_a_day_and_a_time_of_it_in_any_zone"]);
}
