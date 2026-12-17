//! An application of the engine's public API. Each slot handles one job.
//! The caller routes jobs, retains inputs and decides what to do with effects.
#![forbid(unsafe_code)]

use itl_engine::{At, Event, Owner, ReplayError, Rule};

pub const DEFAULT_AGENTS: u32 = 4096;
pub const DEFAULT_PARTITIONS: u32 = 4;

/// A completion belongs to one job and one attempt, even after a restart.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Request {
    pub job: u32,
    pub attempt: u8,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Input {
    Start(u32),
    LostAck(Request),
    Failed(Request),
    Completed(Request),
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum State {
    #[default]
    Idle,
    Running(Request),
    Uncertain(Request),
    Done(Request),
    Exhausted(Request),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Effect {
    Execute(Request),
    Reconcile(Request),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Decision {
    Started,
    Check,
    Retry,
    Completed,
    Exhausted,
    Ignored,
}

/// Retry one confirmed failure. A missing acknowledgement only warrants a
/// status check. A stale response cannot settle the current attempt.
#[derive(Clone, Copy, Debug)]
pub struct Worker;

impl Rule for Worker {
    type Input = Input;
    type State = State;
    type Decision = Decision;
    type Effect = Effect;

    fn transition(
        &self,
        state: &mut State,
        _: At,
        input: &Input,
        effects: &mut Vec<Effect>,
    ) -> Decision {
        use State::{Idle, Running, Uncertain};
        match (*state, *input) {
            (Idle, Input::Start(job)) => {
                let request = Request { job, attempt: 1 };
                *state = Running(request);
                effects.push(Effect::Execute(request));
                Decision::Started
            }
            (Running(active), Input::LostAck(request)) if active == request => {
                *state = Uncertain(request);
                effects.push(Effect::Reconcile(request));
                Decision::Check
            }
            (Running(active) | Uncertain(active), Input::Failed(request)) if active == request => {
                if request.attempt == 1 {
                    let retry = Request { attempt: 2, ..request };
                    *state = Running(retry);
                    effects.push(Effect::Execute(retry));
                    Decision::Retry
                } else {
                    *state = State::Exhausted(request);
                    Decision::Exhausted
                }
            }
            (Running(active) | Uncertain(active), Input::Completed(request)) if active == request => {
                *state = State::Done(request);
                Decision::Completed
            }
            _ => Decision::Ignored,
        }
    }
}

// A round-robin mapping keeps job IDs stable across partition counts.
// Start every worker, observe the first attempt, then deliver replies in
// reverse slot order to exercise interleaved histories.
fn history(partition: u32, partitions: u32, slots: u32) -> Vec<Event<Input>> {
    let job = |run| partition + partitions * run;
    let mut events = Vec::with_capacity(4 * slots as usize);
    for run in 0..slots {
        events.push(Event { run, input: Input::Start(job(run)) });
    }
    for run in 0..slots {
        let request = Request { job: job(run), attempt: 1 };
        let input = match request.job % 4 {
            0 => Input::LostAck(request),
            2 => Input::Completed(request),
            _ => Input::Failed(request),
        };
        events.push(Event { run, input });
    }
    for run in (0..slots).rev() {
        let first = Request { job: job(run), attempt: 1 };
        let retry = Request { attempt: 2, ..first };
        let input = match first.job % 4 {
            1 => {
                events.push(Event { run, input: Input::Failed(first) });
                Input::Completed(retry)
            }
            3 => Input::Failed(retry),
            _ => Input::Completed(first),
        };
        events.push(Event { run, input });
    }
    events
}

type Record = (At, Decision, Option<Effect>);

fn check(
    owner: &mut Owner<Worker>,
    batch: &[Event<Input>],
    expected: &[Record],
) -> Result<(), String> {
    let mut rows = expected.iter();
    let mut same = true;
    owner
        .replay(owner.next_offset(), batch, |at, decision, effects| {
            same &= rows.next().is_some_and(|(position, answer, request)| {
                at == *position && decision == *answer && effects == request.as_slice()
            });
        })
        .map_err(|e| e.to_string())?;
    if !same || rows.next().is_some() {
        return Err("restart changed a decision or effect".into());
    }
    Ok(())
}

/// Simulate independent partitions on one thread. All replies are scripted.
/// Each partition loses its owner once and rebuilds from its in-memory log.
pub fn demo(agents: u32, partitions: u32) -> Result<String, String> {
    if !(1..=1_000_000).contains(&agents) || !(1..=agents.min(1024)).contains(&partitions) {
        return Err("choose 1..=1000000 agents and 1..=min(agents, 1024) partitions".into());
    }
    let (mut events, mut retries, mut checks, mut ignored, mut done) = (0, 0, 0, 0, 0);
    for partition in 0..partitions {
        let slots = (agents - partition).div_ceil(partitions);
        let log = history(partition, partitions, slots);
        let cut = 2 * slots as usize;
        let mut reference = Owner::new(Worker, slots as usize);
        let mut trace = Vec::with_capacity(log.len());
        reference
            .replay(0, &log, |at, decision, effects| {
                trace.push((at, decision, effects.first().copied()));
                match decision {
                    Decision::Retry => retries += 1,
                    Decision::Check => checks += 1,
                    Decision::Ignored => ignored += 1,
                    _ => {}
                }
            })
            .map_err(|e| e.to_string())?;
        events += log.len();

        let mut original = Owner::new(Worker, slots as usize);
        check(&mut original, &log[..cut], &trace[..cut])?;
        let repeated = original.replay(0, &log[..cut], |_, _, _| {});
        if repeated != Err(ReplayError::Discontinuity { expected: cut as u64, found: 0 }) {
            return Err("repeated batch escaped the partition order check".into());
        }
        drop(original);
        let mut restored = Owner::new(Worker, slots as usize);
        check(&mut restored, &log[..cut], &trace[..cut])?;
        check(&mut restored, &log[cut..], &trace[cut..])?;
        for slot in 0..slots {
            let state = restored.state(slot);
            if state != reference.state(slot) {
                return Err(format!("state changed in partition {partition} slot {slot}"));
            }
            match state {
                Some(State::Done(_)) => done += 1,
                Some(State::Exhausted(_)) => {}
                _ => return Err("a worker still has unresolved work".into()),
            }
        }
    }
    Ok(format!(
        "agents={agents} partitions={partitions} events={events} completed={done} exhausted={} \
         retries={retries} reconciliations={checks} ignored={ignored} restarts={partitions} replay=verified",
        agents - done
    ))
}
