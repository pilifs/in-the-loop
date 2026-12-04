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
    return {"case": case, "generation": generation, "producer": producer}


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


def phase_outputs(root, scope, origin, changed):
    """Validate a model phase's proposed writes before the integration writer moves the development line."""
    project = scope["case"]
    pair = json.loads((root / project / "comparison.json").read_bytes())
    producer = scope["producer"]
    entry = pair["entry"]
    sets = {entry, entry + "-proof"}
    setup = scope.get("setup")
    if setup:
        sets.update([Path(setup).name, Path(setup).name + "-pin"])
    allowed_numbers = {f"{json.loads(p.read_bytes())['number']:03}" for p in (root / ROOT / "example-numbers").glob("*.json")
                       if json.loads(p.read_bytes())["case"] == project}
    for path in changed:
        if path.startswith((project + "/runs/", project + "/assembly/", "verification/test-costs/observations/")):
            before = origin(path)
            after = root / path
            if before is not None and (not after.is_file() or before != after.read_bytes()):
                raise ValueError(f"{producer} changed an already published record {path}")
            continue
        if (path.startswith(project + "/") or (setup and path.startswith(setup + "/")) or
                path.startswith("llm-dlc/traces/") or
                path in ("llm-dlc/index.json",) or path in (f"llm-dlc/decisions/single-{producer}.md", f"llm-dlc/decisions/single-{producer}.jsonl") or
                path in (f"llm-dlc/loops/{entry}-brief.md", f"llm-dlc/loops/{entry}-brief-setup.md",
                         f"llm-dlc/loops/{entry}-brief-generation.md", f"llm-dlc/loops/{entry}-setup.md",
                         # The generate prompt has the author save its routing and its earlier-work lookup beside
                         # the brief (llm-dlc/project-proof.md, "its .routing.json sibling").
                         f"llm-dlc/loops/{entry}-brief.routing.json", f"llm-dlc/loops/{entry}-brief.earlier-work.json")):
            continue
        if path == ALLOWLIST:
            after = root / path
            if after.is_file() and only_proposals_added(origin(path), after.read_bytes()):
                continue
            raise ValueError(f"{producer} may add proposed entries to {path} and change nothing else in it")
        if path.startswith("verification/jobs/"):
            job = json.loads((root / path).read_bytes())
            if identity(job) and identity(job)["case"] == project and identity(job)["generation"] == scope["generation"]:
                check_outputs(job)
                continue
        if path.startswith("verification/batches/") and (PurePosixPath(path).stem in sets or
                any(path.startswith("verification/batches/history/" + name + "/") for name in sets)):
            continue
        if re.fullmatch(r"verification/readiness/[a-f0-9]{64}\.json",path):
            doc = json.loads((root / path).read_bytes())
            if doc.get("describes",{}).get("revisions") == {"parent":pair["before"], "fix":pair["after"]}:
                from readiness import key
                if PurePosixPath(path).stem == key(doc):
                    continue
        if path.startswith("examples/") and path.split("/")[1].split("-")[0] in allowed_numbers:
            continue
        raise ValueError(f"{producer} cannot land {path} directly; keep the source patch and base in {project}/proposals/")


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
