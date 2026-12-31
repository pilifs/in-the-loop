//! A claim about few inputs is decided by trying them all. The inputs that a path's conditions leave are listed
//! ([`Blaster::list`]), and a gate is evaluated at all of them at once, 64 to a machine word ([`Trials::row`]). A call that
//! assumes those conditions is then answered from the gates' rows, and the solver is not asked. The cost is the size of the
//! circuits, whatever they compute: a product or a chain of divisions, which a solver may search for hours, is a few rows.
//!
//! What depends on anything but the listed inputs has no row. That may be a few free bits, as whether the JVM keeps an
//! `Integer` in its cache: each choice of them is tried as well ([`Trials::beside`]). Or it may have nothing to do with the
//! inputs, as where the JVM lays out an array: the solver is asked about those conditions alone, once. A call about
//! anything else goes to the solver as before, unless the other conditions leave none of the inputs already.
//!
//! Where the inputs are too many, some of them are drawn ([`Blaster::draw`]). One that a call is about answers it with yes,
//! which finds most wrong claims and most branches that can be taken. That there is none among them is no answer.

use std::cell::RefCell;
use std::collections::HashMap;

use super::{is_const, real_operation, Bits, Blaster, Def, Lit, Model, FALSE, TRUE};

/// The most inputs that are tried.
const INPUTS: usize = 4096;
/// The most choices of values that are looked through for inputs that satisfy the conditions.
const CHOICES: i128 = 1 << 16;
/// How many paths have their inputs listed, and how many have some drawn: a harness's guard leaves one, or a few where it has
/// an `or`.
const LISTS: usize = 8;
/// The room for the rows of the first list, in machine words: 128 MB. Each later one has half of the one before.
const ROOM: usize = 1 << 24;
/// How many free bits, tied to each other by conditions, are chosen beside the inputs, and through how many gates
/// conditions are followed to them.
const FREE: usize = 6;
const GATES: usize = 2000;
/// How many inputs are drawn where they are too many to list, and the room for the rows of the first such list: 32 MB.
const DRAWN: usize = 1024;
const DRAWN_ROOM: usize = 1 << 22;

/// The inputs that satisfy the conditions of a path, and the value of each gate asked for at each of them.
#[derive(Default)]
pub(super) struct Trials {
    /// The conditions. A call that assumes these first is about some of the inputs.
    under: Vec<Lit>,
    /// Whether these are only some of the inputs that satisfy them.
    drawn: bool,
    /// How many of the harness's parameters are listed, each in every input.
    words: usize,
    room: usize,
    count: usize,
    /// The variables of the listed inputs.
    inputs: Vec<usize>,
    /// Where each variable's row is, by number: [`UNKNOWN`], [`OTHER`], or the row's number and two.
    place: Vec<u32>,
    rows: Vec<u64>,
    /// How often something was compared at an input ([`Trials::says`], [`Trials::refuted`]).
    compared: u64,
}

const UNKNOWN: u32 = 0;
/// Depends on something that is not listed, or finds no room.
const OTHER: u32 = 1;

/// The square of bits turned over its diagonal: bit `i` of word `k` becomes bit `k` of word `i`.
fn turn(m: &mut [u64; 64]) {
    let (mut size, mut mask) = (32, 0xFFFF_FFFFu64);
    while size != 0 {
        let mut k = 0;
        while k < 64 {
            let differ = ((m[k] >> size) ^ m[k + size]) & mask;
            m[k] ^= differ << size;
            m[k + size] ^= differ;
            k = (k + size + 1) & !size;
        }
        size >>= 1;
        mask ^= mask << size;
    }
}

impl Trials {
    /// `count` inputs, each word's value in each of them.
    pub(super) fn of(words: &[(Bits, Vec<i64>)], count: usize, room: usize) -> Trials {
        let mut trials = Trials { count, words: words.len(), room, ..Trials::default() };
        trials.keep(TRUE as usize, vec![u64::MAX; count.div_ceil(64)]);
        for (word, values) in words {
            for (k, &l) in word.iter().enumerate().filter(|(_, &l)| !is_const(l)) {
                let v = l.unsigned_abs() as usize;
                if trials.place.get(v).is_none_or(|&p| p == UNKNOWN) {
                    let row = values.chunks(64).map(|some| some.iter().enumerate().fold(0, |row, (i, x)| row | u64::from((x >> k & 1 == 1) == (l > 0)) << i)).collect();
                    trials.keep(v, row);
                    trials.inputs.push(v);
                }
            }
        }
        trials
    }

    fn lanes(&self) -> usize {
        self.count.div_ceil(64)
    }

    fn at(&self, v: usize) -> u32 {
        self.place.get(v).copied().unwrap_or(UNKNOWN)
    }

    fn put(&mut self, v: usize, place: u32) {
        if self.place.len() <= v {
            self.place.resize(v + 1, UNKNOWN);
        }
        self.place[v] = place;
    }

    fn keep(&mut self, v: usize, row: Vec<u64>) {
        let place = if self.rows.len() + row.len() > self.room { OTHER } else { (self.rows.len() / self.lanes().max(1)) as u32 + 2 };
        if place != OTHER {
            self.rows.extend(row);
        }
        self.put(v, place);
    }

    /// Where the row of a variable's place begins, and whether its literal is the complement.
    fn start(&self, l: Lit) -> (usize, u64) {
        ((self.at(l.unsigned_abs() as usize) as usize - 2) * self.lanes(), if l < 0 { u64::MAX } else { 0 })
    }

    /// The gate's row, evaluated with those of the gates it depends on, or `None` where that is more than the inputs.
    pub(super) fn row(&mut self, b: &Blaster, l: Lit) -> Option<(usize, u64)> {
        let v = l.unsigned_abs() as usize;
        let mut stack = if self.at(v) == UNKNOWN { vec![v] } else { Vec::new() };
        while let Some(&v) = stack.last() {
            if self.at(v) != UNKNOWN {
                stack.pop();
                continue;
            }
            let lazy;
            let (few, many): ([Lit; 3], &[&Bits]) = match b.defs[v] {
                // What an array that may hold anything holds at a place ([`super::Read`]) is no input that was listed: two reads of
                // one place have one value, which a row for each would not say.
                Def::Input | Def::Word(_) | Def::Read(_) => {
                    self.put(v, OTHER);
                    continue;
                }
                Def::And(x, y) | Def::Xor(x, y) => ([x, y, TRUE], &[]),
                Def::Ite(c, x, y) => ([c, x, y], &[]),
                Def::Lazy(i) => {
                    let l = &b.lazy[i as usize];
                    lazy = [&l.a, &l.b];
                    ([TRUE; 3], &lazy)
                }
            };
            let from = few.iter().chain(many.iter().copied().flatten());
            let (mut other, before) = (false, stack.len());
            for of in from.map(|l| l.unsigned_abs() as usize) {
                match self.at(of) {
                    UNKNOWN => stack.push(of),
                    OTHER => other = true,
                    _ => {}
                }
            }
            // Each operand is evaluated first, also beside one without a row: a free bit is chosen with it.
            if stack.len() > before {
                continue;
            }
            if other {
                self.put(v, OTHER);
            } else {
                match b.defs[v] {
                    Def::And(x, y) => self.combine(v, [x, y, TRUE], |x, y, _| x & y),
                    Def::Xor(x, y) => self.combine(v, [x, y, TRUE], |x, y, _| x ^ y),
                    Def::Ite(c, x, y) => self.combine(v, [c, x, y], |c, x, y| c & x | !c & y),
                    Def::Lazy(i) => self.operate(b, i as usize),
                    Def::Input | Def::Word(_) | Def::Read(_) => unreachable!("not listed"),
                }
            }
        }
        (self.at(l.unsigned_abs() as usize) != OTHER).then(|| self.start(l))
    }

    fn combine(&mut self, v: usize, of: [Lit; 3], gate: impl Fn(u64, u64, u64) -> u64) {
        let (lanes, [(x, not_x), (y, not_y), (z, not_z)]) = (self.lanes(), of.map(|l| self.start(l)));
        let rows = &self.rows;
        let row = (0..lanes).map(|i| gate(rows[x + i] ^ not_x, rows[y + i] ^ not_y, rows[z + i] ^ not_z)).collect();
        self.keep(v, row);
    }

    /// A word's values at 64 inputs, sign-extended.
    pub(super) fn values(&self, word: &Bits, lane: usize) -> [u64; 64] {
        let mut values = [0; 64];
        for (k, value) in values.iter_mut().enumerate() {
            let (at, not) = self.start(word[k.min(word.len() - 1)]);
            *value = self.rows[at + lane] ^ not;
        }
        turn(&mut values);
        values
    }

    /// The rows of an operation left to the solver: the real operation at every input.
    fn operate(&mut self, b: &Blaster, i: usize) {
        let l = &b.lazy[i];
        let (mut first, mut second) = (Vec::new(), Vec::new());
        for lane in 0..self.lanes() {
            let (x, y) = (self.values(&l.a, lane), self.values(&l.b, lane));
            let (mut q, mut r) = ([0; 64], [0; 64]);
            for k in 0..64 {
                let (one, other) = real_operation(l.op, l.a.len(), x[k] as i64, y[k] as i64);
                (q[k], r[k]) = (one as u64, other as u64);
            }
            turn(&mut q);
            turn(&mut r);
            first.push(q);
            second.push(r);
        }
        // A shared quotient's bits are another operation's.
        let own = if l.shared { &[][..] } else { &l.q[..] };
        for (bits, values) in [(own, first), (&l.r[..], second)] {
            for (k, &bit) in bits.iter().enumerate().filter(|(_, &bit)| !is_const(bit)) {
                if self.at(bit as usize) == UNKNOWN {
                    self.keep(bit as usize, values.iter().map(|lane| lane[k]).collect());
                }
            }
        }
    }

    /// The inputs that make every condition true, as far as those with a row say, one bit each, and the conditions that
    /// have none.
    pub(super) fn left(&mut self, b: &Blaster, conditions: &[Lit]) -> (Vec<u64>, Vec<Lit>) {
        let lanes = self.lanes();
        // The last word may have room for more inputs. What it holds there is the input of zeros, which the conditions
        // judge as they do any other.
        let (mut left, mut others) = (vec![u64::MAX; lanes], Vec::new());
        for &l in conditions {
            match self.row(b, l) {
                Some((at, not)) => left.iter_mut().zip(&self.rows[at..at + lanes]).for_each(|(left, row)| *left &= row ^ not),
                None => others.push(l),
            }
        }
        (left, others)
    }

    /// Whether one of some literals is true at each of the inputs, as far as they depend on nothing else.
    fn says(&mut self, b: &Blaster, some: &[Lit]) -> bool {
        let Some(rows) = some.iter().map(|&l| self.row(b, l)).collect::<Option<Vec<_>>>() else { return true };
        self.compared += self.count as u64;
        (0..self.count).all(|i| rows.iter().any(|&(at, not)| (self.rows[at + i / 64] ^ not) >> (i % 64) & 1 == 1))
    }

    /// The words' values at the first input that makes every condition true and of which they are not what `holds` says. `None`
    /// where there is none, and where a condition or a word depends on anything but the inputs.
    fn refuted(&mut self, b: &Blaster, conditions: &[Lit], words: &[&Bits], holds: &dyn Fn(&[i64]) -> bool) -> Option<Vec<i64>> {
        // One condition without a row is enough for no answer. The rows of the others need not be read.
        if conditions.iter().any(|&l| self.at(l.unsigned_abs() as usize) == OTHER) {
            return None;
        }
        let (left, others) = self.left(b, conditions);
        if !others.is_empty() || words.iter().flat_map(|word| word.iter()).any(|&l| self.row(b, l).is_none()) {
            return None;
        }
        self.compared += (0..self.count).filter(|i| left[i / 64] >> (i % 64) & 1 == 1).count() as u64;
        left.into_iter().enumerate().filter(|(_, left)| *left != 0).find_map(|(lane, left)| {
            let values: Vec<[u64; 64]> = words.iter().map(|word| self.values(word, lane)).collect();
            let some = (0..64).filter(|i| left >> i & 1 == 1 && lane * 64 + i < self.count);
            some.map(|i| values.iter().map(|word| word[i] as i64).collect::<Vec<_>>()).find(|values| !holds(values))
        })
    }

    /// The bits that are not listed which a literal depends on, and whether it depends on a listed input too. `None` where
    /// they are far away.
    fn free(&self, b: &Blaster, l: Lit) -> Option<(Vec<usize>, bool)> {
        let (mut stack, mut seen) = (vec![l.unsigned_abs() as usize], std::collections::HashSet::new());
        let (mut free, mut listed) = (Vec::new(), false);
        while let Some(v) = stack.pop() {
            if self.at(v) > OTHER {
                listed |= v != TRUE as usize;
                continue;
            }
            if !seen.insert(v) {
                continue;
            }
            match b.defs[v] {
                Def::Input => free.push(v),
                Def::And(x, y) | Def::Xor(x, y) => stack.extend([x, y].map(|l| l.unsigned_abs() as usize)),
                Def::Ite(c, x, y) => stack.extend([c, x, y].map(|l| l.unsigned_abs() as usize)),
                // A read is no free bit: it is chosen together with every other read of its place.
                Def::Lazy(_) | Def::Word(_) | Def::Read(_) => return None,
            }
            if seen.len() > GATES {
                return None;
            }
        }
        Some((free, listed))
    }

    /// The row of a literal where the free bits are chosen: those in `rows`, which gains every gate between.
    fn chosen(&self, b: &Blaster, rows: &mut HashMap<usize, Vec<u64>>, l: Lit) -> Vec<u64> {
        let v = l.unsigned_abs() as usize;
        let row = if self.at(v) > OTHER {
            let (at, _) = self.start(v as Lit);
            self.rows[at..at + self.lanes()].to_vec()
        } else if let Some(row) = rows.get(&v) {
            row.clone()
        } else {
            let mut of = |l| self.chosen(b, rows, l);
            let row = match b.defs[v] {
                Def::And(x, y) => of(x).iter().zip(of(y)).map(|(x, y)| x & y).collect(),
                Def::Xor(x, y) => of(x).iter().zip(of(y)).map(|(x, y)| x ^ y).collect(),
                Def::Ite(c, x, y) => of(c).iter().zip(of(x).iter().zip(of(y))).map(|(c, (x, y))| c & x | !c & y).collect(),
                _ => unreachable!("a gate between the inputs and free bits"),
            };
            rows.insert(v, row);
            rows[&v].clone()
        };
        if l > 0 { row } else { row.iter().map(|lane| !lane).collect() }
    }

    /// The conditions without a row, by the free bits they share.
    fn beside(&self, b: &Blaster, others: &[Lit]) -> Option<Vec<Beside>> {
        let mut groups: Vec<Beside> = Vec::new();
        for &l in others {
            let (bits, listed) = self.free(b, l)?;
            let mut group = Beside { bits, conditions: vec![l], listed };
            groups.retain_mut(|other| {
                let apart = !other.bits.iter().any(|v| group.bits.contains(v));
                if !apart {
                    group.bits.append(&mut other.bits);
                    group.conditions.append(&mut other.conditions);
                    group.listed |= other.listed;
                }
                apart
            });
            group.bits.sort_unstable();
            group.bits.dedup();
            if group.listed && group.bits.len() > FREE {
                return None;
            }
            groups.push(group);
        }
        Some(groups)
    }

    /// For each choice of a group's bits the inputs at which its conditions hold.
    fn choices(&self, b: &Blaster, group: &Beside) -> Vec<Vec<u64>> {
        (0..1usize << group.bits.len()).map(|choice| {
            let mut rows = group.bits.iter().enumerate().map(|(k, &v)| (v, vec![if choice >> k & 1 == 1 { u64::MAX } else { 0 }; self.lanes()])).collect();
            group.conditions.iter().fold(vec![u64::MAX; self.lanes()], |held, &l| held.iter().zip(self.chosen(b, &mut rows, l)).map(|(x, y)| x & y).collect())
        }).collect()
    }

    /// An input that makes every assumption true, with the free bits as they are chosen beside it and the conditions left
    /// that have nothing to do with it, or that there is none. `None` where the rows do not say.
    fn answer(&mut self, b: &Blaster, assumptions: &[Lit]) -> Option<Option<Found>> {
        let (mut left, others) = self.left(b, assumptions);
        if left.iter().all(|&lane| lane == 0) {
            return Some(None);
        }
        let (tied, apart): (Vec<_>, Vec<_>) = self.beside(b, &others)?.into_iter().partition(|group| group.bits.len() <= FREE);
        let tied: Vec<_> = tied.into_iter().map(|group| (self.choices(b, &group), group.bits)).collect();
        for (choices, _) in &tied {
            for (lane, left) in left.iter_mut().enumerate() {
                *left &= choices.iter().fold(0, |any, choice| any | choice[lane]);
            }
        }
        let Some(lane) = left.iter().position(|&lane| lane != 0) else { return Some(None) };
        let bit = left[lane].trailing_zeros() as usize;
        let chosen = tied.iter().flat_map(|(choices, bits)| {
            let choice = choices.iter().position(|choice| choice[lane] >> bit & 1 == 1).expect("one of them holds there");
            bits.iter().enumerate().map(move |(k, &v)| (v, choice >> k & 1 == 1))
        }).collect();
        Some(Some(Found { input: lane * 64 + bit, chosen, apart }))
    }
}

/// Conditions that depend on some free bits, and whether they depend on a listed input too.
struct Beside {
    bits: Vec<usize>,
    conditions: Vec<Lit>,
    listed: bool,
}

/// A listed input that satisfies a call's assumptions.
struct Found {
    input: usize,
    chosen: Vec<(usize, bool)>,
    /// What has nothing to do with the input, and needs an answer of its own.
    apart: Vec<Beside>,
}

impl Blaster {
    fn lists(&self, drawn: bool) -> usize {
        self.trials.iter().filter(|t| t.drawn == drawn).count()
    }

    /// Lists the inputs that satisfy `conditions` where they are few, as far as the conditions bound each of the `words`
    /// by itself. How many there are, where that is every one of the words in all, with nothing else in the conditions.
    pub(in super::super) fn list(&mut self, conditions: &[Lit], words: &[Bits]) -> Option<usize> {
        if self.words || self.transcript.is_some() || self.lists(false) == LISTS {
            return None;
        }
        let bounds = self.bounds(conditions);
        let mut few: Vec<(Bits, Vec<i64>)> = Vec::new();
        for word in words {
            if !self.is_input(word) {
                continue;
            }
            let (low, high) = self.limits_under(&bounds, word);
            if high - low < CHOICES {
                few.push((word.clone(), (low as i64..=high as i64).filter(|&v| can_be(word, v)).collect()));
            }
        }
        few.sort_by_key(|(_, values)| values.len());
        // Once the prefix exceeds the budget it must stay over it. A wrapped count of zero
        // would let an empty list answer that no input satisfies the conditions.
        let mut choices = 1i128;
        few.retain(|(_, values)| {
            choices = choices.saturating_mul(values.len().max(1) as i128);
            choices <= CHOICES
        });
        let count = few.iter().map(|(_, values)| values.len()).product::<usize>();
        if few.is_empty() || few.len() < words.len() && count == 1 || self.trials.iter().any(|t| !t.drawn && t.words >= few.len() && conditions.starts_with(&t.under)) {
            return None;
        }
        // Every choice of a value for each word, as numbers in a mixed base, and of those the ones the conditions allow.
        let every = |inputs: &[usize]| -> Vec<(Bits, Vec<i64>)> {
            let mut stride = 1;
            few.iter().map(|(word, values)| {
                let chosen = inputs.iter().map(|i| values[i / stride % values.len()]).collect();
                stride *= values.len();
                (word.clone(), chosen)
            }).collect()
        };
        let (left, others) = Trials::of(&every(&(0..count).collect::<Vec<_>>()), count, ROOM).left(self, conditions);
        let allowed: Vec<usize> = (0..count).filter(|i| left[i / 64] >> (i % 64) & 1 == 1).collect();
        if allowed.len() > INPUTS {
            return None;
        }
        self.listed += allowed.len() as u64;
        let room = ROOM >> self.lists(false);
        self.trials.push(Trials { under: conditions.to_vec(), ..Trials::of(&every(&allowed), allowed.len(), room) });
        (few.len() == words.len() && others.is_empty()).then_some(allowed.len())
    }

    /// Draws some of the inputs that satisfy `conditions`, by the ranges that these leave each of the `words`. An input that is
    /// written as cycles is drawn part by part.
    pub(in super::super) fn draw(&mut self, conditions: &[Lit], words: &[Bits]) {
        if self.words || self.transcript.is_some() || self.lists(true) == LISTS || self.trials.iter().any(|t| t.drawn && conditions.starts_with(&t.under)) {
            return;
        }
        let bounds = self.bounds(conditions);
        let parts: Vec<Bits> = words.iter().flat_map(|word| self.parts_of(word)).collect();
        let drawn: Vec<(Bits, Vec<i64>)> = parts.into_iter().enumerate().map(|(stream, part)| {
            let range = self.limits_under(&bounds, &part);
            (part, some_of(range, DRAWN, stream as u64))
        }).collect();
        if drawn.is_empty() {
            return;
        }
        let room = DRAWN_ROOM >> self.lists(true);
        let (left, _) = Trials::of(&drawn, DRAWN, room).left(self, conditions);
        let allowed: Vec<usize> = (0..DRAWN).filter(|i| left[i / 64] >> (i % 64) & 1 == 1).collect();
        if !allowed.is_empty() {
            let drawn: Vec<(Bits, Vec<i64>)> = drawn.into_iter().map(|(part, values)| (part, allowed.iter().map(|&i| values[i]).collect())).collect();
            self.trials.push(Trials { under: conditions.to_vec(), drawn: true, ..Trials::of(&drawn, allowed.len(), room) });
        }
    }

    /// The answer to a call that is about listed inputs, where they settle it, or about one that was drawn. After a yes the
    /// last model is the first of them that makes every assumption true.
    pub(in super::super) fn tried(&mut self, assumptions: &[Lit]) -> Option<bool> {
        [false, true].into_iter().find_map(|drawn| {
            let i = self.trials.iter().rposition(|t| t.drawn == drawn && assumptions.starts_with(&t.under))?;
            self.tried_in(i, assumptions)
        })
    }

    fn tried_in(&mut self, i: usize, assumptions: &[Lit]) -> Option<bool> {
        let started = std::time::Instant::now();
        let mut trials = std::mem::take(&mut self.trials);
        let answer = trials[i].answer(self, assumptions);
        self.trials = trials;
        self.evaluating += started.elapsed();
        let (found, drawn) = (answer?, self.trials[i].drawn);
        if !drawn {
            self.tries += 1;
        } else if found.is_none() {
            return None;
        }
        let Some(Found { input, mut chosen, apart }) = found else { return Some(false) };
        for group in apart {
            match self.apart(group)? {
                Some(values) => chosen.extend(values),
                None => return Some(false),
            }
        }
        let mut model = Model { trial: Some((i as u32, input as u32)), ..Model::default() };
        let trials = &self.trials[i];
        for &v in &trials.inputs {
            let (at, _) = trials.start(v as Lit);
            model.set(v, trials.rows[at + input / 64] >> (input % 64) & 1 == 1);
        }
        for (v, value) in chosen {
            model.set(v, value);
        }
        self.point = Some(RefCell::new(model));
        (self.at_hand, self.together) = (None, None);
        self.hits += u64::from(drawn);
        Some(true)
    }

    /// Values of free bits that satisfy conditions about nothing else, or that there are none. `None` where the solver
    /// does not answer. The same conditions are asked once.
    fn apart(&mut self, group: Beside) -> Option<Option<Vec<(usize, bool)>>> {
        if let Some(known) = self.apart.get(&group.conditions) {
            return Some(known.clone());
        }
        let values = self.solve_with(&group.conditions)?.then(|| group.bits.iter().map(|&v| (v, self.value(v as Lit))).collect::<Vec<_>>());
        self.apart.insert(group.conditions, values.clone());
        Some(values)
    }

    /// The first fact given to the solver ([`Blaster::fact`]) that is wrong at an input that was listed or drawn.
    pub(super) fn wrong_fact(&mut self) -> Option<Vec<Lit>> {
        let mut trials = std::mem::take(&mut self.trials);
        let found = self.facts.iter().find(|fact| trials.iter_mut().any(|trials| !trials.says(self, fact))).cloned();
        self.trials = trials;
        found
    }

    /// How often a step, a note or a fact was compared with real arithmetic at an input.
    pub fn step_checks(&self) -> u64 {
        self.trials.iter().map(|trials| trials.compared).sum()
    }

    /// The words' values at an input that was listed or drawn and makes every condition true, where they are not what `holds`
    /// says of them ([`Trials::refuted`]).
    pub(in super::super) fn refuted(&mut self, conditions: &[Lit], words: &[&Bits], holds: impl Fn(&[i64]) -> bool) -> Option<Vec<i64>> {
        let mut trials = std::mem::take(&mut self.trials);
        let found = trials.iter_mut().find_map(|trials| trials.refuted(self, conditions, words, &holds));
        self.trials = trials;
        found
    }

    /// The values that a word has at the inputs that were listed or drawn and make every condition true, as far as these depend
    /// on the inputs. There may be none. `None` where it has more than so many values, or where nothing is known of it.
    pub(in super::super) fn some_values(&mut self, conditions: &[Lit], word: &Bits, most: usize) -> Option<Vec<i64>> {
        let (mut found, mut trials) = (std::collections::BTreeSet::new(), std::mem::take(&mut self.trials));
        let mut known = false;
        for trials in &mut trials {
            let (left, _) = trials.left(self, conditions);
            if word.iter().any(|&l| trials.row(self, l).is_none()) {
                continue;
            }
            known = true;
            for (lane, left) in left.into_iter().enumerate().filter(|(_, left)| *left != 0) {
                let values = trials.values(word, lane);
                found.extend((0..64).filter(|i| left >> i & 1 == 1 && lane * 64 + i < trials.count).map(|i| values[i] as i64));
                if found.len() > most {
                    break;
                }
            }
        }
        self.trials = trials;
        (known && found.len() <= most).then(|| found.into_iter().collect())
    }

    /// The value of a literal in a model that is a listed input, from its row.
    pub(super) fn at_trial(&mut self, (list, input): (u32, u32), l: Lit) -> Option<bool> {
        let mut trials = std::mem::take(&mut self.trials);
        let row = trials[list as usize].row(self, l).map(|(at, not)| (trials[list as usize].rows[at + input as usize / 64] ^ not) >> (input % 64) & 1 == 1);
        self.trials = trials;
        row
    }
}

/// Some values of words that are inputs, to try literals with.
pub(in super::super) struct Tries(Trials);

impl Tries {
    pub(in super::super) fn of(words: &[(Bits, Vec<i64>)]) -> Tries {
        let count = words.iter().map(|(_, values)| values.len()).min().unwrap_or(0);
        Tries(Trials::of(words, count, DRAWN_ROOM))
    }

    /// Whether one of them makes every literal true. A literal that depends on more says nothing.
    pub(in super::super) fn make(&mut self, b: &Blaster, lits: &[Lit]) -> bool {
        let (left, _) = self.0.left(b, lits);
        (0..self.0.count).any(|i| left[i / 64] >> (i % 64) & 1 == 1)
    }
}

/// So many numbers of a range, the same ones every time for a stream. The first quarter are at its ends, about zero or beside a
/// power of two, where arithmetic changes. The next are of every size alike, and the other half are any of the range.
pub(in super::super) fn some_of((low, high): (i128, i128), count: usize, stream: u64) -> Vec<i64> {
    let mut state = stream.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ 0x2545_F491_4F6C_DD1D;
    // splitmix64
    let mut next = move || {
        state = state.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let z = (state ^ (state >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        let z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        i128::from(z ^ (z >> 31))
    };
    (0..count).map(|i| {
        let (which, by, any) = (next(), next(), next());
        let near = by % 5 - 2;
        let sign = if which >> 32 & 1 == 0 { 1 } else { -1 };
        let value = match (4 * i / count, which % 4) {
            (0, 0) => if sign > 0 { low + near.abs() } else { high - near.abs() },
            (0, 1) => near,
            (0, _) => sign * (1 << (any % 64)) + near,
            (1, _) => sign * (any >> (by % 64)),
            _ => low + (any << 64 | by).rem_euclid(high - low + 1),
        };
        value.clamp(low, high) as i64
    }).collect()
}

/// Whether the word can have the value at all: its constant bits, and the ones that are one variable.
pub(super) fn can_be(word: &Bits, value: i64) -> bool {
    let bit = |k: usize| value >> k & 1 == 1;
    word.iter().enumerate().all(|(k, &l)| match l {
        TRUE => bit(k),
        FALSE => !bit(k),
        l => word[..k].iter().position(|m| m.abs() == l.abs()).is_none_or(|j| (bit(j) == bit(k)) == (word[j] == l)),
    })
}

/// Words at every choice of values for some inputs, for a test that compares them with numbers.
#[cfg(test)]
pub(super) struct AtAll {
    trials: Trials,
    pub(super) count: usize,
}

#[cfg(test)]
impl AtAll {
    /// Every choice of one value for each input, the first input's changing slowest, and the values it has in each.
    pub(super) fn of(inputs: &[(&Bits, Vec<i64>)]) -> (AtAll, Vec<Vec<i64>>) {
        let count: usize = inputs.iter().map(|(_, values)| values.len()).product();
        let mut each = count;
        let columns: Vec<Vec<i64>> = inputs.iter().map(|(_, values)| {
            each /= values.len();
            (0..count).map(|k| values[k / each % values.len()]).collect()
        }).collect();
        let words: Vec<(Bits, Vec<i64>)> = inputs.iter().zip(&columns).map(|((word, _), column)| ((*word).clone(), column.clone())).collect();
        (AtAll { trials: Trials::of(&words, count, usize::MAX), count }, columns)
    }

    /// The word's signed value in each choice.
    pub(super) fn values(&mut self, b: &Blaster, word: &Bits) -> Vec<i64> {
        for &l in word {
            self.trials.row(b, l).expect("a word of the inputs");
        }
        (0..self.count).step_by(64).flat_map(|from| self.trials.values(word, from / 64)).take(self.count).map(|v| v as i64).collect()
    }

    /// Whether every one of the literals holds in each choice.
    pub(super) fn hold(&mut self, b: &Blaster, all: &[Lit]) -> Vec<bool> {
        let (left, others) = self.trials.left(b, all);
        assert!(others.is_empty(), "{others:?} depend on more");
        (0..self.count).map(|k| left[k / 64] >> (k % 64) & 1 == 1).collect()
    }
}

#[cfg(test)]
mod tests {
    use super::super::cycles::{Shape, Unit};
    use super::*;

    /// Two inputs, `x` from -20 to 43 and `y` from -3 to 7, by comparisons as a guard makes them.
    fn few(b: &mut Blaster) -> (Bits, Bits, Vec<Lit>) {
        let (x, y) = (b.fresh(32), b.fresh(64));
        let mut guard = Vec::new();
        for (word, low, high) in [(&x, -20, 43), (&y, -3, 7)] {
            let (low, high) = (b.constant(low, word.len()), b.constant(high, word.len()));
            guard.extend([b.sle(&low, word), b.sle(word, &high)]);
        }
        (x, y, guard)
    }

    /// Words of every gate and operation, with what they are on numbers.
    #[allow(clippy::type_complexity)]
    fn words(b: &mut Blaster, x: &Bits, y: &Bits) -> Vec<(Bits, fn(i64, i64) -> i64)> {
        let wide = b.sext(x, 64);
        let (six, three) = (b.constant(6, 64), b.constant(3, 32));
        let above = b.add(y, &six);
        let product = b.mul_lazy(&wide, y);
        let (quotient, left) = b.sdivrem_lazy(&product, &above);
        let (third, _) = b.sdivrem_lazy(x, &three);
        let less = b.slt(&wide, y);
        let smaller = b.ite_bits(less, &wide, y);
        let moved = b.shl(&wide, &b.trunc(&above, 32));
        let mixed = b.xor_bits(&moved, &quotient);
        vec![
            (above, |_, y| y + 6),
            (product, |x, y| x * y),
            (quotient, |x, y| x * y / (y + 6)),
            (left, |x, y| x * y % (y + 6)),
            (third, |x, _| x / 3),
            (smaller, |x, y| x.min(y)),
            (mixed, |x, y| x << (y + 6) ^ x * y / (y + 6)),
        ]
    }

    #[test]
    fn a_square_of_bits_is_turned_over_its_diagonal() {
        for (word, bit) in [(0, 0), (0, 63), (63, 0), (17, 40), (31, 32), (63, 63)] {
            let mut m = [0; 64];
            m[word] = 1 << bit;
            turn(&mut m);
            assert!(m.iter().enumerate().all(|(k, &row)| row == if k == bit { 1 << word } else { 0 }), "{word} {bit}");
        }
    }

    /// At every input each word has the value the JVM computes, and a call for that very input finds it.
    #[test]
    fn a_row_holds_the_real_value_at_every_input() {
        let mut b = Blaster::new();
        let (x, y, guard) = few(&mut b);
        assert_eq!(b.list(&guard, &[x.clone(), y.clone()]), Some(64 * 11));
        let words = words(&mut b, &x, &y);
        for (m, n) in (-20..44).flat_map(|m| (-3..8).map(move |n| (m, n))) {
            let mut call = guard.clone();
            for (word, value) in [(&x, m), (&y, n)] {
                let value = b.constant(value, word.len());
                call.push(b.eq(word, &value));
            }
            assert_eq!(b.tried(&call), Some(true));
            let mut model = b.snapshot();
            for (word, real) in &words {
                let read = |of: &mut dyn FnMut(Lit) -> bool| word.iter().enumerate().fold(0u64, |v, (k, &l)| v | u64::from(of(l)) << k);
                let mask = u64::MAX >> (64 - word.len());
                let real = real(m, n) as u64 & mask;
                assert_eq!(read(&mut |l| b.holds(&mut model, l)), real, "by its row at ({m}, {n})");
                assert_eq!(read(&mut |l| b.value(l)), real, "by its gates at ({m}, {n})");
            }
        }
        assert_eq!(b.solves, 0);
    }

    /// Whatever is asked of the listed inputs, with free bits and conditions apart from them, the answer is the solver's
    /// own, and the model is one.
    #[test]
    fn a_call_has_the_answer_of_the_solver() {
        let mut b = Blaster::new();
        let (x, y, guard) = few(&mut b);
        b.list(&guard, &[x.clone(), y.clone()]).unwrap();
        let words = words(&mut b, &x, &y);
        let (flag, other, layout) = (b.var(), b.var(), b.fresh(20));
        let mut asked: Vec<Lit> = Vec::new();
        for (k, (word, _)) in words.iter().enumerate() {
            let other = &words[(k + 3) % words.len()].0;
            let c = b.constant([5, -7, 1, 0, 9, 3, -64][k], word.len());
            asked.extend([b.slt(word, &c), b.eq(word, &c)]);
            if other.len() == word.len() {
                asked.push(b.eq(word, other));
            }
        }
        let kept = b.and(flag, asked[1]);
        let either = b.xor(other, asked[4]);
        let tied = b.and(flag, other);
        let [far, near] = [700_000, 9].map(|n| b.constant(n, 20));
        let (beyond, before) = (b.ult(&far, &layout), b.ult(&layout, &near));
        asked.extend([kept, either, tied, flag, layout[0], layout[4], beyond, before, beyond, before]);
        let mut random = 0x9E37_79B9_7F4A_7C15u64;
        let (mut yes, mut no) = (0, 0);
        for _ in 0..400 {
            let mut call = guard.clone();
            for _ in 0..4 {
                random ^= random << 13;
                random ^= random >> 7;
                random ^= random << 17;
                let l = asked[(random >> 20) as usize % asked.len()];
                call.push(if random >> 50 & 1 == 1 { l } else { -l });
            }
            let answer = b.tried(&call).expect("nothing here is too far away");
            if answer {
                assert!(call.iter().all(|&l| b.value(l)), "{call:?}");
            }
            *if answer { &mut yes } else { &mut no } += 1;
            assert_eq!(super::super::tests::solve_refined(&mut b, &call), Some(answer), "{call:?}");
        }
        assert!(yes > 50 && no > 50, "{yes} yes, {no} no");
    }

    /// Any condition of the guard leaves inputs out, not only a bound. A call without the guard, too many inputs and a
    /// word that no condition bounds are the solver's to answer.
    #[test]
    fn only_a_call_about_the_listed_inputs_is_answered() {
        let mut b = Blaster::new();
        let (x, y, mut guard) = few(&mut b);
        let [seven, three] = [7, 3].map(|n| b.constant(n, 32));
        let (_, left) = b.sdivrem_lazy(&x, &seven);
        guard.push(b.eq(&left, &three));
        assert_eq!(b.list(&guard, &[x.clone(), y.clone()]), Some(6 * 11), "3, 10, 17, 24, 31 and 38");
        let even = [guard.clone(), vec![-x[0], x[2]]].concat();
        assert_eq!(b.tried(&even), Some(true));
        assert_eq!(b.eval(&x), 38);
        let zero = b.is_zero(&x);
        assert_eq!(b.tried(&[guard.clone(), vec![zero]].concat()), Some(false), "the input that fills the last word is judged too");
        assert_eq!(b.tried(&guard[1..]), None, "a condition is missing");
        let z = b.fresh(32);
        let third = b.slt(&z, &x);
        assert_eq!(b.tried(&[guard.clone(), vec![third]].concat()), None, "z is not listed");
        assert_eq!(b.tried(&[guard.clone(), vec![third, x[0], -x[0]]].concat()), Some(false), "whatever z is");

        let mut b = Blaster::new();
        let (x, y, guard) = few(&mut b);
        let z = b.fresh(32);
        let wide = [b.constant(0, 32), b.constant(INPUTS as i64, 32)];
        let many = [b.sle(&wide[0], &z), b.sle(&z, &wide[1])];
        assert_eq!(b.list(&many, std::slice::from_ref(&z)), None, "one too many");
        assert_eq!(b.list(&guard, &[x.clone(), y, z]), None, "nothing bounds z");
        let both = [guard, vec![x[31], -x[31]]].concat();
        assert_eq!(b.tried(&both), Some(false), "the other two are listed all the same");
    }

    /// Of too many inputs to list, one that was drawn answers a call with yes and is a model of it. That none of them
    /// satisfies it leaves the call open, also where nothing at all does.
    #[test]
    fn a_drawn_input_says_yes_and_none_of_them_says_nothing() {
        let mut b = Blaster::new();
        let (x, y, z) = (b.fresh(32), b.fresh(64), b.fresh(32));
        let [low, high, seven, three, one] = [-1_500_000, 1_500_000, 7, 3, 123_457].map(|n| b.constant(n, 32));
        let guard = vec![b.sle(&low, &x), b.sle(&x, &high), b.sle(&low, &z), b.sle(&z, &high)];
        assert_eq!(b.list(&guard, &[x.clone(), y.clone(), z.clone()]), None, "too many");
        b.draw(&guard, &[x.clone(), y.clone(), z.clone()]);
        let (_, left) = b.sdivrem_lazy(&x, &seven);
        let wide = b.sext(&x, 64);
        let common = [b.eq(&left, &three), b.slt(&y, &wide)];
        let call = [guard.clone(), common.to_vec()].concat();
        assert_eq!(b.tried(&call), Some(true));
        assert!(call.iter().all(|&l| b.value(l)));
        assert_eq!((b.eval(&x) as i32).rem_euclid(7), 3, "and at that input it is the real remainder");
        for (less, more) in [(&x, &z), (&z, &x)] {
            let less = b.slt(less, more);
            assert_eq!(b.tried(&[guard.clone(), vec![less]].concat()), Some(true), "two inputs of one range do not go together");
        }
        assert_eq!((b.hits, b.tries), (3, 0));

        let rare = b.eq(&x, &one);
        assert_eq!(b.tried(&[guard.clone(), vec![rare]].concat()), None, "which one input does that was not drawn");
        assert_eq!(b.tried(&[guard.clone(), vec![x[0], -x[0]]].concat()), None, "which none does");
        assert_eq!(b.tried(&[guard[1..].to_vec(), common.to_vec()].concat()), None, "a condition is missing");
        assert_eq!(b.hits, 3);
        assert_eq!((super::super::tests::solve_refined(&mut b, &[guard, vec![rare]].concat()), b.eval(&x)), (Some(true), 123_457));
    }

    /// An int and a long that are written as cycles are drawn part by part, and what the parts make is what the model says
    /// of the input.
    #[test]
    fn an_input_in_cycles_is_drawn_by_its_parts() {
        for width in [32, 64] {
            let mut b = Blaster::new();
            let shape = Shape { units: vec![Unit { size: 60, constant: 5, words: Vec::new() }], size: 1461, offset: -300 };
            let (word, said) = b.cycled(64, &shape, (-900_000_000, 1_200_000_000));
            let x = if width == 32 { b.narrowed(&word) } else { word };
            b.draw(&said, std::slice::from_ref(&x));
            let (thirteen, twelve, zero) = (b.constant(13, width), b.constant(12, width), b.constant(0, width));
            let (_, left) = b.sdivrem_lazy(&x, &thirteen);
            let call = [said.clone(), vec![b.eq(&left, &twelve)]].concat();
            assert_eq!(b.tried(&call), Some(true), "{width}");
            let found = if width == 32 { i64::from(b.eval(&x) as i32) } else { b.eval(&x) };
            assert_eq!((found % 13, (-900_000_000..=1_200_000_000).contains(&found)), (12, true), "{width}: {found}");
            let below = b.slt(&x, &zero);
            assert_eq!(b.tried(&[call, vec![below]].concat()), None, "a remainder has the side of its dividend");
        }
    }

    /// What is drawn is in the range, has its ends, zero and numbers of every size in it, and is the same every time.
    #[test]
    fn numbers_are_drawn_from_all_over_a_range() {
        for (low, high) in [(i64::MIN, i64::MAX), (i32::MIN.into(), i32::MAX.into()), (-1_500_000, 1_499_999), (7, 7), (0, 1460), (i64::MAX - 1, i64::MAX)] {
            let some = some_of((low.into(), high.into()), DRAWN, 3);
            assert!(some.iter().all(|v| (low..=high).contains(v)));
            assert!(some.contains(&low) && some.contains(&high) && (low > 0 || some.contains(&0)), "{low} to {high}");
            assert_eq!(some, some_of((low.into(), high.into()), DRAWN, 3));
        }
        let some = some_of((i64::MIN.into(), i64::MAX.into()), DRAWN, 0);
        assert!((4..63).all(|k| some.iter().any(|v| v.unsigned_abs().checked_ilog2() == Some(k))), "one of every size");
        assert_ne!(some, some_of((i64::MIN.into(), i64::MAX.into()), DRAWN, 1), "two inputs do not go together");
    }

    /// The values that a word has where the conditions hold, and one where it is not what it is said to be. Nothing is said of a
    /// word that has more, or that depends on something else.
    #[test]
    fn the_drawn_inputs_say_what_a_word_can_be() {
        let mut b = Blaster::new();
        let (x, other) = (b.fresh(32), b.fresh(32));
        b.draw(&[], std::slice::from_ref(&x));
        let three = b.constant(3, 32);
        let left = b.and_bits(&x, &three);
        let odd = left[0];
        assert_eq!(b.some_values(&[], &left, 4), Some(vec![0, 1, 2, 3]));
        assert_eq!(b.some_values(&[odd], &left, 4), Some(vec![1, 3]));
        assert_eq!((b.some_values(&[odd], &left, 1), b.some_values(&[], &other, DRAWN)), (None, None));
        assert_eq!(b.refuted(&[], &[&left], |v| v[0] != 2), Some(vec![2]));
        assert_eq!((b.refuted(&[odd], &[&left], |v| v[0] != 2), b.refuted(&[], &[&other], |_| false)), (None, None));
        let [mut some, mut none] = [vec![5, 8], vec![5, 7]].map(|values| Tries::of(&[(other.clone(), values)]));
        assert!(some.make(&b, &[other[3]]) && !none.make(&b, &[other[3]]));
    }

    /// A condition known to depend on something else ends the comparison before the rows of the others are read. Without it
    /// they are read, and the wrong value is found.
    // guards: esc-b8c23b919410495f9d13821d0869c99c
    #[test]
    fn a_condition_without_a_row_spares_the_others() {
        let mut b = Blaster::new();
        let (x, other) = (b.fresh(32), b.fresh(32));
        b.draw(&[], std::slice::from_ref(&x));
        assert_eq!(b.refuted(&[other[0]], &[&x], |_| false), None);
        let three = b.constant(3, 32);
        let small = b.slt(&x, &three);
        assert_eq!(b.refuted(&[small, other[0]], &[&x], |_| false), None);
        assert_eq!(b.trials[0].at(small.unsigned_abs() as usize), UNKNOWN);
        assert!(b.refuted(&[small], &[&x], |_| false).is_some_and(|values| values[0] < 3));
    }
}
