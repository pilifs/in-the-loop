"""What the start of an agent rests on, kept with each answer, a refusal too (factory/base/decided.py).

A launch reads a lot. What stays in Git or in the writer's ledger is named here by its ID. What gets overwritten is copied: the
brief as the queue has it, the records of its runs, the writer's mode and selections, the shared budget and the head of the workspace.
"""
from __future__ import annotations

from contextlib import nullcontext

from factory.base import decided
from factory.base.problem import Problem
from factory.briefs import early_setup, queue_order, writer_polls
from factory.briefs.run_record import Run
from factory.landing.commit_writer import LINE, identifier
from factory.landing.writer_ledger import Ledger
import run_common

RECORD = ("session", "landed", "startRevision", "endedLegReceipt", "launchIntent", "memberGeneration", "signIn", "stopAsked", "workspace",
          "review", "queue", "loop")


def look(authority, ledger, run, data, *, folder=None, queue=None, record=None, **asked):
    """DATA is the queue as the rule read it, or None when an earlier check settled the question. The answer is None if something
    can't be read: a launch doesn't fail for its record."""
    with decided.recording(_folder(run), "runs/start", run.name):
        return _look(authority, ledger, run, data, folder, queue, record, asked)


def _look(authority, ledger, run, data, folder, queue, record, asked):
    records = {run.name: run.read() if record is None else record}
    # The first launch can precede the ledger. Only the writer's own checks may create it.
    path = authority.directory / "events.sqlite"
    with Ledger(path, readonly=True) if ledger is None and path.exists() else nullcontext(ledger) as ledger:
        name = (queue or records[run.name].get("queue") or {}).get("entry")
        entry = next((e for e in (data or {}).get("entries", []) if e["name"] == name), None)
        for other in set(((entry or {}).get("runs") or {}).values()) - {run.name}:
            records[other] = Run(run.root, other).read()
        items = ["run-control/" + run.name, "parent/" + run.name, *(["brief/" + name] if name else []), *("run/" + identifier(r) for r in records)]
        folder = folder or run_common.workspaces(run.root).get(asked.get("workspace") or records[run.name].get("workspace"))
        return {"asked": {**asked, "queue": queue}, "writer": authority.mode(), "line": authority.ref(LINE),
                "polling": writer_polls.mode(ledger) if ledger is not None else None,
                "selected": {item: ledger.selected(item) for item in items} if ledger is not None else {},
                "runs": {r: {**{k: record[k] for k in RECORD if k in record}, "legs": len(record.get("legs") or [])} for r, record in records.items()},
                "queue": queue_order.standing(data) if data is not None else None, "entry": entry,
                "input": _input(run.root, data, entry) if (entry or {}).get("preparation") else None,
                "workspace": run_common.working_parents(folder) if folder else None}


def _input(root, data, entry):
    try:
        return early_setup.inputs(root, data, entry)
    except (OSError, ValueError, Problem) as why:    # the rule refuses with the same words
        return {"unavailable": str(why)}


def kept(run, looked):
    """Yields what the answer goes into. A refusal is one too."""
    return decided.answering(_folder(run), "runs/start", run.name, looked)


def _folder(run):
    return decided.folder(run.root)
