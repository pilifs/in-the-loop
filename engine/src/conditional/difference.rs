//! Compare two executions without substituting one execution's answers
//! for the other's. The caller authenticates each tape under its own rule
//! and establishes the shared input inventory before aligning positions.
//! Keep the first example of each difference in constant extra space.
use serde::Serialize;
use std::cmp::Ordering;

/// A batch was issued. None means there was no usable reply (even for an
/// empty batch). An absent batch is a different state, see [compare].
pub struct Batch<'a, K, A> {
    pub keys: &'a [K],
    pub answers: Option<&'a [A]>,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize)]
pub struct Examples {
    pub count: usize,
    /// Zero-based positions in the two inputs, respectively. An absent
    /// position denotes a key missing from that batch.
    pub first: Option<(Option<usize>, Option<usize>)>,
}

impl Examples {
    fn record(&mut self, before: Option<usize>, after: Option<usize>) {
        self.count += 1;
        self.first.get_or_insert((before, after));
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Difference {
    pub identical: usize,
    /// Different exact answers which induce the same effective value.
    /// A later call may still depend on their exact representation.
    pub representation: Examples,
    pub changed: Examples,
    pub before_only: Examples,
    pub after_only: Examples,
    pub unresolved: Examples,
}

impl Difference {
    fn observe<A: Eq>(
        &mut self, before: (usize, Option<&A>), after: (usize, Option<&A>),
        equivalent: &impl Fn(&A, &A) -> bool,
    ) {
        let bucket = match (before.1, after.1) {
            (Some(a), Some(b)) if a == b => {
                self.identical += 1;
                return;
            }
            (Some(a), Some(b)) if equivalent(a, b) => &mut self.representation,
            (Some(_), Some(_)) => &mut self.changed,
            _ => &mut self.unresolved,
        };
        bucket.record(Some(before.0), Some(after.0));
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    Order,
    Length,
}

/// Merge strict, unique call keys in linear time. Equal ordinals across
/// independently generated follow-ups have no meaning. A missing round
/// cannot establish a single addition or removal. A common unanswered
/// key is unresolved even if neither batch returned.
pub fn compare<K: Ord, A: Eq>(
    before: Option<Batch<'_, K, A>>, after: Option<Batch<'_, K, A>>,
    equivalent: impl Fn(&A, &A) -> bool,
) -> Result<Option<Difference>, Error> {
    for batch in [&before, &after].into_iter().flatten() {
        if batch.answers.is_some_and(|v| v.len() != batch.keys.len()) {
            return Err(Error::Length);
        }
        if batch.keys.windows(2).any(|pair| pair[0] >= pair[1]) {
            return Err(Error::Order);
        }
    }
    let (Some(a), Some(b)) = (before, after) else { return Ok(None) };
    let mut diff = Difference::default();
    let (mut i, mut j) = (0, 0);
    while i < a.keys.len() || j < b.keys.len() {
        let order = match (a.keys.get(i), b.keys.get(j)) {
            (Some(x), Some(y)) => x.cmp(y),
            (Some(_), None) => Ordering::Less,
            _ => Ordering::Greater,
        };
        match order {
            Ordering::Less => diff.before_only.record(Some(i), None),
            Ordering::Greater => diff.after_only.record(None, Some(j)),
            Ordering::Equal => diff.observe(
                (i, a.answers.map(|v| &v[i])), (j, b.answers.map(|v| &v[j])), &equivalent,
            ),
        }
        i += usize::from(order != Ordering::Greater);
        j += usize::from(order != Ordering::Less);
    }
    Ok(Some(diff))
}

/// Compare a column of observations on one fixed inventory in slot order.
/// Here a one-sided entry is a change of coverage, not a changed value.
/// Unknown on both sides never counts as agreement.
pub fn aligned<A: Eq>(before: &[Option<A>], after: &[Option<A>]) -> Result<Difference, Error> {
    if before.len() != after.len() { return Err(Error::Length); }
    let mut diff = Difference::default();
    for (i, (a, b)) in before.iter().zip(after).enumerate() {
        match (a, b) {
            (None, Some(_)) => diff.after_only.record(Some(i), Some(i)),
            (Some(_), None) => diff.before_only.record(Some(i), Some(i)),
            _ => diff.observe((i, a.as_ref()), (i, b.as_ref()), &|_, _| false),
        }
    }
    Ok(diff)
}
