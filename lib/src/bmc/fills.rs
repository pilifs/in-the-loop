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

/// The most changes that one read looks through. An array copied into itself is looked through twice for each copy, at two places. What
/// joined paths share is looked through once.
const MOST_STEPS: usize = 256;

/// How far to search for a piece of text, counting both branches of a join.
/// Giving up loses a candidate, never a write.
const MOST_LAYERS: usize = 64;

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
    /// `before`, but `n` cells from `into` on are what `source` has from `from` on. `mark` names the search for a loop's invariant
    /// that keeps these as the piece of a text which the loop lays down ([`laid`]), and is zero of every other copy.
    Copied { before: Fill, into: Bits, n: Bits, source: Fill, from: Bits, mark: u64 },
    /// `before`, but `value` from `from` on up to `to`.
    Filled { before: Fill, from: Bits, to: Bits, value: Bits },
    /// One of two, by which path was taken.
    Either { first: Lit, then: Fill, other: Fill },
    /// What `of` has, whose values are `width` bits wide, as the wider numbers that they are: with the sign or without.
    Widened { of: Fill, width: usize, signed: bool },
}

/// Two contents are the same where nothing was done to one that was not done to the other. A text made wider twice is one text.
impl PartialEq for Filling {
    fn eq(&self, other: &Filling) -> bool {
        self.name == other.name || matches!((&self.what, &other.what), (What::Widened { of: a, width: v, signed: s }, What::Widened { of: b, width: w, signed: t }) if a == b && v == w && s == t)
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
        What::Widened { of: narrow, .. } => of(narrow),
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
    named(What::Copied { before: before.clone(), into: into.clone(), n: n.clone(), source: source.clone(), from: from.clone(), mark: 0 })
}

/// What an array that held `over` holds once a loop has laid down in it the piece of `text` that `piece` says, as the search keeps it.
pub(super) fn laying(over: &Fill, text: &Text, piece: &Laid) -> Fill {
    named(What::Copied { before: over.clone(), into: piece.onto.clone(), n: piece.count.clone(), source: text.wide.clone(), from: piece.from.clone(), mark: text.mark })
}

/// From how many bits the values of a text were made wider, and whether with the sign, if they were.
pub(super) type Wider = Option<(usize, bool)>;

/// What `of` has, whose values are as many bits wide as `wider` says, as wider numbers, if they were made wider.
pub(super) fn widened(of: &Fill, wider: Wider) -> Fill {
    wider.map_or_else(|| of.clone(), |(width, signed)| named(What::Widened { of: of.clone(), width, signed }))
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
    settle(b, fill, model, &mut HashMap::new())
}

// A copy within one array uses its previous content twice. Keep that sharing when taking a sample,
// or each such copy doubles the work. The numbers belong to this model alone.
fn settle(b: &mut Blaster, fill: &Fill, model: &mut Model, seen: &mut HashMap<u64, Fill>) -> Fill {
    fn numbers(b: &mut Blaster, model: &mut Model, bits: &Bits) -> Bits {
        bits.iter().map(|&bit| if b.holds(model, bit) { TRUE } else { FALSE }).collect()
    }
    if let Some(found) = seen.get(&fill.name) {
        return found.clone();
    }
    let known = |b: &Blaster, all: &[&Bits]| all.iter().all(|bits| b.constant_value(bits).is_some());
    let result = match &fill.what {
        What::Any | What::Zeros => return fill.clone(),
        What::Cells(cells) if cells.iter().all(|cell| known(b, &[cell])) => fill.clone(),
        What::Cells(cells) => named(What::Cells(cells.iter().map(|cell| numbers(b, model, cell)).collect())),
        What::Stored { before, index, value } => {
            let settled = settle(b, before, model, seen);
            if settled == *before && known(b, &[index, value]) { fill.clone() }
            else { stored(&settled, &numbers(b, model, index), &numbers(b, model, value)) }
        }
        What::Filled { before, from, to, value } => {
            let settled = settle(b, before, model, seen);
            if settled == *before && known(b, &[from, to, value]) { fill.clone() }
            else { filled(&settled, &numbers(b, model, from), &numbers(b, model, to), &numbers(b, model, value)) }
        }
        What::Copied { before, into, n, source, from, mark } => {
            let (kept, source_settled) = (settle(b, before, model, seen), settle(b, source, model, seen));
            if kept == *before && source_settled == *source && known(b, &[into, n, from]) {
                fill.clone()
            } else {
                named(What::Copied { before: kept, into: numbers(b, model, into), n: numbers(b, model, n), source: source_settled, from: numbers(b, model, from), mark: *mark })
            }
        }
        What::Widened { of, width, signed } => {
            let settled = settle(b, of, model, seen);
            if settled == *of { fill.clone() } else { widened(&settled, Some((*width, *signed))) }
        }
        What::Either { first, then, other } => {
            let taken = if b.holds(model, *first) { then } else { other };
            settle(b, taken, model, seen)
        }
    };
    seen.insert(fill.name, result.clone());
    result
}

/// The value that `fill` has at `index`, `width` bits wide, and whether all of what is kept was looked through for it. Where it was
/// not, the value is any one.
fn value(b: &mut Blaster, fill: &Fill, index: &Bits, width: usize) -> (Bits, bool) {
    let mut looks = Looks::default();
    let value = value_within(b, fill, index, width, &mut looks);
    (value, looks.steps < MOST_STEPS)
}

/// What one read looked through: how many changes, and the value that a content was found to have at a place.
#[derive(Default)]
struct Looks {
    steps: usize,
    found: HashMap<(u64, Bits), Bits>,
}

fn value_within(b: &mut Blaster, fill: &Fill, index: &Bits, width: usize, looks: &mut Looks) -> Bits {
    let asked = (fill.name, index.clone());
    if let Some(value) = looks.found.get(&asked) {
        return value.clone();
    }
    looks.steps += 1;
    let value = if looks.steps < MOST_STEPS { value_under(b, fill, index, width, looks) } else { b.fresh(width) };
    looks.found.insert(asked, value.clone());
    value
}

fn value_under(b: &mut Blaster, fill: &Fill, index: &Bits, width: usize, looks: &mut Looks) -> Bits {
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
            let kept = value_within(b, before, index, width, looks);
            b.ite_bits(here, value, &kept)
        }
        What::Copied { before, into, n, source, from, .. } => {
            // Below `into` the difference is negative, and no count of cells is as great as that is unsigned.
            let past = b.sub(index, into);
            let inside = b.ult(&past, n);
            if inside == FALSE {
                return value_within(b, before, index, width, looks);
            }
            let there = b.add(from, &past);
            let taken = value_within(b, source, &there, width, looks);
            if inside == TRUE {
                return taken;
            }
            let kept = value_within(b, before, index, width, looks);
            b.ite_bits(inside, &taken, &kept)
        }
        What::Filled { before, from, to, value } => {
            let (below, inside) = (b.slt(index, from), b.slt(index, to));
            let inside = b.and(-below, inside);
            if inside == TRUE {
                return value.clone();
            }
            let kept = value_within(b, before, index, width, looks);
            b.ite_bits(inside, value, &kept)
        }
        What::Either { first, then, other } => {
            let (one, two) = (value_within(b, then, index, width, looks), value_within(b, other, index, width, looks));
            b.ite_bits(*first, &one, &two)
        }
        What::Widened { of, width: narrow, signed } => {
            let value = value_within(b, of, index, *narrow, looks);
            if *signed { b.sext(&value, width) } else { b.zext(&value, width) }
        }
    }
}

/// The text that a content was taken from: the array of any values at its bottom, where the last thing done to it was a copy. And from how
/// many bits its values were made wider on the way, and whether with the sign, if they were.
pub(super) fn text_of(fill: &Fill) -> Option<(Fill, Wider)> {
    text_within(fill, &mut Layers::default())
}

fn text_within(fill: &Fill, layers: &mut Layers) -> Option<(Fill, Wider)> {
    if !layers.more() {
        return None;
    }
    match &fill.what {
        What::Any => Some((fill.clone(), None)),
        What::Zeros | What::Cells(_) => None,
        What::Stored { before, .. } | What::Filled { before, .. } => text_within(before, layers),
        What::Copied { before, source, .. } => text_within(source, layers).or_else(|| text_within(before, layers)),
        What::Either { then, other, .. } => text_within(then, layers).or_else(|| text_within(other, layers)),
        What::Widened { of, width, signed } => text_within(of, layers).filter(|(_, wider)| wider.is_none()).map(|(text, _)| (text, Some((*width, *signed)))),
    }
}

/// The piece of a text that a loop lays down in an array, place after place ([`Engine::lay`]): `count` places from `onto` on hold what
/// the text has from `from` on, and every other place what it held before the loop. `whole` says whether that is so.
#[derive(Debug, Clone)]
pub(super) struct Laid {
    pub(super) onto: Bits,
    pub(super) count: Bits,
    pub(super) from: Bits,
    pub(super) whole: Lit,
}

impl Laid {
    /// This one where `first` holds, and `other` elsewhere.
    fn or(&self, b: &mut Blaster, first: Lit, other: &Laid) -> Laid {
        let mut of = |x: &Bits, y: &Bits| b.ite_bits(first, x, y);
        let (onto, count, from) = (of(&self.onto, &other.onto), of(&self.count, &other.count), of(&self.from, &other.from));
        Laid { onto, count, from, whole: b.ite(first, self.whole, other.whole) }
    }
}

/// What a search for a piece of a text looked at: how many contents, and which piece of the text each has at its front in an array of a
/// length.
#[derive(Default)]
pub(super) struct Layers {
    looked: usize,
    fronts: HashMap<(u64, Bits), (Bits, Bits)>,
}

impl Layers {
    /// Whether one more is looked at.
    fn more(&mut self) -> bool {
        self.looked += 1;
        self.looked <= MOST_LAYERS
    }
}

/// What a loop lays down a piece of: the caller's text, how long it is, and as numbers as wide as those of the array, which may be the
/// same. `mark` names the search that keeps the piece.
#[derive(Debug, Clone)]
pub(super) struct Text {
    pub(super) mark: u64,
    pub(super) plain: Fill,
    pub(super) wide: Fill,
    pub(super) length: Bits,
}

/// Where a loop lays a piece down: over what the array held, and from which place on in the array and in the text.
#[derive(Clone, Copy)]
pub(super) struct Ground<'a> {
    pub(super) over: &'a Fill,
    pub(super) onto: &'a Bits,
    pub(super) from: &'a Bits,
}

/// The piece of `text` that `fill` has over what the array held before the search began: what that search keeps of it, and each write
/// since, as long as the write goes on where the piece ends, with what comes next in the text, which has that much left. A write that
/// does anything else leaves no such piece, which `whole` says. `None` where a write is not followed.
pub(super) fn laid(b: &mut Blaster, fill: &Fill, text: &Text, ground: Ground, width: usize) -> Option<Laid> {
    laid_within(b, fill, text, ground, width, &mut Layers::default())
}

fn laid_within(b: &mut Blaster, fill: &Fill, text: &Text, ground: Ground, width: usize, layers: &mut Layers) -> Option<Laid> {
    if !layers.more() {
        return None;
    }
    match &fill.what {
        What::Copied { into, n, from, mark, .. } if *mark == text.mark => Some(Laid { onto: into.clone(), count: n.clone(), from: from.clone(), whole: TRUE }),
        // A loop inside this one went on with the piece as if it were its own. Over what lies under it that is all there is.
        What::Copied { before, into, n, source, from, .. } if before == ground.over => {
            let (there, taken) = taken_from(b, source, &text.wide, n, from, width, layers);
            let (left, zero) = (b.sub(&text.length, n), b.constant(0, 32));
            let there = [b.eq(into, ground.onto), b.eq(&there, ground.from), b.eq(&taken, n), -b.negative(ground.from), b.sle(ground.from, &left)];
            let (some, none) = (b.all(&there), b.eq(n, &zero));
            Some(Laid { onto: ground.onto.clone(), count: n.clone(), from: ground.from.clone(), whole: b.or(none, some) })
        }
        What::Stored { before, index, value } => {
            let laid = laid_within(b, before, text, ground, width, layers)?;
            let (end, next) = (b.add(&laid.onto, &laid.count), b.add(&laid.from, &laid.count));
            let unit = value_within(b, &text.wide, &next, width, &mut Looks::default());
            let (here, same, there) = (b.eq(index, &end), b.eq(value, &unit), b.ult(&next, &text.length));
            let goes_on = b.all(&[here, same, there]);
            let one = b.constant(1, 32);
            Some(Laid { count: b.add(&laid.count, &one), whole: b.and(laid.whole, goes_on), ..laid })
        }
        What::Copied { before, into, n, source, from, .. } => {
            let laid = laid_within(b, before, text, ground, width, layers)?;
            let (there, taken) = taken_from(b, source, &text.wide, n, from, width, layers);
            let (end, next, zero) = (b.add(&laid.onto, &laid.count), b.add(&laid.from, &laid.count), b.constant(0, 32));
            let (here, follows, all, none) = (b.eq(into, &end), b.eq(&there, &next), b.eq(&taken, n), b.eq(n, &zero));
            let (begins, left) = (-b.negative(&next), b.sub(&text.length, n));
            let ends = b.sle(&next, &left);
            let goes_on = b.all(&[here, follows, all, begins, ends]);
            let goes_on = b.or(none, goes_on);
            Some(Laid { count: b.add(&laid.count, n), whole: b.and(laid.whole, goes_on), ..laid })
        }
        What::Either { first, then, other } => {
            let (one, two) = (laid_within(b, then, text, ground, width, layers)?, laid_within(b, other, text, ground, width, layers)?);
            Some(one.or(b, *first, &two))
        }
        What::Any | What::Zeros | What::Cells(_) | What::Filled { .. } | What::Widened { .. } => None,
    }
}

/// The piece of `text` that was laid down last in an array, by one copy or by another on each of joined paths, and what the array
/// held before. `whole` says whether all that was copied is of the text. `None` where something else was done last.
pub(super) fn laid_last(b: &mut Blaster, fill: &Fill, text: &Fill, width: usize) -> Option<(Fill, Laid)> {
    laid_last_within(b, fill, text, width, &mut Layers::default())
}

fn laid_last_within(b: &mut Blaster, fill: &Fill, text: &Fill, width: usize, layers: &mut Layers) -> Option<(Fill, Laid)> {
    if !layers.more() {
        return None;
    }
    match &fill.what {
        What::Copied { before, into, n, source, from, .. } => {
            let (there, taken) = taken_from(b, source, text, n, from, width, layers);
            Some((before.clone(), Laid { onto: into.clone(), count: n.clone(), from: there, whole: b.eq(&taken, n) }))
        }
        What::Either { first, then, other } => {
            let (one, two) = (laid_last_within(b, then, text, width, layers)?, laid_last_within(b, other, text, width, layers)?);
            (one.0 == two.0).then(|| (one.0, one.1.or(b, *first, &two.1)))
        }
        What::Stored { .. } | What::Filled { .. } | What::Any | What::Zeros | What::Cells(_) | What::Widened { .. } => None,
    }
}

/// Of `n` places that `source` has from `from` on, the place in `text` that the first of them has, and how many go on from there: all
/// of them where the text itself is the source. How long another array is that they are copied from is not said, and no more than `n`
/// of its places are.
fn taken_from(b: &mut Blaster, source: &Fill, text: &Fill, n: &Bits, from: &Bits, width: usize, layers: &mut Layers) -> (Bits, Bits) {
    if source == text {
        return (from.clone(), n.clone());
    }
    let (any, zero) = (b.constant(i64::from(i32::MAX), 32), b.constant(0, 32));
    let (first, held) = front_within(b, source, text, width, &any, layers);
    let (left, any) = (b.sub(&held, from), b.slt(from, &held));
    let fewer = b.slt(&left, n);
    let least = b.ite_bits(fewer, &left, n);
    (b.add(&first, from), b.ite_bits(any, &least, &zero))
}

/// Whether nothing but writes and copies was done to an array since it held `over`, and something was.
pub(super) fn lies_over(fill: &Fill, over: &Fill) -> bool {
    match &fill.what {
        What::Copied { before, .. } | What::Stored { before, .. } => before == over || lies_over(before, over),
        What::Any | What::Zeros | What::Cells(_) | What::Filled { .. } | What::Either { .. } | What::Widened { .. } => false,
    }
}

/// What was done first to an array that held one content and holds another now.
pub(super) enum First<'a> {
    Nothing,
    Stored { index: &'a Bits, value: &'a Bits },
    Copied { into: &'a Bits, source: &'a Fill, from: &'a Bits },
    /// Another thing on either of two joined paths.
    Either { first: Lit, then: &'a Fill, other: &'a Fill },
    Else,
}

/// What was done first to an array that held `before` and holds `fill` now.
pub(super) fn first<'a>(fill: &'a Fill, before: &Fill, layers: &mut Layers) -> First<'a> {
    if fill == before {
        return First::Nothing;
    }
    if !layers.more() {
        return First::Else;
    }
    let (under, this) = match &fill.what {
        What::Stored { before, index, value } => (before, First::Stored { index, value }),
        What::Copied { before, into, source, from, .. } => (before, First::Copied { into, source, from }),
        What::Filled { before, .. } => (before, First::Else),
        What::Either { first, then, other } => return First::Either { first: *first, then, other },
        What::Any | What::Zeros | What::Cells(_) | What::Widened { .. } => return First::Else,
    };
    match first(under, before, layers) {
        First::Nothing => this,
        earlier => earlier,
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
    front_within(b, fill, text, width, length, &mut Layers::default())
}

fn front_within(b: &mut Blaster, fill: &Fill, text: &Fill, width: usize, length: &Bits, layers: &mut Layers) -> (Bits, Bits) {
    let zero = b.constant(0, 32);
    if fill == text {
        return (zero, length.clone());
    }
    let asked = (fill.name, length.clone());
    if let Some(known) = layers.fronts.get(&asked) {
        return known.clone();
    }
    let found = if layers.more() { front_under(b, fill, text, width, length, layers) } else { (zero.clone(), zero) };
    layers.fronts.insert(asked, found.clone());
    found
}

fn front_under(b: &mut Blaster, fill: &Fill, text: &Fill, width: usize, length: &Bits, layers: &mut Layers) -> (Bits, Bits) {
    let zero = b.constant(0, 32);
    match &fill.what {
        What::Any | What::Zeros | What::Cells(_) | What::Widened { .. } => (zero.clone(), zero),
        What::Stored { before, index, value } => {
            let (start, count) = front_within(b, before, text, width, length, layers);
            // The place behind the piece may be given what comes next in the text.
            let there = b.add(&start, index);
            let next = value_within(b, text, &there, width, &mut Looks::default());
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
        What::Copied { before, into, n, source, from, .. } if source == text && matches!(before.what, What::Any | What::Zeros) && b.constant_value(into) == Some(0) => (from.clone(), n.clone()),
        What::Copied { before, into, n, source, from, .. } => {
            let (start, count) = front_within(b, before, text, width, length, layers);
            // Of what is copied, `taken` places are the text's from `there` on.
            let (there, taken) = taken_from(b, source, text, n, from, width, layers);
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

    /// The piece of a text that the loop whose invariant is looked for has laid down in the array `made`, which holds `fill`
    /// ([`laid`]).
    pub(super) fn laid(&mut self, made: u64, fill: &Fill, width: usize) -> Option<Laid> {
        let lays = self.lays.get(&made)?;
        let asked = (fill.name, lays.text.mark);
        if let Some(known) = self.laid.get(&asked) {
            return known.clone();
        }
        let found = laid(&mut self.b, fill, &lays.text, lays.ground(), width);
        self.laid.insert(asked, found.clone());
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
        // An array copied into itself again and again is looked through twice each time, at places that are others each time.
        let (mut fill, one, n) = (zeros(), b.constant(1, 32), b.fresh(32));
        for k in 0..20 {
            let from = b.constant(1 << k, 32);
            fill = copied(&fill, &one, &n, &fill, &from);
        }
        let index = b.fresh(32);
        let (late, found) = value(&mut b, &fill, &index, 8);
        let five = b.eq(&late, &b.constant(5, 8));
        assert!(!found && possible(&mut b, &[five]) && possible(&mut b, &[-five]));
    }

    #[test]
    fn what_joined_paths_share_is_looked_through_once() {
        let mut b = Blaster::new();
        let (mut fill, at) = (any(), b.fresh(32));
        for place in 0..20 {
            let (first, value) = (b.fresh(1)[0], b.fresh(8));
            let written = stored(&fill, &b.constant(place, 32), &value);
            fill = either(first, &written, &fill);
        }
        assert!(value(&mut b, &fill, &at, 8).1);
    }

    // guards: esc-918fff6c6b8c4de0b330e8a741c054f6
    #[test]
    fn searching_for_a_slice_stops_on_repeated_copies_and_joins() {
        let mut b = Blaster::new();
        let (zero, one) = (b.constant(0, 32), b.constant(1, 32));
        let mut fill = zeros();
        for _ in 0..12 {
            fill = copied(&fill, &one, &one, &fill, &zero);
        }
        // Neither branch leads to a caller's text. Exploring both recursively
        // without a shared limit takes more than 8,000 visits here.
        let mut layers = Layers::default();
        assert!(text_within(&fill, &mut layers).is_none());
        assert!(layers.looked <= 2 * MOST_LAYERS);
        assert_eq!(at(&mut b, &fill, 1), Some(0));

        let original = any();
        let mut joined = original.clone();
        for _ in 0..12 {
            let written = stored(&joined, &zero, &b.constant(1, 8));
            joined = either(b.fresh(1)[0], &written, &joined);
        }
        let mut layers = Layers::default();
        let mut pending = vec![&joined];
        loop {
            let next = pending.pop().expect("the search should give up on this candidate");
            match first(next, &original, &mut layers) {
                First::Either { then, other, .. } => pending.extend([other, then]),
                First::Else => break,
                _ => {}
            }
        }
        assert_eq!(layers.looked, MOST_LAYERS + 1);
        assert!(value(&mut b, &joined, &zero, 8).1);
    }

    // guards: esc-918fff6c6b8c4de0b330e8a741c054f6
    #[test]
    fn sampling_a_copy_within_an_array_keeps_one_history() {
        let mut b = Blaster::new();
        let (zero, one, byte) = (b.constant(0, 32), b.constant(1, 32), b.fresh(8));
        let mut fill = stored(&zeros(), &zero, &byte);
        for i in 1..=6 {
            fill = copied(&fill, &b.constant(i, 32), &one, &fill, &zero);
        }
        for n in [7, 42] {
            let same = b.eq(&byte, &b.constant(n, 8));
            assert!(possible(&mut b, &[same]));
            let mut model = b.snapshot();
            let sample = settled(&mut b, &fill, &mut model);
            let mut current = &sample;
            for i in (1..=6).rev() {
                assert_eq!(at(&mut b, current, i), Some(n));
                let What::Copied { before, source, .. } = &current.what else { panic!("expected a copy") };
                assert!(Rc::ptr_eq(before, source));
                current = before;
            }
        }
    }
}
