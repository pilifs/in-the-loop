//! Optional local adapters. The caller owns all event recording and disclosure.

#[cfg(feature = "git")]
pub mod git;
#[cfg(feature = "harness")]
pub mod harness;
#[cfg(feature = "jj")]
pub mod jj;

/// One resolved Git commit. No paths, messages or author identities.
#[cfg(feature = "git")]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Commit {
    pub id: String,
    pub parents: Vec<String>,
}
