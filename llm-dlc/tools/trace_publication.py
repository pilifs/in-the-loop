"""Reconcile a freeze's publication acknowledgments with a still-growing session manifest."""
import copy
import json
import re
import subprocess


def reconcile(base, left, right, expected_url):
    sid = base.get("session_id")
    if not sid or any(side.get("session_id") != sid for side in (left, right)):
        return None
    for frozen, active in ((left, right), (right, left)):
        if {k:v for k,v in base.items() if k != "logs"} != {k:v for k,v in frozen.items() if k != "logs"}:
            continue
        old, new = base.get("logs", {}), frozen.get("logs", {})
        if old.keys() != new.keys():
            continue
        merged = copy.deepcopy(active)
        kept = merged.setdefault("logs", {})
        valid = True
        for sha in sorted(old):
            before, after = old[sha], new[sha]
            if before == after:
                continue
            url = expected_url(sid, sha)
            if (not re.fullmatch("[a-f0-9]{64}", sha) or set(before) - {"bytes", "lines", "gzip_bytes", "url"}
                    or before.get("url") or after != {**before, "url":url}
                    or (sha in kept and kept[sha] not in (before, after))):
                valid = False
                break
            kept[sha] = dict(after)
        if valid and new != old:
            return merged
    return None


def merged_manifests(root, jj, conflicts, expected_url):
    parents = jj("log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\\n"').stdout.split()
    if len(parents) != 2:
        return
    def git(*args):
        return subprocess.run(["git", *args], cwd=root, capture_output=True)
    base = git("merge-base", "--all", *parents)
    if base.returncode or len(base.stdout.split()) != 1:
        return
    ancestor = base.stdout.decode().strip()
    paths = [set(git("diff", "--name-only", ancestor, rev, "--", "llm-dlc/traces").stdout.decode().splitlines())
             for rev in parents]
    for path in sorted(paths[0] & paths[1]):
        if not re.fullmatch(r"llm-dlc/traces/[0-9a-f-]{36}/manifest\.json", path):
            continue
        try:
            docs = [json.loads(git("show", rev + ":" + path).stdout) for rev in [ancestor, *parents]]
            merged = reconcile(*docs, expected_url)
            if merged is None:
                continue
            if path not in conflicts:
                # Preserve local work. A clean textual merge can attach an old URL to a newer log at the same line.
                actual = json.loads((root / path).read_bytes())
                if {k:v for k,v in actual.items() if k != "logs"} != {k:v for k,v in merged.items() if k != "logs"}:
                    continue
                if any(sha not in merged["logs"] or {k:v for k,v in info.items() if k!="url"} !=
                       {k:v for k,v in merged["logs"][sha].items() if k!="url"} for sha,info in actual["logs"].items()):
                    continue
                if merged == actual:
                    continue
            yield path, merged
        except (OSError, KeyError, ValueError):
            continue
