//! A disposable projection of the two kinds of assertion. Checkpoint a
//! complete group and all its effects together. Never promote a link to a maker.
use crate::{sessions::Detail, Result};
use itl_engine::journal::Head;
use itl_local::{provenance::index::Index, Known, Lookup, DETAIL, MAX_RECORDS};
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

fn update(index: &mut Index<Head>, store: &Lookup, stream: &str, commit: &Oid) -> Result<Vec<Assertion>> {
    let Some(tip) = store.head() else { return Ok(Vec::new()); };
    if let Some(head) = &index.cursor {
        if store.revision(&head.sha256)?.as_ref() != Some(head) { index.clear()?; }
    }
    if index.cursor.as_ref() != Some(tip) {
        let after = index.cursor.clone();
        let mut last = None;
        for group in store.groups(after.as_ref())?.take(MAX_RECORDS) {
            let group = group?;
            for (offset, row) in group.assertions {
                match row.fact {
                    Fact::Linked { session, commit } => Assertion { journal: stream.into(), id: row.id, session, invocation: None,
                        source: row.source, offset, withdrawn_by: None }.put(index, &commit)?,
                    Fact::Withdrawn { assertion } => withdraw(index, assertion, None, row.id)?,
                    _ => unreachable!(),
                }
            }
            for row in group.attachments.into_iter().filter(|row| row.topic == DETAIL) {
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
            last = Some(group.head);
        }
        index.commit(last.ok_or("missing journal suffix")?)?;
    }
    if index.cursor.as_ref() != Some(tip) { return Err("assertion index still catching up".into()); }
    index.prefix(&format!("c{commit}/"))
}

/// Neither a call lookup nor a search for missing Git facts needs this
/// stream. If the projection is through its current head, skip native rows.
pub(super) fn cached(root: &Path, dir: &Path, stream: &str, commit: &Oid) -> Result<Option<(Head, Vec<Assertion>)>> {
    let index = Index::<Head>::open(dir, &format!("links-{stream}"))?;
    let Some(head) = &index.cursor else { return Ok(None); };
    if !Lookup::unchanged(root, stream, head)? { return Ok(None); }
    Ok(Some((head.clone(), index.prefix(&format!("c{commit}/"))?)))
}

pub(super) fn current(dir: &Path, store: &Lookup, stream: &str, commit: &Oid) -> Result<Vec<Assertion>> {
    let mut index = Index::open(dir, &format!("links-{stream}"))?;
    match update(&mut index, store, stream, commit) {
        Err(e) if e.downcast_ref::<itl_local::work::Trouble>().is_some_and(|why| matches!(why, itl_local::work::Trouble::Rows(_))) => {
            index.clear()?;
            update(&mut index, store, stream, commit)
        }
        result => result,
    }
}
