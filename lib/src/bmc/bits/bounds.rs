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
    pub word: Bits,
    above: Option<Bits>,
    pub within: Range,
}

/// What a sum counts: a word, or a word less the choice of it or nothing, as one. That is the word where nothing is chosen, and
/// two bounds say less of it than one does.
enum Part {
    Word(Bits),
    Rest(Sum, Bits),
}

/// The ranges of words, each by the bits that are its own, and of the sums that conditions speak of.
#[derive(Clone, Default)]
pub(in super::super) struct Bounds {
    words: HashMap<Bits, Range>,
    sums: Vec<(Sum, Range)>,
}

pub(in super::super) fn gcd(a: i128, b: i128) -> i128 {
    if b == 0 { a } else { gcd(b, a % b) }
}

/// `k` times what a word can be.
pub(super) fn times(k: i128, (low, high): Range) -> Option<Range> {
    let (one, other) = (k.checked_mul(low)?, k.checked_mul(high)?);
    Some((one.min(other), one.max(other)))
}

pub(super) fn plus(a: Range, b: Range) -> Option<Range> {
    Some((a.0.checked_add(b.0)?, a.1.checked_add(b.1)?))
}

pub(super) fn meet(a: Range, b: Range) -> Range {
    (a.0.max(b.0), a.1.min(b.1))
}

/// What a word of the width can be.
pub(super) fn all(width: usize) -> Range {
    let end = 1i128 << (width - 1);
    (-end, end - 1)
}

pub(super) fn within(a: Range, b: Range) -> bool {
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
        let alone = above.is_none() && (self.is_input(word) || word.len() == 32 && self.has_halves(word));
        if !alone && !self.has_cycles(word) && !above.is_some_and(|b| self.has_cycles(b)) {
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
    pub(super) fn spoken_of(&mut self, bounds: &Bounds, said: &Said) -> (Range, Option<Sum>) {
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

    pub(super) fn leave_word(&mut self, bounds: &mut Bounds, x: &Bits, range: Range) {
        let known = meet(self.limits_under(bounds, x), range);
        bounds.words.insert(x[..own(x)].to_vec(), known);
        let sum = self.sums.of(x);
        self.leave_sum(bounds, &sum, x.len(), known, self.is_cycled(x));
        // An int with something of a cycle leaves as much to its long, where that is no other number.
        if x.len() == 32 && self.has_halves(x) {
            if let Some(long) = self.widened_under(bounds, x) {
                self.leave_word(bounds, &long, known);
            }
        }
    }

    /// Notes that the word a sum is has a value in the range, and what that leaves each word in it. The value is the sum over
    /// the integers where that is `exact`, or cannot wrap.
    fn leave_sum(&mut self, bounds: &mut Bounds, sum: &Sum, width: usize, known: Range, exact: bool) {
        if sum.terms().len() > 1 {
            bounds.sums.push((sum.clone(), known));
        }
        self.leave_input(bounds, sum, width, known);
        let parts: Option<Vec<_>> = self.parts(sum).into_iter().map(|(part, k)| {
            let range = times(k, self.part_limits(bounds, &part, &mut WORDS.clone()))?;
            Some((part, k, range))
        }).collect();
        let Some(parts) = parts.filter(|parts| parts.len() > 1 || sum.constant() != 0 || parts.iter().any(|p| p.1 != 1)) else { return };
        let Some(whole) = parts.iter().try_fold((sum.constant(), sum.constant()), |whole, part| plus(whole, part.2)) else { return };
        if !exact && !within(whole, all(width)) {
            return;
        }
        // What the others leave of the sum is `k` times the word. With less left of one, the others are left less.
        let (mut parts, mut whole) = (parts, whole);
        for _ in 0..parts.len() {
            let before = whole;
            for (part, k, range) in &mut parts {
                let others = (whole.0 - range.0, whole.1 - range.1);
                let (least, most) = (known.0 - others.1, known.1 - others.0);
                let (least, most) = if *k > 0 { (least, most) } else { (-most, -least) };
                let by = k.abs();
                let left = (-(-least).div_euclid(by), most.div_euclid(by));
                let left = meet(self.part_limits(bounds, part, &mut WORDS.clone()), left);
                match part {
                    Part::Word(word) => {
                        bounds.words.insert(word[..own(word)].to_vec(), left);
                    }
                    Part::Rest(rest, _) => {
                        bounds.sums.retain(|(of, _)| of != rest);
                        bounds.sums.push((rest.clone(), left));
                    }
                }
                if let Some(now) = times(*k, left).filter(|now| now.0 <= now.1) {
                    *range = now;
                    whole = (others.0 + now.0, others.1 + now.1);
                }
            }
            if whole == before {
                break;
            }
        }
    }

    /// The words of a sum and how often each counts, with a word and as much less of its choice taken as one.
    fn parts(&mut self, sum: &Sum) -> Vec<(Part, i128)> {
        let mut terms = sum.terms().to_vec();
        let mut parts = Vec::new();
        for &(id, k) in sum.terms() {
            let Some(of) = self.or_nothing(&self.sums.word_of(id)) else { continue };
            let own = self.sums.id_of(&of);
            if terms.contains(&(own, -k)) {
                terms.retain(|t| t.0 != id && t.0 != own);
                let rest = Sum::new(0, [(own, 1), (id, -1)], of.len()).expect("two terms");
                parts.push((Part::Rest(rest, of), -k));
            }
        }
        parts.extend(terms.into_iter().map(|(id, k)| (Part::Word(self.sums.word_of(id)), k)));
        parts
    }

    fn part_limits(&mut self, bounds: &Bounds, part: &Part, left: &mut usize) -> Range {
        match part {
            Part::Word(word) => self.limits_at(bounds, word, left),
            Part::Rest(rest, word) => {
                let (low, high) = self.limits_at(bounds, word, left);
                let known = bounds.sums.iter().filter(|(of, _)| of == rest).map(|known| known.1);
                known.fold((low.min(0), high.max(0)), meet)
            }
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
        let mut limits = all(width);
        // What a condition says of a sum it says of a multiple and a constant more, unless that wraps.
        let multiples = bounds.sums.iter().filter_map(|(of, known)| {
            let (k, constant) = sum.multiple_of(of)?;
            plus(times(k, *known)?, (constant, constant))
        });
        for known in multiples.filter(|&known| within(known, all(width))) {
            limits = meet(limits, known);
        }
        // As a multiple of a word it has the range of that, which may be the remainder of a division.
        let unit = sum.terms().iter().fold(0, |unit, t| gcd(unit, t.1.abs()));
        if unit > 1 && sum.terms().len() > 1 {
            let (many, few) = sum.split(unit);
            let word = self.sums.known(width, &many);
            let range = word.and_then(|word| plus(times(unit, self.sums.limits(&word))?, (few.constant(), few.constant())));
            limits = range.filter(|&range| within(range, all(width))).map_or(limits, |range| meet(limits, range));
        }
        let whole = self.whole_at(bounds, sum, left);
        whole.filter(|&whole| within(whole, all(width))).map_or(limits, |whole| meet(limits, whole))
    }

    /// What a sum can be over the integers where the bounds hold.
    pub(super) fn whole_under(&mut self, bounds: &Bounds, sum: &Sum) -> Option<Range> {
        self.whole_at(bounds, sum, &mut WORDS.clone())
    }

    fn whole_at(&mut self, bounds: &Bounds, sum: &Sum, left: &mut usize) -> Option<Range> {
        self.parts(sum).iter().try_fold((sum.constant(), sum.constant()), |whole, (part, k)| {
            plus(whole, times(*k, self.part_limits(bounds, part, left))?)
        })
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
    use super::super::cycles::tests::{days, parts};
    use super::*;

    /// A calendar takes a year for every 146,097 / 400 days from the first one on. That the day is not before the first says
    /// so of all it computes from it, as long as nothing can wrap.
    #[test]
    fn a_condition_on_a_sum_bounds_what_is_computed_from_it() {
        let mut b = Blaster::new();
        let (day, mut path) = days(&mut b, 146_097, -719_468);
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
        let (other, conditions) = days(&mut b, 146_097, 0);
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

    /// Three times what a division leaves and two more is known by what it can leave, which the number and its quotient do not
    /// say. Three times a sum that is never negative may be, as it can wrap.
    #[test]
    fn a_multiple_of_a_word_has_the_range_of_that() {
        let mut b = Blaster::new();
        let [x, y] = [62; 2].map(|places| {
            let word = b.fresh(places);
            b.zext(&word, 64)
        });
        let [two, three, seven] = [2, 3, 7].map(|n| b.constant(n, 64));
        let ((_, left), both) = (b.sdivrem_lazy(&x, &seven), b.add(&x, &y));
        for (word, range) in [(left, (2, 20)), (both, all(64))] {
            let multiple = b.mul(&word, &three);
            let word = b.add(&multiple, &two);
            let (bounds, sum) = (b.bounds(&[]), b.sum_of(&word));
            assert!(sum.terms().len() == 2, "of two other words");
            assert_eq!(b.sum_under(&bounds, &sum, 64), range);
        }
    }

    /// The cycles are taken off, or nothing is. Two words, each of any size, would leave no bounds for what is left of them. As
    /// one it has those of what a condition says of a sum with it, and it may be nothing.
    #[test]
    fn a_word_less_its_choice_has_one_range() {
        let mut b = Blaster::new();
        let (x, mut path) = days(&mut b, 1461, 0);
        let ([cycles, _], some) = (parts(&b), b.var());
        let [zero, size, three, four, five] = [0, 1461, 3, 4, 5].map(|n| b.constant(n, 64));
        let taken = b.ite_bits(some, &cycles, &zero);
        b.chosen_from(&taken, &cycles, &zero);
        let back = b.mul(&taken, &size);
        let left = b.sub(&x, &back);
        let years = b.sub(&cycles, &taken);
        let (years, other) = (b.mul(&years, &four), b.sub(&taken, &cycles));
        let limits = |b: &mut Blaster, path: &[Lit]| {
            let bounds = b.bounds(path);
            [&years, &other].map(|word| b.limits_under(&bounds, word))
        };
        // A few million cycles either way, so that no sum here wraps.
        let ends = [-1_000_000, 1_000_000].map(|n| b.constant(1461 * n, 64));
        path.extend([b.sle(&ends[0], &x), b.sle(&x, &ends[1])]);
        let most = 1_000_000;
        assert_eq!(limits(&mut b, &path), [(-4 * most, 4 * most), (-most, most)]);
        path.push(b.sle(&zero, &left));
        assert_eq!(limits(&mut b, &path), [(0, 4 * most), (-most, 0)]);
        // Five times the cycles less three times those is more than twice such a rest.
        let (more, less) = (b.mul(&cycles, &five), b.mul(&taken, &three));
        let uneven = b.sub(&more, &less);
        let bounds = b.bounds(&path);
        assert!(within((-2 * most, 5 * most), b.limits_under(&bounds, &uneven)));
        let late = [&path[..], &[b.sle(&b.constant(5 * 1461, 64), &x)]].concat();
        assert_eq!(limits(&mut b, &late)[0].0, 0, "nothing is left where they are taken, however many there are");
        let nine = b.constant(9 * 1461, 64);
        path.push(b.slt(&left, &nine));
        assert_eq!(limits(&mut b, &path), [(0, 32), (-8, 0)]);
        // It is a word of the cycles too, so that what is said of it is noted.
        let some = b.mul(&taken, &four);
        assert!(b.has_cycles(&some));
        let none = b.slt(&some, &zero);
        assert!(b.said.contains_key(&none));
    }
}
