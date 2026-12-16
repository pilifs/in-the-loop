//! Reconcile two independently ordered sets of observations. A stable
//! name is not a request commitment. Only equal, present contexts permit
//! a change in derived attribution without invalidating an observation.
use serde::Serialize;
use std::cmp::Ordering;
use std::collections::BTreeMap;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Change {
    Added,
    Absent,
    Identical,
    References,
    Replaced,
    Revised,
}

/// The adapter omits only locators. Preserve types and field presence in
/// the decision inputs. Keep derived attribution separate from the facts.
pub struct Observation<C, T, A> {
    pub context: Option<C>,
    pub inputs: T,
    pub attribution: A,
}

impl<C: Eq, T: Eq, A: Eq> Observation<C, T, A> {
    fn compare(self, other: Self) -> Change {
        match (self.context, other.context) {
            (Some(a), Some(b)) if a != b => Change::Replaced,
            (None, Some(_)) | (Some(_), None) => Change::Revised,
            (None, None) if self.attribution != other.attribution => Change::Revised,
            _ if self.inputs != other.inputs => Change::Revised,
            _ => Change::References,
        }
    }
}

/// Linear merge in key order. Decode only unequal retained records.
/// Output positions follow the sorted union, including all disappearances.
/// A decode failure invalidates the comparison as a whole.
pub fn reconcile<K: Ord, V, C: Eq, T: Eq, A: Eq, E>(
    before: &BTreeMap<K, V>, after: &BTreeMap<K, V>,
    equal: impl Fn(&V, &V) -> bool,
    project: impl Fn(&V) -> Result<Observation<C, T, A>, E>,
) -> Result<Vec<Change>, E> {
    let mut result = Vec::with_capacity(before.len().max(after.len()));
    let mut old = before.iter().peekable();
    let mut new = after.iter().peekable();
    while let (Some(&(a, x)), Some(&(b, y))) = (old.peek(), new.peek()) {
        match a.cmp(b) {
            Ordering::Less => {
                result.push(Change::Absent);
                old.next();
            }
            Ordering::Greater => {
                result.push(Change::Added);
                new.next();
            }
            Ordering::Equal => {
                result.push(if equal(x, y) {
                    Change::Identical
                } else {
                    project(x)?.compare(project(y)?)
                });
                old.next();
                new.next();
            }
        }
    }
    result.extend(old.map(|_| Change::Absent));
    result.extend(new.map(|_| Change::Added));
    Ok(result)
}
