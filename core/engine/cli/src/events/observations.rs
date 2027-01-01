//! Git's own notifications have a separate cause. A public application
//! event with the same source and spelling is never a Git observation.
use super::{entries, stage, Event, Events};
use crate::Result;
use itl_adapters::{git, Commit};
use itl_local::{fresh, Known, Lookup, MAX_RECORDS};
use itl_standard::{Fact, Id, Oid, Record, Source};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{collections::{BTreeMap, BTreeSet}, path::Path};

pub(crate) const SCOPE: Id = Id(u128::from_be_bytes(*b"itl-git-scope-v1"));
const SOURCE: &str = "git/observer";

#[derive(Serialize, Deserialize)]
#[serde(tag = "action", rename_all = "lowercase", deny_unknown_fields)]
pub(crate) enum Observation {
    Commit { operation: Id, commit: Oid, tree: Oid, parents: Vec<Oid>, caller: Value },
    Amend { before: Oid, commit: Oid },
    Rebase { before: Oid, commit: Oid },
}

impl Observation {
    pub fn target(&self) -> &Oid {
        match self {
            Self::Commit { commit, .. } | Self::Amend { commit, .. } | Self::Rebase { commit, .. } => commit,
        }
    }

    fn identity(&self) -> (&'static str, String) {
        match self {
            Self::Commit { operation, .. } => ("GitCommitObserved", format!("commit/{operation}")),
            Self::Amend { before, commit } => ("GitRewriteObserved", format!("amend/{before}/{commit}")),
            Self::Rebase { before, commit } => ("GitRewriteObserved", format!("rebase/{before}/{commit}")),
        }
    }

    fn event(&self) -> Result<Event> {
        let (kind, key) = self.identity();
        let Value::Object(data) = serde_json::to_value(self)? else { unreachable!() };
        Ok(Event { source: SOURCE.into(), key, kind: kind.into(), version: 1, occurred: None, inputs: vec![], data })
    }
}

fn verified(root: &Path, oid: &str) -> Result<Commit> {
    let id = Oid::try_from(oid.to_owned())?;
    let object = git::resolve(root, oid)?;
    if object.id != id.to_string() { return Err("expected exact Git commit".into()); }
    Ok(object)
}

// Establish local object facts and their observations in a single journal
// group. No external command runs while this writer is held.
fn record(root: &Path, objects: Vec<Commit>, facts: Vec<Observation>) -> Result<()> {
    let events = Events::of(facts.iter().map(Observation::event).collect::<Result<_>>()?)?;
    let store = Lookup::writer(root)?;
    let mut rows = Vec::new();
    let mut anchor = match store.record(SCOPE)? {
        Some(Record { source: Source::Git, fact: Fact::Observed { .. }, .. }) => true,
        None => false,
        _ => return Err("Git observation anchor already in use".into()),
    };
    for object in objects {
        let commit = Oid::try_from(object.id)?;
        let parents = object.parents.into_iter().map(Oid::try_from).collect::<std::result::Result<Vec<_>, _>>()?;
        let previous = store.parents(&commit)?;
        if previous.as_ref().is_some_and(|earlier| *earlier != parents) { return Err("conflicting commit ancestry".into()); }
        if !anchor || previous.is_none() {
            rows.push(Record::new(if anchor { fresh()? } else { SCOPE }, Source::Git, Fact::Observed { commit, parents }));
            anchor = true;
        }
    }
    stage(&store, SCOPE, None, &events, &mut rows)?;
    if !rows.is_empty() { store.append_with_head(rows)?; }
    Ok(())
}

pub(super) fn commit(root: &Path, oid: &str, caller: Value) -> Result<()> {
    let object = verified(root, oid)?;
    let fact = Observation::Commit { operation: fresh()?, commit: oid.to_owned().try_into()?,
        tree: git::tree(root, oid)?.try_into()?, caller,
        parents: object.parents.iter().cloned().map(Oid::try_from).collect::<std::result::Result<_, _>>()? };
    record(root, vec![object], vec![fact])
}

pub(super) fn rewrite(root: &Path, action: &str, pairs: &[(String, String)]) -> Result<()> {
    if pairs.is_empty() || pairs.len() > MAX_RECORDS/2 || action == "amend" && pairs.len() != 1 {
        return Err("invalid Git rewrite batch".into());
    }
    let mut facts = vec![];
    let mut ids = BTreeSet::new();
    for (old, new) in pairs.iter().collect::<BTreeSet<_>>() {
        if old == new { continue; }
        if old.len() != new.len() { return Err("mixed Git object formats".into()); }
        let (before, commit) = (Oid::try_from(old.clone())?, Oid::try_from(new.clone())?);
        ids.extend([old.as_str(), new.as_str()]);
        facts.push(match action {
            "amend" => Observation::Amend { before, commit },
            "rebase" => Observation::Rebase { before, commit },
            _ => return Err("unknown Git rewrite".into()),
        });
    }
    if facts.is_empty() { return Ok(()); }
    let mut objects = git::objects(root, &ids.into_iter().collect::<Vec<_>>())?.into_iter()
        .map(|c| (c.id.clone(), c)).collect::<BTreeMap<_, _>>();
    let destinations = facts.iter().map(|fact| fact.target().to_string()).collect::<BTreeSet<_>>();
    let targets = destinations.into_iter().map(|id| objects.remove(&id).ok_or("missing rewrite target"))
        .collect::<std::result::Result<_,_>>()?;
    record(root, targets, facts)
}

/// The journal checked the attachment's topic and cause. Check the typed
/// fact and its identity again before projecting it or rendering a report.
pub(crate) fn reader(store: &Lookup) -> impl FnMut(Id, [u8; 32]) -> Result<Observation> + '_ {
    let mut unpack = entries(store);
    move |id, hash| checked(unpack(id, hash)?.event)
}

fn checked(event: Event) -> Result<Observation> {
    let fact: Observation = serde_json::from_value(Value::Object(event.data))?;
    let (kind, key) = fact.identity();
    if event.version != 1 || event.source != SOURCE || event.kind != kind || event.key != key || !event.inputs.is_empty() {
        return Err("unrecognized Git observation".into());
    }
    Ok(fact)
}
