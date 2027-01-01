//! Transport one native delivery event per conditional store record.
//! The remote pin covers the entire frame. Journal heads cover the payload.
use itl_engine::{Event, delivery::{Inventory, Plan}, journal::{
    sha256_hex, Conditional, Head, Identity, Journal, Recovered, Recovery, SnapshotPin,
}};
use serde::Deserialize;
use std::{io::Cursor, sync::Mutex};

type Partition = Recovered<Plan, Journal<Plan, Conditional<Plan>>>;
const FORMAT: &str = "itl-delivery-checkpoint/v1";

pub struct Replica(Mutex<Driver>);

#[derive(Deserialize)]
pub enum Command {
    Header,
    Position,
    Stage(Option<Inventory>),
    Confirm(Head),
    Missing(Inventory),
    Packet(Inventory),
    Checkpoint,
}

#[derive(Deserialize)]
pub enum Read {
    Resolve(Head, Inventory),
    Begin(Option<String>),
    Frame,
    Finish(Head, Inventory),
}

fn identity(review: &str) -> Identity<'_> {
    Identity { stream: review, revision: "delivery/v1", slots: 1 }
}

struct Incoming {
    read: Recovery<Plan>,
    remote: Head,
    payload: String,
}

fn payload(bytes: &[u8]) -> Option<String> {
    std::str::from_utf8(bytes.get(bytes.len().checked_sub(64)?..)?).ok().map(str::to_owned)
}

impl Incoming {
    fn begin(id: Identity, plan: Plan, bytes: &[u8], trusted: Option<String>) -> Option<Self> {
        let Some(trusted) = trusted else {
            if !bytes.is_empty() { return None; }
            let read = Recovery::new(id, plan).ok()?;
            let remote = Head { next: 0, sha256: sha256_hex(read.header()) };
            return Some(Self { payload: payload(read.header())?, read, remote });
        };
        if sha256_hex(bytes) != trusted { return None; }
        let mut parts = bytes.splitn(2, |&b| b == b'\n');
        let header = parts.next()?;
        let (format, remote, hash, pin): (&str, Head, String, SnapshotPin) =
            serde_json::from_slice(header).ok()?;
        if format != FORMAT || header != serde_json::to_vec(&(format, &remote, &hash, &pin)).ok()? {
            return None;
        }
        super::digest(&remote.sha256)?;
        let base = Head { next: remote.next, sha256: hash };
        let snapshot = Cursor::new(parts.next()?);
        let read = Recovery::from_snapshot(id, plan, snapshot, &pin, &base).ok()?;
        if remote.next == 0 && remote.sha256 != sha256_hex(read.header()) { return None; }
        Some(Self { read, remote, payload: base.sha256 })
    }

    fn push(self, bytes: &[u8]) -> Option<Self> {
        let read = self.read.push(bytes).ok()?;
        let remote = Head { next: self.remote.next.checked_add(1)?, sha256: sha256_hex(bytes) };
        Some(Self { read, remote, payload: payload(bytes)? })
    }

    fn finish(self, end: Head, outputs: &Inventory) -> Option<Mode> {
        if self.remote != end { return None; }
        // Since frames cannot be empty, equal child and event counts
        // establish one event per child. A refused event cannot advance
        // the delivery state to the required position.
        let writer = self.read.finish(&Head { next: end.next, sha256: self.payload }).ok()?;
        writer.owner().delivery_position(end.next.try_into().ok()?).ok()?;
        writer.missing(0, outputs).ok()?;
        Some(Mode::Active(writer, end))
    }
}

enum Mode {
    New,
    Active(Partition, Head),
    Reading(Option<Incoming>),
}

struct Driver {
    selection: super::inbox::Selection,
    plan: Plan,
    mode: Mode,
}

impl Replica {
    pub fn new(selection: super::inbox::Selection) -> Option<Self> {
        let plan = selection.plan()?;
        Some(Self(Mutex::new(Driver { selection, plan, mode: Mode::New })))
    }

    pub fn query(&self, command: Command) -> Option<Vec<u8>> {
        let mut driver = self.0.lock().ok()?;
        let Driver { selection, plan, mode } = &mut *driver;
        let review = &selection.review_sha256;
        if matches!(mode, Mode::New) {
            let writer = Conditional::new(identity(review), plan.clone()).ok()?;
            let remote = Head { next: 0, sha256: sha256_hex(writer.header()) };
            *mode = Mode::Active(writer, remote);
        }
        let Mode::Active(writer, remote) = mode else { return None };
        let position = usize::try_from(remote.next).ok()?;
        match command {
            Command::Header => Some(writer.header().to_vec()),
            Command::Position => {
                let (done, issued) = writer.owner().delivery_position(position).ok()?;
                serde_json::to_vec(&(&*remote, writer.head(), done, issued)).ok()
            }
            Command::Packet(outputs) => {
                let events = writer.delivery_events(identity(review), remote, &outputs).ok()?;
                selection.project(&events, &outputs)
            }
            Command::Checkpoint => {
                if writer.proposal().is_some() { return None; }
                let mut snapshot = Vec::new();
                let pin = writer.snapshot(&mut snapshot).ok()?;
                let mut data = serde_json::to_vec(&(FORMAT, remote, &writer.head().sha256, pin)).ok()?;
                data.push(b'\n');
                data.extend_from_slice(&snapshot);
                Some(data)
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
        let Driver { selection, plan, mode } = &mut *driver;
        let review = &selection.review_sha256;
        match command {
            Read::Resolve(end, outputs) => {
                let Mode::Active(writer, remote) = mode else { return None };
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
            Read::Begin(pin) => {
                // A read cannot replace an active writer or retry a failed
                // reconstruction. Only a new handle accepts the first cut.
                if !matches!(mode, Mode::New) { return None; }
                let read = Incoming::begin(identity(review), plan.clone(), bytes, pin)?;
                let start = serde_json::to_vec(&read.remote).ok()?;
                *mode = Mode::Reading(Some(read));
                return Some(start);
            }
            Read::Frame => {
                let Mode::Reading(read) = mode else { return None };
                *read = Some(read.take()?.push(bytes)?);
            }
            Read::Finish(end, outputs) => {
                let Mode::Reading(read) = mode else { return None };
                let incoming = read.take()?;
                if !bytes.is_empty() { return None; }
                *mode = incoming.finish(end, &outputs)?;
            }
        }
        Some(b"true".to_vec())
    }
}
