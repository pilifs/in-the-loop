"""The offline workers share one fixed tool and an explicit set of read-only resources."""
from __future__ import annotations

from html import unescape
import os
from pathlib import Path
import re
import tempfile

from factory.clients.continuity import require
from cache_files import sha256

# Only the reviewed read-only instructions. No adjacent scripts, agents or extensions.
APPROVED = {
    "brief": "fa5f365f07d031f84d392b534b4325242f413e7ffb7fdc2ffb37fe1263e1dc32",
    "briefs": "809c0b7f81d789f3821c7132ce8b40d47885fe9e33f07126053a1c5eda53847b",
    "run-status": "bcd068fc0c16cdd980c2dc282135a51568077c15f4f4905d2e8a14d9b01d9e2f",
}
ROOT = Path("/skills")
CHECK = "python3 -I /src/build/orchestration/clients/trials/harness_fixture.py --inspect"
CONTEXT_WINDOW = 32768  # declared by the offline fixture only
OUTCOME = {"ok": "completed", "fail": "failed", "cancel": "cancelled", "hold": "cancelled"}  # `hold` works on until the turn is stopped
MODES = {"auto": "read-only", "read-only": "read-only", "workspace-write": "workspace-write"}
# The managed adapter never needs the job submitter, writer or user-facing factory commands.
SOURCES = (
    "factory/__init__.py", "factory/base/__init__.py", "factory/base/problem.py",
    "factory/harness_fixture.py", "factory/harness_trial.py", "llm-dlc/tools/cache_files.py",
    "llm-dlc/tools/opencode_transcript.py", "llm-dlc/tools/pi_transcript.py",
    *("factory/clients/" + name + ".py" for name in (
        "__init__", "managed_worker", "offline_policy", "continuity", "harness_standin",
        "pi_client", "opencode_client", "opencode_messages", "trial_transport", "offline_transcript", "transcript_rows",
        "offline_usage")),
)


def selection(names):
    require(all(name in APPROVED for name in names) and len(names) == len(set(names)),
            "expected distinct approved offline skills")
    return {name: APPROVED[name] for name in sorted(names)}


def source(cwd, name):
    require(name in APPROVED, "unsupported offline skill")
    path = cwd / ".claude" / "skills" / name / "SKILL.md"
    link = cwd / ".agents" / "skills" / name
    require(path == path.resolve() and path.is_file() and link.is_symlink()
            and link.parent.resolve() == link.parent and not os.path.isabs(os.readlink(link))
            and link.resolve() == path.parent and not os.path.lexists(path.parent / "agents" / "openai.yaml"),
            f"missing or conflicting policy for offline skill {name}")
    raw = path.read_bytes()
    require(sha256(raw) == APPROVED[name], f"changed offline skill {name}")
    return dict(path=str(path.relative_to(cwd)), bytes=len(raw), sha256=APPROVED[name])


def skill_path(name):
    require(name in APPROVED, "unsupported offline skill")
    return ROOT / name / "SKILL.md"


def inventory(names):
    """Parse only the pinned documents, whose front matter is known and single-line."""
    result = {}
    for name in selection(names):
        path = skill_path(name)
        require(path == path.resolve() and path.is_file(), "missing mounted skill")
        raw = path.read_bytes()
        require(sha256(raw) == APPROVED[name], "changed mounted skill")
        _, head, body = raw.decode().split("---\n", 2)
        description = next(line.removeprefix("description: ") for line in head.splitlines()
                           if line.startswith("description: "))
        result[name] = dict(path=str(path), description=description, body=body.strip())
    return result


def built_in(row):
    """OpenCode registers skills of its own. They come with the pinned release and are not files."""
    return row["path"].startswith("skill://")


def verify_registered(client, skills, rows):
    """Reject missing, duplicate, extra or shadowed resources before prompt delivery."""
    require(isinstance(rows, list), "unexpected offline resources")
    denied = []
    if client == "opencode":
        # Preserve the denied registrations for an independent check of what the model sees.
        denied = [row for row in rows if built_in(row)]
        ids = {row["id"] for row in denied}
        require(len(ids) == len(denied) and not ids.intersection(skills), "ambiguous OpenCode skill")
        rows = [row for row in rows if not built_in(row)]
    require(len(rows) == len(skills), "unexpected offline resource count")
    remaining = dict(skills)
    for row in rows:
        if client == "pi":
            require(row.get("source") == "skill" and row["name"].startswith("skill:"), "unexpected Pi resource")
            name, path = row["name"][6:], row["sourceInfo"]["path"]
        else:
            name, path = row["id"], row["path"]
            require(row["name"] == name and row.get("autoinvoke") is not False, "unexpected OpenCode skill")
        expected = remaining.pop(name, None)
        require(expected and path == expected["path"] and row.get("description") == expected["description"],
                "unconfirmed offline skill")
        if client == "opencode":
            require(row["content"].strip() == expected["body"], "changed OpenCode skill body")
    return denied


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for child in value.values() if isinstance(value, dict) else value:
            yield from _strings(child)


def _updates(messages):
    """OpenCode's later notices, which a provider without system updates gets escaped, inside user text."""
    for text in _strings([row.get("content") for row in messages if row.get("role") == "user"]):
        yield from map(unescape, re.findall("<system-update>(.*?)</system-update>", text, re.S))


def verify_context(skills, body, *, denied=(), require_selected=True):
    # A user can paste the whole catalog. Only system context and tool definitions count.
    internal = [r for r in body["messages"] if r.get("role") in ("system", "developer")]
    tools = body.get("tools", [])
    trusted = unescape("\n".join(_strings([internal, tools])))
    # A user can write such a notice too. So it can only count against a skill.
    context = "\n".join([trusted, *map(unescape, _updates(body["messages"]))])
    for row in denied:
        for field in ("description", "path", "content"):
            value = (row.get(field) or "").strip()
            require(not value or unescape(value) not in context, "denied skill in model context")
    # An entry can also advertise just an identifier, including a skill that
    # registered late. Do not ban ordinary words such as 'report' in prose.
    # Later entries come without the <available_skills> around the first list.
    for entry in re.findall("<skill>(.*?)</skill>", context, re.S):
        for _, name in re.findall(r"<(id|name)>(.*?)</\1>", entry, re.S):
            require(name.strip() in skills, "denied skill in model catalog")
    for tool in tools:
        definition = tool.get("function", tool)
        if definition.get("name") == "skill":
            fields = definition.get("parameters", {}).get("properties", {})
            for key in ("name", "id", "skill"):
                require(all(name in skills for name in fields.get(key, {}).get("enum", [])),
                        "denied skill in model tool")
    if require_selected:
        for name, skill in skills.items():
            require(name in trusted and skill["description"] in trusted, "missing skill in model context")


def inspections(commands, *, stock=False):
    """Commas advance the model. Plus signs share a single assistant message."""
    require(isinstance(commands, list) and all(isinstance(group, str) for group in commands),
            "invalid offline command groups")
    groups = [group.split("+") for group in commands]
    allowed = ("ok", "fail") if stock else OUTCOME
    require(all(outcome in allowed for group in groups for outcome in group),
            "expected ok or fail (also cancel or hold in scripted clients) separated by + or , for --offline-commands")
    return groups


def inspection(slot):
    """Only the adapter-assigned number varies in this fixed command."""
    require(type(slot) is int and slot >= 1, "invalid inspection slot")
    return CHECK if slot == 1 else f"{CHECK} {slot}"


def opencode_permissions(names, width=1):
    return [dict(action="*", resource="*", effect="deny"),
            *(dict(action="shell", resource=inspection(i+1), effect="allow") for i in range(width)),
            *(dict(action="skill", resource=name, effect="allow") for name in selection(names))]


def check_mounts(tree, mode, skills):
    """Check the effective view before native startup and from the fixed inspection command."""
    require(mode in MODES.values() and tree == Path("/lab/a"), "invalid offline workspace")
    for path in [Path("/"), Path("/src"), tree, tree / ".git", tree / "CLAUDE.md", *(skill_path(name) for name in skills)]:
        require(os.statvfs(path).f_flag & os.ST_RDONLY, "expected a read-only offline resource")
    work = tree / "work"
    writable = mode == "workspace-write"
    require(bool(os.statvfs(work).f_flag & os.ST_RDONLY) != writable, "wrong offline work directory access")
    if writable:
        with tempfile.TemporaryFile(dir=work) as check:
            check.write(b"offline")
            check.flush()
    for hidden in ("/home", "/run/user", "/src/jobs", "/src/.claude", "/src/.agents",
                   "/src/llm-dlc/tools/sync.py", "/src/factory/commands", "/src/factory/base/person.py"):
        require(not os.path.lexists(hidden), "unexpected host resources")
    require(not any(key.startswith(("ITL_EVENT_", "ITL_JOB_", "FEATURE_LOOP_", "LOOP_WATCH_", "RUN_STREAMS_"))
                    or key in ("AGENT_CLIENT_ITL_JOURNAL_WRITE", "AGENT_CLIENT_STATE", "CLAUDE_CODE_SESSION_ID",
                               "CODEX_THREAD_ID", "LOOP_CONDUCTOR") for key in os.environ),
            "unexpected inherited authority")
