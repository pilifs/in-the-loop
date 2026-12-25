//! Pi 1.11 JSON mode. One session header, one logical prompt, possibly
//! several model turns and retries. RPC replies and v3 session entries
//! have different identity and ordering rules and are never JSON-mode input.
use super::{stream::{Handle, Update}, usage::Turns};
use serde_json::Value;
use std::collections::HashSet;

pub(super) const IMPORT: &str = "pi-stream";

#[derive(Default)]
pub(super) struct Parser {
    session: Option<String>,
    started: bool,
    user: bool,
    prompt_open: bool,
    attempt: bool,
    assistant: bool,
    step_open: bool,
    last: Option<&'static str>,
    tools: HashSet<(String, bool)>,
    turns: Turns,
}

fn category(name: &str) -> &'static str {
    match name {
        "bash" => "command_execution",
        "read" => "file_read",
        "grep" | "find" | "ls" => "file_search",
        "write" | "edit" => "file_change",
        _ => "tool",
    }
}

impl Parser {
    fn reply(&mut self, msg: &Value) -> Option<()> {
        self.turns.usage()?.pi(&msg["usage"])?;
        self.assistant = true;
        self.step_open = false;
        self.last = match msg["stopReason"].as_str() {
            Some("stop") => Some("completed"),
            Some("error" | "length") => Some("failed"),
            Some("aborted") => Some("cancelled"),
            _ => None,
        };
        Some(())
    }

    pub fn read(&mut self, row: &Value, line: usize) -> Option<Update> {
        let kind = row["type"].as_str()?;
        if self.session.is_none() {
            if kind != "session" || row["version"] != 3 { return None; }
            self.session = Some(row["id"].as_str().filter(|s| !s.is_empty())?.to_owned());
            return Some(Update::Other);
        }
        if row.get("parentId").is_some() || row.get("command").is_some() { return None; }
        for key in ["sessionId", "sessionID"] {
            if let Some(value) = row.get(key) {
                if Some(value.as_str()?) != self.session.as_deref() { return None; }
            }
        }
        let message = &row["message"];
        match kind {
            "agent_start" if !self.attempt => {
                self.attempt = true;
                if self.turns.active() && self.started {
                    // A retry or follow-up within one settlement needs a
                    // fresh turn_start before it can accept another user.
                    self.user = true;
                    self.close_step()?;
                } else if !self.turns.active() {
                    self.turns.begin(line)?;
                }
                self.started = true;
                self.last = None;
                self.assistant = false;
                self.tools.clear();
                return Some(Update::TurnEnd);
            }
            "turn_start" if self.attempt => {
                self.close_step()?;
                self.user = false;
                self.prompt_open = false;
                self.assistant = false;
                self.step_open = true;
                self.last = None;
                self.tools.clear();
                return Some(Update::TurnEnd);
            }
            "message_start" | "message_end" if self.attempt => {
                let start = kind == "message_start";
                match message["role"].as_str()? {
                    "user" => {
                        if self.user || (start && self.prompt_open) { return None; }
                        self.user = !start;
                        self.prompt_open = start;
                    }
                    "assistant" if start => {
                        self.assistant = false;
                        self.step_open = true;
                        self.last = None;
                    }
                    "assistant" => {
                        if self.assistant { return None; }
                        self.reply(message)?;
                    }
                    "toolResult" if !start && !message["usage"].is_null() => self.turns.usage()?.pi(&message["usage"])?,
                    _ => {}
                }
            }
            "tool_execution_start" | "tool_execution_end" if self.attempt => {
                let opening = kind == "tool_execution_start";
                let id = row["toolCallId"].as_str().filter(|s| !s.is_empty())?;
                let tool = row["toolName"].as_str().filter(|s| !s.is_empty())?;
                if !self.tools.insert((id.to_owned(), opening)) { return None; }
                let status = if opening { None } else if row["isError"].as_bool()? {
                    Some("failed")
                } else { Some("completed") };
                return Some(Update::Tool { name: category(tool), opening, status, exit: None,
                    handle: Some(Handle::Pi(tool.to_owned(), id.to_owned())) });
            }
            "turn_end" if self.attempt => {
                // turn_end and agent_end repeat final messages. Count only a missing final observation.
                if !self.assistant && message["role"] == "assistant" { self.reply(message)?; }
                self.tools.clear();
                return Some(Update::TurnEnd);
            }
            "agent_end" if self.attempt => {
                self.attempt = false;
                if !self.assistant {
                    if let Some(last) = row["messages"].as_array().and_then(|items|
                        items.iter().rev().find(|m| m["role"] == "assistant")) {
                        self.reply(last)?;
                    }
                }
                if row["willRetry"] == true { self.last = None; }
            }
            "agent_settled" if self.started => {
                let status = if row["aborted"].as_bool()? { "cancelled" } else { self.last.unwrap_or("unknown") };
                self.close_step()?;
                self.turns.end(line, status)?;
                self.started = false;
                self.attempt = false;
                self.user = false;
                self.prompt_open = false;
                return Some(Update::TurnEnd);
            }
            "compaction_end" => {
                if row["result"].is_object() { self.turns.between(line)?.pi(&row["result"]["usage"])?; }
            }
            "entry_appended" if row["entry"]["type"] == "usage" => self.turns.between(line)?.pi(&row["entry"]["usage"])?,
            "message_start" | "message_end" if matches!(message["role"].as_str(), Some("custom" | "system")) => {}
            "auto_retry_end" if row["success"] == false => self.last = Some("failed"),
            "message_update" | "tool_execution_update" if self.attempt => {}
            "compaction_start" | "queue_update" | "entry_appended" | "session_info_changed"
            | "thinking_level_changed" | "auto_retry_start" | "auto_retry_end" | "summarization_retry_scheduled"
            | "summarization_retry_attempt_start" | "summarization_retry_finished" => {}
            _ => return None,
        }
        Some(Update::Other)
    }

    fn close_step(&mut self) -> Option<()> {
        if self.step_open { self.turns.usage()?.pi(&Value::Null)?; }
        self.step_open = false;
        Some(())
    }

    pub fn finish(&mut self, data: &mut serde_json::Map<String, Value>) -> Option<&'static str> {
        self.close_step()?;
        self.turns.finish(data)
    }
}
