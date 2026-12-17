//! A single checked projection for detailed and summary views. All job
//! names, source locations and legacy diagnostics stay with the caller.
use itl_engine::budget::{sweep::{Index, Outcome, Proposal, Row, Terms}, Source};

use itl_engine::timeout::comparison::{Arm, Decision, Evidence, Sequence, Step, Summary};
use itl_engine::budget::sweep::window::{Criterion, Grid};
use serde::Serialize;

pub struct Review {
    clocks: Option<Vec<Vec<Step>>>,
    index: Index,
    violations: Vec<u32>,
}

impl Review {
    pub fn new(base: Terms, rows: Vec<Row>) -> Option<Self> {
        let (index, violations) = Index::audit(base, rows).ok()?;
        Some(Self { index, violations, clocks: None })
    }

    pub fn violations(&self) -> Option<Vec<u8>> {
        serde_json::to_vec(&self.violations).ok()
    }

    pub fn sweep(&self, edits: &[Proposal]) -> Option<Vec<u8>> {
        serde_json::to_vec(&self.index.sweep(edits).ok()?).ok()
    }

    /// One JSON line of counts, then fixed-width decisions and the
    /// concatenated stage flags. No temporary decision tree on either side.
    pub fn details(&self, edit: &Proposal) -> Option<Vec<u8>> {
        let mut records = Vec::new();
        let mut stages = Vec::new();
        let counts = self.index.review(edit, |d| {
            let outcome = match d.outcome {
                Outcome::Unknown => 0, Outcome::Preserved => 1,
                Outcome::Intended => 2, Outcome::Unexpected => 3,
            };
            let (limit, source) = match d.limit {
                None => (0., 0),
                Some((value, origin)) => (value, match origin {
                    Source::Explicit => 1, Source::Product => 2, Source::Floor => 3, Source::Ceiling => 4,
                }),
            };
            let signal = match d.signal { None => 0, Some(false) => 1, Some(true) => 2 };
            records.extend([outcome, u8::from(d.protected), u8::from(d.open), signal, source]);
            records.extend(limit.to_le_bytes());
            stages.extend(d.stages().map(|(_, explicit, crossed)| {
                u8::from(explicit) | (u8::from(crossed) << 1)
            }));
        }).ok()?;
        let mut bytes = serde_json::to_vec(&counts).ok()?;
        bytes.push(b'\n');
        bytes.extend(records);
        bytes.extend(stages);
        Some(bytes)
    }
}

// The recorder rounds elapsed seconds to three decimal places.
const TOLERANCE: f64 = 0.001;

#[derive(Serialize)]
struct Analysis<T> {
    #[serde(flatten)]
    counts: T,
    progress: Summary,
}

impl Review {
    pub fn observed(base: Terms, inputs: Vec<(Row, Vec<Recording>)>) -> Option<Self> {
        let mut rows = Vec::with_capacity(inputs.len());
        let mut clocks = Vec::with_capacity(inputs.len());
        for (row, observations) in inputs {
            let mut steps = Vec::with_capacity(observations.len());
            if let Some(req) = &row.request {
                if req.stages.len() != observations.len() {
                    return None;
                }
                for (stage, recording) in req.stages.iter().zip(observations) {
                    steps.push(recording.prepare(stage.before, req.ceiling, stage.elapsed)?);
                }
            } else if !observations.is_empty() {
                return None;
            }
            rows.push(row);
            clocks.push(steps);
        }
        let mut review = Self::new(base, rows)?;
        review.clocks = Some(clocks);
        Some(review)
    }

    pub fn window(&self, grid: Grid, protect: u64, targets: &[u32]) -> Option<Vec<u8>> {
        let result = self.index.window(grid, protect, targets, |row, stage| {
            if let Some(clocks) = &self.clocks {
                let (end, duration) = clocks[row as usize][stage].horizon();
                Criterion::Room { end, duration }
            } else {
                Criterion::Crossing
            }
        }).ok()?;
        serde_json::to_vec(&result).ok()
    }

    pub fn progress(&self, edits: &[Proposal]) -> Option<Vec<u8>> {
        let clocks = self.clocks.as_ref()?;
        let mut totals: Vec<_> = edits.iter().map(|_| Summary::default()).collect();
        let mut last = None;
        let mut sequence = Sequence::default();
        let counts = self.index.sweep_stages(edits, |trial, row, stage, after| {
            if last != Some((trial, row)) {
                sequence = Sequence::default();
                last = Some((trial, row));
            }
            let clock = &clocks[row as usize][stage];
            if let Ok(Some(decision)) = sequence.compare(stage, clock, after) {
                totals[trial].observe(row, decision);
            }
        }).ok()?;
        let mut replies = Vec::with_capacity(edits.len());
        for (counts, progress) in counts.into_iter().zip(totals) {
            if counts.changed_steps != progress.changed_steps {
                return None;
            }
            replies.push(Analysis { counts, progress });
        }
        serde_json::to_vec(&replies).ok()
    }
}

#[derive(serde::Deserialize)]
pub struct Recording(
    Option<f64>, Option<Arm>, Option<(f64, Option<Arm>)>,
    #[serde(default)] Option<Vec<f64>>,
);

impl Recording {
    fn prepare(self, before: f64, ceiling: f64, elapsed: Option<f64>) -> Option<Step> {
        let Recording(window, live, preview, polls) = self;
        Evidence { window, live, preview }.prepare_on(before, ceiling, elapsed, TOLERANCE, polls).ok()
    }
}

pub type Change = (f64, f64, Option<f64>, Recording);

/// The caller supplies only changed stages, in order within each sequence.
pub fn decisions(rows: Vec<(f64, Vec<Change>)>) -> Option<Vec<u8>> {
    let mut totals = Summary::default();
    let mut details: Vec<Decision> = Vec::new();
    for (row, (ceiling, stages)) in rows.into_iter().enumerate() {
        let row = u32::try_from(row).ok()?;
        let mut sequence = Sequence::default();
        for (position, (before, after, elapsed, evidence)) in stages.into_iter().enumerate() {
            let step = evidence.prepare(before, ceiling, elapsed)?;
            let decision = sequence.compare(position, &step, after).ok()??;
            totals.observe(row, decision);
            details.push(decision);
        }
    }
    serde_json::to_vec(&(totals, details)).ok()
}

use itl_engine::dependencies::{Graph, impact::{self, Impact, Output, State, Study}};

fn code(state: State) -> char {
    match state {
        State::Available => 'A',
        State::Blocked => 'B',
        State::Unknown => 'U',
    }
}

#[derive(Serialize)]
struct Observations {
    counts: impact::Counts,
    states: String,
}

fn observations(result: Impact<'_>) -> Observations {
    Observations { counts: result.counts, states: result.states.iter().copied().map(code).collect() }
}

pub fn details(
    graph: &Graph, outputs: &[Output], changes: &[u32], missing: &[u32],
) -> Option<Vec<u8>> {
    let mut study = Study::new(graph, outputs, changes, missing).ok()?;
    encode_impact(study.trial([], []).ok()?)
}

pub fn encode_impact(result: Impact<'_>) -> Option<Vec<u8>> {
    let vertices: String = result.vertices().map(|(state, shadowed)| {
        if shadowed { 'S' } else { code(state) }
    }).collect();
    serde_json::to_vec(&(vertices, observations(result))).ok()
}

impl Review {
    pub fn impacts(
        &self, graph: &Graph, binding: &[u32], outputs: &[Output], changes: &[u32],
        missing: &[u32], edits: &[Proposal],
    ) -> Option<Vec<u8>> {
        if !self.violations.is_empty() || binding.len() != self.index.occurrences()
            || outputs.len().checked_mul(edits.len())? > 32 << 20
        {
            return None;
        }
        let mut bound = vec![false; graph.order().len()];
        for &id in binding {
            if std::mem::replace(bound.get_mut(id as usize)?, true) {
                return None;
            }
        }
        let mut study = Study::new(graph, outputs, changes, missing).ok()?;
        let position = |&id: &u32| binding[id as usize];
        let rows = self.index.sweep_requests(edits, |changed, gaps| {
            study.trial(changed.iter().map(position), gaps.iter().map(position)).map(observations)
        }).ok()?;
        let mut results = Vec::with_capacity(edits.len());
        for (counts, result) in rows {
            results.push((counts, result.ok()?));
        }
        serde_json::to_vec(&results).ok()
    }
}
