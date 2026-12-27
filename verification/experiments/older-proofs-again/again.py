#!/usr/bin/env python3
"""Run decided example tasks again on today's checker and compare the verdicts (VF-055).

On 2026-11-23 two faults of the checker were fixed that could let it prove a false claim (20db45cd35 and 45faa5d32e).

    again.py list                              the decided tasks that no later checker has decided, by example
    again.py run NNN TASK,TASK [SECONDS]       run them, compare, write results/NNN.json (SECONDS: the checker's limit)
    again.py run NNN                           the same for an example of the older layout, which has no tasks
    again.py manifest CREATED [REVISION [ROWS]]   the batch that runs them all, a job an example
    again.py beside CREATED [REVISION [ROWS]]     the batch for the answers beside the route: the job each rests on, once more
    again.py layout CREATED [REVISION [ROWS]]     the batch for the older layout, a job an example
    again.py stored NNN [SECONDS]              the same for the tasks of NNN whose answer is a receipt outside receipts/
    again.py selectors NNN [SECONDS]           the same for the tasks of NNN that the selector tool decided, case by case
    again.py outside CREATED [REVISION [ROWS]]    the batch for those two kinds, a job an example
    again.py experiments NNN                   run the experiment scripts of NNN again and compare what the checker printed
    again.py statements CREATED [REVISION [ROWS]] the batch for those, a job an example
    again.py single JOB                        a queued job of its own (VF-002) without its condition and with the declared
                                               inputs, for `submit --from-file`
    again.py queued [REVISION]                 what the queue has of the batches: rows on REVISION, rows that still wait
    again.py ready BATCH REVISION ROWS [--listed]  before a portion: would each row's job get as far as the checker? BATCH is
                                               manifest, beside, layout, outside or statements. The checker is not asked
    again.py ready single REVISION JOB         the same for a job of its own
    again.py jars NNN FOLDER                   the JARs that NNN's target.json pins, from the cache, by name (a job's own step)

REVISION is the commit whose checker and whose copy of this script a job uses. It takes the place of the condition
"after the landings of the briefs", which a job cannot have beside it. ROWS (105,197,...) names the rows that get it:
the user releases the recheck in portions, and a job with a revision waits for nothing but its priority. A row of
`manifest` or `beside` that is not named stays as it was queued. A row of `layout`, `outside` or `statements` that is not
named is left out, since those batches were never queued. Name every row released so far each time, so that the committed batch says what the
queue has. Leaving a row out later takes nothing back: its job with the revision stays the row's.
REVISION ROWS may be given more than once (REV1 197,312 REV2 310,311): each row then has the revision named before it.
A row released on an earlier revision keeps it that way, so its job is the same work and is not written again.

`run` exits 1 if the build failed, a task gave no verdict, the source claim, revisions, engine, solver setting,
verdict or obligations changed, or a decided task left no statistics of the checker. The report records the build
exit code separately. Full receipts are kept for tasks with changed or missing results. All of them together would take 107 MB.
Of every other decided task the report keeps the checker's statistics (`statistics`: the proof's line and `search`,
whose `native` part counts the rules a proof used). A proof that only a new rule reaches gives the same verdict, and
nothing else shows it afterwards.

A task is asked with the solver its stored answer came from. 128 of the tasks were decided with Bitwuzla
(JVMCONTRACT_SOLVER=bitwuzla-finite or bitwuzla-words, rows 310 and 313 to 331), and one of them, 310's
clock-fix-observed, took 8 seconds that way and did not end in 600 with the checker's own choice (brief 18, 13
December). The setting is read from the stored attempt's record of the checker, so `run` builds once for each setting
among its tasks, and a new answer made with another setting is not the same answer. Bitwuzla itself is found as the
checker finds it: JVMCONTRACT_BITWUZLA, or ~/tools/bitwuzla/current as in November's jobs.

Not every task's answer is a receipt under receipts/ (round prf-2, 71 tasks of 12 examples). Twelve are receipts that
only a stage folder under records/ or a job's results keep: stored.json names the file of each, and `stored NNN` asks
them through build.py as `run` does, into results/stored. The other 59 were decided by the selector tool
(`build.py NNN --native-selectors`), which proves a claim for each value of its selector and keeps a result under
records/native-selectors. `selectors NNN` runs the tool once for each revision and compares with the newest decided
result of each task: the claim, the revision, the entry, the guard, the assertion, the bounds, the admitted values, the
status, and the status of every case both results have. A proved task must have proved every admitted value. A refuted
one names its first counterexample, which may be another value than the stored one. Today's tool proves every
admitted value before it looks for that one, where the tool of November stopped at it: 13,614 cases, not 6,684. The tool writes into the
example: the new run is moved to results/selectors, with every case as the checker printed it (packed, as the tool
packs it), and a case without the checker's statistics fails the run as a task without them does.

Some pages rest a label or the proof of a part on what an experiment script printed, outside any task (round prf-2,
part 2). experiments.json names them, an example at a time: the script as its job of November ran it, and the folder
with the stored outputs. `experiments NNN` runs each script and compares every stored file that holds what the checker
printed (also inside a pack) with the new file of the same name: the target, the domain, the assumption, the assertion
and the verdict. A script that takes no folder writes where the stored outputs are, so those are moved aside before
it runs. Its new files stay there until every script of the example has run, because a later script can read what an
earlier one wrote (370). Then they go to results/experiments and the stored ones come back, also when a script fails
or the run is stopped from outside. A decided output without the checker's statistics fails the run. Beside the
verdict, the assumptions that each new proof states are held against the stored ones: another assumption fails the
run under its own name (`otherAssumptions`), and a sentence that is known to say the same in other words (REWORDED)
is listed (`rewordedAssumptions`) and is no difference. An experiment runs with the checker's own solver unless the
table names the one its job set (308, whose pilot.py takes the cached jars, the JDK and the checker as arguments).

A job's step starts with an empty home folder and no more than its job declares (jobs/README.md, "An ordinary job on
routed storage starts each step with an empty home"). The first three jobs of the recheck declared only tools and
stopped before the checker was asked (2026-12-26, esc-9bf6183f0053486bad3b53e1a9b6d3e4). So a row that gets a
revision also names what it reads: inputs.json holds a readiness operation (JDK 21 and 25, Bitwuzla, two folders of
JARs), whose request is verification/readiness/KEY.json, and the job needs it, has no network, as every job with a
readiness, and sets JAVA_HOME. A row beside the route also gets a first step that lays its pinned JARs from the cache by
name, and its scripts take them with --jars and check their hashes as before.

A row whose preparation fetches a pinned commit names a second readiness, the folder of local git mirrors, and sets
TARGETS_GIT_MIRRORS, with which the example tools take the commit from the project's mirror and from nowhere else
(`mirrors` in inputs.json; the user's decision of 2026-12-27; examples/README.md, "A pinned commit from a local
mirror"). Such a row is ready once its mirror holds its commits, which `ready` says. Five rows can't run on declared
inputs at all: inputs.json lists them under `fetch` with the reason (a sources JAR from Maven Central, or a Maven build
of the project), and their jobs stay as they were written, which means they stop as the first three did.

`ready` runs each named row's own steps in the sandbox that the runner gives a job with a readiness (jobs/sandbox.py),
on this checkout with its writes thrown away, with a stand-in at $JVMCONTRACT that notes each call and exits 97. A row is
ready when every task (or every step that asks) got as far as that call with a JDK, with Bitwuzla where it is named, and
for a task of the route with the claim, the revisions and the bytes of its stored answer. Exit 1 unless every row is.
It can't show what a step needs after its first call, and it runs the checkout's files where a job runs REVISION's.

An example of the older layout keeps one result.json in its own folder. `run NNN` keeps the whole new record in
results/older-layout, also when nothing changed. That record leaves out the counts that are lists, so the report keeps
the statistics as the checker printed them, from the logs of the job's attempt, and a run that has none of them exits 1
as for a task. (The effect and joint runs, 170 to 172 and 190 to 195, have none: their commands print no statistics.)
It then puts the example's own files back, so that a second run compares with the stored answer too.
"""
import collections
import contextlib
import fnmatch
import functools
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "examples/tools"))
import result_format  # noqa: E402

FIXES = ("20db45cd35", "45faa5d32e")
DECIDED = ("established", "refuted")
BESIDE = "older-answers-beside-the-route"
AFTER_BRIEFS = ["proof-01-arithmetic", "proof-02-collections", "proof-03-stateful-io", "proof-04-unicode-parsing"]
REQUIRES = ["java", "javac", "git", "python3", "jvmcontract"]
LAYOUT = "older-layout"
# The user, 2026-12-25: after these two and before the other two of AFTER_BRIEFS start.
LAYOUT_AFTER = ["proof-01-arithmetic", "proof-03-stateful-io"]
# What the text of a domain says since November and always held: the harness reads every array's length first and makes
# each array on its own.
SAID_SINCE = (", not null", "; no two the same array")
# An assumption that a proof states in other words since a commit, and what it said before. The checker has kept one
# class loader for each of the two deployments it compares since then (lib/src/bmc/runtime.rs, CLASS_PATH_ASSUMPTION).
# For one class path that is what the sentence said before, and a comparison assumes less than before.
ONE_LOADER = ("the classes of the check's class path are loaded by one class loader, which finds the classes of that class path and of the JDK "
              "and no other: a class neither has is not found (Class.forName throws ClassNotFoundException)")
REWORDED = {"within each original deployment " + ONE_LOADER: {"then": ONE_LOADER, "since": "eb98793d52"}}
SOLVER, BITWUZLA = "JVMCONTRACT_SOLVER", "JVMCONTRACT_BITWUZLA"  # lib/src/bmc/sat.rs and bitwuzla.rs
OUTSIDE = "older-answers-outside-receipts"
STORED, SELECTORS = "stored", "selectors"  # the two kinds of that batch, and their folders under results/
STATEMENTS, EXPERIMENTS = "older-experiment-statements", "experiments"
# What a job reads besides the tools it requires: the readiness operation that names it, the variables that go with it,
# and under `fetch` the rows that can't run on it, each with what `ready` said of it.
INPUTS = "inputs.json"
SINGLE = "single"  # where inputs.json would list a job of its own that can't run on the inputs
JARS = "jars"  # the command of a job's own first step that asks nothing of the checker
LISTED = []    # not empty while `ready ... --listed` tries the rows that inputs.json lists under `fetch` as well
MARK = "again.py ready: a stand-in for the checker, nothing was asked"
STAND_IN = f"""#!/usr/bin/env python3
import glob, json, os, sys
home = os.environ.get("JAVA_HOME") or ""
bitwuzla = os.environ.get("{BITWUZLA}") or os.path.expanduser("~/tools/bitwuzla/current")
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "calls"), "a") as calls:  # the runtime hands down few variables
    calls.write(json.dumps({{"argv": sys.argv[1:], "cwd": os.getcwd(), "javaHome": home, "java": os.path.isfile(os.path.join(home, "bin/java")),
                            "solver": os.environ.get("{SOLVER}"),
                            "bitwuzla": bool(glob.glob(os.path.join(bitwuzla, "**", "libbitwuzla.so*"), recursive=True))}}) + "\\n")
print("{MARK}", file=sys.stderr)
sys.exit(97)
"""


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


def searched(check: dict) -> dict:
    return {k: check.get(k) for k in ("target", "verdict", "proof", "search")}


def searches(said) -> list[dict]:
    """Every check in what a command printed, however deep, with what it says of its search: a row a check. Nothing
    below a check is another one: a pair of versions repeats its own search under `pair`."""
    if isinstance(said, list):
        return [row for item in said for row in searches(item)]
    if not isinstance(said, dict):
        return []
    if isinstance(said.get("search"), dict):
        return [searched(said)]
    return [row for value in said.values() for row in searches(value)]


def counted(rows: list[dict]) -> list[dict] | None:
    """The rows, if every check counted what its own engine did (`search.native`). None otherwise, and for no check at
    all, because then nobody can say which rule decided it."""
    return rows if rows and all(isinstance(r["search"], dict) and isinstance(r["search"].get("native"), dict) and r["search"]["native"]
                                for r in rows) else None


def statistics(attempt: Path) -> list[dict] | None:
    """What the checker said of its own search in one attempt of a task, with the checker's identity."""
    try:
        said = json.loads((attempt / "records/verifier.json").read_text())
        records = [said["record"]] if "record" in said else said["records"]
        # A row an observation: one that says nothing of its search leaves the task without statistics, whatever the others say.
        return counted([{**searched(o), "checker": {k: (r.get("identities") or {}).get(k) for k in ("jvmcontract", "commit", "libTree")}}
                        for r in records for o in r["observations"]])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def solvers(attempt: Path) -> list[str | None]:
    """The solver settings an attempt of a task ran with: JVMCONTRACT_SOLVER in the environment that its record of the
    checker names for each check. None is the checker's own choice. An attempt without that record names nothing."""
    try:
        said = json.loads((attempt / "records/verifier.json").read_text())
        records = [said["record"]] if "record" in said else said["records"]
        return list(dict.fromkeys(((r.get("identities") or {}).get("environment") or {}).get(SOLVER) or None for r in records))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def taken(attempt: Path) -> dict[str, dict]:
    """The revisions of an attempt whose commit a local mirror gave, as its record of the checker keeps them
    (scope.revisions.REVISION.checkout: `fetchedFrom` and `mirror`, which names the project). Empty when every
    commit came from its repository."""
    try:
        said = json.loads((attempt / "records/verifier.json").read_text())
        records = [said["record"]] if "record" in said else said["records"]
        return {name: revision["checkout"] for r in records
                for name, revision in (((r.get("identities") or {}).get("scope") or {}).get("revisions") or {}).items() if revision.get("checkout")}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def environment(solver: str | None) -> dict[str, str]:
    """What build.py runs in for tasks of one solver setting. build.py passes both variables on to the checker. A
    setting this process happens to have is none of a task whose stored answer came from the checker's own choice."""
    env = {k: v for k, v in os.environ.items() if k != SOLVER}
    if solver:
        env[SOLVER] = solver
    if solver and solver.startswith("bitwuzla"):
        if not env.get(BITWUZLA):  # also when it is set and empty, which names no library
            env[BITWUZLA] = str(Path.home() / "tools/bitwuzla/current")
        if not Path(env[BITWUZLA]).exists():
            print(f"{SOLVER}={solver}: no Bitwuzla at {env[BITWUZLA]}. Its tasks will give no verdict. Set {BITWUZLA}.", file=sys.stderr)
    else:
        env.pop(BITWUZLA, None)  # so that a record of another solver names no library it never loaded
    return env


def logged(number: str, since: float) -> list[dict] | None:
    """The same for an example of the older layout. build.py leaves out of its record every count that is a list (the
    cycles of a timestamp, for one), so this reads what each command printed, which a queue job keeps in the attempt's
    logs ($VERIFY_WORKDIR/.build-py). Outside a job nothing is kept."""
    work = os.environ.get("VERIFY_WORKDIR")
    rows = []
    for log in sorted(Path(work).glob(f".build-py/*/attempts/{number}/attempt-*/logs/*.stdout")) if work else []:
        try:
            rows += searches(json.loads(log.read_text())) if log.stat().st_mtime >= since else []
        except (OSError, ValueError):
            pass  # a command that printed no JSON
    return counted(rows)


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


def stored() -> dict[str, dict]:
    """{example folder: {"limit": the checker's seconds, "tasks": {task: its stored receipt}}} for decided answers of an
    older checker that are kept outside receipts/, from stored.json. A task that a batch of receipts asks is left out."""
    asked, rows = old(), {}
    for example, row in json.loads((HERE / f"{STORED}.json").read_text()).items():
        tasks = {t: ROOT / path for t, path in row["tasks"].items() if t not in asked.get(example, {})}
        for task, path in tasks.items():
            receipt = json.loads(path.read_text()) if path.is_file() else {}
            if (receipt.get("conclusion") or {}).get("status") not in DECIDED or fixed((receipt["attempt"].get("pipeline") or {}).get("sourceCommit")):
                raise SystemExit(f"{STORED}.json, {example}, task {task}: {path.relative_to(ROOT)} is no decided answer of an older checker")
        if tasks:
            rows[example] = {"limit": row.get("limit"), "tasks": tasks}
    return rows


def old_selectors() -> dict[str, dict[str, Path]]:
    """{example folder: {task: its newest decided result of the selector tool}} where no checker with both fixes decided
    the task that way and no batch of receipts asks it."""
    asked, found = old(), collections.defaultdict(list)
    # The tool writes under records/native-selectors. A campaign's stage can keep its run one folder deeper (363).
    paths = [p for under in ("native-selectors", "*/selectors") for p in ROOT.glob(f"examples/[0-9]*/records/{under}/*/*/tasks/*/result.json")]
    for path in sorted(paths, key=lambda p: p.parents[2].name):  # by the run's name, which starts with its time
        record = json.loads(path.read_text())
        if record.get("schema") == "native-selector-proof/v1" and record.get("status") in DECIDED:
            found[path.relative_to(ROOT).parts[1], path.parent.name].append((path, fixed((record.get("checker") or {}).get("commit"))))
    rows = collections.defaultdict(dict)
    for (example, task), results in sorted(found.items()):
        if task not in asked.get(example, {}) and not any(later for _, later in results):
            rows[example][task] = results[-1][0]
    return dict(rows)


def answer(record: dict) -> dict:
    """What an example of the older layout asked and what the checker said, in one shape for both stored formats."""
    flat = result_format.view(record)
    # The second format stores the conclusion itself. The view would build the obligations again from their evidence.
    said = record.get("conclusion") or {"status": result_format.CONCLUSION.get(flat["verdict"]), "obligations": result_format.obligations(flat),
                                        "vacuous": (flat.get("coverage") or {}).get("vacuous")}
    proofs = [flat.get("proof"), *(p.get("proof") for p in flat.get("properties") or [])]
    domain = flat.get("domain") or ""
    joint = flat.get("joint") or {}
    for words in SAID_SINCE:
        domain = domain.replace(words, "")
    return {"before": flat["before"], "after": flat["after"], "domain": domain,
            # The oldest records don't name an engine, only the checker in the words of the proof.
            "engine": (flat.get("attempt") or {}).get("engine") or ("native" if any("jvmcontract's own checker" in (p or "") for p in proofs) else None),
            "status": said["status"], "vacuous": bool(said["vacuous"]),
            "obligations": sorted(({k: o[k] for k in ("kind", "name", "statement", "status")} for o in said["obligations"]),
                                  key=lambda o: json.dumps(o, sort_keys=True)),
            # A joint run checks more than the example's subject, and a helper can be proved on its own. Of a joint run's
            # obligations and of the decisions that narrow it only the counts are stored.
            "parts": [{k: p[k] for k in ("kind", "subject", "symbol", "verdict")} for p in joint.get("parts") or []],
            "counts": {k: joint.get(k) for k in ("obligations", "decisions")},
            "helpers": [{k: h[k] for k in ("callee", "shared")} for h in flat.get("helpers") or []]}


def compare_layout(before: dict, after: dict | None) -> dict:
    """The line of an example of the older layout. A record with a claim ID is also held to it: the ID covers the
    statement, its scope, the patch and the sources."""
    def line(record):
        attempt = record.get("attempt") or {}
        return {**answer(record), "domain": result_format.view(record).get("domain"), "claim": (record.get("claim") or {}).get("id"),
                "attempt": attempt.get("id"), "checker": (attempt.get("tools") or {}).get("jvmcontract")}
    row = {"before": line(before), "after": after and line(after)}
    same = bool(after) and answer(before) == answer(after) and row["before"]["claim"] in (None, row["after"]["claim"])
    return {**row, "same": same}


def old_layout() -> dict[str, dict]:
    """{example folder: its record} where the tool's own checker decided an example of the older layout, without both
    fixes. The oldest records name no commit. They are from 4 November."""
    rows = {}
    for path in sorted(ROOT.glob("examples/[0-9]*/result.json")):
        record = json.loads(path.read_text())
        said = answer(record)
        if (said["engine"] == "native" and said["status"] in DECIDED
                and not fixed(((record.get("attempt") or {}).get("pipeline") or {}).get("sourceCommit"))):
            rows[path.parent.name] = record
    return rows


def report(folder: Path, build: subprocess.CompletedProcess, rows: dict[str, dict], to: Path | None = None) -> int:
    changed = [t for t, r in rows.items() if not r["same"]]
    # An effect or joint run of the older layout has no such key: the checker prints no statistics for it.
    blind = [t for t, r in rows.items() if r["after"] and "statistics" in r and not r["statistics"]]
    # Only an experiment's outputs are held to the assumptions their proofs state (compare_assumptions).
    assumes = {t: r["assumptions"] for t, r in rows.items() if r.get("assumptions")}
    other = [t for t, a in assumes.items() if a["differ"]]
    reworded = [t for t, a in assumes.items() if a["reworded"]]
    said = {"example": folder.name, "buildExit": build.returncode, "tasks": rows, "changed": changed, "withoutStatistics": blind}
    if assumes:
        said |= {"otherAssumptions": other, "rewordedAssumptions": reworded}
    ((to or HERE / "results") / f"{folder.name[:3]}.json").write_text(json.dumps(said, indent=1) + "\n")
    print(f"{folder.name}: {len(rows) - len(changed)} of {len(rows)} verdicts are the same" + (f"; changed or missing: {', '.join(changed)}" if changed else "")
          + (f"; decided without statistics of the checker: {', '.join(blind)}" if blind else ""))
    if other:
        print(f"{folder.name}: proved under other assumptions than the stored ones: {', '.join(other)}")
    if reworded:
        since = sorted({w["since"] for t in reworded for w in assumes[t]["reworded"]})
        print(f"{folder.name}: {len(reworded)} of {len(assumes)} outputs state an assumption in the words it has since {', '.join(since)}, "
              f"which is no difference: {', '.join(reworded)}")
    if build.returncode:
        print(f"build.py exited {build.returncode}", file=sys.stderr)
    return int(bool(changed or blind or other or build.returncode))


def run_layout(number: str) -> int:
    from build import EVIDENCE

    folder = next(ROOT.glob(f"examples/{number}-*"))

    def written() -> dict[Path, bytes]:
        """What build.py writes: the example's record, evidence and page, and the index of all examples."""
        files = [folder.parent / name for name in ("README.md", "index.json", "gap-inventory.md")]
        files += [f for f in folder.iterdir() if f.name in ("README.md", "result.json") or EVIDENCE.match(f.name)]
        return {f: f.read_bytes() for f in files if f.is_file()}

    kept = written()
    began = time.time() - 2  # a file system can keep times coarsely
    before = json.loads(kept[folder / "result.json"])
    out = HERE / "results" / LAYOUT / folder.name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    try:
        build = subprocess.run([sys.executable, "examples/tools/build.py", number], cwd=ROOT, env=environment(None), stdout=subprocess.PIPE, text=True)
        print(build.stdout, flush=True)
        after = json.loads((folder / "result.json").read_text())
        if (after.get("attempt") or {}).get("id") in (None, (before.get("attempt") or {}).get("id")):
            after = None  # a build that stops early leaves the stored record
        else:
            for name in ("result.json", *(a["path"] for a in after["bundle"]["artifacts"])):
                shutil.copyfile(folder / name, out / name)
    finally:
        now = written()
        for f in now.keys() - kept.keys():
            f.unlink()
        for f, content in kept.items():
            if now.get(f) != content:
                f.write_bytes(content)
    row = compare_layout(before, after)
    # After the comparison, as for a task. An effect or joint run has no statistics to keep: its commands print none,
    # and its record names no search, neither its own nor one of a property.
    flat = result_format.view(after) if after else {}
    if after and ((found := logged(number, began)) or flat.get("search") or any(q.get("search") for q in flat.get("properties") or [])):
        row["statistics"] = found
    return report(folder, build, {LAYOUT: row})


def run(number: str, tasks: list[str], seconds: str | None, kept: dict[str, Path] | None = None) -> int:
    """KEPT names the stored receipt of each task, for answers kept outside receipts/. build.py writes the new one
    under receipts/ either way."""
    folder = next(ROOT.glob(f"examples/{number}-*"))
    before = {t: receipts(folder / "receipts" / t) for t in tasks}
    then, asked = {}, {}
    for task, found in before.items():
        then[task] = json.loads(kept[task].read_text()) if kept else newest(found)
        attempt = kept[task].parent if kept else then[task] and folder / "receipts" / task / next(k for k, v in found.items() if v is then[task])
        named = solvers(attempt) if attempt else []
        if len(named) > 1:
            raise SystemExit(f"{folder.name}, task {task}: the stored answer names more than one solver setting ({named}), so it can't be asked as it was")
        asked[task] = named[0] if named else None
    out = HERE / "results" / STORED if kept else HERE / "results"
    out.mkdir(parents=True, exist_ok=True)
    builds = []
    for solver in dict.fromkeys(asked.values()):  # a build for each setting, in the order of the tasks
        builds.append(subprocess.run([sys.executable, "examples/tools/build.py", number, "--tasks", ",".join(t for t in tasks if asked[t] == solver),
                                      *(["--checker-seconds", seconds] if seconds else [])], cwd=ROOT, env=environment(solver), stdout=subprocess.PIPE, text=True))
        print(builds[-1].stdout, flush=True)
    said = "".join(b.stdout for b in builds)
    build = subprocess.CompletedProcess([], next((b.returncode for b in builds if b.returncode), 0), stdout=said)
    rows = {}
    for task in tasks:
        here = folder / "receipts" / task
        new = {k: v for k, v in receipts(here).items() if k not in before[task]}
        now = newest(new)
        attempt = now and here / next(k for k, v in new.items() if v is now)
        rows[task] = compare(then[task], now)
        named = (solvers(attempt) or [None]) if now else []
        rows[task]["solver"] = {"before": asked[task], "after": named[0] if len(named) == 1 else named or None}
        if now and named != [asked[task]]:
            rows[task]["same"] = False  # the same verdict from another solver is another answer than the stored one
        # After the comparison, which they are no part of: the counts differ from run to run.
        rows[task]["statistics"] = now and statistics(attempt)
        # Where a revision's bytes came from, when a local mirror gave its commit: a job's work folder is thrown away, so
        # the report keeps it on the line. No part of the comparison, and no key at all for a commit from its repository.
        if now and (held := taken(attempt)):
            rows[task]["mirrors"] = held
        if not rows[task]["same"]:
            rows[task]["said"] = [line for line in said.splitlines() if f"task {task}" in line and "running" not in line]
            for attempt in new:
                shutil.copytree(here / attempt, out / "changed" / folder.name / task / attempt)
    return report(folder, build, rows, out)


def selected(result: dict) -> dict:
    """What a result of the selector tool asked and said, without what differs from run to run."""
    identity = result["identity"]
    return {"claimKey": identity["sourceClaim"], "revisions": identity["revisions"], "expected": identity.get("expected"),
            **{k: result.get(k) for k in ("entry", "guard", "parameter", "assertion", "bounds", "envelope", "admitted", "status")}}


def compare_selectors(before: dict, after: dict | None) -> dict:
    """One task's line for the selector tool. A proved task has every admitted value proved. A refuted one stops at
    its first counterexample, so only the cases both results have are held against each other."""
    def line(result):
        return {**selected(result), "admitted": len(result["admitted"]), "checked": len(result["checked"]),
                "inputsKey": result["identity"].get("inputsKey"), "checker": result.get("checker")}
    row = {"before": line(before), "after": after and {**line(after), "seconds": after.get("wallSeconds")}}
    if after is None:
        return {**row, "same": False}
    then, now = ({c["selector"]: c["status"] for c in r["checked"]} for r in (before, after))
    differing = sorted(s for s in then.keys() & now.keys() if then[s] != now[s])
    whole = after["status"] != "established" or (set(now) == set(after["admitted"]) and set(now.values()) == {"established"})
    return {**row, "cases": differing, "same": selected(before) == selected(after) and not differing and whole}


def case_statistics(result: dict, run: Path) -> dict | None:
    """Where the cases of a new selector result are kept, if every one of them left the checker's statistics. They stay
    as the tool wrote them, one output a case in the run's pack: 6,684 cases in all, a few hundred KB packed."""
    from targets import case_pack

    for case in result["checked"]:
        try:
            printed = json.loads(case_pack.read(run, case["raw"]))
        except Exception:  # the pack's reader refuses a missing or unreadable case with an error of its own
            return None
        if counted(searches(printed)) is None:
            return None
    return {"cases": len(result["checked"]), "kept": str(run.relative_to(HERE))} if result["checked"] else None


def run_selectors(number: str, seconds: str | None) -> int:
    folder = next(ROOT.glob(f"examples/{number}-*"), None)
    before = {task: json.loads(path.read_text()) for task, path in (old_selectors().get(folder.name) or {}).items()} if folder else {}
    if not before:
        raise SystemExit(f"{number}: no task that only the selector tool of an older checker decided")

    def runs() -> set[Path]:
        return {p for p in folder.glob("records/native-selectors/*/*") if p.is_dir()}

    kept, builds, after = runs(), [], {}
    out = HERE / "results" / SELECTORS
    shutil.rmtree(out / folder.name, ignore_errors=True)
    (out / folder.name).mkdir(parents=True)
    # The tool takes the tasks of one revision, and one limit of cases for all of them. A task whose guard admits
    # more values than the tool's own limit was asked with a higher one (341), and without it the tool refuses.
    calls = dict.fromkeys((r["revision"], r.get("maxCases")) for r in before.values())
    own = folder / "records/native-selectors"
    absent = [d for d in (own, *(own / revision for revision, _ in calls)) if not d.exists()]
    try:
        for revision, limit in calls:
            tasks = [t for t, r in before.items() if (r["revision"], r.get("maxCases")) == (revision, limit)]
            builds.append(subprocess.run([sys.executable, "examples/tools/build.py", number, "--native-selectors", ",".join(tasks),
                                          *(["--max-cases", str(limit)] if limit else []), *(["--checker-seconds", seconds] if seconds else [])],
                                         cwd=ROOT, env=environment(None), stdout=subprocess.PIPE, text=True))
            print(builds[-1].stdout, flush=True)
    finally:
        for new in sorted(runs() - kept):  # out of the example, so that a second run compares with the stored results too
            run = out / folder.name / new.parent.name / new.name
            run.parent.mkdir(exist_ok=True)
            shutil.move(new, run)
            for result in run.glob("tasks/*/result.json"):
                after[result.parent.name] = (json.loads(result.read_text()), run)
        for made in reversed(absent):  # a stage keeps 363's stored runs elsewhere: the tool's own folder was not there
            if made.is_dir() and not any(made.iterdir()):
                made.rmdir()
    rows = {}
    for task, then in before.items():
        now, run = after.get(task, (None, None))
        rows[task] = compare_selectors(then, now)
        if now:
            rows[task]["statistics"] = case_statistics(now, run)
    build = subprocess.CompletedProcess([], next((b.returncode for b in builds if b.returncode), 0), stdout="".join(b.stdout for b in builds))
    return report(folder, build, rows, out)


def printed(data: bytes) -> list[dict] | None:
    """What the checker printed for one question, if DATA is that: a list of checks, each with a target and a verdict."""
    try:
        said = json.loads(data)
    except ValueError:
        return None
    return said if isinstance(said, list) and said and all(isinstance(c, dict) and "target" in c and "verdict" in c for c in said) else None


def outputs(where: Path) -> dict[str, list[dict]]:
    """{file: what the checker printed into it} for one file, or for every file below a folder and in its packs."""
    if where.is_file():
        return {where.name: said} if (said := printed(where.read_bytes())) else {}
    found = {}
    for path in sorted(p for p in where.rglob("*") if p.is_file()):
        name = str(path.relative_to(where))
        if path.name.endswith(".tar.gz"):
            with tarfile.open(path) as pack:
                for member in pack.getmembers():
                    if member.isfile() and (said := printed(pack.extractfile(member).read())):
                        found[f"{name}:{member.name}"] = said
        elif said := printed(path.read_bytes()):
            found[name] = said
    return found


def assumed(check: dict) -> list[dict] | None:
    """The assumptions a proof states: their kind, their basis and their words. An ID can also name what one run
    observed, so it is left out. None for an output that states none, as a checker of before 22 November did."""
    said = (check.get("stated") or {}).get("assumptions")
    return None if said is None else [{k: a.get(k) for k in ("kind", "basis", "text")} for a in said]


def compare_assumptions(before: list[dict], after: list[dict]) -> dict:
    """What the proofs of a new output assume, held against the stored ones, check by check. A sentence that is known
    to say the same in other words (REWORDED) is named under `reworded` and is no difference. Anything else is one
    under `differ`: the same verdict under another assumption is another answer. The assumptions of a proof hold
    together, so their order says nothing, and the checker sorts some of them by their words: each is counted, as
    often as it is stated."""
    def without(some: list[dict], others: list[dict]) -> list[dict]:
        left, rest = [], list(others)
        for one in some:
            rest.remove(one) if one in rest else left.append(one)
        return left

    reworded, differ = [], []
    for index, (then, now) in enumerate(zip(before, after)):
        old, new = assumed(then), assumed(now)
        if old is None:  # nothing stored to hold the new one against
            continue
        # Only a sentence that the stored proof doesn't state as it is counts as the known other wording of one.
        known = [a for a in without(new or [], old) if a["text"] in REWORDED]
        as_then = without(new or [], known) + [{**a, "text": REWORDED[a["text"]]["then"]} for a in known]
        missing, more = without(old, as_then), without(as_then, old)
        if new is None or missing or more:
            differ.append({"check": index, "then": missing, "now": "none stated" if new is None else more})
        else:
            reworded += [{"check": index, "since": REWORDED[a["text"]]["since"], "now": a["text"]} for a in known]
    return {"same": not reworded and not differ, "reworded": reworded, "differ": differ}


def compare_outputs(before: list[dict], after: list[dict] | None) -> dict:
    """One stored output against the new one of the same name: what each check asked and said, and beside that what
    its proof assumes."""
    def stated(checks):
        return [{k: c.get(k) for k in ("target", "domain", "assume", "assert", "verdict")} for c in checks]

    row = {"before": stated(before), "after": after and stated(after)}
    row["same"] = bool(after) and row["before"] == row["after"]
    if after and len(before) == len(after):
        row["assumptions"] = compare_assumptions(before, after)
    return row


def command(run: list[str], new: Path) -> list[str]:
    """An experiment's command for this run. {output} is the folder for its new files. {jdk21} and {checker} are
    what a script of November took as arguments where the later ones ask the runtime and the job themselves."""
    named = {"{output}": lambda: str(new)}
    if any("{jdk21}" in a for a in run):
        from targets import runtime_jdk

        if not (home := runtime_jdk.home("21")):
            raise SystemExit("no JDK 21 for the experiment")
        named["{jdk21}"] = lambda: home
    if any("{checker}" in a for a in run):
        if not os.environ.get("JVMCONTRACT"):
            raise SystemExit("JVMCONTRACT names no checker: a job with `requires jvmcontract` sets it")
        named["{checker}"] = lambda: os.environ["JVMCONTRACT"]
    said = [sys.executable if a == "python3" else a for a in run]
    for name, value in named.items():
        said = [a.replace(name, value()) for a in said]
    return said


def experiments() -> dict[str, dict]:
    return json.loads((HERE / f"{EXPERIMENTS}.json").read_text())


def asked(experiment: dict) -> dict[str, list[dict]]:
    """The stored outputs of an experiment that a run of today asks again."""
    return {file: said for file, said in outputs(ROOT / experiment["stored"]).items()
            if not any(fnmatch.fnmatch(file, pattern) for pattern in experiment.get("without", []))}


@contextlib.contextmanager
def stopped_as_exit():
    """While this is open, a stop from outside (SIGTERM, as a time limit sends it) ends the program as an exit does, so
    that what a run has moved aside is put back on the way out. A kill that can't be caught leaves it to the next run."""
    def stop(number, frame):
        raise SystemExit(128 + number)

    try:
        earlier = signal.signal(signal.SIGTERM, stop)
    except ValueError:  # not the main thread: only that one may take a signal
        yield
        return
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, earlier)


def run_experiments(number: str) -> int:
    example = next((e for e in experiments() if e.startswith(number + "-")), None)
    if example is None:
        raise SystemExit(f"{number}: {EXPERIMENTS}.json names no experiment of this example")
    folder, out = ROOT / "examples" / example, HERE / "results" / EXPERIMENTS
    table = experiments()[example]["experiments"]

    def aside(name: str) -> Path:
        return out / example / f"{name}.stored"

    for name, experiment in table.items():
        if aside(name).exists():  # a run that was killed left the stored outputs aside, and maybe new ones in their place
            shutil.rmtree(ROOT / experiment["stored"], ignore_errors=True)
            shutil.move(aside(name), ROOT / experiment["stored"])
    shutil.rmtree(out / example, ignore_errors=True)
    (out / example).mkdir(parents=True)
    before, runs = {}, []
    # A script can read what the one before it has just written (370: the witness is held to the measurement that the
    # script of the lines writes). So the new files of each stay where the stored ones were until every script of the
    # example has run. Only then they go to the results and the stored ones come back, whatever ended the run.
    try:
        with stopped_as_exit():
            for name, experiment in table.items():
                stored, new = ROOT / experiment["stored"], out / example / name
                before[name], argv = asked(experiment), command(experiment["run"], new)
                if any("{output}" in a for a in experiment["run"]):
                    new.mkdir()
                else:  # the script writes where the stored outputs are
                    shutil.move(stored, aside(name))
                runs.append(subprocess.run(argv, cwd=ROOT, env=environment(experiment.get("solver")), stdout=subprocess.PIPE, text=True))
                print(runs[-1].stdout, flush=True)
    finally:
        failed = []
        for name, experiment in table.items():  # whatever is aside goes back, also if the run ended right after the move
            stored = ROOT / experiment["stored"]
            try:
                if aside(name).exists():
                    if stored.exists():
                        shutil.move(stored, out / example / name)
                    shutil.move(aside(name), stored)
            except OSError as error:  # the other experiments still get theirs back
                failed.append(error)
        if failed:
            raise failed[0]
    rows = {}
    for name, said_before in before.items():
        new = out / example / name
        after = outputs(new) if new.exists() else {}
        for file, said in said_before.items():
            now = after.get(file)
            rows[f"{name}/{file}"] = row = compare_outputs(said, now)
            if now and any(c["verdict"] in ("verified", "violation") for c in now):
                row["statistics"] = {"kept": str(new.relative_to(HERE))} if counted(searches(now)) else None
    build = subprocess.CompletedProcess([], next((r.returncode for r in runs if r.returncode), 0), stdout="".join(r.stdout for r in runs))
    return report(folder, build, rows, out)


def inputs() -> dict:
    return json.loads((HERE / INPUTS).read_text())


def inputs_key(operation: dict) -> str:
    """The key the queue knows the operation by: its request is verification/readiness/KEY.json."""
    sys.path.insert(0, str(HERE.parents[2] / "jobs"))
    import readiness
    return readiness.key(operation)


def declared(batch: str, row: str) -> dict:
    """What the job of a released row says besides its tools, as top-level keys of the job: the readiness it needs,
    no network (a job that needs a readiness has none), and the variables that go with the inputs. Nothing for a
    row that can't run on them (`fetch` in inputs.json): its job stays as it was written before."""
    said = inputs()
    if row in (said["fetch"].get(batch) or {}) and not LISTED:
        return {}
    # A row whose preparation takes a pinned commit names a second readiness, the folder of local git mirrors, and the
    # variable that makes the example tools take the commit there and nowhere else (examples/tools/targets/
    # runtime_upstream.py, `mirror`). Every other row's job stays, to the byte, what it was before there were such rows.
    held = said.get("mirrors") or {}
    more = [held] if row in ((held.get("rows") or {}).get(batch) or {}) else []
    # Whole values, as the runner hands them down: a path of the home is written out. PATH stays the runner's own:
    # it is where a script finds the job's checker, and where `javac` is the JDK that the operation reads at `current`.
    variables = {k: str(Path(v).expanduser()) for part in (said, *more) for k, v in part["variables"].items()}
    return {"needs": [{"readiness": inputs_key(part["operation"])} for part in (said, *more)], "environment": {"network": "none", "variables": variables}}


def pinned(document: dict, revision: str | None, rows: list[str] | dict[str, str] | None, queued: bool = True) -> dict:
    """The batch with REVISION as the source of ROWS, or of every row. A job can't have a revision and the condition
    `afterBriefs`, so a row with the revision loses the condition. A row of another portion stays as it was QUEUED, or
    is left out of a batch that never was. A row with the revision also declares its inputs (`declared`).

    ROWS may give each row its own revision ({row: revision}): a row released earlier keeps the revision its job has,
    so the job is the same work and is not written again when later rows need a later revision."""
    if not revision:
        return document
    at = rows if isinstance(rows, dict) else {row: revision for row in rows or []}
    for one in {revision, *at.values()}:
        if not re.fullmatch("[0-9a-f]{40}", one):
            raise SystemExit(f"{one}: a revision is the 40 characters of a commit, as `git rev-parse` gives them")
    known = [r["row"] for r in document["rows"]]
    if unknown := sorted(set(rows or []) - set(known)):
        raise SystemExit(f"no such row in {document['batch']}: {', '.join(unknown)}")
    template = document["template"]
    without = {k: v for k, v in template["links"].items() if k != "afterBriefs"}
    if rows is None:
        each = [{**row, "override": {**row.get("override", {}), **more}} if (more := declared(document["batch"], row["row"])) else row
                for row in document["rows"]]
        return {**document, "template": {**template, "links": without, "source": {"revision": revision}}, "rows": each}
    out = []
    for row in document["rows"]:
        if row["row"] in rows:
            # A row's override is taken as it is written, so the row's name is filled in here.
            links = {k: [v.replace("{row}", row["row"]) for v in values] for k, values in without.items()}
            out.append({**row, "override": {**row.get("override", {}), "links": links, "source": {"revision": at[row["row"]]},
                                            **declared(document["batch"], row["row"])}})
        elif queued:
            out.append(row)
    return {**document, "rows": out}


def manifest(created: str, revision: str | None = None, portion: list[str] | None = None) -> dict:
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
    return pinned({"schema": "itl-job-batch/v1", "batch": "older-example-proofs", "title": "Older example proofs on today's checker", "created": created,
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
            "rows": rows}, revision, portion)


def beside(created: str, revision: str | None = None, portion: list[str] | None = None) -> dict:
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
    document = pinned({"schema": "itl-job-batch/v1", "batch": BESIDE, "title": "Older answers beside the route on today's checker", "created": created,
            "submitted": {"by": "the clean-up of the findings list"},
            "template": {
                "title": "Decide the answers of {example} beside the route again",
                "description": "VF-055: the checker had two faults until 2026-11-23 that could prove a false claim. This runs the steps of job {job} "
                               "once more with the current checker. Its answers count for {example} and came from an older one.",
                "purpose": "verify", "workload": "verification",
                "priority": -1, "labels": {"capability": ["jvmcontract:prove"]},
                "links": {"findings": ["VF-055"], "afterBriefs": AFTER_BRIEFS}, "expected": "every step exits 0: each verdict is the one the task expects",
                "steps": [], "stopOnFailure": False},
            "rows": list(rows.values())}, revision, portion)
    # A script beside the route downloads its pinned JARs unless a folder has them by name (--jars). A job on declared
    # inputs has no network, so its first step lays them there from the cache, and each script checks their hashes as before.
    where, out = HERE.relative_to(HERE.parents[2]), []
    for row in document["rows"]:
        said = row.get("override") or {}
        # Only an example that pins JARs has scripts that take a folder of them: 307 compiles a slice of a commit instead.
        pins = json.loads((ROOT / "examples" / row["vars"]["example"] / "target.json").read_text())["preparation"].get("artifacts")
        if said.get("needs") and pins:
            folder = f"verification/.work-{row['row'][:3]}/{BESIDE}/jars"
            first = {"name": "the pinned JARs, from the cache", "run": f"python3 {where}/again.py {JARS} {row['row'][:3]} {folder}", "cwd": "."}
            row = {**row, "override": {**said, "steps": [first, *({**step, "run": f"{step['run']} --jars {folder}"} for step in said["steps"])]}}
        elif len(said.get("needs") or []) > 1:
            # A row that takes commits from a local mirror: its script prepares each revision of the task's pair through
            # the route, and the preparation record says where the commit came from. The job keeps those records.
            row = {**row, "override": {**said, "outputs": [*said.get("outputs", []), *prepared(row["vars"]["example"], said["steps"])]}}
        out.append(row)
    return {**document, "rows": out}


def prepared(example: str, steps: list[dict]) -> list[str]:
    """The preparation records that a script beside the route writes for the tasks its steps name
    (`prove.py TASK ... --work FOLDER`): FOLDER/TASK/prepare/REVISION/prepared.json for both revisions of the task's pair."""
    target = json.loads((ROOT / "examples" / example / "target.json").read_text())
    pairs = {p["name"]: p for p in target["history"].get("pairs") or []}
    out = []
    for step in steps:
        found = re.search(r"prove\.py (\S+) .*--work (\S+)", step["run"])
        task = found and next((t for t in target["tasks"] if t["id"] == found[1]), None)
        pair = task and pairs.get(task.get("pair"))
        out += [f"{found[2]}/{found[1]}/prepare/{pair[side]}/prepared.json" for side in ("before", "after")] if pair else []
    return out


def jars(number: str, to: Path) -> int:
    """The JARs that an example's target.json pins, in one folder by their file names: each from the example tools' cache
    by its SHA-256, which the cache checks again. Exit 1 if the cache lacks one. Nothing is fetched."""
    sys.path.insert(0, str(HERE.parents[2] / "examples/tools"))
    from targets import runtime_maven
    folder = next(ROOT.glob(f"examples/{number}-*"))
    cache, missing = runtime_maven.Cache(), []
    to.mkdir(parents=True, exist_ok=True)
    for artifact in json.loads((folder / "target.json").read_text())["preparation"]["artifacts"]:
        name = artifact["url"].rsplit("/", 1)[1]
        hit, note = cache.restore(artifact["sha256"], to / name)
        print(f"{name} sha256 {artifact['sha256']}: {note}")
        if not hit:
            missing.append(name)
    if missing:
        print(f"{folder.name}: not in the cache at {cache.root}: {', '.join(missing)}", file=sys.stderr)
    return int(bool(missing))


def layout(created: str, revision: str | None = None, portion: list[str] | None = None) -> dict:
    """A job an example. All of them together took the checker less than a minute in November."""
    where = HERE.relative_to(ROOT)
    return pinned({"schema": "itl-job-batch/v1", "batch": "older-layout-answers", "title": "Older answers of the first example layout on today's checker",
            "created": created, "submitted": {"by": "the recheck of older proofs"},
            "template": {
                "title": "Decide example {row} again",
                "description": "VF-055: the checker had two faults until 2026-11-23 that could prove a false claim. This runs {example}, which only "
                               "an older checker has decided, with the current one. The stored answer is: {status}.",
                "purpose": "verify", "workload": "verification",
                "priority": -1, "labels": {"capability": ["jvmcontract:prove"]},
                "links": {"findings": ["VF-055"], "examples": ["{row}"], "afterBriefs": LAYOUT_AFTER},
                "expected": "the question, the verdict and every part of the answer are the same as in the stored record, and the script exits 0",
                "requires": REQUIRES, "resources": {"cpus": 2.0, "memory": "3G", "duration": "4m", "timeout": "20m"},
                "steps": [{"name": "run and compare", "run": f"python3 {where}/again.py run {{row}}"}],
                "outputs": [f"{where}/results/{{row}}.json", {"path": f"{where}/results/{LAYOUT}/{{example}}", "required": False}]},
            "rows": [{"row": example[:3], "vars": {"example": example, "status": answer(record)["status"]}} for example, record in old_layout().items()]},
                  revision, portion, queued=False)


def outside(created: str, revision: str | None = None, portion: list[str] | None = None) -> dict:
    """A job an example, for the task answers that are kept outside receipts/. The tool's own limit of 90 seconds a case
    is what most stored selector results had (354 and 359 had 30), and two CPUs and 3 GB are what their jobs had at most."""
    where = HERE.relative_to(ROOT)
    rows = []

    def row(example: str, kind: str, count: int, limit: int | None, spent: float, outputs: list) -> dict:
        minutes = 5 + round(2 * spent / 60)
        builds = "upstream-build" in (ROOT / "examples" / example / "target.json").read_text()
        return {"row": example[:3], "vars": {"example": example, "kind": kind, "count": str(count), "limit": f" {limit}" if limit else ""},
                "override": {"resources": {"cpus": 2.0, "memory": "3G", "duration": f"{minutes}m", "timeout": f"{3 * minutes}m"}, "outputs": outputs,
                             **({"requires": [*REQUIRES, "maven"]} if builds else {})}}

    for example, kept in stored().items():
        spent = sum(float(json.loads(p.read_text())["attempt"].get("seconds") or 0) for p in kept["tasks"].values())
        rows.append(row(example, STORED, len(kept["tasks"]), kept["limit"], spent,
                        [f"{where}/results/{STORED}/{example[:3]}.json", {"path": f"{where}/results/{STORED}/changed", "required": False}]))
    for example, tasks in old_selectors().items():
        # The tool of November stopped at the first counterexample. Today's proves every admitted value first, two
        # at a time on a job's two CPUs: 13,614 cases where the stored results have 6,684.
        results = [json.loads(p.read_text()) for p in tasks.values()]
        spent = sum(max(w, w * len(r["admitted"]) / max(1, len(r["checked"])) / 2) for r in results for w in [float(r.get("wallSeconds") or 0)])
        rows.append(row(example, SELECTORS, len(tasks), None, spent, [f"{where}/results/{SELECTORS}/{example[:3]}.json", f"{where}/results/{SELECTORS}/{example}"]))
    return pinned({"schema": "itl-job-batch/v1", "batch": OUTSIDE, "title": "Older answers kept outside the receipts on today's checker", "created": created,
            "submitted": {"by": "the recheck of older proofs"},
            "template": {
                "title": "Decide {count} older tasks of example {row} again ({kind})",
                "description": "VF-055: the checker had two faults until 2026-11-23 that could prove a false claim. This runs the tasks of {example} "
                               "that only an older checker has decided and whose answers are kept outside its receipts ({kind}), with the current one, "
                               "and compares each answer with the stored one.",
                "purpose": "verify", "workload": "verification",
                "priority": -1, "labels": {"capability": ["jvmcontract:prove"]}, "links": {"findings": ["VF-055"], "examples": ["{row}"], "afterBriefs": LAYOUT_AFTER},
                "expected": "every answer is the same as the stored one, every decided task leaves the checker's statistics, and the script exits 0",
                "requires": REQUIRES,
                "steps": [{"name": "run and compare", "run": f"python3 {where}/again.py {{kind}} {{row}}{{limit}}"}]},
            "rows": sorted(rows, key=lambda r: r["row"])}, revision, portion, queued=False)


def statements(created: str, revision: str | None = None, portion: list[str] | None = None) -> dict:
    """A job an example, for what its experiment scripts printed. The resources are those of the jobs of November,
    with room: no job has run these scripts since."""
    where = HERE.relative_to(ROOT)
    rows = []
    for example, row in experiments().items():
        count = sum(len(asked(experiment)) for experiment in row["experiments"].values())
        builds = "upstream-build" in (ROOT / "examples" / example / "target.json").read_text()
        rows.append({"row": example[:3], "vars": {"example": example, "count": str(count), "scripts": str(len(row["experiments"]))},
                     "override": {"resources": row["resources"], **({"requires": [*REQUIRES, "maven"]} if builds else {}),
                                  "outputs": [f"{where}/results/{EXPERIMENTS}/{example[:3]}.json", f"{where}/results/{EXPERIMENTS}/{example}"]}})
    return pinned({"schema": "itl-job-batch/v1", "batch": STATEMENTS, "title": "Older statements of experiment scripts on today's checker", "created": created,
            "submitted": {"by": "the recheck of older proofs"},
            "template": {
                "title": "Ask {count} older statements of example {row}'s experiments again",
                "description": "VF-055: the checker had two faults until 2026-11-23 that could prove a false claim. The page of {example} rests on {count} "
                               "answers that an older checker gave in experiments outside its tasks' receipts ({scripts} of them). This runs each experiment "
                               "with the current checker and compares every answer with the stored one.",
                "purpose": "verify", "workload": "verification",
                "priority": -1, "labels": {"capability": ["jvmcontract:prove"]}, "links": {"findings": ["VF-055"], "examples": ["{row}"], "afterBriefs": LAYOUT_AFTER},
                "expected": "every answer is the same as the stored one, every decided one leaves the checker's statistics, and the script exits 0",
                "requires": REQUIRES,
                "steps": [{"name": "run and compare", "run": f"python3 {where}/again.py {EXPERIMENTS} {{row}}"}]},
            "rows": sorted(rows, key=lambda r: r["row"])}, revision, portion, queued=False)


def single(job: str) -> dict:
    """A queued job that is no row of a batch, as a new one that takes its place: without its ID, its date and the
    condition `afterBriefs`. `pipeline.py submit --from-file FILE --revision REVISION` gives it the revision."""
    path = next(ROOT.glob(f"verification/jobs/**/{job}.json"), None)
    if path is None:
        raise SystemExit(f"{job}: no such job under verification/jobs")
    was = json.loads(path.read_text())
    if "batch" in was or "afterBriefs" not in (was.get("links") or {}):
        raise SystemExit(f"{job} is a row of a batch or waits for no briefs: change the batch's manifest instead")
    new = {**{k: v for k, v in was.items() if k not in ("id", "submitted", "supersedes", "revision", "source", "format", "$schema")},
           "links": {k: v for k, v in was["links"].items() if k != "afterBriefs"}, "supersedes": job}
    more = declared(SINGLE, job)
    if more and new.get("schema") == "verification-job/v1":
        # Only a job of the second format can name a readiness. The same job in its words: what it is for, its capabilities
        # as labels, and its outputs as the first format took them, none of them required.
        new = {**{k: v for k, v in new.items() if k not in ("kind", "capabilities", "env")}, "schema": "itl-job/v2", "purpose": "verify", "workload": "verification",
               **({"labels": {"capability": new["capabilities"]}} if new.get("capabilities") else {}),
               **({"outputs": [o if isinstance(o, dict) else {"path": o, "required": False} for o in new["outputs"]]} if new.get("outputs") else {})}
        more = {**more, "environment": {**more["environment"], "variables": {**(was.get("env") or {}), **more["environment"]["variables"]}}}
    return {**new, **more}


def queued(revision: str | None = None) -> list[str]:
    """A line a batch, from its map and the job each row has now: how many rows are in the queue, how many of their jobs
    run on REVISION, how many still wait for briefs, and the rows that do neither, that the map lacks, or that a later
    submission left out (the map lists those as withdrawn and keeps their jobs). Reading only."""
    lines = []
    for document in (manifest(""), beside(""), layout(""), outside(""), statements("")):
        name, rows = document["batch"], [r["row"] for r in document["rows"]]
        at = ROOT / "verification/batches" / f"{name}.json"
        if not at.is_file():
            lines.append(f"{name}: not in the queue, {len(rows)} rows to come")
            continue
        map_ = json.loads(at.read_text())
        has, gone = map_["rows"], [r for r in rows if r in (map_.get("withdrawn") or [])]
        on, waiting, other = [], [], []
        for row in rows:
            job = next(ROOT.glob(f"verification/jobs/**/{has[row]['current']}.json"), None) if row in has and row not in gone else None
            said = json.loads(job.read_text()) if job else {}
            source = (said.get("source") or {}).get("revision") or said.get("revision")
            (on if revision and source == revision else waiting if "afterBriefs" in (said.get("links") or {}) else other).append(row)
        other = [r for r in other if r not in gone]
        lines.append(f"{name}: {len(rows)} rows, {len(has) - len(gone)} in the queue; {len(on)} on {(revision or 'no revision')[:12]}; {len(waiting)} wait for briefs"
                     + (f"; neither, or not in the queue: {', '.join(other)}" if other else "")
                     + (f"; WITHDRAWN by a submission that left them out: {', '.join(gone)}" if gone else ""))
    return lines


def job_of(document: dict, name: str) -> dict:
    """The job the queue writes for one row: the template with the row's variables in every string, then the row's
    override as it is written (jobs/batch.py, `expand`)."""
    row = next(r for r in document["rows"] if r["row"] == name)
    variables = {**row.get("vars", {}), "row": name, "batch": document["batch"]}

    def fill(value):
        if isinstance(value, str):
            return re.sub(r"\{\{|\}\}|\{([A-Za-z_][A-Za-z0-9_]*)\}", lambda m: m[0][0] if m[0] in ("{{", "}}") else str(variables.get(m[1], m[0])), value)
        if isinstance(value, list):
            return [fill(v) for v in value]
        return {k: fill(v) for k, v in value.items()} if isinstance(value, dict) else value
    return {**fill(document["template"]), **(row.get("override") or {})}


def route_tasks(document: dict, name: str) -> dict[str, dict | None] | None:
    """{task: its stored receipt} for a row whose job asks the checker once a task through the target route, else None."""
    variables = next(r for r in document["rows"] if r["row"] == name).get("vars", {})
    folder = ROOT / "examples" / variables.get("example", "")
    if "tasks" in variables:
        return {t: newest(receipts(folder / "receipts" / t)) for t in variables["tasks"].split(",")}
    if variables.get("kind") == STORED:
        return {t: json.loads(path.read_text()) for t, path in stored()[variables["example"]]["tasks"].items()}
    return None


def diagnostic(record) -> str | None:
    """The first diagnostic anywhere in a record of the example tools: what a preparation says of where it stopped."""
    if isinstance(record, dict):
        if isinstance(record.get("diagnostic"), str) and record["diagnostic"].strip():
            return record["diagnostic"]
        record = list(record.values())
    return next((d for part in record if (d := diagnostic(part))), None) if isinstance(record, list) else None


def probe(job: dict, tasks: dict[str, dict | None] | None, example: str, seconds: int = 900) -> dict:
    """Run a job's steps where its tasks would run and with what they would find, and never ask the checker: in the
    runner's sandbox for a job with a readiness (jobs/sandbox.py, `alone`: no network, an empty home, and read-only
    what the operation in inputs.json reads), with the job's own variables, and with a stand-in at $JVMCONTRACT that
    writes down each call and exits 97. The checkout is the work folder, and what the steps write there is thrown away.

    A row is ready when every task's work got as far as a call of the checker, found a JDK at JAVA_HOME and, where it
    names Bitwuzla, its library, and prepared the bytes its stored answer names. A row with no tasks of its own is
    ready when every step called the checker. What a step needs after its first call isn't seen here."""
    sys.path.insert(0, str(HERE.parents[2] / "jobs"))
    import sandbox
    said = inputs()
    known = {inputs_key(part["operation"]): part["operation"] for part in (said, *([said["mirrors"]] if said.get("mirrors") else []))}
    named = [n.get("readiness") for n in job.get("needs") or []]
    if named[:1] != [inputs_key(said["operation"])] or len(set(named)) != len(named) or not set(named) <= set(known):
        return {"ready": False, "why": [f"its job declares no inputs, so its step gets an empty home and stops as portion 0 did. {INPUTS} lists the row under "
                                        f"`fetch` with the reason; `ready ... --listed` tries it on the declared inputs all the same"]}
    if not sandbox.overlays()["can"]:
        return {"ready": None, "why": [f"this machine can't lay a folder of writes over the checkout: {sandbox.overlays().get('why')}"]}
    scratch = Path(tempfile.mkdtemp(prefix="again-ready-"))
    try:
        out = scratch / "out"
        out.mkdir()
        stand_in, calls = out / "jvmcontract", out / "calls"
        stand_in.write_text(STAND_IN)
        stand_in.chmod(0o755)
        # Read-only, as the runner binds them for each readiness the job names: the operation's base and what it reads.
        reads = [str(Path(r["path"] if isinstance(r, dict) else r).expanduser()) for key in named for r in [known[key]["base"], *(known[key].get("reads") or [])]]
        box, _ = sandbox.alone(scratch / "box", [out], list(dict.fromkeys(reads)),
                               discarded={ROOT: scratch / "over"}, network_isolated=True)
        if not box:
            return {"ready": None, "why": ["bubblewrap (bwrap) is not installed: the job's sandbox can't be made here"]}
        env = {k: v for k, v in os.environ.items() if not k.startswith("JVMCONTRACT")}
        env["PATH"] = f"{out}{os.pathsep}{sandbox.runner_path()}"  # the job's checker is first on it (jobs/workloads/verification.py)
        # As the runner sets it (jobs/pipeline.py, `run_steps`): its own environment without the variables that point a
        # build tool at a cache of the home, then the checker, then what the job itself names.
        revision = (job.get("source") or {}).get("revision") or "HEAD"
        ids = {name: subprocess.run(["git", "rev-parse", f"{revision}{part}"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
               for name, part in (("VERIFY_SOURCE_COMMIT", "^{commit}"), ("VERIFY_SOURCE_TREE", "^{tree}"), ("JVMCONTRACT_LIB_TREE", ":lib"))}
        megabytes = int(1536 * float(re.sub(r"[^0-9.]", "", str((job.get("resources") or {}).get("memory", "2G"))) or 2))  # the runner allows half as much again
        env = {**sandbox.clean(env, Path("/tmp")), **ids, "JVMCONTRACT": str(stand_in), "VERIFY_WORKDIR": str(ROOT), "VERIFY_JOB_ID": "again-ready",
               "VERIFY_ATTEMPT_ID": "again-ready.001", "VERIFY_CPUS": f"{(job.get('resources') or {}).get('cpus', 2):g}", "VERIFY_MEMORY_LIMIT_MB": str(megabytes),
               "JVMCONTRACT_JBMC_MEMORY_MB": str(max(256, megabytes - 512)), "JVMCONTRACT_JAVA_OPTS": f"-Xmx{max(256, int(megabytes * 0.6))}m",
               **{k: str(v) for k, v in ((job.get("environment") or {}).get("variables") or {}).items()}}
        steps, seen = [], []
        for step in job["steps"]:
            try:
                proc = subprocess.run([*box, "bash", "-c", step["run"]], cwd=ROOT / step.get("cwd", "."), env=env, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True, timeout=seconds)
                code, printed_ = proc.returncode, proc.stdout
            except subprocess.TimeoutExpired as e:
                code, printed_ = None, (e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else e.stdout or "") + f"\nstopped after {seconds} seconds"
            now = [json.loads(line) for line in calls.read_text().splitlines()] if calls.is_file() else []
            steps.append({"name": step.get("name"), "exit": code, "calls": now[len(seen):], "said": printed_})
            seen = now
        why = []
        for call in seen:
            if not call["java"]:
                why.append(f"no JDK at JAVA_HOME ({call['javaHome'] or 'unset'}) when the checker is called")
            if (call["solver"] or "").startswith("bitwuzla") and not call["bitwuzla"]:
                why.append(f"{SOLVER}={call['solver']} and no Bitwuzla library where the checker looks for it")
        if tasks is None:
            for spec, step in zip(job["steps"], steps, strict=True):
                if f"again.py {JARS} " in spec["run"]:
                    if step["exit"] != 0:
                        why.append(f"step {step['name']!r} exited {step['exit']}: " + " | ".join(step["said"].strip().splitlines()[-3:])[-600:])
                elif not step["calls"]:
                    lines = step["said"].strip().splitlines()
                    faults = [line.strip() for line in lines[:-3] if re.search(r"Error\b|error:|fatal:|No such file|not found|not-executed|failed", line)]
                    why.append(f"step {step['name']!r} never called the checker (exit {step['exit']}): " + " | ".join([*faults[-3:], *lines[-3:]])[-900:])
            asking = sum(f"again.py {JARS} " not in s["run"] for s in job["steps"])
            return {"ready": not why, "steps": asking, "calls": len(seen), "why": list(dict.fromkeys(why))}
        reached = {parts[parts.index("targets") + 2] for call in seen if "targets" in (parts := Path(call["cwd"]).parts)
                   and len(parts) > parts.index("targets") + 2}
        printed_ = "\n".join(step["said"] for step in steps)
        other = []
        for task, then in tasks.items():
            new = [json.loads(f.read_text()) for f in sorted((scratch / "over/upper/examples" / example / "receipts" / task).glob("20*/result.json"))]
            if task not in reached:
                lines = [line.strip() for line in printed_.splitlines() if f"task {task}" in line and "running" not in line]
                lines += [reason for receipt in new[-1:] if (reason := (receipt["attempt"].get("execution") or {}).get("reason"))]
                # A task that stopped in its preparation has no record but its execution's own.
                stopped = sorted((scratch / "over/upper/examples" / example / "receipts" / task / "executions").glob("20*/attempt.json"))
                lines += [" ".join(d.split()) for f in stopped[-1:] if (d := diagnostic(json.loads(f.read_text())))]
                why.append(f"task {task} never called the checker: " + (" | ".join(lines)[:900] or "its step printed nothing about it"))
                continue
            target = lambda receipt: {k: (receipt.get("claim") or {}).get("target", {}).get(k) for k in ("claimKey", "revisions", "dependencies")}
            if then is None or not new or target(new[-1]) != target(then):
                other.append(task)
        if other:
            why.append("not the claim, the revisions or the bytes of the stored answer, or no new record to read them from: " + ", ".join(other))
        return {"ready": not why, "tasks": len(tasks), "reached": len(reached & set(tasks)), "calls": len(seen), "why": list(dict.fromkeys(why))}
    finally:
        for folder in (scratch / "over").glob("work/work"):  # the kernel leaves an overlay's own work folder without any permission
            folder.chmod(0o700)
        shutil.rmtree(scratch, ignore_errors=True)


def ready(document: dict, rows: list[str], revision: str) -> int:
    """A line a row, and exit 1 unless every row is ready. The steps run from this checkout, so files that differ
    from REVISION among the ones a row reads are named: a job reads them as REVISION has them."""
    worst = 0
    for name in rows:
        variables = next(r for r in document["rows"] if r["row"] == name).get("vars", {})
        tasks = route_tasks(document, name)
        said = probe(job_of(document, name), tasks, variables.get("example", ""))
        if said["ready"]:
            what = (f"{said['reached']} of {said['tasks']} tasks reach the checker, each with the claim and the bytes of its stored answer" if tasks is not None
                    else f"every one of the {said['steps']} steps that ask the checker reaches it")
            print(f"{name}: ready: {what} ({said['calls']} calls of the stand-in)")
        else:
            worst = 1
            print(f"{name}: {'NOT READY' if said['ready'] is False else 'NOT CHECKED'}" + (f": {said['reached']} of {said['tasks']} tasks reach the checker" if "reached" in said else ""))
            for line in said["why"]:
                print(f"  {line}")
        paths = [f"examples/{variables['example']}"] if variables.get("example") else []
        moved = subprocess.run(["git", "diff", "--name-only", revision, "--", *paths, "examples/tools", "lib/benchmark"], cwd=ROOT, capture_output=True, text=True)
        if moved.returncode or moved.stdout.strip():
            listed = moved.stdout.split()
            print(f"  this checkout differs from {revision[:12]} in {len(listed)} files that the row may read"
                  + (f": {', '.join(listed[:5])}{' ...' if len(listed) > 5 else ''}" if listed else f" (git: {moved.stderr.strip()[:200]})"))
    return worst


def main(argv: list[str]) -> int:
    if argv[:1] == ["list"]:
        rows = old()
        own = collections.defaultdict(list)
        for example, tasks in rows.items():
            print(f"{example}: {', '.join(tasks)}")
            for task, receipt in tasks.items():
                for solver in solvers(ROOT / "examples" / example / "receipts" / task / receipt["attempt"]["id"]):
                    own[solver].append(example[:3]) if solver else None
        for solver, examples in own.items():
            print(f"asked with {SOLVER}={solver}, as stored: {len(examples)} tasks of {', '.join(dict.fromkeys(examples))}")
        print(f"{sum(map(len, rows.values()))} tasks of {len(rows)} examples")
        older = [example[:3] for example in old_layout()]
        print(f"{len(older)} examples of the older layout: {', '.join(older)}")
        kept, split = {example: row["tasks"] for example, row in stored().items()}, old_selectors()
        for example, tasks in (*kept.items(), *split.items()):
            print(f"{example}, {'a receipt outside receipts/' if tasks is kept.get(example) else 'results of the selector tool'}: {', '.join(tasks)}")
        print(f"{sum(map(len, kept.values()))} tasks of {len(kept)} examples with a receipt outside receipts/, "
              f"{sum(map(len, split.values()))} tasks of {len(split)} examples decided by the selector tool")
        scripts = {example: {name: len(asked(experiment)) for name, experiment in row["experiments"].items()} for example, row in experiments().items()}
        for example, counts in scripts.items():
            print(f"{example}, statements of experiment scripts: {', '.join(f'{name} {count}' for name, count in counts.items())}")
        print(f"{sum(sum(c.values()) for c in scripts.values())} statements of {sum(map(len, scripts.values()))} experiments in {len(scripts)} examples")
        return 0
    if argv[:1] == ["run"] and len(argv) == 2:
        return run_layout(argv[1])
    if argv[:1] == ["run"] and len(argv) in (3, 4):
        return run(argv[1], argv[2].split(","), argv[3] if len(argv) == 4 else None)
    if argv[:1] == [STORED] and len(argv) in (2, 3):
        kept = next((row for example, row in stored().items() if example.startswith(argv[1] + "-")), None)
        if kept is None:
            raise SystemExit(f"{argv[1]}: {STORED}.json names no task of this example")
        return run(argv[1], list(kept["tasks"]), argv[2] if len(argv) == 3 else None, kept["tasks"])
    if argv[:1] == [SELECTORS] and len(argv) in (2, 3):
        return run_selectors(argv[1], argv[2] if len(argv) == 3 else None)
    if argv[:1] == [EXPERIMENTS] and len(argv) == 2:
        return run_experiments(argv[1])
    if argv[:1] in (["manifest"], ["beside"], ["layout"], ["outside"], ["statements"]) and (len(argv) in (2, 3, 4) or len(argv) % 2 == 0):
        batch = {"manifest": manifest, "beside": beside, "layout": layout, "outside": outside, "statements": statements}[argv[0]]
        if len(argv) <= 4:
            print(json.dumps(batch(*argv[1:3], *([argv[3].split(",")] if len(argv) == 4 else [])), indent=1))
            return 0
        # REVISION ROWS more than once: each row with the revision named before it.
        at = {}
        for revision, rows in zip(argv[2::2], argv[3::2]):
            if twice := sorted(set(rows.split(",")) & set(at)):
                raise SystemExit(f"named with two revisions: {', '.join(twice)}")
            at.update({row: revision for row in rows.split(",")})
        print(json.dumps(batch(argv[1], argv[2], at), indent=1))
        return 0
    if argv[:1] == ["ready"] and len(argv) in (4, 5) and argv[1] in ("manifest", "beside", "layout", "outside", "statements") and argv[4:] in ([], ["--listed"]):
        batch = {"manifest": manifest, "beside": beside, "layout": layout, "outside": outside, "statements": statements}[argv[1]]
        rows = argv[3].split(",")
        LISTED.extend(argv[4:])
        return ready(batch("", argv[2], rows), rows, argv[2])
    if argv[:1] == ["ready"] and len(argv) == 4 and argv[1] == SINGLE:
        said = probe({**single(argv[3]), "source": {"revision": argv[2]}}, None, "")
        print(f"{argv[3]}: " + (f"ready: every one of the {said['steps']} steps that ask the checker reaches it ({said['calls']} calls of the stand-in)" if said["ready"]
                                else "NOT READY\n  " + "\n  ".join(said["why"])))
        return int(not said["ready"])
    if argv[:1] == [JARS] and len(argv) == 3:
        return jars(argv[1], Path(argv[2]))
    if argv[:1] == ["queued"] and len(argv) in (1, 2):
        print("\n".join(queued(*argv[1:])))
        return 0
    if argv[:1] == ["single"] and len(argv) == 2:
        print(json.dumps(single(argv[1]), indent=1))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
