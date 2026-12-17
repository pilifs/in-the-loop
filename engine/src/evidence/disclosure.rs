//! Reconstruct only the paths a peer has supplied. A hidden node at
//! height zero still withholds its record, even when its labels are known.
use super::{check, split, Error, Index, Node, Record, Root, Selection};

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

/// A sparse index under one independently authenticated root. It keeps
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
        self.visit(0, count, mask, positions, first, &mut out)?;
        Ok(out)
    }

    fn visit(self, start: u64, len: u64, mask: u64, positions: &[u64], first: bool,
             out: &mut Selection) -> Result<(), Error> {
        if positions.is_empty() {
            let node = self.node(start, len);
            if mask & node.labels == 0 || (first && !out.positions.is_empty()) {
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
        a.visit(start, left, mask, &positions[..mid], first, out)?;
        b.visit(start + left, len - left, mask, &positions[mid..], first, out)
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
