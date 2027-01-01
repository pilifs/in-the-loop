//! Explain a selected outcome without printing the entire affected suffix.
use super::{Forks, Id, Impact, Inventory, MatchRequest, Result, SingleMatches, View, Workflow};
use serde::Serialize;
use std::{collections::{BTreeMap, BTreeSet, VecDeque}, io};

#[derive(Serialize)]
pub(super) struct Focus {
    outcomes: Vec<Outcome>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    evidence: Vec<Evidence>,
    #[serde(skip_serializing_if = "Option::is_none")]
    experiments: Option<Experiments>,
    #[serde(skip_serializing_if = "Option::is_none")]
    isolation: Option<Isolation>,
}

#[derive(Serialize)]
struct Isolation {
    /// Starting fresh removes only a declared conversation link.
    minimum: Option<Vec<Id>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    blocked: Option<Blocked>,
    adoption: Option<Vec<Id>>,
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    handoffs: BTreeMap<Id, Files>,
    /// After the minimum, or after all offers when isolation is impossible.
    exposed: Vec<Id>,
    offered: usize,
    #[serde(skip_serializing_if = "Option::is_none")]
    bypass: Option<Path>,
}

#[derive(Serialize)]
struct Blocked {
    starts: Vec<Id>,
    turn: Id,
    input: Id,
}

#[derive(Serialize)]
struct Files {
    count: usize,
    example: Id,
}

#[derive(Serialize)]
struct Experiments {
    /// Each independent match costs one. None means no such set exists.
    minimum: Option<Vec<Id>>,
    /// Only outputs with a positive gain, ordered by decreasing gain.
    gains: Vec<(Id, usize)>,
    offered: usize,
}

#[derive(Serialize)]
struct Outcome {
    id: Id,
    status: &'static str,
    /// One shortest path from each independent first cause.
    changes: Vec<Path>,
    gaps: Vec<Path>,
    /// A changed path remaining after supplying every offered file.
    #[serde(skip_serializing_if = "Option::is_none")]
    bypass: Option<Path>,
}

#[derive(Serialize)]
struct Path {
    ids: Vec<Id>,
    via: Vec<&'static str>,
}

struct Paths<'a> {
    files: BTreeSet<u32>,
    steps: &'a [itl_standard::workflow::Step],
    graph: &'a Inventory,
    names: Vec<Id>,
    affected: BTreeSet<u32>,
    incomplete: BTreeSet<u32>,
}

impl Paths<'_> {
    fn path(&self, nodes: impl IntoIterator<Item = u32>) -> Path {
        let mut ids = vec![];
        let mut via = vec![];
        let mut prior = None;
        for id in nodes {
            let name = self.names[id as usize];
            if let Some(parent) = prior {
                let origin = self.names[parent as usize];
                if origin != name {
                    via.push(if self.files.contains(&parent) { "bytes" }
                        else if let Some(step) = self.steps.get(id as usize) { step.context_role(origin) }
                        else { "context" });
                }
            }
            if ids.last() != Some(&name) { ids.push(name); }
            prior = Some(id);
        }
        Path { ids, via }
    }

    fn trace(&self, target: u32, roots: &BTreeSet<u32>, allowed: &BTreeSet<u32>, stop: Option<&BTreeSet<u32>>) -> Vec<Path> {
        if !allowed.contains(&target) { return vec![]; }
        let mut via = BTreeMap::from([(target, None)]);
        let mut queue = VecDeque::from([target]);
        let mut paths = vec![];
        while let Some(k) = queue.pop_front() {
            if roots.contains(&k) {
                paths.push(self.path(std::iter::successors(Some(k), |id| via[id])));
                if stop.is_some() { break; }
            }
            for &parent in &self.graph.needs[k as usize] {
                if allowed.contains(&parent) && !stop.is_some_and(|cuts| cuts.contains(&parent)) && !via.contains_key(&parent) {
                    via.insert(parent, Some(k));
                    queue.push_back(parent);
                }
            }
        }
        paths
    }
}

pub(super) fn review(
    view: &View<'_>, selected: &[Id], edit: &super::Edit, impact: &Impact, price: bool, index: &mut Forks,
) -> Result<Focus> {
    let View { workflow: w, graph, dependencies, receipts, files, total, explain } = *view;
    let mut names: Vec<_> = w.steps.iter().map(|s| s.invocation).collect();
    names.resize(graph.needs.len(), *selected.first().ok_or("select at least one outcome")?);
    for (&id, &i) in receipts.iter().chain(files) { names[i as usize] = id; }
    let paths = Paths { graph, names,
        files: files.values().copied().collect(),
        steps: &w.steps,
        affected: impact.affected.iter().copied().collect(),
        incomplete: impact.incomplete.iter().copied().collect() };
    let first = impact.first.iter().copied().collect();
    let missing = graph.missing.iter().chain(&edit.withheld).copied().collect();
    let changed = edit.changed.iter().copied().collect();
    let offers: BTreeMap<_, _> = view.offers(impact).collect();
    let cuts = offers.keys().copied().collect();
    let mut seen = BTreeSet::new();
    let mut protect = vec![];
    let mut outcomes = vec![];
    let available: BTreeSet<_> = w.steps[..total].iter().map(|s| s.invocation).collect();
    for &id in selected {
        if !available.contains(&id) { return Err("unknown protected outcome at the selected parent".into()); }
        if !seen.insert(id) { return Err("repeated protected outcome".into()); }
        let target = receipts[&id];
        protect.push(target);
        let status = if paths.affected.contains(&target) { "reopened" }
            else if paths.incomplete.contains(&target) { "unknown" } else { "supported" };
        outcomes.push(Outcome {
            id, status,
            changes: paths.trace(target, &first, &paths.affected, None),
            gaps: paths.trace(target, &missing, &paths.incomplete, None),
            bypass: if price {
                paths.trace(target, &changed, &paths.affected, Some(&cuts)).into_iter().next()
            } else { None },
        });
    }
    let isolation = if price && w.steps.iter().any(|s| s.conversation.is_some()) {
        let costs: Vec<_> = w.steps.iter().enumerate().filter_map(|(i, s)| {
            let role = s.conversation.filter(|c| !c.also_used)?;
            Some((receipts[&role.previous], i as u32, 1))
        }).collect();
        let offered = costs.len();
        let proposal = dependencies.isolate_with_producers(&super::isolation::Request {
            changed: edit.changed.clone(), protect: protect.clone(), costs,
        }, &super::producers(w, receipts, files)).map_err(|e| format!("invalid conversation proposal {e:?}"))?;
        let names = |ids: &[u32]| ids.iter().filter_map(|&k| w.steps.get(k as usize).map(|s| s.invocation)).collect();
        let blocked = proposal.blocked.map(|b| Blocked {
            starts: names(&b.starts), turn: paths.names[b.turn as usize], input: paths.names[b.input as usize],
        });
        let minimum = proposal.minimum.as_ref().map(|plan| names(&plan.starts));
        let mut handoffs = BTreeMap::new();
        let adoption = if let Some(plan) = proposal.minimum {
            let migration = super::analyze(index, &super::Edit { changed: plan.starts.clone(), ..Default::default() })?;
            // Several starts can share the same large file ancestry. Count
            // every option in batches and keep only one example per turn.
            let stable: Vec<_> = graph.artifacts.iter().map(|&(id, _)| id).filter(|id|
                !paths.affected.contains(id) && !paths.incomplete.contains(id)
                    && migration.affected.binary_search(id).is_err()).collect();
            if !stable.is_empty() {
                let inputs = plan.starts.iter().map(|&k| {
                    let prior = w.steps[k as usize].conversation.unwrap().previous;
                    vec![receipts[&prior]]
                }).collect::<Vec<_>>();
                dependencies.consumers(&inputs, &stable, |file, at| {
                    let turn = &w.steps[plan.starts[at as usize] as usize];
                    let example = paths.names[file as usize];
                    if !turn.inputs.contains(&example) {
                        handoffs.entry(turn.invocation).or_insert(Files { count: 0, example }).count += 1;
                    }
                    Ok(())
                }).map_err(|e| format!("invalid handoff ancestry {e:?}"))?;
            }
            Some(names(&migration.affected))
        } else { None };
        let bypass = (!proposal.bypass.is_empty()).then(|| paths.path(proposal.bypass));
        Some(Isolation { minimum, blocked, offered, adoption, handoffs, bypass, exposed: names(&proposal.exposed) })
    } else { None };
    let experiments = if price {
        let outputs = offers.keys().copied().collect::<Vec<_>>();
        let counts = index.single_matches(&SingleMatches {
            changed: edit.changed.clone(), withheld: edit.withheld.clone(), outputs: outputs.clone(),
            claims: protect.iter().map(|&k| vec![k]).collect(),
        }).map_err(|e| format!("invalid output comparison {e:?}"))?;
        let mut gains: Vec<_> = outputs.iter().zip(counts)
            .filter_map(|(k, n)| (n > 0).then_some((offers[k], n))).collect();
        gains.sort_by_key(|&(_, n)| std::cmp::Reverse(n));
        let plan = index.plan_matches(&MatchRequest {
            changed: edit.changed.clone(), withheld: edit.withheld.clone(), protect,
            costs: outputs.iter().map(|&k| (k, 1)).collect(),
        }).map_err(|e| format!("invalid protection {e:?}"))?;
        let minimum = plan.map(|p| p.outputs.iter().map(|k| offers[k]).collect());
        Some(Experiments { gains, minimum, offered: outputs.len() })
    } else { None };
    Ok(Focus { outcomes, experiments, isolation, evidence: if explain { evidence(w, selected) } else { vec![] } })
}

fn show(path: &Path) -> String {
    use std::fmt::Write;
    let mut line = path.ids[0].to_string();
    for (role, id) in path.via.iter().zip(&path.ids[1..]) {
        write!(line, " → {role} → {id}").unwrap();
    }
    line
}

impl Focus {
    pub(super) fn print(&self, out: &mut dyn io::Write, revision: &str) -> io::Result<()> {
        for item in &self.outcomes {
            writeln!(out, "{}  {}", item.status, item.id)?;
            for path in &item.changes { writeln!(out, "  from edit  {}", show(path))?; }
            for path in &item.gaps { writeln!(out, "  missing evidence  {}", show(path))?; }
            if let Some(path) = &item.bypass {
                writeln!(out, "  even with every offered file matched  {}", show(path))?;
            }
        }
        if !self.evidence.is_empty() {
            writeln!(out, "Recorded support · {} steps in start order", self.evidence.len())?;
            for step in &self.evidence { step.print(out)?; }
        }
        if let Some(proposal) = &self.isolation {
            if let (Some(starts), Some(reopen)) = (&proposal.minimum, &proposal.adoption) {
                if !starts.is_empty() {
                    if let Some(b) = &proposal.blocked {
                        writeln!(out, "Cannot prepare {} · {} retains input {} which depends on the edit.",
                                 b.starts.iter().map(Id::to_string).collect::<Vec<_>>().join(" + "), b.turn, b.input)?;
                        if &b.starts == starts {
                            writeln!(out, "No equally priced split satisfies the retained input check.")?;
                        } else {
                            writeln!(out, "An alternative at the same cost passes the retained input check.")?;
                        }
                    }
                    writeln!(out, "Future runs · fewest fresh starts to separate the selected outcomes from this edit · {}", starts.len())?;
                    for id in starts { writeln!(out, "  start fresh at  {id}")?; }
                    writeln!(out, "  Outcomes reopened at adoption · {} · outcomes still exposed to the edit · {}",
                             reopen.len(), proposal.exposed.len())?;
                    writeln!(out, "  Only declared conversation links change. Missing evidence stays missing.")?;
                    writeln!(out, "  After separate runs, check the original edit IDs with")?;
                    for id in starts { writeln!(out, "    --fresh {id} ATTEMPT")?; }
                    writeln!(out, "    --since {revision}")?;
                    for (turn, files) in &proposal.handoffs {
                        writeln!(out, "  Optional file handoffs at {turn} · {} available", files.count)?;
                        writeln!(out, "    Example for the new run  --input {} FILE", files.example)?;
                        writeln!(out, "    Check the handoff        --handoff {turn} {}", files.example)?;
                    }
                }
            } else if let Some(path) = &proposal.bypass {
                writeln!(out, "Starting fresh cannot isolate all selected outcomes. A path remains even after every allowed split.")?;
                writeln!(out, "  {}", show(path))?;
            }
        }
        if let Some(e) = &self.experiments {
            match &e.minimum {
                None => writeln!(out, "File matches alone cannot support every selected outcome.")?,
                Some(set) if set.is_empty() => writeln!(out, "All selected outcomes still have support.")?,
                Some(set) => {
                    writeln!(out, "Fewest independent output matches to seek for all selected outcomes · {}", set.len())?;
                    for id in set { writeln!(out, "  match output of  {id}")?; }
                }
            }
            if let Some((id, n)) = e.gains.first() {
                writeln!(out, "A match for {id} alone could restore {n} of {} selected outcomes.", self.outcomes.len())?;
            }
            if e.offered != 0 {
                writeln!(out, "Assumes independent matches for recorded outputs · {} offered · no match predicted", e.offered)?;
            }
        }
        Ok(())
    }
}

#[derive(Serialize)]
struct Evidence {
    id: Id,
    #[serde(skip_serializing_if = "Option::is_none")]
    pick: Option<itl_standard::workflow::Pick>,
    start_only: bool,
    gap: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    outcome: Option<itl_standard::Outcome>,
    #[serde(skip_serializing_if = "Option::is_none")]
    sha256: Option<String>,
    context: Vec<Id>,
    #[serde(skip_serializing_if = "Option::is_none")]
    conversation: Option<itl_standard::workflow::Conversation>,
    inputs: Vec<Id>,
}

// A start that was still pending at a pick cannot bring its later
// completion into that decision. Include a file hash only on a file edge.
fn evidence(w: &Workflow, selected: &[Id]) -> Vec<Evidence> {
    #[derive(Clone, Copy, Eq, PartialEq, Ord, PartialOrd)]
    enum Need { Start, Result, Bytes }
    let mut wanted = selected.iter().map(|&k| (k, Need::Result)).collect::<BTreeMap<_, _>>();
    let mut rows = Vec::new();
    for s in w.steps.iter().rev() {
        let Some(need) = wanted.remove(&s.invocation) else { continue; };
        let mut add = |id, value| {
            let entry = wanted.entry(id).or_insert(value);
            *entry = (*entry).max(value);
        };
        if let Some(pick) = &s.pick {
            for c in &pick.candidates {
                add(c.invocation, if c.outcome.is_none() { Need::Start } else { Need::Result });
            }
            if let Some(id) = pick.winner().filter(|_| need == Need::Bytes) {
                add(id, Need::Bytes);
            }
        } else {
            for &id in &s.context { add(id, Need::Result); }
        }
        for &id in &s.inputs { add(id, Need::Bytes); }
        let start_only = need == Need::Start;
        let sha256 = s.output.filter(|_| need == Need::Bytes)
            .map(|bytes| bytes.iter().map(|b| format!("{b:02x}")).collect());
        rows.push(Evidence { id: s.invocation, pick: s.pick.clone(), start_only, sha256,
            outcome: s.outcome.filter(|_| !start_only), gap: !start_only && s.gap,
            conversation: s.conversation,
            context: if s.pick.is_some() { vec![] } else { s.context.clone() }, inputs: s.inputs.clone() });
    }
    rows.reverse();
    rows
}

impl Evidence {
    fn print(&self, out: &mut dyn io::Write) -> io::Result<()> {
        if let Some(pick) = &self.pick {
            let choice = pick.winner().map_or_else(|| format!("{:?}", pick.decision), |id| id.to_string());
            writeln!(out, "  {}  {:?} pick → {choice}", self.id, pick.order)?;
            for c in &pick.candidates {
                writeln!(out, "    candidate  {}  {:?}", c.invocation, c.candidate())?;
            }
        } else {
            let state = if self.start_only { "start only".to_string() } else {
                self.outcome.map_or_else(|| "missing completion".to_string(), |o| format!("{o:?}"))
            };
            writeln!(out, "  {}  {state}", self.id)?;
        }
        if self.gap { writeln!(out, "    capture gap")?; }
        if let Some(pin) = &self.sha256 { writeln!(out, "    output SHA-256  {pin}")?; }
        for id in &self.context {
            if let Some(c) = self.conversation.filter(|c| c.previous == *id) {
                writeln!(out, "    conversation from  {id}")?;
                if !c.also_used { continue; }
            }
            writeln!(out, "    uses context  {id}")?;
        }
        for id in &self.inputs { writeln!(out, "    reads bytes   {id}")?; }
        Ok(())
    }
}
