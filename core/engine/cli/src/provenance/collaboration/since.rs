//! Compare two checked collaboration readings. A report may also mention a
//! later handoff or another branch. Neither extends the requested target.
use super::{check_ranges, git, BTreeMap, BTreeSet, Path, Result, Value, json};

fn rows(value: &Value) -> &[Value] { value.as_array().map(Vec::as_slice).unwrap_or_default() }
fn id(value: &Value) -> Result<&str> { value.as_str().ok_or_else(|| "missing collaboration reference".into()) }

#[derive(Default)]
struct Scope {
    covered: BTreeSet<String>,
    uncovered: BTreeSet<String>,
    unverified: BTreeSet<String>,
    commits: Vec<Value>,
}

impl Scope {
    fn ids(&self) -> impl Iterator<Item=&String> {
        self.covered.iter().chain(&self.uncovered).chain(&self.unverified)
    }

    fn reading(&self, report: &Value) -> Value {
        let pin = &report["snapshot"];
        json!({"commit":report["commit"], "review":report["coverage"]["review"],
            "shared":pin["shared"], "record":pin["record"], "rules":pin["rules"],
            "scope":self.commits, "reviews":report["reviews"], "review_activity":report["review_activity"],
            "review_history":report["review_history"], "advice":report["advice"], "gaps":report["gaps"]})
    }
}

// Use only completed, selected ranges. Recheck membership against the local
// graph. Losing sight of an earlier report is a gap, never proof of absence.
fn scope(root: &Path, report: &Value, previous: &Scope, added: &[&str]) -> Result<Scope> {
    let target = id(&report["commit"])?;
    let mut selected = BTreeSet::from([target]);
    selected.extend(previous.ids().map(String::as_str));
    selected.extend(added);
    let mut ranges = BTreeMap::<_, Vec<&str>>::new();
    for review in rows(&report["reviews"]) {
        let range = (id(&review["base"])?, id(&review["head"])?);
        ranges.entry(range).or_default().push(id(&review["event"])?);
    }
    let pairs = ranges.keys().copied().collect::<Vec<_>>();
    let checked = check_ranges(root, &pairs)?;
    let mut evidence = BTreeMap::<_, Vec<&str>>::new();
    let mut remaining = 65_536usize;
    for (pair, commits) in pairs.iter().zip(&checked) {
        let commits = commits.as_ref().ok_or("review range unavailable, reopen the full scope")?;
        for commit in commits {
            selected.insert(&commit.id);
            remaining = remaining.checked_sub(ranges[pair].len()).ok_or("too many review links, reopen a shorter range")?;
            evidence.entry(commit.id.as_str()).or_default().extend(&ranges[pair]);
        }
    }
    for delta in rows(&report["changes"]) {
        for commit in rows(&delta["commits"]) { selected.insert(id(commit)?); }
    }
    let mut merges = BTreeMap::new();
    for merge in rows(&report["merges"]) {
        let commit = id(&merge["commit"])?;
        selected.insert(commit);
        merges.insert(commit, id(&merge["kind"])?);
    }
    // Walk only identified objects, backwards from the requested commit.
    // This clips a wider review at an interior target and drops follow-ups.
    if selected.len() > 16_384 { return Err("too many commits, reopen a shorter range".into()); }
    let mut graph = BTreeMap::new();
    for part in selected.into_iter().collect::<Vec<_>>().chunks(4096) {
        for commit in git::objects(root, part).map_err(|_| "commit unavailable, reopen the full scope")? {
            graph.insert(commit.id, commit.parents);
        }
    }
    let unknown = report["snapshot"]["shared"].is_null()
        || matches!(report["coverage"]["review"].as_str(), None | Some("unavailable" | "unverified"))
        || rows(&report["gaps"]).iter().any(|g| g["scope"] == "review" && g["reason"] != "not-on-record");
    let mut scope = Scope::default();
    let mut stack = vec![target.to_owned()];
    while let Some(commit) = stack.pop() {
        let Some(parents) = graph.remove(&commit) else { continue; };
        let events = evidence.remove(commit.as_str()).unwrap_or_default();
        let state = if !events.is_empty() {
            scope.covered.insert(commit.clone());
            "covered"
        } else if unknown || previous.covered.contains(&commit) {
            scope.unverified.insert(commit.clone());
            "unverified"
        } else {
            scope.uncovered.insert(commit.clone());
            "uncovered"
        };
        let merge = merges.get(commit.as_str()).copied().or_else(|| (parents.len() > 1).then_some("merge"));
        scope.commits.push(json!({"commit":commit,"state":state,"events":events,"merge":merge}));
        stack.extend(parents);
    }
    Ok(scope)
}

fn newly_visible<'a>(before: &Value, current: &'a Value, field: &str) -> Vec<&'a Value> {
    let old = rows(&before[field]).iter().filter_map(|r| r["event"].as_str()).collect::<BTreeSet<_>>();
    rows(&current[field]).iter().filter(|r| !r["event"].as_str().is_some_and(|id| old.contains(id)))
        .map(|r| &r["event"]).collect()
}

pub(crate) fn compare(root: &Path, old: &Value, now: &Value) -> Result<Value> {
    let (before, current) = (id(&old["commit"])?, id(&now["commit"])?);
    let (a, b) = (&old["snapshot"], &now["snapshot"]);
    if a["repository"] != b["repository"] { return Err("different repository".into()); }
    let (left, right) = (&a["shared"], &b["shared"]);
    if !left.is_null() && (left["id"] != right["id"] || left["head"]["next"].as_u64() > right["head"]["next"].as_u64()
        || left["end"].as_u64() > right["end"].as_u64() || left["head"]["next"] == right["head"]["next"] && left != right) {
        return Err("shared boundary changed, reopen the full scope".into());
    }
    let range = if old["git"].is_object() && now["git"].is_object() {
        check_ranges(root, &[(before, current)])?.pop().flatten()
    } else { None };
    let relation = match range {
        None => "reopen",
        Some(_) if before == current => "same",
        Some(_) => "descendant",
    };
    // Other parents can include an entire writer line. Keep those objects
    // distinct from the path forward from the reviewed handoff.
    let mut path = BTreeSet::from([before]);
    let (mut added, mut joined) = (vec![], vec![]);
    for commit in range.iter().flatten() {
        if commit.parents.iter().any(|p| path.contains(p.as_str())) {
            path.insert(&commit.id);
            added.push(commit.id.as_str());
        } else { joined.push(commit.id.as_str()); }
    }
    let empty = Scope::default();
    let original = scope(root, old, &empty, &[])?;
    let baseline = if range.is_some() { &original } else { &empty };
    let present = scope(root, now, baseline, &added)?;
    let difference = |new: &BTreeSet<String>, prior: &BTreeSet<String>| {
        range.as_ref().map(|_| new.difference(prior).cloned().collect::<Vec<_>>())
    };
    Ok(json!({"schema":"itl-review-since/v1","repository":a["repository"],"digest":old["digest"],
        "relation":relation, "before":original.reading(old), "current":present.reading(now),
        "added":added, "joined":joined, "newly_covered":difference(&present.covered,&original.covered),
        "newly_uncovered":difference(&present.uncovered,&original.uncovered),
        "uncovered":present.uncovered, "unverified":present.unverified,
        "new_review_events":newly_visible(old,now,"reviews"), "new_advice_events":newly_visible(old,now,"advice"),
        "new_activity_events":newly_visible(old,now,"review_activity")}))
}
