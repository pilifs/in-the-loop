//! Division of a sum by a constant: `(d * u + s) / d` is `u` and what is left of `s`. So `(seconds * 1000 + millis) / 1000`
//! is `seconds`, without a divider, and a year of `400 * cycles + y` divided by four is `100 * cycles + y / 4`.
//! A sum may count in units: an hour of `1000 * seconds + millis` is one of `seconds`, whatever the milliseconds are, as
//! long as they are fewer than a thousand. A few thousand more or less go to the seconds first ([`in_units`]). Where the
//! code has divided by the unit before, the division goes on from that quotient ([`in_steps`]).
//!
//! The identity is one of whole numbers. It holds for a word only while the sum does not wrap, which the path has to
//! prove where the words' own limits do not ([`counted`]), and it holds as written for a quotient rounded down.
//! The JVM rounds toward zero, so the sign of the dividend decides which of the two is taken ([`divided`]). A sum with
//! no multiple of the divisor in it is divided as before.

use std::collections::HashMap;

use super::bits::{gcd, Bits, Blaster, Lit, Source, TRUE};
use super::sums::{wrap, Note, Sum};
use super::{Engine, Path, Stop};

/// An input is worth writing as cycles where the path leaves it at least this many values, more than are tried one by one
/// ([`super::bits`]' trials of a claim about few inputs).
const MANY: i128 = 4096;
/// The most values that a number of units carried over from the rest of a sum can have.
const CARRIED: i128 = 32;
/// The most that some times the rest of a word can count up to in [`of_multiple`].
const REST: i128 = 1024;
/// How many divisions of the program are noted.
const DIVIDENDS: usize = 256;
/// The most values of a divisor that are divided by one by one.
const DIVISORS: i128 = 16;

/// The numbers that are divided by circuits of their own: for the words of a sum and a divisor the constant of the first sum of these
/// words that was. Others of them are divided by that ([`beside`]).
pub(super) type Divided = HashMap<(Vec<(u32, i128)>, i64), i128>;

/// The circuits, and what is known of every input they are built for.
trait Known {
    fn b(&mut self) -> &mut Blaster;
    /// Whether every one of those inputs makes `c` true. No answer at little cost is no.
    fn always(&mut self, c: Lit) -> Result<bool, Stop>;
    /// What is said of a literal in so many words.
    fn said(&self, c: Lit) -> Option<bool>;
    /// The least and the greatest value of each word among those inputs, as far as is known without a search.
    fn limits(&mut self, words: &[Bits]) -> Vec<(i128, i128)>;
    /// Which numbers are divided already.
    fn divided(&mut self) -> &mut Divided;
    /// Why to start again with an input as cycles of a size, where what comes from it counts from `zero`.
    fn as_cycles(&self, of: Source, size: i64, zero: i128) -> Option<Stop>;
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

    fn said(&self, c: Lit) -> Option<bool> {
        said_by(&self.path.cond, c)
    }

    fn limits(&mut self, words: &[Bits]) -> Vec<(i128, i128)> {
        let bounds = self.engine.b.bounds(&self.path.cond);
        words.iter().map(|word| self.engine.b.limits_under(&bounds, word)).collect()
    }

    fn divided(&mut self) -> &mut Divided {
        &mut self.engine.divided
    }

    fn as_cycles(&self, of: Source, size: i64, zero: i128) -> Option<Stop> {
        self.engine.again_with_cycles(of, size, zero)
    }
}

/// Whether some conditions say a literal, or its opposite, as they stand.
fn said_by(conditions: &[Lit], c: Lit) -> Option<bool> {
    if c == TRUE || conditions.contains(&c) {
        return Some(true);
    }
    (c == -TRUE || conditions.contains(&-c)).then_some(false)
}

impl Engine<'_> {
    /// Quotient and remainder of `x` by `d`, which is not zero, as `idiv` and `irem` give them.
    pub(super) fn divided_by(&mut self, path: &mut Path, x: &Bits, d: i64) -> Result<(Bits, Bits), Stop> {
        self.note_divided(x, d);
        let mut on = OnPath { engine: self, path };
        let known = divided(&mut on, x, d)?;
        on.engine.quotients += u64::from(known.is_some());
        Ok(known.unwrap_or_else(|| alone(&mut on, x, d)))
    }

    /// Notes what the program divides, unless that is much already.
    fn note_divided(&mut self, x: &Bits, d: i64) {
        if self.dividends.len() < DIVIDENDS && !self.dividends.iter().any(|(of, by)| (of, *by) == (x, d)) {
            self.dividends.push((x.clone(), d));
        }
    }

    /// The same by a divisor that the path leaves only a few values, such as the common divisor of a small number and any
    /// other. Its value may be zero as well, which throws.
    pub(super) fn divided_by_few(&mut self, path: &mut Path, x: &Bits, y: &Bits) -> Result<Option<(Bits, Bits)>, Stop> {
        // Not in the attempt that covers the loops from their entry ([`crate::attempts`]), which proof-01's checker never made: there
        // the code past a loop's entry runs on states of every iteration, and a division for each value that the divisor can have
        // is several times the operations, each pair of which the solver has to be told about. A hash with a key of up to eight
        // bytes (`loops.Rounds#digest`) took over 200 seconds this way where either checker alone takes under 15. Every other
        // attempt divides as before.
        if matches!(self.past, super::Past::FromEntry(_)) {
            return Ok(None);
        }
        let values = match self.one_of.get(y) {
            Some(values) => values.clone(),
            None => {
                if self.b.takes_terms() {
                    return Ok(None);
                }
                let bounds = self.b.bounds(&path.cond);
                let (low, high) = self.b.limits_under(&bounds, y);
                // Its range may hold more than it can be, as that of a common divisor times a power of two.
                let each = if high - low < DIVISORS { Some((low as i64..=high as i64).collect()) } else { self.few_values(path, y, |_| true)? };
                let Some(each) = each else { return Ok(None) };
                each.into_iter().filter(|&d| d != 0).map(|d| (self.b.eq(y, &self.b.constant(d, y.len())), d)).collect()
            }
        };
        // The path may have decided some of them by now.
        let mut open = Vec::new();
        values.into_iter().for_each(|(holds, d)| pick(&mut open, said_by(&path.cond, holds), holds, d));
        let Some(made) = by_each(&mut OnPath { engine: self, path }, x, y, &open)? else { return Ok(None) };
        let parts = (made.quotient.clone(), made.left.clone());
        self.by_few.insert((made.quotient.clone(), y.clone()), made);
        Ok(Some(parts))
    }

    /// Such a quotient times its divisor, where the path shows that this has one of those values.
    pub(super) fn multiplied_back(&mut self, path: &mut Path, a: &Bits, b: &Bits) -> Result<Option<Bits>, Stop> {
        let made = [(a, b), (b, a)].into_iter().find_map(|(q, d)| self.by_few.get(&(q.clone(), d.clone())));
        match made.cloned() {
            Some(made) => back(&mut OnPath { engine: self, path }, &made),
            None => Ok(None),
        }
    }

    /// The largest of some numbers that divides `x`: divisors of the last of them from one up, so that one of them does.
    pub(super) fn largest_dividing(&mut self, path: &mut Path, x: &Bits, divisors: &[i64]) -> Result<Bits, Stop> {
        let (found, values) = largest(&mut OnPath { engine: self, path }, x, divisors)?;
        self.one_of.insert(found.clone(), values);
        Ok(found)
    }

    /// The same for `Math.floorDiv` and `Math.floorMod`.
    pub(super) fn floor_of_sum(&mut self, path: &mut Path, x: &Bits, d: i64) -> Result<Option<(Bits, Bits)>, Stop> {
        self.note_divided(x, d);
        let known = divided_down(&mut OnPath { engine: self, path }, x, d, false)?;
        self.quotients += u64::from(known.is_some());
        Ok(known)
    }
}

impl Engine<'_> {
    /// What is noted of divisors for every path ([`Engine::hold_notes`]).
    pub(super) fn notes_of_divisors(&self) -> Vec<Note> {
        let back = self.by_few.iter().map(|((quotient, divisor), made)| {
            let (words, width) = (vec![quotient.clone(), divisor.clone(), made.dividend.clone(), made.left.clone(), vec![made.any]], quotient.len());
            Note::new("a quotient times its divisor", words, move |v| v[4] == 0 || wrap(i128::from(v[0]) * i128::from(v[1]) - i128::from(v[2]) + i128::from(v[3]), width) == 0)
        });
        let picked = self.one_of.iter().map(|(found, values)| {
            let (holds, numbers): (Vec<Bits>, Vec<i64>) = values.iter().map(|&(holds, number)| (vec![holds], number)).unzip();
            Note::new("one of some divisors", [vec![found.clone()], holds].concat(), move |v| {
                numbers.iter().zip(&v[1..]).rfind(|(_, &holds)| holds != 0).is_none_or(|(&number, _)| number == v[0])
            })
        });
        back.chain(picked).collect()
    }
}

/// The numbers that a word can be, each with a literal: it is the last whose literal holds, and the first where none does.
pub(super) type Picked = Vec<(Lit, i64)>;

/// Adds a number after these, unless it is known not to be picked. Where it is known to hold, none before it is.
fn pick(from: &mut Picked, said: Option<bool>, holds: Lit, d: i64) {
    match said {
        Some(true) => *from = vec![(TRUE, d)],
        Some(false) => {}
        None => from.push((holds, d)),
    }
}

/// The quotient of a dividend by a divisor of a few values and what is left, and the literal that it has one of those.
#[derive(Clone)]
pub(super) struct ByFew {
    dividend: Bits,
    quotient: Bits,
    left: Bits,
    any: Lit,
}

/// The choice between the divisions by each of the numbers that `y` can be, none of them zero. By another it says nothing.
fn by_each(on: &mut impl Known, x: &Bits, y: &Bits, values: &[(Lit, i64)]) -> Result<Option<ByFew>, Stop> {
    let mut made: Option<ByFew> = None;
    for &(picked, d) in values {
        let (quotient, left) = divide(on, x, d)?;
        let b = on.b();
        let this = b.eq(y, &b.constant(d, y.len()));
        made = Some(match made {
            None => ByFew { dividend: x.clone(), quotient, left, any: this },
            Some(other) => {
                let (quotient, left) = (b.ite_bits(picked, &quotient, &other.quotient), b.ite_bits(picked, &left, &other.left));
                ByFew { quotient, left, any: b.or(other.any, this), ..other }
            }
        });
    }
    Ok(made)
}

/// The quotient times the divisor, which is the dividend less what is left wherever the divisor has one of the values.
fn back(on: &mut impl Known, made: &ByFew) -> Result<Option<Bits>, Stop> {
    Ok(if on.always(made.any)? { Some(on.b().sub(&made.dividend, &made.left)) } else { None })
}

/// The largest of some numbers that divides `x`, and those that it can be. They go up from one, which always does.
fn largest(on: &mut impl Known, x: &Bits, divisors: &[i64]) -> Result<(Bits, Picked), Stop> {
    let (mut values, mut never) = (vec![(TRUE, 1)], Vec::new());
    for &d in divisors.iter().filter(|&&d| d > 1) {
        // What does not divide it has no multiple that does.
        if never.iter().any(|n| d % n == 0) {
            continue;
        }
        let (_, left) = divide(on, x, d)?;
        let divides = on.b().is_zero(&left);
        let said = on.said(divides);
        never.extend((said == Some(false)).then_some(d));
        pick(&mut values, said, divides, d);
    }
    let b = on.b();
    let mut found = b.constant(values[0].1, x.len());
    for &(divides, d) in &values[1..] {
        found = b.ite_bits(divides, &b.constant(d, x.len()), &found);
    }
    Ok((found, values))
}

/// A division that nothing is known of.
fn alone(on: &mut impl Known, x: &Bits, d: i64) -> (Bits, Bits) {
    if d > 1 && !on.b().takes_terms() {
        let sum = on.b().sum_of(x);
        on.divided().entry((sum.terms().to_vec(), d)).or_insert(sum.constant());
    }
    let b = on.b();
    let d = b.constant(d, x.len());
    b.sdivrem_lazy(x, &d)
}

/// Quotient and remainder of `x` by `d`, rounded toward zero, whether anything is known of them or not.
fn divide(on: &mut impl Known, x: &Bits, d: i64) -> Result<(Bits, Bits), Stop> {
    Ok(match divided(on, x, d)? {
        Some(known) => known,
        None => alone(on, x, d),
    })
}

/// Quotient and remainder of `x` by `d`, rounded toward zero, where something is known of them.
fn divided(on: &mut impl Known, x: &Bits, d: i64) -> Result<Option<(Bits, Bits)>, Stop> {
    if d < 0 && d > i64::MIN >> (64 - x.len()) {
        // The division by its size, with the other sign on the quotient. The least number has no size.
        let (quotient, remainder) = divide(on, x, -d)?;
        return Ok(Some((on.b().neg(&quotient), remainder)));
    }
    if d > 1 {
        if let Some((c, y)) = on.b().turned(x) {
            let (quotient, remainder) = divide(on, &y, d)?;
            return Ok(Some(on.b().sign_back(x, (c, &y), d, (&quotient, &remainder))));
        }
    }
    if let Some(known) = in_steps(on, x, d)? {
        return Ok(Some(known));
    }
    if let Some(known) = of_multiple(on, x, d)? {
        return Ok(Some(known));
    }
    let Some((down, left)) = divided_down(on, x, d, true)? else { return Ok(None) };
    let (more, remainder) = toward_zero(on, x, &down, &left, d)?;
    Ok(Some((on.b().add(&down, &more), remainder)))
}

/// How much more than `down` the quotient rounded toward zero is, one or nothing, and the remainder that goes with it in place
/// of `left`.
fn toward_zero(on: &mut impl Known, x: &Bits, down: &Bits, left: &Bits, by: i64) -> Result<(Bits, Bits), Stop> {
    let width = x.len();
    // The sum has the sign of its quotient rounded down. The size of either may settle it, or that nothing is left.
    let sizes = on.limits(&[x.clone(), down.clone()]);
    let exact = on.b().is_zero(left);
    let (above, below) = (sizes[0].0 >= 0 || sizes[1].0 >= 0, sizes[0].1 <= 0 || sizes[1].1 < 0);
    let zero = on.b().constant(0, width);
    let negative = on.b().slt(down, &zero);
    if above || on.always(exact)? || !below && on.always(-negative)? {
        return Ok((zero, left.clone()));
    }
    // One more than rounded down where a dividend that is not positive leaves something.
    let always = below || on.always(negative)?;
    let b = on.b();
    let up = if always { -exact } else { b.and(negative, -exact) };
    let one = b.zext(&vec![up], width);
    let divisor = b.constant(by, width);
    let back = b.mul(&one, &divisor);
    let remainder = b.sub(left, &back);
    // On a path that does not know what is left to be less than the divisor, a whole one may be left, and one less is zero.
    let (low, high) = b.limits(left);
    if low >= 0 && high < by.into() {
        b.zero_where(&remainder, left);
    }
    Ok((one, remainder))
}

/// The same in two steps, where the code has the first quotient already: the whole days in some seconds, of which a claim
/// wants the weeks. Rounded toward zero, both ways have one quotient. Rounded down a quotient is one of [`divided_down`]'s.
fn in_steps(on: &mut impl Known, x: &Bits, by: i64) -> Result<Option<(Bits, Bits)>, Stop> {
    let width = x.len();
    if by <= 1 || i128::from(by) >= 1 << (width - 1) || on.b().takes_terms() || on.limits(std::slice::from_ref(x))[0].0 >= 0 {
        return Ok(None);
    }
    let sum = on.b().sum_of(x);
    let Some((unit, many, few)) = in_units(on, &sum, by.into(), width)?.filter(|(unit, ..)| *unit < by) else { return Ok(None) };
    let (more, left) = toward_zero(on, x, &many, &few, unit)?;
    let Some(first) = on.b().known_sum(&many, &more).filter(|first| *first != many) else { return Ok(None) };
    let (quotient, rest) = divide(on, &first, by / unit)?;
    let b = on.b();
    let unit = b.constant(unit, width);
    let rest = b.mul(&rest, &unit);
    Ok(Some((quotient, b.add(&rest, &left))))
}

/// The same for a multiple of another word, `k * y`: as often as that is in the quotient of `y`, and what is in as many times
/// the rest of that, which is a small number. So whatever multiples of one word are divided by a number, it is divided once.
fn of_multiple(on: &mut impl Known, x: &Bits, by: i64) -> Result<Option<(Bits, Bits)>, Stop> {
    let (width, d) = (x.len(), i128::from(by));
    if by <= 1 || by & (by - 1) == 0 || on.b().takes_terms() {
        return Ok(None);
    }
    let sum = on.b().sum_of(x);
    let [(id, k)] = *sum.terms() else { return Ok(None) };
    let (often, more) = (k / d, k % d);
    if k == 1 || more == 0 || more.abs() * d > REST || sum.constant() != 0 || !on.b().counts(x, &sum, &[]) {
        return Ok(None);
    }
    let y = on.b().word_of(id);
    let (low, high) = on.b().limits(&y);
    if y.len() != width || high - low < REST {
        return Ok(None);
    }
    let (whole, left) = divide(on, &y, by)?;
    let b = on.b();
    let [often, more] = [often, more].map(|k| b.constant(k as i64, width));
    // All of it has the sign of `x`, so that each part rounded toward zero is the whole rounded so.
    let rest = b.mul(&left, &more);
    let (last, remainder) = alone(on, &rest, by);
    let b = on.b();
    let (counted, times) = (b.mul(&y, &often), b.mul(&whole, &more));
    let quotient = b.add(&counted, &times);
    Ok(Some((b.add(&quotient, &last), remainder)))
}

/// `floor(x / d)` and what is left, from zero to `d` less one, for `d` above one. Only for a sum with multiples of `d` or of
/// a part of it, if `parts`: truncating is simpler where there are none.
fn divided_down(on: &mut impl Known, x: &Bits, d: i64, parts: bool) -> Result<Option<(Bits, Bits)>, Stop> {
    let width = x.len();
    let (by, end) = (i128::from(d), 1i128 << (width - 1));
    if by <= 1 || by >= end || on.b().takes_terms() {
        return Ok(None);
    }
    let sum = on.b().sum_of(x);
    let (mut whole, mut rest) = sum.split(by);
    if let Some((unit, many, few)) = in_units(on, &sum, by, width)? {
        if unit == d {
            return Ok(Some((many, few)));
        }
        if let Some((quotient, left)) = divided_down(on, &many, d / unit, false)? {
            let b = on.b();
            let unit = b.constant(unit, width);
            let left = b.mul(&left, &unit);
            return Ok(Some((quotient, b.add(&left, &few))));
        }
    }
    if let Some(again) = cycles_in(on, x, &sum, &rest, by) {
        return Err(again);
    }
    let first = on.divided().get(&(rest.terms().to_vec(), d)).copied();
    if parts && whole.terms().is_empty() && first.is_none_or(|first| first == sum.constant()) {
        return Ok(None);
    }
    let mut proved = Vec::new();
    if !on.b().counts(x, &sum, &[&whole, &rest]) {
        proved = match counted(on, &sum, width)? {
            Some(limits) => limits,
            None => return Ok(None),
        };
        // That the sum does not wrap says nothing of what is left of it, whose constant was made positive. Where there is no
        // room for that, it stays negative, or as it was if no word was taken off.
        let (more, less) = (whole.and(1), rest.and(-by));
        let fits = |part: &Sum| part.span(&proved).is_some_and(|(low, high)| low >= -end && high < end);
        if !fits(&rest) {
            if whole.terms().is_empty() {
                (whole, rest) = (Sum::of_constant(0), sum);
            } else if fits(&less) {
                (whole, rest) = (more, less);
            } else {
                let fits = on.b().sum_fits(&rest, width);
                if !on.always(fits)? {
                    return Ok(None);
                }
            }
        }
    }
    if let Some((quotient, left)) = first.map(|first| beside(on, &rest, first, d, width)).transpose()?.flatten() {
        let b = on.b();
        let whole = b.weigh(&whole, width);
        return Ok(Some((b.add(&whole, &quotient), left)));
    }
    // What is left is made positive by whole divisors, as many as its least value needs on any path, so that the same
    // sum leaves the same word on all of them. A word with next to no limits is asked for its sign first.
    let part = on.b().weigh(&rest, width);
    let (least, most) = on.limits(std::slice::from_ref(&part))[0];
    if least.div_euclid(by) == most.div_euclid(by) {
        // As many whole divisors for every input.
        let down = least.div_euclid(by);
        let b = on.b();
        let (whole, down, back) = (b.weigh(&whole, width), b.constant(down as i64, width), b.constant((down * by) as i64, width));
        return Ok(Some((b.add(&whole, &down), b.sub(&part, &back))));
    }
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
        (low, high) = rest.span(&proved).unwrap_or((low, high));
    }
    if high + needs(low) * by >= end {
        // No room for a whole divisor more. Truncated, it is one more than rounded down where it leaves less than nothing.
        let (quotient, left) = alone(on, &part, d);
        let b = on.b();
        let (quotient, left) = one_less_below(b, &quotient, &left, d);
        let whole = b.weigh(&whole, width);
        return Ok(Some((b.add(&whole, &quotient), left)));
    }
    let (b, up) = (on.b(), needs(low));
    let (moved, up) = (b.constant((up * by) as i64, width), b.constant(up as i64, width));
    let part = b.add(&part, &moved);
    let (quotient, left) = alone(on, &part, d);
    let b = on.b();
    let whole = b.weigh(&whole, width);
    let quotient = b.add(&whole, &quotient);
    Ok(Some((b.sub(&quotient, &up), left)))
}

/// The same for a sum whose words are divided by `d` already, with the constant `first`: a year beside the next one. What the two
/// constants are apart is some whole divisors and a part of one. That goes to what the first one left, and makes one more or
/// less there, or none. `None` where the first one may wrap.
fn beside(on: &mut impl Known, sum: &Sum, first: i128, d: i64, width: usize) -> Result<Option<(Bits, Bits)>, Stop> {
    let (by, end, apart) = (i128::from(d), 1i128 << (width - 1), sum.constant() - first);
    let first = sum.and(-apart);
    let Some((low, _)) = range(on, &first).filter(|&(low, high)| 2 * by <= end && low >= -end && high < end) else { return Ok(None) };
    let first = on.b().weigh(&first, width);
    let below = on.b().negative(&first);
    let above = low >= 0 || on.always(-below)?;
    let (mut quotient, mut left) = alone(on, &first, d);
    let b = on.b();
    if !above {
        (quotient, left) = one_less_below(b, &quotient, &left, d);
    }
    let (mut whole, mut part) = (apart.div_euclid(by), apart.rem_euclid(by));
    if 2 * part > by {
        (whole, part) = (whole + 1, part - by);
    }
    let [whole, more, divisor] = [whole, part, by].map(|n| b.constant(n as i64, width));
    (quotient, left) = (b.add(&quotient, &whole), b.add(&left, &more));
    if part < 0 {
        (quotient, left) = one_less_below(b, &quotient, &left, d);
    } else if part > 0 {
        let over = b.sle(&divisor, &left);
        let one = b.zext(&vec![over], width);
        let back = b.mul(&one, &divisor);
        (quotient, left) = (b.add(&quotient, &one), b.sub(&left, &back));
    }
    Ok(Some((quotient, left)))
}

/// A quotient by `d` and what is left, where that may be less than nothing: one less then, and `d` more left.
fn one_less_below(b: &mut Blaster, quotient: &Bits, left: &Bits, d: i64) -> (Bits, Bits) {
    let less = b.negative(left);
    let less = b.zext(&vec![less], left.len());
    let divisor = b.constant(d, left.len());
    let back = b.mul(&less, &divisor);
    (b.sub(quotient, &less), b.add(left, &back))
}

/// A sum as `unit * many + few`, where the divisor is a multiple of `unit`, and `few` is never negative and less than it, for
/// the largest such unit that one of the terms has. The quotient by the divisor is that of `many` by as many units as the
/// divisor has. It is one of whole numbers, so `many` must be too small for its units to wrap. Where what is left of the sum is
/// a few units more or less, these go to `many`: the seconds between two zones are a day at most.
fn in_units(on: &mut impl Known, sum: &Sum, by: i128, width: usize) -> Result<Option<(i64, Bits, Bits)>, Stop> {
    let end = 1i128 << (width - 1);
    let mut units: Vec<i128> = sum.terms().iter().map(|t| gcd(t.1.abs(), by)).filter(|&unit| unit > 1).collect();
    units.sort_unstable();
    units.dedup();
    for unit in units.into_iter().rev() {
        let (many, few) = sum.split(unit);
        let Some((low, high)) = range(on, &few) else { continue };
        let (first, last) = (low.div_euclid(unit), high.div_euclid(unit));
        let carried = (first, last) != (0, 0);
        // By the divisor itself this is no less work than the division.
        if carried && (unit == by || last - first >= CARRIED) {
            continue;
        }
        let (mut many, mut few) = (on.b().weigh(&many, width), on.b().weigh(&few, width));
        if carried {
            // This takes it only where it does not wrap.
            let Some((more, left)) = divided_down(on, &few, unit as i64, false)? else { continue };
            (many, few) = (on.b().add(&many, &more), left);
        }
        let (low, high) = on.limits(std::slice::from_ref(&many))[0];
        if unit * low >= -end && unit * high + unit <= end {
            return Ok(Some((unit as i64, many, few)));
        }
    }
    Ok(None)
}

/// The least and the greatest value of a sum over the integers, as far as is known of its words.
fn range(on: &mut impl Known, sum: &Sum) -> Option<(i128, i128)> {
    let words: Vec<Bits> = sum.terms().iter().map(|&(id, _)| on.b().word_of(id)).collect();
    let limits: Vec<_> = sum.terms().iter().map(|t| t.0).zip(on.limits(&words)).collect();
    sum.span(&limits)
}

/// Why to start again: a wide input counts more than once in what is left of the sum, `400 * day + 591` by 146,097 for one, so
/// that its own quotient by the divisor says nothing of the sum's. That needs a sum that is known not to wrap. A power of two
/// divides by the bits.
fn cycles_in(on: &mut impl Known, x: &Bits, sum: &Sum, rest: &Sum, by: i128) -> Option<Stop> {
    let end = 1i128 << (x.len() - 1);
    // What is left of a division is a small number, whatever it is the sum of.
    let (low, high) = on.limits(std::slice::from_ref(x))[0];
    if high - low < MANY {
        return None;
    }
    rest.terms().iter().find_map(|&(id, k)| {
        let word = on.b().word_of(id);
        let (low, high) = on.limits(std::slice::from_ref(&word))[0];
        if k.abs() == 1 || by & (by - 1) == 0 || high - low < MANY {
            return None;
        }
        let of = on.b().source(&word)?;
        // The input itself may be narrower than what is computed from it is known to be, as a zone's offset is.
        let (low, high) = on.limits(std::slice::from_ref(&of.input))[0];
        if of.units.iter().fold(high - low, |values, unit| values / i128::from(unit.size)) < MANY {
            return None;
        }
        range(on, sum).filter(|&(low, high)| low >= -end && high < end)?;
        // The position counts from where the program has its zero, if it adds that to the input before it multiplies.
        let zero = match on.b().multiplied(x) {
            Some((_, of)) if of.terms().iter().any(|&(other, times)| other == id && times == 1) => of.constant(),
            _ => rest.constant().div_euclid(k),
        };
        on.as_cycles(of, i64::try_from(by / gcd(k.abs(), by)).ok()?, zero)
    })
}

/// What each word of a sum can be, where the sum's own word has its value over the integers, and so has each part of
/// it. A word that may be too large by its own limits has a share of what the others leave, and is asked for that first.
/// Where the shares are too small, the sum is asked for as a whole.
fn counted(on: &mut impl Known, sum: &Sum, width: usize) -> Result<Option<Vec<(u32, (i128, i128))>>, Stop> {
    let end = 1i128 << (width - 1);
    let words: Vec<Bits> = sum.terms().iter().map(|&(id, _)| on.b().word_of(id)).collect();
    let every = on.limits(&words);
    let by_word: Vec<_> = sum.terms().iter().map(|t| t.0).zip(every.iter().copied()).collect();
    if sum.span(&by_word).is_some_and(|(low, high)| low >= -end && high < end) {
        return Ok(Some(by_word));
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
    // The constant alone may leave no room, however small the words are.
    let mut shared = room >= 0;
    for (id, word, k) in &large {
        let most = room / (large.len() as i128 * k.abs());
        let places = if most < 2 { 0 } else { most.ilog2() as usize };
        let within = on.b().within(word, places);
        shared = shared && places > 0 && on.always(within)?;
        if !shared {
            break;
        }
        if let Some((_, (low, high))) = found.iter_mut().find(|f| f.0 == *id) {
            (*low, *high) = ((*low).max(-1 << places), (*high).min((1 << places) - 1));
        }
    }
    if !shared {
        let fits = on.b().sum_fits(sum, width);
        shared = on.always(fits)?;
    }
    Ok(shared.then_some(found))
}

#[cfg(test)]
mod tests {
    use super::super::bits::Shape;
    use super::*;

    /// Every value of the inputs that makes the guard true.
    struct Every {
        b: Blaster,
        guard: Vec<Lit>,
        divided: Divided,
    }

    impl Every {
        fn of(b: Blaster, guard: Vec<Lit>) -> Every {
            Every { b, guard, divided: Divided::new() }
        }
    }

    impl Known for Every {
        fn b(&mut self) -> &mut Blaster {
            &mut self.b
        }

        fn said(&self, c: Lit) -> Option<bool> {
            said_by(&self.guard, c)
        }

        fn limits(&mut self, words: &[Bits]) -> Vec<(i128, i128)> {
            let bounds = self.b.bounds(&self.guard);
            words.iter().map(|word| self.b.limits_under(&bounds, word)).collect()
        }

        fn divided(&mut self) -> &mut Divided {
            &mut self.divided
        }

        fn as_cycles(&self, _: Source, _: i64, _: i128) -> Option<Stop> {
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

    /// `k * u + l * v + c` for every byte `u` that has `places` and every `v` that has three, which their circuits say or
    /// only the guard.
    fn weighed([k, l, c]: [i64; 3], places: usize, by_circuit: bool) -> (Every, Bits) {
        let mut b = Blaster::new();
        let [u, v] = [places, 3].map(|places| {
            let word = b.fresh(if by_circuit { places + 1 } else { 8 });
            b.sext(&word, 8)
        });
        let guard = vec![b.within(&u, places), b.within(&v, 3)];
        let [k, l, c] = [k, l, c].map(|n| b.constant(n, 8));
        let (u, v) = (b.mul(&u, &k), b.mul(&v, &l));
        let sum = b.add(&u, &v);
        let x = b.add(&sum, &c);
        (Every::of(b, guard), x)
    }

    /// On every pair of bytes the rule gives what the divider gives, for weights and divisors of either sign, rounded
    /// either way. Where the sum can wrap it gives nothing, as there it would be wrong. Rounded down it is also taken where
    /// nothing in the sum is a multiple of the divisor. Some sums count in a unit that is a part of the divisor, with more
    /// or less than one unit left over. Some were divided by a part of the divisor before.
    #[test]
    fn a_divided_sum_is_what_the_divider_gives_on_every_input() {
        let (mut taken, mut down, mut refused, mut counted) = (0, 0, 0, 0);
        for weights in [[10, 1, 0], [10, -3, 7], [-20, 1, 9], [4, 2, -5], [-12, 1, 3], [16, 5, -20], [1, -1, 0], [1, 0, 0], [4, 6, 1], [-12, 4, 3],
            [1, 0, 127], [1, 0, -128], [-1, 0, -127], [10, 0, 120], [1, 1, 124]] {
            for d in [2, 3, 4, 5, 8, 10, 16, -4, -10, -128] {
                for (places, by_circuit) in [(1, true), (1, false), (2, true), (7, true)] {
                    let (mut on, x) = weighed(weights, places, by_circuit);
                    let at = format!("{weights:?} by {d}, {places} places, {by_circuit}");
                    let by = on.b.constant(d, 8);
                    let (real, real_left) = on.b.sdivrem(&x, &by);
                    if places == 2 {
                        divided(&mut on, &x, 4).unwrap();
                    }
                    let sum = on.b.sum_of(&x);
                    counted += u32::from(d > 0 && in_units(&mut on, &sum, d.into(), 8).unwrap().is_some_and(|(unit, ..)| unit < d));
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
        assert!(taken > 40 && refused > 40 && down > 40 && counted > 40, "{taken} taken, {down} rounded down, {refused} refused, {counted} in units");
    }

    /// The same for a byte near either end of its range with another beside it. The sum fits, as its words say or only the guard,
    /// and what is left of it with a positive constant may not.
    #[test]
    fn a_sum_at_the_end_of_the_range_is_what_the_divider_gives() {
        let (mut taken, mut down) = (0, 0);
        for (low, high) in [(120, 127), (-128, -120), (90, 127), (-128, -90), (-128, 127)] {
            for (k, c) in [(0, -4), (0, 3), (0, -40), (20, -7), (-20, 5), (-30, 0), (6, -1)] {
                for d in [3, 10, 20, 50, 100, -30] {
                    let mut b = Blaster::new();
                    let (u, v) = (b.fresh(8), b.fresh(2));
                    let v = b.sext(&v, 8);
                    let [least, most, k, c, by] = [low, high, k, c, d].map(|n| b.constant(n, 8));
                    let part = b.mul(&v, &k);
                    let sum = b.add(&u, &part);
                    let x = b.add(&sum, &c);
                    let sum = b.sum_of(&x);
                    let guard = vec![b.sle(&least, &u), b.sle(&u, &most), b.sum_fits(&sum, 8)];
                    let mut on = Every::of(b, guard);
                    let at = format!("{low} to {high}, {sum:?} by {d}");
                    let (real, real_left) = on.b.sdivrem(&x, &by);
                    if let Some((quotient, left)) = divided_down(&mut on, &x, d, false).unwrap() {
                        down += 1;
                        let below = on.b.negative(&real_left);
                        let (floor, up) = (on.b.sub(&real, &on.b.zext(&vec![below], 8)), on.b.add(&real_left, &by));
                        let least = on.b.ite_bits(below, &up, &real_left);
                        let same = [on.b.eq(&quotient, &floor), on.b.eq(&left, &least)];
                        assert!(same.into_iter().all(|c| on.always(c).unwrap()), "{at}, rounded down");
                    }
                    if let Some((quotient, left)) = divided(&mut on, &x, d).unwrap() {
                        taken += 1;
                        let same = [on.b.eq(&quotient, &real), on.b.eq(&left, &real_left)];
                        assert!(same.into_iter().all(|c| on.always(c).unwrap()), "{at}");
                    }
                }
            }
        }
        assert!(taken > 20 && down > 100, "{taken} taken, {down} rounded down");
    }

    /// A number divided by four and then by eight has half of the first quotient as the second, toward zero from either side.
    /// The first division left as much as it may, less than four or down to minus three.
    #[test]
    fn a_division_goes_on_from_a_quotient_that_is_there() {
        for c in [0, -1, 3, -6] {
            let (mut on, x) = weighed([4, 1, c], 3, true);
            let (eighth, _) = divided(&mut on, &x, 8).unwrap().unwrap();
            let (first, _) = divided(&mut on, &x, 4).unwrap().unwrap();
            let (again, left) = divided(&mut on, &x, 8).unwrap().unwrap();
            let eight = on.b.constant(8, 8);
            let half = divide(&mut on, &first, 2).unwrap().0;
            assert!(again == half && again != eighth, "{c}");
            let (real, real_left) = on.b.sdivrem(&x, &eight);
            let same = [on.b.eq(&again, &real), on.b.eq(&left, &real_left), on.b.eq(&again, &eighth)];
            assert!(same.into_iter().all(|c| on.always(c).unwrap()), "{c}");
        }
    }

    /// Numbers a constant apart are divided once, whichever comes first and however each is rounded: next to each other, by a part of
    /// the divisor, by one or some of them, and on either side of zero. By the negative divisor it is the same division, and so it
    /// is of an input that is written as cycles. Where the first may wrap on the path the other is divided by itself.
    #[test]
    fn numbers_beside_each_other_are_divided_once() {
        let (mut once, mut apart) = (0, 0);
        for (d, cycled) in [(3, false), (7, false), (10, false), (16, false), (50, false), (100, false), (7, true)] {
            for (c, e) in [(0, -1), (-1, 0), (0, d - 1), (d - 1, 0), (d, 0), (0, d), (-4, 3), (-20, 20), (1, 2 * d + 2), (2, 2)] {
                for (low, high) in [(-128, 127), (1, 90), (-90, -1), (-40, 40), (30, 127)] {
                    for (down, up, by) in [(false, false, d), (false, false, -d), (false, true, d), (true, false, -d), (true, true, d)] {
                        let mut b = Blaster::new();
                        let shape = Shape { units: Vec::new(), size: 5, offset: 0 };
                        let (u, mut guard) = if cycled { b.cycled(8, &shape, (-128, 127)) } else { (b.fresh(8), Vec::new()) };
                        let words: Vec<Bits> = b.sum_of(&u).terms().iter().map(|&(id, _)| b.word_of(id)).collect();
                        assert_eq!(b.list(&guard, &words), Some(256), "every one is tried");
                        let [x, y] = [c, e].map(|n| b.add(&u, &b.constant(n, 8)));
                        for (word, low, high) in [(&u, low, high), (&y, -128 + e.max(0), 127 + e.min(0))] {
                            guard.extend([b.sle(&b.constant(low, 8), word), b.sle(word, &b.constant(high, 8))]);
                        }
                        let mut on = Every::of(b, guard.clone());
                        let mut taken = |word: &Bits, down: bool, by: i64| if down { divided_down(&mut on, word, by, false).unwrap() } else { Some(divide(&mut on, word, by).unwrap()) };
                        let (Some(_), Some((quotient, left))) = (taken(&x, down, d), taken(&y, up, by)) else { continue };
                        let at = format!("{c} by {d} and then {e} by {by} from {low} to {high}, {down} and {up}, in cycles: {cycled}");
                        // The limits of `u` show whether the first one wraps, and those of its cycles leave it four more on either
                        // side. By a power of two there is no division, and two of what a hundred leaves are too much for a byte.
                        let more = if cycled { 4 } else { 0 };
                        let fits = low + c - more >= -128 && high + c + more <= 127;
                        if fits && d != 16 && d < 64 {
                            assert_eq!(on.b.divisions().0, 1, "{at}: one division");
                            once += 1;
                        }
                        apart += u32::from(!fits);
                        let (real, real_left) = on.b.sdivrem(&y, &on.b.constant(by, 8));
                        let below = if up { on.b.negative(&real_left) } else { -TRUE };
                        let (one, more) = (on.b.zext(&vec![below], 8), on.b.constant(d, 8));
                        let (real, more) = (on.b.sub(&real, &one), on.b.add(&real_left, &more));
                        let real_left = on.b.ite_bits(below, &more, &real_left);
                        let same = [on.b.eq(&quotient, &real), on.b.eq(&left, &real_left)];
                        assert!(same.into_iter().all(|c| c == TRUE || on.b.tried(&[&guard[..], &[-c]].concat()) == Some(false)), "{at}");
                    }
                }
            }
        }
        assert!(once > 300 && apart > 100, "{once} once, {apart} apart");
    }

    /// The size of a sum is divided as the sum is, with its sign taken off, and that is one division. The least byte has no size
    /// and is divided as it stands.
    #[test]
    fn a_size_is_divided_as_the_number_is() {
        for (weights, places) in [([1, 0, 0], 7), ([1, 0, 0], 3), ([3, 1, -2], 4), ([-5, 2, 1], 3)] {
            for d in [2, 3, 5, 10, 100, -7, 127] {
                let (mut on, x) = weighed(weights, places, true);
                let size = on.b.abs(&x);
                let (quotient, left) = divided(&mut on, &size, d).unwrap().unwrap();
                let made = on.b.divisions().0;
                divide(&mut on, &x, d).unwrap();
                assert_eq!(on.b.divisions().0, made, "{weights:?} by {d}, {places} places: one division");
                let by = on.b.constant(d, 8);
                let (real, real_left) = on.b.sdivrem(&size, &by);
                let nothing = [&left, &real_left].map(|word| on.b.is_zero(word));
                let same = [on.b.eq(&quotient, &real), on.b.eq(&left, &real_left), -on.b.xor(nothing[0], nothing[1])];
                assert!(same.into_iter().all(|c| on.always(c).unwrap()), "{weights:?} by {d}, {places} places");
            }
        }
    }

    /// What one path knows of a sum is of no use to another. Here are `7 * u + v`, its size and `7 * w` more than that, each divided
    /// on a path where `v` is less than seven and on one where it is not, in either order. `v` can be negative, or it cannot, or
    /// it is what a division leaves of another word, and `u` the quotient of a third. Whatever is then noted of the words, one
    /// is what the other would find by itself.
    #[test]
    fn a_division_on_one_path_says_nothing_on_another() {
        for (order, d, kind) in [(false, 7), (true, 7), (false, 14), (true, -7), (true, 3)].into_iter().flat_map(|(order, d)| (0..3).map(move |kind| (order, d, kind))) {
            let mut b = Blaster::new();
            let [zero, seven, by] = [0, 7, d].map(|n| b.constant(n, 8));
            let [y, z, w] = [4, 5, 3].map(|places| b.fresh(places));
            let [one, other, w] = [&y, &z, &w].map(|word| b.sext(word, 8));
            b.draw(&[], &[one.clone(), other.clone(), w.clone()]);
            let (u, v) = match kind {
                0 => (one, other),
                1 => (one, b.zext(&z[..4].to_vec(), 8)),
                _ => {
                    let bits = b.constant(5, 8);
                    let [one, other] = [&one, &other].map(|word| b.mul(word, &bits));
                    (b.sdivrem_lazy(&one, &seven).0, b.sdivrem_lazy(&other, &seven).1)
                }
            };
            let (u, w) = (b.mul(&u, &seven), b.mul(&w, &seven));
            let x = b.add(&u, &v);
            let size = b.abs(&x);
            let more = b.add(&w, &size);
            let (positive, few) = (b.sle(&zero, &v), b.slt(&v, &seven));
            let mut paths = [vec![positive, few], vec![positive, -few]];
            if order {
                paths.reverse();
            }
            let words = [x, size, more].map(|word| (b.sdivrem(&word, &by), word));
            let mut on = Every::of(b, Vec::new());
            for path in paths {
                on.guard = path;
                for ((real, real_left), word) in &words {
                    let (quotient, left) = divide(&mut on, word, d).unwrap();
                    let nothing = [&left, real_left].map(|word| on.b.is_zero(word));
                    let same = [on.b.eq(&quotient, real), on.b.eq(&left, real_left), -on.b.xor(nothing[0], nothing[1])];
                    assert!(same.into_iter().all(|c| on.always(c).unwrap()), "by {d}, {order}, {kind}");
                }
            }
            assert_eq!(on.b.wrong_note(), None, "by {d}, {order}, {kind}");
        }
    }

    /// Some times a word is divided through the word's own division, at every one of its values, unless it can wrap, there is
    /// more in it, or what is left would count up to too much.
    #[test]
    fn a_multiple_is_divided_through_the_word_it_is_of() {
        let mut taken = Vec::new();
        for (k, width, c) in [(2, 32, 0), (5, 32, 0), (-1, 32, 0), (-7, 32, 0), (1003, 32, 0), (-2001, 32, 0), (7, 16, 0), (17, 16, 0), (2, 32, 1)] {
            for d in [3, 6, 10, 500, 8] {
                let mut b = Blaster::new();
                let y = b.fresh(12);
                let y = b.sext(&y, width);
                assert_eq!(b.list(&[], std::slice::from_ref(&y)), Some(4096), "every one is tried");
                // The other way round for a negative one, as the code has it.
                let size = b.constant(i64::abs(k), width);
                let x = b.mul(&y, &size);
                let x = if k < 0 { b.neg(&x) } else { b.add(&x, &b.constant(c, width)) };
                let mut on = Every::of(b, Vec::new());
                let Some((quotient, left)) = of_multiple(&mut on, &x, d).unwrap() else { continue };
                taken.push((k, width, d));
                let by = on.b.constant(d, width);
                let (real, real_left) = on.b.sdivrem(&x, &by);
                let same = [on.b.eq(&quotient, &real), on.b.eq(&left, &real_left)];
                assert!(same.into_iter().all(|c| c == TRUE || on.b.tried(&[-c]) == Some(false)), "{k} times a word of {width} bits by {d}");
            }
        }
        let every = |k, width| [3, 6, 10].map(|d| (k, width, d)).to_vec();
        let few = [every(2, 32), vec![(2, 32, 500)], every(5, 32), every(-1, 32), vec![(-1, 32, 500)], every(-7, 32), every(1003, 32), vec![(-2001, 32, 6), (-2001, 32, 10), (-2001, 32, 500)], every(7, 16)];
        assert_eq!(taken, few.concat(), "2001 is a multiple of three, and 17 times 2047 is no short");
    }

    /// Every byte by a divisor from -2 to 3 is the division by the one it has. Times that divisor it is the dividend less what
    /// is left, but only where the divisor is known to be one of these.
    #[test]
    fn a_divisor_of_few_values_is_each_of_them() {
        for within in [false, true] {
            let (mut on, x) = weighed([1, 0, 0], 7, true);
            let y = on.b.fresh(4);
            let y = on.b.sext(&y, 8);
            let values = [-2, -1, 1, 2, 3].map(|d| (on.b.eq(&y, &on.b.constant(d, 8)), d));
            let made = by_each(&mut on, &x, &y, &values).unwrap().unwrap();
            assert_eq!(on.b.divisions().0, 1, "by three alone");
            let [least, most] = [-2, 3].map(|n| on.b.constant(n, 8));
            let listed = [on.b.sle(&least, &y), on.b.sle(&y, &most), -on.b.is_zero(&y)];
            let listed = on.b.all(&listed);
            let differ = on.b.xor(made.any, listed);
            assert!(on.always(-differ).unwrap(), "each value but zero, and no other");
            let (real, real_left) = on.b.sdivrem(&x, &y);
            for (word, real) in [(&made.quotient, &real), (&made.left, &real_left)] {
                let same = on.b.eq(word, real);
                let same = on.b.or(-made.any, same);
                assert!(on.always(same).unwrap());
            }
            on.guard.extend(within.then_some(made.any));
            let back = back(&mut on, &made).unwrap();
            assert_eq!(back.is_some(), within);
            if let Some(back) = back {
                let product = on.b.mul(&real, &y);
                let same = on.b.eq(&back, &product);
                assert!(on.always(same).unwrap());
            }
        }
    }

    /// The common divisor of a number up to 127 and a known one is what the remainders of the two end at. Where one of its
    /// divisors is said to divide the number, no smaller one is left, and where it is said not to, none of its multiples is.
    #[test]
    fn the_largest_divisor_is_what_the_remainders_end_at() {
        let twelve = &[1, 2, 3, 4, 6, 12][..];
        let cases = [(12, twelve, None, twelve), (12, twelve, Some((3, false)), &[1, 2, 4]), (12, twelve, Some((4, true)), &[4, 6, 12]),
            (16, &[1, 2, 4, 8, 16], None, &[1, 2, 4, 8, 16]), (97, &[1, 97], None, &[1, 97]), (97, &[1, 97], Some((97, true)), &[97]), (1, &[1], None, &[1])];
        for (known, divisors, said, open) in cases {
            let mut b = Blaster::new();
            let x = b.fresh(7);
            let x = b.zext(&x, 32);
            assert_eq!(b.list(&[], std::slice::from_ref(&x)), Some(128));
            let mut on = Every::of(b, Vec::new());
            if let Some((d, divides)) = said {
                let (_, left) = divide(&mut on, &x, d).unwrap();
                let none = on.b.is_zero(&left);
                on.guard.push(if divides { none } else { -none });
            }
            let (found, values) = largest(&mut on, &x, divisors).unwrap();
            assert_eq!((values[0].0, values.iter().map(|&(_, d)| d).collect::<Vec<_>>()), (TRUE, open.to_vec()));
            for n in (0..128).filter(|n| said.is_none_or(|(d, divides)| (n % d == 0) == divides)) {
                let this = on.b.eq(&x, &on.b.constant(n, 32));
                assert_eq!(on.b.tried(&[this]), Some(true));
                let value = (0..32).filter(|&k| on.b.value(found[k])).map(|k| 1i64 << k).sum::<i64>();
                assert_eq!(i128::from(value), gcd(n.into(), known), "{n} and {known}");
            }
        }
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
