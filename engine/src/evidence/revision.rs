//! Branch a labelled projection without copying or rehashing its untouched spans.
use super::{check, join, leaf, split, Detail, Error, Index, Node, Record, Root, Selection, View};

/// One opening for two roots. Supply the original records at all proof
/// positions to authenticate the parent. Substitute the edits at the same
/// positions to check the candidate against the very same hidden nodes.
#[derive(Debug, PartialEq, Eq)]
pub struct Revision {
    pub root: Root,
    pub totals: Vec<u64>,
    /// Only the requested matches on the candidate, in increasing order.
    pub matches: Vec<u64>,
    /// The union of the replacements and matches, each opened once.
    pub proof: Selection,
}

impl Index {
    /// Replace records in strictly increasing position order without changing
    /// this index. Pass counts for the low label bits in bit order, or an
    /// empty slice for just the root. Counts are caller claims. We check
    /// them against the replaced leaves and the union of unchanged labels,
    /// without scanning those subtrees to recount them.
    pub fn revise(&self, replacements: &[(u64, Record)], totals: &[u64])
        -> Result<(Root, Vec<u64>), Error>
    {
        revise(self, self.count(), replacements, totals)
    }

    /// Select any label in the mask after [Self::revise]. With `first`
    /// stop at the earliest candidate match. Even then the proof includes
    /// *every* edited position. With mask zero it opens just the edits.
    pub fn select_after(
        &self, replacements: &[(u64, Record)], totals: &[u64], mask: u64, first: bool,
    ) -> Result<Revision, Error> {
        select_after(self, self.count(), replacements, totals, mask, first)
    }
}

struct Query {
    mask: u64,
    first: bool,
    matches: Vec<u64>,
    proof: Selection,
}

impl Query {
    fn unchanged(&mut self, view: impl View, start: u64, len: u64, node: Node) -> Result<(), Error> {
        if self.mask & node.labels == 0 {
            self.proof.hidden.push(node);
        } else {
            // Earlier edited positions in the proof need not have matched.
            let old = self.proof.positions.len();
            let limit = if self.first { old + 1 } else { usize::MAX };
            view.visit(start, len, self.mask, &[], limit, &mut self.proof)?;
            self.matches.extend_from_slice(&self.proof.positions[old..]);
            if self.first { self.mask = 0; }
        }
        Ok(())
    }

    fn changed(&mut self, position: u64, labels: u64) {
        self.proof.positions.push(position);
        if self.mask & labels != 0 {
            self.matches.push(position);
            if self.first { self.mask = 0; }
        }
    }
}

pub(super) fn select_after(
    view: impl View, count: u64, edits: &[(u64, Record)], totals: &[u64], mask: u64, first: bool,
) -> Result<Revision, Error> {
    let mut query = Query { mask, first, matches: Vec::new(), proof: Selection::default() };
    let (root, totals) = evaluate(view, count, edits, totals, Some(&mut query))?;
    Ok(Revision { root, totals, matches: query.matches, proof: query.proof })
}

// Keeping the populations separate avoids intermediate overflow even on
// a sparse view with u64::MAX positions and a label moving between leaves.
struct Changes<'a> {
    retained: Vec<u64>,
    added: [u64; 64],
    unchanged: u64,
    query: Option<&'a mut Query>,
}

pub(super) fn revise(
    view: impl View, count: u64, edits: &[(u64, Record)], totals: &[u64],
) -> Result<(Root, Vec<u64>), Error> {
    evaluate(view, count, edits, totals, None)
}

fn evaluate(
    view: impl View, count: u64, edits: &[(u64, Record)], totals: &[u64], query: Option<&mut Query>,
) -> Result<(Root, Vec<u64>), Error> {
    check(count, edits.iter().map(|e| e.0))?;
    if totals.len() > 64 { return Err(Error::Shape); }
    let mut changes = Changes { retained: totals.to_vec(), added: [0; 64], unchanged: 0, query };
    let node = changes.apply(view, 0, count, edits)?;
    let remaining = count - edits.len() as u64;
    for (i, total) in changes.retained.iter_mut().enumerate() {
        if *total > remaining || (*total != 0) != (changes.unchanged & (1 << i) != 0) {
            return Err(Error::Mismatch);
        }
        *total += changes.added[i];
    }
    Ok((Root { count, node }, changes.retained))
}

impl Changes<'_> {
    fn apply(&mut self, view: impl View, start: u64, len: u64, edits: &[(u64, Record)])
        -> Result<Node, Error>
    {
        if edits.is_empty() {
            let node = view.node(start, len);
            self.unchanged |= node.labels;
            if let Some(query) = &mut self.query {
                query.unchanged(view, start, len, node)?;
            }
            return Ok(node);
        }
        let (a, b) = match view.detail() {
            Detail::Hidden => return Err(Error::Withheld { start, len }),
            _ if len == 1 => {
                let new = edits[0].1;
                if let Some(query) = &mut self.query {
                    query.changed(start, new.labels);
                }
                if !self.retained.is_empty() {
                    let old = view.node(start, 1);
                    let mut bits = old.labels | new.labels;
                    while bits != 0 {
                        let i = bits.trailing_zeros() as usize;
                        if i >= self.retained.len() { break; }
                        self.retained[i] = self.retained[i].checked_sub((old.labels >> i) & 1)
                            .ok_or(Error::Mismatch)?;
                        self.added[i] += (new.labels >> i) & 1;
                        bits &= bits - 1;
                    }
                }
                return Ok(leaf(start, new));
            }
            Detail::Children(a, b) => (a, b),
            Detail::Shown => return Err(Error::Shape),
        };
        let left = split(len);
        let mid = edits.partition_point(|e| e.0 < start + left);
        let first = self.apply(a, start, left, &edits[..mid])?;
        let last = self.apply(b, start + left, len - left, &edits[mid..])?;
        Ok(join(first, last))
    }
}
