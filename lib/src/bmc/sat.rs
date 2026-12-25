//! The narrow interface between the own checker and its SAT solver. The engine is three layers, and only the last
//! one knows which solver it is:
//!
//! - **scheduling** ([`super::Engine`]): which queries to ask, with what budget, and what to do with a model the
//!   lemmas show is not real (the probes, the deferred paths, the refinement loop in `solve_until`);
//! - **encoding** ([`super::bits::Blaster`]): word-level operations bit-blasted into clauses, and the inputs' values
//!   read back from a model;
//! - **solving** ([`Sat`]): clauses added, calls made under assumptions with a per-call time limit (and, where the
//!   solver has one, a limit of work), and a model's values read.
//!
//! The encoding hands the solver nothing but clauses and calls, so a transcript of them ([`super::transcript`]) is
//! the whole of what the solver was asked, and another solver that implements [`Sat`] can be put behind the same
//! encoding, or behind a transcript's replay, without the engine changing. [`Cadical`] is the one the engine uses;
//! [`super::bitwuzla::Bitwuzla`], given the same clauses, is the one the solver comparison puts beside it, chosen by
//! the environment variable [`ENV`].
//!
//! A solver may also take the formula as terms ([`Terms`]), the word-level prototype of Phase 6c: the encoding then
//! defines each gate and each word-level operation's bits to it instead of bit-blasting them into clauses, and the
//! scheduling is unchanged. The word-level Bitwuzla solver and its finite-domain front end take terms.

use super::bits::Lit;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct DiagramLimits {
    pub max_inputs: usize,
    pub max_nodes: usize,
    pub max_cache: usize,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct FiniteQueries {
    pub strategy: &'static str,
    pub limits: DiagramLimits,
    pub diagrams: u64,
    pub backing: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub bitwuzla: Option<u64>,
    pub fallback: Option<&'static str>,
    pub fallback_used: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub limit_reached: Option<&'static str>,
}

/// An incremental SAT solver as the engine uses it. Literals are DIMACS numbers: a variable is a positive number,
/// its negation the negative one, and a variable is made by using it.
pub trait Sat {
    fn finite_queries(&self) -> Option<FiniteQueries> { None }
    /// Why the last `solve` call stopped without an answer when the stop is permanent for this solver (for example,
    /// diagram-only execution reaching an input-bit or node limit without a fallback solver), as distinct from a
    /// time or conflict budget expiring.
    fn stop_reason(&self) -> Option<String> { None }
    /// The solver by name and version, as results and transcripts record it: `CaDiCaL 1.9.5 (bundled)`.
    fn signature(&self) -> String;
    /// The solver as a result's evidence records it ([`crate::statement::native_sat`]): its name, version, where it
    /// comes from, and how it is configured.
    fn record(&self) -> crate::statement::Sat;
    /// Adds a clause, kept for every later call.
    fn add_clause(&mut self, lits: &[Lit]);
    /// Gives every later call at most this many seconds, or no limit.
    fn set_limit(&mut self, seconds: Option<f32>);
    /// Gives every later call at most this many conflicts as well, or no such limit: a limit of work, which unlike
    /// the time limit stops a call at the same point on every machine. `false` when the solver has no such limit, and
    /// its calls are then limited by time alone.
    fn set_work_limit(&mut self, conflicts: Option<u64>) -> bool {
        let _ = conflicts;
        false
    }
    /// Deterministic work estimate for scheduling, or zero for solvers limited by time alone.
    fn work(&self) -> u64 {
        0
    }
    /// Whether the clauses and the assumptions together are satisfiable, the assumptions holding for this call
    /// only; `None` when the solver stopped at its limit.
    fn solve(&mut self, assumptions: &[Lit]) -> Option<bool>;
    /// A literal's value in the model of the last call, when it was satisfiable; `None` when the model leaves it
    /// free.
    fn value(&self, lit: Lit) -> Option<bool>;
    /// The largest variable used so far.
    fn variables(&self) -> i32;
    /// A new, empty solver like this one, where the engine may go on with one that holds only what it still asks about
    /// ([`super::bits::Blaster::renew`]). `None` keeps one for the whole run.
    fn fresh(&self) -> Option<Box<dyn Sat>> {
        None
    }
    /// The solver's terms, when it takes the formula as terms rather than as clauses: the encoding then defines
    /// every gate and word-level operation to it ([`Terms`]), and adds clauses only for what is asserted outright.
    /// `None` for a SAT solver, which is given clauses alone.
    fn terms(&mut self) -> Option<&mut dyn Terms> {
        None
    }
}

/// A gate over literals, as a solver that takes terms is given it: the output variable is that function of the
/// inputs, with no clause.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Gate {
    And(Lit, Lit),
    Xor(Lit, Lit),
    /// `if c then a else b`.
    Ite(Lit, Lit, Lit),
}

/// A word-level operation on machine integers, as the JVM does it (the shifts' amounts already masked to the width,
/// and given at the width of the value shifted). A division or remainder by zero, which the JVM throws on before its
/// value matters, is SMT-LIB's: the quotient is all ones for a dividend that isn't negative and one otherwise, and the
/// remainder the dividend.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub enum WordOp {
    Add,
    Sub,
    Mul,
    /// Signed division, truncating toward zero (`idiv`, `ldiv`).
    Div,
    /// Signed remainder, of the dividend's sign (`irem`, `lrem`).
    Rem,
    Shl,
    /// Arithmetic shift right (`ishr`).
    Shr,
    /// Logical shift right (`iushr`).
    Ushr,
    And,
    Or,
    Xor,
    /// `if c then a else b`, with `c` a single bit, the first operand.
    Ite,
    /// Unsigned `a < b`, one bit.
    Ult,
    /// Signed `a < b`, one bit.
    Slt,
    /// `a == b`, one bit.
    Eq,
}

impl WordOp {
    /// Whether the operands may be swapped.
    pub fn commutes(self) -> bool {
        matches!(self, WordOp::Add | WordOp::Mul | WordOp::And | WordOp::Or | WordOp::Xor | WordOp::Eq)
    }

    /// Whether the result is a single bit.
    pub fn compares(self) -> bool {
        matches!(self, WordOp::Ult | WordOp::Slt | WordOp::Eq)
    }
}

/// A solver given the formula as terms: each variable that is not an input is defined, once and before it is used, as
/// a gate over earlier literals or as a bit of a word-level operation over earlier bits. Literals are the ones of
/// [`Sat`].
pub trait Terms {
    /// Defines `out` as `gate`.
    fn gate(&mut self, out: Lit, gate: Gate);
    /// Defines `outs`, least significant first, as the bits of `op` over `operands` (each as bits, least
    /// significant first; [`WordOp::Ite`]'s condition as one bit). A comparison has one output.
    fn word(&mut self, outs: &[Lit], op: WordOp, operands: &[&[Lit]]);
}

/// The environment variable choosing the solver for checks whose options don't: `cadical` (the default),
/// `finite-words` (exact reduced word diagrams without an external solver, stopping unresolved at its configured
/// limits), `cadical-finite` (the same diagrams, reconstructing the full query into bit-blasted CaDiCaL when a
/// diagram limit is reached), `bitwuzla` ([`super::bitwuzla`]), given the engine's clauses, `bitwuzla-words`, given
/// its terms ([`Terms`]), or `bitwuzla-finite` (diagrams backed by Bitwuzla). Diagram strategies take `inputs=N`,
/// `nodes=M` and `cache=K` after a colon; Bitwuzla strategies take Bitwuzla's options (`bitwuzla:preprocess=0`).
/// Like the transcripts' variable, it reaches the checks that the proof drivers, the benchmark or a job run, and
/// the results name the solver it chose, with those options ([`super::solver_signature`]).
pub const ENV: &str = "JVMCONTRACT_SOLVER";

/// The solvers by the names [`ENV`] and `jvmcontract transcript --solver` take.
pub const NAMES: &[&str] = &["cadical", "finite-words", "cadical-finite", "bitwuzla", "bitwuzla-words", "bitwuzla-finite"];

/// What makes a new, empty solver of one kind and configuration.
pub type Maker = std::sync::Arc<dyn Fn() -> Box<dyn Sat> + Send + Sync>;

/// The maker of the solver `name` names (`cadical`, `finite-words`, `cadical-finite`, `bitwuzla`, `bitwuzla-words`,
/// `bitwuzla-finite`, with any colon-separated options), once it is known to work here.
pub fn named(name: &str) -> Result<Maker, crate::Error> {
    let (base, options) = match name.split_once(':') {
        Some((base, options)) => (base, Some(options)),
        None => (name, None),
    };
    match base {
        "cadical" if options.is_none() => Ok(std::sync::Arc::new(cadical)),
        "cadical" => Err(crate::Error::new(format!("{ENV}: the bundled CaDiCaL takes no options here ({name:?})"))),
        "finite-words" => {
            let limits = super::finite_words::parse_limits(base, options)?;
            Ok(std::sync::Arc::new(move || Box::new(super::finite_words::Solver::diagram_only(limits))))
        }
        "cadical-finite" => {
            let limits = super::finite_words::parse_limits(base, options)?;
            Ok(std::sync::Arc::new(move || Box::new(super::finite_words::Solver::with_cadical(limits))))
        }
        "bitwuzla" | "bitwuzla-words" | "bitwuzla-finite" => {
            let words = base != "bitwuzla";
            let finite = base == "bitwuzla-finite";
            let (limits, rest) = if finite {
                let (l, r) = super::finite_words::split_limits(base, options)?;
                (l, r)
            } else {
                (super::finite_words::DiagramLimits::default(), options.unwrap_or("").to_string())
            };
            let mut settings = super::bitwuzla::settings(&rest)?;
            if base == "bitwuzla-words" && !settings.iter().any(|s| s.name == "preprocess") {
                settings.extend(super::bitwuzla::settings("preprocess=0")?);
            }
            super::bitwuzla::Bitwuzla::configured(&settings, words)?;
            Ok(std::sync::Arc::new(move || {
                let solver = super::bitwuzla::boxed_configured(&settings, words);
                if finite { Box::new(super::finite_words::Solver::with_bitwuzla(solver, limits)) } else { solver }
            }))
        }
        _ => Err(crate::Error::new(format!("{ENV}: no solver called {name:?} (the solvers are {})", NAMES.join(", ")))),
    }
}

static CONFIGURED: std::sync::OnceLock<Result<Maker, String>> = std::sync::OnceLock::new();

/// The solver [`ENV`] chooses, read once per process; CaDiCaL when it is unset or empty.
pub fn configuration() -> Result<Maker, crate::Error> {
    let chosen = CONFIGURED.get_or_init(|| match std::env::var(ENV) {
        Ok(name) if !name.is_empty() => named(&name).map_err(|e| e.0),
        _ => Ok(std::sync::Arc::new(cadical)),
    });
    chosen.clone().map_err(crate::Error::new)
}

/// A new, empty solver of the kind [`ENV`] chooses, as [`super::Options::solver`] makes one by default. A check
/// asks for [`configuration`] first, so a choice that doesn't work here is an error, not this panic.
pub fn configured() -> Box<dyn Sat> {
    match configuration() {
        Ok(make) => make(),
        Err(e) => panic!("{}", e.0),
    }
}

/// CaDiCaL enforces a conflict limit internally for each limited call. Its C
/// binding exposes no cumulative conflict statistic. Count deterministic
/// termination polls for search scheduling and charge an interrupted probe
/// at least its entire allocation. Neither estimate decides a verdict.
pub struct Cadical {
    solver: cadical::Solver<Watch>,
    limit: Option<u64>,
    work: u64,
}

impl Cadical {
    pub fn new() -> Cadical {
        let mut solver = cadical::Solver::new();
        solver.set_callbacks(Some(Watch::default()));
        Cadical { solver, limit: None, work: 0 }
    }
}

#[derive(Default)]
pub struct Watch {
    timeout: Option<f32>,
    started: Option<std::time::Instant>,
    polls: u64,
}

impl cadical::Callbacks for Watch {
    fn started(&mut self) {
        self.started = self.timeout.map(|_| std::time::Instant::now());
        self.polls = 0;
    }

    fn terminate(&mut self) -> bool {
        self.polls += 1;
        // Always check the first poll, including an already spent deadline.
        if (self.polls - 1) % 32 != 0 { return false; }
        match (self.timeout, self.started) {
            (Some(timeout), Some(started)) => started.elapsed().as_secs_f32() >= timeout,
            _ => false,
        }
    }

    fn max_length(&self) -> i32 { 0 }
}

/// A new, empty CaDiCaL instance.
pub fn cadical() -> Box<dyn Sat> {
    Box::new(Cadical::new())
}

impl Default for Cadical {
    fn default() -> Self {
        Self::new()
    }
}

impl std::fmt::Debug for Cadical {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "Cadical({} variables)", self.solver.max_variable())
    }
}

impl Sat for Cadical {
    fn signature(&self) -> String {
        let signature = self.solver.signature();
        match signature.strip_prefix("cadical-") {
            Some(version) => format!("CaDiCaL {version} (bundled)"),
            None => format!("{signature} (bundled)"),
        }
    }

    fn record(&self) -> crate::statement::Sat {
        let signature = self.solver.signature();
        let version = signature.strip_prefix("cadical-").map(str::to_string);
        let source = match crate::statement::locked_version("cadical") {
            Some(v) => format!("bundled by the Rust crate cadical {v}"),
            None => "bundled by the Rust crate cadical".to_string(),
        };
        let configuration = [
            "CaDiCaL's default options",
            "incremental: the clauses a query depends on are added to the ones before it, each query solved under assumptions; a new solver once most of what one holds is of finished paths",
            "the run's deadline through CaDiCaL's terminate callback",
            "native per-call conflict limits, with deterministic termination polls for scheduling",
        ];
        crate::statement::Sat { solver: "CaDiCaL".into(), version: version.or(Some(signature.to_string())), source, configuration: configuration.map(String::from).into() }
    }

    fn add_clause(&mut self, lits: &[Lit]) {
        self.solver.add_clause(lits.iter().copied());
    }

    fn set_limit(&mut self, seconds: Option<f32>) {
        self.solver.get_callbacks().expect("the callbacks are always set").timeout = seconds;
    }

    fn set_work_limit(&mut self, conflicts: Option<u64>) -> bool {
        self.limit = conflicts;
        true
    }

    fn work(&self) -> u64 {
        self.work
    }

    fn solve(&mut self, assumptions: &[Lit]) -> Option<bool> {
        // CaDiCaL resets limits after each solve, including an interrupted one.
        if let Some(limit) = self.limit {
            self.solver.set_limit("conflicts", i32::try_from(limit).unwrap_or(i32::MAX))
                .expect("bundled CaDiCaL supports conflict limits");
        }
        let answer = self.solver.solve_with(assumptions.iter().copied());
        let polls = self.solver.get_callbacks().expect("callbacks installed").polls;
        let charge = if answer.is_none() { polls.max(self.limit.unwrap_or(0)) } else { polls };
        self.work = self.work.saturating_add(charge);
        answer
    }

    fn value(&self, lit: Lit) -> Option<bool> {
        self.solver.value(lit)
    }

    fn variables(&self) -> i32 {
        self.solver.max_variable()
    }

    fn fresh(&self) -> Option<Box<dyn Sat>> {
        Some(cadical())
    }
}

/// A solver for tests: CaDiCaL behind the interface, with every clause, limit and call written down in this thread's
/// [`Logged::take`], to show what crosses the interface and that nothing else does.
#[cfg(test)]
pub struct Logged {
    inner: Cadical,
}

/// What a [`Logged`] solver was given, in order.
#[cfg(test)]
#[derive(Debug, Clone, PartialEq)]
pub enum Event {
    Clause(Vec<Lit>),
    Limit(Option<f32>),
    WorkLimit(Option<u64>),
    Solve(Vec<Lit>, Option<bool>),
}

#[cfg(test)]
thread_local! {
    static LOG: std::cell::RefCell<Vec<Event>> = const { std::cell::RefCell::new(Vec::new()) };
}

#[cfg(test)]
impl Logged {
    /// A new, empty one, as [`super::Options::solver`] makes one; its events go to this thread's log.
    pub fn boxed() -> Box<dyn Sat> {
        Box::new(Logged { inner: Cadical::new() })
    }

    /// This thread's log so far, emptied.
    pub fn take() -> Vec<Event> {
        LOG.with(|l| std::mem::take(&mut *l.borrow_mut()))
    }

    fn log(event: Event) {
        LOG.with(|l| l.borrow_mut().push(event));
    }
}

#[cfg(test)]
impl Sat for Logged {
    fn signature(&self) -> String {
        format!("logged {}", self.inner.signature())
    }

    fn record(&self) -> crate::statement::Sat {
        self.inner.record()
    }

    fn add_clause(&mut self, lits: &[Lit]) {
        Self::log(Event::Clause(lits.to_vec()));
        self.inner.add_clause(lits);
    }

    fn set_limit(&mut self, seconds: Option<f32>) {
        Self::log(Event::Limit(seconds));
        self.inner.set_limit(seconds);
    }

    fn set_work_limit(&mut self, conflicts: Option<u64>) -> bool {
        Self::log(Event::WorkLimit(conflicts));
        self.inner.set_work_limit(conflicts)
    }

    fn work(&self) -> u64 {
        self.inner.work()
    }

    fn solve(&mut self, assumptions: &[Lit]) -> Option<bool> {
        let answer = self.inner.solve(assumptions);
        Self::log(Event::Solve(assumptions.to_vec(), answer));
        answer
    }

    fn value(&self, lit: Lit) -> Option<bool> {
        self.inner.value(lit)
    }

    fn variables(&self) -> i32 {
        self.inner.variables()
    }
}

/// A solver for tests: CaDiCaL, with every call made [`Slow::DELAY`] slower, as on a loaded machine. What it answers
/// is CaDiCaL's, so a check that depends only on the solver's work gives the same outcome on it.
#[cfg(test)]
pub struct Slow {
    inner: Cadical,
}

#[cfg(test)]
impl Slow {
    pub const DELAY: std::time::Duration = std::time::Duration::from_millis(300);

    pub fn boxed() -> Box<dyn Sat> {
        Box::new(Slow { inner: Cadical::new() })
    }
}

#[cfg(test)]
impl Sat for Slow {
    fn signature(&self) -> String {
        format!("slow {}", self.inner.signature())
    }

    fn record(&self) -> crate::statement::Sat {
        self.inner.record()
    }

    fn add_clause(&mut self, lits: &[Lit]) {
        self.inner.add_clause(lits);
    }

    fn set_limit(&mut self, seconds: Option<f32>) {
        self.inner.set_limit(seconds);
    }

    fn set_work_limit(&mut self, conflicts: Option<u64>) -> bool {
        self.inner.set_work_limit(conflicts)
    }

    fn work(&self) -> u64 {
        self.inner.work()
    }

    fn solve(&mut self, assumptions: &[Lit]) -> Option<bool> {
        std::thread::sleep(Self::DELAY);
        self.inner.solve(assumptions)
    }

    fn value(&self, lit: Lit) -> Option<bool> {
        self.inner.value(lit)
    }

    fn variables(&self) -> i32 {
        self.inner.variables()
    }
}

/// A solver for tests: CaDiCaL that gives no answer to a call limited to little work, as if every such question were hard.
#[cfg(test)]
pub struct Brief {
    threshold: u64,
    inner: Cadical,
    work: Option<u64>,
}

#[cfg(test)]
impl Brief {
    pub fn boxed() -> Box<dyn Sat> {
        Box::new(Brief { inner: Cadical::new(), work: None, threshold: 1_000 })
    }

    pub fn no_probes() -> Box<dyn Sat> {
        Box::new(Brief { inner: Cadical::new(), work: None, threshold: u64::MAX })
    }
}

#[cfg(test)]
impl Sat for Brief {
    fn signature(&self) -> String {
        format!("brief {}", self.inner.signature())
    }

    fn record(&self) -> crate::statement::Sat {
        self.inner.record()
    }

    fn add_clause(&mut self, lits: &[Lit]) {
        self.inner.add_clause(lits);
    }

    fn set_limit(&mut self, seconds: Option<f32>) {
        self.inner.set_limit(seconds);
    }

    fn set_work_limit(&mut self, conflicts: Option<u64>) -> bool {
        self.work = conflicts;
        self.inner.set_work_limit(conflicts)
    }

    fn work(&self) -> u64 {
        self.inner.work()
    }

    fn solve(&mut self, assumptions: &[Lit]) -> Option<bool> {
        if self.work.is_some_and(|work| work < self.threshold) { None } else { self.inner.solve(assumptions) }
    }

    fn value(&self, lit: Lit) -> Option<bool> {
        self.inner.value(lit)
    }

    fn variables(&self) -> i32 {
        self.inner.variables()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cadical_names_itself_and_answers_incrementally_under_assumptions() {
        let mut s = Cadical::new();
        assert!(s.signature().starts_with("CaDiCaL 1.9.5"), "{}", s.signature());
        s.add_clause(&[1, 2]);
        s.add_clause(&[-1, 2]);
        assert_eq!(s.solve(&[]), Some(true));
        assert_eq!(s.value(2), Some(true));
        // An assumption holds for its call only.
        assert_eq!(s.solve(&[-2]), Some(false));
        assert_eq!(s.solve(&[1]), Some(true));
        assert_eq!(s.value(1), Some(true));
        s.add_clause(&[-2]);
        assert_eq!(s.solve(&[]), Some(false));
        assert_eq!(s.variables(), 2);
        s.set_limit(Some(10.0));
        assert_eq!(s.solve(&[]), Some(false));
        s.set_limit(None);
        assert_eq!(s.solve(&[]), Some(false));
    }

    /// `pigeons` pigeons in one hole fewer: unsatisfiable, and hard for a SAT solver, which needs many conflicts.
    fn pigeonhole(s: &mut dyn Sat, pigeons: i32) {
        let holes = pigeons - 1;
        let v = |p: i32, h: i32| p * holes + h + 1;
        for p in 0..pigeons {
            s.add_clause(&(0..holes).map(|h| v(p, h)).collect::<Vec<_>>());
        }
        for h in 0..holes {
            for p in 0..pigeons {
                for q in p + 1..pigeons {
                    s.add_clause(&[-v(p, h), -v(q, h)]);
                }
            }
        }
    }

    /// A call limited by conflicts stops after the same work on every run, whatever the machine's speed (VF-010),
    /// and a later call without the limit goes on to the answer.
    #[test]
    fn a_conflict_limit_stops_a_call_at_the_same_work_every_time() {
        let stopped = || {
            let mut s = Cadical::new();
            pigeonhole(&mut s, 8);
            assert!(s.set_work_limit(Some(200)));
            assert_eq!(s.solve(&[]), None, "200 conflicts are not enough for 8 pigeons");
            (s.work(), s)
        };
        let (first, mut s) = stopped();
        // CaDiCaL asks the callback only every so many steps, so the call goes some way past the limit, the same
        // way each time.
        assert!(first >= 200, "{first}");
        for _ in 0..3 {
            assert_eq!(stopped().0, first);
        }
        s.set_work_limit(None);
        assert_eq!(s.solve(&[]), Some(false));
        assert!(s.work() > first);
    }

    #[test]
    fn a_solver_is_named_with_its_options() {
        assert!(named("cadical").unwrap()().signature().starts_with("CaDiCaL 1.9.5"));
        assert!(named("cadical:x=1").err().unwrap().0.contains("takes no options"));
        assert!(named("minisat").err().unwrap().0.contains("the solvers are cadical, finite-words, cadical-finite, bitwuzla"));
        let mut portable = named("finite-words:inputs=12,nodes=4096,cache=2048").unwrap()();
        assert!(portable.signature().starts_with("finite-words "), "{}", portable.signature());
        assert!(portable.signature().contains("inputs<=12, nodes<=4096, cache<=2048"), "{}", portable.signature());
        assert!(portable.terms().is_some());
        let mut fallback = named("cadical-finite:inputs=10").unwrap()();
        assert!(fallback.signature().starts_with("cadical-finite "), "{}", fallback.signature());
        assert!(fallback.signature().contains("inputs<=10"), "{}", fallback.signature());
        assert!(fallback.terms().is_some());
        assert!(named("finite-words:unknown=1").is_err());
        assert!(named("finite-words:nodes=1").is_err());
        assert!(named("finite-words:inputs=65").is_err());
        if super::super::bitwuzla::available().is_err() {
            eprintln!("skipped: Bitwuzla isn't installed");
            return;
        }
        assert!(named("bitwuzla").unwrap()().signature().contains("produce-models, otherwise defaults"));
        let make = named("bitwuzla:preprocess=0").unwrap();
        assert!(make().signature().contains("produce-models, preprocess=0, otherwise defaults"), "{}", make().signature());
        assert!(named("bitwuzla:preprocess=7").err().unwrap().0.contains("from 0 to 1"));
        let mut words = named("bitwuzla-words:preprocess=0").unwrap()();
        assert!(words.signature().contains("the engine's terms") && words.signature().contains("preprocess=0"), "{}", words.signature());
        assert!(words.terms().is_some());
        assert!(named("bitwuzla").unwrap()().terms().is_none());
        assert!(cadical().terms().is_none());
    }
}
