//! V1 has no free-text fields. Provider-specific data stays at the boundary.
use serde::{Deserialize, Serialize};
use std::{fmt, str::FromStr};

/// Scoped to a single repository stream. Producers reuse the ID on retry.
/// Session, invocation and contribution IDs are their opening record IDs.
#[derive(Clone, Copy, Debug, Eq, Hash, Ord, PartialEq, PartialOrd, Serialize, Deserialize)]
#[serde(try_from = "String", into = "String")]
pub struct Id(pub u128);

impl fmt::Display for Id {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{:032x}", self.0)
    }
}

impl From<Id> for String {
    fn from(id: Id) -> Self { id.to_string() }
}

impl FromStr for Id {
    type Err = &'static str;

    fn from_str(raw: &str) -> Result<Self, Self::Err> {
        if raw.len() != 32 || !lower_hex(raw) {
            return Err("expected a 32-digit lowercase ID");
        }
        u128::from_str_radix(raw, 16).map(Id).map_err(|_| "invalid ID")
    }
}

impl TryFrom<String> for Id {
    type Error = &'static str;
    fn try_from(raw: String) -> Result<Self, Self::Error> { raw.parse() }
}

fn lower_hex(raw: &str) -> bool {
    raw.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

/// Full Git object name. The width identifies SHA-1 or SHA-256.
#[derive(Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct Oid(String);

impl TryFrom<String> for Oid {
    type Error = &'static str;
    fn try_from(raw: String) -> Result<Self, Self::Error> {
        if matches!(raw.len(), 40 | 64) && lower_hex(&raw) {
            Ok(Self(raw))
        } else {
            Err("expected a full lowercase Git object ID")
        }
    }
}

impl fmt::Display for Oid {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { f.write_str(&self.0) }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub enum Source { Git, Jj, Harness, Operator, Extension }

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub enum Client { Codex, Claude, Other }

/// A logical participant may be reused across sessions and client launches.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Agent {
    pub id: Id,
    pub client: Client,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub enum Outcome { Exit(i32), Signal(i32), LaunchFailed }

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Fact {
    Observed { commit: Oid, parents: Vec<Oid> },
    Session { agent: Agent },
    Started {
        session: Id,
        /// Unix milliseconds as reported by the observer. Never orders events.
        at_ms: u64,
        base: Option<Oid>,
        /// SHA-256 of an explicitly selected file, if any.
        instructions: Option<[u8; 32]>,
    },
    Finished { invocation: Id, outcome: Outcome },
    Linked { session: Id, commit: Oid },
    Withdrawn { assertion: Id },
    Gap { invocation: Id },
    /// Preserve a reference even when the application that understands it is absent.
    Extension { topic: u32, cause: Id, sha256: [u8; 32] },
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Record {
    pub version: u16,
    pub id: Id,
    pub source: Source,
    pub fact: Fact,
}

impl Record {
    pub fn new(id: Id, source: Source, fact: Fact) -> Self {
        Self { version: 1, id, source, fact }
    }

    pub(crate) fn valid(&self) -> bool {
        if self.version != 1 {
            return false;
        }
        match (&self.fact, self.source) {
            (Fact::Observed { commit, parents }, Source::Git | Source::Jj) => {
                parents.iter().all(|p| p != commit && p.0.len() == commit.0.len())
            }
            (Fact::Session { .. } | Fact::Started { .. } | Fact::Finished { .. }
                | Fact::Gap { .. }, Source::Harness)
            | (Fact::Linked { .. } | Fact::Withdrawn { .. }, Source::Operator | Source::Harness)
            | (Fact::Extension { .. }, Source::Extension) => true,
            _ => false,
        }
    }
}
