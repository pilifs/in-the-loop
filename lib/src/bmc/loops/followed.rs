//! A loop followed a few times round under a few inputs, before anything is guessed about it ([`super`]).
//!
//! A sample ([`Model`]) gives every input a value, and so every gate that is made later: what an array of any values holds at a
//! place, a quotient, a choice. Where each branch goes the way the sample takes ([`Engine::guided`]), an iteration is one run of the
//! code, with no question to the solver. The state it begins in, and what each instruction takes from the operand stack, are made
//! the numbers they are for the sample, so that the run computes with numbers and makes no gates. The states it comes back to the
//! head in are ones that an input reaches.
//!
//! A statement that is broken in one of them is no invariant, whatever is stated beside it, and is not stated. Without these
//! states a search finds that out one iteration at a time: that a count is 0, then at most 1, then below what was asked for, each
//! in a round of its own, and with an excuse for each. Where a relation holds in some of them and not in others, they say with
//! what it is excused ([`excuses`]).
//!
//! Nothing rests on these states but the work: what is stated on their account is shown like anything else.

use super::*;

/// How many samples are followed, and how many times round the loop each.
const INPUTS: usize = 48;
const TURNS: usize = 16;

/// How often a loop inside the one that is followed goes round before the sample is given up.
pub(in crate::bmc) const INNER_TURNS: u32 = 64;

/// The most cells of an array that are made the numbers they are after each time round.
const SETTLED: usize = 64;

/// The inputs that were followed, and the states they come back to the loop's head in.
#[derive(Default)]
pub(super) struct Followed {
    pub(super) inputs: Vec<Model>,
    pub(super) states: Vec<Reached>,
    /// Whether one of them met what no path is followed past: no invariant leaves out the state it was in.
    pub(super) stopped: bool,
    /// The arrays in which one of them did something else than lay down a piece of a text ([`Form::Whole`]).
    pub(super) broken: BTreeSet<u64>,
}

/// A state at the loop's head that an input takes the path to: what was written on the way there, as the numbers it is for that input.
/// Anything else is what it was.
pub(super) struct Reached {
    /// Which of the inputs it is of.
    pub(super) input: usize,
    pub(super) numbers: BTreeMap<Scalar, i64>,
    /// The cells of the arrays written, by the arrays' allocations.
    pub(super) cells: BTreeMap<u64, Vec<Bits>>,
}

impl Engine<'_> {
    /// The states that the loop `probe` comes back to its head `at` in, from the state `base`, for a few inputs that take the path
    /// there. What was written on the way is added to `written`. A sample is followed until it leaves the loop, or does what
    /// this checker does not follow, or the state is of another structure.
    pub(super) fn follow(&mut self, base: &mut Path, probe: &Probe, at: usize, written: &mut BTreeMap<Place, (usize, bool)>) -> Result<Followed, Stop> {
        if self.previous.is_some() || self.guided.is_some() {
            return Ok(Followed::default());
        }
        // What a run is recorded to have met or taken for granted is what its paths do. These are none of them.
        let (leaving, mut noted) = (self.leaving.take(), self.noted());
        let followed = self.followed(base, probe, at, written, &mut noted);
        self.leaving = leaving;
        self.put_back(noted);
        followed
    }

    fn followed(&mut self, base: &mut Path, probe: &Probe, at: usize, written: &mut BTreeMap<Place, (usize, bool)>, noted: &mut Noted) -> Result<Followed, Stop> {
        let here = by_allocation(base);
        'over: loop {
            // Of an array that is given pieces of a text it is known which, and that is seen of one that holds none yet.
            self.as_buffers(base);
            let buffers: HashSet<u64> = self.pieces.keys().copied().collect();
            let (mut out, mut stopped, mut broken) = (Vec::new(), false, BTreeSet::new());
            let mut samples = self.samples(base);
            if samples.is_empty() {
                return Ok(Followed::default());
            }
            // Further ones, of each in turn, with other values of what the path's condition doesn't ask for.
            let more: Vec<Model> = (0..INPUTS.saturating_sub(MOST_MODELS)).map(|k| base.models[k % base.models.len()].salted((k as u64 + 77).wrapping_mul(0x9E37_79B9_7F4A_7C15))).collect();
            let known = samples.len();
            samples.extend(more);
            // The first, then those of the paths that were joined in this one, and then the first with other values.
            let others = MOST_MODELS..known;
            let chosen: Vec<usize> = (0..samples.len().min(1)).chain(others.take(INPUTS / 2)).chain(1..samples.len().min(MOST_MODELS)).chain(known..samples.len()).take(INPUTS).collect();
            let inputs: Vec<Model> = chosen.into_iter().map(|k| samples[k].clone()).collect();
            for (input, sample) in inputs.iter().enumerate() {
                let (mut first, mut model) = (base.clone(), sample.clone());
                self.settle_state(&mut first, &mut model);
                let mut state = first.clone();
                for _ in 0..TURNS {
                    state.models = vec![model.clone()];
                    state.probing = Some(probe.clone());
                    state.loose = true;
                    state.frames.last_mut().expect("a frame").summarized.insert(probe.head, true);
                    // How many paths there were says when paths are joined. These are none of the run's.
                    let count = (self.paths, self.aside);
                    self.guided = Some(model);
                    let ways = self.iterate(state);
                    model = self.guided.take().expect("set above");
                    (self.paths, self.aside) = count;
                    if self.pieces.keys().any(|made| here.contains_key(made) && !buffers.contains(made)) {
                        continue 'over;
                    }
                    let ways = ways?;
                    stopped |= ways.as_ref().is_some_and(|ways| ways.stopped.is_some());
                    let Some(mut back) = ways.and_then(|mut ways| ways.backs.pop()) else { break };
                    self.head(&mut back, at);
                    if let Some(before) = self.with_classes_of(base, &back, noted)? {
                        *base = before;
                        continue 'over;
                    }
                    let Ok(changed) = differences(&first, &back, true, |object, key| self.holds_default(object, key)) else { break };
                    out.push(self.reached(&mut back, &changed, &mut model, input, &mut broken));
                    written.extend(changed.places);
                    state = back;
                }
            }
            return Ok(Followed { inputs, states: out, stopped, broken });
        }
    }

    /// The input that `state` is of as one that takes the path to `start`, which is `base` but for what the loop writes, any value
    /// there: the ones that it has in `state`.
    pub(super) fn carried(&mut self, inputs: &[Model], state: &Reached, base: &Path, start: &Path, written: &BTreeMap<Place, (usize, bool)>) -> Model {
        let mut model = inputs[state.input].clone();
        let (was, here) = (by_allocation(base), by_allocation(start));
        for place in written.keys() {
            let numbers = match place {
                Place::Cells(made) if self.lays.contains_key(made) => vec![Scalar::Laid(*made, Part::Count)],
                Place::Cells(made) if self.pieces.contains_key(made) => vec![Scalar::From(*made), Scalar::Held(*made)],
                Place::Cells(made) => {
                    let cells = |path: &Path, there: &HashMap<u64, usize>| there.get(made).and_then(|&o| path.objects[o].array.as_ref()).map_or(Vec::new(), |array| array.cells.clone());
                    let is = state.cells.get(made).cloned().unwrap_or_else(|| cells(base, &was));
                    for (is, any) in is.iter().zip(&cells(start, &here)) {
                        self.b.carry(&mut model, is, any);
                    }
                    continue;
                }
                place => Scalar::of_place(place).into_iter().collect(),
            };
            for number in numbers {
                let Some(any) = self.scalar(start, &here, &number) else { continue };
                let is = match state.numbers.get(&number) {
                    Some(value) => Some(self.b.constant(*value, any.len())),
                    None => self.scalar(base, &was, &number),
                };
                if let Some(is) = is {
                    self.b.carry(&mut model, &is, &any);
                }
            }
        }
        model
    }

    /// What `of`, a number of the state `base` with the bits `bits` there, is in each of the states that were reached, and what it
    /// was when each of those inputs entered the loop.
    pub(super) fn reached_values(&mut self, reached: &mut Followed, base: &Path, there: &HashMap<u64, usize>, of: &Scalar, bits: &Bits) -> Option<(Vec<i64>, Vec<i64>)> {
        let entered: Vec<i64> = reached.inputs.iter_mut().map(|model| self.sampled(model, bits)).collect();
        let first = reached.states.iter().map(|state| entered[state.input]).collect();
        let Scalar::Less(one, two) = of else {
            return Some((reached.states.iter().map(|state| state.numbers.get(of).copied().unwrap_or(entered[state.input])).collect(), first));
        };
        let mut parts = Vec::with_capacity(2);
        for part in [one, two] {
            let bits = self.scalar(base, there, part)?;
            parts.push(self.reached_values(reached, base, there, part, &bits)?.0);
        }
        let less = |(x, y): (&i64, &i64)| { let by = x.wrapping_sub(*y); if bits.len() > 32 { by } else { i64::from(by as i32) } };
        Some((parts[0].iter().zip(&parts[1]).map(less).collect(), first))
    }

    /// The state that the iteration came back in, `changed` from the one the search began from, as the numbers it is for `model`. The
    /// next iteration computes with those too.
    fn reached(&mut self, back: &mut Path, changed: &Changed, model: &mut Model, input: usize, broken: &mut BTreeSet<u64>) -> Reached {
        self.settle_numbers(back, changed, model);
        let (mut numbers, mut cells) = (BTreeMap::new(), BTreeMap::new());
        for (place, _) in &changed.places {
            let of = match place {
                Place::Cells(made) if self.lays.contains_key(made) => {
                    // The next time round it goes on from the piece, and not from each write that made it.
                    match self.piece_laid(back, &changed.there, *made).filter(|piece| self.b.holds(model, piece.whole)) {
                        Some(piece) => {
                            let fill = &mut back.objects[changed.there[made]].fill;
                            *fill = fill.as_ref().map(|fill| self.lays[made].laid_again(fill, &piece));
                        }
                        None => {
                            broken.insert(*made);
                        }
                    }
                    vec![Scalar::Laid(*made, Part::Count), Scalar::Laid(*made, Part::Next)]
                }
                Place::Cells(made) if self.pieces.contains_key(made) => vec![Scalar::From(*made), Scalar::Held(*made)],
                Place::Cells(made) => {
                    let array = changed.there.get(made).and_then(|&o| back.objects[o].array.as_ref());
                    cells.extend(array.filter(|array| array.cells.len() <= SETTLED).map(|array| (*made, array.cells.clone())));
                    continue;
                }
                place => Scalar::of_place(place).into_iter().collect(),
            };
            for number in of {
                if let Some(bits) = self.scalar(back, &changed.there, &number) {
                    let value = self.sampled(model, &bits);
                    numbers.insert(number, value);
                }
            }
        }
        Reached { input, numbers, cells }
    }

    /// Makes every number of `state` the one it is for the input `model`.
    fn settle_state(&mut self, state: &mut Path, model: &mut Model) {
        let held = state.frames.iter_mut().flat_map(|frame| frame.locals.iter_mut().flatten().chain(&mut frame.stack)).chain(state.statics.values_mut());
        held.for_each(|value| settle_value(&mut self.b, model, value));
        for object in &mut state.objects {
            object.fields.values_mut().for_each(|value| settle_value(&mut self.b, model, value));
            if let Some(array) = &mut object.array {
                settle_bits(&mut self.b, model, &mut array.length);
                if array.cells.len() <= SETTLED {
                    array.cells.iter_mut().for_each(|cell| settle_bits(&mut self.b, model, cell));
                }
            }
            object.fill = object.fill.take().map(|fill| fills::settled(&mut self.b, &fill, model));
        }
    }

    /// Makes the numbers on the operand stack the ones they are for the input that is followed, before the next instruction takes
    /// them: what is read of a text is a number from there on, too.
    pub(in crate::bmc) fn settle_operands(&mut self, path: &mut Path) {
        let Some(mut model) = self.guided.take() else { return };
        let frame = path.frames.last_mut().expect("a frame");
        frame.stack.iter_mut().for_each(|value| settle_value(&mut self.b, &mut model, value));
        self.guided = Some(model);
    }

    /// Makes what an iteration wrote the numbers it is for the input `model`, so that the next one computes with numbers.
    fn settle_numbers(&mut self, state: &mut Path, changed: &Changed, model: &mut Model) {
        let b = &mut self.b;
        let mut value = |v: Option<&mut Val>| {
            if let Some(v) = v {
                settle_value(b, model, v);
            }
        };
        let object = |made: &u64| changed.there.get(made).copied();
        for (place, _) in &changed.places {
            match place {
                Place::Local(slot) => value(state.frames.last_mut().expect("a frame").locals.get_mut(*slot).and_then(Option::as_mut)),
                Place::Field(made, key) => value(object(made).and_then(|o| state.objects[o].fields.get_mut(key))),
                Place::Static(class, name) => value(state.statics.get_mut(&(class.clone(), name.clone()))),
                Place::Length(_) | Place::Cells(_) => {}
            }
        }
        for (place, _) in &changed.places {
            let (Place::Length(made) | Place::Cells(made)) = place else { continue };
            let Some(array) = object(made).and_then(|o| state.objects[o].array.as_mut()) else { continue };
            if matches!(place, Place::Length(_)) {
                settle_bits(&mut self.b, model, &mut array.length);
            } else if array.cells.len() <= SETTLED {
                array.cells.iter_mut().for_each(|cell| settle_bits(&mut self.b, model, cell));
            }
            let fill = &mut state.objects[changed.there[made]].fill;
            *fill = fill.as_ref().map(|fill| fills::settled(&mut self.b, fill, model));
        }
    }
}

/// Makes `bits` the number they are for the input `model`.
fn settle_bits(b: &mut Blaster, model: &mut Model, bits: &mut Bits) {
    for bit in bits.iter_mut().filter(|bit| **bit != TRUE && **bit != FALSE) {
        *bit = if b.holds(model, *bit) { TRUE } else { FALSE };
    }
}

fn settle_value(b: &mut Blaster, model: &mut Model, value: &mut Val) {
    if let Val::I(bits) | Val::J(bits) = value {
        settle_bits(b, model, bits);
    }
}

#[cfg(test)]
mod tests {
    use crate::bmc::tests::harness;
    use crate::bmc::{check, Options, Past};
    use crate::classfile::bytecode::{Cond, Kind};
    use crate::Verdict;

    /// `int x = 1; for (int i = 0; i < n; i++) x = (x + n) - i; if (n < 0 && x != 1) throw new AssertionError();`
    ///
    /// Each time round adds an input. As formulas, what forty-eight inputs come to in sixteen rounds each is 310,000 gates to work
    /// out. As numbers it is 100,000 with everything else that the search does.
    #[test]
    fn an_input_is_followed_with_numbers_and_makes_no_circuits() {
        let cp = harness("(I)V", |code, _, fail| {
            let (top, done) = (code.label(), code.label());
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.iconst(1);
            code.store(Kind::Int, 2);
            code.bind(top);
            code.load(Kind::Int, 1);
            code.load(Kind::Int, 0);
            code.if_icmp(Cond::Ge, done);
            code.load(Kind::Int, 2);
            code.load(Kind::Int, 0);
            code.op(0x60); // iadd
            code.load(Kind::Int, 1);
            code.op(0x64); // isub
            code.store(Kind::Int, 2);
            code.iinc(1, 1);
            code.goto(top);
            code.bind(done);
            let fine = code.label();
            code.load(Kind::Int, 0);
            code.iconst(0);
            code.if_icmp(Cond::Ge, fine);
            code.load(Kind::Int, 2);
            code.iconst(1);
            code.if_icmp(Cond::Ne, fail);
            code.bind(fine);
        });
        let out = check(&cp, "Check", "check", &Options { past: Past::Covered, unwind: 1, ..Options::default() }).unwrap();
        assert_eq!((out.verdict, out.loops.len()), (Verdict::Verified, 1), "{:?}", out.problem);
        assert!(out.evaluated < 200_000, "{} gates worked out", out.evaluated);
    }
}
