//! Questions about the present. All read the same rows the rules do.
use crate::{
    model::Event,
    rows::{keys, Command, Delivery, Draft, Known, Latest, Named, Row, Rows, Selection, State, Tally},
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
    #[serde(skip_serializing_if = "Option::is_none")]
    pub command: Option<Answered>,
    pub consumers: Vec<Handed>,
}

/// What is current for an item. Generation zero means no command was selected.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Item { pub item: String, pub generation: u64, pub command: Option<String>, pub latest: Option<String> }

/// Events in recorded order. Every condition given must hold.
#[derive(Clone, Debug, Default)]
pub struct Filter {
    pub consumer: Option<String>,
    /// Only with a consumer.
    pub state: Option<State>,
    pub keys: BTreeMap<String, String>,
    /// Start after this event number.
    pub after: u64,
    pub limit: usize,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Listed {
    pub seq: u64,
    pub event: Event,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub work: Option<Handed>,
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
        let Tally { open: outstanding, last } = self.find(&keys::tally(consumer))?.unwrap_or_default();
        let (every, open) = (keys::every(consumer), keys::open(consumer));
        let next = self.after(&open, &open)?.map(|(key, _)| key);
        // Everything before the first open event is done, so its neighbor is too.
        let upto = match next.as_deref().and_then(keys::trailing) {
            Some(seq) => format!("{every}{}", keys::number(seq)),
            None => keys::end(&every),
        };
        let settled = self.before(&every, &upto)?.map(|(key, _)| key);
        let id = |key: Option<String>| key.map(|key| self.indexed(&key)).transpose();
        Ok(Progress {
            consumer: consumer.to_owned(), outstanding,
            observed_through: id((last > 0).then(|| format!("{every}{}", keys::number(last))))?,
            next_outstanding: id(next)?, settled_through: id(settled)?,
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

    pub fn show(&self, id: &str) -> Checked<Option<Shown>, S> {
        let Some(known) = self.find::<Known>(&keys::known(id))? else { return Ok(None) };
        let event = self.event(&known)?;
        let command = match self.find::<Command>(&keys::command(id))? {
            Some(row) => Some(Answered {
                selected: self.current(&event.item)?.command.as_deref() == Some(id),
                state: row.state, generation: row.generation, answer: self.text(row.said)?,
            }),
            None => None,
        };
        let prefix = keys::deliveries(id);
        let (mut from, mut consumers) = (prefix.clone(), Vec::new());
        while let Some((key, row)) = self.after(&prefix, &from)? {
            let consumer = &key[prefix.len()..];
            let row = Delivery::try_from(row).map_err(|_| Fault::Damaged(format!("unexpected row at {key:?}")))?;
            consumers.push(self.handed(consumer, row)?);
            from = key;
        }
        Ok(Some(Shown { seq: known.seq, event, command, consumers }))
    }

    pub fn current(&self, item: &str) -> Checked<Item, S> {
        let selection = self.find::<Selection>(&keys::selection(item))?;
        let latest = self.find::<Latest>(&keys::latest(item))?;
        Ok(Item {
            item: item.to_owned(), generation: selection.as_ref().map_or(0, |row| row.generation),
            command: selection.map(|row| row.command), latest: latest.map(|row| row.event),
        })
    }

    /// A named value and its generation. Generation zero means it was never set.
    pub fn named(&self, name: &str) -> Checked<(u64, Option<Json>), S> {
        let Some(row) = self.find::<Named>(&keys::named(name))? else { return Ok((0, None)) };
        Ok((row.generation, self.text(Some(row.place))?))
    }

    pub fn list(&self, filter: &Filter) -> Checked<Vec<Listed>, S> {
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
        'scan: while found.len() < filter.limit {
            let Some((key, row)) = self.after(&prefix, &from)? else { break };
            let id = match row {
                Row::Id(id) => id,
                Row::Mark => self.indexed(&key)?,
                _ => return Err(Fault::Damaged(format!("unexpected row at {key:?}"))),
            };
            from = key;
            let known = self.known(&id)?;
            // The scan already matched its index. Reject other keys before reading work details.
            for (name, value) in keys.clone() {
                if self.row(&(keys::index(name, value) + &keys::number(known.seq)))?.is_none() {
                    continue 'scan;
                }
            }
            let work = match &filter.consumer {
                Some(consumer) => {
                    let row = self.delivery(&id, consumer)?.filter(|row| filter.state.is_none_or(|state| row.state == state));
                    let Some(row) = row else { continue };
                    Some(self.handed(consumer, row)?)
                }
                None => None,
            };
            found.push(Listed { seq: known.seq, event: self.event(&known)?, work });
        }
        Ok(found)
    }
}
