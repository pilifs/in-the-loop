//! Share a data sync across independent canonical groups. Each keeps its
//! own parent, decisions, head and effect IDs. The grouping of writes is
//! invisible to readers and replay.
use super::{invalid, Committed, Event, Head, Journal, JournalRule, Local, Store, HASH_BYTES, MAX_BYTES};
use std::io;

/// Total events across all groups in one call.
pub const MAX_EVENTS: usize = 4096;
/// Bound the concatenation by one full-size v1 frame. Counting the length
/// and checksum here keeps a single maximum-size payload admissible.
pub const MAX_ENCODED: usize = 4 + MAX_BYTES + HASH_BYTES;

/// A store that can append concatenated, complete journal frames in order.
/// Verify the current byte end against `start` before appending.
/// Success must cover every byte through a single durability boundary.
/// A failed call can leave any prefix, including part of a frame.
pub trait GroupStore: Store {
    fn persist_groups(&mut self, start: u64, frames: &[u8]) -> io::Result<()>;
}

impl GroupStore for Local {
    fn persist_groups(&mut self, start: u64, frames: &[u8]) -> io::Result<()> {
        if self.0.metadata()?.len() != start {
            return Err(invalid("journal extent changed"));
        }
        self.persist(frames)
    }
}

fn append(frames: &mut Vec<u8>, frame: &[u8]) -> io::Result<()> {
    if frame.len() > MAX_ENCODED - frames.len() {
        return Err(invalid("group commit exceeds encoded byte limit"));
    }
    frames.extend_from_slice(frame);
    Ok(())
}

impl<R: JournalRule, S: GroupStore> Journal<R, S> {
    /// Commit consecutive nonempty groups at the expected offset. Hold
    /// exclusive ownership throughout. The caller must durably record the
    /// final head and absolute byte boundary in `witness` after the data
    /// sync. Release receipts and advance external cursors only on success.
    ///
    /// [MAX_EVENTS] and [MAX_ENCODED] apply across all groups. As with
    /// [Journal::commit], domain refusals are decisions. A structural or
    /// encoding error rejects the entire call before I/O. After an I/O error
    /// an arbitrary prefix may survive, even a whole number of valid groups.
    /// Any error consumes the writer and withholds all receipts. Retain the
    /// prior pin and ordered proposals independently for reconciliation.
    /// [Journal::resolve] handles only one successor.
    /// Never retry a failed sync by simply syncing the same bytes again.
    pub fn commit_groups(
        self,
        first: u64,
        groups: &[&[Event<R::Input>]],
        witness: impl FnOnce(&Head, u64) -> io::Result<()>,
    ) -> io::Result<(Self, Vec<Committed<R>>)> {
        self.commit_groups_with(first, groups, |_, _| Ok(()), |(), head, end| witness(head, end))
    }

    /// As [Journal::commit_groups], with a preparation step for a host that
    /// needs to bind the proposed head and end to independent recovery data.
    /// Called once after validation and before the first body write. Its
    /// result is passed only to the witness, after a successful body sync.
    /// Neither a proposal nor a successful body sync permits publication.
    pub fn commit_groups_with<T>(
        mut self,
        first: u64,
        groups: &[&[Event<R::Input>]],
        prepare: impl FnOnce(&Head, u64) -> io::Result<T>,
        witness: impl FnOnce(T, &Head, u64) -> io::Result<()>,
    ) -> io::Result<(Self, Vec<Committed<R>>)> {
        let start = self.end;
        if first != self.head.next || groups.is_empty() || groups.len() > MAX_EVENTS {
            return Err(invalid("unexpected offset or group count"));
        }
        let mut remaining = MAX_EVENTS;
        for inputs in groups {
            if inputs.is_empty() || inputs.len() > remaining {
                return Err(invalid("empty group or too many events"));
            }
            remaining -= inputs.len();
        }

        let mut frames = Vec::new();
        let mut committed = Vec::with_capacity(groups.len());
        for &inputs in groups {
            let (group, end) = self.batch.build(
                &mut self.owner.playback(), &self.head.sha256, self.end, self.head.next, inputs,
            )?;
            append(&mut frames, &self.batch.frame.0)?;
            self.head = group.head.clone();
            self.end = end;
            committed.push(group);
        }
        let proposal = prepare(&self.head, self.end)?;
        self.store.persist_groups(start, &frames)?;
        witness(proposal, &self.head, self.end)?;
        Ok((self, committed))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        journal::{history, Identity},
        At, Rule,
    };
    use std::cell::{Cell, RefCell};

    #[derive(serde::Serialize)]
    struct Sum;
    impl Rule for Sum {
        type Input = u64;
        type State = u64;
        type Decision = u64;
        type Effect = u64;
        fn transition(&self, state: &mut u64, _: At, input: &u64, effects: &mut Vec<u64>) -> u64 {
            *state += *input;
            effects.extend([*state, *input]);
            *state
        }
    }

    #[derive(Default)]
    struct Probe {
        bytes: RefCell<Vec<u8>>,
        syncs: Cell<usize>,
        fail: Cell<bool>,
    }
    impl Store for &Probe {
        fn persist(&mut self, frame: &[u8]) -> io::Result<()> {
            self.bytes.borrow_mut().extend_from_slice(frame);
            self.syncs.set(self.syncs.get() + 1);
            if self.fail.get() {
                return Err(io::Error::other("data sync failed"));
            }
            Ok(())
        }
    }
    impl GroupStore for &Probe {
        fn persist_groups(&mut self, start: u64, frames: &[u8]) -> io::Result<()> {
            if self.bytes.borrow().len() as u64 != start {
                return Err(invalid("journal extent changed"));
            }
            self.persist(frames)
        }
    }

    const ID: Identity<'static> = Identity { stream: "s", revision: "sum", slots: 1 };
    const ONE: Event<u64> = Event { run: 0, input: 1 };

    #[test]
    fn grouping_preserves_bytes_replay_and_request_identity() -> io::Result<()> {
        let (serial, shared) = (Probe::default(), Probe::default());
        let a = [ONE, ONE];
        let b = [Event { run: 0, input: 7 }];
        let writer = Journal::create(&serial, ID, Sum)?;
        let (writer, x) = writer.commit(0, &a)?;
        let (writer, y) = writer.commit(2, &b)?;
        let mut pins = 0;
        let grouped = Journal::create(&shared, ID, Sum)?;
        let (grouped, saved) = grouped.commit_groups(0, &[&a, &b], |head, end| {
            assert_eq!(shared.syncs.get(), 2); // header and one data sync
            assert_eq!(head, writer.head());
            assert_eq!(end, writer.committed_bytes());
            pins += 1;
            Ok(())
        })?;
        assert_eq!(pins, 1);
        assert_eq!(grouped.head(), writer.head());
        assert_eq!(*shared.bytes.borrow(), *serial.bytes.borrow());
        let replay = history(shared.bytes.borrow().as_slice(), ID, Sum, grouped.head())?;
        assert_eq!(replay.groups().len(), 2);
        assert_eq!(saved.len(), 2);
        for ((expected, actual), (_, read)) in [x, y].iter().zip(&saved).zip(replay.groups()) {
            assert_eq!(actual.head(), expected.head());
            assert_eq!(read.head(), expected.head());
            assert!(expected.requests().eq(actual.requests()));
            assert!(read.requests().eq(actual.requests()));
            let decisions = |group: &Committed<Sum>| {
                group.receipts().iter().map(|r| (r.at, r.decision)).collect::<Vec<_>>()
            };
            assert_eq!(decisions(actual), decisions(expected));
            assert_eq!(decisions(read), decisions(expected));
        }
        let effects = saved[1].requests().map(|(id, _)| (id.batch, id.offset, id.ordinal));
        let batch = saved[1].head().sha256.as_str();
        assert!(effects.eq([(batch, 2, 0), (batch, 2, 1)]));
        Ok(())
    }

    #[test]
    #[cfg(unix)]
    fn local_restart_requires_the_exact_pin_and_complete_tail() -> io::Result<()> {
        use std::{
            env, fs, process,
            time::{SystemTime, UNIX_EPOCH},
        };

        let nonce = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos();
        let path = env::temp_dir().join(format!("itl-grouped-{}-{nonce}", process::id()));
        let writer = Journal::create(Local::create(&path)?, ID, Sum)?;
        let (writer, prior) = writer.commit(0, &[ONE])?;
        let (writer, sent) = writer.commit_groups(1, &[&[ONE], &[ONE, ONE]], |_, _| Ok(()))?;
        let end = writer.committed_bytes();
        drop(writer);
        let pin = sent[1].head();
        assert!(Journal::resume(&path, ID, Sum, prior.head()).is_err());
        let writer = Journal::resume(&path, ID, Sum, pin)?;
        assert_eq!(writer.committed_bytes(), end);
        assert_eq!(writer.owner().state(0), Some(&4));
        drop(writer);
        fs::File::options().write(true).open(&path)?.set_len(end - 1)?;
        assert!(Journal::resume(&path, ID, Sum, pin).is_err());
        assert_eq!(fs::metadata(&path)?.len(), end - 1);
        fs::remove_file(path)
    }

    #[test]
    fn neither_failed_barrier_releases_receipts() -> io::Result<()> {
        for fail_data in [true, false] {
            let store = Probe::default();
            let writer = Journal::create(&store, ID, Sum)?;
            store.fail.set(fail_data);
            let mut witnessed = false;
            let result = writer.commit_groups(0, &[&[ONE], &[ONE]], |_, _| {
                witnessed = true;
                Err(io::Error::other("pin failed"))
            });
            assert!(result.is_err());
            assert_eq!(witnessed, !fail_data);
            assert_eq!(store.syncs.get(), 2);
        }
        Ok(())
    }

    #[test]
    fn prepare_binds_both_boundaries_and_can_refuse_before_write() -> io::Result<()> {
        let store = Probe::default();
        let writer = Journal::create(&store, ID, Sum)?;
        writer.commit_groups_with(0, &[&[ONE]], |head, end| {
            assert_eq!(store.syncs.get(), 1);
            Ok((head.clone(), end))
        }, |proposal, head, end| {
            assert_eq!(store.syncs.get(), 2);
            assert_eq!(proposal, (head.clone(), end));
            Ok(())
        })?;
        let store = Probe::default();
        let writer = Journal::create(&store, ID, Sum)?;
        assert!(writer.commit_groups_with(0, &[&[ONE]], |_, _| Err(io::Error::other("full")),
            |(): (), _, _| panic!("unexpected witness")).is_err());
        assert_eq!(store.syncs.get(), 1);
        Ok(())
    }

    #[test]
    fn invalid_suffix_and_limits_precede_io() -> io::Result<()> {
        let reject = |first, groups: &[&[Event<u64>]]| {
            let store = Probe::default();
            let writer = Journal::create(&store, ID, Sum).unwrap();
            let header = store.bytes.borrow().clone();
            assert!(writer.commit_groups(first, groups, |_, _| panic!("unexpected pin")).is_err());
            assert_eq!(store.syncs.get(), 1);
            assert_eq!(*store.bytes.borrow(), header);
        };
        reject(1, &[&[ONE]]);
        reject(0, &[]);
        reject(0, &[&[ONE], &[]]);
        reject(0, &[&[ONE], &[Event { run: 1, input: 1 }]]);
        reject(0, &[&[ONE], &vec![ONE; MAX_EVENTS]]);
        let mut frames = vec![0; MAX_ENCODED - 1];
        append(&mut frames, &[0])?;
        assert!(append(&mut frames, &[0]).is_err());
        Ok(())
    }
}
