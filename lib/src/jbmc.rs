//! Running [JBMC](https://github.com/diffblue/cbmc), the bounded model checker for JVM bytecode, and reading its
//! verdict: proved (no property fails), a counterexample (the harness assertion fails, with the inputs from the
//! trace), or no verdict, each kind of which is an [`Ending`] of its own (step 4b of
//! `llm-dlc/loops/sound-verdicts.md`).
//!
//! JBMC is read through `--json-ui` ([`parse_json`]): one JSON array of its messages, the property results with the
//! trace of each failed one, and the overall `cProverStatus`, as CBMC 6.11.0 writes them (`report_util.cpp`,
//! `json_goto_trace.cpp`, `json_expr.cpp`). A trace's values are read from their bits, not from how Java would print
//! them. The console text was read too until 2026-11-06, when a differential test over every recorded JBMC example
//! (pipeline jobs 20261106-073804 and 20261106-123940: 88 runs read both ways, no disagreement) showed the two agree.

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::time::Duration;

use regex::Regex;
use serde::Serialize;

use crate::classfile::Type;
use crate::interp::Value;
use crate::{Error, Verdict};

/// One JBMC invocation.
#[derive(Debug, Clone)]
pub struct JbmcRun {
    pub executable: String,
    /// The harness class (default package) and the method in it.
    pub class: String,
    pub function: String,
    pub classpath: Vec<PathBuf>,
    pub unwind: u32,
    pub timeout: Duration,
    /// `--java-assume-inputs-interval`, such as `[0:20]`: a search stage over small inputs.
    pub stage: Option<String>,
    /// Whether JBMC's string solver is on. Off by default: with it on, JBMC replaces every call of
    /// `java.lang.Character` by an approximation of its own, in place of the class on the class path (the tool's
    /// model among them), and was seen to give such a call an arbitrary result; off, strings are opaque objects,
    /// which the proofs over primitives and arrays never look into.
    pub refine_strings: bool,
    /// The SAT solver JBMC is asked for (`--sat-solver`), `None` for its default. CaDiCaL by default: JBMC 6 bundles
    /// it, and the MiniSAT path JBMC takes with the string solver off stalled for minutes on a binary search over
    /// eight elements that CaDiCaL settles in a second. A build without the solver answers "unknown solver", and
    /// the run is repeated with the default.
    pub sat_solver: Option<String>,
    /// Where to write the log.
    pub log: PathBuf,
    pub extra_args: Vec<String>,
    /// Whether the harness's assertion tells one exception's class from another: a property with a `throws` clause,
    /// or a regression check, which compares what each version throws. A property without one fails on any
    /// exception alike, so the preflight doesn't count the handlers of its harness
    /// ([`crate::jbmc_gaps`]'s `throwing-initializer`).
    pub tells_exceptions: bool,
}

/// How a run ended, before anything else is made of it: the kinds of no verdict stay apart, since each calls for
/// something else (a larger bound, more time or memory, another solver, a program JBMC can take).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum Ending {
    /// Every property holds: the proof.
    Verified,
    /// The harness's assertion fails, with a trace.
    Counterexample,
    /// An unwinding assertion fails: a loop runs past `--unwind`.
    UnwindingFailure,
    /// Some other property fails, one the harness does not state (an exception check JBMC adds, say).
    OtherFailure,
    /// Killed at its budget.
    Timeout,
    /// Out of memory: the address-space limit, or the solver's own report.
    MemoryExhausted,
    /// Killed by a signal before it finished, possibly the kernel's out-of-memory killer.
    Killed,
    /// Nothing failed and nothing was proved: the solver gave up, or a property was left unknown.
    SolverFailure,
    /// JBMC could not take the program: an unreadable class path entry, a class or method it could not load or
    /// convert, an option it refused.
    UnsupportedInput,
    /// JBMC did not run: it is not installed, the system could not start it, or `--version` fails. The problem says
    /// which ([`available`]).
    Unavailable,
    /// Output that says none of these, cut off or of another shape.
    Unreadable,
    /// The tool's own checker gave no verdict for a reason of its own: a gap refused, a construct outside its
    /// fragment, its path budget.
    NoVerdict,
}

impl Ending {
    /// How a run of the tool's own checker ended, from its verdict and reason.
    pub fn of_native(verdict: Verdict, problem: Option<&str>) -> Ending {
        match verdict {
            Verdict::Verified => Ending::Verified,
            Verdict::Violation => Ending::Counterexample,
            Verdict::Unverifiable => match problem {
                Some(p) if p.contains("did not finish within") => Ending::Timeout,
                // A gap met where no loop's unwinding had run out is the stop, though the reason goes on to name
                // the loops that ran out elsewhere ([`crate::bmc::past_exhausted`]).
                Some(p) if p.starts_with("the tool's own checker met") || p.starts_with("a candidate counterexample on a path with") => Ending::NoVerdict,
                Some(p) if p.contains("not fully unwound") || p.contains("unwind") => Ending::UnwindingFailure,
                _ => Ending::NoVerdict,
            },
        }
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct JbmcResult {
    pub verdict: Verdict,
    pub version: String,
    pub properties: u32,
    /// The counterexample's inputs by local-variable slot, as JBMC prints them.
    pub raw_inputs: BTreeMap<u32, String>,
    /// The counterexample's array inputs by slot: their elements as JBMC prints them, or `None` for `null`.
    pub raw_arrays: BTreeMap<u32, Option<Vec<String>>>,
    /// The counterexample's array inputs that are the same array as an earlier parameter, by slot: that
    /// parameter's slot. Only the own checker gives any, under a domain that lets parameters be one array
    /// ([`crate::bmc::Parameters`]).
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    pub raw_same: BTreeMap<u32, u32>,
    pub stage: Option<String>,
    pub problem: Option<String>,
    pub log: PathBuf,
    pub seconds: f64,
    /// The tool's own checker's account of its search, when it gave the result rather than JBMC.
    pub native: Option<crate::bmc::Stats>,
    /// The gaps the run met, refused or assumed: the tool's own checker's ([`crate::bmc::gaps`]), or JBMC's own
    /// approximations, from the preflight of its goto program ([`crate::jbmc_gaps`]).
    pub gaps: Vec<crate::bmc::gaps::GapRecord>,
    /// The gap mode the checker ran under; `None` for a JBMC run that was not held to its preflight (a preliminary
    /// stage, a test of the reader).
    pub gap_mode: Option<crate::bmc::gaps::GapMode>,
    /// How the run ended.
    pub ending: Ending,
    /// Where the run's time went, phase by phase, and the size of its formula ([`crate::phases`]).
    pub profile: crate::phases::Profile,
    /// Set when the proof is not JBMC's own solver's but Z3's, on JBMC's formula with multiplication congruence
    /// lemmas ([`crate::congruence`]); `version` then names both.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub congruence: Option<crate::congruence::Record>,
}

/// A cell in the initial heap of a direct application-class array. A repeated reference
/// names its first cell so replay preserves both sharing and equal-but-distinct objects.
#[derive(Debug, Clone, PartialEq, serde::Serialize, serde::Deserialize)]
#[serde(untagged, deny_unknown_fields)]
pub enum ObjectCell {
    Null,
    Object { fields: BTreeMap<String, i32> },
    Same { #[serde(rename = "sameCell")] index: usize },
}

impl ObjectCell {
    pub(crate) fn checked(cells: Vec<Self>) -> Result<Vec<Self>, Error> {
        for (i, cell) in cells.iter().enumerate() {
            if let Self::Same { index } = cell {
                if !matches!(cells[..i].get(*index), Some(Self::Object { .. })) {
                    return Err(Error::new(format!("cell {i} refers to cell {index}, which does not define an earlier object")));
                }
            }
        }
        Ok(cells)
    }
}

/// One primitive row in the initial graph. An alias names the first live
/// definition, so equal cell values never imply equal references.
#[derive(Debug, Clone, PartialEq)]
pub enum PrimitiveRow {
    Null,
    Same(usize),
    Cells(Vec<Value>),
}

impl PrimitiveRow {
    pub(crate) fn json(&self, element: &Type) -> serde_json::Value {
        match self {
            Self::Null => serde_json::Value::Null,
            Self::Same(index) => serde_json::json!({"sameCell": index}),
            Self::Cells(values) => serde_json::Value::Array(values.iter().map(|v| crate::witness::exact(*v, element)).collect()),
        }
    }

    pub(crate) fn read(rows: &[serde_json::Value], element: &Type) -> Result<Vec<Self>, Error> {
        let mut result = Vec::with_capacity(rows.len());
        for row in rows {
            let parsed = match row {
                serde_json::Value::Null => Self::Null,
                serde_json::Value::Array(items) => {
                    let mut cells = Vec::with_capacity(items.len());
                    for item in items {
                        let value = match (element, item) {
                            (Type::Int, _) => item.as_i64().and_then(|n| i32::try_from(n).ok()).map(Value::Int),
                            (Type::Long, serde_json::Value::String(s)) => s.parse().ok().map(Value::Long),
                            _ => None,
                        }.ok_or_else(|| Error::new(format!("invalid {} row cell", element.java_name())))?;
                        cells.push(value);
                    }
                    Self::Cells(cells)
                }
                serde_json::Value::Object(obj) if obj.len() == 1 => {
                    let index = obj.get("sameCell").and_then(|v| v.as_u64()).and_then(|n| usize::try_from(n).ok())
                        .filter(|&i| matches!(result.get(i), Some(Self::Cells(_))))
                        .ok_or_else(|| Error::new("row alias must name an earlier defined row"))?;
                    Self::Same(index)
                }
                _ => return Err(Error::new("expected null, a primitive row or a row alias")),
            };
            result.push(parsed);
        }
        Ok(result)
    }
}

/// An argument of a counterexample: a primitive, an array, a String's UTF-16 code units, `null`, or
/// the same object as an earlier argument (by its index), which a replay passes again rather than a copy of it.
#[derive(Debug, Clone, PartialEq)]
pub enum Argument {
    Scalar(Value),
    Array(Vec<Value>),
    /// A `java.lang.String`, as its code units: any of them, an isolated surrogate included
    /// ([`crate::values::StringAdapter`]). A replay makes it a fresh String of these units.
    String(Vec<u16>),
    /// A `String[]`: each cell null or a String's code units, each String an object of its own.
    Strings(Vec<Option<Vec<u16>>>),
    Objects(Vec<ObjectCell>),
    Rows(Vec<PrimitiveRow>),
    Null,
    Same(usize),
}

impl JbmcResult {
    /// Whether the run gave no verdict for want of time: JBMC killed at its budget, or the own checker or its
    /// solver past the deadline. A preliminary stage that ran out of time hands on to the next
    /// ([`crate::deadline`]); any other no-verdict ends the search.
    pub fn out_of_time(&self) -> bool {
        self.verdict == Verdict::Unverifiable && self.ending == Ending::Timeout
    }

    /// The counterexample's arguments, in parameter order, arrays and Strings included. A String is read as the own
    /// checker writes it, by [`crate::values::string_units`]: JBMC's are never read here, since a check with a
    /// String parameter doesn't ask JBMC.
    pub fn arguments(&self, params: &[Type]) -> Result<Vec<Argument>, Error> {
        let mut out = Vec::new();
        let mut slot = 0;
        let mut index_of: BTreeMap<u32, usize> = BTreeMap::new();
        for t in params {
            index_of.insert(slot, out.len());
            let string = crate::values::is_string(t);
            out.push(match t {
                _ if (string || matches!(t, Type::Array(_))) && self.raw_same.contains_key(&slot) => match index_of.get(&self.raw_same[&slot]) {
                    Some(&earlier) => Argument::Same(earlier),
                    None => return Err(Error::new(format!("the counterexample's parameter in slot {slot} is the same array as one in slot {}, which is no earlier parameter", self.raw_same[&slot]))),
                },
                _ if string => match self.raw_arrays.get(&slot) {
                    Some(Some(raw)) => Argument::String(crate::values::string_units(raw).map_err(|e| Error::new(format!("the counterexample's String in slot {slot}: {e}")))?),
                    Some(None) => Argument::Null,
                    None => return Err(Error::new(format!("the counterexample has no String in slot {slot}"))),
                },
                Type::Array(element) if crate::values::is_string(element) => match self.raw_arrays.get(&slot) {
                    Some(Some(raw)) => Argument::Strings(raw.iter().map(|r| crate::bmc::read_string_element(r)).collect::<Result<Vec<_>, _>>().map_err(|e| Error::new(format!("the counterexample's String[] in slot {slot}: {e}")))?),
                    Some(None) => Argument::Null,
                    None => Argument::Strings(Vec::new()),
                },
                _ if crate::bmc::reference_inputs::row_element(t).is_some() => match self.raw_arrays.get(&slot) {
                    Some(Some(raw)) => {
                        let cells = raw.iter().map(|s| serde_json::from_str(s)).collect::<Result<Vec<_>, _>>()
                            .map_err(|e| Error::new(format!("ragged argument in slot {slot}: {e}")))?;
                        Argument::Rows(PrimitiveRow::read(&cells, crate::bmc::reference_inputs::row_element(t).unwrap())?)
                    }
                    Some(None) => Argument::Null,
                    None => return Err(Error::new(format!("the counterexample has no ragged array in slot {slot}"))),
                },
                _ if crate::bmc::reference_inputs::component(t).is_some() => match self.raw_arrays.get(&slot) {
                    Some(Some(raw)) => {
                        let cells = raw.iter().map(|s| serde_json::from_str(s)).collect::<Result<_, _>>()
                            .map_err(|e| Error::new(format!("the counterexample's object array in slot {slot}: {e}")))?;
                        Argument::Objects(ObjectCell::checked(cells)?)
                    }
                    Some(None) => Argument::Null,
                    None => return Err(Error::new(format!("the counterexample has no object array in slot {slot}"))),
                },
                Type::Array(element) => match self.raw_arrays.get(&slot) {
                    Some(Some(raw)) => Argument::Array(raw.iter().map(|r| parse_value(element, r)).collect::<Result<Vec<_>, _>>()?),
                    Some(None) => Argument::Null,
                    None => Argument::Array(Vec::new()),
                },
                _ => Argument::Scalar(parse_value(t, self.raw_inputs.get(&slot).map(String::as_str).unwrap_or("0"))?),
            });
            slot += u32::from(t.slots());
        }
        Ok(out)
    }

    /// The counterexample's arguments, in parameter order.
    pub fn inputs(&self, params: &[Type]) -> Result<Vec<Value>, Error> {
        let mut values = Vec::new();
        let mut slot = 0;
        for t in params {
            let raw = self.raw_inputs.get(&slot).map(String::as_str).unwrap_or("0");
            values.push(parse_value(t, raw)?);
            slot += u32::from(t.slots());
        }
        Ok(values)
    }
}

/// Whether `jbmc` can be run, and if not, why: it isn't there, the system can't start it, or `--version` fails.
pub fn available(executable: &str) -> Result<(), Error> {
    let output = match std::process::Command::new(executable).arg("--version").output() {
        Ok(output) => output,
        // The system says "not found" of a file that is there too, when the interpreter or loader it names is missing.
        Err(e) if e.kind() == std::io::ErrorKind::NotFound && executable_path(executable, std::env::var_os("PATH")).is_none() => {
            return Err(Error::new(format!("jbmc is not installed ({executable} not found)")));
        }
        Err(e) => return Err(Error::new(format!("jbmc could not be started ({executable}: {e})"))),
    };
    if output.status.success() {
        return Ok(());
    }
    let last_line = |bytes: &[u8]| String::from_utf8_lossy(bytes).lines().map(str::trim).rfind(|l| !l.is_empty()).map(|l| format!(": {l}"));
    let said = last_line(&output.stderr).or_else(|| last_line(&output.stdout)).unwrap_or_default();
    Err(Error::new(format!("jbmc --version failed ({executable}, {}){said}", output.status)))
}

/// An absolute path: JBMC runs in the work directory, so class path entries given relative to the current
/// directory must be resolved before they reach it.
pub fn absolute(path: &Path) -> PathBuf {
    if path.is_absolute() {
        return path.to_path_buf();
    }
    std::fs::canonicalize(path).unwrap_or_else(|_| std::env::current_dir().map(|d| d.join(path)).unwrap_or_else(|_| path.to_path_buf()))
}

/// The JBMC executable as it will be run: a path given relative to the current directory (`bin/jbmc`) is made
/// absolute, since JBMC runs in the work directory; a bare name (`jbmc`) is left to be found on `PATH`.
pub fn executable(given: &str) -> String {
    let path = Path::new(given);
    if path.is_absolute() || path.components().count() < 2 {
        return given.to_string();
    }
    absolute(path).to_string_lossy().into_owned()
}

/// The command line, for logs.
pub fn command(run: &JbmcRun) -> Vec<String> {
    let entries: Vec<PathBuf> = run.classpath.iter().map(|p| absolute(p)).collect();
    let classpath = std::env::join_paths(&entries).map(|p| p.to_string_lossy().into_owned()).unwrap_or_default();
    let mut cmd = vec![
        run.executable.clone(),
        run.class.clone(),
        "--function".into(),
        format!("{}.{}", run.class, run.function),
        "--classpath".into(),
        classpath,
        "--unwind".into(),
        run.unwind.to_string(),
    ];
    cmd.extend(standing_options(run.refine_strings, run.sat_solver.as_deref()));
    if let Some(stage) = &run.stage {
        cmd.extend(["--java-assume-inputs-interval".into(), stage.clone()]);
    }
    cmd.extend(run.extra_args.iter().cloned());
    cmd
}

/// The options every run of a check passes, whatever its program, bounds and input interval (which the result
/// records with its bounds and runs): what JBMC checks and how it reports, and which solver it uses. The result's
/// evidence names them ([`sat`]).
pub fn standing_options(refine_strings: bool, sat_solver: Option<&str>) -> Vec<String> {
    let mut options: Vec<String> = ["--trace", "--throw-runtime-exceptions", "--unwinding-assertions"].map(String::from).into();
    // The time of each message, which the phases of the run are read from ([`crate::phases::of_jbmc`]).
    options.extend(["--json-ui", "--timestamp", "monotonic"].map(String::from));
    if !refine_strings {
        options.push("--no-refine-strings".into());
    }
    if let Some(solver) = sat_solver {
        options.extend(["--sat-solver".into(), solver.to_string()]);
    }
    options
}

/// The SAT solver JBMC runs on, for a result's evidence: the one asked for with `--sat-solver`, its version as
/// linked into the executable, and the options the runs pass. A JBMC built without it answers "unknown solver"
/// and [`run`] repeats the run with JBMC's default: an executable that holds no CaDiCaL is recorded so.
pub fn sat(executable: &str, sat_solver: Option<&str>, refine_strings: bool) -> crate::statement::Sat {
    let path = executable_path(executable, std::env::var_os("PATH"));
    let linked = path.as_deref().map_or(Linked::Unread, linked_cadical);
    let executable = path.as_deref().unwrap_or_else(|| Path::new(executable)).display();
    let (solver, version, sat_solver, source) = match sat_solver {
        None => (DEFAULT_SOLVER.to_string(), None, None, format!("JBMC's own ({executable})")),
        Some(s) if s.eq_ignore_ascii_case("cadical") => match linked {
            Linked::Binary(Some(v)) => ("CaDiCaL".to_string(), Some(v), sat_solver, format!("linked into JBMC ({executable}), the version as its signature there reads")),
            Linked::Binary(None) => (DEFAULT_SOLVER.to_string(), None, None, format!("JBMC's own ({executable}): it holds no CaDiCaL, so the runs fell back to its default")),
            Linked::Unread => ("CaDiCaL".to_string(), None, sat_solver, format!("linked into JBMC ({executable}), whose version could not be read from the executable")),
        },
        Some(s) => (s.to_string(), None, sat_solver, format!("linked into JBMC ({executable})")),
    };
    crate::statement::Sat { solver, version, source, configuration: standing_options(refine_strings, sat_solver) }
}

/// The solver JBMC 6 uses when not asked for another, with its string solver off.
const DEFAULT_SOLVER: &str = "JBMC's default (MiniSat 2)";

/// What an executable says of the CaDiCaL linked into it.
#[derive(Debug, Clone, PartialEq)]
enum Linked {
    /// A compiled program (ELF or Mach-O), with CaDiCaL's version, or none when it holds no CaDiCaL.
    Binary(Option<String>),
    /// Not one (a script standing in for JBMC, say), or not found: nothing is known.
    Unread,
}

/// A bare name only refers to a local file when `PATH` includes the current directory.
fn executable_path(executable: &str, path: Option<std::ffi::OsString>) -> Option<PathBuf> {
    let given = Path::new(executable);
    if given.components().count() > 1 {
        return given.is_file().then(|| given.to_path_buf());
    }
    let path = path?;
    std::env::split_paths(&path).map(|d| d.join(executable)).find(|p| p.is_file())
}

/// CaDiCaL's version as linked into an executable, read once per path: CaDiCaL compiles its signature,
/// `cadical-` and the version, into the library (`Solver::signature`).
fn linked_cadical(path: &Path) -> Linked {
    static READ: std::sync::OnceLock<std::sync::Mutex<BTreeMap<PathBuf, Linked>>> = std::sync::OnceLock::new();
    let read = READ.get_or_init(Default::default);
    if let Some(known) = read.lock().ok().and_then(|r| r.get(path).cloned()) {
        return known;
    }
    let linked = match std::fs::read(path) {
        Ok(bytes) if is_compiled(&bytes) => Linked::Binary(cadical_signature(&bytes)),
        _ => Linked::Unread,
    };
    if let Ok(mut r) = read.lock() {
        r.insert(path.to_path_buf(), linked.clone());
    }
    linked
}

fn is_compiled(bytes: &[u8]) -> bool {
    const MAGIC: [&[u8]; 5] = [b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"MZ"];
    MAGIC.iter().any(|m| bytes.starts_with(m))
}

/// The version in the first `cadical-X.Y.Z` string of a binary, a NUL-terminated C string.
fn cadical_signature(bytes: &[u8]) -> Option<String> {
    const PREFIX: &[u8] = b"cadical-";
    let mut from = 0;
    while let Some(at) = bytes[from..].windows(PREFIX.len()).position(|w| w == PREFIX).map(|i| from + i) {
        let start = at + PREFIX.len();
        let end = bytes[start..].iter().position(|&b| b == 0).map_or(bytes.len(), |n| start + n);
        let version = &bytes[start..end];
        let preceded = at == 0 || bytes[at - 1] == 0;
        if preceded && version.first().is_some_and(u8::is_ascii_digit) && version.len() <= 32 && version.iter().all(|b| b.is_ascii_alphanumeric() || b"._-".contains(b)) {
            return Some(String::from_utf8_lossy(version).into_owned());
        }
        from = start;
    }
    None
}

/// The address space, in MiB, a JBMC run may use. One proof of a small method has reached 5.7 GB, and nothing in the
/// solver stops it short of the whole machine. That proof (examples 142 and 143) is the tool's own checker's now.
const DEFAULT_MEMORY_MB: u64 = 3072;

/// The limit on a JBMC run in MiB: `JVMCONTRACT_JBMC_MEMORY_MB`, or the default. 0 turns it off.
pub(crate) fn memory_limit_mb() -> Option<u64> {
    let configured = std::env::var("JVMCONTRACT_JBMC_MEMORY_MB").ok().and_then(|v| v.trim().parse().ok());
    Some(configured.unwrap_or(DEFAULT_MEMORY_MB)).filter(|mb| *mb > 0)
}

/// The command under a memory limit: past it allocation fails, and JBMC stops by itself. The shell then replaces
/// itself with JBMC, so a timeout's kill reaches it. Should the kernel run out of memory anyway, the raised
/// `oom_score_adj` makes JBMC its first choice, ahead of whatever launched it.
pub(crate) fn limited(cmd: Vec<String>, memory_mb: Option<u64>) -> Vec<String> {
    let Some(mb) = memory_mb.filter(|_| cfg!(unix)) else { return cmd };
    let script = r#"ulimit -v "$0" || exit 125; echo 1000 > /proc/self/oom_score_adj 2>/dev/null; exec "$@""#;
    let mut limited = vec!["sh".to_string(), "-c".into(), script.into(), (mb * 1024).to_string()];
    limited.extend(cmd);
    limited
}

/// Why the run gives no verdict although its output may read like one: it died before it could stand behind it.
fn abnormal_end(output: &str, memory_mb: Option<u64>) -> Option<(Ending, String)> {
    let limit = memory_mb.map(|mb| format!(" (the limit is {mb} MiB; JVMCONTRACT_JBMC_MEMORY_MB changes it)")).unwrap_or_default();
    if output.to_ascii_lowercase().contains("out of memory") || output.contains("bad_alloc") {
        return Some((Ending::MemoryExhausted, format!("JBMC ran out of memory{limit}")));
    }
    if output.contains(crate::tla::KILLED_BY_SIGNAL) {
        return Some((Ending::Killed, format!("JBMC was killed before it finished, possibly for lack of memory{limit}")));
    }
    None
}

/// Runs JBMC and reads its output through `--json-ui`.
pub fn run(run: &JbmcRun) -> Result<JbmcResult, Error> {
    run_with(run, crate::congruence::solver().as_deref(), crate::congruence::patience(run.timeout))
}

/// [`run`], with the Z3 for the second attempt named, or none for a run without one, and how long the run goes
/// before that attempt.
pub(crate) fn run_with(run: &JbmcRun, z3: Option<&Path>, patience: Duration) -> Result<JbmcResult, Error> {
    run_checking(run, z3, patience, &run.class, &run.function, memory_limit_mb())
}

/// An input factory has its own scalar entry point, while the checked
/// assertion still belongs to the original, unmodified property harness.
pub(crate) fn run_for_property(run: &JbmcRun, class: &str, function: &str) -> Result<JbmcResult, Error> {
    run_checking(run, crate::congruence::solver().as_deref(), crate::congruence::patience(run.timeout), class, function, memory_limit_mb())
}

fn run_checking(run: &JbmcRun, z3: Option<&Path>, patience: Duration, class: &str, function: &str, memory_mb: Option<u64>) -> Result<JbmcResult, Error> {
    let cmd = limited(command(run), memory_mb);
    if let Err(why) = available(&run.executable) {
        return Ok(JbmcResult {
            verdict: Verdict::Unverifiable,
            version: "JBMC".into(),
            properties: 0,
            raw_inputs: BTreeMap::new(),
            raw_arrays: BTreeMap::new(),
            raw_same: BTreeMap::new(),
            stage: run.stage.clone(),
            problem: Some(why.0),
            log: run.log.clone(),
            seconds: 0.0,
            native: None,
            gaps: Vec::new(),
            gap_mode: None,
            ending: Ending::Unavailable,
            profile: Default::default(),
            congruence: None,
        });
    }
    let started = std::time::Instant::now();
    let cwd = run.log.parent().filter(|p| !p.as_os_str().is_empty()).map(Path::to_path_buf).unwrap_or_else(|| PathBuf::from("."));
    // A run still without a verdict after a while is held still, and its formula is tried once with multiplication
    // congruence lemmas on Z3 (crate::congruence, VF-018). Only a proof is taken from that; otherwise the run goes on.
    let (mut notes, mut proved) = (String::new(), None);
    let mut attempt = |left: Duration| {
        let (answer, note) = congruence_attempt(run, z3?, &cwd, started.elapsed(), left, memory_mb);
        notes.push_str(&note);
        let (output, record) = answer?;
        proved = Some(record);
        Some(output)
    };
    // JBMC's string solver refines within its SAT backend only, so a run with it on has no such second attempt.
    let interlude = z3.filter(|_| !run.refine_strings).map(|_| crate::tla::Interlude { after: patience, attempt: &mut attempt });
    let mut output = crate::tla::run_with_interlude(&cmd, &cwd, run.timeout, interlude)?;
    if run.sat_solver.is_some() && output.contains("unknown solver '") {
        // This JBMC was built without the solver asked for: its own default will do.
        let fallback = JbmcRun { sat_solver: None, ..run.clone() };
        let note = format!("note: {}; running again with JBMC's default solver\n", output.lines().find(|l| l.contains("unknown solver")).unwrap_or_default().trim());
        // Within what is left of the run's budget, not a budget of its own.
        let left = run.timeout.saturating_sub(started.elapsed());
        output = note + &crate::tla::run_with_timeout(&limited(command(&fallback), memory_mb), &cwd, left)?;
    }
    let seconds = started.elapsed().as_secs_f64();
    let output = notes + &output;
    std::fs::write(&run.log, &output)?;
    let mut result = parse_json(&output, class, function, run.unwind, run.stage.clone());
    let items = json_items(&output);
    if result.verdict == Verdict::Verified && run.stage.is_none() && (class != run.class || function != run.function) {
        let marker = format!("java::{class}.{function}:");
        let source_checked = items.iter().filter_map(|m| m["result"].as_array()).flatten().any(|p|
            p["status"] == "SUCCESS" && p["property"].as_str().is_some_and(|id| id.starts_with(&marker) && id.contains(".assertion.")));
        if !source_checked {
            result.verdict = Verdict::Unverifiable;
            result.ending = Ending::OtherFailure;
            result.problem = Some(format!("JBMC did not establish a named assertion in {class}.{function} through the row-input harness"));
        }
    }
    if let Some(record) = proved.filter(|_| result.verdict == Verdict::Verified) {
        result.version = record.checker(&result.version);
        result.congruence = Some(record);
    }
    result.log = run.log.clone();
    result.seconds = seconds;
    result.profile = crate::phases::of_jbmc(&items, seconds);
    apply_termination(&mut result, &output, run.timeout, memory_mb);
    Ok(result)
}

fn apply_termination(result: &mut JbmcResult, output: &str, timeout: Duration, memory_mb: Option<u64>) {
    if output.contains("did not finish within") {
        result.verdict = Verdict::Unverifiable;
        result.ending = Ending::Timeout;
        result.problem = Some(format!("JBMC did not finish within {} s", crate::deadline::seconds(timeout)));
    } else if let Some((ending, problem)) = abnormal_end(output, memory_mb) {
        result.verdict = Verdict::Unverifiable;
        result.ending = ending;
        result.problem = Some(problem);
    }
}

/// A result of JBMC's with nothing in it yet.
fn blank(version: &str, stage: Option<String>, ending: Ending, verdict: Verdict, properties: u32, problem: Option<String>) -> JbmcResult {
    JbmcResult {
        verdict,
        version: version.to_string(),
        properties,
        raw_inputs: BTreeMap::new(),
        raw_arrays: BTreeMap::new(),
        raw_same: BTreeMap::new(),
        stage,
        problem,
        log: PathBuf::new(),
        seconds: 0.0,
        native: None,
        gaps: Vec::new(),
        gap_mode: None,
        ending,
        profile: Default::default(),
        congruence: None,
    }
}

/// The run's command for JBMC's SMT backend in Z3's dialect: the same program, bounds and checks, no SAT solver
/// named, and no trace, which JBMC can't write as JSON from an SMT model (it stops on an invariant of its own).
fn smt_command(run: &JbmcRun) -> Vec<String> {
    let mut cmd = command(&JbmcRun { sat_solver: None, ..run.clone() });
    cmd.retain(|a| a != "--trace");
    cmd.push("--z3".into());
    cmd
}

/// The options of [`smt_command`] that every such run passes, for a result's evidence.
fn smt_standing_options(refine_strings: bool) -> Vec<String> {
    let mut options: Vec<String> = standing_options(refine_strings, None).into_iter().filter(|o| o != "--trace").collect();
    options.extend(["--z3".to_string(), "--external-smt2-solver".to_string()]);
    options
}

/// The solver a JBMC result's evidence names: [`sat`], or Z3 with its lemmas when that gave the proof
/// ([`crate::congruence`]).
pub fn sat_of(last: Option<&JbmcResult>, executable: &str, sat_solver: Option<&str>, refine_strings: bool) -> crate::statement::Sat {
    match last.and_then(|l| l.congruence.as_ref()) {
        Some(record) => record.sat(&smt_standing_options(refine_strings)),
        None => sat(executable, sat_solver, refine_strings),
    }
}

/// The solver's name for a result's evidence: the one JBMC was asked for, or `z3` when that gave the proof.
pub fn solver_of<'a>(last: Option<&JbmcResult>, sat_solver: Option<&'a str>) -> Option<&'a str> {
    if last.is_some_and(|l| l.congruence.is_some()) { Some("z3") } else { sat_solver }
}

/// The second attempt at a run that has no verdict yet ([`crate::congruence`]): JBMC writes the run's formula as
/// SMT-LIB, the lemmas are added, and JBMC is run again with a solver that answers that formula alone, with the
/// lemmas, on Z3. JBMC stays the judge of what the answer means for each property. Returns the proving run's
/// output with what the result records, or nothing; and a line for the log either way. It takes at most
/// [`crate::congruence::cap`], out of what is `left` of the run's time; `waited` is how long the run had gone.
fn congruence_attempt(run: &JbmcRun, z3: &Path, cwd: &Path, waited: Duration, left: Duration, memory_mb: Option<u64>) -> (Option<(String, crate::congruence::Record)>, String) {
    let started = std::time::Instant::now();
    let cap = crate::congruence::cap(run.timeout).min(left);
    let note = |what: &str| format!("note: no verdict from JBMC's solver after {:.0} s; its formula with multiplication congruence lemmas on Z3 ({}): {what}\n", waited.as_secs_f64(), z3.display());
    let dir = absolute(&run.log.with_extension("congruence"));
    let (formula, with_lemmas, script) = (dir.join("formula.smt2"), dir.join("formula-with-lemmas.smt2"), dir.join("solver.sh"));
    let prepare = || -> Result<Option<crate::congruence::Prepared>, Error> {
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir)?;
        let mut write = smt_command(run);
        write.extend(["--outfile".to_string(), formula.display().to_string()]);
        crate::tla::run_with_timeout(&limited(write, memory_mb), cwd, cap)?;
        let Some(prepared) = std::fs::read_to_string(&formula).ok().and_then(|text| crate::congruence::prepare(&text)) else { return Ok(None) };
        std::fs::write(&with_lemmas, &prepared.text)?;
        std::fs::write(&script, crate::congruence::solver_script(z3, &formula, &with_lemmas, cap.as_secs().max(1)))?;
        #[cfg(unix)]
        std::fs::set_permissions(&script, std::os::unix::fs::PermissionsExt::from_mode(0o755))?;
        Ok(Some(prepared))
    };
    let prepared = match prepare() {
        Ok(Some(prepared)) => prepared,
        Ok(None) => return (None, note("nothing to add (fewer than two products of one width, or a formula it does not read)")),
        Err(e) => return (None, note(&format!("not tried ({e})"))),
    };
    let mut solve = smt_command(run);
    solve.extend(["--external-smt2-solver".to_string(), script.display().to_string()]);
    let output = match crate::tla::run_with_timeout(&limited(solve, memory_mb), cwd, cap.saturating_sub(started.elapsed())) {
        Ok(output) => output,
        Err(e) => return (None, note(&format!("not tried ({e})"))),
    };
    let result = parse_json(&output, &run.class, &run.function, run.unwind, run.stage.clone());
    if result.verdict != Verdict::Verified || output.contains("did not finish within") || abnormal_end(&output, memory_mb).is_some() {
        // No proof is no verdict here, whatever it printed: a counterexample is for JBMC's own solver to give, with
        // its trace.
        let kept = dir.join("jbmc.log");
        let _ = std::fs::write(&kept, &output);
        return (None, note(&format!("no proof with {} lemma(s) in {:.1} s ({}); JBMC's solver goes on", prepared.lemmas, started.elapsed().as_secs_f64(), kept.display())));
    }
    let record = crate::congruence::Record {
        solver: z3.display().to_string(),
        version: crate::congruence::version(z3),
        products: prepared.products,
        lemmas: prepared.lemmas,
        after_seconds: waited.as_secs_f64(),
        seconds: started.elapsed().as_secs_f64(),
    };
    let proved = note(&format!("proved, with {} lemma(s) over {} product(s), in {:.1} s ({})", record.lemmas, record.products, record.seconds, dir.display()));
    (Some((proved + &output, record)), String::new())
}

/// Reads what JBMC printed under `--json-ui`: a JSON array of objects, each a message (`messageType`,
/// `messageText`), the `program`, a `result` (every property with its `status`, and a `trace` for each that
/// failed), or the `cProverStatus` (`success`, `failure`, `inconclusive`, `error`). A run cut off leaves the array
/// unclosed; what came before is read, and the run says nothing more.
pub fn parse_json(output: &str, class: &str, function: &str, unwind: u32, stage: Option<String>) -> JbmcResult {
    let items = json_items(output);
    let messages: Vec<(&str, &str)> = items.iter().filter_map(|i| Some((i.get("messageType")?.as_str()?, i.get("messageText")?.as_str()?))).collect();
    let version_of = Regex::new(r"JBMC (?:version )?(\d\S*)").unwrap();
    let version = items
        .iter()
        .filter_map(|i| i.get("program").and_then(|p| p.as_str()))
        .chain(messages.iter().map(|(_, text)| *text))
        .find_map(|t| version_of.captures(t).map(|c| format!("JBMC {}", &c[1])))
        .unwrap_or_else(|| "JBMC".into());
    let base = |ending: Ending, verdict: Verdict, properties: u32, problem: Option<String>| blank(&version, stage.clone(), ending, verdict, properties, problem);
    // A class path entry JBMC could not read makes every method in it a stub with an arbitrary result, and the
    // harness assertion then fails for no reason; that is no verdict.
    let unreadable = Regex::new(r"failed to access directory '([^']*)'").unwrap();
    if let Some(c) = messages.iter().find_map(|(_, text)| unreadable.captures(text)) {
        return base(Ending::UnsupportedInput, Verdict::Unverifiable, 0, Some(format!("JBMC could not read the class path entry {}", &c[1])));
    }
    let status = items.iter().find_map(|i| i.get("cProverStatus").and_then(|s| s.as_str()));
    let Some(results) = items.iter().find_map(|i| i.get("result").and_then(|r| r.as_array())) else {
        // No property was checked: an error before any result is JBMC refusing the program.
        if let Some((_, error)) = messages.iter().find(|(kind, _)| *kind == "ERROR") {
            return base(Ending::UnsupportedInput, Verdict::Unverifiable, 0, Some(format!("JBMC refused the program: {error}")));
        }
        let last = messages.last().map(|(_, t)| *t).unwrap_or("no output");
        return base(Ending::Unreadable, Verdict::Unverifiable, 0, Some(format!("JBMC produced no verdict: {last}")));
    };
    let properties = results.len() as u32;
    let status_of = |p: &serde_json::Value| p.get("status").and_then(|s| s.as_str()).unwrap_or("").to_string();
    let id_of = |p: &serde_json::Value| p.get("property").and_then(|s| s.as_str()).unwrap_or("").to_string();
    let failed: Vec<&serde_json::Value> = results.iter().filter(|p| status_of(p) == "FAILURE").collect();
    if failed.is_empty() {
        // Nothing failed is not a proof: a solver that gives up leaves every property as ERROR, none of them
        // failed, and the status is `error`; a run that stops after the results leaves no status at all.
        if status == Some("success") && results.iter().all(|p| matches!(status_of(p).as_str(), "SUCCESS" | "UNREACHABLE")) {
            return base(Ending::Verified, Verdict::Verified, properties, None);
        }
        let left: Vec<String> = results.iter().filter(|p| !matches!(status_of(p).as_str(), "SUCCESS" | "UNREACHABLE")).map(|p| format!("{} {}", id_of(p), status_of(p))).collect();
        let left = if left.is_empty() { String::new() } else { format!(" ({})", left.join(", ")) };
        let Some(status) = status else {
            return base(Ending::Unreadable, Verdict::Unverifiable, properties, Some(format!("JBMC produced no verdict: it stopped after the results{left}")));
        };
        return base(Ending::SolverFailure, Verdict::Unverifiable, properties, Some(format!("JBMC produced no verdict: VERIFICATION {}{left}", status.to_ascii_uppercase())));
    }
    if let Some(unwound) = failed.iter().map(|p| id_of(p)).find(|f| f.contains(".unwind.")) {
        return base(Ending::UnwindingFailure, Verdict::Unverifiable, properties, Some(format!("a loop was not fully unwound with --unwind {unwind} ({unwound})")));
    }
    let marker = format!("{class}.{function}");
    let Some(assertion) = failed.iter().find(|p| { let id = id_of(p); id.contains(&marker) && id.contains("assertion") }) else {
        let ids: Vec<String> = failed.iter().map(|p| id_of(p)).collect();
        return base(Ending::OtherFailure, Verdict::Unverifiable, properties, Some(format!("an unexpected property failed: {}", ids.join(", "))));
    };
    let mut result = base(Ending::Counterexample, Verdict::Violation, properties, None);
    let steps = assertion.get("trace").and_then(|t| t.as_array()).map(Vec::as_slice).unwrap_or(&[]);
    (result.raw_inputs, result.raw_arrays) = trace_inputs(steps);
    result
}

/// The elements of the JSON array JBMC prints, up to the first that does not parse (a run cut off, or text from
/// standard error in between).
pub(crate) fn json_items(output: &str) -> Vec<serde_json::Value> {
    let Some(start) = output.lines().scan(0, |at, line| { let here = *at; *at += line.len() + 1; Some((here, line)) }).find(|(_, l)| l.trim_start().starts_with('[')).map(|(at, l)| at + l.find('[').unwrap_or(0)) else {
        return Vec::new();
    };
    let mut items = Vec::new();
    let mut rest = &output[start + 1..];
    loop {
        rest = rest.trim_start_matches(|c: char| c.is_whitespace() || c == ',');
        if rest.is_empty() || rest.starts_with(']') {
            break;
        }
        let mut stream = serde_json::Deserializer::from_str(rest).into_iter::<serde_json::Value>();
        match stream.next() {
            Some(Ok(item)) => {
                let used = stream.byte_offset();
                items.push(item);
                rest = &rest[used..];
            }
            _ => break,
        }
    }
    items
}

/// The inputs of a counterexample's trace: each `input` step names a harness parameter (`arg0i`, by slot), and an
/// array parameter's value is an object whose `length`, `data` and elements the assignments before it set, as in
/// JBMC's console text gave them.
fn trace_inputs(steps: &[serde_json::Value]) -> (BTreeMap<u32, String>, BTreeMap<u32, Option<Vec<String>>>) {
    let input_id = Regex::new(r"^arg(\d+)[a-z]$").unwrap();
    let field = Regex::new(r"^([A-Za-z0-9_$]+)\.(length|data)$").unwrap();
    let whole = Regex::new(r"^([A-Za-z0-9_$]+)$").unwrap();
    let element = Regex::new(r"^([A-Za-z0-9_$]+)\[(\d+)L?\]$").unwrap();
    let mut lengths: BTreeMap<String, usize> = BTreeMap::new();
    let mut datas: BTreeMap<String, String> = BTreeMap::new();
    let mut elements: BTreeMap<String, Vec<String>> = BTreeMap::new();
    let (mut scalars, mut arrays) = (BTreeMap::new(), BTreeMap::new());
    for step in steps {
        match step.get("stepType").and_then(|t| t.as_str()) {
            Some("input") => {
                let Some(slot) = step.get("inputID").and_then(|i| i.as_str()).and_then(|i| input_id.captures(i)).and_then(|c| c[1].parse::<u32>().ok()) else { continue };
                let Some(value) = step.get("values").and_then(|v| v.as_array()).and_then(|v| v.first()) else { continue };
                if value.get("name").and_then(|n| n.as_str()) == Some("pointer") {
                    match pointee(value) {
                        None => {
                            arrays.insert(slot, None);
                        }
                        Some(object) => {
                            let len = lengths.get(&object).copied().unwrap_or(0);
                            let mut values = datas.get(&object).and_then(|d| elements.get(d)).cloned().unwrap_or_default();
                            values.resize(len, "0".into());
                            arrays.insert(slot, Some(values));
                        }
                    }
                } else if let Some(v) = scalar(value) {
                    scalars.insert(slot, v);
                }
            }
            Some("assignment") => {
                let (Some(lhs), Some(value)) = (step.get("lhs").and_then(|l| l.as_str()), step.get("value")) else { continue };
                if let Some(c) = field.captures(lhs) {
                    if &c[2] == "length" {
                        if let Some(n) = scalar(value).and_then(|v| v.parse().ok()) {
                            lengths.insert(c[1].to_string(), n);
                        }
                    } else if let Some(d) = pointee(value) {
                        datas.insert(c[1].to_string(), d);
                    }
                } else if let Some(c) = element.captures(lhs) {
                    let (Ok(index), Some(v)) = (c[2].parse::<usize>(), scalar(value)) else { continue };
                    let values = elements.entry(c[1].to_string()).or_default();
                    if values.len() <= index {
                        values.resize(index + 1, "0".into());
                    }
                    values[index] = v;
                } else if let Some(c) = whole.captures(lhs) {
                    if value.get("name").and_then(|n| n.as_str()) != Some("array") {
                        continue;
                    }
                    let mut values = Vec::new();
                    for e in value.get("elements").and_then(|e| e.as_array()).map(Vec::as_slice).unwrap_or(&[]) {
                        let (Some(index), Some(v)) = (e.get("index").and_then(json_index), e.get("value").and_then(scalar)) else { continue };
                        if values.len() <= index {
                            values.resize(index + 1, "0".into());
                        }
                        values[index] = v;
                    }
                    elements.insert(c[1].to_string(), values);
                }
            }
            _ => {}
        }
    }
    (scalars, arrays)
}

/// An index as JSON gives it: a number, or a string of one.
fn json_index(v: &serde_json::Value) -> Option<usize> {
    v.as_u64().map(|n| n as usize).or_else(|| v.as_str().and_then(|s| s.parse().ok()))
}

/// The object a pointer value names, `None` for `null`.
fn pointee(value: &serde_json::Value) -> Option<String> {
    let data = value.get("data").and_then(|d| d.as_str())?;
    let data = data.trim().trim_start_matches('&');
    (!data.is_empty() && data != "null" && data != "NULL").then(|| data.to_string())
}

/// A primitive value of a trace, in decimal, from its bits where it has them: an integer by its width and whether
/// its type is unsigned (`char`, `boolean`), a floating-point value as an IEEE 754 value of its width.
fn scalar(value: &serde_json::Value) -> Option<String> {
    let name = value.get("name").and_then(|n| n.as_str())?;
    let bits = value.get("binary").and_then(|b| b.as_str()).filter(|b| !b.is_empty() && b.len() <= 128 && b.chars().all(|c| c == '0' || c == '1'));
    match name {
        "integer" => {
            let Some(bits) = bits else { return value.get("data").and_then(|d| d.as_str()).map(str::to_string) };
            let raw = u128::from_str_radix(bits, 2).ok()?;
            let width = bits.len() as u32;
            // JBMC writes a parameter's type as `const long`.
            let ty = value.get("type").and_then(|t| t.as_str()).unwrap_or("").trim_start_matches("const ").trim();
            let unsigned = ty == "char" || ty == "boolean" || ty.starts_with("unsigned") || ty.starts_with("__CPROVER_bool");
            Some(if unsigned || width == 128 || raw >> (width - 1) == 0 {
                raw.to_string()
            } else {
                (raw as i128 - (1i128 << width)).to_string()
            })
        }
        "float" => {
            let raw = u64::from_str_radix(bits?, 2).ok()?;
            let f = match bits?.len() {
                32 => f64::from(f32::from_bits(raw as u32)),
                64 => f64::from_bits(raw),
                _ => return None,
            };
            Some(if f.is_nan() {
                "NaN".into()
            } else if f.is_infinite() {
                if f > 0.0 { "Infinity".into() } else { "-Infinity".into() }
            } else {
                format!("{f:?}")
            })
        }
        "boolean" => value.get("data").and_then(|d| d.as_bool()).map(|b| if b { "true" } else { "false" }.into()),
        _ => value.get("data").and_then(|d| d.as_str()).map(str::to_string),
    }
}

/// `Float.NaN`, `-Double.POSITIVE_INFINITY`, and an array element's `(byte)-128`).
pub fn parse_value(t: &Type, raw: &str) -> Result<Value, Error> {
    if let Some(hex) = raw.strip_prefix("bits:0x") {
        return match t {
            Type::Float if hex.len() == 8 => u32::from_str_radix(hex, 16).ok().map(f32::from_bits).map(Value::Float),
            Type::Double if hex.len() == 16 => u64::from_str_radix(hex, 16).ok().map(f64::from_bits).map(Value::Double),
            _ => None,
        }.ok_or_else(|| Error::new(format!("invalid {} input bits: {raw}", t.java_name())));
    }
    // An array element carries its type as a cast: `(byte)-128`, `(short)7`.
    let raw = match raw.strip_prefix('(').and_then(|r| r.split_once(')')) {
        Some(("byte" | "short" | "char" | "int" | "long", rest)) => rest.trim_start(),
        _ => raw,
    };
    let s = raw.trim_end_matches(['L', 'l', 'F', 'f', 'D', 'd']);
    let bad = || Error::new(format!("cannot parse {raw:?} as {}", t.java_name()));
    Ok(match t {
        Type::Long => Value::Long(s.parse().map_err(|_| bad())?),
        Type::Int => Value::Int(s.parse().map_err(|_| bad())?),
        Type::Short => Value::Int(i32::from(s.parse::<i16>().map_err(|_| bad())?)),
        Type::Byte => Value::Int(i32::from(s.parse::<i8>().map_err(|_| bad())?)),
        Type::Char => {
            if let Some(literal) = raw.strip_prefix('\'').and_then(|r| r.strip_suffix('\'')) {
                Value::Int(parse_char_literal(literal).ok_or_else(bad)?)
            } else {
                Value::Int(s.parse::<i32>().map_err(|_| bad())? as u16 as i32)
            }
        }
        Type::Boolean => Value::Int((raw == "true" || raw == "1") as i32),
        Type::Double => Value::Double(parse_special(raw).map(|f| f as f64).or_else(|| s.parse().ok()).ok_or_else(bad)?),
        Type::Float => Value::Float(parse_special(raw).or_else(|| s.parse().ok()).ok_or_else(bad)?),
        other => return Err(Error::new(format!("not a primitive: {}", other.java_name()))),
    })
}

/// The body of a Java char literal as JBMC prints it: `a`, `\n`, `\'`, `\\`, `\u0000`.
fn parse_char_literal(literal: &str) -> Option<i32> {
    let mut chars = literal.chars();
    let first = chars.next()?;
    if first != '\\' {
        return (chars.next().is_none()).then_some(first as i32);
    }
    let escaped = chars.next()?;
    let rest: String = chars.collect();
    Some(match escaped {
        'u' => i32::from(u16::from_str_radix(&rest, 16).ok()?),
        'n' if rest.is_empty() => '\n' as i32,
        't' if rest.is_empty() => '\t' as i32,
        'r' if rest.is_empty() => '\r' as i32,
        'b' if rest.is_empty() => 8,
        'f' if rest.is_empty() => 12,
        '0' if rest.is_empty() => 0,
        '\'' | '"' | '\\' if rest.is_empty() => escaped as i32,
        _ => return None,
    })
}

/// `Float.NaN`, `Double.POSITIVE_INFINITY` and the like, with an optional sign.
fn parse_special(raw: &str) -> Option<f32> {
    let (negative, name) = match raw.strip_prefix('-') {
        Some(rest) => (true, rest),
        None => (false, raw),
    };
    let name = name.strip_prefix("Float.").or_else(|| name.strip_prefix("Double.")).unwrap_or(name);
    let value = match name {
        "NaN" | "nan" => f32::NAN,
        "POSITIVE_INFINITY" | "Infinity" | "inf" => f32::INFINITY,
        "NEGATIVE_INFINITY" | "-Infinity" | "-inf" => f32::NEG_INFINITY,
        _ => return None,
    };
    Some(if negative { -value } else { value })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_relative_jbmc_path_is_made_absolute_and_a_bare_name_is_left_to_path() {
        // JBMC runs in the work directory, where `bin/jbmc` given from the current directory is not found.
        let here = std::env::current_dir().unwrap();
        assert_eq!(executable("jbmc"), "jbmc");
        assert_eq!(executable("/usr/bin/jbmc"), "/usr/bin/jbmc");
        assert_eq!(PathBuf::from(executable("bin/jbmc")), here.join("bin/jbmc"));
        assert_eq!(PathBuf::from(executable("./jbmc")), here.join("./jbmc"));
    }

    #[test]
    fn a_missing_command_has_no_fallback_outside_the_search_path() {
        let dir = tempfile::tempdir().unwrap();
        let bin = dir.path().join("bin");
        std::fs::create_dir(&bin).unwrap();
        let file = dir.path().join("jbmc");
        std::fs::write(&file, b"stand-in").unwrap();
        assert_eq!(executable_path("jbmc", None), None);
        assert_eq!(executable_path("jbmc", Some(bin.into_os_string())), None);
        assert_eq!(executable_path("jbmc", Some(dir.path().into())), Some(file.clone()));
        assert_eq!(executable_path(file.to_str().unwrap(), None), Some(file));
    }

    #[test]
    fn cadicals_version_is_read_from_its_signature_in_a_binary() {
        crate::tool_tier!();
        // As JBMC 6.11.0's executable holds it, among CaDiCaL's source file names.
        let binary = b"\x7fELF\x02\x01cadical-src/src/solver.cpp\0xcadical-9.9\0cadical-3.0.0\0cadical-src/src/external.cpp\0";
        assert_eq!(cadical_signature(binary), Some("3.0.0".into()));
        assert_eq!(cadical_signature(b"\x7fELF\x02\x01cadical-src/src/solver.cpp\0xcadical-9.9\0"), None, "a file name, or the tail of another string");
        assert_eq!(cadical_signature(b"\x7fELF minisat\0"), None);
        assert!(is_compiled(binary) && !is_compiled(b"#!/bin/sh\nexec jbmc \"$@\"\n"));
    }

    #[cfg(unix)]
    #[test]
    fn jbmcs_solver_is_recorded_with_its_version_and_the_options_every_run_passes() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        let path = |name: &str| dir.path().join(name).to_string_lossy().into_owned();
        std::fs::write(dir.path().join("with"), b"\x7fELF\x02\x01\0cadical-3.0.0\0").unwrap();
        std::fs::write(dir.path().join("without"), b"\x7fELF\x02\x01\0minisat\0").unwrap();
        std::fs::write(dir.path().join("script"), b"#!/bin/sh\nexec /usr/bin/jbmc \"$@\"\n").unwrap();

        let with = sat(&path("with"), Some("cadical"), false);
        assert_eq!((with.solver.as_str(), with.version.as_deref()), ("CaDiCaL", Some("3.0.0")));
        assert!(with.source.starts_with("linked into JBMC ("), "{with:?}");
        let standing = ["--trace", "--throw-runtime-exceptions", "--unwinding-assertions", "--json-ui", "--timestamp", "monotonic", "--no-refine-strings", "--sat-solver", "cadical"];
        assert_eq!(with.configuration, standing);
        // The command passes the same options, besides the program, its bounds and its input interval.
        let run = JbmcRun {
            executable: path("with"),
            class: "H".into(),
            function: "check".into(),
            classpath: Vec::new(),
            unwind: 16,
            timeout: Duration::from_secs(1),
            stage: Some("[0:20]".into()),
            refine_strings: false,
            sat_solver: Some("cadical".into()),
            log: dir.path().join("jbmc.log"),
            extra_args: vec!["--max-nondet-array-length".into(), "8".into()],
            tells_exceptions: true,
        };
        let cmd = command(&run);
        assert!(cmd.windows(standing.len()).any(|w| w == standing), "{cmd:?}");
        assert!(cmd.ends_with(&["--java-assume-inputs-interval", "[0:20]", "--max-nondet-array-length", "8"].map(String::from)), "{cmd:?}");

        // An executable without CaDiCaL answers "unknown solver", and the runs fall back to JBMC's default.
        let without = sat(&path("without"), Some("cadical"), false);
        assert_eq!((without.solver.as_str(), without.version.as_deref()), (DEFAULT_SOLVER, None));
        assert!(!without.configuration.contains(&"--sat-solver".to_string()) && without.source.contains("fell back"), "{without:?}");
        // A script standing in for JBMC says nothing of what it runs: the solver asked for, with no version.
        let script = sat(&path("script"), Some("cadical"), true);
        assert_eq!((script.solver.as_str(), script.version.as_deref()), ("CaDiCaL", None));
        assert!(!script.configuration.contains(&"--no-refine-strings".to_string()) && script.source.contains("could not be read"), "{script:?}");
        assert_eq!(sat(&path("with"), None, false).solver, DEFAULT_SOLVER);
    }

    /// What JBMC 6.11.0 prints under `--json-ui`, in the shape `report_util.cpp` and `json_goto_trace.cpp` give it:
    /// the program, messages, the results, and the overall status.
    fn json_run(results: &str, status: Option<&str>) -> String {
        let status = status.map(|s| format!(",\n  {{\n    \"messageText\": \"VERIFICATION {}\",\n    \"messageType\": \"STATUS-MESSAGE\"\n  }},\n  {{\n    \"cProverStatus\": \"{s}\"\n  }}", s.to_ascii_uppercase())).unwrap_or_default();
        format!("[\n  {{\n    \"program\": \"JBMC 6.11.0 (cbmc-6.11.0)\"\n  }},\n  {{\n    \"messageText\": \"JBMC version 6.11.0 (cbmc-6.11.0) 64-bit arm64 linux\",\n    \"messageType\": \"STATUS-MESSAGE\"\n  }},\n  {{\n    \"result\": [{results}]\n  }}{status}\n]\n")
    }

    fn property(id: &str, status: &str, trace: Option<&str>) -> String {
        let trace = trace.map(|t| format!(", \"trace\": [{t}]")).unwrap_or_default();
        format!("{{\"description\": \"assertion\", \"property\": \"{id}\", \"sourceLocation\": {{\"file\": \"H.java\", \"line\": \"1\"}}, \"status\": \"{status}\"{trace}}}")
    }

    fn int(width: u32, ty: &str, value: i128) -> String {
        let bits: String = (0..width).rev().map(|i| if (value >> i) & 1 == 1 { '1' } else { '0' }).collect();
        format!("{{\"binary\": \"{bits}\", \"data\": \"{value}\", \"name\": \"integer\", \"type\": \"{ty}\", \"width\": {width}}}")
    }

    fn input(id: &str, value: &str) -> String {
        format!("{{\"hidden\": false, \"inputID\": \"{id}\", \"internal\": false, \"mode\": \"java\", \"stepType\": \"input\", \"thread\": 0, \"values\": [{value}]}}")
    }

    fn assign(lhs: &str, value: &str) -> String {
        format!("{{\"assignmentType\": \"variable\", \"hidden\": false, \"internal\": false, \"lhs\": \"{lhs}\", \"mode\": \"java\", \"stepType\": \"assignment\", \"thread\": 0, \"value\": {value}}}")
    }

    #[test]
    fn reads_the_json_jbmc_prints() {
        let id = "java::EquivalenceHarness.check:(JI)V.assertion.1";
        let proved = json_run(&[property(id, "SUCCESS", None), property("java::EquivalenceHarness.check:(JI)V.unwind.0", "SUCCESS", None)].join(", "), Some("success"));
        let r = parse_json(&proved, "EquivalenceHarness", "check", 16, None);
        assert_eq!((r.verdict, r.ending, r.properties, r.version.as_str()), (Verdict::Verified, Ending::Verified, 2, "JBMC 6.11.0"));

        // The inputs by slot, from their bits: a long in slot 0 puts the int in slot 2.
        let trace = [input("arg0a", &int(64, "long", 17)), input("arg2a", &int(32, "int", -6)), format!("{{\"stepType\": \"failure\", \"property\": \"{id}\", \"reason\": \"assertion\"}}")].join(", ");
        let refuted = json_run(&[property(id, "FAILURE", Some(&trace)), property("java::EquivalenceHarness.check:(JI)V.null-pointer-exception.1", "SUCCESS", None)].join(", "), Some("failure"));
        let r = parse_json(&refuted, "EquivalenceHarness", "check", 16, Some("[0:20]".into()));
        assert_eq!((r.verdict, r.ending, r.stage.as_deref()), (Verdict::Violation, Ending::Counterexample, Some("[0:20]")));
        assert_eq!(r.inputs(&[Type::Long, Type::Int]).unwrap(), vec![Value::Long(17), Value::Int(-6)]);

        // A solver that gives up leaves every property as ERROR, none of them failed.
        let gave_up = json_run(&property(id, "ERROR", None), Some("error"));
        let r = parse_json(&gave_up, "EquivalenceHarness", "check", 16, None);
        assert_eq!((r.verdict, r.ending), (Verdict::Unverifiable, Ending::SolverFailure));
        assert!(r.problem.as_deref().unwrap().contains("VERIFICATION ERROR"), "{:?}", r.problem);
        let unknown = json_run(&property(id, "UNKNOWN", None), Some("inconclusive"));
        assert_eq!(parse_json(&unknown, "EquivalenceHarness", "check", 16, None).ending, Ending::SolverFailure);

        // Results with no status after them, and an array cut off, are no verdict either.
        let cut = json_run(&property(id, "SUCCESS", None), None);
        let r = parse_json(cut.trim_end().trim_end_matches(']'), "EquivalenceHarness", "check", 16, None);
        assert_eq!((r.verdict, r.ending), (Verdict::Unverifiable, Ending::Unreadable));
        let r = parse_json(&proved[..proved.len() / 2], "EquivalenceHarness", "check", 16, None);
        assert_eq!((r.verdict, r.ending), (Verdict::Unverifiable, Ending::Unreadable));
        assert_eq!(parse_json("", "EquivalenceHarness", "check", 16, None).ending, Ending::Unreadable);

        let unwound = json_run(&[property(id, "SUCCESS", None), property("java::EquivalenceHarness.check:(JI)V.unwind.0", "FAILURE", Some(""))].join(", "), Some("failure"));
        let r = parse_json(&unwound, "EquivalenceHarness", "check", 16, None);
        assert_eq!((r.verdict, r.ending), (Verdict::Unverifiable, Ending::UnwindingFailure));
        assert!(r.problem.unwrap().contains("not fully unwound with --unwind 16"));

        let other = json_run(&property("java::Lib.f:()V.array-index-out-of-bounds.1", "FAILURE", Some("")), Some("failure"));
        let r = parse_json(&other, "EquivalenceHarness", "check", 16, None);
        assert_eq!((r.verdict, r.ending), (Verdict::Unverifiable, Ending::OtherFailure));

        // A missing class path entry would otherwise look like a counterexample.
        let unreadable = refuted.replacen("  {\n    \"result\"", "  {\n    \"messageText\": \"failed to access directory 'build/main'\",\n    \"messageType\": \"WARNING\"\n  },\n  {\n    \"result\"", 1);
        let r = parse_json(&unreadable, "EquivalenceHarness", "check", 16, None);
        assert_eq!((r.verdict, r.ending), (Verdict::Unverifiable, Ending::UnsupportedInput));
        assert_eq!(r.problem.as_deref(), Some("JBMC could not read the class path entry build/main"));

        // An error before any result: JBMC did not take the program.
        let refused = "[\n  {\n    \"program\": \"JBMC 6.11.0 (cbmc-6.11.0)\"\n  },\n  {\n    \"messageText\": \"the program has no entry point\",\n    \"messageType\": \"ERROR\"\n  }\n]\n";
        let r = parse_json(refused, "EquivalenceHarness", "check", 16, None);
        assert_eq!((r.verdict, r.ending), (Verdict::Unverifiable, Ending::UnsupportedInput));
        assert_eq!(r.problem.as_deref(), Some("JBMC refused the program: the program has no entry point"));

        // Text around the array (a note before it, a timeout's line after it) is not read as part of it.
        let noted = format!("note: unknown solver 'cadical'; running again with JBMC's default solver\n{proved}\nError: jbmc did not finish within 3 s\n");
        assert_eq!(parse_json(&noted, "EquivalenceHarness", "check", 16, None).ending, Ending::Verified);
    }

    #[test]
    fn reads_array_inputs_and_their_elements_from_json() {
        let id = "java::PropertyHarness.check:([B[CZ)V.assertion.1";
        let pointer = |data: &str| format!("{{\"data\": \"{data}\", \"name\": \"pointer\", \"type\": \"struct java::array[byte] *\"}}");
        let array = |values: &[String]| format!("{{\"elements\": [{}], \"name\": \"array\"}}", values.iter().enumerate().map(|(i, v)| format!("{{\"index\": {i}, \"value\": {v}}}")).collect::<Vec<_>>().join(", "));
        let trace = [
            assign("dynamic_object.length", &int(32, "int", 0)),
            assign("dynamic_object.data", &pointer("null")),
            assign("dynamic_object.length", &int(32, "int", 3)),
            assign("dynamic_object$0", &array(&[int(8, "byte", 0), int(8, "byte", 0), int(8, "byte", 0)])),
            assign("dynamic_object$0", &array(&[int(8, "byte", -128), int(8, "byte", 2), int(8, "byte", 0)])),
            assign("dynamic_object$0[2L]", &int(8, "byte", 127)),
            assign("dynamic_object.data", &pointer("dynamic_object$0")),
            input("arg0a", &pointer("dynamic_object")),
            assign("dynamic_object$1.length", &int(32, "int", 1)),
            assign("dynamic_object$1.data", &pointer("&dynamic_object$2")),
            assign("dynamic_object$2[0L]", &int(16, "const char", 0xfffe)),
            input("arg1a", &pointer("dynamic_object$1")),
            input("arg2z", "{\"binary\": \"1\", \"data\": true, \"name\": \"boolean\"}"),
            // A store after the input is the method's, not the input.
            assign("dynamic_object$0[1L]", &int(8, "byte", 7)),
        ]
        .join(", ");
        let out = json_run(&property(id, "FAILURE", Some(&trace)), Some("failure"));
        let r = parse_json(&out, "PropertyHarness", "check", 16, None);
        assert_eq!((r.verdict, r.ending), (Verdict::Violation, Ending::Counterexample));
        let args = r.arguments(&[Type::Array(Box::new(Type::Byte)), Type::Array(Box::new(Type::Char)), Type::Boolean]).unwrap();
        assert_eq!(
            args,
            vec![
                Argument::Array(vec![Value::Int(-128), Value::Int(2), Value::Int(127)]),
                Argument::Array(vec![Value::Int(0xfffe)]),
                Argument::Scalar(Value::Int(1)),
            ]
        );

        let null = json_run(&property(id, "FAILURE", Some(&[input("arg0a", &pointer("null")), input("arg1a", &pointer("null"))].join(", "))), Some("failure"));
        let r = parse_json(&null, "PropertyHarness", "check", 16, None);
        assert_eq!(r.arguments(&[Type::Array(Box::new(Type::Byte)), Type::Array(Box::new(Type::Char))]).unwrap(), vec![Argument::Null, Argument::Null]);

        // A floating-point input from its IEEE 754 bits: 1.5f, and a double NaN.
        let float = |width: u32, bits: u64| format!("{{\"binary\": \"{bits:0w$b}\", \"data\": \"x\", \"name\": \"float\", \"type\": \"t\", \"width\": {width}}}", w = width as usize);
        let fp = json_run(&property("java::PropertyHarness.check:(FD)V.assertion.1", "FAILURE", Some(&[input("arg0f", &float(32, 0x3fc0_0000)), input("arg1d", &float(64, 0x7ff8_0000_0000_0000))].join(", "))), Some("failure"));
        let r = parse_json(&fp, "PropertyHarness", "check", 16, None);
        let values = r.inputs(&[Type::Float, Type::Double]).unwrap();
        assert_eq!(values[0], Value::Float(1.5));
        assert!(matches!(values[1], Value::Double(d) if d.is_nan()));
    }

    #[test]
    fn parses_the_values_jbmc_prints() {
        assert_eq!(parse_value(&Type::Char, "'a'").unwrap(), Value::Int(97));
        assert_eq!(parse_value(&Type::Char, "'\\u0000'").unwrap(), Value::Int(0));
        assert_eq!(parse_value(&Type::Char, "'\\u07ff'").unwrap(), Value::Int(0x7ff));
        assert_eq!(parse_value(&Type::Char, "'\\n'").unwrap(), Value::Int(10));
        assert_eq!(parse_value(&Type::Char, "'\\\\'").unwrap(), Value::Int(92));
        assert_eq!(parse_value(&Type::Char, "65").unwrap(), Value::Int(65));
        assert_eq!(parse_value(&Type::Char, "'\\b'").unwrap(), Value::Int(8));
        assert_eq!(parse_value(&Type::Byte, "(byte)-128").unwrap(), Value::Int(-128), "an array element carries a cast");
        assert_eq!(parse_value(&Type::Short, "(short)7").unwrap(), Value::Int(7));
        assert!(matches!(parse_value(&Type::Float, "Float.NaN").unwrap(), Value::Float(f) if f.is_nan()));
        assert!(matches!(parse_value(&Type::Float, "-Float.POSITIVE_INFINITY").unwrap(), Value::Float(f) if f == f32::NEG_INFINITY));
        assert!(matches!(parse_value(&Type::Double, "Double.NaN").unwrap(), Value::Double(f) if f.is_nan()));
        assert_eq!(parse_value(&Type::Float, "1.5f").unwrap(), Value::Float(1.5));
        assert_eq!(parse_value(&Type::Double, "-0.0").unwrap(), Value::Double(-0.0));
        assert!(parse_value(&Type::Float, "Float.MAX").is_err());
    }

    #[test]
    fn class_path_entries_are_made_absolute() {
        let run = JbmcRun {
            executable: "jbmc".into(),
            class: "PropertyHarness".into(),
            function: "check".into(),
            classpath: vec![PathBuf::from("build/main"), PathBuf::from("/tmp/work/harness")],
            unwind: 16,
            timeout: Duration::from_secs(1),
            stage: None,
            refine_strings: false,
            sat_solver: Some("cadical".into()),
            log: PathBuf::from("/tmp/work/jbmc.log"),
            extra_args: Vec::new(),
            tells_exceptions: true,
        };
        let cmd = command(&run);
        let classpath = &cmd[cmd.iter().position(|a| a == "--classpath").unwrap() + 1];
        assert!(classpath.starts_with('/'), "{classpath}");
        assert!(classpath.contains("/build/main") && classpath.ends_with("/tmp/work/harness"), "{classpath}");
        assert!(cmd.contains(&"--no-refine-strings".to_string()), "the string solver is off unless asked for");
        let mut refined = run.clone();
        refined.refine_strings = true;
        assert!(!command(&refined).contains(&"--no-refine-strings".to_string()));
        assert!(cmd.windows(2).any(|w| w == ["--sat-solver", "cadical"]));
        let mut plain = run.clone();
        plain.sat_solver = None;
        assert!(!command(&plain).contains(&"--sat-solver".to_string()));
    }

    /// A run of a stand-in for JBMC, whose body follows the answer to `--version`. `$PROVED` in the body prints what
    /// JBMC prints under `--json-ui` for a proof of three properties.
    #[cfg(unix)]
    fn stand_in(dir: &Path, name: &str, body: &str) -> JbmcResult {
        let ok = (1..=3).map(|n| property(&format!("java::PropertyHarness.check:(I)V.assertion.{n}"), "SUCCESS", None)).collect::<Vec<_>>().join(", ");
        std::fs::write(dir.join("proved.json"), json_run(&ok, Some("success"))).unwrap();
        let executable = dir.join(name);
        let body = body.replace("$PROVED", &format!("cat '{}'", dir.join("proved.json").display()));
        crate::test_tier::program(&executable, &format!("#!/bin/sh\n[ \"$1\" = --version ] && exit 0\n{body}\n"));
        let request = request(&executable);
        run_checking(&request, None, request.timeout, &request.class, &request.function, Some(256)).unwrap()
    }

    /// A run of this executable, its log beside it.
    fn request(executable: &Path) -> JbmcRun {
        JbmcRun {
            executable: executable.to_string_lossy().into_owned(),
            class: "PropertyHarness".into(),
            function: "check".into(),
            classpath: Vec::new(),
            unwind: 16,
            timeout: Duration::from_secs(30),
            stage: None,
            refine_strings: false,
            sat_solver: Some("cadical".into()),
            log: executable.with_extension("log"),
            extra_args: Vec::new(),
            tells_exceptions: true,
        }
    }

    #[test]
    fn a_jbmc_that_is_not_there_is_not_installed() {
        crate::tool_tier!();
        let missing = tempfile::tempdir().unwrap().path().join("jbmc").display().to_string();
        assert_eq!(available(&missing).unwrap_err().0, format!("jbmc is not installed ({missing} not found)"));
    }

    #[cfg(unix)]
    #[test]
    fn a_jbmc_the_system_cannot_start_is_named_with_its_error() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        let (plain, orphan) = (dir.path().join("plain"), dir.path().join("orphan"));
        std::fs::write(&plain, "not a program\n").unwrap();
        crate::test_tier::program(&orphan, "#!/no/such/interpreter\n");
        for (file, error) in [(plain, "Permission denied (os error 13)"), (orphan, "No such file or directory (os error 2)")] {
            let file = file.display().to_string();
            assert_eq!(available(&file).unwrap_err().0, format!("jbmc could not be started ({file}: {error})"));
        }
    }

    #[cfg(unix)]
    #[test]
    fn a_jbmc_whose_version_fails_says_how_it_ended_and_the_run_and_the_preflight_repeat_it() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        for (name, body, how) in [
            ("exits", "echo starting; echo 'libz3.so: cannot open' >&2; exit 127", "exit status: 127): libz3.so: cannot open"),
            ("killed", "echo starting; kill -9 $$", "signal: 9 (SIGKILL)): starting"),
        ] {
            let executable = dir.path().join(name);
            crate::test_tier::program(&executable, &format!("#!/bin/sh\n{body}\n"));
            let run = request(&executable);
            let why = format!("jbmc --version failed ({}, {how}", run.executable);
            let result = run_with(&run, None, run.timeout).unwrap();
            assert_eq!((result.verdict, result.ending, result.problem), (Verdict::Unverifiable, Ending::Unavailable, Some(why.clone())));
            assert_eq!(crate::jbmc_gaps::preflight(&run, run.timeout).unwrap().problem, Some(why));
        }
    }

    /// A run of a stand-in for JBMC that knows the three ways the second attempt calls it (crate::congruence): asked
    /// for the formula (`--outfile`) it writes one with two products; given a solver (`--external-smt2-solver`) it
    /// asks it and prints `$ON_UNSAT`'s output if the answer is `unsat`, `$OTHERWISE`'s if not; and as itself it
    /// notes that it started and runs `sat_run`. The stand-in for Z3 answers `unsat` to a file with the lemmas.
    #[cfg(unix)]
    fn held(dir: &Path, sat_run: &str, z3_answer: Option<&str>, formula: &str) -> JbmcResult {
        let ok = property("java::PropertyHarness.check:(I)V.assertion.1", "SUCCESS", None);
        let failed = property("java::PropertyHarness.check:(I)V.assertion.1", "FAILURE", Some("[]"));
        std::fs::write(dir.join("proved.json"), json_run(&ok, Some("success"))).unwrap();
        std::fs::write(dir.join("refuted.json"), json_run(&failed, Some("failure"))).unwrap();
        std::fs::write(dir.join("formula"), formula).unwrap();
        let d = dir.display();
        let jbmc = format!(
            "#!/bin/sh\n[ \"$1\" = --version ] && exit 0\nout=; ext=\nwhile [ $# -gt 0 ]; do case \"$1\" in --outfile) out=$2; shift;; --external-smt2-solver) ext=$2; shift;; --trace) echo trace >> '{d}/traced';; esac; shift; done\n\
             if [ -n \"$out\" ]; then cat '{d}/formula' > \"$out\"; exit 0; fi\n\
             if [ -n \"$ext\" ]; then cp '{d}/formula' '{d}/problem'; if [ \"$(\"$ext\" -smt2 '{d}/problem')\" = unsat ]; then cat '{d}/proved.json'; else cat '{d}/refuted.json'; fi; exit 0; fi\n\
             echo started >> '{d}/starts'\n{sat_run}\n"
        );
        let z3 = format!("#!/bin/sh\n[ \"$1\" = --version ] && {{ echo 'Z3 version 9.9.9 - 64 bit'; exit 0; }}\nfor f; do :; done\ngrep -q 'multiplication congruence lemma' \"$f\" && echo {} || echo unknown\n", z3_answer.unwrap_or("unknown"));
        for (name, body) in [("jbmc", jbmc), ("z3", z3)] {
            crate::test_tier::program(&dir.join(name), &body);
        }
        let run = JbmcRun {
            executable: dir.join("jbmc").to_string_lossy().into_owned(),
            class: "PropertyHarness".into(),
            function: "check".into(),
            classpath: Vec::new(),
            unwind: 16,
            timeout: Duration::from_secs(20), // so the attempt has 2 s
            stage: None,
            refine_strings: false,
            sat_solver: Some("cadical".into()),
            log: dir.join("run.log"),
            extra_args: Vec::new(),
            tells_exceptions: true,
        };
        run_with(&run, z3_answer.map(|_| dir.join("z3")).as_deref(), Duration::from_secs(1)).unwrap()
    }

    #[cfg(unix)]
    const TWO_PRODUCTS: &str = "(declare-fun a () (_ BitVec 32))\n(declare-fun b () (_ BitVec 32))\n(assert (not (= (bvmul a b) (bvmul b a))))\n(check-sat)\n";

    // guards: esc-09691bc3fc4f450bb0b4eff0fd9b6df0
    #[cfg(unix)]
    #[test]
    fn a_run_without_a_verdict_is_held_while_z3_proves_its_formula_with_the_lemmas() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        let started = std::time::Instant::now();
        let r = held(dir.path(), "exec sleep 60", Some("unsat"), TWO_PRODUCTS);
        assert!(started.elapsed() < Duration::from_secs(15), "the run gave way to the proof: {:?}", started.elapsed());
        assert_eq!((r.verdict, r.ending, r.properties), (Verdict::Verified, Ending::Verified, 1), "{r:?}");
        let record = r.congruence.clone().expect("the proof is the second attempt's");
        assert_eq!((record.products, record.lemmas, record.version.as_deref()), (2, 1, Some("9.9.9")));
        // The run is held after a second, or later where the machine is busy.
        assert!((1.0..=r.seconds).contains(&record.after_seconds) && record.seconds < 10.0, "{record:?}");
        assert_eq!(r.version, "JBMC 6.11.0, its formula decided by Z3 9.9.9 with 1 multiplication congruence lemma(s)");
        // The evidence names Z3 and what it was given, not the SAT solver JBMC was asked for.
        let sat = sat_of(Some(&r), "jbmc", Some("cadical"), false);
        assert_eq!((sat.solver.as_str(), solver_of(Some(&r), Some("cadical"))), ("Z3", Some("z3")));
        assert!(sat.configuration.contains(&"--z3".to_string()) && !sat.configuration.contains(&"--trace".to_string()) && !sat.configuration.contains(&"cadical".to_string()), "{sat:?}");
        let log = std::fs::read_to_string(&r.log).unwrap();
        let note = format!("note: no verdict from JBMC's solver after {:.0} s; its formula with multiplication congruence lemmas on Z3 (", record.after_seconds);
        assert!(log.starts_with(&note) && log.contains("): proved, with 1 lemma(s) over 2 product(s)"), "{log}");
        // What Z3 was given is the formula as JBMC wrote it and one lemma, kept beside the log; no trace was asked of an SMT run.
        let kept = std::fs::read_to_string(dir.path().join("run.congruence/formula-with-lemmas.smt2")).unwrap();
        assert_eq!(kept.lines().filter(|l| !l.contains("congruence lemma") && !l.starts_with("(assert (=> ")).map(|l| format!("{l}\n")).collect::<String>(), TWO_PRODUCTS);
        assert_eq!(std::fs::read_to_string(dir.path().join("traced")).unwrap().lines().count(), 1, "only JBMC's own run asks for a trace");
    }

    // guards: esc-09691bc3fc4f450bb0b4eff0fd9b6df0
    #[cfg(unix)]
    #[test]
    fn without_a_proof_from_the_lemmas_the_run_goes_on_from_where_it_was() {
        crate::tool_tier!();
        // Z3 finds the formula satisfiable, and the stand-in for JBMC then reports a failed property: a
        // counterexample is never taken from the second attempt. JBMC's own run, held meanwhile, gives the verdict.
        let dir = tempfile::tempdir().unwrap();
        let r = held(dir.path(), &format!("sleep 3; cat '{}/proved.json'", dir.path().display()), Some("sat"), TWO_PRODUCTS);
        assert_eq!((r.verdict, r.congruence.as_ref(), r.version.as_str()), (Verdict::Verified, None, "JBMC 6.11.0"), "{r:?}");
        assert_eq!(std::fs::read_to_string(dir.path().join("starts")).unwrap(), "started\n", "it was not started again");
        let log = std::fs::read_to_string(&r.log).unwrap();
        // Held after a second, or later where the machine is busy, but not after more than the whole run took.
        let after = log.strip_prefix("note: no verdict from JBMC's solver after ").and_then(|rest| rest.split_once(" s; its formula with "));
        let after: Option<u32> = after.and_then(|(seconds, _)| seconds.parse().ok());
        assert!(after.is_some_and(|after| (1..=r.seconds.ceil() as u32).contains(&after)), "{log}");
        assert!(log.contains("no proof with 1 lemma(s)") && log.contains("JBMC's solver goes on"), "{log}");
        assert_eq!(sat_of(Some(&r), "jbmc", Some("cadical"), false).solver, "CaDiCaL");
        // A formula with one product has nothing to add: the solver is not even asked.
        let dir = tempfile::tempdir().unwrap();
        let one = "(declare-fun a () (_ BitVec 32))\n(assert (= a (bvmul a a)))\n(check-sat)\n";
        let r = held(dir.path(), &format!("sleep 3; cat '{}/proved.json'", dir.path().display()), Some("unsat"), one);
        assert_eq!((r.verdict, r.congruence.as_ref()), (Verdict::Verified, None));
        assert!(std::fs::read_to_string(&r.log).unwrap().contains("nothing to add") && !dir.path().join("problem").exists());
    }

    #[cfg(unix)]
    #[test]
    fn a_run_that_finishes_soon_or_has_no_z3_never_meets_the_second_attempt() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        let r = held(dir.path(), &format!("cat '{}/proved.json'", dir.path().display()), Some("unsat"), TWO_PRODUCTS);
        assert_eq!((r.verdict, r.congruence.as_ref()), (Verdict::Verified, None));
        assert!(!dir.path().join("run.congruence").exists() && !std::fs::read_to_string(&r.log).unwrap().contains("note:"));
        // Without a Z3, a run that takes its time is as it always was.
        let dir = tempfile::tempdir().unwrap();
        let r = held(dir.path(), &format!("sleep 3; cat '{}/proved.json'", dir.path().display()), None, TWO_PRODUCTS);
        assert_eq!((r.verdict, r.congruence.as_ref()), (Verdict::Verified, None));
        assert!(!dir.path().join("run.congruence").exists() && !std::fs::read_to_string(&r.log).unwrap().contains("note:"));
    }

    #[cfg(unix)]
    #[test]
    fn a_run_that_dies_gives_no_verdict_whatever_it_printed() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        let proved = "$PROVED";

        let r = stand_in(dir.path(), "fine", proved);
        assert_eq!(r.verdict, Verdict::Verified, "{:?}", r.problem);

        let r = stand_in(dir.path(), "killed", &format!("{proved}\nkill -9 $$"));
        let log = std::fs::read_to_string(&r.log).unwrap();
        assert!(log.contains("SUCCESS"), "the stand-in must print a proof before the signal: {log}");
        assert_eq!((r.verdict, r.ending), (Verdict::Unverifiable, Ending::Killed), "{:?}: {log}", r.problem);
        assert!(r.problem.as_deref().unwrap_or("").contains("killed before it finished"), "{:?}: {log}", r.problem);

    }

    #[test]
    fn termination_overrides_a_printed_proof_for_each_abnormal_ending() {
        let id = "java::PropertyHarness.check:(I)V.assertion.1";
        let proof = json_run(&property(id, "SUCCESS", None), Some("success"));
        for (diagnostic, ending) in [("Out of memory", Ending::MemoryExhausted), ("SAT checker ran out of memory", Ending::MemoryExhausted),
                                      ("bad_alloc", Ending::MemoryExhausted), (crate::tla::KILLED_BY_SIGNAL, Ending::Killed),
                                      ("did not finish within", Ending::Timeout)] {
            for text in [format!("{diagnostic}\n{proof}"), format!("{proof}\n{diagnostic}")] {
                let mut result = parse_json(&proof, "PropertyHarness", "check", 16, None);
                assert_eq!(result.verdict, Verdict::Verified);
                apply_termination(&mut result, &text, Duration::from_secs(30), Some(256));
                assert_eq!((result.verdict,result.ending),(Verdict::Unverifiable,ending), "{diagnostic}");
            }
        }
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_run_is_limited_and_goes_first_when_memory_runs_out() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        let r = stand_in(dir.path(), "probe", "ulimit -v; cat /proc/self/oom_score_adj; $PROVED");
        let log = std::fs::read_to_string(&r.log).unwrap();
        assert_eq!(r.verdict, Verdict::Verified, "{:?}: {log}", r.problem);
        assert_eq!(log.lines().next(), Some("262144"), "the child sees the requested 256 MiB address-space limit: {log}");
        assert_eq!(log.lines().nth(1), Some("1000"), "{log}");
    }

    #[cfg(unix)]
    #[test]
    fn a_jbmc_without_the_solver_asked_for_is_run_again_with_its_own() {
        crate::tool_tier!();
        let dir = tempfile::tempdir().unwrap();
        let body = "for a in \"$@\"; do [ \"$a\" = --sat-solver ] && { echo \"unknown solver 'cadical'\"; exit 1; }; done; $PROVED";
        let r = stand_in(dir.path(), "minisat-only", body);
        assert_eq!(r.verdict, Verdict::Verified, "{:?}", r.problem);
        let log = std::fs::read_to_string(&r.log).unwrap();
        assert!(log.starts_with("note: unknown solver 'cadical'; running again"), "{log}");
    }

    #[test]
    fn the_limit_is_left_out_when_turned_off() {
        assert_eq!(limited(vec!["jbmc".into()], None), vec!["jbmc".to_string()]);
    }
}
