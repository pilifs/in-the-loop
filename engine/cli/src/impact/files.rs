//! Conditional file matches over one local edit, with the same parent
//! denominator and evidence as the main impact answer.
use super::{AllocationRequest, Edit, Forks, Id, Impact, Result, View};
use serde::Serialize;
use std::{collections::BTreeMap, io::{self, Write}};

#[derive(Serialize)]
pub(super) struct Plan {
    budget: u64,
    total: usize,
    supported: usize,
    incomplete: usize,
    offered: usize,
    outputs: Vec<Id>,
    potential: Vec<Id>,
    curve: Vec<(u64, u32)>,
}

pub(super) fn plan(
    view: &View<'_>, selected: &[Id], edit: &Edit, impact: &Impact, index: &mut Forks, budget: u64,
) -> Result<Plan> {
    // The focused reader has already checked protected IDs for membership
    // and uniqueness. Without a filter use every original outcome.
    let parent = &view.workflow.steps[..view.total];
    let goals: Vec<_> = if selected.is_empty() {
        parent.iter().map(|s| s.invocation).collect()
    } else { selected.to_vec() };
    let mut affected = vec![false; view.graph.needs.len()];
    let mut missing = vec![false; affected.len()];
    for &i in &impact.affected { affected[i as usize] = true; }
    for &i in &impact.incomplete { missing[i as usize] = true; }
    // Preserve the external ID ordering of a Python costs table.
    let prices: BTreeMap<_, _> = view.offers(impact).map(|(i, id)| (id, i)).collect();
    let forecast = Edit {
        changed: edit.changed.clone(), withheld: edit.withheld.clone(),
        replacements: impact.transferred.iter().chain(&impact.different).copied().collect(),
    };
    let query = AllocationRequest {
        forecasts: vec![forecast], costs: prices.values().map(|&id| (id, 1)).collect(), budget,
        claims: goals.iter().map(|id| vec![view.receipts[id]]).collect(),
    };
    let allocation = index.allocate(&query)
        .map_err(|e| format!("cannot certify file budget ({e:?}), try fewer protected outcomes or a smaller budget"))?;

    // Replay the conditional coverage in parent order. An accepted match
    // and a proposed match both stop propagation here. Only the former
    // counts as support today, and neither can fill a gap.
    let mut uncovered = vec![false; affected.len()];
    let mut stop = vec![false; affected.len()];
    for &id in &allocation.outputs { stop[id as usize] = true; }
    for &id in &edit.changed { uncovered[id as usize] = true; }
    for &id in view.dependencies.order() {
        let i = id as usize;
        if affected[i] && !stop[i] {
            let inherited = view.graph.needs[i].iter().any(|&k| uncovered[k as usize]);
            uncovered[i] |= inherited;
        }
    }
    let mut supported = 0;
    let mut incomplete = 0;
    let mut potential = vec![];
    for &id in &goals {
        let k = view.receipts[&id] as usize;
        if missing[k] { incomplete += 1; }
        else if !affected[k] { supported += 1; }
        else if !uncovered[k] { potential.push(id); }
    }
    let outputs: Vec<_> = prices.iter().filter_map(|(&id, &k)| stop[k as usize].then_some(id)).collect();
    if allocation.curve.last() != Some(&(outputs.len() as u64, potential.len() as u32)) {
        return Err("file matches differ from conditional replay".into());
    }
    Ok(Plan { budget, total: goals.len(), supported, incomplete, offered: prices.len(),
              outputs, potential, curve: allocation.curve })
}

impl Plan {
    pub(super) fn print(&self, out: &mut dyn Write) -> io::Result<()> {
        writeln!(out, "Support now · {} of {} selected outcomes · {} incomplete", self.supported, self.total, self.incomplete)?;
        if self.supported == self.total {
            writeln!(out, "Every selected outcome already has support.")?;
        } else if self.potential.is_empty() {
            writeln!(out, "No further outcome can recover within this file budget of {}.", self.budget)?;
        } else {
            writeln!(out, "Up to {} more could recover · files required {} · budget {} · {} offered",
                     self.potential.len(), self.outputs.len(), self.budget, self.offered)?;
            for id in self.outputs.iter().take(8) { writeln!(out, "  match output of  {id}")?; }
            for id in self.potential.iter().take(8) { writeln!(out, "  could recover    {id}")?; }
            if self.outputs.len() > 8 || self.potential.len() > 8 {
                writeln!(out, "  Showing up to eight IDs per list. Use --json for every ID.")?;
            }
        }
        writeln!(out, "Assumes independent matches at one unit each. No new evidence has been supplied by this plan.")?;
        Ok(())
    }
}
