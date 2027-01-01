"""Repeatable, invented result history in an isolated Git repository and Work journal."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import date, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile
import time
from unittest.mock import patch

from engine.python import itl_work as itl
from factory import ROOT
from factory.base.places import scratch
from factory.base.refs import BASE, JOURNAL, LINE, PREFIX, encoded, key
from factory.landing import commit_writer, landing_record, landing_relay
from jobs import result_inventory as inventory

layout = inventory.layout
REPO = "result-inventory-example"
SCRIPT = "verification/boxes/calculate.py"
FIRST, SECOND, DAY, OTHER, WAITING = "20260402-a", "20260402-b", "20260403-c", "outside", "pending"
SOURCE = "a" * 40
ROOT_INDEX = layout.RESULTS + "/index.json"


def receipt(job, status="passed", *, second=False, at="2026-04-03T18:30:00Z"):
    spec = dict(id=job, steps=[dict(run="python3 " + SCRIPT if job == DAY else "true")],
                schema="verification-job/v1", capabilities=["one"], links={"group": "sample"})
    if second:
        spec.update(schema="itl-job/v2", labels=dict(capability=["two"]), purpose="build", case="case-1")
    return dict(schema="itl-job-result/v2" if second else "verification-result/v1", id=job, title="Test café",
                status=status, summary="An invented result", attention=[] if status == "passed" else ["example"],
                job=dict(spec=spec), sourceCommit=SOURCE, startedAt=at, finishedAt=at, wallSeconds=99,
                usage=dict(wallSeconds=1.25, peakMemoryBytes=42), runner=dict(host="example"),
                estimate={"cores": 1}, steps=[], outputs=[])


def add(files, result, spec="flat", where="flat"):
    name = result["id"]
    files[layout.job_rel(name, spec)] = encoded(result["job"]["spec"]).encode()
    files[layout.result_rel(name, where) + "/result.json"] = encoded(result).encode()


def example():
    files = {SCRIPT: b'raise AssertionError("the selected tree must never run")\n',
             layout.job_rel(WAITING): encoded(dict(id=WAITING, steps=[])).encode()}
    add(files, receipt(FIRST), "shards")
    add(files, receipt(SECOND))
    add(files, receipt(SECOND), where="shards")
    add(files, receipt(DAY, second=True), where="shards")
    add(files, receipt(OTHER, at=None), "shards", "shards")
    return files


class History:
    """Synthetic writer descriptors and a real relay. No actual request, admission or collection."""
    def __init__(self, root, work, initial):
        self.root, self.work, self.number = root, work, 0
        self.writer = commit_writer.Authority(root)
        self.line = self.commit(initial)
        self.journal = self.writer.descriptor(dict(schema=commit_writer.FORMAT, repository=REPO, line="develop",
            kind="WriterInitialized", before=None, after=self.line, previous=None), [self.line])
        self.chain, self.generation, self.batch = None, 0, []
        self.event("LandingRecordStarted", dict(landing=self.journal, line=self.line))
        self.writer.call("update-ref", BASE, self.journal)

    def commit(self, files, parent=None, *, inherit=False):
        """A complete synthetic tree in Git's object store. No checkout or index changes."""
        self.number += 1
        name = f"refs/heads/fixture-{self.number}"
        lines = [f"commit {name}".encode(), b"committer Fixture <fixture@example.invalid> 1 +0000",
                 b"data 7", b"example"]
        if parent:
            lines.append(b"from " + parent.encode())
            if not inherit:
                lines.append(b"deleteall")
        # Feed one file at a time. The large example also writes its collector fixture here.
        with subprocess.Popen(["git", "-c", "pack.compression=1", "fast-import", "--quiet", "--depth=0"], cwd=self.root, stdin=subprocess.PIPE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
            try:
                process.stdin.write(b"\n".join(lines) + b"\n")
                for path, raw in files.items():
                    process.stdin.write(f"M 100644 inline {path}\ndata {len(raw)}\n".encode())
                    process.stdin.write(raw)
                    process.stdin.write(b"\n")
                process.stdin.write(b"\ndone\n")
                process.stdin.close()
                if process.wait(timeout=5):
                    raise RuntimeError("could not write disposable history")
            finally:
                if process.poll() is None:
                    process.kill()
        return self.writer.ref(name)

    def event(self, kind, data, inputs=()):
        doc = dict(schema=landing_record.SCHEMA, version=1, kind=kind, data=data, inputs=list(inputs),
                   journal=self.journal, actor=itl.service("invented-writer"), occurred="2026-04-03T18:30:00.000Z")
        self.chain = self.writer.descriptor(doc, [self.chain] if self.chain else [])
        self.batch.append((self.chain, doc))
        return self.chain

    def advance(self, files, *, inherit=False):
        candidate = self.commit(files, self.line, inherit=inherit)
        tree = self.writer.call("rev-parse", candidate + "^{tree}").decode().strip()
        ticket = dict(submission="example/" + candidate, attempt=key(candidate))
        scope = dict(ticket, repository=REPO, schema=commit_writer.FORMAT, candidate=candidate,
                     line="develop", before=self.line, parents=[self.line], tree=tree)
        request = self.writer.descriptor(dict(scope, kind="SubmissionRecorded"), [candidate])
        asked = self.event("LandingRequested", dict(ticket, before=self.line, candidate=candidate, request=request))
        self.journal = self.writer.descriptor(dict(scope, kind="CommitLanded", state="accepted",
            previous=self.journal, after=candidate), [self.journal])
        self.line = candidate
        self.event("CommitLanded", dict(ticket, landing=self.journal, line=candidate), [asked])
        refs = {landing_record.CHAIN: self.chain, JOURNAL: self.journal, LINE: candidate,
                PREFIX + "checked/" + candidate: self.journal}
        self.writer.call("update-ref", "--stdin", data="".join(f"update {p} {v}\n" for p, v in refs.items()).encode())
        landing_relay.publish(self.work, self.batch, self.generation)
        self.generation += 1
        self.batch = []
        answer = self.work.ask({"list": {"limit": landing_relay.BATCH + 1}}, {"value": landing_relay.CURSOR})
        raw = encoded(answer).encode()
        return raw, inventory.Pin(REPO, sha256(raw).hexdigest(), self.chain, "clear")


@contextmanager
def history(initial=None):
    program = shutil.which("itl")
    if not program:
        raise RuntimeError("needs the existing ITL client")
    with scratch("job-index-") as folder:
        top = Path(folder)
        env = dict(PATH=os.defpath, LANG="C.UTF-8", HOME=str(top / "home"), TMPDIR=folder,
                   XDG_STATE_HOME=str(top / "state"), XDG_DATA_HOME=str(top / "data"),
                   XDG_CONFIG_HOME=str(top / "config"), XDG_CACHE_HOME=str(top / "cache"),
                   ITL_ORIGINALS_HOME=str(top / "archive"), ITL_ORIGINALS_CACHE=str(top / "list-cache"),
                   ITL_ORIGINALS_STORE=f"dir:{top / 'store'}", ITL_TRANSFERS_HOME=str(top / "transfers"),
                   ITL_LANDING_RELAY="off", ITL_HOOKS="off", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        root = top / "repo"
        declarations = root / ".itl/events"
        declarations.mkdir(parents=True)
        shutil.copyfile(ROOT / ".itl/events/landings.toml", declarations / "landings.toml")
        with patch.dict(os.environ, env, clear=True), patch.object(tempfile, "tempdir", folder):
            for cmd in (["git", "init", "-q", "--template="], [program, "work", "init"],
                        [program, "work", "kinds", "update", "--by", "service:fixture"]):
                subprocess.run(cmd, cwd=root, check=True, capture_output=True, timeout=5)
            work = itl.Work(root, program=program, by=landing_relay.RECORDER, timeout=5)
            yield History(root, work, initial or {})


def sample():
    """Fixed local control. Four receipts on each of 34 days, plus the layout examples."""
    files = example()
    for n in range(34):
        day = (date(2026, 1, 1) + timedelta(days=n)).strftime("%Y%m%d")
        for i in range(4):
            add(files, receipt(f"{day}-example-{i}", second=bool(i % 2)), "shards", "shards")
    return files


def measure(files):
    with history() as lab:
        frozen = lab.advance(files)
        start = time.monotonic()
        result = inventory.project(lab.root, *frozen)
        return dict(seconds=round(time.monotonic() - start, 3),
                    maxRssKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    maxChildRssKiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                    documents=len(result.get("documents", {})),
                    **{k: v for k, v in result.items() if k in ("state", "reason", "receipts", "receiptBytes", "indexBytes")})


if __name__ == "__main__":
    summary = measure(sample())
    print(json.dumps(summary))
    if summary["state"] != "complete":
        raise SystemExit(1)
