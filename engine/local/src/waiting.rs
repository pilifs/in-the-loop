//! Many programs can want to add to one journal at the same time. Each write
//! waits for the disk, so one after the other would take as long as all these
//! waits together. In the second format whoever gets the lock also writes for
//! those who wait for it: a group for each request, all with the same syncs.
//!
//! A request is a file in the folder `waiting`. Its owner keeps it locked, so
//! the file alone shows whether anybody still waits. A helper takes it by
//! giving it another name, after which it can no longer be withdrawn. It
//! writes the answer before the groups, with the head that the answer builds
//! on, and a mark after them. If it stops in between, the owner looks whether
//! that head was confirmed, so it never gets a wrong answer.

// See [super::past].
#![allow(private_bounds)]

use super::{fresh, location, past::{Open, Past, Subject}, private, rows, Busy, Door, Pause, Result, BRIEF, PATIENT};
use itl_engine::journal::{tail::{sealed, unsealed}, Head};
use itl_standard::Archive;
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::value::{to_raw_value, RawValue};
use std::{
    fs::{self, File, TryLockError}, io::{self, Read}, os::unix::fs::{FileExt, OpenOptionsExt}, panic::{catch_unwind, AssertUnwindSafe},
    path::{Path, PathBuf}, thread::{self, JoinHandle}, time::{Duration, Instant},
};

/// What one write takes in for others. Somebody waits for the helper as well,
/// so whoever brings much more than the others gets the lock for it.
const MOST: usize = 256;
const BYTES: usize = 1024 * 1024;
const LARGE: usize = 256 * 1024;

/// It counts once this head is confirmed, whose group ends at this byte.
/// Requests are judged together with what earlier ones of the same write add.
#[derive(Serialize, Deserialize)]
struct Answer { head: Head, end: u64, reply: Box<RawValue> }

/// What is asked, then the answer, then the mark that makes it count. Each
/// part has its digest, so nobody takes half of one for all of it.
struct Request { file: File, path: PathBuf, asked: Vec<u8>, end: u64 }

impl Request {
    /// Read the request of somebody who still waits.
    fn find(path: PathBuf) -> Result<Option<Self>> {
        let file = File::options().read(true).write(true).custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(&path)?;
        super::check_private(&file.metadata()?, false)?;
        match file.try_lock_shared() {
            Err(TryLockError::WouldBlock) => {}
            Err(TryLockError::Error(e)) => return Err(e.into()),
            Ok(()) => {
                // Its owner is gone. One that is just being made has no lock for a moment.
                let new = path.extension().is_some_and(|name| name == "new");
                if !new || file.metadata()?.modified()?.elapsed()? > Duration::from_secs(60) { fs::remove_file(&path)?; }
                return Ok(None);
            }
        }
        let Some((asked, _)) = unsealed(&mut At(&file, 0))? else { return Ok(None) };
        let end = asked.len() as u64 + super::AROUND;
        Ok(Some(Self { file, path, asked, end }))
    }

    fn named(&self, state: &str) -> PathBuf { self.path.with_extension(state) }

    /// The answer, where it ends, and whether it has its mark.
    fn answer(&self) -> Result<Option<(Answer, u64, bool)>> {
        if self.file.metadata()?.len() <= self.end { return Ok(None); }
        let mut rest = At(&self.file, self.end);
        // Somebody can be writing it at this moment.
        let Ok(Some((text, _))) = unsealed(&mut rest) else { return Ok(None) };
        let end = rest.1;
        Ok(Some((serde_json::from_slice(&text)?, end, matches!(unsealed(&mut rest), Ok(Some(_))))))
    }

    fn write_answer(&self, answer: &Answer) -> Result<u64> {
        let text = sealed(&serde_json::to_vec(answer)?)?;
        self.file.set_len(self.end)?;
        self.file.write_all_at(&text, self.end)?;
        Ok(self.end + text.len() as u64)
    }

    fn mark(&self, end: u64) -> Result<()> { Ok(self.file.write_all_at(&sealed(b"")?, end)?) }
}

/// A request of this process, which removes it in the end.
struct Own(Request);

impl Own {
    fn post(dir: &Path, asked: &[u8]) -> Result<Self> {
        let folder = dir.join("waiting");
        super::folder(&folder)?;
        let path = folder.join(format!("{}.new", fresh()?));
        let file = File::options().read(true).write(true).create_new(true).mode(0o600).open(&path)?;
        let own = Self(Request { file, path, asked: vec![], end: asked.len() as u64 + super::AROUND });
        own.0.file.try_lock()?;
        own.0.file.write_all_at(&sealed(asked)?, 0)?;
        fs::rename(&own.0.path, own.0.named("wait"))?;
        Ok(own)
    }

    /// Nobody can take it after this. False if somebody has it already.
    fn withdraw(&self) -> Result<bool> {
        match fs::remove_file(self.0.named("wait")) {
            Err(e) if e.kind() != io::ErrorKind::NotFound => Err(e.into()),
            gone => Ok(gone.is_ok()),
        }
    }
}

impl Drop for Own {
    fn drop(&mut self) { for state in ["new", "wait", "taken", "again"] { let _ = fs::remove_file(self.0.named(state)); } }
}

struct At<'a>(&'a File, u64);

impl Read for At<'_> {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        let n = self.0.read_at(buf, self.1)?;
        self.1 += n as u64;
        Ok(n)
    }
}

/// Nobody can say yet what became of a request.
#[derive(Debug)]
pub(super) struct Unsure;

impl std::fmt::Display for Unsure {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result { f.write_str("another command took this request and did not finish, so it may be recorded or not") }
}

impl std::error::Error for Unsure {}

/// A request of this process, or what somebody else has asked.
pub enum Asked<'a, Q> { Own(&'a Q), Other(&'a [u8]) }

/// A program that adds to a journal to which others may be adding as well.
/// Between two writes it keeps what it knows, but not the lock.
pub struct Together<S: Subject = Archive> {
    dir: PathBuf, waits: [Duration; 2], kept: Option<Open<S>>,
    /// The upkeep that goes on meanwhile, which returns how long it took.
    aside: Option<JoinHandle<rows::Result<Duration>>>,
    /// Until when the next one can wait.
    rest: Option<Instant>,
}

impl Together {
    /// The history of a checkout.
    pub fn at(root: &Path) -> Result<Self> { Ok(Self::of(location(root, true)?, BRIEF)) }
}

impl<S: Subject> Together<S> {
    /// How long to wait if nobody can help. In the second format there is more time.
    pub(super) fn of(dir: PathBuf, wait: Duration) -> Self { Self { dir, waits: [wait, PATIENT], kept: None, aside: None, rest: None } }

    /// Call this once the answers are out. Now and then the rows since the last table become a new one. Others can go on
    /// meanwhile, and if nobody does it, the next command has more to read.
    pub fn upkeep(&mut self) {
        self.finish();
        if let Some(kept) = &mut self.kept { kept.upkeep(); }
    }

    /// The same for a program that goes on itself. This takes about a tenth of the time at most.
    pub fn upkeep_aside(&mut self) {
        if self.aside.as_ref().is_some_and(|aside| !aside.is_finished()) { return; }
        self.finish();
        let resting = self.rest.is_some_and(|rest| Instant::now() < rest);
        if !self.kept.as_ref().is_some_and(|kept| kept.past.long(resting)) { return; }
        let (dir, start) = (self.dir.clone(), Instant::now());
        self.aside = Some(thread::spawn(move || Past::<S>::merge(&dir).map(|()| start.elapsed())));
    }

    /// Wait for the upkeep that goes on.
    fn finish(&mut self) {
        let Some(aside) = self.aside.take() else { return };
        match (aside.join().expect("making a table does not panic"), &mut self.kept) {
            (Ok(took), _) => self.rest = Some(Instant::now() + 9 * took),
            (Err(error), Some(kept)) => kept.warning = Some(error.to_string()),
            _ => {}
        }
    }

    /// Upkeep that failed since the last look.
    pub(super) fn warning(&mut self) -> Option<String> {
        let kept = self.kept.as_mut()?;
        kept.past.warning().or(kept.warning.take())
    }

    /// Add what these requests ask for, in this order and with one write.
    /// Returns the answers to all of them, or only the first one if somebody
    /// else has given it. `judge` gets one request at a time, prepares its
    /// records and returns the answer. It can be a request of this process or
    /// of one that waits, so it may not depend on anything else. It returns
    /// nothing for what it cannot read. `text` makes a request that others can
    /// read, which takes time and is only needed if this one has to wait.
    pub fn add<Q, R: Serialize + DeserializeOwned>(
        &mut self, asked: &[Q], text: impl Fn(&Q) -> Vec<u8>, mut judge: impl FnMut(&mut Open<S>, Asked<Q>) -> Option<R>,
    ) -> Result<Vec<R>> {
        let first = asked.first().ok_or("nothing to add")?;
        let mut own = None;
        let given = |reply: Box<RawValue>| Ok(vec![serde_json::from_str(reply.get())?]);
        for help in [true, false] {
            let mut open = match self.next(|| text(first), &mut own)? {
                Turn::Answered(reply) => return given(reply),
                Turn::Mine(open) => *open,
            };
            // It can have been answered at the last moment, or by somebody who then stopped.
            if let Some((answer, _, marked)) = own.as_ref().map(|own: &Own| own.0.answer()).transpose()?.flatten() {
                if marked || open.confirmed(&answer.head, answer.end)? { return given(answer.reply); }
            }
            // From here on this process does its own request. So neither this helper nor the next one may find it.
            own = None;
            let replies = asked.iter().map(|asked| judge(&mut open, Asked::Own(asked)).ok_or("this request cannot be read")).collect::<std::result::Result<_, _>>()?;
            let helped = if help { open.help(&mut judge) } else { Ok(vec![]) };
            // Whatever went wrong there must not end up in this write. So start again, for these requests alone.
            let Ok(helped) = helped else { continue };
            S::confirm(&mut open)?;
            // If a mark cannot be written, its owner finds the head.
            for (request, end) in helped { let _ = request.mark(end); }
            self.kept = Some(open.without_lock());
            return Ok(replies);
        }
        unreachable!("a request alone is always answered")
    }

    /// Wait for the lock or for an answer.
    fn next(&mut self, asked: impl Fn() -> Vec<u8>, own: &mut Option<Own>) -> Result<Turn<S>> {
        let (start, mut door, mut pause) = (Instant::now(), Door::open(&self.dir, true)?, Pause::new());
        let [mut wait, patient] = self.waits;
        let mut taken = false;
        loop {
            if door.enter()? {
                return Ok(Turn::Mine(Box::new(S::writer(&self.dir, door.lock(), self.kept.take())?)));
            }
            if own.is_none() && private(&self.dir.join("ends"), false)? {
                // If this cannot be written, waiting for the lock still works.
                *own = Own::post(&self.dir, &asked()).ok();
                // Here everybody has a turn soon. So a long wait only means that the disk is slow.
                if own.is_some() { wait = patient; }
            }
            if let Some(own) = &own {
                if let Some((answer, _, true)) = own.0.answer()? { return Ok(Turn::Answered(answer.reply)); }
            }
            if start.elapsed() >= wait {
                if taken { return Err(Unsure.into()); }
                // Somebody is writing it, or did and stopped. Only the end of that says what became of it.
                taken = own.as_ref().map(Own::withdraw).transpose()? == Some(false);
                if !taken { return Err(Busy(wait).into()); }
                wait += patient;
            }
            pause.rest(start + wait);
        }
    }
}

impl<S: Subject> Drop for Together<S> { fn drop(&mut self) { self.finish(); } }

impl<S: Subject> Open<S> {
    /// Judge the requests of all who wait, for the next write.
    fn help<Q, R: Serialize>(&mut self, judge: &mut impl FnMut(&mut Self, Asked<Q>) -> Option<R>) -> Result<Vec<(Request, u64)>> {
        let mut helped = vec![];
        let (Some(_), Ok(files)) = (&self.ends, fs::read_dir(self.past.dir.join("waiting"))) else { return Ok(helped) };
        let mut bytes = 0;
        for file in files.flatten() {
            if helped.len() == MOST || bytes > BYTES { break; }
            // Whatever is wrong with a request is for its owner to find out.
            let Ok(Some(request)) = self.take(file.path()) else { continue };
            bytes += request.asked.len();
            let reply = catch_unwind(AssertUnwindSafe(|| judge(self, Asked::Other(&request.asked)))).map_err(|_| "a request that cannot be judged")?;
            // Without an answer it stays taken, and its owner does it alone.
            let Some(reply) = reply else { continue };
            let end = request.write_answer(&Answer { head: self.past.head.clone(), end: self.past.end, reply: to_raw_value(&reply)? })?;
            helped.push((request, end));
        }
        Ok(helped)
    }

    /// Take a request, unless somebody else has to deal with it.
    fn take(&self, path: PathBuf) -> Result<Option<Request>> {
        let Some(request) = Request::find(path)?.filter(|request| request.asked.len() <= LARGE) else { return Ok(None) };
        if request.path.extension().is_some_and(|name| name == "wait") {
            // This fails if its owner has just withdrawn it.
            fs::rename(&request.path, request.named("taken"))?;
            return Ok(Some(request));
        }
        if let Some((answer, end, marked)) = request.answer()? {
            if marked { return Ok(None); }
            if self.confirmed(&answer.head, answer.end)? {
                request.mark(end)?;
                return Ok(None);
            }
        }
        // Whoever took this has stopped, or could not write what it asks for. If that happens twice, the request can be the reason.
        let once = request.path.extension().is_some_and(|name| name == "taken");
        if once { fs::rename(&request.path, request.named("again"))?; }
        Ok(once.then_some(request))
    }
}

enum Turn<S: Subject> { Answered(Box<RawValue>), Mine(Box<Open<S>>) }

#[cfg(test)]
mod tests;
