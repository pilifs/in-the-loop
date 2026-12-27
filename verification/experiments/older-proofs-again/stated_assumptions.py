#!/usr/bin/env python3
"""The full assumptions of the proofs that the recheck of older proofs has finished, taken from where they still are.

    stated_assumptions.py LINE-CHECKOUT WORK-FOLDERS OUT.json

Until 27 December 2026 a report of the recheck kept a new proof's verdict and the checker's statistics, and not the
list of assumptions the proof states (again.py keeps it since). The lists of the proofs made before were still in each
job's work folder, which the runner removes in time. This takes them out, route by route, holds each against the
stored proof's list with again.py's own comparison (compare_assumptions, with its known rewordings and the conditions
for another proof of the same helper), and writes one record: stated-assumptions.json beside this file.

LINE-CHECKOUT is a checkout with the reports and results of the jobs. WORK-FOLDERS is where the runner keeps each
job's work folder (JOB/ATTEMPT/work). Nothing is changed anywhere but OUT.json. Once the work folders are gone this
can't run again: the record is what stays, and llm-dlc/loops/recheck-portions-results.md says what it covers.
"""
import collections
import fnmatch
import functools
import glob
import hashlib
import json
import re
import sys
from pathlib import Path

LINE, WORK, OUT = (Path(a) for a in sys.argv[1:4])
HERE = "verification/experiments/older-proofs-again"
WORKSPACE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import again  # noqa: E402

LISTS: dict[str, int] = {}     # each different list once
PROOFS, MISSING = [], []
COUNTS = collections.defaultdict(collections.Counter)
UNANSWERED = collections.defaultdict(collections.Counter)   # tasks that were asked and have no decided answer: no proof, so no list


@functools.cache
def cache_files() -> dict[str, str]:
    """{claim key: one file of the proof caches in the jobs' folders that holds it}."""
    found = {}
    for path in sorted(glob.glob(str(WORK / "*older-*" / "*" / "work" / "**" / "proof-cache" / "claims" / "*" / "*.json"), recursive=True, include_hidden=True)):
        found.setdefault("sha256:" + Path(path).stem, path)
    return found


def helper(key: str):
    path = cache_files().get(key)
    return json.loads(Path(path).read_text()) if path else None


def kept(lists) -> list[int | None]:
    """The numbers of the lists of one record's checks, each list stored once."""
    out = []
    for one in lists:
        if one is None:
            out.append(None); continue
        key = json.dumps(one, sort_keys=True)
        out.append(LISTS.setdefault(key, len(LISTS)))
    return out


def verdict(said: dict) -> str:
    if said["differ"]:
        return "differs"
    if said.get("refuted"):
        return "refuted by the same counterexample on a JVM, under another assumption" + (", reworded since " + ", ".join(sorted({w["since"] for w in said["reworded"]})) if said["reworded"] else "")
    if said.get("helperProofs"):
        return "another proof of the same helper" + (", reworded since " + ", ".join(sorted({w["since"] for w in said["reworded"]})) if said["reworded"] else "")
    if said["reworded"]:
        return "reworded since " + ", ".join(sorted({w["since"] for w in said["reworded"]}))
    nothing = said.get("nothingStored")
    if isinstance(nothing, int) and nothing and nothing < sum(s["cases"] for s in said["stated"]) and not said["differ"] and not said["reworded"]:
        return f"same, and {nothing} cases with nothing stored"
    if nothing is True or (isinstance(nothing, list) and len(nothing) == len(said["stated"])) or (isinstance(nothing, int) and nothing and nothing == sum(s["cases"] for s in said["stated"])):
        return "nothing stored"
    return "same"


def add(route: str, row: str, job: str, name: str, said: dict, targets, cases: int | None = None, source: str = ""):
    what = verdict(said)
    COUNTS[route][what] += cases or 1
    entry = {"route": route, "row": row, "job": job, "proof": name, "targets": targets, "comparison": what, "lists": kept(said["stated"]) if cases is None else
             [{"cases": s["cases"], "lists": kept(s["assumptions"])} for s in said["stated"]], "from": source}
    if cases is not None:
        entry["cases"] = cases
        entry["caseCounts"] = said["cases"]  # how many cases the comparison put where
    if said["reworded"]:
        entry["reworded"] = sorted({(w["since"]) for w in said["reworded"]})
    if said["differ"]:
        entry["differ"] = said["differ"]
    if said.get("helperProofs"):
        entry["helperProofs"] = said["helperProofs"]
    if said.get("refuted"):
        entry["refuted"] = said["refuted"]
    if said.get("nothingStored"):
        entry["nothingStored"] = said["nothingStored"]
    PROOFS.append(entry)


def jobs_of(batch_part: str) -> dict[str, Path]:
    """{job id: its result folder on the line} for the recheck's jobs of one batch, those that ran on a recheck revision."""
    found = {}
    for f in sorted(glob.glob(str(LINE / f"verification/results/*/*/*/*{batch_part}*/result.json"))):
        r = json.loads(Path(f).read_text())
        if r["sourceCommit"][:12] in ("93f934a892f7", "ef378de5ff67", "ffe23750de76"):
            found[Path(f).parent.name] = Path(f).parent
    return found


def work_of(job: str) -> Path | None:
    hits = sorted(glob.glob(str(WORK / job / "*" / "work")))
    return Path(hits[-1]) if hits else None


def example_rows():
    """Example rows and the two rows whose answers are kept outside the receipts: one receipt a task."""
    stored_paths = again.stored() if hasattr(again, "stored") else {}
    reports = [(p, "example rows") for p in sorted((LINE / HERE / "results").glob("[0-9]*.json"))]
    reports += [(p, "answers outside the receipts, stored") for p in sorted((LINE / HERE / "results/stored").glob("*.json"))]
    for job, folder in {**jobs_of("older-example-proofs"), **jobs_of("older-answers-outsid")}.items():
        for p in sorted((folder / "outputs" / HERE / "results").glob("[0-9]*.json")) + sorted((folder / "outputs" / HERE / "results/stored").glob("*.json")):
            if not (LINE / HERE / "results" / p.name).is_file() or p.stem in ("316", "326", "338", "339", "287"):
                reports.append((p, "example rows"))
    seen = set()
    for path, route in reports:
        d = json.loads(path.read_text())
        if again.LAYOUT in d["tasks"] or (d["example"], str(path)) in seen:
            continue
        for task, row in d["tasks"].items():
            if not row.get("after") and isinstance(row.get("before"), dict) and (d["example"], task, None) not in seen:
                # No saved answer. The checker may still have decided: its own record stays in the attempt's folder.
                seen.add((d["example"], task, None))
                found = sorted(glob.glob(str(WORK / "*" / "*" / "work" / ".build-py" / "*" / "targets" / d["example"][:3] / task / "*" / "verifier" / "verifier.json"), include_hidden=True))
                decided = []
                for one in found:
                    said = json.loads(Path(one).read_text())
                    checks = list((said.get("record") or said).get("observations") or [])
                    if checks and all(c.get("verdict") in ("verified", "violation") for c in checks):
                        decided.append((one, checks))
                if not decided:
                    UNANSWERED[route][d["example"][:3]] += 1
                    continue
                one, new_proofs = decided[-1]
                old_dir = LINE / "examples" / d["example"] / "receipts" / task / row["before"]["attempt"]
                old_proofs = again.proofs(old_dir)
                said = again.compare_assumptions(old_proofs if old_proofs is not None else [{} for _ in new_proofs], new_proofs, helper=helper)
                said.pop("helperProofsKept", None)
                add(route, d["example"][:3], Path(one).relative_to(WORK).parts[0], task, said, [p.get("target") for p in new_proofs],
                    source="the job's work folder, .build-py/RUN/targets/ROW/TASK/ATTEMPT/verifier/verifier.json: the checker decided, the receipt was not saved")
                continue
            if not row.get("after") or not isinstance(row.get("before"), dict) or "attempt" not in row["after"]:
                continue
            key = (d["example"], task, row["after"]["attempt"])
            if key in seen:
                continue
            seen.add(key)
            new = sorted(glob.glob(str(WORK / "*" / "*" / "work" / "examples" / d["example"] / "receipts" / task / row["after"]["attempt"])))
            job = Path(new[-1]).parents[5].parent.name if new else ""
            if not new or (new_proofs := again.proofs(Path(new[-1]))) is None:
                MISSING.append({"route": route, "row": d["example"][:3], "proof": task, "why": "no work folder with the new receipt" if not new else "the new receipt has no record of the checker"})
                COUNTS[route]["NOT RECOVERED"] += 1
                continue
            old_dir = LINE / "examples" / d["example"] / "receipts" / task / row["before"]["attempt"]
            if not old_dir.is_dir():  # an answer kept outside the receipts: the tool's own table says where
                named = (stored_paths.get(d["example"]) or {}).get("tasks", {}).get(task)
                old_dir = Path(named).parent if named else old_dir
                assert old_dir.name == row["before"]["attempt"], (task, old_dir)
            old_proofs = again.proofs(old_dir)
            old_record, new_record = (json.loads((d / "result.json").read_text()) if (d / "result.json").is_file() else {} for d in (old_dir, Path(new[-1])))
            said = again.compare_assumptions(old_proofs if old_proofs is not None else [{} for _ in new_proofs], new_proofs,
                                             helper=helper, code=(again.bytecode(old_record), again.bytecode(new_record)))
            said.pop("helperProofsKept", None)
            if old_proofs is None:
                said["nothingStored"] = True
            add(route, d["example"][:3], job, task, said, [p.get("target") for p in new_proofs], source="the job's work folder, receipts/TASK/ATTEMPT/records/verifier.json")


def selector_rows():
    """Rows that the selector tool decided: a pack of cases a run, each case one output of the checker."""
    old = again.old_selectors()
    runs = {}   # (example, task) -> (result, run folder, job, where from)
    for path in sorted((LINE / HERE / "results/selectors").glob("*/*/*/tasks/*/result.json")):
        runs[path.parts[-6], path.parent.name] = (json.loads(path.read_text()), path.parents[2], "", "the line, results/selectors")
    for job, folder in jobs_of("older-answers-outsid").items():
        for path in sorted((folder / "outputs" / HERE / "results/selectors").glob("*/*/*/tasks/*/result.json")):
            runs.setdefault((path.parts[-6], path.parent.name), (json.loads(path.read_text()), path.parents[2], job, "the failed job's kept outputs"))
    for (example, task), (now, run, job, source) in sorted(runs.items()):
        path = (old.get(example) or {}).get(task)
        if path is None:
            MISSING.append({"route": "selector rows", "row": example[:3], "proof": task, "why": "no stored result of the selector tool"}); continue
        if now.get("status") not in again.DECIDED:  # asked, and no answer: no proof, so no list of one
            UNANSWERED["selector rows"][example[:3]] += 1
            continue
        then = json.loads(path.read_text())
        said = again.selector_assumptions(then, path.parents[2], now, run)
        unread = len(now["checked"]) - sum(s["cases"] for s in said["stated"])
        if unread:
            MISSING.append({"route": "selector rows", "row": example[:3], "proof": task, "why": f"{unread} cases whose new output can't be read"})
            COUNTS["selector rows"]["NOT RECOVERED"] += unread
        if said.get("nothingStored"):
            COUNTS["selector rows"]["of those: no stored case of the same value, or it states no list"] += said["nothingStored"]
        add("selector rows", example[:3], job, task, {**said, "nothingStored": None} if not said.get("nothingStored") else said, [now.get("entry")], cases=len(now["checked"]) - unread, source=source)


def experiment_rows():
    """Experiment statements: every stored file that holds what the checker printed, against the new file of that name."""
    table = again.experiments()
    for example, entry in table.items():
        number = example[:3]
        for name, experiment in entry["experiments"].items():
            new = [LINE / HERE / "results/experiments" / example / name]
            job = ""
            for j, folder in jobs_of("older-experiment-sta").items():
                p = folder / "outputs" / HERE / "results/experiments" / example / name
                if p.exists() and not new[0].exists():
                    new, job = [p], j
            before = again.outputs(WORKSPACE / experiment["stored"]) if (WORKSPACE / experiment["stored"]).exists() else {}
            before = {f: said for f, said in before.items() if not any(fnmatch.fnmatch(f, pattern) for pattern in experiment.get("without", []))}
            after = again.outputs(new[0]) if new[0].exists() else {}
            for file, said_before in before.items():
                now = after.get(file)
                if now is None:
                    MISSING.append({"route": "experiment statements", "row": number, "proof": f"{name}/{file}", "why": "no new output: the statement was not asked again"})
                    COUNTS["experiment statements"]["NOT RECOVERED (not asked)"] += 1
                    continue
                said = again.compare_assumptions(said_before, now)
                add("experiment statements", number, job, f"{name}/{file}", said, [c.get("target") for c in now], source="the failed job's kept outputs" if job else "the line, results/experiments")


def layout_rows():
    for folder in sorted((LINE / HERE / "results" / again.LAYOUT).iterdir()):
        new = json.loads((folder / "result.json").read_text()); old = json.loads((LINE / "examples" / folder.name / "result.json").read_text())
        now, then = again.layout_checks(new), again.layout_checks(old)
        if not now or all(again.assumed(c) is None for c in now):
            COUNTS["older layout"]["the new record states no list (an effect or joint run)"] += 1
            PROOFS.append({"route": "older layout", "row": folder.name[:3], "job": "", "proof": again.LAYOUT, "targets": [], "comparison": "no list in the new record", "lists": [], "from": "the line, results/older-layout"})
            continue
        # As run_layout of the tool does it, with the helper's proof from the job's folder.
        said = again.compare_assumptions(then or [{} for _ in now], now, helper=helper, code=(again.bytecode(old), again.bytecode(new)))
        said.pop("helperProofsKept", None)
        add("older layout", folder.name[:3], "", again.LAYOUT, said, [], source="the line, results/older-layout/EXAMPLE/result.json")


def beside_rows():
    """Answers beside the route: one outcome.json a task. The stored one is the file that the job named in target.json
    (besideRoute.job) wrote: its changes.diff on the line names the path."""
    def read(path: Path) -> list[dict]:
        said = json.loads(path.read_text())
        return again.checks(said) or [c for c in [said] if isinstance(c, dict) and "stated" in c]

    for job, folder in jobs_of("older-answers-beside").items():
        r = json.loads((folder / "result.json").read_text())
        for o in r["outputs"]:
            if not o["path"].endswith("/outcome.json"):
                continue
            new = next((p for p in (folder / "outputs" / o["path"], LINE / o["path"]) if p.is_file()), None)
            task = Path(o["path"]).parent.name
            row = job.split("-")[-3] + "-" + job.split("-")[-2]
            if new is None:
                MISSING.append({"route": "beside the route", "row": row, "proof": task, "why": "the job's outcome.json is not kept"}); COUNTS["beside the route"]["NOT RECOVERED"] += 1; continue
            now = read(new)
            example = next((LINE / "examples").glob(row[:3] + "-*"))
            named = next(t for t in json.loads((example / "target.json").read_text())["tasks"] if t["id"] == task)["besideRoute"]["job"]
            old = None
            for diff in glob.glob(str(LINE / "verification/results" / (named + "*") / "changes.diff")):
                for path in re.findall(r"^\+\+\+ b/(\S+/" + re.escape(task) + r"/outcome\.json)$", Path(diff).read_text(), re.M):
                    if (LINE / path).is_file():
                        old = LINE / path
            then = read(old) if old else None
            said = again.compare_assumptions(then if then is not None and len(then) == len(now) else [{} for _ in now], now)
            if then is None:
                said["nothingStored"] = True
            add("beside the route", row, job, task, said, [c.get("target") for c in now],
                source="the line, the job's outcome.json" + (f"; stored: {old.relative_to(LINE)}" if old else "; no stored outcome found"))


def helper_proofs() -> tuple[list[dict], list[dict]]:
    """The proofs that another proof rests on: a changed helper is proved first, as a check of its own, and kept in the
    job's proof cache under its claim key. The caller's proof cites that key in an assumption of kind `callee` and
    basis `proved`. Returns the cached proofs found in the jobs' folders, and every such assumption with whether the
    proof it cites is among them."""
    cached = {}
    for path in sorted(glob.glob(str(WORK / "*older-*" / "*" / "work" / "**" / "proof-cache" / "claims" / "*" / "*.json"), recursive=True, include_hidden=True)):
        said = json.loads(Path(path).read_text())
        job = Path(path).relative_to(WORK).parts[0]
        detail = said.get("detail") or {}
        statement = detail.get("statement") or {}
        entry = cached.setdefault(said["key"], {"key": said["key"], "jobs": [], "verdict": (said.get("outcome") or {}).get("verdict"),
                                                "checker": said.get("provenance", "").split(", on ")[0],   # without the folders of the machine it ran on
                                                "said": (detail.get("output") or "").strip().splitlines()[:1], "bounds": statement.get("bounds"),
                                                "lists": kept([[{k: a.get(k) for k in ("kind", "basis", "text")} for a in statement.get("assumptions") or []]]),
                                                "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(), "citedBy": []})
        if job not in entry["jobs"]:
            entry["jobs"].append(job)
    cites = []
    all_lists = [json.loads(k) for k in LISTS]
    for proof in PROOFS:
        numbers = [n for item in proof["lists"] for n in ((item["lists"] if isinstance(item, dict) else [item]))]
        for number in numbers:
            for assumption in (all_lists[number] if number is not None else []):
                if assumption.get("kind") == "callee" and assumption.get("basis") == "proved":
                    for key in re.findall(r"claim (sha256:[0-9a-f]{64})", assumption["text"]):
                        found = key in cached
                        cite = {"route": proof["route"], "row": proof["row"], "proof": proof["proof"], "key": key, "helperProofKept": found}
                        if cite not in cites:
                            cites.append(cite)
                        if found and (proof["row"], proof["proof"]) not in [tuple(c) for c in cached[key]["citedBy"]]:
                            cached[key]["citedBy"].append([proof["row"], proof["proof"]])
    return list(cached.values()), cites


if __name__ == "__main__":
    example_rows()
    selector_rows()
    experiment_rows()
    layout_rows()
    beside_rows()
    HELPERS, CITES = helper_proofs()
    print("cached proofs in the job folders:", len(HELPERS), "| cited by a callee assumption:", sum(bool(x["citedBy"]) for x in HELPERS),
          "| callee assumptions:", len(CITES), "| of those without their helper's proof:", sum(not c["helperProofKept"] for c in CITES))
    for c in CITES:
        print("   cite", c["route"], c["row"], c["proof"], c["key"][:19], "kept" if c["helperProofKept"] else "NOT KEPT")
    for route, c in COUNTS.items():
        print(route, dict(c))
    print("lists", len(LISTS), "| proofs", len(PROOFS), "| not recovered", len(MISSING))
    for m in MISSING[:20]:
        print("   missing", m)
    for p in PROOFS:
        if p["comparison"] == "differs":
            print("   DIFFERS", p["row"], p["proof"], json.dumps(p["differ"])[:400])
    routes = collections.defaultdict(collections.Counter)
    for proof in PROOFS:
        if "caseCounts" in proof:  # a selector task is counted by its cases, each where the comparison put it
            for what, count in proof["caseCounts"].items():
                routes[proof["route"]]["reworded since " + ", ".join(proof["reworded"]) if what == "reworded" else what] += count
        else:
            routes[proof["route"]][proof["comparison"]] += 1
    files = collections.Counter()
    for path in glob.glob(str(WORK / "*older-*" / "*" / "work" / "**" / "proof-cache" / "claims" / "*" / "*.json"), recursive=True, include_hidden=True):
        files[json.loads(Path(path).read_text())["key"]] += 1
    for helper in HELPERS:
        helper["files"] = files[helper["key"]]
    OUT.write_text(json.dumps({
        "about": "What every finished proof of the recheck of older proofs states it assumes, in full, taken from the jobs' work folders and from the "
                 "outputs on the line on 27 December 2026, and held against the stored proof's list with compare_assumptions of again.py. "
                 "`lists` has each different list once; a proof names its lists by their place there, one for each of its checks, and a selector task "
                 "one for each different list of its cases with the number of cases. See llm-dlc/loops/recheck-portions-results.md.",
        "revisions": ["93f934a892f7a7c933c1d4b31ab5bb720fed867f", "ef378de5ff67c9d374bbcc8707dd5f506d6ab1f2"],
        "routes": {route: dict(sorted(counts.items())) for route, counts in routes.items()},
        "withoutAProof": {route: dict(sorted(rows.items())) for route, rows in UNANSWERED.items()},
        "open": [{"route": p["route"], "row": p["row"], "proof": p["proof"]} for p in PROOFS if p["comparison"] == "differs"],
        "helperProofsNote": "A proof of a changed helper that another proof rests on, as the jobs' proof caches keep it, by its claim key. The stored proof of row 160 "
                            "cites the key sha256:5978cb6479a51e623abcd5d3577fad7261215a81793383dfb19d91afddd9c9f8. The repository has that proof only as this key, in the "
                            "example's record and page, and not its statement, so the helper's own list of November can't be held against today's.",
        "lists": [json.loads(k) for k in LISTS], "proofs": PROOFS, "helperProofs": HELPERS, "calleeAssumptions": CITES, "notRecovered": MISSING}, indent=1) + "\n")
