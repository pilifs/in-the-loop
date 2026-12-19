"""Operator-selected release rehearsal under the runner's resource limits.

Only the installed tool receives the two selected commits. The attempt starts with an
empty output tree. No submitted code, working directory or environment runs on the host.
"""
import json
import os
from pathlib import Path
import re
import shlex
import sys

NAME = "release_rehearsal"
core = None
SCRIPT = "verification/experiments/event-driven-commits/rehearse.py"
OUTPUT = "verification/experiments/event-driven-commits/initialized-release.json"
STEP = "Rehearse frozen release locally"
COMMAND = re.compile(r"ionice -c 2 -n 7 nice -n 10 python3 -B " + re.escape(SCRIPT)
                     + r" --stock ([0-9a-f]{40}) ([0-9a-f]{40}) --initialized --output " + re.escape(OUTPUT))


def __getattr__(name):
    return getattr(core.workload("generic"), name)


def selection(job):
    steps = job.get("steps") or []
    step = steps[0] if len(steps) == 1 else {}
    match = COMMAND.fullmatch(step.get("run", ""))
    if (not match or step != {"name": STEP, "run": match[0], "cwd": "."}
            or core.workload_name(job) != NAME or job.get("purpose") != "verify"
            or job.get("case") != "event-driven-commits" or job.get("outputs") != [OUTPUT]
            or job.get("labels") != {"capability": ["commit-writer:promotion"]}
            or any(k in job for k in ("environment", "needs", "batch", "resultInputs", "source"))):
        raise ValueError("expected one initialized release rehearsal with the fixed command and receipt")
    return match.groups()


def admit(args, isolation):
    """Pin the single selected job in the integration checkout before claiming it."""
    if not core.person_at_terminal():
        raise SystemExit("run --release-rehearsal needs the operator's terminal")
    if args.ids or args.watch or args.rev or args.min_priority is not None or args.state_dir:
        raise SystemExit("--release-rehearsal takes one job on the integration line with no other selections")
    if isolation != "systemd":
        raise SystemExit("release rehearsal requires systemd resource limits")
    ident = args.release_rehearsal
    if not re.fullmatch(r"\d{8}-\d{6}-[a-z0-9][a-z0-9-]{0,60}", ident):
        raise SystemExit("expected one rehearsal job ID")
    tip = core.default_rev()
    root = core.run_quiet(["jj", "--ignore-working-copy", "workspace", "root", "--name", "default"], cwd=core.CODE)
    if (root.returncode or not root.stdout.strip() or Path(root.stdout.strip()).resolve() != core.CODE
            or core.ROOT.resolve() != core.CODE or core.resolve("refs/itl/writer/v1/line") != tip):
        raise SystemExit("start the rehearsal from the refreshed integration checkout")
    files = [data for layout in ("flat", "shards") if (data := core.show(tip, core.layout.job_rel(ident, layout)))]
    if len(files) != 1:
        raise SystemExit("the selected rehearsal needs one committed specification on the integration line")
    job = json.loads(files[0])
    if job.get("id") != ident or core.validate(job, "job.schema.json"):
        raise SystemExit("invalid rehearsal job")
    try:
        base, head = selection(job)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    if base == head or any(core.git("merge-base", "--is-ancestor", a, b, check=False).returncode
                           for a, b in ((base, head), (head, tip))):
        raise SystemExit("the rehearsal needs an ordered range on the integration line")
    print(f"Rehearsing {base} through {head} on disposable destinations", flush=True)
    args.rev, args.ids = tip, [ident]
    return job


def launch(runner, job, source, work, attempt):
    if job != runner.release_job or runner.isolation != "systemd":
        raise ValueError("release rehearsal differs from the operator's selection")
    base, head = selection(job)
    if not re.fullmatch("[0-9a-f]{40}", source):
        raise ValueError("the rehearsal needs an exact source commit")
    script = core.CODE / SCRIPT
    if script.resolve() != script or script.read_bytes() != core.show(source, SCRIPT):
        raise ValueError("installed rehearsal tool differs from the job source")
    target = work / OUTPUT
    if target.resolve() != target or target.exists() or target.is_symlink():
        raise ValueError("rehearsal needs a fresh output file in the empty attempt")
    target.parent.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("VERIFY_", "PYTHON"))
           and k not in ("BASH_ENV", "ENV", "CDPATH")}
    if "storage" in attempt.record:
        scratch = attempt.bulk / "tmp" / "rehearsal"
        scratch.mkdir(mode=0o700, parents=True)
        env.update(TMPDIR=str(scratch), XDG_CACHE_HOME=str(scratch))
    env.update(VERIFY_RUNNER_ROOT=str(core.CODE), VERIFY_SOURCE_COMMIT=source,
               VERIFY_CPUS=str(core.plan(job, runner.config)["cpus"]))
    command = shlex.join(["ionice", "-c", "2", "-n", "7", "nice", "-n", "10", sys.executable, "-I", "-B",
                          str(script), "--stock", base, head, "--initialized", "--output", str(target)])
    return command, env
