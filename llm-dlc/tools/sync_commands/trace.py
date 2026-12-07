"""The `sync.py trace` command."""
from __future__ import annotations

import sys
import json


def run(sync, args: list[str]) -> int:
    """`sync.py trace [REV]`: what the LLM-Trace lines of a commit (default @-) resolve to in this checkout now.
    For each: the session and its summary, and the log: public at its URL, withdrawn and why, or pending, with
    where it is stored meanwhile. Reads no working copy and contacts nothing."""
    if len(args) > 1:
        print("usage: sync.py trace [REV]", file=sys.stderr)
        return 2
    r = sync.jj("--ignore-working-copy", "log", "--no-graph", "-r", args[0] if args else "@-", "-T", sync.COMMIT_TEMPLATE)
    if r.returncode:
        print(f"cannot read that revision: {r.stderr.strip()[:200]}", file=sys.stderr)
        return 1
    roots = None
    for row in r.stdout.splitlines():
        change, commit, _, desc = row.split("\t", 3)
        desc = json.loads(desc)
        found = [(sid, sha) for sid, sha in sync.TRAILER_RE.findall(desc)]
        print(f"{change[:12]} {commit[:12]}  {sync.commit_summary(desc) or '(no description)'}" + ("" if found else "\n  no LLM-Trace line"))
        for sid, sha in found:
            m = sync.load_manifest(sid)
            info = (m.get("logs") or {}).get(sha) if sha else None
            print(f"  session {sid}" + (f"  {m.get('title') or ''}".rstrip() if m else "  (no manifest of it in this checkout: its workspace's line brings it)"))
            if m:
                print(f"    summary  {sync.summary_path(sid).relative_to(sync.REPO)}")
            if not sha:
                print("    log      not named (a trailer from before logs were named by their hash)")
                continue
            if info and info.get("withdrawn"):
                state = f"withdrawn: {info['withdrawn']}"
                if info.get("withheldOccurrence"):
                    state += f" (restricted occurrence {info['withheldOccurrence']})"
            elif info and info.get("url"):
                state = f"public  {info['url']}"
            elif (new := sync.sealed_again(m.get("logs"), sha)):
                url = sync.published_as(m.get("logs"), sha)[1]
                state = (f"sealed again before its upload as {new[:12]}, with the values a person approved put back and the "
                         "values of review kinds nobody approved redacted: " + (f"public  {url}" if url else "pending")
                         + "; the log as the commit names it is in the private archive")
            elif sync.log_path(sid, sha).exists():
                state = "pending: stored in this workspace; a promotion uploads it"
            else:
                roots = sync.workspace_roots() if roots is None else roots
                rel = sync.log_path(sid, sha).relative_to(sync.REPO)
                where = next((str(root) for root in roots if (root / rel).exists()), None)
                state = (f"pending: stored in the workspace {where}; a promotion takes it from there" if where else
                         "pending, and stored in no workspace of this machine" + ("" if info else "; the manifest here does not list it"))
            print(f"    log      {sha[:12]}  {state}")
            print(f"    originals  python3 llm-dlc/tools/artifacts.py list --session {sid}")
    return 0
