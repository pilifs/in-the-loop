//! A loop that goes round more often than the bound, covered by an invariant the engine finds and proves.
//!
//! Unwinding stops at `--unwind` iterations per entry of a loop, and a path that needs more used to end the run
//! with no verdict. A hash that runs its key schedule `2^cost` times (bcrypt's `crypt_raw`), or a table of 1024
//! words filled two at a time, is beyond any bound, and what a claim needs of such a loop is often little: that it
//! throws nothing and leaves the arrays the length they were. Where a path takes the back edge once more than the
//! bound allows, the engine now looks for an invariant of the loop's further iterations, and goes on from it:
//!
//! 1. **What the loop writes.** One iteration is run from the state the path is in, and then from that state with
//!    everything an iteration wrote set to any value, until an iteration writes nothing else. What is written is
//!    read off the states, not off the code: a local of the loop's frame, a field or a static field that holds a
//!    number, the cells of an array of numbers. An iteration that leaves a reference changed (a local that is live
//!    at the head, a field, a cell), a String builder's content, or a class newly initialized, is not covered, and
//!    the loop stays the unwound loop it was.
//! 2. **What stays true.** Candidates are stated of each number written that is a local, a field, or a cell of an
//!    array of at most [`SMALL_ARRAY`] cells: it is at least, or at most, the constant it is now; its lowest one,
//!    two or three bits are what they are now; it is not negative; it is an index into an array the frame holds
//!    (a local of it, or a field of an object that is one). And of two numbers it is stated that they stay as far
//!    apart as they are, or that one is at most the other ([`Engine::related`]): a wrapper's count and its source's
//!    position, a counter and its limit. A distance or a flag's value that only some inputs have is stated with what
//!    the others have instead ([`excuses`]): the count is the position, or the source has ended. Each holds of the
//!    state the path is in. An iteration is run from the state with what is written set to any value the candidates
//!    allow, and a candidate that the state back at the head may fail is dropped, until none is (Houdini's
//!    algorithm). What is left is an invariant by induction: it holds now, and an iteration from any state it holds
//!    of ends in one it holds of.
//! 3. **Going on.** The path goes on from the head in that state: what is written any value the invariant allows,
//!    everything else as it is. It leaves the loop where the loop's condition lets it, by an exit, a return or an
//!    exception, as any path does, and a path that comes back to the head ends there, since the state it is in is
//!    one the head's state already stands for.
//!
//! The state the path goes on from stands for every state the loop may be in after the bound, and for more: a
//! proof from it is a proof, and a violation found from it may be of a state no run reaches, which is why a
//! witness is run on the method (the interpreter, a JVM) before it is reported, as every witness is. On such a
//! path, and in the iterations run to find an invariant, a read at an index that is no constant, from an array of
//! more than [`LOOSE_CELLS`] cells, is any value, and a write at one leaves every cell any value from then on, as
//! a loop's writes to such an array do ([`Obj::unknown`]): a table looked up by a computed index (a cipher's
//! S-box) is not followed, which is again more states and never fewer.
//!
//! In a pair of versions the state the path goes on from is named by the state it was summarized from
//! ([`ties`]): a summary of the same code from the same state, on the other side or the same, goes on from the same
//! values, where each side's were free bits of its own. Such a summary is not looked for again: what the first
//! wrote and its invariant are taken over ([`Summary`]), where the path's condition holds every literal the first
//! was proved under. And a loop is given its invariant at its entry, without unwinding to the bound, only where
//! this path summarized it since its version began ([`Path::summarized`]), so that both versions do so at the same
//! points.
//!
//! **What is written** leaves out the places of objects nothing reachable holds: an array a method made and
//! dropped is never read or written again, and a loop entered once in each of many calls of its method would
//! otherwise carry every earlier call's arrays into its search ([`reachable`]).
//!
//! **That the loop ends** is shown apart: a local of the frame that an iteration leaves strictly greater, or
//! strictly less, as a signed number, on every way back to the head. Such a loop ends, since the local has
//! finitely many values. Where no local does, the run says so among what it takes for granted
//! ([`Outcome::assumed`]): what was proved then holds of the runs in which the loop ends.

use super::*;
use std::collections::{BTreeSet, HashSet};

/// The most rounds of running an iteration and dropping what it does not keep, before the loop is left unwound.
const MOST_ROUNDS: usize = 24;

/// The most cells of an array whose cells a candidate is stated of, each on its own.
pub(super) const SMALL_ARRAY: usize = 4;

/// How much of the solver's work a question about all the candidates of a state together is given, in conflicts, before
/// each is asked about by itself ([`Engine::failing`]). Most of these questions take a few conflicts. Of the ones that take
/// thousands, the parts mostly take a few.
const TOGETHER: u64 = 500;

/// The least that one of them is given once the others have their answers. A reader's count beside its source's position,
/// which its proof rests on, took 22,000 conflicts in an iteration.
const ALONE: u64 = 100_000;

/// The most numbers a loop writes, and the most it does not write, between which relations are stated. A loop that
/// writes more (a cipher's rounds) has more pairs than an iteration's proof is worth.
const MOST_RELATED: usize = 12;

/// How many ways a broken relation is stated again with an excuse ([`excuses`]).
const MOST_EXCUSES: usize = 6;

/// How many paths have an invariant of one loop looked for on their own, before the ones that get to its head past
/// the bound wait there and are made one ([`Engine::waits`]).
const SEPARATE_SEARCHES: u32 = 1;

/// The fewest cells of an array that a path past a summarized loop does not follow a computed index into.
pub(super) const LOOSE_CELLS: usize = 64;

/// The most iterations a loop's counter is followed for, to say how often the loop goes round ([`Engine::trips`]).
const MOST_TRIPS: u64 = 1 << 24;

/// Hard ceiling on extra concrete execution, per loop entry. A caller that
/// explicitly requests more ordinary unwinding keeps its original bound.
pub(super) const INITIALIZER_EDGES: u32 = 1024;

/// A loop whose unwinding ran out at the bound: a path took its back edge once more than `--unwind` allows. From
/// there the path goes on from an invariant, where one is found, and what the loop writes is then any value the
/// invariant allows, so whatever stops the proof later on such a path (a gap, a witness no run reproduces) may be
/// something no run reaches. The exhausted unwinding is the first stop, and it is named with where the loop is,
/// how often it goes round where its code says so, and the bound that covers it.
#[derive(Debug, Clone, PartialEq, Eq, serde::Serialize)]
pub struct Exhausted {
    /// The loop's class, with dots, and its method.
    pub class: String,
    pub method: String,
    /// The pc of the loop's head, and its source line where the class has line numbers.
    pub pc: u32,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub line: Option<u16>,
    /// The bound the unwinding ran out at (`--unwind`).
    pub unwind: u32,
    /// How often the loop goes round, from its entry to where its counter leaves it, where that is a constant the
    /// checker reads off the code ([`Engine::trips`]): none where the counter's start, step or limit depends on an
    /// input or on what the loop computes, or the loop is of another shape.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub trips: Option<u64>,
    /// The least `--unwind` under which the loop is unwound in full: the back edges those trips take.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub covering_unwind: Option<u32>,
}

impl Exhausted {
    /// The loop as [`Outcome::loops`] names it: `p.C.m at pc N`.
    pub fn name(&self) -> String {
        format!("{}.{} at pc {}", self.class, self.method, self.pc)
    }

    /// `p.C.m (line L, pc N), which goes round 65 times: --unwind 65 covers it`, or that no bound is offered.
    pub fn describe(&self) -> String {
        let at = match self.line {
            Some(line) => format!("{}.{} (line {line}, pc {})", self.class, self.method, self.pc),
            None => format!("{}.{} (pc {})", self.class, self.method, self.pc),
        };
        match (self.trips, self.covering_unwind) {
            (Some(trips), Some(unwind)) => format!("{at}, which goes round {trips} time{}: --unwind {unwind} covers it", if trips == 1 { "" } else { "s" }),
            _ => format!("{at}, for which no bound is offered: how often it goes round is no constant the checker reads off its code (its counter's start, step or limit depends on an input or on what the loop computes, or the loop has another shape)"),
        }
    }
}

/// The exhausted unwindings as a verdict's reason names them: how many, at which bound, and each with what covers it.
pub fn exhausted_text(exhausted: &[Exhausted]) -> String {
    let n = exhausted.len();
    let bound = exhausted.first().map_or(0, |e| e.unwind);
    format!("the unwinding of {n} loop{} was exhausted at --unwind {bound}", if n == 1 { "" } else { "s" })
}

/// The least `--unwind` that covers every exhausted loop, where each has a constant trip count.
pub fn covering_unwind(exhausted: &[Exhausted]) -> Option<u32> {
    exhausted.iter().map(|e| e.covering_unwind).collect::<Option<Vec<u32>>>().and_then(|all| all.into_iter().max())
}

/// What a loop's test compares: its counter (a local one `iinc` of the loop steps), or a number that is the same
/// in every iteration.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Operand {
    Counter(u16, i32),
    Fixed(i32),
}

/// The loop an iteration of which is being run to find its invariant: the depth of its frame, its head and the
/// last instruction that goes back to it (pcs). A path that leaves these has left the loop.
#[derive(Debug, Clone, PartialEq, Eq)]
pub(super) struct Probe {
    depth: usize,
    head: u32,
    last: u32,
}

impl Probe {
    /// Whether the loop is the one of this head in the frame at this depth.
    pub(super) fn is(&self, depth: usize, head: u32) -> bool {
        self.depth == depth && self.head == head
    }

    /// Whether the path is outside the loop.
    pub(super) fn left(&self, path: &Path) -> bool {
        match path.frames.len().cmp(&self.depth) {
            std::cmp::Ordering::Less => true,
            std::cmp::Ordering::Equal => !(self.head..=self.last).contains(&path.frames.last().expect("a frame").pc()),
            std::cmp::Ordering::Greater => false,
        }
    }
}

/// What an iteration writes: a local of the loop's frame, a field of an object (by the object's allocation), a
/// static field, or the cells of an array.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
enum Place {
    Local(usize),
    Field(u64, String),
    Static(String, String),
    Cells(u64),
}

/// One number a candidate is stated of.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
enum Scalar {
    Local(usize),
    Field(u64, String),
    Static(String, String),
    Cell(u64, usize),
}

impl Scalar {
    /// The number a place is, where it is one: an array's cells are many.
    fn of_place(place: &Place) -> Option<Scalar> {
        match place {
            Place::Local(slot) => Some(Scalar::Local(*slot)),
            Place::Field(made, key) => Some(Scalar::Field(*made, key.clone())),
            Place::Static(class, name) => Some(Scalar::Static(class.clone(), name.clone())),
            Place::Cells(_) => None,
        }
    }
}

/// What a candidate says of its number.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
enum Form {
    AtLeast(i64),
    AtMost(i64),
    /// Its lowest bits: how many, and their value.
    Low(usize, i64),
    NonNegative,
    /// Not negative and below the length of the array of this allocation.
    Index(u64),
    /// The other number and this much more: two cursors that move together. Of two ints it is their difference as
    /// an int, which wraps as they do. An int beside a long is taken for the long it widens to.
    Apart(Scalar, i64),
    /// At most, or at least, the other number, signed.
    AtMostOf(Scalar),
    AtLeastOf(Scalar),
    /// The first of its number, or the second of the other one: two counters are level, or the source has ended.
    Either(Box<Form>, Scalar, Box<Form>),
}

impl Form {
    /// Whether it says something of two numbers.
    fn names_another(&self) -> bool {
        matches!(self, Form::Apart(..) | Form::AtMostOf(_) | Form::AtLeastOf(_) | Form::Either(..))
    }

    /// The form with no constant: what a candidate of another state of the same loop has in common with it.
    fn shape(&self) -> Form {
        match self {
            Form::AtLeast(_) => Form::AtLeast(0),
            Form::AtMost(_) => Form::AtMost(0),
            Form::Low(bits, _) => Form::Low(*bits, 0),
            Form::Apart(other, _) => Form::Apart(other.clone(), 0),
            Form::Either(first, other, second) => Form::Either(Box::new(first.shape()), other.clone(), Box::new(second.shape())),
            other => other.clone(),
        }
    }
}

/// What finding a loop's invariant found, kept for the next time the loop is entered in this run (a key schedule's
/// loop, once for each of a hash's rounds): what an iteration wrote, and the candidates an iteration did not keep,
/// each by its number and its form's shape. The next search starts from these and not from nothing, which is one
/// iteration run where it was four or five. Nothing is taken on trust: what is written is found again by running
/// an iteration, and every candidate is checked of the state at hand. A candidate the state at hand did not
/// satisfy is not among them: that is said of the state, not of the loop.
#[derive(Debug, Clone, Default)]
pub(super) struct Known {
    written: BTreeMap<Place, (usize, bool)>,
    failed: BTreeSet<(Scalar, Form)>,
    /// How many searches found one, each from the state of one path.
    times: u32,
}

/// A loop past its bound that the path waits to be given an invariant of ([`Engine::waits`]): its head, where the
/// back edge past the bound came from, and what the loop's record adds to the reason where none is found.
#[derive(Debug, Clone)]
pub(super) struct Due {
    head: u32,
    from: u32,
    offered: String,
}

/// A loop's summary from a state with a key ([`ties`]), in that key's terms: an object by its number in the state,
/// a field and a class by the names a previous version's copy has as its own. A summary of the same code from a
/// state of the same key, on the other side of a pair of versions, is this one: what an iteration writes, the
/// invariant, whether the loop is shown to end, and the path condition it was proved under.
#[derive(Debug, Clone)]
pub(super) struct Summary {
    written: Vec<(Place, (usize, bool))>,
    candidates: Vec<Candidate>,
    ends: bool,
    cond: Vec<Lit>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
struct Candidate {
    of: Scalar,
    form: Form,
    /// Whether it is shown to hold in the state the path is in: by its form, or by the solver.
    shown: bool,
}

impl Candidate {
    /// Whether the two say the same, whatever is shown of them.
    fn says(&self, other: &Candidate) -> bool {
        self.of == other.of && self.form == other.form
    }
}

/// What [`Engine::failing`] found.
enum Failing {
    /// Every input that takes the path has them all.
    Nothing,
    /// This one does not.
    By(Model),
    /// This one got no answer for the work it was given.
    Open(Lit),
}

/// What was found out of the candidates of one state so far ([`Engine::failing`]).
#[derive(Default)]
struct Asked {
    /// Whether they are asked about one by one, and the ones that every input has.
    apart: bool,
    held: HashSet<Lit>,
}

/// One number a relation may name, and what it is in each of the samples at hand ([`Engine::numbers`]).
#[derive(Debug, Clone)]
struct Number {
    of: Scalar,
    /// Whether the loop writes it.
    moves: bool,
    width: usize,
    values: Vec<i64>,
    constant: Option<i64>,
}

impl Number {
    /// How far it is from `other` in the sample `k`: of two ints as an int, which wraps as they do.
    fn from(&self, other: &Number, k: usize) -> i64 {
        let by = self.values[k].wrapping_sub(other.values[k]);
        if self.width == 32 && other.width == 32 { i64::from(by as i32) } else { by }
    }
}

/// What excuses the samples that do not have the relation `form` of the number `of`, where others have it: a flag that
/// is set in each of those, or a number that has met another in each, and neither so in every one of the others. The
/// relation is stated as itself or the excuse: a wrapper goes on counting once its source has ended, so its count is
/// the source's position, or that position is the source's length. To say what a number has met it has to be one the
/// relation names, unless the relation is of a flag: any two numbers are equal in some sample. Only a distance and a
/// flag's one value are weakened this way: they hold or they do not, where a bound that is broken says little of where
/// it stops being true. `None` of it is taken on trust: what is stated here is a candidate like any other.
fn excuses(known: &[Number], of: &Scalar, form: &Form) -> Vec<(Scalar, Form)> {
    let find = |scalar: &Scalar| known.iter().find(|number| number.of == *scalar);
    let Some(x) = find(of) else { return Vec::new() };
    let samples = x.values.len();
    let flag = |number: &Number| number.values.iter().all(|value| matches!(value, 0 | 1));
    let (other, has): (Option<&Scalar>, Vec<bool>) = match form {
        Form::Apart(other, by) => {
            let Some(y) = find(other) else { return Vec::new() };
            (Some(other), (0..samples).map(|k| x.from(y, k) == *by).collect())
        }
        Form::AtMost(0) | Form::AtLeast(1) if flag(x) => (None, x.values.iter().map(|value| (*value == 0) == matches!(form, Form::AtMost(0))).collect()),
        _ => return Vec::new(),
    };
    let (held, broken): (Vec<usize>, Vec<usize>) = (0..samples).partition(|&k| has[k]);
    if held.is_empty() || broken.is_empty() {
        return Vec::new();
    }
    // The likelier first: of two numbers that have met, one is mostly a limit the loop does not write, and a constant
    // is met by chance more often than another number is.
    let mut found: Vec<(u8, Scalar, Form)> = Vec::new();
    for (i, u) in known.iter().enumerate().filter(|(_, u)| u.moves) {
        if other.is_some() && u.of != *of && flag(u) {
            for (set, excuse) in [(1, Form::AtLeast(1)), (0, Form::AtMost(0))] {
                if broken.iter().all(|&k| u.values[k] == set) && held.iter().any(|&k| u.values[k] != set) {
                    found.push((0, u.of.clone(), excuse));
                }
            }
        }
        for v in &known[i + 1..] {
            let named = |scalar: &Scalar| scalar == of || Some(scalar) == other;
            let about = match other {
                Some(_) => named(&u.of) != named(&v.of),
                None => u.of != *of && v.of != *of,
            };
            if !about || !broken.iter().all(|&k| u.values[k] == v.values[k]) {
                continue;
            }
            let rank = if v.moves { 1 } else if v.constant.is_some() { 2 } else { 0 };
            if held.iter().all(|&k| u.values[k] <= v.values[k]) && held.iter().any(|&k| u.values[k] < v.values[k]) {
                found.push((rank, u.of.clone(), Form::AtLeastOf(v.of.clone())));
            } else if held.iter().all(|&k| u.values[k] >= v.values[k]) && held.iter().any(|&k| u.values[k] > v.values[k]) {
                found.push((rank, u.of.clone(), Form::AtMostOf(v.of.clone())));
            }
        }
    }
    found.sort_by_key(|(rank, ..)| *rank);
    found.into_iter().take(MOST_EXCUSES).map(|(_, number, excuse)| (of.clone(), Form::Either(Box::new(form.clone()), number, Box::new(excuse)))).collect()
}

/// Where each object of a path is, by its allocation.
fn by_allocation(path: &Path) -> HashMap<u64, usize> {
    path.objects.iter().enumerate().map(|(i, o)| (o.made, i)).collect()
}

/// The objects of `path` that something it can still read holds, by allocation: whatever a frame's locals or
/// operand stack, a static field or an interned literal reaches through fields, cells of references and the
/// objects one is the same as ([`Obj::same`]). An object outside it is one no instruction reads or writes again,
/// such as the arrays a method made and returned without.
fn reachable(path: &Path) -> HashSet<u64> {
    let mut seen: HashSet<usize> = HashSet::new();
    let mut queue: Vec<usize> = Vec::new();
    let reach = |v: &Val, seen: &mut HashSet<usize>, queue: &mut Vec<usize>| {
        for (_, target) in v.options().unwrap_or_default() {
            if let Some(o) = target.filter(|o| seen.insert(*o)) {
                queue.push(o);
            }
        }
    };
    for frame in &path.frames {
        frame.locals.iter().flatten().chain(&frame.stack).for_each(|v| reach(v, &mut seen, &mut queue));
    }
    path.statics.values().for_each(|v| reach(v, &mut seen, &mut queue));
    for &o in path.literals.values() {
        if seen.insert(o) {
            queue.push(o);
        }
    }
    while let Some(o) = queue.pop() {
        let obj = &path.objects[o];
        obj.fields.values().for_each(|v| reach(v, &mut seen, &mut queue));
        if let Some(array) = &obj.array {
            array.refs.iter().for_each(|v| reach(v, &mut seen, &mut queue));
        }
        for &(_, same) in &obj.same {
            if seen.insert(same) {
                queue.push(same);
            }
        }
    }
    seen.into_iter().map(|o| path.objects[o].made).collect()
}

/// Whether the values `x` of `a` and `y` of `b` are the same: `None` where they differ and one is a reference.
fn same(a: &Path, b: &Path, x: &Val, y: &Val) -> Option<bool> {
    let object = |p: Option<usize>, q: Option<usize>| match (p, q) {
        (None, None) => true,
        (Some(p), Some(q)) => a.objects[p].made == b.objects[q].made,
        _ => false,
    };
    match (x, y) {
        (Val::I(x), Val::I(y)) | (Val::J(x), Val::J(y)) => Some(x == y),
        (Val::R(p), Val::R(q)) => object(*p, *q).then_some(true),
        (Val::C(p), Val::C(q)) => (p.0.len() == q.0.len() && p.0.iter().zip(&q.0).all(|((g, p), (h, q))| g == h && object(*p, *q))).then_some(true),
        // A handle is what it reaches; a value an observation left out is the one the state already had.
        (Val::Handle(x), Val::Handle(y)) => (x == y).then_some(true),
        (Val::Unobserved(x), Val::Unobserved(y)) => Rc::ptr_eq(x, y).then_some(true),
        _ => None,
    }
}

/// What a reference of `path` denotes, for a reason: the class of each object it may be, each with the number it was
/// made with, or null.
fn held(path: &Path, v: &Val) -> String {
    let one = |t: &Option<usize>| match t {
        Some(o) => format!("{} {}", path.objects[*o].class.replace('/', "."), path.objects[*o].made),
        None => "null".to_string(),
    };
    match v {
        Val::R(t) => one(t),
        Val::C(c) => format!("one of {} by a condition", c.0.iter().map(|(_, t)| one(t)).collect::<Vec<_>>().join(", ")),
        _ => "a number".to_string(),
    }
}

/// The width of a number and whether it is a long.
fn kind(v: &Val) -> Option<(usize, bool)> {
    match v {
        Val::I(bits) => Some((bits.len(), false)),
        Val::J(bits) => Some((bits.len(), true)),
        _ => None,
    }
}

/// What the state `back`, at the back edge of the loop, holds that the state `start` at its head did not: the
/// places an iteration wrote, each with its kind, or why the iteration is not one an invariant of numbers covers. A
/// field not written yet is Java's default where `whole` says every write to its object is known.
fn differences(start: &Path, back: &Path, whole: impl Fn(&Obj) -> bool) -> Result<Vec<(Place, (usize, bool))>, String> {
    let mut out = Vec::new();
    let reference = |what: String| format!("an iteration changes {what}, which holds a reference");
    // The frame's locals, the ones dead at the head apart.
    let (frame, after) = (start.frames.last().expect("a frame"), back.frames.last().expect("a frame"));
    let live = &frame.code.live[frame.at];
    for slot in 0..frame.locals.len().max(after.locals.len()) {
        if !live.get(slot).copied().unwrap_or(true) {
            continue;
        }
        match (frame.locals.get(slot).cloned().flatten(), after.locals.get(slot).cloned().flatten()) {
            (None, None) => {}
            (Some(x), Some(y)) => match same(start, back, &x, &y) {
                Some(true) => {}
                Some(false) => out.push((Place::Local(slot), kind(&y).expect("a number"))),
                None => return Err(format!("{} (at the head {}; back at it {})", reference(format!("local {slot}")), held(start, &x), held(back, &y))),
            },
            (x, y) => return Err(format!("local {slot} is set on one way to the loop's head and not on another ({} at the head, {} back at it; live at the back edge: {:?})", if x.is_some() { "set" } else { "unset" }, if y.is_some() { "set" } else { "unset" }, after.code.live[after.at].get(slot))),
        }
    }
    if !after.stack.is_empty() {
        return Err("an iteration leaves a value on the operand stack".into());
    }
    if start.classes != back.classes || start.unheld_statics != back.unheld_statics {
        let new: Vec<String> = back.classes.iter().filter(|(class, state)| start.classes.get(*class) != Some(state)).map(|(class, _)| class.replace('/', ".")).collect();
        return Err(format!("an iteration initializes a class: {}", new.join(", ")));
    }
    for (key, y) in &back.statics {
        let place = || Place::Static(key.0.clone(), key.1.clone());
        match start.statics.get(key) {
            Some(x) => match same(start, back, x, y) {
                Some(true) => {}
                Some(false) => out.push((place(), kind(y).expect("a number"))),
                None => return Err(reference(format!("the static field {}.{}", key.0.replace('/', "."), key.1))),
            },
            None => match kind(y) {
                Some(kind) => out.push((place(), kind)),
                None => return Err(reference(format!("the static field {}.{}", key.0.replace('/', "."), key.1))),
            },
        }
    }
    let there = by_allocation(back);
    for o in &start.objects {
        // An object the state back at the head no longer holds is one nothing reads again.
        let Some(q) = there.get(&o.made).map(|&i| &back.objects[i]) else { continue };
        let class = o.class.replace('/', ".");
        for (key, y) in &q.fields {
            let place = || Place::Field(o.made, key.clone());
            match o.fields.get(key) {
                Some(x) => match same(start, back, x, y) {
                    Some(true) => {}
                    Some(false) => out.push((place(), kind(y).expect("a number"))),
                    None => return Err(reference(format!("the field {key} of a {class}"))),
                },
                None => match kind(y) {
                    Some(kind) => out.push((place(), kind)),
                    None if matches!(y, Val::R(None)) && whole(o) => {}
                    None => return Err(reference(format!("the field {key} of a {class}"))),
                },
            }
        }
        match (&o.array, &q.array) {
            (None, None) => {}
            (Some(x), Some(y)) => {
                if !o.class.starts_with('[') {
                    if x.length != y.length || x.cells != y.cells {
                        return Err(format!("an iteration changes the content of a {class}"));
                    }
                    continue;
                }
                if x.refs.len() != y.refs.len() || x.refs.iter().zip(&y.refs).any(|(x, y)| same(start, back, x, y) != Some(true)) {
                    return Err(reference(format!("a cell of a {}[]", x.element.java_name())));
                }
                // Cells that hold any values already are written to no effect ([`Obj::unknown`]).
                if !o.unknown && (q.unknown || x.cells != y.cells) {
                    out.push((Place::Cells(o.made), (cell_width(&x.element), false)));
                }
            }
            _ => return Err(format!("an iteration changes the content of a {class}")),
        }
    }
    Ok(out)
}

/// A summary's places, candidates and forms in the terms of a state's key ([`Summary`]), and back in the terms of
/// a path whose state has that key. Each is `None` where it has no such terms: an object the key does not number,
/// or a field or static field the path does not hold under that name.
struct Terms<'a> {
    previous: &'a crate::relocate::Previous,
    /// From allocation to number, the state's objects as [`Engine::state_key`] numbers them, and back.
    numbers: &'a HashMap<u64, i64>,
    made: HashMap<u64, u64>,
}

impl<'a> Terms<'a> {
    fn new(previous: &'a crate::relocate::Previous, numbers: &'a HashMap<u64, i64>) -> Terms<'a> {
        Terms { previous, numbers, made: numbers.iter().map(|(&made, &n)| (n as u64, made)).collect() }
    }

    fn name(&self, text: &str) -> String {
        ties::unprefixed(text, self.previous)
    }

    fn place_out(&self, place: &Place) -> Option<Place> {
        Some(match place {
            Place::Local(slot) => Place::Local(*slot),
            Place::Field(made, key) => Place::Field(*self.numbers.get(made)? as u64, self.name(key)),
            Place::Static(class, name) => Place::Static(self.name(class), name.clone()),
            Place::Cells(made) => Place::Cells(*self.numbers.get(made)? as u64),
        })
    }

    fn scalar_out(&self, scalar: &Scalar) -> Option<Scalar> {
        Some(match scalar {
            Scalar::Local(slot) => Scalar::Local(*slot),
            Scalar::Field(made, key) => Scalar::Field(*self.numbers.get(made)? as u64, self.name(key)),
            Scalar::Static(class, name) => Scalar::Static(self.name(class), name.clone()),
            Scalar::Cell(made, i) => Scalar::Cell(*self.numbers.get(made)? as u64, *i),
        })
    }

    fn form_out(&self, form: &Form) -> Option<Form> {
        Some(match form {
            Form::Index(made) => Form::Index(*self.numbers.get(made)? as u64),
            Form::Apart(other, by) => Form::Apart(self.scalar_out(other)?, *by),
            Form::AtMostOf(other) => Form::AtMostOf(self.scalar_out(other)?),
            Form::AtLeastOf(other) => Form::AtLeastOf(self.scalar_out(other)?),
            other => other.clone(),
        })
    }

    /// The object of number `n` of `path`, by allocation and by index.
    fn object(&self, here: &HashMap<u64, usize>, n: u64) -> Option<(u64, usize)> {
        let made = *self.made.get(&n)?;
        Some((made, *here.get(&made)?))
    }

    /// The field of the object `o` of `path` whose name in the key's terms is `key`.
    fn field(&self, path: &Path, o: usize, key: &str) -> Option<String> {
        path.objects[o].fields.keys().find(|k| self.name(k) == key).cloned()
    }

    /// The static field of `path` whose class in the key's terms is `class`.
    fn static_class(&self, path: &Path, class: &str, name: &str) -> Option<String> {
        path.statics.keys().find(|(c, n)| n == name && self.name(c) == class).map(|(c, _)| c.clone())
    }

    fn place_in(&self, path: &Path, here: &HashMap<u64, usize>, place: &Place) -> Option<Place> {
        Some(match place {
            Place::Local(slot) => Place::Local(*slot),
            Place::Field(n, key) => {
                let (made, o) = self.object(here, *n)?;
                Place::Field(made, self.field(path, o, key)?)
            }
            Place::Static(class, name) => Place::Static(self.static_class(path, class, name)?, name.clone()),
            Place::Cells(n) => Place::Cells(self.object(here, *n)?.0),
        })
    }

    fn scalar_in(&self, path: &Path, here: &HashMap<u64, usize>, scalar: &Scalar) -> Option<Scalar> {
        Some(match scalar {
            Scalar::Local(slot) => Scalar::Local(*slot),
            Scalar::Field(n, key) => {
                let (made, o) = self.object(here, *n)?;
                Scalar::Field(made, self.field(path, o, key)?)
            }
            Scalar::Static(class, name) => Scalar::Static(self.static_class(path, class, name)?, name.clone()),
            Scalar::Cell(n, i) => Scalar::Cell(self.object(here, *n)?.0, *i),
        })
    }

    fn form_in(&self, path: &Path, here: &HashMap<u64, usize>, form: &Form) -> Option<Form> {
        Some(match form {
            Form::Index(n) => Form::Index(self.object(here, *n)?.0),
            Form::Apart(other, by) => Form::Apart(self.scalar_in(path, here, other)?, *by),
            Form::AtMostOf(other) => Form::AtMostOf(self.scalar_in(path, here, other)?),
            Form::AtLeastOf(other) => Form::AtLeastOf(self.scalar_in(path, here, other)?),
            other => other.clone(),
        })
    }
}

impl Engine<'_> {
    /// Summarize a compiled half-open int fill at its loop head. With
    /// 0 <= cursor <= end <= array.length, each iteration writes one cell and
    /// increments a signed index strictly below MAX_VALUE. The final cursor
    /// is end and all earlier or later cells retain their entry values.
    pub(super) fn fill_loop(&mut self, path: &mut Path) -> Option<Step> {
        use Insn::*;
        if !self.invariants || path.probing.is_some() || path.loose || self.pure.is_some() || self.frame.is_some() { return None; }
        let frame = path.frames.last()?;
        let at = frame.at;
        let [Load(Kind::Int, cursor), Load(Kind::Int, end), IfICmp(Cond::Ge, exit),
            Load(Kind::Ref, array), Load(Kind::Int, index), Load(Kind::Int, value),
            ArrayStore(ArrayKind::Int), IInc(changed, 1), Goto(head)] = frame.code.insns.get(at..at + 9)? else { return None };
        if cursor != index || cursor != changed || cursor == end || cursor == value
            || *head != frame.pc() || Some(exit) != frame.code.pcs.get(at + 9) { return None; }
        let local = |i: u16| frame.locals.get(usize::from(i))?.as_ref();
        let (Val::I(start), Val::I(end), Val::R(Some(object)), Val::I(value)) =
            (local(*cursor)?, local(*end)?, local(*array)?, local(*value)?) else { return None };
        let object = *object;
        let contents = path.objects[object].as_array()?;
        if contents.element != Type::Int { return None; }
        let bad = [self.b.negative(start), self.b.slt(end, start), self.b.slt(&contents.length, end)];
        let mut outside = path.cond.clone();
        outside.push(self.any(&bad));
        match self.solve(&outside) {
            Ok(false) => {}
            Ok(true) => return None,
            Err(reason) => return Some(Err(reason)),
        }
        let (start, end, value, cursor) = (start.clone(), end.clone(), value.clone(), usize::from(*cursor));
        let cells = &mut path.objects[object].array.as_mut()?.cells;
        for (i, cell) in cells.iter_mut().enumerate() {
            let index = self.b.constant(i as i64, 32);
            let before = self.b.slt(&index, &start);
            let below = self.b.slt(&index, &end);
            let inside = self.b.and(-before, below);
            *cell = self.b.ite_bits(inside, &value, cell);
        }
        let frame = path.frames.last_mut()?;
        frame.locals[cursor] = Some(Val::I(end));
        frame.at = at + 9;
        Some(Ok(None))
    }

    /// Notes that the array `o` of `path` is read or written at `index`, while an iteration is run to find an
    /// invariant and the index is no constant.
    pub(super) fn index_used(&mut self, path: &Path, o: usize, index: &Bits) {
        if self.indexed.is_some() && self.b.constant_value(index).is_none() {
            let made = path.objects[o].made;
            self.indexed.as_mut().expect("some").push((made, index.clone()));
        }
    }

    /// Sets each place of `written` in `path` to any value: for each number set, the bits it had and the new,
    /// free ones, and whether a candidate may be stated of it (not of a cell of an array of more than
    /// [`SMALL_ARRAY`] cells), and whether the bits are made now. Under `tie`, the key of the state the loop is
    /// summarized from with its objects' numbers ([`Engine::state_key`]), the bits of a place are the ones that
    /// state's place was given before, if it was ([`ties`]).
    fn havoc(&mut self, path: &mut Path, written: &BTreeMap<Place, (usize, bool)>, tie: Option<&(u64, HashMap<u64, i64>)>) -> Vec<(Bits, Bits, bool, bool)> {
        let there = by_allocation(path);
        let mut new: Vec<(Bits, Bits, bool, bool)> = Vec::new();
        for (place, &(width, long)) in written {
            let zero = self.b.constant(0, width);
            // The place's name under the tie: `None` where it has none (an object the state does not reach).
            let named: Option<Vec<i64>> = tie.and_then(|(_, numbers)| match place {
                Place::Local(slot) => Some(vec![0, *slot as i64]),
                Place::Field(made, key) => Some(vec![1, *numbers.get(made)?, self.ties_name(key)]),
                Place::Static(class, name) => Some(vec![2, self.ties_name(class), self.ties_name(name)]),
                Place::Cells(made) => Some(vec![3, *numbers.get(made)?]),
            });
            let any = |engine: &mut Self, old: Option<&Val>, new: &mut Vec<(Bits, Bits, bool, bool)>, cell: Option<usize>| {
                let (bits, made) = match (tie, &named) {
                    (Some((state, _)), Some(place)) => {
                        let mut place = place.clone();
                        place.extend(cell.map(|c| c as i64));
                        engine.ties.bits(&mut engine.b, *state, place, width)
                    }
                    _ => (engine.b.fresh(width), true),
                };
                let before = match old {
                    Some(Val::I(old) | Val::J(old)) if old.len() == width => old.clone(),
                    _ => zero.clone(),
                };
                new.push((before, bits.clone(), true, made));
                if long {
                    Val::J(bits)
                } else {
                    Val::I(bits)
                }
            };
            match place {
                Place::Local(slot) => {
                    let old = path.frames.last().expect("a frame").locals[*slot].clone();
                    let value = any(self, old.as_ref(), &mut new, None);
                    path.frames.last_mut().expect("a frame").locals[*slot] = Some(value);
                }
                Place::Field(made, key) => {
                    if let Some(&o) = there.get(made) {
                        let old = path.objects[o].fields.get(key).cloned();
                        let value = any(self, old.as_ref(), &mut new, None);
                        path.objects[o].fields.insert(key.clone(), value);
                    }
                }
                Place::Static(class, name) => {
                    let key = (class.clone(), name.clone());
                    let old = path.statics.get(&key).cloned();
                    let value = any(self, old.as_ref(), &mut new, None);
                    path.statics.insert(key, value);
                }
                Place::Cells(made) => {
                    if let Some(&o) = there.get(made) {
                        // A large array's cells are not named one by one ([`Obj::unknown`]): what they hold is
                        // named by the summary under a tie, and is no content kept otherwise ([`ties`]).
                        if path.objects[o].unknown || path.objects[o].array.as_ref().is_some_and(|a| a.cells.len() > LOOSE_CELLS) {
                            path.objects[o].unknown = true;
                            path.objects[o].content = match (tie, &named) {
                                (Some((state, _)), Some(place)) => Some(self.summarized(*state, place[1])),
                                _ => None,
                            };
                        } else if let Some(cells) = path.objects[o].array.as_ref().map(|a| a.cells.clone()) {
                            let small = cells.len() <= SMALL_ARRAY;
                            for (i, cell) in cells.iter().enumerate() {
                                let Val::I(fresh) = any(self, Some(&Val::I(cell.clone())), &mut new, Some(i)) else { unreachable!("a cell is a number") };
                                new.last_mut().expect("just pushed").2 = small;
                                path.objects[o].array.as_mut().expect("an array").cells[i] = fresh;
                            }
                        }
                    }
                }
            }
        }
        new
    }

    /// Gives two numbers of `start` that a candidate holds a constant distance apart one set of bits: one is set to
    /// the other and the distance, which says what a condition on two free numbers would. An iteration that moves both
    /// by the same amount then leaves two circuits that are one, and no question to the solver compares them. `any` is
    /// what [`Engine::havoc`] just made: only bits of it are replaced, which nothing else in the state holds. An int
    /// beside a long gives the long, never the other way. A candidate it leaves as it is stays a condition.
    fn couple(&mut self, start: &mut Path, any: &[(Bits, Bits, bool, bool)], candidates: &[Candidate]) {
        let there = by_allocation(start);
        // The numbers another one is made of, or that are made of another: neither is set again.
        let mut settled: BTreeSet<Scalar> = BTreeSet::new();
        for candidate in candidates {
            let Form::Apart(other, by) = &candidate.form else { continue };
            let (Some(x), Some(y)) = (self.scalar(start, &there, &candidate.of), self.scalar(start, &there, other)) else { continue };
            let free = |scalar: &Scalar, bits: &Bits, from: &Bits| {
                !settled.contains(scalar) && bits.len() >= from.len() && any.iter().any(|(_, new, ..)| new == bits)
            };
            // The candidate says that `x` is `y` and `by` more, at the wider width.
            let (set, bits) = if candidate.of == *other {
                continue;
            } else if free(other, &y, &x) {
                let by = self.b.constant(by.wrapping_neg(), y.len());
                let from = self.b.sext(&x, y.len());
                (other, self.b.add(&from, &by))
            } else if free(&candidate.of, &x, &y) {
                let by = self.b.constant(*by, x.len());
                let from = self.b.sext(&y, x.len());
                (&candidate.of, self.b.add(&from, &by))
            } else {
                continue;
            };
            let value = if bits.len() == 64 { Val::J(bits) } else { Val::I(bits) };
            match set {
                Scalar::Local(slot) => start.frames.last_mut().expect("a frame").locals[*slot] = Some(value),
                Scalar::Field(made, key) => {
                    start.objects[there[made]].fields.insert(key.clone(), value);
                }
                Scalar::Static(class, name) => {
                    start.statics.insert((class.clone(), name.clone()), value);
                }
                Scalar::Cell(..) => continue,
            }
            settled.extend([candidate.of.clone(), other.clone()]);
        }
    }

    /// Writes out the zero that a field an iteration writes holds in `base` where nothing wrote it before, so that
    /// candidates can be stated of it: a counter no constructor sets is one of the loop's numbers like any other.
    /// Only of an object whose every write is among its fields ([`Engine::written_whole`]), and of a field that a
    /// class declares ([`Engine::declares`]).
    fn write_zeros(&mut self, base: &mut Path, written: &BTreeMap<Place, (usize, bool)>) {
        let there = by_allocation(base);
        for (place, &(width, long)) in written {
            let Place::Field(made, key) = place else { continue };
            let Some(&o) = there.get(made) else { continue };
            let object = &base.objects[o];
            if object.fields.contains_key(key) || !self.written_whole(object) || !self.declares(&object.class, key) {
                continue;
            }
            let zero = self.b.constant(0, width);
            base.objects[o].fields.insert(key.clone(), if long { Val::J(zero) } else { Val::I(zero) });
        }
    }

    /// The number `scalar` is in the state `path`, sign- or zero-extended as a load of it is.
    fn scalar(&self, path: &Path, there: &HashMap<u64, usize>, scalar: &Scalar) -> Option<Bits> {
        let number = |v: &Val| match v {
            Val::I(bits) | Val::J(bits) => Some(bits.clone()),
            _ => None,
        };
        match scalar {
            Scalar::Local(slot) => path.frames.last()?.locals.get(*slot)?.as_ref().and_then(number),
            Scalar::Field(made, key) => path.objects[*there.get(made)?].fields.get(key).and_then(number),
            Scalar::Static(class, name) => path.statics.get(&(class.clone(), name.clone())).and_then(number),
            Scalar::Cell(made, i) => {
                let array = path.objects[*there.get(made)?].array.as_ref()?;
                Some(self.b.extend_cell(&array.element, array.cells.get(*i)?))
            }
        }
    }

    /// Whether `candidate` holds in the state `path`, as a literal; `None` where the state has no such number.
    fn holds(&mut self, path: &Path, there: &HashMap<u64, usize>, candidate: &Candidate) -> Option<Lit> {
        let value = self.scalar(path, there, &candidate.of)?;
        let width = value.len();
        Some(match &candidate.form {
            Form::AtLeast(c) => {
                let c = self.b.constant(*c, width);
                self.b.sle(&c, &value)
            }
            Form::AtMost(c) => {
                let c = self.b.constant(*c, width);
                self.b.sle(&value, &c)
            }
            Form::Low(bits, c) => {
                let c = self.b.constant(*c, *bits);
                self.b.eq(&value[..*bits].to_vec(), &c)
            }
            Form::NonNegative => -self.b.negative(&value),
            Form::Index(made) => {
                let length = path.objects[*there.get(made)?].array.as_ref()?.length.clone();
                if width != length.len() {
                    return None;
                }
                self.b.ult(&value, &length)
            }
            Form::Apart(other, by) => {
                let other = self.scalar(path, there, other)?;
                let (value, other) = self.alike(&value, &other);
                let by = self.b.constant(*by, value.len());
                let there = self.b.add(&other, &by);
                self.b.eq(&value, &there)
            }
            Form::AtMostOf(other) | Form::AtLeastOf(other) => {
                let other = self.scalar(path, there, other)?;
                let (value, other) = self.alike(&value, &other);
                if matches!(candidate.form, Form::AtMostOf(_)) {
                    self.b.sle(&value, &other)
                } else {
                    self.b.sle(&other, &value)
                }
            }
            Form::Either(first, other, second) => {
                let first = self.holds(path, there, &Candidate { of: candidate.of.clone(), form: (**first).clone(), shown: false })?;
                let second = self.holds(path, there, &Candidate { of: other.clone(), form: (**second).clone(), shown: false })?;
                self.b.or(first, second)
            }
        })
    }

    /// Two numbers at one width: an int beside a long widened as the JVM widens it.
    fn alike(&self, x: &Bits, y: &Bits) -> (Bits, Bits) {
        let width = x.len().max(y.len());
        (self.b.sext(x, width), self.b.sext(y, width))
    }

    /// The numbers the loop does not write that a relation may name: the frame's locals, and the fields of the
    /// objects its locals hold and of the ones those hold. What a counter runs up to is one of them.
    fn fixed(&self, base: &Path, written: &BTreeMap<Place, (usize, bool)>) -> Vec<Scalar> {
        let frame = base.frames.last().expect("a frame");
        let live = &frame.code.live[frame.at];
        let mut out = Vec::new();
        // Two numbers that are the same bits are one.
        let mut met: HashSet<&Bits> = HashSet::new();
        let mut objects: Vec<usize> = Vec::new();
        for (slot, local) in frame.locals.iter().enumerate().filter(|(slot, _)| live.get(*slot).copied().unwrap_or(true)) {
            match local {
                Some(Val::I(bits) | Val::J(bits)) if !written.contains_key(&Place::Local(slot)) && met.insert(bits) => out.push(Scalar::Local(slot)),
                Some(Val::R(Some(o))) if !objects.contains(o) => objects.push(*o),
                _ => {}
            }
        }
        let direct = objects.len();
        let mut next = 0;
        while let Some(&o) = objects.get(next) {
            let object = &base.objects[o];
            for (key, value) in &object.fields {
                match value {
                    Val::I(bits) | Val::J(bits) if !written.contains_key(&Place::Field(object.made, key.clone())) && met.insert(bits) => out.push(Scalar::Field(object.made, key.clone())),
                    Val::R(Some(o)) if next < direct && !objects.contains(o) => objects.push(*o),
                    _ => {}
                }
            }
            next += 1;
        }
        out.truncate(MOST_RELATED);
        out
    }

    /// Inputs that take the path to the state `base`: its first with other values of what the path has read and not asked
    /// about, and one of each of the paths joined in it.
    fn samples(&self, base: &Path) -> Vec<Model> {
        let salted = base.models.first().into_iter().flat_map(|first| (0..MOST_MODELS as u64).map(|k| if k == 0 { first.clone() } else { first.salted(k.wrapping_mul(0x9E37_79B9_7F4A_7C15)) }));
        salted.chain(base.models.iter().skip(1).cloned()).collect()
    }

    /// The numbers a relation may name, and what each is in the samples of `base`: the ones the loop writes first, and
    /// then the ones it does not ([`Engine::fixed`]). None for a loop that writes many.
    fn numbers(&mut self, base: &Path, written: &BTreeMap<Place, (usize, bool)>) -> Vec<Number> {
        let moved: Vec<Scalar> = written.keys().filter_map(Scalar::of_place).collect();
        if moved.is_empty() || moved.len() > MOST_RELATED {
            return Vec::new();
        }
        let (there, count) = (by_allocation(base), moved.len());
        let mut models = self.samples(base);
        let mut out = Vec::new();
        for (k, of) in moved.into_iter().chain(self.fixed(base, written)).enumerate() {
            let Some(bits) = self.scalar(base, &there, &of).filter(|bits| bits.len() >= 32) else { continue };
            let values = models.iter_mut().map(|model| self.sampled(model, &bits)).collect();
            out.push(Number { of, moves: k < count, width: bits.len(), values, constant: self.b.constant_value(&bits) });
        }
        out
    }

    /// The relations between two of the numbers `known` that every sample of the state `base` has: a constant distance
    /// between two that the loop writes, or an order, and an order between one it writes and one it does not. Where
    /// only some have the distance, it is stated with what the others have instead ([`excuses`]). An iteration keeps
    /// the few that are the loop's own. Nothing is said of cells, or of a loop that writes many numbers.
    fn related(&mut self, base: &Path, there: &HashMap<u64, usize>, known: &[Number], failed: &BTreeSet<(Scalar, Form)>) -> Vec<Candidate> {
        let mut stated: Vec<(Scalar, Form)> = Vec::new();
        for (i, x) in known.iter().enumerate().filter(|(_, x)| x.moves) {
            for y in &known[i + 1..] {
                // To a constant that is what the number is now, or none above zero, its other candidates say as much.
                let bound = if y.moves { None } else { y.constant };
                let (told, below) = (bound.is_some() && bound == x.constant, bound.is_some_and(|c| c <= 0));
                let distances: Vec<i64> = (0..x.values.len()).map(|k| x.from(y, k)).collect();
                if y.moves && distances.iter().all(|by| *by == distances[0]) {
                    stated.push((x.of.clone(), Form::Apart(y.of.clone(), distances[0])));
                    continue;
                }
                if !told && x.values.iter().zip(&y.values).all(|(x, y)| x <= y) {
                    stated.push((x.of.clone(), Form::AtMostOf(y.of.clone())));
                }
                if !told && !below && x.values.iter().zip(&y.values).all(|(x, y)| x >= y) {
                    stated.push((x.of.clone(), Form::AtLeastOf(y.of.clone())));
                }
                if y.moves && self.previous.is_none() && distances.contains(&0) {
                    stated.extend(excuses(known, &x.of, &Form::Apart(y.of.clone(), 0)));
                }
            }
            if self.previous.is_none() && x.values.contains(&0) && x.values.contains(&1) {
                stated.extend(excuses(known, &x.of, &Form::AtMost(0)));
            }
        }
        let mut out = Vec::new();
        for (of, form) in stated {
            if failed.contains(&(of.clone(), form.shape())) {
                continue;
            }
            let mut candidate = Candidate { of, form, shown: false };
            let Some(lit) = self.holds(base, there, &candidate) else { continue };
            candidate.shown = lit == TRUE;
            if lit != FALSE {
                out.push(candidate);
            }
        }
        out
    }

    /// A relation as a reader knows it: `Bounded.count = Source.at`, a local by its slot where its name is not kept.
    fn relation(&self, path: &Path, there: &HashMap<u64, usize>, candidate: &Candidate) -> Option<String> {
        let frame = path.frames.last()?;
        let name = |scalar: &Scalar| match scalar {
            Scalar::Local(slot) => format!("{}'s local {slot}", frame.method),
            Scalar::Field(made, key) => {
                let class = there.get(made).map_or("", |&o| path.objects[o].class.as_str());
                format!("{}.{}", class.rsplit(['/', '$']).next().unwrap_or(class), key.rsplit(['.', '/', '$']).next().unwrap_or(key))
            }
            Scalar::Static(class, name) => format!("{}.{name}", class.rsplit(['/', '$']).next().unwrap_or(class)),
            Scalar::Cell(_, i) => format!("cell {i}"),
        };
        fn said(name: &dyn Fn(&Scalar) -> String, of: &Scalar, form: &Form) -> Option<String> {
            let number = name(of);
            Some(match form {
                Form::Apart(other, 0) => format!("{number} = {}", name(other)),
                Form::Apart(other, by) if *by < 0 => format!("{number} = {} - {}", name(other), by.unsigned_abs()),
                Form::Apart(other, by) => format!("{number} = {} + {by}", name(other)),
                Form::AtMostOf(other) => format!("{number} <= {}", name(other)),
                Form::AtLeastOf(other) => format!("{number} >= {}", name(other)),
                Form::AtMost(c) => format!("{number} <= {c}"),
                Form::AtLeast(c) => format!("{number} >= {c}"),
                Form::Either(first, other, second) => format!("{} or {}", said(name, of, first)?, said(name, other, second)?),
                Form::Low(..) | Form::NonNegative | Form::Index(_) => return None,
            })
        }
        if matches!(candidate.form, Form::AtMost(_) | Form::AtLeast(_)) { return None; }
        said(&name, &candidate.of, &candidate.form)
    }

    /// The signed value of `bits` for the input `model`.
    fn sampled(&mut self, model: &mut Model, bits: &Bits) -> i64 {
        let word = bits.iter().enumerate().fold(0u64, |word, (i, &bit)| word | u64::from(self.b.holds(model, bit)) << i);
        if bits.len() == 32 { i64::from(word as u32 as i32) } else { word as i64 }
    }

    /// `candidate`, which the state `back` breaks for the input `model`, stated again with what that state has instead
    /// and the samples of the loop's own state do not all have ([`excuses`]). It holds wherever the candidate did.
    fn weakened(&mut self, known: &[Number], back: &Path, model: &mut Model, failed: &BTreeSet<(Scalar, Form)>, candidate: &Candidate) -> Vec<Candidate> {
        if self.previous.is_some() || !matches!(candidate.form, Form::Apart(..) | Form::AtMost(0) | Form::AtLeast(1)) {
            return Vec::new();
        }
        let there = by_allocation(back);
        let mut here: Vec<Number> = Vec::with_capacity(known.len());
        for number in known {
            let Some(bits) = self.scalar(back, &there, &number.of).filter(|bits| bits.len() == number.width) else { continue };
            let mut number = number.clone();
            number.values.push(self.sampled(model, &bits));
            here.push(number);
        }
        let stated = excuses(&here, &candidate.of, &candidate.form);
        stated.into_iter().filter(|(of, form)| !failed.contains(&(of.clone(), form.shape()))).map(|(of, form)| Candidate { of, form, shown: candidate.shown }).collect()
    }

    /// The candidates of the numbers among `written` that an input taking the path to the state `base` satisfies
    /// there: see the module's notes. Whether every input does is shown later, of the ones an iteration keeps
    /// ([`Engine::summarize`]): what a loop computes fails most candidates in an iteration from any state, which
    /// asks the solver about one iteration, where the state the path is in holds everything computed so far.
    fn candidates(&mut self, base: &Path, written: &BTreeMap<Place, (usize, bool)>, known: &[Number], failed: &BTreeSet<(Scalar, Form)>) -> Vec<Candidate> {
        let there = by_allocation(base);
        let mut scalars = Vec::new();
        for place in written.keys() {
            match place {
                Place::Local(slot) => scalars.push(Scalar::Local(*slot)),
                Place::Field(made, key) => scalars.push(Scalar::Field(*made, key.clone())),
                Place::Static(class, name) => scalars.push(Scalar::Static(class.clone(), name.clone())),
                Place::Cells(made) => {
                    let cells = there.get(made).and_then(|&o| base.objects[o].array.as_ref()).map_or(0, |a| a.cells.len());
                    if cells <= SMALL_ARRAY {
                        scalars.extend((0..cells).map(|i| Scalar::Cell(*made, i)));
                    }
                }
            }
        }
        // The arrays the frame holds: its locals, and the fields of the objects that are its locals.
        let mut arrays: Vec<u64> = Vec::new();
        let frame = base.frames.last().expect("a frame");
        let held = |v: &Val, arrays: &mut Vec<u64>, deeper: bool| {
            let Val::R(Some(o)) = v else { return Vec::new() };
            let obj = &base.objects[*o];
            if obj.is_array() {
                if !arrays.contains(&obj.made) {
                    arrays.push(obj.made);
                }
                return Vec::new();
            }
            if deeper {
                obj.fields.values().cloned().collect()
            } else {
                Vec::new()
            }
        };
        for local in frame.locals.iter().flatten() {
            for field in held(local, &mut arrays, true) {
                held(&field, &mut arrays, false);
            }
        }
        let mut out = Vec::new();
        let mut models = self.samples(base);
        for of in scalars {
            let Some(value) = self.scalar(base, &there, &of) else { continue };
            let mut forms = Vec::new();
            match self.b.constant_value(&value) {
                Some(c) => {
                    forms.extend([Form::AtLeast(c), Form::AtMost(c)]);
                    forms.extend((1..=3usize).map(|bits| Form::Low(bits, c & ((1 << bits) - 1))));
                    if c >= 0 {
                        forms.push(Form::NonNegative);
                    }
                }
                None => forms.push(Form::NonNegative),
            }
            forms.extend(arrays.iter().map(|&made| Form::Index(made)));
            for form in forms {
                if failed.contains(&(of.clone(), form.shape())) {
                    continue;
                }
                let mut candidate = Candidate { of: of.clone(), form, shown: false };
                let Some(lit) = self.holds(base, &there, &candidate) else { continue };
                candidate.shown = lit == TRUE;
                if lit == TRUE || (lit != FALSE && models.iter_mut().all(|m| self.b.holds(m, lit))) {
                    out.push(candidate);
                }
            }
        }
        out.extend(self.related(base, &there, known, failed));
        out
    }

    /// Runs the path `start`, which is at the head of the loop it probes, and every path that splits off it, until
    /// each is back at the head or has left the loop: the states back at the head. `None` where a path ends in a
    /// way an iteration that is covered does not (a gap refused, a loop inside it left unwound).
    fn iterate(&mut self, start: Path) -> Result<Option<(Vec<Path>, Vec<(u64, Bits)>)>, Stop> {
        let outer = (std::mem::take(&mut self.pending), std::mem::take(&mut self.waiting), std::mem::take(&mut self.deferred));
        let indexed = self.indexed.replace(Vec::new());
        self.pending.push(start);
        let mut backs = Vec::new();
        let result = loop {
            let path = match self.next_path() {
                Ok(Some(path)) => path,
                Ok(None) => break Ok(true),
                Err(stop) => break Err(stop),
            };
            if self.paths > self.max_paths {
                break Err(Stop::Budget(format!("more than {} paths; the budget is spent", self.max_paths)));
            }
            match self.run(path) {
                Ok(End::Back(_, Some(back))) => backs.push(*back),
                // A path back at the head of a loop inside this one is covered there.
                Ok(End::Back(_, None) | End::Left | End::Infeasible | End::Parked | End::Returned) => {}
                Ok(End::Gap | End::Violation(..) | End::Unwound(_)) => break Ok(false),
                Err(stop) => break Err(stop),
            }
        };
        (self.pending, self.waiting, self.deferred) = outer;
        let indexed = std::mem::replace(&mut self.indexed, indexed).unwrap_or_default();
        Ok(result?.then_some((backs, indexed)))
    }

    /// The path took the back edge from `from` to the loop head `head` once more than the bound allows: finds an
    /// invariant of the loop's further iterations and leaves the path at the head in the state that stands for
    /// them all, or ends it unwound, as it was before, with why none was found. See the module's notes.
    pub(super) fn summarize(&mut self, path: &mut Path, head: u32, from: u32) -> Step {
        let offered = self.exhaust(path, head, from);
        if !self.invariants {
            let frame = path.frames.last().expect("a frame");
            return Ok(Some(End::Unwound(format!("{}.{} at pc {head}{offered}", frame.class.name.replace('/', "."), frame.method))));
        }
        let due = Due { head, from, offered };
        if self.waits(path, head) {
            let frame = path.frames.last_mut().expect("a frame");
            frame.at = frame.code.index[&head];
            path.resumed = false;
            path.due = Some(Box::new(due));
            return Ok(None);
        }
        self.cover(path, &due)
    }

    /// Whether a path past the bound of the loop headed at `head` waits there for the others that get there, to be
    /// one path with them ([`Engine::merge`]) and have one invariant looked for: once [`SEPARATE_SEARCHES`] paths
    /// have each had their own. The paths through a loop's body multiply with every iteration unwound, and a search
    /// is many iterations run from any state, so what is cheap for a step (a path of concrete values) is not for a
    /// search. The first few keep their own, whose constants say more than a choice between them. In a pair of
    /// versions each path keeps its own, since the other side's is found by the state it was made from ([`ties`]).
    fn waits(&self, path: &Path, head: u32) -> bool {
        let frame = path.frames.last().expect("a frame");
        self.previous.is_none() && self.known_loops.get(&(frame.class.name.clone(), frame.method.clone(), head)).is_some_and(|known| known.times >= SEPARATE_SEARCHES)
    }

    /// Gives the path, at the head of the loop `due` or on its way there past the bound, the loop's invariant.
    pub(super) fn cover(&mut self, path: &mut Path, due: &Due) -> Step {
        let frame = path.frames.last().expect("a frame");
        let what = format!("{}.{} at pc {}", frame.class.name.replace('/', "."), frame.method, due.head);
        Ok(self.covered(path, due.head, due.from)?.map(|why| End::Unwound(format!("{what}; no invariant was found that covers its further iterations: {why}{}", due.offered))))
    }

    /// A nonterminating concrete initializer cannot be justified by assuming
    /// termination. Record the usual trip evidence and stop at the cap.
    pub(super) fn initializer_limit(&mut self, path: &Path, head: u32, from: u32) -> Step {
        let offered = self.exhaust(path, head, from);
        let f = path.frames.last().expect("a frame");
        Ok(Some(End::Unwound(format!("{}.{} at pc {head}, concrete initializer limit {INITIALIZER_EDGES}{offered}",
            f.class.name.replace('/', "."), f.method))))
    }

    /// Mark *all* active loops, including callers waiting on the current
    /// helper. If a late iteration first becomes symbolic after using the
    /// concrete initializer allowance past the ordinary budget, stop before
    /// using that operand. Loops already handed to ordinary invariant synthesis
    /// (such as a concrete initializer reached on a loose path) are not marked
    /// extended and keep their normal invariant path.
    pub(super) fn symbolic_initializer_step(&mut self, path: &mut Path) -> Result<(), Stop> {
        for frame in path.frames.iter_mut().rev().take_while(|f| f.in_initializer) {
            let pc = frame.pc();
            for &(head, last) in &frame.code.loops {
                if head <= pc && pc <= last && frame.symbolic_heads.insert(head)
                    && frame.extended_heads.contains(&head)
                {
                    self.record_exhaustion(frame, head, true, None);
                    return Err(Stop::Budget(format!(
                        "a loop was not fully unwound with --unwind {} ({}.{} at pc {head}, initializer became symbolic)",
                        self.unwind, frame.class.name.replace('/', "."), frame.method)));
                }
            }
        }
        Ok(())
    }

    /// Records that the unwinding of the loop headed at `head` ran out on this path ([`Exhausted`]), and gives
    /// what a verdict that ends there adds to its reason: `; the loop goes round 65 times: --unwind 65 covers it`,
    /// or nothing where the count is no constant. A loop met again keeps its count where the path says the same,
    /// and has none where two paths differ. On a path that is past another loop's invariant, or in an iteration
    /// run to find one, the state is not one a run is in: the loop is recorded, and a count is not read there.
    fn exhaust(&mut self, path: &Path, head: u32, from: u32) -> String {
        let frame = path.frames.last().expect("a frame");
        let exact = !path.loose && path.probing.is_none() && self.indexed.is_none();
        let counted = if exact { self.trips(path, head, from) } else { None };
        self.record_exhaustion(frame, head, exact, counted)
    }

    fn record_exhaustion(&mut self, frame: &Frame, head: u32, exact: bool, counted: Option<(u64, u64)>) -> String {
        let key = (frame.class.name.clone(), frame.method.clone(), head);
        let line = frame.code.index.get(&head).and_then(|&at| frame.code.lines[at]);
        let found = Exhausted { class: frame.class.name.replace('/', "."), method: frame.method.clone(), pc: head, line, unwind: self.unwind, trips: counted.map(|(trips, _)| trips), covering_unwind: counted.and_then(|(_, edges)| u32::try_from(edges).ok()) };
        let said = match (found.trips, found.covering_unwind) {
            (Some(trips), Some(unwind)) => format!("; the loop goes round {trips} time{}: --unwind {unwind} covers it", if trips == 1 { "" } else { "s" }),
            _ => String::new(),
        };
        match self.exhausted.entry(key) {
            std::collections::btree_map::Entry::Vacant(entry) => {
                entry.insert(found);
            }
            std::collections::btree_map::Entry::Occupied(mut entry) => {
                if exact && (entry.get().trips, entry.get().covering_unwind) != (found.trips, found.covering_unwind) {
                    let kept = entry.get_mut();
                    kept.trips = None;
                    kept.covering_unwind = None;
                }
            }
        }
        said
    }

    /// How often the loop headed at `head` goes round from its entry, and how many back edges that takes, where the
    /// code says so and the state the path is in makes it a constant: the path has just taken the back edge at
    /// `from` once more than the bound allows. Read off two shapes, which are what javac writes:
    ///
    /// - **tested at its head** (`for`, `while`): the head loads the counter and a number that no iteration
    ///   changes (a constant, an `int` local the loop does not write, the length of an array a local the loop does
    ///   not write holds), and leaves the loop on comparing them; the loop's one back edge is a `goto` right after
    ///   the counter's one `iinc`, and nothing jumps to that `goto` past the `iinc`.
    /// - **tested at its end** (`do … while`): the back edge is the comparison, right after the counter's `iinc`,
    ///   and nothing jumps to the test past the `iinc`.
    ///
    /// The counter is then followed, as the `int` it is, from the value it has now to where the test fails. A loop
    /// may leave earlier (a `break`, a `return`, an exception): the count is the most it goes round, which is what a
    /// bound has to cover. None for any other shape, a counter or a limit that is no constant in this state, and a
    /// counter that does not leave within [`MOST_TRIPS`].
    pub(super) fn trips(&self, path: &Path, head: u32, from: u32) -> Option<(u64, u64)> {
        use crate::classfile::bytecode::Kind;
        let frame = path.frames.last()?;
        let code = &frame.code;
        let (first, last) = (*code.index.get(&head)?, *code.index.get(&from)?);
        if first > last || code.loops.iter().find(|(h, _)| *h == head).map(|(_, l)| *l) != Some(from) {
            return None;
        }
        let insns = &code.insns;
        // One way back to the head: the edge just taken.
        if (first..last).any(|at| insns[at].targets().contains(&head)) {
            return None;
        }
        let taken = u64::from(*frame.back_edges.get(&head)?);
        let written = |slot: u16| (first..=last).any(|at| matches!(insns[at], Insn::Store(_, s) | Insn::IInc(s, _) if s == slot));
        let constant = |slot: u16| match frame.locals.get(usize::from(slot)) {
            Some(Some(Val::I(bits))) => self.b.constant_value(bits).and_then(|v| i32::try_from(v).ok()),
            _ => None,
        };
        // The counter: an int local that exactly one `iinc` of the loop writes, by a step that is not zero.
        let counter = |slot: u16| {
            let mut steps = (first..=last).filter_map(|at| match insns[at] {
                Insn::IInc(s, by) if s == slot => Some(Some((at, i32::from(by)))),
                Insn::Store(_, s) if s == slot => Some(None),
                _ => None,
            });
            match (steps.next(), steps.next()) {
                (Some(Some((at, by))), None) if by != 0 => Some((at, by)),
                _ => None,
            }
        };
        // The operand whose last instruction is at `at`: what it is, and where it begins.
        let operand = |at: usize| -> Option<(Operand, usize)> {
            match insns.get(at)? {
                Insn::IConst(value) => Some((Operand::Fixed(*value), at)),
                Insn::Load(Kind::Int, slot) if written(*slot) => counter(*slot).map(|(_, by)| (Operand::Counter(*slot, by), at)),
                Insn::Load(Kind::Int, slot) => constant(*slot).map(|value| (Operand::Fixed(value), at)),
                Insn::ArrayLength => match insns.get(at.checked_sub(1)?)? {
                    Insn::Load(Kind::Ref, slot) if !written(*slot) => match frame.locals.get(usize::from(*slot)) {
                        Some(Some(Val::R(Some(o)))) => {
                            let length = &path.objects.get(*o)?.array.as_ref()?.length;
                            self.b.constant_value(length).and_then(|v| i32::try_from(v).ok()).map(|value| (Operand::Fixed(value), at - 1))
                        }
                        _ => None,
                    },
                    _ => None,
                },
                _ => None,
            }
        };
        // The operands a comparison at `at` takes, the second read first.
        let compared = |at: usize| -> Option<(Operand, Operand, Cond, u32, usize)> {
            match insns.get(at)? {
                Insn::IfICmp(cond, target) => {
                    let (second, begins) = operand(at.checked_sub(1)?)?;
                    let (one, begins) = operand(begins.checked_sub(1)?)?;
                    Some((one, second, *cond, *target, begins))
                }
                Insn::If(cond, target) => {
                    let (one, begins) = operand(at.checked_sub(1)?)?;
                    Some((one, Operand::Fixed(0), *cond, *target, begins))
                }
                _ => None,
            }
        };
        let targeted = |at: usize| (first..=last).any(|other| insns[other].targets().contains(&code.pcs[at])) || code.handlers.iter().any(|h| u32::from(h.handler_pc) == code.pcs[at]);
        // (the comparison's operands and condition, whether the loop goes on when it holds, the counter's first
        // value the test sees from here, and whether the test is at the loop's end)
        let (one, second, cond, stays_when, at_end) = match insns[last] {
            // Tested at its head: `head: load, load, if_icmp<leave> out; …; iinc; goto head`.
            Insn::Goto(_) => {
                let test = (first..last).find(|&at| matches!(insns[at], Insn::IfICmp(..) | Insn::If(..)))?;
                let (one, second, cond, target, begins) = compared(test)?;
                let outside = target > from || target < head;
                if begins != first || !outside || !matches!(insns.get(last.checked_sub(1)?)?, Insn::IInc(..)) || targeted(last) {
                    return None;
                }
                (one, second, cond, false, false)
            }
            // Tested at its end: `head: …; iinc; load, load, if_icmp<stay> head`.
            Insn::IfICmp(..) | Insn::If(..) => {
                let (one, second, cond, _, begins) = compared(last)?;
                if !matches!(insns.get(begins.checked_sub(1)?)?, Insn::IInc(..)) || targeted(begins) {
                    return None;
                }
                (one, second, cond, true, true)
            }
            _ => return None,
        };
        let (slot, by, limit, counter_first) = match (one, second) {
            (Operand::Counter(slot, by), Operand::Fixed(limit)) => (slot, by, limit, true),
            (Operand::Fixed(limit), Operand::Counter(slot, by)) => (slot, by, limit, false),
            _ => return None,
        };
        // The `iinc` is the one right before the back edge or the test: it runs once in every iteration.
        let (stepped, _) = counter(slot)?;
        let expected = if at_end { compared(last)?.4.checked_sub(1)? } else { last.checked_sub(1)? };
        if stepped != expected {
            return None;
        }
        let stays = |value: i32| {
            let holds = if counter_first { cond.holds(value.cmp(&limit)) } else { cond.holds(limit.cmp(&value)) };
            holds == stays_when
        };
        // At its head the test sees the counter as it is now; at its end the counter as it is now has passed it,
        // and the next test sees it one step on.
        let mut value = constant(slot)?;
        if at_end {
            value = value.wrapping_add(by);
        }
        let mut more = 0u64;
        while stays(value) {
            more += 1;
            if more > MOST_TRIPS {
                return None;
            }
            value = value.wrapping_add(by);
        }
        let edges = taken + more;
        // A loop tested at its end goes round once before its first test, unless it is entered at the test (a `for`
        // some compilers write that way: a `goto` to the test right before the head).
        let entered_at_test = at_end && first.checked_sub(1).is_some_and(|before| matches!(insns[before], Insn::Goto(target) if code.index.get(&target) == compared(last).map(|c| c.4).as_ref()));
        Some((if at_end && !entered_at_test { edges + 1 } else { edges }, edges))
    }

    /// Whether the path is at the head of a loop that needed an invariant before in this run, entered afresh, on
    /// a path that is past a summarized loop already: the loop is then given its invariant at once, of all its
    /// iterations, and not unwound to the bound first. A loop of many iterations inside one of many more (a key
    /// schedule's, run for each of a hash's rounds) is otherwise unwound to the bound each time the outer one
    /// goes round. Where no invariant is found the loop is unwound as any other. In a pair of versions the loop is
    /// one this path summarized since its version began ([`Path::summarized`]), so that whether a loop is given its
    /// invariant at its entry or past the bound is the same on both sides, and their states tie ([`ties`]).
    pub(super) fn summarize_at_entry(&mut self, path: &mut Path) -> Result<bool, Stop> {
        if !path.loose || self.known_loops.is_empty() {
            return Ok(false);
        }
        let frame = path.frames.last().expect("a frame");
        let pc = frame.pc();
        let known = match &self.previous {
            Some(previous) => path.summarized.contains(&(ties::unprefixed(&frame.class.name, previous), frame.method.clone(), pc)),
            None => self.known_loops.contains_key(&(frame.class.name.clone(), frame.method.clone(), pc)),
        };
        if !frame.code.loops.iter().any(|(head, _)| *head == pc) || frame.back_edges.contains_key(&pc) || frame.summarized.contains(&pc) || !known {
            return Ok(false);
        }
        if self.covered(path, pc, pc)?.is_some() {
            path.frames.last_mut().expect("a frame").back_edges.insert(pc, 0);
            return Ok(false);
        }
        Ok(true)
    }

    /// Finds an invariant of the iterations of the loop headed at `head` from the state `path` is in, and leaves
    /// the path at the head in the state that stands for them all: `Some` with why, where none was found, the
    /// path as it was.
    fn covered(&mut self, path: &mut Path, head: u32, from: u32) -> Result<Option<String>, Stop> {
        let depth = path.frames.len();
        let frame = path.frames.last().expect("a frame");
        let what = format!("{}.{} at pc {head}", frame.class.name.replace('/', "."), frame.method);
        let known = (frame.class.name.clone(), frame.method.clone(), head);
        let unwound = |why: String| -> Result<Option<String>, Stop> { Ok(Some(why)) };
        let Some(&at) = frame.code.index.get(&head) else { return unsupported(format!("jump to no instruction at pc {head}")) };
        let last = frame.code.loops.iter().find(|(h, _)| *h == head).map_or(from, |(_, last)| *last);
        if !frame.stack.is_empty() {
            return unwound("a value is on the operand stack at its head".into());
        }
        // What an iteration computes is mostly not what is asked of it: the solver is given a gate when asked.
        self.b.defer();
        let mut base = path.clone();
        base.resumed = false;
        let top = base.frames.last_mut().expect("a frame");
        top.at = at;
        top.forget_dead();
        // On the main path of a pair of versions, a state whose key a summary was made from goes on as that one.
        let tie = if self.indexed.is_none() { self.state_key(&base) } else { None };
        if let Some(tie) = &tie {
            if let Some(tied) = self.reused(&base, tie)? {
                let (written, ends) = tied.1;
                if !ends {
                    self.assumed.insert(format!("the loop of {what} ends: no local of its frame was found that every iteration leaves greater, or every iteration leaves less, so what is proved holds of the runs in which it ends"));
                }
                self.loops.insert(what);
                let Known { failed, times, .. } = self.known_loops.get(&known).cloned().unwrap_or_default();
                self.known_loops.insert(known, Known { written, failed, times });
                *path = tied.0;
                self.passed(path, head);
                return Ok(None);
            }
        }
        // What the loop wrote the last time it was summarized, where the state holds such a place, and no
        // candidate of a shape an iteration did not keep then. A place of an object nothing reachable holds (an
        // array an earlier call of the loop's method made and dropped) is one no iteration writes: it is left out,
        // and a loop entered once for each of many calls does not carry every earlier call's arrays.
        let Known { mut written, failed, times } = self.known_loops.get(&known).cloned().unwrap_or_default();
        self.write_zeros(&mut base, &written);
        let here = by_allocation(&base);
        let held = reachable(&base);
        written.retain(|place, was| match place {
            Place::Local(slot) => base.frames.last().and_then(|f| f.locals.get(*slot)).and_then(|v| v.as_ref()).and_then(kind) == Some(*was),
            Place::Field(made, key) => held.contains(made) && here.get(made).and_then(|&o| base.objects[o].fields.get(key)).and_then(kind) == Some(*was),
            Place::Static(class, name) => base.statics.get(&(class.clone(), name.clone())).and_then(kind) == Some(*was),
            Place::Cells(made) => held.contains(made) && here.get(made).is_some_and(|&o| base.objects[o].class.starts_with('[') && base.objects[o].array.as_ref().is_some_and(|a| cell_width(&a.element) == was.0)),
        });
        let mut failed = failed;
        let mut numbers = self.numbers(&base, &written);
        let mut candidates = if written.is_empty() { Vec::new() } else { self.candidates(&base, &written, &numbers, &failed) };
        // The candidates of a loop summarized before are mostly kept: whether they hold now is asked first, and
        // not after an iteration from a state that takes them for granted.
        if !candidates.is_empty() {
            candidates = self.shown(&base, &numbers, &failed, candidates)?;
        }
        for _ in 0..MOST_ROUNDS {
            // What this round's iteration takes for granted. The loop's invariant is a set that is still this one at the
            // round's end: a candidate dropped was granted, and one stated since was not.
            let granted = candidates.clone();
            // The state an iteration starts in: what is written any value the candidates allow.
            let mut start = base.clone();
            let any = self.havoc(&mut start, &written, None);
            self.couple(&mut start, &any, &candidates);
            let there = by_allocation(&start);
            for candidate in &candidates {
                match self.holds(&start, &there, candidate) {
                    Some(TRUE) | None => {}
                    Some(lit) => start.cond.push(lit),
                }
            }
            // Inputs that take the path to the state it starts in, with no question to the solver: the ones that
            // take the path to the state it is in, what is written set to what that state holds (which the
            // candidates hold of), and, but for the first, the cells no candidate speaks of and everything the
            // path has not asked about drawn anew ([`Model::salted`]). An iteration from each shows what it does
            // not keep (what a cipher computes from a table is not negative in one state and negative in the
            // next). Where none of them is one, the solver gives the first.
            let assumed = start.cond[base.cond.len()..].to_vec();
            let mut models = Vec::new();
            for k in 0..MOST_MODELS as u64 / 2 {
                let Some(mut model) = base.models.get(k as usize % base.models.len().max(1)).cloned() else { break };
                if k > 0 {
                    model = model.salted(k.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ self.b.variables() as u64);
                }
                for (old, new, stated, _) in &any {
                    if *stated || k == 0 {
                        self.b.carry(&mut model, old, new);
                    }
                }
                if assumed.iter().all(|&lit| self.b.holds(&mut model, lit)) {
                    models.push(model);
                }
            }
            if models.is_empty() {
                if !self.solve(&start.cond)? {
                    return unwound("the state it is in after the bound is one no input reaches".into());
                }
                models.push(self.b.snapshot());
            }
            start.models = models;
            let mut probe = start.clone();
            probe.probing = Some(Probe { depth, head, last });
            probe.loose = true;
            probe.frames.last_mut().expect("a frame").summarized.insert(head);
            let Some((backs, indexed)) = self.iterate(probe)? else {
                return unwound("an iteration from the states it may be in meets a gap, or a loop inside it that is not covered".into());
            };
            let mut grew = false;
            for back in &backs {
                // A class met for the first time in the loop, whose initialization runs nothing, is as well met before it.
                if back.classes != base.classes {
                    let mut alike = [base.clone(), back.clone()];
                    self.initialise_alike(&mut alike);
                    let [before, after] = alike;
                    if before.classes == after.classes {
                        base = before;
                        grew = true;
                        continue;
                    }
                }
                match differences(&start, back, |object| self.written_whole(object)) {
                    Ok(places) => {
                        for (place, kind) in places {
                            grew |= written.insert(place, kind).is_none();
                        }
                    }
                    Err(why) => return unwound(why),
                }
            }
            if grew {
                self.write_zeros(&mut base, &written);
                numbers = self.numbers(&base, &written);
                candidates = self.candidates(&base, &written, &numbers, &failed);
                continue;
            }
            // An index into an array is a candidate of a number the iteration used as one into that array. The
            // iteration ran from a state that took every candidate for granted: one dropped is another round.
            candidates.retain(|candidate| match &candidate.form {
                Form::Index(array) if !self.scalar(&start, &there, &candidate.of).is_some_and(|value| indexed.iter().any(|(made, index)| made == array && *index == value)) => {
                    failed.insert((candidate.of.clone(), candidate.form.shape()));
                    false
                }
                _ => true,
            });
            // What the states back at the head keep, one state after the other: every candidate of the state in one
            // question, and the ones it fails dropped, by the inputs that come back there before the solver is
            // asked. A state is reached under the start's condition and what the iteration took on its way, which
            // are the question's own terms: over all the states at once they would be a choice the solver has to
            // make. What a state was shown to keep it keeps when another drops candidates.
            let mut weakened: Vec<Candidate> = Vec::new();
            let mut dropped: Vec<Candidate> = Vec::new();
            for back in &backs {
                let there = by_allocation(back);
                let mut models = back.models.clone();
                let mut asked = Asked::default();
                loop {
                    let mut lits = Vec::with_capacity(candidates.len());
                    let mut broken: Vec<(Candidate, Option<Model>)> = Vec::new();
                    candidates.retain(|candidate| {
                        let lit = self.holds(back, &there, candidate).unwrap_or(FALSE);
                        let by = models.iter_mut().find_map(|model| (!self.b.holds(model, lit)).then(|| model.clone()));
                        if lit != FALSE && by.is_none() {
                            lits.push(lit);
                            return true;
                        }
                        broken.push((candidate.clone(), by));
                        false
                    });
                    for (candidate, model) in broken {
                        failed.insert((candidate.of.clone(), candidate.form.shape()));
                        let instead = model.map_or(Vec::new(), |mut model| self.weakened(&numbers, back, &mut model, &failed, &candidate));
                        if instead.is_empty() {
                            dropped.push(candidate);
                        }
                        weakened.extend(instead);
                    }
                    match self.failing(&back.cond, &lits, &mut asked)? {
                        Failing::Nothing => break,
                        Failing::By(model) => models = vec![model],
                        Failing::Open(lit) => {
                            models.clear();
                            let mut at = 0..;
                            candidates.retain(|candidate| {
                                let open = lits[at.next().expect("a number")] == lit;
                                if open {
                                    failed.insert((candidate.of.clone(), candidate.form.shape()));
                                }
                                !open
                            });
                        }
                    }
                }
            }
            // An iteration that takes more for granted may keep what this one broke: a flag is set only at the end of
            // the source once the count beside it is known to be the position. The relations dropped have another round.
            weakened.retain(|candidate| !candidates.iter().any(|c| c.says(candidate)));
            if !weakened.is_empty() {
                weakened.extend(dropped.into_iter().filter(|candidate| candidate.form.names_another()));
            }
            for candidate in weakened {
                if !candidates.iter().any(|c| c.says(&candidate)) {
                    failed.remove(&(candidate.of.clone(), candidate.form.shape()));
                    candidates.push(candidate);
                }
            }
            let settled = |candidates: &[Candidate]| candidates.len() == granted.len() && candidates.iter().zip(&granted).all(|(c, g)| c.says(g));
            if !settled(&candidates) {
                continue;
            }
            // What an iteration keeps holds from here on if it holds now: of every input that takes the path.
            candidates = self.shown(&base, &numbers, &failed, candidates)?;
            if !settled(&candidates) {
                continue;
            }
            // Inductive: the path goes on from the head in the state that stands for every later iteration.
            let ends = self.ends(&start, &backs, &written)?;
            if !ends {
                self.assumed.insert(format!("the loop of {what} ends: no local of its frame was found that every iteration leaves greater, or every iteration leaves less, so what is proved holds of the runs in which it ends"));
            }
            for candidate in &candidates {
                if let Some(relation) = self.relation(&base, &here, candidate) {
                    self.relations.insert(format!("{what}: {relation}"));
                }
            }
            self.loops.insert(what);
            // A number kept an index into an array is used as one, for a loop this one is inside.
            if self.indexed.is_some() {
                for candidate in &candidates {
                    if let Form::Index(made) = candidate.form {
                        let value = self.scalar(&base, &here, &candidate.of).expect("a number");
                        if self.b.constant_value(&value).is_none() {
                            self.indexed.as_mut().expect("some").push((made, value));
                        }
                    }
                }
            }
            // A relation stated with an excuse stands or falls with the ones beside it, which the next state may have.
            failed.retain(|(_, form)| !matches!(form, Form::Either(..)));
            self.known_loops.insert(known, Known { written: written.clone(), failed, times: times + 1 });
            if let (Some((state, numbers)), Some(previous)) = (&tie, self.previous.clone()) {
                let terms = Terms::new(&previous, numbers);
                let written: Option<Vec<_>> = written.iter().map(|(place, kind)| Some((terms.place_out(place)?, *kind))).collect();
                let candidates: Option<Vec<_>> = candidates.iter().map(|c| Some(Candidate { of: terms.scalar_out(&c.of)?, form: terms.form_out(&c.form)?, shown: true })).collect();
                if let (Some(written), Some(candidates)) = (written, candidates) {
                    self.ties.summaries.entry(*state).or_insert(Summary { written, candidates, ends, cond: base.cond.clone() });
                }
            }
            *path = match self.tie(&base, &written, &candidates)? {
                Some(tied) => tied,
                None => start,
            };
            self.passed(path, head);
            return Ok(None);
        }
        unwound(format!("none was found in {MOST_ROUNDS} rounds"))
    }

    /// Marks the path as past the loop headed at `head` of its top frame, which an invariant covers.
    fn passed(&mut self, path: &mut Path, head: u32) {
        path.loose = true;
        let frame = path.frames.last_mut().expect("a frame");
        frame.summarized.insert(head);
        if let Some(previous) = &self.previous {
            let at = (ties::unprefixed(&frame.class.name, previous), frame.method.clone(), head);
            if !path.summarized.contains(&at) {
                Rc::make_mut(&mut path.summarized).insert(at);
            }
        }
    }

    /// The state the path goes on from past the loop: `start`, the state the invariant was shown of, with the bits
    /// of what the loop writes named by the state `base` at its head where that state has a key ([`ties`]), so that
    /// a summary of the same code from the same state, on the other side of a pair of versions, goes on from the
    /// same values. The invariant is stated of them as of `start`'s. Where no input takes the path in that state
    /// (bits named before, which the path has said things of), it is `start`, untied.
    fn tie(&mut self, base: &Path, written: &BTreeMap<Place, (usize, bool)>, candidates: &[Candidate]) -> Result<Option<Path>, Stop> {
        let Some(tie) = self.state_key(base) else { return Ok(None) };
        let mut tied = base.clone();
        let any = self.havoc(&mut tied, written, Some(&tie));
        let there = by_allocation(&tied);
        for candidate in candidates {
            match self.holds(&tied, &there, candidate) {
                Some(TRUE) | None => {}
                Some(lit) => tied.cond.push(lit),
            }
        }
        let assumed = tied.cond[base.cond.len()..].to_vec();
        let mut models = Vec::new();
        for model in &base.models {
            let mut model = model.clone();
            for (old, new, _, made) in &any {
                if *made {
                    self.b.carry(&mut model, old, new);
                }
            }
            if assumed.iter().all(|&lit| self.b.holds(&mut model, lit)) {
                models.push(model);
            }
        }
        if models.is_empty() {
            if !self.solve(&tied.cond)? {
                return Ok(None);
            }
            models.push(self.b.snapshot());
        }
        tied.models = models;
        Ok(Some(tied))
    }

    /// The state the path goes on from past the loop where a summary was made from a state of the key `tie` that
    /// `base` is in ([`Summary`]), on this path or the other side's, with what the loop writes and whether it is
    /// shown to end: the summary's places and invariant in `base`'s terms, tied as that summary's were ([`tie`]).
    /// `None` where none was, or where it does not carry over: a place or candidate `base` has no terms for, a
    /// path condition that does not hold every literal the summary was proved under, or a tied state no input
    /// takes the path in. An iteration from a state of one key runs the same code on the same values (the same
    /// bits) and writes the same places, so the invariant shown inductive under the summary's condition is
    /// inductive under a condition that has it, and holds at the head where it held at the other's.
    #[allow(clippy::type_complexity)]
    fn reused(&mut self, base: &Path, tie: &(u64, HashMap<u64, i64>)) -> Result<Option<(Path, (BTreeMap<Place, (usize, bool)>, bool))>, Stop> {
        let (Some(summary), Some(previous)) = (self.ties.summaries.get(&tie.0).cloned(), self.previous.clone()) else { return Ok(None) };
        let had: HashSet<Lit> = base.cond.iter().copied().collect();
        if !summary.cond.iter().all(|lit| had.contains(lit)) {
            return Ok(None);
        }
        let terms = Terms::new(&previous, &tie.1);
        let here = by_allocation(base);
        let written: Option<BTreeMap<_, _>> = summary.written.iter().map(|(place, kind)| Some((terms.place_in(base, &here, place)?, *kind))).collect();
        let candidates: Option<Vec<_>> = summary.candidates.iter().map(|c| Some(Candidate { of: terms.scalar_in(base, &here, &c.of)?, form: terms.form_in(base, &here, &c.form)?, shown: true })).collect();
        let (Some(written), Some(candidates)) = (written, candidates) else { return Ok(None) };
        let Some(tied) = self.tie(base, &written, &candidates)? else { return Ok(None) };
        self.ties.reused += 1;
        Ok(Some((tied, (written, summary.ends))))
    }

    /// The candidates among `candidates` that hold in the state `base`, of every input that takes the path there: one
    /// question for them all, and where an input fails some, those dropped, or stated again with an excuse
    /// ([`Engine::weakened`]), and the rest asked again.
    fn shown(&mut self, base: &Path, known: &[Number], failed: &BTreeSet<(Scalar, Form)>, candidates: Vec<Candidate>) -> Result<Vec<Candidate>, Stop> {
        let here = by_allocation(base);
        let mut kept: Vec<(Candidate, Lit)> = Vec::with_capacity(candidates.len());
        for candidate in candidates {
            let lit = if candidate.shown { Some(TRUE) } else { self.holds(base, &here, &candidate) };
            kept.extend(lit.filter(|&lit| lit != FALSE).map(|lit| (candidate, lit)));
        }
        let mut asked = Asked::default();
        loop {
            let lits: Vec<Lit> = kept.iter().map(|(_, lit)| *lit).collect();
            let mut model = match self.failing(&base.cond, &lits, &mut asked)? {
                Failing::Nothing => break,
                Failing::By(model) => model,
                Failing::Open(open) => {
                    kept.retain(|(_, lit)| *lit != open);
                    continue;
                }
            };
            let mut broken = Vec::new();
            kept.retain(|(candidate, lit)| {
                let holds = self.b.holds(&mut model, *lit);
                if !holds {
                    broken.push(candidate.clone());
                }
                holds
            });
            for candidate in broken {
                for weaker in self.weakened(known, base, &mut model, failed, &candidate) {
                    let lit = self.holds(base, &here, &weaker).filter(|&lit| lit != FALSE);
                    if let Some(lit) = lit.filter(|_| !kept.iter().any(|(c, _)| c.says(&weaker))) {
                        kept.push((weaker, lit));
                    }
                }
            }
        }
        Ok(kept.into_iter().map(|(candidate, _)| Candidate { shown: true, ..candidate }).collect())
    }

    /// An input that takes the path condition `cond` and fails one of `lits`. They are asked about together, for a little
    /// of the solver's work: that is one question where there would be many, and mostly an easy one. Where it is not, each
    /// is asked about by itself: which of eleven relations between counters an input breaks got no answer in 180,000
    /// conflicts, and the eleven one by one took a thousand. One with no quick answer waits for the others, since an input
    /// that fails one of them may fail it too, and then has as much work as the run so far. One that still gets none is
    /// given up, and the others stand. `asked` is what was found out so far.
    fn failing(&mut self, cond: &[Lit], lits: &[Lit], asked: &mut Asked) -> Result<Failing, Stop> {
        let mut open: Vec<Lit> = lits.iter().copied().filter(|lit| *lit != TRUE && !asked.held.contains(lit)).collect();
        if open.is_empty() {
            return Ok(Failing::Nothing);
        }
        let mut assumptions = cond.to_vec();
        if self.witness_budget.is_some() || !asked.apart {
            assumptions.push(-self.b.all(&open));
            let answer = if self.witness_budget.is_some() { Some(self.solve(&assumptions)?) } else { self.within(&assumptions, TOGETHER)? };
            match answer {
                Some(true) => return Ok(Failing::By(self.b.snapshot())),
                Some(false) => return Ok(Failing::Nothing),
                None => asked.apart = true,
            }
            assumptions.pop();
        }
        for quick in [true, false] {
            let mut waiting = Vec::new();
            for lit in open {
                let work = if quick { PROBE_CONFLICTS } else { self.b.work().max(ALONE) };
                assumptions.push(-lit);
                match self.within(&assumptions, work)? {
                    Some(true) => return Ok(Failing::By(self.b.snapshot())),
                    Some(false) => {
                        asked.held.insert(lit);
                    }
                    None if quick => waiting.push(lit),
                    None => return Ok(Failing::Open(lit)),
                }
                assumptions.pop();
            }
            open = waiting;
        }
        Ok(Failing::Nothing)
    }

    /// Whether the loop is shown to end: a local among `written` that every state back at the head holds strictly
    /// greater than `start` does, or every one strictly less, as a signed number.
    fn ends(&mut self, start: &Path, backs: &[Path], written: &BTreeMap<Place, (usize, bool)>) -> Result<bool, Stop> {
        if backs.is_empty() {
            return Ok(true);
        }
        let there = by_allocation(start);
        for place in written.keys() {
            let Place::Local(slot) = place else { continue };
            let scalar = Scalar::Local(*slot);
            let Some(before) = self.scalar(start, &there, &scalar) else { continue };
            'direction: for grows in [true, false] {
                for back in backs {
                    let Some(after) = self.scalar(back, &by_allocation(back), &scalar) else { continue 'direction };
                    if after.len() != before.len() {
                        continue 'direction;
                    }
                    let moved = if grows { self.b.slt(&before, &after) } else { self.b.slt(&after, &before) };
                    if moved == TRUE {
                        continue;
                    }
                    let mut assumptions = back.cond.clone();
                    assumptions.push(-moved);
                    if self.solve(&assumptions)? {
                        continue 'direction;
                    }
                }
                return Ok(true);
            }
        }
        Ok(false)
    }
}
