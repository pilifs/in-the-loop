//! Seeded interruptions of committed deliveries to an idempotent sink.
//! Compare exact frames and the complete sink at the rejoin boundary.
use super::{Action, Error, Input, Inventory, Item, Plan};
use crate::journal::{recover, simulation::{sweep, Checkpoint, Cut, Memory, Trial}, Head, Identity, Journal};
use crate::{Event, Owner};
use serde::Serialize;
use std::io;

const ID: Identity = Identity { stream: "simulation", revision: "delivery/v1", slots: 1 };

#[derive(Serialize)]
pub struct Report {
    pub head: Head,
    pub events: Vec<Event<Input>>,
    pub interrupted: usize,
    pub visible: Inventory,
    pub batches: Vec<usize>,
    pub absent: usize,
    pub lost: usize,
    pub reused: usize,
    pub missing: usize,
    pub duplicates: usize,
    pub conflicts: usize,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub repairs: Option<Repairs>,
    /// Optional export at the same issue after losing the repairing
    /// worker. Keep its inventory separate from the stable summary.
    #[serde(skip)]
    pub repair_cut: Option<Inventory>,
}

/// What the second replacement saw after the first one filled up to one hole.
#[derive(Default, Serialize)]
pub struct Repairs {
    pub restored: usize,
    pub remaining: usize,
    pub complete: usize,
}

struct Fault {
    visible: u64,
    issue: Cut,
    acknowledge: Cut,
}

struct Schedule {
    first: usize,
    faults: Vec<Fault>,
}

// SplitMix64. Keep the schedule independent of application hashing,
// library versions and any changes to the number of runs requested.
fn draw(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9e3779b97f4a7c15);
    let mut n = *state;
    n = (n ^ (n >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    n = (n ^ (n >> 27)).wrapping_mul(0x94d049bb133111eb);
    n ^ (n >> 31)
}

fn check(condition: bool, reason: &'static str) -> io::Result<()> {
    if !condition {
        return Err(io::Error::new(io::ErrorKind::InvalidData, reason));
    }
    Ok(())
}

fn action<'a>(owner: &'a Owner<Plan>, inventory: &Inventory) -> io::Result<Action<'a>> {
    owner.next_action(0, inventory).map_err(|e| io::Error::other(format!("reconciliation failed: {e:?}")))
}

// A stale delivery is an input at a new offset. Try it on an isolated
// branch so the comparison history still has the original group boundaries.
fn duplicate(owner: &Owner<Plan>, event: &Event<Input>) -> io::Result<()> {
    let mut branch = owner.branch();
    let mut refused = false;
    let expected = match event.input {
        Input::Issue(_) => Error::UnexpectedBatch,
        Input::Acknowledge(_) => Error::UnexpectedAcknowledgement,
    };
    branch.replay(owner.next_offset(), std::slice::from_ref(event), |_, result, effects| {
        refused = result == Err(expected) && effects.is_empty();
    }).map_err(io::Error::other)?;
    check(refused && branch.state(0) == owner.state(0), "duplicate advanced the delivery")
}

fn publish(outputs: &mut Inventory, Item(key, value): &Item) -> io::Result<()> {
    check(outputs.insert(key.clone(), value.clone()).is_none(), "repeated output")
}

struct Boundary {
    base: Option<Checkpoint<Plan>>,
    start: usize,
    issued: Head,
    end: usize,
}

struct Control {
    log: Journal<Plan, Memory>,
    events: Vec<Event<Input>>,
    batches: Vec<Boundary>,
}

fn propose(owner: &Owner<Plan>, outputs: &Inventory) -> io::Result<Event<Input>> {
    match action(owner, outputs)? {
        Action::Propose(input) => Ok(Event { run: 0, input }),
        _ => Err(io::Error::other("expected a proposal")),
    }
}

type Writer = crate::journal::Recovered<Plan, Journal<Plan, Memory>>;

fn advance(log: Writer, outputs: &Inventory, events: &mut Vec<Event<Input>>) -> io::Result<Writer> {
    let event = propose(log.owner(), outputs)?;
    let (next, decisions) = log.commit(events.len() as u64, std::slice::from_ref(&event))?;
    check(decisions == [Ok(())], "refused control event")?;
    events.push(event);
    Ok(next)
}

impl Control {
    fn new(id: Identity<'_>, plan: &Plan, starts: &[bool], pin: Option<&str>) -> io::Result<Self> {
        let mut log = Journal::create(Memory::default(), id, plan.clone())?.track_pending()?;
        let mut outputs = Inventory::new();
        let mut events = Vec::new();
        let mut batches = Vec::new();
        for (expected, &selected) in plan.items.chunks(plan.width).zip(starts) {
            let base = selected.then(|| Checkpoint::capture(&log)).transpose()?;
            let start = log.committed_bytes() as usize;
            log = advance(log, &outputs, &mut events)?;
            let issued = log.head().clone();
            check(log.requests(0).map(|(_, item)| item).eq(expected), "wrong issued batch")?;
            for (_, item) in log.requests(0) {
                publish(&mut outputs, item)?;
            }
            log = advance(log, &outputs, &mut events)?;
            check(log.slots().len() == 0, "unsettled control")?;
            batches.push(Boundary { base, start, issued, end: log.committed_bytes() as usize });
        }
        check(action(log.owner(), &outputs)? == Action::Complete, "unfinished delivery")?;
        let log = log.into_writer();
        if let Some(pin) = pin {
            check(crate::journal::sha256_hex(log.bytes()) == pin, "engine journal differs from delivery control")?;
        }
        let (cold, _) = recover(log.bytes(), id, plan.clone(), Some(log.head()))?;
        check(cold.state(0) == log.owner().state(0), "control differs after restart")?;
        Ok(Self { log, events, batches })
    }
}

#[derive(Default)]
struct Observed {
    visible: Option<Inventory>,
    repaired: Option<Inventory>,
    reused: usize,
    repairs: Repairs,
}

fn step<'a>(
    trial: Trial<'a, Plan>, outputs: &Inventory, cut: Cut, expected: &Event<Input>,
) -> io::Result<Trial<'a, Plan>> {
    let event = propose(trial.owner(), outputs)?;
    check(event == *expected, "changed proposed input")?;
    let (next, decisions) = trial.submit(std::slice::from_ref(&event), Some(cut))?;
    check(decisions == [Ok(())], "refused proposed delivery")?;
    duplicate(next.owner(), &event)?;
    Ok(next)
}

fn repair(
    trial: &Trial<'_, Plan>, outputs: &Inventory, expected: &[Item], issued: &Head, visible: u64,
) -> io::Result<Vec<usize>> {
    let missing = trial.missing(0, outputs)
        .map_err(|e| io::Error::other(format!("inventory differs: {e:?}")))?;
    let issued_requests = expected.iter().enumerate().map(|(ordinal, item)| {
        let key = crate::journal::EffectId { batch: &issued.sha256, offset: issued.next - 1, ordinal };
        (key, item)
    });
    check(trial.requests(0).eq(issued_requests.clone()), "changed request after worker restart")?;
    let holes = issued_requests.filter(|(key, _)| visible >> key.ordinal & 1 == 0);
    check(missing.iter().copied().eq(holes), "wrong pending requests after worker restart")?;
    Ok(missing.into_iter().map(|(key, _)| key.ordinal).collect())
}

struct Worker<'a> {
    plan: &'a Plan,
    control: &'a Control,
    twice: bool,
    outputs: Inventory,
    observed: Observed,
}

impl Worker<'_> {
    fn interrupt<'a>(
        &mut self, base: &'a Checkpoint<Plan>, batch: usize, fault: &Fault, export: bool,
    ) -> io::Result<Trial<'a, Plan>> {
        let outputs = &mut self.outputs;
        let cut = &self.control.batches[batch];
        let prior = batch * self.plan.width;
        let end = (prior + self.plan.width).min(self.plan.items.len());
        let expected = &self.plan.items[prior..end];
        let trial = step(base.start()?, outputs, fault.issue, &self.control.events[2 * batch])?;
        check(trial.head() == &cut.issued && trial.requests(0).map(|(_, item)| item).eq(expected),
              "changed issued batch")?;
        for (key, item) in trial.requests(0) {
            if fault.visible >> key.ordinal & 1 == 1 {
                publish(outputs, item)?;
            }
        }
        self.observed.reused += outputs.len() - prior;
        if export {
            self.observed.visible = Some(outputs.clone());
        }
        let mut trial = trial.restart()?;
        // A conflicting file must block the whole repair, even when
        // earlier holes have legitimate requests.
        let key = &expected[expected.len() - 1].0;
        let saved = outputs.insert(key.clone(), String::new());
        check(trial.missing(0, outputs) == Err(Error::MissingOrConflictingOutput),
              "conflicting visible output accepted")?;
        if let Some(saved) = saved {
            outputs.insert(key.clone(), saved);
        } else {
            outputs.remove(key);
        }
        let mut holes = repair(&trial, outputs, expected, &cut.issued, fault.visible)?;
        if self.twice {
            // Lose the repairing worker immediately after its first link,
            // or just before acknowledgement when all files already exist.
            let mut visible = fault.visible;
            if let Some(&next) = holes.first() {
                publish(outputs, &expected[next])?;
                visible |= 1 << next;
                self.observed.repairs.restored += 1;
            }
            if export {
                self.observed.repaired = Some(outputs.clone());
            }
            trial = trial.restart()?;
            holes = repair(&trial, outputs, expected, &cut.issued, visible)?;
            self.observed.repairs.remaining += holes.len();
            self.observed.repairs.complete += usize::from(holes.is_empty());
        }
        for next in holes {
            publish(outputs, &expected[next])?;
        }
        let trial = step(trial, outputs, fault.acknowledge, &self.control.events[2 * batch + 1])?;
        // A successful acknowledgement, the exact pending set, full sink
        // and identical frames rejoin the control at this boundary. Reuse
        // its remaining suffix only after all these checks have succeeded.
        check(trial.suffix() == &self.control.log.bytes()[cut.start..cut.end]
              && trial.slots().len() == 0
              && trial.owner().delivery_position(2 * batch + 2) == Ok((end, end))
              && trial.missing(0, outputs).is_ok(), "journal, state or inventory differs at acknowledgement")?;
        Ok(trial)
    }
}

fn execute(
    plan: &Plan, control: &Control, schedule: &Schedule, twice: bool, export: Option<usize>,
) -> io::Result<Observed> {
    let first = schedule.first;
    let outputs = plan.items[..first * plan.width].iter()
        .map(|Item(key, value)| (key.clone(), value.clone())).collect();
    let mut worker = Worker { plan, control, twice, outputs, observed: Observed::default() };
    let start = control.batches[first].base.as_ref().ok_or_else(|| io::Error::other("missing checkpoint"))?;
    let mut rotated = None;
    for (i, fault) in schedule.faults.iter().enumerate() {
        let batch = first + i;
        let base = rotated.as_ref().unwrap_or(start);
        let trial = worker.interrupt(base, batch, fault, export == Some(batch))
            .map_err(|e| io::Error::other(format!("batch {}: {e}", batch + 1)))?;
        if i + 1 < schedule.faults.len() {
            rotated = Some(trial.checkpoint()?);
        }
    }
    Ok(worker.observed)
}

/// Interrupt the first trial just after the selected item became visible.
/// Further trials choose a batch and an arbitrary subset of its outputs.
/// Return the first interruption and the common event tape for export.
pub fn run(plan: &Plan, focus: usize, seed: u64, runs: usize) -> io::Result<Report> {
    compare(plan, focus, seed, runs, false, None)
}

/// Require an uninterrupted local writer to reproduce a whole external
/// journal before comparing any failure schedule. The pin covers the
/// complete file, including the header. No stored effect is dispatched.
pub fn against(
    plan: &Plan, focus: usize, seed: u64, runs: usize, stream: &str, journal_sha256: &str,
) -> io::Result<Report> {
    compare(plan, focus, seed, runs, false, Some((stream, journal_sha256)))
}

/// Interrupt both the worker and its replacement in every batch of each
/// trial. Carry that trial's own state and sink through all later failures.
pub fn repeated(
    plan: &Plan, focus: usize, seed: u64, runs: usize, external: Option<(&str, &str)>,
) -> io::Result<Report> {
    compare(plan, focus, seed, runs, true, external)
}

fn compare(
    plan: &Plan, focus: usize, mut seed: u64, runs: usize, every: bool, external: Option<(&str, &str)>,
) -> io::Result<Report> {
    let n = plan.items.len();
    let batches = n.div_ceil(plan.width);
    check(plan.width <= 64 && focus < n && (1..=4096).contains(&runs)
          && runs.saturating_mul(n) <= 1_000_000
          && runs.saturating_mul(n).saturating_mul(batches) <= 16_000_000, "invalid or oversized simulation")?;
    let selected = focus / plan.width;
    let mut starts = vec![false; batches];
    let schedule: Vec<_> = (0..runs).map(|i| {
        let first = if every { 0 } else if i == 0 { selected } else { (draw(&mut seed) % batches as u64) as usize };
        starts[first] = true;
        let count = if every { batches } else { 1 };
        let faults = (first..first + count).map(|batch| {
            let visible = if i == 0 && batch == selected {
                u64::MAX >> (63 - focus % plan.width)
            } else {
                draw(&mut seed)
            };
            let mut cut = || if draw(&mut seed) & 1 == 0 { Cut::LostReply } else { Cut::Before };
            Fault { visible, issue: cut(), acknowledge: cut() }
        }).collect();
        Schedule { first, faults }
    }).collect();
    let id = Identity { stream: external.map_or(ID.stream, |p| p.0), ..ID };
    let control = Control::new(id, plan, &starts, external.map(|p| p.1))?;
    let lanes = std::thread::available_parallelism().map_or(1, |n| n.get().min(4));
    let observations = sweep(&schedule, lanes, |i, trial| {
        execute(plan, &control, trial, every, (i == 0).then_some(selected))
            .map_err(|e| io::Error::other(format!("trial {}: {e}", i + 1)))
    })?;
    let mut report = Report {
        head: control.log.head().clone(), events: control.events,
        interrupted: selected * 2 + 1, visible: Inventory::new(),
        batches: vec![0; batches], absent: 0, lost: 0, reused: 0, missing: 0, duplicates: 0, conflicts: 0,
        repairs: every.then(Repairs::default), repair_cut: None,
    };
    for (trial, outcome) in schedule.iter().zip(observations) {
        report.reused += outcome.reused;
        report.duplicates += 2 * trial.faults.len();
        report.conflicts += trial.faults.len();
        for (i, fault) in trial.faults.iter().enumerate() {
            let batch = trial.first + i;
            report.batches[batch] += 1;
            report.missing += plan.width.min(n - batch * plan.width);
            for failure in [fault.issue, fault.acknowledge] {
                if failure == Cut::Before { report.absent += 1; } else { report.lost += 1; }
            }
        }
        report.missing -= outcome.reused;
        if let Some(counts) = &mut report.repairs {
            counts.restored += outcome.repairs.restored;
            counts.remaining += outcome.repairs.remaining;
            counts.complete += outcome.repairs.complete;
        }
        if let Some(outputs) = outcome.visible {
            report.visible = outputs;
            report.repair_cut = outcome.repaired;
        }
    }
    Ok(report)
}
