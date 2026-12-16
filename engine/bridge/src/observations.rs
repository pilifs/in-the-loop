//! Bind the script's v1 wire representation to typed inputs. The caller
//! verifies signatures and context before asking to reuse any response.
use itl_engine::stream::{Decision, Signal, Stream};
use itl_engine::turns::{Digest, Outcome, Review, Turn};
use itl_engine::{Event, Owner};
use serde::Deserialize;

pub type Row = (u32, Option<u32>, bool, String, String, Option<String>);

#[derive(Deserialize)]
pub struct Close {
    resume: Option<String>,
    events: Vec<Vec<String>>,
    success: bool,
    answer: Option<String>,
}

fn digest(s: &str) -> Option<Digest> {
    if s.len() != 64 || !s.bytes().all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase()) {
        return None;
    }
    Some(std::array::from_fn(|i| u8::from_str_radix(&s[2*i..2*i+2], 16).unwrap()))
}

fn optional(s: Option<&str>) -> Option<Option<Digest>> {
    s.map_or(Some(None), |v| digest(v).map(Some))
}

pub fn assess(close: Close) -> Option<Vec<u8>> {
    let stream = Stream { resume: optional(close.resume.as_deref())? };
    let mut tape = Vec::with_capacity(close.events.len() + 1);
    for event in close.events {
        let name = event.first()?.as_str();
        let input = match (name, event.as_slice()) {
            ("thread", [_, id]) => Signal::Bind(digest(id)?),
            ("message", [_, id]) => Signal::Message(digest(id)?),
            ("begin", [_, id]) => Signal::Begin(digest(id)?),
            ("end", [_, id]) => Signal::End(digest(id)?),
            ("start", [_]) => Signal::Start,
            ("item", [_]) => Signal::Activity,
            ("complete", [_]) => Signal::Complete,
            ("failed", [_]) => Signal::Failed,
            ("error", [_]) => Signal::Error,
            ("invalid", [_]) => Signal::Invalid,
            _ => return None,
        };
        tape.push(Event { run: 0, input });
    }
    tape.push(Event { run: 0, input: Signal::Close {
        success: close.success,
        answer: optional(close.answer.as_deref())?,
    }});
    let mut last = Decision::Pending;
    Owner::new(stream, 1).replay(0, &tape, |_, outcome, _| last = outcome).ok()?;
    serde_json::to_vec(&last).ok()
}

pub fn turns(rows: Vec<Row>) -> Option<Vec<u8>> {
    let mut tape = Vec::with_capacity(rows.len());
    for (session, launch, gap, before, requested, reply) in rows {
        tape.push(Event { run: 0, input: Turn {
            session, launch, gap, before: digest(&before)?, requested: digest(&requested)?,
            reply: optional(reply.as_deref())?,
        }});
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
