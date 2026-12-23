"""Which early setups may use the runner now.

The brief queue prepares a later brief while another has the turn (factory/briefs/early_setup.py). Such a setup may be
withdrawn at any time: its brief is amended, moved or taken off, or the queue is held. The queue cannot stop its jobs,
since the runner admits jobs by itself. So the queue writes the setups that are allowed now, and the runner reads them
at admission, as it reads the drain mark:

  - a job of an early setup carries the labels `proof-producer` (its run) and `early-setup` (its generation). It starts
    only while that exact pair is permitted. `foreground` lists a setup whose brief has the turn, and its jobs are then
    as urgent as any other. `early` jobs use only what the others leave free;
  - a file that is missing or cannot be read permits none;
  - a job without the label is never held here.

The file is in the store all workspaces of the repository share, beside the drain mark, or in the runner's state
directory where there is no such store. Until 2026-12-22 it also said which families of briefs were parked, and a job
of a parked family waited (llm-dlc/retired.md). Standard library only.
"""
from __future__ import annotations

import contextlib
import copy
import fcntl
import json
import os
import re
from pathlib import Path

SCHEMA = "itl-setup-permits/v1"
EARLY = "early-setup"
FIELDS = {"run": "proof-producer", "generation": EARLY}
SHARED = "verification-permits.json"   # in the shared store (.jj/repo)
LOCAL = "setup-permits.json"           # in the runner's state directory, where there is no such store
LISTS = ("early", "foreground")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def file(store, state_dir) -> Path:
    return Path(store) / SHARED if store is not None else Path(state_dir) / LOCAL


def valid(permit):
    return (isinstance(permit, dict) and permit.keys() == FIELDS.keys()
            and all(isinstance(v, str) and NAME.fullmatch(v)
                    for v in permit.values())
            and bool(re.fullmatch(r"[0-9a-f]{32}", permit["generation"])))


def current():
    """Only the queue launching the setup supplies this environment record. A run started before 2026-12-22 has its
    brief's family in it as well."""
    if not os.environ.get("ITL_EARLY_SETUP"):
        return None
    permit = json.loads(os.environ["ITL_EARLY_SETUP"])
    if isinstance(permit, dict):
        permit.pop("family", None)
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
    # Older jobs include this name in their immutable work identity. Never silently take the first of several.
    if "proof-family" in labels:
        family = labels["proof-family"]
        if not (isinstance(family, list) and len(family) == 1 and isinstance(family[0], str) and NAME.fullmatch(family[0])):
            return None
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
    """The last permit read and the claim form one decision against a replacement."""
    with Path(path).with_suffix(".lock").open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield


def write(path, *, early=(), foreground=(), by=None, at=None) -> dict:
    """Record the permits, in one rename."""
    path = Path(path)
    said = {"schema": SCHEMA, "early": list(early), "foreground": list(foreground), "at": at, "by": by}
    for key in LISTS:
        if not all(valid(p) for p in said[key]):
            raise ValueError(f"invalid {key} setup permit")
    path.parent.mkdir(parents=True, exist_ok=True)
    with locked(path):
        partial = path.with_name(f".{path.name}.{os.getpid()}.partial")
        partial.write_text(json.dumps(said, indent=1, sort_keys=True) + "\n")
        os.replace(partial, path)
    return said


def read(path) -> dict | None:
    """The permits as the queue wrote them, None when there is no file, or {"unreadable": why} for a file that is
    there and holds none."""
    path = Path(path)
    try:
        said = json.loads(path.read_text())
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        return {"unreadable": f"{type(exc).__name__}", "file": str(path)}
    if not isinstance(said, dict) or said.get("schema") != SCHEMA or not all(isinstance(said.get(key), list) for key in LISTS):
        return {"unreadable": "it holds no setup permits", "file": str(path)}
    return {**said, "file": str(path)}


def lane(permits, job):
    """How a job is admitted: `normal`, `early`, or `held`. Decided at admission, not at submission."""
    if not tagged(job):
        return "normal"
    permit = owner(job)
    if not permits or "unreadable" in permits or not permit:
        return "held"
    if permit in permits["foreground"]:
        return "normal" if permit not in permits["early"] else "held"
    return "early" if permit in permits["early"] else "held"


def held(permits, job) -> str | None:
    """Why the job does not start now, or None."""
    return "early setup requires a current permit for this run and generation" if lane(permits, job) == "held" else None
