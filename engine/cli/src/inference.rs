//! Offline projection. No invocation arguments, environment or payloads.
use crate::Result;
use itl_engine::{digest_hex, inference::{Boundary, Lineage}, selection::{Order, Selection}};
use itl_local::Store;
use itl_standard::{workflow::Workflow, Client, Index, Id};
use serde::Deserialize;
use serde_json::{json, Value};
use std::{collections::HashMap, env, io::{self, BufRead, Read, Write}, path::PathBuf};

#[derive(Deserialize)]
#[serde(rename_all = "lowercase", deny_unknown_fields)]
enum Query {
    Append(Vec<(Boundary, Vec<u32>)>),
    Labeled(Vec<(Boundary, Vec<u32>, Vec<u32>)>),
    Plan { head: u32, edits: Vec<u32>, hold: Vec<u32> },
    Explain { head: u32, edits: Vec<u32>, hold: Vec<u32>, target: u32 },
    Routes { head: u32, edits: Vec<u32>, hold: Vec<u32>, targets: Vec<u32> },
    Paths { head: u32, source: u32, via: Option<u32>, targets: Vec<u32>,
            #[serde(default)] exclude_labels: Vec<u32> },
    Via { head: u32, target: u32, handoff: u32, hold: Vec<u32>, #[serde(default)] exclude_labels: Vec<u32> },
    Bypass { head: u32, triples: Vec<(u32, u32, u32)>, hold: Vec<u32>,
             #[serde(default)] exclude_labels: Vec<u32>, #[serde(default)] witnesses: bool },
    Handoffs { head: u32, sources: Vec<u32>, pairs: Vec<(u32, u32)>, hold: Vec<u32>,
               #[serde(default)] exclude_labels: Vec<u32> },
    Occurrences { head: u32, sources: Vec<u32>, targets: Vec<u32>, counts: bool },
    Changes { head: u32, left: Vec<u32>, right: Vec<u32> },
    DiffCounts { head: u32, pairs: Vec<(u32, u32)> },
    Diffs { head: u32, pairs: Vec<(u32, u32)> },
    Prefixes { head: u32, pairs: Vec<(u32, u32)> },
    Align { head: u32, pairs: Vec<(u32, u32)> },
    Frontier { head: u32, targets: Vec<u32>, hold: Vec<u32> },
    Consumers { head: u32, sources: Vec<u32>, hold: Vec<u32> },
    Origins { head: u32, left: u32, right: u32, hold: Vec<u32>, #[serde(default)] exclude_labels: Vec<u32> },
}

#[derive(serde::Serialize)]
struct Explanation { path: Vec<u32> }

// Many append frames and edits can share one index. Invalid input aborts
// the stream, so a partially accepted frame can never be queried.
fn stream(mut input: impl BufRead, mut output: impl Write) -> Result<()> {
    const LIMIT: u64 = 16 * 1024 * 1024;
    let mut index = Lineage::default();
    let mut line = Vec::new();
    loop {
        line.clear();
        let size = (&mut input).take(LIMIT + 1).read_until(b'\n', &mut line)?;
        if size == 0 { return Ok(()); }
        if size as u64 > LIMIT || line.last() != Some(&b'\n') {
            return Err("expected a complete frame up to 16 MiB".into());
        }
        match serde_json::from_slice(&line)? {
            Query::Append(rows) => {
                for (mode, parents) in rows { index.append(mode, &parents)?; }
                serde_json::to_writer(&mut output, &json!({"head":index.head()}))?;
            }
            Query::Labeled(rows) => {
                for (mode, parents, labels) in rows { index.append_labeled(mode, &parents, &labels)?; }
                serde_json::to_writer(&mut output, &json!({"head":index.head()}))?;
            }
            Query::Plan { head, edits, hold } =>
                serde_json::to_writer(&mut output, &index.plan(head, &edits, &hold)?)?,
            Query::Explain { head, edits, hold, target } => {
                let path = index.explain(head, &edits, &hold, target)?;
                serde_json::to_writer(&mut output, &Explanation { path })?;
            }
            Query::Routes { head, edits, hold, targets } =>
                serde_json::to_writer(&mut output, &index.routes(head, &edits, &hold, &targets)?)?,
            Query::Paths { head, source, via, targets, exclude_labels } =>
                serde_json::to_writer(&mut output, &index.source_paths(head, source, via, &targets, &exclude_labels)?)?,
            Query::Via { head, target, handoff, hold, exclude_labels } =>
                serde_json::to_writer(&mut output, &index.via_excluding(head, target, handoff, &hold, &exclude_labels)?)?,
            Query::Bypass { head, triples, hold, exclude_labels, witnesses } => {
                if witnesses {
                    serde_json::to_writer(&mut output, &index.bypass_witnesses(head, &triples, &hold, &exclude_labels)?)?;
                } else {
                    serde_json::to_writer(&mut output, &index.bypass_excluding(head, &triples, &hold, &exclude_labels)?)?;
                }
            }
            Query::Handoffs { head, sources, pairs, hold, exclude_labels } =>
                serde_json::to_writer(&mut output, &index.handoffs_excluding(head, &sources, &pairs, &hold, &exclude_labels)?)?,
            Query::Occurrences { head, sources, targets, counts } =>
                serde_json::to_writer(&mut output, &index.occurrences(head, &sources, &targets, counts)?)?,
            Query::Changes { head, left, right } =>
                serde_json::to_writer(&mut output, &index.input_changes(head, &left, &right)?)?,
            Query::DiffCounts { head, pairs } =>
                serde_json::to_writer(&mut output, &index.input_diff_counts(head, &pairs)?)?,
            Query::Diffs { head, pairs } =>
                serde_json::to_writer(&mut output, &index.input_diffs(head, &pairs)?)?,
            Query::Prefixes { head, pairs } =>
                serde_json::to_writer(&mut output, &index.prefixes(head, &pairs)?)?,
            Query::Align { head, pairs } =>
                serde_json::to_writer(&mut output, &index.align(head, &pairs)?)?,
            Query::Frontier { head, targets, hold } =>
                serde_json::to_writer(&mut output, &index.frontier(head, &targets, &hold)?)?,
            Query::Consumers { head, sources, hold } =>
                serde_json::to_writer(&mut output, &index.consumers(head, &sources, &hold)?)?,
            Query::Origins { head, left, right, hold, exclude_labels } =>
                serde_json::to_writer(&mut output, &index.origins_excluding(head, left, right, &hold, &exclude_labels)?)?,
        }
        writeln!(output)?;
        output.flush()?;
    }
}

fn declared_inputs(workflow: &Workflow, last: usize, label: impl Fn(usize) -> bool)
    -> Result<(Lineage, Vec<&'static str>)>
{
    let mut index = Lineage::default();
    let mut slots = HashMap::new();
    let mut parents = Vec::new();
    // Label only the requested starts. Keep the journal's
    // context-then-files order, including repeated uses of one source.
    let mut roles: Vec<&str> = Vec::new();
    let mut labels = Vec::new();
    for (i,step) in workflow.steps[..=last].iter().enumerate() {
        // A pick names candidate starts. Treat the pick as one input,
        // without assigning it the later results of pending candidates.
        parents.clear();
        if step.pick.is_none() {
            for id in step.context.iter().chain(&step.inputs) {
                parents.push(*slots.get(id).ok_or("unknown earlier dependency")?);
            }
        }
        let mode = if step.gap { Boundary::Gap } else { Boundary::External };
        let slot = if step.pick.is_none() && label(i) {
            labels.clear();
            for role in step.context.iter().map(|&id| step.context_role(id))
                .chain(step.inputs.iter().map(|_| "file"))
            {
                if !roles.contains(&role) { roles.push(role); }
                labels.push(roles.iter().position(|&r| r == role).unwrap() as u32 + 1);
            }
            index.append_labeled(mode, &parents, &labels)?
        } else {
            index.append(mode, &parents)?
        };
        slots.insert(step.invocation, slot);
    }
    Ok((index, roles))
}

fn show_source(workflow: &Workflow, source: Id) -> Result<()> {
    let steps = &workflow.steps;
    let at = steps.iter().position(|s| s.invocation == source).ok_or("unknown source")?;
    let targets = steps.iter().enumerate().skip(at + 1)
        .filter_map(|(i, s)| s.pick.is_none().then_some(i as u32)).collect::<Vec<_>>();
    println!("Which later attempts list {source} directly?\nJournal {}", workflow.revision);
    if targets.is_empty() {
        println!("No later attempts at this revision.");
    } else {
        let (index, roles) = declared_inputs(workflow, steps.len()-1, |i| i > at)?;
        let result = index.occurrences(index.head(), &[at as u32], &targets, false)?;
        let rows = result.matches.unwrap();
        println!("{} direct uses in {} attempts · {} later attempts · {} capture gaps",
                 result.counts[0].1, rows.len(), targets.len(), result.unknown.len());
        for (target, hits) in rows {
            for (_, pos, label) in hits {
                println!("  {} · position {} · {}", steps[target as usize].invocation,
                         pos+1, roles[label as usize-1]);
            }
        }
        for (target, _) in result.unknown {
            println!("  {} · unknown inputs", steps[target as usize].invocation);
        }
    }
    if workflow.opaque != 0 { println!("{} unrecognized extensions.", workflow.opaque); }
    println!("Declared context then files. Indirect routes and provider delivery are outside this check.");
    Ok(())
}

fn show_bypass(workflow: &Workflow, [source, handoff, target]: [Id; 3]) -> Result<()> {
    if source == handoff || source == target || handoff == target {
        return Err("--bypass needs three different IDs for source, handoff and target".into());
    }
    let steps = &workflow.steps;
    let find = |id| steps.iter().position(|s| s.invocation == id);
    let from = find(source).ok_or("unknown source at this revision")?;
    let via = find(handoff).ok_or("unknown handoff at this revision")?;
    let to = find(target).ok_or("unknown target at this revision")?;
    // Only links after the source and up to the target can appear in a path.
    let (index, roles) = declared_inputs(workflow, from.max(via).max(to), |i| from < i && i <= to)?;
    let triple = (from as u32, via as u32, to as u32);
    let paths = index.bypass_witnesses(index.head(), &[triple], &[], &[])?;
    let (through, around) = &paths[0];
    println!("How could {source} reach {target}?\nJournal {}", workflow.revision);
    for (name, path) in [("Through", through), ("Around", around)] {
        println!("{name} handoff {handoff}");
        if path.ids.is_empty() {
            println!("  No recorded path at this revision.");
            continue;
        }
        println!("  {source}");
        for (&id, &role) in path.ids[1..].iter().zip(&path.labels) {
            println!("  → {} → {}", roles[role as usize - 1], steps[id as usize].invocation);
        }
    }
    let gaps = steps.iter().filter(|s| s.gap).count();
    if gaps > 0 { println!("Capture gaps in this journal · {gaps}. Tracing stops at a gap."); }
    if workflow.opaque != 0 { println!("{} unrecognized extensions.", workflow.opaque); }
    if workflow.has_picks() { println!("Each pick counts as one input. Tracing stops at the pick."); }
    println!("Each path shown is a shortest chain of declared inputs. Provider delivery and influence remain unknown.");
    Ok(())
}

fn show_origins(workflow: &Workflow, left: usize, right: usize) -> Result<()> {
    let (index, roles) = declared_inputs(workflow, left.max(right), |i| i == left || i == right)?;
    let pair = [(left as u32, right as u32)];
    match index.input_diffs(index.head(), &pair)?.pop().flatten() {
        Some(diff) if diff.change != "same" => {
            println!("First difference in declared inputs · position {} (context then files)", diff.prefix + 1);
            for (side, window) in [("First", diff.left), ("Second", diff.right)] {
                if let Some((id, role)) = window.first {
                    let step = &workflow.steps[id as usize];
                    println!("  {side} · {} {}", roles[role as usize - 1], step.invocation);
                } else {
                    println!("  {side} · no input in the changed interval");
                }
            }
            if diff.suffix > 0 { println!("  Matching inputs at the end · {}", diff.suffix); }
        }
        Some(_) => println!("Declared input order and roles match."),
        None => println!("Declared input comparison incomplete."),
    }
    let origins = index.origins(index.head(), left as u32, right as u32, &[])?;
    let mut counts = [0usize; 3];
    let mut example = [None; 3];
    // Show one concrete difference in how a shared source arrived.
    // Prefer a direct change of role over a change involving an intermediary.
    let roles = [left, right].map(|i| {
        let step = &workflow.steps[i];
        let mut map = HashMap::new();
        for &id in &step.context { map.insert(id, vec![step.context_role(id)]); }
        for &id in &step.inputs { map.entry(id).or_default().push("file"); }
        map
    });
    let mut witness = None;
    for (id, a, b) in origins.inputs {
        let group = if a.is_none() { 1 } else if b.is_none() { 0 } else { 2 };
        counts[group] += 1;
        let source = workflow.steps[id as usize].invocation;
        example[group] = Some(source);
        if let (Some(a), Some(b)) = (a, b) {
            let route = |next: u32, side: usize| match roles[side].get(&source) {
                Some(names) => names.join(" and "),
                None => format!("via {}", workflow.steps[next as usize].invocation),
            };
            if a as usize != left && b as usize != right { continue; }
            let indirect = if a as usize != left { Some((a, left)) }
                else if b as usize != right { Some((b, right)) } else { None };
            if indirect.is_some() && matches!(witness, Some((None, _, _))) { continue; }
            let pair = (route(a, 0), route(b, 1));
            if pair.0 != pair.1 { witness = Some((indirect, source, pair)); }
        }
    }
    println!("Declared dependencies, including earlier steps");
    for (i, label) in ["First only", "Second only", "Both"].iter().enumerate() {
        let latest = example[i].map(|id| format!(" · latest {id}")).unwrap_or_default();
        println!("  {label} · {}{latest}", counts[i]);
    }
    if let Some((indirect, id, (a, b))) = witness {
        println!("One shared input took different routes · {id}");
        println!("  First · {a}\n  Second · {b}");
        if let Some((via, to)) = indirect {
            println!("  Trace the indirect route in this journal with --bypass {id} {} {}",
                     workflow.steps[via as usize].invocation, workflow.steps[to].invocation);
        }
    }
    if !origins.stops.is_empty() {
        println!("Incomplete records where tracing stopped · {}", origins.stops.len());
    }
    Ok(())
}

pub fn run(mut args: &[&str]) -> Result<()> {
    if args == ["--stdio"] { return stream(io::stdin().lock(), io::stdout().lock()); }
    let (mut dir, mut at, mut export) = (None, None, false);
    let mut questions = false;
    let mut source = None;
    let mut bypass = None;
    let mut ids = Vec::new();
    while !args.is_empty() {
        args = match args {
            ["--source", id, rest @ ..] if source.is_none() => { source = Some(id.parse::<Id>()?); rest }
            ["--bypass", from, via, to, rest @ ..] if bypass.is_none() => {
                bypass = Some([from.parse::<Id>()?, via.parse()?, to.parse()?]);
                rest
            }
            ["--offline", path, rest @ ..] if dir.is_none() => { dir = Some(PathBuf::from(path)); rest }
            ["--at", pin, rest @ ..] if at.is_none() => { at = Some(*pin); rest }
            ["--json", rest @ ..] if !export => { export = true; rest }
            ["--questions", rest @ ..] if !questions => { questions = true; rest }
            [id, rest @ ..] if !id.starts_with('-') => { ids.push(id.parse::<Id>()?); rest }
            _ => return Err("expected itl inference [FROM TO | --source ID | --bypass SOURCE HANDOFF TARGET | --json [--questions]] [--offline DIRECTORY] [--at HEAD]".into()),
        };
    }
    if questions && !export { return Err("use --questions with --json".into()); }
    if bypass.is_some() && (source.is_some() || export || !ids.is_empty()) {
        return Err("use --bypass without --source, --json or a comparison pair".into());
    }
    let history = match dir {
        Some(path) => Store::offline_history(path)?,
        None => {
            let cwd = env::current_dir()?;
            let root = cwd.ancestors().find(|p| p.join(".git").exists()).ok_or("no Git worktree")?;
            match Store::read_history(root) {
                Err(e) if e.to_string() == "no recorded history" && !export && ids.is_empty()
                    && source.is_none() && bypass.is_none() && at.is_none() => {
                    println!("No recorded attempts. Record a command with itl run -- PROGRAM [ARGS...]");
                    println!("To try a synthetic history separately, run itl demo first-review");
                    return Ok(());
                }
                result => result?,
            }
        }
    };
    let head = at.unwrap_or(&history.head().sha256);
    let workflow = Workflow::at(&history, head)?;
    if let Some(triple) = bypass {
        return show_bypass(&workflow, triple);
    }
    if let Some(source) = source {
        if export || !ids.is_empty() { return Err("use --source without --json or a comparison pair".into()); }
        return show_source(&workflow, source);
    }
    // Resolve client and base only at this same committed boundary.
    let mut index = itl_engine::Owner::new(Index, 1);
    for (events, commit) in history.groups() {
        index.replay(index.next_offset(), events, |_, _, _| {})?;
        if commit.head().sha256 == head { break; }
    }
    let view = index.state(0).unwrap();
    let mut starts = view.invocations();
    let mut rows = Vec::new();
    for step in &workflow.steps {
        let mut row = json!({"id":step.invocation, "session":step.session, "context":step.context,
            "conversation":step.conversation, "files":step.inputs, "output":step.output.map(digest_hex),
            "outcome":step.outcome, "gap":step.gap, "experiment":step.request, "pick":step.pick});
        if step.session.is_some() {
            let start = starts.next().filter(|s| s.id == step.invocation).ok_or("journal start mismatch")?;
            let client = view.session(start.session).map(|a| a.client).filter(|c| *c != Client::Other);
            row["client"] = json!(client);
            row["base"] = json!(start.base);
            row["started_ms"] = json!(start.at_ms);
            row["instructions"] = json!(start.instructions.map(digest_hex));
        } else if questions {
            // The verified pick seals the candidate list *and* which finishes
            // were visible then. Later completions in workflow must stay out.
            let pick = step.pick.as_ref().ok_or("missing selection")?;
            let order = match pick.order { Order::Earliest => Order::Listed, Order::Listed => Order::Earliest };
            let other = Selection { order, candidates: pick.candidates.iter().map(|c| c.candidate()).collect() };
            row["alternative"] = json!({"order":order, "decision":other.decide()});
        }
        rows.push(row);
    }
    if export {
        if !ids.is_empty() { return Err("--json exports the entire visible inventory".into()); }
        let mut data = json!({"schema":"itl-inference-local/v1","revision":head,
                              "opaque":workflow.opaque, "records":rows});
        if questions {
            // Invocation IDs are scoped to a stream. Do not align two
            // unrelated worktrees just because a caller reused --once IDs.
            let first = history.groups().next().ok_or("no recorded groups")?.1;
            data["schema"] = json!("itl-inference-questions/v1");
            data["first"] = json!(first.head().sha256);
        }
        println!("{data}");
        return Ok(());
    }
    let attempts = (0..rows.len()).filter(|&i| workflow.steps[i].pick.is_none()).collect::<Vec<_>>();
    let find = |id: &Id| attempts.iter().copied().find(|&i| workflow.steps[i].invocation == *id).ok_or("unknown invocation");
    let (left, right) = match ids.as_slice() {
        [] if attempts.len() >= 2 => (attempts[attempts.len()-2], attempts[attempts.len()-1]),
        [] => {
            if let Some(&i) = attempts.first() {
                let a = &rows[i];
                println!("One attempt · {}\nJournal {head}", a["id"]);
                println!("Starting commit {} · client {} · declared context {}", a["base"], a["client"], a["context"]);
                println!("Declared file producers {} · output bytes {}", a["files"], a["output"]);
                println!("Capture gap {} · outcome {} · provider request unobserved", a["gap"], a["outcome"]);
            } else {
                println!("No recorded attempts at this revision. Try itl demo first-review separately.");
            }
            println!("Compare two starts after recording another with itl run -- PROGRAM [ARGS...]");
            return Ok(());
        }
        [a, b] => (find(a)?, find(b)?),
        _ => return Err("expected two invocation IDs or neither".into()),
    };
    let (a, b) = (&rows[left], &rows[right]);
    println!("What changed between these attempts?\n{} → {}\nJournal {head}", a["id"], b["id"]);
    for (key, label) in [("client","Client"), ("base","Starting commit"), ("instructions","Instruction bytes"),
        ("session","Local session"), ("context","Declared context"),
        ("conversation","Conversation predecessor"), ("files","Declared file producers"),
        ("experiment","Experiment plan"), ("output","Output bytes"), ("outcome","Process outcome")] {
        match (&a[key], &b[key]) {
            (Value::Null, Value::Null) if key == "conversation" => (),
            (x, y) if key == "conversation" && x != y => println!("  {label} · changed  {x} → {y}"),
            (Value::Null, _) | (_, Value::Null) => println!("  {label} · unknown"),
            (x, y) if x == y => println!("  {label} · same"),
            (x, y) => println!("  {label} · changed  {x} → {y}"),
        }
    }
    show_origins(&workflow, left, right)?;
    if a["gap"] == true || b["gap"] == true { println!("Capture gap reported."); }
    if workflow.opaque != 0 { println!("{} unrecognized extensions.", workflow.opaque); }
    println!("The wrapper did not observe the model, provider request or sampling. The cause remains open.");
    Ok(())
}
