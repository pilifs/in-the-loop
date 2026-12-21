//! Reconcile unordered, possibly overlapping copies of one ordered log.
//!
//! The importer must authenticate **every file's** byte length and SHA-256
//! independently before allowing one replay to cover another file. Supply
//! the same commitments at each verified record boundary, including framing.
//! A covered copy must be a valid prefix by construction. If validity depends
//! on EOF or on other per-file metadata, check those obligations separately.
//!
//! No particular encoding, transport, signer or finality rule is implied.
use std::cmp::Reverse;
use std::collections::HashMap;

/// A commitment to the entire file through a record, including separators.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct Cut {
    pub bytes: u64,
    pub sha256: [u8; 32],
}

/// Project a boundary from the first replay that reached it. A root has
/// one record and no parent. All indices are zero-based.
#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize)]
pub struct Point {
    pub parent: Option<usize>,
    pub copy: usize,
    pub records: usize,
}

#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct Tree {
    /// Each distinct boundary once, parent before child.
    pub points: Vec<Point>,
    /// Index of the last point for each supplied file, in input order.
    pub copies: Vec<usize>,
    /// Maximal history ends. No end is preferred on a split.
    pub tips: Vec<usize>,
    /// Parent and all immediate children at each split, shallowest first.
    pub forks: Vec<(usize, Vec<usize>)>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize)]
pub enum Error {
    Empty,
    Order,
    Boundary,
    Root,
    Parent,
    Incomplete,
}

/// Demand-driven replay. The largest unaccounted file cannot be a
/// strict prefix of any remaining file. Every requested replay therefore
/// establishes exactly one maximal path, regardless of input order.
pub struct Plan {
    copies: Vec<Cut>,
    pending: Vec<usize>,
    known: HashMap<Cut, usize>,
    points: Vec<Point>,
    tips: Vec<usize>,
    splits: Vec<(usize, usize)>,
}

impl Plan {
    pub fn new(copies: Vec<Cut>) -> Result<Self, Error> {
        if copies.is_empty() || copies.iter().any(|cut| cut.bytes == 0) {
            return Err(Error::Empty);
        }
        // Pop from the end. Break ties by digest, then first occurrence.
        let mut pending: Vec<_> = (0..copies.len()).collect();
        pending.sort_unstable_by_key(|&i| (copies[i].bytes, Reverse(copies[i].sha256), Reverse(i)));
        Ok(Self {
            copies, pending, known: HashMap::new(), points: Vec::new(), tips: Vec::new(), splits: Vec::new(),
        })
    }

    /// The original index of the next file requiring full replay.
    pub fn next_copy(&self) -> Option<usize> {
        self.pending.last().copied()
    }

    /// Admit all verified boundaries of the requested file, in order.
    /// No provisional tree escapes and an invalid path advances nothing.
    pub fn accept(&mut self, copy: usize, path: &[Cut]) -> Result<(), Error> {
        if Some(copy) != self.next_copy() {
            return Err(Error::Order);
        }
        if path.last() != Some(&self.copies[copy]) || path[0].bytes == 0
            || path.windows(2).any(|w| w[0].bytes >= w[1].bytes)
        {
            return Err(Error::Boundary);
        }
        let mut parent = None;
        let mut shared = 0;
        for &cut in path {
            if let Some(&id) = self.known.get(&cut) {
                if self.points[id].parent != parent {
                    return Err(Error::Parent);
                }
                parent = Some(id);
                shared += 1;
            } else {
                break;
            }
        }
        if shared == 0 && !self.points.is_empty() {
            return Err(Error::Root);
        }
        // A digest of a complete prefix cannot rejoin another branch.
        // Strict length growth already excludes repeats within this path.
        if path[shared..].iter().any(|cut| self.known.contains_key(cut)) {
            return Err(Error::Parent);
        }
        if let Some(id) = parent {
            self.splits.push((id, self.points.len()));
        }
        for (i, &cut) in path.iter().enumerate().skip(shared) {
            let id = self.points.len();
            self.known.insert(cut, id);
            self.points.push(Point { parent, copy, records: i + 1 });
            parent = Some(id);
        }
        self.tips.push(parent.expect("nonempty replay"));
        while self.next_copy().is_some_and(|i| self.known.contains_key(&self.copies[i])) {
            self.pending.pop();
        }
        Ok(())
    }

    /// Release the mapping only after accounting for every copy.
    pub fn finish(self) -> Result<Tree, Error> {
        if !self.pending.is_empty() {
            return Err(Error::Incomplete);
        }
        let copies = self.copies.iter().map(|cut| self.known[cut]).collect();
        // Only a branching point needs a child list. The first child
        // always immediately follows its parent in the original replay.
        let mut forks = self.splits;
        forks.sort_unstable_by_key(|&(parent, child)| (self.points[parent].records, parent, child));
        let forks = forks.chunk_by(|a, b| a.0 == b.0).map(|group| {
            let parent = group[0].0;
            let children = std::iter::once(parent + 1).chain(group.iter().map(|&(_, child)| child)).collect();
            (parent, children)
        }).collect();
        Ok(Tree { points: self.points, copies, tips: self.tips, forks })
    }
}
