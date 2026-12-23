"""The `sync.py adopt-logs` command."""
from __future__ import annotations

from sync_interfaces import Services

import json
import re
import sys

USAGE = "usage: sync.py adopt-logs [--json] [--local] [--session SID ...] [--digest SHA ...] [--materialize]"
SHA_RE = re.compile(r"[0-9a-f]{64}")


def run(services: Services, args: list[str]) -> int:
    as_json = False
    local = False
    materialize = False
    sessions: list[str] = []
    digests: list[str] = []
    it = iter(args)
    for arg in it:
        if arg == "--json":
            as_json = True
        elif arg == "--local":
            local = True
        elif arg == "--materialize":
            materialize = True
        elif arg == "--session":
            sid = next(it, None)
            if not sid or sid.startswith("-"):
                print(USAGE, file=sys.stderr)
                return 2
            sessions.append(sid)
        elif arg.startswith("--session="):
            sid = arg.split("=", 1)[1]
            if not sid:
                print(USAGE, file=sys.stderr)
                return 2
            sessions.append(sid)
        elif arg == "--digest":
            sha = next(it, None)
            if not sha or not SHA_RE.fullmatch(sha):
                print(USAGE, file=sys.stderr)
                return 2
            digests.append(sha)
        elif arg.startswith("--digest="):
            sha = arg.split("=", 1)[1]
            if not SHA_RE.fullmatch(sha):
                print(USAGE, file=sys.stderr)
                return 2
            digests.append(sha)
        else:
            print(USAGE, file=sys.stderr)
            return 2
    if sessions or digests:
        manifests = services.traces.all_manifests()
        unknown = [sid for sid in sessions if sid not in manifests]
        if unknown:
            print(f"unknown session(s) in this tree: {', '.join(unknown)}", file=sys.stderr)
            return 2
        if digests:
            scope = {sid: manifests[sid] for sid in sessions} if sessions else manifests
            known = {sha for m in scope.values() for sha in (m.get("logs") or {})}
            missing_digests = [sha for sha in digests if sha not in known]
            if missing_digests:
                print(f"digest(s) not listed in selected manifest(s): {', '.join(missing_digests)} "
                      "(adopt-logs cannot add a manifest binding)", file=sys.stderr)
                return 2
        materialize = True
    result = services.traces.adoption(remote=not local, materialize=materialize,
                                      sessions=set(sessions) if sessions else None,
                                      digests=set(digests) if digests else None)
    problems = services.traces.adoption_problems(result)
    if as_json:
        print(json.dumps({**result, "problems": problems}, indent=1))
    else:
        for r in result["logs"]:
            if r["state"] == "adopted":
                print(f"{r['session']}: log {r['sha256'][:12]}, materialized from {r['from']}" + (f" (a damaged file was set aside as {r['damaged']})" if r.get("damaged") else ""))
            elif r["state"] == "archived" and r.get("from"):
                print(f"{r['session']}: log {r['sha256'][:12]}, recovered to host archive from {r['from']}" + (f" (a damaged file was set aside as {r['damaged']})" if r.get("damaged") else ""))
            elif r.get("damaged") and r["state"] != "missing":  # a published/archived log's copy here: said, since nothing else says it
                print(f"{r['session']}: log {r['sha256'][:12]} is {r['state']}, and a damaged file here was set aside as {r['damaged']}")
        c = result["counts"]
        resealed = f", {c['resealed']} resealed" if c.get("resealed") else ""
        print(f"{c['present']} log(s) stored and sound, {c['archived']} verified in host archive, {c['adopted']} materialized locally, "
              f"{c['public']} published and not stored here{resealed}, {c['withdrawn']} withdrawn, {c['missing']} missing; "
              f"{len(result['unbound'])} trace line(s) with no binding here")
        for p in problems:
            label = "REFUSED" if "cannot be materialized" in p else "MISSING"
            print(label, p, file=sys.stderr)
    return int(bool(problems))
