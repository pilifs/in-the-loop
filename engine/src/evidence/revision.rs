//! Branch a labelled projection without copying or rehashing its untouched spans.
use super::{check, join, leaf, split, Detail, Error, Index, Node, Record, Root, View};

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
}

// Keeping the populations separate avoids intermediate overflow even on
// a sparse view with u64::MAX positions and a label moving between leaves.
struct Changes {
    retained: Vec<u64>,
    added: [u64; 64],
    unchanged: u64,
}

pub(super) fn revise(
    view: impl View, count: u64, edits: &[(u64, Record)], totals: &[u64],
) -> Result<(Root, Vec<u64>), Error> {
    check(count, edits.iter().map(|e| e.0))?;
    if totals.len() > 64 { return Err(Error::Shape); }
    let mut changes = Changes { retained: totals.to_vec(), added: [0; 64], unchanged: 0 };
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

impl Changes {
    fn apply(&mut self, view: impl View, start: u64, len: u64, edits: &[(u64, Record)])
        -> Result<Node, Error>
    {
        if edits.is_empty() {
            let node = view.node(start, len);
            self.unchanged |= node.labels;
            return Ok(node);
        }
        let (a, b) = match view.detail() {
            Detail::Hidden => return Err(Error::Withheld { start, len }),
            _ if len == 1 => {
                let new = edits[0].1;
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
