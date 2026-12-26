//! What is stated of the numbers a loop writes, before the solver is asked anything ([`super`]).
//!
//! A statement here is a guess from samples: from what each number is under a few inputs that take the path to the loop's
//! head, and under the inputs that broke an earlier guess. Nothing rests on a guess being right. Each is checked of the
//! state the path is in and of every way round an iteration ([`super::Engine::holds`]), and one that fails is dropped. What a
//! guess decides is whether the invariant found says enough.

use super::*;
use std::borrow::Cow;

/// The greatest power of two that a number is stated to be at most as many times a counter of the loop's ([`Form::AtMostTimes`]).
pub(super) const MOST_TIMES: u8 = 6;

/// How many relations of three numbers are stated ([`threes`]). Two changes of the three that differ are the least to read one
/// from, and of those that fit no more than two only a few are stated.
const MOST_THREES: usize = 12;
const LEAST_CHANGES: usize = 2;
const MOST_OF_LEAST: usize = 4;

/// How many differences of two numbers that the code compares are among them.
const MOST_BESIDE: usize = 4;

/// How many statements are made of what two numbers are beside the constants that the code compares them with ([`limits`]).
const MOST_LIMITS: usize = 12;

/// How many ways a broken relation is stated again with an excuse ([`excuses`]).
pub(super) const MOST_EXCUSES: usize = 12;

/// One number a candidate is stated of.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub(super) enum Scalar {
    Local(usize),
    Field(u64, String),
    Static(String, String),
    Cell(u64, usize),
    /// How long the array of this allocation is, or the text.
    Length(u64),
    /// Where in a text the piece begins that the array of this allocation has at its front, and how many places hold it
    /// ([`super::super::fills::front`]).
    From(u64),
    Held(u64),
    /// Of the piece of a text that the loop lays down in the array of this allocation ([`super::super::fills::laid`]).
    Laid(u64, Part),
    /// The first less the second, two ints or two longs, where an iteration computes it ([`Engine::computed`]): how far a
    /// position is into the segment it is in, or what is left to read. A relation of it is one of three numbers.
    Less(Box<Scalar>, Box<Scalar>),
    /// The two added up. It is a number of no state, and only part of what is said of three ([`threes`]).
    Sum(Box<Scalar>, Box<Scalar>),
}

/// Which number of a piece that a loop lays down: how long it is so far, or where the text goes on behind it.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub(super) enum Part {
    Count,
    Next,
}

impl Scalar {
    /// Whether the two are fields of one object, or locals, or fields of one class.
    pub(super) fn beside(&self, other: &Scalar) -> bool {
        match (self, other) {
            (Scalar::Local(_), Scalar::Local(_)) => true,
            (Scalar::Field(one, _), Scalar::Field(two, _)) => one == two,
            (Scalar::Static(one, _), Scalar::Static(two, _)) => one == two,
            _ => false,
        }
    }

    /// The number a place is, where it is one: an array's cells are many.
    pub(super) fn of_place(place: &Place) -> Option<Scalar> {
        match place {
            Place::Local(slot) => Some(Scalar::Local(*slot)),
            Place::Field(made, key) => Some(Scalar::Field(*made, key.clone())),
            Place::Static(class, name) => Some(Scalar::Static(class.clone(), name.clone())),
            Place::Length(made) => Some(Scalar::Length(*made)),
            Place::Cells(_) => None,
        }
    }

    /// Whether it is computed from two numbers of the state, and is none of its own.
    pub(super) fn computed(&self) -> bool {
        matches!(self, Scalar::Less(..) | Scalar::Sum(..))
    }

    /// Whether it says which piece of a text a buffer holds.
    pub(super) fn of_a_piece(&self) -> bool {
        matches!(self, Scalar::From(_) | Scalar::Held(_))
    }

    /// Whether it is of the piece of a text that a loop lays down.
    pub(super) fn of_a_laid_piece(&self) -> bool {
        matches!(self, Scalar::Laid(..))
    }

    /// The numbers of the state that it is made of: itself, or the two it is computed from.
    pub(super) fn parts(&self) -> Vec<Scalar> {
        match self {
            Scalar::Less(one, two) | Scalar::Sum(one, two) => [one.parts(), two.parts()].concat(),
            own => vec![own.clone()],
        }
    }

    /// The number made of the ones `to` gives for its own.
    pub(super) fn renamed(&self, to: &BTreeMap<Scalar, Scalar>) -> Option<Scalar> {
        match self {
            Scalar::Less(one, two) => Some(Scalar::Less(Box::new(one.renamed(to)?), Box::new(two.renamed(to)?))),
            Scalar::Sum(one, two) => Some(Scalar::Sum(Box::new(one.renamed(to)?), Box::new(two.renamed(to)?))),
            own => to.get(own).cloned(),
        }
    }
}

/// What a candidate says of its number.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub(super) enum Form {
    AtLeast(i64),
    AtMost(i64),
    /// Its lowest bits: how many, and their value.
    Low(usize, i64),
    /// What it was in the state the search began from, a number that is no constant: what is written again is mostly another
    /// value, and sometimes the same.
    Unchanged(Bits),
    /// At least what it was there (`true`), or at most: a cursor goes on from where it was, and what is left gets less.
    Since(bool, Bits),
    /// Of an array's length: at most so many, the cells of an array in whose place each iteration may put another. While that
    /// holds they are followed one by one.
    Fits(usize),
    /// Of the piece that a loop lays down: every write went on with it, so that it is what the array holds, over what it held before.
    Whole,
    NonNegative,
    /// Not negative and below the length of the array of this allocation.
    Index(u64),
    /// The other number and this much more: two cursors that move together. Of two ints it is their difference as
    /// an int, which wraps as they do. An int beside a long is taken for the long it widens to.
    Apart(Scalar, i64),
    /// The first of the two less the second: where a buffer's piece of a text begins, by a place in the text and the place in the
    /// buffer that has the same unit.
    Between(Scalar, Scalar),
    /// The two added up (`true`), or the other taken from it, give what they gave in the state the search began from, which
    /// may depend on the input: `off += n; len -= n`. The bits are that number, as wide as the wider of the two.
    Kept(Scalar, bool, Bits),
    /// At most, or at least, the other number, signed.
    AtMostOf(Scalar),
    AtLeastOf(Scalar),
    /// Less, or more, than the other number, signed: what excuses a relation that holds from where two numbers meet.
    Below(Scalar),
    Above(Scalar),
    /// At most the other number, an int, times two to this power, both taken for longs: what a loop adds in each of the
    /// iterations it counts has a bound, and a sum of them does not wrap.
    AtMostTimes(Scalar, u8),
    /// The first of its number, or the second of the other one: two counters are level, or the source has ended.
    Either(Box<Form>, Scalar, Box<Form>),
}

impl Form {
    /// Whether it says something of two numbers.
    pub(super) fn names_another(&self) -> bool {
        matches!(self, Form::Apart(..) | Form::Between(..) | Form::Kept(..) | Form::AtMostOf(_) | Form::AtLeastOf(_) | Form::Below(_) | Form::Above(_) | Form::AtMostTimes(..) | Form::Either(..))
    }

    /// How much it takes to say it: the more, the likelier other statements say it together ([`super::Engine::implied_candidates`]).
    pub(super) fn weight(&self) -> usize {
        match self {
            Form::Either(first, _, second) => 10 + first.weight() + second.weight(),
            Form::AtMostTimes(..) => 5,
            Form::Apart(..) | Form::Between(..) | Form::Kept(..) | Form::Unchanged(_) => 1,
            Form::Since(..) => 2,
            Form::AtMostOf(_) | Form::AtLeastOf(_) => 3,
            Form::Below(_) | Form::Above(_) => 2,
            Form::Low(..) | Form::NonNegative => 4,
            Form::AtLeast(_) | Form::AtMost(_) | Form::Fits(_) | Form::Whole | Form::Index(_) => 0,
        }
    }

    /// The numbers of the state that it names beside its own.
    fn names(&self, out: &mut Vec<Scalar>) {
        match self {
            Form::Apart(other, _) | Form::Kept(other, ..) | Form::AtMostOf(other) | Form::AtLeastOf(other) | Form::Below(other) | Form::Above(other) | Form::AtMostTimes(other, _) => out.extend(other.parts()),
            Form::Between(one, two) => {
                out.extend(one.parts());
                out.extend(two.parts());
            }
            Form::Either(first, other, second) => {
                first.names(out);
                out.extend(other.parts());
                second.names(out);
            }
            Form::AtLeast(_) | Form::AtMost(_) | Form::Low(..) | Form::Unchanged(_) | Form::Since(..) | Form::Fits(_) | Form::Whole | Form::NonNegative | Form::Index(_) => {}
        }
    }

    /// The two numbers that it says a piece of a text begins by, with an excuse or none.
    pub(super) fn place(&self) -> Option<(&Scalar, &Scalar)> {
        match self {
            Form::Between(one, two) => Some((one, two)),
            Form::Either(first, ..) => first.place(),
            _ => None,
        }
    }

    /// Whether it says of its number what that was before the loop.
    fn of_before(&self) -> bool {
        match self {
            Form::Unchanged(_) | Form::Since(..) => true,
            Form::Either(first, ..) => first.of_before(),
            _ => false,
        }
    }

    /// The form said of the numbers `to` gives for its own, where it says the like of any number.
    pub(super) fn renamed(&self, to: &BTreeMap<Scalar, Scalar>) -> Option<Form> {
        Some(match self {
            Form::Apart(other, by) => Form::Apart(other.renamed(to)?, *by),
            Form::Between(one, two) => Form::Between(one.renamed(to)?, two.renamed(to)?),
            Form::AtMostOf(other) => Form::AtMostOf(other.renamed(to)?),
            Form::AtLeastOf(other) => Form::AtLeastOf(other.renamed(to)?),
            Form::Below(other) => Form::Below(other.renamed(to)?),
            Form::Above(other) => Form::Above(other.renamed(to)?),
            Form::AtMostTimes(other, power) => Form::AtMostTimes(other.renamed(to)?, *power),
            Form::Either(first, other, second) => Form::Either(Box::new(first.renamed(to)?), other.renamed(to)?, Box::new(second.renamed(to)?)),
            Form::AtLeast(_) | Form::AtMost(_) | Form::Low(..) | Form::NonNegative | Form::Unchanged(_) | Form::Since(..) => self.clone(),
            Form::Kept(..) | Form::Fits(_) | Form::Whole | Form::Index(_) => return None,
        })
    }

    /// The form with no constant: what a candidate of another state of the same loop has in common with it.
    pub(super) fn shape(&self) -> Form {
        match self {
            Form::AtLeast(_) => Form::AtLeast(0),
            Form::AtMost(_) => Form::AtMost(0),
            Form::Low(bits, _) => Form::Low(*bits, 0),
            Form::Unchanged(_) => Form::Unchanged(Vec::new()),
            Form::Since(up, _) => Form::Since(*up, Vec::new()),
            Form::Fits(_) => Form::Fits(0),
            Form::Apart(other, _) => Form::Apart(other.clone(), 0),
            Form::Kept(other, sum, _) => Form::Kept(other.clone(), *sum, Vec::new()),
            Form::Either(first, other, second) => Form::Either(Box::new(first.shape()), other.clone(), Box::new(second.shape())),
            other => other.clone(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub(super) struct Candidate {
    pub(super) of: Scalar,
    pub(super) form: Form,
    /// Whether it is shown to hold in the state the path is in: by its form, or by the solver.
    pub(super) shown: bool,
}

impl Candidate {
    /// An iteration was checked under exactly these statements. Checking their entry values
    /// can replace a failed statement with a weaker one without changing the count.
    pub(super) fn unchanged(before: &[Candidate], after: &[Candidate]) -> bool {
        before.len() == after.len() && before.iter().zip(after).all(|(x, y)| x.says(y))
    }

    /// Whether the two say the same, whatever is shown of them.
    pub(super) fn says(&self, other: &Candidate) -> bool {
        self.of == other.of && self.form == other.form
    }

    /// Whether it says something of two numbers of the state, or more.
    pub(super) fn relates(&self) -> bool {
        self.of.computed() || self.form.names_another()
    }

    /// The numbers of the state that it names.
    pub(super) fn names(&self) -> Vec<Scalar> {
        let mut names = self.of.parts();
        self.form.names(&mut names);
        names
    }

    /// The same said of the numbers `to` gives for its own. What one number was says nothing of another.
    pub(super) fn renamed(&self, to: &BTreeMap<Scalar, Scalar>) -> Option<Candidate> {
        let of = self.of.renamed(to)?;
        (of == self.of || !self.form.of_before()).then_some(())?;
        Some(Candidate { of, form: self.form.renamed(to)?, shown: false })
    }
}

/// One number a relation may name, and what it is in each of the samples at hand ([`Engine::numbers`]).
#[derive(Debug, Clone)]
pub(super) struct Number {
    pub(super) of: Scalar,
    /// Whether the loop writes it.
    pub(super) moves: bool,
    /// Whether it counts the loop's iterations: an int local that the loop's code only ever adds to, by a constant.
    pub(super) counts: bool,
    /// Whether an iteration was seen to move it on by a constant: a position, or a count. While it is 0 or 1 it looks like a flag.
    pub(super) steps: bool,
    /// Whether it is a field declared a boolean, which has no order to speak of.
    pub(super) boolean: bool,
    pub(super) width: usize,
    pub(super) values: Vec<i64>,
    /// What it was when that sample entered the loop. Nothing is known of it where a broken statement added the sample.
    pub(super) first: Vec<i64>,
    pub(super) constant: Option<i64>,
    /// What the loop's code compares it with.
    pub(super) against: Vec<Against>,
}

/// What a number is compared with.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub(super) enum Against {
    Number(Scalar),
    Constant(i64),
}

impl Number {
    /// How far it is from `other` in the sample `k`: of two ints as an int, which wraps as they do.
    pub(super) fn from(&self, other: &Number, k: usize) -> i64 {
        let by = self.values[k].wrapping_sub(other.values[k]);
        if self.width == 32 && other.width == 32 { i64::from(by as i32) } else { by }
    }

    /// Whether the loop's code compares it with `other`.
    fn compared_with(&self, other: &Scalar) -> bool {
        self.against.iter().any(|against| matches!(against, Against::Number(number) if number == other))
    }

    /// What the constants say of it that the code compares it with, two answers for each question: at most the constant, or more, and
    /// at most the number before it, or more.
    fn limits(&self) -> Vec<[Form; 2]> {
        let constants = self.against.iter().filter_map(|against| if let Against::Constant(value) = against { Some(*value) } else { None });
        let ends: BTreeSet<i64> = constants.flat_map(|value| [value.checked_sub(1), Some(value)]).flatten().filter(|end| *end < i64::MAX).collect();
        ends.into_iter().map(|end| [Form::AtMost(end), Form::AtLeast(end + 1)]).collect()
    }
}

/// The number `of` among `known`, also where it is a difference of two of them that is none of the loop's own.
pub(super) fn number<'a>(known: &'a [Number], of: &Scalar) -> Option<Cow<'a, Number>> {
    let find = |scalar: &Scalar| known.iter().find(|number| number.of == *scalar);
    if let Some(number) = find(of) {
        return Some(Cow::Borrowed(number));
    }
    let (Scalar::Less(one, two) | Scalar::Sum(one, two)) = of else { return None };
    let (one, two) = (number(known, one)?, number(known, two)?);
    let wide = one.width.max(two.width) > 32;
    let by = |x: i64, y: i64| if matches!(of, Scalar::Sum(..)) { x.wrapping_add(y) } else { x.wrapping_sub(y) };
    let both = |x: &[i64], y: &[i64]| x.iter().zip(y).map(|(x, y)| if wide { by(*x, *y) } else { i64::from(by(*x, *y) as i32) }).collect();
    Some(Cow::Owned(Number {
        of: of.clone(),
        moves: one.moves || two.moves,
        counts: false,
        steps: false,
        boolean: false,
        width: if wide { 64 } else { 32 },
        values: both(&one.values, &two.values),
        first: both(&one.first, &two.first),
        constant: None,
        against: Vec::new(),
    }))
}

/// What the number `of` is `tested` against.
pub(super) fn against(tested: &BTreeSet<(Scalar, Against)>, of: &Scalar) -> Vec<Against> {
    tested.iter().filter(|(one, _)| one == of).map(|(_, two)| two.clone()).collect()
}

/// What three numbers that the loop writes come to that stays what it was in every sample, where no two of them say it: what was read
/// of a buffer and what is left of it are what it was filled with. Each is a number, another one, and whether the two are added up.
/// They are read off how the numbers changed in each sample since the input entered the loop. Two changes that differ fit by chance
/// too, so few are stated on their word.
///
/// How far apart two are that the code compares is one number here, and what is said of one comes first: what a buffer has left is
/// where it ends less where its reader is.
pub(super) fn threes(known: &[Number]) -> Vec<(Scalar, Scalar, bool)> {
    let moves = |x: &&Number| x.moves && !x.boolean && !x.of.of_a_piece() && !x.of.of_a_laid_piece() && !matches!(x.of, Scalar::Cell(..) | Scalar::Length(_));
    let own: Vec<&Number> = known.iter().filter(moves).collect();
    let beside = own.iter().enumerate().flat_map(|(at, x)| own[at + 1..].iter().filter(|y| x.compared_with(&y.of)).map(|y| Scalar::Less(Box::new(x.of.clone()), Box::new(y.of.clone()))));
    let left: Vec<Number> = beside.filter(|left| !own.iter().any(|x| x.of == *left)).take(MOST_BESIDE).filter_map(|left| number(known, &left).map(Cow::into_owned)).collect();
    let singles = own.len();
    let of: Vec<&Number> = own.into_iter().chain(&left).collect();
    let least = |length: fn(&Number) -> usize| of.iter().map(|x| length(x)).min().unwrap_or(0);
    let mut changes: Vec<Vec<i64>> = (0..least(|x| x.first.len())).map(|k| of.iter().map(|x| x.values[k].wrapping_sub(x.first[k])).collect()).collect();
    changes.sort_unstable();
    changes.dedup();
    let mut sets: Vec<[usize; 3]> = Vec::new();
    for i in 0..of.len() {
        for j in i + 1..of.len() {
            sets.extend((j + 1..of.len()).map(|k| [i, j, k]));
        }
    }
    sets.sort_by_key(|[_, _, k]| *k < singles);
    // One number made of another says nothing new beside it.
    let apart = |a: usize, b: usize| !of[a].of.parts().iter().any(|part| of[b].of.parts().contains(part));
    let mut found = Vec::new();
    for [i, j, k] in sets.into_iter().filter(|&[i, j, k]| apart(i, j) && apart(i, k) && apart(j, k)) {
        let mut met: Vec<[i64; 3]> = changes.iter().map(|by| [by[i], by[j], by[k]]).filter(|by| *by != [0; 3]).collect();
        met.sort_unstable();
        met.dedup();
        // One that did not move leaves a relation of the other two.
        if met.len() < LEAST_CHANGES || (0..3).any(|at| met.iter().all(|by| by[at] == 0)) {
            continue;
        }
        let most = if met.len() > LEAST_CHANGES { MOST_THREES } else { MOST_OF_LEAST };
        let wide = [i, j, k].iter().any(|&at| of[at].width > 32);
        for (first, second) in [(1i64, 1i64), (1, -1), (-1, 1), (-1, -1)] {
            let left = |by: &[i64; 3]| by[0].wrapping_add(first.wrapping_mul(by[1])).wrapping_add(second.wrapping_mul(by[2]));
            if found.len() < most && met.iter().all(|by| if wide { left(by) == 0 } else { left(by) as i32 == 0 }) {
                let (one, two) = (Box::new(of[j].of.clone()), Box::new(of[k].of.clone()));
                found.push((of[i].of.clone(), if first == second { Scalar::Sum(one, two) } else { Scalar::Less(one, two) }, first == 1));
            }
        }
    }
    found
}

/// What a sum that outgrows the counter of the loop's iterations may stay below: the least few times the counter that every
/// sample has and no iteration broke yet.
pub(super) fn outgrown(sum: &Number, counter: &Number, failed: &BTreeSet<(Scalar, Form)>) -> Option<(Scalar, Form)> {
    if !sum.moves || sum.counts || !counter.counts {
        return None;
    }
    let below = |power: u8| sum.values.iter().zip(&counter.values).all(|(x, y)| *x <= y << power);
    // Twice and four times as much are what buffers and encodings come to. Past those the greatest bound says enough.
    [1, 2, MOST_TIMES].into_iter().map(|power| (power, Form::AtMostTimes(counter.of.clone(), power))).find(|(power, form)| below(*power) && !failed.contains(&(sum.of.clone(), form.clone()))).map(|(_, form)| (sum.of.clone(), form))
}

/// What excuses the samples that do not have the relation `form` of the number `of`, where others have it: a flag that
/// is set in each of those, or a number that has met another in each, and neither so in every one of the others. The
/// relation is stated as itself or the excuse: a wrapper goes on counting once its source has ended, so its count is
/// the source's position, or that position is the source's length. To say what a number has met it has to be one the
/// relation names, unless the relation is of a flag: any two numbers are equal in some sample. Only a distance and a
/// flag's one value are weakened this way: they hold or they do not, where a bound that is broken says little of where
/// it stops being true. `None` of it is taken on trust: what is stated here is a candidate like any other.
pub(super) fn excuses(known: &[Number], of: &Scalar, form: &Form, has: &[bool]) -> Vec<(Scalar, Form)> {
    let Some(x) = number(known, of) else { return Vec::new() };
    let x = &*x;
    let flag = |number: &Number| !number.steps && number.values.iter().all(|value| matches!(value, 0 | 1));
    // Whether two numbers that have met may excuse it, and what other number it names.
    let (met, other): (bool, Option<&Scalar>) = match form {
        Form::Apart(other, _) => (true, Some(other)),
        // Of the two, the one along the buffer has met something once all of it is read.
        Form::Between(_, two) => (true, Some(two)),
        // Two that move together do so up to where one of them ends.
        Form::Kept(other, ..) => (true, Some(other)),
        Form::Unchanged(_) => (true, None),
        Form::AtMost(0) | Form::AtLeast(1) if flag(x) => (true, None),
        // Nothing left of one number is another one met too.
        Form::AtMost(0) if x.of.computed() => (true, None),
        Form::AtMost(_) | Form::AtLeast(_) => (false, None),
        _ => return Vec::new(),
    };
    let (between, kept) = (matches!(form, Form::Between(..)), matches!(form, Form::Kept(..)));
    let asked = x.limits().iter().flatten().any(|answer| answer == form);
    let (held, broken): (Vec<usize>, Vec<usize>) = (0..has.len()).partition(|&k| has[k]);
    // Where the piece of a buffer begins may be so in no sample: each of them has read all that was in it, and its source has gone on.
    if held.is_empty() && !between || broken.is_empty() {
        return Vec::new();
    }
    // The likelier first: two that the code compares, and of two numbers that have met, one is mostly a limit the loop does not
    // write, and a constant is met by chance more often than another number is.
    let mut found: Vec<(u8, Scalar, Form)> = Vec::new();
    // The loop's own counter excuses nothing: that it has gone round is so of every state but the first.
    for (i, u) in known.iter().enumerate().filter(|(_, u)| u.moves && !u.counts && !u.of.computed() && !u.of.of_a_piece() && !u.of.of_a_laid_piece()) {
        if u.of != *of && flag(u) && (other.is_some() || !flag(x)) && !kept {
            for (set, excuse) in [(1, Form::AtLeast(1)), (0, Form::AtMost(0))] {
                if broken.iter().all(|&k| u.values[k] == set) && held.iter().any(|&k| u.values[k] != set) {
                    found.push((0, u.of.clone(), excuse));
                }
            }
        }
        // An answer to what the code asks of a number beside a constant goes with the answer to what it asks of another ([`limits`]).
        // Every sample so far may be one that gives the other number's answer: that too is what is stated of it.
        if u.of != *of && asked {
            let answers = u.limits().into_iter().flatten().filter(|answer| self::has(known, &u.of, answer).is_some_and(|has| broken.iter().all(|&k| has[k])));
            let new: Vec<Form> = answers.filter(|answer| !found.iter().any(|(_, number, excuse)| *number == u.of && excuse == answer)).collect();
            found.extend(new.into_iter().map(|answer| (0, u.of.clone(), answer)));
        }
        for v in known[i + 1..].iter().filter(|v| met && !v.counts && !v.of.of_a_piece() && !v.of.of_a_laid_piece()) {
            let named = |scalar: &Scalar| scalar == of || Some(scalar) == other;
            // Two others may have met too, where one is a limit: an index and the length of what it goes through.
            let limit = !v.moves || matches!(v.of, Scalar::Length(_));
            let about = match other {
                Some(_) => named(&u.of) != named(&v.of),
                None => u.of != *of && v.of != *of,
            };
            let apart = other.is_some() && !about && (limit || between && u.of.beside(&v.of)) && !named(&u.of) && !named(&v.of);
            // Or any two that the loop's code compares: a source is where its reader is unless the reader's buffer has something left,
            // which its cursors say, and a reader that has all it was asked for leaves the rest there.
            let tested = u.compared_with(&v.of);
            if !about && !apart && !tested || (other.is_some() || !flag(x)) && (u.boolean || v.boolean) {
                continue;
            }
            // Any two numbers are asked whether they move together, so that of those only what the code compares one of the two with is
            // looked at.
            if kept && !(about && tested) {
                continue;
            }
            // Of a buffer every sample so far may be one that has nothing left in it. What it holds is then any piece, as after a read that
            // is longer than the buffer, and that its source stays where it is as long as something is left is not seen.
            let unseen = tested && between;
            let rank = if tested { 0 } else { 1 + if v.constant.is_some() { 2 } else if limit { 0 } else { 1 } + if apart { 6 } else { 0 } };
            if !broken.iter().all(|&k| u.values[k] == v.values[k]) {
                // The relation holds from where the two meet: a wrapper's position is its source's once what it has read ahead is used up.
                let orders = [
                    (Form::Below(v.of.clone()), i64::lt as fn(&i64, &i64) -> bool),
                    (Form::Above(v.of.clone()), i64::gt),
                    (Form::AtMostOf(v.of.clone()), i64::le),
                    (Form::AtLeastOf(v.of.clone()), i64::ge),
                ];
                let is = |order: &fn(&i64, &i64) -> bool, k: usize| order(&u.values[k], &v.values[k]);
                if let Some((excuse, _)) = orders.into_iter().find(|(_, order)| broken.iter().all(|&k| is(order, k)) && (unseen || held.iter().any(|&k| !is(order, k)))) {
                    found.push((if tested { 0 } else { rank + 3 }, u.of.clone(), excuse));
                }
                continue;
            }
            if held.iter().all(|&k| u.values[k] <= v.values[k]) && held.iter().any(|&k| u.values[k] < v.values[k]) {
                found.push((rank, u.of.clone(), Form::AtLeastOf(v.of.clone())));
            } else if held.iter().all(|&k| u.values[k] >= v.values[k]) && held.iter().any(|&k| u.values[k] > v.values[k]) {
                found.push((rank, u.of.clone(), Form::AtMostOf(v.of.clone())));
            } else if v.moves && held.iter().any(|&k| u.values[k] != v.values[k]) {
                // Neither is always the greater: a position is the one cursor's or the other's.
                found.push((rank, u.of.clone(), Form::Apart(v.of.clone(), 0)));
            } else if unseen {
                found.extend([Form::AtMostOf(v.of.clone()), Form::AtLeastOf(v.of.clone())].map(|excuse| (rank, u.of.clone(), excuse)));
            }
        }
    }
    found.sort_by_key(|(rank, ..)| *rank);
    found.into_iter().take(MOST_EXCUSES).map(|(_, number, excuse)| (of.clone(), Form::Either(Box::new(form.clone()), number, Box::new(excuse)))).collect()
}

/// The least bounds that every one of `values` is within, among those of a kind and the numbers `named` in the loop's code. Of a
/// kind are a flag, a byte and a char, and below the -1 that a read gives at the end, a signed byte and a short. What a loop
/// keeps of a read, or of a table, has them. A mask and the last state of a machine are named. A difference (`computed`) is
/// of no kind.
pub(super) fn bounds(values: &[i64], named: &[i64], computed: bool) -> Vec<Form> {
    let (highest, lowest): (&[i64], &[i64]) = if computed { (&[0], &[0]) } else { (&[0, 1, 255, 65535], &[0, -1, -128, -32768]) };
    let most = named.iter().chain(highest).copied().filter(|most| values.iter().all(|value| value <= most)).min().map(Form::AtMost);
    let least = named.iter().chain(lowest).copied().filter(|least| values.iter().all(|value| value >= least)).max().map(Form::AtLeast);
    most.into_iter().chain(least).collect()
}

/// Which of the samples have `form` of the number `of`, where the samples say.
pub(super) fn has(known: &[Number], of: &Scalar, form: &Form) -> Option<Vec<bool>> {
    let find = |scalar: &Scalar| number(known, scalar);
    let x = find(of)?;
    // Two numbers of a sample as they were when it entered the loop, added up or one taken from the other as the code would.
    let both = |one: i64, two: i64, wide: bool, sum: bool| {
        let by = if sum { one.wrapping_add(two) } else { one.wrapping_sub(two) };
        if wide { by } else { i64::from(by as i32) }
    };
    let beside = |other: &Scalar, is: fn(&i64, &i64) -> bool| Some(x.values.iter().zip(&find(other)?.values).map(|(x, y)| is(x, y)).collect());
    Some(match form {
        Form::AtLeast(least) => x.values.iter().map(|value| value >= least).collect(),
        Form::AtMost(most) => x.values.iter().map(|value| value <= most).collect(),
        Form::Low(bits, low) => x.values.iter().map(|value| value & ((1 << bits) - 1) == *low).collect(),
        Form::NonNegative => x.values.iter().map(|value| *value >= 0).collect(),
        Form::Fits(cells) => x.values.iter().map(|value| *value <= *cells as i64).collect(),
        Form::Unchanged(_) => (0..x.values.len()).map(|k| x.first.get(k) == Some(&x.values[k])).collect(),
        Form::Since(up, _) => (0..x.values.len()).map(|k| x.first.get(k).is_some_and(|was| if *up { x.values[k] >= *was } else { x.values[k] <= *was })).collect(),
        Form::Apart(other, by) => {
            let y = find(other)?;
            (0..x.values.len()).map(|k| x.from(&y, k) == *by).collect()
        }
        Form::Between(one, two) => {
            let (one, two) = (find(one)?, find(two)?);
            (0..x.values.len()).map(|k| one.from(&two, k) == x.values[k]).collect()
        }
        Form::Kept(other, sum, _) => {
            let y = find(other)?;
            let wide = x.width.max(y.width) > 32;
            let kept = |k: usize| both(x.values[k], y.values[k], wide, *sum) == both(x.first[k], y.first[k], wide, *sum);
            (0..x.values.len()).map(|k| k < x.first.len() && k < y.first.len() && kept(k)).collect()
        }
        Form::AtMostOf(other) => beside(other, i64::le)?,
        Form::AtLeastOf(other) => beside(other, i64::ge)?,
        Form::Below(other) => beside(other, i64::lt)?,
        Form::Above(other) => beside(other, i64::gt)?,
        Form::AtMostTimes(other, power) => x.values.iter().zip(&find(other)?.values).map(|(x, y)| *x <= y << power).collect(),
        Form::Either(first, other, second) => has(known, of, first)?.into_iter().zip(has(known, other, second)?).map(|(first, second)| first || second).collect(),
        // How long the array is, is no number the loop has, nor is what it holds.
        Form::Index(_) | Form::Whole => return None,
    })
}

/// A number that has one value wherever a flag is set, or wherever it is not, and others elsewhere: a mark is at the source's
/// first byte while the flag says so. Stated as that value or the flag's other one.
pub(super) fn under_flags(known: &[Number]) -> Vec<(Scalar, Form)> {
    let mut stated = Vec::new();
    let flags = known.iter().filter(|u| u.moves && !u.of.computed() && !u.of.of_a_piece() && u.values.contains(&0) && u.values.contains(&1) && u.values.iter().all(|value| matches!(value, 0 | 1)));
    for flag in flags {
        for x in known.iter().filter(|x| x.moves && !x.of.computed() && !x.of.of_a_piece() && x.of != flag.of) {
            for (set, unless) in [(1, Form::AtMost(0)), (0, Form::AtLeast(1))] {
                let mut there = x.values.iter().zip(&flag.values).filter(|(_, is)| **is == set).map(|(value, _)| *value);
                let Some(one) = there.next().filter(|one| there.all(|value| value == *one)) else { continue };
                if x.values.iter().any(|value| *value != one) {
                    stated.extend([Form::AtMost(one), Form::AtLeast(one)].map(|form| (x.of.clone(), Form::Either(Box::new(form), flag.of.clone(), Box::new(unless.clone())))));
                }
            }
        }
    }
    stated
}

/// What the code asks of a number beside a constant, where every sample gives one answer. A state that breaks it gives the other.
pub(super) fn answers(known: &[Number]) -> Vec<(Scalar, Form)> {
    let asked = known.iter().filter(|x| x.moves && !x.counts && !x.of.computed()).flat_map(|x| x.limits().into_iter().flatten().map(move |answer| (x.of.clone(), answer)));
    asked.filter(|(of, answer)| has(known, of, answer).is_some_and(|has| has.iter().all(|has| *has))).collect()
}

/// What the code asks of two numbers, each beside a constant, where some answer to the one and some answer to the other never meet: once
/// the last skip gave something, something is left to skip. That is stated as one or the other.
pub(super) fn limits(known: &[Number]) -> Vec<(Scalar, Form)> {
    let mut stated = Vec::new();
    let every = |x: &Number, answer: &Form| has(known, &x.of, answer).is_some_and(|has| has.iter().all(|has| *has));
    let asked: Vec<(&Number, Vec<Form>)> = known.iter().filter(|x| x.moves && !x.counts && !x.of.computed())
        .map(|x| (x, x.limits().into_iter().filter(|answers| !answers.iter().any(|answer| every(x, answer))).flatten().collect())).collect();
    for (at, (x, ones)) in asked.iter().enumerate() {
        for (y, one, two) in asked[at + 1..].iter().flat_map(|(y, twos)| ones.iter().flat_map(move |one| twos.iter().map(move |two| (*y, one, two)))) {
            let either = Form::Either(Box::new(one.clone()), y.of.clone(), Box::new(two.clone()));
            if stated.len() < MOST_LIMITS && has(known, &x.of, &either).is_some_and(|has| has.iter().all(|has| *has)) {
                stated.push((x.of.clone(), either));
            }
        }
    }
    stated
}

#[cfg(test)]
mod tests {
    use super::*;

    fn number(slot: usize, values: &[i64]) -> Number {
        Number { of: Scalar::Local(slot), moves: true, counts: false, steps: false, boolean: false, width: 32, values: values.to_vec(), first: values.to_vec(), constant: None, against: Vec::new() }
    }

    fn apart(slot: usize) -> Form {
        Form::Apart(Scalar::Local(slot), 0)
    }

    fn either(form: Form, slot: usize, excuse: Form) -> (Scalar, Form) {
        (Scalar::Local(0), Form::Either(Box::new(form), Scalar::Local(slot), Box::new(excuse)))
    }

    // guards: esc-0ef814666069452580c8f0ec23d2b16f
    #[test]
    fn weakening_one_entry_condition_requires_another_iteration() {
        let claim = Candidate { of: Scalar::Local(0), form: apart(1), shown: false };
        let proved = Candidate { shown: true, ..claim.clone() };
        let weaker = Candidate { form: Form::AtMostOf(Scalar::Local(1)), ..proved.clone() };
        let other = Candidate { of: Scalar::Local(2), ..proved.clone() };
        let before = std::slice::from_ref(&claim);
        assert!(Candidate::unchanged(before, &[proved]));
        assert!(!Candidate::unchanged(before, &[weaker]));
        assert!(!Candidate::unchanged(before, &[other]));
        assert!(!Candidate::unchanged(before, &[]));
    }

    /// A wrapper's count (0) is its source's position (1), but in the last sample, where the source has ended: a flag (2) says so,
    /// and the position is the length (3).
    #[test]
    fn a_relation_is_excused_by_what_the_samples_without_it_have() {
        let known = [number(0, &[0, 1, 2, 9]), number(1, &[0, 1, 2, 3]), number(2, &[0, 0, 0, 1]), Number { moves: false, ..number(3, &[7, 8, 7, 3]) }];
        let has = has(&known, &Scalar::Local(0), &apart(1)).unwrap();
        assert_eq!(has, [true, true, true, false]);
        let found = excuses(&known, &Scalar::Local(0), &apart(1), &has);
        assert!(found.contains(&either(apart(1), 2, Form::AtLeast(1))), "{found:?}");
        assert!(found.contains(&either(apart(1), 1, Form::AtLeastOf(Scalar::Local(3)))), "{found:?}");
        // What every sample has needs no excuse, and what none has gets none.
        assert!(excuses(&known, &Scalar::Local(0), &apart(1), &[true; 4]).is_empty());
        assert!(excuses(&known, &Scalar::Local(0), &apart(1), &[false; 4]).is_empty());
    }

    /// A source's position (1) is its reader's (0), unless the reader's buffer has something left: its cursors (2 and 3) say so, which
    /// the relation does not name. They are looked at where the code compares them.
    #[test]
    fn what_the_code_compares_excuses_a_relation_of_other_numbers() {
        let compared = |slot: usize, values: &[i64], with: usize| Number { against: vec![Against::Number(Scalar::Local(with))], ..number(slot, values) };
        let (count, at) = (number(0, &[4, 4, 9]), number(1, &[4, 4, 12]));
        let left = either(apart(1), 2, Form::Below(Scalar::Local(3)));
        let found = excuses(&[count.clone(), at.clone(), compared(2, &[2, 0, 4], 3), compared(3, &[2, 0, 7], 2)], &Scalar::Local(0), &apart(1), &[true, true, false]);
        assert_eq!(found.first(), Some(&left), "{found:?}");
        let found = excuses(&[count, at, number(2, &[2, 0, 4]), number(3, &[2, 0, 7])], &Scalar::Local(0), &apart(1), &[true, true, false]);
        assert!(!found.contains(&left), "{found:?}");
    }

    /// What is left to skip (0) is something in every sample, and is stated to be. The state that breaks it has nothing left, and its last
    /// skip (1) gave nothing: the code asks both, so that this is what it is excused by. With that sample the two are stated together.
    #[test]
    fn what_the_code_asks_of_two_numbers_is_stated_of_both() {
        let asked = |slot: usize, values: &[i64]| Number { against: vec![Against::Constant(0)], ..number(slot, values) };
        let has_left = (Scalar::Local(0), Form::AtLeast(1));
        let known = [asked(0, &[5, 3, 1, 4]), asked(1, &[0, 0, 2, 1])];
        assert!(answers(&known).contains(&has_left) && limits(&known).is_empty(), "{:?} {:?}", answers(&known), limits(&known));
        let known = [asked(0, &[5, 3, 1, 4, 0]), asked(1, &[0, 0, 2, 1, 0])];
        let together = either(Form::AtLeast(1), 1, Form::AtMost(0));
        assert!(excuses(&known, &has_left.0, &has_left.1, &[true, true, true, true, false]).contains(&together));
        assert_eq!(limits(&known), [together]);
        // Of numbers that the code does not ask about nothing is said.
        let known = [number(0, &[5, 3, 1, 4, 0]), number(1, &[0, 0, 2, 1, 0])];
        assert!(answers(&known).is_empty() && limits(&known).is_empty() && excuses(&known, &has_left.0, &has_left.1, &[true, true, true, true, false]).is_empty());
    }

    /// What is still to be read (0) and where the source is (1) come to what they were, but for what the buffer has left: where it
    /// ends (2) less where its reader is (3). Two ways round say so, once the code is seen to compare the last two.
    #[test]
    fn what_three_numbers_come_to_is_read_off_two_ways_round() {
        let moved = |slot: usize, by: &[i64]| Number { first: vec![40; by.len()], values: by.iter().map(|by| 40 + by).collect(), ..number(slot, &[]) };
        let compared = |slot: usize, by: &[i64], with: usize| Number { against: vec![Against::Number(Scalar::Local(with))], ..moved(slot, by) };
        let left = Scalar::Less(Box::new(Scalar::Local(2)), Box::new(Scalar::Local(3)));
        let comes_to = (Scalar::Local(0), Scalar::Less(Box::new(Scalar::Local(1)), Box::new(left)), true);
        let known = [moved(0, &[0, -1, -3]), moved(1, &[0, 1, 9]), compared(2, &[0, 1, 9], 3), compared(3, &[0, 1, 3], 2)];
        assert_eq!(threes(&known).first(), Some(&comes_to), "{:?}", threes(&known));
        // One way round says nothing of three numbers, and one that breaks it takes it back.
        assert!(threes(&known.clone().map(|x| Number { first: x.first[..2].to_vec(), values: x.values[..2].to_vec(), ..x })).is_empty());
        let broken = known.map(|x| Number { first: [&x.first[..], &[40]].concat(), values: [&x.values[..], &[if x.of == Scalar::Local(0) { 39 } else { 40 }]].concat(), ..x });
        assert!(!threes(&broken).contains(&comes_to), "{:?}", threes(&broken));
    }

    /// That the loop has gone round is so in every state but the first: its counter excuses nothing.
    #[test]
    fn the_loops_own_counter_excuses_nothing() {
        let known = [number(0, &[0, 1, 5]), number(1, &[0, 1, 2]), Number { counts: true, ..number(2, &[0, 0, 1]) }];
        let found = excuses(&known, &Scalar::Local(0), &apart(1), &[true, true, false]);
        assert!(found.iter().all(|(_, form)| !matches!(form, Form::Either(_, of, _) if *of == Scalar::Local(2))), "{found:?}");
    }

    #[test]
    fn a_number_has_the_least_bounds_that_hold_its_samples() {
        assert_eq!(bounds(&[0, 1], &[], false), [Form::AtMost(1), Form::AtLeast(0)]);
        assert_eq!(bounds(&[-1, 200], &[], false), [Form::AtMost(255), Form::AtLeast(-1)]);
        assert_eq!(bounds(&[-7, 300], &[], false), [Form::AtMost(65535), Form::AtLeast(-128)]);
        assert_eq!(bounds(&[1 << 20, -40_000], &[], false), []);
        // Three states that the code sets, a mask, and one of the code's numbers that is no bound of these.
        assert_eq!(bounds(&[2, 3], &[1, 2, 3, 63], false), [Form::AtMost(3), Form::AtLeast(2)]);
        assert_eq!(bounds(&[4, 39], &[1, 2, 3, 63], false), [Form::AtMost(63), Form::AtLeast(3)]);
        // A difference has only zero and the ones that the code names.
        assert_eq!(bounds(&[0, 4], &[2, 4], true), [Form::AtMost(4), Form::AtLeast(0)]);
        assert_eq!(bounds(&[-9, 200], &[2, 4], true), []);
    }

    /// What is to hold of a position is said of the mark that a reset puts in its place.
    #[test]
    fn a_relation_is_said_of_the_numbers_its_own_were_copied_from() {
        let to = BTreeMap::from([(Scalar::Local(1), Scalar::Local(4)), (Scalar::Local(2), Scalar::Local(2))]);
        let form = Form::Either(Box::new(Form::AtMostOf(Scalar::Local(1))), Scalar::Local(2), Box::new(Form::AtLeast(1)));
        assert_eq!(form.renamed(&to), Some(Form::Either(Box::new(Form::AtMostOf(Scalar::Local(4))), Scalar::Local(2), Box::new(Form::AtLeast(1)))));
        // One that names a number with no such source is not said, and neither is what the number itself was.
        assert_eq!(Form::AtMostOf(Scalar::Local(3)).renamed(&to), None);
        let was = |of| Candidate { of: Scalar::Local(of), form: Form::Either(Box::new(Form::Unchanged(vec![7])), Scalar::Local(2), Box::new(Form::AtLeast(1))), shown: false };
        assert_eq!((was(1).renamed(&to), was(2).renamed(&to)), (None, Some(was(2))));
    }
}
