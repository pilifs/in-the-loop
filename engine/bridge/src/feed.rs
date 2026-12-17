//! Signed records are checked or synced by the host before their links
//! enter here. Keep ordering, the active attempt and effect IDs together.
use crate::digest;
use itl_engine::{exchange::{Input, Plan}, journal::{Feed, Link, Recovered}, Event};
use std::sync::Mutex;

type Stream = Recovered<Plan, Feed<Plan>>;

pub struct Exchange(Mutex<Option<Stream>>);

impl Exchange {
    pub fn new(plan: Plan, registration: &str) -> Option<Self> {
        if plan.attempts == 0 || plan.rounds == 0 {
            return None;
        }
        let feed = Feed::open(plan, 1, digest(registration)?).ok()?;
        Some(Self(Mutex::new(Some(feed))))
    }

    pub fn accept(&self, (offset, previous, record): (u64, String, String), input: Input) -> Option<Vec<u8>> {
        let mut cursor = self.0.lock().ok()?;
        let link = Link { offset, previous: digest(&previous)?, digest: digest(&record)? };
        let (feed, decision) = cursor.take()?.accept(link, Event { run: 0, input }).ok()?;
        let bytes = {
            let pending = feed.requests(0).next().map(|(key, request)| {
                (key.batch, key.offset, key.ordinal, itl_engine::digest_hex(request.subject))
            });
            serde_json::to_vec(&(decision, pending)).ok()?
        };
        *cursor = Some(feed);
        Some(bytes)
    }
}
