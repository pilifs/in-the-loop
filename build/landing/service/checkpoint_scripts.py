"""Run a pinned set of checks. Only the existing checkpoint writer can publish."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import checkpoint
import default_run
import git_objects
import publication_guard
from publication_guard.gates import public_target
import run_evidence
import script_targets

from factory.base.refs import LINE, OID
from factory.services import claim_review

DEVELOP = "refs/remotes/origin/develop"
SYNC = "llm-dlc/tools/sync.py"
SERVICE = re.compile(r"Render (metrics|script inventory)|Record the brief queue's handover|Merge [0-9a-f]{40}|"
                     r"Job results · .+|Name the fault records in the tests that guard them")


class Stopped(ValueError):
    """Only messages suitable for the public command. Never include claim or hold content."""


def require(condition, reason):
    if not condition:
        raise Stopped(reason)


def git(root, *args):
    result = git_objects.git(root, "--no-replace-objects", *args, data=b"")
    require(result.returncode == 0, f"Git {args[0]} failed. Check the selected revisions and repository.")
    return result.stdout.decode().strip()


def commit(root, ref):
    value = git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
    require(re.fullmatch(OID, value), "Expected one commit.")
    return value


def remote(root):
    value = git(root, "ls-remote", "--exit-code", "origin", "refs/heads/develop").split()
    require(len(value) == 2 and re.fullmatch(OID, value[0]) and value[1] == "refs/heads/develop",
            "Cannot identify remote develop.")
    return value[0]


@dataclass(frozen=True)
class Range:
    root: Path
    base: str
    revision: str
    workspace: Path
    policy: Path

    @property
    def services(self):
        return SimpleNamespace(repo=SimpleNamespace(REPO=self.root))


def line_review(span):
    """Private watcher records cover queued ancestry and individually reviewed direct commits."""
    def ids(name):
        return {m[0] for line in (span.policy / name).read_text().splitlines() if (m := re.match(OID, line))}

    queued = ids("land-queue.txt")
    read = ids("line-read.txt")
    for sha in queued:
        git(span.root, "merge-base", "--is-ancestor", sha, span.revision)
    log = git(span.root, "log", "--first-parent", "--no-show-signature", "--format=%H %s",
              span.base + ".." + span.revision, "--not", *sorted(queued))
    for row in log.splitlines():
        sha, _, subject = row.partition(" ")
        require(sha in read or SERVICE.fullmatch(subject), "The writer line has unreviewed commits.")


def output(root, args):
    result = subprocess.run(args, cwd=root, stdin=subprocess.DEVNULL, capture_output=True)
    require(result.returncode == 0, f"Command exited {result.returncode}.")
    return result.stdout.decode()


def clean_run(record, base, tree):
    request = record.get("quickSelection", {}).get("request", {})
    replay = record.get("replaySummary", {})
    # The runner emits an empty selection without an end tree or replays when no target is reached.
    empty = record.get("selected") == [] and "endTree" not in record and "replaySummary" not in record
    complete = (record.get("treeVerified") is True and record.get("endTree") == tree
                and replay.get("complete") is True and isinstance(replay.get("counts"), dict)
                and set(replay["counts"]) == {"matched"} and replay["counts"]["matched"] > 0)
    return (record.get("schema") == "test-run/v1" and record.get("result") == "clean-pass"
            and record.get("scope") == "changed-quick" and request.get("bases") == [base]
            and request.get("policy") == "ordinary" and request.get("only") is None and not request.get("rustTestFilter")
            and record.get("tree") == tree and (empty or complete))


def quick(span):
    root = span.workspace
    identity = default_run.tree_of("@", root)
    require(identity, "Cannot establish the test workspace tree.")
    tree = identity[0]
    if span.revision:
        expected = git(span.root, "rev-parse", span.revision + "^{tree}")
        require(tree == expected, "Use --workspace with a clean jj workspace at the selected commit.")
    args = [sys.executable, "lib/tools/test_costs.py", "run", "--changed", "--from", span.base]
    # Keep failures available to the operator without streaming test output into a session.
    scratch = Path(os.environ.get("TMPDIR") or Path.home() / ".cache/in-the-loop")
    scratch.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="factory-quick-", dir=scratch))
    for phase, flags in (("preview", ["--dry-run"]), ("run", [])):
        path = folder / (phase + ".log")
        with path.open("wb") as log:
            code = subprocess.run([*args, *flags], cwd=root, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT).returncode
        require(code == 0, f"Quick {phase} failed. See {path}")
    with path.open(errors="replace") as log:
        ids = [line.strip().removeprefix(run_evidence.BEGIN) for line in log if line.startswith(run_evidence.BEGIN)]
    require(len(ids) == 1 and re.fullmatch("[0-9a-f]{32}", ids[0]), f"Missing unique test evidence. See {path}")
    record = json.loads((run_evidence.home() / ids[0] / "run.json").read_bytes())
    ok = record.get("id") == ids[0] and clean_run(record, span.base, tree)
    end = default_run.tree_of("@", root)
    require(end and end[0] == tree, f"Test tree changed. See {path}")
    verdict = "clean first pass" if ok else "test or replay evidence did not clear the check"
    return ok, f"run {ids[0]} · {verdict} · {path}"


def rehearsal_receipt(text):
    """Find one standalone receipt among progress lines, skipping entire unrelated JSON values."""
    decoder = json.JSONDecoder()
    receipt = None
    end = 0
    for line in re.finditer(r"(?m)^[ \t]*([\[{])", text):
        if line.start() < end:
            continue
        try:
            value, end = decoder.raw_decode(text, line.start(1))
        except json.JSONDecodeError:
            continue
        if not isinstance(value, dict) or value.get("schema") != checkpoint.RECEIPT_SCHEMA:
            continue
        require(receipt is None, "Ambiguous checkpoint receipts.")
        require(not text[end:].partition("\n")[0].strip(), "Unexpected text after checkpoint receipt.")
        receipt = value
    require(receipt is not None, "No checkpoint receipt in rehearsal output.")
    return receipt


def check(span, action):
    if action == "changed-tests":
        return quick(span)
    root, base, rev = span.root, span.base, span.revision
    if action == "claim-review":
        return claim_review.review(root, base, rev, span.policy / "sec-ok.txt")
    if action == "held-results":
        places = checkpoint.placements(span.services, rev, [base], strict=True)
        issues = checkpoint.held_back(span.services, places, rev, base)
        return not issues, f"{len(issues)} blocking issues"
    if action == "redaction-impact":
        data = json.loads(output(root, [sys.executable, "factory", "redaction", "impact", "--rev", rev, "--json"]))
        return data["checkpoint"]["state"] == "no hold found", "outgoing range"
    if action == "checkpoint-dry-run":
        text = output(root, [sys.executable, SYNC, "checkpoint", "--dry-run", "--rev", rev])
        # A successful no-op or a receipt for a different remote base is not a rehearsal.
        receipt = rehearsal_receipt(text)
        valid = (receipt.get("remote") == "origin"
                 and receipt.get("before") == base and receipt.get("after") == rev and receipt.get("bookmark") == "develop")
        return valid, "checkpoint rehearsal"
    raise Stopped("Unknown check.")


def result(span, item):
    try:
        ok, detail = check(span, item["action"])
    except Stopped as error:
        ok, detail = False, str(error)
    except Exception as error:
        ok, detail = False, f"{type(error).__name__} reading check inputs. No clearance."
    return dict(name=item["name"], action=item["action"], ok=ok, detail=detail)


def check_stop_file(span):
    try:
        (span.policy / "NO-PUSH").lstat()
    except FileNotFoundError:
        return
    raise Stopped("NO-PUSH is present.")


def publish(span):
    """Preserve the watcher recording wrapper and verify the actual destination."""
    check_stop_file(span)
    recorder = Path.home() / ".local/share/in-the-loop/itl-recording/rec"
    output(span.root, [str(recorder), "watcher", sys.executable, SYNC, "checkpoint", "--rev", span.revision])
    require(remote(span.root) == span.revision, "Checkpoint requested but remote develop is unconfirmed.")


def execute(root, plan, since=None, rev=None, workspace=None):
    try:
        return _execute(root, plan, since, rev, workspace)
    except Stopped:
        raise
    except Exception as error:
        raise Stopped(f"{type(error).__name__} checking prerequisites or checkpoint status. Verify before retrying.") from None


def _execute(root, plan, since, rev, workspace):
    items = plan["checks"]
    tests_only = len(items) == 1 and items[0]["action"] == "changed-tests"
    require(not since or tests_only, "--from applies only to quick tests.")
    require(not workspace or any(i["action"] == "changed-tests" for i in items), "--workspace requires a test target.")
    base = commit(root, since or DEVELOP)
    revision = ""
    if not tests_only or rev:
        if publication_guard.protected(root):
            revision = public_target(root, rev or "public", readonly=True)
            require(revision, "No authorized public selection.")
        else:
            revision = commit(root, rev or LINE)
        git(root, "merge-base", "--is-ancestor", base, revision)
    span = Range(root, base, revision, Path(workspace).resolve() if workspace else root,
                 Path.home() / ".cache/in-the-loop/writer-tmp")
    rehearsal = any(i["action"] == "checkpoint-dry-run" for i in items)
    if plan["publishes"]:
        require(not rev, "Checkpoint uses the writer selection. Use preflight to inspect another revision.")
        check_stop_file(span)
        line_review(span)
    if not tests_only:
        require(not checkpoint.altered_view(span.services), "Altered repository view.")
        require(git(root, "rev-parse", "--is-shallow-repository") == "false", "A full checkout is required.")
    if rehearsal:
        require(remote(root) == base, "Local origin/develop is stale. Refresh it before rehearsal.")
        require(base != revision, "Nothing to rehearse. Remote develop is already at the selected commit.")
    with ThreadPoolExecutor(max_workers=len(items)) as pool:
        rows = list(pool.map(lambda item: result(span, item), items))
    report = dict(target=plan["target"], base=base, revision=revision or "working copy",
                  results=rows, ok=all(r["ok"] for r in rows), published=False)
    if not tests_only and commit(root, DEVELOP) != base:
        report.update(ok=False, message="Local origin/develop changed during checks.")
    if plan["publishes"] and report["ok"]:
        require(script_targets.passed(rows), "All five checks must pass in this invocation.")
        require(remote(root) == base, "Develop changed during checks.")
        if publication_guard.protected(root):
            require(public_target(root, "public", readonly=True) == revision, "Public selection changed.")
        else:
            require(commit(root, LINE) == revision, "Writer line changed during checks.")
        line_review(span)
        publish(span)
        report.update(published=True, message="Remote develop confirmed at the tested revision.")
    return report
