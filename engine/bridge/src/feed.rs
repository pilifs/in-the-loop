//! A live signer stages the exact proposed link before persistence.
//! Replay of an authenticated record takes both steps under one lock.
use crate::digest;
use itl_engine::{exchange::{Input, Plan}, journal::{Feed, Link, Recovered}, Event};
use std::sync::Mutex;

type Stream = Recovered<Plan, Feed<Plan>>;
type Position = (u64, String, String);

#[derive(serde::Deserialize)]
pub enum Command {
    Stage(Position, Input),
    Confirm(Position),
    Replay(Position, Input),
}

pub struct Exchange(Mutex<Stream>);

fn link((offset, previous, record): Position) -> Option<Link> {
    Some(Link { offset, previous: digest(&previous)?, digest: digest(&record)? })
}

impl Exchange {
    pub fn new(plan: Plan, registration: &str) -> Option<Self> {
        if plan.attempts == 0 || plan.rounds == 0 {
            return None;
        }
        let feed = Feed::open(plan, 1, digest(registration)?).ok()?;
        Some(Self(Mutex::new(feed)))
    }

    pub fn apply(&self, command: Command) -> Option<Vec<u8>> {
        let mut feed = self.0.lock().ok()?;
        let stage_only = matches!(command, Command::Stage(..));
        let link = match command {
            Command::Confirm(position) => link(position)?,
            Command::Stage(position, input) | Command::Replay(position, input) => {
                let link = link(position)?;
                let mut refused = None;
                let result = feed.stage(link, Event { run: 0, input }, |decision| {
                    refused = decision.err();
                    refused.is_none()
                });
                if let Some(error) = refused {
                    return serde_json::to_vec(&(Err::<(), _>(error), ())).ok();
                }
                result.ok()?;
                if stage_only {
                    return serde_json::to_vec(&(Ok::<_, ()>(()), ())).ok();
                }
                link
            }
        };
        let decision = feed.confirm(link).ok()?;
        let pending = feed.requests(0).next().map(|(key, request)| {
            (key.batch, key.offset, key.ordinal, itl_engine::digest_hex(request.subject))
        });
        serde_json::to_vec(&(decision, pending)).ok()
    }
}

// One call per maximal history, independent of the number of earlier
// cuts. The host supplies only commitments from the authenticated replay.
use itl_engine::journal::copies::{Cut, Plan as Reconciliation};

pub type Cuts = Vec<(u64, String)>;
pub struct Copies(Mutex<Option<Reconciliation>>);

fn cuts(rows: Cuts) -> Option<Vec<Cut>> {
    rows.into_iter().map(|(bytes, pin)| Some(Cut { bytes, sha256: digest(&pin)? })).collect()
}

impl Copies {
    pub fn new(rows: Cuts) -> Option<Self> {
        Some(Self(Mutex::new(Some(Reconciliation::new(cuts(rows)?).ok()?))))
    }

    pub fn advance(&self, path: Option<(usize, Cuts)>) -> Option<Vec<u8>> {
        let mut slot = self.0.lock().ok()?;
        let plan = slot.as_mut()?;
        if let Some((copy, rows)) = path {
            if let Err(reason) = plan.accept(copy, &cuts(rows)?) {
                return serde_json::to_vec(&reason).ok();
            }
        }
        if let Some(copy) = plan.next_copy() {
            return Some(copy.to_string().into_bytes());
        }
        serde_json::to_vec(&slot.take()?.finish().ok()?).ok()
    }
}
