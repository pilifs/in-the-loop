"""The `sync.py trace` command."""
from __future__ import annotations

from sync_interfaces import Services

import sys
import json


def run(services: Services, args: list[str]) -> int:
    from factory.landing.writer_workspace import configured
    machine = "--json" in args
    root = services.repo.REPO
    git_checkout = (root / ".git").exists() or (root / "HEAD").is_file() and (root / "objects").is_dir()
    if machine or configured(root) or git_checkout and not (root / ".jj").exists():
        from factory.landing import writer_trace
        return writer_trace.run(services, [arg for arg in args if arg != "--json"], machine)
    if len(args) > 1:
        print("usage: sync.py trace [REV]", file=sys.stderr)
        return 2
    r = services.repo.jj("--ignore-working-copy", "log", "--no-graph", "-r", args[0] if args else "@-", "-T", services.repo.COMMIT_TEMPLATE)
    if r.returncode:
        print(f"cannot read that revision: {r.stderr.strip()[:200]}", file=sys.stderr)
        return 1
    roots = None
    for row in r.stdout.splitlines():
        change, commit, _, desc = row.split("\t", 3)
        desc = json.loads(desc)
        found = [(sid, sha) for sid, sha in services.repo.TRAILER_RE.findall(desc)]
        print(f"{change[:12]} {commit[:12]}  {services.repo.commit_summary(desc) or '(no description)'}" + ("" if found else "\n  no LLM-Trace line"))
        for sid, sha in found:
            m = services.traces.load_manifest(sid)
            info = (m.get("logs") or {}).get(sha) if sha else None
            print(f"  session {sid}" + (f"  {m.get('title') or ''}".rstrip() if m else "  (no manifest of it in this checkout: its workspace's line brings it)"))
            if m:
                print(f"    summary  {services.traces.summary_path(sid).relative_to(services.repo.REPO)}")
            if not sha:
                print("    log      not named (a trailer from before logs were named by their hash)")
                continue
            if info and info.get("withdrawn"):
                state = f"withdrawn: {info['withdrawn']}"
                if info.get("withheldOccurrence"):
                    state += f" (restricted occurrence {info['withheldOccurrence']})"
            elif info and info.get("url"):
                state = f"public  {info['url']}"
            elif (new := services.traces.sealed_again(m.get("logs"), sha)):
                url = services.traces.published_as(m.get("logs"), sha)[1]
                state = (f"sealed again before its upload as {new[:12]}, with the values a person approved put back and the "
                         "values of review kinds nobody approved redacted: " + (f"public  {url}" if url else "pending")
                         + "; the log as the commit names it is in the private archive")
            elif services.traces.log_path(sid, sha).exists():
                state = "pending: stored in this workspace; a promotion uploads it"
            else:
                roots = services.repo.workspace_roots() if roots is None else roots
                rel = services.traces.log_path(sid, sha).relative_to(services.repo.REPO)
                where = next((str(root) for root in roots if (root / rel).exists()), None)
                state = (f"pending: stored in the workspace {where}; a promotion takes it from there" if where else
                         "pending, and stored in no workspace of this machine" + ("" if info else "; the manifest here does not list it"))
            print(f"    log      {sha[:12]}  {state}")
            print(f"    originals  python3 llm-dlc/tools/artifacts.py list --session {sid}")
    return 0
