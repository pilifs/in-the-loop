//! Project recorded observations into a prerequisite baseline. Ordering of
//! observation, execution and visibility is evidence even across absent clocks.
//! Never infer that a published result was available at its finish time.
use super::{resolve_inputs, Outcome, Record, Time, Visibility};
use crate::dependencies::Error;
use serde::{Deserialize, Serialize};

/// Can this occurrence satisfy another? Missing evidence may conceal a
/// success, even when some other occurrence already appears sufficient.
#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
pub enum ResultKind {
    Success,
    Excluded,
    Unknown,
}

/// Predecessor, result, decision, start, finish and visibility clocks.
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Observation(
    pub Option<u32>, pub ResultKind, pub Option<Time>, pub Option<Time>,
    pub Option<Time>, pub Option<Time>,
);

/// The caller establishes the identity of the decision procedure, source
/// and attempt. Keep failure to identify them distinct from a clock gap.
#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
pub enum Evidence {
    Matched,
    Rule,
    Source,
    Attempt,
    Incomplete,
}

#[derive(Clone, Debug, Deserialize)]
pub struct Use(pub u32, pub Evidence, pub Vec<u32>);

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Gap {
    Undated,
    Rule,
    Source,
    Attempt,
    Incomplete,
    Start,
    Witness,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Violation {
    AfterStart,
    AfterFinish,
    BeforeStart,
    EarlyVisibility,
    ProviderClocks,
    ProviderVisibility,
}

/// `declared` is a weaker fact for dependency tracking. The explicitly
/// named, irreplaceable occurrence finished before every known use bound.
/// This flag never admits an occurrence or resolves a gap.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub struct Edge {
    pub provider: Option<u32>,
    pub declared: bool,
    pub visibility: Visibility,
    pub delay: Option<i64>,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Decision {
    pub gap: Option<Gap>,
    pub violations: Vec<Violation>,
    pub edges: Vec<Edge>,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Projection {
    pub relevant: Vec<u32>,
    pub decisions: Vec<Decision>,
}

fn reversed(a: Option<Time>, b: Option<Time>) -> bool {
    matches!((a, b), (Some(x), Some(y)) if x > y)
}

impl Observation {
    fn record(self) -> Record {
        let outcome = match (self.1, self.4) {
            (ResultKind::Excluded, _) => Outcome::Excluded,
            (ResultKind::Success, Some(end)) => Outcome::Completed(end),
            _ => Outcome::Uncertain,
        };
        Record(self.0, outcome)
    }

    fn check(self, mut report: impl FnMut(Violation)) {
        let Self(_, _, at, start, finish, visible) = self;
        if reversed(at, start) {
            report(Violation::AfterStart);
        } else if start.is_none() && reversed(at, finish) {
            report(Violation::AfterFinish);
        }
        if reversed(start, finish) {
            report(Violation::BeforeStart);
        }
        if reversed(finish.or(start).or(at), visible) {
            report(Violation::EarlyVisibility);
        }
    }

    fn gap(self, evidence: Evidence) -> Option<Gap> {
        match evidence {
            Evidence::Incomplete => Some(Gap::Incomplete),
            _ if self.2.is_none() => Some(Gap::Undated),
            Evidence::Rule => Some(Gap::Rule),
            Evidence::Source => Some(Gap::Source),
            Evidence::Attempt => Some(Gap::Attempt),
            Evidence::Matched if self.3.is_none() => Some(Gap::Start),
            Evidence::Matched => None,
        }
    }
}

/// Linear in occurrences and requirements. The only outcomes exposed at
/// each poll are its unique, strictly earlier witnesses. Each is in the
/// requested line and every other exposed success on that line would also
/// be strictly earlier, contradicting uniqueness. Thus a pass-first poll
/// must select that exact witness regardless of sibling or traversal order.
/// With all requirements fulfilled there is no pending edge to follow.
pub fn project(observations: &[Observation], uses: &[Use]) -> Result<Projection, Error> {
    let records: Vec<_> = observations.iter().copied().map(Observation::record).collect();
    let requests = uses.iter().map(|Use(id, _, roots)| {
        // Resolution checks every consumer ID before reading any result.
        let at = observations.get(*id as usize).and_then(|r| r.2);
        (*id, at, roots.as_slice())
    });
    let resolved = resolve_inputs(&records, requests)?;
    let mut replaced = vec![false; records.len()];
    for Record(parent, _) in records {
        if let Some(i) = parent {
            replaced[i as usize] = true;
        }
    }
    let mut decisions = Vec::with_capacity(uses.len());
    for (Use(id, evidence, roots), providers) in uses.iter().zip(resolved.providers) {
        let consumer = observations[*id as usize];
        let mut gap = consumer.gap(*evidence);
        let mut violations = Vec::new();
        consumer.check(|v| violations.push(v));
        let mut edges = Vec::with_capacity(roots.len());
        for (&root, provider) in roots.iter().zip(providers) {
            let source = observations[provider.unwrap_or(root) as usize];
            let mut valid = true;
            source.check(|v| {
                valid = false;
                if provider.is_some() {
                    violations.push(if v == Violation::EarlyVisibility {
                        Violation::ProviderVisibility
                    } else {
                        Violation::ProviderClocks
                    });
                }
            });
            let declared = valid && root != *id && !replaced[root as usize]
                && source.1 == ResultKind::Success
                && matches!((source.4, consumer.3), (Some(end), Some(start))
                    if end < start && consumer.2.is_none_or(|at| end < at));
            if provider.is_none() {
                gap.get_or_insert(Gap::Witness);
            }
            let delay = match (provider, consumer.2, source.5) {
                (Some(_), Some(at), Some(t)) => Some(t.checked_sub(at).ok_or(Error::TooLarge)?),
                _ => None,
            };
            let visibility = match delay {
                Some(d) if d < 0 => Visibility::Earlier,
                Some(d) if d > 0 => Visibility::Later,
                _ => Visibility::Unknown,
            };
            edges.push(Edge { provider, declared, visibility, delay });
        }
        decisions.push(Decision { gap, violations, edges });
    }
    Ok(Projection { relevant: resolved.relevant, decisions })
}
