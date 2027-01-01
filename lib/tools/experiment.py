#!/usr/bin/env python3
"""Run a short experiment and all its workers together under one memory and time limit.

    python3 lib/tools/experiment.py -- COMMAND [ARGUMENT ...]

Inline work gets 1 GiB, no swap and one minute, also for an agent whose scripts have a memory limit.
A queued job keeps its own limits.
"""

import functools
import os
from pathlib import Path
import re
import sys

MEMORY = 1 << 30
PREFIX = "itl-experiment-"
# The scope that an agent's own Python script gets (VF-152), as factory/services/python_limit_start.py makes it.
AGENT = re.compile(r"agent-python-[0-9a-f]{24}\.scope")
AGENT_LIMITS = {"memory.max": str(16 << 30), "memory.swap.max": "0", "memory.high": "max", "memory.oom.group": "1"}
SCORE = Path("/proc/self/oom_score_adj")
GUIDE = "Run the script with python3 lib/tools/experiment.py -- COMMAND or queue it as a job."


def group():
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::/"):
            return Path("/sys/fs/cgroup" + line[3:])
    raise SystemExit("Experiment needs a cgroup v2 memory limit.")


def agents(here):
    """Whether HERE is the scope of an agent's own script, with exactly its limits. An experiment may leave it for its tighter ones."""
    return (here.parent.name == "app.slice" and AGENT.fullmatch(here.name) is not None
            and all((here / name).read_text().strip() == value for name, value in AGENT_LIMITS.items()))


def bounded():
    """Verify the actual group before running the experiment, including when invoked from a script."""
    try:
        here = group()
        memory = (here / "memory.max").read_text().strip()
        job = here.name.startswith("vjob-") and here.name.endswith(".scope")
        if not job and not (here.name.startswith(PREFIX) and here.name.endswith(".scope")):
            # A fresh systemd user scope would take the process out of its existing budget.
            if "VERIFY_STEP_RUN" in os.environ or memory != "max" and not agents(here):
                raise SystemExit("Cannot move an experiment outside its current limits. Queue it as a job.")
            return False
        if (memory == "max" or int(memory) <= 0 or int((here / "memory.swap.max").read_text()) != 0
                or not job and (int(memory) > MEMORY or int((here / "memory.oom.group").read_text()) != 1)):
            raise SystemExit("Experiment scope lacks its memory limits.")
        if int(SCORE.read_text()) < 500:
            raise SystemExit("Experiment is outside the test kill order.")
        return True
    except (OSError, ValueError) as error:
        raise SystemExit(f"Cannot verify experiment limits: {error}") from error


@functools.cache
def require():
    """Imported callers must launch the whole script under the limit, before it creates workers."""
    if not bounded():
        raise SystemExit(GUIDE)


def launch(command):
    """Re-enter once in a transient scope. Check it before the first instruction of COMMAND."""
    name = f"{PREFIX}{os.getpid()}.scope"
    try:
        score = max(500, int(SCORE.read_text()))
    except (OSError, ValueError) as error:
        raise SystemExit(f"Cannot verify test kill order: {error}") from error
    args = ["systemd-run", "--user", "--scope", "--slice-inherit", "--quiet", "--collect", "--expand-environment=no", f"--unit={name}",
            "--description=Short experiment", "-p", f"MemoryMax={MEMORY}", "-p", "MemorySwapMax=0", "-p", "OOMPolicy=kill",
            "-p", "RuntimeMaxSec=60s", "-p", "TimeoutStopSec=2s", "--",
            "choom", "-n", str(score), "--", sys.executable, "-B", str(Path(__file__).resolve().parents[2] / "lib/tools/experiment.py"), "--check", *command]
    try:
        os.execvp(args[0], args)
    except OSError as error:
        raise SystemExit(f"Cannot start an experiment scope: {error}") from error


if __name__ == "__main__":
    if sys.argv[1:2] == ["--help"]:
        print(__doc__)
    elif len(sys.argv) < 3 or sys.argv[1] not in ("--", "--check"):
        raise SystemExit(__doc__)
    else:
        if sys.argv[1] == "--" and not bounded():
            launch(sys.argv[2:])
        require()
        try:
            os.execvp(sys.argv[2], sys.argv[2:])
        except OSError as error:
            raise SystemExit(f"Cannot start experiment: {error}") from error
