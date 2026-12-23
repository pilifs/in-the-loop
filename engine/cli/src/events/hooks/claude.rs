//! What Claude Code tells its hooks, and the little that itl keeps of it. No prompt, answer, command,
//! path, name or output gets past a reader. IDs leave it only as private handles.
use super::{caller::variable, Call, Client, Report, Start};
use crate::events::claude::category;
use std::{env, path::PathBuf};

pub const CLIENT: Client = Client {
    name: "claude", title: "Claude Code", source: "hook/claude", kind: itl_standard::Client::Claude,
    hooks: &[
        ("SessionStart", "SessionStarted"), ("SessionEnd", "SessionEnded"),
        ("UserPromptSubmit", "PromptSubmitted"),
        ("PreToolUse", "ToolStarted"), ("PostToolUse", "ToolFinished"), ("PostToolUseFailure", "ToolFinished"),
        ("SubagentStart", "SubagentStarted"), ("SubagentStop", "SubagentStopped"),
        ("PreCompact", "CompactionStarted"), ("PostCompact", "CompactionFinished"),
        ("Stop", "TurnStopped"), ("StopFailure", "TurnFailed"), ("Interrupt", "TurnInterrupted"),
    ],
    // An older one can refuse the whole settings file over a name it does not know, and the user's
    // permission rules with it.
    oldest: [2, 1, 335],
    // The agent can move, but the conversation stays with its project.
    start: Start::Process(|| env::var_os("CLAUDE_PROJECT_DIR").map(PathBuf::from).or_else(|| env::current_dir().ok())),
    conversation: |call| call.text("session_id"),
    read: |call| read(&CLIENT, call, "prompt_id", tool),
    // A subagent works in the same conversation. Nothing says which call it is.
    inside: || Some((variable("CLAUDE_CODE_SESSION_ID")?, None)),
};

/// Which call this is, the kind of its tool, and how it ended.
pub(super) type Tool = (Option<String>, &'static str, &'static str);

/// Codex took this format over. The two name a turn differently, and say in other ways how a call ended.
pub(super) fn read(client: &Client, call: &Call, turn: &str, tool: fn(&Call, &str) -> Option<Tool>) -> Option<Report> {
    let hook = call.text("hook_event_name")?;
    let mut report = Report::new(client, call, client.kind(&hook)?)?;
    for (field, name) in [("turn", turn), ("agent", "agent_id")] {
        if let Some(id) = call.text(name) { report.set(field, &report.within(field, &id)); }
    }
    match report.kind {
        "PromptSubmitted" => {
            // What another agent asks of a subagent is not a prompt of the user.
            if report.data.contains_key("agent") { return None; }
            // Two hooks can report the same prompt. Its ID tells that from two prompts.
            report.key = report.data.get("turn").and_then(|turn| turn.as_str()).map(|turn| format!("{turn}/prompt"));
        }
        "SessionStarted" => {
            // A compacted conversation starts again in the same process. Its own hooks report that.
            if call.word("source", &["compact"]) == "compact" { return None; }
            report.set("mode", call.word("source", &["startup", "resume", "clear", "fork"]));
        }
        "SessionEnded" => {
            report.set("reason", call.word("reason", &["clear", "resume", "logout", "prompt_input_exit", "other"]));
        }
        "CompactionStarted" | "CompactionFinished" => report.set("trigger", call.word("trigger", &["auto", "manual"])),
        "ToolStarted" | "ToolFinished" => {
            let (id, category, status) = tool(call, &hook)?;
            return Some(report.tool(id, category, status));
        }
        _ => {}
    }
    Some(report)
}

fn tool(call: &Call, hook: &str) -> Option<Tool> {
    let background = call.inside("tool_input").get("run_in_background") == Some(true);
    // A failure has a hook of its own. The other one means success.
    let status = match hook {
        "PostToolUseFailure" if call.get("is_interrupt") == Some(true) => "cancelled",
        "PostToolUseFailure" => "failed",
        _ if call.inside("tool_response").get("interrupted") == Some(true) => "cancelled",
        _ => "completed",
    };
    Some((call.text("tool_use_id"), category(&call.text("tool_name")?, background), status))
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
            let report = (CLIENT.read)(&Call::of(call.to_string().as_bytes()))?;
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
            assert!((CLIENT.read)(&Call::of(unusable.as_bytes())).is_none(), "{unusable}");
        }
    }
}
