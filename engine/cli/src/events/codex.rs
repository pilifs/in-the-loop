//! The caller supplies a Codex exec JSON stream. Ignore message contents.
use super::stream::{status, Handle, Update};
use serde_json::Value;

pub(super) const IMPORT: &str = "codex-exec";

pub(super) fn tool(value: Option<&Value>) -> Option<&'static str> {
    const TOOLS: [&str; 5] = ["command_execution", "mcp_tool_call", "collab_tool_call", "web_search", "file_change"];
    let name = value?.as_str()?;
    TOOLS.into_iter().find(|&t| t == name)
}

#[derive(Default)]
pub(super) struct Parser {
    thread: bool,
    pub(super) started: bool,
}

impl Parser {
    pub(super) fn read(&mut self, row: &Value) -> Option<Update> {
        let kind = row["type"].as_str()?;
        match kind {
            "thread.started" if !self.thread && !self.started => self.thread = true,
            "turn.started" if !self.started => self.started = true,
            "turn.completed" if self.started => return Some(Update::Outcome("completed")),
            "turn.failed" if self.started => return Some(Update::Outcome("failed")),
            "thread.started" | "turn.started" | "turn.completed" | "turn.failed" => return None,
            "item.started" | "item.completed" => {
                if !self.started { return None; }
                let item = &row["item"];
                item["type"].as_str()?;
                let Some(name) = tool(item.get("type")) else { return Some(Update::Other) };
                let handle = item["id"].as_str().filter(|s| !s.is_empty()).map(|s| Handle::Codex(name, s.to_owned()));
                return Some(Update::Tool { name, handle, opening: kind == "item.started",
                    status: status(item.get("status")), exit: item["exit_code"].as_i64() });
            }
            // A transient error can precede a completed turn.
            _ => {}
        }
        Some(Update::Other)
    }
}
