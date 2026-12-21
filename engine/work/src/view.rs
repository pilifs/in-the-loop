//! Questions about the present. All read the same rows the rules do.
use crate::{
    model::Event,
    rows::{keys, Command, Delivery, Draft, Known, Latest, Named, Rows, Selection, State, Tally},
    rules::Fault,
    Json,
};
use serde::Serialize;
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
    pub detail: Option<Json>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Answered { pub state: String, pub generation: u64, pub selected: bool, pub answer: Option<Json> }

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Shown {
    pub seq: u64,
    pub event: Event,
    /// Only for a command.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub command: Option<Answered>,
    pub consumers: Vec<Handed>,
}

/// What is current for an item. Generation zero means no command was selected.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Item { pub item: String, pub generation: u64, pub command: Option<Shown>, pub latest: Option<Shown> }

/// Which events to list, in recorded order. Every condition given must hold.
#[derive(Clone, Debug, Default)]
pub struct Filter {
    /// Only events handed to it, and only its side of them.
    pub consumer: Option<String>,
    /// The state of that consumer's work. Only with a consumer.
    pub state: Option<State>,
    /// Only commands, in one of these states.
    pub commands: Vec<String>,
    pub keys: BTreeMap<String, String>,
    /// Start after this event number.
    pub after: u64,
    pub limit: usize,
}

impl<S: Rows> Draft<S> {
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
            until: leased.then_some(row.until), detail: self.text(row.said)?,
        })
    }

    pub fn show(&self, id: &str) -> Checked<Option<Shown>, S> { self.shown(id, None) }

    /// An event with all its consumers, or with one.
    fn shown(&self, id: &str, only: Option<&str>) -> Checked<Option<Shown>, S> {
        let Some(known) = self.find::<Known>(&keys::known(id))? else { return Ok(None) };
        let event = self.event(&known)?;
        let command = match self.find::<Command>(&keys::command(id))? {
            Some(row) => Some(Answered {
                selected: self.find::<Selection>(&keys::selection(&event.item))?.is_some_and(|row| row.command == id),
                state: row.state, generation: row.generation, answer: self.text(row.said)?,
            }),
            None => None,
        };
        let prefix = keys::deliveries(id);
        let mut consumers = Vec::new();
        if let Some(consumer) = only {
            if let Some(row) = self.delivery(id, consumer)? { consumers.push(self.handed(consumer, row)?); }
        } else {
            let mut from = prefix.clone();
            while let Some((key, _)) = self.after(&prefix, &from)? {
                let consumer = &key[prefix.len()..];
                if let Some(row) = self.delivery(id, consumer)? { consumers.push(self.handed(consumer, row)?); }
                from = key;
            }
        }
        Ok(Some(Shown { seq: known.seq, event, command, consumers }))
    }

    pub fn item(&self, item: &str) -> Checked<Item, S> {
        let selection = self.find::<Selection>(&keys::selection(item))?;
        let latest = self.find::<Latest>(&keys::latest(item))?;
        let show = |id: Option<String>| id.map(|id| self.show(&id)).transpose().map(Option::flatten);
        Ok(Item {
            item: item.to_owned(), generation: selection.as_ref().map_or(0, |row| row.generation),
            command: show(selection.map(|row| row.command))?, latest: show(latest.map(|row| row.event))?,
        })
    }

    /// Items by name, among those with a selected command or a latest event.
    pub fn items(&self, prefix: &str, after: &str, limit: usize) -> Checked<Vec<Item>, S> {
        let (mut from, mut found) = (after.to_owned(), Vec::new());
        while found.len() < limit {
            let mut next: Option<String> = None;
            for row in [keys::selection(""), keys::latest("")] {
                // Start at the prefix itself, which may be a whole name.
                let here = format!("{row}{prefix}");
                let first = if from.is_empty() { self.row(&here)?.map(|_| here.clone()) } else { None };
                let key = match first { Some(key) => Some(key), None => self.after(&here, &format!("{row}{}", from.as_str().max(prefix)))?.map(|(key, _)| key) };
                let name = key.map(|key| key[row.len()..].to_owned());
                next = [next, name].into_iter().flatten().min();
            }
            let Some(name) = next else { break };
            found.push(self.item(&name)?);
            from = name;
        }
        Ok(found)
    }

    /// Whether new work is stopped, and how often that changed.
    pub fn mode(&self) -> Checked<(bool, u64), S> { self.meta().map(|meta| (meta.paused, meta.generation)) }

    /// How many events were recorded.
    pub fn count(&self) -> Checked<u64, S> { self.meta().map(|meta| meta.events) }

    /// A named value and its generation. Generation zero means it was never set.
    pub fn named(&self, name: &str) -> Checked<(u64, Option<Json>), S> {
        let Some(row) = self.find::<Named>(&keys::named(name))? else { return Ok((0, None)) };
        Ok((row.generation, self.text(Some(row.place))?))
    }

    pub fn list(&self, filter: &Filter) -> Checked<Vec<Shown>, S> {
        // Walk the narrowest index that applies and test the rest by lookup.
        let mut keys = filter.keys.iter();
        let prefix = match (&filter.consumer, filter.state) {
            (Some(consumer), Some(state)) if state != State::Done => keys::open(consumer),
            _ => match (keys.next(), &filter.consumer) {
                (Some((name, value)), _) => keys::index(name, value),
                (None, Some(consumer)) => keys::every(consumer),
                (None, None) => keys::seq(0)[..2].to_owned(),
            },
        };
        let mut from = format!("{prefix}{}", keys::number(filter.after));
        let mut found = Vec::new();
        while found.len() < filter.limit {
            let Some((key, _)) = self.after(&prefix, &from)? else { break };
            let id = self.indexed(&key)?;
            from = key;
            if self.fits(&id, filter)? { found.extend(self.shown(&id, filter.consumer.as_deref())?); }
        }
        Ok(found)
    }

    fn fits(&self, id: &str, filter: &Filter) -> Checked<bool, S> {
        if let Some(consumer) = &filter.consumer {
            let row = self.delivery(id, consumer)?;
            if !row.is_some_and(|row| filter.state.is_none_or(|state| row.state == state)) { return Ok(false); }
        }
        if !filter.commands.is_empty() {
            let row = self.find::<Command>(&keys::command(id))?;
            if !row.is_some_and(|row| filter.commands.contains(&row.state)) { return Ok(false); }
        }
        let seq = keys::number(self.known(id)?.seq);
        for (name, value) in &filter.keys {
            if self.row(&(keys::index(name, value) + &seq))?.is_none() { return Ok(false); }
        }
        Ok(true)
    }
}
