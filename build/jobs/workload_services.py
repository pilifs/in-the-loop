"""What the runner gives a job type (build/jobs/workloads/NAME.py). Nothing else of the pipeline reaches one.

A job type knows what its commands mean. The runner keeps what decides over the machine: limits, permissions, the sandbox, how a
command is run and stopped, and the record. So a job type asks here, and a new need becomes a field with its reason, which a
reviewer sees. The functions are the runner's own (jobs/pipeline.py, `SERVICES` and `Runner.services_for`). A test can give others.

This imports nothing of the pipeline, so a job type and its tests can use it alone.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

__all__ = ["JobServices", "Services"]


@dataclass(frozen=True)
class Services:
    """An adapter's `services`, set when it is loaded. They read, and no job is in hand."""
    scan_log: Callable            # (log, patterns): the lines that match, how often each kind came, and the number of lines
    signal_verdicts: Callable     # (steps): each kind of signal with its count, for the summary line
    first_line: Callable          # (command): the first line it prints, such as a tool's version, or None
    find_command: Callable        # (name): where the runner's own search path has it, or None
    read_git: Callable            # (*arguments): a finished Git command on the repository of the jobs. It may have failed
    root: Callable                # (): the checkout that a job is submitted from
    generic: Callable             # (): the generic job type, for whatever another one does no differently
    readiness_receipt: Callable   # (store or None, key): what a resolution left in the runner's store, or None


@dataclass(frozen=True)
class JobServices:
    """What the runner does for one job, the first argument of `reservation`, `prepare` and `step_env`."""
    state: Path                              # the runner's folder, where a job type keeps what later jobs use again
    build_memory: int                        # the runner's setting for a build before the steps
    run_first: Callable | None = None        # (name, command, env, timeout): run it before the steps, under the runner's limits. Its record
    allow_reading: Callable | None = None    # (path): the steps may read it, also in a sandbox that hides the rest
    fetch_access: Callable | None = None     # (): the variables that let a step fetch. Only a resolution job gets this
