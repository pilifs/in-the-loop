//! A standalone reader of a complete delivery journal. The trusted file
//! digest must come from a separate review of the signed inputs. The
//! example withholds one observation and stops at the refused acknowledgement.
use itl_engine::delivery::{Action, Error, Input, Inventory, Item, Plan};
use itl_engine::journal::{history, sha256_hex, Head, Identity};
use itl_engine::Event;
use serde::Deserialize;
use serde_json::{json, Value};
use std::error::Error as Failure;
use std::io::Read;

#[derive(Deserialize)]
struct Config {
    width: usize,
    items: Vec<Item>,
}

#[derive(Deserialize)]
struct Stream<'a> {
    stream: &'a str,
}

fn review(bytes: &[u8], pin: &str, effect: &str) -> Result<Value, Box<dyn Failure>> {
    if sha256_hex(bytes) != pin {
        return Err("journal differs from the supplied file digest".into());
    }
    // Recover only the constructor arguments. The engine must check the
    // full header, format, revision, slots, every outcome and EOF itself.
    let length = u32::from_le_bytes(bytes.get(..4).ok_or("missing header")?.try_into()?) as usize;
    let (_, source, config): (&str, Stream<'_>, Config) =
        serde_json::from_slice(bytes[4..].get(..length).ok_or("short header")?)?;
    let Config { width, items } = config;
    let count = items.len();
    if !(1..=64).contains(&width) {
        return Err("invalid delivery width".into());
    }
    let digest = |s: &str| s.len() == 64 && s.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'));
    if !digest(source.stream) || items.iter().any(|Item(key, value)| !digest(key) || !digest(value)) {
        return Err("expected opaque review and delivery commitments".into());
    }
    let id = Identity { stream: source.stream, revision: "delivery/v1", slots: 1 };
    let rule = Plan::new(width, items).map_err(|_| "invalid delivery plan")?;
    let events = count.div_ceil(width) * 2;
    let start = bytes.len().checked_sub(64).ok_or("missing journal head")?;
    let head = Head { next: events as u64, sha256: std::str::from_utf8(&bytes[start..])?.into() };
    let log = history(bytes, id, rule, &head)?;
    if log.groups().len() != events || log.owner().delivery_position(events) != Ok((count, count)) {
        return Err("expected one successful event per frame and a complete delivery".into());
    }

    let mut seen = Inventory::new();
    let mut groups = log.groups();
    while let Some((_, issue)) = groups.next() {
        let (inputs, _) = groups.next().ok_or("missing acknowledgement")?;
        let Input::Acknowledge(outputs) = &inputs[0].input else {
            return Err("expected acknowledgement".into());
        };
        seen.extend(outputs.clone());
        let Some((key, expected)) = issue.requests().find(|(_, item)| item.0 == effect) else {
            continue;
        };
        // Both the proposed input and the inventory lose just this observation.
        // No observations after this boundary can support the new branch.
        let offset = issue.head().next;
        let prefix = log.prefix(offset)?;
        let mut child = prefix.branch();
        let mut changed = outputs.clone();
        changed.remove(effect);
        seen.remove(effect);
        let mut refused = false;
        child.replay(offset, &[Event { run: 0, input: Input::Acknowledge(changed) }], |_, result, requests| {
            refused = result == Err(Error::UnexpectedAcknowledgement) && requests.is_empty();
        })?;
        if !refused || child.state(0) != prefix.state(0) {
            return Err("incomplete acknowledgement changed the delivery".into());
        }
        let child = child.into_owner();
        if child.next_action(0, &seen) != Ok(Action::Missing(vec![expected])) {
            return Err("reconciliation did not isolate the withheld output".into());
        }
        let (done, issued) = prefix.delivery_position(offset as usize).map_err(|_| "invalid prefix")?;
        return Ok(json!({
            "experiment": "withhold one output", "reviewSha256": source.stream, "engineJournalSha256": pin,
            "baselineAcknowledged": count,
            "effect": effect, "issue": {"batch": key.batch, "offset": key.offset, "ordinal": key.ordinal},
            "refusedAt": offset, "acknowledged": done, "visiblePending": issued - done - 1,
            "missing": 1, "unrequested": count - issued,
        }));
    }
    Err("effect outside the verified delivery".into())
}

fn main() -> Result<(), Box<dyn Failure>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let [path, pin, effect] = args.as_slice() else {
        return Err("expected JOURNAL FILE_SHA256 EFFECT".into());
    };
    // Bound this in-memory example independently of any advertised size.
    let mut bytes = Vec::new();
    let limit = 64 << 20;
    std::fs::File::open(path)?.take(limit + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > limit {
        return Err("example accepts journals up to 64 MiB".into());
    }
    println!("{}", review(&bytes, pin, effect)?);
    Ok(())
}
