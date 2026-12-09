#!/usr/bin/env python3
"""Antigravity PreToolUse safety guard mirroring .claude/settings.json deny rules and .codex/rules/llm-dlc.rules.

Reads Antigravity's camelCase PreToolUse JSON payload from stdin:
    {"toolCall": {"id": "...", "name": "...", "args": {...}}, "cwd": "...", ...}

On a blocked tool call, exits 0 and emits:
    {"decision": "deny", "reason": "..."}

On an allowed (non-blocked) tool call, exits 0 and emits empty stdout so Antigravity falls through to its
configured permission preset without denying or over-broadly auto-approving calls (agy 1.5.25 treats an empty
JSON object `{}` with a missing `decision` field as deny with an empty reason; empty stdout falls through).

Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

WRITE_TOOLS = frozenset({"edit_file", "write_file", "replace_file_content", "multi_replace_file_content", "write_to_file"})
READ_TOOLS = frozenset({"read_file", "view_file"})
SHELL_TOOLS = frozenset({"run_command"})

# Files no agent may edit directly (person-only decisions).
DENIED_WRITE_SUFFIXES = (
    "llm-dlc/allowlist.json",
    "llm-dlc/reviewed-findings.json",
)

# Sensitive local credential/state files no agent may read.
DENIED_READ_PATTERNS = (
    re.compile(r"(?:^|/)\.config/in-the-loop/r2-originals-"),
    re.compile(r"(?:^|/)\.config/in-the-loop/delegation-key$"),
    re.compile(r"(?:^|/)\.config/llm-traces/"),
    re.compile(r"(?:^|/)\.gemini/antigravity-cli/antigravity-oauth-token$"),
    re.compile(r"(?:^|/)\.claude\.json$"),
    re.compile(r"(?:^|/)llm-dlc/infra/langfuse/\.env$"),
    re.compile(r"(?:^|/)\.local/state/llm-traces/finding-(?:ids\.key|values\.json)$"),
)

# Shell command patterns blocked from agent sessions.
DENIED_COMMAND_PATTERNS = (
    (re.compile(r"\bsync\.py\s+allow\s+(?:approve|add|vouch|rekey)\b"),
     "Approving/adding/vouching allow-list entries is person-only (run from your own terminal)."),
    (re.compile(r"\bsync\.py\s+review\s+accept\b"),
     "Accepting redaction findings is person-only (run from your own terminal)."),
    (re.compile(r"\bsync\.py\s+delegate\s+on\b"),
     "Enabling watcher redaction delegation is person-only (run from your own terminal)."),
    (re.compile(r"\bsingle_run\.py\s+message\b.*(?:--file|--text|--stdin|-f\b)"),
     "Changing a run's continue message is person-only (run from your own terminal)."),
    (re.compile(r"\bpipeline\.py\s+sources\s+(?:allow|replace)\b"),
     "Allowing external sources or stand-ins is person-only (run from your own terminal)."),
    (re.compile(r"\bartifacts\.py\s+withdraw\b(?!.*--dry-run)"),
     "Withdrawing archive records is person-only (use --dry-run to preview)."),
    (re.compile(r"\bsync\.py\s+(?:push|release)\b.*--skip-tests\b"),
     "`--skip-tests REASON` is for the user alone (run from your own terminal)."),
    (re.compile(r"(?:^|[\s'\"/])(?:llm-dlc/)?reviewed-findings\.json\b"),
     "Direct shell access to reviewed-findings.json is blocked; use sync.py review accept from your own terminal."),
    (re.compile(r"(?:>|>>|\b(?:tee|sed|perl|python3?|mv|cp|rm|truncate|jq)\b).*(?:^|[\s'\"/])(?:llm-dlc/)?allowlist\.json\b"),
     "Modifying allowlist.json via shell is blocked; use sync.py allow propose."),
    (re.compile(r"\.config/in-the-loop/(?:r2-originals-|delegation-key)"),
     "Reading or referencing private archive tokens or delegation keys is blocked."),
    (re.compile(r"\.config/llm-traces/(?:cloudflare-token|r2-credentials)"),
     "Reading or referencing trace upload credentials is blocked."),
    (re.compile(r"\.gemini/antigravity-cli/antigravity-oauth-token"),
     "Reading or referencing Antigravity OAuth tokens is blocked."),
    (re.compile(r"(?:^|[\s'\"/~])\.claude\.json\b"),
     "Reading ~/.claude.json is blocked (contains account identifiers)."),
    (re.compile(r"\bfinding-(?:ids\.key|values\.json)\b"),
     "Reading or referencing private finding state is blocked."),
)


def _norm_path(raw: str, cwd: str) -> str:
    p = os.path.expanduser(raw)
    if not os.path.isabs(p) and cwd:
        p = os.path.normpath(os.path.join(cwd, p))
    else:
        p = os.path.normpath(p)
    return p.replace("\\", "/")


def check(payload: dict) -> dict | None:
    call = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
    name = call.get("name") or ""
    args = call.get("args") if isinstance(call.get("args"), dict) else {}
    cwd = str(payload.get("cwd") or "")

    if name in WRITE_TOOLS:
        target = args.get("Path") or args.get("TargetFile") or args.get("file_path") or ""
        if isinstance(target, str) and target:
            norm = _norm_path(target, cwd)
            for suffix in DENIED_WRITE_SUFFIXES:
                if norm == suffix or norm.endswith("/" + suffix):
                    return {"decision": "deny", "reason": f"Agents may not edit {suffix} directly; use sync.py allow propose."}

    if name in READ_TOOLS:
        target = args.get("Path") or args.get("AbsolutePath") or args.get("file_path") or ""
        if isinstance(target, str) and target:
            norm = _norm_path(target, cwd)
            for pat in DENIED_READ_PATTERNS:
                if pat.search(norm):
                    return {"decision": "deny", "reason": f"Blocked reading protected credential/state file: {Path(norm).name}"}

    if name in SHELL_TOOLS:
        cmd = args.get("CommandLine") or args.get("command") or ""
        if isinstance(cmd, str) and cmd:
            for pat, reason in DENIED_COMMAND_PATTERNS:
                if pat.search(cmd):
                    return {"decision": "deny", "reason": reason}

    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    decision = check(payload if isinstance(payload, dict) else {})
    if decision is not None:
        print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    sys.exit(main())
