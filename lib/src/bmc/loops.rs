//! A loop that goes round more often than the bound, covered by an invariant the engine finds and proves.
//!
//! Unwinding stops at `--unwind` iterations per entry of a loop, and a path that needs more used to end the run
//! with no verdict. A hash that runs its key schedule `2^cost` times (bcrypt's `crypt_raw`), or a table of 1024
//! words filled two at a time, is beyond any bound, and what a claim needs of such a loop is often little: that it
//! throws nothing and leaves the arrays the length they were. The engine looks for an invariant of such a loop's
//! iterations and goes on from it: of all of them, where the loop is entered, if the run is one that does so
//! ([`Past::FromEntry`]), and otherwise of the further ones, where a path takes the back edge once more than the
//! bound allows. Which is tried when is said in [`crate::attempts`].
//!
//! 1. **What the loop writes.** One iteration is run from the state the path is in, and then from that state with
//!    everything an iteration wrote set to any value, until an iteration writes nothing else. What is written is
//!    read off the states, not off the code ([`differences`]): a local of the loop's frame, a field or a static
//!    field that holds a number, the cells of an array of numbers, and its length where an iteration put another
//!    array in its place. A loop that changes a String builder's content is not covered, and stays unwound.
//! 2. **What refers to what.** An iteration that leaves a reference changed (a stream that makes its buffer at the
//!    first read) leaves a state of another structure. Each structure the head is met in has an invariant of its
//!    own ([`Stands`]), for up to [`MOST_STRUCTURES`]. A class that an iteration is the first to use is initialized
//!    before the loop where no instruction can tell the difference ([`Engine::initialise_early`]). Where one could,
//!    the state after it is one of another structure too.
//! 3. **What stays true.** Candidates are stated of each number written that is a local, a field, an array's length
//!    or a cell of an array of at most [`SMALL_ARRAY`] cells: it is at least, or at most, the constant it is now,
//!    or within a bound that the loop's code names or that a flag, a byte or a char has; its lowest one, two or three bits are what they are now; it
//!    is not negative; it is what it was, or no less, or no more; it is an index into an array the frame holds (a local of it, or a field of
//!    an object that is one). And of two numbers it is stated that they stay as far apart as they are, or add up to
//!    the same, that one is at most the other, or at most a few times the loop's counter ([`Engine::related`]): a
//!    wrapper's count and its source's position, a start and what is left, a counter and its limit. A distance or a
//!    flag's value that only some inputs have is stated with what the others have instead ([`excuses`]): the count
//!    is the position, or the source has ended. What the loop's code compares is tried first, since that is what its state mostly
//!    depends on ([`Engine::pairs`]). Where arrays may have any length, what it asks of a number beside a constant is stated of it
//!    ([`answers`]), and of two that the one gives this answer or the other that ([`limits`]): once the last skip gave something,
//!    something is left to skip. There it is also stated of three numbers that what they come to stays ([`threes`]): what was read is
//!    the source's position less what the buffer has left, which is read off what became of them in the inputs that were followed. A
//!    difference of two numbers that an iteration computes (`limit -
//!    position`, before it reads) is a number too, for up to [`MOST_COMPUTED`] of them, so that a third number is
//!    compared with it: what is left to deliver is at most what the window holds ([`Scalar::Less`]). A few inputs are
//!    followed round the loop before any of this is stated, and nothing is that one of the states they come back in breaks
//!    ([`followed`]). An iteration is run from the state with what is written set to any
//!    value the candidates allow, and a candidate that a state back at the head may fail is dropped, until none is
//!    (Houdini's algorithm). What is left is an invariant by induction: it holds now, and an iteration from any
//!    state it holds of ends in one it holds of. Most candidates say what a few others say together. They are granted and
//!    shown with those, and the solver is asked about the few ([`Engine::implied_candidates`]).
//! 4. **What a broken one teaches.** A candidate that an iteration breaks may be stated again in another form: with
//!    an excuse that the states breaking it have ([`Engine::weakened`]), or of the numbers the iteration copied
//!    from ([`Engine::copied`]). A reset puts the mark in the position's place, so what is to hold of the position
//!    has to hold of the mark. Nothing dropped comes back without a new statement beside it, nor more than
//!    [`MOST_AGAIN`] times, and after [`LEARNING_ROUNDS`] rounds the search only drops. None of these statements is taken on trust: each has to
//!    hold of the state the path is in and of every way round an iteration.
//! 5. **Going on.** The path goes on from the head in that state: what is written any value the invariant allows,
//!    everything else as it is. The iteration that showed the invariant was run from this very state, so its paths are the ones
//!    that go on: those that left the loop, by its exit, a return or an exception, go on from where they left it, and one that
//!    came back to the head in a state that the head's state stands for has ended. One that came back in a state of another
//!    structure ends if another of the head's states stands for it, which the solver is asked ([`Engine::back_at`]), and has an
//!    invariant of its own looked for otherwise. One on which an assertion failed is a violation past this loop, and one that
//!    met a gap leaves the loop without an invariant. In the rounds before the last both are of states that a later round may know
//!    to leave out. Where no way leads back to the head, the state the loop was entered in goes through it once, and nothing it writes
//!    is any value. In a pair of versions the path goes on from the head.
//!
//! **A buffer filled from a text.** An array that an object holds, and that an iteration copies into from a caller's text of any
//! length, is a buffer ([`Engine::buffered`]). What the loop leaves in it is not any values but a piece of the text at its front
//! ([`fills::front`]). Where the piece begins and how long it is are numbers of the state, set to any value and stated of like the
//! loop's own ([`Scalar::From`], [`Scalar::Held`]). That it begins where the reader is in the text, less where it is in the buffer,
//! is stated of the numbers that the code goes by at the two arrays ([`Engine::places`]).
//!
//! **A piece that the loop lays down.** An array in which a loop puts one unit of such a text after the other, or one piece after the
//! other, holds a piece of the text from one place on, and everywhere else what it held ([`Engine::lay`]). Where the piece begins does
//! not change in the loop. It begins with what was laid down last where the loop goes on with that ([`Engine::goes_on`]), as a read of a
//! slice does that takes what is there first, and by a number that the state keeps, where one is the place ([`Engine::kept_as`]). How
//! long it is is a number of the state ([`Scalar::Laid`]), and that every write goes on with it a statement like any other
//! ([`Form::Whole`]). The units may be made wider on the way, as bytes are that become letters. A loop inside the loop goes on with the
//! piece as its own, and this one reads it back from what lies under it ([`fills::laid`]).
//!
//! The state the path goes on from stands for every state the loop may be in there, and for more: a
//! proof from it is a proof, and a violation found from it may be of a state no run reaches, which is why a
//! witness is run on the method (the interpreter, a JVM) before it is reported, as every witness is. On such a
//! path, and in the iterations run to find an invariant, a read at an index that is no constant, from an array of
//! more than [`LOOSE_CELLS`] cells, is any value, and a write at one leaves every cell any value from then on, as
//! a loop's writes to such an array do ([`Obj::unknown`]): a table looked up by a computed index (a cipher's
//! S-box) is not followed, which is again more states and never fewer.
//! An array the engine has no cells of keeps what is done to it after the loop, over a content of any values that the
//! loop left ([`fills`]).
//!
//! In a pair of versions the state the path goes on from is named by the state it was summarized from
//! ([`ties`]): a summary of the same code from the same state, on the other side or the same, goes on from the same
//! values, where each side's were free bits of its own. Such a summary is not looked for again: what the first
//! wrote and its invariant are taken over ([`Summary`]), where the path's condition holds every literal the first
//! was proved under. And a loop is given its invariant at its entry, without unwinding to the bound, only where
//! this path summarized it since its version began ([`Path::summarized`]), so that both versions do so at the same
//! points. For the same reason a pair has the plainer search: a loop has one structure, or stays unwound, and
//! nothing is stated with an excuse, of what a number was, or of what two add up to.
//!
//! **A short loop is followed.** Where a run is one that covers loops from their entry, a loop whose code says that it
//! goes round only a few times more than the bound is unwound all the same ([`Engine::ends_soon`]): a copy of eight
//! units into a buffer says what each of the eight is, and an invariant of numbers does not.
//!
//! **What is written** leaves out the places of objects nothing reachable holds: an array a method made and
//! dropped is never read or written again, and a loop entered once in each of many calls of its method would
//! otherwise carry every earlier call's arrays into its search ([`reachable`]).
//!
//! **That the loop ends** is shown apart: a local of the frame that an iteration leaves strictly greater, or
//! strictly less, as a signed number, on every way back to the head, and from every structure the head has. Such a
//! loop ends, since the local has finitely many values. Where no local does, the run says so among what it takes
//! for granted ([`Outcome::assumed`]): what was proved then holds of the runs in which the loop ends.

mod followed;
mod heaps;
mod stated;

pub(super) use followed::INNER_TURNS;
pub(super) use heaps::reachable;

use super::*;
use followed::*;
use heaps::*;
use stated::*;
use std::collections::{BTreeSet, HashSet};

/// The most rounds of running an iteration and dropping what it does not keep, before the loop is left unwound.
const MOST_ROUNDS: usize = 120;

/// How often a relation that an iteration broke has another round, where something else was learned in that one. What it takes
/// to keep it is mostly learned at once, and each round asks about every relation again.
const MOST_AGAIN: u8 = 2;

/// The rounds in which a statement an iteration breaks may be stated again with an excuse. After them the search only drops
/// statements, and settles on what is left.
const LEARNING_ROUNDS: usize = 60;

/// The most cells of an array whose cells a candidate is stated of, each on its own.
pub(super) const SMALL_ARRAY: usize = 4;

/// How much of the solver's work a question about all the candidates of a state together is given, in conflicts, before
/// each is asked about by itself ([`Engine::failing`]). Most of these questions take a few conflicts. Of the ones that take
/// thousands, the parts mostly take a few.
const TOGETHER: u64 = 500;

/// How often the inputs that a loop's first statements do not hold of are taken for samples before the first round.
const MOST_LEARNED: usize = 3;

/// How much work it is worth to see whether the other statements say one too ([`Engine::implied_candidates`]).
const IMPLIED: u64 = 100;

/// How many are asked about together where that question about all of them got no answer.
const PART: usize = 16;

/// The least that one of them is given once the others have their answers. A reader's count beside its source's position,
/// which its proof rests on, took 22,000 conflicts in an iteration.
const ALONE: u64 = 100_000;

/// The most numbers a loop writes, and the most it does not write, between which relations are stated. A loop that
/// writes more (a cipher's rounds) has more pairs than an iteration's proof is worth.
const MOST_RELATED: usize = 12;

/// The most differences an iteration computes that statements are made of ([`Scalar::Less`]), and the most that are noted
/// to choose them from.
const MOST_COMPUTED: usize = 4;
const MOST_NOTED: usize = 64;

/// How many of the states that inputs were followed to an iteration begins with as samples, and how far apart they are taken: a
/// prime, so that they are of different inputs and turns.
const MOST_CARRIED: usize = 24;
const SPREAD: usize = 7919;

/// How many inputs a search begins with at least, drawn from the ones known to take the path to the loop ([`Engine::varied`]).
const BEGINNINGS: usize = 12;

/// How long the texts of a short sample are, from and up to ([`Engine::short_samples`]).
const SHORT: [(i64, i64); 2] = [(1, 1), (3, 5)];

/// How many numbers that every sample has as the place in a text where a loop's piece begins are asked about ([`Engine::kept_as`]).
const MOST_KEPT: usize = 2;

/// The most ways in which it is stated where a buffer's piece of a text begins ([`Engine::places`]).
const MOST_PLACES: usize = 8;

/// How often a piece that a loop lays down in an array is broken and has another round, where something new was stated in that one.
const MOST_WHOLE: u8 = 12;

/// The most numbers of a loop's code that are taken for bounds of what it computes ([`bounds`]).
const MOST_NAMED: usize = 8;

/// The most cells that are followed one by one of an array in whose place an iteration puts another ([`Form::Fits`]).
const FOLLOWED: usize = 8;

/// How many paths have an invariant of one loop looked for on their own, before the ones that get to its head past
/// the bound wait there and are made one ([`Engine::waits`]).
const SEPARATE_SEARCHES: u32 = 1;

/// How many structures the state at a loop's head may have past the bound, each with an invariant of its own, before the
/// loop is left unwound: a stream that makes its buffer at the first read has two.
const MOST_STRUCTURES: u32 = 32;

/// The fewest cells of an array that a path past a summarized loop does not follow a computed index into.
pub(super) const LOOSE_CELLS: usize = 64;

/// How many iterations past the bound a loop is followed for where its code says that these are all it has left.
const FEW_TRIPS: u64 = 8;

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
    /// The least and the greatest it can be: one number, unless the farthest the loop may go is asked for.
    Fixed(i64, i64),
}

/// The loop an iteration of which is being run to find its invariant: the depth of its frame, its head and the
/// last instruction that goes back to it (pcs). Search first checks that this interval
/// contains every way back and that an inner probe cannot consume an outer back edge.
#[derive(Debug, Clone, PartialEq, Eq)]
pub(super) struct Probe {
    depth: usize,
    head: u32,
    last: u32,
    /// Whether it is no loop but a call that is run, until its frame returns.
    call: bool,
}

impl Probe {
    /// The call whose frame is at this depth.
    fn call(depth: usize) -> Probe {
        Probe { depth, head: 0, last: 0, call: true }
    }

    /// Whether the loop is the one of this head in the frame at this depth.
    pub(super) fn is(&self, depth: usize, head: u32) -> bool {
        !self.call && self.depth == depth && self.head == head
    }

    /// Whether the call that was run has returned.
    pub(super) fn returned(&self, path: &Path) -> bool {
        self.call && path.frames.len() < self.depth
    }

    /// Whether the path is outside the loop.
    pub(super) fn left(&self, path: &Path) -> bool {
        if self.call {
            return false;
        }
        match path.frames.len().cmp(&self.depth) {
            std::cmp::Ordering::Less => true,
            std::cmp::Ordering::Equal => !(self.head..=self.last).contains(&path.frames.last().expect("a frame").pc()),
            std::cmp::Ordering::Greater => false,
        }
    }
}

/// The state at a loop's head that an invariant was shown of, where an iteration may leave the head in a state of another
/// structure: what the loop writes holds any value the candidates allow. A path back at the head is checked against each
/// such state of its loop ([`Engine::back_at`]), whatever the search found.
pub(super) struct Stands {
    start: Path,
    written: BTreeMap<Place, (usize, bool)>,
    candidates: Vec<Candidate>,
    lays: HashMap<u64, Lays>,
}

/// An array in which a loop lays down a piece of a text, place after place, as the search for the loop's invariant has it
/// ([`Engine::lay`]).
#[derive(Debug, Clone)]
pub(super) struct Lays {
    pub(super) text: fills::Text,
    /// What the array holds at the loop's head before the first iteration.
    was: fills::Fill,
    /// What it held before the piece, some of which may be laid down before the loop.
    over: fills::Fill,
    /// Where the piece begins in the array, and in the text.
    onto: Bits,
    from: Bits,
    /// How much of it is there before the loop, which only ever makes it longer.
    least: Bits,
}

impl Lays {
    /// What the array holds with so many places laid down.
    fn holding(&self, count: &Bits) -> fills::Fill {
        fills::laying(&self.over, &self.text, &fills::Laid { onto: self.onto.clone(), count: count.clone(), from: self.from.clone(), whole: TRUE })
    }

    /// The content `fill` as one piece, where it is known to be `piece` over what the array held before.
    fn laid_again(&self, fill: &fills::Fill, piece: &fills::Laid) -> fills::Fill {
        if fills::lies_over(fill, &self.over) { fills::laying(&self.over, &self.text, piece) } else { fill.clone() }
    }

    pub(super) fn ground(&self) -> fills::Ground<'_> {
        fills::Ground { over: &self.over, onto: &self.onto, from: &self.from }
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
    /// The differences that an invariant says something of ([`Scalar::Less`]).
    computed: BTreeSet<Scalar>,
    /// What the loop compares each number with.
    tested: BTreeSet<(Scalar, Against)>,
    /// How many searches found one, each from the state of one path.
    times: u32,
}

/// What a path has next that waits to be gone on with, before any instruction.
#[derive(Debug, Clone)]
pub(super) enum Due {
    /// Only the branch that takes this jump may end at a covered loop head.
    Jump(u32),
    /// An invariant of the loop whose bound it went past ([`Engine::cover`]).
    Invariant(Wanted),
    /// It is back at the head of a loop, the first number, from the second, in a state of another structure than the iteration
    /// began with: whether a state that an invariant was shown of stands for it, or else an invariant of its own
    /// ([`Engine::back_at`]).
    Return(u32, u32),
    /// Its end: the harness's assertion failed on a path of this condition, in the iteration that showed an invariant.
    Violation(Vec<Lit>, Option<&'static str>),
}

/// A loop past its bound that the path waits to be given an invariant of ([`Engine::waits`]): its head, where the
/// back edge past the bound came from, and what the loop's record adds to the reason where none is found.
#[derive(Debug, Clone)]
pub(super) struct Wanted {
    head: u32,
    from: u32,
    offered: String,
}

impl Wanted {
    /// The last instruction of the loop, in the frame it is a loop of.
    pub(super) fn last(&self, path: &Path) -> u32 {
        path.frames.last().and_then(|frame| frame.code.loops.iter().find(|(head, _)| *head == self.head)).map_or(self.from, |(_, last)| *last)
    }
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

/// The gaps a run met, and the ones it met on a path that is past no loop's invariant, and what it takes for granted, with the
/// names of that ([`Engine::noted`]).
type Noted = (BTreeMap<Gap, BTreeSet<Site>>, BTreeSet<Gap>, BTreeSet<String>, BTreeMap<String, String>);

/// Where a search for a loop's invariant leaves its path ([`Engine::covered`]).
pub(super) enum Covered {
    /// Past the loop, or at its head in the state that stands for every later one.
    GoesOn,
    /// At its end: no way leads out of the loop, or the ones that do wait to be gone on.
    Ends,
    /// As it was, and why no invariant was found.
    Not(String),
}

/// What running an iteration found ([`Engine::iterate`]).
struct Ways {
    /// The states back at the loop's head.
    backs: Vec<Path>,
    /// The conditions of its paths on which the harness's assertion failed, as [`End::Violation`] has them.
    broken: Vec<(Vec<Lit>, Option<&'static str>)>,
    /// What a path of it met that is not followed further, where one did.
    stopped: Option<Stopped>,
    /// The arrays read or written at an index that is no constant.
    indexed: Vec<Indexed>,
    /// The differences computed.
    differed: Vec<Differed>,
    /// The numbers compared, two at a time.
    compared: Vec<(Bits, Bits)>,
}

/// Why a loop has no invariant whose iteration does more than go round or leave it.
const NO_ITERATION: &str = "an iteration from the states it may be in meets a gap, or a loop inside it that is not covered";

/// What ends a path of an iteration that is run to find an invariant, and says nothing of the paths from fewer states.
#[derive(Clone)]
enum Stopped {
    /// A gap that is refused.
    AtGap,
    /// What this checker does not do.
    Unsupported(String),
}

impl Stopped {
    /// What becomes of the search for an invariant where a state that the loop may be in meets this.
    fn gives_up(self) -> Result<Covered, Stop> {
        match self {
            Stopped::AtGap => Ok(Covered::Not(NO_ITERATION.into())),
            Stopped::Unsupported(why) => Err(Stop::Unsupported(why)),
        }
    }
}

/// An array read or written at an index that is no constant: the array by its allocation, the index, and where in the code
/// ([`Engine::site`]). Nowhere is where an inner loop's invariant says it.
pub(super) struct Indexed {
    array: u64,
    index: Bits,
    site: Option<u64>,
}

/// A difference computed: what was taken from what, and where in the code.
pub(super) struct Differed {
    one: Bits,
    two: Bits,
    site: u64,
}

/// Which numbers of the state an iteration goes by at each place of its code ([`Engine::site`]): the ones that had the bits of an
/// index or a difference there in every round of the search so far. Two numbers that are one at first cannot be told apart until
/// they differ. The first of a place's is what statements are made of. The places are in the order they were met in.
#[derive(Default)]
struct Named {
    /// Of each index into an array, by the array's allocation.
    indices: Vec<((u64, u64), Vec<Scalar>)>,
    differences: Vec<(u64, Vec<Scalar>)>,
}

/// Notes that a place goes by one of `now`: the numbers it was seen to go by before that are not among them are not the ones.
fn go_by<K: PartialEq>(places: &mut Vec<(K, Vec<Scalar>)>, place: K, now: &[Scalar]) {
    match places.iter_mut().find(|(known, _)| *known == place) {
        Some((_, numbers)) => numbers.retain(|number| now.contains(number)),
        None => places.push((place, now.to_vec())),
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
    /// Whether they are asked about in parts, the ones that every input has, and the ones asked about one by one.
    apart: bool,
    held: HashSet<Lit>,
    hard: HashSet<Lit>,
}

/// A caller's text, how wide its values are and whether with a sign where they were made wider, and a place in it.
type Origin = (fills::Fill, fills::Wider, Bits);

/// Where an iteration begins to lay down a piece of a text ([`Engine::begun`]).
struct Begun {
    when: Lit,
    onto: Bits,
    from: Bits,
    plain: fills::Fill,
    wider: fills::Wider,
}

/// The code of the loop at whose head the frame is.
fn body(frame: &Frame) -> &[Insn] {
    let (code, head) = (&frame.code, frame.pc());
    code.loops.iter().find(|(h, _)| *h == head).and_then(|(_, last)| code.index.get(last)).map_or(&[], |last| &code.insns[frame.at..=*last])
}

/// The locals that count the iterations of the loop at whose head the frame is: the loop's code adds a constant to each and
/// stores nothing else in it.
fn counters(frame: &Frame) -> Vec<usize> {
    let body = body(frame);
    let added: BTreeSet<usize> = body.iter().filter_map(|insn| if let Insn::IInc(slot, by) = insn { (*by > 0).then_some(usize::from(*slot)) } else { None }).collect();
    added.into_iter().filter(|slot| !body.iter().any(|insn| matches!(insn, Insn::Store(_, s) if usize::from(*s) == *slot) || matches!(insn, Insn::IInc(s, by) if usize::from(*s) == *slot && *by <= 0))).collect()
}

/// The numbers that the code of that loop names, where they are few.
fn named(frame: &Frame) -> Vec<i64> {
    let numbers: BTreeSet<i64> = body(frame).iter().filter_map(|insn| match insn {
        Insn::IConst(value) => Some(i64::from(*value)),
        Insn::Ldc(index) => match frame.class.pool.loadable(*index) {
            Ok(BootstrapArg::Int(value)) => Some(i64::from(value)),
            _ => None,
        },
        _ => None,
    }).collect();
    if numbers.len() > MOST_NAMED { Vec::new() } else { numbers.into_iter().collect() }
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
            Place::Length(made) => Place::Length(*self.numbers.get(made)? as u64),
            Place::Cells(made) => Place::Cells(*self.numbers.get(made)? as u64),
        })
    }

    fn scalar_out(&self, scalar: &Scalar) -> Option<Scalar> {
        Some(match scalar {
            Scalar::Local(slot) => Scalar::Local(*slot),
            Scalar::Field(made, key) => Scalar::Field(*self.numbers.get(made)? as u64, self.name(key)),
            Scalar::Static(class, name) => Scalar::Static(self.name(class), name.clone()),
            Scalar::Cell(made, i) => Scalar::Cell(*self.numbers.get(made)? as u64, *i),
            Scalar::Length(made) => Scalar::Length(*self.numbers.get(made)? as u64),
            // Not stated in a pair of versions.
            Scalar::Less(..) | Scalar::Sum(..) | Scalar::From(_) | Scalar::Held(_) | Scalar::Laid(..) => return None,
        })
    }

    fn form_out(&self, form: &Form) -> Option<Form> {
        Some(match form {
            Form::Index(made) => Form::Index(*self.numbers.get(made)? as u64),
            Form::Apart(other, by) => Form::Apart(self.scalar_out(other)?, *by),
            Form::AtMostOf(other) => Form::AtMostOf(self.scalar_out(other)?),
            Form::AtLeastOf(other) => Form::AtLeastOf(self.scalar_out(other)?),
            Form::AtMostTimes(other, power) => Form::AtMostTimes(self.scalar_out(other)?, *power),
            // Neither is stated in a pair of versions.
            Form::Between(..) | Form::Kept(..) | Form::Either(..) | Form::Below(_) | Form::Above(_) | Form::Unchanged(_) | Form::Since(..) | Form::Fits(_) | Form::Whole => return None,
            Form::AtLeast(_) | Form::AtMost(_) | Form::Low(..) | Form::NonNegative => form.clone(),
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
            Place::Length(n) => Place::Length(self.object(here, *n)?.0),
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
            Scalar::Length(n) => Scalar::Length(self.object(here, *n)?.0),
            Scalar::Less(..) | Scalar::Sum(..) | Scalar::From(_) | Scalar::Held(_) | Scalar::Laid(..) => return None,
        })
    }

    fn form_in(&self, path: &Path, here: &HashMap<u64, usize>, form: &Form) -> Option<Form> {
        Some(match form {
            Form::Index(n) => Form::Index(self.object(here, *n)?.0),
            Form::Apart(other, by) => Form::Apart(self.scalar_in(path, here, other)?, *by),
            Form::AtMostOf(other) => Form::AtMostOf(self.scalar_in(path, here, other)?),
            Form::AtLeastOf(other) => Form::AtLeastOf(self.scalar_in(path, here, other)?),
            Form::AtMostTimes(other, power) => Form::AtMostTimes(self.scalar_in(path, here, other)?, *power),
            Form::Between(..) | Form::Kept(..) | Form::Either(..) | Form::Below(_) | Form::Above(_) | Form::Unchanged(_) | Form::Since(..) | Form::Fits(_) | Form::Whole => return None,
            Form::AtLeast(_) | Form::AtMost(_) | Form::Low(..) | Form::NonNegative => form.clone(),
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
            let (array, site) = (path.objects[o].made, Some(self.site(path)));
            if let Some(indexed) = &mut self.indexed {
                indexed.push(Indexed { array, index: index.clone(), site });
            }
        }
    }

    /// Notes that `two` is taken from `one`, while an iteration is run to find an invariant: a difference the loop's code
    /// computes is a number it goes by ([`Scalar::Less`]).
    pub(super) fn subtracted(&mut self, path: &Path, one: &Bits, two: &Bits) {
        if self.indexed.is_none() || self.previous.is_some() || self.differed.len() >= MOST_NOTED {
            return;
        }
        let site = self.site(path);
        if !self.differed.iter().any(|noted| noted.site == site && noted.one == *one && noted.two == *two) {
            self.differed.push(Differed { one: one.clone(), two: two.clone(), site });
        }
    }

    /// Notes that the two are compared, one of which may be a constant, while an iteration is run to find an invariant: what a loop
    /// tests is what a statement of its state mostly depends on ([`excuses`], [`limits`]).
    pub(super) fn tested(&mut self, one: &Bits, two: &Bits) {
        if self.indexed.is_none() || self.previous.is_some() || self.compared.len() >= MOST_NOTED {
            return;
        }
        if (self.b.constant_value(one).is_none() || self.b.constant_value(two).is_none()) && !self.compared.iter().any(|(x, y)| x == one && y == two) {
            self.compared.push((one.clone(), two.clone()));
        }
    }

    /// Where the path is in the code: its instruction, and the calls it got there by.
    fn site(&self, path: &Path) -> u64 {
        use std::hash::{Hash, Hasher};
        let mut hasher = std::collections::hash_map::DefaultHasher::new();
        for frame in &path.frames {
            (Rc::as_ptr(&frame.code) as *const () as usize, frame.at).hash(&mut hasher);
        }
        hasher.finish()
    }

    /// Sets each place of `written` in `path` to any value: for each number set, the bits it had and the new,
    /// free ones, and whether a candidate may be stated of it (not of a cell of an array of more than
    /// [`SMALL_ARRAY`] cells), and whether the bits are made now. Under `tie`, the key of the state the loop is
    /// summarized from with its objects' numbers ([`Engine::state_key`]), the bits of a place are the ones that
    /// state's place was given before, if it was ([`ties`]).
    fn havoc(&mut self, path: &mut Path, written: &BTreeMap<Place, (usize, bool)>, candidates: &[Candidate], tie: Option<&(u64, HashMap<u64, i64>)>) -> Vec<(Bits, Bits, bool, bool)> {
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
                Place::Length(made) => Some(vec![4, *numbers.get(made)?]),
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
                // An array of any length has any cells: one that only its length is known of ([`Obj::is_large`]). One of at most
                // a few cells has those.
                Place::Length(made) => {
                    if let Some(&o) = there.get(made) {
                        let old = path.objects[o].array.as_ref().map(|a| Val::I(a.length.clone()));
                        let Val::I(length) = any(self, old.as_ref(), &mut new, None) else { unreachable!("a length is an int") };
                        let most = candidates.iter().find_map(|candidate| match candidate {
                            Candidate { of: Scalar::Length(of), form: Form::Fits(cells), .. } if of == made => Some(*cells),
                            _ => None,
                        });
                        let object = &mut path.objects[o];
                        let array = object.array.as_mut().expect("an array");
                        let blank = self.b.constant(0, cell_width(&array.element));
                        array.length = length;
                        array.cells.resize(most.unwrap_or(0), blank);
                        object.unknown = most.is_none();
                        object.content = None;
                        object.fill = (most.is_none() && self.previous.is_none()).then(fills::any);
                    }
                }
                // A piece that the loop lays down has any length that there is room for from where it begins, in the array and in the text.
                Place::Cells(made) if tie.is_none() && there.contains_key(made) && self.lays.contains_key(made) => {
                    let o = there[made];
                    let Some(was) = self.scalar(path, &there, &Scalar::Laid(*made, Part::Count)) else { continue };
                    let count = self.b.fresh(32);
                    new.push((was, count.clone(), true, true));
                    self.lay_down(path, o, *made, &count);
                }
                // What a buffer holds of a text is a piece at its front, from any place on and of any length that it has room for.
                Place::Cells(made) if tie.is_none() && there.contains_key(made) && self.pieces.contains_key(made) => {
                    let o = there[made];
                    let (text, _) = self.pieces[made].clone();
                    let (Some(was), Some(held)) = (self.scalar(path, &there, &Scalar::From(*made)), self.scalar(path, &there, &Scalar::Held(*made))) else { continue };
                    let (begins, count) = (self.b.fresh(32), self.b.fresh(32));
                    new.push((was, begins.clone(), true, true));
                    new.push((held, count.clone(), true, true));
                    let object = &mut path.objects[o];
                    object.array.as_mut().expect("an array").cells.clear();
                    object.unknown = true;
                    object.content = None;
                    self.hold_text(path, o, &text, &begins, &count);
                }
                Place::Cells(made) => {
                    if let Some(&o) = there.get(made) {
                        // A large array's cells are not named one by one ([`Obj::unknown`]): what they hold is
                        // named by the summary under a tie, and is no content kept otherwise ([`ties`]).
                        if path.objects[o].unknown || path.objects[o].array.as_ref().is_some_and(|a| a.cells.len() > LOOSE_CELLS) {
                            path.objects[o].unknown = true;
                            path.objects[o].fill = (path.objects[o].is_large() && self.previous.is_none()).then(fills::any);
                            path.objects[o].content = match (tie, &named) {
                                (Some((state, _)), Some(place)) => Some(self.summarized(*state, place[1])),
                                _ => None,
                            };
                        } else if let Some(cells) = path.objects[o].array.as_ref().map(|a| a.cells.clone()) {
                            let small = cells.len() <= if written.contains_key(&Place::Length(*made)) { FOLLOWED } else { SMALL_ARRAY };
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

    /// Has the buffer at `o` hold a piece of `text` at its front: from the place `begins` on, and `count` places long, which is no more
    /// than there is room for, whatever number says it.
    fn hold_text(&mut self, path: &mut Path, o: usize, text: &fills::Fill, begins: &Bits, count: &Bits) {
        let room = self.b.sle(count, &path.objects[o].array.as_ref().expect("an array").length);
        path.objects[o].fill = Some(fills::piece(&mut self.b, text, begins, count));
        path.cond.extend([-self.b.negative(count), room]);
    }

    /// Has the array at `o`, which is called `made`, hold `count` places of the piece that the loop lays down in it. Where there are any
    /// they lie inside the array and inside the text, which is part of what [`Form::Whole`] says.
    fn lay_down(&mut self, path: &mut Path, o: usize, made: u64, count: &Bits) {
        let lays = self.lays[&made].clone();
        path.cond.extend(self.inside(&lays, &path.objects[o].array.as_ref().expect("an array").length, count));
        path.objects[o].fill = Some(lays.holding(count));
    }

    /// Whether `count` is a number of places that the piece can have: none, or ones inside the array of `length` places and the text, and
    /// no fewer than there were before the loop.
    fn inside(&mut self, lays: &Lays, length: &Bits, count: &Bits) -> [Lit; 3] {
        let mut inside = Vec::with_capacity(4);
        for (begins, length) in [(&lays.onto, length), (&lays.from, &lays.text.length)] {
            let left = self.b.sub(length, count);
            inside.extend([-self.b.negative(begins), self.b.sle(begins, &left)]);
        }
        let zero = self.b.constant(0, 32);
        let (less, none, inside) = (self.b.negative(count), self.b.eq(count, &zero), self.b.all(&inside));
        [-less, self.b.or(none, inside), self.b.sle(&lays.least, count)]
    }

    /// Gives two numbers of `start` that a candidate holds a constant distance apart one set of bits: one is set to
    /// the other and the distance, which says what a condition on two free numbers would. An iteration that moves both
    /// by the same amount then leaves two circuits that are one, and no question to the solver compares them. `any` is
    /// what [`Engine::havoc`] just made: only bits of it are replaced, which nothing else in the state holds. An int
    /// beside a long gives the long, never the other way. A candidate it leaves as it is stays a condition. Returned are the
    /// places among `candidates` of the ones it does not: `start` has them by how it is made, whatever else is said of it.
    fn couple(&mut self, start: &mut Path, any: &[(Bits, Bits, bool, bool)], candidates: &[Candidate]) -> HashSet<usize> {
        let there = by_allocation(start);
        let mut made_so: HashSet<usize> = HashSet::new();
        // The numbers another one is made of, or that are made of another: neither is set again.
        let mut settled: BTreeSet<Scalar> = BTreeSet::new();
        for (k, candidate) in candidates.iter().enumerate() {
            let Form::Unchanged(was) = &candidate.form else { continue };
            let Some(x) = self.scalar(start, &there, &candidate.of).filter(|x| any.iter().any(|(_, new, ..)| new == x)) else { continue };
            let value = if x.len() == 64 { Val::J(was.clone()) } else { Val::I(was.clone()) };
            match &candidate.of {
                Scalar::Local(slot) => start.frames.last_mut().expect("a frame").locals[*slot] = Some(value),
                Scalar::Field(made, key) => {
                    start.objects[there[made]].fields.insert(key.clone(), value);
                }
                Scalar::Static(class, name) => {
                    start.statics.insert((class.clone(), name.clone()), value);
                }
                Scalar::Length(made) => start.objects[there[made]].array.as_mut().expect("an array").length = was.clone(),
                Scalar::Cell(..) | Scalar::Less(..) | Scalar::Sum(..) | Scalar::From(_) | Scalar::Held(_) | Scalar::Laid(..) => continue,
            }
            settled.insert(candidate.of.clone());
            made_so.insert(k);
        }
        // The place in a text is where a buffer's piece of it begins and the place in the buffer, so that what is read at either is
        // the same with nothing to prove.
        for (k, candidate) in candidates.iter().enumerate() {
            let (Form::Between(one, two), Scalar::From(_)) = (&candidate.form, &candidate.of) else { continue };
            let (Some(from), Some(x), Some(y)) = (self.scalar(start, &there, &candidate.of), self.scalar(start, &there, one), self.scalar(start, &there, two)) else { continue };
            if settled.contains(one) || x.len() != 32 || y.len() != 32 || !any.iter().any(|(_, new, ..)| *new == x) {
                continue;
            }
            let value = Val::I(self.b.add(&from, &y));
            match one {
                Scalar::Local(slot) => start.frames.last_mut().expect("a frame").locals[*slot] = Some(value),
                Scalar::Field(made, key) => {
                    start.objects[there[made]].fields.insert(key.clone(), value);
                }
                _ => continue,
            }
            settled.extend([one.clone(), two.clone(), candidate.of.clone()]);
            made_so.insert(k);
        }
        for (k, candidate) in candidates.iter().enumerate() {
            let (Form::Apart(other, _) | Form::Kept(other, ..)) = &candidate.form else { continue };
            let (Some(x), Some(y)) = (self.scalar(start, &there, &candidate.of), self.scalar(start, &there, other)) else { continue };
            let free = |scalar: &Scalar, bits: &Bits, from: &Bits| {
                !settled.contains(scalar) && bits.len() >= from.len() && any.iter().any(|(_, new, ..)| new == bits)
            };
            // The candidate says that `x` is `y` and so much more, or so much less `y`, at the wider width.
            let (set, bits) = if candidate.of == *other {
                continue;
            } else if free(other, &y, &x) {
                let from = self.b.sext(&x, y.len());
                (other, match &candidate.form {
                    Form::Apart(_, by) => {
                        let by = self.b.constant(by.wrapping_neg(), y.len());
                        self.b.add(&from, &by)
                    }
                    Form::Kept(_, true, was) => self.b.sub(was, &from),
                    Form::Kept(_, false, was) => self.b.sub(&from, was),
                    _ => unreachable!("said above"),
                })
            } else if free(&candidate.of, &x, &y) {
                let from = self.b.sext(&y, x.len());
                (&candidate.of, match &candidate.form {
                    Form::Apart(_, by) => {
                        let by = self.b.constant(*by, x.len());
                        self.b.add(&from, &by)
                    }
                    Form::Kept(_, true, was) => self.b.sub(was, &from),
                    Form::Kept(_, false, was) => self.b.add(was, &from),
                    _ => unreachable!("said above"),
                })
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
                // Where a buffer's piece of a text begins, and how much of it there is, is said by the buffer's content.
                Scalar::From(made) | Scalar::Held(made) => {
                    let Val::I(bits) = value else { continue };
                    let (Some(begins), Some(count)) = (self.scalar(start, &there, &Scalar::From(*made)), self.scalar(start, &there, &Scalar::Held(*made))) else { continue };
                    let (begins, count) = if matches!(set, Scalar::From(_)) { (bits, count) } else { (begins, bits) };
                    let text = self.pieces[made].0.clone();
                    self.hold_text(start, there[made], &text, &begins, &count);
                }
                Scalar::Laid(made, Part::Count) => {
                    let Val::I(bits) = value else { continue };
                    self.lay_down(start, there[made], *made, &bits);
                }
                Scalar::Cell(..) | Scalar::Length(_) | Scalar::Less(..) | Scalar::Sum(..) | Scalar::Laid(_, Part::Next) => continue,
            }
            settled.insert(candidate.of.clone());
            settled.insert(other.clone());
            settled.extend(other.parts());
            made_so.insert(k);
        }
        made_so
    }

    /// Makes a choice of `path` between arrays of numbers one array, whose length and cells are chosen instead, where nothing
    /// but that choice holds any of them ([`only_there`]). No instruction can tell the two states apart: it would take
    /// another reference to one of the arrays to compare with. The ways round a loop that lets a buffer grow leave the
    /// loop's head with one array each, and the state they are joined in is of the shape the next of them has again.
    fn unite(&mut self, path: &mut Path) {
        if self.previous.is_some() {
            return;
        }
        for between in only_there(path) {
            let arrays: Vec<(Lit, usize)> = between.0.iter().filter_map(|(g, t)| Some((*g, (*t)?))).collect();
            let at = arrays[0].1;
            let held: Vec<(Lit, Array, bool)> = arrays.iter().map(|&(g, o)| (g, path.objects[o].array.clone().expect("an array"), path.objects[o].unknown)).collect();
            let most = held.iter().map(|(_, array, _)| array.cells.len()).max().unwrap_or(0);
            let unknown = most > LOOSE_CELLS || held.iter().any(|(.., unknown)| *unknown);
            let (_, last, _) = held.last().expect("two arrays");
            let width = cell_width(&last.element);
            let mut length = last.length.clone();
            // A cell at or past an array's length is one that nothing reads.
            let blank = self.b.constant(0, width);
            let mut cells: Vec<Bits> = if unknown { Vec::new() } else { (0..most).map(|i| last.cells.get(i).unwrap_or(&blank).clone()).collect() };
            for (g, array, _) in held.iter().rev().skip(1) {
                length = self.b.ite_bits(*g, &array.length, &length);
                for (i, cell) in cells.iter_mut().enumerate() {
                    *cell = self.b.ite_bits(*g, array.cells.get(i).unwrap_or(&blank), cell);
                }
            }
            // Cells that one of them had are any values from here on, where another's were or they are many.
            path.loose |= unknown;
            let mut fill = arrays.last().and_then(|&(_, o)| path.objects[o].filling());
            for &(g, o) in arrays.iter().rev().skip(1) {
                fill = match (path.objects[o].filling(), fill) {
                    (Some(one), Some(other)) if unknown && most == 0 => Some(fills::either(g, &one, &other)),
                    _ => None,
                };
            }
            let object = &mut path.objects[at];
            object.fill = fill.filter(|_| unknown && most == 0);
            object.array = Some(Array { element: last.element.clone(), length, cells, refs: Vec::new() });
            object.unknown = unknown;
            object.content = None;
            let one = match between.0.iter().find(|(_, t)| t.is_none()) {
                Some(&(null, _)) => choice(&mut self.b, vec![(null, None), (-null, Some(at))]),
                None => Val::R(Some(at)),
            };
            exchange(path, &between, &one);
        }
    }

    /// Writes out the zero that a field an iteration writes holds in `base` where nothing wrote it before, so that
    /// candidates can be stated of it: a counter no constructor sets is one of the loop's numbers like any other.
    /// Only of a field whose absence says so ([`Engine::holds_default`]).
    fn write_zeros(&mut self, base: &mut Path, written: &BTreeMap<Place, (usize, bool)>) {
        let there = by_allocation(base);
        for (place, &(width, long)) in written {
            let Place::Field(made, key) = place else { continue };
            let Some(&o) = there.get(made) else { continue };
            let object = &base.objects[o];
            if object.fields.contains_key(key) || !self.holds_default(object, key) {
                continue;
            }
            let zero = self.b.constant(0, width);
            base.objects[o].fields.insert(key.clone(), if long { Val::J(zero) } else { Val::I(zero) });
        }
    }

    /// The number `scalar` is in the state `path`, sign- or zero-extended as a load of it is.
    fn scalar(&mut self, path: &Path, there: &HashMap<u64, usize>, scalar: &Scalar) -> Option<Bits> {
        let number = |v: &Val| match v {
            Val::I(bits) | Val::J(bits) => Some(bits.clone()),
            _ => None,
        };
        match scalar {
            Scalar::Local(slot) => path.frames.last()?.locals.get(*slot)?.as_ref().and_then(number),
            Scalar::Field(made, key) => path.objects[*there.get(made)?].fields.get(key).and_then(number),
            Scalar::Static(class, name) => path.statics.get(&(class.clone(), name.clone())).and_then(number),
            // What a cell at or past the length holds is nothing to anyone: zero, on both sides of every comparison.
            Scalar::Cell(made, i) => {
                let object = &path.objects[*there.get(made)?];
                let array = object.array.as_ref().filter(|_| !object.unknown)?;
                let Some(cell) = array.cells.get(*i) else { return Some(self.b.constant(0, cell_width(&array.element).max(32))) };
                let cell = self.b.extend_cell(&array.element, cell);
                if self.b.constant_value(&array.length).is_some_and(|length| *i < length as usize) {
                    return Some(cell);
                }
                let at = self.b.constant(*i as i64, array.length.len());
                let inside = self.b.slt(&at, &array.length);
                let zero = self.b.constant(0, cell.len());
                Some(self.b.ite_bits(inside, &cell, &zero))
            }
            Scalar::Length(made) => Some(path.objects[*there.get(made)?].array.as_ref()?.length.clone()),
            Scalar::From(made) | Scalar::Held(made) => {
                let (text, _) = self.pieces.get(made)?.clone();
                let object = &path.objects[*there.get(made)?];
                let array = object.array.as_ref()?;
                let (begins, count) = self.front(&object.filling()?, &text, cell_width(&array.element), &array.length);
                Some(if matches!(scalar, Scalar::From(_)) { begins } else { count })
            }
            Scalar::Laid(made, part) => {
                let piece = self.piece_laid(path, there, *made)?;
                Some(if *part == Part::Count { piece.count } else { self.b.add(&piece.from, &piece.count) })
            }
            Scalar::Less(one, two) | Scalar::Sum(one, two) => {
                let (one, two) = (self.scalar(path, there, one)?, self.scalar(path, there, two)?);
                Some(self.taken(&one, &two, matches!(scalar, Scalar::Sum(..))))
            }
        }
    }

    /// The piece of a text that the loop has laid down in the array `made`, as `path` has it.
    fn piece_laid(&mut self, path: &Path, there: &HashMap<u64, usize>, made: u64) -> Option<fills::Laid> {
        let object = &path.objects[*there.get(&made)?];
        let (fill, width) = (object.fill.clone()?, cell_width(&object.array.as_ref()?.element));
        self.laid(made, &fill, width)
    }

    /// Whether `candidate` holds in the state `path`, as a literal; `None` where the state has no such number.
    fn holds(&mut self, path: &Path, there: &HashMap<u64, usize>, candidate: &Candidate) -> Option<Lit> {
        if let (Form::Whole, Scalar::Laid(made, _)) = (&candidate.form, &candidate.of) {
            let (piece, least) = (self.piece_laid(path, there, *made)?, self.lays.get(made)?.least.clone());
            let longer = self.b.sle(&least, &piece.count);
            return Some(self.b.and(piece.whole, longer));
        }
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
            Form::Unchanged(was) => self.b.eq(&value, was),
            Form::Since(true, was) => self.b.sle(was, &value),
            Form::Since(false, was) => self.b.sle(&value, was),
            Form::Fits(cells) => {
                let cells = self.b.constant(*cells as i64, width);
                self.b.sle(&value, &cells)
            }
            Form::Whole => return None,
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
            Form::Between(one, two) => {
                let (one, two) = (self.scalar(path, there, one)?, self.scalar(path, there, two)?);
                let by = self.taken(&one, &two, false);
                let (value, by) = self.alike(&value, &by);
                self.b.eq(&value, &by)
            }
            Form::Kept(other, sum, was) => {
                let other = self.scalar(path, there, other)?;
                let is = self.taken(&value, &other, *sum);
                self.b.eq(&is, was)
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
            Form::Below(other) | Form::Above(other) => {
                let other = self.scalar(path, there, other)?;
                let (value, other) = self.alike(&value, &other);
                if matches!(candidate.form, Form::Below(_)) {
                    self.b.slt(&value, &other)
                } else {
                    self.b.slt(&other, &value)
                }
            }
            Form::AtMostTimes(other, power) => {
                let other = self.scalar(path, there, other)?;
                if other.len() != 32 {
                    return None;
                }
                let (value, other) = (self.b.sext(&value, 64), self.b.sext(&other, 64));
                let mut product = self.b.constant(0, usize::from(*power));
                product.extend_from_slice(&other[..64 - usize::from(*power)]);
                self.b.sle(&value, &product)
            }
            Form::Either(first, other, second) => {
                let first = self.holds(path, there, &Candidate { of: candidate.of.clone(), form: (**first).clone(), shown: false })?;
                let second = self.holds(path, there, &Candidate { of: other.clone(), form: (**second).clone(), shown: false })?;
                self.b.or(first, second)
            }
        })
    }

    /// The sum of two numbers, or the first less the second, at the wider width.
    fn taken(&mut self, x: &Bits, y: &Bits, sum: bool) -> Bits {
        let (x, y) = self.alike(x, y);
        if sum { self.b.add(&x, &y) } else { self.b.sub(&x, &y) }
    }

    /// Two numbers at one width: an int beside a long widened as the JVM widens it.
    fn alike(&self, x: &Bits, y: &Bits) -> (Bits, Bits) {
        let width = x.len().max(y.len());
        (self.b.sext(x, width), self.b.sext(y, width))
    }

    /// The numbers the loop does not write that a relation may name: the frame's locals, and the fields of the
    /// objects its locals hold and of the ones that those hold, or that hold something the loop writes. What a counter runs up to is one
    /// of them: of a reader over a source that counts its calls, how long the source's list of them is.
    fn fixed_scalars(&self, base: &Path, written: &BTreeMap<Place, (usize, bool)>) -> Vec<Scalar> {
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
        let writes = |made: u64| written.range(Place::Field(made, String::new())..).next().is_some_and(|(place, _)| matches!(place, Place::Field(of, _) if *of == made));
        while let Some(&o) = objects.get(next) {
            let object = &base.objects[o];
            let deeper = next < direct || writes(object.made);
            if !written.contains_key(&Place::Length(object.made)) && object.array.as_ref().is_some_and(|array| met.insert(&array.length)) {
                out.push(Scalar::Length(object.made));
            }
            for (key, value) in &object.fields {
                match value {
                    Val::I(bits) | Val::J(bits) if !written.contains_key(&Place::Field(object.made, key.clone())) && met.insert(bits) => out.push(Scalar::Field(object.made, key.clone())),
                    Val::R(Some(o)) if (deeper || base.objects[*o].is_array()) && !objects.contains(o) => objects.push(*o),
                    _ => {}
                }
            }
            next += 1;
        }
        out.truncate(MOST_RELATED);
        out
    }

    /// Inputs that take the path to the state `base`: its first with other values of what the path has read and not asked
    /// about, and one of each of the paths joined in it. The first settles what the path's condition asks before anything is
    /// drawn anew, which nothing did where the path took no branch yet: a length would be drawn that no array has.
    fn samples(&mut self, base: &Path) -> Vec<Model> {
        let Some(mut first) = base.models.first().cloned() else { return Vec::new() };
        // The ones a search begins with fix no more than the condition asks ([`Engine::varied`]).
        let of = if self.previous.is_some() {
            for &lit in &base.cond {
                self.b.holds(&mut first, lit);
            }
            std::slice::from_ref(&first)
        } else {
            &base.models[..]
        };
        let salted: Vec<Model> = (1..MOST_MODELS).map(|k| of[k % of.len()].salted((k as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15))).collect();
        std::iter::once(first).chain(salted).chain(base.models.iter().skip(1).cloned()).collect()
    }

    /// Adds inputs whose texts are short to the ones known to take the path to `base`, where a text may have any length: one that
    /// comes to the end of its text in a few iterations. The solver has no reason to choose one.
    fn short_samples(&mut self, base: &mut Path) -> Result<(), Stop> {
        if !self.any_length || self.previous.is_some() || base.models.is_empty() {
            return Ok(());
        }
        let lengths: Vec<Bits> = self.texts.iter().map(|(_, _, length, _)| length.clone()).collect();
        for (least, most) in SHORT {
            let (least, most) = (self.b.constant(least, 32), self.b.constant(most, 32));
            let mut wanted = base.cond.clone();
            for length in &lengths {
                wanted.extend([self.b.sle(&least, length), self.b.sle(length, &most)]);
            }
            if base.models.iter().any(|model| { let mut model = model.clone(); wanted.iter().all(|&lit| self.b.holds(&mut model, lit)) }) || self.within(&wanted, PROBE_CONFLICTS)? != Some(true) {
                continue;
            }
            let model = self.b.snapshot();
            let model = self.varied(base, model, &wanted, base.models.len());
            base.models.insert(1, model);
        }
        Ok(())
    }

    /// The input `model`, of which `wanted` holds, with other numbers and lengths where that allows it, drawn by `salt`, and with
    /// nothing fixed that it doesn't need ([`Blaster::freed`]). The solver gives the least numbers, and has a loop go round as seldom
    /// as it may.
    fn varied(&mut self, base: &Path, mut model: Model, wanted: &[Lit], salt: usize) -> Model {
        let there = by_allocation(base);
        let mut state = (salt as u64 + 1).wrapping_mul(0x9E37_79B9_7F4A_7C15);
        // Without what was evaluated already, which another number would leave as it was.
        let mut model = self.b.freed(&mut model, wanted, state);
        for of in self.fixed_scalars(base, &BTreeMap::new()) {
            let Some(number) = self.scalar(base, &there, &of) else { continue };
            state = (state ^ state >> 29).wrapping_mul(0xBF58_476D_1CE4_E5B9);
            // A length that a few cells were made for is one of theirs, and any other a short one.
            let drawn = match &of {
                Scalar::Length(made) => {
                    let cells = there.get(made).and_then(|&o| base.objects[o].array.as_ref()).map_or(0, |array| array.cells.len());
                    (state >> 33) % (cells.clamp(1, SHORT[1].1 as usize) as u64 + 1)
                }
                _ => state >> 33,
            };
            let drawn = self.b.constant(drawn as i64, number.len());
            let mut other = model.clone();
            self.b.carry(&mut other, &drawn, &number);
            let mut asked = other.clone();
            if wanted.iter().all(|&lit| self.b.holds(&mut asked, lit)) {
                model = other;
            }
        }
        self.b.freed(&mut model, wanted, state)
    }

    /// Has the arrays that a loop is seen to give pieces of a text hold them as such, and not cell by cell ([`fills::front`]).
    fn as_buffers(&self, path: &mut Path) {
        for object in path.objects.iter_mut().filter(|object| self.pieces.contains_key(&object.made) && !object.is_large()) {
            object.fill = Some(object.filling().unwrap_or_else(fills::any));
            object.unknown = true;
            object.content = None;
            object.array.as_mut().expect("an array").cells.clear();
        }
    }

    /// Whether a number is a field that its class declares a boolean.
    fn boolean(&self, base: &Path, there: &HashMap<u64, usize>, of: &Scalar) -> bool {
        match of {
            Scalar::Field(made, key) => there.get(made).is_some_and(|&o| self.declared(&base.objects[o].class, key).as_deref() == Some("Z")),
            _ => false,
        }
    }

    /// The numbers a relation may name, and what each is in the samples of `base`: the differences `computed` first, the
    /// ones the loop writes, and then the ones it does not ([`Engine::fixed_scalars`]). None for a loop that writes many.
    /// The states `reached` are samples too, behind those of `base`. Two that are `tested` against one another know it.
    fn numbers(&mut self, base: &Path, written: &BTreeMap<Place, (usize, bool)>, computed: &BTreeSet<Scalar>, tested: &BTreeSet<(Scalar, Against)>, reached: &mut Followed) -> Vec<Number> {
        let held = written.keys().filter_map(|place| match place {
            Place::Cells(made) if self.lays.contains_key(made) => Some([Scalar::Laid(*made, Part::Count), Scalar::Laid(*made, Part::Next)]),
            Place::Cells(made) if self.pieces.contains_key(made) => Some([Scalar::From(*made), Scalar::Held(*made)]),
            _ => None,
        });
        let moved: Vec<Scalar> = written.keys().filter_map(Scalar::of_place).chain(held.flatten()).collect();
        if moved.is_empty() || moved.len() > MOST_RELATED + 2 * self.pieces.len().min(2) + 2 * self.lays.len().min(2) {
            return Vec::new();
        }
        let (there, count) = (by_allocation(base), computed.len() + moved.len());
        let counters = counters(base.frames.last().expect("a frame"));
        let mut models = self.samples(base);
        let mut out = Vec::new();
        for (k, of) in computed.iter().cloned().chain(moved).chain(self.fixed_scalars(base, written)).enumerate() {
            let Some(bits) = self.scalar(base, &there, &of).filter(|bits| bits.len() >= 32) else { continue };
            let mut values: Vec<i64> = models.iter_mut().map(|model| self.sampled(model, &bits)).collect();
            let Some((there_after, before)) = self.reached_values(reached, base, &there, &of, &bits) else { continue };
            let first: Vec<i64> = values.iter().copied().chain(before).collect();
            values.extend(there_after);
            let counts = matches!(of, Scalar::Local(slot) if counters.contains(&slot));
            let boolean = self.boolean(base, &there, &of);
            let against = against(tested, &of);
            out.push(Number { of, moves: k < count, counts, steps: false, boolean, width: bits.len(), values, first, constant: self.b.constant_value(&bits), against });
        }
        out
    }

    /// What three of the numbers `known` come to in the state `base`, where every change that was seen keeps it ([`threes`]). Only where
    /// arrays may have any length: a history of a stream over a short text needs none of it, and took eight times as long with it.
    fn of_three(&mut self, base: &Path, there: &HashMap<u64, usize>, known: &[Number]) -> Vec<(Scalar, Form)> {
        if self.previous.is_some() || !self.any_length {
            return Vec::new();
        }
        let mut stated = Vec::new();
        for (of, other, sum) in threes(known) {
            if let (Some(a), Some(b)) = (self.scalar(base, there, &of), self.scalar(base, there, &other)) {
                stated.push((of, Form::Kept(other, sum, self.taken(&a, &b, sum))));
            }
        }
        stated
    }

    /// The relations between two of the numbers `known` that every sample of the state `base` has: a constant distance
    /// between two that the loop writes, or an order, and an order between one it writes and one it does not. Where
    /// only some have the distance, it is stated with what the others have instead ([`excuses`]). An iteration keeps
    /// the few that are the loop's own. Nothing is said of cells, or of a loop that writes many numbers.
    fn related(&mut self, base: &Path, there: &HashMap<u64, usize>, known: &[Number], failed: &BTreeSet<(Scalar, Form)>) -> Vec<Candidate> {
        let mut stated: Vec<(Scalar, Form)> = Vec::new();
        for (i, x) in known.iter().enumerate().filter(|(_, x)| x.moves) {
            // Of a difference, what it is and its order beside a third number. The first two have relations of their own.
            let own = !x.of.computed();
            for y in known[i + 1..].iter().filter(|y| own || !y.of.computed() && !x.of.parts().contains(&y.of)) {
                // Of the piece of a text that a buffer holds, which number says how long it is, or that there is as much of it. Where
                // it begins has a form of its own ([`Engine::places`]).
                if x.of.of_a_piece() || y.of.of_a_piece() {
                    if own && y.moves && matches!(y.of, Scalar::Held(_)) && !x.of.of_a_piece() {
                        let same = Form::Apart(y.of.clone(), 0);
                        let has: Vec<bool> = (0..x.values.len()).map(|k| x.from(y, k) == 0).collect();
                        if !has.contains(&false) && !failed.contains(&(x.of.clone(), same.shape())) {
                            stated.push((x.of.clone(), same));
                            continue;
                        }
                        // A buffer that is emptied still holds what it held, whatever the count beside it says.
                        stated.push((x.of.clone(), Form::AtMostOf(y.of.clone())));
                        stated.extend(excuses(known, &x.of, &same, &has));
                    }
                    continue;
                }
                // Of a piece that the loop lays down, which counter says how long it is, and which place in the text is the one
                // behind it: always, or unless what. And that the text has that place, or ends there.
                if x.of.of_a_laid_piece() || y.of.of_a_laid_piece() {
                    if !y.moves && matches!(x.of, Scalar::Laid(_, Part::Next)) && x.values.iter().zip(&y.values).all(|(x, y)| x <= y) {
                        stated.push((x.of.clone(), Form::AtMostOf(y.of.clone())));
                    }
                    if own && y.moves && x.of.of_a_laid_piece() != y.of.of_a_laid_piece() {
                        let distances: Vec<i64> = (0..x.values.len()).map(|k| x.from(y, k)).collect();
                        let apart = Form::Apart(y.of.clone(), distances[0]);
                        if distances.iter().all(|by| *by == distances[0]) && !failed.contains(&(x.of.clone(), apart.shape())) {
                            stated.push((x.of.clone(), apart));
                            continue;
                        }
                        if let (Some(a), Some(b)) = (self.scalar(base, there, &x.of), self.scalar(base, there, &y.of)) {
                            stated.extend([true, false].map(|sum| (x.of.clone(), Form::Kept(y.of.clone(), sum, self.taken(&a, &b, sum)))));
                        }
                        if distances.contains(&0) {
                            stated.extend(excuses(known, &x.of, &Form::Apart(y.of.clone(), 0), &distances.iter().map(|by| *by == 0).collect::<Vec<_>>()));
                        }
                    }
                    continue;
                }
                // To a constant that is what the number is now, or none above zero, its other candidates say as much.
                let bound = if y.moves { None } else { y.constant };
                let (told, below) = (bound.is_some() && bound == x.constant, bound.is_some_and(|c| c <= 0));
                let distances: Vec<i64> = (0..x.values.len()).map(|k| x.from(y, k)).collect();
                let apart = Form::Apart(y.of.clone(), distances[0]);
                // Where an iteration did not keep the distance, what is left to say of the two is their order.
                let steady = y.moves && distances.iter().all(|by| *by == distances[0]) && !failed.contains(&(x.of.clone(), apart.shape()));
                // What they add up to, or how far apart they are, may be the loop's own whatever number it is.
                if y.moves && own && self.previous.is_none() {
                    if let (Some(a), Some(b)) = (self.scalar(base, there, &x.of), self.scalar(base, there, &y.of)) {
                        for sum in [true, false] {
                            let was = self.taken(&a, &b, sum);
                            // The samples may agree on a distance that is no constant.
                            if sum || !steady || self.b.constant_value(&was).is_none() {
                                stated.push((x.of.clone(), Form::Kept(y.of.clone(), sum, was)));
                            }
                        }
                    }
                }
                if steady {
                    stated.push((x.of.clone(), apart));
                    continue;
                }
                for (sum, counter, order) in [(x, y, Form::AtMostOf(y.of.clone())), (y, x, Form::AtLeastOf(y.of.clone()))] {
                    if own && failed.contains(&(x.of.clone(), order)) || own && sum.values.iter().zip(&counter.values).any(|(sum, counter)| sum > counter) {
                        stated.extend(outgrown(sum, counter, failed));
                    }
                }
                // Where no sample has the two equal, that they never are is stated too: a buffer that is dropped once it has been
                // read has something left as long as it is there.
                let strict = own && self.previous.is_none();
                let every = |order: fn(&i64, &i64) -> bool| x.values.iter().zip(&y.values).all(|(x, y)| order(x, y));
                if !told && every(i64::le) {
                    stated.push((x.of.clone(), Form::AtMostOf(y.of.clone())));
                    if strict && every(i64::lt) {
                        stated.push((x.of.clone(), Form::Below(y.of.clone())));
                    }
                }
                if !told && !below && every(i64::ge) {
                    stated.push((x.of.clone(), Form::AtLeastOf(y.of.clone())));
                    if strict && every(i64::gt) {
                        stated.push((x.of.clone(), Form::Above(y.of.clone())));
                    }
                }
                if y.moves && own && self.previous.is_none() && distances.contains(&0) {
                    stated.extend(excuses(known, &x.of, &Form::Apart(y.of.clone(), 0), &distances.iter().map(|by| *by == 0).collect::<Vec<_>>()));
                }
            }
            if own && !x.of.of_a_piece() && self.previous.is_none() && x.values.contains(&0) && x.values.contains(&1) {
                stated.extend(excuses(known, &x.of, &Form::AtMost(0), &x.values.iter().map(|value| *value == 0).collect::<Vec<_>>()));
            }
        }
        if self.previous.is_none() {
            stated.extend(under_flags(known));
        }
        if self.previous.is_none() && self.any_length {
            stated.extend(answers(known));
        }
        // What three come to: in every sample, so that nothing else has to be known for it.
        stated.extend(self.of_three(base, there, known));
        // Two that move together in some samples only: up to where what?
        for (of, form) in stated.clone().into_iter().filter(|(_, form)| matches!(form, Form::Kept(..)) && self.previous.is_none()) {
            stated.extend(has(known, &of, &form).filter(|has| has.contains(&false)).map_or(Vec::new(), |has| excuses(known, &of, &form, &has)));
        }
        let mut out = Vec::new();
        for (of, form) in stated {
            if failed.contains(&(of.clone(), form.shape())) || has(known, &of, &form).is_some_and(|has| has.contains(&false)) {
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
        let array = |made: &u64| {
            let holds = |v: &Val| matches!(v, Val::R(Some(o)) if path.objects[*o].made == *made);
            let local = frame.locals.iter().position(|v| v.as_ref().is_some_and(holds)).map(|slot| format!("{}'s local {slot}", frame.method));
            let field = || path.objects.iter().find_map(|o| o.fields.iter().find(|(_, v)| holds(v)).map(|(key, _)| {
                format!("{}.{}", o.class.rsplit(['/', '$']).next().unwrap_or(&o.class), key.rsplit(['.', '/', '$']).next().unwrap_or(key))
            }));
            local.or_else(field).unwrap_or_else(|| "an array".into())
        };
        let own = |scalar: &Scalar| match scalar {
            Scalar::Local(slot) => format!("{}'s local {slot}", frame.method),
            Scalar::Field(made, key) => {
                let class = there.get(made).map_or("", |&o| path.objects[o].class.as_str());
                format!("{}.{}", class.rsplit(['/', '$']).next().unwrap_or(class), key.rsplit(['.', '/', '$']).next().unwrap_or(key))
            }
            Scalar::Static(class, name) => format!("{}.{name}", class.rsplit(['/', '$']).next().unwrap_or(class)),
            Scalar::Cell(_, i) => format!("cell {i}"),
            Scalar::Length(made) => format!("the length of {}", array(made)),
            Scalar::From(made) => format!("where the text in {} begins", array(made)),
            Scalar::Held(made) => format!("how much text {} holds", array(made)),
            Scalar::Laid(made, Part::Count) => format!("how much text is laid down in {}", array(made)),
            Scalar::Laid(made, Part::Next) => format!("where the text goes on that is laid down in {}", array(made)),
            Scalar::Less(..) | Scalar::Sum(..) => "a difference".into(),
        };
        // A number that is made of others is said by those.
        fn named(own: &dyn Fn(&Scalar) -> String, scalar: &Scalar) -> String {
            let part = |of: &Scalar| if of.computed() { format!("({})", named(own, of)) } else { own(of) };
            match scalar {
                Scalar::Less(one, two) => format!("{} - {}", part(one), part(two)),
                Scalar::Sum(one, two) => format!("{} + {}", part(one), part(two)),
                number => own(number),
            }
        }
        let name = |scalar: &Scalar| named(&own, scalar);
        fn said(name: &dyn Fn(&Scalar) -> String, of: &Scalar, form: &Form) -> Option<String> {
            let number = name(of);
            Some(match form {
                Form::Apart(other, 0) => format!("{number} = {}", name(other)),
                Form::Apart(other, by) if *by < 0 => format!("{number} = {} - {}", name(other), by.unsigned_abs()),
                Form::Apart(other, by) => format!("{number} = {} + {by}", name(other)),
                Form::Between(one, two) => format!("{number} = {} - {}", name(one), name(two)),
                Form::Kept(other, sum, _) => {
                    let part = |of: &Scalar| if of.computed() { format!("({})", name(of)) } else { name(of) };
                    format!("{} {} {} stays what it was", part(of), if *sum { '+' } else { '-' }, part(other))
                }
                Form::AtMostOf(other) => format!("{number} <= {}", name(other)),
                Form::AtLeastOf(other) => format!("{number} >= {}", name(other)),
                Form::Below(other) => format!("{number} < {}", name(other)),
                Form::Above(other) => format!("{number} > {}", name(other)),
                Form::AtMostTimes(other, power) => format!("{number} <= {} * {}", 1 << power, name(other)),
                Form::AtMost(c) => format!("{number} <= {c}"),
                Form::AtLeast(c) => format!("{number} >= {c}"),
                Form::Either(first, other, second) => format!("{} or {}", said(name, of, first)?, said(name, other, second)?),
                Form::Unchanged(_) => format!("{number} is what it was"),
                Form::Since(up, _) => format!("{number} is no {} than it was", if *up { "less" } else { "more" }),
                Form::Low(..) | Form::NonNegative | Form::Index(_) | Form::Fits(_) | Form::Whole => return None,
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

    /// `candidate`, which the state `back` breaks for the input `model`, said of the numbers that the iteration from `start` put
    /// in the place of its own: a reset makes the position the marked one, so what is to hold of a position has to hold of
    /// the mark. A number is taken for the copy of another of the same object, or of the same frame, that has its bits or, for
    /// this input, its value. `None` where the iteration copied none of them, or one is no copy.
    fn copied(&mut self, known: &[Number], start: &Path, back: &Path, there: &HashMap<u64, usize>, model: &mut Model, candidate: &Candidate) -> Option<Candidate> {
        if self.previous.is_some() || !candidate.relates() {
            return None;
        }
        // An excuse that no state the iteration leaves behind has is none.
        let mut form = candidate.form.clone();
        while let Form::Either(first, other, second) = &form {
            if self.holds(back, there, &Candidate { of: other.clone(), form: (**second).clone(), shown: false }) != Some(FALSE) {
                break;
            }
            form = (**first).clone();
        }
        let candidate = &Candidate { of: candidate.of.clone(), form, shown: false };
        let here = by_allocation(start);
        let mut from: BTreeMap<Scalar, Scalar> = BTreeMap::new();
        for scalar in candidate.names() {
            if from.contains_key(&scalar) {
                continue;
            }
            let (was, is) = (self.scalar(start, &here, &scalar)?, self.scalar(back, there, &scalar)?);
            if was == is {
                from.insert(scalar.clone(), scalar);
                continue;
            }
            let (value, before) = (self.sampled(model, &is), self.sampled(model, &was));
            // One that the iteration moves on by a constant comes to another's value by chance.
            let by = self.b.sub(&is, &was);
            let moved = self.b.constant_value(&by).is_some();
            let mut source = None;
            for number in known.iter().filter(|number| number.of != scalar && number.of.beside(&scalar) && number.width == is.len()) {
                let Some(bits) = self.scalar(start, &here, &number.of) else { continue };
                if bits == is {
                    source = Some(number.of.clone());
                    break;
                }
                if source.is_none() && !moved && self.sampled(model, &bits) == value {
                    source = Some(number.of.clone());
                }
            }
            let source = match source {
                Some(source) => source,
                None if value == before => scalar.clone(),
                None => return None,
            };
            from.insert(scalar, source);
        }
        candidate.renamed(&from).filter(|said| !said.says(candidate))
    }

    /// `candidate` as it is where every sample of the state `base` has it, or with a flag for an excuse: one that is set
    /// in every sample that does not, and is not in the state `start` for the input `model`, of which it is needed.
    fn excused(&mut self, known: &[Number], base: &Path, start: &Path, model: &mut Model, candidate: Candidate) -> Vec<Candidate> {
        let here = by_allocation(base);
        let Some(lit) = self.holds(base, &here, &candidate) else { return Vec::new() };
        let has: Vec<bool> = match has(known, &candidate.of, &candidate.form) {
            Some(has) => has,
            None => self.samples(base).iter_mut().map(|model| self.b.holds(model, lit)).collect(),
        };
        if has.iter().all(|has| *has) {
            return vec![candidate];
        }
        // One excuse of its own, and this one.
        if matches!(&candidate.form, Form::Either(first, ..) if matches!(**first, Form::Either(..))) {
            return Vec::new();
        }
        let there = by_allocation(start);
        let mut stated = Vec::new();
        for flag in known.iter().filter(|u| u.moves && !u.of.computed() && u.of != candidate.of && u.values.len() == has.len() && u.values.iter().all(|value| matches!(value, 0 | 1))) {
            let Some(bits) = self.scalar(start, &there, &flag.of) else { continue };
            let is = self.sampled(model, &bits);
            for (set, excuse) in [(1, Form::AtLeast(1)), (0, Form::AtMost(0))] {
                if is != set && flag.values.iter().zip(&has).all(|(value, has)| *has || *value == set) {
                    stated.push(Candidate { of: candidate.of.clone(), form: Form::Either(Box::new(candidate.form.clone()), flag.of.clone(), Box::new(excuse)), shown: false });
                }
            }
        }
        stated
    }

    /// `candidate`, which the state `back` breaks for the input `model`, stated again with what that state has instead
    /// and the samples of the loop's own state do not all have ([`excuses`]). It holds wherever the candidate did.
    fn weakened(&mut self, known: &[Number], back: &Path, there: &HashMap<u64, usize>, models: &mut [Model], failed: &BTreeSet<(Scalar, Form)>, candidate: &Candidate) -> Vec<Candidate> {
        if let (Form::Fits(cells), Scalar::Length(made)) = (&candidate.form, &candidate.of) {
            let longer = there.get(made).map(|&o| &back.objects[o]).filter(|object| !object.unknown).and_then(|object| object.array.as_ref()).map_or(0, |array| array.cells.len());
            return if longer > *cells && longer <= FOLLOWED { vec![Candidate { of: candidate.of.clone(), form: Form::Fits(longer), shown: false }] } else { Vec::new() };
        }
        if self.previous.is_some() || !matches!(candidate.form, Form::Apart(..) | Form::Between(..) | Form::Kept(..) | Form::AtMostOf(_) | Form::AtLeastOf(_) | Form::AtMostTimes(..) | Form::AtMost(_) | Form::AtLeast(_) | Form::Unchanged(_)) {
            return Vec::new();
        }
        let mut here: Vec<Number> = Vec::with_capacity(known.len());
        for number in known {
            let Some(bits) = self.scalar(back, there, &number.of).filter(|bits| bits.len() == number.width) else { continue };
            let mut number = number.clone();
            number.values.extend(models.iter_mut().map(|model| self.sampled(model, &bits)));
            here.push(number);
        }
        let has = match &candidate.form {
            // How long a piece is has no excuse, and a bound below.
            Form::Apart(Scalar::Held(_), _) => None,
            form => has(&here, &candidate.of, form),
        };
        let mut stated: Vec<Candidate> = has.map_or(Vec::new(), |has| excuses(&here, &candidate.of, &candidate.form, &has)).into_iter().map(|(of, form)| Candidate { of, form, shown: candidate.shown }).collect();
        // Two numbers whose distance an iteration changes may keep their order: a buffer grows ahead of what it holds. While
        // every sample had the one distance, nothing was said of the order. A sum that outgrows the counter may stay below a
        // few times as much.
        let find = |scalar: &Scalar| here.iter().find(|number| number.of == *scalar);
        let mut sums: Vec<(&Number, &Number)> = Vec::new();
        match &candidate.form {
            Form::Apart(other, _) if other.of_a_piece() => {
                if find(&candidate.of).zip(find(other)).is_some_and(|(x, y)| x.values.iter().zip(&y.values).all(|(x, y)| x <= y)) {
                    stated.push(Candidate { of: candidate.of.clone(), form: Form::AtMostOf(other.clone()), shown: false });
                }
            }
            Form::Apart(other, _) => {
                if let (Some(x), Some(y)) = (find(&candidate.of), find(other)) {
                    for (less, more, form) in [(x, y, Form::AtMostOf(other.clone())), (y, x, Form::AtLeastOf(other.clone()))] {
                        if less.values.iter().zip(&more.values).all(|(less, more)| less <= more) {
                            stated.push(Candidate { of: candidate.of.clone(), form, shown: false });
                        } else {
                            sums.push((less, more));
                        }
                    }
                }
            }
            Form::Unchanged(was) => {
                let (number, is) = (known.iter().find(|number| number.of == candidate.of), self.scalar(back, there, &candidate.of));
                if let (Some(number), Some(is)) = (number, is) {
                    let moved: Vec<(i64, i64)> = models.iter_mut().map(|model| (self.sampled(model, &is), self.sampled(model, was))).collect();
                    let every = |order: fn(&i64, &i64) -> bool| number.values.iter().zip(&number.first).all(|(is, was)| order(is, was)) && moved.iter().all(|(is, was)| order(is, was));
                    stated.extend([(true, every(i64::ge)), (false, every(i64::le))].into_iter().filter(|(_, so)| *so).map(|(up, _)| Candidate { of: candidate.of.clone(), form: Form::Since(up, was.clone()), shown: false }));
                }
            }
            Form::AtMostOf(other) | Form::AtMostTimes(other, _) => sums.extend(find(&candidate.of).zip(find(other))),
            Form::AtLeastOf(other) => sums.extend(find(other).zip(find(&candidate.of))),
            _ => {}
        }
        for (sum, counter) in sums {
            stated.extend(outgrown(sum, counter, failed).map(|(of, form)| Candidate { of, form, shown: false }));
        }
        stated.retain(|c| !failed.contains(&(c.of.clone(), c.form.shape())));
        // The next bound. The loop's counter has no use for one.
        if matches!(candidate.form, Form::AtMost(_) | Form::AtLeast(_)) {
            let named = named(back.frames.last().expect("a frame"));
            let next = find(&candidate.of).filter(|number| !number.counts).map_or(Vec::new(), |number| bounds(&number.values, &named, number.of.computed() || number.steps));
            stated.extend(next.into_iter().filter(|form| form.shape() == candidate.form.shape() && *form != candidate.form).map(|form| Candidate { of: candidate.of.clone(), form, shown: false }));
        }
        stated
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
                Place::Length(made) => scalars.push(Scalar::Length(*made)),
                // What is said of a piece of a text is which numbers it goes by ([`Engine::related`]).
                Place::Cells(made) if self.lays.contains_key(made) || self.pieces.contains_key(made) => {}
                Place::Cells(made) => {
                    let cells = there.get(made).and_then(|&o| base.objects[o].array.as_ref()).map_or(0, |a| a.cells.len());
                    if cells <= if written.contains_key(&Place::Length(*made)) { FOLLOWED } else { SMALL_ARRAY } {
                        scalars.extend((0..cells).map(|i| Scalar::Cell(*made, i)));
                    }
                }
            }
        }
        scalars.extend(known.iter().filter(|number| number.of.computed()).map(|number| number.of.clone()));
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
        let whole = |made: &u64| Candidate { of: Scalar::Laid(*made, Part::Count), form: Form::Whole, shown: true };
        let mut out: Vec<Candidate> = written.keys().filter_map(|place| match place { Place::Cells(made) if self.lays.contains_key(made) => Some(whole(made)), _ => None }).collect();
        let mut models = self.samples(base);
        let named = named(frame);
        for of in scalars {
            let Some(value) = self.scalar(base, &there, &of) else { continue };
            let values: Vec<i64> = match known.iter().find(|number| number.of == of) {
                Some(number) => number.values.clone(),
                None => models.iter_mut().map(|model| self.sampled(model, &value)).collect(),
            };
            let mut forms = Vec::new();
            match self.b.constant_value(&value) {
                Some(c) => {
                    forms.extend([Form::AtLeast(c), Form::AtMost(c)]);
                    // Where it does not stay that constant: within what else, or unless what.
                    if values.iter().any(|value| *value != c) && self.previous.is_none() {
                        forms.extend(bounds(&values, &named, of.computed()));
                        for form in [Form::AtLeast(c), Form::AtMost(c)] {
                            let Some(has) = has(known, &of, &form) else { continue };
                            forms.extend(excuses(known, &of, &form, &has).into_iter().map(|(_, form)| form));
                        }
                    }
                    if !of.computed() {
                        forms.extend((1..=3usize).map(|bits| Form::Low(bits, c & ((1 << bits) - 1))));
                    }
                    if c >= 0 {
                        forms.push(Form::NonNegative);
                    }
                }
                None => {
                    forms.push(Form::NonNegative);
                    if self.previous.is_none() {
                        // Where only some samples have it as it was, or have nothing left: unless what.
                        let plain = if of.computed() { Form::AtMost(0) } else { Form::Unchanged(value.clone()) };
                        if let Some(has) = has(known, &of, &plain).filter(|has| has.contains(&false)) {
                            forms.extend(excuses(known, &of, &plain, &has).into_iter().map(|(_, form)| form));
                        }
                        if !of.computed() {
                            forms.push(plain);
                            // What does not stay so mostly only grows, or only gets less.
                            if known.iter().any(|number| number.of == of && number.values.iter().zip(&number.first).any(|(is, was)| is != was)) {
                                forms.extend([true, false].map(|up| Form::Since(up, value.clone())));
                            }
                        }
                        // Any cell is of its kind.
                        if !matches!(of, Scalar::Cell(..)) {
                            forms.extend(bounds(&values, &named, of.computed()));
                        }
                    }
                }
            }
            if let Scalar::Length(made) = &of {
                let cells = there.get(made).map(|&o| &base.objects[o]).filter(|object| !object.unknown).and_then(|object| object.array.as_ref()).map(|array| array.cells.len());
                forms.extend(cells.filter(|cells| *cells <= FOLLOWED && self.previous.is_none()).map(Form::Fits));
            }
            forms.extend(arrays.iter().map(|&made| Form::Index(made)));
            for form in forms {
                if failed.contains(&(of.clone(), form.shape())) || has(known, &of, &form).is_some_and(|has| has.contains(&false)) {
                    continue;
                }
                let mut candidate = Candidate { of: of.clone(), form, shown: false };
                if out.iter().any(|c: &Candidate| c.says(&candidate)) {
                    continue;
                }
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

    /// `base` with the classes met that the state `back` has met since, where it has and none of their initializations does anything
    /// that the code between could tell. What they met and take for granted is noted in `noted`: they are the run's, and `back` is
    /// of a path that may not be.
    fn with_classes_of(&mut self, base: &Path, back: &Path, noted: &mut Noted) -> Result<Option<Path>, Stop> {
        if back.classes == base.classes {
            return Ok(None);
        }
        let mut alike = [base.clone(), back.clone()];
        self.initialise_alike(&mut alike);
        let [before, after] = alike;
        let met = self.noted();
        self.put_back(std::mem::take(noted));
        let before = self.initialise_early(before, &after.classes);
        *noted = self.noted();
        self.put_back(met);
        Ok(Some(before?).filter(|before| before.classes == after.classes))
    }

    /// What the run is recorded to have met and to take for granted so far.
    fn noted(&self) -> Noted {
        (self.met.clone(), self.met_exactly.clone(), self.assumed.clone(), self.assumption_ids.clone())
    }

    /// Makes `noted` the record again, where the paths since are none of the run's.
    fn put_back(&mut self, noted: Noted) {
        (self.met, self.met_exactly, self.assumed, self.assumption_ids) = noted;
    }

    /// Runs the path `start`, which is at the head of the loop it probes, and every path that splits off it, until
    /// each is back at the head, has left the loop, or ends in it: the states back at the head, and how the others ended. `None`
    /// where a loop inside it is left unwound.
    fn iterate(&mut self, start: Path) -> Result<Option<Ways>, Stop> {
        let outer = (std::mem::take(&mut self.pending), std::mem::take(&mut self.waiting), std::mem::take(&mut self.deferred));
        let (indexed, differed, compared) = (self.indexed.replace(Vec::new()), std::mem::take(&mut self.differed), std::mem::take(&mut self.compared));
        // What the numbers of a path say of one another is plain, and of paths made one it is not ([`linear`]). So the paths of one
        // iteration are counted by themselves, and are none of the ones around it.
        let (paths, aside) = (self.paths, self.aside);
        if self.b.keeps_numbers() {
            self.aside = paths;
        }
        self.pending.push(start);
        let (mut backs, mut broken, mut stopped) = (Vec::new(), Vec::new(), None);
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
                Ok(End::Violation(cond, platform)) => broken.push((cond, platform)),
                Ok(End::Gap) => stopped = stopped.or(Some(Stopped::AtGap)),
                Err(Stop::Unsupported(why)) => stopped = stopped.or(Some(Stopped::Unsupported(why))),
                Ok(End::Unwound(_)) => break Ok(false),
                Err(stop) => break Err(stop),
            }
        };
        (self.pending, self.waiting, self.deferred) = outer;
        if self.b.keeps_numbers() {
            self.aside = aside + self.paths - paths;
        }
        let indexed = std::mem::replace(&mut self.indexed, indexed).unwrap_or_default();
        let differed = std::mem::replace(&mut self.differed, differed);
        let compared = std::mem::replace(&mut self.compared, compared);
        Ok(result?.then_some(Ways { backs, broken, stopped, indexed, differed, compared }))
    }

    /// Notes in `tested` which of the numbers `known` the iteration from `start` `compared` with which, or with a constant: as they are
    /// there, or in one of the states `backs` it comes back in. What is left of a buffer is one place in it less another, so that a
    /// difference compares its two numbers as well.
    fn pairs(&mut self, tested: &mut BTreeSet<(Scalar, Against)>, known: &[Number], start: &Path, backs: &[Path], compared: &[(Bits, Bits)], differed: &[Differed]) {
        let mut has: HashMap<Bits, Vec<&Number>> = HashMap::new();
        for state in std::iter::once(start).chain(backs) {
            let there = by_allocation(state);
            for number in known.iter().filter(|number| !number.of.computed() && !number.of.of_a_piece() && !number.of.of_a_laid_piece()) {
                let Some(bits) = self.scalar(state, &there, &number.of).filter(|bits| self.b.constant_value(bits).is_none()) else { continue };
                let wide = (bits.len() == 32).then(|| self.b.sext(&bits, 64));
                for bits in std::iter::once(bits).chain(wide) {
                    let named = has.entry(bits).or_default();
                    if !named.iter().any(|other| other.of == number.of) {
                        named.push(number);
                    }
                }
            }
        }
        for (one, two) in compared.iter().map(|(one, two)| (one, two)).chain(differed.iter().map(|by| (&by.one, &by.two))) {
            let room = |tested: &BTreeSet<(Scalar, Against)>| tested.len() < 2 * MOST_NOTED;
            for (number, constant) in [(one, two), (two, one)] {
                if let (Some(numbers), Some(value)) = (has.get(number), self.b.constant_value(constant)) {
                    for x in numbers.iter().filter(|x| x.moves) {
                        if room(tested) {
                            tested.insert((x.of.clone(), Against::Constant(value)));
                        }
                    }
                }
            }
            let (Some(ones), Some(twos)) = (has.get(one), has.get(two)) else { continue };
            for (x, y) in ones.iter().flat_map(|x| twos.iter().map(move |y| (x, y))).filter(|(x, y)| x.of != y.of && (x.moves || y.moves)) {
                if room(tested) {
                    tested.extend([(x.of.clone(), Against::Number(y.of.clone())), (y.of.clone(), Against::Number(x.of.clone()))]);
                }
            }
        }
    }

    /// Notes in `named` which of the numbers `known`, as they are in `start`, the iteration from there went by: as an index into an
    /// array, and in a difference of two of them, one of which the loop writes. A number is told by its bits. Where several have
    /// them, two fields of one object come first, or two locals.
    fn name(&mut self, named: &mut Named, known: &[Number], start: &Path, indexed: &[Indexed], differed: &[Differed]) {
        let there = by_allocation(start);
        let mut has: HashMap<Bits, Vec<&Number>> = HashMap::new();
        for number in known.iter().filter(|number| !number.of.computed() && !number.of.of_a_piece() && !number.of.of_a_laid_piece()) {
            let Some(bits) = self.scalar(start, &there, &number.of) else { continue };
            if bits.len() == 32 {
                has.entry(self.b.sext(&bits, 64)).or_default().push(number);
            }
            has.entry(bits).or_default().push(number);
        }
        // A place that several paths came by in this round went by the numbers of any of them.
        let mut indices: Vec<((u64, u64), Vec<Scalar>)> = Vec::new();
        for Indexed { array, index, site } in indexed {
            let Some(site) = site else { continue };
            let numbers = has.get(index).into_iter().flatten().filter(|number| number.moves).map(|number| number.of.clone());
            match indices.iter_mut().find(|(place, _)| *place == (*array, *site)) {
                Some((_, all)) => all.extend(numbers),
                None => indices.push(((*array, *site), numbers.collect())),
            }
        }
        for (place, numbers) in indices {
            go_by(&mut named.indices, place, &numbers);
        }
        let mut differences: Vec<(u64, Vec<Scalar>)> = Vec::new();
        for Differed { one, two, site } in differed {
            let by = self.b.sub(one, two);
            if self.b.constant_value(&by).is_some() {
                continue;
            }
            let (Some(ones), Some(twos)) = (has.get(one), has.get(two)) else {
                go_by(&mut named.differences, *site, &[]);
                continue;
            };
            let mut pairs: Vec<(bool, Scalar)> = ones.iter().flat_map(|x| twos.iter().map(move |y| (x, y))).filter(|(x, y)| x.of != y.of && (x.moves || y.moves))
                .map(|(x, y)| (!x.of.beside(&y.of), Scalar::Less(Box::new(x.of.clone()), Box::new(y.of.clone())))).collect();
            pairs.sort_by_key(|(apart, _)| *apart);
            let numbers = pairs.into_iter().map(|(_, number)| number);
            match differences.iter_mut().find(|(place, _)| place == site) {
                Some((_, all)) => all.extend(numbers),
                None => differences.push((*site, numbers.collect())),
            }
        }
        for (place, numbers) in differences {
            go_by(&mut named.differences, place, &numbers);
        }
    }

    /// Notes, while an iteration is run to find an invariant, that the array `dst` is given what `src` has from a place on. Where that
    /// is a piece of a caller's text of any length and an object holds the array, it is a buffer, and what it holds of the text is
    /// kept through the loop ([`fills::front`]). The places are ones the loop goes by.
    pub(super) fn buffered(&mut self, path: &Path, src: usize, dst: usize, from: &Bits, into: &Bits) {
        if self.indexed.is_none() || !self.any_length || self.previous.is_some() {
            return;
        }
        self.index_used(path, src, from);
        self.index_used(path, dst, into);
        let made = path.objects[dst].made;
        let Some((plain, wider)) = path.objects[src].filling().and_then(|fill| fills::text_of(&fill)).filter(|(text, _)| self.texts.iter().any(|(.., fill)| fill == text)) else { return };
        let held = |o: &Obj| o.fields.values().any(|v| matches!(v, Val::R(Some(p)) if *p == dst));
        if !self.pieces.contains_key(&made) && !path.objects[dst].given && path.objects.iter().any(held) {
            self.pieces.insert(made, (fills::widened(&plain, wider), path.objects[src].made));
        }
    }

    /// The inputs followed round the loop ([`Engine::follow`]), once it is known in which arrays the loop lays down a piece of a text.
    fn follow_laid(&mut self, base: &mut Path, around: &Probe, at: usize, written: &mut BTreeMap<Place, (usize, bool)>, tried: &mut BTreeSet<u64>) -> Result<Followed, Stop> {
        let mut reached = self.follow(base, around, at, written)?;
        loop {
            let broken = std::mem::take(&mut reached.broken);
            broken.iter().for_each(|made| self.give_up(base, *made));
            if !self.lay(base, around, written, tried)? && broken.is_empty() {
                return Ok(reached);
            }
            reached = self.follow(base, around, at, written)?;
        }
    }

    /// Has the search keep the piece of a caller's text that the loop lays down, place after place, in an array it writes: a read into
    /// the caller's array, or into one made for it. Where the piece begins in the array and in the text is seen in one iteration from
    /// `base`, the state the loop is entered in, and does not change from then on. Before that iteration the piece has no place yet,
    /// so that the array holds what it held. How long the piece is, is a number of the state like the loop's own
    /// ([`Scalar::Laid`]), and that the array holds it a statement like any other ([`Form::Whole`]).
    ///
    /// An array that an object holds and that is filled again and again is a buffer ([`Engine::buffered`]), and none of these. `tried`
    /// are the arrays that were looked at. Whether one was found.
    fn lay(&mut self, base: &mut Path, around: &Probe, written: &BTreeMap<Place, (usize, bool)>, tried: &mut BTreeSet<u64>) -> Result<bool, Stop> {
        if !self.any_length || self.previous.is_some() || self.guided.is_some() {
            return Ok(false);
        }
        let here = by_allocation(base);
        let arrays: Vec<(u64, usize)> = written.keys().filter_map(|place| match place {
            Place::Cells(made) if !self.lays.contains_key(made) && !self.pieces.contains_key(made) && !tried.contains(made) && !written.contains_key(&Place::Length(*made)) => {
                here.get(made).filter(|&&o| base.objects[o].is_large() && base.objects[o].fill.is_some()).map(|&o| (*made, o))
            }
            _ => None,
        }).collect();
        if arrays.is_empty() {
            return Ok(false);
        }
        tried.extend(arrays.iter().map(|(made, _)| *made));
        let mut probe = base.clone();
        probe.probing = Some(around.clone());
        probe.loose = true;
        probe.frames.last_mut().expect("a frame").summarized.insert(around.head, true);
        // What a run is recorded to have met is what its own paths do, and these are none of them.
        let (leaving, noted) = (self.leaving.take(), self.noted());
        let ways = self.iterate(probe);
        self.leaving = leaving;
        self.put_back(noted);
        let Some(Ways { backs, .. }) = ways? else { return Ok(false) };
        let had = self.lays.len();
        for (made, o) in arrays {
            let (over, width) = (base.objects[o].fill.clone().expect("asked for above"), cell_width(&base.objects[o].array.as_ref().expect("an array").element));
            let mut begun: Vec<Begun> = Vec::new();
            let mut known = true;
            for back in &backs {
                let fill = back.objects.iter().find(|object| object.made == made).and_then(|object| object.fill.clone());
                let when = if back.cond.starts_with(&base.cond) { self.b.all(&back.cond[base.cond.len()..]) } else { TRUE };
                known = known && match fill {
                    Some(fill) => self.begun(back, &fill, &over, width, when, &mut begun, &mut fills::Layers::default())?,
                    None => false,
                };
            }
            let Some(last) = begun.pop().filter(|last| known && begun.iter().all(|one| one.plain == last.plain && one.wider == last.wider)) else { continue };
            let (mut onto, mut from) = (last.onto, last.from);
            for one in begun.iter().rev() {
                onto = self.b.ite_bits(one.when, &one.onto, &onto);
                from = self.b.ite_bits(one.when, &one.from, &from);
            }
            self.searches += 1;
            let wide = fills::widened(&last.plain, last.wider);
            let length = self.texts.iter().find(|(.., fill)| *fill == last.plain).map(|(_, _, length, _)| length.clone()).expect("a caller's text");
            let lays = Lays { text: fills::Text { mark: self.searches, plain: last.plain, wide, length }, was: over.clone(), over, onto, from, least: self.b.constant(0, 32) };
            let mut lays = self.goes_on(base, o, &backs, &lays, width)?.unwrap_or(lays);
            let ways: Vec<&Path> = if self.b.constant_value(&lays.least) == Some(0) { backs.iter().collect() } else { vec![base] };
            if let Some(from) = self.kept_as(base, &ways, &lays.from)? {
                lays.from = from;
            }
            base.objects[o].fill = Some(lays.holding(&lays.least));
            self.lays.insert(made, lays);
        }
        Ok(self.lays.len() > had)
    }

    /// The piece `lays` with what was laid down last in the array `o` before the loop, where the loop goes on with it:
    /// `read(into, off, len)` reads some first, and the rest in a loop. That it does is seen of the inputs that come `backs`, and that
    /// the array holds the piece so far is shown of every one that takes the path to `base`. An input that leaves the loop nothing to do
    /// has all of its piece from there, and the loop's first iteration does not say where that ends in the text.
    fn goes_on(&mut self, base: &Path, o: usize, backs: &[Path], lays: &Lays, width: usize) -> Result<Option<Lays>, Stop> {
        let Some((over, before)) = fills::laid_last(&mut self.b, &lays.was, &lays.text.wide, width) else { return Ok(None) };
        let (onto, from) = (self.b.add(&before.onto, &before.count), self.b.add(&before.from, &before.count));
        let next = [self.b.eq(&onto, &lays.onto), self.b.eq(&from, &lays.from)];
        if !backs.iter().flat_map(|back| back.models.clone()).all(|mut model| next.iter().all(|&lit| self.b.holds(&mut model, lit))) {
            return Ok(None);
        }
        let longer = Lays { text: lays.text.clone(), was: lays.was.clone(), over, onto: before.onto, from: before.from, least: before.count };
        let inside = self.inside(&longer, &base.objects[o].array.as_ref().expect("an array").length, &longer.least);
        let whole = self.b.all(&[before.whole, inside[0], inside[1]]);
        let mut wanted = base.cond.clone();
        wanted.push(-whole);
        Ok((whole == TRUE || self.within(&wanted, PROBE_CONFLICTS)? == Some(false)).then_some(longer))
    }

    /// A number that the state `base` keeps and that is `value` for every input on the paths `ways`, where `value` is none itself: whoever
    /// asks for a text mostly counts where in it they are. One number says more than one for each way round the loop, and says it of
    /// an input too that the loop has nothing to do for.
    fn kept_as(&mut self, base: &Path, ways: &[&Path], value: &Bits) -> Result<Option<Bits>, Stop> {
        let locals = base.frames.iter().flat_map(|frame| frame.locals.iter().flatten());
        let numbers = base.objects.iter().flat_map(|object| object.fields.values()).chain(base.statics.values()).chain(locals);
        let mut met = HashSet::new();
        let mut kept: Vec<&Bits> = numbers.filter_map(|number| if let Val::I(bits) = number { Some(bits) } else { None }).filter(|bits| met.insert(*bits)).collect();
        if met.contains(value) {
            return Ok(None);
        }
        for mut model in ways.iter().flat_map(|way| way.models.clone()) {
            let is = self.sampled(&mut model, value);
            kept.retain(|bits| self.sampled(&mut model, bits) == is);
        }
        for bits in kept.into_iter().take(MOST_KEPT) {
            let same = self.b.eq(bits, value);
            let mut always = true;
            for way in ways {
                let mut other = way.cond.clone();
                other.push(-same);
                always = always && self.within(&other, PROBE_CONFLICTS)? == Some(false);
            }
            if always {
                return Ok(Some(bits.clone()));
            }
        }
        Ok(None)
    }

    /// Gives up the piece that the loop was taken to lay down in the array `made`: it holds what it held before.
    fn give_up(&mut self, base: &mut Path, made: u64) {
        let Some(lays) = self.lays.remove(&made) else { return };
        if let Some(object) = base.objects.iter_mut().find(|object| object.made == made) {
            object.fill = Some(lays.was);
        }
    }

    /// Where the iteration that came back in `back` began to write into an array of `over`, which holds `fill` now, and what place of a
    /// caller's text it has that from. `when` says which paths these are, where several were joined. Whether each write that it
    /// may have begun with is of a text.
    fn begun(&mut self, back: &Path, fill: &fills::Fill, over: &fills::Fill, width: usize, when: Lit, out: &mut Vec<Begun>, layers: &mut fills::Layers) -> Result<bool, Stop> {
        let (onto, (plain, wider, from)) = match fills::first(fill, over, layers) {
            fills::First::Nothing => return Ok(true),
            fills::First::Else => return Ok(false),
            fills::First::Either { first, then, other } => {
                let (one, two) = (self.b.and(when, first), self.b.and(when, -first));
                return Ok(self.begun(back, then, over, width, one, out, layers)? && self.begun(back, other, over, width, two, out, layers)?);
            }
            fills::First::Copied { into, source, from } => {
                let Some((plain, wider)) = fills::text_of(source).filter(|(text, _)| self.texts.iter().any(|(.., fill)| fill == text)) else { return Ok(false) };
                let (text, any) = (fills::widened(&plain, wider), self.b.constant(i64::from(i32::MAX), 32));
                let from = if *source == text { from.clone() } else {
                    let (begins, _) = self.front(source, &text, width, &any);
                    self.b.add(&begins, from)
                };
                (into.clone(), (plain, wider, from))
            }
            fills::First::Stored { index, value } => match self.origin(back, value)? {
                Some(origin) => (index.clone(), origin),
                None => return Ok(false),
            },
        };
        out.push(Begun { when, onto, from, plain, wider });
        Ok(true)
    }

    /// The caller's text and the place in it that `value` was read from on `path`, and how it was made wider, if it was: from how many
    /// bits, and whether with the sign. Of the latest reads it is one that has the value for each input that is known to take the path,
    /// and for any other one, which the solver says.
    fn origin(&mut self, path: &Path, value: &Bits) -> Result<Option<Origin>, Stop> {
        let texts: Vec<fills::Fill> = self.texts.iter().map(|(.., fill)| fill.clone()).collect();
        let mut models = path.models.clone();
        if models.is_empty() {
            return Ok(None);
        }
        let is: Vec<i64> = models.iter_mut().map(|model| self.sampled(model, value)).collect();
        for text in texts {
            for (index, unit) in self.b.latest_reads(text.name(), value, MOST_NOTED) {
                let ways: &[Option<bool>] = if unit.len() == value.len() { &[None] } else if unit.len() < value.len() { &[Some(false), Some(true)] } else { &[] };
                for signed in ways {
                    let wide = match signed {
                        None => unit.clone(),
                        Some(false) => self.b.zext(&unit, value.len()),
                        Some(true) => self.b.sext(&unit, value.len()),
                    };
                    if models.iter_mut().zip(&is).any(|(model, is)| self.sampled(model, &wide) != *is) {
                        continue;
                    }
                    let same = self.b.eq(&wide, value);
                    let mut other = path.cond.clone();
                    other.push(-same);
                    if same == TRUE || self.within(&other, PROBE_CONFLICTS)? == Some(false) {
                        return Ok(Some((text, signed.map(|signed| (unit.len(), signed)), index)));
                    }
                }
            }
        }
        Ok(None)
    }

    /// What may say where a buffer's piece of a text begins: a number that the loop goes along the text by, or where the text goes on
    /// that the loop lays down, less one that it goes along the buffer by, or less how much the buffer holds. A loop that fills the
    /// buffer each time round reads it from its first place on, and by no number of the state. The numbers beside the buffer in the
    /// object that holds it are then the ones to go by behind the loop.
    fn places(&self, named: &Named, numbers: &[Number], start: &Path) -> Vec<Candidate> {
        let there = by_allocation(start);
        let mut pieces: Vec<(u64, u64)> = self.pieces.iter().filter(|(made, _)| there.contains_key(made)).map(|(made, (_, text))| (*made, *text)).collect();
        pieces.sort_unstable();
        let mut out: Vec<Candidate> = Vec::new();
        for (made, text) in pieces {
            let along = |array: u64| named.indices.iter().filter(move |((of, _), _)| *of == array).filter_map(|(_, numbers)| numbers.first().cloned());
            let mut behind: Vec<u64> = self.lays.iter().filter(|(_, lays)| lays.text.plain == self.pieces[&made].0 || lays.text.wide == self.pieces[&made].0).map(|(laid, _)| *laid).collect();
            behind.sort_unstable();
            let holds = |object: u64| there.get(&object).is_some_and(|&o| start.objects[o].fields.values().any(|v| matches!(v, Val::R(Some(p)) if start.objects[*p].made == made)));
            let beside: Vec<Scalar> = numbers.iter().filter(|number| number.moves && number.width == 32 && matches!(number.of, Scalar::Field(object, _) if holds(object))).map(|number| number.of.clone()).collect();
            let along_it: Vec<Scalar> = along(made).chain(beside.into_iter().filter(|_| along(made).next().is_none())).chain([Scalar::Held(made)]).collect();
            for one in along(text).chain(behind.into_iter().map(|laid| Scalar::Laid(laid, Part::Next))) {
                for two in along_it.iter().filter(|two| **two != one).cloned() {
                    let place = Candidate { of: Scalar::From(made), form: Form::Between(one.clone(), two), shown: false };
                    if out.len() < MOST_PLACES && !out.iter().any(|c| c.says(&place)) {
                        out.push(place);
                    }
                }
            }
        }
        out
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
        let wanted = Wanted { head, from, offered };
        if self.waits(path, head) {
            let frame = path.frames.last_mut().expect("a frame");
            frame.at = frame.code.index[&head];
            path.resumed = false;
            path.due = Some(Box::new(Due::Invariant(wanted)));
            return Ok(None);
        }
        self.cover(path, &wanted)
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

    /// Gives the path, at the head of the loop `wanted` or on its way there past the bound, the loop's invariant.
    pub(super) fn cover(&mut self, path: &mut Path, wanted: &Wanted) -> Step {
        let frame = path.frames.last().expect("a frame");
        let what = format!("{}.{} at pc {}", frame.class.name.replace('/', "."), frame.method, wanted.head);
        Ok(match self.covered(path, wanted.head, wanted.from)? {
            Covered::GoesOn => None,
            Covered::Ends => Some(End::Back(wanted.head, None)),
            Covered::Not(why) => Some(End::Unwound(format!("{what}; no invariant was found that covers its further iterations: {why}{}", wanted.offered))),
        })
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
    /// (such as a concrete initializer that an iteration reaches while an
    /// invariant is looked for) are not marked extended and keep their normal
    /// invariant path.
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
    ///   not write holds, or a long the counter is widened to), and leaves the loop on comparing them; the loop's
    ///   one back edge is a `goto` right after the counter's one `iinc`, and nothing jumps to that `goto` past the
    ///   `iinc`.
    /// - **tested at its end** (`do … while`): the back edge is the comparison, right after the counter's `iinc`,
    ///   and nothing jumps to the test past the `iinc`.
    ///
    /// The counter is then followed, as the `int` it is, from the value it has now to where the test fails. A loop
    /// may leave earlier (a `break`, a `return`, an exception): the count is the most it goes round, which is what a
    /// bound has to cover. None for any other shape, a counter or a limit that is no constant in this state, and a
    /// counter that does not leave within [`MOST_TRIPS`].
    pub(super) fn trips(&self, path: &Path, head: u32, from: u32) -> Option<(u64, u64)> {
        self.trips_from(path, head, from, false, MOST_TRIPS)
    }

    /// The least and the greatest number, signed, that has the bits of `bits` which are constants.
    fn between(&self, bits: &Bits) -> (i64, i64) {
        let word = |unknown: &dyn Fn(bool) -> bool| {
            let word = bits.iter().enumerate().fold(0u64, |word, (i, &bit)| {
                let set = if bit == TRUE || bit == FALSE { bit == TRUE } else { unknown(i + 1 == bits.len()) };
                word | u64::from(set) << i
            });
            if bits.len() == 32 { i64::from(word as u32 as i32) } else { word as i64 }
        };
        (word(&|sign| sign), word(&|sign| !sign))
    }

    /// [`Engine::trips`], and with `farthest` the most it may be where the counter or the limit has bits that are no
    /// constants, also for a loop that is only being entered. None where that is more than `limit`.
    fn trips_from(&self, path: &Path, head: u32, from: u32, farthest: bool, limit: u64) -> Option<(u64, u64)> {
        use crate::classfile::bytecode::{CmpOp, Kind, Narrow};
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
        let taken = match frame.back_edges.get(&head) {
            Some(taken) => u64::from(*taken),
            None if farthest => 0,
            None => return None,
        };
        let fixed = |bits: &Bits| -> Option<Operand> {
            let (least, most) = self.between(bits);
            (farthest || least == most).then_some(Operand::Fixed(least, most))
        };
        let written = |slot: u16| (first..=last).any(|at| matches!(insns[at], Insn::Store(_, s) | Insn::IInc(s, _) if s == slot));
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
        // The int whose last instruction is at `at`: what it is, and where it begins.
        let int = |at: usize| -> Option<(Operand, usize)> {
            match insns.get(at)? {
                Insn::IConst(value) => Some((Operand::Fixed(i64::from(*value), i64::from(*value)), at)),
                Insn::Ldc(index) => match frame.class.pool.loadable(*index).ok()? {
                    BootstrapArg::Int(value) => Some((Operand::Fixed(i64::from(value), i64::from(value)), at)),
                    _ => None,
                },
                Insn::Load(Kind::Int, slot) if written(*slot) => counter(*slot).map(|(_, by)| (Operand::Counter(*slot, by), at)),
                Insn::Load(Kind::Int, slot) => match frame.locals.get(usize::from(*slot)) {
                    Some(Some(Val::I(bits))) => Some((fixed(bits)?, at)),
                    _ => None,
                },
                Insn::ArrayLength => match insns.get(at.checked_sub(1)?)? {
                    Insn::Load(Kind::Ref, slot) if !written(*slot) => match frame.locals.get(usize::from(*slot)) {
                        Some(Some(Val::R(Some(o)))) => Some((fixed(&path.objects.get(*o)?.array.as_ref()?.length)?, at - 1)),
                        _ => None,
                    },
                    _ => None,
                },
                _ => None,
            }
        };
        // The same of a long: an int widened, or one the loop does not write.
        let long = |at: usize| -> Option<(Operand, usize)> {
            match insns.get(at)? {
                Insn::LConst(value) => Some((Operand::Fixed(*value, *value), at)),
                Insn::Ldc(index) => match frame.class.pool.loadable(*index).ok()? {
                    BootstrapArg::Long(value) => Some((Operand::Fixed(value, value), at)),
                    _ => None,
                },
                Insn::Convert(Kind::Int, Narrow::To(Kind::Long)) => int(at.checked_sub(1)?),
                Insn::Load(Kind::Long, slot) if !written(*slot) => match frame.locals.get(usize::from(*slot)) {
                    Some(Some(Val::J(bits))) => Some((fixed(bits)?, at)),
                    _ => None,
                },
                _ => None,
            }
        };
        // The operands a comparison at `at` takes, the second read first.
        let compared = |at: usize| -> Option<(Operand, Operand, Cond, u32, usize)> {
            match insns.get(at)? {
                Insn::IfICmp(cond, target) => {
                    let (second, begins) = int(at.checked_sub(1)?)?;
                    let (one, begins) = int(begins.checked_sub(1)?)?;
                    Some((one, second, *cond, *target, begins))
                }
                Insn::If(cond, target) if matches!(insns.get(at.checked_sub(1)?)?, Insn::Cmp(CmpOp { kind: Kind::Long, .. })) => {
                    let (second, begins) = long(at.checked_sub(2)?)?;
                    let (one, begins) = long(begins.checked_sub(1)?)?;
                    Some((one, second, *cond, *target, begins))
                }
                Insn::If(cond, target) => {
                    let (one, begins) = int(at.checked_sub(1)?)?;
                    Some((one, Operand::Fixed(0, 0), *cond, *target, begins))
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
        let trips = limit;
        let (slot, by, limit, counter_first) = match (one, second) {
            // As far as it can go: up to the greatest the limit can be, or down to the least.
            (Operand::Counter(slot, by), Operand::Fixed(least, most)) => (slot, by, if by > 0 { most } else { least }, true),
            (Operand::Fixed(least, most), Operand::Counter(slot, by)) => (slot, by, if by > 0 { most } else { least }, false),
            _ => return None,
        };
        // The `iinc` is the one right before the back edge or the test: it runs once in every iteration.
        let (stepped, _) = counter(slot)?;
        let expected = if at_end { compared(last)?.4.checked_sub(1)? } else { last.checked_sub(1)? };
        if stepped != expected {
            return None;
        }
        let stays = |value: i32| {
            let value = i64::from(value);
            let holds = if counter_first { cond.holds(value.cmp(&limit)) } else { cond.holds(limit.cmp(&value)) };
            holds == stays_when
        };
        // At its head the test sees the counter as it is now; at its end the counter as it is now has passed it,
        // and the next test sees it one step on.
        let Some(Some(Val::I(bits))) = frame.locals.get(usize::from(slot)) else { return None };
        // Where it can be more than one number: the farthest from the limit.
        let mut value = match fixed(bits)? {
            Operand::Fixed(least, most) => i32::try_from(if by > 0 { least } else { most }).ok()?,
            Operand::Counter(..) => return None,
        };
        if at_end {
            value = value.wrapping_add(by);
        }
        let mut more = 0u64;
        while stays(value) {
            more += 1;
            if more > trips {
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

    /// Whether the loop whose back edge the path has just taken once more than the bound allows goes round only a few more
    /// times, by its counter and a limit that is a constant in the state the path is in ([`Engine::trips`]). To follow it
    /// to its end is then less work than to find an invariant, and nothing of what it computes is lost. Where the counter
    /// is no constant (paths of two iterations were joined), the bits of it that are say how far it can be from the limit.
    /// Nothing rests on the answer but the work: past as many iterations the loop gets an invariant after all.
    ///
    /// Where the bits do not say, the solver is asked of a loop that has one way round and calls nothing: a copy of an
    /// array whose length the path has a bound of. An invariant of it has lost what it copied, and to follow it is one
    /// path for each length.
    pub(super) fn ends_soon(&mut self, path: &Path, head: u32, from: u32) -> Result<bool, Stop> {
        if !self.invariants || self.previous.is_some() {
            return Ok(false);
        }
        let most = u64::from(self.unwind) + FEW_TRIPS;
        if self.trips_from(path, head, from, true, most).is_some_and(|(_, edges)| edges <= most) {
            return Ok(true);
        }
        let Some((counter, by, limit, cond)) = self.plain_loop(path, head, from) else { return Ok(false) };
        let taken = path.frames.last().and_then(|frame| frame.back_edges.get(&head)).map_or(0, |taken| u64::from(*taken));
        let Some(left) = most.checked_sub(taken) else { return Ok(false) };
        let on = self.b.constant(left as i64 * i64::from(by), 32);
        let then = self.b.add(&counter, &on);
        let leaves = self.compare(cond, &then, &limit);
        if leaves == FALSE || path.models.iter().any(|model| !self.b.holds(&mut model.clone(), leaves)) {
            return Ok(false);
        }
        let mut assumptions = path.cond.clone();
        assumptions.push(-leaves);
        Ok(self.within(&assumptions, PROBE_CONFLICTS)? == Some(false))
    }

    /// The counter, its step, the limit and the condition on which it leaves, of a loop tested at its head that has one way
    /// round and calls nothing: `for (int i = ...; i < n; i++) to[i] = from[i];`, where `n` is a local or the length of an
    /// array that a local holds, and the loop writes neither. Other cursors may go along with the counter.
    fn plain_loop(&self, path: &Path, head: u32, from: u32) -> Option<(Bits, i32, Bits, Cond)> {
        let frame = path.frames.last()?;
        let code = &frame.code;
        let (first, last) = (*code.index.get(&head)?, *code.index.get(&from)?);
        let local = |slot: u16| frame.locals.get(usize::from(slot))?.as_ref();
        let insns = code.insns.get(first..=last)?;
        let (counter, held, limit, cond, out, rest) = match insns {
            [Insn::Load(Kind::Int, counter), Insn::Load(Kind::Int, n), Insn::IfICmp(cond, out), rest @ .., Insn::Goto(_)] => match local(*n)? {
                Val::I(bits) => (*counter, *n, bits.clone(), *cond, *out, rest),
                _ => return None,
            },
            [Insn::Load(Kind::Int, counter), Insn::Load(Kind::Ref, array), Insn::ArrayLength, Insn::IfICmp(cond, out), rest @ .., Insn::Goto(_)] => match local(*array)? {
                Val::R(Some(o)) => (*counter, *array, path.objects[*o].array.as_ref()?.length.clone(), *cond, *out, rest),
                _ => return None,
            },
            _ => return None,
        };
        let one_way = rest.iter().all(|insn| match insn {
            Insn::InvokeStatic(_) | Insn::InvokeSpecial(_) | Insn::InvokeVirtual(_) | Insn::InvokeInterface(_) | Insn::InvokeDynamic(_) => false,
            Insn::Store(_, slot) => *slot != counter && *slot != held,
            Insn::IInc(slot, _) => *slot != held,
            insn => insn.targets().is_empty(),
        });
        let mut steps = rest.iter().filter_map(|insn| match insn {
            Insn::IInc(slot, by) if *slot == counter => Some(i32::from(*by)),
            _ => None,
        });
        let (Some(by), None) = (steps.next(), steps.next()) else { return None };
        let Val::I(value) = local(counter)? else { return None };
        (one_way && by != 0 && !(head..=from).contains(&out)).then(|| (value.clone(), by, limit, cond))
    }

    /// Whether the path is at the head of a loop that needed an invariant before in this run, entered afresh, on
    /// a path that is past a summarized loop already: the loop is then given its invariant at once, of all its
    /// iterations, and not unwound to the bound first. A loop of many iterations inside one of many more (a key
    /// schedule's, run for each of a hash's rounds) is otherwise unwound to the bound each time the outer one
    /// goes round. Where no invariant is found the loop is unwound as any other. In a pair of versions the loop is
    /// one this path summarized since its version began ([`Path::summarized`]), so that whether a loop is given its
    /// invariant at its entry or past the bound is the same on both sides, and their states tie ([`ties`]).
    pub(super) fn summarize_at_entry(&mut self, path: &mut Path) -> Result<Option<Covered>, Stop> {
        let frame = path.frames.last().expect("a frame");
        let pc = frame.pc();
        let asked = matches!(&self.past, Past::FromEntry(loops) if loops.contains(&(frame.class.name.clone(), frame.method.clone(), pc)));
        if !asked && (!path.loose || self.known_loops.is_empty()) {
            return Ok(None);
        }
        let known = asked || match &self.previous {
            Some(previous) => path.summarized.contains(&(ties::unprefixed(&frame.class.name, previous), frame.method.clone(), pc)),
            None => self.known_loops.contains_key(&(frame.class.name.clone(), frame.method.clone(), pc)),
        };
        let Some(&(_, last)) = frame.code.loops.iter().find(|(head, _)| *head == pc) else { return Ok(None) };
        if frame.back_edges.contains_key(&pc) || frame.summarized.contains_key(&pc) || !known {
            return Ok(None);
        }
        if self.ends_soon(path, pc, last)? {
            return Ok(None);
        }
        match self.covered(path, pc, pc)? {
            Covered::Not(_) => {
                path.frames.last_mut().expect("a frame").back_edges.insert(pc, 0);
                Ok(None)
            }
            covered => Ok(Some(covered)),
        }
    }

    /// The path took the back edge from `from` to the head `head` of a loop whose head has had states of several structures.
    /// It ends if one of those an invariant was shown of stands for the state it is in: of the same structure, unlike it in
    /// what that loop's iterations write alone, and with every candidate holding of every input that takes the path. The
    /// solver says so here, and nothing rests on how a search told the ways round apart. Any other state is one more to go
    /// on from.
    pub(super) fn back_at(&mut self, path: &mut Path, head: u32, from: u32) -> Step {
        let stood = path.frames.last().expect("a frame").stood.get(&head).cloned().unwrap_or_default();
        let mut back = path.clone();
        self.head(&mut back, path.frames.last().expect("a frame").code.index[&head]);
        for stands in stood.iter().rev() {
            if self.stand(stands, &back)? {
                return Ok(Some(End::Back(head, None)));
            }
        }
        path.frames.last_mut().expect("a frame").summarized.remove(&head);
        self.summarize(path, head, from)
    }

    /// The state `base` with the classes of `wanted` initialized that an iteration was the first to use, as far as each may as
    /// well have been before the loop. Its initializer is run from this state the way a lemma's proof runs one, where a
    /// read of anything a program can change before it initializes the class ends the run ([`Engine::reads`]). What it
    /// made is taken over if it went one way, for every input, and wrote nothing but static fields of the classes it
    /// initialized: running it now or later is then the same to every instruction. A class for which that is not so
    /// stays as it was.
    fn initialise_early(&mut self, mut base: Path, wanted: &BTreeMap<String, ClassState>) -> Result<Path, Stop> {
        if self.previous.is_some() || self.pure.is_some() || self.frame.is_some() || base.classes.values().any(|state| *state == ClassState::InProgress) {
            return Ok(base);
        }
        for class in wanted.iter().filter(|(_, state)| **state == ClassState::Done).map(|(class, _)| class) {
            if base.classes.contains_key(class) || self.late.contains(class) {
                continue;
            }
            let noted = self.noted();
            self.pure = Some(Default::default());
            let run = self.initialised(base.clone(), class);
            self.pure = None;
            match run? {
                Some(path) if only_added(&base, &path) => {
                    // What the run marked as there before it ([`Obj::given`]) is what it was.
                    let made = path.objects.into_iter().skip(base.objects.len()).map(|o| Obj { given: false, ..o });
                    base.objects.extend(made);
                    base.loose |= path.loose;
                    base.unbound_platform_value = base.unbound_platform_value.or(path.unbound_platform_value);
                    (base.literals, base.classes, base.statics) = (path.literals, path.classes, path.statics);
                }
                _ => {
                    self.put_back(noted);
                    self.late.insert(class.clone());
                }
            }
        }
        Ok(base)
    }

    /// The path once `class` is initialized on it, where that goes one way and by nothing this run refuses.
    fn initialised(&mut self, mut path: Path, class: &str) -> Result<Option<Path>, Stop> {
        let depth = path.frames.len();
        loop {
            match self.initialise_class(&mut path, class) {
                Ok(Initialising::Ready) => return Ok(Some(path)),
                Ok(Initialising::Running) => {
                    path.probing = Some(Probe::call(depth + 1));
                    match self.iterate(path) {
                        Ok(Some(Ways { mut backs, broken, stopped: None, .. })) if backs.len() == 1 && broken.is_empty() => path = backs.pop().expect("one"),
                        Ok(_) | Err(Stop::Unsupported(_)) => return Ok(None),
                        Err(stop) => return Err(stop),
                    }
                }
                Ok(_) | Err(Stop::Unsupported(_)) => return Ok(None),
                Err(stop) => return Err(stop),
            }
        }
    }

    /// Puts `back`, which took a back edge, at the loop's head `at` in the form a state there is compared in: without what
    /// is not read again, and with one array where there was a choice ([`Engine::unite`]).
    fn head(&mut self, back: &mut Path, at: usize) {
        let top = back.frames.last_mut().expect("a frame");
        top.at = at;
        top.forget_dead();
        self.unite(back);
        runtime::forget_boxes(back);
    }

    /// Whether every state that `back` stands for is one that the state of `stands` does.
    fn stand(&mut self, stands: &Stands, back: &Path) -> Result<bool, Stop> {
        let outer = std::mem::replace(&mut self.lays, stands.lays.clone());
        let found = self.stood(stands, back);
        self.lays = outer;
        found
    }

    fn stood(&mut self, stands: &Stands, back: &Path) -> Result<bool, Stop> {
        let Ok(changed) = differences(&stands.start, back, true, |object, key| self.holds_default(object, key)) else { return Ok(false) };
        if changed.places.iter().any(|(place, kind)| stands.written.get(place) != Some(kind)) {
            return Ok(false);
        }
        let lits: Vec<Lit> = stands.candidates.iter().map(|candidate| self.holds(back, &changed.there, candidate).unwrap_or(FALSE)).collect();
        if lits.contains(&FALSE) {
            return Ok(false);
        }
        Ok(matches!(self.failing(&back.cond, &lits, &mut Asked::default())?, Failing::Nothing))
    }

    /// Finds an invariant of the iterations of the loop headed at `head` from the state `path` is in, and leaves
    /// the path at the head in the state that stands for them all: `Some` with why, where none was found, the
    /// path as it was.
    fn covered(&mut self, path: &mut Path, head: u32, from: u32) -> Result<Covered, Stop> {
        // What a loop around this one lays down in an array is none of this one's.
        let outer = std::mem::take(&mut self.lays);
        let found = self.search(path, head, from);
        self.lays = outer;
        found
    }

    fn search(&mut self, path: &mut Path, head: u32, from: u32) -> Result<Covered, Stop> {
        let depth = path.frames.len();
        let frame = path.frames.last().expect("a frame");
        let what = format!("{}.{} at pc {head}", frame.class.name.replace('/', "."), frame.method);
        let known = (frame.class.name.clone(), frame.method.clone(), head);
        let unwound = |why: String| -> Result<Covered, Stop> { Ok(Covered::Not(why)) };
        let Some(&at) = frame.code.index.get(&head) else { return unsupported(format!("jump to no instruction at pc {head}")) };
        let last = frame.code.loops.iter().find(|(h, _)| *h == head).map_or(from, |(_, last)| *last);
        // Probe::left stops at the first instruction outside [head, last]. A later
        // jump into this interval would bring back writes we never checked. A jump
        // from inside to a lower head could also end an enclosing probe as if the
        // inner loop had covered that edge (javac's labelled continue).
        let code = &frame.code;
        let end = code.index[&last];
        if code.loops.iter().any(|&(to, from)| head < to && to <= last && last < from)
            || code.insns[at..=end].iter().any(|insn| insn.targets().iter().any(|&to| to < head))
        {
            return unwound("a backward branch crosses the loop boundary".into());
        }
        // Exception transfers do not go through jump, so even a handler *before*
        // the head can return to this loop with its old summary still installed.
        if code.handlers.iter().any(|h| {
            let (handler, until) = (u32::from(h.handler_pc), u32::from(h.end_pc));
            handler < head && head < until
                || handler <= last && code.pcs.get(end + 1).is_some_and(|&after| after < until)
        }) {
            return unwound("an exception handler can re-enter the loop".into());
        }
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
        self.unite(&mut base);
        runtime::forget_boxes(&mut base);
        // On the main path of a pair of versions, a state whose key a summary was made from goes on as that one.
        let tie = if self.indexed.is_none() { self.state_key(&base) } else { None };
        if let Some(tie) = &tie {
            if let Some(tied) = self.reused(&base, tie)? {
                let (written, ends) = tied.1;
                if !ends {
                    self.assumed.insert(unended(&what));
                }
                self.loops.insert(what);
                let Known { failed, computed, tested, times, .. } = self.known_loops.get(&known).cloned().unwrap_or_default();
                self.known_loops.insert(known, Known { written, failed, computed, tested, times });
                *path = tied.0;
                self.passed(path, head);
                return Ok(Covered::GoesOn);
            }
        }
        // What the loop wrote the last time it was summarized, where the state holds such a place, and no
        // candidate of a shape an iteration did not keep then. A place of an object nothing reachable holds (an
        // array an earlier call of the loop's method made and dropped) is one no iteration writes: it is left out,
        // and a loop entered once for each of many calls does not carry every earlier call's arrays.
        let Known { mut written, failed, mut computed, mut tested, times } = self.known_loops.get(&known).cloned().unwrap_or_default();
        self.write_zeros(&mut base, &written);
        let here = by_allocation(&base);
        let held = reachable(&base);
        written.retain(|place, was| match place {
            Place::Local(slot) => base.frames.last().and_then(|f| f.locals.get(*slot)).and_then(|v| v.as_ref()).and_then(kind) == Some(*was),
            Place::Field(made, key) => held.contains(made) && here.get(made).and_then(|&o| base.objects[o].fields.get(key)).and_then(kind) == Some(*was),
            Place::Static(class, name) => base.statics.get(&(class.clone(), name.clone())).and_then(kind) == Some(*was),
            Place::Length(made) => held.contains(made) && here.get(made).is_some_and(|&o| base.objects[o].is_array()),
            Place::Cells(made) => held.contains(made) && here.get(made).is_some_and(|&o| base.objects[o].class.starts_with('[') && base.objects[o].array.as_ref().is_some_and(|a| cell_width(&a.element) == was.0)),
        });
        computed.retain(|number| self.scalar(&base, &here, number).is_some());
        let mut failed = failed;
        if self.previous.is_none() && !base.models.is_empty() {
            let given = std::mem::take(&mut base.models);
            base.models = (0..given.len().max(BEGINNINGS)).map(|k| self.varied(&base, given[k % given.len()].clone(), &base.cond, k)).collect();
        }
        self.short_samples(&mut base)?;
        let around = Probe { depth, head, last, call: false };
        // The arrays that were looked at for a piece of a text the loop lays down in them.
        let mut tried: BTreeSet<u64> = BTreeSet::new();
        let mut reached = self.follow_laid(&mut base, &around, at, &mut written, &mut tried)?;
        self.write_zeros(&mut base, &written);
        let mut numbers = self.numbers(&base, &written, &computed, &tested, &mut reached);
        let mut candidates = if written.is_empty() { Vec::new() } else { self.candidates(&base, &written, &numbers, &failed) };
        // The candidates of a loop summarized before are mostly kept: whether they hold now is asked first, and
        // not after an iteration from a state that takes them for granted. An input that one does not hold of is a sample of the
        // state like any other, and followed: what else it breaks need not be found out one by one.
        for _ in 0..MOST_LEARNED {
            if candidates.is_empty() {
                break;
            }
            let mut broke = Vec::new();
            candidates = self.shown(&base, &numbers, &failed, candidates, &mut broke)?;
            if broke.is_empty() || self.previous.is_some() {
                break;
            }
            base.models.extend(broke);
            reached = self.follow_laid(&mut base, &around, at, &mut written, &mut tried)?;
            self.write_zeros(&mut base, &written);
            numbers = self.numbers(&base, &written, &computed, &tested, &mut reached);
            candidates = self.candidates(&base, &written, &numbers, &failed);
        }
        // Everything stated so far in this search.
        let mut told: BTreeSet<(Scalar, Form)> = BTreeSet::new();
        // How often each relation that an iteration broke was given another round.
        let mut again: BTreeMap<(Scalar, Form), u8> = BTreeMap::new();
        // Whether what three numbers come to was stated.
        let mut read_off = false;
        // Which numbers the loop's code goes by, and the differences that statements are made of on that account.
        let mut named = Named::default();
        let mut taken: BTreeSet<Scalar> = BTreeSet::new();
        for round in 0..MOST_ROUNDS {
            told.extend(candidates.iter().map(|c| (c.of.clone(), c.form.clone())));
            // What this round's iteration takes for granted. The loop's invariant is a set that is still this one at the
            // round's end: a candidate dropped was granted, and one stated since was not.
            let granted = candidates.clone();
            // The state an iteration starts in: what is written any value the candidates allow.
            let mut start = base.clone();
            let any = self.havoc(&mut start, &written, &candidates, None);
            let made_so = self.couple(&mut start, &any, &candidates);
            let there = by_allocation(&start);
            // What the others say together is granted with them, and asked for with them: an iteration keeps it if it keeps those.
            let implied = if self.previous.is_none() { self.implied_candidates(&start, &candidates, &made_so)? } else { HashSet::new() };
            let mut borne_out: BTreeSet<(Scalar, Form)> = BTreeSet::new();
            for candidate in &candidates {
                match self.holds(&start, &there, candidate) {
                    Some(TRUE) | None => {}
                    Some(lit) if implied.contains(&lit) => {
                        borne_out.insert((candidate.of.clone(), candidate.form.clone()));
                    }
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
            // The states that inputs were followed to are among the ones it stands for, and take most ways round.
            for k in 0..reached.states.len().min(MOST_CARRIED) {
                let state = &reached.states[k * SPREAD % reached.states.len()];
                let mut model = self.carried(&reached.inputs, state, &base, &start, &written);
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
            probe.probing = Some(Probe { depth, head, last, call: false });
            probe.loose = true;
            probe.frames.last_mut().expect("a frame").summarized.insert(head, true);
            let had = self.pieces.len();
            // What the paths of a round meet is on the run's record if it is the last one, which are the run's own.
            let mut noted = self.noted();
            let outside = self.leaving.replace(Vec::new());
            let ways = self.iterate(probe);
            let left = std::mem::replace(&mut self.leaving, outside).unwrap_or_default();
            let Some(Ways { mut backs, broken, stopped, indexed, differed, compared }) = ways? else {
                return unwound(NO_ITERATION.into());
            };
            // A path that ends at a gap may be one from a state that is no longer among them once more is known, unless it is of an
            // input that was followed there. So may one on which an assertion inside the loop fails.
            let stopped = match stopped {
                Some(stopped) if reached.stopped || self.previous.is_some() => return stopped.gives_up(),
                None if self.previous.is_some() && !broken.is_empty() => return unwound(NO_ITERATION.into()),
                stopped => stopped,
            };
            for back in &mut backs {
                self.head(back, at);
            }
            let mut grew = false;
            // The ways round that leave the head in a state of this structure, and why the others do not.
            let mut kept: Vec<(&Path, HashMap<u64, usize>)> = Vec::with_capacity(backs.len());
            let mut other: Option<String> = None;
            let mut others: Vec<&Path> = Vec::new();
            for back in &backs {
                if self.boxes_before(&mut base, back) {
                    self.boxes_before(&mut start, back);
                    grew = true;
                }
                // A class met for the first time in the loop, whose initialization runs nothing, is as well met before it.
                if let Some(before) = self.with_classes_of(&base, back, &mut noted)? {
                    base = before;
                    // The other ways round this iteration are held to the same classes.
                    start.classes = base.classes.clone();
                    grew = true;
                    continue;
                }
                match differences(&start, back, self.previous.is_none(), |object, key| self.holds_default(object, key)) {
                    Ok(changed) => {
                        kept.push((back, changed.there));
                        for (place, kind) in changed.places {
                            grew |= written.insert(place, kind).is_none();
                        }
                    }
                    // In a pair of versions both sides are to go on at the same points ([`ties`]).
                    Err(why) if self.previous.is_some() => return unwound(why),
                    Err(why) => {
                        other = Some(why);
                        others.push(back);
                    }
                }
            }
            // A buffer that was seen to be given a piece of a text is one of which that is kept.
            grew |= self.pieces.len() > had && written.keys().any(|place| matches!(place, Place::Cells(made) if self.pieces.contains_key(made)));
            // What it compares is what a statement may be excused by.
            let known_pairs = tested.len();
            self.pairs(&mut tested, &numbers, &start, &backs, &compared, &differed);
            let compares_more = tested.len() > known_pairs;
            numbers.iter_mut().for_each(|number| number.against = against(&tested, &number.of));
            // A difference that the iteration computes is a number of the loop's from here on, by the numbers it is seen to be of.
            if grew {
                named = Named::default();
            } else {
                self.name(&mut named, &numbers, &start, &indexed, &differed);
                let differences: Vec<Scalar> = named.differences.iter().filter_map(|(_, numbers)| numbers.first().cloned()).collect();
                // One that turned out to be of other numbers is no number of the loop's.
                for number in std::mem::take(&mut taken) {
                    if differences.contains(&number) {
                        taken.insert(number);
                    } else if computed.remove(&number) {
                        numbers.retain(|known| known.of != number);
                        candidates.retain(|candidate| candidate.of != number);
                    }
                }
                for number in differences {
                    if computed.len() < MOST_COMPUTED && computed.insert(number.clone()) {
                        taken.insert(number);
                        grew = true;
                    }
                }
            }
            if grew {
                self.put_back(noted);
                if self.pieces.len() > had || self.lay(&mut base, &around, &written, &mut tried)? {
                    reached = self.follow_laid(&mut base, &around, at, &mut written, &mut tried)?;
                }
                self.write_zeros(&mut base, &written);
                numbers = self.numbers(&base, &written, &computed, &tested, &mut reached);
                // What an iteration taught stands, beside what is stated of the places it wrote for the first time.
                let learned = std::mem::replace(&mut candidates, self.candidates(&base, &written, &numbers, &failed));
                // An order that was as good as said by another statement may be the one to keep now.
                told.clear();
                for candidate in learned.into_iter().filter(|candidate| matches!(candidate.form, Form::Either(..))) {
                    if !candidates.iter().any(|c| c.says(&candidate)) {
                        candidates.push(candidate);
                    }
                }
                continue;
            }
            if let Some(why) = &other {
                let frame = path.frames.last().expect("a frame");
                if frame.structures.get(&head).is_some_and(|&had| had >= MOST_STRUCTURES) {
                    return unwound(why.clone());
                }
                // No way round keeps the structure: the iteration is taken as one more, and the loop looked at again after it.
                if kept.is_empty() {
                    self.put_back(noted);
                    if !self.ends_throughout(&known, &start, &backs)? {
                        self.assumed.insert(unended(&what));
                    }
                    *path = self.one_more(base, head);
                    return Ok(Covered::GoesOn);
                }
            }
            // An index into an array is a candidate of a number the iteration used as one into that array. The
            // iteration ran from a state that took every candidate for granted: one dropped is another round.
            candidates.retain(|candidate| match &candidate.form {
                Form::Index(array) if !self.scalar(&start, &there, &candidate.of).is_some_and(|value| indexed.iter().any(|noted| noted.array == *array && noted.index == value)) => {
                    failed.insert((candidate.of.clone(), candidate.form.shape()));
                    false
                }
                _ => true,
            });
            let places = self.places(&named, &numbers, &start);
            candidates.retain(|candidate| candidate.form.place().is_none_or(|(one, two)| places.iter().any(|c| c.of == candidate.of && c.form.place() == Some((one, two)))));
            // A number that an iteration moves on by a constant is no flag, and has no bound but one that the code names.
            for (back, at) in &kept {
                for number in numbers.iter_mut().filter(|number| number.moves && !number.steps && !number.of.computed() && !number.of.of_a_piece()) {
                    let (Some(was), Some(is)) = (self.scalar(&start, &there, &number.of), self.scalar(back, at, &number.of)) else { continue };
                    let by = self.b.sub(&is, &was);
                    number.steps = self.b.constant_value(&by).is_some_and(|by| by != 0);
                }
            }
            // What the states back at the head keep, one state after the other: every candidate of the state in one
            // question, and the ones it fails dropped, by the inputs that come back there before the solver is
            // asked. A state is reached under the start's condition and what the iteration took on its way, which
            // are the question's own terms: over all the states at once they would be a choice the solver has to
            // make. What a state was shown to keep it keeps when another drops candidates.
            let mut weakened: Vec<Candidate> = Vec::new();
            let mut dropped: Vec<Candidate> = Vec::new();
            for (back, there) in &kept {
                let mut models = back.models.clone();
                let mut asked = Asked::default();
                loop {
                    let mut lits = Vec::with_capacity(candidates.len());
                    let mut broken: Vec<(Candidate, Vec<Model>)> = Vec::new();
                    candidates.retain(|candidate| {
                        let lit = self.holds(back, there, candidate).unwrap_or(FALSE);
                        let by: Vec<Model> = models.iter_mut().filter_map(|model| (!self.b.holds(model, lit)).then(|| model.clone())).collect();
                        let told = borne_out.contains(&(candidate.of.clone(), candidate.form.clone()));
                        if (lit != FALSE || told) && by.is_empty() {
                            lits.push(if told { TRUE } else { lit });
                            return true;
                        }
                        broken.push((candidate.clone(), by));
                        false
                    });
                    for (candidate, mut by) in broken {
                        failed.insert((candidate.of.clone(), candidate.form.shape()));
                        if by.is_empty() {
                            dropped.push(candidate);
                            continue;
                        }
                        let instead = self.weakened(&numbers, back, there, &mut by, &failed, &candidate);
                        // The same of the numbers it was copied from bears it out, and is stated beside it.
                        let copied = self.copied(&numbers, &start, back, there, &mut by[0], &candidate);
                        let mut borne = copied.map_or(Vec::new(), |copied| self.excused(&numbers, &base, &start, &mut by[0], copied));
                        borne.retain(|copied| !failed.contains(&(copied.of.clone(), copied.form.shape())) && !granted.iter().any(|c| c.says(copied)));
                        if instead.is_empty() || !borne.is_empty() {
                            dropped.push(candidate);
                        }
                        weakened.extend(instead.into_iter().chain(borne));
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
            weakened.retain(|candidate| round < LEARNING_ROUNDS && !candidates.iter().any(|c| c.says(candidate)) && !told.contains(&(candidate.of.clone(), candidate.form.clone())));
            if !weakened.is_empty() {
                weakened.extend(dropped.into_iter().filter(|candidate| {
                    let rounds = again.entry((candidate.of.clone(), candidate.form.clone())).or_insert(0);
                    *rounds += 1;
                    *rounds <= MOST_AGAIN && (candidate.relates() || matches!(candidate.form, Form::Unchanged(_) | Form::Since(..) | Form::Fits(_)))
                }));
            }
            for candidate in weakened {
                if !candidates.iter().any(|c| c.says(&candidate)) {
                    failed.remove(&(candidate.of.clone(), candidate.form.shape()));
                    candidates.push(candidate);
                }
            }
            // What two numbers do up to where the code says that one of them ends is stated once it is seen what the code compares.
            if compares_more && round < LEARNING_ROUNDS {
                for candidate in self.related(&base, &here, &numbers, &failed) {
                    if !told.contains(&(candidate.of.clone(), candidate.form.clone())) && !candidates.iter().any(|c| c.says(&candidate)) {
                        candidates.push(candidate);
                    }
                }
            }
            // Where a buffer's piece begins is stated once it is seen what the code goes by.
            for place in places {
                if told.contains(&(place.of.clone(), place.form.clone())) || failed.contains(&(place.of.clone(), place.form.shape())) || candidates.iter().any(|c| c.says(&place)) {
                    continue;
                }
                told.insert((place.of.clone(), place.form.clone()));
                match has(&numbers, &place.of, &place.form) {
                    Some(has) if has.iter().all(|has| *has) => candidates.push(place),
                    Some(has) => candidates.extend(excuses(&numbers, &place.of, &place.form, &has).into_iter().map(|(of, form)| Candidate { of, form, shown: false })),
                    None => {}
                }
            }
            // A write goes on with a piece only where it is known what comes next in the text and where the piece ends. As long as
            // something new is stated of that, the piece has another round. An array it is given up of holds what it held before.
            let mut lost: Vec<u64> = self.lays.keys().copied().filter(|made| !candidates.iter().any(|c| c.of == Scalar::Laid(*made, Part::Count) && c.form == Form::Whole)).collect();
            if !lost.is_empty() {
                let new = candidates.iter().any(|c| !granted.iter().any(|granted| granted.says(c)));
                lost.sort_unstable();
                lost.retain(|made| {
                    let whole = Candidate { of: Scalar::Laid(*made, Part::Count), form: Form::Whole, shown: true };
                    let rounds = again.entry((whole.of.clone(), whole.form.clone())).or_insert(0);
                    *rounds += 1;
                    let kept = new && *rounds <= MOST_WHOLE;
                    if kept {
                        failed.remove(&(whole.of.clone(), whole.form.shape()));
                        candidates.push(whole);
                    }
                    !kept
                });
                if !lost.is_empty() {
                    self.put_back(noted);
                    lost.iter().for_each(|made| self.give_up(&mut base, *made));
                    reached = self.follow_laid(&mut base, &around, at, &mut written, &mut tried)?;
                    self.write_zeros(&mut base, &written);
                    numbers = self.numbers(&base, &written, &computed, &tested, &mut reached);
                    candidates = self.candidates(&base, &written, &numbers, &failed);
                    told.clear();
                    continue;
                }
            }
            let settled = |candidates: &[Candidate]| Candidate::unchanged(&granted, candidates);
            // What three numbers come to, and what the samples say of two that the code asks about, is stated once nothing else is broken.
            // Much of it is wrong, and by then the search has the states that show it.
            if self.any_length && self.previous.is_none() && !read_off && round < LEARNING_ROUNDS && settled(&candidates) {
                read_off = true;
                for (of, form) in self.of_three(&base, &here, &numbers).into_iter().chain(limits(&numbers)) {
                    let candidate = Candidate { of, form, shown: false };
                    if !failed.contains(&(candidate.of.clone(), candidate.form.shape())) && !candidates.iter().any(|c| c.says(&candidate)) {
                        candidates.push(candidate);
                    }
                }
            }
            if !settled(&candidates) {
                self.put_back(noted);
                continue;
            }
            // What an iteration keeps holds from here on if it holds now: of every input that takes the path.
            let mut broke = Vec::new();
            let (borne, asked): (Vec<Candidate>, Vec<Candidate>) = candidates.into_iter().partition(|c| borne_out.contains(&(c.of.clone(), c.form.clone())));
            candidates = self.shown(&base, &numbers, &failed, asked.clone(), &mut broke)?;
            // A weaker entry condition admits new iterations. Even the statements implied
            // by the old conditions must be reconsidered before using this round's exits.
            let kept_all = Candidate::unchanged(&asked, &candidates);
            candidates.extend(borne.into_iter().map(|c| Candidate { shown: kept_all || c.shown, ..c }));
            if !kept_all {
                self.put_back(noted);
                if self.previous.is_none() && !broke.is_empty() && base.models.len() < 4 * MOST_MODELS {
                    base.models.extend(broke);
                    let laid = self.lays.len();
                    reached = self.follow_laid(&mut base, &around, at, &mut written, &mut tried)?;
                    self.write_zeros(&mut base, &written);
                    numbers = self.numbers(&base, &written, &computed, &tested, &mut reached);
                    if self.lays.len() != laid {
                        candidates = self.candidates(&base, &written, &numbers, &failed);
                        told.clear();
                        continue;
                    }
                    candidates.retain(|candidate| has(&numbers, &candidate.of, &candidate.form).is_none_or(|has| !has.contains(&false)));
                }
                continue;
            }
            // Where no way leads back to the head the loop does not go round again, and nobody sees there what it writes: the state is the
            // one it is in, and the path goes on through what is left of the loop. That it does come back is not ruled out where a
            // question on its way gets no answer, and is looked at again only so often.
            let looked_at = path.frames.last().and_then(|frame| frame.structures.get(&head)).map_or(0, |had| *had);
            if backs.is_empty() && self.previous.is_none() && !written.is_empty() && looked_at < MOST_STRUCTURES {
                self.put_back(noted);
                *path = self.one_more(base, head);
                return Ok(Covered::GoesOn);
            }
            if let Some(stopped) = stopped {
                return stopped.gives_up();
            }
            // Inductive: the path goes on from the head in the state that stands for every later iteration.
            let ends = if other.is_some() { self.ends_throughout(&known, &start, &backs)? } else { self.ends(&start, &backs, &written)? };
            if !ends {
                self.assumed.insert(unended(&what));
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
                            self.indexed.as_mut().expect("some").push(Indexed { array: made, index: value, site: None });
                        }
                    }
                }
            }
            // What is said of two numbers, or of what they were, stands or falls with what else is known of the state, and the
            // next state may have it. What a loop computes breaks a bound to a constant from any of them.
            failed.retain(|(of, form)| self.previous.is_some() && !matches!(form, Form::Either(..)) || !of.computed() && !form.names_another() && !matches!(form, Form::Unchanged(_) | Form::Since(..) | Form::Fits(_) | Form::Whole));
            // One of a constant is named by any number that has it, and is another in the next state.
            computed.retain(|number| candidates.iter().any(|candidate| candidate.of == *number) && !number.parts().iter().any(|part| self.scalar(&base, &here, part).is_none_or(|bits| self.b.constant_value(&bits).is_some())));
            self.known_loops.insert(known, Known { written: written.clone(), failed, computed, tested, times: times + 1 });
            if let (Some((state, numbers)), Some(previous)) = (&tie, self.previous.clone()) {
                let terms = Terms::new(&previous, numbers);
                let written: Option<Vec<_>> = written.iter().map(|(place, kind)| Some((terms.place_out(place)?, *kind))).collect();
                let candidates: Option<Vec<_>> = candidates.iter().map(|c| Some(Candidate { of: terms.scalar_out(&c.of)?, form: terms.form_out(&c.form)?, shown: true })).collect();
                if let (Some(written), Some(candidates)) = (written, candidates) {
                    self.ties.summaries.entry(*state).or_insert(Summary { written, candidates, ends, cond: base.cond.clone() });
                }
            }
            // The iteration that was just run from this state is the one that a path would run: it left the loop in the states `left`,
            // came back to the head in ones of another structure in `others`, and ended where an assertion failed. The path goes on
            // from those, under the statements that the others do not say together.
            if self.previous.is_none() {
                self.passed(&mut start, head);
                let returned = others.into_iter().map(|back| Path { due: Some(Box::new(Due::Return(head, last))), ..back.clone() });
                let ended = broken.into_iter().map(|(cond, platform)| Path { due: Some(Box::new(Due::Violation(cond, platform))), ..start.clone() });
                let mut going: Vec<Path> = returned.chain(ended).chain(left).collect();
                let stands = other.is_some().then(|| {
                    let candidates = candidates.into_iter().filter(|candidate| self.holds(&start, &there, candidate).is_none_or(|lit| !implied.contains(&lit))).collect();
                    Rc::new(Stands { start: start.clone(), written, candidates, lays: self.lays.clone() })
                });
                for state in &mut going {
                    state.probing = base.probing.clone();
                    state.resumed = false;
                    let Some(frame) = state.frames.get_mut(depth - 1) else { continue };
                    frame.summarized.insert(head, stands.is_none());
                    if let Some(stands) = &stands {
                        Rc::make_mut(frame.stood.entry(head).or_default()).push(stands.clone());
                        *frame.structures.entry(head).or_insert(0) += 1;
                    }
                }
                // What it used for an index or computed is said of the loop that this one is inside, too.
                if let Some(outer) = &mut self.indexed {
                    outer.extend(indexed);
                    self.differed.extend(differed.into_iter().take(MOST_NOTED));
                }
                let Some(first) = going.pop() else { return Ok(Covered::Ends) };
                self.pending.extend(going);
                *path = first;
                return Ok(Covered::GoesOn);
            }
            *path = match self.tie(&base, &written, &candidates)? {
                Some(tied) => tied,
                None => start,
            };
            self.passed(path, head);
            return Ok(Covered::GoesOn);
        }
        unwound(format!("none was found in {MOST_ROUNDS} rounds"))
    }

    /// The state `base` at a loop's head, for a path that goes through one more iteration of the loop. Should it come back, the loop is
    /// looked at again.
    fn one_more(&self, mut base: Path, head: u32) -> Path {
        let (bound, top) = (self.unwind, base.frames.last_mut().expect("a frame"));
        let count = top.back_edges.entry(head).or_insert(bound);
        *count = bound.max(*count);
        *top.structures.entry(head).or_insert(0) += 1;
        base
    }

    /// The statements among `candidates` that the others say together, whatever the numbers are, as literals of the state `start`
    /// that they were shown of. Each branch from there on is a question about all that its condition holds, and these are none it
    /// needs. What a statement says beside its truth (an index, how many cells an array has) keeps it.
    ///
    /// None of `made_so` is one ([`Engine::couple`]). `start` has those however the numbers are chosen that it is made of, so that
    /// nothing is needed to say them there, and an iteration that broke one would never be asked. In a loop that sets `src` to
    /// `pos` and moves `pos` on in its seventh round, that their sum stays 0 was written into the state as `pos = 0 - src`.
    fn implied_candidates(&mut self, start: &Path, candidates: &[Candidate], made_so: &HashSet<usize>) -> Result<HashSet<Lit>, Stop> {
        let there = by_allocation(start);
        let mut stated: Vec<(usize, Lit)> = Vec::with_capacity(candidates.len());
        let (mut open, mut asked): (Vec<Lit>, HashSet<Lit>) = (Vec::new(), HashSet::new());
        for (k, candidate) in candidates.iter().enumerate() {
            let Some(lit) = self.holds(start, &there, candidate).filter(|lit| *lit != TRUE) else { continue };
            if !open.contains(&lit) {
                open.push(lit);
            }
            if made_so.contains(&k) || matches!(candidate.form, Form::Index(_) | Form::Fits(_)) {
                asked.insert(lit);
            }
            stated.push((candidate.form.weight(), lit));
        }
        // The ones that say the most by themselves are left to the end.
        let mut order: Vec<(usize, Lit)> = stated.into_iter().filter(|(_, lit)| !asked.contains(lit)).collect();
        order.sort_by_key(|(weight, _)| std::cmp::Reverse(*weight));
        // Statements of numbers are what arithmetic is good at, and there are hundreds of them.
        if self.b.keeps_numbers() {
            let kept: Vec<Lit> = open.iter().copied().filter(|lit| asked.contains(lit)).collect();
            return Ok(self.b.implied_by_numbers(&kept, &order.iter().rev().map(|(_, lit)| *lit).collect::<Vec<_>>()));
        }
        let mut said: HashSet<Lit> = HashSet::new();
        for (_, lit) in order {
            if said.contains(&lit) {
                continue;
            }
            let mut assumptions: Vec<Lit> = open.iter().copied().filter(|other| *other != lit).collect();
            assumptions.push(-lit);
            if self.within(&assumptions, IMPLIED)? == Some(false) {
                open.retain(|other| *other != lit);
                said.insert(lit);
            }
        }
        Ok(said)
    }

    /// Marks the path as past the loop headed at `head` of its top frame, which an invariant covers.
    fn passed(&mut self, path: &mut Path, head: u32) {
        path.loose = true;
        let frame = path.frames.last_mut().expect("a frame");
        frame.summarized.insert(head, true);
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
        let any = self.havoc(&mut tied, written, candidates, Some(&tie));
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
    /// The inputs that broke one are added to `broke`.
    fn shown(&mut self, base: &Path, known: &[Number], failed: &BTreeSet<(Scalar, Form)>, candidates: Vec<Candidate>, broke: &mut Vec<Model>) -> Result<Vec<Candidate>, Stop> {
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
            let (plain, mut broken, mut by) = (model.clone(), Vec::new(), None);
            kept.retain(|(candidate, lit)| {
                let holds = self.b.holds(&mut model, *lit);
                if !holds {
                    broken.push(candidate.clone());
                    by = Some(-*lit);
                }
                holds
            });
            if self.previous.is_none() && broke.len() < MOST_MODELS {
                let wanted: Vec<Lit> = base.cond.iter().copied().chain(by).collect();
                broke.push(self.varied(base, plain, &wanted, broke.len()));
            }
            for candidate in broken {
                for weaker in self.weakened(known, base, &here, std::slice::from_mut(&mut model), failed, &candidate) {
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
        // Two statements of numbers that are one are one question.
        let mut met = HashSet::new();
        let mut open: Vec<Lit> = lits.iter().copied().filter(|lit| *lit != TRUE && !asked.held.contains(lit) && met.insert(*lit)).collect();
        if open.is_empty() {
            return Ok(Failing::Nothing);
        }
        let mut assumptions = cond.to_vec();
        // A statement of numbers is asked for by itself: that one of many fails is the hardest thing to ask of them ([`linear`]).
        if self.b.keeps_numbers() {
            let mut left = Vec::new();
            for lit in open {
                assumptions.push(-lit);
                match self.by_numbers(&assumptions, linear::FIRST_STEPS)? {
                    Some(true) => return Ok(Failing::By(self.b.snapshot())),
                    Some(false) => {
                        asked.held.insert(lit);
                    }
                    None => left.push(lit),
                }
                assumptions.pop();
            }
            open = left;
            if open.is_empty() {
                return Ok(Failing::Nothing);
            }
        }
        if self.witness_budget.is_some() || !asked.apart {
            assumptions.push(-self.b.all(&open));
            let answer = if self.witness_budget.is_some() { Some(self.solve(&assumptions)?) } else { self.by_solver(&assumptions, TOGETHER)? };
            match answer {
                Some(true) => return Ok(Failing::By(self.b.snapshot())),
                Some(false) => return Ok(Failing::Nothing),
                None => asked.apart = true,
            }
            assumptions.pop();
        }
        // Most of them are easy still, and a few of them together are as easy as one.
        let mut hard = Vec::new();
        let (parts, alone): (Vec<Lit>, Vec<Lit>) = open.iter().copied().partition(|lit| !asked.hard.contains(lit));
        for part in parts.chunks(PART) {
            assumptions.push(-self.b.all(part));
            match self.by_solver(&assumptions, TOGETHER)? {
                Some(true) => return Ok(Failing::By(self.b.snapshot())),
                Some(false) => asked.held.extend(part),
                None => hard.extend(part),
            }
            assumptions.pop();
        }
        asked.hard.extend(&hard);
        open = alone;
        open.extend(hard);
        for quick in [true, false] {
            let mut waiting = Vec::new();
            for lit in open {
                let work = if quick { PROBE_CONFLICTS } else { self.b.work().max(ALONE) };
                assumptions.push(-lit);
                let said = if quick { None } else { self.by_numbers(&assumptions, linear::MOST_STEPS)? };
                match if said.is_none() { self.by_solver(&assumptions, work)? } else { said } {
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
        let slots: Vec<usize> = written.keys().filter_map(|place| if let Place::Local(slot) = place { Some(*slot) } else { None }).collect();
        Ok(backs.is_empty() || !self.measures(start, backs, &slots, true)?.is_empty())
    }

    /// The same of a loop whose head has states of several structures. A run may alternate between them, so that what
    /// shows it is one local that every iteration leaves greater, or every one less, from whichever of them.
    fn ends_throughout(&mut self, known: &(String, String, u32), start: &Path, backs: &[Path]) -> Result<bool, Stop> {
        let slots: Vec<usize> = (0..start.frames.last().expect("a frame").locals.len()).collect();
        let found = self.measures(start, backs, &slots, false)?;
        let shared = self.measured.entry(known.clone()).or_insert_with(|| found.clone());
        shared.retain(|measure| found.contains(measure));
        Ok(!shared.is_empty())
    }

    /// The locals among `slots`, each with whether it grows, that every state in `backs` holds strictly greater, or strictly
    /// less, than `start` does: the first found, or all.
    fn measures(&mut self, start: &Path, backs: &[Path], slots: &[usize], first: bool) -> Result<BTreeSet<(usize, bool)>, Stop> {
        let mut found = BTreeSet::new();
        let there = HashMap::new();
        for &slot in slots {
            let scalar = Scalar::Local(slot);
            let Some(before) = self.scalar(start, &there, &scalar) else { continue };
            'direction: for grows in [true, false] {
                for back in backs {
                    let Some(after) = self.scalar(back, &there, &scalar) else { continue 'direction };
                    if after.len() != before.len() {
                        continue 'direction;
                    }
                    let moved = if grows { self.b.slt(&before, &after) } else { self.b.slt(&after, &before) };
                    if moved == TRUE {
                        continue;
                    }
                    if moved == FALSE || back.models.iter().any(|model| !self.b.holds(&mut model.clone(), moved)) {
                        continue 'direction;
                    }
                    let mut assumptions = back.cond.clone();
                    assumptions.push(-moved);
                    if self.solve(&assumptions)? {
                        continue 'direction;
                    }
                }
                found.insert((slot, grows));
                if first {
                    return Ok(found);
                }
            }
        }
        Ok(found)
    }
}

/// What is taken for granted of the loop `what` where nothing shows that it ends.
fn unended(what: &str) -> String {
    format!("the loop of {what} ends: no local of its frame was found that every iteration leaves greater, or every iteration leaves less, so what is proved holds of the runs in which it ends")
}
