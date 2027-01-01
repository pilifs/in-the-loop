"""Which of a client's steps are tools, under the names that the records use (client_events.py, turn_events.py)."""
from factory.clients.agy_client import agy_ended

# The item types of Codex.
TOOLS = ("command_execution", "mcp_tool_call", "collab_tool_call", "web_search", "file_change")
AGY_TOOLS = {
    "run_command": "command_execution",
    "manage_task": "manage_task",
    "read_file": "file_read", "view_file": "file_read",
    "edit_file": "file_change", "replace_file_content": "file_change",
    "multi_replace_file_content": "file_change", "write_file": "file_change", "write_to_file": "file_change",
}


def agy_step(step):
    """A tool step of agy as its recording keeps it: (tool, state, how it ended). None for any other step."""
    if step.get("step_type") != "tool":
        return None
    info = step.get("tool_info") or {}
    if not isinstance(info, dict):
        return None
    name = step.get("tool_name") or info.get("name")
    state = step.get("state")
    if (not isinstance(name, str) or name not in AGY_TOOLS or info.get("name", name) != name
            or state not in ("ACTIVE", "DONE", "ERROR", "CANCELED")):
        return None
    if state == "ACTIVE":
        return name, state, None
    if state == "CANCELED":
        return name, state, "cancelled"
    if state == "ERROR" or info.get("error"):
        return name, state, "failed"
    # To agy a command that ran is done, whatever its exit status was.
    return name, state, agy_ended(info.get("output")) if name == "run_command" else "completed"
