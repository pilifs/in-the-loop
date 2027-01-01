//! What Codex tells its hooks. It took the format over from Claude Code, but it does not say how a shell
//! command ended, and it leaves the end of any other call out if that call failed.
use super::{caller::variable, claude::{self, Tool}, Call, Client, Start};
use std::env;

pub const CLIENT: Client = Client {
    name: "codex", title: "Codex", source: "hook/codex", kind: itl_standard::Client::Codex,
    hooks: &[
        ("SessionStart", "SessionStarted"), ("SessionEnd", "SessionEnded"),
        ("UserPromptSubmit", "PromptSubmitted"),
        ("PreToolUse", "ToolStarted"), ("PostToolUse", "ToolFinished"),
        ("SubagentStart", "SubagentStarted"), ("SubagentStop", "SubagentStopped"),
        ("PreCompact", "CompactionStarted"), ("PostCompact", "CompactionFinished"),
        ("Stop", "TurnStopped"), ("Interrupt", "TurnInterrupted"),
    ],
    oldest: [0, 150, 0],
    // The hook runs in the folder of the session. The message can name the one that a command ran in.
    start: Start::Process(|| env::current_dir().ok()),
    conversation: claude::CLIENT.conversation,
    read: |call| claude::read(&CLIENT, call, "turn_id", tool),
    // As in the hooks, a subagent counts for the session that started it. CODEX_THREAD_ID is its own.
    inside: || Some((variable("CODEX_SESSION_ID")?, variable("CODEX_TOOL_CALL_ID"))),
};

fn tool(call: &Call, hook: &str) -> Option<Tool> {
    // Codex names a parent when it takes over a shell command itself, so far only for a patch. The command
    // then has no end of its own, and this one is reported only if it worked.
    if let Some(command) = call.text("parent_tool_use_id") {
        return (hook == "PostToolUse").then_some((Some(command), "command_execution", "completed"));
    }
    let category = match call.text("tool_name")?.as_str() {
        "Bash" => "command_execution",
        "apply_patch" => "file_change",
        "spawn_agent" => "agent_call",
        name if name.starts_with("mcp__") => "mcp_tool_call",
        _ => "tool",
    };
    let status = match category {
        // The message has what the command printed, but not its exit status.
        "command_execution" => "unknown",
        "mcp_tool_call" if call.inside("tool_response").get("isError") == Some(true) => "failed",
        _ => "completed",
    };
    Some((call.text("tool_use_id"), category, status))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{json, Value};

    #[test]
    fn a_shell_command_never_counts_as_a_success_and_nothing_private_is_kept() {
        let call = |hook: &str, more: Value| {
            let mut call = json!({"session_id": "mark-session", "turn_id": "mark-turn", "cwd": "/mark", "hook_event_name": hook,
                                  "model": "mark", "prompt": "mark", "last_assistant_message": "mark"});
            call.as_object_mut().unwrap().extend(more.as_object().unwrap().clone());
            let report = (CLIENT.read)(&Call::of(call.to_string().as_bytes()))?;
            let kept = format!("{} {} {:?} {}", report.session, report.kind, report.key, Value::from(report.data.clone()));
            assert!(!kept.contains("mark"), "{kept}");
            Some(report)
        };
        let tool = |hook: &str, name: &str, id: &str, response: Value| {
            let more = json!({"tool_name": name, "tool_use_id": id, "tool_input": {"command": "mark"}, "tool_response": response});
            let report = call(hook, more).unwrap();
            (report.key.unwrap(), report.data["tool"].clone(), report.data.get("status").cloned())
        };
        // The same message arrives for `true` and for `false`.
        assert_eq!(tool("PostToolUse", "Bash", "1", json!("")).2, Some(json!("unknown")));
        assert_eq!(tool("PostToolUse", "apply_patch", "2", json!("mark")).1, "file_change");
        let answer = |failed: bool| tool("PostToolUse", "mcp__mark__mark", "3", json!({"content": ["mark"], "isError": failed}));
        assert_eq!((answer(false).2, answer(true).2), (Some(json!("completed")), Some(json!("failed"))));

        // One command that made a patch: two starts and one end arrive.
        let (start, ..) = tool("PreToolUse", "Bash", "mark-outer", json!(null));
        let patch = json!({"tool_name": "apply_patch", "tool_use_id": "mark-inner", "parent_tool_use_id": "mark-outer"});
        assert!(call("PreToolUse", patch.clone()).is_none());
        let end = call("PostToolUse", patch).unwrap();
        assert_eq!(start.strip_suffix("/start"), end.key.unwrap().strip_suffix("/finish"));
        assert_eq!((&end.data["tool"], &end.data["status"]), (&json!("command_execution"), &json!("completed")));

        // A subagent gets its task as a prompt.
        assert!(call("UserPromptSubmit", json!({})).is_some() && call("UserPromptSubmit", json!({"agent_id": "mark"})).is_none());
        assert_eq!(call("Interrupt", json!({})).unwrap().kind, "TurnInterrupted");
        assert!(call("SessionStart", json!({"source": "compact"})).is_none());
    }
}
