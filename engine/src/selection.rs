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
