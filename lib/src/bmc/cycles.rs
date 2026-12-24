//! Inputs that the code takes apart by a cycle, as dates are by the 146,097 days in which the calendar repeats. A quotient
//! such as `(400 * day + 591) / 146097` can't be taken apart ([`super::quotients`]) while the day is one free word. With the
//! day written as `146097 * cycles + position` it is `400 * cycles` and a year of the cycle. So the check starts again with
//! that input as a sum of two new ones ([`super::bits::Blaster::cycled`]), which it is for exactly one choice of them.

use super::bits::{Bits, Lit, Model};
use super::{Engine, Path, Stop};

/// How many inputs are written so.
const INPUTS: usize = 4;

/// A long parameter as `size * cycles + position + offset`.
#[derive(Clone, Copy, Debug)]
pub struct Input {
    pub slot: u32,
    pub size: i64,
    pub offset: i64,
}

impl Engine<'_> {
    /// Starts the check again with the parameter `word` as cycles, if it is one and no proof is recorded, which would be
    /// about other inputs than the method's.
    pub(super) fn again_with_cycles(&self, word: &Bits, size: i64, offset: i64) -> Option<Stop> {
        let (slot, ..) = self.params.iter().find(|(_, _, bits)| bits == word)?;
        let few = self.b.has_room_for_cycles(size) && self.cycles.len() < INPUTS;
        (few && !self.cycles.iter().any(|input| input.slot == *slot)).then_some(Stop::Again(Input { slot: *slot, size, offset }))
    }

    /// A model of the path that makes `c` true, by moving one of the path's to another position in a cycle, or `Some(None)`
    /// where no position does. `None` where neither is found, which says nothing.
    pub(super) fn at_a_position(&mut self, path: &mut Path, c: Lit) -> Option<Option<Model>> {
        let Some(to) = self.b.position_where(&path.cond, c)? else { return Some(None) };
        path.models.iter().take(2).find_map(|model| {
            let mut moved = self.b.moved(model, &to);
            (path.cond.iter().chain([&c]).all(|&l| self.b.holds(&mut moved, l))).then_some(moved)
        }).map(Some)
    }

    /// An int as a long: the sum it is over longs, where the path keeps that one an int.
    pub(super) fn widened(&mut self, path: &Path, x: &Bits) -> Bits {
        self.b.widened(&path.cond, x).unwrap_or_else(|| self.b.sext(x, 64))
    }
}
