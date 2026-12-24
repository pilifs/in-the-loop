//! What each request may change. Deciding never writes. Entering a recorded
//! entry repeats no decision, and refuses one that could not have happened.
use crate::{
    facts::here,
    model::{Change, Entry, Event, Kind, Outcome, Plain, Target},
    request::{self as ask, millis, Ask, Check, Consumer, Request},
    rows::{keys, Asked, Command, Declared, Delivery, Draft, Known, Latest, Meta, Named, Place, Row, Rows, Selection, State, Tally, HERE},
    view::Filter,
    Json,
};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use std::{collections::BTreeSet, rc::Rc};

const RECORDED: &str = "recorded";
const COMPLETED: &str = "completed";
/// Clocks are set back by moments. Anything longer corrects a wrong time.
const STEP: u64 = 5 * 60 * 1000;

/// Hold a clock that steps back a little, so that no claim gains or loses by
/// it. Believe one that is far behind, or a single wrong reading in the far
/// future would keep every later claim from running out.
fn settled(last: u64, now: u64) -> u64 { if now < last && last - now <= STEP { last } else { now } }

/// Why a well-formed request was not carried out. Read again before retrying.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Reason {
    /// Something was recorded after the head the caller read.
    HeadMoved,
    /// The item or the name has a newer generation.
    GenerationMoved,
    /// The command is in none of the states the caller allowed.
    StateMoved,
    /// The claim ran out or was taken back. Someone else may hold the work.
    LeaseLost,
    /// No work can start, or this work was claimed before a pause.
    Paused,
    /// An event that the caller has not seen was recorded for what it checks.
    NewerEvent,
    /// Nothing by that name was recorded.
    Unknown,
    /// The journal does not know this kind, version or key, or this itl cannot check it.
    Undeclared,
}

/// Only the first three are about the request, so only those can be passed on.
#[derive(Debug, Serialize, Deserialize)]
#[serde(bound = "")]
pub enum Fault<E> {
    Invalid(String),
    /// An ID already names something else. Never retry it.
    Conflict(String),
    Refused(Reason, String),
    /// The history contradicts itself.
    #[serde(skip)]
    Damaged(String),
    #[serde(skip)]
    Storage(E),
}

impl<E> From<E> for Fault<E> {
    fn from(error: E) -> Self { Self::Storage(error) }
}

/// A fault, and which of the request's changes it stopped at.
#[derive(Debug, Serialize, Deserialize)]
#[serde(bound = "")]
pub struct Failed<E> { pub change: Option<usize>, pub fault: Fault<E> }

impl<E> From<Fault<E>> for Failed<E> {
    fn from(fault: Fault<E>) -> Self { Self { change: None, fault } }
}

type Checked<T, S> = Result<T, Fault<<S as Rows>::Error>>;

/// What to record, and what to tell the caller once it is.
#[derive(Debug)]
pub struct Decision {
    /// None if there is nothing to record.
    pub entry: Option<Entry>,
    pub replies: Vec<Reply>,
    /// Where this request was recorded before. Its first effects still stand.
    pub repeated: Option<u64>,
}

#[derive(Clone, Debug, Serialize)]
#[serde(untagged)]
pub enum Reply {
    Kind { changed: bool, kind: String, version: u32 },
    Event { changed: bool, event: String, seq: u64 },
    Command { changed: bool, command: String, generation: u64, state: String },
    /// An empty list means that nothing was due, or that a repeat holds nothing any more.
    Claim { changed: bool, claim: String, until: u64, work: Vec<Work> },
    Renewed { changed: bool, events: Vec<String>, until: u64 },
    Named { changed: bool, name: String, generation: u64 },
    Mode { changed: bool, paused: bool, generation: u64 },
    Changed { changed: bool },
}

/// One event to handle, with the one that the last worker left as a note.
#[derive(Clone, Debug, Serialize)]
pub struct Work {
    pub seq: u64,
    pub event: Event,
    #[serde(rename = "try")]
    pub tries: u64,
    pub previous: Option<Event>,
}

/// Nobody holds it, or whoever did has run out of time.
fn claimable(row: &Delivery, now: u64) -> bool {
    match row.state {
        State::Pending | State::Retry => row.due <= now,
        State::Leased => row.until <= now,
        State::Blocked | State::Waiting | State::Done => false,
    }
}

fn mine(row: &Delivery, claim: &str) -> bool { row.state == State::Leased && row.claim.as_deref() == Some(claim) }

fn held(row: &Delivery, claim: &str, now: u64) -> bool { mine(row, claim) && row.until > now }

/// Nobody works on it.
fn coverable(row: &Delivery, now: u64) -> bool { row.state != State::Done && !(row.state == State::Leased && row.until > now) }

/// It is not done, and nobody could take it already.
fn requeueable(row: &Delivery, now: u64) -> bool { row.state != State::Done && !(row.state == State::Pending && row.due <= now) }

impl From<Outcome> for State {
    fn from(outcome: Outcome) -> Self {
        match outcome {
            Outcome::Done => Self::Done,
            Outcome::Retry => Self::Retry,
            Outcome::Blocked => Self::Blocked,
            Outcome::Waiting => Self::Waiting,
        }
    }
}

fn targets(consumers: &[Consumer], now: u64) -> Vec<Target> {
    let mut seen = BTreeSet::new();
    consumers.iter().map(|consumer| match consumer {
        Consumer::Now(name) => Target { name: name.clone(), due: 0 },
        Consumer::Later(later) => Target { name: later.name.clone(), due: now + millis(later.after) },
    }).filter(|target| seen.insert(target.name.clone())).collect()
}

/// Reading typed rows.
impl<S: Rows> Draft<S> {
    pub(crate) fn find<T: TryFrom<Row>>(&self, key: &str) -> Checked<Option<T>, S> {
        self.row(key)?.map(T::try_from).transpose()
            .map_err(|_| Fault::Damaged(format!("unexpected row at {key:?}")))
    }

    pub(crate) fn meta(&self) -> Checked<Meta, S> { Ok(self.find(keys::META)?.unwrap_or_default()) }

    pub(crate) fn delivery(&self, id: &str, consumer: &str) -> Checked<Option<Delivery>, S> {
        self.find(&keys::delivery(id, consumer))
    }

    pub(crate) fn known(&self, id: &str) -> Checked<Known, S> {
        self.find(&keys::known(id))?.ok_or_else(|| Fault::Damaged(format!("no row for event {id}")))
    }

    fn command(&self, id: &str) -> Checked<Command, S> {
        self.find(&keys::command(id))?
            .ok_or_else(|| Fault::Refused(Reason::Unknown, format!("no command {id}")))
    }

    fn generation(&self, item: &str) -> Checked<u64, S> {
        Ok(self.find::<Selection>(&keys::selection(item))?.map_or(0, |row| row.generation))
    }

    /// The event at the end of an index key.
    pub(crate) fn indexed(&self, key: &str) -> Checked<String, S> {
        let row = match keys::trailing(key) { Some(seq) => self.row(&keys::seq(seq))?, None => None };
        let Some(Row::Id(id)) = row else { return Err(Fault::Damaged(format!("dangling index {key:?}"))) };
        Ok(id)
    }

    /// The recorded change a row points to.
    pub(crate) fn said(&self, place: Place) -> Checked<Change, S> {
        let change = if place.0 == HERE {
            self.current.get(place.1).cloned()
        } else {
            self.entry(place.0)?.changes.get(place.1).cloned()
        };
        change.flatten().ok_or_else(|| Fault::Damaged(format!("no change at {place:?}")))
    }

    /// What events of a kind may hold, or none if nobody declared it.
    pub(crate) fn kind(&self, kind: &str, version: u32) -> Checked<Option<Rc<Kind>>, S> {
        if let Some(kind) = self.kinds.borrow().get(kind).and_then(|versions| versions.get(&version)) { return Ok(Some(kind.clone())); }
        let Some(Declared { place }) = self.find(&keys::declared(kind, version))? else { return Ok(None) };
        let Change::Declared(kind) = self.said(place)? else {
            return Err(Fault::Damaged(format!("no declaration at {place:?}")));
        };
        Ok(Some(self.learned(&kind)))
    }

    fn learned(&self, kind: &Kind) -> Rc<Kind> {
        let shared = Rc::new(kind.clone());
        self.kinds.borrow_mut().entry(kind.kind.clone()).or_default().insert(kind.version, shared.clone());
        shared
    }

    /// The event whose number a row holds as its note or answer. Zero is none.
    pub(crate) fn noted(&self, seq: u64) -> Checked<Option<String>, S> {
        (seq > 0).then(|| self.indexed(&keys::seq(seq))).transpose()
    }

    /// The number a row holds for a note or an answer.
    fn number(&self, note: &Option<String>) -> Checked<u64, S> {
        note.as_ref().map_or(Ok(0), |event| Ok(self.known(event)?.seq))
    }

    pub(crate) fn value(&self, place: Place) -> Checked<Plain, S> {
        match self.said(place)? {
            Change::Put { value, .. } => Ok(value),
            _ => Err(Fault::Damaged(format!("no value at {place:?}"))),
        }
    }

    pub(crate) fn event(&self, known: &Known) -> Checked<Event, S> {
        match self.said(known.place)? {
            Change::Recorded { event, .. } | Change::Issued { event, .. } => Ok(event),
            _ => Err(Fault::Damaged(format!("no event at {:?}", known.place))),
        }
    }
}

/// Deciding.
impl<S: Rows> Draft<S> {
    /// Say what a request would change, without changing anything. `head`
    /// names the journal's present end and `now` is in Unix milliseconds.
    pub fn decide(&self, request: &Request, head: &str, now: u64) -> Result<Decision, Failed<S::Error>> {
        request.check().map_err(Fault::Invalid)?;
        let by = request.by.clone().ok_or_else(|| Fault::Invalid("say who asks".into()))?;
        let asked = request.digest();
        // Repeated claims must follow the same clock policy as new requests.
        let now = settled(self.meta()?.at, now);
        let at = |i| move |fault| Failed { change: Some(i), fault };
        if let Some(past) = self.find::<Asked>(&keys::asked(&request.id))? {
            if past.digest != asked {
                return Err(Fault::Conflict(format!("request {} already asked for something else", request.id)).into());
            }
            let entry = self.entry(past.entry).map_err(Fault::Storage)?;
            let mut changes = entry.changes.iter();
            let replies = request.changes.iter().enumerate().map(|(i, ask)| {
                let change = if let Ask::Check(_) = ask { None } else { changes.next().and_then(Option::as_ref) };
                self.reply(ask, change, &request.id, now).map_err(at(i))
            }).collect::<Result<_, _>>()?;
            return Ok(Decision { entry: None, replies, repeated: Some(past.entry) });
        }
        if request.expect.as_ref().is_some_and(|expect| expect != head) {
            return Err(Fault::Refused(Reason::HeadMoved, format!("the journal is now at {head}")).into());
        }
        let mut draft = Draft::new(self);
        let mut replies = Vec::with_capacity(request.changes.len());
        for (i, ask) in request.changes.iter().enumerate() {
            replies.push(draft.step(ask, &request.id, now).map_err(|failed| match failed {
                // The inner base is this draft, so its storage errors are ours.
                Fault::Storage(error) => at(i)(Fault::Storage(error)),
                Fault::Invalid(why) => at(i)(Fault::Invalid(why)),
                Fault::Conflict(why) => at(i)(Fault::Conflict(why)),
                Fault::Refused(reason, why) => at(i)(Fault::Refused(reason, why)),
                Fault::Damaged(why) => at(i)(Fault::Damaged(why)),
            })?);
        }
        let changes = draft.current;
        let entry = changes.iter().any(Option::is_some).then(|| Entry {
            needs: None, at: now, request: request.id.clone(), asked, by, code: request.code.clone(),
            call: request.call.clone(), itl: request.itl.clone(), changes,
        });
        Ok(Decision { entry, replies, repeated: None })
    }

    // Later changes of one request see the earlier ones.
    fn step(&mut self, ask: &Ask, claim: &str, now: u64) -> Checked<Reply, S> {
        let change = self.consider(ask, claim, now)?;
        if let Some(change) = &change {
            self.change(change, Place(HERE, self.current.len()), claim, now)?;
        }
        let change = if let Ask::Check(_) = ask { None } else {
            self.current.push(change);
            self.current.last().unwrap().as_ref()
        };
        self.reply(ask, change, claim, now)
    }

    fn consider(&self, ask: &Ask, request: &str, now: u64) -> Checked<Option<Change>, S> {
        match ask {
            Ask::Declare(ask) => self.declare(ask),
            Ask::Record(ask) => self.record(ask, now),
            Ask::Issue(ask) => self.issue(ask, now),
            Ask::Answer(ask) => self.answer(ask),
            Ask::Claim(ask) => self.claim(ask, now),
            Ask::Renew(ask) => self.renew(ask, request, now),
            Ask::Settle(ask) => self.settle(ask, now),
            Ask::Release(ask::Release { consumer, event, claim }) => {
                let row = self.delivery(event, consumer)?;
                Ok(row.is_some_and(|row| mine(&row, claim)).then(|| Change::Released {
                    consumer: consumer.clone(), event: event.clone(), claim: claim.clone(),
                }))
            }
            Ask::Retry(ask) => {
                let row = self.delivery(&ask.event, &ask.consumer)?;
                let allowed = row.is_some_and(|row| requeueable(&row, now) && (ask.leased || coverable(&row, now)));
                if allowed { self.exists(ask.note.as_deref())?; }
                Ok(allowed.then(|| Change::Requeued {
                    consumer: ask.consumer.clone(), event: ask.event.clone(), note: ask.note.clone(),
                }))
            }
            Ask::Cover(ask) => {
                let allowed = self.delivery(&ask.event, &ask.consumer)?.is_some_and(|row| coverable(&row, now));
                if allowed { self.exists(ask.note.as_deref())?; }
                Ok(allowed.then(|| Change::Covered {
                    consumer: ask.consumer.clone(), event: ask.event.clone(), note: ask.note.clone(),
                }))
            }
            Ask::Put(ask) => self.set(ask),
            Ask::Check(ask) => self.check(ask).map(|()| None),
            Ask::Pause {} | Ask::Activate {} => {
                let Meta { paused, generation, .. } = self.meta()?;
                let pause = matches!(ask, Ask::Pause {});
                let generation = generation + 1;
                Ok((pause != paused).then_some(if pause { Change::Paused { generation } } else { Change::Activated { generation } }))
            }
        }
    }

    fn declare(&self, ask: &ask::Declare) -> Checked<Option<Change>, S> {
        let kind = Kind::from(ask);
        match self.kind(&kind.kind, kind.version)? {
            Some(past) if !past.allows_like(&kind) => Err(Fault::Conflict(format!(
                "version {} of {} is declared differently already. Give the change a new version", kind.version, kind.kind,
            ))),
            Some(past) if past.says == kind.says => Ok(None),
            _ => Ok(Some(Change::Declared(kind))),
        }
    }

    /// Something that a new record refers to has to be there already.
    fn exists<'a>(&self, events: impl IntoIterator<Item = &'a str>) -> Checked<(), S> {
        for id in events {
            if self.row(&keys::known(id))?.is_none() {
                return Err(Fault::Refused(Reason::Unknown, format!("no event {id} was recorded before this")));
            }
        }
        Ok(())
    }

    /// Whether a new event says only what its kind allows, and what it is based on.
    fn allowed(&self, event: &Event, data: &Map<String, Value>) -> Checked<(), S> {
        let Event { kind, version, inputs, .. } = event;
        let refused = |why: String| Fault::Refused(Reason::Undeclared, format!("version {version} of {kind}: {why}"));
        let declared = self.kind(kind, *version)?.ok_or_else(|| refused("nobody declared it in this journal".into()))?;
        let types = declared.types().map_err(refused)?;
        let mut named: Vec<_> = here(inputs).collect();
        types.check(data, "data", &mut named).map_err(|why| Fault::Invalid(format!("{kind} {}: {why}", event.id)))?;
        if declared.role.follows() && inputs.is_empty() {
            return Err(Fault::Invalid(format!("{kind} {}: only an outside input can do without inputs of its own", event.id)));
        }
        self.exists(named)
    }

    fn record(&self, ask: &ask::Record, now: u64) -> Checked<Option<Change>, S> {
        let consumers = targets(&ask.consumers, now);
        let event = Event {
            id: ask.id.clone(), kind: ask.kind.clone(), version: ask.version, item: ask.item.clone(),
            occurred: ask.occurred.clone(), actor: ask.actor.clone(), inputs: ask.inputs.0.clone(),
            generation: ask.generation, data: Json::of(&ask.data),
        };
        let Some(known) = self.find::<Known>(&keys::known(&ask.id))? else {
            self.allowed(&event, &ask.data)?;
            return Ok(Some(Change::Recorded { event, consumers }));
        };
        if self.row(&keys::command(&ask.id))?.is_some() {
            return Err(Fault::Conflict(format!("{} is a command already", ask.id)));
        }
        same(&self.event(&known)?, &event)?;
        let mut missing = Vec::new();
        for target in consumers {
            if self.row(&keys::delivery(&ask.id, &target.name))?.is_none() { missing.push(target); }
        }
        Ok((!missing.is_empty()).then(|| Change::Added { event: ask.id.clone(), consumers: missing }))
    }

    fn issue(&self, ask: &ask::Issue, now: u64) -> Checked<Option<Change>, S> {
        let mut event = Event {
            id: ask.id.clone(), kind: ask.kind.clone(), version: ask.version, item: ask.item.clone(),
            occurred: ask.occurred.clone(), actor: ask.actor.clone(), inputs: ask.inputs.0.clone(),
            generation: None, data: Json::of(&ask.data),
        };
        if let Some(known) = self.find::<Known>(&keys::known(&ask.id))? {
            if self.row(&keys::command(&ask.id))?.is_none() {
                return Err(Fault::Conflict(format!("{} is an event already, and no command", ask.id)));
            }
            let past = self.event(&known)?;
            // Its generation was counted here, so the caller cannot know it.
            event.generation = past.generation;
            return same(&past, &event).map(|()| None);
        }
        let current = self.generation(&ask.item)?;
        if ask.expect.is_some_and(|expect| expect != current) {
            return Err(Fault::Refused(Reason::GenerationMoved, format!("{} is at generation {current}", ask.item)));
        }
        self.allowed(&event, &ask.data)?;
        event.generation = Some(current + 1);
        Ok(Some(Change::Issued { event, selected: ask.select, consumers: targets(&ask.consumers, now) }))
    }

    fn answer(&self, ask: &ask::Answer) -> Checked<Option<Change>, S> {
        let row = self.command(&ask.command)?;
        let same = self.noted(row.answer)? == ask.answer;
        if same && (row.state == COMPLETED || row.state == ask.state) { return Ok(None); }
        if row.state == COMPLETED {
            return Err(Fault::Conflict(format!("command {} already has another final answer", ask.command)));
        }
        if ask.from.as_ref().is_some_and(|from| !from.contains(&row.state)) {
            return Err(Fault::Refused(Reason::StateMoved, format!("command {} is {}", ask.command, row.state)));
        }
        self.exists(ask.answer.as_deref())?;
        Ok(Some(Change::Answered { command: ask.command.clone(), state: ask.state.clone(), answer: ask.answer.clone() }))
    }

    fn claim(&self, ask: &ask::Claim, now: u64) -> Checked<Option<Change>, S> {
        if self.meta()?.paused { return Err(Fault::Refused(Reason::Paused, "no new work until activated".into())); }
        if let Some(key) = ask.group.as_ref().filter(|key| !matches!(key.as_str(), "kind" | "item")) {
            if !self.kinds()?.iter().any(|kind| kind.keys.contains_key(key)) {
                return Err(Fault::Refused(Reason::Undeclared, format!("work is grouped by kind, by item or by a declared key, and nobody declared {key}")));
            }
        }
        let ready = |id: &str| -> Checked<bool, S> {
            Ok(self.delivery(id, &ask.consumer)?.is_some_and(|row| claimable(&row, now)))
        };
        // Walk one index in the order the events were recorded. Nothing before
        // the consumer's first open event can be due.
        let tally: Tally = self.find(&keys::tally(&ask.consumer))?.unwrap_or_default();
        let due = |prefix: String, first: u64, limit: usize| -> Checked<Vec<String>, S> {
            let mut from = prefix.clone() + &keys::number(first.saturating_sub(1));
            let mut events = Vec::new();
            while events.len() < limit {
                let Some((key, _)) = self.after(&prefix, &from)? else { break };
                let id = self.indexed(&key)?;
                if ready(&id)? { events.push(id); }
                from = key;
            }
            Ok(events)
        };
        let events = match (&ask.event, &ask.group) {
            (Some(id), _) => if ready(id)? { vec![id.clone()] } else { vec![] },
            (None, None) => due(keys::open(&ask.consumer), tally.first, ask.limit)?,
            (None, Some(name)) => {
                let first = due(keys::open(&ask.consumer), tally.first, 1)?;
                let Some(id) = first.first() else { return Ok(None) };
                let known = self.known(id)?;
                let event = self.event(&known)?;
                let kind = self.kind(&event.kind, event.version)?;
                let value = match (name.as_str(), kind) {
                    ("kind", _) => Some(event.kind),
                    ("item", _) => Some(event.item),
                    (_, Some(kind)) => kind.found_by(&event.data).map_err(Fault::Damaged)?.into_iter()
                        .find_map(|(key, value)| (key == name).then_some(value)),
                    (_, None) => None,
                };
                match value { Some(value) => due(keys::index(name, &value), known.seq, usize::MAX)?, None => first }
            }
        };
        Ok((!events.is_empty()).then(|| Change::Leased {
            consumer: ask.consumer.clone(), events, until: now + millis(ask.seconds),
        }))
    }

    /// All work that a claim took for a consumer, whoever holds it now.
    fn taken(&self, claim: &str, consumer: &str, request: &str) -> Checked<Vec<String>, S> {
        // An earlier claim in this same request has no journal entry yet.
        let saved;
        let changes = if claim == request {
            &self.current
        } else {
            let Some(Asked { entry, .. }) = self.find(&keys::asked(claim))? else { return Ok(vec![]) };
            saved = self.entry(entry)?;
            &saved.changes
        };
        Ok(changes.iter().flatten().filter_map(|change| match change {
            Change::Leased { consumer: other, events, .. } if other == consumer => Some(events),
            _ => None,
        }).flatten().cloned().collect())
    }

    fn renew(&self, ask: &ask::Renew, request: &str, now: u64) -> Checked<Option<Change>, S> {
        let mut events = Vec::new();
        let mut seen = BTreeSet::new();
        let all = if ask.events.is_empty() { &self.taken(&ask.claim, &ask.consumer, request)? } else { &ask.events };
        for id in all {
            if seen.insert(id) && self.delivery(id, &ask.consumer)?.is_some_and(|row| held(&row, &ask.claim, now)) {
                events.push(id.clone());
            }
        }
        if events.is_empty() { return Err(lost(&ask.claim)); }
        let until = now + millis(ask.seconds);
        Ok(Some(Change::Renewed { consumer: ask.consumer.clone(), events, claim: ask.claim.clone(), until }))
    }

    fn settle(&self, ask: &ask::Settle, now: u64) -> Checked<Option<Change>, S> {
        let Some(row) = self.delivery(&ask.event, &ask.consumer)? else {
            return Err(never(&ask.event, &ask.consumer));
        };
        if !held(&row, &ask.claim, now) {
            // The same words again, after a lost reply.
            let same = row.claim.as_deref() == Some(ask.claim.as_str()) && row.state == State::from(ask.outcome)
                && self.noted(row.note)? == ask.note;
            return if same { Ok(None) } else { Err(lost(&ask.claim)) };
        }
        if ask.outcome == Outcome::Done && row.under != self.meta()?.generation {
            return Err(Fault::Refused(Reason::Paused,
                format!("{} was claimed before a pause, so settle it as a retry", ask.event)));
        }
        self.exists(ask.note.as_deref())?;
        let due = if ask.outcome == Outcome::Retry { now + millis(ask.after) } else { 0 };
        Ok(Some(Change::Settled {
            consumer: ask.consumer.clone(), event: ask.event.clone(), claim: ask.claim.clone(),
            outcome: ask.outcome, due, note: ask.note.clone(),
        }))
    }

    fn check(&self, ask: &Check) -> Checked<(), S> {
        let (moved, why) = match ask {
            Check::Item { item, generation } => {
                let current = self.generation(item)?;
                ((current != *generation).then_some(Reason::GenerationMoved), format!("{item} is at generation {current}"))
            }
            Check::Name { name, generation } => {
                let current = self.named(name)?.0;
                ((current != *generation).then_some(Reason::GenerationMoved), format!("{name} is at generation {current}"))
            }
            Check::Command { command, state } => {
                let row = self.command(command)?;
                ((!state.contains(&row.state)).then_some(Reason::StateMoved), format!("command {command} is {}", row.state))
            }
            Check::Work { event, consumer, state, tries } => {
                let row = self.delivery(event, consumer)?.ok_or_else(|| never(event, consumer))?;
                let same = state.contains(&row.state) && tries.is_none_or(|tries| tries == row.tries);
                let state = format!("{:?}", row.state).to_ascii_lowercase();
                ((!same).then_some(Reason::StateMoved), format!("{event} is {state} for {consumer} at try {}", row.tries))
            }
            Check::Newer { keys, after } => {
                let mut newer = None;
                self.scan(&Filter { keys: keys.clone(), after: *after, ..Filter::default() }, |id| {
                    newer = Some(format!("event {id} was recorded since"));
                    Ok(false)
                })?;
                (newer.is_some().then_some(Reason::NewerEvent), newer.unwrap_or_default())
            }
        };
        moved.map_or(Ok(()), |reason| Err(Fault::Refused(reason, why)))
    }

    fn set(&self, ask: &ask::Put) -> Checked<Option<Change>, S> {
        let row = self.find::<Named>(&keys::named(&ask.name))?;
        let current = row.as_ref().map_or(0, |row| row.generation);
        let value = Plain::read(&ask.value).map_err(Fault::Invalid)?;
        if current == ask.expect {
            return Ok(Some(Change::Put { name: ask.name.clone(), value, generation: current + 1 }));
        }
        if let Some(row) = row.filter(|_| current == ask.expect.saturating_add(1)) {
            if self.value(row.place)? == value { return Ok(None); }
        }
        Err(Fault::Refused(Reason::GenerationMoved, format!("{} is at generation {current}", ask.name)))
    }

    /// A repeat was recorded before, so it is never refused, also if nothing is left of what it did.
    fn reply(&self, ask: &Ask, change: Option<&Change>, claim: &str, now: u64) -> Checked<Reply, S> {
        let changed = change.is_some();
        Ok(match (ask, change) {
            (Ask::Declare(ask), _) => Reply::Kind { changed, kind: ask.kind.clone(), version: ask.version },
            (Ask::Record(ask), _) => Reply::Event { changed, event: ask.id.clone(), seq: self.known(&ask.id)?.seq },
            (Ask::Issue(ask::Issue { id, .. }) | Ask::Answer(ask::Answer { command: id, .. }), _) => {
                let Command { generation, state, .. } = self.command(id)?;
                Reply::Command { changed, command: id.clone(), generation, state }
            }
            (Ask::Claim(_), Some(Change::Leased { consumer, events, .. })) => {
                let (mut until, mut work) = (None, Vec::new());
                for id in events {
                    // A repeat returns only what the claim still holds.
                    let Some(row) = self.delivery(id, consumer)?.filter(|row| held(row, claim, now)) else { continue };
                    until = until.into_iter().chain([row.until]).min();
                    let event = self.event(&self.known(id)?)?;
                    let previous = self.noted(row.note)?.map(|id| self.event(&self.known(&id)?)).transpose()?;
                    work.push(Work { seq: row.seq, event, tries: row.tries, previous });
                }
                Reply::Claim { changed, claim: claim.to_owned(), until: until.unwrap_or(0), work }
            }
            (Ask::Claim(_), _) => Reply::Claim { changed, claim: claim.to_owned(), until: 0, work: vec![] },
            (Ask::Renew(_), Some(Change::Renewed { consumer, events, claim, .. })) => {
                let (mut until, mut still) = (None, Vec::new());
                for id in events {
                    // As for a claim, whoever repeats it learns what it holds now.
                    let Some(row) = self.delivery(id, consumer)?.filter(|row| held(row, claim, now)) else { continue };
                    until = until.into_iter().chain([row.until]).min();
                    still.push(id.clone());
                }
                Reply::Renewed { changed, events: still, until: until.unwrap_or(0) }
            }
            // The generation this write made. After a repeat a later one would
            // let the caller replace a value it has not read.
            (Ask::Put(ask), _) => Reply::Named { changed, name: ask.name.clone(), generation: ask.expect + 1 },
            (Ask::Pause {} | Ask::Activate {}, _) => {
                let Meta { paused, generation, .. } = self.meta()?;
                Reply::Mode { changed, paused, generation }
            }
            _ => Reply::Changed { changed },
        })
    }
}

fn same<E>(past: &Event, event: &Event) -> Result<(), Fault<E>> {
    match past.differs(event).as_slice() {
        [] => Ok(()),
        parts => Err(Fault::Conflict(format!("{} was recorded already, with another {}", past.id, parts.join(" and ")))),
    }
}

fn never<E>(event: &str, consumer: &str) -> Fault<E> {
    Fault::Refused(Reason::Unknown, format!("{event} was never handed to {consumer}"))
}

fn lost<E>(claim: &str) -> Fault<E> {
    Fault::Refused(Reason::LeaseLost, format!("claim {claim} no longer holds this work"))
}

/// Applying what was recorded.
impl<S: Rows> Draft<S> {
    /// Apply the next entry, recorded at `at`. Discard the draft on an error.
    pub fn enter(&mut self, at: u64, entry: &Entry) -> Result<(), Fault<S::Error>> {
        let known = self.row(&keys::asked(&entry.request))?.is_some();
        if known || entry.at != settled(self.meta()?.at, entry.at) {
            return Err(Fault::Damaged(format!("the entry at {at} is out of order or repeats a request")));
        }
        for (i, change) in entry.changes.iter().enumerate() {
            let Some(change) = change else { continue };
            self.change(change, Place(at, i), &entry.request, entry.at).map_err(|fault| match fault {
                Fault::Damaged(why) => Fault::Damaged(format!("the entry at {at}: {why}")),
                other => other,
            })?;
        }
        self.put(keys::asked(&entry.request), Asked { entry: at, digest: entry.asked.clone() });
        let meta = Meta { at: entry.at, ..self.meta()? };
        self.put(keys::META.into(), meta);
        Ok(())
    }

    fn change(&mut self, change: &Change, place: Place, claim: &str, at: u64) -> Checked<(), S> {
        match change {
            Change::Declared(kind) => {
                if self.kind(&kind.kind, kind.version)?.is_some_and(|past| !past.allows_like(kind)) {
                    return Err(Fault::Damaged(format!("version {} of {} changed", kind.version, kind.kind)));
                }
                self.learned(kind);
                self.put(keys::declared(&kind.kind, kind.version), Declared { place });
                Ok(())
            }
            Change::Recorded { event, consumers } => {
                let seq = self.save(event, place)?;
                self.hand(&event.id, seq, consumers, at)
            }
            Change::Added { event, consumers } => {
                let seq = self.known(event)?.seq;
                self.hand(event, seq, consumers, at)
            }
            Change::Issued { event, selected, consumers } => {
                let generation = self.generation(&event.item)? + 1;
                if event.generation != Some(generation) { return Err(Fault::Damaged("generation out of order".into())); }
                let seq = self.save(event, place)?;
                self.put(keys::command(&event.id), Command { generation, state: RECORDED.into(), answer: 0 });
                if *selected {
                    self.put(keys::selection(&event.item), Selection { generation, command: event.id.clone() });
                }
                self.hand(&event.id, seq, consumers, at)
            }
            Change::Answered { command, state, answer } => {
                let row = self.command(command)?;
                if row.state == COMPLETED { return Err(Fault::Damaged("a final answer changed".into())); }
                let answer = self.number(answer)?;
                self.put(keys::command(command), Command { state: state.clone(), answer, ..row });
                Ok(())
            }
            Change::Leased { consumer, events, until } => {
                let Meta { paused, generation: under, .. } = self.meta()?;
                if paused || *until <= at {
                    return Err(Fault::Damaged("lease began while paused or already expired".into()));
                }
                events.iter().try_for_each(|id| self.move_to(id, consumer, |row| claimable(row, at), |row| Delivery {
                    state: State::Leased, tries: row.tries + 1, claim: Some(claim.into()), until: *until, under, ..row
                }))
            }
            Change::Renewed { consumer, events, claim, until } => events.iter().try_for_each(|id| {
                self.move_to(id, consumer, |row| held(row, claim, at), |row| Delivery { until: *until, ..row })
            }),
            Change::Settled { consumer, event, claim, outcome, due, note } => {
                let note = self.number(note)?;
                let generation = if *outcome == Outcome::Done { Some(self.meta()?.generation) } else { None };
                let allowed = |row: &Delivery| held(row, claim, at) && generation.is_none_or(|g| row.under == g);
                self.move_to(event, consumer, allowed, |row| Delivery {
                    state: State::from(*outcome), due: *due, note, ..row
                })
            }
            Change::Released { consumer, event, claim } => {
                self.move_to(event, consumer, |row| mine(row, claim), |row| Delivery {
                    state: State::Pending, due: 0, tries: row.tries.saturating_sub(1), claim: None, ..row
                })
            }
            Change::Requeued { consumer, event, note } => {
                let new = self.number(note)?;
                self.move_to(event, consumer, |row| requeueable(row, at), |row| Delivery {
                    state: State::Pending, due: 0, claim: None, note: if new > 0 { new } else { row.note }, ..row
                })
            }
            Change::Covered { consumer, event, note } => {
                let note = self.number(note)?;
                self.move_to(event, consumer, |row| coverable(row, at), |row| Delivery { state: State::Done, due: 0, note, ..row })
            }
            Change::Put { name, generation, .. } => {
                let row = self.find::<Named>(&keys::named(name))?;
                if row.map_or(0, |row| row.generation) + 1 != *generation {
                    return Err(Fault::Damaged("generation out of order".into()));
                }
                self.put(keys::named(name), Named { generation: *generation, place });
                Ok(())
            }
            Change::Paused { generation } | Change::Activated { generation } => {
                let paused = matches!(change, Change::Paused { .. });
                let meta = self.meta()?;
                if meta.paused == paused || meta.generation + 1 != *generation {
                    return Err(Fault::Damaged("mode out of order".into()));
                }
                self.put(keys::META.into(), Meta { paused, generation: *generation, ..meta });
                Ok(())
            }
        }
    }

    fn save(&mut self, event: &Event, place: Place) -> Checked<u64, S> {
        if self.row(&keys::known(&event.id))?.is_some() {
            return Err(Fault::Damaged(format!("event {} was recorded twice", event.id)));
        }
        let Some(kind) = self.kind(&event.kind, event.version)? else {
            return Err(Fault::Damaged(format!("event {} is of an undeclared kind", event.id)));
        };
        let missing = here(&event.inputs).map(|id| self.row(&keys::known(id))).collect::<Result<Vec<_>, _>>()?.contains(&None);
        if missing || (event.inputs.is_empty() && kind.role.follows()) {
            return Err(Fault::Damaged(format!("event {} is based on nothing that was recorded", event.id)));
        }
        let mut meta = self.meta()?;
        meta.events += 1;
        let seq = meta.events;
        self.put(keys::META.into(), meta);
        let own = kind.found_by(&event.data).map_err(Fault::Damaged)?;
        let indexes = [keys::index("kind", &event.kind), keys::index("item", &event.item)].into_iter()
            .chain(event.actor.id.iter().map(|id| keys::index("actor", id))).chain(own.iter().map(|(name, value)| keys::index(name, value))).chain(event.inputs.iter().map(keys::input));
        for index in indexes { self.rows.insert(index + &keys::number(seq), Some(Row::Mark)); }
        self.rows.insert(keys::seq(seq), Some(Row::Id(event.id.clone())));
        self.put(keys::known(&event.id), Known { seq, place });
        if kind.latest {
            let generation = event.generation.unwrap_or(0);
            let shown = self.find::<Latest>(&keys::latest(&event.item))?;
            if shown.is_none_or(|row| row.generation <= generation) {
                self.put(keys::latest(&event.item), Latest { seq, generation, event: event.id.clone() });
            }
        }
        Ok(seq)
    }

    fn hand(&mut self, id: &str, seq: u64, consumers: &[Target], at: u64) -> Checked<(), S> {
        for Target { name, due } in consumers {
            let key = keys::delivery(id, name);
            if self.row(&key)?.is_some() { return Err(Fault::Damaged(format!("{id} was handed to {name} twice"))); }
            self.put(key, Delivery {
                seq, state: State::Pending, tries: 0, created: at, due: *due, claim: None, until: 0, under: 0, note: 0,
            });
            self.rows.insert(keys::every(name) + &keys::number(seq), Some(Row::Mark));
            self.rows.insert(keys::open(name) + &keys::number(seq), Some(Row::Mark));
            let Tally { open, first, last } = self.find(&keys::tally(name))?.unwrap_or_default();
            let first = if open == 0 { seq } else { first.min(seq) };
            self.put(keys::tally(name), Tally { open: open + 1, first, last: last.max(seq) });
        }
        Ok(())
    }

    fn move_to(
        &mut self, id: &str, consumer: &str, allowed: impl Fn(&Delivery) -> bool, edit: impl FnOnce(Delivery) -> Delivery,
    ) -> Checked<(), S> {
        let Some(row) = self.delivery(id, consumer)?.filter(allowed) else {
            return Err(Fault::Damaged(format!("impossible change to {id} for {consumer}")));
        };
        let row = edit(row);
        if row.state == State::Done {
            let prefix = keys::open(consumer);
            let key = prefix.clone() + &keys::number(row.seq);
            self.remove(key.clone());
            let mut tally: Tally = self.find(&keys::tally(consumer))?.unwrap_or_default();
            tally.open = tally.open.saturating_sub(1);
            if tally.first == row.seq {
                tally.first = self.after(&prefix, &key)?.and_then(|(key, _)| keys::trailing(&key)).unwrap_or(0);
            }
            self.put(keys::tally(consumer), tally);
        }
        self.put(keys::delivery(id, consumer), row);
        Ok(())
    }
}
