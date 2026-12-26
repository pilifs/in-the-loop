//! What is tried where a loop goes round more often than the bound.
//!
//! The own checker unwinds a loop up to `--unwind` times and covers what comes after with an invariant
//! ([`crate::bmc::loops`]). No one way of using the two answers every question, so a question is asked in up to four:
//!
//! 1. **Within the bound.** A path that needs another iteration is given up. A counterexample found here is of a state a
//!    run reaches. Where no path was given up, this is the whole answer. Where one was, nothing but a counterexample can come
//!    of it any more, and it has a third of the time: of 151 that it gave in questions about streams all but one came in the
//!    first sixteen seconds of 240, and that one in the first third. A question whose paths are many leaves the rest to the next one.
//! 2. **From their entry.** The loops that ran out of their unwinding are given an invariant of all their iterations,
//!    where they are entered, and the others are unwound as before. The state there is mostly the simplest the loop has:
//!    what each number was is a constant, or what the constructor computed, and one search covers every iteration. It has three
//!    quarters of the time: of 471 questions about streams it gave 99 answers, and where it ran out of time neither of the next
//!    two gave any.
//! 3. **Further.** The bound is doubled, up to [`MOST_UNWIND`], for as long as the second attempt took. This is for a claim
//!    that fails late: a state that an invariant allows is no counterexample, so one that the interpreter or a JVM does not
//!    repeat says nothing.
//! 4. **Past the bound.** The loops are unwound to the bound, and given an invariant from the state they are in then. A
//!    loop whose first iterations differ from the others (one that makes a buffer at the first read) has a simpler one there.
//!
//! The first answer ends it. Where there is none, the last attempt's account is the one given. Where that attempt ran out
//! of time the second's is, if it did not: it says which loop stopped the proof and why, and the time limit does not. Each
//! run is recorded with what it did and its bound ([`Attempt`]), and none goes past the check's deadline.

use crate::bmc::{LoopAt, Past, TOO_LONG};
use crate::deadline::{Attempt, Run};
use crate::jbmc::JbmcResult;
use crate::Error;
use std::collections::BTreeSet;
use std::sync::Arc;
use std::time::{Duration, Instant};

/// The least that the bound is raised for, whatever the second attempt took.
const FURTHER: Duration = Duration::from_secs(5);

/// The greatest bound that is tried unless a greater one was asked for.
const MOST_UNWIND: u32 = 1 << 10;

/// What the second attempt's account ends with where the last one was cut short.
const NO_TIME_LEFT: &str = "The last attempt, to cover the loops past the bound, ran out of time (--timeout)";

/// Asks one question ([`crate::attempts`]). `run` runs the checker once, and `settled` says whether what it found answers
/// the question: a counterexample of a state no run reaches does not. Gives the answer, and the bound it was found under.
pub fn ask(
    mut run: impl FnMut(Past, u32, Duration) -> Result<JbmcResult, Error>,
    mut settled: impl FnMut(&mut JbmcResult) -> Result<bool, Error>,
    unwind: u32,
    budget: Duration,
    runs: &mut Vec<Run>,
) -> Result<(JbmcResult, u32), Error> {
    let started = Instant::now();
    let left = || budget.saturating_sub(started.elapsed());
    let mut asked = |past: Past, unwind: u32, budget: Duration| -> Result<(JbmcResult, bool, Run), Error> {
        let loops = match past {
            Past::GivenUp(_) => "given up at the bound",
            Past::FromEntry(_) => "covered from their entry",
            Past::Covered => "covered past the bound",
        };
        let mut result = run(past, unwind, budget)?;
        let answered = settled(&mut result)?;
        let record = Run { attempt: Some(Attempt { loops, unwind, answered }), ..Run::of(&result, "proof", budget) };
        Ok((result, answered, record))
    };
    // A violation that only arrays too long to be written down show. It is no answer, and says more than that a loop was not covered.
    let mut long: Option<(JbmcResult, u32)> = None;
    let too_long = |result: &JbmcResult| result.problem.as_deref().is_some_and(|problem| problem.starts_with(TOO_LONG));
    let (within, answered, record) = asked(Past::GivenUp(budget / 3), unwind, budget)?;
    let loops = exhausted(&within);
    if answered || loops.is_empty() || left().is_zero() || crate::equivalence::refuses_gaps(&within) {
        runs.push(Run { attempt: None, ..record });
        return Ok((within, unwind));
    }
    runs.push(record);
    if too_long(&within) {
        long = Some((within, unwind));
    }
    let began = Instant::now();
    let (mut entry, answered, record) = asked(Past::FromEntry(Arc::new(loops)), unwind, left() * 3 / 4)?;
    runs.push(record);
    if answered {
        return Ok((entry, unwind));
    }
    let further = Instant::now() + began.elapsed().max(FURTHER).min(left() / 2);
    let mut bound = unwind.max(1);
    while bound < MOST_UNWIND {
        bound = (bound * 2).min(MOST_UNWIND);
        let share = further.saturating_duration_since(Instant::now());
        if share.is_zero() {
            break;
        }
        let (more, answered, record) = asked(Past::GivenUp(share), bound, share)?;
        runs.push(record);
        if answered {
            return Ok((more, bound));
        }
        let last = more.out_of_time() || exhausted(&more).is_empty();
        if long.is_none() && too_long(&more) {
            long = Some((more, bound));
        }
        if last {
            break;
        }
    }
    let (past, answered, record) = asked(Past::Covered, unwind, left())?;
    runs.push(record);
    if let Some(found) = long.filter(|_| !answered) {
        return Ok(found);
    }
    if !answered && past.out_of_time() && !entry.out_of_time() {
        if let Some(problem) = &mut entry.problem {
            problem.push_str(". ");
            problem.push_str(NO_TIME_LEFT);
            return Ok((entry, unwind));
        }
    }
    Ok((past, unwind))
}

/// The loops that ran out of their unwinding.
fn exhausted(result: &JbmcResult) -> BTreeSet<LoopAt> {
    result.native.iter().flat_map(|native| &native.exhausted_unwinding).map(|it| (it.class.replace('.', "/"), it.method.clone(), it.pc)).collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::bmc::tests::harness;
    use crate::bmc::{check, Options};
    use crate::classfile::bytecode::{Cond, Kind};
    use crate::classpath::ClassPath;
    use crate::Verdict;

    /// `int x = 0; for (int i = 0; i < n; i++) x = (x * 5 + 3) & 63; if (x == value) throw new AssertionError();`
    ///
    /// After 1, 2, ... rounds `x` is 3, 18, 29, 20, 39, 6, ..., and after 64 rounds each number below 64 has had its turn.
    fn never(value: i32) -> ClassPath {
        harness("(I)V", |code, _, fail| {
            let (top, done) = (code.label(), code.label());
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.iconst(0);
            code.store(Kind::Int, 2);
            code.bind(top);
            code.load(Kind::Int, 1);
            code.load(Kind::Int, 0);
            code.if_icmp(Cond::Ge, done);
            code.load(Kind::Int, 2);
            code.iconst(5);
            code.op(0x68); // imul
            code.iconst(3);
            code.op(0x60); // iadd
            code.iconst(63);
            code.op(0x7e); // iand
            code.store(Kind::Int, 2);
            code.iinc(1, 1);
            code.goto(top);
            code.bind(done);
            code.load(Kind::Int, 2);
            code.iconst(value);
            code.if_icmp(Cond::Eq, fail);
        })
    }

    /// The answer to the claim that `x` is never `value`, which it is after `rounds`, the bound it was found under, and what each
    /// attempt was. An input past an invariant is one that a run repeats where it gives the loop that many rounds.
    fn asked(value: i32, rounds: i32, unwind: u32) -> (Verdict, u32, Vec<Option<(&'static str, u32, bool)>>) {
        let cp = never(value);
        let run = |past: Past, unwind: u32, timeout: Duration| {
            check(&cp, "Check", "check", &Options { past, unwind, timeout, ..Options::default() }).map(|out| out.into_jbmc_result("bmc.log".into()))
        };
        let settled = |result: &mut JbmcResult| {
            Ok(match result.verdict {
                Verdict::Violation => result.raw_inputs[&0].parse::<i32>().unwrap() % 64 == rounds,
                verdict => verdict == Verdict::Verified,
            })
        };
        let mut runs = Vec::new();
        let (result, bound) = ask(run, settled, unwind, Duration::from_secs(60), &mut runs).unwrap();
        assert!(runs.iter().all(|run| run.purpose == "proof"));
        (result.verdict, bound, runs.into_iter().map(|run| run.attempt.map(|a| (a.loops, a.unwind, a.answered))).collect())
    }

    const UP: &str = "given up at the bound";
    const ENTRY: &str = "covered from their entry";

    /// Past an invariant `x` is any number below 64, whatever `n` is. Only a bound of six rounds or more has the input.
    #[test]
    fn a_claim_that_fails_late_is_refuted_by_a_larger_bound() {
        let (verdict, bound, runs) = asked(6, 6, 2);
        assert_eq!((verdict, bound), (Verdict::Violation, 8), "{runs:?}");
        assert_eq!(runs, [Some((UP, 2, false)), Some((ENTRY, 2, false)), Some((UP, 4, false)), Some((UP, 8, true))]);
    }

    #[test]
    fn a_claim_of_every_iteration_is_proved_from_the_entry() {
        let (verdict, bound, runs) = asked(64, -1, 2);
        assert_eq!((verdict, bound), (Verdict::Verified, 2), "{runs:?}");
        assert_eq!(runs, [Some((UP, 2, false)), Some((ENTRY, 2, true))]);
    }

    /// The last attempt is cut short by the clock, which says nothing of the claim. The second said what stopped it.
    #[test]
    fn a_reason_found_earlier_is_told_where_the_last_attempt_ran_out_of_time() {
        const WHY: &str = "a loop was not fully unwound: an iteration changes a list";
        let cp = never(6);
        let given_up = check(&cp, "Check", "check", &Options { past: Past::GivenUp(Duration::MAX), unwind: 2, ..Options::default() }).unwrap().into_jbmc_result("bmc.log".into());
        let ask = |why: &str| {
            let run = |past: Past, _: u32, _: Duration| {
                let problem = match past {
                    Past::GivenUp(_) => return Ok(given_up.clone()),
                    Past::FromEntry(_) => why.to_string(),
                    Past::Covered => "the engine did not finish within the time limit".to_string(),
                };
                Ok(JbmcResult { ending: crate::jbmc::Ending::of_native(Verdict::Unverifiable, Some(&problem)), problem: Some(problem), ..given_up.clone() })
            };
            let mut runs = Vec::new();
            let (result, bound) = super::ask(run, |_| Ok(false), 2, Duration::from_secs(60), &mut runs).unwrap();
            assert_eq!((bound, runs.last().unwrap().attempt.as_ref().map(|a| a.loops)), (2, Some("covered past the bound")));
            (result.out_of_time(), result.problem.unwrap())
        };
        assert_eq!(ask(WHY), (false, format!("{WHY}. {NO_TIME_LEFT}")));
        // Where both ran out of time, that is the account.
        let late = "the solver did not finish within the time limit";
        assert_eq!(ask(late), (true, "the engine did not finish within the time limit".to_string()));
    }

    /// A path that was given up leaves the first attempt nothing to prove, so that it ends at its share of the time and the next one
    /// begins. The run says that it ran out of time, and still which loop it was.
    #[test]
    fn a_first_attempt_that_gave_a_path_up_leaves_time_for_the_next() {
        let cp = never(64);
        let mut asked = Vec::new();
        let run = |past: Past, unwind: u32, timeout: Duration| {
            asked.push(past.clone());
            let past = if let Past::GivenUp(_) = past { Past::GivenUp(Duration::ZERO) } else { past };
            check(&cp, "Check", "check", &Options { past, unwind, timeout, ..Options::default() }).map(|out| out.into_jbmc_result("bmc.log".into()))
        };
        let mut runs = Vec::new();
        let (result, _) = super::ask(run, |result| Ok(result.verdict == Verdict::Verified), 2, Duration::from_secs(60), &mut runs).unwrap();
        assert_eq!(result.verdict, Verdict::Verified);
        assert!(matches!(&asked[..], [Past::GivenUp(most), Past::FromEntry(loops)] if *most == Duration::from_secs(20) && loops.len() == 1), "{asked:?}");
    }

    #[test]
    fn a_claim_answered_within_the_bound_has_one_attempt() {
        assert_eq!(asked(3, 1, 4), (Verdict::Violation, 4, vec![None]));
    }
}
