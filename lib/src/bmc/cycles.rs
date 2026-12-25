//! Inputs that the code takes apart by a cycle, as dates are by the 146,097 days in which the calendar repeats. A quotient
//! such as `(400 * day + 591) / 146097` can't be taken apart ([`super::quotients`]) while the day is one free word. With the
//! day written as `146097 * cycles + position` it is `400 * cycles` and a year of the cycle. So the check starts again with
//! that input as a sum of new ones ([`super::bits::Blaster::cycled`]), which it is for exactly one choice of them. The day may
//! be an int, and it may be computed from an input in smaller units, as one is from milliseconds.

use std::collections::BTreeMap;
use std::time::Instant;

use super::bits::{Bits, Lit, Model, Shape, Source, Unit};
use super::{choose, Cond, Engine, Error, Options, Outcome, Path, Stop, Type, Val, Verdict};

/// How many inputs are written so.
const INPUTS: usize = 4;
/// One part in so many of the time is for a check that starts again so to see whether that gives an answer.
const SHARE: u32 = 3;
/// How many paths such a check explores each on its own before they are merged. A formula for each sign of an input is a sum on its
/// own path, and no longer one of a word that is either.
const APART: u64 = 8;

/// An int or long parameter and the [`Shape`] to write it in, whose units name other parameters by their slots.
#[derive(Clone, Debug)]
pub struct Input {
    pub(super) slot: u32,
    units: Vec<Unit<u32>>,
    size: i64,
    offset: i64,
}

impl Input {
    /// How many of its values a cycle has.
    pub(super) fn cycle(&self) -> i64 {
        self.units.iter().fold(self.size, |all, unit| all.saturating_mul(unit.size))
    }
}

/// How a check is to start again.
#[derive(Clone, Debug)]
pub(crate) enum Again {
    /// With an input as cycles, which a division asks for.
    With(Input),
    /// The same, to see whether that gives an answer. The solver had none soon.
    Perhaps(Input),
    /// As it was before, since there was none then either.
    Back,
}

impl std::fmt::Display for Again {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        match self {
            Again::With(input) | Again::Perhaps(input) => write!(f, "parameter {} is to be written as cycles of {}", input.slot, input.cycle()),
            Again::Back => write!(f, "the solver has no answer with the parameters written as cycles"),
        }
    }
}

/// Whether a check may start again where the solver has no answer soon.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub enum Repeats {
    #[default]
    May,
    /// It did, and starts again as it was before where there is none now.
    Did,
    No,
}

/// Whether a check that starts again comes as far as this one is now in its part of the time that is left.
fn comes_as_far(started: Instant, now: Instant, end: Instant) -> bool {
    now - started <= end.saturating_duration_since(now) / SHARE
}

/// The check by `run`, which starts again with an input that the code takes apart by a cycle written as cycles and a position. That
/// goes to the options, for a later check of the same.
pub(super) fn check(options: &mut Options, mut run: impl FnMut(&Options) -> Result<Outcome, Error>) -> Result<Outcome, Error> {
    let end = Instant::now() + options.timeout;
    // What it was before it started again to see, and until when there is to be an answer.
    let mut before = None::<(Options, Instant)>;
    let (mut last, mut costs) = (run(options)?, Vec::new());
    loop {
        let again = match last.wanted.take() {
            Some(again) => again,
            None if before.is_some() && last.verdict == Verdict::Unverifiable => Again::Back,
            None => break,
        };
        let now = Instant::now();
        let left = end.saturating_duration_since(now);
        if let Again::Perhaps(_) = again {
            before = Some((options.clone(), now + left / SHARE));
            options.repeats = Repeats::Did;
        }
        match again {
            Again::With(input) | Again::Perhaps(input) => {
                options.cycles.push(input);
                // What depends on a position is a word again where paths meet ([`super::bits::Blaster::choice`]).
                let apart = if before.is_some() { APART } else { 0 };
                (options.merge_after, options.merge_heaps_after) = (apart, apart);
                options.timeout = before.as_ref().map_or(left, |(_, until)| until.saturating_duration_since(now));
            }
            Again::Back => {
                *options = before.take().expect("it started again").0;
                (options.repeats, options.timeout) = (Repeats::No, left);
            }
        }
        costs.push(last);
        last = run(options)?;
    }
    if options.repeats == Repeats::Did {
        // That gave the answer, and a later check keeps to it.
        options.repeats = Repeats::No;
    }
    costs.iter().for_each(|cost| last.cost_as_well(cost));
    Ok(last)
}

impl Engine<'_> {
    /// Starts the check again with a parameter as cycles, where a word that comes from it has them and counts from `zero`.
    pub(super) fn again_with_cycles(&self, of: Source, size: i64, zero: i128) -> Option<Stop> {
        self.in_cycles(of, size, zero).map(|input| Stop::Again(Again::With(input)))
    }

    /// That parameter. No proof may be recorded, which would be about other inputs than the method's.
    fn in_cycles(&self, of: Source, size: i64, zero: i128) -> Option<Input> {
        let slot = |word: &Bits| {
            let whole = |t: &Type| matches!(t, Type::Int | Type::Long);
            self.params.iter().find(|(_, t, bits)| whole(t) && self.b.sext(bits, 64) == *word).map(|p| p.0)
        };
        let units = of.units.into_iter().map(|unit| {
            let words = unit.words.iter().filter_map(|(word, k)| Some((slot(word)?, *k))).collect();
            Unit { size: unit.size, constant: unit.constant, words }
        }).collect();
        let input = Input { slot: slot(&of.input)?, units, size, offset: i64::try_from(-zero - of.before).ok()? };
        let few = self.b.has_room_for(size) && input.cycle() < i64::MAX && self.cycles.len() < INPUTS;
        (few && !self.cycles.iter().any(|other| other.slot == input.slot)).then_some(input)
    }

    /// How to start again where the solver has no answer soon: with a parameter as cycles of what the program divides it by, or
    /// without, where that was no help.
    pub(super) fn without_an_answer(&mut self) -> Option<Stop> {
        if self.witness_budget.is_some() {
            return None;
        }
        match self.repeats {
            Repeats::Did => Some(Stop::Again(Again::Back)),
            Repeats::May if comes_as_far(self.started, Instant::now(), self.deadline) => {
                let found = self.b.repeated(&self.dividends).into_iter().find_map(|(of, size, zero)| self.in_cycles(of, size, zero));
                found.map(|input| Stop::Again(Again::Perhaps(input)))
            }
            Repeats::May | Repeats::No => None,
        }
    }

    /// The parameters that are written as cycles, by their slots, and the ones that their units add. What makes each of
    /// them every value once goes to the conditions.
    pub(super) fn cycled_parameters(&mut self, types: &[Type], conditions: &mut Vec<Lit>) -> BTreeMap<u32, Bits> {
        let slots = types.iter().scan(0, |next, t| Some((std::mem::replace(next, *next + u32::from(t.slots())), t)));
        let ints: BTreeMap<u32, bool> = slots.map(|(slot, t)| (slot, *t == Type::Int)).collect();
        let mut made: BTreeMap<u32, Bits> = BTreeMap::new();
        for input in self.cycles.clone() {
            let mut units = Vec::new();
            for unit in &input.units {
                // One that is written as cycles itself may count on this one.
                let plain: Vec<(u32, i64)> = unit.words.iter().filter(|(slot, _)| self.cycles.iter().all(|other| other.slot != *slot)).copied().collect();
                let words = plain.into_iter().map(|(slot, k)| {
                    let word = made.entry(slot).or_insert_with(|| self.b.fresh(if ints[&slot] { 32 } else { 64 }));
                    (self.b.sext(word, 64), k)
                }).collect();
                units.push(Unit { size: unit.size, constant: unit.constant, words });
            }
            let int = ints[&input.slot];
            let range = if int { (i32::MIN.into(), i32::MAX.into()) } else { (i64::MIN.into(), i64::MAX.into()) };
            let (word, said) = self.b.cycled(64, &Shape { units, size: input.size, offset: input.offset }, range);
            conditions.extend(said);
            made.insert(input.slot, if int { self.b.narrowed(&word) } else { word });
        }
        made
    }

    /// A model of the path that makes `c` true, by moving one of the path's to another position in a cycle, or `Some(None)`
    /// where no position does. `None` where neither is found, which says nothing. In the first or last cycle there may be no
    /// room to move, so a cycle halfway is tried as well.
    pub(super) fn at_a_position(&mut self, path: &Path, c: Lit) -> Option<Option<Model>> {
        let to = match self.b.position_where(&path.cond, c) {
            Some(to) => to,
            None if self.b.never(&path.cond, c) => None,
            None => self.b.position_beside(&path.cond, c)?,
        };
        let Some(to) = to else {
            self.hold(&path.cond, "a condition that holds at no position", &[&vec![c]], |v| v[0] == 0);
            return Some(None);
        };
        let halfway = [self.b.halfway(&path.cond), to.clone()].concat();
        for model in path.models.iter().take(2) {
            for to in [&to, &halfway] {
                let mut moved = self.b.moved(model, to);
                if path.cond.iter().chain([&c]).all(|&l| self.b.holds(&mut moved, l)) {
                    return Some(Some(moved));
                }
            }
        }
        None
    }

    /// An int as a long: the sum it is over longs, where the path keeps that one an int.
    pub(super) fn widened(&mut self, path: &Path, x: &Bits) -> Bits {
        let long = self.b.widened(&path.cond, x).unwrap_or_else(|| self.b.sext(x, 64));
        self.hold(&path.cond, "an int as a long", &[&long, x], |v| v[0] == v[1]);
        long
    }

    /// How many ints and longs of a path are constants. The path with the fewest is merged first: what is a constant on another
    /// is what the sums of this one are there, while of two constants there is no sum.
    pub(super) fn constants(&self, path: &Path) -> usize {
        let held = path.frames.iter().flat_map(|frame| frame.stack.iter().chain(frame.locals.iter().flatten()));
        held.chain(path.objects.iter().flat_map(|object| object.fields.values())).filter(|v| match v {
            Val::I(word) | Val::J(word) => self.b.constant_value(word).is_some(),
            _ => false,
        }).count()
    }

    /// The value that is `x` where `g` holds on the path and `y` where it does not ([`choose`]), as a sum if that is one
    /// ([`super::bits::Blaster::choice`]): the hour of a time that is one of the JDK's 24 full hours or none of them.
    pub(super) fn choose_on(&mut self, path: &Path, g: Lit, x: &Val, y: &Val) -> Option<Val> {
        if let ((Val::I(p), Val::I(q)) | (Val::J(p), Val::J(q)), true) = ((x, y), self.b.has_positions()) {
            let [on, off] = [g, -g].map(|g| [&path.cond[..], &[g]].concat());
            if let Some((word, _)) = self.b.choice(g, (p, &on), (q, &off)).filter(|_| p != q) {
                self.hold(&path.cond, "a choice", &[&word, &vec![g], p, q], |v| v[0] == if v[1] != 0 { v[2] } else { v[3] });
                return Some(if matches!(x, Val::I(_)) { Val::I(word) } else { Val::J(word) });
            }
        }
        choose(&mut self.b, g, x, y)
    }

    /// A comparison of two words on the path. Two ints are compared as the longs they are the halves of, where one of them
    /// has something of a cycle and the path leaves neither long room to wrap.
    pub(super) fn compare_on(&mut self, path: &Path, cond: Cond, x: &Bits, y: &Bits) -> Lit {
        if x.len() == 32 && self.b.has_positions() && (self.b.has_halves(x) || self.b.has_halves(y)) {
            if let [Some(x), Some(y)] = [x, y].map(|x| self.b.widened(&path.cond, x)) {
                return self.compare_on(path, cond, &x, &y);
            }
        }
        let less = match cond {
            Cond::Lt | Cond::Ge => self.b.less_by(&path.cond, x, y),
            Cond::Gt | Cond::Le => self.b.less_by(&path.cond, y, x),
            Cond::Eq | Cond::Ne => None,
        };
        let holds = match less {
            Some(less) => if matches!(cond, Cond::Lt | Cond::Gt) { less } else { -less },
            None => self.compare(cond, x, y),
        };
        self.hold(&path.cond, "a comparison", &[&vec![holds], x, y], |v| (v[0] != 0) == match cond {
            Cond::Eq => v[1] == v[2],
            Cond::Ne => v[1] != v[2],
            Cond::Lt => v[1] < v[2],
            Cond::Ge => v[1] >= v[2],
            Cond::Gt => v[1] > v[2],
            Cond::Le => v[1] <= v[2],
        });
        holds
    }
}

#[cfg(test)]
mod tests {
    use super::super::tests::harness;
    use super::*;
    use std::time::Duration;

    /// The runs of one check, by what each is given and says. Where the solver had no answer, the second has an input as cycles and
    /// a part of the time. With an answer that is the last. With none, by the solver or at the end of its time, a
    /// third run has the options of the first. What a division asks for stays, and so does the time where it does.
    #[test]
    fn a_check_that_starts_again_goes_back_where_it_has_no_answer() {
        let cp = harness("(I)V", |_, _, _| {});
        let made = super::super::check(&cp, "Check", "check", &Options::default()).unwrap();
        let input = |slot| Input { slot, units: Vec::new(), size: 400, offset: 0 };
        use {Again::*, Repeats::*, Verdict::*};
        let says = |verdict, wanted| Outcome { verdict, wanted, conflicts: 10, ..made.clone() };
        let open = |again| says(Unverifiable, Some(again));
        for (answers, given, cycles, after) in [
            (vec![says(Verified, None)], vec![(0, May)], 0, May),
            (vec![open(With(input(0))), says(Verified, None)], vec![(0, May), (1, May)], 1, May),
            (vec![open(Perhaps(input(0))), says(Verified, None)], vec![(0, May), (1, Did)], 1, No),
            (vec![open(Perhaps(input(0))), says(Violation, None)], vec![(0, May), (1, Did)], 1, No),
            (vec![open(Perhaps(input(0))), open(Back), says(Violation, None)], vec![(0, May), (1, Did), (0, No)], 0, No),
            (vec![open(Perhaps(input(0))), says(Unverifiable, None), says(Unverifiable, None)], vec![(0, May), (1, Did), (0, No)], 0, No),
            (vec![open(With(input(0))), open(Perhaps(input(1))), open(With(input(2))), open(Back), says(Verified, None)], vec![(0, May), (1, May), (2, Did), (3, Did), (1, No)], 1, No),
        ] {
            let mut options = Options { timeout: Duration::from_secs(300), merge_after: 7, ..Options::default() };
            let (mut left, mut runs, last) = (answers.clone().into_iter(), Vec::new(), answers.last().unwrap().verdict);
            let answer = check(&mut options, |options| {
                let (seconds, least) = (options.timeout.as_secs(), if options.repeats == Did { 90 } else { 290 });
                assert!((least..=if options.repeats == Did { 100 } else { 300 }).contains(&seconds), "{seconds} seconds with {:?}", options.repeats);
                assert_eq!(options.merge_after, if options.repeats == Did { APART } else if options.cycles.is_empty() { 7 } else { 0 });
                runs.push((options.cycles.len(), options.repeats));
                Ok(left.next().expect("no further run"))
            }).unwrap();
            assert_eq!((runs, options.cycles.len(), options.repeats), (given, cycles, after));
            assert_eq!((answer.verdict, answer.conflicts), (last, 10 * answers.len() as u64), "every run counts");
        }
    }

    /// Of a minute a third of what is left is enough to do the first fifteen seconds again, and not the first sixteen.
    #[test]
    fn a_check_starts_again_only_where_there_is_time_to_come_as_far() {
        let (started, second) = (Instant::now(), Duration::from_secs(1));
        assert_eq!([0, 15, 16, 60, 61].map(|n| comes_as_far(started, started + n * second, started + 60 * second)), [true, true, false, false, false]);
    }
}
