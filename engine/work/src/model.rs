//! What the journal records. These names and fields are its stable format.
//!
//! A reader skips a field it does not know, and keeps a word it does not know.
//! So a field may be added if older versions can do without it, such as one
//! that only people read. They stop at a new kind of change. For anything else
//! that they must not miss, raise [FORMAT] and set `needs` in each entry that
//! has it. A request is stricter than this.
use crate::Json;
use serde::{de::Error, Deserialize, Deserializer, Serialize};
use std::collections::BTreeMap;

/// The newest form of entries that this version of itl can go by.
pub const FORMAT: u32 = 2;

/// One request that changed something. Its changes took effect together.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Entry {
    /// The [FORMAT] it takes to go by this entry. Missing if every version can.
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "readable")]
    pub needs: Option<u32>,
    /// Unix milliseconds. Never a little earlier than the entry before.
    pub at: u64,
    /// The caller's ID for the request. It also names any work claimed by it.
    pub request: String,
    /// Digest of what was asked, to tell a retry from a reused ID.
    pub asked: String,
    /// Who asked.
    pub by: Actor,
    /// The version of the program that asked.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub code: Option<String>,
    /// The command that asked. Found by itl, not told to it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub call: Option<Call>,
    /// The itl that wrote this.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub itl: Option<String>,
    /// One per change asked for, in order, without the checks. None if nothing had to change.
    pub changes: Vec<Option<Change>>,
}

fn readable<'de, D: Deserializer<'de>>(d: D) -> Result<Option<u32>, D::Error> {
    match u32::deserialize(d)? {
        needs @ ..=FORMAT => Ok(Some(needs)),
        needs => Err(D::Error::custom(format!("it needs format {needs}, and this itl knows up to {FORMAT}"))),
    }
}

/// The event that starts an agent's tool call or an `itl run`. It is in the
/// journal of some checkout, which the command itself cannot tell for sure.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Call { pub id: String }

/// Who did something, and how we know. A person is never named.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Actor {
    pub kind: Who,
    /// The program an agent runs in, such as claude, codex or agy.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub client: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub known: Option<Basis>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Who { Agent, Service, Person, Unknown, #[serde(untagged)] Later(String) }

/// From the agent's session, a terminal without an agent, the program itself,
/// or only because somebody said so.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Basis { Session, Terminal, Process, Stated, #[serde(untagged)] Later(String) }

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Event {
    pub id: String,
    pub kind: String,
    /// The version of the kind that `data` follows.
    pub version: u32,
    /// What the event is about, such as one run or one review.
    pub item: String,
    /// When it happened, according to its source. Missing if that does not say.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub occurred: Option<String>,
    pub actor: Actor,
    /// The events it is based on, in order and each once.
    pub inputs: Vec<Input>,
    /// Counted by the journal for a command, supplied by the caller otherwise.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub generation: Option<u64>,
    #[serde(skip_serializing_if = "Json::is_nothing")]
    pub data: Json,
}

impl Event {
    /// What two events with one ID disagree on. The time and the actor do not
    /// count, since somebody else may have to finish a step after a crash.
    pub(crate) fn differs(&self, other: &Self) -> Vec<&'static str> {
        let parts = [
            ("kind", self.kind == other.kind), ("version", self.version == other.version), ("item", self.item == other.item),
            ("inputs", self.inputs == other.inputs), ("generation", self.generation == other.generation), ("data", self.data == other.data),
        ];
        parts.into_iter().filter(|(_, same)| !same).map(|(part, _)| part).collect()
    }
}

/// An event of this journal by its ID, or one of another journal.
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(untagged)]
pub enum Input { Here(String), There(There) }

#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub struct There {
    #[serde(rename = "in")]
    pub journal: String,
    pub id: String,
}

/// What events of one kind and version may hold. Types are kept as they were
/// declared, so a version of itl that does not know one can still read on.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Kind {
    pub kind: String,
    pub version: u32,
    pub role: Role,
    /// One sentence for people.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub says: Option<String>,
    pub facts: BTreeMap<String, Json>,
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub optional: BTreeMap<String, Json>,
    /// Names to find an event by, and the fact that holds each value.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub keys: BTreeMap<String, String>,
    /// Show an event of this kind as its item's latest, unless a higher generation is.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub latest: bool,
}

/// Where an event comes from. A decision and an outcome name their inputs.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Role { Input, Decision, Outcome, #[serde(untagged)] Later(String) }

impl Role {
    /// Whether its events have to be based on others.
    pub(crate) fn follows(&self) -> bool { matches!(self, Self::Decision | Self::Outcome) }
}

/// A consumer an event is handed to, and the time before which it must wait.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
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

/// What a name can stand for: nothing, yes or no, a whole number or a name.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(untagged)]
pub enum Plain { Nothing, Flag(bool), Number(i64), Name(String) }

/// What happened, with every choice already made. Replay repeats none of them.
/// A note or an answer is the ID of an event that says more.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Change {
    Declared(Kind),
    Recorded { event: Event, consumers: Vec<Target> },
    /// A known event was handed to more consumers.
    Added { event: String, consumers: Vec<Target> },
    Issued { event: Event, selected: bool, consumers: Vec<Target> },
    Answered { command: String, state: String, answer: Option<String> },
    /// Held under the ID of the entry's request.
    Leased { consumer: String, events: Vec<String>, until: u64 },
    Renewed { consumer: String, events: Vec<String>, claim: String, until: u64 },
    Settled { consumer: String, event: String, claim: String, outcome: Outcome, due: u64, note: Option<String> },
    Released { consumer: String, event: String, claim: String },
    Requeued { consumer: String, event: String, note: Option<String> },
    Covered { consumer: String, event: String, note: Option<String> },
    Put { name: String, value: Plain, generation: u64 },
    Paused { generation: u64 },
    Activated { generation: u64 },
}
