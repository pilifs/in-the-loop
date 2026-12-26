//! The greatest common divisor by remainders, done at once where one of the two numbers is known or has a few values.
//!
//! `while (b != 0) { t = a % b; a = b; b = t; }` divides by what the last step left, which can be any number, and takes up to
//! some ninety steps for two longs. But no step changes which numbers divide both, and the loop ends at the one that is left
//! beside zero, so at the largest that does. Where one of the two is a constant, that is one of its divisors, and a division by
//! each of these tells which: the last bits do for a power of two, and for six the remainders by six, by three and by two.
//!
//! This holds for numbers that are not negative. What a negative one leaves is negative, and what the loop ends at can be. It is
//! unwound like any other loop then, and so it is for two numbers that can both be anything.

use super::bits::gcd;
use super::*;

/// The most divisors of the known number, and the largest number, powers of two left aside, whose divisors are looked for.
const DIVISORS: usize = 64;
const ODD: i64 = 1 << 40;
/// The most values of the number that is known.
const VALUES: i128 = 16;
/// The most instructions of one step.
const STEP: usize = 12;

/// A loop that takes the greatest common divisor of the locals `a` and `b` with the help of a third one, which ends as the last
/// divisor or else as the last remainder, zero.
#[derive(Debug, PartialEq)]
struct ByRemainders {
    a: u16,
    b: u16,
    third: u16,
    ends_as_divisor: bool,
    length: usize,
    exit: u32,
    head: u32,
}

/// What a local holds in the course of one step.
#[derive(Clone, Copy, PartialEq)]
enum Held {
    A,
    B,
    Left,
}

/// The loop that these instructions begin with, in whatever order it moves its numbers on.
fn by_remainders(insns: &[Insn]) -> Option<ByRemainders> {
    use Insn::*;
    let (kind, b, exit, body) = match insns {
        [Load(Kind::Int, b), If(Cond::Eq | Cond::Le, exit), ..] => (Kind::Int, *b, *exit, 2),
        [Load(Kind::Long, b), LConst(0), Cmp(_), If(Cond::Eq | Cond::Le, exit), ..] => (Kind::Long, *b, *exit, 4),
        _ => return None,
    };
    let step = &insns[body..insns.len().min(body + STEP)];
    let a = step.iter().find_map(|insn| match insn {
        Load(_, local) if *local != b => Some(*local),
        _ => None,
    })?;
    let (mut locals, mut stack) = (BTreeMap::from([(a, Held::A), (b, Held::B)]), Vec::new());
    for (i, insn) in step.iter().enumerate() {
        match insn {
            Load(of, local) if *of == kind => stack.push(*locals.get(local)?),
            Store(of, local) if *of == kind => {
                locals.insert(*local, stack.pop()?);
            }
            Arith(ArithOp::Rem, of) if *of == kind => {
                if (stack.pop()?, stack.pop()?) != (Held::B, Held::A) {
                    return None;
                }
                stack.push(Held::Left);
            }
            Goto(head) => {
                let (after_a, after_b) = (locals.remove(&a), locals.remove(&b));
                let (third, held) = locals.pop_first()?;
                let steps = (after_a, after_b) == (Some(Held::B), Some(Held::Left)) && locals.is_empty() && stack.is_empty();
                return (steps && held != Held::A).then_some(ByRemainders { a, b, third, ends_as_divisor: held == Held::B, length: body + i + 1, exit, head: *head });
            }
            _ => return None,
        }
    }
    None
}

/// The divisors of a positive number from one up, where they are few and found soon.
fn divisors(n: i64) -> Option<Vec<i64>> {
    let twos = n.trailing_zeros();
    let odd = n >> twos;
    if odd > ODD {
        return None;
    }
    let of_odd: Vec<i64> = (1..).step_by(2).take_while(|d| d * d <= odd).filter(|d| odd % d == 0).flat_map(|d| [d, odd / d]).collect();
    let mut all: Vec<i64> = (0..=twos).flat_map(|k| of_odd.iter().map(move |d| d << k)).collect();
    all.sort_unstable();
    all.dedup();
    (all.len() <= DIVISORS).then_some(all)
}

impl Engine<'_> {
    /// The greatest common divisor of two numbers that are not negative, where one of them has a few values, none of them zero.
    fn common_of(&mut self, path: &mut Path, a: &Bits, b: &Bits) -> Result<Option<Bits>, Stop> {
        for (few, other) in [(b, a), (a, b)] {
            let Some(values) = self.few_values(path, few, |_| true)? else { continue };
            let negative = self.b.negative(other);
            return if values.iter().all(|v| *v > 0) && self.implied(path, -negative)? { self.common_with(path, few, &values, other) } else { Ok(None) };
        }
        Ok(None)
    }

    /// The values that a word can have on this path and that a claim of all of them leaves, where these are a few. Its range may
    /// leave no more. Or it has no others than at the drawn inputs of the path and in its models, or than at any drawn input: what
    /// is left of 100 with its twos taken out in some way is 25.
    pub(super) fn few_values(&mut self, path: &mut Path, word: &Bits, fits: impl Fn(i64) -> bool) -> Result<Option<Vec<i64>>, Stop> {
        let bounds = self.b.bounds(&path.cond);
        let (low, high) = self.b.limits_under(&bounds, word);
        if high - low < VALUES {
            let mut values = Vec::new();
            for value in (low as i64..=high as i64).filter(|&value| fits(value)) {
                let here = self.b.eq(word, &self.b.constant(value, word.len()));
                if low == high || here != FALSE && !self.implied(path, -here)? {
                    values.push(value);
                }
            }
            return Ok(Some(values).filter(|values| !values.is_empty()));
        }
        let Some(mut here) = self.b.some_values(&path.cond, word, VALUES as usize) else { return Ok(None) };
        here.extend(path.models.iter_mut().map(|model| self.b.model_value(model, word)));
        here.sort_unstable();
        here.dedup();
        let anywhere = self.b.some_values(&[], word, VALUES as usize).filter(|anywhere| *anywhere != here);
        for mut values in [Some(here), anywhere].into_iter().flatten() {
            values.retain(|&value| fits(value));
            let mut any = FALSE;
            for &value in &values {
                let here = self.b.eq(word, &self.b.constant(value, word.len()));
                any = self.b.or(any, here);
            }
            if self.implied(path, any)? {
                return Ok(Some(values));
            }
        }
        Ok(None)
    }

    /// The largest number that divides `other` and `few`, which has one of these values on the path.
    pub(super) fn common_with(&mut self, path: &mut Path, few: &Bits, values: &[i64], other: &Bits) -> Result<Option<Bits>, Stop> {
        let mut common: Option<Bits> = None;
        for &value in values {
            let Some(divisors) = value.checked_abs().and_then(divisors) else { return Ok(None) };
            let this = self.largest_dividing(path, other, &divisors)?;
            common = Some(match common {
                None => this,
                Some(before) => {
                    let here = self.b.eq(few, &self.b.constant(value, few.len()));
                    self.b.ite_bits(here, &this, &before)
                }
            });
        }
        Ok(common)
    }

    /// Does the loop that the path is at the head of, if it is one of these.
    pub(super) fn common_divisor(&mut self, path: &mut Path) -> Option<Step> {
        if !self.loops_at_once || path.probing.is_some() || path.loose || self.pure.is_some() || self.frame.is_some() || self.b.takes_terms() {
            return None;
        }
        let frame = path.frames.last()?;
        let at = frame.at;
        let found = by_remainders(frame.code.insns.get(at..)?)?;
        if found.head != frame.pc() || Some(&found.exit) != frame.code.pcs.get(at + found.length) {
            return None;
        }
        let word = |local: u16| match frame.locals.get(usize::from(local))? {
            Some(Val::I(word) | Val::J(word)) => Some(word.clone()),
            _ => None,
        };
        let (a, b, third) = (word(found.a)?, word(found.b)?, word(found.third));
        let common = match self.common_of(path, &a, &b) {
            Ok(common) => common?,
            Err(stop) => return Some(Err(stop)),
        };
        self.hold(&path.cond, "a common divisor", &[&common, &a, &b], |v| i128::from(v[0]) == gcd(v[1].into(), v[2].into()));
        let zero = self.b.constant(0, a.len());
        // Where the second number is zero from the start no step is made, and the third local is what it was.
        let last = if found.ends_as_divisor { &common } else { &zero };
        let none = self.b.is_zero(&b);
        let third = third.filter(|before| before.len() == last.len()).map(|before| self.b.ite_bits(none, &before, last));
        let wrap = |word: Bits| if word.len() == 64 { Val::J(word) } else { Val::I(word) };
        let frame = path.frames.last_mut()?;
        for (local, word) in [(found.a, Some(common)), (found.b, Some(zero)), (found.third, third)] {
            if let Some(word) = word {
                frame.locals[usize::from(local)] = Some(wrap(word));
            }
        }
        frame.at = at + found.length;
        self.common_divisors += 1;
        Some(Ok(None))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::classfile::CmpOp;

    #[test]
    fn the_divisors_are_all_that_divide() {
        for n in (1..=360).chain([1 << 31, 1_000_000_007, 45 << 8]) {
            let found = divisors(n).unwrap();
            assert!(found.windows(2).all(|w| w[0] < w[1]) && found.iter().all(|d| n % d == 0), "{n}");
            if n <= 360 {
                assert_eq!(found.len(), (1..=n).filter(|d| n % d == 0).count(), "{n}");
            }
        }
        assert_eq!(divisors(1 << 31).unwrap().len(), 32);
        assert_eq!(divisors(1_000_000_007).unwrap(), [1, 1_000_000_007]);
        assert!(divisors(45 << 10).is_none() && divisors(i64::MAX).is_none(), "too many, or too far to look");
    }

    /// The step in either order, for ints and longs. Every other loop is left alone: one with the numbers the wrong way round,
    /// one that keeps something else, one that does more.
    #[test]
    fn a_loop_is_known_by_what_a_step_does() {
        use Insn::*;
        let (rem, int) = (Arith(ArithOp::Rem, Kind::Int), Kind::Int);
        let step = |body: &[Insn]| [&[Load(int, 1), If(Cond::Eq, 15)], body, &[Goto(0), Load(int, 0)]].concat();
        let first = [Load(int, 0), Load(int, 1), rem.clone(), Store(int, 2), Load(int, 1), Store(int, 0), Load(int, 2), Store(int, 1)];
        let second = [Load(int, 1), Store(int, 2), Load(int, 0), Load(int, 1), rem.clone(), Store(int, 1), Load(int, 2), Store(int, 0)];
        for (body, ends_as_divisor) in [(&first, false), (&second, true)] {
            let found = by_remainders(&step(body)).unwrap();
            assert_eq!(found, ByRemainders { a: 0, b: 1, third: 2, ends_as_divisor, length: 11, exit: 15, head: 0 });
        }
        let long = Kind::Long;
        let longs = [Load(long, 2), LConst(0), Cmp(CmpOp { kind: long, nan: 0 }), If(Cond::Eq, 19), Load(long, 0), Load(long, 2), Arith(ArithOp::Rem, long),
            Store(long, 4), Load(long, 2), Store(long, 0), Load(long, 4), Store(long, 2), Goto(0)];
        assert_eq!(by_remainders(&longs).unwrap().length, 13);
        let mut turned = first.clone();
        turned.swap(0, 1);
        let mut product = first.clone();
        product[2] = Arith(ArithOp::Mul, int);
        // Its second number is the first one again.
        let mut endless = first.clone();
        endless[6] = Load(int, 0);
        let kept = [Load(int, 0), Store(int, 2), Load(int, 0), Load(int, 1), rem.clone(), Load(int, 1), Store(int, 0), Store(int, 1)];
        let more = [&first[..], &[Load(int, 1), Store(int, 3)]].concat();
        let halved = [Load(int, 0), Load(int, 1), rem, Store(int, 1)];
        for other in [&turned[..], &product, &endless, &kept, &more, &halved] {
            assert_eq!(by_remainders(&step(other)), None, "{other:?}");
        }
        assert_eq!(by_remainders(&step(&first)[..10]), None, "cut short");
    }
}
