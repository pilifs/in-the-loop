//! Questions about the present. All read the same rows the rules do.
use crate::{
    facts::BUILT_IN,
    model::{Actor, Call, Event, Kind, Plain},
    request::name,
    rows::{keys, Command, Declared, Delivery, Draft, Known, Latest, Meta, Named, Row, Rows, Selection, State, Tally},
    rules::{Fault, Reason},
    Json,
};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

type Checked<T, S> = Result<T, Fault<<S as Rows>::Error>>;

/// How far a consumer has come, in the order events were recorded.
#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Progress {
    pub consumer: String,
    pub outstanding: u64,
    /// The newest event handed to it.
    pub observed_through: Option<String>,
    /// The oldest event it has not finished.
    pub next_outstanding: Option<String>,
    /// The newest event before which nothing is left.
    pub settled_through: Option<String>,
}

/// One consumer's side of an event.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Handed {
    pub consumer: String,
    pub state: State,
    #[serde(rename = "try")]
    pub tries: u64,
    pub created: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub due: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub claim: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub until: Option<u64>,
    /// The event that says what came of it.
    pub note: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Answered { pub state: String, pub generation: u64, pub selected: bool, pub answer: Option<String> }

/// The request that recorded an event. Its time is not when the event happened.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Recorded {
    pub at: u64,
    pub request: String,
    pub by: Actor,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub code: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub call: Option<Call>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub itl: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Shown {
    pub seq: u64,
    pub event: Event,
    pub recorded: Recorded,
    /// Only for a command.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub command: Option<Answered>,
    pub consumers: Vec<Handed>,
}

/// What is current for an item. Generation zero means no command was selected.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Item { pub item: String, pub generation: u64, pub command: Option<Shown>, pub latest: Option<Shown> }

/// Which events to list, in recorded order. Every condition given must hold.
#[derive(Clone, Debug, Deserialize)]
#[serde(default, rename_all = "camelCase", deny_unknown_fields)]
pub struct Filter {
    /// Only events handed to it, and only its side of them.
    pub consumer: Option<String>,
    /// Only what that consumer has not done yet.
    pub open: bool,
    /// That consumer's work is in one of these states.
    pub state: Vec<State>,
    /// Only commands, in one of these states.
    pub command_state: Vec<String>,
    pub keys: BTreeMap<String, String>,
    /// The last event first.
    pub newest: bool,
    /// False leaves out what the events say, and keeps everything about them.
    pub data: bool,
    /// Go on after the event with this number, in either order.
    pub after: u64,
    pub limit: usize,
}

/// As many as one page has unless somebody asks for more.
const PAGE: usize = 50;

impl Default for Filter {
    fn default() -> Self {
        Self {
            consumer: None, open: false, state: vec![], command_state: vec![], keys: BTreeMap::new(), newest: false, data: true, after: 0, limit: PAGE,
        }
    }
}

/// Which items to list by name, among those with a selected command or a latest event.
#[derive(Clone, Debug, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Names { pub prefix: String, pub data: bool, pub after: String, pub limit: usize }

impl Default for Names {
    fn default() -> Self { Self { prefix: String::new(), data: true, after: String::new(), limit: PAGE } }
}

/// Something to know about the present. Those asked together are about one moment.
#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub enum Question {
    /// An event by its ID.
    Show(String),
    Item(String),
    /// A named value.
    Value(String),
    List(Filter),
    Items(Names),
    Status {},
}

#[derive(Clone, Debug, Serialize)]
#[serde(untagged)]
pub enum Told {
    /// None if there is no such event.
    Event(Option<Box<Shown>>),
    Item(Box<Item>),
    /// Generation zero means that it was never set.
    Value { name: String, generation: u64, value: Plain },
    /// `after` is there if more may follow.
    Events { events: Vec<Shown>, after: Option<u64> },
    Items { items: Vec<Item>, after: Option<String> },
    Status { events: u64, paused: bool, generation: u64, consumers: Vec<Progress> },
}

impl<S: Rows> Draft<S> {
    pub fn tell(&self, question: &Question) -> Checked<Told, S> {
        Ok(match question {
            Question::Show(id) => Told::Event(self.show(id)?.map(Box::new)),
            Question::Item(item) => Told::Item(self.item(item)?.into()),
            Question::Value(name) => {
                let (generation, value) = self.named(name)?;
                Told::Value { name: name.clone(), generation, value }
            }
            Question::List(filter) => {
                let events = self.list(filter)?;
                let after = events.last().filter(|_| events.len() == filter.limit).map(|event| event.seq);
                Told::Events { events, after }
            }
            Question::Items(names) => {
                let items = self.items(names)?;
                let after = items.last().filter(|_| items.len() == names.limit).map(|item| item.item.clone());
                Told::Items { items, after }
            }
            Question::Status {} => {
                let Meta { events, paused, generation, .. } = self.meta()?;
                let consumers = self.consumers()?.iter().map(|name| self.progress(name)).collect::<Result<_, _>>()?;
                Told::Status { events, paused, generation, consumers }
            }
        })
    }

    /// Every consumer that was ever handed an event.
    pub fn consumers(&self) -> Checked<Vec<String>, S> {
        let prefix = keys::tally("");
        let (mut from, mut names) = (prefix.clone(), Vec::new());
        while let Some((key, _)) = self.after(&prefix, &from)? {
            names.push(key[prefix.len()..].to_owned());
            from = key;
        }
        Ok(names)
    }

    pub fn progress(&self, consumer: &str) -> Checked<Progress, S> {
        let Tally { open: outstanding, first, last } = self.find(&keys::tally(consumer))?.unwrap_or_default();
        let every = keys::every(consumer);
        // Everything before the first open event is done, so its neighbor is too.
        let upto = if first > 0 { format!("{every}{}", keys::number(first)) } else { keys::end(&every) };
        let settled = self.before(&every, &upto)?.map(|(key, _)| key);
        let id = |seq: u64| (seq > 0).then(|| self.indexed(&keys::seq(seq))).transpose();
        Ok(Progress {
            consumer: consumer.to_owned(), outstanding, observed_through: id(last)?, next_outstanding: id(first)?,
            settled_through: settled.map(|key| self.indexed(&key)).transpose()?,
        })
    }

    fn handed(&self, consumer: &str, row: Delivery) -> Checked<Handed, S> {
        let leased = row.state == State::Leased;
        Ok(Handed {
            consumer: consumer.to_owned(), state: row.state, tries: row.tries, created: row.created,
            due: (row.due > 0).then_some(row.due), claim: row.claim.filter(|_| leased),
            until: leased.then_some(row.until), note: self.noted(row.note)?,
        })
    }

    pub fn show(&self, id: &str) -> Checked<Option<Shown>, S> { self.shown(id, &Filter::default()) }

    /// An event with all its consumers, or with one.
    fn shown(&self, id: &str, filter: &Filter) -> Checked<Option<Shown>, S> {
        // Retain matching rows for the answer. Read the entry only after filtering.
        let only = if let Some(consumer) = &filter.consumer {
            let Some(row) = self.delivery(id, consumer)? else { return Ok(None) };
            if !filter.state.is_empty() && !filter.state.contains(&row.state) { return Ok(None); }
            Some((consumer, row))
        } else { None };
        let Some(known) = self.find::<Known>(&keys::known(id))? else { return Ok(None) };
        let command = self.find::<Command>(&keys::command(id))?;
        if !filter.command_state.is_empty() && !command.as_ref().is_some_and(|row| filter.command_state.contains(&row.state)) {
            return Ok(None);
        }
        let mut event = self.event(&known)?;
        if !filter.data { event.data = Json::nothing(); }
        let entry = self.entry(known.place.0)?;
        let recorded = Recorded {
            at: entry.at, request: entry.request.clone(), by: entry.by.clone(), code: entry.code.clone(), call: entry.call.clone(), itl: entry.itl.clone(),
        };
        let command = match command {
            Some(row) => Some(Answered {
                selected: self.find::<Selection>(&keys::selection(&event.item))?.is_some_and(|row| row.command == id),
                state: row.state, generation: row.generation, answer: self.noted(row.answer)?,
            }),
            None => None,
        };
        let mut consumers = Vec::new();
        if let Some((consumer, row)) = only {
            consumers.push(self.handed(consumer, row)?);
        } else {
            let prefix = keys::deliveries(id);
            let mut from = prefix.clone();
            while let Some((key, row)) = self.after(&prefix, &from)? {
                let consumer = &key[prefix.len()..];
                let row = Delivery::try_from(row).map_err(|_| Fault::Damaged(format!("unexpected row at {key:?}")))?;
                consumers.push(self.handed(consumer, row)?);
                from = key;
            }
        }
        Ok(Some(Shown { seq: known.seq, event, recorded, command, consumers }))
    }

    pub fn item(&self, item: &str) -> Checked<Item, S> { self.current(item, true) }

    fn current(&self, item: &str, data: bool) -> Checked<Item, S> {
        let selection = self.find::<Selection>(&keys::selection(item))?;
        let latest = self.find::<Latest>(&keys::latest(item))?;
        let filter = Filter { data, ..Filter::default() };
        let show = |id: Option<String>| id.map(|id| self.shown(&id, &filter)).transpose().map(Option::flatten);
        Ok(Item {
            item: item.to_owned(), generation: selection.as_ref().map_or(0, |row| row.generation),
            command: show(selection.map(|row| row.command))?, latest: show(latest.map(|row| row.event))?,
        })
    }

    pub fn items(&self, Names { prefix, data, after, limit }: &Names) -> Checked<Vec<Item>, S> {
        let (prefix, mut from, mut found) = (prefix.as_str(), after.clone(), Vec::new());
        while found.len() < *limit {
            let mut next: Option<String> = None;
            for row in [keys::selection(""), keys::latest("")] {
                // Start at the prefix itself, which may be a whole name.
                let here = format!("{row}{prefix}");
                let first = if from.as_str() < prefix { self.row(&here)?.map(|_| here.clone()) } else { None };
                let key = match first { Some(key) => Some(key), None => self.after(&here, &format!("{row}{}", from.as_str().max(prefix)))?.map(|(key, _)| key) };
                let name = key.map(|key| key[row.len()..].to_owned());
                next = [next, name].into_iter().flatten().min();
            }
            let Some(name) = next else { break };
            found.push(self.current(&name, *data)?);
            from = name;
        }
        Ok(found)
    }

    /// The ID of everybody who did something, each once.
    pub fn actors(&self) -> Checked<Vec<String>, S> {
        let prefix = "k\tactor\t";
        let (mut from, mut ids) = (prefix.to_owned(), Vec::new());
        while let Some((key, _)) = self.after(prefix, &from)? {
            let (id, _) = key[prefix.len()..].split_once('\t').ok_or_else(|| Fault::Damaged(format!("unexpected row at {key:?}")))?;
            from = keys::end(&keys::index("actor", id));
            ids.push(id.to_owned());
        }
        Ok(ids)
    }

    /// How many events were recorded.
    pub fn count(&self) -> Checked<u64, S> { self.meta().map(|meta| meta.events) }

    /// A named value and its generation. Generation zero means it was never set.
    pub fn named(&self, name: &str) -> Checked<(u64, Plain), S> {
        let Some(row) = self.find::<Named>(&keys::named(name))? else { return Ok((0, Plain::Nothing)) };
        Ok((row.generation, self.value(row.place)?))
    }

    /// Every declared version of every kind, by name and version.
    pub fn kinds(&self) -> Checked<Vec<Kind>, S> {
        let prefix = "t\t";
        let (mut from, mut kinds) = (prefix.to_owned(), Vec::new());
        while let Some((key, row)) = self.after(prefix, &from)? {
            let damaged = || Fault::Damaged(format!("unexpected row at {key:?}"));
            Declared::try_from(row).map_err(|_| damaged())?;
            let (name, version) = key[prefix.len()..].rsplit_once('\t').ok_or_else(damaged)?;
            let version = u32::from_str_radix(version, 16).map_err(|_| damaged())?;
            kinds.push(Kind::clone(&*self.kind(name, version)?.ok_or_else(damaged)?));
            from = key;
        }
        Ok(kinds)
    }

    /// Nothing is ever found by a misspelled name, or by a value that no event
    /// can have. Say so, before somebody takes that for an answer.
    fn findable(&self, keys: &BTreeMap<String, String>) -> Checked<(), S> {
        for (key, value) in keys {
            name("a key", key).map_err(Fault::Invalid)?;
            // The built-in keys all hold names. Declared keys follow their
            // own type, which may for example allow a longer Unicode path.
            if BUILT_IN.contains(&key.as_str()) { name("the value of a key", value).map_err(Fault::Invalid)?; }
        }
        if keys.keys().all(|key| BUILT_IN.contains(&key.as_str()) && key != "kind") { return Ok(()); }
        let undeclared = |what: String| Err(Fault::Refused(Reason::Undeclared, format!("nobody declared {what} in this journal")));
        let (mut kinds, only) = (self.kinds()?, keys.get("kind"));
        kinds.retain(|kind| only.is_none_or(|only| kind.kind == *only));
        if let (Some(only), []) = (only, kinds.as_slice()) { return undeclared(format!("a kind {only}")); }
        for (key, value) in keys.iter().filter(|(key, _)| !BUILT_IN.contains(&key.as_str())) {
            let found: Vec<_> = kinds.iter().filter_map(|kind| kind.finds(key, value)).collect();
            if found.is_empty() { return undeclared(only.map_or(format!("a key {key}"), |only| format!("a key {key} for {only}"))); }
            if !found.iter().any(Result::is_ok) { found.into_iter().next().unwrap_or(Ok(())).map_err(Fault::Invalid)?; }
        }
        Ok(())
    }

    pub fn list(&self, filter: &Filter) -> Checked<Vec<Shown>, S> {
        if (filter.open || !filter.state.is_empty()) && filter.consumer.is_none() {
            return Err(Fault::Invalid("open and state are about one consumer's work, so name the consumer".into()));
        }
        let mut found = Vec::new();
        if filter.limit > 0 {
            self.scan(filter, |id| {
                found.extend(self.shown(id, filter)?);
                Ok(found.len() < filter.limit)
            })?;
        }
        Ok(found)
    }

    /// Visit the events that a filter's keys and consumer find, for as long as `visit` wants more.
    /// It reads only rows, so it also finds an event of the request being decided.
    pub(crate) fn scan(&self, filter: &Filter, mut visit: impl FnMut(&str) -> Checked<bool, S>) -> Checked<(), S> {
        self.findable(&filter.keys)?;
        let last = self.count()?;
        if filter.after > last {
            return Err(Fault::Refused(Reason::Unknown, format!("no event has the number {}, and the last one has {last}", filter.after)));
        }
        // Walk the narrowest index that applies and test the rest by lookup.
        let mut keys = filter.keys.iter();
        let open = filter.open || (!filter.state.is_empty() && !filter.state.contains(&State::Done));
        let prefix = match &filter.consumer {
            Some(consumer) if open => keys::open(consumer),
            consumer => match (keys.next(), consumer) {
                (Some((name, value)), _) => keys::index(name, value),
                (None, Some(consumer)) => keys::every(consumer),
                (None, None) => keys::seq(0)[..2].to_owned(),
            },
        };
        let mut from = if filter.newest && filter.after == 0 { keys::end(&prefix) } else { format!("{prefix}{}", keys::number(filter.after)) };
        'scan: loop {
            let next = if filter.newest { self.before(&prefix, &from)? } else { self.after(&prefix, &from)? };
            let Some((key, row)) = next else { return Ok(()) };
            from = key;
            // Secondary indexes all end in the same event number. The range
            // scan already matched its own key, if it started from one.
            for (name, value) in keys.clone() {
                let seq = &from[prefix.len()..];
                if self.row(&(keys::index(name, value) + seq))?.is_none() { continue 'scan; }
            }
            let id = match row {
                Row::Id(id) => id,
                Row::Mark => self.indexed(&from)?,
                _ => return Err(Fault::Damaged(format!("unexpected row at {from:?}"))),
            };
            if !visit(&id)? { return Ok(()); }
        }
    }
}
