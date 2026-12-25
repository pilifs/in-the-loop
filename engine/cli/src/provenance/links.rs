//! Index assertions and the positions of native session events. Checkpoint a
//! complete group and all its effects together. Never promote a link to a maker.
use crate::{events::{observations, worker::jobs, APP_SCOPE}, sessions::Detail, Result};
use itl_engine::journal::Head;
use itl_local::{provenance::index::Index, Known, Lookup, APPLICATION, DETAIL, MAX_RECORDS};
use itl_standard::{Fact, Id, Oid, Source};
use serde::{Deserialize, Serialize};
use std::path::Path;

#[derive(Serialize, Deserialize)]
pub(super) struct Assertion {
    pub journal: String,
    pub id: Id,
    pub session: Id,
    pub invocation: Option<Id>,
    pub source: Source,
    pub offset: u64,
    pub withdrawn_by: Option<Id>,
}

impl Assertion {
    fn put(&self, index: &mut Index<Head>, commit: &Oid) -> Result<()> {
        let key = format!("c{commit}/{:020}", self.offset);
        index.put(format!("a{}", self.id), &key)?;
        index.put(key, self)
    }
}

fn withdraw(index: &mut Index<Head>, target: Id, invocation: Option<Id>, id: Id) -> Result<()> {
    let key: String = index.get(&format!("a{target}"))?.ok_or("missing link")?;
    let mut assertion: Assertion = index.get(&key)?.ok_or("missing assertion")?;
    if assertion.id != target || assertion.invocation != invocation { return Err("wrong assertion scope".into()); }
    assertion.withdrawn_by.get_or_insert(id);
    index.put(key, &assertion)
}

// Independent cursors keep a missing label or withdrawal from hiding a
// session interval. Only long intervals need the full offset index.
#[derive(Clone, Copy, PartialEq)]
enum Projection { Assertions, Turns, Git, Jobs }

impl Projection {
    fn open(self, dir: &Path, stream: &str) -> Result<Index<Head>> {
        let kind = match self { Self::Assertions => "sessions-v1", Self::Turns => "turns-v1", Self::Git => "git-v1", Self::Jobs => "worker-jobs-v1" };
        Index::open(dir, &format!("{kind}-{stream}"))
    }
}

fn update(index: &mut Index<Head>, store: &Lookup, stream: &str, projection: Projection) -> Result<()> {
    let tip = store.head().ok_or("empty recording")?;
    if let Some(head) = &index.cursor {
        if store.revision(&head.sha256)?.as_ref() != Some(head) { index.clear()?; }
    }
    if index.cursor.as_ref() != Some(tip) {
        let after = index.cursor.clone();
        // A cold journal can contain many tiny groups, or a few large
        // batches. Stop at a complete group on either limit.
        let from = after.as_ref().map_or(0, |head| head.next);
        let mut last = None;
        for group in store.groups(after.as_ref())?.take(16_384) {
            let group = group?;
            if projection == Projection::Jobs {
                for job in jobs::group(store, &group.attachments)? {
                    let digest = itl_engine::journal::sha256_hex(job.job.as_bytes());
                    index.put(format!("j{digest}/{:020}", job.offset), &jobs::marker(job.resolution))?;
                }
            } else if projection == Projection::Git {
                let mut read = observations::reader(store);
                for row in group.attachments {
                    if row.topic != APPLICATION || row.cause != observations::SCOPE { continue; }
                    let fact = read(row.id, row.sha256)?;
                    index.put(format!("g{}/{:020}", fact.target(), row.offset), &row.id)?;
                }
            } else if projection == Projection::Turns {
                for row in group.attachments {
                    if row.topic == APPLICATION && row.cause != APP_SCOPE {
                        index.put(format!("h{}/{:020}", row.cause, row.offset), &(row.offset, row.id, row.sha256))?;
                    }
                }
            } else {
                assertions(index, store, stream, group.assertions, group.attachments)?;
            }
            let exhausted = group.head.next - from >= 262_144;
            last = Some(group.head);
            if exhausted { break; }
        }
        index.commit(last.ok_or("missing journal suffix")?)?;
    }
    Ok(())
}

fn assertions(index: &mut Index<Head>, store: &Lookup, stream: &str, rows: Vec<(u64, itl_standard::Record)>,
              attachments: Vec<itl_local::Attachment>) -> Result<()> {
    for (offset, row) in rows {
        match row.fact {
            Fact::Linked { session, commit } => Assertion { journal: stream.into(), id: row.id, session, invocation: None,
                source: row.source, offset, withdrawn_by: None }.put(index, &commit)?,
            Fact::Withdrawn { assertion } => withdraw(index, assertion, None, row.id)?,
            _ => unreachable!(),
        }
    }
    for row in attachments {
        if row.topic == APPLICATION && row.cause != APP_SCOPE {
            index.put(format!("s{}", row.cause), &true)?;
        }
        if row.topic != DETAIL { continue; }
        let invocation = Some(row.cause);
        match serde_json::from_slice(&store.payload(row.sha256)?)? {
            Detail::Link(commit) => {
                let step = store.invocation(row.cause)?.ok_or("missing invocation")?;
                store.parents(&commit)?.ok_or("unknown assertion commit")?;
                Assertion { journal: stream.into(), id: row.id, session: step.session, invocation,
                    source: Source::Operator, offset: row.offset, withdrawn_by: None }.put(index, &commit)?;
            }
            Detail::Withdraw(target) => withdraw(index, target, invocation, row.id)?,
            _ => {}
        }
    }
    Ok(())
}

/// Neither a call lookup nor a search for missing Git facts needs this
/// stream. If the projection is through its current head, skip native rows.
pub(super) fn cached(root: &Path, dir: &Path, stream: &str, commit: &Oid,
                     sessions: impl Iterator<Item = Id>) -> Result<Option<(Head, Vec<Assertion>)>> {
    let index = Projection::Assertions.open(dir, stream)?;
    let Some(head) = &index.cursor else { return Ok(None); };
    if !Lookup::unchanged(root, stream, head)? { return Ok(None); }
    // Sessions and Git notifications have different cursors. If Git
    // records here, query its index through the very same captured head.
    if index.get::<bool>(&format!("s{}", observations::SCOPE))?.is_some() { return Ok(None); }
    for session in sessions {
        if index.get::<bool>(&format!("s{session}"))?.is_some() { return Ok(None); }
    }
    Ok(Some((head.clone(), index.prefix(&format!("c{commit}/"))?)))
}

fn indexed<T>(projection: Projection, dir: &Path, store: &Lookup, stream: &str, query: impl Fn(&Index<Head>) -> Result<T>) -> Result<T> {
    let mut index = projection.open(dir, stream)?;
    let apply = |index: &mut Index<Head>| { update(index, store, stream, projection)?; query(index) };
    match apply(&mut index) {
        Err(e) if matches!(e.downcast_ref::<itl_local::work::Trouble>(), Some(itl_local::work::Trouble::Rows(_))) => {
            index.clear()?;
            apply(&mut index)
        }
        result => result,
    }
}

pub(super) fn current(dir: &Path, store: &Lookup, stream: &str, commit: &Oid) -> Result<Vec<Assertion>> {
    if store.head().is_none() { return Ok(Vec::new()); }
    indexed(Projection::Assertions, dir, store, stream, |index| {
        if index.cursor.as_ref() != store.head() { return Err("assertion index still catching up".into()); }
        index.prefix(&format!("c{commit}/"))
    })
}

pub(crate) type Reference = (u64, Id, [u8; 32]);

/// A turn only depends on this session's entries up to the verified call.
pub(crate) fn session(root: &Path, store: &Lookup, stream: &str, session: Id, lower: u64, upper: u64) -> Result<Vec<Reference>> {
    let dir = itl_local::provenance::directory(root, true)?;
    let prefix = format!("h{session}/");
    indexed(Projection::Turns, &dir, store, stream, |index| {
        if index.cursor.as_ref().is_none_or(|tip| tip.next <= upper) { return Err("session index still catching up".into()); }
        index.range(&prefix, &format!("{prefix}{lower:020}"), Some(&format!("{prefix}{upper:020}")), MAX_RECORDS)
    })
}

/// Resolve only authenticated Git observations for this object. The rows
/// locate attachments, whose identities and payloads must still verify.
pub(super) fn git(dir: &Path, store: &Lookup, stream: &str, commit: &Oid) -> Result<Vec<super::native::Seen>> {
    use observations::SCOPE;
    if !matches!(store.record(SCOPE)?, Some(itl_standard::Record { source: Source::Git, fact: Fact::Observed { .. }, .. })) {
        return Ok(Vec::new());
    }
    indexed(Projection::Git, dir, store, stream, |index| {
        if index.cursor.as_ref() != store.head() { return Err("Git observations still catching up".into()); }
        let mut read = observations::reader(store);
        index.prefix::<Id>(&format!("g{commit}/"))?.into_iter().map(|id| {
            let attachment = store.attachment(id)?.filter(|a| a.cause == SCOPE && a.topic == APPLICATION)
                .ok_or("missing Git observation")?;
            let observation = read(id, attachment.sha256)?;
            if observation.target() != commit { return Err("Git observation for another object".into()); }
            let (offset, head) = store.position(id)?.ok_or("missing Git observation position")?;
            Ok(super::native::Seen { journal: stream.to_owned(), id, offset, head: head.sha256, observation })
        }).collect()
    })
}

pub(super) fn submissions(dir: &Path, store: &Lookup, stream: &str, name: &str) -> Result<Vec<jobs::Job>> {
    if store.head().is_none() { return Ok(vec![]); }
    indexed(Projection::Jobs, dir, store, stream, |index| {
        if index.cursor.as_ref() != store.head() { return Err("job index still catching up".into()); }
        let digest = itl_engine::journal::sha256_hex(name.as_bytes());
        index.prefix::<Id>(&format!("j{digest}/"))?.into_iter().map(|id| {
            let job = jobs::read(store, id)?;
            if job.job != name { return Err("different returned job".into()); }
            Ok(job)
        }).collect()
    })
}
