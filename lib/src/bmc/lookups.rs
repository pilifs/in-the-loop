//! A number written with a table and read back: `TRIPLETS[t]` holds the three digits of `t`, and a reader weighs them
//! together again. What it computes is a function of `t` alone, so it is known for every value an index of the table
//! can have, and where all of those say `t`, it is `t`.
//!
//! The values are computed from the gates themselves, every one, not sampled. The engine takes the word for the index
//! only while the path keeps the index to a range where the two agree ([`super::Engine::read_back`]). A table with a
//! wrong entry, or a digit read from the wrong place, leaves the word as it was built.

use std::collections::HashMap;

use super::bits::{Bits, Blaster, Def, FALSE, TRUE};
use super::{Engine, Path, Stop};

/// The largest table whose index is followed, as a power of two, and for how many indices the values are kept: a
/// table of that size takes some megabytes for one, and they are computed again where they are asked for again.
const LARGEST: usize = 10;
const KEPT: usize = 8;

/// The words constant tables were read at.
#[derive(Default)]
pub(super) struct Lookups {
    indices: Vec<Index>,
    known: HashMap<Bits, usize>,
    /// The last index each variable was a bit of.
    by: HashMap<usize, usize>,
    /// The indices whose values are kept, the one asked for last at the end.
    kept: Vec<usize>,
}

struct Index {
    word: Bits,
    /// How many of its low bits the tables were read by.
    used: usize,
    /// For each variable that is a function of those bits, its value at each number they can be, one bit each.
    values: HashMap<usize, Box<[u64]>>,
}

/// Bit `p` of the numbers from zero on, 64 of them a word.
fn pattern(p: usize, word: usize) -> u64 {
    const LOW: [u64; 6] = [0xAAAA_AAAA_AAAA_AAAA, 0xCCCC_CCCC_CCCC_CCCC, 0xF0F0_F0F0_F0F0_F0F0, 0xFF00_FF00_FF00_FF00, 0xFFFF_0000_FFFF_0000, 0xFFFF_FFFF_0000_0000];
    match LOW.get(p) {
        Some(&pattern) => pattern,
        None if word >> (p - 6) & 1 == 1 => u64::MAX,
        None => 0,
    }
}

impl Index {
    fn new(word: &Bits, used: usize) -> Index {
        let mut index = Index { word: word.clone(), used, values: HashMap::new() };
        index.forget();
        index
    }

    /// Keeps the values of the index's own bits alone.
    fn forget(&mut self) {
        self.values.clear();
        for (p, &l) in self.word[..self.used].iter().enumerate().filter(|(_, &l)| l != TRUE && l != FALSE) {
            let values = (0..self.words()).map(|w| if l < 0 { !pattern(p, w) } else { pattern(p, w) }).collect();
            self.values.entry(l.unsigned_abs() as usize).or_insert(values);
        }
    }

    fn words(&self) -> usize {
        1 << self.used.saturating_sub(6)
    }

    fn at(&self, l: i32, word: usize) -> u64 {
        match l {
            TRUE => u64::MAX,
            FALSE => 0,
            _ => {
                let v = self.values[&(l.unsigned_abs() as usize)][word];
                if l < 0 { !v } else { v }
            }
        }
    }

    /// The numbers from zero to the last one these bits can be, where `word` is the number: all of a range around
    /// `around`, whose other numbers are ones the bits cannot be.
    fn agreeing(&self, word: &Bits, around: usize) -> Option<(usize, usize)> {
        let size = 1usize << self.used;
        if around >= size {
            return None;
        }
        let agrees: Vec<u64> = (0..self.words()).map(|w| {
            let own = |p: usize| if p < self.used { pattern(p, w) } else { 0 };
            let possible = (0..self.used).fold(u64::MAX, |all, p| all & !(self.at(self.word[p], w) ^ own(p)));
            let same = word.iter().enumerate().fold(u64::MAX, |all, (p, &l)| all & !(self.at(l, w) ^ own(p)));
            same | !possible
        }).collect();
        let agrees = |n: usize| agrees[n / 64] >> (n % 64) & 1 == 1;
        if !agrees(around) {
            return None;
        }
        let low = (0..around).rev().take_while(|&n| agrees(n)).last().unwrap_or(around);
        let high = (around + 1..size).take_while(|&n| agrees(n)).last().unwrap_or(around);
        (low < high).then_some((low, high))
    }
}

impl Lookups {
    /// Moves an index to the end of those whose values are kept, and forgets the first one's past [`KEPT`].
    fn keep(&mut self, at: usize) {
        self.kept.retain(|&i| i != at);
        self.kept.push(at);
        if self.kept.len() > KEPT {
            let first = self.kept.remove(0);
            self.indices[first].forget();
        }
    }
}

impl Blaster {
    /// A table of these cells is read at `index`.
    pub(super) fn looked_up(&mut self, cells: &[Bits], index: &Bits) {
        let used = cells.len().next_power_of_two().trailing_zeros() as usize;
        if self.takes_terms() || !(1..=LARGEST).contains(&used) || used > index.len() || cells.iter().flatten().any(|&l| l != TRUE && l != FALSE) {
            return;
        }
        let lookups = &mut self.lookups;
        let at = *lookups.known.entry(index.clone()).or_insert(lookups.indices.len());
        match lookups.indices.get(at) {
            Some(known) if known.used >= used => {}
            Some(_) => lookups.indices[at] = Index::new(index, used),
            None => lookups.indices.push(Index::new(index, used)),
        }
        for l in &index[..used] {
            lookups.by.insert(l.unsigned_abs() as usize, at);
        }
    }

    /// The index of a table all of `word` is a function of, with the word's values at each number the index can be
    /// computed: the numbers around `around(index)` at which the two are the same, and the index itself.
    fn index_read_back(&mut self, word: &Bits, around: impl FnOnce(&mut Self, &Bits) -> usize) -> Option<(Bits, usize, usize)> {
        if self.lookups.indices.is_empty() {
            return None;
        }
        let mut lookups = std::mem::take(&mut self.lookups);
        let found = self.function_of_an_index(&mut lookups, word);
        self.lookups = lookups;
        let index = self.lookups.indices[found?].word.clone();
        if index.iter().zip(word).all(|(a, b)| a == b) {
            return None;
        }
        let around = around(self, &index);
        let (low, high) = self.lookups.indices[found?].agreeing(word, around)?;
        Some((index, low, high))
    }

    fn function_of_an_index(&self, lookups: &mut Lookups, word: &Bits) -> Option<usize> {
        let mut found = None;
        for &l in word.iter().filter(|&&l| l != TRUE && l != FALSE) {
            let root = l.unsigned_abs() as usize;
            let at = match found {
                Some(at) => at,
                None => {
                    let at = self.first_index_under(lookups, root)?;
                    lookups.keep(at);
                    *found.insert(at)
                }
            };
            let index = &mut lookups.indices[at];
            let words = index.words();
            let mut stack = vec![root];
            while let Some(&v) = stack.last() {
                if index.values.contains_key(&v) {
                    stack.pop();
                    continue;
                }
                let inputs = match self.def(v) {
                    // A table is looked up by inputs alone: what an array that may hold anything holds is none of them.
                    Def::Input | Def::Lazy(_) | Def::Word(_) | Def::Read(_) => return None,
                    Def::And(a, b) | Def::Xor(a, b) => [a, b, FALSE],
                    Def::Ite(c, a, b) => [c, a, b],
                };
                let missing = inputs.iter().filter(|&&l| l != TRUE && l != FALSE).map(|l| l.unsigned_abs() as usize).filter(|v| !index.values.contains_key(v));
                let before = stack.len();
                stack.extend(missing);
                if stack.len() > before {
                    continue;
                }
                let [x, y, z] = inputs;
                let values = (0..words).map(|w| match self.def(v) {
                    Def::And(..) => index.at(x, w) & index.at(y, w),
                    Def::Xor(..) => index.at(x, w) ^ index.at(y, w),
                    _ => {
                        let c = index.at(x, w);
                        c & index.at(y, w) | !c & index.at(z, w)
                    }
                }).collect();
                index.values.insert(v, values);
                stack.pop();
            }
        }
        found
    }

    /// The first index one of whose bits the gate depends on, going down from it on one side only.
    fn first_index_under(&self, lookups: &Lookups, root: usize) -> Option<usize> {
        let mut stack = vec![root];
        let mut seen = std::collections::HashSet::new();
        while let Some(v) = stack.pop() {
            if let Some(&at) = lookups.by.get(&v).filter(|_| v != 1) {
                return Some(at);
            }
            if !seen.insert(v) {
                continue;
            }
            match self.def(v) {
                Def::Input | Def::Lazy(_) | Def::Word(_) | Def::Read(_) => return None,
                Def::And(a, b) | Def::Xor(a, b) => stack.extend([a, b].map(|l| l.unsigned_abs() as usize)),
                Def::Ite(c, a, b) => stack.extend([a, b, c].map(|l| l.unsigned_abs() as usize).into_iter().filter(|&v| v != 1)),
            }
        }
        None
    }
}

impl Engine<'_> {
    /// The index of a constant table that `word` is on this path, or `word`.
    pub(super) fn read_back(&mut self, path: &mut Path, word: Bits) -> Result<Bits, Stop> {
        let Some(model) = path.models.first_mut() else { return Ok(word) };
        let found = self.b.index_read_back(&word, |b, index| {
            index.iter().enumerate().filter(|&(_, &l)| b.holds(model, l)).map(|(i, _)| 1usize << i.min(62)).fold(0, |n, bit| n | bit)
        });
        let Some((index, low, high)) = found else { return Ok(word) };
        let width = index.len();
        let above = self.b.ult(&self.b.constant(high as i64, width), &index);
        let below = if low == 0 { FALSE } else { self.b.ult(&index, &self.b.constant(low as i64, width)) };
        self.read_backs += 1;
        if !self.implied(path, -above)? || !self.implied(path, -below)? {
            return Ok(word);
        }
        self.read_backs_proved += 1;
        Ok(self.b.sext(&index, word.len()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A table read only at even numbers, whose cells are the number and three. Its odd cells never count, a wrong cell
    /// ends the range on both sides of it, and a word that something else goes into is no function of the index.
    #[test]
    fn a_word_is_the_index_on_the_numbers_the_index_can_be_and_the_cells_agree_on() {
        for wrong in [None, Some(20), Some(21)] {
            let mut b = Blaster::new();
            let (half, other) = (b.fresh(5), b.fresh(32));
            let index = b.shl(&b.zext(&half, 32), &b.constant(1, 32));
            let cells: Vec<Bits> = (0..64).map(|k| b.constant(if k % 2 == 1 || Some(k) == wrong { 9 } else { k + 3 }, 32)).collect();
            let cell = b.select_cell(&cells, &index, 32);
            let word = b.sub(&cell, &b.constant(3, 32));
            let around = |b: &mut Blaster, n: usize| b.index_read_back(&word, |_, _| n).map(|(i, low, high)| (i == index, low, high));
            let (at_4, at_40) = if wrong == Some(20) { ((0, 19), (21, 63)) } else { ((0, 63), (0, 63)) };
            assert_eq!(around(&mut b, 4), Some((true, at_4.0, at_4.1)), "{wrong:?}");
            assert_eq!(around(&mut b, 40), Some((true, at_40.0, at_40.1)), "{wrong:?}");
            assert_eq!(around(&mut b, 64), None);
            assert_eq!(around(&mut b, 20), (wrong != Some(20)).then_some((true, 0, 63)));
            let mixed = b.add(&word, &other);
            assert_eq!(b.index_read_back(&mixed, |_, _| 4), None);
            let next = b.add(&word, &b.constant(1, 32));
            assert_eq!(b.index_read_back(&next, |_, _| 4), None);
            assert_eq!(b.index_read_back(&index, |_, _| 4), None, "the index is itself already");
        }
    }

    /// The values are forgotten for all but the last few indices, and an index asked for again has the same ones.
    #[test]
    fn an_index_whose_values_were_forgotten_is_computed_again() {
        let mut b = Blaster::new();
        let cells: Vec<Bits> = (0..16).map(|k| b.constant(k * 7 % 16, 32)).collect();
        let words: Vec<(Bits, Bits)> = (0..3 * KEPT).map(|_| {
            let nibble = b.fresh(4);
            let index = b.zext(&nibble, 32);
            let seven = b.select_cell(&cells, &index, 32);
            let product = b.mul(&seven, &b.constant(7, 32));
            (index, b.and_bits(&product, &b.constant(15, 32)))
        }).collect();
        for _ in 0..2 {
            for (index, word) in &words {
                assert_eq!(b.index_read_back(word, |_, _| 3), Some((index.clone(), 0, 15)), "7 * 7 is 1 modulo 16");
            }
        }
        let kept = b.lookups.indices.iter().filter(|i| i.values.len() > 4).count();
        assert!(kept <= KEPT, "{kept} of {}", words.len());
    }
}
