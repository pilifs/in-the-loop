#!/usr/bin/env python3
"""Readiness: what a task needs prepared before it can run offline, resolved once, and proved by running it.

A case reaches a task its setup never exercised (VF-076: the Maven plugin's integration harness of Spring Boot
S48 took five rounds and six jobs to find a BOM and a Maven distribution). Here the consumer says what it needs
done, as an **operation**; a resolution job finds what is missing by running that very operation offline, fetches
only what the run asked for from the sources it is authorised to use, and publishes a **bundle** with a **receipt**
once the operation has run through with the network taken away. The consumer waits for the receipt and nothing else.

    python3 jobs/readiness.py key OPERATION.json        the operation's key
    python3 jobs/readiness.py resolve OPERATION.json    resolve it here: rounds, a bundle, a receipt (exit 1: withheld)
    python3 jobs/readiness.py status KEY                what the store has for a key
    python3 jobs/readiness.py keep-snapshots            keep each snapshot file of the bundles here that is not kept yet
    python3 jobs/readiness.py entries RECEIPT...        every archive a receipt records, each list of entries held to its
                                                        digest (exit 1: one is not on this machine; --from FILE takes it back)
    python3 jobs/readiness.py slim [RECEIPT...]         the receipts written before 2026-12-04 that no commit takes, and the
                                                        form they would be brought to (--apply does it; exit 1: one waits)

An operation (`itl-readiness-operation/v1`) binds what "ready" means: `describes` (project, revisions, module,
task, profiles, wrapper, toolchain, platform, configuration: anything that makes it another operation), the
`level` asked for (`configures` < `resolves` < `builds` < `tests-run` < `readable`; at `tests-run` the offline run
must leave evidence of tests that executed, by `task.tests`), the `base` it is laid over (prepared inputs on the
runner, with `without`, and `asOf` for everything written after a time, to reconstruct an earlier state of them), where the consumer finds
the result (`view.env`; `view.walk` names folders a tool walks, laid file by file), the `repositories` a discovered Maven coordinate may come from, the `pinned` inputs it
declares with their digests (a tool distribution), the `lock` it was written from (the input lock of a setup and
the entries of it this operation uses, jobs/setup.py: the receipt repeats it), the `task` (the original task's steps, as the consumer will
run them), and the `outputs` those must leave. Its key is the digest of all of that but the title and who asked
(`consumer`, `requestedBy`) and the estimate for the resolution job (`resources`): two cases that need the same
thing share one resolution, and another toolchain or profile is another key.

A resolution is rounds: lay the base and what is staged so far into a view, run the consumer in a network
namespace with loopback alone (jobs/sandbox.py) with the base read-only, and read its log for what it could not
find. Fetch that, verified (a repository's own checksum for a coordinate, the operation's digest for a pinned
input), into staging, and go again. It goes on for as long as a round asks for something new, up to a backstop of
50 rounds (`CEILING`; an operation may name fewer, `rounds`), and its receipt says how many ran and why it stopped
(`resolution`). It ends `ready` when the consumer ran through and its outputs are as
declared; else with the stage it stopped at and a named outcome: `absent` (no authorised source has it),
`digest-mismatch`, `repository-unavailable`, `unauthorized-source`, `undiagnosed` (it failed and named nothing it
lacks), `no-progress` (it asks again for what it was given), `round-limit`, `output-mismatch`, `tests-not-shown`
(it ran through at the level `tests-run` and nothing shows a test that executed). Only a ready
resolution publishes: staging is renamed into the store in one step, and a failed one leaves the store as it was.

A file fetched and verified once is kept in the store's pool by the address it came from. Another resolution that
needs it takes it from there, verified again, and does not ask the source: its receipt counts it as reused.

An operation with a `door` gets a **fetch run** before its rounds (jobs/door.py). Rounds cost one start of the tool
for every level of the graph the base lacks, and cannot finish where the tool names one artifact a failure. In the
fetch run the task's own steps run once in the same clean sandbox, where the one thing that answers is a door on
loopback: `door.tools` says how the tool is pointed at it (`maven`: a settings.xml in the run's home with a mirror
of everything; `gradle`: the view's init script sends every repository there), and the door asks the operation's
repositories under the fetcher's own rules, verifies and stages each file, and serves what the base already holds
(`door.held`) as it is. Then the rounds, with the same door closed: no upstream, inside the task's namespace,
answering from the base and what is staged. Only such a run decides readiness, so a fetch run can save starts and
can never grant anything. What a closed door could not serve is known by its path, and is what the next round
asks the repositories for. A closed door shows one layer of a graph a start, so when a second round in a row still
brought something, the door is opened once more before the next (`rounds[].fetchRun`). Between two rounds a Gradle
user home the task keeps in its scratch folder is made to forget its failed lookups (`forget_misses`).

A receipt records each archive the offline run built with its digest and its entries digest, and lists every entry
of it. A long list (more than `archives.INLINE_ENTRIES` entries: a shaded bundle) is not in the receipt: it is a
record of its own in the store's `entries/`, named by the entries digest the receipt carries (`membersRecord`,
jobs/archives.py), and `archives.listed` reads a row's entries the same way whichever form it has. A resolution job
writes the lists its receipt names out beside the receipt too (`verification/readiness/entries/`, in no commit):
they are outputs of the job, which the private archive keeps and a collect applies (`list_folders`). So a receipt
stays a file a commit takes whatever its task keeps (XTable #906's was 196 MB for two bundles of 582,962 entries:
VF-103). The receipt proves what it proved: which archives, with which bytes and which entries by digest; the names
behind a long list's digest are in the record, which whoever has it can hold to that digest. `slim` brings a
receipt written before to this form: the lists go to the store, the original is kept there whole by its digest
(`originals/`, with the digest of the form it was brought to), and only then is the file replaced. The form is a
function of the original's bytes alone, so it is the same file wherever it is made, and it names the original
(`slimmedFrom`), which is how a reader holds it to what its resolution job wrote (`held_to_original`).

Standard library only.
"""
from __future__ import annotations

import argparse
import base64
import bz2
import contextlib
import datetime as dt
import fcntl
import gzip
import hashlib
import http.client
import json
import os
import pwd
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import zlib
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/
DOOR = CHECKOUT / "jobs/door.py"    # stays there: a sandbox shows its folder alone, also to a job that runs while a move lands
sys.path.insert(0, str(CHECKOUT / "jobs"))
import archives  # noqa: E402
import storage
import assembly_capacity
import threading
import disk  # noqa: E402
import door  # noqa: E402
import evidence  # noqa: E402
import sandbox  # noqa: E402

OPERATION = "itl-readiness-operation/v1"
RECEIPT = "itl-readiness-receipt/v1"
LEVELS = ("configures", "resolves", "builds", "tests-run", "readable")
DOOR_TOOLS = ("maven", "gradle")                    # the tools jobs/readiness.py can point at a door (`door.tools`)
FOLDER = "verification/readiness"                   # where a request's operation is committed, by key
# A receipt in a checkout over this is one no commit should take, and `slim` brings it to the form that names its
# long lists (with no path given: receipts under it stay as their jobs wrote them, whatever they list).
RECEIPT_MAX_BYTES = 16 << 20
SLIMMED = "itl-slimmed-receipt/v1"
NOT_IDENTITY = ("title", "consumer", "requestedBy", "resources", "rounds")  # who asks and what it may cost to prepare, not what is asked
# The most offline rounds a resolution runs, whatever asks. A resolution ends when a round asks for nothing new, and
# this is only the backstop for one that would go on asking. Until 2026-12-03 an operation that named no `rounds` got
# five, and a resolution that was still progressing was withheld there (Spring Framework #37593 and #37718: VF-097
# item 3). An operation may still name fewer (`rounds`), for a task that should not be given long.
CEILING = 50
# What a build tool says when it lacks a module, as group:artifact:version. Gradle: "Could not find g:a:v.",
# "Could not download a-v.pom (g:a:v): No cached version available for offline mode" (what S48's first replay
# said of its BOM), "No cached version of g:a:v available for offline mode". Maven: "Could not find artifact
# g:a:jar:v", "the artifact g:a:jar:v has not been downloaded from it before".
# The third group is what follows group and artifact: `1.0` (Gradle), `jar:1.0` or `jar:tests:1.0` (Maven: a type, and
# a classifier before the version). The version is its last part.
_GAV = r"([A-Za-z0-9_.\-]+):([A-Za-z0-9_.\-]+):((?:[A-Za-z0-9_.\-]+:){0,2}[A-Za-z0-9_.\-]+)"
# A Gradle plugin asked for by its id is a module by convention: ID:ID.gradle.plugin:VERSION, its marker.
PLUGIN = re.compile(r"Plugin \[id: '([A-Za-z0-9_.\-]+)', version: '([A-Za-z0-9_.\-]+)'\] was not found")
MISSING = [re.compile(p) for p in (
    r"Could not (?:find|resolve|transfer)(?: artifact)? " + _GAV,
    r"Failure to find " + _GAV,
    r"[Cc]ould not resolve plugin artifact '" + _GAV + "'",
    r"\(" + _GAV + r"\): No cached version available for offline mode",
    r"Could not find \S+ \(" + _GAV + r"\)",          # Gradle, of one file of a module whose POM it has: "Could not find a-v.jar (g:a:v)."
    r"No cached version of " + _GAV + r" available for offline mode",
    r"the artifact " + _GAV + r" has not been downloaded",
)]


# A file of a module, named by the tool that lacks it: Gradle's "Could not find netty-x-4.2-linux-x86_64.jar (g:a:v)."
# and "Could not download a-v-tests.jar (g:a:v): No cached version available for offline mode". A module's POM, its
# Gradle metadata and its main JAR come with the module; this is how any other file of it (a classifier's, a
# variant's) is asked for.
MISSING_FILE = re.compile(r"Could not (?:find|download|get resource) ([A-Za-z0-9_.+\-]+\.[A-Za-z][A-Za-z0-9]*) \(" + _GAV + r"\)")


def _named(text: str):
    """(group, artifact, version, type or None, classifier or None) for each module a log names as missing. A line
    whose coordinate has an empty part ("Could not find g:a:.", of a version a BOM would have given) names none."""
    for pattern in MISSING:
        for m in pattern.finditer(text):
            group, artifact, rest = (part.rstrip(".") for part in m.groups())
            parts = rest.split(":")
            if group and artifact and all(parts):
                yield (group, artifact, parts[-1], parts[0] if len(parts) > 1 else None, parts[1] if len(parts) > 2 else None)
    for m in PLUGIN.finditer(text):
        yield (m[1], m[1] + ".gradle.plugin", m[2], "pom", None)


def missing_coordinates(text: str) -> list[tuple]:
    """The modules a log says it could not get, each once, as (group, artifact, version)."""
    return sorted({found[:3] for found in _named(text)})


def missing_files(text: str) -> list[tuple]:
    """The files of a module a log names as not found, each once, as (group, artifact, version, file name): the ones
    a tool names by their file, and what Maven names by a classifier or by a type that is neither jar nor pom."""
    by_name = {(*(part.rstrip(".") for part in m.groups()[1:4]), m[1]) for m in MISSING_FILE.finditer(text)
               if all(part.rstrip(".") for part in m.groups()[1:3]) and ":" not in m[4].rstrip(".")}
    by_kind = {(g, a, v, f"{a}-{v}{'-' + classifier if classifier else ''}.{kind}") for g, a, v, kind, classifier in _named(text)
               if kind and (classifier or kind not in ("jar", "pom"))}
    return sorted(by_name | by_kind)


def parent_of(pom: str) -> tuple | None:
    """The parent a POM names, as (group, artifact, version): no tool reads the POM without it. None when it has
    none, or names it through a property."""
    m = re.search(r"<parent>(.*?)</parent>", re.sub(r"<!--.*?-->", "", pom, flags=re.S), re.S)
    if not m:
        return None
    part = lambda tag: (re.search(rf"<{tag}>\s*([^<\s]+)\s*</{tag}>", m[1]) or [None, None])[1]
    found = (part("groupId"), part("artifactId"), part("version"))
    return found if all(found) and not any("$" in x for x in found) else None


SNAPSHOT_STAMP = re.compile(r"-(\d{8})\.(\d{6})-\d+\.(?:pom|jar|module)$")


def snapshot_drift(bundle_files: list[dict], fix_commit_time: int | float | None = None) -> dict | None:
    """Extract timestamped Maven `-SNAPSHOT` artifacts from a bundle's file list and measure their age/drift against
    `fix_commit_time` (Unix seconds, when known). Returns None if the bundle contains no timestamped snapshots."""
    seen: dict[str, tuple[float, str]] = {}
    for row in bundle_files or []:
        path = str(row.get("path") or "")
        if "-SNAPSHOT/" not in path:
            continue
        m = SNAPSHOT_STAMP.search(path)
        if not m:
            continue
        try:
            ts = dt.datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc)
        except ValueError:
            continue
        module_dir = path.rsplit("/", 1)[0]
        epoch = ts.timestamp()
        iso = ts.isoformat(timespec="seconds")
        if module_dir not in seen or epoch > seen[module_dir][0]:
            seen[module_dir] = (epoch, iso)
    if not seen:
        return None
    modules = []
    for mod_dir in sorted(seen):
        epoch, iso = seen[mod_dir]
        entry = {"module": mod_dir, "snapshotTime": iso}
        if fix_commit_time is not None:
            entry["driftDays"] = round((epoch - float(fix_commit_time)) / 86400.0, 1)
        modules.append(entry)
    out = {
        "count": len(modules),
        "earliest": min(iso for _, iso in seen.values()),
        "latest": max(iso for _, iso in seen.values()),
        "modules": modules[:20],
    }
    if fix_commit_time is not None:
        drifts = [m["driftDays"] for m in modules]
        out["maxDriftDays"] = max(drifts, key=abs)
    return out


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def key(operation: dict) -> str:
    identity = {k: v for k, v in operation.items() if k not in NOT_IDENTITY}
    if isinstance(operation.get("storage"), dict) and operation["storage"].get("version") == 1:
        identity["describes"] = {k: v for k, v in identity["describes"].items() if k not in ("batch", "case", "pullRequest")}
        identity["describes"]["project"] = operation["storage"]["project"]
        if identity.get("lock"):
            identity["lock"] = {"entries": sorted(identity["lock"]["entries"])}
    desc = identity.get("describes") or {}
    if desc.get("revisionInputs") and desc.get("template") == "jobs/rebuild.py":
        # The task reads the immutable selection. Exclude the consuming pair, timestamps, and local file names.
        spec = desc["spec"]["path"]
        expected = [{"name":"rebuild", "run":f'python3 jobs/rebuild.py {spec} "$ITL_READINESS_OUT"'}]
        if operation["task"]["steps"] == expected:
            identity["task"] = {**operation["task"], "steps":["jobs/rebuild.py"]}
            identity["describes"] = {k:v for k,v in desc.items() if k not in (
                "project","revisions","case","batch","pullRequest","chosen","spec","inputs","tool")}
            identity["lock"] = {"entries": sorted(identity["lock"]["entries"])}
            if desc["recipe"].get("viewEnv") and desc["recipe"]["viewEnv"] == identity.get("view",{}).get("env"):
                identity["describes"]["recipe"] = {k:v for k,v in desc["recipe"].items() if k != "viewEnv"}
                identity["view"] = {k:v for k,v in identity["view"].items() if k != "env"}
            if identity.get("storage"):
                identity["storage"] = {k:v for k,v in identity["storage"].items() if k != "project"}
    if isinstance(identity.get("base"), dict):      # why a base is laid as it is, is prose: a corrected sentence is not another request
        identity["base"] = {k: v for k, v in identity["base"].items() if k != "why"}
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()


def key_in(path: Path) -> str | None:
    """The key of the operation in a request's file. None if it holds none, whether it is missing, damaged or something else."""
    try:
        return key(json.loads(path.read_text()))
    except Exception:  # noqa: BLE001  (what is no operation can fail in any way)
        return None


def misplaced(path: Path) -> str | None:
    """Why a job that asks for a request can't be written beside the request's file: its commit would carry something else than
    the name says. None if the file fits or isn't there."""
    if path.is_symlink():
        what = "is a link"
    elif not path.exists() or (own := key_in(path)) == path.stem:
        return None
    else:
        what = f"holds another operation ({own[:12]})" if own else "holds no operation"
    return (f"{FOLDER}/{path.name} {what}, and the job's commit would carry that and not the request. "
            "Restore the right file from a commit that has it, or remove this one so that the operation can be written again")


def verified_test_inputs(operation, prior):
    """Reuse a verified offline observation only if the new failure names also describe that observation."""
    if not prior or prior.get("state") != "ready" or operation.get("level") != "tests-run":
        return False
    previous = prior.get("operation") or {}
    promise = operation["task"].get("tests") or {}
    evidence_row = (prior.get("offline") or {}).get("evidence") or {}
    if ("byStep" in promise or "failing" not in evidence_row or prior.get("key") != key(previous)
            or not prior.get("rounds") or prior["rounds"][-1].get("result") != "passed"
            or not (prior.get("bundle") or {}).get("digest")):
        return False

    def inputs(op):
        task = op.get("task", {})
        return key({**op, "task": {**task, "tests": {k: v for k, v in task.get("tests", {}).items() if k != "failing"}}})

    return (inputs(previous) == inputs(operation) and not evidence.kept(promise, evidence_row))


def problems(operation: dict) -> list[str]:
    found = []
    if "storage" in operation:
        route = operation["storage"]
        try:
            valid = (isinstance(route, dict) and set(route) == {"version", "access", "project"} and route["version"] == 1
                     and (route["access"] == "ordinary" or re.fullmatch("case-[0-9a-f]{64}", route["access"]))
                     and storage.project_id(route["project"]) == route["project"])
        except (TypeError, ValueError, AttributeError):
            valid = False
        if not valid:
            found.append("invalid storage identity: expected version 1, canonical project and assigned access")
    if operation.get("schema") != OPERATION:
        found.append(f"schema is {operation.get('schema')!r}, not {OPERATION!r}")
    if not isinstance(operation.get("describes"), dict) or not operation.get("describes"):
        found.append("no `describes`: the revision, module, task and toolchain that make this operation this one")
    if operation.get("level") not in LEVELS:
        found.append(f"level {operation.get('level')!r} is not one of {', '.join(LEVELS)}")
    if not isinstance(operation.get("task"), dict) or not operation["task"].get("steps"):
        found.append("no task steps: the task itself, as the consumer runs it offline")
    task = operation["task"] if isinstance(operation.get("task"),dict) else {}
    fetching = task.get("fetchSteps")
    if fetching is not None and not (isinstance(fetching, list) and fetching and all(isinstance(s, dict) and isinstance(s.get("run"), str) for s in fetching)):
        found.append("`task.fetchSteps` lists the steps of the first fetch run, each {\"name\", \"run\"}, where they are not the task's own")
    promise = task.get("tests") if isinstance(task.get("tests"),dict) else {}
    if "byStep" in promise:
        names = [s.get("name") for s in task.get("steps", []) if isinstance(s,dict)]
        scopes = promise["byStep"]
        if not isinstance(scopes, dict) or not scopes or any(names.count(n) != 1 for n in scopes):
            found.append("name each evidence-producing test step exactly once")
        else:
            for name, scope in scopes.items():
                population = scope.get("population", []) if isinstance(scope, dict) else []
                if (not isinstance(population, list) or not population or not all(isinstance(x,str) and x for x in population)
                        or len(set(population)) != len(population) or not scope.get("reports")
                        or not set(scope.get("changed", [])) <= set(population)):
                    found.append(f"{name}: register the test population, changed members and actual report directory")
    if not isinstance((operation.get("base") or {}).get("path"), str):
        found.append("no base.path: the prepared inputs the bundle is laid over")
    for pin in operation.get("pinned") or []:
        if not pin.get("path") or not pin.get("url") or not (pin.get("sha256") or pin.get("sha512")):
            found.append(f"a pinned input needs a path, a url and a sha256 or sha512: {json.dumps(pin)[:120]}")
    base = operation.get("base") if isinstance(operation.get("base"), dict) else {}
    as_of = base.get("asOf")
    if as_of is not None:
        try:
            zoned = dt.datetime.fromisoformat(str(as_of.get("time")).replace("Z", "+00:00")).tzinfo is not None
        except (ValueError, AttributeError):
            zoned = False
        if not zoned or not isinstance(as_of.get("under"), list) or not as_of.get("under"):
            found.append("base.asOf needs a `time` with its zone (2026-11-27T09:00:00Z) and the folders `under` which it holds")
    # Every path an operation names is laid inside a view or a staging folder: none may lead out of it.
    reads = operation.get("reads") or []
    whole = lambda r: isinstance(r, str) and r.startswith(("/", "~/"))                    # noqa: E731
    with_digest = lambda r: isinstance(r, dict) and whole(r.get("path")) and set(r) <= {"path", "sha256"} \
        and re.fullmatch(r"[0-9a-f]{64}", str(r.get("sha256") or ""))                       # noqa: E731
    if not isinstance(reads, list) or not all(whole(r) or with_digest(r) for r in reads):
        found.append("`reads` lists whole paths on the runner that the task reads beside its base (a JDK): each begins with / or ~/, "
                     "alone or as {\"path\", \"sha256\"} with the digest it must have (readiness.py digest PATH prints it)")
    if (operation.get("fetch") or {}).get("unlisted", "warn") not in UNLISTED_MODES:
        found.append(f"`fetch.unlisted` is what a request to a source outside the list does: one of {', '.join(UNLISTED_MODES)}")
    if "rounds" in operation and not (type(operation["rounds"]) is int and 1 <= operation["rounds"] <= 50):
        found.append(f"`rounds` is how many offline rounds a resolution may take, from 1 to 50: {operation['rounds']!r}")      # none named: CEILING
    lock = operation.get("lock")
    if lock is not None and not (isinstance(lock, dict) and isinstance(lock.get("file"), str) and isinstance(lock.get("entries"), list)
                                 and all(isinstance(e, str) and e for e in lock["entries"])):
        found.append("`lock` names the input lock the operation's inputs were pinned in and the entries of it that it uses: {\"file\", \"entries\": [ids]}")
    spec = operation.get("door")
    held = spec.get("held") or [] if isinstance(spec, dict) else []
    pinned_reads = {r["path"] for r in reads if isinstance(r, dict) and r.get("sha256")} if isinstance(reads, list) else set()
    in_base = lambda h: set(h) == {"layout", "path"}                                      # noqa: E731
    # A prepared tree beside the base (an input rebuilt for the case): one of the operation's `reads`, with its digest.
    beside = lambda h: {"layout", "read"} <= set(h) <= {"layout", "read", "owns"} and h["read"] in pinned_reads and h.get("owns", True) is True \
        and h["layout"] == "maven"                                                         # noqa: E731
    if spec is not None and not (isinstance(spec, dict) and set(spec) <= {"tools", "held", "port", "pins", "ivy", "content", "names"} and isinstance(spec.get("tools", []), list)
                                 and set(spec.get("tools", [])) <= set(DOOR_TOOLS) and type(spec.get("port", door.PORT)) is int
                                 and isinstance(held, list) and all(isinstance(h, dict) and h.get("layout") in door.LAYOUTS and (in_base(h) or beside(h)) for h in held)):
        found.append("`door` is {\"tools\": some of " + ", ".join(DOOR_TOOLS) + "; \"held\": what the base already holds for a repository's paths, each "
                     "{\"layout\": " + " | ".join(door.LAYOUTS) + ", \"path\": a folder of the base}, or a prepared tree beside it, {\"layout\": \"maven\", "
                     "\"read\": one of the operation's `reads` that has a digest, \"owns\": true}; \"port\": where it listens in the task's namespace; "
                     "\"pins\", \"ivy\", \"content\" and \"names\": see below}")
        held = []
    if isinstance(spec, dict):
        digests = {"sha256": 64, "sha512": 128}
        for pin in spec.get("pins") or [] if isinstance(spec.get("pins") or [], list) else [None]:
            # A file of a repository that the operation itself vouches for, by its digest: the path the door is asked
            # for, or (for an Ivy repository's file) the address it stands for.
            fits = isinstance(pin, dict) and len(set(pin) & {"path", "url"}) == 1 and len(set(pin) & set(digests)) == 1 and set(pin) <= {"path", "url", *digests} \
                and all(isinstance(pin[k], str) and re.fullmatch(rf"[0-9a-f]{{{n}}}", pin[k]) for k, n in digests.items() if k in pin) \
                and (door.clean(pin["path"]) == pin["path"] if "path" in pin else isinstance(pin["url"], str) and re.match(r"https?://[^/]+/.", pin["url"]))
            if not fits:
                found.append("`door.pins` lists files of a repository the operation vouches for by digest, each {\"path\": the repository's path, or "
                             f"\"url\": the address, and \"sha256\" or \"sha512\"}}: {json.dumps(pin)[:120]}")
        ivy = spec.get("ivy") or []
        if not isinstance(ivy, list) or not all(isinstance(u, str) and re.match(r"https?://[^/?#]+(/[^?#]*)?$", u) for u in ivy):
            found.append("`door.ivy` lists the addresses of the Ivy repositories the build names and the door may ask (https://host/folder/)")
        names = spec.get("names") or []
        if not isinstance(names, list) or not all(isinstance(u, str) and re.fullmatch(r"https://[a-z0-9.-]+(/[\w.-]+)*/", u) for u in names):
            found.append("`door.names` lists the repositories the door also answers for under their own names, each https://host/folder/")
        content = spec.get("content") or []
        for row in content if isinstance(content, list) else [None]:
            # What one of the operation's repositories holds, as the build's own content filter says it: the door asks
            # it for the paths of those groups and for no other, and reads the statuses listed as "not here".
            fits = isinstance(row, dict) and {"repository", "groups"} <= set(row) <= {"repository", "groups", "absent"} \
                and isinstance(row["repository"], str) and row["repository"] in (operation.get("repositories") or []) \
                and isinstance(row["groups"], list) and row["groups"] and all(isinstance(g, str) and re.fullmatch(r"[\w-]+(\.[\w-]+)*(:[\w.-]+)?", g) for g in row["groups"]) \
                and isinstance(row.get("absent", []), list) and all(type(c) is int and 400 <= c < 500 for c in row.get("absent", []))
            if not fits:
                found.append("`door.content` says what a repository of the operation holds, each {\"repository\": one of `repositories`, \"groups\": the "
                             f"groups it is asked for (each with the groups under it; or group:artifact, for one module), \"absent\": the 4xx statuses it answers for a file it lacks}}: {json.dumps(row)[:120]}")
        held = [h for h in held if "path" in h]
    named = [*(base.get("without") or []), *((as_of or {}).get("under") or [] if isinstance(as_of, dict) else []),
             *((operation.get("view") or {}).get("walk") or []), (operation.get("layout") or {}).get("maven", "m2"),
             *(pin.get("path") or "" for pin in operation.get("pinned") or []), *(h["path"] for h in held)]
    for path in named:
        if not isinstance(path, str) or path.startswith("/") or any(part in ("", ".", "..") for part in path.rstrip("/").split("/")):
            found.append(f"a path is relative to the base and stays inside it: {path!r}")
    return found


def digest(path: Path, kind: str = "sha256") -> str:
    h = hashlib.new(kind)
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def tree(folder: Path, entries: bool = False) -> list[dict]:
    """A folder's files by path, each with its digest and size. With `entries`, an archive among them also has its
    entries digest (jobs/archives.py): what a bundle's manifest and its receipt record, so that a later build of the
    same module can be bound to it by its contents where its bytes differ (VF-097 item 14). A bundle's own digest
    is of the files' bytes, as it was."""
    rows = [{"path": p.relative_to(folder).as_posix(), "sha256": digest(p), "bytes": p.stat().st_size}
            for p in sorted(folder.rglob("*")) if p.is_file() and p.name != "bundle.json"]
    if entries:
        for row in rows:
            if archives.is_archive(row["path"]):
                row["entries"] = archives.entries(folder / row["path"])
    return rows


def tree_digest(files: list[dict]) -> str:
    return hashlib.sha256(json.dumps([[f["path"], f["sha256"]] for f in files]).encode()).hexdigest()


def reads_of(operation: dict) -> list[dict]:
    """What the operation says its task reads beside the base, each as {"path"} or {"path", "sha256"}. A bare path
    is declared and no more (a JDK the machine provides); one with a digest is an input, and is read in full against
    it before the task runs (`check_reads`)."""
    return [{"path": r} if isinstance(r, str) else dict(r) for r in operation.get("reads") or []]


def read_digest(path: Path) -> tuple[str, int, int]:
    """The digest a `reads` entry names, with the files and the bytes it covers. Of a file, the SHA-256 of its
    bytes. Of a folder, that of the list of its files by relative path, each with its own SHA-256, as a bundle's
    digest is made. A link is listed by where it points and not followed: in the task's sandbox it leads only to
    what is bound there, which is declared in its own right."""
    if not path.is_dir():
        return digest(path), 1, path.stat().st_size
    rows, size = [], 0
    for folder, names, files in os.walk(path):
        for name in (*files, *(n for n in names if (Path(folder) / n).is_symlink())):
            p = Path(folder) / name
            if p.is_symlink():
                rows.append((p.relative_to(path), "link:" + os.readlink(p)))
            elif p.is_file():
                rows.append((p.relative_to(path), digest(p)))
                size += p.stat().st_size
    rows.sort()
    return hashlib.sha256(json.dumps([[rel.as_posix(), d] for rel, d in rows]).encode()).hexdigest(), len(rows), size


def check_reads(operation: dict) -> list[dict]:
    """Each thing the task reads beside its base, as it is on this runner now: whether it was verified, and
    against which digest. Raises Withheld at the stage `base`: `absent` when one is not there, `digest-mismatch`
    when one is not what the operation names."""
    reads = reads_of(operation)
    gone = [r["path"] for r in reads if not storage.host_path(r["path"]).exists()]
    if gone:
        raise Withheld("base", "absent", f"what the operation says its task reads is not on this runner: {', '.join(str(Path(p).expanduser()) for p in gone)}")
    found = []
    for read in reads:
        if not read.get("sha256"):
            found.append({"path": read["path"], "verified": False})
            continue
        got, files, size = read_digest(storage.host_path(read["path"]))
        if got != read["sha256"]:
            raise Withheld("base", "digest-mismatch", f"{read['path']} is not what the operation says its task reads: its digest is {got} "
                                                      f"({files} file(s), {size} bytes), and the operation names {read['sha256']}")
        found.append({"path": read["path"], "verified": True, "sha256": got, "files": files, "bytes": size})
    return found


def slimmed(receipt: dict, folder: Path | None) -> tuple[dict, list[dict]]:
    """A receipt with each long list of an archive's entries named by its digest in place of the list (jobs/archives.py,
    `by_reference`), and the lists that were moved: [{"output", "name", "sha256", "count", "bytes"}]. With a FOLDER each
    list is kept there first; with None nothing is written. A receipt with no long list is returned as it is."""
    outputs = (receipt.get("offline") or {}).get("outputs")
    if not isinstance(outputs, list):
        return receipt, []
    moved, rows = [], []
    for output in outputs:
        listed = output.get("archives") if isinstance(output, dict) else None
        if not isinstance(listed, list):
            rows.append(output)
            continue
        short = []
        for archive in listed:
            row, record = archives.by_reference(archive, folder) if isinstance(archive, dict) else (archive, None)
            short.append(row)
            if record:
                moved.append({"output": output.get("path"), "name": archive.get("name"), **record})
        rows.append({**output, "archives": short})
    if not moved:
        return receipt, []
    return {**receipt, "offline": {**receipt["offline"], "outputs": rows}}, moved


def named_lists(receipt: dict) -> list[str]:
    """The digests of the lists of entries a receipt names in place of the lists."""
    return sorted({archive["membersRecord"]["sha256"] for output in (receipt.get("offline") or {}).get("outputs") or [] if isinstance(output, dict)
                   for archive in output.get("archives") or [] if isinstance(archive, dict) and isinstance(archive.get("membersRecord"), dict)})


def list_folders(store: "Store", root: Path | None = None) -> list[Path]:
    """Where a list a receipt names is looked for: beside the checkout's receipts (where a collect applies the lists
    a resolution job wrote out, and no commit takes them), then in the machine's store."""
    return [Path(root or CHECKOUT) / FOLDER / "entries", store.entries]


def slim_bytes(raw: bytes, folder: Path | None) -> tuple[bytes | None, list[dict]]:
    """The file `slim` makes of a receipt's file, and the lists it moves; (None, []) for a file that is no receipt, or
    has no long list (one in the form already). The file is the receipt with its long lists named, and `slimmedFrom`,
    the digest and size of the file it was made from: a function of those bytes alone."""
    try:
        receipt = json.loads(raw)
    except ValueError:
        return None, []
    if not isinstance(receipt, dict) or receipt.get("schema") != RECEIPT:
        return None, []
    short, moved = slimmed(receipt, folder)
    if not moved:
        return None, []
    short = {**short, "slimmedFrom": {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}}
    return (json.dumps(short, indent=2) + "\n").encode(), moved


def slim_file(path: Path, store: "Store", apply: bool) -> dict:
    """Bring one receipt's file to the form that names its long lists, or say what that would do. Applied, in this
    order: each list is kept in the store and read back; the original is kept there whole, by its digest, and read
    back; then the file is replaced, in one rename. Nothing is replaced whose original is not kept."""
    path = Path(path)
    raw = path.read_bytes()
    row = {"path": str(path), "bytes": len(raw)}
    slim, moved = slim_bytes(raw, store.entries if apply else None)
    if slim is None:
        try:
            document = json.loads(raw)
        except ValueError:
            document = None
        is_receipt = isinstance(document, dict) and document.get("schema") == RECEIPT
        return {**row, "state": "in the form" if is_receipt else "not a receipt", **({"key": document.get("key")} if is_receipt else {})}
    key_ = json.loads(slim).get("key")
    row.update(key=key_, slimBytes=len(slim), slimSha256=hashlib.sha256(slim).hexdigest(), lists=moved,
               original={"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)})
    if not apply:
        return {**row, "state": "would be slimmed"}
    store.keep_original(raw, slim, key_, moved)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}")
    tmp.write_bytes(slim)
    os.replace(tmp, path)
    return {**row, "state": "slimmed"}


def held_to_original(data: bytes, recorded: str, store: "Store") -> bool | str | None:
    """Whether DATA, which is not the bytes a job's result recorded (RECORDED, their digest), is the form `slim` gave
    of exactly those bytes. None: it does not say so (no `slimmedFrom` naming them), and is another file. True: this
    store brought that original to this very form, or holds the original and gives this form of it again. Otherwise
    the reason it cannot be held to it, as a sentence: it was changed since, or nothing here knows the original."""
    try:
        document = json.loads(data)
    except ValueError:
        return None
    named = document.get("slimmedFrom") if isinstance(document, dict) and document.get("schema") == RECEIPT else None
    if not isinstance(named, dict) or named.get("sha256") != recorded:
        return None
    mine = hashlib.sha256(data).hexdigest()
    made = store.slim_of(recorded)
    if made is None:
        original = store.original(recorded)
        if original is not None:
            again, _ = slim_bytes(original, None)
            made = hashlib.sha256(again).hexdigest() if again else None
    if made is None:
        return (f"it names the file its job wrote ({recorded[:12]}, {named.get('bytes'):,} bytes) as its original, and that original is not "
                f"on this machine ({store.root / 'originals'}), so nothing here can hold it to it. It is among the job's outputs in the private "
                "archive (`python3 llm-dlc/tools/artifacts.py list --job ID`, `fetch`): `python3 jobs/readiness.py slim FILE --apply` on the "
                "fetched file keeps it here")
    if made != mine:
        return f"it is not the form `readiness.py slim` gives of the file its job wrote ({recorded[:12]}): it was changed since"
    return True


def entry_lists(receipt: dict, folders) -> dict:
    """Every archive a receipt records, each with its list of entries read (from the receipt, or from the record it
    names) and held to the entries digest the receipt gives it. `read` is one digest over all a reader can read of
    them (each output's digest and runtime scope, each archive's digest, its entries digest and every entry by name),
    the same for a receipt in either form; it is None when a list could not be read, and `missing` and `wrong` say which."""
    rows, missing, wrong, total = [], [], [], 0
    over = hashlib.sha256()
    for output in (receipt.get("offline") or {}).get("outputs") or []:
        if not isinstance(output, dict) or not isinstance(output.get("archives"), list):
            continue
        over.update(json.dumps([output.get("path"), output.get("sha256"), output.get("runtime")], sort_keys=True).encode())
        for archive in output["archives"]:
            said = archives.entries_in(archive) or {}
            row = {"output": output.get("path"), "name": archive.get("name"), "sha256": archive.get("sha256"), "entries": said or None,
                   "list": "record" if isinstance(archive.get("membersRecord"), dict) else "receipt" if isinstance(archive.get("members"), dict) else None}
            try:
                listed = archives.listed(archive, folders)
            except archives.Unavailable as e:
                missing.append({**row, "record": archive["membersRecord"], "why": str(e)})
                rows.append({**row, "state": "missing"})
                continue
            except ValueError as e:
                wrong.append({**row, "why": str(e)})
                rows.append({**row, "state": "wrong"})
                continue
            if listed is not None:
                data = archives.list_bytes(listed)
                found = {"count": len(listed), "sha256": hashlib.sha256(data).hexdigest()}
                if isinstance(archive.get("entries"), dict) and (found["sha256"] != said.get("sha256") or found["count"] != said.get("count")):
                    wrong.append({**row, "why": f"its list has {found['count']} entries with the digest {found['sha256'][:12]}, and the receipt says "
                                                f"{said.get('count')} with {str(said.get('sha256'))[:12]}"})
                    rows.append({**row, "state": "wrong"})
                    continue
                total += len(listed)
                over.update(json.dumps([archive.get("name"), archive.get("sha256"), found]).encode() + data)
            else:
                over.update(json.dumps([archive.get("name"), archive.get("sha256"), said or None]).encode())
            rows.append({**row, "state": "read" if listed is not None else "not listed"})
    return {"key": receipt.get("key"), "archives": rows, "missing": missing, "wrong": wrong,
            "read": None if missing or wrong else {"archives": len(rows), "entries": total, "sha256": over.hexdigest()}}


def lists_in(document, wanted: set[str], folder: Path) -> int:
    """Keep in FOLDER each list of entries that a document holds anywhere (a receipt as it was written, a task's
    inventory) and whose digest is one of WANTED: how many were kept. A list is taken by its digest alone."""
    kept = 0
    stack = [document]
    while stack and wanted:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, dict):
            members = node.get("members")
            if isinstance(members, dict) and members and all(isinstance(v, str) for v in members.values()):
                digest_ = hashlib.sha256(archives.list_bytes(members)).hexdigest()
                if digest_ in wanted:
                    archives.keep_list(folder, members)
                    wanted.discard(digest_)
                    kept += 1
            stack.extend(v for k, v in node.items() if k != "members" and isinstance(v, (dict, list)))
    return kept


class Store:
    """Bundles and receipts on a runner, by key. A bundle is published by one rename and never written again."""

    def __init__(self, root: Path, router=None, access="ordinary") -> None:
        self.root = Path(root).expanduser()
        self.router = router
        self.access = access
        self.readonly_checks = False  # Observers use only local evidence and never publish verification stamps.

    def published(self, k):
        if not self.router:
            return None
        if not storage.HEX.fullmatch(k):
            raise storage.Held("invalid readiness key")
        ref = self.router.confined(f"inputs/{storage.name(self.access)}/{k}")
        return ref if ref.is_dir() else None

    def bundle(self, k: str) -> Path:
        return self.published(k) or self.root / "bundles" / k

    def receipt_path(self, k: str) -> Path:
        if self.router:
            self.router.verify()
            if not storage.HEX.fullmatch(k):
                raise storage.Held("invalid readiness key")
            path = self.router.confined(f"inputs/{storage.name(self.access)}/readiness/receipts/{k}.json")
            if path.exists() or self.access != "ordinary":
                return path
        return self.root / "receipts" / f"{k}.json"

    def receipt(self, k: str) -> dict | None:
        try:
            document = json.loads(self.receipt_path(k).read_text())
        except (OSError, ValueError):
            return None
        if (document.get("storageRef") or {}).get("access", self.access) != self.access:
            return None
        return document if document.get("schema") == RECEIPT and document.get("key") == k else None

    @property
    def entries(self) -> Path:
        """Where the long lists of entries are, each a record by its digest (jobs/archives.py, `keep_list`)."""
        return self.root / "entries"

    def write_receipt(self, receipt: dict) -> dict:
        """Write a key's receipt, and return it as written: with each long list of entries kept as a record of
        its own first, and named by its digest in the receipt (`slimmed`)."""
        receipt, _ = slimmed(receipt, self.entries)
        path = self.receipt_path(receipt["key"])
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}")
        tmp.write_text(json.dumps(receipt, indent=2) + "\n")
        os.replace(tmp, path)
        return receipt

    def original(self, digest: str) -> bytes | None:
        """A receipt's file as it was before `slim` replaced it, by its digest, held to it; None when it is not kept here."""
        try:
            data = gzip.decompress((self.root / "originals" / f"{digest}.json.gz").read_bytes())
        except (OSError, EOFError, ValueError):
            return None
        return data if hashlib.sha256(data).hexdigest() == digest else None

    def slim_of(self, digest: str) -> str | None:
        """The digest of the form `slim` brought an original to, as recorded when it did; None when it never did here."""
        try:
            said = json.loads((self.root / "originals" / f"{digest}.json").read_text())
        except (OSError, ValueError):
            return None
        return said.get("slim", {}).get("sha256") if said.get("schema") == SLIMMED and said.get("original", {}).get("sha256") == digest else None

    def keep_original(self, raw: bytes, slim: bytes, key: str | None, lists: list[dict]) -> dict:
        """Keep a receipt's file whole, by its digest, with the digest of the form it is brought to: written, read
        back and held to its digest before this returns, which is before anyone replaces the file."""
        digest = hashlib.sha256(raw).hexdigest()
        folder = self.root / "originals"
        folder.mkdir(parents=True, exist_ok=True)
        if self.original(digest) is None:
            tmp = folder / f".{digest}.json.gz.{secrets.token_hex(4)}"
            tmp.write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))
            os.replace(tmp, folder / f"{digest}.json.gz")
            if self.original(digest) != raw:
                raise OSError(f"the original {digest[:12]} could not be read back from {folder} as it was written")
        said = {"schema": SLIMMED, "key": key, "original": {"sha256": digest, "bytes": len(raw)},
                "slim": {"sha256": hashlib.sha256(slim).hexdigest(), "bytes": len(slim)}, "lists": lists}
        tmp = folder / f".{digest}.json.{secrets.token_hex(4)}"
        tmp.write_text(json.dumps(said, indent=2) + "\n")
        os.replace(tmp, folder / f"{digest}.json")
        return said["original"]

    def verify(self, k: str) -> list[str]:
        """What is wrong with a key's published bundle against its receipt, read in full: empty when the bytes
        are the ones the receipt names. A bundle that changed since, or is not there, is not handed to anyone."""
        receipt = self.receipt(k)
        if not receipt or receipt.get("state") != "ready":
            return ["no ready receipt"]
        folder, named = self.bundle(k), receipt["bundle"]
        if not folder.is_dir():
            return [f"its bundle is not there ({folder})"]
        have = tree(folder)
        if tree_digest(have) != named["digest"]:
            was = {f["path"]: f["sha256"] for f in named["files"]}
            now_ = {f["path"]: f["sha256"] for f in have}
            changed = sorted(p for p in set(was) | set(now_) if was.get(p) != now_.get(p))
            return [f"its bundle is not what the receipt names: {', '.join(changed[:5])} differ, are missing or were added"]
        return []

    def published_receipt(self, k, repo):
        path = Path(repo) / FOLDER / "receipts" / (storage.name(k) + ".json")
        if not path.is_file() or not self.router:
            return None
        doc = json.loads(path.read_bytes())
        ref = doc.get("storageRef") or {}
        if (ref.get("key") != k or ref.get("role") != "readiness-bundle" or ref.get("access") != self.access
                or not ref.get("archiveReceipt") or not ref.get("archiveManifest")):
            return None
        return doc

    def restore_ready(self, k, repo):
        doc = self.published_receipt(k, repo)
        if doc is None:
            return False
        import replay_storage
        doc = replay_storage.full_readiness(doc, self.router, self.access)
        with tempfile.TemporaryDirectory(dir=self.router.root / "staging") as tmp:
            folder = replay_storage.restore(self.router, doc["storageRef"], replay_storage.artifacts.Reader(cache=Path(tmp)))
        manifest = json.loads((folder / "bundle.json").read_bytes())
        if manifest["key"] != k or manifest["digest"] != doc["bundle"]["digest"]:
            raise storage.Held("restored readiness manifest differs")
        restored = {**doc, "bundle": {"path": str(folder), "digest": manifest["digest"], "files": manifest["files"]}}
        local = Store(self.router.confined(f"inputs/{storage.name(self.access)}/readiness"), self.router, self.access)
        local.write_receipt(restored)
        return True

    def produced(self, tree_sha: str) -> Path:
        return self.root / "produced" / tree_sha

    def produce(self, folder: Path, tree_sha: str) -> Path:
        """Keep a folder a task made for another task to read, by its digest (`read_digest`), and say where: copied
        whole, read against the digest, and put in place by one rename, its files read-only. One that is kept
        already, and still has that digest, is left as it is."""
        kept = self.produced(tree_sha)
        if kept.is_dir() and read_digest(kept)[0] == tree_sha:
            return kept
        kept.parent.mkdir(parents=True, exist_ok=True)
        tmp = kept.with_name(f".{tree_sha[:16]}.{secrets.token_hex(4)}")
        shutil.copytree(folder, tmp, symlinks=True)
        if read_digest(tmp)[0] != tree_sha:
            shutil.rmtree(tmp, ignore_errors=True)
            raise Withheld("outputs", "output-mismatch", f"{folder.name} changed while it was kept: its copy is not the tree the task's run left")
        for path in tmp.rglob("*"):
            if path.is_file() and not path.is_symlink():
                path.chmod(0o444)
        if kept.exists():      # what is at its place is not that tree any more: set aside, never mixed with
            kept.rename(kept.with_name(f".{tree_sha[:16]}-replaced-{secrets.token_hex(4)}"))
        os.rename(tmp, kept)
        return kept

    def pooled(self, url: str) -> tuple[Path, dict] | None:
        """A file this runner fetched from `url` before and verified, with what was recorded of it, when its bytes
        are still those: else nothing, and it is fetched again."""
        name = hashlib.sha256(url.encode()).hexdigest()
        path = self.root / "pool" / name[:2] / name
        try:
            record = json.loads(path.with_name(name + ".json").read_text())
            if record.get("url") == url and digest(path) == record.get("sha256"):
                return path, record
        except (OSError, ValueError):
            pass
        return None

    def pool(self, url: str, path: Path, verified_by: str) -> None:
        """Keep a verified file by the address it came from. Written beside and renamed, so two resolutions that
        fetch one file at once leave one whole copy."""
        name = hashlib.sha256(url.encode()).hexdigest()
        kept = self.root / "pool" / name[:2] / name
        kept.parent.mkdir(parents=True, exist_ok=True)
        tmp = kept.with_name(f".{name}.{secrets.token_hex(4)}")
        shutil.copyfile(path, tmp)
        record = {"url": url, "sha256": digest(tmp), "sha1": digest(tmp, "sha1"), "bytes": tmp.stat().st_size, "verifiedBy": verified_by, "at": now()}
        os.replace(tmp, kept)
        tmp = kept.with_name(f".{name}.json.{secrets.token_hex(4)}")
        tmp.write_text(json.dumps(record) + "\n")
        os.replace(tmp, kept.with_name(name + ".json"))
        self.clear_absent(url)

    def _absent_at(self, url: str) -> Path:
        name = hashlib.sha256(url.encode()).hexdigest()
        return self.root / "absent" / name[:2] / f"{name}.json"

    def absent(self, url: str, ttl: float | None = None) -> dict | None:
        """A confirmed 404/410 recorded for an immutable outside URL on this runner, while within its TTL."""
        ttl = fetch_rule()["absentTtl"] if ttl is None else ttl
        if ttl <= 0:
            return None
        path = self._absent_at(url)
        try:
            record = json.loads(path.read_text())
            if record.get("url") != url:
                return None
            if time.time() - float(record.get("seenAt") or 0) <= ttl:
                return record
        except (OSError, ValueError, TypeError):
            pass
        return None

    def note_absent(self, url: str, status: int = 404) -> None:
        """Record a confirmed 404/410 for an immutable outside URL so later resolutions do not repeat the miss."""
        path = self._absent_at(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        record = {"url": url, "status": int(status), "seenAt": time.time(), "at": now()}
        tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}")
        tmp.write_text(json.dumps(record) + "\n")
        os.replace(tmp, path)

    def clear_absent(self, url: str) -> None:
        self._absent_at(url).unlink(missing_ok=True)

    def _kept_at(self, url: str) -> Path:
        name = hashlib.sha256(url.encode()).hexdigest()
        return self.root / "snapshots" / name[:2] / name

    def keep(self, url: str, path: Path, verified_by: str) -> None:
        """Keep a verified file that its repository may change or drop (a snapshot's file, an index of versions), by
        the address it came from and as it was when fetched: the latest fetch replaces the one before. It is not the
        pool: a file there is taken in place of asking, and this one only when its repository says it no longer has
        it (`kept`). A snapshot repository expires what it serves: the parent POM of three Jackson 3.1 pins was gone
        from Sonatype's snapshots, and from every mirror here, when their setup asked on 2026-12-01 (VF-097 item 12)."""
        kept = self._kept_at(url)
        kept.parent.mkdir(parents=True, exist_ok=True)
        tmp = kept.with_name(f".{kept.name}.{secrets.token_hex(4)}")
        shutil.copyfile(path, tmp)
        record = {"url": url, "sha256": digest(tmp), "sha1": digest(tmp, "sha1"), "bytes": tmp.stat().st_size, "verifiedBy": verified_by, "at": now()}
        os.replace(tmp, kept)
        tmp = kept.with_name(f".{kept.name}.json.{secrets.token_hex(4)}")
        tmp.write_text(json.dumps(record) + "\n")
        os.replace(tmp, kept.with_name(kept.name + ".json"))

    def kept(self, url: str) -> tuple[Path, dict] | None:
        """What this runner kept of a file its repository may drop, with the record of it, when its bytes are still
        the ones recorded: else nothing."""
        path = self._kept_at(url)
        try:
            record = json.loads(path.with_name(path.name + ".json").read_text())
            if record.get("url") == url and digest(path) == record.get("sha256"):
                return path, record
        except (OSError, ValueError):
            pass
        return None

    def keep_from_bundles(self) -> list[dict]:
        """Keep, from the bundles already published here, each file a repository may drop that is not kept yet (a
        snapshot's files and the indexes beside them, by the address the bundle's manifest says each came from), when
        its bytes are the ones the manifest names. For the snapshots this machine fetched before it kept any."""
        added = []
        for manifest in sorted((self.root / "bundles").glob("*/bundle.json")):
            try:
                rows = json.loads(manifest.read_text())["files"]
            except (OSError, ValueError, KeyError):
                continue
            for row in rows:
                url, path = row.get("source"), manifest.parent / str(row.get("path"))
                if not url or not door.mutable(str(row.get("path"))) or self.kept(url) or not path.is_file() or digest(path) != row.get("sha256"):
                    continue
                self.keep(url, path, f"{row.get('verifiedBy') or 'its bundle'} (from the bundle {manifest.parent.name[:12]})")
                added.append({"url": url, "bytes": row.get("bytes"), "bundle": manifest.parent.name})
        return added

    def verify_once(self, k: str) -> list[str]:
        """`verify`, read in full only when the receipt or a file of the bundle changed since the last time (by
        size and time): the scheduler asks at every pass, and a bundle is hundreds of megabytes. Whoever hands a
        bundle to a job reads it in full (`verify`)."""
        folder = self.bundle(k)
        try:
            stat = self.receipt_path(k).stat()
            seen = [[self.receipt_path(k).name, stat.st_size, stat.st_mtime_ns]]
            for root, _, names in os.walk(folder):
                for name in sorted(names):
                    stat = os.lstat(os.path.join(root, name))
                    seen.append([os.path.relpath(os.path.join(root, name), folder), stat.st_size, stat.st_mtime_ns])
        except OSError:
            return self.verify(k)
        signature = hashlib.sha256(json.dumps(sorted(seen)).encode()).hexdigest()
        stamp = self.root / "verified" / f"{k}.json"
        try:
            kept = json.loads(stamp.read_text())
            if kept.get("signature") == signature:
                return kept["wrong"]
        except (OSError, ValueError, KeyError):
            pass
        wrong = self.verify(k)
        if self.readonly_checks:
            return wrong
        stamp.parent.mkdir(parents=True, exist_ok=True)
        tmp = stamp.with_name(f".{stamp.name}.{secrets.token_hex(4)}")
        tmp.write_text(json.dumps({"signature": signature, "wrong": wrong}) + "\n")
        os.replace(tmp, stamp)
        return wrong

    def check(self, k: str, repo=None) -> dict:
        """What a key's receipt says to a job that needs it, in the scheduler's words."""
        if self.router:
            try:
                self.router.verify()
            except (storage.Held, OSError) as exc:
                return {"state": "waiting", "why": str(exc)}
        receipt = self.receipt(k)
        if self.router and repo and (not receipt or not self.bundle(k).is_dir()):
            archive = self.published_receipt(k, repo)
            if archive:
                # Checking withdrawal can fetch and retain archive metadata. A local observation
                # cannot answer in this case and must leave the previous observation in place.
                if self.readonly_checks:
                    raise RuntimeError("live archive check required")
                try:
                    storage.checked_archive(k, archive["storageRef"]["archiveReceipt"])
                except (OSError, ValueError, RuntimeError) as exc:
                    return {"state": "waiting", "why": f"readiness archive unavailable: {exc}"}
                return {"state": "satisfied", "why": "verified archive receipt; restore before the isolated step"}
        if receipt is None:
            return {"state": "waiting", "why": f"readiness {k[:12]} has no receipt here yet"}
        if receipt.get("state") != "ready":
            # A receipt written before VF-088's fix may hold a redirect's signed URL in its reason: shown without the query.
            return {"state": "failed", "why": f"readiness {k[:12]} was withheld at the {receipt.get('stage')} stage "
                                              f"({receipt.get('outcome')}): {without_queries(str(receipt.get('why')))}"}
        wrong = self.verify_once(k)
        if wrong:
            return {"state": "failed", "why": f"readiness {k[:12]}: {wrong[0]}; resolve it again"}
        return {"state": "satisfied", "why": f"readiness {k[:12]} is ready (resolved {receipt.get('at')})"}


def written_after(base: Path, under: list[str], when: float, by: str = "latest") -> list[str]:
    """Every file under the folders `under` of the base that was written after `when`; a folder whose files were
    all written after it is named whole, and the folders `under` themselves stay. A file's time is the later of
    its content's (mtime) and its entry's (ctime): Maven gives a downloaded file the time its repository says it
    was last modified, years before it arrived, and the entry's time cannot be set back. `by: mtime` goes by the
    content's alone, for a base that was copied since (a copy gives every entry the time of the copy)."""
    out = []
    time_of = (lambda st: st.st_mtime) if by == "mtime" else (lambda st: max(st.st_mtime, st.st_ctime))

    def visit(folder: Path, rel: str) -> tuple[bool, list[str]]:
        newer, kept = [], False
        for child in sorted(os.scandir(folder), key=lambda e: e.name):
            here = f"{rel}/{child.name}"
            if child.is_dir(follow_symlinks=False):
                whole, inner = visit(Path(child.path), here)
                if whole:
                    newer.append(here)
                else:
                    kept = True
                    out.extend(inner)
            elif time_of(child.stat(follow_symlinks=False)) > when:
                newer.append(here)
            else:
                kept = True
        return bool(newer) and not kept, newer

    for root in under:
        root = root.strip("/")
        if (base / root).is_dir():
            out.extend(visit(base / root, root)[1])
    return sorted(out)


def left_out(operation: dict) -> list[str]:
    """The paths of its base an operation's view is laid without: the ones it lists (`base.without`), and with
    `base.asOf` everything under the folders it names that was written after its time. The second is how an
    earlier state of a cache is said in one line, when a later pass added a thousand modules to it; it goes by the
    files' own times, which is as good as nobody having touched them since."""
    base = operation["base"]
    without = list(base.get("without") or [])
    if base.get("asOf"):
        when = dt.datetime.fromisoformat(base["asOf"]["time"].replace("Z", "+00:00")).timestamp()
        without += written_after(Path(base["path"]).expanduser(), base["asOf"]["under"], when, base["asOf"].get("by", "latest"))
    return without


def laid_without(operation: dict) -> dict:
    """What a receipt says of how its base was laid, and what a later view of it is compared with."""
    listed = list(operation["base"].get("without") or [])
    without = left_out(operation)
    return {"without": without, "listed": listed, "leftOut": len(without) - len(listed),
            "digest": hashlib.sha256(json.dumps(without[len(listed):]).encode()).hexdigest()}


def drift(receipt: dict) -> str | None:
    """Why a view laid now would not be the one the receipt's resolution ran on, or None: with `base.asOf`, a
    file whose time changed since moves in or out of the earlier state."""
    was = ((receipt.get("base") or {}).get("asOf") or {})
    if not was:
        return None
    now_ = laid_without(receipt["operation"])
    return None if now_["digest"] == was.get("digest") else \
        f"the base's earlier state (asOf {was.get('time')}) leaves out {now_['leftOut']} path(s) now and left out {was.get('leftOut')} when it was resolved"


def overlay(base: Path, without: list[str], files: dict[str, Path], dest: Path, walk=()) -> Path:
    """A view of the base with `files` laid over it and the `without` paths absent, as symbolic links. A folder on
    the way to something laid over or left out is made here, with a link for each thing in it; every other folder
    is one link, so a base of many gigabytes costs a few hundred links. A folder named in `walk` is laid file by
    file all the way down, for a tool that walks a tree and does not follow a linked folder. A `without` path
    that ends in a slash leaves an empty folder in its place (a temporary folder of the view's own)."""
    dest.mkdir(parents=True, exist_ok=True)
    special = {p.strip("/") for p in [*without, *files]}
    walked = {p.strip("/") for p in walk}
    on_the_way = {s[:i] for s in special for i, c in enumerate(s) if c == "/"}.__contains__

    def lay(folder: Path, rel: str, deep: bool) -> None:
        for child in sorted(folder.iterdir()):
            here = f"{rel}/{child.name}" if rel else child.name
            if here in special:
                continue                       # left out, or laid over below
            if child.is_symlink() and child.is_dir() and on_the_way(here):
                raise Withheld("base", "linked-folder", f"{here} in the base is a link to a folder, and something under it is to be laid "
                                                         "over or left out: that would be done to the folder it links to")
            if child.is_dir() and not child.is_symlink() and (deep or here in walked or on_the_way(here)):
                (dest / here).mkdir(exist_ok=True)
                lay(child, here, deep or here in walked)
            else:
                (dest / here).symlink_to(child)
    if base.is_dir():
        lay(base, "", False)
    for path in without:
        if path.endswith("/"):
            (dest / path.strip("/")).mkdir(parents=True, exist_ok=True)
    for rel, source in files.items():
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        (dest / rel).symlink_to(source)
    return dest


def shown(url: str | None) -> str | None:
    """A URL as it may be written down: without its query or fragment. A storage host that a repository redirects
    a download to puts the request's credentials there (an S3 presigned URL's X-Amz-Signature and Security-Token,
    VF-088), and a receipt, a log or a job's result is committed and published. Nothing the fetcher records needs
    the query: a source is a folder, and a file is named by its path."""
    if not url:
        return url
    cut = min((i for i in (url.find("?"), url.find("#")) if i >= 0), default=-1)
    return url if cut < 0 else url[:cut] + "?…"


_QUERY = re.compile(r"""(\b[a-z][a-z0-9+.\-]*://[^\s?#"'<>]*)[?#][^\s"'<>,;)]*""")


def without_queries(text: str) -> str:
    """Every URL in `text` as `shown` writes it."""
    return _QUERY.sub(lambda m: m.group(1) + "?…", text) if text else text


class Withheld(Exception):
    """A resolution that cannot go on: the stage, the named outcome, and why. Every URL in the reason and the
    address asked are kept without their queries (`shown`), since both are written into receipts and logs."""

    def __init__(self, stage: str, outcome: str, why: str, asked: str | None = None) -> None:
        why = without_queries(why)
        super().__init__(why)
        self.stage, self.outcome, self.why = stage, outcome, why
        self.asked = shown(asked)  # for `unauthorized-source`: the URL that was asked for and may not be fetched
        self.kept = None          # for `unverifiable`, when the caller gave a place aside: the file, which is never staged
        self.status = None        # for `repository-unavailable` or confirmed HTTP 404/410 `absent`: the HTTP status
        self.cached = False       # True when an immutable `absent` was answered from the store's negative-miss cache


def under_source(url: str, source: str) -> bool:
    """Whether an address is under a source: the same scheme, host and port, a path under the source's as a folder,
    and no user part."""
    asked, allowed = urlsplit(url), urlsplit(source)
    folder = allowed.path if allowed.path.endswith("/") else allowed.path + "/"
    try:
        same = (asked.scheme, asked.hostname, asked.port) == (allowed.scheme, allowed.hostname, allowed.port)
    except ValueError:
        return False
    return same and asked.username is None and asked.path.startswith(folder)


def authorise(url: str, allow: list[str], local_ok: bool = True, local: list | None = None, mode: str | None = None,
              note: bool = False) -> str:
    """Raises unless `url` is under a source the runner allows: the same scheme, host and port, a path under the
    source's as a folder, no user part and no `..`. `https://repo.example.org` does not allow `repo.example.org.evil`.
    A mirror on this machine itself (a folder, a repository on its loopback: `outside`) needs no permission: the
    allow list is about what the machine asks of others (the user, 2026-11-28). `local_ok=False` is for a redirect
    from outside, which is never followed back into the machine.

    Returns "local", "listed" or "unlisted". An unlisted https source is "unlisted" under the mode "warn" (the
    default, `unlisted_mode`), and raises under "refuse"; an unlisted source that is not https always raises.
    `note`: a request that is being made, not a question asked beforehand, so an unlisted one is recorded in
    `NOTICED` for the receipt."""
    asked = urlsplit(url)
    # `..` as it is written and as a server reads it (%2e%2e), and nothing left to decode a second time (%252e):
    # refused wherever it leads, a folder of this machine included, since a path of a file is built from what a
    # tool asked for.
    once = unquote(asked.path)
    if ".." in asked.path.split("/") or ".." in once.split("/") or "\\" in once or "%" in once:
        raise Withheld("fetch", "unauthorized-source", f"{url} is not the address of a file of a source: its path leads out of a folder, or is "
                                                       "written to be decoded twice", asked=url)
    if local_ok and not outside(url, local):
        return "local"

    if any(under_source(url, source) for source in allow):
        return "listed"
    mode = mode or NOTICED.get("mode") or fetch_rule()["unlisted"]
    if mode != "warn" or asked.scheme != "https" or asked.username is not None or asked.password is not None:
        why = ("it is not https, which a source no one allowed must be" if asked.scheme != "https" and mode == "warn" else
               "it has a user part" if asked.username is not None or asked.password is not None else
               "this resolution asks no source outside the list (fetch.unlisted, or the runner's fetch_unlisted, is refuse)")
        raise Withheld("fetch", "unauthorized-source", f"{url} is not under a source this runner may fetch from ({', '.join(allow) or 'none'}), "
                                                       f"and {why}", asked=url)
    if note:
        with _NOTICE_LOCK:
            seen = NOTICED["unlisted"].setdefault(folder_of(url), {"folder": folder_of(url), "first": shown(url), "requests": 0})
            seen["requests"] += 1
    return "unlisted"


def lists_in_force(allow, rule: dict, replace: dict) -> tuple[dict, str]:
    """What `authorise` looks at beside the address and the operation, and its digest. These settings change outside Git. A receipt
    names the digest under `resolvedBy`, and the runner keeps each version (build/jobs/workloads/resolution.py)."""
    lists = {"allow": list(allow), "local": list(rule["local"]), "unlisted": rule["unlisted"],
             "replace": {str(k).rstrip("/") + "/": str(v) for k, v in replace.items()}}
    return lists, hashlib.sha256(json.dumps(lists, sort_keys=True).encode()).hexdigest()


def replacements() -> dict:
    """The stand-ins for repositories that are gone, by the address an operation names: what a person approved on
    this machine (the runner's grants, handed to a resolution as ITL_FETCH_REPLACE). The stand-in is asked in place
    of the repository, never after it: a repository that is gone costs a failed request for every file."""
    try:
        said = json.loads(os.environ.get("ITL_FETCH_REPLACE") or "{}")
    except ValueError:
        said = {}
    return {str(k).rstrip("/") + "/": str(v) for k, v in said.items()} if isinstance(said, dict) else {}


def sources_of(operation: dict, replace: dict | None = None) -> list[dict]:
    """The repositories a resolution of an operation asks, in its order: each as the operation names it, and the
    address that is asked, which is its stand-in where this machine has one."""
    replace = replacements() if replace is None else replace
    return [{"repository": url, "asked": replace.get(str(url).rstrip("/") + "/", url)} for url in operation.get("repositories") or []]


def asks_of(operation: dict, replace: dict | None = None) -> list[dict]:
    """The sources an operation's own words say a resolution of it fetches from: each repository (its stand-in,
    where the machine has one), and each pinned input that the view will not have (the base lacks it, or it is
    under a path the operation leaves out)."""
    base = Path((operation.get("base") or {}).get("path") or "/nowhere").expanduser()
    without = [w.strip("/") for w in (operation.get("base") or {}).get("without") or []]
    out = [{"url": s["asked"], "for": "a repository" if s["asked"] == s["repository"] else f"the stand-in for the repository {s['repository']}"}
           for s in sources_of(operation, replace)]
    out += [{"url": url, "for": "an Ivy repository"} for url in (door_of(operation) or {}).get("ivy") or []]
    for pin in operation.get("pinned") or []:
        rel = str(pin.get("path") or "").strip("/")
        if pin.get("url") and (not (base / rel).exists() or any(rel == w or rel.startswith(w + "/") for w in without)):
            out.append({"url": pin["url"], "for": f"the pinned input {rel}"})
    return out


def not_allowed(operation: dict, allow: list[str], local: list | None = None, replace: dict | None = None,
                mode: str | None = None) -> list[dict]:
    """Of the sources an operation asks for (`asks_of`), those this runner may not fetch from: outside sources
    that no allowed folder covers (a mirror on this machine is never one of them). A resolution of it
    would be withheld as `unauthorized-source` at its first fetch from one: said before it is admitted, it is a
    question for whoever decides what the machine fetches from, and no job is spent on it. Under the mode "warn"
    (`mode`, else the operation's own, else the rule's) an unlisted https source is not one of them: it is fetched,
    warned and proposed, and only what no mode allows waits."""
    out = []
    mode = mode or ((operation.get("fetch") or {}).get("unlisted") if (operation.get("fetch") or {}).get("unlisted") in UNLISTED_MODES else None)
    for ask in asks_of(operation, replace):
        try:
            authorise(ask["url"], allow, local=local, mode=mode or fetch_rule()["unlisted"])
        except Withheld:
            out.append(ask)
    return out


def _internal(url: str) -> bool:
    """Whether a URL names an address of a private, loopback, link-local or otherwise reserved network by its number
    (10.0.0.1, 169.254.169.254, [fd00::1]): where an answer from outside must never send a request. A name is not
    looked up here, so a name that resolves to such an address is not caught: the hard limit is on what is written."""
    import ipaddress
    host = (urlsplit(url).hostname or "").strip("[]")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host in ("localhost",) or host.endswith(".localhost")
    return address.is_private or address.is_loopback or address.is_link_local or address.is_reserved or address.is_multicast or address.is_unspecified


class _EveryHop(HTTPRedirectHandler):
    """A source that redirects is followed never across the machine's edge. A mirror on this machine may send on to
    another address of this machine, and not to one outside it: a source outside is asked by its own address, where
    the request takes its turn and is counted as one that left the machine. An outside source may never send a
    request back into the machine. Under "refuse" a hop is followed only to an allowed address. Under "warn" (the
    default) a source may send on to any https address outside the machine: from a listed source that is the
    source's choice (repo.spring.io to its storage) and is noted, not warned; from an unlisted one it was warned
    already. Each hop is judged by where the chain is at that hop, not by where it began, and each is noted."""

    def __init__(self, allow: list[str], from_local: bool = False, mode: str | None = None) -> None:
        self.allow, self.from_local, self.mode = allow, from_local, mode

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if self.from_local and outside(newurl):
            raise Withheld("fetch", "unauthorized-source", f"{req.full_url} is on this machine and sends on to {newurl}, outside it: a source outside "
                                                           "is named among the operation's repositories and asked by its own address, never by way of a mirror here")
        mode = self.mode or NOTICED.get("mode") or fetch_rule()["unlisted"]
        if not self.from_local and (not outside(newurl) or _internal(newurl)):
            raise Withheld("fetch", "unauthorized-source", f"{req.full_url} is outside this machine and sends the request on to {newurl}, "
                                                           "which is this machine or its own network: never followed", asked=newurl)
        origin, target = urlsplit(req.full_url), urlsplit(newurl)
        cdn = (origin.scheme == target.scheme == "https" and target.port in (None, 443)
               and any(under_source(req.full_url, s) for s in self.allow)
               and (origin.hostname, target.hostname) in {
                   ("github.com", "release-assets.githubusercontent.com"), ("github.com", "objects.githubusercontent.com"),
                   ("services.gradle.org", "downloads.gradle.org"), ("repo1.maven.org", "repo.maven.apache.org")})
        if (mode == "warn" or cdn) and not self.from_local and outside(newurl) and target.scheme == "https" and target.username is None:
            authorise(newurl, [newurl.split("?")[0].rsplit("/", 1)[0] + "/"], local_ok=False)      # the path checks alone
        else:
            authorise(newurl, self.allow, local_ok=self.from_local, mode=mode)
        NOTICED["redirects"].append({"from": shown(req.full_url), "to": shown(newurl), "code": code})
        if getattr(self, "turns", None) is not None and origin.hostname != target.hostname:
            # A redirect changes the host that owns the socket. Never hold two host locks.
            self.turns.close()
            self.turns.enter_context(turn(newurl))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


# How this machine asks a repository outside it (llm-dlc/operating-notes.md, "Fetches of a build's inputs go through
# one queue"; updated by brief 19 and on 2026-12-15). Bounded concurrency per host across every job, checkout or
# store on the machine: up to `cdnPerHost` (6) concurrent requests with `cdnGap` (0.0s) for known CDNs (`cdnHosts`),
# and `perHost` (1) at a time with `gap` (0.2s) for other outside hosts, with per-host overrides (`hostLimits`,
# `hostGaps`). Any HTTP 429 or 503 dynamically throttles that host across all processes (dropping to 1 on 429 or
# halving on 503, with a minimum 0.5s gap during cooldown) and ramps back up cleanly once the cooldown passes.
# `absentTtl`: seconds to cache confirmed HTTP 404/410 misses for immutable outside URLs. `warnFiles`, `warnBytes`:
# above either, a resolution says so and goes on. `local`: the hosts that are this machine itself, which take no turn
# and are not counted. `slots`: how many fetch runs that may ask outside go on at once on the machine (`fetch_slot`).
# The runner's settings replace them (ITL_FETCH_RULE).
#
# `unlisted` says what a request to an outside source that no allowed folder covers does (the user, 2026-11-29):
# "warn", the default, lets it go ahead when it is https, records it (`noticed`) so that its receipt warns and the
# source is proposed for the list, and leaves the judgment of whether to fetch it to the agent who wrote the
# operation; "refuse" withholds it as `unauthorized-source`, as every unlisted source was before, for a brief or
# a gate that must show nothing outside was asked (an operation's own `fetch.unlisted` says the same for it alone).
# What no mode allows: a path that leads out of a folder or is written to be decoded twice, a user part in the
# address, an unlisted source that is not https, and an answer from outside that sends the request back into
# this machine. A listed source may send a request on to another outside host (repo.spring.io to its storage):
# that is followed and noted, not warned, since the source chose it.
CDN_HOSTS = [
    "repo.maven.apache.org",
    "repo1.maven.org",
    "plugins.gradle.org",
    "repo.spring.io",
    "dl.google.com",
    "services.gradle.org",
    "repo.gradle.org",
    "maven.repository.redhat.com",
    "central.sonatype.com",
    "storage.googleapis.com",
    "ajax.googleapis.com",
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
]
FETCH_RULE = {
    "gap": 0.2,
    "perHost": 1,
    "cdnPerHost": 6,
    "cdnGap": 0.0,
    "cdnHosts": list(CDN_HOSTS),
    "hostLimits": {},
    "hostGaps": {},
    "warnFiles": 1000,
    "warnBytes": 2 ** 30,
    "local": ["127.0.0.1", "localhost", "::1"],
    "slots": 10,
    "unlisted": "warn",
    "absentTtl": 86400,
}
UNLISTED_MODES = ("warn", "refuse")
BACKOFF_WINDOW_MIN = 60.0       # minimum cooldown after a 429/503 before ramping concurrency back up
BACKOFF_GAP_MIN = 0.5           # minimum per-host gap while throttled
BACKOFF_RECOVER_CLEAN = 8       # clean responses after cooldown before incrementing concurrency by 1
BACKOFF_STALE_SECONDS = 300.0   # drop an expired throttle state automatically after this quiet window


def fetch_rule() -> dict:
    try:
        said = json.loads(os.environ.get("ITL_FETCH_RULE") or "{}")
    except ValueError:
        said = {}
    rule = {
        **FETCH_RULE,
        "local": list(FETCH_RULE["local"]),
        "cdnHosts": list(FETCH_RULE["cdnHosts"]),
        "hostLimits": dict(FETCH_RULE["hostLimits"]),
        "hostGaps": dict(FETCH_RULE["hostGaps"]),
    }
    if not isinstance(said, dict):
        return rule
    for k, v in said.items():
        if k not in FETCH_RULE:
            continue
        if k == "unlisted":
            if v in UNLISTED_MODES:
                rule[k] = v
        elif k in ("local", "cdnHosts"):
            if isinstance(v, list) and all(isinstance(x, str) for x in v):
                rule[k] = list(v)
        elif k == "hostLimits":
            if isinstance(v, dict):
                rule[k] = {str(h).lower(): max(1, int(n)) for h, n in v.items() if type(n) in (int, float) and n >= 1}
        elif k == "hostGaps":
            if isinstance(v, dict):
                rule[k] = {str(h).lower(): max(0.0, float(n)) for h, n in v.items() if type(n) in (int, float) and n >= 0}
        elif k in ("perHost", "cdnPerHost", "slots"):
            if type(v) in (int, float) and v >= 1:
                rule[k] = int(v)
        elif type(v) in (int, float):
            rule[k] = v
    return rule


# What this process fetched from outside its allowed folders, and the redirects its sources sent it on: read into
# the receipt of the resolution that asked (`_resolve` starts each one afresh). Each unlisted source by the folder
# that would allow it (`folder_of`), with the first address asked under it and how often.
_NOTICE_LOCK = threading.Lock()
NOTICED = {"unlisted": {}, "redirects": []}


def folder_of(url: str) -> str:
    """The folder a person would allow to cover `url`: the host and the first part of its path (an organisation on
    a code host, a repository's root on a Maven host), so that one grant covers what one owner publishes."""
    parts = urlsplit(url)
    first = [p for p in parts.path.split("/") if p][:1]
    return f"{parts.scheme}://{parts.netloc}/" + (f"{first[0]}/" if first else "")


def unlisted_warning(unlisted: list[dict]) -> str:
    """The receipt's warning for the sources a resolution fetched from outside the list."""
    return ("this resolution fetched from " + ", ".join(f"{u['folder']} ({u['requests']} request(s), first {u['first']})" for u in unlisted) +
            ": outside the sources this machine allows. Each is proposed for the list (`pipeline.py sources`); a person "
            "adds it with `pipeline.py sources allow FOLDER`, or says why not")


def unlisted_mode(operation: dict | None = None) -> str:
    """The mode for an operation: its own `fetch.unlisted`, else the runner's rule."""
    said = ((operation or {}).get("fetch") or {}).get("unlisted")
    return said if said in UNLISTED_MODES else fetch_rule()["unlisted"]


def outside(url: str, local: list | None = None) -> bool:
    """Whether a URL leaves this machine: not a file of its own, and not a host the rule calls local (its loopback).
    `local`: the rule's list as someone who has the runner's settings read it; else the one this process was given."""
    parts = urlsplit(url)
    return parts.scheme != "file" and parts.hostname not in (fetch_rule()["local"] if local is None else local)


def fetch_queue() -> Path:
    """The one file every fetch to outside on this machine takes its turn by. Under the user's own home as the
    system knows it, not $HOME, which a job may have been given another of; ITL_FETCH_QUEUE names another (a test)."""
    return Path(os.environ.get("ITL_FETCH_QUEUE") or Path(pwd.getpwuid(os.getuid()).pw_dir) / ".cache/in-the-loop/fetch-queue.lock")


def _base_host_policy(host: str, rule: dict | None = None) -> tuple[int, float]:
    """Configured (concurrency limit, gap seconds) for `host` before dynamic throttle adjustments."""
    rule = fetch_rule() if rule is None else rule
    key = (host or "").lower()
    is_cdn = key in {h.lower() for h in rule["cdnHosts"]}
    host_limits = {h.lower(): v for h, v in rule["hostLimits"].items()}
    host_gaps = {h.lower(): v for h, v in rule["hostGaps"].items()}
    limit = max(1, int(host_limits[key])) if key in host_limits else max(1, int(rule["cdnPerHost"] if is_cdn else rule["perHost"]))
    gap = max(0.0, float(host_gaps[key])) if key in host_gaps else max(0.0, float(rule["cdnGap"] if is_cdn else rule["gap"]))
    return limit, gap


def _hosts_file(queue_path: Path | None = None) -> Path:
    path = fetch_queue() if queue_path is None else queue_path
    return path.with_name(f"{path.name}.hosts")


def _read_host_throttle(host: str, queue_path: Path | None = None) -> dict | None:
    hosts_path = _hosts_file(queue_path)
    if not hosts_path.exists():
        return None
    try:
        data = json.loads(hosts_path.read_text() or "{}")
    except (OSError, ValueError):
        return None
    entry = data.get((host or "").lower()) if isinstance(data, dict) else None
    return entry if isinstance(entry, dict) else None


def host_policy(host: str, rule: dict | None = None, queue_path: Path | None = None) -> tuple[int, float]:
    """Effective (concurrency limit, gap seconds) for `host`, combining static CDN/per-host config with any active
    cross-process throttle state from recent HTTP 429/503 responses."""
    base_limit, base_gap = _base_host_policy(host, rule)
    state = _read_host_throttle(host, queue_path)
    if not state:
        return base_limit, base_gap
    now_ts = time.time()
    until = float(state.get("until") or 0)
    if now_ts - until >= BACKOFF_STALE_SECONDS:
        return base_limit, base_gap
    limit = min(base_limit, max(1, int(state.get("limit") or 1)))
    gap = max(base_gap, float(state.get("gap") or 0)) if now_ts < until else base_gap
    return limit, gap


def note_host_throttle(host: str, status: int, wait: float, rule: dict | None = None, queue_path: Path | None = None,
                       cooldown: float | None = None) -> dict:
    """Record an HTTP 429/503 from `host` in the shared queue state so every process on the machine immediately
    reduces concurrency and spaces requests to that host."""
    key = (host or "").lower()
    base_limit, base_gap = _base_host_policy(key, rule)
    hosts_path = _hosts_file(queue_path)
    hosts_path.parent.mkdir(parents=True, exist_ok=True)
    now_ts = time.time()
    window = max(wait * 2.0, BACKOFF_WINDOW_MIN) if cooldown is None else max(0.0, float(cooldown))
    with open(hosts_path, "a+") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        held.seek(0)
        try:
            data = json.loads(held.read() or "{}")
        except ValueError:
            data = {}
        if not isinstance(data, dict):
            data = {}
        prev = data.get(key) if isinstance(data.get(key), dict) else {}
        current = min(base_limit, max(1, int(prev.get("limit") or base_limit)))
        new_limit = 1 if status == 429 else max(1, current // 2)
        entry = {"limit": new_limit, "gap": max(base_gap, BACKOFF_GAP_MIN), "until": now_ts + window,
                 "clean": 0, "status": int(status), "updatedAt": now_ts}
        data[key] = entry
        held.seek(0)
        held.truncate()
        held.write(json.dumps(data))
    return entry


def note_host_ok(host: str, rule: dict | None = None, queue_path: Path | None = None) -> None:
    """Step a previously throttled host back toward its configured limit once its cooldown has passed."""
    key = (host or "").lower()
    hosts_path = _hosts_file(queue_path)
    if not hosts_path.exists() or _read_host_throttle(key, queue_path) is None:
        return
    base_limit, _ = _base_host_policy(key, rule)
    now_ts = time.time()
    with open(hosts_path, "a+") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        held.seek(0)
        try:
            data = json.loads(held.read() or "{}")
        except ValueError:
            data = {}
        if not isinstance(data, dict) or not isinstance(data.get(key), dict):
            return
        entry = data[key]
        until = float(entry.get("until") or 0)
        if now_ts < until:
            return
        limit = max(1, int(entry.get("limit") or 1))
        if now_ts - until >= BACKOFF_STALE_SECONDS or limit >= base_limit:
            data.pop(key, None)
        else:
            clean = int(entry.get("clean") or 0) + 1
            if clean >= BACKOFF_RECOVER_CLEAN:
                limit += 1
                clean = 0
            if limit >= base_limit:
                data.pop(key, None)
            else:
                data[key] = {**entry, "limit": limit, "clean": clean, "updatedAt": now_ts}
        held.seek(0)
        held.truncate()
        held.write(json.dumps(data))


@contextlib.contextmanager
def turn(url: str):
    """This request's turn in the machine's queue, bounded per host across processes. A request to this machine
    itself (a folder, loopback) takes none."""
    if not outside(url):
        yield
        return
    path, host = fetch_queue(), (urlsplit(url).hostname or "").lower()
    path.parent.mkdir(parents=True, exist_ok=True)
    host_digest = hashlib.sha256(host.encode()).hexdigest()

    def slot_file(n: int) -> Path:
        return path.with_name(f"{path.name}.{host_digest}" + ("" if n == 1 else f".{n}"))

    def clock(finish: bool = False, reserve: float | None = None, begin: float | None = None) -> float:
        # Keep the existing shared clock readable by older runners. Its lock never spans network I/O.
        # They look up hosts only, so the time of the last actual start has a name that no host can have.
        begun = host + "#begun"
        with open(path, "a+") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            held.seek(0)
            try:
                last = json.loads(held.read() or "{}")
            except ValueError:
                last = {}
            if not isinstance(last, dict):
                last = {}
            prev = float(last.get(host) or 0)
            now_ts = time.time()
            if reserve is not None:
                start = max(now_ts, prev + reserve)
                if start - now_ts > 60:
                    start = now_ts + 60
                last[host] = start
                held.seek(0)
                held.truncate()
                held.write(json.dumps(last))
                return start - now_ts
            if begin is not None:
                before = float(last.get(begun) or 0)
                # A start in the future means that the machine's clock was set back: nothing to wait for.
                if before <= now_ts and (left := before + begin - now_ts) > 0:
                    return left
                last[begun] = now_ts
                held.seek(0)
                held.truncate()
                held.write(json.dumps(last))
                return 0.0
            if finish:
                last[host] = max(prev, now_ts)
                held.seek(0)
                held.truncate()
                held.write(json.dumps(last))
            return prev

    held_slot = None
    while held_slot is None:
        limit, gap = host_policy(host, queue_path=path)
        if limit <= 1:
            candidate = open(slot_file(1), "a")
            try:
                fcntl.flock(candidate, fcntl.LOCK_EX)
                held_slot = candidate
            except Exception:
                candidate.close()
                raise
            limit, gap = host_policy(host, queue_path=path)
        else:
            for n in range(1, limit + 1):
                candidate = open(slot_file(n), "a")
                try:
                    fcntl.flock(candidate, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    held_slot = candidate
                    break
                except OSError:
                    candidate.close()
            if held_slot is None:
                time.sleep(0.02)

    try:
        if gap > 0:
            wait = (clock() + gap - time.time()) if limit <= 1 else clock(reserve=gap)
            if 0 < wait <= 60:
                time.sleep(wait)
            # A reservation is a plan. The one before may have woken late, so keep the gap to its actual start.
            while (left := clock(begin=gap)) > 0:
                time.sleep(left)
        yield
    finally:
        try:
            clock(finish=True)
        finally:
            held_slot.close()


@contextlib.contextmanager
def fetch_slot(sources: list[str]):
    """One of the machine's fetch slots, for as long as a fetch run lasts that may ask a repository outside the
    machine: at most `slots` such runs go on at once, whichever job, runner, checkout or store each is for. Their
    requests still take their turns per host (`turn`: a bounded number at once to each host); what a slot bounds is
    how many build tools wait on those turns at once. A run whose every source is on the machine takes none. Yields
    which slot it has and how long it waited."""
    if not any(outside(url) for url in sources):
        yield None
        return
    slots, folder, started = max(1, int(fetch_rule()["slots"])), fetch_queue().parent, time.monotonic()
    folder.mkdir(parents=True, exist_ok=True)
    while True:
        for n in range(slots):
            held = open(folder / f"fetch-slot-{n + 1}.lock", "a+")
            try:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                held.close()
                continue
            try:
                yield {"slot": n + 1, "of": slots, "waitedSeconds": round(time.monotonic() - started, 1)}
            finally:
                held.close()
            return
        time.sleep(0.5)


def _retry_after(headers) -> float:
    """What a repository that refuses for now asks this client to wait, in seconds: at most two minutes, five when it says nothing."""
    said = str((headers or {}).get("Retry-After") or "").strip()
    return min(float(said), 120.0) if said.isdigit() else 5.0


_DOWNLOAD_LOCK = threading.Lock()
_ACTIVE_DOWNLOADS = {}
_DOWNLOAD_PHASES = 0
_PHASE_SLOTS = []


class _DownloadPhase:
    def __init__(self) -> None:
        self.slot = None


@contextlib.contextmanager
def download_phase():
    """Keep a resolution's on-miss download slot held from its first outside fetch until the active fetch phase ends,
    then release it immediately before offline verification runs. A phase whose inputs are all local or cached takes
    no download slot at all."""
    global _DOWNLOAD_PHASES
    phase = _DownloadPhase()
    with _DOWNLOAD_LOCK:
        _DOWNLOAD_PHASES += 1
        _PHASE_SLOTS.append(phase)
    try:
        yield phase
    finally:
        stacks = []
        with _DOWNLOAD_LOCK:
            if phase in _PHASE_SLOTS:
                _PHASE_SLOTS.remove(phase)
            _DOWNLOAD_PHASES = max(0, _DOWNLOAD_PHASES - 1)
            if _DOWNLOAD_PHASES == 0:
                for claim, entry in list(_ACTIVE_DOWNLOADS.items()):
                    if entry[1] <= 0:
                        stacks.append(_ACTIVE_DOWNLOADS.pop(claim)[0])
        for stack in stacks:
            stack.close()


@contextlib.contextmanager
def download_capacity(url):
    state = os.environ.get("ITL_DOWNLOAD_STATE")
    if not state or not outside(url):
        yield
        return
    claim = state, os.environ["VERIFY_JOB_ID"], os.environ["ITL_DOWNLOAD_CLAIM"]
    with _DOWNLOAD_LOCK:
        if claim not in _ACTIVE_DOWNLOADS:
            with contextlib.ExitStack() as stack:
                waited = stack.enter_context(assembly_capacity.on_miss(*claim))
                slot = stack.enter_context(fetch_slot([url]))
                with _NOTICE_LOCK:
                    NOTICED["downloadWaitSeconds"] = NOTICED.get("downloadWaitSeconds", 0.0) + waited + (slot or {}).get("waitedSeconds", 0)
                _ACTIVE_DOWNLOADS[claim] = [stack.pop_all(), 0, slot]
        entry = _ACTIVE_DOWNLOADS[claim]
        entry[1] += 1
        if entry[2] is not None:
            for phase in _PHASE_SLOTS:
                if phase.slot is None:
                    phase.slot = entry[2]
    try:
        yield
    finally:
        to_close = None
        with _DOWNLOAD_LOCK:
            entry = _ACTIVE_DOWNLOADS.get(claim)
            if entry is not None:
                entry[1] -= 1
                if entry[1] <= 0 and _DOWNLOAD_PHASES == 0:
                    to_close = _ACTIVE_DOWNLOADS.pop(claim)[0]
        if to_close is not None:
            to_close.close()


def download(url: str, dest: Path, allow: list[str], timeout: float = 120, ends: list | None = None) -> int:
    """One file from an authorised source, with no proxy, in its turn (`turn`). Raises Withheld with
    `unauthorized-source`, `absent` (the source answers and does not have it) or `repository-unavailable`. A
    repository that says "not now" (429, 503) is asked once more, after the time it names; a second refusal ends it.
    `ends`: a list that is given the address the answer came from, which is another than `url` where the source
    sent the request on (a publisher's "latest" names its release so)."""
    authorise(url, allow, note=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.part")
    try:
        for attempt in (1, 2):
            try:
                with download_capacity(url), contextlib.ExitStack() as turns:
                    turns.enter_context(turn(url))
                    hops = _EveryHop(allow, from_local=not outside(url))
                    hops.turns = turns
                    with build_opener(ProxyHandler({}), hops).open(url, timeout=timeout) as response, open(tmp, "wb") as out:
                        shutil.copyfileobj(response, out)
                        said, got = str(response.headers.get("Content-Length") or "").strip(), out.tell()
                        final_url = response.geturl()
                        if ends is not None:
                            ends[:] = [final_url]
                    if said.isdigit() and int(said) != got:
                        # The client reads a body in pieces and takes a connection that closed early for its end: said here.
                        raise Withheld("fetch", "repository-unavailable", f"{url}: the answer was cut short ({got:,} of {int(said):,} bytes)")
                if outside(final_url):
                    note_host_ok(urlsplit(final_url).hostname or "")
                break
            except Withheld:
                raise
            except urllib.error.HTTPError as e:
                wait = _retry_after(e.headers)
                throttled_url = getattr(e, "url", None) or url
                e.close()
                if e.code in (404, 410):
                    if outside(throttled_url):
                        note_host_ok(urlsplit(throttled_url).hostname or "")
                    absent = Withheld("fetch", "absent", f"{url}: HTTP {e.code}")
                    absent.status = e.code
                    raise absent from None
                if e.code in (429, 503):
                    if outside(throttled_url):
                        note_host_throttle(urlsplit(throttled_url).hostname or "", e.code, wait)
                    if attempt == 1:
                        time.sleep(wait)
                        continue
                refused = Withheld("fetch", "repository-unavailable", f"{url}: HTTP {e.code}" + (
                    ", twice: the repository asks this client to stop, and it is not asked a third time" if e.code in (429, 503) else ""))
                refused.status = e.code
                raise refused from None
            except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError, http.client.HTTPException, ValueError) as e:
                # An answer cut short, a status line that is none, an address the client cannot write: each is a
                # repository that could not be asked, with a name, and never an exception that ends the resolver.
                if isinstance(getattr(e, "reason", e), FileNotFoundError):     # a repository that is a folder (file://), and has no such file
                    raise Withheld("fetch", "absent", f"{url}: no such file") from None
                raise Withheld("fetch", "repository-unavailable", f"{url}: {type(e).__name__}: {getattr(e, 'reason', e)}") from None
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)      # whatever ended it: no part of a file stays where a file is expected
    return dest.stat().st_size


def incoming(staging: Path) -> Path:
    """Where a file is while nothing has vouched for it yet: beside the staging folder, never in it. Staging holds
    verified files alone at every moment, since an open door serves from it and a task may read it."""
    return staging.with_name(staging.name + ".incoming")


VOUCHERS = ("sha1", "sha256", "sha512")      # the checksums a repository may serve beside a file, in the order they are asked for
BY_SIGNATURE = "nothing: a detached signature, which the build checks against its own keys"
SIGNATURE_LIMIT = 64 * 1024                  # bytes: a detached signature is a few hundred
ARMORED = re.compile(rb"\A-----BEGIN PGP (SIGNATURE|MESSAGE)-----\n(.*?)\n-----END PGP \1-----\Z", re.S)
SIGNATURE_PACKET, COMPRESSED_PACKET = 2, 8   # RFC 4880, 4.3: the tags of a signature packet and of compressed data


def first_packet(packets: bytes) -> tuple[int | None, bytes]:
    """The tag of the first OpenPGP packet in these bytes and the start of its body (RFC 4880, 4.2), or None when
    they do not begin with a packet. Only the start of the body is wanted, so a body in several parts gives its first."""
    if len(packets) < 2 or not packets[0] & 0x80:
        return None, b""
    first = packets[0]
    if first & 0x40:                                    # the new format: the tag in the six low bits, then the length
        n = packets[1]
        skip = 2 if n < 192 or 224 <= n < 255 else 3 if n < 224 else 6
        return first & 0x3F, packets[skip:]
    return (first & 0x3C) >> 2, packets[1 + (1, 2, 4, 0)[first & 3]:]      # the old format: the tag in bits 5 to 2, the length's size in the last two


def inflated(body: bytes, limit: int = 64) -> bytes | None:
    """The first bytes of what a compressed-data packet holds (RFC 4880, 5.6), or None when they cannot be had."""
    if not body:
        return None
    try:
        how = {0: None, 1: lambda: zlib.decompressobj(-15), 2: zlib.decompressobj, 3: bz2.BZ2Decompressor}[body[0]]
        return body[1:1 + limit] if how is None else how().decompress(body[1:], limit)
    except (KeyError, OSError, ValueError, zlib.error):
        return None


def signature_shape(path: Path) -> str | None:
    """Why a file a repository serves as a detached signature is not one, or None when it is: small, and OpenPGP
    packets of which the first is a signature packet, as they are or in ASCII armor. Whether it is a good signature is
    the build's to say, against the keys it trusts: this only keeps a door from staging something else under the name.

    Three forms are served under `.asc` (Gradle #39630's replay, 2026-12-03: of the signatures Maven Central served
    it, twelve were armored under the name `PGP MESSAGE` with the signature inside a compressed-data packet, as
    Bouncy Castle writes one, and two were the packets themselves with no armor), so the rule reads the packets, not
    the armor's first line, and looks inside one compressed-data packet."""
    try:
        size = path.stat().st_size
        if size > SIGNATURE_LIMIT:
            return f"it is {size} bytes, and a signature is at most {SIGNATURE_LIMIT}"
        packets = path.read_bytes()
    except OSError as e:
        return f"it cannot be read ({e.strerror or e})"
    armor = ARMORED.match(packets.replace(b"\r\n", b"\n").strip())
    if armor:
        # Armor (RFC 4880, 6.2): `Key: value` lines, an empty line, the packets in base64, and a checksum line (`=....`).
        lines = armor.group(2).split(b"\n")
        lines = lines[lines.index(b"") + 1:] if b"" in lines else lines
        try:
            packets = base64.b64decode(b"".join(line.strip() for line in lines if not line.startswith(b"=")), validate=True)
        except ValueError:
            return "it is not an OpenPGP signature: its armor does not hold base64"
    tag, body = first_packet(packets)
    inside = ""
    if tag == COMPRESSED_PACKET:
        held = inflated(body)
        if held is None:
            return "it is not an OpenPGP signature: its compressed-data packet cannot be read"
        (tag, _), inside = first_packet(held), " inside its compressed data"
    if tag != SIGNATURE_PACKET:
        return "it is not an OpenPGP signature: " + (f"it does not begin with an OpenPGP packet{inside}" if tag is None else f"its first packet{inside} is not a signature packet (tag {tag})")
    return None


def vouched_beside(dest: Path, verified_by: str | None) -> None:
    """Beside a staged file, the checksum its repository vouched for it with, of the bytes that are staged: what a
    view lays beside the file and a build reads to check it itself."""
    m = re.match(r"the repository's (sha1|sha256|sha512)", verified_by or "")
    if m:
        dest.with_name(f"{dest.name}.{m.group(1)}").write_text(digest(dest, m.group(1)) + "\n")


def checksum(text, kind):
    """GNU, digest-only and BSD/OpenSSL sidecars, with the expected algorithm and length."""
    value = text.strip()
    if match := re.fullmatch(r"(?i)(sha-?\d+)\s*\(.+\)\s*=\s*([a-f0-9]+)", value):
        if match[1].lower().replace("-", "") != kind:
            return None
        value = match[2]
    else:
        value = (value.split() or [""])[0]
    return value.lower() if re.fullmatch("[A-Fa-f0-9]{%d}" % (2 * hashlib.new(kind).digest_size), value) else None


def fetch_file(url: str, staging: Path, rel: str, allow: list[str], store: Store | None = None, aside: Path | None = None, changing: bool = False,
               pin: dict | None = None, use_absent: bool = True) -> dict:
    """A repository's file into staging, and the record of it. Something vouches for every staged file:

    - the repository's own checksum beside it, staged with it: `.sha1`, and where a repository serves none, its
      `.sha256` or `.sha512` (a publisher's distributions carry a `.sha256` alone);
    - `pin`: the operation's own digest for this file ({"sha256"} or {"sha512"}, from `door.pins`: a profile's pin
      of a file its repository serves with no checksum, or a prepared file's), which is then the one thing asked;
    - nothing, for a detached signature (`.asc`) a repository serves with no checksum: it is the build's own check of
      another file, made against the keys the build trusts, so it is staged as it arrived once it has a signature's
      shape (`signature_shape`), and the bundle records its digest like every other file's. Until 2026-12-03 it was
      withheld as unverifiable, and a build that verifies signatures could only be set up with its verification off.

    Taken from the store's pool when this runner fetched it from that address before (its bytes checked against what
    was recorded then), and kept there once verified. `changing`: a file its repository may answer differently
    tomorrow (an index of versions, a snapshot's file), which is asked for each time and never pooled. `aside`: where
    a file nothing vouches for is left, for a door to hand to the tool that asked; it is raised as `unverifiable`
    all the same, with the place in the exception's `kept` and its digest in the reason, and is never in staging."""
    authorise(url, allow)          # a question only: `download` notes the request if one is made
    started = time.monotonic()
    dest = staging / rel
    pinned = next((k for k in ("sha512", "sha256") if (pin or {}).get(k)), None)
    cacheable_absent = bool(store and not changing and outside(url) and not pinned)
    kept = store.pooled(url) if store and not changing else None
    if kept and pinned and digest(kept[0], pinned) != pin[pinned].lower():
        kept = None                # what the pool has from that address is not what this operation pins: the source is asked
    arrived = incoming(staging) / rel
    vouching = {kind: arrived.with_name(f"{arrived.name}.{kind}") for kind in VOUCHERS}
    if kept:
        arrived.parent.mkdir(parents=True, exist_ok=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(kept[0], arrived)      # whole before it is in staging, as a fetched file is
        os.replace(arrived, dest)
        vouched_beside(dest, kept[1]["verifiedBy"])
        return {"path": rel, "source": url, "bytes": kept[1]["bytes"], "verifiedBy": kept[1]["verifiedBy"], "reused": True,
                "seconds": round(time.monotonic() - started, 3)}
    if use_absent and cacheable_absent and (was_absent := store.absent(url)):
        err = Withheld("fetch", "absent", f"{url}: HTTP {was_absent.get('status', 404)} (cached absent)")
        err.status = was_absent.get("status", 404)
        err.cached = True
        raise err
    try:
        try:
            size = download(url, arrived, allow)
        except Withheld as e:
            if cacheable_absent and e.outcome == "absent" and e.status in (404, 410):
                store.note_absent(url, e.status)
            # A file its repository may drop, which it had once and has no longer: what this runner kept of it then,
            # verified then, stands in, and the record says so. Only for "not here": a repository that could not be
            # asked is not one that dropped the file.
            was = store.kept(url) if store and changing and e.outcome == "absent" else None
            if not was:
                raise
            arrived.parent.mkdir(parents=True, exist_ok=True)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(was[0], arrived)
            os.replace(arrived, dest)
            vouched_beside(dest, was[1]["verifiedBy"])
            return {"path": rel, "source": url, "bytes": was[1]["bytes"], "verifiedBy": f"{was[1]['verifiedBy']}, when this runner fetched it",
                    "kept": {"at": was[1]["at"], "why": "its repository no longer has it"}, "reused": True, "seconds": round(time.monotonic() - started, 3)}
        by, beside = None, None
        if pinned:
            if digest(arrived, pinned) != pin[pinned].lower():
                raise Withheld("fetch", "digest-mismatch", f"{url} is not the {pinned} the operation pins for it (`door.pins`)")
            by = f"the operation's {pinned}"
        else:
            # A signature is asked for its `.sha1` alone (an older release has one): 590 of them in one fetch run of
            # Gradle's own build, and each further question would be answered "not here".
            for kind in VOUCHERS[:1] if door.signature(rel) else VOUCHERS:
                sidecar = f"{url}.{kind}"
                if use_absent and cacheable_absent and store.absent(sidecar):
                    continue
                try:
                    download(sidecar, vouching[kind], allow)
                except Withheld as e:
                    if e.outcome == "absent":
                        if cacheable_absent and e.status in (404, 410):
                            store.note_absent(sidecar, e.status)
                        continue
                    raise
                expected = checksum(vouching[kind].read_text(errors="replace"), kind)
                if digest(arrived, kind) != expected:
                    # Seen at Maven Central (apache-resource-bundles 2): the publisher uploaded the checksum of nothing.
                    broken = size and expected == hashlib.new(kind).hexdigest()
                    raise Withheld("fetch", "digest-mismatch", f"{url} is not what the repository's own .{kind} says" + (
                        f": that is the {kind} of an empty file, so the published checksum is broken and vouches for nothing. As it arrived the file "
                        f"is {size} bytes with the sha256 {digest(arrived)}. Check it another way, such as its signature, before the operation "
                        "pins that digest (`door.pins`, from its repository's profile)" if broken else ""))
                by, beside = f"the repository's {kind}", kind
                break
        not_one = None
        if by is None and door.signature(rel):
            not_one = signature_shape(arrived)
            by = BY_SIGNATURE if not_one is None else None
        if by is None:      # the file is there and nothing vouches for it: said, not passed over as if it were not there
            unvouched = Withheld("fetch", "unverifiable", f"{url} is in the repository with no .sha1 beside it, and no .sha256 or .sha512: nothing vouches "
                                 f"for it" + (f" (served as a signature, and {not_one})" if not_one else "")
                                 + f". As it arrived it is {size} bytes with the sha256 {digest(arrived)}: a file whose digest the operation pins "
                                 "(`door.pins`, from its repository's profile) is taken by that digest")
            if aside is not None:
                (aside / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(arrived, aside / rel)      # the job's work folder can be on another drive than the store
                unvouched.kept = aside / rel
            raise unvouched
        # Staging holds verified files and nothing else, at every moment: whatever is there when the task has run
        # through is published, and an open door serves from it meanwhile. The checksum first, then what it vouches for.
        dest.parent.mkdir(parents=True, exist_ok=True)
        if beside:
            os.replace(vouching[beside], staging / f"{rel}.{beside}")
        os.replace(arrived, dest)
    finally:
        arrived.unlink(missing_ok=True)
        for path in vouching.values():
            path.unlink(missing_ok=True)
    if store and not changing:
        store.pool(url, dest, by)
    elif store and outside(url):
        store.keep(url, dest, by)      # a repository outside may drop it; a mirror on this machine is a keep already
    return {"path": rel, "source": url, "bytes": size, "verifiedBy": by, "seconds": round(time.monotonic() - started, 3)}


def _from_first(coordinate: tuple, repositories: list[str], fetch, content: dict | None = None) -> list[dict]:
    """What `fetch(repository address)` gets from the first repository that has it. `absent` only when every
    repository answered and none has it; a repository that could not be asked makes the answer
    `repository-unavailable`."""
    folder = "/".join([coordinate[0].replace(".", "/"), *coordinate[1:]]) + "/"
    probe = f"{folder}{coordinate[1]}-{coordinate[2]}.pom"
    said = []
    for repository in repositories_for_path(probe, holding(repositories, folder, content)):
        try:
            return fetch(repository.rstrip("/") + "/")
        except Withheld as e:
            if e.outcome not in ("absent", "repository-unavailable"):
                raise
            if lacks(e, repository.rstrip("/") + "/", content):
                e.outcome = "absent"
            said.append(e)
    if not said:
        raise Withheld("fetch", "absent", f"{':'.join(coordinate)}: the operation names no repository to ask")
    worst = next((e for e in said if e.outcome == "repository-unavailable"), said[0])
    raise Withheld("fetch", worst.outcome, f"{':'.join(coordinate)}: " + "; ".join(e.why for e in said))


def fetch_coordinate(coordinate: tuple, repositories: list[str], staging: Path, under: str, allow: list[str], store: Store | None = None,
                     pins: dict | None = None, content: dict | None = None, use_absent: bool = True) -> list[dict]:
    """A Maven module's POM, its Gradle module metadata when the POM says it was published with it (Gradle then
    refuses the POM alone), and its JAR when it is not a POM-only module, from the first repository that has it,
    each verified against the repository's own SHA-1."""
    group, artifact, version = coordinate
    stem = f"{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}"

    def fetch(base: str) -> list[dict]:
        got, wanted = [], [".pom"]
        while wanted:
            suffix = wanted.pop(0)
            rel = f"{under}/{stem}{suffix}"
            try:
                got.append(fetch_file(base + stem + suffix, staging, rel, allow, store, pin=(pins or {}).get(stem + suffix),
                                      use_absent=use_absent))
            except Withheld as e:
                if suffix != ".pom" and e.outcome == "absent":
                    (staging / rel).unlink(missing_ok=True)
                    continue       # a module with a POM and no JAR (a BOM, a parent), or with no metadata of Gradle's after all
                raise
            if suffix == ".pom":
                pom = (staging / rel).read_text(errors="replace")
                wanted += [".module"] * ("published-with-gradle-metadata" in pom) + [".jar"] * ("<packaging>pom</packaging>" not in pom)
        return got
    return _from_first(coordinate, repositories, fetch, content)


def fetch_named(named: tuple, repositories: list[str], staging: Path, under: str, allow: list[str], store: Store | None = None,
                pins: dict | None = None, content: dict | None = None, use_absent: bool = True) -> list[dict]:
    """One file of a module that a tool named (a classifier's JAR, a variant's), from the first repository that
    has it, verified as every other."""
    group, artifact, version, name = named
    folder = f"{group.replace('.', '/')}/{artifact}/{version}/"
    return _from_first(named[:3], repositories, lambda base: [fetch_file(base + folder + name, staging, f"{under}/{folder}{name}", allow, store,
                                                                         pin=(pins or {}).get(folder + name), use_absent=use_absent)], content)


def fetch_pinned(pin: dict, staging: Path, allow: list[str], store: Store | None = None) -> dict:
    kind = "sha512" if pin.get("sha512") else "sha256"
    started = time.monotonic()
    authorise(pin["url"], allow)   # a question only: `download` notes the request if one is made
    kept = store.pooled(pin["url"]) if store else None
    if kept and digest(kept[0], kind) != pin[kind].lower():
        kept = None                        # what the pool has from that address is not what this operation pins: the source is asked
    arrived = incoming(staging) / pin["path"]
    try:
        if kept:
            arrived.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(kept[0], arrived)
            size = kept[1]["bytes"]
        else:
            size = download(pin["url"], arrived, allow)
        if digest(arrived, kind) != pin[kind].lower():
            raise Withheld("fetch", "digest-mismatch", f"{pin['url']} is not the {kind} the operation pins for {pin['path']}")
        (staging / pin["path"]).parent.mkdir(parents=True, exist_ok=True)
        os.replace(arrived, staging / pin["path"])       # in staging only as the pinned bytes
    finally:
        arrived.unlink(missing_ok=True)
    if store and not kept:
        store.pool(pin["url"], staging / pin["path"], f"an operation's {kind}")
    return {"path": pin["path"], "source": pin["url"], "bytes": size, "verifiedBy": f"the operation's {kind}", **({"reused": True} if kept else {}),
            "seconds": round(time.monotonic() - started, 3)}


# For a Gradle build run offline on a view. A module the resolver fetched is laid in Maven's layout, which Gradle's own
# cache is not: Gradle offline reads a remote repository's modules only from that cache, with its own records of
# them. A file repository is read whatever --offline says, so this gives every project, every build script's class
# path and the plugin resolution one over the modules a resolution fetched, ahead of the build's own repositories
# (first, so that it also answers for a module whose record in Gradle's cache names a repository that no longer
# has the file there). Over the fetched modules alone, each whole (POM, module metadata, JAR), and not over the
# view's whole Maven-layout folder: that one holds the base's Maven local repository, where a module is often a
# POM with no JAR, and Gradle, having read such a POM there first, looks for the JAR nowhere else (the first run
# of the gate for this script failed so, on a module Gradle's own cache had whole). A build that keeps its repositories in its settings gets it there, and its projects are
# left alone, since such a build may refuse a repository a project adds. A build that declares no plugin
# repository keeps Gradle's default beside this one. Plugins of the settings script itself are resolved before
# this runs, and are not served.
GRADLE_INIT = '''// Laid in every readiness view by jobs/readiness.py.
// A task with a door (ITL_READINESS_DOOR): gradle -I "$ITL_READINESS_GRADLE_INIT" ..., with no --offline. Every
// repository of the build, of its settings and of its plugin management is the door, in the fetch run and in the
// offline run alike, so that the offline run asks for what the fetch run asked and is answered from what was staged.
// A Maven repository is the door itself; an Ivy repository is a folder of the door that names it.
// A task without one: gradle --offline -I "$ITL_READINESS_GRADLE_INIT" ..., and what a resolution fetched is a file
// repository ahead of the build's own.
def door = System.getenv('ITL_READINESS_DOOR')
def laid = System.getenv('ITL_READINESS_FETCHED_M2')
if (door) {
    // What an open door asks upstream waits its turn in the machine's one queue, behind every other resolution's
    // requests. Gradle gives a request 30 seconds, then calls the repository unreachable for the rest of the build:
    // in a batch's wave the fetch runs failed so ("Read timed out" at the door, 2026-12-01), and the rounds were left
    // to find the graph a layer at a time. The door is on loopback and answers when its turn has come.
    ['org.gradle.internal.http.connectionTimeout', 'org.gradle.internal.http.socketTimeout'].each { name ->
        if (System.getProperty(name) == null) {
            System.setProperty(name, '1800000')
        }
    }
    // Gradle 7 starts buildSrc without the outer invocation's -I. Install the identical script
    // in the actual, isolated Gradle user home, including when the task chooses one itself.
    if (gradle.gradleVersion.tokenize('.')[0].toInteger() < 8) {
        def supplied = new File(System.getenv('ITL_READINESS_GRADLE_INIT'))
        def folder = new File(gradle.gradleUserHomeDir, 'init.d')
        folder.mkdirs()
        def installed = new File(folder, 'itl-repository-door.gradle')
        if (!installed.isFile()) {
            def temporary = java.nio.file.Files.createTempFile(folder.toPath(), '.itl-door-', '.part')
            try {
                java.nio.file.Files.copy(supplied.toPath(), temporary, java.nio.file.StandardCopyOption.REPLACE_EXISTING)
                java.nio.file.Files.move(temporary, installed.toPath(), java.nio.file.StandardCopyOption.ATOMIC_MOVE)
            } finally {
                java.nio.file.Files.deleteIfExists(temporary)
            }
        }
        if (!Arrays.equals(installed.bytes, supplied.bytes)) {
            throw new GradleException('The buildSrc repository init script differs from the readiness view')
        }
    }
    def viaIvy = { value ->
        value.toString().replaceFirst('^(https?)://', door + '.itl-ivy/$1/')
    }
    def through = { repositories ->
        repositories.all { repository ->
            if (repository instanceof org.gradle.api.artifacts.repositories.MavenArtifactRepository) {
                def extra = repository.artifactUrls
                if (extra) {
                    repository.setArtifactUrls(extra.collect { url -> url.scheme == 'file' ? url : new URI(door) }.unique())
                }
            }
            if (repository instanceof org.gradle.api.artifacts.repositories.IvyArtifactRepository) {
                // Rewrite absolute patternLayout entries without interpreting their [tokens].
                ['artifactPatterns', 'ivyPatterns'].each { property ->
                    if (repository.hasProperty(property)) {
                        def patterns = repository[property]
                        def mapped = patterns.collect { viaIvy(it) }
                        if (mapped != patterns.toList()) {
                            repository[property] = mapped as Set
                        }
                    }
                }
            }
            if (repository instanceof org.gradle.api.artifacts.repositories.MavenArtifactRepository
                    && repository.url != null && repository.url.scheme != 'file' && repository.url.toString() != door) {
                repository.url = new URI(door)
                if (repository.metaClass.respondsTo(repository, 'setAllowInsecureProtocol')) {
                    repository.allowInsecureProtocol = true
                }
            } else if (repository instanceof org.gradle.api.artifacts.repositories.IvyArtifactRepository
                    && repository.url != null && repository.url.scheme in ['https', 'http'] && !repository.url.toString().startsWith(door)) {
                // An Ivy repository lays its files by a pattern of its own, so its paths are asked under a folder
                // of the door that names the repository (jobs/door.py, IVY): the pattern stays the build's.
                def at = repository.url
                repository.url = new URI(door + '.itl-ivy/' + at.scheme + '/' + at.rawAuthority + (at.rawPath ?: ''))
                if (repository.metaClass.respondsTo(repository, 'setAllowInsecureProtocol')) {
                    repository.allowInsecureProtocol = true
                }
            }
        }
    }
    def atTheDoor = { repositories ->
        if (repositories.findByName('itlReadinessDoor') != null) {
            return
        }
        repositories.maven { repository ->
            repository.name = 'itlReadinessDoor'
            repository.url = new URI(door)
            if (repository.metaClass.respondsTo(repository, 'setAllowInsecureProtocol')) {
                repository.allowInsecureProtocol = true
            }
        }
    }
    def settingsRepositories = { settings ->
        // Ahead of the settings script: its own plugins are resolved while it is read, from these.
        atTheDoor(settings.pluginManagement.repositories)
        through(settings.pluginManagement.repositories)
        // The settings script's own class path (a `buildscript` block in it, also where it is written inside
        // `pluginManagement`): its repositories are declared as the script is read, and are the door from then on.
        // gRPC's settings put r8 there from a repository of its own, which was asked past the door (2026-12-03).
        through(settings.buildscript.repositories)
        try {
            through(settings.dependencyResolutionManagement.repositories)
        } catch (MissingPropertyException ignored) {
            // a Gradle from before settings could manage a build's repositories
        }
    }
    if (gradle.metaClass.respondsTo(gradle, 'beforeSettings')) {
        gradle.beforeSettings { settings -> settingsRepositories(settings) }
    } else {
        gradle.settingsEvaluated { settings -> settingsRepositories(settings) }
    }
    gradle.allprojects { project ->
        through(project.buildscript.repositories)
        through(project.repositories)
    }
} else if (laid && new File(laid).isDirectory()) {
    def readiness = { repositories ->
        if (repositories.findByName('itlReadiness') == null) {
            def repository = repositories.maven {
                name = 'itlReadiness'
                url = new File(laid).toURI()
                metadataSources { gradleMetadata(); mavenPom(); artifact() }
            }
            repositories.remove(repository)
            repositories.addFirst(repository)
        }
    }
    settingsEvaluated { settings ->
        def plugins = settings.pluginManagement.repositories
        if (plugins.isEmpty()) {
            plugins.gradlePluginPortal()
        }
        readiness(plugins)
        def managed = settings.dependencyResolutionManagement.repositories
        if (managed.isEmpty()) {
            gradle.allprojects { project ->
                readiness(project.buildscript.repositories)
                readiness(project.repositories)
            }
        } else {
            readiness(managed)
            gradle.allprojects { project -> readiness(project.buildscript.repositories) }
        }
    }
}
'''


MAVEN_SETTINGS = '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Laid in the home of a task with a door by jobs/readiness.py: every repository this Maven would ask, and any
     Maven another build starts with the user's settings, is asked at the door. -->
<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0">
  <mirrors>
    <mirror>
      <id>itl-readiness-door</id>
      <name>The readiness door</name>
      <mirrorOf>*</mirrorOf>
      <url>{door}</url>
    </mirror>
  </mirrors>
  <servers><server>
    <id>itl-readiness-door</id>
    <configuration>
      <connectTimeout>1800000</connectTimeout><requestTimeout>1800000</requestTimeout>
      <httpConfiguration><all><connectionTimeout>1800000</connectionTimeout><readTimeout>1800000</readTimeout></all></httpConfiguration>
    </configuration>
  </server></servers>
</settings>
'''


def door_of(operation: dict) -> dict | None:
    """An operation's door as its task finds it: the address in the task's namespace, the tools pointed at it, and
    what the base holds for a repository's paths. None for an operation without one, which is resolved by rounds alone."""
    spec = operation.get("door")
    if not isinstance(spec, dict):
        return None
    port = int(spec.get("port") or door.PORT)
    return {"port": port, "url": f"http://127.0.0.1:{port}/", "tools": list(spec.get("tools") or []), "held": list(spec.get("held") or []),
            "pins": list(spec.get("pins") or []), "ivy": [str(u).rstrip("/") + "/" for u in spec.get("ivy") or []],
            "names": [str(u).rstrip("/") + "/" for u in spec.get("names") or []],
            "content": {str(row["repository"]).rstrip("/") + "/": {"under": [g.partition(":")[0].replace(".", "/") + "/" + (g.partition(":")[2] + "/" if ":" in g else "") for g in row["groups"]],
                                                                "absent": list(row.get("absent") or [])}
                        for row in spec.get("content") or []}}


def holding(repositories: list[str], path: str, content: dict | None) -> list[str]:
    """The repositories to ask for a repository path: every one, less those that say what they hold (`door.content`)
    and do not hold this. A build says the same with a content filter (Gradle's `includeGroup`), and a door that
    stands for all of a build's repositories at once would otherwise ask each of them for everything: a question the
    build never sends, to a host that may answer it badly (Gradle #39630, 2026-12-04: CHAMP's repository, which the
    build asks for `io.usethesource` alone, answers 403 for a file it lacks, and the door read that as a repository
    that could not be asked, for every path no repository has)."""
    if not content:
        return repositories
    return [r for r in repositories if (said := content.get(r.rstrip("/") + "/")) is None or any(path.startswith(under) for under in said["under"])]


def lacks(e: "Withheld", url: str, content: dict | None) -> bool:
    """Whether a repository's refusal is its way of saying it lacks the file: a status its `door.content` lists
    (`absent`), from an address under it. S3 answers 403 for a key that is not there when listing is not allowed."""
    return e.outcome == "repository-unavailable" and e.status is not None and any(
        url.startswith(base) and e.status in said["absent"] for base, said in (content or {}).items())


RELEASE_ONLY_REPOSITORIES = frozenset({
    "https://repo.maven.apache.org/maven2/",
    "https://repo1.maven.org/maven2/",
    "https://plugins.gradle.org/m2/",
    "https://repo.spring.io/release/",
    "https://repo.spring.io/milestone/",
    "https://repo.spring.io/plugins-release/",
    "https://dl.google.com/dl/android/maven2/",
    "https://maven.repository.redhat.com/ga/",
    "https://repo.gradle.org/gradle/libs-releases/",
    "https://releases.usethesource.io/maven/",
})
SNAPSHOT_ONLY_REPOSITORIES = frozenset({
    "https://repo.spring.io/snapshot/",
    "https://central.sonatype.com/repository/maven-snapshots/",
    "https://oss.sonatype.org/content/repositories/snapshots/",
    "https://s01.oss.sonatype.org/content/repositories/snapshots/",
    "https://repository.apache.org/content/repositories/snapshots/",
})


def _repository_base(url: str) -> str:
    parts = urlsplit(url)
    path = parts.path.strip("/")
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}/" + (f"{path}/" if path else "")


def repositories_for_path(path: str, repositories: list[str]) -> list[str]:
    """Route a repository path to the repositories that can serve it.

    - `-SNAPSHOT` paths never exist in known release-only repositories (Maven Central, Gradle Plugin Portal, Spring
      release/milestone, Google Maven, etc.), so those repositories are skipped.
    - Immutable release artifact paths (non-`-SNAPSHOT`, non-`maven-metadata*`) never exist in known snapshot-only
      repositories (`repo.spring.io/snapshot/`, Sonatype/Apache snapshot repos), so those repositories are skipped.
    - A local Maven mirror can list only previously used versions, so module-level `maven-metadata.xml` reads remote
      upstreams ahead of `file://`.
    """
    parts = path.split("/")
    is_snapshot = len(parts) >= 2 and parts[-2].endswith("-SNAPSHOT")
    is_metadata = bool(parts) and parts[-1].startswith("maven-metadata")
    if is_snapshot:
        repositories = [base for base in repositories if _repository_base(base) not in RELEASE_ONLY_REPOSITORIES]
    elif not is_metadata:
        repositories = [base for base in repositories if _repository_base(base) not in SNAPSHOT_ONLY_REPOSITORIES]
    if len(parts) >= 3 and parts[-1] == "maven-metadata.xml" and not is_snapshot:
        return sorted(repositories, key=lambda base: urlsplit(base).scheme == "file")
    return repositories


def home_files(operation: dict) -> dict:
    """What a task with a door finds in its home, which is otherwise empty, by path: for Maven, the user's settings
    with the door as the mirror of everything. In the home, and not handed to the tool, because a build may start
    a Maven of its own that reads nothing else (Spring Boot's Gradle build, for its Maven plugin: S48)."""
    spec = door_of(operation)
    return {".m2/settings.xml": MAVEN_SETTINGS.format(door=spec["url"])} if spec and "maven" in spec["tools"] else {}


def furnish(home: Path, operation: dict) -> None:
    for rel, text in home_files(operation).items():
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_text(text)


def door_config(view: Path, operation: dict, staged: Path, log: Path | None = None) -> dict:
    """What a closed door serves for an operation: what the view holds, and the verified files under `staged`."""
    return {"staged": [str(staged)], "held": held_of(view, operation), "log": str(log) if log else None}


def held_of(view: Path, operation: dict, host=False) -> list[dict]:
    """What a door of an operation is told the prepared inputs hold, by the place each is at on this runner: a folder
    of the view, or a prepared tree beside the base (one of the operation's `reads`, read against its digest before
    every run), which answers alone for the folders it has (jobs/door.py, `owns`)."""
    return [{"layout": h["layout"], "path": str(storage.host_path(h["read"]) if host else Path(h["read"]).expanduser()), "owns": True} if h.get("read") else
            {"layout": h["layout"], "path": str(view / h["path"].strip("/"))} for h in door_of(operation)["held"]]


def door_enter(port: int, *how: str) -> list[str]:
    """The command that starts a door in the task's namespace and then runs what follows it."""
    return [sys.executable, str(DOOR), "enter", "--port", str(port), *how, "--"]


def own_names(box: list[str], folder: Path, operations: list[dict]) -> tuple[list[str], list[str], list[str]]:
    """The box of a run whose door also answers under repositories' own names (`door.names`), what `door_enter` is told
    then, and what the probe is: each as it was where no operation names any. The certificate is made in `folder` for
    this run, and every JDK the operations read is given a copy of its trusted ones that has it too, laid over its own
    in this box alone. (A JDK that a step unpacks for itself is not: it trusts what it came with.)"""
    bases = sorted({base for op in operations if (spec := door_of(op)) for base in spec["names"]})
    if not bases:
        return box, [], []
    hosts = sorted({urlsplit(base).netloc for base in bases})
    made = door.certify(folder, hosts)
    (folder / "hosts").write_text(Path("/etc/hosts").read_text().rstrip("\n") + "\n127.0.0.1 " + " ".join(hosts) + "\n")
    lay = [(folder, folder), (folder / "hosts", os.path.realpath("/etc/hosts"))]
    for index, declared in enumerate(sorted({row["path"] for op in operations for row in reads_of(op)})):
        home, seen_at = storage.host_path(declared), Path(declared).expanduser()
        own = next((home / rel for rel in ("lib/security/cacerts", "jre/lib/security/cacerts") if (home / rel).is_file()), None)
        if own is None or not (home / "bin/keytool").is_file():
            continue
        # This preparation runs on the host. Only use the runner's own tool here.
        keytool = shutil.which("keytool")
        if not keytool or not Path(keytool).is_absolute():
            raise ValueError("the runner needs keytool on its own PATH to prepare repository certificates")
        trusted = folder / f"cacerts-{index}"
        shutil.copyfile(own, trusted)
        done = subprocess.run([keytool, "-importcert", "-noprompt", "-alias", "itl-door", "-file", made["ca"], "-keystore", str(trusted),
                               "-storepass", "changeit"], capture_output=True, text=True, timeout=120)
        if done.returncode:
            raise ValueError(f"the JDK at {declared} could not be given the door's certificate: {(done.stdout + done.stderr).strip()[-200:]}")
        # (A JDK of the machine may keep its trusted certificates elsewhere, behind a link.)
        lay.append((trusted, seen_at / own.relative_to(home) if own.resolve().is_relative_to(home.resolve()) else own.resolve()))
    told = folder / "names.json"
    told.write_text(json.dumps({"bases": bases, **made}) + "\n")
    return sandbox.low_ports(box, lay), ["--names", str(told)], [str(told)]


# What runs behind a door to see that it is the one thing that answers: the door itself, also under each name it was
# given, and a public address by number.
DOOR_PROBE = r"""
import json, socket, ssl, sys, urllib.request
seen = {"interfaces": sorted(name for _, name in socket.if_nameindex())}
try:
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(sys.argv[1] + ".itl-door", timeout=20) as answer:
        seen["door"] = json.loads(answer.read())["door"]
except Exception as e:
    seen["door"] = f"no answer: {type(e).__name__}: {e}"
if len(sys.argv) > 3:
    names = json.load(open(sys.argv[3]))
    trusted = urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=names["ca"]))
    seen["names"] = {}
    for base in names["bases"]:
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({}), trusted).open(base + ".itl-door", timeout=20) as answer:
                seen["names"][base] = json.loads(answer.read())["door"]
        except Exception as e:
            seen["names"][base] = f"no answer: {type(e).__name__}: {e}"
s = socket.socket()
s.settimeout(3)
try:
    s.connect(("1.1.1.1", 443))
    seen["connect"] = "connected"
except OSError as e:
    seen["connect"] = f"{type(e).__name__}: {e.strerror or e}"
finally:
    s.close()
open(sys.argv[2], "w").write(json.dumps(seen))
"""


def through(the_door: door.Door, box: list[str], port: int, cmd: list[str], timeout: float, names: list[str] = (), **popen) -> int:
    """A command behind an open door: it runs in the sandbox, where `door.py enter` listens and hands the socket out,
    and the door answers from here, outside the command's namespace, for as long as the command runs."""
    ours, theirs = socket.socketpair()
    serving = []
    with ours:
        proc = subprocess.Popen([*box, *door_enter(port, *names, "--fd", str(theirs.fileno())), *cmd], pass_fds=[theirs.fileno()], **popen)
        theirs.close()
        try:
            ours.settimeout(60)
            try:
                _, fds, _, _ = socket.recv_fds(ours, 16, 2)
            except OSError:
                fds = []
            for fd, stands_for in zip(fds, (None, json.loads(Path(names[1]).read_text()) if names else None)):
                serving.append(the_door.serve(socket.socket(fileno=fd), stands_for))
            return proc.wait(timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            return 124
        finally:
            for server in serving:
                server.shutdown()
                server.server_close()
            the_door.hang_up()      # the command is over: nobody it left behind goes on being answered


def equip(view: Path, operation: dict, files: dict | None = None) -> dict:
    """What a step that runs on a view is told beside the view, as environment: where modules are laid in Maven's
    layout (ITL_READINESS_M2: the base's and the fetched ones, one folder, for a Maven build), the fetched ones
    alone in the same layout (ITL_READINESS_FETCHED_M2, a folder of links made here from `files`, the fetched files
    by their path in the view), and a Gradle init script, written into the view, that lets an offline Gradle
    build read the fetched ones. For an operation with a door: its address (ITL_READINESS_DOOR), that it is closed
    (ITL_READINESS_PHASE=offline; a resolution's fetch run says `fetch`), and where Maven's settings are laid."""
    maven = (operation.get("layout") or {}).get("maven", "m2").strip("/")
    fetched = view / "itl-readiness-fetched"
    fetched.mkdir(exist_ok=True)
    for rel, source in (files or {}).items():
        if rel.startswith(maven + "/"):
            link = fetched / rel[len(maven) + 1:]
            link.parent.mkdir(parents=True, exist_ok=True)
            if not link.is_symlink() and not link.exists():
                link.symlink_to(source)
    init = view / "itl-readiness.init.gradle"
    init.write_text(GRADLE_INIT)
    spec = door_of(operation)
    at_the_door = {"ITL_READINESS_DOOR": spec["url"], "ITL_READINESS_PHASE": "offline",
                   **({"ITL_READINESS_MAVEN_SETTINGS": str(Path.home() / ".m2/settings.xml")} if "maven" in spec["tools"] else {})} if spec else {}
    return {"ITL_READINESS_M2": str(view / maven), "ITL_READINESS_FETCHED_M2": str(fetched), "ITL_READINESS_GRADLE_INIT": str(init), **at_the_door}


def door_seen(run, url: str, tmp: Path, state: str, names: list[str] = ()) -> dict:
    """What a probe saw behind a door, and whether that shows the door to be the one thing that answers there, in
    the state it is said to be in, also under the names it was given (`own_names`). `run(cmd)` starts a command behind the door, in the task's sandbox, whose /tmp
    is the folder `tmp`."""
    said = tmp / "itl-door-probe.json"
    run([sys.executable, "-c", DOOR_PROBE, url, "/tmp/" + said.name, *names])
    try:
        probe = json.loads(said.read_text())
    except (OSError, ValueError):
        probe = {"door": "the probe behind the door said nothing"}
    said.unlink(missing_ok=True)
    return {"state": state, "address": url, "probe": probe,
            "enforced": probe.get("door") == state and probe.get("interfaces") in (["lo"], []) and probe.get("connect") != "connected"
            and (not names or set((probe.get("names") or {"": None}).values()) == {state})}


def unexpected_exit(step: dict) -> bool:
    """Use the same exit contract for running, diagnosing and retrying a step."""
    expected = step.get("expectExit", 0)
    return step["exitCode"] not in (expected if isinstance(expected, list) else [expected])


def retry_steps(planned: list[dict], ran: list[dict]) -> list[dict] | None:
    """Retry the failed steps when every step ran. A partial run needs the original sequence."""
    if len(ran) != len(planned):
        return None
    return [step for step, result in zip(planned, ran) if unexpected_exit(result)]


def run_consumer(operation: dict, view: Path, out: Path, cwd: Path, log: Path, base: Path, extra_ro=(), fetched=None,
                 the_door: door.Door | None = None, staged: Path | None = None, door_log: Path | None = None, scratch: Path | None = None,
                 over: Path | None = None, fetch_steps: list[dict] | None = None) -> tuple[bool, list[dict], dict]:
    """The operation's task with no network and the base read-only: whether every step exited 0, each
    step's record, and what a probe saw in the sandbox it ran in. A step that fails ends the run, unless the
    task says its steps are `independent` (one a pin): then each runs, and a round learns what every one lacks.
    An operation with a door runs behind it: `the_door`, open, for a fetch run; else a closed one over the view and
    the verified files under `staged`, which writes what it could not serve to `door_log`. What the task may
    write: its work tree (`cwd`), `out` and its scratch folder, and no other folder of the attempt. `over`, for a
    fetch run: where what it writes in its work tree goes instead, so that the tree is afterwards as it was."""
    seen = sandbox.probe()
    if not seen["enforced"]:
        raise Withheld("consumer", "offline-unenforceable", f"the network cannot be taken away here: {seen.get('why')}")
    reads = [storage.host_path(r["path"]) for r in reads_of(operation)]
    gone = [str(p) for p in reads if not p.exists()]
    if gone:
        raise Withheld("base", "absent", f"what the operation says its task reads is not on this runner: {', '.join(gone)}")
    scratch = scratch or out.parent / "scratch"      # the task's own, from round to round: a build's compiled scripts, never its inputs
    scratch.mkdir(exist_ok=True)
    spec = door_of(operation)
    # Prepared inputs alone: an empty home and an empty /tmp for this run, its own folders to write in, and the
    # base, what is staged and the tools the operation declares (`reads`) to read. Nothing else under the home:
    # not the attempt's other folders either (the logs, the other rounds' outputs, what a closed door is told).
    writable, readable, discarded = [cwd, out, scratch], [view, base, *extra_ro, *reads, *([DOOR.parent] if spec else [])], None
    tree_is = "the task's own, as each round leaves it for the next"
    if over is not None:
        can = sandbox.overlays()
        if can["can"]:
            writable, discarded = [out, scratch], {cwd: over}
            tree_is = "read as it is: what this run wrote in it went to a folder that was thrown away"
        else:
            tree_is = f"written in place, so what this run wrote in it is there for the next: this host cannot lay a folder over it ({can.get('why')})"
    config = out.parent / f"door-{out.name}.json"
    if spec and the_door is None:
        # A closed door is told what to serve by a file the task cannot change, and writes what it could not serve to
        # one file, the only thing of the resolver's that is writable where the task runs.
        config.write_text(json.dumps(door_config(view, operation, staged or view / "nothing-staged", door_log)) + "\n")
        readable.append(config)
        if door_log is not None:
            door_log.touch()
            writable.append(door_log)
    volume = storage.configured() if operation.get("storage") or os.environ.get("ITL_STORAGE_VOLUME") else None
    hidden = [volume.root, volume.control] if volume else []
    box, tmp = sandbox.alone(out.parent / "box" / out.name, writable, readable, discarded, hidden=hidden)
    if aliases := storage.mount_views(reads_of(operation)):
        box = box[:-1] + [part for _, src, dest in aliases for part in ("--ro-bind", src, dest)] + ["--"]
    names, probed = [], []
    if spec:
        box, names, probed = own_names(box, out.parent / "box" / f"{out.name}-names", [operation])
    seen["alone"] = {"home": "empty, of this run", "tmp": "empty, of this run", "reads": [str(p) for p in (base, *extra_ro, *reads)],
                     "workTree": tree_is}
    env = {**sandbox.clean(os.environ, Path("/tmp")), **(operation["task"].get("env") or {}),
           (operation.get("view") or {}).get("env", "ITL_READINESS_VIEW"): str(view), "ITL_READINESS_VIEW": str(view),
           "ITL_READINESS_OUT": str(out), "ITL_READINESS_SCRATCH": str(scratch), "ITL_READINESS_KEY": key(operation), **equip(view, operation, fetched)}
    if box:
        sandbox.search_tool(box, env)
    timeout = float(operation["task"].get("timeout") or 3600)
    behind = None       # how a command is started behind this run's door: (the command, what Popen takes) -> its exit code
    if spec:
        furnish(out.parent / "box" / out.name / "home", operation)
        if the_door is not None:
            env["ITL_READINESS_PHASE"] = "fetch"
            behind = lambda cmd, **popen: through(the_door, box, spec["port"], cmd, timeout, names, **popen)      # noqa: E731
        else:
            enter = door_enter(spec["port"], *names, "--closed", str(config))
            behind = lambda cmd, **popen: subprocess.run([*box, *enter, *cmd], timeout=timeout, **popen).returncode      # noqa: E731
        # Shown, as the offline condition is: the door answers in the task's sandbox, and nothing else does.
        state = "open" if the_door is not None else "closed"
        seen["door"] = door_seen(lambda cmd: behind(cmd, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), spec["url"], tmp, state, probed)
        if not seen["door"]["enforced"]:
            sandbox.discard(out.parent / "box" / out.name)
            raise Withheld("consumer", "door-unenforceable", f"the task's door could not be shown to be the one thing that answers ({state}): "
                                                             f"{json.dumps(seen['door']['probe'])[:300]}")
    steps, ok = [], True
    with open(log, "a") as sink:
        # The fetch may use only a subset. Keep the operation and its key intact for the spec check.
        for step in (fetch_steps if the_door is not None and fetch_steps else operation["task"]["steps"]):
            started = time.monotonic()
            wall_start = time.time()
            sink.write(f"--- {step.get('name') or step['run'][:60]}\n")
            sink.flush()
            start_byte = sink.tell()
            popen = {"cwd": cwd / (operation["task"].get("cwd") or "."), "env": env, "stdout": sink, "stderr": subprocess.STDOUT}
            try:
                code = behind(["bash", "-c", step["run"]], **popen) if behind else \
                    subprocess.run([*box, "bash", "-c", step["run"]], timeout=timeout, **popen).returncode
            except subprocess.TimeoutExpired:
                code = 124
            steps.append({"name": step.get("name"), "run": step["run"], "exitCode": code, "seconds": round(time.monotonic() - started, 1),
                          "logStart": start_byte, "logEnd": sink.tell()})
            scoped = (operation["task"].get("tests") or {}).get("byStep", {}).get(step.get("name"))
            if scoped:
                steps[-1]["testEvidence"] = evidence.tests(scoped, out, log, since=wall_start)
            expected = step.get("expectExit", 0)
            if expected != 0:
                steps[-1]["expectExit"] = expected
            if unexpected_exit(steps[-1]):
                ok = False
                if not operation["task"].get("independent"):
                    break
    sandbox.discard(out.parent / "box" / out.name)       # the run's home and /tmp: nothing of them is a result
    return ok, steps, seen


def consumer_failure(step: dict, text: str, *, phase: str = "offline") -> Withheld:
    """Name a build tool's own diagnostic from the failed step. Case result JSON is evidence, not a diagnostic."""
    lines = [line.strip() for line in re.sub(r"\x1b\[[;\d]*m", "", text).splitlines()
             if line.strip() and not line.lstrip().startswith(("{", "--- "))]
    log = "\n".join(lines)
    label = f"step {step.get('name') or step['run'][:60]} exited {step['exitCode']} {phase}"
    def reason(outcome, detail):
        return Withheld("consumer", outcome, f"{label}: {detail[:600]}")
    if step["exitCode"] in (-9, 137):
        return reason("out-of-memory", "killed (check the memory limit and peak usage)")
    if step["exitCode"] == 124:
        return reason("timeout", "the task exceeded its time limit")
    if line := next((line for line in lines if re.search(r"(?i)(?:cannot find matching toolchain|no toolchain found|"
                       r"failed to execute goal .*maven-toolchains-plugin|no matching toolchains? found for type)", line)), None):
        return reason("toolchain-missing", line)
    missing = re.search(r"(?:No matching toolchains? found|Cannot find a Java installation)[^\n]*(?:\n[^\n]*){0,2}?"
                        r"languageVersion\s*[=:]\s*(\d+)", log, re.I)
    if missing:
        return reason("toolchain-missing", f"JDK {missing[1]} missing: the build tool found no matching Java installation")
    if match := re.search(r"(?:release version (\d+) not supported|invalid (?:target|source) release:\s*(\d+))", log, re.I):
        return reason("unsupported-release", f"the compiler cannot build Java release {match[1] or match[2]}")
    # case_task says what it found missing only after a build that ran through (jobs/case_task.py `built`, and javac in
    # `from_sources`): a failed build returns before any of these lines. Its line is then the cause, ahead of the
    # build's own [ERROR] and "What went wrong" lines, which a build that ran through also prints: a parent step whose
    # tests may fail (`parentFailures`), Maven reporting failed tests under -Dmaven.test.failure.ignore, or a plugin
    # that logs at error level and does not fail the build.
    # Failed tests are named by the step itself, each with the last exception of its trace: the build tool says only that
    # there were some, and a person then had to open the log to learn which (VF-140).
    for outcome in ("needs-network", "network-at-the-fix-alone", "tests-failed", "zero-tests", "zero-changed-classes", "missing-jar", "missing-classpath", "missing-runtime-module", "missing-retained-bytes"):
        if line := next((line for line in lines if line.startswith(f"case_task: {outcome} ")), None):
            return reason(outcome, line)
    errors = [e for line in lines if line.startswith(("[ERROR]", "[FATAL]"))
              if (e := re.sub(r"^\[(?:ERROR|FATAL)\]\s*", "", line).strip()) and set(e) != {"-"}]
    mismatch = next((line for line in lines if re.search(
        r"requires (?:Apache )?Maven (?:version )?[\[(]?\d|Detected Maven Version:.*(?:not in|not allowed)|Maven version mismatch:", line, re.I)), None)
    if mismatch:
        banner = re.search(r"^(?:\[INFO\]\s+)?Apache Maven ([0-9][^\s]*)", log, re.M)
        return reason("build-tool-version", mismatch + (f" (running Maven {banner[1]})" if banner and banner[1] not in mismatch else ""))
    if errors:
        if cause := next((line for line in errors if "must be unique" in line and "duplicate declaration" in line), None):
            return reason("maven-model", cause)
        newer = next(((line, m) for line in errors if (m := re.search(r"compiled by a more recent version of the Java Runtime \(class file version (\d+)", line))), None)
        if newer:      # a plugin of the build: its class files' version is the Java's plus 44
            return reason("unsupported-release", f"the build requires JDK {int(newer[1][1]) - 44}+ to run on: {newer[0]}")
        if cause := next((line for line in errors if "Maven extension:" in line), None):
            detail = next((line for line in errors if "NullInjectedIntoNonNullable" in line), "")
            return reason("maven-extension", " ".join(filter(None, [cause, detail])))
        if cause := next((line for line in errors if re.search(r"Rule \d+.*failed|(?i:enforcer).*failed", line)), None):
            # Enforcer can put the actual version requirement on a separate error line.
            detail = next((line for line in errors if "Detected JDK" in line and "not in the allowed range" in line), None)
            if detail and detail != cause:
                return reason("maven-enforcer", f"{detail} ({cause})")
            return reason("maven-enforcer", cause)
        picked = [e for e in errors if not e.startswith(("To see the full stack trace", "Re-run Maven using", "For more information about the errors", "[Help "))]
        return reason("maven-build", "; ".join((picked or errors)[:3]))
    if (gradle := next((i for i, line in enumerate(lines) if line == "* What went wrong:"), None)) is not None:
        if gradle + 1 < len(lines):
            detail = []
            for line in lines[gradle + 1:gradle + 4]:
                if line.startswith("* "):
                    break
                detail.append(line)
            if detail:
                return reason("gradle-build", " ".join(detail))
    tail = " ".join(" ".join(lines).split()[-40:])[-400:]
    return reason("undiagnosed", "named nothing it lacks" + (f": {tail}" if tail else ""))


# A fetch run's step that ran out of time is not among them: its clock also counts what the open door waited for (a
# download slot taken on the first outside miss, each host's turn, a repository's Retry-After), which the offline
# round does not wait for. The offline round, with the same limit, says whether the task itself is too slow.
DETERMINISTIC_CONSUMER = frozenset({
    "out-of-memory", "toolchain-missing", "unsupported-release",
    "build-tool-version", "maven-model", "maven-extension", "maven-enforcer",
})
DEPENDENCY_ERROR = re.compile(
    r"(?i)(?:could not resolve|could not find|failure to find|non-resolvable|"
    r"could not transfer|could not download|unresolved dependency|the door answered)"
)


def fetch_run_failure(record: dict) -> Withheld | None:
    """When a fetch run behind an open door fails with a deterministic build/environment error and no dependency
    misses or door refusals, fail fast instead of running an identical offline round."""
    if record.get("exitedZero"):
        return None
    door_said = record.get("door") or {}
    if door_said.get("refused") or door_said.get("unverifiable"):
        return None
    stopped = next((s for s in record.get("steps") or [] if unexpected_exit(s)), None)
    log_path = Path(record["log"]) if record.get("log") else None
    if stopped is None or log_path is None or not log_path.is_file():
        return None
    text = log_path.read_text(errors="replace")
    if missing_coordinates(text) or missing_files(text):
        return None
    with log_path.open("rb") as step_log:
        step_log.seek(stopped["logStart"])
        diagnostic = step_log.read(stopped["logEnd"] - stopped["logStart"]).decode(errors="replace")
    failure = consumer_failure(stopped, diagnostic, phase="in the fetch run")
    if failure.outcome in DETERMINISTIC_CONSUMER:
        return failure
    if failure.outcome in ("maven-build", "gradle-build", "tests-failed", "needs-network", "network-at-the-fix-alone") and not DEPENDENCY_ERROR.search(text):
        return failure
    return None


def check_outputs(operation: dict, out: Path, cwd: Path) -> tuple[list[dict], list[str]]:
    rows, wrong = [], []
    for spec in operation.get("outputs") or []:
        if isinstance(spec, str):
            spec = {"path": spec}
        path = out / spec["path"]
        if spec.get("tree"):
            # A folder the task made for another task to read (an input rebuilt for a case, in Maven's layout, or
            # setup's built project artifacts): the receipt records its digest as a `reads` entry names one, and a
            # resolution that ends ready keeps the folder by that digest (`Store.produce`), where consumers find it.
            row = {"path": spec["path"], "sha256": None}
            if path.is_dir() and any(p.is_file() for p in path.rglob("*")):
                tree_sha, files, size = read_digest(path)
                row["tree"] = {"sha256": tree_sha, "files": files, "bytes": size}
            elif not spec.get("optional"):
                wrong.append(f"{spec['path']} was not written (a folder with the files the task made)")
            rows.append(row)
            continue
        row = {"path": spec["path"], "sha256": digest(path) if path.is_file() else None}
        if path.is_file() and spec["path"].startswith("tests-") and spec["path"].endswith(".json"):
            try:
                test_doc = json.loads(path.read_text())
                if isinstance(test_doc, dict):
                    if isinstance(test_doc.get("decisions"), dict):
                        row["decisions"] = test_doc["decisions"]
                    if test_doc.get("verdict"):
                        for k in ("verdict", "tests", "failures", "errors", "skipped", "failing", "buildExit"):
                            if k in test_doc:
                                row[k] = test_doc[k]
            except (OSError, ValueError):
                pass
        if path.is_file() and archives.is_archive(path):
            row["entries"] = archives.entries(path)      # beside its bytes' digest: what it holds, whatever its entries' times and order
        if path.is_file() and spec.get("archives"):
            # An inventory of the archives the task built (jobs/archives.py, `rows_of`): each is in the receipt at both
            # levels, so a later build of the same revision can be bound to this one without the files themselves.
            try:
                inventory = json.loads(path.read_text())
                listed = archives.rows_of(inventory)
                # The resolved runtime scope of each module the task kept, where its inventory states one: what a
                # caller's class path is made from (jobs/classpath.py), so that nobody lists its jars by hand.
                if isinstance(inventory, dict) and isinstance(inventory.get("runtime"), dict):
                    row["runtime"] = inventory["runtime"]
                    side_dir = out / "artifacts" / str(inventory.get("step") or "") if inventory.get("step") else None
                    for mod, scope in inventory["runtime"].items():
                        if not isinstance(scope, dict):
                            continue
                        own = scope.get("own") or []
                        if not own or any(name not in listed for name in own):
                            wrong.append(f"{spec['path']}: missing-runtime-module for {mod} (own={own})")
                        if side_dir is not None and side_dir.is_dir():
                            for entry in scope.get("entries") or []:
                                if entry.get("kind") == "project" and entry.get("jar") and entry["jar"] not in listed:
                                    wrong.append(f"{spec['path']}: missing-retained-bytes for {mod} sibling {entry['jar']}")
                                elif entry.get("kind") == "file" and entry.get("sha256"):
                                    if not (side_dir / "runtime" / entry["sha256"]).is_file():
                                        wrong.append(f"{spec['path']}: missing-retained-bytes for {mod} local file {entry.get('file')}")
                if isinstance(inventory, dict) and isinstance(inventory.get("scopes"), dict):
                    row["scopes"] = inventory["scopes"]
                if isinstance(inventory, dict) and isinstance(inventory.get("exactSources"), dict):
                    row["exactSources"] = inventory["exactSources"]
                if isinstance(inventory, dict) and isinstance(inventory.get("bindingControl"), dict):
                    row["bindingControl"] = inventory["bindingControl"]
                # (With each entry's own digest where the inventory lists them: two builds that are not bound are then
                # told apart by the entries that differ, by name. The first replay of JUnit #5852 could only say that
                # 223 entries on each side gave two digests.)
                row["archives"] = [{"name": name, "sha256": listed[name]["sha256"], "entries": archives.entries_in(listed[name]),
                                    **({"members": listed[name]["members"]} if isinstance(listed[name].get("members"), dict) else {})} for name in sorted(listed)]
            except (OSError, ValueError, AttributeError) as e:
                row["problem"] = f"not an inventory of archives: {e}"[:200]
                wrong.append(f"{spec['path']} is not an inventory of archives")
        if not path.is_file():
            wrong.append(f"{spec['path']} was not written")
        elif spec.get("equalsJson"):
            row["equalsJson"] = spec["equalsJson"]
            try:
                same = json.loads(path.read_text()) == json.loads((cwd / spec["equalsJson"]).read_text())
            except (OSError, ValueError) as e:
                same = False
                row["problem"] = str(e)
            row["matches"] = same
            if not same:
                wrong.append(f"{spec['path']} is not what {spec['equalsJson']} records")
        elif spec.get("sha256"):
            row["matches"] = row["sha256"] == spec["sha256"]
            if not row["matches"]:
                wrong.append(f"{spec['path']} is not the bytes the operation names")
        rows.append(row)
    return rows, wrong


# Where a Gradle user home keeps what it learned of each module in each repository: the metadata it read, and also
# each lookup that found nothing, which it then does not repeat for a day.
GRADLE_LOOKUPS = "caches/modules-2/metadata-*"


def keep_gradle_cache(scratch, offline, operation, staging, summary):
    """Reuse only the local build-logic cache and the exact published distribution, never a project output."""
    if (summary["unverifiable"] or summary["refused"] or not scratch.is_dir()
            or (operation.get("describes") or {}).get("template") != "jobs/case_task.py"):
        return []
    import zipfile
    saved = []
    distributions = {}
    for pin in operation.get("pinned", []):
        name = Path(pin["path"]).name
        if match := re.fullmatch(r"gradle-(.+)-(bin|all)\.zip", name):
            distributions[f"gradle-dist-{match[1]}-{match[2]}"] = staging / pin["path"]
    for folder in sorted(scratch.iterdir()):
        packed = distributions.get(folder.name)
        logic = folder.name.startswith("itl-build-logic-")
        if not (packed or logic) or not folder.is_dir() or folder.is_symlink():
            continue
        target = offline / folder.name
        if target.exists() or any(p.is_symlink() for p in folder.rglob("*")):
            continue
        if packed:
            # Even a fetch run that had access to the unpacked tools cannot change their bytes.
            with zipfile.ZipFile(packed) as dist:
                entries = {info.filename:info for info in dist.infolist() if not info.is_dir()}
                if {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()} != entries.keys():
                    continue
                if any(hashlib.sha256(dist.read(info)).hexdigest() != digest(folder / name) for name,info in entries.items()):
                    continue
        if logic:
            # Gradle locks its cache directory, but consumes the entries without overwriting them.
            for path in folder.rglob("*"):
                if path.is_file() and not re.fullmatch("[0-9a-f]{32,64}", path.name):
                    path.unlink()
                elif path.is_file():
                    path.chmod(0o444)
        sha, count, size = read_digest(folder)
        if count:
            offline.mkdir(exist_ok=True)
            folder.rename(target)
            saved.append({"path":target.name,"sha256":sha,"files":count,"bytes":size})
    return saved


def forget_misses(scratch: Path, depth: int = 3) -> list[dict]:
    """Make the build tools' homes a task keeps in its scratch folder forget what they looked for and did not find,
    and say what was cleared: for each Gradle user home there (a folder with `caches/modules-2`, at most `depth`
    folders down), its records of lookups (`caches/modules-2/metadata-*`). The files it fetched (`files-2.1`), its
    compiled scripts, its distributions and every other cache stay, so the home is kept and the next round reads the
    modules' metadata again from the door, on loopback, and asks it for what it lacked.

    Between two rounds only, when everything the task started has ended. Until 2026-12-03 nothing did this: JUnit
    #5852's Gradle home held the record of a miss from round 1, Gradle reported twelve Groovy jars missing in every
    later round without asking the door that had since staged them, and the resolution ended `no-progress`. The
    setups worked round it by emptying the home at every run, which fetches everything again each round and for
    each of a batch's parallel resolutions (VF-097 item 4). Gradle keeps hits and misses in one store with no way
    to drop the misses alone, so the records of lookups go whole; they are a few megabytes, and the jars are not."""
    cleared = []
    if not scratch.is_dir():
        return cleared
    # Maven caches negative results next to the artifact, at arbitrary depth.
    removed, total = [], 0
    for directory, folders, files in os.walk(scratch, followlinks=False):
        folders[:] = [name for name in folders if not name.startswith(("gradle-home-", "gradle-dist-", "itl-build-logic-"))]
        for name in files:
            if name.endswith(".lastUpdated") or name == "resolver-status.properties":
                path = Path(directory) / name
                if not path.is_symlink():
                    total += path.stat().st_size
                    path.unlink()
                    removed.append(path.relative_to(scratch).as_posix())
    if removed:
        cleared.append({"tool":"maven", "home":".", "cleared":sorted(removed), "bytes":total})
    level = [scratch]
    for _ in range(depth + 1):
        deeper = []
        for folder in level:
            if (folder / "caches/modules-2").is_dir():
                gone, size = [], 0
                for records in sorted(folder.glob(GRADLE_LOOKUPS)):
                    if records.is_dir() and not records.is_symlink():
                        size += sum(f.stat().st_size for f in records.rglob("*") if f.is_file() and not f.is_symlink())
                        shutil.rmtree(records, ignore_errors=True)
                        gone.append(records.relative_to(folder).as_posix())
                if gone:
                    cleared.append({"tool": "gradle", "home": folder.relative_to(scratch).as_posix(), "cleared": gone, "bytes": size})
                continue        # a home is not searched for homes
            try:
                deeper += [p for p in sorted(folder.iterdir()) if p.is_dir() and not p.is_symlink()]
            except OSError:
                continue
        level = deeper
    return sorted(cleared, key=lambda c: c["home"])


def how_it_ended(receipt: dict, ceiling: dict) -> dict:
    """How many rounds a resolution ran and why it stopped, for its receipt (`resolution`): a resolution ends when a
    round asks for nothing new, and a reader should not have to work that out from the rounds. `askedNew` has, for
    each round, how many things it asked for that the resolution had not been asked for before (paths a door could
    not serve, modules and files a log named)."""
    rounds = receipt["rounds"]
    new = [r.get("askedNew", 0) for r in rounds]
    last = new[-1] if new else 0
    if receipt["state"] == "ready":
        stopped = "ran-through"
        why = f"round {len(rounds)} ran through with no network" + (
            " and asked for nothing new" if not last else f"; it asked for {last} path(s) no run had asked for before, and did without them")
    elif receipt["outcome"] == "round-limit":
        stopped, why = "ceiling", f"the ceiling of {ceiling['rounds']} round(s) ({ceiling['from']}) was reached while rounds still asked for something new"
    elif receipt["outcome"] in ("no-progress", "undiagnosed") or (receipt["outcome"] == "absent" and rounds):
        stopped, why = "nothing-new", f"round {len(rounds)} failed and asked for nothing a repository of the operation could still bring"
    else:
        stopped, why = "withheld", f"withheld at the {receipt['stage']} stage ({receipt['outcome']})"
    return {"rounds": len(rounds), "fetchRuns": int("fetchRun" in receipt) + sum(1 for r in rounds if r.get("fetchRun")),
            "ceiling": ceiling["rounds"], "ceilingFrom": ceiling["from"], "askedNew": new, "stopped": stopped, "why": why}


def resolve(operation: dict, store: Store, cwd: Path, work: Path, allow: list[str], by: dict | None = None) -> dict:
    """Resolve an operation here, and return its receipt (written to the store). `work`: a folder of this attempt's
    own, for the views, the consumer's outputs and its logs. One resolution of a key at a time on a store: a
    second waits, and then finds the first one's receipt, which it does not write over when it is ready."""
    if os.environ.get("ITL_STORAGE_VOLUME") and not operation.get("storage"):
        volume = storage.configured()
        volume.declared_read(operation["base"]["path"], store.access)
        for read in reads_of(operation):
            volume.declared_read(read["path"], store.access, digest=read.get("sha256"))
    if operation.get("storage"):
        store.router = store.router or storage.configured()
        if store.router is None:
            raise storage.Held("readiness operation needs the configured storage volume")
        store.router.verify()
        if operation["storage"]["access"] != store.access:
            raise storage.Held("readiness operation belongs to another access scope")
        store.router.declared_read(operation["base"]["path"], store.access)
        for read in reads_of(operation):
            store.router.declared_read(read["path"], store.access, digest=read.get("sha256"))
        store.root = store.router.confined(f"inputs/{storage.name(store.access)}/readiness")
    lock = store.root / "locks" / f"{key(operation)}.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        return _resolve(operation, store, cwd, work, allow, by)


def collect_misses(missed, upstream):
    """One answer per missing path, preserving all decisions. A bad digest halts immediately."""
    faults = []
    for path in dict.fromkeys(missed):
        result = upstream(path)
        status = result["status"]
        if status == "digest-mismatch":
            raise Withheld("fetch", status, result["why"])
        if status in ("unverifiable", "unauthorized-source", "unnamed-repository"):
            address = result.get("source") or result.get("asked")
            faults.append({"path":path, "outcome":status, "why":without_queries(result["why"]),
                           **({"url":shown(address)} if address else {}),
                           **({"asked":shown(address)} if address and status != "unverifiable" else {})})
    return faults


def _resolve(operation: dict, store: Store, cwd: Path, work: Path, allow: list[str], by: dict | None) -> dict:
    k = key(operation)
    NOTICED.clear()
    NOTICED.update(unlisted={}, redirects=[], mode=unlisted_mode(operation))
    base = Path(operation["base"]["path"]).expanduser()
    listed = list(operation["base"].get("without") or [])
    laid_as = laid_without(operation) if base.is_dir() else {"without": listed, "leftOut": 0, "digest": None}
    without = laid_as["without"]
    as_of = operation["base"].get("asOf")
    earlier = store.receipt(k)
    receipt = {"schema": RECEIPT, "key": k, "operation": operation, "level": operation["level"], "state": "failed", "stage": None,
               "outcome": None, "why": None, "bundle": None, "offline": None, "rounds": [], "fetch": {"files": 0, "bytes": 0, "seconds": 0.0},
               # A base laid without some of its paths is said: it is not the base as it stands. Whether that is a state
               # the base was ever in is the operation's to say (`base.why`); the receipt repeats it and claims nothing.
               "base": {"path": str(base), "without": listed, "reconstructed": bool(without),
                        **({"asOf": {**as_of, "leftOut": laid_as["leftOut"], "digest": laid_as["digest"]}} if as_of else {}),
                        **({"why": operation["base"]["why"]} if operation["base"].get("why") else {})},
               "reads": [], "startedAt": now(), "at": None,
               "resolvedBy": {**(by or {}), "host": socket.gethostname()},
               "attempts": [*((earlier or {}).get("attempts") or []),
                            *([{k2: earlier.get(k2) for k2 in ("state", "stage", "outcome", "at", "resolvedBy")}] if earlier else [])]}
    if operation.get("lock"):
        # The entries of the input lock the operation's inputs were pinned in (jobs/setup.py): its `reads` and its
        # `pinned` carry their digests, which are checked here; the receipt names the entries.
        receipt["lock"] = operation["lock"]
    if earlier and earlier.get("state") == "ready" and not store.verify(k):
        if store.router and operation.get("storage"):
            desc = operation["describes"]
            store.router.reference(k, project=operation["storage"]["project"], pr=desc.get("pullRequest", "").split("/")[-1],
                                   job=(by or {}).get("job") or os.environ.get("VERIFY_JOB_ID", ""), task=desc["task"],
                                   parent=desc.get("revisions", {}).get("parent", ""), landed=desc.get("revisions", {}).get("fix", ""),
                                   access=store.access)
        return {**earlier, "reused": True}       # already certified, and its bundle is what it was: nothing to do
    # Only the extra digest is optional. The resolver still checks the actual permissions at each fetch.
    with contextlib.suppress(Exception):
        receipt["resolvedBy"]["sourceLists"] = lists_in_force(allow, fetch_rule(), replacements())[1]
    stage_root = store.router.root if store.router and operation.get("storage") else store.root
    staging = stage_root / "staging" / f"{k[:16]}-{secrets.token_hex(4)}"
    staging.mkdir(parents=True)
    work.mkdir(parents=True, exist_ok=True)
    # What this resolution takes on disk while it runs: its work folder (the views, each run's outputs, the task's
    # scratch folder with its tool's home and its build trees) and what it stages. Sampled, on a thread of its own.
    # Nothing had measured it: five JUnit resolutions at once took about 20 GB on 2026-12-01 (VF-097 items 1 and 4).
    peak = disk.Peak([work, staging, incoming(staging)], float(os.environ.get("ITL_DISK_SAMPLE_SECONDS") or 15)).start()
    staged, modules = [], set()
    sources = sources_of(operation)
    repositories, under = [s["asked"] for s in sources], (operation.get("layout") or {}).get("maven", "m2").strip("/")
    if any(s["asked"] != s["repository"] for s in sources):
        receipt["replaced"] = [{"repository": s["repository"], "by": s["asked"]} for s in sources if s["asked"] != s["repository"]]
    spec = door_of(operation)
    ceiling = {"rounds": CEILING, "from": "the resolver's backstop"}
    asked, brought, phase = [], [], ["the fetch run"]      # what a door's upstream was asked, what that brought, and for whom
    none_has = set()                                       # the paths every repository answered for and none has
    pins = {p.get("path") or p["url"]: p for p in (spec or {}).get("pins") or []}      # the files the operation itself vouches for
    ivy = (spec or {}).get("ivy") or []                                              # the Ivy repositories it names
    content = (spec or {}).get("content") or {}                                      # what a repository says it holds
    owned = [h for h in (held_of(Path("/nowhere"), operation, host=True) if spec else []) if h.get("owns")]

    # A retry after an `absent` withholding re-checks upstream rather than reusing cached 404s.
    use_absent = not (earlier and earlier.get("state") != "ready" and earlier.get("outcome") == "absent")
    unverified_urls = {}
    # The paths a repository refused with an HTTP status (401, 403, 5xx, 429 or 503 twice): an answer, which another round
    # would get again. A connection that dropped, was cut short or timed out is no answer, and the rounds ask again.
    refused_by_status = set()

    def upstream(path: str) -> dict:
        """What the operation's repositories have for a path a door was asked for: from the first that has it,
        against that repository's own checksum, into staging. The answer is in a door's words (jobs/door.py).
        A path every repository said it does not have is not asked for again in this resolution: a round that
        fails for something else would otherwise repeat every such question (a module's optional metadata)."""
        if door.clean(path) != path:
            return {"status": "absent"}        # not a path of a repository (it leads out of one, or is written to): nobody is asked
        if path in door.HINTS:
            return {"status": "absent"}
        if path in none_has:
            return {"status": "absent"}
        if any(door.owns(h, path) for h in owned):
            return {"status": "absent"}        # a folder of a prepared tree that answers alone for it: no repository is asked
        rel, unavailable = f"{under}/{path}", None
        if (staging / rel).is_file():      # here already, verified: a round whose door says it lacks it is not a reason to ask again
            return {"status": "served", "file": str(staging / rel), "source": None}
        if path.split("/", 1)[0] == door.IVY:
            # An Ivy repository's path stands for one address, and is asked of that repository alone: when the
            # operation names it. A build's Ivy repository nobody named is said, not asked and not passed over.
            address = door.ivy_address(path)
            if address is None:
                return {"status": "absent"}
            if not any(under_source(address, base) for base in ivy):
                return {"status": "unnamed-repository", "asked": address,
                        "why": f"the build asks an Ivy repository for {address}, and the operation names no Ivy repository that holds it (`door.ivy`: "
                               f"{', '.join(ivy) or 'none'}): name it in the repository's build profile (`ivy`) or in the request"}
            scheme, host, inside = path.split("/", 3)[1:]
            addresses = [f"{scheme}://{host}/" + quote(inside, safe="/+")]
        else:
            addresses = [repository.rstrip("/") + "/" + quote(path, safe="/+")
                         for repository in repositories_for_path(path, holding(repositories, path, content))]
        for url in addresses:
            try:
                got = fetch_file(url, staging, rel, allow, store, aside=work / "unverified", changing=door.mutable(path),
                                 pin=pins.get(path) or pins.get(url), use_absent=use_absent)
            except Withheld as e:
                if lacks(e, url, content):
                    e.outcome = "absent"       # this repository's way of saying it has no such file, as the operation states
                asked.append({"url": url, "outcome": "cached-absent" if e.cached else e.outcome})
                if e.outcome == "absent":
                    continue
                if e.outcome == "repository-unavailable":
                    unavailable = unavailable or e
                    if e.status is not None:
                        refused_by_status.add(path)
                    continue
                if e.outcome == "unverifiable" and e.kept:
                    unverified_urls[path] = without_queries(url)
                    return {"status": "unverifiable", "file": str(e.kept), "source": url, "why": e.why}
                return {"status": e.outcome, "why": e.why, "asked": e.asked or url}
            asked.append({"url": url, "outcome": "reused" if got.get("reused") else "fetched", "bytes": got["bytes"], "seconds": got["seconds"]})
            brought.append({**got, "phase": phase[0]})
            return {"status": "served", "file": str(staging / rel), "source": url}
        if unavailable:
            return {"status": "repository-unavailable", "why": unavailable.why}
        none_has.add(path)
        return {"status": "absent"}

    def asks(since: int = 0) -> dict:
        """What the repositories were asked on a door's behalf, from the `since`-th question on: each path of each
        repository is one, counted, and listed where it left the machine."""
        rows = asked[since:]
        return {"asked": len(rows), "fetched": sum(a["outcome"] == "fetched" for a in rows), "reused": sum(a["outcome"] == "reused" for a in rows),
                "absent": sum(a["outcome"] == "absent" for a in rows),
                "cachedAbsent": sum(a["outcome"] == "cached-absent" for a in rows),
                "outside": [a for a in rows if a["outcome"] not in ("reused", "cached-absent") and outside(a["url"])]}

    def lay(view: Path) -> dict:
        """A view of the base with what is staged so far laid over it: the files by their path in it."""
        laid = {f["path"]: staging / f["path"] for f in staged}
        laid.update({f"{rel}.{kind}": staging / f"{rel}.{kind}" for rel in list(laid) for kind in VOUCHERS
                     if (staging / f"{rel}.{kind}").exists()})   # beside what they vouch for
        overlay(base, without, laid, view, walk=(operation.get("view") or {}).get("walk") or [])
        return laid

    def module(coordinate: tuple) -> list[dict]:
        """A module, and the parents its POM names (a POM cannot be read without them), as far up as a
        repository has them. A parent no repository here has is left to the task to ask for: the base may hold it."""
        got = fetch_coordinate(coordinate, repositories, staging, under, allow, store, pins, content, use_absent=use_absent)
        modules.add(coordinate)
        child = coordinate
        for _ in range(12):
            pom = next((staging / f["path"] for f in got if f["path"].endswith(f"{child[1]}-{child[2]}.pom")), None)
            parent = parent_of(pom.read_text(errors="replace")) if pom else None
            if not parent or parent in modules:
                break
            try:
                more = fetch_coordinate(parent, repositories, staging, under, allow, store, pins, content, use_absent=use_absent)
            except Withheld as e:
                if e.outcome not in ("absent", "repository-unavailable", "unverifiable"):
                    raise
                break
            modules.add(parent)
            got += [{**f, "for": f"the parent of {':'.join(child)}"} for f in more]
            child = parent
        return got

    try:
        if not base.is_dir():
            raise Withheld("base", "absent", f"the base {base} is not on this runner")
        # What the task reads beside the base is read against its digest once, before the first round runs on it.
        receipt["reads"] = check_reads(operation)
        # A pinned input is fetched when the view will not have it: the base lacks it, or it is under a path left out.
        gone = lambda path: any(path.strip("/") == w.strip("/") or path.strip("/").startswith(w.strip("/") + "/") for w in without)
        need = [("pinned", pin) for pin in operation.get("pinned") or [] if gone(pin["path"]) or not (base / pin["path"]).exists()]
        for pin in operation.get("pinned") or []:      # one the base holds is the pinned one, or the base is not what the operation says
            kind = "sha512" if pin.get("sha512") else "sha256"
            if ("pinned", pin) not in need and digest(base / pin["path"], kind) != pin[kind].lower():
                raise Withheld("base", "digest-mismatch", f"{pin['path']} in the base is not the {kind} the operation pins")
        own = operation.get("rounds")
        limit = max(1, min(CEILING, int(own))) if own else CEILING      # never fewer than one: readiness is an offline run that passed
        ceiling.update(rounds=limit, **{"from": "the operation's `rounds`" if own else "the resolver's backstop"})
        carried, taken = [], 0      # what a closed door's misses brought for the next round, and how much of `brought` is staged
        known = set()               # the paths a door could not serve at some point of this resolution: asked for, so not new again
        deeper = 0                  # failed rounds in a row whose misses brought something: a graph that shows a layer a start
        reopen = True               # whether opening the door again may help: not once it was opened again and brought nothing

        def fetch_run(tag: str, pinned: list, only: list | None = None) -> dict:
            """The task's own steps once, behind an open door, and the record of that. What the task writes here is no
            result, and neither is its exit: the run brings files into staging and can grant nothing. `tag` names its
            folders and logs (`fetch` for the one before the rounds). `only`: the steps to run in place of the task's own."""
            nonlocal taken
            view, out, log = work / f"view-{tag}", work / f"out-{tag}", work / f"consumer-{tag}.log"
            laid = lay(view)
            out.mkdir(exist_ok=True)
            the_door = door.Door(staged=[staging / under], held=held_of(view, operation, host=True), upstream=upstream,
                                 log=work / f"door-{tag}.jsonl")
            # What the task writes in the fetch run is no result and no input of the offline run: its work tree is
            # read as it is and written to a folder that is thrown away, where this host can lay one over the other.
            over = work / f"over-{tag}"
            if cwd.resolve() in (over.resolve(), *over.resolve().parents):       # never a folder inside the one it is laid over
                over = store.root / "work" / f"{k[:16]}-over-{secrets.token_hex(4)}"
            had, since = len(brought), len(asked)
            try:
                with (download_phase() if os.environ.get("ITL_DOWNLOAD_STATE") else fetch_slot(repositories)) as slot_ref:      # one of the machine's, when a repository of it is outside
                    try:
                        started = time.monotonic()
                        ok, steps, seen = run_consumer(operation, view, out, cwd, log, base, extra_ro=[staging], fetched=laid, the_door=the_door, fetch_steps=only,
                                                       scratch=work / f"scratch-{tag}", over=over)
                    finally:
                        # The fetch run is over: the door asks nobody from here on, whoever still held a connection to it.
                        the_door.end()
                slot = slot_ref.slot if isinstance(slot_ref, _DownloadPhase) else slot_ref
            finally:
                said = the_door.summary()
                try:
                    warm = keep_gradle_cache(work / f"scratch-{tag}", work / "scratch", operation, staging, said)
                finally:
                    sandbox.discard(work / f"scratch-{tag}")
                    sandbox.discard(out)
                    sandbox.discard(over)
            new = brought[had:]
            staged.extend(new)
            taken = len(brought)
            known.update(said["notFound"])
            record = {"exitedZero": ok, "seconds": round(time.monotonic() - started, 1), "slot": slot, "steps": steps, "network": seen, "log": str(log),
                      "door": {**{k: said[k] for k in ("requests", "paths", "served", "unverifiable", "refused")}, "notFound": len(said["notFound"])},
                      # Each path asked of each repository: counted, and listed where it left the machine.
                      "upstream": asks(since),
                      "fetched": [*pinned, *new]}
            if warm:
                record["retainedCaches"] = warm
            fault = next((r for r in said["refused"] if r["outcome"] in ("unauthorized-source", "digest-mismatch", "unnamed-repository")), None)
            if fault is None and not ok:
                # A repository that answered "no" with a status ends it here, where rounds would only ask it again
                # (fifty of them, for a repository that answers 401). One whose connection failed is asked again by them.
                fault = next((r for r in said["refused"] if r["outcome"] == "repository-unavailable" and r["path"] in refused_by_status), None)
            if fault:      # not something the task lacks: a source the machine may not ask or the operation does not name, or a file that is not what its repository says
                receipt.setdefault("fetchRun", record)
                raise Withheld("fetch", fault["outcome"], fault["why"], asked=fault["asked"] if fault["outcome"] in ("unauthorized-source", "unnamed-repository") else None)
            return record

        again = None                # the record of a fetch run made between two rounds, for the round it came before
        if spec:
            # The fetch run: the task's own steps once, behind an open door. Its pinned inputs first, since the tool
            # it starts may be one of them.
            with download_phase():
                staged += [{**fetch_pinned(pin, staging, allow, store), "phase": "pinned"} for _, pin in need]
            pinned, need = list(staged), []
            receipt["fetchRun"] = fetch_run("fetch", pinned, operation["task"].get("fetchSteps"))
            if early := fetch_run_failure(receipt["fetchRun"]):
                raise early
            # A fetch run that did not exit 0 may have stopped before it had asked for everything (a request of its
            # tool's that timed out): the first round's misses are then likely one layer of several.
            deeper = 0 if receipt["fetchRun"]["exitedZero"] else 1
        for n in range(1, limit + 2):
            entry = {"n": n, "fetched": carried, "missing": [], "result": None, "offlineSeconds": None, "askedNew": 0}
            carried = []
            receipt["rounds"].append(entry)
            if again:
                entry["fetchRun"], again = again, None
            if n > 1:
                # A build tool's home kept from round to round remembers what it could not find, and does not ask again.
                forgot = forget_misses(work / "scratch")
                if forgot:
                    entry["forgot"] = forgot
            nowhere = []
            with download_phase():
                for kind, item in need:
                    try:
                        got = [fetch_pinned(item, staging, allow, store)] if kind == "pinned" else module(item) if kind == "module" else \
                            fetch_named(item, repositories, staging, under, allow, store, pins, content, use_absent=use_absent)
                    except Withheld as e:
                        if kind == "pinned" or e.outcome != "absent":
                            raise
                        nowhere.append(e)      # one line of a log read as a module no source has: the others may be all the task lacks
                        continue
                    got = [{**f, "phase": "pinned" if kind == "pinned" else f"before round {n}"} for f in got]
                    entry["fetched"] += got
                    staged += got
            if nowhere:
                entry["absent"] = [e.why for e in nowhere]
                if not entry["fetched"]:
                    raise nowhere[0]
            view, out, log = work / f"view-{n}", work / f"out-{n}", work / f"consumer-{n}.log"
            laid = lay(view)
            out.mkdir(exist_ok=True)
            started = time.monotonic()
            ok, steps, seen = run_consumer(operation, view, out, cwd, log, base, extra_ro=[staging], fetched=laid,
                                           staged=staging / under, door_log=work / f"door-{n}.jsonl" if spec else None)
            entry["offlineSeconds"] = round(time.monotonic() - started, 1)
            receipt["offline"] = {"network": seen, "steps": steps, "round": n, "log": str(log)}
            missed = []
            if spec:
                rows = []
                try:
                    for line in (work / f"door-{n}.jsonl").read_text(errors="replace").splitlines():
                        try:
                            row = json.loads(line)
                        except ValueError:
                            continue
                        # The door writes this file inside the task's sandbox, where the task could write it too: a
                        # row counts only as a path of a repository, which is all that is then asked upstream.
                        if isinstance(row, dict) and isinstance(row.get("path"), str) and door.clean(row["path"]) == row["path"]:
                            rows.append(row)
                except OSError:
                    rows = []
                # Each step runs behind a closed door of its own, which decides a path once: a path two steps asked
                # for is one path here, as it is in the fetch run, whose one door serves every step.
                rows = list({row["path"]: row for row in rows}.values())
                # (A path a prepared tree answers alone for, and lacks, is no question for a repository: `door.owns`.)
                missed = [row["path"] for row in rows if row.get("status") == 404 and not any(door.owns(h, row["path"]) for h in owned)]
                entry["door"] = {"paths": len(rows), "held": sum(r.get("from") == "held" for r in rows), "staged": sum(r.get("from") == "staged" for r in rows),
                                 "notFound": len(missed)}
                # What this round asked for that no run of this resolution had asked a door for and not got: the measure
                # of whether a resolution still progresses. A path nobody has (a module's optional metadata) is asked
                # for in every round, and is new once.
                entry["askedNew"] = len(set(missed) - known)
                known.update(missed)
            if ok:
                rows, wrong = check_outputs(operation, out, cwd)
                receipt["offline"]["outputs"] = rows
                if wrong:
                    raise Withheld("outputs", "output-mismatch", "; ".join(wrong))
                if operation["level"] == "tests-run":
                    # The level is shown, not said: a task that ran through and left no sign of a test is a build.
                    promise = operation["task"].get("tests") or {}
                    shown = evidence.scoped_tests(promise, steps) if "byStep" in promise else evidence.tests(promise, out, log)
                    receipt["offline"]["evidence"] = {x: shown[x] for x in ("source", "reports", "runs", "executed", "failed", "errors", "skipped", "suites", "promised", "unmet", "why", "population", "steps",
                                                                                           "failing", "erroring", "unreadable", "setAside") if x in shown}
                    if shown["unmet"]:
                        raise Withheld("level", "tests-not-shown" if shown["executed"] < shown["promised"]["min"] else "tests-not-as-declared",
                                       "the task ran through, and at the level tests-run that is not enough: " + "; ".join(shown["unmet"]))
                entry["result"] = "passed"
                break
            entry["result"] = "failed"
            if missed:
                # What the closed door could not serve is known by its path: the repositories are asked for exactly
                # that. A path none of them has was a question the tool can live with (a module's optional metadata).
                phase[0] = f"before round {n + 1}"
                before = len(asked)
                try:
                    with download_phase():
                        faults = collect_misses(missed, upstream)
                    if faults:
                        entry["misses"] = faults
                        first = faults[0]
                        raise Withheld("fetch", first["outcome"], first["why"], asked=first.get("asked"))
                finally:
                    entry["upstream"] = asks(before)      # what this round's misses were asked of the repositories, as the fetch run's are counted
                carried, taken = brought[taken:], len(brought)
                staged += carried
                if carried:
                    if n > limit:
                        raise Withheld("rounds", "round-limit", f"{limit} round(s) were not enough ({ceiling['from']}), and the last one still brought "
                                                                 f"something new; the door was last asked for {len(missed)} path(s) it did not have")
                    deeper += 1
                    if deeper >= 2 and reopen:
                        # A closed door learns one layer of a graph a start: a POM it lacked hides what that POM names,
                        # and a tool that stops at the first configuration it cannot resolve hides the next one. A
                        # second round in a row that still brought something says the graph is deeper than a round
                        # sees, so the door is opened once more and the tool asks its way through every layer in one
                        # start, as in the fetch run. Readiness is still decided by the offline round that follows
                        # (VF-097 item 3: seven rounds of 2 to 8 paths each for Spring Framework #37593, after a fetch
                        # run that had failed on a timeout).
                        phase[0] = f"the fetch run before round {n + 1}"
                        lacking = retry_steps(operation["task"]["steps"], steps)
                        again = fetch_run(f"fetch-{n + 1}", [], lacking)
                        reopen = bool(again["fetched"])      # a task that asks an open door for nothing it needs is not asked twice
                    continue
            deeper = 0
            stopped = next(s for s in steps if unexpected_exit(s))
            text = log.read_text(errors="replace")  # independent steps can request different missing modules in one round
            missing, named = missing_coordinates(text), missing_files(text)
            entry["missing"] = [":".join(m) for m in missing]
            if named:
                entry["missingFiles"] = [f"{':'.join(f[:3])} {f[3]}" for f in named]
            if not missing and not named:
                with log.open("rb") as step_log:
                    step_log.seek(stopped["logStart"])
                    diagnostic = step_log.read(stopped["logEnd"] - stopped["logStart"]).decode(errors="replace")
                raise consumer_failure(stopped, diagnostic)
            have = {f["path"] for f in staged}
            path_of = lambda f: f"{under}/{f[0].replace('.', '/')}/{f[1]}/{f[2]}/{f[3]}"
            # A module's own fetch brings its POM, its Gradle metadata and its main JAR: a file named beside them is
            # asked for by its name, and so is one of those three when the module is here and the file is not.
            with_module = lambda f: f[:3] not in modules and f[3] in {f"{f[1]}-{f[2]}{suffix}" for suffix in (".pom", ".module", ".jar")}
            tried = {":".join(m) for m in missing} & {why.split(": ")[0] for r in receipt["rounds"] for why in r.get("absent") or []}
            need = [("module", m) for m in missing if m not in modules and ":".join(m) not in tried] + \
                [("file", f) for f in named if path_of(f) not in have and not with_module(f)]
            entry["askedNew"] += len(need)
            if not need and tried:
                raise Withheld("fetch", "absent", "; ".join(why for r in receipt["rounds"] for why in r.get("absent") or [])[:600])
            if not need:
                # The usual cause: a second tool of the task reads another place than where the files were laid (S48's
                # first run: a POM laid in Maven's layout, and Gradle asking its own cache for it). Its line says which.
                said = next((line.strip() for line in reversed(text.splitlines()) if any(m[1] in line for m in [*missing, *named])), "")
                raise Withheld("consumer", "no-progress", f"it asks again for what it was given: {', '.join(entry['missing'] or entry.get('missingFiles') or [])}. The files are "
                                                           f"under {under}/ in Maven's layout, and what asks now does not read them there: {said[:300]}")
            if n > limit:
                raise Withheld("rounds", "round-limit", f"{limit} round(s) were not enough ({ceiling['from']}), and the last one still named something "
                                                         f"new; still missing: {', '.join(entry['missing'] or entry.get('missingFiles') or [])}")
        # Published in one step, read-only, and only now that the operation ran through without the network: said
        # by the last round's own record, and not by the loop above having ended.
        if not receipt["rounds"] or receipt["rounds"][-1].get("result") != "passed":
            raise Withheld("rounds", "no-offline-run", "no offline run of the task passed: nothing was shown ready, and nothing is published")
        files = tree(staging, entries=True)
        named = {f["path"]: f for f in staged}
        manifest = {"key": k, "digest": tree_digest(files),
                    "files": [{**f, **{x: named[f["path"]][x] for x in ("source", "verifiedBy", "phase") if f["path"] in named and x in named[f["path"]]}} for f in files]}
        (staging / "bundle.json").write_text(json.dumps(manifest, indent=2) + "\n")
        for path in staging.rglob("*"):
            if path.is_file():
                path.chmod(0o444)
        if operation.get("storage"):
            ref = store.router.publish(staging, k, "resolver", role="readiness-bundle", access=store.access)
            desc = operation["describes"]
            job = receipt["resolvedBy"].get("job") or os.environ.get("VERIFY_JOB_ID", "")
            pins = desc.get("revisions", {})
            store.router.reference(k, project=operation["storage"]["project"], pr=desc.get("pullRequest", "").split("/")[-1],
                                   job=job, task=desc["task"], parent=pins.get("parent", ""), landed=pins.get("fix", ""), access=store.access)
            receipt["storageRef"] = {**ref, "producer": {"job": job, "revision": os.environ.get("VERIFY_SOURCE_COMMIT"),
                                                         "attempt": os.environ.get("VERIFY_ATTEMPT_ID")}}
        else:
            store.bundle(k).parent.mkdir(parents=True, exist_ok=True)
            if store.bundle(k).exists():   # a bundle the receipt no longer vouches for: set aside, never mixed with
                store.bundle(k).rename(store.root / "staging" / f"{k[:16]}-replaced-{secrets.token_hex(4)}")
            os.rename(staging, store.bundle(k))
        for row in receipt["offline"].get("outputs") or []:
            if isinstance(row.get("tree"), dict):      # a folder the task made for another to read: kept by its digest, now that the task is ready
                kept = store.produce(out / row["path"], row["tree"]["sha256"])
                row["tree"]["kept"] = storage.PRODUCED + store.access + "/" + row["tree"]["sha256"] if operation.get("storage") else str(kept)
        receipt.update(state="ready", outcome="ready", bundle={"path": str(store.bundle(k)), "digest": manifest["digest"], "files": manifest["files"]})
        if drift := snapshot_drift(manifest["files"]):
            receipt["snapshotDrift"] = drift
    except Withheld as e:
        receipt.update(state="failed", stage=e.stage, outcome=e.outcome, why=e.why, **({"asked": e.asked} if e.asked else {}))
        failed = store.root / "failed" / staging.name      # kept for whoever reads the diagnosis; never a bundle
        failed.parent.mkdir(parents=True, exist_ok=True)
        os.rename(staging, failed)
    finally:
        shutil.rmtree(incoming(staging), ignore_errors=True)      # what arrived and was never vouched for
    # Every file a repository served with nothing to vouch for it, as it arrived: its path, its size and its digest.
    # A profile that is to vouch for such files pins each by that digest, and one withheld resolution then names
    # them all (the POM of gRPC's r8 and its JAR), not the first alone.
    aside = work / "unverified" / under
    unvouched = [{"path": p.relative_to(aside).as_posix(), "url":unverified_urls.get(p.relative_to(aside).as_posix()),
                  "bytes": p.stat().st_size, "sha256": digest(p)} for p in sorted(aside.rglob("*")) if p.is_file()] \
        if aside.is_dir() else []
    if unvouched:
        receipt["unvouched"] = unvouched[:200]
    asked_upstream = list(asked)
    between = [r["fetchRun"] for r in receipt["rounds"] if r.get("fetchRun")]      # the door opened again between two rounds
    fetched = [*((receipt.get("fetchRun") or {}).get("fetched") or []), *(f for run in between for f in run["fetched"]),
               *(f for r in receipt["rounds"] for f in r["fetched"])]
    receipt["starts"] = {"fetchRun": int("fetchRun" in receipt) + len(between), "offline": len(receipt["rounds"])}      # how often the task's tool was started
    receipt["resolution"] = how_it_ended(receipt, ceiling)
    again = [f for f in fetched if f.get("reused")]      # taken from the pool: this runner had fetched and verified them before
    asked = [f for f in fetched if not f.get("reused") and outside(f.get("source") or "file:")]     # what left this machine as requests
    cached_absent = sum(a["outcome"] == "cached-absent" for a in asked_upstream)
    receipt["fetch"] = {"files": len(fetched), "bytes": sum(f["bytes"] for f in fetched), "seconds": round(sum(f["seconds"] for f in fetched), 3),
                        "reused": len(again), "reusedBytes": sum(f["bytes"] for f in again),
                        "outside": {"files": len(asked), "bytes": sum(f["bytes"] for f in asked)},
                        # Every question a door's upstream put to a repository in this resolution, the fetch run's and the
                        # rounds': the ones answered "not here" are requests too, and are counted where they left the machine.
                        "doorAsked": {"questions": len(asked_upstream),
                                      "outside": sum(1 for a in asked_upstream if a["outcome"] not in ("reused", "cached-absent") and outside(a["url"])),
                                      **({"cachedAbsent": cached_absent} if cached_absent else {})},
                        "unlistedMode": NOTICED["mode"],
                        "unlisted": sorted(NOTICED["unlisted"].values(), key=lambda u: u["folder"]),
                        "redirects": NOTICED["redirects"][:200]}
    rule = fetch_rule()
    warnings = []
    if len(asked) > rule["warnFiles"] or receipt["fetch"]["outside"]["bytes"] > rule["warnBytes"]:
        # Said, and not stopped: the user decides afterwards whether this operation should fetch so much (2026-11-28).
        warnings.append(f"this resolution asked repositories outside the machine for {len(asked)} file(s), "
                        f"{receipt['fetch']['outside']['bytes']:,} bytes: more than the {rule['warnFiles']:g} files or "
                        f"{rule['warnBytes']:,.0f} bytes a resolution is expected to need (fetch_warn_files, fetch_warn_bytes). "
                        "It was not stopped; see what its task resolves before it runs on another machine or again from a cold pool")
    if receipt["fetch"]["unlisted"]:
        # Said, and not stopped (the user, 2026-11-29): the agent used its judgment, and a person decides whether the
        # source joins the list. `pipeline.py sources` proposes each folder; `sources allow` is the person's answer.
        warnings.append(unlisted_warning(receipt["fetch"]["unlisted"]))
    if warnings:
        receipt["warnings"] = warnings
    receipt["disk"] = {**peak.stop(), "of": "the resolution's work folder and what it staged",
                       "bundleBytes": disk.used(store.bundle(k)) if receipt["state"] == "ready" else 0}
    receipt["fetch"]["downloadWaitSeconds"] = round(NOTICED.get("downloadWaitSeconds", 0), 3)
    receipt["at"] = now()
    receipt = store.write_receipt(receipt)
    if ref := receipt.get("storageRef"):
        # The verified local generation can serve another job while the archive seals it.
        # The remote reference appears in Git only once its inventory and every member have custody.
        import replay_storage
        desc = operation["describes"]
        ref = {**ref, "operation": k, "project": operation["storage"]["project"], "task": desc["task"],
               "pr": desc.get("pullRequest", "").split("/")[-1], "pins": desc.get("revisions", {})}
        if ref["access"] == "ordinary" and not replay_storage.artifacts.off():
            try:
                ref = replay_storage.seal(store.router, ref)
            except (replay_storage.artifacts.Unavailable, replay_storage.artifacts.StoreError,
                    replay_storage.artifacts.ManifestError, storage.Held, OSError) as exc:
                with store.router.writer() as db:
                    store.router.event(db, "archive held", k, str(exc))
                receipt["archiveHold"] = type(exc).__name__ + ": see the private storage journal"
        receipt = store.write_receipt({**receipt, "storageRef": ref})
    return receipt


def oversized(root: Path, over: int = RECEIPT_MAX_BYTES) -> list[Path]:
    """A checkout's receipts over the size no commit should take: what `slim` takes when no file is named."""
    folder = Path(root) / FOLDER / "receipts"
    return [p for p in sorted(folder.glob("*.json")) if p.stat().st_size > over] if folder.is_dir() else []


def cmd_slim(args) -> int:
    store = Store(Path(args.store))
    paths = [Path(p) for p in args.receipts] or oversized(Path(args.root), args.over)
    rows = []
    for path in paths:
        if not path.is_file():
            rows.append({"path": str(path), "state": "not there"})
            continue
        rows.append(slim_file(path, store, args.apply))
    waiting = [r for r in rows if r["state"] in ("would be slimmed", "not there")]
    if args.json:
        print(json.dumps({"store": str(store.root), "applied": bool(args.apply), "receipts": rows}, indent=1))
    else:
        if not rows:
            print(f"no receipt here is over {args.over:,} bytes: nothing to bring to the form")
        for r in rows:
            head = f"{Path(r['path']).name[:12]} ({r.get('bytes', 0):,} bytes): {r['state']}"
            if r["state"] in ("would be slimmed", "slimmed"):
                lists = "; ".join(f"{m['name']} at {m['output']}, {m['count']:,} entries ({m['sha256'][:12]})" for m in r["lists"])
                head += (f", {r['slimBytes']:,} bytes ({r['slimSha256'][:12]}); {len(r['lists'])} list(s) " +
                         ("kept in" if r["state"] == "slimmed" else "would go to") + f" {store.entries}: {lists}; the original ({r['original']['sha256'][:12]}) " +
                         ("is kept whole in" if r["state"] == "slimmed" else "would first be kept whole in") + f" {store.root / 'originals'}")
            print(head)
        if waiting and not args.apply:
            print("nothing was changed: --apply does it")
    return 1 if waiting else 0


def receipt_file(named: str, root: Path, store: "Store") -> Path | None:
    """A receipt's file by its path, or by its key or the start of it: in the checkout, then in the store."""
    if Path(named).is_file():
        return Path(named)
    for folder in (Path(root) / FOLDER / "receipts", store.root / "receipts"):
        found = sorted(folder.glob(f"{named}*.json")) if folder.is_dir() else []
        if len(found) == 1:
            return found[0]
    return None


def cmd_entries(args) -> int:
    store = Store(Path(args.store))
    out, code = [], 0
    for named in args.receipts:
        path = receipt_file(named, Path(args.root), store)
        if path is None:
            out.append({"receipt": named, "problem": "no one receipt of that name is here or in the store"})
            code = 1
            continue
        receipt = json.loads(path.read_bytes())
        folders = list_folders(store, Path(args.root))
        said = entry_lists(receipt, folders)
        restored = 0
        if said["missing"] and args.sources:
            wanted = {m["record"]["sha256"] for m in said["missing"]}
            for source in args.sources:
                restored += lists_in(json.loads(Path(source).read_bytes()), wanted, store.entries)
            said = entry_lists(receipt, folders)
        out.append({"receipt": str(path), **said, "restored": restored})
        code = code or (1 if said["missing"] or said["wrong"] else 0)
    if args.json:
        print(json.dumps(out[0] if len(out) == 1 else out, indent=1))
        return code
    for said in out:
        if said.get("problem"):
            print(f"{said['receipt']}: {said['problem']}")
            continue
        rows = said["archives"]
        print(f"{str(said['key'])[:12]}: {len(rows)} archive(s) recorded; {sum(r['list'] == 'receipt' for r in rows)} list(s) of entries in the receipt, "
              f"{sum(r['list'] == 'record' for r in rows)} named by digest" + (f"; {said['restored']} taken back into {store.entries}" if said["restored"] else ""))
        for r in rows:
            entries_ = r.get("entries") or {}
            print(f"  {r['output']}: {r['name']}  {str(r['sha256'])[:12]}  " +
                  (f"{entries_.get('count'):,} entries ({str(entries_.get('sha256'))[:12]})" if entries_ else "no entries recorded") +
                  f"  [{r['list'] or 'no list'}: {r['state']}]")
        for bad in said["missing"] + said["wrong"]:
            print(f"  {bad['name']}: {bad['why']}")
        if said["read"]:
            print(f"  read in full: {said['read']['archives']} archive(s), {said['read']['entries']:,} entries, each list as its digest says; "
                  f"digest of all of it {said['read']['sha256']}")
    return code


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="readiness.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("key")
    p.add_argument("operation")
    p = sub.add_parser("resolve")
    p.add_argument("operation")
    p.add_argument("--store", default=os.environ.get("ITL_READINESS_STORE") or "~/.cache/in-the-loop/readiness")
    p.add_argument("--work", help="a folder for this attempt's views and logs (default: a new one under the store)")
    p.add_argument("--receipt", help="also write the receipt here (a job's declared output)")
    p = sub.add_parser("digest", help="the digest a `reads` entry names for a file or a folder")
    p.add_argument("path")
    p = sub.add_parser("status")
    p.add_argument("key")
    p.add_argument("--store", default=os.environ.get("ITL_READINESS_STORE") or "~/.cache/in-the-loop/readiness")
    p = sub.add_parser("keep-snapshots", help="keep, from the bundles published here, each snapshot file not kept yet (no request is made)")
    p.add_argument("--store", default=os.environ.get("ITL_READINESS_STORE") or "~/.cache/in-the-loop/readiness")
    p = sub.add_parser("entries", help="every archive a receipt records, each list of entries held to its digest (exit 1: one is missing or wrong)")
    p.add_argument("receipts", nargs="+", help="a receipt's file, or its key or the start of it (this checkout's, then the store's)")
    p.add_argument("--from", dest="sources", action="append", default=[], metavar="FILE",
                   help="a file that lists the archives (a receipt as it was written, a task's inventory): a list that is not on this "
                        "machine is taken from it, by its digest, and kept in the store")
    p.add_argument("--store", default=os.environ.get("ITL_READINESS_STORE") or "~/.cache/in-the-loop/readiness")
    p.add_argument("--root", default=str(CHECKOUT), help="the checkout whose receipts and applied lists are meant (default: this one)")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("slim", help="bring receipts that list every entry of a long archive to the form that names the list by its digest")
    p.add_argument("receipts", nargs="*", help="the files (default: this checkout's receipts over the size no commit should take)")
    p.add_argument("--apply", action="store_true", help="do it: keep the lists and the original in the store, then replace the file (default: say what would be done)")
    p.add_argument("--over", type=int, default=RECEIPT_MAX_BYTES, help=f"with no file named: the receipts over this many bytes (default {RECEIPT_MAX_BYTES:,})")
    p.add_argument("--store", default=os.environ.get("ITL_READINESS_STORE") or "~/.cache/in-the-loop/readiness")
    p.add_argument("--root", default=str(CHECKOUT), help="the checkout whose receipts are meant when no file is named (default: this one; "
                                                            "another checkout's, when that one's code is of a line before this command)")
    p.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "slim":
        return cmd_slim(args)
    if args.command == "entries":
        return cmd_entries(args)
    if args.command == "keep-snapshots":
        added = Store(Path(args.store)).keep_from_bundles()
        print(json.dumps({"kept": len(added), "bytes": sum(a["bytes"] or 0 for a in added), "files": added}, indent=1))
        return 0
    if args.command == "status":
        print(json.dumps(Store(Path(args.store)).check(args.key), indent=2))
        return 0
    if args.command == "digest":
        got, files, size = read_digest(Path(args.path).expanduser())
        print(json.dumps({"path": args.path, "sha256": got, "files": files, "bytes": size}))
        return 0
    operation = json.loads(Path(args.operation).read_text())
    wrong = problems(operation)
    if wrong:
        sys.exit("not an operation:\n  " + "\n  ".join(wrong))
    if args.command == "key":
        print(key(operation))
        return 0
    store = Store(Path(args.store), access=os.environ.get("ITL_STORAGE_ACCESS", "ordinary"))
    work = Path(args.work) if args.work else Path(os.environ.get("ITL_RESOLUTION_WORK") or store.root / "work") / f"{key(operation)[:16]}-{secrets.token_hex(4)}"
    allow = json.loads(os.environ.get("ITL_FETCH_ALLOW") or "[]")
    receipt = resolve(operation, store, Path.cwd(), work, allow, by={"job": os.environ.get("VERIFY_JOB_ID")})
    if args.receipt:
        Path(args.receipt).parent.mkdir(parents=True, exist_ok=True)
        # (A receipt found here ready, and written before 2026-12-04, still lists every entry: the job's output names
        # its long lists as a new one does.)
        public, _ = slimmed({k: v for k, v in receipt.items()}, store.entries)
        if operation.get("storage"):
            import replay_storage
            public = replay_storage.public_readiness(store, public)
        Path(args.receipt).write_text(json.dumps(public, indent=2) + "\n")
        if (ref := public.get("storageRef")) and ref.get("access") == "ordinary" and ref.get("archiveReceipt"):
            # Per-key records land independently. The case receipt ties the reference to this producer.
            import immutable
            immutable.publish(Path("verification/storage/references/ordinary") / (ref["key"] + ".json"), immutable.encoded(ref))
        # The lists it names go out with it, beside the receipts' folder (`entries/`, which no commit takes): the job's
        # outputs then hold them, and so does the private archive that keeps a job's outputs whole.
        for name in named_lists(public):
            source, beside = archives.list_path(store.entries, name), archives.list_path(Path(args.receipt).parent.parent / "entries", name)
            if source.is_file() and not beside.is_file():
                beside.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, beside)
    rounds = receipt["rounds"]
    print(f"readiness {receipt['key'][:12]}: {receipt['state']}" + (" (reused: already certified here)" if receipt.get("reused") else "") +
          (f" after {receipt['starts']['fetchRun']} fetch run(s) and {len(rounds)} round(s), {receipt['fetch']['files']} file(s) fetched; "
           f"{receipt['resolution']['why']}" if not receipt.get("reused") else "") +
          (f"; withheld at the {receipt['stage']} stage ({receipt['outcome']}): {without_queries(str(receipt['why']))}" if receipt["state"] != "ready" else ""))
    return 0 if receipt["state"] == "ready" else 1


if __name__ == "__main__":
    sys.exit(main())
