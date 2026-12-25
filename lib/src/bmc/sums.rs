//! What a word is as a sum: a constant and multiples of other words. Two expressions with one normal form are one word,
//! so a number taken apart by a division and weighed together again is the number it was, without a search.
//!
//! A sum holds modulo two to the word's width, as the JVM's arithmetic wraps. Where no value of the word can wrap, it
//! holds over the integers too ([`Sums::exact`]), and only such a sum carries over to a long the word is widened to.

use std::collections::HashMap;
use std::rc::Rc;

use super::bits::{Bits, Lit, FALSE, TRUE};

/// A word of more terms than this is taken as it is, and so is one built by a longer chain of operations than
/// [`CHAIN`], where its sum over the integers is asked for.
const TERMS: usize = 16;
const CHAIN: usize = 32;

/// A constant plus multiples of words, which are numbered as they come up and in that order here.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default)]
pub(super) struct Sum {
    constant: i128,
    terms: Vec<(u32, i128)>,
}

impl Sum {
    fn word(id: u32) -> Sum {
        Sum { constant: 0, terms: vec![(id, 1)] }
    }

    pub(super) fn of_constant(constant: i128) -> Sum {
        Sum { constant, terms: Vec::new() }
    }

    /// The constant and the terms, in any order, modulo two to the width.
    pub(super) fn new(constant: i128, terms: impl IntoIterator<Item = (u32, i128)>, width: usize) -> Option<Sum> {
        terms.into_iter().try_fold(Sum::of_constant(wrap(constant, width)), |sum, (id, k)| sum.with(k, &Sum::word(id), width))
    }

    pub(super) fn constant(&self) -> i128 {
        self.constant
    }

    /// The sum and `k` times another, modulo two to the width.
    pub(super) fn with(&self, k: i128, other: &Sum, width: usize) -> Option<Sum> {
        self.plus(1, other, k, |v| wrap(v, width))
    }

    /// The words and how often each counts.
    pub(super) fn terms(&self) -> &[(u32, i128)] {
        &self.terms
    }

    /// The sum with more in its constant.
    pub(super) fn and(&self, more: i128) -> Sum {
        Sum { constant: self.constant + more, terms: self.terms.clone() }
    }

    /// The least and the greatest that it is over the integers, by those of each word. `None` for a word without, or past an
    /// `i128`.
    pub(super) fn span(&self, limits: &[(u32, (i128, i128))]) -> Option<(i128, i128)> {
        self.terms.iter().try_fold((self.constant, self.constant), |(low, high), &(id, k)| {
            let (least, most) = limits.iter().find(|of| of.0 == id)?.1;
            let (one, other) = (k.checked_mul(least)?, k.checked_mul(most)?);
            Some((low.checked_add(one.min(other))?, high.checked_add(one.max(other))?))
        })
    }

    /// The sum as `k * other + constant`: `k` and the constant.
    pub(super) fn multiple_of(&self, other: &Sum) -> Option<(i128, i128)> {
        let (&(_, first), &(_, of)) = (self.terms.first()?, other.terms.first()?);
        let k = first / of;
        let same = self.terms.len() == other.terms.len() && self.terms.iter().zip(&other.terms).all(|(x, y)| x.0 == y.0 && x.1 == k * y.1);
        same.then(|| (k, self.constant - k * other.constant))
    }

    /// `self` as `d * whole + rest`: the terms that are multiples of `d`, and the others with what the constant leaves,
    /// which is not negative and smaller than `d`.
    pub(super) fn split(&self, d: i128) -> (Sum, Sum) {
        let (whole, rest): (Vec<_>, Vec<_>) = self.terms.iter().partition(|(_, k)| k % d == 0);
        (Sum { constant: self.constant.div_euclid(d), terms: whole.into_iter().map(|(id, k)| (id, k / d)).collect() },
         Sum { constant: self.constant.rem_euclid(d), terms: rest })
    }

    /// The sum with other words and a constant in place of the terms that are `out`, modulo two to the width.
    pub(super) fn instead(&self, out: impl Fn(u32) -> bool, with: Vec<(u32, i128)>, constant: i128, width: usize) -> Sum {
        let left = Sum { constant: self.constant + constant, terms: self.terms.iter().filter(|(id, _)| !out(*id)).copied().collect() };
        let reduce = |v| wrap(v, width);
        with.into_iter().fold(left, |sum, (id, times)| sum.plus(1, &Sum::word(id), times, reduce).expect("few terms"))
    }

    /// `k * self + l * other`, each number taken through `reduce`. `None` past [`TERMS`] or an `i128`.
    fn plus(&self, k: i128, other: &Sum, l: i128, reduce: impl Fn(i128) -> i128) -> Option<Sum> {
        let of = |x: i128, y: i128| Some(reduce(x.checked_mul(k)?.checked_add(y.checked_mul(l)?)?));
        let mut terms = Vec::with_capacity(self.terms.len() + other.terms.len());
        let (mut a, mut b) = (self.terms.iter().peekable(), other.terms.iter().peekable());
        while let Some(id) = [a.peek(), b.peek()].into_iter().flatten().map(|t| t.0).min() {
            let x = a.next_if(|t| t.0 == id).map_or(0, |t| t.1);
            let y = b.next_if(|t| t.0 == id).map_or(0, |t| t.1);
            let coefficient = of(x, y)?;
            if coefficient != 0 {
                terms.push((id, coefficient));
            }
        }
        (terms.len() <= TERMS).then_some(Sum { constant: of(self.constant, other.constant)?, terms })
    }
}

/// How a word came about, as far as its value over the integers depends on it.
#[derive(Clone)]
enum Made {
    /// `k * a + l * b`, wrapped.
    Sum(Bits, i128, Bits, i128),
    /// What truncating `a / d` leaves, for a constant `d` that is neither zero nor minus one, and the quotient.
    Remainder(Bits, i64, Bits),
    Quotient(Bits, i64),
    /// One of two words.
    Choice(Bits, Bits),
}

/// A word's signed value as a sum of other words' signed values, over the integers, and its bounds.
struct Exact {
    sum: Sum,
    low: i128,
    high: i128,
}

/// The sums of the words built so far.
#[derive(Default)]
pub(super) struct Sums {
    /// The words that are taken as they are, by number.
    words: Vec<Bits>,
    numbers: HashMap<Bits, u32>,
    /// Each word's sum, modulo two to its width, and the first word that had a sum.
    sums: HashMap<Bits, Sum>,
    first: HashMap<(usize, Sum), Bits>,
    made: HashMap<Bits, Made>,
    /// The first quotient of a number that is no quotient itself, by all it was divided by ([`Sums::root`]).
    quotients: HashMap<(Bits, i128), Bits>,
    /// A division that each quotient is of: the dividend, the divisor and the remainder.
    left: HashMap<Bits, (Bits, i64, Bits)>,
    exact: HashMap<Bits, Rc<Exact>>,
    /// The words whose sums are being worked out. A word and its complement can each be known by the other.
    open: Vec<Bits>,
}

/// What is noted of some words for every path, and so has to be said of their values at every input.
pub(super) struct Note {
    pub kind: &'static str,
    pub words: Vec<Bits>,
    pub holds: Box<dyn Fn(&[i64]) -> bool>,
}

impl Note {
    pub(super) fn new(kind: &'static str, words: Vec<Bits>, holds: impl Fn(&[i64]) -> bool + 'static) -> Note {
        Note { kind, words, holds: Box::new(holds) }
    }
}

fn constant(value: i128, width: usize) -> Bits {
    (0..width).map(|i| if value >> i & 1 == 1 { TRUE } else { FALSE }).collect()
}

/// The signed value of a word whose bits are all constant.
fn value(x: &Bits) -> Option<i128> {
    let sign = *x.last()?;
    let mut v = if sign == TRUE { -1i128 << x.len() } else { 0 };
    for (i, &l) in x.iter().enumerate() {
        match l {
            TRUE => v |= 1 << i,
            FALSE => {}
            _ => return None,
        }
    }
    Some(v)
}

/// `v` as the signed value of a word of the width.
pub(super) fn wrap(v: i128, width: usize) -> i128 {
    let unused = 128 - width;
    v << unused >> unused
}

/// An int as a long.
fn widen(x: &[Lit]) -> Bits {
    let mut wide = x.to_vec();
    wide.resize(64, x[31]);
    wide
}

/// What a word's signed value can be, as far as its constant bits and the repeated ones above its sign say.
fn bounds(x: &Bits) -> (i128, i128) {
    if let Some(v) = value(x) {
        return (v, v);
    }
    let sign = x[x.len() - 1];
    let own = x.iter().rposition(|&l| l != sign).map_or(0, |i| i + 1);
    let size = 1i128 << own;
    (if sign == FALSE { 0 } else { -size }, if sign == TRUE { -1 } else { size - 1 })
}

impl Sums {
    fn number(&mut self, x: &Bits) -> u32 {
        if let Some(&id) = self.numbers.get(x) {
            return id;
        }
        let id = self.words.len() as u32;
        self.words.push(x.clone());
        self.numbers.insert(x.clone(), id);
        id
    }

    /// The sum `x` is, modulo two to its width.
    pub(super) fn of(&mut self, x: &Bits) -> Sum {
        if let Some(v) = value(x) {
            return Sum { constant: v, terms: Vec::new() };
        }
        if let Some(sum) = self.sums.get(x) {
            return sum.clone();
        }
        if self.open.contains(x) {
            return Sum::word(self.number(x));
        }
        self.open.push(x.clone());
        let mut sum = self.widened(x);
        if sum.is_none() && x.iter().find(|&&l| l != TRUE && l != FALSE).is_some_and(|&l| l < 0) {
            // The complement of a word is minus one less the word.
            let complement = self.of(&x.iter().map(|&l| -l).collect());
            sum = Sum { constant: -1, terms: Vec::new() }.plus(1, &complement, -1, |v| wrap(v, x.len()));
        }
        self.open.pop();
        let sum = match sum {
            Some(sum) => sum,
            None => Sum::word(self.number(x)),
        };
        self.keep(x, sum.clone());
        sum
    }

    fn keep(&mut self, x: &Bits, sum: Sum) {
        self.first.entry((x.len(), sum.clone())).or_insert_with(|| x.clone());
        self.sums.insert(x.clone(), sum);
    }

    /// The sum of a long whose upper half only repeats the sign of an int, or is zero over one that is not negative.
    fn widened(&mut self, x: &Bits) -> Option<Sum> {
        if x.len() != 64 {
            return None;
        }
        let (low, high) = x.split_at(32);
        let low = low.to_vec();
        let signed = high.iter().all(|&l| l == low[31]);
        if !signed && high.iter().any(|&l| l != FALSE) {
            return None;
        }
        let exact = self.exact(&low, 0);
        if !signed && exact.low < 0 || matches!(exact.sum.terms[..], [(id, 1)] if self.words[id as usize] == low) {
            return None;
        }
        let mut sum = Sum { constant: exact.sum.constant, terms: Vec::new() };
        for &(id, k) in &exact.sum.terms {
            let wide = widen(&self.words[id as usize]);
            sum = sum.plus(1, &self.of(&wide), k, |v| wrap(v, 64))?;
        }
        Some(sum)
    }

    /// The signed value of `x` as a sum over the integers, and its bounds: `x` itself where the operation that made it
    /// may wrap, as far as the bounds of its operands say.
    fn exact(&mut self, x: &Bits, depth: usize) -> Rc<Exact> {
        if let Some(exact) = self.exact.get(x) {
            return exact.clone();
        }
        let (mut low, mut high) = bounds(x);
        if let Some(v) = value(x) {
            return Rc::new(Exact { sum: Sum::of_constant(v), low, high });
        }
        let made = if depth < CHAIN { self.made.get(x).cloned() } else { None };
        let sum = match made {
            Some(Made::Sum(a, k, b, l)) => {
                let (a, b) = (self.exact(&a, depth + 1), self.exact(&b, depth + 1));
                let ends = |e: &Exact, k: i128| (k * e.low).min(k * e.high)..=(k * e.low).max(k * e.high);
                let (from_a, from_b) = (ends(&a, k), ends(&b, l));
                let (least, most) = (from_a.start() + from_b.start(), from_a.end() + from_b.end());
                let fits = least == wrap(least, x.len()) && most == wrap(most, x.len());
                fits.then(|| {
                    (low, high) = (low.max(least), high.min(most));
                    a.sum.plus(k, &b.sum, l, |v| v)
                }).flatten()
            }
            Some(Made::Remainder(a, d, q)) => {
                let a = self.exact(&a, depth + 1);
                let most = i128::from(d).abs() - 1;
                (low, high) = (low.max(a.low.min(0).max(-most)), high.min(a.high.max(0).min(most)));
                let q = Sum::word(self.number(&q));
                a.sum.plus(1, &q, -i128::from(d), |v| v)
            }
            Some(Made::Quotient(a, d)) => {
                let a = self.exact(&a, depth + 1);
                let (one, other) = (a.low / i128::from(d), a.high / i128::from(d));
                (low, high) = (low.max(one.min(other)), high.min(one.max(other)));
                None
            }
            Some(Made::Choice(a, b)) => {
                let (a, b) = (self.exact(&a, depth + 1), self.exact(&b, depth + 1));
                (low, high) = (low.max(a.low.min(b.low)), high.min(a.high.max(b.high)));
                None
            }
            None => None,
        };
        let sum = sum.unwrap_or_else(|| Sum::word(self.number(x)));
        let exact = Rc::new(Exact { sum, low, high });
        self.exact.insert(x.clone(), exact.clone());
        exact
    }

    /// What the signed value of `x` can be.
    pub(super) fn limits(&mut self, x: &Bits) -> (i128, i128) {
        let exact = self.exact(x, 0);
        (exact.low, exact.high)
    }

    /// Whether `x` has the value of `sum` over the integers for every value of the words in it.
    pub(super) fn counts(&mut self, x: &Bits, sum: &Sum) -> bool {
        self.exact(x, 0).sum == *sum
    }

    /// Whether a sum fits the width for every value of its words.
    pub(super) fn fits(&mut self, sum: &Sum, width: usize) -> bool {
        let (mut low, mut high) = (sum.constant, sum.constant);
        for &(id, k) in &sum.terms {
            let (least, most) = self.limits(&self.words[id as usize].clone());
            (low, high) = (low + (k * least).min(k * most), high + (k * least).max(k * most));
        }
        low == wrap(low, width) && high == wrap(high, width)
    }

    /// What `k * a + l * b` can be over the integers. `None` where the width may be too small for it.
    pub(super) fn reach(&mut self, a: &Bits, k: i128, b: &Bits, l: i128) -> Option<(i128, i128)> {
        let ((a_low, a_high), (b_low, b_high)) = (self.limits(a), self.limits(b));
        let ends = |low: i128, high: i128, k: i128| ((k * low).min(k * high), (k * low).max(k * high));
        let ((low, high), (l_low, l_high)) = (ends(a_low, a_high, k), ends(b_low, b_high, l));
        let (low, high) = (low + l_low, high + l_high);
        (low == wrap(low, a.len()) && high == wrap(high, a.len())).then_some((low, high))
    }

    /// The number of a word in the sums.
    pub(super) fn id_of(&mut self, x: &Bits) -> u32 {
        self.number(x)
    }

    /// The word that already is the sum, or the constant it is.
    pub(super) fn known(&self, width: usize, sum: &Sum) -> Option<Bits> {
        if sum.terms.is_empty() {
            return Some(constant(sum.constant, width));
        }
        self.first.get(&(width, sum.clone())).cloned()
    }

    /// What `x` was computed from by a multiplication with a constant and the addition of one.
    pub(super) fn multiplied(&self, x: &Bits) -> Option<Bits> {
        let mut x = x;
        loop {
            match self.made.get(x)? {
                Made::Sum(a, k, _, 0) if *k != 1 => return Some(a.clone()),
                Made::Sum(a, 1, b, 1) if value(b).is_some() => x = a,
                Made::Sum(b, 1, a, 1) if value(b).is_some() => x = a,
                _ => return None,
            }
        }
    }

    /// The word a sum's term counts.
    pub(super) fn word_of(&self, id: u32) -> Bits {
        self.words[id as usize].clone()
    }

    /// The word that already is `k * a + l * b`, or else the sum to [`Sums::record`] the one to be built as. `None` for
    /// the sum of a word that is taken as it is.
    pub(super) fn find(&mut self, a: &Bits, k: i128, b: &Bits, l: i128) -> Result<Bits, Option<Sum>> {
        let width = a.len();
        let (x, y) = (self.of(a), self.of(b));
        let Some(sum) = x.plus(k, &y, l, |v| wrap(v, width)) else { return Err(None) };
        if sum.terms.is_empty() {
            return Ok(constant(sum.constant, width));
        }
        match self.first.get(&(width, sum.clone())) {
            Some(word) => Ok(word.clone()),
            None => Err(Some(sum)),
        }
    }

    /// `x` was built as `k * a + l * b`, whose sum is `sum` where it has one.
    pub(super) fn record(&mut self, x: &Bits, sum: Option<Sum>, a: &Bits, k: i128, b: &Bits, l: i128) {
        if value(x).is_some() || self.sums.contains_key(x) {
            return;
        }
        self.made.insert(x.clone(), Made::Sum(a.clone(), k, b.clone(), l));
        let sum = match sum {
            Some(sum) => sum,
            None => Sum::word(self.number(x)),
        };
        self.keep(x, sum);
    }

    /// What `a / d` divides in the end and by how much: a quotient divided again is one division by the product, whatever
    /// the signs, as both round toward zero. A divisor past the width is not followed.
    fn root(&self, a: &Bits, d: i128) -> (Bits, i128) {
        let (mut a, mut d) = (a, d);
        while let Some(Made::Quotient(whole, by)) = self.made.get(a) {
            let product = d * i128::from(*by);
            if product != wrap(product, a.len()) {
                break;
            }
            (a, d) = (whole, product);
        }
        (a.clone(), d)
    }

    /// The quotient of `a` by a constant, where the same number was divided by as much in other steps.
    pub(super) fn known_quotient(&self, a: &Bits, d: i128) -> Option<Bits> {
        self.quotients.get(&self.root(a, d)).cloned()
    }

    /// `q` and `r` are the quotient and remainder of `a` by a constant that is neither zero, one nor minus one.
    pub(super) fn record_division(&mut self, a: &Bits, d: i64, q: &Bits, r: &Bits) {
        // What a word is made of has its own sum before the word has, so that following it down ends.
        let dividend = self.of(a);
        if !self.sums.contains_key(q) {
            self.made.insert(q.clone(), Made::Quotient(a.clone(), d));
        }
        let first = self.quotients.entry(self.root(a, d.into())).or_insert_with(|| q.clone()).clone();
        let quotient = self.of(&first);
        if !self.sums.contains_key(q) && value(q).is_none() {
            // By shifts, which are bits of their own.
            self.keep(q, quotient.clone());
        }
        let width = a.len();
        if value(r).is_some() || self.sums.contains_key(r) {
            return;
        }
        self.made.insert(r.clone(), Made::Remainder(a.clone(), d, q.clone()));
        self.left.entry(q.clone()).or_insert_with(|| (a.clone(), d, r.clone()));
        let sum = dividend.plus(1, &quotient, -i128::from(d), |v| wrap(v, width));
        let sum = sum.unwrap_or_else(|| Sum::word(self.number(r)));
        self.keep(r, sum);
    }

    /// The word and the constant that `x` is the quotient of, where it is one.
    pub(super) fn quotient(&self, x: &Bits) -> Option<(Bits, i64)> {
        match self.made.get(x) {
            Some(Made::Quotient(a, d)) => Some((a.clone(), *d)),
            _ => None,
        }
    }

    /// The dividend, the divisor and the remainder that go with a quotient.
    pub(super) fn division(&self, x: &Bits) -> Option<(Bits, i64, Bits)> {
        self.left.get(x).cloned()
    }

    /// The word and the constant that `x` is the remainder of, where it is one.
    pub(super) fn remainder(&self, x: &Bits) -> Option<(Bits, i64)> {
        match self.made.get(x) {
            Some(Made::Remainder(a, d, _)) => Some((a.clone(), *d)),
            _ => None,
        }
    }

    /// `x` is one of two words, whichever it is.
    pub(super) fn record_choice(&mut self, x: &Bits, a: &Bits, b: &Bits) {
        if value(x).is_none() && !self.sums.contains_key(x) && x != a && x != b {
            self.made.insert(x.clone(), Made::Choice(a.clone(), b.clone()));
        }
    }

    /// The two words that `x` is one of, where it was built so.
    pub(super) fn chosen(&self, x: &Bits) -> Option<(Bits, Bits)> {
        match self.made.get(x) {
            Some(Made::Choice(a, b)) => Some((a.clone(), b.clone())),
            _ => None,
        }
    }

    /// Everything that is noted here ([`super::bits::Blaster::wrong_note`]).
    pub(super) fn notes(&self) -> Vec<Note> {
        let words = |x: &Bits, sum: &Sum| [vec![x.clone()], sum.terms.iter().map(|&(id, _)| self.word_of(id)).collect()].concat();
        let value = |sum: &Sum| {
            let sum = sum.clone();
            move |values: &[i64]| sum.terms.iter().zip(&values[1..]).fold(sum.constant, |all, (&(_, k), &v)| all + k * i128::from(v))
        };
        let quotient = |a: i64, d: i128, width: usize| wrap(i128::from(a) / d, width);
        let mut notes = Vec::new();
        for (x, sum) in &self.sums {
            let (width, value) = (x.len(), value(sum));
            notes.push(Note::new("a sum", words(x, sum), move |v| wrap(value(v), width) == v[0].into()));
        }
        for (x, exact) in &self.exact {
            let (low, high, value) = (exact.low, exact.high, value(&exact.sum));
            notes.push(Note::new("a sum over the integers", words(x, &exact.sum), move |v| value(v) == v[0].into() && (low..=high).contains(&v[0].into())));
        }
        for (x, made) in &self.made {
            let width = x.len();
            notes.push(match made.clone() {
                Made::Sum(a, k, b, l) => Note::new("two words' sum", vec![x.clone(), a, b], move |v| wrap(k * i128::from(v[1]) + l * i128::from(v[2]), width) == v[0].into()),
                Made::Quotient(a, d) => Note::new("a quotient", vec![x.clone(), a], move |v| quotient(v[1], d.into(), width) == v[0].into()),
                Made::Remainder(a, d, q) => Note::new("a remainder", vec![x.clone(), a, q], move |v| i128::from(v[1]) % i128::from(d) == v[0].into() && quotient(v[1], d.into(), width) == v[2].into()),
                Made::Choice(a, b) => Note::new("one of two words", vec![x.clone(), a, b], |v| v[0] == v[1] || v[0] == v[2]),
            });
        }
        for ((a, d), q) in &self.quotients {
            let (d, width) = (*d, q.len());
            notes.push(Note::new("a quotient in steps", vec![q.clone(), a.clone()], move |v| quotient(v[1], d, width) == v[0].into()));
        }
        for (q, (a, d, r)) in &self.left {
            let (d, width) = (i128::from(*d), q.len());
            notes.push(Note::new("a division", vec![q.clone(), a.clone(), r.clone()], move |v| quotient(v[1], d, width) == v[0].into() && i128::from(v[1]) % d == v[2].into()));
        }
        notes
    }

    /// The low half of a long, as the int its sum makes it.
    pub(super) fn narrowed(&mut self, x: &Bits) -> Bits {
        let low = x[..32].to_vec();
        if value(&low).is_some() || self.sums.contains_key(&low) {
            return low;
        }
        let of = self.of(x);
        let mut sum = Some(Sum { constant: wrap(of.constant, 32), terms: Vec::new() });
        for (id, k) in of.terms {
            let half = self.words[id as usize][..32].to_vec();
            let half = if half == low { Sum::word(self.number(&half)) } else { self.of(&half) };
            sum = sum.and_then(|sum| sum.plus(1, &half, k, |v| wrap(v, 32)));
        }
        let Some(sum) = sum else { return low };
        if sum.terms.is_empty() {
            return constant(sum.constant, 32);
        }
        match self.first.get(&(32, sum.clone())) {
            Some(word) => word.clone(),
            None => {
                self.keep(&low, sum);
                low
            }
        }
    }

    /// The word and the constant that `x` is the product of, where it is one.
    pub(super) fn product(&mut self, x: &Bits) -> Option<(Bits, i64)> {
        if let Some(Made::Sum(a, k, _, 0)) = self.made.get(x) {
            return Some((a.clone(), *k as i64));
        }
        match self.of(x) {
            Sum { constant: 0, terms } if terms.len() == 1 && terms[0].1 != 1 => Some((self.words[terms[0].0 as usize].clone(), terms[0].1 as i64)),
            _ => None,
        }
    }

    /// The int sums, each as `k * a + l * b`, that must not have wrapped for two longs to be equal, where the longs are
    /// equal without that: what is widened from an int that may have wrapped counts as a word of its own in a sum.
    pub(super) fn equal_unless_wrapped(&mut self, x: &Bits, y: &Bits) -> Option<Vec<(Bits, i128, Bits, i128)>> {
        let mut difference = self.of(x).plus(1, &self.of(y), -1, |v| wrap(v, 64))?;
        let mut ints = Vec::new();
        while !difference.terms.is_empty() {
            let (at, (a, k, b, l)) = difference.terms.iter().enumerate().find_map(|(at, &(id, _))| {
                let (low, high) = self.words[id as usize].split_at(32);
                if high.iter().any(|&l| l != low[31]) {
                    return None;
                }
                match self.made.get(low) {
                    Some(Made::Sum(a, k, b, l)) if k.abs() + l.abs() <= 1 << 31 => Some((at, (a.clone(), *k, b.clone(), *l))),
                    _ => None,
                }
            })?;
            if ints.len() == TERMS {
                return None;
            }
            let (_, times) = difference.terms.remove(at);
            for (part, k) in [(&a, k), (&b, l)] {
                difference = difference.plus(1, &self.of(&widen(part)), times.checked_mul(k)?, |v| wrap(v, 64))?;
            }
            ints.push((a, k, b, l));
        }
        (difference.constant == 0).then_some(ints)
    }

    /// Where two sums have a word in common, what is left of their difference when each word is on the side where it counts
    /// positive.
    pub(super) fn without_common(&mut self, a: &Bits, b: &Bits) -> Option<(Sum, Sum)> {
        let (x, y) = (self.of(a), self.of(b));
        if !x.terms.iter().any(|t| y.terms.iter().any(|other| other.0 == t.0)) {
            return None;
        }
        let difference = x.plus(1, &y, -1, |v| wrap(v, a.len()))?;
        let side = |sign: i128| {
            let terms = difference.terms.iter().filter(|t| t.1 * sign > 0).map(|&(id, k)| (id, k * sign)).collect();
            Sum { constant: (difference.constant * sign).max(0), terms }
        };
        Some((side(1), side(-1)))
    }

    /// Whether the two have one sum, or sums that differ by a constant. `None` where that says nothing.
    pub(super) fn equal(&mut self, a: &Bits, b: &Bits) -> Option<bool> {
        let (x, y) = (self.of(a), self.of(b));
        (x.terms == y.terms).then_some(x.constant == y.constant)
    }
}

#[cfg(test)]
mod tests {
    use super::super::bits::{Bits, Blaster, Model, FALSE, TRUE};

    const SEEDS: u64 = 24;

    struct Random(u64);

    impl Random {
        fn below(&mut self, n: usize) -> usize {
            self.0 ^= self.0 << 13;
            self.0 ^= self.0 >> 7;
            self.0 ^= self.0 << 17;
            (self.0 >> 20) as usize % n
        }
    }

    fn signed(v: i64, width: usize) -> i64 {
        if width == 32 { v as i32 as i64 } else { v }
    }

    fn read(b: &mut Blaster, model: &mut Model, x: &Bits) -> i64 {
        let v = x.iter().enumerate().filter(|&(_, &l)| b.holds(model, l)).fold(0u64, |v, (i, _)| v | 1 << i);
        signed(v as i64, x.len())
    }

    /// Models of an int and a long: the ends of their ranges, small numbers and random ones.
    fn models(b: &mut Blaster, x: &Bits, y: &Bits) -> Vec<(Model, i64, i64)> {
        let mut out = Vec::new();
        for (m, n) in [(0, 0), (1, -1), (-1, 1), (i32::MAX, i64::MAX), (i32::MIN, i64::MIN), (i32::MIN, 1 << 31), (999, 1000), (-1_000_000_007, 1 << 32)] {
            let at = [b.eq(x, &b.constant(m.into(), 32)), b.eq(y, &b.constant(n, 64))];
            assert_eq!(b.solve_with(&at), Some(true));
            out.push(b.snapshot());
        }
        for seed in 1..9 {
            out.push(b.snapshot_with(&[x.clone(), y.clone()], seed));
        }
        out.into_iter().map(|mut m| (read(b, &mut m, x), read(b, &mut m, y), m)).map(|(x, y, m)| (m, x, y)).collect()
    }

    /// Every word a random run of operations builds has, on every model, the value the JVM computes. A word taken for
    /// another by a wrong sum differs from it on one of them.
    #[test]
    fn words_that_are_shared_by_their_sums_keep_the_jvms_values() {
        let mut shared = 0;
        for seed in 1..=SEEDS {
            let mut random = Random(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15));
            let mut b = Blaster::new();
            let (x, y) = (b.fresh(32), b.fresh(64));
            let mut models = models(&mut b, &x, &y);
            let mut words: Vec<(Bits, Vec<i64>)> = vec![(x, models.iter().map(|m| m.1).collect()), (y, models.iter().map(|m| m.2).collect())];
            for _ in 0..24 {
                let (one, other) = (random.below(words.len()), random.below(words.len()));
                let (p, of_p) = words[one].clone();
                let width = p.len();
                let (r, of_r) = words[other].clone();
                let c = [2, 3, 7, 10, 1000, 60, -1, -3, 1 << 20, 86_400, 1_000_000_000][random.below(11)];
                let k = b.constant(c, width);
                let map = |f: &dyn Fn(i64, i64) -> i64| of_p.iter().zip(&of_r).map(|(&p, &r)| signed(f(p, r), width)).collect::<Vec<_>>();
                let kind = random.below(10);
                let (word, values) = match kind {
                    0 | 1 if r.len() == width => (b.add(&p, &r), map(&|p, r| p.wrapping_add(r))),
                    2 | 3 if r.len() == width => (b.sub(&p, &r), map(&|p, r| p.wrapping_sub(r))),
                    0 | 2 => (b.mul_lazy(&p, &k), map(&|p, _| p.wrapping_mul(c))),
                    1 | 3 => (b.shl(&p, &b.constant(c & 31, 32)), map(&|p, _| p.wrapping_shl(c as u32 & 31))),
                    4 => (b.not_bits(&p), map(&|p, _| !p)),
                    5 => (b.neg(&p), map(&|p, _| p.wrapping_neg())),
                    6 => (b.sdivrem_lazy(&p, &k).0, map(&|p, _| p.wrapping_div(c))),
                    7 => (b.sdivrem_lazy(&p, &k).1, map(&|p, _| p.wrapping_rem(c))),
                    _ if width == 64 => (b.narrowed(&p), of_p.iter().map(|&p| signed(p, 32)).collect()),
                    8 => (b.sext(&p, 64), of_p.clone()),
                    _ => (b.zext(&p, 64), of_p.iter().map(|&p| p as u32 as i64).collect()),
                };
                for ((model, m, n), &value) in models.iter_mut().zip(&values) {
                    assert_eq!(read(&mut b, model, &word), value, "seed {seed}, operation {kind} by {c} at ({m}, {n})");
                }
                for (q, of_q) in words.iter().filter(|w| w.0.len() == word.len()) {
                    shared += usize::from(*q == word);
                    let (equal, less) = (b.eq(&word, q), b.slt(&word, q));
                    for ((model, m, n), (v, w)) in models.iter_mut().zip(values.iter().zip(of_q)) {
                        assert_eq!((b.holds(model, equal), b.holds(model, less)), (v == w, v < w), "seed {seed} at ({m}, {n})");
                    }
                }
                words.push((word, values));
            }
        }
        assert!(shared > 40, "the runs shared {shared} words");
    }

    fn weigh(b: &mut Blaster, digits: &[Bits], base: i64) -> Bits {
        let mut value = b.constant(0, 64);
        for d in digits {
            value = b.mul(&value, &b.constant(base, 64));
            value = b.add(&value, &b.sext(d, 64));
        }
        value
    }

    /// An int taken apart by divisions and weighed as a long is the int, whatever the base, and needs no solver. With a
    /// weight or a divisor that does not fit the others it is not.
    #[test]
    fn a_number_taken_apart_and_weighed_again_is_the_number() {
        let mut b = Blaster::new();
        let n = b.fresh(32);
        for (base, weight, fits) in [(1000, 1000, true), (7, 7, true), (16, 16, true), (1000, 999, false), (1000, 1024, false)] {
            let d = b.constant(base, 32);
            let (upper, low) = b.sdivrem_lazy(&n, &d);
            let (high, middle) = b.sdivrem_lazy(&upper, &d);
            let again = weigh(&mut b, &[high, middle, low], weight);
            let same = b.eq(&again, &b.sext(&n, 64));
            assert_eq!(same == TRUE, fits, "{base} weighed by {weight}");
        }
        assert_eq!((b.solves, b.divisions().1), (0, 0));
        // The digits of one number weighed with those of another are neither.
        let m = b.fresh(32);
        let d = b.constant(1000, 32);
        let (high, _) = b.sdivrem_lazy(&n, &d);
        let (_, low) = b.sdivrem_lazy(&m, &d);
        let mixed = weigh(&mut b, &[high, low], 1000);
        assert_ne!(mixed, b.sext(&n, 64));
        // Factored, shifted, complemented: one word.
        let (p, q) = (b.fresh(64), b.fresh(64));
        let (sum, three) = (b.add(&p, &q), b.constant(3, 64));
        let (p3, q3) = (b.mul(&p, &three), b.mul(&three, &q));
        assert_eq!(b.mul(&sum, &three), b.add(&p3, &q3));
        let (doubled, one) = (b.shl(&p, &b.constant(1, 32)), b.constant(1, 64));
        assert_eq!(b.add(&doubled, &p), p3);
        assert_eq!(b.add(&b.not_bits(&p), &one), b.neg(&p));
        let less_one = b.sub(&p, &one);
        assert_eq!(b.eq(&less_one, &p), FALSE);
        // An int that may wrap and its complement, each made from the other, as longs.
        let not_m = b.not_bits(&m);
        let wraps = b.add(&n, &not_m);
        let complement = b.sub(&b.constant(-1, 32), &wraps);
        let (wide, other) = (b.sext(&wraps, 64), b.sext(&complement, 64));
        assert_eq!(b.add(&wide, &other), b.constant(-1, 64));
    }

    /// An int that may have wrapped is a word of its own as a long, and two longs that are equal but for it are equal
    /// exactly where it did not.
    #[test]
    fn a_sum_that_can_wrap_is_not_carried_over_to_a_long() {
        let mut b = Blaster::new();
        let n = b.fresh(32);
        let billion = 1_000_000_000;
        let less = b.sub(&n, &b.constant(billion, 32));
        let again = b.add(&b.sext(&less, 64), &b.constant(billion, 64));
        let wide = b.sext(&n, 64);
        let same = b.eq(&again, &wide);
        assert!(same != TRUE && same != FALSE);
        let exact = b.equal_unless_wrapped(&again, &wide).expect("equal without wrapping");
        assert_eq!(exact.len(), 1);
        assert_eq!(b.solve_with(&[exact[0], -same]), Some(false), "equal where nothing wraps");
        assert_eq!(b.solve_with(&[-exact[0], same]), Some(false), "and only there");
        for (at, wraps) in [(i32::MIN, true), (-1_147_483_649, true), (-1_147_483_648, false), (i32::MAX, false)] {
            let at = b.eq(&n, &b.constant(at.into(), 32));
            assert_eq!(b.solve_with(&[at, -exact[0]]), Some(wraps));
        }
        let off = b.add(&again, &b.constant(1, 64));
        assert_eq!(b.equal_unless_wrapped(&off, &wide), None);
        // A digit cannot wrap, so three of them weighed as an int are carried over whole.
        let digits: Vec<Bits> = (0..3).map(|_| {
            let d = b.fresh(4);
            b.zext(&d, 32)
        }).collect();
        let mut group = b.constant(0, 32);
        for d in &digits {
            group = b.mul(&group, &b.constant(10, 32));
            group = b.add(&group, d);
        }
        let weighed = weigh(&mut b, &digits, 10);
        assert_eq!(b.eq(&b.sext(&group, 64), &weighed), TRUE);
    }
}
