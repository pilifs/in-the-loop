"""One tool-restricted, low-effort print invocation. Never share CLI state between prompts."""
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile

ASTRA = ("codex", "gpt-6.3-astra")
SOL = ("codex", "gpt-6.2-sol")
TERRA = ("codex", "gpt-6.1-terra")
LUNA = ("codex", "gpt-6-luna")
FABLE = ("claude", "claude-fable-5-2")
SONNET = ("claude", "claude-sonnet-5-5")
HAIKU = ("claude", "claude-haiku-5-5")
HYDROGEN = ("agy", "gemini-4-hydrogen")
STOP_ERRORS = ("sign-in required", "unsupported setting", "unexpected tool use",
               "could not launch CLI", "provider limit")
PROFILES = {
    "claude": ((FABLE,), (SONNET,), (SONNET,), (HAIKU,)),
    "codex": ((ASTRA,), (SOL,), (TERRA,), (LUNA,)),
    "mixed": ((ASTRA, FABLE), (SOL, SONNET), (TERRA, HYDROGEN), (HAIKU, LUNA)),
}

AGENT = """---
name: picture-press
description: Respond to a single offline publishing assignment in text only.
tools: []
mainAgent: true
subagent: false
---
Work from the prompt alone. Do not call tools.
"""


def command(cli, model, prompt, cwd):
    if cli == "claude":
        return ["claude", "-p", "--model", model, "--effort", "low", "--output-format", "json",
                "--no-session-persistence", "--restricted", "--strict-mcp-config", "--tools", "",
                "--disable-slash-commands", "--permission-mode", "dontAsk"], prompt
    if cli == "codex":
        return ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules",
                "--skip-git-repo-check", "--sandbox", "read-only", "--model", model,
                "-c", 'model_reasoning_effort="low"', "-c", 'web_search="disabled"',
                "-c", 'approval_policy="never"', "--disable", "shell_tool", "--disable", "apps",
                "--disable", "plugins", "--disable", "browser_use", "--disable", "multi_agent", "-"], prompt
    if cli == "agy":
        agents = cwd / ".agents/agents"
        agents.mkdir(parents=True)
        (agents / "picture-press.md").write_text(AGENT)
        settings = {"permissions": {"deny": ["command", "read_file", "write_file", "search_web", "read_url"]}}
        return ["agy", "-p", prompt, "--model", model, "--effort", "low", "--agent", "picture-press",
                "--output-format", "stream-json", "--disable-slash-commands", "--mode", "plan",
                "--sandbox", "--settings", json.dumps(settings)], ""
    raise ValueError("unknown CLI")


@dataclass
class Reply:
    text: str = ""
    usage: dict = field(default_factory=dict)
    error: str = ""
    reported: list = field(default_factory=list)


def decode(cli, stdout, stderr, code):
    """Keep only the returned answer, usage and bounded failure categories."""
    result = Reply()
    done = tool = False
    messages = []
    for line in stdout.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict):
            continue
        if cli == "codex":
            kind = row.get("type")
            item = row.get("item") or {}
            if kind == "item.completed" and item.get("type") == "agent_message":
                result.text = item.get("text", "")
            if item.get("type") in ("web_search", "command_execution", "file_change",
                                     "mcp_tool_call", "collab_tool_call"):
                tool = True
            if kind in ("error", "turn.failed"):
                messages.append(line)
            if kind != "turn.completed":
                continue
            done = True
        elif cli == "agy":
            if (row.get("step_update") or {}).get("step_type") == "tool":
                tool = True
            if row.get("event") != "result":
                continue
            row = row["result"]
            done = row.get("status") == "SUCCESS" and not row.get("error")
            result.text = row.get("response") or ""
            messages.append(str(row.get("error")))
        else:
            if row.get("type") != "result":
                continue
            done = not row.get("is_error") and row.get("subtype") == "success"
            result.text = row.get("result") or ""
            result.reported = list(row.get("modelUsage", {}))
            if not done:
                messages.append(result.text)
        u = row.get("usage") or {}
        cached = u.get({"codex": "cached_input_tokens", "agy": "cache_read_tokens",
                        "claude": "cache_read_input_tokens"}[cli])
        inputs = u.get("input_tokens")
        if cli == "codex" and inputs is not None:
            inputs -= cached or 0
        result.usage = dict(input=inputs, cached=cached, written=u.get("cache_creation_input_tokens",
                                                                       u.get("cache_write_tokens")),
                            output=u.get("output_tokens"), reasoning=u.get("reasoning_output_tokens",
                                                                           u.get("thinking_tokens")),
                            usd=row.get("total_cost_usd"))
    if tool:
        result.error = "unexpected tool use"
    elif code or not done or not result.text.strip():
        detail = "\n".join([stderr, *messages])
        result.error = f"CLI failed ({code})"
        for pattern, label in [
            ("not logged in|sign in|authenticat|unauthorized|/login|401 ", "sign-in required"),
            ("rate.limit|quota|usage limit|429 |capacity|exceeded.*limit", "provider limit"),
            ("unsupported|invalid model|not available|not found|unknown|unexpected argument", "unsupported setting"),
            ("permission denied|read-only file|network|connect|socket|failed to start", "transport failure"),
        ]:
            if re.search(pattern, detail, re.I):
                result.error = label
                break
    return result


def invoke(cli, model, prompt, timeout):
    # Fail closed if the chosen scratch location isn't writable. tempfile can silently fall back to /tmp.
    base = Path(os.environ.get("TMPDIR") or Path.home() / ".cache/in-the-loop")
    with tempfile.TemporaryDirectory(dir=base, prefix="pelican-") as tmp:
        argv, stdin = command(cli, model, prompt, Path(tmp))
        try:
            with subprocess.Popen(argv, cwd=tmp, start_new_session=True, text=True, errors="replace",
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                try:
                    out, err = p.communicate(stdin, timeout=timeout)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    p.communicate()
                    return Reply(error="timeout")
                return decode(cli, out, err, p.returncode)
        except OSError:
            return Reply(error="could not launch CLI")
