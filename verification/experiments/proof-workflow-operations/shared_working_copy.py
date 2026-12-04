#!/usr/bin/env python3
"""The "Shared working copy" replay of `llm-dlc/loops/in-the-loop-proof-workflow-operations-brief.md`, with the real
`sync.py commit --only`: its own sync, trailer, manifest and check, none of them a stand-in.

    python3 verification/experiments/proof-workflow-operations/shared_working_copy.py --scratch DIR

It builds the scratch world of the redact-by-default replay (a repository, a home folder, a state folder, a CDN
folder and an archive store of its own, set up as a promotion's rehearsal sets them up: nothing of this machine is
read or written, and nothing is pushed, uploaded or promoted), gives its one stand-in session a transcript of two made-up lines,
and puts the working copy in the state a default checkout was in on 2026-12-04: a merge of a landed change that the
watcher has made and not yet committed, with another session's uncommitted file in it. Then, in order:

  1. `sync.py commit --only brief.md`: the commit stands on the line under the merge, holds the brief and the
     session's trace files, carries the session's trailer, and is listed in the manifest in its own tree with the
     log the trailer names. The merge in progress is still the working copy, under its change id, undescribed, with
     the other session's file uncommitted in it. No file but the trace files was written.
  2. The same command again: the brief has no change now, so no commit is made, and the command says so and exits 1.
  3. The other session commits its own file the same way, beside the same merge.
  4. The merge is committed as a landing commits it (`sync.py commit`, no --only), and `sync.py check` is asked.

It prints what it found as JSON and writes it to results/shared-working-copy.json beside this file."""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "redact-by-default"))
import replay  # the scratch world: replay.World  # noqa: E402


def transcript() -> bytes:
    """A session of two lines: one prompt and one reply, as Claude Code writes them."""
    at = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    rows = [{"type": "user", "timestamp": at, "sessionId": replay.STAND_IN, "message": {"role": "user", "content": "Queue the stand-in brief."}},
            {"type": "assistant", "timestamp": at, "sessionId": replay.STAND_IN,
             "message": {"id": "msg_stand_in", "role": "assistant", "model": "claude-fable-5-2",
                         "usage": {"input_tokens": 1, "output_tokens": 1}, "content": [{"type": "text", "text": "Queued."}]}}]
    return "".join(json.dumps(row) + "\n" for row in rows).encode()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--scratch", required=True, type=Path, help="a folder outside the checkout, for the scratch world")
    args = parser.parse_args()
    started = time.time()
    w = replay.World(args.scratch.expanduser().resolve())
    w.transcript.write_bytes(transcript())
    log = lambda rev, template: w.jj("log", "--no-graph", "-r", rev, "-T", template).stdout
    files = lambda rev: sorted(w.jj("diff", "-r", rev, "--name-only").stdout.split())
    parents = lambda rev: log(rev, 'parents.map(|p| p.commit_id()).join(" ")').split()
    stat = lambda path: ((w.line / path).read_bytes(), (w.line / path).stat().st_mtime_ns)

    # The run's landed change and the line apart, then the watcher's merge in progress, as landing.py makes it.
    (w.line / "lib-run.txt").write_text("the run's work\n")
    w.jj("commit", "-m", "The run's work")
    theirs = w.commit_id("@-")
    w.jj("new", w.base)
    (w.line / "lib-line.txt").write_text("the line moved on\n")
    w.jj("commit", "-m", "The line moved on")
    ours = w.commit_id("@-")
    w.jj("new", ours, theirs)
    merge = log("@", "change_id")
    (w.line / "notes.md").write_text("Another session's note, not committed yet.\n")
    (w.line / "brief.md").write_text("# A stand-in brief\n")
    before = {path: stat(path) for path in ("notes.md", "brief.md", "lib-run.txt", "lib-line.txt")}

    # 1. The commit of the brief alone.
    first = w.sync("commit", "--only", "brief.md", "-m", "Queue a stand-in brief", "-m", "Made by the replay of the shared working copy.", check=False)
    commit = log('description(substring:"Queue a stand-in brief")', "change_id")
    description = log(commit, "description")
    trailer = [line for line in description.splitlines() if line.startswith("LLM-Trace: ")]
    manifest = json.loads(w.jj("file", "show", "-r", commit, f"llm-dlc/traces/{replay.STAND_IN}/manifest.json").stdout)
    listed = [c for c in manifest["commits"] if c["change_id"] == commit]
    result = {"commitOnly": {
        "exit": first.returncode,
        "said": [line for line in first.stdout.splitlines() if line.startswith(("in the commit", "NOT in the commit", "left uncommitted", "the working copy is a merge"))],
        "commitIsOnTheLine": parents(commit) == [ours],
        "commitHolds": [p if not p.startswith("llm-dlc/traces/") else "llm-dlc/traces/SESSION/" + p.split("/", 3)[3] for p in files(commit)],
        "trailers": len(trailer),
        "manifestInItsTreeListsItWithTheTrailersLog": bool(listed) and bool(trailer) and trailer[0].endswith("sha256:" + (listed[0]["log_sha256"] or "?")),
        "mergeStillTheWorkingCopy": log("@", "change_id") == merge and log("@", "description") == "",
        "mergeParentsAreTheCommitAndTheRun": parents("@") == [w.commit_id(commit), w.commit_id(theirs)],
        "uncommittedInTheMerge": files("@"),
        "filesNotWritten": all(stat(path) == was for path, was in before.items()),
        "conflicts": len(log("conflicts()", 'change_id ++ "\\n"').split()),
        "wipCommits": log("all()", 'description.first_line() ++ "\\n"').count("wip"),
    }}

    # 2. Again: the brief has no change, so nothing is committed, and that is said.
    commits = len(log("all()", 'change_id ++ "\\n"').split())
    again = w.sync("commit", "--only", "brief.md", "-m", "Queue a stand-in brief again", check=False)
    result["aPathWithNoChange"] = {"exit": again.returncode, "said": [line for line in again.stdout.splitlines() if "in the commit" in line],
                                   "commitsMade": len(log("all()", 'change_id ++ "\\n"').split()) - commits}

    # 3. The other session commits its note, beside the same merge.
    second = w.sync("commit", "--only", "notes.md", "-m", "Record a stand-in note", check=False)
    note = log('description(substring:"Record a stand-in note")', "change_id")
    result["theOtherSessionsCommit"] = {"exit": second.returncode, "onTheFirst": parents(note) == [w.commit_id(commit)],
                                        "holdsItsNote": "notes.md" in files(note),
                                        "mergeStillTheWorkingCopy": log("@", "change_id") == merge and len(parents("@")) == 2}

    # 4. The landing commits its merge, and the check reads the whole line.
    landed = w.sync("commit", "-m", "Merge the run into the line", "-m", "Made by the replay of the shared working copy.", check=False)
    check = w.sync("check", check=False)
    result["theMergeThen"] = {"exit": landed.returncode, "isTheSameChange": log("@-", "change_id") == merge,
                              "parentsAreTheLineAndTheRun": parents(merge) == [w.commit_id(note), w.commit_id(theirs)],
                              "check": replay.check_summary(check.stdout), "checkExit": check.returncode}
    result["seconds"] = round(time.time() - started, 1)
    out = HERE / "results" / "shared-working-copy.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    one, other, last = result["commitOnly"], result["theOtherSessionsCommit"], result["theMergeThen"]
    ok = (one["exit"] == 0 and one["commitIsOnTheLine"] and one["trailers"] == 1 and one["manifestInItsTreeListsItWithTheTrailersLog"]
          and one["mergeStillTheWorkingCopy"] and one["mergeParentsAreTheCommitAndTheRun"] and one["filesNotWritten"]
          and one["uncommittedInTheMerge"] == ["notes.md"] and not one["conflicts"] and not one["wipCommits"]
          and result["aPathWithNoChange"]["exit"] == 1 and result["aPathWithNoChange"]["commitsMade"] == 0
          and [line.split(";")[0] for line in result["aPathWithNoChange"]["said"]] == ["NOT in the commit: brief.md: it has no change in the working copy"]
          and other["exit"] == 0 and other["onTheFirst"] and other["holdsItsNote"] and other["mergeStillTheWorkingCopy"]
          and last["exit"] == 0 and last["isTheSameChange"] and last["parentsAreTheLineAndTheRun"] and last["checkExit"] == 0)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
