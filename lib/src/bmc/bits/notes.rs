//! What the tables note of words is for every input. Their entries outlive the path that wrote them, so one may say only what the
//! circuits themselves say. A path can know more, as that a part of a sum is less than the divisor, and what a rule makes
//! of that is right on this path alone. Noted for all of them, it is taken for true where another path meets the same words,
//! and a wrong claim is proved.
//!
//! No answer needs to be wrong for such a note to be found. A debug build evaluates every one at the inputs that were listed or
//! drawn for the claim ([`super::trials`]) and stops at the first that is wrong. It does the same with every fact that the solver
//! was given of an operation it chose the result of ([`Blaster::fact`]). So does any build that is asked to ([`super::super::STEPS_ENV`]).

use super::super::sums::Note;
use super::{real_operation, Blaster};

impl Blaster {
    /// The first note that is wrong at one of the inputs, with the values of its words there, or that a fact given to the solver is.
    pub(in super::super) fn wrong_note(&mut self) -> Option<String> {
        if let Some(fact) = self.wrong_fact() {
            return Some(format!("a fact that the solver was given, {fact:?}, is wrong at an input"));
        }
        let mut notes = self.sums.notes();
        for (x, y) in &self.zeros {
            notes.push(Note::new("zero where another word is", vec![x.clone(), y.clone()], |v| (v[0] == 0) == (v[1] == 0)));
        }
        for (x, (a, b)) in &self.either {
            notes.push(Note::new("the bits of two words", vec![x.clone(), a.clone(), b.clone()], |v| v[0] == v[1] | v[2]));
        }
        for (x, (c, y)) in &self.turned {
            let width = x.len() as u32;
            notes.push(Note::new("a word or its negation", vec![x.clone(), vec![*c], y.clone()], move |v| {
                let turned = v[2].wrapping_neg() << (64 - width) >> (64 - width);
                v[0] == if v[1] != 0 { turned } else { v[2] }
            }));
        }
        for (low, x) in &self.halved {
            notes.push(Note::new("the low half of a long", vec![low.clone(), x.clone()], |v| v[0] == i64::from(v[1] as i32)));
        }
        for (&l, said) in &self.said {
            let (words, (low, high)) = ([vec![vec![l], said.word.clone()], said.above.iter().cloned().collect()].concat(), said.within);
            notes.push(Note::new("what a comparison says", words, move |v| {
                let apart = i128::from(v[1]) - v.get(2).map_or(0, |&above| i128::from(above));
                v[0] == 0 || low <= apart && apart <= high
            }));
        }
        for of in self.lazy.iter().filter(|of| of.shared) {
            let (op, width) = (of.op, of.a.len());
            notes.push(Note::new("another division's quotient", vec![of.q.clone(), of.a.clone(), of.b.clone()], move |v| v[2] == 0 || real_operation(op, width, v[1], v[2]).0 == v[0]));
        }
        self.wrong_one(notes)
    }

    pub(in super::super) fn wrong_one(&mut self, notes: Vec<Note>) -> Option<String> {
        notes.into_iter().find_map(|note| {
            let words: Vec<_> = note.words.iter().collect();
            self.refuted(&[], &words, note.holds).map(|values| format!("{} for every path is wrong where the words are {values:?}", note.kind))
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::bmc::bits::Bits;

    /// Two numbers with some inputs drawn, and `7 * a + b`.
    fn weighed() -> (Blaster, [Bits; 3]) {
        let mut b = Blaster::new();
        b.checks = true;
        let [x, y] = [b.fresh(32), b.fresh(32)];
        b.draw(&[], &[x.clone(), y.clone()]);
        let seven = b.constant(7, 32);
        let sum = b.mul(&x, &seven);
        let sum = b.add(&sum, &y);
        (b, [x, y, sum])
    }

    /// Divisions, sizes, choices, low halves and comparisons, of numbers that may wrap: whatever is noted of these is so.
    #[test]
    fn what_the_circuits_say_is_so_for_every_input() {
        let (mut b, [x, y, sum]) = weighed();
        let [seven, minus] = [7, -60].map(|n| b.constant(n, 32));
        for by in [21, -60, 90] {
            let by = b.constant(by, 32);
            b.sdivrem_lazy(&sum, &by);
        }
        let size = b.abs(&sum);
        for (word, by) in [(&sum, &seven), (&size, &minus), (&x, &y)] {
            let (quotient, left) = b.sdivrem_lazy(word, by);
            let (again, _) = b.sdivrem_lazy(&quotient, &seven);
            let back = b.mul_lazy(&again, &seven);
            let all = b.add(&back, &left);
            let (wide, less) = (b.sext(&all, 64), b.slt(&all, &x));
            let low = b.narrowed(&wide);
            let one = b.ite_bits(less, &low, &y);
            b.sums.record_choice(&one, &low, &y);
            b.is_zero(&one);
        }
        assert!(b.sums.notes().len() > 40);
        // What is said of a number that no trial knows can't be held to anything.
        let unknown = b.fresh(32);
        b.same(&unknown, &x);
        assert_eq!(b.wrong_note(), None);
    }

    /// What is so on one path alone is found out: `x` is the seventh of `7 * x + y` where `y` is small, and the size of a
    /// number is the number where that is not negative.
    #[test]
    fn what_only_a_path_says_is_found_out() {
        let wrong: [(&str, fn(&mut Blaster, &[Bits; 3])); 7] = [
            ("a quotient", |b, [x, y, sum]| {
                let own = b.add(x, y);
                b.sums.record_division(sum, 7, &own, y);
            }),
            ("one of two words", |b, [x, y, _]| {
                let more = b.add_carry(x, y, super::super::TRUE).0;
                b.sums.record_choice(&more, x, y);
            }),
            ("zero where another word is", |b, [x, y, _]| b.zero_where(x, y)),
            ("a fact that the solver was given", |b, [x, y, _]| b.same(x, y)),
            ("a word or its negation", |b, [x, y, _]| {
                b.turned.insert(x.clone(), (y[0], x.clone()));
            }),
            ("the bits of two words", |b, [x, y, sum]| {
                b.either.insert(sum.clone(), (x.clone(), y.clone()));
            }),
            ("the low half of a long", |b, [x, y, _]| {
                let wide = b.sext(y, 64);
                b.halved.insert(x.clone(), wide);
            }),
        ];
        for (kind, note) in wrong {
            let (mut b, words) = weighed();
            assert_eq!(b.wrong_note(), None, "{kind}");
            note(&mut b, &words);
            assert!(b.wrong_note().is_some_and(|said| said.starts_with(kind)), "{kind}");
        }
    }
}
