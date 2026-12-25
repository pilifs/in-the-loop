"""Decide whether a fix merits a return to the author and preserve interrupted edits.

Compare immutable revisions, including the actual contents of a changed brief. The queue
owns dispatch and the writer owns admission and controller identity.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

from factory.briefs import durable_brief, regression_record
from factory.landing import landing
from factory.briefs.queue_state import Landed
import run_common
from factory.briefs import run_record
from factory.briefs.queue_settings import Problem
import git_objects


def _annotations_only(before, after, reviewer):
    """Replay the reviewer's exact annotation events. A changed definition or extra delivery fails equality."""
    if not reviewer:
        return False
    try:
        doc = durable_brief.parse(before)
        revised = durable_brief.parse(after)
        if doc["kind"] != "durable" or revised["kind"] != "durable":
            return False
        applied = False
        for row in durable_brief.review_annotations(revised, reviewer):
            doc, changed = durable_brief.add_review_notes(doc, reviewer, row["text"], row["at"])
            applied |= changed
        return applied and doc["raw"] == after
    except (Problem, KeyError, TypeError, ValueError, AttributeError):
        return False  # unknown, malformed or mixed changes need inspection


def reason_to_skip(folder, brief, base, head, reviewer=None):
    """A notes edit may share a commit with a fix. Check all files, including other edits to the brief."""
    if base == head:
        return "the reviewer added no commits"
    if not landing.is_ancestor(folder, base, head):
        raise Problem("the workspace no longer descends from the reviewed domain head")
    diff = run_common.jj(folder, "diff", "--from", base, "--to", head, "--name-only", snapshot=False)
    if diff.returncode:
        raise Problem("cannot read the reviewer's committed changes")
    brief_path = Path(brief).as_posix().removeprefix("./")
    for path in diff.stdout.splitlines():
        if path.startswith("llm-dlc/traces/") or path == "llm-dlc/index.json":
            continue
        if path not in (brief_path, landing.TABLE_README):
            return None
        target = Landed.named(path)
        try:
            before, after = (run_common.jj(folder, "file", "show", "-r", rev, "--", target, snapshot=False)
                             for rev in (base, head))
        except UnicodeDecodeError:
            return None
        if before.returncode or after.returncode:
            return None  # a new, deleted or unreadable document deserves inspection
        if path == landing.TABLE_README:
            if landing.outside_table(before.stdout) != landing.outside_table(after.stdout):
                return None
        elif durable_brief.DEF_START in before.stdout or durable_brief.DEF_START in after.stdout:
            if not _annotations_only(before.stdout, after.stdout, reviewer):
                return None
        elif run_record.outside_review_notes(before.stdout) != run_record.outside_review_notes(after.stdout):
            return None
    return "the reviewer changed only review notes or generated traces, or left no net change"


def _escape_line(text, reviewer):
    """Only a single new disposition in the reviewer's notes counts. Ignore examples in fences."""
    if durable_brief.is_durable_text(text):
        notes = list(durable_brief.review_annotations(durable_brief.parse(text), reviewer))
        text = notes[-1]["text"] if notes else ""
    section = run_record.review_notes_of(text) or ""
    found, fence = [], None
    for line in section.splitlines():
        if fence:
            if line.lstrip().startswith(fence) and not line.strip().strip(fence[0]):
                fence = None
        elif block := re.match(r"^\s*(`{3,}|~{3,})", line):
            fence = block.group(1)
        elif line.startswith("- Escapes "):
            found.append(line.removeprefix("- Escapes ").strip())
    return found[0] if len(found) == 1 else ""


def escape_summary(folder, brief, base, head, reviewer, status, *, substantive):
    """An advisory for the handoff. Never change a review decision or copy free text out of the brief."""
    if status != "ok":
        return "unknown"
    if base == head:
        return "no review changes"
    missing = "unclassified review change" if substantive else "notes only"

    def read(wanted):
        def jj(*args):
            return run_common.jj(folder, *args, snapshot=False)

        with git_objects.offline():
            return git_objects.tree_files(folder, jj, wanted)

    try:
        path = Path(brief).as_posix()
        docs = read([(base, path), (head, path)])
        old, new = (_escape_line((docs[rev, path] or b"").decode(), reviewer) for rev in (base, head))
        if not new or new == old:
            return missing
        first = new.split()[0].strip("`,;:.")
        ids = list(dict.fromkeys(re.findall(r"\besc-[\w-]*", new)))
        if first in ("none", "unknown"):
            return missing if ids else first
        if not ids or first != ids[0] or not all(map(regression_record.ID.fullmatch, ids)):
            return missing
        wanted = [(head, f"{regression_record.FOLDER}/{key}.json") for key in ids]
        records = read(wanted)
        if any(not regression_record.valid(json.loads(records[item] or b"{}"), key) for item, key in zip(wanted, ids)):
            return missing
        return " ".join(ids)
    except Exception:
        # Unavailable files, an older format or an unreadable annotation cannot hold up a final pass.
        return missing


def prompt(brief, selection, warning, escapes="unknown"):
    base, head = selection["base"], selection["head"]
    note = f" Reviewer warning: {warning}" if warning else ""
    return f"""You are resuming your original domain session for one final review of {brief}.
The reviewer {selection['reviewRun']} worked on top of your implementation in this workspace.
Read the workspace copy of {brief}, including ## Review & Fixer Notes or the review-notes annotation
for {selection['reviewRun']} in its delivery ledger.{note}
Inspect the reviewer's changes with jj diff --from {base} --to {head} and check them against
your original brief. Check any later work in this workspace if resuming an interrupted pass.
Keep sound fixes. Correct concrete regressions or missed requirements on top of the reviewed commits.
Escapes reported for this review · {escapes}. Check the disposition against the actual diff.
Use `python3 factory test escapes --changed --from {base}` to check each record, guard and remaining gap.
For a new defect preserve the first failure and head in llm-dlc/regressions/ before fixing it.
Verify any edits with targeted tests and commit them with python3 llm-dlc/tools/sync.py commit.
If everything looks right, leave the tree alone. Keep the reviewer's notes intact.
End with a concise account of checks, commits and uncertainty. Include one "- Escapes" line naming IDs,
guards run and open gaps, or "- Escapes none" if you found no defect.
Leave a clean workspace. Do not delegate, start another review, land, checkpoint or promote."""


def preserve_partial(run, folder, phase, *, expected=None):
    """Leave the complete dirty jj snapshot reachable beside the new clean checkout, plus a readable diff."""
    files = run_common.jj(folder, "diff", "-r", "@", "--name-only")
    if files.returncode:
        raise Problem("cannot inspect the stopped agent's workspace")
    if not files.stdout.strip():
        return None
    snapshot = landing.commit_id(folder, "@")
    if expected is not None and snapshot != expected:
        raise Problem("the final working copy changed after the controller exited")
    parents = run_common.working_parents(folder)
    if len(parents) != 1 or not re.fullmatch("[0-9a-f]{40}", snapshot):
        raise Problem("cannot preserve partial work without one known parent")
    try:
        diff = run_common.jj(folder, "diff", "--git", "-r", snapshot, snapshot=False)
        diff_ok, diff_text = not diff.returncode, diff.stdout
    except UnicodeDecodeError:
        raw = subprocess.run(["jj", "--ignore-working-copy", "diff", "--git", "-r", snapshot],
                             cwd=folder, capture_output=True)
        diff_ok = raw.returncode == 0
        diff_text = raw.stdout.decode("utf-8", errors="replace")
    if not diff_ok or not diff_text:
        raise Problem("could not save the interrupted work")
    path = run.dir / f"uncommitted-from-{phase}.diff"
    if path.exists():
        path = path.with_name(f"{path.stem}-{snapshot}.diff")
    run_record.write(path, diff_text)
    clean = run_common.jj(folder, "new", parents[0])
    if clean.returncode or run_common.working_parents(folder) != parents:
        raise Problem("the partial work was saved but the workspace could not be reopened cleanly")
    return (f"{run.name} left uncommitted edits. Saved the diff to {run_common.portable(str(path), run.root)} "
            f"and retained the complete jj snapshot {snapshot}")
