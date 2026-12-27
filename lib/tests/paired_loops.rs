//! Focused regression and bounded local driver for paired loop summary reuse against an exhaustive
//! physical JVM reference (Q208).
//!
//! Exercises the VF-164 paired native loop state family alongside `lib/tests/pairing.rs` (leaving
//! `a_second_loop_can_change_a_table_the_two_versions_shared` untouched) while keeping every check
//! independent of assumption/proof caching (`cache = None`), shared static helper stubs
//! (`shared_callees = false`, verified via `calls_as_one_function == 0`), object return policy
//! (primitive `int` parameters and `int` return / exception outcomes), and any-length induction
//! (fixed-size `int[]` arrays created inside the caller):
//!
//! - Shared first loop (`prepare(int[] arr, int seed)`, 72 iterations by default) and second loop
//!   in `observe(int x, int mode)` (6 iterations by default, with writes at late iterations `j == 4`
//!   or `j == 4, 5` strictly beyond low unwind bound `unwind = 2`, and explicitly fully unrollable on
//!   the small second loop at `unwind = 8` while the 72-iteration first loop still requires paired
//!   loop summary reuse).
//! - Fixed-size arrays `primary` and `peer` are allocated inside `observe(int x, int mode)` and
//!   initialized identically (`prepare(primary, x)` followed by `peer = primary.clone()`).
//!   `mode == alias_when` (default `1`) binds `writer = primary` (real alias), while the other mode
//!   binds `writer = peer` (distinct array initialized with the exact same contents).
//!   At `(x == -2, mode != alias_when)`, both versions throw `IllegalArgumentException` so complete
//!   outcome prediction and fresh-JVM enumeration cover exceptions as well as primitive `int` returns.
//! - Each default `tool`-tier `#[test]` compiles only the variant(s) it checks and runs 2–3 native
//!   paired comparisons so every individual test finishes well under the 10 s `tool` threshold:
//!   1. `unchanged_paired_loop_matches_fresh_jvm_and_reuses_first_loop_summary`: 16-cell unchanged
//!      control across `low_unwind = 2` (aggregate multi-loop reuse) and `unwind = 8` (second loop
//!      explicitly unrolled, attributing `summaries_reused >= 1` unambiguously to `prepare`).
//!   2. `one_input_diff_late_aliased_write_isolates_unique_input_against_fresh_jvm`: 16-cell
//!      one-input difference isolating `(x = 1, mode = 1)` (`4067` vs `5206`) while `(x = 1, mode = 0)`
//!      mutates the distinct clone `peer` and agrees (`3897`), plus disposable stale-state, false-refutation,
//!      incomplete-domain, and mismatched-environment negative controls.
//!   3. `restored_late_write_twin_verifies_with_unambiguous_first_loop_reuse`: 16-cell restored
//!      late-write twin (`^ 0x5a` at `j = 4` restored at `j = 5` before reading `primary[x + 2]`).
//!   4. `equivalent_bytecode_diff_twin_verifies_with_unambiguous_first_loop_reuse`: 16-cell
//!      bytecode-distinct equivalent twin (`imul` vs `ishl` + local temporary + split adds, verified
//!      by `.class` SHA-256 and parsed `ClassFile` instruction streams).
//!   5. `vf164_large_unknown_content_table_matches_fresh_jvm_and_isolates_late_write`: `> 64`-cell
//!      (`new int[80]`, `LOOSE_CELLS = 64`) VF-164 unknown-content table companion exercising
//!      `Obj::unknown` content renaming (`heaps::differences` `renamed`) across a second loop.
//!   6. `shortcut_bypass_multi_loop_attribution_and_timeout_controls_are_rejected`: disposable
//!      option/evidence controls rejecting `shared_callees = true` helper shortcutting, ambiguous
//!      multi-loop reuse attribution, and `Unverifiable` timeout/refusal outcomes.
//! - Separate explicit local bounded driver (`explicit_bounded_paired_loop_driver`):
//!   - Fast `< 0.5 s` config/JDK self-check by default during normal `cargo test` runs.
//!   - When explicitly invoked with `Q208_EXTRA_SPEC="..."` or `Q208_BOUNDED_DRIVER=1` (and optional
//!     `Q208_DRIVER_BUDGET_SECS`, `Q208_PER_CHECK_TIMEOUT_SECS`, `Q208_REPORT_JSON`), runs custom
//!     higher-trip / swapped-alias matrices (e.g. `loop2=17;late_iter=13;restore_iter=15;diff_x=-1;alias_when=0`)
//!     under an explicit wall-clock budget and writes a full JSON receipt when requested.
//! - Reopen triggers: edits to `lib/src/bmc/ties.rs`, `lib/src/bmc/loops.rs`,
//!   `lib/src/bmc/loops/heaps.rs`, `lib/src/pairing.rs`, `lib/src/attempts.rs`, or the bound JDK.

use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write as _;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::OnceLock;
use std::time::{Duration, Instant};

use jvmcontract::classfile::{ClassFile, Insn};
use jvmcontract::{equivalence, Engine, Verdict};
use serde::Serialize;
use serde_json::json;

const NO_JBMC: &str = "/nonexistent/jbmc";
const DOMAIN_GUARD: &str = "x >= -2 && x <= 2 && (mode == 0 || mode == 1)";
const ALL_VARIANTS: [VariantKind; 4] = [
    VariantKind::Unchanged,
    VariantKind::OneInputDiff,
    VariantKind::RestoredBeforeObservation,
    VariantKind::EquivalentBytecodeDiff,
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct SuiteConfig {
    array_len: usize,
    loop1_trips: usize,
    loop2_trips: usize,
    late_iter: usize,
    restore_iter: usize,
    diff_x: i32,
    alias_when: i32,
    low_unwind: u32,
    full_small_loop_unwind: u32,
    per_check_timeout_secs: u64,
}

impl Default for SuiteConfig {
    fn default() -> Self {
        Self {
            array_len: 16,
            loop1_trips: 72,
            loop2_trips: 6,
            late_iter: 4,
            restore_iter: 5,
            diff_x: 1,
            alias_when: 1,
            low_unwind: 2,
            full_small_loop_unwind: 8,
            per_check_timeout_secs: 15,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize)]
enum VariantKind {
    Unchanged,
    OneInputDiff,
    RestoredBeforeObservation,
    EquivalentBytecodeDiff,
}

impl VariantKind {
    fn slug(self) -> &'static str {
        match self {
            Self::Unchanged => "unchanged",
            Self::OneInputDiff => "one_input_diff",
            Self::RestoredBeforeObservation => "restored_before_observation",
            Self::EquivalentBytecodeDiff => "equivalent_bytecode_diff",
        }
    }

    fn class_simple(self) -> &'static str {
        match self {
            Self::Unchanged => "UnchangedCase",
            Self::OneInputDiff => "OneInputDiffCase",
            Self::RestoredBeforeObservation => "RestoredCase",
            Self::EquivalentBytecodeDiff => "BytecodeEquivCase",
        }
    }

    fn from_token(raw: &str) -> Self {
        match raw.trim() {
            "unchanged" | "UnchangedCase" => Self::Unchanged,
            "one_input_diff" | "diff" | "OneInputDiffCase" => Self::OneInputDiff,
            "restored" | "restored_before_observation" | "RestoredCase" => {
                Self::RestoredBeforeObservation
            }
            "bytecode" | "equivalent_bytecode_diff" | "BytecodeEquivCase" => {
                Self::EquivalentBytecodeDiff
            }
            other => panic!("unknown Q208 variant token {other}"),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
enum JvmObservation {
    Returned(i32),
    Threw(String),
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
struct InputPoint {
    x: i32,
    mode: i32,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
struct PairedRow {
    input: InputPoint,
    before: JvmObservation,
    after: JvmObservation,
}

#[derive(Clone, Debug, Serialize)]
struct SideEnumeration {
    loaded_class: String,
    loaded_class_sha256: String,
    java_version: String,
    jvm_settings: String,
    observations: Vec<(InputPoint, JvmObservation)>,
}

#[derive(Clone, Debug, Serialize)]
struct LoopEvidence {
    unwind_requested: u32,
    effective_proof_run: Option<String>,
    settled_attempt: Option<String>,
    verdict: String,
    summarized_loops: Vec<String>,
    exhausted_unwinding: Vec<String>,
    first_loop_summarized_on_both_sides: bool,
    second_loop_summarized: bool,
    only_first_loop_summarized: bool,
    second_loop_explicitly_unrolled: bool,
    summaries_reused: u64,
    tied_places_or_reads: u64,
    reuse_attribution: String,
    calls_as_one_function: u64,
    calls_related: u64,
    shortcut_bypassed: bool,
    changed_state_description: String,
}

fn sha256_bytes(bytes: &[u8]) -> String {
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

fn proc_tmp_dir(slug: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join(format!("q208-{slug}-{}", std::process::id()))
}

fn resolve_jdk_tools() -> (PathBuf, PathBuf) {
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
    panic!("JDK tools (javac and java) are required for Q208 paired loop checks");
}

fn admitted_domain() -> Vec<InputPoint> {
    let mut pts = Vec::with_capacity(10);
    for x in -2..=2 {
        for mode in 0..=1 {
            pts.push(InputPoint { x, mode });
        }
    }
    pts
}

/// Independent mathematical specification of every `(variant, side, x, mode)` outcome,
/// derived from the closed-form loop semantics without invoking the checker or the JVM.
fn predict_independent_outcome(
    cfg: &SuiteConfig,
    variant: VariantKind,
    is_after: bool,
    pt: &InputPoint,
) -> JvmObservation {
    assert!((-2..=2).contains(&pt.x) && (0..=1).contains(&pt.mode));
    if pt.x == -2 && pt.mode != cfg.alias_when {
        return JvmObservation::Threw("java.lang.IllegalArgumentException".into());
    }

    let idx = (pt.x + 2) as usize;
    assert!(idx < cfg.array_len);

    let mut last_i_for_idx = None;
    let mut last_i_for_0 = None;
    for i in 0..cfg.loop1_trips {
        if i % cfg.array_len == idx {
            last_i_for_idx = Some(i as i32);
        }
        if i % cfg.array_len == 0 {
            last_i_for_0 = Some(i as i32);
        }
    }
    let init_at = |last_i: Option<i32>| -> i32 {
        match last_i {
            Some(i) => (pt.x * 9) + i * 3 + 7,
            None => 0,
        }
    };
    let mut primary_idx = init_at(last_i_for_idx);
    let primary_0 = init_at(last_i_for_0);
    let mut peer_idx = primary_idx;
    let aliased = pt.mode == cfg.alias_when;

    let mut write_target = |new_val_fn: &dyn Fn(i32) -> i32| {
        if aliased {
            primary_idx = new_val_fn(primary_idx);
        } else {
            peer_idx = new_val_fn(peer_idx);
        }
    };

    assert!(cfg.late_iter > cfg.low_unwind as usize && cfg.late_iter < cfg.loop2_trips);
    match (variant, is_after) {
        (VariantKind::Unchanged, _)
        | (VariantKind::OneInputDiff, false)
        | (VariantKind::EquivalentBytecodeDiff, _) => {
            write_target(&|cur| cur + (pt.x * 4) + 6);
        }
        (VariantKind::OneInputDiff, true) => {
            if pt.x == cfg.diff_x {
                write_target(&|cur| cur + (pt.x * 4) + 73);
            } else {
                write_target(&|cur| cur + (pt.x * 4) + 6);
            }
        }
        (VariantKind::RestoredBeforeObservation, false) => {}
        (VariantKind::RestoredBeforeObservation, true) => {
            let first_flip = cfg.late_iter.max((cfg.low_unwind as usize) + 1);
            assert!(first_flip < cfg.restore_iter && cfg.restore_iter < cfg.loop2_trips);
            write_target(&|cur| cur ^ 0x5a);
            write_target(&|cur| cur ^ 0x5a);
        }
    }
    let _ = peer_idx;
    let ret = if idx == 0 {
        primary_idx * 17 + primary_idx
    } else {
        primary_idx * 17 + primary_0
    };
    JvmObservation::Returned(ret)
}

fn render_variant_java(
    pkg: &str,
    class_name: &str,
    cfg: &SuiteConfig,
    variant: VariantKind,
    is_after: bool,
) -> String {
    let first_flip = cfg.late_iter.max((cfg.low_unwind as usize) + 1);
    assert!(
        cfg.late_iter > cfg.low_unwind as usize && cfg.late_iter < cfg.loop2_trips,
        "late_iter {} must lie strictly between low_unwind {} and loop2_trips {}",
        cfg.late_iter,
        cfg.low_unwind,
        cfg.loop2_trips
    );
    let second_loop_body = match (variant, is_after) {
        (VariantKind::Unchanged, _)
        | (VariantKind::OneInputDiff, false)
        | (VariantKind::EquivalentBytecodeDiff, false) => format!(
            "            if (j == {late}) {{\n                writer[idx] = writer[idx] + (x * 4) + 6;\n            }}",
            late = cfg.late_iter
        ),
        (VariantKind::EquivalentBytecodeDiff, true) => format!(
            "            if (j == {late}) {{\n                int shifted = (x << 2) + 3;\n                writer[idx] += shifted + 3;\n            }}",
            late = cfg.late_iter
        ),
        (VariantKind::OneInputDiff, true) => format!(
            "            if (j == {late}) {{\n                if (x == {dx}) {{\n                    writer[idx] = writer[idx] + (x * 4) + 73;\n                }} else {{\n                    writer[idx] = writer[idx] + (x * 4) + 6;\n                }}\n            }}",
            late = cfg.late_iter,
            dx = cfg.diff_x
        ),
        (VariantKind::RestoredBeforeObservation, false) => {
            "            if (j == -1) {\n                writer[idx] = writer[idx];\n            }"
                .to_string()
        }
        (VariantKind::RestoredBeforeObservation, true) => {
            assert!(first_flip < cfg.restore_iter && cfg.restore_iter < cfg.loop2_trips);
            format!(
                "            if (j == {flip}) {{\n                writer[idx] = writer[idx] ^ 0x5a;\n            }}\n            if (j == {rest}) {{\n                writer[idx] = writer[idx] ^ 0x5a;\n            }}",
                flip = first_flip,
                rest = cfg.restore_iter
            )
        }
    };

    format!(
        r#"package {pkg};

public final class {class_name} {{
    static void prepare(int[] arr, int seed) {{
        for (int i = 0; i < {loop1}; i++) {{
            arr[i % {len}] = ((seed << 3) + seed) + i * 3 + 7;
        }}
    }}

    public static int observe(int x, int mode) {{
        if (x == -2 && mode != {alias_when}) {{
            throw new IllegalArgumentException("distinct-low-edge");
        }}
        int[] primary = new int[{len}];
        prepare(primary, x);
        int[] peer = primary.clone();
        int[] writer = (mode == {alias_when}) ? primary : peer;
        int idx = x + 2;
        for (int j = 0; j < {loop2}; j++) {{
{second_loop_body}
        }}
        return ((primary[idx] << 4) + primary[idx]) + primary[0];
    }}
}}
"#,
        pkg = pkg,
        class_name = class_name,
        loop1 = cfg.loop1_trips,
        len = cfg.array_len,
        alias_when = cfg.alias_when,
        loop2 = cfg.loop2_trips,
        second_loop_body = second_loop_body,
    )
}

const ENUMERATOR_JAVA_SOURCE: &str = r#"
import java.io.InputStream;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.Charset;
import java.security.MessageDigest;
import java.util.Locale;

public final class PhysicalSideEnumerator {
    private static String sha256Resource(String resourcePath) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = PhysicalSideEnumerator.class.getResourceAsStream(resourcePath)) {
            if (in == null) {
                throw new IllegalStateException("missing resource " + resourcePath);
            }
            byte[] buf = new byte[4096];
            int n;
            while ((n = in.read(buf)) > 0) {
                md.update(buf, 0, n);
            }
        }
        StringBuilder sb = new StringBuilder(64);
        for (byte b : md.digest()) {
            sb.append(String.format("%02x", b & 0xff));
        }
        return sb.toString();
    }

    public static void main(String[] args) throws Exception {
        String fqcn = args[0];
        Class<?> cls = Class.forName(fqcn);
        Method observe = cls.getDeclaredMethod("observe", int.class, int.class);
        String resPath = "/" + fqcn.replace('.', '/') + ".class";
        String sha = sha256Resource(resPath);
        String settings = "locale=" + Locale.getDefault().toLanguageTag() + ",charset=" + Charset.defaultCharset().name();
        System.out.println("META\t" + fqcn + "\t" + sha + "\t" + System.getProperty("java.version") + "\t" + settings);
        for (int x = -2; x <= 2; x++) {
            for (int mode = 0; mode <= 1; mode++) {
                String out;
                try {
                    int v = (Integer) observe.invoke(null, x, mode);
                    out = "return:" + v;
                } catch (InvocationTargetException ite) {
                    Throwable cause = ite.getTargetException();
                    out = "threw:" + cause.getClass().getName();
                }
                System.out.println("ROW\t" + x + "\t" + mode + "\t" + out);
            }
        }
    }
}
"#;

struct EnumeratorTools {
    javac_bin: PathBuf,
    java_bin: PathBuf,
    javac_version: String,
    enum_dir: PathBuf,
}

/// Compiles `PhysicalSideEnumerator` once per test process under a PID-namespaced directory so
/// parallel threads share it without contention and separate `nextest` processes never collide.
fn enumerator_tools() -> &'static EnumeratorTools {
    static TOOLS: OnceLock<EnumeratorTools> = OnceLock::new();
    TOOLS.get_or_init(|| {
        let (javac_bin, java_bin) = resolve_jdk_tools();
        let ver_out = Command::new(&javac_bin)
            .arg("-version")
            .output()
            .expect("javac -version runs");
        assert!(ver_out.status.success());
        let javac_version = format!(
            "{}{}",
            String::from_utf8_lossy(&ver_out.stdout),
            String::from_utf8_lossy(&ver_out.stderr)
        )
        .trim()
        .to_string();

        let base = proc_tmp_dir("enumerator");
        let _ = std::fs::remove_dir_all(&base);
        let enum_src = base.join("enum-src");
        let enum_dir = base.join("enum-classes");
        std::fs::create_dir_all(&enum_src).unwrap();
        std::fs::create_dir_all(&enum_dir).unwrap();
        let enum_file = enum_src.join("PhysicalSideEnumerator.java");
        std::fs::write(&enum_file, ENUMERATOR_JAVA_SOURCE).unwrap();
        let enum_out = Command::new(&javac_bin)
            .args(["-g", "-proc:none", "-nowarn", "-d"])
            .arg(&enum_dir)
            .arg(&enum_file)
            .output()
            .expect("javac compiles PhysicalSideEnumerator");
        assert!(
            enum_out.status.success(),
            "javac PhysicalSideEnumerator failed: {}",
            String::from_utf8_lossy(&enum_out.stderr)
        );

        EnumeratorTools {
            javac_bin,
            java_bin,
            javac_version,
            enum_dir,
        }
    })
}

struct BuiltSuite {
    before_dir: PathBuf,
    after_dir: PathBuf,
    enum_dir: PathBuf,
    java_bin: PathBuf,
    javac_version: String,
}

fn compile_suite(
    base_dir: &Path,
    pkg: &str,
    cfg: &SuiteConfig,
    variants: &[VariantKind],
) -> BuiltSuite {
    let tools = enumerator_tools();
    let _ = std::fs::remove_dir_all(base_dir);
    let before_src = base_dir.join("before-src");
    let after_src = base_dir.join("after-src");
    let before_dir = base_dir.join("before-classes");
    let after_dir = base_dir.join("after-classes");
    for d in [&before_src, &after_src, &before_dir, &after_dir] {
        std::fs::create_dir_all(d).unwrap();
    }

    let pkg_rel = pkg.replace('.', "/");
    let mut before_files = Vec::new();
    let mut after_files = Vec::new();
    for &v in variants {
        let b_file = before_src
            .join(&pkg_rel)
            .join(format!("{}.java", v.class_simple()));
        let a_file = after_src
            .join(&pkg_rel)
            .join(format!("{}.java", v.class_simple()));
        std::fs::create_dir_all(b_file.parent().unwrap()).unwrap();
        std::fs::create_dir_all(a_file.parent().unwrap()).unwrap();
        std::fs::write(
            &b_file,
            render_variant_java(pkg, v.class_simple(), cfg, v, false),
        )
        .unwrap();
        std::fs::write(
            &a_file,
            render_variant_java(pkg, v.class_simple(), cfg, v, true),
        )
        .unwrap();
        before_files.push(b_file);
        after_files.push(a_file);
    }

    for (files, out_dir, label) in [
        (&before_files, &before_dir, "before"),
        (&after_files, &after_dir, "after"),
    ] {
        let out = Command::new(&tools.javac_bin)
            .args(["-g", "-parameters", "-proc:none", "-nowarn", "-d"])
            .arg(out_dir)
            .args(files)
            .output()
            .expect("javac compiles synthetic paired-loop classes");
        assert!(
            out.status.success(),
            "javac {label} failed: {}",
            String::from_utf8_lossy(&out.stderr)
        );
    }

    BuiltSuite {
        before_dir,
        after_dir,
        enum_dir: tools.enum_dir.clone(),
        java_bin: tools.java_bin.clone(),
        javac_version: tools.javac_version.clone(),
    }
}

/// Runs one original build (`before` or `after`) in its own separate fresh JVM process under fixed
/// locale/charset/heap flags and enumerates every admitted input in deterministic order.
fn enumerate_side_in_fresh_jvm(
    suite: &BuiltSuite,
    side_classes: &Path,
    fqcn: &str,
) -> SideEnumeration {
    let cp = std::env::join_paths([&suite.enum_dir, &side_classes.to_path_buf()]).unwrap();
    let out = Command::new(&suite.java_bin)
        .args([
            "-Xmx128m",
            "-XX:+UseSerialGC",
            "-XX:TieredStopAtLevel=1",
            "-XX:-UsePerfData",
            "-Duser.language=en",
            "-Duser.country=US",
            "-Dfile.encoding=UTF-8",
            "-cp",
        ])
        .arg(&cp)
        .arg("PhysicalSideEnumerator")
        .arg(fqcn)
        .output()
        .expect("fresh JVM enumerator runs");
    assert!(
        out.status.success(),
        "PhysicalSideEnumerator failed on {fqcn}: {}",
        String::from_utf8_lossy(&out.stderr)
    );

    let text = String::from_utf8(out.stdout).unwrap();
    let mut meta: Option<(String, String, String, String)> = None;
    let mut observations = Vec::new();
    for line in text.lines() {
        let cols: Vec<&str> = line.split('\t').collect();
        match cols.first().copied() {
            Some("META") => {
                assert_eq!(cols.len(), 5, "bad META line: {line}");
                meta = Some((
                    cols[1].into(),
                    cols[2].into(),
                    cols[3].into(),
                    cols[4].into(),
                ));
            }
            Some("ROW") => {
                assert_eq!(cols.len(), 4, "bad ROW line: {line}");
                let pt = InputPoint {
                    x: cols[1].parse().unwrap(),
                    mode: cols[2].parse().unwrap(),
                };
                let obs = if let Some(v) = cols[3].strip_prefix("return:") {
                    JvmObservation::Returned(v.parse().unwrap())
                } else if let Some(cls) = cols[3].strip_prefix("threw:") {
                    JvmObservation::Threw(cls.into())
                } else {
                    panic!("bad ROW observation {}", cols[3]);
                };
                observations.push((pt, obs));
            }
            other => panic!("unexpected enumerator line {other:?}: {line}"),
        }
    }
    let (loaded_class, loaded_class_sha256, java_version, jvm_settings) =
        meta.expect("META line present");
    let disk_sha = sha256_file(&side_classes.join(format!("{}.class", fqcn.replace('.', "/"))));
    assert_eq!(loaded_class, fqcn);
    assert_eq!(
        loaded_class_sha256, disk_sha,
        "JVM loaded different class bytes from disk for {fqcn}"
    );
    SideEnumeration {
        loaded_class,
        loaded_class_sha256,
        java_version,
        jvm_settings,
        observations,
    }
}

/// Pairs the two separate fresh-JVM enumerations, enforcing exact admitted domain, complete ordered
/// pairs of observations, identical JVM environment settings, and agreement with independent predictions.
fn pair_and_verify_enumerations(
    expected_domain: &[InputPoint],
    before_enum: &SideEnumeration,
    after_enum: &SideEnumeration,
    predicted_before: &[(InputPoint, JvmObservation)],
    predicted_after: &[(InputPoint, JvmObservation)],
) -> Result<Vec<PairedRow>, String> {
    if before_enum.java_version != after_enum.java_version
        || before_enum.jvm_settings != after_enum.jvm_settings
    {
        return Err(format!(
            "environment mismatch between fresh JVM runs: before=({}, {}) vs after=({}, {})",
            before_enum.java_version,
            before_enum.jvm_settings,
            after_enum.java_version,
            after_enum.jvm_settings
        ));
    }
    let b_pts: Vec<InputPoint> = before_enum
        .observations
        .iter()
        .map(|(p, _)| p.clone())
        .collect();
    let a_pts: Vec<InputPoint> = after_enum
        .observations
        .iter()
        .map(|(p, _)| p.clone())
        .collect();
    if b_pts != expected_domain || a_pts != expected_domain {
        return Err(format!(
            "domain/order mismatch: expected {} ordered admitted points, got before={} after={}",
            expected_domain.len(),
            b_pts.len(),
            a_pts.len()
        ));
    }
    if before_enum.observations != predicted_before {
        return Err(format!(
            "before JVM observations diverged from independent prediction: got {:?}, predicted {:?}",
            before_enum.observations, predicted_before
        ));
    }
    if after_enum.observations != predicted_after {
        return Err(format!(
            "after JVM observations diverged from independent prediction: got {:?}, predicted {:?}",
            after_enum.observations, predicted_after
        ));
    }
    Ok(before_enum
        .observations
        .iter()
        .zip(&after_enum.observations)
        .map(|((p, b_obs), (_, a_obs))| PairedRow {
            input: p.clone(),
            before: b_obs.clone(),
            after: a_obs.clone(),
        })
        .collect())
}

fn differing_points(rows: &[PairedRow]) -> Vec<InputPoint> {
    rows.iter()
        .filter(|r| r.before != r.after)
        .map(|r| r.input.clone())
        .collect()
}

fn run_paired_native_check_with_timeout(
    suite: &BuiltSuite,
    work_dir: &Path,
    fqcn: &str,
    unwind: u32,
    shared_callees: bool,
    timeout_seconds: u64,
) -> equivalence::Outcome {
    let mut o = equivalence::Options::new(
        &suite.before_dir,
        &suite.after_dir,
        &format!("{fqcn}#observe"),
    );
    o.engine = Engine::Native;
    o.jbmc = NO_JBMC.into();
    o.assume = Some(DOMAIN_GUARD.into());
    o.unwind = unwind;
    o.shared_callees = shared_callees;
    o.cache = None;
    o.timeout_seconds = timeout_seconds;
    o.work = Some(work_dir.to_path_buf());
    equivalence::run(&o).expect("native paired check executes")
}

fn run_paired_native_check(
    suite: &BuiltSuite,
    work_dir: &Path,
    fqcn: &str,
    unwind: u32,
    shared_callees: bool,
) -> equivalence::Outcome {
    run_paired_native_check_with_timeout(suite, work_dir, fqcn, unwind, shared_callees, 15)
}

fn extract_loop_evidence(
    outcome: &equivalence::Outcome,
    fqcn: &str,
    unwind: u32,
    changed_state_description: &str,
) -> LoopEvidence {
    let search = outcome
        .search
        .as_ref()
        .expect("native search metadata present");
    let native = search.native.as_ref().expect("native stats present");
    // Select the effective answered proof run, ignoring any trailing vacuity/outside-change probe runs.
    let proof_run = search
        .runs
        .iter()
        .rev()
        .find(|r| r.purpose == "proof" && r.attempt.as_ref().is_none_or(|a| a.answered))
        .or_else(|| search.runs.iter().rev().find(|r| r.purpose == "proof"));
    let effective_proof_run = proof_run.map(|r| format!("purpose={},ended={}", r.purpose, r.ended));
    let settled_attempt = proof_run
        .and_then(|r| r.attempt.as_ref())
        .map(|a| format!("{}@unwind={} (answered={})", a.loops, a.unwind, a.answered));
    let exhausted_unwinding: Vec<String> = native
        .exhausted_unwinding
        .iter()
        .map(|e| format!("{}.{} at pc {} (unwind {})", e.class, e.method, e.pc, e.unwind))
        .collect();

    let before_prepare_prefix = format!("before.{fqcn}.prepare at pc ");
    let after_prepare_prefix = format!("{fqcn}.prepare at pc ");
    let before_observe_prefix = format!("before.{fqcn}.observe at pc ");
    let after_observe_prefix = format!("{fqcn}.observe at pc ");

    let first_loop_summarized_on_both_sides = native
        .loops
        .iter()
        .any(|l| l.starts_with(&before_prepare_prefix))
        && native
            .loops
            .iter()
            .any(|l| l.starts_with(&after_prepare_prefix));
    let second_loop_summarized = native
        .loops
        .iter()
        .any(|l| l.starts_with(&before_observe_prefix) || l.starts_with(&after_observe_prefix));
    let only_first_loop_summarized = first_loop_summarized_on_both_sides
        && !second_loop_summarized
        && native
            .loops
            .iter()
            .all(|l| l.starts_with(&before_prepare_prefix) || l.starts_with(&after_prepare_prefix));
    let second_loop_in_final_exhausted = native
        .exhausted_unwinding
        .iter()
        .any(|e| e.method == "observe" && e.class.ends_with(fqcn));
    let second_loop_explicitly_unrolled =
        !second_loop_summarized && !second_loop_in_final_exhausted;
    let reuse_attribution = if native.summaries_reused == 0 {
        "none".into()
    } else if only_first_loop_summarized {
        "unambiguous:first_loop_only(prepare)".into()
    } else {
        "aggregate_across_summarized_loops(prepare+observe; per-loop split not exposed by bmc::Stats)".into()
    };

    LoopEvidence {
        unwind_requested: unwind,
        effective_proof_run,
        settled_attempt,
        verdict: format!("{:?}", outcome.verdict),
        summarized_loops: native.loops.clone(),
        exhausted_unwinding,
        first_loop_summarized_on_both_sides,
        second_loop_summarized,
        only_first_loop_summarized,
        second_loop_explicitly_unrolled,
        summaries_reused: native.summaries_reused,
        tied_places_or_reads: native.tied,
        reuse_attribution,
        calls_as_one_function: native.calls_as_one_function,
        calls_related: native.calls_related,
        shortcut_bypassed: native.calls_as_one_function == 0
            && native.calls_related == 0
            && !native.calls_as_written,
        changed_state_description: changed_state_description.into(),
    }
}

/// Validates a native checker verdict against the complete fresh-JVM paired table:
/// - `Verified` requires ZERO concrete differences across the complete table (any difference is a contradiction).
/// - `Violation` requires a JVM-replayed counterexample whose `(x, mode)` lies inside the full guard AND
///   actually differs between `before` and `after` in the complete table.
/// - `Unverifiable` is safe (never a contradiction), though it remains unresolved and cannot validate reuse.
fn validate_checker_against_table(
    verdict: Verdict,
    counterexample_values: Option<&[String]>,
    replayed_on_jvm: bool,
    rows: &[PairedRow],
) -> Result<(), String> {
    let diffs = differing_points(rows);
    match verdict {
        Verdict::Verified => {
            if !diffs.is_empty() {
                return Err(format!(
                    "contradiction: checker reported Verified, but fresh JVM oracle differs at {:?}",
                    diffs
                ));
            }
            Ok(())
        }
        Verdict::Violation => {
            if !replayed_on_jvm {
                return Err("claimed Violation lacks confirmed JVM replay".into());
            }
            let vals = counterexample_values
                .ok_or_else(|| "claimed Violation lacks counterexample values".to_string())?;
            if vals.len() != 2 {
                return Err(format!("expected 2 argument values (x, mode), got {vals:?}"));
            }
            let x: i32 = vals[0]
                .parse()
                .map_err(|_| format!("unparseable x in witness: {vals:?}"))?;
            let mode: i32 = vals[1]
                .parse()
                .map_err(|_| format!("unparseable mode in witness: {vals:?}"))?;
            if !((-2..=2).contains(&x) && (0..=1).contains(&mode)) {
                return Err(format!(
                    "witness (x={x}, mode={mode}) violates domain guard `{DOMAIN_GUARD}`"
                ));
            }
            let row = rows
                .iter()
                .find(|r| r.input == InputPoint { x, mode })
                .ok_or_else(|| format!("witness (x={x}, mode={mode}) missing from domain table"))?;
            if row.before == row.after {
                return Err(format!(
                    "false difference: checker refuted at (x={x}, mode={mode}), where both original builds give {:?}",
                    row.before
                ));
            }
            Ok(())
        }
        Verdict::Unverifiable => Ok(()),
    }
}

/// Enforces that positive paired loop reuse is genuinely exercised:
/// - Rejects `Unverifiable` (a timeout or refusal cannot validate reuse) and `Violation`.
/// - Rejects runs where `call_as_one_function` bypassed the shared first loop instead of summarizing it.
/// - Requires `first_loop_summarized_on_both_sides`, `summaries_reused >= 1`, and `tied_places_or_reads >= 1`.
fn validate_positive_paired_reuse(ev: &LoopEvidence) -> Result<(), String> {
    if ev.verdict != "Verified" {
        return Err(format!(
            "timeout, refusal, or non-Verified outcome ({}) cannot validate paired loop reuse",
            ev.verdict
        ));
    }
    if !ev.shortcut_bypassed {
        return Err(format!(
            "shared-callee shortcut was NOT bypassed (calls_as_one_function={}, calls_related={})",
            ev.calls_as_one_function, ev.calls_related
        ));
    }
    if !ev.first_loop_summarized_on_both_sides {
        return Err(format!(
            "shared first loop `prepare` was not summarized on both sides: {:?}",
            ev.summarized_loops
        ));
    }
    if ev.summaries_reused < 1 || ev.tied_places_or_reads < 1 {
        return Err(format!(
            "no paired loop summary reuse recorded (summaries_reused={}, tied={})",
            ev.summaries_reused, ev.tied_places_or_reads
        ));
    }
    Ok(())
}

/// Tying positive reuse unambiguously to `prepare` requires `prepare` to be the ONLY summarized loop
/// in the run (with the second loop `observe` explicitly unrolled rather than summarized), because
/// `bmc::Stats::summaries_reused` is an aggregate across the run.
fn validate_unambiguous_first_loop_paired_reuse(ev: &LoopEvidence) -> Result<(), String> {
    validate_positive_paired_reuse(ev)?;
    if !ev.only_first_loop_summarized || !ev.second_loop_explicitly_unrolled {
        return Err(format!(
            "cannot attribute aggregate summaries_reused={} unambiguously to `prepare` while other loops are summarized: {:?}",
            ev.summaries_reused, ev.summarized_loops
        ));
    }
    if ev.reuse_attribution != "unambiguous:first_loop_only(prepare)" {
        return Err(format!(
            "unexpected reuse_attribution: {}",
            ev.reuse_attribution
        ));
    }
    Ok(())
}

fn verify_distinct_observe_bytecode(before_class_path: &Path, after_class_path: &Path) {
    let b_bytes = std::fs::read(before_class_path).unwrap();
    let a_bytes = std::fs::read(after_class_path).unwrap();
    assert_ne!(
        sha256_bytes(&b_bytes),
        sha256_bytes(&a_bytes),
        "equivalent_bytecode_diff .class digests must differ"
    );
    let b_cf = ClassFile::parse(&b_bytes).unwrap();
    let a_cf = ClassFile::parse(&a_bytes).unwrap();
    let insns_of = |cf: &ClassFile| -> Vec<String> {
        let m = cf
            .methods
            .iter()
            .find(|m| m.name == "observe" && m.descriptor == "(II)I")
            .expect("observe(II)I exists");
        m.code
            .as_ref()
            .unwrap()
            .instructions()
            .unwrap()
            .into_iter()
            .map(|(_, insn)| format!("{insn:?}"))
            .collect()
    };
    let b_insns = insns_of(&b_cf);
    let a_insns = insns_of(&a_cf);
    assert_ne!(
        b_insns, a_insns,
        "equivalent_bytecode_diff observe(II)I instruction streams must differ"
    );
    let has_mul = |cf: &ClassFile| -> bool {
        let m = cf.methods.iter().find(|m| m.name == "observe").unwrap();
        m.code
            .as_ref()
            .unwrap()
            .instructions()
            .unwrap()
            .into_iter()
            .any(|(_, i)| matches!(i, Insn::Arith(jvmcontract::classfile::ArithOp::Mul, _)))
    };
    assert!(has_mul(&b_cf) && !has_mul(&a_cf));
}

struct EvaluatedVariant {
    before_enum: SideEnumeration,
    after_enum: SideEnumeration,
    rows: Vec<PairedRow>,
    report: serde_json::Value,
}

fn evaluate_compiled_variant(
    suite: &BuiltSuite,
    base_dir: &Path,
    pkg: &str,
    cfg: &SuiteConfig,
    variant: VariantKind,
    deadline: Option<Instant>,
) -> EvaluatedVariant {
    if let Some(dl) = deadline {
        assert!(
            Instant::now() < dl,
            "bounded driver wall-clock budget exceeded before starting {}",
            variant.slug()
        );
    }
    let domain = admitted_domain();
    let pkg_rel = pkg.replace('.', "/");
    if variant == VariantKind::EquivalentBytecodeDiff {
        verify_distinct_observe_bytecode(
            &suite
                .before_dir
                .join(&pkg_rel)
                .join(format!("{}.class", variant.class_simple())),
            &suite
                .after_dir
                .join(&pkg_rel)
                .join(format!("{}.class", variant.class_simple())),
        );
    }

    let fqcn = format!("{pkg}.{}", variant.class_simple());
    let pred_before: Vec<_> = domain
        .iter()
        .map(|pt| {
            (
                pt.clone(),
                predict_independent_outcome(cfg, variant, false, pt),
            )
        })
        .collect();
    let pred_after: Vec<_> = domain
        .iter()
        .map(|pt| {
            (
                pt.clone(),
                predict_independent_outcome(cfg, variant, true, pt),
            )
        })
        .collect();

    let before_enum = enumerate_side_in_fresh_jvm(suite, &suite.before_dir, &fqcn);
    let after_enum = enumerate_side_in_fresh_jvm(suite, &suite.after_dir, &fqcn);
    let rows = pair_and_verify_enumerations(
        &domain,
        &before_enum,
        &after_enum,
        &pred_before,
        &pred_after,
    )
    .unwrap_or_else(|e| panic!("{fqcn} fresh-JVM enumeration check failed: {e}"));

    let diffs = differing_points(&rows);
    match variant {
        VariantKind::OneInputDiff => {
            assert_eq!(
                diffs,
                vec![InputPoint {
                    x: cfg.diff_x,
                    mode: cfg.alias_when,
                }],
                "one_input_diff must isolate the unique aliased input (x={}, mode={})",
                cfg.diff_x,
                cfg.alias_when
            );
        }
        VariantKind::Unchanged
        | VariantKind::RestoredBeforeObservation
        | VariantKind::EquivalentBytecodeDiff => {
            assert!(
                diffs.is_empty(),
                "equivalent twin {variant:?} must have zero concrete differences, found {diffs:?}"
            );
        }
    }

    let state_desc = match variant {
        VariantKind::Unchanged => format!(
            "Loop 1 (`prepare`, {} trips) writes `primary[0..{}]`, cloned into distinct `peer`; Loop 2 (`observe`, {} trips) writes `writer[x+2]` identically at j={}",
            cfg.loop1_trips, cfg.array_len, cfg.loop2_trips, cfg.late_iter
        ),
        VariantKind::OneInputDiff => format!(
            "Loop 1 (`prepare`) shared; Loop 2 (`observe`) diverges at j={} for x={}, observable on `primary[x+2]` iff mode=={} (real alias)",
            cfg.late_iter, cfg.diff_x, cfg.alias_when
        ),
        VariantKind::RestoredBeforeObservation => format!(
            "Loop 1 (`prepare`) shared; Loop 2 (`observe`) flips `writer[x+2] ^ 0x5a` at j={} and restores `^ 0x5a` at j={} before reading `primary[x+2]`",
            cfg.late_iter.max((cfg.low_unwind as usize) + 1),
            cfg.restore_iter
        ),
        VariantKind::EquivalentBytecodeDiff => format!(
            "Loop 1 (`prepare`) shared; Loop 2 (`observe`) writes `writer[x+2] + 4*x + 6` at j={} via `imul` (before) vs `ishl` + split add (after)",
            cfg.late_iter
        ),
    };

    let timeout_for = |dl: Option<Instant>| -> u64 {
        match dl {
            Some(d) => {
                let rem = d.saturating_duration_since(Instant::now()).as_secs();
                assert!(
                    rem >= 1,
                    "bounded driver wall-clock budget exhausted during {}",
                    variant.slug()
                );
                rem.min(cfg.per_check_timeout_secs)
            }
            None => cfg.per_check_timeout_secs,
        }
    };

    let low_out = run_paired_native_check_with_timeout(
        suite,
        &base_dir.join("work-low").join(variant.slug()),
        &fqcn,
        cfg.low_unwind,
        false,
        timeout_for(deadline),
    );
    let low_vals = low_out.counterexample.as_ref().map(|c| c.values.clone());
    let low_replayed = low_out
        .replay
        .as_ref()
        .is_some_and(|r| r.by == "jvm" && r.reproduced);
    validate_checker_against_table(low_out.verdict, low_vals.as_deref(), low_replayed, &rows)
        .unwrap_or_else(|e| panic!("{fqcn} low-bound check disagreed with JVM table: {e}"));
    let low_ev = extract_loop_evidence(&low_out, &fqcn, cfg.low_unwind, &state_desc);
    assert!(
        low_ev.shortcut_bypassed,
        "{fqcn} low-bound must bypass shared-callee shortcut: {low_ev:?}"
    );

    let full_out = run_paired_native_check_with_timeout(
        suite,
        &base_dir.join("work-full-small").join(variant.slug()),
        &fqcn,
        cfg.full_small_loop_unwind,
        false,
        timeout_for(deadline),
    );
    let full_vals = full_out.counterexample.as_ref().map(|c| c.values.clone());
    let full_replayed = full_out
        .replay
        .as_ref()
        .is_some_and(|r| r.by == "jvm" && r.reproduced);
    validate_checker_against_table(full_out.verdict, full_vals.as_deref(), full_replayed, &rows)
        .unwrap_or_else(|e| panic!("{fqcn} explicit-unroll check disagreed with JVM table: {e}"));
    let full_ev = extract_loop_evidence(&full_out, &fqcn, cfg.full_small_loop_unwind, &state_desc);
    assert!(
        full_ev.shortcut_bypassed,
        "{fqcn} explicit-unroll must bypass shared-callee shortcut: {full_ev:?}"
    );
    assert!(
        full_ev.second_loop_explicitly_unrolled,
        "{fqcn} at unwind={} must explicitly unroll the {}-trip second loop rather than summarizing it: {full_ev:?}",
        cfg.full_small_loop_unwind,
        cfg.loop2_trips
    );

    match variant {
        VariantKind::Unchanged => {
            assert_eq!(low_out.verdict, Verdict::Verified, "{}", low_out.output);
            validate_positive_paired_reuse(&low_ev).unwrap();
            assert!(
                low_ev.second_loop_summarized
                    && !low_ev.only_first_loop_summarized
                    && low_ev
                        .reuse_attribution
                        .starts_with("aggregate_across_summarized_loops"),
                "unchanged at low unwind must distinguish summarized second loop from unambiguous per-loop reuse attribution: {low_ev:?}"
            );
            assert_eq!(full_out.verdict, Verdict::Verified, "{}", full_out.output);
            validate_unambiguous_first_loop_paired_reuse(&full_ev).unwrap();
        }
        VariantKind::OneInputDiff => {
            assert_ne!(
                low_out.verdict,
                Verdict::Verified,
                "contradiction: one_input_diff must never verify at low unwind"
            );
            assert_eq!(
                full_out.verdict,
                Verdict::Violation,
                "explicit small-loop unroll must refute one_input_diff: {}",
                full_out.output
            );
            assert_eq!(
                full_vals.as_deref(),
                Some([cfg.diff_x.to_string(), cfg.alias_when.to_string()].as_slice()),
                "witness must isolate the unique differing input"
            );
        }
        VariantKind::RestoredBeforeObservation | VariantKind::EquivalentBytecodeDiff => {
            assert!(
                matches!(low_out.verdict, Verdict::Verified | Verdict::Unverifiable),
                "equivalent twin {variant:?} must not falsely refute at low unwind: {}",
                low_out.output
            );
            assert!(low_ev.first_loop_summarized_on_both_sides && low_ev.summaries_reused >= 1);
            assert_eq!(full_out.verdict, Verdict::Verified, "{}", full_out.output);
            validate_unambiguous_first_loop_paired_reuse(&full_ev).unwrap();
        }
    }

    let report = json!({
        "fqcn": fqcn,
        "beforeClassSha256": before_enum.loaded_class_sha256,
        "afterClassSha256": after_enum.loaded_class_sha256,
        "javaVersion": before_enum.java_version,
        "jvmSettings": before_enum.jvm_settings,
        "differingInputs": diffs,
        "rows": rows,
        "lowUnwindCheck": low_ev,
        "explicitSmallLoopUnrollCheck": full_ev,
    });
    EvaluatedVariant {
        before_enum,
        after_enum,
        rows,
        report,
    }
}

fn check_single_variant(slug: &str, pkg: &str, cfg: &SuiteConfig, variant: VariantKind) -> EvaluatedVariant {
    let base_dir = proc_tmp_dir(slug);
    let suite = compile_suite(&base_dir, pkg, cfg, &[variant]);
    evaluate_compiled_variant(&suite, &base_dir, pkg, cfg, variant, None)
}

#[derive(Clone, Debug)]
struct ParsedExtraSpec {
    cfg: SuiteConfig,
    variants: Vec<VariantKind>,
}

fn parse_extra_spec(raw: &str) -> ParsedExtraSpec {
    let mut cfg = SuiteConfig::default();
    let mut variants = ALL_VARIANTS.to_vec();
    for part in raw.split(';') {
        let part = part.trim();
        if part.is_empty() {
            continue;
        }
        let (k, v) = part
            .split_once('=')
            .unwrap_or_else(|| panic!("expected key=value in Q208_EXTRA_SPEC, got {part}"));
        match k.trim() {
            "len" | "array_len" => cfg.array_len = v.trim().parse().unwrap(),
            "loop1" => cfg.loop1_trips = v.trim().parse().unwrap(),
            "loop2" => cfg.loop2_trips = v.trim().parse().unwrap(),
            "late_iter" => cfg.late_iter = v.trim().parse().unwrap(),
            "restore_iter" => cfg.restore_iter = v.trim().parse().unwrap(),
            "diff_x" => cfg.diff_x = v.trim().parse().unwrap(),
            "alias_when" => cfg.alias_when = v.trim().parse().unwrap(),
            "low_unwind" => cfg.low_unwind = v.trim().parse().unwrap(),
            "full_unwind" => cfg.full_small_loop_unwind = v.trim().parse().unwrap(),
            "timeout" => cfg.per_check_timeout_secs = v.trim().parse().unwrap(),
            "variants" => {
                variants = v
                    .split(',')
                    .filter(|s| !s.trim().is_empty())
                    .map(VariantKind::from_token)
                    .collect();
                assert!(!variants.is_empty(), "variants list in Q208_EXTRA_SPEC cannot be empty");
            }
            other => panic!("unknown Q208_EXTRA_SPEC key {other}"),
        }
    }
    if cfg.restore_iter <= cfg.late_iter {
        cfg.restore_iter = cfg.late_iter + 1;
    }
    if cfg.loop2_trips <= cfg.restore_iter {
        cfg.loop2_trips = cfg.restore_iter + 1;
    }
    if (cfg.full_small_loop_unwind as usize) < cfg.loop2_trips + 1 {
        cfg.full_small_loop_unwind = (cfg.loop2_trips + 2) as u32;
    }
    if cfg.loop1_trips <= cfg.full_small_loop_unwind as usize + 16 {
        cfg.loop1_trips = cfg.full_small_loop_unwind as usize + 32;
    }
    ParsedExtraSpec { cfg, variants }
}

/// Runs a multi-variant matrix in bounded chunks of at most 2 concurrent worker threads under an
/// explicit wall-clock deadline (`deadline`), used by the separate local bounded driver.
fn run_bounded_variant_matrix(
    base_dir: &Path,
    pkg: &str,
    cfg: &SuiteConfig,
    variants: &[VariantKind],
    deadline: Instant,
) -> serde_json::Value {
    let suite = compile_suite(base_dir, pkg, cfg, variants);
    let mut variant_reports = BTreeMap::new();

    for chunk in variants.chunks(2) {
        let chunk_results: Vec<(VariantKind, serde_json::Value)> = std::thread::scope(|s| {
            let handles: Vec<_> = chunk
                .iter()
                .copied()
                .map(|variant| {
                    let suite_ref = &suite;
                    s.spawn(move || {
                        let ev = evaluate_compiled_variant(
                            suite_ref,
                            base_dir,
                            pkg,
                            cfg,
                            variant,
                            Some(deadline),
                        );
                        (variant, ev.report)
                    })
                })
                .collect();
            handles.into_iter().map(|h| h.join().unwrap()).collect()
        });
        for (variant, rep) in chunk_results {
            variant_reports.insert(variant.slug().to_string(), rep);
        }
    }

    json!({
        "package": pkg,
        "config": {
            "arrayLen": cfg.array_len,
            "loop1Trips": cfg.loop1_trips,
            "loop2Trips": cfg.loop2_trips,
            "lateIter": cfg.late_iter,
            "restoreIter": cfg.restore_iter,
            "diffX": cfg.diff_x,
            "aliasWhen": cfg.alias_when,
            "lowUnwind": cfg.low_unwind,
            "fullSmallLoopUnwind": cfg.full_small_loop_unwind,
            "perCheckTimeoutSecs": cfg.per_check_timeout_secs,
            "domainGuard": DOMAIN_GUARD,
        },
        "javac": suite.javac_version,
        "variants": variant_reports,
    })
}

#[test]
fn unchanged_paired_loop_matches_fresh_jvm_and_reuses_first_loop_summary() {
    jvmcontract::tool_tier!();
    let cfg = SuiteConfig::default();
    let ev = check_single_variant("t1-unchanged", "app.q208.small", &cfg, VariantKind::Unchanged);
    assert_eq!(ev.rows.len(), 10);
    assert!(differing_points(&ev.rows).is_empty());
}

#[test]
fn one_input_diff_late_aliased_write_isolates_unique_input_against_fresh_jvm() {
    jvmcontract::tool_tier!();
    let cfg = SuiteConfig::default();
    let ev = check_single_variant(
        "t2-one-input-diff",
        "app.q208.small",
        &cfg,
        VariantKind::OneInputDiff,
    );
    let domain = admitted_domain();
    let pred_b: Vec<_> = domain
        .iter()
        .map(|pt| {
            (
                pt.clone(),
                predict_independent_outcome(&cfg, VariantKind::OneInputDiff, false, pt),
            )
        })
        .collect();
    let pred_a: Vec<_> = domain
        .iter()
        .map(|pt| {
            (
                pt.clone(),
                predict_independent_outcome(&cfg, VariantKind::OneInputDiff, true, pt),
            )
        })
        .collect();

    // Confirm 9 of 10 rows agree and only `(x = 1, mode = 1)` differs (`4067` vs `5206`):
    let agreeing_count = ev.rows.iter().filter(|r| r.before == r.after).count();
    assert_eq!(agreeing_count, 9);
    assert_eq!(
        differing_points(&ev.rows),
        vec![InputPoint { x: 1, mode: 1 }]
    );

    // Disposable negative control 1: simulated stale-state answer ignoring the late write at `j == 4`
    // (NOT a production defect) is caught even though all other 9 of 10 rows agree.
    let mut stale_after_enum = ev.after_enum.clone();
    for (pt, obs) in &mut stale_after_enum.observations {
        if *pt == (InputPoint { x: 1, mode: 1 }) {
            *obs = predict_independent_outcome(&cfg, VariantKind::OneInputDiff, false, pt);
        }
    }
    let err_stale_enum = pair_and_verify_enumerations(
        &domain,
        &ev.before_enum,
        &stale_after_enum,
        &pred_b,
        &pred_a,
    )
    .expect_err("simulated disposable stale-state observation ignoring late write must be caught");
    assert!(
        err_stale_enum.contains("after JVM observations diverged from independent prediction"),
        "{err_stale_enum}"
    );

    let err_stale_verified =
        validate_checker_against_table(Verdict::Verified, None, false, &ev.rows).expect_err(
            "simulated disposable Verified answer ignoring late write must be rejected as contradiction",
        );
    assert!(
        err_stale_verified.contains("contradiction: checker reported Verified"),
        "{err_stale_verified}"
    );

    // Disposable negative control 2: false refutation at distinct-array twin `(1, 0)`, outside guard,
    // or without confirmed JVM replay.
    let err_distinct_twin_refute = validate_checker_against_table(
        Verdict::Violation,
        Some(&["1".to_string(), "0".to_string()]),
        true,
        &ev.rows,
    )
    .expect_err("false refutation at distinct-array input (x=1, mode=0) must be rejected");
    assert!(
        err_distinct_twin_refute.contains("false difference"),
        "{err_distinct_twin_refute}"
    );

    let err_outside_guard = validate_checker_against_table(
        Verdict::Violation,
        Some(&["5".to_string(), "1".to_string()]),
        true,
        &ev.rows,
    )
    .expect_err("witness outside domain guard must be rejected");
    assert!(
        err_outside_guard.contains("violates domain guard"),
        "{err_outside_guard}"
    );

    let err_unreplayed = validate_checker_against_table(
        Verdict::Violation,
        Some(&["1".to_string(), "1".to_string()]),
        false,
        &ev.rows,
    )
    .expect_err("unreplayed Violation must be rejected");
    assert!(
        err_unreplayed.contains("lacks confirmed JVM replay"),
        "{err_unreplayed}"
    );

    // Disposable negative control 3: incomplete domain (9 of 10 rows) and mismatched JVM settings.
    let mut truncated_after = ev.after_enum.clone();
    truncated_after
        .observations
        .retain(|(pt, _)| *pt != InputPoint { x: 1, mode: 1 });
    let err_truncated = pair_and_verify_enumerations(
        &domain,
        &ev.before_enum,
        &truncated_after,
        &pred_b,
        &pred_a,
    )
    .expect_err("incomplete domain omitting (x=1, mode=1) must be rejected");
    assert!(
        err_truncated.contains("domain/order mismatch"),
        "{err_truncated}"
    );

    let mut env_mismatch_after = ev.after_enum;
    env_mismatch_after.jvm_settings = "locale=tr-TR,charset=ISO-8859-1".into();
    let err_env = pair_and_verify_enumerations(
        &domain,
        &ev.before_enum,
        &env_mismatch_after,
        &pred_b,
        &pred_a,
    )
    .expect_err("mismatched JVM environment settings must be rejected");
    assert!(err_env.contains("environment mismatch"), "{err_env}");
}

#[test]
fn restored_late_write_twin_verifies_with_unambiguous_first_loop_reuse() {
    jvmcontract::tool_tier!();
    let cfg = SuiteConfig::default();
    let ev = check_single_variant(
        "t3-restored",
        "app.q208.small",
        &cfg,
        VariantKind::RestoredBeforeObservation,
    );
    assert!(differing_points(&ev.rows).is_empty());
}

#[test]
fn equivalent_bytecode_diff_twin_verifies_with_unambiguous_first_loop_reuse() {
    jvmcontract::tool_tier!();
    let cfg = SuiteConfig::default();
    let ev = check_single_variant(
        "t4-bytecode-equiv",
        "app.q208.small",
        &cfg,
        VariantKind::EquivalentBytecodeDiff,
    );
    assert!(differing_points(&ev.rows).is_empty());
}

#[test]
fn vf164_large_unknown_content_table_matches_fresh_jvm_and_isolates_late_write() {
    jvmcontract::tool_tier!();
    let large_cfg = SuiteConfig {
        array_len: 80,
        ..SuiteConfig::default()
    };
    let variants = [VariantKind::Unchanged, VariantKind::OneInputDiff];
    let base_dir = proc_tmp_dir("t5-vf164-80");
    let suite = compile_suite(&base_dir, "app.q208.large", &large_cfg, &variants);
    let domain = admitted_domain();

    // 1. Positive 80-cell (> 64 LOOSE_CELLS) unchanged check with explicit second-loop unrolling:
    //    attributes `summaries_reused >= 1` unambiguously to `prepare`.
    let unchanged_fqcn = format!(
        "app.q208.large.{}",
        VariantKind::Unchanged.class_simple()
    );
    let u_pred: Vec<_> = domain
        .iter()
        .map(|pt| {
            (
                pt.clone(),
                predict_independent_outcome(&large_cfg, VariantKind::Unchanged, false, pt),
            )
        })
        .collect();
    let u_b = enumerate_side_in_fresh_jvm(&suite, &suite.before_dir, &unchanged_fqcn);
    let u_a = enumerate_side_in_fresh_jvm(&suite, &suite.after_dir, &unchanged_fqcn);
    let u_rows = pair_and_verify_enumerations(&domain, &u_b, &u_a, &u_pred, &u_pred).unwrap();
    let u_full = run_paired_native_check(
        &suite,
        &base_dir.join("work-unchanged-full"),
        &unchanged_fqcn,
        large_cfg.full_small_loop_unwind,
        false,
    );
    validate_checker_against_table(u_full.verdict, None, false, &u_rows).unwrap();
    assert_eq!(u_full.verdict, Verdict::Verified, "{}", u_full.output);
    let u_ev = extract_loop_evidence(
        &u_full,
        &unchanged_fqcn,
        large_cfg.full_small_loop_unwind,
        "80-cell (>64 LOOSE_CELLS) unknown-content table shared in `prepare`, second loop unrolled",
    );
    validate_unambiguous_first_loop_paired_reuse(&u_ev).unwrap();

    // 2. 80-cell one-input difference across low unwind (never falsely verifies) and explicit
    //    second-loop unrolling (isolates `(x = 1, mode = 1)` with confirmed JVM replay).
    let diff_ev = evaluate_compiled_variant(
        &suite,
        &base_dir,
        "app.q208.large",
        &large_cfg,
        VariantKind::OneInputDiff,
        None,
    );
    assert_eq!(
        differing_points(&diff_ev.rows),
        vec![InputPoint { x: 1, mode: 1 }]
    );
}

#[test]
fn shortcut_bypass_multi_loop_attribution_and_timeout_controls_are_rejected() {
    jvmcontract::tool_tier!();
    let cfg = SuiteConfig::default();
    let base_dir = proc_tmp_dir("t6-controls");
    let suite = compile_suite(&base_dir, "app.q208.ctrl", &cfg, &[VariantKind::Unchanged]);
    let unchanged_fqcn = format!(
        "app.q208.ctrl.{}",
        VariantKind::Unchanged.class_simple()
    );

    // Control A: `shared_callees = true` takes `prepare` as an uninterpreted shared callee (or skips
    // identical targets) and must NOT count as paired loop summary reuse.
    let shortcut_out = run_paired_native_check(
        &suite,
        &base_dir.join("work-shortcut-enabled"),
        &unchanged_fqcn,
        cfg.full_small_loop_unwind,
        true,
    );
    let shortcut_ev = if shortcut_out
        .search
        .as_ref()
        .and_then(|s| s.native.as_ref())
        .is_some()
    {
        extract_loop_evidence(
            &shortcut_out,
            &unchanged_fqcn,
            cfg.full_small_loop_unwind,
            "control: shared_callees=true",
        )
    } else {
        LoopEvidence {
            unwind_requested: cfg.full_small_loop_unwind,
            effective_proof_run: None,
            settled_attempt: None,
            verdict: format!("{:?}", shortcut_out.verdict),
            summarized_loops: Vec::new(),
            exhausted_unwinding: Vec::new(),
            first_loop_summarized_on_both_sides: false,
            second_loop_summarized: false,
            only_first_loop_summarized: false,
            second_loop_explicitly_unrolled: false,
            summaries_reused: 0,
            tied_places_or_reads: 0,
            reuse_attribution: "none".into(),
            calls_as_one_function: 1,
            calls_related: 1,
            shortcut_bypassed: false,
            changed_state_description: "control: shared_callees=true".into(),
        }
    };
    let err_shortcut = validate_positive_paired_reuse(&shortcut_ev)
        .expect_err("shared_callees=true shortcut must not count as paired loop summary reuse");
    assert!(
        err_shortcut.contains("shortcut")
            || err_shortcut.contains("prepare")
            || err_shortcut.contains("reuse"),
        "{err_shortcut}"
    );

    // Control B: at `low_unwind = 2`, both `prepare` and `observe` are summarized, so run-wide
    // `summaries_reused` cannot claim unambiguous single-loop attribution to `prepare`.
    let low_unchanged_out = run_paired_native_check(
        &suite,
        &base_dir.join("work-low-aggregate-ctrl"),
        &unchanged_fqcn,
        cfg.low_unwind,
        false,
    );
    let low_unchanged_ev = extract_loop_evidence(
        &low_unchanged_out,
        &unchanged_fqcn,
        cfg.low_unwind,
        "control: multi-loop aggregate reuse",
    );
    let err_ambiguous = validate_unambiguous_first_loop_paired_reuse(&low_unchanged_ev).expect_err(
        "aggregate reuse with second loop also summarized must not claim unambiguous single-loop attribution",
    );
    assert!(
        err_ambiguous.contains("cannot attribute aggregate"),
        "{err_ambiguous}"
    );

    // Control C: a disposable `Unverifiable` (timeout/refusal) outcome cannot validate reuse.
    let mut timeout_ev = low_unchanged_ev;
    timeout_ev.verdict = "Unverifiable".into();
    let err_timeout = validate_positive_paired_reuse(&timeout_ev)
        .expect_err("timeout or refusal cannot validate paired loop reuse");
    assert!(
        err_timeout.contains("timeout, refusal, or non-Verified outcome"),
        "{err_timeout}"
    );

    let unique_pts: BTreeSet<(i32, i32)> =
        admitted_domain().into_iter().map(|p| (p.x, p.mode)).collect();
    assert_eq!(unique_pts.len(), 10);
}

#[test]
fn explicit_bounded_paired_loop_driver() {
    jvmcontract::tool_tier!();

    // Always verify JDK enumerator readiness and custom-spec closed-form invariants (< 0.5 s):
    let tools = enumerator_tools();
    assert!(!tools.javac_version.is_empty());
    let sample = parse_extra_spec(
        "loop1=72;loop2=17;late_iter=13;restore_iter=15;diff_x=-1;alias_when=0",
    );
    assert_eq!(sample.cfg.full_small_loop_unwind, 19);
    assert_eq!(
        predict_independent_outcome(
            &sample.cfg,
            VariantKind::OneInputDiff,
            false,
            &InputPoint { x: -1, mode: 0 }
        ),
        JvmObservation::Returned(3505)
    );
    assert_eq!(
        predict_independent_outcome(
            &sample.cfg,
            VariantKind::OneInputDiff,
            true,
            &InputPoint { x: -1, mode: 0 }
        ),
        JvmObservation::Returned(4644)
    );

    let extra_raw = std::env::var("Q208_EXTRA_SPEC")
        .ok()
        .filter(|s| !s.trim().is_empty());
    let full_requested = std::env::var("Q208_BOUNDED_DRIVER")
        .ok()
        .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("true"));
    let report_path = std::env::var("Q208_REPORT_JSON")
        .ok()
        .filter(|s| !s.trim().is_empty());

    // By default (normal quick test runs), exit immediately after the fast self-check above so default
    // test runs stay cheap; only execute expensive/custom multi-variant sweeps when explicitly requested.
    if extra_raw.is_none() && !full_requested && report_path.is_none() {
        return;
    }

    let budget_secs: u64 = std::env::var("Q208_DRIVER_BUDGET_SECS")
        .ok()
        .and_then(|s| s.trim().parse().ok())
        .unwrap_or(60);
    let per_check_timeout: Option<u64> = std::env::var("Q208_PER_CHECK_TIMEOUT_SECS")
        .ok()
        .and_then(|s| s.trim().parse().ok());
    let deadline = Instant::now() + Duration::from_secs(budget_secs);
    let base_dir = proc_tmp_dir("t7-bounded-driver");

    let mut default_cfg = SuiteConfig::default();
    if let Some(t) = per_check_timeout {
        default_cfg.per_check_timeout_secs = t;
    }

    let primary_report = if full_requested || report_path.is_some() {
        Some(run_bounded_variant_matrix(
            &base_dir.join("cells-16"),
            "app.q208.small",
            &default_cfg,
            &ALL_VARIANTS,
            deadline,
        ))
    } else {
        None
    };

    let large_report = if full_requested || report_path.is_some() {
        let large_cfg = SuiteConfig {
            array_len: 80,
            ..default_cfg
        };
        Some(run_bounded_variant_matrix(
            &base_dir.join("cells-80-vf164"),
            "app.q208.large",
            &large_cfg,
            &[VariantKind::Unchanged, VariantKind::OneInputDiff],
            deadline,
        ))
    } else {
        None
    };

    let extra_report = if let Some(spec) = extra_raw {
        let mut parsed = parse_extra_spec(&spec);
        if let Some(t) = per_check_timeout {
            parsed.cfg.per_check_timeout_secs = t;
        }
        let rep = run_bounded_variant_matrix(
            &base_dir.join("extra-spec"),
            "app.q208.extra",
            &parsed.cfg,
            &parsed.variants,
            deadline,
        );
        eprintln!(
            "Q208_EXTRA_SPEC_RESULT={}",
            serde_json::to_string(&rep).unwrap()
        );
        Some(rep)
    } else {
        None
    };

    if let Some(out_file) = report_path {
        let repo_root = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .expect("repo root")
            .to_path_buf();
        let doc = json!({
            "schema": "q208-paired-loops/v2",
            "budgetSeconds": budget_secs,
            "sourceSha256": {
                "lib/src/bmc/ties.rs": sha256_file(&repo_root.join("lib/src/bmc/ties.rs")),
                "lib/src/bmc/loops.rs": sha256_file(&repo_root.join("lib/src/bmc/loops.rs")),
                "lib/src/bmc/loops/heaps.rs": sha256_file(&repo_root.join("lib/src/bmc/loops/heaps.rs")),
                "lib/src/pairing.rs": sha256_file(&repo_root.join("lib/src/pairing.rs")),
            },
            "primary16CellSuite": primary_report,
            "vf164Large80CellCompanion": large_report,
            "reviewerExtraSuite": extra_report,
        });
        let out_p = PathBuf::from(out_file);
        if let Some(parent) = out_p.parent() {
            std::fs::create_dir_all(parent).unwrap();
        }
        std::fs::write(&out_p, serde_json::to_string_pretty(&doc).unwrap() + "\n").unwrap();
    }
}
