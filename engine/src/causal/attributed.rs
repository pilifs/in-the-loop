//! Reconcile a fixed inventory against a growing comparison. The first
//! source can establish a link. A second one at the same coordinate
//! permanently revokes it, even with a different or missing context.
use super::{Alternatives, ChoiceError};
use crate::bindings::{agree, Status};
use crate::dependencies::Populations;
use std::collections::hash_map::{Entry, HashMap};
use std::hash::Hash;

/// The offset of the unique matching source and its original support.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Origin {
    pub offset: u64,
    pub supported: bool,
}

struct Bucket<C> {
    claims: Vec<(usize, Option<C>, bool)>,
    // None before a source arrives. Keep the original loss mask for
    // retraction, even if later joins change every context it wrote.
    losses: Option<Box<[u64]>>,
}

#[derive(Default)]
struct Losses {
    all: Populations<64>,
    tagged: Populations<64>,
}

impl Losses {
    fn update(&mut self, bits: u64, tagged: bool, revoke: bool) {
        let change = if revoke { Populations::remove } else { Populations::add };
        change(&mut self.all, bits);
        if tagged { change(&mut self.tagged, bits); }
    }
}

/// Track references to individual events across alternatives. Choice
/// zero is the unedited control. Source coordinates and mutable context
/// keys are independent namespaces. The caller verifies the commitments.
pub struct Attributed<K, S, C> {
    choices: Alternatives<K>,
    wanted: HashMap<S, Bucket<C>>,
    origins: Vec<Result<Origin, Status>>,
    linked: usize,
    supported: usize,
    losses: Vec<Losses>,
}

impl<K: Copy + Eq + Hash, S: Eq + Hash, C: Eq> Attributed<K, S, C> {
    /// Width includes the control. Each reference has an optional
    /// (coordinate, context commitment) and a tag for a subset count.
    pub fn new(
        width: usize, references: impl IntoIterator<Item = (Option<(S, Option<C>)>, bool)>,
    ) -> Option<Self> {
        let choices = Alternatives::new(width)?;
        let mut wanted = HashMap::new();
        let mut origins = Vec::new();
        for (reference, tag) in references {
            if let Some((key, context)) = reference {
                let bucket = wanted.entry(key).or_insert_with(|| Bucket {
                    claims: Vec::new(), losses: None,
                });
                bucket.claims.push((origins.len(), context, tag));
                origins.push(Err(Status::Missing));
            } else {
                origins.push(Err(Status::Unbound));
            }
        }
        let losses = (0..width.div_ceil(64)).map(|_| Losses::default()).collect();
        Some(Self { choices, wanted, origins, linked: 0, supported: 0, losses })
    }

    pub fn choices(&self) -> &Alternatives<K> { &self.choices }

    /// One answer per original reference, in declaration order.
    pub fn origins(&self) -> &[Result<Origin, Status>] { &self.origins }

    /// Unique matches, including those with insufficient original evidence.
    pub fn linked(&self) -> usize { self.linked }

    /// Matches to a source that was reusable in the unedited control.
    pub fn supported(&self) -> usize { self.supported }

    /// Supported references lost in this alternative and the tagged subset.
    pub fn lost(&self, choice: usize) -> Option<(u64, u64)> {
        if choice >= self.choices.width() { return None; }
        let group = &self.losses[choice / 64];
        Some((group.all.total(choice % 64), group.tagged.total(choice % 64)))
    }

    /// A newly observed source could belong to this coordinate, but the
    /// evidence cannot locate it. Withdraw earlier counts and prevent a
    /// future named observation from resolving that uncertainty by itself.
    pub fn mark_ambiguous(&mut self, key: &S) {
        if let Some(bucket) = self.wanted.remove(key) {
            self.revoke(bucket);
        }
    }

    fn revoke(&mut self, bucket: Bucket<C>) {
        for (i, _, tag) in bucket.claims {
            if let Ok(origin) = self.origins[i] {
                self.linked -= 1;
                if origin.supported {
                    self.supported -= 1;
                    let mask = bucket.losses.as_deref().expect("linked source had a loss mask");
                    for (group, &bits) in self.losses.iter_mut().zip(mask) {
                        group.update(bits, tag, true);
                    }
                }
            }
            self.origins[i] = Err(Status::Ambiguous);
        }
    }

    /// Advance the comparison and its links together or leave both intact.
    /// Omit the source if this occurrence cannot establish a link.
    pub fn push(
        &mut self, offset: u64, reads: &[K], writes: &[K], available: bool, changed: &[usize],
        source: Option<(S, Option<C>)>,
    ) -> Result<(), ChoiceError> {
        if changed.contains(&0) { return Err(ChoiceError::Control); }
        self.choices.push(offset, reads, writes, available, changed)?;
        let Some((key, observed)) = source else { return Ok(()) };
        let Entry::Occupied(mut entry) = self.wanted.entry(key) else { return Ok(()) };
        if entry.get().losses.is_some() {
            let bucket = entry.remove();
            self.revoke(bucket);
        } else {
            let bucket = entry.get_mut();
            let mask = self.choices.losses();
            let supported = mask[0] & 1 == 0;
            let mut save = false;
            for (i, expected, tag) in &bucket.claims {
                self.origins[*i] = agree(&observed, expected).map(|()| Origin { offset, supported });
                if self.origins[*i].is_ok() {
                    self.linked += 1;
                    if supported {
                        self.supported += 1;
                        for (group, &bits) in self.losses.iter_mut().zip(mask) {
                            group.update(bits, *tag, false);
                        }
                        save = true;
                    }
                }
            }
            bucket.losses = Some(if save && mask.iter().any(|&m| m != 0) {
                mask.into()
            } else {
                Box::default()
            });
        }
        Ok(())
    }
}
