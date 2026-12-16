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

impl Review {
    pub fn prepare(selection: Selection) -> Option<Self> {
        let Selection { review_sha256, batch, requests } = selection;
        if !(1..=64).contains(&batch) {
            return None;
        }
        let header = serde_json::to_vec(&(SCHEMA, &review_sha256, batch)).ok()?;
        let mut items = Vec::with_capacity(requests.len());
        let mut line = Vec::new();
        for raw in &requests {
            let request: Request = serde_json::from_str(raw.get()).ok()?;
            line.clear();
            line.extend_from_slice(raw.get().as_bytes());
            line.push(b'\n');
            items.push(Item(request.effect, sha256_hex(&line)));
        }
        let plan = Plan::new(batch, items).ok()?;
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
