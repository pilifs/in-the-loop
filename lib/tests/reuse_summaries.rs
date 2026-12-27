//! The reuse stream's R2 tests (`llm-dlc/loops/application-core-reuse.md`): read-only heap helpers. The read
//! footprint of a helper is established from its bytecode, never listed: the frozen quote fixture's `fee` reads its
//! receiver's fee policy only, its `helper-extra-field` defect reads the floor too, and every kind of helper outside
//! the category is refused by name. A helper lifted over its footprint agrees with the helper on a real JVM. Its
//! summary rests on a proof of its own, stored in the proof cache and reused exactly; a helper whose two versions
//! differ, or whose versions read fields of different layouts, has none. On the own checker, with no JBMC.

use std::path::{Path, PathBuf};
use std::process::Command;

use jvmcontract::classfile::MemberRef;
use jvmcontract::classpath::ClassPath;
use jvmcontract::reuse::{self, footprint};
use jvmcontract::spec::plans::{Effects, OutcomeRelation, Summary};
use jvmcontract::Engine;

const NO_JBMC: &str = "/nonexistent/jbmc";

fn tmp(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("reuse-summaries").join(name)
}

/// Compiles the Java `sources` (directories of a source tree, later ones replacing the files of earlier ones) into
/// `target/tmp/reuse-summaries/NAME`, once per run of the tests, so that tests side by side never remove each
/// other's classes. The tests need `javac`.
/// The builds compiled so far in this run.
static COMPILED: std::sync::Mutex<Vec<String>> = std::sync::Mutex::new(Vec::new());

fn compile(name: &str, sources: &[&Path]) -> PathBuf {
    let mut built = COMPILED.lock().unwrap_or_else(|e| e.into_inner());
    let out = tmp(name).join("classes");
    if built.iter().any(|b| b == name) {
        return out;
    }
    let mut files = std::collections::BTreeMap::new();
    for dir in sources {
        for f in java_files(dir) {
            files.insert(f.strip_prefix(dir).unwrap().to_path_buf(), f.clone());
        }
    }
    let _ = std::fs::remove_dir_all(&out);
    let status = Command::new("javac").args(["-g", "-parameters", "-proc:none", "-nowarn", "-d"]).arg(&out).args(files.values()).status().expect("the tests need javac");
    assert!(status.success(), "{name} compiles");
    built.push(name.to_string());
    out
}

/// Writes `files` and compiles them as [`compile`] does, once per run: tests side by side that need one build wait
/// for each other here, rather than rewrite its sources while another compiles them.
fn compile_text(name: &str, files: &[(&str, &str)]) -> PathBuf {
    static WRITING: std::sync::Mutex<()> = std::sync::Mutex::new(());
    let _writing = WRITING.lock().unwrap_or_else(|e| e.into_inner());
    let built = tmp(name).join("classes");
    if COMPILED.lock().unwrap_or_else(|e| e.into_inner()).iter().any(|b| b == name) {
        return built;
    }
    let src = tmp(name).join("src");
    let _ = std::fs::remove_dir_all(&src);
    for (path, text) in files {
        let p = src.join(path);
        std::fs::create_dir_all(p.parent().unwrap()).unwrap();
        std::fs::write(p, text).unwrap();
    }
    compile(name, &[&src])
}

fn java_files(dir: &Path) -> Vec<PathBuf> {
    let mut out = Vec::new();
    let Ok(entries) = std::fs::read_dir(dir) else { return out };
    for e in entries {
        let p = e.unwrap().path();
        if p.is_dir() {
            out.extend(java_files(&p));
        } else if p.extension().is_some_and(|x| x == "java") {
            out.push(p);
        }
    }
    out
}

fn quote(build: &str) -> PathBuf {
    let family = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/application-core/quote");
    let after = family.join("after");
    match build {
        "before" => compile("quote-before", &[&family.join("before")]),
        "after" => compile("quote-after", &[&after]),
        defect => compile(&format!("quote-{defect}"), &[&after, &family.join("defects").join(defect)]),
    }
}

fn class_path(dir: &Path) -> ClassPath {
    let mut cp = ClassPath::new();
    cp.add(dir).unwrap();
    cp.with_default_jdk()
}

fn fee() -> MemberRef {
    MemberRef::new("quotes/QuoteService", "fee", "(I)J")
}

fn read_names(fp: &footprint::Footprint) -> Vec<&str> {
    fp.fields.iter().map(|f| f.name.as_str()).collect()
}

#[test]
fn the_quote_helpers_footprint_is_its_fee_policy_and_the_defects_extra_read_is_found() {
    jvmcontract::tool_tier!();
    for build in ["before", "after"] {
        let fp = footprint::footprint(&class_path(&quote(build)), &fee()).unwrap();
        assert_eq!(read_names(&fp), ["feeCents"], "{build}");
        assert!(fp.calls.is_empty(), "{build}: {:?}", fp.calls);
        assert_eq!(fp.fields[0].declared_by, "quotes/QuoteService");
    }
    let extra = footprint::footprint(&class_path(&quote("helper-extra-field")), &fee()).unwrap();
    assert_eq!(read_names(&extra), ["feeCents", "floorCents"]);
}

const PROBE: &str = r#"package h;
public class Probe {
    long rate; long floor; int count; long[] table = new long[2]; String name = "x"; Probe peer;
    public Probe(long rate, long floor) { this.rate = rate; this.floor = floor; }
    long ok(int n) { long s = 0; for (int i = 0; i < n && i < 4; i++) { s += rate * i; } return Math.max(s, floor) + Scale.of(n) + count / 3; }
    long writes(int n) { count = n; return rate; }
    long allocates(int n) { return new long[n].length; }
    long throwsOwn(int n) { if (n < 0) { throw new IllegalStateException(); } return rate; }
    long staticRead(int n) { return Statics.k + rate; }
    long external(int n) { return System.nanoTime() + rate; }
    long overridden(int n) { return rate; }
    long recursive(int n) { return Scale.down(n) + rate; }
    long escapes(int n) { return Scale.weigh(this, n); }
    long arrayRead(int n) { long s = 0; for (long v : table) { s += v; } return s + table.length; }
    long indexed(int n) { return table[n] + rate; }
    long[] other = new long[1]; double[] weights = new double[1]; String[] names = new String[1]; int[][] grid = new int[1][1];
    long arrayWrite(int n) { table[0] = n; return rate; }
    long arrayPassed(int n) { return Scale.first(table); }
    long arrayCompared(int n) { return table == other ? 1 : 0; }
    long arrayNull(int n) { return table == null ? 0 : table[0]; }
    long arrayJoined(int n) { long[] t = n > 0 ? table : other; return t[0]; }
    long floatArray(int n) { return (long) weights[0]; }
    long refArray(int n) { return names.length; }
    long gridRead(int n) { return grid[0][0]; }
    long divides(int n) { return rate / n; }
    long instanceCall(int n) { return ok(n) + 1; }
    long peerRead(int n) { return peer.rate; }
    synchronized long locked(int n) { return rate; }
    long floating(int n) { return (long) (rate * 1.5); }
    long nameRead(int n) { return name.length(); }
    void nothing(int n) { }
    static long plain(int n) { return n; }
}
"#;

fn probe() -> PathBuf {
    compile_text(
        "probe",
        &[
            ("h/Probe.java", PROBE),
            ("h/Sub.java", "package h; public class Sub extends Probe { public Sub() { super(0, 0); } long overridden(int n) { return 0; } }"),
            ("h/Scale.java", "package h; public class Scale { public static long of(int n) { return n < 0 ? -n : n; } static long down(int n) { return n <= 0 ? 0 : down(n - 1); } static long weigh(Probe p, int n) { return n; } static long first(long[] t) { return t[0]; } }"),
            ("h/Statics.java", "package h; public class Statics { static int k = 3; }"),
        ],
    )
}

/// Every kind of helper the category leaves out is refused, by what it does: the brief's exclusions (a write, an
/// allocation, an exception of its own, an external call, a dispatch the class path doesn't fix, recursion, an
/// escaping reference, an array) and the rest of what the footprint's proof rests on.
#[test]
fn each_kind_of_helper_outside_the_category_is_refused_by_name() {
    jvmcontract::tool_tier!();
    let cp = class_path(&probe());
    let ok = footprint::footprint(&cp, &MemberRef::new("h/Probe", "ok", "(I)J")).unwrap();
    assert_eq!(read_names(&ok), ["count", "floor", "rate"]);
    assert_eq!(ok.calls.iter().map(|c| format!("{}.{}", c.owner, c.name)).collect::<Vec<_>>(), ["java/lang/Math.max", "h/Scale.of"]);
    // A field's primitive array, kept in a local by a for-each loop and read by its length and its elements.
    let arrays = footprint::footprint(&cp, &MemberRef::new("h/Probe", "arrayRead", "(I)J")).unwrap();
    assert_eq!(read_names(&arrays), ["table"]);
    assert!(arrays.fields[0].is_array());
    for (method, descriptor, says) in [
        ("writes", "(I)J", "writes a field: not read-only"),
        ("allocates", "(I)J", "allocates"),
        ("throwsOwn", "(I)J", "creates an exception of its own: not total"),
        ("staticRead", "(I)J", "reads a static field"),
        ("external", "(I)J", "calls java.lang.System#nanoTime()J, outside the application and the JDK's arithmetic"),
        ("overridden", "(I)J", "h.Sub overrides it"),
        ("recursive", "(I)J", "is recursive, through h.Scale#down(I)J"),
        ("escapes", "(I)J", "calls h.Scale#weigh(Lh/Probe;I)J, which takes a h.Probe"),
        ("arrayWrite", "(I)J", "writes an array: not read-only"),
        ("arrayPassed", "(I)J", "calls h.Scale#first([J)J, which takes a long[]"),
        ("arrayCompared", "(I)J", "tests or casts a reference"),
        ("arrayNull", "(I)J", "tests or casts a reference"),
        ("arrayJoined", "(I)J", "meets two different references, or a reference and a value, where its paths join"),
        ("floatArray", "(I)J", "reads the floating-point array field h.Probe.weights"),
        ("refArray", "(I)J", "reads the array field h.Probe.names, whose elements are references"),
        ("gridRead", "(I)J", "reads the array field h.Probe.grid, whose elements are references"),
        ("divides", "(I)J", "divides by a value that may be zero"),
        ("instanceCall", "(I)J", "calls h.Probe#ok(I)J on an object"),
        ("peerRead", "(I)J", "reads the reference field h.Probe.peer"),
        ("locked", "(I)J", "synchronizes"),
        ("floating", "(I)J", "floating point"),
        ("nameRead", "(I)J", "reads the reference field h.Probe.name"),
        ("nothing", "(I)V", "returns nothing"),
        ("plain", "(I)J", "it is static"),
    ] {
        let refused = footprint::footprint(&cp, &MemberRef::new("h/Probe", method, descriptor)).expect_err(method);
        assert!(refused.what.contains(says), "{method}: {}", refused.what);
        assert!(refused.what.starts_with(&format!("h.Probe#{method}{descriptor} has no read-only summary")), "{method}: {}", refused.what);
    }
}

/// The lifted helper is the helper as a function of its arguments and its read fields' values: on a real JVM, over a
/// grid, it gives what the helper gives on a receiver holding those values, lifted over its own fields and over more.
/// This is tested, not proved: the proof is the footprint's, in `reuse::footprint`'s documentation.
#[test]
fn a_lifted_helper_agrees_with_the_helper_on_the_jvm() {
    jvmcontract::tool_tier!();
    let classes = probe();
    let cp = class_path(&classes);
    let ok = footprint::footprint(&cp, &MemberRef::new("h/Probe", "ok", "(I)J")).unwrap();
    let mut wider = ok.fields.clone();
    // Lifted over a field it doesn't read too, as it is when the other version reads one more.
    let fee = footprint::footprint(&class_path(&quote("helper-extra-field")), &fee()).unwrap();
    let floor = fee.fields.iter().find(|f| f.name == "floorCents").unwrap().clone();
    assert!(footprint::lift(&cp, &ok, &[]).unwrap_err().what.contains("which its lifting leaves out"));
    wider.insert(0, footprint::FieldRead { name: "aaa".into(), descriptor: "J".into(), declared_by: "h/Probe".into() });
    let lifted = footprint::lift(&cp, &ok, &wider).unwrap();
    assert_eq!(lifted.method.owner, "h/Probe$Footprint$ok");
    assert_eq!(lifted.method.descriptor, "(IJIJJ)J", "its argument, then aaa, count, floor and rate");
    let run = tmp("lifted-run");
    let _ = std::fs::remove_dir_all(&run);
    std::fs::create_dir_all(run.join("h")).unwrap();
    std::fs::write(run.join("h/Probe$Footprint$ok.class"), &lifted.bytes).unwrap();
    let driver = r#"package h;
public class Driver {
    public static void main(String[] args) throws Exception {
        java.lang.reflect.Method lifted = Class.forName("h.Probe$Footprint$ok").getMethod("ok", int.class, long.class, int.class, long.class, long.class);
        long[] rates = {-3, 0, 2, 1L << 40, Long.MAX_VALUE};
        long[] floors = {Long.MIN_VALUE, -1, 0, 7};
        int[] counts = {-7, 0, 5, Integer.MAX_VALUE};
        int[] ns = {Integer.MIN_VALUE, -1, 0, 1, 3, 5, 9};
        int cases = 0;
        for (long rate : rates) for (long floor : floors) for (int count : counts) for (int n : ns) {
            Probe p = new Probe(rate, floor);
            p.count = count;
            long want = p.ok(n);
            long got = (Long) lifted.invoke(null, n, 12345L, count, floor, rate);
            if (want != got) { System.out.println("differs at rate=" + rate + " floor=" + floor + " count=" + count + " n=" + n + ": " + want + " != " + got); System.exit(1); }
            cases++;
        }
        System.out.println("agrees on " + cases);
    }
}
"#;
    let src = tmp("lifted-driver");
    let _ = std::fs::remove_dir_all(&src);
    std::fs::create_dir_all(src.join("h")).unwrap();
    std::fs::write(src.join("h/Driver.java"), driver).unwrap();
    let cp_arg = format!("{}:{}", classes.display(), run.display());
    let status = Command::new("javac").args(["-proc:none", "-nowarn", "-cp", &cp_arg, "-d"]).arg(&run).arg(src.join("h/Driver.java")).status().expect("javac");
    assert!(status.success());
    let out = Command::new("java").args(["-cp", &cp_arg, "h.Driver"]).output().expect("the test needs java");
    let printed = String::from_utf8_lossy(&out.stdout);
    assert!(out.status.success() && printed.contains("agrees on 560"), "{printed}{}", String::from_utf8_lossy(&out.stderr));
    // The quote's helper lifted over the union of both versions' reads takes the floor as an argument it ignores.
    let after_fee = footprint::footprint(&class_path(&quote("after")), &MemberRef::new("quotes/QuoteService", "fee", "(I)J")).unwrap();
    let union = [after_fee.fields[0].clone(), floor];
    assert_eq!(footprint::lift(&class_path(&quote("after")), &after_fee, &union).unwrap().method.descriptor, "(IJJ)J");
}

fn options(before: &Path, after: &Path, cache: &Path, run: &str) -> jvmcontract::equivalence::Options {
    let mut o = jvmcontract::equivalence::Options::new(before, after, "quotes.QuoteService#quote");
    o.engine = Engine::Native;
    o.jbmc = NO_JBMC.into();
    o.cache = Some(cache.to_path_buf());
    o.timeout_seconds = 300;
    o.work = Some(tmp(run));
    o
}

fn entries(dir: &Path) -> usize {
    let Ok(groups) = std::fs::read_dir(dir.join("claims")) else { return 0 };
    groups.map(|g| std::fs::read_dir(g.unwrap().path()).unwrap().count()).sum()
}

fn fresh(name: &str) -> PathBuf {
    let dir = tmp(name);
    let _ = std::fs::remove_dir_all(&dir);
    dir
}

/// The quote's `fee`, rewritten from a conditional expression to an early return, has a summary: its two versions,
/// lifted over the fee policy, are proved to give the same result on every value of it and of the line count, and
/// the proof is in the cache under the key the summary names. Asked again, the proof is the stored one, under the
/// same key. The defect whose helper also reads the floor has none: lifted over both fields, its versions differ.
#[test]
fn a_helpers_summary_rests_on_its_own_proof_and_a_helper_reading_an_extra_field_has_none() {
    jvmcontract::tool_tier!();
    let cache = fresh("summary-cache");
    let o = options(&quote("before"), &quote("after"), &cache, "summary-cold");
    let summary = reuse::summarize(&o, &fee(), &tmp("summary-cold")).unwrap();
    assert_eq!(summary.helper, "quotes.QuoteService#fee(I)J");
    assert_eq!(summary.reads, ["this.feeCents", "arg0"]);
    assert!(summary.facts.is_empty() && summary.depends_on.is_empty(), "{summary:?}");
    assert_eq!((summary.relation.clone(), summary.effects.clone()), (OutcomeRelation::Equal {}, Effects::ReadOnly {}));
    assert!(summary.domain.contains("every value of the fields it reads (this.feeCents) and of its arguments"), "{}", summary.domain);
    let hex = summary.proof.strip_prefix("sha256:").expect("a claim key");
    let stored: serde_json::Value = serde_json::from_slice(&std::fs::read(cache.join("claims").join(&hex[..2]).join(format!("{hex}.json"))).unwrap()).unwrap();
    assert_eq!(stored["outcome"]["verdict"], "verified", "{stored}");
    // The summary is the shared applicability record, and reads back as written.
    let written = serde_json::to_value(&summary).unwrap();
    assert_eq!(serde_json::from_value::<Summary>(written).unwrap(), summary);

    let stored_before = entries(&cache);
    let again = reuse::summarize(&options(&quote("before"), &quote("after"), &cache, "summary-rerun"), &fee(), &tmp("summary-rerun")).unwrap();
    assert_eq!(again, summary, "the same claim, reused");
    assert_eq!(entries(&cache), stored_before, "nothing new is stored");

    let extra = reuse::summarize(&options(&quote("before"), &quote("helper-extra-field"), &cache, "summary-extra"), &fee(), &tmp("summary-extra")).unwrap_err();
    assert!(extra.what.contains("its two versions differ"), "{}", extra.what);
}

/// A field one version reads that the other's receiver doesn't declare is a change of layout: the two versions'
/// reads can't be related without a representation adapter, which nothing establishes, so there is no summary.
#[test]
fn a_helper_whose_versions_read_fields_of_different_layouts_has_no_summary() {
    jvmcontract::tool_tier!();
    let before = compile_text("layout-before", &[("l/L.java", "package l; public class L { long a; public L(long a) { this.a = a; } long f(int n) { return a + n; } static long g(L x, int n) { return x.f(n); } }")]);
    let after = compile_text("layout-after", &[("l/L.java", "package l; public class L { long b; public L(long b) { this.b = b; } long f(int n) { return b + n; } static long g(L x, int n) { return x.f(n); } }")]);
    let cache = fresh("layout-cache");
    let mut o = options(&before, &after, &cache, "layout");
    o.target = "l.L#g".into();
    let refused = reuse::summarize(&o, &MemberRef::new("l/L", "f", "(I)J"), &tmp("layout")).unwrap_err();
    assert!(refused.what.contains("the version before's receiver has no instance field l.L.b of type long"), "{}", refused.what);
    assert!(refused.what.contains("no representation adapter is established"), "{}", refused.what);
}

// R2 at a caller: a changed helper's summary, proved on its own, reused by a changed caller at each of its calls.

const TARIFF_BEFORE: &str = "package r;
public class Tariff {
    long feeCents;
    long floorCents;
    public Tariff(long feeCents, long floorCents) { this.feeCents = feeCents; this.floorCents = floorCents; }
    long fee(int lines) { return lines <= 2 ? feeCents : feeCents / 2; }
}
";
/// A safe rewrite of the helper.
const TARIFF_AFTER: &str = "package r;
public class Tariff {
    long feeCents;
    long floorCents;
    public Tariff(long feeCents, long floorCents) { this.feeCents = feeCents; this.floorCents = floorCents; }
    long fee(int lines) {
        if (lines > 2) {
            return feeCents / 2;
        }
        return feeCents;
    }
}
";
/// The helper starts reading an extra field.
const TARIFF_EXTRA: &str = "package r;
public class Tariff {
    long feeCents;
    long floorCents;
    public Tariff(long feeCents, long floorCents) { this.feeCents = feeCents; this.floorCents = floorCents; }
    long fee(int lines) {
        if (lines > 2) {
            return feeCents / 2 < floorCents ? floorCents : feeCents / 2;
        }
        return feeCents;
    }
}
";
const BILL_BEFORE: &str = "package r;
public class Bill {
    static long total(Tariff t, int lines, long amount) { return amount + t.fee(lines); }
    static long twice(Tariff t, int lines) { long a = t.fee(lines); t.feeCents = t.feeCents + 1; long b = t.fee(lines); return a + b; }
    static long pair(Tariff a, Tariff b, int lines) { a.feeCents = 7; return b.fee(lines); }
}
";
/// A safe rewrite of every caller.
const BILL_AFTER: &str = "package r;
public class Bill {
    static long total(Tariff t, int lines, long amount) { long f = t.fee(lines); return f + amount; }
    static long twice(Tariff t, int lines) { long a = t.fee(lines); t.feeCents++; return a + t.fee(lines); }
    static long pair(Tariff a, Tariff b, int lines) { a.feeCents = 7; long r = b.fee(lines); return r; }
}
";
/// Defects: `twice` reuses the fee read before its mutation of the fee, and `pair` reads before the write, which
/// differs only when the two tariffs are one.
const BILL_STALE: &str = "package r;
public class Bill {
    static long total(Tariff t, int lines, long amount) { long f = t.fee(lines); return f + amount; }
    static long twice(Tariff t, int lines) { long a = t.fee(lines); t.feeCents++; return a + a; }
    static long pair(Tariff a, Tariff b, int lines) { long r = b.fee(lines); a.feeCents = 7; return r; }
}
";

fn tariff(build: &str) -> PathBuf {
    let (tariff, bill) = match build {
        "before" => (TARIFF_BEFORE, BILL_BEFORE),
        "after" => (TARIFF_AFTER, BILL_AFTER),
        "stale" => (TARIFF_AFTER, BILL_STALE),
        "extra" => (TARIFF_EXTRA, BILL_AFTER),
        _ => unreachable!(),
    };
    compile_text(&format!("tariff-{build}"), &[("r/Tariff.java", tariff), ("r/Bill.java", bill)])
}

fn tariff_fee() -> MemberRef {
    MemberRef::new("r/Tariff", "fee", "(I)J")
}

fn bill(after: &str, target: &str, cache: &Path, run: &str) -> jvmcontract::equivalence::Outcome {
    let mut o = options(&tariff("before"), &tariff(after), cache, run);
    o.target = format!("r.Bill#{target}");
    jvmcontract::equivalence::run(&o).unwrap()
}

fn summaries_used(outcome: &jvmcontract::equivalence::Outcome) -> Vec<(String, String)> {
    let stated = outcome.stated.as_ref().expect("a statement");
    stated.assumptions.iter().filter(|a| a.kind == jvmcontract::statement::AssumptionKind::Summary).map(|a| (a.id.clone().unwrap_or_default(), a.text.clone())).collect()
}

fn reproduced(outcome: &jvmcontract::equivalence::Outcome) -> bool {
    outcome.verdict == jvmcontract::Verdict::Violation && outcome.replay.as_ref().is_some_and(|r| r.reproduced)
}

/// The summary a claim carries, read back from its assumption's text: the whole applicability record.
fn carried(text: &str) -> Summary {
    serde_json::from_str(&text[text.find('{').expect("the summary's JSON")..]).unwrap()
}

/// The tariff's `fee`, rewritten, has a summary proved on its own and stored. A changed caller then reuses it: its
/// claim carries the whole summary, under its proof's key, and its proof applies the summary at each call, in both
/// versions, through an adapter that reads the fee policy from the actual receiver. Two calls on one tariff around a
/// mutation of the policy are two inputs, and so is a call on a tariff another parameter may write. An unchanged
/// rerun of the caller is an exact hit of its own claim.
#[test]
fn a_changed_callers_proof_reuses_the_helpers_summary_at_each_call() {
    jvmcontract::tool_tier!();
    let cache = fresh("caller-cache");
    let summary = reuse::summarize(&options(&tariff("before"), &tariff("after"), &cache, "caller-helper"), &tariff_fee(), &tmp("caller-helper")).unwrap();
    assert_eq!(summary.reads, ["this.feeCents", "arg0"]);
    assert_eq!(entries(&cache), 1, "the helper's own proof");

    let total = bill("after", "total", &cache, "caller-total");
    assert_eq!(total.verdict, jvmcontract::Verdict::Verified, "{}", total.output);
    let used = summaries_used(&total);
    assert_eq!(used.len(), 1, "{used:?}");
    assert_eq!(used[0].0, summary.proof, "the assumption's id is the helper proof's claim key");
    assert_eq!(carried(&used[0].1), summary, "the claim carries the whole summary, its reads included");
    assert!(total.output.contains("Tariff.fee, changed, is applied by its summary at each call in both versions") && total.output.contains("found in the proof cache"), "{}", total.output);
    assert!(total.proof.as_deref().unwrap_or("").contains("Tariff.fee changed, applied by its summary at each call"), "{:?}", total.proof);
    // The same as data (the proof output contract): a summary applied is its own action, never a helper proved equal.
    use jvmcontract::proof_wire::{HelperAction, ProofSource};
    let [decision] = total.helpers.as_slice() else { panic!("one helper was asked about: {:?}", total.helpers) };
    assert_eq!((decision.action, decision.key.as_deref(), decision.source), (HelperAction::SummaryApplied, Some(summary.proof.as_str()), Some(ProofSource::Cache)));
    assert_eq!(decision.summary.as_ref().map(|s| (s.reads.clone(), s.facts.clone())), Some((summary.reads.clone(), summary.facts.clone())));
    assert_eq!((decision.callee.method.as_str(), decision.callee.descriptor.as_str()), ("fee", "(I)J"));
    assert!(total.output.contains(&decision.note()), "{}\n{}", decision.note(), total.output);
    assert_eq!(entries(&cache), 2, "the caller's claim is new, and the helper's proof is the one stored");
    // Each call in both versions goes to its version's adapter, which reads the fee from the receiver it is given.
    let substituted = total.work.join("substituted-classes");
    for class in ["r/Bill.class", "before/r/Bill.class", "r/Tariff$Footprint$fee.class", "r/Tariff$Footprint$fee$Call.class"] {
        assert!(substituted.join(class).exists(), "{class} in {}", substituted.display());
    }

    for target in ["twice", "pair"] {
        let o = bill("after", target, &cache, &format!("caller-{target}"));
        assert_eq!(o.verdict, jvmcontract::Verdict::Verified, "{target}: {}", o.output);
        assert_eq!(summaries_used(&o).iter().map(|(k, _)| k.as_str()).collect::<Vec<_>>(), [summary.proof.as_str()], "{target}");
    }
    let mut o = options(&tariff("before"), &tariff("after"), &cache, "caller-pair-alias");
    o.target = "r.Bill#pair".into();
    o.may_alias = vec![("a".into(), "b".into())];
    let aliased = jvmcontract::equivalence::run(&o).unwrap();
    assert_eq!(aliased.verdict, jvmcontract::Verdict::Verified, "{}", aliased.output);

    let again = bill("after", "total", &cache, "caller-total-again");
    assert_eq!(again.verdict, jvmcontract::Verdict::Verified);
    assert!(matches!(again.reuse, Some(jvmcontract::spec::cache::Reuse::Exact { .. })), "{}", again.output);
}

/// The summary is applied on the receiver's state at each call, so a caller that reuses a fee read before it
/// mutated the policy is refuted, and so is one whose read comes before a write through another parameter, once the
/// two may be one tariff (and only then). Each witness replays.
#[test]
fn a_caller_that_reads_the_receiver_before_its_mutation_or_through_an_alias_is_refuted() {
    jvmcontract::tool_tier!();
    let cache = fresh("stale-cache");
    let twice = bill("stale", "twice", &cache, "stale-twice");
    assert!(reproduced(&twice), "{}", twice.output);
    assert_eq!(summaries_used(&twice).len(), 1, "refuted with the summary applied: {}", twice.output);

    let apart = bill("stale", "pair", &cache, "stale-pair");
    assert_eq!(apart.verdict, jvmcontract::Verdict::Verified, "two tariffs: the write is to the other one: {}", apart.output);
    let mut o = options(&tariff("before"), &tariff("stale"), &cache, "stale-pair-alias");
    o.target = "r.Bill#pair".into();
    o.may_alias = vec![("a".into(), "b".into())];
    let aliased = jvmcontract::equivalence::run(&o).unwrap();
    assert!(reproduced(&aliased), "{}", aliased.output);
    assert_eq!(summaries_used(&aliased).len(), 1, "{}", aliased.output);
}

/// A helper that starts reading an extra field has no summary (lifted over both fields, its versions differ), so
/// its caller keeps its body in both versions and is refuted on the floor it now reads, with a replayed witness.
#[test]
fn a_caller_of_a_helper_reading_an_extra_field_keeps_its_body_and_is_refuted() {
    jvmcontract::tool_tier!();
    let cache = fresh("extra-cache");
    let total = bill("extra", "total", &cache, "extra-total");
    assert!(total.output.contains("Tariff.fee, changed, keeps its body in both versions") && total.output.contains("its two versions differ"), "{}", total.output);
    assert!(summaries_used(&total).is_empty());
    assert!(reproduced(&total), "{}", total.output);
    let [decision] = total.helpers.as_slice() else { panic!("one helper was asked about: {:?}", total.helpers) };
    assert_eq!((decision.action, decision.key.as_deref()), (jvmcontract::proof_wire::HelperAction::KeepsBody, None));
    assert_eq!(decision.reason.as_ref().map(|r| r.code), Some(jvmcontract::proof_wire::ReasonCode::NoSummary));
    assert!(total.output.contains(&decision.note()), "{}", total.output);
}

const CLAMPED_BEFORE: &str = "package p;
public class Tariff {
    long feeCents;
    public Tariff(long feeCents) { this.feeCents = feeCents < 0 ? 0 : feeCents; }
    long fee(int lines) { return lines <= 2 ? feeCents : feeCents / 2; }
}
";
/// Halving by a shift: the same as before on every fee the constructor makes (none is negative), not on a negative
/// odd one.
const CLAMPED_AFTER: &str = "package p;
public class Tariff {
    long feeCents;
    public Tariff(long feeCents) { this.feeCents = feeCents < 0 ? 0 : feeCents; }
    long fee(int lines) { return lines <= 2 ? feeCents : feeCents >> 1; }
}
";
const CLAMPED_BILL: &str = "package p;
public class Bill {
    static long once(Tariff t, int lines) { return t.fee(lines); }
    static long again(Tariff t, int lines) { long a = t.fee(lines); t.feeCents = t.feeCents - 3; return a + t.fee(lines); }
}
";

/// A helper whose versions agree only on what its constructor makes: its precondition (a fee that isn't negative)
/// holds at a first call on a constructor-made tariff and not at a second one after the caller lowered the fee. No
/// summary is offered: a summary is proved on every value of the fields it reads, and a proof over constructor-made
/// receivers would not cover the state the caller reached. So the callers keep the helper's body: a single call on a
/// constructor-made tariff is verified, as the constructor domain makes it, and the second call is refuted, replayed.
#[test]
fn a_summary_over_constructor_made_receivers_is_not_offered_where_a_later_call_breaks_its_precondition() {
    jvmcontract::tool_tier!();
    let before = compile_text("clamped-before", &[("p/Tariff.java", CLAMPED_BEFORE), ("p/Bill.java", CLAMPED_BILL)]);
    let after = compile_text("clamped-after", &[("p/Tariff.java", CLAMPED_AFTER), ("p/Bill.java", CLAMPED_BILL)]);
    let cache = fresh("clamped-cache");
    let run = |target: &str| {
        let mut o = options(&before, &after, &cache, &format!("clamped-{target}"));
        o.target = format!("p.Bill#{target}");
        jvmcontract::equivalence::run(&o).unwrap()
    };
    let once = run("once");
    assert!(once.output.contains("Tariff.fee, changed, keeps its body in both versions") && once.output.contains("its two versions differ"), "{}", once.output);
    assert_eq!(once.verdict, jvmcontract::Verdict::Verified, "{}", once.output);
    assert!(summaries_used(&once).is_empty());
    let again = run("again");
    assert!(summaries_used(&again).is_empty());
    assert!(reproduced(&again), "{}", again.output);
}

/// The classes a caller's proof runs with its summary applied (its callers redirected to the adapters, the lifted
/// helper and the adapters) give, on a real JVM over a grid, what the versions as written give. Tested, not proved.
/// The adapters read fields of the other package's receiver classes, so every class runs opened, as a JVM replay of
/// a harness runs them ([`jvmcontract::relocate::opened`]).
#[test]
fn a_callers_classes_with_the_summary_applied_agree_with_the_versions_as_written_on_the_jvm() {
    jvmcontract::tool_tier!();
    let cache = fresh("jvm-cache");
    let total = bill("after", "twice", &cache, "jvm-twice");
    assert_eq!(total.verdict, jvmcontract::Verdict::Verified, "{}", total.output);
    let run = tmp("jvm-run");
    let _ = std::fs::remove_dir_all(&run);
    let open = |from: &Path, to: &Path| {
        for f in java_class_files(from) {
            let target = to.join(f.strip_prefix(from).unwrap());
            std::fs::create_dir_all(target.parent().unwrap()).unwrap();
            std::fs::write(&target, jvmcontract::relocate::opened(&std::fs::read(&f).unwrap()).unwrap()).unwrap();
        }
    };
    let applied = run.join("applied");
    let written = run.join("written");
    for (dir, with) in [(&applied, true), (&written, false)] {
        open(&tariff("after"), dir);
        open(&total.work.join("before-classes"), dir);
        if with {
            open(&total.work.join("substituted-classes"), dir);
        }
    }
    let driver = r#"package drv;
public class Driver {
    public static void main(String[] args) throws Exception {
        long[] fees = {Long.MIN_VALUE, -7, -1, 0, 1, 2, 9, Long.MAX_VALUE};
        int[] lines = {Integer.MIN_VALUE, -1, 0, 2, 3, 7};
        StringBuilder out = new StringBuilder();
        for (String version : new String[] {"before.r", "r"}) {
            Class<?> tariff = Class.forName(version + ".Tariff");
            Class<?> bill = Class.forName(version + ".Bill");
            java.lang.reflect.Constructor<?> make = tariff.getDeclaredConstructor(long.class, long.class);
            java.lang.reflect.Method total = bill.getDeclaredMethod("total", tariff, int.class, long.class);
            java.lang.reflect.Method twice = bill.getDeclaredMethod("twice", tariff, int.class);
            java.lang.reflect.Method pair = bill.getDeclaredMethod("pair", tariff, tariff, int.class);
            for (java.lang.reflect.Method m : new java.lang.reflect.Method[] {total, twice, pair}) m.setAccessible(true);
            for (long fee : fees) for (int n : lines) {
                Object t = make.newInstance(fee, 3L);
                out.append(total.invoke(null, t, n, 5L)).append(' ').append(twice.invoke(null, t, n)).append(' ');
                out.append(pair.invoke(null, make.newInstance(1L, 1L), t, n)).append(' ').append(pair.invoke(null, t, t, n)).append('\n');
                try { total.invoke(null, null, n, 5L); } catch (java.lang.reflect.InvocationTargetException e) { out.append(e.getCause().getClass().getName()).append('\n'); }
            }
        }
        System.out.print(out);
    }
}
"#;
    let src = run.join("src/drv");
    std::fs::create_dir_all(&src).unwrap();
    std::fs::write(src.join("Driver.java"), driver).unwrap();
    let classes = run.join("driver");
    assert!(Command::new("javac").args(["-proc:none", "-nowarn", "-d"]).arg(&classes).arg(src.join("Driver.java")).status().expect("javac").success());
    let output = |dir: &Path| {
        let out = Command::new("java").args(["-Xverify:all", "-cp"]).arg(format!("{}:{}", classes.display(), dir.display())).arg("drv.Driver").output().expect("the test needs java");
        assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
        String::from_utf8(out.stdout).unwrap()
    };
    let (with, without) = (output(&applied), output(&written));
    assert_eq!(with.lines().count(), 2 * 8 * 6 * 2, "{with}");
    assert!(with.contains("java.lang.NullPointerException"), "a call on null still throws: {with}");
    assert_eq!(with, without);
}

fn java_class_files(dir: &Path) -> Vec<PathBuf> {
    let mut out = Vec::new();
    let Ok(entries) = std::fs::read_dir(dir) else { return out };
    for e in entries {
        let p = e.unwrap().path();
        if p.is_dir() {
            out.extend(java_class_files(&p));
        } else if p.extension().is_some_and(|x| x == "class") {
            out.push(p);
        }
    }
    out
}

/// A helper reading an array its receiver's field holds, lifted over it, is the helper as a function of its argument,
/// the field's value and the array's elements: on a real JVM, over arrays of several lengths, it gives what the helper
/// gives, the `ArrayIndexOutOfBoundsException` of a read out of bounds included. Tested, not proved.
#[test]
fn an_array_helper_lifted_agrees_with_the_helper_on_the_jvm_out_of_bounds_included() {
    jvmcontract::tool_tier!();
    let classes = probe();
    let cp = class_path(&classes);
    let indexed = footprint::footprint(&cp, &MemberRef::new("h/Probe", "indexed", "(I)J")).unwrap();
    assert_eq!(read_names(&indexed), ["rate", "table"]);
    let lifted = footprint::lift(&cp, &indexed, &indexed.fields).unwrap();
    assert_eq!(lifted.method.descriptor, "(IJ[J)J", "its argument, then rate and the table");
    let run = tmp("lifted-array-run");
    let _ = std::fs::remove_dir_all(&run);
    std::fs::create_dir_all(run.join("h")).unwrap();
    std::fs::write(run.join("h/Probe$Footprint$indexed.class"), &lifted.bytes).unwrap();
    let driver = r#"package h;
public class ArrayDriver {
    static String outcome(java.util.concurrent.Callable<Object> c) {
        try { return String.valueOf(c.call()); } catch (Exception e) { Throwable t = e instanceof java.lang.reflect.InvocationTargetException ? e.getCause() : e; return t.getClass().getName(); }
    }
    public static void main(String[] args) throws Exception {
        java.lang.reflect.Method lifted = Class.forName("h.Probe$Footprint$indexed").getMethod("indexed", int.class, long.class, long[].class);
        long[][] tables = {{}, {7}, {-1, Long.MAX_VALUE}, {3, 0, -9}};
        long[] rates = {-2, 0, 5};
        int[] ns = {Integer.MIN_VALUE, -1, 0, 1, 2, 3};
        int cases = 0, thrown = 0;
        for (long[] table : tables) for (long rate : rates) for (int n : ns) {
            Probe p = new Probe(rate, 0);
            p.table = table;
            String want = outcome(() -> p.indexed(n));
            String got = outcome(() -> lifted.invoke(null, n, rate, table));
            if (!want.equals(got)) { System.out.println("differs at n=" + n + ": " + want + " != " + got); System.exit(1); }
            if (want.contains("OutOfBounds")) thrown++;
            cases++;
        }
        System.out.println("agrees on " + cases + ", " + thrown + " out of bounds");
    }
}
"#;
    let src = tmp("lifted-array-driver");
    let _ = std::fs::remove_dir_all(&src);
    std::fs::create_dir_all(src.join("h")).unwrap();
    std::fs::write(src.join("h/ArrayDriver.java"), driver).unwrap();
    let cp_arg = format!("{}:{}", classes.display(), run.display());
    let status = Command::new("javac").args(["-proc:none", "-nowarn", "-cp", &cp_arg, "-d"]).arg(&run).arg(src.join("h/ArrayDriver.java")).status().expect("javac");
    assert!(status.success());
    let out = Command::new("java").args(["-Xverify:all", "-cp", &cp_arg, "h.ArrayDriver"]).output().expect("the test needs java");
    let printed = String::from_utf8_lossy(&out.stdout);
    assert!(out.status.success() && printed.contains("agrees on 72, 54 out of bounds"), "{printed}{}", String::from_utf8_lossy(&out.stderr));
}

const RATES_BEFORE: &str = "package a;
public class Rates {
    long base;
    int[] tiers;
    public Rates(long base, int[] tiers) { this.base = base; this.tiers = tiers; }
    long fee(int lines) {
        long s = base;
        for (int i = 0; i < tiers.length; i++) {
            if (lines > i) { s += tiers[i]; }
        }
        return s;
    }
}
";
/// A safe rewrite: a for-each loop, which keeps the array in a local.
const RATES_AFTER: &str = "package a;
public class Rates {
    long base;
    int[] tiers;
    public Rates(long base, int[] tiers) { this.base = base; this.tiers = tiers; }
    long fee(int lines) {
        long s = base;
        int i = 0;
        for (int t : tiers) {
            if (i < lines) { s += t; }
            i++;
        }
        return s;
    }
}
";
/// A defect: one tier more is charged.
const RATES_EXTRA: &str = "package a;
public class Rates {
    long base;
    int[] tiers;
    public Rates(long base, int[] tiers) { this.base = base; this.tiers = tiers; }
    long fee(int lines) {
        long s = base;
        for (int i = 0; i < tiers.length; i++) {
            if (lines >= i) { s += tiers[i]; }
        }
        return s;
    }
}
";
/// A defect only past the proofs' array bound (8): no tier after the eighth is charged. Its two versions agree on
/// every array of at most 8 elements, which is the summary's whole domain.
const RATES_CAPPED: &str = "package a;
public class Rates {
    long base;
    int[] tiers;
    public Rates(long base, int[] tiers) { this.base = base; this.tiers = tiers; }
    long fee(int lines) {
        long s = base;
        for (int i = 0; i < tiers.length && i < 8; i++) {
            if (lines > i) { s += tiers[i]; }
        }
        return s;
    }
}
";
const RATES_BILL: &str = "package a;
public class Bill {
    static long total(int[] t, long base, int lines) { return new Rates(base, t).fee(lines) + 1; }
    static long twice(int[] t, long base, int lines) { Rates r = new Rates(base, t); long x = r.fee(lines); if (r.tiers.length > 0) { r.tiers[0]++; } return x + r.fee(lines); }
    static long shared(int[] t, long base, int lines) { Rates r = new Rates(base, t); long x = r.fee(lines); if (t.length > 0) { t[0] = t[0] + 5; } return x + r.fee(lines); }
    static long wide(long base, int lines) { int[] t = new int[10]; for (int i = 0; i < 10; i++) { t[i] = i + 1; } return new Rates(base, t).fee(lines); }
    static long none(long base, int lines) { return new Rates(base, null).fee(lines); }
}
";
/// Defects of the callers: the fee read before a tier changed, through the receiver's field or through the caller's
/// own reference to the same array, is reused.
const RATES_BILL_STALE: &str = "package a;
public class Bill {
    static long total(int[] t, long base, int lines) { return new Rates(base, t).fee(lines) + 1; }
    static long twice(int[] t, long base, int lines) { Rates r = new Rates(base, t); long x = r.fee(lines); if (r.tiers.length > 0) { r.tiers[0]++; } return x + x; }
    static long shared(int[] t, long base, int lines) { Rates r = new Rates(base, t); long x = r.fee(lines); if (t.length > 0) { t[0] = t[0] + 5; } return x + x; }
    static long wide(long base, int lines) { int[] t = new int[10]; for (int i = 0; i < 10; i++) { t[i] = i + 1; } return new Rates(base, t).fee(lines); }
    static long none(long base, int lines) { return new Rates(base, null).fee(lines); }
}
";

fn rates(build: &str) -> PathBuf {
    let (rates, bill) = match build {
        "before" => (RATES_BEFORE, RATES_BILL),
        "after" => (RATES_AFTER, RATES_BILL),
        "stale" => (RATES_AFTER, RATES_BILL_STALE),
        "extra" => (RATES_EXTRA, RATES_BILL),
        "capped" => (RATES_CAPPED, RATES_BILL),
        _ => unreachable!(),
    };
    compile_text(&format!("rates-{build}"), &[("a/Rates.java", rates), ("a/Bill.java", bill)])
}

fn rates_fee() -> MemberRef {
    MemberRef::new("a/Rates", "fee", "(I)J")
}

fn rated(after: &str, target: &str, cache: &Path, run: &str) -> jvmcontract::equivalence::Outcome {
    let mut o = options(&rates("before"), &rates(after), cache, run);
    o.target = format!("a.Bill#{target}");
    jvmcontract::equivalence::run(&o).unwrap()
}

/// R2's bounded reads of primitive arrays. The tiers' `fee`, rewritten as a for-each loop, has a summary over its
/// base, its tiers' array and its argument, proved for every array of at most 8 elements, and it says so in its
/// facts. Changed callers reuse it: a call made after a tier changed, through the receiver's field or through the
/// caller's own reference to the same array (an alias of the field), is a new input, read at that call. A call on an
/// array longer than the bound, or on none, is outside the summary's domain, and keeps the helper's body there.
#[test]
fn a_helpers_summary_over_an_array_field_is_reused_at_each_call_and_its_bound_is_a_fact() {
    jvmcontract::tool_tier!();
    let cache = fresh("rates-cache");
    let o = options(&rates("before"), &rates("after"), &cache, "rates-helper");
    let before = footprint::footprint(&class_path(&rates("before")), &rates_fee()).unwrap();
    let after = footprint::footprint(&class_path(&rates("after")), &rates_fee()).unwrap();
    assert_eq!((read_names(&before), read_names(&after)), (vec!["base", "tiers"], vec!["base", "tiers"]));
    let summary = reuse::summarize(&o, &rates_fee(), &tmp("rates-helper")).unwrap();
    assert_eq!(summary.reads, ["this.base", "this.tiers", "arg0"]);
    assert_eq!(summary.facts, ["this.tiers != null", "this.tiers.length <= 8"]);
    assert!(summary.domain.contains("for every array of at most 8 elements") && summary.domain.contains("keeps the helper's body"), "{}", summary.domain);

    for target in ["total", "twice", "shared", "wide", "none"] {
        let o = rated("after", target, &cache, &format!("rates-{target}"));
        assert_eq!(o.verdict, jvmcontract::Verdict::Verified, "{target}: {}", o.output);
        let used = summaries_used(&o);
        assert_eq!(used.iter().map(|(k, _)| k.as_str()).collect::<Vec<_>>(), [summary.proof.as_str()], "{target}: {}", o.output);
        assert_eq!(carried(&used[0].1), summary, "{target}: the claim carries the whole summary, its facts included");
    }
    for target in ["twice", "shared"] {
        let o = rated("stale", target, &cache, &format!("rates-stale-{target}"));
        assert!(reproduced(&o), "{target}: {}", o.output);
        assert_eq!(summaries_used(&o).len(), 1, "{target}: refuted with the summary applied: {}", o.output);
    }
}

/// A helper that charges one tier more has no summary (lifted over the array, its versions differ), so its caller
/// keeps its body and is refuted. A helper whose versions differ only on arrays longer than the bound has one, since
/// its proof covers arrays of at most 8 elements: a caller on such arrays is verified with it, and one on an array of
/// 10 is refuted, replayed, because the summary's adapter keeps the helper's body at a call outside its domain. Applied
/// there, the summary would have hidden the defect.
#[test]
fn an_array_summary_is_not_applied_past_its_bound_and_an_extra_read_has_none() {
    jvmcontract::tool_tier!();
    let cache = fresh("rates-defects-cache");
    let extra = rated("extra", "total", &cache, "rates-extra-total");
    assert!(extra.output.contains("Rates.fee, changed, keeps its body in both versions") && extra.output.contains("its two versions differ"), "{}", extra.output);
    assert!(summaries_used(&extra).is_empty());
    assert!(reproduced(&extra), "{}", extra.output);

    let summary = reuse::summarize(&options(&rates("before"), &rates("capped"), &cache, "rates-capped-helper"), &rates_fee(), &tmp("rates-capped-helper")).unwrap();
    assert_eq!(summary.facts, ["this.tiers != null", "this.tiers.length <= 8"]);
    for target in ["total", "none"] {
        let o = rated("capped", target, &cache, &format!("rates-capped-{target}"));
        assert_eq!(o.verdict, jvmcontract::Verdict::Verified, "{target}: {}", o.output);
        assert_eq!(summaries_used(&o).len(), 1, "{target}");
    }
    let wide = rated("capped", "wide", &cache, "rates-capped-wide");
    assert!(reproduced(&wide), "the tenth tier: {}", wide.output);
    assert_eq!(summaries_used(&wide).len(), 1, "the summary is in the claim, and its adapter kept the body at the call: {}", wide.output);
}

/// The classes a caller's proof runs with an array summary applied (the adapters' bound and null checks, and their
/// calls of the body outside the domain, included) give, on a real JVM, what the versions as written give: on the
/// capped helper, over arrays up to 10 elements and none. Tested, not proved.
#[test]
fn an_array_summarys_adapters_agree_with_the_versions_as_written_on_the_jvm() {
    jvmcontract::tool_tier!();
    let cache = fresh("rates-jvm-cache");
    let wide = rated("capped", "wide", &cache, "rates-jvm-wide");
    assert_eq!(summaries_used(&wide).len(), 1, "{}", wide.output);
    let run = tmp("rates-jvm-run");
    let _ = std::fs::remove_dir_all(&run);
    let open = |from: &Path, to: &Path| {
        for f in java_class_files(from) {
            let target = to.join(f.strip_prefix(from).unwrap());
            std::fs::create_dir_all(target.parent().unwrap()).unwrap();
            std::fs::write(&target, jvmcontract::relocate::opened(&std::fs::read(&f).unwrap()).unwrap()).unwrap();
        }
    };
    let applied = run.join("applied");
    let written = run.join("written");
    for (dir, with) in [(&applied, true), (&written, false)] {
        open(&rates("capped"), dir);
        open(&wide.work.join("before-classes"), dir);
        if with {
            open(&wide.work.join("substituted-classes"), dir);
        }
    }
    assert!(applied.join("a/Rates$Footprint$fee$Call.class").exists());
    let driver = r#"package drv;
public class Driver {
    static String outcome(java.lang.reflect.Method m, Object... args) {
        try { return String.valueOf(m.invoke(null, args)); } catch (Exception e) { return e.getCause().getClass().getName(); }
    }
    public static void main(String[] args) throws Exception {
        int[][] arrays = {null, {}, {4}, {1, -2, 3}, {1, 2, 3, 4, 5, 6, 7, 8}, {1, 2, 3, 4, 5, 6, 7, 8, 9}, {1, 2, 3, 4, 5, 6, 7, 8, 9, 10}};
        int[] lines = {-1, 0, 2, 8, 9, 12};
        StringBuilder out = new StringBuilder();
        for (String version : new String[] {"before.a", "a"}) {
            Class<?> bill = Class.forName(version + ".Bill");
            java.lang.reflect.Method total = bill.getDeclaredMethod("total", int[].class, long.class, int.class);
            java.lang.reflect.Method twice = bill.getDeclaredMethod("twice", int[].class, long.class, int.class);
            java.lang.reflect.Method wide = bill.getDeclaredMethod("wide", long.class, int.class);
            java.lang.reflect.Method none = bill.getDeclaredMethod("none", long.class, int.class);
            for (java.lang.reflect.Method m : new java.lang.reflect.Method[] {total, twice, wide, none}) m.setAccessible(true);
            for (int[] a : arrays) for (int n : lines) {
                out.append(outcome(total, a == null ? null : a.clone(), 5L, n)).append(' ').append(outcome(twice, a == null ? null : a.clone(), 5L, n)).append(' ');
                out.append(outcome(wide, 5L, n)).append(' ').append(outcome(none, 5L, n)).append('\n');
            }
        }
        System.out.print(out);
    }
}
"#;
    let src = run.join("src/drv");
    std::fs::create_dir_all(&src).unwrap();
    std::fs::write(src.join("Driver.java"), driver).unwrap();
    let classes = run.join("driver");
    assert!(Command::new("javac").args(["-proc:none", "-nowarn", "-d"]).arg(&classes).arg(src.join("Driver.java")).status().expect("javac").success());
    let output = |dir: &Path| {
        let out = Command::new("java").args(["-Xverify:all", "-cp"]).arg(format!("{}:{}", classes.display(), dir.display())).arg("drv.Driver").output().expect("the test needs java");
        assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
        String::from_utf8(out.stdout).unwrap()
    };
    let (with, without) = (output(&applied), output(&written));
    assert_eq!(with.lines().count(), 2 * 7 * 6, "{with}");
    assert!(with.contains("java.lang.NullPointerException"), "a null array still throws: {with}");
    assert_eq!(with, without);
    // The previous version's tenth tier is charged, the capped one's is not: the two versions differ on `wide`.
    let halves: Vec<&str> = with.lines().collect();
    assert_ne!(halves[..42], halves[42..], "the versions differ past the bound");
}

// Q142: distinguish newly emitted caller bytecode rewrites, a new caller check reusing a cached helper summary proof,
// and an exact cached caller verdict returning early before `shared::substitute`.

#[derive(Debug, Clone, PartialEq, Eq)]
struct VersionCallerSites {
    sites: [(usize, u32); 2],
    write: (usize, u32),
    adapter: MemberRef,
    selected_sha256: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
struct CallerRewriteReceipt {
    harness_sha256: String,
    lifted_sha256: String,
    before: VersionCallerSites,
    after: VersionCallerSites,
}

fn fresh_unused(name: &str) -> PathBuf {
    let dir = fresh(name);
    assert!(!dir.exists(), "{} must not exist before invocation", dir.display());
    dir
}

/// Runs `a.Bill#<target>` on `rates("before")` vs `rates(after)` in an initially non-existent, distinct `work`
/// directory and returns `(prepared_claim_key, outcome)` after checking `outcome.work == work`.
fn rated_in(
    after: &str,
    target: &str,
    cache: &Path,
    work: &Path,
) -> (jvmcontract::spec::cache::ClaimKey, jvmcontract::equivalence::Outcome) {
    assert!(!work.exists(), "work directory {} must be empty and distinct before run", work.display());
    let mut o = options(&rates("before"), &rates(after), cache, "unused");
    o.target = format!("a.Bill#{target}");
    o.shared_callees = true;
    o.work = Some(work.to_path_buf());
    let mark = jvmcontract::proof_cache::key_mark();
    let outcome = jvmcontract::equivalence::run(&o).unwrap();
    assert_eq!(outcome.work, work, "outcome must report the invocation's own work directory");
    let key = jvmcontract::proof_cache::key_since(&o.target, mark).expect("cacheable native claim key");
    (key, outcome)
}

fn lookup_stored(
    cache: &Path,
    key: &jvmcontract::spec::cache::ClaimKey,
) -> (jvmcontract::spec::cache::ResultRecord, Option<jvmcontract::proof_cache::Stored>) {
    let (record, detail) = jvmcontract::spec::cache::lookup_detail(cache, key)
        .unwrap()
        .unwrap_or_else(|| panic!("expected cached record for {}", key.0));
    let stored = detail.map(|d| serde_json::from_value::<jvmcontract::proof_cache::Stored>(d).unwrap());
    (record, stored)
}

/// Derives the two original `InvokeVirtual <helper>` sites `[(place_0, pc_0), (place_1, pc_1)]`, the single
/// intervening `iastore` write `(write_place, write_pc)`, and every instruction's original PC directly from compiled
/// caller bytes.
fn derive_original_sites(
    bytes: &[u8],
    expected_class: &str,
    method_name: &str,
    method_desc: &str,
    helper: &MemberRef,
) -> Result<([(usize, u32); 2], (usize, u32), Vec<u32>), String> {
    use jvmcontract::classfile::{ArrayKind, ClassFile, Insn};
    let class = ClassFile::parse(bytes).map_err(|e| format!("parse {expected_class}: {e}"))?;
    if class.name != expected_class {
        return Err(format!("expected class {expected_class}, got {}", class.name));
    }
    let insns = class
        .methods
        .iter()
        .find(|m| m.name == method_name && m.descriptor == method_desc)
        .and_then(|m| m.code.as_ref())
        .ok_or_else(|| format!("{expected_class} missing code for {method_name}{method_desc}"))?
        .instructions()
        .map_err(|e| e.to_string())?;
    let mut sites = Vec::new();
    let mut writes = Vec::new();
    for (place, (pc, insn)) in insns.iter().enumerate() {
        if let Some(idx) = insn.invoke_index() {
            let callee = class.pool.member(idx).map_err(|e| e.to_string())?;
            if callee.owner == helper.owner && callee.name == helper.name && callee.descriptor == helper.descriptor {
                if !matches!(insn, Insn::InvokeVirtual(_)) || callee.interface {
                    return Err(format!("unexpected non-virtual original helper call at ({place}, {pc}): {insn:?}"));
                }
                sites.push((place, *pc));
            }
        } else if matches!(insn, Insn::ArrayStore(ArrayKind::Int)) {
            writes.push((place, *pc));
        } else if matches!(insn, Insn::ArrayStore(_) | Insn::PutField(_) | Insn::PutStatic(_)) {
            return Err(format!("unexpected write at ({place}, {pc}): {insn:?}"));
        }
    }
    let [s0, s1] = sites.as_slice() else {
        return Err(format!("expected 2 helper sites in {expected_class}.{method_name}, got {sites:?}"));
    };
    let [w] = writes.as_slice() else {
        return Err(format!("expected 1 intervening iastore in {expected_class}.{method_name}, got {writes:?}"));
    };
    if !(s0.0 < w.0 && w.0 < s1.0 && s0.1 < w.1 && w.1 < s1.1) {
        return Err(format!("write {w:?} not strictly between {s0:?} and {s1:?}"));
    }
    let pcs = insns.iter().map(|(pc, _)| *pc).collect();
    Ok(([*s0, *s1], *w, pcs))
}

fn verify_version_caller_sites(
    version: &str,
    cp: &ClassPath,
    substituted_dir: &Path,
    shadowed_dir: &Path,
    unrelocated_bytes: &[u8],
    version_orig_bytes: &[u8],
    caller_class: &str,
    helper_owner: &str,
    method_name: &str,
    method_desc: &str,
    expected_adapter: &MemberRef,
) -> Result<VersionCallerSites, String> {
    use jvmcontract::classfile::{ArrayKind, ClassFile, Insn};
    let (unreloc_sites, unreloc_write, unreloc_pcs) = derive_original_sites(
        unrelocated_bytes,
        "a/Bill",
        method_name,
        method_desc,
        &MemberRef::new("a/Rates", "fee", "(I)J"),
    )?;
    let version_helper = MemberRef::new(helper_owner, "fee", "(I)J");
    let (expected_sites, expected_write, orig_pcs) =
        derive_original_sites(version_orig_bytes, caller_class, method_name, method_desc, &version_helper)?;
    if (expected_sites, expected_write, &orig_pcs) != (unreloc_sites, unreloc_write, &unreloc_pcs) {
        return Err(format!("{version}: relocated caller sites differ from unrelocated original"));
    }

    let binding = cp.bind(caller_class).map_err(|r| format!("{version}: bind {caller_class}: {}", r.reason))?;
    let [shadowed] = binding.shadowed.as_slice() else {
        return Err(format!("{version}: expected 1 shadowed caller provider, got {:?}", binding.shadowed));
    };
    if binding.index != 1
        || Path::new(&binding.selected.provider) != substituted_dir
        || Path::new(&shadowed.provider) != shadowed_dir
        || binding.selected.sha256 == shadowed.sha256
    {
        return Err(format!("{version}: unexpected caller binding {binding:?}"));
    }

    let adapter_binding = cp
        .bind(&expected_adapter.owner)
        .map_err(|r| format!("{version}: bind adapter {}: {}", expected_adapter.owner, r.reason))?;
    if adapter_binding.index != 1
        || Path::new(&adapter_binding.selected.provider) != substituted_dir
        || !adapter_binding.shadowed.is_empty()
    {
        return Err(format!("{version}: adapter not bound from substituted-classes: {adapter_binding:?}"));
    }
    let adapter_bytes = cp.application_bytes(&expected_adapter.owner).map_err(|e| e.to_string())?.ok_or("no adapter")?;
    let adapter_class = ClassFile::parse(&adapter_bytes).map_err(|e| e.to_string())?;
    let has_adapter_method = adapter_class
        .methods
        .iter()
        .any(|m| m.name == expected_adapter.name && m.descriptor == expected_adapter.descriptor && m.is_public() && m.is_static());
    if !has_adapter_method {
        return Err(format!("{version}: adapter missing public static {expected_adapter:?}"));
    }

    let emitted_bytes = cp.application_bytes(caller_class).map_err(|e| e.to_string())?.ok_or("no caller bytes")?;
    let emitted = ClassFile::parse(&emitted_bytes).map_err(|e| e.to_string())?;
    let insns = emitted
        .methods
        .iter()
        .find(|m| m.name == method_name && m.descriptor == method_desc)
        .and_then(|m| m.code.as_ref())
        .ok_or_else(|| format!("{version}: emitted {caller_class} missing {method_name}{method_desc}"))?
        .instructions()
        .map_err(|e| e.to_string())?;
    if insns.len() != orig_pcs.len() {
        return Err(format!("{version}: instruction count changed from {} to {}", orig_pcs.len(), insns.len()));
    }

    let mut observed_sites = Vec::with_capacity(expected_sites.len());
    for (site_ord, &(expected_place, expected_pc)) in expected_sites.iter().enumerate() {
        let Some((actual_pc, insn)) = insns.get(expected_place) else {
            return Err(format!(
                "{version}: site {site_ord} at ({expected_place}, {expected_pc}) missing from {} emitted instructions",
                insns.len()
            ));
        };
        if *actual_pc != expected_pc {
            return Err(format!(
                "{version}: site {site_ord} at place {expected_place} shifted PC from {expected_pc} to {actual_pc} ({insn:?})"
            ));
        }
        let Insn::InvokeStatic(idx) = insn else {
            return Err(format!(
                "{version}: site {site_ord} at ({expected_place}, {actual_pc}) expected invokestatic {expected_adapter:?}, got {insn:?}"
            ));
        };
        let resolved = emitted.pool.member(*idx).map_err(|e| e.to_string())?;
        if resolved != *expected_adapter {
            return Err(format!(
                "{version}: site {site_ord} at ({expected_place}, {actual_pc}) misdirected to {resolved:?}, expected {expected_adapter:?}"
            ));
        }
        observed_sites.push((expected_place, *actual_pc));
    }
    if observed_sites.as_slice() != expected_sites.as_slice() {
        return Err(format!("{version}: observed sites {observed_sites:?} != expected {expected_sites:?}"));
    }

    let mut writes = Vec::new();
    for (place, ((pc, insn), &orig_pc)) in insns.iter().zip(&orig_pcs).enumerate() {
        if *pc != orig_pc {
            return Err(format!("{version}: place {place} shifted PC from {orig_pc} to {pc}"));
        }
        if !expected_sites.iter().any(|&(s_place, _)| s_place == place) {
            if let Some(idx) = insn.invoke_index() {
                let callee = emitted.pool.member(idx).map_err(|e| e.to_string())?;
                if (callee.owner == version_helper.owner && callee.name == "fee") || callee.owner.contains("$Footprint$") {
                    return Err(format!("{version}: unexpected helper/adapter call at ({place}, {pc}): {callee:?}"));
                }
            }
            if matches!(insn, Insn::ArrayStore(ArrayKind::Int)) {
                writes.push((place, *pc));
            }
        }
    }
    let [s0, s1] = observed_sites.as_slice() else {
        return Err(format!("{version}: expected 2 observed sites, got {observed_sites:?}"));
    };
    if writes != [expected_write] {
        return Err(format!("{version}: intervening write {writes:?} != expected [{expected_write:?}]"));
    }
    Ok(VersionCallerSites {
        sites: [*s0, *s1],
        write: expected_write,
        adapter: expected_adapter.clone(),
        selected_sha256: binding.selected.sha256,
    })
}

fn verify_fresh_caller_rewrites(
    outcome: &jvmcontract::equivalence::Outcome,
    expected_work: &Path,
    before_orig_dir: &Path,
    after_dir: &Path,
    expected_method: &str,
    method_desc: &str,
    expected_helper_key: &str,
    expected_helper_source: jvmcontract::proof_wire::ProofSource,
) -> Result<CallerRewriteReceipt, String> {
    use jvmcontract::classfile::ClassFile;
    use jvmcontract::proof_wire::{HelperAction, HelperCallee};

    let expected_target = format!("a.Bill#{expected_method}");
    if outcome.work != expected_work {
        return Err(format!("outcome work {} != expected {}", outcome.work.display(), expected_work.display()));
    }
    if outcome.target != expected_target || outcome.verdict != jvmcontract::Verdict::Verified {
        return Err(format!("unexpected target/verdict: {} {:?}", outcome.target, outcome.verdict));
    }
    if let Some(reuse) = &outcome.reuse {
        return Err(format!("cached caller verdict ({reuse:?}) returned early without fresh rewrite"));
    }
    if !outcome.search.as_ref().is_some_and(|s| s.engine == "native" && s.properties == 1 && !s.runs.is_empty()) {
        return Err(format!("missing fresh native caller search receipt: {:?}", outcome.search));
    }
    let [decision] = outcome.helpers.as_slice() else {
        return Err(format!("expected 1 helper decision, got {:?}", outcome.helpers));
    };
    let want_callee = HelperCallee { class: "a.Rates".into(), method: "fee".into(), descriptor: "(I)J".into() };
    if decision.callee != want_callee
        || decision.action != HelperAction::SummaryApplied
        || decision.key.as_deref() != Some(expected_helper_key)
        || decision.source != Some(expected_helper_source)
        || outcome.shared != ["Rates.fee"]
    {
        return Err(format!("helper decision/shared mismatch: {decision:?} / {:?}", outcome.shared));
    }
    let used = summaries_used(outcome);
    if used.len() != 1 || used[0].0 != expected_helper_key || carried(&used[0].1).proof != expected_helper_key {
        return Err(format!("carried summary assumption mismatch: {used:?}"));
    }

    let (harness_dir, substituted_dir, before_dir) = (
        expected_work.join("harness"),
        expected_work.join("substituted-classes"),
        expected_work.join("before-classes"),
    );
    if outcome.statement.as_deref() != Some(harness_dir.join(format!("{}.java", jvmcontract::harness::CLASS)).as_path()) {
        return Err(format!("statement {:?} does not belong to {}", outcome.statement, expected_work.display()));
    }
    if !substituted_dir.is_dir() {
        return Err(format!("missing substituted-classes in {}", expected_work.display()));
    }

    let mut cp = ClassPath::new();
    for entry in [&harness_dir, &substituted_dir, after_dir, &before_dir] {
        cp.add(entry).map_err(|e| e.to_string())?;
    }
    let cp = cp.with_default_jdk();

    let harness_binding = cp.bind(jvmcontract::harness::CLASS).map_err(|r| r.reason)?;
    if harness_binding.index != 0 || Path::new(&harness_binding.selected.provider) != harness_dir {
        return Err(format!("unexpected harness provider: {harness_binding:?}"));
    }
    let harness_class = ClassFile::parse(&cp.application_bytes(jvmcontract::harness::CLASS).map_err(|e| e.to_string())?.ok_or("no harness")?).map_err(|e| e.to_string())?;
    let mut bill_calls = std::collections::BTreeSet::new();
    for m in &harness_class.methods {
        if let Some(code) = &m.code {
            for (_, insn) in code.instructions().map_err(|e| e.to_string())? {
                if let Some(idx) = insn.invoke_index() {
                    let t = harness_class.pool.member(idx).map_err(|e| e.to_string())?;
                    if t.owner == "a/Bill" || t.owner == "before/a/Bill" {
                        bill_calls.insert(t);
                    }
                }
            }
        }
    }
    let expected_calls = std::collections::BTreeSet::from([
        MemberRef::new("before/a/Bill", expected_method, method_desc),
        MemberRef::new("a/Bill", expected_method, method_desc),
    ]);
    if bill_calls != expected_calls {
        return Err(format!("work harness calls {bill_calls:?}, expected {expected_calls:?}"));
    }

    let after_cp = class_path(after_dir);
    let after_fp = footprint::footprint(&after_cp, &rates_fee()).map_err(|u| u.what)?;
    let expected_lifted = footprint::lift(&after_cp, &after_fp, &after_fp.fields).map_err(|u| u.what)?;
    let lifted_binding = cp.bind(&expected_lifted.method.owner).map_err(|r| r.reason)?;
    let expected_lifted_sha = jvmcontract::digest::sha256_hex(&expected_lifted.bytes);
    if lifted_binding.index != 1 || lifted_binding.selected.sha256 != expected_lifted_sha {
        return Err(format!(
            "lifted helper bytes in substituted-classes ({}) do not belong to {}",
            lifted_binding.selected.sha256,
            after_dir.display()
        ));
    }

    let before = verify_version_caller_sites(
        "before",
        &cp,
        &substituted_dir,
        &before_dir,
        &std::fs::read(before_orig_dir.join("a/Bill.class")).map_err(|e| e.to_string())?,
        &std::fs::read(before_dir.join("before/a/Bill.class")).map_err(|e| e.to_string())?,
        "before/a/Bill",
        "before/a/Rates",
        expected_method,
        method_desc,
        &MemberRef::new("before/a/Rates$Footprint$fee$Call", "before", "(Lbefore/a/Rates;I)J"),
    )?;
    let after_orig = std::fs::read(after_dir.join("a/Bill.class")).map_err(|e| e.to_string())?;
    let after = verify_version_caller_sites(
        "after",
        &cp,
        &substituted_dir,
        after_dir,
        &after_orig,
        &after_orig,
        "a/Bill",
        "a/Rates",
        expected_method,
        method_desc,
        &MemberRef::new("a/Rates$Footprint$fee$Call", "after", "(La/Rates;I)J"),
    )?;

    Ok(CallerRewriteReceipt {
        harness_sha256: harness_binding.selected.sha256,
        lifted_sha256: lifted_binding.selected.sha256,
        before,
        after,
    })
}

fn copy_dir_all(from: &Path, to: &Path) {
    std::fs::create_dir_all(to).unwrap();
    for e in std::fs::read_dir(from).unwrap() {
        let e = e.unwrap();
        let dst = to.join(e.file_name());
        if e.file_type().unwrap().is_dir() {
            copy_dir_all(&e.path(), &dst);
        } else {
            std::fs::copy(e.path(), &dst).unwrap();
        }
    }
}

/// Distinguishes (1) a cold caller check (`a.Bill#twice`) that proves `Rates.fee`'s summary now and emits rewritten
/// caller bytecode in both versions around `r.tiers[0]++`, (2) an identical caller rerun (`a.Bill#twice`) that returns
/// an exact cached verdict before `shared::substitute` while retaining stored `SummaryApplied` (`ProvedNow`) metadata,
/// and (3) a different caller (`a.Bill#shared`) that reuses the cached helper summary (`ProofSource::Cache`) and runs a
/// fresh caller search + rewrite around `t[0] = t[0] + 5`.
///
/// Unexercised routes in `Rates` + `Bill`: `invokespecial` rewriting of `private` instance helpers, pure `static`
/// helper sharing (`HelperAction::Shared` / JBMC's `SharedCallees`), witness replay on a refuted caller cache hit, and
/// out-of-domain adapter fallback execution (covered by `Bill.wide` and `Bill.none` in the array tests above).
#[test]
fn fresh_rewritten_caller_sites_are_distinguished_from_a_cached_caller_hit_and_a_reused_helper_proof() {
    jvmcontract::tool_tier!();
    use jvmcontract::proof_wire::{HelperAction, ProofSource};
    use jvmcontract::spec::cache::{ClaimKey, Reuse};

    let (before_dir, after_dir) = (rates("before"), rates("after"));
    let cache = fresh_unused("q142-call-sites-cache");
    assert_eq!(entries(&cache), 0);

    // 1. Cold caller `Bill.twice`: fresh helper summary proof + fresh caller search + both sites rewritten per version.
    let work_twice_cold = fresh_unused("q142-twice-cold");
    let (twice_key, twice_cold) = rated_in("after", "twice", &cache, &work_twice_cold);
    assert_eq!(entries(&cache), 2);
    let helper_key = ClaimKey(twice_cold.helpers[0].key.clone().expect("helper summary proof key"));
    assert_ne!(twice_key, helper_key);
    let twice_receipt = verify_fresh_caller_rewrites(
        &twice_cold,
        &work_twice_cold,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key.0,
        ProofSource::ProvedNow,
    )
    .expect("fresh Bill#twice caller rewrites must verify");

    let (helper_rec, _) = lookup_stored(&cache, &helper_key);
    assert!(helper_rec.provenance.contains("summary-a.Rates-fee"), "{}", helper_rec.provenance);
    let (twice_rec, twice_stored) = lookup_stored(&cache, &twice_key);
    let twice_stored = twice_stored.expect("stored regression detail");
    assert_eq!(twice_stored.helpers[0].key.as_deref(), Some(helper_key.0.as_str()));
    assert_eq!(twice_stored.helpers[0].source, Some(ProofSource::ProvedNow));

    // 2. Identical caller `Bill.twice` in a fresh empty work dir: exact caller hit before `shared::substitute`.
    let work_twice_hit = fresh_unused("q142-twice-hit");
    let (twice_hit_key, twice_hit) = rated_in("after", "twice", &cache, &work_twice_hit);
    assert_eq!(twice_hit_key, twice_key);
    assert_eq!(entries(&cache), 2);
    assert_eq!(
        twice_hit.reuse,
        Some(Reuse::Exact { key: twice_key.clone(), from: twice_rec.provenance.clone() })
    );
    assert!(twice_hit.search.is_none());
    assert!(
        work_twice_hit.join("harness").join(format!("{}.class", jvmcontract::harness::CLASS)).is_file()
            && work_twice_hit.join("before-classes/before/a/Bill.class").is_file()
            && !work_twice_hit.join("substituted-classes").exists()
    );
    assert_eq!(
        (twice_hit.helpers[0].action, twice_hit.helpers[0].key.as_deref(), twice_hit.helpers[0].source),
        (HelperAction::SummaryApplied, Some(helper_key.0.as_str()), Some(ProofSource::ProvedNow))
    );
    assert!(verify_fresh_caller_rewrites(
        &twice_hit,
        &work_twice_hit,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key.0,
        ProofSource::ProvedNow,
    )
    .unwrap_err()
    .contains("cached caller verdict"));

    // 3. Different caller `Bill.shared` under the same cache: cached helper summary + fresh caller search & rewrites.
    let work_shared_warm = fresh_unused("q142-shared-warm");
    let (shared_key, shared_warm) = rated_in("after", "shared", &cache, &work_shared_warm);
    assert_eq!(entries(&cache), 3);
    assert!(shared_key != twice_key && shared_key != helper_key);
    let shared_receipt = verify_fresh_caller_rewrites(
        &shared_warm,
        &work_shared_warm,
        &before_dir,
        &after_dir,
        "shared",
        "([IJI)J",
        &helper_key.0,
        ProofSource::Cache,
    )
    .expect("Bill#shared must run a fresh caller search and rewrite both fee sites using the cached helper summary");
    assert_eq!(shared_receipt.lifted_sha256, twice_receipt.lifted_sha256);
    assert_ne!(shared_receipt.harness_sha256, twice_receipt.harness_sha256);
    assert_eq!(lookup_stored(&cache, &helper_key).0.provenance, helper_rec.provenance);
    assert_eq!(lookup_stored(&cache, &shared_key).1.unwrap().helpers[0].source, Some(ProofSource::Cache));

    // Ordinary good caller `Bill.total` continues to verify under the shared cached helper.
    let work_total = fresh_unused("q142-total-good");
    let (_, total_good) = rated_in("after", "total", &cache, &work_total);
    assert_eq!(total_good.verdict, jvmcontract::Verdict::Verified);
    assert_eq!(summaries_used(&total_good)[0].0, helper_key.0);
}

// guards: esc-095aacecb9754c8cb27469f30b424021
/// Negative controls: catches a missing, misdirected, or shifted-PC second `fee` call rewrite despite valid
/// `SummaryApplied` metadata, and rejects cached-hit, mismatched-work-path, wrong-target-harness, or cross-build
/// stale artifacts.
#[test]
fn caller_site_assertions_reject_a_missing_or_misdirected_second_call_and_stale_or_cached_artifacts() {
    jvmcontract::tool_tier!();
    use jvmcontract::classfile::ClassFile;
    use jvmcontract::proof_wire::ProofSource;
    use jvmcontract::shared::{redirect_calls_at, Invoke};

    let (before_dir, after_dir) = (rates("before"), rates("after"));
    let cache = fresh_unused("q142-controls-cache");
    let work_good = fresh_unused("q142-controls-good");
    let (_, good) = rated_in("after", "twice", &cache, &work_good);
    let helper_key = good.helpers[0].key.clone().unwrap();
    let baseline = verify_fresh_caller_rewrites(
        &good,
        &work_good,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key,
        ProofSource::ProvedNow,
    )
    .expect("baseline good check must pass");

    let clone_at = |work: &Path| {
        let mut o = good.clone();
        o.work = work.to_path_buf();
        o.statement = Some(work.join("harness").join(format!("{}.java", jvmcontract::harness::CLASS)));
        o
    };
    let after_adapter = MemberRef::new("a/Rates$Footprint$fee$Call", "after", "(La/Rates;I)J");
    let before_adapter = MemberRef::new("before/a/Rates$Footprint$fee$Call", "before", "(Lbefore/a/Rates;I)J");
    let (first_after, second_after) = (baseline.after.sites[0].0 as u32, baseline.after.sites[1].0 as u32);
    let first_before = baseline.before.sites[0].0 as u32;
    let orig_after_bill = std::fs::read(after_dir.join("a/Bill.class")).unwrap();

    // 1. Missing second call rewrite in `after` and in `before` (adapter class still in constant pool, 5 files intact).
    let work_missing_after = fresh_unused("q142-controls-missing-after");
    copy_dir_all(&work_good, &work_missing_after);
    let partial_after = redirect_calls_at(&orig_after_bill, &|m, place, invoke, callee| {
        (m.name == "twice" && place == first_after && invoke == Invoke::Virtual && *callee == rates_fee())
            .then(|| after_adapter.clone())
    })
    .unwrap()
    .unwrap();
    ClassFile::parse(&partial_after).unwrap();
    std::fs::write(work_missing_after.join("substituted-classes/a/Bill.class"), &partial_after).unwrap();
    assert!(verify_fresh_caller_rewrites(
        &clone_at(&work_missing_after),
        &work_missing_after,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key,
        ProofSource::ProvedNow,
    )
    .unwrap_err()
    .contains("after: site 1"));

    let work_missing_before = fresh_unused("q142-controls-missing-before");
    copy_dir_all(&work_good, &work_missing_before);
    let orig_reloc_before = std::fs::read(work_good.join("before-classes/before/a/Bill.class")).unwrap();
    let before_fee = MemberRef::new("before/a/Rates", "fee", "(I)J");
    let partial_before = redirect_calls_at(&orig_reloc_before, &|m, place, invoke, callee| {
        (m.name == "twice" && place == first_before && invoke == Invoke::Virtual && *callee == before_fee)
            .then(|| before_adapter.clone())
    })
    .unwrap()
    .unwrap();
    ClassFile::parse(&partial_before).unwrap();
    std::fs::write(work_missing_before.join("substituted-classes/before/a/Bill.class"), &partial_before).unwrap();
    assert!(verify_fresh_caller_rewrites(
        &clone_at(&work_missing_before),
        &work_missing_before,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key,
        ProofSource::ProvedNow,
    )
    .unwrap_err()
    .contains("before: site 1"));

    // 2. Misdirected second call (`invokestatic` at site 1 pointing to the wrong adapter method).
    let work_misdirected = fresh_unused("q142-controls-misdirected");
    copy_dir_all(&work_good, &work_misdirected);
    let wrong_adapter = MemberRef::new("a/Rates$Footprint$fee$Call", "before", "(La/Rates;I)J");
    let misdirected_after = redirect_calls_at(&orig_after_bill, &|m, place, invoke, callee| {
        if m.name == "twice" && invoke == Invoke::Virtual && *callee == rates_fee() {
            (place == first_after)
                .then(|| after_adapter.clone())
                .or_else(|| (place == second_after).then(|| wrong_adapter.clone()))
        } else {
            None
        }
    })
    .unwrap()
    .unwrap();
    ClassFile::parse(&misdirected_after).unwrap();
    std::fs::write(work_misdirected.join("substituted-classes/a/Bill.class"), &misdirected_after).unwrap();
    let err_mis = verify_fresh_caller_rewrites(
        &clone_at(&work_misdirected),
        &work_misdirected,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key,
        ProofSource::ProvedNow,
    )
    .unwrap_err();
    assert!(err_mis.contains("after: site 1") && err_mis.contains("misdirected"), "{err_mis}");

    // 2b. Shifted-PC second call: valid compiled Java `Bill.twice` whose first call invokes the summary adapter and
    // whose second call invokes `Math.max(base, 1L)` at place 25 with a 1-byte shifted PC (43 vs 44) while keeping
    // total instruction count (28), site 0, and `iastore` unchanged.
    let shifted_dir = compile_text(
        "rates-shifted-second-call",
        &[
            ("a/Rates.java", RATES_AFTER),
            (
                "a/Rates$Footprint$fee$Call.java",
                "package a;\npublic class Rates$Footprint$fee$Call {\n    public static long after(Rates r, int lines) { return r.fee(lines); }\n}\n",
            ),
            (
                "a/Bill.java",
                "package a;\npublic class Bill {\n    static long total(int[] t, long base, int lines) { return new Rates(base, t).fee(lines) + 1; }\n    static long twice(int[] t, long base, int lines) { Rates r = new Rates(base, t); long x = Rates$Footprint$fee$Call.after(r, lines); if (r.tiers.length > 0) { r.tiers[0]++; } return x + Math.max(base, 1L); }\n    static long shared(int[] t, long base, int lines) { Rates r = new Rates(base, t); long x = r.fee(lines); if (t.length > 0) { t[0] = t[0] + 5; } return x + r.fee(lines); }\n    static long wide(long base, int lines) { int[] t = new int[10]; for (int i = 0; i < 10; i++) { t[i] = i + 1; } return new Rates(base, t).fee(lines); }\n    static long none(long base, int lines) { return new Rates(base, null).fee(lines); }\n}\n",
            ),
        ],
    );
    let shifted_bill = std::fs::read(shifted_dir.join("a/Bill.class")).unwrap();
    let shifted_insns = ClassFile::parse(&shifted_bill)
        .unwrap()
        .methods
        .into_iter()
        .find(|m| m.name == "twice" && m.descriptor == "([IJI)J")
        .unwrap()
        .code
        .unwrap()
        .instructions()
        .unwrap();
    assert_eq!(shifted_insns[baseline.after.sites[0].0].0, baseline.after.sites[0].1);
    assert_eq!(shifted_insns[baseline.after.write.0].0, baseline.after.write.1);
    assert_ne!(shifted_insns[baseline.after.sites[1].0].0, baseline.after.sites[1].1);
    let work_shifted = fresh_unused("q142-controls-shifted-pc");
    copy_dir_all(&work_good, &work_shifted);
    std::fs::write(work_shifted.join("substituted-classes/a/Bill.class"), &shifted_bill).unwrap();
    let err_shifted = verify_fresh_caller_rewrites(
        &clone_at(&work_shifted),
        &work_shifted,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key,
        ProofSource::ProvedNow,
    )
    .unwrap_err();
    assert!(err_shifted.contains("after: site 1") && err_shifted.contains("shifted PC"), "{err_shifted}");

    // 3. Exact caller cache hit on a fresh empty work dir, even after injecting stale `substituted-classes` into it,
    // plus work-directory mismatch rejection (`outcome.work != expected_work`).
    let work_hit = fresh_unused("q142-controls-hit");
    let (_, hit) = rated_in("after", "twice", &cache, &work_hit);
    assert!(verify_fresh_caller_rewrites(
        &good,
        &work_hit,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key,
        ProofSource::ProvedNow,
    )
    .unwrap_err()
    .contains("outcome work"));
    copy_dir_all(&work_good.join("substituted-classes"), &work_hit.join("substituted-classes"));
    assert!(verify_fresh_caller_rewrites(
        &hit,
        &work_hit,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key,
        ProofSource::ProvedNow,
    )
    .unwrap_err()
    .contains("cached caller verdict"));

    // 4. Stale harness from another target (`Bill.total`) and stale lifted helper from another build (`rates("capped")`).
    let work_total = fresh_unused("q142-controls-total");
    let (_, _) = rated_in("after", "total", &cache, &work_total);
    let work_wrong_harness = fresh_unused("q142-controls-wrong-harness");
    copy_dir_all(&work_good, &work_wrong_harness);
    copy_dir_all(&work_total.join("harness"), &work_wrong_harness.join("harness"));
    assert!(verify_fresh_caller_rewrites(
        &clone_at(&work_wrong_harness),
        &work_wrong_harness,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key,
        ProofSource::ProvedNow,
    )
    .unwrap_err()
    .contains("work harness calls"));

    let capped_cp = class_path(&rates("capped"));
    let capped_fp = footprint::footprint(&capped_cp, &rates_fee()).unwrap();
    let capped_lifted = footprint::lift(&capped_cp, &capped_fp, &capped_fp.fields).unwrap();
    let work_cross_build = fresh_unused("q142-controls-cross-build");
    copy_dir_all(&work_good, &work_cross_build);
    std::fs::write(work_cross_build.join("substituted-classes/a/Rates$Footprint$fee.class"), &capped_lifted.bytes)
        .unwrap();
    assert!(verify_fresh_caller_rewrites(
        &clone_at(&work_cross_build),
        &work_cross_build,
        &before_dir,
        &after_dir,
        "twice",
        "([IJI)J",
        &helper_key,
        ProofSource::ProvedNow,
    )
    .unwrap_err()
    .contains("lifted helper bytes in substituted-classes"));
}
