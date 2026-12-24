//! How large a word can be on a path, by what the path's conditions say of it and of the words it is a sum of. A condition
//! that compares a word with a constant leaves it a range, and one that compares two words leaves one to how far they are
//! apart ([`Blaster::note_comparison`]). Through the sum this leaves one to each word in it ([`Blaster::bounds`]). A sum's
//! range follows from its words' again, or from that of a sum it is a multiple of, and a quotient's from its dividend's
//! ([`Blaster::limits_under`]). None of it asks the solver.

use std::collections::HashMap;
use std::rc::Rc;

use super::{is_const, own, Bits, Blaster, Def, Lit, Sum};

/// How many words are looked at for the size of one.
const WORDS: usize = 500;

/// A least and a greatest value.
pub(in super::super) type Range = (i128, i128);
/// More than two longs can be apart.
const ANY: Range = (-(1 << 66), 1 << 66);

/// What a literal says of a word, or of how far it is above another one.
#[derive(Clone)]
pub(super) struct Said {
    word: Bits,
    above: Option<Bits>,
    within: Range,
}

/// The ranges of words, each by the bits that are its own, and of the sums that conditions speak of.
#[derive(Clone, Default)]
pub(in super::super) struct Bounds {
    words: HashMap<Bits, Range>,
    sums: Vec<(Sum, Range)>,
}

/// `k` times what a word can be.
fn times(k: i128, (low, high): Range) -> Option<Range> {
    let (one, other) = (k.checked_mul(low)?, k.checked_mul(high)?);
    Some((one.min(other), one.max(other)))
}

fn plus(a: Range, b: Range) -> Option<Range> {
    Some((a.0.checked_add(b.0)?, a.1.checked_add(b.1)?))
}

fn meet(a: Range, b: Range) -> Range {
    (a.0.max(b.0), a.1.min(b.1))
}

/// What a word of the width can be.
fn all(width: usize) -> Range {
    let end = 1i128 << (width - 1);
    (-end, end - 1)
}

fn within(a: Range, b: Range) -> bool {
    a.0 >= b.0 && a.1 <= b.1
}

impl Blaster {
    /// Whether every bit of the word is an input's or constant.
    pub(super) fn is_input(&self, x: &[Lit]) -> bool {
        x.iter().all(|&l| is_const(l) || matches!(self.defs[l.unsigned_abs() as usize], Def::Input))
    }

    /// Notes what the literal `l`, that `a` is less than `b` or `equal` to it, says either way: where one is a constant and
    /// the other an input, or one of them has something to do with an input that is written as cycles.
    pub(super) fn note_comparison(&mut self, l: Lit, a: &Bits, b: &Bits, equal: bool) {
        if is_const(l) || self.words {
            return;
        }
        let (word, above, from) = match (self.constant_value(a), self.constant_value(b)) {
            (None, Some(c)) => (a, None, i128::from(c)),
            (Some(c), None) => (b, None, i128::from(c)),
            (None, None) => (a, Some(b), 0),
            _ => return,
        };
        let input = above.is_none() && self.is_input(word);
        if !input && !self.has_cycles(word) && !above.is_some_and(|b| self.has_cycles(b)) {
            return;
        }
        let (yes, no) = match (equal, word == a) {
            (true, _) => ((from, from), ANY),
            (false, true) => ((ANY.0, from - 1), (from, ANY.1)),
            (false, false) => ((from + 1, ANY.1), (ANY.0, from)),
        };
        for (l, within) in [(l, yes), (-l, no)] {
            if within != ANY {
                self.said.entry(l).or_insert_with(|| Said { word: word.clone(), above: above.cloned(), within });
            }
        }
    }

    /// What the conditions leave each word they speak of. They are taken in their order, so that a later one can rest on
    /// what the ones before leave. The last answer is kept for conditions that begin with the same.
    pub(in super::super) fn bounds(&mut self, conditions: &[Lit]) -> Rc<Bounds> {
        let (before, mut bounds) = std::mem::take(&mut self.bounded);
        let known = if conditions.starts_with(&before) { before.len() } else { 0 };
        if known == 0 {
            bounds = Rc::default();
        }
        for &condition in &conditions[known..] {
            let mut hold = vec![condition];
            while let Some(l) = hold.pop() {
                if let Some(said) = self.said.get(&l).cloned() {
                    self.leave(Rc::make_mut(&mut bounds), &said);
                }
                if let Def::And(x, y) = self.defs[l.unsigned_abs() as usize] {
                    if l > 0 {
                        hold.extend([x, y]);
                    }
                }
            }
        }
        self.bounded = (conditions.to_vec(), bounds.clone());
        bounds
    }

    /// The range of what a literal speaks of, by the bounds alone, and its sum where its value over the integers fits the
    /// width.
    fn spoken_of(&mut self, bounds: &Bounds, said: &Said) -> (Range, Option<Sum>) {
        let limits = self.limits_under(bounds, &said.word);
        let sum = self.sums.of(&said.word);
        let Some(other) = &said.above else { return (limits, Some(sum)) };
        let (low, high) = self.limits_under(bounds, other);
        let (limits, width) = ((limits.0 - high, limits.1 - low), other.len());
        if !within(limits, all(width)) {
            return (limits, None);
        }
        let Some(apart) = sum.with(-1, &self.sums.of(other), width) else { return (limits, None) };
        (meet(limits, self.sum_under(bounds, &apart, width)), Some(apart))
    }

    /// Notes what a condition says.
    fn leave(&mut self, bounds: &mut Bounds, said: &Said) {
        let (least, most) = said.within;
        let Some(other) = &said.above else { return self.leave_word(bounds, &said.word, said.within) };
        // Neither is further from the other than that, whatever the other is.
        let (low, high) = self.limits_under(bounds, other);
        self.leave_word(bounds, &said.word, (low + least, high + most));
        let (low, high) = self.limits_under(bounds, &said.word);
        self.leave_word(bounds, other, (low - most, high - least));
        if let (limits, Some(apart)) = self.spoken_of(bounds, said) {
            self.leave_sum(bounds, &apart, other.len(), meet(limits, said.within), false);
        }
    }

    fn leave_word(&mut self, bounds: &mut Bounds, x: &Bits, range: Range) {
        let known = meet(self.limits_under(bounds, x), range);
        bounds.words.insert(x[..own(x)].to_vec(), known);
        let sum = self.sums.of(x);
        self.leave_sum(bounds, &sum, x.len(), known, self.is_cycled(x));
    }

    /// Notes that the word a sum is has a value in the range, and what that leaves each word in it. The value is the sum over
    /// the integers where that is `exact`, or cannot wrap.
    fn leave_sum(&mut self, bounds: &mut Bounds, sum: &Sum, width: usize, known: Range, exact: bool) {
        if sum.terms().len() > 1 {
            bounds.sums.push((sum.clone(), known));
        }
        self.leave_input(bounds, sum, width, known);
        let parts: Option<Vec<_>> = sum.terms().iter().map(|&(id, k)| {
            let word = self.sums.word_of(id);
            let part = times(k, self.limits_under(bounds, &word))?;
            Some((word, k, part))
        }).collect();
        let Some(parts) = parts.filter(|parts| parts.len() > 1 || sum.constant() != 0 || parts.iter().any(|p| p.1 != 1)) else { return };
        let Some(whole) = parts.iter().try_fold((sum.constant(), sum.constant()), |whole, part| plus(whole, part.2)) else { return };
        if !exact && !within(whole, all(width)) {
            return;
        }
        for (word, k, part) in parts {
            // What the others leave of the sum is `k` times the word.
            let (least, most) = (known.0 - (whole.1 - part.1), known.1 - (whole.0 - part.0));
            let (least, most) = if k > 0 { (least, most) } else { (-most, -least) };
            let by = k.abs();
            let left = (-(-least).div_euclid(by), most.div_euclid(by));
            let left = meet(self.limits_under(bounds, &word), left);
            bounds.words.insert(word[..own(&word)].to_vec(), left);
        }
    }

    /// An input in cycles that is a multiple of the sum and a constant more, such as the day of which a condition says how
    /// far it is from another, has the range that this leaves it, unless that wraps.
    fn leave_input(&mut self, bounds: &mut Bounds, sum: &Sum, width: usize, known: Range) {
        for word in self.cycled_words() {
            let of = self.sums.of(&word);
            let range = of.multiple_of(sum).filter(|_| of != *sum && word.len() == width).and_then(|(k, constant)| plus(times(k, known)?, (constant, constant)));
            if let Some(range) = range.filter(|&range| within(range, all(width))) {
                self.leave_word(bounds, &word, range);
            }
        }
    }

    /// The least and the greatest value `x` can have where the bounds hold.
    pub(in super::super) fn limits_under(&mut self, bounds: &Bounds, x: &Bits) -> Range {
        self.limits_at(bounds, x, &mut WORDS.clone())
    }

    fn limits_at(&mut self, bounds: &Bounds, x: &Bits, left: &mut usize) -> Range {
        let mut limits = self.sums.limits(x);
        if let Some(&known) = bounds.words.get(&x[..own(x)]) {
            limits = meet(limits, known);
        }
        if *left == 0 || limits.0 >= limits.1 {
            return limits;
        }
        *left -= 1;
        if let Some((dividend, d)) = self.sums.quotient(x) {
            let (low, high) = self.limits_at(bounds, &dividend, left);
            let (one, other) = (low / i128::from(d), high / i128::from(d));
            limits = meet(limits, (one.min(other), one.max(other)));
        }
        if let Some((a, b)) = self.sums.chosen(x) {
            let (a, b) = (self.limits_at(bounds, &a, left), self.limits_at(bounds, &b, left));
            limits = meet(limits, (a.0.min(b.0), a.1.max(b.1)));
        }
        let sum = self.sums.of(x);
        if matches!(sum.terms(), [(id, 1)] if self.sums.word_of(*id) == *x) {
            return limits;
        }
        meet(limits, self.sum_limits(bounds, &sum, x.len(), left))
    }

    /// What the value of a word can be, where the bounds hold, that is the sum modulo two to its width.
    pub(super) fn sum_under(&mut self, bounds: &Bounds, sum: &Sum, width: usize) -> Range {
        self.sum_limits(bounds, sum, width, &mut WORDS.clone())
    }

    fn sum_limits(&mut self, bounds: &Bounds, sum: &Sum, width: usize, left: &mut usize) -> Range {
        let constant = (sum.constant(), sum.constant());
        let mut limits = all(width);
        // What a condition says of a sum it says of a multiple and a constant more, unless that wraps.
        let multiples = bounds.sums.iter().filter_map(|(of, known)| {
            let (k, constant) = sum.multiple_of(of)?;
            plus(times(k, *known)?, (constant, constant))
        });
        for known in multiples.filter(|&known| within(known, all(width))) {
            limits = meet(limits, known);
        }
        let whole = sum.terms().iter().try_fold(constant, |whole, &(id, k)| {
            plus(whole, times(k, self.limits_at(bounds, &self.sums.word_of(id), left))?)
        });
        whole.filter(|&whole| within(whole, all(width))).map_or(limits, |whole| meet(limits, whole))
    }

    /// Whether the size of what `c` compares settles it where the conditions hold.
    pub(in super::super) fn known_by_size(&mut self, conditions: &[Lit], c: Lit) -> Option<bool> {
        if !self.said.contains_key(&c) && !self.said.contains_key(&-c) {
            return None;
        }
        let bounds = self.bounds(conditions);
        [(c, true), (-c, false)].into_iter().find_map(|(l, holds)| {
            let said = self.said.get(&l).cloned()?;
            within(self.spoken_of(&bounds, &said).0, said.within).then_some(holds)
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A calendar takes a year for every 146,097 / 400 days from the first one on. That the day is not before the first says
    /// so of all it computes from it, as long as nothing can wrap.
    #[test]
    fn a_condition_on_a_sum_bounds_what_is_computed_from_it() {
        let mut b = Blaster::new();
        let (day, mut path) = b.cycled(64, 146_097, -719_468);
        let [zero, last, first, times, more] = [0, 365_961_662_535, 719_468, 400, 591].map(|n| b.constant(n, 64));
        let since = b.add(&day, &first);
        let estimate = b.mul(&since, &times);
        let estimate = b.add(&estimate, &more);
        let before = b.neg(&since);
        let limits = |b: &mut Blaster, path: &[Lit], word: &Bits| {
            let bounds = b.bounds(path);
            b.limits_under(&bounds, word)
        };
        assert_eq!(limits(&mut b, &path, &estimate), all(64), "a day this large wraps");
        let (late, early) = (b.slt(&since, &zero), b.sle(&since, &last));
        let wrapped = [&path[..], &[late]].concat();
        assert_eq!(limits(&mut b, &wrapped, &day), all(64), "it is before the first day, or so late that this wraps");
        path.extend([-late, early]);
        assert_eq!(limits(&mut b, &path, &since), (0, 365_961_662_535));
        assert_eq!(limits(&mut b, &path, &estimate), (591, 400 * 365_961_662_535 + 591));
        assert_eq!(limits(&mut b, &path, &before), (-365_961_662_535, 0));
        assert_eq!(limits(&mut b, &path, &day), (-719_468, 365_961_662_535 - 719_468));
        // How far it is before another says so too: a hundred days leave the first cycle, and its first hundred days.
        let hundred = b.constant(100, 64);
        let left = b.sub(&hundred, &since);
        let near = [&path[..], &[-b.slt(&left, &zero)]].concat();
        let of = b.sum_of(&since);
        let [cycles, position] = [146_097, 1].map(|k| b.word_of(of.terms().iter().find(|t| t.1 == k).unwrap().0));
        assert_eq!([limits(&mut b, &near, &cycles), limits(&mut b, &near, &position)], [(0, 0), (0, 100)]);
        // Three more cycles than the last day has, less seven times a word: this one is negative.
        let few = b.fresh(4);
        let few = b.sext(&few, 64);
        let [seven, more] = [7, 365_961_662_535 / 146_097 + 3].map(|n| b.constant(n, 64));
        let sevenfold = b.mul(&few, &seven);
        let apart = b.sub(&cycles, &sevenfold);
        let far = [&path[..], &[b.sle(&more, &apart)]].concat();
        assert_eq!(limits(&mut b, &far, &few), (-8, -1));
        let negative = b.slt(&estimate, &zero);
        assert_eq!(b.known_by_size(&path, negative), Some(false));
        // Another day before this one is less than it, and so is the difference negative.
        let (other, conditions) = b.cycled(64, 146_097, 0);
        let least = b.constant(-1_000_000_000_000, 64);
        path.extend(conditions);
        path.push(b.sle(&least, &other));
        let apart = b.sub(&other, &day);
        path.push(b.slt(&other, &day));
        assert_eq!(limits(&mut b, &path, &apart).1, -1);
        // Any days of whole cycles are at least one cycle.
        let sum = b.sum_of(&other);
        let position = b.word_of(sum.terms().iter().find(|t| t.1 == 1).unwrap().0);
        let whole = b.sub(&other, &position);
        path.push(b.slt(&zero, &whole));
        assert_eq!(limits(&mut b, &path, &whole).0, 146_097);
    }
}
