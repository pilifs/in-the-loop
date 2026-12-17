//! Batch pure calls without borrowing an observation across a changed request.
//!
//! Each occurrence may ask one initial question, then any number of questions
//! parameterized by that answer. Only an unchanged *entire* request admits
//! the associated observation into a final call. A standalone observation
//! can also have a final call without a request. The adapter supplies exact
//! call keys and the separate equality domain of the observed request.
//! It authenticates the answers against each emitted batch before routing
//! them back in order. No result is cached between candidates.
pub mod difference;
pub mod replay;

use std::collections::HashMap;
use std::hash::Hash;

/// Either call the second rule with (first answer, argument) or insert a
/// fixed value without consulting the second rule.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Source<K, V> {
    Call(K),
    Fixed(V),
}

pub struct Request<K, V> {
    pub question: K,
    pub recorded: V,
    /// Ordered components, each with its own recorded value.
    pub parts: Vec<(Source<K, V>, V)>,
}

pub struct Occurrence<K, V> {
    pub request: Option<Request<K, V>>,
    pub observation: Option<K>,
}

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    FirstCount,
    SecondCount,
    InconsistentIdentity,
}

struct Index<K> {
    slots: HashMap<K, usize>,
}

impl<K: Eq + Hash> Index<K> {
    fn new() -> Self {
        Self { slots: HashMap::new() }
    }

    fn slot(&mut self, key: K) -> usize {
        let next = self.slots.len();
        *self.slots.entry(key).or_insert(next)
    }

    // Hash order never enters a request or a decision.
    fn keys(self) -> Vec<K> {
        let mut by_slot = Vec::with_capacity(self.slots.len());
        by_slot.resize_with(self.slots.len(), || None);
        for (key, slot) in self.slots {
            by_slot[slot] = Some(key);
        }
        by_slot.into_iter().flatten().collect()
    }
}

// Components from all occurrences live in one contiguous array. The end
// offsets are monotone, including rows without requests or components.
struct Row<V> {
    parent: Option<(usize, V)>,
    end: usize,
    observation: Option<usize>,
}

pub struct Plan<K, V> {
    first: Vec<K>,
    arguments: Vec<K>,
    last: Vec<K>,
    rows: Vec<Row<V>>,
    parts: Vec<(Source<(usize, usize), V>, V)>,
}

/// One attempt. All positions are local to this plan and candidate.
pub struct Batch<'a, K, V> {
    plan: &'a Plan<K, V>,
    pairs: Vec<(usize, usize)>,
    parts: Vec<Source<usize, V>>,
    values: Vec<V>,
}

#[derive(Debug, PartialEq, Eq)]
pub struct Resolution {
    /// One flag per occurrence, including those with no observation.
    pub changed: Vec<bool>,
    /// Final call positions per occurrence. Sharing a call with an
    /// eligible neighbor grants no right to consume its answer.
    pub admitted: Vec<Option<usize>>,
    /// Unique indices into Plan::observations(), in first eligible order.
    pub questions: Vec<usize>,
}

impl<K: Eq + Hash, V: Eq + Copy> Plan<K, V> {
    pub fn new(rows: impl IntoIterator<Item = Occurrence<K, V>>) -> Self {
        let mut first = Index::new();
        let mut arguments = Index::new();
        let mut last = Index::new();
        let mut parts = Vec::new();
        let rows = rows.into_iter().map(|row| {
            let parent = row.request.map(|r| {
                let slot = first.slot(r.question);
                for (source, recorded) in r.parts {
                    let input = match source {
                        Source::Call(key) => Source::Call((slot, arguments.slot(key))),
                        Source::Fixed(v) => Source::Fixed(v),
                    };
                    parts.push((input, recorded));
                }
                (slot, r.recorded)
            });
            Row { parent, end: parts.len(), observation: row.observation.map(|key| last.slot(key)) }
        }).collect();
        Self { first: first.keys(), arguments: arguments.keys(), last: last.keys(), rows, parts }
    }

    pub fn questions(&self) -> &[K] { &self.first }
    pub fn arguments(&self) -> &[K] { &self.arguments }
    pub fn observations(&self) -> &[K] { &self.last }

    pub fn positions(&self) -> impl Iterator<Item = Option<usize>> + '_ {
        self.rows.iter().map(|r| r.parent.map(|(slot, _)| slot))
    }

    /// Supply each answer's exact identity and effective value. Different
    /// identities may be equivalent for the observed request and still
    /// require distinct follow-up calls.
    pub fn expand<A: Eq + Hash>(&self, answers: &[(A, V)]) -> Result<Batch<'_, K, V>, Error> {
        if answers.len() != self.first.len() {
            return Err(Error::FirstCount);
        }
        let mut representative = HashMap::new();
        let mut classes = Vec::with_capacity(answers.len());
        for (i, (key, value)) in answers.iter().enumerate() {
            let position = *representative.entry(key).or_insert(i);
            if answers[position].1 != *value {
                return Err(Error::InconsistentIdentity);
            }
            classes.push(position);
        }
        let mut pairs = Index::new();
        let parts = self.parts.iter().map(|&(source, _)| match source {
            Source::Call((parent, arg)) => Source::Call(pairs.slot((classes[parent], arg))),
            Source::Fixed(v) => Source::Fixed(v),
        }).collect();
        Ok(Batch { plan: self, pairs: pairs.keys(), parts, values: answers.iter().map(|a| a.1).collect() })
    }
}

impl<K, V: Eq + Copy> Batch<'_, K, V> {
    /// (first answer position, argument position) for each unique call.
    pub fn questions(&self) -> &[(usize, usize)] { &self.pairs }

    /// One source for every component, in occurrence order.
    pub fn parts(&self) -> &[Source<usize, V>] { &self.parts }

    pub fn resolve(self, answers: &[V]) -> Result<Resolution, Error> {
        if answers.len() != self.pairs.len() {
            return Err(Error::SecondCount);
        }
        let mut changed = Vec::with_capacity(self.plan.rows.len());
        let mut admitted = Vec::with_capacity(self.plan.rows.len());
        let mut questions = Vec::new();
        let mut seen = vec![false; self.plan.last.len()];
        let mut start = 0;
        for row in &self.plan.rows {
            let mut different = row.parent.is_some_and(|(i, before)| self.values[i] != before);
            for i in start..row.end {
                let actual = match self.parts[i] {
                    Source::Call(j) => answers[j],
                    Source::Fixed(v) => v,
                };
                different |= actual != self.plan.parts[i].1;
            }
            start = row.end;
            let selected = row.observation.filter(|_| !different);
            if let Some(i) = selected {
                if !seen[i] {
                    seen[i] = true;
                    questions.push(i);
                }
            }
            changed.push(different);
            admitted.push(selected);
        }
        Ok(Resolution { changed, admitted, questions })
    }
}
