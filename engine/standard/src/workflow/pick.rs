//! One ordered choice per group. All candidates must have started before
//! the group. Lock the input prefix through append when making a live pick.
use super::{extension, Step, Workflow};
use crate::{Fact, Id, Outcome, Record};
use itl_engine::{selection::{Candidate, Decision, Order, Selection}, sha256};
use serde::Serialize;
use std::collections::{BTreeMap, BTreeSet, HashMap};

pub(super) const ENTRY: u32 = 0x49544c04;
pub(super) const FIRST: u32 = 0x49544c05;
pub(super) const LISTED: u32 = 0x49544c06;

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Visible {
    pub invocation: Id,
    pub finished: Option<u64>,
    pub outcome: Option<Outcome>,
    pub gap: bool,
}

impl Visible {
    pub fn candidate(&self) -> Candidate {
        match (self.finished, self.outcome) {
            (None, None) => Candidate::Pending,
            (Some(group), Some(Outcome::Exit(0))) => Candidate::Eligible(group),
            (Some(_), Some(_)) => Candidate::Rejected,
            _ => Candidate::Missing,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Pick {
    pub id: Id,
    pub before: String,
    pub candidates: Vec<Visible>,
    pub order: Order,
    pub decision: Decision,
}

impl Pick {
    /// Recognize a decision record, as distinct from a candidate entry.
    /// Only replay of the complete group can establish its outcome.
    pub fn is_decision(record: &Record) -> bool {
        matches!(record.fact, Fact::Extension { topic: FIRST | LISTED, .. })
    }

    fn new<'a>(
        id: Id, before: &str, order: Order, candidates: impl Iterator<Item = Id>,
        lookup: impl Fn(Id) -> Option<&'a Step>,
    ) -> Result<Self, &'static str> {
        let mut seen = BTreeSet::new();
        let candidates: Vec<_> = candidates.map(|invocation| {
            let step = lookup(invocation).filter(|s| s.pick.is_none()).ok_or("expected a prior invocation")?;
            if !seen.insert(invocation) { return Err("repeated candidate"); }
            Ok(Visible { invocation, finished: step.finished, outcome: step.outcome, gap: step.gap })
        }).collect::<Result<_, _>>()?;
        if candidates.is_empty() { return Err("expected candidates"); }
        let decision = Selection { order, candidates: candidates.iter().map(Visible::candidate).collect() }.decide();
        Ok(Self { id, before: before.to_string(), candidates, order, decision })
    }

    pub fn winner(&self) -> Option<Id> {
        if let Decision::Winner(i) = self.decision {
            self.candidates.get(i).map(|c| c.invocation)
        } else { None }
    }

    /// Supply a fresh record ID per candidate. The final record names the
    /// decision itself. The v1 index requires ordinary facts as causes.
    pub fn records(&self, ids: &[Id]) -> Result<Vec<Record>, &'static str> {
        if ids.is_empty() || ids.len() != self.candidates.len() { return Err("expected one record ID per candidate"); }
        let mut seen = BTreeSet::from([self.id]);
        if !ids.iter().all(|id| seen.insert(*id)) || self.candidates.iter().any(|c| seen.contains(&c.invocation)) {
            return Err("pick and entries need distinct new record IDs");
        }
        let mut rows = Vec::with_capacity(ids.len() + 1);
        let mut data = b"itl-pick/v1\0".to_vec();
        data.extend(serde_json::to_vec(self).map_err(|_| "cannot encode pick")?);
        let pin = sha256(&data);
        for (&id, c) in ids.iter().zip(&self.candidates) {
            rows.push(extension(id, ENTRY, c.invocation, pin));
        }
        let topic = match self.order { Order::Earliest => FIRST, Order::Listed => LISTED };
        rows.push(extension(self.id, topic, self.candidates[0].invocation, pin));
        Ok(rows)
    }
}

impl Workflow {
    /// Select by first committed success or explicit declaration priority.
    pub fn pick(&self, id: Id, order: Order, candidates: &[Id]) -> Result<Pick, &'static str> {
        let index: BTreeMap<_, _> = self.steps.iter().map(|s| (s.invocation, s)).collect();
        Pick::new(id, &self.revision, order, candidates.iter().copied(), |k| index.get(&k).copied())
    }
}

pub(super) fn replay(
    rows: &[&Record], before: &str, steps: &[Step], ids: &HashMap<Id, usize>,
) -> Result<Step, &'static str> {
    let (seal, entries) = rows.split_last().ok_or("missing pick")?;
    let mut candidates = Vec::with_capacity(entries.len());
    for entry in entries {
        let Fact::Extension { topic: ENTRY, cause, .. } = entry.fact else {
            return Err("expected just the ordered candidates before the pick");
        };
        candidates.push(cause);
    }
    let record_ids = entries.iter().map(|r| r.id).collect::<Vec<_>>();
    let lookup = |k| ids.get(&k).map(|&i| &steps[i]);
    let order = match seal.fact {
        Fact::Extension { topic: FIRST, .. } => Order::Earliest,
        Fact::Extension { topic: LISTED, .. } => Order::Listed,
        _ => return Err("missing pick seal"),
    };
    let pick = Pick::new(seal.id, before, order, candidates.iter().copied(), lookup)?;
    if !pick.records(&record_ids)?.iter().eq(rows.iter().copied()) {
        return Err("pick differs from the visible candidates, order or decision");
    }
    let output = pick.winner().and_then(lookup).and_then(|s| s.output);
    let gap = matches!(pick.decision, Decision::Tie(_) | Decision::Unknown)
        || pick.candidates.iter().any(|c| c.gap);
    Ok(Step { invocation: pick.id, session: None, instructions: None, request: None, context: candidates, conversation: None, inputs: vec![],
              pick: Some(pick), output, outcome: None, gap, finished: None })
}
