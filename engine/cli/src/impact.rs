//! Read-only local review and the streaming interface used by the Python client.
use crate::Result;
use itl_engine::dependencies::{forks::{Edit, Forks, Impact}, Graph};
use itl_local::Store;
use itl_standard::{workflow::Workflow, Id};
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

// One inventory per process. No path, command, code or callback is accepted
// over this interface. No worktree, provider or local archive is needed.
fn stream(input: impl BufRead, mut output: impl Write) -> Result<()> {
    const LIMIT: u64 = 64 * 1024 * 1024;
    let mut input = input;
    let mut line = Vec::new();
    let mut index = None;
    loop {
        line.clear();
        let size = (&mut input).take(LIMIT + 1).read_until(b'\n', &mut line)?;
        if size == 0 { return Ok(()); }
        if size as u64 > LIMIT || line.last() != Some(&b'\n') { return Err("expected a complete frame up to 64 MiB".into()); }
        if let Some(table) = &mut index {
            let edit: Edit = serde_json::from_slice(&line)?;
            match analyze(table, &edit) {
                Ok(result) => serde_json::to_writer(&mut output, &result)?,
                Err(err) => serde_json::to_writer(&mut output, &serde_json::json!({"error": err.to_string()}))?,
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
}

fn compare(w: Workflow, edits: &[Id], replacement: Option<Id>) -> Result<Answer> {
    let mut graph = Inventory::default();
    let mut calls = BTreeMap::new();
    let mut files = BTreeMap::new();
    let total = w.steps.len();
    if total > u32::MAX as usize / 2 { return Err("too many invocations".into()); }
    for (i, s) in w.steps.iter().enumerate() {
        let id = i as u32;
        calls.insert(s.invocation, id);
        if s.gap || s.outcome.is_none() { graph.missing.push(id); }
        if let Some(pin) = s.output {
            let file = (total + files.len()) as u32;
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
        edit.changed.push(*calls.get(id).ok_or("unknown invocation, see itl replay")?);
    }
    if let Some(other) = replacement {
        let artifact = |id: &Id| files.get(id).copied().ok_or("both invocations need a successful --output observation");
        edit.replacements.push((artifact(&edits[0])?, artifact(&other)?));
    }
    let result = analyze(&mut graph.compile()?, &edit)?;
    let names = |ids: Vec<u32>| ids.into_iter().filter_map(|i| w.steps.get(i as usize).map(|s| s.invocation)).collect();
    let mut dependencies = vec![];
    let mut retained = vec![];
    let affected = |i| result.affected.binary_search(&i).is_ok();
    for (i, step) in w.steps.iter().enumerate() {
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
        dependencies, retained,
        revision: w.revision, total, opaque: w.opaque, first: names(result.first),
        affected: names(result.affected), incomplete: names(result.incomplete),
        transferred: pair(result.transferred), different: pair(result.different),
    })
}

pub fn run(args: &[&str]) -> Result<()> {
    if args == ["--stdio"] {
        return stream(io::stdin().lock(), io::stdout().lock());
    }
    let (mut dir, mut replacement) = (None, None);
    let (mut json, mut export) = (false, false);
    let mut edits = vec![];
    let mut it = args.iter();
    let usage = "expected itl impact INVOCATION... [--replace OTHER] [--json] [--offline DIRECTORY]";
    while let Some(&word) = it.next() {
        match word {
            "--offline" if dir.is_none() => dir = Some(PathBuf::from(it.next().ok_or(usage)?)),
            "--replace" if replacement.is_none() => replacement = Some(it.next().ok_or(usage)?.parse()?),
            "--json" if !json => json = true,
            "--export" if !export => export = true,
            _ if !word.starts_with('-') => edits.push(word.parse()?),
            _ => return Err(usage.into()),
        }
    }
    if export != edits.is_empty() || replacement.is_some() && edits.len() != 1 || export && json {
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
    let workflow = Workflow::read(&history)?;
    if export {
        println!("{}", serde_json::json!({"schema":"itl-workflow/v1", "workflow":workflow}));
        return Ok(());
    }
    let a = compare(workflow, &edits, replacement)?;
    if json {
        println!("{}", serde_json::to_string(&a)?);
    } else {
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
