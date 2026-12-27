#!/usr/bin/env python3
"""The scripts under verification/, each with who calls it: an inventory to read before moving or removing one.

A script there may have no Python import anywhere and still be live: a committed job runs it by a command line,
a test loads it by a path it builds, a skill or a page names it. So every kind of caller is looked for:

  jobs      the `run` of a step of a committed job (by the script's path, or by its name from the step's folder),
            with the last such job and how it ended: the last revision the script is known to have worked at
  tests     a test file that names its path, or imports it by name after putting its folder on the path
  code      any other Python or shell file that does
  pages     a Markdown page, a skill, a hook or a settings file that names it (session logs under llm-dlc/traces
            are not pages)
  records   a page that records one run or one problem and directs no one: a brief or a results page under
            llm-dlc/loops, the findings. It shows that the script was used, not that anything still uses it

and each script gets a class from them: `shared runner code`, `compatibility entry point`, `test`, `supported
campaign replay` (a test, other code or a live page keeps it usable), `historical-only tool` (committed jobs ran
it, or a run's record names it, and nothing live does: it must stay where those jobs' commands and that record's
reader find it), or `orphan candidate` (no caller of any kind was found, which is a reason to look and not yet a
reason to delete).

A class is no stronger than what gives it: a script that only historical tools call is historical with them, and
one that only orphan candidates call is a candidate too (`settle`), so a helper does not look supported because a
script nothing uses imports it.

A page names a script by its path, by its file name from the script's own folder, or by its file name on a line
that also names the script's folder; code may also build the path from parts anywhere in the file. So a page that
reports what this inventory found should point at verification/scripts.md, not list the scripts: a list of orphan
candidates by path would be read as a record of each, and the next inventory would call them historical.

  python3 jobs/script_inventory.py            the page (verification/scripts.md) on stdout
  python3 jobs/script_inventory.py --write    write the page and verification/scripts.json
  python3 jobs/script_inventory.py --json
  python3 jobs/script_inventory.py --at REV [--json | --pair]    offline v1 page, JSON or both with evidence
  python3 jobs/script_inventory.py --callers SCRIPT --at REV [--json]    all matches at one local commit

Standard library only.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "itl-script-inventory/v1"
SOURCE_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
RECORDS = ("verification/jobs/", "verification/results/")
RUN_RECORDS = ("llm-dlc/loops/", "verification/findings")
SHARED = {"verification/layout.py": "where a job and its result are, by id; loaded by path from jobs/ and seven tools",
          "verification/capture.py": "hands the runner's and the collector's originals to the private archive"}
ENTRY = {"verification/pipeline.py": "runs jobs/pipeline.py under the name every committed job, hook and note uses"}
CLASSES = ("shared runner code", "compatibility entry point", "test", "supported campaign replay", "historical-only tool", "orphan candidate")


def tracked(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-s"], cwd=root, check=True, capture_output=True, text=True).stdout
    return [line.split("\t", 1)[1] + ("\0x" if line.startswith("100755") else "") for line in out.splitlines() if "\t" in line]


def scripts(files: list[str]) -> list[str]:
    """Every program under verification/ that is not a record: a .py or .sh file, or any file marked executable."""
    found = []
    for entry in files:
        path, _, executable = entry.partition("\0")
        if path.startswith("verification/") and not path.startswith(RECORDS) and (path.endswith((".py", ".sh")) or executable):
            found.append(path)
    return sorted(found)


def job_callers(root: Path, names: list[str]) -> dict[str, list[dict]]:
    """For each script, the committed jobs whose steps run it."""
    statuses = {}
    for index in (root / "verification/results").rglob("index.json"):
        try:
            for row in json.loads(index.read_text()).get("results", []):
                statuses[row["id"]] = (row.get("status"), row.get("sourceCommit"))
        except (OSError, ValueError, KeyError):
            continue

    def jobs():
        for path in sorted((root / "verification/jobs").rglob("*.json")):
            try:
                yield json.loads(path.read_text())
            except (OSError, ValueError):
                continue

    return _job_callers(names, statuses, jobs())


def _job_callers(names, statuses, jobs):
    by_name = {}
    for name in names:
        by_name.setdefault(Path(name).name, []).append(name)
    found = {name: [] for name in names}
    for job in jobs:
        hit = set()
        for step in job.get("steps") or []:
            run, cwd = str(step.get("run", "")), str(step.get("cwd") or ".").strip("./")
            for base, candidates in by_name.items():
                if base not in run:
                    continue
                # By its path from the repository's root, or by its path from the folder the step runs in or cd's to.
                starts = [cwd] if cwd else []
                starts += [m.strip("\"'./") for m in re.findall(r"cd\s+(\S+)\s*(?:&&|;)", run)]
                for name in candidates:
                    if name in run or any(name.startswith(s + "/") and os.path.relpath(name, s) in run for s in starts if s):
                        hit.add(name)
        for name in hit:
            status, source = statuses.get(job.get("id"), (None, None))
            found[name].append({"job": job.get("id"), "status": status, "sourceCommit": source})
    return found


def _page_candidates(root: Path, bases: set[str]) -> dict[str, set[str]] | None:
    """Use git grep over tracked page/record files to find which script basenames appear in each file,
    avoiding Python's multi-hundred-branch regex scan over hundreds of MB of data JSON."""
    if not bases or not (root / ".git").exists():
        return None
    cmd = ["git", "grep", "-o", "-I", "-F"]
    for base in sorted(bases):
        cmd += ["-e", base]
    cmd += ["--", "*.md", "*.json", "*.toml", "*.yml", "*.yaml",
            *(f":!{prefix.rstrip('/')}" for prefix in (*RECORDS, "llm-dlc/traces/")),
            ":!verification/scripts.md", ":!verification/scripts.json"]
    try:
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    except OSError:
        return None
    if r.returncode not in (0, 1):
        return None
    found: dict[str, set[str]] = {}
    if r.returncode == 0:
        for line in r.stdout.splitlines():
            path, sep, base = line.partition(":")
            if sep:
                found.setdefault(path, set()).add(base)
    return found


def _text_paths(files):
    for entry in files:
        path = entry.partition("\0")[0]
        if path.startswith(RECORDS) or path.startswith("llm-dlc/traces/") or path in ("verification/scripts.md", "verification/scripts.json"):
            continue
        kind = "tests" if Path(path).name.startswith("test_") and path.endswith(".py") else \
            "code" if path.endswith((".py", ".sh")) else "pages" if path.endswith((".md", ".json", ".toml", ".yml", ".yaml")) else None
        if kind is None:
            continue
        if kind == "pages" and path.startswith(RUN_RECORDS):
            kind = "records"
        yield path, kind


def text_callers(root: Path, files: list[str], names: list[str], *, page_hits: dict[str, set[str]] | None = None) -> dict[str, dict[str, list[str]]]:
    """For each script, the tests, the other code, the live pages and the run records that name it."""
    if page_hits is None and len(files) > 200:
        page_hits = _page_candidates(root, {Path(name).name for name in names})

    def texts():
        for path, kind in _text_paths(files):
            hits = None
            if kind in ("pages", "records") and page_hits is not None:
                hits = page_hits.get(path)
                if not hits:
                    continue
            try:
                yield path, kind, (root / path).read_text(errors="replace"), hits
            except OSError:
                continue

    return _text_callers(names, texts())


def _base_pattern(bases):
    return re.compile("|".join(sorted(map(re.escape, bases), key=len, reverse=True)))


def _text_callers(names, texts):
    found = {name: {"tests": [], "code": [], "pages": [], "records": []} for name in names}
    stems, bases = {}, {}
    for name in names:
        if name.endswith(".py"):
            stems.setdefault(Path(name).stem, []).append(name)
        bases.setdefault(Path(name).name, []).append(name)
    importing = re.compile(r"^\s*(?:import|from)\s+([A-Za-z_][A-Za-z0-9_]*)", re.M)
    any_base = _base_pattern(bases)
    for path, kind, text, matched_bases in texts:
        here = str(Path(path).parent)
        program = kind in ("tests", "code")
        imported = set(importing.findall(text)) if program else set()
        lines = None
        # Only the scripts whose file name is in the text, or whose module is imported, can be called from here.
        hit_bases = matched_bases if matched_bases is not None else set(any_base.findall(text))
        candidates = {n for base in hit_bases for n in bases[base]} | {n for stem in imported for n in stems.get(stem, [])}
        for name in sorted(candidates):
            if name == path:
                continue
            folder, base = str(Path(name).parent), Path(name).name
            # Named by its path, or by its file name from its own folder. From elsewhere, a program may build the
            # path from parts (the folder's name anywhere in the file is enough); a page has to name the folder on
            # the line that names the file, or every page that mentions an audit.py would call every audit.py.
            named = name in text or (base in text and folder == here)
            if not named and base in text and Path(folder).name in text:
                part = re.compile(r"(?<![\w-])" + re.escape(Path(folder).name) + r"(?![\w-])")
                if program:
                    named = bool(part.search(text))
                else:
                    lines = text.splitlines() if lines is None else lines
                    named = any(base in line and part.search(line) for line in lines)
            # Imported by name: from the same folder, or from a file that builds the folder's path (its last part is
            # in the text) and puts it on the import path, as verification/test_merged_pr_qualification.py does.
            by_import = Path(name).stem in imported and name.endswith(".py") and (
                folder == here or ("sys.path" in text and Path(folder).name in text) or (folder == "verification" and "verification" in text))
            if named or by_import:
                found[name][kind].append(path)
    return found


def classify(name: str, jobs: list, callers: dict) -> tuple[str, str]:
    if name in SHARED:
        return "shared runner code", SHARED[name]
    if name in ENTRY:
        return "compatibility entry point", ENTRY[name]
    if Path(name).name.startswith("test_"):
        return "test", "run by the default test run"
    pages = [p for p in callers["pages"] if not p.startswith(RUN_RECORDS)]
    records = callers.get("records", []) + [p for p in callers["pages"] if p.startswith(RUN_RECORDS)]
    if callers["tests"]:
        return "supported campaign replay", "a test names it, and the default test run runs that test"
    if callers["code"] or pages:
        return "supported campaign replay", "other code or a live page names it" + (", beside the jobs that ran it" if jobs else "")
    if jobs:
        return "historical-only tool", "committed jobs ran it, and nothing live names it: it stays where their commands find it"
    if records:
        return "historical-only tool", "a run's record names it, and no job, test, code or live page does: it stays for that record's reader"
    return "orphan candidate", "no caller of any kind was found"


LIVE = ("shared runner code", "compatibility entry point", "test", "supported campaign replay")


def settle(rows: list[dict]) -> list[dict]:
    """Lower a script that is supported only through scripts that are not: support comes from a test, a live page,
    code outside this inventory, or a supported script, and is followed from those (so two scripts that only call
    each other are not each other's support)."""
    by = {r["script"]: r for r in rows}
    held = {r["script"] for r in rows if r["class"] in LIVE and (
        r["class"] != "supported campaign replay" or r["tests"] or r["pagesCount"] or any(c not in by for c in r["code"]))}
    grew = True
    while grew:
        grew = False
        for r in rows:
            if r["class"] == "supported campaign replay" and r["script"] not in held and any(c in held for c in r["code"]):
                held.add(r["script"])
                grew = True
    lowered = [r for r in rows if r["class"] == "supported campaign replay" and r["script"] not in held]
    for r in lowered:
        r["class"] = None
    # Among those, what a committed job or a run's record names is historical, and so is what a historical tool calls.
    historical = {r["script"] for r in rows if r["class"] == "historical-only tool"}
    grew = True
    while grew:
        grew = False
        for r in lowered:
            if r["class"] is None and (r["jobs"] or r["recordsCount"] or any(c in historical for c in r["code"])):
                r["class"] = "historical-only tool"
                r["why"] = "committed jobs ran it, and only historical tools or orphan candidates call it: it stays where those commands find it" if r["jobs"] \
                    else "a run's record names it, and only historical tools or orphan candidates call it: it stays for that record's reader" if r["recordsCount"] \
                    else "nothing but historical tools call it: it stays with them"
                historical.add(r["script"])
                grew = True
    for r in lowered:
        if r["class"] is None:
            r["class"], r["why"] = "orphan candidate", "only orphan candidates call it"
    return rows


def replay_check(jobs: list, callers: dict) -> dict:
    """What would show that the script still works: a test that names it, or else the last job that passed with it."""
    if callers["tests"]:
        return {"kind": "test", "by": callers["tests"][0]}
    passed = [j for j in jobs if j["status"] == "passed"]
    if passed:
        return {"kind": "job", "by": passed[-1]["job"], "at": passed[-1]["sourceCommit"]}
    return {"kind": "none", "by": None}


def _rows(names, jobs, callers):
    rows = []
    for name in names:
        kind, why = classify(name, jobs[name], callers[name])
        ran = jobs[name]
        passed = [j for j in ran if j["status"] == "passed"]
        last = (passed or ran or [None])[-1]
        parts = name.split("/")
        rows.append({"script": name, "class": kind, "why": why, "owner": parts[1] if len(parts) > 2 else "the pipeline",
                     "jobs": len(ran), "lastJob": last and last["job"], "lastJobStatus": last and last["status"],
                     "lastWorkedAt": passed[-1]["sourceCommit"] if passed else None,
                     "replayCheck": {"kind": "test", "by": name} if kind == "test" else replay_check(ran, callers[name]),
                     "tests": callers[name]["tests"], "code": callers[name]["code"], "pages": callers[name]["pages"],
                     "pagesCount": len(callers[name]["pages"]), "records": callers[name]["records"],
                     "recordsCount": len(callers[name]["records"])})
    return settle(rows)


def inventory(root: Path = ROOT, *, files: list[str] | None = None, page_hits: dict[str, set[str]] | None = None) -> dict:
    files = tracked(root) if files is None else files
    names = scripts(files)
    rows = _rows(names, job_callers(root, names), text_callers(root, files, names, page_hits=page_hits))
    return _sample(rows)


def _sample(rows):
    for row in rows:
        row["pages"] = row["pages"][:6]
        row["records"] = row["records"][:6]
    counts = {kind: sum(1 for r in rows if r["class"] == kind) for kind in CLASSES}
    return {"schema": SCHEMA, "scripts": rows, "totals": {"unit": "scripts", "of": len(rows), "byClass": {k: n for k, n in counts.items() if n}}}


_JOB_INPUTS = (("verification/results/", "/index.json"), ("verification/jobs/", ".json"))


def _job_input(path):
    return any(path.startswith(prefix) and path.endswith(suffix) for prefix, suffix in _JOB_INPUTS)


def _result_output(path):
    """Use the running collector's layout, including flat, dated and undated results."""
    if __package__:
        from .records import layout
    else:
        from records import layout
    result = layout.result_id_of(path)
    return result is not None and result[1].startswith("outputs/")


def _pinned_jobs(read, files, names):
    """Fail the whole lookup if a job or a result index cannot be read."""
    def invalid_number(_):
        raise ValueError("invalid JSON number")

    def documents(prefix, suffix, *, indexes=False):
        paths = sorted((p for p in files if p.startswith(prefix) and p.endswith(suffix)), key=Path)
        for path, data in read(paths):
            try:
                doc = json.loads(data.decode(), parse_constant=invalid_number)
            except (ValueError, RecursionError):
                raise ValueError(f"unreadable JSON in {path}") from None
            # An output may itself be named index.json. Verify and parse it even when it supplies no rows.
            if indexes and not (isinstance(doc, dict) and "results" in doc) and _result_output(path):
                continue
            if not isinstance(doc, dict):
                raise ValueError(f"expected an object in {path}")
            yield path, doc

    statuses = {}
    for path, index in documents(*_JOB_INPUTS[0], indexes=True):
        if not isinstance(index.get("results"), list):
            raise ValueError(f"missing results list in {path}")
        for row in index["results"]:
            if (not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]
                    or any(row.get(k) is not None and not isinstance(row[k], str) for k in ("status", "sourceCommit"))):
                raise ValueError(f"invalid result in {path}")
            statuses[row["id"]] = (row.get("status"), row.get("sourceCommit"))

    def jobs():
        for path, job in documents(*_JOB_INPUTS[1]):
            if not isinstance(job.get("id"), str) or not job["id"] or not isinstance(job.get("steps"), list):
                raise ValueError(f"invalid job in {path}")
            for step in job["steps"]:
                if (not isinstance(step, dict) or not isinstance(step.get("run"), str)
                        or step.get("cwd") is not None and not isinstance(step["cwd"], str)):
                    raise ValueError(f"invalid job step in {path}")
            yield job

    return _job_callers(names, statuses, jobs())


def _pinned_row(script, names, files, read):
    kinds = dict(_text_paths(files))
    programs = [p for p, kind in kinds.items() if kind in ("code", "tests")]
    pages = [p for p, kind in kinds.items() if kind in ("pages", "records")]
    # An executable without a recognized text suffix must still have a readable blob.
    if script not in kinds:
        programs.append(script)

    def texts(paths, bases=None):
        for path, raw in read(paths):
            if path not in kinds:
                continue
            # The writer uses git grep -I for pages. Check all page blobs, but
            # avoid decoding binary content and pages without a relevant name.
            if bases is not None and (b"\0" in raw[:8000] or not any(base in raw for base in bases)):
                continue
            text = raw.decode(errors="replace").replace("\r\n", "\n").replace("\r", "\n")
            yield path, kinds[path], text, None

    callers = _text_callers(names, texts(programs))

    # Only the script and its transitive code callers can affect its class in settle().
    needed, todo = set(), [script]
    while todo:
        name = todo.pop()
        if name not in needed:
            needed.add(name)
            todo.extend(c for c in callers[name]["code"] if c in callers)
    bases = {Path(name).name.encode() for name in needed}
    mentions = _text_callers(names, texts(pages, bases))
    for name in needed:
        for kind in ("pages", "records"):
            callers[name][kind] = mentions[name][kind]
    jobs = _pinned_jobs(read, files, needed)
    row = next(r for r in _rows(sorted(needed), jobs, callers) if r["script"] == script)
    row["jobReferences"] = jobs[script]
    row["counts"] = {"jobs": row["jobs"], **{kind: len(paths) for kind, paths in callers[script].items()}}
    return row


def _objects():
    tools = str(ROOT / "llm-dlc/tools")
    if tools not in sys.path:
        sys.path.append(tools)
    import git_objects
    return git_objects


def _resolve(root, revision):
    if not revision or ":" in revision:
        raise ValueError("expected a local commit name")
    resolved = _objects().git(root, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}")
    commit = resolved.stdout.decode().strip()
    if resolved.returncode or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        raise ValueError("cannot resolve the requested local commit")
    return commit


def _object_id(kind, data, width):
    running = hashlib.new("sha1" if width == 40 else "sha256", b"%s %d\0" % (kind, len(data)))
    running.update(data)
    return running.hexdigest()


class _Tree:
    """One verified Git listing. Rebuild directory IDs to detect omissions even at a row boundary."""

    def __init__(self, root, commit):
        self.root = root
        self.commit = commit
        git = _objects().git
        raw = git(root, "cat-file", "commit", commit)
        if raw.returncode or _object_id(b"commit", raw.stdout, len(commit)) != commit:
            raise ValueError("cannot verify the input commit")
        header = raw.stdout.partition(b"\n")[0]
        if not re.fullmatch(rb"tree [0-9a-f]{%d}" % len(commit), header):
            raise ValueError("missing root tree")
        self.tree = header[5:].decode()
        listing = git(root, "ls-tree", "--full-tree", "-r", "-t", "-z", self.tree)
        if listing.returncode or (listing.stdout and not listing.stdout.endswith(b"\0")):
            raise ValueError("cannot read the complete commit tree")
        directories = {b"": (self.tree, bytearray())}
        self.files, self.entries, self.nonregular = {}, [], []
        for line in listing.stdout.split(b"\0")[:-1]:
            meta, raw_path = line.split(b"\t", 1)
            mode, kind, oid = meta.split()
            parent, _, leaf = raw_path.rpartition(b"/")
            if not leaf or parent not in directories or len(oid) != len(commit):
                raise ValueError("incomplete tree entry")
            directories[parent][1].extend(mode.lstrip(b"0") + b" " + leaf + b"\0" + bytes.fromhex(oid.decode()))
            if kind == b"tree" and mode == b"040000":
                directories[raw_path] = (oid.decode(), bytearray())
            elif kind == b"blob" and mode in (b"100644", b"100755"):
                path = raw_path.decode()
                self.files[path] = oid.decode()
                self.entries.append(path + ("\0x" if mode == b"100755" else ""))
            elif (mode, kind) in ((b"120000", b"blob"), (b"160000", b"commit")):
                self.nonregular.append(raw_path.decode())
            else:
                raise ValueError("unexpected Git entry mode or type")
        if any(_object_id(b"tree", data, len(commit)) != oid for oid, data in directories.values()):
            raise ValueError("incomplete or changed tree listing")

    def read(self, paths):
        """Stream the whole batch to its final status, sharing repeated blobs in this batch."""
        if not paths:
            return
        git_objects = _objects()
        remaining = Counter(self.files[path] for path in paths)
        blobs = git_objects.blobs(self.root, [(oid, None) for oid in remaining])
        shared = {}
        try:
            for path in paths:
                oid = self.files[path]
                if oid in shared:
                    data = shared[oid]
                else:
                    item = next(blobs, None)
                    if not item or item[0] != oid or git_objects.git_blob_id(item[2], len(oid)) != oid:
                        raise ValueError(f"blob differs from the tree for {path}")
                    data = item[2]
                remaining[oid] -= 1
                if remaining[oid]:
                    shared[oid] = data
                else:
                    shared.pop(oid, None)
                yield path, data
            path = "the complete blob batch"
            if next(blobs, None) is not None:
                raise ValueError("extra blob in batch")
        except RuntimeError as exc:
            raise ValueError(f"could not read {path}: {exc}") from None
        finally:
            blobs.close()


def callers_at(root: Path, revision: str, script: str) -> dict:
    """Resolve once. Read the tree as data with the classifier running here."""
    answer = {"script": script, "commit": None, "classifier": "jobs/script_inventory.py",
              "classifierSha256": SOURCE_SHA256,
              "limits": ["Static matches in regular tracked files only. Dynamic or external callers may be missed.",
                         "Records are historical citations. A replay check names evidence and runs nothing.",
                         "Zero detected references do not establish that a script is safe to remove."]}
    try:
        with _objects().offline():
            answer["commit"] = _resolve(root, revision)
            tree = _Tree(root, answer["commit"])
            names = scripts(tree.entries)
            if script not in names:
                return dict(answer, state="missing", reason="no regular verification script at this path")
            return dict(answer, state="complete", **_pinned_row(script, names, tree.files, tree.read))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        return dict(answer, state="incomplete", reason=str(exc))


class InventoryError(ValueError):
    """The pin did not yield a complete inventory pair."""


@dataclass(frozen=True)
class InventoryAt:
    commit: str
    tree: str
    input_sha256: str
    outputs: Mapping[str, bytes]
    classifier_sha256: str = SOURCE_SHA256
    renderer_sha256: str = SOURCE_SHA256

    @property
    def digests(self):
        return {path: hashlib.sha256(data).hexdigest() for path, data in self.outputs.items()}

    def provenance(self):
        """Serializable evidence, separate from the two v1 files."""
        return dict(commit=self.commit, tree=self.tree, inputSha256=self.input_sha256, schema=SCHEMA,
                    classifier="jobs/script_inventory.py", classifierSha256=self.classifier_sha256,
                    renderer="jobs/script_inventory.py", rendererSha256=self.renderer_sha256,
                    outputs={p: dict(bytes=len(self.outputs[p]), sha256=h) for p, h in self.digests.items()})


def _base_candidates(names):
    """A short literal suffix finds possible file names without a many-way regex on every byte."""
    bases = {Path(name).name for name in names}
    endings = {}
    for base in bases:
        endings.setdefault(base[-3:], set()).add(len(base))

    def candidates(text):
        found = set()
        for suffix, lengths in endings.items():
            pos = text.find(suffix)
            while pos >= 0:
                end = pos + len(suffix)
                for size in lengths:
                    if end >= size and (base := text[end-size:end]) in bases:
                        found.add(base)
                pos = text.find(suffix, pos + 1)
        # Keep the classifier's leftmost, longest match for overlapping names.
        return found if len(found) <= 1 else set(_base_pattern(found).findall(text))

    return candidates


def _paired(tree):
    gaps = scripts(tree.nonregular)
    if gaps:
        raise InventoryError(f"nonregular script in the writer listing: {gaps[0]}")
    names = scripts(tree.entries)
    kinds = dict(_text_paths(tree.entries))
    candidates = _base_candidates(names)
    # Executables without a text suffix are scripts, though never sources of text matches.
    paths = list(kinds) + [name for name in names if name not in kinds]

    def texts():
        for path, raw in tree.read(paths):
            kind = kinds.get(path)
            if kind is None or kind in ("pages", "records") and b"\0" in raw[:8000]:
                continue
            text = raw.decode(errors="replace").replace("\r\n", "\n").replace("\r", "\n")
            hits = candidates(text)
            if hits or kind in ("tests", "code"):
                yield path, kind, text, hits

    jobs = _pinned_jobs(tree.read, tree.files, names)
    callers = _text_callers(names, texts())
    document = _sample(_rows(names, jobs, callers))
    inputs = hashlib.sha256()
    selected = set(paths)
    for entry in tree.entries:
        path, _, executable = entry.partition("\0")
        if path in selected or _job_input(path):
            identity = [path, "100755" if executable else "100644", tree.files[path]]
            inputs.update(json.dumps(identity, separators=(",", ":")).encode() + b"\n")
    outputs = {"verification/scripts.json": (json.dumps(document, indent=1) + "\n").encode(),
               "verification/scripts.md": (render(document) + "\n").encode()}
    return InventoryAt(tree.commit, tree.tree, inputs.hexdigest(), MappingProxyType(outputs))


def inventory_at(root: Path, revision: str) -> InventoryAt:
    """Render one complete pair offline or raise InventoryError without returning either file."""
    try:
        with _objects().offline():
            return _paired(_Tree(root, _resolve(root, revision)))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        raise InventoryError(str(exc)) from exc


def caller_report(answer: dict) -> str:
    lines = [f"{answer['script']} at {answer['commit'] or 'unresolved commit'}",
             f"Classifier {answer['classifier']}  SHA-256 {answer['classifierSha256']}"]
    if answer["state"] != "complete":
        return "\n".join([*lines, f"{answer['state']}: {answer['reason']}"])
    lines.append(f"{answer['class']} · {answer['why']}")
    for kind, count in answer["counts"].items():
        lines.append(f"{kind} ({count})")
        if kind == "jobs":
            lines.extend(f"  {row['job']}  {row['status'] or 'not collected'}  {row['sourceCommit'] or ''}".rstrip()
                         for row in answer["jobReferences"])
        else:
            lines.extend(f"  {path}" for path in answer[kind])
    replay = answer["replayCheck"]
    lines.append("Replay check  " + "  ".join(str(replay[k]) for k in ("kind", "by", "at") if replay.get(k)))
    return "\n".join([*lines, *answer["limits"]])


def render(document: dict) -> str:
    rows, totals = document["scripts"], document["totals"]
    out = ["# The scripts under `verification/`, and who calls each", "",
           "Generated by [`jobs/script_inventory.py`](../jobs/script_inventory.py) (`--write`); don't edit it by hand. A script here can be "
           "live with no Python import anywhere: a committed job runs it by a command line, a test loads it by a path it builds, a page "
           "names it. Read this before moving or removing one, and see [`llm-dlc/retired.md`](../llm-dlc/retired.md) for how one is retired.", "",
           "A brief, a results page or a finding that names a script is a *record*: it shows the script was used and keeps nothing "
           "usable, so it does not make a script supported. What would show that a script still works is the test in its row; where "
           "there is none, the last job that passed with it, run again at the commit it ran at (`replayCheck` and `lastWorkedAt` in "
           "[`scripts.json`](scripts.json)); a row with neither has no replay check. A script is no more supported than its callers: "
           "one that only historical tools call is historical with them, and one that only orphan candidates call is a candidate too.", "",
           f"{totals['of']} scripts: " + ", ".join(f"{n} {kind}" for kind, n in totals["byClass"].items()) + ".", ""]
    for kind in CLASSES:
        of = [r for r in rows if r["class"] == kind]
        if not of:
            continue
        out += [f"## {kind[0].upper() + kind[1:]} ({len(of)})", "", "| Script | Owner | Committed jobs that run it | Tests | Other callers |", "|---|---|---|---|---|"]
        for r in of:
            ran = f"{r['jobs']}, the last `{r['lastJob']}` ({r['lastJobStatus'] or 'not collected'})" if r["jobs"] else "none"
            others = [f"`{p}`" for p in r["code"][:3]] + ([f"{r['pagesCount']} page(s), such as `{r['pages'][0]}`"] if r["pages"] else []) \
                + ([f"{r['recordsCount']} run record(s), such as `{r['records'][0]}`"] if r["records"] else [])
            out.append(f"| `{r['script'].removeprefix('verification/')}` | {r['owner']} | {ran} | "
                       f"{', '.join(f'`{Path(t).name}`' for t in r['tests'][:3]) or 'none'} | {'; '.join(others) or 'none'} |")
        out.append("")
    return "\n".join(out)


def main(argv=None, *, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--write", action="store_true", help="write verification/scripts.md and verification/scripts.json")
    parser.add_argument("--json", action="store_true", help="print structured results")
    parser.add_argument("--callers", metavar="SCRIPT", help="list all detected callers of one repository-relative script at --at REV")
    parser.add_argument("--at", metavar="REV", help="read a local commit without fetching or writing")
    parser.add_argument("--pair", action="store_true", help="with --at, emit both v1 files as UTF-8 strings and separate provenance")
    args = parser.parse_args(argv)
    if args.pair and (not args.at or args.callers is not None or args.json or args.write):
        parser.error("use --pair only with --at REV")
    if args.callers is not None:
        if not args.callers or not args.at or args.write:
            parser.error("use --callers SCRIPT and --at REV together, without --write")
        answer = callers_at(root, args.at, args.callers)
        print(json.dumps(answer, indent=1) if args.json else caller_report(answer))
        return {"complete": 0, "missing": 1, "incomplete": 2}[answer["state"]]
    if args.at is not None:
        if args.write:
            parser.error("--at cannot write the checkout")
        try:
            result = inventory_at(root, args.at)
        except InventoryError as exc:
            print(f"incomplete: {exc}", file=sys.stderr)
            return 2
        if args.pair:
            texts = {path: data.decode() for path, data in result.outputs.items()}
            print(json.dumps(dict(provenance=result.provenance(), outputs=texts)))
        else:
            path = "verification/scripts.json" if args.json else "verification/scripts.md"
            print(result.outputs[path].decode(), end="")
        return 0
    document = inventory(root)
    if args.write:
        (root / "verification/scripts.json").write_text(json.dumps(document, indent=1) + "\n")
        (root / "verification/scripts.md").write_text(render(document) + "\n")
        print(f"wrote verification/scripts.md and verification/scripts.json: {document['totals']}")
    elif args.json:
        print(json.dumps(document, indent=1))
    else:
        print(render(document))
    return 0


if __name__ == "__main__":
    sys.exit(main())
