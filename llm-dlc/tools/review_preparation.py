"""Private, reopenable evidence for the single project publisher."""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from project_pr import Problem, folder

_roots = ContextVar("review_read_roots", default=None)
_repository = ContextVar("review_git_repository", default=None)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def files(directory):
    return {p.relative_to(directory).as_posix(): sha(p) for p in sorted(directory.rglob("*"))
            if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts}


def referenced_jobs(blob):
    """An observed attempt belongs to the named job. It is never another submission."""
    result = set()
    def visit(value):
        if isinstance(value, dict):
            owner = value.get("job")
            for field, item in value.items():
                if (field == "attempt" and isinstance(owner, str) and isinstance(item, str)
                        and re.fullmatch(re.escape(owner) + r"\.[0-9]{3,}\.[0-9a-f]{6}", item)):
                    continue
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)
        elif isinstance(value, str) and re.fullmatch(r"\d{8}-\d{6}-[a-zA-Z0-9._-]+", value):
            result.add(value)
    visit(json.loads(blob))
    return result


def input_paths(doc):
    if isinstance(doc, dict):
        for value in doc.values():
            yield from input_paths(value)
    elif isinstance(doc, list):
        for value in doc:
            yield from input_paths(value)
    elif isinstance(doc, str) and doc.startswith(("verification/", "examples/", "lib/", "llm-dlc/")):
        path = Path(doc)
        if ".." not in path.parts and len(doc) < 4096 and all(len(p.encode()) <= 255 for p in path.parts):
            yield path


def delivered_run_member(pair, plan, job, path):
    """Map only the named producer's run directory into a receiving assessment."""
    from project_evidence import retained_source
    case = folder(pair)
    retained = plan.get("retainedAttempt")
    source = retained_source(pair, retained) if retained and retained["job"] == job else case
    origin = source / "runs" / job
    return case / "runs" / job / path.relative_to(origin) if path.is_relative_to(origin) else None


@contextmanager
def reading(stage, *origins, repository=None):
    token = _roots.set((stage.resolve(), *(root.resolve() for root in origins)))
    git = _repository.set(repository)
    try:
        yield
    finally:
        _roots.reset(token)
        _repository.reset(git)


def registered_read(directory, path):
    """A private view can read an unchanged sibling only at the exact path of the source tree."""
    roots = _roots.get()
    if not roots or not path.is_relative_to(roots[0]) or not directory.is_relative_to(roots[0]):
        return False
    for origin in roots[1:]:
        source = origin / path.relative_to(roots[0])
        registered = origin / directory.relative_to(roots[0])
        if path.resolve() == source.resolve() and source.resolve().is_relative_to(registered.resolve()):
            return True
    return False


def read_roots(root):
    """Origins of this frozen review, also used by its revision-pinned qualifier."""
    return _roots.get() or (root,)


def git_root(directory):
    """Git objects stay in the source repository while a review renders in its private tree."""
    roots = _roots.get()
    return (_repository.get() or roots[-1]) if roots and directory.resolve() == roots[0] else directory


def runtime_paths(pair, plan):
    """A key-only registration inherits the original comparison's supplemental runtime."""
    key = (plan.get("route") or {}).get("runtimeReceipt")
    if not isinstance(key, str):
        return ()
    registered = plan.get("registeredResolution")
    if (not re.fullmatch(r"[a-f0-9]{64}", key) or not pair.get("assessment")
            or not isinstance(registered, dict) or registered.get("key") != key):
        raise Problem("a runtime receipt key needs the same registered resolution on a reassessment")
    original = folder({k: v for k, v in pair.items() if k != "assessment"})
    if folder(pair).parent.parent != original:
        raise Problem("runtime receipt has no original pinned comparison")
    return original / "plan.json", original / "runtime-setup.json"


def runtime_descriptor(root, pair, plan):
    from project_evidence import load, within
    extra = plan["route"]["runtimeReceipt"]
    paths = runtime_paths(pair, plan)
    if paths:
        previous = load(within(root, str(paths[0])))
        descriptor = (previous.get("route") or {}).get("runtimeReceipt")
        if (not isinstance(descriptor, dict) or descriptor.get("key") != extra
                or previous.get("revisions") != plan["revisions"] or previous.get("url") != pair["url"]
                or descriptor.get("receipt") != f"verification/readiness/receipts/{extra}.json"):
            raise Problem("runtime receipt differs from the original comparison")
        extra = descriptor
    if not isinstance(extra, dict) or not all(isinstance(extra.get(k), str) and extra[k]
                                               for k in ("key", "job", "receipt", "sha256")):
        raise Problem("incomplete runtime receipt descriptor")
    if paths and not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[A-Za-z0-9._-]+", extra["job"]):
        raise Problem("invalid runtime resolver job")
    return extra


def qualification_inputs(root, plan):
    """Transitive setup and caller references consumed by a registered receipt qualifier."""
    extra = []
    schedule_pin = (plan.get("route") or {}).get("scheduleCover")
    if isinstance(schedule_pin, dict) and schedule_pin.get("execution") == "project-worker/v1":
        extra.extend([
            "examples/tools/targets/schedule_explorer.py",
            "examples/tools/targets/java/schedules/ScheduleController.java",
            "examples/tools/targets/java/schedules/ScheduleMain.java",
            "lib/python/schedule_cover.py",
            "llm-dlc/tools/project_schedule_cover.py",
        ])
    for rule in plan.get("firstEvidence",{}).get("rules",[]):
        if ref := rule.get("launch"):
            path = Path(ref["path"])
            if path.is_absolute() or ".." in path.parts or sha(root/path) != ref["sha256"]:
                raise Problem("the registered launch input differs before review preparation")
            request = json.loads((root/path).read_bytes())
            extra.extend([request,list(request.get("inputs",{}))])
            if asset := request.get("asset"):
                extra.append(str(Path(asset)/"comparison.json"))
    return extra


def expand(source, target):
    """Materialize a directory's names. Localize the selected children before any write."""
    if target.is_symlink():
        target.unlink()
    elif target.is_dir():
        with os.scandir(target) as present:
            if next(present, None) is not None:
                return
    target.mkdir(exist_ok=True)
    if source.is_dir():
        for child in source.iterdir():
            if child.name in {".git", ".jj", ".aws", ".codex", ".claude", ".state", "loop-summaries", "traces"}:
                continue
            dest = target / child.name
            if not dest.exists() and not dest.is_symlink() and child.resolve() != target.resolve():
                dest.symlink_to(child.absolute(), target_is_directory=child.is_dir())


def localize(root, stage, relative, *, directory=False):
    if relative.is_absolute() or ".." in relative.parts:
        raise Problem("invalid path in prepared review")
    source, dest = root, stage
    for part in relative.parts:
        expand(source, dest)
        source, dest = source / part, dest / part
    if dest.is_symlink():
        dest.unlink()
    if directory:
        if not dest.exists():
            if source.is_dir():
                shutil.copytree(source, dest, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", "assessments"))
                if (source / "assessments").is_dir():
                    (dest / "assessments").symlink_to((source / "assessments").absolute(), target_is_directory=True)
            else:
                dest.mkdir()
    elif source.is_file() and not dest.exists():
        shutil.copyfile(source, dest)
    return dest


def private_case(root, relative):
    roots = _roots.get()
    if roots and root.resolve() == roots[0]:
        if not (root / relative).resolve().is_relative_to(roots[0]):
            localize(roots[1], roots[0], relative, directory=True)
        elif (root / relative / "runs").is_symlink():
            # Reading a prior assessment may revisit a materialized ancestor of this case.
            localize(roots[1], roots[0], relative / "runs", directory=True)


@contextmanager
def new_private_directory(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        yield
    except BaseException:
        shutil.rmtree(path)
        raise


def freeze(root, pair, view, dest, *, legacy_runtime=False):
    """Pin the assessment, its plan, history, receipt bytes and retained outputs before rendering."""
    with new_private_directory(dest):
        return _freeze(root, pair, view, dest, legacy_runtime=legacy_runtime)


def _freeze(root, pair, view, dest, *, legacy_runtime=False):
    from project_evidence import JobOutput, load, within, write
    import project_plan
    root = root.resolve()
    tree = dest / "tree"
    tree.mkdir()
    rel = folder(pair)
    case = localize(root, tree, rel, directory=True)
    for link in case.rglob("*"):
        if link.is_symlink() and (link.relative_to(case).parts[0] == "runs" or
                                  not (root / rel / link.relative_to(case)).resolve().is_relative_to(root)):
            raise Problem("linked review member leaves the registered private evidence view")
    for name in ("plan.json", "comparison.json", "handoff.json", "routing.json"):
        captured = case / name
        if captured.is_symlink():
            data = (root / rel / name).read_bytes()
            captured.unlink()
            captured.write_bytes(data)
    plan = load(case / "plan.json")  # the normal collector qualifies this exact frozen plan during preparation
    selected = plan.get("verificationBatch")
    if not selected and pair.get("entry"):
        selected = {"name": pair["entry"] + "-proof", "row": "review"}
    batch_rel = Path("verification/batches") / (selected["name"] + ".json") if selected else None
    batch_path = localize(root, tree, batch_rel) if batch_rel else None
    history = load(batch_path)["rows"].get(selected["row"], {}).get("history", []) if batch_path and batch_path.exists() else []
    ids = {r["job"] for r in history}
    references = {}
    for file in (case / "plan.json", case / "handoff.json", case / "review.json"):
        if file.exists():
            ids.update(referenced_jobs(file.read_bytes()))
    docs = [pair, plan, *qualification_inputs(root,plan)]
    if (case / "handoff.json").is_file():
        docs.append(load(case / "handoff.json"))
    runtime = None
    if not legacy_runtime and (prior := runtime_paths(pair, plan)):
        runtime = runtime_descriptor(root, pair, plan)
        ids.add(runtime["job"])
        docs.append(runtime)
        for path in prior:
            within(root, str(path))
            references[str(path)] = sha(localize(root, tree, path))
    referenced_paths = set(input_paths(docs))
    for path in sorted(referenced_paths):
        if not path.is_relative_to(rel) and (root / path).is_file():
            within(root, str(path))
            target = localize(root, tree, path)
            references[str(path)] = sha(target)
            if path.name in ("review.json", "plan.json", "handoff.json", "comparison.json"):
                ids.update(referenced_jobs(target.read_bytes()))
    rows = []
    receipts = {}
    candidates = list(view.get("jobs", []))
    if runtime and not any(j["id"] == runtime["job"] for j in candidates):
        candidates.append({"id": runtime["job"], "state": "collected", "result": {"where": "collected"}})
    for item in candidates:
        belongs = bool(pair.get("entry")) and item.get("case") == pair["entry"]
        if item["id"] not in ids and not belongs:
            rows.append({k: item[k] for k in ("id", "state", "why", "result", "case") if k in item})
            continue
        row = dict(item)
        location = row.get("result") or {}
        if location and location.get("where") not in ("staged", "staged-elsewhere"):
            evidence = JobOutput(root, row["id"], location)
            target = localize(root, tree, evidence.directory / "result.json")
            target.write_bytes(evidence.raw)
            payloads = {}
            for name in evidence.outputs:
                path = Path(name)
                run_member = delivered_run_member(pair, plan, row["id"], path)
                if not run_member and path not in referenced_paths:
                    continue
                data = evidence.output(name)
                if run_member:
                    owned = within(case, run_member.relative_to(rel).as_posix())
                    if owned.is_file() and owned.read_bytes() != data:
                        raise Problem(f"previously retained evidence differs at {name}")
                capture = localize(root, tree, evidence.directory / "outputs" / path)
                capture.write_bytes(data)
                payloads[name] = hashlib.sha256(data).hexdigest()
            receipts[row["id"]] = {"source": evidence.receipt["sourceCommit"], "receipt": sha(target), "outputs": payloads}
            row["result"] = {**location, "where": "collected"}
        rows.append(row)
    if runtime and runtime["receipt"] not in receipts.get(runtime["job"], {}).get("outputs", {}):
        raise Problem("supplemental runtime needs its collected resolver output")
    snapshot = {"schema": "project-review-input/v1", "root": str(root), "pair": pair, "view": {"jobs": rows},
                "assessment": pair.get("assessment"), "plan": sha(case / "plan.json"),
                "planRevision": project_plan.in_force(case)["revision"], "externalInputs": references,
                "registration": sha(case / "comparison.json") if (case / "comparison.json").is_file() else None,
                "files": files(case), "receipts": receipts, "selectedJobs": sorted(ids), "batchPath": batch_rel.as_posix() if batch_rel else None,
                "batchSha256": sha(batch_path) if batch_path and batch_path.is_file() else None}
    snapshot["inputSha256"] = input_identity(snapshot)
    write(dest / "input.json", snapshot)
    return dest


def input_identity(record):
    fields = ("assessment", "plan", "planRevision", "registration", "files", "externalInputs", "receipts",
              "batchPath", "batchSha256", "selectedJobs")
    facts = {key: record[key] for key in fields}
    facts["comparison"] = record["pair"]
    owner = record["pair"].get("entry")
    facts["jobs"] = sorted(({k: row[k] for k in ("id", "state", "why") if k in row} for row in record["view"]["jobs"]
                            if row["id"] in record["selectedJobs"] or owner and row.get("case") == owner),
                           key=lambda row: row["id"])
    return hashlib.sha256(json.dumps(facts, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def prepare(frozen, destination, *, repository=None, runtime_root=None):
    """Reopen a frozen input. Failure leaves both that input and the visible review available for retry."""
    with new_private_directory(destination):
        return _prepare(frozen, destination, repository=repository, runtime_root=runtime_root)


def _prepare(frozen, destination, *, repository=None, runtime_root=None):
    import project_review
    from project_evidence import JobOutput, load, write
    record = load(frozen / "input.json")
    if input_identity(record) != record.get("inputSha256"):
        raise Problem("frozen review input identity changed")
    source, pair = frozen / "tree", record["pair"]
    rel = folder(pair)
    if files(source / rel) != record["files"]:
        raise Problem("frozen assessment files changed")
    if sha(source / rel / "plan.json") != record["plan"]:
        raise Problem("frozen plan digest changed")
    if any(sha(source / path) != expected for path, expected in record["externalInputs"].items()):
        raise Problem("frozen registered input changed")
    batch = source / record["batchPath"] if record["batchPath"] else None
    if (sha(batch) if batch and batch.is_file() else None) != record["batchSha256"]:
        raise Problem("frozen batch history changed")
    for job, expected in record["receipts"].items():
        raw = JobOutput(source, job)
        receipt = source / raw.directory / "result.json"
        if (not receipt.resolve().is_relative_to(source.resolve())
                or hashlib.sha256(raw.raw).hexdigest() != expected["receipt"] or raw.receipt["sourceCommit"] != expected["source"]):
            raise Problem("frozen job receipt changed")
        for name, digest in expected["outputs"].items():
            capture = source / raw.directory / "outputs" / name
            if not capture.is_file() or not capture.resolve().is_relative_to(source.resolve()) or sha(capture) != digest:
                raise Problem("frozen job output changed")
    case = localize(source, destination, rel, directory=True)
    with reading(destination, source, Path(record["root"]), repository=repository):
        options = {"runtime_root": runtime_root} if runtime_root is not None else {}
        review = project_review.render_candidate(destination, pair, record["view"], **options)
        validate_members(case, review)
    declared = {Path(path).relative_to(rel).as_posix() for receipt in record["receipts"].values()
                for path in receipt["outputs"] if Path(path).is_relative_to(rel)}
    plan = load(case / "plan.json")
    if plan.get("retainedAttempt"):
        declared.update(str(member.relative_to(rel)) for job, receipt in record["receipts"].items()
                        for name in receipt["outputs"] if (member := delivered_run_member(pair, plan, job, Path(name))))
    owned = {name: digest for name, digest in files(case).items() if record["files"].get(name) != digest or name in declared
             or name in ("review.json", "review.md", "runtime-setup.json", "subject-evidence.json", "original-deployment.json")}
    manifest = {"schema": "prepared-project-review/v1", "inputSha256": record["inputSha256"],
                "planRevision": record["planRevision"],
                "assessment": record["assessment"], "planSha256": record["plan"], "receipts": record["receipts"],
                "registration": record["registration"], "files": owned}
    write(destination / "prepared.json", manifest)
    return review, manifest


def validate_members(case, review):
    """Resolve links from the review as a reader would, including case-owned proof records."""
    from project_evidence import load, within
    if load(case / "review.json") != review:
        raise Problem("prepared review JSON differs from its qualification")
    def checked(value):
        if isinstance(value, list):
            for item in value:
                checked(item)
        if isinstance(value, dict):
            for key in ("path", "receipt"):
                name = value.get(key)
                if isinstance(name, str) and (name.startswith("runs/") or name in
                        ("evidence-notes.md", "original-deployment.json", "runtime-setup.json", "subject-evidence.json")):
                    p = within(case, name)
                    if not p.is_file() or value.get("sha256") and sha(p) != value["sha256"]:
                        raise Problem(f"prepared review references missing or changed evidence: {name}")
            for item in value.values():
                checked(item)
    checked(review)
    for name in re.findall(r"\]\(([^)\s#]+)(?:#[^)]+)?\)", (case / "review.md").read_text()):
        if (name.startswith("runs/") or name in ("review.json", "evidence-notes.md", "runtime-setup.json",
                                                "original-deployment.json", "subject-evidence.json")) and not within(case, name).is_file():
            raise Problem(f"prepared Markdown references missing evidence: {name}")


def install(root, pair, stage, manifest):
    """The single publisher installs only after every prepared member passed validation."""
    from project_evidence import within
    case = root / folder(pair)
    prepared = stage / folder(pair)
    if pair.get("assessment") != manifest["assessment"] or sha(case / "plan.json") != manifest["planSha256"]:
        raise Problem("prepared review belongs to another assessment or plan")
    if manifest["registration"] and sha(case / "comparison.json") != manifest["registration"]:
        raise Problem("registration changed since review preparation")
    names = sorted(manifest["files"], key=lambda name: (name in ("review.json", "review.md"), name))
    for name in names:
        within(case, name)
        if sha(within(prepared, name)) != manifest["files"][name]:
            raise Problem("prepared review member changed before installation")
    for name in names:
        source, target = prepared / name, case / name
        if target.exists() and sha(target) == manifest["files"][name]:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as out:
            try:
                with source.open("rb") as inp:
                    shutil.copyfileobj(inp, out)
                out.close()
                os.chmod(out.name, source.stat().st_mode & 0o777)
                os.replace(out.name, target)
            finally:
                Path(out.name).unlink(missing_ok=True)
