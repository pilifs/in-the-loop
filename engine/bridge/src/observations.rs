//! Bind the script's v1 wire representation to typed inputs. The caller
//! verifies signatures and context before asking to reuse any response.
use itl_engine::stream::{Decision, Signal, Stream};
use itl_engine::turns::{Digest, Outcome, Review, Turn};
use itl_engine::{Event, Owner};
use serde::{Deserialize, Deserializer};
use serde::de::{self, SeqAccess, Visitor};
use std::fmt;

pub type Row = (u32, Option<u32>, bool, String, String, Option<String>);

#[derive(Deserialize)]
pub struct Close {
    resume: Option<String>,
    #[serde(deserialize_with = "signals")]
    events: Vec<Event<Signal>>,
    success: bool,
    answer: Option<String>,
}

// The adapter supplies canonical lowercase hex. Decode both halves
// directly and reject anything outside that alphabet, including UTF-8.
fn digest(s: &str) -> Option<Digest> {
    const HEX: [u8; 256] = {
        let mut table = [0xff; 256];
        let mut i = 0;
        while i < 16 {
            table[b"0123456789abcdef"[i] as usize] = i as u8;
            i += 1;
        }
        table
    };
    let raw: &[u8; 64] = s.as_bytes().try_into().ok()?;
    let mut invalid = 0;
    let result = std::array::from_fn(|i| {
        let high = HEX[raw[2 * i] as usize];
        let low = HEX[raw[2 * i + 1] as usize];
        invalid |= high | low;
        high << 4 | low
    });
    (invalid < 16).then_some(result)
}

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

fn signals<'de, D: Deserializer<'de>>(d: D) -> Result<Vec<Event<Signal>>, D::Error> {
    struct Tape;
    impl<'de> Visitor<'de> for Tape {
        type Value = Vec<Event<Signal>>;

        fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
            f.write_str("a bounded turn projection")
        }

        fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Self::Value, A::Error> {
            let mut events = Vec::new();
            while let Some(Projected(input)) = seq.next_element()? {
                if events.len() == 100_000 {
                    return Err(de::Error::custom("overlong projection"));
                }
                events.push(Event { run: 0, input });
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
    let mut tape = close.events;
    tape.push(Event { run: 0, input: Signal::Close {
        success: close.success,
        answer: optional(close.answer.as_deref())?,
    }});
    let mut last = Decision::Pending;
    Owner::new(stream, 1).replay(0, &tape, |_, outcome, _| last = outcome).ok()?;
    serde_json::to_vec(&last).ok()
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

pub fn turns(rows: Vec<Row>) -> Option<Vec<u8>> {
    let mut tape = Vec::with_capacity(rows.len());
    for row in rows {
        tape.push(Event { run: 0, input: decode(row)? });
    }
    let mut result = Vec::with_capacity(tape.len());
    Owner::new(Review, 1).replay(0, &tape, |_, decision, _| {
        result.push(match decision {
            Outcome::Recorded(_) => ("recorded", None),
            Outcome::Fresh => ("fresh", None),
            Outcome::Unknown => ("unknown", None),
            Outcome::Dependent(offset) => ("dependent", Some(offset + 1)),
        });
    }).ok()?;
    serde_json::to_vec(&result).ok()
}
