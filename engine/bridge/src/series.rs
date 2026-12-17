//! Synchronous reads borrow the host packet. Only the writer survives
//! between calls, guarded by the expected number of earlier members.
use itl_engine::{digest_hex, series::{Error, Series, Writer}};
use serde::Deserialize;
use std::sync::Mutex;

#[derive(Deserialize)]
pub enum Read {
    List(String, Option<u64>),
    Restore(String, usize, String, usize),
    Resume(u64, String),
    Write(u64, usize, bool),
}

#[derive(Default)]
pub struct Cursor(Mutex<(Writer, usize)>);

type Reply = Result<Vec<u8>, String>;

fn describe(error: Error) -> String {
    match error {
        Error::Pin => "series differs from the supplied transport digest".into(),
        Error::Format => "invalid or truncated series".into(),
        Error::Limit => "series exceeds a count, size or audit limit".into(),
        Error::Missing => "missing series member".into(),
        Error::Member(i) => format!("digest mismatch for series member {}", i + 1),
    }
}

fn writer(id: u64, apply: impl FnOnce(&mut Writer, &mut usize) -> Reply) -> Reply {
    let table = super::REGISTRY.lock().map_err(|_| "unavailable registry")?
        .tables.get(&id).ok_or("unknown series writer")?.clone();
    let super::Prepared::Series(cursor) = table.as_ref() else {
        return Err("expected a series writer".into());
    };
    let mut guard = cursor.0.lock().map_err(|_| "unavailable series writer")?;
    let (writer, count) = &mut *guard;
    apply(writer, count)
}

pub fn read(raw: &[u8], command: Read) -> Reply {
    let key = |pin: &str| super::digest(pin).ok_or("invalid series digest");
    let open = |pin: &str| Series::open(raw, key(pin)?).map_err(describe);
    match command {
        Read::List(pin, budget) => {
            let series = open(&pin)?;
            if let Some(limit) = budget {
                series.audit(limit).map_err(describe)?;
            }
            let members: Vec<_> = series.entries().iter()
                .map(|e| (digest_hex(e.sha256), e.bytes, e.end)).collect();
            serde_json::to_vec(&members).map_err(|e| e.to_string())
        }
        Read::Restore(pin, i, expected, limit) => {
            open(&pin)?.restore(i, key(&expected)?, limit).map_err(describe)
        }
        Read::Resume(id, pin) => {
            let series = open(&pin)?;
            writer(id, |w, n| {
                if *n != 0 { return Err("series writer already started".into()); }
                *w = series.resume().map_err(describe)?;
                *n = series.entries().len();
                Ok(n.to_string().into_bytes())
            })
        }
        Read::Write(id, expected, append) => writer(id, |w, n| {
            if *n != expected { return Err("stale series writer".into()); }
            let (_, fragment) = if append { w.advance(raw) } else { w.push(raw) }.map_err(describe)?;
            *n += 1;
            Ok(fragment)
        }),
    }
}
