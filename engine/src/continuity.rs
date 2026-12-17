//! Check independently attested occurrences before using results.
//! Signature and envelope verification belong to the importer.
use crate::evidence::{Index, Record};
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};
use std::hash::Hash;

/// The adapter supplies stable commitments in their respective identity
/// domains. A complete selection can use dense IDs. Positions are one-based
/// within each stream. Each occurrence uses a one-time issuer.
#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Occurrence<K = u32> {
    pub receipt: K,
    pub issuer: K,
    pub stream: K,
    pub position: u64,
    pub parent: Option<K>,
    pub resume: Option<K>,
    pub observed: Option<K>,
    pub complete: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Invalid {
    Offset,
    Position,
    Issuer,
    Owner,
    Parent,
    Resume,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub struct Error {
    pub offset: usize,
    pub reason: Invalid,
}

#[derive(Default)]
struct Claims<K> {
    previous: HashMap<K, Occurrence<K>>,
    owners: HashMap<K, K>,
    issuers: HashSet<K>,
    commitments: HashSet<K>,
}

impl<K: Copy + Hash + Eq> Claims<K> {
    // Mutate a disposable suffix only. Even an omitted parent reserves a
    // commitment across the entire selection, including other streams.
    fn check<'a>(
        &self, first: usize, rows: impl ExactSizeIterator<Item = &'a Occurrence<K>>, delta: &mut Self,
    ) -> Result<Vec<bool>, Error> where K: 'a {
        let mut gaps = Vec::with_capacity(rows.len());
        for (i, row) in rows.enumerate() {
            let reject = |reason| Error { offset: first + i, reason };
            if row.position == 0 || (row.position > 1 && row.resume.is_none()) {
                return Err(reject(Invalid::Position));
            }
            if self.issuers.contains(&row.issuer) || !delta.issuers.insert(row.issuer) {
                return Err(reject(Invalid::Issuer));
            }
            let mut reserve = |id| {
                if self.commitments.contains(&id) || !delta.commitments.insert(id) {
                    return Err(reject(Invalid::Parent));
                }
                Ok(())
            };
            reserve(row.receipt)?;
            for token in row.resume.into_iter().chain(row.observed) {
                let owner = self.owners.get(&token)
                    .unwrap_or_else(|| delta.owners.entry(token).or_insert(row.stream));
                if *owner != row.stream {
                    return Err(reject(Invalid::Owner));
                }
            }
            if row.complete && row.observed.is_none() {
                return Err(reject(Invalid::Resume));
            }
            let prior = delta.previous.insert(row.stream, *row)
                .or_else(|| self.previous.get(&row.stream).copied());
            if let Some(prior) = prior {
                if prior.position >= row.position {
                    return Err(reject(Invalid::Position));
                }
                if row.position - prior.position == 1 {
                    if row.parent != Some(prior.receipt) {
                        return Err(reject(Invalid::Parent));
                    }
                    if prior.complete && row.resume != prior.observed {
                        return Err(reject(Invalid::Resume));
                    }
                    gaps.push(false);
                    continue;
                }
            }
            if let Some(parent) = row.parent {
                if row.position == 1 {
                    return Err(reject(Invalid::Parent));
                }
                reserve(parent)?;
            }
            gaps.push(row.resume.is_some());
        }
        Ok(gaps)
    }

    fn install(&mut self, delta: Self) {
        if self.previous.is_empty() {
            *self = delta;
        } else {
            self.previous.extend(delta.previous);
            self.owners.extend(delta.owners);
            self.issuers.extend(delta.issuers);
            self.commitments.extend(delta.commitments);
        }
    }
}

/// A true bit means earlier context is missing. Such a gap is compatible
/// with an absent parent, never with a contradictory one.
pub fn gaps(rows: &[Occurrence]) -> Result<Vec<bool>, Error> {
    Claims::default().check(0, rows.iter(), &mut Claims::default())
}

/// Ordered projection of authenticated records from multiple streams.
/// Occurrence identities must be stable across appends. The application
/// assigns label bits and verifies every receipt *before* admission.
/// Only commitments, identity claims and the latest links are retained.
#[derive(Default)]
pub struct Log {
    claims: Claims<[u8; 32]>,
    index: Index,
}

impl Log {
    /// Admit the complete suffix or leave both continuity and disclosure
    /// unchanged. Offsets and errors are zero-based across all streams.
    /// Returns one gap bit per new record. Work depends on the new claims
    /// and the nodes completed by this append, amortized over the log.
    pub fn append(
        &mut self, first: usize, rows: &[(Occurrence<[u8; 32]>, u64)],
    ) -> Result<Vec<bool>, Error> {
        if first as u64 != self.index.count() || first.checked_add(rows.len()).is_none() {
            return Err(Error { offset: self.index.count() as usize, reason: Invalid::Offset });
        }
        let mut delta = Claims::default();
        let gaps = self.claims.check(first, rows.iter().map(|r| &r.0), &mut delta)?;
        self.claims.install(delta);
        for (row, labels) in rows {
            self.index.push(Record { labels: *labels, digest: row.receipt });
        }
        Ok(gaps)
    }

    /// Read selections and consistency proofs at the last accepted cut.
    pub fn index(&self) -> &Index {
        &self.index
    }
}
