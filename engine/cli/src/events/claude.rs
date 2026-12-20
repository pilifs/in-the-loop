//! Claude Code print mode, top-level messages only. A message can include
//! multiple calls or results. A result supplies an ID but no operation name.
use super::stream::{Handle, Update};
use serde_json::Value;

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

fn category(name: &str, input: &Value) -> &'static str {
    if matches!(name, "Bash" | "Task" | "Agent") && input["run_in_background"] == true {
        return "background_dispatch";
    }
    if name.starts_with("mcp__") { return "mcp_tool_call"; }
    CATEGORIES.iter().find(|(op, _)| *op == name).map_or("tool", |&(_, kind)| kind)
}

pub(super) fn tool(value: Option<&Value>) -> Option<&'static str> {
    let name = value?.as_str()?;
    CATEGORIES.iter().map(|&(_, kind)| kind).chain(["mcp_tool_call", "background_dispatch", "tool"]).find(|&kind| kind == name)
}

#[derive(Default)]
pub(super) struct Parser {
    session: Option<String>,
    pub(super) started: bool,
}

impl Parser {
    pub(super) fn read(&mut self, row: &Value, updates: &mut Vec<(Option<usize>, Update)>) -> Option<()> {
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
        match kind {
            "system" if row["subtype"] == "init" => {
                if self.started || row.get("session_id").is_none() { return None; }
                self.started = true;
            }
            // Lifecycle hooks can run before the main session starts.
            "system" => {}
            _ if !self.started => return None,
            "result" => {
                let failed = row.get("is_error").map_or(Some(false), Value::as_bool)?;
                let outcome = match row["subtype"].as_str()? {
                    _ if failed => "failed",
                    "success" => "completed",
                    s if s == "error" || s.starts_with("error_") => "failed",
                    _ => "unknown",
                };
                updates.push((None, Update::Outcome(outcome)));
            }
            "assistant" | "user" => {
                let message = &row["message"];
                if message.get("role").is_some_and(|role| role != kind) { return None; }
                let content = &message["content"];
                if content.is_string() { return Some(()); }
                for (i, block) in content.as_array()?.iter().enumerate() {
                    let (id, name, opening, status) = match (kind, block["type"].as_str()?) {
                        ("assistant", "tool_use") =>
                            ("id", category(block["name"].as_str()?, &block["input"]), true, None),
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
}
