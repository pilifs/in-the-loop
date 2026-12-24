//! What a caller may ask for. Unknown fields are errors, so a misspelled
//! option can never be ignored.
//!
//! The encoding of its changes is what a repeat has to match. It leaves out who
//! asks, from where and when something happened, since somebody else may have
//! to repeat an unfinished step. They may also read again first, so it leaves
//! out what was checked. A later version can be the one to repeat it. So leave
//! out a new option unless it was given, or old requests would not match.
use crate::{
    facts::{in_order, one_form, time}, json::digest, model::{Actor, Basis, Call, Input, Kind, Outcome, Plain, Role, There, Who}, rows::State,
};
use serde::{Deserialize, Deserializer, Serialize};
use serde_json::{value::{to_raw_value, RawValue}, Map, Value};
use std::collections::BTreeMap;

/// Changes to make together, or not at all.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    /// Repeat the same ID after a lost reply. The request then acts only once.
    #[serde(default)]
    pub id: String,
    /// Who asks. The command looks for itself if a caller leaves it out.
    #[serde(default, deserialize_with = "stated")]
    pub by: Option<Actor>,
    /// The version of the program that asks.
    #[serde(default)]
    pub code: Option<String>,
    /// Only itl itself sets this and the next.
    #[serde(skip)]
    pub call: Option<Call>,
    #[serde(skip)]
    pub itl: Option<String>,
    /// The head the caller read before deciding. Refused if anything was recorded since.
    #[serde(default)]
    pub expect: Option<String>,
    pub changes: Vec<Ask>,
}

/// An [Actor] of which every part has to be known. In the journal, a later
/// version of itl may have added one.
#[derive(Deserialize)]
#[serde(remote = "Actor", deny_unknown_fields)]
struct Strict {
    kind: Who,
    #[serde(default)]
    client: Option<String>,
    #[serde(default)]
    id: Option<String>,
    #[serde(default)]
    known: Option<Basis>,
}

impl Input {
    /// Take only these two forms, since anything could be in another part.
    pub(crate) fn read(value: &Value) -> Result<Self, String> {
        let there = |place: &Map<String, Value>| match (place.len(), place.get("in")?, place.get("id")?) {
            (2, Value::String(journal), Value::String(id)) => Some(Self::There(There { journal: journal.clone(), id: id.clone() })),
            _ => None,
        };
        match value {
            Value::String(id) => Some(Self::Here(id.clone())),
            Value::Object(place) => there(place),
            _ => None,
        }.ok_or_else(|| "expected an event's ID, or {\"in\": JOURNAL, \"id\": EVENT}".into())
    }
}

fn stated<'de, D: Deserializer<'de>>(d: D) -> Result<Option<Actor>, D::Error> {
    // A struct also accepts a positional array and treats null like a missing
    // optional field. Neither is permission to look up a session. Decode the
    // original bytes with Strict first so duplicate fields still fail.
    let raw = crate::Json::deserialize(d)?;
    let actor = Strict::deserialize(&mut serde_json::Deserializer::from_str(raw.text())).map_err(|e| {
        // Its position counts from the start of these bytes. Without one, the
        // message gets the position in the whole request.
        let text = e.to_string();
        serde::de::Error::custom(text.rsplit_once(" at line ").map_or(&*text, |(what, _)| what))
    })?;
    if matches!(actor, Actor { kind: Who::Agent, client: None, id: None, known: None })
        && raw.value() != serde_json::json!({"kind": "agent"}) {
        return Err(serde::de::Error::custom(r#"to use the current agent, give only {"kind":"agent"} in "by""#));
    }
    Ok(Some(actor))
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub enum Ask {
    Declare(Declare),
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
    Check(Check),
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

/// Say what events of one kind and version may hold. A version never changes
/// afterwards, except for the sentence that describes it.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Declare {
    pub kind: String,
    pub version: u32,
    pub role: Role,
    #[serde(default)]
    pub says: Option<String>,
    #[serde(default)]
    pub facts: BTreeMap<String, Value>,
    #[serde(default)]
    pub optional: BTreeMap<String, Value>,
    #[serde(default)]
    pub keys: BTreeMap<String, String>,
    #[serde(default)]
    pub latest: bool,
}

/// The events something is based on, in order and each once.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(try_from = "Vec<Value>")]
pub struct Inputs(pub Vec<Input>);

impl TryFrom<Vec<Value>> for Inputs {
    type Error = String;
    fn try_from(inputs: Vec<Value>) -> Result<Self, String> { inputs.iter().map(Input::read).collect::<Result<Vec<_>, _>>().map(in_order).map(Self) }
}

/// Save an event and hand it to its consumers. Recording it again adds only
/// consumers it did not have.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Record {
    pub id: String,
    pub kind: String,
    pub version: u32,
    pub item: String,
    /// Leave it out if the source does not say when it happened.
    #[serde(default, skip_serializing)]
    pub occurred: Option<String>,
    #[serde(skip_serializing, deserialize_with = "Strict::deserialize")]
    pub actor: Actor,
    pub inputs: Inputs,
    #[serde(default)]
    pub generation: Option<u64>,
    #[serde(default)]
    pub data: Map<String, Value>,
    #[serde(default)]
    pub consumers: Vec<Consumer>,
}

/// Save a command and select it for its item, one generation on.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Issue {
    pub id: String,
    pub kind: String,
    pub version: u32,
    pub item: String,
    #[serde(default, skip_serializing)]
    pub occurred: Option<String>,
    #[serde(skip_serializing, deserialize_with = "Strict::deserialize")]
    pub actor: Actor,
    pub inputs: Inputs,
    #[serde(default)]
    pub data: Map<String, Value>,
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
    /// The event that says what came of it.
    #[serde(default)]
    pub answer: Option<String>,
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
    /// Also take all due work whose events share the first one's kind, item or value of this key.
    #[serde(default)]
    pub group: Option<String>,
}

fn one() -> usize { 1 }

/// Keep claimed work for longer. Without `events`, all that the claim holds.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Renew {
    pub consumer: String,
    #[serde(default)]
    pub events: Vec<String>,
    pub claim: String,
    pub seconds: f64,
}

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
    /// The event that says what came of it. The next worker is given it.
    #[serde(default)]
    pub note: Option<String>,
}

/// Give back work that was never tried.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Release { pub consumer: String, pub event: String, pub claim: String }

/// Make work due now that is waiting, blocked or to be tried later.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Retry {
    pub consumer: String,
    pub event: String,
    /// Also take it from a worker that still holds it.
    #[serde(default)]
    pub leased: bool,
    /// Give the next worker this event instead of the last note.
    #[serde(default)]
    pub note: Option<String>,
}

/// Finish work that nobody holds, because something else already did it.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Cover {
    pub consumer: String,
    pub event: String,
    #[serde(default)]
    pub note: Option<String>,
}

/// Set a named value to null, true, false, a whole number or a name.
/// `expect` is its generation when the caller read it.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Put { pub name: String, pub value: Value, pub expect: u64 }

/// Go on only if something is still as the caller read it. Nothing is recorded
/// for it. `expect` stops at anything new, and this only at what it names.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(untagged, deny_unknown_fields, expecting = "a check is {item, generation}, {name, generation}, {command, state}, \
    {event, consumer, state, try} or {keys, after}")]
pub enum Check {
    /// No other command was selected for the item. Zero if none was.
    Item { item: String, generation: u64 },
    /// The named value was not set again. Zero if it never was.
    Name { name: String, generation: u64 },
    /// The command is in one of these states.
    Command { command: String, state: Vec<String> },
    /// The consumer's work on an event is in one of these states, and at this try if one is given.
    Work { event: String, consumer: String, state: Vec<State>, #[serde(default, rename = "try", skip_serializing_if = "Option::is_none")] tries: Option<u64> },
    /// No event that has all these keys came after the one with this number.
    Newer { keys: BTreeMap<String, String>, after: u64 },
}

/// Longest name, and longest wait in seconds (ten years).
const NAME: usize = 1024;
const WAIT: f64 = 315_360_000.0;
/// Changes in one request, events in one renewal, or work in one claim without a group.
pub const MANY: usize = 4096;

/// Without spaces no sentence fits in. Some languages have none, so take only
/// ASCII. A tab also separates the parts of a row's key.
pub(crate) fn name(what: &str, value: &str) -> Result<(), String> {
    if value.is_empty() || value.len() > NAME || !value.bytes().all(|byte| byte.is_ascii_graphic()) {
        return Err(format!("{what} needs 1 to {NAME} ASCII characters without spaces"));
    }
    Ok(())
}

fn wait(what: &str, seconds: f64) -> Result<(), String> {
    if !(0.0..=WAIT).contains(&seconds) { return Err(format!("{what} needs 0 to {WAIT} seconds")); }
    Ok(())
}

/// Round up, so a positive wait never becomes none.
pub(crate) fn millis(seconds: f64) -> u64 { (seconds * 1000.0).ceil() as u64 }

/// The parts of an event that need no declaration.
#[derive(Clone, Copy)]
struct Frame<'a> { id: &'a str, kind: &'a str, item: &'a str, occurred: &'a Option<String>, actor: &'a Actor, inputs: &'a Inputs }

fn event(Frame { id, kind, item, occurred, actor, inputs }: Frame, consumers: &[Consumer]) -> Result<(), String> {
    name("id", id)?;
    name("kind", kind)?;
    name("item", item)?;
    if occurred.as_ref().is_some_and(|at| !time(at)) {
        return Err("occurred needs a time in UTC like 2026-12-23T03:33:20.125Z".into());
    }
    actor.check()?;
    inputs.0.iter().try_for_each(Input::check)?;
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
        let note = |note: &Option<String>| note.iter().try_for_each(|event| name("a note's event", event));
        match self {
            Ask::Declare(a) => a.check(),
            Ask::Record(Record { id, kind, item, occurred, actor, inputs, consumers, .. })
            | Ask::Issue(Issue { id, kind, item, occurred, actor, inputs, consumers, .. }) =>
                event(Frame { id, kind, item, occurred, actor, inputs }, consumers),
            Ask::Answer(a) => name("command", &a.command).and_then(|()| name("state", &a.state)).and_then(|()| note(&a.answer)),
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
                if a.events.len() > MANY { return Err(format!("renew takes up to {MANY} events, or none for all of the claim")); }
                wait("seconds", a.seconds)?;
                if a.seconds <= 0.0 { return Err("renewed work needs a positive time".into()); }
                name("consumer", &a.consumer)?;
                name("claim", &a.claim)?;
                a.events.iter().try_for_each(|event| name("event", event))
            }
            Ask::Settle(a) => {
                if a.after > 0.0 && a.outcome != Outcome::Retry { return Err("after is when to retry, so it needs the outcome retry".into()); }
                held(&a.consumer, &a.event, &a.claim).and_then(|()| wait("after", a.after)).and_then(|()| note(&a.note))
            }
            Ask::Release(a) => held(&a.consumer, &a.event, &a.claim),
            Ask::Retry(a) => name("consumer", &a.consumer).and_then(|()| name("event", &a.event)).and_then(|()| note(&a.note)),
            Ask::Cover(a) => name("consumer", &a.consumer).and_then(|()| name("event", &a.event)).and_then(|()| note(&a.note)),
            Ask::Put(a) => name("name", &a.name).and_then(|()| Plain::read(&a.value).map(|_| ())),
            Ask::Check(a) => a.check(),
            Ask::Pause {} | Ask::Activate {} => Ok(()),
        }
    }
}

impl Check {
    fn check(&self) -> Result<(), String> {
        let some = |empty: bool, what: &str| if empty { Err(format!("a check needs at least one {what}")) } else { Ok(()) };
        match self {
            Self::Item { item, .. } => name("item", item),
            Self::Name { name: value, .. } => name("name", value),
            Self::Command { command, state } => name("command", command).and_then(|()| some(state.is_empty(), "state")),
            Self::Work { event, consumer, state, .. } =>
                name("event", event).and_then(|()| name("consumer", consumer)).and_then(|()| some(state.is_empty(), "state")),
            Self::Newer { keys, .. } => some(keys.is_empty(), "key"),
        }
    }
}

impl Request {
    /// Check the shape alone, before anything is read.
    pub fn check(&self) -> Result<(), String> {
        name("the request's id", &self.id)?;
        self.by.as_ref().ok_or("say who asks")?.check().map_err(|why| format!("by: {why}"))?;
        self.code.iter().try_for_each(|code| name("code", code))?;
        self.call.iter().try_for_each(|call| name("call", &call.id))?;
        if self.changes.is_empty() || self.changes.len() > MANY {
            return Err(format!("a request needs 1 to {MANY} changes"));
        }
        self.changes.iter().enumerate().try_for_each(|(i, ask)| ask.check().map_err(|why| format!("change {i}: {why}")))
    }

    /// All of it, for another program that carries it out. Only what itl sets
    /// itself is not in there.
    pub fn text(&self) -> String {
        #[derive(Serialize)]
        struct Text<'a> {
            id: &'a str, #[serde(skip_serializing_if = "Option::is_none")] by: &'a Option<Actor>, code: &'a Option<String>,
            expect: &'a Option<String>, changes: Vec<Box<RawValue>>,
        }
        /// A change with what its encoding leaves out.
        #[derive(Serialize)]
        struct Whole<'a, T> { occurred: &'a Option<String>, actor: &'a Actor, #[serde(flatten)] rest: &'a T }
        fn raw(change: impl Serialize) -> Box<RawValue> { to_raw_value(&change).expect("a change always encodes") }
        let changes = self.changes.iter().map(|ask| match ask {
            Ask::Record(rest) => raw(BTreeMap::from([("record", Whole { occurred: &rest.occurred, actor: &rest.actor, rest })])),
            Ask::Issue(rest) => raw(BTreeMap::from([("issue", Whole { occurred: &rest.occurred, actor: &rest.actor, rest })])),
            ask => raw(ask),
        }).collect();
        serde_json::to_string(&Text { id: &self.id, by: &self.by, code: &self.code, expect: &self.expect, changes }).expect("a request always encodes")
    }

    /// The same for each repeat, whoever sends it.
    pub fn digest(&self) -> String {
        let changes: Vec<_> = self.changes.iter().filter(|ask| !matches!(ask, Ask::Check(_))).collect();
        digest(&[&self.id, &serde_json::to_string(&changes).expect("a request always encodes")])
    }
}

impl Declare {
    /// Whether it can be declared, before any journal is asked.
    pub fn check(&self) -> Result<(), String> { Kind::from(self).check() }
}

impl From<&Declare> for Kind {
    fn from(ask: &Declare) -> Self {
        let all = |facts: &BTreeMap<String, Value>| facts.iter().map(|(name, kind)| (name.clone(), one_form(kind))).collect();
        Self {
            kind: ask.kind.clone(), version: ask.version, role: ask.role.clone(), says: ask.says.clone(),
            facts: all(&ask.facts), optional: all(&ask.optional), keys: ask.keys.clone(), latest: ask.latest,
        }
    }
}

impl Plain {
    pub(crate) fn read(value: &Value) -> Result<Self, String> {
        match value {
            Value::Null => Ok(Self::Nothing),
            Value::Bool(flag) => Ok(Self::Flag(*flag)),
            Value::Number(number) if number.as_i64().is_some() => Ok(Self::Number(number.as_i64().unwrap_or_default())),
            Value::String(text) => name("a value", text).map(|()| Self::Name(text.clone())),
            _ => Err("a value is null, true, false, a whole number or a name. Record an event for anything else".into()),
        }
    }
}
