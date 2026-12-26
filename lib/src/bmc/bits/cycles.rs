//! An input written as cycles and a position in one: `x = size * cycles + position + offset`. Date arithmetic repeats every
//! 146,097 days, so a year is `400 * cycles` and something that depends on the position alone. As sums, the cycles cancel
//! or come back as themselves. What is left is a function of the position, which has few values: it is tried at every one
//! of them ([`Blaster::at_every_position`]), as the inputs of a claim about few are ([`super::trials`]). A day some days
//! off is at a position and a word of few values more, which are tried along with it ([`Blaster::note_few`]).
//! Where the day itself is computed, of milliseconds for one, the input is a day times a thousand times 86,400, and a part
//! for each of the two units ([`Shape`]). In another zone the day begins some seconds earlier or later, so what the program
//! adds before it divides comes off the part again, a constant or another input.

use super::bounds::{all, meet, plus, times, within, Bounds, Range, Said, ANY};
use super::trials::{can_be, Trials};
use super::{gcd, is_const, own, Bits, Blaster, Def, Lit, Sum, FALSE, TRUE};
use std::collections::HashSet;

/// The most positions a cycle can have, and the most choices of a position and other words, to be tried.
const POSITIONS: i64 = 1 << 20;
const CHOICES: i64 = 1 << 22;
/// The most parts of inputs that are tried.
const PLACES: usize = 12;
/// How many of them are evaluated at a time.
const AT_ONCE: usize = 4096;
/// The most values a word can have to be tried along with a position, and how many such words are kept.
const FEW: i128 = 32;
const WORDS: usize = 48;
/// How many conjunctions among the conditions are looked into for one that speaks of a position alone.
const CONJUNCTS: usize = 1000;
/// How many quotients and choices, one of another, are looked through for an input.
const DEPTH: usize = 6;

/// How an input is written. With what the first unit adds to it, it is a multiple of that unit and a part less than it. The
/// multiple is one of the next unit in the same way, and so on. The last multiple is `size * cycles + position + offset`.
#[derive(Clone, Debug, PartialEq)]
pub(in super::super) struct Shape {
    pub units: Vec<Unit<Bits>>,
    pub size: i64,
    pub offset: i64,
}

/// What a number is divided by, and what is added to it first: a constant and multiples of some words, each an input's bits or
/// what names it.
#[derive(Clone, Debug, PartialEq)]
pub(in super::super) struct Unit<W> {
    pub size: i64,
    pub constant: i64,
    pub words: Vec<(W, i64)>,
}

/// An input that is computed from its parts: the cycles first, the position, and a part for each unit.
pub(super) struct Cycled {
    word: Bits,
    parts: Vec<Bits>,
}

/// A part that is tried: at every value from zero on that is less than the size. It is a position in a cycle or what a unit
/// leaves.
pub(super) struct Position {
    word: Bits,
    size: i64,
    in_cycle: bool,
}

/// Where a word comes from: an input, divided by the units one after the other, and the constant that is added after that.
#[derive(Clone, Debug, PartialEq)]
pub(in super::super) struct Source {
    pub input: Bits,
    pub units: Vec<Unit<Bits>>,
    pub before: i128,
}

/// What is tried of one position, along with some words of few values.
#[derive(Clone, PartialEq, Eq, Hash)]
pub(super) struct Cases {
    position: Bits,
    /// The ranges that the conditions leave it, in order.
    at: Vec<(i64, i64)>,
    few: Vec<Bits>,
    /// Every choice of a value for each of those.
    choices: Vec<Vec<i64>>,
    /// The conditions that speak of nothing but these words and the position.
    held: Vec<Lit>,
}

impl Cases {
    fn all(&self) -> Vec<i64> {
        self.at.iter().flat_map(|&(first, last)| first..=last).collect()
    }
}

/// What a literal depends on beside the cycles of an input, and between which numbers of these all the limits are that they
/// are compared with. At either end and past it nothing changes any more.
#[derive(Clone)]
struct Sides {
    of: Of,
    cycles: Bits,
    ends: (i128, i128),
}

/// What a gate depends on: a bit for each position, and for each word of few values after those.
pub(super) type Of = u64;
pub(super) const POSITION: Of = (1 << PLACES) - 1;
/// Anything else, and among that how many cycles an input is.
pub(super) const OTHER: Of = 1 << 63;
pub(super) const CYCLES: Of = 1 << 62;
const KNOWN: Of = 1 << 61;

impl Blaster {
    /// A new input of the width that is in the range, written in the shape, and what makes that every such value once: each
    /// part is less than its unit, and the whole is in the range and does not wrap.
    pub(in super::super) fn cycled(&mut self, width: usize, shape: &Shape, (least, most): Range) -> (Bits, Vec<Lit>) {
        // What the units leave of the range.
        let ends = shape.units.iter().fold((least, most), |ends, unit| {
            let added = unit.words.iter().fold((unit.constant.into(), unit.constant.into()), |added, (word, k)| {
                let limits = self.limits(word);
                plus(added, times((*k).into(), limits).expect("a small factor")).expect("few words")
            });
            let (low, high) = plus(ends, added).expect("few units");
            (low.div_euclid(unit.size.into()), high.div_euclid(unit.size.into()))
        });
        let (by, from) = (i128::from(shape.size), i128::from(shape.offset));
        let [first, last] = [ends.0, ends.1].map(|end| (end - from).div_euclid(by));
        // The bounds above count whole cycles. They would exclude inputs if the cycle count
        // or the constant of the reconstructed sum wrapped, or a partial sum became opaque.
        // Keep the same units but count from zero without the other inputs in those cases.
        let origin = shape.units.iter().rev().fold(from, |n, unit| n * i128::from(unit.size) - i128::from(unit.constant));
        let terms = 2 + shape.units.iter().map(|unit| 1 + unit.words.len()).sum::<usize>();
        if !within((first, last), all(width)) || !within((origin, origin), all(width)) || terms > super::super::sums::TERMS {
            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, words: Vec::new() }).collect();
            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));
        }
        let places = (128 - last.max(-first - 1).leading_zeros()) as usize + 1;
        let cycles = self.fresh(places);
        let cycles = self.sext(&cycles, width);
        for l in cycles.iter().filter(|&&l| !is_const(l)) {
            self.leaves.insert(l.unsigned_abs() as usize, OTHER | CYCLES);
        }
        let [first, last, from] = [first as i64, last as i64, shape.offset].map(|n| self.constant(n, width));
        let mut conditions = vec![self.sle(&first, &cycles), self.sle(&cycles, &last)];
        let (mut word, mut parts) = (cycles.clone(), vec![cycles]);
        for unit in std::iter::once(None).chain(shape.units.iter().rev().map(Some)) {
            let size = unit.map_or(shape.size, |unit| unit.size);
            let part = self.part(size, width, unit.is_none());
            let by = self.constant(size, width);
            conditions.push(self.slt(&part, &by));
            let whole = self.mul(&word, &by);
            word = self.add(&whole, &part);
            parts.push(part);
            let Some(unit) = unit else {
                word = self.add(&word, &from);
                continue;
            };
            word = self.sub(&word, &self.constant(unit.constant, width));
            for (added, k) in &unit.words {
                let added = self.mul(added, &self.constant(*k, width));
                word = self.sub(&word, &added);
            }
        }
        self.cycled.push(Cycled { word: word.clone(), parts });
        let sum = self.sums.of(&word);
        if !self.sums.fits(&sum, width) {
            conditions.push(self.sum_fits(&sum, width));
        }
        let end = 1i128 << (width - 1);
        if (least, most) != (-end, end - 1) {
            let [least, most] = [least, most].map(|n| self.constant(n as i64, width));
            conditions.extend([self.sle(&least, &word), self.sle(&word, &most)]);
        }
        conditions.retain(|&c| c != TRUE);
        (word, conditions)
    }

    /// A new part less than a unit, which is tried if that has few enough values.
    fn part(&mut self, unit: i64, width: usize, in_cycle: bool) -> Bits {
        let part = self.fresh(64 - (unit - 1).leading_zeros() as usize);
        let part = self.zext(&part, width);
        if unit <= POSITIONS && self.positions.len() < PLACES {
            for l in part.iter().filter(|&&l| !is_const(l)) {
                self.leaves.insert(l.unsigned_abs() as usize, 1 << self.positions.len());
            }
            self.positions.push(Position { word: part.clone(), size: unit, in_cycle });
        }
        part
    }

    /// Whether an input can be written as cycles of so many.
    pub(in super::super) fn has_room_for(&self, size: i64) -> bool {
        (3..=POSITIONS).contains(&size) && self.positions.len() < PLACES && !self.words && self.transcript.is_none()
    }

    /// An int as a long: its sum, over the longs that its words are the low halves of. Whatever wraps, the two are apart by a
    /// multiple of two to the 32, so they are one number where the conditions leave the long no more than an int holds.
    pub(in super::super) fn widened(&mut self, conditions: &[Lit], x: &Bits) -> Option<Bits> {
        if self.positions.is_empty() || x.len() != 32 {
            return None;
        }
        let bounds = self.bounds(conditions);
        self.widened_under(&bounds, x)
    }

    pub(super) fn widened_under(&mut self, bounds: &Bounds, x: &Bits) -> Option<Bits> {
        let of = self.sums.of(x);
        let mut sum = Sum::of_constant(of.constant());
        for &(id, k) in of.terms() {
            let word = self.sums.word_of(id);
            let long = self.halved.get(&word).cloned().unwrap_or_else(|| self.sext(&word, 64));
            sum = sum.with(k, &self.sums.of(&long), 64)?;
        }
        let (low, high) = self.sum_under(bounds, &sum, 64);
        (low >= i32::MIN.into() && high <= i32::MAX.into()).then(|| self.word_for(&sum, 64))
    }

    /// The word that already is the sum, or a new one.
    pub(super) fn word_for(&mut self, sum: &Sum, width: usize) -> Bits {
        self.sums.known(width, sum).unwrap_or_else(|| self.weigh(sum, width))
    }

    /// Whether a condition that speaks of a position alone holds at every one that others leave.
    pub(in super::super) fn at_all(&mut self, conditions: &[Lit], c: Lit) -> bool {
        matches!(self.position_where(conditions, -c), Some(None))
    }

    /// The bits of the parts that each such input is written in, which the input alone does not say.
    pub(in super::super) fn cycled_literals(&self) -> Vec<Lit> {
        self.cycled.iter().flat_map(|c| c.parts.iter().flatten()).copied().collect()
    }

    pub(in super::super) fn has_positions(&self) -> bool {
        !self.positions.is_empty()
    }

    /// Halfway between the first and the last cycle that the conditions leave each input.
    pub(in super::super) fn halfway(&mut self, conditions: &[Lit]) -> Vec<(Bits, i64)> {
        let bounds = self.bounds(conditions);
        let cycles: Vec<Bits> = self.cycled.iter().map(|c| c.parts[0].clone()).collect();
        cycles.into_iter().map(|word| {
            let (first, last) = self.limits_under(&bounds, &word);
            (word, ((first + last) / 2) as i64)
        }).collect()
    }

    /// What an input's values are made of: its parts where it is written so, or the long that it is the low half of, else
    /// itself. Nothing for a word that is no input.
    pub(super) fn parts_of(&self, word: &Bits) -> Vec<Bits> {
        let long = self.halved.get(word).unwrap_or(word);
        match self.cycled.iter().find(|c| c.word == *long) {
            Some(cycled) => cycled.parts.clone(),
            None => if self.is_input(word) { vec![word.clone()] } else { Vec::new() },
        }
    }

    /// The inputs that are written so.
    pub(super) fn cycled_words(&self) -> Vec<Bits> {
        self.cycled.iter().map(|c| c.word.clone()).collect()
    }

    /// The inputs that are divided by constants. Each comes with the least common multiple of these, as far as that is no more
    /// positions than are tried, and with what is added to it before the first of its divisions.
    pub(in super::super) fn repeated(&mut self, dividends: &[(Bits, i64)]) -> Vec<(Source, i64, i128)> {
        let mut found: Vec<(Source, i64, i128)> = Vec::new();
        for (x, d) in dividends {
            let Some((of, k, constant)) = self.dividend(x) else { continue };
            let divisor = i128::from(*d).abs();
            let size = divisor / gcd(divisor, k);
            let known = found.iter_mut().find(|(other, ..)| (&other.input, &other.units) == (&of.input, &of.units));
            let all = known.as_ref().map_or(size, |(_, all, _)| size / gcd(size, (*all).into()) * i128::from(*all));
            match known {
                _ if all > POSITIONS.into() => {}
                Some((_, known, _)) => *known = all as i64,
                None => found.push((of, all as i64, constant)),
            }
        }
        // Whole cycles more say nothing.
        found.into_iter().map(|(of, size, constant)| (of, size, constant.rem_euclid(size.into()))).collect()
    }

    /// The input that a sum has one term of, how often it counts, and the constant. An int and the long that it is widened to are one
    /// input.
    fn dividend(&mut self, x: &Bits) -> Option<(Source, i128, i128)> {
        let sum = self.sums.of(x);
        let [(id, k)] = *sum.terms() else { return None };
        let word = self.sums.word_of(id);
        let mut of = self.source(&word)?;
        for word in of.units.iter_mut().flat_map(|unit| unit.words.iter_mut().map(|(word, _)| word)).chain([&mut of.input]) {
            *word = self.sext(word, 64);
        }
        Some((of, k.abs(), sum.constant().div_euclid(k)))
    }

    /// The input that a word comes from: that it is, that it is a quotient of, or that is in one of the words it is chosen
    /// from.
    pub(in super::super) fn source(&mut self, x: &Bits) -> Option<Source> {
        self.source_at(x, DEPTH)
    }

    fn source_at(&mut self, x: &Bits, depth: usize) -> Option<Source> {
        if self.is_input(x) {
            return Some(Source { input: x.clone(), units: Vec::new(), before: 0 });
        }
        if depth == 0 {
            return None;
        }
        let quotient = self.sums.quotient(x).filter(|(_, d)| *d > 1);
        let (of, unit) = match (quotient, self.sums.chosen(x)) {
            (Some((dividend, d)), _) => (vec![dividend], Some(d)),
            (None, Some((a, b))) => (vec![a, b], None),
            _ => return None,
        };
        of.into_iter().find_map(|of| {
            let sum = self.sums.of(&of);
            // Of two inputs the wider one is divided, and the other is added to it.
            let mut words: Vec<(Bits, i128)> = sum.terms().iter().map(|&(id, k)| (self.sums.word_of(id), k)).collect();
            words.sort_by_cached_key(|(word, _)| {
                let (low, high) = self.limits(word);
                low - high
            });
            (0..words.len()).filter(|&i| words[i].1 == 1).find_map(|i| {
                let mut source = self.source_at(&words[i].0, depth - 1)?;
                source.before += sum.constant();
                if let Some(size) = unit {
                    let constant = source.before.rem_euclid(size.into()) as i64;
                    source.before = source.before.div_euclid(size.into());
                    let others = words.iter().enumerate().filter(|(j, (word, _))| *j != i && self.is_input(word));
                    let words = others.filter(|(_, (_, k))| matches!(k, -1 | 1)).map(|(_, (word, k))| (word.clone(), *k as i64)).collect();
                    source.units.push(Unit { size, constant, words });
                }
                Some(source)
            })
        })
    }

    pub(super) fn is_cycled(&self, x: &Bits) -> bool {
        self.cycled.iter().any(|c| c.word == *x)
    }

    /// Whether a word's sum has something of an input that is written as cycles.
    pub(super) fn has_cycles(&mut self, x: &Bits) -> bool {
        if self.positions.is_empty() {
            return false;
        }
        let sum = self.sums.of(x);
        sum.terms().iter().any(|&(id, _)| {
            // On some paths it may count for nothing.
            let words = std::iter::successors(Some(self.sums.word_of(id)), |word| self.or_nothing(word));
            words.take(DEPTH).any(|word| self.cycled.iter().any(|c| c.parts.contains(&word)))
        })
    }

    /// Whether an int's sum has the low half of a long that has.
    pub(in super::super) fn has_halves(&mut self, x: &Bits) -> bool {
        let sum = self.sums.of(x);
        sum.terms().iter().any(|&(id, _)| {
            let long = self.halved.get(&self.sums.word_of(id)).cloned();
            long.is_some_and(|long| self.has_cycles(&long))
        })
    }

    /// Whether something of an input's cycles is in one of two words and not in their sum. That is built from its own words
    /// then, so that it depends on no more than these.
    pub(super) fn cancels(&mut self, a: &Bits, b: &Bits, sum: &Sum) -> bool {
        if self.positions.is_empty() {
            return false;
        }
        let (a, b) = (self.sums.of(a), self.sums.of(b));
        a.terms().iter().chain(b.terms()).any(|&(id, _)| {
            !sum.terms().iter().any(|t| t.0 == id) && {
                let word = self.sums.word_of(id);
                self.depends_on(&word) & CYCLES != 0
            }
        })
    }

    /// Notes the words of a sum that have few values where the conditions hold and nothing to do with an input's cycles or its
    /// position in one, so that they are tried along with that: the day that a zone's offset adds to some second of a day.
    pub(in super::super) fn note_few(&mut self, conditions: &[Lit], x: &Bits) {
        if self.positions.is_empty() {
            return;
        }
        let bounds = self.bounds(conditions);
        let in_cycle: Of = (0..self.positions.len()).filter(|&i| self.positions[i].in_cycle).map(|i| 1 << i).sum();
        let sum = self.sums.of(x);
        for &(id, _) in sum.terms() {
            let word = self.sums.word_of(id);
            let (low, high) = self.limits_under(&bounds, &word);
            if high - low < FEW && self.depends_on(&word) & (OTHER | CYCLES | in_cycle) == OTHER {
                self.try_beside(word);
            }
        }
    }

    /// Has a word tried along with a position, unless there are too many already.
    pub(super) fn try_beside(&mut self, word: Bits) {
        if self.few.len() == WORDS {
            return;
        }
        for l in word.iter().filter(|&&l| !is_const(l)) {
            self.leaves.insert(l.unsigned_abs() as usize, 1 << (PLACES + self.few.len()));
        }
        self.few.push(word);
        // Nothing is known any more of what depends on it.
        self.of.clear();
    }

    /// What a literal depends on.
    pub(super) fn depends(&mut self, l: Lit) -> Of {
        let mut stack = vec![l.unsigned_abs() as usize];
        while let Some(&v) = stack.last() {
            if self.of.len() <= v {
                self.of.resize(self.defs.len(), 0);
            }
            if self.of[v] != 0 {
                stack.pop();
                continue;
            }
            let known = |of: &[Of], stack: &mut Vec<usize>, lits: &mut dyn Iterator<Item = Lit>| {
                let (mut all, before) = (KNOWN, stack.len());
                for x in lits.filter(|&l| !is_const(l)).map(|l| l.unsigned_abs() as usize) {
                    match of.get(x) {
                        Some(&of) if of != 0 => all |= of,
                        _ => stack.push(x),
                    }
                }
                if stack.len() == before { all } else { 0 }
            };
            let of = match (self.leaves.get(&v), self.defs[v]) {
                (Some(&leaf), _) => leaf | KNOWN,
                // What an array holds ([`super::Read`]) is something other than the positions, like an input.
                (None, Def::Input | Def::Word(_) | Def::Read(_)) => OTHER,
                (None, Def::And(x, y) | Def::Xor(x, y)) => known(&self.of, &mut stack, &mut [x, y].into_iter()),
                (None, Def::Ite(c, x, y)) => known(&self.of, &mut stack, &mut [c, x, y].into_iter()),
                (None, Def::Lazy(i)) => {
                    let l = &self.lazy[i as usize];
                    known(&self.of, &mut stack, &mut l.a.iter().chain(&l.b).copied())
                }
            };
            if of != 0 {
                self.of[v] = of;
                stack.pop();
            }
        }
        self.of[l.unsigned_abs() as usize] & !KNOWN
    }

    pub(super) fn depends_on(&mut self, x: &Bits) -> Of {
        let mut all = 0;
        for &l in x[..own(x)].iter().filter(|&&l| !is_const(l)) {
            if all & (OTHER | CYCLES) != OTHER | CYCLES {
                all |= self.depends(l);
            }
        }
        all
    }

    /// `x` where the terms of its sum that depend on one position, and words of few values, are together a multiple of
    /// each of these and a constant, wherever the conditions hold: the sum with that in their place. A sum it already was
    /// comes back as that word.
    pub(in super::super) fn at_every_position(&mut self, conditions: &[Lit], x: &Bits) -> Option<Bits> {
        if self.positions.is_empty() {
            return None;
        }
        let sum = self.sums.of(x);
        let sum = self.on_positions(conditions, sum, x.len())?;
        Some(self.word_for(&sum, x.len()))
    }

    /// The sum with that in place of its terms, where there is any such.
    pub(super) fn on_positions(&mut self, conditions: &[Lit], mut sum: Sum, width: usize) -> Option<Sum> {
        let mut changed = false;
        for i in 0..self.positions.len() {
            let position = self.positions[i].word[..width].to_vec();
            let (terms, of) = self.terms_at(&sum, i);
            if terms.iter().all(|(_, word, _)| *word == position) {
                continue;
            }
            if let Some((constant, times)) = self.line(conditions, i, of, &terms) {
                let with = times.into_iter().map(|(mut word, k)| {
                    let sign = word[word.len() - 1];
                    word.resize(width, sign);
                    (self.sums.id_of(&word), k)
                }).collect();
                sum = sum.instead(|id| terms.iter().any(|t| t.0 == id), with, constant, width);
                changed = true;
            }
        }
        changed.then_some(sum)
    }

    /// The terms of a sum that depend on position `i` and words of few values alone, and on which of these.
    fn terms_at(&mut self, sum: &Sum, i: usize) -> (Vec<(u32, Bits, i128)>, Of) {
        let (mut terms, mut of) = (Vec::new(), 0);
        for &(id, k) in sum.terms() {
            let word = self.sums.word_of(id);
            let on = self.depends_on(&word);
            if on & (OTHER | POSITION) == 1 << i {
                of |= on;
                terms.push((id, word, k));
            }
        }
        (terms, of)
    }

    /// The least and the greatest value of a word where the conditions hold. What of its sum is at a position is tried, with
    /// the words of few values, which says more than the sizes of its words: that a remainder is one, and which of two cases
    /// goes with it.
    pub(super) fn reach(&mut self, conditions: &[Lit], x: &Bits) -> Range {
        let bounds = self.bounds(conditions);
        let limits = self.limits_under(&bounds, x);
        let sum = self.sums.of(x);
        let (mut whole, mut tried) = (Some((0, 0)), Vec::new());
        for i in 0..self.positions.len() {
            let (terms, of) = if tried.is_empty() { self.all_terms_at(&sum, i) } else { self.terms_at(&sum, i) };
            if let Some(range) = self.reach_at(conditions, i, of, &terms) {
                whole = whole.and_then(|whole| plus(whole, range));
                tried.extend(terms.into_iter().map(|t| t.0));
            }
        }
        let others = sum.instead(|id| tried.contains(&id), Vec::new(), 0, x.len());
        let whole = whole.and_then(|whole| plus(whole, self.whole_under(&bounds, &others)?));
        whole.filter(|&whole| within(whole, all(x.len()))).map_or(limits, |whole| meet(limits, whole))
    }

    /// The terms of a sum at position `i`, if there are any, with those that only words of few values make, and on which of
    /// these they depend.
    fn all_terms_at(&mut self, sum: &Sum, i: usize) -> (Vec<(u32, Bits, i128)>, Of) {
        let (mut terms, mut of) = self.terms_at(sum, i);
        if !terms.is_empty() {
            for &(id, k) in sum.terms() {
                let word = self.sums.word_of(id);
                let on = self.depends_on(&word);
                if on != 0 && on & (OTHER | CYCLES | POSITION) == 0 {
                    of |= on;
                    terms.push((id, word, k));
                }
            }
        }
        (terms, of)
    }

    /// Whether `c`, which compares two words, is false wherever the conditions hold: at each position, by what their
    /// difference can be there with the rest of it anywhere in its range.
    pub(in super::super) fn never(&mut self, conditions: &[Lit], c: Lit) -> bool {
        let Some(said) = self.said.get(&c).cloned().filter(|_| !self.positions.is_empty()) else { return false };
        let (bounds, width) = (self.bounds(conditions), said.word.len());
        let (_, Some(sum)) = self.spoken_of(&bounds, &said) else { return false };
        (0..self.positions.len()).any(|i| {
            let (terms, of) = self.all_terms_at(&sum, i);
            let others = sum.instead(|id| terms.iter().any(|t| t.0 == id), Vec::new(), 0, width);
            let Some(others) = self.whole_under(&bounds, &others) else { return false };
            self.never_at(conditions, i, of, &terms, &|value| {
                let (low, high) = (value + others.0, value + others.1);
                within((low, high), all(width)) && (high < said.within.0 || low > said.within.1)
            })
        })
    }

    /// Whether what some terms at a position are together is as it is asked for, at every choice that the conditions leave.
    /// The first that is not ends it.
    fn never_at(&mut self, conditions: &[Lit], i: usize, of: Of, terms: &[(u32, Bits, i128)], clear: &dyn Fn(i128) -> bool) -> bool {
        let Some(cases) = self.cases(conditions, i, of).filter(|_| !terms.is_empty()) else { return false };
        let started = std::time::Instant::now();
        let all = cases.all();
        let words: Vec<(Bits, i128)> = terms.iter().map(|t| (t.1.clone(), t.2)).collect();
        let clear = cases.choices.iter().all(|choice| self.at_each(&cases, choice, &all, &words, |_, value| clear(value)));
        self.evaluating += started.elapsed();
        clear
    }

    /// What some terms at a position are together, at every choice that the conditions leave. `None` where there are too many,
    /// or none.
    fn reach_at(&mut self, conditions: &[Lit], i: usize, of: Of, terms: &[(u32, Bits, i128)]) -> Option<Range> {
        let cases = self.cases(conditions, i, of).filter(|_| !terms.is_empty())?;
        let key = (cases, terms.iter().map(|t| (t.0, t.2)).collect::<Vec<_>>());
        if let Some(known) = self.reached.get(&key) {
            return *known;
        }
        let started = std::time::Instant::now();
        let (cases, all) = (&key.0, key.0.all());
        let words: Vec<(Bits, i128)> = terms.iter().map(|t| (t.1.clone(), t.2)).collect();
        let mut range: Option<Range> = None;
        for choice in &cases.choices {
            self.at_each(cases, choice, &all, &words, |_, value| {
                range = Some(range.map_or((value, value), |(low, high)| (low.min(value), high.max(value))));
                true
            });
        }
        self.evaluating += started.elapsed();
        self.reached.insert(key, range);
        range
    }

    /// A position, and the values of the words of few that go with it, at which the conditions hold that speak of nothing
    /// else, `c` among them. `Some(None)` where there is none, and `None` where `c` speaks of more or there are too many.
    pub(in super::super) fn position_where(&mut self, conditions: &[Lit], c: Lit) -> Option<Option<Vec<(Bits, i64)>>> {
        if self.positions.is_empty() || is_const(c) {
            return None;
        }
        let of = self.depends(c);
        let i = (0..self.positions.len()).find(|i| of & (OTHER | POSITION) == 1 << i)?;
        let mut cases = self.cases(conditions, i, of)?;
        if !cases.held.contains(&c) {
            cases.held.push(c);
        }
        Some(self.first_position(cases))
    }

    /// The first position and values of the words of few at which what is held of them is so.
    fn first_position(&mut self, cases: Cases) -> Option<Vec<(Bits, i64)>> {
        if let Some(known) = self.found.get(&cases) {
            return known.clone();
        }
        let started = std::time::Instant::now();
        let (all, mut found) = (cases.all(), None);
        'all: for choice in &cases.choices {
            for some in all.chunks(AT_ONCE) {
                let mut trials = self.trials_at(&cases, choice, some);
                let (left, _) = trials.left(self, &cases.held);
                let at = some.chunks(64).zip(&left).find_map(|(some, lane)| some.get(lane.trailing_zeros() as usize).filter(|_| *lane != 0));
                if let Some(&at) = at {
                    found = Some([(cases.position.clone(), at)].into_iter().chain(cases.few.iter().cloned().zip(choice.iter().copied())).collect());
                    break 'all;
                }
            }
        }
        self.evaluating += started.elapsed();
        self.found.insert(cases, found.clone());
        found
    }

    /// The same where `c` also speaks of how many cycles there are, but only by the side of a limit that this is on: a year is after
    /// zero or it is not. Past the last limit on either side one number of cycles is as good as any other, so that these few are
    /// tried.
    pub(in super::super) fn position_beside(&mut self, conditions: &[Lit], c: Lit) -> Option<Option<Vec<(Bits, i64)>>> {
        if self.positions.is_empty() || is_const(c) {
            return None;
        }
        // A comparison with such a limit is by itself a small question to the solver.
        if self.compared_cycles(c).is_some() {
            return None;
        }
        let bounds = self.bounds(conditions);
        let Sides { of, cycles, ends: (mut first, mut last) } = self.sides(conditions, &bounds, c)?;
        let i = (0..self.positions.len()).find(|i| of & POSITION == 1 << i)?;
        let mut cases = self.cases(conditions, i, of)?;
        cases.held.push(c);
        for &l in conditions {
            // One with a limit far away says nothing of these.
            let Some(also) = self.sides(conditions, &bounds, l) else { continue };
            if also.of & !of == 0 && also.cycles == cycles && also.ends.0 >= first - FEW && also.ends.1 <= last + FEW {
                (first, last) = (first.min(also.ends.0), last.max(also.ends.1));
                cases.held.push(l);
            }
        }
        let (low, high) = self.limits_under(&bounds, &cycles);
        let (first, last) = (first.clamp(low, high) as i64, last.clamp(low, high) as i64);
        let tried: i64 = cases.at.iter().map(|(first, last)| last - first + 1).sum();
        if (last - first + 1).saturating_mul(cases.choices.len() as i64 * tried) > CHOICES {
            return None;
        }
        cases.few.push(cycles);
        cases.choices = cases.choices.iter().flat_map(|choice| (first..=last).map(move |n| [&choice[..], &[n]].concat())).collect();
        Some(self.first_position(cases))
    }

    /// What a literal depends on where the cycles of an input count in it by the side of a limit alone, and between which numbers
    /// of cycles all the limits are. `None` where they count in another way, or not at all.
    fn sides(&mut self, conditions: &[Lit], bounds: &Bounds, l: Lit) -> Option<Sides> {
        let (mut of, mut all, mut stack, mut seen) = (0, None::<Sides>, vec![l.unsigned_abs() as usize], HashSet::new());
        while let Some(v) = stack.pop() {
            if v < 2 || !seen.insert(v) {
                continue;
            }
            let on = match self.side(conditions, bounds, v as Lit) {
                Some(one) => {
                    let known = all.get_or_insert(one.clone());
                    if known.cycles != one.cycles {
                        return None;
                    }
                    known.ends = (known.ends.0.min(one.ends.0), known.ends.1.max(one.ends.1));
                    one.of
                }
                None => self.depends(v as Lit),
            };
            if on & (OTHER | CYCLES) == 0 {
                of |= on;
                // A condition that is tried either way beside a position may be such a comparison. Then it is as that is.
                for k in (0..self.few.len()).filter(|k| on >> (PLACES + k) & 1 == 1) {
                    let word = self.few[k].clone();
                    if word[1..].iter().all(|&l| l == FALSE) && self.side(conditions, bounds, word[0]).is_some() {
                        of &= !(1 << (PLACES + k));
                        stack.push(word[0].unsigned_abs() as usize);
                    }
                }
                continue;
            }
            match self.defs[v] {
                Def::Input | Def::Word(_) | Def::Read(_) => return None,
                Def::And(x, y) | Def::Xor(x, y) => stack.extend([x, y].map(|l| l.unsigned_abs() as usize)),
                Def::Ite(c, x, y) => stack.extend([c, x, y].map(|l| l.unsigned_abs() as usize)),
                Def::Lazy(i) => {
                    let l = &self.lazy[i as usize];
                    stack.extend(l.a.iter().chain(&l.b).map(|l| l.unsigned_abs() as usize));
                }
            }
        }
        all.map(|all| Sides { of, ..all })
    }

    /// The same for a comparison, of two words or a word and a constant, where what one is above the other is some times the cycles and
    /// more that depends on a position.
    fn side(&mut self, conditions: &[Lit], bounds: &Bounds, l: Lit) -> Option<Sides> {
        let (said, sum, cycles, k) = self.compared_cycles(l)?;
        let width = said.word.len();
        if let Some(other) = &said.above {
            // Neither may wrap for any of the cycles that are tried.
            for word in [&said.word, other] {
                let sum = self.sums.of(word);
                self.beside_cycles(conditions, bounds, &sum, width)?;
            }
        }
        let ((low, high), of) = self.beside_cycles(conditions, bounds, &sum, width)?;
        if of & (OTHER | CYCLES) != 0 {
            return None;
        }
        // The number of cycles is counted in the direction in which the sum goes up. Before the first limit the comparison is false or
        // true at every position, and so it is after the last one.
        let (size, (least, most)) = (k.abs(), said.within);
        let before = if least > ANY.0 { least - 1 - high } else { most - high }.div_euclid(size);
        let after = -(if most < ANY.1 { low - most - 1 } else { low - least }.div_euclid(size));
        Some(Sides { of, cycles, ends: if k > 0 { (before, after) } else { (-after, -before) } })
    }

    /// What a comparison says, and what one word is above the other as a sum, where that has the cycles of an input in it and no other
    /// one's. Then these, and how often they count.
    fn compared_cycles(&mut self, l: Lit) -> Option<(Said, Sum, Bits, i128)> {
        let said = [l, -l].into_iter().find_map(|l| self.said.get(&l))?.clone();
        let mut sum = self.sums.of(&said.word);
        if let Some(other) = &said.above {
            sum = sum.with(-1, &self.sums.of(other), said.word.len())?;
        }
        let of: Vec<(Bits, i128)> = sum.terms().iter().map(|&(id, k)| (self.sums.word_of(id), k)).filter(|(word, _)| self.cycled.iter().any(|input| input.parts[0] == *word)).collect();
        let [(cycles, k)] = &of[..] else { return None };
        Some((said, sum, cycles.clone(), *k))
    }

    /// The range of what is in a sum beside the cycles of inputs, and what it depends on. That is one at any of the cycles that the
    /// bounds leave, whether they go with the position or not. `None` where the sum may wrap then.
    fn beside_cycles(&mut self, conditions: &[Lit], bounds: &Bounds, sum: &Sum, width: usize) -> Option<(Range, Of)> {
        let (mut whole, mut rest, mut of) = ((0, 0), (sum.constant(), sum.constant()), 0);
        let (mut terms, mut at) = (Vec::new(), 0);
        for &(id, k) in sum.terms() {
            let word = self.sums.word_of(id);
            if self.cycled.iter().any(|input| input.parts[0] == word) {
                whole = plus(whole, times(k, self.limits_under(bounds, &word))?)?;
                continue;
            }
            let on = self.depends_on(&word);
            of |= on;
            if on & (OTHER | CYCLES) == 0 && on & POSITION != 0 {
                at |= on;
                terms.push((id, word, k));
            } else {
                rest = plus(rest, times(k, self.limits(&word))?)?;
            }
        }
        if !terms.is_empty() {
            let i = (0..self.positions.len()).find(|i| at & POSITION == 1 << i)?;
            rest = plus(rest, self.reach_at(conditions, i, at, &terms)?)?;
        }
        within(plus(whole, rest)?, all(width)).then_some((rest, of))
    }

    /// What is tried of position `i` and the words of few values among `of` where the conditions hold. `None` where that is
    /// too much.
    fn cases(&mut self, conditions: &[Lit], i: usize, of: Of) -> Option<Cases> {
        let few: Vec<Bits> = (0..self.few.len()).filter(|k| of >> (PLACES + k) & 1 == 1).map(|k| self.few[k].clone()).collect();
        let bounds = self.bounds(conditions);
        let (position, at) = (self.positions[i].word.clone(), self.positions_left(&bounds, i));
        let tried: i64 = at.iter().map(|(first, last)| last - first + 1).sum();
        let mut choices = vec![Vec::new()];
        for word in &few {
            let (low, high) = self.limits_under(&bounds, word);
            if high - low >= FEW {
                return None;
            }
            let values: Vec<i64> = (low as i64..=high as i64).filter(|&v| can_be(word, v)).collect();
            choices = choices.iter().flat_map(|choice| values.iter().map(move |&v| choice.iter().copied().chain([v]).collect())).collect();
            if choices.len() as i64 * tried > CHOICES {
                return None;
            }
        }
        let of = of | 1 << i;
        let (mut held, mut hold) = (Vec::new(), conditions.to_vec());
        hold.reverse();
        let mut left = conditions.len() + CONJUNCTS;
        while let Some(l) = hold.pop() {
            let on = self.depends(l);
            if on != 0 && on & !of == 0 {
                held.push(l);
            } else if let Def::And(x, y) = self.defs[l.unsigned_abs() as usize] {
                // Of two conditions in one, one may speak of nothing else.
                if l > 0 && left > hold.len() {
                    left -= 1;
                    hold.extend([y, x]);
                }
            }
        }
        held.dedup();
        Some(Cases { position, at, few, choices, held })
    }

    /// The positions that the input's range leaves: the end of one cycle and the beginning of the next, where that is not a
    /// whole one more. The seconds of an int are fewer than those of a cycle.
    fn positions_left(&mut self, bounds: &Bounds, i: usize) -> Vec<(i64, i64)> {
        let (position, size) = (self.positions[i].word.clone(), self.positions[i].size);
        let whole = vec![(0, size - 1)];
        let Some((word, cycles)) = self.cycled.iter().find(|c| c.parts[1] == position).map(|c| (c.word.clone(), c.parts[0].clone())) else { return whole };
        let (first, last) = self.limits_under(bounds, &cycles);
        if last - first > 1 {
            return whole;
        }
        let range = self.limits_under(bounds, &word);
        let mut left: Vec<(i64, i64)> = (first..=last).map(|cycle| {
            let mut bounds = bounds.clone();
            self.leave_word(&mut bounds, &cycles, (cycle, cycle));
            self.leave_word(&mut bounds, &word, range);
            let (first, last) = self.limits_under(&bounds, &position);
            (first.max(0) as i64, last.min((size - 1).into()) as i64)
        }).filter(|(first, last)| first <= last).collect();
        left.sort_unstable();
        match left[..] {
            [(first, end), (start, last)] if start <= end + 1 => vec![(first, end.max(last))],
            _ => left,
        }
    }

    /// The gates at some positions, with the words of few values as they are chosen.
    fn trials_at(&self, cases: &Cases, choice: &[i64], at: &[i64]) -> Trials {
        let inputs: Vec<(Bits, Vec<i64>)> = [(cases.position.clone(), at.to_vec())].into_iter()
            .chain(cases.few.iter().zip(choice).map(|(word, &value)| (word.clone(), vec![value; at.len()]))).collect();
        Trials::of(&inputs, at.len(), usize::MAX)
    }

    /// The constant, and the multiple of the position and of each word of few values, that the terms are together at every
    /// choice of them that the conditions leave.
    fn line(&mut self, conditions: &[Lit], i: usize, of: Of, terms: &[(u32, Bits, i128)]) -> Option<(i128, Vec<(Bits, i128)>)> {
        let key = (self.cases(conditions, i, of)?, terms.iter().map(|t| (t.0, t.2)).collect::<Vec<_>>());
        if let Some(known) = self.lines.get(&key) {
            return known.clone();
        }
        let started = std::time::Instant::now();
        let (cases, all) = (&key.0, key.0.all());
        // A few positions show most terms to be no such multiple.
        let some: Vec<i64> = all.iter().step_by(all.len() / 64 + 1).copied().collect();
        let words: Vec<(Bits, i128)> = terms.iter().map(|t| (t.1.clone(), t.2)).collect();
        let found = [&some, &all].into_iter().try_fold(None, |_, at| {
            let lines = cases.choices.iter().map(|choice| self.on_a_line(cases, choice, at, &words)).collect::<Option<Vec<_>>>()?;
            plane(&cases.choices, &lines).map(Some)
        }).flatten();
        let found = found.map(|(constant, times)| (constant, [&cases.position].into_iter().chain(&cases.few).cloned().zip(times).collect::<Vec<_>>()));
        self.evaluating += started.elapsed();
        self.lines.insert(key, found.clone());
        found
    }

    /// The first of the positions that the conditions leave, the terms' value there, and how much each further position
    /// adds, if it is always the same: with the other words as they are chosen. `None` where they are on no line.
    fn on_a_line(&mut self, cases: &Cases, choice: &[i64], at: &[i64], terms: &[(Bits, i128)]) -> Option<Line> {
        let mut line = Line::default();
        let on_it = self.at_each(cases, choice, at, terms, |at, value| {
            let Some((first, start)) = line.first else {
                line.first = Some((at.into(), value));
                return true;
            };
            let (over, up) = (i128::from(at) - first, value - start);
            let each = *line.each.get_or_insert(up / over);
            up == each * over
        });
        on_it.then_some(line)
    }

    /// Gives `take` each of the positions that the conditions leave with the terms' value there, until it wants no more.
    fn at_each(&mut self, cases: &Cases, choice: &[i64], at: &[i64], terms: &[(Bits, i128)], mut take: impl FnMut(i64, i128) -> bool) -> bool {
        for some in at.chunks(AT_ONCE) {
            let mut trials = self.trials_at(cases, choice, some);
            let (left, others) = trials.left(self, &cases.held);
            debug_assert!(others.is_empty(), "a condition on something else");
            for &l in terms.iter().flat_map(|(word, _)| word) {
                trials.row(self, l).expect("nothing but these words");
            }
            for (lane, some) in some.chunks(64).enumerate().filter(|(lane, _)| left[*lane] != 0) {
                let values: Vec<([u64; 64], i128)> = terms.iter().map(|(word, k)| (trials.values(word, lane), *k)).collect();
                for (k, &at) in some.iter().enumerate().filter(|(k, _)| left[lane] >> k & 1 == 1) {
                    let value = values.iter().map(|(v, times)| i128::from(v[k] as i64) * times).sum::<i128>();
                    if !take(at, value) {
                        return false;
                    }
                }
            }
        }
        true
    }
}

/// The terms' value at the first position, and how much each further one adds where there is more than one.
#[derive(Default)]
struct Line {
    first: Option<(i128, i128)>,
    each: Option<i128>,
}

/// The constant and the multiples, of the position first and then of each other word, that give each choice of the others
/// its line. Any do where the conditions left no position.
fn plane(choices: &[Vec<i64>], lines: &[Line]) -> Option<(i128, Vec<i128>)> {
    let each = lines.iter().find_map(|line| line.each).unwrap_or(0);
    if lines.iter().any(|line| line.each.is_some_and(|other| other != each)) {
        return None;
    }
    let at_zero: Vec<(&Vec<i64>, i128)> = choices.iter().zip(lines).filter_map(|(choice, line)| line.first.map(|(at, value)| (choice, value - each * at))).collect();
    let Some(&(first, start)) = at_zero.first() else {
        return Some((0, vec![0; 1 + choices.first().map_or(0, Vec::len)]));
    };
    // From two choices that differ in one word alone.
    let times: Vec<i128> = (0..first.len()).map(|k| {
        at_zero.iter().find(|(choice, _)| choice.iter().zip(first.iter()).enumerate().all(|(j, (x, y))| (x == y) != (j == k)))
            .map_or(0, |(choice, value)| (value - start) / i128::from(choice[k] - first[k]))
    }).collect();
    let constant = start - times.iter().zip(first).map(|(t, &v)| t * i128::from(v)).sum::<i128>();
    let fits = at_zero.iter().all(|(choice, value)| *value == constant + times.iter().zip(choice.iter()).map(|(t, &v)| t * i128::from(v)).sum::<i128>());
    fits.then(|| (constant, [each].into_iter().chain(times).collect()))
}

#[cfg(test)]
pub(super) mod tests {
    use super::super::trials::AtAll;
    use super::super::FALSE;
    use super::*;

    const WIDTH: usize = 10;

    fn wrap(v: i64, width: usize) -> i64 {
        v << (64 - width) >> (64 - width)
    }

    pub struct Random(pub u64);

    impl Random {
        pub fn below(&mut self, n: usize) -> usize {
            self.0 ^= self.0 << 13;
            self.0 ^= self.0 >> 7;
            self.0 ^= self.0 << 17;
            (self.0 >> 20) as usize % n
        }

        pub fn of<T: Copy>(&mut self, some: &[T]) -> T {
            some[self.below(some.len())]
        }
    }

    /// Any long as cycles of so many days.
    pub fn days(b: &mut Blaster, size: i64, offset: i64) -> (Bits, Vec<Lit>) {
        b.cycled(64, &Shape { units: Vec::new(), size, offset }, (i64::MIN.into(), i64::MAX.into()))
    }

    /// The cycles and the position of the first such input.
    pub fn parts(b: &Blaster) -> [Bits; 2] {
        [0, 1].map(|i| b.cycled[0].parts[i].clone())
    }

    /// What code computes from an input in cycles, a small one, and the first one's position and what its unit leaves.
    #[derive(Debug, Clone)]
    enum Of {
        Input(usize),
        Sum(Box<Of>, i64, Box<Of>, i64, i64),
        Quotient(Box<Of>, i64),
        Remainder(Box<Of>, i64),
        Least(Box<Of>, Box<Of>),
        /// The second where the first is negative, and the third elsewhere.
        Where(Box<Of>, Box<Of>, Box<Of>),
    }

    impl Of {
        fn any(random: &mut Random, depth: usize) -> Of {
            if depth == 0 {
                return Of::Input(random.of(&[0, 0, 1, 2, 2, 3]));
            }
            let of = |random: &mut Random| Box::new(Of::any(random, depth - 1));
            match random.below(7) {
                0..3 => Of::Sum(of(random), random.of(&[1, 1, 3, 4, -1, 12]), of(random), random.of(&[1, -1, -4, -12, 5]), random.of(&[0, 1, -7, 60])),
                3 => Of::Quotient(of(random), random.of(&[4, 12, 3, -5])),
                4 => Of::Remainder(of(random), random.of(&[4, 12, 7])),
                5 => Of::Least(of(random), of(random)),
                _ => Of::Where(of(random), of(random), of(random)),
            }
        }

        /// One of two at a position by the side of a limit that the input is on, less the same by another limit.
        fn by_a_side(random: &mut Random) -> Of {
            let input = |i: usize| Box::new(Of::Input(i));
            let [x, y] = [0; 2].map(|_| {
                let [at, other] = [0; 2].map(|_| {
                    let part = Box::new(Of::Remainder(input(2), random.of(&[4, 12, 7])));
                    Box::new(Of::Sum(input(random.of(&[2, 2, 1])), random.of(&[1, 3]), part, random.of(&[0, 1, -1]), random.of(&[0, 5])))
                });
                let limit = Box::new(Of::Sum(input(0), random.of(&[1, 1, -1]), input(random.of(&[2, 1])), random.of(&[0, 1, -1]), random.of(&[0, 1, 40, -30])));
                Box::new(Of::Where(limit, at, other))
            });
            Of::Sum(x, 1, y, random.of(&[0, -1, 1]), 0)
        }

        fn build(&self, b: &mut Blaster, inputs: &[Bits; 4]) -> Bits {
            match self {
                Of::Input(i) => inputs[*i].clone(),
                Of::Sum(x, k, y, l, c) => {
                    let parts = [(x, k), (y, l)].map(|(of, times)| {
                        let (word, times) = (of.build(b, inputs), b.constant(*times, WIDTH));
                        b.mul(&word, &times)
                    });
                    let (sum, c) = (b.add(&parts[0], &parts[1]), b.constant(*c, WIDTH));
                    b.add(&sum, &c)
                }
                Of::Quotient(x, d) | Of::Remainder(x, d) => {
                    let (word, by) = (x.build(b, inputs), b.constant(*d, WIDTH));
                    let (quotient, remainder) = b.sdivrem_lazy(&word, &by);
                    if matches!(self, Of::Quotient(..)) { quotient } else { remainder }
                }
                Of::Least(x, y) => {
                    let (x, y) = (x.build(b, inputs), y.build(b, inputs));
                    let less = b.slt(&x, &y);
                    b.ite_bits(less, &x, &y)
                }
                Of::Where(z, x, y) => {
                    let (z, x, y) = (z.build(b, inputs), x.build(b, inputs), y.build(b, inputs));
                    let negative = b.slt(&z, &b.constant(0, WIDTH));
                    b.ite_bits(negative, &x, &y)
                }
            }
        }

        fn real(&self, inputs: [i64; 4]) -> i64 {
            match self {
                Of::Input(i) => inputs[*i],
                Of::Sum(x, k, y, l, c) => wrap(x.real(inputs) * k + y.real(inputs) * l + c, WIDTH),
                Of::Quotient(x, d) => wrap(x.real(inputs) / d, WIDTH),
                Of::Remainder(x, d) => x.real(inputs) % d,
                Of::Least(x, y) => x.real(inputs).min(y.real(inputs)),
                Of::Where(z, x, y) => if z.real(inputs) < 0 { x.real(inputs) } else { y.real(inputs) },
            }
        }
    }

    /// The size of a cycle and an offset, and for a unit its size, what is added to the input before it is divided, and how
    /// often the other input is.
    type Written = (i64, i64, Option<(i64, i64, i64)>);

    /// An input of ten bits in cycles, one from -4 to 3, and the first one's position and what its unit leaves. Then the
    /// conditions on them, and all four at every choice of their bits.
    fn inputs(b: &mut Blaster, (size, offset, unit): Written, (least, most): (i64, i64)) -> ([Bits; 4], Vec<Lit>, AtAll, Vec<[i64; 4]>) {
        b.defer();
        let few = b.fresh(3);
        let y = b.sext(&few, WIDTH);
        let units = unit.iter().map(|&(size, constant, k)| Unit { size, constant, words: if k == 0 { Vec::new() } else { vec![(y.clone(), k)] } }).collect();
        let (x, conditions) = b.cycled(WIDTH, &Shape { units, size, offset }, (least.into(), most.into()));
        let mut words: Vec<Bits> = b.cycled[0].parts.iter().map(|part| part[..own(part)].to_vec()).collect();
        words.push(few);
        let every: Vec<(&Bits, Vec<i64>)> = words.iter().enumerate().map(|(i, word)| {
            let end = 1i64 << (word.len() - 1);
            // The cycles and the other input have a sign.
            (word, if i == 0 || i + 1 == words.len() { (-end..end).collect() } else { (0..end).collect() })
        }).collect();
        let (all, columns) = AtAll::of(&every);
        let real = (0..all.count).map(|k| {
            let at: Vec<i64> = columns.iter().map(|column| column[k]).collect();
            let (day, y) = (size * at[0] + at[1] + offset, at[at.len() - 1]);
            unit.map_or([day, y, at[1], at[1]], |(size, constant, k)| [size * day + at[2] - constant - k * y, y, at[1], at[2]])
        }).collect();
        let place = |i: usize| b.positions[i.min(b.positions.len() - 1)].word.clone();
        ([x, y, place(0), place(1)], conditions, all, real)
    }

    #[test]
    fn an_input_in_cycles_is_every_value_once() {
        for written in [(3, 0, None), (7, -5, None), (12, 60, None), (100, -300, None), (511, 511, None), (3, 0, Some((5, 0, 0))), (12, -7, Some((4, 3, 0))), (7, 1, Some((9, 2, 1))), (5, 0, Some((3, 0, -1)))] {
            for range in [(-512, 511), (-300, 211), (0, 100)] {
                let mut b = Blaster::new();
                let ([x, ..], conditions, mut all, real) = inputs(&mut b, written, range);
                let (held, values) = (all.hold(&b, &conditions), all.values(&b, &x));
                for y in [-4, 0, 3] {
                    let mut found: Vec<i64> = (0..all.count).filter(|&k| held[k] && real[k][1] == y).map(|k| values[k]).collect();
                    found.sort_unstable();
                    assert_eq!(found, (range.0..=range.1).collect::<Vec<_>>(), "{written:?} with {y}");
                }
                assert!((0..all.count).all(|k| !held[k] || values[k] == real[k][0]), "{written:?}: a value that wrapped");
            }
        }
    }

    /// A large origin scales with its unit, and several other long arguments can push
    /// the cycle count past a long. Neither may rule out even one input.
    // guards: esc-90c28bb1089a4eed8fe03fda99c91c80
    #[test]
    fn large_offsets_leave_the_whole_input_range() {
        for (offset, others) in [(i64::MAX, 0), (0, 6)] {
            let mut b = Blaster::new();
            let words: Vec<_> = (0..others).map(|_| (b.fresh(64), 1)).collect();
            let mut fixed: Vec<_> = words.iter().map(|(word, _)| b.is_zero(word)).collect();
            let unit = Unit { size: 2, constant: 0, words };
            let shape = Shape { units: vec![unit], size: 3, offset };
            let (x, conditions) = b.cycled(64, &shape, all(64));
            fixed.extend(conditions);
            for value in [0, i64::MIN, i64::MAX] {
                fixed.push(b.eq(&x, &b.constant(value, 64)));
                assert_eq!(b.solve_with(&fixed), Some(true), "{value} at {offset} with {others} other inputs");
                fixed.pop();
            }
        }
    }

    /// Some random computations on such an input, as words and as numbers at every choice of its bits.
    struct Case {
        seed: u64,
        b: Blaster,
        all: AtAll,
        of: Vec<Of>,
        words: Vec<Bits>,
        numbers: Vec<Vec<i64>>,
    }

    impl Case {
        /// Fails where a word is not that number in a choice that is `on`.
        fn same(&mut self, on: &[bool], word: &Bits, real: impl Fn(usize) -> i64, what: &str) {
            let values = self.all.values(&self.b, word);
            for k in (0..on.len()).filter(|&k| on[k]) {
                assert_eq!(values[k], real(k), "{what}, seed {}, at {k}: {:?}", self.seed, self.of);
            }
        }

        /// Fails where a literal is not true or false as it should be.
        fn is(&mut self, on: &[bool], l: Lit, real: impl Fn(usize) -> bool, what: &str) {
            self.same(on, &vec![l, FALSE], |k| real(k).into(), what);
        }

        /// Conditions on the words, with what they are on the numbers.
        fn conditions(&mut self, random: &mut Random) -> Vec<(Lit, Vec<bool>)> {
            let mut asked = Vec::new();
            for i in 0..self.words.len() {
                let (j, c) = (random.below(self.words.len()), random.of(&[0, 1, -20, 45, 200]));
                let (x, y, constant) = (self.words[i].clone(), self.words[j].clone(), self.b.constant(c, WIDTH));
                let of = |test: fn(&i64, &i64) -> bool, other: &dyn Fn(usize) -> i64| self.numbers[i].iter().enumerate().map(|(k, x)| test(x, &other(k))).collect::<Vec<_>>();
                let (constants, words) = (|_: usize| c, |k: usize| self.numbers[j][k]);
                asked.push((self.b.slt(&x, &constant), of(i64::lt, &constants)));
                asked.push((self.b.eq(&x, &constant), of(i64::eq, &constants)));
                asked.push((self.b.slt(&x, &y), of(i64::lt, &words)));
                asked.push((self.b.eq(&x, &y), of(i64::eq, &words)));
            }
            asked
        }
    }

    /// The day of the year is left when the year's first day is taken off, and with it comes the day again. Here the first
    /// day is computed in two ways, `365 * year + year / 4` and `1461 * year / 4`, so that no sum says it. Trying every day
    /// does. A formula that is wrong on one day of the cycle is no such sum, unless the path leaves that day out.
    #[test]
    fn a_sum_is_found_at_every_position() {
        let mut b = Blaster::new();
        let (x, mut path) = days(&mut b, 1461, 0);
        let day = b.positions[0].word.clone();
        let [three, four, days, size, last] = [3, 4, 365, 1461, 1460].map(|n| b.constant(n, 64));
        let estimate = b.mul(&day, &four);
        let estimate = b.add(&estimate, &three);
        let (year, _) = b.sdivrem_lazy(&estimate, &size);
        let (leap, _) = b.sdivrem_lazy(&year, &four);
        let first = b.mul(&year, &days);
        let first = b.add(&first, &leap);
        let left = b.sub(&day, &first);
        let quarters = b.mul(&year, &size);
        let (first, _) = b.sdivrem_lazy(&quarters, &four);
        let again = b.add(&first, &left);
        assert_ne!(again, day);
        assert_eq!(b.at_every_position(&path, &again), Some(day.clone()));
        let whole = b.sub(&x, &day);
        let whole = b.add(&whole, &again);
        assert_eq!(b.at_every_position(&path, &whole), Some(x), "and with it the input");
        let is_last = b.eq(&day, &last);
        let wrong = b.ite_bits(is_last, &four, &again);
        assert_eq!(b.at_every_position(&path, &wrong), None);
        assert_eq!(b.position_where(&path, is_last), Some(Some(vec![(day.clone(), 1460)])));
        // A few days on, which are tried beside the day.
        let (few, one) = (b.fresh(2), b.constant(1, 64));
        let shift = b.sext(&few, 64);
        path.push(b.sle(&shift, &one));
        b.note_few(&path, &shift);
        let on = b.add(&again, &shift);
        let sum = b.add(&day, &shift);
        assert_ne!(on, sum);
        let late = b.eq(&shift, &one);
        let twice = b.add(&day, &day);
        let faster = b.ite_bits(late, &twice, &day);
        assert_eq!(b.at_every_position(&path, &faster), None, "a day counts twice where the shift is one");
        let next = b.add(&again, &one);
        let later = b.ite_bits(late, &next, &again);
        assert_eq!(b.at_every_position(&path, &later), None, "of four shifts only one counts");
        let both = b.and(late, is_last);
        let wrong_there = b.ite_bits(both, &four, &on);
        assert_eq!(b.at_every_position(&path, &on), Some(sum.clone()));
        assert_eq!(b.at_every_position(&path, &wrong_there), None, "wrong for one shift on one day");
        path.push(-late);
        assert_eq!(b.at_every_position(&path, &wrong_there), Some(sum));
        path.push(-is_last);
        assert_eq!(b.at_every_position(&path, &wrong), Some(day));
        assert_eq!(b.position_where(&path, is_last), Some(None));
    }

    /// A year goes to an int and is counted on from there. As a long it is the sum it was, where the path leaves the int no
    /// room to wrap, up to the last year that an int holds.
    #[test]
    fn an_int_is_a_sum_of_longs_where_it_cannot_wrap() {
        for (last, whole) in [(i64::from(i32::MAX) - 1, true), (i32::MAX.into(), false)] {
            let mut b = Blaster::new();
            let (x, mut path) = days(&mut b, 1461, 0);
            let sum = b.sums.of(&x);
            let cycles = b.word_of(sum.terms().iter().find(|t| t.1 == 1461).unwrap().0);
            let [four, one] = [4, 1].map(|n| b.constant(n, 64));
            let years = b.mul(&cycles, &four);
            let year = b.add(&years, &b.positions[0].word.clone());
            let short = b.narrowed(&year);
            let next = b.add(&short, &b.constant(1, 32));
            assert_eq!(b.widened(&path, &short), None, "any long");
            let few = b.slt(&short, &b.constant(5, 32));
            let limits = |b: &mut Blaster, path: &[Lit]| {
                let bounds = b.bounds(path);
                b.limits_under(&bounds, &year)
            };
            let any = limits(&mut b, &path);
            assert_eq!(limits(&mut b, &[&path[..], &[few]].concat()), any, "an int that is less than five may have wrapped");
            let [low, high] = [i32::MIN.into(), last].map(|n| b.constant(n, 64));
            path.extend([b.sle(&low, &year), b.sle(&year, &high)]);
            assert_eq!(b.widened(&path, &short), Some(year.clone()));
            assert_eq!(limits(&mut b, &[&path[..], &[few]].concat()), (i32::MIN.into(), 4));
            let more = b.add(&year, &one);
            assert_eq!(b.widened(&path, &next), whole.then_some(more), "one more than {last}");
        }
    }

    /// The seconds of a cycle of days are too many for a factor of an int. So an int of seconds is no sum of the cycle's
    /// parts, and still leads back to its long, also when it is counted on. Of the days in a cycle it has the last and the
    /// first ones, and no other is tried.
    #[test]
    fn an_int_of_seconds_is_its_long_and_has_some_days_of_a_cycle() {
        let mut b = Blaster::new();
        let unit = Unit { size: 86_400, constant: 0, words: Vec::new() };
        let (x, path) = b.cycled(64, &Shape { units: vec![unit], size: 146_097, offset: -719_468 }, (i32::MIN.into(), i32::MAX.into()));
        let short = b.narrowed(&x);
        assert_eq!(b.widened(&path, &short), Some(x.clone()));
        let (next, more) = (b.add(&short, &b.constant(-1, 32)), b.add(&x, &b.constant(-1, 64)));
        assert_eq!(b.widened(&path, &next), None, "one less than the least int");
        let not_least = b.slt(&b.constant(i32::MIN.into(), 64), &x);
        assert_eq!(b.widened(&[&path[..], &[not_least]].concat(), &next), Some(more));
        // The last second is one of day 24,855, which is day 13,838 of a cycle.
        let [_, day] = parts(&b);
        for (at, left) in [(0, true), (13_838, true), (13_839, false), (110_223, false), (110_224, true), (146_096, true)] {
            let there = b.eq(&day, &b.constant(at, 64));
            assert_eq!(b.position_where(&path, there), Some(left.then(|| vec![(day.clone(), at)])), "day {at}");
        }
    }

    /// The years of the cycles and a number at a position are together no less than zero wherever that number is not. No
    /// position says it alone, and no bound.
    #[test]
    fn a_comparison_is_false_at_every_position_with_the_rest_in_its_range() {
        let mut b = Blaster::new();
        let (x, mut path) = days(&mut b, 1461, 0);
        let [cycles, day] = parts(&b);
        let [zero, one, four] = [0, 1, 4].map(|n| b.constant(n, 64));
        let (years, odd) = (b.mul(&cycles, &four), b.zext(&vec![day[0]], 64));
        let odd = b.add(&odd, &odd);
        let year = b.add(&years, &odd);
        let year = b.sub(&year, &one);
        let negative = b.slt(&year, &zero);
        assert!(!b.never(&path, negative));
        path.push(b.sle(&zero, &x));
        assert!(!b.never(&path, negative), "on an even day of the first cycle");
        path.push(day[0]);
        assert_eq!((b.position_where(&path, negative), b.known_by_size(&path, negative)), (None, None));
        assert!(b.never(&path, negative) && !b.never(&path, -negative));
        // So many of the cycles wrap, and are less than zero then.
        let many = b.mul(&cycles, &b.constant(1 << 61, 64));
        let many = b.add(&many, &odd);
        let wrapped = b.slt(&many, &zero);
        assert!(!b.never(&path, wrapped));
    }

    /// An input is written as cycles of the least common multiple of what it is divided by, and counts from what is added to it first. What is
    /// divided by a unit before that is one of another kind. An int and its long are one input, and one that is divided
    /// twice over has half as long a cycle.
    #[test]
    fn what_an_input_is_divided_by_makes_its_cycles() {
        let mut b = Blaster::new();
        let (y, z, w, int) = (b.fresh(64), b.fresh(64), b.fresh(64), b.fresh(32));
        let (days, _) = b.sdivrem_lazy(&z, &b.constant(86_400, 64));
        let (wide, twice) = (b.sext(&int, 64), b.add(&w, &w));
        assert_eq!(b.repeated(&[(twice.clone(), -3)])[0].1, 3);
        // Only unit coefficients are offsets. The minimum long cannot be negated as a long.
        let scaled = b.mul(&y, &b.constant(i64::MIN, 64));
        let total = b.add(&w, &scaled);
        let (part, _) = b.sdivrem_lazy(&total, &b.constant(3, 64));
        assert!(b.source(&part).unwrap().units[0].words.is_empty());
        // A cycle that goes into a large prime as well would be too long.
        let of = [(&z, 0, 86_400), (&days, 4, 7), (&y, -1, 4), (&z, 0, 8), (&y, -101, 100), (&y, 0, 1_000_003), (&y, 399, 400), (&int, 0, 100), (&wide, 1, 300), (&twice, 0, 500)];
        let divided = of.map(|(x, more, d)| (b.add(x, &b.constant(more, x.len())), d));
        let found: Vec<_> = b.repeated(&divided).into_iter().map(|(of, size, zero)| (of.input, of.units.len(), size, zero)).collect();
        assert_eq!(found, [(z.clone(), 0, 86_400, 0), (z, 1, 7, 4), (y, 0, 400, 399), (wide, 0, 300, 0), (w, 0, 250, 0)]);
    }

    /// What a year leaves by a hundred is less than nothing before year zero, as Java has it, and a hundred more makes that the last
    /// two digits. So it does if the hundred is also added in year zero, where nothing is left, and in no year after that. Which it is
    /// depends on the cycles, but two on either side of zero stand for all of them.
    #[test]
    fn only_the_side_of_a_limit_counts_of_the_cycles() {
        for (limit, wrong) in [(0, false), (1, false), (2, true)] {
            let mut b = Blaster::new();
            let (y, mut path) = days(&mut b, 400, -7);
            let [cycles, place] = parts(&b);
            let [zero, limit, hundred, few, many] = [0, limit, 100, -1_000_000_000, 1_000_000_000].map(|n| b.constant(n, 64));
            path.extend([b.sle(&few, &y), b.sle(&y, &many)]);
            let moved = b.add(&place, &b.constant(393, 64));
            let (_, digits) = b.sdivrem_lazy(&moved, &hundred);
            let (before, early, some) = (b.slt(&y, &zero), b.slt(&y, &limit), -b.is_zero(&digits));
            let less = b.sub(&digits, &hundred);
            let below = b.and(before, some);
            let left = b.ite_bits(below, &less, &digits);
            let (more, below) = (b.add(&left, &hundred), b.and(early, some));
            let again = b.ite_bits(below, &more, &left);
            let differ = -b.eq(&again, &digits);
            assert_eq!(b.position_where(&path, differ), None, "it depends on more than the position");
            let found = b.position_beside(&path, differ).expect("the cycles count by the side of zero alone");
            assert_eq!(found, wrong.then(|| vec![(place.clone(), 8), (cycles.clone(), 0)]), "year one, where it is wrong");
            assert_eq!(b.position_beside(&path, early), None, "a comparison itself is for the solver");
            let odd = b.xor(differ, cycles[0]);
            assert_eq!(b.position_beside(&path, odd), None, "the cycles count in another way too");
            // Any year may be one that wraps.
            path.truncate(path.len() - 2);
            let next = b.add(&y, &b.constant(1 << 40, 64));
            let late = b.slt(&next, &zero);
            let either = b.xor(differ, late);
            assert_eq!(b.position_beside(&path, either), None);
        }
    }

    /// What the few cycles beside the limits say is so for all of them: where a condition holds, and that it holds nowhere. Here
    /// for every number of twelve bits up to a thousand as cycles, whichever way it counts, with limits about zero and at both ends of
    /// its range, and two of them in one condition or on the path. It is compared with a constant, or with another sum that
    /// has it and the position in it. A comparison that is noted as one of a few values is one of these too. Nothing is
    /// said where a word may wrap.
    #[test]
    fn the_cycles_beside_the_limits_stand_for_all_the_others() {
        const WIDTH: usize = 12;
        let wrapped = |n: i64| (n + 2048).rem_euclid(4096) - 2048;
        let (mut none, mut some, mut loose, mut open) = (0, 0, 0, 0);
        for (size, offset, k, end) in [(5, -2, 1, 1000), (7, 3, -1, 1000), (7, 0, -2, 1000), (5, 1, 3, 670), (5, 1, 3, 1000)] {
            for how in 0..3 {
                let mut b = Blaster::new();
                let (y, within) = b.cycled(WIDTH, &Shape { units: Vec::new(), size, offset }, (-end, end));
                let [cycles, place] = parts(&b);
                let all: Vec<(i64, i64)> = (-end as i64..=end as i64).map(|y| (y, (y - offset).rem_euclid(size))).collect();
                let [x, less, twice] = [(&y, k), (&y, k - 1), (&place, 2)].map(|(word, k)| b.mul(word, &b.constant(k, WIDTH)));
                let beside = b.add(&less, &twice);
                let compared = |b: &mut Blaster, limit: i64, how: i64| -> (Lit, Vec<bool>) {
                    let to = b.constant(limit, WIDTH);
                    let to = if how == 2 { b.add(&beside, &to) } else { to };
                    let real = all.iter().map(|&(y, at)| match how {
                        0 => wrapped(y * k) < limit,
                        1 => wrapped(y * k) == limit,
                        _ => wrapped(y * k) < wrapped(y * (k - 1) + 2 * at + limit),
                    });
                    (if how == 1 { b.eq(&x, &to) } else { b.slt(&x, &to) }, real.collect())
                };
                for limit in (-50..=50).step_by(7).chain([-990, 985]) {
                    let (first, early) = compared(&mut b, limit, how);
                    let (second, before) = compared(&mut b, limit + 11, 2 - how);
                    if limit % 3 == 0 {
                        let word = b.zext(&vec![second], WIDTH);
                        b.try_beside(word);
                    }
                    let (third, on) = compared(&mut b, limit + 16, 0);
                    for q in [0, 2, size - 1] {
                        let here = b.eq(&place, &b.constant(q, WIDTH));
                        let (one, other, more) = (b.and(first, here), b.and(-first, here), b.and(second, here));
                        for (which, c) in [one, other, b.and(-first, more)].into_iter().enumerate() {
                            for path in [&within[..], &[&within[..], &[third]].concat(), &[&within[..], &[-third]].concat()] {
                                let taken = |i: usize| path.len() == within.len() || on[i] == path.contains(&third);
                                let holds = |i: usize| all[i].1 == q && taken(i) && early[i] == (which == 0) && (which < 2 || before[i]);
                                match b.position_beside(path, c) {
                                    None => open += 1,
                                    Some(None) => {
                                        none += 1;
                                        let found = (0..all.len()).find(|&i| holds(i)).map(|i| all[i].0);
                                        assert_eq!(found, None, "{k} times less than {limit}, {how}, at {q} in cycles of {size}, {which} with {} conditions", path.len());
                                    }
                                    Some(Some(to)) => {
                                        let [at_place, at_cycle] = [&place, &cycles].map(|word| to.iter().find(|(w, _)| w == word).unwrap().1);
                                        let y = at_cycle * size + at_place + offset;
                                        *if all.iter().position(|of| of.0 == y).is_some_and(holds) { &mut some } else { &mut loose } += 1;
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        assert!(none > 1500 && some > 2700 && loose < 50 && open < 2500, "{none} nowhere, {some} somewhere, {loose} not there, {open} open");
    }

    /// The side that one input is on is tried with a position, be that its own or another one's. The cycles of two inputs are not, and
    /// neither is a comparison that depends on more. One of these that is noted as one of a few values is tried either way.
    #[test]
    fn the_sides_of_one_input_are_tried_at_a_time() {
        let mut b = Blaster::new();
        let (mut path, mut words) = (Vec::new(), Vec::new());
        for size in [400, 12] {
            let (word, conditions) = b.cycled(64, &Shape { units: Vec::new(), size, offset: 0 }, (-1_000_000, 1_000_000));
            path.extend(conditions);
            words.push(word);
        }
        let [years, place, others, month] = [(0, 0), (0, 1), (1, 0), (1, 1)].map(|(i, j)| b.cycled[i].parts[j].clone());
        let [zero, five, limit] = [0, 5, 3].map(|n| b.constant(n, 64));
        let sums = [0; 2].map(|_| {
            let free = b.fresh(8);
            let free = b.zext(&free, 64);
            b.add(&words[0], &free)
        });
        let [early, before, soon] = [(&words[0], &zero), (&others, &zero), (&years, &limit)].map(|(x, y)| b.slt(x, y));
        let [mixed, noted] = sums.map(|sum| b.slt(&sum, &zero));
        let [here, fifth] = [&place, &month].map(|word| b.eq(word, &five));
        let one = b.and(early, here);
        assert_eq!(b.position_beside(&path, one), Some(Some(vec![(place.clone(), 5), (years.clone(), -1)])));
        let another = b.and(-soon, fifth);
        assert_eq!(b.position_beside(&path, another), Some(Some(vec![(month.clone(), 5), (years.clone(), 3)])));
        for l in [before, mixed] {
            let two = b.and(one, l);
            assert_eq!(b.position_beside(&path, two), None);
        }
        let word = b.zext(&vec![noted], 64);
        b.try_beside(word.clone());
        let two = b.and(one, noted);
        assert_eq!(b.position_beside(&path, two), Some(Some(vec![(place, 5), (word, 1), (years, -1)])));
    }

    /// A quarter of the cycle and ten times a word of few values: the least is at the first position with the least of these,
    /// and the greatest at the last with the greatest.
    #[test]
    fn a_word_reaches_from_the_least_to_the_greatest_choice() {
        let mut b = Blaster::new();
        let (_, path) = days(&mut b, 1461, 0);
        let ([_, day], few) = (parts(&b), b.fresh(2));
        let few = b.sext(&few, 64);
        b.note_few(&path, &few);
        let [three, four, ten, size] = [3, 4, 10, 1461].map(|n| b.constant(n, 64));
        let (estimate, tens) = (b.mul(&day, &four), b.mul(&few, &ten));
        let estimate = b.add(&estimate, &three);
        let (year, _) = b.sdivrem_lazy(&estimate, &size);
        let word = b.add(&year, &tens);
        assert_eq!(b.reach(&path, &word), (-20, 13));
    }

    /// The bits of two words together are none where both words are zero, which is how the JDK asks for midnight.
    #[test]
    fn the_bits_of_two_words_are_none_where_both_are_zero() {
        let mut b = Blaster::new();
        let ([x, y, ..], conditions, mut all, real) = inputs(&mut b, (12, 0, None), (-512, 511));
        let (bits, zero) = (b.or_bits(&x, &y), b.constant(0, WIDTH));
        let none = b.eq(&bits, &zero);
        let (held, none) = (all.hold(&b, &conditions), all.hold(&b, &[none]));
        assert!((0..all.count).all(|k| !held[k] || none[k] == (real[k][0] == 0 && real[k][1] == 0)));
    }

    /// Random computations on such an input have the values that Rust computes, and so do comparisons of them. What is
    /// deduced about them on a path holds at every input that takes the path.
    #[test]
    fn what_is_said_of_a_computation_holds_at_every_input() {
        // How often each deduction said something, so that none is tested by saying nothing.
        let mut said = [0; 11];
        for seed in 1..=42u64 {
            let (mut b, mut random) = (Blaster::new(), Random(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15)));
            let unit = (seed % 3 != 0).then(|| (random.of(&[4, 3]), random.of(&[0, 1, 2]), random.of(&[0, 1, -1])));
            // Some inputs have less than a cycle.
            let (size, range) = if seed % 4 == 0 { (60, (-20, 40)) } else { (random.of(&[12, 7, 30]), (-512, 511)) };
            let (inputs, guard, mut all, real) = inputs(&mut b, (size, random.of(&[0, -7, 60]), unit), range);
            // Some are sums of others, so that a condition on one says something of another.
            let mut of: Vec<Of> = (0..4).map(|_| Of::any(&mut random, 3)).collect();
            for _ in 0..4 {
                let [x, y] = [0; 2].map(|_| Box::new(of[random.below(4)].clone()));
                of.push(Of::Sum(x, random.of(&[1, 1, -1, 3, -4]), y, random.of(&[0, 0, -1, 1]), random.of(&[0, 1, 60])));
            }
            if seed > 32 {
                of = (0..6).map(|_| Of::by_a_side(&mut random)).collect();
            }
            if seed % 2 == 0 {
                b.note_few(&guard, &inputs[1]);
            }
            let words: Vec<Bits> = of.iter().map(|of| of.build(&mut b, &inputs)).collect();
            let numbers: Vec<Vec<i64>> = of.iter().map(|of| real.iter().map(|&at| of.real(at)).collect()).collect();
            let given = all.hold(&b, &guard);
            let mut case = Case { seed, b, all, of, words, numbers };
            for i in 0..case.words.len() {
                let (word, numbers) = (case.words[i].clone(), case.numbers[i].clone());
                case.same(&given, &word, |k| numbers[k], "a computation");
            }
            let asked = case.conditions(&mut random);
            for (l, real) in &asked {
                case.is(&given, *l, |k| real[k], "a comparison");
            }
            for _ in 0..12 {
                on_a_path(&mut case, &mut random, &guard, &given, &asked, &mut said);
            }
        }
        assert!(said.iter().all(|&n| n >= 15), "{said:?}");
    }

    /// A path is the guard and some conditions either way.
    fn on_a_path(case: &mut Case, random: &mut Random, guard: &[Lit], given: &[bool], asked: &[(Lit, Vec<bool>)], said: &mut [u32; 11]) {
        let (mut path, mut on) = (guard.to_vec(), given.to_vec());
        for _ in 0..random.below(4) {
            let (l, real) = &asked[random.below(asked.len())];
            let yes = random.below(2) == 0;
            path.push(if yes { *l } else { -l });
            on.iter_mut().zip(real).for_each(|(on, &real)| *on &= real == yes);
        }
        path.retain(|&l| l != TRUE);
        let taken: Vec<usize> = (0..on.len()).filter(|&k| on[k]).collect();
        let at = format!("seed {}: {:?}", case.seed, case.of);
        for i in 0..case.words.len() {
            let (word, x) = (case.words[i].clone(), case.numbers[i].clone());
            let bounds = case.b.bounds(&path);
            let (low, high) = case.b.limits_under(&bounds, &word);
            assert!(taken.iter().all(|&k| (low..=high).contains(&x[k].into())), "{low} to {high}, {at}");
            said[0] += u32::from(high - low < 1 << (WIDTH - 2));
            if let Some(word) = case.b.at_every_position(&path, &word) {
                said[1] += 1;
                case.same(&on, &word, |k| x[k], "at every position");
            }
        }
        for (c, real) in asked.iter().filter(|(c, _)| !is_const(*c)) {
            if let Some(yes) = case.b.known_by_size(&path, *c) {
                said[2] += 1;
                assert!(taken.iter().all(|&k| real[k] == yes), "known by size, {at}");
            }
            if case.b.never(&path, *c) {
                said[8] += 1;
                assert!(!taken.iter().any(|&k| real[k]), "never, {at}");
            }
            match case.b.position_where(&path, *c) {
                Some(None) => {
                    said[3] += 1;
                    assert!(!taken.iter().any(|&k| real[k]), "at no position, {at}");
                }
                // With other words than inputs it is one that may be.
                Some(Some(to)) if to.iter().all(|(word, _)| case.b.is_input(word)) => {
                    said[4] += 1;
                    let values: Vec<Vec<i64>> = to.iter().map(|(word, _)| case.all.values(&case.b, word)).collect();
                    assert!((0..on.len()).any(|k| real[k] && to.iter().zip(&values).all(|((_, to), values)| values[k] == *to)), "at that position, {at}");
                }
                _ => {}
            }
            match case.b.position_beside(&path, *c) {
                Some(None) => {
                    said[9] += 1;
                    assert!(!taken.iter().any(|&k| real[k]), "at no position and number of cycles, {at}");
                }
                Some(Some(to)) if to.iter().all(|(word, _)| case.b.is_input(word)) => {
                    said[10] += 1;
                    let values: Vec<Vec<i64>> = to.iter().map(|(word, _)| case.all.values(&case.b, word)).collect();
                    let there: Vec<usize> = (0..on.len()).filter(|&k| to.iter().zip(&values).all(|((_, to), values)| values[k] == *to)).collect();
                    assert!(there.iter().any(|&k| real[k]) && there.iter().all(|&k| real[k] || !given[k]), "at that position and number of cycles, {at}");
                }
                _ => {}
            }
        }
        for _ in 0..2 {
            on_two(case, random, &path, &on, asked, said);
        }
    }

    /// Two words compared and chosen from, on the path that the inputs in `on` take.
    fn on_two(case: &mut Case, random: &mut Random, path: &[Lit], on: &[bool], asked: &[(Lit, Vec<bool>)], said: &mut [u32; 11]) {
        let taken: Vec<usize> = (0..on.len()).filter(|&k| on[k]).collect();
        let (i, j) = (random.below(case.words.len()), random.below(case.words.len()));
        let (a, b, x, y) = (case.words[i].clone(), case.words[j].clone(), case.numbers[i].clone(), case.numbers[j].clone());
        if random.below(3) == 0 {
            case.b.note_few(path, &a);
        }
        if let Some(less) = case.b.less_by(path, &a, &b) {
            said[5] += 1;
            case.is(on, less, |k| x[k] < y[k], "less by the sign");
        }
        let (c, real) = if random.below(4) == 0 {
            let same = case.b.eq(&a, &b);
            (same, x.iter().zip(&y).map(|(x, y)| x == y).collect())
        } else {
            asked[random.below(asked.len())].clone()
        };
        let (c, real) = if random.below(2) == 0 { (c, real) } else { (-c, real.iter().map(|real| !real).collect()) };
        let [yes, no] = [c, -c].map(|c| [path, &[c]].concat());
        if let Some((word, range)) = case.b.choice(c, (&a, &yes), (&b, &no)) {
            said[6] += 1;
            let chosen = |k: usize| if real[k] { x[k] } else { y[k] };
            case.same(on, &word, chosen, "a choice");
            let bounds = case.b.bounds(path);
            let (low, high) = case.b.limits_under(&bounds, &word);
            assert!(taken.iter().all(|&k| (low..=high).contains(&chosen(k).into())), "a choice from {low} to {high}, seed {}: {:?}", case.seed, case.of);
            if let Some(range) = range {
                said[7] += 1;
                for l in case.b.ranged(path, &word, range) {
                    case.is(on, l, |_| true, "the range of a choice");
                }
            }
        }
    }
}
