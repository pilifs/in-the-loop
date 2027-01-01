//! Follow a fixed set of alternatives as observations arrive. A key is
//! the identity of a mutable context, stable across the entire stream.
use crate::dependencies::Populations;
use std::collections::HashMap;
use std::hash::Hash;

/// Disjoint counts. A missing observation still permits a direct change
/// if the original inputs were known. Exclude inadmissible edits upstream.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Choice {
    pub same: u64,
    pub changed: u64,
    pub unknown: u64,
    pub dependent: u64,
    /// Zero-based offset of the first change with intact context.
    pub first: Option<u64>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ChoiceError {
    /// An attributed comparison reserves choice zero for the original.
    Control,
    Offset,
    Unknown(usize),
}

#[derive(Default)]
struct Group {
    changed: Populations<64>,
    unknown: Populations<64>,
    same: Populations<64>,
    seen: u64,
}

/// An append-only comparison. Memory depends on the number of alternatives
/// and affected keys. No event, edge or per-event outcome is retained.
/// A later observation may join any number of previously independent keys.
pub struct Alternatives<K> {
    next: u64,
    first: Vec<Option<u64>>,
    groups: Vec<Group>,
    blocked: HashMap<K, Box<[u64]>>,
    inherited: Vec<u64>,
    edits: Vec<u64>,
}

impl<K: Copy + Hash + Eq> Alternatives<K> {
    /// Width is the number of alternatives, including any unedited control.
    /// Allocate for a trusted, bounded menu before admitting observations.
    pub fn new(width: usize) -> Option<Self> {
        if width == 0 { return None; }
        let words = width.div_ceil(64);
        let mut first = Vec::new();
        first.try_reserve_exact(width).ok()?;
        first.resize(width, None);
        let mut groups = Vec::new();
        groups.try_reserve_exact(words).ok()?;
        groups.resize_with(words, Group::default);
        Some(Self {
            next: 0, first, groups, blocked: HashMap::new(),
            inherited: vec![0; words], edits: vec![0; words],
        })
    }

    pub fn next_offset(&self) -> u64 { self.next }

    pub fn width(&self) -> usize { self.first.len() }

    // The most recent successful push leaves one bit set per alternative
    // that could not reuse this observation, even when writes was empty.
    pub(super) fn losses(&self) -> &[u64] { &self.inherited }

    /// Whether the next read of this context would inherit a divergence.
    pub fn blocked(&self, choice: usize, key: &K) -> Option<bool> {
        self.first.get(choice)?;
        Some(self.blocked.get(key).is_some_and(|words| words[choice / 64] >> (choice % 64) & 1 != 0))
    }

    /// One zero-based choice, including occurrences that did not write.
    pub fn summary(&self, choice: usize) -> Option<Choice> {
        let first = *self.first.get(choice)?;
        let group = &self.groups[choice / 64];
        let bit = choice % 64;
        let same = group.same.total(bit);
        let changed = group.changed.total(bit);
        let unknown = group.unknown.total(bit);
        let dependent = self.next - same - changed - unknown;
        Some(Choice { same, changed, unknown, dependent, first })
    }

    /// Read all contexts, including each previous value being overwritten.
    /// Inherited divergence takes precedence over a direct change, which
    /// takes precedence over an unavailable original result. Anything
    /// except agreement blocks reuse through every written key.
    ///
    /// `changed` lists alternative indices whose request or decision differs
    /// on the recorded inputs. Duplicate indices and keys have no effect.
    /// Validate before consuming the occurrence. No dispatch is possible.
    pub fn push(
        &mut self, offset: u64, reads: &[K], writes: &[K], available: bool, changed: &[usize],
    ) -> Result<(), ChoiceError> {
        if self.next != offset || offset == u64::MAX {
            return Err(ChoiceError::Offset);
        }
        self.edits.fill(0);
        for &i in changed {
            if i >= self.first.len() { return Err(ChoiceError::Unknown(i)); }
            self.edits[i / 64] |= 1 << (i % 64);
        }

        self.inherited.fill(0);
        for key in reads.iter().chain(writes) {
            if let Some(bits) = self.blocked.get(key) {
                for (word, &incoming) in self.inherited.iter_mut().zip(bits.iter()) {
                    *word |= incoming;
                }
            }
        }
        let mut any = false;
        for (i, group) in self.groups.iter_mut().enumerate() {
            let prior = self.inherited[i];
            let direct = self.edits[i] & !prior;
            group.changed.add(direct);
            let mut new = direct & !group.seen;
            group.seen |= direct;
            while new != 0 {
                self.first[64 * i + new.trailing_zeros() as usize] = Some(offset);
                new &= new - 1;
            }
            let intact = !(prior | direct);
            let blocked = if available {
                group.same.add(intact);
                !intact
            } else {
                group.unknown.add(intact);
                u64::MAX
            };
            self.inherited[i] = blocked;
            any |= blocked != 0;
        }
        // Every write also reads. A zero union can never clear an
        // existing block, so unaffected keys need no entry at all.
        if any {
            for &key in writes {
                self.blocked.entry(key)
                    .and_modify(|bits| bits.copy_from_slice(&self.inherited))
                    .or_insert_with(|| self.inherited.clone().into_boxed_slice());
            }
        }
        self.next += 1;
        Ok(())
    }
}
