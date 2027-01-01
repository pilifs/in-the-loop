//! A matching file answers a narrower question than a matching experiment.
use super::{BTreeMap, Edit, Id, Impact, Serialize, Workflow};
use itl_standard::workflow::FreshStart;
use std::{collections::BTreeSet, io::{self, Write}};

#[derive(Serialize)]
pub(super) struct Review {
    #[serde(flatten)]
    pub start: FreshStart,
    pub support: &'static str,
}

impl Review {
    pub fn new(start: FreshStart) -> Self { Self { start, support: "unchecked" } }

    pub fn print(&self, out: &mut dyn Write) -> io::Result<()> {
        let s = &self.start;
        writeln!(out, "Fresh start at {} → {}  ·  declarations {}  ·  {}", s.turn, s.attempt, s.declarations, self.support)?;
        if let Some(pin) = &s.request { writeln!(out, "  recorded request  {pin}")?; }
        let outcome = |value: Option<itl_standard::Outcome>| value.map_or_else(|| "unconfirmed".to_owned(), |v| format!("{v:?}"));
        writeln!(out, "  instructions {}  ·  output {}  ·  {} → {}", s.instructions, s.output,
                 outcome(s.original_outcome), outcome(s.outcome))?;
        for id in &s.handoffs { writeln!(out, "  required file from  {id}")?; }
        if let Some(id) = s.continued_from { writeln!(out, "  still in a conversation from  {id}")?; }
        for (label, ids) in [("missing --uses", &s.missing_uses), ("added --uses", &s.added_uses),
                             ("missing --input", &s.missing_inputs), ("added --input", &s.added_inputs)] {
            for id in ids { writeln!(out, "  {label}  {id}")?; }
        }
        Ok(())
    }
}

/// Only files already in the removed context can be handed over. A
/// producer's mere presence (for example a start at a pick) is insufficient.
pub(super) fn check_handoffs<'a>(
    rows: impl IntoIterator<Item = (Id, &'a [Id])>, graph: &super::Graph, before: &Impact, receipts: &BTreeMap<Id, u32>, files: &BTreeMap<Id, u32>,
) -> super::Result<()> {
    for (previous, handoffs) in rows {
        if handoffs.is_empty() { continue; }
        let required = graph.required(&[receipts[&previous]]).map_err(|e| format!("invalid handoff {e:?}"))?;
        let ancestors: BTreeSet<_> = required.into_iter().collect();
        for producer in handoffs {
            let file = *files.get(producer).ok_or("handoff needs a file from the parent")?;
            if !ancestors.contains(&file) || before.affected.binary_search(&file).is_ok()
                || before.incomplete.binary_search(&file).is_ok() {
                return Err(format!("handoff {producer} must be a complete, unchanged file in the removed context").into());
            }
        }
    }
    Ok(())
}

/// The original order is topological even if the later attempts arrived
/// in a different order. Do not let a good downstream declaration conceal
/// an upstream departure from the plan.
pub(super) fn qualify(
    rows: &mut [Review], w: &Workflow, before: &Impact, edit: &mut Edit,
    calls: &BTreeMap<Id, u32>, receipts: &BTreeMap<Id, u32>, files: &BTreeMap<Id, u32>,
) {
    let mut blocked = BTreeSet::new();
    for row in rows {
        let s = &row.start;
        let old = &w.steps[calls[&s.turn] as usize];
        let incomplete = |k: Id| before.incomplete.binary_search(&receipts[&k]).is_ok();
        row.support = if s.declarations == "unknown" || incomplete(s.turn) || incomplete(s.attempt) {
            "incomplete evidence"
        } else if s.declarations != "match" {
            "changed declarations"
        } else if before.affected.binary_search(&calls[&s.attempt]).is_ok() {
            "depends on a change"
        } else if old.context.iter().filter(|&&k| k != s.previous).chain(&old.inputs).any(|k| blocked.contains(k)) {
            "blocked prerequisite"
        } else {
            if let (Some(&a), Some(&b)) = (files.get(&s.turn), files.get(&s.attempt)) {
                edit.replacements.push((a, b));
            }
            "independent"
        };
        if row.support != "independent" { blocked.insert(s.turn); }
    }
}
