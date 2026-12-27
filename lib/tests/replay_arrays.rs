//! Focused JVM witness replay regression for wide arguments and aliased arrays (Q205).
//!
//! Verifies `jvmcontract::jvm_witness::run` and its generated `WitnessRun` driver on a synthetic
//! `public static` method `WideAliasTarget#step` with descriptor `(J[I[I)I`:
//!
//! - Parameter positions vs. JVM local slots: parameter `0` (`long`) occupies local slots `0` and
//!   `1`, so the two `int[]` array parameters (`1` and `2`) start at JVM local slots `2` and `3`
//!   (`slots = [0, 2, 3]`). `JbmcResult::arguments` translates `raw_same: {3 -> 2}` (slot `3`
//!   aliased to slot `2`) into `Argument::Same(1)` (0-based parameter position `1`), while
//!   `Replayed::arrays_after` reports post-state cells keyed by actual JVM local slots `2` and `3`.
//! - Signed 64-bit `long` arguments such as `+9_007_199_254_740_993` (`2^53 + 1`) and
//!   `-9_007_199_254_740_993` (`-(2^53 + 1)`) lose information both when narrowed to 32-bit `int`
//!   (losing high bits `wide >>> 32`) and when converted through IEEE-754 `double` (rounding to
//!   `±9_007_199_254_740_992`).
//! - Expected outcomes are derived outside `WitnessRun` by compiling and running a standalone
//!   physical Java caller (`PhysicalOracleCaller`) from an independent manifest, allocating
//!   pristine arrays on every invocation, checking the loaded `.class` bytes by SHA-256, and
//!   verifying two repeated direct observations per run, writes through one reference observed via
//!   an alias, normal returns, writes before named exceptions, separate `null` (absent slot) vs.
//!   empty `int[0]` (`present:[]` at slot) contracts, and harness `AssertionError` vs. a direct
//!   call's own `AssertionError` or other exception.
//! - Optional reviewer / maintainer hooks:
//!   - `Q205_EXTRA_TUPLE="wide=-4503599627370497;a=7,11;b=same:1"` runs an additional ad-hoc tuple
//!     through both `PhysicalOracleCaller` and `jvm_witness::run` and prints the JSON comparison.
//!   - `Q205_REPORT_JSON=/path/to/report.json` writes a complete JSON receipt of source/bytecode
//!     digests, tool identities, manifest comparisons, and negative control rejections.
//! - Reopen triggers: edits to `lib/src/jvm_witness.rs`, `lib/src/jbmc.rs`, `lib/src/witness.rs`,
//!   `lib/src/classfile/writer.rs`, or the bound JDK runtime.

use std::collections::BTreeMap;
use std::fmt::Write as _;
use std::path::{Path, PathBuf};
use std::process::Command;

use jvmcontract::classfile::{ClassFile, Type};
use jvmcontract::harness::Layout;
use jvmcontract::interp::Value;
use jvmcontract::jbmc::{Argument, Ending, JbmcResult};
use jvmcontract::jvm_witness::{self, Check, DirectCall, Run};
use jvmcontract::witness;
use jvmcontract::Verdict;
use serde::Serialize;
use serde_json::json;

const WIDE_POS_2POW53_PLUS_1: i64 = 9_007_199_254_740_993; // 2^53 + 1: rounds to 2^53 in f64, truncates to 1 in i32
const WIDE_NEG_2POW53_PLUS_1: i64 = -9_007_199_254_740_993; // -(2^53 + 1): rounds to -2^53 in f64, truncates to -1 in i32
const WIDE_HIGH_EVEN: i64 = 0x5eed_cafe_1234_5678;
const TARGET_CLASS: &str = "WideAliasTarget";
const TARGET_METHOD: &str = "step";
const TARGET_DESCRIPTOR: &str = "(J[I[I)I";
const SLOTS_J_II: [u16; 3] = [0, 2, 3];

const TARGET_JAVA_SOURCE: &str = r#"
public final class WideAliasTarget {
    // Harness `(J[I[I)V`: mutates `a[0]` when non-empty (exposing any leak from harness into direct calls)
    // and throws AssertionError iff `a != null && a == b && (wide & 1L) != 0L`.
    public static void check(long wide, int[] a, int[] b) {
        boolean aliased = (a != null && a == b);
        if (a != null && a.length > 0) {
            a[0] = a[0] ^ 0x5a5a;
        }
        if (aliased && (wide & 1L) != 0L) {
            throw new AssertionError("harness-aliased-odd");
        }
    }

    // Target `(J[I[I)I`: `wide` occupies local slots 0..1; `a` is arg 1 at slot 2; `b` is arg 2 at slot 3.
    public static int step(long wide, int[] a, int[] b) {
        int hi = (int) (wide >>> 32);
        int lo16 = (int) (wide & 0xffffL);
        int f64Delta = (int) (wide - (long) ((double) wide));
        int tag = (hi ^ (lo16 * 31)) + f64Delta * 1000;

        if (a != null && a.length > 0) {
            a[0] = a[0] + 100 + f64Delta;
            if (a.length > 1) {
                a[1] = hi;
            }
        }
        if (a == null) {
            if (b != null && b.length > 0) {
                b[0] = b[0] + 700 + f64Delta;
            }
            throw new IllegalArgumentException("a-null:" + f64Delta);
        }
        if (b == null) {
            throw new NullPointerException("b-null");
        }
        if (b.length > 0) {
            // When `a == b`, `b[0]` observes `a[0]`'s write above and updates the shared cell,
            // which `readA` below then observes back through `a[0]`.
            b[0] = b[0] * 2 + 7;
            if (b.length > 1) {
                b[1] = b[1] + lo16;
            }
        }
        if (a.length >= 3) {
            a[2] = a[0] + (b.length > 0 ? b[0] : 0);
            throw new IllegalStateException("post-write-stop:" + a[2]);
        }
        if (a.length == 0 && b.length == 0 && wide < 0L) {
            throw new AssertionError("direct-empty-neg");
        }
        int readA = a.length > 0 ? a[0] : -11;
        int readB = b.length > 0 ? b[0] : -29;
        return tag + readA * 17 + readB * 3 + a.length * 5 + b.length;
    }

    // Companion `(J[I[I)I` method that mutates and returns normally even on `a.length >= 3`,
    // used to verify `[step (mutates + throws), peerReturn (mutates + returns)]` in a single `WitnessRun`.
    public static int peerReturn(long wide, int[] a, int[] b) {
        int hi = (int) (wide >>> 32);
        int f64Delta = (int) (wide - (long) ((double) wide));
        if (a != null && a.length > 0) {
            a[0] = a[0] + 50 + f64Delta;
        }
        if (b != null && b.length > 0) {
            b[0] = b[0] + 9;
        }
        return hi ^ (a != null && a.length > 0 ? a[0] : -3) ^ (b != null && b.length > 0 ? b[0] : -7);
    }
}
"#;

const UNEXPECTED_HARNESS_JAVA_SOURCE: &str = r#"
public final class UnexpectedThrowHarness {
    public static void check(long wide, int[] a, int[] b) {
        if (wide != 0L) {
            throw new IllegalStateException("unexpected-harness-throw");
        }
    }
}
"#;

// Disposable defective variants used strictly by negative controls to simulate:
//   (1) a driver/target failing to preserve pre-throw array writes (`OmittedThrowWriteTarget`), and
//   (2) a second direct call reusing the first direct call's mutated arrays instead of pristine inputs (`MutatedReuseTarget`).
const DISPOSABLE_CONTROLS_JAVA_SOURCE: &str = r#"
public final class DisposableControlTargets {
    private static int[] leakedA;
    private static int[] leakedB;

    public static void resetReuseState() {
        leakedA = null;
        leakedB = null;
    }

    public static int stepOmittingThrowWrites(long wide, int[] a, int[] b) {
        if (a == null) {
            throw new IllegalArgumentException("a-null-omitted");
        }
        if (b == null) {
            throw new NullPointerException("b-null-omitted");
        }
        if (a.length >= 3) {
            throw new IllegalStateException("post-write-omitted");
        }
        return WideAliasTarget.step(wide, a, b);
    }

    public static int stepReusingMutatedArrays(long wide, int[] a, int[] b) {
        if (leakedA == null && leakedB == null) {
            leakedA = a;
            leakedB = b;
        }
        return WideAliasTarget.step(wide, leakedA, leakedB);
    }
}
"#;

const PHYSICAL_ORACLE_JAVA_SOURCE: &str = r##"
import java.io.BufferedReader;
import java.io.InputStream;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.MessageDigest;

public final class PhysicalOracleCaller {
    private static String sha256Resource(String resourcePath) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = PhysicalOracleCaller.class.getResourceAsStream(resourcePath)) {
            if (in == null) {
                throw new IllegalStateException("missing class resource " + resourcePath);
            }
            byte[] buf = new byte[4096];
            int n;
            while ((n = in.read(buf)) > 0) {
                md.update(buf, 0, n);
            }
        }
        byte[] digest = md.digest();
        StringBuilder sb = new StringBuilder(digest.length * 2);
        for (byte b : digest) {
            sb.append(String.format("%02x", b & 0xff));
        }
        return sb.toString();
    }

    private static String jvmDescriptor(Method m) {
        StringBuilder sb = new StringBuilder("(");
        for (Class<?> p : m.getParameterTypes()) {
            sb.append(typeDesc(p));
        }
        sb.append(")").append(typeDesc(m.getReturnType()));
        return sb.toString();
    }

    private static String typeDesc(Class<?> c) {
        if (c == void.class) return "V";
        if (c == long.class) return "J";
        if (c == int.class) return "I";
        if (c.isArray()) return "[" + typeDesc(c.getComponentType());
        return "L" + c.getName().replace('.', '/') + ";";
    }

    private static int[] freshArray(String spec) {
        if (spec.equals("null")) {
            return null;
        }
        if (!spec.startsWith("[") || !spec.endsWith("]")) {
            throw new IllegalArgumentException("bad array spec: " + spec);
        }
        String body = spec.substring(1, spec.length() - 1).trim();
        if (body.isEmpty()) {
            return new int[0];
        }
        String[] parts = body.split(",");
        int[] out = new int[parts.length];
        for (int i = 0; i < parts.length; i++) {
            out[i] = Integer.parseInt(parts[i].trim());
        }
        return out;
    }

    private static String formatSlot(int[] arr) {
        if (arr == null) {
            return "absent";
        }
        StringBuilder sb = new StringBuilder("present:[");
        for (int i = 0; i < arr.length; i++) {
            if (i > 0) sb.append(",");
            sb.append(arr[i]);
        }
        sb.append("]");
        return sb.toString();
    }

    private static void invokeHarness(String harnessClass, long wide, int[] a, int[] b) throws Throwable {
        if (harnessClass.equals("WideAliasTarget")) {
            WideAliasTarget.check(wide, a, b);
        } else if (harnessClass.equals("UnexpectedThrowHarness")) {
            UnexpectedThrowHarness.check(wide, a, b);
        } else {
            throw new IllegalArgumentException("unknown harness " + harnessClass);
        }
    }

    public static void main(String[] args) throws Exception {
        Method step = WideAliasTarget.class.getDeclaredMethod("step", long.class, int[].class, int[].class);
        int mods = step.getModifiers();
        if (!Modifier.isPublic(mods) || !Modifier.isStatic(mods)) {
            throw new IllegalStateException("WideAliasTarget.step must be public static");
        }
        String desc = jvmDescriptor(step);
        String targetSha = sha256Resource("/WideAliasTarget.class");
        String unexpSha = sha256Resource("/UnexpectedThrowHarness.class");
        System.out.println("META\tWideAliasTarget\tstep\t" + desc + "\t" + targetSha + "\t" + unexpSha + "\t" + System.getProperty("java.version"));

        try (BufferedReader reader = Files.newBufferedReader(Paths.get(args[0]), StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                String trimmed = line.trim();
                if (trimmed.isEmpty() || trimmed.startsWith("#")) continue;
                String[] cols = trimmed.split("\t");
                String caseId = cols[0];
                String harnessClass = cols[1];
                long wide = Long.parseLong(cols[2]);
                String arg1Spec = cols[3];
                String arg2Spec = cols[4];
                int callCount = Integer.parseInt(cols[5]);

                // 1. Pristine allocation for harness check
                int[] ha = freshArray(arg1Spec);
                int[] hb = arg2Spec.equals("same:1") ? ha : freshArray(arg2Spec);
                String checkOut;
                try {
                    invokeHarness(harnessClass, wide, ha, hb);
                    checkOut = "holds";
                } catch (AssertionError ae) {
                    checkOut = "refuted";
                } catch (Throwable t) {
                    checkOut = "threw:" + t.getClass().getName();
                }
                System.out.println("CHECK\t" + caseId + "\t" + checkOut);

                // 2. Pristine allocation on EVERY direct call invocation
                for (int k = 0; k < callCount; k++) {
                    int[] ca = freshArray(arg1Spec);
                    int[] cb = arg2Spec.equals("same:1") ? ca : freshArray(arg2Spec);
                    String outcome;
                    try {
                        int ret = WideAliasTarget.step(wide, ca, cb);
                        outcome = "return:" + ret;
                    } catch (Throwable t) {
                        outcome = "threw:" + t.getClass().getName().replace('.', '/');
                    }
                    System.out.println("CALL\t" + caseId + "\t" + k + "\t" + outcome + "\t" + formatSlot(ca) + "\t" + formatSlot(cb));
                }
            }
        }
    }
}
"##;

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
enum SecondArraySpec {
    SameAsFirst,
    Null,
    Array(Vec<i32>),
}

#[derive(Clone, Debug, Serialize)]
struct ManifestCase {
    id: String,
    harness_class: String,
    wide: i64,
    first: Option<Vec<i32>>,
    second: SecondArraySpec,
    direct_calls: usize,
}

impl ManifestCase {
    fn first_manifest_token(&self) -> String {
        match &self.first {
            None => "null".into(),
            Some(v) => format!(
                "[{}]",
                v.iter().map(i32::to_string).collect::<Vec<_>>().join(",")
            ),
        }
    }

    fn second_manifest_token(&self) -> String {
        match &self.second {
            SecondArraySpec::SameAsFirst => "same:1".into(),
            SecondArraySpec::Null => "null".into(),
            SecondArraySpec::Array(v) => format!(
                "[{}]",
                v.iter().map(i32::to_string).collect::<Vec<_>>().join(",")
            ),
        }
    }

    fn to_arguments(&self) -> Vec<Argument> {
        let a0 = Argument::Scalar(Value::Long(self.wide));
        let a1 = match &self.first {
            None => Argument::Null,
            Some(v) => Argument::Array(v.iter().copied().map(Value::Int).collect()),
        };
        let a2 = match &self.second {
            SecondArraySpec::SameAsFirst => Argument::Same(1),
            SecondArraySpec::Null => Argument::Null,
            SecondArraySpec::Array(v) => {
                Argument::Array(v.iter().copied().map(Value::Int).collect())
            }
        };
        vec![a0, a1, a2]
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
enum SlotExpectation {
    AbsentNull,
    Present(Vec<i32>),
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
enum CallOutcomeExpectation {
    Return(i32),
    Threw(String),
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
struct DirectCallExpectation {
    outcome: CallOutcomeExpectation,
    slot2: SlotExpectation,
    slot3: SlotExpectation,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
enum CheckExpectation {
    Holds,
    Refuted,
    Threw(String),
}

impl CheckExpectation {
    fn to_check(&self) -> Check {
        match self {
            Self::Holds => Check::Holds,
            Self::Refuted => Check::Refuted,
            Self::Threw(cls) => Check::Threw(cls.clone()),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
struct CaseExpectation {
    check: CheckExpectation,
    calls: Vec<DirectCallExpectation>,
}

#[derive(Clone, Debug, Serialize)]
struct OracleBatch {
    loaded_class: String,
    loaded_method: String,
    loaded_descriptor: String,
    loaded_target_sha256: String,
    loaded_unexpected_harness_sha256: String,
    oracle_java_version: String,
    cases: BTreeMap<String, CaseExpectation>,
}

struct CompiledFixture {
    classes_dir: PathBuf,
    oracle_dir: PathBuf,
    java_bin: PathBuf,
    javac_version: String,
    disk_target_sha256: String,
    disk_unexpected_harness_sha256: String,
}

fn sha256_bytes(bytes: &[u8]) -> String {
    // Same FIPS 180-4 SHA-256 as production `jvmcontract::digest` (implemented inline for integration tests).
    const K: [u32; 64] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4,
        0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe,
        0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f,
        0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
        0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc,
        0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
        0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116,
        0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7,
        0xc67178f2,
    ];
    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab,
        0x5be0cd19,
    ];
    let bit_len = (bytes.len() as u64) * 8;
    let mut msg = bytes.to_vec();
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());
    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes(chunk[4 * i..4 * i + 4].try_into().unwrap());
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16]
                .wrapping_add(s0)
                .wrapping_add(w[i - 7])
                .wrapping_add(s1);
        }
        let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh] = h;
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let temp1 = hh
                .wrapping_add(s1)
                .wrapping_add(ch)
                .wrapping_add(K[i])
                .wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let temp2 = s0.wrapping_add(maj);
            hh = g;
            g = f;
            f = e;
            e = d.wrapping_add(temp1);
            d = c;
            c = b;
            b = a;
            a = temp1.wrapping_add(temp2);
        }
        for (dst, add) in h.iter_mut().zip([a, b, c, d, e, f, g, hh]) {
            *dst = dst.wrapping_add(add);
        }
    }
    let mut out = String::with_capacity(64);
    for word in h {
        let _ = write!(&mut out, "{word:08x}");
    }
    out
}

fn sha256_file(path: &Path) -> String {
    sha256_bytes(&std::fs::read(path).unwrap_or_else(|e| panic!("read {}: {e}", path.display())))
}

fn resolve_jdk_tools() -> (PathBuf, PathBuf) {
    // Fail closed if JDK tools are absent: a missing JVM or javac must never count as a passing case.
    if let Some(home) = std::env::var_os("JAVA_HOME").map(PathBuf::from) {
        let javac = home.join("bin/javac");
        let java = home.join("bin/java");
        if javac.is_file() && java.is_file() {
            return (javac, java);
        }
    }
    if let Some(path_var) = std::env::var_os("PATH") {
        for dir in std::env::split_paths(&path_var) {
            let javac = dir.join("javac");
            let java = dir.join("java");
            if javac.is_file() && java.is_file() {
                return (javac, java);
            }
        }
    }
    panic!("JDK tools (javac and java) are required for Q205 JVM witness replay checks");
}

fn compile_fixture(base_dir: &Path) -> CompiledFixture {
    let (javac_bin, java_bin) = resolve_jdk_tools();
    let ver_out = Command::new(&javac_bin)
        .arg("-version")
        .output()
        .expect("javac -version executes");
    assert!(ver_out.status.success(), "javac -version failed");
    let javac_version = format!(
        "{}{}",
        String::from_utf8_lossy(&ver_out.stdout),
        String::from_utf8_lossy(&ver_out.stderr)
    )
    .trim()
    .to_string();

    let _ = std::fs::remove_dir_all(base_dir);
    let src_dir = base_dir.join("src");
    let classes_dir = base_dir.join("classes");
    let oracle_dir = base_dir.join("oracle");
    std::fs::create_dir_all(&src_dir).unwrap();
    std::fs::create_dir_all(&classes_dir).unwrap();
    std::fs::create_dir_all(&oracle_dir).unwrap();

    let target_src = src_dir.join("WideAliasTarget.java");
    let unexp_src = src_dir.join("UnexpectedThrowHarness.java");
    let disp_src = src_dir.join("DisposableControlTargets.java");
    let oracle_src = src_dir.join("PhysicalOracleCaller.java");
    std::fs::write(&target_src, TARGET_JAVA_SOURCE).unwrap();
    std::fs::write(&unexp_src, UNEXPECTED_HARNESS_JAVA_SOURCE).unwrap();
    std::fs::write(&disp_src, DISPOSABLE_CONTROLS_JAVA_SOURCE).unwrap();
    std::fs::write(&oracle_src, PHYSICAL_ORACLE_JAVA_SOURCE).unwrap();

    // Compile application + harness classes into `classes_dir` (kept free of oracle classes).
    let app_compile = Command::new(&javac_bin)
        .args(["-g", "-proc:none", "-parameters", "-d"])
        .arg(&classes_dir)
        .arg(&target_src)
        .arg(&unexp_src)
        .arg(&disp_src)
        .output()
        .expect("javac compiles target classes");
    assert!(
        app_compile.status.success(),
        "javac target compile failed: {}",
        String::from_utf8_lossy(&app_compile.stderr)
    );

    // Compile standalone physical Java oracle separately into `oracle_dir` against `classes_dir`.
    let oracle_compile = Command::new(&javac_bin)
        .args(["-g", "-proc:none", "-parameters", "-cp"])
        .arg(&classes_dir)
        .arg("-d")
        .arg(&oracle_dir)
        .arg(&oracle_src)
        .output()
        .expect("javac compiles physical oracle");
    assert!(
        oracle_compile.status.success(),
        "javac oracle compile failed: {}",
        String::from_utf8_lossy(&oracle_compile.stderr)
    );

    let disk_target_sha256 = sha256_file(&classes_dir.join("WideAliasTarget.class"));
    let disk_unexpected_harness_sha256 =
        sha256_file(&classes_dir.join("UnexpectedThrowHarness.class"));

    CompiledFixture {
        classes_dir,
        oracle_dir,
        java_bin,
        javac_version,
        disk_target_sha256,
        disk_unexpected_harness_sha256,
    }
}

fn parse_slot_expectation(token: &str) -> SlotExpectation {
    if token == "absent" {
        return SlotExpectation::AbsentNull;
    }
    let inner = token
        .strip_prefix("present:[")
        .and_then(|s| s.strip_suffix(']'))
        .unwrap_or_else(|| panic!("malformed oracle slot token: {token}"));
    if inner.is_empty() {
        return SlotExpectation::Present(Vec::new());
    }
    let vals = inner
        .split(',')
        .map(|x| x.parse::<i32>().expect("valid i32 cell"))
        .collect();
    SlotExpectation::Present(vals)
}

fn run_physical_java_oracle(
    fixture: &CompiledFixture,
    work_dir: &Path,
    cases: &[ManifestCase],
) -> OracleBatch {
    std::fs::create_dir_all(work_dir).unwrap();
    let manifest_path = work_dir.join("manifest.tsv");
    let mut text = String::new();
    for c in cases {
        let _ = writeln!(
            &mut text,
            "{}\t{}\t{}\t{}\t{}\t{}",
            c.id,
            c.harness_class,
            c.wide,
            c.first_manifest_token(),
            c.second_manifest_token(),
            c.direct_calls
        );
    }
    std::fs::write(&manifest_path, text).unwrap();

    let cp = std::env::join_paths([&fixture.oracle_dir, &fixture.classes_dir]).unwrap();
    let out = Command::new(&fixture.java_bin)
        .args(["-Xmx128m", "-XX:+UseSerialGC", "-cp"])
        .arg(&cp)
        .arg("PhysicalOracleCaller")
        .arg(&manifest_path)
        .output()
        .expect("physical oracle JVM runs");
    assert!(
        out.status.success(),
        "PhysicalOracleCaller failed: {}",
        String::from_utf8_lossy(&out.stderr)
    );

    let stdout = String::from_utf8(out.stdout).expect("UTF-8 oracle output");
    let mut meta: Option<(String, String, String, String, String, String)> = None;
    let mut checks: BTreeMap<String, CheckExpectation> = BTreeMap::new();
    let mut calls: BTreeMap<String, Vec<DirectCallExpectation>> = BTreeMap::new();

    for line in stdout.lines() {
        let cols: Vec<&str> = line.split('\t').collect();
        match cols.first().copied() {
            Some("META") => {
                assert_eq!(cols.len(), 7, "malformed META line: {line}");
                meta = Some((
                    cols[1].into(),
                    cols[2].into(),
                    cols[3].into(),
                    cols[4].into(),
                    cols[5].into(),
                    cols[6].into(),
                ));
            }
            Some("CHECK") => {
                assert_eq!(cols.len(), 3, "malformed CHECK line: {line}");
                let chk = match cols[2] {
                    "holds" => CheckExpectation::Holds,
                    "refuted" => CheckExpectation::Refuted,
                    other => {
                        let cls = other
                            .strip_prefix("threw:")
                            .unwrap_or_else(|| panic!("bad CHECK outcome {other}"));
                        CheckExpectation::Threw(cls.into())
                    }
                };
                checks.insert(cols[1].into(), chk);
            }
            Some("CALL") => {
                assert_eq!(cols.len(), 6, "malformed CALL line: {line}");
                let k: usize = cols[2].parse().unwrap();
                let outcome = if let Some(v) = cols[3].strip_prefix("return:") {
                    CallOutcomeExpectation::Return(v.parse().unwrap())
                } else if let Some(cls) = cols[3].strip_prefix("threw:") {
                    CallOutcomeExpectation::Threw(cls.into())
                } else {
                    panic!("bad CALL outcome {}", cols[3]);
                };
                let entry = calls.entry(cols[1].into()).or_default();
                assert_eq!(entry.len(), k, "out-of-order CALL index in {line}");
                entry.push(DirectCallExpectation {
                    outcome,
                    slot2: parse_slot_expectation(cols[4]),
                    slot3: parse_slot_expectation(cols[5]),
                });
            }
            other => panic!("unexpected oracle line {other:?}: {line}"),
        }
    }

    let (
        loaded_class,
        loaded_method,
        loaded_descriptor,
        loaded_target_sha256,
        loaded_unexpected_harness_sha256,
        oracle_java_version,
    ) = meta.expect("META line present");

    assert_eq!(loaded_class, TARGET_CLASS);
    assert_eq!(loaded_method, TARGET_METHOD);
    assert_eq!(loaded_descriptor, TARGET_DESCRIPTOR);
    assert_eq!(
        loaded_target_sha256, fixture.disk_target_sha256,
        "live JVM loaded different WideAliasTarget.class bytes from disk"
    );
    assert_eq!(
        loaded_unexpected_harness_sha256, fixture.disk_unexpected_harness_sha256,
        "live JVM loaded different UnexpectedThrowHarness.class bytes from disk"
    );

    let mut map = BTreeMap::new();
    for c in cases {
        let check = checks
            .remove(&c.id)
            .unwrap_or_else(|| panic!("missing CHECK for {}", c.id));
        let call_vec = calls
            .remove(&c.id)
            .unwrap_or_else(|| panic!("missing CALLs for {}", c.id));
        assert_eq!(call_vec.len(), c.direct_calls);
        map.insert(
            c.id.clone(),
            CaseExpectation {
                check,
                calls: call_vec,
            },
        );
    }

    OracleBatch {
        loaded_class,
        loaded_method,
        loaded_descriptor,
        loaded_target_sha256,
        loaded_unexpected_harness_sha256,
        oracle_java_version,
        cases: map,
    }
}

/// Strictly compares a `jvm_witness::Run` against the independent `PhysicalOracleCaller` expectation,
/// enforcing exact return/thrown outcomes, exact slot-2 and slot-3 labeling, and the separate contracts
/// for `null` (slot absent from `arrays_after`) vs. empty `int[0]` (`(slot, vec![])` present).
fn compare_run_against_oracle(run: &Run, expected: &CaseExpectation) -> Result<(), String> {
    if run.jdk.trim().is_empty() {
        return Err("run.jdk identity is empty".into());
    }
    if run.check != expected.check.to_check() {
        return Err(format!(
            "harness check mismatch: got {:?}, expected {:?}",
            run.check, expected.check
        ));
    }
    if run.calls.len() != expected.calls.len() {
        return Err(format!(
            "direct call count mismatch: got {}, expected {}",
            run.calls.len(),
            expected.calls.len()
        ));
    }

    for (k, (got, want)) in run.calls.iter().zip(&expected.calls).enumerate() {
        match &want.outcome {
            CallOutcomeExpectation::Return(v) => {
                if got.thrown.is_some() {
                    return Err(format!(
                        "call {k}: expected return {v}, but threw {:?}",
                        got.thrown
                    ));
                }
                if got.returned != Some(Value::Int(*v)) || got.outcome != v.to_string() {
                    return Err(format!(
                        "call {k}: return mismatch: got returned={:?} outcome={:?}, expected {v}",
                        got.returned, got.outcome
                    ));
                }
            }
            CallOutcomeExpectation::Threw(cls) => {
                if got.returned.is_some() {
                    return Err(format!(
                        "call {k}: expected exception {cls}, but returned {:?}",
                        got.returned
                    ));
                }
                if got.thrown.as_deref() != Some(cls.as_str()) {
                    return Err(format!(
                        "call {k}: thrown class mismatch: got {:?}, expected {cls}",
                        got.thrown
                    ));
                }
            }
        }

        // Verify exact slot set & ordering in `arrays_after` (only slots 2 and/or 3, no duplicates, no slot 0 or 1).
        let mut expected_slots: Vec<(u16, Vec<Value>)> = Vec::new();
        if let SlotExpectation::Present(cells) = &want.slot2 {
            expected_slots.push((2, cells.iter().copied().map(Value::Int).collect()));
        }
        if let SlotExpectation::Present(cells) = &want.slot3 {
            expected_slots.push((3, cells.iter().copied().map(Value::Int).collect()));
        }

        // Separate null-vs-empty checks per slot for crisp failure attribution:
        let mut seen_slots = Vec::new();
        for &(s, _) in &got.arrays_after {
            if s != 2 && s != 3 {
                return Err(format!(
                    "call {k}: unexpected JVM local slot {s} in arrays_after (expected only array slots 2 and 3 after wide long in 0..1)"
                ));
            }
            if seen_slots.contains(&s) {
                return Err(format!(
                    "call {k}: duplicate JVM local slot {s} in arrays_after"
                ));
            }
            seen_slots.push(s);
        }

        for (slot_num, want_slot) in [(2u16, &want.slot2), (3u16, &want.slot3)] {
            let found = got
                .arrays_after
                .iter()
                .find(|(s, _)| *s == slot_num)
                .map(|(_, d)| d);
            match (want_slot, found) {
                (SlotExpectation::AbsentNull, Some(cells)) => {
                    return Err(format!(
                        "call {k} slot {slot_num}: null array contract violated — expected slot absent, found {cells:?}"
                    ));
                }
                (SlotExpectation::Present(exp_cells), None) => {
                    return Err(format!(
                        "call {k} slot {slot_num}: array post-state missing (expected {} cell(s) {:?})",
                        exp_cells.len(),
                        exp_cells
                    ));
                }
                (SlotExpectation::Present(exp_cells), Some(got_cells)) => {
                    let want_vals: Vec<Value> =
                        exp_cells.iter().copied().map(Value::Int).collect();
                    if *got_cells != want_vals {
                        return Err(format!(
                            "call {k} slot {slot_num}: post-state cell mismatch: got {got_cells:?}, expected {want_vals:?}"
                        ));
                    }
                }
                (SlotExpectation::AbsentNull, None) => {}
            }
        }

        if got.arrays_after != expected_slots {
            return Err(format!(
                "call {k}: ordered arrays_after mismatch: got {:?}, expected {:?}",
                got.arrays_after, expected_slots
            ));
        }
    }
    Ok(())
}

fn verify_generated_witness_run_bytecode(
    run_dir: &Path,
    expected_harness: &str,
    expected_target_owner: &str,
    expected_target_method: &str,
) -> String {
    let driver_path = run_dir.join("WitnessRun.class");
    let bytes = std::fs::read(&driver_path)
        .unwrap_or_else(|e| panic!("expected generated {}: {e}", driver_path.display()));
    let sha = sha256_bytes(&bytes);
    let cf = ClassFile::parse(&bytes).expect("generated WitnessRun.class parses as valid JVM classfile");
    assert_eq!(cf.name, "WitnessRun");
    let main_m = cf
        .methods
        .iter()
        .find(|m| m.name == "main" && m.descriptor == "([Ljava/lang/String;)V")
        .expect("WitnessRun declares main([Ljava/lang/String;)V");
    let code = main_m.code.as_ref().expect("WitnessRun.main has bytecode");

    let mut saw_harness = false;
    let mut target_invocations = 0usize;
    for (_, insn) in code.instructions().expect("valid WitnessRun instructions") {
        if let jvmcontract::classfile::Insn::InvokeStatic(idx) = insn {
            let mref = cf.pool.member(idx).expect("valid methodref in pool");
            if mref.owner == expected_harness
                && mref.name == "check"
                && mref.descriptor == "(J[I[I)V"
            {
                saw_harness = true;
            }
            if mref.owner == expected_target_owner
                && mref.name == expected_target_method
                && mref.descriptor == TARGET_DESCRIPTOR
            {
                target_invocations += 1;
            }
        }
    }
    assert!(
        saw_harness,
        "WitnessRun.main did not invoke {expected_harness}.check:(J[I[I)V"
    );
    assert!(
        target_invocations >= 1,
        "WitnessRun.main did not invoke {expected_target_owner}.{expected_target_method}:{TARGET_DESCRIPTOR}"
    );
    sha
}

fn build_manifest_cases() -> Vec<ManifestCase> {
    vec![
        ManifestCase {
            id: "same_array_pos_2pow53_plus_1".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_POS_2POW53_PLUS_1,
            first: Some(vec![10, 20]),
            second: SecondArraySpec::SameAsFirst,
            direct_calls: 2,
        },
        ManifestCase {
            id: "same_array_neg_2pow53_plus_1_return".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_NEG_2POW53_PLUS_1,
            first: Some(vec![10, 20]),
            second: SecondArraySpec::SameAsFirst,
            direct_calls: 2,
        },
        ManifestCase {
            id: "equal_but_distinct_pos_2pow53_plus_1".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_POS_2POW53_PLUS_1,
            first: Some(vec![10, 20]),
            second: SecondArraySpec::Array(vec![10, 20]),
            direct_calls: 2,
        },
        ManifestCase {
            id: "distinct_high_bits_even_wide".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_HIGH_EVEN,
            first: Some(vec![3, 4]),
            second: SecondArraySpec::Array(vec![7, 8, 9]),
            direct_calls: 2,
        },
        ManifestCase {
            id: "same_array_neg_2pow53_plus_1_write_before_ise".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_NEG_2POW53_PLUS_1,
            first: Some(vec![5, 8, 99]),
            second: SecondArraySpec::SameAsFirst,
            direct_calls: 2,
        },
        ManifestCase {
            id: "distinct_pos_wide_write_before_ise".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_POS_2POW53_PLUS_1,
            first: Some(vec![5, 8, 99]),
            second: SecondArraySpec::Array(vec![4, 12]),
            direct_calls: 2,
        },
        ManifestCase {
            id: "second_null_writes_first_before_npe".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_POS_2POW53_PLUS_1,
            first: Some(vec![30, 40]),
            second: SecondArraySpec::Null,
            direct_calls: 2,
        },
        ManifestCase {
            id: "first_null_writes_second_before_iae".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_NEG_2POW53_PLUS_1,
            first: None,
            second: SecondArraySpec::Array(vec![50]),
            direct_calls: 2,
        },
        ManifestCase {
            id: "empty_first_nonempty_second".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_POS_2POW53_PLUS_1,
            first: Some(Vec::new()),
            second: SecondArraySpec::Array(vec![9]),
            direct_calls: 2,
        },
        ManifestCase {
            id: "aliased_empty_arrays_odd_wide".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_POS_2POW53_PLUS_1,
            first: Some(Vec::new()),
            second: SecondArraySpec::SameAsFirst,
            direct_calls: 2,
        },
        ManifestCase {
            id: "distinct_empty_neg_wide_direct_assertion_vs_harness_holds".into(),
            harness_class: TARGET_CLASS.into(),
            wide: WIDE_NEG_2POW53_PLUS_1,
            first: Some(Vec::new()),
            second: SecondArraySpec::Array(Vec::new()),
            direct_calls: 2,
        },
        ManifestCase {
            id: "unexpected_harness_exception_vs_direct_return".into(),
            harness_class: "UnexpectedThrowHarness".into(),
            wide: WIDE_POS_2POW53_PLUS_1,
            first: Some(vec![10, 20]),
            second: SecondArraySpec::Array(vec![10, 20]),
            direct_calls: 2,
        },
    ]
}

fn parse_extra_tuple(spec: &str) -> ManifestCase {
    // Format: "wide=-4503599627370497;a=7,11;b=same:1" (use `null` for null, `empty` or `` for int[0])
    let mut wide: Option<i64> = None;
    let mut first: Option<Option<Vec<i32>>> = None;
    let mut second: Option<SecondArraySpec> = None;

    let parse_vec = |raw: &str| -> Vec<i32> {
        let t = raw.trim();
        if t.is_empty() || t == "empty" || t == "[]" {
            return Vec::new();
        }
        let stripped = t
            .strip_prefix('[')
            .and_then(|s| s.strip_suffix(']'))
            .unwrap_or(t);
        if stripped.trim().is_empty() {
            return Vec::new();
        }
        stripped
            .split(',')
            .map(|x| x.trim().parse::<i32>().expect("valid int in Q205_EXTRA_TUPLE"))
            .collect()
    };

    for kv in spec.split(';') {
        let kv = kv.trim();
        if kv.is_empty() {
            continue;
        }
        let (k, v) = kv
            .split_once('=')
            .unwrap_or_else(|| panic!("expected key=value in Q205_EXTRA_TUPLE, got {kv}"));
        match k.trim() {
            "wide" => wide = Some(v.trim().parse().expect("valid i64 wide in Q205_EXTRA_TUPLE")),
            "a" => {
                first = Some(if v.trim() == "null" {
                    None
                } else {
                    Some(parse_vec(v))
                })
            }
            "b" => {
                second = Some(if v.trim() == "same:1" || v.trim() == "same" {
                    SecondArraySpec::SameAsFirst
                } else if v.trim() == "null" {
                    SecondArraySpec::Null
                } else {
                    SecondArraySpec::Array(parse_vec(v))
                })
            }
            other => panic!("unknown key {other} in Q205_EXTRA_TUPLE"),
        }
    }

    ManifestCase {
        id: "reviewer_extra_tuple".into(),
        harness_class: TARGET_CLASS.into(),
        wide: wide.expect("missing wide=... in Q205_EXTRA_TUPLE"),
        first: first.expect("missing a=... in Q205_EXTRA_TUPLE"),
        second: second.expect("missing b=... in Q205_EXTRA_TUPLE"),
        direct_calls: 2,
    }
}

fn types_j_ii() -> [Type; 3] {
    [
        Type::Long,
        Type::Array(Box::new(Type::Int)),
        Type::Array(Box::new(Type::Int)),
    ]
}

fn step_direct_call() -> DirectCall {
    DirectCall {
        owner: TARGET_CLASS.into(),
        name: TARGET_METHOD.into(),
        descriptor: TARGET_DESCRIPTOR.into(),
        ret: Type::Int,
    }
}

#[test]
fn wide_argument_and_aliased_array_witness_replays_match_independent_physical_java_caller() {
    jvmcontract::tool_tier!();
    let types = types_j_ii();

    // 1. Verify how production indexes the alias argument before constructing witnesses:
    //    `wide` (long) occupies JVM local slots 0 and 1, `a` occupies slot 2 (param index 1),
    //    and `b` occupies slot 3 (param index 2). `JbmcResult::arguments` translates `raw_same: {3 -> 2}`
    //    to `Argument::Same(1)` (0-based parameter position 1, NOT JVM slot 2).
    let layout = Layout::plain(&["wide".into(), "a".into(), "b".into()], &types);
    assert_eq!(
        layout.params.iter().map(|p| p.slot).collect::<Vec<_>>(),
        SLOTS_J_II,
        "preceding long must separate parameter indices [0, 1, 2] from JVM local slots [0, 2, 3]"
    );

    let mut raw_res = JbmcResult {
        verdict: Verdict::Violation,
        version: "native-test".into(),
        properties: 1,
        raw_inputs: BTreeMap::from([(0, WIDE_NEG_2POW53_PLUS_1.to_string())]),
        raw_arrays: BTreeMap::from([(2, Some(vec!["10".into(), "20".into()]))]),
        raw_same: BTreeMap::from([(3, 2)]),
        stage: None,
        problem: None,
        log: PathBuf::new(),
        seconds: 0.0,
        native: None,
        gaps: Vec::new(),
        gap_mode: None,
        ending: Ending::Counterexample,
        profile: jvmcontract::phases::Profile::default(),
        congruence: None,
    };
    let extracted_args = raw_res
        .arguments(&types)
        .expect("slot 3 aliased to slot 2 resolves to earlier parameter index 1");
    assert_eq!(
        extracted_args,
        vec![
            Argument::Scalar(Value::Long(WIDE_NEG_2POW53_PLUS_1)),
            Argument::Array(vec![Value::Int(10), Value::Int(20)]),
            Argument::Same(1),
        ]
    );
    assert_eq!(
        witness::exact_argument(&extracted_args[2], &types[2]),
        json!({ "same": 1 })
    );
    let (rendered_call, _) = witness::call(TARGET_METHOD, &layout.params, &extracted_args);
    assert_eq!(
        rendered_call,
        "step(wide=-9007199254740993, a=[10, 20], b=the same array as a)"
    );
    let (interp_locals, interp_arrays) = witness::locals_of(&layout.params, &extracted_args, &[]);
    assert_eq!(interp_locals.len(), 4, "long occupies 2 local entries in locals_of");
    assert_eq!(interp_locals[2], interp_locals[3], "aliased arrays share Ref in locals_of");
    assert_eq!(
        interp_arrays.iter().map(|(slot, _)| *slot).collect::<Vec<_>>(),
        vec![2, 3]
    );

    // Pointing `raw_same` at slot 1 (the upper half of the wide `long`, no parameter start) must fail closed.
    raw_res.raw_same.insert(3, 1);
    let bad_slot_err = raw_res
        .arguments(&types)
        .expect_err("slot 1 is inside the wide long, not an earlier parameter")
        .to_string();
    assert!(bad_slot_err.contains("slot 3") && bad_slot_err.contains("slot 1"), "{bad_slot_err}");

    // 2. Compile synthetic `(J[I[I)I` target and standalone physical Java caller.
    let base_dir = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("q205-replay-arrays-pos");
    let fixture = compile_fixture(&base_dir);
    let mut cases = build_manifest_cases();
    let has_extra = if let Ok(extra_spec) = std::env::var("Q205_EXTRA_TUPLE") {
        if !extra_spec.trim().is_empty() {
            cases.push(parse_extra_tuple(&extra_spec));
            true
        } else {
            false
        }
    } else {
        false
    };

    let oracle = run_physical_java_oracle(&fixture, &base_dir.join("oracle-work"), &cases);
    let two_calls = [step_direct_call(), step_direct_call()];
    let mut case_reports = Vec::new();
    let mut jdk_seen = String::new();

    for c in &cases {
        let args = c.to_arguments();
        let run_dir = base_dir.join("runs").join(&c.id);
        let run = jvm_witness::run(
            &run_dir,
            &c.harness_class,
            &types,
            &SLOTS_J_II,
            &args,
            &two_calls,
            std::slice::from_ref(&fixture.classes_dir),
        )
        .unwrap_or_else(|e| panic!("jvm_witness::run failed on {}: {e}", c.id));
        jdk_seen = run.jdk.clone();

        let driver_sha = verify_generated_witness_run_bytecode(
            &run_dir,
            &c.harness_class,
            TARGET_CLASS,
            TARGET_METHOD,
        );
        let expected = &oracle.cases[&c.id];
        compare_run_against_oracle(&run, expected)
            .unwrap_or_else(|e| panic!("case {} disagreed with physical Java oracle: {e}", c.id));

        // Verify the two direct observations on identical pristine starting data agree identically.
        assert_eq!(run.calls[0].outcome, run.calls[1].outcome, "case {}", c.id);
        assert_eq!(run.calls[0].returned, run.calls[1].returned, "case {}", c.id);
        assert_eq!(run.calls[0].thrown, run.calls[1].thrown, "case {}", c.id);
        assert_eq!(
            run.calls[0].arrays_after, run.calls[1].arrays_after,
            "case {} mutated array leaked across repeated direct calls",
            c.id
        );

        let rec = json!({
            "caseId": c.id,
            "targetClass": TARGET_CLASS,
            "targetMethod": TARGET_METHOD,
            "descriptor": TARGET_DESCRIPTOR,
            "harnessClass": c.harness_class,
            "loadedTargetClassSha256": oracle.loaded_target_sha256,
            "witnessRunClassSha256": driver_sha,
            "parameterOrder": ["wide:long@slot0..1", "a:int[]@slot2", "b:int[]@slot3"],
            "wideDecimal": c.wide.to_string(),
            "firstArg": c.first_manifest_token(),
            "secondArg": c.second_manifest_token(),
            "expected": expected,
            "comparisonResult": "matched",
        });
        if has_extra && c.id == "reviewer_extra_tuple" {
            eprintln!("Q205_EXTRA_TUPLE_RESULT={}", serde_json::to_string(&rec).unwrap());
        }
        case_reports.push(rec);
    }

    // Spot-check a mixed `[throw_after_write, normal_return]` direct-call pair in one `WitnessRun`:
    // call 0 (`step`) mutates aliased `[5, 8, 99]` and throws `IllegalStateException`, while call 1 (`peerReturn`)
    // starts from a pristine aliased `[5, 8, 99]` and returns normally without seeing call 0's mutations.
    let mixed_calls = [
        step_direct_call(),
        DirectCall {
            owner: TARGET_CLASS.into(),
            name: "peerReturn".into(),
            descriptor: TARGET_DESCRIPTOR.into(),
            ret: Type::Int,
        },
    ];
    let mixed_args = [
        Argument::Scalar(Value::Long(WIDE_NEG_2POW53_PLUS_1)),
        Argument::Array(vec![Value::Int(5), Value::Int(8), Value::Int(99)]),
        Argument::Same(1),
    ];
    let mixed_run = jvm_witness::run(
        &base_dir.join("runs/mixed_throw_then_return"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &mixed_args,
        &mixed_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .expect("mixed throw-then-return WitnessRun succeeds");
    assert_eq!(mixed_run.check, Check::Refuted);
    assert_eq!(
        mixed_run.calls[0].thrown.as_deref(),
        Some("java/lang/IllegalStateException")
    );
    assert_eq!(
        mixed_run.calls[0].arrays_after,
        vec![
            (2, vec![Value::Int(215), Value::Int(-2_031_618), Value::Int(430)]),
            (3, vec![Value::Int(215), Value::Int(-2_031_618), Value::Int(430)]),
        ],
        "throwing call 0 preserves pre-throw writes on aliased slots 2 and 3"
    );
    assert_eq!(mixed_run.calls[1].thrown, None);
    // Pristine `[5, 8, 99]` in `peerReturn`: `f64Delta = -1`, `a[0] = 5 + 50 - 1 = 54`, aliased `b[0] = 54 + 9 = 63`,
    // `hi = (-9007199254740993L >>> 32) as i32 = -2097153`, return `-2097153 ^ 63 ^ 63 = -2097153`.
    assert_eq!(mixed_run.calls[1].returned, Some(Value::Int(-2_097_153)));
    assert_eq!(
        mixed_run.calls[1].arrays_after,
        vec![
            (2, vec![Value::Int(63), Value::Int(8), Value::Int(99)]),
            (3, vec![Value::Int(63), Value::Int(8), Value::Int(99)]),
        ],
        "returning call 1 starts from pristine `[5, 8, 99]` after call 0 threw"
    );

    // Spot-check key semantic distinctions across the verified matrix:
    // - Alias (`same_array_pos_2pow53_plus_1`) vs. equal-but-distinct (`equal_but_distinct_pos_2pow53_plus_1`)
    assert_ne!(
        oracle.cases["same_array_pos_2pow53_plus_1"],
        oracle.cases["equal_but_distinct_pos_2pow53_plus_1"],
        "aliased write through one reference must be observable via the other"
    );
    // - Empty array (`Present([])` at slot 2) vs. null array (`AbsentNull` at slot 2)
    assert_eq!(
        oracle.cases["empty_first_nonempty_second"].calls[0].slot2,
        SlotExpectation::Present(Vec::new())
    );
    assert_eq!(
        oracle.cases["first_null_writes_second_before_iae"].calls[0].slot2,
        SlotExpectation::AbsentNull
    );
    // - Harness holds while direct call throws AssertionError
    assert_eq!(
        oracle.cases["distinct_empty_neg_wide_direct_assertion_vs_harness_holds"].check,
        CheckExpectation::Holds
    );
    assert_eq!(
        oracle.cases["distinct_empty_neg_wide_direct_assertion_vs_harness_holds"].calls[0].outcome,
        CallOutcomeExpectation::Threw("java/lang/AssertionError".into())
    );

    if let Ok(report_path) = std::env::var("Q205_REPORT_JSON") {
        if !report_path.trim().is_empty() {
            let repo_root = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
                .parent()
                .expect("repo root")
                .to_path_buf();
            let report = json!({
                "schema": "q205-replay-arrays/v1",
                "target": format!("{TARGET_CLASS}#{TARGET_METHOD}{TARGET_DESCRIPTOR}"),
                "slots": SLOTS_J_II,
                "aliasIndexing": "Argument::Same(1) (0-based parameter position 1 for JVM local slot 2)",
                "tools": {
                    "javac": fixture.javac_version,
                    "oracleJavaVersion": oracle.oracle_java_version,
                    "witnessRunJdk": jdk_seen,
                },
                "sourceSha256": {
                    "lib/src/jvm_witness.rs": sha256_file(&repo_root.join("lib/src/jvm_witness.rs")),
                    "lib/src/jbmc.rs": sha256_file(&repo_root.join("lib/src/jbmc.rs")),
                    "lib/src/witness.rs": sha256_file(&repo_root.join("lib/src/witness.rs")),
                },
                "loadedBytecodeSha256": {
                    "WideAliasTarget.class": oracle.loaded_target_sha256,
                    "UnexpectedThrowHarness.class": oracle.loaded_unexpected_harness_sha256,
                },
                "positiveCases": case_reports,
            });
            let out_p = PathBuf::from(report_path);
            if let Some(parent) = out_p.parent() {
                std::fs::create_dir_all(parent).unwrap();
            }
            std::fs::write(&out_p, serde_json::to_string_pretty(&report).unwrap() + "\n").unwrap();
        }
    }
}

#[test]
fn replay_assertions_reject_copy_narrowed_wide_mislabeled_slot_omitted_throw_state_mutated_reuse_and_bad_launches()
{
    jvmcontract::tool_tier!();
    let types = types_j_ii();

    // Child-process entrypoints for environment-isolated missing-JVM and failed-launch checks
    // (avoids mutating process-wide JAVA_HOME/PATH in-process and keeps temp dirs off /tmp).
    if let Ok(mode) = std::env::var("Q205_CHILD_ENV_CONTROL") {
        let child_dir =
            PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join(format!("q205-child-{mode}"));
        let _ = std::fs::remove_dir_all(&child_dir);
        std::fs::create_dir_all(&child_dir).unwrap();
        let dummy_call = step_direct_call();
        let args = [
            Argument::Scalar(Value::Long(WIDE_POS_2POW53_PLUS_1)),
            Argument::Array(vec![Value::Int(1)]),
            Argument::Same(1),
        ];
        let res = jvm_witness::run(
            &child_dir.join("run"),
            TARGET_CLASS,
            &types,
            &SLOTS_J_II,
            &args,
            std::slice::from_ref(&dummy_call),
            std::slice::from_ref(&child_dir),
        );
        match mode.as_str() {
            "missing_jvm" => {
                let err = res.expect_err("missing JVM must not pass");
                assert!(err.contains("no JVM to run it on"), "unexpected error: {err}");
            }
            "failing_java_launch" => {
                let err = res.expect_err("failed JVM launch must not pass");
                assert!(
                    err.contains("stopped before its end") || err.contains("cannot run"),
                    "unexpected error: {err}"
                );
            }
            other => panic!("unknown Q205_CHILD_ENV_CONTROL={other}"),
        }
        return;
    }

    let base_dir = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("q205-replay-arrays-neg");
    let fixture = compile_fixture(&base_dir);
    let cases = build_manifest_cases();
    let oracle = run_physical_java_oracle(&fixture, &base_dir.join("oracle-work"), &cases);
    let two_calls = [step_direct_call(), step_direct_call()];

    let aliased_expect = &oracle.cases["same_array_pos_2pow53_plus_1"];
    let distinct_expect = &oracle.cases["distinct_high_bits_even_wide"];
    let throw_alias_expect = &oracle.cases["same_array_neg_2pow53_plus_1_write_before_ise"];
    let null_throw_expect = &oracle.cases["second_null_writes_first_before_npe"];
    let empty_expect = &oracle.cases["empty_first_nonempty_second"];

    // -------------------------------------------------------------------------
    // Control 1 (challenges generator input / driver):
    // Equal-but-distinct copy `[10, 20], [10, 20]` passed in place of `Same(1)` alias,
    // and misindexed `Same(0)` (pointing at the `long` argument in param 0).
    // -------------------------------------------------------------------------
    let copy_in_place_of_alias = jvm_witness::run(
        &base_dir.join("ctrl-copy"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &[
            Argument::Scalar(Value::Long(WIDE_POS_2POW53_PLUS_1)),
            Argument::Array(vec![Value::Int(10), Value::Int(20)]),
            Argument::Array(vec![Value::Int(10), Value::Int(20)]),
        ],
        &two_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    let err_copy = compare_run_against_oracle(&copy_in_place_of_alias, aliased_expect)
        .expect_err("equal-but-distinct copy in place of alias must be rejected");
    assert!(err_copy.contains("mismatch"), "{err_copy}");

    // Also reject equal-but-distinct post-states even if harness check were overridden (reader+generator check):
    let mut copy_forced_refuted = copy_in_place_of_alias.clone();
    copy_forced_refuted.check = Check::Refuted;
    let err_copy_cells = compare_run_against_oracle(&copy_forced_refuted, aliased_expect)
        .expect_err("copy in place of alias must fail return and slot cell checks even if check matched");
    assert!(err_copy_cells.contains("return mismatch"), "{err_copy_cells}");

    let misindexed_same0 = jvm_witness::run(
        &base_dir.join("ctrl-same0"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &[
            Argument::Scalar(Value::Long(WIDE_POS_2POW53_PLUS_1)),
            Argument::Array(vec![Value::Int(10), Value::Int(20)]),
            Argument::Same(0),
        ],
        &two_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    assert!(
        compare_run_against_oracle(&misindexed_same0, aliased_expect).is_err(),
        "Same(0) pointing at wide long instead of Same(1) must be rejected"
    );

    // -------------------------------------------------------------------------
    // Control 2 (challenges generator input / driver):
    // Loss of the wide value's high 32 bits (`(wide as i32) as i64`) and loss of low bit via `f64`.
    // -------------------------------------------------------------------------
    let narrowed_i32_wide = i64::from(WIDE_POS_2POW53_PLUS_1 as i32); // 1_i64 (high bit 2^53 lost!)
    let narrowed_run = jvm_witness::run(
        &base_dir.join("ctrl-narrow-i32"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &[
            Argument::Scalar(Value::Long(narrowed_i32_wide)),
            Argument::Array(vec![Value::Int(10), Value::Int(20)]),
            Argument::Same(1),
        ],
        &two_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    let err_narrow = compare_run_against_oracle(&narrowed_run, aliased_expect)
        .expect_err("loss of wide argument's high bits must be rejected");
    assert!(err_narrow.contains("mismatch"), "{err_narrow}");

    let rounded_f64_wide = (WIDE_POS_2POW53_PLUS_1 as f64) as i64; // 9_007_199_254_740_992 (bit 0 lost!)
    assert_ne!(rounded_f64_wide, WIDE_POS_2POW53_PLUS_1);
    let f64_run = jvm_witness::run(
        &base_dir.join("ctrl-round-f64"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &[
            Argument::Scalar(Value::Long(rounded_f64_wide)),
            Argument::Array(vec![Value::Int(10), Value::Int(20)]),
            Argument::Same(1),
        ],
        &two_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    assert!(
        compare_run_against_oracle(&f64_run, aliased_expect).is_err(),
        "floating-point rounding of 9007199254740993L must be rejected"
    );

    // -------------------------------------------------------------------------
    // Control 3 (both generator slot-table variant and reader/record swap variant):
    // Mislabeled second array (`slots = [0, 1, 2]` forgetting 2-slot `long`, `[0, 2, 2]` colliding
    // second array onto slot 2, and reader-side swapped `(2, b_after), (3, a_after)`).
    // -------------------------------------------------------------------------
    let distinct_args = [
        Argument::Scalar(Value::Long(WIDE_HIGH_EVEN)),
        Argument::Array(vec![Value::Int(3), Value::Int(4)]),
        Argument::Array(vec![Value::Int(7), Value::Int(8), Value::Int(9)]),
    ];
    let single_width_slots_run = jvm_witness::run(
        &base_dir.join("ctrl-slots-012"),
        TARGET_CLASS,
        &types,
        &[0, 1, 2],
        &distinct_args,
        &two_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    let err_slots_012 = compare_run_against_oracle(&single_width_slots_run, distinct_expect)
        .expect_err("single-width slots [0, 1, 2] on (J[I[I)I must be rejected");
    assert!(err_slots_012.contains("slot 1"), "{err_slots_012}");

    let duplicate_slot2_run = jvm_witness::run(
        &base_dir.join("ctrl-slots-022"),
        TARGET_CLASS,
        &types,
        &[0, 2, 2],
        &distinct_args,
        &two_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    let err_slots_022 = compare_run_against_oracle(&duplicate_slot2_run, distinct_expect)
        .expect_err("duplicate slot 2 on second array must be rejected");
    assert!(err_slots_022.contains("duplicate JVM local slot 2"), "{err_slots_022}");

    // Reader-challenging control: swap slot-2 and slot-3 labels in a disposable `Run` copy.
    let valid_distinct_run = jvm_witness::run(
        &base_dir.join("ctrl-distinct-valid"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &distinct_args,
        &two_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    compare_run_against_oracle(&valid_distinct_run, distinct_expect).unwrap();
    let mut swapped_record_run = valid_distinct_run.clone();
    let a_cells = swapped_record_run.calls[0].arrays_after[0].1.clone();
    let b_cells = swapped_record_run.calls[0].arrays_after[1].1.clone();
    swapped_record_run.calls[0].arrays_after = vec![(2, b_cells), (3, a_cells)];
    let err_swapped_reader = compare_run_against_oracle(&swapped_record_run, distinct_expect)
        .expect_err("reader control: swapped slot-2/slot-3 post-states must be rejected");
    assert!(err_swapped_reader.contains("slot 2: post-state cell mismatch"), "{err_swapped_reader}");

    // -------------------------------------------------------------------------
    // Control 4 (both disposable driver/target variant and reader-challenging record variant):
    // Omitted post-throw state on throwing calls.
    // -------------------------------------------------------------------------
    let omitted_throw_call = DirectCall {
        owner: "DisposableControlTargets".into(),
        name: "stepOmittingThrowWrites".into(),
        descriptor: TARGET_DESCRIPTOR.into(),
        ret: Type::Int,
    };
    let omitted_driver_run = jvm_witness::run(
        &base_dir.join("ctrl-omit-throw-driver"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &[
            Argument::Scalar(Value::Long(WIDE_NEG_2POW53_PLUS_1)),
            Argument::Array(vec![Value::Int(5), Value::Int(8), Value::Int(99)]),
            Argument::Same(1),
        ],
        &[omitted_throw_call.clone(), omitted_throw_call],
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    let err_omit_driver = compare_run_against_oracle(&omitted_driver_run, throw_alias_expect)
        .expect_err("driver/target variant omitting pre-throw writes must be rejected");
    assert!(err_omit_driver.contains("post-state cell mismatch"), "{err_omit_driver}");

    // Reader-challenging control: drop `arrays_after` when `thrown.is_some()` on a valid `NullPointerException` run.
    let valid_null_throw_run = jvm_witness::run(
        &base_dir.join("ctrl-null-throw-valid"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &[
            Argument::Scalar(Value::Long(WIDE_POS_2POW53_PLUS_1)),
            Argument::Array(vec![Value::Int(30), Value::Int(40)]),
            Argument::Null,
        ],
        &two_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    compare_run_against_oracle(&valid_null_throw_run, null_throw_expect).unwrap();
    let mut dropped_post_throw_record = valid_null_throw_run.clone();
    dropped_post_throw_record.calls[0].arrays_after.clear();
    let err_omit_reader = compare_run_against_oracle(&dropped_post_throw_record, null_throw_expect)
        .expect_err("reader control: omitted post-throw arrays_after must be rejected");
    assert!(err_omit_reader.contains("slot 2: array post-state missing"), "{err_omit_reader}");

    // Reader-challenging null-vs-empty confusion controls:
    let mut null_confused_with_empty = valid_null_throw_run;
    null_confused_with_empty.calls[0]
        .arrays_after
        .push((3, Vec::new()));
    let err_null_as_empty =
        compare_run_against_oracle(&null_confused_with_empty, null_throw_expect)
            .expect_err("reader control: null slot reported as empty [] must be rejected");
    assert!(
        err_null_as_empty.contains("null array contract violated"),
        "{err_null_as_empty}"
    );

    let valid_empty_run = jvm_witness::run(
        &base_dir.join("ctrl-empty-valid"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &[
            Argument::Scalar(Value::Long(WIDE_POS_2POW53_PLUS_1)),
            Argument::Array(Vec::new()),
            Argument::Array(vec![Value::Int(9)]),
        ],
        &two_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    compare_run_against_oracle(&valid_empty_run, empty_expect).unwrap();
    let mut empty_confused_with_null = valid_empty_run;
    empty_confused_with_null.calls[0]
        .arrays_after
        .retain(|(s, _)| *s != 2);
    let err_empty_as_null = compare_run_against_oracle(&empty_confused_with_null, empty_expect)
        .expect_err("reader control: empty int[0] omitted like null must be rejected");
    assert!(
        err_empty_as_null.contains("slot 2: array post-state missing"),
        "{err_empty_as_null}"
    );

    // -------------------------------------------------------------------------
    // Control 5 (disposable stateful driver simulation):
    // Second direct call starting from the first call's mutated array rather than pristine inputs.
    // -------------------------------------------------------------------------
    let reuse_call = DirectCall {
        owner: "DisposableControlTargets".into(),
        name: "stepReusingMutatedArrays".into(),
        descriptor: TARGET_DESCRIPTOR.into(),
        ret: Type::Int,
    };
    let mutated_reuse_run = jvm_witness::run(
        &base_dir.join("ctrl-mutated-reuse"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &[
            Argument::Scalar(Value::Long(WIDE_POS_2POW53_PLUS_1)),
            Argument::Array(vec![Value::Int(10), Value::Int(20)]),
            Argument::Same(1),
        ],
        &[reuse_call.clone(), reuse_call],
        std::slice::from_ref(&fixture.classes_dir),
    )
    .unwrap();
    assert_eq!(
        mutated_reuse_run.calls[0].returned,
        Some(Value::Int(match aliased_expect.calls[0].outcome {
            CallOutcomeExpectation::Return(v) => v,
            _ => unreachable!(),
        })),
        "first call starts pristine"
    );
    let err_reuse = compare_run_against_oracle(&mutated_reuse_run, aliased_expect)
        .expect_err("second call starting from first call's mutated array must be rejected");
    assert!(err_reuse.contains("call 1: return mismatch"), "{err_reuse}");

    // -------------------------------------------------------------------------
    // Control 6: Unsupported parameter form, corrupt class launch failure, and missing/broken JVM
    // cannot count as passing cases.
    // -------------------------------------------------------------------------
    let unsupported_types = [
        Type::Long,
        Type::Object("java/lang/Object".into()),
        Type::Array(Box::new(Type::Int)),
    ];
    let err_unsup = jvm_witness::run(
        &base_dir.join("ctrl-unsupported"),
        TARGET_CLASS,
        &unsupported_types,
        &SLOTS_J_II,
        &[
            Argument::Scalar(Value::Long(1)),
            Argument::Null,
            Argument::Null,
        ],
        &two_calls,
        std::slice::from_ref(&fixture.classes_dir),
    )
    .expect_err("unsupported parameter type java.lang.Object must be refused");
    assert!(
        err_unsup.contains("is not one the JVM run passes"),
        "{err_unsup}"
    );

    // Corrupt target `.class` bytes causing JVM linkage / ClassFormatError before `@end` -> Err.
    let corrupt_cp = base_dir.join("corrupt-classes");
    std::fs::create_dir_all(&corrupt_cp).unwrap();
    std::fs::write(corrupt_cp.join("WideAliasTarget.class"), b"\xca\xfe\xba\xbe\x00").unwrap();
    let err_corrupt = jvm_witness::run(
        &base_dir.join("ctrl-corrupt-class"),
        TARGET_CLASS,
        &types,
        &SLOTS_J_II,
        &[
            Argument::Scalar(Value::Long(WIDE_POS_2POW53_PLUS_1)),
            Argument::Array(vec![Value::Int(10), Value::Int(20)]),
            Argument::Same(1),
        ],
        &two_calls,
        std::slice::from_ref(&corrupt_cp),
    )
    .expect_err("corrupt target class file must fail JVM witness launch");
    assert!(
        err_corrupt.contains("malformed class file")
            || err_corrupt.contains("cannot read")
            || err_corrupt.contains("stopped before its end"),
        "{err_corrupt}"
    );

    // Subprocess-isolated missing-JVM check (`JAVA_HOME` and `PATH` stripped of any JDK).
    let exe = std::env::current_exe().expect("test binary path");
    let test_name = "replay_assertions_reject_copy_narrowed_wide_mislabeled_slot_omitted_throw_state_mutated_reuse_and_bad_launches";
    let no_jvm_dir = base_dir.join("no-jvm-env");
    std::fs::create_dir_all(&no_jvm_dir).unwrap();
    let child_missing = Command::new(&exe)
        .args(["--exact", test_name, "--nocapture"])
        .env("Q205_CHILD_ENV_CONTROL", "missing_jvm")
        .env("JAVA_HOME", &no_jvm_dir)
        .env("PATH", &no_jvm_dir)
        .output()
        .expect("child test process runs");
    assert!(
        child_missing.status.success(),
        "missing_jvm child control failed:\nstdout: {}\nstderr: {}",
        String::from_utf8_lossy(&child_missing.stdout),
        String::from_utf8_lossy(&child_missing.stderr)
    );

    // Subprocess-isolated failing `java` launch check (`JAVA_HOME/lib/modules` exists, `bin/java` fails).
    let fake_jdk = base_dir.join("fake-jdk");
    std::fs::create_dir_all(fake_jdk.join("lib")).unwrap();
    std::fs::create_dir_all(fake_jdk.join("bin")).unwrap();
    std::fs::write(fake_jdk.join("lib/modules"), b"stub").unwrap();
    std::fs::write(fake_jdk.join("release"), b"JAVA_VERSION=\"25.0.5\"\n").unwrap();
    let fake_java = fake_jdk.join("bin/java");
    std::fs::write(
        &fake_java,
        b"#!/bin/sh\necho 'simulated JVM launch failure' >&2\nexit 1\n",
    )
    .unwrap();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&fake_java, std::fs::Permissions::from_mode(0o755)).unwrap();
    }
    let child_broken_launch = Command::new(&exe)
        .args(["--exact", test_name, "--nocapture"])
        .env("Q205_CHILD_ENV_CONTROL", "failing_java_launch")
        .env("JAVA_HOME", &fake_jdk)
        .env("PATH", &no_jvm_dir)
        .output()
        .expect("child broken-launch process runs");
    assert!(
        child_broken_launch.status.success(),
        "failing_java_launch child control failed:\nstdout: {}\nstderr: {}",
        String::from_utf8_lossy(&child_broken_launch.stdout),
        String::from_utf8_lossy(&child_broken_launch.stderr)
    );
}
