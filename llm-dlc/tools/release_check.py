#!/usr/bin/env python3
"""Does it still happen in the newest release? A case's own program runs again, on the published JARs.

    python3 factory result check CASE ...                         one job, for cases whose own job has returned
    python3 llm-dlc/tools/release_check.py fetch FOLDER CASE ...  its first step gets the JARs through the machine's fetch queue
    python3 llm-dlc/tools/release_check.py run FOLDER CASE ...    its second step runs the programs, without a network

The published JARs take the place of what setup built. Every other JAR stays as it was tested, except a snapshot: nobody
can depend on one, so the newest release of the same line takes its place. The case's controls then say whether the
comparison holds, and the pull request's own claim says whether the release has the change at all.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
for place in (ROOT, ROOT / "jobs", ROOT / "examples/tools", ROOT / "llm-dlc/tools"):
    if str(place) not in sys.path:
        sys.path.append(str(place))
from factory.base.problem import Problem  # noqa: E402
import held_results  # noqa: E402

SCHEMA = "release-check/v1"
CARDS = "verification/upstream-projects.json"
CENTRAL = "https://repo.maven.apache.org/maven2/"
BUILT = re.compile(r"(?P<artifact>.+?)-(?P<version>\d[\w.]*?(?:-(?:alpha|beta|rc|m)[\w.]*)*(?:-SNAPSHOT|-\d{8}\.\d{6}-\d+)?)"
                   r"(?:-(?P<classifier>tests|test-fixtures))?\.jar", re.I)
STABLE = re.compile(r"\d+(\.\d+)*([.-](Final|RELEASE|GA|jre))?", re.I)
UNRELEASED = re.compile(r"-SNAPSHOT|-\d{8}\.\d{6}-\d+|[.-](M|RC|alpha|beta)[-.]?\d*$", re.I)
SNAPSHOT = re.compile(r"-SNAPSHOT|-\d{8}\.\d{6}-\d+$", re.I)
DATED = re.compile(r"-\d{8}\.\d{6}-\d+(?=[-.])")    # how a repository names one snapshot. A build calls it SNAPSHOT
CONTROLS = ("control", "preservation")
PROGRAM = re.compile(r"report/[A-Z]\w*\.java")    # what a report shows: one file, run with the published JARs alone
SAID = 4000                                      # characters of its output that a report quotes at most


# -- What decides: plain functions on plain data.


def numbers(version: str) -> tuple[int, ...]:
    """The version's leading numbers: 7.1.0-M2 is (7, 1, 0)."""
    return tuple(int(part) for part in re.match(r"[\d.]*", version)[0].split(".") if part)


def newest(versions, like: str, line: int = 0) -> str | None:
    """The newest stable one of VERSIONS, or the newest of any kind where a project has no stable one yet. LINE says how
    many leading numbers it shares with the version LIKE. Some projects once numbered by date, so a date only follows a date."""
    dated = lambda version: numbers(version)[:1] > (9999,)
    fitting = [v for v in versions if numbers(v) and dated(v) == dated(like) and numbers(v)[:line] == numbers(like)[:line] and not SNAPSHOT.search(v)]
    return max([v for v in fitting if STABLE.fullmatch(v)] or fitting, key=lambda v: (numbers(v), [int(n) for n in re.findall(r"\d+", v)]), default=None)


def group_of(card: dict, name: str) -> str | None:
    """The Maven group a project publishes the JAR called NAME under: one for all, or by the longest beginning of its name.
    Jackson 3 left the group of Jackson 2, so a beginning may go into the version."""
    groups = card.get("group")
    if not isinstance(groups, dict):
        return groups
    return next((groups[start] for start in sorted(groups, key=len, reverse=True) if name.startswith(start)), None)


def swapped(entries: list[dict], card: dict, release: str, versions) -> list[dict]:
    """The class path of the release, entry by entry. Each of ENTRIES has a `file`, its `sha256`, whether it is the project's
    `own`, and its `coordinates` where they are known. VERSIONS(group, artifact) lists what is published."""
    out = []
    for entry in entries:
        name = Path(entry["file"]).name
        named = BUILT.fullmatch(name)
        if entry["own"] and named and (group := entry.get("group") or group_of(card, name)):
            out.append({**entry, "use": [group, named["artifact"], release, named["classifier"] or ""]})
        elif entry["own"]:
            out.append({**entry, "without": "nobody has written down the group its project publishes it under"})
        elif entry.get("coordinates") and UNRELEASED.search(version := entry["coordinates"].split(":")[2]):
            group, artifact = entry["coordinates"].split(":")[:2]
            known = versions(group, artifact)
            instead = newest(known, version, 2) or newest(known, version, 1) or newest(known, version)
            out.append({**entry, "use": [group, artifact, instead, ""]} if instead else {**entry, "without": "it was never released"})
        else:
            out.append({**entry, "keep": True})
    return out


def standing(claims: list[dict], tested: dict, released: dict) -> dict:
    """What the release says about each of CLAIMS. TESTED[claim] has the outcome on `parent` and `fix`, RELEASED[claim] the
    outcome there or a `problem`. The controls decide whether it can be compared, the intent whether the change is in it."""
    role = {claim["id"]: str(claim.get("role")).strip().lower() for claim in claims}
    both = {name: seen for name, seen in tested.items() if {"parent", "fix"} <= seen.keys()}
    controls = [name for name, seen in both.items() if role.get(name) in CONTROLS and seen["parent"] == seen["fix"]]
    broken = [name for name in controls if released.get(name) != both[name]["fix"]]
    intent = [name for name, seen in both.items() if role.get(name) == "intent" and seen["parent"] != seen["fix"]]
    sides = {side: bool(intent) and all(released.get(name) == both[name][side] for name in intent) for side in ("parent", "fix")}
    # A control can change between parent and merge or be available only on the merged side.
    # In either case an unrelated stable control cannot establish this claim's comparison.
    specific = {c["id"]: c["control"] for c in claims if c.get("control") and role[c["id"]] not in CONTROLS}
    said, unavailable = {}, {}
    for name, seen in tested.items():
        now = released.get(name) or {"problem": "not run"}
        control = specific.get(name)
        if control and ("fix" not in tested.get(control, {}) or control not in released
                        or released[control] != tested[control]["fix"] or "problem" in released[control]):
            unavailable[name] = control
            said[name] = "not comparable"
        elif "problem" in now or "fix" not in seen:
            said[name] = "not comparable"
        elif now == seen.get("fix"):
            said[name] = "same"
        else:
            said[name] = "as before the change" if now == seen.get("parent") else "different"
    return {"comparable": bool(controls) and not broken, "controls": controls, "broken": broken,
            "hasChange": True if sides["fix"] else False if sides["parent"] else None, "claims": said,
            **({"unavailableControl": unavailable} if unavailable else {})}


def worded(standing: dict, claim: str, version: str) -> str:
    """One claim's answer in words."""
    said = standing["claims"].get(claim, "not comparable")
    if not standing["comparable"]:
        why = f"its controls {', '.join(standing['broken'])} behave differently there" if standing["broken"] else "the case has no control that could show it"
        return f"can't be compared with {version}: {why}"
    if control := standing.get("unavailableControl", {}).get(claim):
        return f"can't be compared with {version}: control {control} is missing or differs from the tested change"
    if said == "same":
        return f"still happens in {version}"
    if said == "as before the change" and standing["hasChange"] is False:
        return f"{version} does not have the change yet"
    return {"as before the change": f"{version} behaves as before the change", "different": f"{version} behaves differently",
            "not comparable": f"could not be run on {version}"}[said]


# -- What a case left behind.


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load(path: Path):
    return json.loads(path.read_bytes())


def card_of(root: Path, url: str) -> dict:
    owner, name = url.split("/")[3:5]
    return load(root / CARDS)["projects"].get(f"{owner}/{name}".lower(), {})


def last_job(root: Path, case: str, plan: dict) -> str:
    """The job that measured CASE last: from its folder, or from its batch while its result is on another line."""
    if runs := sorted((root / case / "runs").glob("*/observations.json")):
        return runs[-1].parent.name
    batch = plan.get("verificationBatch") or {}
    path = root / "verification/batches" / f"{batch.get('name')}.json"
    history = load(path)["rows"].get(batch.get("row"), {}).get("history") if path.is_file() else None
    if not history:
        raise Problem(f"{case}: its own job has not measured anything yet")
    return history[-1]["job"]


def run_folder(root: Path, case: str, job: str) -> Path:
    """Where JOB's records of CASE are: in the case, or in the result this job was given as an input."""
    from records import layout
    places = [root / case, *(root / layout.result_rel(job, shape) / "outputs" / case for shape in ("flat", "shards"))]
    found = next((place / "runs" / job for place in places if (place / "runs" / job / "observations.json").is_file()), None)
    if not found:
        raise Problem(f"{case}: the records of {job} are not here")
    return found


def tested(root: Path, case: str, job: str) -> dict:
    """What JOB ran for CASE: the plan, the program, the class path of the merged side and what every claim gave."""
    folder, run = root / case, run_folder(root, case, job)
    plan, runtime = load(folder / "plan.json"), load(run / "runtime.json")
    outcomes = defaultdict(dict)
    for deployment in load(run / "observations.json")["deployments"].values():
        for row in deployment["observations"]:
            outcomes[row["id"]][row["side"]] = row["outcome"]
    # A later assessment uses the setup of the comparison it belongs to.
    setup = next((load(place / "handoff.json") for place in (folder, *folder.parents) if (place / "handoff.json").is_file()), {})
    built, groups, coordinates = set(), {}, {}
    for output in (o for task in setup.get("tasks") or [] for o in task.get("outputs") or [] if isinstance(o.get("contents"), dict)):
        for jar in output["contents"].get("jars") or []:
            built |= {jar.get("sha256"), jar["name"]}
            for member in jar.get("members") or {}:
                if found := re.fullmatch(r"META-INF/maven/([^/]+)/([^/]+)/pom\.properties", member):
                    groups[jar["name"], found[2]] = found[1]
        scopes = output["contents"].get("runtime")
        for scope in scopes.values() if isinstance(scopes, dict) else ():
            for entry in [*scope["entries"], *(e for more in (scope.get("scopes") or {}).values() for e in more["entries"])]:
                if entry["kind"] == "module":
                    coordinates[entry["sha256"]] = entry["coordinates"]
    entries = {}
    for name, deployment in runtime["deployments"].items():
        entries[name] = rows = []
        for file in deployment["classpath"]["fix"]:
            sha, jar = runtime["sha256"][file], Path(file).name
            known, named = coordinates.get(sha), BUILT.fullmatch(jar)
            own = not known and (sha in built or jar in built or "SNAPSHOT" in jar)
            rows.append({"file": file, "sha256": sha, "own": own, **({"coordinates": known} if known else {}),
                         **({"group": groups[jar, named["artifact"]]} if named and (jar, named["artifact"]) in groups else {})})
    return {"case": case, "job": job, "plan": plan, "asset": plan["route"]["asset"], "runtime": runtime, "entries": entries, "tested": dict(outcomes),
            "bundles": [task["receiptKey"] for task in setup.get("tasks") or [] if task.get("receiptKey")]}


# -- The first step: the JARs.


class Published:
    """Files of Maven Central, through the machine's one fetch queue, its checks and its pool (jobs/readiness.py)."""

    def __init__(self, folder: Path):
        import readiness
        self.readiness, self.staging, self.known = readiness, folder / "staging", {}
        self.staging.mkdir(parents=True, exist_ok=True)
        # A job may have been given another home, and the store is this machine's.
        home = Path(pwd.getpwuid(os.getuid()).pw_dir)
        self.store = readiness.Store(Path(os.environ.get("ITL_READINESS_STORE") or home / ".cache/in-the-loop/readiness"))

    def file(self, path: str, changing=False) -> Path | None:
        try:
            self.readiness.fetch_file(CENTRAL + path, self.staging, path, [CENTRAL], self.store, changing=changing)
        except self.readiness.Withheld as error:
            if error.outcome == "absent":
                return None
            raise Problem(f"Maven Central did not give {path}: {error}") from None
        return self.staging / path

    def versions(self, group: str, artifact: str) -> list[str]:
        key = f"{group.replace('.', '/')}/{artifact}"
        if key not in self.known:
            index = self.file(f"{key}/maven-metadata.xml", changing=True)
            self.known[key] = re.findall(r"<version>([^<\s]+)</version>", index.read_text().partition("<versions>")[2]) if index else []
        return self.known[key]

    def jar(self, group: str, artifact: str, version: str, classifier: str) -> Path | None:
        name = f"{artifact}-{version}{'-' + classifier if classifier else ''}.jar"
        return self.file(f"{group.replace('.', '/')}/{artifact}/{version}/{name}")

    def prepared(self, keys: list[str], built=False) -> dict[str, list[Path]]:
        """Every JAR of these bundles by its name, and the ones the setup BUILT and kept. `kept` checks the bytes again."""
        found, folders = defaultdict(list), [self.store.bundle(key) / "m2" for key in dict.fromkeys(keys)]
        if built:
            import storage
            outputs = [row for key in dict.fromkeys(keys) for row in ((self.store.receipt(key) or {}).get("offline") or {}).get("outputs") or []]
            folders += [storage.host_path(row["tree"]["kept"]) for row in outputs if row.get("path") == "artifacts" and (row.get("tree") or {}).get("kept")]
        for folder in folders:
            for place, _, names in os.walk(folder):
                for name in names:
                    if name.endswith(".jar"):
                        found[DATED.sub("-SNAPSHOT", name)].append(Path(place) / name)
        return found


def kept(entry: dict, prepared: dict, published) -> Path | None:
    """The bytes of a dependency as it was tested: from the case's own bundle, or by its coordinates."""
    def here(path):
        if path is not None:
            with path.open("rb") as source:
                return hashlib.file_digest(source, "sha256").hexdigest() == entry["sha256"]
        return False

    name = DATED.sub("-SNAPSHOT", Path(entry["file"]).name)
    if found := next(filter(here, prepared.get(name, ())), None):
        return found
    if len(parts := entry.get("coordinates", "").split(":")) == 3 and here(path := published.jar(*parts, "")):
        return path
    return None


def laid(jar: Path, folder: Path) -> tuple[str, str]:
    """Return the path and digest of the same bytes, even when reusing an earlier staged JAR."""
    data = jar.read_bytes()
    sha = digest(data)
    place = folder / "jars" / sha[:16] / jar.name
    place.parent.mkdir(parents=True, exist_ok=True)
    if place.exists():
        with place.open("rb") as staged:
            if hashlib.file_digest(staged, "sha256").hexdigest() != sha:
                raise Problem(f"the staged copy of {jar.name} differs from the selected JAR")
    else:
        from cache_files import atomic_write
        atomic_write(place, data)
    return place.relative_to(folder).as_posix(), sha


def as_tested(source: dict, published, folder: Path) -> dict | None:
    """The class path of the merge itself, if this machine still has every JAR of it. A program needs it as long as no
    release has the change."""
    prepared = published.prepared(source["bundles"], built=True)
    found = {name: [kept(entry, prepared, published) for entry in entries] for name, entries in source["entries"].items()}
    return {name: [laid(jar, folder)[0] for jar in jars] for name, jars in found.items()} if all(map(all, found.values())) else None


def prepare(source: dict, card: dict, published, folder: Path, line: int = 0) -> dict:
    """Choose the release and lay its class path in FOLDER. The answer says what every entry became."""
    own = [entry for rows in source["entries"].values() for entry in rows if entry["own"]]
    first = next(((entry, named) for entry in own if (named := BUILT.fullmatch(Path(entry["file"]).name))), None)
    if not first:
        raise Problem("no JAR here says which published one it is")
    entry, named = first
    group = entry.get("group") or group_of(card, Path(entry["file"]).name)
    if not group:
        raise Problem(f"write down the Maven group its project publishes {named['artifact']} under, in {CARDS}")
    version = newest(published.versions(group, named["artifact"]), named["version"], line)
    if not version:
        raise Problem(f"{group}:{named['artifact']} has no release")
    prepared, notes, paths, used = published.prepared(source["bundles"]), [], {}, {}
    for name, entries in source["entries"].items():
        paths[name] = []
        for row in swapped(entries, card, version, published.versions):
            jar = published.jar(*row["use"]) if "use" in row else kept(row, prepared, published) if "keep" in row else None
            if jar is None:
                paths[name].append(None)
                notes.append(f"without {Path(row['file']).name}: " + row.get("without", f"{':'.join(filter(None, row['use']))} is not published"
                                                                             if "use" in row else "its bytes are not on this machine"))
                continue
            path, sha = laid(jar, folder)
            paths[name].append(path)
            if "use" in row:
                used[":".join(filter(None, row["use"]))] = sha
    return {"release": version, "was": named["version"], "artifact": f"{group}:{named['artifact']}", "jars": used, "paths": paths, "notes": sorted(set(notes))}


# -- The second step: the program.


def observed(root: Path, source: dict, paths: dict, folder: Path, work: Path) -> dict:
    """Every question of the case on the class path PATHS, by claim: its outcome, or the problem that stopped it."""
    from targets import public_comparison, upgrade_replay
    asset, runtime, said = root / source["asset"], source["runtime"], {}
    jdk = Path(pwd.getpwuid(os.getuid()).pw_dir) / ".sdkman/candidates/java" / runtime["jdk"]
    if digest((jdk / "release").read_bytes()) != runtime["jdkReleaseSha256"]:
        raise Problem(f"the JDK {runtime['jdk']} is not the one the case was tested on")
    programs = [upgrade_replay.LAUNCHER, *sorted((asset / "caller").rglob("*.java")), *sorted((asset / "adapters/fix").rglob("*.java"))]
    for name, deployment in runtime["deployments"].items():
        questions = [q for q in load(asset / "comparison.json")["questions"] if q.get("deployment", name) == name and "fix" not in q.get("omit", {})]
        if unsupported := {"service", "sourceSlice", "upstreamTestInputs", "kotlinCompiler", "overlayPackages"} & deployment.keys():
            said.update({q["id"]: {"problem": f"needs {', '.join(sorted(unsupported))}, which this check does not set up"} for q in questions})
            continue
        jars = [folder / path if path else None for path in paths[name]]
        classpath = os.pathsep.join(str(jar) for jar in jars if jar)
        classes = Path(tempfile.mkdtemp(prefix="classes-", dir=work))
        compiled = subprocess.run([jdk / "bin/javac", "-J-Xmx192m", "-g", "-proc:none", "-encoding", "UTF-8", *["-parameters"] * bool(deployment.get("parameterNames")),
                                   "-cp", classpath, "-d", classes, *programs], capture_output=True, text=True, timeout=120)
        if compiled.returncode:
            why = next((line.partition("error: ")[2] for line in compiled.stderr.splitlines() if "error: " in line), "javac failed")
            said.update({q["id"]: {"problem": f"the program does not compile on it: {why}"} for q in questions})
            continue
        for question in questions:
            trial = Path(tempfile.mkdtemp(dir=work))
            if (asset / "fixtures").is_dir():
                shutil.copytree(asset / "fixtures", trial / "fixtures")
            try:
                providers = {cls: jars[index] for cls, index in public_comparison.call_providers(question, deployment).items()}
                if gone := [cls for cls, jar in providers.items() if jar is None]:
                    raise ValueError(f"no published JAR has {gone[0]}")
                said[question["id"]] = public_comparison.observe(
                    jdk, os.pathsep.join([str(classes), classpath]), trial, "PublicCaller", question["args"], providers, label=question["id"],
                    open_modules=deployment.get("openModules", ()), expected=question["expected"].get("fix"),
                    file_encoding=deployment.get("fileEncoding", "UTF-8"), environment=public_comparison.deployment_environment(deployment))
            except (ValueError, OSError, subprocess.TimeoutExpired) as error:
                said[question["id"]] = {"problem": " ".join(str(error).replace(str(folder), "").replace(str(work), "").split())[:400]}
    return said


def program_path(root: Path, case: str, name) -> Path | None:
    """Read and run only a report source directly inside this case, without following links."""
    if not isinstance(name, str) or not PROGRAM.fullmatch(name) or Path(case).is_absolute() or ".." in Path(case).parts:
        return None
    path = root / case / name
    if path.is_file() and path.resolve() == root.resolve() / case / name:
        return path
    return None


def named_programs(root: Path, case: str) -> dict[str, str]:
    """The programs that CASE's judgments name, each with the claim it shows."""
    file = root / case / "judgments.json"
    said = load(file).get("results", []) if file.is_file() else []
    return {j["program"]: j["claim"] for j in said if program_path(root, case, j.get("program"))}


def shown(root: Path, source: dict, paths: dict, folder: Path, work: Path) -> dict:
    """What each of these programs prints on the class path PATHS, compiled and run by itself."""
    questions, out = {q["id"]: q for q in load(root / source["asset"] / "comparison.json")["questions"]}, {}
    jdk = Path(pwd.getpwuid(os.getuid()).pw_dir) / ".sdkman/candidates/java" / source["runtime"]["jdk"] / "bin"
    for name, claim in named_programs(root, source["case"]).items():
        program, here = root / source["case"] / name, Path(tempfile.mkdtemp(prefix="program-", dir=work))
        jars = paths.get(questions.get(claim, {}).get("deployment")) or next(iter(paths.values()))
        classpath = os.pathsep.join([str(here), *(str(folder / jar) for jar in jars if jar)])
        call = lambda *command: subprocess.run(command, cwd=here, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=60)
        try:
            built = call(jdk / "javac", "-J-Xmx192m", "-proc:none", "-encoding", "UTF-8", "-cp", classpath, "-d", here, program)
            ran = built if built.returncode else call(jdk / "java", "-Xmx512m", "-cp", classpath, program.stem)
        except subprocess.TimeoutExpired:
            out[name] = {"problem": "it did not end within a minute. A program that shows a hang has to stop by itself"}
            continue
        said = ran.stdout
        for place, word in ((here, "."), (program.parent, "."), (folder, "."), (Path.home(), "~")):
            said = said.replace(str(place), word)
        out[name] = {"problem": f"it does not compile: {said[:400]}"} if built.returncode else {"exit": ran.returncode, "output": said[:SAID].rstrip()}
    return out


def record(source: dict, prepared: dict, said: dict) -> dict:
    """What the case keeps: which release, how it was put together, what the program said there and what follows."""
    plan = source["plan"]
    return {"schema": SCHEMA, "url": plan["url"], "revisions": plan["revisions"], "job": os.environ.get("VERIFY_JOB_ID"), "of": source["job"],
            "at": datetime.now(timezone.utc).date().isoformat(), **{key: prepared[key] for key in ("artifact", "release", "was", "jars", "notes")},
            "observations": said, "standing": standing(plan["claims"], source["tested"], said)}


# -- The two steps of the job.


def parsed(named: str) -> tuple[str, str]:
    case, at, job = named.partition("@")
    if not at or not job:
        raise Problem("name each case with the job that measured it, as CASE@JOB")
    return case.rstrip("/"), job


def fetch(root: Path, folder: Path, cases: list[str]) -> int:
    # Keep staged downloads and readiness scratch separate from any earlier use of this folder.
    with tempfile.TemporaryDirectory(prefix="fetch-", dir=folder) as scratch:
        return _fetch(root, folder, cases, Published(Path(scratch)))


def _fetch(root: Path, folder: Path, cases: list[str], published) -> int:
    for number, (case, job) in enumerate(map(parsed, cases)):
        source = tested(root, case, job)
        card = card_of(root, source["plan"]["url"])
        try:
            answer = {"attempts": [prepare(source, card, published, folder)]}
            # The newest release can be too far from what was tested. The newest one of its own line is then the next best.
            first = answer["attempts"][0]
            if numbers(first["release"])[:2] != numbers(first["was"])[:2]:
                try:
                    if (near := prepare(source, card, published, folder, line=2))["release"] != first["release"]:
                        answer["attempts"].append(near)
                except Problem:
                    pass    # its own line has no release, and the first answer stands
        except Problem as error:
            answer = {"problem": str(error)}
        if named_programs(root, case):
            answer["tested"] = as_tested(source, published, folder)
        (folder / f"{number}.json").write_text(json.dumps(answer))
        print(case, answer.get("problem") or " and ".join(attempt["release"] for attempt in answer["attempts"]), flush=True)
    return 0


def run(root: Path, folder: Path, cases: list[str]) -> int:
    def one(numbered):
        number, (case, job) = numbered
        source, answer, chosen = tested(root, case, job), load(folder / f"{number}.json"), None
        if "problem" in answer:
            result = {"schema": SCHEMA, "url": source["plan"]["url"], "revisions": source["plan"]["revisions"], "job": os.environ.get("VERIFY_JOB_ID"),
                      "of": job, "at": datetime.now(timezone.utc).date().isoformat(), "problem": answer["problem"]}
        else:
            results = []
            for attempt in answer["attempts"]:
                with tempfile.TemporaryDirectory(prefix="release-") as work:
                    results.append(record(source, attempt, observed(root, source, attempt["paths"], folder, Path(work))))
                if results[-1]["standing"]["comparable"]:
                    break
            result = results[-1] if results[-1]["standing"]["comparable"] else results[0]
            chosen = answer["attempts"][results.index(result)]["paths"]
            if passed := [worded(r["standing"], "", r["release"]) for r in results if r is not result]:
                result["notes"] += passed
        # What a report shows: on the release, and on the merge while no release has the change.
        with tempfile.TemporaryDirectory(prefix="programs-") as work:
            ran = {where: shown(root, source, paths, folder, Path(work)) for where, paths in (("release", chosen), ("merge", answer.get("tested"))) if paths}
        if programs := named_programs(root, case):
            result["programs"] = {name: {"sha256": digest((root / case / name).read_bytes()), **{where: said[name] for where, said in ran.items()}}
                                  for name in programs}
        out = root / case / "runs" / os.environ["VERIFY_JOB_ID"] / "release.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
        return [f"{case}: {result['problem']}"] if "problem" in result else [
            f"{case} {claim}: {worded(result['standing'], claim, result['release'])}" for claim in result["standing"]["claims"]]
    with ThreadPoolExecutor(4) as pool:
        for lines in pool.map(one, enumerate(map(parsed, cases))):
            print("\n".join(lines), flush=True)
    return 0


# -- The job itself, and its answer.


def runnable(plan: dict) -> bool:
    """Whether the case supplies its own public caller for a release check."""
    return (plan.get("route") or {}).get("kind") == "public-comparison"


def job(root: Path, cases: list[str]) -> tuple[dict, list[str]]:
    """The job that checks CASES, and the jobs whose results it needs."""
    try:
        cases = list(dict.fromkeys((root / case).resolve().relative_to(root.resolve()).as_posix() for case in cases))
    except (OSError, ValueError):
        raise Problem("name a comparison folder in this checkout") from None
    if not cases or any(not case.startswith("verification/projects/") or "@" in case for case in cases):
        raise Problem("name a comparison folder under verification/projects")
    # Existing plans can predate the safety question. Active holds still cover their release checks.
    for case in cases:
        if why := held_results.before_a_job(root, case, {}):
            raise Problem(why[0])
    plans = {case: load(root / case / "plan.json") for case in cases}
    for case, plan in plans.items():
        if not runnable(plan):
            raise Problem(f"{case}: it has no program of its own that could run on a release")
    jobs = {case: last_job(root, case, plan) for case, plan in plans.items()}
    named = shlex.join(f"{case}@{jobs[case]}" for case in cases)
    entries = [load(root / case / "comparison.json").get("entry") for case in cases]
    tool, folder, many = "python3 llm-dlc/tools/release_check.py", "out/release-check", len(cases) > 1
    return {
        "schema": "itl-job/v2",
        "title": f"Newest release: {len(cases)} cases" if many else f"Newest release: {plans[cases[0]]['url']}",
        "description": "Run each case's own program, with its controls, on the newest published JARs, to say whether what the review found still happens there.",
        "purpose": "test", "workload": "generic", "labels": {"capability": ["public:jvm"]}, "requires": ["java", "javac"],
        **({"case": entries[0]} if not many and entries[0] else {}),
        "resources": {"cpus": 4 if many else 2, "memory": "4G" if many else "2G", "duration": "15m" if many else "5m"},
        "steps": [{"name": "Get the published JARs", "run": f"{tool} fetch {folder} {named}", "phase": "prepare", "network": "host"},
                  {"name": "Run the programs on them", "run": f"{tool} run {folder} {named}", "phase": "test", "network": "none"}],
        "outputs": [f"{case}/runs" for case in cases],
        "expected": "One release.json for each case: which release, what the program said there, and whether the controls let the two be compared.",
    }, [jobs[case] for case in cases if not (root / case / "runs" / jobs[case] / "observations.json").is_file()]


def latest(root: Path, case: str) -> dict | None:
    """The case's newest release check, or None."""
    found = sorted((root / case / "runs").glob("*/release.json"))
    return load(found[-1]) if found else None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("fetch", "run"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("cases", nargs="+", metavar="CASE@JOB")
    args = parser.parse_args(argv)
    args.folder.mkdir(parents=True, exist_ok=True)
    try:
        return {"fetch": fetch, "run": run}[args.step](ROOT, args.folder.resolve(), args.cases)
    except Problem as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
