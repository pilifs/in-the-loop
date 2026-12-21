#!/usr/bin/env python3
"""Setup as a tool: the command behind `/run-setup` (.claude/skills/run-setup/SKILL.md).

A setup used to be a session's own work: an agent cloned, fetched, verified and built inline, and wrote what it
had done as free prose (VF-070, VF-072 item 6). Here a setup is a **request**, a few **jobs**, and three records
that always have the same shape: the **input lock** (what was pinned, by which digest, with which signature), a
readiness **receipt** for every task (jobs/readiness.py), and the **setup record** in fixed sections. This file
writes the jobs' manifests and the records. It fetches nothing, clones nothing and builds nothing when a session
runs it: only the `--run` forms do work, and those are the steps of jobs.

    python3 jobs/setup.py check REQUEST                what the request asks for, and what is wrong with it
    python3 jobs/setup.py expand REQUEST               write, for each case that uses the task template, its tools, its task and its spec
    python3 jobs/setup.py fallback REQUEST             for a task withheld because a SNAPSHOT parent has gone: the next step of the ladder
    python3 jobs/setup.py pin REQUEST                  write the manifest of the pin job (and of each released-input job)
    python3 jobs/setup.py wait REQUEST --phase pin|tasks   wait for this setup batch within the current cycle
    python3 jobs/setup.py lock REQUEST                 compose the input lock from what those jobs wrote
    python3 jobs/setup.py tasks REQUEST                from the lock: a readiness operation a task, and their manifest
    python3 jobs/setup.py add REQUEST --case C --task FILE --missing TEXT --by WHO     one more task, asked mid-proof
    python3 jobs/setup.py map REQUEST --case C --plan-task NAME --task TASK --by WHO --why TEXT
                                                       a task the case's plan names is served by another task of the case
    python3 jobs/setup.py staged REQUEST --case C --task TASK --at FOLDER              where a task's steps put the archives they keep
    python3 jobs/setup.py judge REQUEST --by WHO --what TEXT --why TEXT [--supersedes N]  record a judgment call (or replace J<N>)
    python3 jobs/setup.py record REQUEST [--into FILE] the setup record, from the lock and the receipts

    python3 jobs/setup.py pin REQUEST --run --out FILE                the pin job's step
    python3 jobs/setup.py released REQUEST --case C --run --out FILE  a released-input job's step

Use `python3 jobs/pipeline.py submit --manifest FILE` for an ordinary setup. In a whole-brief setup
register both manifests with `python3 llm-dlc/tools/brief_queue.py batch submit ENTRY setup all FILE`.
Commit the jobs, then use `setup.py wait REQUEST --phase pin` or `--phase tasks`.

A **request** (`itl-setup-request/v1`) says, once, what both callers say (a queue's setup phase for a batch, a
domain agent for one case mid-proof): the `sources` (a repository and the bare mirror of it this machine keeps),
the `cases` (each with its revisions, or the pull request that names them, and the `tasks` to make ready, each
with the readiness `level` it needs), the `tools` (a JDK, a build tool's distribution), `resolveFrom` (the
repositories a resolution asks, in order, mirrors on this machine first: the one thing that decides whether
anything is asked outside), the `keys` a batch's setup retained, and under `operation` what every readiness
operation of the batch shares (its base, its view, its door).

The request's keys, each as `problems` holds it to:

    batch, created, title, askedBy     the setup's name (its jobs' batch), when it was asked for, and by whom
    folder                             where its files go: verification/setups/BATCH unless it names another folder under verification/
    sources[]                          {"name", "mirror": the bare mirror on this machine, "url": where it is cloned from, "tags": [tags to pin]}
    keys                               the folder of public keys the batch's setup retained (OpenPGP files, an `allowed_signers`)
    resolveFrom[]                      the repositories a resolution asks, in order
    tools[]                            {"id", "kind"}, and for a JDK or a tree its "path"; for a file its "url" or "wrapperOf": {"source",
                                       "revision"}, with any of "sha256"/"sha512", "checksumFile" (the publisher's checksum, kept),
                                       "checksumUrl" (explicit publisher checksum URL fetched by the pin job), "path"
                                       (the file as held), "as" (where a task finds it, in its view), "tree" (the distribution as unpacked).
                                       A "jdk-distribution" is a JDK this machine does not hold, asked for by its release: its "url", or
                                       {"vendor": "temurin", "version": "17.0.10+7"} (that release) or {"feature": 27} (the latest of that
                                       version, which the pin job asks the publisher for); pinned by the publisher's checksum
    cases[].template                   "landed-tests", or {"task": "landed-tests", ...}: the case's task comes from the task template
                                       (jobs/case_task.py), written by `expand` from the mirror, the repository's build profile
                                       (jobs/profiles/OWNER/REPO.json) and this machine's JDKs (jobs/template.py says which options a case has)
    operation                          what every readiness operation shares (base, view, door, layout, rounds, describes, reads, pinned)
    cases[]                            {"case", "source", "revisions": {side: commit} or "pullRequest", "jdk"/"tool"/"tools", "operation",
                                       "tasks": [...], "released": {...}}
    cases[].tasks[]                    {"name", "level", "steps": [{"name", "run"}], "tests" (at tests-run: {"min", "reports"}), "outputs",
                                       "tools", "timeout", "independent", "resources", "describes", "operation", "consumer": the case's own
                                       job where it is not the task's steps ({"steps", "outputs", "resources", "stopOnFailure", "expected"}),
                                       "staged": where its steps keep the archives they build, under the side's folder, when that is not
                                       the folder itself (a folder, or each archive's path by its name: `staged` writes it)}
    cases[].comparison                 the comparison of a Proof Workflow case (verification/projects/.../comparison.json): its plan is the
                                       plan.json beside it, and every task that plan names (route.setupTask, environments.ROLE.task) is a
                                       task of the case under that name (`expand` writes them), or is mapped
    cases[].serves[]                   {"planTask", "task", "by", "why"}: a task the plan names is served by another task of the case
                                       (`map` writes it); it counts where that task's receipt meets what the plan's role needs
    cases[].planPins[]                 the runtimes the case's plan pins, as `expand` read them from its `environments`: {"role", "task",
                                       "match": exact or compatible, "version", "feature", and "vendor", "treeSha256", "jdkId" where the
                                       plan gives them}, read again at every `expand`. The template is given a release pinned exactly
                                       as one of its own (beside the case's `jdkExact`, which stays the case's), so it is one of the
                                       case's tools and the task that serves the role holds it; `record` says where a pin is not met
    cases[].released                   {"candidates": [{"coordinates", "sources", "jar"}], "revision": the side matched (fix), "against": the
                                       side its changed files are taken from (parent), "files": the files to match, where the request
                                       names them itself: the evidence then says so, and says how many the revision changed}
    cases[].rebuild[]                  the case's unreleased inputs, rebuilt from their own repositories in this order: {"source": a source
                                       of the request (a Maven project), "branch": the branch its history is read on, "version": the
                                       version the case asks for, "provides": ["group:artifact", ...] it must install, "flags", "why"}.
                                       The pin job chooses each revision by one rule (jobs/template.py, REBUILD_RULE) and the lock records
                                       it; `expand` writes the task `rebuilt-inputs` (jobs/rebuild.py); the case's other tasks then read
                                       the tree its resolution kept, at their door, and every record says the input is a reconstruction
    replacements[]                     {"dead", "standIn", "evidence"}: a proposal, which a person adds
    pinNetwork, pinResources           "fetch" lets the pin job's step ask an allowed source (a mirror to clone, a publisher's checksum);
                                       the pin jobs' estimate

The **pin job** checks every input and writes what it found. A revision must be in the mirror, by its commit id.
A signature that fails to verify blocks the pin; one that is missing is recorded; one whose key is not among the
batch's keys is recorded as not checked, with the key's id, and no key is looked up anywhere. A tool distribution
is pinned by its digest: the build's own (a Gradle wrapper's `distributionSha256Sum`), the request's, the
publisher's checksum the machine kept, or the file it holds; where a wrapper names a distribution the build does
not pin, it is pinned here and handed to the task as a pinned input. A JDK or another folder is pinned by the
digest of its tree. The **lock** (`itl-input-lock/v1`) is those entries and the released inputs, and an
operation names the entries it uses (`lock`), so its receipt does.

A **released-input job** is for a pin whose build cannot be configured: it compares the git blob ids of the
case's changed files with the same files in each candidate release's sources artifact, and records the match
with its evidence. A candidate's file fetched from a repository is held to the `.sha1` beside it, as a door holds
what it stages: one with none is `unverifiable` and never read, and one that is not what it says blocks the lock
(`digest-mismatch`), as a signature that fails does. That is a released-input setup, not a build of the revision, and the record says which claims
it can support.

A request that **another assessment of the same comparison reuses** (its comparison record names the request and
the case, `setup.created: false`) is read for that assessment: the case's `comparison` is then the assessment's own,
so its plan is the plan beside it, and the routing index is the one its run was given, whatever name the same bytes
were first filed under (`for_this_assessment`). Which assessment a command is run for is the worker's own case (the
marker of its checkout), or `ITL_SETUP_COMPARISON` where the queue runs the command itself. The request on file is
never rewritten with what it was read as: a command that edits it writes the comparison it names on file, `expand`
writes nothing of the later assessment's plan into it (neither its pins nor its tasks: it says them), and `record`
writes the page it is given (`--into`) and leaves the request's own `setup-record.json` as its setup wrote it. A
later assessment's phase may not land that folder. A run that was given no routing index reads the later
assessment's own copy only where it holds the bytes the request pins.

The **setup record** (`itl-setup-record/v1`, and the section `## Setup record` of a page) has five sections,
always: what was asked; what is ready, at which level, by which receipt; what was withheld, and why; the judgment
calls, and by whom; what a domain agent may and may not rely on. `llm-dlc/tools/single_run.py notes` reads them.

Standard library only.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import datetime as dt
import hashlib
import json
import os
import re
import shlex
import contextlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import archives  # noqa: E402
import batch  # noqa: E402
import readiness  # noqa: E402
import template  # noqa: E402
import storage
from jdk import matches_release, normalize_jdk_release, parse_jdk_release

REQUEST = "itl-setup-request/v1"
PINS = "itl-input-pins/v1"
RELEASED = "itl-released-input/v1"
LOCK = "itl-input-lock/v1"
RECORD = "itl-setup-record/v1"
FOLDER = "verification/setups"                 # a batch's request, lock and record, when the request names no folder
HEADING = "## Setup record"
SECTIONS = (("asked", "What was asked"),
            ("ready", "What is ready, at which level, by which receipt"),
            ("withheld", "What was withheld, and why"),
            ("judgments", "The judgment calls, and by whom"),
            ("rely", "What a domain agent may and may not rely on"))
FILES = ("gradle-distribution", "maven-distribution", "jdk-distribution", "file")     # tools that are one file, pinned by its digest
TREES = ("jdk", "tree")                                           # tools that are a folder, pinned by its tree's digest
SHA = re.compile(r"[0-9a-f]{40}")
SAFE_FOLDER = re.compile(r"verification(/[A-Za-z0-9][A-Za-z0-9._-]*)+")
RESERVED = ("verification/results", "verification/jobs", "verification/readiness", "verification/batches", "verification/schema")
ROOT = Path(os.environ.get("VERIFY_REPO") or HERE.parent)


class Problem(Exception):
    """A request, a lock or a command that cannot be used as it is."""


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, document) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    half = path.with_name(path.name + ".partial")
    half.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
    os.replace(half, path)


# ---------------------------------------------------------------------------------------------------- the request

def load(path) -> dict:
    try:
        request = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise Problem(f"{path}: not a setup request: {e}")
    if isinstance(request, dict) and isinstance(request.get("sources"), list):
        try:
            request = {**request, "sources": [{**source, "mirror": storage.mirror_name(source)}
                       if isinstance(source, dict) and source.get("url") and "mirror" not in source else source
                       for source in request["sources"]]}
        except (ValueError, TypeError) as exc:
            raise Problem(f"invalid project source: {exc}") from exc
    request = for_this_assessment(request, path)
    wrong = problems(request)
    proposal = judgment_path(request).with_name("profile-proposal.json") if not wrong else None
    if proposal and proposal.is_file():
        profiles = json.loads(proposal.read_text())
        if not isinstance(profiles, list) or not profiles or not all(isinstance(p, dict) for p in profiles):
            wrong.append("profile-proposal.json needs a list of build profiles")
        else:
            for profile in profiles:
                wrong.extend(template.profile_problems(profile))
    if wrong:
        raise Problem(f"{path}: not a setup request:\n  " + "\n  ".join(wrong))
    return request


# A request that a later assessment of its comparison reuses, by the request's path: {case: {"filed": the comparison
# the request names, "for": the assessment's own}}. What `load` read the request as, and what is never written back.
REUSED: dict[str, dict] = {}


def invoking_comparison() -> str | None:
    """The comparison a command is run for, as a path in the checkout: `ITL_SETUP_COMPARISON` where the queue runs
    the command itself for one entry, else the case of the worker whose checkout this is (the marker a phase's start
    writes, jobs/assembly_records.py). None for a session that is neither."""
    named = os.environ.get("ITL_SETUP_COMPARISON")
    if named:
        return named if inside(named) else None
    try:
        import assembly_records
        scope = assembly_records.worker(ROOT)
    except (OSError, ValueError):
        return None
    case = scope.get("case") if isinstance(scope, dict) else None
    return f"{case}/comparison.json" if isinstance(case, str) and inside(case) else None


def for_this_assessment(request, path):
    """REQUEST as the assessment this command is run for reads it. A later assessment of a comparison reuses the
    first one's setup request (its comparison record names the request and the case, `setup.created: false`), and
    the request's case names the first assessment's comparison, which a later assessment's narrowed checkout does not
    hold (llm-dlc/tools/worker_view.py) and whose plan is not the later assessment's. Where the invoking comparison
    names this request and one of its cases, that case's `comparison` is the invoking one: its plan is the plan in
    force, and `problems` holds it to the same pull request and revisions as any comparison. Jackson Core #1825's
    third assessment could not run `check`, `record` or `judge` on 2026-12-06 for want of this."""
    own = invoking_comparison()
    if not own or not isinstance(request, dict) or not isinstance(request.get("cases"), list):
        return request
    try:
        named = json.loads((ROOT / own).read_text()).get("setup")
    except (OSError, ValueError, AttributeError):
        return request
    if not isinstance(named, dict) or named.get("request") != rel(path):
        return request
    cases, read_as = [], {}
    for case in request["cases"]:
        if (isinstance(case, dict) and case.get("case") == named.get("case") and case.get("comparison") != own
                and (case.get("comparison") or named.get("created") is False)):
            read_as[case["case"]] = {"filed": case.get("comparison"), "for": own}
            case = {**case, "comparison": own}
        cases.append(case)
    if not read_as:
        return request
    REUSED[rel(path)] = read_as
    return {**request, "cases": cases}


def reused(request: dict, path=None) -> dict:
    """The cases of REQUEST that were read for another assessment than the one the request names: {case: {"filed",
    "for"}}, empty for a request read as it is filed."""
    found = {}
    for where, cases in REUSED.items():
        if path is not None and where != rel(path):
            continue
        for case in request.get("cases") or []:
            if isinstance(case, dict) and case.get("case") in cases and case.get("comparison") == cases[case["case"]]["for"]:
                found[case["case"]] = cases[case["case"]]
    return found


def as_filed(request: dict, path) -> dict:
    """REQUEST as it is written to PATH: each case that was read for another assessment names the comparison the
    request on file names. A command that edits a reused request changes what it was asked to, and nothing else."""
    was = reused(request, path)
    if not was:
        return request
    cases = []
    for case in request["cases"]:
        if isinstance(case, dict) and case.get("case") in was:
            case = dict(case)
            if filed := was[case["case"]]["filed"]:
                case["comparison"] = filed
            else:
                case.pop("comparison", None)
        cases.append(case)
    return {**request, "cases":cases}


def problems(request) -> list[str]:
    if not isinstance(request, dict) or request.get("schema") != REQUEST:
        return [f"schema is not {REQUEST!r}"]
    found = []
    if not isinstance(request.get("batch"), str) or not batch.NAME.match(request["batch"]) or len(request["batch"]) > 50:
        found.append("`batch` names the setup: lower-case letters, digits and hyphens, 50 at most")
    try:
        if dt.datetime.fromisoformat(str(request.get("created")).replace("Z", "+00:00")).tzinfo is None:
            raise ValueError
    except ValueError:
        found.append("`created` is when the setup was asked for, with its zone (2026-11-28T19:00:00+00:00): its jobs' ids come from it")
    folder = request.get("folder", "")
    if not isinstance(folder, str) or (folder and not (SAFE_FOLDER.fullmatch(folder.rstrip("/")) and not folder.startswith(RESERVED))):
        found.append("`folder` is a folder of the setup's own under verification/ (letters, digits, dots, hyphens; default verification/setups/BATCH), "
                     "and none of the pipeline's (" + ", ".join(RESERVED) + ")")
    references = request.get("reuseReceipts", [])
    if not isinstance(references, list) or not all(isinstance(r,dict) and all(isinstance(r.get(k),str) and r[k]
            for k in ("case","task","role","repo","jdk","commit","toolDigest","key","sha256")) and SHA.fullmatch(r["commit"])
            and all(hexadecimal(r[k],"sha256") for k in ("toolDigest","key","sha256")) for r in references):
        found.append("reuseReceipts needs case, task, role, repo, commit, jdk, toolDigest, receipt key and sha256")
    elif len({(r["case"], r["task"]) for r in references}) != len(references):
        found.append("reuseReceipts can name each case and task only once")
    sources = request.get("sources")
    names = [s.get("name") for s in sources] if isinstance(sources, list) and all(isinstance(s, dict) for s in sources) else None
    if not names or not all(isinstance(n, str) and re.fullmatch(r"[A-Za-z0-9._-]+", n) for n in names) or len(set(names)) != len(names):
        found.append("`sources` lists each repository once: {\"name\", \"mirror\": the bare mirror this machine keeps, \"url\": where it is cloned from}")
        names = []
    for source in sources if names else []:
        if not isinstance(source.get("mirror"), str) or not source["mirror"].startswith(("/", "~/")):
            found.append(f"source {source['name']}: `mirror` is a whole path on the runner (~/.cache/in-the-loop/git-mirrors/NAME.git)")
        if source.get("url") is not None and not (isinstance(source["url"], str) and re.match(r"(https?://|ssh://|file://|/|~/)", source["url"])):
            found.append(f"source {source['name']}: `url` is where the repository is cloned from: https://, ssh:// or file://, or a whole path on this machine")
        if not (isinstance(source.get("tags", []), list) and all(isinstance(t, str) and t for t in source.get("tags", []))):
            found.append(f"source {source['name']}: `tags` lists the tags to pin, by name")
    resolve_from = request.get("resolveFrom", [])
    if not isinstance(resolve_from, list) or not all(isinstance(u, str) and re.match(r"(https?|file)://", u) for u in resolve_from):
        found.append("`resolveFrom` lists the repositories a resolution asks, in order, each a URL (file://, http:// or https://)")
    tools = request.get("tools", [])
    ids = []
    for tool in tools if isinstance(tools, list) else [None]:
        if not isinstance(tool, dict) or not isinstance(tool.get("id"), str) or tool.get("kind") not in FILES + TREES:
            found.append(f"a tool is {{\"id\", \"kind\": one of {', '.join(FILES + TREES)}, ...}}: {json.dumps(tool)[:100]}")
            continue
        ids.append(tool["id"])
        if tool["kind"] in TREES and not str(tool.get("path") or "").startswith(("/", "~/")):
            found.append(f"tool {tool['id']}: a {tool['kind']} is a folder on the runner, named by `path`")
        named = tool["kind"] == "jdk-distribution" and tool.get("vendor") == "temurin" and \
            (re.fullmatch(r"(?:\d+(?:\.\d+)*\+\d+|1\.8\.0_\d+(?:-b\d+)?)", normalize_jdk_release(tool.get("version")))
             or (not tool.get("version") and type(tool.get("feature")) is int))
        if tool["kind"] in FILES and not (tool.get("url") or tool.get("wrapperOf") or named):
            found.append(f"tool {tool['id']}: a {tool['kind']} has a `url`, or is the distribution of the wrapper of a revision (`wrapperOf`)"
                         + ("; a JDK may be named by its release instead: {\"vendor\": \"temurin\", \"version\": \"17.0.10+7\"} or {\"feature\": 27}"
                            if tool["kind"] == "jdk-distribution" else ""))
        of = tool.get("wrapperOf")
        if of is not None and not (isinstance(of, dict) and of.get("source") in names and isinstance(of.get("revision"), str) and SHA.fullmatch(of["revision"])):
            found.append(f"tool {tool['id']}: `wrapperOf` is {{\"source\": one of the request's sources, \"revision\": a full commit id}}")
        if isinstance(of, dict) and "base" in of and not inside(of["base"]):
            found.append(f"tool {tool['id']}: the wrapper base must be a relative folder within the revision")
        for kind, length in (("sha256", 64), ("sha512", 128)):
            if tool.get(kind) is not None and not (isinstance(tool[kind], str) and re.fullmatch(rf"[0-9a-fA-F]{{{length}}}", tool[kind])):
                found.append(f"tool {tool['id']}: `{kind}` is {length} hexadecimal digits")
        for key in ("checksumFile", "path", "tree"):
            if tool.get(key) is not None and not (isinstance(tool[key], str) and tool[key].startswith(("/", "~/"))):
                found.append(f"tool {tool['id']}: `{key}` is a whole path on the runner")
        if tool.get("url") is not None and not (isinstance(tool["url"], str) and re.match(r"(https?|file)://", tool["url"])):
            found.append(f"tool {tool['id']}: `url` is where the file is published (https://, http:// or file://)")
        if tool.get("checksumUrl") is not None and not (isinstance(tool["checksumUrl"], str) and re.match(r"(https?|file)://", tool["checksumUrl"])):
            found.append(f"tool {tool['id']}: `checksumUrl` is where the publisher's checksum is published (https://, http:// or file://)")
        if tool.get("as") is not None and (not isinstance(tool["as"], str) or tool["as"].startswith("/") or ".." in tool["as"].split("/")):
            found.append(f"tool {tool['id']}: `as` is where a task finds the file, relative to its view")
    if len(set(ids)) != len(ids):
        found.append("two tools have one id")
    cases = request.get("cases")
    if not isinstance(cases, list) or not cases:
        return found + ["`cases` lists at least one case"]
    seen = set()
    for case in cases:
        name = case.get("case") if isinstance(case, dict) else None
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", name) or name in seen:
            found.append(f"a case has a `case` of its own (letters, digits, dots, hyphens): {json.dumps(case)[:80]}")
            continue
        seen.add(name)
        if case.get("source") not in names:
            found.append(f"case {name}: `source` is one of the request's sources ({', '.join(names) or 'none'})")
        else:
            # A pull request names its revisions by the refs of its own repository: one of another repository has a
            # number that this mirror gives to something else.
            link, url = str(case.get("pullRequest") or ""), str(next(s for s in sources if s["name"] == case["source"]).get("url") or "")
            ours = re.sub(r"\.git$", "", url.rstrip("/")).lower()
            if "/pull/" in link and re.match(r"https?://", url) and link.split("/pull/")[0].rstrip("/").lower() != ours:
                found.append(f"case {name}: its pull request is {link}, and its source is {url}: another repository's")
        revisions = case.get("revisions")
        if (comparison := case.get("comparison")) and (not (members := reused(request)) or name in members):
            if not isinstance(comparison, str) or not inside(comparison) or not comparison.startswith("verification/projects/"):
                found.append(f"case {name}: comparison must name a project comparison in this checkout")
            else:
                try:
                    pair = json.loads((ROOT / comparison).read_text())
                    if (pair["schema"] != "project-pr-comparison/v1" or pair["url"] != case.get("pullRequest")
                            or revisions != {"parent": pair["before"], "fix": pair["after"]}):
                        found.append(f"case {name}: setup revisions or URL differ from {comparison}")
                except (OSError, ValueError, KeyError, TypeError):
                    found.append(f"case {name}: missing or invalid immutable comparison {comparison}")
        refs = case.get("refs")
        if refs is not None:
            if (revisions or not isinstance(refs, dict) or not refs or not all(
                    isinstance(ref, dict) and ((set(ref) == {"tag"} and valid_ref(ref["tag"])) or
                    (set(ref) == {"branch", "at"} and valid_ref(ref["branch"]) and zoned(ref["at"]))) for ref in refs.values())):
                found.append(f"case {name}: refs must name a tag or a branch and a zoned cutoff for each side, without revisions")
        if revisions is None and not refs and not case.get("pullRequest"):
            found.append(f"case {name}: its `revisions` (each a full commit id), or the `pullRequest` that names them")
        elif revisions is not None and not (isinstance(revisions, dict) and revisions and all(isinstance(v, str) and SHA.fullmatch(v) for v in revisions.values())):
            found.append(f"case {name}: `revisions` gives each side its full commit id ({{\"fix\": ..., \"parent\": ...}})")
        for tool in tools_of(case, {}):
            if tool not in ids:
                found.append(f"case {name}: it names the tool {tool!r}, which the request does not have")
        tasks, task_names = case.get("tasks", []), set()
        for task in tasks if isinstance(tasks, list) else [None]:
            task_name = task.get("name") if isinstance(task, dict) else None
            if not isinstance(task_name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", task_name) or task_name in task_names:
                found.append(f"case {name}: a task has a `name` of its own (lower-case letters, digits, hyphens): {json.dumps(task)[:80]}")
                continue
            task_names.add(task_name)
            if task.get("level") not in readiness.LEVELS:
                found.append(f"case {name}, task {task_name}: `level` is one of {', '.join(readiness.LEVELS)}")
            if not isinstance(task.get("steps"), list) or not task["steps"] or not all(isinstance(s, dict) and isinstance(s.get("run"), str) and s["run"].strip()
                                                                                        for s in task["steps"]):
                found.append(f"case {name}, task {task_name}: `steps` are the task itself, each with what it runs")
            tests = task.get("tests")
            if task.get("level") == "tests-run" and not (isinstance(tests, dict) and type(tests.get("min")) is int and tests["min"] >= 1):
                found.append(f"case {name}, task {task_name}: at the level tests-run a task says how its tests are counted "
                             "(`tests`: {\"min\": how many must have run, 1 at least, \"reports\": where their JUnit reports are})")
            outputs = task.get("outputs", [])
            if not isinstance(outputs, list) or not all(inside(o["path"] if isinstance(o, dict) else o) for o in outputs):
                found.append(f"case {name}, task {task_name}: `outputs` are files the task writes, each a path inside its output folder")
            staged = task.get("staged")
            if staged is not None and not (inside(staged) or (isinstance(staged, dict) and staged and all(inside(k) and inside(v) for k, v in staged.items()))):
                found.append(f"case {name}, task {task_name}: `staged` is where its steps put the archives they keep, under the side's folder: "
                             "a folder (\"main\"), or each archive's own path by its name")
        serves = case.get("serves", [])
        if not isinstance(serves, list) or not all(isinstance(m, dict) and isinstance(m.get("planTask"), str) and m["planTask"] and m.get("task") in task_names
                                                   and m["planTask"] != m["task"] and m.get("by") and m.get("why") for m in serves) \
                or len({m.get("planTask") for m in serves if isinstance(m, dict)}) != len(serves):
            found.append(f"case {name}: `serves` maps a task the plan names to the task of this case that serves it, each once: "
                         "{\"planTask\", \"task\": one of the case's tasks, \"by\", \"why\"} (`setup.py map` writes it)")
        released = case.get("released")
        if released is not None and not (isinstance(released, dict) and isinstance(released.get("candidates"), list) and released["candidates"]
                                         and all(isinstance(c, dict) and c.get("coordinates") and c.get("sources") and c.get("jar") for c in released["candidates"])):
            found.append(f"case {name}: `released` names the candidate releases, each {{\"coordinates\", \"sources\": its sources artifact (or the sources "
                         "artifacts of the release's modules), \"jar\": the JAR a task would use, or the JARs}}")
        elif released is not None and not (isinstance(released.get("files", []), list) and all(inside(f) for f in released.get("files", []))):
            found.append(f"case {name}: `released.files` names files of the repository, each by its path in it")
        rebuild = case.get("rebuild")
        if rebuild is not None:
            fits = isinstance(rebuild, list) and rebuild and all(
                isinstance(r, dict) and r.get("source") in names and r.get("source") != case.get("source") and isinstance(r.get("branch"), str)
                and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", r["branch"]) and isinstance(r.get("version"), str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", r["version"])
                and isinstance(r.get("why"), str) and r["why"].strip() and set(r) <= {"source", "branch", "version", "provides", "flags", "why", "tool", "base", "keepMavenPlugins"}
                and r.get("tool","maven") in ("maven","gradle") and ("base" not in r or inside(r["base"]))
                and all(isinstance(v, list) and all(isinstance(x, str) for x in v) for k, v in r.items() if k in ("provides", "flags", "keepMavenPlugins")) for r in rebuild)
            if not fits or len({r.get("source") for r in rebuild if isinstance(r, dict)}) != len(rebuild):
                found.append(f"case {name}: `rebuild` lists the unreleased inputs to rebuild, in order, each once: {{\"source\": another source of the request, "
                             "\"branch\": the branch its history is read on, \"version\": the version the case asks for, \"why\", and optionally "
                             "\"provides\": [\"group:artifact\"], \"flags\"}")
            elif not (isinstance(revisions, dict) and revisions.get("fix")):
                found.append(f"case {name}: a rebuild's revision is chosen at the commit time of the case's `fix`, which it does not name")
    for proposal in request.get("replacements") or []:
        if not (isinstance(proposal, dict) and proposal.get("dead") and proposal.get("standIn") and proposal.get("evidence")):
            found.append("a proposed replacement is {\"dead\": the repository that is gone, \"standIn\", \"evidence\"}: a person adds it, with `pipeline.py sources replace`")
    return found


def valid_ref(value):
    return (isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_][\w./+-]*", value)
            and ".." not in value and all(p and not p.startswith(".") and not p.endswith((".lock",".")) for p in value.split("/")))


def zoned(value):
    try:
        return dt.datetime.fromisoformat(value).tzinfo is not None
    except (TypeError, ValueError):
        return False


def inside(path) -> bool:
    """Whether a path a request names stays inside the folder it is relative to."""
    return isinstance(path, str) and bool(path) and not path.startswith(("/", "~")) and not any(part in ("", ".", "..") for part in path.rstrip("/").split("/"))


def one_line(text) -> str:
    """Free text as one line of a record: a line of its own that began with `#` would be read as a heading of the page."""
    return " ".join(str(text).split())


def folder_of(request: dict) -> str:
    return (request.get("folder") or f"{FOLDER}/{request['batch']}").rstrip("/")


def tools_of(case: dict, task: dict) -> list[str]:
    named = [case.get("jdk"), case.get("tool"), *(case.get("tools") or []), *(task.get("tools") or [])]
    return list(dict.fromkeys(t for t in named if isinstance(t, str)))


def source_of(request: dict, name: str) -> dict:
    return next(s for s in request["sources"] if s["name"] == name)


def pull_number(link) -> str | None:
    m = re.search(r"/pull/(\d+)", str(link or ""))
    return m.group(1) if m else None


# ------------------------------------------------------------------------------------------------------ signatures

def dearmor(text: str) -> bytes | None:
    """The bytes of an ASCII-armoured OpenPGP block, or None when the text is not one."""
    m = re.search(r"-----BEGIN PGP [A-Z ]+-----\r?\n(.*?)-----END PGP [A-Z ]+-----", text, re.S)
    if not m:
        return None
    body = m.group(1).split("\n\n", 1)[-1] if "\n\n" in m.group(1) or "\r\n\r\n" in m.group(1) else m.group(1)
    body = body.replace("\r", "")
    lines = [line for line in body.split("\n") if line and not line.startswith("=") and ":" not in line]
    try:
        return base64.b64decode("".join(lines), validate=True)
    except (binascii.Error, ValueError):
        return None


def keyring(keys: Path | None, scratch: Path) -> Path | None:
    """One keyring file of every OpenPGP public key the batch's setup retained (`*.gpg`, `*.asc`, `*.pgp`, `*.key`
    in its keys folder), for gpgv: a verifier that reads a keyring and nothing else, starts no agent and asks no
    key server."""
    if keys is None or not keys.is_dir():
        return None
    data = b""
    for path in sorted(keys.iterdir()):
        if path.suffix in (".gpg", ".asc", ".pgp", ".key") and path.is_file():
            raw = path.read_bytes()
            data += (dearmor(raw.decode("utf-8", "replace")) or b"") if raw.lstrip().startswith(b"-----BEGIN PGP") else raw
    if not data:
        return None
    ring = scratch / "keys.gpg"
    ring.write_bytes(data)
    return ring


def verify(payload: bytes, signature: bytes, keys: Path | None, scratch: Path, namespace: str = "git") -> dict:
    """Whether a detached signature is good, by the keys the batch's setup retained and no others. One of four
    states: `verified`; `failed` (the signature is not this content's, or is there and cannot be read as one: either
    blocks a pin); `not-checked` (its key is not among the keys, or the machine has no verifier: recorded with the
    key's id, and nothing is looked up); and, by the caller, `missing`."""
    scratch.mkdir(parents=True, exist_ok=True)
    sig, data = scratch / "signature", scratch / "payload"
    sig.write_bytes(signature)
    data.write_bytes(payload)
    if b"-----BEGIN SSH SIGNATURE-----" in signature:
        tool = shutil.which("ssh-keygen")
        allowed = keys / "allowed_signers" if keys is not None else None
        if not tool:
            return {"state": "not-checked", "kind": "ssh", "why": "ssh-keygen is not on this machine"}
        own = subprocess.run([tool, "-Y", "check-novalidate", "-n", namespace, "-s", str(sig)], input=payload, capture_output=True)
        if own.returncode != 0:
            return {"state": "failed", "kind": "ssh", "why": "the signature is not this content's by its own key: " + own.stderr.decode(errors="replace").strip()[:200]}
        key = re.search(r"(SHA256:\S+)", own.stdout.decode(errors="replace") + own.stderr.decode(errors="replace"))
        said = {"kind": "ssh", **({"key": key.group(1)} if key else {})}
        if allowed is None or not allowed.is_file():
            return {"state": "not-checked", **said, "why": "the batch keeps no allowed_signers file: the signature is good by its own key, and whose key that is was not checked"}
        who = subprocess.run([tool, "-Y", "find-principals", "-s", str(sig), "-f", str(allowed)], capture_output=True, text=True)
        principal = who.stdout.strip().splitlines()[0] if who.returncode == 0 and who.stdout.strip() else None
        if principal is None:
            return {"state": "not-checked", **said, "why": "its key is not among the batch's allowed signers"}
        good = subprocess.run([tool, "-Y", "verify", "-f", str(allowed), "-I", principal, "-n", namespace, "-s", str(sig)], input=payload, capture_output=True)
        if good.returncode != 0:
            return {"state": "failed", **said, "signer": principal, "why": good.stderr.decode(errors="replace").strip()[:200]}
        return {"state": "verified", **said, "signer": principal, "by": f"ssh-keygen -Y verify with {allowed.name} of the batch's keys"}
    tool, ring = shutil.which("gpgv"), keyring(keys, scratch)
    if not tool:
        return {"state": "not-checked", "kind": "openpgp", "why": "gpgv is not on this machine"}
    if ring is None:
        ring = scratch / "keys.gpg"
        ring.write_bytes(b"")
    home = scratch / "gnupg"
    home.mkdir(mode=0o700, exist_ok=True)
    ran = subprocess.run([tool, "--homedir", str(home), "--keyring", str(ring), "--status-fd", "1", str(sig), str(data)], capture_output=True)
    status = [line.split()[1:] for line in ran.stdout.decode(errors="replace").splitlines() if line.startswith("[GNUPG:] ")]
    first = lambda name: next((s for s in status if s and s[0] == name), None)           # noqa: E731
    key = next((s[1] for s in status if s and s[0] in ("GOODSIG", "BADSIG", "ERRSIG", "NO_PUBKEY", "EXPKEYSIG", "REVKEYSIG", "EXPSIG") and len(s) > 1), None)
    said = {"kind": "openpgp", **({"key": key} if key else {})}
    if first("BADSIG"):
        return {"state": "failed", **said, "why": "the signature is not this content's (BADSIG)"}
    if first("GOODSIG") and ran.returncode == 0:
        valid = first("VALIDSIG")
        return {"state": "verified", **said, **({"fingerprint": valid[1]} if valid and len(valid) > 1 else {}),
                "signer": " ".join(first("GOODSIG")[2:]), "by": "gpgv with the batch's keys"}
    for name, why in (("EXPKEYSIG", "its key has expired"), ("REVKEYSIG", "its key was revoked"), ("EXPSIG", "the signature has expired")):
        if first(name):
            return {"state": "not-checked", **said, "why": f"the signature is this content's and {why}: whether it counts is a person's to say"}
    if first("NO_PUBKEY"):
        return {"state": "not-checked", **said, "why": "its key is not among the batch's keys, and no key is looked up outside"}
    # There is a signature, and nothing can be said for it: not one a key is missing for, but one the verifier could not
    # read or check at all (not OpenPGP, cut short, an algorithm it does not have). That is a signature that fails to verify.
    return {"state": "failed", **said, "why": "it is there and could not be verified: gpgv gave no verdict (" +
            (ran.stderr.decode(errors="replace").strip()[:200] or "it said nothing") + ")"}


def signed_object(raw: bytes, kind: str) -> tuple[bytes, bytes | None]:
    """A commit's or a tag's content as it was signed, and its signature (None when it has none). A commit keeps
    its signature in a `gpgsig` header, whose lines after the first begin with a space; a tag ends with it."""
    if kind == "tag":
        for marker in (b"-----BEGIN PGP SIGNATURE-----", b"-----BEGIN SSH SIGNATURE-----"):
            at = raw.find(marker)
            if at >= 0:
                return raw[:at], raw[at:]
        return raw, None
    head, _, body = raw.partition(b"\n\n")
    kept, signature, inside = [], [], False
    for line in head.split(b"\n"):
        if line.startswith(b"gpgsig "):
            inside = True
            signature.append(line[len(b"gpgsig "):])
        elif inside and line.startswith(b" "):
            signature.append(line[1:])
        else:
            inside = False
            kept.append(line)
    if not signature:
        return raw, None
    return b"\n".join(kept) + b"\n\n" + body, b"\n".join(signature) + b"\n"


# ------------------------------------------------------------------------------------------------------- the pin job

def git(mirror: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(mirror), *args], capture_output=True, check=check)


def machine_sources() -> tuple[list, list]:
    """What this machine's runner may fetch from (its settings and a person's grants), and what counts as the
    machine itself. A pin job's online path asks under the same rule. Read from the settings, never from a variable
    of the step's environment: whoever starts the step could have set that."""
    import pipeline          # the runner's own reading of its settings
    runner = pipeline.load_config()["runner"]
    return list(runner["fetch_allow"]), list(runner["fetch_local"])


def in_a_job(what: str) -> None:
    """A `--run` form is a job's step: the runner says which job it is. A session that runs one would be doing the
    setup's work inline (cloning, fetching, matching), which is what the tool is there to end."""
    if not os.environ.get("VERIFY_JOB_ID"):
        raise Problem(f"{what} --run is the step of a job, and this is not one (the runner names the job in VERIFY_JOB_ID): write the manifest "
                      "(`setup.py pin REQUEST`) and submit it")


def is_shallow(mirror: Path) -> bool:
    """Whether `mirror` is a shallow Git repository missing history beyond its shallow boundary."""
    if not (mirror / "HEAD").is_file():
        return False
    asked = git(mirror, "rev-parse", "--is-shallow-repository", check=False)
    return asked.returncode == 0 and asked.stdout.decode(errors="replace").strip() == "true"


def obtain(source: dict, commits: list[str], problems_: list[str], allow, local) -> dict:
    """Serialize initialization/fetch of one mutable mirror. A complete mirror can be read without a write."""
    if source["mirror"].startswith(storage.VIRTUAL):
        router = storage.configured()
        if not router:
            raise Problem("canonical mirror needs the configured data root")
        with router.project_writer(storage.project_id(source["url"]), "pin"):
            return _obtain(source, commits, problems_, allow, local)
    mirror = storage.host_path(source["mirror"])
    if (mirror / "HEAD").is_file() and not is_shallow(mirror) and all(git(mirror, "cat-file", "-e", f"{c}^{{tree}}", check=False).returncode == 0 for c in commits):
        return _obtain(source, commits, problems_, allow, local)
    import fcntl
    mirror.parent.mkdir(parents=True, exist_ok=True)
    with (mirror.parent / ("." + mirror.name + ".pin.lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _obtain(source, commits, problems_, allow, local)


def _obtain(source: dict, commits: list[str], problems_: list[str], allow, local) -> dict:
    """The bare mirror of one source, holding every commit asked for. The machine's own mirror is taken as it is.
    The online path is for a mirror the machine does not have yet, or one that lacks a commit: `git clone --mirror`
    once, or a fetch of the commit, from the source's `url`, which is an outside source like any other: one this
    machine allows, or, under the rule's "warn" (the default since 2026-11-29), an https one outside the list, which
    is cloned, named in the entry's `unlisted` and in the pins' `warnings`, and proposed for the list (a repository
    on its loopback or a folder needs no permission)."""
    mirror = storage.host_path(source["mirror"])
    entry = {"id": f"source:{source['name']}", "kind": "git-mirror", "name": source["name"], "mirror": source["mirror"],
             **({"url": source["url"]} if source.get("url") else {}), "how": "held"}

    def allowed() -> bool:
        if not source.get("url"):
            problems_.append(f"source {source['name']}: the mirror {source['mirror']} lacks what is asked for, and the request names no `url` to take it from")
            return False
        url = source["url"] if "://" in source["url"] else Path(source["url"]).expanduser().resolve().as_uri()
        try:
            if readiness.authorise(url, allow, local=local) == "unlisted":
                entry["unlisted"] = {"folder": readiness.folder_of(url), "first": url}
        except readiness.Withheld as e:
            entry["asked"] = source["url"]
            problems_.append(f"source {source['name']}: {source['url']} is not a source this machine may fetch from ({e.outcome}): "
                             "allowing one is the user's (`python3 jobs/pipeline.py sources allow URL`)")
            return False
        return True

    quiet = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    # The address was authorised, and git asks that address alone: a host that answers with a redirect would
    # otherwise be followed to one nobody allowed.
    alone = ["-c", "http.followRedirects=false"]
    if not (mirror / "HEAD").is_file():
        if not allowed():
            return entry
        mirror.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=mirror.parent, prefix=".pin-") as tmp:
            prepared = Path(tmp) / "mirror"
            ran = subprocess.run(["git", *alone, "clone", "--quiet", "--mirror", source["url"], str(prepared)], capture_output=True, env=quiet)
            if ran.returncode == 0:
                prepared.rename(mirror)
        if ran.returncode != 0:
            problems_.append(f"source {source['name']}: git clone --mirror {source['url']} failed: {ran.stderr.decode(errors='replace').strip()[:300]}")
            return entry
        entry["how"] = "cloned"
    lacking = [c for c in commits if git(mirror, "cat-file", "-e", f"{c}^{{commit}}", check=False).returncode != 0]
    shallow = is_shallow(mirror)
    if shallow and source.get("url") and allowed():
        ran = subprocess.run(["git", *alone, "-C", str(mirror), "fetch", "--quiet", "--unshallow", source["url"]], capture_output=True, env=quiet)
        if ran.returncode == 0 and not is_shallow(mirror):
            shallow = False
            entry["how"] = "unshallowed" if entry["how"] == "held" else entry["how"]
            lacking = [c for c in commits if git(mirror, "cat-file", "-e", f"{c}^{{commit}}", check=False).returncode != 0]
    if lacking and allowed():
        ran = subprocess.run(["git", *alone, "-C", str(mirror), "fetch", "--quiet", source["url"], *lacking], capture_output=True, env=quiet)
        entry["how"] = "fetched" if ran.returncode == 0 and entry["how"] == "held" else entry["how"]
        lacking = [c for c in commits if git(mirror, "cat-file", "-e", f"{c}^{{commit}}", check=False).returncode != 0]
    if shallow:
        entry["shallow"] = True
        if lacking:
            problems_.append(f"source {source['name']}: the mirror {source['mirror']} is a shallow clone and lacks {len(lacking)} requested commit(s) past its shallow boundary")
    return entry


def wrapper_of(mirror: Path, commit: str, tool="gradle", base="") -> dict | None:
    path = (base + "/" if base else "") + template.WRAPPER_PATHS[tool]
    shown = git(mirror, "show", f"{commit}:{path}", check=False)
    return template.wrapper_properties(shown.stdout.decode(errors="replace")) if shown.returncode == 0 else None


def unpacked_digest(archive: Path, scratch: Path) -> tuple[str | None, str]:
    """The digest of a distribution's tree as its archive unpacks (`readiness.read_digest` of its one top-level
    folder, or of everything where it has none), or None with why it cannot be said: an archive that holds links
    is not unpacked here, since a link's target is the reader's to follow and not this tool's."""
    out = scratch / "unpacked"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    try:
        if zipfile.is_zipfile(archive):
            with zipfile.ZipFile(archive) as z:
                if any((info.external_attr >> 16) & 0o170000 == 0o120000 for info in z.infolist()):
                    return None, "the archive holds links"
                z.extractall(out)
        elif tarfile.is_tarfile(archive):
            with tarfile.open(archive) as t:
                if any(member.issym() or member.islnk() for member in t.getmembers()):
                    return None, "the archive holds links"
                t.extractall(out, filter="data")
        else:
            return None, "the file is not an archive this tool unpacks (zip, tar)"
    except (OSError, zipfile.BadZipFile, tarfile.TarError) as e:
        return None, f"the archive could not be unpacked: {type(e).__name__}: {e}"[:200]
    top = [child for child in out.iterdir()]
    root = top[0] if len(top) == 1 and top[0].is_dir() else out
    return readiness.read_digest(root)[0], "unpacked"


def hexadecimal(text: str, kind: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-f]{%d}" % (128 if kind == "sha512" else 64), text))


# Where Eclipse Temurin's JDKs are published, and where its publisher says which release is the latest of a version:
# the same repository's "latest release", which sends the request on to the release's own page, named by its tag
# (.../releases/tag/jdk-26.0.1%2B8). The publisher's API (api.adoptium.net/v3/assets/latest/...) says the same as
# data, and refused this fetcher with HTTP 403 when the first setup asked it (2026-12-03); the releases are at a
# source the machine already allows, so nothing more is asked of anyone.
TEMURIN = "https://github.com/adoptium/temurin{feature}-binaries/releases/download/jdk-{quoted}/OpenJDK{feature}U-jdk_x64_linux_hotspot_{flat}.tar.gz"
TEMURIN_LATEST = "https://github.com/adoptium/temurin{feature}-binaries/releases/latest"
# A JDK 8 is named otherwise, by its release file (1.8.0_512-b07) and by its publisher (8u512-b07, jdk8u512-b07).
TEMURIN_8 = "https://github.com/adoptium/temurin8-binaries/releases/download/jdk8u{update}-b{build}/OpenJDK8U-jdk_x64_linux_hotspot_8u{update}b{build}.tar.gz"


def jdk_release(tool: dict, scratch: Path, allow) -> dict:
    """Which file a `jdk-distribution` is: the address of the release a tool names, and who says so. A release named
    exactly (`version`: 17.0.10+7) has its address by Adoptium's own naming, and its checksum is asked for beside
    it. One named by its feature version alone (`feature`: 27, what a build's toolchain names) is the latest release
    of that version: the one the publisher's repository of that version sends a request for its latest release on
    to, named by its tag, and then pinned like one named exactly. A tool may name an index instead that answers with
    the file's address and its checksum as data (`latest`, with {feature}; Adoptium's API has that form). Linux on
    x86-64, which is what the runners are.

    Until 2026-12-03 no setup fetched a JDK: one offered Temurin 25 as the 27 Guava's build selects, one withheld two
    Caffeine cases for want of a 26, and one ran Guava #8921 on 17.0.21+9 where its claims name 17.0.10+7, which a
    domain agent then fetched by this very path (VF-097 item 13)."""
    from urllib.parse import quote
    out = {"vendor": tool.get("vendor") or "temurin", "platform": "linux-x64"}
    if tool.get("url"):
        return {**out, "url": tool["url"], **{k: tool[k] for k in ("version", "feature") if tool.get(k)}}
    if tool.get("version"):
        # A release as its `release` file states it may end in `-LTS` (21.0.13+9-LTS, what a plan pins and the gate
        # compares). The publisher names the same release without it, in its tag and in its file.
        version = normalize_jdk_release(tool["version"])
        if update := re.fullmatch(r"1\.8\.0_(\d+)", version):
            # An update without a build number must never silently select a different update.
            prefix = f"jdk8u{update[1]}-b"
            index = f"https://api.github.com/repos/adoptium/temurin8-binaries/git/matching-refs/tags/{prefix}"
            tags = scratch / "jdk8-tags.json"
            try:
                readiness.download(index, tags, allow)
                builds = [int(m[1]) for row in json.loads(tags.read_bytes())
                          if (m := re.fullmatch(f"refs/tags/{prefix}([0-9]+)", row["ref"]))]
                version += f"-b{max(builds):02d}"
            except (readiness.Withheld, OSError, KeyError, TypeError, ValueError) as exc:
                return {"problem": f"cannot resolve JDK 8 update {update[1]} at {index}. Specify its -bNN build ({exc})", "feature": 8}
        if eight := re.fullmatch(r"(?:1\.8\.0_|8u)(\d+)-b(\d+)", version):
            return {**out, "version": f"1.8.0_{eight.group(1)}-b{eight.group(2)}", "feature": 8,
                    "url": TEMURIN_8.format(update=eight.group(1), build=eight.group(2)), "resolvedBy": "the publisher's naming of its releases"}
        feature = parse_jdk_release(version)
        if not feature:
            return {"problem": f"invalid JDK release {version}"}
        return {**out, "version": version, "feature": feature,
                "url": TEMURIN.format(feature=feature, quoted=quote(version, safe=""), flat=version.replace("+", "_")), "resolvedBy": "the publisher's naming of its releases"}
    if not tool.get("latest"):
        asked, ends = TEMURIN_LATEST.format(feature=tool["feature"]), []
        try:
            readiness.download(asked, scratch / "jdk-latest.page", allow, ends=ends)
        except readiness.Withheld as e:
            return {"problem": f"the latest release of JDK {tool['feature']} could not be asked for at {readiness.shown(asked)} ({e.outcome}: {str(e.why)[:200]})"}
        from urllib.parse import unquote
        tag = unquote(ends[0].split("?")[0].rstrip("/").rsplit("/", 1)[-1]) if ends and "/releases/tag/" in ends[0] else ""
        version = re.sub(r"^jdk-?", "", tag)
        named = re.match(r"8u|\d+", version)
        if not tag.startswith("jdk") or not named or int(named.group(0).rstrip("u")) != int(tool["feature"]) or re.search(r"ea|beta|rc", version, re.I):
            return {"problem": f"{readiness.shown(asked)} names no release of JDK {tool['feature']}" + (f": it led to {readiness.shown(ends[0])}" if ends else "")}
        return {**jdk_release({**tool, "version": version}, scratch, allow),
                "resolvedBy": f"the publisher's latest release of JDK {tool['feature']} ({tag}), which {readiness.shown(asked)} led to"}
    asked = tool["latest"].format(feature=tool["feature"])
    try:
        readiness.download(asked, scratch / "jdk-latest.json", allow)
        row = json.loads((scratch / "jdk-latest.json").read_text())[0]
        link, checksum, name = row["binary"]["package"]["link"], str(row["binary"]["package"]["checksum"]).lower(), str(row["release_name"])
    except readiness.Withheld as e:
        return {"problem": f"the latest release of JDK {tool['feature']} could not be asked for at {readiness.shown(asked)} ({e.outcome}: {str(e.why)[:200]})"}
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        return {"problem": f"what {readiness.shown(asked)} answered names no release of JDK {tool['feature']} ({type(e).__name__})"}
    if not hexadecimal(checksum, "sha256") or not re.match(r"https?://", str(link)):
        return {"problem": f"what {readiness.shown(asked)} answered names no file with a checksum"}
    return {**out, "version": name.removeprefix("jdk-"), "feature": tool["feature"], "url": link, "sha256": checksum,
            "by": f"the publisher's index of its latest release of JDK {tool['feature']}, at {readiness.shown(asked)}", "resolvedBy": readiness.shown(asked)}


def complete(mirror: Path, commit: str) -> int | None:
    """How many objects of a revision's tree a mirror lacks: 0 for a mirror that can serve the pin, None when it could
    not be asked. A partial clone (`remote.origin.partialclonefilter=blob:none`) or a shallow one names a commit it
    cannot check out, and no offline step can then lay the tree: this machine's commons-codec.git lacked the contents
    of 144 of the 368 files at each pin, and a setup found out from its first withheld tasks (VF-097 item 5)."""
    asked = subprocess.run(["git", "-C", str(mirror), "rev-list", "--objects", "--missing=print", f"{commit}^{{tree}}"], capture_output=True, text=True,
                           env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})
    return sum(1 for line in asked.stdout.splitlines() if line.startswith("?")) if asked.returncode == 0 else None


def install_distribution(entry, scratch, allow):
    """Publish a verified distribution in the pin job. Capture the same tree a local JDK would contribute."""
    store = entry_store()
    root = Path(os.environ.get("ITL_JDK_STORE") or JDK_STORE).expanduser() / "by-digest"
    if store.router and not os.environ.get("ITL_JDK_STORE"):
        store.router.verify()
        root = store.router.confined(f"inputs/{storage.name(store.access)}/jdks")
    root.mkdir(parents=True, exist_ok=True)
    kind = "sha512" if entry.get("sha512") else "sha256"
    pin = {"url":entry["url"], kind:entry[kind], "path":"jdk.tar.gz"}
    readiness.fetch_pinned(pin, scratch, allow, store)
    with tempfile.TemporaryDirectory(dir=root, prefix=".jdk-") as directory:
        with tarfile.open(scratch / pin["path"]) as packed:
            packed.extractall(directory, filter="data")
        top = list(Path(directory).iterdir())
        home = top[0] if len(top) == 1 and top[0].is_dir() else Path(directory)
        if not (home / "bin/java").is_file() or not (home / "bin/javac").is_file() or not (home / "release").is_file():
            raise Problem("archive lacks the JDK launcher, compiler or release")
        release = dict(re.findall(r'^([A-Z_]+)="?([^"\n]*)"?$', (home / "release").read_text(errors="strict"), re.M))
        actual = release.get("JAVA_RUNTIME_VERSION") or release.get("JAVA_VERSION")
        if (not actual or (entry.get("version") and not matches_release(actual, entry["version"]))
                or entry.get("feature", parse_jdk_release(actual)) != parse_jdk_release(actual)):
            raise Problem(f"pinned JDK archive contains another release ({actual})")
        digest, count, size = readiness.read_digest(home)
        destination = root / digest
        if not destination.exists():
            try:
                home.rename(destination)
            except FileExistsError:
                pass  # a concurrent pin installed it
        if destination.is_symlink() or readiness.read_digest(destination)[0] != digest:
            raise Problem("installed JDK differs from the verified archive")
        return {"id": entry["id"], "kind":"jdk", "path":portable(str(destination)),
                "release":{k:release[k] for k in ("JAVA_VERSION","JAVA_RUNTIME_VERSION","IMPLEMENTOR") if k in release},
                "tree":{"sha256":digest,"files":count,"bytes":size}, "distribution":entry}


def pin_tool(tool: dict, request: dict, scratch: Path, problems_: list[str], allow, local) -> dict:
    entry = {"id": f"tool:{tool['id']}", "kind": tool["kind"], **({"version": tool["version"]} if tool.get("version") else {})}
    if tool["kind"] in TREES:
        path = Path(tool["path"]).expanduser()
        entry["path"] = tool["path"]
        if not path.is_dir():
            problems_.append(f"tool {tool['id']}: {tool['path']} is not a folder on this machine")
            return entry
        digest, files, size = readiness.read_digest(path)
        entry["tree"] = {"sha256": digest, "files": files, "bytes": size}
        if tool["kind"] == "jdk" and (path / "release").is_file():
            release = dict(re.findall(r'^([A-Z_]+)="?([^"\n]*)"?$', (path / "release").read_text(errors="replace"), re.M))
            entry["release"] = {k: release[k] for k in ("JAVA_VERSION", "IMPLEMENTOR", "JAVA_RUNTIME_VERSION") if k in release}
        return entry
    url, said = tool.get("url"), []                    # said: every digest known for it, each with who says so
    if tool.get("wrapperOf"):
        of = tool["wrapperOf"]
        build = "maven" if tool["kind"] == "maven-distribution" else "gradle"
        wrapper = wrapper_of(storage.host_path(source_of(request, of["source"])["mirror"]), of["revision"], build, of.get("base", ""))
        if wrapper is None:
            problems_.append(f"tool {tool['id']}: revision {of['revision']} of {of['source']} has no {template.WRAPPER_PATHS[build]}")
            entry["unresolved"] = f"revision {of['revision']} of {of['source']} has no {build} wrapper to name the distribution"
            return entry
        if build == "maven" and url and url != wrapper["url"]:
            problems_.append(f"tool {tool['id']}: its URL differs from the revision's Maven wrapper")
            return entry
        url = url or wrapper["url"]
        entry["wrapperOf"] = {**of, "distributionUrl": wrapper["url"], "buildPins": "sha256" in wrapper}
        if "sha256" in wrapper:
            said.append((wrapper["sha256"], "the build's own wrapper properties (distributionSha256Sum)"))
    if tool["kind"] == "jdk-distribution":
        named = jdk_release(tool, scratch, allow)
        if named.get("problem"):
            problems_.append(f"tool {tool['id']}: {named['problem']}")
            entry["unresolved"] = named["problem"]      # no address to pin: the lock is blocked, and says why here too
            return entry
        url = url or named["url"]
        entry.update({k: named[k] for k in ("vendor", "version", "feature", "platform", "resolvedBy") if named.get(k)})
        if named.get("sha256"):
            said.append((named["sha256"], named["by"]))
    entry["url"] = url
    kind = "sha512" if tool.get("sha512") else "sha256"
    if tool.get(kind):
        said.append((str(tool[kind]).lower(), "the request"))
    if tool.get("checksumFile"):
        try:
            kept = Path(tool["checksumFile"]).expanduser().read_text(errors="replace").split()[0].lower()
        except (OSError, IndexError):
            kept = ""
        if hexadecimal(kept, kind):
            said.append((kept, f"the publisher's checksum, kept at {tool['checksumFile']}"))
        else:       # some other file's first word is not a digest of anything
            problems_.append(f"tool {tool['id']}: no {kind} can be read at {tool['checksumFile']}")
    held = Path(tool["path"]).expanduser() if tool.get("path") else None
    if held is not None and held.is_file():
        entry["held"] = {"path": tool["path"], kind: readiness.digest(held, kind), "bytes": held.stat().st_size}
    if tool.get("checksumUrl"):
        checksum_url = tool["checksumUrl"]
        try:
            checksum_dest = scratch / f"explicit-checksum-{sha256(checksum_url.encode())[:12]}"
            readiness.download(checksum_url, checksum_dest, allow)
            raw_text = checksum_dest.read_text(errors="replace")
            if (value := readiness.checksum(raw_text, "sha512")) and not tool.get("sha256") and not said:
                kind = "sha512"
                said.append((value, f"the publisher's checksum at {checksum_url}"))
                if held is not None and held.is_file():
                    entry["held"] = {"path": tool["path"], kind: readiness.digest(held, kind), "bytes": held.stat().st_size}
            elif (value := readiness.checksum(raw_text, kind)):
                said.append((value, f"the publisher's checksum at {checksum_url}"))
            elif (value := readiness.checksum(raw_text, "sha1")) and kind == "sha256" and url:
                if held is not None and held.is_file():
                    if readiness.digest(held, "sha1") != value:
                        problems_.append(f"tool {tool['id']}: the file at {tool['path']} is not the sha1 at {checksum_url}")
                        return entry
                    said.append((readiness.digest(held), f"the publisher's sha1 at {checksum_url}, which the held file meets: its sha256, taken here"))
                else:
                    fetched = scratch / "pinned-by-sha1" / url.rsplit("/", 1)[-1]
                    fetched.parent.mkdir(parents=True, exist_ok=True)
                    readiness.download(url, fetched, allow)
                    if readiness.digest(fetched, "sha1") != value:
                        problems_.append(f"tool {tool['id']}: the file at {url} is not the sha1 at {checksum_url}")
                        return entry
                    said.append((readiness.digest(fetched), f"the publisher's sha1 at {checksum_url}, which the bytes the pin job fetched meet: their sha256, taken here"))
            else:
                raise ValueError("what is at that address is not a sha512, sha256 or sha1 checksum")
            entry.pop("checksumAsked", None)
        except (readiness.Withheld, OSError, IndexError, ValueError) as e:
            entry["checksumAsked"] = {"url": checksum_url, "outcome": getattr(e, "outcome", type(e).__name__),
                                      **({"refusedAt": e.asked} if getattr(e, "asked", None) else {}),
                                      **({"why": str(getattr(e, "why", e))[:300]} if isinstance(e, readiness.Withheld) else {})}
            problems_.append(f"tool {tool['id']}: could not read publisher checksum at {checksum_url}: {getattr(e, 'why', e)}")
            return entry
    # The publisher's own checksum beside the file: asked under the fetcher's rule, like any other request. (Adoptium
    # publishes a JDK's as FILE.sha256.txt.)
    for beside in ((".sha256.txt", ".sha256") if tool["kind"] == "jdk-distribution" else (".sha256",)) if not said and kind == "sha256" and url else ():
        try:
            readiness.download(url + beside, scratch / "publisher.sha256", allow)
            asked = (scratch / "publisher.sha256").read_text(errors="replace").split()[0].lower()
            if not hexadecimal(asked, kind):
                raise ValueError("what is at that address is not a checksum")
            said.append((asked, f"the publisher's checksum at {url}{beside}"))
            entry.pop("checksumAsked", None)
            break
        except (readiness.Withheld, OSError, IndexError, ValueError) as e:
            # Where it was refused, which may be the host a listed source redirected to: what a person would allow.
            entry["checksumAsked"] = {"url": url + beside, "outcome": getattr(e, "outcome", type(e).__name__),
                                      **({"refusedAt": e.asked} if getattr(e, "asked", None) else {}),
                                      **({"why": str(getattr(e, "why", e))[:300]} if isinstance(e, readiness.Withheld) else {})}
    if not said and tool["kind"] == "maven-distribution" and url:
        candidates = [url + ".sha512"]
        if m := re.search(r"apache-maven-(\d+)\.(\d+\.\d+[\w.+-]*)-bin\.(?:zip|tar\.gz)$", url):
            archive_url = f"https://archive.apache.org/dist/maven/maven-{m[1]}/{m[1]}.{m[2]}/binaries/{m[0]}.sha512"
            if archive_url != url + ".sha512" and any(readiness.under_source(archive_url, base) for base in allow):
                candidates.append(archive_url)
        for sha512_url in candidates:
            try:
                checksum = scratch / "publisher.sha512"
                readiness.download(sha512_url, checksum, allow)
                value = readiness.checksum(checksum.read_text(errors="replace"), "sha512")
                if value:
                    kind = "sha512"
                    said.append((value, f"the publisher's checksum at {sha512_url}"))
                    entry.pop("checksumAsked", None)
                    if held is not None and held.is_file():
                        entry["held"] = {"path": tool["path"], kind: readiness.digest(held, kind), "bytes": held.stat().st_size}
                    break
            except (readiness.Withheld, OSError, IndexError):
                pass  # the first missing checksum is already recorded
    if not said and tool["kind"] in ("file", "maven-distribution") and kind == "sha256" and url and "held" not in entry:
        # A repository that states a sha1 beside its files and no sha256 (Maven Central, for much of what it holds):
        # the pin job fetches the file once, holds it to that sha1, and pins it by the sha256 of those bytes. A
        # resolution then fetches by the sha256, as it does every pinned file.
        try:
            readiness.download(url + ".sha1", scratch / "publisher.sha1", allow)
            stated = (scratch / "publisher.sha1").read_text(errors="replace").split()[0].lower()
            if not re.fullmatch(r"[0-9a-f]{40}", stated):
                raise ValueError("what is at that address is not a sha1")
            fetched = scratch / "pinned-by-sha1" / url.rsplit("/", 1)[-1]
            fetched.parent.mkdir(parents=True, exist_ok=True)
            readiness.download(url, fetched, allow)
            if readiness.digest(fetched, "sha1") != stated:
                problems_.append(f"tool {tool['id']}: the file at {url} is not the sha1 its repository states beside it")
                return entry
            said.append((readiness.digest(fetched), f"the publisher's sha1 at {url}.sha1, which the bytes the pin job fetched meet: their sha256, taken here"))
            entry.pop("checksumAsked", None)
        except (readiness.Withheld, OSError, IndexError, ValueError):
            pass          # no sha1 beside it either: what was asked first (`checksumAsked`) stays what the entry says
    if not said and "held" in entry:
        said.append((entry["held"][kind], "the file this machine holds, and nothing beside it"))
    if not said:
        problems_.append(f"tool {tool['id']}: nothing pins {url}: the build does not, the request names no digest, and no checksum of it is held or could be asked for")
        return entry
    if len({digest for digest, _ in said}) > 1:
        problems_.append(f"tool {tool['id']}: its digests disagree: " + "; ".join(f"{digest} by {who}" for digest, who in said))
        return entry
    entry[kind], entry["pinnedBy"] = said[0][0], [who for _, who in said]
    if "held" in entry and entry["held"][kind] != entry[kind]:
        problems_.append(f"tool {tool['id']}: the file at {tool['path']} is not the {kind} it is pinned by")
    if tool.get("as"):
        entry["as"] = tool["as"]
    if tool.get("autoInstall") and entry["kind"] == "jdk-distribution":
        try:
            return install_distribution(entry, scratch, allow)
        except (OSError, ValueError, tarfile.TarError, Problem, readiness.Withheld, storage.Held) as exc:
            problems_.append(f"tool {tool['id']}: failed to install verified JDK: {exc}")
    if tool.get("tree"):
        tree = Path(tool["tree"]).expanduser()
        if tree.is_dir():
            digest, files, size = readiness.read_digest(tree)
            entry["unpacked"] = {"path": tool["tree"], "sha256": digest, "files": files, "bytes": size}
            # The tree a task runs is the distribution only when it is what the pinned archive unpacks to: compared
            # where this machine holds that archive, and said not to have been where it does not.
            if held is not None and held.is_file() and entry["held"][kind] == entry[kind]:
                of_archive, how = unpacked_digest(held, scratch / f"tool-{re.sub(r'[^A-Za-z0-9]', '_', tool['id'])}")
                if of_archive is None:
                    entry["unpacked"].update(comparedWithArchive=False, why=how)
                elif of_archive != digest:
                    entry["unpacked"].update(comparedWithArchive=True, archiveTree=of_archive)
                    problems_.append(f"tool {tool['id']}: the tree at {tool['tree']} is not what the pinned archive at {tool['path']} unpacks to")
                else:
                    entry["unpacked"].update(comparedWithArchive=True)
            else:
                entry["unpacked"].update(comparedWithArchive=False, why="this machine does not hold the pinned archive (`path`)")
        else:
            problems_.append(f"tool {tool['id']}: {tool['tree']} is not a folder on this machine")
    return entry


def iso_of(seconds: int) -> str:
    return dt.datetime.fromtimestamp(seconds, dt.timezone.utc).isoformat(timespec="seconds")


@contextlib.contextmanager
def mirror_update(source, mirror):
    import fcntl
    if source["mirror"].startswith(storage.VIRTUAL):
        router = storage.configured()
        if not router:
            raise Problem("canonical mirror needs the configured data root")
        with router.project_writer(storage.project_id(source["url"]), "track"):
            yield
    else:
        with (mirror.parent / ("." + mirror.name + ".pin.lock")).open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield


def track(source: dict, branch: str, problems_: list[str], allow, local) -> str | None:
    """Bring one branch of a source's mirror up to its repository's, and say where it is in the mirror afterwards.
    A rule that reads a branch's history reads the mirror's: a mirror cloned for an earlier batch ends where that
    batch found it, which may be before the commit the rule would choose. Where the source may not be asked (no
    `url`, a source this machine does not allow, no network), the mirror is read as it is, and the entry says where
    the branch stood."""
    mirror = storage.host_path(source["mirror"])
    ref = f"refs/heads/{branch}"
    url = source.get("url")
    if url:
        address = url if "://" in url else Path(url).expanduser().resolve().as_uri()
        try:
            readiness.authorise(address, allow, local=local)
            with mirror_update(source, mirror):
                extra = ["--unshallow"] if is_shallow(mirror) else []
                ran = subprocess.run(["git", "-c", "http.followRedirects=false", "-C", str(mirror), "fetch", "--quiet", *extra, url, f"+{ref}:{ref}"],
                                     capture_output=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
                if extra and ran.returncode != 0:
                    subprocess.run(["git", "-c", "http.followRedirects=false", "-C", str(mirror), "fetch", "--quiet", url, f"+{ref}:{ref}"],
                                   capture_output=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        except readiness.Withheld:
            pass        # read as it is: whether the rule finds a commit there is said by the rule
    at = git(mirror, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
    return at.stdout.decode().strip() if at.returncode == 0 else None


def chosen_revision(mirror: Path, branch: str, at: int, version: str, limit: int = 500, tool="maven", base="") -> dict | None:
    """The revision of an unreleased input to rebuild, by the one rule (jobs/template.py, REBUILD_RULE): the last
    commit on the branch at or before `at` (seconds, a committer's time) whose root POM states `version`. `walked`
    says how many commits at or before that time were passed over because they state another version (a release
    commit, the first of the next line). None when the last `limit` commits before that time hold none."""
    import rebuild
    listed = git(mirror, "rev-list", f"--before={at}", "-n", str(limit), f"refs/heads/{branch}", check=False)
    if listed.returncode != 0:
        return None
    prefix = base + "/" if base else ""
    for walked, commit in enumerate(listed.stdout.decode().split()):
        if tool == "gradle":
            stated = rebuild.gradle_version([template.show(mirror, commit, prefix+f) or "" for f in rebuild.GRADLE_FILES])
        else:
            pom = git(mirror, "show", f"{commit}:{prefix}pom.xml", check=False)
            stated = rebuild.stated_version(pom.stdout.decode(errors="replace")) if pom.returncode == 0 else None
        if stated == version:
            when = int(git(mirror, "show", "-s", "--format=%ct", commit).stdout.decode().strip())
            return {"commit": commit, "commitTime": iso_of(when), "walked": walked}
    return None


def inputs_digest(request: dict) -> str:
    """The digest of what a request asks to have pinned: its sources, keys, tools, each case's revisions and
    released candidates. A request that changes in one of them is pinned again, by another job; one that gains a
    task is not."""
    # (`rebuild` only where a case has one: a key every case gained would make every lock on file one of other inputs.)
    cases = [{**{k: case.get(k) for k in ("case", "source", "revisions", "pullRequest", "released")}, **{k:case[k] for k in ("refs", "rebuild") if case.get(k)}}
             for case in request["cases"]]
    return sha256(json.dumps({"sources": request["sources"], "keys": request.get("keys"), "tools": request.get("tools") or [], "cases": cases},
                             sort_keys=True).encode())


def pin(request: dict, scratch: Path, allow=None, local=None) -> dict:
    """Check and pin every input of a request: the pin job's work. `state` is `blocked` when anything stands in
    the way (a revision the mirror lacks, a signature that fails, a tool nothing pins), each said under `problems`."""
    if allow is None:
        allow, local = machine_sources()
    if os.environ.get("ITL_STORAGE_VOLUME"):
        router = storage.configured()
        scope = os.environ.get("ITL_STORAGE_ACCESS", "ordinary")
        named = [source["mirror"] for source in request["sources"]]
        named.extend(tool[k] for tool in request.get("tools", []) for k in ("path", "tree")
                     if isinstance(tool.get(k), str) and tool[k].startswith(("/", "~/")))
        if request.get("keys"):
            named.append(request["keys"])
        for path in named:
            router.declared_read(path, scope)
    keys = Path(request["keys"]).expanduser() if request.get("keys") else None
    found: list[str] = []
    entries: list[dict] = []
    wanted: dict[str, dict] = {}                       # source -> commit -> [{"case", "as"}]
    for case in request["cases"]:
        for side, commit in (case.get("revisions") or {}).items():
            wanted.setdefault(case["source"], {}).setdefault(commit, []).append({"case": case["case"], "as": side})
    for tool in request.get("tools") or []:
        of = tool.get("wrapperOf")
        if of:
            wanted.setdefault(of["source"], {}).setdefault(of["revision"], [])
    def revision(source: dict, mirror: Path, commit: str, cases: list[dict]) -> dict:
        """The lock's entry for one revision of a source, appended to `entries`: whether the mirror holds it whole, its
        tree, what its own wrapper would download, and its signature."""
        entry = {"id": f"revision:{source['name']}@{commit}", "kind": "revision", "source": source["name"], "commit": commit, "cases": cases}
        entries.append(entry)
        if git(mirror, "cat-file", "-e", f"{commit}^{{commit}}", check=False).returncode != 0:
            entry["inMirror"] = False
            found.append(f"revision {commit} of {source['name']} ({', '.join(c['case'] + ' ' + c['as'] for c in cases) or 'a wrapper'}) is not in the mirror {source['mirror']}")
            return entry
        entry["inMirror"] = True
        entry["tree"] = git(mirror, "rev-parse", f"{commit}^{{tree}}").stdout.decode().strip()
        lacking = complete(mirror, commit)
        if lacking:
            # Said here, before a task is asked for: a task on this pin would be withheld at its checkout.
            entry["missingObjects"] = lacking
            found.append(f"revision {commit} of {source['name']}: the mirror {source['mirror']} lacks {lacking} object(s) of its tree (a partial or "
                         "shallow clone), so no offline step can check it out: name a full mirror for the source (a `mirror` that is not there yet "
                         "is cloned whole by the pin job from the source's `url`)")
        for build in ("gradle", "maven"):
            bases = {(template.options_of(c) or {}).get("base", "") for c in request["cases"]
                     if c["case"] in {row["case"] for row in cases}}
            bases.update((t.get("wrapperOf") or {}).get("base", "") for t in request.get("tools", [])
                         if (t.get("wrapperOf") or {}).get("revision") == commit)
            base = next((b for b in sorted(bases) if b and wrapper_of(mirror, commit, build, b)), "")
            wrapper = wrapper_of(mirror, commit, build, base)
            if not wrapper:
                continue
            tools = request.get("tools") or []
            if build == "maven":
                # Two wrappers can request the same URL but anchor it differently. Name the entry this case uses.
                names = {row["case"] for row in cases}
                selected = {tool_id for c in request["cases"] if c["case"] in names
                            for tool_id in [c.get("tool"), *(c.get("tools") or [])]}
                tools = sorted(tools, key=lambda t: (t["id"] not in selected,
                               (t.get("wrapperOf") or {}).get("revision") != commit))
            for tool in tools:
                if tool["kind"] != build + "-distribution":
                    continue
                of = tool.get("wrapperOf") or {}
                if of.get("source") == source["name"] and of.get("base", "") == base:
                    named = wrapper_of(mirror, of["revision"], build, base)
                else:
                    named = {k: tool[k] for k in ("url", "sha256") if k in tool}
                if named and named.get("url") == wrapper["url"] and (not wrapper.get("sha256") or
                        named.get("sha256") == wrapper["sha256"]):
                    by = f"tool:{tool['id']}"
                    break
            else:
                by = None
            entry["wrapper" if build == "gradle" else "mavenWrapper"] = {
                "distributionUrl": wrapper["url"], "buildPins": "sha256" in wrapper, "pinnedAs": by}
        payload, signature = signed_object(git(mirror, "cat-file", "commit", commit).stdout, "commit")
        entry["signature"] = {"state": "missing"} if signature is None else verify(payload, signature, keys, scratch / "sig" / commit[:12])
        if entry["signature"]["state"] == "failed":
            found.append(f"revision {commit} of {source['name']}: its signature does not verify ({entry['signature'].get('why')})")
        return entry

    for source in request["sources"]:
        commits = wanted.get(source["name"], {})
        entries.append(obtain(source, list(commits), found, allow, local))
        mirror = storage.host_path(source["mirror"])
        if not (mirror / "HEAD").is_file():
            continue
        # Plain release tags and dated tips share the usual commit, tree and signature checks.
        tags = list(source.get("tags") or [])
        for case in request["cases"]:
            if case["source"] != source["name"]:
                continue
            for side, spec in (case.get("refs") or {}).items():
                if tag := spec.get("tag"):
                    tags.append(tag)
                    ref = f"refs/tags/{tag}"
                    if git(mirror, "cat-file", "-e", ref, check=False).returncode and source.get("url"):
                        url = source["url"]
                        address = url if "://" in url else Path(url).expanduser().resolve().as_uri()
                        try:
                            if readiness.authorise(address, allow, local=local) == "unlisted":
                                entries[-1]["unlisted"] = {"folder":readiness.folder_of(address), "first":address}
                            with mirror_update(source, mirror):
                                git(mirror, "-c", "http.followRedirects=false", "fetch", "--quiet", url, f"{ref}:{ref}", check=False)
                        except readiness.Withheld as exc:
                            found.append(f"cannot fetch {ref}: {exc.why}")
                    fetched = git(mirror, "rev-parse", "--verify", f"{ref}^{{commit}}", check=False)
                else:
                    head = track(source, spec["branch"], found, allow, local)
                    if not head:
                        found.append(f"branch {spec['branch']} is unavailable")
                        continue
                    fetched = git(mirror, "rev-list", "--first-parent", "-1", "--before="+spec["at"], head, check=False)
                commit = fetched.stdout.decode().strip()
                if fetched.returncode or not SHA.fullmatch(commit):
                    shallow_note = f" (the mirror {source['mirror']} is a shallow clone)" if is_shallow(mirror) else ""
                    found.append(f"no commit matches {spec} for {case['case']} {side}{shallow_note}")
                    continue
                commits.setdefault(commit, []).append({"case":case["case"],"as":side,"from":tag or head, "selector":spec})
        # A case that gives a pull request and no revisions: the mirror's own refs of it, where it has them.
        for case in (c for c in request["cases"] if c["source"] == source["name"] and not c.get("revisions") and not c.get("refs")):
            number = pull_number(case.get("pullRequest"))
            head = git(mirror, "rev-parse", "--verify", "--quiet", f"refs/pull/{number}/head^{{commit}}", check=False) if number else None
            if head is None or head.returncode != 0:
                found.append(f"case {case['case']}: the mirror has no ref of {case.get('pullRequest')}, which names its revisions only on its host: name them in the request")
                continue
            commits.setdefault(head.stdout.decode().strip(), []).append({"case": case["case"], "as": "head", "from": f"refs/pull/{number}/head"})
        for commit, cases in commits.items():
            revision(source, mirror, commit, cases)
        for tag in dict.fromkeys(tags):
            entry = {"id": f"tag:{source['name']}@{tag}", "kind": "tag", "source": source["name"], "tag": tag}
            entries.append(entry)
            kind = git(mirror, "cat-file", "-t", f"refs/tags/{tag}", check=False)
            if kind.returncode != 0:
                entry["inMirror"] = False
                found.append(f"tag {tag} of {source['name']} is not in the mirror {source['mirror']}")
                continue
            entry["inMirror"] = True
            entry["commit"] = git(mirror, "rev-parse", f"refs/tags/{tag}^{{commit}}").stdout.decode().strip()
            if kind.stdout.decode().strip() != "tag":
                entry["signature"] = {"state": "missing", "why": "a lightweight tag: it has no object to sign"}
                continue
            payload, signature = signed_object(git(mirror, "cat-file", "tag", f"refs/tags/{tag}").stdout, "tag")
            entry["signature"] = {"state": "missing"} if signature is None else verify(payload, signature, keys, scratch / "sig" / ("tag-" + re.sub(r"\W", "_", tag)))
            if entry["signature"]["state"] == "failed":
                found.append(f"tag {tag} of {source['name']}: its signature does not verify ({entry['signature'].get('why')})")
    for tool in request.get("tools") or []:
        entries.append(pin_tool(tool, request, scratch, found, allow, local))
    # The unreleased inputs a case has rebuilt: the revision of each, chosen here by the one rule and pinned as a
    # revision of the case like any other (its tree, its signature), with how it was chosen.
    for case in request["cases"]:
        for row in case.get("rebuild") or []:
            source, consumer = source_of(request, row["source"]), storage.host_path(source_of(request, case["source"])["mirror"])
            mirror, fix = storage.host_path(source["mirror"]), (case.get("revisions") or {}).get("fix")
            at = git(consumer, "show", "-s", "--format=%ct", f"{fix}^{{commit}}", check=False) if fix and (consumer / "HEAD").is_file() else None
            if at is None or at.returncode != 0 or not (mirror / "HEAD").is_file():
                found.append(f"case {case['case']}: the revision of {row['source']} to rebuild cannot be chosen: " + (
                    f"the mirror {source['mirror']} is not there" if not (mirror / "HEAD").is_file() else f"the case's fix {fix} is not in its mirror"))
                continue
            when = int(at.stdout.decode().strip())
            head = track(source, row["branch"], found, allow, local)
            build = row.get("tool","maven")
            choice = chosen_revision(mirror, row["branch"], when, row["version"], tool=build, base=row.get("base",""))
            if choice is None:
                where = "gradle.properties" if build == "gradle" else "its root POM"
                shallow_note = f" (the mirror {source['mirror']} is a shallow clone and lacks older history)" if is_shallow(mirror) else ""
                found.append(f"case {case['case']}: no commit of {row['source']} on {row['branch']} at or before {iso_of(when)} (the commit time of the "
                             f"case's fix) states the version {row['version']} in {where}{shallow_note}"
                             + (f"; the branch is at {head[:12]} in the mirror" if head else f"; the mirror has no branch {row['branch']}"))
                continue
            names_it = {"case": case["case"], "as": f"rebuild:{row['source']}"}
            entry = next((e for e in entries if e["id"] == f"revision:{row['source']}@{choice['commit']}"), None)
            if entry is None:
                entry = revision(source, mirror, choice["commit"], [names_it])
            else:
                entry["cases"].append(names_it)
            wrapper = wrapper_of(mirror, choice["commit"], build, row.get("base",""))
            if wrapper:
                filename = wrapper["url"].rsplit("/",1)[-1]
                prefix = "apache-maven-" if build == "maven" else "gradle-"
                matched = re.fullmatch(re.escape(prefix)+r"([\w.+-]+)-(?:bin|all)\.(?:zip|tar\.gz)",filename)
                if not matched:
                    found.append(f"unsupported {build} wrapper distribution {filename}")
                else:
                    name = f"rebuild-{build}-{sha256(wrapper['url'].encode())[:16]}"
                    tool = {"id":name,"kind":build+"-distribution","version":matched[1],"as":"downloads/"+filename,
                            "wrapperOf":{"source":row["source"],"revision":choice["commit"],
                                         **({"base":row["base"]} if row.get("base") else {})}}
                    if not any(e["id"] == "tool:"+name for e in entries):
                        entries.append(pin_tool(tool, request, scratch, found, allow, local))
                    entry["wrapper" if build == "gradle" else "mavenWrapper"] = {
                        "distributionUrl":wrapper["url"], "buildPins":"sha256" in wrapper,"pinnedAs":"tool:"+name}
                    entry["buildTool"] = name
            elif build == "gradle":
                found.append(f"no Gradle wrapper at the chosen commit of {row['source']}")
            entry.setdefault("chosen", []).append({"for": case["case"], "rule": template.REBUILD_RULE, "branch": row["branch"], "branchHead": head,
                                                   "version": row["version"], "at": iso_of(when), "atCommit": fix,
                                                   "commitTime": choice["commitTime"], "walked": choice["walked"]})
    unlisted = [e["unlisted"] for e in entries if e.get("unlisted")]
    warnings = [f"{e['name']}: cloned or fetched from {e['unlisted']['first']}, outside the sources this machine allows; "
                f"{e['unlisted']['folder']} is proposed for the list (`pipeline.py sources`)" for e in entries if e.get("unlisted")]
    # What the pin's own downloads (a publisher's checksum) fetched outside the list, and the redirects they followed.
    for row in readiness.NOTICED.get("unlisted", {}).values():
        if row["folder"] not in {u["folder"] for u in unlisted}:
            unlisted.append({"folder": row["folder"], "first": row["first"]})
            warnings.append(readiness.unlisted_warning([row]).replace("this resolution", "this pin job"))
    return {"schema": PINS, "batch": request["batch"], "state": "blocked" if found else "pinned", "pinnedAt": now(),
            "sourceHistoryVersion":1,
            **({"job": os.environ["VERIFY_JOB_ID"]} if os.environ.get("VERIFY_JOB_ID") else {}),
            "inputs": inputs_digest(request), "keys": request.get("keys"), "entries": entries, "problems": found,
            **({"unlisted": unlisted, "warnings": warnings} if unlisted else {}),
            **({"redirects": readiness.NOTICED["redirects"][:100]} if readiness.NOTICED.get("redirects") else {})}


# ------------------------------------------------------------------------------------------------- released inputs

def blob_id(data: bytes) -> str:
    """The id git gives a file's content: what makes a source file in a release's sources artifact the pin's own."""
    return hashlib.sha1(b"blob %d\x00" % len(data) + data).hexdigest()


VOUCHED_BY_REPOSITORY = "the repository's sha1"
VOUCHED_HERE = "the .sha1 beside it on this machine"
VOUCHED_BY_NOTHING = "nothing: a file on this machine with no checksum beside it"
BLOCKS = ("signature-failed", "digest-mismatch")     # a released candidate's findings that block the lock: not left out and passed over


def first_word(path: Path) -> str:
    return (path.read_text(errors="replace").split() or [""])[0].lower()


def local_file(named: str, scratch: Path, allow, local) -> tuple[Path, str]:
    """A candidate's artifact, and what vouches for its bytes. Fetched under the fetcher's rule into the job's scratch,
    a file is held to its repository's own SHA-1, asked for beside it at the same address, as a door holds what it
    stages (jobs/door.py): a file with none is `unverifiable`, and one that is not what it says is `digest-mismatch`
    (raised as readiness.Withheld, and nothing of it is kept). A file on this machine is held to the `.sha1` beside it
    when there is one, and the answer says when there is none."""
    if "://" not in named:
        path = Path(named).expanduser()
        beside = Path(str(path) + ".sha1")
        if not (path.is_file() and beside.is_file()):
            return path, VOUCHED_BY_NOTHING
        if readiness.digest(path, "sha1") != first_word(beside):
            raise readiness.Withheld("fetch", "digest-mismatch", f"{named} is not what the .sha1 beside it says")
        return path, VOUCHED_HERE
    dest = scratch / hashlib.sha256(named.encode()).hexdigest()[:16] / named.rsplit("/", 1)[-1]
    vouching = dest.with_name(dest.name + ".sha1")
    if not (dest.is_file() and vouching.is_file()):      # a file two candidates name is asked for once
        dest.parent.mkdir(parents=True, exist_ok=True)
        readiness.download(named, dest, allow)
        try:
            readiness.download(named + ".sha1", vouching, allow)
        except readiness.Withheld as e:
            dest.unlink(missing_ok=True)
            if e.outcome == "absent":
                raise readiness.Withheld("fetch", "unverifiable", f"{named} is in the repository with no .sha1 beside it: nothing vouches for it") from None
            raise
    if readiness.digest(dest, "sha1") != first_word(vouching):
        dest.unlink(missing_ok=True)
        vouching.unlink(missing_ok=True)
        raise readiness.Withheld("fetch", "digest-mismatch", f"{named} is not what the repository's own .sha1 says")
    return dest, VOUCHED_BY_REPOSITORY


def entry_for(path: str, names: set) -> str | None:
    """Where a release's sources artifact holds a file of the repository: at its path below `src/main/LANGUAGE/`,
    which is how a sources artifact lays a main source file. A path with no such part (one the request named) is
    looked for by the longest ending of it that is an entry and still names a folder: never by its bare name, which
    another package's file may have."""
    m = re.search(r"(?:^|/)src/main/[^/]+/(.+)$", path)
    if m:
        return m.group(1) if m.group(1) in names else None
    parts = path.split("/")
    return next(("/".join(parts[i:]) for i in range(len(parts) - 1) if "/".join(parts[i:]) in names), path if len(parts) == 1 and path in names else None)


def signature_beside(named: str, jar: Path, scratch: Path, allow) -> tuple[bytes | None, dict | None]:
    """The detached signature published beside an artifact (`.asc`): its bytes, or None with what to record in its
    place. Beside a file this machine holds it is a file; beside one that was fetched it is asked for at the same
    address, under the same rule."""
    if "://" not in named:
        asc = Path(str(jar) + ".asc")
        return (asc.read_bytes(), None) if asc.is_file() else (None, {"state": "missing"})
    try:
        readiness.download(named + ".asc", jar.with_name(jar.name + ".asc"), allow)
    except readiness.Withheld as e:
        return None, {"state": "missing"} if e.outcome == "absent" else {"state": "not-checked", "why": f"its .asc could not be asked for ({e.outcome})"}
    return jar.with_name(jar.name + ".asc").read_bytes(), None


def released(request: dict, case_name: str, scratch: Path, allow=None, local=None) -> dict:
    """Match a case's changed files against candidate releases, by git blob id: a released-input job's work. A
    release is a released input when its sources artifacts hold every changed main source file of the revision
    byte for byte (and no longer hold one the revision deleted), and a JAR of it is here to be pinned by its digest.
    It is what a case is set up from when its pin's build cannot be configured, and it is not a build of the pin.
    The evidence says how the files were chosen: the revision's own diff, or the request's list, with how many
    files the diff has that the list does not."""
    if allow is None:
        allow, local = machine_sources()
    case = next((c for c in request["cases"] if c["case"] == case_name), None)
    if case is None or not case.get("released"):
        raise Problem(f"case {case_name!r} has no `released` in the request")
    spec, revisions = case["released"], case.get("revisions") or {}
    if os.environ.get("ITL_STORAGE_VOLUME"):
        router = storage.configured()
        scope = os.environ.get("ITL_STORAGE_ACCESS", "ordinary")
        named = [source_of(request, case["source"])["mirror"]]
        if request.get("keys"):
            named.append(request["keys"])
        for candidate in spec["candidates"]:
            for field in ("sources", "jar"):
                value = candidate.get(field)
                for item in ([value] if isinstance(value, str) else list(value or [])):
                    if isinstance(item, str) and "://" not in item:
                        named.extend([item, item + ".sha1", item + ".asc"])
        work_root = ROOT.resolve()
        for path in named:
            if not (isinstance(path, str) and not path.startswith(("/", "~/"))
                    and storage.host_path(path).resolve().is_relative_to(work_root)):
                router.declared_read(path, scope)
    side = spec.get("revision") or ("fix" if "fix" in revisions else next(iter(revisions), None))
    if side not in revisions:
        raise Problem(f"case {case_name}: `released.revision` names the side whose files are matched; it has {', '.join(revisions) or 'no revisions'}")
    commit, mirror = revisions[side], storage.host_path(source_of(request, case["source"])["mirror"])
    other = spec.get("against") or "parent"
    against, changed = revisions.get(other) if other != side else None, None
    if against is not None:
        diff = git(mirror, "diff", "--name-only", against, commit).stdout.decode().splitlines()
        changed = [f for f in diff if "/src/main/" in f"/{f}"]        # a release's sources artifact holds main sources, not tests
    named_files = list(spec.get("files") or [])
    if not named_files and changed is None:
        raise Problem(f"case {case_name}: name the changed `files`, or the side to compare with (`against`)")
    files = named_files or changed
    chosen = {"by": "the request's own list (`released.files`)" if named_files else f"the revision's own diff against {other} ({against})",
              **({"changedMainFiles": len(changed), "notNamed": sorted(set(changed) - set(files))} if named_files and changed is not None else {})}
    rows = []
    for path in files:
        blob = git(mirror, "rev-parse", "--verify", "--quiet", f"{commit}:{path}", check=False)
        rows.append({"path": path, **({"blob": blob.stdout.decode().strip()} if blob.returncode == 0 else {"absentAtRevision": True})})
    keys = Path(request["keys"]).expanduser() if request.get("keys") else None
    candidates, entries = [], []
    several = lambda value: [value] if isinstance(value, str) else list(value or [])        # noqa: E731  (one artifact, or the artifacts of one release)
    for n, candidate in enumerate(spec["candidates"]):
        said = {"coordinates": candidate["coordinates"], "files": [], "matched": 0, "of": len(rows), "sources": [], "jars": []}
        candidates.append(said)
        try:
            archives = []
            for named in several(candidate["sources"]):
                sources, vouched = local_file(named, scratch, allow, local)
                archive = zipfile.ZipFile(sources)
                archives.append((named, archive, set(archive.namelist())))
                said["sources"].append({"path": named, "sha256": readiness.digest(sources), "bytes": sources.stat().st_size, "verifiedBy": vouched})
            for row in rows:
                found = {"path": row["path"], **({"blob": row["blob"]} if "blob" in row else {"absentAtRevision": True}), "matches": False}
                for named, archive, names in archives:
                    entry = entry_for(row["path"], names)
                    if entry is None:
                        continue
                    blob = blob_id(archive.read(entry))
                    if blob == row.get("blob") or "entry" not in found:
                        found.update(entry=entry, entryBlob=blob, artifact=named, matches=blob == row.get("blob"))
                    if found["matches"]:
                        break
                if "blob" not in row:       # the revision deleted it: the release is the revision's only if it no longer has it either
                    found["matches"] = "entry" not in found
                said["files"].append(found)
                said["matched"] += found["matches"]
        except readiness.Withheld as e:
            # Not what its repository's checksum says: a finding that blocks, as a signature that fails does. With nothing
            # to vouch for it: never read, as a door never stages such a file. Otherwise it could not be had.
            said.update(state=e.outcome if e.outcome in ("digest-mismatch", "unverifiable") else "unreadable",
                        why=(e.why if e.outcome in ("digest-mismatch", "unverifiable") else f"its sources artifact could not be had: {e.outcome}: {e.why}")[:300])
            continue
        except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, NotImplementedError) as e:
            said.update(state="unreadable", why=f"its sources artifact could not be read: {type(e).__name__}: {e}"[:300])
            continue
        said["state"] = "matched" if rows and said["matched"] == len(rows) else "partial" if said["matched"] else "no-match"
        for named in several(candidate.get("jar")):
            try:
                jar, vouched = local_file(named, scratch, allow, local)
            except readiness.Withheld as e:
                said.setdefault("jarsNotHere", []).append({"path": named, "why": e.outcome})
                if e.outcome == "digest-mismatch":
                    said.update(state="digest-mismatch", why=e.why)
                continue
            if not jar.is_file():
                said.setdefault("jarsNotHere", []).append({"path": named, "why": "not a file on this machine"})
                continue
            asc, instead = signature_beside(named, jar, scratch, allow)
            signature = instead or verify(jar.read_bytes(), asc, keys, scratch / "sig" / f"released-{n}-{len(said['jars'])}")
            said["jars"].append({"path": named, "sha256": readiness.digest(jar), "bytes": jar.stat().st_size, "verifiedBy": vouched, "signature": signature})
            if signature["state"] == "failed" and said["state"] not in BLOCKS:
                said.update(state="signature-failed", why=f"the signature beside {named} does not verify ({signature.get('why')})")
        if said["state"] == "matched" and not said["jars"]:
            said.update(state="no-jar", why="its sources match, and no JAR of it is on this machine to be pinned by its digest: a released input is the JAR")
        if said["state"] == "matched":
            what = "changed main source file" if not named_files else "file the request named"
            entries.append({"id": f"released:{case_name}:{candidate['coordinates']}", "kind": "released-input", "case": case_name,
                            "coordinates": candidate["coordinates"], "jars": said["jars"], "sources": said["sources"],
                            "evidence": {"revision": {"as": side, "commit": commit}, "matched": said["matched"], "of": said["of"], "chosen": chosen,
                                         "files": [{k: f[k] for k in ("path", "blob", "entry", "artifact", "absentAtRevision") if k in f} for f in said["files"]],
                                         "how": f"the git blob id of each {what} at the revision equals that of the same file in a sources artifact of the "
                                                "release, and a file the revision deleted is in none of them"},
                            "supports": "claims about the behaviour of the released classes whose sources are the revision's changed files, byte for byte"
                                        if not named_files else "claims about the behaviour of the released classes whose sources are the files the request named, byte for byte",
                            "doesNotSupport": "a build of the revision: its other modules, its build and its tests were not built or run from this input"})
    failed = [c for c in candidates if c.get("state") in BLOCKS]
    return {"schema": RELEASED, "batch": request["batch"], "case": case_name, "revision": {"as": side, "commit": commit}, "inputs": inputs_digest(request),
            "state": failed[0]["state"] if failed else "matched" if entries else "no-match", "matchedAt": now(),
            **({"job": os.environ["VERIFY_JOB_ID"]} if os.environ.get("VERIFY_JOB_ID") else {}),
            "chosen": chosen, "files": rows, "candidates": candidates, "entries": [] if failed else entries}


# ------------------------------------------------------------------------------------------- manifests and the lock

def rel(path) -> str:
    """A path as a job's step names it: relative to the repository when it is inside it."""
    path = Path(path).resolve()
    return path.relative_to(ROOT.resolve()).as_posix() if path.is_relative_to(ROOT.resolve()) else str(path)


def portable(value):
    """A record's value (text, list or mapping, nested) with this machine's home written `~`, and the dashed form a
    client gives a project's folder written `-home-user`: the two forms, and the replacements, of the redactor
    (llm-dlc/tools/sync.py, personal_literals) and of the queue's records (llm-dlc/tools/run_common.py, portable).
    A setup record is published with the repository; until 2026-12-06 its "Resolved from" line named the local
    mirror by a `file://` address under the user's home."""
    if isinstance(value, str):
        home = str(Path.home())
        return value.replace(home, "~").replace(re.sub(r"[^A-Za-z0-9]", "-", home), "-home-user")
    if isinstance(value, dict):
        return {k: portable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [portable(v) for v in value]
    return value


def pin_manifest(request: dict, request_path: str) -> dict:
    """The manifest of a setup's first jobs (jobs/batch.py): the pin job, and a released-input job for each case
    that names candidate releases. They read mirrors and files this machine holds, with no network, unless a
    source has no mirror here yet: that pin job's step is a fetch, under the runner's rule."""
    folder, name = folder_of(request), request["batch"]
    def present(source):
        try:
            return (storage.host_path(source["mirror"]) / "HEAD").is_file()
        except (storage.Held, OSError):
            return False

    online = (request.get("pinNetwork") == "fetch" or any(not present(s) for s in request["sources"])
              or any(t.get("autoInstall") for t in request.get("tools", []))
              or any(c.get("refs") or c.get("rebuild") for c in request["cases"]))
    # What the request asks to have pinned is part of each job's work, by its digest: a request whose inputs changed
    # (a revision put right, a tool added, another candidate) is pinned again by another job, and one that only
    # gained a task is not. A job whose request has changed under it since says so and pins nothing.
    # December calibration: median 274 MiB / 16 s, with long tails on cold clones and large batches.
    heavy = len(request["cases"]) > 4 or any(not present(s) for s in request["sources"])
    defaults = ({"cpus":1,"memory":"2G","memoryLimit":"5G","duration":"5m","timeout":"45m"} if heavy else
                {"cpus":1,"memory":"512M","memoryLimit":"1G","duration":"2m" if online else "1m"})
    asked, where = f"--inputs {inputs_digest(request)}", shlex.quote(request_path)
    rows = [{"row": "pin", "override": {
        "title": f"Pin the inputs of the setup {name}",
        "description": f"The pin job of the setup request {request_path} (jobs/setup.py). It checks that every revision the request names is in "
                       "this machine's mirror of its repository by its commit id, verifies signatures with the keys the batch's setup retained "
                       "(one that fails blocks the pin, a missing one and one whose key is not held are recorded), and pins each tool "
                       "distribution and JDK by its digest. It writes what it found; the input lock is composed from that. "
                       + ("A source has no mirror on this machine, so its step may clone one from a source the machine allows." if online
                          else "It reads what this machine holds and has no network."),
        "environment": {"network": "fetch" if online else "none"},
        "steps": [{"name": "pin", "phase": "fetch" if online else "prepare",
                   "run": f"python3 jobs/setup.py pin {where} --run --out {shlex.quote(folder + '/pins.json')} {asked}"}],
        "outputs": [f"{folder}/pins.json", f"{folder}/pin-snapshots/{inputs_digest(request)}"], "expected": "every input is pinned: nothing blocks (pins.json says `pinned`, and lists each entry)"}}]
    for case in request["cases"]:
        if case.get("released"):
            rows.append({"row": f"released-{case['case']}", "override": {
                "title": f"Match released inputs for {case['case']} of the setup {name}", "case": case["case"],
                "description": f"A released-input job of the setup request {request_path} (jobs/setup.py), for a case whose pin's build cannot be "
                               "configured: it compares the git blob id of each changed main source file at the case's revision with the same file "
                               "in each candidate release's sources artifact, and records a release that holds them all as a released input, with "
                               "that evidence. A released-input setup is not a build of the revision.",
                "needs": [{"row": "pin"}], "environment": {"network": "none" if all("://" not in json.dumps(c.get(k) or "") for c in case["released"]["candidates"]
                                                                                   for k in ("sources", "jar")) else "fetch"},
                "steps": [{"name": "match", "phase": "prepare",
                           "run": f"python3 jobs/setup.py released {where} --case {case['case']} --run "
                                  f"--out {shlex.quote(folder + '/released-' + case['case'] + '.json')} {asked}"}],
                "outputs": [f"{folder}/released-{case['case']}.json"],
                "expected": "a candidate release whose sources artifacts hold every changed file of the revision, by git blob id, with a JAR of it to pin"}})
    return batch.family_gate.bind_manifest({"schema": batch.MANIFEST_SCHEMA, "batch": f"{name}-pin", "title": f"Pin the inputs of the setup {name}", "created": request["created"],
            "submitted": {"by": request.get("askedBy") or "a setup request"},
            "template": {"purpose": "resolve", "labels": {"setup": [name]}, "requires": ["git"],
                         "resources": request.get("pinResources") or defaults},
            "rows": rows})


def pipeline(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "jobs/pipeline.py"), *args], cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, "VERIFY_REPO": str(ROOT)})


def queue_view() -> dict:
    ran = pipeline("view")
    try:
        return json.loads(ran.stdout)
    except ValueError:
        raise Problem(f"the queue could not be read (python3 jobs/pipeline.py view): {ran.stderr.strip()[:300]}")


def shown(commit: str, path: str) -> bytes | None:
    ran = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:{path}"], capture_output=True)
    return ran.stdout if ran.returncode == 0 else None


def as_written(job_id: str, path: str, data: bytes | None, result_json: bytes | None, *, historical=False) -> bytes | None:
    """A job's output, held to the digest its own result recorded for it when the runner captured it. An output is
    read wherever it now lies (a passed job's is applied to the working copy, where a hand can reach it): one that
    is no longer what the job wrote is refused, since a lock or a record made from it would say what no job found."""
    if data is None or result_json is None:
        return None if historical else data
    try:
        output = next((o for o in json.loads(result_json).get("outputs") or [] if o.get("path") == path), None)
    except ValueError as exc:
        if historical:
            raise Problem(f"the superseded job {job_id} has an unreadable output receipt") from exc
        output = None
    recorded = (output or {}).get("sha256")
    if historical and not recorded:
        if output is None:  # A later job may have written at a path where this one produced nothing.
            return None
        raise Problem(f"the superseded job {job_id} recorded no digest for {path}")
    if recorded and recorded != sha256(data):
        # A receipt its resolution wrote with every entry of a long archive listed is brought to the form that names
        # the list by its digest (`readiness.py slim`, VF-103): another file, which says which original it was made
        # from. It is taken when this machine's store vouches that it is the form of exactly the bytes the job wrote.
        held = readiness.held_to_original(data, recorded, entry_store())
        if held is True:
            return data
        raise Problem(f"{path} is not what the job {job_id} wrote: " + (f"{held}" if held else "its result records another digest. A job's output "
                      "is never edited: put the request right and have the job run again"))
    return data


def entry_store() -> "readiness.Store":
    """This machine's readiness store: where a long list of an archive's entries is (its `entries/`), and a receipt's
    original (`originals/`)."""
    named = os.environ.get("ITL_READINESS_STORE")
    if not named:
        try:
            import pipeline as runner
            named = runner.load_config()["runner"]["readiness_dir"]
        except Exception:  # noqa: BLE001  (a checkout with no runner settings has the default store)
            named = "~/.cache/in-the-loop/readiness"
    return readiness.Store(Path(named), storage.configured() if not os.environ.get("ITL_READINESS_STORE") else None,
                           storage.worker_access(batch.assembly_records.worker(ROOT)))


def _apply_unified_diff(base: bytes, diff_lines: list[bytes], start: int) -> bytes | None:
    """Apply the unified-diff hunks starting at `diff_lines[start:]` onto `base`, returning the patched
    bytes or None if any hunk does not match `base` cleanly."""
    had_newline = base.endswith(b"\n")
    src = base[:-1].split(b"\n") if had_newline else (base.split(b"\n") if base else [])
    out: list[bytes] = []
    pos = 0
    trailing_newline = True
    i = start
    saw_hunk = False
    while i < len(diff_lines):
        line = diff_lines[i]
        if line.startswith((b"diff --git ", b"--- ", b"+++ ")):
            break
        m = re.match(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
        if not m:
            i += 1
            continue
        saw_hunk = True
        old_start = int(m.group(1))
        idx = max(old_start - 1, 0)
        if idx < pos or idx > len(src):
            return None
        out.extend(src[pos:idx])
        pos = idx
        i += 1
        while i < len(diff_lines):
            row = diff_lines[i]
            if row.startswith((b"@@ ", b"diff --git ", b"--- ", b"+++ ")):
                break
            if row == b"\\ No newline at end of file":
                if i > 0 and diff_lines[i - 1].startswith((b"+", b" ")):
                    trailing_newline = False
                i += 1
                continue
            if row.startswith(b" "):
                if pos >= len(src) or src[pos] != row[1:]:
                    return None
                out.append(src[pos])
                pos += 1
            elif row.startswith(b"-"):
                if pos >= len(src) or src[pos] != row[1:]:
                    return None
                pos += 1
            elif row.startswith(b"+"):
                out.append(row[1:])
                trailing_newline = True
            else:
                break
            i += 1
    if not saw_hunk:
        return None
    out.extend(src[pos:])
    if not out:
        return b""
    if pos < len(src):
        trailing_newline = had_newline
    return b"\n".join(out) + (b"\n" if trailing_newline else b"")


def from_diff(diff: bytes | None, path: str, result_json: bytes | None, *, base: bytes | None = None) -> bytes | None:
    """A file a job added (or modified, when `base` holds its pre-job content), read back from the diff its
    result keeps of what it changed, and only when it is the bytes the result recorded for it: the digest
    decides, so a diff that was cut, or a file the diff cannot give back whole, gives nothing. This is where
    a passed job's output is when its path is one the repository ignores (a setup's `out/` folder), or when a
    superseded pin's file was overwritten before its own commit landed."""
    if not diff or not result_json:
        return None
    if diff[:2] == b"\x1f\x8b":
        import gzip
        try:
            diff = gzip.decompress(diff)
        except (OSError, EOFError):
            return None
    try:
        recorded = next((o.get("sha256") for o in json.loads(result_json).get("outputs") or [] if o.get("path") == path), None)
    except ValueError:
        recorded = None
    if not recorded:
        return None
    lines = diff.split(b"\n")
    target = b"+++ b/" + path.encode()
    old_target = b"--- a/" + path.encode()
    for at, line in enumerate(lines):
        if line != target or not at:
            continue
        if lines[at - 1] == b"--- /dev/null":
            body = []
            trailing = True
            for row in lines[at + 1:]:
                if row.startswith(b"+"):
                    body.append(row[1:])
                    trailing = True
                elif row == b"\\ No newline at end of file":
                    trailing = False
                elif not row.startswith(b"@@"):
                    break
            data = b"\n".join(body) + (b"\n" if trailing and body else b"")
            if recorded == sha256(data):
                return data
        elif base is not None and lines[at - 1] == old_target:
            data = _apply_unified_diff(base, lines, at + 1)
            if data is not None and recorded == sha256(data):
                return data
    return None


def result_folders(job_id: str) -> list[str]:
    return [f"verification/results/{job_id}", f"verification/results/{job_id[:4]}/{job_id[4:6]}/{job_id[6:8]}/{job_id}"]


def recorded_result(commit: str, folders: list[str]) -> tuple[str, bytes] | None:
    for folder in folders:
        if raw := shown(commit, f"{folder}/result.json"):
            return folder, raw
    return None


def output_of(job: dict | None, path: str, *, historical=False) -> tuple[bytes | None, str | None]:
    """A file a job wrote, and its result's status, wherever the result is recorded: in this working copy, or in a
    commit this working copy is not on (a run's jobs are collected on the watcher's line). A job that passed has its
    outputs applied at their paths; one that did not keeps them under its result's `outputs/`. An output applied at
    a path the repository ignores is in no commit, and is read back from the result's own diff (`from_diff`).
    A superseded pin is read from its own collector evidence, including after its collection commit lands here.
    The current pin still checks the applied working copy. Whichever copy is read, its recorded digest decides."""
    result = (job or {}).get("result") or {}
    folders = result_folders(job["id"]) if job else []
    elsewhere = result.get("where") == "other-head"
    commit = result.get("commit") if elsewhere else "HEAD"
    if historical and path.endswith("/pins.json"):
        # The original collector digest remains authoritative even when a snapshot is present.
        for snapshot in (ROOT / path).parent.glob("pin-snapshots/*/pins-" + job["id"] + ".json"):
            for folder in folders:
                record_file = ROOT / folder / "result.json"
                if record_file.is_file():
                    raw = record_file.read_bytes()
                    return as_written(job["id"],path,snapshot.read_bytes(),raw,historical=True), json.loads(raw)["status"]
    located = recorded_result(commit, folders) if elsewhere or (historical and result.get("where") == "collected") else None
    if elsewhere and located is None:
        return None, None
    if located is not None:
        folder, said = located
        result_path = f"{folder}/result.json"
        status = json.loads(said).get("status")
        if historical and path.endswith("/pins.json"):
            name = next((row["path"] for row in json.loads(said).get("outputs", [])
                         if row.get("path","").startswith(str(Path(path).parent) + "/pin-snapshots/")
                         and row["path"].endswith(f"/pins-{job['id']}.json")), None)
            if name and (raw := shown(commit,name)):
                return as_written(job["id"],path,raw,said,historical=True),status
        data = shown(commit, f"{folder}/outputs/{path}")
        if data is not None:
            return as_written(job["id"], path, data, said, historical=historical), status
        applied = shown(commit, path)
        mismatch = None
        if applied is not None:
            try:
                return as_written(job["id"], path, applied, said, historical=historical), status
            except Problem as exc:
                mismatch = exc
        diffs = [raw for name in ("changes.diff", "changes.diff.gz") if (raw := shown(commit, f"{folder}/{name}")) is not None]
        for raw_diff in diffs:
            data = from_diff(raw_diff, path, said)
            if data is not None:
                return data, status
        # A newer pin can replace or remove the applied path, or multiple pins may be collected in one commit.
        # Recover this result's own version by checking its addition commit, then prior committed versions of
        # `path` (and applying `changes.diff` to each as a base when the superseded pin modified an existing file).
        origin = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--diff-filter=A", "--format=%H",
                                 commit, "--", result_path], capture_output=True, text=True)
        origin_rev = origin.stdout.strip() if origin.returncode == 0 else ""
        seen_revs: list[str] = [origin_rev] if origin_rev else []
        saved = shown(origin_rev, path) if origin_rev else None
        if saved is not None:
            try:
                return as_written(job["id"], path, saved, said, historical=historical), status
            except Problem as exc:
                mismatch = exc
        history = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%H", commit, "--", path],
                                 capture_output=True, text=True)
        if history.returncode == 0:
            for rev in history.stdout.split():
                if rev in seen_revs:
                    continue
                seen_revs.append(rev)
                blob = shown(rev, path)
                if blob is None:
                    continue
                try:
                    return as_written(job["id"], path, blob, said, historical=historical), status
                except Problem:
                    pass
                for raw_diff in diffs:
                    patched = from_diff(raw_diff, path, said, base=blob)
                    if patched is not None:
                        return patched, status
        if origin_rev and diffs and (parent_blob := shown(f"{origin_rev}^", path)) is not None:
            for raw_diff in diffs:
                patched = from_diff(raw_diff, path, said, base=parent_blob)
                if patched is not None:
                    return patched, status
        if mismatch:
            raise mismatch
        if historical and any(o.get("path") == path for o in json.loads(said).get("outputs") or []):
            raise Problem(f"recover {path} at the digest recorded by the superseded job {job['id']}")
        return None, status
    if not result:
        return None, None
    # Finished and not collected yet: in the state of the workspace whose runner ran it, this one or another on the machine.
    held = Path(result["root"] if result.get("where") == "staged-elsewhere" else ROOT) / "verification/.state/results" / job["id"]
    kept = [ROOT / f for f in ([result["path"]] if result.get("path") else folders)]
    applied = [(ROOT / path, folder) for folder in kept] if result.get("where") == "collected" and result.get("status") == "passed" else []
    mismatch = None
    for candidate, folder in ((held / "outputs" / path, held), *((folder / "outputs" / path, folder) for folder in kept), *applied):
        if candidate.is_file():
            said = (folder / "result.json").read_bytes() if (folder / "result.json").is_file() else None
            if historical and said is None:
                continue
            try:
                return as_written(job["id"], path, candidate.read_bytes(), said, historical=historical), result.get("status")
            except Problem as exc:
                if not historical or (candidate, folder) not in applied:
                    raise
                mismatch = exc
    for folder in (held, *kept):      # applied at an ignored path by another working copy's collect: the result's diff has it
        said = (folder / "result.json").read_bytes() if (folder / "result.json").is_file() else None
        for name in ("changes.diff", "changes.diff.gz"):
            data = from_diff((folder / name).read_bytes() if (folder / name).is_file() else None, path, said)
            if data is not None:
                return data, result.get("status")
        if historical and said and any(o.get("path") == path for o in json.loads(said).get("outputs") or []):
            mismatch = mismatch or Problem(f"recover {path} at the digest recorded by the superseded job {job['id']}")
    if mismatch:
        raise mismatch
    return None, result.get("status")


def settled_job(job, view):
    """Use the result belonging to this job, even when collection took place on the default line."""
    if not job:
        return job
    result = job.get("result") or {}
    if result.get("where") == "other-head" and result.get("commit"):
        found = recorded_result(result["commit"], result_folders(job["id"]))
        if found:
            doc = json.loads(found[1])
            if doc.get("id") == job["id"] and doc.get("status"):
                return {**job, "state":"collected", "result":{**result, "status":doc["status"]}}
    if result.get("status"):
        return job
    if job.get("state") in ("queued","running","missing","finished"):
        other = ((view.get("runner") or {}).get("elsewhere") or {}).get("root")
        roots = [ROOT, *([Path(other)] if other else [])]
        for root in roots:
            candidate = root / "verification/.state/results" / job["id"] / "result.json"
            if not candidate.is_file():
                continue
            doc = json.loads(candidate.read_bytes())
            if (doc.get("id") or doc.get("job")) != job["id"] or not doc.get("status"):
                continue
            return {**job,"state":"finished","result":{"where":"staged-elsewhere" if root != ROOT else "staged",
                    "root":str(root),"status":doc["status"]}}
    return job


def batch_rows(name: str, view: dict) -> dict:
    """Each row of a batch with its job as the queue's view has it, or {} when the batch was never submitted here."""
    document = batch.read_map(ROOT, name)
    if document is None:
        return {}
    jobs = {job["id"]: job for job in view["jobs"]}
    return {r["row"]: jobs.get(r["job"]) or {"id": r["job"], "state": "missing"} for r in batch.view(document, jobs)["rows"]}


def setup_wait(request: dict, path: str, phase: str, timeout: float) -> tuple[int, dict]:
    """Wait for this submitted batch's outputs, including an immutable result on another head."""
    if not 0 <= timeout <= 86400:
        raise Problem("setup wait timeout must be between 0 and 86400 seconds")
    name = request["batch"] + ("-pin" if phase == "pin" else "")
    document = batch.read_map(ROOT, name)
    if not document or not document.get("rows"):
        raise Problem(f"batch {name} has no submitted rows in this workspace")
    document = {**document, "rows": {row: r for row, r in document["rows"].items() if row not in document.get("withdrawn", [])}}
    if not document["rows"]:
        raise Problem(f"batch {name} has no current rows")
    ids = {row: r["current"] for row, r in document["rows"].items()}
    loop, leg = os.environ.get("FEATURE_LOOP_RECORD_AS", ""), os.environ.get("FEATURE_LOOP_LEG", "")
    if re.fullmatch(r"single-[a-z0-9][a-z0-9-]*", loop) and leg.isdecimal():
        write_json(ROOT / "verification/.state/setup-waits" / (loop + ".json"),
                   {"batch": name, "phase": phase, "leg": int(leg), "rows": ids,
                    "generation": os.environ.get("FEATURE_LOOP_MEMBER_GENERATION", "0")})
    deadline = time.monotonic() + timeout
    while True:
        try:
            status = queue_view()
        except Problem as exc:
            return 4, {"batch": name, "outcome": "unknown", "why": str(exc)}
        if status.get("idle") is None:
            return 4, {"batch": name, "outcome": "unknown", "why": "the job queue could not be read"}
        jobs = {j["id"]: j for j in status["jobs"]}
        result = batch.view(document, jobs, "admission is drained" if status.get("drain") else None)
        rows = [{k: r[k] for k in ("row", "job", "state", "status", "why") if k in r} for r in result["rows"]]
        report = {"batch": name, "phase": phase, "rows": rows}
        # output_of checks the result's recorded hash in staged and committed locations alike.
        if all(row["state"] in batch.SETTLED for row in rows):
            for row in rows:
                other = (jobs[row["job"]].get("result") or {}) if row["state"] == "recorded-elsewhere" else {}
                if commit := other.get("commit"):
                    located = recorded_result(commit, result_folders(row["job"]))
                    if located is None or not (outcome := json.loads(located[1]).get("status")):
                        return 4, {**report, "outcome": "unknown", "why": f"no readable result for {row['job']} at {commit[:12]}"}
                    row.update(status=outcome, why=f"setup read this job’s result at {commit[:12]}")
            if phase == "pin":
                if any(r["state"] in ("blocked", "unschedulable", "invalid") for r in rows):
                    return 1, {**report, "outcome": "blocked"}
                try:
                    lock = compose_lock(request, path, status)
                except Problem as exc:
                    return 1, {**report, "outcome": "blocked", "why": str(exc)}
                report["problems"] = lock["problems"]
                if lock["problems"] or lock["state"] != "pinned":
                    return 1, {**report, "outcome": "blocked"}
            return 0, {**report, "outcome": "settled", "next": f"setup.py {'lock' if phase == 'pin' else 'record'} {path}"}
        if result["allHeld"]:
            return 5, {**report, "outcome": "held"}
        left = deadline - time.monotonic()
        if left <= 0:
            return 3, {**report, "outcome": "timeout", "next": "report the remaining jobs to the watcher"}
        time.sleep(min(left, 5))


def cmd_wait(args) -> int:
    code, report = setup_wait(load(Path(args.request)), rel(args.request), args.phase, args.timeout)
    print(json.dumps(report, indent=1))
    return code


def source_history(request, view, current, current_raw):
    """Original, collector-backed source decisions in the pin row's history. This grants no access."""
    mapping = batch.read_map(ROOT, request["batch"]+"-pin") or {}
    events = mapping.get("rows", {}).get("pin", {}).get("history", [])
    ids = list(dict.fromkeys([*(event["job"] for event in events), current]))
    known = {row["id"]:row for row in view["jobs"]}
    history = []
    for job in ids:
        raw = current_raw if job == current else output_of(known.get(job) or {"id":job}, f"{folder_of(request)}/pins.json", historical=True)[0]
        if not raw:
            continue  # an attempt may have ended before producing pins
        pins = json.loads(raw)
        if pins.get("batch") != request["batch"]:
            continue
        observations = {row["folder"]:row["first"] for row in pins.get("unlisted", []) if not row.get("earlierPin")}
        for entry in pins.get("entries", []):
            if entry.get("unlisted"):
                seen = entry["unlisted"]
                observations[seen["folder"]] = seen["first"]
            elif entry.get("asked") and pins.get("state") == "blocked" and str(entry["asked"]).startswith("https://"):
                observations[readiness.folder_of(entry["asked"])] = readiness.shown(entry["asked"])
        for source, first in observations.items():
            history.append({"folder":source,"first":first,"pinJob":job,"pinsSha256":sha256(raw),
                            "observedAt":pins.get("pinnedAt"),"originalState":pins["state"],
                            "reasons":pins.get("problems", []) or pins.get("warnings", [])})
    return history


def current_source_decisions(history, grants):
    decisions = []
    for item in history:
        grant = next((g for g in grants if readiness.under_source(item["first"],g["url"])), None)
        decisions.append({**item,"currentGrant":grant,"status":"explicitly allowed" if grant else "no recorded human grant"})
    return decisions


def compose_lock(request: dict, request_path: str, view: dict) -> dict:
    """The input lock: what the pin job wrote, and the released inputs of the jobs that matched one. A pure function
    of those outputs, so that any workspace composes the same file."""
    folder, rows = folder_of(request), batch_rows(f"{request['batch']}-pin", view)
    if not rows:
        raise Problem(f"the batch {request['batch']}-pin has no map here: write its manifest (`setup.py pin`) and submit it first")
    raw, status = output_of(settled_job(rows.get("pin"), view), f"{folder}/pins.json")
    if raw is None:
        job = rows.get("pin") or {}
        raise Problem(f"the pin job {job.get('id')} has written no {folder}/pins.json yet (it is {job.get('state')}"
                      + (f": {job['why']}" if job.get("why") else "") + "): wait for it (`pipeline.py wait --batch " + request["batch"] + "-pin`)")
    pins = json.loads(raw)
    asked = inputs_digest(request)
    again = (f"the request's inputs have changed since the pin job {rows['pin']['id']} ran (a revision, a tool, a source, a key or a released candidate): "
             f"pin again (`setup.py pin {request_path}`, then submit its manifest, which writes another job)")
    if pins.get("inputs") != asked:
        raise Problem(again)
    history = source_history(request,view,rows["pin"]["id"],raw) if pins.get("sourceHistoryVersion") else []
    entries, problems_, sources = list(pins["entries"]), list(pins.get("problems") or []), [{"row": "pin", "job": rows["pin"]["id"], "status": status, "sha256": sha256(raw)}]
    for row, job in sorted(rows.items()):
        if not row.startswith("released-"):
            continue
        raw, status = output_of(settled_job(job, view), f"{folder}/{row}.json")
        said = {"row": row, "job": job["id"], "status": status}
        if raw is not None:
            document = json.loads(raw)
            if document.get("inputs") != asked:
                raise Problem(again)
            entries += document["entries"]
            said.update(sha256=sha256(raw), matched=document["state"], **({"chosen": document["chosen"]} if document.get("chosen") else {}),
                        candidates=[{"coordinates": c["coordinates"], "state": c.get("state"), "matched": c["matched"], "of": c["of"],
                                     **({"why": c["why"]} if c.get("why") else {})} for c in document["candidates"]])
            # A signature that fails to verify blocks a pin, and a released input is one; so does a file that is not what its
            # repository's checksum says. The candidate is not left out and passed over.
            problems_ += [f"case {row.removeprefix('released-')}: released candidate {c['coordinates']}: {c.get('why')}. Such a release is not used on anyone's "
                          "judgment: take the candidate out of the request, or have the artifact put right, and pin again"
                          for c in document["candidates"] if c.get("state") in BLOCKS]
        sources.append(said)
    assembled = {"schema": LOCK, "batch": request["batch"], "state": "blocked" if problems_ else pins["state"],
            "request": {"path": request_path, "inputs": asked},
            "pinnedAt": pins.get("pinnedAt"), "from": sources, "keys": pins.get("keys"), "entries": entries, "problems": problems_,
            **({"sourceHistory":history} if history else {})}
    if request.get("reuseReceipts") and assembled["state"] == "pinned":
        assembled["reuseReceipts"] = [verified_reuse(request, assembled, ref) for ref in request["reuseReceipts"]]
    return assembled


def lock_problems(lock) -> list[str]:
    """What is wrong with a lock: what every reader of one relies on, and, where jsonschema is installed, everything
    its schema says (jobs/schema/input-lock.schema.json)."""
    if not isinstance(lock, dict) or lock.get("schema") != LOCK:
        return [f"schema is not {LOCK!r}"]
    found = []
    if lock.get("state") not in ("pinned", "blocked") or not isinstance(lock.get("problems"), list):
        found.append("`state` is pinned or blocked, and `problems` lists what blocks it")
    entries = lock.get("entries")
    if not isinstance(entries, list) or not all(isinstance(e, dict) and isinstance(e.get("id"), str) and isinstance(e.get("kind"), str) for e in entries):
        return found + ["`entries` lists what was pinned, each with an `id` and a `kind`"]
    ids = [e["id"] for e in entries]
    found += [f"two entries have the id {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    if lock.get("state") == "pinned" and lock.get("problems"):
        found.append("a lock with problems is not pinned")
    try:
        import jsonschema
        schema = json.loads((HERE / "schema/input-lock.schema.json").read_text())
        for error in jsonschema.Draft202012Validator(schema).iter_errors(lock):
            found.append("/".join(str(part) for part in error.absolute_path) + ": " + error.message[:200])
    except ImportError:
        pass
    return found


def _recorded_output_digest(job_id: str, path: str) -> str | None:
    """The digest the job's own result recorded for `path` when the runner captured it, from whichever copy of its
    `result.json` this checkout holds (staged, collected in the working copy, or at HEAD)."""
    folders = result_folders(job_id)
    copies = [ROOT / "verification/.state/results" / job_id / "result.json", *(ROOT / f / "result.json" for f in folders)]
    raws = [c.read_bytes() for c in copies if c.is_file()]
    raws += [raw for f in folders if (raw := shown("HEAD", f"{f}/result.json")) is not None]
    for raw in raws:
        try:
            said = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(said, dict) or said.get("id") not in (None, job_id):
            continue
        output = next((o for o in said.get("outputs") or [] if isinstance(o, dict) and o.get("path") == path), None)
        if output and output.get("sha256"):
            return output["sha256"]
    return None


def _locate_pinned_output(job_id: str, path: str, expected_sha: str) -> bytes | None:
    """Locate output bytes for a pinned job (`pins.json` or `released-*.json`) matching `expected_sha` directly on
    disk, in staged results, or in git HEAD when `queue_view()` transiently lags right after `setup.py lock`.
    The lock's own digest is not enough: a passed job's output is applied to the working copy, where a hand can
    reach it, and so can the lock's. The bytes are held, as `as_written` holds them, to the digest the job's own
    result recorded, and nothing is found where no result of the job says what it wrote."""
    if _recorded_output_digest(job_id, path) != expected_sha:
        return None
    candidates: list[Path] = [
        ROOT / path,
        ROOT / "verification/.state/results" / job_id / "outputs" / path,
    ]
    for folder in result_folders(job_id):
        candidates.append(ROOT / folder / "outputs" / path)
    for cand in candidates:
        if cand.is_file():
            try:
                raw = cand.read_bytes()
            except OSError:
                continue
            if sha256(raw) == expected_sha:
                return raw
    for ref_path in (path, *(f"{f}/outputs/{path}" for f in result_folders(job_id))):
        raw = shown("HEAD", ref_path)
        if raw is not None and sha256(raw) == expected_sha:
            return raw
    return None


def _verify_lock_against_disk(request: dict, request_path: str, lock: dict) -> bool:
    """Verify an already-composed `input-lock.json` directly against its pin and released-input outputs, each held
    to the digest its job's own result recorded, when `queue_view()` transiently reports the pin job as unsettled
    right after `lock`."""
    asked = inputs_digest(request)
    if (lock.get("request") or {}).get("inputs") != asked or lock.get("state") != "pinned":
        return False
    pin_map = batch.read_map(ROOT, f"{request['batch']}-pin")
    if not pin_map or not isinstance(pin_map.get("rows"), dict):
        return False
    folder = folder_of(request)
    sources = lock.get("from") or []
    if not sources or not any(s.get("row") == "pin" for s in sources):
        return False
    rebuilt_entries, rebuilt_problems = [], []
    seen_rows = set()
    for src in sources:
        row, job_id, expected_sha = src.get("row"), src.get("job"), src.get("sha256")
        if not row or not job_id or not expected_sha:
            return False
        current = (pin_map["rows"].get(row) or {}).get("current")
        if current != job_id:
            return False
        seen_rows.add(row)
        out_path = f"{folder}/pins.json" if row == "pin" else f"{folder}/{row}.json"
        raw = _locate_pinned_output(job_id, out_path, expected_sha)
        if raw is None:
            return False
        try:
            doc = json.loads(raw)
        except ValueError:
            return False
        if doc.get("inputs") != asked:
            return False
        if row == "pin":
            if doc.get("state") != "pinned":
                return False
            rebuilt_entries = list(doc.get("entries") or []) + rebuilt_entries
            rebuilt_problems = list(doc.get("problems") or []) + rebuilt_problems
        elif row.startswith("released-"):
            rebuilt_entries += list(doc.get("entries") or [])
            rebuilt_problems += [
                f"case {row.removeprefix('released-')}: released candidate {c['coordinates']}: {c.get('why')}. Such a release is not used on anyone's "
                "judgment: take the candidate out of the request, or have the artifact put right, and pin again"
                for c in doc.get("candidates") or [] if c.get("state") in BLOCKS
            ]
    # Ensure no additional released-* row exists in the batch map that was omitted from the lock.
    expected_rows = {r for r in pin_map["rows"] if r == "pin" or r.startswith("released-")}
    if seen_rows != expected_rows:
        return False
    if rebuilt_entries != lock.get("entries") or rebuilt_problems != (lock.get("problems") or []):
        return False
    if request.get("reuseReceipts"):
        try:
            if [verified_reuse(request, lock, ref) for ref in request["reuseReceipts"]] != lock.get("reuseReceipts"):
                return False
        except Problem:
            return False
    return True


def read_lock(request: dict, request_path: str, view: dict) -> dict:
    """The input lock as it is on file, when it is the one the jobs' outputs compose now: a lock is written by
    `setup.py lock` and by nothing else, so one that differs (edited, or composed before the request's inputs
    changed) is refused, with what to do. When `queue_view()` transiently lags right after `lock`, verify the
    on-disk lock directly against its SHA-256-matched `pins.json` / `released-*.json` outputs."""
    path = ROOT / folder_of(request) / "input-lock.json"
    try:
        lock = json.loads(path.read_text())
    except (OSError, ValueError):
        raise Problem(f"no input lock at {rel(path)}: compose it from the pin job's output first (`setup.py lock`)")
    wrong = lock_problems(lock)
    if wrong:
        raise Problem(f"the input lock {rel(path)} is not one:\n  " + "\n  ".join(wrong))
    try:
        composed = compose_lock(request, request_path, view)
    except Problem as exc:
        if "has written no " in str(exc) and _verify_lock_against_disk(request, request_path, lock):
            return lock
        raise
    if lock != composed:
        raise Problem(f"the input lock {rel(path)} is not what the pin job's and the released-input jobs' outputs give now: compose it again "
                      f"(`setup.py lock {request_path}`). It is never edited by hand")
    if lock.get("state") != "pinned":
        raise Problem(f"the input lock {rel(path)} is {lock.get('state')}: " + "; ".join(lock.get("problems") or ["no reason given"]))
    return lock


# -------------------------------------------------------------------------------------- operations and their jobs

def task_operation(request, case, task):
    """Operation overrides are shallow. The task's own description then augments the effective one."""
    try:
        shared = {**(request.get("operation") or {}), **(case.get("operation") or {}), **(task.get("operation") or {})}
        return shared, {**(shared.get("describes") or {}), **(task.get("describes") or {})}
    except TypeError as exc:
        raise Problem(f"case {case['case']}, task {task['name']}: operation and describes must be objects") from exc


def template_spec(spec):
    """Read exactly the JSON object whose sorted encoding the template and executor hash."""
    if (not isinstance(spec, dict) or not inside(spec.get("path")) or spec["path"].endswith("/")
            or not isinstance(spec.get("sha256"), str) or not re.fullmatch("[0-9a-f]{64}", spec["sha256"])):
        raise Problem("template spec needs a checkout-relative path and a sha256 digest")
    path = ROOT.resolve() / spec["path"]
    try:
        if path.resolve() != path or not path.is_file():
            raise Problem(f"template spec {spec['path']} must be a regular file in the checkout")
        data = json.loads(path.read_bytes())
    except (OSError, ValueError, RuntimeError) as exc:
        raise Problem(f"cannot read template spec {spec['path']}: {exc}") from exc
    if not isinstance(data, dict):
        raise Problem(f"template spec {spec['path']} must be a JSON object")
    digest = sha256(json.dumps(data, sort_keys=True).encode())
    if digest != spec["sha256"]:
        raise Problem(f"template spec {spec['path']} expected {spec['sha256']}, found {digest} using sorted JSON")
    return data


def check_specs(request):
    """Check all described specs before writing even the first operation. Expand can still replace stale files."""
    for case in request["cases"]:
        for task in case.get("tasks") or []:
            _, detail = task_operation(request, case, task)
            if detail.get("template") in (template.SCRIPT, template.REBUILD_SCRIPT) and "spec" in detail:
                try:
                    template_spec(detail["spec"])
                except Problem as exc:
                    raise Problem(f"case {case['case']}, task {task['name']}: {exc}") from exc


def operation_of(request: dict, case: dict, task: dict, lock: dict) -> dict:
    """The readiness operation of one task of one case (jobs/readiness.py): what every operation of the batch
    shares (`operation` of the request, of the case, of the task, the later over the earlier), the task itself,
    and from the lock what it reads and what is pinned for it, by the digests the pin job found."""
    by_id = {e["id"]: e for e in lock["entries"]}
    shared, detail = task_operation(request, case, task)
    source = source_of(request, case["source"])
    revisions = case.get("revisions") or {c["as"]: e["commit"] for e in lock["entries"] if e["kind"] == "revision"
                                          for c in e["cases"] if c["case"] == case["case"]}
    used = [f"revision:{case['source']}@{commit}" for commit in revisions.values()]
    reads = [r for r in shared.get("reads") or []]
    pinned = [p for p in shared.get("pinned") or []]

    def read(path: str, digest: str | None) -> None:
        for n, r in enumerate(reads):
            if (r if isinstance(r, str) else r.get("path")) == path:
                reads[n] = {"path": path, "sha256": digest} if digest else r
                return
        reads.append({"path": path, "sha256": digest} if digest else path)

    cached_build = task["name"] == template.REBUILD and (task.get("describes") or {}).get("recipe")
    if cached_build:
        used = []
    else:
        read(source["mirror"], None)
    required = tools_of(case,task)
    if cached_build:
        required = list(task["tools"])
        for entry in rebuild_choices(case, lock).values():
            if entry.get("buildTool"):
                required.append(entry["buildTool"])
    for tool in dict.fromkeys(required):
        entry = by_id.get(f"tool:{tool}")
        if entry is None:
            raise Problem(f"case {case['case']}: the lock has no entry tool:{tool}: pin again after adding it to the request")
        used.append(entry["id"])
        if entry["kind"] in TREES:
            read(entry["path"], entry["tree"]["sha256"])
        elif entry.get("unpacked"):
            read(entry["unpacked"]["path"], entry["unpacked"]["sha256"])
        if entry["kind"] in FILES and not entry.get("as") and not entry.get("unpacked"):
            # Named as used, and nothing of it would reach the task or be checked for it: not an input, whatever the lock says of it.
            raise Problem(f"case {case['case']}: the tool {tool} is a file the task is given in no form: say where the task finds it (`as`, a path in "
                          "its view) or name the tree it was unpacked to (`tree`), and pin again")
        if entry["kind"] in FILES and entry.get("as"):
            kind = "sha512" if entry.get("sha512") else "sha256"
            clash = next((p for p in pinned if p.get("path") == entry["as"]), None)
            if clash is None:
                pinned.append({"path": entry["as"], "url": entry["url"], kind: entry[kind]})
            elif clash.get(kind) != entry[kind]:
                # The request pins the same path itself, by another digest than the lock's: the operation would name the lock's
                # entry and run on something else.
                raise Problem(f"case {case['case']}: the request's `operation.pinned` gives {entry['as']} another {kind} than the lock's entry "
                              f"{entry['id']}: take it out of the request, or pin again")
    rebuilt = {}
    if case.get("rebuild"):
        chosen = rebuild_choices(case, lock)
        if task["name"] == template.REBUILD:
            # The task that rebuilds them reads each input's mirror, at the revision the lock chose for this case.
            for row in case["rebuild"]:
                used.append(chosen[row["source"]]["id"])
                read(source_of(request, row["source"])["mirror"], None)
            rebuilt = {"chosen": [{"source": row["source"], "commit": chosen[row["source"]]["commit"],
                                   **{k: v for k, v in rebuild_how(chosen[row["source"]], case["case"]).items() if k in ("commitTime", "at", "atCommit", "branch", "walked")}}
                                  for row in case["rebuild"]]}
            if cached_build:
                rebuilt["revisionInputs"] = [
                    {"repo":source_of(request, row["source"]).get("url") or row["source"],
                     "commit":chosen[row["source"]]["commit"], "version":row["version"],
                     "coordinates":sorted(row.get("provides") or [])} for row in case["rebuild"]]
        else:
            # Every other task of the case reads the tree that task's resolution kept: one of its `reads`, by its
            # digest, and at its door a tree that answers alone for the folders it has. Until that resolution is
            # ready there is no tree to name, and the task waits (`Waiting`).
            tree = rebuilt_tree(request, case, lock)
            if not isinstance(shared.get("door"), dict):
                raise Problem(f"case {case['case']}: a task that reads rebuilt inputs resolves at a door (`operation.door`), which is where the tree is served")
            read(tree["kept"], tree["sha256"])
            shared = {**shared, "door": {**shared["door"], "held": [*(shared["door"].get("held") or []), {"layout": "maven", "read": tree["kept"], "owns": True}]}}
            rebuilt = {"rebuilt": {"receipt": tree["key"], "tree": tree["sha256"], "files": tree["files"], "rule": template.REBUILD_RULE,
                                   "inputs": [{"source": row["source"], "commit": chosen[row["source"]]["commit"], "version": row["version"],
                                               **({"commitTime": rebuild_how(chosen[row["source"]], case["case"]).get("commitTime")}
                                                  if rebuild_how(chosen[row["source"]], case["case"]).get("commitTime") else {})} for row in case["rebuild"]],
                                   "is": "a reconstruction: both sides are built against this one tree, which is what the inputs' own repositories build at "
                                         "the chosen revisions, not what their project published"}}
    if rebuilt.get("rebuilt") and source["mirror"].startswith(storage.VIRTUAL):
        rebuilt["rebuilt"]["manifest"] = rebuilt_manifest(request, case, lock, tree)
    missing = [i for i in used if i not in by_id or by_id[i].get("inMirror") is False]
    if missing:
        raise Problem(f"case {case['case']}: the lock does not hold {', '.join(missing)}: pin again")
    describes = {"batch": request["batch"], "case": case["case"], "project": source.get("url") or source["name"],
                 **({"pullRequest": case["pullRequest"]} if case.get("pullRequest") else {}), "revisions": revisions, "task": task["name"],
                 **({"jdk": case["jdk"]} if case.get("jdk") else {}), **({"tool": case["tool"]} if case.get("tool") else {}),
                 **detail, **rebuilt}
    operation = {**{k: v for k, v in shared.items() if k not in ("describes", "reads", "pinned")},
                 "schema": readiness.OPERATION, "title": task.get("title") or f"{case['case']}: {task['name']} ({task['level']})",
                 "consumer": case["case"], "describes": describes, "level": task["level"],
                 "repositories": shared.get("repositories") or list(request.get("resolveFrom") or []),
                 "reads": reads, **({"pinned": pinned} if pinned else {}),
                 "lock": {"file": f"{folder_of(request)}/input-lock.json", "entries": sorted(used)},
                 "task": {"steps": task["steps"], **{k: task[k] for k in ("timeout", "tests", "independent") if task.get(k)}},
                 "outputs": task.get("outputs") or [],
                 **({"resources": task["resources"]} if task.get("resources") else {})}
    if source["mirror"].startswith(storage.VIRTUAL):
        scope = batch.assembly_records.worker(ROOT)
        operation["storage"] = {"version": 1, "project": source["mirror"][len(storage.VIRTUAL):].removesuffix("/mirror.git"),
                                "access": storage.worker_access(scope)}
    asked = {k: task[k] for k in ("missing", "askedBy") if task.get(k)}
    if asked:
        operation["requestedBy"] = asked                      # who asked mid-proof and for want of what: not part of what is asked
    wrong = readiness.problems(operation)
    if wrong:
        raise Problem(f"case {case['case']}, task {task['name']}: its operation is not one:\n  " + "\n  ".join(wrong))
    return operation


class Waiting(Problem):
    """A task that cannot be asked for yet: what it reads is made by another task of its case, which is not ready."""


def rebuild_choices(case: dict, lock: dict) -> dict:
    """The lock's entry for each input a case has rebuilt: the revision the pin job chose for it."""
    import rebuild
    chosen = {row["source"]: rebuild.chosen(lock, case["case"], row["source"]) for row in case["rebuild"]}
    lacking = [name for name, entry in chosen.items() if entry is None or not entry.get("inMirror")]
    if lacking:
        raise Problem(f"case {case['case']}: the lock names no revision chosen for the rebuild of {', '.join(lacking)}: pin again (`setup.py pin`), "
                      "which chooses each by the rule and records it")
    return chosen


def rebuild_how(entry: dict, case: str) -> dict:
    return next((c for c in entry.get("chosen") or [] if c.get("for") == case), {})


def rebuilt_tree(request: dict, case: dict, lock: dict) -> dict:
    """The tree of a case's rebuilt inputs, as the receipt of its task `rebuilt-inputs` names it: the operation's
    key, the tree's digest, and where this machine keeps it. Raises `Waiting` until that task is ready."""
    task = next((t for t in case.get("tasks") or [] if t.get("name") == template.REBUILD), None)
    if task is None:
        raise Problem(f"case {case['case']}: it names inputs to rebuild and has no task {template.REBUILD}: write it (`setup.py expand`, or a task of that "
                      f"name whose step is {template.REBUILD_SCRIPT})")
    bound = next((r for r in lock.get("reuseReceipts", []) if (r["case"],r["task"]) == (case["case"],template.REBUILD)), None)
    key = bound["key"] if bound else readiness.key(operation_of(request, case, task, lock))
    receipt = receipt_of(key, None, {"jobs": []})
    tree = next((row.get("tree") for row in ((receipt or {}).get("offline") or {}).get("outputs") or [] if isinstance(row.get("tree"), dict)), None)
    if not receipt or receipt.get("state") != "ready" or not (tree or {}).get("kept"):
        state = "not resolved yet" if not receipt else f"withheld at the {receipt.get('stage')} stage ({receipt.get('outcome')}): {str(receipt.get('why'))[:300]}" \
            if receipt.get("state") != "ready" else "ready, and its receipt names no kept tree"
        raise Waiting(f"its rebuilt inputs are not ready: the task {template.REBUILD} (operation {key[:12]}) is {state}")
    if not storage.host_path(tree["kept"]).is_dir():
        raise Waiting(f"its rebuilt inputs are not on this machine: the receipt {key[:12]} names the tree {tree['sha256'][:12]} at {tree['kept']}, which is "
                      f"not there. Resolve the task {template.REBUILD} here again")
    if bound or task.get("describes", {}).get("recipe"):
        if shows_ready(receipt, key, task["level"]) or readiness.read_digest(storage.host_path(tree["kept"]))[0] != tree["sha256"]:
            raise Waiting(f"the offline receipt or retained tree for {key[:12]} no longer verifies")
    return {"key": key, "sha256": tree["sha256"], "kept": tree["kept"], "files": tree.get("files")}


def waiting_tasks(request: dict, lock: dict) -> list[dict]:
    """The tasks that are not planned yet because another task of their case makes what they read, each with why."""
    out = []
    for case in request["cases"]:
        for task in case.get("tasks") or [] if case.get("rebuild") else []:
            if task.get("name") == template.REBUILD:
                continue
            try:
                operation_of(request, case, task, lock)
            except Waiting as e:
                out.append({"case": case["case"], "task": task["name"], "why": str(e)})
    return out


def assessment_index(request: dict, decision: dict) -> dict:
    """The routing index a request read for a later assessment (`reused`) is held to, where its run was given none:
    that assessment's own copy of the frozen classification, which its generation kept beside its brief under
    llm-dlc/loops/ (ENTRY-brief.routing.json, by the entry its comparison names), when it holds the very bytes the
    request pins (`routingIndex.sha256`). The index the request names is the first brief's, which a later
    assessment's checkout does not hold; Jackson Core #1825's third brief had the same bytes under its own name.
    A copy with other bytes is no index of this request: nothing but the name says it is one, and a file a run can
    write would then decide which of its tasks are admitted. With no such file the request's own index stands, and
    where that is not in the checkout either, the refusal says which copy was read and that it differs."""
    for was in reused(request).values():
        try:
            entry = json.loads((ROOT / was["for"]).read_text()).get("entry")
        except (OSError, ValueError, AttributeError):
            continue
        own = f"llm-dlc/loops/{entry}-brief.routing.json" if isinstance(entry, str) and re.fullmatch(r"[A-Za-z0-9._-]+", entry) else None
        if not own or not (ROOT / own).is_file():
            continue
        if sha256((ROOT / own).read_bytes()) == decision.get("sha256"):
            return {"path": own, "sha256": decision["sha256"]}
        if not (isinstance(decision.get("path"), str) and inside(decision["path"]) and (ROOT / decision["path"]).is_file()):
            raise Problem(f"the setup request's routing index {decision.get('path')} is not in this checkout, and the copy beside this assessment's brief "
                          f"({own}) holds other bytes than the request pins: a request that another assessment reuses is read under the index it was "
                          "set up under, or the one its run was given")
    return decision


def routed_tasks(request):
    """A frozen aggregate disposition governs each case independently, including a mixed request."""
    decision = request.get("routingIndex")
    if context := os.environ.get("ITL_SETUP_ROUTING_INDEX"):
        bound = json.loads(context)
        # The index a run was given is the one that counts. A request may name it by another path where the bytes
        # are the same (a later assessment's brief has its own copy of the frozen classification), and a request
        # read for a later assessment (`reused`) is not that assessment's to have written: only a request of the
        # run's own that names other bytes is an attempt to replace the index.
        same = isinstance(decision, dict) and isinstance(bound, dict) and decision.get("sha256") and decision.get("sha256") == bound.get("sha256")
        if decision and decision != bound and not same and not reused(request):
            raise Problem("the setup request attempts to replace its watcher's frozen routing index")
        decision = bound
    elif decision and reused(request):
        decision = assessment_index(request, decision)
    if not decision:
        return {}
    if not inside(decision["path"]):
        raise Problem("the routing index must be inside the checkout")
    source = (ROOT / decision["path"]).resolve()
    if not source.is_file():
        raise Problem(f"the setup request's routing index {decision['path']} is not in this checkout")
    if not source.is_relative_to(ROOT.resolve()) or hashlib.sha256(source.read_bytes()).hexdigest() != decision["sha256"]:
        raise Problem("the setup request's routing index has changed")
    data = json.loads(source.read_bytes())
    if data.get("schema") != "project-generation-routing/v1" or not data.get("positions"):
        raise Problem("the setup request needs a populated frozen project routing index")
    routes = {}
    for pos,r in enumerate(data["positions"],1):
        decision = r["routing"]
        key = (r["url"],r["revisions"]["parent"],r["revisions"]["fix"])
        if (r["position"] != pos or decision["url"] != r["url"] or decision["revisions"] != r["revisions"] or
                decision["decision"] not in ("open","scope","focused","build-proof")
                or key in routes and routes[key] != decision):
            raise Problem("the setup index contains inconsistent comparison or disposition records")
        routes[key] = decision
    return routes


def routing_stop(routes, case, task):
    if not routes:
        return None
    revisions = case.get("revisions",{})
    r = routes.get((case.get("pullRequest"),revisions.get("parent"),revisions.get("fix")))
    if not r:
        return "The task has no classified comparison at these revisions."
    if r["decision"] in ("scope","open"):
        return r.get("firstBlocker") or "The pinned source disposition needs no setup task."
    if task.get("routingSubject"):
        selected = next((row for row in r["rows"] if row["id"] == task["routingSubject"]), None)
        if not selected or selected["decision"] in ("open","scope"):
            return "This subject has no admitted executable setup task."
    if r["decision"] == "focused" and not any(row["id"] == task.get("routingSubject") and row["decision"] == "focused"
                                               for row in r["rows"]):
        return "Name the classified artifact or parser for this focused task."
    return None


def tool_digest(operation):
    """Tool and executable identity independent of the asking batch and human-readable title."""
    data = {k:operation.get(k) for k in ("reads","pinned")}
    data["tools"] = sorted(k for k in operation["lock"]["entries"] if k.startswith("tool:"))
    data["template"] = operation["describes"].get("templateSha256")
    return sha256(json.dumps(data, sort_keys=True).encode())


def equivalent_operation(operation):
    """Only the template's own generated file names may vary between batches."""
    desc = operation["describes"]
    opaque = {k:v for k,v in desc.items() if k not in ("batch", "case")}
    lock = {"entries":operation["lock"]["entries"]}
    task = operation["task"]
    if desc.get("template") in (template.SCRIPT, template.REBUILD_SCRIPT) and "spec" in desc:
        spec = desc["spec"]
        data = template_spec(spec)
        script = desc["template"]
        if script == template.REBUILD_SCRIPT:
            # A historical rebuild also listed the dependent pair. Its own chosen commits remain mandatory.
            if task["steps"] != [{"name":"rebuild", "run":f'python3 jobs/rebuild.py {spec["path"]} "$ITL_READINESS_OUT"'}]:
                raise Problem("the receipt uses a different rebuild command")
            opaque["chosen"] = [(c["source"],c["commit"]) for c in desc["chosen"]]
            opaque["inputs"] = [{k:v for k,v in i.items() if k != "why"} for i in desc["inputs"]]
            for k in ("revisions","pullRequest"):
                opaque.pop(k, None)
            lock["entries"] = [entry for entry in lock["entries"] if not entry.startswith("revision:")
                               or any(entry == f"revision:{s}@{c}" for s,c in opaque["chosen"])]
            data.pop("lock", None)
        if data.get("viewEnv") and data["viewEnv"] == operation.get("view", {}).get("env"):
            data.pop("viewEnv")
            operation = {**operation, "view": {k:v for k,v in operation["view"].items() if k != "env"}}
        opaque["spec"] = {k:v for k,v in data.items() if k != "case"}
        task = {**task, "steps":[{**s,"run":s["run"].replace(f'python3 {script} {spec["path"]} ',
                                                          f'python3 {script} <spec> ')} for s in task["steps"]]}
    return readiness.key({**operation,"describes":opaque,"task":task,"lock":lock})


def verified_reuse(request, lock, ref):
    key, name, task = ref["key"], ref["case"], ref["task"]
    case = next((c for c in request["cases"] if c["case"] == name), None)
    target = next((t for t in (case or {}).get("tasks",[]) if t["name"] == task), None)
    if not target:
        raise Problem(f"receipt {key[:12]} names no task {name}/{task}")
    operation = operation_of(request, case, target, lock)
    receipt_path = ROOT / readiness.FOLDER / "receipts" / f"{key}.json"
    if not receipt_path.is_file() or sha256(receipt_path.read_bytes()) != ref["sha256"]:
        raise Problem(f"{name}/{task}: missing or changed receipt {key}")
    receipt = receipt_of(key, None, {"jobs":[]}) or {}
    prior = receipt.get("operation") or {}
    if (receipt.get("state") != "ready" or shows_ready(receipt, key, target["level"])
            or readiness.key(prior) != key or equivalent_operation(prior) != equivalent_operation(operation)):
        raise Problem(f"{name}/{task}: the original offline operation or its level differs")
    desc = prior["describes"]
    if task == template.REBUILD:
        chosen = {f"rebuild:{r['source']}":r["commit"] for r in desc["chosen"]}
        if ref["role"] not in chosen:
            raise Problem("name the rebuilt repository as rebuild:SOURCE")
        repo = source_of(request,ref["role"].split(":",1)[1]).get("url")
        commit = chosen[ref["role"]]
    else:
        repo = desc["project"]
        commit = desc["revisions"].get(ref["role"])
    if (repo != ref["repo"] or commit != ref["commit"]
            or desc.get("jdk") != ref["jdk"] or tool_digest(prior) != ref["toolDigest"]):
        raise Problem(f"{name}/{task}: receipt repository, commit, role or tool identity differs")
    path = Path(prior["lock"]["file"])
    if not inside(str(path)) or path.name != "input-lock.json":
        raise Problem("the original receipt names an invalid lock")
    if task == template.REBUILD:
        origin = json.loads((ROOT / path).read_bytes())
        for item in desc["chosen"]:
            snapshot = next((e for e in origin["entries"] if e["id"] == "source:" + item["source"]), {})
            if not snapshot.get("url") or snapshot["url"] != source_of(request, item["source"]).get("url"):
                raise Problem("the rebuilt repository identity differs")
    record = json.loads((ROOT / path.parent / "setup-record.json").read_bytes())
    row = next((r for r in record["ready"] if r["case"] == desc["case"] and r["task"] == task and r.get("key") == key), None)
    if not row or not (row.get("job") or {}).get("id") or row.get("bundle") != receipt["bundle"]["digest"]:
        raise Problem(f"{name}/{task}: no matching original job and bundle")
    if task == template.REBUILD:
        try:
            rebuilt_tree(request, case, {**lock, "reuseReceipts":[ref]})
        except Waiting as exc:
            raise Problem(f"the referenced rebuilt tree cannot be used: {exc}") from exc
    return {**ref, "job":row["job"]["id"], "folder":str(path.parent), "sourceCase":desc["case"], "bundle":row["bundle"]}


def prior_test_operation(request, case, task, operation):
    """Keep the original bundle when only a test failure declaration changes and the evidence still qualifies."""
    path = ROOT / folder_of(request) / "tasks.manifest.json"
    if not path.is_file():
        return operation
    row = f"{case['case']}-{task['name']}"
    manifest = json.loads(path.read_bytes())
    for line in manifest.get("rows", []):
        if line.get("row") != row:
            continue
        for need in line["override"].get("needs", []):
            key = need.get("readiness")
            if key and key != readiness.key(operation) and hexadecimal(key, "sha256"):
                prior = receipt_of(key, None, {"jobs": []})
                if prior and prior.get("key") == key and readiness.verified_test_inputs(operation, prior):
                    return prior["operation"]
    return operation


def planned(request: dict, lock: dict) -> list[dict]:
    """Every task of every case, with its operation and that operation's key."""
    out = []
    routes = routed_tasks(request)
    for case in request["cases"]:
        for task in case.get("tasks") or []:
            if routing_stop(routes, case, task):
                continue
            try:
                operation = operation_of(request, case, task, lock)
            except Waiting:
                continue        # asked for once the task that makes what it reads is ready (`waiting_tasks` says which, and why)
            if (task.get("tests") or {}).get("failing"):
                operation = prior_test_operation(request, case, task, operation)
            retained = {}
            ref = next((r for r in lock.get("reuseReceipts", []) if (r["case"],r["task"]) == (case["case"],task["name"])), None)
            if ref:
                retained = {"reused": ref}
                operation = receipt_of(ref["key"], None, {"jobs":[]})["operation"]
            if task["name"] == template.REBUILD and task.get("describes", {}).get("recipe"):
                try:
                    retained = {"verifiedTree":rebuilt_tree(request, case, lock)}
                except Waiting:
                    pass
            out.append({**retained, "case": case["case"], "task": task["name"], "row": f"{case['case']}-{task['name']}", "level": task["level"],
                        "operation": operation, "key": readiness.key(operation), "spec": task})
    return out


def tasks_manifest(request: dict, request_path: str, plan: list[dict]) -> dict:
    """One job a task: it needs the task's readiness, so it waits until a resolution job has made the operation
    ready, and then runs the task's own steps on the prepared inputs with no network. It is the case's first job on
    what was set up, and at the level `tests-run` it is held to evidence of tests that ran."""
    folder, rows = folder_of(request), []
    producing = set()
    for item in plan:
        if item.get("verifiedTree") or item.get("reused"):
            continue
        if item["task"] == template.REBUILD:
            if item["key"] in producing:
                continue
            producing.add(item["key"])
        task, operation = item["spec"], item["operation"]
        out = f"{folder}/out/{item['case']}/{item['task']}"
        consumer = task.get("consumer") or {}
        tests = task.get("tests") if item["level"] == "tests-run" else None
        steps = []
        for n, s in enumerate(task["steps"], 1):
            name = s.get("name") or f"step-{n}"
            scoped = (tests or {}).get("byStep")
            # Older multi-step tasks promised one task total. Their last step sees the collected reports.
            promise = scoped.get(name) if scoped is not None else tests
            if scoped is None and n != len(task["steps"]):
                promise = None
            if promise:
                promise = dict(promise)
                if scoped is None and len(task["steps"]) > 1:
                    promise["aggregate"] = True
                if promise.get("reports"):
                    promise["reports"] = [f"{out}/{pattern}" for pattern in promise["reports"]]
            steps.append({"name":name, "run":f'mkdir -p {out} && export ITL_READINESS_OUT="$PWD/{out}" && {s["run"]}',
                          "phase":"test" if promise else "build", **({"promises":{"tests":promise}} if promise else {}),
                          **({"expectExit":s["expectExit"]} if "expectExit" in s else {})})
        if consumer.get("steps"):
            steps = consumer["steps"]
            if tests and "byStep" in tests:
                for name, required in tests["byStep"].items():
                    named = [s for s in steps if s.get("name") == name]
                    if len(named) != 1 or not named[0].get("promises", {}).get("tests", {}).get("population") == required["population"]:
                        raise Problem(f"{name}: the consumer must run the registered test population")
        rows.append({"row": item["row"], "override": {
            "title": f"{item['case']}: {item['task']} on the prepared inputs", "case": item["case"],
            "description": f"A task of the setup {request['batch']} (request {request_path}), run on what was set up for it: it needs the readiness "
                           f"operation {readiness.FOLDER}/{item['key']}.json at the level {item['level']}, waits until a resolution job has made that "
                           "ready (a fetch run behind the repository door where the operation has one, then the proof with no network), and then "
                           "runs the task's own steps with no network on the base and the bundle the receipt names.",
            "purpose": "test" if item["level"] == "tests-run" else "build",
            "needs": [{"readiness": item["key"]}], "environment": {"network": "none"}, "steps": steps,
            "outputs": consumer.get("outputs") or [f"{out}/{o['path'] if isinstance(o, dict) else o}" for o in operation.get("outputs") or []],
            "resources": consumer.get("resources") or task.get("resources") or operation.get("resources") or {"cpus": 2, "memory": "2G", "duration": "20m"},
            "requires": list(operation.get("requires") or []),
            # A case's own job may have steps that are expected to go on after one failed (a transplant after the two pins).
            **({"stopOnFailure": consumer["stopOnFailure"]} if "stopOnFailure" in consumer else {}),
            "expected": consumer.get("expected") or f"the task runs through with no network on the prepared inputs, at the level {item['level']}"}})
    return batch.family_gate.bind_manifest({"schema": batch.MANIFEST_SCHEMA, "batch": request["batch"], "title": request.get("title") or f"The tasks of the setup {request['batch']}",
            "created": request["created"], "submitted": {"by": request.get("askedBy") or "a setup request"},
            "template": {"labels": {"setup": [request["batch"]]}}, "rows": rows})


# ---------------------------------------------------------------------------------------------------- the record

def shows_ready(receipt: dict, key: str, level: str) -> str | None:
    """Why a document found at a receipt's place does not show its operation ready, or None when it does: it is
    this operation's, at the level asked, its last offline round passed, and it names the bundle that round ran on.
    A file that only says `ready` shows nothing."""
    rounds = receipt.get("rounds") or []
    if receipt.get("key") != key:
        return f"it is the receipt of another operation ({str(receipt.get('key'))[:12]})"
    if receipt.get("level") != level:
        return f"it is at the level {receipt.get('level')}, not {level}"
    if not rounds or rounds[-1].get("result") != "passed":
        return "it records no offline run that passed"
    if not (receipt.get("bundle") or {}).get("digest"):
        return "it names no bundle"
    return None


def template_decisions(item: dict, consumer: dict, folder: str, receipt: dict | None = None) -> dict | None:
    """What the task template decided for a task that is ready, for the record: read from what the task's own job
    wrote on the prepared inputs (`tests-STEP.json`, `artifacts-STEP.json`), and before that job has run, from what
    the task was given. The parent side that became build-only, the agent that was preloaded, the profile settings
    that were applied, the JDK each side was built on, and the conditions of an exact-sources build are decisions
    nobody made by hand, so the record is where a domain agent reads them (VF-097 items 9 to 13)."""
    describes = (item["operation"].get("describes") or {})
    if describes.get("template") != template.SCRIPT:
        return None
    out = f"{folder}/out/{item['case']}/{item['task']}"
    said, may, may_not = {"profile": (describes.get("profile") or {}).get("settings") or [], "fromJob": False}, [], []
    conditions = []      # what a review that uses this setup must say of it, beside the record: `conditions_of`

    def written(name: str) -> tuple[dict | None, bool]:
        raw, _ = output_of(consumer if consumer.get("id") else None, f"{out}/{name}")
        if raw:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed, True
            except ValueError:
                pass
        # Fallback to the verified readiness receipt's offline outputs when the task job is still queued or
        # recorded-elsewhere without local outputs, so per-side decisions are never dropped from setup-record.md.
        for row in ((receipt or {}).get("offline") or {}).get("outputs") or []:
            if row.get("path") != name:
                continue
            if name.startswith("tests-") and (isinstance(row.get("decisions"), dict) or row.get("verdict")):
                return row, False
            if name.startswith("artifacts-") and (isinstance(row.get("exactSources"), dict) or isinstance(row.get("bindingControl"), dict)):
                return row, False
        return None, False

    for side in ("fix", "parent"):
        ran, ran_from_job = written(f"tests-{side}.json")
        decisions = (ran or {}).get("decisions")
        if decisions:
            if ran_from_job:
                said["fromJob"] = True
            else:
                said["fromReceipt"] = True
            said[side] = {k: decisions[k] for k in ("parentSide", "agentPreload", "buildOn", "aliases") if decisions.get(k)}
            said[side]["jdk"] = (decisions.get("jdks") or {}).get(decisions.get("buildOn"), {}).get("version")
            # Every JDK the build was offered, by the release the step read from it before it built on any: the
            # one its toolchain or a claim names is among them as itself (VF-097 item 13), or is an alias, said below.
            offered = {name: (release or {}).get("version") for name, release in (decisions.get("jdks") or {}).items()}
            if offered:
                said[side]["jdks"] = offered
                if not decisions.get("aliases") and len(offered) > 1:
                    may.append(f"at the {side}, the build was offered each JDK as the release it is, checked by the step before anything was built on it: "
                               + ", ".join(sorted(v for v in offered.values() if v)) + ". None was offered as another version.")
            said[side]["profile"] = [row["id"] for row in decisions.get("profile") or [] if row.get("applied")]
            for laid in decisions.get("prepared") or []:
                said[side].setdefault("prepared", []).append({k: laid[k] for k in ("id", "opens", "sha256", "served", "laidAt") if k in laid})
                how = ([f"answered on loopback {laid['served']} time(s) where the build's own task opened {laid['opens']}"] if laid.get("served") else []) \
                    + ([f"laid at {', '.join(laid['laidAt'])}"] if laid.get("laidAt") else [])
                if how:
                    may.append(f"at the {side}, the prepared file {laid['id']} (sha256 {laid['sha256'][:12]}, pinned by the lock) was " + " and ".join(how)
                               + ": the task that fetches it by itself ran as the build has it, on those bytes.")
                if "served" in laid and not laid["served"]:
                    may_not.append(f"at the {side}, the prepared file {laid['id']} was served and the build never asked for {laid['opens']}: "
                                   "nothing shows the task that fetches it ran.")
            if decisions.get("withoutPrepared"):
                said[side]["withoutPrepared"] = decisions["withoutPrepared"]
                may_not.append(f"at the {side}, the case went without the profile's prepared file(s) {', '.join(decisions['withoutPrepared'])}, and their recorded "
                               f"alternative applied ({', '.join(said[side]['profile']) or 'no setting'}): what the task they feed would have done was not done.")
            if decisions.get("runtime"):
                said[side]["runtime"] = decisions["runtime"]
                may.append(f"at the {side}, the runtime closure was kept: " + "; ".join(
                    f"{module}: {scope['entries']} entries" + (f", with the sibling jar(s) {', '.join(scope['siblings'])}" if scope.get("siblings") else "")
                    for module, scope in sorted(decisions["runtime"].items()))
                    + f". A caller's class path is made from the receipt (`python3 jobs/classpath.py write {item['key'][:12]} --module MODULE`), not by hand.")
            off = decisions.get("verificationOff")
            if off:
                said[side]["verificationOff"] = off
                conditions.append({"kind": "verification-off", "side": side, "by": off.get("by") or [],
                                   "what": f"the project's own verification of its inputs was turned off ({' '.join(off.get('flags') or [])})"})
                may_not.append(f"at the {side}, the project's own verification of its inputs was turned off ({' '.join(off.get('flags') or [])}; setting "
                               f"{', '.join(off.get('by') or [])}): the build did not check its dependencies' checksums or signatures, and no claim may say it did.")
            edits = decisions.get("preparation") or {}
            if edits.get("modified"):
                said[side]["preparation"] = edits
                conditions.append({"kind": "build-edited", "side": side, "by": edits.get("by") or [],
                                   "what": f"the build ran on a tree that differs from the pin: {', '.join(edits['modified'])} changed before the build"})
                may_not.append(f"at the {side}, the build ran on a tree that differs from the pin: {', '.join(edits['modified'])} changed before the build "
                               f"(setting {', '.join(edits.get('by') or [])}). No claim may rest on this build about what those files decide.")
            if decisions.get("specNotTheOperations"):
                may_not.append(f"at the {side}: {decisions['specNotTheOperations']}")
            parent = decisions.get("parentSide") or {}
            if parent.get("mode") == "build-only":
                may_not.append(f"its parent side is build-only, decided by the task template and not set by hand: {parent.get('said')}. No test ran at the "
                               "parent; the transplant step is what runs the fix's tests on the parent's code.")
            loaded = decisions.get("agentPreload") or {}
            if loaded.get("jvms"):
                may.append(f"at the {side}, Byte Buddy's agent ({', '.join(a['jar'] for a in loaded.get('agents') or [])}) was loaded at the start of "
                           f"{loaded['jvms']} test JVM(s), by the task template: the build's own argLine was not changed.")
            for alias in decisions.get("aliases") or []:
                may_not.append(f"at the {side}, the JDK {alias.get('jdk')} was offered to the build as version {alias.get('offeredAs')} (judgment "
                               f"J{alias.get('judgment')}): it was not built on the JDK its toolchain names.")
            if decisions.get("skippedIntegrationTests"):
                said[side]["skippedIntegrationTests"] = decisions["skippedIntegrationTests"]
                may_not.append(f"at the {side}, Surefire-excluded integration test(s) were skipped from unit runs: "
                               + ", ".join(f"{r['class']} ({r['marker']})" for r in decisions["skippedIntegrationTests"]) + ".")
        built, built_from_job = written(f"artifacts-{side}.json")
        exact = (built or {}).get("exactSources")
        if exact:
            if built_from_job:
                said["fromJob"] = True
            else:
                said["fromReceipt"] = True
            if exact.get("evidenceClass"):
                said.setdefault(side, {})["evidenceClass"] = exact["evidenceClass"]
            label = "source-subset" if exact.get("evidenceClass") == "source-subset" else "exact-sources"
            for condition in exact.get("conditions") or []:
                may_not.append(f"its {side} is a {label} build: {condition}." if label == "source-subset" else f"its {side} is an exact-sources build: {condition}.")
        # The job built the pin again. Its archives against the ones the resolution's offline run built, which the
        # receipt records at both levels: the same bytes, or the same entries whatever their times and order.
        proved = next((row.get("archives") for row in ((receipt or {}).get("offline") or {}).get("outputs") or [] if row.get("path") == f"artifacts-{side}.json"), None)
        if built and built_from_job and proved is not None:
            try:
                # (A long list of entries is named by its digest in the receipt; where the two builds differ, the
                # entries that do are named from the list in this machine's store, or the reason says it is not here.)
                bound = archives.bind({row["name"]: row for row in proved}, archives.rows_of(built), records=readiness.list_folders(entry_store(), ROOT))
            except ValueError as e:
                bound = {"bound": False, "archives": 0, "levels": {}, "unbound": [{"name": "?", "why": str(e)}]}
            said.setdefault(side, {})["binding"] = {"bound": bound["bound"], "archives": bound["archives"], "levels": bound["levels"],
                                                    **({"unbound": [{"name": u["name"], "why": u["why"]} for u in bound["unbound"]]} if bound["unbound"] else {})}
            if bound["bound"]:
                may.append(f"the job's build of the {side} is bound to the build its resolution proved: {bound['levels'].get('archive', 0)} archive(s) by their bytes, "
                           f"{bound['levels'].get('entries', 0)} by their entries (the same names with the same contents, whatever their times and order).")
            else:
                may_not.append(f"the job's build of the {side} is not the build its resolution proved: "
                               + "; ".join(f"{u['name']}: {u['why']}" for u in bound["unbound"][:4]) + ".")
        control = (built or {}).get("bindingControl")
        if control:
            said.setdefault(side, {})["bindingControl"] = {k: control[k] for k in ("archive", "entry", "repacked", "changed", "holds")}
            if not control["holds"]:
                may_not.append(f"at the {side}, the control of the entry-level comparison did not hold on {control['archive']}: nothing is bound by entries here.")
    trans, trans_from_job = written("tests-transplant.json")
    if isinstance(trans, dict) and trans.get("verdict"):
        if trans_from_job:
            said["fromJob"] = True
        else:
            said["fromReceipt"] = True
        verdict = trans["verdict"]
        discriminates = verdict == "fails"
        failing = list(trans.get("failing") or [])
        said["transplant"] = {
            "verdict": verdict,
            "tests": int(trans.get("tests") or 0),
            "failures": int(trans.get("failures") or 0),
            "errors": int(trans.get("errors") or 0),
            "skipped": int(trans.get("skipped") or 0),
            "failing": failing,
            "upstreamTestDiscrimination": discriminates,
        }
        said["upstreamTestDiscrimination"] = discriminates
        if verdict == "fails":
            may.append(f"landed tests transplanted onto the parent code failed ({len(failing)} failing out of {said['transplant']['tests']} test(s)): "
                       "upstream test discrimination confirmed.")
        elif verdict == "passes":
            may_not.append(f"landed tests transplanted onto the parent code passed ({said['transplant']['tests']} test(s), 0 failing): "
                           "the landed test(s) alone do not discriminate fix from parent.")
        else:
            may_not.append(f"landed tests transplanted onto the parent code did not build (buildExit={trans.get('buildExit')}): "
                           "upstream test discrimination is not established by transplant alone.")
    # (The case's own settings are listed with the profile's under the id `this-case`: they are no profile's, and a
    # record that said "it starts from the build profile of X (this-case)" named a file that did not exist.)
    profiled = [name for name in said["profile"] if name != "this-case"]
    if profiled:
        may.append(f"it starts from the build profile of {(describes.get('profile') or {}).get('repository')} ({', '.join(profiled)}); "
                   + ("each side's record says which of its settings applied to that tree." if (said["fromJob"] or said.get("fromReceipt")) else "which of its settings apply to a tree is decided by the step."))
    if "this-case" in said["profile"]:
        may.append("it is given a setting of its own by the request (`this-case`), beside what the repository's profile holds.")
    return {"said": said, "may": may, "mayNot": may_not, "conditions": conditions}


def rebuilt_manifest(request, case, lock, tree):
    chosen = rebuild_choices(case, lock)
    inputs = []
    for spec in case["rebuild"]:
        source = source_of(request, spec["source"])
        inputs.append({"repository": storage.project_id(source["url"]), "commit": chosen[spec["source"]]["commit"],
                       "substitutesFor": [f"{gav}:{spec['version']}" for gav in spec["provides"]],
                       "recipe": {"tool": spec.get("tool","maven"), "phase": "publishToMavenLocal" if spec.get("tool") == "gradle" else "install", "skipTests": True,
                                  "flags": spec.get("flags", []), "script": "jobs/rebuild.py",
                                  "scriptSha256": readiness.digest(HERE / "rebuild.py")}})
    return {"schema": "proof-rebuilt-input/v1", "access": "ordinary", "kind": "rebuilt-input",
            "outputDigest": tree["sha256"], "readiness": tree["key"], "inputs": inputs,
            "qualification": "Built from the recorded repositories as a substitute for the historical artifacts."}


def rebuilt_conditions(item: dict) -> tuple[list[dict], list[str]]:
    """What a task that reads rebuilt inputs must say wherever it is used: the conditions of the record's row, and
    the lines a domain agent may not rely on more than."""
    rebuilt = (item["operation"].get("describes") or {}).get("rebuilt")
    if not rebuilt:
        return [], []
    inputs = ", ".join(f"{i['source']} at {i['commit'][:12]} ({i['version']})" for i in rebuilt.get("inputs") or [])
    what = (f"an unreleased input is a reconstruction: {inputs}, rebuilt from the input's own repository at the revision chosen by the rule "
            f"({rebuilt.get('rule')}), and laid as the tree {str(rebuilt.get('tree'))[:12]}")
    return ([{"kind": "reconstructed-input", **({"manifest": rebuilt["manifest"]} if rebuilt.get("manifest") else {}), "side": "both", "by": [f"receipt {str(rebuilt.get('receipt'))[:12]}"], "what": what}],
            [f"{what}. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the "
             "exact bytes of those inputs rests on the reconstruction, and says so."])


def unprofiled(request: dict, view: dict | None = None, lock: dict | None = None) -> list[dict]:
    """What made a task of this setup ready and is in no build profile: a case's own setting (`set`) that the
    repository's profile does not hold, and a resolution that was given more memory than the task states. Each is a
    fact about the repository that the next setup of the project would find again from a withheld log
    (verification-intake-fast-follow-10 fixed Caffeine, Spring Boot and Micronaut Core so, and the settings stayed
    in one case's record). The record flags them until the profile holds them."""
    rows = []
    for case in request["cases"]:
        try:
            options = template.options_of(case)
        except template.Problem:
            options = None
        if options is None:
            continue
        repository = template.repository_of(next((s.get("url") or "" for s in request["sources"] if s["name"] == case["source"]), ""))
        where = f"jobs/profiles/{repository}.json" if repository else None
        try:
            profile = template.profile_of(repository)
        except template.Problem:
            profile = {"settings": []}
        lacking = template.holds(profile, options.get("set") or {})
        for name in ("base", "tool", "jdk"):
            if options.get(name) and options[name] != profile.get(name):
                lacking.append(f"{name}: {options[name]}")
        known = set(profile.get("repositories",[])) | set(request.get("resolveFrom",[]))
        for url in case.get("operation",{}).get("repositories",[]):
            if url not in known:
                lacking.append(f"repositories: {url}")
        for row in case.get("rebuild",[]):
            source = source_of(request,row["source"])
            repo = template.repository_of(source.get("url"))
            if repo and not any(r["repository"] == "github.com/"+repo and set(row.get("provides",[])) <= set(r["provides"])
                                for r in profile.get("inputRepositories",[])):
                lacking.append(f"inputRepositories: {repo}")
        if lacking:
            rows.append({"case": case["case"], "repository": repository, "profile": where, "kind": "setting", "lacking": lacking,
                         **({"why": one_line(options["why"])} if options.get("why") else {}), "revisions": sorted((case.get("revisions") or {}).values())})
    # A resolution asked for again with more than its task states: the job that made the receipt, against the operation.
    if view and lock and lock.get("state") == "pinned":
        import pipeline as runner
        jobs = {job["id"]: job for job in view.get("jobs") or []}
        requests = {r["key"]: r for r in view.get("readiness") or []}
        for item in planned(request, lock):
            stated = (item["operation"].get("resources") or {})
            for resolver in reversed((requests.get(item["key"]) or {}).get("resolvers") or []):
                row = jobs.get(resolver) or {}
                raw = None
                if row.get("path"):
                    try:
                        raw = (ROOT / row["path"]).read_bytes()
                    except OSError:
                        raw = shown(row.get("source") or "", row["path"]) if row.get("source") else None
                # The cap a job runs under: the one it states, else one and a half times its estimate (pipeline.py, `plan`).
                cap = lambda r: runner.parse_bytes(r["memoryLimit"]) if r.get("memoryLimit") else int(1.5 * runner.parse_bytes(r.get("memory") or 0))      # noqa: E731
                try:
                    given = (json.loads(raw).get("resources") or {}) if raw else {}
                    more = {k: given[k] for k in ("memory", "memoryLimit") if given.get(k)} if given and cap(given) > cap(stated) else {}
                except (ValueError, AttributeError):
                    more = {}
                if more:
                    case = next(c for c in request["cases"] if c["case"] == item["case"])
                    repository = template.repository_of(next((s.get("url") or "" for s in request["sources"] if s["name"] == case["source"]), ""))
                    rows.append({"case": item["case"], "task": item["task"], "repository": repository, "kind": "resources",
                                 "profile": f"jobs/profiles/{repository}.json" if repository else None,
                                 "lacking": [f"resources: the resolution {resolver} was given {', '.join(f'{k} {v}' for k, v in sorted(more.items()))}, "
                                             f"and the task states {json.dumps({k: stated.get(k) for k in ('memory', 'memoryLimit') if stated.get(k)}, sort_keys=True)}"]})
                break
    return rows


def receipt_of(key: str, entry: dict | None, view: dict) -> dict | None:
    """A request's receipt: as its resolution job wrote it, wherever that job's result is recorded (held to the
    digest the result gives it); else the file in this working copy; else in this machine's store."""
    def opened(doc):
        if not doc.get("metadata"):
            return doc
        import replay_storage
        return replay_storage.full_readiness(doc, storage.configured(), storage.worker_access(batch.assembly_records.worker(ROOT)))

    jobs = {job["id"]: job for job in view["jobs"]}
    for resolver in reversed((entry or {}).get("resolvers") or []):
        raw, _ = output_of(settled_job(jobs.get(resolver), view), f"{readiness.FOLDER}/receipts/{key}.json")
        if raw is not None:
            return opened(json.loads(raw))
    here = ROOT / readiness.FOLDER / "receipts" / f"{key}.json"
    try:
        return opened(json.loads(here.read_text()))
    except (OSError, ValueError):
        pass
    try:
        import pipeline as runner
        config = runner.load_config()["runner"]
        return readiness.Store(os.environ.get("ITL_READINESS_STORE") or config["readiness_dir"], storage.Router.from_runner(config),
                               storage.worker_access(batch.assembly_records.worker(ROOT))).receipt(key)
    except Exception:  # noqa: BLE001  (a machine with no store has no receipt there)
        return None


# ------------------------------------------------------------------------------- a plan's tasks and what serves them
#
# A Proof Workflow case has a plan (`plan.json` beside the comparison its case names), and the plan looks its tasks
# up by name: `route.setupTask`, and `environments.ROLE.task` for each role. Until 2026-12-04 nothing a setup read
# said so. Three of twelve setups of one wave served the plan's `caller-runtime` as the template's `landed-tests`,
# said so in prose, landed as complete, and were refused by the proof stage, which matched names (VF-108). A setup
# now accounts for every task the plan names, in one of three ways the tools read: a task of that name (`expand`
# writes it), a mapping to another task whose receipt meets what the plan's role needs (`map`), or a revision of
# the plan that names the task the setup prepared (llm-dlc/tools/project_plan.py). `plan_coverage` is the one rule,
# read by `record` (what the setup agent sees), by the handoff a setup's landing writes and by the proof stage's gate.

# What a role needs of the task that serves it: the least level, tests that ran for the role that runs them, and
# for an executable route what the worker reads from the task. A task of the plan's own name is held to these by
# its receipt as a mapped one is (role_needs says which of them, and for which task the runtime closure is asked).
ROLE_LEVELS = {"compile": "builds", "upstream-test": "tests-run", "observation": "builds", "checker": "builds", "route": "builds"}
MAPPING = "itl-setup-task-mapping/v1"
SIDES = ("fix", "parent")


def plan_of(case: dict) -> dict | None:
    """The plan in force for a case of the Proof Workflow: `plan.json` beside the comparison the case names, which
    is the plan's latest revision. None for a case that names no comparison, or that has no plan yet."""
    comparison = case.get("comparison")
    if not isinstance(comparison, str) or not inside(comparison):
        return None
    try:
        plan = json.loads((ROOT / Path(comparison).parent / "plan.json").read_text())
    except (OSError, ValueError):
        return None
    return plan if isinstance(plan, dict) else None


def plan_tasks(plan: dict) -> dict[str, list[str]]:
    """Every task a plan names, with the roles that name it: `route.setupTask` (the role `route`: the task whose
    build the proof job runs on) and each `environments.ROLE.task`. A role that selects another setup
    (`environments.ROLE.setup`) is that setup's to serve, and is left out."""
    named: dict[str, list[str]] = {}
    route = plan.get("route") if isinstance(plan.get("route"), dict) else {}
    if isinstance(route.get("setupTask"), str) and route["setupTask"]:
        named.setdefault(route["setupTask"], []).append("route")
    environments = plan.get("environments") if isinstance(plan.get("environments"), dict) else {}
    for role, need in environments.items():
        if isinstance(need, dict) and isinstance(need.get("task"), str) and need["task"] and not need.get("setup"):
            named.setdefault(need["task"], []).append(role)
    return named


def role_needs(plan: dict, role: str) -> dict:
    """What a role of this plan needs of the task that serves it. The level, the tests and the inventories are asked
    of every task, under the plan's own name or another. The runtime closure is asked of a task that serves the
    role under another name, of a name a revision gave the plan and of the copy `expand` writes under the plan's
    name (`plan_coverage`, HELD and COPIES), and only where the route names a module: the proof job then takes the
    caller's class path from the task's receipt (project_worker.py). A task written for the plan under its own name
    is not asked for it: its caller may list its own class path, and recorded cases with a module do."""
    route = plan.get("route") if isinstance(plan.get("route"), dict) else {}
    kind = route.get("kind")
    executable = kind in ("public-comparison", "numbered-target")
    return {"level": ROLE_LEVELS.get(role, "builds"), "tests": role == "upstream-test",
            "inventories": executable and role in ("observation", "checker", "route"),
            "runtime": kind == "public-comparison" and role in ("observation", "route") and bool(route.get("module"))}


def needed_by_every_claim(plan: dict) -> set[str]:
    """The roles without which the proof stage admits no claim of this plan, as its gate decides it
    (project_environment.admission): the route's task, and each role that every claim requires (a claim that names
    no roles requires every environment; an executable route adds the observation, a numbered target the checker;
    and a claim requires what its control requires, since the gate blocks a claim whose control is blocked)."""
    route = plan.get("route") if isinstance(plan.get("route"), dict) else {}
    environments = plan.get("environments") if isinstance(plan.get("environments"), dict) else {}
    kind = route.get("kind")
    needs, control = {}, {}
    for i, claim in enumerate(plan.get("claims") or []):
        if not isinstance(claim, dict):
            continue
        roles = claim.get("requiresRoles")
        roles = set(roles) if isinstance(roles, list) else set(environments)
        if kind in ("public-comparison", "numbered-target"):
            roles |= {"observation"} | ({"checker"} if kind == "numbered-target" else set())
        needs[claim.get("id", i)] = roles
        control[claim.get("id", i)] = claim.get("control")
    # A claim whose control is blocked is blocked with it (project_environment.with_control_stops): what its
    # control needs, it needs, and so on along the chain.
    moved = True
    while moved:
        moved = False
        for claim, roles in needs.items():
            more = needs.get(control.get(claim), set()) - roles
            if more:
                roles |= more
                moved = True
    every = None
    for roles in needs.values():
        every = set(roles) if every is None else every & roles
    return {"route"} | (every or set())


def plan_pins(plan: dict | None) -> list[dict]:
    """The runtimes a plan pins, one row a role: `environments.ROLE` with a `match` (`exact`: one release, as its
    `release` file states it; `compatible`: a feature version) and a `version`. A role that selects another setup
    (`environments.ROLE.setup`) is that setup's to serve, and is left out, as `plan_tasks` leaves it out. Until
    2026-12-06 nothing a setup read said these: Reactor Core #3707's plan pinned its caller and its checker to
    21.0.13+9-LTS, its setup built on JDK 8, and the proof stage's gate was the first to compare the two."""
    environments = plan.get("environments") if isinstance(plan, dict) and isinstance(plan.get("environments"), dict) else {}
    rows = []
    for role, need in environments.items():
        if not isinstance(need, dict) or need.get("setup") or need.get("match") not in ("exact", "compatible"):
            continue
        feature = parse_jdk_release(need.get("version"))
        if not feature:
            continue
        rows.append({"role": role, "task": need.get("task"), "match": need["match"], "version": need["version"], "feature": feature,
                     **{k: need[k] for k in ("vendor", "treeSha256", "jdkId") if need.get(k)}})
    return rows


def with_plan_pins(case: dict, plan: dict | None) -> dict:
    """CASE carrying what its plan pins (`planPins`), or without the key where the plan pins nothing. The pins are
    read from the plan at every `expand`: a revised plan replaces them and a dropped pin is gone. Nothing else of
    the case is written from them: the template is given the exact releases when it is asked (`for_template`), so
    a release the plan pinned is never left behind in the case's own `jdkExact`, where it could not be told from
    one a person wrote."""
    pins = plan_pins(plan)
    return {**case, "planPins": pins} if pins else {k: v for k, v in case.items() if k != "planPins"}


def for_template(case: dict) -> dict:
    """CASE as the task template is given it: each release its plan pins exactly (`planPins`) is one of the
    template's (`jdkExact`), beside those the case names itself. The template then makes that JDK one of the
    case's tools, the lock pins its tree, and every task of the case holds it, so the handoff a setup's landing
    writes can select it for the role (llm-dlc/tools/project_evidence.py). Raises where two exact pins, or a pin
    and the case's own `jdkExact`, name different releases without a distinct jdkId for each."""
    said = case.get("template")
    pins = [pin for pin in case.get("planPins") or [] if isinstance(pin, dict) and pin.get("match") in ("exact", "compatible")]
    if said is None or not pins:
        return case
    options = {"task": said} if isinstance(said, str) else dict(said)
    own = {str(k): v for k, v in (options.get("jdkExact") or {}).items()}
    exact, by = dict(own), {}
    named = {}
    features = set()
    plain = normalize_jdk_release
    for pin in pins:
        feature = str(pin["feature"])
        if pin.get("jdkId"):
            ident = pin["jdkId"].removeprefix("tool:")
            if pin["role"] == "compile":
                options["buildJdkId"] = ident
            value = {"feature": pin["feature"], **({"version": pin["version"]} if pin["match"] == "exact" else {}),
                     **{k:pin[k] for k in ("vendor", "treeSha256") if pin.get(k)}}
            if ident in named and named[ident] != value:
                raise Problem(f"case {case['case']}: {ident} identifies conflicting JDKs")
            named[ident] = value
            continue
        if pin["match"] == "compatible":
            features.add(pin["feature"])
            continue
        if feature in exact and plain(exact[feature]) != plain(pin["version"]):
            other = (f"its plan pins the role `{by[feature]}` to {exact[feature]}: the plan names two releases of JDK {feature}, and one case holds one. "
                     "Revise the plan (`project_plan.py revise`) so that the roles agree" if feature in by else
                     f"the case's own template names {exact[feature]} for JDK {feature} (`jdkExact`): one case holds one release of a feature version. "
                     "Take that release out of the case's template, or revise the plan (`project_plan.py revise`)")
            raise Problem(f"case {case['case']}: its plan pins the role `{pin['role']}` to JDK {pin['version']} (exact), and {other}")
        if feature not in exact:
            exact[feature], by[feature] = pin["version"], pin["role"]
    if named:
        options["jdkById"] = named
    if features:
        options["jdkFeatures"] = sorted(features)
    if exact != own:
        options["jdkExact"] = exact
    return {**case, "template": options} if named or features or exact != own else case


def release_falls_short(need: dict, entry: dict) -> str | None:
    """Why the JDK of a lock's ENTRY is not the runtime NEED pins (a role of a plan), or None: the comparison the
    proof stage's gate makes (project_environment.qualify), in the gate's own words."""
    release = entry.get("release") or {}
    actual = release.get("JAVA_RUNTIME_VERSION", release.get("JAVA_VERSION")) or ""
    met = matches_release(actual, need["version"], need["match"])
    if not met or need.get("vendor", release.get("IMPLEMENTOR")) != release.get("IMPLEMENTOR"):
        return f"needs {need['version']} ({need['match']}), prepared {actual} from {release.get('IMPLEMENTOR')}"
    if need.get("treeSha256") and need["treeSha256"] != (entry.get("tree") or {}).get("sha256"):
        return "the prepared JDK tree digest differs"
    return None


def runtime_stops(plan: dict, case: dict, lock: dict, ready: dict, serves) -> list[dict]:
    """What a plan pins of a role's runtime that this setup has not prepared: one row a role, {"role", "task",
    "needs", "why"}, empty when every pin is met. READY: the case's ready tasks by name, each with the lock
    entries its operation holds (`lock`); SERVES: the mappings the setup recorded.

    It reads the lock as the handoff and the gate will (project_evidence.handoff, project_environment.qualify), so
    that a setup learns of a mismatch from `record`, while its agent is at work, and not from the gate. The JDK a
    role runs on is:
    - for the observation and the checker, the launcher's: the JDK the launcher's `jdkId` names, else the one its
      release or feature selects among the JDKs its task holds (the build's own first), else the build's. A `jdkId` of
      theirs that names another JDK is refused by the handoff, in the words used here;
    - for the compiler and the upstream tests, the JDK the role's own `jdkId` names (the handoff reads such a role
      by a handoff of its own), else the build's.
    A role that names a `jdkId` is met only where its task holds that JDK. Several held trees of the release an
    exact pin names, none of them the build's, stop the handoff as a whole, and are said once, as the gate says
    them. A role whose task is not ready is the coverage's to report (plan_coverage), not this function's."""
    environments = plan.get("environments") if isinstance(plan.get("environments"), dict) else {}
    mapped = {m["planTask"]: m["task"] for m in serves or [] if isinstance(m, dict) and m.get("planTask")}
    served = lambda name: name if name in ready else mapped.get(name, name)          # noqa: E731
    stops = []
    # Any non-external environment whose task is ready must declare `match` and `version`: otherwise
    # project_environment.qualify() refuses it at landing (Jackson Core #1847).
    for role, need in environments.items():
        if not isinstance(need, dict) or need.get("setup"):
            continue
        task = served(need.get("task"))
        if task not in ready:
            continue
        mode, wanted = need.get("match"), need.get("version")
        feature = re.match(r"(?:1\.)?(\d+)", wanted) if isinstance(wanted, str) else None
        if mode not in ("exact", "compatible") or not feature:
            stops.append({"role": role, "task": task, "needs": {k: need[k] for k in ("match", "version", "vendor") if k in need},
                          "why": f"{role}: declare an exact build or compatible feature release. The plan pins no JDK (`match` and `version`) "
                                 "for this role; revise the plan (`project_plan.py revise`) before landing setup"})
    pins = {pin["role"]: pin for pin in plan_pins(plan)}
    if not pins:
        return stops
    jdks = {e["id"]: e for e in lock.get("entries") or [] if e.get("kind") == "jdk"}
    build_id = "tool:" + str(case.get("jdk") or "")
    holds = lambda name: (ready.get(served(name)) or {}).get("lock") or []           # noqa: E731
    needs = lambda pin: {k: pin[k] for k in ("match", "version", "vendor", "treeSha256", "jdkId") if k in pin}      # noqa: E731

    launcher = environments.get("observation") or environments.get("checker") or {}
    launcher = launcher if isinstance(launcher, dict) else {}
    launching = "observation" if environments.get("observation") else "checker"
    selected = launcher.get("jdkId")
    if not selected and launcher.get("match") in ("exact", "compatible") and isinstance(launcher.get("version"), str) and served(launcher.get("task")) in ready:
        # As project_environment.exact_task_jdk resolves it: the trees of the release among those the task holds.
        fits = sorted(ident for ident, entry in jdks.items() if ident in holds(launcher.get("task"))
                      and not release_falls_short(launcher, entry))
        if build_id not in fits and len(fits) > 1:
            return [*stops, {"role": launching, "task": served(launcher.get("task")), "needs": needs(pins.get(launching) or launcher),
                             "why": f"{launcher.get('task')}: multiple pinned JDKs match {launcher['version']}: {', '.join(fits)}. Select a jdkId or treeSha256."}]
        selected = build_id if build_id in fits else fits[0] if fits else None
    selected = selected or build_id
    apart = selected != build_id and build_id in jdks                   # the handoff then names the build's JDK beside the launcher's
    for role, pin in pins.items():
        task = served(pin.get("task"))
        if task not in ready:
            continue
        own = pin.get("jdkId")
        why = None
        if role in ("observation", "checker"):
            ident = selected
            if own and own != selected:
                why = "the observation and checker must use the job's original deployment JDK"
        else:
            ident = own or (build_id if apart else selected)
        entry = jdks.get(ident)
        if entry is None and not why:
            continue                # a case whose lock pins no JDK for the role: the handoff says so itself ("setup must pin the installed JDK")
        why = why or release_falls_short(pin, entry)
        if not why and own and own not in holds(pin.get("task")):
            why = "the readiness task did not include the selected toolchain"
        if why:
            held = sorted(i.removeprefix("tool:") for i in holds(pin.get("task")) if i in jdks)
            stops.append({"role": role, "task": task, "needs": needs(pin),
                          "why": f"{role}: {why}. The plan pins the JDK this role runs on, and the task `{task}` holds "
                                 f"{', '.join(f'`{j}`' for j in held) or 'no JDK'}. " +
                                 ("Make the pinned release one of the case's tools (`setup.py expand` takes an exact pin from the plan; then pin and run the task again), "
                                  if pin["match"] == "exact" else
                                  "Build on that feature version (the template's `jdk`), or have the plan pin the release exactly so that it is held beside the build's, ")
                                 + "or revise the plan (`project_plan.py revise`)"})
    return stops


def inventories_in(receipt: dict) -> dict:
    """The receipt's record of the archives a task built, a side: the rows of `offline.outputs` that are an
    inventory (`artifacts-SIDE.json`), or one `deployment.json` that holds both."""
    outputs = [o for o in ((receipt or {}).get("offline") or {}).get("outputs") or [] if isinstance(o, dict)]
    both = next((o for o in outputs if str(o.get("path", "")).endswith("deployment.json")), None)
    return {side: next((o for o in outputs if str(o.get("path", "")).endswith(f"artifacts-{side}.json")), both) for side in SIDES}


def falls_short(receipt: dict | None, key: str, needs: dict) -> str | None:
    """What a readiness receipt lacks for a role, or None: read from the receipt itself, never from what a setup
    says of it. The receipt is this operation's, ready, with an offline run that passed; its level is the role's at
    least; where the role runs tests, it shows tests that executed; where the role reads the build, it records what
    each side built; and where the role observes a public caller, it keeps each side's runtime closure."""
    if not isinstance(receipt, dict) or receipt.get("state") != "ready":
        return "it has no ready receipt"
    unshown = shows_ready(receipt, key, receipt.get("level"))
    if unshown:
        return unshown
    if receipt["level"] not in readiness.LEVELS or readiness.LEVELS.index(receipt["level"]) < readiness.LEVELS.index(needs["level"]):
        return f"its receipt is at the level `{receipt['level']}`, and the role needs `{needs['level']}`"
    if needs.get("tests") and not int(((receipt.get("offline") or {}).get("evidence") or {}).get("executed") or 0) >= 1:
        return "its receipt shows no test that executed, which the role needs"
    recorded = inventories_in(receipt)
    if needs.get("inventories"):
        lacking = [side for side in SIDES if not recorded[side]]
        if lacking:
            return f"its receipt records no inventory of what was built at the {' and the '.join(lacking)} (`artifacts-SIDE.json`), which the role reads"
    if needs.get("runtime"):
        lacking = [side for side in SIDES if not (recorded[side] or {}).get("runtime")]
        if lacking:
            return (f"its receipt keeps no runtime closure at the {' and the '.join(lacking)}, which an observation of a public caller needs "
                    "(the task template's `runtime` option)")
    return None


def mapping_unrecorded(folder, case: str, mapping: dict) -> str | None:
    """Why a mapping of a setup's request (`serves`) is not one `setup.py map` recorded, or None. The command keeps
    each mapping as a record of its own under its digest (`task-mappings/DIGEST.json` in the setup's FOLDER), and
    the request's entry names it. A `serves` entry typed into the request, or into a handoff, has no such record:
    the handoff and the proof stage's gate take none without it. What the record says (the case, both task names,
    who, why, when) is what the entry says."""
    import immutable
    said = f"the mapping of the plan's task `{mapping.get('planTask')}` to `{mapping.get('task')}`"
    event = mapping.get("event")
    if not isinstance(event, str) or not re.fullmatch(r"[0-9a-f]{64}", event):
        return f"{said} names no record of its own: `setup.py map` writes one, and a mapping is taken only with it"
    path = Path(folder) / "task-mappings" / f"{event}.json"
    try:
        raw = path.read_bytes()
        document = json.loads(raw)
    except (OSError, ValueError):
        return f"{said} names a record that is not there (`task-mappings/{event[:12]}….json` beside the setup's request)"
    if immutable.digest(raw) != event or document.get("schema") != MAPPING or document.get("case") != case \
            or any(document.get(k) != mapping.get(k) for k in ("planTask", "task", "by", "why", "at")):
        return f"{said} differs from its record (`task-mappings/{event[:12]}….json`)"
    return None


def copies_of(case: dict) -> set[str]:
    """The tasks of a request's case that `expand` wrote as the task template's step under a name the plan looks it
    up by (plan_task, `describes.fromPlan`). Each is held to the plan's role as a mapping to the template's task
    would be: it is that task under another name."""
    return {t["name"] for t in case.get("tasks") or [] if isinstance(t, dict) and isinstance(t.get("describes"), dict) and t["describes"].get("fromPlan")}


def revision_named(directory) -> set[str]:
    """The task names that a revision gave the plan in DIRECTORY (`plan-revisions/N.json`, its changes of the kind
    `task`: llm-dlc/tools/project_plan.py). A plan revised to name the task a setup prepared is held to the same
    check as a mapping to it: the task's receipt meets what the plan's role needs."""
    # Read from the two plans, never from what a revision's record says it changed: a name is a revision's when a
    # role names it in the plan in force that did not name it in the plan as frozen. (A record that called a rename
    # something else, or a role dropped in one revision and added back under another task in the next, gave nothing.)
    kept = Path(directory, "plan-revisions", "frozen.json")
    try:
        frozen, current = plan_tasks(json.loads(kept.read_text())), plan_tasks(json.loads(Path(directory, "plan.json").read_text()))
    except (OSError, ValueError, AttributeError):
        return set()
    return {name for name, roles in current.items() if any(role not in frozen.get(name, []) for role in roles)}


def plan_coverage(plan: dict, ready: dict, asked, serves, receipt_for, held=frozenset(), reasons=None, copies=frozenset()) -> list[dict]:
    """How a setup accounts for each task its plan names: one row a task, with its `state`.

    `ready`: the setup's ready tasks by name, each {"key", "level"}; `asked`: the names of the tasks the request has
    for the case; `serves`: the mappings the setup recorded ({"planTask", "task", ...}); `receipt_for(key)`: the
    receipt of an operation, or None; `held`: the names a revision gave the plan (revision_named); `reasons`: why a
    task that was asked for is not ready, by its name (the record's own words); `copies`: the names `expand` wrote
    as the template's step under the plan's name (copies_of). A task is `ready` under the plan's own name when its receipt meets what every role that
    names it needs; `mapped` to another task whose receipt does; `withheld` when the request asks for it under its
    name and it is not ready, or it is ready and falls short of a role (the record says why, and the proof stage
    withholds the claims that need it); `insufficient` when it is mapped to a task that is not ready or whose
    receipt falls short, is a name the plan was revised to and falls short, or is ready with no record of what it
    built where a role reads that; and `missing` when the setup has no task of that name and no mapping.

    A setup cannot land as complete with a `missing` or an `insufficient` row, nor with a `withheld` one that the
    proof stage could admit no claim without (`blocksEveryClaim`: the route's task, a role every claim requires).
    Such a setup used to land, and the gate then refused every claim, which is how VF-108 went. `why` says the
    names, the role and what is lacking. A role that some claims do without keeps the exemption: the setup lands,
    and the gate withholds the claims that need it."""
    mapped = {m["planTask"]: m for m in serves or [] if isinstance(m, dict) and m.get("planTask")}
    critical = needed_by_every_claim(plan)
    rows = []
    for name, roles in plan_tasks(plan).items():
        row = {"planTask": name, "roles": roles}
        said = ", ".join(f"`{r}`" for r in roles)
        vital = sorted(set(roles) & critical)
        every = (f": the proof stage admits no claim of the plan without it (it serves {', '.join(f'`{r}`' for r in vital)}), so the setup is not "
                 "complete. Make it ready, map the name to a ready task that meets the role (`setup.py map`), or revise the plan (`project_plan.py revise`)")
        if name in ready:
            receipt = receipt_for(ready[name]["key"])
            reads = isinstance(receipt, dict) and any(role_needs(plan, role)["inventories"] for role in roles)
            lacking = [side for side in SIDES if not inventories_in(receipt)[side]] if reads else []
            # Under the plan's own name a task is held to each role by its receipt, as a mapped one is: its level,
            # the tests it ran, what it built; and a caller's runtime closure where the name is a revision's or the
            # task is `expand`'s copy (role_needs). Until the review of 2026-12-04 only a mapping and a revised name
            # were held to anything, and the copy `expand` writes under the plan's name was held to nothing.
            whole = name in held or name in copies
            short = next((f"{role}: {why}" for role in roles if (isinstance(receipt, dict) or name in held)
                          and (why := falls_short(receipt, ready[name]["key"], {**role_needs(plan, role), **({} if whole else {"runtime": False})}))), None)
            if short and name in held:
                rows.append({**row, "state": "insufficient", "task": name, "key": ready[name]["key"],
                             "why": f"the plan was revised to name the task `{name}`, which does not meet the plan's role {short}"})
            elif lacking:
                rows.append({**row, "state": "insufficient", "task": name, "key": ready[name]["key"],
                             "why": f"the plan's task `{name}` ({said}) is ready, and its receipt records no inventory of what was built at the "
                                    f"{' and the '.join(lacking)} (`artifacts-SIDE.json`), which the plan's role reads: the setup's record lacks an artifact the plan needs"})
            elif short:
                why = f"the plan's task `{name}` ({said}) is ready and does not meet the plan's role {short}"
                rows.append({**row, "state": "withheld", "task": name, "key": ready[name]["key"],
                             **({"blocksEveryClaim": True, "why": why + every} if vital else
                                {"why": why + ": the proof stage withholds the claims that need that role"})})
            else:
                rows.append({**row, "state": "ready", "task": name, "key": ready[name]["key"]})
            continue
        mapping = mapped.get(name)
        if mapping:
            served = ready.get(mapping.get("task"))
            if not served:
                rows.append({**row, "state": "insufficient", "task": mapping.get("task"), "mapping": mapping,
                             "why": f"the plan's task `{name}` ({said}) is mapped to `{mapping.get('task')}`, which is not ready in this setup"})
                continue
            receipt = receipt_for(served["key"])
            short = next((f"{role}: {why}" for role in roles if (why := falls_short(receipt, served["key"], role_needs(plan, role)))), None)
            rows.append({**row, "task": mapping["task"], "key": served["key"], "mapping": mapping,
                         **({"state": "insufficient", "why": f"the plan's task `{name}` is mapped to `{mapping['task']}`, which does not meet the plan's role {short}"}
                            if short else {"state": "mapped"})})
            continue
        if name in set(asked or []):
            reason = (reasons or {}).get(name) or "no readiness receipt yet"
            rows.append({**row, "state": "withheld", "task": name,
                         **({"blocksEveryClaim": True,
                             "why": f"the plan's task `{name}` ({said}) is asked for and not ready ({reason})" + every} if vital else {})})
            continue
        have = ", ".join(f"`{task}` at `{r['level']}`" for task, r in sorted(ready.items())) or "nothing"
        rows.append({**row, "state": "missing",
                     "why": f"the plan names the task `{name}` ({said}), and this setup has no task of that name and no mapping for it (ready here: {have}). "
                            f"Add the task (`setup.py expand`, or `setup.py add`), map it to a ready task that meets the role (`setup.py map ... --plan-task {name} "
                            "--task TASK`), or revise the plan to name the task that was prepared (`project_plan.py revise`)"})
    return rows


def incomplete(coverage: list[dict]) -> list[dict]:
    """The rows of a coverage that a setup cannot land as complete with: a task the plan names that the setup has
    not (`missing`), one served by a task that falls short (`insufficient`), and one that is not ready, or not up
    to its role, where the proof stage could admit no claim without it (`withheld`, `blocksEveryClaim`)."""
    return [row for row in coverage if row["state"] in ("missing", "insufficient") or (row["state"] == "withheld" and row.get("blocksEveryClaim"))]


def plan_task(task: dict, name: str, roles: list[str], plan: dict, case: str, previous: dict | None = None) -> dict:
    """The task template's task under a name the plan looks it up by: the same steps on the same spec, at the level
    the plan's roles need (a role that runs tests keeps the template's own count of them), as a task of its own
    with a receipt of its own. What Jackson Core #1698's setup wrote by hand on 2026-12-04, and three others did not."""
    level = max((ROLE_LEVELS.get(role, "builds") for role in roles), key=readiness.LEVELS.index)
    if readiness.LEVELS.index(level) > readiness.LEVELS.index(task["level"]):
        level = task["level"]          # the template found no test to hold the task to: it is ready at what it can show
    copy = {k: v for k, v in task.items() if k not in ("tests", "consumer", "name", "level", "title", "describes")}
    return {"name": name, "level": level, **copy,
            "title": f"{case}: the plan's task {name} ({', '.join(roles)}): the task template's step on the same spec, at the level {level}",
            **({"tests": task["tests"]} if level == "tests-run" and task.get("tests") else {}),
            **({"routingSubject": previous["routingSubject"]} if (previous or {}).get("routingSubject") else {}),
            "describes": {**(task.get("describes") or {}),
                          "fromPlan": {"task": name, "roles": roles,
                                       "is": "the task template's step under the name the registered plan looks it up by, with a receipt of its own; "
                                             f"the landed tests' own result is the task {template.TASK}"}}}


def signature_coverage(signature: dict) -> str:
    state = signature.get("state")
    if state == "missing":
        return "unsigned (no signature)"
    if state == "verified":
        return f"verified by {signature.get('signer') or signature.get('key') or 'the retained keys'}"
    why = signature.get("why") or "no verification recorded"
    if "key" in signature and ("not among" in why or "no allowed_signers" in why):
        return f"signed, key not held: not checked (key `{signature['key']}`)"
    return f"signature {state or 'not checked'} ({why})"


def record(request: dict, request_path: str, lock: dict | None, view: dict, judgments: list[dict], unpinned: str | None = None) -> dict:
    """The setup record: the five sections, from the request, the lock, the queue's view and the receipts.
    `unpinned`: why there is no lock to read, where the one on file cannot be used."""
    folder = folder_of(request)
    if members := reused(request, ROOT / request_path):
        # The family lock has already been reconstituted from its complete original request.
        # Only this member's task and role receipts answer its assessment.
        request = {**request, "cases":[case for case in request["cases"] if case["case"] in members]}
    asked, ready, withheld, may, may_not, accounted, unmet = [], [], [], [], [], [], []
    routes = routed_tasks(request)
    for case in request["cases"]:
        for task in case.get("tasks") or []:
            if reason := routing_stop(routes, case, task):
                withheld.append({"what": case["case"]+" "+task["name"], "why": reason})
            asked.append({"case": case["case"], "source": case["source"], **({"pullRequest": case["pullRequest"]} if case.get("pullRequest") else {}),
                          "revisions": case.get("revisions") or {}, "task": task["name"], "level": task["level"],
                          **{k: task[k] for k in ("missing", "askedBy") if task.get(k)}})
        if case.get("released"):
            asked.append({"case": case["case"], "source": case["source"], "revisions": case.get("revisions") or {}, "task": "released inputs",
                          "candidates": [c["coordinates"] for c in case["released"]["candidates"]]})
    if lock is None or lock.get("state") != "pinned":
        withheld.append({"what": "the pin", "why": unpinned or "; ".join((lock or {}).get("problems") or ["no input lock has been composed: the pin job has not finished"])})
        may_not.append("Nothing of this setup: its inputs are not pinned.")
    else:
        requests = {r["key"]: r for r in view.get("readiness") or []}
        consumers = batch_rows(request["batch"], view)
        for item in planned(request, lock):
            entry = requests.get(item["key"])
            receipt = receipt_of(item["key"], entry, view)
            consumer = consumers.get(item["row"]) or {}
            if ref := item.get("reused"):
                consumer = next((j for j in view["jobs"] if j["id"] == ref["job"]), {"id":ref["job"],"state":"reused"})
                receipt = receipt_of(ref["key"], None, {"jobs":[]})
            if item.get("verifiedTree") and not consumer:
                job_id = ((receipt or {}).get("resolvedBy") or {}).get("job")
                if job_id:
                    consumer = next((j for j in view["jobs"] if j["id"] == job_id), {"id":job_id,"state":"offline tree verified"})
            consumer = settled_job(consumer,view)
            where = {"case": item["case"], "task": item["task"], "level": item["level"], "key": item["key"],
                     "operation": f"{readiness.FOLDER}/{item['key']}.json",
                     **({"job": {"id": consumer["id"], "state": consumer.get("state"), "status": (consumer.get("result") or {}).get("status")}} if consumer.get("id") else {})}
            unshown = shows_ready(receipt, item["key"], item["level"]) if receipt and receipt.get("state") == "ready" else None
            if unshown:
                withheld.append({**where, "stage": "receipt", "outcome": "not-a-receipt", "why": f"what is at the receipt's place says `ready` and does not show it: {unshown}"})
                may_not.append(f"{item['case']} {item['task']}: no readiness at `{item['level']}`: the receipt on file does not show one ({unshown}).")
            elif receipt and receipt.get("state") == "ready":
                # At the level tests-run, what the offline run that made it ready showed: the tests its reports or its log count.
                test_evidence = (receipt.get("offline") or {}).get("evidence") or {}
                tests = test_evidence.get("executed")
                ready.append({**where, "receipt": f"{readiness.FOLDER}/receipts/{item['key']}.json", "starts": receipt.get("starts") or {"offline": len(receipt.get("rounds") or [])},
                              "fetch": receipt.get("fetch"), **({"testsExecuted": tests} if tests is not None else {}),
                              **({"testScope":test_evidence} if "steps" in test_evidence or "population" in test_evidence else {}),
                              "lock": (receipt.get("lock") or item["operation"]["lock"])["entries"], "bundle": (receipt.get("bundle") or {}).get("digest"),
                              # Where the task's steps put the archives they keep, when it is not the side's folder itself (VF-110).
                              **({"staged": item["spec"]["staged"]} if item["spec"].get("staged") else {}),
                              **({"replaced": receipt["replaced"]} if receipt.get("replaced") else {}), **({"warnings": receipt["warnings"]} if receipt.get("warnings") else {})})
                may.append(f"{item['case']} {item['task']}: ready at `{item['level']}` by receipt `{item['key'][:12]}`: the task ran through with no network on the base "
                           "and the bundle the receipt names" + (f", and {tests} test(s) executed" if tests is not None else "") + ".")
                if ref:
                    ready[-1]["reuseReceipt"] = ref
                    may.append(f"{item['case']} {item['task']} reuses {ref['job']} from {ref['folder']} by digest {ref['sha256']}.")
                decided = template_decisions({**item,"case":ref["sourceCase"]} if ref else item, consumer, ref["folder"] if ref else folder, receipt)
                if decided:
                    ready[-1]["template"] = decided["said"]
                    if decided["said"].get("transplant"):
                        ready[-1]["transplant"] = decided["said"]["transplant"]
                        ready[-1]["upstreamTestDiscrimination"] = decided["said"]["upstreamTestDiscrimination"]
                    may += [f"{item['case']} {item['task']}: {line}" for line in decided["may"]]
                    may_not += [f"{item['case']} {item['task']}: {line}" for line in decided["mayNot"]]
                # What a review that uses this task must say of the setup, in the review itself: its own verification
                # turned off, its build files edited, an input that is a reconstruction (jobs/README.md).
                conditions, lines = rebuilt_conditions(item)
                conditions = [*((decided or {}).get("conditions") or []), *conditions]
                may_not += [f"{item['case']} {item['task']}: {line}" for line in lines]
                if conditions:
                    ready[-1]["conditions"] = conditions
                kept = next((row["tree"] for row in ((receipt.get("offline") or {}).get("outputs") or [])
                             if row.get("path") != "artifacts" and isinstance(row.get("tree"), dict)), None)
                if kept:
                    ready[-1]["tree"] = kept
                    chosen = (item["operation"].get("describes") or {}).get("chosen") or []
                    may.append(f"{item['case']} {item['task']}: its inputs were rebuilt ("
                               + ", ".join(f"{c['source']} at {c['commit'][:12]}" + (f", committed {c['commitTime']}" if c.get("commitTime") else "") for c in chosen)
                               + f") and kept as the tree {kept['sha256'][:12]} ({kept.get('files')} file(s)), which the case's other tasks read at their door.")
                artifacts_tree = next((row["tree"] for row in ((receipt.get("offline") or {}).get("outputs") or [])
                                       if row.get("path") == "artifacts" and isinstance(row.get("tree"), dict) and row["tree"].get("kept")), None)
                if artifacts_tree:
                    ready[-1]["retainedArtifacts"] = artifacts_tree
                fix_rev = ((item.get("case") and next((c.get("revisions") or {}).get("fix") for c in request["cases"] if c["case"] == item["case"])) or None)
                fix_ts = None
                if fix_rev:
                    case_obj = next((c for c in request["cases"] if c["case"] == item["case"]), None)
                    src_obj = source_of(request, case_obj["source"]) if case_obj else None
                    if src_obj:
                        try:
                            m_path = storage.host_path(src_obj["mirror"])
                            shown_ts = git(m_path, "show", "-s", "--format=%ct", f"{fix_rev}^{{commit}}", check=False)
                            if shown_ts.returncode == 0 and shown_ts.stdout.decode().strip().isdigit():
                                fix_ts = int(shown_ts.stdout.decode().strip())
                        except (OSError, storage.Held):
                            pass
                drift = readiness.snapshot_drift((receipt.get("bundle") or {}).get("files") or [], fix_commit_time=fix_ts) or receipt.get("snapshotDrift")
                if drift:
                    ready[-1]["snapshotDrift"] = drift
                    if (days := drift.get("maxDriftDays")) is not None and abs(days) >= 7:
                        may_not.append(f"{item['case']} {item['task']}: resolved {drift['count']} timestamped -SNAPSHOT module(s) with up to {days:+.1f} day(s) drift from the fix commit (latest {drift['latest']}).")
                for warning in receipt.get("warnings") or []:
                    may_not.append(f"{item['case']} {item['task']}: {warning}")
            elif receipt:
                withheld.append({**where, "stage": receipt.get("stage"), "outcome": receipt.get("outcome"), "why": receipt.get("why"),
                                 **({"asked": receipt["asked"]} if receipt.get("asked") else {})})
                may_not.append(f"{item['case']} {item['task']}: no readiness at `{item['level']}` (withheld at the {receipt.get('stage')} stage, {receipt.get('outcome')}).")
            else:
                state = (entry or {}).get("state") or ("not asked for yet: its job is not submitted" if not consumer.get("id") else "not resolved yet")
                withheld.append({**where, "stage": None, "outcome": None, "why": f"{state}" + (f": {entry['why']}" if (entry or {}).get("why") else "")})
                may_not.append(f"{item['case']} {item['task']}: no readiness yet ({state}).")
        for row in waiting_tasks(request, lock):
            withheld.append({"case": row["case"], "task": row["task"], "stage": None, "outcome": None, "why": row["why"]})
            may_not.append(f"{row['case']} {row['task']}: no readiness yet ({row['why']}).")
        # Every task the case's plan names, and how this setup accounts for it (plan_coverage): a task the plan
        # names that is neither ready nor mapped is withheld here, at the stage `plan`, and the setup is not complete.
        for case in request["cases"]:
            plan = plan_of(case)
            if not plan:
                continue
            mine = {r["task"]: {"key": r["key"], "level": r["level"]} for r in ready if r["case"] == case["case"] and r.get("key")}
            # Why each task that was asked for is not ready, in the record's own words (the rows above).
            reasons = {w["task"]: (f"withheld at the {w['stage']} stage, {w.get('outcome')}: " if w.get("stage") else "") + str(w.get("why") or "no readiness yet")
                       for w in withheld if w.get("case") == case["case"] and w.get("task")}
            # A mapping is the record `map` kept (mapping_unrecorded): an entry typed into the request serves nothing.
            serves = []
            for mapping in case.get("serves") or []:
                if unrecorded := mapping_unrecorded(ROOT / folder, case["case"], mapping):
                    withheld.append({"case": case["case"], "task": mapping.get("planTask"), "stage": "plan", "outcome": "unrecorded-mapping", "why": unrecorded})
                    may_not.append(f"{case['case']}: {unrecorded}.")
                else:
                    serves.append(mapping)
            for row in plan_coverage(plan, mine, [t["name"] for t in case.get("tasks") or []], serves,
                                     lambda key: receipt_of(key, requests.get(key), view), revision_named((ROOT / case["comparison"]).parent), reasons,
                                     copies_of(case)):
                accounted.append({"case": case["case"], **row})
                if row in incomplete([row]):
                    withheld.append({"case": case["case"], "task": row["planTask"], "stage": "plan",
                                     "outcome": {"missing": "not-prepared", "insufficient": "falls-short"}.get(row["state"], "needed-by-every-claim"),
                                     "why": row["why"]})
                    may_not.append(f"{case['case']}: {row['why']}.")
                elif row["state"] == "withheld" and row.get("why"):
                    may_not.append(f"{case['case']}: {row['why']}.")
                elif row["state"] == "mapped":
                    mapping = row["mapping"]
                    may.append(f"{case['case']}: the plan's task `{row['planTask']}` ({', '.join(row['roles'])}) is served by `{row['task']}` (receipt `{row['key'][:12]}`), "
                               f"whose receipt meets what the plan's role needs: mapped by {mapping.get('by')}: {mapping.get('why')}")
            # Roles that select an external setup (`environments.ROLE.setup`) are checked against that setup's
            # recorded ready tasks so missing tasks (like Collections #701's `attached-test-jar`) are surfaced
            # during `setup.py record` rather than silently omitted.
            critical = needed_by_every_claim(plan)
            for role, need in (plan.get("environments") or {}).items():
                if not isinstance(need, dict) or not isinstance(need.get("setup"), dict) or not isinstance(need.get("task"), str) or not need["task"]:
                    continue
                ext_req = need["setup"].get("request")
                ext_case = need["setup"].get("case")
                if not isinstance(ext_req, str) or not ext_req:
                    continue
                ext_task = need["task"]
                ext_folder = Path(ext_req).parent.as_posix()
                if ext_folder == folder and (not ext_case or ext_case == case["case"]):
                    ext_ready = set(mine) | {m["planTask"] for m in serves if m.get("task") in mine}
                else:
                    ext_rec_path = ROOT / ext_folder / "setup-record.json"
                    if not ext_rec_path.is_file():
                        continue
                    try:
                        ext_rec = json.loads(ext_rec_path.read_text())
                    except (OSError, ValueError):
                        continue
                    ext_ready = {r["task"] for r in ext_rec.get("ready") or []
                                 if isinstance(r, dict) and r.get("key") and (not ext_case or r.get("case") == ext_case)}
                    ext_req_path = ROOT / ext_req
                    if ext_req_path.is_file():
                        try:
                            for ec in json.loads(ext_req_path.read_text()).get("cases") or []:
                                if not ext_case or ec.get("case") == ext_case:
                                    ext_ready.update(m["planTask"] for m in ec.get("serves") or []
                                                     if isinstance(m, dict) and m.get("task") in ext_ready and m.get("planTask"))
                        except (OSError, ValueError):
                            pass
                if ext_task not in ext_ready:
                    why = (f"the plan's role `{role}` selects task `{ext_task}` from setup `{ext_req}`"
                           + (f" (case `{ext_case}`)" if ext_case else "")
                           + ", which has no ready task of that name"
                           + (f" (ready there: {', '.join(f'`{t}`' for t in sorted(ext_ready)) or 'nothing'})"))
                    ext_row = {"case": case["case"], "planTask": ext_task, "roles": [role], "state": "withheld", "why": why,
                               **({"blocksEveryClaim": True} if role in critical else {})}
                    accounted.append(ext_row)
                    may_not.append(f"{case['case']}: {why}.")
                    if role in critical:
                        withheld.append({"case": case["case"], "task": ext_task, "stage": "plan", "outcome": "external-task-missing", "why": why})
            # The runtimes the plan pins, each held against the JDK its role will run on (runtime_stops): a pin that
            # is not met is withheld here, at the stage `plan`, and the setup is not complete.
            held = {r["task"]: {**mine[r["task"]], "lock": r.get("lock") or []} for r in ready if r["case"] == case["case"] and r.get("key")}
            for stop in runtime_stops(plan, case, lock, held, serves):
                unmet.append({"case": case["case"], **stop})
                withheld.append({"case": case["case"], "task": stop["task"], "stage": "plan", "outcome": "runtime-pin", "why": stop["why"]})
                may_not.append(f"{case['case']}: {stop['why']}.")
        for entry in lock["entries"]:
            if entry["kind"] == "released-input":
                chosen = entry["evidence"].get("chosen") or {}
                by_request = "changedMainFiles" in chosen or str(chosen.get("by", "")).startswith("the request")
                ready.append({"case": entry["case"], "task": "released inputs", "level": "released-input", "lockEntry": entry["id"],
                              "coordinates": entry["coordinates"], "evidence": {k: entry["evidence"][k] for k in ("revision", "matched", "of", "chosen") if k in entry["evidence"]}})
                may.append(f"{entry['case']}: the release `{entry['coordinates']}` as a released input: {entry['evidence']['matched']} of {entry['evidence']['of']} "
                           + ("file(s) the request named are in its sources artifacts byte for byte" if by_request else
                              "changed main source file(s) of the revision are in its sources artifacts byte for byte")
                           + f". It supports {entry['supports']}.")
                if by_request:
                    left = chosen.get("notNamed") or []
                    may_not.append(f"{entry['case']}: the files matched for `{entry['coordinates']}` were chosen by the request, not taken from the revision's diff"
                                   + (f": the revision changed {chosen['changedMainFiles']} main source file(s), and {len(left)} of them were not matched "
                                      f"({', '.join(left[:3])}{', ...' if len(left) > 3 else ''})." if "changedMainFiles" in chosen else
                                      ", and the request names no side to take the diff from: how many files the revision changed is not known here."))
                may_not.append(f"{entry['case']}: its released-input setup is not {entry['doesNotSupport']}.")
                for jar in entry.get("jars") or []:
                    signature = jar.get("signature") or {}
                    line = f"{entry['case']}: `{jar['path']}` of `{entry['coordinates']}`: {signature_coverage(signature)}."
                    (may if signature.get("state") == "verified" else may_not).append(line)
            elif entry["kind"] in ("revision", "tag"):
                state = (entry.get("signature") or {}).get("state")
                what = f"revision `{entry['commit']}`" if entry["kind"] == "revision" else f"tag `{entry['tag']}`"
                if state == "verified":
                    may.append(f"{what} of {entry['source']}: in the mirror, and its signature verifies ({entry['signature'].get('signer') or entry['signature'].get('key')}).")
                elif state in ("missing", "not-checked"):
                    may_not.append(f"{what} of {entry['source']} is pinned by its id alone: {signature_coverage(entry['signature'])}.")
                for label, wrapper in (("Gradle", entry.get("wrapper")), ("Maven", entry.get("mavenWrapper"))):
                    if not wrapper or wrapper.get("pinnedAs"):
                        continue
                    may_not.append(f"{what} of {entry['source']}: its {label} wrapper names `{wrapper['distributionUrl']}`, which "
                                   + ("the build pins and the lock does not" if wrapper.get("buildPins") else "neither the build nor the lock pins")
                                   + ": a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).")
            elif entry["kind"] in FILES:
                if entry.get("pinnedBy") == ["the file this machine holds, and nothing beside it"]:
                    may_not.append(f"`{entry['id']}` is pinned by the digest of the file this machine holds: no publisher's checksum and no build confirms it.")
                unpacked = entry.get("unpacked")
                if unpacked and not unpacked.get("comparedWithArchive"):
                    may_not.append(f"`{entry['id']}`: a task reads the tree at `{unpacked['path']}`, which is held to its own digest and was not compared with "
                                   f"the pinned distribution ({unpacked.get('why') or 'not compared'}).")
        for source in lock.get("from") or []:
            if source["row"].startswith("released-") and source.get("matched") != "matched":
                candidates = source.get("candidates") or []
                each = "; ".join(f"{c['coordinates']} {c['matched']} of {c['of']} ({c['state']}" + (f": {c['why']}" if c.get("why") else "") + ")" for c in candidates)
                # (A candidate whose signature fails never reaches here: it blocks the lock, and a blocked lock is "the pin" above.)
                why = (f"no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: {each}. Whether "
                       "the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it "
                       "is then evidence about those files on that release's other classes, not a released input")
                withheld.append({"case": source["row"].removeprefix("released-"), "task": "released inputs", "stage": "match", "outcome": source.get("matched") or "not-run",
                                 "why": why if source.get("matched") else "its job has written nothing yet"})
                may_not.append(f"{source['row'].removeprefix('released-')}: no released input: no candidate release is the revision's changed files.")
    # Each call on file has its number (1, 2, ...: its place in judgments.json, which is only ever appended to). A call
    # that a later one supersedes (`judge --supersedes N`) stays, as history, marked with what replaced it, and is no
    # longer one a domain agent may or may not rely on: the later call says that.
    judgments = [{**call, "n": n} for n, call in enumerate(judgments, 1)]
    for call in judgments:
        later = [c for c in judgments if c.get("supersedes") == call["n"]]
        if later:
            call["supersededBy"] = later[-1]["n"]
    for proposal in request.get("replacements") or []:
        judgments = [*judgments, {"by": request.get("askedBy") or "the request", "what": f"proposes {proposal['standIn']} as the stand-in for {proposal['dead']}, which is gone",
                                  "why": proposal["evidence"], "rely": "may-not",
                                  "note": "a proposal: only a person adds it (`python3 jobs/pipeline.py sources replace DEAD STAND-IN`)"}]
    judgments = [{**call, **{k: one_line(call[k]) for k in ("by", "what", "why", "note", "case") if call.get(k)}} for call in judgments]
    asked = [{**row, **{k: one_line(row[k]) for k in ("missing", "askedBy") if row.get(k)}} for row in asked]
    for call in judgments:
        if call.get("rely") in ("may", "may-not") and not call.get("supersededBy"):
            (may if call["rely"] == "may" else may_not).append(f"{(call['case'] + ': ') if call.get('case') else ''}{call['what']} ({call['by']}: {call['why']})")
    may, may_not = [one_line(line) for line in may], [one_line(line) for line in may_not]
    # A receipt written before VF-088's fix may hold a redirect's signed URL in its reason and its asked address: the
    # record (setup-record.json and the page made from it) keeps both without the query. The receipt is not touched.
    withheld = [{**row, **({"why": one_line(readiness.without_queries(str(row["why"])))} if row.get("why") else {}),
                 **({"asked": readiness.shown(row["asked"])} if row.get("asked") else {})} for row in withheld]
    flagged = unprofiled(request, view, lock)
    # The record is committed and copied into the brief: it names what is under the user's home with `~` (a local
    # mirror in `resolveFrom`, a receipt's reason that quotes one, a kept tree). The request and the receipts, which
    # the tools read to find those files, are not touched.
    source_decisions = []
    if (lock or {}).get("sourceHistory"):
        import pipeline as runner
        source_decisions = current_source_decisions(lock["sourceHistory"],runner.fetch_grants())
    return portable({
            "schema": RECORD, "batch": request["batch"], "request": request_path, "folder": folder, "askedBy": one_line(request.get("askedBy") or "") or None,
            "lock": {"path": f"{folder}/input-lock.json", "state": (lock or {}).get("state"), "entries": len((lock or {}).get("entries") or [])},
            "resolveFrom": request.get("resolveFrom") or [],
            **({"sourceDecisions":source_decisions} if source_decisions else {}),
            "asked": asked, "ready": ready, "withheld": withheld, "judgments": judgments, "rely": {"may": may, "mayNot": may_not},
            # The plan's tasks, each with how the setup accounts for it; `complete` is False while one is neither ready nor mapped.
            # `runtime`: the roles whose pinned JDK the setup has not prepared (runtime_stops); `complete` is False with one.
            **({"plan": {"complete": not incomplete(accounted) and not unmet, "tasks": accounted, **({"runtime": unmet} if unmet else {})}} if accounted or unmet else {}),
            **({"unprofiled": flagged} if flagged else {})})


def filter_record(document: dict, cases: set[str], all_cases: set[str]) -> dict:
    """Restrict a batch setup record to selected CASES, keeping batch-wide judgments, lock metadata and non-case rely lines."""
    others = tuple(f"{c}: " for c in sorted(all_cases - cases))
    keep_line = lambda line: not any(line.startswith(prefix) for prefix in others)  # noqa: E731
    out = {**document,
           "scopedTo": sorted(cases),
           "asked": [r for r in document["asked"] if r.get("case") in cases],
           "ready": [r for r in document["ready"] if r.get("case") in cases],
           "withheld": [r for r in document["withheld"] if not r.get("case") or r.get("case") in cases],
           "judgments": [c for c in document["judgments"] if not c.get("case") or c.get("case") in cases],
           "rely": {"may": [line for line in document["rely"]["may"] if keep_line(line)],
                    "mayNot": [line for line in document["rely"]["mayNot"] if keep_line(line)]}}
    if document.get("plan"):
        tasks = [r for r in document["plan"].get("tasks") or [] if r.get("case") in cases]
        runtime = [r for r in document["plan"].get("runtime") or [] if r.get("case") in cases]
        if tasks or runtime:
            out["plan"] = {"complete": not incomplete(tasks) and not runtime, "tasks": tasks,
                           **({"runtime": runtime} if runtime else {})}
        else:
            out.pop("plan", None)
    if document.get("unprofiled"):
        unp = [r for r in document["unprofiled"] if r.get("case") in cases]
        if unp:
            out["unprofiled"] = unp
        else:
            out.pop("unprofiled", None)
    return out


def render(document: dict) -> str:
    """The record as a page's section: `## Setup record` and its five headings, each with something under it."""
    def lines(rows: list[str]) -> str:
        return "\n".join(f"- {row}" for row in rows) if rows else "Nothing."

    revisions = lambda r: ", ".join(f"{side} `{commit}`" for side, commit in (r.get("revisions") or {}).items())          # noqa: E731
    asked = [f"{r['case']}: {r['task']}" + (f" at `{r['level']}`" if r.get("level") else "") + (f" ({revisions(r)})" if r.get("revisions") else "")
             + (f", {r['pullRequest']}" if r.get("pullRequest") else "") + (f". Asked by {r['askedBy']}" if r.get("askedBy") else "")
             + (f", for want of: {r['missing']}" if r.get("missing") else "") for r in document["asked"]]
    asked.append("Resolved from, in order: " + (", ".join(f"`{u}`" for u in document["resolveFrom"]) or "nothing: the base alone") + ".")
    for decision in document.get("sourceDecisions", []):
        grant = decision.get("currentGrant") or {}
        asked.append(f"Source `{decision['folder']}` was recorded by pin `{decision['pinJob']}` on {decision['observedAt']} "
                     f"({decision['originalState']}). Current decision: {decision['status']}."
                     + (f" Granted {grant['at']} by {grant['by']}." if grant else ""))
    asked.append(f"The request is `{document['request']}`" + (f", asked by {document['askedBy']}" if document.get("askedBy") else "") +
                 f"; the input lock is `{document['lock']['path']}` ({document['lock']['state'] or 'not composed'}, {document['lock']['entries']} entries).")
    ready = []
    for r in document["ready"]:
        if r["level"] == "released-input":
            ready.append(f"{r['case']}: released input `{r['coordinates']}` ({r['evidence']['matched']} of {r['evidence']['of']} changed files matched by blob id; lock entry `{r['lockEntry']}`).")
            continue
        starts = r.get("starts") or {}
        ready.append(f"{r['case']}: {r['task']} at `{r['level']}`, by receipt `{r['receipt']}`"
                     + (f" ({starts.get('fetchRun', 0)} fetch run and {starts.get('offline', 0)} offline run(s)" +
                        (f", {r['testsExecuted']} test(s) executed" if "testsExecuted" in r else "") + ")")
                     + f". Lock entries: {', '.join(f'`{e}`' for e in r['lock'])}."
                     + (f" Job `{r['job']['id']}`: {r['job']['status'] or r['job']['state']}." if r.get("job") else ""))
    transplant_rows = []
    for r in document["ready"]:
        tr = r.get("transplant") or (r.get("template") or {}).get("transplant")
        if tr:
            verdict = tr.get("verdict") or "—"
            if verdict == "fails":
                detail = f"`fails` ({len(tr.get('failing') or [])} failing / {tr.get('tests', 0)})"
            elif verdict == "passes":
                detail = f"`passes` ({tr.get('tests', 0)} passed)"
            else:
                detail = f"`{verdict}`"
            disc = "yes" if tr.get("upstreamTestDiscrimination") else "no"
        else:
            detail, disc = "—", "—"
        tests_col = str(r["testsExecuted"]) if "testsExecuted" in r else "—"
        transplant_rows.append(f"| `{r['case']}` | `{r.get('task') or r['level']}` | `{r['level']}` | {tests_col} | {detail} | {disc} |")
    has_transplant = any(r.get("transplant") or (r.get("template") or {}).get("transplant") for r in document["ready"])
    ready_body = lines(ready)
    if has_transplant:
        ready_body += ("\n\n| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |\n"
                       "|---|---|---|---|---|---|\n" + "\n".join(transplant_rows))
    withheld = [(f"{r['case']}: {r['task']}" + (f" at `{r['level']}`" if r.get("level") else "") if r.get("case") else r["what"])
                + (f": withheld at the {r['stage']} stage ({r['outcome']})" if r.get("stage") else "") + f": {readiness.without_queries(str(r['why']))}"
                + (f" Asked: `{readiness.shown(r['asked'])}`." if r.get("asked") else "") for r in document["withheld"]]
    calls = [(f"J{c['n']}. " if c.get("n") else "") + (f"~~withdrawn, replaced by J{c['supersededBy']}~~ " if c.get("supersededBy") else "")
             + f"{(c['case'] + ': ') if c.get('case') else ''}{c['what']} By {c['by']}: {c['why']}" + (f" ({c['note']})" if c.get("note") else "")
             + (f" Replaces J{c['supersedes']}." if c.get("supersedes") else "") for c in document["judgments"]]
    rely_may = list(document["rely"]["may"])
    # Compact repetitive per-case JDK / Byte Buddy / runtime-closure / build-binding boilerplate in setup-record.md
    # into one concise table when ready rows carry structured template decisions (full structured details and
    # verbatim `rely.may` lines remain intact in setup-record.json). The line naming the build profile a case starts
    # from stays: the table's column lists only the settings that applied, and where none did it said nothing of
    # the profile at all.
    template_rows = [r for r in document["ready"] if isinstance(r.get("template"), dict) and any(r["template"].get(s) for s in ("fix", "parent"))]
    compact_table = ""
    if template_rows:
        boilerplate_re = re.compile(
            r"^(?P<prefix>[^:]+): (?:"
            r"at the (?:fix|parent), the build was offered each JDK as the release it is|"
            r"at the (?:fix|parent), Byte Buddy's agent \(|"
            r"at the (?:fix|parent), the runtime closure was kept: |"
            r"the job's build of the (?:fix|parent) is bound to the build its resolution proved: )"
        )
        covered_prefixes = {f"{r['case']} {r['task']}" for r in template_rows if r.get("case") and r.get("task")}
        kept_may = []
        compacted_any = False
        for line in rely_may:
            m = boilerplate_re.match(line)
            if m and m.group("prefix") in covered_prefixes:
                compacted_any = True
            else:
                kept_may.append(line)
        if compacted_any:
            rely_may = kept_may
            summary_rows = []
            has_runtime = False
            for r in template_rows:
                t = r["template"]
                fix, par = t.get("fix") or {}, t.get("parent") or {}
                jdk_pair = f"`{fix.get('jdk') or '—'}` / `{par.get('jdk') or '—'}`" if (fix.get("jdk") or par.get("jdk")) else "—"
                prof_names = sorted({* (fix.get("profile") or []), *(par.get("profile") or [])})
                prof_col = ", ".join(f"`{p}`" for p in prof_names) if prof_names else "—"
                bb_fix = (fix.get("agentPreload") or {}).get("jvms")
                bb_par = (par.get("agentPreload") or {}).get("jvms")
                bb_col = f"{bb_fix or 0} / {bb_par or 0} JVMs" if (bb_fix or bb_par) else "—"
                rt_mods = sorted({*(fix.get("runtime") or {}), *(par.get("runtime") or {})})
                if rt_mods:
                    has_runtime = True
                    rt_col = ", ".join(
                        f"`{m}` ({(fix.get('runtime') or {}).get(m, {}).get('entries', (par.get('runtime') or {}).get(m, {}).get('entries', '?'))})"
                        for m in rt_mods[:3]
                    ) + (" …" if len(rt_mods) > 3 else "")
                else:
                    rt_col = "—"
                def _bind_cell(side_d):
                    b = side_d.get("binding")
                    if not b:
                        return "—"
                    if not b.get("bound"):
                        return "unbound"
                    lv = b.get("levels") or {}
                    return f"{lv.get('archive', 0)}B+{lv.get('entries', 0)}E"
                bind_col = f"{_bind_cell(fix)} / {_bind_cell(par)}" if (fix.get("binding") or par.get("binding")) else "—"
                summary_rows.append(f"| `{r['case']}` | `{r['task']}` | {jdk_pair} | {prof_col} | {bb_col} | {rt_col} | {bind_col} |")
            compact_table = (
                "\n\n| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |\n"
                "|---|---|---|---|---|---|---|\n" + "\n".join(summary_rows)
                + ("\n\n*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; "
                   "full per-side records are preserved in `setup-record.json`.*"
                   if has_runtime else "\n\n*Full per-side JDK, preload, profile, and binding records are preserved in `setup-record.json`.*")
            )
    rely = "**May rely on:**\n\n" + lines(rely_may) + compact_table + "\n\n**May not rely on:**\n\n" + lines(document["rely"]["mayNot"])
    # What readied a task and is in no build profile: said with the calls, since each is one somebody made for a
    # case and owes the repository's profile.
    owed = [f"{r['case']}: " + ("its own setting" if r["kind"] == "setting" else "its resolution's memory") + f" is in no build profile ({'; '.join(r['lacking'])})"
            + (f": {r['why']}" if r.get("why") else "") + f". Propose the change to `{r['profile']}` in `profile-proposal.json` with its reason, revisions and judgment." for r in document.get("unprofiled") or []]
    judged = lines(calls) + ("\n\n**Not yet in a build profile:**\n\n" + lines(owed) if owed else "")
    bodies = {"asked": lines(asked), "ready": ready_body, "withheld": lines(withheld), "judgments": judged, "rely": rely}
    scoped = f" (scoped to {', '.join(f'`{c}`' for c in document['scopedTo'])})" if document.get("scopedTo") else ""
    return HEADING + "\n\n" + f"Written by `jobs/setup.py record` from `{document['request']}`, its input lock and its receipts{scoped}: write it again rather than edit it.\n\n" + \
        "\n\n".join(f"### {title}\n\n{bodies[name]}" for name, title in SECTIONS) + "\n"


def sections(text: str) -> dict | None:
    """The five sections of a page's setup record, by name, or None when the page has no such record. A section
    that is not there is absent from the answer: a reader says which."""
    m = re.search(rf"^{re.escape(HEADING)}[ \t]*$(.*?)(?=^#{{1,2}} |\Z)", text, flags=re.M | re.S)
    if not m:
        return None
    found = {}
    for name, title in SECTIONS:
        body = re.search(rf"^### {re.escape(title)}[ \t]*$(.*?)(?=^#{{1,3}} |\Z)", m.group(1), flags=re.M | re.S)
        if body and body.group(1).strip():
            found[name] = body.group(1).strip()
    return found


def into_page(text: str, section: str) -> str:
    m = re.search(rf"^{re.escape(HEADING)}[ \t]*$.*?(?=^#{{1,2}} |\Z)", text, flags=re.M | re.S)
    return text.replace(m.group(0), section + ("\n" if m.end() < len(text) else ""), 1) if m else text.rstrip() + "\n\n" + section


# ----------------------------------------------------------------------------------------------------- commands

def cmd_check(args) -> int:
    request = load(args.request)
    check_specs(request)
    folder = folder_of(request)
    print(json.dumps({"batch": request["batch"], "folder": folder, "cases": len(request["cases"]),
                      "tasks": [f"{c['case']}-{t['name']} ({t['level']})" for c in request["cases"] for t in c.get("tasks") or []],
                      "released": [c["case"] for c in request["cases"] if c.get("released")],
                      "resolveFrom": request.get("resolveFrom") or [], "tools": [t["id"] for t in request.get("tools") or []],
                      "writes": [f"{folder}/pin.manifest.json", f"{folder}/pins.json (the pin job)", f"{folder}/input-lock.json",
                                 f"{folder}/tasks.manifest.json", f"{readiness.FOLDER}/KEY.json (an operation a task)", f"{folder}/setup-record.json",
                                 f"{folder}/setup-record.md"]}, indent=1))
    return 0


def same_inputs(request: dict, args) -> None:
    """A job pins the inputs its own step names by their digest: a request edited since the job was written is another request."""
    if args.inputs and args.inputs != inputs_digest(request):
        raise Problem(f"the request's inputs are not the ones this job was written for ({args.inputs[:12]}): write the pin's manifest again and submit it")


def retain_sources(pins, previous):
    """A no-fetch pin does not withdraw a proposal. Only this run's own observations enter source_history."""
    if pins.get("batch") != previous.get("batch"):
        return
    seen = {x["folder"] for x in pins.get("unlisted", [])}
    for row in previous.get("unlisted") or []:
        if row["folder"] not in seen:
            pins.setdefault("unlisted", []).append({**row, "earlierPin": row.get("earlierPin") or previous.get("job") or previous["pinnedAt"]})
            seen.add(row["folder"])


def submission_hint(target: Path) -> str:
    """Suggest the owning command. The queue and runner still check every submission."""
    phase = os.environ.get("ITL_BRIEF_PHASE")
    if not phase:
        return f"python3 jobs/pipeline.py submit --manifest {shlex.quote(rel(target))}"
    try:
        owner = json.loads(phase)
    except ValueError:
        owner = None
    if isinstance(owner, dict) and owner.get("phase") == "setup":
        entry = owner.get("entry")
        if isinstance(entry, str) and entry:
            return shlex.join(["python3", "llm-dlc/tools/brief_queue.py", "batch", "submit", entry,
                               "setup", "all", rel(target)])
    return "Check the whole-brief setup owner before submitting. See llm-dlc/whole-brief.md#set-up-and-prove."


def cmd_pin(args) -> int:
    request = load(args.request)
    if args.run:
        if not args.out:
            raise Problem("pin --run: name where the pins are written (--out)")
        in_a_job("pin")
        same_inputs(request, args)
        with tempfile.TemporaryDirectory(prefix="setup-pin-") as scratch:
            document = pin(request, Path(scratch))
        if Path(args.out).is_file():
            retain_sources(document, json.loads(Path(args.out).read_text()))
        write_json(Path(args.out), document)
        if (job := document.get("job")) and re.fullmatch("[a-z0-9-]+",job):
            snapshot = Path(args.out).parent / "pin-snapshots" / document["inputs"] / f"pins-{job}.json"
            write_json(snapshot, document)
        print(f"{document['state']}: {len(document['entries'])} entries" + "".join(f"\n  blocked: {p}" for p in document["problems"]))
        return 0 if document["state"] == "pinned" else 1
    target = ROOT / folder_of(request) / "pin.manifest.json"
    write_json(target, pin_manifest(request, rel(args.request)))
    print(json.dumps({"manifest": rel(target), "batch": f"{request['batch']}-pin",
                      "next": [submission_hint(target), "commit the request, the manifest, the jobs and the batch's map, "
                               "with (verification pending)", f"python3 jobs/setup.py wait {rel(args.request)} --phase pin",
                               f"python3 jobs/setup.py lock {rel(args.request)}"]}, indent=1))
    return 0


def cmd_released(args) -> int:
    request = load(args.request)
    if not args.run or not args.out or not args.case:
        raise Problem("released: the step of a released-input job: --case C --run --out FILE (`setup.py pin` writes the job)")
    in_a_job("released")
    same_inputs(request, args)
    with tempfile.TemporaryDirectory(prefix="setup-released-") as scratch:
        document = released(request, args.case, Path(scratch))
    write_json(Path(args.out), document)
    print(f"{document['state']}: " + "; ".join(f"{c['coordinates']} {c.get('state')} ({c['matched']} of {c['of']})" for c in document["candidates"]))
    return 0 if document["state"] == "matched" else 1


def cmd_lock(args) -> int:
    request = load(args.request)
    lock = compose_lock(request, rel(args.request), queue_view())
    wrong = lock_problems(lock)
    if wrong:
        raise Problem("the lock composed from the jobs' outputs is not one, and is not written:\n  " + "\n  ".join(wrong))
    target = ROOT / folder_of(request) / "input-lock.json"
    write_json(target, lock)
    print(json.dumps({"lock": rel(target), "state": lock["state"], "entries": len(lock["entries"]), "problems": lock["problems"],
                      "from": lock["from"], "next": [f"python3 jobs/setup.py tasks {rel(args.request)}"] if lock["state"] == "pinned" else
                      ["the pin is blocked: put right in the request what `problems` names", f"python3 jobs/setup.py pin {rel(args.request)}   (the manifest again: "
                       "a request whose inputs changed gets another pin job)", submission_hint(target.with_name("pin.manifest.json"))]}, indent=1))
    return 0 if lock["state"] == "pinned" else 1


def cmd_tasks(args) -> int:
    request = load(args.request)
    check_specs(request)
    lock = read_lock(request, rel(args.request), queue_view())
    plan, waiting = planned(request, lock), waiting_tasks(request, lock)
    if not plan:
        raise Problem("the request names no task to make ready")
    for item in plan:
        target = ROOT / readiness.FOLDER / f"{item['key']}.json"
        if not target.exists():                       # the same key is the same request: the first file stays
            write_json(target, item["operation"])
    target = ROOT / folder_of(request) / "tasks.manifest.json"
    manifest = tasks_manifest(request, rel(args.request), plan)
    if not manifest["rows"]:
        print(json.dumps({"batch":request["batch"], "reused":[i["key"] for i in plan], "waiting":waiting,
                          "next":[f"python3 jobs/setup.py record {rel(args.request)}"]}, indent=1))
        return 0
    write_json(target, manifest)
    print(json.dumps({"manifest": rel(target), "batch": request["batch"],
                      "tasks": [{"row": i["row"], "level": i["level"], "key": i["key"], "operation": f"{readiness.FOLDER}/{i['key']}.json"} for i in plan],
                      **({"waiting": waiting, "then": f"python3 jobs/setup.py tasks {rel(args.request)}   (again, once the rebuilt inputs are ready: it then writes the tasks that read them)"}
                         if waiting else {}),
                      "next": [submission_hint(target), f"commit {readiness.FOLDER}, the manifest, the jobs and the batch's map, "
                               "with (verification pending): whoever keeps the queue admits a resolution job for each operation",
                               f"python3 jobs/setup.py wait {rel(args.request)} --phase tasks", f"python3 jobs/setup.py record {rel(args.request)}",
                               "Ordinary consumers take --needs-readiness OPERATION. For a whole-brief domain job "
                               "declare readiness by key in the position manifest (jobs/README.md#setup-a-running-case-asks-for)."]}, indent=1))
    return 0


def cmd_add(args) -> int:
    return edit_request(args, _add)


def cmd_expand(args) -> int:
    return edit_request(args, _expand)


def repository_map(request):
    rows = []
    for case in request["cases"]:
        source = source_of(request, case["source"])
        repository = template.repository_of(source.get("url", ""))
        supplied = template.profile_of(repository).get("inputRepositories", [])
        if not supplied:
            continue
        allow, local = machine_sources()
        for entry in [{"repository": storage.project_id(source["url"]), "provides": ["project pins"]}, *supplied]:
            url = "https://" + entry["repository"] + ".git"
            try:
                approval = readiness.authorise(url, allow, local=local)
            except readiness.Withheld as exc:
                approval = exc.outcome
            rows.append({**entry, "case": case["case"], "approval": approval})
    return rows


def auto_mapping(folder, case, task, roles, plan, made):
    """Map only a generated operation with the same declared scope. Admission still checks actual receipts."""
    import immutable
    built = made["task"]
    if not built.get("describes", {}).get("templateSha256"):
        return None
    for role in roles:
        needs = role_needs(plan, role)
        if readiness.LEVELS.index(built["level"]) < readiness.LEVELS.index(needs["level"]):
            return None
        if needs["runtime"] and not made["spec"].get("runtime"):
            return None
    mapping = {"planTask":task,"task":template.TASK,"by":"setup.py expand",
               "why":"The same template steps and pin pair supply these roles. The handoff checks their evidence."}
    old = next((m for m in case.get("serves",[]) if m["planTask"] == task), None)
    if old and not mapping_unrecorded(folder,case["case"],old):
        return old
    mapping["at"] = now()
    raw = immutable.encoded({"schema":MAPPING,"case":case["case"],**mapping,"roles":roles,"previous":old})
    mapping["event"] = immutable.digest(raw)
    immutable.publish(folder / "task-mappings" / (mapping["event"]+".json"),raw)
    return mapping


def _expand(args) -> int:
    """Write, for each case that uses the task template, what `jobs/template.py` works out for it: the tools it
    needs (added to the request's), the case's JDK, tools, door and repositories, its `landed-tests` task, and its
    spec beside the request (FOLDER/cases/CASE.json). Written again whenever a profile, the machine's JDKs or the
    case's options changed; a case that needs no change is left as it is. Tools are part of what is pinned, so a
    request that gained one is pinned again."""
    path = Path(args.request)
    request = load(path)
    folder, judgments = folder_of(request), read_judgments(request)
    tools = {t["id"]: t for t in request.get("tools") or []}
    cases, wrote, added, waiting, plan_written, plan_kept, plan_left, plan_pinned, refused, filed = [], [], [], [], [], [], [], [], [], []
    later = reused(request, path)
    said_pins = lambda pins: [{k: pin[k] for k in ("role", "task", "match", "version", "vendor") if pin.get(k)} for pin in pins]      # noqa: E731
    for case in request["cases"]:
        as_it_was = case
        if case["case"] in later:
            # A case read for a later assessment (for_this_assessment): the plan beside it is that assessment's, and
            # nothing of it is written into a request that another assessment's setup filed, which a later one's
            # phase may not land. The case keeps the pins and the plan's tasks it has; what the later plan asks for
            # beyond them is said, and `record` holds the setup to it.
            plan, mine = None, plan_of(case)
            have = {t.get("name") for t in case.get("tasks") or []} | {m.get("planTask") for m in case.get("serves") or []}
            filed.append({"case": case["case"], "readFor": later[case["case"]]["for"], "requestNames": later[case["case"]]["filed"],
                          "planPins": said_pins(plan_pins(mine)),
                          "planTasksItLacks": [{"task": name, "roles": roles} for name, roles in (plan_tasks(mine) if mine else {}).items() if name not in have]})
            cases.append(case)
            continue
        elif later:
            # The rest of this shared batch belongs to the original assessment too.
            cases.append(case)
            continue
        else:
            # What the case's plan pins of its roles' runtimes is an input of the setup: the case carries it
            # (with_plan_pins), and the template is given each exact release as one of its own (for_template).
            plan = plan_of(case)
            case = with_plan_pins(case, plan)
            if case.get("planPins"):
                plan_pinned.append({"case": case["case"], "pins": said_pins(case["planPins"])})
        try:
            if template.options_of(case) is None:
                # A case with tasks of its own: the template writes nothing for it, so what its plan names and it
                # does not have is said, for whoever writes its tasks.
                have = {t.get("name") for t in case.get("tasks") or []} | {m.get("planTask") for m in case.get("serves") or []}
                plan_left += [{"case": case["case"], "task": name, "roles": roles} for name, roles in (plan_tasks(plan) if plan else {}).items() if name not in have]
                cases.append(case)
                continue
            made = template.expanded(request, for_template(case), folder, judgments)
        except template.Problem as e:
            if "pin first" in str(e):
                waiting.append({"case": case["case"], "why": str(e)})
                cases.append(case)
                continue
            raise Problem(str(e))
        except Problem as e:
            # Two releases of one feature version in one case (for_template): that case is left as it was, said, and
            # the command fails for it. The request's other cases are expanded all the same.
            refused.append({"case": case["case"], "why": str(e)})
            cases.append(as_it_was)
            continue
        for tool in made["tools"]:
            if tools.get(tool["id"]) not in (None, tool) and tools[tool["id"]].get("kind") != tool["kind"]:
                raise Problem(f"case {case['case']}: the template's tool {tool['id']} is not the request's tool of that id: give the request's another id")
            if tool["id"] not in tools:
                tools[tool["id"]] = tool
                added.append(tool["id"])
        before = {t.get("name"): t for t in case.get("tasks") or [] if isinstance(t, dict)}
        if (before.get(template.TASK) or {}).get("routingSubject"):
            made["task"]["routingSubject"] = before[template.TASK]["routingSubject"]      # what the case said of its task stays over an expansion
        # Every task the case's plan names is a task of its own (VF-108): the template's step under that name, unless
        # the case has its own task of the name (left as written) or a mapping for it (`setup.py map`).
        copies = []
        serves = [m for m in case.get("serves",[]) if m.get("by") != "setup.py expand"]
        for name, roles in (plan_tasks(plan) if plan else {}).items():
            own = before.get(name)
            if name == template.TASK or name in {t["name"] for t in made.get("tasks") or []} or any(m.get("planTask") == name for m in serves):
                continue
            if own and not (own.get("describes") or {}).get("fromPlan"):
                plan_kept.append({"case": case["case"], "task": name, "roles": roles, "as": "the case's own task of that name"})
                continue
            if not (own or {}).get("routingSubject"):
                mapping = auto_mapping(ROOT / folder,case,name,roles,plan,made)
                if mapping:
                    serves.append(mapping)
                    plan_kept.append({"case":case["case"],"task":name,"roles":roles,"as":template.TASK})
                    continue
            copies.append(plan_task(made["task"], name, roles, plan, case["case"], own))
            plan_written.append({"case": case["case"], "task": name, "roles": roles, "level": copies[-1]["level"]})
        ours = {template.TASK, *(t["name"] for t in made.get("tasks") or []), *(t["name"] for t in copies)}
        others = [t for t in case.get("tasks") or [] if t.get("name") not in ours and not t.get("describes",{}).get("fromPlan")]
        base = {**case, **made["case"]}
        if serves or case.get("serves"):
            base["serves"] = serves
        if "tools" in made["case"]:
            base["tools"] = list(dict.fromkeys([*made["case"]["tools"], *case.get("tools",[])]))
        cases.append({**base, "tasks": [made["task"], *(made.get("tasks") or []), *copies, *others]})
        for spec_path, document in {made["specPath"]: made["spec"], **(made.get("specs") or {})}.items():
            spec = ROOT / spec_path
            if not spec.is_file() or json.loads(spec.read_text()) != document:
                write_json(spec, document)
                wrote.append(spec_path)
    changed = request if later else {**request, "tools": list(tools.values()), "cases": cases}
    wrong = problems(changed)
    if wrong:
        raise Problem("expanded, the request is not one:\n  " + "\n  ".join(wrong))
    if changed != request:
        write_json(path, as_filed(changed, path))
    print(json.dumps({"request": rel(path), "changed": changed != request, "specs": wrote,
                      "sourceRepositories": repository_map(request), "toolsAdded": added, "waiting": waiting,
                      # The plan's tasks: those written as the template's step under the plan's name, those the case has
                      # as tasks of its own, and those nothing serves yet (a case without the template: `add` or `map`).
                      **({"planTasks": {"written": plan_written, "kept": plan_kept, "notWritten": plan_left}} if plan_written or plan_kept or plan_left else {}),
                      # The runtimes each case's plan pins, which the case now carries (`planPins`; an exact one in its tools).
                      **({"planPins": plan_pinned} if plan_pinned else {}),
                      # A case read for a later assessment: what that assessment's plan asks for, none of it written.
                      **({"leftAsFiled": filed} if filed else {}),
                      # A case the template could not be asked for (two releases of one feature version): left as it was.
                      **({"refused": refused} if refused else {}),
                      "cases": [{"case": c["case"], "jdk": c.get("jdk"), "tools": c.get("tools"),
                                 "profile": next(((t.get("describes") or {}).get("profile") for t in c.get("tasks") or [] if t.get("name") == template.TASK), None)}
                                for c in cases if c.get("template")],
                      "next": [f"python3 jobs/setup.py pin {rel(path)}   (the request's tools changed: pin again)" if added else f"python3 jobs/setup.py tasks {rel(path)}"]
                              + ([f"python3 jobs/setup.py expand {rel(path)}   (again, once the pin job has brought the pins {len(waiting)} case(s) wait for)"] if waiting else [])},
                     indent=1))
    for row in refused:
        print(f"ERROR {row['why']}", file=sys.stderr)
    return 1 if refused else 0


def cmd_fallback(args) -> int:
    return edit_request(args, _fallback)


JDK_STORE = "~/.cache/in-the-loop/jdks"      # where a fetched JDK is held as a folder: one of the places `template.machine_jdks` reads


def cmd_hold_jdks(args) -> int:
    """Hold each JDK this request's lock pins as a `jdk-distribution` as a folder of this machine, once a resolution
    has fetched it: the archive the runner's pool keeps, read against the lock's digest, unpacked under
    ~/.cache/in-the-loop/jdks/ID and checked to be the release the lock names. The next `expand` then finds it as
    one of the machine's JDKs and names it as a `jdk`, pinned by its tree with its `release`, which is what the
    role gate of a project's proof reads (llm-dlc/tools/project_environment.py): one way a JDK gets here, by its
    publisher's checksum, and one form in which a later stage reads it. Nothing is fetched here, and a folder that
    is already held is read, not written again."""
    import pipeline as runner
    request = load(Path(args.request))
    try:
        lock = json.loads((ROOT / folder_of(request) / "input-lock.json").read_text())
    except (OSError, ValueError):
        raise Problem(f"compose the input lock first (python3 jobs/setup.py lock {rel(args.request)}): the JDKs to hold are the ones it pins")
    store = entry_store()
    router = storage.configured()
    if router and not os.environ.get("ITL_READINESS_STORE"):
        router.verify()
        store = readiness.Store(router.confined(f"inputs/{storage.name(store.access)}/readiness"), router, store.access)
    root = Path(os.environ.get("ITL_JDK_STORE") or JDK_STORE).expanduser()
    rows, wrong = [], 0
    for entry in lock["entries"]:
        if entry["kind"] != "jdk-distribution":
            continue
        row = {"tool": entry["id"].removeprefix("tool:"), "version": entry.get("version"), "sha256": entry.get("sha256")}
        rows.append(row)
        home = root / template.tool_id(row["tool"])
        fresh = False                                   # whether this call unpacked it: only then is a refused one this call's to remove
        if not (home / "release").is_file():
            pooled = store.pooled(entry.get("url") or "")
            if not entry.get("sha256") or pooled is None:
                row["state"] = "not fetched on this runner yet: a task that names it fetches it" if entry.get("sha256") else "not pinned"
                continue
            if pooled[1].get("sha256") != entry["sha256"]:
                row["state"], wrong = f"refused: the file this runner keeps from {entry['url']} is not the one the lock pins", wrong + 1
                continue
            into = root / f".{home.name}.{os.getpid()}"
            shutil.rmtree(into, ignore_errors=True)
            into.mkdir(parents=True)
            try:
                with tarfile.open(pooled[0]) as packed:
                    packed.extractall(into, filter="data")
                top = [child for child in into.iterdir()]
                if not ((top[0] if len(top) == 1 and top[0].is_dir() else into) / "release").is_file():
                    raise OSError("the archive holds no JDK: no release file at its top")
                os.replace(top[0] if len(top) == 1 and top[0].is_dir() else into, home)
                fresh = True
            except (OSError, tarfile.TarError) as e:
                row["state"], wrong = f"refused: the archive could not be unpacked ({type(e).__name__}: {str(e)[:160]})", wrong + 1
                continue
            finally:
                shutil.rmtree(into, ignore_errors=True)
        release = dict(re.findall(r'^([A-Z_]+)="?([^"\n]*)"?$', (home / "release").read_text(errors="replace"), re.M))
        is_ = release.get("JAVA_RUNTIME_VERSION") or release.get("JAVA_VERSION") or ""
        if entry.get("version") and not matches_release(is_, entry["version"]):
            row["state"], wrong = f"refused: what is held at {home} is {is_}, not the {entry['version']} the lock names", wrong + 1
            if fresh:
                shutil.rmtree(home, ignore_errors=True)      # nothing under that name that is not that release
                row["state"] = f"refused: the archive the lock pins unpacks to {is_}, not the {entry['version']} the lock names; nothing is held"
            continue
        row.update(state="held", path=str(home).replace(str(Path.home()), "~", 1), release=is_)
    print(json.dumps({"jdks": rows}, indent=1))
    return 1 if wrong else 0


def _fallback_rebuild(args, path: Path, request: dict, folder: str) -> int:
    """Emit `case.rebuild` entries on demand from the case's repository profile (`inputRepositories`) and its declared
    `-SNAPSHOT` dependencies, without eagerly rebuilding during `expand`."""
    case_id = args.rebuild
    case = next((c for c in request["cases"] if c["case"] == case_id), None)
    if case is None:
        raise Problem(f"the request has no case {case_id!r}: its cases are {', '.join(c['case'] for c in request['cases'])}")
    consumer_src = source_of(request, case["source"])
    repository = template.repository_of(consumer_src.get("url") or "")
    profile = template.profile_of(repository)
    inputs = list(profile.get("inputRepositories") or [])
    if not inputs:
        raise Problem(f"case {case_id}: profile {repository!r} declares no `inputRepositories` to rebuild from")
    if getattr(args, "source", None):
        wanted_src = args.source.strip().lower()
        inputs = [r for r in inputs if r["repository"].rstrip("/").rsplit("/", 1)[-1].lower() == wanted_src or r["repository"].lower() == wanted_src]
        if not inputs:
            raise Problem(f"case {case_id}: profile {repository!r} has no inputRepository matching {args.source!r}")
    mirror = storage.host_path(consumer_src["mirror"])
    fix = (case.get("revisions") or {}).get("fix")
    base = ((template.options_of(case) or {}).get("base") or profile.get("base") or "").strip("/")
    snaps = template.declared_snapshots(mirror, fix, base) if fix and (mirror / "HEAD").is_file() else []
    record_ = json.loads((ROOT / folder / "setup-record.json").read_text()) if (ROOT / folder / "setup-record.json").is_file() else None
    withheld_row = next((w for w in (record_ or {}).get("withheld") or [] if w.get("case") == case_id and w.get("task") == template.TASK), None)
    default_why = (getattr(args, "why", None) or
                   (f"rebuild drifted or missing -SNAPSHOT input after {template.TASK} was withheld ({withheld_row.get('outcome')}: {str(withheld_row.get('why') or '')[:160]})"
                    if withheld_row else "rebuild drifted or missing -SNAPSHOT input at the case's fix commit time"))

    def match_version(inp: dict) -> str | None:
        if getattr(args, "version", None):
            return args.version
        repo_slug = inp["repository"].rstrip("/").rsplit("/", 1)[-1].lower()
        provides = [p.lower() for p in inp.get("provides") or []]
        artifacts = {p.split(":", 1)[1] for p in provides if ":" in p}
        for s in snaps:
            coord = (s.get("coordinates") or "").lower()
            if coord and any(coord.startswith(p + ":") or coord.startswith(p) for p in provides):
                return s["version"]
        for s in snaps:
            prop = (s.get("property") or "").lower()
            if prop and (repo_slug in prop or any(art in prop for art in artifacts)):
                return s["version"]
        return None

    sources = list(request["sources"])
    existing_rebuild = list(case.get("rebuild") or [])
    added, calls = [], []
    for inp in inputs:
        version = match_version(inp)
        if not version:
            continue
        repo_path = inp["repository"].strip().rstrip("/")
        repo_url = repo_path if "://" in repo_path else f"https://{repo_path}.git"
        slug = repo_path.rsplit("/", 1)[-1]
        existing_src = next((s for s in sources if s["name"] == slug or (s.get("url") or "").rstrip("/").removesuffix(".git").lower() == repo_url.removesuffix(".git").lower()), None)
        if existing_src is None:
            if storage.configured():
                mirror_ref = storage.mirror_name({"url": repo_url})
            else:
                mirror_ref = str(Path(consumer_src["mirror"]).parent / f"{slug}.git")
            existing_src = {"name": slug, "url": repo_url, "mirror": mirror_ref}
            sources.append(existing_src)
        src_name = existing_src["name"]
        branch = getattr(args, "branch", None) or inp.get("branch") or "main"
        rebuild_tool = getattr(args, "tool", None) or inp.get("tool") or "maven"
        if any(r.get("source") == src_name and r.get("version") == version for r in existing_rebuild):
            continue
        row = {
            "source": src_name,
            "branch": branch,
            "version": version,
            "provides": list(inp.get("provides") or []),
            "why": default_why,
            **({"tool": rebuild_tool} if rebuild_tool != "maven" else {}),
        }
        existing_rebuild.append(row)
        added.append(row)
        calls.append({"case": case_id, "rely": "may-not",
                      "what": f"{case_id} rebuilds {src_name} ({version} on {branch}) at the case's fix commit time",
                      "why": default_why})
    if not added:
        raise Problem(f"case {case_id}: no profile inputRepository matched a declared -SNAPSHOT (pass --version / --source to specify explicitly)")
    new_cases = [{**c, "rebuild": existing_rebuild} if c["case"] == case_id else c for c in request["cases"]]
    changed = {**request, "sources": sources, "cases": new_cases}
    wrong = problems(changed)
    if wrong:
        raise Problem("with the rebuild entry the request is not valid:\n  " + "\n  ".join(wrong))
    write_json(path, as_filed(changed, path))
    numbers = []
    for call in calls:
        said = argparse.Namespace(request=str(path), by="python3 jobs/setup.py fallback --rebuild",
                                  what=call["what"], why=call["why"], case=call["case"], rely=call["rely"], supersedes=None)
        import io
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            _judge(said)
        numbers.append(json.loads(printed.getvalue())["number"])
    print(json.dumps({"request": rel(path), "case": case_id, "rebuilds": added, "judgments": numbers,
                      "next": [f"python3 jobs/setup.py pin {rel(path)}   (pin the rebuilt input revision, then lock, expand, and tasks)"]}, indent=1))
    return 0


def _fallback(args) -> int:
    """The ladder for a template case whose `landed-tests` was withheld because a SNAPSHOT its build needs has gone
    from every repository the request names (VF-097 item 12). One step a call, each recorded as a judgment call of
    this command's, with the condition the case's claims then carry:

    1. the changed module built from its exact pinned sources (a task `exact-sources`), where the case has none yet;
    2. where that task was withheld too, the released inputs: the release of the pin's own version and the ones
       beside it, for each side, under the user's standing decision of 2026-11-26.
    Or, with `--rebuild CASE`, emit an on-demand `rebuild` entry from `profile.inputRepositories` and the case's
    declared `-SNAPSHOT` dependencies.

    Nothing is added to a case that is ready, or whose task was withheld for another reason: that is the agent's."""
    path = Path(args.request)
    request = load(path)
    folder = folder_of(request)
    if getattr(args, "rebuild", None):
        return _fallback_rebuild(args, path, request, folder)
    record_ = json.loads((ROOT / folder / "setup-record.json").read_text()) if (ROOT / folder / "setup-record.json").is_file() else None
    if record_ is None:
        raise Problem(f"write the setup record first (python3 jobs/setup.py record {rel(path)}): the ladder reads what was withheld from it")
    withheld = {(row.get("case"), row.get("task")): row for row in record_["withheld"]}
    cases, steps, calls = [], [], []
    for case in request["cases"]:
        gone = template.gone_parent(withheld.get((case["case"], template.TASK)) or {}) if case.get("template") else None
        names = {t["name"] for t in case.get("tasks") or []}
        if gone is None:
            cases.append(case)
        elif template.SOURCES not in names:
            cases.append({**case, "tasks": [*case["tasks"], template.exact_sources_task(case, folder, gone)]})
            steps.append({"case": case["case"], "step": "exact-sources", "gone": gone})
            calls.append({"case": case["case"], "rely": "may-not",
                          "what": f"{case['case']} is built from its exact pinned sources (the task {template.SOURCES}), since its build cannot be configured: "
                                  "evidence about the module's own classes as javac compiles them, not about the project's build, its plugins or the artifact it publishes",
                          "why": f"its landed-tests task was withheld at the fetch stage: {gone} is gone from every repository the request names, and the pin's "
                                 "sources, resources and version template need no parent to compile (the first step of the ladder, before any release)"})
        elif (case["case"], template.SOURCES) in withheld and not case.get("released"):
            source = source_of(request, case["source"])
            mirror, revisions = storage.host_path(source["mirror"]), case["revisions"]
            diff = git(mirror, "diff", "--no-renames", "--name-only", revisions["parent"], revisions["fix"]).stdout.decode().split()
            sides = {side: template.release_candidates(mirror, commit, diff, request.get("resolveFrom") or []) for side, commit in revisions.items()}
            if not sides["fix"]:
                cases.append(case)
                steps.append({"case": case["case"], "step": "none", "why": "the pin's own POM names no SNAPSHOT version to find releases beside"})
                continue
            cases.append({**case, "released": {"candidates": sides["fix"], "revision": "fix", "against": "parent"}})
            if sides["parent"] and f"{case['case']}-parent-release" not in {c["case"] for c in request["cases"]}:
                cases.append({"case": f"{case['case']}-parent-release", "source": case["source"], **({"pullRequest": case["pullRequest"]} if case.get("pullRequest") else {}),
                              "revisions": dict(revisions), "tasks": [], "released": {"candidates": sides["parent"], "revision": "parent", "against": "fix"}})
            steps.append({"case": case["case"], "step": "released-inputs", "gone": gone, "candidates": [c["coordinates"] for c in sides["fix"]]})
            calls.append({"case": case["case"], "rely": "may-not",
                          "what": f"{case['case']} is set up from released inputs ({', '.join(c['coordinates'] for c in sides['fix'])}; the parent side against "
                                  f"{', '.join(c['coordinates'] for c in sides['parent']) or 'none'}): a release whose sources hold the pin's changed files is a "
                                  "released input, and is not a build of the revision",
                          "why": f"{gone} is gone, and the exact-sources build was withheld as well "
                                 f"({withheld[(case['case'], template.SOURCES)].get('outcome')}): the second step of the ladder, under {template.DECISION}"})
        else:
            cases.append(case)
    changed = {**request, "cases": cases}
    wrong = problems(changed)
    if wrong:
        raise Problem("with the ladder's step the request is not one:\n  " + "\n  ".join(wrong))
    if changed != request:
        write_json(path, as_filed(changed, path))
    numbers = []
    for call in calls:
        said = argparse.Namespace(request=str(path), by="python3 jobs/setup.py fallback (the built-in ladder for a SNAPSHOT parent that has gone)",
                                  what=call["what"], why=call["why"], case=call["case"], rely=call["rely"], supersedes=None)
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            _judge(said)
        numbers.append(json.loads(printed.getvalue())["number"])
    released_now = any(s["step"] == "released-inputs" for s in steps)
    print(json.dumps({"request": rel(path), "steps": steps, "judgments": numbers,
                      "next": ([f"python3 jobs/setup.py pin {rel(path)}   (released inputs are part of what is pinned: pin again, then lock)"] if released_now else
                               [f"python3 jobs/setup.py tasks {rel(path)}"] if steps else ["nothing: no template task is withheld for a SNAPSHOT that has gone"])}, indent=1))
    return 0


def edit_request(args, edit):
    import assembly_records
    path = Path(args.request).resolve()
    with assembly_records.collector_lock(ROOT / "verification/.state/setup-edits" / sha256(str(path).encode())):
        return edit(args)


def _add(args) -> int:
    """One more task for a case, asked mid-proof: the case, the task, and what the agent is missing."""
    path = Path(args.request)
    request = load(path)
    case = next((c for c in request["cases"] if c["case"] == args.case), None)
    if case is None:
        raise Problem(f"the request has no case {args.case!r}: its cases are {', '.join(c['case'] for c in request['cases'])}")
    try:
        task = json.loads(Path(args.task).read_text() if not args.task.lstrip().startswith("{") else args.task)
    except (OSError, ValueError) as e:
        raise Problem(f"--task: not a task: {e}")
    if not isinstance(task, dict):
        raise Problem("--task: a task is one object: {\"name\", \"level\", \"steps\", ...}")
    task = {**task, "missing": one_line(args.missing), "askedBy": one_line(args.by)}
    if task in (case.get("tasks") or []):
        print(json.dumps({"request": rel(path), "case": args.case, "task": task["name"], "already": True}))
        return 0
    if any(t.get("name") == task.get("name") for t in case.get("tasks") or []) and not args.replace:
        raise Problem(f"case {args.case} already has a task {task.get('name')!r}: give this one a name of its own, or say --replace to put it in the other's "
                      "place (the other's job is then superseded)")
    changed = {**request, "cases": [{**c, "tasks": [t for t in c.get("tasks") or [] if t.get("name") != task.get("name")] + [task]} if c is case else c
                                    for c in request["cases"]]}
    wrong = problems(changed)
    if wrong:
        raise Problem("with that task the request is not one:\n  " + "\n  ".join(wrong))
    import immutable
    addition = {"case": args.case, "task": task, "previous": next((t for t in case.get("tasks", []) if t["name"] == task["name"]), None)}
    event = immutable.encoded(addition)
    immutable.publish(path.parent / "task-additions" / (immutable.digest(event) + ".json"), event)
    write_json(path, as_filed(changed, path))
    print(json.dumps({"request": rel(path), "case": args.case, "task": task["name"], "next": [f"python3 jobs/setup.py tasks {rel(path)}"]}, indent=1))
    return 0


def cmd_map(args) -> int:
    return edit_request(args, _map)


def _map(args) -> int:
    """Record that a task the plan names is served by another task of the case. The mapping is the setup's word for
    which task; whether that task meets the plan's role is read from its receipt (`plan_coverage`), by `record`,
    by the handoff a setup's landing writes and by the proof stage's gate."""
    path = Path(args.request)
    request = load(path)
    case = next((c for c in request["cases"] if c["case"] == args.case), None)
    if case is None:
        raise Problem(f"the request has no case {args.case!r}: its cases are {', '.join(c['case'] for c in request['cases'])}")
    plan = plan_of(case)
    named = plan_tasks(plan) if plan else {}
    if args.plan_task not in named:
        raise Problem(f"the plan of case {args.case} names no task {args.plan_task!r}" + (f": it names {', '.join(sorted(named))}" if named else
                      ": the case has no plan to read (`comparison` names the folder its plan.json is in)"))
    tasks = [t["name"] for t in case.get("tasks") or []]
    if args.task not in tasks or args.task == args.plan_task:
        raise Problem(f"--task names another task of case {args.case}, which serves the plan's {args.plan_task!r}: its tasks are {', '.join(tasks) or 'none'}")
    mapping = {"planTask": args.plan_task, "task": args.task, "by": one_line(args.by), "why": one_line(args.why)}
    current = next((m for m in case.get("serves") or [] if m.get("planTask") == args.plan_task), None)
    if current and {k: current.get(k) for k in mapping} == mapping and not mapping_unrecorded(path.parent, args.case, current):
        print(json.dumps({"request": rel(path), "case": args.case, "planTask": args.plan_task, "task": args.task, "already": True}))
        return 0
    import immutable
    mapping["at"] = now()
    # The mapping's own record: who said which task serves which, why and when, kept under its digest beside the
    # request. The request's entry names it (`event`), and the handoff and the gate take a mapping only with it.
    event = immutable.encoded({"schema": MAPPING, "case": args.case, **mapping, "roles": named[args.plan_task], "previous": current})
    mapping["event"] = immutable.digest(event)
    changed = {**request, "cases": [{**c, "serves": [m for m in c.get("serves") or [] if m.get("planTask") != args.plan_task] + [mapping]} if c is case else c
                                    for c in request["cases"]]}
    wrong = problems(changed)
    if wrong:
        raise Problem("with that mapping the request is not one:\n  " + "\n  ".join(wrong))  # before anything is kept
    saved = path.parent / "task-mappings" / (mapping["event"] + ".json")
    immutable.publish(saved, event)
    write_json(path, as_filed(changed, path))
    print(json.dumps({"request": rel(path), "case": args.case, "planTask": args.plan_task, "task": args.task, "roles": named[args.plan_task],
                      "event": rel(saved), "next": [f"python3 jobs/setup.py record {rel(path)}   (it reads the mapped task's receipt against the plan's role)"]}, indent=1))
    return 0


def cmd_staged(args) -> int:
    return edit_request(args, _staged)


def _staged(args) -> int:
    """Record where a task's steps put the archives they keep, when it is not the side's folder itself."""
    path = Path(args.request)
    request = load(path)
    case = next((c for c in request["cases"] if c["case"] == args.case), None)
    task = next((t for t in (case or {}).get("tasks") or [] if t.get("name") == args.task), None)
    if task is None:
        raise Problem(f"the request has no task {args.task!r} of a case {args.case!r}")
    place = args.at.strip("/")
    changed = {**request, "cases": [{**c, "tasks": [{**t, "staged": place} if t is task else t for t in c.get("tasks") or []]} if c is case else c
                                    for c in request["cases"]]}
    wrong = problems(changed)
    if wrong:
        raise Problem("with that place the request is not one:\n  " + "\n  ".join(wrong))
    if changed != request:
        write_json(path, as_filed(changed, path))
    print(json.dumps({"request": rel(path), "case": args.case, "task": args.task, "staged": place, "changed": changed != request,
                      "next": [f"python3 jobs/setup.py record {rel(path)}"]}, indent=1))
    return 0


def judgment_path(request):
    member = next(iter(reused(request).values()), None)
    if member:
        return (ROOT / member["for"]).parent / "setup-judgments.json"
    return ROOT / folder_of(request) / "judgments.json"


def read_judgments(request: dict) -> list[dict]:
    shared = ROOT / folder_of(request) / "judgments.json"
    calls = []
    for path in dict.fromkeys([shared, judgment_path(request)]):
        if path.is_file():
            calls.extend(json.loads(path.read_text()))
    return calls


def cmd_judge(args) -> int:
    return edit_request(args, _judge)


def _judge(args) -> int:
    request = load(args.request)
    target = judgment_path(request)
    calls = read_judgments(request)
    own = json.loads(target.read_text()) if target.is_file() else []
    import immutable
    fields = {"by": one_line(args.by), "what": one_line(args.what), "why": one_line(args.why),
              **({"case": args.case} if args.case else {}), **({"rely": args.rely} if args.rely else {}),
              **({"supersedes": args.supersedes} if args.supersedes is not None else {})}
    duplicate = next((n for n,c in enumerate(calls, 1) if {k:v for k,v in c.items() if k != "at"} == fields), None)
    if duplicate:
        print(json.dumps({"judgments": rel(target), "number": f"J{duplicate}", "already": True}))
        return 0
    if args.supersedes is not None:
        # A call is withdrawn by the one that replaces it, never by deleting it: the record keeps both, and the old one
        # is marked and no longer counted under what may or may not be relied on.
        if not 1 <= args.supersedes <= len(calls):
            raise Problem(f"--supersedes {args.supersedes}: there is no judgment J{args.supersedes} on file ({len(calls)} so far; "
                          "`setup.py record` numbers them)")
        taken = next((n for n, c in enumerate(calls, 1) if c.get("supersedes") == args.supersedes), None)
        if taken:
            raise Problem(f"J{args.supersedes} is superseded already, by J{taken}: supersede J{taken} instead")
    identity = immutable.digest(immutable.encoded(fields))
    event = target.parent / "judgment-events" / (identity + ".json")
    # An event already kept (a `judge` that was interrupted before the list was written) is read as the event it is.
    # Until 2026-12-06 it was read with the request's own loader, which refused it as "not a setup request".
    call = json.loads(event.read_text()) if event.is_file() else {**fields, "at": now()}
    immutable.publish(event, immutable.encoded(call))
    write_json(target, [*own, call])
    print(json.dumps({"judgments": rel(target), "number": f"J{len(calls) + 1}", "recorded": call}, indent=1))
    return 0


def cmd_record(args) -> int:
    request = load(args.request)
    view = queue_view()
    on_file = ROOT / folder_of(request) / "input-lock.json"
    # The lock the record reads is the one the jobs' outputs give now. One on file that differs is refused; with none
    # on file, or none to compose yet, the record says that nothing is pinned.
    unpinned = None
    try:
        lock = read_lock(request, rel(args.request), view) if on_file.is_file() else None
    except Problem as e:
        lock, unpinned = None, str(e)
        try:      # a lock that is blocked, and on file as the outputs give it, is shown with what blocks it
            composed = compose_lock(request, rel(args.request), view)
            if composed.get("state") == "blocked" and json.loads(on_file.read_text()) == composed:
                lock, unpinned = composed, None
        except (Problem, ValueError, OSError):
            pass
    document = record(request, rel(args.request), lock, view, read_judgments(request), unpinned)
    folder = ROOT / folder_of(request)
    # A request read for a later assessment (`for_this_assessment`): the record in the request's folder is its own
    # setup's, written for the plan that setup answered to, and outside what a later assessment's phase may land.
    # It is left as it is. What this assessment's plan is owed is in the page it asked for, and in what is printed.
    later = reused(request, args.request)
    all_cases = {c["case"] for c in request.get("cases") or [] if isinstance(c, dict) and c.get("case")}
    requested_cases = set(getattr(args, "case", None) or ())
    if requested_cases:
        if unknown := sorted(requested_cases - all_cases):
            raise Problem(f"no case {', '.join(unknown)} in {rel(args.request)}")
        scoped_cases = requested_cases
    elif later and not getattr(args, "all_cases", False) and len(all_cases) > len(later):
        scoped_cases = set(later)
    else:
        scoped_cases = None
    view_doc = filter_record(document, scoped_cases, all_cases) if scoped_cases else document
    section = render(view_doc)
    wrote = []
    member_files = []
    if later:
        member = (ROOT / next(iter(later.values()))["for"]).parent
        write_json(member / "member-setup.json", document)
        (member / "member-setup.md").write_text(f"# Setup for {next(iter(later))}\n\n{section}")
        member_files = [rel(member / "member-setup.json"), rel(member / "member-setup.md")]
        if not args.into:
            wrote.extend(member_files)
    if not later and not requested_cases:
        write_json(folder / "setup-record.json", document)
        (folder / "setup-record.md").write_text(f"# Setup record of {request['batch']}\n\n{render(document)}")
        wrote = [rel(folder / "setup-record.json"), rel(folder / "setup-record.md")]
    if args.into:
        page = Path(args.into)
        if later and page.resolve() in {(folder/"setup-record.md").resolve(), (folder/"setup-record.json").resolve()}:
            raise Problem("the shared setup record belongs to its family; select the member's page")
        page.write_text(into_page(page.read_text() if page.is_file() else f"# Setup of {request['batch']}\n", section))
        wrote.append(rel(page))
    print(json.dumps({"record": wrote, **({"memberRecord":member_files} if member_files else {}),
                      "asked": len(view_doc["asked"]), "ready": len(view_doc["ready"]), "withheld": len(view_doc["withheld"]),
                      "judgments": len(view_doc["judgments"]),
                      **({"scopedTo": view_doc["scopedTo"]} if view_doc.get("scopedTo") else {}),
                      **({"readFor": {case: {"comparison": was["for"], "requestNames": was["filed"]} for case, was in later.items()},
                          "leftAsFiled": [rel(folder / "setup-record.json"), rel(folder / "setup-record.md")]} if later else {}),
                      **({"plan": {"complete": view_doc["plan"]["complete"],
                                   "tasks": [{k: r[k] for k in ("case", "planTask", "roles", "state", "task") if k in r} for r in view_doc["plan"]["tasks"]],
                                   **({"runtime": [{k: r[k] for k in ("case", "role", "task", "needs")} for r in view_doc["plan"]["runtime"]]}
                                      if view_doc["plan"].get("runtime") else {})}}
                         if view_doc.get("plan") else {}),
                      # What readied a task and no build profile holds: flagged here and in the record until it is there.
                      **({"unprofiled": [{k: r[k] for k in ("case", "kind", "profile", "lacking")} for r in view_doc["unprofiled"]]} if view_doc.get("unprofiled") else {})},
                     indent=1))
    for row in view_doc.get("unprofiled") or []:
        print(f"warn  {row['case']}: {'; '.join(row['lacking'])} is in no build profile: put it into {row['profile']} with its reason, revisions and judgment",
              file=sys.stderr)
    # A task the plan names that is neither ready nor mapped: the record is written, says so under what was withheld,
    # and the command fails, so that the setup does not end as complete (its landing would be refused the same way).
    left = [*incomplete((view_doc.get("plan") or {}).get("tasks") or []), *((view_doc.get("plan") or {}).get("runtime") or [])]
    for row in left:
        print(f"ERROR {row['case']}: the setup is not complete: {row['why']}", file=sys.stderr)
    return 1 if left else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                     epilog="See jobs/README.md#setup-as-a-tool for submission and recovery. "
                                            "Whole-brief setups register both manifests with brief_queue.py batch submit ENTRY setup all FILE.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, func, about in (("check", cmd_check, "what the request asks for, and what is wrong with it"),
                              ("pin", cmd_pin, "write the manifest of the pin job; with --run, the pin job's own step"),
                              ("released", cmd_released, "a released-input job's step"),
                              ("lock", cmd_lock, "compose the input lock from what the pin job and the released-input jobs wrote"),
                              ("wait", cmd_wait, "wait briefly for this setup batch and read the pin output wherever it was collected"),
                              ("expand", cmd_expand, "write each template case's tools, task and spec, from the mirror, the build profile and this machine's JDKs"),
                              ("fallback", cmd_fallback, "the next step of the ladder for a task withheld because a SNAPSHOT parent has gone"),
                              ("hold-jdks", cmd_hold_jdks, "hold each JDK the lock pins as a distribution, once fetched, as a folder of this machine"),
                              ("tasks", cmd_tasks, "from the lock: a readiness operation a task, and the manifest of their jobs"),
                              ("add", cmd_add, "one more task for a case, asked mid-proof"),
                              ("map", cmd_map, "record that a task the case's plan names is served by another task of the case"),
                              ("staged", cmd_staged, "record where a task's steps put the archives they keep"),
                              ("judge", cmd_judge, "record a judgment call, for the setup record"),
                              ("record", cmd_record, "write the setup record from the lock and the receipts")):
        p = sub.add_parser(name, help=about)
        p.add_argument("request", help="the setup request (itl-setup-request/v1)")
        p.set_defaults(func=func)
        if name == "fallback":
            p.add_argument("--rebuild", metavar="CASE", help="emit an on-demand `rebuild` entry for CASE from its profile's `inputRepositories`")
            p.add_argument("--source", help="with --rebuild: select one inputRepository by name")
            p.add_argument("--branch", help="with --rebuild: branch to walk at the fix commit time (default main)")
            p.add_argument("--version", help="with --rebuild: explicit -SNAPSHOT version (default inferred from the pin's build files)")
            p.add_argument("--tool", choices=("maven", "gradle"), help="with --rebuild: build tool for the input repository")
            p.add_argument("--why", help="with --rebuild: rationale recorded on the rebuild entry and judgment")
        if name == "wait":
            p.add_argument("--phase", choices=("pin", "tasks"), default="pin")
            p.add_argument("--timeout", type=float, default=180, help="maximum seconds to wait in this cycle (default 180)")
        if name in ("pin", "released"):
            p.add_argument("--run", action="store_true", help="do the job's work: only a job's step says this")
            p.add_argument("--out", help="with --run: where the result is written")
            p.add_argument("--inputs", help="with --run: the digest of the request's inputs this job was written for (the manifest names it)")
        if name in ("released", "add", "judge", "map", "staged"):
            p.add_argument("--case", required=name in ("add", "map", "staged"))
        if name == "map":
            p.add_argument("--plan-task", required=True, help="the task as the plan names it (route.setupTask, environments.ROLE.task)")
            p.add_argument("--task", required=True, help="the task of the case that serves it")
            p.add_argument("--by", required=True, help="who maps it (a setup agent, of which run)")
            p.add_argument("--why", required=True, help="why that task serves the plan's")
        if name == "staged":
            p.add_argument("--task", required=True, help="the task whose steps keep the archives")
            p.add_argument("--at", required=True, help="where, under the side's folder ($CASE_JARS_TO/SIDE/): a folder, such as `main`")
        if name == "add":
            p.add_argument("--task", required=True, help="the task, as a file or as JSON: {\"name\", \"level\", \"steps\", \"outputs\", ...}")
            p.add_argument("--missing", required=True, help="what the agent is missing: what its work stopped for")
            p.add_argument("--by", required=True, help="who asks (a domain agent, of which run)")
            p.add_argument("--replace", action="store_true", help="put this task in the place of the case's task of the same name")
        if name == "judge":
            p.add_argument("--by", required=True, help="who made the call")
            p.add_argument("--what", required=True)
            p.add_argument("--why", required=True)
            p.add_argument("--rely", choices=["may", "may-not"], help="whether a domain agent may rely on what it decides")
            p.add_argument("--supersedes", type=int, metavar="N", help="the number of an earlier call this one replaces (J3 is 3): "
                           "the earlier one stays in the record, marked withdrawn, and is no longer relied on")
        if name == "record":
            p.add_argument("--into", help="a page whose `## Setup record` section is written (or replaced) as well")
            p.add_argument("--case", action="append", help="repeatable: scope the rendered record to the named case(s) without overwriting the batch record")
            p.add_argument("--all-cases", action="store_true", help="keep every case of a reused batch request instead of scoping to the reused case(s)")
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Problem as e:
        print(str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
