//! What agy tells its hooks. It has none for a prompt, a compaction, the interruption of a turn or the end
//! of a session, so the history does not have them either.
use super::{caller::variable, Call, Client, Report, Start};
use crate::events::agy::{ended, tool_kind};
use std::path::PathBuf;

pub const CLIENT: Client = Client {
    name: "agy", title: "agy", source: "hook/agy", kind: itl_standard::Client::Other,
    hooks: &[
        ("SessionStart", "SessionStarted"), ("PreInvocation", "TurnStarted"),
        ("PreToolUse", "ToolStarted"), ("PostToolUse", "ToolFinished"), ("Stop", "TurnStopped"),
    ],
    // Its messages have named the root conversation and the result of a call since then.
    oldest: [1, 5, 22],
    // The hook runs in the folder of the settings.
    start: Start::Message(|call| call.text("cwd").map(PathBuf::from)),
    // A subagent has a conversation of its own, and names the one it works for.
    conversation: |call| call.text("rootConversationId").or_else(|| call.text("conversationId")),
    read,
    inside: || {
        // One variable has the whole call. Only its ID is read.
        let call = variable("ANTIGRAVITY_SOURCE_METADATA").as_deref().and_then(call_id);
        Some((variable("ANTIGRAVITY_ROOT_CONVERSATION_ID").or_else(|| variable("ANTIGRAVITY_CONVERSATION_ID"))?, call))
    },
};

fn call_id(metadata: &str) -> Option<String> {
    // Only a loss report can use part of a message. A command needs a complete assignment.
    let call = Call::of(metadata.as_bytes());
    if !call.whole { return None; }
    call.inside("tool").inside("toolCall").text("id")
}

fn read(call: &Call) -> Option<Report> {
    let own = call.text("conversationId")?;
    let subagent = Some(&own) != (CLIENT.conversation)(call).as_ref();
    let kind = match CLIENT.kind(&call.text("hookEventName")?)? {
        "SessionStarted" if subagent => "SubagentStarted",
        // The hook comes before every request to the model. The first one after a rest starts a turn.
        "TurnStarted" if call.get("invocationNum") != Some(0) => return None,
        "TurnStopped" => match call.text("terminationReason").as_deref() {
            Some("USER_CANCELED") => "TurnInterrupted",
            Some("ERROR" | "MAX_INVOCATIONS" | "MAX_FORCED_INVOCATIONS" | "MAX_TOKEN_BUDGET_EXCEEDED") => "TurnFailed",
            _ => "TurnStopped",
        },
        kind => kind,
    };
    let mut report = Report::new(&CLIENT, call, kind)?;
    if subagent { report.set("agent", &report.within("agent", &own)); }
    if kind == "SessionStarted" { report.set("mode", "startup"); }
    if !matches!(kind, "ToolStarted" | "ToolFinished") { return Some(report); }
    let tool = call.inside("toolCall");
    let category = category(&tool.text("name")?);
    Some(report.tool(tool.text("id"), category, status(call, category)))
}

fn category(name: &str) -> &'static str {
    match name {
        "search_web" => "web_search",
        "invoke_subagent" => "agent_call",
        "call_mcp_tool" => "mcp_tool_call",
        _ if name.starts_with("mcp_") => "mcp_tool_call",
        _ => tool_kind(name).unwrap_or("tool"),
    }
}

fn status(call: &Call, category: &str) -> &'static str {
    match call.get::<String>("error") {
        Some(error) if !error.is_empty() => "failed",
        Some(_) if category == "command_execution" => ended(call.text("result").as_deref()).unwrap_or("unknown"),
        Some(_) => "completed",
        None => "unknown",
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{json, Value};

    #[test]
    fn a_failed_command_counts_as_failed_although_agy_names_no_error() {
        let assignment = r#"{"tool":{"toolCall":{"id":"mark"}}}"#;
        assert_eq!(call_id(assignment).as_deref(), Some("mark"));
        assert_eq!(call_id(&assignment[..assignment.len() - 1]), None);
        assert_eq!(call_id(&format!("{assignment}!")), None);

        let call = |hook: &str, more: Value| {
            let mut call = json!({"hookEventName": hook, "conversationId": "mark-root", "rootConversationId": "mark-root",
                                  "cwd": "/mark", "lastUserInput": "mark", "modelName": "mark", "transcriptPath": "/mark"});
            call.as_object_mut().unwrap().extend(more.as_object().unwrap().clone());
            let report = read(&Call::of(call.to_string().as_bytes()))?;
            let kept = format!("{} {} {:?} {}", report.session, report.kind, report.key, Value::from(report.data.clone()));
            assert!(!kept.contains("mark"), "{kept}");
            Some(report)
        };
        let ended = |name: &str, error: Value, result: &str| {
            let tool = json!({"id": "mark-1", "name": name, "args": {"CommandLine": "mark"}});
            let report = call("PostToolUse", json!({"toolCall": tool, "error": error, "result": result})).unwrap();
            format!("{} {}", report.data["tool"].as_str().unwrap(), report.data["status"].as_str().unwrap())
        };
        for (result, status) in [
            ("Command exited with code 0.\n\nCommand output:\nmark", "completed"),
            ("Command exited with code 1.\n\nNo output from the command.", "failed"),
            ("Duration: 6s\nCommand exited with code 0.\n\nmark", "completed"),
            ("Duration: 6s\nCommand exited with code 137.\n", "failed"),
            ("The tool's output was truncated due to being too long. You can find it in mark\n\n\
              Here is a preview with the middle of the output truncated:\nDuration: 6s\nCommand exited with code 2.\n\nmark", "failed"),
            ("Command was terminated by signal or canceled.\n\nCommand output:\nmark", "cancelled"),
            ("Command failed to run: EOF.\n\nNo output from the command.", "failed"),
            // Only agy's own words count, and only as long as it uses these.
            ("mark\nCommand exited with code 0.\n", "unknown"), ("The command is done.", "unknown"), ("", "unknown"),
        ] {
            assert_eq!(ended("run_command", json!(""), result), format!("command_execution {status}"), "{result}");
        }
        assert_eq!(ended("run_command", json!("mark"), ""), "command_execution failed");
        assert_eq!(ended("read_file", json!("mark"), ""), "file_read failed");
        assert_eq!(ended("call_mcp_tool", json!(""), "mark"), "mcp_tool_call completed");
        assert_eq!(ended("mark", json!(null), "mark"), "tool unknown");

        let start = call("PreToolUse", json!({"toolCall": {"id": "mark-1", "name": "run_command"}})).unwrap();
        assert!(start.key.unwrap().ends_with("/start") && !start.data.contains_key("status"));
        // A subagent belongs to the session of its root conversation.
        let child = json!({"conversationId": "mark-child"});
        let (root, sub) = (call("SessionStart", json!({})).unwrap(), call("SessionStart", child).unwrap());
        assert_eq!((root.kind, sub.kind, root.session), ("SessionStarted", "SubagentStarted", sub.session));
        assert!(sub.data.contains_key("agent") && !root.data.contains_key("agent"));
        let turn = |number: u32| call("PreInvocation", json!({"invocationNum": number}));
        assert!(turn(0).unwrap().kind == "TurnStarted" && turn(1).is_none());
        for (reason, kind) in [("NO_TOOL_CALL", "TurnStopped"), ("ERROR", "TurnFailed"), ("USER_CANCELED", "TurnInterrupted")] {
            assert_eq!(call("Stop", json!({"terminationReason": reason})).unwrap().kind, kind);
        }
    }
}
