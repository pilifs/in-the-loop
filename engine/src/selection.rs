//! A choice is made over the closed list visible at one boundary. The
//! caller supplies comparable ranks within that boundary, never a clock
//! inferred from the order in which the candidate list was read.
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Order {
    Earliest,
    Listed,
}

/// Pending means no completion was visible. Missing means we cannot
/// establish what was visible. Only eligible entries need a rank.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Candidate {
    Pending,
    Rejected,
    Eligible(u64),
    Missing,
}

/// Positions refer to the supplied list. A tied earliest group cannot
/// establish which individual would have been first.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Decision {
    Winner(usize),
    Empty,
    Tie(Vec<usize>),
    Unknown,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Selection {
    pub order: Order,
    pub candidates: Vec<Candidate>,
}

impl Selection {
    pub fn decide(&self) -> Decision {
        let mut best = None;
        let mut positions = Vec::new();
        for (i, candidate) in self.candidates.iter().enumerate() {
            let rank = match candidate {
                Candidate::Missing => return Decision::Unknown,
                Candidate::Eligible(rank) => match self.order {
                    Order::Earliest => *rank,
                    Order::Listed => i as u64,
                },
                Candidate::Pending | Candidate::Rejected => continue,
            };
            if best.is_none_or(|prior| rank < prior) {
                best = Some(rank);
                positions.clear();
            }
            if best == Some(rank) {
                positions.push(i);
            }
        }
        match positions.as_slice() {
            [] => Decision::Empty,
            [winner] => Decision::Winner(*winner),
            _ => Decision::Tie(positions),
        }
    }
}

/// Re-rank only candidates whose named files match the original winner.
/// Columns are declared in a fixed order. Use a null slot for an unknown
/// file. Pending and rejected candidates need no files. The caller adds
/// all eligible file dependencies to the decision before propagating it.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Matching {
    pub selection: Selection,
    pub reference: Option<usize>,
    pub files: Vec<Vec<Option<u32>>>,
}

#[derive(Debug, Eq, PartialEq, Serialize)]
pub struct Filtered {
    pub decision: Decision,
    /// Candidate position and the columns that differed from the reference.
    pub excluded: Vec<(usize, Vec<usize>)>,
}

impl Matching {
    pub fn evaluate(&self, digest: impl Fn(u32) -> Option<[u8; 32]>) -> Result<Filtered, &'static str> {
        let mut candidates = self.selection.candidates.clone();
        let unknown = || Filtered { decision: Decision::Unknown, excluded: Vec::new() };
        if candidates.len() != self.files.len() { return Err("expected a file row per candidate"); }
        let Some(i) = self.reference else { return Ok(unknown()); };
        if !matches!(candidates.get(i), Some(Candidate::Eligible(_))) {
            return Err("reference is not an eligible candidate");
        }
        let reference = &self.files[i];
        if reference.is_empty() { return Err("expected at least one required file"); }
        let Some(pins) = reference.iter().map(|key| key.and_then(&digest)).collect::<Option<Vec<_>>>() else {
            return Ok(unknown());
        };
        let mut excluded = Vec::new();
        for (pos, candidate) in candidates.iter_mut().enumerate() {
            if *candidate == Candidate::Missing { return Ok(unknown()); }
            if !matches!(candidate, Candidate::Eligible(_)) { continue; }
            let files = &self.files[pos];
            if files.contains(&None) { return Ok(unknown()); }
            if files.len() != pins.len() { return Err("expected the same files for each eligible candidate"); }
            let mut differences = Vec::new();
            for (column, key) in files.iter().enumerate() {
                let Some(value) = key.and_then(&digest) else { return Ok(unknown()); };
                if value != pins[column] { differences.push(column); }
            }
            if !differences.is_empty() {
                *candidate = Candidate::Rejected;
                excluded.push((pos, differences));
            }
        }
        let decision = Selection { order: self.selection.order, candidates }.decide();
        Ok(Filtered { decision, excluded })
    }
}

/// A completion absent at the original boundary. Successful and rejected
/// receipts share the same clock. Equal times form one indivisible group.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Arrival {
    pub at: u64,
    pub eligible: bool,
}

/// Wait for one pending position, or for every pending position with None.
/// A missing entry is still pending at the end of the supplied evidence.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Wait {
    pub selection: Selection,
    pub arrivals: Vec<Option<Arrival>>,
    pub until: Option<usize>,
}

#[derive(Debug, Eq, PartialEq, Serialize)]
pub struct Window {
    pub through: Option<u64>,
    pub observed: Vec<usize>,
    pub remaining: Vec<usize>,
    pub decision: Decision,
}

impl Wait {
    /// Never select from a partial prefix when the requested boundary
    /// cannot be established. Show what has been observed so far instead.
    pub fn evaluate(&self) -> Result<Window, &'static str> {
        let mut candidates = self.selection.candidates.clone();
        if candidates.len() != self.arrivals.len() {
            return Err("expected one arrival slot per candidate");
        }
        let pending = |i: usize| candidates.get(i) == Some(&Candidate::Pending);
        if self.until.is_some_and(|i| !pending(i)) || !candidates.contains(&Candidate::Pending) {
            return Err("wait for a pending candidate");
        }
        let latest = candidates.iter().filter_map(|state| match state {
            Candidate::Eligible(rank) => Some(*rank),
            _ => None,
        }).max();
        let mut end = Some(0);
        for (i, arrival) in self.arrivals.iter().enumerate() {
            if let Some(a) = arrival {
                if !pending(i) || latest.is_some_and(|rank| a.at <= rank) {
                    return Err("arrival contradicts the original boundary");
                }
            }
            if pending(i) && self.until.is_none_or(|target| target == i) {
                end = end.zip(*arrival).map(|(old, a)| old.max(a.at));
            }
        }
        let mut observed = vec![];
        let mut remaining = vec![];
        for (i, state) in candidates.iter_mut().enumerate() {
            if *state != Candidate::Pending { continue; }
            if let Some(a) = self.arrivals[i].filter(|a| end.is_none_or(|cut| a.at <= cut)) {
                observed.push(i);
                *state = if a.eligible { Candidate::Eligible(a.at) } else { Candidate::Rejected };
            } else {
                remaining.push(i);
            }
        }
        let decision = if end.is_some() {
            Selection { order: self.selection.order, candidates }.decide()
        } else { Decision::Unknown };
        Ok(Window { through: end, observed, remaining, decision })
    }
}
