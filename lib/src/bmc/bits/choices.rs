//! A choice between two words as a sum, where paths meet in a check that writes an input as cycles and a position
//! ([`super::cycles`]). Chosen bit by bit, a year would be neither a multiple of the cycles any more nor a function of the
//! position. As a sum it stays both ([`Blaster::choice`]): what the two words share is not chosen at all, a word of the
//! cycles counts where it is chosen, and what is left is chosen between two functions of the position, which is one again
//! ([`Blaster::try_both`]). A comparison is a sum too: of the difference, by its sign ([`Blaster::less_by`]).

use super::bounds::Range;
use super::cycles::{CYCLES, OTHER, POSITION};
use super::{is_const, is_zero_const, Bits, Blaster, Def, Lit, Sum, FALSE};

/// The most conditions that one choice has tried along with a position, and how deep in its own they are looked for.
const ATOMS: usize = 3;
const DEPTH: usize = 12;
/// How many gates of a choice's condition are looked through.
const GATES: usize = 1000;

impl Blaster {
    /// A choice by `c` between a word on the path of some conditions and another on that of others, as a sum: what both
    /// have, the rest of their words from an input's cycles each where it is chosen, and one choice of what is left, which
    /// is again at a position. Where one of the two is what the other is at every position left, that one is the choice.
    /// With it comes the range that both paths leave it, unless it is at a position, where trying says more.
    pub(in super::super) fn choice(&mut self, c: Lit, a: (&Bits, &[Lit]), b: (&Bits, &[Lit])) -> Option<(Bits, Option<Range>)> {
        if self.positions.is_empty() || is_const(c) {
            return None;
        }
        let word = match self.same_where(a.1, a.0, b.0).or_else(|| self.same_where(b.1, b.0, a.0)).or_else(|| self.same_by_size(a, b)) {
            Some(word) => word,
            None => self.choice_of(c, a, b)?,
        };
        if self.depends_on(&word) & CYCLES == 0 {
            return Some((word, None));
        }
        let mut ranges = [a, b].map(|(word, conditions)| {
            let bounds = self.bounds(conditions);
            self.limits_under(&bounds, word)
        });
        // Where one is known not to be negative, whether the other is not either is worth trying.
        if (ranges[0].0 < 0) != (ranges[1].0 < 0) {
            let (word, conditions) = if ranges[0].0 < 0 { a } else { b };
            ranges[usize::from(ranges[0].0 >= 0)] = self.reach(conditions, word);
        }
        let [a, b] = ranges;
        Some((word, Some((a.0.min(b.0), a.1.max(b.1)))))
    }

    /// The conditions that a word is in a range, as far as others do not leave it that already.
    pub(in super::super) fn ranged(&mut self, conditions: &[Lit], x: &Bits, (low, high): Range) -> Vec<Lit> {
        let bounds = self.bounds(conditions);
        let (least, most) = self.limits_under(&bounds, x);
        let mut said = Vec::new();
        if least < low {
            let low = self.constant(low as i64, x.len());
            said.push(-self.slt(x, &low));
        }
        if most > high {
            let high = self.constant(high as i64, x.len());
            said.push(-self.slt(&high, x));
        }
        said.retain(|l| !is_const(*l) && !conditions.contains(l));
        said
    }

    fn choice_of(&mut self, c: Lit, (a, on_a): (&Bits, &[Lit]), (b, on_b): (&Bits, &[Lit])) -> Option<Bits> {
        if (self.depends_on(a) | self.depends_on(b)) & (CYCLES | POSITION) == 0 {
            return None;
        }
        let width = a.len();
        let same = self.eq(a, b);
        for (conditions, other) in [(on_a, b), (on_b, a)] {
            if self.at_all(conditions, same) {
                return Some(other.clone());
            }
        }
        let (x, y) = (self.sums.of(a), self.sums.of(b));
        let ids: std::collections::BTreeSet<u32> = x.terms().iter().chain(y.terms()).map(|t| t.0).collect();
        let times = |sum: &Sum, id| sum.terms().iter().find(|t| t.0 == id).map_or(0, |t| t.1);
        let (mut both, mut mine, mut theirs, mut chosen) = (Vec::new(), Vec::new(), Vec::new(), Vec::new());
        for id in ids {
            let (k, l) = (times(&x, id), times(&y, id));
            let word = self.sums.word_of(id);
            if k == l {
                both.push((id, k));
            } else if self.depends_on(&word) & OTHER == 0 {
                mine.push((id, k));
                theirs.push((id, l));
            } else {
                // The word where the positive literal chooses it, so that one choice and its opposite are the same words.
                let zero = self.constant(0, width);
                let gated = self.ite_bits(c.abs(), &word, &zero);
                self.sums.record_choice(&gated, &word, &zero);
                let (k, l) = if c > 0 { (k, l) } else { (l, k) };
                both.push((id, l));
                chosen.push((gated, k - l));
            }
        }
        let [mine, theirs] = [(x.constant() - y.constant(), mine), (0, theirs)].map(|(constant, terms)| Sum::new(constant, terms, width));
        let (mine, theirs) = (self.word_for(&mine?, width), self.word_for(&theirs?, width));
        if mine != theirs {
            self.try_both(c);
        }
        let mut constant = y.constant();
        match (self.constant_value(&mine), self.constant_value(&theirs)) {
            (Some(k), Some(0)) => {
                // As often as the condition holds, once or not at all.
                let mut bit = self.constant(0, width);
                bit[0] = c.abs();
                constant += if c > 0 { 0 } else { i128::from(k) };
                chosen.push((bit, if c > 0 { k.into() } else { -i128::from(k) }));
            }
            _ => {
                let word = self.ite_bits(c, &mine, &theirs);
                self.sums.record_choice(&word, &mine, &theirs);
                chosen.push((word, 1));
            }
        }
        let sum = chosen.iter().try_fold(Sum::new(constant, both, width)?, |sum, (word, k)| sum.with(*k, &self.sums.of(word), width))?;
        Some(self.word_for(&sum, width))
    }

    /// Has the conditions that a literal is made of tried along with a position, where they depend on more: such as whether a
    /// day is before the first year, in a choice between two words that are at a position each.
    fn try_both(&mut self, c: Lit) {
        let (_, mut atoms) = self.atoms(c.abs(), 0);
        atoms.sort_unstable();
        atoms.dedup();
        if atoms.len() <= ATOMS {
            for l in atoms {
                self.try_beside(vec![l, FALSE]);
            }
        }
    }

    /// The conditions, as few as possible, that a literal depends on besides a position, and whether it depends on that too.
    fn atoms(&mut self, l: Lit, depth: usize) -> (bool, Vec<Lit>) {
        if is_const(l) || self.depends(l) & OTHER == 0 {
            return (true, Vec::new());
        }
        if let Def::And(x, y) = self.defs[l as usize] {
            if depth < DEPTH && !self.said.contains_key(&l) && !self.said.contains_key(&-l) {
                let ((x, mut one), (y, other)) = (self.atoms(x.abs(), depth + 1), self.atoms(y.abs(), depth + 1));
                if x || y {
                    one.extend(other);
                    return (true, one);
                }
            }
        }
        (false, vec![l])
    }

    /// Whether one long is less than another, by the sign of their difference where the conditions leave that no room to
    /// wrap: two comparisons of the same difference are one literal then.
    pub(in super::super) fn less_by(&mut self, conditions: &[Lit], a: &Bits, b: &Bits) -> Option<Lit> {
        if self.positions.is_empty() || !self.has_cycles(a) && !self.has_cycles(b) {
            return None;
        }
        let bounds = self.bounds(conditions);
        let ((low, high), (least, most)) = (self.limits_under(&bounds, a), self.limits_under(&bounds, b));
        let end = 1i128 << (a.len() - 1);
        if low - most < -end || high - least >= end {
            return None;
        }
        let apart = self.sums.of(a).with(-1, &self.sums.of(b), a.len())?;
        self.sign(&apart, a.len())
    }

    /// Whether the word that a sum is counts as negative: one literal for a sum and its complement. What it says is of that
    /// word, whatever the two are that it is the difference of on some path.
    pub(super) fn sign(&mut self, sum: &Sum, width: usize) -> Option<Lit> {
        let counts = sum.terms().first()?.1 > 0;
        let word = if counts { self.word_for(sum, width) } else { self.word_for(&Sum::of_constant(-1).with(-1, sum, width)?, width) };
        let negative = self.negative(&word);
        self.note_comparison(negative, &word, &self.constant(0, width), false);
        Some(if counts { negative } else { -negative })
    }

    /// Which of two words does for both in a choice by some conditions, because these say that the two are equal: `b` where
    /// they are those of `a`.
    pub(in super::super) fn same_where(&mut self, conditions: &[Lit], a: &Bits, b: &Bits) -> Option<Bits> {
        (!self.positions.is_empty() && self.said_equal(conditions, a, b)).then(|| b.clone())
    }

    /// Whether the conditions say themselves that two words are equal.
    pub(in super::super) fn said_equal(&mut self, conditions: &[Lit], a: &Bits, b: &Bits) -> bool {
        let same = self.eq(a, b);
        let mut hold = if same == FALSE { Vec::new() } else { conditions.to_vec() };
        for _ in 0..GATES {
            let Some(l) = hold.pop() else { break };
            if l == same {
                return true;
            }
            if let Def::And(x, y) = self.defs[l.unsigned_abs() as usize] {
                if l > 0 {
                    hold.extend([x, y]);
                }
            }
        }
        false
    }

    /// The one of two words on the paths of their conditions that is the other one too, as nothing else is left there for their
    /// difference: any second is the sum it was computed as also on the path that it is zero on.
    fn same_by_size(&mut self, a: (&Bits, &[Lit]), b: (&Bits, &[Lit])) -> Option<Bits> {
        let width = a.0.len();
        let apart = self.sums.of(a.0).with(-1, &self.sums.of(b.0), width)?;
        [(b.1, a.0), (a.1, b.0)].into_iter().find_map(|(conditions, word)| {
            let bounds = self.bounds(conditions);
            (self.sum_under(&bounds, &apart, width) == (0, 0)).then(|| word.clone())
        })
    }

    /// The word that another one is a choice of, or nothing.
    pub(super) fn or_nothing(&self, x: &Bits) -> Option<Bits> {
        let (a, b) = self.sums.chosen(x)?;
        if is_zero_const(&b) { Some(a) } else { is_zero_const(&a).then_some(b) }
    }

    /// Notes the two words that a word is one of.
    pub(in super::super) fn chosen_from(&mut self, x: &Bits, a: &Bits, b: &Bits) {
        if !self.positions.is_empty() {
            self.sums.record_choice(x, a, b);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::cycles::tests::days;
    use super::*;

    /// Where a few days are none on one path, the day less these is the day there. That one is the choice for both paths then,
    /// and not the other.
    #[test]
    fn a_choice_is_the_word_that_the_other_one_is_on_its_path() {
        let mut b = Blaster::new();
        let (x, conditions, ..) = day(&mut b);
        let (few, c, zero) = (b.fresh(3), b.var(), b.constant(0, 64));
        let few = b.sext(&few, 64);
        let less = b.sub(&x, &few);
        let none = [b.sle(&few, &zero), b.sle(&zero, &few)];
        let some = conditions.clone();
        let none = [&conditions[..], &none].concat();
        assert_eq!(b.choice(c, (&x, &some), (&less, &none)).unwrap().0, x);
        assert_eq!(b.choice(c, (&x, &none), (&less, &some)).unwrap().0, less);
        let (word, _) = b.choice(c, (&x, &some), (&less, &some)).unwrap();
        assert!(word != x && word != less, "neither where any is left");
    }

    /// On a path that does not divide, a remainder of the other path is one by zero, and the day itself at every day that is tried. So
    /// it is the choice for both, and the solver has to take it for the day there as well.
    #[test]
    fn a_choice_that_was_divided_by_zero_is_the_same_to_the_solver() {
        let mut b = Blaster::new();
        let (_, conditions, _, day) = day(&mut b);
        let [zero, seven, hundred] = [0, 7, 100].map(|n| b.constant(n, 64));
        let early = b.slt(&day, &hundred);
        let by = b.ite_bits(early, &zero, &seven);
        let (_, left) = b.sdivrem_lazy(&day, &by);
        let [undivided, divided] = [early, -early].map(|side| [&conditions[..], &[side]].concat());
        assert_eq!(b.choice(early, (&day, &undivided), (&left, &divided)).unwrap().0, left);
        let same = b.eq(&left, &day);
        assert_eq!(b.solve_with(&[&undivided[..], &[-same]].concat()), Some(false));
    }

    /// An input as 1,461 days times its cycles and a day of one, what is true of both, the cycles and the day.
    fn day(b: &mut Blaster) -> (Bits, Vec<Lit>, Bits, Bits) {
        let (x, conditions) = days(b, 1461, 0);
        let sum = b.sum_of(&x);
        let of = |b: &Blaster, k: i128| b.word_of(sum.terms().iter().find(|t| t.1 == k).unwrap().0);
        (x, conditions, of(b, 1461), of(b, 1))
    }

    /// The years since the first and those before it are computed in two ways. Where the two paths meet, the year is a sum
    /// again: four for each cycle, and the year of the cycle.
    #[test]
    fn a_choice_between_two_sums_is_a_sum() {
        let mut b = Blaster::new();
        let (x, conditions, cycles, day) = day(&mut b);
        let [zero, one, four, five] = [0, 1, 4, 5].map(|n| b.constant(n, 64));
        let before = b.slt(&x, &zero);
        let years = b.mul(&cycles, &four);
        // Rounded up in two ways, which are one at every day.
        let up = b.add(&day, &four);
        let (up, _) = b.sdivrem_lazy(&up, &five);
        let (down, left) = b.sdivrem_lazy(&day, &five);
        let some = -b.is_zero(&left);
        let more = b.zext(&vec![some], 64);
        let other = b.add(&down, &more);
        assert_ne!(up, other);
        let (a, c) = (b.add(&years, &up), b.add(&years, &other));
        let (on, off) = ([conditions.clone(), vec![before]].concat(), [conditions.clone(), vec![-before]].concat());
        let (word, _) = b.choice(before, (&a, &on), (&c, &off)).unwrap();
        assert!(word == a || word == c, "one of them does for both");
        // A year more on one path.
        let late = b.slt(&four, &day);
        let paths = [late, -late].map(|l| [&conditions[..], &[l]].concat());
        let (word, _) = b.choice(late, (&up, &paths[0]), (&day, &paths[1])).unwrap();
        assert!(word != up && word != day, "neither does for the other's path");
        let next = b.add(&a, &one);
        let (on, off) = ([conditions.clone(), vec![late]].concat(), [conditions, vec![-late]].concat());
        let (word, _) = b.choice(late, (&next, &on), (&a, &off)).unwrap();
        let of_the_cycle = b.sub(&word, &years);
        assert_eq!(b.depends_on(&of_the_cycle) & !POSITION, 0, "nothing but the day");
        assert_eq!(b.choice(-late, (&a, &off), (&next, &on)).unwrap().0, word, "the same choice the other way round");
    }

    /// Whether one day is before another, and whether the days between them are negative, is one condition where neither
    /// can be so far away that the difference wraps.
    #[test]
    fn two_comparisons_of_one_difference_are_one_literal() {
        let mut b = Blaster::new();
        let ((x, mut path, ..), (y, conditions, ..)) = (day(&mut b), day(&mut b));
        path.extend(conditions);
        let zero = b.constant(0, 64);
        let between = b.sub(&x, &y);
        assert_eq!(b.less_by(&path, &x, &y), None, "the least long is before the greatest, and their difference is one");
        let [low, high] = [-1_000_000, 1_000_000].map(|n| b.constant(n, 64));
        for word in [&x, &y] {
            path.extend([b.sle(&low, word), b.sle(word, &high)]);
        }
        let less = b.less_by(&path, &x, &y).unwrap();
        assert_eq!(less, b.slt(&between, &zero));
        assert_ne!(less, -b.less_by(&path, &y, &x).unwrap(), "equal days are neither");
    }
}
