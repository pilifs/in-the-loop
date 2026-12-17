//! Check whether one transfer is necessary. Only the ancestors of its
//! original inputs (including alternative sources) can answer that question.
//! Reset just those counters before considering the next transfer.
use super::{Forks, BASE, EDIT, GAP};

pub(super) struct Grounding<'a> {
    index: &'a Forks,
    parents: Vec<Vec<u32>>,
    supplier: Vec<Option<u32>>,
    dependents: Vec<Vec<(u32, bool)>>,
    left: Vec<usize>,
    visited: Vec<u32>,
    ready: Vec<u32>,
}

impl<'a> Grounding<'a> {
    pub fn new(index: &'a Forks, pairs: &[(u32, u32)]) -> Self {
        let n = index.children.len();
        let mut parents = vec![Vec::new(); n];
        for (id, children) in index.children.iter().enumerate() {
            for &c in children { parents[c as usize].push(id as u32); }
        }
        let mut supplier = vec![None; n];
        let dependents = vec![Vec::new(); n];
        for &(target, source) in pairs {
            supplier[target as usize] = Some(source);
        }
        Self { index, parents, supplier, dependents, left: vec![usize::MAX; n],
               visited: Vec::new(), ready: Vec::new() }
    }

    /// During pruning the remaining edges are alternatives, and a
    /// successful deletion persists. During verification they are fixed
    /// substitutions, each tested separately against the same witness.
    pub fn without(&mut self, target: u32, optional: bool) -> bool {
        let k = target as usize;
        let previous = self.supplier[k].take();
        self.visited.push(target);
        self.left[k] = 0;
        let mut pos = 0;
        while pos < self.visited.len() {
            let i = self.visited[pos] as usize;
            pos += 1;
            if self.index.marks[i] & (BASE | GAP | EDIT) != 0 {
                self.left[i] = 1;
                continue;
            }
            let source = self.supplier[i];
            let ordinary = optional || source.is_none();
            let parents = if ordinary { self.parents[i].as_slice() } else { &[] };
            self.left[i] = if ordinary { parents.len() } else { 1 };
            if self.left[i] == 0 { self.ready.push(i as u32); }
            let required = parents.iter().map(|&id| (id, false));
            for (id, supplies) in required.chain(source.map(|id| (id, true))) {
                self.dependents[id as usize].push((i as u32, supplies));
                if self.left[id as usize] == usize::MAX {
                    self.left[id as usize] = 0;
                    self.visited.push(id);
                }
            }
        }

        pos = 0;
        while pos < self.ready.len() && self.left[k] != 0 {
            let id = self.ready[pos];
            pos += 1;
            for &(child, supplies) in &self.dependents[id as usize] {
                let needed = &mut self.left[child as usize];
                if *needed == 0 { continue; }
                *needed = if supplies { 0 } else { *needed - 1 };
                if *needed == 0 { self.ready.push(child); }
            }
        }
        let supported = self.left[k] == 0;
        if !optional || !supported { self.supplier[k] = previous; }
        for &id in &self.visited {
            self.left[id as usize] = usize::MAX;
            self.dependents[id as usize].clear();
        }
        self.visited.clear();
        self.ready.clear();
        supported
    }
}
