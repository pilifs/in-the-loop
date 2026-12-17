//! A rebuildable commitment to an ordered, labelled projection. The caller
//! chooses the encoding and privacy of each record and authenticates the
//! complete [Root] with the schema, stream and cut to which it belongs.
//! Matching is relative to the committed labels. Only a complete replay can
//! audit how the publisher classified the records it did not show.

use super::sha256;

type Hash = [u8; 32];

/// Opaque commitment supplied by the application. Label bits can overlap.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Record {
    pub labels: u64,
    pub digest: Hash,
}

/// A hidden subtree reveals the union of its labels, even at a single leaf.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Node {
    pub labels: u64,
    pub digest: Hash,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Root {
    pub count: u64,
    pub node: Node,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    Empty,
    Position,
    Shape,
    Mismatch,
}

#[derive(Debug, Default)]
pub struct Selection {
    /// Sorted zero-based positions. Supply the original records separately.
    pub positions: Vec<u64>,
    /// Maximal omitted ranges in left-to-right order.
    pub hidden: Vec<Node>,
}

fn leaf(offset: u64, record: Record) -> Node {
    let mut data = [0; 49];
    data[1..9].copy_from_slice(&offset.to_be_bytes());
    data[9..17].copy_from_slice(&record.labels.to_be_bytes());
    data[17..].copy_from_slice(&record.digest);
    Node { labels: record.labels, digest: sha256(&data) }
}

fn join(left: Node, right: Node) -> Node {
    // Commit to both child masks. Binding only their union would allow
    // moving a matching label from a hidden sibling to an exposed record.
    let mut data = [1; 81];
    data[1..9].copy_from_slice(&left.labels.to_be_bytes());
    data[9..41].copy_from_slice(&left.digest);
    data[41..49].copy_from_slice(&right.labels.to_be_bytes());
    data[49..].copy_from_slice(&right.digest);
    Node { labels: left.labels | right.labels, digest: sha256(&data) }
}

// All spans are non-empty and aligned. The right edge need not be full.
fn split(len: u64) -> u64 {
    1 << (len - 1).ilog2()
}

fn check(count: u64, positions: impl Iterator<Item = u64>) -> Result<(), Error> {
    if count == 0 {
        return Err(Error::Empty);
    }
    let mut next = 0;
    for pos in positions {
        if pos < next || pos >= count {
            return Err(Error::Position);
        }
        next = pos + 1;
    }
    Ok(())
}

/// Completed aligned subtrees only. Appending n records builds fewer than
/// 2n nodes. No record bodies or earlier ragged roots are retained.
#[derive(Default)]
pub struct Index {
    levels: Vec<Vec<Node>>,
}

impl Index {
    pub fn count(&self) -> u64 {
        self.levels.first().map_or(0, |rows| rows.len() as u64)
    }

    pub fn push(&mut self, record: Record) {
        let mut node = leaf(self.count(), record);
        for level in &mut self.levels {
            level.push(node);
            if level.len() % 2 != 0 {
                return;
            }
            node = join(level[level.len() - 2], node);
        }
        self.levels.push(vec![node]);
    }

    fn subtree(&self, start: u64, len: u64) -> Node {
        if len.is_power_of_two() {
            return self.levels[len.ilog2() as usize][(start / len) as usize];
        }
        let left = split(len);
        join(self.subtree(start, left), self.subtree(start + left, len - left))
    }

    pub fn root(&self) -> Result<Root, Error> {
        let count = self.count();
        if count == 0 {
            return Err(Error::Empty);
        }
        Ok(Root { count, node: self.subtree(0, count) })
    }

    /// Open every occurrence of any requested bit plus specific positions.
    /// Empty selections are useful for checking negative results.
    pub fn select(&self, labels: u64, positions: &[u64]) -> Result<Selection, Error> {
        check(self.count(), positions.iter().copied())?;
        let mut out = Selection::default();
        self.visit(0, self.count(), labels, positions, &mut out);
        Ok(out)
    }

    fn visit(&self, start: u64, len: u64, labels: u64, positions: &[u64], out: &mut Selection) {
        if positions.is_empty() {
            let node = self.subtree(start, len);
            if labels & node.labels == 0 {
                out.hidden.push(node);
                return;
            }
        }
        if len == 1 {
            out.positions.push(start);
            return;
        }
        let left = split(len);
        let boundary = start + left;
        let mid = positions.partition_point(|&pos| pos < boundary);
        self.visit(start, left, labels, &positions[..mid], out);
        self.visit(boundary, len - left, labels, &positions[mid..], out);
    }

    /// A compact consistency path from a non-empty earlier cut. The caller
    /// must independently authenticate both cuts, including their counts.
    pub fn consistency(&self, count: u64) -> Result<Vec<Node>, Error> {
        let mut nodes = Vec::new();
        fold_cut(self.count(), count, &mut |start, len| {
            let node = self.subtree(start, len);
            nodes.push(node);
            Ok(node)
        })?;
        Ok(nodes)
    }
}

impl FromIterator<Record> for Index {
    fn from_iter<T: IntoIterator<Item = Record>>(records: T) -> Self {
        let mut index = Self::default();
        for record in records {
            index.push(record);
        }
        index
    }
}

impl Root {
    /// Check exact membership and return the union of all hidden labels.
    /// A required mask is fully covered iff it has no bit in this union.
    /// Work and storage depend on the supplied evidence, never a table
    /// allocated to the publisher's claimed count.
    pub fn verify(&self, shown: &[(u64, Record)], hidden: &[Node]) -> Result<u64, Error> {
        check(self.count, shown.iter().map(|r| r.0))?;
        let mut rest = hidden.iter().copied();
        let (root, omitted) = rebuild(0, self.count, shown, &mut rest)?;
        if rest.next().is_some() {
            return Err(Error::Shape);
        }
        if root != self.node {
            return Err(Error::Mismatch);
        }
        Ok(omitted)
    }

    pub fn verify_prefix(&self, earlier: Root, proof: &[Node]) -> Result<(), Error> {
        let mut rest = proof.iter().copied();
        let pair = fold_cut(self.count, earlier.count, &mut |_, _| rest.next().ok_or(Error::Shape))?;
        if rest.next().is_some() {
            return Err(Error::Shape);
        }
        if pair != (earlier.node, self.node) {
            return Err(Error::Mismatch);
        }
        Ok(())
    }
}

fn rebuild(start: u64, len: u64, shown: &[(u64, Record)], hidden: &mut impl Iterator<Item = Node>)
    -> Result<(Node, u64), Error>
{
    if shown.is_empty() {
        let node = hidden.next().ok_or(Error::Shape)?;
        return Ok((node, node.labels));
    }
    if len == 1 {
        return Ok((leaf(start, shown[0].1), 0));
    }
    let left = split(len);
    let boundary = start + left;
    let mid = shown.partition_point(|r| r.0 < boundary);
    let (a, x) = rebuild(start, left, &shown[..mid], hidden)?;
    let (b, y) = rebuild(boundary, len - left, &shown[mid..], hidden)?;
    Ok((join(a, b), x | y))
}

// Only descend on the path that straddles the old boundary. Reuse each
// unchanged range in both folds. No supplied length or direction fields.
fn fold_cut(len: u64, count: u64, read: &mut impl FnMut(u64, u64) -> Result<Node, Error>)
    -> Result<(Node, Node), Error>
{
    fn visit(start: u64, len: u64, cut: u64, read: &mut impl FnMut(u64, u64) -> Result<Node, Error>)
        -> Result<(Node, Node), Error>
    {
        if len == cut {
            let node = read(start, len)?;
            return Ok((node, node));
        }
        let left = split(len);
        if cut <= left {
            let (old, new) = visit(start, left, cut, read)?;
            Ok((old, join(new, read(start + left, len - left)?)))
        } else {
            let base = read(start, left)?;
            let (old, new) = visit(start + left, len - left, cut - left, read)?;
            Ok((join(base, old), join(base, new)))
        }
    }
    if count == 0 || count > len {
        return Err(Error::Position);
    }
    visit(0, len, count, read)
}

impl Index {
    /// Length of the longest common ordered prefix. Check only complete
    /// aligned subtrees. A failed probe halves the next stride, a successful
    /// one skips that entire block. No records are decoded or hashed here.
    pub fn common_prefix(&self, other: &Self) -> u64 {
        self.prefix(self.count().min(other.count()), |start, size, node| {
            node == other.subtree(start, size)
        })
    }

    /// Select the first position carrying any requested label. An absent
    /// match has a single hidden root, as in an ordinary empty selection.
    pub fn first(&self, mask: u64) -> Result<Selection, Error> {
        let end = self.prefix(self.count(), |_, _, node| mask & node.labels == 0);
        let position = (end < self.count()).then_some(end);
        self.select(0, position.as_slice())
    }

    // Accept aligned blocks from left to right. Both predicates are
    // monotone: an accepted block has only accepted descendants.
    fn prefix(&self, length: u64, accept: impl Fn(u64, u64, Node) -> bool) -> u64 {
        let mut start = 0;
        if length != 0 {
            for bit in (0..=length.ilog2()).rev() {
                let size = 1u64 << bit;
                if size <= length - start && accept(start, size, self.subtree(start, size)) {
                    start += size;
                }
            }
        }
        start
    }
}

/// One position opened by selecting that position alone with a zero mask.
/// For a history ending exactly there, supply no record and no hidden nodes.
#[derive(Clone, Copy, Debug, Default)]
pub struct Boundary<'a> {
    pub record: Option<Record>,
    pub hidden: &'a [Node],
}

impl Root {
    /// Verify exactly the earliest match, or its absence. Return *all*
    /// omitted labels, including matches later in the same history.
    pub fn verify_first(
        &self, mask: u64, shown: &[(u64, Record)], hidden: &[Node],
    ) -> Result<u64, Error> {
        if shown.len() > 1 {
            return Err(Error::Shape);
        }
        let omitted = self.verify(shown, hidden)?;
        let complete = match shown.first() {
            None => omitted & mask == 0,
            Some((position, row)) => {
                row.labels & mask != 0 && preceding(hidden, *position).iter().all(|n| n.labels & mask == 0)
            }
        };
        if !complete {
            return Err(Error::Mismatch);
        }
        Ok(omitted)
    }

    fn before(&self, position: u64, proof: Boundary<'_>) -> Result<Option<Node>, Error> {
        if self.count == 0 || position > self.count {
            return Err(Error::Position);
        }
        if position == self.count {
            if proof.record.is_some() || !proof.hidden.is_empty() {
                return Err(Error::Shape);
            }
            return Ok(Some(self.node));
        }
        let record = proof.record.ok_or(Error::Shape)?;
        self.verify(&[(position, record)], proof.hidden)?;
        // Fold from the right to recover the ragged root of the preceding cut.
        Ok(preceding(proof.hidden, position).iter().rev().copied()
            .reduce(|right, left| join(left, right)))
    }

    /// Check both membership paths, equality of *all* preceding records,
    /// and that this is a difference or the shared end of both histories.
    /// The two complete roots must be pinned independently by the caller.
    pub fn verify_boundary(
        &self, peer: Root, position: u64, left: Boundary<'_>, right: Boundary<'_>,
    ) -> Result<(), Error> {
        let a = self.before(position, left)?;
        let b = peer.before(position, right)?;
        if a != b || (left.record.is_some() && left.record == right.record) {
            return Err(Error::Mismatch);
        }
        Ok(())
    }
}

// After verifying a single opening, left siblings occur first in descending
// order of span length, one for each set bit in the position.
fn preceding(hidden: &[Node], position: u64) -> &[Node] {
    &hidden[..position.count_ones() as usize]
}
