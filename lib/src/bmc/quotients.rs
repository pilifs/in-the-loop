//! Division of a sum by a constant: `(d * u + s) / d` is `u` and what is left of `s`. So `(seconds * 1000 + millis) / 1000`
//! is `seconds`, without a divider, and a year of `400 * cycles + y` divided by four is `100 * cycles + y / 4`.
//!
//! The identity is one of whole numbers. It holds for a word only while the sum does not wrap, which the path has to
//! prove where the words' own limits do not ([`counted`]), and it holds as written for a quotient rounded down.
//! The JVM rounds toward zero, so the sign of the dividend decides which of the two is taken ([`divided`]). A sum with
//! no multiple of the divisor in it is divided as before.

use super::bits::{Bits, Blaster, Lit, TRUE};
use super::sums::Sum;
use super::{Engine, Path, Stop};

/// The circuits, and what is known of every input they are built for.
trait Known {
    fn b(&mut self) -> &mut Blaster;
    /// Whether every one of those inputs makes `c` true. No answer at little cost is no.
    fn always(&mut self, c: Lit) -> Result<bool, Stop>;
    /// The least and the greatest value of each word among those inputs, as far as is known without a search.
    fn limits(&mut self, words: &[Bits]) -> Vec<(i128, i128)>;
    /// Why to start again with an input as `size * cycles + position + offset`, where `word` is one that can be.
    fn as_cycles(&self, word: &Bits, size: i64, offset: i64) -> Option<Stop>;
}

/// The inputs of a path. What it proves is noted on it, so that the next sum of the same words needs no solver.
struct OnPath<'a, 'b> {
    engine: &'a mut Engine<'b>,
    path: &'a mut Path,
}

impl Known for OnPath<'_, '_> {
    fn b(&mut self) -> &mut Blaster {
        &mut self.engine.b
    }

    fn always(&mut self, c: Lit) -> Result<bool, Stop> {
        let holds = self.engine.implied(self.path, c)?;
        if holds && c != TRUE && !self.path.cond.contains(&c) {
            self.path.cond.push(c);
        }
        Ok(holds)
    }

    fn limits(&mut self, words: &[Bits]) -> Vec<(i128, i128)> {
        let bounds = self.engine.b.bounds(&self.path.cond);
        words.iter().map(|word| self.engine.b.limits_under(&bounds, word)).collect()
    }

    fn as_cycles(&self, word: &Bits, size: i64, offset: i64) -> Option<Stop> {
        self.engine.again_with_cycles(word, size, offset)
    }
}

impl Engine<'_> {
    /// Quotient and remainder of `x` by `d` as `idiv` and `irem` give them, where `x` is a sum with a multiple of `d`.
    pub(super) fn divided_sum(&mut self, path: &mut Path, x: &Bits, d: i64) -> Result<Option<(Bits, Bits)>, Stop> {
        let known = divided(&mut OnPath { engine: self, path }, x, d)?;
        self.quotients += u64::from(known.is_some());
        Ok(known)
    }

    /// The same for `Math.floorDiv` and `Math.floorMod`.
    pub(super) fn floor_of_sum(&mut self, path: &mut Path, x: &Bits, d: i64) -> Result<Option<(Bits, Bits)>, Stop> {
        let known = divided_down(&mut OnPath { engine: self, path }, x, d, false)?;
        self.quotients += u64::from(known.is_some());
        Ok(known)
    }
}

/// Quotient and remainder of `x` by `d`, rounded toward zero.
fn divided(on: &mut impl Known, x: &Bits, d: i64) -> Result<Option<(Bits, Bits)>, Stop> {
    let Some(by) = d.checked_abs() else { return Ok(None) };
    let Some((down, left)) = divided_down(on, x, by, true)? else { return Ok(None) };
    let width = x.len();
    // The sum has the sign of its quotient rounded down. The size of either may settle it, or that nothing is left.
    let sizes = on.limits(&[x.clone(), down.clone()]);
    let exact = on.b().is_zero(&left);
    let (above, below) = (sizes[0].0 >= 0 || sizes[1].0 >= 0, sizes[0].1 <= 0 || sizes[1].1 < 0);
    let zero = on.b().constant(0, width);
    let negative = on.b().slt(&down, &zero);
    let (quotient, remainder) = if above || on.always(exact)? || !below && on.always(-negative)? {
        (down, left)
    } else {
        // One more than rounded down where a dividend that is not positive leaves something.
        let always = below || on.always(negative)?;
        let b = on.b();
        let up = if always { -exact } else { b.and(negative, -exact) };
        let one = b.zext(&vec![up], width);
        let by = b.constant(by, width);
        let back = b.mul(&one, &by);
        let remainder = b.sub(&left, &back);
        b.zero_where(&remainder, &left);
        (b.add(&down, &one), remainder)
    };
    Ok(Some((if d < 0 { on.b().neg(&quotient) } else { quotient }, remainder)))
}

/// `floor(x / d)` and what is left, from zero to `d` less one, for `d` above one. Only for a sum with multiples of `d`, if
/// `parts`: truncating is simpler where there are none.
fn divided_down(on: &mut impl Known, x: &Bits, d: i64, parts: bool) -> Result<Option<(Bits, Bits)>, Stop> {
    let width = x.len();
    let (by, end) = (i128::from(d), 1i128 << (width - 1));
    if by <= 1 || by >= end || on.b().takes_terms() {
        return Ok(None);
    }
    let sum = on.b().sum_of(x);
    let (whole, rest) = sum.split(by);
    if let Some(again) = cycles_in(on, x, &rest, by) {
        return Err(again);
    }
    if parts && whole.terms().is_empty() {
        return Ok(None);
    }
    let mut proved = Vec::new();
    if !on.b().counts(x, &sum, &[&whole, &rest]) {
        match counted(on, &sum, width)? {
            Some(limits) => proved = limits,
            None => return Ok(None),
        }
    }
    // What is left is made positive by whole divisors, as many as its least value needs on any path, so that the same
    // sum leaves the same word on all of them. A word with next to no limits is asked for its sign first.
    let part = on.b().weigh(&rest, width);
    let needs = |low: i128| if low < 0 { (by - 1 - low) / by } else { 0 };
    let (mut low, mut high) = on.b().limits(&part);
    if low < 0 && high - low > 1 << (width.min(32) - 4) {
        let negative = on.b().negative(&part);
        if on.always(-negative)? {
            low = 0;
        }
    }
    if high + needs(low) * by >= end {
        // Too large by its own limits, but not by those the words were found to have here.
        let limits = |id: u32| proved.iter().find(|p| p.0 == id).map(|p| p.1);
        (low, high) = (rest.constant(), rest.constant());
        for &(id, k) in rest.terms() {
            let Some((least, most)) = limits(id) else { return Ok(None) };
            (low, high) = (low + (k * least).min(k * most), high + (k * least).max(k * most));
        }
        if high + needs(low) * by >= end {
            return Ok(None);
        }
    }
    let (b, up) = (on.b(), needs(low));
    let (moved, divisor, up) = (b.constant((up * by) as i64, width), b.constant(d, width), b.constant(up as i64, width));
    let part = b.add(&part, &moved);
    let (quotient, left) = b.sdivrem_lazy(&part, &divisor);
    let whole = b.weigh(&whole, width);
    let quotient = b.add(&whole, &quotient);
    Ok(Some((b.sub(&quotient, &up), left)))
}

/// Why to start again: a wide input counts more than once in what is left of the sum, `400 * day + 591` by 146,097 for one, so
/// that its own quotient by the divisor says nothing of the sum's.
fn cycles_in(on: &mut impl Known, x: &Bits, rest: &Sum, by: i128) -> Option<Stop> {
    rest.terms().iter().find_map(|&(id, k)| {
        let word = on.b().word_of(id);
        let (low, high) = on.b().limits(&word);
        if k.abs() == 1 || high - low < 1 << 32 {
            return None;
        }
        // The position counts from where the program has its zero, if it adds that to the input before it multiplies.
        let zero = match on.b().multiplied(x) {
            Some((_, of)) if of.terms().iter().any(|&(other, times)| other == id && times == 1) => of.constant(),
            _ => rest.constant().div_euclid(k),
        };
        let common = gcd(k.abs(), by);
        let (input, before) = on.b().input_in(&word)?;
        on.as_cycles(&input, i64::try_from(by / common).ok()?, i64::try_from(-zero - before).ok()?)
    })
}

fn gcd(a: i128, b: i128) -> i128 {
    if b == 0 { a } else { gcd(b, a % b) }
}

/// What each word of a sum can be, where the sum's own word has its value over the integers, and so has each part of
/// it. A word that may be too large by its own limits has a share of what the others leave, and is asked for that first.
/// Where the shares are too small, the sum is asked for as a whole.
fn counted(on: &mut impl Known, sum: &Sum, width: usize) -> Result<Option<Vec<(u32, (i128, i128))>>, Stop> {
    let end = 1i128 << (width - 1);
    let words: Vec<Bits> = sum.terms().iter().map(|&(id, _)| on.b().word_of(id)).collect();
    let every = on.limits(&words);
    let all = sum.terms().iter().zip(&every).try_fold((sum.constant(), sum.constant()), |all, (&(_, k), &(low, high))| {
        let (one, other) = (k.checked_mul(low)?, k.checked_mul(high)?);
        Some((all.0.checked_add(one.min(other))?, all.1.checked_add(one.max(other))?))
    });
    if all.is_some_and(|(low, high)| low >= -end && high < end) {
        return Ok(Some(sum.terms().iter().map(|t| t.0).zip(every).collect()));
    }
    let mut room = end - 1 - sum.constant().abs();
    let (mut found, mut large) = (Vec::new(), Vec::new());
    for (&(id, k), (word, limits)) in sum.terms().iter().zip(words.into_iter().zip(every)) {
        let most = k.abs() * limits.0.abs().max(limits.1.abs());
        if most > end / 64 {
            large.push((id, word, k));
        } else {
            room -= most;
        }
        found.push((id, limits));
    }
    for (id, word, k) in &large {
        let most = room / (large.len() as i128 * k.abs());
        let places = if most < 2 { 0 } else { most.ilog2() as usize };
        let within = on.b().within(word, places);
        if places == 0 || !on.always(within)? {
            let fits = on.b().sum_fits(sum, width);
            return Ok(on.always(fits)?.then_some(found));
        }
        if let Some((_, (low, high))) = found.iter_mut().find(|f| f.0 == *id) {
            (*low, *high) = ((*low).max(-1 << places), (*high).min((1 << places) - 1));
        }
    }
    Ok(Some(found))
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Every value of the inputs that makes the guard true.
    struct Every {
        b: Blaster,
        guard: Vec<Lit>,
    }

    impl Known for Every {
        fn b(&mut self) -> &mut Blaster {
            &mut self.b
        }

        fn limits(&mut self, words: &[Bits]) -> Vec<(i128, i128)> {
            words.iter().map(|word| self.b.limits(word)).collect()
        }

        fn as_cycles(&self, _: &Bits, _: i64, _: i64) -> Option<Stop> {
            None
        }

        fn always(&mut self, c: Lit) -> Result<bool, Stop> {
            let mut assumptions = self.guard.clone();
            assumptions.push(-c);
            loop {
                match self.b.solve_with(&assumptions) {
                    Some(true) => match self.b.wrong_operation(&self.b.every_operation()) {
                        Some(i) => self.b.refine_operation(i),
                        None => return Ok(false),
                    },
                    other => return Ok(other == Some(false)),
                }
            }
        }
    }

    /// `k * u + l * v + c` for every byte `u` that has `places` and every `v` that has three, which its circuit says or
    /// only the guard.
    fn weighed([k, l, c]: [i64; 3], places: usize, by_circuit: bool) -> (Every, Bits) {
        let mut b = Blaster::new();
        let (u, v) = (b.fresh(8), b.fresh(if by_circuit { 4 } else { 8 }));
        let v = b.sext(&v, 8);
        let guard = vec![b.within(&u, places), b.within(&v, 3)];
        let [k, l, c] = [k, l, c].map(|n| b.constant(n, 8));
        let (u, v) = (b.mul(&u, &k), b.mul(&v, &l));
        let sum = b.add(&u, &v);
        let x = b.add(&sum, &c);
        (Every { b, guard }, x)
    }

    /// On every pair of bytes the rule gives what the divider gives, for weights and divisors of either sign, rounded
    /// either way. Where the sum can wrap it gives nothing, as there it would be wrong. Rounded down it is also taken where
    /// nothing in the sum is a multiple of the divisor.
    #[test]
    fn a_divided_sum_is_what_the_divider_gives_on_every_input() {
        let (mut taken, mut down, mut refused) = (0, 0, 0);
        for weights in [[10, 1, 0], [10, -3, 7], [-20, 1, 9], [4, 2, -5], [-12, 1, 3], [16, 5, -20], [1, -1, 0]] {
            for d in [2, 3, 4, 5, 10, 16, -4, -10] {
                for (places, by_circuit) in [(1, true), (1, false), (2, true), (7, true)] {
                    let (mut on, x) = weighed(weights, places, by_circuit);
                    let at = format!("{weights:?} by {d}, {places} places, {by_circuit}");
                    let by = on.b.constant(d, 8);
                    let (real, real_left) = on.b.sdivrem(&x, &by);
                    if let Some((quotient, left)) = divided_down(&mut on, &x, d, false).unwrap() {
                        down += 1;
                        // Rounded down is one less than toward zero where the remainder is negative.
                        let below = on.b.negative(&real_left);
                        let (one, more) = (on.b.zext(&vec![below], 8), on.b.constant(d, 8));
                        let (floor, up) = (on.b.sub(&real, &one), on.b.add(&real_left, &more));
                        let least = on.b.ite_bits(below, &up, &real_left);
                        let same = [on.b.eq(&quotient, &floor), on.b.eq(&left, &least)];
                        assert!(same.into_iter().all(|c| on.always(c).unwrap()), "{at}, rounded down");
                    }
                    let Some((quotient, left)) = divided(&mut on, &x, d).unwrap() else {
                        refused += 1;
                        continue;
                    };
                    taken += 1;
                    let same = [on.b.eq(&quotient, &real), on.b.eq(&left, &real_left)];
                    assert!(same.into_iter().all(|c| on.always(c).unwrap()), "{at}");
                    let (none, real_none) = (on.b.is_zero(&left), on.b.is_zero(&real_left));
                    let differ = on.b.xor(none, real_none);
                    assert!(on.always(-differ).unwrap(), "{at}, nothing left");
                }
            }
        }
        assert!(taken > 40 && refused > 40 && down > taken, "{taken} taken, {down} rounded down, {refused} refused");
    }

    /// 10 * 13 is -126 as a byte, a tenth of which is not 13.
    #[test]
    fn a_sum_that_can_wrap_is_not_taken_apart() {
        for (places, taken) in [(7, false), (4, false), (3, true)] {
            let (mut on, x) = weighed([10, 1, 0], places, true);
            assert_eq!(divided(&mut on, &x, 10).unwrap().is_some(), taken, "{places}");
            assert!(divided(&mut on, &x, 7).unwrap().is_none(), "nothing in it is a multiple of seven");
        }
    }
}
