"""A batch of jobs from one manifest: one ordinary job a row, and a published map from rows to jobs.

A batch of 30 to 50 cases was, until 2026-11-27, one `submit` typed for each case and a wait improvised around
them (VF-072). A manifest says the batch once: a template of a job and the rows that fill it in.

    {"schema": "itl-job-batch/v1", "batch": "boot-s-setup", "title": "...", "created": "2026-11-28T09:00:00+00:00",
     "submitted": {"by": "the watcher", "run": "single-boot-s"},
     "template": {"title": "Build {row}", "description": "...", "purpose": "build", "resources": {...},
                  "steps": [{"name": "build", "run": "tools/build_case.sh {row} {module}"}], "outputs": ["out/{row}"]},
     "rows": [{"row": "S01", "vars": {"module": "core"}}, {"row": "S02", "vars": {...}, "override": {"priority": 5}}]}

`{name}` in any string of the template is the row's variable of that name (`{row}` is the row's own identity,
`{batch}` the batch's; `{{` and `}}` are braces). A row's `override` replaces top-level keys of the job after that.
`needs` may name another row (`{"row": "S01"}`), which becomes that row's job.

Submitting a manifest writes nothing a second submission of it would write differently: there is no clock and no
session in what it writes, so two sessions, two workspaces or a submission killed half way end with the same files.

  - **A row's work identity** is the digest of what it asks to be done: the steps, the environment, the outputs,
    the requirements, the prerequisites, the source revision, the purpose, the workload and the case. Not the
    title, the estimate or the priority.
  - **A job's id** is the batch's `created` time, its name, the row and the first characters of the work identity.
    A job whose file is already there with that work identity is left as it is, whoever wrote it.
  - **A commit that a row names** goes into its job as the full ID. What a name such as a branch means at a manifest's
    first submission is kept in the batch's history, so that the same manifest gives the same jobs after it has moved.
    A changed manifest is looked up again.
  - **A row whose work changed** (another revision, another task, other inputs) gets another id: a new job that
    names the old one under `supersedes`. That is not a retry. A rerun of the same job is an attempt of it
    (jobs/attempts.py), and a `resubmit` with other resources is a new job with the *same* work identity that
    supersedes the old one. The row's history in the map keeps the three apart: one entry a job, each with its
    work identity and why it came.
  - **The map** (`verification/batches/BATCH.json`) is written whole each time, from the manifest and what the
    rows already had, under a lock, after every job file.

Nothing is run here: a batch's jobs are committed and scheduled like any other.

Standard library only.
"""
from __future__ import annotations

import copy
import fcntl
import functools
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from batch_observation import Observation

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/
if str(CHECKOUT / "jobs") not in sys.path:
    sys.path.append(str(CHECKOUT / "jobs"))
import assembly_records
import immutable
import setup_permits

MANIFEST_SCHEMA = "itl-job-batch/v1"
MAP_SCHEMA = "itl-job-batch-map/v1"
VIEW_SCHEMA = "itl-job-batch-view/v1"
FOLDER = "verification/batches"
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}$")
# What a row asks to be done: a change to any of these is other work. Everything else describes or estimates it.
WORK_KEYS = ("purpose", "workload", "steps", "environment", "outputs", "requires", "needs", "source", "stopOnFailure", "case", "projectWork", "resultInputs")
# A row in one of these states is not going to change by waiting: it has a result, or it will not start as things are.
# Finished where this working copy cannot read it yet: its result is staged in another workspace, whose collect brings it.
STAGED_ELSEWHERE = "staged-elsewhere"
SETTLED = ("finished", "collected", "recorded-elsewhere", "blocked", "unschedulable", "invalid", "superseded")


COLLECTION_WINDOW = 30 * 60


def local_finish(row):
    """Whether a collect here brings its result. `heldBack` is held_back.mark's: a person looks at something first."""
    return row["state"] == "finished" and (row.get("result") or {}).get("where") != STAGED_ELSEWHERE and not row.get("heldBack")


def collection_window_end(status, *, now=None):
    """A rolling deadline from the first successful finish, including across restarts."""
    from datetime import datetime, timedelta, timezone

    now = now or datetime.now(timezone.utc)
    finished = [row for row in status["jobs"] if local_finish(row)]
    if not finished or status.get("drain") or status.get("collectedNotCommitted") or status.get("stagedForRelease"):
        return None
    needed = {
        need.get("by") or need.get("job")
        for job in status["jobs"]
        if not job.get("supersededBy") and job.get("state") in ("waiting", "queued", "deferred", "held")
        for need in job.get("needs") or [] if need.get("job")
    }
    requested = status.get("collectionRequestedAt") or 0
    first = now
    for row in finished:
        result = row.get("result") or {}
        if (row["id"] in needed or row.get("workload") == "resolution" or row.get("purpose") == "resolve"
                or result.get("status") != "passed" or result.get("attention") or result.get("pipelineError")):
            return None
        try:
            at = datetime.fromisoformat(result.get("finishedAt"))
            if not 0 <= (now - at).total_seconds() < COLLECTION_WINDOW:
                return None
            first = min(first, at)
            if at.timestamp() <= requested <= now.timestamp():
                return None
        except (TypeError, ValueError, OverflowError):
            return None
    return first + timedelta(seconds=COLLECTION_WINDOW)


class Problem(Exception):
    """A manifest that cannot be submitted as it is: every reason, found before anything is written."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def fill(value, variables: dict, where: str, problems: list[str]):
    """`value` with `{name}` replaced in every string of it, at any depth."""
    if isinstance(value, str):
        def one(m):
            if m[0] in ("{{", "}}"):
                return m[0][0]
            if m[1] not in variables:
                problems.append(f"{where}: no variable {m[1]!r} (it has {', '.join(sorted(variables)) or 'none'})")
                return m[0]
            return str(variables[m[1]])
        return re.sub(r"\{\{|\}\}|\{([A-Za-z_][A-Za-z0-9_]*)\}", one, value)
    if isinstance(value, list):
        return [fill(v, variables, where, problems) for v in value]
    if isinstance(value, dict):
        return {k: fill(v, variables, where, problems) for k, v in value.items()}
    return value


def after_briefs(job):
    """A retry or an idempotent submission must retain a row's admission condition."""
    return (job.get("links") or {}).get("afterBriefs")


def work_identity(job: dict) -> str:
    work = {k: job[k] for k in WORK_KEYS if k in job}
    if setup_permits.tagged(job):
        permit = setup_permits.owner(job)
        if not permit:
            raise Problem(["an early setup job needs one valid producer and generation"])
        # A job written before 2026-12-22 also names its brief's family, and its registered identity includes it.
        family = job["labels"].get("proof-family")
        work["earlySetup"] = {**permit, **({"family": family[0]} if family else {})}
    if scope := assembly_records.identity(job):
        work["assembly"] = scope
    return hashlib.sha256(json.dumps(work, sort_keys=True).encode()).hexdigest()


def stamp(created: str) -> str:
    """The UTC time a batch was created, as a job id begins: YYYYMMDD-HHMMSS."""
    digits = re.sub(r"\D", "", created)
    return f"{digits[:8]}-{digits[8:14]}"


def job_id(created: str, batch: str, row: str, work: str, slug) -> str:
    return f"{stamp(created)}-{slug(batch, 20)}-{slug(row, 20)}-{work[:8]}"


def manifest_digest(manifest: dict) -> str:
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def names_file(root: Path, batch: str, digest: str) -> Path:
    """What the names of commits in the manifest with this DIGEST meant at its first submission."""
    return root / FOLDER / "history" / batch / "commits" / f"{digest}.json"


def keep_names(file: Path, names: dict) -> None:
    """Keep the commits by their NAMES, so that a submission that is cut off can go on with them. The start of an ID is no name that moves."""
    moving = {name: commit for name, commit in names.items() if not commit.startswith(name.lower())}
    if file.is_file() and json.loads(file.read_bytes()) != moving:
        raise Problem(["another submission of this manifest was first, and the name of a commit has moved since. Submit it again"])
    if moving and not file.is_file():
        immutable.publish(file, immutable.encoded(moving))


def saved_commit(job: str, p) -> str | None:
    """The text that names the commit in a saved job. None if it names none, or if its file isn't here or can't be read."""
    path = p.layout.find_job(p.ROOT, job)
    try:
        return p.job_revision(json.loads(path.read_bytes())) if path else None
    except ValueError:
        return None


def rows_before(manifest: dict, p) -> dict:
    """The works that each row of the batch has had, and the text that names the commit in its current job."""
    rows = (read_map(p.ROOT, manifest["batch"]) or {}).get("rows") or {}
    return {row: ({past["work"] for past in at["history"]}, saved_commit(at["current"], p)) for row, at in rows.items()}


def keep_text(job: dict, text: str | None, works) -> None:
    """How a row's job names its commit is part of its work, so another name for the same commit would look like other work. This gives JOB the
    TEXT from before if it is the start of the same ID and makes the job one of the WORKS."""
    if text and "source" in job and job["source"]["revision"].startswith(text.lower()):
        before = {**job, "source": {"revision": text}}
        if work_identity(before) in works:
            job["source"] = before["source"]


def expand(manifest: dict, p, names: dict | None = None) -> list[dict]:
    """The job of each row, in the manifest's order, or Problem with everything that is wrong with the batch: the
    whole of it is checked before any of it is written. `p` is the pipeline module. NAMES gets the commit that each name means."""
    problems = []
    if manifest.get("schema") != MANIFEST_SCHEMA:
        problems.append(f"schema is {manifest.get('schema')!r}, not {MANIFEST_SCHEMA!r}")
    batch = manifest.get("batch")
    if not isinstance(batch, str) or not NAME.match(batch):
        problems.append(f"batch {batch!r} is not a name of lower-case letters, digits and hyphens")
    created = manifest.get("created")
    if not isinstance(created, str) or not re.fullmatch(r"\d{8}-\d{6}", stamp(created)):
        problems.append("no `created` time (such as 2026-11-28T09:00:00+00:00): the jobs' ids begin with it, and it is "
                        "what makes a second submission of the manifest give the same ids")
    template, rows = manifest.get("template"), manifest.get("rows")
    if not isinstance(template, dict):
        problems.append("no template: the job every row fills in")
    if not isinstance(rows, list) or not rows:
        problems.append("no rows")
    if problems:
        raise Problem(problems)
    # A project manifest can be assembled from several one-case manifests.
    # Never let the first case's header assign the others to a different run.
    parent = None
    if any(isinstance(r, dict) and "projectParent" in r for r in rows):
        parent = rows[0].get("projectParent") if isinstance(rows[0], dict) else None
        submitted = manifest.get("submitted")
        if (not isinstance(parent, str) or not NAME.fullmatch(parent) or not isinstance(submitted, dict)
                or submitted.get("run") != "single-" + parent or submitted.get("phase") != "domain"):
            raise Problem(["the registered project parent needs a matching domain submission"])
    before = functools.cache(lambda: rows_before(manifest, p))
    names = {} if names is None else names
    if (file := names_file(p.ROOT, batch, manifest_digest(manifest))).is_file():
        names.update(json.loads(file.read_bytes()))

    def look(name):      # one question and one answer for a name, however many rows give it
        if name not in names:
            names[name] = p.commit_id(name)
        return names[name]

    called = [r.get("row") if isinstance(r, dict) else None for r in rows]
    for name in sorted({n for n in called if called.count(n) > 1 and n is not None}):
        problems.append(f"row {name!r} is there {called.count(name)} times: a row's identity is its name")
    by_row = {}
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not isinstance(row.get("row"), str) or not row["row"].strip():
            problems.append(f"row {n}: no `row` to identify it by")
            continue
        where = f"row {row['row']}"
        if parent and row.get("projectParent") != parent:
            problems.append(f"{where}: wrong or missing project parent")
        variables = {**(row.get("vars") or {}), "row": row["row"], "batch": batch}
        job = fill(copy.deepcopy(template), variables, where, problems)
        job.update(copy.deepcopy(row.get("override") or {}))
        job.setdefault("case", row["row"])
        job["schema"] = p.JOB_SCHEMA_V2
        by_row.setdefault(row["row"], job)
    resolved = {}

    def identity(row, trail=()):
        """The row's job id, which needs the ids of the rows it needs first: a job names its prerequisites by id."""
        if row in resolved:
            return resolved[row]
        if row in trail:
            problems.append(f"row {row}: its prerequisites come back to itself ({' -> '.join((*trail, row))})")
            return None
        job = by_row[row]
        needs = []
        for need in job.get("needs") or []:
            if isinstance(need, dict) and "row" in need:
                if need["row"] not in by_row:
                    problems.append(f"row {row}: needs row {need['row']!r}, which the batch does not have")
                    continue
                other = identity(need["row"], (*trail, row))
                if other:
                    needs.append({"job": other})
            else:
                needs.append(need)
        if needs or "needs" in job:
            job["needs"] = needs
        if p.job_revision(job):
            works, text = before().get(row, ((), None))
            if work_identity(job) not in works:      # as it is written the row hasn't had this work yet
                if unknown := p.fix_commit(job, look):
                    problems.append(f"row {row}: {unknown}")
                    job.pop("source")         # there is nothing more to say about it
                keep_text(job, text, works)
        work = work_identity(job)
        if parent and (not job.get("projectWork") or job.get("labels", {}).get("proof-producer", [parent]) != [parent]):
            problems.append(f"row {row}: job does not belong to the registered project parent")
        resolved[row] = job_id(created, batch, row, work, p.slug)
        job["batch"] = {"id": batch, "row": row, "work": work}
        return resolved[row]

    out = []
    for row, job in by_row.items():
        if identity(row) is None:
            continue
        job["id"] = resolved[row]
        # Who and when, as the manifest says it: nothing of whoever happens to run the submission, so that two of
        # them write the same bytes. Who ran it is in their session's own record.
        job["submitted"] = {**(manifest.get("submitted") or {}), "at": created}
        job.pop("$schema", None)
        there = p.requests_there(job)
        p.stamp_format(job, operations=there)             # the level of the job format it needs, where that is above the first
        for problem in p.validate(job, "job.schema.json") or p.misplaced_requests(job, there):
            problems.append(f"row {row}: {problem}")
        out.append(job)
    ids = [j["id"] for j in out]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        problems.append(f"two rows give the job id {dup}: their names are the same once shortened; rename one")
    if problems:
        raise Problem(list(dict.fromkeys(problems)))
    return out


def map_path(root: Path, batch: str) -> Path:
    return Path(root) / FOLDER / f"{batch}.json"


def read_map(root: Path, batch: str) -> dict | None:
    views = Path(root) / FOLDER / "history" / batch / "views"
    if views.is_dir():
        return journal_head(views)
    try:
        document = json.loads(map_path(root, batch).read_text())
    except (OSError, ValueError):
        return None
    return document if isinstance(document, dict) and document.get("schema") == MAP_SCHEMA else None


def maps(root: Path) -> dict[str, dict]:
    folder = Path(root) / FOLDER
    found = {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        document = read_map(root, path.stem)
        if document:
            found[path.stem] = document
    return found


def _locked(root: Path, batch: str):
    folder = Path(root) / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    held = root / "verification/.state"       # not beside the maps: a lock file there would be committed with them
    held.mkdir(parents=True, exist_ok=True)
    lock = open(held / f"batch-{batch}.lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX)
    return lock


def map_pin(document):
    return immutable.digest(immutable.encoded(document)) if document is not None else None


def save_view(root, p, document, previous):
    """A manifest or supersession publishes its handoff before the mutable map is replaced."""
    folder = root / FOLDER / "history" / document["batch"] / "views"
    key = map_pin(document)
    prev = map_pin(previous)
    path = folder / (key + ".json")
    if key != prev or not path.is_file():
        # Row order is the submitted input order. Preserve the rendering order of the compatibility map as well
        # as verifying its canonical content digest.
        envelope = {"previous": prev if key != prev else None, "map": document}
        immutable.publish(path, (json.dumps(envelope, ensure_ascii=False, indent=2) + "\n").encode())
    p.write_json(map_path(root, document["batch"]), document)


def journal_head(folder):
    records = {}
    for path in folder.glob("*.json"):
        row = json.loads(path.read_bytes())
        if immutable.digest(immutable.encoded(row["map"])) != path.stem:
            raise Problem([f"damaged batch projection {path}"])
        records[path.stem] = row
    heads = set(records) - {r["previous"] for r in records.values()}
    if len(heads) != 1:
        raise Problem([f"batch {folder.parent.name} has competing successors: {', '.join(sorted(heads))}"])
    return records[heads.pop()]["map"]


def rebuild_views(root, p):
    repaired = []
    for folder in sorted((root / FOLDER / "history").glob("*/views")):
        with _locked(root, folder.parent.name):
            document = journal_head(folder)
            path = map_path(root, document["batch"])
            try:
                current = json.loads(path.read_bytes())
            except (ValueError, OSError):
                current = None
            if current != document:
                p.write_json(path, document)
                repaired.append(document["batch"])
    return repaired


def submit(manifest: dict, p, dry_run: bool = False, *, observation: Observation | None = None) -> dict:
    """Write the batch's jobs and its map, or (dry run) say what would be written. What it did, row by row:
    `written`, `there` (the same work, already a job: left as it is) or `superseded` (the row's work changed: a new
    job, naming the old one). A second submission of the same manifest, at the same time or after a first one was
    killed, ends with the same files.

    An optional private observation follows one invocation in memory. No observer is installed by default.
    Dry runs leave it untouched."""
    if dry_run:
        observation = None
    root = p.ROOT
    try:
        manifest = setup_permits.bind_manifest(manifest)
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise Problem([f"invalid setup manifest: {exc}"]) from None
    names = {}
    jobs = expand(manifest, p, names)          # the whole batch, before anything is written
    batch = manifest["batch"]
    manifest_hash = manifest_digest(manifest)
    recording = not dry_run and os.environ.get("ITL_EVENT_CLI")
    if recording and observation is None:
        try:
            import job_events
            observation = job_events.configured()
        except (ImportError, ValueError) as exc:
            recording = False
            print(f"ITL observer unavailable: {exc}", file=sys.stderr)
    if observation is not None:
        observation.begin(manifest, manifest_hash, jobs)
    attempt = None
    if recording and os.environ.get("ITL_EVENT_ATTEMPTS") == "1":
        try:
            import job_events
            attempt = job_events.prepare(root, observation=observation)
        except Exception:
            print("ITL batch attempt gap. Observer unavailable.", file=sys.stderr)
    lock = None if dry_run else _locked(root, batch)
    try:
        earlier = read_map(root, batch)
        if observation is not None:
            observation.before = map_pin(earlier)
        if earlier and earlier.get("created") != manifest["created"]:
            raise Problem([f"batch {batch} was created {earlier.get('created')}, and this manifest says {manifest['created']}: "
                           f"it is another batch (give it another name), or the manifest's `created` was changed (put it back)"])
        rows, report = dict((earlier or {}).get("rows") or {}), []
        made = {job["id"]: p.job_revision(job) for job in jobs}

        def resolved(item, action="map-only", path=None):
            # The row can keep a job that this manifest didn't make: a resubmitted one, or one of other work.
            commit = made[item["job"]] if item["job"] in made else saved_commit(item["job"], p)
            report.append({**item, **({"source": commit} if commit else {})})
            if observation is not None:
                observation.record(item, rows[item["row"]], action, path)

        keep = functools.cache(lambda: keep_names(names_file(root, batch, manifest_hash), names))      # once, before anything else is written

        def write(path, job):
            if not dry_run:
                keep()
                p.write_json(path, p.ordered({"$schema": p.schema_ref(path, "job.schema.json", True), **job}))

        journal = root / FOLDER / "history" / batch
        entry = journal / (manifest_hash + ".json")
        delivered = json.loads(entry.read_bytes()) if entry.is_file() else None
        if earlier and delivered and earlier["manifest"] not in (manifest_hash, delivered.get("previous")):
            # A delivered manifest is immutable. A delayed duplicate cannot withdraw a new row or undo a repair.
            for r in delivered["rows"]:
                resolved({"row": r, "job": rows[r]["current"], "did": "there"})
            if observation is not None:
                observation.after = observation.before
                observation.map_action = "unchanged"
            return {"batch": batch, "created": manifest["created"], "map": map_path(root, batch).relative_to(root).as_posix(),
                    "rows": report,
                    "jobs": [rows[r]["current"] for r in delivered["rows"]], "withdrawn": earlier.get("withdrawn", [])}
        for job in jobs:
            row, work = job["batch"]["row"], job["batch"]["work"]
            had = rows.get(row)
            if had and had["work"] != work and any(h["work"] == work for h in had["history"]):
                resolved({"row": row, "job": had["current"], "did": "there"})
                continue
            if had and had["work"] == work:
                # The row's work is what it was. Its current job may be a later one with the same work (a resubmission).
                current = p.layout.find_job(root, had["current"])
                if not current and had["current"] == job["id"]:
                    path = p.layout.new_job(root, job["id"])
                    if len(had["history"]) > 1:
                        job["supersedes"] = had["history"][-2]["job"]
                    write(path, job)
                    resolved({"row": row, "job": job["id"], "did": "written"}, "repair", path)
                    continue
                if current:
                    registered = json.loads(current.read_bytes())
                    if work_identity(registered) != work:
                        raise Problem([f"row {row}: the immutable work of its current job {had['current']} has changed"])
                    if after_briefs(registered) != after_briefs(job):
                        raise Problem([f"row {row}: its current job has a different afterBriefs condition"])
                resolved({"row": row, "job": had["current"], "did": "there"},
                         "reuse" if current else "map-only", current)
                continue
            path = p.layout.find_job(root, job["id"]) or p.layout.new_job(root, job["id"])
            if had:
                job["supersedes"] = had["current"]
            there = None
            if path.exists():
                try:
                    there = json.loads(path.read_text())
                except ValueError:
                    raise Problem([f"row {row}: {path.relative_to(root)} is there and is not JSON"])
                if ((there.get("batch") or {}) != job["batch"] or work_identity(there) != work
                        or after_briefs(there) != after_briefs(job)):
                    raise Problem([f"row {row}: {path.relative_to(root)} is there and is another job's"])
            if there is None:
                write(path, job)
            history = [*((had or {}).get("history") or []),
                       {"job": job["id"], "work": work, "why": "the row's work changed" if had else "submitted"}]
            rows[row] = {"current": job["id"], "work": work, "history": history}
            resolved({"row": row, "job": job["id"], "did": "superseded" if had else ("there" if there is not None else "written"),
                      **({"supersedes": had["current"]} if had else {})},
                     "write" if there is None else "reuse", path)
        order = [j["batch"]["row"] for j in jobs]
        gone = [row for row in rows if row not in order]
        document = {"schema": MAP_SCHEMA, "batch": batch, "title": manifest.get("title"), "created": manifest["created"],
                    "manifest": manifest_hash,
                    "rows": {row: rows[row] for row in order + gone},
                    # A row the manifest no longer has keeps its jobs and its history here: nothing is withdrawn silently.
                    **({"withdrawn": sorted(gone)} if gone else {})}
        if not dry_run:
            if not entry.is_file():
                keep()
                immutable.publish(entry, immutable.encoded({"manifest": manifest_hash, "batch": batch,
                                  "previous": (earlier or {}).get("manifest"), "rows": order,
                                  "jobs": {r: rows[r]["current"] for r in order}}))
            save_view(root, p, document, earlier)
            if observation is not None:
                observation.after = map_pin(document)
                observation.map_action = "saved"
        return {"batch": batch, "created": manifest["created"], "map": map_path(root, batch).relative_to(root).as_posix(),
                "rows": report, "jobs": [rows[row]["current"] for row in order], "withdrawn": sorted(gone)}
    finally:
        if lock:
            lock.close()
        if recording and observation.map_action:
            # The map is already durable. Never hold its lock across an
            # external call or turn telemetry failure into a submission retry.
            try:
                import job_events
                job_events.observe_batch(job_events.destination(root), observation, jobs, attempt=attempt)
            except (ImportError, OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
                if attempt is not None:
                    print("batch recorded locally, ITL observation gap. Outcome unconfirmed.", file=sys.stderr)
                else:
                    print(f"batch recorded locally, ITL observation gap: {exc}", file=sys.stderr)


def check_retry(root: Path, old: dict, job: dict):
    """A retry may re-estimate work, never change the definition behind a row."""
    of = old["batch"]
    if not NAME.fullmatch(of["id"]) or old["id"] != job["supersedes"]:
        raise Problem(["invalid batch or job identity"])
    # Older retries could add a source without updating the registered digest.
    # Even restoring that pin would change the job we were asked to retry.
    if work_identity(old) != of["work"]:
        raise Problem([f"{old['id']} already differs from its registered batch work"])
    if job["batch"] != of or work_identity(job) != of["work"] or after_briefs(job) != after_briefs(old):
        raise Problem([f"resubmitting {old['id']} would change its registered batch work"])


def follow(root: Path, p, old_job: dict, new_id: str, why: str, *, publish=None) -> bool:
    """Publish a retry after checking the local row under its lock. Advance only the current row."""
    of = old_job.get("batch")
    if not of:
        return False
    lock = _locked(root, of["id"])
    try:
        document = read_map(root, of["id"])
        if document is None and map_path(root, of["id"]).exists():
            raise Problem([f"unreadable batch map for {of['id']}"])
        if document is not None and document["batch"] != of["id"]:
            raise Problem(["batch map names another batch"])
        rows = document["rows"] if document else {}
        row = rows.get(of["row"])
        current = row and row["current"] == old_job["id"]
        if current and (row["work"] != of["work"] or not row["history"]
                        or row["history"][-1]["job"] != old_job["id"]):
            raise Problem([f"row {of['row']}: registered work or history differs from the current job"])
        if publish:
            # A local history can have entries without corresponding job files.
            for name, entry in rows.items():
                for past in entry["history"]:
                    if past["job"] == new_id:
                        raise Problem([f"job {new_id} already exists in batch history"])
                    if past["job"] == old_job["id"] and (name != of["row"] or past["work"] != of["work"]):
                        raise Problem([f"row {name}: retry conflicts with registered work"])
            publish()
        if not current:
            return False
        previous = copy.deepcopy(document)
        row["history"] = [*row["history"], {"job": new_id, "work": row["work"], "why": why}]
        row["current"] = new_id
        save_view(root, p, document, previous)
        return True
    finally:
        lock.close()


def view(document: dict, jobs_by_id: dict, drained: str | None = None) -> dict:
    """What became of every row of a batch (`itl-job-batch-view/v1`), from its map and the lifecycle view's rows by
    job id: the row's current job with its state, its reason and its result's status, and the jobs it had before.
    A row whose job nobody can find is `missing`, and counted as that.

    A row is **settled** when its job has a result this working copy can read, or will not start as things are and
    something in the queue is why (blocked, unschedulable, invalid). It is **held** when it will not start as
    things are and nothing in the queue is at fault: its job needs a runner of a newer line (the state `held`), or
    admission is stopped (`drained`: the drain's reason). Whoever waits for the batch is told so, and stops
    waiting: two waits of 2026-12-03 stayed open for hours over jobs that were held by design. A job whose result
    is staged in another workspace has finished and is not settled yet: nothing of it can be read here until that
    workspace's collect (a wait returned `settled` in that window, and the command after it found no output)."""
    rows, counts, statuses = [], {}, {}
    for name, entry in document["rows"].items():
        job, current = jobs_by_id.get(entry["current"]), entry["current"]
        # A job asked for again (`resubmit`) whose map in this working copy still names the old one: the newest job
        # that supersedes it is the row's, wherever the map was followed.
        seen = {current}
        while job and job.get("supersededBy"):
            later = next((i for i in reversed(job["supersededBy"]) if i in jobs_by_id and i not in seen), None)
            if later is None:
                break
            seen.add(later)
            job, current = jobs_by_id[later], later
        state = job["state"] if job else "missing"
        result = (job or {}).get("result") or {}
        held = (job.get("why") or "held") if state == "held" else drained if state in ("queued", "deferred", "waiting") and drained else None
        row = {"row": name, "job": current, **({"mapNames": entry["current"]} if current != entry["current"] else {}), "state": state,
               "why": job.get("why") if job else "no such job in the queue's commits or in the working copy",
               "reason": job.get("why") if job else "no such job in the queue's commits or in the working copy",   # the view's name for it
               **({"held": held} if held else {}),
               **({"awaitsCollect": result.get("root")} if state == "finished" and result.get("where") == STAGED_ELSEWHERE else {}),
               "status": result.get("status"), "fulfillment": (result.get("fulfillment") or {}).get("state"),
               **({"downloadWaitSeconds": sum(r.get("downloadWaitSeconds", 0) for r in result["conclusion"]["readiness"])}
                  if (result.get("conclusion") or {}).get("readiness") else {}),
               **({"downloadWaitSeconds": result["downloadWaitSeconds"]} if "downloadWaitSeconds" in result else {}),
               "attempts": len((job or {}).get("attempts") or []),
               "history": [{**h, "state": (jobs_by_id.get(h["job"]) or {}).get("state", "missing"),
                            "status": ((jobs_by_id.get(h["job"]) or {}).get("result") or {}).get("status")}
                           for h in entry["history"]],
               "withdrawn": name in (document.get("withdrawn") or [])}
        rows.append(row)
        counts[state] = counts.get(state, 0) + 1
        if row["status"]:
            statuses[row["status"]] = statuses.get(row["status"], 0) + 1
    unsettled = [r["row"] for r in rows if r["state"] not in SETTLED or "awaitsCollect" in r]
    held = [r["row"] for r in rows if r["row"] in unsettled and r.get("held")]
    return {"schema": VIEW_SCHEMA, "batch": document["batch"], "title": document.get("title"), "created": document.get("created"),
            "totals": {"unit": "rows", "of": len(rows), "byState": counts, "byStatus": statuses,
                       "withResult": sum(statuses.values())},
            "settled": not unsettled, "unsettled": unsettled, "rows": rows,
            # Every row left is held: nothing more will happen to this batch until someone acts outside the queue.
            "held": held, "allHeld": bool(unsettled) and len(held) == len(unsettled)}
