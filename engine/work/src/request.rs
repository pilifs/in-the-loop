//! What a caller may ask for. Unknown fields are errors, so a misspelled
//! option can never be ignored.
use crate::{json::digest, model::Outcome};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::BTreeMap;

/// Changes to make together, or not at all.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    /// Repeat the same ID after a lost reply. The request then acts only once.
    #[serde(default)]
    pub id: String,
    /// Who asked, for people reading the history.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub by: Option<String>,
    /// The head the caller read before deciding. Refused if anything was recorded since.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub expect: Option<String>,
    pub changes: Vec<Ask>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub enum Ask {
    Record(Record),
    Issue(Issue),
    Answer(Answer),
    Claim(Claim),
    Renew(Renew),
    Settle(Settle),
    Release(Release),
    Retry(Retry),
    Cover(Cover),
    Put(Put),
    Pause {},
    Activate {},
}

/// A consumer by name, or one that must wait `after` seconds first.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(untagged)]
pub enum Consumer {
    Now(String),
    Later(Later),
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Later { pub name: String, pub after: f64 }

/// Save an event and hand it to its consumers. Recording it again adds only
/// consumers it did not have.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Record {
    pub id: String,
    pub kind: String,
    pub item: String,
    #[serde(default)]
    pub data: Value,
    #[serde(default)]
    pub keys: BTreeMap<String, String>,
    #[serde(default)]
    pub latest: bool,
    #[serde(default)]
    pub generation: Option<u64>,
    #[serde(default)]
    pub consumers: Vec<Consumer>,
}

/// Save a command and select it for its item, one generation on.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Issue {
    pub id: String,
    pub kind: String,
    pub item: String,
    #[serde(default)]
    pub data: Value,
    #[serde(default)]
    pub keys: BTreeMap<String, String>,
    #[serde(default)]
    pub consumers: Vec<Consumer>,
    /// The item's generation when the caller decided. Zero if none was selected.
    #[serde(default)]
    pub expect: Option<u64>,
    #[serde(default = "yes")]
    pub select: bool,
}

fn yes() -> bool { true }

/// Move a command to a state. `completed` is final.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Answer {
    pub command: String,
    pub state: String,
    #[serde(default)]
    pub answer: Value,
    /// Only from one of these states.
    #[serde(default)]
    pub from: Option<Vec<String>>,
}

/// Take due work, oldest first. Choose at most one of `event` and `group`.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Claim {
    pub consumer: String,
    pub seconds: f64,
    #[serde(default = "one")]
    pub limit: usize,
    #[serde(default)]
    pub event: Option<String>,
    /// Also take all due work whose events share the first one's value of this key.
    #[serde(default)]
    pub group: Option<String>,
}

fn one() -> usize { 1 }

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Renew { pub consumer: String, pub events: Vec<String>, pub claim: String, pub seconds: f64 }

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Settle {
    pub consumer: String,
    pub event: String,
    pub claim: String,
    pub outcome: Outcome,
    /// Seconds before a retry is due.
    #[serde(default)]
    pub after: f64,
    #[serde(default)]
    pub detail: Value,
}

/// Give back work that was never tried.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Release { pub consumer: String, pub event: String, pub claim: String }

/// Make retried, blocked or waiting work due now.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Retry {
    pub consumer: String,
    pub event: String,
    /// Also take it from a worker that still holds it.
    #[serde(default)]
    pub leased: bool,
    /// Replace what the next worker is told about the last try.
    #[serde(default)]
    pub detail: Option<Value>,
}

/// Finish work that nobody holds, because something else already did it.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Cover {
    pub consumer: String,
    pub event: String,
    #[serde(default)]
    pub detail: Value,
}

/// Set a named value. `expect` is its generation when the caller read it.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Put { pub name: String, pub value: Value, pub expect: u64 }

/// Longest name, and longest wait in seconds (ten years).
const NAME: usize = 1024;
const WAIT: f64 = 315_360_000.0;
/// Changes in one request, events in one renewal or work in one claim.
pub const MANY: usize = 4096;

/// Tabs separate the parts of a row's key, so a name holds no control character.
fn name(what: &str, value: &str) -> Result<(), String> {
    if value.is_empty() || value.len() > NAME || value.chars().any(char::is_control) {
        return Err(format!("{what} needs 1 to {NAME} bytes without control characters"));
    }
    Ok(())
}

fn wait(what: &str, seconds: f64) -> Result<(), String> {
    if !(0.0..=WAIT).contains(&seconds) { return Err(format!("{what} needs 0 to {WAIT} seconds")); }
    Ok(())
}

/// Round up, so a positive wait never becomes none.
pub(crate) fn millis(seconds: f64) -> u64 { (seconds * 1000.0).ceil() as u64 }

fn event(id: &str, kind: &str, item: &str, keys: &BTreeMap<String, String>, consumers: &[Consumer]) -> Result<(), String> {
    name("id", id)?;
    name("kind", kind)?;
    name("item", item)?;
    for (key, value) in keys {
        name("a key's name", key)?;
        name("a key's value", value)?;
        // These two are always indexed from the event itself.
        if key == "kind" || key == "item" { return Err(format!("the key {key} is reserved")); }
    }
    consumers.iter().try_for_each(|consumer| match consumer {
        Consumer::Now(consumer) => name("consumer", consumer),
        Consumer::Later(later) => name("consumer", &later.name).and_then(|()| wait("after", later.after)),
    })
}

impl Ask {
    fn check(&self) -> Result<(), String> {
        let held = |consumer: &str, event: &str, claim: &str| {
            name("consumer", consumer).and_then(|()| name("event", event)).and_then(|()| name("claim", claim))
        };
        match self {
            Ask::Record(a) => event(&a.id, &a.kind, &a.item, &a.keys, &a.consumers),
            Ask::Issue(a) => event(&a.id, &a.kind, &a.item, &a.keys, &a.consumers),
            Ask::Answer(a) => name("command", &a.command).and_then(|()| name("state", &a.state)),
            Ask::Claim(a) => {
                name("consumer", &a.consumer)?;
                wait("seconds", a.seconds)?;
                if a.seconds <= 0.0 { return Err("a claim needs a positive time".into()); }
                if !(1..=MANY).contains(&a.limit) { return Err(format!("limit needs 1 to {MANY}")); }
                if a.event.is_some() && a.group.is_some() { return Err("choose event or group, not both".into()); }
                a.event.iter().try_for_each(|id| name("event", id))?;
                a.group.iter().try_for_each(|key| name("group", key))
            }
            Ask::Renew(a) => {
                if a.events.is_empty() || a.events.len() > MANY { return Err(format!("renew needs 1 to {MANY} events")); }
                wait("seconds", a.seconds)?;
                a.events.iter().try_for_each(|event| held(&a.consumer, event, &a.claim))
            }
            Ask::Settle(a) => held(&a.consumer, &a.event, &a.claim).and_then(|()| wait("after", a.after)),
            Ask::Release(a) => held(&a.consumer, &a.event, &a.claim),
            Ask::Retry(a) => name("consumer", &a.consumer).and_then(|()| name("event", &a.event)),
            Ask::Cover(a) => name("consumer", &a.consumer).and_then(|()| name("event", &a.event)),
            Ask::Put(a) => name("name", &a.name),
            Ask::Pause {} | Ask::Activate {} => Ok(()),
        }
    }
}

impl Request {
    /// Check the shape alone, before anything is read.
    pub fn check(&self) -> Result<(), String> {
        name("the request's id", &self.id)?;
        self.by.iter().try_for_each(|by| name("by", by))?;
        if self.changes.is_empty() || self.changes.len() > MANY {
            return Err(format!("a request needs 1 to {MANY} changes"));
        }
        self.changes.iter().enumerate().try_for_each(|(i, ask)| ask.check().map_err(|why| format!("change {i}: {why}")))
    }

    pub(crate) fn digest(&self) -> String {
        digest(&[&serde_json::to_string(self).expect("a request always encodes")])
    }
}
