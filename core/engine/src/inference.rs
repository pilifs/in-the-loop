//! A growing DAG of representations, in observation order. Only relationships
//! selected by the caller for refresh enter this index. Merely being available
//! in a store or selected by a tool does not make a request depend on an item.
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet, VecDeque};

/// A boundary says what would be needed to refresh an observation. Nothing
/// here invokes a transformation or predicts a replacement value.
#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Deserialize, serde::Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Boundary {
    /// A known calculation, such as slicing a preserved span.
    Derived,
    /// Needs another observation, e.g. a model decision or measurement.
    External,
    /// The transformation is unavailable.
    Opaque,
    /// A required observation was missing at this revision.
    Gap,
}

#[derive(Default, Debug, PartialEq, Eq, serde::Serialize)]
pub struct Plan {
    /// Reachable calculations, in input order. A route through an unresolved
    /// parent still needs that parent's return before it can be evaluated.
    pub refresh: Vec<u32>,
    /// First unsupported step on each path, coalesced at joins.
    pub stops: Vec<(u32, Boundary)>,
    /// Reached but cut by the caller's deliberate stale-input assumption.
    pub held: Vec<u32>,
}

/// One shortest path per reached target, sharing common prefixes. Follow
/// each node's parent back to a supplied edit (None). Parents appear first.
#[derive(Default, Debug, PartialEq, Eq, serde::Serialize)]
pub struct Routes {
    pub parents: Vec<(u32, Option<u32>)>,
}

/// Distinct recorded inputs, in observation order. Each entry gives an
/// input and its next hop toward each target, or None on an absent side.
/// Only strict ancestors count. A target may be an input to the other.
#[derive(Default, Debug, PartialEq, Eq, serde::Serialize)]
pub struct Origins {
    pub inputs: Vec<(u32, Option<u32>, Option<u32>)>,
    /// Reached gaps and opaque observations, including either target.
    pub stops: Vec<(u32, Boundary)>,
    /// Deliberate cuts that were actually reached.
    pub held: Vec<u32>,
}

/// Parent observation and original position in the child's dependency list.
pub type PathPredecessor = (u32, u32);

/// An observation and its predecessors on the selected bypass and through paths.
pub type SourcePath = (u32, Option<PathPredecessor>, Option<PathPredecessor>);

/// A recorded path in source-to-target order, or two empty lists if absent.
#[derive(Clone, Default, Debug, PartialEq, Eq, serde::Serialize)]
pub struct Witness {
    pub ids: Vec<u32>,
    /// One evidence label per hop. Plain append links have label zero.
    pub labels: Vec<u32>,
}

/// Number of distinct requested sources and the first in query order.
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq, serde::Serialize)]
pub struct SourceCount {
    pub count: u32,
    pub example: Option<u32>,
}

/// Partition the supplied sources by their visible paths to one target.
/// "Neither" includes any source hidden behind an observation boundary.
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq, serde::Serialize)]
pub struct HandoffCounts {
    pub through_only: SourceCount,
    pub bypass_only: SourceCount,
    pub both: SourceCount,
    pub neither: SourceCount,
}

impl HandoffCounts {
    fn observe(&mut self, source: u32, through: bool, bypass: bool) {
        let group = match (through, bypass) {
            (true, true) => &mut self.both,
            (true, false) => &mut self.through_only,
            (false, true) => &mut self.bypass_only,
            (false, false) => &mut self.neither,
        };
        group.count += 1;
        group.example.get_or_insert(source);
    }
}

// Each bit represents a query walking backwards from its target.
#[derive(Default)]
struct Visit { through: u64, bypass: u64, sources: u64, handoffs: u64 }

// Edge slots retain the exact dependency occurrence, including its label.
type Hops = HashMap<u32, [Option<u32>; 2]>;

/// First upstream boundaries for one or more targets. A row contains
/// distinct strict ancestors, in observation order, including held inputs.
#[derive(Default, Debug, PartialEq, Eq, serde::Serialize)]
pub struct Frontier {
    /// One row per target, in query order. No parents gives an empty row.
    pub inputs: Vec<Vec<u32>>,
    /// Reached boundaries, including blocked (gap or opaque) targets.
    /// A derived entry has no recorded dependencies.
    pub stops: Vec<(u32, Boundary)>,
    /// Deliberate cuts reached on at least one path.
    pub held: Vec<u32>,
}

/// First downstream boundaries for independent source replacements.
#[derive(Default, Debug, PartialEq, Eq, serde::Serialize)]
pub struct Consumers {
    /// One row per source, in query order. Each row lists distinct
    /// strict descendants in observation order, including held records.
    pub consumers: Vec<Vec<u32>>,
    /// External, missing or opaque steps reached by at least one source.
    pub stops: Vec<(u32, Boundary)>,
    /// Deliberate cuts reached on at least one path.
    pub held: Vec<u32>,
}

enum Direction { Upstream, Downstream }

#[derive(Default)]
struct Boundaries {
    rows: Vec<Vec<u32>>,
    stops: Vec<(u32, Boundary)>,
    held: Vec<u32>,
}

/// A matching direct dependency in the target's original input order.
/// Fields are source, zero-based position and label (zero for a plain append).
pub type Occurrence = (u32, u32, u32);

#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct Occurrences {
    /// One count per requested source. A repeated link counts each time.
    pub counts: Vec<(u32, u32)>,
    /// A target with unobservable inputs contributes no counts.
    pub unknown: Vec<(u32, Boundary)>,
    /// Only targets with hits. None means only counts were requested.
    pub matches: Option<Vec<(u32, Vec<Occurrence>)>>,
}

/// Lengths and shared initial occurrences. The labeled prefix ends
/// at the first change of either parent or evidence label.
#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct InputPrefix {
    pub left: u32,
    pub right: u32,
    pub parents: u32,
    pub labeled: u32,
}

fn prefix(a: &[u32], b: &[u32]) -> u32 {
    let n = a.len().min(b.len());
    if a[..n] == b[..n] { return n as u32; }
    a.iter().zip(b).take_while(|(x, y)| x == y).count() as u32
}

/// The first witness in left-major query order for a class of changes.
/// Both offsets name entries of the supplied lists, even on repeated IDs.
#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct InputCount {
    pub pairs: u64,
    pub example: (usize, usize),
}

/// Match count and first zero-based position in a list of supplied pairs.
#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct PairCount {
    pub pairs: u64,
    pub example: usize,
}

/// The middle of a direct input list after trimming both shared ends.
#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct InputWindow {
    pub width: u32,
    /// First remaining parent and evidence label, if any. Plain links use 0.
    pub first: Option<(u32, u32)>,
}

/// One changed interval per side. Match the longest labeled prefix first,
/// then the longest labeled suffix that does not overlap it. An interval
/// can contain matches when two changes have unchanged inputs between them.
#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct InputDiff {
    /// Same categories as Lineage::input_changes. These classify ID changes
    /// before label changes, even when renumbered labels widen a window.
    pub change: &'static str,
    pub prefix: u32,
    pub suffix: u32,
    pub left: InputWindow,
    pub right: InputWindow,
}

fn input_prefix(a: &[u32], al: &[u32], b: &[u32], bl: &[u32]) -> InputPrefix {
    let parents = prefix(a, b);
    let n = parents as usize;
    let labeled = if al.is_empty() { parents } else { prefix(&al[..n], &bl[..n]) };
    InputPrefix { left: a.len() as u32, right: b.len() as u32, parents, labeled }
}

fn input_change(a: &[u32], al: &[u32], b: &[u32], bl: &[u32]) -> &'static str {
    if a.len() == b.len() {
        if a != b { "replaced" }
        else if al != bl { "relabeled" }
        else { "same" }
    } else {
        let tail = a.len().min(b.len()) - prefix(a,b) as usize;
        if a[a.len()-tail..] != b[b.len()-tail..] { "replaced" }
        else if a.len() < b.len() { "inserted" }
        else { "removed" }
    }
}

/// One pair's direct dependencies in link order, including repeated IDs.
/// The nth occurrence of an ID on the left matches its nth on the right.
#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub struct Alignment {
    pub left: Vec<u32>,
    pub right: Vec<u32>,
    /// Zero-based right index for each left occurrence, or None if absent.
    pub positions: Vec<Option<u32>>,
    /// Unmatched right indices in right-hand order.
    pub added: Vec<u32>,
}

impl Alignment {
    fn new(left: &[u32], right: &[u32]) -> Self {
        let mut positions = vec![None; left.len()];
        let mut added = Vec::new();
        let common = left.len().min(right.len());
        // Repeats, truncations and simple appends need no lookup table.
        if left[..common] == right[..common] {
            for (i, slot) in positions[..common].iter_mut().enumerate() {
                *slot = Some(i as u32);
            }
            added.extend(common as u32..right.len() as u32);
        } else {
            // Link each left occurrence to the next of its ID. Consuming
            // these queues in right order takes one lookup per input.
            let mut first = HashMap::with_capacity(left.len());
            let mut next = vec![END; left.len()];
            for (i, &id) in left.iter().enumerate().rev() {
                next[i] = first.insert(id, i as u32).unwrap_or(END);
            }
            for (j, &id) in right.iter().enumerate() {
                if let Some(i) = first.get_mut(&id).filter(|i| **i != END) {
                    positions[*i as usize] = Some(j as u32);
                    *i = next[*i as usize];
                } else {
                    added.push(j as u32);
                }
            }
        }
        Self { left: left.to_vec(), right: right.to_vec(), positions, added }
    }
}

const END: u32 = u32::MAX;

fn exclude(labels: &[u32]) -> Result<HashSet<u32>, &'static str> {
    if labels.contains(&0) { return Err("only positive labels can be excluded"); }
    Ok(labels.iter().copied().collect())
}

/// Dense observation handles. A head is the exclusive count of visible
/// observations. Append never copies a prefix or changes an earlier answer.
#[derive(Default)]
pub struct Lineage {
    modes: Vec<Boundary>,
    first: Vec<u32>,
    // Intrusive lists of children keep appends allocation-free per parent.
    children: Vec<(u32, u32)>,
    // A contiguous reverse index in the caller's original link order.
    parents: Vec<u32>,
    ends: Vec<u32>,
    // Allocated only for labeled histories. Zero denotes a plain append.
    labels: Vec<u32>,
}

impl Lineage {
    pub fn head(&self) -> u32 { self.modes.len() as u32 }

    /// Parents must precede the new observation. Parallel routes are legal.
    pub fn append(&mut self, mode: Boundary, parents: &[u32]) -> Result<u32, &'static str> {
        let id = self.push(mode, parents)?;
        if !self.labels.is_empty() { self.labels.resize(self.parents.len(), 0); }
        Ok(id)
    }

    /// One caller-defined positive label per dependency occurrence. Two
    /// links to the same parent may have different labels.
    pub fn append_labeled(&mut self, mode: Boundary, parents: &[u32], labels: &[u32])
        -> Result<u32, &'static str>
    {
        if parents.len() != labels.len() || labels.contains(&0) {
            return Err("expected one positive label per dependency");
        }
        let id = self.push(mode, parents)?;
        self.labels.resize(self.parents.len() - labels.len(), 0);
        self.labels.extend_from_slice(labels);
        Ok(id)
    }

    fn push(&mut self, mode: Boundary, parents: &[u32]) -> Result<u32, &'static str> {
        let id = self.head();
        if id == END || parents.len() > END as usize - self.children.len() {
            return Err("lineage capacity exceeded");
        }
        if parents.iter().any(|&p| p >= id) {
            return Err("a dependency must already exist");
        }
        self.modes.push(mode);
        self.first.push(END);
        self.parents.extend_from_slice(parents);
        self.ends.push(self.parents.len() as u32);
        for &parent in parents {
            let prev = &mut self.first[parent as usize];
            self.children.push((id, *prev));
            *prev = (self.children.len() - 1) as u32;
        }
        Ok(id)
    }

    fn inputs(&self, head: u32, edits: &[u32], hold: &[u32])
        -> Result<(HashSet<u32>, HashSet<u32>), &'static str>
    {
        let fixed: HashSet<_> = hold.iter().copied().collect();
        let seen: HashSet<_> = edits.iter().copied().collect();
        if head > self.head() || edits.is_empty() || seen.len() != edits.len()
            || fixed.len() != hold.len() || !fixed.is_disjoint(&seen)
            || edits.iter().chain(hold).any(|&id| id >= head)
        {
            return Err("expected distinct edits and held inputs at the given head");
        }
        if hold.iter().any(|&id| self.modes[id as usize] == Boundary::Gap) {
            return Err("cannot hold a missing observation");
        }
        Ok((seen, fixed))
    }

    fn children_of(&self, node: u32) -> impl Iterator<Item = u32> + '_ {
        let mut edge = self.first[node as usize];
        std::iter::from_fn(move || {
            if edge == END { return None; }
            let (child, next) = self.children[edge as usize];
            edge = next;
            Some(child)
        })
    }

    fn parents_of(&self, node: u32) -> &[u32] {
        let i = node as usize;
        let start = if i == 0 { 0 } else { self.ends[i - 1] as usize };
        &self.parents[start..self.ends[i] as usize]
    }

    fn labeled_parents_of(&self, node: u32) -> (&[u32], &[u32]) {
        let parents = self.parents_of(node);
        let end = self.ends[node as usize] as usize;
        let labels = if self.labels.is_empty() { &[] } else { &self.labels[end-parents.len()..end] };
        (parents, labels)
    }

    fn visible_edges<'a>(&'a self, node: u32, excluded: &'a HashSet<u32>)
        -> impl Iterator<Item = (u32, u32)> + 'a
    {
        let parents = self.parents_of(node);
        let start = self.ends[node as usize] as usize - parents.len();
        parents.iter().enumerate().filter_map(move |(i, &id)| {
            (excluded.is_empty() || self.labels.is_empty()
                || !excluded.contains(&self.labels[start + i])).then_some((id, (start + i) as u32))
        })
    }

    /// Find direct links from a set of sources into a set of targets.
    /// Each set is deduplicated in query order. Traverse the targets'
    /// dependency lists once, without enumerating source-target pairs.
    pub fn occurrences(&self, head: u32, sources: &[u32], targets: &[u32], counts_only: bool)
        -> Result<Occurrences, &'static str>
    {
        if head > self.head() || sources.is_empty() || targets.is_empty()
            || sources.iter().chain(targets).any(|&id| id >= head)
        {
            return Err("expected sources and targets at the given head");
        }
        let mut slots = HashMap::new();
        let mut counts = Vec::new();
        let (mut first, mut last) = (END, 0);
        for &id in sources {
            slots.entry(id).or_insert_with(|| {
                first = first.min(id);
                last = last.max(id);
                counts.push((id, 0));
                counts.len()-1
            });
        }
        // Nearby source handles are common in whole-history counts.
        // Bound the dense table by the selection size even at a distant
        // journal head. A sparse query keeps just the map above.
        let span = (last - first) as usize + 1;
        let dense = (span <= counts.len().saturating_mul(8)).then(|| {
            let mut table = vec![END; span];
            for (slot, &(id, _)) in counts.iter().enumerate() {
                table[(id - first) as usize] = slot as u32;
            }
            table
        });
        let mut seen = HashSet::new();
        let mut unknown = Vec::new();
        let mut matches = (!counts_only).then(Vec::new);
        for &target in targets {
            if !seen.insert(target) { continue; }
            let mode = self.modes[target as usize];
            if matches!(mode, Boundary::Gap | Boundary::Opaque) {
                unknown.push((target, mode));
                continue;
            }
            if target <= first { continue; }
            let (parents, labels) = self.labeled_parents_of(target);
            let mut hits = Vec::new();
            for (i, &source) in parents.iter().enumerate() {
                if source < first || source > last { continue; }
                let slot = if let Some(table) = &dense {
                    let n = table[(source - first) as usize];
                    if n == END { continue; }
                    n as usize
                } else if let Some(&n) = slots.get(&source) {
                    n
                } else {
                    continue;
                };
                // A head has at most END edges and each target counts once.
                counts[slot].1 += 1;
                if !counts_only {
                    hits.push((source, i as u32, labels.get(i).copied().unwrap_or(0)));
                }
            }
            if let Some(rows) = &mut matches {
                if !hits.is_empty() { rows.push((target, hits)); }
            }
        }
        Ok(Occurrences { counts, unknown, matches })
    }

    /// Batch comparison with constant output size per pair. Shares the
    /// existing contiguous adjacency and label arrays, including parallel edges.
    pub fn prefixes(&self, head: u32, pairs: &[(u32, u32)])
        -> Result<Vec<Option<InputPrefix>>, &'static str>
    {
        self.compare_inputs(head, pairs, |a,b| {
            let (left, ll) = self.labeled_parents_of(a);
            let (right, rl) = self.labeled_parents_of(b);
            input_prefix(left, ll, right, rl)
        })
    }

    /// Compare only the supplied pairs. The first record of each window
    /// locates a witness even for an insertion between two long shared runs.
    /// Each visible pair uses constant space, regardless of input count.
    pub fn input_diffs(&self, head: u32, pairs: &[(u32, u32)])
        -> Result<Vec<Option<InputDiff>>, &'static str>
    {
        self.compare_inputs(head, pairs, |a,b| {
            let (left, ll) = self.labeled_parents_of(a);
            let (right, rl) = self.labeled_parents_of(b);
            let change = input_change(left, ll, right, rl);
            let common = left.len().min(right.len());
            let start = input_prefix(left, ll, right, rl).labeled as usize;
            let suffix = (1..=common-start).take_while(|&n| {
                let (i, j) = (left.len()-n, right.len()-n);
                left[i] == right[j] && (ll.is_empty() || ll[i] == rl[j])
            }).count();
            let window = |ids: &[u32], labels: &[u32]| {
                let width = (ids.len()-start-suffix) as u32;
                let first = (width > 0).then(|| (ids[start], labels.get(start).copied().unwrap_or(0)));
                InputWindow { width, first }
            };
            InputDiff { change, prefix: start as u32, suffix: suffix as u32,
                        left: window(left, ll), right: window(right, rl) }
        })
    }

    /// Count the same categories on a stream of specified pairs. Preserve
    /// query order for witnesses, without allocating per-pair results.
    pub fn input_diff_counts(&self, head: u32, pairs: &[(u32, u32)])
        -> Result<BTreeMap<&'static str, PairCount>, &'static str>
    {
        let mut groups = BTreeMap::new();
        for (i, pair) in self.visible_pairs(head, pairs)?.enumerate() {
            let change = pair.map_or("unknown", |(a,b)| {
                let (left, ll) = self.labeled_parents_of(a);
                let (right, rl) = self.labeled_parents_of(b);
                input_change(left, ll, right, rl)
            });
            groups.entry(change).or_insert(PairCount { pairs: 0, example: i }).pairs += 1;
        }
        Ok(groups)
    }

    /// Compare a Cartesian product without constructing its pair list or
    /// transporting per-pair answers. A single contiguous addition preserves
    /// the entire shorter list before and after the inserted block.
    pub fn input_changes(&self, head: u32, left: &[u32], right: &[u32])
        -> Result<BTreeMap<&'static str, InputCount>, &'static str>
    {
        if head > self.head() || left.is_empty() || right.is_empty()
            || left.iter().chain(right).any(|&i| i >= head)
        {
            return Err("expected two lists of targets at the given head");
        }
        let inputs = |id: u32| {
            if matches!(self.modes[id as usize], Boundary::Gap | Boundary::Opaque) {
                return None;
            }
            Some(self.labeled_parents_of(id))
        };
        // A single contiguous insertion or deletion between two nonempty
        // lists leaves their first or last parent in common. The same holds
        // for an exact match or a change of labels. Count the disjoint rows
        // together, retaining the first witness in original query order.
        let mut heads: HashMap<u32, Vec<usize>> = HashMap::new();
        let mut tails: HashMap<u32, Vec<usize>> = HashMap::new();
        let mut columns = Vec::new();
        let mut empty = Vec::new();
        let mut unknown = Vec::new();
        for (j, &id) in right.iter().enumerate() {
            match inputs(id) {
                None => unknown.push(j),
                Some(([], _)) => empty.push(j),
                Some((b, bl)) => {
                    heads.entry(b[0]).or_default().push(columns.len());
                    tails.entry(b[b.len()-1]).or_default().push(columns.len());
                    columns.push((j,b,bl));
                }
            }
        }
        let mut groups = BTreeMap::new();
        for (i, row) in left.iter().copied().map(inputs).enumerate() {
            let mut count = |change, j, amount: usize| {
                // Empty and nonempty columns can both witness a removal.
                let cell = groups.entry(change).or_insert(InputCount { pairs: 0, example: (i,j) });
                cell.example = cell.example.min((i,j));
                cell.pairs += amount as u64;
            };
            let Some((a, al)) = row else {
                count("unknown", 0, right.len());
                continue;
            };
            if let Some(&j) = unknown.first() { count("unknown", j, unknown.len()); }
            if let Some(&j) = empty.first() {
                count(if a.is_empty() { "same" } else { "removed" }, j, empty.len());
            }
            if a.is_empty() {
                if let Some(&(j, ..)) = columns.first() { count("inserted", j, columns.len()); }
                continue;
            }
            // Merge the two lists. An occurrence matching both ends
            // contributes once. Runs between candidates are replacements.
            let mut first = heads.get(&a[0]).map_or(&[][..], Vec::as_slice);
            let mut last = tails.get(&a[a.len()-1]).map_or(&[][..], Vec::as_slice);
            let mut start = 0;
            while start < columns.len() {
                let next = first.first().into_iter().chain(last.first()).copied().min().unwrap_or(columns.len());
                if start < next { count("replaced", columns[start].0, next-start); }
                if next == columns.len() { break; }
                if first.first() == Some(&next) { first = &first[1..]; }
                if last.first() == Some(&next) { last = &last[1..]; }
                let (j,b,bl) = columns[next];
                count(input_change(a, al, b, bl), j, 1);
                start = next+1;
            }
        }
        Ok(groups)
    }

    /// Compare direct input IDs in query order. A gap or opaque target
    /// yields None. A recorded link to such an input still has a position.
    /// This compares occurrences only, without traversing their ancestry.
    pub fn align(&self, head: u32, pairs: &[(u32, u32)])
        -> Result<Vec<Option<Alignment>>, &'static str>
    {
        self.compare_inputs(head, pairs, |a,b| Alignment::new(self.parents_of(a), self.parents_of(b)))
    }

    fn compare_inputs<T>(&self, head: u32, pairs: &[(u32, u32)], inspect: impl Fn(u32, u32) -> T)
        -> Result<Vec<Option<T>>, &'static str>
    {
        let pairs = self.visible_pairs(head, pairs)?;
        Ok(pairs.map(|pair| pair.map(|(a,b)| inspect(a,b))).collect())
    }

    fn visible_pairs<'a>(&'a self, head: u32, pairs: &'a [(u32, u32)])
        -> Result<impl Iterator<Item = Option<(u32, u32)>> + 'a, &'static str>
    {
        if head > self.head() || pairs.is_empty() || pairs.iter().any(|&(a, b)| a >= head || b >= head) {
            return Err("expected pairs of targets at the given head");
        }
        let visible = move |id: u32| !matches!(self.modes[id as usize], Boundary::Opaque | Boundary::Gap);
        Ok(pairs.iter().map(move |&(a,b)| (visible(a) && visible(b)).then_some((a,b))))
    }

    /// Walk backwards from each target through derived records only.
    /// An external result can be a target in its own right while cutting
    /// off access to its inputs on another target's path.
    pub fn frontier(&self, head: u32, targets: &[u32], hold: &[u32])
        -> Result<Frontier, &'static str>
    {
        let Boundaries { rows, stops, held } = self.boundaries(head, targets, hold, Direction::Upstream)?;
        Ok(Frontier { inputs: rows, stops, held })
    }

    /// Each source gets the stops and holds of its own single-edit plan.
    /// A source can stop another source's path. Terminal calculations
    /// alone never require new evidence.
    pub fn consumers(&self, head: u32, sources: &[u32], hold: &[u32])
        -> Result<Consumers, &'static str>
    {
        let Boundaries { rows, stops, held } = self.boundaries(head, sources, hold, Direction::Downstream)?;
        Ok(Consumers { consumers: rows, stops, held })
    }

    fn boundaries(&self, head: u32, starts: &[u32], hold: &[u32], direction: Direction)
        -> Result<Boundaries, &'static str>
    {
        let (_, fixed) = self.inputs(head, starts, hold)?;
        let mut result = Boundaries { rows: vec![Vec::new(); starts.len()], ..Boundaries::default() };
        let mut reached = BTreeSet::new();
        // One bit per start. Process nodes in traversal order so every
        // route to a node has arrived by the time we pop it. Shared work
        // happens once per block, with no allocation proportional to the head.
        let mut pending = BTreeMap::<u32, u64>::new();
        let extend = |pending: &mut BTreeMap<u32, u64>, node, mask: u64| {
            match direction {
                Direction::Upstream => for &parent in self.parents_of(node) {
                    *pending.entry(parent).or_default() |= mask;
                },
                Direction::Downstream => for child in self.children_of(node) {
                    if child < head { *pending.entry(child).or_default() |= mask; }
                },
            }
        };
        let size = u64::BITS as usize;
        for (block, rows) in starts.chunks(size).zip(result.rows.chunks_mut(size)) {
            for (bit, &start) in block.iter().enumerate() {
                if matches!(direction, Direction::Upstream)
                    && matches!(self.modes[start as usize], Boundary::Opaque | Boundary::Gap)
                {
                    reached.insert(start);
                } else {
                    extend(&mut pending, start, 1u64 << bit);
                }
            }
            while let Some((node, mut mask)) = match direction {
                Direction::Upstream => pending.pop_last(),
                Direction::Downstream => pending.pop_first(),
            } {
                if self.modes[node as usize] == Boundary::Derived && !fixed.contains(&node)
                    && (matches!(direction, Direction::Downstream) || !self.parents_of(node).is_empty())
                {
                    extend(&mut pending, node, mask);
                } else {
                    reached.insert(node);
                    while mask != 0 {
                        rows[mask.trailing_zeros() as usize].push(node);
                        mask &= mask - 1;
                    }
                }
            }
        }
        if matches!(direction, Direction::Upstream) {
            for row in &mut result.rows { row.reverse(); }
        }
        for id in reached {
            if fixed.contains(&id) {
                result.held.push(id);
            } else {
                result.stops.push((id, self.modes[id as usize]));
            }
        }
        Ok(result)
    }

    /// Compare recorded origins. Unlike refresh, this walks backwards
    /// through dependencies of external results. Stop at a hold, gap or
    /// opaque transformation. For each side keep one shortest path per
    /// input. Ties prefer the first link when walking back from the target.
    pub fn origins(&self, head: u32, left: u32, right: u32, hold: &[u32])
        -> Result<Origins, &'static str>
    {
        self.origins_excluding(head, left, right, hold, &[])
    }

    /// As origins(), skipping links with any of the supplied labels.
    pub fn origins_excluding(&self, head: u32, left: u32, right: u32, hold: &[u32], labels: &[u32])
        -> Result<Origins, &'static str>
    {
        let roots = [left, right];
        let unique = if left == right { &roots[..1] } else { &roots[..] };
        let (_, fixed) = self.inputs(head, unique, hold)?;
        Ok(self.ancestry(unique, &fixed, None, VecDeque::from([(left, 0), (right, 1)]), exclude(labels)?))
    }

    /// Partition one target's ancestry around a handoff. The first hop
    /// column leads to the target without crossing the handoff, the
    /// second leads to the handoff. If reached, the handoff itself has
    /// a first-column hop. A common source can have both witnesses.
    pub fn via(&self, head: u32, target: u32, handoff: u32, hold: &[u32])
        -> Result<Origins, &'static str>
    {
        self.via_excluding(head, target, handoff, hold, &[])
    }

    /// As via(), skipping links with any of the supplied labels.
    pub fn via_excluding(&self, head: u32, target: u32, handoff: u32, hold: &[u32], labels: &[u32])
        -> Result<Origins, &'static str>
    {
        let (_, fixed) = self.inputs(head, &[target, handoff], hold)?;
        Ok(self.ancestry(&[target], &fixed, Some(handoff), VecDeque::from([(target, 0)]), exclude(labels)?))
    }

    /// For each (source, handoff, target), does a recorded path from source
    /// to target pass through the handoff? Does one avoid it? These are the
    /// two memberships in via() without collecting every ancestor and hop.
    pub fn bypass(&self, head: u32, triples: &[(u32, u32, u32)], hold: &[u32])
        -> Result<Vec<(bool, bool)>, &'static str>
    {
        self.bypass_excluding(head, triples, hold, &[])
    }

    fn handoff_holds(&self, head: u32, hold: &[u32]) -> Result<HashSet<u32>, &'static str> {
        let fixed: HashSet<_> = hold.iter().copied().collect();
        if head > self.head() || fixed.len() != hold.len()
            || hold.iter().any(|&id| id >= head || self.modes[id as usize] == Boundary::Gap)
        {
            return Err("expected valid holds at the given head");
        }
        Ok(fixed)
    }

    fn handoff_scope(&self, head: u32, triples: &[(u32, u32, u32)], hold: &[u32])
        -> Result<HashSet<u32>, &'static str>
    {
        let fixed = self.handoff_holds(head, hold)?;
        if triples.is_empty()
            || triples.iter().any(|&(s, h, t)| s >= head || h >= head || t >= head
                || s == h || s == t || h == t || fixed.contains(&h) || fixed.contains(&t))
        {
            return Err("expected triples of distinct IDs and valid holds at the given head");
        }
        Ok(fixed)
    }

    /// As bypass(), skipping links with any of the supplied labels.
    pub fn bypass_excluding(&self, head: u32, triples: &[(u32, u32, u32)], hold: &[u32], labels: &[u32])
        -> Result<Vec<(bool, bool)>, &'static str>
    {
        let excluded = exclude(labels)?;
        let fixed = self.handoff_scope(head, triples, hold)?;

        // Walk up to 64 queries together. Each node is processed once per
        // block, after all its children. Insert markers even at unreachable
        // sources so a query never propagates past its source in that order.
        let mut pending = BTreeMap::<u32, Visit>::new();
        let mut result = Vec::with_capacity(triples.len());
        for block in triples.chunks(u64::BITS as usize) {
            let (mut through, mut bypass) = (0, 0);
            for (i, &(s, h, t)) in block.iter().enumerate() {
                if s > t { continue; }
                let bit = 1u64 << i;
                pending.entry(t).or_default().bypass |= bit;
                pending.entry(h).or_default().handoffs |= bit;
                pending.entry(s).or_default().sources |= bit;
            }
            self.walk_handoffs(&mut pending, &fixed, &excluded, 0, |_, v| {
                through |= v.through & v.sources;
                bypass |= v.bypass & v.sources;
            });
            result.extend((0..block.len()).map(|i| {
                let bit = 1u64 << i;
                (through & bit != 0, bypass & bit != 0)
            }));
        }
        Ok(result)
    }

    fn walk_handoffs(&self, pending: &mut BTreeMap<u32, Visit>, fixed: &HashSet<u32>,
                     excluded: &HashSet<u32>, earliest: u32, mut visit: impl FnMut(u32, &Visit)) {
        let mut active = u64::MAX;
        while let Some((node, v)) = pending.pop_last() {
            // A held, opaque or missing source can still be cited.
            visit(node, &v);
            active &= !v.sources;
            let crossed = (v.through | (v.bypass & v.handoffs)) & active;
            let outside = v.bypass & !v.handoffs & active;
            if crossed | outside == 0 || node <= earliest || fixed.contains(&node)
                || matches!(self.modes[node as usize], Boundary::Opaque | Boundary::Gap)
            {
                continue;
            }
            for (parent, _) in self.visible_edges(node, excluded) {
                if parent < earliest { continue; }
                let p = pending.entry(parent).or_default();
                p.through |= crossed;
                p.bypass |= outside;
            }
        }
    }

    /// Count the sources in each class of bypass() for every (handoff, target).
    /// Deduplicate sources in query order. Preserve repeated pairs.
    pub fn handoffs(&self, head: u32, sources: &[u32], pairs: &[(u32, u32)], hold: &[u32])
        -> Result<Vec<HandoffCounts>, &'static str>
    {
        self.handoffs_excluding(head, sources, pairs, hold, &[])
    }

    /// As handoffs(), skipping links with any of the supplied labels.
    pub fn handoffs_excluding(&self, head: u32, sources: &[u32], pairs: &[(u32, u32)],
                              hold: &[u32], labels: &[u32]) -> Result<Vec<HandoffCounts>, &'static str>
    {
        let excluded = exclude(labels)?;
        let fixed = self.handoff_holds(head, hold)?;
        let mut positions = HashMap::new();
        let mut distinct = Vec::new();
        for &source in sources {
            positions.entry(source).or_insert_with(|| {
                distinct.push(source);
                distinct.len() - 1
            });
        }
        if distinct.is_empty() || distinct.iter().any(|&id| id >= head) || pairs.is_empty()
            || pairs.iter().any(|&(h, t)| h >= head || t >= head || h == t
                || fixed.contains(&h) || fixed.contains(&t) || positions.contains_key(&h) || positions.contains_key(&t))
        {
            return Err("expected sources separate from each handoff and target at the given head");
        }
        let earliest = *distinct.iter().min().unwrap();
        let mut cache = HashMap::new();
        let mut queries = Vec::new();
        for &pair in pairs {
            cache.entry(pair).or_insert_with(|| {
                queries.push(pair);
                queries.len() - 1
            });
        }
        let mut counts = vec![HandoffCounts::default(); queries.len()];
        if queries.len() < 4 {
            // Small requests avoid an ordered frontier and source masks.
            for (&(handoff, target), row) in queries.iter().zip(&mut counts) {
                let next = self.hops(VecDeque::from([(target, 0)]), Some(handoff), &fixed, &excluded, earliest);
                for &source in &distinct {
                    let [outside, through] = next.get(&source).copied().unwrap_or_default();
                    row.observe(source, through.is_some(), outside.is_some());
                }
            }
        } else {
            // One shared traversal per block. A source can itself depend on
            // other requested sources, so keep walking after recording it.
            let mut hits = vec![(0u64, 0u64); distinct.len()];
            let mut pending = BTreeMap::<u32, Visit>::new();
            let size = u64::BITS as usize;
            for (block, rows) in queries.chunks(size).zip(counts.chunks_mut(size)) {
                for (i, &(h, t)) in block.iter().enumerate() {
                    if t <= earliest { continue; }
                    pending.entry(t).or_default().bypass |= 1u64 << i;
                    if h < t && h > earliest {
                        pending.entry(h).or_default().handoffs |= 1u64 << i;
                    }
                }
                self.walk_handoffs(&mut pending, &fixed, &excluded, earliest, |node, v| {
                    if let Some(&i) = positions.get(&node) {
                        hits[i] = (v.through, v.bypass);
                    }
                });
                // Visit hits in source order. For misses, visit only the first
                // example per pair and obtain the exact count by subtraction.
                let mut need_miss = u64::MAX >> (size - block.len());
                for (&source, hit) in distinct.iter().zip(&mut hits) {
                    let (through, bypass) = std::mem::take(hit);
                    let mut bits = through | bypass | need_miss;
                    need_miss &= through | bypass;
                    while bits != 0 {
                        let i = bits.trailing_zeros() as usize;
                        let bit = 1u64 << i;
                        rows[i].observe(source, through & bit != 0, bypass & bit != 0);
                        bits &= bits - 1;
                    }
                }
                for row in rows {
                    row.neither.count = distinct.len() as u32
                        - row.through_only.count - row.bypass_only.count - row.both.count;
                }
            }
        }
        Ok(pairs.iter().map(|pair| counts[cache[pair]]).collect())
    }

    /// For each (source, handoff, target) give one shortest path through
    /// the handoff and one avoiding it, respectively. As in via(), ties
    /// prefer the first eligible link walking backwards from the target.
    pub fn bypass_witnesses(&self, head: u32, triples: &[(u32, u32, u32)], hold: &[u32], labels: &[u32])
        -> Result<Vec<(Witness, Witness)>, &'static str>
    {
        let excluded = exclude(labels)?;
        let fixed = self.handoff_scope(head, triples, hold)?;
        let mut result = vec![(Witness::default(), Witness::default()); triples.len()];
        // Share one search across all sources of a given handoff and
        // target. Retain just the requested paths between searches.
        let mut groups = HashMap::new();
        for (row, &(source, handoff, target)) in triples.iter().enumerate() {
            if source < target {
                groups.entry((handoff, target)).or_insert_with(Vec::new).push(row);
            }
        }
        for ((handoff, target), rows) in groups {
            let earliest = rows.iter().map(|&i| triples[i].0).min().unwrap();
            let next = self.hops(VecDeque::from([(target, 0)]), Some(handoff), &fixed, &excluded, earliest);
            for row in rows {
                let path = |mut side: usize| {
                    let mut node = triples[row].0;
                    let mut answer = Witness::default();
                    while node != target {
                        let Some(edge) = next.get(&node).and_then(|pair| pair[side]) else {
                            return Witness::default();
                        };
                        answer.ids.push(node);
                        answer.labels.push(self.labels.get(edge as usize).copied().unwrap_or(0));
                        node = self.children[edge as usize].0;
                        if node == handoff { side = 0; }
                    }
                    answer.ids.push(target);
                    answer
                };
                result[row] = (path(1), path(0));
            }
        }
        Ok(result)
    }

    /// Keep one shortest route per target on each side of an optional handoff.
    /// Rows omit the source. On the through path, the handoff's predecessor
    /// continues in the bypass column. Equal lengths keep the first visible link.
    pub fn source_paths(&self, head: u32, source: u32, via: Option<u32>, targets: &[u32], labels: &[u32])
        -> Result<Vec<SourcePath>, &'static str>
    {
        let excluded = exclude(labels)?;
        let last = targets.iter().copied().max().unwrap_or(source);
        if head > self.head() || source >= head || last >= head
            || via.is_some_and(|via| via >= head || via == source)
        {
            return Err("expected a source, distinct optional handoff and targets at the given head");
        }
        if last <= source {
            return Ok(Vec::new());
        }

        let offset = |node: u32| (node - source) as usize;
        // Each state stores its distance and the global dependency index.
        // END is outside the range of both actual distances and edge indices.
        let mut paths = vec![[(END, END); 2]; offset(last) + 1];
        paths[0][0].0 = 0;
        for node in source + 1..=last {
            if matches!(self.modes[node as usize], Boundary::Gap | Boundary::Opaque) {
                continue;
            }
            let at_handoff = Some(node) == via;
            let mut best = [(END, END); 2];
            for (parent, edge) in self.visible_edges(node, &excluded) {
                if parent < source { continue; }
                for (side, &(distance, _)) in paths[offset(parent)].iter().enumerate() {
                    let next = if at_handoff { 1 } else { side };
                    if distance != END && distance + 1 < best[next].0 {
                        best[next] = (distance + 1, edge);
                    }
                }
            }
            paths[offset(node)] = best;
        }

        // Mark each selected predecessor state once, even where targets share
        // most of a path. The two columns at a merge can be used independently.
        let mut used = vec![0u8; paths.len()];
        for &target in targets {
            for target_side in 0..2 {
                let (mut node, mut side) = (target, target_side);
                while node > source {
                    let i = offset(node);
                    let edge = paths[i][side].1;
                    let bit = 1 << side;
                    if edge == END || used[i] & bit != 0 { break; }
                    used[i] |= bit;
                    if Some(node) == via { side = 0; }
                    node = self.parents[edge as usize];
                }
            }
        }
        let mut result = Vec::new();
        for (i, sides) in used.into_iter().enumerate().skip(1) {
            if sides == 0 { continue; }
            let node = source + i as u32;
            let start = self.ends[node as usize - 1];
            let predecessor = |side: usize| {
                (sides & (1 << side) != 0).then(|| {
                    let edge = paths[i][side].1;
                    (self.parents[edge as usize], edge - start)
                })
            };
            result.push((node, predecessor(0), predecessor(1)));
        }
        Ok(result)
    }

    fn hops(&self, mut queue: VecDeque<(u32, usize)>, handoff: Option<u32>,
            fixed: &HashSet<u32>, excluded: &HashSet<u32>, earliest: u32) -> Hops {
        let mut next = Hops::new();
        while let Some((node, side)) = queue.pop_front() {
            let i = node as usize;
            if node <= earliest || matches!(self.modes[i], Boundary::Opaque | Boundary::Gap) || fixed.contains(&node) {
                continue;
            }
            // Switch columns only when we actually reach the handoff.
            // No path can cross it twice in observation order.
            let side = if Some(node) == handoff { 1 } else { side };
            for (parent, edge) in self.visible_edges(node, excluded) {
                if parent < earliest { continue; }
                let hops = next.entry(parent).or_insert([None, None]);
                if hops[side].is_none() {
                    hops[side] = Some(edge);
                    queue.push_back((parent, side));
                }
            }
        }
        next
    }

    fn ancestry(&self, roots: &[u32], fixed: &HashSet<u32>, handoff: Option<u32>,
                queue: VecDeque<(u32, usize)>, excluded: HashSet<u32>) -> Origins {
        let next = self.hops(queue, handoff, fixed, &excluded, 0);
        let child = |edge: u32| self.children[edge as usize].0;
        let inputs = next.into_iter().map(|(id, [a, b])| (id, a.map(child), b.map(child))).collect();
        let mut result = Origins { inputs, ..Origins::default() };
        result.inputs.sort_unstable_by_key(|r| r.0);
        for id in result.inputs.iter().map(|r| r.0).chain(roots.iter().copied()) {
            let mode = self.modes[id as usize];
            if fixed.contains(&id) {
                result.held.push(id);
            } else if matches!(mode, Boundary::Opaque | Boundary::Gap) {
                result.stops.push((id, mode));
            }
        }
        // A target may also occur in the input list or be named twice.
        result.stops.sort_unstable_by_key(|r| r.0);
        result.stops.dedup();
        result
    }

    /// Treat the edits as supplied replacements. Follow each path only to
    /// its first boundary. A held item is a counterfactual, never a renewal.
    /// Work space depends on reached items, not the whole inventory.
    pub fn plan(&self, head: u32, edits: &[u32], hold: &[u32]) -> Result<Plan, &'static str> {
        let (mut seen, fixed) = self.inputs(head, edits, hold)?;
        let mut pending = edits.to_vec();
        let mut result = Plan::default();
        while let Some(node) = pending.pop() {
            for child in self.children_of(node) {
                if child >= head || !seen.insert(child) { continue; }
                let mode = self.modes[child as usize];
                if fixed.contains(&child) {
                    result.held.push(child);
                } else if mode == Boundary::Derived {
                    result.refresh.push(child);
                    pending.push(child);
                } else {
                    result.stops.push((child, mode));
                }
            }
        }
        result.refresh.sort_unstable();
        result.stops.sort_unstable_by_key(|s| s.0);
        result.held.sort_unstable();
        Ok(result)
    }

    /// One shortest refresh path, including the edit and target, or empty if
    /// unreachable. Equal lengths prefer the earlier edit in the query, then
    /// the more recently appended child at the first differing step.
    pub fn explain(&self, head: u32, edits: &[u32], hold: &[u32], target: u32)
        -> Result<Vec<u32>, &'static str>
    {
        let mut path = Vec::new();
        self.search(head, edits, hold, target, |id, mut slot, queue| {
            if id != target { return false; }
            path.push(id);
            while slot != END {
                let (node, previous) = queue[slot as usize];
                path.push(node);
                slot = previous;
            }
            path.reverse();
            true
        })?;
        Ok(path)
    }

    /// Explain many targets under the same edits and holds in one traversal.
    /// The answer omits unreached targets and stores each node once, even
    /// for repeated targets or targets that lie on one another's paths.
    pub fn routes(&self, head: u32, edits: &[u32], hold: &[u32], targets: &[u32])
        -> Result<Routes, &'static str>
    {
        let mut result = Routes::default();
        let mut remaining: HashSet<_> = targets.iter().copied().collect();
        let mut emitted = HashSet::new();
        let limit = targets.iter().copied().max().unwrap_or(0);
        self.search(head, edits, hold, limit, |mut id, mut slot, queue| {
            if remaining.remove(&id) {
                // A previously emitted prefix already reaches its edit.
                let start = result.parents.len();
                while emitted.insert(id) {
                    if slot == END {
                        result.parents.push((id, None));
                        break;
                    }
                    let (via, previous) = queue[slot as usize];
                    result.parents.push((id, Some(via)));
                    id = via;
                    slot = previous;
                }
                result.parents[start..].reverse();
            }
            remaining.is_empty()
        })?;
        Ok(result)
    }

    // Offer edits and then hops in shortest-path order. The visitor sees
    // the destination and the slot of its parent in the queue. Stop once
    // all requested paths are known, even partway through a large fan-out.
    fn search(&self, head: u32, edits: &[u32], hold: &[u32], limit: u32,
              mut visit: impl FnMut(u32, u32, &[(u32, u32)]) -> bool) -> Result<(), &'static str> {
        let (mut seen, fixed) = self.inputs(head, edits, hold)?;
        if limit >= head { return Err("target must exist at the given head"); }
        // In observation order every hop increases the ID. The breadth-first
        // queue doubles as a predecessor table, one slot per visited input.
        let mut queue = Vec::new();
        for &id in edits {
            if visit(id, END, &queue) { return Ok(()); }
            if id < limit { queue.push((id, END)); }
        }
        let mut cursor = 0;
        while cursor < queue.len() {
            for child in self.children_of(queue[cursor].0) {
                if child > limit { continue; }
                // The last hop may itself lead to a hold or a stop.
                if visit(child, cursor as u32, &queue) { return Ok(()); }
                if child < limit && self.modes[child as usize] == Boundary::Derived
                    && !fixed.contains(&child) && seen.insert(child)
                {
                    queue.push((child, cursor as u32));
                }
            }
            cursor += 1;
        }
        Ok(())
    }
}
