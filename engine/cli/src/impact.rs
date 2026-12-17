//! Read-only local review and the streaming interface used by the Python client.
use crate::Result;
use itl_engine::dependencies::{forks::{Edit, Forks, Impact, Invalid, MatchPlan, MatchRequest}, Graph};
use itl_local::Store;
use itl_standard::{workflow::{Trial, Workflow}, Id};
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, env, io::{self, BufRead, Read, Write}, path::PathBuf};

#[derive(Default, Deserialize)]
#[serde(deny_unknown_fields)]
struct Inventory {
    needs: Vec<Vec<u32>>,
    missing: Vec<u32>,
    artifacts: Vec<(u32, [u8; 32])>,
}

impl Inventory {
    fn compile(&self) -> Result<Forks> {
        let graph = Graph::new(&self.needs).map_err(|e| format!("invalid graph {e:?}"))?;
        Ok(Forks::new(&graph, &self.missing, &self.artifacts)
            .map_err(|e| format!("invalid observations {e:?}"))?)
    }
}

fn analyze(index: &mut Forks, edit: &Edit) -> Result<Impact> {
    Ok(index.analyze(edit).map_err(|e| format!("unsupported comparison {e:?}"))?)
}

#[derive(Deserialize)]
#[serde(untagged, deny_unknown_fields)]
enum Query {
    Edit(Edit),
    Matches { plan: MatchRequest },
}

#[derive(Serialize)]
struct Proposal {
    plan: Option<MatchPlan>,
}

// One inventory per process. No path, command, code or callback is accepted
// over this interface. No worktree, provider or local archive is needed.
fn stream(input: impl BufRead, mut output: impl Write) -> Result<()> {
    const LIMIT: u64 = 64 * 1024 * 1024;
    let mut input = input;
    let mut line = Vec::new();
    let mut index: Option<Forks> = None;
    loop {
        line.clear();
        let size = (&mut input).take(LIMIT + 1).read_until(b'\n', &mut line)?;
        if size == 0 { return Ok(()); }
        if size as u64 > LIMIT || line.last() != Some(&b'\n') { return Err("expected a complete frame up to 64 MiB".into()); }
        if let Some(table) = &mut index {
            match serde_json::from_slice(&line)? {
                Query::Edit(edit) => match analyze(table, &edit) {
                    Ok(result) => serde_json::to_writer(&mut output, &result)?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({"error": err.to_string()}))?,
                },
                Query::Matches { plan } => match table.plan_matches(&plan) {
                    Ok(plan) => serde_json::to_writer(&mut output, &Proposal { plan })?,
                    Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({"error": format!("invalid proposal {err:?}")}))?,
                },
            }
        } else {
            let inventory: Inventory = serde_json::from_slice(&line)?;
            index = Some(inventory.compile()?);
            output.write_all(br#"{"schema":"itl-impact/v1"}"#)?;
        }
        output.write_all(b"\n")?;
        output.flush()?;
    }
}

#[derive(Serialize)]
struct Dependency {
    consumer: Id,
    producer: Id,
    via: &'static str,
}

#[derive(Serialize)]
struct Answer {
    revision: String,
    first: Vec<Id>,
    affected: Vec<Id>,
    incomplete: Vec<Id>,
    total: usize,
    transferred: Vec<(Id, Id)>,
    different: Vec<(Id, Id)>,
    opaque: usize,
    dependencies: Vec<Dependency>,
    retained: Vec<Id>,
    #[serde(skip_serializing_if = "Option::is_none")]
    trial: Option<TrialReview>,
}

#[derive(Serialize)]
struct TrialReview {
    parent: String,
    evidence: Vec<Id>,
    updated: Vec<Id>,
    excluded_starts: usize,
    extra_opaque: usize,
    before: Vec<Id>,
    restored: Vec<Id>,
}

fn compare(w: Workflow, edits: &[Id], replacement: Option<Id>, mut trial: Option<TrialReview>) -> Result<Answer> {
    let mut graph = Inventory::default();
    let mut calls = BTreeMap::new();
    let mut files = BTreeMap::new();
    let count = w.steps.len();
    let total = count - trial.as_ref().map_or(0, |t| t.evidence.len());
    if count > u32::MAX as usize / 2 { return Err("too many invocations".into()); }
    for (i, s) in w.steps.iter().enumerate() {
        let id = i as u32;
        calls.insert(s.invocation, id);
        if s.gap || s.outcome.is_none() { graph.missing.push(id); }
        if let Some(pin) = s.output {
            let file = (count + files.len()) as u32;
            files.insert(s.invocation, file);
            graph.artifacts.push((file, pin));
        }
    }
    for s in &w.steps {
        graph.needs.push(s.context.iter().map(|id| calls[id]).chain(s.inputs.iter().map(|id| files[id])).collect());
    }
    for s in &w.steps {
        if s.output.is_some() { graph.needs.push(vec![calls[&s.invocation]]); }
    }
    let mut edit = Edit::default();
    for id in edits {
        edit.changed.push(*calls.get(id).filter(|&&i| (i as usize) < total)
            .ok_or("unknown invocation in this history, see itl replay")?);
    }
    let mut index = graph.compile()?;
    let names = |ids: &[u32]| ids.iter().filter_map(|&i| w.steps[..total].get(i as usize)
        .map(|s| s.invocation)).collect::<Vec<_>>();
    let forecast = if trial.is_some() { Some(analyze(&mut index, &edit)?) } else { None };
    if let Some(other) = replacement {
        let artifact = |id: &Id| files.get(id).copied().ok_or("both invocations need a successful --output observation");
        edit.replacements.push((artifact(&edits[0])?, artifact(&other)?));
    }
    let result = index.analyze(&edit).map_err(|error| match error {
        Invalid::Unsupported(_) => "replacement needs independent, complete evidence for both outputs".to_string(),
        _ => format!("unsupported comparison {error:?}"),
    })?;
    if let (Some(t), Some(earlier)) = (&mut trial, forecast) {
        t.before = names(&earlier.affected);
        t.restored = names(&earlier.affected.iter().copied().filter(|i|
            result.affected.binary_search(i).is_err() && result.incomplete.binary_search(i).is_err()
        ).collect::<Vec<_>>());
    }
    let mut dependencies = vec![];
    let mut retained = vec![];
    let affected = |i| result.affected.binary_search(&i).is_ok();
    for (i, step) in w.steps[..total].iter().enumerate() {
        let consumer = step.invocation;
        if affected(i as u32) {
            for &producer in &step.context {
                if affected(calls[&producer]) {
                    dependencies.push(Dependency { consumer, producer, via: "context" });
                }
            }
            for &producer in &step.inputs {
                if affected(files[&producer]) {
                    dependencies.push(Dependency { consumer, producer, via: "bytes" });
                }
            }
        } else if result.incomplete.binary_search(&(i as u32)).is_err()
            && step.inputs.iter().any(|id| affected(calls[id]))
        {
            retained.push(consumer);
        }
    }
    let pair = |pairs: Vec<(u32, u32)>| replacement.filter(|_| !pairs.is_empty())
        .map(|other| (edits[0], other)).into_iter().collect();
    Ok(Answer {
        dependencies, retained, trial,
        revision: w.revision, total, opaque: w.opaque, first: names(&result.first),
        affected: names(&result.affected), incomplete: names(&result.incomplete),
        transferred: pair(result.transferred), different: pair(result.different),
    })
}

pub fn run(args: &[&str]) -> Result<()> {
    if args == ["--stdio"] {
        return stream(io::stdin().lock(), io::stdout().lock());
    }
    let (mut dir, mut replacement) = (None, None);
    let (mut at, mut since) = (None, None);
    let (mut json, mut export, mut pin) = (false, false, false);
    let mut edits = vec![];
    let mut it = args.iter();
    let usage = "expected itl impact INVOCATION... [--replace OTHER [--since PARENT]] [--at HEAD] [--json] [--offline DIRECTORY]";
    while let Some(&word) = it.next() {
        match word {
            "--offline" if dir.is_none() => dir = Some(PathBuf::from(it.next().ok_or(usage)?)),
            "--at" if at.is_none() => at = Some(*it.next().ok_or(usage)?),
            "--since" if since.is_none() => since = Some(*it.next().ok_or(usage)?),
            "--replace" if replacement.is_none() => replacement = Some(it.next().ok_or(usage)?.parse()?),
            "--json" if !json => json = true,
            "--export" if !export => export = true,
            "--head" if !pin => pin = true,
            _ if !word.starts_with('-') => edits.push(word.parse()?),
            _ => return Err(usage.into()),
        }
    }
    let valid = if pin {
        !export && !json && edits.is_empty() && replacement.is_none() && at.is_none() && since.is_none()
    } else if export {
        !json && edits.is_empty() && since.is_some() == replacement.is_some()
    } else if replacement.is_some() {
        edits.len() == 1
    } else {
        !edits.is_empty() && since.is_none()
    };
    if !valid {
        return Err(usage.into());
    }
    let store = match dir {
        Some(path) => Store::offline(path)?,
        None => {
            let cwd = env::current_dir()?;
            Store::read(cwd.ancestors().find(|p| p.join(".git").exists()).ok_or("no Git worktree")?)?
        }
    };
    let history = store.history()?;
    drop(store);
    if pin {
        println!("{}", history.head().sha256);
        return Ok(());
    }
    let head = at.unwrap_or(&history.head().sha256);
    let a = if let (Some(parent), Some(other)) = (since, replacement) {
        let mut t = Trial::read(&history, parent, head, other)?;
        if export {
            println!("{}", serde_json::json!({"schema":"itl-trial/v1", "trial":t}));
            return Ok(());
        }
        let review = TrialReview {
            parent: t.parent.revision, evidence: t.evidence.iter().map(|s| s.invocation).collect(),
            updated: t.updated, excluded_starts: t.excluded_starts, extra_opaque: t.extra_opaque,
            before: vec![], restored: vec![],
        };
        t.parent.revision = t.revision;
        t.parent.steps.extend(t.evidence);
        compare(t.parent, &edits, replacement, Some(review))?
    } else {
        let workflow = Workflow::at(&history, head)?;
        if export {
            println!("{}", serde_json::json!({"schema":"itl-workflow/v1", "workflow":workflow}));
            return Ok(());
        }
        compare(workflow, &edits, replacement, None)?
    };
    if json {
        println!("{}", serde_json::to_string(&a)?);
    } else {
        if let Some(trial) = a.trial {
            println!("{} of {} reopened outcomes regained support", trial.restored.len(), trial.before.len());
            for id in trial.restored { println!("  restored  {id}"); }
            println!("  New observations {} · other starts excluded {} · earlier updates held aside {} · other new extensions {}",
                trial.evidence.len(), trial.excluded_starts, trial.updated.len(), trial.extra_opaque);
            println!("  parent  {}", trial.parent);
        }
        println!("{} of {} invocation outcomes need fresh support · {} incomplete (may overlap)",
                 a.affected.len(), a.total, a.incomplete.len());
        for (id, source) in a.transferred {
            println!("  matching output bytes  {id} from {source}  ·  context still changes");
        }
        for (id, source) in a.different {
            println!("  different output bytes  {id} from {source}  ·  no transfer");
        }
        for id in a.first { println!("  first change  {id}"); }
        for d in a.dependencies {
            println!("  reopen  {}  via {} of {}", d.consumer, d.via, d.producer);
        }
        for id in a.retained { println!("  keep  {id}  matched bytes"); }
        for id in a.incomplete { println!("  incomplete  {id}"); }
        println!("Declared inputs only · {} other extensions outside scope · history {}", a.opaque, a.revision);
        println!("No commands ran. A session label alone does not establish shared context.");
    }
    Ok(())
}
