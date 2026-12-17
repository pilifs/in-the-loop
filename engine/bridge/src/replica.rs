//! Transport one native delivery event per conditional store record.
//! The remote pin covers the entire frame. Journal heads cover the payload.
use itl_engine::{Event, delivery::{Inventory, Item, Plan}, journal::{
    sha256_hex, Conditional, Head, Identity, Journal, Recovered,
}};
use serde::Deserialize;
use std::{io::Cursor, sync::Mutex};

type Partition = Recovered<Plan, Journal<Plan, Conditional<Plan>>>;

pub struct Replica(Mutex<Driver>);

#[derive(Deserialize)]
pub enum Command {
    Header,
    Position,
    Stage(Option<Inventory>),
    Confirm(Head),
    Missing(Inventory),
}

#[derive(Deserialize)]
pub enum Read {
    Resolve(Head, Inventory),
    Recover(Head, Vec<usize>, Inventory),
}

fn identity(review: &str) -> Identity<'_> {
    Identity { stream: review, revision: "delivery/v1", slots: 1 }
}

struct Driver {
    review: String,
    plan: Plan,
    writer: Partition,
    remote: Head,
}

impl Replica {
    pub fn new(review: String, width: usize, items: Vec<Item>) -> Option<Self> {
        super::digest(&review)?;
        if !(1..=64).contains(&width)
            || items.iter().any(|i| super::digest(&i.0).is_none() || super::digest(&i.1).is_none()) {
            return None;
        }
        let plan = Plan::new(width, items).ok()?;
        let writer = Conditional::new(identity(&review), plan.clone()).ok()?;
        let remote = Head { next: 0, sha256: sha256_hex(writer.header()) };
        Some(Self(Mutex::new(Driver { review, plan, writer, remote })))
    }

    pub fn query(&self, command: Command) -> Option<Vec<u8>> {
        let mut driver = self.0.lock().ok()?;
        let Driver { writer, remote, .. } = &mut *driver;
        let position = usize::try_from(remote.next).ok()?;
        match command {
            Command::Header => Some(writer.header().to_vec()),
            Command::Position => {
                let (done, issued) = writer.owner().delivery_position(position).ok()?;
                serde_json::to_vec(&(&*remote, writer.head(), done, issued)).ok()
            }
            Command::Stage(observed) => {
                let input = writer.owner().delivery_input(0, observed).ok()?;
                writer.stage(remote.next, &[Event { run: 0, input }]).ok()?;
                Some(writer.proposal()?.1.to_vec())
            }
            Command::Missing(outputs) => {
                let (done, _) = writer.owner().delivery_position(position).ok()?;
                let missing = writer.missing(0, &outputs).ok()?.into_iter()
                    .map(|(key, _)| done + key.ordinal).collect::<Vec<_>>();
                serde_json::to_vec(&missing).ok()
            }
            Command::Confirm(end) => {
                let (head, frame) = writer.proposal()?;
                if head.next != end.next || sha256_hex(frame) != end.sha256 { return None; }
                let accepted = head.clone();
                writer.confirm(&accepted).ok()?;
                *remote = end;
                Some(b"true".to_vec())
            }
        }
    }

    pub fn read(&self, bytes: &[u8], command: Read) -> Option<Vec<u8>> {
        let mut driver = self.0.lock().ok()?;
        let Driver { review, plan, writer, remote } = &mut *driver;
        match command {
            Read::Resolve(end, outputs) => {
                plan.inspect(end.next.try_into().ok()?, &outputs).ok()?;
                if bytes.is_empty() {
                    if *remote != end { return None; }
                    writer.resolve(bytes, &writer.head().clone()).ok()?;
                    return Some(b"false".to_vec());
                }
                let head = writer.proposal()?.0.clone();
                if end.next != head.next || sha256_hex(bytes) != end.sha256 { return None; }
                writer.resolve(bytes, &head).ok()??;
                *remote = end;
            }
            Read::Recover(end, sizes, outputs) => {
                // A fresh handle only. Never replace an in-flight proposal
                // or roll a checked history back to an earlier prefix.
                if remote.next != 0 || writer.proposal().is_some() || end.next != sizes.len() as u64 {
                    return None;
                }
                // Each child must contain one whole frame. Reopening
                // verifies every checksum and parent, all transitions
                // and the final offset. Since a frame is never empty,
                // equal child and event counts imply one event per child.
                let mut last = writer.header();
                let mut rest = bytes.strip_prefix(last)?;
                for size in &sizes {
                    (last, rest) = rest.split_at_checked(*size)?;
                    let payload = u32::from_le_bytes(last.get(..4)?.try_into().ok()?) as usize;
                    if payload.checked_add(4 + 64)? != *size { return None; }
                }
                if !rest.is_empty() || sha256_hex(last) != end.sha256 { return None; }
                let pin = Head {
                    next: end.next, sha256: std::str::from_utf8(&last[last.len() - 64..]).ok()?.to_owned(),
                };
                let cold = Conditional::open(Cursor::new(bytes), identity(review), plan.clone(), &pin).ok()?;
                cold.owner().delivery_position(sizes.len()).ok()?;
                cold.missing(0, &outputs).ok()?;
                *writer = cold;
                *remote = end;
            }
        }
        Some(b"true".to_vec())
    }
}
