//! Reconcile one interrupted physical write under exclusive stream ownership.
//!
//! An independent proposal binds the prior witness, the head of the entire
//! ordered batch, its byte end and the exact lane deltas. It is written before
//! the body but deliberately buffered: a process crash can leave it usable,
//! a machine crash can lose it. It is never a durability receipt. Missing or
//! ambiguous evidence with an unwitnessed tail stops the stream.
use super::{
    create, recorder,
    witness::{self, Proposal},
    Observe, Registration, Result, Witness, LOG,
};
use itl_engine::journal;
use std::{
    fs::File,
    io::{self, BufReader, Read},
    os::unix::fs::{FileExt, OpenOptionsExt},
    path::Path,
};

const NAME: &str = "proposal-v1";

pub(super) fn init(dir: &Path) -> Result<()> {
    create(&dir.join(NAME))?.sync_all()?;
    Ok(())
}

fn private_write(path: &Path) -> Result<File> {
    let file = File::options()
        .read(true)
        .write(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    crate::check_private(&file.metadata()?, false)?;
    Ok(file)
}

pub(super) struct Slot(File);

impl Slot {
    pub(super) fn open(dir: &Path) -> Result<Self> {
        Ok(Self(private_write(&dir.join(NAME))?))
    }

    pub(super) fn save(&self, proposal: &Proposal) -> io::Result<()> {
        self.0.write_all_at(&proposal.frame, 0)?;
        self.0.set_len(proposal.frame.len() as u64)
    }

    /// Never guess the new head from the last readable frame. In particular,
    /// an intact first group of a two-group append is an incomplete batch.
    pub(super) fn reconcile(&self, dir: &Path, reg: &Registration, pin: &mut Witness) -> Result<()> {
        let mut body = private_write(&dir.join(LOG))?;
        body.try_lock()?;
        let size = body.metadata()?.len();
        let slot_len = self.0.metadata()?.len();
        if slot_len < 36 || slot_len > (witness::MAX_DELTA + 36) as u64 {
            return Err("unexplained shadow suffix, preserve stream".into());
        }
        let mut raw_proposal = vec![0; slot_len as usize];
        self.0.read_exact_at(&mut raw_proposal, 0)?;
        let proposal = pin.decode(&mut raw_proposal.as_slice())?;
        let (head, end) = proposal.boundary();
        if raw_proposal.len() != proposal.frame.len()
            || end != size
            || end <= pin.end
            || end - pin.end > journal::grouped::MAX_ENCODED as u64
            || head.next > recorder::MAX_ROWS
            || head.next - pin.head.next > recorder::MAX_BATCH as u64
        {
            return Err("unexplained shadow suffix, preserve stream".into());
        }

        // The witness must independently prove the prefix. Extending its
        // verified history checks every group and the proposed final head.
        let prefix = BufReader::new((&mut body).take(pin.end));
        let mut history = journal::history(prefix, reg.identity(), Observe, &pin.head)?;
        let mut suffix = vec![0; (end - pin.end) as usize];
        body.read_exact_at(&mut suffix, pin.end)?;
        history.extend(&suffix[..], head)?;
        recorder::identities(&history)?;
        drop(history);

        // A sync failure can leave readable pages that will never reach
        // disk. Rewrite exactly the verified range, including after a second
        // interruption. No truncation, prefix rewrite or project dependency.
        body.write_all_at(&suffix, pin.end)?;
        body.sync_data()?;
        let mut check = vec![0; suffix.len()];
        body.read_exact_at(&mut check, pin.end)?;
        if check != suffix || body.metadata()?.len() != end {
            return Err("shadow suffix changed during recovery".into());
        }
        pin.publish(proposal)?;
        Ok(())
    }
}
