//! A division by a constant written as a multiplication by its reciprocal and a right shift, `(n * 274877907L) >>> 38`
//! for `n / 1000`: what a compiler or a library makes of a division, and a solver cannot relate to one at the width
//! of an int in any useful time.
//!
//! The two agree up to a limit and no further, and [`of`] gives that limit exactly. The engine takes the shift for the
//! division only where the path proves its operand within the limit and the product without overflow
//! ([`super::Engine::reciprocal_quotient`]). Everywhere else the circuit is the multiplication and the shift as
//! written, so an input outside a caller's guard is still found.

use super::{Bits, Engine, Path, Stop, FALSE};

/// What `x * multiplier >> shift` is for `x` from zero up to `limit`: `x / divisor`. At `limit + 1` it is not.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct Reciprocal {
    pub divisor: u64,
    pub limit: u64,
}

/// The division `floor(x * multiplier / 2^shift)` is, over integers without overflow.
///
/// Its divisor can only be `d = ceil(2^shift / multiplier)`, the first `x` with a quotient of one. With the excess
/// `e = multiplier * d - 2^shift` and `x = q * d + r`, the product is `q * 2^shift + (e * x + r * 2^shift) / d`. So the
/// quotient is `q` exactly while `e * x < (d - r) * 2^shift`. That fails first for a remainder of `d - 1`, at the first
/// such `x` from `2^shift / e` on: `e * (d - 1) < 2^shift`, and any other remainder allows at least twice as much.
/// `None` for a multiplier that is a power of two, whose product is a shift already, and for one no shift divides by.
pub(super) fn of(multiplier: u64, shift: u32) -> Option<Reciprocal> {
    if multiplier < 2 || shift == 0 || shift > 63 {
        return None;
    }
    let (m, unit) = (u128::from(multiplier), 1u128 << shift);
    let divisor = unit.div_ceil(m);
    let excess = m * divisor - unit;
    if excess == 0 || divisor < 2 {
        return None;
    }
    let from = unit.div_ceil(excess);
    let first_wrong = from + (divisor - 1 + divisor - from % divisor) % divisor;
    Some(Reciprocal { divisor: divisor as u64, limit: u64::try_from(first_wrong - 1).unwrap_or(u64::MAX) })
}

/// A long that was widened from an int, as that int: its upper half only repeats the sign, or is zero. On values an
/// int holds, a division of it is the one the same method written with `/` makes, so the two are one circuit.
fn as_int(x: &Bits) -> Option<Bits> {
    let (low, high) = x.split_at(32);
    let extended = high.iter().all(|&l| l == low[31]) || high.iter().all(|&l| l == FALSE);
    extended.then(|| low.to_vec())
}

impl Engine<'_> {
    /// The quotient a right shift of `product` by `amount` is, where `product` is an operand times a constant and the
    /// path proves the operand small enough for the reciprocal to be exact. `None` leaves the shift as it is written.
    pub(super) fn reciprocal_quotient(&mut self, path: &mut Path, product: &Bits, amount: &Bits, signed: bool) -> Result<Option<Bits>, Stop> {
        let width = product.len();
        let Some((x, multiplier)) = self.b.product(product) else { return Ok(None) };
        let Some(amount) = self.b.constant_value(amount) else { return Ok(None) };
        let Some(multiplier) = u64::try_from(multiplier).ok() else { return Ok(None) };
        let Some(r) = of(multiplier, amount as u32 & (width as u32 - 1)) else { return Ok(None) };
        self.reciprocals += 1;
        // Past this the product overflows, and the shift is of something else.
        let largest = u64::MAX >> (64 - width) >> u32::from(signed);
        let sign_free = u64::MAX >> (65 - width);
        let mut limit = r.limit.min(largest / multiplier).min(sign_free);
        let narrow = (width == 64).then(|| as_int(&x)).flatten();
        if narrow.is_some() {
            limit = limit.min(i32::MAX as u64);
        }
        if limit < r.divisor {
            return Ok(None);
        }
        let outside = self.b.ult(&self.b.constant(limit as i64, width), &x);
        if !self.implied(path, -outside)? {
            return Ok(None);
        }
        self.reciprocals_proved += 1;
        let dividend = narrow.unwrap_or(x);
        let divisor = self.b.constant(r.divisor as i64, dividend.len());
        let (quotient, _) = self.b.sdivrem_lazy(&dividend, &divisor);
        Ok(Some(self.b.zext(&quotient, width)))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn agrees(m: u64, s: u32, d: u64, x: u64) -> bool {
        (u128::from(x) * u128::from(m)) >> s == u128::from(x / d)
    }

    /// Against the definition: on every small reciprocal the first input a search finds wrong is the one past the
    /// limit, and there is none where [`of`] gives no division.
    #[test]
    fn the_limit_is_the_last_input_before_the_first_a_search_finds_wrong() {
        for s in 1..=10u32 {
            for m in 2..(1u64 << s) + 3 {
                let Some(r) = of(m, s) else {
                    let d = (1u64 << s).div_ceil(m);
                    assert!(m.is_power_of_two() || d < 2, "{m} >> {s}");
                    continue;
                };
                assert!(r.limit >= r.divisor - 1, "{m} >> {s}: {r:?}");
                let wrong = (0..=r.limit + 1).find(|&x| !agrees(m, s, r.divisor, x));
                assert_eq!(wrong, Some(r.limit + 1), "{m} >> {s}: {r:?}");
            }
        }
    }

    /// The reciprocals libraries use, at both sides of their limits, and the neighbours that must not pass for them.
    #[test]
    fn known_reciprocals_have_their_divisor_and_a_sharp_limit() {
        for (m, s, divisor, limit) in [
            (274_877_907, 38, 1000, 4_908_534_998), // Jackson's divBy1000
            (52_429, 19, 10, 262_148),              // Integer.getChars up to JDK 8
        ] {
            let r = of(m, s).unwrap();
            assert_eq!(r.divisor, divisor, "{m} >> {s}");
            assert_eq!(r.limit, limit, "{m} >> {s}");
            assert!(agrees(m, s, divisor, r.limit) && !agrees(m, s, divisor, r.limit + 1), "{m} >> {s}: {r:?}");
        }
        assert_ne!(of(274_877_907, 37).unwrap().divisor, 1000);
        assert_ne!(of(274_877_907, 39).unwrap().divisor, 1000);
        // Rounded down, the multiplier divides by 1001, and only up to 2000.
        assert_eq!(of(274_877_906, 38), Some(Reciprocal { divisor: 1001, limit: 2000 }));
        assert_eq!(of(1 << 20, 38), None);
    }
}
