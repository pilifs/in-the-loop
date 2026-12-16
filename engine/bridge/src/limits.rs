//! Wire adapter for conditional limit reviews. Retain the supplied canonical
//! JSON verbatim for call identity. Only the effective worker arguments are
//! compared as floating-point values, including the sign of zero.
use itl_engine::conditional::{Occurrence, Plan, Request, Source};
use serde::Deserialize;
use serde_json::value::RawValue;

pub type Limits = Plan<Box<str>, u64>;
type Key = Box<RawValue>;

#[derive(Deserialize)]
pub enum Part {
    Call(Key),
    Fixed(f64),
}

pub type Row = (Option<(Key, f64, Vec<(Part, f64)>)>, Option<Key>);

fn token(v: f64) -> Option<u64> {
    (v.is_finite() && v >= 0.).then(|| v.to_bits())
}

pub fn prepare(rows: Vec<Row>) -> Option<Limits> {
    let mut occurrences = Vec::with_capacity(rows.len());
    for (plan, warning) in rows {
        let request = if let Some((key, limit, steps)) = plan {
            let mut parts = Vec::with_capacity(steps.len());
            for (step, before) in steps {
                let input = match step {
                    Part::Call(arg) => Source::Call(arg.into()),
                    Part::Fixed(value) => Source::Fixed(token(value)?),
                };
                parts.push((input, token(before)?));
            }
            Some(Request { question: key.into(), recorded: token(limit)?, parts })
        } else {
            None
        };
        occurrences.push(Occurrence { request, observation: warning.map(Into::into) });
    }
    Some(Plan::new(occurrences))
}

#[derive(Deserialize)]
pub enum Query {
    Inputs,
    Expand(Vec<Key>),
    Resolve(Vec<Key>, Vec<f64>),
}

pub fn query(plan: &Limits, op: Query) -> Option<Vec<u8>> {
    let (first, second) = match op {
        Query::Inputs => {
            let positions = plan.positions().collect::<Vec<_>>();
            return serde_json::to_vec(&(plan.questions(), plan.arguments(), plan.observations(), positions)).ok();
        }
        Query::Expand(first) => (first, None),
        Query::Resolve(first, second) => (first, Some(second)),
    };
    // Reconstruct the binding from this attempt alone. Even a failed or
    // interleaved exchange cannot leave a partial cursor in a shared handle.
    let values = first.iter().map(|key| {
        let raw = key.get();
        Some((raw, token(serde_json::from_str(raw).ok()?)?))
    }).collect::<Option<Vec<_>>>()?;
    let batch = plan.expand(&values).ok()?;
    if let Some(second) = second {
        let answers = second.into_iter().map(token).collect::<Option<Vec<_>>>()?;
        let result = batch.resolve(&answers).ok()?;
        serde_json::to_vec(&(result.changed, result.admitted, result.questions)).ok()
    } else {
        let positions = batch.parts().iter().map(|s| match *s {
            Source::Call(i) => Some(i),
            Source::Fixed(_) => None,
        }).collect::<Vec<_>>();
        serde_json::to_vec(&(batch.questions(), positions)).ok()
    }
}
