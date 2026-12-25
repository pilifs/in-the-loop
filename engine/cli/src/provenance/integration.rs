//! A workspace landing selects existing commits. Only a generated merge
//! creates a new candidate. The requester and the incoming maker can differ.
use itl_standard::Oid;
use serde::{Deserialize, Serialize};
use std::{collections::HashSet, fmt};

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Integration {
    version: u32,
    pub(super) incoming: Oid,
    pub(super) resolutions: Vec<Oid>,
    pub(super) generated: bool,
    pub(super) candidate: Oid,
}

impl Integration {
    /// Validate a selection without opening Git objects for unrelated requests.
    pub(super) fn valid(&self, before: &Oid, commit: &Oid) -> bool {
        if self.version != 1 || &self.candidate != commit { return false; }
        let width = commit.to_string().len();
        let object = |id: &Oid| {
            let value = id.to_string();
            value.len() == width && value.bytes().any(|b| b != b'0')
        };
        if !object(before) || !object(commit) { return false; }
        let mut seen = HashSet::new();
        for id in std::iter::once(&self.incoming).chain(&self.resolutions) {
            if !object(id) || !seen.insert(id) { return false; }
        }
        if self.generated {
            // The writer generates a merge only for diverged heads.
            before != commit && !seen.contains(before) && !seen.contains(commit)
        } else {
            commit == self.resolutions.last().unwrap_or(&self.incoming)
        }
    }

    /// Match the writer's selection against the exact candidate. A resolution
    /// can have an older first parent if the line moved while it was prepared.
    pub(super) fn checked(self, before: &Oid, commit: &Oid, mut ancestry: impl FnMut(&Oid) -> Option<Vec<Oid>>) -> Option<Self> {
        if !self.valid(before, commit) { return None; }
        let mut tip = &self.incoming;
        for resolution in &self.resolutions {
            if !matches!(ancestry(resolution)?.as_slice(), [_, right] if right == tip) { return None; }
            tip = resolution;
        }
        if self.generated && !matches!(ancestry(commit)?.as_slice(), [left, right] if left == before && right == tip) {
            return None;
        }
        Some(self)
    }
}

impl fmt::Display for Integration {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "incoming {}", self.incoming)?;
        for id in &self.resolutions { write!(out, "  ·  resolution {id}")?; }
        if self.generated { write!(out, "  ·  writer merge {}", self.candidate)?; }
        Ok(())
    }
}
