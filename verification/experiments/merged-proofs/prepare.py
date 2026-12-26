#!/usr/bin/env python3
"""Print one pinned manifest or save all five and their comparison plan. Never submit work."""
import argparse
from copy import deepcopy
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "jobs"), str(ROOT / "lib/python"), str(ROOT / "verification")]
import batch  # noqa: E402
import pipeline  # noqa: E402
import compare  # noqa: E402
from measurement_commands import AR, IO, check_outputs, relabel_table, require  # noqa: E402

A = "33ad3c1a10117be32fe17c47904e6b4255ae842b"
B = "d385f49aab85bbee90162ca39bc875d1827f400b"
# The final review added the whole profile. The checked manifest selects its older profiles explicitly.
FINAL_RANDOM = "c584a8168d1984c278608f9a4efa5caec83b7933"
STORED = "248865874476414e6c0ea3a699ba7d31faffd1db"
B3 = "2157a6e54ddf0e8691677f9ec3d7a3653d509573"
PROGRAMS = "20261225-194501-check-the-interpreter-against-java-and-r-fb2e1f03f5cf"
PARTS = {"tables": 24, "random": 22, "months": 1, "io": 28, "programs": 1}
FORM = "merged-proofs/v1"


def git(*args):
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=ROOT, capture_output=True, check=True,
                          env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}).stdout


def read(rev, name):
    return git("show", rev + ":" + name)


def selectors(steps, get, rev):
    """Read test targets as text. The step promises still check actual execution later."""
    for i, step in enumerate(steps, 1):
        args = shlex.split(step["run"])
        if "--test" in args:
            target = args[args.index("--test") + 1]
            contents = get(rev, f"lib/tests/{target}.rs").decode()
            require("#[test]" in contents, f"no tests in target {i}")
            filters = args[args.index("--exact") + 1:] if "--exact" in args else []
            require(all(re.search(r"\bfn\s+" + re.escape(t) + r"\s*\(", contents) for t in filters),
                    f"missing integration test in step {i}")
        else:
            require("--lib" in args, "unsupported test command")
            selectors = [t for t in args[args.index("--") + 1:] if "::tests::" in t]
            require(selectors, "missing library test filter")
            for name in selectors:
                module, test = name.split("::tests::")
                path = module.replace("::", "/") + (".rs" if "::" in module else "/mod.rs")
                src = get(rev, "lib/src/" + path).decode()
                require("mod tests" in src and "#[test]" in src and
                        (not test or re.search(r"\bfn\s+" + re.escape(test) + r"\s*\(", src)),
                        f"missing library test in step {i}")


def changed_ordinals(a, b):
    def checks(data):
        return [(name, c) for name, case in json.loads(data)["cases"].items() for c in case["checks"]]
    before, after = checks(a), checks(b)
    return [i + 1 for i in range(max(len(before), len(after))) if before[i:i+1] != after[i:i+1]]


def recipe(rev, created, label, *, get=read):
    """Use the original row boundaries, commands, inputs, resource limits and test promises."""
    require(re.fullmatch("[a-f0-9]{40}", rev), "supply the full Git commit")
    require(re.fullmatch(r"merged(?:-[a-z0-9]+)*", label) and not label.endswith("-steps")
            and len(label) <= 32, "use merged or merged-SUFFIX, reserving -steps for the twins")
    require(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00", created)
            and datetime.fromisoformat(created).tzinfo, "use a UTC timestamp to the second with +00:00")
    compare.counters(get(rev, "lib/src/bmc/mod.rs").decode())
    plans = {}
    inputs = {}
    def same(head, path):
        raw = get(rev, path)
        saved = get(head, path)
        if raw != saved and "/registration" in path:
            raise ValueError(f"registration changed in {path}, differing 1-based positions {changed_ordinals(saved, raw)}")
        require(raw == saved, f"reviewed input changed: {path}")
        return json.loads(raw) if path.endswith(".json") else raw
    for name in ("", ".overloads", ".calendar", ".divisors", ".leaps", ".periods", ".every", ".months"):
        same(A, AR + "/registration" + name + ".json")
    same(B, IO + "/registration.json")
    for script in ("measure.py", "Replay.java", "TypedReplay.java"):
        same(A, AR + "/" + script)
    random_path = "lib/tools/random_arithmetic.py"
    require(get(rev, random_path) in (get(A, random_path), get(FINAL_RANDOM, random_path)),
            "reviewed input changed: " + random_path)
    for script in ("measure.py", "registry.py", "sweep_results.py", "shared/Sweep.java"):
        same(B, IO + "/" + script)
    compare.registry(get, rev)

    def old(head, name):
        return json.loads(get(head, "verification/batches/" + name + ".json"))["rows"]

    def add(part, template, rows, prior):
        require(len(rows) == len(prior) == PARTS[part], f"wrong number of rows for {part}")
        name = f"ask-{label}-{part}"
        template.update(source={"revision": rev}, priority=-1)
        plans[part] = dict(schema="itl-job-batch/v1", batch=name, created=created, title=f"Merged checker · {part} · {label}",
                           template=template, rows=rows)
        inputs[part] = prior

    for part, previous in (("tables", "checked"), ("random", "checked"), ("months", "months")):
        original = same(A, f"{AR}/{previous}.manifest.json")
        earlier = old(A, original["batch"])
        rows, bindings = [], {}
        for row in original["rows"]:
            key, spec = row["row"], row["override"]
            if (part == "random") != key.startswith("random-"):
                continue
            for step in spec["steps"]:
                run = step["run"]
                if part == "random":
                    step["run"] = run.replace("/runs/checked/", f"/runs/{label}/")
                else:
                    step["run"] = relabel_table(run, previous, label)
                require(run != step["run"], "unchanged arithmetic command")
            spec["outputs"] = [p.replace("/runs/" + previous, "/runs/" + label) for p in spec["outputs"]]
            if part == "tables":
                require(len(spec["steps"]) == 2 and spec["steps"][1]["run"].startswith("JVMCONTRACT_CHECK_STEPS=1 ")
                        and f" {label}-steps " in spec["steps"][1]["run"], "step comparison lost")
            if part == "random":
                require(spec["steps"][0]["run"].startswith("JVMCONTRACT_CHECK_STEPS=1 "), "random step checks lost")
                args = shlex.split(spec["steps"][0]["run"])
                require("--profile" in args and "whole" not in args, "expected explicit historical profiles")
                spec.pop("description", None)
            if part == "months":
                spec["title"] = "Registered month comparisons on the merged checker"
            rows.append(row)
            bindings[key] = {"job": earlier[key]["current"], "label": previous}
        template = original["template"]
        template["description"] = ("Repeat the same generated arithmetic programs and seeds against Java with step checks." if part == "random"
                                   else "Repeat the registered arithmetic claims on the original inputs and bounds. Replay each counterexample on the JVM.")
        add(part, template, rows, bindings)

    rows, bindings = [], {}
    for previous, n in (("buffers", 13), ("buffers-laws", 10), ("paced-laws", 5)):
        original = same(B, f"{IO}/{previous}.manifest.json")
        earlier = old(B, original["batch"])
        require(len(original["rows"]) == n, "wrong source batch size")
        for r in original["rows"]:
            k = r["row"]
            rows.append(r)
            bindings[k] = {"job": earlier[k]["current"], "label": previous}
            if k == "B3":
                bindings[k]["stored"] = B3
        oldstep, = original["template"]["steps"]
        step = dict(oldstep, run=oldstep["run"].replace(f"/measure.py {previous} ", f"/measure.py {label} "))
        require(step["run"] != oldstep["run"], "unchanged stateful command")
        new = {**original["template"], "title": "Registered stateful questions · {row} · " + label,
               "description": "Repeat all registered sides and JVM sweeps with the merged checker. Repeat each counterexample on the JVM.",
               "steps": [step], "outputs": [f"{IO}/runs/{label}/{{row}}"]}
        if previous == "buffers":
            template = new
        require(template == new, "inconsistent stateful templates")
    add("io", template, rows, bindings)

    jobspec = same(B, f"verification/jobs/2026/12/25/{PROGRAMS}.json")
    require(len(jobspec["steps"]) == 11 and all(s["promises"]["tests"]["min"] > 0 for s in jobspec["steps"]),
            "missing interpreter controls or test promises")
    selectors(jobspec["steps"], get, rev)
    spec = {k: jobspec[k] for k in ("title", "description", "purpose", "workload", "labels", "expected", "case",
                                    "requires", "resources", "environment", "stopOnFailure")}
    # Keep the exact commands out of template substitution.
    add("programs", spec, [{"row": "programs", "override": {"steps": jobspec["steps"]}}], {"programs": {"job": PROGRAMS}})

    overlay = json.loads(get(STORED, IO + "/runs/review-heap/I4/result.json"))
    sides = [["03", "I4", name, side] for name, answers in overlay["answers"].items() for side in answers]
    require(len(sides) == 10, "historical review moved")
    plan = dict(schema=FORM, source=rev, label=label, created=created, stored=STORED,
                review={"job": overlay["job"], "case": "I4", "label": "review-heap", "sides": sides}, parts={})
    all_ids = set()
    for part, manifest in plans.items():
        jobs = batch.expand(deepcopy(manifest), pipeline)  # validates in memory, never invokes submit
        rows = {}
        for job in jobs:
            require(job["source"] == {"revision": rev} and job["priority"] == -1 and not job.get("supersedes"),
                    "lost the revision or priority")
            require(job["id"] not in all_ids, "job identity collision")
            check_outputs(part, job, label)
            all_ids.add(job["id"])
            key = job["batch"]["row"]
            rows[key] = {"job": job["id"], "work": job["batch"]["work"], "old": inputs[part][key]}
        plan["parts"][part] = {"batch": manifest["batch"], "rows": rows}
    return plans, plan


def unused(plan):
    label = plan["label"]
    paths = [f"{AR}/runs/{label}", f"{AR}/runs/{label}-steps", f"{IO}/runs/{label}"]
    for group in plan["parts"].values():
        batch_id = group["batch"]
        paths.extend([f"verification/batches/{batch_id}.json", f"verification/batches/history/{batch_id}"])
        for row in group["rows"].values():
            job = row["job"]
            paths.append(f"verification/jobs/{job[:4]}/{job[4:6]}/{job[6:8]}/{job}.json")
    why = "label, batch or job already in use. Keep the original plan or choose a fresh label"
    require(not any((ROOT / path).exists() for path in paths), why)
    for rev in (plan["source"], "refs/remotes/origin/develop", "refs/itl/writer/v1/line"):
        require(not git("ls-tree", "--name-only", rev, "--", *paths), why)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", help="40-digit commit named after both pushes")
    parser.add_argument("created", help="one ISO timestamp with offset for the entire set")
    parser.add_argument("--label", default="merged")
    out = parser.add_mutually_exclusive_group(required=True)
    out.add_argument("--part", choices=[*PARTS, "plan"])
    out.add_argument("--out", type=Path, help="new directory outside the checkout")
    a = parser.parse_args()
    require(re.fullmatch("[a-f0-9]{40}", a.revision), "supply the full Git commit")
    require(git("cat-file", "-t", a.revision).strip() == b"commit", "name a commit")
    git("merge-base", "--is-ancestor", a.revision, "refs/remotes/origin/develop")
    git("merge-base", "--is-ancestor", a.revision, "refs/itl/writer/v1/line")
    docs, plan = recipe(a.revision, a.created, a.label)
    for head, path in ((A, AR + "/cases"), (B, IO + "/cases"), (B, IO + "/shared")):
        require(git("rev-parse", head + ":" + path) == git("rev-parse", a.revision + ":" + path),
                "case inputs changed after preparation. compare sources against the reviewed inputs before proceeding")
    unused(plan)
    docs["plan"] = plan
    if a.part:
        print(json.dumps(docs[a.part], indent=2))
    else:
        require(not a.out.resolve().is_relative_to(ROOT), "keep the plan outside the checkout")
        a.out.mkdir(mode=0o700)
        for part, data in docs.items():
            (a.out / (part + ".json")).write_text(json.dumps(data, indent=2) + "\n")
        print("76 jobs planned in five batches. No jobs submitted.")
        print("Before each portion require over 632 GB free for 76, or over 429 GB for 47 and over 303 GB for 29.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, batch.Problem, subprocess.CalledProcessError) as exc:
        why = str(exc) if type(exc) is ValueError else type(exc).__name__
        sys.exit(f"Cannot prepare these manifests ({why}). Check both pushes, the revision and the reviewed inputs.")
