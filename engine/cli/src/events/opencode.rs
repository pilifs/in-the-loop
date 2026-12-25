//! OpenCode 2.6.7 non-interactive JSON. The CLI emits a tool only after it ran.
//! A step can finish before another step, a background job or an execution error.
use super::{stream::Update, usage::Usage};
use serde_json::Value;
use std::collections::HashSet;

pub(super) const IMPORT: &str = "opencode-stream";

#[derive(Default)]
pub(super) struct Parser {
    session: Option<String>,
    started: HashSet<String>,
    ended: HashSet<String>,
    tools: HashSet<(String, String)>,
    pub usage: Usage,
}

fn category(name: &str) -> &'static str {
    match name {
        "shell" | "bash" => "command_execution",
        "read" => "file_read",
        "glob" | "grep" | "list" => "file_search",
        "write" | "edit" | "patch" | "apply_patch" | "multiedit" => "file_change",
        "task" | "subagent" => "agent_call",
        "webfetch" => "web_fetch",
        "websearch" => "web_search",
        _ => "tool",
    }
}

impl Parser {
    pub fn read(&mut self, row: &Value) -> Option<Update> {
        let kind = row["type"].as_str()?;
        let session = row["sessionID"].as_str()?;
        // A startup error can be the only event and have no native session yet.
        if session.is_empty() && kind != "error" { return None; }
        if self.session.get_or_insert_with(|| session.to_owned()) != session { return None; }
        match kind {
            "error" => {
                let error = row["error"].as_object()?;
                return Some(Update::Outcome(if error.get("type").and_then(Value::as_str) == Some("aborted") {
                    "cancelled"
                } else { "failed" }));
            }
            "retry" | "background_wait" => return Some(Update::Other),
            _ => {}
        }
        let part = &row["part"];
        if part["sessionID"] != session { return None; }
        let message = part["messageID"].as_str().filter(|s| !s.is_empty())?;
        let ty = part["type"].as_str()?;
        match (kind, ty) {
            ("step_start", "step-start") => {
                if self.ended.contains(message) || !self.started.insert(message.to_owned()) { return None; }
            }
            ("step_finish", "step-finish") => {
                if !self.ended.insert(message.to_owned()) { return None; }
                self.usage.opencode(part)?;
            }
            ("text", "text") | ("reasoning", "reasoning") => {}
            ("tool_use", "tool") => {
                let id = part["id"].as_str().filter(|s| !s.is_empty())?;
                if !self.tools.insert((message.to_owned(), id.to_owned())) { return None; }
                let name = category(part["tool"].as_str().filter(|s| !s.is_empty())?);
                let state = &part["state"];
                // The non-interactive renderer wraps the shell metadata with the content.
                let outer = &state["metadata"];
                let meta = outer.get("metadata").unwrap_or(outer);
                let shell = name == "command_execution";
                let exit = if shell { meta["exit"].as_i64() } else { None };
                let status = match state["status"].as_str()? {
                    "error" if meta["interrupted"] == true => Some("cancelled"),
                    "error" => Some("failed"),
                    "completed" if !shell => Some("completed"),
                    "completed" if meta["status"] == "running" => None,
                    "completed" if meta["killed"] == true || !meta["signal"].is_null() => Some("failed"),
                    "completed" => exit.map(|code| if code == 0 { "completed" } else { "failed" }),
                    _ => return None,
                };
                return Some(Update::Tool { name, handle: None, opening: false, status, exit });
            }
            _ => return None,
        }
        Some(Update::Other)
    }

    pub fn finish(&mut self) -> Option<()> {
        self.session.as_ref()?;
        for _ in self.started.difference(&self.ended) { self.usage.opencode(&Value::Null)?; }
        Some(())
    }
}
