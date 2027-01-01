//! Immutable dependency projection. Vertices are dense occurrence IDs, never
//! names of policies or workflows. Each edge points at a required input.
//! External observations can refer to the same projection in different sets.

pub mod closure;
pub mod forks;
pub mod impact;
pub mod limits;
pub mod partition;
pub mod scope;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Error {
    Unknown(u32),
    Cycle,
    TooLarge,
}

/// Count 64 populations side by side, with a bit plane per count bit.
/// Static graphs have at most u32::MAX observations. A growing stream
/// uses the full width of a journal offset.
pub(crate) struct Populations<const BITS: usize>([u64; BITS]);

pub(crate) type Counts = Populations<32>;

impl<const BITS: usize> Default for Populations<BITS> {
    fn default() -> Self { Self([0; BITS]) }
}

impl<const BITS: usize> Populations<BITS> {
    pub(crate) fn add(&mut self, mut mask: u64) {
        for word in &mut self.0 {
            if mask == 0 { break; }
            let carry = mask & *word;
            *word ^= mask;
            mask = carry;
        }
    }

    // Each set bit must retract one earlier, still counted occurrence.
    #[cfg(feature = "analysis")]
    pub(crate) fn remove(&mut self, mut mask: u64) {
        for word in &mut self.0 {
            if mask == 0 { return; }
            let borrow = mask & !*word;
            *word ^= mask;
            mask = borrow;
        }
        assert_eq!(mask, 0, "unmatched retraction");
    }

    pub(crate) fn total(&self, bit: usize) -> u64 {
        self.0.iter().rev().fold(0, |n, word| (n << 1) | ((word >> bit) & 1))
    }
}

impl Counts {
    pub(crate) fn get(&self, bit: usize) -> usize {
        self.total(bit) as usize
    }
}

/// One alternative. Active roots have no changed ancestor. The counts
/// are over reached observations, once per occurrence and selected label.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Frontier<const N: usize> {
    pub active: usize,
    pub reached: [usize; N],
}

/// A forest needs just the number of remaining children at each vertex.
/// Its single parent link suffices to advance the queue. This specialization
/// avoids allocating adjacency lists on the common single-input path.
#[cfg(feature = "analysis")]
pub(crate) fn leaves_first(
    len: usize, parent: impl Fn(usize) -> Option<u32>,
) -> Result<Vec<u32>, Error> {
    u32::try_from(len).map_err(|_| Error::TooLarge)?;
    let mut count = vec![0u32; len];
    for id in (0..len).filter_map(&parent) {
        *count.get_mut(id as usize).ok_or(Error::Unknown(id))? += 1;
    }
    let mut order = Vec::with_capacity(len);
    order.extend((0..len as u32).filter(|&i| count[i as usize] == 0));
    for i in 0..len {
        let id = *order.get(i).ok_or(Error::Cycle)?;
        if let Some(p) = parent(id as usize) {
            count[p as usize] -= 1;
            if count[p as usize] == 0 {
                order.push(p);
            }
        }
    }
    Ok(order)
}

/// A primary witness. A source points to itself. Other vertices point
/// to a direct input and carry the source and first marker on its path.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Cause {
    pub source: u32,
    pub via: u32,
    pub first: Option<u32>,
}

/// Parents are contiguous in topological order. Only construction needs
/// successors. Preserve declaration order for deterministic shortest paths.
#[derive(Debug)]
pub struct Graph {
    order: Vec<u32>,
    offsets: Vec<usize>,
    parents: Vec<u32>,
}

impl Graph {
    /// Stable FIFO ordering. Initially ready vertices follow first mention
    /// (including a forward reference), successors follow declaration order.
    pub fn new(inputs: &[Vec<u32>]) -> Result<Self, Error> {
        let n = inputs.len();
        u32::try_from(n).map_err(|_| Error::TooLarge)?;
        let mut remaining: Vec<_> = inputs.iter().map(Vec::len).collect();
        let mut children = vec![Vec::new(); n];
        let mut order = Vec::with_capacity(n);
        let mut seen = vec![false; n];
        for (i, row) in inputs.iter().enumerate() {
            for id in std::iter::once(i as u32).chain(row.iter().copied()) {
                let k = id as usize;
                if k >= n {
                    return Err(Error::Unknown(id));
                }
                if remaining[k] == 0 && !seen[k] {
                    order.push(id);
                    seen[k] = true;
                }
            }
            for &parent in row {
                children[parent as usize].push(i as u32);
            }
        }
        let mut offsets = Vec::with_capacity(n + 1);
        let mut parents = Vec::new();
        offsets.push(0);
        for i in 0..n {
            let id = *order.get(i).ok_or(Error::Cycle)? as usize;
            parents.extend_from_slice(&inputs[id]);
            offsets.push(parents.len());
            for &child in &children[id] {
                let count = &mut remaining[child as usize];
                *count -= 1;
                if *count == 0 {
                    order.push(child);
                }
            }
        }
        Ok(Self { order, offsets, parents })
    }

    /// Group every connected occurrence into one slot, ignoring direction.
    /// Even a join late in the tape must put both earlier paths together.
    /// The externally visible numbering follows first occurrence order.
    pub fn components(&self) -> Vec<u32> {
        fn root(forest: &mut [u32], mut id: u32) -> u32 {
            while forest[id as usize] != id {
                let parent = forest[id as usize];
                forest[id as usize] = forest[parent as usize];
                id = parent;
            }
            id
        }

        let n = self.order.len();
        let mut forest: Vec<_> = (0..n as u32).collect();
        let mut rank = vec![0u8; n];
        for (id, parents) in self.rows() {
            let mut a = root(&mut forest, id as u32);
            for &parent in parents {
                let mut b = root(&mut forest, parent);
                if a == b { continue; }
                if rank[a as usize] < rank[b as usize] {
                    std::mem::swap(&mut a, &mut b);
                }
                forest[b as usize] = a;
                if rank[a as usize] == rank[b as usize] {
                    rank[a as usize] += 1;
                }
            }
        }

        let mut slots = vec![u32::MAX; n];
        let mut next = 0;
        (0..n as u32).map(|id| {
            let slot = &mut slots[root(&mut forest, id) as usize];
            if *slot == u32::MAX {
                *slot = next;
                next += 1;
            }
            *slot
        }).collect()
    }

    pub fn order(&self) -> &[u32] {
        &self.order
    }

    fn index(&self, id: u32) -> Result<usize, Error> {
        if (id as usize) < self.order.len() {
            Ok(id as usize)
        } else {
            Err(Error::Unknown(id))
        }
    }

    fn rows(&self) -> impl DoubleEndedIterator<Item = (usize, &[u32])> {
        self.order.iter().enumerate().map(|(i, &id)| {
            (id as usize, &self.parents[self.offsets[i]..self.offsets[i + 1]])
        })
    }

    /// The low byte marks all applicable causes, the high byte only those
    /// inherited. A direct edit can be hidden by an earlier one. A gap can
    /// coexist with either. Never discard either cause on a merge.
    pub fn propagate(&self, seeds: &[(u32, u8)]) -> Result<Vec<u16>, Error> {
        let mut marks = vec![0u16; self.order.len()];
        for &(id, mask) in seeds {
            marks[self.index(id)?] |= u16::from(mask);
        }
        self.propagate_into(&mut marks, 255);
        Ok(marks)
    }

    fn propagate_into(&self, marks: &mut [u16], mask: u16) {
        for (id, parents) in self.rows() {
            let mut inherited = 0;
            for &parent in parents {
                inherited |= marks[parent as usize];
            }
            inherited &= mask;
            marks[id] |= inherited | (inherited << 8);
        }
    }

    /// One deterministic explanation per affected vertex. Inherited
    /// changes take priority over local edits. At a join the first affected
    /// parent in declaration order wins, independently of visit order.
    /// Marking vertices records the first such vertex on that chosen path.
    /// No path vectors or per-edge allocations are needed.
    pub fn explain(&self, changes: &[u32], marked: &[u32]) -> Result<Vec<Option<Cause>>, Error> {
        let mut result = vec![None; self.order.len()];
        let mut markers = vec![false; self.order.len()];
        for &id in changes {
            result[self.index(id)?] = Some(Cause { source: id, via: id, first: None });
        }
        for &id in marked {
            markers[self.index(id)?] = true;
        }
        for (id, parents) in self.rows() {
            for &via in parents {
                if let Some(parent) = result[via as usize] {
                    result[id] = Some(Cause { via, ..parent });
                    break;
                }
            }
            if markers[id] {
                if let Some(cause) = &mut result[id] {
                    cause.first.get_or_insert(id as u32);
                }
            }
        }
        Ok(result)
    }

    fn upstream(&self, masks: &mut [u64]) {
        for (id, parents) in self.rows().rev() {
            let mask = masks[id];
            if mask != 0 {
                for &parent in parents {
                    masks[parent as usize] |= mask;
                }
            }
        }
    }

    pub fn required(&self, roots: &[u32]) -> Result<Vec<u32>, Error> {
        let mut masks = vec![0; self.order.len()];
        for &id in roots {
            masks[self.index(id)?] = 1;
        }
        self.upstream(&mut masks);
        Ok(self.order.iter().copied().filter(|&id| masks[id as usize] != 0).collect())
    }

    /// Independently invert reachability, 64 output sets at a time. The
    /// scratch table is one word per vertex irrespective of output count.
    /// Stream the pairs so an adapter can cap the size of its result.
    pub fn consumers(
        &self,
        outputs: &[Vec<u32>],
        selected: &[u32],
        mut visit: impl FnMut(u32, u32) -> Result<(), Error>,
    ) -> Result<(), Error> {
        self.invert(outputs, selected, |row| row.iter().copied(),
                    |i, n| visit(selected[i as usize], n))
    }

    fn invert<'a, T, I: Iterator<Item = u32>>(
        &self, outputs: &'a [T], selected: &[u32], roots: impl Fn(&'a T) -> I,
        mut visit: impl FnMut(u32, u32) -> Result<(), Error>,
    ) -> Result<(), Error> {
        u32::try_from(outputs.len()).map_err(|_| Error::TooLarge)?;
        u32::try_from(selected.len()).map_err(|_| Error::TooLarge)?;
        for id in selected.iter().copied().chain(outputs.iter().flat_map(&roots)) {
            self.index(id)?;
        }
        let mut masks = vec![0; self.order.len()];
        for (block, group) in outputs.chunks(64).enumerate() {
            masks.fill(0);
            for (bit, row) in group.iter().enumerate() {
                for id in roots(row) {
                    masks[id as usize] |= 1 << bit;
                }
            }
            self.upstream(&mut masks);
            for (i, &id) in selected.iter().enumerate() {
                let mut bits = masks[id as usize];
                while bits != 0 {
                    visit(i as u32, (block * 64) as u32 + bits.trailing_zeros())?;
                    bits &= bits - 1;
                }
            }
        }
        Ok(())
    }

    /// Count downstream references and a tagged subset at every vertex.
    /// Count each occurrence once even at joins. Multiple references to
    /// the same vertex add weight without adding paths or matrix columns.
    pub fn reach_counts(
        &self, links: impl IntoIterator<Item = (u32, bool)>,
    ) -> Result<Vec<(usize, usize)>, Error> {
        let mut weights = vec![(0usize, 0usize); self.order.len()];
        let mut targets = Vec::new();
        for (id, tag) in links {
            let weight = &mut weights[self.index(id)?];
            if weight.0 == 0 {
                targets.push(id);
            }
            weight.0 += 1;
            weight.1 += usize::from(tag);
        }
        let mut counts = vec![(0, 0); self.order.len()];
        self.invert(&targets, &self.order, |&id| std::iter::once(id), |source, target| {
            let (count, tagged) = weights[targets[target as usize] as usize];
            let result = &mut counts[self.order[source as usize] as usize];
            result.0 += count;
            result.1 += tagged;
            Ok(())
        })?;
        Ok(counts)
    }

    // Each bit is an alternative. A vertex receives the union of all
    // earlier changes, even when the same edit reaches it via both parents.
    fn spread(
        &self, group: &[Vec<u32>], masks: &mut [u64], mut active: impl FnMut(u64),
    ) {
        masks.fill(0);
        for (bit, roots) in group.iter().enumerate() {
            for &id in roots {
                masks[id as usize] |= 1 << bit;
            }
        }
        for (id, parents) in self.rows() {
            let inherited = parents.iter().fold(0, |m, &p| m | masks[p as usize]);
            active(masks[id] & !inherited);
            masks[id] |= inherited;
        }
    }

    /// For each set of proposed edits count distinct unblocked roots and
    /// affected observations. Each reference names one vertex and any
    /// subset of N labels. Repeated references add weight, repeated paths
    /// and duplicate roots do not. Space is independent of the number of
    /// matching pairs. Validate the whole input before the first pass.
    ///
    /// The first proposal edits both parents of vertex 2. Their shared
    /// descendant 3 is already affected, so its edit is redundant.
    /// The two readings at vertex 2 count separately in the [`Frontier`].
    ///
    /// ```
    /// use itl_engine::dependencies::Graph;
    ///
    /// let graph = Graph::new(&[vec![], vec![], vec![0, 1], vec![2]]).unwrap();
    /// let readings = [(2, [true, true]), (2, [true, false]), (3, [true, true])];
    /// let outcomes = graph.frontiers(&[vec![0, 1, 3], vec![3]], &readings).unwrap();
    /// assert_eq!((outcomes[0].active, outcomes[0].reached), (2, [3, 2]));
    /// assert_eq!((outcomes[1].active, outcomes[1].reached), (1, [1, 1]));
    /// ```
    pub fn frontiers<const N: usize>(
        &self, changes: &[Vec<u32>], observations: &[(u32, [bool; N])],
    ) -> Result<Vec<Frontier<N>>, Error> {
        u32::try_from(observations.len()).map_err(|_| Error::TooLarge)?;
        for &id in changes.iter().flatten().chain(observations.iter().map(|row| &row.0)) {
            self.index(id)?;
        }
        let mut masks = vec![0; self.order.len()];
        let mut result = Vec::with_capacity(changes.len());
        for group in changes.chunks(64) {
            let mut roots = Counts::default();
            self.spread(group, &mut masks, |bits| roots.add(bits));
            let mut counts: [Counts; N] = std::array::from_fn(|_| Counts::default());
            for (id, labels) in observations {
                let bits = masks[*id as usize];
                if bits != 0 {
                    for (count, &selected) in counts.iter_mut().zip(labels) {
                        if selected { count.add(bits); }
                    }
                }
            }
            result.extend((0..group.len()).map(|bit| Frontier {
                active: roots.get(bit),
                reached: std::array::from_fn(|i| counts[i].get(bit)),
            }));
        }
        Ok(result)
    }

    /// Evaluate alternative edits in parallel bits of a machine word. Each
    /// candidate is a set of changed vertices. Report only reached outputs,
    /// in ascending order per candidate. An empty set has no effects.
    pub fn sweep(
        &self,
        changes: &[Vec<u32>],
        outputs: &[Vec<u32>],
        mut visit: impl FnMut(u32, u32) -> Result<(), Error>,
    ) -> Result<(), Error> {
        u32::try_from(changes.len()).map_err(|_| Error::TooLarge)?;
        u32::try_from(outputs.len()).map_err(|_| Error::TooLarge)?;
        for &id in changes.iter().chain(outputs).flatten() {
            self.index(id)?;
        }
        let mut masks = vec![0u64; self.order.len()];
        for (block, group) in changes.chunks(64).enumerate() {
            self.spread(group, &mut masks, |_| {});
            for (i, roots) in outputs.iter().enumerate() {
                let mut bits = roots.iter().fold(0, |m, &v| m | masks[v as usize]);
                while bits != 0 {
                    visit((block * 64) as u32 + bits.trailing_zeros(), i as u32)?;
                    bits &= bits - 1;
                }
            }
        }
        Ok(())
    }

    /// One predecessor per vertex, with a source pointing to itself.
    /// O(V+E) space even on a single long chain. Prefer the first parent
    /// at equal distance, including at the external observation boundary.
    pub fn routes(&self, sources: &[u32], targets: &[Vec<u32>]) -> Result<Vec<Vec<u32>>, Error> {
        let mut depth = vec![usize::MAX; self.order.len()];
        let mut via = vec![0; self.order.len()];
        for &id in sources.iter().chain(targets.iter().flatten()) {
            self.index(id)?;
        }
        for &source in sources {
            depth[source as usize] = 0;
        }
        for (id, parents) in self.rows() {
            for &parent in parents {
                let distance = depth[parent as usize].saturating_add(1);
                if distance < depth[id] {
                    depth[id] = distance;
                    via[id] = parent;
                }
            }
        }
        Ok(targets.iter().map(|roots| {
            let mut route = Vec::new();
            if let Some(&end) = roots.iter().min_by_key(|&&id| depth[id as usize]) {
                let mut id = end;
                if depth[id as usize] != usize::MAX {
                    loop {
                        route.push(id);
                        if depth[id as usize] == 0 {
                            break;
                        }
                        id = via[id as usize];
                    }
                    route.reverse();
                }
            }
            route
        }).collect())
    }
}
