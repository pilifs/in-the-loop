//! Rebuild a journal from verified turn commitments. The original signed
//! frames remain with the importer. The journal is a disposable projection.
use super::{Digest, Outcome, Review, Turn};
use crate::journal::{history, history_from_snapshot, sha256_hex, simulation::Simulation, Head};
use crate::{digest_hex, Event};
use serde::Serialize;
use std::io::{self, Cursor};

/// Each pair compares the original and proposed receipts at this offset.
/// Requests are proposed offsets and commitments only. The head always
/// identifies the original history, independently of the edit.
#[derive(Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Trace {
    pub head: Head,
    pub before_state: String,
    pub after_state: String,
    pub receipts: Vec<(String, String)>,
    pub requests: Vec<(u64, String)>,
    /// Exact v1 bytes, transmitted separately from the JSON comparison.
    #[serde(skip)]
    pub journal: Vec<u8>,
}

fn receipt(
    head: &Head, offset: u64, request: Digest, outcome: Outcome, effects: &[Digest],
) -> String {
    let (decision, reply) = match outcome {
        Outcome::Recorded(d) => (("recorded", None), Some(digest_hex(d))),
        Outcome::Unknown => (("unknown", None), None),
        Outcome::Fresh => (("fresh", None), None),
        Outcome::Dependent(cause) => (("dependent", Some(cause + 1)), None),
    };
    let effects: Vec<_> = effects.iter().copied().map(digest_hex).collect();
    let row = ("itl-turn-receipt/v1", &head.sha256, offset, digest_hex(request), decision, reply, effects);
    sha256_hex(&serde_json::to_vec(&row).expect("only strings, integers and arrays"))
}

/// Bind the importer's authenticated selection digest to a fixed batch
/// layout. Verify every baseline outcome before changing a prompt. The
/// optional zero-based edit can change only the requested commitment.
/// Bound state checkpoint growth when many unrelated sessions are blocked.
pub fn trace(pin: Digest, turns: &[Turn], edit: Option<usize>) -> io::Result<Trace> {
    trace_edits(pin, turns, edit.as_slice())
}

/// Compare one coordinated prompt proposal against the original journal.
/// A target may have lost its context because of another edit on this
/// branch. Its receipt binds the proposal but cannot carry an effect.
pub fn trace_edits(pin: Digest, turns: &[Turn], edits: &[usize]) -> io::Result<Trace> {
    let invalid = |msg| io::Error::new(io::ErrorKind::InvalidData, msg);
    if !(1..=16_384).contains(&turns.len())
        || edits.windows(2).any(|pair| pair[0] >= pair[1])
        || edits.iter().any(|&i| i >= turns.len() || turns[i].gap)
        || turns.iter().enumerate().any(|(i, row)| row.requested != row.before && edits.binary_search(&i).is_err())
    {
        return Err(invalid("invalid turn range or edit"));
    }
    let id = crate::journal::Identity {
        stream: &digest_hex(pin), revision: "turn-review/v1", slots: 1,
    };
    let mut log = Simulation::new(id, Review)?;
    let mut snapshot = Vec::new();
    let mut cut = None;
    for (number, chunk) in turns.chunks(256).enumerate() {
        // For a late edit, checkpoint the last full group before it.
        // Group boundaries and the original head never depend on the edit.
        if number > 0 && edits.first().is_some_and(|i| i / 256 == number) {
            cut = Some(log.snapshot(&mut snapshot)?);
        }
        let events: Vec<_> = chunk.iter().map(|&t| Event {
            run: 0, input: Turn { requested: t.before, ..t },
        }).collect();
        (log, _) = log.submit(&events, None)?;
    }
    let checked = history(log.bytes(), id, Review, log.head())?;
    let journal = log.into_bytes();
    let mut receipts = Vec::with_capacity(turns.len());
    for (event, recorded, head) in checked.suffix(0)? {
        let at = recorded.at.offset;
        if matches!(recorded.decision, Outcome::Dependent(_)) && edits.binary_search(&(at as usize)).is_ok() {
            return Err(invalid("turn depends on an earlier interruption"));
        }
        let before = receipt(head, at, event.input.requested, recorded.decision, &recorded.effects);
        receipts.push((before.clone(), before));
    }
    let before_state = sha256_hex(&serde_json::to_vec(checked.owner().state(0).unwrap())?);
    let mut requests = Vec::new();
    let after_state = if !edits.is_empty() {
        let replacements = edits.iter().map(|&i| (i as u64, turns[i])).collect();
        let compare = |step: crate::journal::Comparison<'_, Review>| {
            let at = step.recorded.at.offset;
            if step.original != step.proposed || step.recorded.decision != step.decision
                || step.recorded.effects != step.effects
            {
                receipts[at as usize].1 = receipt(
                    step.head, at, step.proposed.requested, step.decision, step.effects,
                );
            }
            requests.extend(step.effects.iter().map(|&d| (at, digest_hex(d))));
        };
        let fork = if let Some(pin) = cut {
            let tail = history_from_snapshot(
                Cursor::new(&journal), id, Review, Cursor::new(snapshot), &pin, checked.head(),
            )?;
            if tail.owner().state(0) != checked.owner().state(0) {
                return Err(invalid("snapshot disagrees with full replay"));
            }
            tail.compare_edits(replacements, compare)?
        } else {
            checked.compare_edits(replacements, compare)?
        };
        sha256_hex(&serde_json::to_vec(fork.state(0).unwrap())?)
    } else {
        before_state.clone()
    };
    Ok(Trace { head: checked.head().clone(), before_state, after_state, receipts, requests, journal })
}
