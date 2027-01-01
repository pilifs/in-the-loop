//! Claude Code print mode, top-level messages only. A message can include
//! multiple calls or results. A result supplies an ID but no operation name.
use super::stream::{Handle, Update};
use serde::Serialize;
use serde_json::{Map, Value};
use std::collections::HashSet;

pub(super) const IMPORT: &str = "claude-stream";

const CATEGORIES: [(&str, &str); 13] = [
    ("Bash", "command_execution"),
    ("Read", "file_read"), ("Grep", "file_search"), ("Glob", "file_search"),
    ("Edit", "file_change"), ("Write", "file_change"), ("MultiEdit", "file_change"),
    ("NotebookEdit", "file_change"),
    ("Agent", "agent_call"), ("Task", "agent_call"),
    ("WebSearch", "web_search"), ("WebFetch", "web_fetch"),
    ("ToolSearch", "tool_search"),
];

pub(super) fn category(name: &str, background: bool) -> &'static str {
    if matches!(name, "Bash" | "Task" | "Agent") && background {
        return "background_dispatch";
    }
    if name.starts_with("mcp__") { return "mcp_tool_call"; }
    CATEGORIES.iter().find(|(op, _)| *op == name).map_or("tool", |&(_, kind)| kind)
}

pub(super) fn tool(value: Option<&Value>) -> Option<&'static str> {
    let name = value?.as_str()?;
    CATEGORIES.iter().map(|&(_, kind)| kind).chain(["mcp_tool_call", "background_dispatch", "tool"]).find(|&kind| kind == name)
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Turn {
    init_line: usize,
    result_line: Option<usize>,
    outcome: &'static str,
}

#[derive(Default)]
pub(super) struct Parser {
    session: Option<String>,
    turns: Vec<Turn>,
    tasks: HashSet<String>,
    notified: bool,
}

impl Parser {
    // One exec can produce several results. Only a notification for work
    // started on this stream can join a new init to the previous result.
    fn system(&mut self, row: &Value, line: usize, ended: bool) -> Option<()> {
        let task = || row["task_id"].as_str().filter(|s| !s.is_empty());
        match row["subtype"].as_str() {
            Some("init") => {
                if row.get("session_id").is_none() || self.turns.len() >= itl_local::MAX_RECORDS
                    || (!self.turns.is_empty() && !(ended && self.notified)) { return None; }
                self.notified = false;
                self.turns.push(Turn { init_line: line, result_line: None, outcome: "unknown" });
            }
            Some("task_started") if !self.turns.is_empty() && !ended => {
                if let Some(id) = task() {
                    if self.tasks.len() >= itl_local::MAX_RECORDS { return None; }
                    self.tasks.insert(id.to_owned());
                }
            }
            Some("task_notification") => {
                if task().is_some_and(|id| self.tasks.remove(id)) && ended {
                    self.notified = true;
                }
            }
            Some("task_progress" | "task_updated" | "background_tasks_changed") => {}
            _ if ended => return None,
            _ => {}
        }
        Some(())
    }

    pub(super) fn read(&mut self, row: &Value, line: usize, updates: &mut Vec<(Option<usize>, Update)>) -> Option<()> {
        let kind = row["type"].as_str()?;
        // Like the factory turn clock, count the delegating call only. A
        // subagent's session, result and tool IDs belong to another scope.
        if !row["parent_tool_use_id"].is_null() {
            row["parent_tool_use_id"].as_str().filter(|s| !s.is_empty())?;
            return Some(());
        }
        if row.get("client").is_some_and(|client| client != "claude") { return None; }
        if let Some(value) = row.get("session_id") {
            let id = value.as_str().filter(|s| !s.is_empty())?;
            if let Some(old) = &self.session {
                if id != old { return None; }
            } else {
                self.session = Some(id.to_owned());
            }
        }
        let ended = self.turns.last().is_some_and(|t| t.result_line.is_some());
        match kind {
            "system" => return self.system(row, line, ended),
            // Manual compaction can contact the model before the first init.
            "rate_limit_event" => {}
            _ if ended || self.turns.is_empty() => return None,
            "result" => {
                let failed = row.get("is_error").map_or(Some(false), Value::as_bool)?;
                let outcome = match row["subtype"].as_str()? {
                    _ if failed => "failed",
                    "success" => "completed",
                    s if s == "error" || s.starts_with("error_") => "failed",
                    _ => "unknown",
                };
                let turn = self.turns.last_mut()?;
                turn.result_line = Some(line);
                turn.outcome = outcome;
                updates.push((None, Update::TurnEnd));
            }
            "assistant" | "user" => {
                let message = &row["message"];
                if message.get("role").is_some_and(|role| role != kind) { return None; }
                let content = &message["content"];
                if content.is_string() { return Some(()); }
                for (i, block) in content.as_array()?.iter().enumerate() {
                    let (id, name, opening, status) = match (kind, block["type"].as_str()?) {
                        ("assistant", "tool_use") =>
                            ("id", category(block["name"].as_str()?, block["input"]["run_in_background"] == true), true, None),
                        ("user", "tool_result") => {
                            let status = match block.get("is_error") {
                                Some(Value::Bool(true)) => Some("failed"),
                                Some(Value::Bool(false)) => Some("completed"),
                                Some(_) => return None,
                                None => None,
                            };
                            ("tool_use_id", "tool", false, status)
                        }
                        _ => continue,
                    };
                    if updates.len() >= itl_local::MAX_RECORDS - 2 { return None; }
                    let handle = block[id].as_str().filter(|s| !s.is_empty()).map(|s| Handle::Claude(s.to_owned()));
                    updates.push((Some(i + 1), Update::Tool { name, handle, opening, status, exit: None }));
                }
            }
            _ => {}
        }
        Some(())
    }

    // Preserve the exact single-turn edition for existing imports and
    // retries. The factory confirms one attempt against the entire digest.
    pub(super) fn finish(&self, data: &mut Map<String, Value>) -> Option<&'static str> {
        let first = self.turns.first()?;
        if self.turns.len() == 1 { return Some(first.outcome); }
        data.insert("turns".into(), serde_json::json!(self.turns));
        Some(if self.turns.iter().any(|t| t.outcome == "failed") { "failed" }
             else if self.turns.iter().all(|t| t.outcome == "completed") { "completed" }
             else { "unknown" })
    }
}
