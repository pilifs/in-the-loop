//! Offline projection. No invocation arguments, environment or payloads.
use crate::{events::hooks::kinds, Result};
use itl_engine::{digest_hex, inference::{Boundary, Lineage}, selection::{Order, Selection}};
use itl_local::Store;
use itl_standard::{workflow::Workflow, Client, Id, Oid, Outcome};
use serde::{Deserialize, Serialize, Serializer};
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

fn show_source(out: &mut dyn Write, workflow: &Workflow, source: Id) -> Result<()> {
    let steps = &workflow.steps;
    let at = steps.iter().position(|s| s.invocation == source).ok_or("unknown source")?;
    let targets = steps.iter().enumerate().skip(at + 1)
        .filter_map(|(i, s)| s.pick.is_none().then_some(i as u32)).collect::<Vec<_>>();
    writeln!(out, "Which later attempts list {source} directly?\nJournal {}", workflow.revision)?;
    if targets.is_empty() {
        writeln!(out, "No later attempts at this revision.")?;
    } else {
        let (index, roles) = declared_inputs(workflow, steps.len()-1, |i| i > at)?;
        let result = index.occurrences(index.head(), &[at as u32], &targets, false)?;
        let rows = result.matches.unwrap();
        writeln!(out, "{} direct uses in {} attempts · {} later attempts · {} capture gaps",
                 result.counts[0].1, rows.len(), targets.len(), result.unknown.len())?;
        for (target, hits) in rows {
            for (_, pos, label) in hits {
                writeln!(out, "  {} · position {} · {}", steps[target as usize].invocation,
                         pos+1, roles[label as usize-1])?;
            }
        }
        for (target, _) in result.unknown {
            writeln!(out, "  {} · unknown inputs", steps[target as usize].invocation)?;
        }
    }
    if workflow.opaque != 0 { writeln!(out, "{} unrecognized extensions.", workflow.opaque)?; }
    writeln!(out, "Declared context then files. Indirect routes and provider delivery are outside this check.")?;
    Ok(())
}

fn show_bypass(out: &mut dyn Write, workflow: &Workflow, [source, handoff, target]: [Id; 3]) -> Result<()> {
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
    writeln!(out, "How could {source} reach {target}?\nJournal {}", workflow.revision)?;
    for (name, path) in [("Through", through), ("Around", around)] {
        writeln!(out, "{name} handoff {handoff}")?;
        if path.ids.is_empty() {
            writeln!(out, "  No recorded path at this revision.")?;
            continue;
        }
        writeln!(out, "  {source}")?;
        for (&id, &role) in path.ids[1..].iter().zip(&path.labels) {
            writeln!(out, "  → {} → {}", roles[role as usize - 1], steps[id as usize].invocation)?;
        }
    }
    let gaps = steps.iter().filter(|s| s.gap).count();
    if gaps > 0 { writeln!(out, "Capture gaps in this journal · {gaps}. Tracing stops at a gap.")?; }
    if workflow.opaque != 0 { writeln!(out, "{} unrecognized extensions.", workflow.opaque)?; }
    if workflow.has_picks() { writeln!(out, "Each pick counts as one input. Tracing stops at the pick.")?; }
    writeln!(out, "Each path shown is a shortest chain of declared inputs. Provider delivery and influence remain unknown.")?;
    Ok(())
}

fn show_origins(out: &mut dyn Write, workflow: &Workflow, left: usize, right: usize) -> Result<()> {
    let (index, roles) = declared_inputs(workflow, left.max(right), |i| i == left || i == right)?;
    let pair = [(left as u32, right as u32)];
    match index.input_diffs(index.head(), &pair)?.pop().flatten() {
        Some(diff) if diff.change != "same" => {
            writeln!(out, "First difference in declared inputs · position {} (context then files)", diff.prefix + 1)?;
            for (side, window) in [("First", diff.left), ("Second", diff.right)] {
                if let Some((id, role)) = window.first {
                    let step = &workflow.steps[id as usize];
                    writeln!(out, "  {side} · {} {}", roles[role as usize - 1], step.invocation)?;
                } else {
                    writeln!(out, "  {side} · no input in the changed interval")?;
                }
            }
            if diff.suffix > 0 { writeln!(out, "  Matching inputs at the end · {}", diff.suffix)?; }
        }
        Some(_) => writeln!(out, "Declared input order and roles match.")?,
        None => writeln!(out, "Declared input comparison incomplete.")?,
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
    writeln!(out, "Declared dependencies, including earlier steps")?;
    for (i, label) in ["First only", "Second only", "Both"].iter().enumerate() {
        let latest = example[i].map(|id| format!(" · latest {id}")).unwrap_or_default();
        writeln!(out, "  {label} · {}{latest}", counts[i])?;
    }
    if let Some((indirect, id, (a, b))) = witness {
        writeln!(out, "One shared input took different routes · {id}")?;
        writeln!(out, "  First · {a}\n  Second · {b}")?;
        if let Some((via, to)) = indirect {
            writeln!(out, "  Trace the indirect route in this journal with --bypass {id} {} {}",
                     workflow.steps[via as usize].invocation, workflow.steps[to].invocation)?;
        }
    }
    if !origins.stops.is_empty() {
        writeln!(out, "Incomplete records where tracing stopped · {}", origins.stops.len())?;
    }
    Ok(())
}

pub fn run(args: &[&str]) -> Result<()> {
    if args == ["--stdio"] { return stream(io::stdin().lock(), io::stdout().lock()); }
    to_reader(|out| report(args, out))
}

/// Only stdout may lose a reader. Mark it closed at the actual write
/// or flush, before a JSON encoder can wrap the error. Continue running
/// the report so verification, file errors and command status still count.
enum StdoutWriter<W> {
    Open(W),
    ReaderLeft,
}

impl<W> StdoutWriter<W> {
    fn send<T>(&mut self, skipped: T, send: impl FnOnce(&mut W) -> io::Result<T>) -> io::Result<T> {
        if let Self::Open(writer) = self {
            match send(writer) {
                Err(e) if e.kind() == io::ErrorKind::BrokenPipe => *self = Self::ReaderLeft,
                result => return result,
            }
        }
        Ok(skipped)
    }
}

impl<W: Write> Write for StdoutWriter<W> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.send(bytes.len(), |writer| writer.write(bytes))
    }

    fn flush(&mut self) -> io::Result<()> {
        self.send((), Write::flush)
    }
}

/// Only a closed output reader is harmless. Errors on another pipe still count.
pub(crate) fn stdout() -> impl Write { StdoutWriter::Open(io::stdout().lock()) }

pub(crate) fn to_reader(report: impl FnOnce(&mut dyn Write) -> Result<()>) -> Result<()> {
    let mut out = io::BufWriter::with_capacity(1 << 16, stdout());
    report(&mut out)?;
    Ok(out.flush()?)
}

/// One step as `--json` prints it. A JSON object built as a tree prints its keys sorted, and
/// that is the order the export has always had: declare the fields here in the order of their
/// names, at every level, and a row goes to the writer without a tree. A start has the four
/// optional fields, null when unknown; no other row has them.
#[derive(Serialize)]
struct Row<'a> {
    #[serde(skip_serializing_if = "Option::is_none")]
    alternative: Option<Value>,
    #[serde(skip_serializing_if = "Option::is_none")]
    base: Option<Option<&'a Oid>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    client: Option<Option<Client>>,
    context: &'a [Id],
    conversation: Option<Predecessor>,
    experiment: Option<&'a str>,
    files: &'a [Id],
    gap: bool,
    id: Id,
    #[serde(skip_serializing_if = "Option::is_none")]
    instructions: Option<Option<String>>,
    outcome: Option<Outcome>,
    output: Option<String>,
    /// A pick is rare and nested three deep: it still goes through a tree.
    pick: Option<Value>,
    session: Option<Id>,
    #[serde(skip_serializing_if = "Option::is_none")]
    started_ms: Option<u64>,
}

#[derive(Serialize)]
struct Predecessor {
    also_used: bool,
    previous: Id,
}

#[derive(Serialize)]
struct Export<'a, R> {
    #[serde(skip_serializing_if = "Option::is_none")]
    first: Option<&'a str>,
    opaque: usize,
    records: R,
    revision: &'a str,
    schema: &'static str,
}

/// The rows of an export, each made as it is written.
struct Rows<F>(usize, F);

impl<'a, F: Fn(usize) -> Row<'a>> Serialize for Rows<F> {
    fn serialize<S: Serializer>(&self, serializer: S) -> std::result::Result<S::Ok, S::Error> {
        serializer.collect_seq((0..self.0).map(&self.1))
    }
}

fn report(mut args: &[&str], out: &mut dyn Write) -> Result<()> {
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
                    writeln!(out, "No recorded attempts. Record a command with itl run -- PROGRAM [ARGS...]")?;
                    writeln!(out, "To try a synthetic history separately, run itl demo first-review")?;
                    return Ok(());
                }
                result => result?,
            }
        }
    };
    let head = at.unwrap_or(&history.head().sha256);
    // Client and base are resolved at this same committed boundary: the view is the one the
    // workflow was projected with.
    let (workflow, index) = Workflow::at_with_view(&history, head)?;
    if let Some(triple) = bypass {
        return show_bypass(out, &workflow, triple);
    }
    if let Some(source) = source {
        if export || !ids.is_empty() { return Err("use --source without --json or a comparison pair".into()); }
        return show_source(out, &workflow, source);
    }
    let view = index.state(0).unwrap();
    let kind = kinds(view, &history, index.next_offset());
    // Check every step against the view, in order, before any row is written.
    let mut starts = view.invocations();
    let mut started = Vec::with_capacity(workflow.steps.len());
    for step in &workflow.steps {
        started.push(if step.session.is_some() {
            Some(starts.next().filter(|s| s.id == step.invocation).ok_or("journal start mismatch")?)
        } else {
            if questions && step.pick.is_none() { return Err("missing selection".into()); }
            None
        });
    }
    let row = |i: usize| {
        let step = &workflow.steps[i];
        let mut row = Row {
            alternative: None, base: None, client: None, context: &step.context,
            conversation: step.conversation.map(|c| Predecessor { also_used: c.also_used, previous: c.previous }),
            experiment: step.request.as_deref(), files: &step.inputs, gap: step.gap, id: step.invocation,
            instructions: None, outcome: step.outcome, output: step.output.map(digest_hex),
            pick: step.pick.as_ref().map(|pick| json!(pick)), session: step.session, started_ms: None,
        };
        if let Some(start) = started[i] {
            row.client = Some(kind(start));
            row.base = Some(start.base.as_ref());
            row.started_ms = Some(start.at_ms);
            row.instructions = Some(start.instructions.map(digest_hex));
        } else if let (true, Some(pick)) = (questions, &step.pick) {
            // The verified pick seals the candidate list *and* which finishes
            // were visible then. Later completions in workflow must stay out.
            let order = match pick.order { Order::Earliest => Order::Listed, Order::Listed => Order::Earliest };
            let other = Selection { order, candidates: pick.candidates.iter().map(|c| c.candidate()).collect() };
            row.alternative = Some(json!({"order":order, "decision":other.decide()}));
        }
        row
    };
    if export {
        if !ids.is_empty() { return Err("--json exports the entire visible inventory".into()); }
        // Invocation IDs are scoped to a stream. Do not align two
        // unrelated worktrees just because a caller reused --once IDs.
        let first = match questions {
            true => Some(history.groups().next().ok_or("no recorded groups")?.1.head().sha256.as_str()),
            false => None,
        };
        let schema = if questions { "itl-inference-questions/v1" } else { "itl-inference-local/v1" };
        let records = Rows(workflow.steps.len(), row);
        serde_json::to_writer(&mut *out, &Export { first, opaque: workflow.opaque, records, revision: head, schema })?;
        writeln!(out)?;
        return Ok(());
    }
    // The comparison reads two rows by name.
    let row = |i: usize| serde_json::to_value(row(i));
    let attempts = (0..workflow.steps.len()).filter(|&i| workflow.steps[i].pick.is_none()).collect::<Vec<_>>();
    let find = |id: &Id| attempts.iter().copied().find(|&i| workflow.steps[i].invocation == *id).ok_or("unknown invocation");
    let (left, right) = match ids.as_slice() {
        [] if attempts.len() >= 2 => (attempts[attempts.len()-2], attempts[attempts.len()-1]),
        [] => {
            if let Some(&i) = attempts.first() {
                let a = row(i)?;
                writeln!(out, "One attempt · {}\nJournal {head}", a["id"])?;
                writeln!(out, "Starting commit {} · client {} · declared context {}", a["base"], a["client"], a["context"])?;
                writeln!(out, "Declared file producers {} · output bytes {}", a["files"], a["output"])?;
                writeln!(out, "Capture gap {} · outcome {} · provider request unobserved", a["gap"], a["outcome"])?;
            } else {
                writeln!(out, "No recorded attempts at this revision. Try itl demo first-review separately.")?;
            }
            writeln!(out, "Compare two starts after recording another with itl run -- PROGRAM [ARGS...]")?;
            return Ok(());
        }
        [a, b] => (find(a)?, find(b)?),
        _ => return Err("expected two invocation IDs or neither".into()),
    };
    let (a, b) = (row(left)?, row(right)?);
    writeln!(out, "What changed between these attempts?\n{} → {}\nJournal {head}", a["id"], b["id"])?;
    for (key, label) in [("client","Client"), ("base","Starting commit"), ("instructions","Instruction bytes"),
        ("session","Local session"), ("context","Declared context"),
        ("conversation","Conversation predecessor"), ("files","Declared file producers"),
        ("experiment","Experiment plan"), ("output","Output bytes"), ("outcome","Process outcome")] {
        match (&a[key], &b[key]) {
            (Value::Null, Value::Null) if key == "conversation" => (),
            (x, y) if key == "conversation" && x != y => writeln!(out, "  {label} · changed  {x} → {y}")?,
            (Value::Null, _) | (_, Value::Null) => writeln!(out, "  {label} · unknown")?,
            (x, y) if x == y => writeln!(out, "  {label} · same")?,
            (x, y) => writeln!(out, "  {label} · changed  {x} → {y}")?,
        }
    }
    show_origins(out, &workflow, left, right)?;
    if a["gap"] == true || b["gap"] == true { writeln!(out, "Capture gap reported.")?; }
    if workflow.opaque != 0 { writeln!(out, "{} unrecognized extensions.", workflow.opaque)?; }
    writeln!(out, "The wrapper did not observe the model, provider request or sampling. The cause remains open.")?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_closed_stdout_is_quiet_for_lines_json_and_flushes() {
        struct Fails { kind: io::ErrorKind, on_flush: bool }
        impl Write for Fails {
            fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
                if self.on_flush { Ok(bytes.len()) } else { Err(self.kind.into()) }
            }
            fn flush(&mut self) -> io::Result<()> { Err(self.kind.into()) }
        }

        let line = |out: &mut dyn Write| -> Result<()> { Ok(writeln!(out, "a line")?) };
        let export = |out: &mut dyn Write| -> Result<()> {
            Ok(serde_json::to_writer(out, &json!({"records": []}))?)
        };
        for report in [line, export] {
            for on_flush in [false, true] {
                let broken = || Fails { kind: io::ErrorKind::BrokenPipe, on_flush };
                let mut out = StdoutWriter::Open(broken());
                report(&mut out).unwrap();
                out.flush().unwrap();
                assert!(matches!(out, StdoutWriter::ReaderLeft));

                // A different write or flush must fail, even with the
                // same error kind inside the report or the JSON encoder.
                assert!(to_reader(|_| {
                    let mut file = broken();
                    report(&mut file)?;
                    Ok(file.flush()?)
                }).is_err());
                let mut full = StdoutWriter::Open(Fails { kind: io::ErrorKind::StorageFull, on_flush });
                assert!(report(&mut full).and_then(|()| Ok(full.flush()?)).is_err());
            }
        }
        assert!(to_reader(|_| Err("invalid revision".into())).is_err());
    }

    #[test]
    fn an_export_prints_its_keys_in_the_order_a_tree_of_values_would() {
        // The export was built as a tree, which prints every object's keys sorted. A field declared
        // out of that order here, or under another name, would change what a reader receives.
        let ids = [Id(1), Id(2)];
        let base: Oid = serde_json::from_value(json!("a".repeat(40))).unwrap();
        let bare = |id| Row {
            alternative: None, base: None, client: None, context: &[], conversation: None, experiment: None,
            files: &[], gap: false, id: Id(id), instructions: None, outcome: None, output: None, pick: None,
            session: None, started_ms: None,
        };
        let full = Row {
            alternative: Some(json!({"order": "Listed", "decision": "Unknown"})), base: Some(Some(&base)),
            client: Some(Some(Client::Codex)), context: &ids,
            conversation: Some(Predecessor { also_used: true, previous: Id(1) }), experiment: Some("plan"),
            files: &ids, gap: true, instructions: Some(Some("00".repeat(32))), outcome: Some(Outcome::Exit(0)),
            output: Some("11".repeat(32)), pick: Some(json!({"id": "x", "before": "y"})), session: Some(Id(4)),
            started_ms: Some(5), ..bare(3)
        };
        assert_eq!(serde_json::to_string(&bare(3)).unwrap(), concat!(
            r#"{"context":[],"conversation":null,"experiment":null,"files":[],"gap":false,"#,
            r#""id":"00000000000000000000000000000003","outcome":null,"output":null,"pick":null,"session":null}"#));
        let started = Row { base: Some(None), client: Some(None), instructions: Some(None), started_ms: Some(0), ..bare(3) };
        for row in [full, started] {
            let tree = serde_json::to_value(&row).unwrap();
            assert_eq!(serde_json::to_string(&row).unwrap(), tree.to_string());
            assert_eq!(tree.as_object().unwrap().len(), if tree["alternative"].is_null() { 14 } else { 15 });
        }
        for first in [None, Some("f")] {
            let export = Export { first, opaque: 1, records: Rows(2, |i| bare(i as u128)), revision: "r", schema: "s" };
            let tree = serde_json::to_value(&export).unwrap();
            assert_eq!(serde_json::to_string(&export).unwrap(), tree.to_string());
            assert_eq!((tree["records"].as_array().unwrap().len(), tree["first"].is_null()), (2, first.is_none()));
        }
    }
}
