"""Operator-selected release rehearsal under the runner's resource limits.

Only the installed tool receives the two selected commits. The attempt starts with an
empty output tree. No submitted code, working directory or environment runs on the host.

This says which job is such a rehearsal and which command it becomes. Whether one may start, and what its command gets
from the host, the runner checks itself (jobs/pipeline.py, `admit_rehearsal` and `Runner.launch_rehearsal`).
"""
import re

NAME = "release_rehearsal"
services = None
SCRIPT = "verification/experiments/event-driven-commits/rehearse.py"
OUTPUT = "verification/experiments/event-driven-commits/initialized-release.json"
STEP = "Rehearse frozen release locally"
COMMAND = re.compile(r"ionice -c 2 -n 7 nice -n 10 python3 -B " + re.escape(SCRIPT)
                     + r" --stock ([0-9a-f]{40}) ([0-9a-f]{40}) --initialized --output " + re.escape(OUTPUT))


def __getattr__(name):
    return getattr(services.generic(), name)


def selection(job):
    steps = job.get("steps") or []
    step = steps[0] if len(steps) == 1 else {}
    match = COMMAND.fullmatch(step.get("run", ""))
    if (not match or step != {"name": STEP, "run": match[0], "cwd": "."}
            or job.get("schema") != "itl-job/v2" or job.get("workload") != NAME or job.get("purpose") != "verify"
            or job.get("case") != "event-driven-commits" or job.get("outputs") != [OUTPUT]
            or job.get("labels") != {"capability": ["commit-writer:promotion"]}
            or any(k in job for k in ("environment", "needs", "batch", "resultInputs", "source"))):
        raise ValueError("expected one initialized release rehearsal with the fixed command and receipt")
    return match.groups()


def command(python, script, base, head, target):
    """The words of the installed tool's command, for the commits of the selection and the attempt's own output file."""
    return ["ionice", "-c", "2", "-n", "7", "nice", "-n", "10", python, "-I", "-B",
            str(script), "--stock", base, head, "--initialized", "--output", str(target)]
