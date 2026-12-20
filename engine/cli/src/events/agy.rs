//! One agy print-mode turn. Conversation and step IDs are local matching
//! keys. Persist only categories, positions, status and explicit links.
use super::stream::{Handle, Update};
use serde_json::Value;

pub(super) const IMPORT: &str = "agy-stream";

// Keep the original name in the matching key. Two different operations
// in the same display category must never match each other.
const TOOLS: [(&str, &str); 8] = [
    ("run_command", "command_execution"),
    ("read_file", "file_read"), ("view_file", "file_read"),
    ("edit_file", "file_change"), ("replace_file_content", "file_change"),
    ("multi_replace_file_content", "file_change"),
    ("write_file", "file_change"), ("write_to_file", "file_change"),
];

fn error(row: &Value) -> bool {
    match &row["error"] {
        Value::Null | Value::Bool(false) => false,
        Value::String(s) => !s.is_empty(),
        Value::Object(o) => !o.is_empty(),
        Value::Array(a) => !a.is_empty(),
        _ => true,
    }
}

#[derive(Default)]
pub(super) struct Parser {
    pub(super) started: bool,
    conversation: Option<String>,
}

impl Parser {
    fn check_id(&mut self, row: &Value) -> Option<()> {
        if let Some(value) = row.get("conversation_id") {
            let id = value.as_str().filter(|s| !s.is_empty())?;
            if let Some(old) = &self.conversation {
                if id != old { return None; }
            } else {
                self.conversation = Some(id.to_owned());
            }
        }
        Some(())
    }

    pub(super) fn read(&mut self, row: &Value) -> Option<Update> {
        self.check_id(row)?;
        match row["event"].as_str()? {
            "init" if !self.started => {
                self.check_id(&row["init"])?;
                self.conversation.as_ref()?;
                self.started = true;
                Some(Update::Other)
            }
            "init" => None,
            _ if !self.started => None,
            "step_update" => {
                let step = &row["step_update"];
                self.check_id(step)?;
                if step["step_type"].as_str()? != "tool" { return Some(Update::Other); }
                let info = &step["tool_info"];
                let raw = step["tool_name"].as_str().or_else(|| info["name"].as_str())?;
                if info.get("name").is_some_and(|name| name != raw) { return Some(Update::Other); }
                let Some((operation, name)) = TOOLS.into_iter().find(|(op, _)| *op == raw)
                    else { return Some(Update::Other) };
                let status = match step["state"].as_str()? {
                    "ACTIVE" => None,
                    "CANCELED" => Some("cancelled"),
                    "DONE" if !error(info) => Some("completed"),
                    "DONE" | "ERROR" => Some("failed"),
                    _ => return Some(Update::Other),
                };
                let handle = step["step_index"].as_u64().map(|i| Handle::Agy(operation, i));
                Some(Update::Tool { name, handle, opening: status.is_none(), status, exit: None })
            }
            "result" => {
                let result = &row["result"];
                self.check_id(result)?;
                let outcome = match result["status"].as_str()? {
                    _ if error(result) => "failed",
                    "SUCCESS" => "completed",
                    "ERROR" => "failed",
                    "CANCELED" => "cancelled",
                    _ => "unknown",
                };
                Some(Update::Outcome(outcome))
            }
            _ => Some(Update::Other),
        }
    }
}
