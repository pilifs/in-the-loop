//! What Claude Code tells its hooks, and the little that itl keeps of it. No prompt, answer, command,
//! path, name or output gets past this file. IDs leave it only as private handles.
use super::{handle, Report};
use crate::events::claude::category;
use serde::de::DeserializeOwned;
use serde_json::{value::RawValue, Map};
use std::collections::HashMap;

/// Each hook that itl asks for, and what its call means.
pub const HOOKS: [(&str, &str); 13] = [
    ("SessionStart", "SessionStarted"), ("SessionEnd", "SessionEnded"),
    ("UserPromptSubmit", "PromptSubmitted"),
    ("PreToolUse", "ToolStarted"), ("PostToolUse", "ToolFinished"), ("PostToolUseFailure", "ToolFinished"),
    ("SubagentStart", "SubagentStarted"), ("SubagentStop", "SubagentStopped"),
    ("PreCompact", "CompactionStarted"), ("PostCompact", "CompactionFinished"),
    ("Stop", "TurnStopped"), ("StopFailure", "TurnFailed"), ("Interrupt", "TurnInterrupted"),
];

/// The first Claude Code that knows all of [HOOKS]. An older one can refuse the whole settings file
/// over a name it does not know, and the user's permission rules with it.
pub const OLDEST: [u32; 3] = [2, 1, 335];

/// The fields of one call. Each is read on its own, so that a field of an unexpected type costs only itself.
struct Call<'a>(HashMap<String, &'a RawValue>);

impl Call<'_> {
    fn get<T: DeserializeOwned>(&self, name: &str) -> Option<T> { serde_json::from_str(self.0.get(name)?.get()).ok() }

    fn text(&self, name: &str) -> Option<String> { self.get(name).filter(|text: &String| !text.is_empty()) }

    /// One of the known words, never the client's own text.
    fn word(&self, name: &str, known: &[&'static str]) -> &'static str {
        let text = self.text(name);
        known.iter().find(|word| Some(**word) == text.as_deref()).copied().unwrap_or("unknown")
    }

    /// A field inside an object. The object can be large, or not an object at all.
    fn within(&self, name: &str, field: &str) -> bool {
        self.0.get(name).and_then(|raw| serde_json::from_str::<HashMap<String, &RawValue>>(raw.get()).ok())
            .is_some_and(|fields| fields.get(field).is_some_and(|value| value.get() == "true"))
    }
}

pub fn read(json: &[u8]) -> Option<Report> {
    let call = Call(serde_json::from_slice(json).ok()?);
    let hook = call.text("hook_event_name")?;
    let (hook, kind) = HOOKS.into_iter().find(|(name, _)| *name == hook)?;
    let session = super::session("claude", &call.text("session_id")?);
    let within = |what: &str, id: &str| handle(&[what, &session.to_string(), id]);
    let mut data = Map::new();
    for (field, name) in [("turn", "prompt_id"), ("agent", "agent_id")] {
        if let Some(id) = call.text(name) { data.insert(field.into(), within(field, &id).to_string().into()); }
    }
    let mut key = None;
    match kind {
        "PromptSubmitted" => {
            // Two hook registrations can deliver the same prompt. Without
            // the client's ID there is no basis for combining submissions.
            key = data.get("turn").and_then(|turn| turn.as_str()).map(|turn| format!("{turn}/prompt"));
        }
        "SessionStarted" => {
            // A compacted conversation starts again in the same process. Its own hooks report that.
            if call.word("source", &["compact"]) == "compact" { return None; }
            data.insert("mode".into(), call.word("source", &["startup", "resume", "clear", "fork"]).into());
        }
        "SessionEnded" => {
            let reasons = ["clear", "resume", "logout", "prompt_input_exit", "other"];
            data.insert("reason".into(), call.word("reason", &reasons).into());
        }
        "CompactionStarted" | "CompactionFinished" => {
            data.insert("trigger".into(), call.word("trigger", &["auto", "manual"]).into());
        }
        "ToolStarted" | "ToolFinished" => {
            let background = call.within("tool_input", "run_in_background");
            data.insert("tool".into(), category(&call.text("tool_name")?, background).into());
            if kind == "ToolFinished" {
                // Claude Code reports a failure through a hook of its own. The other one means success.
                let status = match hook {
                    "PostToolUseFailure" if call.get("is_interrupt") == Some(true) => "cancelled",
                    "PostToolUseFailure" => "failed",
                    _ if call.within("tool_response", "interrupted") => "cancelled",
                    _ => "completed",
                };
                data.insert("status".into(), status.into());
            }
            // Both ends of a call carry its ID. Two deliveries of one end count once.
            let end = if kind == "ToolStarted" { "start" } else { "finish" };
            key = call.text("tool_use_id").map(|id| format!("{}/{end}", within("call", &id)));
        }
        _ => {}
    }
    Some(Report { session, kind, key, data })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{json, Value};

    #[test]
    fn a_call_keeps_kinds_and_results_and_nothing_that_was_said_or_done() {
        // Every free text, name, path and ID in here carries the same mark.
        let call = |hook: &str, more: Value| {
            let mut call = json!({
                "session_id": "mark-session", "prompt_id": "mark-turn", "cwd": "/mark", "transcript_path": "/mark.jsonl",
                "hook_event_name": hook, "permission_mode": "mark", "last_assistant_message": "mark", "prompt": "mark",
            });
            call.as_object_mut().unwrap().extend(more.as_object().unwrap().clone());
            let report = read(call.to_string().as_bytes())?;
            let kept = format!("{} {} {:?} {}", report.session, report.kind, report.key, Value::from(report.data.clone()));
            assert!(!kept.contains("mark"), "{kept}");
            Some(report)
        };
        let field = |report: Option<Report>, name: &str| report.unwrap().data[name].clone();

        let bash = json!({"tool_name": "Bash", "tool_use_id": "mark-1", "tool_input": {"command": "mark"},
                          "tool_response": {"stdout": "mark", "interrupted": false}});
        let (start, end) = (call("PreToolUse", bash.clone()).unwrap(), call("PostToolUse", bash.clone()).unwrap());
        assert_eq!((&start.data["tool"], &end.data["status"]), (&json!("command_execution"), &json!("completed")));
        assert_eq!(start.key.unwrap().strip_suffix("/start"), end.key.unwrap().strip_suffix("/finish"));
        assert_eq!(field(call("PostToolUseFailure", bash.clone()), "status"), "failed");
        assert_eq!(field(call("PostToolUseFailure", json!({"tool_name": "Bash", "is_interrupt": true})), "status"), "cancelled");
        // A tool can answer with plain text, and its name can be the user's own.
        let own = call("PostToolUse", json!({"tool_name": "mcp__mark__mark", "tool_input": [], "tool_response": "mark"}));
        assert_eq!(field(own, "tool"), "mcp_tool_call");
        assert_eq!(field(call("PreToolUse", json!({"tool_name": "mark"})), "tool"), "tool");
        let quiet = json!({"tool_name": "Bash", "tool_input": {"run_in_background": true}});
        assert_eq!(field(call("PreToolUse", quiet), "tool"), "background_dispatch");

        assert_eq!(field(call("SessionStart", json!({"source": "resume"})), "mode"), "resume");
        assert_eq!(field(call("SessionStart", json!({"source": "mark"})), "mode"), "unknown");
        assert_eq!(field(call("SessionEnd", json!({"reason": "mark"})), "reason"), "unknown");
        // One compaction has two hooks of its own.
        assert!(call("SessionStart", json!({"source": "compact"})).is_none());
        // The same conversation is the same session. Its turns and agents have handles of their own.
        let (one, two) = (call("Stop", json!({"agent_id": "mark-a"})).unwrap(), call("Stop", json!({"prompt_id": "mark-b"})).unwrap());
        assert_eq!((one.session, one.session), (two.session, super::super::session("claude", "mark-session")));
        assert!(one.data["turn"] != two.data["turn"] && one.data["agent"] != one.data["turn"]);

        for unusable in ["", "[]", "{}", r#"{"hook_event_name": "Stop"}"#, r#"{"hook_event_name": "New", "session_id": "a"}"#] {
            assert!(read(unusable.as_bytes()).is_none(), "{unusable}");
        }
    }
}
