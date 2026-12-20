//! Read-only local review and the streaming interface used by the Python client.
use crate::Result;
use itl_engine::dependencies::{forks::{AllocationRequest, Edit, Forks, Impact, Invalid, MatchPlan, MatchRequest, SingleMatches}, limits, partition, Graph};
use itl_engine::dependencies::closure::isolation;
use itl_engine::selection::{Arrival, Candidate, Decision, Matching, Order, Selection, Wait, Window};
use itl_local::Store;
use itl_standard::{workflow::{Trial, TrialWindow, Workflow}, Id};
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, env, io::{self, BufRead, Read, Write}, path::PathBuf};

mod files;
mod fresh;
mod protect;
pub(crate) mod request;

#[derive(Default, Deserialize)]
#[serde(deny_unknown_fields)]
struct Inventory {
    needs: Vec<Vec<u32>>,
    missing: Vec<u32>,
    artifacts: Vec<(u32, [u8; 32])>,
}

impl Inventory {
    fn compile(&self) -> Result<(Graph, Forks)> {
        let graph = Graph::new(&self.needs).map_err(|e| format!("invalid graph {e:?}"))?;
        let forks = Forks::new(&graph, &self.missing, &self.artifacts)
            .map_err(|e| format!("invalid observations {e:?}"))?;
        Ok((graph, forks))
    }
}

fn analyze(index: &mut Forks, edit: &Edit) -> Result<Impact> {
    Ok(index.analyze(edit).map_err(|e| format!("unsupported comparison {e:?}"))?)
}

#[derive(Deserialize)]
#[serde(untagged, deny_unknown_fields)]
enum Query {
    Edit(Edit),
    Offers { offers: Edit },
    Reuse { reuse: Edit },
    Returns { forecast: Edit, returns: Vec<(u32, u32)> },
    Matches { plan: MatchRequest, #[serde(default)] replacements: Vec<(u32, u32)> },
    Singles { singles: SingleMatches },
    Supplies { allocate: AllocationRequest, requires: Vec<Vec<u32>> },
    Allocate { allocate: AllocationRequest },
    Matching { matching: Vec<Matching> },
    Select { select: Vec<Selection> },
    Wait { wait: Vec<Wait> },
    Limit { limit: limits::Request },
    Required { required: Vec<u32> },
    Isolate { isolate: isolation::Request, #[serde(default)] producers: Vec<(u32, u32)> },
    Partition { partition: partition::Request, #[serde(default)] receipts: Vec<(u32, u32)> },
    Choices { choices: Offers },
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Offers {
    changed: Vec<u32>,
    withheld: Vec<u32>,
    outputs: Vec<(u32, u32, u32)>,
}

#[derive(Serialize)]
struct Proposal {
    plan: Option<MatchPlan>,
}

// One inventory per process. No path, command, code or callback is accepted
// over this interface. No worktree, provider or local archive is needed.
fn stream(input: impl BufRead, mut output: impl Write) -> Result<()> {
    const LIMIT: u64 = 64 * 1024 * 1024;
    let mut input = input;
    let mut line = Vec::new();
    let mut index: Option<(Graph, Forks)> = None;
    loop {
        line.clear();
        let size = (&mut input).take(LIMIT + 1).read_until(b'\n', &mut line)?;
        if size == 0 { return Ok(()); }
        if size as u64 > LIMIT || line.last() != Some(&b'\n') { return Err("expected a complete frame up to 64 MiB".into()); }
        if let Some((graph, table)) = &mut index {
            match serde_json::from_slice(&line)? {
                Query::Edit(edit) => match analyze(table, &edit) {
                    Ok(result) => serde_json::to_writer(&mut output, &result)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({"error": err.to_string()}))?,
                },
                Query::Offers { offers } => match table.offers(&offers) {
                    Ok(answer) => serde_json::to_writer(&mut output, &answer)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({"error": format!("invalid evidence {err:?}")}))?,
                },
                Query::Reuse { reuse } => match table.reuse(&reuse) {
                    Ok(answer) => serde_json::to_writer(&mut output, &answer)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({"error": format!("invalid reuse {err:?}")}))?,
                },
                Query::Returns { forecast, returns } => match table.returns(&forecast, &returns) {
                    Ok(answer) => serde_json::to_writer(&mut output, &answer)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({"error": format!("invalid returns {err:?}")}))?,
                },
                Query::Wait { wait } => match wait.iter().map(Wait::evaluate).collect::<std::result::Result<Vec<_>, _>>() {
                    Ok(windows) => serde_json::to_writer(&mut output, &windows)?,
                    Err(error) => serde_json::to_writer(&mut output, &serde_json::json!({"error": error}))?,
                },
                Query::Choices { choices } => match table.choices(&choices.changed, &choices.withheld, &choices.outputs) {
                    Ok(result) => serde_json::to_writer(&mut output, &result)?,
                    Err(error) => serde_json::to_writer(&mut output, &serde_json::json!({
                        "error": format!("invalid selection outputs {error:?}")
                    }))?,
                },
                Query::Matching { matching } => {
                    let rows = matching.iter().map(|q| q.evaluate(|id| table.artifact(id)));
                    match rows.collect::<std::result::Result<Vec<_>, _>>() {
                        Ok(result) => serde_json::to_writer(&mut output, &result)?,
                        Err(error) => serde_json::to_writer(&mut output, &serde_json::json!({"error": error}))?,
                    }
                }
                Query::Select { select } => {
                    let decisions: Vec<_> = select.iter().map(Selection::decide).collect();
                    serde_json::to_writer(&mut output, &decisions)?;
                }
                Query::Required { required } => match graph.required(&required) {
                    Ok(result) => serde_json::to_writer(&mut output, &result)?,
                    Err(e) => serde_json::to_writer(&mut output, &serde_json::json!({
                        "error": format!("invalid prerequisite request ({e:?})")
                    }))?,
                },
                Query::Isolate { isolate, producers } => match graph.isolate_with_producers(&isolate, &producers) {
                    Ok(result) => serde_json::to_writer(&mut output, &result)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({
                        "error": format!("invalid isolation request ({err:?})")
                    }))?,
                },
                Query::Partition { partition, receipts } => match graph.partition_with_receipts(&partition, &receipts) {
                    Ok(result) => serde_json::to_writer(&mut output, &result)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({
                        "error": format!("cannot split this context chain ({err:?})")
                    }))?,
                },
                Query::Limit { limit } => match graph.under_limit(&limit) {
                    Ok(result) => serde_json::to_writer(&mut output, &result)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({
                        "error": format!("cannot certify this cap ({err:?}), narrow the proposal or reduce the cap")
                    }))?,
                },
                Query::Supplies { allocate, requires } => match table.allocate_from(&allocate, &requires) {
                    Ok(plan) => serde_json::to_writer(&mut output, &plan)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({
                        "error": format!("cannot certify experiment allocation ({err:?})")
                    }))?,
                },
                Query::Allocate { allocate } => match table.allocate(&allocate) {
                    Ok(plan) => serde_json::to_writer(&mut output, &plan)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({
                        "error": format!("cannot certify experiment allocation ({err:?})")
                    }))?,
                },
                Query::Singles { singles } => match table.single_matches(&singles) {
                    Ok(counts) => serde_json::to_writer(&mut output, &counts)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({"error": format!("invalid experiments {err:?}")}))?,
                },
                Query::Matches { plan, replacements } => match table.plan_after(&plan, &replacements) {
                    Ok(plan) => serde_json::to_writer(&mut output, &Proposal { plan })?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({"error": format!("invalid proposal {err:?}")}))?,
                },
            }
        } else {
            let inventory: Inventory = serde_json::from_slice(&line)?;
            index = Some(inventory.compile()?);
            output.write_all(br#"{"schema":"itl-impact/v1"}"#)?;
        }
        output.write_all(b"\n")?;
        output.flush()?;
    }
}

#[derive(Serialize)]
struct Dependency {
    consumer: Id,
    producer: Id,
    via: &'static str,
}

#[derive(Serialize)]
struct Answer {
    revision: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    instructions: Option<Matches>,
    first: Vec<Id>,
    affected: Vec<Id>,
    incomplete: Vec<Id>,
    total: usize,
    transferred: Vec<(Id, Id)>,
    different: Vec<(Id, Id)>,
    opaque: usize,
    dependencies: Vec<Dependency>,
    retained: Vec<Id>,
    #[serde(skip_serializing_if = "Option::is_none")]
    trial: Option<TrialReview>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    picks: Vec<PickReview>,
    #[serde(skip_serializing_if = "Option::is_none")]
    protection: Option<protect::Focus>,
    #[serde(skip_serializing_if = "Option::is_none")]
    file_plan: Option<files::Plan>,
}

enum Instructions<'a> {
    File(&'a str),
    Recorded(Id),
}

#[derive(Default, Serialize)]
struct Matches {
    matched: Vec<Id>,
    other: usize,
    unobserved: usize,
    picks: usize,
}

impl Instructions<'_> {
    fn select(self, w: &Workflow) -> Result<Matches> {
        let target = match self {
            Self::File(path) => crate::capture::fingerprint(path.as_ref())?,
            Self::Recorded(id) => w.steps.iter().find(|s| s.invocation == id)
                .ok_or("unknown invocation at this revision")?.instructions
                .ok_or("no instruction fingerprint for that ID")?,
        };
        let mut matches = Matches::default();
        for step in &w.steps {
            match step.instructions {
                Some(pin) if pin == target => matches.matched.push(step.invocation),
                Some(_) => matches.other += 1,
                None if step.pick.is_some() => matches.picks += 1,
                None => matches.unobserved += 1,
            }
        }
        Ok(matches)
    }
}

#[derive(Serialize)]
struct TrialReview {
    parent: String,
    evidence: Vec<Id>,
    updated: Vec<Id>,
    excluded_starts: usize,
    extra_opaque: usize,
    before: Vec<Id>,
    restored: Vec<Id>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    fresh: Vec<fresh::Review>,
}

fn attach(t: Trial, checks: Vec<itl_standard::workflow::FreshStart>)
    -> (Workflow, Option<TrialReview>, Vec<itl_standard::workflow::Step>)
{
    let review = TrialReview {
        parent: t.parent.revision, evidence: t.evidence.iter().map(|s| s.invocation).collect(),
        updated: t.updated, excluded_starts: t.excluded_starts, extra_opaque: t.extra_opaque,
        before: vec![], restored: vec![], fresh: checks.into_iter().map(fresh::Review::new).collect(),
    };
    (Workflow { revision: t.revision, ..t.parent }, Some(review), t.evidence)
}

#[derive(Serialize)]
struct PickReview {
    id: Id,
    order: Order,
    winner: Option<Id>,
    proposed: Option<Id>,
    status: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    wait: Option<WaitReview>,
}

#[derive(Serialize)]
struct WaitReview {
    until: Option<Id>,
    through: Option<u64>,
    observed: Vec<(Id, Arrival)>,
    remaining: Vec<Id>,
}

#[derive(Default)]
struct Policy {
    order: Option<Order>,
    all: bool,
    waits: BTreeMap<Id, Id>,
}

impl Policy {
    fn active(&self) -> bool { self.order.is_some() || self.all || !self.waits.is_empty() }

    fn review(&self, w: &Workflow, calls: &BTreeMap<Id, u32>, edit: &mut Edit) -> Result<Vec<PickReview>> {
        if !self.active() { return Ok(vec![]); }
        let mut reviews = vec![];
        let mut waits = self.waits.clone();
        for pick in w.steps.iter().filter_map(|s| s.pick.as_ref()) {
            let order = self.order.unwrap_or(pick.order);
            let selection = Selection { order, candidates: pick.candidates.iter().map(|c| c.candidate()).collect() };
            let target = waits.remove(&pick.id);
            let name = |i: usize| pick.candidates[i].invocation;
            let (proposed, wait) = if target.is_some() || self.all && selection.candidates.contains(&Candidate::Pending) {
                let until = target.map(|id| pick.candidates.iter().position(|c| c.invocation == id)
                    .ok_or("wait target is outside the recorded choice")).transpose()?;
                let arrivals = pick.candidates.iter().map(|c| {
                    w.arrivals.get(&c.invocation).copied().filter(|_| c.outcome.is_none())
                }).collect();
                let Window { through, observed, remaining, decision } = Wait { selection, until, arrivals }.evaluate()?;
                (decision, Some(WaitReview { through, until: target,
                    observed: observed.into_iter().map(|i| (name(i), w.arrivals[&name(i)])).collect(),
                    remaining: remaining.into_iter().map(name).collect() }))
            } else { (selection.decide(), None) };
            let changed = proposed != Decision::Unknown && proposed != pick.decision;
            if changed { edit.changed.push(calls[&pick.id]); }
            if matches!(proposed, Decision::Tie(_) | Decision::Unknown) {
                edit.withheld.push(calls[&pick.id]);
            }
            let winner = match proposed { Decision::Winner(i) => Some(name(i)), _ => None };
            reviews.push(PickReview { id: pick.id, order, winner: pick.winner(), proposed: winner, wait,
                status: if changed { "changed" } else { "same" } });
        }
        if !waits.is_empty() { return Err("unknown pick in wait proposal".into()); }
        if reviews.is_empty() { return Err("no recorded choices, see itl pick".into()); }
        Ok(reviews)
    }
}

struct LocalGraph {
    graph: Inventory,
    calls: BTreeMap<Id, u32>,
    receipts: BTreeMap<Id, u32>,
    files: BTreeMap<Id, u32>,
}

// Replacement attempts supply both their own completion and their bytes.
fn producers(w: &Workflow, receipts: &BTreeMap<Id, u32>, files: &BTreeMap<Id, u32>) -> Vec<(u32, u32)> {
    let mut pairs = Vec::new();
    for (i, step) in w.steps.iter().enumerate() {
        let receipt = receipts[&step.invocation];
        if receipt != i as u32 { pairs.push((receipt, i as u32)); }
        if let Some(&file) = files.get(&step.invocation) { pairs.push((file, receipt)); }
    }
    pairs
}

fn local_graph(w: &Workflow) -> Result<LocalGraph> {
    let mut graph = Inventory::default();
    let mut calls = BTreeMap::new();
    let mut files = BTreeMap::new();
    let count = w.steps.len();
    if count > u32::MAX as usize / 3 { return Err("too many observations".into()); }
    graph.needs.resize(count, vec![]);
    let mut receipts = BTreeMap::new();
    for (i, s) in w.steps.iter().enumerate() {
        let id = i as u32;
        calls.insert(s.invocation, id);
        // A pick can observe a start before its finish. A missing or late
        // finish is a gap in that outcome, not in the earlier observation.
        let receipt = if s.pick.is_none() && (s.gap || s.outcome.is_none()) {
            let node = graph.needs.len() as u32;
            graph.needs.push(vec![id]);
            graph.missing.push(node);
            node
        } else {
            if s.gap { graph.missing.push(id); }
            id
        };
        receipts.insert(s.invocation, receipt);
        if let Some(pin) = s.output {
            let file = graph.needs.len() as u32;
            let mut needs = vec![receipt];
            if let Some(winner) = s.pick.as_ref().and_then(|p| p.winner()) {
                needs.push(files[&winner]);
            }
            graph.needs.push(needs);
            files.insert(s.invocation, file);
            graph.artifacts.push((file, pin));
        }
    }
    for (i, s) in w.steps.iter().enumerate() {
        let context = s.context.iter().enumerate().map(|(j, id)| {
            if s.pick.as_ref().is_some_and(|p| p.candidates[j].outcome.is_none()) {
                calls[id]
            } else { receipts[id] }
        });
        graph.needs[i] = context.chain(s.inputs.iter().map(|id| files[id])).collect();
    }
    Ok(LocalGraph { graph, calls, receipts, files })
}

/// The original prefix determines eligible outcomes and experiments.
/// Appended evidence can supply transfers but cannot expand either set.
struct View<'a> {
    workflow: &'a Workflow,
    graph: &'a Inventory,
    dependencies: &'a Graph,
    receipts: &'a BTreeMap<Id, u32>,
    files: &'a BTreeMap<Id, u32>,
    total: usize,
    explain: bool,
}

impl View<'_> {
    fn offers<'a>(&'a self, impact: &'a Impact) -> impl Iterator<Item = (u32, Id)> + 'a {
        self.workflow.steps[..self.total].iter().filter(|s| s.pick.is_none())
            .filter_map(|s| Some((*self.files.get(&s.invocation)?, s.invocation)))
            .filter(|(i, _)| impact.affected.binary_search(i).is_ok() && impact.incomplete.binary_search(i).is_err())
    }
}

fn compare(w: &Workflow, edits: &[Id], matches: &[(Id, Id)], mut trial: Option<TrialReview>,
           policy: &Policy, selected: &[Id], file_budget: Option<u64>) -> Result<Answer> {
    let LocalGraph { mut graph, calls, receipts, files } = local_graph(w)?;
    let total = w.steps.len() - trial.as_ref().map_or(0, |t| t.evidence.len());
    let mut edit = Edit::default();
    for id in edits {
        edit.changed.push(*calls.get(id).filter(|&&i| (i as usize) < total)
            .ok_or("unknown invocation or pick in this history, see itl replay")?);
    }
    let mut picks = policy.review(w, &calls, &mut edit)?;
    for p in &picks {
        if let Some(wait) = &p.wait {
            let needs = &mut graph.needs[calls[&p.id] as usize];
            for (id, _) in &wait.observed {
                if receipts[id] != calls[id] { needs.push(receipts[id]); }
            }
        }
    }
    let (dependencies, mut index) = graph.compile()?;
    let names = |ids: &[u32]| ids.iter().filter_map(|&i| w.steps[..total].get(i as usize)
        .map(|s| s.invocation)).collect::<Vec<_>>();
    let forecast = if trial.is_some() { Some(analyze(&mut index, &edit)?) } else { None };
    if let (Some(t), Some(before)) = (&mut trial, &forecast) {
        let handoffs = t.fresh.iter().map(|r| (r.start.previous, r.start.handoffs.as_slice()));
        fresh::check_handoffs(handoffs, &dependencies, before, &receipts, &files)?;
        fresh::qualify(&mut t.fresh, w, before, &mut edit, &calls, &receipts, &files);
    }
    for (producer, other) in matches {
        if !calls.get(producer).is_some_and(|&id| (id as usize) < total) {
            return Err("the original output must belong to the selected parent".into());
        }
        let artifact = |id: &Id| files.get(id).copied().ok_or("both invocations need a successful --output observation");
        edit.replacements.push((artifact(producer)?, artifact(other)?));
    }
    let result = if picks.is_empty() {
        index.analyze(&edit)
    } else {
        let outputs: Vec<_> = picks.iter().filter(|p| p.status == "changed").filter_map(|p| {
            Some((calls[&p.id], *files.get(&p.id)?, *files.get(&p.proposed?)?))
        }).collect();
        index.choices(&edit.changed, &edit.withheld, &outputs)
    }.map_err(|error| match error {
        Invalid::Unsupported(_) => "replacement needs independent, complete evidence for both outputs".to_string(),
        Invalid::Unaffected(_) => "the original output must intercept an affected path".to_string(),
        Invalid::Duplicate(_) => "select at most one replacement per original output".to_string(),
        _ => format!("unsupported comparison {error:?}"),
    })?;
    let view = View { workflow: w, graph: &graph, dependencies: &dependencies,
        receipts: &receipts, files: &files, total, explain: edits.is_empty() && !policy.active() };
    let protection = if selected.is_empty() { None } else {
        Some(protect::review(&view, selected, &edit, &result, !edits.is_empty() && matches.is_empty() && trial.is_none() && !policy.active(), &mut index)?)
    };
    let file_plan = file_budget.map(|n| files::plan(&view, selected, &edit, &result, &mut index, n)).transpose()?;
    let affected = |i| result.affected.binary_search(&i).is_ok();
    let incomplete = |s: &itl_standard::workflow::Step|
        result.incomplete.binary_search(&receipts[&s.invocation]).is_ok();
    for p in &mut picks {
        let id = calls[&p.id];
        if result.incomplete.binary_search(&id).is_ok() || graph.needs[id as usize].iter().any(|&i| affected(i)) {
            p.status = "unknown";
            p.proposed = None;
        }
    }
    if let (Some(t), Some(earlier)) = (&mut trial, forecast) {
        t.before = names(&earlier.affected);
        t.restored = t.before.iter().copied().filter(|id| {
            let i = calls[id];
            !affected(i) && !incomplete(&w.steps[i as usize])
        }).collect();
    }
    let mut dependencies = vec![];
    let mut retained = vec![];
    for (i, step) in w.steps[..total].iter().enumerate() {
        let consumer = step.invocation;
        if affected(i as u32) {
            for &producer in &step.context {
                if affected(calls[&producer]) {
                    let via = step.context_role(producer);
                    dependencies.push(Dependency { consumer, producer, via });
                }
            }
            for &producer in &step.inputs {
                if affected(files[&producer]) {
                    dependencies.push(Dependency { consumer, producer, via: "bytes" });
                }
            }
        } else if !incomplete(step) && step.inputs.iter().any(|id| affected(calls[id])) {
            retained.push(consumer);
        }
    }
    let producers: BTreeMap<_, _> = files.iter().map(|(k, v)| (*v, *k)).collect();
    let pairs = |items: Vec<(u32, u32)>| items.into_iter().map(|(a,b)| (producers[&a], producers[&b])).collect();
    Ok(Answer {
        dependencies, retained, trial, picks, protection, file_plan, instructions: None,
        revision: w.revision.clone(), total, opaque: w.opaque, first: names(&result.first),
        affected: names(&result.affected), incomplete: w.steps[..total].iter()
            .filter(|s| incomplete(s)).map(|s| s.invocation).collect(),
        transferred: pairs(result.transferred), different: pairs(result.different),
    })
}

pub fn run(args: &[&str]) -> Result<()> {
    if args == ["--stdio"] {
        return stream(io::stdin().lock(), io::stdout().lock());
    }
    // Whatever a form saves, it saves before its first line: a reader that leaves loses only text.
    crate::inference::to_reader(|out| report(args, out))
}

fn report(args: &[&str], out: &mut dyn Write) -> Result<()> {
    let mut policy = Policy::default();
    let mut budget = None;
    let mut file_budget = None;
    let (mut html, mut labels, mut choice) = (None, None, None);
    let (mut prepare, mut requested, mut status, mut successor) = (None, None, false, None);
    let mut instructions = None;
    let mut dir = None;
    let mut replacements = vec![];
    let mut fresh: Vec<(Id, Id)> = vec![];
    let mut handoffs = vec![];
    let mut matches: Vec<(Id, Id)> = vec![];
    let (mut at, mut since) = (None, None);
    let (mut json, mut export, mut pin) = (false, false, false);
    let mut edits = vec![];
    let mut protected = vec![];
    let mut it = args.iter();
    let usage = "expected itl impact ID... [--replace OTHER | --match PRODUCER OTHER | --fresh TURN ATTEMPT [--handoff TURN PRODUCER]] [--since PARENT], --instructions FILE, --instructions-of ID or [--order earliest|listed] [--wait PICK CANDIDATE | --wait-all] [--protect ID] [--file-budget N] [--at HEAD] [--json] [--offline DIRECTORY]";
    while let Some(&word) = it.next() {
        match word {
            "--instructions" if instructions.is_none() =>
                instructions = Some(Instructions::File(it.next().ok_or(usage)?)),
            "--instructions-of" if instructions.is_none() =>
                instructions = Some(Instructions::Recorded(it.next().ok_or(usage)?.parse()?)),
            "--order" if policy.order.is_none() => policy.order = Some(crate::pick::order(it.next().ok_or(usage)?)?),
            "--wait-all" if !policy.all && policy.waits.is_empty() => policy.all = true,
            "--wait" if !policy.all => {
                let pick = it.next().ok_or(usage)?.parse()?;
                let target = it.next().ok_or(usage)?.parse()?;
                if policy.waits.insert(pick, target).is_some() { return Err("repeated wait for one pick".into()); }
            }
            "--status" if !status => status = true,
            "--file-budget" if file_budget.is_none() => {
                file_budget = Some(it.next().ok_or("expected --file-budget N")?.parse::<u64>()?);
            }
            "--budget" if budget.is_none() => {
                budget = Some(it.next().ok_or("expected --budget N")?.parse::<u64>()?);
            }
            "--html" if html.is_none() => html = Some(PathBuf::from(it.next().ok_or("expected --html FILE")?)),
            "--labels" if labels.is_none() => labels = Some(PathBuf::from(it.next().ok_or("expected --labels FILE")?)),
            "--choice" if choice.is_none() => choice = Some(PathBuf::from(it.next().ok_or("expected --choice FILE")?)),
            "--prepare" if prepare.is_none() => prepare = Some(PathBuf::from(it.next().ok_or(usage)?)),
            "--successor" if successor.is_none() => successor = Some(PathBuf::from(it.next().ok_or(usage)?)),
            "--request-stdin" if requested.is_none() => {
                let pin = *it.next().ok_or("expected --request-stdin SHA256")?;
                requested = Some((request::Experiment::from_stdin(pin)?, pin));
            }
            "--request" if requested.is_none() => {
                let file = it.next().ok_or(usage)?;
                let pin = *it.next().ok_or("expected --request FILE SHA256")?;
                requested = Some((request::Experiment::read(file.as_ref(), pin)?, pin));
            }
            "--protect" => protected.push(it.next().ok_or(usage)?.parse()?),
            "--offline" if dir.is_none() => dir = Some(PathBuf::from(it.next().ok_or(usage)?)),
            "--at" if at.is_none() => at = Some(*it.next().ok_or(usage)?),
            "--since" if since.is_none() => since = Some(*it.next().ok_or(usage)?),
            "--replace" => replacements.push(it.next().ok_or(usage)?.parse()?),
            "--handoff" => handoffs.push((it.next().ok_or(usage)?.parse()?, it.next().ok_or(usage)?.parse()?)),
            "--fresh" => fresh.push((it.next().ok_or(usage)?.parse()?, it.next().ok_or(usage)?.parse()?)),
            "--match" => matches.push((it.next().ok_or(usage)?.parse()?, it.next().ok_or(usage)?.parse()?)),
            "--json" if !json => json = true,
            "--export" if !export => export = true,
            "--head" if !pin => pin = true,
            _ if !word.starts_with('-') => edits.push(word.parse()?),
            _ => return Err(usage.into()),
        }
    }
    if file_budget.is_some() && (requested.is_some() || prepare.is_some() || export || pin
            || (edits.is_empty() && fresh.is_empty() && instructions.is_none() && !policy.active())) {
        return Err("use --file-budget N with an edit. For a pinned request use --budget N".into());
    }
    if (status || budget.is_some()) && requested.is_none() {
        return Err("--status and --budget require a pinned experiment request".into());
    }
    if successor.is_some() && (status || budget.is_some() || !matches!(&requested, Some((request::Experiment::Fresh(_), _)))) {
        return Err("expected --request FILE SHA256 --successor NEW_FILE [--at HEAD]".into());
    }
    if html.is_some() && budget.is_none() || labels.is_some() && html.is_none() {
        return Err("expected --budget N --html NEW_FILE [--labels FILE]".into());
    }
    if choice.is_some() && (budget.is_none() || html.is_some()) {
        return Err("check a saved proposal with --budget N --choice FILE".into());
    }
    let plain = !pin && !export && !policy.active() && instructions.is_none() && since.is_none()
        && fresh.is_empty() && matches.is_empty() && replacements.is_empty();
    if let Some((spec, _)) = &requested {
        if !plain || prepare.is_some() || !edits.is_empty() || !protected.is_empty() || !handoffs.is_empty() {
            return Err("use --request FILE SHA256 only with --status, --budget, --offline, --at or --json".into());
        }
        if matches!(spec, request::Experiment::Supply(_)) && (!status || budget.is_some()) {
            return Err("use --status for a supply request, then check consequences with its allocation in Python".into());
        }
    }
    if let Some((request::Experiment::Fresh(spec), _)) = &requested {
        fresh.clone_from(&spec.attempts);
        if fresh.is_empty() { return Err("missing requested attempts".into()); }
        edits.clone_from(&spec.changed);
        protected.clone_from(&spec.preserve);
        handoffs.clone_from(&spec.inputs);
        since = Some(spec.parent.as_str());
    }
    if prepare.is_some() && (!plain || edits.is_empty() || protected.is_empty()) {
        return Err("expected itl impact EDIT... --protect ID --prepare FILE [--handoff TURN PRODUCER]".into());
    }
    let explicit = !matches.is_empty();
    let shorthand = !replacements.is_empty();
    let valid = if status { true } else if !fresh.is_empty() {
        since.is_some() && !pin && !policy.active() && instructions.is_none() && !shorthand && !explicit
            && (!export || (!json && edits.is_empty()))
    } else if policy.active() {
        instructions.is_none() && !pin && !export && edits.is_empty() && !explicit
            && !shorthand && since.is_none()
    } else if instructions.is_some() {
        !pin && !export && edits.is_empty() && !shorthand && (since.is_none() || explicit)
    } else if pin {
        !export && !json && edits.is_empty() && !shorthand && !explicit
            && at.is_none() && since.is_none()
    } else if export {
        !json && edits.is_empty() && !explicit && since.is_some() == shorthand
    } else if explicit {
        !edits.is_empty() && !shorthand
    } else if shorthand {
        replacements.len() == 1 && edits.len() == 1
    } else {
        (!edits.is_empty() || !protected.is_empty()) && since.is_none()
    };
    if !valid || (prepare.is_none() && fresh.is_empty() && !handoffs.is_empty()) || (!protected.is_empty() && (pin || export)) {
        return Err(usage.into());
    }
    if !fresh.is_empty() {
        replacements.extend(fresh.iter().map(|&(_, k)| k));
        replacements.sort_unstable();
        edits.extend(fresh.iter().map(|&(k, _)| k));
        edits.sort_unstable();
        edits.dedup();
    } else if explicit {
        // A single new observation can supply several old interfaces.
        replacements.extend(matches.iter().map(|&(_, new)| new));
        replacements.sort_unstable();
        replacements.dedup();
    } else if let (Some(&producer), Some(&other)) = (edits.first(), replacements.first()) {
        matches.push((producer, other));
    }
    let history = match dir {
        Some(path) => Store::offline_history(path)?,
        None => {
            let cwd = env::current_dir()?;
            Store::read_history(cwd.ancestors().find(|p| p.join(".git").exists()).ok_or("no Git worktree")?)?
        }
    };
    if pin {
        writeln!(out, "{}", history.head().sha256)?;
        return Ok(());
    }
    let head = at.unwrap_or(&history.head().sha256);
    if let Some(file) = successor {
        let Some((request::Experiment::Fresh(spec), pin)) = requested else { unreachable!() };
        return spec.successor(out, &history, head, pin, &file, json);
    }
    if status || budget.is_some() {
        let (spec, pin) = requested.unwrap();
        return spec.status(out, &history, head, pin, request::Display { json, budget, show_starts: status, html, labels, choice });
    }
    if let Some(file) = prepare {
        return request::prepare(out, &Workflow::at(&history, head)?, edits, protected, handoffs, &file, json);
    }
    let (mut workflow, trial, evidence) = if let Some(parent) = since {
        let window = TrialWindow::read(&history, parent, head)?;
        if let Some((request::Experiment::Fresh(spec), pin)) = requested {
            spec.verify(&history, &window, pin)?;
        }
        let t = window.select(&replacements)?;
        let checks = if fresh.is_empty() { vec![] } else { t.fresh_with_inputs(&fresh, &handoffs)? };
        if export && !checks.is_empty() {
            let schema = if t.parent.steps.iter().chain(&t.evidence).any(|s| s.request.is_some()) { "itl-fresh/v3" }
                else if handoffs.is_empty() { "itl-fresh/v1" } else { "itl-fresh/v2" };
            writeln!(out, "{}", serde_json::json!({"schema":schema, "trial":t, "starts":checks}))?;
            return Ok(());
        }
        if export {
            let schema = if t.parent.steps.iter().chain(&t.evidence).any(|s| s.request.is_some()) { "itl-trial/v6" }
            else if t.parent.steps.iter().chain(&t.evidence).any(|s| s.conversation.is_some()) {
                "itl-trial/v5"
            } else if !t.additional.is_empty() { "itl-trial/v4" }
            else if !t.parent.arrivals.is_empty() || !t.arrivals.is_empty() { "itl-trial/v3" }
            else if t.parent.has_picks() || t.evidence.iter().any(|s| s.pick.is_some()) {
                "itl-trial/v2"
            } else { "itl-trial/v1" };
            writeln!(out, "{}", serde_json::json!({"schema":schema, "trial":t}))?;
            return Ok(());
        }
        attach(t, checks)
    } else {
        let workflow = Workflow::at(&history, head)?;
        if export {
            let schema = if workflow.steps.iter().any(|s| s.request.is_some()) { "itl-workflow/v5" }
                else if workflow.steps.iter().any(|s| s.conversation.is_some()) { "itl-workflow/v4" }
                else if !workflow.arrivals.is_empty() { "itl-workflow/v3" }
                else if workflow.has_picks() { "itl-workflow/v2" } else { "itl-workflow/v1" };
            writeln!(out, "{}", serde_json::json!({"schema":schema, "workflow":workflow}))?;
            return Ok(());
        }
        (workflow, None, Vec::new())
    };
    // Resolve the question before attaching later evidence. Its inputs
    // must not expand the set of originally selected invocations.
    let selected = instructions.map(|query| query.select(&workflow)).transpose()?;
    let changes = selected.as_ref().map_or(&edits, |s| &s.matched);
    if changes.is_empty() && selected.is_some() && (!protected.is_empty() || explicit || file_budget.is_some()) {
        return Err("no matching instruction edit to review at this head".into());
    }
    workflow.steps.extend(evidence);
    let mut a = compare(&workflow, changes, &matches, trial, &policy, &protected, file_budget)?;
    a.instructions = selected;
    if json {
        writeln!(out, "{}", serde_json::to_string(&a)?)?;
    } else {
        if let Some(plan) = &a.file_plan { plan.print(out)?; }
        if let Some(t) = a.trial.as_ref().filter(|t| !t.fresh.is_empty()) {
            for row in &t.fresh { row.print(out)?; }
            writeln!(out, "Includes adoption of these starts. Commands, actual reads and provider context remain unverified.")?;
        }
        if let Some(focus) = &a.protection { focus.print(out, &a.revision)?; }
        if let Some(s) = a.instructions {
            writeln!(out, "Instruction bytes matched {} of {} starts · {} different · {} without a fingerprint · {} picks",
                     s.matched.len(), a.total - s.picks, s.other, s.unobserved, s.picks)?;
            if s.matched.is_empty() {
                writeln!(out, "No matching edit to review. Use itl run --instructions FILE -- PROGRAM to record one.")?;
                writeln!(out, "For an older file version, find its invocation in itl replay and try itl impact --instructions-of ID.")?;
                writeln!(out, "{} incomplete outcomes · {} other extensions outside scope · history {}",
                         a.incomplete.len(), a.opaque, a.revision)?;
                return Ok(());
            }
            writeln!(out, "Assuming every matching start changes. The path and what the agent read are unknown.")?;
        }
        if let Some(trial) = a.trial {
            writeln!(out, "{} of {} reopened outcomes regained support", trial.restored.len(), trial.before.len())?;
            for id in trial.restored { writeln!(out, "  restored  {id}")?; }
            writeln!(out, "  New observations {} · other starts excluded {} · earlier updates held aside {} · other new extensions {}",
                trial.evidence.len(), trial.excluded_starts, trial.updated.len(), trial.extra_opaque)?;
            writeln!(out, "  parent  {}", trial.parent)?;
        }
        if a.picks.iter().any(|p| p.wait.is_some()) {
            writeln!(out, "Holding observed completions fixed. Timing of later work remains open.")?;
        }
        for p in a.picks {
            let display = |id: Option<Id>| id.map_or("none".to_owned(), |id| id.to_string());
            let next = if p.status == "unknown" { "unresolved".to_owned() } else { display(p.proposed) };
            writeln!(out, "  {}  pick {}  {} → {}  ({:?})", p.status, p.id, display(p.winner), next, p.order)?;
            if let Some(wait) = p.wait {
                let target = wait.until.map_or("all candidates".to_string(), |id| id.to_string());
                let cut = wait.through.map_or("still pending".to_string(), |n| format!("through group {n}"));
                writeln!(out, "    wait for {target} · {cut} · {} pending", wait.remaining.len())?;
                for (id, receipt) in wait.observed {
                    let state = if receipt.eligible { "success" } else { "rejected" };
                    writeln!(out, "    {id}  group {}  {state}", receipt.at)?;
                }
            }
        }
        writeln!(out, "{} of {} outcomes need fresh support · {} incomplete (may overlap)",
                 a.affected.len(), a.total, a.incomplete.len())?;
        for (id, source) in a.transferred {
            writeln!(out, "  matching output bytes  {id} from {source}  ·  context still changes")?;
        }
        for (id, source) in a.different {
            writeln!(out, "  different output bytes  {id} from {source}  ·  no transfer")?;
        }
        if a.protection.is_none() && a.file_plan.is_none() {
            for id in a.first { writeln!(out, "  first change  {id}")?; }
            for d in a.dependencies {
                writeln!(out, "  reopen  {}  via {} of {}", d.consumer, d.via, d.producer)?;
            }
            for id in a.retained { writeln!(out, "  keep  {id}  matched bytes")?; }
            for id in a.incomplete { writeln!(out, "  incomplete  {id}")?; }
        }
        writeln!(out, "Declared inputs only · {} other extensions outside scope · history {}", a.opaque, a.revision)?;
        writeln!(out, "No commands ran. A session label alone does not establish shared context.")?;
    }
    Ok(())
}
