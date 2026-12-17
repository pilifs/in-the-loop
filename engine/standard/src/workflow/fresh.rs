//! Compare the declared inputs of actual attempts with an explicit split.
//! A successful comparison says nothing about undeclared context or the
//! program and arguments used. In particular, equal output is a separate fact.
use super::{Id, Outcome, Step, Trial};
use serde::Serialize;
use std::collections::BTreeMap;

#[derive(Debug, Serialize)]
pub struct FreshStart {
    pub turn: Id,
    pub attempt: Id,
    pub previous: Id,
    pub continued_from: Option<Id>,
    pub missing_uses: Vec<Id>,
    pub added_uses: Vec<Id>,
    pub missing_inputs: Vec<Id>,
    pub added_inputs: Vec<Id>,
    pub instructions: &'static str,
    pub output: &'static str,
    pub original_outcome: Option<Outcome>,
    pub outcome: Option<Outcome>,
    pub declarations: &'static str,
}

fn compare(a: Option<[u8; 32]>, b: Option<[u8; 32]>) -> &'static str {
    match (a, b) {
        (Some(x), Some(y)) if x == y => "same",
        (Some(_), Some(_)) => "different",
        (Some(_), None) => "missing",
        (None, Some(_)) => "added",
        (None, None) => "unobserved",
    }
}

// Preserve duplicate uses. Flag order has no meaning across dependencies.
fn difference(before: impl Iterator<Item = Id>, after: impl Iterator<Item = Id>) -> (Vec<Id>, Vec<Id>) {
    let mut count = BTreeMap::<Id, i64>::new();
    for id in before { *count.entry(id).or_default() += 1; }
    for id in after { *count.entry(id).or_default() -= 1; }
    let mut missing = vec![];
    let mut added = vec![];
    for (key, n) in count {
        let ids = if n > 0 { &mut missing } else { &mut added };
        ids.extend(std::iter::repeat_n(key, n.unsigned_abs() as usize));
    }
    (missing, added)
}

fn uses(step: &Step) -> impl Iterator<Item = Id> + '_ {
    step.context.iter().copied().filter(|&id| !step.conversation.is_some_and(|c| c.previous == id && !c.also_used))
}

impl Trial {
    /// Remove exactly one separable conversation input per turn. If two
    /// turns are retried together, the later one must use the new attempt
    /// for every retained dependency on the earlier one.
    pub fn fresh_starts(&self, pairs: &[(Id, Id)]) -> Result<Vec<FreshStart>, &'static str> {
        let replacements: BTreeMap<_, _> = pairs.iter().copied().collect();
        let mut attempts: Vec<_> = pairs.iter().map(|&(_, id)| id).collect();
        attempts.sort_unstable();
        let mut roots = self.additional.clone();
        roots.push(self.alternative);
        roots.sort_unstable();
        if replacements.len() != pairs.len() || attempts != roots {
            return Err("supply one distinct new invocation per fresh start");
        }
        let remap = |id| replacements.get(&id).copied().unwrap_or(id);
        let later: BTreeMap<_, _> = self.evidence.iter().map(|s| (s.invocation, s)).collect();
        let mut rows = vec![];
        for old in &self.parent.steps {
            let turn = old.invocation;
            let Some(&attempt) = replacements.get(&turn) else { continue };
            let previous = old.conversation.filter(|c| !c.also_used)
                .ok_or("expected a conversation link without a separate use of the previous result")?.previous;
            let new = later.get(&attempt).filter(|s| s.pick.is_none()).ok_or("expected a new invocation, not a pick")?;
            let continued_from = new.conversation.map(|c| c.previous);
            let (missing_uses, added_uses) = difference(uses(old).map(remap), uses(new));
            let (missing_inputs, added_inputs) = difference(old.inputs.iter().copied().map(remap), new.inputs.iter().copied());
            let instructions = compare(old.instructions, new.instructions);
            let declarations = if old.gap || new.gap || !old.can_continue() || !new.can_continue() {
                "unknown"
            } else if continued_from.is_some() || !missing_uses.is_empty() || !added_uses.is_empty()
                || !missing_inputs.is_empty() || !added_inputs.is_empty()
                || !matches!(instructions, "same" | "unobserved") {
                "different"
            } else {
                "match"
            };
            rows.push(FreshStart {
                turn, attempt, previous, continued_from, missing_uses, added_uses, missing_inputs, added_inputs,
                instructions, output: compare(old.output, new.output), original_outcome: old.outcome,
                outcome: new.outcome, declarations,
            });
        }
        if rows.len() != pairs.len() { return Err("expected an original turn at the parent head"); }
        Ok(rows)
    }
}
