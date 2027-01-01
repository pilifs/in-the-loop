//! Index the paths of a deterministic computation which asks for external
//! observations. The caller supplies *fully checked* paths. This is an
//! in-memory shortcut for computing the next question or final projection,
//! never a source of answers. Reauthenticate each observation independently.
use std::collections::HashMap;
use std::hash::Hash;

pub struct Path<C, Q, A, R> {
    /// All static inputs, rule revision and comparison context.
    pub context: C,
    /// Exact requests and responses from a successful replay.
    pub exchanges: Vec<(Q, A)>,
    pub result: R,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize)]
pub enum Next<Q, R> {
    Ask(Q),
    Complete(R),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Conflict {
    /// The same prior observations produced a different next question.
    Request,
    /// One path continued where another returned, or their results differ.
    Result,
}

/// Children are keyed by (node, answer), so observations cannot be borrowed
/// across questions even where two answers happen to be identical.
pub struct Index<C, Q, A, R> {
    roots: HashMap<C, usize>,
    edges: HashMap<(usize, A), usize>,
    actions: Vec<Next<Q, R>>,
}

pub struct Cursor<'a, C, Q, A, R> {
    index: &'a Index<C, Q, A, R>,
    node: usize,
}

impl<C: Eq + Hash, Q: Eq, A: Eq + Hash, R: Eq> Index<C, Q, A, R> {
    /// Construction is linear in the total path length on average. Reject
    /// ambiguous projections even if a caller would only use another path.
    pub fn new(paths: impl IntoIterator<Item = Path<C, Q, A, R>>) -> Result<Self, Conflict> {
        let mut index = Self { roots: HashMap::new(), edges: HashMap::new(), actions: Vec::new() };
        for path in paths {
            let mut node = *index.roots.entry(path.context).or_insert(index.actions.len());
            for (question, answer) in path.exchanges {
                index.bind(node, Next::Ask(question))?;
                node = *index.edges.entry((node, answer)).or_insert(index.actions.len());
            }
            index.bind(node, Next::Complete(path.result))?;
        }
        Ok(index)
    }

    fn bind(&mut self, node: usize, action: Next<Q, R>) -> Result<(), Conflict> {
        match self.actions.get(node) {
            None => self.actions.push(action),
            Some(old) if *old == action => (),
            Some(Next::Ask(_)) if matches!(action, Next::Ask(_)) => return Err(Conflict::Request),
            _ => return Err(Conflict::Result),
        }
        Ok(())
    }

    pub fn start(&self, context: &C) -> Option<Cursor<'_, C, Q, A, R>> {
        Some(Cursor { index: self, node: *self.roots.get(context)? })
    }
}

impl<C, Q, A: Eq + Hash, R> Cursor<'_, C, Q, A, R> {
    pub fn next_action(&self) -> &Next<Q, R> {
        &self.index.actions[self.node]
    }

    /// Call after checking the response against the requested question.
    /// On a miss, recompute from this execution's own observations.
    pub fn answered(mut self, answer: A) -> Option<Self> {
        self.node = *self.index.edges.get(&(self.node, answer))?;
        Some(self)
    }
}
