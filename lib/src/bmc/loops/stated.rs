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
    /// The first less the second, two ints or two longs, where an iteration computes it ([`Engine::computed`]): how far a
    /// position is into the segment it is in, or what is left to read. A relation of it is one of three numbers.
    Less(Box<Scalar>, Box<Scalar>),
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
        matches!(self, Scalar::Less(..))
    }

    /// Whether it says which piece of a text a buffer holds.
    pub(super) fn of_a_piece(&self) -> bool {
        matches!(self, Scalar::From(_) | Scalar::Held(_))
    }

    /// The numbers of the state that it is made of: itself, or the two it is computed from.
    pub(super) fn parts(&self) -> Vec<Scalar> {
        match self {
            Scalar::Less(one, two) => [one.parts(), two.parts()].concat(),
            own => vec![own.clone()],
        }
    }

    /// The number made of the ones `to` gives for its own.
    pub(super) fn renamed(&self, to: &BTreeMap<Scalar, Scalar>) -> Option<Scalar> {
        match self {
            Scalar::Less(one, two) => Some(Scalar::Less(Box::new(one.renamed(to)?), Box::new(two.renamed(to)?))),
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
    /// Of an array's length: at most so many, the cells of an array in whose place each iteration may put another. While that
    /// holds they are followed one by one.
    Fits(usize),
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

    /// How much it takes to say it: the more, the likelier other statements say it together ([`super::Engine::implied`]).
    pub(super) fn weight(&self) -> usize {
        match self {
            Form::Either(first, _, second) => 10 + first.weight() + second.weight(),
            Form::AtMostTimes(..) => 5,
            Form::Apart(..) | Form::Between(..) | Form::Kept(..) | Form::Unchanged(_) => 1,
            Form::AtMostOf(_) | Form::AtLeastOf(_) => 3,
            Form::Below(_) | Form::Above(_) => 2,
            Form::Low(..) | Form::NonNegative => 4,
            Form::AtLeast(_) | Form::AtMost(_) | Form::Fits(_) | Form::Index(_) => 0,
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
            Form::AtLeast(_) | Form::AtMost(_) | Form::Low(..) | Form::Unchanged(_) | Form::Fits(_) | Form::NonNegative | Form::Index(_) => {}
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
            Form::AtLeast(_) | Form::AtMost(_) | Form::Low(..) | Form::NonNegative | Form::Unchanged(_) => self.clone(),
            Form::Kept(..) | Form::Fits(_) | Form::Index(_) => return None,
        })
    }

    /// The form with no constant: what a candidate of another state of the same loop has in common with it.
    pub(super) fn shape(&self) -> Form {
        match self {
            Form::AtLeast(_) => Form::AtLeast(0),
            Form::AtMost(_) => Form::AtMost(0),
            Form::Low(bits, _) => Form::Low(*bits, 0),
            Form::Unchanged(_) => Form::Unchanged(Vec::new()),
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

    /// The same said of the numbers `to` gives for its own.
    pub(super) fn renamed(&self, to: &BTreeMap<Scalar, Scalar>) -> Option<Candidate> {
        Some(Candidate { of: self.of.renamed(to)?, form: self.form.renamed(to)?, shown: false })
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
}

impl Number {
    /// How far it is from `other` in the sample `k`: of two ints as an int, which wraps as they do.
    pub(super) fn from(&self, other: &Number, k: usize) -> i64 {
        let by = self.values[k].wrapping_sub(other.values[k]);
        if self.width == 32 && other.width == 32 { i64::from(by as i32) } else { by }
    }
}

/// The number `of` among `known`, also where it is a difference of two of them that is none of the loop's own.
pub(super) fn number<'a>(known: &'a [Number], of: &Scalar) -> Option<Cow<'a, Number>> {
    let find = |scalar: &Scalar| known.iter().find(|number| number.of == *scalar);
    if let Some(number) = find(of) {
        return Some(Cow::Borrowed(number));
    }
    let Scalar::Less(one, two) = of else { return None };
    let (one, two) = (find(one)?, find(two)?);
    let wide = one.width.max(two.width) > 32;
    let less = |x: &[i64], y: &[i64]| x.iter().zip(y).map(|(x, y)| { let by = x.wrapping_sub(*y); if wide { by } else { i64::from(by as i32) } }).collect();
    Some(Cow::Owned(Number {
        of: of.clone(),
        moves: one.moves || two.moves,
        counts: false,
        steps: false,
        boolean: false,
        width: if wide { 64 } else { 32 },
        values: less(&one.values, &two.values),
        first: less(&one.first, &two.first),
        constant: None,
    }))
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
        Form::Unchanged(_) => (true, None),
        Form::AtMost(0) | Form::AtLeast(1) if flag(x) => (true, None),
        // Nothing left of one number is another one met too.
        Form::AtMost(0) if x.of.computed() => (true, None),
        Form::AtMost(_) | Form::AtLeast(_) => (false, None),
        _ => return Vec::new(),
    };
    let between = matches!(form, Form::Between(..));
    let (held, broken): (Vec<usize>, Vec<usize>) = (0..has.len()).partition(|&k| has[k]);
    if held.is_empty() || broken.is_empty() {
        return Vec::new();
    }
    // The likelier first: of two numbers that have met, one is mostly a limit the loop does not write, and a constant
    // is met by chance more often than another number is.
    let mut found: Vec<(u8, Scalar, Form)> = Vec::new();
    // The loop's own counter excuses nothing: that it has gone round is so of every state but the first.
    for (i, u) in known.iter().enumerate().filter(|(_, u)| u.moves && !u.counts && !u.of.computed() && !u.of.of_a_piece()) {
        if u.of != *of && flag(u) && (other.is_some() || !flag(x)) {
            for (set, excuse) in [(1, Form::AtLeast(1)), (0, Form::AtMost(0))] {
                if broken.iter().all(|&k| u.values[k] == set) && held.iter().any(|&k| u.values[k] != set) {
                    found.push((0, u.of.clone(), excuse));
                }
            }
        }
        for v in known[i + 1..].iter().filter(|v| met && !v.counts && !v.of.of_a_piece()) {
            let named = |scalar: &Scalar| scalar == of || Some(scalar) == other;
            // Two others may have met too, where one is a limit: an index and the length of what it goes through.
            let limit = !v.moves || matches!(v.of, Scalar::Length(_));
            let about = match other {
                Some(_) => named(&u.of) != named(&v.of),
                None => u.of != *of && v.of != *of,
            };
            let apart = other.is_some() && !about && (limit || between && u.of.beside(&v.of)) && !named(&u.of) && !named(&v.of);
            if !about && !apart || (other.is_some() || !flag(x)) && (u.boolean || v.boolean) {
                continue;
            }
            let rank = if v.constant.is_some() { 2 } else if limit { 0 } else { 1 } + if apart { 6 } else { 0 };
            if !broken.iter().all(|&k| u.values[k] == v.values[k]) {
                // The relation holds from where the two meet: a wrapper's position is its source's once what it has read ahead is used up.
                let orders = [
                    (Form::Below(v.of.clone()), i64::lt as fn(&i64, &i64) -> bool),
                    (Form::Above(v.of.clone()), i64::gt),
                    (Form::AtMostOf(v.of.clone()), i64::le),
                    (Form::AtLeastOf(v.of.clone()), i64::ge),
                ];
                let is = |order: &fn(&i64, &i64) -> bool, k: usize| order(&u.values[k], &v.values[k]);
                if let Some((excuse, _)) = orders.into_iter().find(|(_, order)| broken.iter().all(|&k| is(order, k)) && held.iter().any(|&k| !is(order, k))) {
                    found.push((rank + 3, u.of.clone(), excuse));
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
        // How long the array is, is no number the loop has.
        Form::Index(_) => return None,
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

#[cfg(test)]
mod tests {
    use super::*;

    fn number(slot: usize, values: &[i64]) -> Number {
        Number { of: Scalar::Local(slot), moves: true, counts: false, steps: false, boolean: false, width: 32, values: values.to_vec(), first: values.to_vec(), constant: None }
    }

    fn apart(slot: usize) -> Form {
        Form::Apart(Scalar::Local(slot), 0)
    }

    fn either(form: Form, slot: usize, excuse: Form) -> (Scalar, Form) {
        (Scalar::Local(0), Form::Either(Box::new(form), Scalar::Local(slot), Box::new(excuse)))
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
        // One that names a number with no such source is not said.
        assert_eq!(Form::AtMostOf(Scalar::Local(3)).renamed(&to), None);
    }
}
