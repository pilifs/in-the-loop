//! Counterproposals for an observed population. A labelled member of an
//! unordered group might have arrived last. Charge the full group once
//! when selecting peaks, including the members outside the population.
use super::{Error, Index, Report, Resources, Summary, PRESERVED};
use serde::Serialize;
use std::collections::BTreeMap;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub struct Witness {
    pub row: u32,
    pub group: Option<usize>,
}

/// One witness per dimension in slot, rate, size order. The three
/// maxima can occur at different decisions.
#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct Peaks {
    pub need: Resources,
    pub witnesses: [Witness; 3],
}

impl Peaks {
    fn include(&mut self, need: Resources, at: Witness) {
        if need.slots > self.need.slots {
            self.need.slots = need.slots;
            self.witnesses[0] = at;
        }
        if need.rate > self.need.rate {
            self.need.rate = need.rate;
            self.witnesses[1] = at;
        }
        if need.size > self.need.size {
            self.need.size = need.size;
            self.witnesses[2] = at;
        }
    }

    /// Retain loose limits. Never subtract the gate's tolerance from a
    /// measured peak, even when a smaller limit might also admit it.
    pub fn cover(&self, cap: Resources) -> Result<Resources, Error> {
        if !cap.valid() { return Err(Error::Invalid); }
        Ok(Resources {
            slots: cap.slots.max(self.need.slots),
            rate: cap.rate.max(self.need.rate),
            size: cap.size.max(self.need.size),
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Covered {
    pub summary: Summary,
    /// Only evidenced members can be positively preserved. The caller
    /// knows how many more labelled positions had no observation at all.
    pub preserved: usize,
}

#[derive(Debug, Serialize)]
pub struct Trial {
    pub original: Summary,
    pub proposal: Resources,
    pub covered: Covered,
}

impl Index {
    /// Select maxima in input order, then group order. Equal demand keeps
    /// the first witness. None means no visible demand for this label.
    pub fn peaks(&self, label: usize) -> Result<Option<Peaks>, Error> {
        if label >= 2 { return Err(Error::Invalid); }
        let mut peaks = None;
        let mut include = |need, at| {
            peaks.get_or_insert(Peaks { need, witnesses: [at; 3] }).include(need, at);
        };
        for (i, row) in self.rows.iter().enumerate() {
            if let Some(r) = row.filter(|r| r.labels[label]) {
                include(r.need, Witness { row: i as u32, group: None });
            }
        }
        for (i, (group, demand)) in self.ties.iter().enumerate() {
            if let Some(&row) = group.members.iter().find(|&&n| self.rows[n as usize].unwrap().labels[label]) {
                include(*demand, Witness { row, group: Some(i) });
            }
        }
        Ok(peaks)
    }

    /// Compare every original with the relaxation required to cover the
    /// observed peaks. Equal limits share one evaluation across both arms.
    /// An unknown stays open unless the gate establishes preservation.
    pub fn protect(&self, label: usize, caps: &[Resources]) -> Result<(Peaks, Vec<Trial>), Error> {
        let peaks = self.peaks(label)?.ok_or(Error::Invalid)?;
        let mut report = Report::default();
        let mut cache = BTreeMap::new();
        let mut evaluate = |cap: Resources| -> Result<Covered, Error> {
            let key = (cap.slots, cap.rate.to_bits(), cap.size);
            if let Some(value) = cache.get(&key) {
                return Ok(Covered::clone(value));
            }
            self.evaluate(cap, &mut report)?;
            let preserved = self.rows.iter().zip(&report.decisions)
                .filter(|(row, decision)| **decision == PRESERVED && row.is_some_and(|r| r.labels[label]))
                .count();
            let result = Covered { summary: std::mem::take(&mut report.summary), preserved };
            cache.insert(key, result.clone());
            Ok(result)
        };
        let mut trials = Vec::with_capacity(caps.len());
        for &cap in caps {
            let proposal = peaks.cover(cap)?;
            let original = evaluate(cap)?.summary;
            let covered = evaluate(proposal)?;
            if covered.summary.changed[label + 1] != 0 || covered.summary.extra[label + 1] != 0 {
                return Err(Error::Invalid);
            }
            trials.push(Trial { original, proposal, covered });
        }
        Ok((peaks, trials))
    }
}
