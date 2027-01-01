//! A recovery view of exactly the observations behind itl-tools/v1.
//! Finish offsets order observations, never attempts, retries or causes.
use super::{opencode, Call, Id, Outcome, Process, Report, Turn, Usage};
use crate::Result;
use std::{collections::BTreeMap, io::Write};

#[derive(Clone, Copy)]
struct Entry<'a> {
    process: &'a Process<'a>,
    number: usize,
    turn: &'a Turn,
    call: &'a Call,
}

fn wrapper(process: &Process) -> String {
    let outcome = process.outcome.map_or_else(|| "unknown".to_owned(), |o| format!("{o:?}"));
    format!("{}  ·  wrapper {outcome}", process.id)
}

fn plural(n: usize) -> &'static str { if n == 1 { "" } else { "s" } }

fn context(process: &Process, number: usize, turn: &Turn) -> String {
    let agent = if turn.subagent { " subagent" } else { "" };
    format!("{}  ·  {} {}{agent} turn {number}", wrapper(process), turn.source, turn.basis)
}

impl Entry<'_> {
    fn completion_only(&self) -> bool {
        // Native OpenCode emits a single tool_use at completion. Its
        // checkpoint format instead records paired tool_start/tool_end.
        self.turn.source == opencode::IMPORT && self.turn.operation.is_none() && self.call.start.is_none()
    }

    fn error(&self) -> bool {
        self.call.status == Some("failed") || self.call.exit.is_some_and(|n| n != 0)
    }

    fn print(&self, out: &mut impl Write, suffix: &str, label: &str) -> Result<()> {
        let call = self.call;
        let status = match call.finish {
            None => "missing finish",
            Some(_) => call.status.unwrap_or("unknown status"),
        };
        write!(out, "{label}{}  {status}", call.name)?;
        if let Some(code) = call.exit { write!(out, "  exit {code}")?; }
        if self.completion_only() { write!(out, "  completion only")?; }
        else if call.start.is_none() { write!(out, "  missing start")?; }
        writeln!(out, "  ·  {}", context(self.process, self.number, self.turn))?;
        let event = call.finish.or(call.start).ok_or("missing tool reference")?;
        writeln!(out, "    → itl events inspect {event}{suffix}")?;
        Ok(())
    }
}

#[derive(Default)]
struct Tokens {
    known: Option<u128>,
    unknown_turns: usize,
}

impl Tokens {
    fn add(&mut self, complete: Option<u64>, subtotal: Option<u64>) {
        if complete.is_none() { self.unknown_turns += 1; }
        // A complete total and its known subtotal describe the same steps.
        if let Some(n) = complete.or(subtotal) { *self.known.get_or_insert(0) += u128::from(n); }
    }

    fn show(&self) -> String {
        match (self.known, self.unknown_turns) {
            (Some(n), 0) => n.to_string(),
            (Some(n), missing) => format!("? ({n} known, {missing} turn{} incomplete)", plural(missing)),
            (None, _) => "?".into(),
        }
    }
}

#[derive(Default)]
struct Group {
    turns: usize,
    measured: usize,
    steps: u128,
    incomplete: u128,
    missing: u128,
    input: Tokens,
    writes: Tokens,
    reads: Tokens,
    output: Tokens,
    reasoning: Tokens,
}

impl Group {
    fn add(&mut self, usage: Option<&Usage>) {
        self.turns += 1;
        let (all, known) = match usage.filter(|u| u.steps > 0) {
            Some(u) => {
                self.measured += 1;
                self.steps += u.steps as u128;
                self.incomplete += u.incomplete_steps as u128;
                self.missing += u.steps_without_usage as u128;
                (u.counts, u.known_usage)
            }
            None => Default::default(),
        };
        self.input.add(all.input_tokens, known.input_tokens);
        self.writes.add(all.cache_creation_input_tokens, known.cache_creation_input_tokens);
        self.reads.add(all.cache_read_input_tokens, known.cache_read_input_tokens);
        self.output.add(all.output_tokens, known.output_tokens);
        self.reasoning.add(all.reasoning_output_tokens, known.reasoning_output_tokens);
    }

    fn print(&self, out: &mut impl Write) -> Result<()> {
        if self.measured == 0 {
            writeln!(out, "{} turn{}  ·  usage unavailable", self.turns, plural(self.turns))?;
        } else {
            writeln!(out, "step records in {}/{} turn{}  ·  {} step{}, {} incomplete, {} without usage",
                self.measured, self.turns, plural(self.turns), self.steps, if self.steps == 1 { "" } else { "s" },
                self.incomplete, self.missing)?;
            writeln!(out, "  Tokens  fresh input {}  ·  cache writes {}  ·  cache reads {}  ·  output {}  ·  includes reasoning {}",
                self.input.show(), self.writes.show(), self.reads.show(), self.output.show(), self.reasoning.show())?;
        }
        Ok(())
    }
}

fn gaps(process: &Process, suffix: &str, out: &mut impl Write) -> Result<()> {
    if process.gap || process.outcome != Some(Outcome::Exit(0)) {
        let gap = if process.gap { "  ·  recording gap" } else { "" };
        writeln!(out, "Process  {}{gap}", wrapper(process))?;
    }
    if let Some(event) = process.details.capture_failure {
        writeln!(out, "Capture failed  {}  → itl events inspect {event}{suffix}", wrapper(process))?;
    }
    if process.details.turns.is_empty() {
        writeln!(out, "No recorded turn  {}  → itl show {} --tools --json{suffix}", wrapper(process), process.id)?;
    }
    for (index, turn) in process.details.turns.iter().enumerate() {
        if let Some(stop) = &turn.interruption {
            let limit = if turn.binding.is_none() && !turn.calls.is_empty() { "  ·  tools observed on the process only" } else { "" };
            writeln!(out, "Observation interrupted at {}  ·  outcome unknown{limit}  ·  {}  → itl events inspect {}{suffix}",
                stop.stage, context(process, index + 1, turn), stop.event)?;
        } else if !matches!(turn.outcome, Some("completed" | "success")) || turn.exit.is_some_and(|n| n != 0) {
            write!(out, "Turn {}  ·  {}", turn.outcome.unwrap_or("outcome unknown"), context(process, index + 1, turn))?;
            if let Some(code) = turn.exit { write!(out, "  child exit {code}")?; }
            if let Some(event) = turn.result.or(turn.binding).or(turn.supplied).or(turn.selection) {
                write!(out, "  → itl events inspect {event}{suffix}")?;
            }
            writeln!(out)?;
        }
        if turn.skipped_foreign > 0 {
            writeln!(out, "{} foreign tool updates excluded  ·  {}", turn.skipped_foreign, context(process, index + 1, turn))?;
        }
    }
    Ok(())
}

pub(super) fn print(report: &Report, selected: Id, suffix: &str, out: &mut impl Write) -> Result<()> {
    // Pin every inspection, including a live request. Keep the existing
    // quoting of an offline directory and avoid doubling an explicit pin.
    let pin = report.head.as_deref().ok_or("no recorded history")?;
    let pinned = if suffix.starts_with(" --at ") { suffix.to_owned() } else { format!(" --at {pin}{suffix}") };
    let mut groups = BTreeMap::<_, Group>::new();
    let (mut exceptions, mut successes) = (vec![], vec![]);
    let (mut failed, mut cancelled, mut unknown, mut unfinished) = (0, 0, 0, 0);
    let (mut missing_start, mut completion_only, mut turns, mut empty) = (0, 0, 0, 0);
    for process in &report.invocations {
        if process.details.turns.is_empty() { empty += 1; }
        for (i, turn) in process.details.turns.iter().enumerate() {
            turns += 1;
            groups.entry((turn.source, turn.basis)).or_default().add(turn.usage.as_ref());
            for call in &turn.calls {
                let entry = Entry { process, number:i + 1, turn, call };
                let orphan = call.start.is_none() && !entry.completion_only();
                if orphan { missing_start += 1; }
                if entry.completion_only() { completion_only += 1; }
                if entry.error() { failed += 1; }
                if call.status == Some("cancelled") { cancelled += 1; }
                if call.finish.is_none() { unfinished += 1; }
                else if call.status.is_none() { unknown += 1; }
                if call.status == Some("completed") && !entry.error() && !orphan {
                    successes.push(entry);
                } else { exceptions.push(entry); }
            }
        }
    }
    writeln!(out, "Tool calls  {}  ·  {failed} failed or nonzero  ·  {cancelled} cancelled  ·  {} routine completion{}",
        successes.len() + exceptions.len(), successes.len(), plural(successes.len()))?;
    writeln!(out, "Evidence  {unknown} unknown status  ·  {unfinished} missing finish  ·  {missing_start} missing start  ·  {completion_only} completion only")?;
    // First observation is not finish order. A later success never cancels
    // an exception. Do not correlate calls by tool category or proximity.
    successes.sort_by_key(|e| e.call.finish_offset);
    exceptions.sort_by_key(|e| (!e.error(), e.call.status != Some("cancelled")));
    for entry in exceptions {
        entry.print(out, &pinned, "")?;
        if entry.error() || entry.call.status == Some("cancelled") {
            if let Some(offset) = entry.call.finish_offset {
                let next = successes.partition_point(|e| e.call.finish_offset <= Some(offset));
                if let Some(later) = successes.get(next) {
                    later.print(out, &pinned, "  Next recorded success  ·  ")?;
                }
            }
        }
    }
    for process in &report.invocations { gaps(process, &pinned, out)?; }
    let invocations = report.invocations.len();
    writeln!(out, "{invocations} invocation{}  ·  {turns} recorded turn{}  ·  {empty} invocation{} without a turn",
        plural(invocations), plural(turns), plural(empty))?;
    for ((source, basis), group) in groups {
        write!(out, "{source} {basis}  ·  ")?;
        group.print(out)?;
    }
    writeln!(out, "All tool details  → itl show {selected} --tools --json{pinned}")?;
    Ok(())
}
