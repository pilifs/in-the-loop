//! Independent in-memory sink verification for recorded effect payload snapshots (Q209).
//!
//! Verifies that `jvmcontract`'s effect recorder (`lib/src/effects.rs`) snapshots what an
//! application attempted **at the moment of each modeled call**, rather than reading retained
//! payload references late or losing call order, while keeping returned values and HTTP status
//! equal across compared controller variants so only the ordered effect trace distinguishes them.
//!
//! ### Repeatable local check and inputs that reopen it
//!
//! ```sh
//! cargo test --manifest-path lib/Cargo.toml --profile test-fast --test effect_snapshots
//! # or through the repository tier runner:
//! python3 lib/tools/test_costs.py run --changed
//! ```
//!
//! Optional JSON evidence dump (writes outside the checkout when set):
//!
//! ```sh
//! JVMCONTRACT_EFFECT_SNAPSHOTS_RECEIPT="$HOME/.cache/in-the-loop/effect-snapshots-receipt.json" \
//!   cargo test --manifest-path lib/Cargo.toml --profile test-fast --test effect_snapshots
//! ```
//!
//! Inputs that reopen each check on `POST /quotes`:
//! - `(cents = 100, quantity = 1)` -> `return 100`, status `200`:
//!   - shared mutable payload reused across two sends with totals `[1, 2]` vs `[2, 2]`, both
//!     finishing at `event.getTotal() == 2`,
//!   - fresh-object `[1, 2]`,
//!   - post-final-send mutation (`[1, 2]` followed by `event.setTotal(99)` after all sends),
//!   - reversed send order `[2, 1]` with the same multiset `{1, 2}`,
//!   - 3-attempt prefix-sharing reorder `[10, 1, 2]` vs `[10, 2, 1]` (`first_diff_index == 1`),
//!   - `-g:none` debug-table omission boundary on local-variable mutable sends (`Unsupported`
//!     refusal preserved) alongside supported same-type immutable `record QuoteEvent` sends.
//! - `(cents = 100, quantity = 7)` -> `return 700`, status `200`:
//!   - reviewer-preselected independent mutation: shared mutable `total = -17` at send 1, `23` at
//!     send 2, overwritten with `-31` after both sends, compared against `[23, 23] -> -31`, fresh
//!     `[-17, 23]`, reversed `[23, -17] -> -31`, and post-final-send `83` across `trace_bound = 2`
//!     (exact) and `trace_bound = 1` (overrun against its 1-attempt prefix verifies the prefix
//!     attempt and remains `Unresolved`).
//! - `(cents = -5, quantity = 2)` (early guard `total <= 0`, `0` sends) and
//!   `(cents = 100, quantity = 0)` (`IllegalArgumentException` in `Quote.<init>` before any send):
//!   classified distinctly as `Classification::NoSendReached`, separate from
//!   `Classification::MissingModelData` and `Classification::HarnessFailed`.
//!
//! ### Example of a failure this regression explains
//!
//! Suppose a recording stub or replay observer retains payload object references at `send(topic, data)`
//! and reads `data.total` only after `quote(cents, quantity)` returns (exercised here by
//! `ReferenceRetainingRecorder`). On the shared mutable `[1, 2]` controller, `event.setTotal(2)`
//! mutates the single `MutableQuoteEvent` instance before the second send, so a late read sees
//! `[2, 2]` — erasing the difference against the `[2, 2]` controller at attempt `0` — and sees
//! `[-31, -31]` when `event.setTotal(-31)` runs after the final send. Both `ImmediateSnapshotSink`
//! (running the unmodified compiled controller without `jvmcontract`'s rewrites) and `jvmcontract`'s
//! generated stub copy primitive payload values at each call and pinpoint `first_diff_index = 0`.

use std::collections::BTreeMap;
use std::fs::File;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::OnceLock;
use std::time::{Duration, Instant};

use jvmcontract::digest::sha256_hex;
use jvmcontract::effects::{self, Checked, Trace};
use jvmcontract::spec::observe::{self, EntryPointSpec};
use jvmcontract::spec::{
    CanonicalClaim, ClaimBounds, Observation, ObservationState, Unsupported, Verdict,
};
use serde::Serialize;

const SEND_CALL: &str =
    "org/springframework/kafka/core/KafkaTemplate#send(Ljava/lang/String;Ljava/lang/Object;)Ljava/lang/Object;";
const SEND_OBS: &str =
    "effect:org/springframework/kafka/core/KafkaTemplate#send(Ljava/lang/String;Ljava/lang/Object;)Ljava/lang/Object;";

const MUTABLE_QUOTE_EVENT_JAVA: &str = r#"package shop;

/** Mutable payload for POST /quotes snapshot timing controls. */
public final class MutableQuoteEvent {
    private long total;
    private int quantity;

    public MutableQuoteEvent(long total, int quantity) {
        this.total = total;
        this.quantity = quantity;
    }

    public long getTotal() {
        return total;
    }

    public void setTotal(long total) {
        this.total = total;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
"#;

const RATES_INTERFACE_JAVA: &str = r#"package shop;

/** Unmodeled read dependency used to exercise the missing-model-data classification. */
public interface Rates {
    long rate(int quantity);
}
"#;

#[derive(Clone, Copy)]
enum PayloadType {
    Mutable,
    Immutable,
}

struct VariantSpec {
    name: &'static str,
    class_simple: &'static str,
    debug_flag: &'static str,
    payload_type: PayloadType,
    body: String,
    custom_full_source: Option<&'static str>,
    point_probes: &'static [(i64, i32, i64)],
}

#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Serialize)]
struct AttemptSnapshot {
    order: usize,
    call_identity: String,
    topic_units: Option<Vec<u16>>,
    topic_text: Option<String>,
    payload_class: String,
    payload_identity: i32,
    null_mask: i64,
    total: i64,
    quantity: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
enum CallOutcome {
    Return { value: i64, status: u16 },
    Throw { exception: String, status: u16 },
}

impl CallOutcome {
    fn trace_words(&self) -> String {
        match self {
            CallOutcome::Return { value, .. } => format!("returns {value}"),
            CallOutcome::Throw { exception, .. } => format!("throws {exception}"),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
struct FinalPayloadState {
    payload_class: String,
    total: i64,
    quantity: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
struct ReferenceObservation {
    loaded_from: String,
    stubs_present: bool,
    effects_entry_present: bool,
    outcome: CallOutcome,
    immediate_attempts: Vec<AttemptSnapshot>,
    late_retained_attempts: Vec<AttemptSnapshot>,
    final_payload_state: Option<FinalPayloadState>,
}

/// Separate classifications for trace/verdict outcomes and distinct failure modes.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
enum Classification {
    Matched {
        attempts: usize,
    },
    UnresolvedOverrun {
        bound: u32,
        reference_attempts: usize,
        recorded_prefix_len: usize,
        reason: String,
    },
    OtherUnresolved {
        reason: String,
    },
    Diverged {
        first_diff_index: Option<usize>,
        kind: DifferenceKind,
    },
    NoSendReached {
        outcome: String,
    },
    MissingModelData {
        reason: String,
    },
    HarnessFailed {
        stage: String,
        detail: String,
    },
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
enum DifferenceKind {
    OutcomeMismatch {
        expected: String,
        actual: String,
    },
    MissingAttempt {
        expected_total: i64,
    },
    ExtraAttempt {
        actual_total: i64,
    },
    Reordered {
        expected_total: i64,
        actual_total: i64,
    },
    ValueChanged {
        field: &'static str,
        expected: String,
        actual: String,
    },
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

struct Env {
    root: PathBuf,
    spring: PathBuf,
    refsink: PathBuf,
    variants: BTreeMap<String, PathBuf>,
    class_names: BTreeMap<String, String>,
    javac_version: String,
    java_version: String,
    rustc_version: String,
}

fn has_tools() -> bool {
    Command::new("javac")
        .arg("-version")
        .output()
        .is_ok_and(|o| o.status.success())
        && Command::new("java")
            .arg("-version")
            .output()
            .is_ok_and(|o| o.status.success())
}

fn tool_version(program: &str, flag: &str) -> String {
    let Ok(out) = Command::new(program).arg(flag).output() else {
        return "unavailable".into();
    };
    let combined = format!(
        "{}\n{}",
        String::from_utf8_lossy(&out.stdout),
        String::from_utf8_lossy(&out.stderr)
    );
    combined
        .lines()
        .map(str::trim)
        .find(|l| !l.is_empty())
        .unwrap_or("unknown")
        .to_string()
}

fn java_files(dir: &Path) -> Vec<PathBuf> {
    let mut out = Vec::new();
    for entry in std::fs::read_dir(dir).unwrap() {
        let path = entry.unwrap().path();
        if path.is_dir() {
            out.extend(java_files(&path));
        } else if path.extension().is_some_and(|e| e == "java") {
            out.push(path);
        }
    }
    out.sort();
    out
}

fn javac_with_flags(out: &Path, classpath: Option<&str>, debug_flag: &str, files: &[PathBuf]) {
    std::fs::create_dir_all(out).unwrap();
    let mut cmd = Command::new("javac");
    cmd.args([debug_flag, "-parameters", "-proc:none", "-nowarn", "-d"])
        .arg(out);
    if let Some(cp) = classpath {
        cmd.arg("-cp").arg(cp);
    }
    let output = cmd.args(files).output().expect("javac executes");
    assert!(
        output.status.success(),
        "javac failed:\nstdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
}

fn foundations_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/foundations")
}

fn join_cp(paths: &[&Path]) -> String {
    std::env::join_paths(paths)
        .expect("valid classpath")
        .to_string_lossy()
        .into_owned()
}

fn controller_source(class_simple: &str, payload_type: PayloadType, body: &str) -> String {
    let event_ty = match payload_type {
        PayloadType::Mutable => "MutableQuoteEvent",
        PayloadType::Immutable => "QuoteEvent",
    };
    format!(
        r#"package shop;

import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class {class_simple} {{
    private final KafkaTemplate<String, {event_ty}> kafka;

    public {class_simple}(KafkaTemplate<String, {event_ty}> kafka) {{
        this.kafka = kafka;
    }}

    @PostMapping("/quotes")
    public long quote(@RequestParam long cents, @RequestParam int quantity) {{
{body}
    }}
}}
"#
    )
}

fn standard_quote_body(when_positive_total: &str) -> String {
    format!(
        "        long total = Pricing.total(new Quote(new Money(cents), quantity));\n        if (total > 0) {{\n{when_positive_total}\n        }}\n        return total;"
    )
}

fn focal_quote_body(focal_cents: i64, focal_quantity: i32, when_focal: &str) -> String {
    format!(
        "        long total = Pricing.total(new Quote(new Money(cents), quantity));\n        if (cents == {focal_cents}L && quantity == {focal_quantity}) {{\n{when_focal}\n        }}\n        return total;"
    )
}

fn reference_main_source(callable_classes: &[String]) -> String {
    let mut cases = String::new();
    for cls in callable_classes {
        cases.push_str(&format!(
            "            case \"shop.{cls}\":\n                return new shop.{cls}((KafkaTemplate) sink).quote(cents, quantity);\n"
        ));
    }
    let mut type_cases = String::new();
    for cls in callable_classes {
        type_cases.push_str(&format!(
            "            case \"shop.{cls}\":\n                return shop.{cls}.class;\n"
        ));
    }
    format!(
        r#"package refsink;

import java.net.URL;
import java.nio.file.Paths;
import java.security.CodeSource;
import java.util.ArrayList;
import java.util.List;
import org.springframework.kafka.core.KafkaTemplate;
import shop.MutableQuoteEvent;
import shop.QuoteEvent;

public final class ReferenceMain {{
    private static final String CALL_SEND_2 =
        "org/springframework/kafka/core/KafkaTemplate#send(Ljava/lang/String;Ljava/lang/Object;)Ljava/lang/Object;";
    private static final String CALL_SEND_3 =
        "org/springframework/kafka/core/KafkaTemplate#send(Ljava/lang/String;Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;";

    private static final class Snapshot {{
        final int order;
        final String callIdentity;
        final String topicHex;
        final String payloadClass;
        final int payloadIdentity;
        final int nullMask;
        final long total;
        final int quantity;

        Snapshot(
            int order,
            String callIdentity,
            String topicHex,
            String payloadClass,
            int payloadIdentity,
            int nullMask,
            long total,
            int quantity
        ) {{
            this.order = order;
            this.callIdentity = callIdentity;
            this.topicHex = topicHex;
            this.payloadClass = payloadClass;
            this.payloadIdentity = payloadIdentity;
            this.nullMask = nullMask;
            this.total = total;
            this.quantity = quantity;
        }}
    }}

    private static final class RetainedRef {{
        final int order;
        final String callIdentity;
        final String topic;
        final Object dataRef;

        RetainedRef(int order, String callIdentity, String topic, Object dataRef) {{
            this.order = order;
            this.callIdentity = callIdentity;
            this.topic = topic;
            this.dataRef = dataRef;
        }}
    }}

    private static String encodeTopicHex(String topic) {{
        if (topic == null) {{
            return "null";
        }}
        if (topic.isEmpty()) {{
            return "empty";
        }}
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < topic.length(); i++) {{
            if (i > 0) sb.append(',');
            sb.append(String.format("%04x", (int) topic.charAt(i)));
        }}
        return sb.toString();
    }}

    private static Snapshot copyNow(int order, String callIdentity, String topic, Object data) {{
        int mask = 0;
        if (topic == null) {{
            mask |= 1;
        }}
        String topicHex = encodeTopicHex(topic);
        if (data == null) {{
            mask |= (1 << 1) | (1 << 2);
            return new Snapshot(order, callIdentity, topicHex, "null", 0, mask, 0L, 0);
        }}
        int id = System.identityHashCode(data);
        String cls = data.getClass().getName();
        if (data instanceof MutableQuoteEvent) {{
            MutableQuoteEvent m = (MutableQuoteEvent) data;
            return new Snapshot(order, callIdentity, topicHex, cls, id, mask, m.getTotal(), m.getQuantity());
        }}
        if (data instanceof QuoteEvent) {{
            QuoteEvent r = (QuoteEvent) data;
            return new Snapshot(order, callIdentity, topicHex, cls, id, mask, r.total(), r.quantity());
        }}
        throw new IllegalStateException("Unexpected payload type in independent sink: " + cls);
    }}

    /** Independent oracle: copies primitive payload fields immediately during send(...). */
    public static final class ImmediateSnapshotSink extends KafkaTemplate<String, Object> {{
        final List<Snapshot> snapshots = new ArrayList<>();
        Object lastPayloadRef = null;

        @Override
        public Object send(String topic, Object data) {{
            int idx = snapshots.size();
            snapshots.add(copyNow(idx, CALL_SEND_2, topic, data));
            lastPayloadRef = data;
            return null;
        }}

        @Override
        public Object send(String topic, String key, Object data) {{
            int idx = snapshots.size();
            snapshots.add(copyNow(idx, CALL_SEND_3, topic, data));
            lastPayloadRef = data;
            return null;
        }}
    }}

    /** Disposable faulty control: retains payload references and reads fields only after return. */
    public static final class ReferenceRetainingRecorder extends KafkaTemplate<String, Object> {{
        private final List<RetainedRef> retained = new ArrayList<>();

        @Override
        public Object send(String topic, Object data) {{
            retained.add(new RetainedRef(retained.size(), CALL_SEND_2, topic, data));
            return null;
        }}

        @Override
        public Object send(String topic, String key, Object data) {{
            retained.add(new RetainedRef(retained.size(), CALL_SEND_3, topic, data));
            return null;
        }}

        List<Snapshot> materializeAfterReturn() {{
            List<Snapshot> late = new ArrayList<>(retained.size());
            for (RetainedRef r : retained) {{
                late.add(copyNow(r.order, r.callIdentity, r.topic, r.dataRef));
            }}
            return late;
        }}
    }}

    private static Class<?> controllerClass(String fqcn) {{
        switch (fqcn) {{
{type_cases}            default:
                throw new IllegalArgumentException("Unknown controller class: " + fqcn);
        }}
    }}

    @SuppressWarnings({{"unchecked", "rawtypes"}})
    private static long invokeController(String fqcn, KafkaTemplate<String, Object> sink, long cents, int quantity) {{
        switch (fqcn) {{
{cases}            default:
                throw new IllegalArgumentException("Unknown controller class: " + fqcn);
        }}
    }}

    private static boolean classExists(String name, ClassLoader loader) {{
        try {{
            Class.forName(name, false, loader);
            return true;
        }} catch (ClassNotFoundException e) {{
            return false;
        }}
    }}

    private static void printAttempt(String tag, Snapshot s) {{
        System.out.println(
            tag + "\t" + s.order + "\t" + s.callIdentity + "\t" + s.topicHex + "\t"
                + s.payloadClass + "\t" + s.payloadIdentity + "\t" + s.nullMask + "\t"
                + s.total + "\t" + s.quantity
        );
    }}

    public static void main(String[] args) throws Exception {{
        if (args.length != 3) {{
            throw new IllegalArgumentException("usage: ReferenceMain <controllerFqcn> <cents> <quantity>");
        }}
        String fqcn = args[0];
        long cents = Long.parseLong(args[1]);
        int quantity = Integer.parseInt(args[2]);

        Class<?> ctrlCls = controllerClass(fqcn);
        ClassLoader loader = ctrlCls.getClassLoader();
        CodeSource cs = ctrlCls.getProtectionDomain().getCodeSource();
        URL loc = cs != null ? cs.getLocation() : null;
        String loadedFrom = loc != null ? Paths.get(loc.toURI()).toRealPath().toString() : "<unknown>";
        boolean stubsPresent = classExists("shop.JvmcontractStubs", loader);
        boolean entryPresent = classExists("shop.JvmcontractEffects", loader);
        System.out.println("PROVENANCE\t" + loadedFrom + "\tstubs=" + stubsPresent + "\tentry=" + entryPresent);

        ImmediateSnapshotSink immediate = new ImmediateSnapshotSink();
        try {{
            long result = invokeController(fqcn, immediate, cents, quantity);
            System.out.println("IMMEDIATE_OUTCOME\tRETURN\t" + result + "\t200");
        }} catch (Throwable t) {{
            System.out.println("IMMEDIATE_OUTCOME\tTHROW\t" + t.getClass().getName() + "\t500");
        }}
        for (Snapshot s : immediate.snapshots) {{
            printAttempt("IMMEDIATE_ATTEMPT", s);
        }}
        if (immediate.lastPayloadRef != null) {{
            Snapshot fin = copyNow(-1, CALL_SEND_2, "", immediate.lastPayloadRef);
            System.out.println("FINAL_PAYLOAD_STATE\t" + fin.payloadClass + "\t" + fin.total + "\t" + fin.quantity);
        }}

        ReferenceRetainingRecorder lateRecorder = new ReferenceRetainingRecorder();
        try {{
            invokeController(fqcn, lateRecorder, cents, quantity);
        }} catch (Throwable ignored) {{
            // Outcome already captured on first pass; materialize retained payload references post-call.
        }}
        for (Snapshot s : lateRecorder.materializeAfterReturn()) {{
            printAttempt("LATE_ATTEMPT", s);
        }}

        System.out.println("SNAPSHOT_END");
    }}
}}
"#
    )
}

fn all_variant_specs() -> Vec<VariantSpec> {
    let seq_m_1_2 = "            MutableQuoteEvent ev = new MutableQuoteEvent(1L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(2L);\n            kafka.send(\"quotes\", ev);";
    let seq_m_2_2 = "            MutableQuoteEvent ev = new MutableQuoteEvent(2L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(2L);\n            kafka.send(\"quotes\", ev);";
    let seq_f_1_2 = "            kafka.send(\"quotes\", new MutableQuoteEvent(1L, quantity));\n            kafka.send(\"quotes\", new MutableQuoteEvent(2L, quantity));";
    let seq_m_1_2_post_99 = "            MutableQuoteEvent ev = new MutableQuoteEvent(1L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(2L);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(99L);";
    let seq_m_2_1 = "            MutableQuoteEvent ev = new MutableQuoteEvent(2L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(1L);\n            kafka.send(\"quotes\", ev);";

    // Reviewer lc-r-5's preselected independent mutation family (quantity = 7, cents = 100 -> return 700).
    let seq_r_neg17_23_neg31 = "            MutableQuoteEvent ev = new MutableQuoteEvent(-17L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(23L);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(-31L);";
    let seq_r_23_23_neg31 = "            MutableQuoteEvent ev = new MutableQuoteEvent(23L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(23L);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(-31L);";
    let seq_r_fresh_neg17_23 = "            kafka.send(\"quotes\", new MutableQuoteEvent(-17L, quantity));\n            kafka.send(\"quotes\", new MutableQuoteEvent(23L, quantity));";
    let seq_r_rev_23_neg17_neg31 = "            MutableQuoteEvent ev = new MutableQuoteEvent(23L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(-17L);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(-31L);";
    let seq_r_neg17_23_83 = "            MutableQuoteEvent ev = new MutableQuoteEvent(-17L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(23L);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(83L);";
    let seq_r_one_prefix = "            MutableQuoteEvent ev = new MutableQuoteEvent(-17L, quantity);\n            kafka.send(\"quotes\", ev);";

    // First-differing-position controls.
    let seq_pos_one = "            MutableQuoteEvent ev = new MutableQuoteEvent(1L, quantity);\n            kafka.send(\"quotes\", ev);";
    let seq_pos_chg2 = "            MutableQuoteEvent ev = new MutableQuoteEvent(1L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(9L);\n            kafka.send(\"quotes\", ev);";
    let seq_pos_topic2 = "            MutableQuoteEvent ev = new MutableQuoteEvent(1L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(2L);\n            kafka.send(\"audit\", ev);";
    let seq_pos_3a = "            MutableQuoteEvent ev = new MutableQuoteEvent(10L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(1L);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(2L);\n            kafka.send(\"quotes\", ev);";
    let seq_pos_3b = "            MutableQuoteEvent ev = new MutableQuoteEvent(10L, quantity);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(2L);\n            kafka.send(\"quotes\", ev);\n            ev.setTotal(1L);\n            kafka.send(\"quotes\", ev);";

    // Immutable -g:none controls.
    let imm_1_2 = standard_quote_body(
        "            kafka.send(\"quotes\", new QuoteEvent(1L, quantity));\n            kafka.send(\"quotes\", new QuoteEvent(2L, quantity));",
    );
    let imm_1_2_rw = "        long gross = (long) quantity * cents;\n        long discount = quantity < 10 ? 0L : gross / 10L;\n        long total = gross - discount;\n        if (quantity <= 0) throw new IllegalArgumentException();\n        if (total > 0) {\n            kafka.send(\"quotes\", new QuoteEvent(1L, quantity));\n            kafka.send(\"quotes\", new QuoteEvent(2L, quantity));\n        }\n        return total;".to_string();
    let imm_2_2 = standard_quote_body(
        "            kafka.send(\"quotes\", new QuoteEvent(2L, quantity));\n            kafka.send(\"quotes\", new QuoteEvent(2L, quantity));",
    );
    let imm_2_1 = standard_quote_body(
        "            kafka.send(\"quotes\", new QuoteEvent(2L, quantity));\n            kafka.send(\"quotes\", new QuoteEvent(1L, quantity));",
    );

    const UNMODELED_RATES_SRC: &str = r#"package shop;

import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class QuotesUnmodeledRates {
    private final Rates rates;
    private final KafkaTemplate<String, MutableQuoteEvent> kafka;

    public QuotesUnmodeledRates(Rates rates, KafkaTemplate<String, MutableQuoteEvent> kafka) {
        this.rates = rates;
        this.kafka = kafka;
    }

    @PostMapping("/quotes")
    public long quote(@RequestParam long cents, @RequestParam int quantity) {
        long total = rates.rate(quantity) + cents;
        if (total > 0) {
            kafka.send("quotes", new MutableQuoteEvent(total, quantity));
        }
        return total;
    }
}
"#;

    vec![
        VariantSpec {
            name: "m_1_2",
            class_simple: "QuotesM12",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_m_1_2),
            custom_full_source: None,
            point_probes: &[(100, 1, 101), (-5, 2, -9), (100, 0, 0)],
        },
        VariantSpec {
            name: "m_2_2",
            class_simple: "QuotesM22",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_m_2_2),
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        VariantSpec {
            name: "f_1_2",
            class_simple: "QuotesF12",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_f_1_2),
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        VariantSpec {
            name: "m_1_2_post_99",
            class_simple: "QuotesM12Post99",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_m_1_2_post_99),
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        VariantSpec {
            name: "m_2_1",
            class_simple: "QuotesM21",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_m_2_1),
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        // Reviewer lc-r-5 family + focal bound-1 pairs at (100, 7)
        VariantSpec {
            name: "r_shared_neg17_23_neg31",
            class_simple: "QuotesRSharedNeg17",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_r_neg17_23_neg31),
            custom_full_source: None,
            point_probes: &[(100, 7, 701)],
        },
        VariantSpec {
            name: "r_shared_23_23_neg31",
            class_simple: "QuotesRShared23",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_r_23_23_neg31),
            custom_full_source: None,
            point_probes: &[(100, 7, 701)],
        },
        VariantSpec {
            name: "r_fresh_neg17_23",
            class_simple: "QuotesRFreshNeg17",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_r_fresh_neg17_23),
            custom_full_source: None,
            point_probes: &[(100, 7, 701)],
        },
        VariantSpec {
            name: "r_reversed_23_neg17_neg31",
            class_simple: "QuotesRReversed23",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_r_rev_23_neg17_neg31),
            custom_full_source: None,
            point_probes: &[(100, 7, 701)],
        },
        VariantSpec {
            name: "r_shared_neg17_23_83",
            class_simple: "QuotesRSharedPost83",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_r_neg17_23_83),
            custom_full_source: None,
            point_probes: &[(100, 7, 701)],
        },
        VariantSpec {
            name: "r_shared_neg17_23_neg31_focal",
            class_simple: "QuotesRFocalSharedNeg17",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: focal_quote_body(100, 7, seq_r_neg17_23_neg31),
            custom_full_source: None,
            point_probes: &[],
        },
        VariantSpec {
            name: "r_shared_23_23_neg31_focal",
            class_simple: "QuotesRFocalShared23",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: focal_quote_body(100, 7, seq_r_23_23_neg31),
            custom_full_source: None,
            point_probes: &[],
        },
        VariantSpec {
            name: "r_fresh_neg17_23_focal",
            class_simple: "QuotesRFocalFreshNeg17",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: focal_quote_body(100, 7, seq_r_fresh_neg17_23),
            custom_full_source: None,
            point_probes: &[],
        },
        VariantSpec {
            name: "r_reversed_23_neg17_neg31_focal",
            class_simple: "QuotesRFocalReversed23",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: focal_quote_body(100, 7, seq_r_rev_23_neg17_neg31),
            custom_full_source: None,
            point_probes: &[],
        },
        VariantSpec {
            name: "r_shared_neg17_23_83_focal",
            class_simple: "QuotesRFocalPost83",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: focal_quote_body(100, 7, seq_r_neg17_23_83),
            custom_full_source: None,
            point_probes: &[],
        },
        VariantSpec {
            name: "r_one_prefix_focal",
            class_simple: "QuotesRFocalOnePrefix",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: focal_quote_body(100, 7, seq_r_one_prefix),
            custom_full_source: None,
            point_probes: &[],
        },
        // First-differing-position variants
        VariantSpec {
            name: "pos_one",
            class_simple: "QuotesPosOne",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_pos_one),
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        VariantSpec {
            name: "pos_none",
            class_simple: "QuotesPosNone",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: "        return Pricing.total(new Quote(new Money(cents), quantity));".into(),
            custom_full_source: None,
            point_probes: &[],
        },
        VariantSpec {
            name: "pos_chg2",
            class_simple: "QuotesPosChg2",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_pos_chg2),
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        VariantSpec {
            name: "pos_topic2",
            class_simple: "QuotesPosTopic2",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_pos_topic2),
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        VariantSpec {
            name: "pos_3a",
            class_simple: "QuotesPos3A",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_pos_3a),
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        VariantSpec {
            name: "pos_3b",
            class_simple: "QuotesPos3B",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_pos_3b),
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        // -g:none local-variable mutable refusal + same-type immutable record QuoteEvent sends
        VariantSpec {
            name: "mut_no_g",
            class_simple: "QuotesMutNoG",
            debug_flag: "-g:none",
            payload_type: PayloadType::Mutable,
            body: standard_quote_body(seq_m_1_2),
            custom_full_source: None,
            point_probes: &[],
        },
        VariantSpec {
            name: "imm_no_g_1_2",
            class_simple: "QuotesImmNoG12",
            debug_flag: "-g:none",
            payload_type: PayloadType::Immutable,
            body: imm_1_2,
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        VariantSpec {
            name: "imm_no_g_1_2_rw",
            class_simple: "QuotesImmNoG12Rw",
            debug_flag: "-g:none",
            payload_type: PayloadType::Immutable,
            body: imm_1_2_rw,
            custom_full_source: None,
            point_probes: &[],
        },
        VariantSpec {
            name: "imm_no_g_2_2",
            class_simple: "QuotesImmNoG22",
            debug_flag: "-g:none",
            payload_type: PayloadType::Immutable,
            body: imm_2_2,
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        VariantSpec {
            name: "imm_no_g_2_1",
            class_simple: "QuotesImmNoG21",
            debug_flag: "-g:none",
            payload_type: PayloadType::Immutable,
            body: imm_2_1,
            custom_full_source: None,
            point_probes: &[(100, 1, 101)],
        },
        // Missing-model-data controls
        VariantSpec {
            name: "modes_unmodeled_rates",
            class_simple: "QuotesUnmodeledRates",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: String::new(),
            custom_full_source: Some(UNMODELED_RATES_SRC),
            point_probes: &[],
        },
        VariantSpec {
            name: "modes_used_send",
            class_simple: "QuotesUsedSend",
            debug_flag: "-g",
            payload_type: PayloadType::Mutable,
            body: "        long total = Pricing.total(new Quote(new Money(cents), quantity));\n        if (total > 0 && kafka.send(\"quotes\", new MutableQuoteEvent(1L, quantity)) == null) return -1L;\n        return total;".into(),
            custom_full_source: None,
            point_probes: &[],
        },
    ]
}

fn probe_key(name: &str, cents: i64, quantity: i32) -> String {
    format!("probe_{name}_{cents}_{quantity}")
}

/// Compiles all fixture classes in 3 batched `javac` invocations (`spring`, `-g` batch, `-g:none`
/// batch) and isolates each controller variant into its own untouched directory `variants/<name>/`
/// containing only `shop/{Money,Quote,Pricing,QuoteEvent,MutableQuoteEvent,Rates,<Controller>}.class`.
fn env_fixture() -> Option<&'static Env> {
    static ENV: OnceLock<Option<Env>> = OnceLock::new();
    ENV.get_or_init(|| {
        if !has_tools() {
            return None;
        }
        let root = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("effect-snapshots");
        let _ = std::fs::remove_dir_all(&root);
        std::fs::create_dir_all(&root).unwrap();

        let spring = root.join("spring");
        javac_with_flags(
            &spring,
            None,
            "-g",
            &java_files(&Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/spring/org")),
        );

        let specs = all_variant_specs();
        let src_g = root.join("sources/batch_g");
        let src_no_g = root.join("sources/batch_no_g");
        std::fs::create_dir_all(src_g.join("shop")).unwrap();
        std::fs::create_dir_all(src_g.join("refsink")).unwrap();
        std::fs::create_dir_all(src_no_g.join("shop")).unwrap();

        for base in [&src_g, &src_no_g] {
            for rel in ["Money.java", "Quote.java", "Pricing.java", "QuoteEvent.java"] {
                std::fs::copy(
                    foundations_root().join("after/shop").join(rel),
                    base.join("shop").join(rel),
                )
                .unwrap();
            }
            std::fs::write(base.join("shop/MutableQuoteEvent.java"), MUTABLE_QUOTE_EVENT_JAVA)
                .unwrap();
            std::fs::write(base.join("shop/Rates.java"), RATES_INTERFACE_JAVA).unwrap();
        }

        let mut callable_classes = Vec::new();
        let mut units: Vec<(String, String, &'static str)> = Vec::new();
        let mut probe_idx = 0usize;

        for spec in &specs {
            let src_text = match spec.custom_full_source {
                Some(s) => s.to_string(),
                None => controller_source(spec.class_simple, spec.payload_type, &spec.body),
            };
            let target_root = if spec.debug_flag == "-g" {
                &src_g
            } else {
                &src_no_g
            };
            std::fs::write(
                target_root
                    .join("shop")
                    .join(format!("{}.java", spec.class_simple)),
                src_text,
            )
            .unwrap();
            if spec.custom_full_source.is_none() {
                callable_classes.push(spec.class_simple.to_string());
                if spec.debug_flag != "-g" {
                    std::fs::write(
                        src_g
                            .join("shop")
                            .join(format!("{}.java", spec.class_simple)),
                        controller_source(spec.class_simple, spec.payload_type, &spec.body),
                    )
                    .unwrap();
                }
            }
            units.push((
                spec.name.to_string(),
                spec.class_simple.to_string(),
                spec.debug_flag,
            ));

            for &(cents, quantity, perturbed) in spec.point_probes {
                probe_idx += 1;
                let p_class = format!("QuotesProbe{probe_idx}");
                let p_name = probe_key(spec.name, cents, quantity);
                let p_body = format!(
                    "        if (cents != {cents}L || quantity != {quantity}) {{\n{}\n        }}\n        return {perturbed}L;",
                    spec.body
                );
                let p_src = controller_source(&p_class, spec.payload_type, &p_body);
                std::fs::write(
                    target_root.join("shop").join(format!("{p_class}.java")),
                    p_src,
                )
                .unwrap();
                units.push((p_name, p_class, spec.debug_flag));
            }
        }

        std::fs::write(
            src_g.join("refsink/ReferenceMain.java"),
            reference_main_source(&callable_classes),
        )
        .unwrap();

        let out_g = root.join("compiled_g");
        let out_no_g = root.join("compiled_no_g");
        let spring_cp = spring.display().to_string();
        javac_with_flags(&out_g, Some(&spring_cp), "-g", &java_files(&src_g));
        javac_with_flags(&out_no_g, Some(&spring_cp), "-g:none", &java_files(&src_no_g));

        // Copy ONLY `refsink/*.class` into `refsink/` (zero `shop/*.class`), so ReferenceMain
        // loads `shop.<Controller>` strictly from the unmodified variant directory on `-cp`.
        let refsink = root.join("refsink");
        std::fs::create_dir_all(refsink.join("refsink")).unwrap();
        for entry in std::fs::read_dir(out_g.join("refsink")).unwrap() {
            let p = entry.unwrap().path();
            if p.extension().is_some_and(|e| e == "class") {
                std::fs::copy(&p, refsink.join("refsink").join(p.file_name().unwrap())).unwrap();
            }
        }

        let common_classes = [
            "Money.class",
            "Quote.class",
            "Pricing.class",
            "QuoteEvent.class",
            "MutableQuoteEvent.class",
            "Rates.class",
        ];
        let mut variants = BTreeMap::new();
        let mut class_names = BTreeMap::new();
        for (u_name, cls_simple, dbg) in units {
            let src_out = if dbg == "-g" { &out_g } else { &out_no_g };
            let v_dir = root.join("variants").join(&u_name);
            std::fs::create_dir_all(v_dir.join("shop")).unwrap();
            for common in common_classes {
                std::fs::copy(
                    src_out.join("shop").join(common),
                    v_dir.join("shop").join(common),
                )
                .unwrap();
            }
            let ctrl_file = format!("{cls_simple}.class");
            std::fs::copy(
                src_out.join("shop").join(&ctrl_file),
                v_dir.join("shop").join(&ctrl_file),
            )
            .unwrap();
            class_names.insert(u_name.clone(), format!("shop.{cls_simple}"));
            variants.insert(u_name, v_dir);
        }

        Some(Env {
            root,
            spring,
            refsink,
            variants,
            class_names,
            javac_version: tool_version("javac", "-version"),
            java_version: tool_version("java", "-version"),
            rustc_version: tool_version("rustc", "--version"),
        })
    })
    .as_ref()
}

/// Deterministic SHA-256 map of every `.class` file under `dir`.
fn class_digests(dir: &Path) -> BTreeMap<String, String> {
    let mut out = BTreeMap::new();
    let mut stack = vec![dir.to_path_buf()];
    while let Some(d) = stack.pop() {
        for entry in std::fs::read_dir(&d).unwrap() {
            let p = entry.unwrap().path();
            if p.is_dir() {
                stack.push(p);
            } else if p.extension().is_some_and(|e| e == "class") {
                let rel = p
                    .strip_prefix(dir)
                    .unwrap()
                    .to_string_lossy()
                    .replace('\\', "/");
                out.insert(rel, sha256_hex(&std::fs::read(&p).unwrap()));
            }
        }
    }
    out
}

fn run_bounded(mut cmd: Command, io_dir: &Path, timeout: Duration) -> ProcessRun {
    static SEQ: AtomicUsize = AtomicUsize::new(0);
    let id = SEQ.fetch_add(1, Ordering::Relaxed);
    std::fs::create_dir_all(io_dir).unwrap();
    let out_path = io_dir.join(format!("jvm-{id}.stdout"));
    let err_path = io_dir.join(format!("jvm-{id}.stderr"));
    let out_file = File::create(&out_path).unwrap();
    let err_file = File::create(&err_path).unwrap();
    cmd.stdout(Stdio::from(out_file)).stderr(Stdio::from(err_file));
    let mut child = cmd.spawn().expect("spawn java");
    let start = Instant::now();
    loop {
        if let Some(status) = child.try_wait().unwrap() {
            let stdout =
                String::from_utf8_lossy(&std::fs::read(&out_path).unwrap_or_default()).into_owned();
            let stderr =
                String::from_utf8_lossy(&std::fs::read(&err_path).unwrap_or_default()).into_owned();
            return ProcessRun::Completed {
                code: status.code(),
                stdout,
                stderr,
            };
        }
        if start.elapsed() >= timeout {
            let _ = child.kill();
            let _ = child.wait();
            let stderr =
                String::from_utf8_lossy(&std::fs::read(&err_path).unwrap_or_default()).into_owned();
            return ProcessRun::TimedOut {
                elapsed_ms: start.elapsed().as_millis(),
                stderr,
            };
        }
        std::thread::sleep(Duration::from_millis(5));
    }
}

fn parse_topic_hex(encoded: &str) -> Result<(Option<Vec<u16>>, Option<String>), String> {
    if encoded == "null" {
        return Ok((None, None));
    }
    if encoded == "empty" {
        return Ok((Some(Vec::new()), Some(String::new())));
    }
    let mut units = Vec::new();
    for part in encoded.split(',') {
        let u = u16::from_str_radix(part, 16)
            .map_err(|e| format!("invalid UTF-16 hex unit {part:?}: {e}"))?;
        units.push(u);
    }
    let text = Some(String::from_utf16_lossy(&units));
    Ok((Some(units), text))
}

fn parse_attempt_line(cols: &[&str]) -> Result<AttemptSnapshot, String> {
    if cols.len() != 9 {
        return Err(format!(
            "expected 9 columns in attempt line, found {}",
            cols.len()
        ));
    }
    let (topic_units, topic_text) = parse_topic_hex(cols[3])?;
    Ok(AttemptSnapshot {
        order: cols[1].parse().map_err(|e| format!("order: {e}"))?,
        call_identity: cols[2].to_string(),
        topic_units,
        topic_text,
        payload_class: cols[4].to_string(),
        payload_identity: cols[5].parse().map_err(|e| format!("identity: {e}"))?,
        null_mask: cols[6].parse().map_err(|e| format!("null_mask: {e}"))?,
        total: cols[7].parse().map_err(|e| format!("total: {e}"))?,
        quantity: cols[8].parse().map_err(|e| format!("quantity: {e}"))?,
    })
}

fn parse_reference_stdout(stdout: &str) -> Result<ReferenceObservation, Classification> {
    let mut loaded_from = None;
    let mut stubs_present = None;
    let mut effects_entry_present = None;
    let mut outcome = None;
    let mut immediate_attempts = Vec::new();
    let mut late_retained_attempts = Vec::new();
    let mut final_payload_state = None;
    let mut saw_end = false;

    for line in stdout.lines().filter(|l| !l.trim().is_empty()) {
        let cols: Vec<&str> = line.split('\t').collect();
        match cols[0] {
            "PROVENANCE" => {
                if cols.len() != 4 {
                    return Err(Classification::HarnessFailed {
                        stage: "parse-provenance".into(),
                        detail: format!("malformed PROVENANCE line: {line}"),
                    });
                }
                loaded_from = Some(cols[1].to_string());
                stubs_present = cols[2].strip_prefix("stubs=").and_then(|v| v.parse().ok());
                effects_entry_present = cols[3].strip_prefix("entry=").and_then(|v| v.parse().ok());
            }
            "IMMEDIATE_OUTCOME" => {
                if cols.len() != 4 {
                    return Err(Classification::HarnessFailed {
                        stage: "parse-outcome".into(),
                        detail: format!("malformed IMMEDIATE_OUTCOME line: {line}"),
                    });
                }
                let status: u16 = cols[3].parse().map_err(|e| Classification::HarnessFailed {
                    stage: "parse-status".into(),
                    detail: format!("status: {e}"),
                })?;
                outcome = Some(match cols[1] {
                    "RETURN" => CallOutcome::Return {
                        value: cols[2].parse().map_err(|e| Classification::HarnessFailed {
                            stage: "parse-return".into(),
                            detail: format!("return value: {e}"),
                        })?,
                        status,
                    },
                    "THROW" => CallOutcome::Throw {
                        exception: cols[2].to_string(),
                        status,
                    },
                    other => {
                        return Err(Classification::HarnessFailed {
                            stage: "parse-outcome-kind".into(),
                            detail: format!("unknown outcome tag {other}"),
                        })
                    }
                });
            }
            "IMMEDIATE_ATTEMPT" => {
                immediate_attempts.push(parse_attempt_line(&cols).map_err(|detail| {
                    Classification::HarnessFailed {
                        stage: "parse-immediate-attempt".into(),
                        detail,
                    }
                })?);
            }
            "LATE_ATTEMPT" => {
                late_retained_attempts.push(parse_attempt_line(&cols).map_err(|detail| {
                    Classification::HarnessFailed {
                        stage: "parse-late-attempt".into(),
                        detail,
                    }
                })?);
            }
            "FINAL_PAYLOAD_STATE" => {
                if cols.len() != 4 {
                    return Err(Classification::HarnessFailed {
                        stage: "parse-final-state".into(),
                        detail: format!("malformed FINAL_PAYLOAD_STATE: {line}"),
                    });
                }
                final_payload_state = Some(FinalPayloadState {
                    payload_class: cols[1].to_string(),
                    total: cols[2].parse().map_err(|e| Classification::HarnessFailed {
                        stage: "parse-final-total".into(),
                        detail: format!("{e}"),
                    })?,
                    quantity: cols[3].parse().map_err(|e| Classification::HarnessFailed {
                        stage: "parse-final-quantity".into(),
                        detail: format!("{e}"),
                    })?,
                });
            }
            "SNAPSHOT_END" => {
                saw_end = true;
            }
            other => {
                return Err(Classification::HarnessFailed {
                    stage: "parse-unknown-tag".into(),
                    detail: format!("unexpected line tag {other}"),
                })
            }
        }
    }

    if !saw_end {
        return Err(Classification::HarnessFailed {
            stage: "missing-end-marker".into(),
            detail: "reference JVM output lacked SNAPSHOT_END sentinel".into(),
        });
    }
    Ok(ReferenceObservation {
        loaded_from: loaded_from.ok_or_else(|| Classification::HarnessFailed {
            stage: "missing-provenance".into(),
            detail: "reference JVM output lacked PROVENANCE".into(),
        })?,
        stubs_present: stubs_present.ok_or_else(|| Classification::HarnessFailed {
            stage: "missing-stubs-flag".into(),
            detail: "reference JVM output lacked stubs flag".into(),
        })?,
        effects_entry_present: effects_entry_present.ok_or_else(|| {
            Classification::HarnessFailed {
                stage: "missing-entry-flag".into(),
                detail: "reference JVM output lacked entry flag".into(),
            }
        })?,
        outcome: outcome.ok_or_else(|| Classification::HarnessFailed {
            stage: "missing-outcome".into(),
            detail: "reference JVM output lacked IMMEDIATE_OUTCOME".into(),
        })?,
        immediate_attempts,
        late_retained_attempts,
        final_payload_state,
    })
}

/// Executes the unmodified compiled controller on a fresh JVM with `-Xverify:all` against the
/// independent `ImmediateSnapshotSink` (and `ReferenceRetainingRecorder` control).
fn run_reference_jvm(
    variant_name: &str,
    main_class: &str,
    cents: i64,
    quantity: i32,
) -> Result<ReferenceObservation, Classification> {
    let env = env_fixture().expect("java tools checked");
    let variant_dir = &env.variants[variant_name];
    let controller_fqcn = &env.class_names[variant_name];
    let cp = join_cp(&[variant_dir, &env.spring, &env.refsink]);
    let mut cmd = Command::new("java");
    cmd.args(["-Xverify:all", "-cp", &cp, main_class, controller_fqcn])
        .arg(cents.to_string())
        .arg(quantity.to_string());
    match run_bounded(cmd, &env.root.join("io"), Duration::from_secs(30)) {
        ProcessRun::TimedOut { elapsed_ms, stderr } => Err(Classification::HarnessFailed {
            stage: "jvm-timeout".into(),
            detail: format!("timed out after {elapsed_ms}ms: {stderr}"),
        }),
        ProcessRun::Completed {
            code: Some(0),
            stdout,
            ..
        } => parse_reference_stdout(&stdout),
        ProcessRun::Completed {
            code,
            stdout,
            stderr,
        } => Err(Classification::HarnessFailed {
            stage: "jvm-exit".into(),
            detail: format!("exit={code:?} stdout={stdout} stderr={stderr}"),
        }),
    }
}

fn spec_of(dir: &Path) -> EntryPointSpec {
    observe::entry_points(dir)
        .expect("entry points readable")
        .into_iter()
        .find(|s| s.id == "POST /quotes")
        .expect("POST /quotes present")
}

fn golden_claim_with_bound(trace_bound: u32) -> CanonicalClaim {
    let mut claim: CanonicalClaim = serde_json::from_str(
        &std::fs::read_to_string(foundations_root().join("golden/claim.json")).unwrap(),
    )
    .unwrap();
    claim.environment.as_mut().unwrap().trace_bound = trace_bound;
    claim.bounds = ClaimBounds {
        unwind: 16,
        max_array_length: 8,
    };
    claim
}

/// Decodes a `jvmcontract::effects::Trace` into our canonical `AttemptSnapshot` sequence using
/// the typed `i64` words in `Trace.attempts[*].1` (`[null_mask, topic_idx, total, quantity]`) plus
/// the rendered topic literal, keeping the oracle path independent of `effects::read_path`.
fn decode_recorder_attempts(claim: &CanonicalClaim, trace: &Trace) -> Vec<AttemptSnapshot> {
    let calls = &claim.environment.as_ref().unwrap().calls;
    trace
        .attempts
        .iter()
        .enumerate()
        .map(|(idx, (call_idx, raw_words, rendered))| {
            assert!(
                raw_words.len() >= 4,
                "expected [null_mask, topic_id, total, quantity] in recorded key, got {raw_words:?} ({rendered})"
            );
            let null_mask = raw_words[0];
            let total = raw_words[2];
            let quantity = raw_words[3];
            let topic_text = if null_mask & 1 != 0 {
                None
            } else {
                let after_key = rendered
                    .split_once("topic=\"")
                    .map(|(_, rest)| rest)
                    .unwrap_or_else(|| panic!("expected topic literal in {rendered}"));
                let raw_lit = after_key
                    .split_once("\", ")
                    .map(|(lit, _)| lit)
                    .unwrap_or_else(|| panic!("expected closing quote in {rendered}"));
                Some(raw_lit.to_string())
            };
            let topic_units = topic_text.as_ref().map(|s| s.encode_utf16().collect());
            AttemptSnapshot {
                order: idx,
                call_identity: calls[*call_idx].call.clone(),
                topic_units,
                topic_text,
                payload_class: String::new(),
                payload_identity: 0,
                null_mask,
                total,
                quantity,
            }
        })
        .collect()
}

/// Disposable faulty control #2: order-insensitive multiset reader.
fn order_insensitive_equal(a: &[AttemptSnapshot], b: &[AttemptSnapshot]) -> bool {
    let key = |s: &AttemptSnapshot| {
        (
            s.call_identity.clone(),
            s.topic_units.clone(),
            s.null_mask,
            s.total,
            s.quantity,
        )
    };
    let mut ka: Vec<_> = a.iter().map(key).collect();
    let mut kb: Vec<_> = b.iter().map(key).collect();
    ka.sort();
    kb.sort();
    ka == kb
}

fn compare_attempt_fields(
    expected: &AttemptSnapshot,
    actual: &AttemptSnapshot,
) -> Option<(&'static str, String, String)> {
    if expected.call_identity != actual.call_identity {
        return Some((
            "call",
            expected.call_identity.clone(),
            actual.call_identity.clone(),
        ));
    }
    if expected.null_mask != actual.null_mask {
        return Some((
            "null_mask",
            expected.null_mask.to_string(),
            actual.null_mask.to_string(),
        ));
    }
    if expected.topic_units != actual.topic_units {
        return Some((
            "topic",
            format!("{:?}", expected.topic_text),
            format!("{:?}", actual.topic_text),
        ));
    }
    if expected.total != actual.total {
        return Some((
            "data.total",
            expected.total.to_string(),
            actual.total.to_string(),
        ));
    }
    if expected.quantity != actual.quantity {
        return Some((
            "data.quantity",
            expected.quantity.to_string(),
            actual.quantity.to_string(),
        ));
    }
    None
}

/// Reconciles an expected sequence of attempt snapshots against an observed sequence,
/// identifying the exact first 0-based position where a missing event, extra event, reordering,
/// or changed value occurs.
fn reconcile_attempt_sequences(
    expected_outcome: &str,
    actual_outcome: &str,
    expected: &[AttemptSnapshot],
    actual: &[AttemptSnapshot],
    require_at_least_one_send: bool,
) -> Classification {
    if expected_outcome != actual_outcome {
        return Classification::Diverged {
            first_diff_index: None,
            kind: DifferenceKind::OutcomeMismatch {
                expected: expected_outcome.to_string(),
                actual: actual_outcome.to_string(),
            },
        };
    }
    let common = expected.len().min(actual.len());
    let same_multiset = expected.len() == actual.len() && order_insensitive_equal(expected, actual);
    for idx in 0..common {
        if let Some((field, exp_val, act_val)) = compare_attempt_fields(&expected[idx], &actual[idx])
        {
            let kind = if same_multiset {
                DifferenceKind::Reordered {
                    expected_total: expected[idx].total,
                    actual_total: actual[idx].total,
                }
            } else {
                DifferenceKind::ValueChanged {
                    field,
                    expected: exp_val,
                    actual: act_val,
                }
            };
            return Classification::Diverged {
                first_diff_index: Some(idx),
                kind,
            };
        }
    }
    if expected.len() > actual.len() {
        return Classification::Diverged {
            first_diff_index: Some(common),
            kind: DifferenceKind::MissingAttempt {
                expected_total: expected[common].total,
            },
        };
    }
    if actual.len() > expected.len() {
        return Classification::Diverged {
            first_diff_index: Some(common),
            kind: DifferenceKind::ExtraAttempt {
                actual_total: actual[common].total,
            },
        };
    }
    if expected.is_empty() && require_at_least_one_send {
        return Classification::NoSendReached {
            outcome: expected_outcome.to_string(),
        };
    }
    Classification::Matched {
        attempts: expected.len(),
    }
}

/// Reconciles the independent reference JVM observation against `jvmcontract`'s generated recorder
/// `Trace`. On an unresolved trace:
/// - requires the exact trace-bound overrun reason (`more attempts than the trace bound, {bound}`),
/// - verifies that the outcome and every recorded prefix attempt (`0..recorded_prefix.len()`)
///   match the corresponding prefix of `reference.immediate_attempts` before returning
///   `UnresolvedOverrun` (a wrong prefix value still pinpoints `Diverged`), and
/// - classifies non-bound unresolved markers (`unmodeled` dependency calls, etc.) separately.
fn reconcile_with_recorder_trace(
    reference: &ReferenceObservation,
    claim: &CanonicalClaim,
    recorded: &Trace,
    require_at_least_one_send: bool,
) -> Classification {
    let bound = claim.environment.as_ref().unwrap().trace_bound;
    let decoded = decode_recorder_attempts(claim, recorded);
    if !recorded.unresolved.is_empty() {
        let joined = recorded.unresolved.join("; ");
        if recorded
            .unresolved
            .iter()
            .any(|u| u.contains("environment model doesn't model"))
        {
            return Classification::MissingModelData { reason: joined };
        }
        let expected_overrun = format!("more attempts than the trace bound, {bound}");
        let only_overrun = recorded
            .unresolved
            .iter()
            .all(|u| u == &expected_overrun);
        if !only_overrun {
            return Classification::OtherUnresolved { reason: joined };
        }
        let expected_outcome = reference.outcome.trace_words();
        if expected_outcome != recorded.outcome {
            return Classification::Diverged {
                first_diff_index: None,
                kind: DifferenceKind::OutcomeMismatch {
                    expected: expected_outcome,
                    actual: recorded.outcome.clone(),
                },
            };
        }
        // Confirm every recorded prefix attempt matches the independent reference sink's prefix.
        let prefix_len = decoded.len();
        if prefix_len != bound as usize || reference.immediate_attempts.len() <= prefix_len {
            return Classification::OtherUnresolved {
                reason: format!(
                    "unexpected overrun lengths: bound={bound}, reference_attempts={}, recorded_prefix={prefix_len} ({joined})",
                    reference.immediate_attempts.len()
                ),
            };
        }
        for idx in 0..prefix_len {
            if let Some((field, exp_val, act_val)) =
                compare_attempt_fields(&reference.immediate_attempts[idx], &decoded[idx])
            {
                return Classification::Diverged {
                    first_diff_index: Some(idx),
                    kind: DifferenceKind::ValueChanged {
                        field,
                        expected: exp_val,
                        actual: act_val,
                    },
                };
            }
        }
        return Classification::UnresolvedOverrun {
            bound,
            reference_attempts: reference.immediate_attempts.len(),
            recorded_prefix_len: prefix_len,
            reason: joined,
        };
    }
    reconcile_attempt_sequences(
        &reference.outcome.trace_words(),
        &recorded.outcome,
        &reference.immediate_attempts,
        &decoded,
        require_at_least_one_send,
    )
}

/// Classifies an `effects::check` result when checking for missing model data.
fn classify_check_for_model_gaps(result: &Result<Checked, Unsupported>) -> Option<Classification> {
    match result {
        Err(u) => Some(Classification::MissingModelData {
            reason: u.to_string(),
        }),
        Ok(checked)
            if checked.outcome.verdict == Verdict::Unresolved
                && checked.reason.as_deref().is_some_and(|r| {
                    r.contains("nothing followed implements it")
                        || r.contains("doesn't model")
                        || r.contains("without a model")
                }) =>
        {
            Some(Classification::MissingModelData {
                reason: checked.reason.clone().unwrap_or_default(),
            })
        }
        _ => None,
    }
}

/// Obtains `jvmcontract`'s generated recorder `Trace` for the unmodified `variant_name` on the
/// exact initial input `(cents, quantity)` and `claim` (`trace_bound >= attempts`) using
/// supported public `effects::check` against its precompiled single-point perturbation probe.
fn obtain_recorder_trace_at_point(
    variant_name: &str,
    claim: &CanonicalClaim,
    cents: i64,
    quantity: i32,
) -> Trace {
    let env = env_fixture().unwrap();
    let variant_dir = &env.variants[variant_name];
    let probe_dir = &env.variants[&probe_key(variant_name, cents, quantity)];
    let checked = effects::check(
        claim,
        &spec_of(variant_dir),
        &spec_of(probe_dir),
        variant_dir,
        probe_dir,
    )
    .unwrap_or_else(|u| panic!("point trace check for {variant_name} failed: {u}"));
    assert_eq!(
        checked.outcome.verdict,
        Verdict::Refuted,
        "point perturbation must refute at ({cents}, {quantity}): {checked:?}"
    );
    let expected_prefix = format!("POST /quotes on cents={cents}, quantity={quantity}:");
    let witness = checked
        .outcome
        .witness
        .as_deref()
        .expect("refutation carries JVM witness");
    assert!(
        witness.starts_with(&expected_prefix),
        "expected witness on identical input ({cents}, {quantity}), got: {witness}"
    );
    checked
        .before
        .expect("Checked.before holds the old build's decoded JVM recorder trace")
}

fn obs_state(checked: &Checked, id: &str) -> ObservationState {
    checked
        .outcome
        .accounting
        .iter()
        .find(|a| a.observation == id)
        .unwrap_or_else(|| panic!("missing observation {id} in {:?}", checked.outcome.accounting))
        .state
}

fn assert_unmodified_provenance(variant_dir: &Path, obs: &ReferenceObservation) {
    let expected_real = std::fs::canonicalize(variant_dir).unwrap();
    let loaded_real = std::fs::canonicalize(&obs.loaded_from).unwrap();
    assert_eq!(
        loaded_real, expected_real,
        "reference JVM must load original compiled controller from {}, got {}",
        expected_real.display(),
        obs.loaded_from
    );
    assert!(
        !obs.stubs_present && !obs.effects_entry_present,
        "reference JVM must not contain checker generated classes: stubs={}, entry={}",
        obs.stubs_present,
        obs.effects_entry_present
    );
}

#[test]
fn mutable_two_send_traces_match_independent_sink_and_preserve_controller_bytes() {
    jvmcontract::tool_tier!();
    let Some(env) = env_fixture() else {
        return;
    };

    let variants = [
        ("m_1_2", [1_i64, 2_i64], Some(2_i64), true),
        ("m_2_2", [2_i64, 2_i64], Some(2_i64), true),
        ("f_1_2", [1_i64, 2_i64], Some(2_i64), false),
        ("m_1_2_post_99", [1_i64, 2_i64], Some(99_i64), true),
        ("m_2_1", [2_i64, 1_i64], Some(1_i64), true),
    ];

    let claim_b2 = golden_claim_with_bound(2);
    let (cents, quantity) = (100_i64, 1_i32);

    let mut digests_before = BTreeMap::new();
    let mut ref_obs = BTreeMap::new();

    for (name, expected_totals, expected_final, shared_instance) in variants {
        let dir = &env.variants[name];
        let before = class_digests(dir);
        assert!(
            !before.keys().any(|k| k.contains("Jvmcontract")),
            "variant directory {name} must hold no checker classes: {before:?}"
        );
        let obs = run_reference_jvm(name, "refsink.ReferenceMain", cents, quantity)
            .expect("reference JVM succeeds");
        assert_unmodified_provenance(dir, &obs);
        assert_eq!(
            obs.outcome,
            CallOutcome::Return {
                value: 100,
                status: 200
            },
            "{name} return value and HTTP status must remain equal"
        );
        assert_eq!(obs.immediate_attempts.len(), 2, "{name}");
        assert_eq!(
            [obs.immediate_attempts[0].total, obs.immediate_attempts[1].total],
            expected_totals,
            "{name} immediate totals"
        );
        assert_eq!(
            [
                obs.immediate_attempts[0].quantity,
                obs.immediate_attempts[1].quantity
            ],
            [1, 1],
            "{name} immediate quantities"
        );
        assert_eq!(
            [
                obs.immediate_attempts[0].topic_text.as_deref(),
                obs.immediate_attempts[1].topic_text.as_deref()
            ],
            [Some("quotes"), Some("quotes")]
        );
        assert_eq!(
            [
                obs.immediate_attempts[0].call_identity.as_str(),
                obs.immediate_attempts[1].call_identity.as_str()
            ],
            [SEND_CALL, SEND_CALL]
        );
        if shared_instance {
            assert_ne!(obs.immediate_attempts[0].payload_identity, 0);
            assert_eq!(
                obs.immediate_attempts[0].payload_identity,
                obs.immediate_attempts[1].payload_identity,
                "{name} must send the exact same mutable object twice"
            );
        } else {
            assert_ne!(
                obs.immediate_attempts[0].payload_identity,
                obs.immediate_attempts[1].payload_identity,
                "{name} must send two fresh instances"
            );
        }
        assert_eq!(
            obs.final_payload_state.as_ref().map(|s| s.total),
            expected_final,
            "{name} final object state"
        );

        let rec_trace = obtain_recorder_trace_at_point(name, &claim_b2, cents, quantity);
        assert_eq!(
            reconcile_with_recorder_trace(&obs, &claim_b2, &rec_trace, true),
            Classification::Matched { attempts: 2 },
            "{name} generated recorder trace must match independent sink"
        );

        digests_before.insert(name, before);
        ref_obs.insert(name, obs);
    }

    assert_eq!(
        ref_obs["m_1_2"].final_payload_state,
        ref_obs["m_2_2"].final_payload_state
    );
    assert_eq!(ref_obs["m_1_2"].outcome, ref_obs["m_2_2"].outcome);

    for (name, before) in &digests_before {
        assert_eq!(
            &class_digests(&env.variants[*name]),
            before,
            "original compiled bytes of {name} must remain untouched"
        );
    }
}

#[test]
fn mutable_two_send_verdicts_and_disposable_fault_controls_distinguish_late_and_unordered_reads() {
    jvmcontract::tool_tier!();
    let Some(env) = env_fixture() else {
        return;
    };

    let (cents, quantity) = (100_i64, 1_i32);
    let obs_m_1_2 = run_reference_jvm("m_1_2", "refsink.ReferenceMain", cents, quantity).unwrap();
    let obs_m_2_2 = run_reference_jvm("m_2_2", "refsink.ReferenceMain", cents, quantity).unwrap();
    let obs_post_99 =
        run_reference_jvm("m_1_2_post_99", "refsink.ReferenceMain", cents, quantity).unwrap();
    let obs_m_2_1 = run_reference_jvm("m_2_1", "refsink.ReferenceMain", cents, quantity).unwrap();

    // Disposable Faulty Control #1: Reference-retaining recorder fails on m_1_2 (erases [1, 2] vs [2, 2])
    // and gets corrupted by post-final-send mutation on m_1_2_post_99 ([99, 99]).
    let late_m_1_2 = &obs_m_1_2.late_retained_attempts;
    let late_m_2_2 = &obs_m_2_2.late_retained_attempts;
    assert_eq!([late_m_1_2[0].total, late_m_1_2[1].total], [2, 2]);
    assert_eq!(
        reconcile_attempt_sequences("returns 100", "returns 100", late_m_1_2, late_m_2_2, true),
        Classification::Matched { attempts: 2 },
        "late reference-retaining recorder falsely equates [1, 2] and [2, 2]"
    );
    assert_eq!(
        reconcile_attempt_sequences(
            "returns 100",
            "returns 100",
            &obs_m_1_2.immediate_attempts,
            late_m_1_2,
            true,
        ),
        Classification::Diverged {
            first_diff_index: Some(0),
            kind: DifferenceKind::ValueChanged {
                field: "data.total",
                expected: "1".into(),
                actual: "2".into(),
            },
        }
    );

    let late_post_99 = &obs_post_99.late_retained_attempts;
    assert_eq!([late_post_99[0].total, late_post_99[1].total], [99, 99]);
    assert_eq!(
        reconcile_attempt_sequences(
            "returns 100",
            "returns 100",
            &obs_post_99.immediate_attempts,
            late_post_99,
            true,
        ),
        Classification::Diverged {
            first_diff_index: Some(0),
            kind: DifferenceKind::ValueChanged {
                field: "data.total",
                expected: "1".into(),
                actual: "99".into(),
            },
        }
    );

    // Disposable Faulty Control #2: Order-insensitive reader falsely equates [1, 2] and [2, 1].
    assert!(order_insensitive_equal(
        &obs_m_1_2.immediate_attempts,
        &obs_m_2_1.immediate_attempts
    ));
    assert_eq!(
        reconcile_attempt_sequences(
            "returns 100",
            "returns 100",
            &obs_m_1_2.immediate_attempts,
            &obs_m_2_1.immediate_attempts,
            true,
        ),
        Classification::Diverged {
            first_diff_index: Some(0),
            kind: DifferenceKind::Reordered {
                expected_total: 1,
                actual_total: 2,
            },
        }
    );

    // Symbolic observation verdicts reconciled separately via effects::check.
    let claim_b2 = golden_claim_with_bound(2);
    let check_pair = |a: &str, b: &str| {
        let (da, db) = (&env.variants[a], &env.variants[b]);
        effects::check(&claim_b2, &spec_of(da), &spec_of(db), da, db)
            .unwrap_or_else(|u| panic!("{a} vs {b}: {u}"))
    };

    let same_fresh = check_pair("m_1_2", "f_1_2");
    assert_eq!(same_fresh.outcome.verdict, Verdict::Verified, "{same_fresh:?}");
    for id in ["result", "exception", "status", SEND_OBS] {
        assert_eq!(obs_state(&same_fresh, id), ObservationState::Preserved);
    }

    let same_post = check_pair("m_1_2", "m_1_2_post_99");
    assert_eq!(same_post.outcome.verdict, Verdict::Verified, "{same_post:?}");
    assert_eq!(obs_state(&same_post, SEND_OBS), ObservationState::Preserved);

    let diff_2_2 = check_pair("m_1_2", "m_2_2");
    assert_eq!(diff_2_2.outcome.verdict, Verdict::Refuted, "{diff_2_2:?}");
    assert_eq!(obs_state(&diff_2_2, SEND_OBS), ObservationState::Refuted);
    assert_eq!(obs_state(&diff_2_2, "result"), ObservationState::Unresolved);
    assert_eq!(
        diff_2_2.before.as_ref().unwrap().outcome,
        diff_2_2.after.as_ref().unwrap().outcome
    );

    let diff_order = check_pair("m_1_2", "m_2_1");
    assert_eq!(diff_order.outcome.verdict, Verdict::Refuted, "{diff_order:?}");
    assert_eq!(obs_state(&diff_order, SEND_OBS), ObservationState::Refuted);
    assert_eq!(obs_state(&diff_order, "result"), ObservationState::Unresolved);
}

#[derive(Debug, Serialize)]
struct ReceiptVariantRow {
    name: String,
    focal_name: String,
    full_class_digests: BTreeMap<String, String>,
    focal_class_digests: BTreeMap<String, String>,
    outcome: CallOutcome,
    immediate_attempts: Vec<AttemptSnapshot>,
    late_retained_attempts: Vec<AttemptSnapshot>,
    final_payload_state: Option<FinalPayloadState>,
    recorder_attempts_bound_2: Vec<AttemptSnapshot>,
    recorder_prefix_attempts_bound_1: Vec<AttemptSnapshot>,
    reconciliation_bound_2: Classification,
    reconciliation_bound_1: Classification,
}

#[derive(Debug, Serialize)]
struct EvidenceReceipt {
    subject: &'static str,
    input_cents: i64,
    input_quantity: i32,
    tools: BTreeMap<&'static str, String>,
    sink_class_digests: BTreeMap<String, String>,
    spring_class_digests: BTreeMap<String, String>,
    prefix_focal_class_digests: BTreeMap<String, String>,
    claim_bound_2: CanonicalClaim,
    claim_bound_1: CanonicalClaim,
    variants: Vec<ReceiptVariantRow>,
    verdicts_bound_2: BTreeMap<&'static str, Verdict>,
    verdicts_bound_1: BTreeMap<&'static str, Verdict>,
}

const REVIEWER_SPECS: &[(&str, &str, [i64; 2], [i64; 2], Option<i64>)] = &[
    (
        "r_shared_neg17_23_neg31",
        "r_shared_neg17_23_neg31_focal",
        [-17_i64, 23_i64],
        [-31_i64, -31_i64],
        Some(-31_i64),
    ),
    (
        "r_shared_23_23_neg31",
        "r_shared_23_23_neg31_focal",
        [23_i64, 23_i64],
        [-31_i64, -31_i64],
        Some(-31_i64),
    ),
    (
        "r_fresh_neg17_23",
        "r_fresh_neg17_23_focal",
        [-17_i64, 23_i64],
        [-17_i64, 23_i64],
        Some(23_i64),
    ),
    (
        "r_reversed_23_neg17_neg31",
        "r_reversed_23_neg17_neg31_focal",
        [23_i64, -17_i64],
        [-31_i64, -31_i64],
        Some(-31_i64),
    ),
    (
        "r_shared_neg17_23_83",
        "r_shared_neg17_23_83_focal",
        [-17_i64, 23_i64],
        [83_i64, 83_i64],
        Some(83_i64),
    ),
];

#[test]
fn reviewer_preselected_mutations_match_independent_sink_at_exact_bound() {
    jvmcontract::tool_tier!();
    let Some(env) = env_fixture() else {
        return;
    };

    let (cents, quantity) = (100_i64, 7_i32);
    let claim_b2 = golden_claim_with_bound(2);

    for &(name, _, exp_imm, exp_late, exp_final) in REVIEWER_SPECS {
        let full_dir = &env.variants[name];
        let obs = run_reference_jvm(name, "refsink.ReferenceMain", cents, quantity).unwrap();
        assert_unmodified_provenance(full_dir, &obs);
        assert_eq!(
            obs.outcome,
            CallOutcome::Return {
                value: 700,
                status: 200
            }
        );
        assert_eq!(
            [obs.immediate_attempts[0].total, obs.immediate_attempts[1].total],
            exp_imm,
            "{name} immediate totals"
        );
        assert_eq!(
            [
                obs.immediate_attempts[0].quantity,
                obs.immediate_attempts[1].quantity
            ],
            [7, 7],
            "{name} immediate quantities"
        );
        assert_eq!(
            [
                obs.immediate_attempts[0].topic_text.as_deref(),
                obs.immediate_attempts[1].topic_text.as_deref()
            ],
            [Some("quotes"), Some("quotes")]
        );
        assert_eq!(
            [
                obs.late_retained_attempts[0].total,
                obs.late_retained_attempts[1].total
            ],
            exp_late,
            "{name} late retained totals"
        );
        assert_eq!(
            obs.final_payload_state.as_ref().map(|s| s.total),
            exp_final,
            "{name} final total"
        );

        let rec_b2 = obtain_recorder_trace_at_point(name, &claim_b2, cents, quantity);
        let rec_b2_decoded = decode_recorder_attempts(&claim_b2, &rec_b2);
        assert_eq!(
            [rec_b2_decoded[0].total, rec_b2_decoded[1].total],
            exp_imm,
            "{name} recorder typed i64 totals"
        );
        assert_eq!(
            [rec_b2_decoded[0].quantity, rec_b2_decoded[1].quantity],
            [7, 7]
        );
        assert_eq!(
            reconcile_with_recorder_trace(&obs, &claim_b2, &rec_b2, true),
            Classification::Matched { attempts: 2 }
        );
    }
}

#[test]
fn reviewer_preselected_mutations_verify_prefix_and_remain_unresolved_on_bound_overrun() {
    jvmcontract::tool_tier!();
    let Some(env) = env_fixture() else {
        return;
    };

    let (cents, quantity) = (100_i64, 7_i32);
    let claim_b1 = golden_claim_with_bound(1);
    let prefix_focal_dir = &env.variants["r_one_prefix_focal"];
    let prefix_focal_spec = spec_of(prefix_focal_dir);

    for &(name, focal_name, exp_imm, _, _) in REVIEWER_SPECS {
        let focal_dir = &env.variants[focal_name];
        let focal_obs =
            run_reference_jvm(focal_name, "refsink.ReferenceMain", cents, quantity).unwrap();
        assert_unmodified_provenance(focal_dir, &focal_obs);
        assert_eq!(
            [
                focal_obs.immediate_attempts[0].total,
                focal_obs.immediate_attempts[1].total
            ],
            exp_imm
        );

        let overrun = effects::check(
            &claim_b1,
            &spec_of(focal_dir),
            &prefix_focal_spec,
            focal_dir,
            prefix_focal_dir,
        )
        .unwrap();
        assert_eq!(
            overrun.outcome.verdict,
            Verdict::Unresolved,
            "{name} overrun at bound 1 must stay Unresolved (never truncate to match prefix): {overrun:?}"
        );
        assert!(
            overrun.reason.as_deref().is_some_and(|r| {
                r.starts_with("on cents=100, quantity=7, a bound or a snapshot is reached:")
            }),
            "expected overrun witness on (100, 7), got {:?}",
            overrun.reason
        );
        let rec_b1 = overrun.before.expect("overrun trace recorded");
        assert_eq!(rec_b1.attempts.len(), 1, "prefix stopped at capacity 1");
        let rec_b1_decoded = decode_recorder_attempts(&claim_b1, &rec_b1);
        assert_eq!(
            rec_b1_decoded[0].total, exp_imm[0],
            "{name} bound-1 recorded prefix must match first reference attempt"
        );
        assert_eq!(rec_b1_decoded[0].quantity, 7);
        assert_eq!(rec_b1_decoded[0].topic_text.as_deref(), Some("quotes"));
        assert_eq!(rec_b1_decoded[0].call_identity, SEND_CALL);
        assert_eq!(
            reconcile_with_recorder_trace(&focal_obs, &claim_b1, &rec_b1, true),
            Classification::UnresolvedOverrun {
                bound: 1,
                reference_attempts: 2,
                recorded_prefix_len: 1,
                reason: "more attempts than the trace bound, 1".into(),
            }
        );

        // Negative control on prefix verification: if the recorded bound-1 prefix had a corrupted
        // first attempt (e.g. late value -31 instead of exp_imm[0]), reconcile_with_recorder_trace
        // must pinpoint Diverged at index 0 rather than reporting UnresolvedOverrun.
        let mut corrupted_prefix_trace = rec_b1.clone();
        corrupted_prefix_trace.attempts[0].1[2] = -31;
        assert_eq!(
            reconcile_with_recorder_trace(&focal_obs, &claim_b1, &corrupted_prefix_trace, true),
            Classification::Diverged {
                first_diff_index: Some(0),
                kind: DifferenceKind::ValueChanged {
                    field: "data.total",
                    expected: exp_imm[0].to_string(),
                    actual: "-31".into(),
                },
            }
        );

        // Negative control on unresolved reason specificity: a non-bound unresolved marker must
        // not classify as UnresolvedOverrun.
        let mut non_bound_unresolved = rec_b1.clone();
        non_bound_unresolved.unresolved = vec!["a NullPointerException, which a dependency left null may have caused".into()];
        assert!(matches!(
            reconcile_with_recorder_trace(&focal_obs, &claim_b1, &non_bound_unresolved, true),
            Classification::OtherUnresolved { .. }
        ));
    }
}

#[test]
fn reviewer_preselected_symbolic_verdicts_separate_cases_and_emit_bound_receipt() {
    jvmcontract::tool_tier!();
    let Some(env) = env_fixture() else {
        return;
    };

    let claim_b2 = golden_claim_with_bound(2);
    let claim_b1 = golden_claim_with_bound(1);

    let check_pair = |a: &str, b: &str, claim: &CanonicalClaim| {
        let (da, db) = (&env.variants[a], &env.variants[b]);
        effects::check(claim, &spec_of(da), &spec_of(db), da, db).unwrap()
    };

    let pairs = [
        (
            "shared_vs_fresh",
            "r_shared_neg17_23_neg31",
            "r_fresh_neg17_23",
            Verdict::Verified,
        ),
        (
            "shared_vs_post83",
            "r_shared_neg17_23_neg31",
            "r_shared_neg17_23_83",
            Verdict::Verified,
        ),
        (
            "shared_vs_23_23",
            "r_shared_neg17_23_neg31",
            "r_shared_23_23_neg31",
            Verdict::Refuted,
        ),
        (
            "shared_vs_reversed",
            "r_shared_neg17_23_neg31",
            "r_reversed_23_neg17_neg31",
            Verdict::Refuted,
        ),
    ];

    let mut verdicts_b2 = BTreeMap::new();
    let mut verdicts_b1 = BTreeMap::new();

    for (label, a, b, expected_b2) in pairs {
        let c2 = check_pair(a, b, &claim_b2);
        assert_eq!(c2.outcome.verdict, expected_b2, "{label} at bound 2: {c2:?}");
        verdicts_b2.insert(label, c2.outcome.verdict);

        let c1 = check_pair(a, b, &claim_b1);
        assert_eq!(
            c1.outcome.verdict,
            Verdict::Unresolved,
            "{label} at bound 1 must never truncate to Verified or Refuted: {c1:?}"
        );
        assert!(c1
            .outcome
            .accounting
            .iter()
            .all(|acc| acc.state == ObservationState::Unresolved));
        verdicts_b1.insert(label, c1.outcome.verdict);
    }

    if let Ok(receipt_path) = std::env::var("JVMCONTRACT_EFFECT_SNAPSHOTS_RECEIPT") {
        let (cents, quantity) = (100_i64, 7_i32);
        let prefix_focal_dir = &env.variants["r_one_prefix_focal"];
        let prefix_focal_spec = spec_of(prefix_focal_dir);
        let mut rows = Vec::new();
        for &(name, focal_name, _, _, _) in REVIEWER_SPECS {
            let full_dir = &env.variants[name];
            let focal_dir = &env.variants[focal_name];
            let obs = run_reference_jvm(name, "refsink.ReferenceMain", cents, quantity).unwrap();
            let focal_obs =
                run_reference_jvm(focal_name, "refsink.ReferenceMain", cents, quantity).unwrap();
            let rec_b2 = obtain_recorder_trace_at_point(name, &claim_b2, cents, quantity);
            let overrun = effects::check(
                &claim_b1,
                &spec_of(focal_dir),
                &prefix_focal_spec,
                focal_dir,
                prefix_focal_dir,
            )
            .unwrap();
            let rec_b1 = overrun.before.unwrap();
            let recon_b2 = reconcile_with_recorder_trace(&obs, &claim_b2, &rec_b2, true);
            let recon_b1 = reconcile_with_recorder_trace(&focal_obs, &claim_b1, &rec_b1, true);
            rows.push(ReceiptVariantRow {
                name: name.into(),
                focal_name: focal_name.into(),
                full_class_digests: class_digests(full_dir),
                focal_class_digests: class_digests(focal_dir),
                outcome: obs.outcome,
                immediate_attempts: obs.immediate_attempts,
                late_retained_attempts: obs.late_retained_attempts,
                final_payload_state: obs.final_payload_state,
                recorder_attempts_bound_2: decode_recorder_attempts(&claim_b2, &rec_b2),
                recorder_prefix_attempts_bound_1: decode_recorder_attempts(&claim_b1, &rec_b1),
                reconciliation_bound_2: recon_b2,
                reconciliation_bound_1: recon_b1,
            });
        }
        let mut tools = BTreeMap::new();
        tools.insert("javac", env.javac_version.clone());
        tools.insert("java", env.java_version.clone());
        tools.insert("rustc", env.rustc_version.clone());
        tools.insert("checker", "jvmcontract::effects (Engine::Native strict)".into());
        let receipt = EvidenceReceipt {
            subject: "POST /quotes",
            input_cents: cents,
            input_quantity: quantity,
            tools,
            sink_class_digests: class_digests(&env.refsink),
            spring_class_digests: class_digests(&env.spring),
            prefix_focal_class_digests: class_digests(prefix_focal_dir),
            claim_bound_2: claim_b2,
            claim_bound_1: claim_b1,
            variants: rows,
            verdicts_bound_2: verdicts_b2,
            verdicts_bound_1: verdicts_b1,
        };
        let p = PathBuf::from(receipt_path);
        if let Some(parent) = p.parent() {
            std::fs::create_dir_all(parent).unwrap();
        }
        std::fs::write(&p, serde_json::to_string_pretty(&receipt).unwrap()).unwrap();
    }
}

#[test]
fn trace_reconciler_pinpoints_missing_extra_and_value_changed_positions() {
    jvmcontract::tool_tier!();
    let Some(env) = env_fixture() else {
        return;
    };

    let (cents, quantity) = (100_i64, 1_i32);
    let claim_b2 = golden_claim_with_bound(2);

    let observe_and_decode = |name: &str, with_recorder: bool| {
        let obs = run_reference_jvm(name, "refsink.ReferenceMain", cents, quantity).unwrap();
        let rec = if with_recorder {
            let t = obtain_recorder_trace_at_point(name, &claim_b2, cents, quantity);
            assert_eq!(
                reconcile_with_recorder_trace(&obs, &claim_b2, &t, true),
                Classification::Matched {
                    attempts: obs.immediate_attempts.len()
                }
            );
            Some(decode_recorder_attempts(&claim_b2, &t))
        } else {
            None
        };
        (obs, rec)
    };

    let (obs_two, rec_two) = observe_and_decode("m_1_2", true);
    let (obs_one, rec_one) = observe_and_decode("pos_one", true);
    let (obs_none, _) = observe_and_decode("pos_none", false);
    let (obs_chg2, rec_chg2) = observe_and_decode("pos_chg2", true);
    let (obs_topic2, rec_topic2) = observe_and_decode("pos_topic2", true);

    assert_eq!(
        reconcile_attempt_sequences(
            "returns 100",
            "returns 100",
            &obs_two.immediate_attempts,
            &obs_none.immediate_attempts,
            true,
        ),
        Classification::Diverged {
            first_diff_index: Some(0),
            kind: DifferenceKind::MissingAttempt { expected_total: 1 },
        }
    );
    assert_eq!(
        reconcile_attempt_sequences(
            "returns 100",
            "returns 100",
            &obs_two.immediate_attempts,
            rec_one.as_ref().unwrap(),
            true,
        ),
        Classification::Diverged {
            first_diff_index: Some(1),
            kind: DifferenceKind::MissingAttempt { expected_total: 2 },
        }
    );
    assert_eq!(
        reconcile_attempt_sequences(
            "returns 100",
            "returns 100",
            &obs_one.immediate_attempts,
            rec_two.as_ref().unwrap(),
            true,
        ),
        Classification::Diverged {
            first_diff_index: Some(1),
            kind: DifferenceKind::ExtraAttempt { actual_total: 2 },
        }
    );
    assert_eq!(
        reconcile_attempt_sequences(
            "returns 100",
            "returns 100",
            &obs_two.immediate_attempts,
            rec_chg2.as_ref().unwrap(),
            true,
        ),
        Classification::Diverged {
            first_diff_index: Some(1),
            kind: DifferenceKind::ValueChanged {
                field: "data.total",
                expected: "2".into(),
                actual: "9".into(),
            },
        }
    );
    assert_eq!(obs_chg2.immediate_attempts[1].total, 9);

    assert_eq!(
        reconcile_attempt_sequences(
            "returns 100",
            "returns 100",
            &obs_two.immediate_attempts,
            rec_topic2.as_ref().unwrap(),
            true,
        ),
        Classification::Diverged {
            first_diff_index: Some(1),
            kind: DifferenceKind::ValueChanged {
                field: "topic",
                expected: "Some(\"quotes\")".into(),
                actual: "Some(\"audit\")".into(),
            },
        }
    );
    assert_eq!(
        obs_topic2.immediate_attempts[1].topic_text.as_deref(),
        Some("audit")
    );

    let check = |a: &str, b: &str| {
        let (da, db) = (&env.variants[a], &env.variants[b]);
        effects::check(&claim_b2, &spec_of(da), &spec_of(db), da, db)
            .unwrap()
            .outcome
            .verdict
    };
    assert_eq!(check("m_1_2", "pos_one"), Verdict::Refuted);
    assert_eq!(check("m_1_2", "pos_chg2"), Verdict::Refuted);
}

#[test]
fn trace_reconciler_pinpoints_reordering_position_past_shared_prefix() {
    jvmcontract::tool_tier!();
    let Some(env) = env_fixture() else {
        return;
    };

    let (cents, quantity) = (100_i64, 1_i32);
    let claim_b3 = golden_claim_with_bound(3);

    let obs_3a = run_reference_jvm("pos_3a", "refsink.ReferenceMain", cents, quantity).unwrap();
    let t_3a = obtain_recorder_trace_at_point("pos_3a", &claim_b3, cents, quantity);
    assert_eq!(
        reconcile_with_recorder_trace(&obs_3a, &claim_b3, &t_3a, true),
        Classification::Matched { attempts: 3 }
    );
    let rec_3a = decode_recorder_attempts(&claim_b3, &t_3a);

    let obs_3b = run_reference_jvm("pos_3b", "refsink.ReferenceMain", cents, quantity).unwrap();
    let t_3b = obtain_recorder_trace_at_point("pos_3b", &claim_b3, cents, quantity);
    assert_eq!(
        reconcile_with_recorder_trace(&obs_3b, &claim_b3, &t_3b, true),
        Classification::Matched { attempts: 3 }
    );
    let rec_3b = decode_recorder_attempts(&claim_b3, &t_3b);

    assert!(
        order_insensitive_equal(&obs_3a.immediate_attempts, &obs_3b.immediate_attempts),
        "order-insensitive reader falsely equates [10, 1, 2] and [10, 2, 1]"
    );
    assert_eq!(
        reconcile_attempt_sequences("returns 100", "returns 100", &rec_3a, &rec_3b, true),
        Classification::Diverged {
            first_diff_index: Some(1),
            kind: DifferenceKind::Reordered {
                expected_total: 1,
                actual_total: 2,
            },
        }
    );

    let (da, db) = (&env.variants["pos_3a"], &env.variants["pos_3b"]);
    assert_eq!(
        effects::check(&claim_b3, &spec_of(da), &spec_of(db), da, db)
            .unwrap()
            .outcome
            .verdict,
        Verdict::Refuted
    );
}

#[test]
fn debug_table_omission_preserves_unsupported_refusal_and_immutable_sends_reconcile_without_debug_info(
) {
    jvmcontract::tool_tier!();
    let Some(env) = env_fixture() else {
        return;
    };

    let dir_mut_no_g = &env.variants["mut_no_g"];
    let claim_b2 = golden_claim_with_bound(2);
    let spec_mut_no_g = spec_of(dir_mut_no_g);
    assert_eq!(
        spec_mut_no_g.observations,
        vec![
            Observation::Result,
            Observation::Exception,
            Observation::Status,
            Observation::Effect {
                call: SEND_CALL.into(),
                payload: vec!["topic".into(), "data".into()],
            },
        ],
        "without LocalVariableTable, static observation discovery sees erased Object parameter"
    );
    let refusal = effects::check(
        &claim_b2,
        &spec_mut_no_g,
        &spec_mut_no_g,
        dir_mut_no_g,
        dir_mut_no_g,
    );
    let err = refusal.expect_err("explicit data.total claim must refuse erased -g:none local");
    assert!(
        err.what
            .contains("the payload path data.total: java.lang.Object has no property total"),
        "unexpected refusal message: {err}"
    );
    assert_eq!(
        classify_check_for_model_gaps(&Err(err.clone())),
        Some(Classification::MissingModelData {
            reason: err.to_string()
        })
    );

    let (cents, quantity) = (100_i64, 1_i32);
    for (name, totals) in [
        ("imm_no_g_1_2", [1_i64, 2_i64]),
        ("imm_no_g_2_2", [2_i64, 2_i64]),
        ("imm_no_g_2_1", [2_i64, 1_i64]),
    ] {
        let dir = &env.variants[name];
        let obs = run_reference_jvm(name, "refsink.ReferenceMain", cents, quantity).unwrap();
        assert_unmodified_provenance(dir, &obs);
        assert_eq!(
            [obs.immediate_attempts[0].total, obs.immediate_attempts[1].total],
            totals
        );
        let rec = obtain_recorder_trace_at_point(name, &claim_b2, cents, quantity);
        assert_eq!(
            reconcile_with_recorder_trace(&obs, &claim_b2, &rec, true),
            Classification::Matched { attempts: 2 }
        );
    }

    let check = |a: &str, b: &str| {
        let (da, db) = (&env.variants[a], &env.variants[b]);
        effects::check(&claim_b2, &spec_of(da), &spec_of(db), da, db)
            .unwrap()
            .outcome
            .verdict
    };
    assert_eq!(check("imm_no_g_1_2", "imm_no_g_1_2_rw"), Verdict::Verified);
    assert_eq!(check("imm_no_g_1_2", "imm_no_g_2_2"), Verdict::Refuted);
    assert_eq!(check("imm_no_g_1_2", "imm_no_g_2_1"), Verdict::Refuted);
}

#[test]
fn no_send_reached_missing_model_data_and_failed_harness_are_classified_separately() {
    jvmcontract::tool_tier!();
    let Some(env) = env_fixture() else {
        return;
    };

    let claim_b2 = golden_claim_with_bound(2);

    // 1. Failure to reach a send:
    let obs_early = run_reference_jvm("m_1_2", "refsink.ReferenceMain", -5, 2).unwrap();
    assert!(obs_early.immediate_attempts.is_empty());
    let rec_early = obtain_recorder_trace_at_point("m_1_2", &claim_b2, -5, 2);
    let class_early = reconcile_with_recorder_trace(&obs_early, &claim_b2, &rec_early, true);
    assert_eq!(
        class_early,
        Classification::NoSendReached {
            outcome: "returns -10".into()
        }
    );

    let obs_throw = run_reference_jvm("m_1_2", "refsink.ReferenceMain", 100, 0).unwrap();
    assert!(obs_throw.immediate_attempts.is_empty());
    let rec_throw = obtain_recorder_trace_at_point("m_1_2", &claim_b2, 100, 0);
    let class_throw = reconcile_with_recorder_trace(&obs_throw, &claim_b2, &rec_throw, true);
    assert_eq!(
        class_throw,
        Classification::NoSendReached {
            outcome: "throws java.lang.IllegalArgumentException".into()
        }
    );

    // 2. Missing model data:
    let dir_unmodeled = &env.variants["modes_unmodeled_rates"];
    let spec_unmodeled = spec_of(dir_unmodeled);
    let res_unmodeled = effects::check(
        &claim_b2,
        &spec_unmodeled,
        &spec_unmodeled,
        dir_unmodeled,
        dir_unmodeled,
    );
    let class_unmodeled = classify_check_for_model_gaps(&res_unmodeled)
        .expect("unmodeled Rates.rate must classify as MissingModelData");
    assert!(
        matches!(&class_unmodeled, Classification::MissingModelData { reason } if reason.contains("Rates.rate")),
        "got {class_unmodeled:?}"
    );

    let dir_m_1_2 = &env.variants["m_1_2"];
    let dir_used_send = &env.variants["modes_used_send"];
    let res_used_send = effects::check(
        &claim_b2,
        &spec_of(dir_m_1_2),
        &spec_of(dir_used_send),
        dir_m_1_2,
        dir_used_send,
    );
    let class_used_send = classify_check_for_model_gaps(&res_used_send)
        .expect("used send result without CallModel must classify as MissingModelData");
    assert!(
        matches!(&class_used_send, Classification::MissingModelData { reason } if reason.contains("no model of its results")),
        "got {class_used_send:?}"
    );

    // 3. Failed harness:
    let class_bad_entry =
        run_reference_jvm("m_1_2", "refsink.MissingReferenceMain", 100, 1).unwrap_err();
    assert!(
        matches!(&class_bad_entry, Classification::HarnessFailed { stage, .. } if stage == "jvm-exit"),
        "got {class_bad_entry:?}"
    );

    let class_truncated = parse_reference_stdout(
        "PROVENANCE\t/path\tstubs=false\tentry=false\nIMMEDIATE_OUTCOME\tRETURN\t100\t200\n",
    )
    .unwrap_err();
    assert!(
        matches!(&class_truncated, Classification::HarnessFailed { stage, .. } if stage == "missing-end-marker"),
        "got {class_truncated:?}"
    );

    assert_ne!(class_early, class_unmodeled);
    assert_ne!(class_early, class_bad_entry);
    assert_ne!(class_unmodeled, class_bad_entry);
}
