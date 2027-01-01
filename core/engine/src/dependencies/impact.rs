//! Project edits onto external observations. Some inputs support the
//! observation itself, others bind the context in which it was used.
//! Losing either blocks reuse. A missing input remains visible even
//! when a different input already establishes a change.
use super::{Error, Graph};
use serde::{Deserialize, Serialize};
use std::{ops::Deref, sync::Arc};

#[derive(Debug, Deserialize)]
pub struct Output {
    pub primary: Vec<u32>,
    pub context: Vec<u32>,
    pub tagged: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum State {
    Available,
    Unknown,
    Blocked,
}

#[derive(Debug, Default, PartialEq, Eq, Serialize)]
pub struct Counts {
    pub tagged: usize,
    pub indirect: usize,
    pub incomplete: usize,
    pub context_only: usize,
}

/// A study borrows one topology. The adapter supplies a fresh inventory
/// when the set of observed outputs changes. Scratch space is proportional
/// to vertices and outputs, independent of the number of policy edits.
pub type Study<'a> = Analysis<&'a Graph, &'a [Output]>;

/// A retained study with shared topology and a private output inventory.
/// Multiple projections may coexist even when their output orders differ.
pub type Projection = Analysis<Arc<Graph>, Vec<Output>>;

/// Reusable scratch belongs to the projection, never to the graph.
pub struct Analysis<G, O> {
    graph: G,
    outputs: O,
    initial: Vec<u16>,
    marks: Vec<u16>,
    states: Vec<State>,
}

// A vertex can be edited locally and blocked upstream. Keep the local
// flag apart from both propagated bits and their inherited copies.
const CHANGED: u16 = 1;
const GAP: u16 = 2;
const LOCAL: u16 = 4;

impl<'a> Study<'a> {
    pub fn new(
        graph: &'a Graph, outputs: &'a [Output], changes: &[u32], missing: &[u32],
    ) -> Result<Self, Error> {
        Self::bind(graph, outputs, changes, missing)
    }
}

impl Projection {
    /// Keep the topology alive independently of its caller.
    pub fn new(
        graph: Arc<Graph>, outputs: Vec<Output>, changes: &[u32], missing: &[u32],
    ) -> Result<Self, Error> {
        Self::bind(graph, outputs, changes, missing)
    }
}

impl<G: Deref<Target = Graph>, O: Deref<Target = [Output]>> Analysis<G, O> {
    fn bind(graph: G, outputs: O, changes: &[u32], missing: &[u32]) -> Result<Self, Error> {
        let mut initial = vec![0; graph.order.len()];
        for &id in changes {
            initial[graph.index(id)?] |= CHANGED | LOCAL;
        }
        for &id in missing {
            initial[graph.index(id)?] |= GAP;
        }
        for row in outputs.iter() {
            for &id in row.primary.iter().chain(&row.context) {
                graph.index(id)?;
            }
        }
        let marks = vec![0; graph.order.len()];
        let states = Vec::with_capacity(outputs.len());
        Ok(Self { graph, outputs, initial, marks, states })
    }

    /// Invert this exact inventory to find every dependent observation,
    /// including changes hidden by another change upstream. Results name
    /// the position in the caller's selection and the output position.
    /// Within each selection position, output positions are increasing.
    pub fn consumers(
        &self, selected: &[u32], visit: impl FnMut(u32, u32) -> Result<(), Error>,
    ) -> Result<(), Error> {
        self.graph.invert(&self.outputs, selected,
            |row| row.primary.iter().chain(&row.context).copied(), visit)
    }

    /// Each trial starts with only the fixed edits and gaps. Discard the
    /// previous trial even when a caller supplies an invalid occurrence.
    pub fn trial(
        &mut self, changes: impl IntoIterator<Item = u32>, missing: impl IntoIterator<Item = u32>,
    ) -> Result<Impact<'_>, Error> {
        self.marks.copy_from_slice(&self.initial);
        for id in changes {
            self.marks[self.graph.index(id)?] |= CHANGED | LOCAL;
        }
        for id in missing {
            self.marks[self.graph.index(id)?] |= GAP;
        }
        self.graph.propagate_into(&mut self.marks, CHANGED | GAP);
        let mut counts = Counts::default();
        self.states.clear();
        for row in self.outputs.iter() {
            let union = |ids: &[u32]| ids.iter().fold(0, |m, &v| m | self.marks[v as usize]);
            let primary = union(&row.primary);
            let all = primary | union(&row.context);
            self.states.push(if all & CHANGED != 0 {
                counts.tagged += usize::from(row.tagged);
                counts.indirect += usize::from(primary & LOCAL == 0);
                counts.context_only += usize::from(primary & (CHANGED | GAP) == 0);
                counts.incomplete += usize::from(all & GAP != 0);
                State::Blocked
            } else if all & GAP != 0 || (row.primary.is_empty() && row.context.is_empty()) {
                // An inventory entry with no support cannot be counted as
                // a preserved observation. It has no path from any edit.
                State::Unknown
            } else {
                State::Available
            });
        }
        Ok(Impact { marks: &self.marks, states: &self.states, counts })
    }
}

pub struct Impact<'a> {
    marks: &'a [u16],
    pub states: &'a [State],
    pub counts: Counts,
}

impl Impact<'_> {
    /// Vertex order matches the input inventory. An edit to a vertex
    /// reached from another edit is shadowed even if it also has a gap.
    pub fn vertices(&self) -> impl ExactSizeIterator<Item = (State, bool)> + '_ {
        self.marks.iter().map(|&m| {
            let state = if m & CHANGED != 0 {
                State::Blocked
            } else if m & GAP != 0 {
                State::Unknown
            } else {
                State::Available
            };
            (state, m & LOCAL != 0 && m & (CHANGED << 8) != 0)
        })
    }
}
