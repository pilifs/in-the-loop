//! Recover the right to write independently of the journal head.
//!
//! The host exclusively locks its durable record across the exchange. The
//! remote register is bound to the same immutable header, advances by one
//! under compare-and-swap, and is checked atomically on **every** append.
//! A successful fenced read is never permission to write. Only the one
//! connection that wins a fresh swap can use the resulting generation.
//!
//! The register must never reset or wrap. Both storage domains are trusted
//! and all writers cooperate. This protocol cannot fence an external sink.
use super::{check_encoding, checksum, invalid, sha256_hex};
use serde::{Deserialize, Serialize};
use std::io;

const FORMAT: &str = "itl-writer/v1";
pub const MAX_BYTES: usize = 384;

/// Generation and unique 32-byte stamp in lowercase hex. Zero is unowned.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Grant(pub u64, pub String);

/// A restart has at most two possible remote positions.
pub struct Record {
    header: String,
    current: Grant,
    pending: Option<Grant>,
}

/// Why the next conditional operation was chosen.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Source {
    /// The previous handoff finished.
    Fresh,
    /// The previous swap might still race this one. Repeat its exact bytes.
    Retry,
    /// The old connection may own this generation. Fence it with a new one.
    LostReply,
}

/// A single conditional write. Discard on any uncertain response.
#[must_use]
pub struct Attempt {
    header: String,
    previous: Grant,
    requested: Grant,
    source: Source,
}

fn valid(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn encode(header: &str, current: &Grant, pending: Option<&Grant>) -> Vec<u8> {
    let mut bytes = Vec::with_capacity(MAX_BYTES);
    serde_json::to_writer(&mut bytes, &(FORMAT, header, current, pending))
        .expect("strings and integers always encode");
    let pin = sha256_hex(&bytes);
    bytes.push(b'\n');
    bytes.extend_from_slice(pin.as_bytes());
    bytes
}

impl Record {
    /// Initialize once with the digest of the registered header and a
    /// fresh stamp. Save the record before registering generation zero.
    /// Never initialize as a fallback after an error reading existing state.
    pub fn register(header: &str, initial: &str) -> io::Result<Self> {
        if !valid(header) || !valid(initial) {
            return Err(invalid("invalid writer registration"));
        }
        Ok(Self { header: header.into(), current: Grant(0, initial.into()), pending: None })
    }

    /// Verify the canonical record against an independent header digest.
    /// The checksum detects damage. The remote comparison detects drift.
    pub fn open(header: &str, bytes: &[u8]) -> io::Result<Self> {
        if bytes.len() > MAX_BYTES || !valid(header) {
            return Err(invalid("invalid writer record"));
        }
        let mut parts = bytes.splitn(2, |&b| b == b'\n');
        let body = parts.next().unwrap();
        checksum(body, parts.next().unwrap_or_default())?;
        let row: (&str, &str, Grant, Option<Grant>) = serde_json::from_slice(body)?;
        check_encoding(body, &row)?;
        let (format, pin, current, pending) = row;
        if format != FORMAT || pin != header || !valid(&current.1) || pending.as_ref().is_some_and(|next| {
            current.0.checked_add(1) != Some(next.0) || !valid(&next.1) || current.1 == next.1
        }) {
            return Err(invalid("inconsistent writer record"));
        }
        Ok(Self { header: header.into(), current, pending })
    }

    pub fn encode(&self) -> Vec<u8> {
        encode(&self.header, &self.current, self.pending.as_ref())
    }

    /// Last settled position. A pending request can already have displaced it.
    pub fn current(&self) -> &Grant {
        &self.current
    }

    /// Plan from a fenced observation. Supply a fresh stamp for each new
    /// generation. An exact retry always uses the earlier stamp instead.
    pub fn prepare(self, observed: &Grant, fresh: &str) -> io::Result<Attempt> {
        let Self { header, current, pending } = self;
        let (previous, source) = match pending {
            Some(requested) if observed == &current => {
                return Ok(Attempt { header, previous: current, requested, source: Source::Retry });
            }
            Some(target) if observed == &target => (target, Source::LostReply),
            None if observed == &current => (current, Source::Fresh),
            _ => return Err(invalid("unrecognized writer generation or stamp")),
        };
        if !valid(fresh) || previous.1 == fresh {
            return Err(invalid("expected a new writer stamp"));
        }
        let generation = previous.0.checked_add(1).ok_or_else(|| invalid("writer generation exhausted"))?;
        Ok(Attempt { header, previous, requested: Grant(generation, fresh.into()), source })
    }

    /// Synchronous host interface. The host must hold the lock throughout.
    /// Each save replaces the local record atomically and durably. The swap
    /// must fail even for an identical duplicate. On error reopen from disk.
    pub fn acquire(
        self, observed: &Grant, fresh: &str,
        mut save: impl FnMut(&[u8]) -> io::Result<()>,
        swap: impl FnOnce(&Grant, &Grant) -> io::Result<Grant>,
    ) -> io::Result<Grant> {
        let attempt = self.prepare(observed, fresh)?;
        save(&attempt.encode())?;
        let applied = swap(attempt.previous(), attempt.requested())?;
        let settled = attempt.confirm(&applied)?;
        save(&settled.encode())?;
        Ok(settled.current)
    }
}

impl Attempt {
    /// Atomically replace and sync the previous record with these bytes
    /// before sending the conditional operation, including on retry.
    pub fn encode(&self) -> Vec<u8> {
        encode(&self.header, &self.previous, Some(&self.requested))
    }

    pub fn previous(&self) -> &Grant {
        &self.previous
    }

    pub fn requested(&self) -> &Grant {
        &self.requested
    }

    pub fn source(&self) -> Source {
        self.source
    }

    /// Accept only a fresh success from this connection's swap. Persist
    /// the returned record before using the connection. Recheck the
    /// journal and any outstanding effects after acquiring ownership.
    pub fn confirm(self, applied: &Grant) -> io::Result<Record> {
        if applied != &self.requested {
            return Err(invalid("writer acknowledgement differs from request"));
        }
        Ok(Record { header: self.header, current: self.requested, pending: None })
    }
}
