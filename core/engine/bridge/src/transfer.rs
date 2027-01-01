//! The host encoder supplies canonical JSON bytes. Never round-trip a
//! recorded number through a floating point or generic JSON representation.
use itl_engine::revisions::{self, Observation};
use serde_json::value::RawValue;
use std::collections::BTreeMap;

type Records<'a> = BTreeMap<String, &'a RawValue>;
pub type Pair<'a> = (Records<'a>, Records<'a>);
type Fields<'a> = BTreeMap<String, &'a str>;

fn project<'a>(row: &&'a RawValue) -> Result<Observation<&'a str, Fields<'a>, Option<&'a str>>, ()> {
    let mut fields: Records<'a> = serde_json::from_str(row.get()).map_err(|_| ())?;
    let context = match fields.get("contextSha256").map(|v| v.get()) {
        None | Some("null") => None,
        Some(raw) => {
            let value: &str = serde_json::from_str(raw).map_err(|_| ())?;
            super::digest(value).ok_or(())?;
            Some(value)
        }
    };
    fields.remove("sources");
    let attribution = fields.remove("lineage").map(|v| v.get());
    let inputs = fields.into_iter().map(|(key, value)| (key, value.get())).collect();
    Ok(Observation { context, inputs, attribution })
}

pub fn compare((before, after): Pair<'_>) -> Option<Vec<u8>> {
    let changes = revisions::reconcile(&before, &after, |a, b| a.get() == b.get(), project).ok()?;
    serde_json::to_vec(&changes).ok()
}
