"""Verify only the requested obligations in one private test run. Never replay or start a test here."""
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

import default_run
import guard_links
import run_evidence
import escapes


def _read(folder, relative):
    path = folder / relative
    if not path.is_file() or path.resolve() != path:
        raise ValueError("missing or indirect private evidence")
    return json.loads(path.read_bytes())


def revision(root, rev, files):
    """Read the named revision or the last jj snapshot without snapshotting the working copy."""
    import git_objects

    def jj(*args):
        return subprocess.run(["jj", "--ignore-working-copy", "--quiet", *args], cwd=root, capture_output=True, text=True)

    with git_objects.offline():
        if not rev:
            rev = jj("log", "--no-graph", "-r", "@", "-T", "commit_id").stdout.strip()
        if not re.fullmatch("[0-9a-f]{12,64}", rev):
            raise ValueError("give a Git revision of at least 12 hex digits")
        commit = git_objects.git(root, "rev-parse", "--verify", rev + "^{commit}").stdout.decode().strip()
        if not re.fullmatch("[0-9a-f]{40,64}", commit):
            raise ValueError("revision unavailable")
        tree = git_objects.git(root, "rev-parse", "--verify", commit + "^{tree}").stdout.decode().strip()
        saved = git_objects.tree_files(root, jj, [(commit, f) for f in files])
        if any(saved[commit, f] != (root / f).read_bytes() for f in files):
            raise ValueError("the selected guard definition differs from that revision")
    return commit, tree


def _case(doc, link):
    data = doc.get("replayEvidence")
    if not data or data.get("schema") != "saved-replays/v1":
        return "unavailable"
    rows = [r for r in data["cases"] if (r["component"], r["id"]) == (link["target"], link["name"])]
    if not rows:
        return "left out" if data["complete"] else "incomplete"
    if len(rows) != 1:
        return "ambiguous"
    row, = rows
    if row["file"] != Path(link["file"]).name or row["digest"] != link["digest"]:
        return "mismatch"
    if row["status"] == "matched" and data["complete"] is not True:
        return "incomplete"
    return row["status"] if row["status"] in ("matched", "mismatch", "refused", "timed out", "unavailable") else "incomplete"


def _attempt(folder, doc, link):
    target, name = link["target"], link["name"]
    targets = doc["selected"] if link["kind"] == "python" else doc.get("rustTargets", [])
    if not isinstance(targets, list):
        return "unavailable"
    selected = target in targets
    first, retry = [], False
    for ref in doc["attempts"]:
        if ref["target"] != target:
            continue
        slot = ref["log"]
        if not re.fullmatch("[0-9a-f]{32}/output.log", slot):
            return "unavailable"
        row = _read(folder, Path(slot).with_name("attempt.json"))
        if row.get("run") != doc["id"] or any(row[k] != ref[k] for k in ("log", "target", "number")):
            return "unavailable"
        if row["build"] is True:
            continue
        if row["build"] is not False or not selected or type(row["number"]) is not int:
            return "incomplete"
        cases = [c["status"] for c in row["cases"] if c["name"] == name]
        if row["number"] == 1:
            first.append((row, cases))
        elif cases:
            retry = True
    if retry:
        return "retry-only"
    if not first:
        return "unavailable" if selected else "left out"
    if len(first) != 1:
        return "ambiguous"
    row, cases = first[0]
    if row.get("failureKind") == "timeout" or row["exit"] == 124:
        return "timed out"
    if row["complete"] is not True or row.get("unexecuted") or row.get("fixtureErrors"):
        return "incomplete"
    if not cases:
        return "left out"
    if len(cases) != 1:
        return "ambiguous"
    if cases[0] != "passed":
        return {"skipped": "skipped", "failed": "mismatch", "error": "mismatch"}.get(cases[0], "incomplete")
    plan = row.get("planned")
    if (type(row["exit"]) is not int or row["exit"] != 0 or row.get("failureKind")
            or not isinstance(plan, list) or Counter(plan) != Counter(c["name"] for c in row["cases"])
            or any(row.get(k) != n for k, n in run_evidence.counts(row["cases"]).items())):
        return "incomplete"
    if link["tier"] in ("proof", "timing"):
        profile = "TEST_COST" if link["kind"] == "python" else "JVMCONTRACT_TEST_TIER"
        if row["profile"].get(profile) != link["tier"]:
            return "left out"
    return "matched"


def assess(folder, doc, link, tree, root):
    """A summary, a build, a namesake in a different target or a proxy proves nothing here."""
    try:
        if doc["schema"] != "test-run/v1" or doc["id"] != folder.name:
            return "unavailable"
        if doc.get("result") not in ("clean-pass", "verified-retry", "failed/incomplete"):
            return "incomplete"
        if doc.get("treeVerified") is not True or not all(re.fullmatch("[0-9a-f]{40,64}", doc.get(k, "")) for k in ("tree", "endTree")):
            return "incomplete"
        if not all(default_run.covers(doc["tree"], other, root) for other in (tree, doc["endTree"])):
            return "stale tree"
        return _case(doc, link) if link["kind"] == "replay" else _attempt(folder, doc, link)
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return "unavailable"


def verify(root, run, *, escape=None, guard=(), rev=None):
    if not re.fullmatch(r"[0-9a-f]{32}", run):
        raise ValueError("give the 32 hex digits of a test run ID")
    if escape is not None and not escape.startswith(("VF-", "esc-")):
        raise ValueError("give an escape ID or VF")
    rows = escapes.records(root)
    links, errors = guard_links.inspect(root, rows)
    if errors:
        raise ValueError("guard metadata · " + errors[0])
    selected = {r["id"] for r in escapes.lookup(root, escape)} if escape else {r["id"] for r in rows}
    links = [g for g in links if g["escape"] in selected]
    if guard:
        for query in guard:
            if not any(query in (g["selector"], g["identity"]) for g in links):
                raise ValueError("no such guard in the requested scope")
        links = [g for g in links if set(guard).intersection((g["selector"], g["identity"]))]
    if not links:
        raise ValueError("no active guards for this request")
    files = {"lib/tests/costs.json", *(g["file"] for g in links),
             *(f"{escapes.FOLDER}/{g['escape']}.json" for g in links),
             *(f"replays/{g['target']}/component.py" for g in links if g["kind"] == "replay")}
    folder = run_evidence.home().resolve() / run
    try:
        doc = _read(folder, "run.json")
    except (OSError, ValueError):
        doc = {}
    commit, tree = revision(root, rev, files)
    for link in links:
        link.update(linked=True, execution=assess(folder, doc, link, tree, root))
    return dict(run=run, revision=commit, tree=tree, guards=links,
                passed=all(g["execution"] == "matched" for g in links))
