"""Run the optional inventory operation only in a fresh, disposable repository."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from engine.python import itl_work as itl
from factory.base.refs import LINE
from factory.landing import landing_relay
from factory.services import inventory_snapshot as snapshot
from factory.services.inventory_snapshot import Empty, Incomplete, Refused, require
import writer_projections


def _relay(trial):
    """Drive the existing relay explicitly. There is no running observer in this box."""
    require(trial.isolated(), "fixture closed")
    work = itl.Work(trial.root, by=landing_relay.RECORDER)
    require(landing_relay.installed(work), "landing declarations unavailable")
    cursor, generation = work.value(landing_relay.CURSOR)
    records = trial.writer.record.read(cursor)["records"]
    while records:
        rows, records = records[:landing_relay.BATCH], records[landing_relay.BATCH:]
        landing_relay.publish(work, [(r["id"], r) for r in rows], generation)
        _, generation = work.value(landing_relay.CURSOR)


def _event(trial, revision):
    trial.reconcile()
    with trial.writer.ledger() as ledger:
        landed, = [event for event in ledger.lookup(commit=revision) if event["kind"] == "CommitLanded"]
    return landed


def _land(trial, files):
    require(trial.isolated(), "fixture closed")
    rev = trial.commit(files, parents=[trial.writer.ref(LINE)], trace=False)
    require(trial.manual(rev)["state"] == "accepted", "fixture landing failed")
    return _event(trial, rev)


def _seed(trial):
    import script_inventory
    return _land(trial, {snapshot.RENDERER: Path(script_inventory.__file__).read_text(),
                         "verification/example.py": "print(42)\n"})


def _callers(trial, count):
    for number in range(count):
        caller = _land(trial, {f"docs/caller-{number}.md": "Run verification/example.py.\n"})
        _check_follow_up(trial, caller)
    require(not _pending(trial), "unexpected legacy request")


def _check_follow_up(trial, event):
    result = writer_projections.schedule(trial.writer, event)
    require("script-inventory" not in result["projections"], "unexpected script inventory obligation")


def _pending(trial):
    with trial.writer.ledger() as ledger:
        return ledger.lookup(consumer="script-inventory", deliveries=True)


def _historical(trial):
    """Round-trip actual v1 landing, satisfaction and legacy request facts with the old decoder."""
    from engine.work import ledger_load
    with trial.writer.ledger() as ledger:
        history = ledger_load.History(ledger)
    translated, expected, records = {}, {}, {}
    for name, row in history.events:
        if row["kind"] not in ("CommitLanded", "SubmissionSatisfied", "ProjectionRequested"):
            continue
        kind, item, inputs, _, data = history.new(name, row)
        translated[name] = {"event": dict(kind=kind, item=item, inputs=inputs, data=data)}
        if "landing" in data:
            records[data["landing"]] = trial.writer.read(data["landing"])[0]
        expected[name] = row
    require({r["kind"] for r in expected.values()} == {"CommitLanded", "SubmissionSatisfied", "ProjectionRequested"},
            "missing historical controls")
    for name, row in expected.items():
        actual = ledger_load.old(ledger_load.Shown(translated, name), records, trial.repository)
        require(actual == row, "historical decoder disagreement")
    return len(expected)


def _expect(error, function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except error:
        return
    raise AssertionError(f"expected {error.__name__}")


def _interrupt(point):
    def fault(stage, name):
        if stage == point:
            raise InterruptedError(point)
    return fault


def _read_back(trial, receipt, callers):
    """Use only the local commit, its parent and the installed renderer for this check."""
    import script_inventory
    revision = receipt["line"]
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=trial.root, timeout=5)
    parent, trailers = git("show", "-s", "--format=%P%n%(trailers:only)", revision).decode().split("\n", 1)
    labels = dict(row.split(": ", 1) for row in trailers.strip().splitlines())
    require(parent == labels["ITL-Input"], "snapshot input is not its parent")
    source = git("cat-file", "blob", parent + ":" + snapshot.RENDERER)
    require(sha256(source).hexdigest() == labels["ITL-Renderer"], "renderer unavailable at the input")
    result = script_inventory.inventory_at(trial.root, parent)
    files = {path: git("cat-file", "blob", revision + ":" + path) for path in snapshot.PATHS}
    require(result.commit == parent and result.outputs == files and labels == {
        "ITL-Input": parent, "ITL-Renderer": result.renderer_sha256, "ITL-Classifier": result.classifier_sha256,
    }, "offline snapshot did not match")
    document = json.loads(files["verification/scripts.json"])
    require(set(document) == {"schema", "scripts", "totals"} and document["schema"] == "itl-script-inventory/v1",
            "historical JSON shape changed")
    row, = document["scripts"]
    require(row["script"] == "verification/example.py" and row["pagesCount"] == callers
            and row["pages"] == [f"docs/caller-{i}.md" for i in range(callers)], "caller set differs at source pin")
    require(receipt["files"] == snapshot.digests(files) and receipt["source"] == parent, "receipt mismatch")


def _summary(receipt):
    return {k: receipt[k] for k in ("selection", "submission", "source", "line", "descriptor", "files", "disposition")}


def example(mode, callers):
    with snapshot.rehearsal() as operation:
        trial = operation._trial
        _seed(trial)
        _relay(trial)
        previous = operation.close()
        _callers(trial, callers)
        _relay(trial)
        through = operation.close()
        after = previous if mode == "daily" else 0
        result = operation.snapshot("example", through, after=after, mode=mode)
        require(operation.snapshot("example", through, after=after, mode=mode) == result
                and result["disposition"] == "committed" and operation.renders == 1, "repeat differs")
        _read_back(trial, result, callers)
        return dict(mode=mode, after=after, through=through, callerLandings=callers, snapshotCommits=1,
                    renders=operation.renders, offlineRenders=1, **_summary(result))


def exercise():
    with snapshot.rehearsal() as operation:
        t = operation._trial
        seed = _seed(t)
        _expect(Incomplete, operation.close)
        _relay(t)
        start = operation.close()
        _expect(Empty, operation.preview, "empty", start, after=start, mode="daily")
        first = operation.snapshot("initial", start)
        require(first["disposition"] == "committed", "initial snapshot missing")
        _check_follow_up(t, _event(t, first["line"]))
        _relay(t)
        previous = operation.close()
        _expect(Empty, operation.preview, "self", previous, after=start, mode="daily")

        _callers(t, 3)
        _expect(Incomplete, operation.preview, "gap", previous, after=previous, mode="daily")
        _relay(t)
        through = operation.close()
        before = t.writer.ref(LINE)
        old_pair = snapshot._read_pair(t.writer, before)
        before_render = operation.renders
        batch = operation.preview("batch", through, after=previous, mode="daily")
        batch_renders = operation.renders - before_render
        require(batch_renders == 1 and t.writer.ref(LINE) == before
                and snapshot.digests(old_pair) == first["files"] and batch != old_pair, "preview changed the line")
        _expect(Refused, operation.preview, "batch", previous)
        _expect(Refused, operation.admit, "batch", {snapshot.PATHS[0]: batch[snapshot.PATHS[0]]})
        _expect(Refused, operation.admit, "batch", dict(batch, unrelated=b"extra"))
        _expect(Refused, operation.admit, "batch", {**batch, snapshot.PATHS[1]: b"altered"})
        t.fault = _interrupt("before-writer")
        _expect(InterruptedError, operation.admit, "batch", batch)
        require(t.writer.ref(LINE) == before and snapshot._read_pair(t.writer, before) == old_pair,
                "pre-admission failure changed the pair")
        rival = operation.preview("competitor", through)
        t.fault = _interrupt("after-writer")
        _expect(InterruptedError, operation.admit, "batch", batch)
        winner = t.writer.ref(LINE)
        require(winner != before and set(t.writer.changes(before, winner)) == set(snapshot.PATHS)
                and not _pending(t), "batch scope differs")
        _check_follow_up(t, _event(t, winner))
        late = _land(t, {"docs/late.md": "Unrelated text.\n"})
        _check_follow_up(t, late)
        _relay(t)
        before_restart = operation.renders
        t.fault = lambda *_: None
        t.restart()
        operation = snapshot._Snapshots(t)
        recovered = operation.snapshot("batch", through, after=previous, mode="daily")
        require(recovered["line"] == winner and recovered == operation.admit("batch")
                and not operation.renders and t.writer.ref(LINE) == late["after"], "duplicate after lost reply")
        require(operation.admit("competitor", rival)["disposition"] == "stale", "second request retargeted")
        require(not _pending(t), "snapshot triggered a legacy request")

        # The real seed landing added a script. Schedule its old work separately and leave it alone.
        writer_projections.schedule(t.writer, seed)
        pending = _pending(t)
        require(len(pending) == 1 and pending[0]["state"] == "pending", "missing independent delivery")
        cutoff = operation.close()
        unchanged = operation.admit("unchanged", operation.preview("unchanged", cutoff))
        require(unchanged["disposition"] == "unchanged" and unchanged["line"] == late["after"]
                and unchanged == operation.admit("unchanged"), "no-op changed the snapshot date")
        _relay(t)
        stale = operation.preview("old-cut", cutoff, mode="daily")
        newer = _land(t, {"docs/new.md": "Also run verification/example.py.\n"})
        _relay(t)
        old = operation.admit("old-cut", stale)
        require(old["disposition"] == "stale" and old["source"] == late["after"], "late landing entered the cut")
        generation = operation.preview("old-generation", operation.close())
        t.writer.set_mode("paused")
        t.writer.set_mode("active")
        require(operation.admit("old-generation", generation)["disposition"] == "stale"
                and t.writer.ref(LINE) == newer["after"], "an old writer generation authorized a snapshot")
        refused = operation.preview("held", operation.close())
        t.update(heldResults=[newer["after"]])
        denied = operation.admit("held", refused)
        attempt, = t.writer.pending_receipt(denied["submission"])["attempts"]
        require(denied["disposition"] == "refused" and attempt["state"] == "blocked"
                and attempt["reason"] == "snapshot publication refused"
                and t.writer.ref(LINE) == newer["after"]
                and snapshot._read_pair(t.writer, newer["after"]) == batch, "hold did not preserve the snapshot")
        require(_pending(t) == pending, "another delivery was modified")
        _read_back(t, recovered, 3)
        _read_back(t, first, 0)
        t.reconcile()
        with t.writer.ledger() as ledger:
            commits = [e["after"] for e in ledger.lookup() if e["kind"] == "CommitLanded"
                       and e["submission"].startswith("inventory-snapshot/")]
        require(commits == [first["line"], winner], "unexpected snapshot commits")
        return dict(initial=_summary(first), batch=_summary(recovered), callerLandings=3, legacyRequestsAtBatch=0,
                    batchRenders=batch_renders, batchCommits=commits.count(winner), snapshotCommits=len(commits),
                    renders=before_restart + operation.renders,
                    offlineRenders=2, unchanged=1, stale=3, refused=1, pendingPreserved=1,
                    historicalDecoded=_historical(t), recoveredAfterRestart=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("manual", "daily"), help="take one snapshot instead of running the controls")
    parser.add_argument("--callers", type=int, choices=(1, 2, 3), help="close the interval after this many caller landings")
    args = parser.parse_args()
    if args.callers and not args.mode:
        parser.error("--callers needs --mode")
    result = example(args.mode, args.callers or 3) if args.mode else exercise()
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
