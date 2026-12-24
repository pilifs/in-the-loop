#!/usr/bin/env python3
"""Does it still happen in the newest release? A case's own program runs again, on the published JARs.

    python3 factory result check CASE ...                         one job, for cases whose own job has returned
    python3 llm-dlc/tools/release_check.py fetch FOLDER CASE ...  its readiness chooses the releases and gets their JARs
    python3 llm-dlc/tools/release_check.py run FOLDER CASE ...    the job runs the programs on exactly those, without a network

The published JARs take the place of what setup built. Every other JAR stays as it was tested, except a snapshot: nobody
can depend on one, so the newest release of the same line takes its place. The case's controls then say whether the
comparison holds, and the pull request's own claim says whether the release has the change at all.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import contextlib
from datetime import datetime, timezone
import hashlib
import itertools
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
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
for place in (ROOT, ROOT / "jobs", ROOT / "examples/tools", ROOT / "llm-dlc/tools"):
    if str(place) not in sys.path:
        sys.path.append(str(place))
from factory.base.problem import Problem  # noqa: E402
import held_results  # noqa: E402

SCHEMA, CHOSEN = "release-check/v1", "chosen.json"
# Asked for last, and only when everything else was answered. A closed door that has it vouches for the rest: what it
# lacks was never published. Without it, a download that failed would look the same.
LAST = "junit/junit/4.13.2/junit-4.13.2.pom"
TOOL = "python3 llm-dlc/tools/release_check.py"
CARDS = "verification/upstream-projects.json"
CENTRAL = "https://repo.maven.apache.org/maven2/"
BUILT = re.compile(r"(?P<artifact>.+?)-(?P<version>\d[\w.]*?(?:-(?:alpha|beta|rc|m)[\w.]*)*(?:-SNAPSHOT|-\d{8}\.\d{6}-\d+)?)"
                   r"(?:-(?P<classifier>tests|test-fixtures))?\.jar", re.I)
STABLE = re.compile(r"\d+(\.\d+)*([.-](Final|RELEASE|GA|jre))?", re.I)
UNRELEASED = re.compile(r"-SNAPSHOT|-\d{8}\.\d{6}-\d+|[.-](M|RC|alpha|beta)[-.]?\d*$", re.I)
SNAPSHOT = re.compile(r"-SNAPSHOT|-\d{8}\.\d{6}-\d+$", re.I)
DATED = re.compile(r"-\d{8}\.\d{6}-\d+(?=[-.])")    # how a repository names one snapshot. A build calls it SNAPSHOT
CONTROLS = ("control", "preservation")
HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)    # a job's step has an empty home, and what it may read lies below this one
JDKS, BUNDLES = HOME / ".sdkman/candidates/java", HOME / ".cache/in-the-loop/readiness/bundles"
ALONE = re.compile(r"verification/noticed/[\w.-]+/[\w.-]+")    # what somebody noticed where no case has the JARs: a folder for each project
NAMED = re.compile(r"[\w.-]+:[\w.-]+(:\d[\w.-]*)?")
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


def called(entry: dict, card: dict) -> str:
    """The name of the JAR in ENTRY, or the one its project would give it where the card says that our own build is called otherwise."""
    name = Path(entry["file"]).name
    return card.get("called", {}).get(name, name)


def swapped(entries: list[dict], card: dict, release: str, versions) -> list[dict]:
    """The class path of the release, entry by entry. Each of ENTRIES has a `file`, its `sha256`, whether it is the project's
    `own`, and its `coordinates` where they are known. VERSIONS(group, artifact) lists what is published."""
    out = []
    for entry in entries:
        name = called(entry, card)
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


def without_a_case(case) -> str | None:
    """The folder CASE if it holds noticed things alone."""
    path = Path(case).as_posix()
    return path if ALONE.fullmatch(path) and ".." not in Path(path).parts else None


def by_name(root: Path, case: str, document: dict | None = None) -> dict:
    """What the programs of such a folder run on: its judgments.json names the JDK, and the JARs as Maven does."""
    file = root / case / "judgments.json"
    if document is None:
        document = load(file) if file.is_file() else {}
    about = document.get("about")
    if (not isinstance(about, dict) or set(about) != {"jdk", "jars"} or not isinstance(about["jdk"], str)
            or not re.fullmatch(r"[\w.+-]+", about["jdk"]) or about["jdk"] in (".", "..") or not about["jars"]
            or not isinstance(about["jars"], list) or not all(isinstance(jar, str) and NAMED.fullmatch(jar) for jar in about["jars"])):
        raise Problem(f'{case}/judgments.json needs "about": {{"jdk": A FOLDER OF {JDKS.name}, "jars": ["GROUP:ARTIFACT" for the newest release, "GROUP:ARTIFACT:VERSION", ...]}}')
    return about


def load(path: Path):
    return json.loads(path.read_bytes())


def plan_of(root: Path, case: str) -> dict:
    """The plan of CASE. A folder without a case has only its project."""
    if without_a_case(case):
        return {"url": "https://github.com/" + "/".join(Path(case).parts[2:]), "revisions": {}, "claims": []}
    return load(root / case / "plan.json")


def card_of(root: Path, url: str) -> dict:
    owner, name = url.split("/")[3:5]
    return load(root / CARDS)["projects"].get(f"{owner}/{name}".lower(), {})


def measuring_job(root: Path, case: str, plan: dict) -> str:
    """The job whose measurements count for CASE: the one its review cites. Before there is a review it is the last one,
    from its folder, or from its batch while its result is on another line."""
    review = root / case / "review.json"
    if review.is_file():
        # Attempts can cite an operational stop more often than the claims cite the measurement.
        doc, cited = load(review), Counter()
        for row in itertools.chain(doc.get("findings") or (), doc.get("claims") or ()):
            if not isinstance(row, dict):
                continue
            fix = (row.get("sides") or {}).get("fix") or {}
            receipt = (row.get("evidence") or {}).get("fix") or fix.get("receipt") or (row.get("freshObservation") or {}).get("receipt")
            if isinstance(receipt, str) and (match := re.fullmatch(r"runs/([^/]+)/observations[.]json", receipt)):
                cited[match[1]] += 1
        if cited:
            return cited.most_common(1)[0][0]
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


def setup_of(root: Path, case: str) -> dict:
    """The setup CASE was tested with. A later assessment uses the one of the comparison it belongs to."""
    folder = root / case
    return next((load(place / "handoff.json") for place in (folder, *folder.parents) if (place / "handoff.json").is_file()), {})


def jdk_of(setup: dict, name: str) -> Path:
    """Where the JDK called NAME lies: at the setup's own path, or with the others."""
    path = str((setup.get("jdk") or {}).get("path") or "")
    path = HOME / path[2:] if path.startswith("~/") else Path(path)
    return path if path.is_absolute() and path.name == name else JDKS / name


def held(root: Path, setup: dict) -> tuple[list[Path], list[Path]]:
    """Where this machine keeps what SETUP fetched, and what it built."""
    tasks = setup.get("tasks") or []
    receipts = [load(root / task["receipt"]) for task in tasks if task.get("receipt") and (root / task["receipt"]).is_file()]
    trees = [row.get("tree") or {} for receipt in receipts for row in (receipt.get("offline") or {}).get("outputs") or [] if row.get("path") == "artifacts"]
    return [BUNDLES / task["receiptKey"] for task in tasks if task.get("receiptKey")], [Path(tree["kept"]) for tree in trees if tree.get("kept")]


def tested(root: Path, case: str, job: str) -> dict:
    """What JOB ran for CASE: the plan, the program, the class path of the merged side and what every claim gave."""
    if without_a_case(case):
        about = by_name(root, case)
        return {"case": case, "job": job, "plan": plan_of(root, case), "names": about["jars"], "tested": {}, "jdk": JDKS / about["jdk"]}
    run = run_folder(root, case, job)
    plan, runtime = plan_of(root, case), load(run / "runtime.json")
    outcomes = defaultdict(dict)
    for deployment in load(run / "observations.json")["deployments"].values():
        for row in deployment["observations"]:
            outcomes[row["id"]][row["side"]] = row["outcome"]
    setup = setup_of(root, case)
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
            "held": held(root, setup), "jdk": jdk_of(setup, runtime["jdk"])}


# -- The JARs.


class Published:
    """Maven Central, through the door of the readiness this step runs behind (jobs/door.py). The door fetches, checks and
    keeps what is asked for, and later answers from that alone."""

    def __init__(self, folder: Path):
        self.door, self.folder, self.known, self.failed = os.environ.get("ITL_READINESS_DOOR"), folder, {}, False
        if not self.door:
            raise Problem("the published JARs come with a job's readiness: python3 factory result check CASE")
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def file(self, path: str) -> Path | None:
        place = self.folder / path
        if not place.is_file():
            try:
                with self.opener.open(self.door + urllib.parse.quote(path), timeout=1800) as answer:
                    data = answer.read()
            except OSError as error:
                if isinstance(error, urllib.error.HTTPError):
                    error.close()
                    if error.code in (404, 410):
                        return None
                self.failed = True
                raise Problem(f"Maven Central did not give {path}: {error}") from None
            place.parent.mkdir(parents=True, exist_ok=True)
            place.write_bytes(data)
        return place

    def whole(self) -> bool:
        """Whether every request was answered, by a file or by there being none."""
        return not self.failed and self.file(LAST) is not None

    def versions(self, group: str, artifact: str) -> list[str]:
        key = f"{group.replace('.', '/')}/{artifact}"
        if key not in self.known:
            index = self.file(f"{key}/maven-metadata.xml")
            self.known[key] = re.findall(r"<version>([^<\s]+)</version>", index.read_text().partition("<versions>")[2]) if index else []
        return self.known[key]

    def jar(self, group: str, artifact: str, version: str, classifier: str) -> Path | None:
        name = f"{artifact}-{version}{'-' + classifier if classifier else ''}.jar"
        return self.file(f"{group.replace('.', '/')}/{artifact}/{version}/{name}")


def prepared(source: dict, built=False) -> dict[str, list[Path]]:
    """Every JAR that the case's setup fetched, by its name, and the ones it BUILT and kept. `kept` checks the bytes."""
    fetched, made = source["held"]
    found = defaultdict(list)
    for folder in [*(bundle / "m2" for bundle in fetched), *(made if built else [])]:
        for place, _, names in os.walk(folder):
            for name in names:
                if name.endswith(".jar"):
                    found[DATED.sub("-SNAPSHOT", name)].append(Path(place) / name)
    return found


def kept(entry: dict, here: dict, published) -> Path | None:
    """The bytes of a dependency as it was tested: from HERE, the case's own setup, or by its coordinates."""
    def same(path):
        if path is None:
            return False
        with path.open("rb") as source:
            return hashlib.file_digest(source, "sha256").hexdigest() == entry["sha256"]

    name = DATED.sub("-SNAPSHOT", Path(entry["file"]).name)
    if found := next(filter(same, here.get(name, ())), None):
        return found
    if len(parts := entry.get("coordinates", "").split(":")) == 3 and same(path := published.jar(*parts, "")):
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
    here = prepared(source, built=True)
    found = {name: [kept(entry, here, published) for entry in entries] for name, entries in source["entries"].items()}
    return {name: [laid(jar, folder)[0] for jar in jars] for name, jars in found.items()} if all(map(all, found.values())) else None


def fetched(names: list[str], published, folder: Path) -> dict:
    """The class path of the JARs in NAMES, each without a version in its newest release. The first one is what it is about."""
    paths, used = [], {}
    for name in names:
        group, artifact, *version = name.split(":")
        version = version[0] if version else newest(published.versions(group, artifact), "0")
        jar = version and published.jar(group, artifact, version, "")
        if not jar:
            raise Problem(f"Maven Central has no {name}")
        path, used[f"{group}:{artifact}:{version}"] = laid(jar, folder)
        paths.append(path)
    artifact, _, version = next(iter(used)).rpartition(":")
    return {"release": version, "was": version, "artifact": artifact, "jars": used, "paths": {"": paths}, "notes": []}


def prepare(source: dict, card: dict, published, folder: Path, line: int = 0) -> dict:
    """Choose the release and lay its class path in FOLDER. The answer says what every entry became."""
    if "names" in source:
        return fetched(source["names"], published, folder)
    own = [entry for rows in source["entries"].values() for entry in rows if entry["own"]]
    first = next(((entry, named) for entry in own if (named := BUILT.fullmatch(called(entry, card)))), None)
    if not first:
        raise Problem(f"no JAR here says which published one it is. If you know it, write it down in {CARDS}: \"called\": {{\"{Path(own[0]['file']).name if own else 'FILE.jar'}\": \"NAME-VERSION.jar\"}}")
    entry, named = first
    group = entry.get("group") or group_of(card, called(entry, card))
    if not group:
        raise Problem(f"write down the Maven group its project publishes {named['artifact']} under, in {CARDS}")
    if not (versions := published.versions(group, named["artifact"])):
        raise Problem(f"Maven Central lists no version of {group}:{named['artifact']}")
    version = newest(versions, named["version"], line)
    if not version:
        raise Problem(f"{group}:{named['artifact']} has no release{' of this line' if line else ''}")
    here, notes, paths, used = prepared(source), [], {}, {}
    for name, entries in source["entries"].items():
        paths[name] = []
        for row in swapped(entries, card, version, published.versions):
            jar = published.jar(*row["use"]) if "use" in row else kept(row, here, published) if "keep" in row else None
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
    if "names" in source:
        return {}    # only programs of their own, and no question of a case
    from targets import public_comparison, upgrade_replay
    asset, runtime, said = root / source["asset"], source["runtime"], {}
    jdk = source["jdk"]
    if not (jdk / "release").is_file() or digest((jdk / "release").read_bytes()) != runtime["jdkReleaseSha256"]:
        raise Problem(f"the JDK {runtime['jdk']} the case was tested on is not on this machine")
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
    """The programs that CASE's judgments name, each with the claim it shows, if there is one."""
    file = root / case / "judgments.json"
    said = load(file) if file.is_file() else {}
    return {j["program"]: j.get("claim") for j in [*said.get("noticed", []), *said.get("results", [])] if program_path(root, case, j.get("program"))}


def shown(root: Path, source: dict, paths: dict, folder: Path, work: Path) -> dict:
    """What each of these programs prints on the class path PATHS, compiled and run by itself."""
    questions, out = {q["id"]: q for q in load(root / source["asset"] / "comparison.json")["questions"]} if "asset" in source else {}, {}
    jdk = source["jdk"] / "bin"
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
        for place, word in ((here, "."), (program.parent, "."), (folder, "."), (HOME, "~")):
            said = said.replace(str(place), word)
        out[name] = {"problem": f"it does not compile: {said[:400]}"} if built.returncode else {"exit": ran.returncode, "output": said[:SAID].rstrip()}
    return out


def record(source: dict, prepared: dict, said: dict) -> dict:
    """What the case keeps: which release, how it was put together, what the program said there and what follows."""
    plan = source["plan"]
    return {"schema": SCHEMA, "url": plan["url"], "revisions": plan["revisions"], "job": os.environ.get("VERIFY_JOB_ID"), "of": source["job"],
            **({"about": {"jdk": source["jdk"].name, "jars": source["names"]}} if "names" in source else {}),
            "at": datetime.now(timezone.utc).date().isoformat(), "jdk": source["jdk"].name, **{key: prepared[key] for key in ("artifact", "release", "was", "jars", "notes")},
            "observations": said, "standing": standing(plan["claims"], source["tested"], said)}


# -- The two steps of the job.


def parsed(named: str) -> tuple[str, str]:
    case, at, job = named.partition("@")
    if not at or not job:
        raise Problem("name each case with the job that measured it, as CASE@JOB")
    return case.rstrip("/"), job


def fetch(root: Path, folder: Path, cases: list[str]) -> int:
    """Choose the releases and lay their JARs in FOLDER. A case that can't be checked says why, and the others go on."""
    # A retry needs its own version lists and final answer from the door. Only share downloads within one check.
    with tempfile.TemporaryDirectory(prefix="central-", dir=folder) as scratch:
        return choose(root, folder, cases, Published(Path(scratch)))


def choose(root: Path, folder: Path, cases: list[str], published: Published) -> int:
    chosen = {}
    for case, job in map(parsed, cases):
        if not without_a_case(case):
            run_folder(root, case, job)    # without its records nothing could be prepared, and nobody would notice
        chosen[case] = answer = {}
        try:
            source = tested(root, case, job)
            if "asset" in source and named_programs(root, case):
                answer["tested"] = as_tested(source, published, folder)
            card = card_of(root, source["plan"]["url"])
            answer["attempts"] = attempts = [prepare(source, card, published, folder)]
            # The newest release can be too far from what was tested. The newest one of its own line is then the next best.
            if numbers(attempts[0]["release"])[:2] != numbers(attempts[0]["was"])[:2]:
                with contextlib.suppress(Problem):    # its own line has no release, and the first answer stands
                    if (near := prepare(source, card, published, folder, line=2))["release"] != attempts[0]["release"]:
                        attempts.append(near)
        except UNABLE as error:
            answer["problem"] = why(error)
        print(case, answer.get("problem") or " and ".join(attempt["release"] for attempt in answer["attempts"]), flush=True)
    (folder / CHOSEN).write_text(json.dumps(chosen, indent=1) + "\n")
    if not published.whole():
        raise Problem("Maven Central did not answer every request")
    return 0


# One case that cannot be run says why, and the others of its job go on.
UNABLE = (Problem, LookupError, TypeError, ValueError, OSError, subprocess.SubprocessError)


def why(error: Exception) -> str:
    return str(error) if isinstance(error, Problem) else f"{type(error).__name__}: {error}"


def unable(root: Path, case: str, job: str, problem: str) -> dict:
    plan = plan_of(root, case)
    details = {}
    if without_a_case(case):
        with contextlib.suppress(*UNABLE):
            details["about"] = by_name(root, case)
    return {"schema": SCHEMA, "url": plan["url"], "revisions": plan["revisions"], "job": os.environ.get("VERIFY_JOB_ID"), "of": job,
            "at": datetime.now(timezone.utc).date().isoformat(), "problem": " ".join(problem.split())[:400], **details}


def answered(root: Path, case: str, job: str, answer: dict, folder: Path) -> dict:
    """What the newest release says about CASE, or the newest one of the tested line if the first can't be compared."""
    if "problem" in answer:
        result, source, chosen = unable(root, case, job, answer["problem"]), None, None
    else:
        source, results = tested(root, case, job), []
        for attempt in answer["attempts"]:
            with tempfile.TemporaryDirectory(prefix="release-") as work:
                results.append(record(source, attempt, observed(root, source, attempt["paths"], folder, Path(work))))
            if results[-1]["standing"]["comparable"]:
                break
        result = results[-1] if results[-1]["standing"]["comparable"] else results[0]
        chosen = answer["attempts"][results.index(result)]["paths"]
        result["notes"] += ["; ".join([worded(r["standing"], "", r["release"]), *r["notes"]]) for r in results if r is not result]
    # What a report shows: on the release, and on the merge while no release has the change.
    if (programs := named_programs(root, case)) and (chosen or answer.get("tested")):
        source = source or tested(root, case, job)
        with tempfile.TemporaryDirectory(prefix="programs-") as work:
            ran = {where: shown(root, source, paths, folder, Path(work)) for where, paths in (("release", chosen), ("merge", answer.get("tested"))) if paths}
        result["programs"] = {name: {"sha256": digest((root / case / name).read_bytes()), **{where: said[name] for where, said in ran.items()}}
                              for name in programs}
    return result


def run(root: Path, folder: Path, cases: list[str]) -> int:
    """Each case on its newest release. The door is closed by now and holds what the readiness fetched."""
    fetch(root, folder, cases)
    chosen = load(folder / CHOSEN)

    def one(named):
        case, job = parsed(named)
        try:
            result = answered(root, case, job, chosen[case], folder)
        except UNABLE as error:
            result = unable(root, case, job, why(error))
        out = root / case / "runs" / os.environ["VERIFY_JOB_ID"] / "release.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
        return [f"{case}: {result['problem']}"] if "problem" in result else [
            f"{case} {claim}: {worded(result['standing'], claim, result['release'])}" for claim in result["standing"]["claims"]]
    with ThreadPoolExecutor(4) as pool:
        for lines in pool.map(one, cases):
            print("\n".join(lines), flush=True)
    return 0


# -- The job itself, and its answer.


def runnable(plan: dict) -> bool:
    """Whether the case supplies its own public caller for a release check."""
    return (plan.get("route") or {}).get("kind") == "public-comparison"


def operation(root: Path, jobs: dict[str, str]) -> dict:
    """What the check needs before it can start (jobs/README.md#what-the-operation-binds): the published JARs, which `fetch`
    chooses behind an open door, and what this machine holds of each case. JOBS: the job that measured each case."""
    reads, named = set(), [f"{case}@{job}" for case, job in jobs.items()]
    # A standalone check has no measurement job to identify its class path. Its order matters too.
    inputs = {case: by_name(root, case) for case in jobs if without_a_case(case)}
    for case, job in jobs.items():
        setup, run = setup_of(root, case), root / case / "runs" / job / "runtime.json"
        name = inputs[case]["jdk"] if case in inputs else load(run)["jdk"] if run.is_file() else Path((setup.get("jdk") or {}).get("path") or "").name
        if not name:
            raise Problem(f"{case}: its setup does not say which JDK it runs on")
        # What is gone by now is left out, so that its case alone says so and the others go on.
        reads.update(place for place in (jdk_of(setup, name), *itertools.chain(*held(root, setup))) if place.is_dir())
    spelled = lambda place: f"~/{place.relative_to(HOME)}" if place.is_relative_to(HOME) else str(place)
    return {"schema": "itl-readiness-operation/v1", "title": f"Newest releases for {len(jobs)} cases", "level": "readable",
            "describes": {"task": "newest release", "cases": named, "on": datetime.now(timezone.utc).date().isoformat(), "platform": "linux-x86_64",
                          **({"about": inputs} if inputs else {})},
            "base": {"path": "/usr/share/base-files", "why": "Nothing is prepared. Every published JAR comes through the door."},
            "reads": sorted(map(spelled, reads)), "door": {"tools": []}, "repositories": [CENTRAL],
            "task": {"steps": [{"name": "Choose the releases", "run": f'{TOOL} fetch "$ITL_READINESS_OUT" {shlex.join(named)}'}], "timeout": 3600},
            "outputs": [{"path": CHOSEN}], "resources": {"cpus": 1, "memory": "2G", "duration": "15m" if len(jobs) > 1 else "5m"}}


def job(root: Path, cases: list[str]) -> tuple[dict, dict, list[str]]:
    """The job that checks CASES, the readiness it asks for, and the jobs whose results it needs."""
    try:
        cases = list(dict.fromkeys((root / case).resolve().relative_to(root.resolve()).as_posix() for case in cases))
    except (OSError, ValueError):
        raise Problem("name a comparison folder in this checkout") from None
    if not cases or any(not (case.startswith("verification/projects/") or without_a_case(case)) or "@" in case for case in cases):
        raise Problem("name a comparison folder under verification/projects, or a project under verification/noticed")
    # Existing plans can predate the safety question. Active holds still cover their release checks.
    for case in cases:
        if why := held_results.before_a_job(root, case, {}):
            raise Problem(why[0])
    plans = {case: plan_of(root, case) for case in cases}
    for case, plan in plans.items():
        if not (named_programs(root, case) if without_a_case(case) else runnable(plan)):
            raise Problem(f"{case}: it has no program of its own that could run on a release")
    jobs = {case: "-" if without_a_case(case) else measuring_job(root, case, plan) for case, plan in plans.items()}
    named = shlex.join(f"{case}@{jobs[case]}" for case in cases)
    many = len(cases) > 1
    # It does not name itself a job of the case. The case's review would wait for it and list it as an attempt.
    return {
        "schema": "itl-job/v2",
        "title": f"Newest release: {len(cases)} cases" if many else f"Newest release: {plans[cases[0]]['url']}",
        "description": "Run each case's own program, with its controls, on the newest published JARs, to say whether what the review found still happens there.",
        "purpose": "test", "workload": "generic", "labels": {"capability": ["public:jvm"]},
        "resources": {"cpus": 4 if many else 2, "memory": "4G" if many else "2G", "duration": "15m" if many else "5m"},
        "steps": [{"name": "Run the programs on the newest release", "run": f"{TOOL} run out/release-check {named}", "phase": "test"}],
        "outputs": [f"{case}/runs" for case in cases],
        "expected": "One release.json for each case: which release, what the program said there, and whether the controls let the two be compared.",
    }, operation(root, jobs), [job for case, job in jobs.items() if job != "-" and not (root / case / "runs" / job / "observations.json").is_file()]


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
