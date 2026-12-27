//! Direct real-JVM routing regression for `reuse::footprint::adapters` (Q144).
//!
//! Invokes the production `reuse::footprint::adapters` bytecode generator directly for the
//! package-visible, non-overridden `a.Rates#fee(I)J` shape (`base:J`, `tiers:[I`, bound 8) across
//! both `before` (`before/a/...`) and `after` (`a/...`) package and field layouts, and runs the
//! exact emitted `$Call` adapter bytes unmodified under `java -Xverify:all` without opening
//! (`relocate::opened`) or rewriting any class.
//!
//! The synthetic shared lifted target (`a/Rates$Footprint$fee.fee(IJ[I)J`) and each version's own
//! original helper body (`before/a/Rates.fee(I)J` and `a/Rates.fee(I)J`) record non-mutating
//! call observations in `obs.RouteLog` and return deliberately distinct 64-bit `long` results.
//! These distinct targets verify adapter branch selection, receiver/array reference identity
//! (including replacement by a distinct array instance with equal elements), argument order,
//! two-slot `long` forwarding (including zero-low-word and high-word-only changes that expose
//! 32-bit truncation), null-receiver `NullPointerException` before any target runs, and live
//! re-reads after mutating the same receiver's scalar field, writing through an array alias, and
//! replacing the array across the bound in both directions.
//!
//! **Explicit scope boundary (missing connection to real rewritten callers):**
//! Because the three targets are deliberately distinct and invoked directly through the generated
//! `$Call` adapters, this test establishes adapter bytecode routing and argument forwarding on a
//! real JVM only. It does *not* verify that caller-site substitution (`shared::substitute`)
//! rewrites caller call sites to `$Call.before` / `$Call.after` or keys the proof cache, does *not*
//! prove helper equivalence (`footprint::footprint` / `footprint::lift` / `reuse::summarize`), and
//! excludes checker-only `private` helpers (`invokespecial` across classes).

use std::collections::BTreeMap;
use std::fs::File;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::{Duration, Instant};

use jvmcontract::classfile::writer::{ClassWriter, CodeBuilder, MethodWriter};
use jvmcontract::classfile::{flags, ClassFile, Insn, Kind, MemberRef, Type};
use jvmcontract::digest::sha256_hex;
use jvmcontract::reuse::footprint::{self, FieldRead};
use jvmcontract::spec::Part;

const BASE_64_MIXED: i64 = 0x0123_4567_89AB_CDEF;
const BASE_64_HIGH_ONLY: i64 = 0x0000_0005_0000_0000; // low 32 bits == 0: 32-bit truncation collapses to 0
const BASE_64_HIGH_SWAP_A: i64 = 0x0000_0005_89AB_CDEF;
const BASE_64_HIGH_SWAP_B: i64 = 0x0000_0009_89AB_CDEF; // identical low 32 bits to A; only high 32-bit word differs
const BASE_64_NEG: i64 = -0x0007_6543_210F_EDCB;
const BASE_64_ALT_OUT: i64 = 0x0000_0009_0000_0007;
const BASE_64_ALT_IN: i64 = 0x0042_0000_0000_0001;

fn tmp(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_TARGET_TMPDIR"))
        .join("summary-adapter-routes")
        .join(name)
}

fn write_file(path: &Path, bytes: impl AsRef<[u8]>) {
    std::fs::create_dir_all(path.parent().expect("file has parent")).unwrap();
    std::fs::write(path, bytes).unwrap();
}

fn compile_java(out_dir: &Path, cp: Option<&str>, sources: &[(&str, &str)], src_dir: &Path) {
    let _ = std::fs::remove_dir_all(src_dir);
    let _ = std::fs::remove_dir_all(out_dir);
    std::fs::create_dir_all(out_dir).unwrap();
    let mut paths = Vec::new();
    for (rel, code) in sources {
        let p = src_dir.join(rel);
        write_file(&p, code.as_bytes());
        paths.push(p);
    }
    let mut cmd = Command::new("javac");
    cmd.args(["-proc:none", "-parameters", "-g", "-nowarn"]);
    if let Some(classpath) = cp {
        cmd.args(["-cp", classpath]);
    }
    let out = cmd
        .arg("-d")
        .arg(out_dir)
        .args(&paths)
        .output()
        .expect("summary_adapter_routes requires javac");
    assert!(
        out.status.success(),
        "javac failed:\nstdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&out.stdout),
        String::from_utf8_lossy(&out.stderr)
    );
}

#[derive(Debug)]
enum ProcessRun {
    Completed {
        code: Option<i32>,
        stdout: String,
        stderr: String,
    },
    TimedOut {
        elapsed_ms: u128,
        stderr: String,
    },
}

/// File-backed bounded process runner so arbitrarily verbose JVM stdout/stderr (e.g. `-Xlog:class+load`)
/// can never fill an OS pipe buffer and block against `try_wait()`.
fn run_bounded(mut cmd: Command, io_dir: &Path, timeout: Duration) -> ProcessRun {
    static RUN_SEQ: AtomicUsize = AtomicUsize::new(0);
    let seq = RUN_SEQ.fetch_add(1, Ordering::Relaxed);
    std::fs::create_dir_all(io_dir).unwrap();
    let out_path = io_dir.join(format!("run-{seq}.stdout"));
    let err_path = io_dir.join(format!("run-{seq}.stderr"));
    let out_file = File::create(&out_path).expect("create stdout capture file");
    let err_file = File::create(&err_path).expect("create stderr capture file");

    cmd.stdout(Stdio::from(out_file)).stderr(Stdio::from(err_file));
    let mut child = cmd.spawn().expect("failed to spawn child process");
    let start = Instant::now();
    loop {
        if let Some(status) = child.try_wait().expect("try_wait failed") {
            let stdout = String::from_utf8_lossy(&std::fs::read(&out_path).unwrap_or_default()).into_owned();
            let stderr = String::from_utf8_lossy(&std::fs::read(&err_path).unwrap_or_default()).into_owned();
            return ProcessRun::Completed {
                code: status.code(),
                stdout,
                stderr,
            };
        }
        if start.elapsed() >= timeout {
            let _ = child.kill();
            let _ = child.wait();
            let stderr = String::from_utf8_lossy(&std::fs::read(&err_path).unwrap_or_default()).into_owned();
            return ProcessRun::TimedOut {
                elapsed_ms: start.elapsed().as_millis(),
                stderr,
            };
        }
        std::thread::sleep(Duration::from_millis(5));
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Version {
    Before,
    After,
}

impl Version {
    fn as_str(self) -> &'static str {
        match self {
            Version::Before => "before",
            Version::After => "after",
        }
    }

    fn adapter_top_frame(self) -> &'static str {
        match self {
            Version::Before => "before.a.Rates$Footprint$fee$Call.before",
            Version::After => "a.Rates$Footprint$fee$Call.after",
        }
    }

    fn own_body_branch(self) -> &'static str {
        match self {
            Version::Before => "BEFORE_BODY",
            Version::After => "AFTER_BODY",
        }
    }
}

#[derive(Debug, Clone)]
struct CaseSpec {
    id: &'static str,
    null_receiver: bool,
    same_persistent_receiver: bool,
    base: i64,
    tiers: Option<Vec<i32>>,
    lines: i32,
}

#[derive(Debug, Clone, PartialEq, Eq)]
enum PredictedCall {
    NullReceiverNpe {
        top_frame: &'static str,
    },
    Returned {
        branch: &'static str,
        value: i64,
        lines: i32,
        base: i64,
        tiers_len: i32, // -1 for null array
    },
}

fn weighted_sum(tiers: Option<&[i32]>) -> i64 {
    let Some(arr) = tiers else { return 0 };
    let mut sum = 0i64;
    for (i, &v) in arr.iter().enumerate() {
        let idx = (i as i64).wrapping_add(1);
        sum = sum.wrapping_add(idx.wrapping_mul(i64::from(v)));
    }
    sum
}

/// Independent pure-Rust specification of the bound-8 adapter contract (uses zero generator code).
fn predict_bound8(version: Version, spec: &CaseSpec) -> PredictedCall {
    if spec.null_receiver {
        return PredictedCall::NullReceiverNpe {
            top_frame: version.adapter_top_frame(),
        };
    }
    let tiers_slice = spec.tiers.as_deref();
    let in_domain = tiers_slice.is_some_and(|arr| arr.len() <= 8);
    if in_domain {
        let arr = tiers_slice.unwrap();
        let len_term = (arr.len() as i64).wrapping_mul(10_007);
        let value = 0x1100_0000_0000_0000_i64
            .wrapping_add(spec.base.wrapping_mul(3))
            .wrapping_add(i64::from(spec.lines).wrapping_mul(1_000_003))
            .wrapping_add(len_term)
            .wrapping_add(weighted_sum(Some(arr)));
        PredictedCall::Returned {
            branch: "LIFT",
            value,
            lines: spec.lines,
            base: spec.base,
            tiers_len: arr.len() as i32,
        }
    } else {
        let (tag, base_mul, lines_mul, len_term) = match version {
            Version::Before => (
                0x2200_0000_0000_0000_i64,
                5_i64,
                1_000_033_i64,
                tiers_slice.map_or(-99_991_i64, |a| (a.len() as i64).wrapping_mul(10_009)),
            ),
            Version::After => (
                0x3300_0000_0000_0000_i64,
                7_i64,
                1_000_037_i64,
                tiers_slice.map_or(-199_999_i64, |a| (a.len() as i64).wrapping_mul(10_037)),
            ),
        };
        let value = tag
            .wrapping_add(spec.base.wrapping_mul(base_mul))
            .wrapping_add(i64::from(spec.lines).wrapping_mul(lines_mul))
            .wrapping_add(len_term)
            .wrapping_add(weighted_sum(tiers_slice));
        PredictedCall::Returned {
            branch: version.own_body_branch(),
            value,
            lines: spec.lines,
            base: spec.base,
            tiers_len: tiers_slice.map_or(-1, |a| a.len() as i32),
        }
    }
}

fn expected_cases() -> Vec<CaseSpec> {
    vec![
        // 1. Fresh-receiver cases covering null receiver, null array, lengths 0, 1, 4 (high-only 64-bit long), 7, 8, 9, 10.
        CaseSpec {
            id: "fresh:null_receiver",
            null_receiver: true,
            same_persistent_receiver: false,
            base: 0,
            tiers: None,
            lines: 3,
        },
        CaseSpec {
            id: "fresh:null_array",
            null_receiver: false,
            same_persistent_receiver: false,
            base: BASE_64_MIXED,
            tiers: None,
            lines: 3,
        },
        CaseSpec {
            id: "fresh:len0",
            null_receiver: false,
            same_persistent_receiver: false,
            base: BASE_64_MIXED,
            tiers: Some(vec![]),
            lines: 0,
        },
        CaseSpec {
            id: "fresh:len1",
            null_receiver: false,
            same_persistent_receiver: false,
            base: BASE_64_MIXED,
            tiers: Some(vec![40]),
            lines: 1,
        },
        CaseSpec {
            id: "fresh:len4_high_word_long",
            null_receiver: false,
            same_persistent_receiver: false,
            base: BASE_64_HIGH_ONLY,
            tiers: Some(vec![10, -20, 35, 7]),
            lines: 3,
        },
        CaseSpec {
            id: "fresh:len7",
            null_receiver: false,
            same_persistent_receiver: false,
            base: BASE_64_MIXED,
            tiers: Some(vec![3, 1, 4, 1, 5, 9, 2]),
            lines: -5,
        },
        CaseSpec {
            id: "fresh:len8",
            null_receiver: false,
            same_persistent_receiver: false,
            base: BASE_64_MIXED,
            tiers: Some(vec![11, 22, -33, 44, 55, -66, 77, 88]),
            lines: 8,
        },
        CaseSpec {
            id: "fresh:len9",
            null_receiver: false,
            same_persistent_receiver: false,
            base: BASE_64_MIXED,
            tiers: Some(vec![1, 2, 3, 4, 5, 6, 7, 8, 9]),
            lines: 6,
        },
        CaseSpec {
            id: "fresh:len10",
            null_receiver: false,
            same_persistent_receiver: false,
            base: BASE_64_MIXED,
            tiers: Some(vec![10, 20, 30, 40, 50, 60, 70, 80, 90, 100]),
            lines: 9,
        },
        // 2. Stateful mutations on ONE persistent receiver per version:
        //    scalar base update (including high-word-only change with identical low 32 bits),
        //    alias element write, equal-valued distinct-array replacement, and array replacement
        //    across bound 8 in both directions.
        CaseSpec {
            id: "mut0_init_len4",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_HIGH_SWAP_A,
            tiers: Some(vec![5, 10, 15, 20]),
            lines: 2,
        },
        CaseSpec {
            id: "mut1_high_word_only_base_change",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_HIGH_SWAP_B,
            tiers: Some(vec![5, 10, 15, 20]),
            lines: 2,
        },
        CaseSpec {
            id: "mut1b_neg64_base_change",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_NEG,
            tiers: Some(vec![5, 10, 15, 20]),
            lines: 2,
        },
        CaseSpec {
            id: "mut2_alias_write_in_domain",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_NEG,
            tiers: Some(vec![5, 10, -777, 20]),
            lines: 4,
        },
        CaseSpec {
            id: "mut2b_equal_valued_new_array_identity",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_NEG,
            tiers: Some(vec![5, 10, -777, 20]),
            lines: 4,
        },
        CaseSpec {
            id: "mut3_cross_up_to_len9",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_NEG,
            tiers: Some(vec![2, 4, 6, 8, 10, 12, 14, 16, 18]),
            lines: 5,
        },
        CaseSpec {
            id: "mut4_alias_and_base_at_len9",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_ALT_OUT,
            tiers: Some(vec![2, 4, 6, 8, 10, 12, 14, 16, 999]),
            lines: 9,
        },
        CaseSpec {
            id: "mut5_cross_up_to_len10",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_ALT_OUT,
            tiers: Some(vec![1, 3, 5, 7, 9, 11, 13, 15, 17, 19]),
            lines: 7,
        },
        CaseSpec {
            id: "mut6_cross_down_to_len8",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_ALT_OUT,
            tiers: Some(vec![100, 200, 300, 400, 500, 600, 700, 800]),
            lines: 8,
        },
        CaseSpec {
            id: "mut7_alias_and_base_at_len8",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_ALT_IN,
            tiers: Some(vec![100, 200, 300, 400, 500, 600, 700, -321]),
            lines: 8,
        },
        CaseSpec {
            id: "mut8_replace_with_null",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_ALT_IN,
            tiers: None,
            lines: 1,
        },
        CaseSpec {
            id: "mut9_null_to_empty_len0",
            null_receiver: false,
            same_persistent_receiver: true,
            base: BASE_64_ALT_IN,
            tiers: Some(vec![]),
            lines: 0,
        },
    ]
}

#[derive(Debug, PartialEq, Eq)]
enum SuiteOutcome {
    Matched {
        jdk: String,
        loaded_classes: BTreeMap<String, String>,
        rows: Vec<String>,
    },
    SemanticMismatch {
        first_case: String,
        first_reason: String,
        mismatch_cases: Vec<String>,
    },
    Inconclusive {
        kind: &'static str,
        detail: String,
    },
}

fn evaluate_process_run(run: ProcessRun) -> SuiteOutcome {
    let (code, stdout, stderr) = match run {
        ProcessRun::TimedOut { elapsed_ms, stderr } => {
            return SuiteOutcome::Inconclusive {
                kind: "timeout",
                detail: format!("JVM routing harness timed out after {elapsed_ms} ms; stderr={stderr}"),
            };
        }
        ProcessRun::Completed {
            code,
            stdout,
            stderr,
        } => (code, stdout, stderr),
    };
    if code != Some(0) {
        return SuiteOutcome::Inconclusive {
            kind: "class_loading_or_harness_error",
            detail: format!("exit={code:?}; stderr={stderr}; stdout={stdout}"),
        };
    }

    let mut jdk = String::new();
    let mut loaded_classes = BTreeMap::new();
    let mut observed_cases: Vec<Vec<&str>> = Vec::new();
    let mut raw_rows = Vec::new();

    for line in stdout.lines() {
        let cols: Vec<&str> = line.split('\t').collect();
        match cols.first().copied() {
            Some("JDK") if cols.len() == 6 => {
                jdk = format!(
                    "java.version={} runtime={} vm={} vendor={} home={}",
                    cols[1], cols[2], cols[3], cols[4], cols[5]
                );
            }
            Some("CLASS") if cols.len() == 3 => {
                loaded_classes.insert(cols[1].to_string(), cols[2].to_string());
            }
            Some("CASE") if cols.len() == 14 => {
                raw_rows.push(line.to_string());
                observed_cases.push(cols);
            }
            _ => {
                return SuiteOutcome::Inconclusive {
                    kind: "malformed_harness_output",
                    detail: format!("unexpected line: {line}"),
                };
            }
        }
    }

    let specs = expected_cases();
    let expected_total = specs.len() * 2;
    if jdk.is_empty() || loaded_classes.len() != 6 || observed_cases.len() != expected_total {
        return SuiteOutcome::Inconclusive {
            kind: "incomplete_harness_output",
            detail: format!(
                "jdk_empty={}, classes={}, rows={} (expected {})",
                jdk.is_empty(),
                loaded_classes.len(),
                observed_cases.len(),
                expected_total
            ),
        };
    }

    let mut mismatch_cases = Vec::new();
    let mut first_reason = String::new();
    let mut idx = 0usize;

    for version in [Version::Before, Version::After] {
        for spec in &specs {
            let cols = &observed_cases[idx];
            idx += 1;
            let key = format!("{}:{}", version.as_str(), spec.id);
            if cols[1] != version.as_str() || cols[2] != spec.id {
                return SuiteOutcome::Inconclusive {
                    kind: "case_order_mismatch",
                    detail: format!("expected {key}, got {}:{}", cols[1], cols[2]),
                };
            }
            let outcome = cols[3];
            let branch = cols[4];
            let call_count: i32 = cols[5].parse().unwrap();
            let detail_or_val = cols[6];
            let logged_lines: i32 = cols[7].parse().unwrap();
            let logged_base: i64 = cols[8].parse().unwrap();
            let logged_len: i32 = cols[9].parse().unwrap();
            let recv_id_ok = cols[10] == "true";
            let arr_id_ok = cols[11] == "true";
            let unmutated = cols[12] == "true";
            let same_persist = cols[13] == "true";

            let predicted = predict_bound8(version, spec);
            let mut row_problem: Option<String> = None;

            if !unmutated {
                row_problem = Some("tested receiver or array was mutated during observation".into());
            } else if spec.same_persistent_receiver && !same_persist {
                row_problem = Some("mutation step did not run on the persistent receiver instance".into());
            } else {
                match predicted {
                    PredictedCall::NullReceiverNpe { top_frame } => {
                        if outcome != "NPE"
                            || call_count != 0
                            || branch != "NONE"
                            || detail_or_val != top_frame
                            || !recv_id_ok
                            || !arr_id_ok
                        {
                            row_problem = Some(format!(
                                "expected NPE at {top_frame} with 0 target calls, got outcome={outcome} branch={branch} count={call_count} frame={detail_or_val}"
                            ));
                        }
                    }
                    PredictedCall::Returned {
                        branch: exp_branch,
                        value: exp_val,
                        lines: exp_lines,
                        base: exp_base,
                        tiers_len: exp_len,
                    } => {
                        let got_val = detail_or_val.parse::<i64>().ok();
                        if outcome != "RET"
                            || branch != exp_branch
                            || call_count != 1
                            || got_val != Some(exp_val)
                            || logged_lines != exp_lines
                            || logged_base != exp_base
                            || logged_len != exp_len
                            || !recv_id_ok
                            || !arr_id_ok
                        {
                            row_problem = Some(format!(
                                "expected branch={exp_branch} val={exp_val} lines={exp_lines} base={exp_base} len={exp_len} id_ok=true, got outcome={outcome} branch={branch} count={call_count} val={detail_or_val} lines={logged_lines} base={logged_base} len={logged_len} recv_id={recv_id_ok} arr_id={arr_id_ok}"
                            ));
                        }
                    }
                }
            }

            if let Some(why) = row_problem {
                if mismatch_cases.is_empty() {
                    first_reason = why;
                }
                mismatch_cases.push(key);
            }
        }
    }

    if mismatch_cases.is_empty() {
        SuiteOutcome::Matched {
            jdk,
            loaded_classes,
            rows: raw_rows,
        }
    } else {
        let first_case = mismatch_cases[0].clone();
        SuiteOutcome::SemanticMismatch {
            first_case,
            first_reason,
            mismatch_cases,
        }
    }
}

fn evaluate_jvm_run(classpath: &str, io_dir: &Path, timeout: Duration) -> SuiteOutcome {
    let mut cmd = Command::new("java");
    cmd.args([
        "-Xverify:all",
        "-XX:-OmitStackTraceInFastThrow",
        "-cp",
        classpath,
        "drv.RouteDriver",
    ]);
    evaluate_process_run(run_bounded(cmd, io_dir, timeout))
}

/// Disposable control adapter bytes (`before` and `after` `$Call` classes) that always route
/// non-null receivers to their own version's `invokevirtual Rates.fee(I)J` body, ignoring the lift.
fn emit_always_fallback_adapters() -> (Vec<u8>, Vec<u8>) {
    let build_one = |class_name: &str, method_name: &str, receiver_owner: &str| -> Vec<u8> {
        let mut w = ClassWriter::new(class_name);
        let descriptor = format!("(L{receiver_owner};I)J");
        let mut code = CodeBuilder::new();
        code.load(Kind::Ref, 0);
        code.load(Kind::Int, 1);
        let fee_ref = w.pool.method_ref(receiver_owner, "fee", "(I)J");
        code.op_u16(0xb6, fee_ref); // invokevirtual package-visible Rates.fee(I)J
        code.return_(Some(Kind::Long));
        code.max_stack = 2;
        code.max_locals = 2;
        w.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: method_name.into(),
            descriptor,
            code: Some(code),
        });
        w.to_bytes()
    };
    (
        build_one(
            "before/a/Rates$Footprint$fee$Call",
            "before",
            "before/a/Rates",
        ),
        build_one("a/Rates$Footprint$fee$Call", "after", "a/Rates"),
    )
}

fn assert_package_visible_layout(
    class_bytes: &[u8],
    expected_name: &str,
    expected_field_order: &[(&str, &str)],
) {
    let cf = ClassFile::parse(class_bytes).unwrap();
    assert_eq!(cf.name, expected_name);
    let vis_mask = flags::PUBLIC | flags::PROTECTED | flags::PRIVATE;
    let observed_fields: Vec<(&str, &str)> = cf
        .fields
        .iter()
        .map(|f| {
            assert_eq!(
                f.access & vis_mask,
                0,
                "{}.{} must remain package-visible",
                expected_name,
                f.name
            );
            (f.name.as_str(), f.descriptor.as_str())
        })
        .collect();
    assert_eq!(
        observed_fields, expected_field_order,
        "{expected_name} field layout"
    );
    let fee = cf.method("fee", "(I)J").expect("Rates.fee(I)J exists");
    assert_eq!(
        fee.access & (vis_mask | flags::FINAL | flags::STATIC),
        0,
        "{expected_name}.fee(I)J must remain package-visible, virtual, and non-final"
    );
}

fn assert_adapter_uses_virtual_and_static_only(adapter_bytes: &[u8], method_name: &str) {
    let cf = ClassFile::parse(adapter_bytes).unwrap();
    let m = cf
        .methods
        .iter()
        .find(|m| m.name == method_name)
        .expect("adapter method exists");
    let insns = m.code.as_ref().unwrap().instructions().unwrap();
    let mut saw_static = false;
    let mut saw_virtual = false;
    for (_, insn) in &insns {
        match insn {
            Insn::InvokeStatic(_) => saw_static = true,
            Insn::InvokeVirtual(_) => saw_virtual = true,
            Insn::InvokeSpecial(_) => {
                panic!("package-visible helper must not emit checker-only invokespecial")
            }
            _ => {}
        }
    }
    assert!(
        saw_static && saw_virtual,
        "adapter {method_name} must contain both invokestatic (lift) and invokevirtual (body fallback)"
    );
}

const ROUTE_LOG_JAVA: &str = r#"package obs;

public final class RouteLog {
    public static int count;
    public static String branch = "NONE";
    public static Object lastReceiver;
    public static int lastLines;
    public static long lastBase;
    public static int[] lastArray;

    private RouteLog() {}

    public static void reset() {
        count = 0;
        branch = "NONE";
        lastReceiver = null;
        lastLines = 0;
        lastBase = 0L;
        lastArray = null;
    }

    public static void record(String targetBranch, Object receiver, int lines, long base, int[] tiers) {
        count++;
        branch = targetBranch;
        lastReceiver = receiver;
        lastLines = lines;
        lastBase = base;
        lastArray = tiers;
    }

    public static long weightedSum(int[] tiers) {
        if (tiers == null) return 0L;
        long sum = 0L;
        for (int i = 0; i < tiers.length; i++) {
            sum += (long) (i + 1) * (long) tiers[i];
        }
        return sum;
    }

    public static long computeLift(int lines, long base, int[] tiers) {
        long lenTerm = (tiers == null ? -1L : (long) tiers.length) * 10_007L;
        return 0x1100_0000_0000_0000L
                + base * 3L
                + (long) lines * 1_000_003L
                + lenTerm
                + weightedSum(tiers);
    }

    public static long computeBeforeBody(int lines, long base, int[] tiers) {
        long lenTerm = (tiers == null ? -99_991L : (long) tiers.length * 10_009L);
        return 0x2200_0000_0000_0000L
                + base * 5L
                + (long) lines * 1_000_033L
                + lenTerm
                + weightedSum(tiers);
    }

    public static long computeAfterBody(int lines, long base, int[] tiers) {
        long lenTerm = (tiers == null ? -199_999L : (long) tiers.length * 10_037L);
        return 0x3300_0000_0000_0000L
                + base * 7L
                + (long) lines * 1_000_037L
                + lenTerm
                + weightedSum(tiers);
    }
}
"#;

// `before` version in its relocated package `before.a` (`before/a/Rates.class`),
// with package-visible fields in `[tiers, beforeLayoutPad, base]` order and package-visible `fee(I)J`.
const BEFORE_RATES_JAVA: &str = r#"package before.a;

import obs.RouteLog;

public class Rates {
    int[] tiers;
    int beforeLayoutPad;
    long base;

    public Rates(long base, int[] tiers) {
        this.tiers = tiers;
        this.beforeLayoutPad = 17;
        this.base = base;
    }

    public void setBase(long base) { this.base = base; }
    public void setTiers(int[] tiers) { this.tiers = tiers; }
    public long readBase() { return this.base; }
    public int[] readTiers() { return this.tiers; }

    long fee(int lines) {
        RouteLog.record("BEFORE_BODY", this, lines, this.base, this.tiers);
        return RouteLog.computeBeforeBody(lines, this.base, this.tiers);
    }
}
"#;

// `after` version in `package a;` (`a/Rates.class`), with package-visible fields in
// `[base, afterLayoutPad, tiers]` order and package-visible `fee(I)J`.
const AFTER_RATES_JAVA: &str = r#"package a;

import obs.RouteLog;

public class Rates {
    long base;
    long afterLayoutPad;
    int[] tiers;

    public Rates(long base, int[] tiers) {
        this.base = base;
        this.afterLayoutPad = 29L;
        this.tiers = tiers;
    }

    public void setBase(long base) { this.base = base; }
    public void setTiers(int[] tiers) { this.tiers = tiers; }
    public long readBase() { return this.base; }
    public int[] readTiers() { return this.tiers; }

    long fee(int lines) {
        RouteLog.record("AFTER_BODY", this, lines, this.base, this.tiers);
        return RouteLog.computeAfterBody(lines, this.base, this.tiers);
    }
}
"#;

// Shared lifted target (`a/Rates$Footprint$fee.fee(IJ[I)J`), matching `footprint::lift` signature order:
// helper params `(int lines)`, then sorted footprint fields `(long base, int[] tiers)`.
const LIFTED_FEE_JAVA: &str = r#"package a;

import obs.RouteLog;

public final class Rates$Footprint$fee {
    private Rates$Footprint$fee() {}

    public static long fee(int lines, long base, int[] tiers) {
        RouteLog.record("LIFT", null, lines, base, tiers);
        return RouteLog.computeLift(lines, base, tiers);
    }
}
"#;

const ROUTE_DRIVER_JAVA: &str = r#"package drv;

import java.io.InputStream;
import java.security.MessageDigest;
import java.util.Arrays;
import obs.RouteLog;

public final class RouteDriver {
    private static final long BASE_64_MIXED = 0x0123456789ABCDEFL;
    private static final long BASE_64_HIGH_ONLY = 0x0000000500000000L;
    private static final long BASE_64_HIGH_SWAP_A = 0x0000000589ABCDEFL;
    private static final long BASE_64_HIGH_SWAP_B = 0x0000000989ABCDEFL;
    private static final long BASE_64_NEG = -0x00076543210FEDCBL;
    private static final long BASE_64_ALT_OUT = 0x0000000900000007L;
    private static final long BASE_64_ALT_IN = 0x0042000000000001L;

    private RouteDriver() {}

    private static String sha256Loaded(Class<?> cls) throws Exception {
        String resource = "/" + cls.getName().replace('.', '/') + ".class";
        try (InputStream in = cls.getResourceAsStream(resource)) {
            if (in == null) {
                throw new IllegalStateException("missing class resource: " + resource);
            }
            byte[] bytes = in.readAllBytes();
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] digest = md.digest(bytes);
            StringBuilder sb = new StringBuilder(digest.length * 2);
            for (byte b : digest) {
                sb.append(String.format("%02x", b & 0xff));
            }
            return sb.toString();
        }
    }

    private static void runBeforeCase(
            StringBuilder out,
            String caseId,
            before.a.Rates recv,
            before.a.Rates persistent,
            int lines) {
        long preBase = recv == null ? 0L : recv.readBase();
        int[] preArr = recv == null ? null : recv.readTiers();
        int[] snap = preArr == null ? null : preArr.clone();
        RouteLog.reset();
        String outcome;
        String detail;
        try {
            long val = before.a.Rates$Footprint$fee$Call.before(recv, lines);
            outcome = "RET";
            detail = Long.toString(val);
        } catch (NullPointerException npe) {
            outcome = "NPE";
            StackTraceElement top = npe.getStackTrace()[0];
            detail = top.getClassName() + "." + top.getMethodName();
        }
        boolean recvIdOk = "LIFT".equals(RouteLog.branch) || "NONE".equals(RouteLog.branch)
                ? RouteLog.lastReceiver == null
                : RouteLog.lastReceiver == recv;
        boolean arrIdOk = "NONE".equals(RouteLog.branch)
                ? RouteLog.lastArray == null
                : RouteLog.lastArray == preArr;
        boolean unmutated = recv == null
                || (recv.readBase() == preBase
                        && recv.readTiers() == preArr
                        && Arrays.equals(recv.readTiers(), snap));
        boolean samePersist = persistent != null && recv == persistent;
        int loggedLen = RouteLog.lastArray == null ? -1 : RouteLog.lastArray.length;
        out.append("CASE\tbefore\t").append(caseId)
                .append('\t').append(outcome)
                .append('\t').append(RouteLog.branch)
                .append('\t').append(RouteLog.count)
                .append('\t').append(detail)
                .append('\t').append(RouteLog.lastLines)
                .append('\t').append(RouteLog.lastBase)
                .append('\t').append(loggedLen)
                .append('\t').append(recvIdOk)
                .append('\t').append(arrIdOk)
                .append('\t').append(unmutated)
                .append('\t').append(samePersist)
                .append('\n');
    }

    private static void runAfterCase(
            StringBuilder out,
            String caseId,
            a.Rates recv,
            a.Rates persistent,
            int lines) {
        long preBase = recv == null ? 0L : recv.readBase();
        int[] preArr = recv == null ? null : recv.readTiers();
        int[] snap = preArr == null ? null : preArr.clone();
        RouteLog.reset();
        String outcome;
        String detail;
        try {
            long val = a.Rates$Footprint$fee$Call.after(recv, lines);
            outcome = "RET";
            detail = Long.toString(val);
        } catch (NullPointerException npe) {
            outcome = "NPE";
            StackTraceElement top = npe.getStackTrace()[0];
            detail = top.getClassName() + "." + top.getMethodName();
        }
        boolean recvIdOk = "LIFT".equals(RouteLog.branch) || "NONE".equals(RouteLog.branch)
                ? RouteLog.lastReceiver == null
                : RouteLog.lastReceiver == recv;
        boolean arrIdOk = "NONE".equals(RouteLog.branch)
                ? RouteLog.lastArray == null
                : RouteLog.lastArray == preArr;
        boolean unmutated = recv == null
                || (recv.readBase() == preBase
                        && recv.readTiers() == preArr
                        && Arrays.equals(recv.readTiers(), snap));
        boolean samePersist = persistent != null && recv == persistent;
        int loggedLen = RouteLog.lastArray == null ? -1 : RouteLog.lastArray.length;
        out.append("CASE\tafter\t").append(caseId)
                .append('\t').append(outcome)
                .append('\t').append(RouteLog.branch)
                .append('\t').append(RouteLog.count)
                .append('\t').append(detail)
                .append('\t').append(RouteLog.lastLines)
                .append('\t').append(RouteLog.lastBase)
                .append('\t').append(loggedLen)
                .append('\t').append(recvIdOk)
                .append('\t').append(arrIdOk)
                .append('\t').append(unmutated)
                .append('\t').append(samePersist)
                .append('\n');
    }

    public static void main(String[] args) throws Exception {
        StringBuilder out = new StringBuilder();
        out.append("JDK\t")
                .append(System.getProperty("java.version")).append('\t')
                .append(System.getProperty("java.runtime.version")).append('\t')
                .append(System.getProperty("java.vm.name")).append('\t')
                .append(System.getProperty("java.vendor")).append('\t')
                .append(System.getProperty("java.home")).append('\n');

        Class<?>[] tracked = new Class<?>[] {
            RouteLog.class,
            before.a.Rates.class,
            a.Rates.class,
            a.Rates$Footprint$fee.class,
            before.a.Rates$Footprint$fee$Call.class,
            a.Rates$Footprint$fee$Call.class
        };
        for (Class<?> c : tracked) {
            out.append("CLASS\t").append(c.getName()).append('\t').append(sha256Loaded(c)).append('\n');
        }

        // --- Version 1: before (package before.a) ---
        runBeforeCase(out, "fresh:null_receiver", null, null, 3);
        runBeforeCase(out, "fresh:null_array", new before.a.Rates(BASE_64_MIXED, null), null, 3);
        runBeforeCase(out, "fresh:len0", new before.a.Rates(BASE_64_MIXED, new int[] {}), null, 0);
        runBeforeCase(out, "fresh:len1", new before.a.Rates(BASE_64_MIXED, new int[] {40}), null, 1);
        runBeforeCase(out, "fresh:len4_high_word_long", new before.a.Rates(BASE_64_HIGH_ONLY, new int[] {10, -20, 35, 7}), null, 3);
        runBeforeCase(out, "fresh:len7", new before.a.Rates(BASE_64_MIXED, new int[] {3, 1, 4, 1, 5, 9, 2}), null, -5);
        runBeforeCase(out, "fresh:len8", new before.a.Rates(BASE_64_MIXED, new int[] {11, 22, -33, 44, 55, -66, 77, 88}), null, 8);
        runBeforeCase(out, "fresh:len9", new before.a.Rates(BASE_64_MIXED, new int[] {1, 2, 3, 4, 5, 6, 7, 8, 9}), null, 6);
        runBeforeCase(out, "fresh:len10", new before.a.Rates(BASE_64_MIXED, new int[] {10, 20, 30, 40, 50, 60, 70, 80, 90, 100}), null, 9);

        int[] bAlias4 = new int[] {5, 10, 15, 20};
        before.a.Rates bPersist = new before.a.Rates(BASE_64_HIGH_SWAP_A, bAlias4);
        runBeforeCase(out, "mut0_init_len4", bPersist, bPersist, 2);
        bPersist.setBase(BASE_64_HIGH_SWAP_B);
        runBeforeCase(out, "mut1_high_word_only_base_change", bPersist, bPersist, 2);
        bPersist.setBase(BASE_64_NEG);
        runBeforeCase(out, "mut1b_neg64_base_change", bPersist, bPersist, 2);
        bAlias4[2] = -777;
        runBeforeCase(out, "mut2_alias_write_in_domain", bPersist, bPersist, 4);
        int[] bEqualNew4 = new int[] {5, 10, -777, 20};
        if (bEqualNew4 == bAlias4 || !Arrays.equals(bEqualNew4, bAlias4)) {
            throw new IllegalStateException("expected distinct equal-valued array instance");
        }
        bPersist.setTiers(bEqualNew4);
        runBeforeCase(out, "mut2b_equal_valued_new_array_identity", bPersist, bPersist, 4);
        int[] bAlias9 = new int[] {2, 4, 6, 8, 10, 12, 14, 16, 18};
        bPersist.setTiers(bAlias9);
        runBeforeCase(out, "mut3_cross_up_to_len9", bPersist, bPersist, 5);
        bAlias9[8] = 999;
        bPersist.setBase(BASE_64_ALT_OUT);
        runBeforeCase(out, "mut4_alias_and_base_at_len9", bPersist, bPersist, 9);
        int[] bAlias10 = new int[] {1, 3, 5, 7, 9, 11, 13, 15, 17, 19};
        bPersist.setTiers(bAlias10);
        runBeforeCase(out, "mut5_cross_up_to_len10", bPersist, bPersist, 7);
        int[] bAlias8 = new int[] {100, 200, 300, 400, 500, 600, 700, 800};
        bPersist.setTiers(bAlias8);
        runBeforeCase(out, "mut6_cross_down_to_len8", bPersist, bPersist, 8);
        bAlias8[7] = -321;
        bPersist.setBase(BASE_64_ALT_IN);
        runBeforeCase(out, "mut7_alias_and_base_at_len8", bPersist, bPersist, 8);
        bPersist.setTiers(null);
        runBeforeCase(out, "mut8_replace_with_null", bPersist, bPersist, 1);
        bPersist.setTiers(new int[] {});
        runBeforeCase(out, "mut9_null_to_empty_len0", bPersist, bPersist, 0);

        // --- Version 2: after (package a) ---
        runAfterCase(out, "fresh:null_receiver", null, null, 3);
        runAfterCase(out, "fresh:null_array", new a.Rates(BASE_64_MIXED, null), null, 3);
        runAfterCase(out, "fresh:len0", new a.Rates(BASE_64_MIXED, new int[] {}), null, 0);
        runAfterCase(out, "fresh:len1", new a.Rates(BASE_64_MIXED, new int[] {40}), null, 1);
        runAfterCase(out, "fresh:len4_high_word_long", new a.Rates(BASE_64_HIGH_ONLY, new int[] {10, -20, 35, 7}), null, 3);
        runAfterCase(out, "fresh:len7", new a.Rates(BASE_64_MIXED, new int[] {3, 1, 4, 1, 5, 9, 2}), null, -5);
        runAfterCase(out, "fresh:len8", new a.Rates(BASE_64_MIXED, new int[] {11, 22, -33, 44, 55, -66, 77, 88}), null, 8);
        runAfterCase(out, "fresh:len9", new a.Rates(BASE_64_MIXED, new int[] {1, 2, 3, 4, 5, 6, 7, 8, 9}), null, 6);
        runAfterCase(out, "fresh:len10", new a.Rates(BASE_64_MIXED, new int[] {10, 20, 30, 40, 50, 60, 70, 80, 90, 100}), null, 9);

        int[] aAlias4 = new int[] {5, 10, 15, 20};
        a.Rates aPersist = new a.Rates(BASE_64_HIGH_SWAP_A, aAlias4);
        runAfterCase(out, "mut0_init_len4", aPersist, aPersist, 2);
        aPersist.setBase(BASE_64_HIGH_SWAP_B);
        runAfterCase(out, "mut1_high_word_only_base_change", aPersist, aPersist, 2);
        aPersist.setBase(BASE_64_NEG);
        runAfterCase(out, "mut1b_neg64_base_change", aPersist, aPersist, 2);
        aAlias4[2] = -777;
        runAfterCase(out, "mut2_alias_write_in_domain", aPersist, aPersist, 4);
        int[] aEqualNew4 = new int[] {5, 10, -777, 20};
        if (aEqualNew4 == aAlias4 || !Arrays.equals(aEqualNew4, aAlias4)) {
            throw new IllegalStateException("expected distinct equal-valued array instance");
        }
        aPersist.setTiers(aEqualNew4);
        runAfterCase(out, "mut2b_equal_valued_new_array_identity", aPersist, aPersist, 4);
        int[] aAlias9 = new int[] {2, 4, 6, 8, 10, 12, 14, 16, 18};
        aPersist.setTiers(aAlias9);
        runAfterCase(out, "mut3_cross_up_to_len9", aPersist, aPersist, 5);
        aAlias9[8] = 999;
        aPersist.setBase(BASE_64_ALT_OUT);
        runAfterCase(out, "mut4_alias_and_base_at_len9", aPersist, aPersist, 9);
        int[] aAlias10 = new int[] {1, 3, 5, 7, 9, 11, 13, 15, 17, 19};
        aPersist.setTiers(aAlias10);
        runAfterCase(out, "mut5_cross_up_to_len10", aPersist, aPersist, 7);
        int[] aAlias8 = new int[] {100, 200, 300, 400, 500, 600, 700, 800};
        aPersist.setTiers(aAlias8);
        runAfterCase(out, "mut6_cross_down_to_len8", aPersist, aPersist, 8);
        aAlias8[7] = -321;
        aPersist.setBase(BASE_64_ALT_IN);
        runAfterCase(out, "mut7_alias_and_base_at_len8", aPersist, aPersist, 8);
        aPersist.setTiers(null);
        runAfterCase(out, "mut8_replace_with_null", aPersist, aPersist, 1);
        aPersist.setTiers(new int[] {});
        runAfterCase(out, "mut9_null_to_empty_len0", aPersist, aPersist, 0);

        System.out.print(out);
    }
}
"#;

#[test]
fn generated_array_adapters_route_to_the_lift_within_bound_eight_and_each_versions_body_outside_it_on_the_jvm() {
    jvmcontract::tool_tier!();

    let helper = MemberRef::new("a/Rates", "fee", "(I)J");
    let params = [Type::Int];
    let result = Type::Long;
    let fields = [
        FieldRead {
            name: "base".into(),
            descriptor: "J".into(),
            declared_by: "a/Rates".into(),
        },
        FieldRead {
            name: "tiers".into(),
            descriptor: "[I".into(),
            declared_by: "a/Rates".into(),
        },
    ];
    let lifted = MemberRef::new("a/Rates$Footprint$fee", "fee", "(IJ[I)J");

    // 1. Keep generator refusals and process timeouts distinct from semantic failures and linkage errors.
    let refused = footprint::adapters(
        &helper,
        &params,
        &result,
        &[],
        &lifted,
        "before",
        8,
        (false, false),
    )
    .unwrap_err();
    assert_eq!(refused.part, Part::Reuse);
    assert!(
        refused.what.contains("null check"),
        "unexpected refusal: {refused}"
    );
    assert!(matches!(
        evaluate_process_run(ProcessRun::TimedOut {
            elapsed_ms: 10_000,
            stderr: String::new(),
        }),
        SuiteOutcome::Inconclusive {
            kind: "timeout",
            ..
        }
    ));

    // 2. Invoke the production adapter generator directly at bound 8 (and bound 9 for the over-permissive control).
    let bound8 = footprint::adapters(
        &helper,
        &params,
        &result,
        &fields,
        &lifted,
        "before",
        8,
        (false, false),
    )
    .expect("production bound-8 adapters");
    assert_eq!(
        bound8.before,
        MemberRef::new(
            "before/a/Rates$Footprint$fee$Call",
            "before",
            "(Lbefore/a/Rates;I)J"
        )
    );
    assert_eq!(
        bound8.after,
        MemberRef::new("a/Rates$Footprint$fee$Call", "after", "(La/Rates;I)J")
    );
    assert_adapter_uses_virtual_and_static_only(&bound8.before_bytes, "before");
    assert_adapter_uses_virtual_and_static_only(&bound8.after_bytes, "after");

    let bound9 = footprint::adapters(
        &helper,
        &params,
        &result,
        &fields,
        &lifted,
        "before",
        9,
        (false, false),
    )
    .expect("production bound-9 control adapters");

    let root = tmp("run");
    let _ = std::fs::remove_dir_all(&root);
    let io_dir = root.join("io");
    let base_classes = root.join("base-classes");
    let lifted_classes = root.join("lifted-classes");
    let bound8_dir = root.join("adapters-bound8");
    let bound9_dir = root.join("adapters-bound9");
    let fallback_dir = root.join("adapters-always-fallback");

    // 3. Write the exact unmodified adapter bytes emitted by `footprint::adapters` to disk first,
    //    then compile all five Java sources in ONE `javac` invocation so cold execution stays ~2-3s.
    write_file(
        &bound8_dir.join("before/a/Rates$Footprint$fee$Call.class"),
        &bound8.before_bytes,
    );
    write_file(
        &bound8_dir.join("a/Rates$Footprint$fee$Call.class"),
        &bound8.after_bytes,
    );
    write_file(
        &bound9_dir.join("before/a/Rates$Footprint$fee$Call.class"),
        &bound9.before_bytes,
    );
    write_file(
        &bound9_dir.join("a/Rates$Footprint$fee$Call.class"),
        &bound9.after_bytes,
    );
    let (fb_before, fb_after) = emit_always_fallback_adapters();
    write_file(
        &fallback_dir.join("before/a/Rates$Footprint$fee$Call.class"),
        &fb_before,
    );
    write_file(
        &fallback_dir.join("a/Rates$Footprint$fee$Call.class"),
        &fb_after,
    );

    compile_java(
        &base_classes,
        Some(&bound8_dir.to_string_lossy()),
        &[
            ("obs/RouteLog.java", ROUTE_LOG_JAVA),
            ("before/a/Rates.java", BEFORE_RATES_JAVA),
            ("a/Rates.java", AFTER_RATES_JAVA),
            ("a/Rates$Footprint$fee.java", LIFTED_FEE_JAVA),
            ("drv/RouteDriver.java", ROUTE_DRIVER_JAVA),
        ],
        &root.join("src-all"),
    );

    // Move `a/Rates$Footprint$fee.class` into `lifted_classes` so the missing-lift linkage control
    // can omit `lifted_classes` from `-cp` without rebuilding anything.
    let lifted_bytes = std::fs::read(base_classes.join("a/Rates$Footprint$fee.class")).unwrap();
    write_file(&lifted_classes.join("a/Rates$Footprint$fee.class"), &lifted_bytes);
    std::fs::remove_file(base_classes.join("a/Rates$Footprint$fee.class")).unwrap();

    let before_rates_bytes = std::fs::read(base_classes.join("before/a/Rates.class")).unwrap();
    let after_rates_bytes = std::fs::read(base_classes.join("a/Rates.class")).unwrap();
    assert_package_visible_layout(
        &before_rates_bytes,
        "before/a/Rates",
        &[("tiers", "[I"), ("beforeLayoutPad", "I"), ("base", "J")],
    );
    assert_package_visible_layout(
        &after_rates_bytes,
        "a/Rates",
        &[("base", "J"), ("afterLayoutPad", "J"), ("tiers", "[I")],
    );

    // 4. Execute the unmodified bound-8 generated adapters under `java -Xverify:all`.
    let cp_bound8 = format!(
        "{}:{}:{}",
        base_classes.display(),
        lifted_classes.display(),
        bound8_dir.display()
    );
    let primary = evaluate_jvm_run(&cp_bound8, &io_dir, Duration::from_secs(10));
    let SuiteOutcome::Matched {
        jdk,
        loaded_classes,
        rows,
    } = primary
    else {
        panic!("bound-8 production adapters failed routing check: {primary:?}");
    };
    assert_eq!(rows.len(), 42);

    // Verify exact byte-for-byte identity between generator output, disk files, and live JVM loaded bytes.
    let before_call_sha = sha256_hex(&bound8.before_bytes);
    let after_call_sha = sha256_hex(&bound8.after_bytes);
    let before_rates_sha = sha256_hex(&before_rates_bytes);
    let after_rates_sha = sha256_hex(&after_rates_bytes);
    let lifted_sha = sha256_hex(&lifted_bytes);
    let route_log_sha = sha256_hex(&std::fs::read(base_classes.join("obs/RouteLog.class")).unwrap());

    assert_eq!(
        loaded_classes
            .get("before.a.Rates$Footprint$fee$Call")
            .map(String::as_str),
        Some(before_call_sha.as_str()),
        "JVM loaded unmodified before adapter bytes"
    );
    assert_eq!(
        loaded_classes
            .get("a.Rates$Footprint$fee$Call")
            .map(String::as_str),
        Some(after_call_sha.as_str()),
        "JVM loaded unmodified after adapter bytes"
    );
    assert_eq!(
        loaded_classes.get("before.a.Rates").map(String::as_str),
        Some(before_rates_sha.as_str())
    );
    assert_eq!(
        loaded_classes.get("a.Rates").map(String::as_str),
        Some(after_rates_sha.as_str())
    );
    assert_eq!(
        loaded_classes
            .get("a.Rates$Footprint$fee")
            .map(String::as_str),
        Some(lifted_sha.as_str())
    );
    assert_eq!(
        loaded_classes.get("obs.RouteLog").map(String::as_str),
        Some(route_log_sha.as_str())
    );

    // 5. Control A — Over-permissive bound-9 router evaluated against bound-8 predictions:
    //    must fail specifically at `before:fresh:len9` (and differ ONLY on the 6 length-9 rows).
    let cp_bound9 = format!(
        "{}:{}:{}",
        base_classes.display(),
        lifted_classes.display(),
        bound9_dir.display()
    );
    let over_permissive = evaluate_jvm_run(&cp_bound9, &io_dir, Duration::from_secs(10));
    match &over_permissive {
        SuiteOutcome::SemanticMismatch {
            first_case,
            first_reason,
            mismatch_cases,
        } => {
            assert_eq!(first_case, "before:fresh:len9");
            assert!(
                first_reason.contains("expected branch=BEFORE_BODY")
                    && first_reason.contains("branch=LIFT"),
                "unexpected bound-9 failure reason: {first_reason}"
            );
            assert_eq!(
                mismatch_cases,
                &[
                    "before:fresh:len9",
                    "before:mut3_cross_up_to_len9",
                    "before:mut4_alias_and_base_at_len9",
                    "after:fresh:len9",
                    "after:mut3_cross_up_to_len9",
                    "after:mut4_alias_and_base_at_len9",
                ]
            );
        }
        other => panic!("expected SemanticMismatch for bound-9 router, got {other:?}"),
    }

    // 6. Control B — Always-fallback router evaluated against bound-8 predictions:
    //    must fail specifically at `before:fresh:len0` (the first in-domain array call) and differ on all 26 in-domain rows.
    let cp_fallback = format!(
        "{}:{}:{}",
        base_classes.display(),
        lifted_classes.display(),
        fallback_dir.display()
    );
    let always_fallback = evaluate_jvm_run(&cp_fallback, &io_dir, Duration::from_secs(10));
    match &always_fallback {
        SuiteOutcome::SemanticMismatch {
            first_case,
            first_reason,
            mismatch_cases,
        } => {
            assert_eq!(first_case, "before:fresh:len0");
            assert!(
                first_reason.contains("expected branch=LIFT")
                    && first_reason.contains("branch=BEFORE_BODY"),
                "unexpected always-fallback failure reason: {first_reason}"
            );
            let expected_lift_keys: Vec<String> = [Version::Before, Version::After]
                .into_iter()
                .flat_map(|v| {
                    expected_cases().into_iter().filter_map(move |spec| {
                        matches!(
                            predict_bound8(v, &spec),
                            PredictedCall::Returned { branch: "LIFT", .. }
                        )
                        .then(|| format!("{}:{}", v.as_str(), spec.id))
                    })
                })
                .collect();
            assert_eq!(expected_lift_keys.len(), 26, "13 in-domain rows per version");
            assert_eq!(
                mismatch_cases, &expected_lift_keys,
                "always-fallback must mismatch on the exact ordered set of in-domain LIFT rows"
            );
        }
        other => panic!("expected SemanticMismatch for always-fallback router, got {other:?}"),
    }

    // 7. Control C — Class-loading / linkage error (missing lifted target class on classpath)
    //    must be classified as Inconclusive, never as Matched or SemanticMismatch.
    let cp_missing_lift = format!("{}:{}", base_classes.display(), bound8_dir.display());
    let missing_lift = evaluate_jvm_run(&cp_missing_lift, &io_dir, Duration::from_secs(10));
    match &missing_lift {
        SuiteOutcome::Inconclusive { kind, detail } => {
            assert_eq!(*kind, "class_loading_or_harness_error");
            assert!(
                detail.contains("NoClassDefFoundError")
                    || detail.contains("ClassNotFoundException"),
                "expected missing-class linkage diagnostic, got: {detail}"
            );
        }
        other => panic!("expected Inconclusive for missing lifted class, got {other:?}"),
    }

    println!("JDK: {jdk}");
    for (cls, sha) in &loaded_classes {
        println!("CLASS {cls} sha256={sha}");
    }
    println!("BOUND9_CONTROL first=before:fresh:len9 mismatches=6");
    println!("ALWAYS_FALLBACK_CONTROL first=before:fresh:len0 mismatches=26");
    println!("OBSERVED_ROWS ({}):", rows.len());
    for r in &rows {
        println!("  {r}");
    }
    println!(
        "SCOPE_NOTE: Direct JVM adapter routing verified; caller-site substitution (shared::substitute) and summary proof/cache equivalence remain separate checks."
    );
}
