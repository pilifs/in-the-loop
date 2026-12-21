//! Price only the remaining starts in a single committed question. An
//! independent match stops a file dependency. A new invocation never
//! transfers the result of the historical invocation itself.
mod report;
use super::{local_graph, BTreeMap, BTreeSet, Id, LocalGraph, Progress, Request, Result, Serialize, Workflow};
use super::super::Answer;
use itl_engine::dependencies::{limits, Graph};

#[derive(Default, Serialize)]
struct Need {
    matches: Vec<Id>,
    starts: Vec<Id>,
    blocked: BTreeSet<(Id, &'static str)>,
}

#[derive(Serialize)]
pub(super) struct Proposal {
    budget: u64,
    cost: u64,
    minimum_for_gain: Option<u64>,
    curve: Vec<(u64, u32)>,
    selected: Vec<Id>,
    ready: Vec<Id>,
    potential: Vec<Id>,
    needs: BTreeMap<Id, Need>,
}

enum Label {
    Match(Id),
    Start(Id),
    Block(Id, &'static str),
}

impl Request {
    pub(super) fn allocate(&self, w: &Workflow, starts: &[Progress], answer: &Answer, budget: u64) -> Result<Proposal> {
        let LocalGraph { graph, calls, files, receipts } = local_graph(w)?;
        let mut edges = graph.needs;
        let mut labels = BTreeMap::new();
        // Each start is itself a direct edit. Consequently each path
        // reaching its file requires that particular match, even if some
        // earlier file also matched. Stop at the nearest such boundary.
        for turn in self.changed.iter().chain(self.attempts.iter().map(|(k, _)| k)) {
            let id = calls[turn];
            edges[id as usize].clear();
            labels.insert(id, Label::Block(*turn, "direct dependency"));
        }
        // Separate the work needed to launch from the bytes that must
        // match. A new but different file can feed a later experiment.
        let mut actions = BTreeMap::new();
        for s in starts {
            let action = u32::try_from(edges.len())?;
            edges.push(Vec::new());
            actions.insert(s.launch.attempt, action);
        }
        let returned: BTreeMap<_, _> = answer.trial.iter().flat_map(|t| &t.fresh)
            .map(|r| (r.start.turn, r)).collect();
        let mut unavailable = BTreeMap::new();
        for s in starts {
            let turn = s.launch.turn;
            let action = actions[&s.launch.attempt];
            let file = files.get(&turn).copied();
            if let Some(id) = file { edges[id as usize].clear(); }
            if matches!(s.state, "unrecorded" | "blocked") {
                labels.insert(action, Label::Start(turn));
                if let Some(id) = file {
                    labels.insert(id, Label::Match(turn));
                    edges[id as usize].push(action);
                }
                continue;
            }
            let observed = returned[&turn];
            let reason = if s.outcome.is_none() { Some("unconfirmed attempt") }
                else if observed.support != "independent" { Some(observed.support) }
                else { None };
            if let Some(why) = reason {
                labels.insert(action, Label::Block(turn, why));
                if let Some(id) = file { edges[id as usize].push(action); }
            } else if let Some(id) = file {
                match observed.start.output {
                    "same" => {}
                    "different" => { labels.insert(id, Label::Block(turn, "different output")); }
                    _ => {
                        labels.insert(id, Label::Block(turn, "missing output"));
                        unavailable.insert(s.launch.attempt, id);
                    }
                }
            }
        }
        for s in starts.iter().filter(|s| matches!(s.state, "unrecorded" | "blocked")) {
            let deps = &s.launch.required;
            let needs = &mut edges[actions[&s.launch.attempt] as usize];
            needs.extend(deps.uses.iter().chain(&deps.inputs).filter_map(|id| actions.get(id)));
            needs.extend(deps.inputs.iter().filter_map(|id| unavailable.get(id)));
        }
        let roots = self.preserve.iter().map(|id| vec![receipts[id]]).collect::<Vec<_>>();
        let mut rows = (0..roots.len()).map(|_| Need::default()).collect::<Vec<_>>();
        let ids = labels.keys().copied().collect::<Vec<_>>();
        let mut remaining = 2_000_000usize;
        let g = Graph::new(&edges).map_err(|e| format!("invalid experiment dependencies {e:?}"))?;
        g.consumers(&roots, &ids, |id, index| {
            remaining = remaining.checked_sub(1).ok_or(itl_engine::dependencies::Error::TooLarge)?;
            let item = &mut rows[index as usize];
            match labels[&id] {
                Label::Match(turn) => item.matches.push(turn),
                Label::Start(turn) => item.starts.push(turn),
                Label::Block(turn, why) => { item.blocked.insert((turn, why)); }
            }
            Ok(())
        }).map_err(|_| "too many experiment dependencies to certify")?;
        let positions = self.costs.iter().enumerate().map(|(i, &(k, _))| (k, i as u32)).collect::<BTreeMap<_, _>>();
        let prices = self.costs.iter().map(|&(_, c)| c).collect::<Vec<_>>();
        let mut candidates = vec![];
        let mut bundles = vec![];
        let reopened: BTreeSet<_> = answer.affected.iter().copied().collect();
        let mut needs = BTreeMap::new();
        for (&k, mut row) in self.preserve.iter().zip(rows) {
            row.matches.sort_unstable();
            row.starts.sort_unstable();
            if reopened.contains(&k) != (!row.blocked.is_empty() || !row.matches.is_empty()) {
                return Err("experiment coverage differs from interim review".into());
            }
            if !row.matches.is_empty() && row.blocked.is_empty() {
                candidates.push(k);
                bundles.push(row.starts.iter().map(|t| positions[t]).collect());
            }
            needs.insert(k, row);
        }
        let minimum_for_gain = bundles.iter().map(|row: &Vec<u32>|
            row.iter().map(|&i| u64::from(prices[i as usize])).sum()).min();
        let allocation = limits::fund(&bundles, &prices, budget)
            .map_err(|e| format!("cannot certify this experiment budget ({e:?}), try a smaller budget"))?;
        let potential = allocation.selected.iter().map(|&i| candidates[i as usize]).collect::<Vec<_>>();
        let chosen = potential.iter().flat_map(|k| needs[k].starts.iter().copied()).collect::<BTreeSet<_>>();
        let ready = starts.iter().filter(|s| chosen.contains(&s.launch.turn) && s.waiting_for.is_empty())
            .map(|s| s.launch.turn).collect();
        let selected = starts.iter().filter(|s| chosen.contains(&s.launch.turn)).map(|s| s.launch.turn).collect();
        Ok(Proposal { budget, cost: allocation.curve.last().unwrap().0, curve: allocation.curve,
            selected, ready, potential, needs, minimum_for_gain })
    }
}

impl Proposal {
    pub(super) fn best_gain(&self) -> usize { self.potential.len() }

    pub(super) fn print(&self, out: &mut dyn std::io::Write, starts: &[Progress], costs: &[(Id, u32)]) -> std::io::Result<()> {
        if let Some(minimum) = self.minimum_for_gain.filter(|n| *n > self.budget) {
            writeln!(out, "The first possible gain costs {minimum} units · {} available", self.budget)?;
        } else if self.selected.is_empty() {
            writeln!(out, "No remaining start could restore another protected outcome at this head.")?;
        } else {
            writeln!(out, "If the required files match · could restore up to {} for {} of {} units",
                     self.potential.len(), self.cost, self.budget)?;
        }
        let prices = costs.iter().copied().collect::<BTreeMap<_, _>>();
        let next: BTreeSet<_> = self.ready.iter().copied().collect();
        let ids = starts.iter().map(|s| (s.launch.turn, s.launch.attempt)).collect::<BTreeMap<_, _>>();
        for turn in &self.selected {
            let when = if next.contains(turn) { "consider next" } else { "after prerequisites" };
            writeln!(out, "  {when}  {}  for {turn}  ·  price {}", ids[turn], prices[turn])?;
        }
        for id in &self.potential {
            writeln!(out, "  could restore  {id}")?;
            for turn in &self.needs[id].matches { writeln!(out, "    needs a file matching  {turn}")?; }
        }
        for (id, need) in &self.needs {
            for (turn, reason) in &need.blocked { writeln!(out, "  blocked  {id}  ·  {reason} at {turn}")?; }
        }
        writeln!(out, "Prices apply to new attempts only. No match is guaranteed.")?;
        Ok(())
    }
}
