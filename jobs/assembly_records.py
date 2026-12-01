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
CASE = re.compile(r"verification/projects/[a-z0-9_.-]+/[a-z0-9_.-]+/[0-9]+/[a-zA-Z0-9_-]+(?:-[a-zA-Z0-9_-]+)*\Z")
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
    if not CASE.fullmatch(case) or ".." in PurePosixPath(case).parts or not re.fullmatch(r"[0-9a-f]{64}", generation) or not safe(producer):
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
        labels["proof-setup"] = [scope["setup"]]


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
