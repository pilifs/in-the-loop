//! What the journal records. These names and fields are its stable format.
use crate::Json;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// One request that changed something. Its changes took effect together.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Entry {
    /// Unix milliseconds. Never a little earlier than the entry before.
    pub at: u64,
    /// The caller's ID for the request. It also names any work claimed by it.
    pub request: String,
    /// Digest of the whole request, to tell a retry from a reused ID.
    pub asked: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub by: Option<String>,
    /// One per change asked for, in order. None if nothing had to change.
    pub changes: Vec<Option<Change>>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Event {
    pub id: String,
    pub kind: String,
    /// What the event is about, such as one run or one review.
    pub item: String,
    /// Names to find it by later. Not part of what the ID commits to.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub keys: BTreeMap<String, String>,
    /// Show this event as the item's latest, unless a higher generation is.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub latest: bool,
    /// Counted by the journal for a command, supplied by the caller otherwise.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub generation: Option<u64>,
    pub data: Json,
}

impl Event {
    /// Whether both state the same thing. Keys only help to find it, so a
    /// writer that adds one can still repeat its older events.
    pub(crate) fn says(&self, other: &Self) -> bool {
        self.kind == other.kind && self.item == other.item && self.data == other.data
    }
}

/// A consumer an event is handed to, and the time before which it must wait.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Target {
    pub name: String,
    #[serde(default, skip_serializing_if = "is_zero")]
    pub due: u64,
}

pub(crate) fn is_zero(n: &u64) -> bool { *n == 0 }

/// How a worker leaves the work it claimed. Only `Done` is final.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Outcome { Done, Retry, Blocked, Waiting }

/// What happened, with every choice already made. Replay repeats none of them.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub enum Change {
    Recorded { event: Event, consumers: Vec<Target> },
    /// A known event was handed to more consumers.
    Added { event: String, consumers: Vec<Target> },
    Issued { event: Event, selected: bool, consumers: Vec<Target> },
    Answered { command: String, state: String, answer: Json },
    /// Held under the ID of the entry's request.
    Leased { consumer: String, events: Vec<String>, until: u64 },
    Renewed { consumer: String, events: Vec<String>, claim: String, until: u64 },
    Settled { consumer: String, event: String, claim: String, outcome: Outcome, due: u64, detail: Json },
    Released { consumer: String, event: String, claim: String },
    Requeued { consumer: String, event: String, detail: Option<Json> },
    Covered { consumer: String, event: String, detail: Json },
    Put { name: String, value: Json, generation: u64 },
    Paused { generation: u64 },
    Activated { generation: u64 },
}
