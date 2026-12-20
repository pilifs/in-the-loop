//! A scoped operator assertion is never encoded as a v1 whole-session link.
use crate::{observed, resolve, Result};
use std::io::{self, Write};
use itl_local::{fresh, Store, DETAIL};
use itl_standard::{workflow::{Step, Workflow}, Fact, Id, Invocation, Oid};
use serde::{Deserialize, Serialize};
use std::{collections::{HashMap, HashSet}, path::Path};

#[derive(Serialize, Deserialize)]
pub enum Detail {
    Label(String),
    Link(Oid),
    Withdraw(Id),
}

pub struct Link {
    pub session: Id,
    pub invocation: Id,
    pub commit: Oid,
    pub withdrawn: bool,
}

#[derive(Default)]
pub struct Details {
    labels: HashMap<Id, String>,
    pub links: std::collections::BTreeMap<Id, Link>,
}

impl Details {
    pub fn read(store: &Store) -> Result<Self> {
        let mut result = Self::default();
        for (_, id, invocation, digest) in store.attachments(DETAIL) {
            let Some(Fact::Started { session, .. }) = store.view().record(invocation).map(|r| &r.fact)
                else { return Err("detail requires an invocation".into()); };
            match serde_json::from_slice(&store.payload(digest)?)? {
                Detail::Label(text) => {
                    if result.labels.insert(invocation, text).is_some() {
                        return Err("conflicting invocation labels".into());
                    }
                }
                Detail::Link(commit) => {
                    store.view().parents(&commit).ok_or("unknown contribution commit")?;
                    result.links.insert(id, Link { session: *session, invocation, commit, withdrawn: false });
                }
                Detail::Withdraw(assertion) => {
                    let link = result.links.get_mut(&assertion)
                        .filter(|link| link.invocation == invocation).ok_or("unknown invocation assertion")?;
                    link.withdrawn = true;
                }
            }
        }
        Ok(result)
    }
}

pub fn link(root: &Path, invocation: Id, rev: &str) -> Result<()> {
    let (value, source) = resolve(root, rev)?;
    let store = Store::writer(root)?;
    if !matches!(store.view().record(invocation).map(|r| &r.fact), Some(Fact::Started { .. })) {
        return Err("unknown invocation, see itl show".into());
    }
    let mut rows = vec![];
    let commit = observed(&store, &mut rows, value, source)?;
    for (id, link) in Details::read(&store)?.links {
        if link.invocation == invocation && link.commit == commit && !link.withdrawn {
            println!("existing assertion {id}");
            return Ok(());
        }
    }
    let id = fresh()?;
    let data = serde_json::to_vec(&Detail::Link(commit.clone()))?;
    rows.push(store.attachment(DETAIL, id, invocation, &data)?);
    store.append(rows)?;
    println!("assertion {id}  invocation {invocation}  commit {commit}");
    Ok(())
}

fn summary(store: &Store, details: &Details, row: &Invocation) -> String {
    let client = store.view().session(row.session).unwrap().client;
    let label = details.labels.get(&row.id).map(|s| format!("  label {s:?}")).unwrap_or_default();
    let status = row.outcome.map_or_else(|| "completion unknown".into(), |v| format!("{v:?}"));
    let gap = if row.gap { "  capture gap" } else { "" };
    format!("{client:?}{label}  {status}{gap}")
}

fn render(out: &mut impl Write, store: &Store, details: &Details, steps: &HashMap<Id, Step>, row: &Invocation) -> io::Result<()> {
    writeln!(out, "  {}  {}", row.id, summary(store, details, row))?;
    writeln!(out, "    started {} ms since epoch  base {}", row.at_ms,
             row.base.as_ref().map_or_else(|| "unknown".to_owned(), ToString::to_string))?;
    if let Some(pin) = row.instructions { writeln!(out, "    selected instructions {}", itl_engine::digest_hex(pin))?; }
    let step = &steps[&row.id];
    if let Some(pin) = step.output { writeln!(out, "    observed output {}", itl_engine::digest_hex(pin))?; }
    for (id, role) in step.context.iter().map(|&id| (id, step.context_role(id)))
        .chain(step.inputs.iter().map(|&id| (id, "matching file"))) {
        match steps[&id].session {
            Some(session) => writeln!(out, "    declared {role} from {id}  → itl show {session}")?,
            None => writeln!(out, "    declared {role} from pick {id}")?,
        }
    }
    Ok(())
}

fn steps(store: &Store) -> Result<HashMap<Id, Step>> {
    Ok(Workflow::read(&store.history()?)?.steps.into_iter().map(|s| (s.invocation, s)).collect())
}

pub fn show(store: &Store, list: bool, selector: Option<&str>) -> Result<()> {
    let mut out = io::stdout().lock();
    let view = store.view();
    let details = Details::read(store)?;
    let mut seen = HashSet::new();
    let recent: Vec<_> = view.invocations().rev().filter(|r| seen.insert(r.session)).collect();
    if recent.is_empty() && selector.is_none() {
        writeln!(out, "Record your first session with itl run -- PROGRAM [ARGS...]")?;
        return Ok(());
    }
    if list {
        for (i, row) in recent.iter().enumerate() {
            writeln!(out, "itl show {}  {}  {}", i+1, row.session, summary(store, &details, row))?;
        }
        return Ok(());
    }
    let session = match selector.unwrap_or("1") {
        id if id.len() == 32 => id.parse()?,
        n => recent.get(n.parse::<usize>()?.wrapping_sub(1)).ok_or("unknown session number, see itl sessions")?.session,
    };
    view.session(session).ok_or("unknown session, see itl sessions")?;
    let uses = crate::events::uses(store)?;
    writeln!(out, "session {session}  ·  observed processes in start order")?;
    let steps = steps(store)?;
    for row in view.invocations().filter(|r| r.session == session) {
        render(&mut out, store, &details, &steps, row)?;
        if let Some(count) = uses.get(&row.id) {
            writeln!(out, "    application references {count}  → itl events --from {}", row.id)?;
        }
        for (id, link) in details.links.iter().filter(|(_, l)| l.invocation == row.id && !l.withdrawn) {
            writeln!(out, "    assertion {id}  → itl why {}", link.commit)?;
        }
    }
    for claim in view.claims().filter(|c| c.session == session && c.withdrawn_by.is_none()) {
        writeln!(out, "  whole session assertion {}  → itl why {}", claim.id, claim.commit)?;
    }
    writeln!(out, "To confirm one contribution use itl link --invocation ID REV")?;
    Ok(())
}

pub fn why(store: &Store, commit: &Oid) -> Result<()> {
    let mut out = io::stdout().lock();
    let view = store.view();
    let details = Details::read(store)?;
    let steps = if store.count() == 0 { HashMap::new() } else { steps(store)? };
    writeln!(out, "commit {commit}")?;
    let mut found = false;
    for claim in view.contributors(commit) {
        found = true;
        writeln!(out, "  {:?} assertion {}  session {}  including later work", claim.source, claim.id, claim.session)?;
        for row in view.invocations().filter(|row| row.session == claim.session) {
            render(&mut out, store, &details, &steps, row)?;
        }
    }
    for (id, link) in details.links.iter().filter(|(_, l)| &l.commit == commit) {
        if link.withdrawn {
            writeln!(out, "  withdrawn assertion {id}  session {}", link.session)?;
            continue;
        }
        found = true;
        writeln!(out, "  Operator assertion {id}  one invocation  → itl show {}", link.session)?;
        let row = view.invocations().find(|r| r.id == link.invocation).ok_or("missing invocation")?;
        render(&mut out, store, &details, &steps, row)?;
    }
    if !found { writeln!(out, "no active session evidence  ·  inspect itl sessions before linking a step")?; }
    else { writeln!(out, "Correct an operator assertion with itl withdraw ASSERTION")?; }
    for claim in view.claims().filter(|claim| &claim.commit == commit && claim.withdrawn_by.is_some()) {
        writeln!(out, "  withdrawn assertion {}  session {}", claim.id, claim.session)?;
    }
    Ok(())
}
