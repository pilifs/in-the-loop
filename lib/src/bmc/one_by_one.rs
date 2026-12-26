//! Claims about any number beside a few choices of others, such as a common divisor of every `n` and some small `d`, or a
//! rounding of every `n` in each of a few ways. All choices together are one question with products and quotients of unknown
//! numbers. Each by itself has constants there: a product by one is a sum, and a loop that goes round as often as one says has
//! a known end ([`ROUNDS`]).
//!
//! Which way is quicker is not known beforehand. So a check asks about all of them together for a part of its time ([`SHARE`]),
//! and where that has no answer it is run again for each choice, with constants for these parameters and a solver that knows
//! nothing of the other choices ([`in_parts`]). The values that the parameters can have are those that one path of the harness's
//! guard leaves them, and another may leave more. So one run more is about every other input, of which there mostly is none. It
//! may have parts of its own.

use super::*;

/// The most choices, and the most values that a parameter has.
const CHOICES: i128 = 64;
const VALUES: i128 = 16;
/// How often what none of some choices has is taken in parts again.
const DEPTH: usize = 4;
/// All choices together have one part in so many of the time.
const SHARE: u32 = 3;
/// How often a loop goes round whose every round is decided by constants, whatever `--unwind` says.
pub(super) const ROUNDS: u32 = 1024;

/// A parameter by its slot, with the least and the greatest value that it can have.
pub type Small = (u32, i64, i64);

/// Some of a check's inputs: those where some parameters have these values and that are outside of every one of some ranges, each
/// a range of one parameter or more. By itself it is all of them.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Part {
    pub(super) fixed: Vec<(u32, i64)>,
    outside: Vec<Vec<Small>>,
}

/// The inputs of a part in parts: one for each choice of the small parameters, and what none of them has. The last one comes
/// first where they are taken from the end.
fn parts(of: &Part, small: &[Small]) -> Vec<Part> {
    if small.is_empty() {
        return Vec::new();
    }
    let mut choices = vec![of.fixed.clone()];
    for &(slot, low, high) in small {
        choices = choices.into_iter().flat_map(|choice| (low..=high).map(move |value| [&choice[..], &[(slot, value)]].concat())).collect();
    }
    let rest = Part { fixed: of.fixed.clone(), outside: [&of.outside[..], &[small.to_vec()]].concat() };
    [rest].into_iter().chain(choices.into_iter().rev().map(|fixed| Part { fixed, outside: of.outside.clone() })).collect()
}

/// The answer about all inputs by those about parts of them, where the first check has none and names small parameters. It has
/// the cost of every run, and rests on what each proof does.
pub(super) fn in_parts(first: Outcome, mut run: impl FnMut(Part) -> Result<Outcome, Error>) -> Result<Outcome, Error> {
    let mut open = if first.settles() { Vec::new() } else { parts(&Part::default(), &first.small) };
    if open.is_empty() {
        return Ok(first);
    }
    let (mut together, mut proof, mut runs, mut costs) = (Some(first), None::<Outcome>, 0, Vec::new());
    let mut answer = loop {
        let Some(part) = open.pop() else { break proof.expect("some part") };
        let mut one = run(part.clone())?;
        runs += 1;
        let more = if one.settles() { Vec::new() } else { parts(&part, &one.small) };
        if !more.is_empty() {
            open.extend(more);
            costs.push(one);
        } else if one.verdict == Verdict::Verified {
            if let Some(before) = proof.take() {
                one.rest_on(&before);
                costs.push(before);
            }
            proof = Some(one);
        } else {
            costs.extend(proof);
            // The first check may have found an input that a run of the code confirms.
            break match together.take_if(|first| one.verdict == Verdict::Unverifiable && first.verdict == Verdict::Violation) {
                Some(first) => {
                    costs.push(one);
                    first
                }
                None => one,
            };
        }
    };
    costs.extend(together);
    costs.iter().for_each(|other| answer.cost_as_well(other));
    answer.parts = runs;
    Ok(answer)
}

impl Engine<'_> {
    /// The value that a parameter has in every input of the check's part.
    pub(super) fn fixed(&self, slot: u32) -> Option<i64> {
        self.part.fixed.iter().find(|(of, _)| *of == slot).map(|(_, value)| *value)
    }

    /// What holds of the inputs of the check's part beside the values that are fixed.
    pub(super) fn outside(&mut self) -> Vec<Lit> {
        self.part.outside.clone().into_iter().map(|ranges| {
            let inside: Vec<Lit> = ranges.into_iter().flat_map(|(slot, low, high)| {
                let word = self.params.iter().find(|(of, ..)| *of == slot).expect("a parameter").2.clone();
                let [low, high] = [low, high].map(|end| self.b.constant(end, word.len()));
                [self.b.sle(&low, &word), self.b.sle(&word, &high)]
            }).collect();
            -self.b.all(&inside)
        }).collect()
    }

    /// Leaves the check a part of its time, unless it has no parameters with a few values, few enough choices of these and
    /// another parameter that can be anything. An input that is no whole number is not looked at, and no proof may be recorded,
    /// which would be one of many.
    pub(super) fn ask_together_first(&mut self, path: &Path) {
        let whole = |t: &Type| !matches!(t, Type::Float | Type::Double);
        let numbers = self.params.iter().all(|(_, t, _)| whole(t)) && self.arrays.is_empty() && self.string_arrays.is_empty() && self.object_arrays.is_empty()
            // proof-03's texts of any length are inputs too, and no parameter with a few values.
            && self.texts.is_empty();
        let plain = self.pure.is_none() && self.frame.is_none() && !self.b.takes_terms() && self.b.transcript_path().is_none();
        if !numbers || !plain || !self.part.fixed.is_empty() || self.part.outside.len() == DEPTH || !self.small.is_empty() {
            return;
        }
        let bounds = self.b.bounds(&path.cond);
        let (mut small, mut choices, mut any) = (Vec::new(), 1, false);
        for (slot, _, word) in self.params.clone() {
            let (low, high) = self.b.limits_under(&bounds, &word);
            if high - low >= VALUES {
                any = true;
            } else if low < high {
                choices *= high - low + 1;
                if choices > CHOICES {
                    return;
                }
                small.push((slot, low as i64, high as i64));
            }
        }
        if any && !small.is_empty() {
            self.small = small;
            let now = Instant::now();
            self.deadline = now + self.deadline.saturating_duration_since(now) / SHARE;
        }
    }

    /// A parameter that the path leaves one value is a constant in what the harness holds and calls the method with. So the ones
    /// that a guard names, as in `d == 2 || d == 5`, are constants on their paths.
    pub(super) fn settle_parameters(&mut self, path: &mut Path, args: &mut [Val]) {
        let bounds = self.b.bounds(&path.cond);
        for (_, _, word) in self.params.clone() {
            let (low, high) = self.b.limits_under(&bounds, &word);
            if low != high || self.b.takes_terms() || self.b.constant_value(&word).is_some() {
                continue;
            }
            let constant = self.b.constant(low as i64, word.len());
            let held = path.frames.iter_mut().flat_map(|frame| frame.locals.iter_mut().flatten().chain(&mut frame.stack));
            for value in held.chain(args.iter_mut()) {
                match value {
                    Val::I(held) | Val::J(held) if *held == word => held.clone_from(&constant),
                    _ => {}
                }
            }
        }
    }
}

impl Outcome {
    /// Whether this is an answer. A counterexample on a path past a loop that an invariant covers may be none ([`Outcome::loops`]).
    fn settles(&self) -> bool {
        self.verdict == Verdict::Verified || self.verdict == Verdict::Violation && self.loops.is_empty()
    }

    pub(super) fn cost_as_well(&mut self, other: &Outcome) {
        macro_rules! add {
            ($($field:ident),*) => { $(self.$field += other.$field;)* };
        }
        add!(paths, merges, solves, arithmetic_answers, conflicts, inputs_tried, calls_tried, calls_drawn, calls_mended, step_checks, solving, evaluated, evaluating, clauses, variables, divisions, refined,
            multiplications, refined_multiplications, reciprocals, reciprocals_proved, quotients, common_divisors, odd_parts, read_backs, read_backs_proved,
            word_operations, seconds, loading, decoding, encoding, witness, tied, summaries_reused, calls_as_one_function, calls_related);
    }

    /// Adds what another proof takes for granted.
    fn rest_on(&mut self, other: &Outcome) {
        macro_rules! unite {
            ($($field:ident),*) => { $(for one in &other.$field {
                if !self.$field.contains(one) {
                    self.$field.push(one.clone());
                }
            })* };
        }
        // proof-03: what the invariants say of two numbers, and the arrays without cells, are what a proof rests on too.
        unite!(assumed, loops, exhausted, relations, large_arrays);
        for gap in &other.gaps {
            match self.gaps.iter_mut().find(|known| known.id == gap.id && known.treatment == gap.treatment) {
                Some(known) => {
                    let more: Vec<String> = gap.sites.iter().filter(|site| !known.sites.contains(site)).cloned().collect();
                    known.sites.extend(more);
                }
                None => self.gaps.push(gap.clone()),
            }
        }
        self.assumption_ids.extend(other.assumption_ids.clone());
    }
}

#[cfg(test)]
mod tests {
    use super::super::tests::harness;
    use super::*;

    fn fixed(values: &[(u32, i64)]) -> Part {
        Part { fixed: values.to_vec(), ..Part::default() }
    }

    fn outside(ranges: &[&[Small]]) -> Part {
        Part { outside: ranges.iter().map(|small| small.to_vec()).collect(), ..Part::default() }
    }

    /// An overflowing count of choices must never turn a reachable failure into a proof over an empty list.
    // guards: esc-ad7fcdc605e94105913f46538ff2880d
    #[test]
    fn too_many_choices_leave_the_counterexample_reachable() {
        // With wrapping counts the 128th boolean restarts the list after the first 16. At 175 even the
        // retained choices fill 64 bits, although no list should have been made in the first place.
        let cp = harness(&format!("(I{})V", "Z".repeat(175)), |code, writer, fail| {
            code.max_locals = 176;
            // Enter a method with all the inputs still free, then fail at zero.
            code.op_u16(0xbb, writer.pool.class("Check"));
            code.op_u16(0xb7, writer.pool.method_ref("Check", "<init>", "()V"));
            code.load(Kind::Int, 0);
            code.if_zero(Cond::Eq, fail);
        });
        let answer = check(&cp, "Check", "check", &Options::default()).unwrap();
        assert_eq!(answer.verdict, Verdict::Violation, "{:?}", answer.problem);
        assert_eq!(answer.raw_inputs[&0], "0");
    }

    /// Each choice of a value for every small parameter, and what none of them has. That is taken apart in the same way.
    #[test]
    fn the_parts_are_every_input_once() {
        let small = [(0, -1, 1), (3, 5, 6)];
        let of = |a, b| fixed(&[(0, a), (3, b)]);
        let mut all = parts(&Part::default(), &small);
        all.reverse();
        assert_eq!(all, [of(-1, 5), of(-1, 6), of(0, 5), of(0, 6), of(1, 5), of(1, 6), outside(&[&small])]);
        let again = parts(&all[6], &[(3, 7, 7)]);
        assert_eq!(again, [outside(&[&small, &[(3, 7, 7)]]), Part { fixed: vec![(3, 7)], ..outside(&[&small]) }]);
        assert!(parts(&Part::default(), &[]).is_empty());
    }

    /// `b != 5`, of the inputs in a part and no others.
    #[test]
    fn a_check_of_a_part_is_about_its_inputs() {
        let cp = harness("(II)V", |code, _, fail| {
            code.load(Kind::Int, 1);
            code.iconst(5);
            code.if_icmp(Cond::Eq, fail);
        });
        for (part, wrong) in [
            (Part::default(), true),
            (fixed(&[(1, 4)]), false),
            (fixed(&[(0, -7), (1, 5)]), true),
            (outside(&[&[(1, 0, 5)]]), false),
            (outside(&[&[(1, 0, 4)], &[(1, 6, 9)]]), true),
            (outside(&[&[(0, 0, 9), (1, 5, 5)]]), true),
            (outside(&[&[(1, 0, 4)], &[(1, 5, 9)]]), false),
            (outside(&[&[(1, i32::MIN.into(), i32::MAX.into())]]), false),
        ] {
            let out = check(&cp, "Check", "check", &Options { part: part.clone(), ..Options::default() }).unwrap();
            assert_eq!(out.verdict, if wrong { Verdict::Violation } else { Verdict::Verified }, "{part:?}: {:?}", out.problem);
            if wrong {
                let a: i32 = out.raw_inputs[&0].parse().unwrap();
                assert_eq!(out.raw_inputs[&1], "5", "{part:?}");
                assert!(part.fixed.iter().all(|(slot, value)| *slot == 1 || *value == i64::from(a)), "{part:?} at {a}");
                assert!(part.outside.iter().flatten().all(|(slot, ..)| *slot == 1 || !(0..=9).contains(&a)), "{part:?} at {a}");
            }
        }
    }

    /// The runs about parts say what the one about all inputs did not. A proof has what each of them rests on, and nothing of the
    /// first. One without an answer leaves it open, or leaves the input that the first one found. Every run counts as a cost.
    #[test]
    fn an_answer_is_put_together_from_those_about_the_parts() {
        let cp = harness("(I)V", |_, _, _| {});
        let made = check(&cp, "Check", "check", &Options::default()).unwrap();
        let of = |verdict, name: &str, small: &[Small]| Outcome { verdict, paths: 1, assumed: vec![name.into()], loops: vec![name.into()], small: small.to_vec(), problem: Some(name.into()), ..made.clone() };
        use Verdict::*;
        let choice = |part: &Part| part.fixed.last().map(|(_, value)| *value);
        let ask = |first: Verdict, says: &dyn Fn(Option<i64>) -> Outcome| in_parts(of(first, "all", &[(0, 1, 2)]), |part| Ok(says(choice(&part)))).unwrap();

        let proof = ask(Unverifiable, &|choice| of(Verified, &format!("{choice:?}"), &[]));
        assert_eq!((proof.verdict, proof.parts, proof.paths), (Verified, 3, 4));
        assert_eq!(proof.assumed, ["None", "Some(2)", "Some(1)"]);
        assert_eq!(proof.loops, proof.assumed);

        let open = ask(Unverifiable, &|choice| of(if choice == Some(2) { Unverifiable } else { Verified }, "part", &[]));
        assert_eq!((open.verdict, open.parts, open.paths, open.problem.as_deref()), (Unverifiable, 2, 3, Some("part")));
        let found = ask(Violation, &|_| of(Unverifiable, "part", &[]));
        assert_eq!((found.verdict, found.parts, found.paths, found.problem.as_deref()), (Violation, 1, 2, Some("all")));
        let better = ask(Violation, &|choice| Outcome { loops: Vec::new(), ..of(if choice == Some(2) { Violation } else { Verified }, "part", &[]) });
        assert_eq!((better.verdict, better.parts, better.paths, better.problem.as_deref()), (Violation, 2, 3, Some("part")));

        // What the first choices leave has two choices more, and then nothing.
        let mut left = 1;
        let nested = in_parts(of(Unverifiable, "all", &[(0, 1, 2)]), |part| Ok(match choice(&part) {
            None if left > 0 => {
                left -= 1;
                of(Unverifiable, "rest", &[(0, 7, 8)])
            }
            _ => of(Verified, "part", &[]),
        })).unwrap();
        assert_eq!((nested.verdict, nested.parts, nested.paths), (Verified, 6, 7));
        assert_eq!(nested.assumed, ["part"]);

        let settled = in_parts(Outcome { loops: Vec::new(), ..of(Violation, "all", &[(0, 1, 2)]) }, |_| unreachable!("it has an answer")).unwrap();
        assert_eq!((settled.verdict, settled.parts), (Violation, 0));
    }
}
