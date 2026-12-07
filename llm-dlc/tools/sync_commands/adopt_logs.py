"""The `sync.py adopt-logs` command."""
from __future__ import annotations

import sys
import json


def run(sync, args: list[str]) -> int:
    """`sync.py adopt-logs [--json]`: exit 0 when every log a manifest names has a checked answer and every unpublished
    trace line is bound, here or in a workspace it names; 1 when bytes or a binding are missing, each said."""
    if set(args) - {"--json", "--local"}:
        print("usage: sync.py adopt-logs [--json] [--local]", file=sys.stderr)
        return 2
    result = sync.adoption(remote="--local" not in args)
    problems = sync.adoption_problems(result)
    if "--json" in args:
        print(json.dumps({**result, "problems": problems}, indent=1))
    else:
        for r in result["logs"]:
            if r["state"] == "adopted":
                print(f"{r['session']}: log {r['sha256'][:12]}, from {r['from']}" + (f" (a damaged file was set aside as {r['damaged']})" if r.get("damaged") else ""))
            elif r.get("damaged") and r["state"] != "missing":  # a published log's copy here: said, since nothing else says it
                print(f"{r['session']}: log {r['sha256'][:12]} is {r['state']}, and a damaged file here was set aside as {r['damaged']}")
        c = result["counts"]
        print(f"{c['present']} log(s) stored and sound, {c['adopted']} taken, {c['public']} published and not stored here, "
              f"{c['withdrawn']} withdrawn, {c['missing']} missing; {len(result['unbound'])} trace line(s) with no binding here")
        for p in problems:
            print("MISSING", p, file=sys.stderr)
    pending = [u for u in result["unbound"] if u["listed_in"]]
    return 1 if any(r["state"] == "missing" for r in result["logs"]) or len(pending) != len(result["unbound"]) or result.get("unknown") else 0
