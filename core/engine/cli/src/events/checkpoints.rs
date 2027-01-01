//! Metadata-only output of the offline transcript verifier. This is a
//! declaration by the caller, never a live binding or a native JSON stream.
use super::{stream::{Handle, Update}, usage::{Turns, Usage}};
use serde_json::{Map, Value};
use std::collections::HashSet;

#[derive(Default)]
pub(super) struct Parser {
    expected: usize,
    turns: Turns,
    opened: u64,
    pending: HashSet<u64>,
    terminal: bool,
    compact: bool,
    pub turns_seen: Vec<String>,
}

fn is_digest(text: &str) -> bool {
    text.len() == 64 && text.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

impl Parser {
    pub fn header(&mut self, client: &str, row: &Value, rest: &[u8]) -> Option<()> {
        let sha = itl_engine::digest_hex(itl_engine::sha256(rest));
        if row["type"] != "itl-offline-stream" || row["version"] != 1 || row["client"] != client
            || row["sha256"] != sha || !is_digest(row["checkpoint"].as_str()?) {
            return None;
        }
        self.expected = usize::try_from(row["turns"].as_u64()?).ok()?;
        (1..=itl_local::MAX_RECORDS).contains(&self.expected).then_some(())
    }

    pub fn read(&mut self, row: &Value, line: usize) -> Option<Update> {
        if self.terminal || self.expected == 0 { return None; }
        match row["type"].as_str()? {
            "turn_start" => {
                self.compact = match row["operation"].as_str()? {
                    "prompt" => false,
                    "compact" => true,
                    _ => return None,
                };
                let turn = row["turn"].as_str().filter(|t| is_digest(t))?.to_owned();
                if self.turns_seen.contains(&turn) { return None; }
                self.turns_seen.push(turn);
                self.turns.begin(line)?;
                let usage: Usage = serde_json::from_value(row["usage"].clone()).ok()?;
                if usage.steps_without_usage > usage.incomplete_steps || usage.incomplete_steps > usage.steps
                    || usage.reported_cost_usd.is_some_and(|v| v < 0.0)
                    || usage.provider_cost_usd.is_some_and(|v| Some(v) != usage.reported_cost_usd) { return None; }
                *self.turns.usage()? = usage;
                self.turns.operation(if self.compact { "compact" } else { "prompt" })?;
                self.opened = 0;
                Some(Update::TurnEnd)
            }
            "tool_start" | "tool_end" if self.turns.active() && !self.compact => {
                let call = row["call"].as_u64()?;
                let opening = row["type"] == "tool_start";
                let (status, exit) = if opening {
                    if call != self.opened + 1 || !self.pending.insert(call) { return None; }
                    self.opened = call;
                    (None, None)
                } else {
                    if !self.pending.remove(&call) { return None; }
                    let status = super::stream::status(row.get("status"))?;
                    let exit = if row["exit"].is_null() { None } else { Some(row["exit"].as_i64()?) };
                    if status == "completed" && exit.is_some_and(|code| code != 0) { return None; }
                    (Some(status), exit)
                };
                Some(Update::Tool { name: "command_execution", handle: Some(Handle::Worker(call)),
                                    opening, status, exit })
            }
            "turn_end" => {
                let phase = row["phase"].as_str()?;
                let outcome = match phase {
                    "settled" if self.pending.is_empty() => "completed",
                    "cancelled" => "cancelled",
                    "failed" => "failed",
                    "running" if !self.compact => "unknown",
                    _ => return None,
                };
                // Only an unfinished request must be last. A cancelled or
                // failed request can leave tools open, local to that turn.
                self.terminal = phase == "running";
                self.pending.clear();
                self.turns.end(line, outcome)?;
                self.expected -= 1;
                Some(Update::TurnEnd)
            }
            _ => None,
        }
    }

    pub fn finish(&self, data: &mut Map<String, Value>) -> Option<&'static str> {
        if self.expected != 0 || self.turns.active() { return None; }
        data.insert("checkpoints".into(), true.into());
        self.turns.finish(data)
    }
}
