//! Opt-in Linux shadow stream. Only fixed, untrusted observations.
//! No dispatch, publication, production journal or permission change.
mod lanes;
mod recorder;
mod recovery;
mod witness;

use crate::{
    agents::{checkout, Switch},
    check_private, fresh, location, private, Result,
};
use itl_engine::{
    journal::{Identity, Journal, Local},
    sha256, At, Rule,
};
use itl_standard::Id;
pub use recorder::{bulk, export, record};
use serde::{Deserialize, Serialize};
use std::{
    fs::{DirBuilder, File, TryLockError},
    io::{Read, Write},
    os::unix::fs::{DirBuilderExt, OpenOptionsExt},
    path::{Path, PathBuf},
    time::Duration,
};
use witness::Witness;

const LANES: usize = 32;
const NAME: &str = "inbox-shadow-v1";
const LOG: &str = "observations-v1";
const LEASE: &str = "live";
const REG: &str = "registration";

/// Check all of these paths against the worktree's ignore rules before enrollment.
pub fn lane_paths() -> impl Iterator<Item = String> {
    (0..LANES).map(|n| format!(".itl/runtime/inbox-v1/{}", lanes::name(n)))
}

/// Identity of a reduced source occurrence. at_ms is first observation
/// time and can change on redelivery. No free-form agent payload.
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Observation {
    pub id: String,
    pub session: Id,
    pub client: String,
    pub kind: String,
    pub at_ms: u64,
}

impl Observation {
    fn validate(&self) -> Result<()> {
        let valid = match self.kind.as_str() {
            "SessionStarted" | "ToolStarted" | "ToolFinished" | "TurnStopped" | "EventLost" => true,
            "TurnStarted" => self.client == "agy",
            // agy can translate SessionStart and Stop using subagent
            // identity or termination reason, beyond its raw hook list.
            "TurnFailed" => self.client != "codex",
            "SubagentStarted" | "TurnInterrupted" => true,
            "SessionEnded" | "PromptSubmitted" | "SubagentStopped" | "CompactionStarted" | "CompactionFinished" => {
                self.client != "agy"
            }
            _ => false,
        };
        if !valid
            || !matches!(self.client.as_str(), "claude" | "codex" | "agy")
            || self.at_ms > i64::MAX as u64
            || self.id.len() != 64
            || !self.id.bytes().all(|c| matches!(c,b'0'..=b'9'|b'a'..=b'f'))
        {
            return Err("invalid shadow observation".into());
        }
        Ok(())
    }
    fn lane(&self) -> usize {
        sha256(&self.session.0.to_be_bytes())[0] as usize % LANES
    }
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Registration {
    stream: String,
    boot: [u8; 32],
    root: lanes::Pin,
    git: lanes::Pin,
    directory: lanes::Pin,
    files: Vec<lanes::Pin>,
}
impl Registration {
    fn identity(&self) -> Identity<'_> {
        Identity {
            stream: &self.stream,
            revision: "itl-shadow/v1",
            slots: 1,
        }
    }
}

// Shadow groups deliberately have no authority or external effects.
#[derive(Clone, Serialize)]
struct Observe;
impl Rule for Observe {
    type Input = Observation;
    type State = ();
    type Decision = ();
    type Effect = ();
    fn transition(&self, _: &mut (), _: At, _: &Observation, _: &mut Vec<()>) {}
}

fn on(root: &Path) -> Result<PathBuf> {
    let (top, git) = checkout(root)?;
    if top != root || !Switch::of(root, &git)?.is_on() {
        return Err("requires existing worktree consent".into());
    }
    Ok(git)
}

fn create(path: &Path) -> Result<File> {
    Ok(File::options()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?)
}

fn read(path: &Path) -> Result<File> {
    let file = File::options()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    check_private(&file.metadata()?, false)?;
    Ok(file)
}

// The private cursor can outlive buffered frames. Never refill their byte
// range on another boot before the owner has reconciled the old generation.
fn boot() -> Result<[u8; 32]> {
    let mut id = [0; 36];
    File::open("/proc/sys/kernel/random/boot_id")?.read_exact(&mut id)?;
    Ok(sha256(&id))
}

/// Enroll only a disposable, explicitly opted-in worktree. Never adopt
/// existing lanes or recover by silently initializing a new history.
pub fn enroll(root: &Path) -> Result<()> {
    let git = on(root)?;
    let boot = boot()?;
    let base = location(root, true)?;
    let dir = base.join(NAME);
    DirBuilder::new().mode(0o700).create(&dir)?;
    File::open(base.parent().ok_or("missing state root")?)?.sync_all()?;
    File::open(&base)?.sync_all()?;
    let inbox = match lanes::dir(root, true) {
        Ok(inbox) => inbox,
        Err(err) => {
            let _ = std::fs::remove_dir(&dir);
            return Err(err);
        }
    };
    let reg = Registration {
        stream: format!("shadow-{}", fresh()?),
        boot,
        root: lanes::Pin::of(&File::open(root)?)?,
        git: lanes::Pin::of(&File::open(git)?)?,
        directory: lanes::Pin::of(&inbox)?,
        files: lanes::create(&inbox)?,
    };
    recovery::init(&dir)?;
    let journal = Journal::create(Local::create(dir.join(LOG))?, reg.identity(), Observe)?;
    Witness::create(&dir, &reg.stream, journal.head(), journal.committed_bytes())?;
    create(&dir.join(LEASE))?.sync_all()?;
    // Publish the registration last.
    let mut file = create(&dir.join(REG))?;
    let body = serde_json::to_vec(&reg)?;
    file.write_all(&sha256(&body))?;
    file.write_all(&body)?;
    file.sync_all()?;
    File::open(&dir)?.sync_all()?;
    Ok(())
}

fn registered(root: &Path) -> Result<(PathBuf, Registration)> {
    let git = on(root)?;
    let base = location(root, false)?;
    let dir = base.join(NAME);
    if !private(&base, true)? || !private(&dir, true)? {
        return Err("shadow stream is not enrolled".into());
    }
    let mut bytes = Vec::new();
    read(&dir.join(REG))?.take(8193).read_to_end(&mut bytes)?;
    if bytes.len() < 32 || bytes.len() > 8192 || bytes[..32] != sha256(&bytes[32..]) {
        return Err("invalid enrollment".into());
    }
    let reg: Registration = serde_json::from_slice(&bytes[32..])?;
    if reg.files.len() != LANES
        || reg.root != lanes::Pin::of(&File::open(root)?)?
        || reg.git != lanes::Pin::of(&File::open(git)?)?
    {
        return Err("worktree or Git identity changed".into());
    }
    Ok((dir, reg))
}

fn live(dir: &Path) -> Result<bool> {
    // A parked or dead recorder releases its lock immediately. Even if
    // locked, a stale or future heartbeat may only upgrade to strict.
    let file = read(&dir.join(LEASE))?;
    Ok(matches!(file.try_lock_shared(), Err(TryLockError::WouldBlock))
        && file.metadata()?.modified()?.elapsed()? <= Duration::from_secs(2))
}

pub fn submit(root: &Path, row: Observation, strict: bool) -> Result<&'static str> {
    let (dir, reg) = registered(root)?;
    if reg.boot != boot()? {
        return Err("boot changed, preserve and reconcile the old inbox before further capture".into());
    }
    let strict = strict
        || matches!(
            row.kind.as_str(),
            "TurnStopped" | "TurnFailed" | "TurnInterrupted" | "SessionEnded"
        );
    let staged = lanes::append(root, &reg, row, || strict || !live(&dir).unwrap_or(false))?;
    Ok(if staged { "Staged" } else { "Queued" })
}
