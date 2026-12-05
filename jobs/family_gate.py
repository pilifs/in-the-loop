"""The family gate: which queued jobs wait because the family they work for is parked.

The brief queue admits one family of entries at a time (llm-dlc/tools/families.py): a product brief with the cases it
delegated, or the standalone pull requests (`bau`). A family that is parked starts no session, and its jobs that
are committed and have not started must not start behind the watcher's back either. The queue cannot stop them: the
runner admits jobs by itself. So the queue writes this gate, and the runner reads it at admission, as it reads the
drain mark:

  - a job says which family it works for in the label `proof-family`, which the worker's scope gives it at
    submission (assembly_records.attach). A job with no such label is never held here: one a person, the advisor or
    the watcher submits outside the queue, and every job submitted before 2026-12-05;
  - a job whose family the gate lists as parked is deferred, with the reason, until the family is active again. A job
    that is running goes on to its end and is collected as always;
  - a gate that is there and cannot be read holds every job that names a family, and no other: someone parked a
    family, and starting its jobs because the record is illegible would be the wrong way to fail.

The file is in the store all workspaces of the repository share, beside the drain mark, or in the runner's state
directory where there is no such store. Standard library only.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

SCHEMA = "itl-family-gate/v1"
LABEL = "proof-family"
SHARED = "verification-families.json"   # in the shared store (.jj/repo)
LOCAL = "families.json"                 # in the runner's state directory, where there is no such store


def file(store, state_dir) -> Path:
    return Path(store) / SHARED if store is not None else Path(state_dir) / LOCAL


def write(path, *, active, parked, epoch, by=None, at=None, why=None) -> dict:
    """Record the gate, in one rename. PARKED: every family the queue knows that is not the active one."""
    path = Path(path)
    gate = {"schema": SCHEMA, "active": active, "parked": sorted(set(parked) - {active}), "epoch": epoch,
            "at": at, "by": by, "why": why}
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f".{path.name}.{os.getpid()}.partial")
    partial.write_text(json.dumps(gate, indent=1, sort_keys=True) + "\n")
    os.replace(partial, path)
    return gate


def read(path) -> dict | None:
    """The gate as the queue wrote it, None when there is none, or {"unreadable": why} for a file that is there and
    is no gate."""
    path = Path(path)
    try:
        said = json.loads(path.read_text())
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        return {"unreadable": f"{type(exc).__name__}", "file": str(path)}
    if (not isinstance(said, dict) or said.get("schema") != SCHEMA or not isinstance(said.get("parked"), list)
            or not all(isinstance(name, str) for name in said["parked"])):
        return {"unreadable": "it is no family gate", "file": str(path)}
    return {**said, "file": str(path)}


def family_of(job) -> str | None:
    """The family a job says it works for, or None. A label that is not one name says nothing a gate can read, and
    is taken as naming a family all the same (`?`): such a job waits only behind a gate that cannot be read."""
    labels = job.get("labels") if isinstance(job, dict) else None
    if not isinstance(labels, dict) or LABEL not in labels:
        return None
    value = labels[LABEL]
    return value[0] if isinstance(value, list) and len(value) == 1 and isinstance(value[0], str) and value[0] else "?"


def held(gate, job) -> str | None:
    """Why the job does not start now for its family's sake, or None."""
    family = family_of(job)
    if family is None or gate is None:
        return None
    if "unreadable" in gate:
        return (f"the family gate cannot be read ({gate['unreadable']}; {gate.get('file')}): a job that names a family "
                f"({family}) waits until the brief queue has written it again (`brief_queue.py next`)")
    if family in gate["parked"]:
        return (f"its family {family} is parked: the active family is {gate.get('active') or 'none'} (turn "
                f"{gate.get('epoch')}), and its queued jobs start when {family} is active again")
    return None
