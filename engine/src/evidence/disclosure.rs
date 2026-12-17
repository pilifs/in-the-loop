//! Reconstruct only the paths a peer has supplied. A hidden node at
//! height zero still withholds its record, even when its labels are known.
use super::{check, fold_cut, join, rebuild, split, Error, Index, Node, Record, Root, Selection};

pub(super) enum Detail<T> {
    Hidden,
    Shown,
    Children(T, T),
}

struct Branch {
    node: Node,
    detail: Detail<Box<Branch>>,
}

impl Branch {
    // Each incoming tree has already reproduced the same root using
    // position-bound leaves and both children's commitments at every join.
    fn merge(&mut self, other: Self) {
        debug_assert_eq!(self.node, other.node);
        match (&mut self.detail, other.detail) {
            (old @ Detail::Hidden, new) => *old = new,
            (Detail::Children(a, b), Detail::Children(x, y)) => {
                a.merge(*x);
                b.merge(*y);
            }
            _ => {}
        }
    }

    fn bounds(&self, len: u64, mask: u64) -> (u64, u64) {
        if self.node.labels & mask == 0 {
            return (0, 0);
        }
        match &self.detail {
            Detail::Hidden => (1, len),
            Detail::Shown => (0, 0),
            Detail::Children(a, b) => {
                let left = split(len);
                let (min, max) = a.bounds(left, mask);
                let (x, y) = b.bounds(len - left, mask);
                (min + x, max + y)
            }
        }
    }
}

/// A sparse index under the latest independently authenticated root. It keeps
/// commitments, never record bodies. Each accepted proof can only increase
/// coverage. Space depends on the union of disclosed paths.
pub struct Disclosure {
    count: u64,
    tree: Branch,
}

impl Disclosure {
    pub fn new(root: Root) -> Result<Self, Error> {
        if root.count == 0 {
            return Err(Error::Empty);
        }
        Ok(Self { count: root.count, tree: Branch { node: root.node, detail: Detail::Hidden } })
    }

    pub fn root(&self) -> Root {
        Root { count: self.count, node: self.tree.node }
    }

    /// Check the entire packet before retaining any of it. A malformed
    /// overlap or trailing node leaves the existing view unchanged.
    pub fn include(&mut self, shown: &[(u64, Record)], hidden: &[Node]) -> Result<(), Error> {
        let (tree, _) = self.root().fold(shown, hidden, |node, detail| {
            Box::new(Branch { node, detail })
        })?;
        self.tree.merge(*tree);
        Ok(())
    }

    /// Minimum and maximum number of still-hidden records carrying any
    /// requested bit. Each matching hidden subtree contains at least one
    /// matching record and at most its length. These are publisher labels.
    pub fn bounds(&self, mask: u64) -> (u64, u64) {
        self.tree.bounds(self.count, mask)
    }

    /// Derive the same hypothetical root and label totals as [Index::revise].
    /// Reject the first replacement outside the authenticated openings.
    /// The result carries no publisher signature. The original view, including
    /// its ability to follow the publisher's next update, stays intact.
    pub fn revise(&self, replacements: &[(u64, Record)], totals: &[u64])
        -> Result<(Root, Vec<u64>), Error>
    {
        super::revision::revise(&self.tree, self.count, replacements, totals)
    }

    /// As [Index::select_after], using just the authenticated openings.
    /// Return the earliest missing range needed for the edits or the query.
    pub fn select_after(
        &self, replacements: &[(u64, Record)], totals: &[u64], mask: u64, first: bool,
    ) -> Result<super::Revision, Error> {
        super::revision::select_after(&self.tree, self.count, replacements, totals, mask, first)
    }

    /// The same minimal selection as [Index::select], or the first
    /// [Error::Withheld] range that prevents answering the whole request.
    pub fn select(&self, labels: u64, positions: &[u64]) -> Result<Selection, Error> {
        (&self.tree).query(self.count, labels, positions, false)
    }

    /// Later hidden matches cannot prevent proving the first occurrence.
    pub fn first(&self, mask: u64) -> Result<Selection, Error> {
        (&self.tree).query(self.count, mask, &[], true)
    }
}

// Navigate dense and sparse commitments identically. Once a query can
// skip a subtree, emit just that commitment even if it was once disclosed.
pub(super) trait View: Copy {
    fn node(self, start: u64, len: u64) -> Node;
    fn detail(self) -> Detail<Self>;

    fn query(self, count: u64, mask: u64, positions: &[u64], first: bool) -> Result<Selection, Error> {
        check(count, positions.iter().copied())?;
        let mut out = Selection::default();
        self.visit(0, count, mask, positions, if first { 1 } else { usize::MAX }, &mut out)?;
        Ok(out)
    }

    fn visit(self, start: u64, len: u64, mask: u64, positions: &[u64], limit: usize,
             out: &mut Selection) -> Result<(), Error> {
        if positions.is_empty() {
            let node = self.node(start, len);
            if mask & node.labels == 0 || out.positions.len() >= limit {
                out.hidden.push(node);
                return Ok(());
            }
        }
        let (a, b) = match self.detail() {
            Detail::Hidden => return Err(Error::Withheld { start, len }),
            _ if len == 1 => {
                out.positions.push(start);
                return Ok(());
            }
            Detail::Children(a, b) => (a, b),
            Detail::Shown => return Err(Error::Shape),
        };
        let left = split(len);
        let mid = positions.partition_point(|&pos| pos < start + left);
        a.visit(start, left, mask, &positions[..mid], limit, out)?;
        b.visit(start + left, len - left, mask, &positions[mid..], limit, out)
    }
}

impl View for &Index {
    fn node(self, start: u64, len: u64) -> Node { self.subtree(start, len) }
    fn detail(self) -> Detail<Self> { Detail::Children(self, self) }
}

impl View for &Branch {
    fn node(self, _: u64, _: u64) -> Node { self.node }
    fn detail(self) -> Detail<Self> {
        match &self.detail {
            Detail::Hidden => Detail::Hidden,
            Detail::Shown => Detail::Shown,
            Detail::Children(a, b) => Detail::Children(a, b),
        }
    }
}

impl Index {
    /// Open every match in the suffix after an earlier nonempty cut. The
    /// path authenticates the old root as well as the selected new records.
    /// With a zero mask it is exactly [Index::consistency].
    pub fn since(&self, count: u64, mask: u64) -> Result<Selection, Error> {
        let mut update = Selection::default();
        fold_cut(self.count(), count, &mut |start, len| {
            let node = self.subtree(start, len);
            if start < count || node.labels & mask == 0 {
                update.hidden.push(node);
            } else {
                self.visit(start, len, mask, &[], usize::MAX, &mut update)?;
            }
            Ok(node)
        })?;
        Ok(update)
    }
}

impl Disclosure {
    /// Authenticate a whole suffix before advancing this sparse view.
    /// Only the specified labels in the suffix must be complete. Unopened
    /// earlier matches remain withheld. Retain all previous openings.
    pub fn advance(
        &mut self, next: Root, mask: u64, shown: &[(u64, Record)], hidden: &[Node],
    ) -> Result<(), Error> {
        let cut = self.count;
        check(next.count, shown.iter().map(|r| r.0))?;
        if shown.iter().any(|(i, r)| *i < cut || r.labels & mask == 0) {
            return Err(Error::Position);
        }
        // Reconstruct only the disjoint blocks on either side of the
        // cut. An unchanged block contributes one commitment to both
        // roots, regardless of the reader's existing disclosure.
        let mut rest = hidden.iter().copied();
        let mut rows = shown;
        let mut blocks = Vec::new();
        let pair = fold_cut(next.count, cut, &mut |start, len| {
            let n = rows.partition_point(|r| r.0 < start + len);
            let (prefix, tail) = rows.split_at(n);
            rows = tail;
            let (node, omitted, tree) = rebuild(start, len, prefix, &mut rest, &mut |node, detail| {
                Box::new(Branch { node, detail })
            })?;
            if start >= cut && omitted & mask != 0 {
                return Err(Error::Mismatch);
            }
            blocks.push(tree);
            Ok(node)
        })?;
        if rest.next().is_some() || !rows.is_empty() { return Err(Error::Shape); }
        if pair != (self.tree.node, next.node) { return Err(Error::Mismatch); }

        // No more fallible reads. Move old branches across the new right
        // spine. Collapse wholly hidden joins to bound a quiet subscription.
        let old = std::mem::replace(&mut self.tree, Branch { node: next.node, detail: Detail::Hidden });
        self.tree = *graft(next.count, cut, Some(Box::new(old)), &mut blocks.into_iter());
        self.count = next.count;
        Ok(())
    }
}

fn graft(
    len: u64, cut: u64, previous: Option<Box<Branch>>, blocks: &mut impl Iterator<Item = Box<Branch>>,
) -> Box<Branch> {
    if cut == 0 || cut == len {
        let block = blocks.next().expect("one verified block per cut boundary");
        return previous.unwrap_or(block);
    }
    let left = split(len);
    let (a, b) = if cut <= left {
        (previous, None)
    } else {
        match previous.map(|old| old.detail) {
            Some(Detail::Children(a, b)) => (Some(a), Some(b)),
            _ => (None, None),
        }
    };
    let first = graft(left, left.min(cut), a, blocks);
    let last = graft(len - left, cut.saturating_sub(left), b, blocks);
    let node = join(first.node, last.node);
    let detail = if matches!((&first.detail, &last.detail), (Detail::Hidden, Detail::Hidden)) {
        Detail::Hidden
    } else {
        Detail::Children(first, last)
    };
    Box::new(Branch { node, detail })
}
