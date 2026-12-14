"""Antigravity CLI (agy) sessions for sync.py: finding them, and reading them as Claude Code transcripts.

An Antigravity session writes its untruncated JSONL log at:
    ~/.gemini/antigravity-cli/brain/<conversation-id>/.system_generated/logs/transcript_full.jsonl
(with a truncated companion `transcript.jsonl` beside it). Workspace association and parent/subagent
relationships are recorded in `~/.gemini/antigravity-cli/conversation_summaries.db`.

sync.py stores an agy session's log the way it stores Claude Code's and Codex's: the native JSONL as it
is, redacted, named by its SHA-256. Only reading it differs. `claude_view` turns an agy transcript's
entries into entries shaped like a Claude Code transcript's, in memory, so the summary, the manifest,
the metrics, tool_time and `check` read all three clients with the same code.

The view has exactly one entry per transcript line, so a line of the view is a line of the log (the
metrics map a commit's log, a prefix of the latest, to a place by its line count). Lines that mean
nothing to a Claude Code reader become {"type": "agy", "agyType": ...} entries that keep only their
timestamp.

What maps to what:
- `USER_INPUT` (source USER_EXPLICIT): a user prompt (stripping `<USER_REQUEST>`, `<ADDITIONAL_METADATA>`
  and `<USER_SETTINGS_CHANGE>` envelopes).
- `PLANNER_RESPONSE`: an assistant entry with thinking, text and normalized tool_use blocks
  (`run_command` -> `Bash`, `edit_file`/`replace_file_content`/`multi_replace_file_content` -> `Edit`,
  `write_file`/`write_to_file` -> `Write`, `read_file`/`view_file` -> `Read`, `invoke_subagent` -> `Agent`,
  `ask_question` -> `AskUserQuestion`). `model` splits off trailing effort suffixes (`-low`, `-medium`,
  `-high`, `-xhigh`, `-max`) into `effort` so pricing and effort metrics work per model family.
  Antigravity's `input_tokens` already excludes `cache_read_tokens`.
- `GENERIC` (following a tool-calling `PLANNER_RESPONSE`): a user entry with a `tool_result`, paired in
  order with the pending `tool_use_id`s, using `Completed At:` when present as the result timestamp.
- `CHECKPOINT`: a `system` / `compact_boundary` entry marking a context compaction.

Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from collections import deque
from pathlib import Path
from urllib.parse import unquote, urlparse

SESSION_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
EFFORT_SUFFIX = re.compile(r"^(?P<base>.+)-(?P<effort>low|medium|high|xhigh|max)$")
USER_REQUEST_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.S)
WRAPPER_TAG_RE = re.compile(r"<(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>.*?</(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>", re.S)
COMPLETED_AT_RE = re.compile(r"^Completed At:\s*(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?)", re.M)
EXIT_CODE_RE = re.compile(r"^Command exited with code (\d+)\.", re.M)

AGY_STEP_TYPES = frozenset({"USER_INPUT", "PLANNER_RESPONSE", "GENERIC", "SYSTEM_MESSAGE", "CHECKPOINT"})


def agy_home() -> Path:
    return Path(os.environ.get("AGY_HOME") or os.environ.get("ANTIGRAVITY_APP_DATA_DIR") or Path.home() / ".gemini" / "antigravity-cli")


# --------------------------------------------------------------------------- finding sessions

def is_agy_transcript(path: Path) -> bool:
    """Whether PATH is an Antigravity transcript under .../brain/<uuid>/.system_generated/logs/."""
    if path.name not in ("transcript_full.jsonl", "transcript.jsonl"):
        return False
    parts = path.parts
    return (len(parts) >= 5 and parts[-2] == "logs" and parts[-3] == ".system_generated"
            and bool(SESSION_ID.fullmatch(parts[-4])) and parts[-5] == "brain")


def preferred_transcript(path: Path) -> Path:
    """For an Antigravity `transcript.jsonl` (such as a hook's transcriptPath), prefer sibling `transcript_full.jsonl`
    when it exists so traces keep untruncated tool results."""
    if path.name == "transcript.jsonl" and is_agy_transcript(path):
        full = path.with_name("transcript_full.jsonl")
        if full.is_file():
            return full
    return path


def session_id(path: Path) -> str | None:
    """The conversation UUID of an Antigravity transcript path, or None if PATH is not one."""
    return path.parents[2].name if is_agy_transcript(path) else None


def transcript_for(sid: str, home: Path | None = None) -> Path | None:
    """The transcript file for conversation SID under HOME/brain/SID, preferring transcript_full.jsonl."""
    if not SESSION_ID.fullmatch(sid):
        return None
    logs = (home or agy_home()) / "brain" / sid / ".system_generated" / "logs"
    for name in ("transcript_full.jsonl", "transcript.jsonl"):
        candidate = logs / name
        if candidate.is_file():
            return candidate
    return None


def _uri_to_path(uri: str) -> str | None:
    if not isinstance(uri, str):
        return None
    if uri.startswith("file://"):
        parsed = urlparse(uri)
        return unquote(parsed.path).rstrip("/") or "/"
    return uri.rstrip("/") or "/"


def _query_db(sql: str, params: tuple = (), home: Path | None = None) -> list[tuple]:
    db = (home or agy_home()) / "conversation_summaries.db"
    if not db.is_file():
        return []
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=2.0)
        try:
            return list(con.execute(sql, params))
        finally:
            con.close()
    except sqlite3.Error:
        return []


def conversations_in(repo: Path, home: Path | None = None) -> list[Path]:
    """Top-level Antigravity conversations whose workspace_uris include REPO (or a subfolder of it), oldest first.
    Child subagent conversations are excluded here and discovered per parent via `subagent_transcripts`."""
    base = home or agy_home()
    root = str(repo.resolve()).rstrip("/")
    rows = _query_db(
        "SELECT conversation_id, workspace_uris, parent_conversation_id, last_modified_time "
        "FROM conversation_summaries ORDER BY last_modified_time ASC, conversation_id ASC",
        home=base,
    )
    found: list[Path] = []
    for cid, uris_raw, parent_id, _ in rows:
        if parent_id:
            continue
        try:
            uris = json.loads(uris_raw) if isinstance(uris_raw, str) else []
        except ValueError:
            uris = []
        matched = False
        for uri in uris if isinstance(uris, list) else []:
            p = _uri_to_path(uri)
            if p and (p == root or p.startswith(root + "/")):
                matched = True
                break
        if matched and (path := transcript_for(str(cid), home=base)) is not None:
            found.append(path)
    return found


def subagent_transcripts(sid: str, home: Path | None = None) -> list[tuple[str, Path]]:
    """Direct child subagent conversations of SID that have a transcript on disk, as (child_id, path)."""
    base = home or agy_home()
    rows = _query_db(
        "SELECT conversation_id FROM conversation_summaries WHERE parent_conversation_id = ? "
        "ORDER BY last_modified_time ASC, conversation_id ASC",
        (sid,),
        home=base,
    )
    seen: list[str] = [str(r[0]) for r in rows]
    if not seen:
        rows2 = _query_db(
            "SELECT conversation_id FROM conversation_parents WHERE parent_id = ? ORDER BY conversation_id ASC",
            (sid,),
            home=base,
        )
        seen = [str(r[0]) for r in rows2]
    out: list[tuple[str, Path]] = []
    for cid in seen:
        if (path := transcript_for(cid, home=base)) is not None:
            out.append((cid, path))
    return out


def subagent_files(path: Path, sid: str) -> list[tuple[str, Path]]:
    """Subagent logs for session transcript PATH (Antigravity or Claude Code), as (agent_name, path)."""
    if is_agy_transcript(path):
        return subagent_transcripts(sid)
    subdir = path.parent / sid / "subagents"
    return [(s.stem, s) for s in sorted(subdir.glob("*.jsonl"))] if subdir.is_dir() else []


def title_of(sid: str, home: Path | None = None) -> str | None:
    rows = _query_db("SELECT title FROM conversation_summaries WHERE conversation_id = ?", (sid,), home=home)
    return str(rows[0][0]) if rows and rows[0][0] else None


# --------------------------------------------------------------------------- reading as a transcript

def looks_like_agy(entries: list[dict]) -> bool:
    if not entries:
        return False
    first = entries[0]
    return ("step_index" in first and isinstance(first.get("source"), str)
            and first.get("type") in AGY_STEP_TYPES)


def looks_like_view(entries: list[dict]) -> bool:
    """Whether these entries are claude_view's of an Antigravity transcript."""
    return bool(entries) and "agyType" in entries[0]


def split_model_effort(model: str | None) -> tuple[str | None, str | None]:
    """Split Antigravity's combined model slug (`gemini-4-neon-xhigh`) into `(model, effort)`."""
    if not isinstance(model, str) or not model:
        return None, None
    m = EFFORT_SUFFIX.match(model)
    return (m.group("base"), m.group("effort")) if m else (model, None)


def _clean_user_prompt(content: str) -> str:
    if not isinstance(content, str):
        return ""
    if m := USER_REQUEST_RE.search(content):
        return m.group(1).strip()
    return WRAPPER_TAG_RE.sub("", content).strip()


def _normalize_tool(name: str, args: dict) -> tuple[str, dict]:
    """Normalize Antigravity tool names and input keys so metrics, tool_time, session_costs and sync.EDIT_TOOLS
    read them identically to Claude Code and Codex."""
    inp = dict(args) if isinstance(args, dict) else {"value": args}
    if name == "run_command":
        cmd = inp.get("CommandLine") or inp.get("command") or ""
        desc = inp.get("toolSummary") or inp.get("description") or ""
        return "Bash", {**inp, "command": cmd, **({"description": desc} if desc else {})}
    if name in ("edit_file", "replace_file_content", "multi_replace_file_content"):
        fp = inp.get("Path") or inp.get("TargetFile") or inp.get("file_path") or ""
        return "Edit", {**inp, **({"file_path": fp} if fp else {})}
    if name in ("write_file", "write_to_file"):
        fp = inp.get("Path") or inp.get("TargetFile") or inp.get("file_path") or ""
        return "Write", {**inp, **({"file_path": fp} if fp else {})}
    if name in ("read_file", "view_file"):
        fp = inp.get("Path") or inp.get("AbsolutePath") or inp.get("file_path") or ""
        return "Read", {**inp, **({"file_path": fp} if fp else {})}
    if name == "invoke_subagent":
        desc = inp.get("Role") or inp.get("TypeName") or inp.get("description") or ""
        return "Agent", {**inp, **({"description": desc} if desc else {})}
    if name == "ask_question":
        return "AskUserQuestion", inp
    return name, inp


def _usage(e: dict) -> dict:
    # Antigravity's input_tokens already excludes cache_read_tokens (verified against live stream-json + logs).
    return {
        "input_tokens": int(e.get("input_tokens") or 0),
        "cache_read_input_tokens": int(e.get("cache_read_tokens") or 0),
        "cache_creation_input_tokens": int(e.get("cache_write_tokens") or 0),
        "output_tokens": int(e.get("output_tokens") or 0),
        "output_tokens_details": {"thinking_tokens": int(e.get("thinking_tokens") or 0)},
    }


def _generic_is_error(e: dict, text: str) -> bool:
    if e.get("error"):
        return True
    if e.get("status") in ("ERROR", "FAILED", "CANCELED"):
        return True
    if m := EXIT_CODE_RE.search(text[:2000]):
        return int(m.group(1)) != 0
    return False


def _generic_result(e):
    raw_content = e.get("content") or ""
    text = raw_content if isinstance(raw_content, str) else json.dumps(raw_content)
    if e.get("error"):
        err_str = e["error"] if isinstance(e["error"], str) else json.dumps(e["error"])
        text = f"{text}\n{err_str}".strip() if text else err_str
    m_end = COMPLETED_AT_RE.search(text[:300])
    end_ts = m_end.group(1) if m_end else e.get("created_at")
    return text, end_ts


def claude_view(entries: list[dict], *, cursor=None) -> list[dict]:
    """An Antigravity transcript's entries as Claude Code transcript entries, one per line."""
    out: list[dict] = []
    pending = deque()  # (tool_use_id, source reference)
    asked: str | None = None  # when the model was last handed the turn

    if cursor:
        if "asked" in cursor.state:
            last = cursor.read(cursor.state["asked"])
            asked = _generic_result(last)[1] if last.get("type") == "GENERIC" else last.get("created_at")
        for ref, idx in cursor.state.get("pending", ()):
            step = cursor.read(ref).get("step_index", ref[0])
            pending.append((f"agy-call-{step}-{idx}", (ref, idx)))

    for i, e in enumerate(entries):
        kind = e.get("type")
        source = e.get("source")
        ts = e.get("created_at")
        step = e.get("step_index", cursor.start + i if cursor else i)
        filler = {"type": "agy", "agyType": kind or "UNKNOWN", "timestamp": ts}

        if kind == "USER_INPUT" and source == "USER_EXPLICIT":
            pending.clear()
            asked = ts
            if cursor:
                cursor.state["asked"] = cursor.reference(i)
            text = _clean_user_prompt(e.get("content") or "")
            out.append({
                "type": "user",
                "agyType": "USER_INPUT",
                "timestamp": ts,
                "uuid": f"agy-step-{step}",
                "message": {"role": "user", "content": text},
            })
        elif kind == "CHECKPOINT":
            pending.clear()
            asked = ts
            if cursor:
                cursor.state["asked"] = cursor.reference(i)
            pre = e.get("input_tokens")
            out.append({
                "type": "system",
                "subtype": "compact_boundary",
                "agyType": "CHECKPOINT",
                "timestamp": ts,
                "compactMetadata": {"trigger": "auto", **({"preTokens": pre} if pre else {})},
            })
        elif kind == "PLANNER_RESPONSE":
            model, effort = split_model_effort(e.get("model"))
            blocks: list[dict] = []
            if isinstance(e.get("thinking"), str) and e["thinking"]:
                blocks.append({"type": "thinking", "thinking": e["thinking"]})
            if isinstance(e.get("content"), str) and e["content"]:
                blocks.append({"type": "text", "text": e["content"]})
            for idx, tc in enumerate(e.get("tool_calls") or []):
                if not isinstance(tc, dict):
                    continue
                raw_name = tc.get("name") or "tool"
                norm_name, norm_inp = _normalize_tool(raw_name, tc.get("args") or {})
                cid = f"agy-call-{step}-{idx}"
                pending.append((cid, (cursor.reference(i), idx) if cursor else None))
                blocks.append({"type": "tool_use", "id": cid, "name": norm_name, "input": norm_inp})
            entry = {
                "type": "assistant",
                "agyType": "PLANNER_RESPONSE",
                "timestamp": ts,
                "effort": effort,
                "message": {
                    "id": f"agy-resp-{step}",
                    "role": "assistant",
                    "model": model,
                    "content": blocks,
                    "usage": _usage(e),
                },
            }
            if asked and ts and asked <= ts:
                entry["requestStart"] = asked
            out.append(entry)
        elif kind == "GENERIC" and pending:
            cid, _ = pending.popleft()
            text, end_ts = _generic_result(e)
            if cursor and end_ts:
                cursor.state["asked"] = cursor.reference(i)
            asked = end_ts or asked
            out.append({
                "type": "user",
                "agyType": "GENERIC",
                "timestamp": end_ts,
                "message": {
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": cid,
                        "content": text,
                        "is_error": _generic_is_error(e, text),
                    }],
                },
            })
        else:
            out.append(filler)
    if cursor:
        cursor.state["pending"] = [source for _, source in pending]
    return out
