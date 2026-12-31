//! A counterexample run on a real JVM. The tool's own interpreter replays a witness before it is reported, but it
//! cannot run every JDK call (`new java.util.Random(seed)` is outside it), and under `--gaps advised` such a call
//! is exactly where a contract stood in for the JDK during the proof. A contract admits what the JDK's call may
//! never do (any value in a range), so a witness found through one is only a counterexample once the JDK's real
//! call is shown to take the program there.
//!
//! The harness the checker proved is a class like any other, so the JVM runs it: `WitnessRun`, generated here,
//! calls the harness's `check` on the witness, with the JDK's real calls where the contracts stood. An
//! `AssertionError` is the statement failing on the JVM, and the witness is real. A normal return is the JVM's
//! calls not doing what the contract let the checker suppose, and the witness is not one. The method under proof
//! is then called on its own, on fresh copies of the same arguments, for the outcome to report (step 3e's
//! follow-up in `llm-dlc/loops/sound-verdicts.md`).
//!
//! The harness runs first, in a fresh JVM, so that it sees the classes uninitialized, as the checker does.
//!
//! A run that stops for want of a class says what the class path lacks and nothing of the program ([`unfound`]). A JVM may ask
//! for a class that no path of the program needs: to verify a method it loads the classes that the method converts between.

use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use crate::classfile::writer::{ClassWriter, CodeBuilder, FieldWriter, Label, MethodWriter};
use crate::classfile::{flags, Cond, Kind, Type};
use crate::interp::Value;
use crate::jbmc::{Argument, ObjectCell};
use crate::proof_wire::{
    ArchiveDigest, PredicateCall, PredicateException, PredicateJdk, PredicateReplay,
    PREDICATE_REPLAY_SCHEMA, VERSION as WIRE_VERSION,
};
use crate::witness::Replayed;

/// The generated class.
pub const CLASS: &str = "WitnessRun";
/// How long the JVM is given.
const TIMEOUT: Duration = Duration::from_secs(60);

/// A method to call on its own on the witness, for its outcome: a static method whose parameters are the harness's.
#[derive(Debug, Clone)]
pub struct DirectCall {
    /// The owner's internal name (`before/fixtures/Sized` for a previous version).
    pub owner: String,
    pub name: String,
    pub descriptor: String,
    pub ret: Type,
}

/// What the harness did on the JVM.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Check {
    /// It returned: the statement holds on the witness, on the JVM.
    Holds,
    /// It threw `AssertionError`: the statement fails on the witness, on the JVM.
    Refuted,
    /// It threw something else, which a harness should not.
    Threw(String),
}

/// One run.
#[derive(Debug, Clone)]
pub struct Run {
    /// The JDK the JVM was, as its release file names it.
    pub jdk: String,
    pub check: Check,
    /// What each direct call did, in order, as the interpreter's replay would say it.
    pub calls: Vec<Replayed>,
}

/// Runs the harness `harness_class.check`, whose parameters are `types`, on `arguments` on a JVM, then each of
/// `calls` on the same arguments; `slots` are the parameters' local slots, which key the arrays a call leaves.
/// `entries` is the class path: the harness's directory and the application's classes, never the tool's JDK
/// models or extracted JDK classes, which the JVM has of its own.
pub fn run(dir: &Path, harness_class: &str, types: &[Type], slots: &[u16], arguments: &[Argument], calls: &[DirectCall], entries: &[PathBuf]) -> Result<Run, String> {
    run_under(dir, harness_class, types, slots, arguments, calls, entries, Conditions::default())
}

/// What the statement a witness refutes assumes of the JVM that runs it.
#[derive(Default, Clone, Copy)]
pub(crate) struct Conditions<'a> {
    /// The locale it starts under and the default charset it has there.
    pub charset: Option<(crate::observed::CharsetLocale, &'a str)>,
    /// That it has the memory for every array it is asked for ([`crate::bmc::Stats::assumes_memory`]). This JVM's heap
    /// is small, so a run that needs more ends there and says nothing.
    pub memory: bool,
}

pub(crate) fn run_under(dir: &Path, harness_class: &str, types: &[Type], slots: &[u16], arguments: &[Argument],
    calls: &[DirectCall], entries: &[PathBuf], conditions: Conditions) -> Result<Run, String> {
    crate::phases::timed(crate::phases::Step::Jvm, || {
        // Without a call of its own to see it by, what the harness's failure came from is in the JVM's log alone.
        let opts = DirectOptions { memory: conditions.memory, xlog_exceptions: calls.is_empty() && jdk_identity().is_ok_and(|(_, logs)| logs), ..DirectOptions::default() };
        let run = run_untimed_opts(dir, Some(harness_class), types, slots, arguments, calls, entries, conditions.charset, opts)?;
        let check = run.check.clone().ok_or("the JVM run printed no outcome of the harness")?;
        if check != Check::Holds {
            if let Some(class) = unfound(&run, &dir.join(EXCEPTIONS), entries)? {
                return Err(format!("that run needs the class {}, which is not on the class path", class.replace('/', ".")));
            }
        }
        Ok(Run { jdk: run.jdk, check, calls: run.calls })
    })
}

/// Where a JVM logs the exceptions it threw, under the run's directory.
const EXCEPTIONS: &str = "exceptions.log";

/// The class that a run stopped for want of: one that neither `entries` nor the JDK has, named by the `NoClassDefFoundError` that a
/// direct call threw, or by one in the JVM's `log`. A class whose initialization failed throws that error too, with a sentence.
fn unfound(run: &DirectExecution, log: &Path, entries: &[PathBuf]) -> Result<Option<String>, String> {
    let error = "java/lang/NoClassDefFoundError";
    let thrown = run.calls.iter().zip(&run.messages).filter(|(call, _)| call.thrown.as_deref() == Some(error)).filter_map(|(_, message)| message.clone());
    let logged = std::fs::read_to_string(log).unwrap_or_default();
    let logged = logged.lines().filter_map(|line| line.split_once(error)?.1.split_once("}: ")?.1.split_once('>')).map(|(name, _)| name.to_string());
    let named: BTreeSet<String> = thrown.chain(logged).filter(|name| !name.contains(' ')).collect();
    if named.is_empty() {
        return Ok(None);
    }
    let cp = crate::witness::classpath(entries.iter().map(PathBuf::as_path)).map_err(|e| e.to_string())?;
    Ok(named.into_iter().find(|name| !cp.exists(name)))
}

/// Run public static calls on the two untouched deployments in fresh JVMs. The caller supplies the
/// equivalence observation on these two results. No harness classes or relocated application bytes are loaded.
pub(crate) fn original_pair(dir: &Path, types: &[Type], slots: &[u16], arguments: &[Argument],
    sides: [(&DirectCall, &[PathBuf]); 2], agree: impl FnOnce(&Replayed, &Replayed) -> Option<bool>) -> Result<Run, String> {
    crate::phases::timed(crate::phases::Step::Jvm, || {
        let mut calls = Vec::with_capacity(2);
        let mut release = None;
        for (label, (call, entries)) in ["old", "new"].into_iter().zip(sides) {
            let (jdk, _, mut observed) = run_untimed(&dir.join(label), None, types, slots, arguments, std::slice::from_ref(call), entries, None)?;
            if release.as_ref().is_some_and(|r| r != &jdk) { return Err("the two original JVM releases differ".into()); }
            let value = observed.pop().filter(|r| r.outcome != "<not run>").ok_or("the original JVM did not return its direct observation")?;
            release = Some(jdk);
            calls.push(value);
        }
        let holds = agree(&calls[0], &calls[1]).ok_or("cannot compare these original JVM observations")?;
        let check = if holds { Check::Holds } else { Check::Refuted };
        Ok(Run { jdk: release.expect("two JVMs"), check, calls })
    })
}

type Execution = (String, Option<Check>, Vec<Replayed>);

#[derive(Default, Clone, Copy)]
struct DirectOptions {
    record_origins: bool,
    xlog_class_load: bool,
    xlog_exceptions: bool,
    memory: bool,
}

struct DirectExecution {
    jdk: String,
    check: Option<Check>,
    calls: Vec<Replayed>,
    messages: Vec<Option<String>>,
    origins: Vec<Option<String>>,
    stdout_bytes: u64,
    class_loads_log: String,
}

fn emit_call_bridge(bridge_name: &str, call: &DirectCall, is_interface: bool, with_target_class: bool) -> Result<Vec<u8>, String> {
    let parsed = crate::classfile::MethodDescriptor::parse(&call.descriptor).map_err(|e| e.to_string())?;
    let mut bridge = ClassWriter::new(bridge_name);
    bridge.major = 52;
    let mut invoke = CodeBuilder::new();
    let mut slot = 0u16;
    for param in &parsed.params {
        let kind = match param {
            Type::Long => Kind::Long,
            Type::Float => Kind::Float,
            Type::Double => Kind::Double,
            Type::Object(_) | Type::Array(_) => Kind::Ref,
            _ => Kind::Int,
        };
        invoke.load(kind, slot);
        slot += param.slots();
    }
    invoke.max_locals = slot;
    invoke.max_stack = slot.max(2);
    let target_ref = if is_interface {
        bridge.pool.interface_method_ref(&call.owner, &call.name, &call.descriptor)
    } else {
        bridge.pool.method_ref(&call.owner, &call.name, &call.descriptor)
    };
    invoke.op_u16(0xb8, target_ref);
    let ret_kind = match &parsed.ret {
        Type::Void => None,
        Type::Long => Some(Kind::Long),
        Type::Float => Some(Kind::Float),
        Type::Double => Some(Kind::Double),
        Type::Object(_) | Type::Array(_) => Some(Kind::Ref),
        _ => Some(Kind::Int),
    };
    invoke.return_(ret_kind);
    bridge.methods.push(MethodWriter {
        access: flags::PUBLIC | flags::STATIC,
        name: "invoke".into(),
        descriptor: call.descriptor.clone(),
        code: Some(invoke),
    });
    if with_target_class {
        let mut target_cls = CodeBuilder::new();
        target_cls.max_locals = 0;
        target_cls.max_stack = 1;
        let cls_idx = bridge.pool.class(&call.owner);
        target_cls.ldc(cls_idx);
        target_cls.return_(Some(Kind::Ref));
        bridge.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "targetClass".into(),
            descriptor: "()Ljava/lang/Class;".into(),
            code: Some(target_cls),
        });
    }
    Ok(bridge.to_bytes())
}

fn run_untimed(dir: &Path, harness_class: Option<&str>, types: &[Type], slots: &[u16], arguments: &[Argument], calls: &[DirectCall], entries: &[PathBuf],
    charset: Option<(crate::observed::CharsetLocale, &str)>) -> Result<Execution, String> {
    let exec = run_untimed_opts(dir, harness_class, types, slots, arguments, calls, entries, charset, DirectOptions::default())?;
    Ok((exec.jdk, exec.check, exec.calls))
}

fn run_untimed_opts(dir: &Path, harness_class: Option<&str>, types: &[Type], slots: &[u16], arguments: &[Argument], calls: &[DirectCall], entries: &[PathBuf],
    charset: Option<(crate::observed::CharsetLocale, &str)>, opts: DirectOptions) -> Result<DirectExecution, String> {
    for t in types {
        // A String is passed as a new String of the witness's code units ([`push`]).
        if crate::values::is_string(t) || crate::harness::is_string_array(t) || crate::bmc::reference_inputs::heap_array(t) {
            continue;
        }
        if matches!(t, Type::Float | Type::Double) { continue; }
        let element = match t {
            Type::Array(e) => e.as_ref(),
            other => other,
        };
        if !matches!(element, Type::Boolean | Type::Byte | Type::Char | Type::Short | Type::Int | Type::Long) {
            return Err(format!("a parameter of type {} is not one the JVM run passes", t.java_name()));
        }
    }
    let home = crate::classpath::binding_java_home().ok_or("no JVM to run it on (set JAVA_HOME)")?;
    let java = home.join("bin").join("java");
    let jdk = crate::bmc::gaps::jdk_release().unwrap_or_else(|| "of unknown version".into());

    if opts.record_origins {
        // A replay's --work is supplied by the caller. Never clear a pre-existing call directory.
        std::fs::create_dir(dir).map_err(|e| format!("cannot create fresh replay directory {}: {e}", dir.display()))?;
    } else {
        let _ = std::fs::remove_dir_all(dir);
        std::fs::create_dir_all(dir).map_err(|e| format!("cannot write the JVM run into {}: {e}", dir.display()))?;
    }
    let absolute = |p: &Path| std::path::absolute(p).unwrap_or_else(|_| p.to_path_buf());
    static NEXT_NONCE: AtomicU64 = AtomicU64::new(1);
    let seq = NEXT_NONCE.fetch_add(1, Ordering::Relaxed);
    let nonce = crate::digest::sha256_hex(format!("{}-{seq}-{}", std::process::id(), dir.display()).as_bytes());
    let protocol_file = absolute(&dir.join(format!("protocol-{}", &nonce[..24])));
    let protocol_file_str = protocol_file.to_str().ok_or("non-UTF-8 JVM run directory")?.to_string();

    // Writing a direct array's fields and invoking its constructor have ordinary package access.
    let mut driver = CLASS.to_string();
    if let Some(component) = types.iter().find_map(crate::bmc::reference_inputs::component) {
        if let Some((package, _)) = component.rsplit_once('/') {
            driver = format!("{package}/{CLASS}");
        }
    }
    let cp = crate::witness::classpath(entries.iter().map(PathBuf::as_path)).map_err(|e| e.to_string())?;
    if harness_class.is_none() || types.iter().any(|t| crate::bmc::reference_inputs::component(t).is_some()) {
        while cp.application(&driver).map_err(|e| e.to_string())?.is_some() {
            driver.push('$');
        }
    }
    let mut bridges: Vec<Option<(String, Vec<u8>)>> = Vec::with_capacity(calls.len());
    for (k, call) in calls.iter().enumerate() {
        let is_interface = cp.application(&call.owner).map_err(|e| e.to_string())?.is_some_and(|c| c.is_interface());
        if is_interface || opts.record_origins {
            let mut bridge_name = format!("{driver}$Bridge{k}");
            while cp.application(&bridge_name).map_err(|e| e.to_string())?.is_some() {
                bridge_name.push('$');
            }
            let bytes = emit_call_bridge(&bridge_name, call, is_interface, opts.record_origins)?;
            bridges.push(Some((bridge_name, bytes)));
        } else {
            bridges.push(None);
        }
    }

    let mut writer = ClassWriter::new(&driver);
    writer.default_constructor();
    writer.fields.push(FieldWriter {
        access: flags::PRIVATE | flags::STATIC,
        name: "OUT".into(),
        descriptor: "Ljava/io/PrintStream;".into(),
    });
    let check_descriptor = format!("({})V", types.iter().map(Type::descriptor).collect::<String>());
    let mut main = CodeBuilder::new();
    // Locals: 0 the arguments array of main, 1 an exception or a result array, 2 a loop index, 3.. the arrays
    // passed to a direct call, one per parameter.
    let first_array_local = 3u16;
    main.max_locals = first_array_local + types.len() as u16 * 2 + 2;
    // Every argument is on the stack at the call, a long's two slots each, with room above them for making the
    // last (a String's `new`, `dup` and array): a wide witness (a list's objects' leaves) needs more than 16.
    main.max_stack = 16 + types.iter().map(Type::slots).sum::<u16>();

    // Open a private protocol stream so application writes to System.out never mix with witness lines.
    let ps_cls = writer.pool.class("java/io/PrintStream");
    let fos_cls = writer.pool.class("java/io/FileOutputStream");
    let fos_init = writer.pool.method_ref("java/io/FileOutputStream", "<init>", "(Ljava/lang/String;)V");
    let ps_init = writer.pool.method_ref("java/io/PrintStream", "<init>", "(Ljava/io/OutputStream;ZLjava/lang/String;)V");
    let out_field = writer.pool.field_ref(&driver, "OUT", "Ljava/io/PrintStream;");
    main.op_u16(0xbb, ps_cls);
    main.op(0x59);
    main.op_u16(0xbb, fos_cls);
    main.op(0x59);
    let proto_const = writer.pool.string(&protocol_file_str);
    main.ldc(proto_const);
    main.op_u16(0xb7, fos_init);
    main.iconst(1);
    let utf8_const = writer.pool.string("UTF-8");
    main.ldc(utf8_const);
    main.op_u16(0xb7, ps_init);
    main.op_u16(0xb3, out_field);

    // The harness's check.
    if let Some(harness_class) = harness_class {
        let (start, end, assertion, any, done) = (main.label(), main.label(), main.label(), main.label(), main.label());
        let locals = references(arguments, types, first_array_local, &mut main, &mut writer);
        main.bind(start);
        pass(arguments, types, &locals, &mut main, &mut writer);
        let check = writer.pool.method_ref(harness_class, crate::harness::METHOD, &check_descriptor);
        main.op_u16(0xb8, check);
        main.bind(end);
        print_line(&mut main, &mut writer, "@check holds");
        main.goto(done);
        main.bind(assertion);
        main.op(0x57); // pop
        print_line(&mut main, &mut writer, "@check refuted");
        main.goto(done);
        main.bind(any);
        main.store(Kind::Ref, 1);
        print(&mut main, &mut writer, "@check threw ");
        print_class_name(&mut main, &mut writer, 1);
        main.bind(done);
        let error = writer.pool.class("java/lang/AssertionError");
        main.handler(start, end, assertion, Some(error));
        main.handler(start, end, any, None);
    }

    for (k, call) in calls.iter().enumerate() {
        if opts.record_origins {
            if let Some((bridge_name, _)) = &bridges[k] {
                let (orig_start, orig_end, orig_catch, orig_done) = (main.label(), main.label(), main.label(), main.label());
                let empty = writer.pool.string("");
                main.ldc(empty);
                main.store(Kind::Ref, 2);
                main.bind(orig_start);
                let target_cls = writer.pool.method_ref(bridge_name, "targetClass", "()Ljava/lang/Class;");
                main.op_u16(0xb8, target_cls);
                let get_pd = writer.pool.method_ref("java/lang/Class", "getProtectionDomain", "()Ljava/security/ProtectionDomain;");
                main.op_u16(0xb6, get_pd);
                let get_cs = writer.pool.method_ref("java/security/ProtectionDomain", "getCodeSource", "()Ljava/security/CodeSource;");
                main.op_u16(0xb6, get_cs);
                let get_loc = writer.pool.method_ref("java/security/CodeSource", "getLocation", "()Ljava/net/URL;");
                main.op_u16(0xb6, get_loc);
                let to_uri = writer.pool.method_ref("java/net/URL", "toURI", "()Ljava/net/URI;");
                main.op_u16(0xb6, to_uri);
                main.store(Kind::Ref, 1);
                let file_cls = writer.pool.class("java/io/File");
                let file_init = writer.pool.method_ref("java/io/File", "<init>", "(Ljava/net/URI;)V");
                let canon = writer.pool.method_ref("java/io/File", "getCanonicalPath", "()Ljava/lang/String;");
                main.op_u16(0xbb, file_cls);
                main.op(0x59);
                main.load(Kind::Ref, 1);
                main.op_u16(0xb7, file_init);
                main.op_u16(0xb6, canon);
                main.store(Kind::Ref, 2);
                main.bind(orig_end);
                main.goto(orig_done);
                main.bind(orig_catch);
                main.op(0x57);
                main.bind(orig_done);
                main.handler(orig_start, orig_end, orig_catch, None);
                print(&mut main, &mut writer, &format!("@origin {k} "));
                out(&mut main, &mut writer);
                main.load(Kind::Ref, 2);
                let println = writer.pool.method_ref("java/io/PrintStream", "println", "(Ljava/lang/String;)V");
                main.op_u16(0xb6, println);
            }
        }
        let (start, end, thrown, done) = (main.label(), main.label(), main.label(), main.label());
        // Fresh arrays for the call, kept in locals to print what it leaves in them (a null one leaves nothing).
        let locals = references(arguments, types, first_array_local, &mut main, &mut writer);
        // An array of Strings is not printed: a call leaves in it the Strings it wrote, which no witness line holds.
        let array_locals: Vec<(usize, u16)> = locals.iter().enumerate().filter_map(|(i, l)| l.filter(|_| holds_array(arguments, i) && !crate::harness::is_string_array(&types[i])).map(|l| (i, l))).collect();
        main.bind(start);
        pass(arguments, types, &locals, &mut main, &mut writer);
        let m = if let Some((bridge_name, _)) = &bridges[k] {
            writer.pool.method_ref(bridge_name, "invoke", &call.descriptor)
        } else {
            writer.pool.method_ref(&call.owner, &call.name, &call.descriptor)
        };
        main.op_u16(0xb8, m);
        main.bind(end);
        match &call.ret {
            Type::Void => print_line(&mut main, &mut writer, &format!("@call {k} void")),
            ty @ (Type::Long | Type::Float | Type::Double) => {
                // Carry floating results as raw bits, including signed zero and NaN payloads.
                let wide = *ty != Type::Float;
                if matches!(ty, Type::Double | Type::Float) {
                    let raw = if wide { ("java/lang/Double", "doubleToRawLongBits", "(D)J") }
                        else { ("java/lang/Float", "floatToRawIntBits", "(F)I") };
                    main.op_u16(0xb8, writer.pool.method_ref(raw.0, raw.1, raw.2));
                }
                let kind = if wide { Kind::Long } else { Kind::Int };
                main.store(kind, 1);
                print(&mut main, &mut writer, &format!("@call {k} value "));
                out(&mut main, &mut writer);
                main.load(kind, 1);
                let println = writer.pool.method_ref("java/io/PrintStream", "println", if wide { "(J)V" } else { "(I)V" });
                main.op_u16(0xb6, println);
            }
            Type::Array(element) => {
                main.store(Kind::Ref, 1);
                print(&mut main, &mut writer, &format!("@call {k} array"));
                print_elements(&mut main, &mut writer, 1, element);
            }
            t if t.is_primitive() => {
                main.store(Kind::Int, 1);
                print(&mut main, &mut writer, &format!("@call {k} value "));
                out(&mut main, &mut writer);
                main.load(Kind::Int, 1);
                let println = writer.pool.method_ref("java/io/PrintStream", "println", "(I)V");
                main.op_u16(0xb6, println);
            }
            _ => {
                main.op(0x57);
                print_line(&mut main, &mut writer, &format!("@call {k} object"));
            }
        }
        main.goto(done);
        main.bind(thrown);
        main.store(Kind::Ref, 1);
        print(&mut main, &mut writer, &format!("@call {k} threw "));
        print_class_name(&mut main, &mut writer, 1);
        // The message on a line of its own, after a marker: `@message` and the text, or `@nomessage`.
        let (none, printed) = (main.label(), main.label());
        main.load(Kind::Ref, 1);
        let message = writer.pool.method_ref("java/lang/Throwable", "getMessage", "()Ljava/lang/String;");
        main.op_u16(0xb6, message);
        main.store(Kind::Ref, 2);
        main.load(Kind::Ref, 2);
        main.if_null(none);
        print(&mut main, &mut writer, "@message ");
        out(&mut main, &mut writer);
        main.load(Kind::Ref, 2);
        let println = writer.pool.method_ref("java/io/PrintStream", "println", "(Ljava/lang/String;)V");
        main.op_u16(0xb6, println);
        main.goto(printed);
        main.bind(none);
        print_line(&mut main, &mut writer, "@nomessage");
        main.bind(printed);
        main.bind(done);
        main.handler(start, end, thrown, None);
        // What the call left in each array, whether it returned or threw.
        for (i, local) in &array_locals {
            let Type::Array(element) = &types[*i] else { unreachable!() };
            print(&mut main, &mut writer, &format!("@left {k} {i}"));
            print_elements(&mut main, &mut writer, *local, element);
        }
    }
    if charset.is_some() {
        print(&mut main, &mut writer, "@charset ");
        out(&mut main, &mut writer);
        let selected = writer.pool.method_ref("java/nio/charset/Charset", "defaultCharset", "()Ljava/nio/charset/Charset;");
        main.op_u16(0xb8, selected);
        let name = writer.pool.method_ref("java/nio/charset/Charset", "name", "()Ljava/lang/String;");
        main.op_u16(0xb6, name);
        let println = writer.pool.method_ref("java/io/PrintStream", "println", "(Ljava/lang/String;)V");
        main.op_u16(0xb6, println);
    }
    print_line(&mut main, &mut writer, "@end");
    out(&mut main, &mut writer);
    let close_out = writer.pool.method_ref("java/io/PrintStream", "close", "()V");
    main.op_u16(0xb6, close_out);
    main.return_(None);
    writer.methods.push(MethodWriter { access: flags::PUBLIC | flags::STATIC, name: "main".into(), descriptor: "([Ljava/lang/String;)V".into(), code: Some(main) });

    let driver_path = dir.join(format!("{driver}.class"));
    std::fs::create_dir_all(driver_path.parent().expect("a class in the run directory")).map_err(|e| e.to_string())?;
    std::fs::write(driver_path, writer.to_bytes()).map_err(|e| format!("cannot write the JVM run: {e}"))?;
    for (bridge_name, bridge_bytes) in bridges.iter().flatten() {
        let bridge_path = dir.join(format!("{bridge_name}.class"));
        if let Some(parent) = bridge_path.parent() {
            std::fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        std::fs::write(bridge_path, bridge_bytes).map_err(|e| format!("cannot write the JVM bridge: {e}"))?;
    }
    let mut class_path = vec![absolute(dir)];
    if let Some(harness_class) = harness_class {
        if open_classes(&dir.join(OPENED), harness_class, calls, entries)? {
            class_path.push(absolute(&dir.join(OPENED)));
        }
    }
    class_path.extend(entries.iter().map(|e| absolute(e)));
    let class_path = std::env::join_paths(&class_path).map_err(|e| format!("a class path entry cannot be joined: {e}"))?;
    let stdout = std::fs::File::create(dir.join("stdout")).map_err(|e| e.to_string())?;
    let stderr = std::fs::File::create(dir.join("stderr")).map_err(|e| e.to_string())?;
    let mut command = Command::new(&java);
    if let Some((locale, _)) = charset {
        locale.apply(&mut command);
        command.arg("-Dfile.encoding=COMPAT");
    }
    command.args(["-Xmx256m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-XX:-UsePerfData"]);
    if opts.memory {
        command.arg("-XX:+ExitOnOutOfMemoryError");
    }
    if opts.xlog_class_load {
        command.arg("-Xlog:class+load=info:file=class-loads.log");
    }
    if opts.xlog_exceptions {
        command.arg(format!("-Xlog:exceptions=info:file={EXCEPTIONS}"));
    }
    let mut child = command
        .arg("-cp")
        .arg(&class_path)
        .arg(driver.replace('/', "."))
        .current_dir(dir)
        .stdout(stdout)
        .stderr(stderr)
        .spawn()
        .map_err(|e| format!("cannot run {}: {e}", java.display()))?;
    if !crate::deadline::wait_child(&mut child, TIMEOUT).map_err(|e| e.to_string())? {
        return Err(format!("the JVM run did not finish within {} s", TIMEOUT.as_secs()));
    }
    let text = std::fs::read_to_string(&protocol_file).unwrap_or_default();
    let stdout_bytes = if opts.record_origins {
        let status = child.wait().map_err(|e| e.to_string())?;
        if !status.success() {
            return Err(format!("predicate JVM exited unsuccessfully: {status}"));
        }
        std::fs::metadata(dir.join("stdout")).map_err(|e| format!("cannot verify predicate stdout: {e}"))?.len()
    } else {
        0
    };
    let class_loads_log = if opts.xlog_class_load {
        std::fs::read_to_string(dir.join("class-loads.log")).unwrap_or_default()
    } else {
        String::new()
    };
    if let Some((_, name)) = charset {
        if text.lines().filter_map(|s| s.strip_prefix("@charset ")).collect::<Vec<_>>() != [name] {
            return Err("witness JVM did not reproduce the recorded default charset".into());
        }
    }
    if !text.lines().any(|l| l == "@end") {
        if opts.memory && std::fs::read_to_string(dir.join("stdout")).is_ok_and(|s| s.contains("Terminating due to java.lang.OutOfMemoryError")) {
            return Err("it asks for more memory than that run has, 256 MB, which the statement assumes a JVM has".into());
        }
        let err = std::fs::read_to_string(dir.join("stderr")).unwrap_or_default();
        let tail: Vec<&str> = err.lines().rev().take(3).collect();
        return Err(format!("the JVM run stopped before its end{}", if tail.is_empty() { String::new() } else { format!(": {}", tail.into_iter().rev().collect::<Vec<_>>().join(" / ")) }));
    }
    parse_direct(&text, jdk, types, slots, calls, stdout_bytes, class_loads_log)
}

/// The directory, under the run's, of the application classes it loads opened.
const OPENED: &str = "opened";

/// Writes into `out` an opened copy ([`crate::relocate::opened_with`]) of every application class the harness names and
/// of each direct call's owner, as the first of `entries` that has it holds it, so that the harness, a class of
/// the unnamed package, may read their fields and call their constructors on a JVM as it does in the checker,
/// which doesn't check access: a record's fields are private, and a class's are often package-private. JDK
/// classes are never copied: they aren't in `entries`. Returns whether it wrote any.
fn open_classes(out: &Path, harness_class: &str, calls: &[DirectCall], entries: &[PathBuf]) -> Result<bool, String> {
    let find = |name: &str| entries.iter().map(|e| e.join(format!("{name}.class"))).find(|p| p.is_file());
    let Some(harness) = find(harness_class) else { return Ok(false) };
    let bytes = std::fs::read(&harness).map_err(|e| format!("cannot read {}: {e}", harness.display()))?;
    let mut names = crate::relocate::referenced_classes(&bytes).map_err(|e| format!("cannot read {}: {e}", harness.display()))?;
    names.extend(calls.iter().map(|c| c.owner.clone()));
    // Every application class of the run, for whether a package-private instance method may be opened: not where
    // a class of another package that extends its class declares the same method (`relocate::opened_with`).
    let mut cp = crate::classpath::ClassPath::new();
    for e in entries.iter().filter(|e| e.exists()) {
        cp.add(e).map_err(|e| e.to_string())?;
    }
    // A field reference through a constructed subclass can resolve to a private
    // declaration in an ancestor. Open the declaring class for that harness read.
    let harness = crate::classfile::ClassFile::parse(&bytes).map_err(|e| e.to_string())?;
    let mut inherited = std::collections::BTreeSet::new();
    for code in harness.methods.iter().filter_map(|m| m.code.as_ref()) {
        for (_, insn) in code.instructions().map_err(|e| e.to_string())? {
            if let crate::classfile::Insn::GetField(index) = insn {
                let field = harness.pool.member(index).map_err(|e| e.to_string())?;
                if let Some(owner) = cp.resolve_field(&field.owner, &field.name, &field.descriptor) {
                    if owner != field.owner { inherited.insert(owner); }
                }
            }
        }
    }
    names.extend(inherited.iter().cloned());
    names.sort();
    names.dedup();
    let classes = cp.application_classes().unwrap_or_default();
    let package = |n: &str| n.rsplit_once('/').map(|(p, _)| p.to_string()).unwrap_or_default();
    let extends = |c: &crate::classfile::ClassFile, ancestor: &str| {
        let mut at = c.super_class.clone();
        let mut steps = 0;
        while let Some(s) = at {
            if s == ancestor {
                return true;
            }
            steps += 1;
            if steps > 64 {
                return true; // a chain this long is no class path's: don't open
            }
            at = classes.get(&s).and_then(|x| x.super_class.clone());
        }
        false
    };
    let mut wrote = false;
    for name in names.iter().filter(|n| n.as_str() != harness_class) {
        if !crate::class_bindings::safe_name(name) { return Err("invalid harness class reference".into()); }
        if find(name).is_none() && !inherited.contains(name) && !cp.is_application(name) { continue; }
        let Some(bytes) = cp.application_bytes(name).map_err(|e| e.to_string())? else { continue };
        let may_open = |m: &str, d: &str| {
            !classes.values().any(|c| c.name != *name && package(&c.name) != package(name) && extends(c, name) && c.methods.iter().any(|x| x.name == m && x.descriptor == d && !x.is_static() && !x.is_private()))
        };
        let opened = crate::relocate::opened_with(&bytes, &may_open).map_err(|e| format!("cannot open {name} for the JVM run: {e}"))?;
        let target = out.join(format!("{name}.class"));
        if let Some(parent) = target.parent() {
            std::fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        std::fs::write(&target, opened).map_err(|e| e.to_string())?;
        wrote = true;
    }
    Ok(wrote)
}

/// Reads the run's lines.
fn parse_direct(text: &str, jdk: String, types: &[Type], slots: &[u16], calls: &[DirectCall], stdout_bytes: u64, class_loads_log: String) -> Result<DirectExecution, String> {
    let mut check = None;
    let mut replayed: Vec<Replayed> = calls.iter().map(|_| Replayed { outcome: "<not run>".into(), returned: None, result_array: None, result_fields: None, arrays_after: Vec::new(), objects_after: Vec::new(), thrown: None, references: Vec::new(), views: Vec::new(), category: None, result_paths: Default::default(), object_paths: Vec::new() }).collect();
    let mut messages: Vec<Option<String>> = vec![None; calls.len()];
    let mut origins: Vec<Option<String>> = vec![None; calls.len()];
    let mut message_of: Option<usize> = None;
    for line in text.lines() {
        if let Some(rest) = line.strip_prefix("@check ") {
            check = Some(match rest {
                "holds" => Check::Holds,
                "refuted" => Check::Refuted,
                other => Check::Threw(other.strip_prefix("threw ").unwrap_or(other).to_string()),
            });
            message_of = None;
        } else if let Some(rest) = line.strip_prefix("@origin ") {
            let mut parts = rest.splitn(2, ' ');
            let k: usize = parts.next().and_then(|k| k.parse().ok()).ok_or_else(|| format!("unreadable line {line}"))?;
            let path = parts.next().unwrap_or_default().trim();
            if k >= origins.len() {
                return Err(format!("unreadable line {line}"));
            }
            if !path.is_empty() {
                origins[k] = Some(path.to_string());
            }
            message_of = None;
        } else if let Some(rest) = line.strip_prefix("@call ") {
            let mut parts = rest.splitn(3, ' ');
            let k: usize = parts.next().and_then(|k| k.parse().ok()).ok_or_else(|| format!("unreadable line {line}"))?;
            let kind = parts.next().unwrap_or_default();
            let value = parts.next().unwrap_or_default();
            let r = replayed.get_mut(k).ok_or_else(|| format!("unreadable line {line}"))?;
            message_of = None;
            match kind {
                "void" => r.outcome = "void".into(),
                "object" => r.outcome = "<an object>".into(),
                "value" => {
                    let v = match calls[k].ret {
                        Type::Float => Value::Float(f32::from_bits(value.parse::<i32>().map_err(|_| format!("unreadable line {line}"))? as u32)),
                        Type::Double => Value::Double(f64::from_bits(value.parse::<i64>().map_err(|_| format!("unreadable line {line}"))? as u64)),
                        Type::Long => Value::Long(value.parse().map_err(|_| format!("unreadable line {line}"))?),
                        _ => Value::Int(value.parse().map_err(|_| format!("unreadable line {line}"))?),
                    };
                    r.outcome = crate::interp::render::primitive(v, &calls[k].ret);
                    r.returned = Some(v);
                }
                "array" => {
                    let Type::Array(element) = &calls[k].ret else { return Err(format!("unreadable line {line}")) };
                    let data = elements(value, element)?;
                    r.outcome = crate::witness::array(&data, element);
                    r.result_array = Some(data);
                }
                "threw" => {
                    let internal = value.replace('.', "/");
                    r.outcome = format!("throws {}", crate::classfile::simple_name_of(&internal));
                    r.thrown = Some(internal);
                    message_of = Some(k);
                }
                _ => return Err(format!("unreadable line {line}")),
            }
        } else if let Some(rest) = line.strip_prefix("@left ") {
            let mut parts = rest.splitn(3, ' ');
            let (Some(Ok(k)), Some(Ok(i))) = (parts.next().map(str::parse::<usize>), parts.next().map(str::parse::<usize>)) else { return Err(format!("unreadable line {line}")) };
            let Some(Type::Array(element)) = types.get(i) else { return Err(format!("unreadable line {line}")) };
            let data = elements(parts.next().unwrap_or_default(), element)?;
            replayed[k].arrays_after.push((slots[i], data));
            message_of = None;
        } else if let Some(text) = line.strip_prefix("@message ") {
            if let Some(k) = message_of {
                messages[k] = Some(text.to_string());
                let r = &mut replayed[k];
                // As the interpreter renders it, but an NPE's message, which the interpreter has none of.
                if r.thrown.as_deref() != Some("java/lang/NullPointerException") {
                    r.outcome = format!("{}({})", r.outcome, crate::interp::render::quote(text));
                }
            }
        } else if line == "@nomessage" || line == "@end" || line.starts_with("@charset ") {
            message_of = None;
        } else if let Some(k) = message_of {
            // A message of several lines goes on.
            if let Some(existing) = &mut messages[k] {
                existing.push('\n');
                existing.push_str(line);
            }
            let r = &mut replayed[k];
            if r.outcome.ends_with("\")") {
                r.outcome.truncate(r.outcome.len() - 2);
                let quoted = crate::interp::render::quote(line);
                r.outcome = format!("{}\\n{}\")", r.outcome, &quoted[1..quoted.len() - 1]);
            }
        } else if !line.is_empty() {
            return Err(format!("unexpected witness protocol line {line}"));
        }
    }
    Ok(DirectExecution { jdk, check, calls: replayed, messages, origins, stdout_bytes, class_loads_log })
}

fn elements(text: &str, element: &Type) -> Result<Vec<Value>, String> {
    text.split_whitespace()
        .map(|v| match element {
            Type::Long => v.parse().map(Value::Long),
            _ => v.parse().map(Value::Int),
        })
        .collect::<Result<_, _>>()
        .map_err(|_| format!("unreadable elements {text}"))
}

/// `getstatic WitnessRun.OUT`.
fn out(code: &mut CodeBuilder, writer: &mut ClassWriter) {
    let owner = writer.name.clone();
    let field = writer.pool.field_ref(&owner, "OUT", "Ljava/io/PrintStream;");
    code.op_u16(0xb2, field);
}

fn print(code: &mut CodeBuilder, writer: &mut ClassWriter, text: &str) {
    out(code, writer);
    let s = writer.pool.string(text);
    code.ldc(s);
    let print = writer.pool.method_ref("java/io/PrintStream", "print", "(Ljava/lang/String;)V");
    code.op_u16(0xb6, print);
}

fn print_line(code: &mut CodeBuilder, writer: &mut ClassWriter, text: &str) {
    out(code, writer);
    let s = writer.pool.string(text);
    code.ldc(s);
    let println = writer.pool.method_ref("java/io/PrintStream", "println", "(Ljava/lang/String;)V");
    code.op_u16(0xb6, println);
}

/// Prints the class name of the throwable in `local`, and a line's end.
fn print_class_name(code: &mut CodeBuilder, writer: &mut ClassWriter, local: u16) {
    out(code, writer);
    code.load(Kind::Ref, local);
    let get_class = writer.pool.method_ref("java/lang/Object", "getClass", "()Ljava/lang/Class;");
    code.op_u16(0xb6, get_class);
    let get_name = writer.pool.method_ref("java/lang/Class", "getName", "()Ljava/lang/String;");
    code.op_u16(0xb6, get_name);
    let println = writer.pool.method_ref("java/io/PrintStream", "println", "(Ljava/lang/String;)V");
    code.op_u16(0xb6, println);
}

/// Prints ` e0 e1 ...` for the array in `local`, each element as a number (a char as its code unit, a boolean as
/// 0 or 1), and a line's end.
fn print_elements(code: &mut CodeBuilder, writer: &mut ClassWriter, local: u16, element: &Type) {
    let index = 2u16;
    let (head, end): (Label, Label) = (code.label(), code.label());
    code.iconst(0);
    code.store(Kind::Int, index);
    code.bind(head);
    code.load(Kind::Int, index);
    code.load(Kind::Ref, local);
    code.op(0xbe); // arraylength
    code.if_icmp(Cond::Ge, end);
    print(code, writer, " ");
    out(code, writer);
    code.load(Kind::Ref, local);
    code.load(Kind::Int, index);
    let (load, descriptor) = match element {
        Type::Boolean | Type::Byte => (0x33, "(I)V"),
        Type::Char => (0x34, "(I)V"),
        Type::Short => (0x35, "(I)V"),
        Type::Long => (0x2f, "(J)V"),
        _ => (0x2e, "(I)V"),
    };
    code.op(load);
    let p = writer.pool.method_ref("java/io/PrintStream", "print", descriptor);
    code.op_u16(0xb6, p);
    code.iinc(index, 1);
    code.goto(head);
    code.bind(end);
    out(code, writer);
    let println = writer.pool.method_ref("java/io/PrintStream", "println", "()V");
    code.op_u16(0xb6, println);
}

/// Makes the arguments that are references, each into a local of its own from `first`: a new array, null, or the
/// array an earlier argument is. `None` for a primitive.
fn references(arguments: &[Argument], types: &[Type], first: u16, code: &mut CodeBuilder, writer: &mut ClassWriter) -> Vec<Option<u16>> {
    let mut locals: Vec<Option<u16>> = Vec::new();
    for (i, (a, t)) in arguments.iter().zip(types).enumerate() {
        let local = first + i as u16;
        match a {
            Argument::Scalar(_) => {
                locals.push(None);
                continue;
            }
            Argument::Same(j) => match locals.get(*j).copied().flatten() {
                Some(earlier) => code.load(Kind::Ref, earlier),
                None => code.op(0x01),
            },
            _ => push(a, t, code, writer),
        }
        code.store(Kind::Ref, local);
        locals.push(Some(local));
    }
    locals
}

/// Whether argument `i` is an array, its own or an earlier argument's, rather than null.
fn holds_array(arguments: &[Argument], i: usize) -> bool {
    match arguments.get(i) {
        Some(Argument::Array(_) | Argument::Strings(_)) => true,
        Some(Argument::Same(j)) => holds_array(arguments, *j),
        _ => false,
    }
}

/// Passes the arguments: each primitive as a constant, each reference from its local ([`references`]).
fn pass(arguments: &[Argument], types: &[Type], locals: &[Option<u16>], code: &mut CodeBuilder, writer: &mut ClassWriter) {
    for (i, (a, t)) in arguments.iter().zip(types).enumerate() {
        match locals[i] {
            Some(local) => code.load(Kind::Ref, local),
            None => push(a, t, code, writer),
        }
    }
}

/// Pushes an argument: a constant, a new array of constants, a new String of its code units
/// (`new String(char[])`, a fresh object as the interpreter's replay makes, [`crate::values::new_string`]), or null.
fn push(a: &Argument, t: &Type, code: &mut CodeBuilder, writer: &mut ClassWriter) {
    match (a, t) {
        (Argument::Scalar(v), t) => push_scalar(*v, t, code, writer),
        (Argument::String(units), _) => {
            let string = writer.pool.class("java/lang/String");
            let init = writer.pool.method_ref("java/lang/String", "<init>", "([C)V");
            code.op_u16(0xbb, string); // new
            code.op(0x59); // dup
            let chars = Argument::Array(units.iter().map(|u| Value::Int(i32::from(*u))).collect());
            push(&chars, &Type::Array(Box::new(Type::Char)), code, writer);
            code.op_u16(0xb7, init); // invokespecial
        }
        (Argument::Strings(items), _) => {
            let string = writer.pool.class("java/lang/String");
            push_scalar(Value::Int(items.len() as i32), &Type::Int, code, writer);
            code.op_u16(0xbd, string); // anewarray
            for (k, item) in items.iter().enumerate() {
                let Some(units) = item else { continue };
                code.op(0x59); // dup
                push_scalar(Value::Int(k as i32), &Type::Int, code, writer);
                push(&Argument::String(units.clone()), &Type::Object("java/lang/String".into()), code, writer);
                code.op(0x53); // aastore
            }
        }
        (Argument::Rows(rows), Type::Array(row_type)) => {
            use crate::jbmc::PrimitiveRow;
            push_scalar(Value::Int(rows.len() as i32), &Type::Int, code, writer);
            code.op_u16(0xbd, writer.pool.class(&row_type.descriptor()));
            for (index, row) in rows.iter().enumerate() {
                match row {
                    PrimitiveRow::Null => continue,
                    PrimitiveRow::Same(first) => push_earlier_cell(code, writer, index, *first),
                    PrimitiveRow::Cells(values) => {
                        code.op(0x59);
                        push_scalar(Value::Int(index as i32), &Type::Int, code, writer);
                        push(&Argument::Array(values.clone()), row_type, code, writer);
                    }
                }
                code.op(0x53);
            }
        }
        (Argument::Objects(items), t) => {
            let class = crate::bmc::reference_inputs::component(t).expect("checked direct component");
            let component = writer.pool.class(class);
            let init = writer.pool.method_ref(class, "<init>", "()V");
            push_scalar(Value::Int(items.len() as i32), &Type::Int, code, writer);
            code.op_u16(0xbd, component);
            for (i, cell) in items.iter().enumerate() {
                match cell {
                    ObjectCell::Null => continue,
                    ObjectCell::Same { index } => push_earlier_cell(code, writer, i, *index),
                    ObjectCell::Object { fields } => {
                        code.op(0x59);
                        push_scalar(Value::Int(i as i32), &Type::Int, code, writer);
                        code.op_u16(0xbb, component);
                        code.op(0x59);
                        code.op_u16(0xb7, init);
                        for (name, value) in fields {
                            code.op(0x59);
                            push_scalar(Value::Int(*value), &Type::Int, code, writer);
                            let field = writer.pool.field_ref(class, name, "I");
                            code.op_u16(0xb5, field);
                        }
                    }
                }
                code.op(0x53); // aastore
            }
        }
        (Argument::Array(items), Type::Array(element)) => {
            push_scalar(Value::Int(items.len() as i32), &Type::Int, code, writer);
            let (atype, store) = match element.as_ref() {
                Type::Boolean => (4, 0x54),
                Type::Char => (5, 0x55),
                Type::Byte => (8, 0x54),
                Type::Short => (9, 0x56),
                Type::Long => (11, 0x50),
                _ => (10, 0x4f),
            };
            code.op_u8(0xbc, atype);
            // A new array holds zeros: what is written is the others, so that a long one of few numbers fits in a method.
            let zero = |item: &Value| match item {
                Value::Int(x) => *x == 0,
                Value::Long(x) => *x == 0,
                Value::Float(x) => x.to_bits() == 0,
                Value::Double(x) => x.to_bits() == 0,
                _ => false,
            };
            for (k, item) in items.iter().enumerate().filter(|(_, item)| !zero(item)) {
                code.op(0x59);
                push_scalar(Value::Int(k as i32), &Type::Int, code, writer);
                push_scalar(*item, element, code, writer);
                code.op(store);
            }
        }
        _ => code.op(0x01), // aconst_null
    }
}

/// Leave the outer array, destination index and the existing reference on the stack.
fn push_earlier_cell(code: &mut CodeBuilder, writer: &mut ClassWriter, dest: usize, source: usize) {
    code.op(0x59); // preserve the outer array
    code.op(0x59);
    push_scalar(Value::Int(source as i32), &Type::Int, code, writer);
    code.op(0x32); // aaload
    push_scalar(Value::Int(dest as i32), &Type::Int, code, writer);
    code.op(0x5f); // swap
}

fn push_scalar(v: Value, t: &Type, code: &mut CodeBuilder, writer: &mut ClassWriter) {
    match v {
        Value::Float(x) => { code.ldc(writer.pool.float(x)); return; }
        Value::Double(x) => { code.ldc2(writer.pool.double(x)); return; }
        _ => {}
    }
    let wide = match v {
        Value::Long(x) => x,
        Value::Int(x) => i64::from(x),
        _ => 0,
    };
    if *t == Type::Long {
        match wide {
            0 => code.op(0x09),
            1 => code.op(0x0a),
            _ => {
                let c = writer.pool.long(wide);
                code.ldc2(c);
            }
        }
    } else {
        let x = wide as i32;
        if (-32768..=32767).contains(&x) {
            code.iconst(x);
        } else {
            let c = writer.pool.integer(x);
            code.ldc(c);
        }
    }
}

fn collect_dir_files(root: &Path, dir: &Path, out: &mut Vec<(String, PathBuf)>) -> Result<(), String> {
    let entries = std::fs::read_dir(dir).map_err(|e| format!("cannot read {}: {e}", dir.display()))?;
    for entry in entries {
        let entry = entry.map_err(|e| e.to_string())?;
        let path = entry.path();
        if path.is_dir() {
            collect_dir_files(root, &path, out)?;
        } else if path.is_file() {
            let rel = path
                .strip_prefix(root)
                .map_err(|e| e.to_string())?
                .to_string_lossy()
                .replace('\\', "/");
            out.push((rel, path));
        }
    }
    Ok(())
}

fn entry_digest(path: &Path) -> Result<String, String> {
    if path.is_file() {
        let bytes = std::fs::read(path).map_err(|e| format!("cannot read {}: {e}", path.display()))?;
        return Ok(crate::digest::sha256_hex(&bytes));
    }
    if path.is_dir() {
        let mut files = Vec::new();
        collect_dir_files(path, path, &mut files)?;
        files.sort_by(|a, b| a.0.cmp(&b.0));
        let mut acc = Vec::new();
        for (rel, file) in files {
            let bytes = std::fs::read(&file).map_err(|e| format!("cannot read {}: {e}", file.display()))?;
            let sha = crate::digest::sha256_hex(&bytes);
            acc.extend_from_slice(rel.as_bytes());
            acc.push(0);
            acc.extend_from_slice(sha.as_bytes());
            acc.push(b'\n');
        }
        return Ok(crate::digest::sha256_hex(&acc));
    }
    Err(format!("missing classpath entry {}", path.display()))
}

fn collect_caller_classes(classes: &[PathBuf]) -> Result<BTreeMap<String, String>, String> {
    let mut map = BTreeMap::new();
    for entry in classes {
        if entry.is_dir() {
            let mut files = Vec::new();
            collect_dir_files(entry, entry, &mut files)?;
            files.sort_by(|a, b| a.0.cmp(&b.0));
            for (rel, path) in files {
                if rel.ends_with(".class") {
                    let bytes = std::fs::read(&path).map_err(|e| format!("cannot read {}: {e}", path.display()))?;
                    map.entry(rel).or_insert_with(|| crate::digest::sha256_hex(&bytes));
                }
            }
        } else if entry.is_file() {
            let zip = crate::zip::ZipArchive::open(entry).map_err(|e| format!("cannot open archive {}: {e}", entry.display()))?;
            for name in zip.names() {
                if name.ends_with(".class") && !name.ends_with('/') {
                    let sha = zip.member_digest(name).map_err(|e| e.to_string())?;
                    map.entry(name.to_string()).or_insert(sha);
                }
            }
        } else {
            return Err(format!("missing classes entry {}", entry.display()));
        }
    }
    if map.is_empty() {
        return Err("caller classes entries contain no .class files".into());
    }
    Ok(map)
}

fn decode_file_url_path(url: &str) -> Option<PathBuf> {
    let rest = url.strip_prefix("file:")?;
    let raw = rest.trim().trim_end_matches('/');
    let mut bytes = Vec::with_capacity(raw.len());
    let src = raw.as_bytes();
    let mut i = 0;
    while i < src.len() {
        if src[i] == b'%' && i + 2 < src.len() {
            if let Ok(hex) = std::str::from_utf8(&src[i + 1..i + 3]) {
                if let Ok(val) = u8::from_str_radix(hex, 16) {
                    bytes.push(val);
                    i += 3;
                    continue;
                }
            }
        }
        bytes.push(src[i]);
        i += 1;
    }
    let decoded = String::from_utf8(bytes).ok()?;
    let path = PathBuf::from(if decoded.is_empty() { "/" } else { &decoded });
    Some(std::fs::canonicalize(&path).unwrap_or(path))
}

fn parse_class_loads_log(log: &str, driver_dir: &Path) -> BTreeMap<String, Vec<String>> {
    let mut loaded: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    for line in log.lines() {
        let Some(tag_pos) = line.find("[class,load") else { continue };
        let Some(after_tag) = line[tag_pos..].find(']').map(|idx| &line[tag_pos + idx + 1..]) else { continue };
        let trimmed = after_tag.trim();
        let Some((cls_name, source_part)) = trimmed.split_once(" source: ") else { continue };
        let url = source_part.split_whitespace().next().unwrap_or_default();
        let Some(canon) = decode_file_url_path(url) else { continue };
        // Keep file providers outside the explicit classpath too. A JAR manifest can
        // insert another provider ahead of the one the checker selected.
        if canon != driver_dir {
            loaded.entry(cls_name.trim().to_owned()).or_default().insert(canon.to_string_lossy().into_owned());
        }
    }
    loaded.into_iter().map(|(k, v)| (k, v.into_iter().collect())).collect()
}

fn jdk_identity() -> Result<(PredicateJdk, bool), String> {
    let home = crate::classpath::binding_java_home().ok_or("no JVM to run it on (set JAVA_HOME)")?;
    let release_path = home.join("release");
    let bytes = std::fs::read(&release_path).map_err(|e| format!("cannot read {}: {e}", release_path.display()))?;
    let text = String::from_utf8_lossy(&bytes);
    let version = text.lines().find_map(|line| line.strip_prefix("JAVA_VERSION="))
        .map(|v| v.trim().trim_matches('"')).filter(|v| !v.is_empty())
        .ok_or("missing JAVA_VERSION in the replay JDK release file")?;
    Ok((
        PredicateJdk {
            release: Some(version.to_owned()),
            java_home_release_sha256: Some(crate::digest::sha256_hex(&bytes)),
        },
        !version.starts_with("1.8"),
    ))
}

/// Invoke an exact `public static (I)Z` Boolean predicate directly in a fresh original JVM per signed int input.
///
/// No handwritten `main(String[])` launcher is executed or consulted. Any bytes written to `System.out`, any
/// thrown exception, or any mismatch between the bound winning classpath entry and the JVM's loaded class origin
/// marks that call unsuccessful with `returned: None` and a non-zero aggregate exit code.
pub fn replay_predicate(
    classes: &[PathBuf],
    classpath: &[PathBuf],
    target: &str,
    inputs: &[i32],
    work: Option<&Path>,
) -> Result<(PredicateReplay, i32), String> {
    if classes.is_empty() {
        return Err("replay requires at least one --classes entry".into());
    }
    if inputs.is_empty() {
        return Err("replay requires at least one signed int --input".into());
    }
    let caller_classes = collect_caller_classes(classes)?;
    let mut ordered_archives = Vec::with_capacity(classpath.len());
    for archive in classpath {
        let sha256 = entry_digest(archive)?;
        ordered_archives.push(ArchiveDigest {
            file: archive.to_string_lossy().into_owned(),
            sha256,
        });
    }

    let entries: Vec<PathBuf> = classes.iter().chain(classpath.iter()).cloned().collect();
    let mut cp = crate::classpath::ClassPath::new();
    for entry in &entries {
        cp.add(entry).map_err(|e| e.to_string())?;
    }
    let (owner, method_name) = crate::verifier::parse_target(target)
        .ok_or_else(|| format!("target {target:?} must have the form Class#method or Class#method(int)"))?;
    let signature = target.trim().strip_suffix("(I)Z").map(|name| format!("{name}(int)"));
    let selection = signature.as_deref().unwrap_or(target);
    if selection.contains('(') && crate::verifier::target_parameters(selection).is_none() {
        return Err(format!("invalid predicate signature {target:?}, expected Class#method(int)"));
    }
    let class = cp
        .application(&owner)
        .map_err(|e| e.to_string())?
        .ok_or_else(|| format!("class {} is absent from the classpath", owner.replace('/', ".")))?;
    if class.access & flags::PUBLIC == 0 {
        return Err(format!("class {} must be public", owner.replace('/', ".")));
    }
    let method = crate::verifier::select_method(&class, selection)?;
    if !method.is_public() || !method.is_static() || method.descriptor != "(I)Z" {
        return Err(format!(
            "target {target} must be public static (I)Z, found access 0x{:04x} descriptor {}",
            method.access, method.descriptor
        ));
    }
    let interface_method = class.is_interface();
    let class_dots = owner.replace('/', ".");

    let binding = cp.bind(&owner).map_err(|e| e.reason)?;
    if binding.index >= classes.len() {
        return Err(format!("predicate {class_dots} must come from --classes"));
    }
    let providers: Vec<_> = entries.iter().map(|entry| {
        std::fs::canonicalize(entry).map(|p| p.to_string_lossy().into_owned())
            .map_err(|e| format!("cannot canonicalize {}: {e}", entry.display()))
    }).collect::<Result<_, _>>()?;
    let expected_origin = providers[binding.index].clone();

    let (jdk, use_xlog) = jdk_identity()?;
    let temp_holder = if work.is_none() {
        Some(tempfile::tempdir().map_err(|e| format!("cannot create replay scratch directory: {e}"))?)
    } else {
        None
    };
    let root = match work {
        Some(dir) => {
            std::fs::create_dir_all(dir).map_err(|e| format!("cannot create {}: {e}", dir.display()))?;
            dir
        }
        None => temp_holder.as_ref().expect("tempdir").path(),
    };

    let direct = DirectCall {
        owner: owner.clone(),
        name: method.name.clone(),
        descriptor: "(I)Z".into(),
        ret: Type::Boolean,
    };
    let opts = DirectOptions {
        record_origins: true,
        xlog_class_load: use_xlog,
        xlog_exceptions: false,
        memory: false,
    };

    let mut calls = Vec::with_capacity(inputs.len());
    let mut first_problem: Option<String> = None;
    for (idx, &arg) in inputs.iter().enumerate() {
        let call_dir = root.join(format!("call-{idx}"));
        let exec = match run_untimed_opts(
            &call_dir,
            None,
            &[Type::Int],
            &[0],
            &[Argument::Scalar(Value::Int(arg))],
            std::slice::from_ref(&direct),
            &entries,
            None,
            opts,
        ) {
            Ok(exec) => exec,
            Err(err) => {
                if first_problem.is_none() {
                    first_problem = Some(format!("input {arg}: {err}"));
                }
                calls.push(PredicateCall {
                    argument: arg,
                    status: "failed".into(),
                    returned: None,
                    exception: None,
                    loaded_class_origin: None,
                    loaded_origins: BTreeMap::new(),
                    problem: Some(err),
                });
                continue;
            }
        };

        let code_origin = exec
            .origins
            .first()
            .and_then(|o| o.as_ref())
            .map(|p| {
                let pb = PathBuf::from(p);
                std::fs::canonicalize(&pb).unwrap_or(pb).to_string_lossy().into_owned()
            });
        let loaded_origins = if use_xlog {
            let driver_dir = std::fs::canonicalize(&call_dir).map_err(|e| e.to_string())?;
            parse_class_loads_log(&exec.class_loads_log, &driver_dir)
        } else {
            let mut m = BTreeMap::new();
            if let Some(orig) = &code_origin {
                m.insert(class_dots.clone(), vec![orig.clone()]);
            }
            m
        };

        let xlog_mismatch = use_xlog
            && loaded_origins
                .get(&class_dots)
                .map(|v| v.as_slice() != std::slice::from_ref(&expected_origin))
                .unwrap_or(true);
        let code_origin_mismatch = code_origin.as_deref() != Some(expected_origin.as_str());

        if exec.stdout_bytes != 0 {
            let msg = format!(
                "unexpected stdout output ({} byte(s)) during predicate replay at input {arg}",
                exec.stdout_bytes
            );
            if first_problem.is_none() {
                first_problem = Some(msg.clone());
            }
            calls.push(PredicateCall {
                argument: arg,
                status: "failed".into(),
                returned: None,
                exception: None,
                loaded_class_origin: code_origin,
                loaded_origins,
                problem: Some(msg),
            });
            continue;
        }

        let provider_error = loaded_origins.iter().find_map(|(name, paths)| {
            if name == &class_dots { return None; }
            match cp.bind(&name.replace('.', "/")) {
                Ok(b) if paths.as_slice() == std::slice::from_ref(&providers[b.index]) => None,
                Ok(b) => Some(format!("loaded class origin for {name} {paths:?} differs from bound provider {}", providers[b.index])),
                Err(e) => Some(format!("cannot bind loaded class {name} from {paths:?}: {}", e.reason)),
            }
        });
        if code_origin_mismatch || xlog_mismatch || provider_error.is_some() {
            let msg = provider_error.unwrap_or_else(|| format!(
                "loaded class origin for {class_dots} disagreed with bound provider {expected_origin} (CodeSource={code_origin:?}, classLoad={:?})",
                loaded_origins.get(&class_dots)
            ));
            if first_problem.is_none() {
                first_problem = Some(msg.clone());
            }
            calls.push(PredicateCall {
                argument: arg,
                status: "failed".into(),
                returned: None,
                exception: None,
                loaded_class_origin: code_origin,
                loaded_origins,
                problem: Some(msg),
            });
            continue;
        }

        let Some(replayed) = exec.calls.first() else {
            let msg = format!("JVM returned no observation for input {arg}");
            if first_problem.is_none() {
                first_problem = Some(msg.clone());
            }
            calls.push(PredicateCall {
                argument: arg,
                status: "failed".into(),
                returned: None,
                exception: None,
                loaded_class_origin: code_origin,
                loaded_origins,
                problem: Some(msg),
            });
            continue;
        };

        if let Some(thrown_internal) = &replayed.thrown {
            let exc_class = thrown_internal.replace('/', ".");
            let message = exec.messages.first().and_then(|m| m.clone());
            if first_problem.is_none() {
                first_problem = Some(format!("input {arg} threw {exc_class}"));
            }
            calls.push(PredicateCall {
                argument: arg,
                status: "threw".into(),
                returned: None,
                exception: Some(PredicateException {
                    class: exc_class,
                    message,
                }),
                loaded_class_origin: Some(expected_origin.clone()),
                loaded_origins,
                problem: None,
            });
            continue;
        }

        match replayed.returned {
            Some(Value::Int(v)) if v == 0 || v == 1 => {
                calls.push(PredicateCall {
                    argument: arg,
                    status: "returned".into(),
                    returned: Some(v != 0),
                    exception: None,
                    loaded_class_origin: Some(expected_origin.clone()),
                    loaded_origins,
                    problem: None,
                });
            }
            other => {
                let msg = format!("unexpected return encoding {other:?} at input {arg}");
                if first_problem.is_none() {
                    first_problem = Some(msg.clone());
                }
                calls.push(PredicateCall {
                    argument: arg,
                    status: "failed".into(),
                    returned: None,
                    exception: None,
                    loaded_class_origin: Some(expected_origin.clone()),
                    loaded_origins,
                    problem: Some(msg),
                });
            }
        }
    }

    let ok = first_problem.is_none() && calls.iter().all(|c| c.status == "returned" && c.returned.is_some());
    let replay = PredicateReplay {
        schema: PREDICATE_REPLAY_SCHEMA.into(),
        wire_version: WIRE_VERSION,
        status: if ok { "completed".into() } else { "failed".into() },
        target: target.into(),
        class: class_dots,
        method: method_name,
        descriptor: "(I)Z".into(),
        interface_method,
        jdk,
        caller_classes,
        ordered_archives,
        calls,
        problem: first_problem,
    };
    Ok((replay, if ok { 0 } else { 1 }))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn write_jar(path: &Path, entries: &[(&str, &[u8])]) {
        let mut out = Vec::new();
        let mut central = Vec::new();
        for (name, content) in entries {
            let offset = out.len() as u32;
            let mut hasher = flate2::Crc::new();
            hasher.update(content);
            let crc = hasher.sum();
            out.extend(0x0403_4b50u32.to_le_bytes());
            out.extend([20, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
            out.extend(crc.to_le_bytes());
            out.extend((content.len() as u32).to_le_bytes());
            out.extend((content.len() as u32).to_le_bytes());
            out.extend((name.len() as u16).to_le_bytes());
            out.extend(0u16.to_le_bytes());
            out.extend(name.as_bytes());
            out.extend(*content);
            central.extend(0x0201_4b50u32.to_le_bytes());
            central.extend([20, 0, 20, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
            central.extend(crc.to_le_bytes());
            central.extend((content.len() as u32).to_le_bytes());
            central.extend((content.len() as u32).to_le_bytes());
            central.extend((name.len() as u16).to_le_bytes());
            central.extend([0u8; 12]);
            central.extend(offset.to_le_bytes());
            central.extend(name.as_bytes());
        }
        let cd_offset = out.len() as u32;
        out.extend_from_slice(&central);
        out.extend(0x0605_4b50u32.to_le_bytes());
        out.extend([0, 0, 0, 0]);
        out.extend((entries.len() as u16).to_le_bytes());
        out.extend((entries.len() as u16).to_le_bytes());
        out.extend((central.len() as u32).to_le_bytes());
        out.extend(cd_offset.to_le_bytes());
        out.extend(0u16.to_le_bytes());
        std::fs::write(path, out).unwrap();
    }

    #[test]
    fn direct_boolean_replay_ignores_stale_main_and_supports_negative_selectors_and_interfaces() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        let classes = dir.path().join("classes");
        std::fs::create_dir(&classes).unwrap();

        // Helper library JAR to verify ordered_archives + loaded_origins.
        let mut lib = ClassWriter::new("dep/Helper");
        lib.default_constructor();
        let mut shift = CodeBuilder::new();
        shift.max_locals = 1;
        shift.load(Kind::Int, 0);
        shift.iconst(5);
        shift.op(0x60); // iadd
        shift.return_(Some(Kind::Int));
        lib.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "shift".into(),
            descriptor: "(I)I".into(),
            code: Some(shift),
        });
        let jar_path = dir.path().join("helper.jar");
        write_jar(&jar_path, &[("dep/Helper.class", &lib.to_bytes())]);

        // Class with a stale `main` that always prints "true" to System.out, while `holds(int)`
        // returns true iff Helper.shift(x) == 0 (i.e. x == -5) or x == i32::MIN.
        let mut pred = ClassWriter::new("pkg/StaleMainLaw");
        let mut stale_main = CodeBuilder::new();
        stale_main.max_locals = 1;
        let sys_out = pred.pool.field_ref("java/lang/System", "out", "Ljava/io/PrintStream;");
        stale_main.op_u16(0xb2, sys_out);
        let true_str = pred.pool.string("true");
        stale_main.ldc(true_str);
        let println = pred.pool.method_ref("java/io/PrintStream", "println", "(Ljava/lang/String;)V");
        stale_main.op_u16(0xb6, println);
        stale_main.return_(None);
        pred.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "main".into(),
            descriptor: "([Ljava/lang/String;)V".into(),
            code: Some(stale_main),
        });

        let mut holds = CodeBuilder::new();
        holds.max_locals = 1;
        let yes = holds.label();
        let call_shift = pred.pool.method_ref("dep/Helper", "shift", "(I)I");
        holds.load(Kind::Int, 0);
        holds.op_u16(0xb8, call_shift);
        holds.if_zero(Cond::Eq, yes);
        holds.load(Kind::Int, 0);
        let min_c = pred.pool.integer(i32::MIN);
        holds.ldc(min_c);
        holds.if_icmp(Cond::Eq, yes);
        holds.iconst(0);
        holds.return_(Some(Kind::Int));
        holds.bind(yes);
        holds.iconst(1);
        holds.return_(Some(Kind::Int));
        pred.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "holds".into(),
            descriptor: "(I)Z".into(),
            code: Some(holds),
        });
        std::fs::create_dir_all(classes.join("pkg")).unwrap();
        std::fs::write(classes.join("pkg/StaleMainLaw.class"), pred.to_bytes()).unwrap();

        let (replay, code) = replay_predicate(
            std::slice::from_ref(&classes),
            std::slice::from_ref(&jar_path),
            "pkg.StaleMainLaw#holds(int)",
            &[i32::MIN, -5, 0, 1],
            None,
        )
        .unwrap();
        assert_eq!(code, 0, "{replay:?}");
        assert_eq!(replay.status, "completed");
        assert!(!replay.interface_method);
        assert_eq!(replay.descriptor, "(I)Z");
        assert_eq!(replay.ordered_archives.len(), 1);
        assert!(replay.caller_classes.contains_key("pkg/StaleMainLaw.class"));
        let results: Vec<(i32, Option<bool>)> = replay.calls.iter().map(|c| (c.argument, c.returned)).collect();
        // Stale main printing "true" is never called: 0 and 1 accurately return false!
        assert_eq!(results, vec![(i32::MIN, Some(true)), (-5, Some(true)), (0, Some(false)), (1, Some(false))]);
        let canon_classes = std::fs::canonicalize(&classes).unwrap().to_string_lossy().into_owned();
        let canon_jar = std::fs::canonicalize(&jar_path).unwrap().to_string_lossy().into_owned();
        let has_load_log = jdk_identity().unwrap().1;
        for call in &replay.calls {
            assert_eq!(call.loaded_class_origin.as_deref(), Some(canon_classes.as_str()));
            if has_load_log {
                assert_eq!(call.loaded_origins["dep.Helper"], std::slice::from_ref(&canon_jar));
            }
        }

        // The JVM follows manifest Class-Path before the explicit helper, unlike the checker.
        if has_load_log {
            let redirect = dir.path().join("redirect.jar");
            write_jar(&redirect, &[("META-INF/MANIFEST.MF", b"Manifest-Version: 1.0\r\nClass-Path: helper.jar\r\n\r\n")]);
            let explicit = dir.path().join("explicit.jar");
            std::fs::copy(&jar_path, &explicit).unwrap();
            let (swapped, code) = replay_predicate(
                std::slice::from_ref(&classes), &[redirect, explicit], "pkg.StaleMainLaw#holds(int)", &[-5], None,
            ).unwrap();
            assert_eq!(code, 1, "{swapped:?}");
            assert_eq!(swapped.calls[0].returned, None);
            assert!(swapped.problem.unwrap().contains("dep.Helper"));
        }

        // Interface static (I)Z predicate also replays directly without a launcher.
        let mut iface = ClassWriter::new("pkg/InterfaceLaw");
        iface.major = 52;
        iface.access = flags::PUBLIC | flags::INTERFACE | flags::ABSTRACT;
        let mut neg = CodeBuilder::new();
        neg.max_locals = 1;
        neg.load(Kind::Int, 0);
        neg.iconst(31);
        neg.op(0x7c); // iushr: sign bit 1 iff x < 0 (branchless major=52 bytecode)
        neg.return_(Some(Kind::Int));
        iface.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "isNegative".into(),
            descriptor: "(I)Z".into(),
            code: Some(neg),
        });
        std::fs::write(classes.join("pkg/InterfaceLaw.class"), iface.to_bytes()).unwrap();

        let (ireplay, icode) = replay_predicate(&[classes], &[], "pkg.InterfaceLaw#isNegative(int)", &[-1, 0], None).unwrap();
        assert_eq!(icode, 0, "{ireplay:?}");
        assert!(ireplay.interface_method);
        assert_eq!(ireplay.calls[0].returned, Some(true));
        assert_eq!(ireplay.calls[1].returned, Some(false));
    }

    #[test]
    fn a_run_that_lacks_a_class_says_nothing_of_the_program() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        let classes = dir.path().join("classes");
        std::fs::create_dir_all(classes.join("pkg")).unwrap();
        // `of` makes a `pkg.Part` and returns 0, and the harness's statement is that it returns.
        let mut program = ClassWriter::new("Program");
        let mut of = CodeBuilder::new();
        of.max_locals = 1;
        let part = program.pool.class("pkg/Part");
        of.op_u16(0xbb, part);
        of.op(0x57);
        of.iconst(0);
        of.return_(Some(Kind::Int));
        program.methods.push(MethodWriter { access: flags::PUBLIC | flags::STATIC, name: "of".into(), descriptor: "(I)I".into(), code: Some(of) });
        std::fs::write(classes.join("Program.class"), program.to_bytes()).unwrap();
        let mut harness = ClassWriter::new("Harness");
        let mut check = CodeBuilder::new();
        check.max_locals = 1;
        let (start, end, failed) = (check.label(), check.label(), check.label());
        check.bind(start);
        check.load(Kind::Int, 0);
        let called = harness.pool.method_ref("Program", "of", "(I)I");
        check.op_u16(0xb8, called);
        check.op(0x57);
        check.bind(end);
        check.return_(None);
        check.bind(failed);
        check.op(0x57);
        let (error, init) = (harness.pool.class("java/lang/AssertionError"), harness.pool.method_ref("java/lang/AssertionError", "<init>", "()V"));
        check.op_u16(0xbb, error);
        check.op(0x59);
        check.op_u16(0xb7, init);
        check.op(0xbf);
        check.handler(start, end, failed, None);
        harness.methods.push(MethodWriter { access: flags::PUBLIC | flags::STATIC, name: crate::harness::METHOD.into(), descriptor: "(I)V".into(), code: Some(check) });
        std::fs::write(classes.join("Harness.class"), harness.to_bytes()).unwrap();

        let direct = [DirectCall { owner: "Program".into(), name: "of".into(), descriptor: "(I)I".into(), ret: Type::Int }];
        let ran = |calls: &[DirectCall]| run(&dir.path().join("run"), "Harness", &[Type::Int], &[0], &[Argument::Scalar(Value::Int(3))], calls, std::slice::from_ref(&classes));
        for calls in [&direct[..], &[]] {
            let said = ran(calls).expect_err("the class path has no pkg.Part");
            assert!(said.contains("needs the class pkg.Part"), "{said}");
        }

        // With the class there, a failure is the program's own: its initializer divides by zero, and each later use of it throws a
        // NoClassDefFoundError as well.
        let mut part = ClassWriter::new("pkg/Part");
        let mut initializer = CodeBuilder::new();
        initializer.iconst(0);
        initializer.op(0x59);
        initializer.op(0x6c);
        initializer.op(0x57);
        initializer.return_(None);
        part.methods.push(MethodWriter { access: flags::STATIC, name: "<clinit>".into(), descriptor: "()V".into(), code: Some(initializer) });
        std::fs::write(classes.join("pkg/Part.class"), part.to_bytes()).unwrap();
        for calls in [&direct[..], &[]] {
            assert_eq!(ran(calls).unwrap().check, Check::Refuted);
        }
        let later = ran(&direct).unwrap().calls.remove(0);
        assert_eq!(later.thrown.as_deref(), Some("java/lang/NoClassDefFoundError"), "{later:?}");
        std::fs::write(classes.join("pkg/Part.class"), ClassWriter::new("pkg/Part").to_bytes()).unwrap();
        assert_eq!(ran(&direct).unwrap().check, Check::Holds);
    }

    #[test]
    fn direct_boolean_replay_rejects_stdout_noise_exceptions_and_invalid_members() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        let classes = dir.path().join("classes");
        std::fs::create_dir(&classes).unwrap();

        // 1. Noisy predicate writing "true" to System.out before returning true -> must fail readback!
        let mut noisy = ClassWriter::new("Noisy");
        let mut ncode = CodeBuilder::new();
        ncode.max_locals = 1;
        let sys_out = noisy.pool.field_ref("java/lang/System", "out", "Ljava/io/PrintStream;");
        ncode.op_u16(0xb2, sys_out);
        let s = noisy.pool.string("true");
        ncode.ldc(s);
        let println = noisy.pool.method_ref("java/io/PrintStream", "println", "(Ljava/lang/String;)V");
        ncode.op_u16(0xb6, println);
        ncode.iconst(1);
        ncode.return_(Some(Kind::Int));
        noisy.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "pred".into(),
            descriptor: "(I)Z".into(),
            code: Some(ncode),
        });
        // Also an (I)I method on Noisy to verify descriptor refusal.
        let mut int_code = CodeBuilder::new();
        int_code.max_locals = 1;
        int_code.iconst(1);
        int_code.return_(Some(Kind::Int));
        noisy.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "notBool".into(),
            descriptor: "(I)I".into(),
            code: Some(int_code),
        });
        std::fs::write(classes.join("Noisy.class"), noisy.to_bytes()).unwrap();

        let (nreplay, ncode_exit) = replay_predicate(std::slice::from_ref(&classes), &[], "Noisy#pred(int)", &[0], None).unwrap();
        assert_eq!(ncode_exit, 1);
        assert_eq!(nreplay.status, "failed");
        assert_eq!(nreplay.calls[0].status, "failed");
        assert_eq!(nreplay.calls[0].returned, None);
        assert!(nreplay.calls[0].problem.as_deref().unwrap_or_default().contains("unexpected stdout"));

        // 2. Throwing predicate -> status "threw", returned None, exit 1.
        let mut thrower = ClassWriter::new("Thrower");
        let mut tcode = CodeBuilder::new();
        tcode.max_locals = 1;
        let iae = thrower.pool.class("java/lang/IllegalArgumentException");
        let init = thrower.pool.method_ref("java/lang/IllegalArgumentException", "<init>", "(Ljava/lang/String;)V");
        let msg = thrower.pool.string("bad selector");
        tcode.op_u16(0xbb, iae);
        tcode.op(0x59);
        tcode.ldc(msg);
        tcode.op_u16(0xb7, init);
        tcode.op(0xbf); // athrow
        thrower.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "pred".into(),
            descriptor: "(I)Z".into(),
            code: Some(tcode),
        });
        std::fs::write(classes.join("Thrower.class"), thrower.to_bytes()).unwrap();

        let (treplay, texit) = replay_predicate(std::slice::from_ref(&classes), &[], "Thrower#pred(int)", &[7], None).unwrap();
        assert_eq!(texit, 1);
        assert_eq!(treplay.status, "failed");
        assert_eq!(treplay.calls[0].status, "threw");
        assert_eq!(treplay.calls[0].returned, None);
        assert_eq!(
            treplay.calls[0].exception.as_ref().unwrap(),
            &PredicateException {
                class: "java.lang.IllegalArgumentException".into(),
                message: Some("bad selector".into()),
            }
        );

        // 3. Missing class, missing member, and non-(I)Z member are refused before launch.
        assert!(replay_predicate(std::slice::from_ref(&classes), &[], "Missing#pred(int)", &[0], None).is_err());
        assert!(replay_predicate(std::slice::from_ref(&classes), &[], "Noisy#absent(int)", &[0], None).is_err());
        assert!(replay_predicate(std::slice::from_ref(&classes), &[], "Noisy#notBool(int)", &[0], None).is_err());
        assert!(replay_predicate(std::slice::from_ref(&classes), &[], "Noisy#pred(I)I", &[0], None).is_err());

        let work = dir.path().join("existing");
        let previous = work.join("call-0/keep");
        std::fs::create_dir_all(previous.parent().unwrap()).unwrap();
        std::fs::write(&previous, "prior evidence").unwrap();
        let (conflict, code) = replay_predicate(&[classes], &[], "Noisy#pred(int)", &[0], Some(&work)).unwrap();
        assert_eq!(code, 1);
        assert!(conflict.problem.unwrap().contains("fresh replay directory"));
        assert_eq!(std::fs::read_to_string(previous).unwrap(), "prior evidence");
    }
}
