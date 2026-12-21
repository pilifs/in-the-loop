//! A fresh experiment is data, with no programs, options or paths. Solve
//! the same question at preparation, under writer exclusion and on return.
use super::{analyze, fresh, isolation, local_graph, BTreeMap, Deserialize, Edit, Id, LocalGraph, Result, Serialize, Workflow};
use itl_engine::{journal::{sha256_hex, History}, sha256};
use itl_standard::{workflow::{FreshInputs, TrialWindow}, Archive, Outcome};
use std::{collections::BTreeSet, fs::File, io::Write, os::unix::fs::OpenOptionsExt, path::{Path, PathBuf}};

mod budget;
mod demo;
mod guard;
mod recovery;
mod supply;
pub(crate) use guard::Experiment;
pub(crate) use demo::generate_demo;

const SCHEMA: &str = "itl-fresh-request/v1";

pub(super) struct Display {
    pub json: bool,
    pub budget: Option<u64>,
    pub show_starts: bool,
    pub html: Option<PathBuf>,
    pub labels: Option<PathBuf>,
    pub choice: Option<PathBuf>,
}

// Field order is the canonical JSON order shared with the Python client.
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Request {
    pub attempts: Vec<(Id, Id)>,
    pub changed: Vec<Id>,
    costs: Vec<(Id, u32)>,
    pub inputs: Vec<(Id, Id)>,
    pub parent: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    predecessor: Option<recovery::Predecessor>,
    pub preserve: Vec<Id>,
    schema: String,
}

#[derive(Serialize)]
pub(crate) struct Launch {
    pub turn: Id,
    pub attempt: Id,
    #[serde(flatten)]
    pub required: FreshInputs,
    pub instructions: bool,
    pub output: bool,
}

impl Launch {
    fn print(&self, out: &mut dyn Write) -> std::io::Result<()> {
        writeln!(out, "Turn {} · attempt {}", self.turn, self.attempt)?;
        for id in &self.required.uses { writeln!(out, "  --uses {id}")?; }
        for id in &self.required.inputs { writeln!(out, "  --input {id} FILE")?; }
        if self.instructions { writeln!(out, "  --instructions FILE")?; }
        if self.output { writeln!(out, "  --output NEW_FILE")?; }
        Ok(())
    }
}

#[derive(Serialize)]
struct Progress {
    #[serde(flatten)]
    launch: Launch,
    state: &'static str,
    outcome: Option<Outcome>,
    gap: bool,
    waiting_for: BTreeSet<Id>,
    #[serde(skip_serializing_if = "BTreeSet::is_empty")]
    blocked_by: BTreeSet<Id>,
}

#[derive(Serialize)]
struct Interim {
    #[serde(skip)]
    independent: BTreeSet<Id>,
    total: usize,
    reopened: Vec<Id>,
    incomplete: Vec<Id>,
    restored: Vec<Id>,
}

struct Review {
    starts: Vec<Progress>,
    interim: Option<Interim>,
    proposal: Option<budget::Proposal>,
}

impl Request {
    /// Solve the pinned question. Only preparation may allocate IDs.
    fn solve(&mut self, w: &Workflow, allocate: bool) -> Result<Vec<Launch>> {
        if self.parent != w.revision || self.changed.is_empty() || self.preserve.is_empty()
            || !self.changed.windows(2).all(|p| p[0] < p[1]) || !self.preserve.windows(2).all(|p| p[0] < p[1])
            || !self.costs.windows(2).all(|p| p[0].0 < p[1].0) || !self.inputs.windows(2).all(|p| p[0] < p[1])
        {
            return Err("expected a pinned edit, protections and distinct ordered offers and handoffs".into());
        }
        let LocalGraph { graph, calls, receipts, files } = local_graph(w)?;
        let at = |id: &Id| calls.get(id).copied().ok_or("unknown turn in experiment request");
        let mut costs = Vec::with_capacity(self.costs.len());
        for (id, price) in &self.costs {
            let turn = at(id)?;
            let edge = w.steps[turn as usize].conversation.filter(|c| !c.also_used)
                .ok_or("offer only separable conversation links")?;
            costs.push((receipts[&edge.previous], turn, *price));
        }
        let mut changed = self.changed.iter().map(at).collect::<std::result::Result<Vec<_>, _>>()?;
        let protect = self.preserve.iter().map(|id| receipts.get(id).copied().ok_or("unknown protected outcome"))
            .collect::<std::result::Result<Vec<_>, _>>()?;
        let (dependencies, mut index) = graph.compile()?;
        let solution = dependencies.isolate_with_producers(
            &isolation::Request { changed: changed.clone(), protect, costs },
            &super::producers(w, &receipts, &files),
        )
            .map_err(|e| format!("invalid fresh request {e:?}"))?.minimum
            .ok_or("no allowed split can protect these outcomes, see itl impact --protect")?;
        if solution.starts.is_empty() { return Err("no fresh starts needed for these outcomes".into()); }
        let mut turns: Vec<_> = solution.starts.iter().map(|&k| w.steps[k as usize].invocation).collect();
        turns.sort_unstable();
        if allocate {
            for &turn in &turns { self.attempts.push((turn, itl_local::fresh()?)); }
        }
        let new: BTreeSet<_> = self.attempts.iter().map(|&(_, id)| id).collect();
        if self.attempts.iter().map(|&(k, _)| k).ne(turns) || new.len() != self.attempts.len()
            || new.iter().any(|id| calls.contains_key(id))
        {
            return Err("expected one distinct new attempt for every start in the selected minimum".into());
        }
        let replacements: BTreeMap<_, _> = self.attempts.iter().copied().collect();
        changed.extend(&solution.starts);
        let before = analyze(&mut index, &Edit { changed, ..Default::default() })?;
        if self.preserve.iter().chain(replacements.keys()).any(|id| before.incomplete.binary_search(&receipts[id]).is_ok()) {
            return Err("incomplete evidence for a fresh start or protected outcome".into());
        }
        let mut inputs = BTreeMap::<_, Vec<_>>::new();
        for &(turn, file) in &self.inputs {
            if !replacements.contains_key(&turn) { return Err("handoff outside the selected starts".into()); }
            inputs.entry(turn).or_default().push(file);
        }
        let mut launches = Vec::new();
        for k in solution.starts {
            let step = &w.steps[k as usize];
            let turn = step.invocation;
            if !step.can_continue() { return Err("expected an original exit or signal".into()); }
            let added = inputs.remove(&turn).unwrap_or_default();
            let required = step.fresh_inputs(&replacements, &added)?;
            // Session, possible new Git observation, start and request.
            if required.inputs.len() + required.uses.len() + 4 > itl_local::MAX_RECORDS {
                return Err(format!("too many dependencies for one recorded start at {turn}").into());
            }
            fresh::check_handoffs([(required.previous, added.as_slice())], &dependencies, &before, &receipts, &files)?;
            for (ids, nodes) in [(&required.uses, &receipts), (&required.inputs, &files)] {
                for id in ids {
                    if !new.contains(id) && before.affected.binary_search(&nodes[id]).is_ok() {
                        return Err(format!("required input {id} still depends on a change").into());
                    }
                }
            }
            launches.push(Launch { turn, attempt: replacements[&turn], required,
                instructions: step.instructions.is_some(), output: step.output.is_some() });
        }
        Ok(launches)
    }

    /// Resolve the same dependencies for progress and launch. A missing
    /// start says nothing about external work on other streams.
    fn progress(
        &mut self, history: &History<Archive>, parent: &Workflow, current: &Workflow, pin: &str,
    ) -> Result<Vec<Progress>> {
        let launches = self.solve(parent, false)?;
        let reused = self.check_reuse(history, current)?;
        let attempts: BTreeSet<_> = launches.iter().map(|l| l.attempt).collect();
        let booked = guard::Reservations::read(history, parent, current, &attempts)?;
        let instructions: BTreeMap<_, _> = parent.steps.iter().map(|s| (s.invocation, s.instructions)).collect();
        let mut available = BTreeMap::<Id, bool>::new();
        let mut blocked = BTreeMap::<Id, BTreeSet<Id>>::new();
        let mut progress = Vec::new();
        for launch in launches {
            let mut waiting_for = BTreeSet::new();
            let mut blocked_by = BTreeSet::new();
            for (file, required) in [(false, &launch.required.uses), (true, &launch.required.inputs)] {
                for id in required {
                    if !attempts.contains(id) { continue; }
                    if let Some(causes) = blocked.get(id) {
                        blocked_by.extend(causes);
                    } else if let Some(&has_file) = available.get(id) {
                        // A nonzero exit can still satisfy a --uses edge,
                        // but no file can arrive after this completion.
                        if file && !has_file { blocked_by.insert(*id); }
                    } else {
                        waiting_for.insert(*id);
                    }
                }
            }
            let origin = reused.get(&launch.attempt).map(String::as_str).unwrap_or(pin);
            let recorded = booked.get(launch.attempt, origin, &launch.required.uses, &launch.required.inputs, launch.output);
            let (state, ours) = match recorded {
                Ok(None) if !blocked_by.is_empty() => {
                    blocked.insert(launch.attempt, blocked_by.clone());
                    ("blocked", None)
                }
                Ok(None) => ("unrecorded", None),
                Ok(Some(s)) if waiting_for.is_empty() && blocked_by.is_empty()
                    && s.instructions == instructions[&launch.turn]
                    && (!reused.contains_key(&launch.attempt) || !s.gap) => {
                    if s.can_continue() && !s.gap { available.insert(launch.attempt, s.output.is_some()); }
                    if s.outcome == Some(Outcome::LaunchFailed) {
                        blocked.insert(launch.attempt, BTreeSet::from([launch.attempt]));
                    }
                    ("recorded", Some(s))
                }
                _ => ("conflict", None),
            };
            progress.push(Progress { launch, state, waiting_for, blocked_by, outcome: ours.and_then(|s| s.outcome),
                gap: ours.is_some_and(|s| s.gap) });
        }
        Ok(progress)
    }

    // Leave every proposed cut in the intervention, even if the
    // corresponding attempt has not started. Only returned evidence can
    // close a path. This is never a receipt for the entire experiment.
    fn interim(
        &self, window: TrialWindow, starts: &[Progress], budget: Option<u64>,
    ) -> Result<(Option<Interim>, Option<budget::Proposal>)> {
        if starts.iter().any(|s| s.state == "conflict") { return Ok((None, None)); }
        let mut changed = self.changed.clone();
        changed.extend(self.attempts.iter().map(|&(turn, _)| turn));
        let recorded: BTreeMap<_, _> = starts.iter().filter(|s| s.state == "recorded")
            .map(|s| (s.launch.turn, s.launch.attempt)).collect();
        let (mut w, trial, evidence) = if recorded.is_empty() {
            (window.into_parent(), None, vec![])
        } else {
            let handoffs = self.inputs.iter().filter(|(turn, _)| recorded.contains_key(turn)).copied().collect::<Vec<_>>();
            let roots = recorded.values().copied().collect::<Vec<_>>();
            let t = window.select(&roots)?;
            let checks = t.fresh_with_inputs(&recorded.into_iter().collect::<Vec<_>>(), &handoffs)?;
            super::attach(t, checks)
        };
        w.steps.extend(evidence);
        let result = super::compare(&w, &changed, &[], trial, &super::Policy::default(), &[], None)?;
        let proposal = budget.map(|n| self.allocate(&w, starts, &result, n)).transpose()?;
        let independent = result.trial.iter().flat_map(|t| &t.fresh)
            .filter(|r| r.support == "independent").map(|r| r.start.turn).collect();
        Ok((Some(Interim { independent, total: result.total, reopened: result.affected, incomplete: result.incomplete,
            restored: result.trial.map(|t| t.restored).unwrap_or_default() }), proposal))
    }

    fn review(&mut self, history: &History<Archive>, head: &str, pin: &str, budget: Option<u64>) -> Result<Review> {
        let window = TrialWindow::read(history, &self.parent, head)?;
        let starts = self.progress(history, window.parent(), window.later(), pin)?;
        let (interim, proposal) = self.interim(window, &starts, budget)?;
        Ok(Review { starts, interim, proposal })
    }

    pub(super) fn status(
        mut self, out: &mut dyn Write, history: &History<Archive>, head: &str, pin: &str, display: Display,
    ) -> Result<()> {
        let Display { json, budget, show_starts, html, labels, choice } = display;
        let Review { starts, interim, proposal } = self.review(history, head, pin, budget)?;
        let alternative = match choice {
            Some(path) => Some(proposal.as_ref().ok_or("conflicting attempt, choice unavailable")?
                .check_choice(&self, &starts, head, pin, &path)?),
            None => None,
        };
        if let Some(path) = html {
            let (Some(plan), Some(review)) = (&proposal, &interim) else {
                return Err("conflicting attempt, inspect --status before saving a review".into());
            };
            plan.save(&self, &starts, review, head, pin, &path, labels.as_deref(), None)?;
            if !json { writeln!(out, "Private review saved to {}", path.display())?; }
        }
        if json {
            let mut data = serde_json::json!({"schema":"itl-fresh-status/v1", "request":pin,
                "parent":self.parent, "revision":head, "starts":starts, "interim":interim});
            if budget.is_some() { data["proposal"] = serde_json::to_value(proposal)?; }
            if let Some(other) = alternative { data["choice"] = serde_json::to_value(other)?; }
            writeln!(out, "{data}")?;
        } else {
            writeln!(out, "Experiment {pin} · observed at {head}")?;
            if let Some(review) = interim {
                let reopened: BTreeSet<_> = review.reopened.iter().copied().collect();
                let incomplete: BTreeSet<_> = review.incomplete.iter().copied().collect();
                let kept = self.preserve.iter().filter(|k| !reopened.contains(k) && !incomplete.contains(k)).count();
                writeln!(out, "So far · {kept} of {} protected outcomes supported · {} of {} outcomes reopened · {} incomplete",
                         self.preserve.len(), reopened.len(), review.total, incomplete.len())?;
                for id in review.restored { writeln!(out, "  restored  {id}")?; }
            } else {
                writeln!(out, "Conflicting attempt · interim comparison unavailable")?;
            }
            if let Some(plan) = proposal {
                if let Some(other) = alternative {
                    other.print(out, &starts, plan.best_gain())?;
                } else {
                    plan.print(out, &starts, &self.costs)?;
                }
                if !show_starts {
                    writeln!(out, "No commands ran. Add --status to inspect every attempt and its inputs.")?;
                    return Ok(());
                }
            }
            for s in starts {
                let outcome = match (s.state, s.outcome) {
                    ("recorded", None) => " · launch and completion unknown".to_string(),
                    (_, Some(v)) => format!(" · {v:?}"),
                    _ => String::new(),
                };
                let gap = if s.gap { " · capture gap" } else { "" };
                writeln!(out, "{}{outcome}{gap}", s.state)?;
                s.launch.print(out)?;
                for id in s.blocked_by { writeln!(out, "  blocked by failed prerequisite  {id}")?; }
                for id in s.waiting_for { writeln!(out, "  requires a completed attempt  {id}")?; }
            }
            writeln!(out, "No commands ran. Never repeat a recorded attempt. A conflict blocks further launches.")?;
        }
        Ok(())
    }

    pub(super) fn verify(mut self, history: &History<Archive>, window: &TrialWindow, pin: &str) -> Result<()> {
        let rows = self.progress(history, window.parent(), window.later(), pin)?;
        if rows.iter().any(|s| s.state != "recorded") {
            return Err("a selected attempt was not started under this request. Inspect attempts with --request FILE SHA256 --status".into());
        }
        Ok(())
    }
}

fn save_request(w: &Workflow, mut changed: Vec<Id>, mut preserve: Vec<Id>, mut inputs: Vec<(Id, Id)>,
                file: &Path) -> Result<(String, Vec<Launch>)> {
    let mut costs: Vec<_> = w.steps.iter().filter(|s| s.conversation.is_some_and(|c| !c.also_used))
        .map(|s| (s.invocation, 1)).collect();
    costs.sort_unstable();
    changed.sort_unstable();
    preserve.sort_unstable();
    inputs.sort_unstable();
    let mut spec = Request { attempts: vec![], changed, costs, inputs, parent: w.revision.clone(), preserve,
                             predecessor: None, schema: SCHEMA.into() };
    let starts = spec.solve(w, true)?;
    let pin = save(&spec, file)?;
    Ok((pin, starts))
}

fn save(spec: &Request, file: &Path) -> Result<String> {
    let bytes = serde_json::to_vec(spec)?;
    if bytes.len() > crate::capture::LIMIT as usize { return Err("request exceeds 1 MiB".into()); }
    let pin = sha256_hex(&bytes);
    let mut target = File::options().write(true).create_new(true).mode(0o600).open(file)?;
    target.write_all(&bytes)?;
    target.sync_all()?;
    Ok(pin)
}

pub(super) fn prepare(out: &mut dyn Write, w: &Workflow, changed: Vec<Id>, preserve: Vec<Id>, inputs: Vec<(Id, Id)>,
                      file: &Path, json: bool) -> Result<()> {
    let (pin, starts) = save_request(w, changed, preserve, inputs, file)?;
    if json {
        writeln!(out, "{}", serde_json::json!({"request":pin, "parent":w.revision, "starts":starts}))?;
    } else {
        writeln!(out, "Prepared {} fresh start(s) · no commands ran\nRequest SHA-256  {pin}", starts.len())?;
        for start in starts { start.print(out)?; }
        writeln!(out, "Review before running. Use itl run --request FILE {pin} --once ATTEMPT ... -- PROGRAM")?;
    }
    Ok(())
}
