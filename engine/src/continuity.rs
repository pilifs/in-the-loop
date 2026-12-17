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
    /// The stream from which this one was forked, if any. This names
    /// no particular state or position in the original stream.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub origin: Option<K>,
    pub position: u64,
    pub parent: Option<K>,
    pub resume: Option<K>,
    pub observed: Option<K>,
    pub complete: bool,
}

/// Some producers do not advance their durable position until the first
/// context is bound. Even then each signed start is a distinct occurrence.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Starts {
    #[default]
    Unique,
    RetryUnbound,
}

impl<K> Occurrence<K> {
    fn initial(&self) -> bool {
        self.position == 1 && self.resume.is_none() && self.parent.is_none()
    }

    fn unbound(&self) -> bool {
        self.initial() && !self.complete && self.observed.is_none()
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Invalid {
    Offset,
    Position,
    Issuer,
    Owner,
    Origin,
    Parent,
    Resume,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub struct Error {
    pub offset: usize,
    pub reason: Invalid,
}

/// Match omitted retries to distinct gaps, in increasing order of the
/// visible successor. A visible row at offset x, rank i, has x-i hidden
/// predecessors. Allocate the earliest free hidden rank in each interval.
/// Only consumed ranks need storage, even for a u64-sized projection.
#[derive(Default)]
struct Omissions(HashMap<u64, u64>);

impl Omissions {
    fn take(&mut self, offsets: &[u64], previous: usize, current: usize) -> bool {
        let mut start = offsets[previous] - previous as u64;
        let mut free = start;
        while let Some(&next) = self.0.get(&free) {
            free = next;
        }
        if free >= offsets[current] - current as u64 {
            return false;
        }
        while start < free {
            start = self.0.insert(start, free + 1).unwrap();
        }
        self.0.insert(free, free + 1);
        true
    }
}

#[derive(Default)]
struct Claims<K> {
    previous: HashMap<K, (usize, Occurrence<K>)>,
    owners: HashMap<K, K>,
    issuers: HashSet<K>,
    commitments: HashSet<K>,
    // Only forked families need union-find entries. Representatives
    // describe connectivity only. The exact origin stays in previous.
    families: HashMap<K, (K, u8)>,
}

impl<K: Copy + Hash + Eq> Claims<K> {
    // Each stream declares at most one origin. Before its first
    // declaration it can have children but no parent. Linking it to a
    // member of its own component would therefore close a directed cycle.
    // Union by rank bounds lookup depth without mutating the prefix.
    fn join(&self, delta: &mut HashMap<K, (K, u8)>, stream: K, origin: K) -> bool {
        let root = |mut key| loop {
            let Some(&(parent, rank)) = delta.get(&key).or_else(|| self.families.get(&key))
                else { break (key, 0) };
            if parent == key { break (key, rank); }
            key = parent;
        };
        let mut left = root(stream);
        let mut right = root(origin);
        if left.0 == right.0 { return false; }
        if left.1 < right.1 { std::mem::swap(&mut left, &mut right); }
        delta.insert(right.0, left);
        if left.1 == right.1 {
            delta.insert(left.0, (left.0, left.1 + 1));
        }
        true
    }

    // Mutate a disposable suffix only. Even an omitted parent reserves a
    // commitment across the entire selection, including other streams.
    fn check<'a>(
        &self, first: usize, rows: impl ExactSizeIterator<Item = &'a Occurrence<K>>, delta: &mut Self,
        starts: Starts, offsets: Option<&[u64]>,
    ) -> Result<Vec<bool>, Error> where K: 'a {
        let mut gaps = Vec::with_capacity(rows.len());
        let mut missing = Omissions::default();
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
            if row.complete && (row.observed.is_none()
                || row.resume.is_some() && row.resume != row.observed)
            {
                return Err(reject(Invalid::Resume));
            }
            let prior = delta.previous.insert(row.stream, (first + i, *row))
                .or_else(|| self.previous.get(&row.stream).copied());
            if let Some((previous, prior)) = prior {
                if row.origin != prior.origin {
                    return Err(reject(Invalid::Origin));
                }
                if starts == Starts::RetryUnbound && prior.unbound() {
                    // Never infer a causal parent from a repeated start.
                    // The retry remains downstream of the failed occurrence.
                    if row.initial() {
                        gaps.push(true);
                        continue;
                    }
                    // In a filtered view the successful retry may be hidden.
                    // Require space for it and reserve its unseen identity.
                    if row.position == 2 && row.parent != Some(prior.receipt)
                        && offsets.is_some_and(|at| missing.take(at, previous, i))
                    {
                        reserve(row.parent.ok_or_else(|| reject(Invalid::Parent))?)?;
                        gaps.push(true);
                        continue;
                    }
                }
                if prior.position >= row.position {
                    return Err(reject(Invalid::Position));
                }
                // A failed attempt can report the wrong context.
                // The requested binding survives even a missing close.
                let bound = prior.resume.or(prior.observed);
                if bound.is_some() && row.resume != bound {
                    return Err(reject(Invalid::Resume));
                }
                if row.position - prior.position == 1 {
                    if row.parent != Some(prior.receipt) {
                        return Err(reject(Invalid::Parent));
                    }
                    gaps.push(false);
                    continue;
                }
            } else if let Some(origin) = row.origin {
                if row.resume.is_none() || !self.join(&mut delta.families, row.stream, origin) {
                    return Err(reject(Invalid::Origin));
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
            self.families.extend(delta.families);
        }
    }
}

/// A true bit means earlier context is missing. Such a gap is compatible
/// with an absent parent, never with a contradictory one.
pub fn gaps(rows: &[Occurrence]) -> Result<Vec<bool>, Error> {
    Starts::Unique.gaps(rows, None)
}

impl Starts {
    /// For a filtered disclosure supply the authenticated, strictly
    /// increasing positions of the visible records in the original log.
    /// They can establish room for a missing retry, never its contents.
    /// Use `None` on a complete import. Error offsets index the input slice.
    pub fn gaps(self, rows: &[Occurrence], offsets: Option<&[u64]>) -> Result<Vec<bool>, Error> {
        if let Some(at) = offsets {
            if at.len() != rows.len() {
                return Err(Error { offset: at.len().min(rows.len()), reason: Invalid::Offset });
            }
            if let Some(i) = at.windows(2).position(|p| p[0] >= p[1]) {
                return Err(Error { offset: i + 1, reason: Invalid::Offset });
            }
        }
        Claims::default().check(0, rows.iter(), &mut Claims::default(), self, offsets)
    }
}

/// Ordered projection of authenticated records from multiple streams.
/// Occurrence identities must be stable across appends. The application
/// assigns label bits and verifies every receipt *before* admission.
/// Only commitments, identity claims and the latest links are retained.
#[derive(Default)]
pub struct Log {
    starts: Starts,
    claims: Claims<[u8; 32]>,
    index: Index,
}

impl Log {
    /// Choose the stream's first-position convention once for the entire log.
    pub fn new(starts: Starts) -> Self {
        Self { starts, ..Self::default() }
    }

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
        let gaps = self.claims.check(first, rows.iter().map(|r| &r.0), &mut delta, self.starts, None)?;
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
