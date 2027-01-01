//! Bind the script's v1 wire representation to typed inputs. The caller
//! verifies signatures and context before asking to reuse any response.
use itl_engine::stream::{Decision, ReadError, Recorder, Signal, Stream};
use itl_engine::turns::{Digest, Forks, Observation, Outcome, Review, Turn, Watch};
use itl_engine::{Event, Owner};
use serde::{Deserialize, Deserializer};
use serde::de::{self, SeqAccess, Visitor};
use serde_json::value::RawValue;
use std::fmt;

const LIMIT: usize = 100_000;

pub type Row = (u32, Option<u32>, bool, String, String, Option<String>);

#[derive(Deserialize)]
pub struct Close<'a> {
    resume: Option<&'a str>,
    events: &'a RawValue,
    success: bool,
    answer: Option<&'a str>,
}

use super::digest;

// Decode the same typed signal for capture and replay.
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

// Only the bridge knows this path in the witness format. The caller
// validates all other fields and authenticates the original body bytes.
#[derive(Deserialize)]
struct Frame<'a> {
    #[serde(borrow)]
    body: Body<'a>,
}

#[derive(Deserialize)]
struct Body<'a> {
    #[serde(borrow)]
    event: EventBody<'a>,
}

#[derive(Deserialize)]
struct EventBody<'a> {
    #[serde(borrow)]
    result: ResultBody<'a>,
}

#[derive(Deserialize)]
struct ResultBody<'a> {
    #[serde(borrow)]
    events: &'a RawValue,
    exit: &'a RawValue,
    answer: Option<&'a str>,
    success: bool,
}

struct Replay {
    stream: Stream,
    success: bool,
    answer: Option<Digest>,
}

impl<'de> Visitor<'de> for Replay {
    type Value = (u64, Decision);

    fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str("a complete response projection")
    }

    fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Self::Value, A::Error> {
        let inputs = std::iter::from_fn(|| seq.next_element::<Projected>().transpose())
            .map(|item| item.map(|p| p.0));
        self.stream.read(inputs, LIMIT as u64, self.success, self.answer).map_err(|err| match err {
            ReadError::Input(e) => e,
            ReadError::EarlyClose | ReadError::TooLong => de::Error::custom("invalid projection"),
        })
    }
}

fn replay(
    events: &RawValue, resume: Option<&str>, success: bool, answer: Option<&str>,
) -> Option<(u64, Decision)> {
    let input = events.get();
    // Every accepted element consists solely of arrays and borrowed
    // ASCII label/digest strings. Borrowing excludes JSON escapes. With
    // whitespace excluded there is exactly one spelling for each array.
    if input.as_bytes().iter().any(|&b| b <= b' ') {
        return None;
    }
    let visitor = Replay {
        stream: Stream { resume: optional(resume)? },
        success,
        answer: optional(answer)?,
    };
    let mut decoder = serde_json::Deserializer::from_str(input);
    let result = decoder.deserialize_seq(visitor).ok()?;
    decoder.end().ok()?;
    Some(result)
}

pub fn assess(close: Close<'_>) -> Option<Vec<u8>> {
    let (_, decision) = replay(close.events, close.resume, close.success, close.answer)?;
    serde_json::to_vec(&decision).ok()
}

/// Return the byte span of the complete canonical array, plus its
/// provisional result. The span is derived from the borrowed input alone.
pub fn project(line: &[u8], resume: Option<&str>) -> Option<Vec<u8>> {
    let frame: Frame<'_> = serde_json::from_slice(line).ok()?;
    let result = frame.body.event.result;
    // The host checks the exact integer type, including wide nonzero
    // exit codes. Canonical JSON spells an integer zero only as 0.
    let success = result.success && result.exit.get() == "0";
    let (count, decision) = replay(result.events, resume, success, result.answer)?;
    let (start, end) = span(line, result.events)?;
    serde_json::to_vec(&(start, end, count, decision)).ok()
}

/// Extract intact records from the unsigned transport. Delimiters and
/// metadata are checked by the host when it reassembles the packet. Each
/// frame still requires canonical decoding and signature verification.
#[derive(Deserialize)]
struct Packet<'a> {
    proposal: &'a RawValue,
    #[serde(borrow)]
    receipts: Vec<Pair<'a>>,
}

// Require a registration and at most one close as each group decodes.
// The outer envelope check also distinguishes an explicit null from absence.
#[derive(Deserialize)]
struct Pair<'a>(#[serde(borrow)] &'a RawValue, #[serde(default)] Option<&'a RawValue>);

fn span(input: &[u8], value: &RawValue) -> Option<(usize, usize)> {
    let raw = value.get().as_bytes();
    let start = (raw.as_ptr() as usize).checked_sub(input.as_ptr() as usize)?;
    let end = start.checked_add(raw.len()).filter(|&end| end <= input.len())?;
    Some((start, end))
}

// Detach the two large objects from a review without decoding their
// contents a second time. The host reconstructs and compares the exact
// outer envelope, then checks the full signed journal and both inner pins.
pub fn basis(input: &[u8]) -> Option<Vec<u8>> {
    #[derive(Deserialize)]
    struct Basis<'a> {
        #[serde(borrow)]
        history: &'a RawValue,
        #[serde(borrow)]
        inputs: &'a RawValue,
    }
    let doc: Basis<'_> = serde_json::from_slice(input).ok()?;
    if !doc.history.get().starts_with('{') || !doc.inputs.get().starts_with('{') {
        return None;
    }
    serde_json::to_vec(&(span(input, doc.history)?, span(input, doc.inputs)?)).ok()
}

pub fn groups(input: &[u8]) -> Option<Vec<u8>> {
    let doc: Packet<'_> = serde_json::from_slice(input).ok()?;
    let mut records = Vec::with_capacity(doc.receipts.len());
    for Pair(first, last) in doc.receipts {
        let end = match last {
            Some(frame) => Some(span(input, frame)?),
            None => None,
        };
        records.push((span(input, first)?, end));
    }
    serde_json::to_vec(&(span(input, doc.proposal)?, records)).ok()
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

pub type Edits = Vec<(u64, String)>;

fn requests(edits: Edits) -> Option<Vec<(u64, Digest)>> {
    edits.into_iter().map(|(at, key)| Some((at, digest(&key)?))).collect()
}

pub type Arrivals<'a> = Vec<(itl_engine::continuity::Occurrence<&'a str>, Option<&'a str>, &'a str)>;

pub fn arrivals(rows: Arrivals<'_>) -> Option<Vec<Observation>> {
    rows.into_iter().map(|(link, launch, before)| Some(Observation {
        claim: super::evidence::claim(link)?, launch: optional(launch)?, before: digest(before)?,
    })).collect()
}

pub fn watch(
    rows: Arrivals<'_>, choices: Vec<Edits>, keys: Vec<Option<u32>>, links: Vec<(Link, bool)>,
) -> Option<Watch> {
    if !(1..=4096).contains(&choices.len()) { return None; }
    let edits = choices.into_iter().map(requests).collect::<Option<Vec<_>>>()?;
    let references = links.into_iter().map(|(link, tag)| {
        let source = match link {
            Some((key, context)) => Some((key, optional(context.as_deref())?)),
            None => None,
        };
        Some((source, tag))
    }).collect::<Option<Vec<_>>>()?;
    Watch::with_references(&arrivals(rows)?, &edits, &keys, references)
}

pub fn summaries(watch: &Watch) -> Option<Vec<u8>> {
    let summary = watch.summaries();
    let review = watch.review();
    if review.origins().is_empty() {
        return serde_json::to_vec(&summary).ok();
    }
    let mut missing = std::collections::BTreeMap::new();
    for (i, result) in review.origins().iter().enumerate() {
        if let Err(status) = result {
            missing.entry(status).or_insert_with(Vec::new).push(i + 1);
        }
    }
    serde_json::to_vec(&(summary, review.linked(), review.supported(), missing)).ok()
}

pub fn sweep(forks: &Forks, choices: Vec<Edits>, links: Vec<(usize, bool)>) -> Option<Vec<u8>> {
    let proposals = choices.into_iter().map(requests).collect::<Option<Vec<_>>>()?;
    serde_json::to_vec(&forks.sweep(&proposals, &links)?).ok()
}

pub fn changes(forks: &Forks, edits: Edits, audit: bool) -> Option<Vec<u8>> {
    let replacements = requests(edits)?;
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

/// The adapter interns only the coordinates named by the fixed inventory.
/// The context is the thread commitment from the original observation.
pub type Link = Option<(u32, Option<String>)>;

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
