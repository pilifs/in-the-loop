"""Producer process for script_observations.frozen_sample. Invented inputs only."""
from __future__ import annotations

from contextlib import contextmanager
from copy import copy
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from unittest.mock import patch

from factory.base.refs import LINE, encoded, key
from factory.landing import commit_writer, writer_effects
from factory.landing.writer_ledger import Ledger
from factory.script_dark_example import START, TOOL
from factory.services import script_dark as dark, watcher_runner_lab
from factory.services.script_dark import HANDLER, ITEM, require
from factory.services.script_dark_fixture import fixture
from factory.services.script_observations import Observer


def _schedule(f):
    receipts = writer_effects.consume(f.lab.services, f.git, "projections", 16)
    require(all(r["state"] == "done" for r in receipts) and len(receipts) < 16, "incomplete-schedule")


def _land(f, changes, *, caller=False):
    revision = f.lab.commit(changes, parents=[f.git.ref(LINE)], trace=False)
    require(f.lab.manual(revision)["state"] == "accepted", "fixture-landing")
    _schedule(f)
    if caller:
        f.controls.append(revision)


def _due(f):
    """Respect the actual retry time. Never change the lease or its backoff."""
    with f.git.ledger() as ledger:
        pending, = [r for r in ledger.lookup(consumer=HANDLER, deliveries=True) if r["state"] == "retry"]
    delay = pending["due"] - time.time()
    require(delay <= 3, "unexpected-retry-delay")
    if delay > 0:
        time.sleep(delay + .01)


class _Stop(BaseException):
    """Reach the worker's own release-on-interruption branch."""


@contextmanager
def _interrupt(at):
    # Do not replace any of the functions identified by the producer edition.
    original = getattr(Ledger, at)

    def stop(ledger, *args, **kwargs):
        if (at == "fact" and args[1:3] == ("ViewPublished", ITEM)
                or at == "settle" and args[0]["consumer"] == HANDLER):
            raise _Stop
        return original(ledger, *args, **kwargs)

    with patch.object(Ledger, at, stop):
        try:
            yield
        except _Stop:
            return
    raise AssertionError("interruption missed its boundary")


@contextmanager
def _during_admission(f, scenario):
    """Move the isolated parent, or change a loaded classifier constant after the render."""
    import script_inventory
    receipt = f.git.receipt
    moved = False

    def before(submission):
        nonlocal moved
        if not moved and submission.startswith("projection/"):
            moved = True
            if scenario == "stale":
                f.land({"late.md": "A later landing.\n"})
            else:
                script_inventory.ENTRY["verification/absent.py"] = "unused fixture entry"
        return receipt(submission)

    with patch.dict(script_inventory.ENTRY), patch.object(f.git, "receipt", before):
        yield
    require(moved, "boundary-not-reached")


def _pending(git):
    with git.ledger() as ledger:
        return key([git.ref(LINE), ledger.lookup(), ledger.status()])


def _answer(git, consume):
    """Compare logical effects. Two jj commits may differ in date and change ID."""
    start = time.perf_counter_ns()
    reply, = consume()
    elapsed = time.perf_counter_ns() - start
    require(reply["state"] in ("done", "retry"), "writer-failed")
    result = reply["result"]
    with git.ledger() as ledger:
        git.reconcile(ledger)
        events = ledger.lookup()
        queue = [(d["kind"], d["consumer"], d["state"], d["tries"]) for d in ledger.status()]
        common = [reply["event"], reply["try"], reply["state"], reply["reasonCode"],
                  [r["kind"] for r in events], queue]
        if reply["state"] == "retry":
            delivery, = ledger.lookup(consumer=HANDLER, deliveries=True)
            require(delivery["state"] == "retry" and delivery["due"] > time.time()
                    and delivery["detail"] == result, "retry-not-retained")
            return key([common, git.ref(LINE), result]), elapsed
        page, = [r for r in events if r["kind"] == "ViewPublished"]
        receipt = git.receipt(page["cause"])
        require(receipt["after"] == result["revision"] == git.ref(LINE), "wrong-output")
        paths = git.changes(result["input"], result["revision"])
        effects = [common, result["requested"], result["input"], result["files"], paths, receipt["tree"],
                   receipt["state"], page["cause"]]
    return key(effects), elapsed


def _pair(f, observer, scenario):
    """Two copies of one quiescent disposable repository, including the exact pending request."""
    require(f.lab.isolated(), "requires-fixture")
    root = f.lab.top / "ordinary"
    shutil.copytree(f.lab.root, root, symlinks=True)
    git = commit_writer.Authority(root)
    services, _ = watcher_runner_lab._services(root, f.lab.top)
    services.state = copy(f.lab.services.state)
    services.state.STATE = f.lab.top / "ordinary-state"
    require(_pending(f.git) == _pending(git), "different-input")
    ordinary, off = _answer(git, lambda: writer_effects.consume(services, git, HANDLER, 1))
    if scenario in ("fault", "retry-fault"):
        with patch.object(observer.log, "append", side_effect=OSError("fixture storage unavailable")):
            observed, on = _answer(f.git, observer.consume)
    elif scenario == "edition":
        with _during_admission(f, scenario):
            observed, on = _answer(f.git, observer.consume)
    else:
        observed, on = _answer(f.git, observer.consume)
    require(ordinary == observed, "observer-changed-answer")
    _schedule(f)
    return dict(sameInput=True, sameAnswer=True, ordinaryNs=off, observedNs=on, extraNs=on-off)


def _run(f, scenario, observer):
    def consume(expected):
        receipt, = observer.consume()
        require(receipt["state"] == expected, "unexpected-writer-state")
        _schedule(f)

    if scenario == "inapplicable":
        _land(f, {TOOL: "print(0)\n"})
        consume("done")
        return
    if scenario in ("clean", "retry-fault"):
        # The pinned reader checks actual collector indexes. A job's own index is output data.
        changes = {**START, "verification/test-costs/example.json": "{}\n"}
        if scenario == "clean":
            results = "verification/results/"
            for prefix in ("", "2026/12/27/", "undated/"):
                changes[results + prefix + "index.json"] = '{"results":[]}\n'
            changes[results + "2026/12/27/20261227-demo/outputs/tool/index.json"] = '{"bundle":true}\n'
        _land(f, changes)
        if scenario == "retry-fault":
            metrics = _pair(f, observer, scenario)
        else:
            consume("retry")
        f.costs_ready()  # Q193's invented prerequisite. No cost job runs.
        _land(f, {"guide.md": "Run verification/tool.py.\n"})
        _due(f)
        consume("done")
        if scenario == "retry-fault":
            return metrics
        _land(f, {TOOL: "print(2)\n"})
        consume("done")
        _land(f, {"another.md": "Read verification/tool.py.\n"}, caller=True)
        return

    _land(f, START)
    if scenario == "pending":
        return
    if scenario in ("admitted", "published"):
        with _interrupt("fact" if scenario == "admitted" else "settle"):
            observer.consume()
        _land(f, {"later.md": "Also run verification/tool.py.\n"})
        consume("done")
    elif scenario == "stale":
        with _during_admission(f, scenario):
            consume("retry")
        _due(f)
        consume("done")
    elif scenario == "unexpected":
        # The ordinary writer acted before this observer was attached.
        writer_effects.consume(f.lab.services, f.git, HANDLER, 1)
        _schedule(f)
    else:
        metrics = _pair(f, observer, scenario)
        if scenario == "loss":
            observer.log.rows.pop()
        return metrics


def _retain(git, interval, folder):
    """Keep only immutable objects already owned by the fixture, without a writer or a journal."""
    folder.mkdir(mode=0o700)
    subprocess.run(["git", "init", "-q", "--template="], cwd=folder, check=True, capture_output=True, timeout=5)
    end = interval["end"]
    heads = [end["last"], end["line"], end["journal"]]
    heads.extend(row["pin"] for row in interval["ledger"] if row["kind"] == "SubmissionRecorded")
    ids = git.call("rev-list", "--objects", "--no-object-names", "--stdin",
                   data=("\n".join(heads) + "\n").encode()).decode().splitlines()
    require(len(ids) <= dark.LIMIT * 8, "too-many-objects")
    total = 0
    for oid in ids:
        name = Path("objects") / oid[:2] / oid[2:]
        source, target = git.directory.parent / name, folder / ".git" / name
        require(source.is_file() and source == source.resolve(), "fixture-object-unavailable")
        total += source.stat().st_size
        require(total <= dark.BUDGET, "retained-object-bound")
        target.parent.mkdir(exist_ok=True)
        os.link(source, target)
    return total


def produce(scenario):
    require(scenario in ("clean", "pending", "inapplicable", "admitted", "published", "stale", "edition", "loss", "bound",
                         "parity", "fault", "retry-fault", "unexpected"), "unknown-sample")
    destination = Path.cwd()
    require(destination == Path(os.environ["TMPDIR"]) and not any(destination.iterdir()), "empty-scratch-only")
    with fixture() as f:
        observer = Observer(f, **({"limit": 1} if scenario == "bound" else {}))
        initial = f.sentinel()[:4]
        metrics = _run(f, scenario, observer) or {}
        before = f.sentinel()
        packet, pin = observer.freeze()
        after = f.sentinel()
        require(before[:4] == initial and before[:6] == after[:6] and initial[1:3] == (7, 2),
                "qualification-or-writer-changed")
        size = _retain(f.git, packet["interval"], destination / "retained")
        raw = encoded(packet).encode()
        require(all(word not in raw for word in (
            str(f.lab.top).encode(), START[TOOL].strip().encode(), b'"token":', b'"expiry":',
            b"generated publication is pending", b"waiting for the test-cost projection",
            b"fixture storage unavailable")), "private-material-in-export")
        # The interval already retains the decisions and ordinary facts. Include
        # the extra attempt references in the cost, as well as the outer record.
        interval = packet["interval"]
        extra = len(raw) - len(encoded(interval).encode()) + len(encoded(interval["attempts"]).encode()) - 2
        with (destination / "interval").open("xb") as file:
            file.write(raw)
        return dict(pin=pin, repository=f.lab.repository, retainedBytes=size, evidenceBytes=len(raw),
                    observationBytes=observer.log.bytes, extraBytes=extra, qualificationUnchanged=True, **metrics)


if __name__ == "__main__":
    print(encoded(produce(sys.argv[1])))
