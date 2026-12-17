//! Factory v1 numbering and JSON layout. Input comes from the trusted
//! script's canonical encoder. Preserve nested request spellings verbatim.
use itl_engine::delivery::{chain::{Chain, Record}, experiment, Input, Inventory, Item, Plan};
use itl_engine::Event;
use itl_engine::journal::sha256_hex;
use serde::{Deserialize, Serialize};
use serde_json::value::RawValue;

const SCHEMA: &str = "factory-inbox-journal/v1";

#[derive(Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Selection {
    pub(super) review_sha256: String,
    batch: usize,
    requests: Vec<Box<RawValue>>,
}

#[derive(Deserialize)]
struct Request {
    effect: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
struct Packet<'a> {
    schema: &'a str,
    review_sha256: &'a str,
    batch: usize,
    head: &'a str,
    #[serde(borrow)]
    events: Vec<&'a RawValue>,
    outputs: Inventory,
}

// Serialized fields are in canonical key order, including the sorted inventory.
#[derive(Serialize)]
struct Issue<'a> {
    position: usize,
    previous: &'a str,
    requests: &'a [Box<RawValue>],
}

#[derive(Serialize)]
struct Ack<'a> {
    acknowledge: &'a Inventory,
    position: usize,
    previous: &'a str,
}

pub struct Review {
    review_sha256: String,
    batch: usize,
    chain: Chain,
}

impl Selection {
    // Both wire formats commit to exactly the same numbered output
    // files, including the final LF and the script's original escapes.
    fn items(&self) -> Option<Vec<Item>> {
        if !(1..=64).contains(&self.batch) { return None; }
        let mut items = Vec::with_capacity(self.requests.len());
        let mut line = Vec::new();
        for raw in &self.requests {
            let request: Request = serde_json::from_str(raw.get()).ok()?;
            line.clear();
            line.extend_from_slice(raw.get().as_bytes());
            line.push(b'\n');
            items.push(Item(request.effect, sha256_hex(&line)));
        }
        Some(items)
    }

    pub fn plan(&self) -> Option<Plan> {
        super::digest(&self.review_sha256)?;
        let items = self.items()?;
        for item in &items {
            super::digest(&item.0)?;
        }
        Plan::new(self.batch, items).ok()
    }
}

// Nested request spellings (including escaped job names) must survive
// both the per-event hash and the final packet byte for byte.
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Export<'a> {
    batch: usize,
    events: Vec<&'a RawValue>,
    head: &'a str,
    outputs: &'a Inventory,
    review_sha256: &'a str,
    schema: &'static str,
}

fn packet<'a>(
    review: &str, batch: usize, records: impl Iterator<Item = &'a [u8]>, head: &str, outputs: &Inventory,
) -> Option<Vec<u8>> {
    let events = records.map(serde_json::from_slice).collect::<Result<_, _>>().ok()?;
    serde_json::to_vec(&Export {
        batch, events, head, outputs, review_sha256: review, schema: SCHEMA,
    }).ok()
}

impl Selection {
    fn header(&self) -> Option<Vec<u8>> {
        serde_json::to_vec(&(SCHEMA, &self.review_sha256, self.batch)).ok()
    }

    fn encode(&self, position: usize, previous: &str, record: Record<'_>) -> Option<Vec<u8>> {
        match record {
            Record::Issue(range) => serde_json::to_vec(&Issue {
                position, previous, requests: self.requests.get(range)?,
            }),
            Record::Acknowledge(acknowledge) => serde_json::to_vec(&Ack {
                acknowledge, position, previous,
            }),
        }.ok()
    }

    // Both callers supply an exact successful prefix under the plan
    // derived from this same selection.
    pub(super) fn project(&self, events: &[Event<Input>], outputs: &Inventory) -> Option<Vec<u8>> {
        let mut head = sha256_hex(&self.header()?);
        let mut records = Vec::with_capacity(events.len());
        let mut issued = 0;
        for event in events {
            let record = match &event.input {
                Input::Issue(items) => {
                    let start = issued;
                    issued += items.len();
                    Record::Issue(start..issued)
                }
                Input::Acknowledge(outputs) => Record::Acknowledge(outputs),
            };
            let raw = self.encode(records.len() + 1, &head, record)?;
            head = sha256_hex(&raw);
            records.push(raw);
        }
        packet(&self.review_sha256, self.batch, records.iter().map(Vec::as_slice), &head, outputs)
    }

    pub fn simulate(&self, focus: usize, seed: u64, runs: usize, every: bool, pin: Option<&str>) -> Option<Vec<u8>> {
        #[derive(Serialize)]
        struct Answer<'a> {
            #[serde(flatten)]
            result: experiment::Report,
            #[serde(skip_serializing_if = "Option::is_none")]
            repaired: Option<&'a RawValue>,
        }
        let plan = self.plan()?;
        let review = &self.review_sha256;
        let result = match (every, pin) {
            (true, pin) => experiment::repeated(&plan, focus, seed, runs, pin.map(|p| (review.as_str(), p))),
            (false, Some(pin)) => experiment::against(&plan, focus, seed, runs, review, pin),
            (false, None) => experiment::run(&plan, focus, seed, runs),
        };
        let result = match result {
            Ok(report) => report,
            Err(e) => return serde_json::to_vec(&Err::<(), _>(e.to_string())).ok(),
        };
        let bytes;
        let repaired = if every {
            bytes = self.project(result.events.get(..result.interrupted)?, result.repair_cut.as_ref()?)?;
            Some(serde_json::from_slice(&bytes).ok()?)
        } else {
            None
        };
        serde_json::to_vec(&Ok::<_, ()>(Answer { result, repaired })).ok()
    }
}

impl Review {
    pub fn prepare(selection: Selection) -> Option<Self> {
        let plan = Plan::new(selection.batch, selection.items()?).ok()?;
        let chain = Chain::new(plan, &selection.header()?,
            |position, previous, row| selection.encode(position, previous, row)).ok()?;
        Some(Self { review_sha256: selection.review_sha256, batch: selection.batch, chain })
    }

    pub fn check(&self, raw: &RawValue) -> Option<Vec<u8>> {
        let packet: Packet = serde_json::from_str(raw.get()).ok()?;
        if packet.batch != self.batch || packet.schema != SCHEMA || !raw.get().starts_with('{') {
            return None;
        }
        if packet.review_sha256 != self.review_sha256 {
            return serde_json::to_vec(&Err::<(), _>("Review")).ok();
        }
        let rows = packet.events.iter().map(|event| event.get().as_bytes());
        let result = self.chain.check(rows, packet.head, &packet.outputs)
            .map(|states| (states, sha256_hex(raw.get().as_bytes())));
        serde_json::to_vec(&result).ok()
    }
}

// The fixed plan is private to this handle. No command accepts an event
// count as proof of past commits. Only exact records can move the cursor.
pub struct Follower(std::sync::Mutex<Review>);

#[derive(Deserialize)]
pub enum Command<'a> {
    Position,
    Records,
    Packet(Inventory),
    Pending,
    Delivered,
    Propose(Option<Inventory>),
    Accept(#[serde(borrow)] Vec<&'a RawValue>),
    Missing(Inventory),
    Resolve(#[serde(borrow)] Option<&'a RawValue>, Vec<&'a RawValue>, u64, String, Inventory),
}

impl Follower {
    pub fn new(selection: Selection) -> Option<Self> {
        Some(Self(std::sync::Mutex::new(Review::prepare(selection)?)))
    }

    pub fn query(&self, op: Command<'_>) -> Option<Vec<u8>> {
        let mut review = self.0.lock().ok()?;
        let Review { chain, batch, review_sha256 } = &mut *review;
        match op {
            Command::Position => serde_json::to_vec(&(
                chain.head().next, &chain.head().sha256, chain.delivered().len(), chain.pending().len(),
            )),
            Command::Packet(outputs) => {
                chain.missing(&outputs).ok()?;
                return packet(review_sha256, *batch, chain.records(), &chain.head().sha256, &outputs);
            }
            Command::Records => {
                // Already canonical and validated. Keep the exact original
                // spelling, including escapes in non-ASCII job names.
                let mut bytes = vec![b'['];
                for record in chain.records() {
                    if bytes.len() > 1 { bytes.push(b','); }
                    bytes.extend_from_slice(record);
                }
                bytes.push(b']');
                return Some(bytes);
            }
            Command::Pending => serde_json::to_vec(chain.pending()),
            Command::Delivered => serde_json::to_vec(chain.delivered()),
            Command::Propose(observed) => match chain.propose(observed.as_ref()) {
                Ok(raw) => return Some(raw.to_vec()),
                Err(reason) => serde_json::to_vec(&reason),
            },
            Command::Accept(records) => {
                let rows = records.into_iter().map(|raw| raw.get().as_bytes());
                serde_json::to_vec(&chain.accept(rows))
            }
            Command::Missing(inventory) => serde_json::to_vec(&chain.missing(&inventory)),
            Command::Resolve(attempt, records, next, sha256, inventory) => {
                let tip = itl_engine::journal::Head { next, sha256 };
                let rows = records.into_iter().map(|raw| raw.get().as_bytes());
                let attempted = attempt.map(|raw| raw.get().as_bytes());
                serde_json::to_vec(&chain.resolve(attempted, rows, &tip, &inventory))
            }
        }.ok()
    }
}
