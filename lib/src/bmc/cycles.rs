//! Inputs that the code takes apart by a cycle, as dates are by the 146,097 days in which the calendar repeats. A quotient
//! such as `(400 * day + 591) / 146097` can't be taken apart ([`super::quotients`]) while the day is one free word. With the
//! day written as `146097 * cycles + position` it is `400 * cycles` and a year of the cycle. So the check starts again with
//! that input as a sum of new ones ([`super::bits::Blaster::cycled`]), which it is for exactly one choice of them. The day may
//! be an int, and it may be computed from an input in smaller units, as one is from milliseconds.

use std::collections::BTreeMap;

use super::bits::{Bits, Lit, Model, Shape, Source, Unit};
use super::{choose, Cond, Engine, Path, Stop, Type, Val};

/// How many inputs are written so.
const INPUTS: usize = 4;

/// An int or long parameter and the [`Shape`] to write it in, whose units name other parameters by their slots.
#[derive(Clone, Debug)]
pub struct Input {
    pub(super) slot: u32,
    units: Vec<Unit<u32>>,
    size: i64,
    offset: i64,
}

impl Input {
    /// How many of its values a cycle has.
    pub(super) fn cycle(&self) -> i64 {
        self.units.iter().fold(self.size, |all, unit| all.saturating_mul(unit.size))
    }
}

impl Engine<'_> {
    /// Starts the check again with a parameter as cycles, where a word that comes from it has them and counts from `zero`. No
    /// proof may be recorded, which would be about other inputs than the method's.
    pub(super) fn again_with_cycles(&self, of: Source, size: i64, zero: i128) -> Option<Stop> {
        let slot = |word: &Bits| {
            let whole = |t: &Type| matches!(t, Type::Int | Type::Long);
            self.params.iter().find(|(_, t, bits)| whole(t) && self.b.sext(bits, 64) == *word).map(|p| p.0)
        };
        let units = of.units.into_iter().map(|unit| {
            let words = unit.words.iter().filter_map(|(word, k)| Some((slot(word)?, *k))).collect();
            Unit { size: unit.size, constant: unit.constant, words }
        }).collect();
        let input = Input { slot: slot(&of.input)?, units, size, offset: i64::try_from(-zero - of.before).ok()? };
        let few = self.b.has_room_for(size) && input.cycle() < i64::MAX && self.cycles.len() < INPUTS;
        (few && !self.cycles.iter().any(|other| other.slot == input.slot)).then_some(Stop::Again(input))
    }

    /// The parameters that are written as cycles, by their slots, and the ones that their units add. What makes each of
    /// them every value once goes to the conditions.
    pub(super) fn cycled_parameters(&mut self, types: &[Type], conditions: &mut Vec<Lit>) -> BTreeMap<u32, Bits> {
        let slots = types.iter().scan(0, |next, t| Some((std::mem::replace(next, *next + u32::from(t.slots())), t)));
        let ints: BTreeMap<u32, bool> = slots.map(|(slot, t)| (slot, *t == Type::Int)).collect();
        let mut made: BTreeMap<u32, Bits> = BTreeMap::new();
        for input in self.cycles.clone() {
            let mut units = Vec::new();
            for unit in &input.units {
                // One that is written as cycles itself may count on this one.
                let plain: Vec<(u32, i64)> = unit.words.iter().filter(|(slot, _)| self.cycles.iter().all(|other| other.slot != *slot)).copied().collect();
                let words = plain.into_iter().map(|(slot, k)| {
                    let word = made.entry(slot).or_insert_with(|| self.b.fresh(if ints[&slot] { 32 } else { 64 }));
                    (self.b.sext(word, 64), k)
                }).collect();
                units.push(Unit { size: unit.size, constant: unit.constant, words });
            }
            let int = ints[&input.slot];
            let range = if int { (i32::MIN.into(), i32::MAX.into()) } else { (i64::MIN.into(), i64::MAX.into()) };
            let (word, said) = self.b.cycled(64, &Shape { units, size: input.size, offset: input.offset }, range);
            conditions.extend(said);
            made.insert(input.slot, if int { self.b.narrowed(&word) } else { word });
        }
        made
    }

    /// A model of the path that makes `c` true, by moving one of the path's to another position in a cycle, or `Some(None)`
    /// where no position does. `None` where neither is found, which says nothing. In the first or last cycle there may be no
    /// room to move, so a cycle halfway is tried as well.
    pub(super) fn at_a_position(&mut self, path: &Path, c: Lit) -> Option<Option<Model>> {
        let Some(to) = self.b.position_where(&path.cond, c) else { return self.b.never(&path.cond, c).then_some(None) };
        let Some(to) = to else { return Some(None) };
        let halfway = [self.b.halfway(&path.cond), to.clone()].concat();
        for model in path.models.iter().take(2) {
            for to in [&to, &halfway] {
                let mut moved = self.b.moved(model, to);
                if path.cond.iter().chain([&c]).all(|&l| self.b.holds(&mut moved, l)) {
                    return Some(Some(moved));
                }
            }
        }
        None
    }

    /// An int as a long: the sum it is over longs, where the path keeps that one an int.
    pub(super) fn widened(&mut self, path: &Path, x: &Bits) -> Bits {
        let long = self.b.widened(&path.cond, x).unwrap_or_else(|| self.b.sext(x, 64));
        self.hold(&path.cond, "an int as a long", &[&long, x], |v| v[0] == v[1]);
        long
    }

    /// How many ints and longs of a path are constants. The path with the fewest is merged first: what is a constant on another
    /// is what the sums of this one are there, while of two constants there is no sum.
    pub(super) fn constants(&self, path: &Path) -> usize {
        let held = path.frames.iter().flat_map(|frame| frame.stack.iter().chain(frame.locals.iter().flatten()));
        held.chain(path.objects.iter().flat_map(|object| object.fields.values())).filter(|v| match v {
            Val::I(word) | Val::J(word) => self.b.constant_value(word).is_some(),
            _ => false,
        }).count()
    }

    /// The value that is `x` where `g` holds on the path and `y` where it does not ([`choose`]), as a sum if that is one
    /// ([`super::bits::Blaster::choice`]): the hour of a time that is one of the JDK's 24 full hours or none of them.
    pub(super) fn choose_on(&mut self, path: &Path, g: Lit, x: &Val, y: &Val) -> Option<Val> {
        if let ((Val::I(p), Val::I(q)) | (Val::J(p), Val::J(q)), true) = ((x, y), self.b.has_positions()) {
            let [on, off] = [g, -g].map(|g| [&path.cond[..], &[g]].concat());
            if let Some((word, _)) = self.b.choice(g, (p, &on), (q, &off)).filter(|_| p != q) {
                self.hold(&path.cond, "a choice", &[&word, &vec![g], p, q], |v| v[0] == if v[1] != 0 { v[2] } else { v[3] });
                return Some(if matches!(x, Val::I(_)) { Val::I(word) } else { Val::J(word) });
            }
        }
        choose(&mut self.b, g, x, y)
    }

    /// A comparison of two words on the path. Two ints are compared as the longs they are the halves of, where one of them
    /// has something of a cycle and the path leaves neither long room to wrap.
    pub(super) fn compare_on(&mut self, path: &Path, cond: Cond, x: &Bits, y: &Bits) -> Lit {
        if x.len() == 32 && self.b.has_positions() && (self.b.has_halves(x) || self.b.has_halves(y)) {
            if let [Some(x), Some(y)] = [x, y].map(|x| self.b.widened(&path.cond, x)) {
                return self.compare_on(path, cond, &x, &y);
            }
        }
        let less = match cond {
            Cond::Lt | Cond::Ge => self.b.less_by(&path.cond, x, y),
            Cond::Gt | Cond::Le => self.b.less_by(&path.cond, y, x),
            Cond::Eq | Cond::Ne => None,
        };
        let holds = match less {
            Some(less) => if matches!(cond, Cond::Lt | Cond::Gt) { less } else { -less },
            None => self.compare(cond, x, y),
        };
        self.hold(&path.cond, "a comparison", &[&vec![holds], x, y], |v| (v[0] != 0) == match cond {
            Cond::Eq => v[1] == v[2],
            Cond::Ne => v[1] != v[2],
            Cond::Lt => v[1] < v[2],
            Cond::Ge => v[1] >= v[2],
            Cond::Gt => v[1] > v[2],
            Cond::Le => v[1] <= v[2],
        });
        holds
    }
}
