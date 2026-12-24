#!/usr/bin/env python3
"""Run decided example tasks again on today's checker and compare the verdicts (VF-055).

On 2026-11-23 two faults of the checker were fixed that could let it prove a false claim (20db45cd35 and 45faa5d32e).

    again.py list                              the decided tasks that no later checker has decided, by example
    again.py run NNN TASK,TASK [SECONDS]       run them, compare, write results/NNN.json (SECONDS: the checker's limit)
    again.py manifest CREATED                  the batch that runs them all, a job an example
    again.py beside CREATED                    the batch for the answers beside the route: the job each rests on, once more

`run` exits 1 if the build failed, a task gave no verdict, or the source claim, revisions, engine, verdict or
obligations changed. The report records the build exit code separately. Full receipts are kept for tasks with
changed or missing results. All of them together would take 107 MB.
"""
import collections
import functools
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIXES = ("20db45cd35", "45faa5d32e")
DECIDED = ("established", "refuted")
BESIDE = "older-answers-beside-the-route"
AFTER_BRIEFS = ["proof-01-arithmetic", "proof-02-collections", "proof-03-stateful-io", "proof-04-unicode-parsing"]
REQUIRES = ["java", "javac", "git", "python3", "jvmcontract"]


def receipts(task: Path) -> dict[str, dict]:
    return {f.parent.name: json.loads(f.read_text()) for f in task.glob("20*/result.json")}


def newest(found: dict[str, dict]) -> dict | None:
    decided = [r for r in found.values() if (r.get("conclusion") or {}).get("status") in DECIDED]
    return max(decided, key=lambda r: r["attempt"]["startedAt"], default=None)


def verdict(receipt: dict) -> dict:
    said, claim = receipt["conclusion"], receipt["claim"]
    target = claim["target"]
    # Example 105 already kept the source key inside the statement. The
    # artifact ID can change with the sidecar even for an unchanged claim.
    key = target.get("claimKey") or claim["statement"]["claim"]["key"]
    # Order can change. A later obligation with the same name must not hide an earlier one.
    obligations = [{k: o[k] for k in ("kind", "name", "statement", "status")} for o in said.get("obligations") or []]
    return {"claimKey": key, "revisions": target["revisions"], "engine": receipt["attempt"]["engine"],
            "status": said["status"], "vacuous": said.get("vacuous"), "expectation": said["expectation"],
            "obligations": sorted(obligations, key=lambda o: json.dumps(o, sort_keys=True))}


def compare(before: dict, after: dict | None) -> dict:
    """One task's line: what it was, what it is now, and whether that is the same."""
    then = verdict(before)
    row = {"before": {**then, "attempt": before["attempt"]["id"], "checker": before["attempt"]["tools"].get("jvmcontract")}}
    if after is None:
        return {**row, "after": None, "same": False}
    now = verdict(after)
    row["after"] = {**now, "attempt": after["attempt"]["id"], "checker": after["attempt"]["tools"].get("jvmcontract"),
                    "seconds": after["attempt"].get("seconds")}
    return {**row, "same": then == now}


@functools.cache
def fixed(commit: str | None) -> bool:
    """Whether the checker of this commit has both fixes."""
    return bool(commit) and all(subprocess.run(["git", "merge-base", "--is-ancestor", fix, commit], cwd=ROOT, capture_output=True).returncode == 0
                                for fix in FIXES)


def old() -> dict[str, dict[str, dict]]:
    """{example folder: {task: its newest decided receipt}} where no checker with both fixes decided the task."""
    rows = collections.defaultdict(dict)
    for task in sorted(ROOT.glob("examples/[0-9]*/receipts/*")):
        found = receipts(task)
        last = newest(found)
        if last and not any(fixed((r["attempt"].get("pipeline") or {}).get("sourceCommit")) for r in found.values()
                            if (r.get("conclusion") or {}).get("status") in DECIDED):
            rows[task.parents[1].name][task.name] = last
    return dict(rows)


def run(number: str, tasks: list[str], seconds: str | None) -> int:
    folder = next(ROOT.glob(f"examples/{number}-*"))
    before = {t: receipts(folder / "receipts" / t) for t in tasks}
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    build = subprocess.run([sys.executable, "examples/tools/build.py", number, "--tasks", ",".join(tasks),
                            *(["--checker-seconds", seconds] if seconds else [])], cwd=ROOT, stdout=subprocess.PIPE, text=True)
    said = build.stdout
    print(said, flush=True)
    rows = {}
    for task in tasks:
        here = folder / "receipts" / task
        new = {k: v for k, v in receipts(here).items() if k not in before[task]}
        rows[task] = compare(newest(before[task]), newest(new))
        if not rows[task]["same"]:
            rows[task]["said"] = [line for line in said.splitlines() if f"task {task}" in line and "running" not in line]
            for attempt in new:
                shutil.copytree(here / attempt, out / "changed" / folder.name / task / attempt)
    changed = [t for t, r in rows.items() if not r["same"]]
    report = {"example": folder.name, "buildExit": build.returncode, "tasks": rows, "changed": changed}
    (out / f"{number}.json").write_text(json.dumps(report, indent=1) + "\n")
    print(f"{folder.name}: {len(tasks) - len(changed)} of {len(tasks)} verdicts are the same" + (f"; changed or missing: {', '.join(changed)}" if changed else ""))
    if build.returncode:
        print(f"build.py exited {build.returncode}", file=sys.stderr)
    return int(bool(changed or build.returncode))


def manifest(created: str) -> dict:
    """A job an example, with the limits its tasks had when they were decided."""
    rows = []
    for example, tasks in old().items():
        jobs = [json.loads(p.read_text()) for r in tasks.values() if (r["attempt"].get("pipeline") or {}).get("jobId")
                for p in ROOT.glob(f"verification/jobs/**/{r['attempt']['pipeline']['jobId']}.json")]
        limits = [int(s) for j in jobs for step in j["steps"] for s in re.findall(r"--checker-seconds (\d+)", step.get("run", ""))]
        memory = max([int(m[:-1]) for j in jobs if (m := (j.get("resources") or {}).get("memory", "")).endswith("G")], default=3)
        spent = sum(float(r["attempt"].get("seconds") or 0) for r in tasks.values())
        number = example[:3]
        builds = "upstream-build" in (ROOT / "examples" / example / "target.json").read_text()
        minutes = 5 + round(2 * spent / 60)
        rows.append({"row": number, "vars": {"example": example, "tasks": ",".join(tasks), "count": str(len(tasks)),
                                             "limit": f" {max(limits)}" if limits else ""},
                     "override": {"resources": {"cpus": 2.0, "memory": f"{memory}G", "duration": f"{minutes}m", "timeout": f"{3 * minutes}m"},
                                  **({"requires": [*REQUIRES, "maven"]} if builds else {})}})
    where = HERE.relative_to(ROOT)
    return {"schema": "itl-job-batch/v1", "batch": "older-example-proofs", "title": "Older example proofs on today's checker", "created": created,
            "submitted": {"by": "the clean-up of the findings list"},
            "template": {
                "title": "Decide {count} older tasks of example {row} again",
                "description": "VF-055: the checker had two faults until 2026-11-23 that could prove a false claim. This runs the tasks of {example} "
                               "that only an older checker has decided, with the current one, and compares each verdict and obligation with the stored receipt.",
                "purpose": "verify", "workload": "verification",
                "priority": -1, "labels": {"capability": ["jvmcontract:prove"]}, "links": {"findings": ["VF-055"], "afterBriefs": AFTER_BRIEFS},
                "expected": "every verdict and every obligation is the same as in the stored receipt, and the script exits 0",
                "requires": REQUIRES,
                "steps": [{"name": "run and compare", "run": f"python3 {where}/again.py run {{row}} {{tasks}}{{limit}}"}],
                "outputs": [f"{where}/results/{{row}}.json", {"path": f"{where}/results/changed", "required": False}]},
            "rows": rows}


def beside(created: str) -> dict:
    """The tasks a script decided beside the route: `besideRoute` in target.json names the job. The script exits 1 when a
    verdict is not the expected one, so the same steps are run, into a folder of their own."""
    rows = {}
    for path in sorted(ROOT.glob("examples/[0-9]*/target.json")):
        resting = collections.defaultdict(list)
        for task in json.loads(path.read_text())["tasks"]:
            if job := (task.get("besideRoute") or {}).get("job"):
                resting[job].append(task["id"])
        for job, tasks in resting.items():
            result = json.loads(next(ROOT.glob(f"verification/results/**/{job}/result.json")).read_text())
            if fixed(result["sourceCommit"]):
                continue
            was = json.loads(next(ROOT.glob(f"verification/jobs/**/{job}.json")).read_text())
            again = {"steps": [s for s in was["steps"] if s["run"].split("prove.py ")[1].split()[0] in tasks],  # a later job can answer the rest
                     "outputs": [o for o in was["outputs"] if set(Path(o).parts) & set(tasks)]}
            again = json.loads(re.sub(r"(verification/\.work-\d+)/[\w-]+", rf"\1/{BESIDE}", json.dumps(again)))
            number = path.parent.name[:3]
            rows[job] = {"row": f"{number}-{sum(r['vars']['example'] == path.parent.name for r in rows.values()) + 1}",
                         "vars": {"example": path.parent.name, "job": job},
                         "override": {**again, "requires": was["requires"],
                                      "resources": {k: v for k, v in was["resources"].items() if k in ("cpus", "memory", "duration", "timeout")}}}
    return {"schema": "itl-job-batch/v1", "batch": BESIDE, "title": "Older answers beside the route on today's checker", "created": created,
            "submitted": {"by": "the clean-up of the findings list"},
            "template": {
                "title": "Decide the answers of {example} beside the route again",
                "description": "VF-055: the checker had two faults until 2026-11-23 that could prove a false claim. This runs the steps of job {job} "
                               "once more with the current checker. Its answers count for {example} and came from an older one.",
                "purpose": "verify", "workload": "verification",
                "priority": -1, "labels": {"capability": ["jvmcontract:prove"]},
                "links": {"findings": ["VF-055"], "afterBriefs": AFTER_BRIEFS}, "expected": "every step exits 0: each verdict is the one the task expects",
                "steps": [], "stopOnFailure": False},
            "rows": list(rows.values())}


def main(argv: list[str]) -> int:
    if argv[:1] == ["list"]:
        rows = old()
        for example, tasks in rows.items():
            print(f"{example}: {', '.join(tasks)}")
        print(f"{sum(map(len, rows.values()))} tasks of {len(rows)} examples")
        return 0
    if argv[:1] == ["run"] and len(argv) in (3, 4):
        return run(argv[1], argv[2].split(","), argv[3] if len(argv) == 4 else None)
    if argv[:1] in (["manifest"], ["beside"]) and len(argv) == 2:
        print(json.dumps((manifest if argv[0] == "manifest" else beside)(argv[1]), indent=1))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
