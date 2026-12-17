//! Project edits onto external observations. Some inputs support the
//! observation itself, others bind the context in which it was used.
//! Losing either blocks reuse. A missing input remains visible even
//! when a different input already establishes a change.
use super::{Error, Graph};
use serde::{Deserialize, Serialize};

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
pub struct Study<'a> {
    graph: &'a Graph,
    outputs: &'a [Output],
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
        let mut initial = vec![0; graph.order.len()];
        for &id in changes {
            initial[graph.index(id)?] |= CHANGED | LOCAL;
        }
        for &id in missing {
            initial[graph.index(id)?] |= GAP;
        }
        for row in outputs {
            for &id in row.primary.iter().chain(&row.context) {
                graph.index(id)?;
            }
        }
        Ok(Self {
            graph, outputs, initial, marks: vec![0; graph.order.len()],
            states: Vec::with_capacity(outputs.len()),
        })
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
        for row in self.outputs {
            let union = |ids: &[u32]| ids.iter().fold(0, |m, &v| m | self.marks[v as usize]);
            let primary = union(&row.primary);
            let all = primary | union(&row.context);
            self.states.push(if all & CHANGED != 0 {
                counts.tagged += usize::from(row.tagged);
                counts.indirect += usize::from(primary & LOCAL == 0);
                counts.context_only += usize::from(primary & (CHANGED | GAP) == 0);
                counts.incomplete += usize::from(all & GAP != 0);
                State::Blocked
            } else if all & GAP != 0 {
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
