"""Write boundaries and recoverable publication for single-host Proof Workflow work."""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
from pathlib import Path, PurePosixPath

import immutable

ROOT = Path("verification/assembly")
MARKER = Path("verification/.state/assembly-worker")
CASE = re.compile(r"verification/projects/[a-z0-9_.-]+/[a-z0-9_.-]+/[0-9]+/[a-zA-Z0-9_-]+(?:/assessments/[a-z0-9][a-z0-9-]{0,47})?\Z")
NAME = re.compile(r"[A-Za-z0-9_.-]+\Z")


def safe(name):
    return isinstance(name, str) and name not in (".", "..") and NAME.fullmatch(name)


def identity(job):
    labels = job.get("labels", {})
    if not isinstance(labels, dict):
        raise ValueError("job labels must be an object")
    if "proof-line" not in labels:
        return None
    fields = []
    for label in ("proof-line", "proof-generation", "proof-producer"):
        values = labels.get(label)
        if not isinstance(values, list) or len(values) != 1 or not isinstance(values[0], str):
            raise ValueError(f"assembly job needs one {label}")
        fields.append(values[0])
    case, generation, producer = fields
    if (not CASE.fullmatch(case) or PurePosixPath(case).as_posix() != case or ".." in PurePosixPath(case).parts
            or not re.fullmatch(r"[0-9a-f]{64}", generation) or not safe(producer)):
        raise ValueError("invalid proof case, generation or producer")
    family = labels.get("proof-family")
    if family is not None and not (isinstance(family, list) and len(family) == 1 and safe(family[0])):
        raise ValueError("assembly job needs one proof-family, or none")
    return {"case": case, "generation": generation, "producer": producer, **({"family": family[0]} if family else {})}


def attach(job, scope):
    labels = job.setdefault("labels", {})
    for label, field in (("proof-line", "case"), ("proof-generation", "generation"), ("proof-producer", "producer")):
        expected = [scope[field]]
        if label in labels and labels[label] != expected:
            raise ValueError(f"the submitted job belongs to a different {field}")
        labels[label] = expected
    if scope.get("setup"):
        if labels.get("proof-setup", [scope["setup"]]) != [scope["setup"]]:
            raise ValueError("the submitted task names another project's setup")
        labels["proof-setup"] = [scope["setup"]]
    elif "proof-setup" in labels:
        raise ValueError("this worker does not own a setup request")
    # The family the worker's entry belongs to (llm-dlc/tools/families.py): the runner leaves a queued job of a parked
    # family waiting (family_gate.py). A scope from before 2026-12-05 names none, and its jobs are never held.
    if scope.get("family"):
        if not safe(scope["family"]):
            raise ValueError("invalid family in the worker's scope")
        if labels.get("proof-family", [scope["family"]]) != [scope["family"]]:
            raise ValueError("the submitted job belongs to a different family")
        labels["proof-family"] = [scope["family"]]


def worker(root):
    marker = Path(root) / MARKER
    return json.loads(marker.read_text()) if marker.is_file() and marker.stat().st_size else None


def paths(job):
    scope = identity(job)
    if not scope:
        return []
    # A project producer writes material for the integration writer, never a mutable shared projection.
    roots = [scope["case"] + "/runs/", scope["case"] + "/proposals/", "verification/test-costs/observations/"]
    setup = job["labels"].get("proof-setup", [])
    if setup:
        if len(setup) != 1 or not re.fullmatch(r"verification/setups/[a-z0-9-]+", setup[0]):
            raise ValueError("invalid setup ownership")
        roots.append(setup[0] + "/out/")
        roots.append(setup[0] + "/pins.json")
        if job.get("case") == "pin" and job.get("id"):
            for output in job.get("outputs", []):
                name = output if isinstance(output,str) else output["path"]
                if re.fullmatch(re.escape(setup[0]) + "/pin-snapshots/[0-9a-f]{64}",name):
                    roots += [name, name + "/pins-" + job["id"] + ".json"]
    operation = job["labels"].get("proof-operation")
    if operation:
        if len(operation) != 1 or not re.fullmatch("[a-f0-9]{64}", operation[0]) or job.get("purpose") != "resolve":
            raise ValueError("resolution output needs its exact readiness key")
        roots.append("verification/readiness/receipts/" + operation[0] + ".json")
    return roots


def check_outputs(job, actual=None):
    roots = paths(job)
    if not roots:
        return
    declared = [item if isinstance(item, str) else item["path"] for item in job.get("outputs", [])]
    for name in declared if actual is None else actual:
        if (not isinstance(name, str) or "\\" in name or ".." in name.split("/") or
                any(part in ("", ".") for part in name.split("/")) or
                not any((name + "/").startswith(root) if root.endswith("/") else name == root for root in roots)):
            raise ValueError(f"assembly output outside this producer's directories: {name}")
        if actual is not None and not any(name == p or name.startswith(p + "/") for p in declared):
            raise ValueError(f"undeclared assembly output: {name}")
        case = identity(job)["case"]
        if actual is not None and name.startswith(case + "/runs/") and not name.startswith(case + "/runs/" + job["id"] + "/"):
            raise ValueError(f"another job owns output {name}")


def check_setup_owner(job, read):
    scope = identity(job)
    if not scope or "proof-setup" not in job["labels"]:
        return
    raw = read(scope["case"] + "/comparison.json")
    pair = json.loads(raw) if raw else {}
    request = (pair.get("setup") or {}).get("request")
    if not request or [str(PurePosixPath(request).parent)] != job["labels"]["proof-setup"]:
        raise ValueError("the setup write directory does not belong to the pinned project")


@contextlib.contextmanager
def collector_lock(state):
    path = Path(state) / "publication.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def seal(root, staged, result, base_bytes):
    """Write attempt data before acknowledging the staged job. Retain only declared public outputs here."""
    job = result["job"]["spec"]
    scope = identity(job)
    if not scope:
        return None
    ident, attempt = result["id"], result["attempt"]["id"]
    number = result["attempt"]["number"]
    if not safe(ident) or not safe(attempt) or type(number) is not int or number < 1:
        raise ValueError("invalid sealed attempt identity")
    outputs = result.get("outputs", [])
    check_outputs(job)
    check_setup_owner(job, lambda path: base_bytes(result["sourceCommit"], path))
    check_outputs(job, [o["path"] for o in outputs])
    folder = Path(root) / ROOT / "attempts" / ident / attempt
    blobs = []
    for output in outputs:
        path = output["path"]
        base = base_bytes(result["sourceCommit"], path)
        after = None
        if output.get("change") != "deleted":
            data = (Path(staged) / "outputs" / path).read_bytes()
            after = immutable.digest(data)
            if after != output["sha256"] or len(data) != output["bytes"]:
                raise ValueError(f"assembly output differs from its receipt: {path}")
            if path.startswith("verification/test-costs/observations/"):
                timing = json.loads(data)
                checksum, identity_ = timing.pop("sha256"), timing["identity"]
                key = immutable.digest(immutable.encoded(identity_))
                timing_attempt = identity_.get("attempt")
                if (checksum != immutable.digest(immutable.encoded(timing)) or timing["schema"] != "test-cost-observation/v1" or
                        identity_["tree"] != result["sourceCommit"] or not isinstance(timing_attempt, str) or
                        (timing_attempt != attempt and not timing_attempt.startswith(attempt + ".")) or
                        path != f"verification/test-costs/observations/{key[:2]}/{key}.json"):
                    raise ValueError(f"timing belongs to another test attempt or tree: {path}")
            immutable.publish(folder / "outputs" / path, data)
        blobs.append({"path": path, "baseSha256": immutable.digest(base) if base is not None else None, "sha256": after})
    record = {"schema": "proof-line-attempt/v1", **scope, "job": ident, "attempt": attempt, "number": number,
              "source": result["sourceCommit"], "specSha256": immutable.digest(immutable.encoded(job)),
              "status": result["status"], "outputs": blobs, "receiptSha256": immutable.digest((Path(staged) / "result.json").read_bytes())}
    immutable.publish(folder / "spec.json", immutable.encoded(job))
    immutable.publish(folder / "receipt.json", (Path(staged) / "result.json").read_bytes())
    immutable.publish(folder / "manifest.json", immutable.encoded(record))
    return record


def notices(root, producer):
    if not safe(producer):
        raise ValueError("invalid notification recipient")
    return [json.loads(path.read_bytes()) for path in sorted((Path(root) / ROOT / "notifications" / producer).glob("*.json"))]


def notify(root, record, collected=None):
    if record:
        result = collected or {}
        delivery = {**record, "attention": result.get("attention", []),
                    "integration": (result.get("collected") or {}).get("conflicts", [])}
        immutable.publish(Path(root) / ROOT / "notifications" / record["producer"] / (record["attempt"] + ".json"),
                          immutable.encoded(delivery))


def stage(state, partial, result):
    """Seal the attempt before exposing a legacy pending-results view. Recovery can reconstruct that view."""
    import shutil
    ident, token = result["id"], result["attempt"]["id"]
    if not safe(ident) or not safe(token):
        raise ValueError("invalid attempt spool identity")
    destination = Path(state) / "assembly-attempts" / ident / token
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not partial.exists() and destination.exists() and json.loads((destination / "result.json").read_bytes()) == result:
        return destination  # a collector recovered the complete producer delivery first
    if not destination.exists():
        os.rename(partial, destination)
    elif (destination / "result.json").read_bytes() != (partial / "result.json").read_bytes():
        immutable.publish(destination.parent / (token + ".conflict-" + immutable.digest((partial / "result.json").read_bytes())),
                          (partial / "result.json").read_bytes())
        raise ValueError(f"conflicting staged attempt {token}")
    else:
        shutil.rmtree(partial)
    return destination


def recover_pending(state):
    """Run under the collector lock. Expose one complete delivery per job; a later poll takes its successor."""
    import shutil
    import tempfile
    state = Path(state)
    for marker in sorted((state / "assembly-staging").glob("*/*/result.json")):
        result = json.loads(marker.read_bytes())
        stage(state, marker.parent, result)
    for folder in sorted((state / "assembly-attempts").glob("*")):
        dest = state / "results" / folder.name
        if dest.exists():
            continue
        for attempt in sorted(folder.iterdir()):
            if not attempt.is_dir() or (state / "assembly-ack" / folder.name / attempt.name).exists():
                continue
            if not (attempt / "result.json").is_file():
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".incoming-") as scratch:
                src = Path(scratch) / "complete"
                shutil.copytree(attempt, src)
                os.rename(src, dest)
            break


def acknowledge(state, record):
    if record:
        immutable.publish(Path(state) / "assembly-ack" / record["job"] / record["attempt"],
                          record["receiptSha256"].encode())


def reserve_example(root, case):
    if not CASE.fullmatch(case):
        raise ValueError("reserve an example for a pinned project comparison")
    root = Path(root)
    directory = root / ROOT / "example-numbers"
    with collector_lock(root / "verification/.state/example-numbering"):
        used = {int(p.name.split("-", 1)[0]) for p in (root / "examples").glob("[0-9][0-9][0-9]-*")}
        for path in sorted(directory.glob("*.json")):
            row = json.loads(path.read_bytes())
            if row["case"] == case:
                return path, row
            used.add(row["number"])
        number = max(used, default=0) + 1
        if number > 999:
            raise ValueError("the three-digit example numbering is full")
        row = {"schema":"project-example-number/v1","case":case,"number":number}
        path = directory / f"{number:03}.json"
        immutable.publish(path, immutable.encoded(row))
        return path, row


ALLOWLIST = "llm-dlc/allowlist.json"


def only_proposals_added(before, after):
    """Whether the allow list AFTER is BEFORE with nothing but new proposals: every entry it had is unchanged, the
    document's other fields are unchanged, and each new entry is `proposed`, holding no value, approver or approval
    date. This is the rule CLAUDE.md gives for a merge of the allow list (the user's decision of 2026-12-04, VF-109):
    a phase may propose what it found in its own logs, as any agent may; approving stays a person's."""
    if before is None:
        return False
    try:
        old, new = json.loads(before), json.loads(after)
    except ValueError:
        return False
    if not (isinstance(old, dict) and isinstance(new, dict)
            and isinstance(old.get("entries"), dict) and isinstance(new.get("entries"), dict)):
        return False
    if {k: v for k, v in old.items() if k != "entries"} != {k: v for k, v in new.items() if k != "entries"}:
        return False
    if any(new["entries"].get(fid) != entry for fid, entry in old["entries"].items()):
        return False
    return all(isinstance(new["entries"][fid], dict) and new["entries"][fid].get("status") == "proposed"
               and not any(field in new["entries"][fid] for field in ("value", "authorized_by", "approved_on"))
               for fid in new["entries"].keys() - old["entries"].keys())


# -- what a model phase writes: one declaration -----------------------------------------------------------------
#
# Read twice, so that the two cannot drift: by the landing, as the allow-list of what a phase's workspace may put on
# the line (phase_outputs, below), and by the prompts, which name the same files to the agent. `single_run.py
# generate` and `setup` take the files they fill into their templates from `siblings`, and every Proof Workflow
# phase is told `outputs_text` when it starts. Until 2026-12-04 the generate prompt named two files beside the brief
# in its own words, the landing listed its files in a tuple of its own, and every generate land of the first live
# wave was refused until the tuple was mended by hand.
#
# PHASE_FILES: the files a phase keeps for a brief, by the name its prompt calls each (the placeholder the template
# fills in). `beside` is beside the brief, wherever it is; `loops` is under llm-dlc/loops/, named for the brief.
LOOPS = "llm-dlc/loops"
PHASE_FILES = {
    "generate": (("output", "beside", ".md", "the brief you write"),
                 ("record", "loops", "-generation.md", "the record of its generation"),
                 ("routing", "beside", ".routing.json", "the frozen classification of the pinned differences"),
                 ("lookup", "beside", ".earlier-work.json", "the lookup of earlier work")),
    "setup": (("record", "loops", "-setup.md", "the record of the setup, with its `## Setup record` section"),),
    "domain": (),
}
STAGES = tuple(PHASE_FILES)


def siblings(stage, brief):
    """The files a phase of STAGE keeps for the brief at BRIEF (a repository path ending in .md), by the name its
    prompt calls each: {"output": ..., "record": ..., ...}."""
    path = PurePosixPath(brief)
    if path.suffix != ".md":
        raise ValueError(f"a brief is a Markdown file: {brief}")
    place = {"beside": path.parent, "loops": PurePosixPath(LOOPS)}
    return {key: str(place[where] / (path.stem + suffix)) for key, where, suffix, _ in PHASE_FILES[stage]}


def entry_files(entry):
    """Every file the phases of the comparison queued as ENTRY keep under llm-dlc/loops/: {path: (stage, what)}.
    The brief is `ENTRY-brief.md`, which the generate phase writes and the two later phases read. A setup started
    for the entry itself, before it had a generated brief, wrote `ENTRY-setup.md`, and still may."""
    brief = f"{LOOPS}/{entry}-brief.md"
    files = {}
    for stage in STAGES:
        named = siblings(stage, brief)
        for key, _, _, what in PHASE_FILES[stage]:
            files[named[key]] = (stage, what)
    for key, _, _, what in PHASE_FILES["setup"]:
        files.setdefault(siblings("setup", f"{LOOPS}/{entry}.md")[key], ("setup", what + " (of a setup started for the entry itself)"))
    return files


class _Phase:
    """What the rules below read of one phase: its scope, its comparison and the line it started from."""

    def __init__(self, root, scope, origin=None, current=None):
        self.root, self.scope, self.origin, self.current = root, scope, origin, current
        self.project, self.producer, self.setup = scope["case"], scope["producer"], scope.get("setup")
        self.pair = json.loads((root / self.project / "comparison.json").read_bytes())
        self.entry = self.pair["entry"]
        self.sets = {self.entry, self.entry + "-proof"}
        if self.setup:
            self.sets.update([Path(self.setup).name, Path(self.setup).name + "-pin"])
        self.files = entry_files(self.entry)
        self._numbers = None

    @property
    def numbers(self):
        if self._numbers is None:
            reserved = [json.loads(p.read_bytes()) for p in (self.root / ROOT / "example-numbers").glob("*.json")]
            self._numbers = {f"{row['number']:03}" for row in reserved if row["case"] == self.project}
        return self._numbers


_NOTE_PATH = re.compile(r"itl/changes/[0-9]{4}/(?:0[1-9]|1[0-2])/[a-z0-9]+(?:-[a-z0-9]+)*-([a-f0-9]{16})\.md\Z")


def _assessment_note(phase, path):
    # The admission check validates Markdown, digests and history at each producing commit.
    # At landing the phase can have multiple revisions, even of the same review.
    if not path.startswith("itl/changes/"):
        return False
    if phase.origin(path) is not None or (phase.current and phase.current(path) is not None):
        raise ValueError("cannot replace a prior change note " + path)
    match = _NOTE_PATH.fullmatch(path)
    target = phase.root / path
    if not match or not target.is_file() or (isinstance(target, Path) and target.is_symlink()):
        raise ValueError("invalid change note path or file type " + path)
    raw = target.read_bytes()
    if immutable.digest(raw)[:16] != match[1]:
        raise ValueError("change note digest differs from filename " + path)
    try:
        doc = json.loads(raw.decode().partition("\n\n```json\n")[2].removesuffix("\n```\n"))
    except ValueError as exc:
        raise ValueError("invalid change note JSON " + path) from exc
    if not isinstance(doc, dict):
        raise ValueError("a phase needs its own changed assessment evidence for " + path)
    own = doc.get("comparison")
    files = doc.get("evidence")
    if (doc.get("schema") != "itl-change/v1" or doc.get("kind") != "assessment"
            or not isinstance(own, dict) or own.get("case") != phase.project
            or own.get("parent") != phase.pair["before"] or own.get("fix") != phase.pair["after"]
            or not isinstance(files, dict) or not (1 <= len(files) <= 16)
            or any(not isinstance(p, str) or not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha)
                   or "\\" in p or not p.startswith(phase.project + "/") or ".." in PurePosixPath(p).parts
                   for p, sha in files.items())
            or not (path in phase.verified_notes if phase.verified_notes is not None else phase.changed.intersection(files))):
        raise ValueError("a phase needs its own changed assessment evidence for " + path)
    if phase.verified_notes is None:
        for p, sha in files.items():
            ev = phase.root / p
            if not ev.is_file() or (isinstance(ev, Path) and ev.is_symlink()) or immutable.digest(ev.read_bytes()) != sha:
                raise ValueError("a phase needs its own changed assessment evidence for " + path)
    return True


def _published(phase, path):
    # A plan's revisions are successors kept beside the frozen plan (llm-dlc/tools/project_plan.py): added, never changed.
    if not path.startswith((phase.project + "/runs/", phase.project + "/assembly/", phase.project + "/plan-revisions/",
                            "verification/test-costs/observations/")):
        return False
    before, after = phase.origin(path), phase.root / path
    if before is not None and (not after.is_file() or before != after.read_bytes()):
        raise ValueError(f"{phase.producer} changed an already published record {path}")
    return True


# What an entry may declare it writes beyond its own case (a round's `writes`, llm-dlc/tools/rounds.py): shared
# source, where a proposal's patch may reach too (integrate_proposal), and what an upstream project's cases share
# under verification/projects/OWNER/REPO/ outside any one pull request's folder (its hints, an index of assets).
SHARED_SOURCE = ("lib/", "jobs/", "examples/tools/", "llm-dlc/tools/")
PROJECT_SHARED = re.compile(r"verification/projects/[^/]+/[^/]+/(?![0-9]+(/|$))[^/]+(/.*)?")


def declarable(path):
    """Why PATH (a file, or a folder for everything under it) cannot be declared as a write, or None when it can."""
    parts = PurePosixPath(path).parts
    if "\\" in path or path.startswith("/") or ".." in parts or any(part.startswith(".") for part in parts):
        return "a declared write is a repository path with no `..` and no hidden part"
    if path == "lib/tests/costs.json" or path.rstrip("/") in ("lib", "lib/tests"):
        return ("lib/tests/costs.json is rendered by the integration writer from the merged measurements: a case commits its "
                "observations under verification/test-costs/observations/, which need no declaration")
    if (path + "/").startswith(SHARED_SOURCE) or PROJECT_SHARED.fullmatch(path):
        return None
    return ("a declared write is shared source (" + ", ".join(SHARED_SOURCE) + ") or what an upstream project's cases share "
            "(verification/projects/OWNER/REPO/NAME, outside a pull request's own folder): the queue's records, the traces, "
            "the decisions a person takes and another case's files are nobody's to declare")


def _declared(phase, path):
    """A path inside what the entry declared it writes (its worker's scope has `writes`, from the round that
    delegated it). One writer at a time is admitted for an overlapping scope (proof_line.held_for_scope), so the
    line should not have changed the file since this phase began. When it has, the base is stale and the whole
    landing is held: nothing of it is applied, and the file is for reclassification or a proposal."""
    scopes = phase.scope.get("writes") or []
    if not any(path == scope or path.startswith(scope.rstrip("/") + "/") for scope in scopes):
        return False
    if why := declarable(path):
        raise ValueError(f"{phase.producer} declared a write to {path}, which cannot be declared: {why}")
    if phase.current is not None:
        base, line = phase.origin(path), phase.current(path)
        if base != line:
            name = lambda raw: "no file" if raw is None else immutable.digest(raw)[:12]
            raise ValueError(
                f"{phase.producer}'s declared write to {path} has a stale base: this phase began from {name(base)} and the line now "
                f"holds {name(line)}. The landing is held whole and nothing of it is applied. Declare the write again from the "
                f"line as it stands, or keep the change as a patch with its base under {phase.project}/proposals/")
    return True


def _allow_list(phase, path):
    if path != ALLOWLIST:
        return False
    after = phase.root / path
    if after.is_file() and only_proposals_added(phase.origin(path), after.read_bytes()):
        return True
    raise ValueError(f"{phase.producer} may add proposed entries to {path} and change nothing else in it")


def _own_job(phase, path):
    if not path.startswith("verification/jobs/"):
        return False
    job = json.loads((phase.root / path).read_bytes())
    if identity(job) and identity(job)["case"] == phase.project and identity(job)["generation"] == phase.scope["generation"]:
        check_outputs(job)
        return True
    return False


def allowed_batch_name(root, scope, batch: str) -> str | None:
    """Return None when `batch` is permitted under PHASE_RULES['batches'] for `scope`, else an error naming
    the required `{entry}-<purpose>` prefix or setup batch names so `jobs/batch.py` fails fast at submit time."""
    if not scope or not isinstance(scope, dict) or not scope.get("case"):
        return None
    try:
        phase = _Phase(root, scope)
    except (OSError, ValueError, KeyError):
        return None
    if batch in phase.sets or (batch.startswith(phase.entry + "-") and len(batch) > len(phase.entry) + 1):
        return None
    expected = ", ".join(f"`{name}`" for name in sorted(phase.sets))
    return (f"batch {batch!r} is outside this phase's allowed batch names (use `{phase.entry}-<purpose>` "
            f"or one of {expected}; landing refuses unprefixed batches under verification/batches/)")


def _entry_batch(phase, path):
    """A batch the phase named for its entry beyond the two the tools name (`ENTRY-NAME`, one per purpose: a paired
    run, a coverage run): its manifest `verification/batches/ENTRY-NAME.json` and its history under
    `verification/batches/history/ENTRY-NAME/`. An entry's name ends in its own digest, so no other entry's batch
    shares the prefix. Until 2026-12-10 only `ENTRY` and `ENTRY-proof` were admitted while the prompt said "the
    batches named for this entry", and a case that named its batches by purpose was refused at its landing."""
    parts = PurePosixPath(path).parts
    if len(parts) == 3 and parts[2].endswith(".json"):
        name = PurePosixPath(parts[2]).stem
    elif len(parts) >= 5 and parts[2] == "history":
        name = parts[3]
    else:
        return False
    return name.startswith(phase.entry + "-") and len(name) > len(phase.entry) + 1


def _own_readiness(phase, path):
    if not re.fullmatch(r"verification/readiness/[a-f0-9]{64}\.json", path):
        return False
    doc = json.loads((phase.root / path).read_bytes())
    if doc.get("describes", {}).get("revisions") != {"parent": phase.pair["before"], "fix": phase.pair["after"]}:
        return False
    from readiness import key
    return PurePosixPath(path).stem == key(doc)


# PHASE_RULES: everything a phase may land, in the order the landing asks. Each row is a name, what the prompt says
# of it (None: the tools write it, and the agent is not told), and the rule: whether it settles PATH as allowed.
# A rule raises ValueError to refuse a path that is its own to judge.
PHASE_RULES = (
    ("assessment-note", "new itl/changes/ notes for this pinned assessment with its changed evidence", _assessment_note),
    ("published", "records already published under `{project}/runs/` and `{project}/assembly/`, and the measured test "
                  "costs under `verification/test-costs/observations/`, may be added to and are never changed", _published),
    ("case", "anything else under the comparison's own folder, `{project}/`", lambda phase, path: path.startswith(phase.project + "/")),
    ("setup-folder", "anything under its setup's folder, `{setup}/`",
     lambda phase, path: bool(phase.setup) and path.startswith(phase.setup + "/")),
    ("traces", None, lambda phase, path: path.startswith("llm-dlc/traces/") or path == "llm-dlc/index.json"),
    ("decisions", None, lambda phase, path: path in (f"llm-dlc/decisions/single-{phase.producer}.md",
                                                     f"llm-dlc/decisions/single-{phase.producer}.jsonl")),
    ("entry-files", "the files this comparison's phases keep under `llm-dlc/loops/`: {files}",
     lambda phase, path: path in phase.files),
    ("allow-list", "proposals added to `llm-dlc/allowlist.json` with `sync.py allow propose`, and nothing else in that file",
     _allow_list),
    ("jobs", "job descriptions under `verification/jobs/` that carry this comparison's labels and declare their "
             "outputs inside it", _own_job),
    ("batches", "the batches named for this entry (`{entry}-*`) or its setup, under `verification/batches/`",
     lambda phase, path: path.startswith("verification/batches/") and (
         PurePosixPath(path).stem in phase.sets
         or any(path.startswith("verification/batches/history/" + name + "/") for name in phase.sets)
         or _entry_batch(phase, path))),
    ("readiness", "readiness operations under `verification/readiness/` that describe this pair of revisions",
     _own_readiness),
    ("examples", "the example folders reserved for this comparison (`brief_queue.py assembly --reserve-example`)",
     lambda phase, path: path.startswith("examples/") and path.split("/")[1].split("-")[0] in phase.numbers),
    ("declared", "what the round that delegated this comparison declared it writes beyond its own case: {writes}. One writer "
                 "at a time is admitted for an overlapping scope, and the landing is held whole when the line changed one of "
                 "these files since the phase began", _declared),
)


def phase_outputs(root, scope, origin, changed, current=None, *, verified_notes=None):
    """Validate a model phase's proposed writes before the integration writer moves the development line: each
    changed path is settled by one of PHASE_RULES, or the landing is refused. ORIGIN gives a path's bytes where the
    phase began, CURRENT its bytes on the line now (for a declared write's base, `_declared`); every path is judged
    before anything lands, so a refusal applies nothing."""
    phase = _Phase(root, scope, origin, current)
    changed = list(changed)
    phase.changed = set(changed)
    phase.verified_notes = verified_notes
    for path in changed:
        if not any(rule(phase, path) for _, _, rule in PHASE_RULES):
            raise ValueError(f"{phase.producer} cannot land {path} directly; keep the source patch and base in {phase.project}/proposals/")


def outputs_text(root, scope, stage):
    """What a phase of STAGE is told of its outputs when it starts: PHASE_RULES in words, with this comparison's
    paths filled in, the stage's own files first. The landing reads the same rows (phase_outputs)."""
    if stage not in STAGES:
        raise ValueError(f"no phase {stage}: {', '.join(STAGES)}")
    phase = _Phase(root, scope)
    brief = f"{LOOPS}/{phase.entry}-brief.md"
    named = siblings(stage, brief)
    own = [f"`{named[key]}` ({what})" for key, _, _, what in PHASE_FILES[stage]]
    listed = ", ".join(f"`{path}`" for path in sorted(phase.files))
    lines = [f"What this {stage} phase may put on the line. The landing checks every file your commits changed against "
             f"this same list (`jobs/assembly_records.py`, `PHASE_RULES`), and refuses the whole landing for one file outside it:"]
    if own:
        lines.append(f"- this phase's own files: {'; '.join(own)};")
    for name, told, _ in PHASE_RULES:
        if told is None or (name == "setup-folder" and not phase.setup) or (name == "declared" and not scope.get("writes")):
            continue
        lines.append("- " + told.format(project=phase.project, setup=phase.setup, entry=phase.entry, files=listed,
                                        writes=", ".join(f"`{w}`" for w in scope.get("writes") or [])) + ";")
    lines[-1] = lines[-1][:-1] + "."
    lines.append(f"A change to anything else (shared code under `lib/`, `jobs/` or `llm-dlc/tools/`, a shared page, another "
                 f"comparison's files) is kept as a patch with its base under `{phase.project}/proposals/` "
                 f"(`jobs/README.md`, at \"A worker can leave a shared-source edit\"), for the integration writer.")
    return "\n".join(lines)


def integrate_proposal(root, case, proposal, base_bytes, current_revision=None):
    """Apply one explicitly selected content-addressed proposal. A retry finishes a partially written proposal."""
    if not CASE.fullmatch(case) or not re.fullmatch("[0-9a-f]{64}", proposal):
        raise ValueError("a proposal needs its case and full manifest digest")
    folder = root / case / "proposals" / proposal
    document = json.loads((folder / "proposal.json").read_bytes())
    if (immutable.digest(immutable.encoded(document)) != proposal or document.get("case") != case or
            document.get("schema") != "proof-line-patch/v1" or not re.fullmatch("[0-9a-f]{40}", document.get("base", ""))):
        raise ValueError("the proposed patch does not match its immutable identity and base")
    edits, conflicts, names = [], [], set()
    for row in document["files"]:
        path = row["path"]
        target = root / path
        if (not path.startswith(("lib/", "jobs/", "examples/tools/", "llm-dlc/tools/")) or
                "\\" in path or PurePosixPath(path).as_posix() != path or ".." in PurePosixPath(path).parts or
                any(part.startswith(".") for part in PurePosixPath(path).parts) or path in names or
                target.resolve() != target or (target.exists() and not target.is_file()) or path == "lib/tests/costs.json"):
            raise ValueError(f"invalid shared source path in the proposal: {path}")
        names.add(path)
        before = base_bytes(document["base"], path)
        original = immutable.digest(before) if before is not None else None
        if original != row["baseSha256"]:
            raise ValueError(f"proposal base differs for {path}")
        after = row["sha256"]
        payload = None
        if after is not None:
            if not re.fullmatch("[0-9a-f]{64}", after):
                raise ValueError("invalid source blob digest")
            blob = folder / "blobs" / after
            if blob.resolve() != blob:
                raise ValueError("a proposal blob must be an ordinary file")
            payload = blob.read_bytes()
            if immutable.digest(payload) != after:
                raise ValueError(f"proposal payload differs for {path}")
        current_bytes = target.read_bytes() if target.is_file() else None
        current = immutable.digest(current_bytes) if current_bytes is not None else None
        if current not in (original, after):
            committed = current_revision if current_revision and base_bytes(current_revision, path) == current_bytes else None
            if current_bytes is not None and not committed:
                immutable.publish(root / "verification/.state/assembly-integration" / current, current_bytes)
            conflicts.append({"path": path, "currentSha256": current, "currentCommit": committed,
                              "baseSha256": original, "proposedSha256": after})
        elif current != after:
            edits.append((target, payload))
    if not names:
        raise ValueError("the proposed patch has no source files")
    if conflicts:
        issue = {"schema":"proof-line-integration/v1","case":case,"proposal":proposal,"conflicts":conflicts}
        raw = immutable.encoded(issue)
        path = root / ROOT / "integration" / proposal / (immutable.digest(raw) + ".json")
        immutable.publish(path, raw)
        return {"state":"overlap","record":str(path.relative_to(root)),"conflicts":conflicts}
    import tempfile
    for target, payload in edits:
        if payload is None:
            target.unlink()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        mode = target.stat().st_mode & 0o777 if target.is_file() else 0o644
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        try:
            tmp.chmod(mode)
            os.replace(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)
    return {"state":"applied","proposal":proposal,"paths":sorted(names)}
