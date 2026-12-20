//! Render the scoped budget question, never the workflow or unrelated
//! outcome IDs. Display labels are outside every replay and choice.
use super::{BTreeMap, BTreeSet, Id, Progress, Proposal, Request, Result};
use super::super::Interim;
use std::{fs::File, io::Write, os::unix::fs::OpenOptionsExt, path::Path};

impl Proposal {
    pub(crate) fn save(
        &self, spec: &Request, starts: &[Progress], review: &Interim, head: &str, pin: &str,
        file: &Path, annotations: Option<&Path>, lesson: Option<usize>,
    ) -> Result<()> {
        let prices: BTreeMap<_, _> = spec.costs.iter().copied().collect();
        let actions = starts.iter().map(|s| serde_json::json!({
            "turn":s.launch.turn, "attempt":s.launch.attempt, "price":prices[&s.launch.turn],
            "ready":s.state == "unrecorded" && s.waiting_for.is_empty(),
        })).collect::<Vec<_>>();
        let mut labels = BTreeMap::<Id, String>::new();
        if let Some(path) = annotations {
            let data = crate::capture::read_file(path)?;
            labels = serde_json::from_slice(&data).map_err(|_| "expected a JSON object mapping IDs to names")?;
            let visible: BTreeSet<_> = spec.preserve.iter().chain(&spec.changed).copied()
                .chain(starts.iter().map(|s| s.launch.turn)).collect();
            if labels.iter().any(|(k, v)| !visible.contains(k) || v.trim().is_empty()
                || v.chars().count() > 120 || v.chars().any(char::is_control))
            {
                return Err("use up to 120 printable characters per edit, protected outcome or planned turn ID".into());
            }
        }
        let restored: Vec<_> = review.restored.iter().filter(|k| self.needs.contains_key(k)).collect();
        let mut facts = serde_json::json!({
            "request":pin, "parent":spec.parent, "revision":head, "edits":spec.changed,
            "budget":self.budget.to_string(), "cost":self.cost.to_string(), "minimum":self.minimum_for_gain,
            "best":self.potential, "curve":self.curve, "needs":self.needs, "actions":actions, "labels":labels,
            "total":review.total, "incomplete":review.incomplete.len(), "reopened":review.reopened.len(),
            "restored":restored.len(), "recovered":restored,
        });
        if let Some(step) = lesson { facts["lesson"] = step.into(); }
        // A JSON string can contain a closing HTML script tag. No
        // user-provided text is ever interpreted as markup or JavaScript.
        let escaped = facts.to_string().replace('<', "\\u003c");
        let html = include_str!("review.html").replacen("__FACTS__", &escaped, 1);
        let mut target = File::options().write(true).create_new(true).mode(0o600).open(file)?;
        target.write_all(html.as_bytes())?;
        target.sync_all()?;
        Ok(())
    }
}

// Field and ID order form the canonical exchange with the browser and
// Python. Encode the budget as decimal text to preserve every u64.
#[derive(serde::Serialize)]
pub(crate) struct Choice<'a> {
    budget: String,
    cost: String,
    extra: Vec<Id>,
    goals: BTreeSet<Id>,
    matches: BTreeSet<Id>,
    potential: Vec<Id>,
    ready: BTreeSet<Id>,
    request: &'a str,
    revision: &'a str,
    schema: &'static str,
    selected: BTreeSet<Id>,
}

impl Proposal {
    pub(crate) fn check_choice<'a>(
        &self, spec: &Request, starts: &[Progress], head: &'a str, pin: &'a str, path: &Path,
    ) -> Result<Choice<'a>> {
        // Only goals are an input. Recompute everything else and
        // require exact bytes, including the independently supplied pins.
        #[derive(serde::Deserialize)]
        struct Goals { goals: BTreeSet<Id> }
        // A protected ID may appear in both goals and potential, a turn
        // in each of selected, ready and matches. The request bound is 1 MiB.
        let bytes = crate::capture::read_bounded(path, 3 * crate::capture::LIMIT)?;
        let Goals { goals } = serde_json::from_slice(&bytes).map_err(|_| "invalid experiment choice")?;
        if goals.is_empty() { return Err("expected at least one chosen outcome".into()); }
        let mut selected = BTreeSet::new();
        let mut matches = BTreeSet::new();
        for id in &goals {
            let need = self.needs.get(id).filter(|n| !n.starts.is_empty() && n.blocked.is_empty())
                .ok_or("choose protected outcomes that still need work and have no blockers")?;
            selected.extend(&need.starts);
            matches.extend(&need.matches);
        }
        let cost: u64 = spec.costs.iter().filter(|(id, _)| selected.contains(id)).map(|&(_, n)| u64::from(n)).sum();
        if cost > self.budget { return Err("chosen work exceeds the remaining budget".into()); }
        let ready = starts.iter().filter(|s| selected.contains(&s.launch.turn) && s.waiting_for.is_empty())
            .map(|s| s.launch.turn).collect();
        let mut potential = Vec::new();
        let mut extra = Vec::new();
        for (&id, row) in &self.needs {
            if row.starts.is_empty() || !row.blocked.is_empty() { continue; }
            if row.matches.iter().all(|k| matches.contains(k)) {
                potential.push(id);
            } else if row.starts.iter().all(|k| selected.contains(k)) {
                extra.push(id);
            }
        }
        let result = Choice {
            budget: self.budget.to_string(), cost: cost.to_string(), extra, goals, matches, potential, ready,
            request: pin, revision: head, schema: "itl-experiment-choice/v1", selected,
        };
        if serde_json::to_vec(&result)? != bytes { return Err("returned choice differs from replay".into()); }
        Ok(result)
    }
}

impl Choice<'_> {
    pub(crate) fn print(&self, out: &mut dyn Write, starts: &[Progress], best: usize) -> std::io::Result<()> {
        writeln!(out, "Checked choice · {} of {} units · could restore {} if the required files match",
                 self.cost, self.budget, self.potential.len())?;
        writeln!(out, "Best fit under this budget · could restore up to {best}")?;
        for s in starts.iter().filter(|s| self.selected.contains(&s.launch.turn)) {
            let k = s.launch.turn;
            let when = if self.ready.contains(&k) { "consider next" } else { "after prerequisites" };
            let why = if self.matches.contains(&k) { "file must match" } else { "prerequisite only" };
            writeln!(out, "  {when}  {}  for {k}  ·  {why}", s.launch.attempt)?;
        }
        for k in &self.potential {
            let tag = if self.goals.contains(k) { "requested" } else { "also covered" };
            writeln!(out, "  {tag}  {k}")?;
        }
        for k in &self.extra { writeln!(out, "  needs another match  {k}")?; }
        writeln!(out, "The choice grants no authority and does not authenticate the sender.")?;
        Ok(())
    }
}
