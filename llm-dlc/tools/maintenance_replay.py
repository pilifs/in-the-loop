"""Read historical Git evidence and exercise the review gate only in a disposable writer."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import subprocess
import unittest
from unittest import mock

import durable_brief

ROOT = Path(__file__).resolve().parents[2]
CASE = "briefs/accepted/proof-backlog-stages-2-3.md"

def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT).decode()


def delays():
    from promotion_records import layout
    delays = {}
    for revision in ("5d3cccc547", "da848dc445", "47f411d16a"):
        paths = git("diff", "--name-only", "-z", revision + "^", revision).split("\0")
        waits = []
        for path in (p for p in paths if (found := layout.result_id_of(p)) and found[1] == 'result.json'):
            result = json.loads(git("cat-file", "blob", revision + ":" + path))
            waits.append((datetime.fromisoformat(result["collected"]["at"])
                          - datetime.fromisoformat(result["finishedAt"])).total_seconds())
        delays[revision] = sorted(waits)
    return delays


def reviewed_landing(case, fixture, texts):
    """Use the real scoped landing, race it with a line edit, then lose the answer."""
    import commit_writer
    import landing
    import queue_state
    import run_common
    import single_run
    import writer_workspace
    from sync_commands import writer

    f = fixture
    base, line, review, comparison = texts
    common = f.commit("Initial brief", {CASE: base})
    launched = f.commit("Record launch", {CASE: line})
    moved = f.commit("Advance the line", {"independent": "unchanged by the review"})
    f.jj("new", launched)
    f.send("line", launched)
    folder = f.root.parent / "shared"
    f.jj("workspace", "add", "--name", "shared", "-r", common, str(folder))
    (folder / CASE).write_text(review)
    writer_workspace.jj(folder, "commit", "-m", "Review", snapshot=True)
    head, = run_common.working_parents(folder)
    run = single_run.Run(f.root, "domain")
    run.update(workspace="shared", memberGeneration=3, legs=[{}])
    owner = {"name": "reviewed", "state": "final", "runs": {"domain": "domain", "review": "fixer"},
             "generation": 3, "finalNote": {"status": "ok", "head": [head]}}
    waiting = {**queue_state.new_entry("next"), "generation": 7,
               "problem": "domain-start: " + landing.unlanded_workspace("shared")}
    data = {"entries": [owner, waiting], "defaults": {"workspace": "shared", "setup": "none", "review": "none"}}
    seen = []
    original = writer.Evidence.evaluate

    def race(check, request, satisfied):
        if request["submission"].startswith("land/"):
            seen.append(request)
            if len(seen) == 1:
                f.send("advance", moved, expected=launched)
        return original(check, request, satisfied)

    def land():
        return writer_workspace.land(run, "shared", None, f.authority, attempts=3)

    with (mock.patch.object(queue_state, "read", return_value=data),
          mock.patch.object(run_common, "nested_run_refusal", return_value=None)):
        blocked = ("domain-start", "shared", waiting["problem"])
        case.assertFalse(landing.start_obstruction_cleared(f.root, *blocked))
        with writer_workspace.queue_landing(f.root, {**owner, "finalNote": {"status": "ok", "head": [common]}}):
            with case.assertRaisesRegex(run_common.Problem, "no longer matches"):
                land()
        with writer_workspace.queue_landing(f.root, owner), mock.patch.object(writer.Evidence, "evaluate", race):
            initial = writer_workspace.refresh
            with mock.patch.object(writer_workspace, "refresh") as refresh:

                def lose_reply(authority):
                    if seen and authority.receipt(seen[-1]["submission"]):
                        raise InterruptedError("lost reply")
                    return initial(authority)

                refresh.side_effect = lose_reply
                with case.assertRaisesRegex(run_common.Problem, "lost reply"):
                    land()
            receipt = f.authority.receipt(seen[-1]["submission"])
            case.assertEqual(land()["receipt"], receipt["descriptor"])
            case.assertEqual(land()["receipt"], receipt["descriptor"])
        case.assertEqual(len(seen), 2)
        case.assertEqual(receipt["parents"], [moved, head])
        case.assertEqual(receipt["predecessor"], seen[0]["attempt"])
        case.assertEqual(f.authority.call("cat-file", "blob", receipt["after"] + ":" + CASE).decode(), comparison)
        case.assertTrue(landing.start_obstruction_cleared(f.root, *blocked))
        case.assertEqual((waiting["generation"], owner["finalNote"]["head"]), (7, [head]))
        case.assertEqual(run_common.working_parents(folder), [head])


def replay():
    import test_commit_writer
    texts = [git("cat-file", "blob", revision + ":" + CASE)
             for revision in ("96e43184", "7dc3c4ca", "3669cfe8", "76e5505d")]
    case = unittest.TestCase()
    case.assertEqual(durable_brief.merge_deliveries(*texts[:3]), texts[3])
    fixture = test_commit_writer.Writer()
    try:
        fixture.setUp()
        reviewed_landing(case, fixture, texts)
    finally:
        fixture.tearDown()
        fixture.doCleanups()
    delivery = durable_brief.parse(texts[3])["delivery"]
    return {k: len(delivery[k]) for k in ("runs", "appliedEvents", "annotations", "changelog")}


if __name__ == "__main__":
    print(json.dumps({"landing": replay(), "finishToCollectSeconds": delays()}, indent=2))
