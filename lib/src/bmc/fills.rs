//! What an array holds of which the engine has no cells ([`Obj::is_large`]): a caller's array of any length, or one made for
//! a length that the input says.
//!
//! Such an array is a length and a [`Filling`]: what it held at first, and each write and copy since. A read of it at an
//! index is a formula over that ([`Engine::filled_at`]): the value written last at the index, or what a copy took from its
//! source, and at the bottom what was there at first. Of a new array that is zero. Of a caller's array, and of one that a
//! summarized loop wrote, it is any value, but one value for one index.
//!
//! The last is what a claim about a text needs, where the code under test and the caller's account read the same place. Such a
//! read is a function of the index that no circuit computes ([`bits::Read`]). Whatever array there is gives some values to it, so
//! nothing is assumed.
//!
//! What is kept has a limit ([`MOST_CHANGES`], [`MOST_STEPS`]). Past it a value is any one again, which is more states and never
//! fewer.

use super::*;

/// The most writes and copies that a content remembers. The one after them leaves any values.
const MOST_CHANGES: u32 = 64;

/// The most changes that one read looks through. An array copied into itself is looked through twice for each copy.
const MOST_STEPS: usize = 256;

/// The most changes behind which a piece of a text is looked for at an array's front ([`front`]). An iteration makes a few.
const MOST_LAYERS: usize = 8;

pub(super) type Fill = Rc<Filling>;

/// What an array holds. One that has the same name holds the same.
#[derive(Debug)]
pub(super) struct Filling {
    name: u64,
    changes: u32,
    what: What,
}

#[derive(Debug)]
enum What {
    /// Any values.
    Any,
    /// The zeros of a new array.
    Zeros,
    /// The cells of an array the engine holds one by one, as they were when they were taken.
    Cells(Vec<Bits>),
    /// `before`, but `value` at `index`.
    Stored { before: Fill, index: Bits, value: Bits },
    /// `before`, but `n` cells from `into` on are what `source` has from `from` on.
    Copied { before: Fill, into: Bits, n: Bits, source: Fill, from: Bits },
    /// `before`, but `value` from `from` on up to `to`.
    Filled { before: Fill, from: Bits, to: Bits, value: Bits },
    /// One of two, by which path was taken.
    Either { first: Lit, then: Fill, other: Fill },
}

impl PartialEq for Filling {
    fn eq(&self, other: &Filling) -> bool {
        self.name == other.name
    }
}

/// The number of the next content.
static NAMED: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);

fn named(what: What) -> Fill {
    let of = |fill: &Fill| fill.changes;
    let changes = match &what {
        What::Any | What::Zeros | What::Cells(_) => 0,
        What::Stored { before, .. } | What::Filled { before, .. } => of(before) + 1,
        What::Copied { before, source, .. } => of(before).max(of(source)) + 1,
        What::Either { then, other, .. } => of(then).max(of(other)) + 1,
    };
    let what = if changes > MOST_CHANGES { What::Any } else { what };
    Rc::new(Filling { name: NAMED.fetch_add(1, std::sync::atomic::Ordering::Relaxed), changes: if changes > MOST_CHANGES { 0 } else { changes }, what })
}

/// What nothing is known of.
pub(super) fn any() -> Fill {
    named(What::Any)
}

/// What a new array holds.
pub(super) fn zeros() -> Fill {
    named(What::Zeros)
}

/// What an array holds once `value` was written at `index`.
pub(super) fn stored(before: &Fill, index: &Bits, value: &Bits) -> Fill {
    named(What::Stored { before: before.clone(), index: index.clone(), value: value.clone() })
}

/// What an array holds once `n` cells from `into` on were written with those `source` has from `from` on. The ranges are
/// ones that both arrays have.
pub(super) fn copied(before: &Fill, into: &Bits, n: &Bits, source: &Fill, from: &Bits) -> Fill {
    named(What::Copied { before: before.clone(), into: into.clone(), n: n.clone(), source: source.clone(), from: from.clone() })
}

/// What an array holds once `value` was written from `from` on up to `to`.
pub(super) fn filled(before: &Fill, from: &Bits, to: &Bits, value: &Bits) -> Fill {
    named(What::Filled { before: before.clone(), from: from.clone(), to: to.clone(), value: value.clone() })
}

/// What the array of two joined paths holds, `first` saying that the one with `then` was taken.
pub(super) fn either(first: Lit, then: &Fill, other: &Fill) -> Fill {
    if then == other { then.clone() } else { named(What::Either { first, then: then.clone(), other: other.clone() }) }
}

impl Obj {
    /// What the array holds, whether the engine has cells of it or not: `None` where nothing is kept of it ([`Obj::unknown`]).
    pub(super) fn filling(&self) -> Option<Fill> {
        match &self.array {
            Some(array) if !self.unknown => Some(named(What::Cells(array.cells.clone()))),
            _ => self.fill.clone(),
        }
    }
}

/// `fill` as it is for the input `model`: every place, count and value written in it the number it is there.
pub(super) fn settled(b: &mut Blaster, fill: &Fill, model: &mut Model) -> Fill {
    fn numbers(b: &mut Blaster, model: &mut Model, bits: &Bits) -> Bits {
        bits.iter().map(|&bit| if b.holds(model, bit) { TRUE } else { FALSE }).collect()
    }
    let known = |b: &Blaster, all: &[&Bits]| all.iter().all(|bits| b.constant_value(bits).is_some());
    match &fill.what {
        What::Any | What::Zeros => fill.clone(),
        What::Cells(cells) if cells.iter().all(|cell| known(b, &[cell])) => fill.clone(),
        What::Cells(cells) => named(What::Cells(cells.iter().map(|cell| numbers(b, model, cell)).collect())),
        What::Stored { before, index, value } => {
            let settled = settled(b, before, model);
            if settled == *before && known(b, &[index, value]) { return fill.clone() }
            stored(&settled, &numbers(b, model, index), &numbers(b, model, value))
        }
        What::Filled { before, from, to, value } => {
            let settled = settled(b, before, model);
            if settled == *before && known(b, &[from, to, value]) { return fill.clone() }
            filled(&settled, &numbers(b, model, from), &numbers(b, model, to), &numbers(b, model, value))
        }
        What::Copied { before, into, n, source, from } => {
            let (kept, source_settled) = (settled(b, before, model), settled(b, source, model));
            if kept == *before && source_settled == *source && known(b, &[into, n, from]) { return fill.clone() }
            copied(&kept, &numbers(b, model, into), &numbers(b, model, n), &source_settled, &numbers(b, model, from))
        }
        What::Either { first, then, other } => {
            let taken = if b.holds(model, *first) { then } else { other };
            settled(b, taken, model)
        }
    }
}

/// The value that `fill` has at `index`, `width` bits wide, and whether all of what is kept was looked through for it. Where it was
/// not, the value is any one.
fn value(b: &mut Blaster, fill: &Fill, index: &Bits, width: usize) -> (Bits, bool) {
    let mut steps = MOST_STEPS;
    let value = value_within(b, fill, index, width, &mut steps);
    (value, steps > 0)
}

fn value_within(b: &mut Blaster, fill: &Fill, index: &Bits, width: usize, steps: &mut usize) -> Bits {
    *steps = steps.saturating_sub(1);
    if *steps == 0 {
        return b.fresh(width);
    }
    match &fill.what {
        What::Any => b.read(fill.name, index, width),
        What::Zeros => b.constant(0, width),
        What::Cells(cells) => match b.constant_value(index) {
            // A place past the cells is one that no copy takes from.
            Some(i) => usize::try_from(i).ok().and_then(|i| cells.get(i).cloned()).unwrap_or_else(|| b.constant(0, width)),
            None if cells.is_empty() => b.constant(0, width),
            None => b.select_cell(cells, index, width),
        },
        What::Stored { before, index: at, value } => {
            let here = b.eq(index, at);
            if here == TRUE {
                return value.clone();
            }
            let kept = value_within(b, before, index, width, steps);
            b.ite_bits(here, value, &kept)
        }
        What::Copied { before, into, n, source, from } => {
            // Below `into` the difference is negative, and no count of cells is as great as that is unsigned.
            let past = b.sub(index, into);
            let inside = b.ult(&past, n);
            if inside == FALSE {
                return value_within(b, before, index, width, steps);
            }
            let there = b.add(from, &past);
            let taken = value_within(b, source, &there, width, steps);
            if inside == TRUE {
                return taken;
            }
            let kept = value_within(b, before, index, width, steps);
            b.ite_bits(inside, &taken, &kept)
        }
        What::Filled { before, from, to, value } => {
            let (below, inside) = (b.slt(index, from), b.slt(index, to));
            let inside = b.and(-below, inside);
            if inside == TRUE {
                return value.clone();
            }
            let kept = value_within(b, before, index, width, steps);
            b.ite_bits(inside, value, &kept)
        }
        What::Either { first, then, other } => {
            let (one, two) = (value_within(b, then, index, width, steps), value_within(b, other, index, width, steps));
            b.ite_bits(*first, &one, &two)
        }
    }
}

/// The text that a content was taken from: the array of any values at its bottom, where the last thing done to it was a copy.
pub(super) fn text_of(fill: &Fill) -> Option<Fill> {
    match &fill.what {
        What::Any => Some(fill.clone()),
        What::Zeros | What::Cells(_) => None,
        What::Stored { before, .. } | What::Filled { before, .. } => text_of(before),
        What::Copied { before, source, .. } => text_of(source).or_else(|| text_of(before)),
        What::Either { then, other, .. } => text_of(then).or_else(|| text_of(other)),
    }
}

/// What an array holds that is known to have a piece of `text` at its front and may hold anything behind it.
pub(super) fn piece(b: &mut Blaster, text: &Fill, start: &Bits, count: &Bits) -> Fill {
    let zero = b.constant(0, 32);
    copied(&any(), &zero, count, text, start)
}

/// Which piece of `text` an array has at its front: its first `count` places hold what `text` has from `start` on. Both are worked
/// out from what was done to the array, case by case, so that this holds of every array there is. Where a case is not followed the
/// count is less than it might be, down to none. A count is never negative. `text` is an array of any values: these are the same
/// whenever one place is read, also past its end, so that a piece may go on there. `length` is how long the array is, and the count
/// no more than that: a loop's invariant takes it for granted.
pub(super) fn front(b: &mut Blaster, fill: &Fill, text: &Fill, width: usize, length: &Bits) -> (Bits, Bits) {
    front_within(b, fill, text, width, length, MOST_LAYERS)
}

fn front_within(b: &mut Blaster, fill: &Fill, text: &Fill, width: usize, length: &Bits, layers: usize) -> (Bits, Bits) {
    let zero = b.constant(0, 32);
    if fill == text {
        return (zero, length.clone());
    }
    let Some(layers) = layers.checked_sub(1) else { return (zero.clone(), zero) };
    match &fill.what {
        What::Any | What::Zeros | What::Cells(_) => (zero.clone(), zero),
        What::Stored { before, index, value } => {
            let (start, count) = front_within(b, before, text, width, length, layers);
            // The place behind the piece may be given what comes next in the text.
            let there = b.add(&start, index);
            let next = value_within(b, text, &there, width, &mut MOST_STEPS.clone());
            let (behind, same, inside) = (b.eq(index, &count), b.eq(value, &next), b.ult(index, &count));
            let longer = b.and(behind, same);
            let more = b.add(&count, &b.constant(1, 32));
            let count = b.ite_bits(longer, &more, &count);
            (start, b.ite_bits(inside, index, &count))
        }
        What::Filled { before, from, to, .. } => {
            let (start, count) = front_within(b, before, text, width, length, layers);
            let (some, inside) = (b.slt(from, to), b.ult(from, &count));
            let cut = b.and(some, inside);
            (start, b.ite_bits(cut, from, &count))
        }
        // A new piece over nothing, which is what an array holds at the head of a loop ([`piece`]): what was said of it.
        What::Copied { before, into, n, source, from } if source == text && matches!(before.what, What::Any | What::Zeros) && b.constant_value(into) == Some(0) => (from.clone(), n.clone()),
        What::Copied { before, into, n, source, from } => {
            let (start, count) = front_within(b, before, text, width, length, layers);
            // Of what is copied, `taken` places are the text's from `there` on: all of them where the text itself is copied from. How
            // long another array is that they are copied from is not said, and no more than `n` of its places are.
            let (there, taken) = if source == text { (from.clone(), n.clone()) } else {
                let any = b.constant(i64::from(i32::MAX), 32);
                let (first, held) = front_within(b, source, text, width, &any, layers);
                let (left, any) = (b.sub(&held, from), b.slt(from, &held));
                let fewer = b.slt(&left, n);
                let least = b.ite_bits(fewer, &left, n);
                (b.add(&first, from), b.ite_bits(any, &least, &zero))
            };
            let whole = b.eq(&taken, n);
            // At the front they are a new piece, whatever was there. Behind it they go on where the piece leaves off or lies, or cut
            // it short.
            let (within, onto, end) = (b.sle(into, &count), b.add(&start, into), b.add(into, &taken));
            let follows = b.eq(&there, &onto);
            let joins = b.and(within, follows);
            let covered = b.slt(&end, &count);
            let past = b.and(whole, covered);
            let joined = b.ite_bits(past, &count, &end);
            let (new, inside) = (b.eq(into, &zero), b.slt(into, &count));
            let cut = b.ite_bits(inside, into, &count);
            let other = b.ite_bits(joins, &joined, &cut);
            let changed = b.ite_bits(new, &taken, &other);
            let some = b.slt(&zero, n);
            let begins = b.and(some, new);
            (b.ite_bits(begins, &there, &start), b.ite_bits(some, &changed, &count))
        }
        What::Either { first, then, other } => {
            let (one, two) = (front_within(b, then, text, width, length, layers), front_within(b, other, text, width, length, layers));
            (b.ite_bits(*first, &one.0, &two.0), b.ite_bits(*first, &one.1, &two.1))
        }
    }
}

impl Engine<'_> {
    /// Which piece of `text` stands at the front of an array of `length` places that holds `fill` ([`front`]).
    pub(super) fn front(&mut self, fill: &Fill, text: &Fill, width: usize, length: &Bits) -> (Bits, Bits) {
        let asked = (fill.name, text.name, length.clone());
        if let Some(known) = self.fronts.get(&asked) {
            return known.clone();
        }
        let found = front(&mut self.b, fill, text, width, length);
        self.fronts.insert(asked, found.clone());
        found
    }

    /// The value that `fill` has at `index`, `width` bits wide.
    pub(super) fn filled_at(&mut self, path: &mut Path, fill: &Fill, index: &Bits, width: usize) -> Bits {
        let (value, found) = value(&mut self.b, fill, index, width);
        path.loose |= !found;
        value
    }

    /// The first `n` values of the content of any values that a parameter had, as the solver's last model has them: those that were
    /// read, and zero elsewhere.
    pub(super) fn text_shown(&self, fill: &Fill, n: usize) -> Vec<i64> {
        let mut out = vec![0; n];
        for (index, value) in self.b.seen(fill.name) {
            if let Some(cell) = usize::try_from(index).ok().and_then(|i| out.get_mut(i)) {
                *cell = value;
            }
        }
        out
    }
}

impl Filling {
    /// Of a content of any values, the name its reads go by.
    pub(super) fn name(&self) -> u64 {
        self.name
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// What a content says at a place whose number is known.
    fn at(b: &mut Blaster, fill: &Fill, index: i64) -> Option<i64> {
        let index = b.constant(index, 32);
        let (value, found) = value(b, fill, &index, 8);
        assert!(found);
        b.constant_value(&value)
    }

    /// Two arrays are written, filled, copied into each other and into themselves, and taken for one of the two, at places and
    /// with values that are numbers. After each step a content says of every place what the array has there.
    #[test]
    fn a_content_is_what_an_array_has_that_the_same_was_done_to() {
        const CELLS: usize = 6;
        let mut b = Blaster::new();
        let mut state = 7u64;
        let mut draw = |below: usize| {
            state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            (state >> 33) as usize % below
        };
        for _ in 0..200 {
            let first: Vec<i64> = (0..CELLS).map(|_| draw(100) as i64).collect();
            let cells = first.iter().map(|&n| b.constant(n, 8)).collect();
            let mut arrays = [(first, named(What::Cells(cells))), (vec![0; CELLS], zeros())];
            for _ in 0..12 {
                let one = draw(2);
                let (other, place, count, number) = (draw(2), draw(CELLS), draw(CELLS), draw(100) as i64);
                let from = draw(CELLS - count + 1);
                let to = draw(CELLS - count + 1);
                let word = |b: &Blaster, n: usize| b.constant(n as i64, 32);
                let written = b.constant(number, 8);
                let (mut has, fill) = arrays[one].clone();
                let fill = match draw(4) {
                    0 => {
                        has[place] = number;
                        stored(&fill, &word(&b, place), &written)
                    }
                    1 => {
                        has[from..from + count].fill(number);
                        filled(&fill, &word(&b, from), &word(&b, from + count), &written)
                    }
                    2 => {
                        let taken = arrays[other].0[from..from + count].to_vec();
                        has[to..to + count].copy_from_slice(&taken);
                        copied(&fill, &word(&b, to), &word(&b, count), &arrays[other].1, &word(&b, from))
                    }
                    _ => {
                        let taken = draw(2) == 0;
                        if !taken {
                            has = arrays[other].0.clone();
                        }
                        either(if taken { TRUE } else { FALSE }, &fill, &arrays[other].1)
                    }
                };
                for (place, &cell) in has.iter().enumerate() {
                    assert_eq!(at(&mut b, &fill, place as i64), Some(cell), "{place} of {has:?}");
                }
                arrays[one] = (has, fill);
            }
        }
    }

    /// A model of the assumptions that some arrays have, as the engine's solving loop finds it.
    fn possible(b: &mut Blaster, assumptions: &[Lit]) -> bool {
        loop {
            match b.solve_with(assumptions) {
                Some(true) => {
                    let pairs = b.disagreeing(assumptions);
                    if pairs.is_empty() {
                        return true;
                    }
                    pairs.into_iter().for_each(|(i, j)| b.agree(i, j));
                }
                answer => return answer.expect("an answer"),
            }
        }
    }

    /// Of an array of any values a place has one value, and another place or another array may have another. A write changes the
    /// place it is made at and no other.
    #[test]
    fn one_place_of_an_array_of_any_values_has_one_value() {
        let mut b = Blaster::new();
        let (text, other) = (any(), any());
        let (i, j, v) = (b.fresh(32), b.fresh(32), b.fresh(8));
        let same = b.eq(&i, &j);
        let differ = |b: &mut Blaster, one: &Fill, x: &Bits, two: &Fill, y: &Bits| {
            let (one, two) = (value(b, one, x, 8).0, value(b, two, y, 8).0);
            -b.eq(&one, &two)
        };
        let places = differ(&mut b, &text, &i, &text, &j);
        assert!(!possible(&mut b, &[same, places]));
        assert!(possible(&mut b, &[-same, places]) && possible(&mut b, &[-same, -places]));
        let arrays = differ(&mut b, &text, &i, &other, &j);
        assert!(possible(&mut b, &[same, arrays]));
        let changed = stored(&text, &i, &v);
        let kept = differ(&mut b, &changed, &j, &text, &j);
        assert!(!possible(&mut b, &[-same, kept]) && possible(&mut b, &[same, kept]));
        // A model that is kept gives a place read later the value it has: here one that no question asked about.
        assert!(possible(&mut b, &[same, -places]));
        let mut model = b.snapshot();
        let one = b.constant(1, 32);
        let next = b.add(&i, &one);
        let (x, y) = (value(&mut b, &text, &next, 8).0, value(&mut b, &text, &next, 8).0);
        let again = b.eq(&x, &y);
        assert!(b.holds(&mut model, again) && b.holds(&mut model, same));
    }

    /// Two arrays, one of zeros and one that is a copy of a text, are written, filled and copied into from the text and from each
    /// other. After each step, as many of the first places as said hold the piece of the text that is said, and no more than there
    /// are. The text goes on with zeros, as its cells do at places that are numbers.
    #[test]
    fn the_front_of_an_array_is_the_piece_of_a_text_that_it_is_said_to_be() {
        const CELLS: usize = 6;
        let mut b = Blaster::new();
        let mut state = 11u64;
        let mut draw = |below: usize| {
            state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            (state >> 33) as usize % below
        };
        let (mut pieces, mut whole) = (0, 0);
        for _ in 0..300 {
            let text: Vec<i64> = (0..CELLS).map(|_| draw(3) as i64).collect();
            let cells = text.iter().map(|&n| b.constant(n, 8)).collect();
            let source = named(What::Cells(cells));
            let mut arrays = [(vec![0; CELLS], zeros()), (text.clone(), source.clone())];
            for _ in 0..6 {
                let one = draw(2);
                let (what, place, count, number) = (draw(6), draw(CELLS), draw(CELLS + 1), draw(3) as i64);
                let (from, to) = (draw(CELLS - count + 1), draw(CELLS - count + 1) * draw(2));
                let word = |b: &Blaster, n: usize| b.constant(n as i64, 32);
                let (mut array, fill) = arrays[one].clone();
                let fill = match what {
                    0 => {
                        array[place] = number;
                        stored(&fill, &word(&b, place), &b.constant(number, 8))
                    }
                    1 => {
                        array[from..from + count].fill(number);
                        filled(&fill, &word(&b, from), &word(&b, from + count), &b.constant(number, 8))
                    }
                    2 => {
                        let (other, taken) = arrays[1 - one].clone();
                        array[to..to + count].copy_from_slice(&other[from..from + count]);
                        copied(&fill, &word(&b, to), &word(&b, count), &taken, &word(&b, from))
                    }
                    3 => {
                        array.copy_within(from..from + count, to);
                        copied(&fill, &word(&b, to), &word(&b, count), &fill, &word(&b, from))
                    }
                    _ => {
                        array[to..to + count].copy_from_slice(&text[from..from + count]);
                        copied(&fill, &word(&b, to), &word(&b, count), &source, &word(&b, from))
                    }
                };
                let length = word(&b, CELLS);
                let (start, held) = front(&mut b, &fill, &source, 8, &length);
                let (start, held) = (b.constant_value(&start).unwrap() as usize, b.constant_value(&held).unwrap() as usize);
                assert!(held <= CELLS, "{array:?} {text:?} {start} {held}");
                let said: Vec<i64> = (start..start + held).map(|place| text.get(place).copied().unwrap_or(0)).collect();
                assert!(array[..held] == said, "{array:?} {text:?} {start} {held}");
                pieces += usize::from(held > 0);
                whole += usize::from(what >= 4 && to == 0 && count > 0);
                arrays[one] = (array, fill);
            }
        }
        assert!(pieces > whole && whole > 200, "{pieces} {whole}");
    }

    /// Past what is kept a value is any one, and that is said.
    #[test]
    fn a_content_written_too_often_is_one_of_any_values() {
        let mut b = Blaster::new();
        let (mut fill, at, zero) = (zeros(), b.constant(3, 32), b.constant(0, 32));
        for _ in 0..MOST_CHANGES {
            fill = stored(&fill, &at, &b.constant(9, 8));
        }
        assert_eq!(self::at(&mut b, &fill, 0), Some(0));
        fill = stored(&fill, &zero, &b.constant(9, 8));
        assert!(matches!(fill.what, What::Any));
        // An array copied into itself again and again is looked through twice each time.
        let (mut fill, one, n) = (zeros(), b.constant(1, 32), b.fresh(32));
        for _ in 0..20 {
            fill = copied(&fill, &one, &n, &fill, &at);
        }
        let index = b.fresh(32);
        let (late, found) = value(&mut b, &fill, &index, 8);
        let five = b.eq(&late, &b.constant(5, 8));
        assert!(!found && possible(&mut b, &[five]) && possible(&mut b, &[-five]));
    }
}
