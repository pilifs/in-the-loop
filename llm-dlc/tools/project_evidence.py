"""Join a pinned project comparison to setup and to the original outputs the runner recorded."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import sys

import project_pr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
import setup as job_setup


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(Path(path).read_bytes())


def write(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def added_file(diff, name):
    """A v2 collector can retain a small newly created file entirely in changes.diff."""
    header = b"--- /dev/null\n+++ b/" + name.encode() + b"\n"
    if header not in diff:
        return None
    lines = iter(diff.split(header, 1)[1].splitlines(keepends=True))
    hunk = re.fullmatch(rb"@@ -0,0 \+1(?:,(\d+))? @@\n", next(lines, b""))
    if not hunk:
        return None
    count = int(hunk[1] or b"1")
    contents = [next(lines, b"") for _ in range(count)]
    if not all(line.startswith(b"+") for line in contents):
        return None
    data = b"".join(line[1:] for line in contents)
    return data.removesuffix(b"\n") if next(lines, b"").startswith(b"\\ No newline") else data


class JobOutput:
    def __init__(self, root, job, result=None):
        if not re.fullmatch(r"[A-Za-z0-9._-]+", job):
            raise project_pr.Problem("invalid job identifier in evidence")
        self.root = root
        self.commit = (result or {}).get("commit") if (result or {}).get("where") == "other-head" else None
        base = Path("verification/results")
        self.directory = base / job[:4] / job[4:6] / job[6:8] / job
        data = self.read(self.directory / "result.json")
        if not data:
            self.directory = base / job
            data = self.read(self.directory / "result.json")
        if not data:
            raise project_pr.Problem(f"collect the receipt for job {job}")
        self.raw = data
        self.receipt = json.loads(data)
        if self.receipt["id"] != job:
            raise project_pr.Problem(f"receipt belongs to another job than {job}")
        self.outputs = {item["path"]: item for item in self.receipt["outputs"]}
        self.diff = None

    def read(self, path):
        if not job_setup.inside(str(path)):
            raise project_pr.Problem(f"invalid evidence path {path}")
        if self.commit:
            return job_setup.shown(self.commit, str(path))
        p = self.root / path
        return p.read_bytes() if p.is_file() else None

    def output(self, name):
        item = self.outputs.get(name)
        if not item or not item.get("sha256") or not job_setup.inside(name):
            raise project_pr.Problem(f"{self.receipt['id']} records no output digest for {name}")
        # A later result can replace the applied file. Only the collector's own digest decides.
        for path in (self.directory / "outputs" / name, Path(name)):
            data = self.read(path)
            if data is not None and digest(data) == item["sha256"] and len(data) == item["bytes"]:
                return data
        if self.diff is None:
            self.diff = self.read(self.directory / "changes.diff") or b""
        data = added_file(self.diff, name)
        if data is not None and digest(data) == item["sha256"] and len(data) == item["bytes"]:
            return data
        raise project_pr.Problem(f"{self.receipt['id']}: recover the original output {name} at its recorded digest")


def handoff(root, pair, view):
    source = pair["setup"]
    request = job_setup.load(root / source["request"])
    lock = job_setup.read_lock(request, source["request"], view)
    folder = Path(job_setup.folder_of(request))
    record = load(root / folder / "setup-record.json")
    if lock["state"] != "pinned":
        raise project_pr.Problem("setup must resolve its blocked input lock")
    case = next(c for c in request["cases"] if c["case"] == source["case"])
    revisions = {"parent": pair["before"], "fix": pair["after"]}
    locked = {c["as"]: entry["commit"] for entry in lock["entries"] if entry["kind"] == "revision"
              and entry["source"] == case["source"] for c in entry["cases"] if c["case"] == case["case"]}
    if locked != revisions or case.get("revisions") != revisions or case.get("pullRequest", "").lower() != pair["url"]:
        raise project_pr.Problem("the setup case, input lock and PR must identify the same two revisions")
    tools = {entry["id"]: entry for entry in lock["entries"] if entry["kind"] == "jdk"}
    jdk = tools.get("tool:" + case.get("jdk", ""))
    if not jdk:
        raise project_pr.Problem("setup must pin the JDK used by this case")
    jobs = {j["id"]: j for j in view["jobs"]}
    ready = []
    for row in record["ready"]:
        if row["case"] != case["case"]:
            continue
        receipt = job_setup.receipt_of(row["key"], jobs.get(row["job"]["id"]), view)
        why = job_setup.shows_ready(receipt or {}, row["key"], row["level"])
        if why:
            raise project_pr.Problem(f"{row['task']}: {why}")
        job = row["job"]["id"]
        result = JobOutput(root, job, jobs.get(job, {}).get("result"))
        inputs = []
        for name in result.outputs:
            if name.endswith(("/artifacts-parent.json", "/artifacts-fix.json", "/deployment.json")):
                data = result.output(name)
                inputs.append({"path": name, "sha256": digest(data), "contents": json.loads(data)})
        ready.append({"task": row["task"], "level": row["level"], "operation": row["operation"],
                      "receipt": row["receipt"], "receiptKey": row["key"], "job": job, "jobStatus": result.receipt["status"],
                      "jobReceiptSha256": digest(result.raw), "testsExecuted": row.get("testsExecuted"), "outputs": inputs})
    if not ready:
        raise project_pr.Problem(f"prepare the original build for {case['case']} with jobs/setup.py add")
    return {"schema": "project-setup-handoff/v1", "url": pair["url"], "revisions": revisions, "setup": source,
            "lock": str(folder / "input-lock.json"), "lockSha256": digest((root / folder / "input-lock.json").read_bytes()),
            "jdk": {"id": jdk["id"], "path": jdk["path"], "treeSha256": jdk["tree"]["sha256"]}, "tasks": ready}


def work_key(root, directory):
    plan = load(directory / "plan.json")
    asset = (root / plan["route"]["asset"]).resolve()
    if not asset.is_relative_to(root):
        raise project_pr.Problem("project assets must be inside this checkout")
    inputs = [directory / name for name in ("comparison.json", "plan.json", "handoff.json")]
    inputs += [root / "llm-dlc/tools" / name for name in ("project_worker.py", "project_evidence.py")]
    inputs += [asset / name for name in ("comparison.json", "runtime.json", "target.json", "example.json") if (asset / name).exists()]
    for name in ("caller", "claims", "controls", "driver", "adapter"):
        inputs += sorted(p for p in (asset / name).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return digest(json.dumps([(str(p.relative_to(root)), digest(p.read_bytes())) for p in inputs]).encode())


def job_manifest(root, pair):
    directory = project_pr.folder(pair)
    plan = load(root / directory / "plan.json")
    ready = load(root / directory / "handoff.json")
    task = next(row for row in ready["tasks"] if row["task"] == plan["route"]["setupTask"])
    formal = plan["route"]["kind"] == "numbered-target"
    checker = formal or bool(plan["route"].get("formalAttempt"))
    # A numbered target can restore its captured, digest-verified build products. A public caller builds on its
    # own closed setup view. A target whose products are absent can request the same view on its next attempt.
    needs = ([{"job": task["job"]}] if plan["route"].get("sourceOnly") else
             [] if formal and not plan["route"].get("rebuild") else [{"readiness": task["receiptKey"]}])
    command = f"python3 llm-dlc/tools/project_worker.py {directory} {work_key(root, root / directory)}"
    spec = {"title": f"Review {pair['url']} on the pinned {pair['kind']} change", "description": plan["summary"],
            "purpose": "verify" if checker else "test", "workload": "verification" if checker else "generic",
            "case": pair["entry"], "labels": {"capability": ["jvmcontract:prove", "target:replay"] if formal else ["public:jvm"]},
            "requires": ["java", "javac", "jvmcontract"] if checker else ["java", "javac"], "needs": needs,
            "environment": {"network": "none"}, "resources": {"cpus": 3, "memory": "6G", "duration": "10m"},
            "steps": [{"name": "Check registered project claims", "run": command, "phase": "proof" if formal else "other"}],
            "outputs": [str(directory / "runs")],
            "expected": "Fresh original-JVM or checker records for the registered claims, including any first blocker."}
    return {"schema": "itl-job-batch/v1", "batch": pair["entry"] + "-proof", "created": pair["submittedAt"],
            "title": spec["title"], "template": {}, "rows": [{"row": "review", "override": spec}]}
