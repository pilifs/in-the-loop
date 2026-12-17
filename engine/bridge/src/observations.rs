//! Bind the script's v1 wire representation to typed inputs. The caller
//! verifies signatures and context before asking to reuse any response.
use itl_engine::stream::{Recorder, Signal, Stream};
use itl_engine::turns::{Digest, Forks, Outcome, Review, Turn};
use itl_engine::{At, Event, Owner, Rule};
use serde::{Deserialize, Deserializer};
use serde::de::{self, SeqAccess, Visitor};
use std::fmt;

const LIMIT: usize = 100_000;

pub type Row = (u32, Option<u32>, bool, String, String, Option<String>);

#[derive(Deserialize)]
pub struct Close {
    resume: Option<String>,
    #[serde(deserialize_with = "signals")]
    events: Vec<Signal>,
    success: bool,
    answer: Option<String>,
}

use super::digest;

// Convert the variable-width projection straight into the owner's tape.
// Only the adapter knows these labels. Neither an untrusted event nor a
// malformed suffix can supply a close, choose a slot or release a result.
struct Projected(Signal);

impl<'de> Deserialize<'de> for Projected {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        struct Entry;
        impl<'de> Visitor<'de> for Entry {
            type Value = Projected;

            fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str("a projected event with its required commitments")
            }

            fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Projected, A::Error> {
                let kind = seq.next_element::<&str>()?;
                let mut id = || seq.next_element::<&str>()?.and_then(digest)
                    .ok_or_else(|| de::Error::custom("missing or invalid commitment"));
                let signal = match kind {
                    Some("thread") => Signal::Bind(id()?),
                    Some("message") => Signal::Message(id()?),
                    Some("begin") => Signal::Begin(id()?),
                    Some("end") => Signal::End(id()?),
                    Some("start") => Signal::Start,
                    Some("item") => Signal::Activity,
                    Some("complete") => Signal::Complete,
                    Some("failed") => Signal::Failed,
                    Some("error") => Signal::Error,
                    Some("invalid") => Signal::Invalid,
                    _ => return Err(de::Error::custom("unknown projected event")),
                };
                if seq.next_element::<de::IgnoredAny>()?.is_some() {
                    return Err(de::Error::custom("extra projected fields"));
                }
                Ok(Projected(signal))
            }
        }
        d.deserialize_seq(Entry)
    }
}

fn signals<'de, D: Deserializer<'de>>(d: D) -> Result<Vec<Signal>, D::Error> {
    struct Tape;
    impl<'de> Visitor<'de> for Tape {
        type Value = Vec<Signal>;

        fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
            f.write_str("a bounded turn projection")
        }

        fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Self::Value, A::Error> {
            let mut events = Vec::new();
            while let Some(Projected(input)) = seq.next_element()? {
                if events.len() == LIMIT {
                    return Err(de::Error::custom("overlong projection"));
                }
                events.push(input);
            }
            Ok(events)
        }
    }
    d.deserialize_seq(Tape)
}

fn optional(s: Option<&str>) -> Option<Option<Digest>> {
    s.map_or(Some(None), |v| digest(v).map(Some))
}

pub fn assess(close: Close) -> Option<Vec<u8>> {
    let stream = Stream { resume: optional(close.resume.as_deref())? };
    let mut state = itl_engine::stream::State::default();
    let mut effects = Vec::new();
    let at = |i| At { run: 0, offset: i as u64 };
    for (i, signal) in close.events.iter().enumerate() {
        stream.transition(&mut state, at(i), signal, &mut effects);
    }
    let end = Signal::Close { success: close.success, answer: optional(close.answer.as_deref())? };
    let decision = stream.transition(&mut state, at(close.events.len()), &end, &mut effects);
    serde_json::to_vec(&decision).ok()
}

/// A recorder is single use. Keep its lock local to the stream and never
/// invoke a caller while holding it. A stale batch cannot consume an event.
pub struct Capture(std::sync::Mutex<Option<Recorder>>);

#[derive(Deserialize)]
pub enum CaptureOp {
    Append(u64, #[serde(deserialize_with = "signals")] Vec<Signal>),
    Finish(u64, bool, Option<String>),
}

impl Capture {
    pub fn new(resume: Option<String>) -> Option<Self> {
        let stream = Stream { resume: optional(resume.as_deref())? };
        Some(Self(std::sync::Mutex::new(Some(Recorder::new(stream, LIMIT).ok()?))))
    }

    pub fn apply(&self, op: CaptureOp) -> Option<Vec<u8>> {
        let mut slot = self.0.lock().ok()?;
        match op {
            CaptureOp::Append(first, signals) => {
                let recorder = slot.as_mut()?;
                recorder.append(first, &signals).ok()?;
                serde_json::to_vec(&recorder.next_offset()).ok()
            }
            CaptureOp::Finish(count, success, answer) => {
                let answer = optional(answer.as_deref())?;
                if slot.as_ref()?.next_offset() != count {
                    return None;
                }
                let recorder = slot.take()?;
                drop(slot);
                let (events, decision) = recorder.finish(success, answer);
                // One short metadata line, then a canonical JSON array.
                // The writer incorporates that array directly into the signed body.
                let mut bytes = serde_json::to_vec(&decision).ok()?;
                bytes.extend_from_slice(b"\n[");
                for (i, signal) in events.into_iter().enumerate() {
                    if i != 0 {
                        bytes.push(b',');
                    }
                    use Signal::*;
                    let (kind, id) = match signal {
                        Bind(key) => ("thread", Some(key)),
                        Start => ("start", None),
                        Message(key) => ("message", Some(key)),
                        Activity => ("item", None),
                        Begin(key) => ("begin", Some(key)),
                        End(key) => ("end", Some(key)),
                        Complete => ("complete", None),
                        Failed => ("failed", None),
                        Error => ("error", None),
                        Invalid => ("invalid", None),
                        Close { .. } => return None,
                    };
                    if let Some(key) = id {
                        serde_json::to_writer(&mut bytes, &[kind, &itl_engine::digest_hex(key)]).ok()?;
                    } else {
                        serde_json::to_writer(&mut bytes, &[kind]).ok()?;
                    }
                }
                bytes.push(b']');
                Some(bytes)
            }
        }
    }
}

fn decode((session, launch, gap, before, requested, reply): Row) -> Option<Turn> {
    Some(Turn {
        session, launch, gap, before: digest(&before)?, requested: digest(&requested)?,
        reply: optional(reply.as_deref())?,
    })
}

pub fn survey(rows: Vec<Row>) -> Option<Vec<u8>> {
    let turns = rows.into_iter().map(decode).collect::<Option<Vec<_>>>()?;
    serde_json::to_vec(&itl_engine::turns::survey(&turns)?).ok()
}

fn label(decision: Outcome) -> (&'static str, Option<u64>) {
    match decision {
        Outcome::Recorded(_) => ("recorded", None),
        Outcome::Fresh => ("fresh", None),
        Outcome::Unknown => ("unknown", None),
        Outcome::Dependent(offset) => ("dependent", Some(offset + 1)),
    }
}

pub fn prompts(rows: Vec<Row>) -> Option<Forks> {
    Forks::new(rows.into_iter().map(decode).collect::<Option<Vec<_>>>()?)
}

pub fn baseline(forks: &Forks) -> Option<Vec<u8>> {
    let outcomes: Vec<_> = forks.baseline().iter().copied().map(label).collect();
    serde_json::to_vec(&outcomes).ok()
}

pub fn changes(forks: &Forks, edits: Vec<(u64, String)>, audit: bool) -> Option<Vec<u8>> {
    let replacements = edits.iter().map(|(at, key)| Some((*at, digest(key)?))).collect::<Option<Vec<_>>>()?;
    let changes = if audit { forks.checked_changes(&replacements) } else { forks.changes(&replacements) }?;
    let rows: Vec<_> = changes.into_iter().map(|(i, d)| (i, label(d))).collect();
    serde_json::to_vec(&rows).ok()
}

pub fn turns(rows: Vec<Row>) -> Option<Vec<u8>> {
    let mut tape = Vec::with_capacity(rows.len());
    for row in rows {
        tape.push(Event { run: 0, input: decode(row)? });
    }
    let mut result = Vec::with_capacity(tape.len());
    Owner::new(Review, 1).replay(0, &tape, |_, decision, _| {
        result.push(label(decision));
    }).ok()?;
    serde_json::to_vec(&result).ok()
}

#[derive(Deserialize)]
#[serde(untagged)]
pub enum Targets {
    One(Option<usize>),
    Many(Vec<usize>),
}

pub fn trace(pin: String, rows: Vec<Row>, edits: Targets) -> Option<Vec<u8>> {
    let turns = rows.into_iter().map(decode).collect::<Option<Vec<_>>>()?;
    let offsets = match &edits {
        Targets::One(edit) => edit.as_slice(),
        Targets::Many(items) => items.as_slice(),
    };
    let trace = itl_engine::turns::trace_edits(digest(&pin)?, &turns, offsets).ok()?;
    let mut bytes = serde_json::to_vec(&trace).ok()?;
    bytes.push(b'\n');
    bytes.extend(trace.journal);
    Some(bytes)
}

/// The adapter interns the occurrence key and the context commitment
/// separately, in a common namespace for both sides of the join.
pub type Link = Option<(u32, Option<u32>)>;

pub fn origins(
    forks: &Forks, sources: Vec<Link>, references: Vec<(Link, bool)>, survey: bool,
) -> Option<Vec<u8>> {
    if sources.len() != forks.baseline().len() || survey && sources.len() > 2048 {
        return None;
    }
    let (keys, tagged): (Vec<_>, Vec<_>) = references.into_iter().unzip();
    let origins = itl_engine::bindings::origins(&sources, &keys);
    let counts = if survey {
        let links: Vec<_> = origins.iter().zip(tagged)
            .filter_map(|(&link, tag)| link.ok().map(|i| (i, tag))).collect();
        Some(forks.exposure(&links)?)
    } else { None };
    serde_json::to_vec(&(origins, counts)).ok()
}
