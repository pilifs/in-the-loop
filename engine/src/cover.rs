//! Reduce repeated observations for replay or find an exact minimum set
//! cover with three ordered costs for overlapping side effects. Targets
//! and effects can use sparse identities.
use serde::Deserialize;
use std::collections::HashMap;

mod regression;
pub use regression::{regression, Reduction};

#[derive(Debug, Deserialize)]
pub struct Group {
    pub id: u32,
    pub weight: u32,
    pub targets: Vec<u32>,
    pub primary: Vec<u32>,
    pub extra: Vec<u32>,
    pub reach: Vec<u32>,
}

#[derive(Debug, PartialEq, Eq, serde::Serialize)]
pub enum Error {
    Duplicate(u32),
    Budget,
    Capacity,
}

const BRANCHES: usize = 100_000;
// Bound search memory and work even when a single choice is very wide.
// These are independent of the largest ordinal. Never return a partial optimum.
const MAX_NODES: usize = 1 << 20;
const MAX_UPDATES: usize = 8 << 20;

// Persistent bitsets. An interned word is either 64 bits or the pair of
// child IDs at a known height. Equal sets have identical roots even if built
// in a different order. Only the path to a changed leaf is copied, so a
// long chain of choices does not retain a full copy of each prefix.
struct Sets {
    words: Vec<u64>,
    ids: HashMap<u64, u32>,
    depth: usize,
    updates: usize,
}

impl Sets {
    fn new(max_id: u32) -> Self {
        let depth = (26_u32.saturating_sub(max_id.leading_zeros())) as usize;
        Self { words: vec![0], ids: HashMap::new(), depth, updates: 0 }
    }

    fn intern(&mut self, word: u64) -> Result<u32, Error> {
        if word == 0 {
            return Ok(0);
        }
        if let Some(&id) = self.ids.get(&word) {
            return Ok(id);
        }
        if self.words.len() >= MAX_NODES {
            return Err(Error::Capacity);
        }
        let id = self.words.len() as u32;
        self.words.push(word);
        self.ids.insert(word, id);
        Ok(id)
    }

    fn set(&mut self, root: u32, bit: u32, value: bool) -> Result<u32, Error> {
        self.updates += 1;
        if self.updates > MAX_UPDATES {
            return Err(Error::Capacity);
        }
        let mut path = [0_u64; 26];
        let shift = |d| ((bit >> (6 + d)) & 1_u32) * 32;
        let mut id = root;
        for d in (0..self.depth).rev() {
            path[d] = self.words[id as usize];
            id = (path[d] >> shift(d)) as u32;
        }
        let before = self.words[id as usize];
        let mask = 1_u64 << (bit & 63);
        if (before & mask != 0) == value {
            return Ok(root);
        }
        id = self.intern(before ^ mask)?;
        for (d, &word) in path[..self.depth].iter().enumerate() {
            let kept = word & !(u64::from(u32::MAX) << shift(d));
            id = self.intern(kept | (u64::from(id) << shift(d)))?;
        }
        Ok(id)
    }

    // Descent to the least differing ordinal. Against the empty set this
    // gives the next pivot. On equal-length selections the set containing
    // that ordinal wins the lexicographic tie.
    fn first_difference(&self, mut a: u32, mut b: u32) -> (u32, bool) {
        debug_assert_ne!(a, b);
        let mut bit = 0;
        for d in (0..self.depth).rev() {
            let x = self.words[a as usize];
            let y = self.words[b as usize];
            if x as u32 == y as u32 {
                bit |= 1 << (6 + d);
                a = (x >> 32) as u32;
                b = (y >> 32) as u32;
            } else {
                a = x as u32;
                b = y as u32;
            }
        }
        let x = self.words[a as usize];
        let low = (x ^ self.words[b as usize]).trailing_zeros();
        (bit | low, x & (1 << low) != 0)
    }
}

#[derive(Clone, Copy, Hash, PartialEq, Eq, Default)]
struct State {
    remaining: u32,
    side: [u32; 3],
    counts: [u64; 3],
}

impl State {
    fn choose(mut self, sets: &mut Sets, group: &Group) -> Result<Self, Error> {
        for &target in &group.targets {
            self.remaining = sets.set(self.remaining, target, false)?;
        }
        for (i, values) in [&group.primary, &group.extra, &group.reach].into_iter().enumerate() {
            for &bit in values {
                let next = sets.set(self.side[i], bit, true)?;
                self.counts[i] += u64::from(next != self.side[i]);
                self.side[i] = next;
            }
        }
        Ok(self)
    }
}

#[derive(Clone, Copy)]
struct Answer {
    score: ([u64; 3], u64, usize),
    selected: u32,
}

struct Frame {
    state: State,
    pivot: usize,
    next: usize,
    best: Option<Answer>,
}

impl Frame {
    fn new(state: State, sets: &Sets) -> Self {
        let pivot = sets.first_difference(state.remaining, 0).0 as usize;
        Self { state, pivot, next: 0, best: None }
    }

    fn consider(
        &mut self, mut answer: Answer, index: usize, group: &Group, sets: &mut Sets,
    ) -> Result<(), Error> {
        answer.score.1 += u64::from(group.weight);
        answer.score.2 += 1;
        if self.best.is_some_and(|best| best.score < answer.score) {
            return Ok(());
        }
        // The sorted group index gives exactly the order of the original IDs.
        answer.selected = sets.set(answer.selected, index as u32, true)?;
        if self.best.is_none_or(|best| answer.score < best.score
            || (answer.selected != best.selected && sets.first_difference(answer.selected, best.selected).1))
        {
            self.best = Some(answer);
        }
        Ok(())
    }
}

// Reindex labels in pivot order. The two selection algorithms share this
// deterministic layout, including duplicate handling and ties on rarity.
fn incidence<'a>(groups: impl IntoIterator<Item = &'a mut Vec<u32>>) -> Vec<Vec<usize>> {
    let mut groups: Vec<_> = groups.into_iter().collect();
    let mut by_target = HashMap::<u32, Vec<usize>>::new();
    for (i, keys) in groups.iter_mut().enumerate() {
        keys.sort_unstable();
        keys.dedup();
        for key in keys.drain(..) {
            by_target.entry(key).or_default().push(i);
        }
    }
    let mut providers: Vec<_> = by_target.into_iter().collect();
    providers.sort_unstable_by_key(|(target, choices)| (choices.len(), *target));
    providers.into_iter().enumerate().map(|(i, (_, choices))| {
        for &index in &choices {
            groups[index].push(i as u32);
        }
        choices
    }).collect()
}

/// Cover the union of all targets. Minimize, in order, unique primary,
/// extra and reach effects, summed weight, number of groups, then the
/// sorted sequence of group IDs. Each effect domain has its own namespace.
pub fn minimum(mut groups: Vec<Group>) -> Result<Vec<u32>, Error> {
    // Compress all four namespaces separately. Each input entry contributes
    // to at most one provider list or ordinal map. Cap that scratch space
    // before allocating it, independently of how many alternatives we visit.
    let mut room = MAX_UPDATES.checked_sub(groups.len()).ok_or(Error::Capacity)?;
    for g in &groups {
        for values in [&g.targets, &g.primary, &g.extra, &g.reach] {
            room = room.checked_sub(values.len()).ok_or(Error::Capacity)?;
        }
    }
    groups.sort_unstable_by_key(|g| g.id);
    for pair in groups.windows(2) {
        if pair[0].id == pair[1].id {
            return Err(Error::Duplicate(pair[0].id));
        }
    }
    let providers = incidence(groups.iter_mut().map(|g| &mut g.targets));
    let mut effects = [HashMap::new(), HashMap::new(), HashMap::new()];
    for g in &mut groups {
        for (ids, values) in effects.iter_mut().zip([&mut g.primary, &mut g.extra, &mut g.reach]) {
            for value in values {
                let next = ids.len() as u32;
                *value = *ids.entry(*value).or_insert(next);
            }
        }
    }
    if providers.is_empty() {
        return Ok(Vec::new());
    }
    let mut width = providers.len().max(groups.len());
    for ids in effects {
        width = width.max(ids.len());
    }
    let mut sets = Sets::new((width - 1) as u32);
    let mut initial = State::default();
    for i in 0..providers.len() {
        initial.remaining = sets.set(initial.remaining, i as u32, true)?;
    }

    // The stack records the parent and the choice whose suffix is pending.
    // Every transition removes its pivot, so no pending state can recur.
    let mut memo = HashMap::new();
    let mut stack = vec![Frame::new(initial, &sets)];
    let mut returned = None;
    let mut budget = BRANCHES;
    while let Some(frame) = stack.last_mut() {
        let choices = &providers[frame.pivot];
        if let Some(answer) = returned.take() {
            let index = choices[frame.next];
            frame.consider(answer, index, &groups[index], &mut sets)?;
            frame.next += 1;
            if frame.next == choices.len() {
                returned = frame.best;
                memo.insert(frame.state, returned.unwrap());
                stack.pop();
                continue;
            }
        }
        budget = budget.checked_sub(1).ok_or(Error::Budget)?;
        let state = frame.state.choose(&mut sets, &groups[choices[frame.next]])?;
        if state.remaining == 0 {
            returned = Some(Answer { score: (state.counts, 0, 0), selected: 0 });
        } else if let Some(&answer) = memo.get(&state) {
            returned = Some(answer);
        } else {
            stack.push(Frame::new(state, &sets));
        }
    }
    let mut root = returned.unwrap().selected;
    let mut selection = Vec::new();
    while root != 0 {
        let id = sets.first_difference(root, 0).0;
        selection.push(groups[id as usize].id);
        root = sets.set(root, id, false)?;
    }
    Ok(selection)
}
