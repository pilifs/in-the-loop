//! An input written as cycles and a position in one: `x = size * cycles + position + offset`. Date arithmetic repeats every
//! 146,097 days, so a year is `400 * cycles` and something that depends on the position alone. As sums, the cycles cancel
//! or come back as themselves. What is left is a function of the position, which has few values: it is tried at every one
//! of them ([`Blaster::at_every_position`]), as the inputs of a claim about few are ([`super::trials`]). A day some days
//! off is at a position and a word of few values more, which are tried along with it ([`Blaster::note_few`]).

use super::trials::{can_be, Trials};
use super::{is_const, own, Bits, Blaster, Def, Lit, Sum};

/// The most positions a cycle can have, and the most choices of a position and other words, to be tried.
const POSITIONS: i64 = 1 << 20;
const CHOICES: i64 = 1 << 22;
/// How many of them are evaluated at a time.
const AT_ONCE: usize = 4096;
/// The most values a word can have to be tried along with a position, and how many such words are kept.
const FEW: i128 = 32;
const WORDS: usize = 48;
/// How many choices, one of another, are looked through for an input.
const DEPTH: usize = 6;

pub(super) struct Cycle {
    /// The input as it is computed from the two.
    word: Bits,
    cycles: Bits,
    position: Bits,
    size: i64,
}

/// What a gate depends on: a bit for each position, by its input, and for each word of few values after those.
pub(super) type Of = u64;
const INPUTS: usize = 4;
pub(super) const POSITION: Of = (1 << INPUTS) - 1;
/// Anything else, and among that how many cycles an input is.
pub(super) const OTHER: Of = 1 << 63;
pub(super) const CYCLES: Of = 1 << 62;
const KNOWN: Of = 1 << 61;

impl Blaster {
    /// A new input of the width as `size * cycles + position + offset`, and what makes that every value once: the
    /// position is in the cycle, and the sum does not wrap.
    pub(in super::super) fn cycled(&mut self, width: usize, size: i64, offset: i64) -> (Bits, Vec<Lit>) {
        let end = 1i128 << (width - 1);
        let (by, from) = (i128::from(size), i128::from(offset));
        let (first, last) = ((-end - from).div_euclid(by), (end - 1 - from).div_euclid(by));
        let places = (128 - last.max(-first - 1).leading_zeros()) as usize + 1;
        let cycles = self.fresh(places.min(width));
        let cycles = self.sext(&cycles, width);
        let position = self.fresh(64 - (size - 1).leading_zeros() as usize);
        let position = self.zext(&position, width);
        let [by, from, first, last] = [size, offset, first as i64, last as i64].map(|n| self.constant(n, width));
        let whole = self.mul(&cycles, &by);
        let sum = self.add(&whole, &position);
        let word = self.add(&sum, &from);
        for (word, of) in [(&position, 1 << self.positions.len()), (&cycles, OTHER | CYCLES)] {
            for l in word.iter().filter(|&&l| !is_const(l)) {
                self.leaves.insert(l.unsigned_abs() as usize, of);
            }
        }
        self.positions.push(Cycle { word: word.clone(), cycles: cycles.clone(), position: position.clone(), size });
        let sum = self.sums.of(&word);
        let conditions = vec![self.slt(&position, &by), self.sle(&first, &cycles), self.sle(&cycles, &last), self.sum_fits(&sum, width)];
        (word, conditions)
    }

    /// Whether an input can be written as cycles of the size.
    pub(in super::super) fn has_room_for_cycles(&self, size: i64) -> bool {
        (3..=POSITIONS).contains(&size) && self.positions.len() < INPUTS && !self.words && self.transcript.is_none()
    }

    /// An int as a long: its sum, over the longs that its words are the low halves of. Whatever wraps, the two are apart by a
    /// multiple of two to the 32, so they are one number where the conditions leave the long no more than an int holds.
    pub(in super::super) fn widened(&mut self, conditions: &[Lit], x: &Bits) -> Option<Bits> {
        if self.positions.is_empty() {
            return None;
        }
        let of = self.sums.of(x);
        let mut sum = Sum::of_constant(of.constant());
        for &(id, k) in of.terms() {
            let word = self.sums.word_of(id);
            let long = self.halved.get(&word).cloned().unwrap_or_else(|| self.sext(&word, 64));
            sum = sum.with(k, &self.sums.of(&long), 64)?;
        }
        let bounds = self.bounds(conditions);
        let (low, high) = self.sum_under(&bounds, &sum, 64);
        (low >= i32::MIN.into() && high <= i32::MAX.into()).then(|| self.word_for(&sum, 64))
    }

    /// The word that already is the sum, or a new one.
    pub(super) fn word_for(&mut self, sum: &Sum, width: usize) -> Bits {
        self.sums.known(width, sum).unwrap_or_else(|| self.weigh(sum, width))
    }

    /// Whether a condition that speaks of a position alone holds at every one that others leave.
    pub(in super::super) fn at_all(&mut self, conditions: &[Lit], c: Lit) -> bool {
        matches!(self.position_where(conditions, -c), Some(None))
    }

    /// The bits of the two words that each such input is written in, which the input alone does not say.
    pub(in super::super) fn cycled_literals(&self) -> Vec<Lit> {
        self.positions.iter().flat_map(|c| c.cycles.iter().chain(&c.position)).copied().collect()
    }

    pub(in super::super) fn has_positions(&self) -> bool {
        !self.positions.is_empty()
    }

    /// The inputs that are written so.
    pub(super) fn cycled_words(&self) -> Vec<Bits> {
        self.positions.iter().map(|c| c.word.clone()).collect()
    }

    /// The input that a word is, or that is in one of the words it is chosen from, and the constant added to it there.
    pub(in super::super) fn input_in(&mut self, x: &Bits) -> Option<(Bits, i128)> {
        self.input_at(x, DEPTH)
    }

    fn input_at(&mut self, x: &Bits, depth: usize) -> Option<(Bits, i128)> {
        if self.is_input(x) {
            return Some((x.clone(), 0));
        }
        let (a, b) = self.sums.chosen(x).filter(|_| depth > 0)?;
        [a, b].into_iter().find_map(|of| {
            let sum = self.sums.of(&of);
            sum.terms().iter().filter(|t| t.1 == 1).find_map(|&(id, _)| {
                let word = self.sums.word_of(id);
                let (input, before) = self.input_at(&word, depth - 1)?;
                Some((input, before + sum.constant()))
            })
        })
    }

    pub(super) fn is_cycled(&self, x: &Bits) -> bool {
        self.positions.iter().any(|c| c.word == *x)
    }

    /// Whether a word's sum has something of an input that is written as cycles.
    pub(super) fn has_cycles(&mut self, x: &Bits) -> bool {
        if self.positions.is_empty() {
            return false;
        }
        let sum = self.sums.of(x);
        sum.terms().iter().any(|&(id, _)| {
            let word = self.sums.word_of(id);
            self.positions.iter().any(|c| c.cycles == word || c.position == word)
        })
    }

    /// Whether something of an input's cycles is in one of two words and not in their sum. That is built from its own words
    /// then, so that it depends on no more than these.
    pub(super) fn cancels(&mut self, a: &Bits, b: &Bits, sum: &Sum) -> bool {
        if self.positions.is_empty() {
            return false;
        }
        let (a, b) = (self.sums.of(a), self.sums.of(b));
        a.terms().iter().chain(b.terms()).any(|&(id, _)| {
            !sum.terms().iter().any(|t| t.0 == id) && {
                let word = self.sums.word_of(id);
                self.depends_on(&word) & CYCLES != 0
            }
        })
    }

    /// Notes the words of a sum that have few values where the conditions hold and nothing to do with an input's cycles, so
    /// that they are tried along with a position.
    pub(in super::super) fn note_few(&mut self, conditions: &[Lit], x: &Bits) {
        if self.positions.is_empty() {
            return;
        }
        let bounds = self.bounds(conditions);
        let sum = self.sums.of(x);
        for &(id, _) in sum.terms() {
            let word = self.sums.word_of(id);
            let (low, high) = self.limits_under(&bounds, &word);
            if high - low < FEW && self.depends_on(&word) & (OTHER | CYCLES | POSITION) == OTHER {
                self.try_beside(word);
            }
        }
    }

    /// Has a word tried along with a position, unless there are too many already.
    pub(super) fn try_beside(&mut self, word: Bits) {
        if self.few.len() == WORDS {
            return;
        }
        for l in word.iter().filter(|&&l| !is_const(l)) {
            self.leaves.insert(l.unsigned_abs() as usize, 1 << (INPUTS + self.few.len()));
        }
        self.few.push(word);
        // Nothing is known any more of what depends on it.
        self.of.clear();
    }

    /// What a literal depends on.
    pub(super) fn depends(&mut self, l: Lit) -> Of {
        let mut stack = vec![l.unsigned_abs() as usize];
        while let Some(&v) = stack.last() {
            if self.of.len() <= v {
                self.of.resize(self.defs.len(), 0);
            }
            if self.of[v] != 0 {
                stack.pop();
                continue;
            }
            let known = |of: &[Of], stack: &mut Vec<usize>, lits: &mut dyn Iterator<Item = Lit>| {
                let (mut all, before) = (KNOWN, stack.len());
                for x in lits.filter(|&l| !is_const(l)).map(|l| l.unsigned_abs() as usize) {
                    match of.get(x) {
                        Some(&of) if of != 0 => all |= of,
                        _ => stack.push(x),
                    }
                }
                if stack.len() == before { all } else { 0 }
            };
            let of = match (self.leaves.get(&v), self.defs[v]) {
                (Some(&leaf), _) => leaf | KNOWN,
                (None, Def::Input | Def::Word(_)) => OTHER,
                (None, Def::And(x, y) | Def::Xor(x, y)) => known(&self.of, &mut stack, &mut [x, y].into_iter()),
                (None, Def::Ite(c, x, y)) => known(&self.of, &mut stack, &mut [c, x, y].into_iter()),
                (None, Def::Lazy(i)) => {
                    let l = &self.lazy[i as usize];
                    known(&self.of, &mut stack, &mut l.a.iter().chain(&l.b).copied())
                }
            };
            if of != 0 {
                self.of[v] = of;
                stack.pop();
            }
        }
        self.of[l.unsigned_abs() as usize] & !KNOWN
    }

    pub(super) fn depends_on(&mut self, x: &Bits) -> Of {
        let mut all = 0;
        for &l in x[..own(x)].iter().filter(|&&l| !is_const(l)) {
            if all & (OTHER | CYCLES) != OTHER | CYCLES {
                all |= self.depends(l);
            }
        }
        all
    }

    /// `x` where the terms of its sum that depend on one position, and words of few values, are together a multiple of
    /// each of these and a constant, wherever the conditions hold: the sum with that in their place. A sum it already was
    /// comes back as that word.
    pub(in super::super) fn at_every_position(&mut self, conditions: &[Lit], x: &Bits) -> Option<Bits> {
        if self.positions.is_empty() {
            return None;
        }
        let sum = self.sums.of(x);
        let sum = self.on_positions(conditions, sum, x.len())?;
        Some(self.word_for(&sum, x.len()))
    }

    /// The sum with that in place of its terms, where there is any such.
    pub(super) fn on_positions(&mut self, conditions: &[Lit], mut sum: Sum, width: usize) -> Option<Sum> {
        let mut changed = false;
        for i in 0..self.positions.len() {
            let mut of: Of = 0;
            let position = self.positions[i].position[..width].to_vec();
            let mut terms: Vec<(u32, Bits, i128)> = Vec::new();
            for &(id, k) in sum.terms() {
                let word = self.sums.word_of(id);
                let on = self.depends_on(&word);
                if on & (OTHER | POSITION) == 1 << i {
                    of |= on;
                    terms.push((id, word, k));
                }
            }
            if terms.iter().all(|(_, word, _)| *word == position) {
                continue;
            }
            if let Some((constant, times)) = self.line(conditions, i, of, &terms) {
                let with = times.into_iter().map(|(mut word, k)| {
                    let sign = word[word.len() - 1];
                    word.resize(width, sign);
                    (self.sums.id_of(&word), k)
                }).collect();
                sum = sum.instead(|id| terms.iter().any(|t| t.0 == id), with, constant, width);
                changed = true;
            }
        }
        changed.then_some(sum)
    }

    /// A position, and the values of the words of few that go with it, at which the conditions hold that speak of nothing
    /// else, `c` among them. `Some(None)` where there is none, and `None` where `c` speaks of more or there are too many.
    pub(in super::super) fn position_where(&mut self, conditions: &[Lit], c: Lit) -> Option<Option<Vec<(Bits, i64)>>> {
        if self.positions.is_empty() || is_const(c) {
            return None;
        }
        let of = self.depends(c);
        let i = (0..self.positions.len()).find(|i| of & (OTHER | POSITION) == 1 << i)?;
        let (few, choices, mut held) = self.cases(conditions, i, of)?;
        if !held.contains(&c) {
            held.push(c);
        }
        let key = (i, Vec::new(), choices.clone(), held);
        if let Some(known) = self.found.get(&key) {
            return Some(known.clone());
        }
        let started = std::time::Instant::now();
        let (size, position) = (self.positions[i].size, self.positions[i].position.clone());
        let mut found = None;
        'all: for choice in &choices {
            for from in (0..size).step_by(AT_ONCE) {
                let some: Vec<i64> = (from..size.min(from + AT_ONCE as i64)).collect();
                let mut trials = self.trials_at(&position, &some, &few, choice);
                let (left, _) = trials.left(self, &key.3);
                let at = some.chunks(64).zip(&left).find_map(|(some, lane)| some.get(lane.trailing_zeros() as usize).filter(|_| *lane != 0));
                if let Some(&at) = at {
                    found = Some([(position.clone(), at)].into_iter().chain(few.iter().cloned().zip(choice.iter().copied())).collect());
                    break 'all;
                }
            }
        }
        self.evaluating += started.elapsed();
        self.found.insert(key, found.clone());
        Some(found)
    }

    /// The words of few values among `of`, every choice of a value for each that the conditions leave, and the conditions
    /// that speak of nothing but these words and the position of input `i`. `None` where that is too much to try.
    #[allow(clippy::type_complexity)]
    fn cases(&mut self, conditions: &[Lit], i: usize, of: Of) -> Option<(Vec<Bits>, Vec<Vec<i64>>, Vec<Lit>)> {
        let few: Vec<Bits> = (0..self.few.len()).filter(|k| of >> (INPUTS + k) & 1 == 1).map(|k| self.few[k].clone()).collect();
        let bounds = self.bounds(conditions);
        let mut choices = vec![Vec::new()];
        for word in &few {
            let (low, high) = self.limits_under(&bounds, word);
            if high - low >= FEW {
                return None;
            }
            let values: Vec<i64> = (low as i64..=high as i64).filter(|&v| can_be(word, v)).collect();
            choices = choices.iter().flat_map(|choice| values.iter().map(move |&v| choice.iter().copied().chain([v]).collect())).collect();
            if choices.len() as i64 * self.positions[i].size > CHOICES {
                return None;
            }
        }
        let of = of | 1 << i;
        let held = conditions.iter().copied().filter(|&l| {
            let on = self.depends(l);
            on != 0 && on & !of == 0
        }).collect();
        Some((few, choices, held))
    }

    /// The gates at some positions, with the words of few values as they are chosen.
    fn trials_at(&self, position: &Bits, at: &[i64], few: &[Bits], choice: &[i64]) -> Trials {
        let inputs: Vec<(Bits, Vec<i64>)> = [(position.clone(), at.to_vec())].into_iter()
            .chain(few.iter().zip(choice).map(|(word, &value)| (word.clone(), vec![value; at.len()]))).collect();
        Trials::of(&inputs, at.len(), usize::MAX)
    }

    /// The constant, and the multiple of the position and of each word of few values, that the terms are together at every
    /// choice of them that the conditions leave.
    fn line(&mut self, conditions: &[Lit], i: usize, of: Of, terms: &[(u32, Bits, i128)]) -> Option<(i128, Vec<(Bits, i128)>)> {
        let (few, choices, held) = self.cases(conditions, i, of)?;
        let key = (i, terms.iter().map(|t| (t.0, t.2)).collect::<Vec<_>>(), choices.clone(), held);
        if let Some(known) = self.lines.get(&key) {
            return known.clone();
        }
        let started = std::time::Instant::now();
        let (size, position) = (self.positions[i].size, self.positions[i].position.clone());
        // A few positions show most terms to be no such multiple.
        let some: Vec<i64> = (0..size).step_by(size as usize / 64 + 1).collect();
        let all: Vec<i64> = (0..size).collect();
        let words: Vec<(Bits, i128)> = terms.iter().map(|t| (t.1.clone(), t.2)).collect();
        let found = [&some, &all].into_iter().try_fold(None, |_, at| {
            let lines = choices.iter().map(|choice| self.on_a_line(&position, at, &few, choice, &key.3, &words)).collect::<Option<Vec<_>>>()?;
            plane(&choices, &lines).map(Some)
        }).flatten();
        let found = found.map(|(constant, times)| (constant, [position].into_iter().chain(few).zip(times).collect::<Vec<_>>()));
        self.evaluating += started.elapsed();
        self.lines.insert(key, found.clone());
        found
    }

    /// The first of the positions that the conditions leave, the terms' value there, and how much each further position
    /// adds, if it is always the same: with the other words as they are chosen. `None` where they are on no line.
    fn on_a_line(&mut self, position: &Bits, at: &[i64], few: &[Bits], choice: &[i64], conditions: &[Lit], terms: &[(Bits, i128)]) -> Option<Line> {
        let mut line = Line::default();
        for some in at.chunks(AT_ONCE) {
            let mut trials = self.trials_at(position, some, few, choice);
            let (left, others) = trials.left(self, conditions);
            debug_assert!(others.is_empty(), "a condition on something else");
            for &l in terms.iter().flat_map(|(word, _)| word) {
                trials.row(self, l)?;
            }
            for (lane, some) in some.chunks(64).enumerate().filter(|(lane, _)| left[*lane] != 0) {
                let values: Vec<([u64; 64], i128)> = terms.iter().map(|(word, k)| (trials.values(word, lane), *k)).collect();
                for (k, &at) in some.iter().enumerate().filter(|(k, _)| left[lane] >> k & 1 == 1) {
                    let value = values.iter().map(|(v, times)| i128::from(v[k] as i64) * times).sum::<i128>();
                    let Some((first, start)) = line.first else {
                        line.first = Some((at.into(), value));
                        continue;
                    };
                    let (over, up) = (i128::from(at) - first, value - start);
                    let each = *line.each.get_or_insert(up / over);
                    if up != each * over {
                        return None;
                    }
                }
            }
        }
        Some(line)
    }
}

/// The terms' value at the first position, and how much each further one adds where there is more than one.
#[derive(Default)]
struct Line {
    first: Option<(i128, i128)>,
    each: Option<i128>,
}

/// The constant and the multiples, of the position first and then of each other word, that give each choice of the others
/// its line. Any do where the conditions left no position.
fn plane(choices: &[Vec<i64>], lines: &[Line]) -> Option<(i128, Vec<i128>)> {
    let each = lines.iter().find_map(|line| line.each).unwrap_or(0);
    if lines.iter().any(|line| line.each.is_some_and(|other| other != each)) {
        return None;
    }
    let at_zero: Vec<(&Vec<i64>, i128)> = choices.iter().zip(lines).filter_map(|(choice, line)| line.first.map(|(at, value)| (choice, value - each * at))).collect();
    let Some(&(first, start)) = at_zero.first() else {
        return Some((0, vec![0; 1 + choices.first().map_or(0, Vec::len)]));
    };
    // From two choices that differ in one word alone.
    let times: Vec<i128> = (0..first.len()).map(|k| {
        at_zero.iter().find(|(choice, _)| choice.iter().zip(first.iter()).enumerate().all(|(j, (x, y))| (x == y) != (j == k)))
            .map_or(0, |(choice, value)| (value - start) / i128::from(choice[k] - first[k]))
    }).collect();
    let constant = start - times.iter().zip(first).map(|(t, &v)| t * i128::from(v)).sum::<i128>();
    let fits = at_zero.iter().all(|(choice, value)| *value == constant + times.iter().zip(choice.iter()).map(|(t, &v)| t * i128::from(v)).sum::<i128>());
    fits.then(|| (constant, [each].into_iter().chain(times).collect()))
}

#[cfg(test)]
pub(super) mod tests {
    use super::super::trials::AtAll;
    use super::super::{FALSE, TRUE};
    use super::*;

    const WIDTH: usize = 10;

    fn wrap(v: i64, width: usize) -> i64 {
        v << (64 - width) >> (64 - width)
    }

    pub struct Random(pub u64);

    impl Random {
        pub fn below(&mut self, n: usize) -> usize {
            self.0 ^= self.0 << 13;
            self.0 ^= self.0 >> 7;
            self.0 ^= self.0 << 17;
            (self.0 >> 20) as usize % n
        }

        pub fn of<T: Copy>(&mut self, some: &[T]) -> T {
            some[self.below(some.len())]
        }
    }

    /// What code computes from an input in cycles, a small one and the first one's position.
    #[derive(Debug, Clone)]
    enum Of {
        Input(usize),
        Sum(Box<Of>, i64, Box<Of>, i64, i64),
        Quotient(Box<Of>, i64),
        Remainder(Box<Of>, i64),
        Least(Box<Of>, Box<Of>),
        /// The second where the first is negative, and the third elsewhere.
        Where(Box<Of>, Box<Of>, Box<Of>),
    }

    impl Of {
        fn any(random: &mut Random, depth: usize) -> Of {
            if depth == 0 {
                return Of::Input(random.of(&[0, 0, 1, 2, 2, 2]));
            }
            let of = |random: &mut Random| Box::new(Of::any(random, depth - 1));
            match random.below(7) {
                0..3 => Of::Sum(of(random), random.of(&[1, 1, 3, 4, -1, 12]), of(random), random.of(&[1, -1, -4, -12, 5]), random.of(&[0, 1, -7, 60])),
                3 => Of::Quotient(of(random), random.of(&[4, 12, 3, -5])),
                4 => Of::Remainder(of(random), random.of(&[4, 12, 7])),
                5 => Of::Least(of(random), of(random)),
                _ => Of::Where(of(random), of(random), of(random)),
            }
        }

        fn build(&self, b: &mut Blaster, inputs: &[Bits; 3]) -> Bits {
            match self {
                Of::Input(i) => inputs[*i].clone(),
                Of::Sum(x, k, y, l, c) => {
                    let parts = [(x, k), (y, l)].map(|(of, times)| {
                        let (word, times) = (of.build(b, inputs), b.constant(*times, WIDTH));
                        b.mul(&word, &times)
                    });
                    let (sum, c) = (b.add(&parts[0], &parts[1]), b.constant(*c, WIDTH));
                    b.add(&sum, &c)
                }
                Of::Quotient(x, d) | Of::Remainder(x, d) => {
                    let (word, by) = (x.build(b, inputs), b.constant(*d, WIDTH));
                    let (quotient, remainder) = b.sdivrem_lazy(&word, &by);
                    if matches!(self, Of::Quotient(..)) { quotient } else { remainder }
                }
                Of::Least(x, y) => {
                    let (x, y) = (x.build(b, inputs), y.build(b, inputs));
                    let less = b.slt(&x, &y);
                    b.ite_bits(less, &x, &y)
                }
                Of::Where(z, x, y) => {
                    let (z, x, y) = (z.build(b, inputs), x.build(b, inputs), y.build(b, inputs));
                    let negative = b.slt(&z, &b.constant(0, WIDTH));
                    b.ite_bits(negative, &x, &y)
                }
            }
        }

        fn real(&self, inputs: [i64; 3]) -> i64 {
            match self {
                Of::Input(i) => inputs[*i],
                Of::Sum(x, k, y, l, c) => wrap(x.real(inputs) * k + y.real(inputs) * l + c, WIDTH),
                Of::Quotient(x, d) => wrap(x.real(inputs) / d, WIDTH),
                Of::Remainder(x, d) => x.real(inputs) % d,
                Of::Least(x, y) => x.real(inputs).min(y.real(inputs)),
                Of::Where(z, x, y) => if z.real(inputs) < 0 { x.real(inputs) } else { y.real(inputs) },
            }
        }
    }

    /// An input of ten bits in cycles, one from -8 to 7 and the position, the conditions on them, and all three at every choice
    /// of their bits.
    fn inputs(b: &mut Blaster, size: i64, offset: i64) -> ([Bits; 3], Vec<Lit>, AtAll, Vec<[i64; 3]>) {
        b.defer();
        let (x, mut conditions) = b.cycled(WIDTH, size, offset);
        conditions.retain(|&c| c != TRUE);
        let few = b.fresh(4);
        let y = b.sext(&few, WIDTH);
        let cycle = b.positions.last().unwrap();
        let place = cycle.position.clone();
        let of = |word: &Bits| word[..own(word)].to_vec();
        let (cycles, position) = (of(&cycle.cycles), of(&cycle.position));
        let end = 1i64 << (cycles.len() - 1);
        let (all, columns) = AtAll::of(&[(&cycles, (-end..end).collect()), (&position, (0..1 << (position.len() - 1)).collect()), (&few, (-8..8).collect())]);
        let real = (0..all.count).map(|k| [size * columns[0][k] + columns[1][k] + offset, columns[2][k], columns[1][k]]).collect();
        ([x, y, place], conditions, all, real)
    }

    #[test]
    fn an_input_in_cycles_is_every_value_once() {
        for (size, offset) in [(3, 0), (7, -5), (12, 60), (100, -300), (511, 511)] {
            let mut b = Blaster::new();
            let ([x, ..], conditions, mut all, real) = inputs(&mut b, size, offset);
            let (held, values) = (all.hold(&b, &conditions), all.values(&b, &x));
            let mut found: Vec<i64> = (0..all.count).filter(|&k| held[k] && real[k][1] == 0).map(|k| values[k]).collect();
            found.sort_unstable();
            assert_eq!(found, (-512..512).collect::<Vec<_>>(), "{size} {offset}");
            assert!((0..all.count).all(|k| !held[k] || values[k] == real[k][0]), "{size} {offset}: a value that wrapped");
        }
    }

    /// Some random computations on such an input, as words and as numbers at every choice of its bits.
    struct Case {
        seed: u64,
        b: Blaster,
        all: AtAll,
        of: Vec<Of>,
        words: Vec<Bits>,
        numbers: Vec<Vec<i64>>,
    }

    impl Case {
        /// Fails where a word is not that number in a choice that is `on`.
        fn same(&mut self, on: &[bool], word: &Bits, real: impl Fn(usize) -> i64, what: &str) {
            let values = self.all.values(&self.b, word);
            for k in (0..on.len()).filter(|&k| on[k]) {
                assert_eq!(values[k], real(k), "{what}, seed {}, at {k}: {:?}", self.seed, self.of);
            }
        }

        /// Fails where a literal is not true or false as it should be.
        fn is(&mut self, on: &[bool], l: Lit, real: impl Fn(usize) -> bool, what: &str) {
            self.same(on, &vec![l, FALSE], |k| real(k).into(), what);
        }

        /// Conditions on the words, with what they are on the numbers.
        fn conditions(&mut self, random: &mut Random) -> Vec<(Lit, Vec<bool>)> {
            let mut asked = Vec::new();
            for i in 0..self.words.len() {
                let (j, c) = (random.below(self.words.len()), random.of(&[0, 1, -20, 45, 200]));
                let (x, y, constant) = (self.words[i].clone(), self.words[j].clone(), self.b.constant(c, WIDTH));
                let of = |test: fn(&i64, &i64) -> bool, other: &dyn Fn(usize) -> i64| self.numbers[i].iter().enumerate().map(|(k, x)| test(x, &other(k))).collect::<Vec<_>>();
                let (constants, words) = (|_: usize| c, |k: usize| self.numbers[j][k]);
                asked.push((self.b.slt(&x, &constant), of(i64::lt, &constants)));
                asked.push((self.b.eq(&x, &constant), of(i64::eq, &constants)));
                asked.push((self.b.slt(&x, &y), of(i64::lt, &words)));
                asked.push((self.b.eq(&x, &y), of(i64::eq, &words)));
            }
            asked
        }
    }

    /// The day of the year is left when the year's first day is taken off, and with it comes the day again. Here the first
    /// day is computed in two ways, `365 * year + year / 4` and `1461 * year / 4`, so that no sum says it. Trying every day
    /// does. A formula that is wrong on one day of the cycle is no such sum, unless the path leaves that day out.
    #[test]
    fn a_sum_is_found_at_every_position() {
        let mut b = Blaster::new();
        let (x, mut path) = b.cycled(64, 1461, 0);
        let day = b.positions[0].position.clone();
        let [three, four, days, size, last] = [3, 4, 365, 1461, 1460].map(|n| b.constant(n, 64));
        let estimate = b.mul(&day, &four);
        let estimate = b.add(&estimate, &three);
        let (year, _) = b.sdivrem_lazy(&estimate, &size);
        let (leap, _) = b.sdivrem_lazy(&year, &four);
        let first = b.mul(&year, &days);
        let first = b.add(&first, &leap);
        let left = b.sub(&day, &first);
        let quarters = b.mul(&year, &size);
        let (first, _) = b.sdivrem_lazy(&quarters, &four);
        let again = b.add(&first, &left);
        assert_ne!(again, day);
        assert_eq!(b.at_every_position(&path, &again), Some(day.clone()));
        let whole = b.sub(&x, &day);
        let whole = b.add(&whole, &again);
        assert_eq!(b.at_every_position(&path, &whole), Some(x), "and with it the input");
        let is_last = b.eq(&day, &last);
        let wrong = b.ite_bits(is_last, &four, &again);
        assert_eq!(b.at_every_position(&path, &wrong), None);
        assert_eq!(b.position_where(&path, is_last), Some(Some(vec![(day.clone(), 1460)])));
        // A few days on, which are tried beside the day.
        let (few, one) = (b.fresh(2), b.constant(1, 64));
        let shift = b.sext(&few, 64);
        path.push(b.sle(&shift, &one));
        b.note_few(&path, &shift);
        let on = b.add(&again, &shift);
        let sum = b.add(&day, &shift);
        assert_ne!(on, sum);
        let late = b.eq(&shift, &one);
        let twice = b.add(&day, &day);
        let faster = b.ite_bits(late, &twice, &day);
        assert_eq!(b.at_every_position(&path, &faster), None, "a day counts twice where the shift is one");
        let next = b.add(&again, &one);
        let later = b.ite_bits(late, &next, &again);
        assert_eq!(b.at_every_position(&path, &later), None, "of four shifts only one counts");
        let both = b.and(late, is_last);
        let wrong_there = b.ite_bits(both, &four, &on);
        assert_eq!(b.at_every_position(&path, &on), Some(sum.clone()));
        assert_eq!(b.at_every_position(&path, &wrong_there), None, "wrong for one shift on one day");
        path.push(-late);
        assert_eq!(b.at_every_position(&path, &wrong_there), Some(sum));
        path.push(-is_last);
        assert_eq!(b.at_every_position(&path, &wrong), Some(day));
        assert_eq!(b.position_where(&path, is_last), Some(None));
    }

    /// A year goes to an int and is counted on from there. As a long it is the sum it was, where the path leaves the int no
    /// room to wrap, up to the last year that an int holds.
    #[test]
    fn an_int_is_a_sum_of_longs_where_it_cannot_wrap() {
        for (last, whole) in [(i64::from(i32::MAX) - 1, true), (i32::MAX.into(), false)] {
            let mut b = Blaster::new();
            let (x, mut path) = b.cycled(64, 1461, 0);
            let sum = b.sums.of(&x);
            let cycles = b.word_of(sum.terms().iter().find(|t| t.1 == 1461).unwrap().0);
            let [four, one] = [4, 1].map(|n| b.constant(n, 64));
            let years = b.mul(&cycles, &four);
            let year = b.add(&years, &b.positions[0].position.clone());
            let short = b.narrowed(&year);
            let next = b.add(&short, &b.constant(1, 32));
            assert_eq!(b.widened(&path, &short), None, "any long");
            let [low, high] = [i32::MIN.into(), last].map(|n| b.constant(n, 64));
            path.extend([b.sle(&low, &year), b.sle(&year, &high)]);
            assert_eq!(b.widened(&path, &short), Some(year.clone()));
            let more = b.add(&year, &one);
            assert_eq!(b.widened(&path, &next), whole.then_some(more), "one more than {last}");
        }
    }

    /// Random computations on such an input have the values that Rust computes, and so do comparisons of them. What is
    /// deduced about them on a path holds at every input that takes the path.
    #[test]
    fn what_is_said_of_a_computation_holds_at_every_input() {
        // How often each deduction said something, so that none is tested by saying nothing.
        let mut said = [0; 8];
        for seed in 1..=24u64 {
            let (mut b, mut random) = (Blaster::new(), Random(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15)));
            let (inputs, guard, mut all, real) = inputs(&mut b, random.of(&[12, 7, 30]), random.of(&[0, -7, 60]));
            // Some are sums of others, so that a condition on one says something of another.
            let mut of: Vec<Of> = (0..4).map(|_| Of::any(&mut random, 3)).collect();
            for _ in 0..4 {
                let [x, y] = [0; 2].map(|_| Box::new(of[random.below(4)].clone()));
                of.push(Of::Sum(x, random.of(&[1, 1, -1, 3, -4]), y, random.of(&[0, 0, -1, 1]), random.of(&[0, 1, 60])));
            }
            if seed % 2 == 0 {
                b.note_few(&guard, &inputs[1]);
            }
            let words: Vec<Bits> = of.iter().map(|of| of.build(&mut b, &inputs)).collect();
            let numbers: Vec<Vec<i64>> = of.iter().map(|of| real.iter().map(|&at| of.real(at)).collect()).collect();
            let given = all.hold(&b, &guard);
            let mut case = Case { seed, b, all, of, words, numbers };
            for i in 0..case.words.len() {
                let (word, numbers) = (case.words[i].clone(), case.numbers[i].clone());
                case.same(&given, &word, |k| numbers[k], "a computation");
            }
            let asked = case.conditions(&mut random);
            for (l, real) in &asked {
                case.is(&given, *l, |k| real[k], "a comparison");
            }
            for _ in 0..12 {
                on_a_path(&mut case, &mut random, &guard, &given, &asked, &mut said);
            }
        }
        assert!(said.iter().all(|&n| n >= 20), "{said:?}");
    }

    /// A path is the guard and some conditions either way.
    fn on_a_path(case: &mut Case, random: &mut Random, guard: &[Lit], given: &[bool], asked: &[(Lit, Vec<bool>)], said: &mut [u32; 8]) {
        let (mut path, mut on) = (guard.to_vec(), given.to_vec());
        for _ in 0..random.below(4) {
            let (l, real) = &asked[random.below(asked.len())];
            let yes = random.below(2) == 0;
            path.push(if yes { *l } else { -l });
            on.iter_mut().zip(real).for_each(|(on, &real)| *on &= real == yes);
        }
        path.retain(|&l| l != TRUE);
        let taken: Vec<usize> = (0..on.len()).filter(|&k| on[k]).collect();
        let at = format!("seed {}: {:?}", case.seed, case.of);
        for i in 0..case.words.len() {
            let (word, x) = (case.words[i].clone(), case.numbers[i].clone());
            let bounds = case.b.bounds(&path);
            let (low, high) = case.b.limits_under(&bounds, &word);
            assert!(taken.iter().all(|&k| (low..=high).contains(&x[k].into())), "{low} to {high}, {at}");
            said[0] += u32::from(high - low < 1 << (WIDTH - 2));
            if let Some(word) = case.b.at_every_position(&path, &word) {
                said[1] += 1;
                case.same(&on, &word, |k| x[k], "at every position");
            }
        }
        for (c, real) in asked.iter().filter(|(c, _)| !is_const(*c)) {
            if let Some(yes) = case.b.known_by_size(&path, *c) {
                said[2] += 1;
                assert!(taken.iter().all(|&k| real[k] == yes), "known by size, {at}");
            }
            match case.b.position_where(&path, *c) {
                Some(None) => {
                    said[3] += 1;
                    assert!(!taken.iter().any(|&k| real[k]), "at no position, {at}");
                }
                // With other words than inputs it is one that may be.
                Some(Some(to)) if to.iter().all(|(word, _)| case.b.is_input(word)) => {
                    said[4] += 1;
                    let values: Vec<Vec<i64>> = to.iter().map(|(word, _)| case.all.values(&case.b, word)).collect();
                    assert!((0..on.len()).any(|k| real[k] && to.iter().zip(&values).all(|((_, to), values)| values[k] == *to)), "at that position, {at}");
                }
                _ => {}
            }
        }
        for _ in 0..2 {
            on_two(case, random, &path, &on, asked, said);
        }
    }

    /// Two words compared and chosen from, on the path that the inputs in `on` take.
    fn on_two(case: &mut Case, random: &mut Random, path: &[Lit], on: &[bool], asked: &[(Lit, Vec<bool>)], said: &mut [u32; 8]) {
        let taken: Vec<usize> = (0..on.len()).filter(|&k| on[k]).collect();
        let (i, j) = (random.below(case.words.len()), random.below(case.words.len()));
        let (a, b, x, y) = (case.words[i].clone(), case.words[j].clone(), case.numbers[i].clone(), case.numbers[j].clone());
        if random.below(3) == 0 {
            case.b.note_few(path, &a);
        }
        if let Some(less) = case.b.less_by(path, &a, &b) {
            said[5] += 1;
            case.is(on, less, |k| x[k] < y[k], "less by the sign");
        }
        let (c, real) = if random.below(4) == 0 {
            let same = case.b.eq(&a, &b);
            (same, x.iter().zip(&y).map(|(x, y)| x == y).collect())
        } else {
            asked[random.below(asked.len())].clone()
        };
        let (c, real) = if random.below(2) == 0 { (c, real) } else { (-c, real.iter().map(|real| !real).collect()) };
        let [yes, no] = [c, -c].map(|c| [path, &[c]].concat());
        if let Some((word, range)) = case.b.choice(c, (&a, &yes), (&b, &no)) {
            said[6] += 1;
            let chosen = |k: usize| if real[k] { x[k] } else { y[k] };
            case.same(on, &word, chosen, "a choice");
            let bounds = case.b.bounds(path);
            let (low, high) = case.b.limits_under(&bounds, &word);
            assert!(taken.iter().all(|&k| (low..=high).contains(&chosen(k).into())), "a choice from {low} to {high}, seed {}: {:?}", case.seed, case.of);
            if let Some(range) = range {
                said[7] += 1;
                for l in case.b.ranged(path, &word, range) {
                    case.is(on, l, |_| true, "the range of a choice");
                }
            }
        }
    }
}
