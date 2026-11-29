#!/usr/bin/env python3
"""Setup as a tool on the S batch: Spring Boot S cases set up through `jobs/setup.py`, from the pins and from the
state the first setup pass left. A sample of fourteen case setups by default, and the whole batch when asked.

The S batch's setup of 2026-11-27 was a session's work: 98 dry runs, 41 of 49 first jobs failed for setup reasons,
and the eight cases measured since took 60 rounds by the resolver alone, 5,858.7 s of them in rounds that failed
(../setup-control). This gate is the same work asked for as `/run-setup` asks for it: a request, a pin job, an
input lock, one readiness operation a case with a door for Gradle, one job a case, and the setup record. It runs
what the skill's page says, in its order, in a throwaway repository with this checkout's pipeline, and plays the
watcher's one part (admitting the resolutions). Nothing here fetches, clones or builds outside a job's step.

Two requests, both resolving from folders on this machine and from nowhere else:

  **from the pins** (`s-sample-pins`): each case starts with empty dependency caches. The base is the S cache laid
  without everything but its scripts and its unpacked Gradle distributions; the tree of each pin is taken from the
  machine's bare mirror by its commit id; the door's upstream is a folder with every module version the retained
  cache holds, in Maven's layout (../setup-control/gate.py, `mirror(everything=True)`). One case more has no
  build at all and is set up from released inputs, matched by git blob id against the release sets the machine
  holds.

  **from the first pass's state** (`s-sample-first-pass`): the cache as the setup's first pass left it (every
  file Gradle's cache wrote after 09:00 UTC on 2026-11-27 left out), which the door serves as it is, and the
  second pass's modules as its upstream: the control of 2026-11-28, with a door in place of the rounds.

What is reused from 2026-11-27, and is the setup agent's judgment of then, not this gate's: the task table (each
case's jar projects and landed test classes, `scripts/cases.tsv` of the cache) and the batch's init scripts. The
gate replays the recipe, not the judgment, and records that as a judgment call of the request.

A case the folder cannot serve ends withheld, with what it lacks named; it is not filled from outside.

**The whole batch** is the same gate asked for every offline case (`--pins all --first-pass none --name batch`): one
request for the 47 cases the batch's table marks offline, each from its pins, and S16 from released inputs. The
sample above is fourteen case setups; it is a sample and says so, and the batch's record is `batch.json`. Each
case's job is then held to how its last job of 2026-11-27 ended (passed, or failed on the transplant alone).

  python3 verification/merged-pr-links/s01-s50/setup-sample/gate.py --output FILE [--pins S11,S01,...|all|none] [--released S16|none]
      [--first-pass S01,...|none] [--name sample|batch|...] [--workers N] [--job-memory GIB]
  python3 verification/merged-pr-links/s01-s50/setup-sample/gate.py --summary RECORD      (runs nothing: sums a record's rows again)

Exit 0 when every check passed; the record (FILE) has each case's row and each check with what was seen.
"""
import argparse
import datetime as dt
import importlib.util
import json
import re
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REL = HERE.relative_to(ROOT).as_posix()
sys.path.insert(0, str(ROOT / "jobs"))
import readiness  # noqa: E402


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


readiness_gate = load("readiness_gate", HERE.parent / "maven-war" / "readiness_gate.py")
control = load("setup_control", HERE.parent / "setup-control" / "gate.py")
CACHE, FILES, JDKS, MIRROR = control.CACHE, control.FILES, control.JDKS, control.MIRROR
TASK = f"{control.REL}/case_task.sh"
JAVA = ["8.0.512.0+9-tem", "11.0.33.0+10-tem", "17.0.21.0+9-tem", "21.0.13.0+9-tem", "25.0.5.0+8-tem"]
PROJECT = "https://github.com/spring-projects/spring-boot"
PINS, RELEASED, FIRST_PASS = "S11,S01,S46,S03,S15", "S16", "S01,S02,S08,S11,S15,S25,S42,S46"
SIGNED = "S49"        # the one case of the batch with a signed pin (its fix, by SSH): pinned with the sample, so that a real signature is checked
MODULES = ("spring-boot", "spring-boot-autoconfigure", "spring-boot-test", "spring-boot-test-autoconfigure")      # the modules S16's landing changed
BY_ROUNDS = "verification/results/2026/11/28/20261128-023835-replay-eight-of-the-s-batch-s-first-setu/outputs/verification/merged-pr-links/s01-s50/setup-control/control.json"
RESOURCES = {"cpus": 4, "memory": "7G", "duration": "45m"}
TITLES = {"sample": "A sample of the S batch set up as a tool"}       # any other name is a run over the batch
THEN_STEPS = ("fix", "parent", "transplant", "clean")        # the steps of a case's setup job of 2026-11-27, in their order


def said_of(step: dict | None) -> dict:
    """What a transplant step said of itself at the end of its log: how its Gradle exited, and its own verdict. The
    step fails when the landed tests did not fail on the parent, and says `TRANSPLANT DID NOT FAIL` for two things
    that are not alike: with an exit of 0 the tests ran and passed, which is a finding about the tests; with any
    other exit the build did not get as far as a verdict, which is what a missing input looks like."""
    tail = (step or {}).get("tail")
    text = "\n".join(str(line) for line in tail) if isinstance(tail, list) else str(tail or "")
    exits, verdicts = re.findall(r"gradle-exit=(\d+)", text), re.findall(r"TRANSPLANT[A-Z -]+[A-Z]", text)
    return {"gradleExit": int(exits[-1]) if exits else None, "said": verdicts[-1] if verdicts else None}


def transplant_tests(results: Path, job_id: str) -> dict:
    """What a case's job wrote of its transplant's tests (`tests-transplant.json`, an output of the job): how many
    ran and how many failed. An exit of 0 says Gradle ran through, and this says the landed tests were among what ran."""
    for path in sorted((results / job_id / "outputs").rglob("tests-transplant.json")):
        try:
            classes = json.loads(path.read_text())["classes"]
            return {"tests": sum(c["tests"] for c in classes), "failed": sum(c["failures"] + c["errors"] for c in classes)}
        except (OSError, ValueError, KeyError, TypeError):
            break
    return {}


def outcome_of(status: str, failed: list, transplant: dict | None) -> str:
    """A job's end in the words both days are compared in. `failed on the transplant alone` is kept for the one
    thing it should mean: every other step passed, the transplant's own Gradle ran through (exit 0), and, where the
    job's own count of them was read, the landed tests ran."""
    if status == "passed":
        return "passed"
    if failed == ["transplant"]:
        code, ran = (transplant or {}).get("gradleExit"), (transplant or {}).get("tests")
        if code == 0 and ran == 0:
            return "failed on the transplant, none of whose tests ran"
        return "failed on the transplant alone" if code == 0 else f"failed on the transplant, whose build did not run through (gradle-exit {code})"
    return f"failed on {', '.join(failed) or 'its outputs'}"


def then_outcome(then: dict) -> dict | None:
    """How a case's setup job of 2026-11-27 ended at last: the last of its runs that day, by the steps that did not
    pass, in the words this gate uses for its own jobs."""
    for label in ("third", "rerun", "first"):
        if label in then:
            last = then[label]
            named = len(last["steps"]) == len(THEN_STEPS)
            failed = [THEN_STEPS[i] if named else f"step {i + 1}" for i, status in enumerate(last["steps"]) if status != "passed"]
            transplant = None
            try:
                steps = json.loads((ROOT / "verification/results/2026/11/27" / last["job"] / "result.json").read_text())["steps"]
                transplant = said_of(steps[THEN_STEPS.index("transplant")]) if named else None
            except (OSError, ValueError, KeyError, IndexError):
                pass
            return {"run": label, "runs": len(then), "job": last["job"], "status": last["status"], "failedOn": failed, "seconds": last["seconds"],
                    "transplant": transplant, "outcome": outcome_of(last["status"], failed, transplant)}
    return None


class Memory(threading.Thread):
    """What the gate's own control group holds while it runs, sampled every five seconds: the memory of its
    processes (`anon`) and what they wrote to folders kept in memory (`shmem`: a step's /tmp), which is what a
    job's limit can stop it for, apart from the files the kernel keeps cached for it and gives back when asked. A
    job's recorded peak counts all three, so it says nothing of how many builds fit beside each other; this does,
    as far as a sample every five seconds sees a peak."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.done, self.samples, self.anon, self.kept, self.current, self.folder = threading.Event(), 0, 0, 0, 0, None
        try:
            group = next(line.split("::", 1)[1].strip() for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::"))
            self.folder = Path("/sys/fs/cgroup") / group.lstrip("/")
        except (OSError, StopIteration):
            pass

    def read(self, name: str, key: str | None = None) -> int | None:
        try:
            text = (self.folder / name).read_text()
            return int(next(line.split()[1] for line in text.splitlines() if line.startswith(key + " ")) if key else text.strip())
        except (OSError, ValueError, StopIteration, TypeError):
            return None

    def run(self) -> None:
        while self.folder and not self.done.wait(5):
            anon, shmem, current = self.read("memory.stat", "anon"), self.read("memory.stat", "shmem"), self.read("memory.current")
            if anon is not None:
                self.samples, self.anon, self.current = self.samples + 1, max(self.anon, anon), max(self.current, current or 0)
                self.kept = max(self.kept, anon + (shmem or 0))

    def seen(self) -> dict:
        self.done.set()
        return {"group": str(self.folder) if self.folder else None, "samples": self.samples, "everySeconds": 5, "anonPeakBytes": self.anon,
                "anonAndInMemoryFoldersPeakBytes": self.kept, "withFileCachePeakBytes": self.current, "limitBytes": self.read("memory.max")}


def wrapper_version(mirror: Path, commit: str) -> str | None:
    shown = subprocess.run(["git", "-C", str(mirror), "show", f"{commit}:gradle/wrapper/gradle-wrapper.properties"], capture_output=True, text=True)
    for line in shown.stdout.splitlines():
        if line.startswith("distributionUrl=") and "gradle-" in line:
            return line.rsplit("gradle-", 1)[1].split("-bin.zip")[0].split("-all.zip")[0]
    return None


def request(part: str, cases: list, released: list, table: dict, pins: dict, cache: Path, source: str, unknown: list, pin_only=(), name="sample") -> dict:
    """The setup request of one part, as an agent following the skill's first step would write it."""
    mirror = Path(MIRROR).expanduser()
    from_pins = part == "pins"
    versions = {(case, side): wrapper_version(mirror, pins[case][side]) for case in cases for side in ("fix", "parent")}
    tools = [{"id": f"jdk-{name}", "kind": "jdk", "path": f"{JDKS}/{name}"} for name in JAVA]
    for version in sorted({v for v in versions.values() if v}):
        case, side = next(k for k, v in versions.items() if v == version)
        tools.append({"id": f"gradle-{version}", "kind": "gradle-distribution", "version": version,
                      "wrapperOf": {"source": "spring-boot", "revision": pins[case][side]},
                      # The publisher's own checksum, which the setup of 2026-11-27 kept, and the distribution as it unpacked it.
                      "checksumFile": f"{CACHE}/dl/gradle/gradle-{version}-bin.zip.sha256", "tree": f"{CACHE}/tools/gradle-{version}"})
    if from_pins:
        kept = ("scripts", "tools")
        operation = {"base": {"path": CACHE, "without": sorted(p.name for p in cache.iterdir() if p.name not in kept),
                              "why": "Empty dependency caches: the S cache laid without everything but its scripts (the task table and the init scripts of "
                                     "2026-11-27) and its unpacked Gradle distributions, which the lock pins. No Gradle cache, no Maven repository, no "
                                     "worktree and no log of the first setup: each pin's tree comes from the bare mirror by its commit id."},
                     "door": {"tools": ["gradle"]}}
    else:
        operation = {"base": {"path": CACHE, "asOf": {"time": control.AS_OF, "under": [FILES]}, "without": unknown,
                              "why": "The S cache as it was after the setup's first resolution pass, as in the control of 2026-11-28: every file Gradle's "
                                     "cache wrote after 09:00 UTC on 2026-11-27 is left out, by the files' own times, and with it the descriptor of each "
                                     "module version all of whose files are of the second pass."},
                     "door": {"tools": ["gradle"], "held": [{"layout": "gradle-files", "path": FILES}]}}
    operation.update(view={"env": "SPRING_BOOT_S_CACHE"}, layout={"maven": "m2"}, rounds=6, resources=RESOURCES,
                     describes={"platform": "linux-x86_64", "start": "the pins: empty dependency caches" if from_pins else "the state the first setup pass left"})
    rows = []
    folder = f"verification/setups/s-{name}-{part}"
    for case in cases:
        fix, parent = pins[case]["fix"], pins[case]["parent"]
        given = f'CASE_MIRROR="$HOME/{MIRROR[2:]}" CASE_FIX={fix} CASE_PARENT={parent} ' if from_pins else ""
        out = f"{folder}/out/{case}"
        step = lambda pin, where, **more: {"name": pin, "run": f"{given}bash {TASK} {case} {pin} {where}", **more}       # noqa: E731
        rows.append({
            "case": case, "source": "spring-boot", "pullRequest": f"{PROJECT}/pull/{pins[case]['pr']}", "revisions": {"fix": fix, "parent": parent},
            "tools": [f"jdk-{name}" for name in JAVA] + sorted({f"gradle-{versions[(case, side)]}" for side in ("fix", "parent")}),
            "tasks": [{"name": "landed-tests", "level": "tests-run", "independent": True, "timeout": 3000,
                       "title": f"Build {case}'s jar projects and run its landed tests behind a door, at both pins",
                       "steps": [step(pin, '"$ITL_READINESS_OUT"') for pin in ("fix", "parent")],
                       "tests": {"reports": ["reports/**/*.xml"], "min": 1}, "outputs": [{"path": "tests-fix.json"}, {"path": "tests-parent.json"}],
                       "describes": {"jarProjects": table[case][1].split(), "tests": table[case][2].split(),
                                     "wrapper": {side: versions[(case, side)] for side in ("fix", "parent")}, "toolchain": {"java": JAVA}},
                       # The case's own job, as on 2026-11-27: both pins, and the landed tests transplanted onto the parent.
                       "consumer": {"stopOnFailure": False,
                                    "steps": [step("fix", out, phase="test", promises={"tests": {"min": 1, "reports": [f"{out}/reports/fix/**/*.xml"]}}),
                                              step("parent", out, phase="test"), step("transplant", out, phase="test")],
                                    "outputs": [f"{out}/tests-fix.json", f"{out}/tests-parent.json", {"path": f"{out}/tests-transplant.json", "required": False}],
                                    "expected": "fix and parent build and run their landed tests on the prepared inputs; the transplant fails or does not compile"}}]})
    for case in released:
        sets = f"{CACHE}/releases/{case.lower()}"
        rows.append({
            "case": case, "source": "spring-boot", "pullRequest": f"{PROJECT}/pull/{pins[case]['pr']}",
            "revisions": {"fix": pins[case]["fix"], "parent": pins[case]["parent"]}, "tasks": [],
            "released": {"revision": "fix", "candidates": [
                {"coordinates": f"org.springframework.boot:{','.join(MODULES)}:{version}",
                 "sources": [f"{sets}/{module}-{version}-sources.jar" for module in MODULES],
                 "jar": [f"{sets}/{module}-{version}.jar" for module in MODULES]} for version in ("2.0.0.M3", "2.0.0.M2")]}})
    for case in pin_only:       # nothing is made ready for it: its revisions are pinned, and their signatures checked
        rows.append({"case": case, "source": "spring-boot", "pullRequest": f"{PROJECT}/pull/{pins[case]['pr']}",
                     "revisions": {"fix": pins[case]["fix"], "parent": pins[case]["parent"]}, "tasks": []})
    return {"schema": "itl-setup-request/v1", "batch": f"s-{name}-{part}", "created": "2026-11-28T19:00:00+00:00", "folder": folder,
            "title": f"{TITLES.get(name, 'The S batch set up as a tool')}, {'from the pins' if from_pins else 'from the first pass state'}",
            "askedBy": "the acceptance gate of the setup-as-a-tool brief, following the /run-setup skill's steps",
            "sources": [{"name": "spring-boot", "mirror": MIRROR, "url": f"{PROJECT}.git"}], "keys": f"{CACHE}/keys",
            "resolveFrom": [source], "tools": tools, "operation": operation, "cases": rows}


class Part:
    """One request, taken through the skill's steps in the gate's throwaway repository."""

    def __init__(self, gate, name: str, asked: dict) -> None:
        self.gate, self.name, self.asked, self.batch = gate, name, asked, asked["batch"]
        self.path = f"{asked['folder']}/request.json"
        self.said = {}

    def setup(self, *args, check=True):
        ran = subprocess.run([sys.executable, "jobs/setup.py", *args], cwd=self.gate.repo, env=self.gate.env, capture_output=True, text=True, timeout=1800)
        if check and ran.returncode != 0:
            raise RuntimeError(f"setup.py {' '.join(args)} exited {ran.returncode}:\n{ran.stdout}\n{ran.stderr}")
        return ran

    def rows(self, batch=None):
        seen = self.gate.pipeline("batch", batch or self.batch, "--json", check=False).stdout
        return json.loads(seen)["rows"] if seen.strip().startswith("{") else []

    def pin(self) -> None:
        target = self.gate.repo / self.path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.asked, indent=2) + "\n")
        self.said["check"] = json.loads(self.setup("check", self.path).stdout)
        manifest = json.loads(self.setup("pin", self.path).stdout)["manifest"]
        self.gate.pipeline("submit", "--manifest", manifest)
        self.gate.commit(f"the request of {self.batch}, and its pin job")
        self.gate.pipeline("nudge", check=False)

    def lock(self, wait: float) -> bool:
        settled = lambda: (rows := self.rows(f"{self.batch}-pin")) and all(r["state"] in ("finished", "blocked", "unschedulable", "invalid") for r in rows)  # noqa: E731
        self.gate.until(settled, f"{self.name}: the pin job and the released-input jobs have a result", wait)
        ran = self.setup("lock", self.path, check=False)
        self.said["lock"] = json.loads(ran.stdout) if ran.stdout.strip().startswith("{") else {"state": None, "problems": [ran.stderr.strip()[-600:]]}
        self.said["pinJobs"] = [{k: r.get(k) for k in ("row", "job", "state", "status")} for r in self.rows(f"{self.batch}-pin")]
        return self.gate.check(f"{self.name}: every input is pinned, and the lock is composed from what the pin job wrote",
                               ran.returncode == 0 and self.said["lock"]["state"] == "pinned", {**self.said["lock"], "jobs": self.said["pinJobs"]})

    def tasks(self) -> None:
        said = json.loads(self.setup("tasks", self.path).stdout)
        self.said["tasks"] = said["tasks"]
        self.gate.pipeline("submit", "--manifest", said["manifest"])
        self.gate.commit(f"the tasks of {self.batch}: one job a case, each needing its readiness")
        self.gate.pipeline("nudge", check=False)

    def record(self) -> dict:
        self.setup("judge", self.path, "--by", "the setup agent of 2026-11-27, whose table this gate reuses",
                   "--what", "Each case's jar projects and landed test classes are those of scripts/cases.tsv, and the batch's init scripts are those of its cache.",
                   "--why", "the gate replays the recipe of 2026-11-27, not the judgment that chose it", "--rely", "may")
        self.setup("record", self.path, "--into", f"{self.asked['folder']}/SETUP.md")
        return json.loads((self.gate.repo / self.asked["folder"] / "setup-record.json").read_text())


def staged(gate, job_id):
    try:
        return gate.staged(job_id)
    except (OSError, ValueError, TypeError):
        return None


def case_row(gate, part: Part, case: str, document: dict, lock: dict, by_rounds: dict) -> dict:
    """What became of one case: its readiness, its starts and what they cost, what was fetched, its job, and the
    same case on 2026-11-27 and by rounds."""
    ready = next((r for r in document["ready"] if r["case"] == case and r.get("task") == "landed-tests"), None)
    withheld = next((w for w in document["withheld"] if w.get("case") == case and w.get("task") == "landed-tests"), None)
    planned = next((t for t in part.said.get("tasks") or [] if t["row"] == f"{case}-landed-tests"), None)
    row = {"case": case, "part": part.name, "level": "tests-run", "state": "ready" if ready else "withheld" if withheld else "not planned",
           "then": control.first_jobs(case), "byRounds": by_rounds.get(case) if part.name == "first-pass" else None}
    row["thenLast"] = then_outcome(row["then"])
    if planned is None:
        return row
    receipt = readiness.Store(gate.store).receipt(planned["key"]) or {}
    run, rounds = receipt.get("fetchRun") or {}, receipt.get("rounds") or []
    steps = len(((receipt.get("operation") or {}).get("task") or {}).get("steps") or [])
    row.update(key=planned["key"], stage=receipt.get("stage"), outcome=receipt.get("outcome"), why=(receipt.get("why") or "")[:600] or None,
               starts=receipt.get("starts"), toolStarts={"perStart": steps, "fetchRun": steps * bool(run), "offline": steps * len(rounds),
                                                         "perPin": (bool(run) + len(rounds)) if steps else None},
               seconds={"fetchRun": run.get("seconds"), "offline": [r.get("offlineSeconds") for r in rounds]},
               fetch=receipt.get("fetch"), door=run.get("door"), upstream={k: v for k, v in (run.get("upstream") or {}).items() if k != "outside"},
               outside=(run.get("upstream") or {}).get("outside"), offlineDoor=[r.get("door") for r in rounds],
               testsExecuted=(ready or {}).get("testsExecuted"), lockEntries=(receipt.get("lock") or {}).get("entries"),
               warnings=receipt.get("warnings") or [],
               # What the sandbox of each run was shown to be: the fetch run's work tree, and the two doors by their probes.
               shown={"workTree": (((run.get("network") or {}).get("alone")) or {}).get("workTree"),
                      "openDoor": ((run.get("network") or {}).get("door") or {}).get("enforced"),
                      "closedDoor": (((receipt.get("offline") or {}).get("network") or {}).get("door") or {}).get("enforced"),
                      "processes": (((receipt.get("offline") or {}).get("network") or {}).get("probe") or {}).get("processes"),
                      "sockets": (((receipt.get("offline") or {}).get("network") or {}).get("probe") or {}).get("sockets")},
               doorAsked=(receipt.get("fetch") or {}).get("doorAsked"), roundsAsked=[r.get("upstream") for r in rounds if r.get("upstream")])
    resolver = next((j["id"] for j in gate.view()["jobs"] if planned["key"] in ((j.get("labels") or {}).get("readiness") or [])), None)
    resolved, job = staged(gate, resolver), staged(gate, ((ready or withheld or {}).get("job") or {}).get("id"))
    if resolved:
        row["resolution"] = {"job": resolver, "status": resolved["status"], "usage": resolved.get("usage"),
                             "timing": {k: (resolved.get("timing") or {}).get(k) for k in ("queueWait", "elapsed")}}
    if job:
        steps = [{"name": s.get("name"), "status": s.get("status"), "exitCode": s.get("exitCode"), "seconds": s.get("wallSeconds"),
                  "tests": ((s.get("evidence") or [{}])[0] or {}).get("executed")} for s in job["steps"]]
        failed = [s["name"] for s in steps if s["status"] != "passed"]
        transplant = {**said_of(next((s for s in job["steps"] if s.get("name") == "transplant"), None)),
                      **transplant_tests(gate.repo / "verification/.state/results", job["id"])}
        row["job"] = {"id": job["id"], "status": job["status"], "steps": steps, "seconds": sum(s["seconds"] or 0 for s in steps),
                      "failedOn": failed, "transplant": transplant, "outcome": outcome_of(job["status"], failed, transplant)}
        row["job"]["asThen"] = bool(row["thenLast"]) and row["job"]["outcome"] == row["thenLast"]["outcome"]
    return row


def at_once(log: Path) -> dict:
    """How many resolution and case jobs the gate's runner had at work at once, from its own log: the most, and
    what it was told. `workers` is a ceiling, and what the runner sets aside for a job decides what fits under it."""
    running, most, told = set(), 0, None
    try:
        lines = log.read_text(errors="replace").splitlines()
    except OSError:
        return {"most": None, "runner": None}
    for line in lines:
        if line.startswith("runner:") and told is None:
            told = line[:200]
        found = re.match(r"(\S+): (started at|passed:|failed:|cancelled|error|out-of-memory|timed out)", line)
        if not found or "-pin-" in found.group(1):
            continue
        if found.group(2) == "started at":
            running.add(found.group(1))
            most = max(most, len(running))
        else:
            running.discard(found.group(1))
    return {"most": most, "runner": told}


def summary_of(rows: list) -> dict:
    """What a record's rows add up to. A function of the rows alone, so that a record can be summed again by the
    gate as it is now (`--summary RECORD`): the first record of the whole batch was written by a gate whose summary
    counted a case with no job nowhere, and a round that ended at its fetch as a run of the task."""
    built = [r for r in rows if r["level"] == "tests-run"]
    ready = [r for r in built if r["state"] == "ready"]
    named = lambda among: [r["case"] + " (" + r["part"] + ")" for r in among]      # noqa: E731
    total = lambda pick, among=built: round(sum(pick(r) or 0 for r in among), 1)       # noqa: E731
    count = lambda values: {str(value): values.count(value) for value in sorted(set(values), key=str)}     # noqa: E731
    outcome = lambda r: (r.get("job") or {}).get("outcome")       # noqa: E731
    last = lambda r: r.get("thenLast") or then_outcome(r.get("then") or {}) or {}       # noqa: E731  (a record older than `thenLast` has `then`)
    said = lambda r, where: (((r.get("job") if where == "job" else last(r)) or {}).get("transplant") or {}).get("said")       # noqa: E731
    # A run is counted by the seconds it took: a round that ended at its fetch, as a withheld case's last does, ran nothing.
    runs = lambda r: bool((r.get("seconds") or {}).get("fetchRun")) + sum(x is not None for x in (r.get("seconds") or {}).get("offline") or [])       # noqa: E731
    return {
        # `cases` and `ready` count every row, a case set up from released inputs among them; `built` counts the cases asked to be built.
        "cases": len(rows), "ready": sum(r["state"] == "ready" for r in rows), "withheld": named(r for r in rows if r["state"] != "ready"),
        "built": {"cases": len(built), "ready": len(ready), "withheld": named(r for r in built if r["state"] != "ready")},
        "jobs": count([outcome(r) or "none" for r in built]),
        "filesFetched": sum((r.get("fetch") or {}).get("files") or 0 for r in built), "filesReused": sum((r.get("fetch") or {}).get("reused") or 0 for r in built),
        "outsideFiles": sum(((r.get("fetch") or {}).get("outside") or {}).get("files") or 0 for r in built),
        "totals": {
            # A run of the task starts Gradle once for each step, and a case's task has two (its fix and its parent).
            "runsOfTheTask": int(total(runs)), "startsOfGradle": int(total(lambda r: runs(r) * ((r.get("toolStarts") or {}).get("perStart") or 0))),
            "fetchRunSeconds": total(lambda r: (r.get("seconds") or {}).get("fetchRun")),
            "offlineSeconds": total(lambda r: sum(x or 0 for x in (r.get("seconds") or {}).get("offline") or [])),
            "resolutionJobSeconds": total(lambda r: ((r.get("resolution") or {}).get("usage") or {}).get("wallSeconds")),
            "caseJobSeconds": total(lambda r: (r.get("job") or {}).get("seconds")),
            "bytesFetched": int(total(lambda r: (r.get("fetch") or {}).get("bytes"))), "testsExecuted": int(total(lambda r: r.get("testsExecuted"), ready))},
        # The same cases on 2026-11-27: how each one's first job ended, how its last did, and what its jobs took.
        "then": {
            "firstJobs": count([((r.get("then") or {}).get("first") or {}).get("status") or "none" for r in built]),
            "runsOfTheJob": count([len(r.get("then") or {}) for r in built]),
            "lastJobs": count([last(r).get("outcome") or "none" for r in built]),
            "jobSecondsOfEveryRun": total(lambda r: sum(run.get("seconds") or 0 for run in (r.get("then") or {}).values())),
            "sameOutcomeNow": sum(bool(outcome(r)) and outcome(r) == last(r).get("outcome") for r in built),
            "otherOutcomeNow": named(r for r in built if outcome(r) and outcome(r) != last(r).get("outcome")),
            "noJobNow": named(r for r in built if not r.get("job")),
            # The same end is not yet the same transplant: one that failed by its tests then and does not compile now passes both days.
            "transplantSaysOtherwiseNow": named(r for r in built if r.get("job") and said(r, "job") and said(r, "thenLast") and said(r, "job") != said(r, "thenLast")),
            "transplantNotRead": named(r for r in built if r.get("job") and not (said(r, "job") and said(r, "thenLast")))}}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--output", type=Path, help="where the gate's record is written")
    parser.add_argument("--summary", type=Path, help="run nothing: print what the rows of this record add up to, by the gate as it is now")
    parser.add_argument("--pins", default=PINS, help="the cases set up from the pins; all (every case the batch's table marks offline); or none")
    parser.add_argument("--name", default="sample", help="what the requests are named after: sample, or batch for the whole batch")
    parser.add_argument("--released", default=RELEASED, help="the case set up from released inputs, or none")
    parser.add_argument("--first-pass", default=FIRST_PASS, help="the cases set up from the first pass's state, or none")
    parser.add_argument("--signed", default=SIGNED, help="a case whose pins are pinned with those of the cases from the pins, for its signature, or none")
    parser.add_argument("--workers", type=int, default=4, help="jobs at once in the throwaway repository's runner")
    parser.add_argument("--job-memory", type=int, default=7, help="GiB the throwaway repository's runner sets aside for one build (its isolation is none: "
                        "the figure schedules, and the limit that holds is this gate's own job's)")
    parser.add_argument("--work", type=Path)
    parser.add_argument("--wait", type=float, default=10800)
    args = parser.parse_args(argv)
    if args.summary:
        print(json.dumps(summary_of(json.loads(args.summary.read_text())["rows"]), indent=2))
        return 0
    if not args.output:
        parser.error("--output FILE is where the record goes")
    listed = lambda value: [] if value in ("", "none") else value.split(",")          # noqa: E731
    cache, gates = Path(CACHE).expanduser(), Path.home() / ".cache/in-the-loop/readiness-gates"
    table = {line.split("\t")[0]: line.rstrip("\n").split("\t") for line in (cache / "scripts/cases.tsv").read_text().splitlines() if line.strip()}
    pins = {row[0]: {"pr": row[1], "parent": row[2], "fix": row[3]} for row in (line.split("\t") for line in (cache / "scripts/pins.tsv").read_text().splitlines() if line.strip())}
    offline = [case for case in table if table[case][4] == "offline"]
    from_pins = offline if args.pins == "all" else listed(args.pins)
    work = args.work or gates / (dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"-setup-{args.name}")
    work.mkdir(parents=True, exist_ok=True)
    full, late = (gates / "s-full-mirror").as_uri() + "/", (gates / "s-setup-mirror").as_uri() + "/"
    # A runner sets aside a job's limit, which without one named is one and a half times its estimate: the sample
    # was given three workers so and ran two builds at a time, and the first run of the whole batch four and three.
    # The limit is named, and equal to the estimate, so that `--workers` is how many builds run at a time.
    RESOURCES.update(memory=f"{args.job_memory}G", memoryLimit=f"{args.job_memory}G")
    settings = {"isolation": "none", "workers": args.workers, "cpus": 4.0 * args.workers, "memory": f"{args.job_memory * args.workers + 2}G",
                "job_memory_max": f"{args.job_memory + 2}G",
                "memory_floor": "0", "keep_workdirs": "never", "poll_seconds": 3, "link": [], "after_collect": [],
                "fetch_allow": []}        # no outside source: both requests resolve from folders of this machine
    gate = readiness_gate.Gate(work, {}, [], {}, settings)
    record = {"schema": "itl-s-setup-sample/v1", "startedAt": readiness_gate.now(), "work": str(work),
              "name": args.name, "asked": {"pins": from_pins, "released": listed(args.released), "firstPass": listed(args.first_pass)},
              "batch": {"rows": len(table), "offline": len(offline), "online": [case for case in table if case not in offline],
                        "noRow": [case for case in sorted(pins) if case not in table]},
              "settings": {k: settings[k] for k in ("workers", "cpus", "memory", "fetch_allow")} | {"aBuild": dict(RESOURCES)},
              "reusedFrom20261127": ["scripts/cases.tsv (each case's jar projects and landed test classes)", "scripts/*.init.gradle (the batch's init scripts)"]}
    memory = Memory()
    memory.start()
    try:
        by_rounds = {}
        try:
            was = json.loads((ROOT / BY_ROUNDS).read_text())
            by_rounds = {r["case"]: {"rounds": len(r["readiness"]["rounds"]), "state": r["readiness"]["state"],
                                     "offlineSecondsThatFailed": round(sum(x["offlineSeconds"] or 0 for x in r["readiness"]["rounds"] if x["result"] != "passed"), 1),
                                     "offlineSecondsThatPassed": round(sum(x["offlineSeconds"] or 0 for x in r["readiness"]["rounds"] if x["result"] == "passed"), 1),
                                     "fetch": r["readiness"]["fetch"], "job": (r.get("consumer") or {}).get("status") if isinstance(r.get("consumer"), dict) else None,
                                     "outcome": r.get("outcome")} for r in was["rows"]}
            record["byRounds"] = {"record": BY_ROUNDS, "summary": was["summary"]}
        except (OSError, ValueError, KeyError) as e:
            record["byRounds"] = {"record": BY_ROUNDS, "unread": f"{type(e).__name__}: {e}"}
        if listed(args.first_pass):
            gate.check("the measurement by rounds of 2026-11-28 was read, for the cases it is compared with", all(case in by_rounds for case in listed(args.first_pass)),
                       record["byRounds"].get("unread") or sorted(by_rounds))
        parts = []
        if args.pins == "all":
            gate.check("every case the batch's table marks offline is asked for, from its pins", len(from_pins) == len(offline) >= 40 and
                       all(case in pins for case in from_pins), {**record["batch"], "asked": len(from_pins)})
        if from_pins or listed(args.released):
            record["fullMirror"] = made = control.mirror(cache, gates / "s-full-mirror", everything=True)
            gate.check("the upstream of the cases from the pins is every module version the S cache holds, each file under the SHA-1 Gradle filed it by",
                       made["modules"] > 3000 and not made["misfiled"], {**made, "misfiled": made["misfiled"][:5]})
            parts.append(("pins", request("pins", from_pins, listed(args.released), table, pins, cache, full, [],
                                          [case for case in listed(args.signed) if case not in from_pins], args.name)))
        if listed(args.first_pass):
            record["lateMirror"] = made = control.mirror(cache, gates / "s-setup-mirror")
            unknown = control.unknown_then(cache)
            gate.check("the upstream of the cases from the first pass's state is the second pass's modules", made["modules"] > 1000 and not made["misfiled"],
                       {**made, "misfiled": made["misfiled"][:5], "descriptorsLeftOut": len(unknown)})
            parts.append(("first-pass", request("first-pass", listed(args.first_pass), [], table, pins, cache, late, unknown, name=args.name)))
        gate.build_repository([control.REL, "verification/merged-pr-links/s01-s50/maven-war/readiness_gate.py"])
        parts = [Part(gate, name, asked) for name, asked in parts]
        began = time.monotonic()
        gate.start_runner()
        for part in parts:
            part.pin()
        going = [part for part in parts if part.lock(1800)]
        record["pinSeconds"] = round(time.monotonic() - began, 1)
        for part in going:
            part.tasks()
        with_tasks = [part for part in going if part.said["tasks"]]
        waiting = lambda: all(r["state"] == "waiting" for part in with_tasks for r in part.rows())       # noqa: E731
        gate.until(waiting, "every case's job waits for its readiness", 300)
        gate.check("every case's job waits, and nothing is fetched before the admission", waiting() and not (gate.store / "pool").exists(),
                   sorted({r["state"] for part in with_tasks for r in part.rows()}))
        admitted = json.loads(gate.pipeline("resolve", "--json", "--by", "the gate, as the watcher", "--run-phase", "watcher").stdout)
        wanted = sum(len(part.said["tasks"]) for part in with_tasks)
        gate.check("one admission writes one resolution job for each case's request", len(admitted["written"]) == wanted and not admitted["skipped"],
                   {"written": len(admitted["written"]), "wanted": wanted, "skipped": admitted["skipped"]})
        gate.commit("admit the resolutions")
        gate.pipeline("nudge", check=False)
        gate.note(f"admitted {len(admitted['written'])} resolution job(s)")
        settled = lambda: all(r["state"] in ("finished", "blocked", "unschedulable", "invalid") for part in with_tasks for r in part.rows())      # noqa: E731
        gate.until(settled, "every case has a result or is blocked with its reason", args.wait)
        record["elapsedSeconds"] = round(time.monotonic() - began, 1)
        gate.stop_runner()
        record["parts"], rows = {}, []
        record["rows"] = rows       # filled as it is read: what stops the reading leaves the rows read so far
        for part in going:
            document = part.record()
            lock = json.loads((gate.repo / part.asked["folder"] / "input-lock.json").read_text())
            page = (gate.repo / part.asked["folder"] / "SETUP.md").read_text()
            signatures = {}
            for entry in lock["entries"]:
                if entry["kind"] == "revision":
                    state = entry["signature"]["state"]
                    signatures[state] = signatures.get(state, 0) + 1
            tools = [{k: e.get(k) for k in ("id", "kind", "pinnedBy", "sha256")} | {"buildPins": (e.get("wrapperOf") or {}).get("buildPins")}
                     for e in lock["entries"] if e["kind"] == "gradle-distribution"]
            record["parts"][part.name] = {"batch": part.batch, "request": part.path, "check": part.said.get("check"), "pinJobs": part.said.get("pinJobs"),
                                          "lock": {"state": lock["state"], "entries": len(lock["entries"]), "signatures": signatures, "gradle": tools,
                                                   "released": [{k: e.get(k) for k in ("id", "coordinates")} | {"evidence": {k: e["evidence"][k] for k in ("revision", "matched", "of")}}
                                                                for e in lock["entries"] if e["kind"] == "released-input"]},
                                          "record": {"ready": len(document["ready"]), "withheld": document["withheld"], "judgments": len(document["judgments"]),
                                                     "mayRelyOn": len(document["rely"]["may"]), "mayNotRelyOn": len(document["rely"]["mayNot"])}}
            sections = [title for title in ("What was asked", "What is ready, at which level, by which receipt", "What was withheld, and why",
                                            "The judgment calls, and by whom", "What a domain agent may and may not rely on") if f"### {title}" in page]
            asked_for = [c for c in part.asked["cases"] if c.get("tasks") or c.get("released")]
            gate.check(f"{part.name}: the setup record has its five sections, and accounts for every case something was asked for", len(sections) == 5 and
                       len({r["case"] for r in document["ready"]} | {w.get("case") for w in document["withheld"]} - {None}) == len(asked_for),
                       {"sections": sections, "ready": sorted({r["case"] for r in document["ready"]}), "withheld": sorted({w.get("case") or w.get("what") for w in document["withheld"]})})
            gate.check(f"{part.name}: no revision's signature fails, and each Gradle distribution a pin's wrapper names is pinned by a digest, with who says it",
                       not signatures.get("failed") and bool(tools) and all(t["pinnedBy"] and t["sha256"] for t in tools), {"signatures": signatures, "gradle": tools})
            for case in [c["case"] for c in part.asked["cases"] if c["case"] in listed(args.signed)]:
                found = {c["as"]: e["signature"] for e in lock["entries"] if e["kind"] == "revision" for c in e["cases"] if c["case"] == case}
                record["parts"][part.name]["lock"]["signed"] = {"case": case, "signatures": found}
                gate.check(f"{case}: the batch's one signed pin verifies with the keys its setup retained, and says by whom",
                           any(sig["state"] == "verified" and sig.get("signer") for sig in found.values()), found)
            for case in [c["case"] for c in part.asked["cases"] if c.get("tasks")]:
                try:
                    rows.append(case_row(gate, part, case, document, lock, by_rounds))
                except Exception as e:  # noqa: BLE001  (one case's row unread is that case's, and a check says so)
                    rows.append({"case": case, "part": part.name, "level": "tests-run", "state": "unread", "error": f"{type(e).__name__}: {e}"[:600]})
            for case in [c["case"] for c in part.asked["cases"] if c.get("released")]:
                matched = [e for e in lock["entries"] if e["kind"] == "released-input" and e["case"] == case]
                job = next((j for j in part.said.get("pinJobs") or [] if j["row"] == f"released-{case}"), {})
                raw = staged(gate, job.get("job")) or {}
                detail = None
                try:
                    detail = json.loads((gate.repo / "verification/.state/results" / job["job"] / "outputs" / part.asked["folder"] / f"released-{case}.json").read_text())
                except (OSError, ValueError, KeyError):
                    pass
                rows.append({"case": case, "part": part.name, "level": "released-input", "state": "ready" if matched else "withheld",
                             "released": [{"coordinates": c["coordinates"], "state": c.get("state"), "matched": c["matched"], "of": c["of"],
                                           "differs": [f["path"] for f in c["files"] if not f["matches"]]} for c in (detail or {}).get("candidates") or []],
                             "job": {"id": job.get("job"), "status": raw.get("status")}, "then": control.first_jobs(case)})
                gate.check(f"{case}: set up from released inputs, by blob id, or withheld with the files that differ; never as a build",
                           bool(detail) and (bool(matched) or any(c.get("state") in ("partial", "no-match") for c in detail["candidates"])),
                           rows[-1]["released"])
        built = [r for r in rows if r["level"] == "tests-run"]
        gate.check("every case's row was read from its receipt and its jobs' results", not any(r["state"] == "unread" for r in built),
                   [{k: r.get(k) for k in ("case", "part", "error")} for r in built if r["state"] == "unread"])
        ready = [r for r in built if r["state"] == "ready"]
        gate.check("every case asked to be built comes ready from what the machine holds: none is withheld", bool(built) and len(ready) == len(built),
                   [{k: r.get(k) for k in ("case", "part", "state", "stage", "outcome", "why")} for r in built if r["state"] != "ready"] or f"{len(ready)} of {len(built)}")
        for name in ("pins", "first-pass"):
            mine = [r for r in built if r["part"] == name]
            if not mine:
                continue
            good = [r for r in mine if r["state"] == "ready"]
            gate.check(f"{name}: a case came ready, and its job ran its tests on the prepared inputs (the gate exercised something)",
                       any((r.get("testsExecuted") or 0) > 0 and (r.get("job") or {}).get("status") in ("passed", "failed") for r in good),
                       [{k: r.get(k) for k in ("case", "state", "testsExecuted")} | {"job": (r.get("job") or {}).get("outcome")} for r in mine])
            gate.check(f"{name}: every case is ready, or withheld with a stage and an outcome that names what it lacks",
                       all(r["state"] == "ready" or (r.get("stage") and r.get("outcome")) for r in mine),
                       [{k: r.get(k) for k in ("case", "state", "stage", "outcome", "why")} for r in mine if r["state"] != "ready"])
            gate.check(f"{name}: two starts of the build tool for each pin of a ready case (one fetch run, one offline run)",
                       bool(good) and all(r["starts"] == {"fetchRun": 1, "offline": 1} for r in good),
                   [{"case": r["case"], "starts": r.get("starts")} for r in good if r["starts"] != {"fetchRun": 1, "offline": 1}] or f"{len(good)} of {len(good)}")
        gate.check("nothing was asked of a repository outside the machine, by any case: no file, and no question a door's upstream put",
                   all((r.get("fetch") or {}).get("outside") in ({"files": 0, "bytes": 0}, None) and not r.get("outside")
                       and not (r.get("doorAsked") or {}).get("outside") for r in built),
                   [{"case": r["case"], "part": r["part"], "outside": (r.get("fetch") or {}).get("outside"), "doorAsked": r.get("doorAsked")} for r in built])
        gate.check("each ready case's runs were alone: the fetch run's work tree thrown away, both doors shown by a probe, no process or socket of the host's in sight",
                   bool(ready) and all((r["shown"]["workTree"] or "").startswith("read as it is") and r["shown"]["openDoor"] is True and r["shown"]["closedDoor"] is True
                                       and (r["shown"]["processes"] or 99) <= 3 and r["shown"]["sockets"] == [] for r in ready),
                   [{"case": r["case"], "part": r["part"], **r["shown"]} for r in ready])
        gate.check("no case's job failed for want of an input: a job that failed, failed on the transplant alone, whose own Gradle ran through",
                   all((r.get("job") or {}).get("outcome") in ("passed", "failed on the transplant alone") for r in ready),
                   [{"case": r["case"], "part": r["part"], "job": (r.get("job") or {}).get("outcome"), "transplant": (r.get("job") or {}).get("transplant")}
                    for r in ready if (r.get("job") or {}).get("outcome") != "passed"])
        gate.check("each ready case's job ends as its last job of 2026-11-27 did: passed, or failed on the transplant alone",
                   bool(ready) and all((r.get("job") or {}).get("asThen") for r in ready),
                   [{"case": r["case"], "part": r["part"], "job": (r.get("job") or {}).get("outcome"), "then": (r.get("thenLast") or {}).get("outcome"),
                     "thenRun": (r.get("thenLast") or {}).get("run")} for r in ready if not (r.get("job") or {}).get("asThen")] or f"{len(ready)} of {len(ready)}")
        first = [r for r in built if r["part"] == "first-pass"]
        if first:
            was = [r["byRounds"] for r in first if r.get("byRounds")]
            gate.check("from the first pass's state, every case that came ready by rounds comes ready through the door",
                       all(r["state"] == "ready" for r in first if (r.get("byRounds") or {}).get("state") == "ready"),
                       [{"case": r["case"], "state": r["state"], "byRounds": (r.get("byRounds") or {}).get("rounds")} for r in first])
            record["comparison"] = {
                "cases": len(first), "byRounds": {"rounds": sum(w["rounds"] for w in was), "medianRounds": statistics.median([w["rounds"] for w in was]) if was else None,
                                                  "offlineSecondsThatFailed": round(sum(w["offlineSecondsThatFailed"] for w in was), 1),
                                                  "offlineSecondsThatPassed": round(sum(w["offlineSecondsThatPassed"] for w in was), 1)},
                "throughTheDoor": {"fetchRuns": sum(bool((r.get("starts") or {}).get("fetchRun")) for r in first),
                                   "offlineRuns": sum((r.get("starts") or {}).get("offline") or 0 for r in first),
                                   "fetchRunSeconds": round(sum((r.get("seconds") or {}).get("fetchRun") or 0 for r in first), 1),
                                   "offlineSecondsThatPassed": round(sum((r["seconds"]["offline"] or [0])[-1] or 0 for r in first if r["state"] == "ready"), 1),
                                   "offlineSecondsThatFailed": round(sum(sum(x or 0 for x in r["seconds"]["offline"][:-1 if r["state"] == "ready" else None])
                                                                         for r in first if r.get("seconds")), 1)}}
        record["summary"] = summary_of(rows)
    except Exception as e:  # noqa: BLE001  (the record says what stopped it)
        gate.check("the gate ran to its end", False, f"{type(e).__name__}: {e}"[:1500])
    finally:
        record["memory"] = memory.seen()
        gate.stop_runner()
        record["atOnce"] = at_once(work / "runner.log")
    return readiness_gate.conclude(gate, record, work, args.output)


if __name__ == "__main__":
    sys.exit(main())
