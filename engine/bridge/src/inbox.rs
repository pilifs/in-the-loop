//! Factory v1 numbering and JSON layout. Input comes from the trusted
//! script's canonical encoder. Preserve nested request spellings verbatim.
use itl_engine::delivery::{chain::{Chain, Record}, Inventory, Item, Plan};
use itl_engine::journal::sha256_hex;
use serde::{Deserialize, Serialize};
use serde_json::value::RawValue;

const SCHEMA: &str = "factory-inbox-journal/v1";

#[derive(Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Selection {
    review_sha256: String,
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

    pub fn into_replica(self) -> Option<(String, Plan)> {
        super::digest(&self.review_sha256)?;
        let items = self.items()?;
        for item in &items {
            super::digest(&item.0)?;
        }
        Some((self.review_sha256, Plan::new(self.batch, items).ok()?))
    }
}

impl Review {
    pub fn prepare(selection: Selection) -> Option<Self> {
        let plan = Plan::new(selection.batch, selection.items()?).ok()?;
        let Selection { review_sha256, batch, requests } = selection;
        let header = serde_json::to_vec(&(SCHEMA, &review_sha256, batch)).ok()?;
        let chain = Chain::new(plan, &header, |position, previous, row| {
            match row {
                Record::Issue(range) => serde_json::to_vec(&Issue {
                    position, previous, requests: requests.get(range)?,
                }),
                Record::Acknowledge(acknowledge) => serde_json::to_vec(&Ack {
                    acknowledge, position, previous,
                }),
            }.ok()
        }).ok()?;
        Some(Self { review_sha256, batch, chain })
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
pub struct Follower(std::sync::Mutex<Chain>);

#[derive(Deserialize)]
pub enum Command<'a> {
    Position,
    Records,
    Pending,
    Delivered,
    Propose(Option<Inventory>),
    Accept(#[serde(borrow)] Vec<&'a RawValue>),
    Missing(Inventory),
    Resolve(#[serde(borrow)] Option<&'a RawValue>, Vec<&'a RawValue>, u64, String, Inventory),
}

impl Follower {
    pub fn new(selection: Selection) -> Option<Self> {
        Some(Self(std::sync::Mutex::new(Review::prepare(selection)?.chain)))
    }

    pub fn query(&self, op: Command<'_>) -> Option<Vec<u8>> {
        let mut chain = self.0.lock().ok()?;
        match op {
            Command::Position => serde_json::to_vec(&(
                chain.head().next, &chain.head().sha256, chain.delivered().len(), chain.pending().len(),
            )),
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
