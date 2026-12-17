//! Seeded interruptions of committed deliveries to an idempotent sink.
//! Every trial checks the same ordered groups as the uninterrupted control.
use super::{Action, Error, Input, Inventory, Item, Plan};
use crate::journal::{simulation::{sweep, Cut, Simulation}, Committed, Head, Identity};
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
}

struct Trial {
    batch: usize,
    visible: u64,
    issue: Cut,
    acknowledge: Cut,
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

struct Run<'a> {
    log: Simulation<'a, Plan>,
    groups: Vec<Committed<Plan>>,
    events: Vec<Event<Input>>,
    interrupted: Inventory,
}

fn execute<'a>(
    id: Identity<'a>, plan: &Plan, trial: Option<&Trial>, control: Option<&Run<'_>>,
) -> io::Result<Run<'a>> {
    let mut log = Simulation::new(id, plan.clone())?;
    let mut outputs = Inventory::new();
    let mut interrupted = Inventory::new();
    let mut groups = Vec::new();
    let mut events = Vec::new();
    for (batch, expected) in plan.items.chunks(plan.width).enumerate() {
        let selected = trial.filter(|t| t.batch == batch);
        for issue in [true, false] {
            let position = batch * 2 + usize::from(!issue);
            // Ordinary batches replay the checked control. At the point
            // of interruption derive both events from the observed sink.
            let proposal;
            let event = if let (Some(reference), None) = (control, selected) {
                &reference.events[position]
            } else {
                let Action::Propose(input) = action(log.owner(), &outputs)? else {
                    return Err(io::Error::other("expected a proposal"));
                };
                proposal = Event { run: 0, input };
                &proposal
            };
            let failure = selected.map(|t| if issue { t.issue } else { t.acknowledge });
            let (next, group) = log.submit(std::slice::from_ref(event), failure)?;
            log = next;
            check(group.receipts()[0].decision.is_ok(), "refused proposed delivery")?;
            if let Some(reference) = control {
                let original = &reference.groups[position];
                check(group.head() == original.head() && group.requests().eq(original.requests()),
                      "changed decision or effect identity")?;
            }
            if selected.is_some() {
                duplicate(log.owner(), event)?;
            }
            if issue {
                check(group.requests().map(|(_, item)| item).eq(expected), "wrong issued batch")?;
                for (i, (_, item)) in group.requests().enumerate() {
                    if selected.is_none_or(|t| t.visible >> i & 1 == 1) {
                        publish(&mut outputs, item)?;
                    }
                }
                if let Some(t) = selected {
                    interrupted = outputs.clone();
                    let recovered = log.restart_pending()?;
                    // A different digest must stop all recovery, even
                    // when the rest of the group has not yet been written.
                    let mut bad = outputs.clone();
                    bad.insert(expected[0].0.clone(), String::new());
                    check(recovered.missing(0, &bad) == Err(Error::MissingOrConflictingOutput),
                          "conflicting visible output accepted")?;
                    let missing = recovered.missing(0, &outputs)
                        .map_err(|e| io::Error::other(format!("inventory differs: {e:?}")))?;
                    let original = &control.unwrap().groups[position];
                    let pending = original.requests().filter(|(key, _)| t.visible >> key.ordinal & 1 == 0);
                    check(missing.iter().copied().eq(pending), "changed request after worker restart")?;
                    for (_, item) in missing {
                        publish(&mut outputs, item)?;
                    }
                    log = recovered.into_writer();
                }
            } else {
                check(group.requests().next().is_none(), "acknowledgement issued work")?;
            }
            if control.is_none() {
                groups.push(group);
                events.push(event.clone());
            }
        }
    }
    check(action(log.owner(), &outputs)? == Action::Complete, "unfinished delivery")?;
    if let Some(reference) = control {
        check(log.bytes() == reference.log.bytes() && log.owner().state(0) == reference.log.owner().state(0),
              "final journal or state changed")?;
    }
    Ok(Run { log, groups, events, interrupted })
}

/// Interrupt the first trial just after the selected item became visible.
/// Further trials choose a batch and an arbitrary subset of its outputs.
/// Return the first interruption and the common event tape for export.
pub fn run(plan: &Plan, focus: usize, seed: u64, runs: usize) -> io::Result<Report> {
    compare(plan, focus, seed, runs, ID, None)
}

/// Require an uninterrupted local writer to reproduce a whole external
/// journal before comparing any failure schedule. The pin covers the
/// complete file, including the header. No stored effect is dispatched.
pub fn against(
    plan: &Plan, focus: usize, seed: u64, runs: usize, stream: &str, journal_sha256: &str,
) -> io::Result<Report> {
    compare(plan, focus, seed, runs, Identity { stream, ..ID }, Some(journal_sha256))
}

fn compare(
    plan: &Plan, focus: usize, mut seed: u64, runs: usize, id: Identity<'_>, expected: Option<&str>,
) -> io::Result<Report> {
    let n = plan.items.len();
    let batches = n.div_ceil(plan.width);
    check(plan.width <= 64 && focus < n && (1..=4096).contains(&runs)
          && runs.saturating_mul(n) <= 1_000_000
          && runs.saturating_mul(n).saturating_mul(batches) <= 16_000_000, "invalid or oversized simulation")?;
    let mut control = execute(id, plan, None, None)?;
    if let Some(pin) = expected {
        check(crate::journal::sha256_hex(control.log.bytes()) == pin, "engine journal differs from delivery control")?;
    }
    control.log = control.log.restart()?;
    let mut report = Report {
        head: control.log.head().clone(), events: Vec::new(),
        interrupted: (focus / plan.width) * 2 + 1, visible: Inventory::new(),
        batches: vec![0; batches], absent: 0, lost: 0, reused: 0, missing: 0, duplicates: 0, conflicts: 0,
    };
    let schedule: Vec<_> = (0..runs).map(|i| {
        let (batch, visible) = if i == 0 {
            (focus / plan.width, u64::MAX >> (63 - focus % plan.width))
        } else {
            ((draw(&mut seed) % batches as u64) as usize, draw(&mut seed))
        };
        let mut cut = || if draw(&mut seed) & 1 == 0 { Cut::LostReply } else { Cut::Before };
        Trial { batch, visible, issue: cut(), acknowledge: cut() }
    }).collect();
    let lanes = std::thread::available_parallelism().map_or(1, |n| n.get().min(4));
    let observations = sweep(&schedule, lanes, |i, trial| {
        let result = execute(id, plan, Some(trial), Some(&control))
            .map_err(|e| io::Error::other(format!("trial {} batch {}: {e}", i + 1, trial.batch + 1)))?;
        let reused = result.interrupted.len() - trial.batch * plan.width;
        Ok((reused, (i == 0).then_some(result.interrupted)))
    })?;
    for (trial, (reused, visible)) in schedule.iter().zip(observations) {
        report.batches[trial.batch] += 1;
        let prior = trial.batch * plan.width;
        report.reused += reused;
        report.missing += plan.width.min(n - prior) - reused;
        report.duplicates += 2;
        report.conflicts += 1;
        for failure in [trial.issue, trial.acknowledge] {
            if failure == Cut::Before { report.absent += 1; } else { report.lost += 1; }
        }
        if let Some(outputs) = visible {
            report.visible = outputs;
        }
    }
    report.events = control.events;
    Ok(report)
}
