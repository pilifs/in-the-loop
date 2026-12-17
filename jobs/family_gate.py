"""The family gate: which queued jobs wait because the family they work for is parked.

The brief queue admits one family of entries at a time (llm-dlc/tools/families.py): a product brief with the cases it
delegated, or the standalone pull requests (`bau`). A family that is parked starts no session, and its jobs that
are committed and have not started must not start behind the watcher's back either. The queue cannot stop them: the
runner admits jobs by itself. So the queue writes this gate, and the runner reads it at admission, as it reads the
drain mark:

  - a job says which family it works for in the label `proof-family`, which the worker's scope gives it at
    submission (assembly_records.attach). A job with no such label is never held here: one a person, the advisor or
    the watcher submits outside the queue, and every job submitted before 2026-12-05;
  - an early setup job needs a current, exact family, producer and generation permit. The runner gives
    a shared readiness resolution the urgency of an eligible foreground consumer with the same access.
  - other jobs whose family the gate lists as parked wait until the family is active again. A job
    that is running goes on to its end and is collected as always;
  - a gate that is there and cannot be read holds every job that names a family, and no other: someone parked a
    family, and starting its jobs because the record is illegible would be the wrong way to fail.

The file is in the store all workspaces of the repository share, beside the drain mark, or in the runner's state
directory where there is no such store. Standard library only.
"""
from __future__ import annotations

import contextlib
import copy
import fcntl
import json
import os
import re
from pathlib import Path

SCHEMA = "itl-family-gate/v1"
LABEL = "proof-family"
EARLY = "early-setup"
FIELDS = {"run": "proof-producer", "family": LABEL, "generation": EARLY}
SHARED = "verification-families.json"   # in the shared store (.jj/repo)
LOCAL = "families.json"                 # in the runner's state directory, where there is no such store


def file(store, state_dir) -> Path:
    return Path(store) / SHARED if store is not None else Path(state_dir) / LOCAL


def valid(permit):
    return (isinstance(permit, dict) and permit.keys() == FIELDS.keys()
            and all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", v)
                    for v in permit.values())
            and bool(re.fullmatch(r"[0-9a-f]{32}", permit["generation"])))


def current():
    """Only the queue launching the setup supplies this environment record."""
    if "ITL_EARLY_SETUP" not in os.environ:
        return None
    permit = json.loads(os.environ["ITL_EARLY_SETUP"])
    if not valid(permit):
        raise ValueError("invalid early setup identity")
    return permit


def tagged(job):
    labels = job.get("labels") if isinstance(job, dict) else None
    return isinstance(labels, dict) and EARLY in labels


def owner(job):
    if not tagged(job):
        return None
    labels = job["labels"]
    permit = {}
    for key, label in FIELDS.items():
        values = labels.get(label)
        if not isinstance(values, list) or len(values) != 1:
            return None
        permit[key] = values[0]
    return permit if valid(permit) else None


def attach(job, permit):
    if not valid(permit):
        raise ValueError("invalid early setup identity")
    labels = job.setdefault("labels", {})
    if not isinstance(labels, dict):
        raise ValueError("early setup job labels must be a map")
    for key, label in FIELDS.items():
        if labels.setdefault(label, [permit[key]]) != [permit[key]]:
            raise ValueError(f"{label} differs from the admitted early setup")


def bind_submission(submitted, run, phase):
    """Retain a turn only for its owning run, allowing the scope's single- prefix."""
    owner = dict(submitted, run=run, phase=phase)
    if submitted.get("run") not in (run, "single-" + run):
        owner.pop("turn", None)
    return owner


def bind_manifest(manifest):
    """Carry the registered owner through overrides, replay and later submission."""
    permit = current()
    if not permit:
        return manifest
    result = copy.deepcopy(manifest)
    attach(result["template"], permit)
    for row in result["rows"]:
        override = row.get("override") or {}
        if "labels" in override:
            attach(override, permit)
    result["submitted"] = bind_submission(result.get("submitted", {}), permit["run"], "setup")
    return result


@contextlib.contextmanager
def locked(path):
    """The last permit read and the claim form one decision against gate replacement."""
    with Path(path).with_suffix(".lock").open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield


def write(path, *, active, parked, epoch, by=None, at=None, why=None, early=(), foreground=()) -> dict:
    """Record the gate, in one rename. PARKED: every family the queue knows that is not the active one."""
    path = Path(path)
    gate = {"schema": SCHEMA, "active": active, "parked": sorted(set(parked) - {active}), "epoch": epoch,
            "at": at, "by": by, "why": why}
    for key, permits in (("early", early), ("foreground", foreground)):
        if not all(valid(p) for p in permits):
            raise ValueError(f"invalid {key} setup permit")
        gate[key] = list(permits)
    path.parent.mkdir(parents=True, exist_ok=True)
    with locked(path):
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


def lane(gate, job):
    """Classify at admission, not submission. Unmarked jobs retain the original family rule."""
    if not tagged(job):
        return "normal"
    permit = owner(job)
    if not gate or "unreadable" in gate or not permit:
        return "held"
    early, front = gate.get("early", []), gate.get("foreground", [])
    if not isinstance(early, list) or not isinstance(front, list):
        return "held"
    if permit in front:
        if (permit not in early and permit["family"] == gate.get("active")
                and permit["family"] not in gate["parked"]):
            return "normal"
        return "held"
    return "early" if permit in early else "held"


def held(gate, job) -> str | None:
    """Why the job does not start now for its family's sake, or None."""
    status = lane(gate, job)
    if status == "held":
        return "early setup requires a current permit for this family, run and generation"
    if status == "early":
        return None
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
