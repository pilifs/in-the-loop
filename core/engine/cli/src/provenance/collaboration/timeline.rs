//! Select a change by its exact Git objects. Only an explicitly verified
//! range can add to coverage. An earlier line stays visible as history.
use super::{index, Evidence, Handoff, Kind, Report, Scopes};
use crate::Result;
use itl_adapters::git;
use serde_json::json;
use std::{collections::{BTreeMap, BTreeSet}, path::Path};

pub(super) struct Targets {
    subject: String,
    incoming: BTreeSet<String>,
    merges: BTreeMap<String, &'static str>,
    suffix: BTreeMap<String, Vec<String>>,
    // Compare a writer integration with the selected branch, never
    // with every unrelated landing accumulated on its first parent.
    branch: String,
    pub lookup: BTreeSet<String>,
}

impl Targets {
    pub fn new(root: &Path, subject: &str, writer: Option<&Report>) -> Self {
        let mut lookup = BTreeSet::from([subject.to_owned()]);
        let mut incoming = BTreeSet::new();
        let mut merges = BTreeMap::new();
        let mut suffix = BTreeMap::new();
        let mut branch = subject.to_owned();
        if let Some(report) = writer {
            if report.parents.len() > 1 { merges.insert(subject.to_owned(), "merge"); }
            for i in report.events.iter().filter_map(|e| e.integration.as_ref()) {
                if i.generated && i.candidate.to_string() == subject || i.resolutions.iter().any(|r| r.to_string() == subject) {
                    branch = i.incoming.to_string();
                }
                incoming.insert(i.incoming.to_string());
                for resolution in &i.resolutions { merges.insert(resolution.to_string(), "recorded-resolution"); }
                if i.generated { merges.insert(i.candidate.to_string(), "writer-generated"); }
            }
            // A selected tip can itself be a merge. For an unmarked
            // merge either parent may carry the reviewed branch.
            if let Ok(history) = unlanded(root, report, &branch) {
                suffix = history;
                lookup.extend(suffix.keys().cloned());
                if suffix.get(&branch).is_some_and(|p| p.len() > 1) {
                    merges.entry(branch.clone()).or_insert("merge");
                }
            }
            lookup.extend(incoming.iter().cloned());
            lookup.extend(merges.keys().cloned());
        }
        Self { lookup, subject: subject.to_owned(), merges, incoming, suffix, branch }
    }

    // Only the path forward from an actual reviewed head belongs to
    // its uncovered delta. A sibling on the other side does not.
    fn extend(&self, head: &str, commits: &mut BTreeSet<String>) {
        let mut path = BTreeSet::from([head.to_owned()]);
        loop {
            let old = path.len();
            for (child, parents) in &self.suffix {
                if parents.iter().any(|id| path.contains(id)) { path.insert(child.clone()); }
            }
            if path.len() == old { break; }
        }
        commits.extend(path);
    }
}

fn unlanded(root: &Path, report: &Report, branch: &str) -> Result<BTreeMap<String, Vec<String>>> {
    let history: BTreeMap<_,_> = git::log(root, branch, 128)?.into_iter().map(|c| (c.id, c.parents)).collect();
    let mut stops = match &report.record_head {
        Some(head) => index::boundaries(root, head, history.keys())?,
        None if report.gaps.contains("writer-record-unavailable") => return Err("missing writer boundary".into()),
        None => BTreeSet::new(),
    };
    for event in &report.events {
        if event.kind == Kind::LandingRequested {
            if let Some(before) = event.relay["data"]["before"].as_str() { stops.insert(before.into()); }
        }
    }
    stops.remove(branch);
    stops.remove("");
    if stops.is_empty() { return Ok(history); }
    Ok(git::outside(root, branch, &stops)?.into_iter().map(|c| (c.id, c.parents)).collect())
}

fn includes(scopes: &Scopes, h: &Handoff, id: &str) -> bool {
    scopes.get(&h.scope()).is_some_and(|rows| rows.iter().any(|c| c.id == id))
}

fn status(reviews: &[&Handoff], scopes: &Scopes, id: &str, uncertain: bool) -> &'static str {
    if reviews.iter().any(|h| h.head == id && includes(scopes, h, id)) { "reviewed" }
    else if reviews.iter().any(|h| includes(scopes, h, id)) { "in reviewed range" }
    else if uncertain { "unverified" }
    else { "not on record" }
}

fn changes(root: &Path, subject: &str, reviews: &[&Handoff], scopes: &Scopes,
           related: &BTreeSet<String>, following: &BTreeSet<String>, found: &mut Evidence) -> Result<()> {
    // Ask Git for set differences, not the suffix of a topological list.
    // In a merge, a sibling branch need not descend from the first parent.
    let mut pairs = BTreeSet::new();
    for h in reviews {
        if h.head == subject { continue; }
        if includes(scopes, h, subject) || following.contains(&h.head) { pairs.insert((subject, h.head.as_str())); }
        else if related.contains(&h.head) { pairs.insert((h.head.as_str(), subject)); }
    }
    for &(base, head) in scopes.keys() {
        if related.contains(head) && head != subject && (base == subject || scopes[&(base,head)].iter().any(|c| c.id == subject)) {
            pairs.insert((subject, head));
        }
    }
    let pairs: Vec<_> = pairs.into_iter().collect();
    let mut seen = BTreeSet::new();
    let mut pending = Vec::new();
    for ((before, head), delta) in pairs.iter().copied().zip(super::check_ranges(root, &pairs)?) {
        let Some(delta) = delta else { continue; };
        let ids: Vec<_> = delta.iter().map(|c| &c.id).filter(|id| related.contains(*id)).collect();
        if ids.is_empty() { continue; }
        if before == subject {
            let mut descended = BTreeSet::from([subject]);
            for commit in &delta {
                if !commit.parents.iter().any(|p| descended.contains(p.as_str())) { continue; }
                let id = &commit.id;
                descended.insert(id.as_str());
                if !related.contains(id) || !seen.insert(id.clone()) { continue; }
                let reviewers = reviews.iter().filter(|h| includes(scopes, h, id)).map(|h| &h.member.seat).collect::<BTreeSet<_>>();
                found.followups.push(json!({"after":subject, "commit":id, "reviewers":reviewers}));
            }
        }
        let Some(previous) = reviews.iter().find(|h| h.head == before) else { continue; };
        let later = reviews.iter().filter(|h| h.seq > previous.seq && ids.iter().any(|id| includes(scopes, h, id)))
            .copied().collect::<Vec<_>>();
        let remaining = ids.iter().filter(|id| !reviews.iter().any(|h| includes(scopes, h, id))).collect::<Vec<_>>();
        let (uncovered, unknown) = if found.gaps.is_empty() { (remaining, vec![]) } else { (vec![], remaining) };
        pending.push((previous.seq, json!({"after":before,"head":head,"review":previous.event,"commits":ids,
            "later_reviews":later.iter().map(|h| &h.event).collect::<Vec<_>>(),"uncovered":uncovered,"unverified":unknown})));
    }
    pending.sort_by_key(|(seq, _)| *seq);
    found.changes.extend(pending.into_iter().map(|(_, row)| row));
    Ok(())
}

pub(super) fn select(root: &Path, targets: &Targets, reports: &[Handoff], scopes: &Scopes, journal: &str,
                     found: &mut Evidence) -> Result<(BTreeSet<String>, BTreeSet<String>)> {
    let subject = &targets.subject;
    let mut commits = BTreeSet::from([subject.clone()]);
    commits.extend(targets.incoming.iter().cloned());
    commits.extend(targets.merges.keys().cloned());
    let mut rounds = BTreeSet::new();
    // Only the queried object or an explicit integration relationship can
    // select a round. A checked parent can identify an unreviewed addition.
    let mut matching = Vec::new();
    for h in reports {
        let scope = scopes.get(&h.scope());
        if commits.contains(&h.head) || scope.is_some_and(|rows| rows.iter().any(|c| commits.contains(&c.id)))
            || h.review() && targets.suffix.contains_key(&h.head) {
            matching.push(h);
            rounds.insert(h.member.key());
        }
    }
    for h in matching {
        if let Some(rows) = scopes.get(&h.scope()) {
            commits.extend(rows.iter().map(|c| c.id.clone()));
            if h.review() && targets.suffix.contains_key(&h.head) { targets.extend(&h.head, &mut commits); }
        }
        if h.review() && !includes(scopes, h, &h.head) { found.gaps.insert("range-unverified"); }
    }
    // Follow adjoining parts only through a recorded head in this
    // round. Sharing a base alone never connects two branches.
    let heads = reports.iter().filter(|h| h.candidate() && includes(scopes,h,&h.head))
        .map(|h| (h.member.key(), h.head.as_str())).collect::<BTreeSet<_>>();
    let mut later = BTreeSet::new();
    loop {
        let old = (commits.len(), later.len());
        for h in reports.iter().filter(|h| rounds.contains(&h.member.key()) && h.candidate()) {
            let adjacent = heads.contains(&(h.member.key(), h.base.as_str()));
            let follows = adjacent && (h.base == *subject || later.contains(&h.base));
            if !commits.contains(&h.head) && !follows { continue; }
            if let Some(rows) = scopes.get(&h.scope()) {
                commits.extend(rows.iter().map(|c| c.id.clone()));
                if follows { later.insert(h.head.clone()); }
                if adjacent { commits.insert(h.base.clone()); }
            }
        }
        if old == (commits.len(), later.len()) { break; }
        if commits.len() > 16_384 { return Err("too many commits in pair history".into()); }
    }
    let mut reviews = vec![];
    for h in reports.iter().filter(|h| rounds.contains(&h.member.key()) && h.member.role == "reviewer") {
        if !h.review() && !matches!(h.state.as_str(), "blocked" | "incomplete") { continue; }
        let current = commits.contains(&h.head);
        let relation = if !current { "history" }
            else if !includes(scopes, h, &h.head) { "unverified" }
            else if h.head == *subject { "head" }
            else if includes(scopes, h, subject) { "in-range" }
            else if later.contains(&h.head) { "later" }
            else if targets.incoming.contains(&h.head) { "incoming" }
            else if targets.merges.contains_key(&h.head) { "resolution" }
            else { "earlier" };
        let row = h.describe(journal, relation, reports);
        if !h.review() { found.review_activity.push(row); }
        else if !current || relation == "unverified" {
            if current { found.gaps.insert("range-unverified"); }
            found.review_history.push(row);
        }
        else {
            if let Some(call) = h.call { found.calls.insert((h.member.session, call), h.member.client.clone()); }
            reviews.push(h);
            found.reviews.push(row);
        }
    }
    let uncertain = !found.gaps.is_empty();
    found.status = status(&reviews, scopes, subject, uncertain);
    let mut merges = targets.merges.clone();
    for (id, parents) in targets.suffix.iter().chain(scopes.values().flatten().map(|c| (&c.id, &c.parents))) {
        if parents.len() > 1 && commits.contains(id) { merges.entry(id.clone()).or_insert("merge"); }
    }
    for (id, kind) in &merges {
        let review = status(&reviews, scopes, id, uncertain);
        found.merges.push(json!({"commit":id,"kind":kind,"review":review}));
    }
    changes(root, &targets.branch, &reviews, scopes, &commits, &later, found)?;
    Ok((commits, rounds))
}
