//! A word that is another one or its negation: the size of a number, or a numerator that took the sign of its denominator.
//! A division that rounds toward zero keeps the sign apart. `-x / d` is `-(x / d)`, and so is what it leaves. So such a word
//! is divided as the other one, with the sign put back ([`Blaster::sign_back`]), and whatever the code divides and a claim
//! does is one division.
//!
//! The least value has no negation. It stays what it is, and so do its quotient and what that leaves.

use super::{fit, is_const, Bits, Blaster, Lit};

impl Blaster {
    /// The absolute value, which for the least value is that itself.
    pub fn abs(&mut self, x: &Bits) -> Bits {
        let (negative, negation) = (self.negative(x), self.neg(x));
        let mut size = self.ite_bits(negative, &negation, x);
        if !self.words && !is_const(negative) {
            let (low, high) = self.sums.limits(x);
            if low > -1 << (x.len() - 1) {
                fit(&mut size, 0, high.max(-low));
            }
            self.note_turned(&size, negative, x, &negation);
        }
        size
    }

    /// Notes that `x` is `y`, or where `c` holds the negation of it.
    fn note_turned(&mut self, x: &Bits, c: Lit, y: &Bits, negation: &Bits) {
        if x != y && x != negation && self.constant_value(x).is_none() {
            self.zero_where(x, y);
            self.sums.record_choice(x, negation, y);
            self.turned.entry(x.clone()).or_insert_with(|| (c, y.clone()));
        }
    }

    /// The word that `x` is or, where the literal holds, is the negation of.
    pub(in super::super) fn turned(&self, x: &Bits) -> Option<(Lit, Bits)> {
        self.turned.get(x).cloned()
    }

    /// Quotient and remainder of `x` by the constant `d`, from those of the word `y` that `x` is, or where `c` holds is the
    /// negation of. Those of `y` may be so by what one path knows of it, a small part or a sum that does not wrap. Then
    /// `x` has these two on that path alone: they are what they are made of, but no division that another path may meet.
    pub(in super::super) fn sign_back(&mut self, x: &Bits, (c, y): (Lit, &Bits), d: i64, of: (&Bits, &Bits)) -> (Bits, Bits) {
        let width = x.len();
        let least = -1i128 << (width - 1);
        let c = if self.sums.limits(y).0 > least {
            c
        } else {
            let least = self.constant(least as i64, width);
            let least = self.eq(y, &least);
            self.and(c, -least)
        };
        let everywhere = [self.sums.quotient(of.0), self.sums.remainder(of.1)].iter().all(|made| made.as_ref().is_some_and(|(of, by)| of == y && *by == d));
        let (low, high) = self.sums.limits(x);
        let (by, most) = (i128::from(d), i128::from(d).abs() - 1);
        let (one, other) = (low / by, high / by);
        let ranges = [(one.min(other), one.max(other)), (low.min(0).max(-most), high.max(0).min(most))];
        let [quotient, remainder] = [(of.0, ranges[0]), (of.1, ranges[1])].map(|(word, (low, high))| {
            let negation = self.neg(word);
            let mut turned = self.ite_bits(c, &negation, word);
            if !is_const(c) {
                if everywhere {
                    fit(&mut turned, low, high);
                }
                self.note_turned(&turned, c, word, &negation);
            }
            turned
        });
        if everywhere {
            self.sums.record_division(x, d, &quotient, &remainder);
        }
        (quotient, remainder)
    }
}

#[cfg(test)]
mod tests {
    use super::super::FALSE;
    use super::*;

    /// Every byte has the size that the JVM gives it, which for the least one is that itself. One that is known not to be the
    /// least is known to have no sign, and one that never has a sign is its size.
    #[test]
    fn the_size_of_a_byte_is_the_jvms() {
        for (places, limits) in [(8, (-128, 127)), (4, (0, 8))] {
            let mut b = Blaster::new();
            let x = b.fresh(places);
            let x = b.sext(&x, 8);
            let size = b.abs(&x);
            let zero = b.constant(0, 8);
            let negation = b.add_carry(&zero, &b.not_bits(&x), -FALSE).0;
            let plain = b.ite_bits(b.negative(&x), &negation, &x);
            let differ = b.eq(&size, &plain);
            assert_eq!(b.solve_with(&[-differ]), Some(false), "{places} bits");
            assert_eq!(b.limits(&size), limits, "{places} bits");
            assert_eq!(b.turned(&size), Some((b.negative(&x), x)));
        }
        let mut b = Blaster::new();
        let x = b.fresh(5);
        let x = b.zext(&x, 8);
        assert_eq!(b.abs(&x), x);
    }
}
