//! One agy print-mode turn. Conversation and step IDs are local matching
//! keys. Persist only categories, positions, status and explicit links.
use super::stream::{Handle, Update};
use serde_json::Value;

pub(super) const IMPORT: &str = "agy-stream";

// Keep the original name in the matching key. Two different operations
// in the same display category must never match each other.
const TOOLS: [(&str, &str); 9] = [
    ("run_command", "command_execution"), ("manage_task", "manage_task"),
    ("read_file", "file_read"), ("view_file", "file_read"),
    ("edit_file", "file_change"), ("replace_file_content", "file_change"),
    ("multi_replace_file_content", "file_change"),
    ("write_file", "file_change"), ("write_to_file", "file_change"),
];

pub(super) fn category(raw: &str) -> Option<&'static str> {
    TOOLS.into_iter().map(|(_, name)| name).find(|&name| name == raw)
}

/// The category of one of agy's own tools.
pub(super) fn tool_kind(raw: &str) -> Option<&'static str> { TOOLS.into_iter().find(|(tool, _)| *tool == raw).map(|(_, kind)| kind) }

/// How a shell command ended. To agy one that ran is no error, whatever its exit status was. How it ended
/// stands in agy's own words above everything that the command printed.
pub(super) fn ended(result: Option<&str>) -> Option<&'static str> {
    // Before that, two lines say that the output is long, and one that the command went on in the background.
    const PREFACE: [&str; 3] = ["The tool's output was truncated due to being too long.",
                                "Here is a preview with the middle of the output truncated:", "Duration: "];
    let line = result?.lines().find(|line| !line.is_empty() && !PREFACE.iter().any(|own| line.starts_with(own)))?;
    // agy stopped it. A command that dies by a signal has an exit status.
    if line == "Command was terminated by signal or canceled." { return Some("cancelled"); }
    if line.starts_with("Command failed to run: ") { return Some("failed"); }
    let code: i64 = line.strip_prefix("Command exited with code ")?.strip_suffix('.')?.parse().ok()?;
    Some(if code == 0 { "completed" } else { "failed" })
}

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
    seen: bool,
    conversation: Option<String>,
    pub(super) confirmed: bool,
    pub(super) skipped_foreign: u32,
}

impl Parser {
    pub(super) fn read(&mut self, row: &Value) -> Option<Update> {
        let kind = row["event"].as_str()?;
        if (!self.seen && !matches!(kind, "init" | "step_update")) || (self.seen && kind == "init") {
            return None;
        }
        self.seen = true;
        let inner = match kind {
            "init" | "step_update" | "result" => &row[kind],
            _ => &Value::Null,
        };
        // Until a named init or a named result, step IDs are provisional.
        // A different tool can be isolated only after the init fixed the
        // conversation. Never let its index consume or mask a pending call.
        let mut foreign = false;
        for value in [&row["conversation_id"], &inner["conversation_id"]] {
            if value.is_null() { continue; }
            let id = value.as_str().filter(|s| !s.is_empty())?;
            if self.conversation.get_or_insert_with(|| id.to_owned()) != id {
                if !self.confirmed || kind != "step_update" || inner["step_type"] != "tool" {
                    return None;
                }
                foreign = true;
            }
        }
        if foreign {
            self.skipped_foreign += 1;
            return Some(Update::Other);
        }
        match kind {
            "init" => {
                self.confirmed = self.conversation.is_some();
                Some(Update::Other)
            }
            "step_update" => {
                let step = inner;
                if step["step_type"].as_str()? != "tool" { return Some(Update::Other); }
                let info = &step["tool_info"];
                let raw = step["tool_name"].as_str().or_else(|| info["name"].as_str())?;
                if info.get("name").is_some_and(|name| name != raw) { return Some(Update::Other); }
                let Some((operation, name)) = TOOLS.into_iter().find(|(op, _)| *op == raw)
                    else { return Some(Update::Other) };
                let state = step["state"].as_str()?;
                let status = match state {
                    "ACTIVE" => None,
                    "CANCELED" => Some("cancelled"),
                    "DONE" if operation == "run_command" && !error(info) => ended(info["output"].as_str()),
                    "DONE" if !error(info) => Some("completed"),
                    "DONE" | "ERROR" => Some("failed"),
                    _ => return Some(Update::Other),
                };
                let handle = step["step_index"].as_u64().map(|i| Handle::Agy(operation, i));
                Some(Update::Tool { name, handle, opening: state == "ACTIVE", status, exit: None })
            }
            "result" => {
                let result = inner;
                self.confirmed |= result["conversation_id"].is_string();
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
