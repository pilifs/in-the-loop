//! The value of each single experiment, before observing any result.
//! Consider only paths from edits. A match helps precisely when every
//! such path to a complete claim crosses the offered output.
use super::{Forks, Invalid, BASE, CHANGE, EDIT, GAP, INHERITED};
use crate::dependencies::Error;

#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SingleMatches {
    pub changed: Vec<u32>,
    pub withheld: Vec<u32>,
    pub outputs: Vec<u32>,
    /// All required observations for each claim. Omit claims lacking
    /// primary evidence or use an empty list for them.
    pub claims: Vec<Vec<u32>>,
}

// Only offered cuts need a node in the dominator tree. Zero is a
// synthetic root above all edits. Use binary lifting to join long paths.
struct Cuts {
    depth: Vec<usize>,
    up: Vec<Vec<usize>>,
}

impl Cuts {
    fn new(n: usize) -> Self {
        let levels = (usize::BITS - n.leading_zeros()).max(1) as usize;
        Self { depth: vec![0; n + 1], up: vec![vec![0; n + 1]; levels] }
    }

    fn attach(&mut self, child: usize, parent: usize) {
        self.depth[child] = self.depth[parent] + 1;
        self.up[0][child] = parent;
        for i in 1..self.up.len() {
            self.up[i][child] = self.up[i - 1][self.up[i - 1][child]];
        }
    }

    fn common(&self, mut a: usize, mut b: usize) -> usize {
        if self.depth[a] < self.depth[b] { std::mem::swap(&mut a, &mut b); }
        let difference = self.depth[a] - self.depth[b];
        for (i, row) in self.up.iter().enumerate() {
            if difference & (1 << i) != 0 { a = row[a]; }
        }
        if a == b { return a; }
        for row in self.up.iter().rev() {
            if row[a] != row[b] {
                a = row[a];
                b = row[b];
            }
        }
        self.up[0][a]
    }
}

impl Forks {
    /// Number of reopened claims each output could restore on its own.
    /// An unaffected or incomplete reference earns zero. A direct edit to
    /// an output cannot be undone by matching that same output.
    pub fn single_matches(&mut self, q: &SingleMatches) -> Result<Vec<usize>, Invalid> {
        self.reset();
        self.spread(&q.withheld, GAP, GAP)?;
        self.spread(&q.changed, EDIT, INHERITED)?;
        let n = self.children.len();
        let mut offers = vec![0; n];
        for (pos, &id) in q.outputs.iter().enumerate() {
            let i = id as usize;
            let pin = self.bytes.get(i).ok_or(Invalid::Graph(Error::Unknown(id)))?;
            if pin.is_none() { return Err(Invalid::NotBytes(id)); }
            if offers[i] != 0 { return Err(Invalid::Duplicate(id)); }
            if self.marks[i] & EDIT != 0 { return Err(Invalid::Unsupported(id)); }
            offers[i] = pos + 1;
        }

        // Sweep the affected subgraph in dependency order. Each direct
        // edit starts a new path, even when another edit precedes it.
        let mut cuts = Cuts::new(q.outputs.len());
        let mut degree = vec![0usize; n];
        let mut nearest = vec![None; n];
        let mut order = vec![];
        for &id in &self.touched {
            let i = id as usize;
            if self.marks[i] & CHANGE == 0 { continue; }
            if self.marks[i] & EDIT != 0 { nearest[i] = Some(0); }
            if self.marks[i] & CHANGE == EDIT { order.push(i); }
            for &child in &self.children[i] { degree[child as usize] += 1; }
        }
        let mut pos = 0;
        while pos < order.len() {
            let i = order[pos];
            pos += 1;
            let mut last = nearest[i].unwrap();
            if offers[i] != 0 {
                cuts.attach(offers[i], last);
                last = offers[i];
                nearest[i] = Some(last);
            }
            for &child in &self.children[i] {
                let j = child as usize;
                nearest[j] = Some(nearest[j].map_or(last, |other| cuts.common(other, last)));
                degree[j] -= 1;
                if degree[j] == 0 { order.push(j); }
            }
        }

        // Charge each claim once, then credit all earlier common cuts.
        let mut counts = vec![0; q.outputs.len() + 1];
        for claim in &q.claims {
            let mut last = None;
            let mut complete = true;
            for &id in claim {
                let i = id as usize;
                let mask = self.marks.get(i).ok_or(Invalid::Graph(Error::Unknown(id)))?;
                complete &= mask & (BASE | GAP) == 0;
                if let Some(cut) = nearest[i] {
                    last = Some(last.map_or(cut, |other| cuts.common(other, cut)));
                }
            }
            if let Some(cut) = last.filter(|_| complete) { counts[cut] += 1; }
        }
        for i in order.into_iter().rev() {
            let cut = offers[i];
            if cut != 0 { counts[cuts.up[0][cut]] += counts[cut]; }
        }
        Ok(counts[1..].to_vec())
    }
}
