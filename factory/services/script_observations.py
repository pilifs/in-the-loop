"""Optional producer evidence for the disposable script comparison. No installed hooks."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from factory import ROOT
from factory.base.places import scratch
from factory.base.refs import encoded, key
from factory.landing import commit_writer, writer_effects, writer_outputs
from factory.landing.writer_ledger import Ledger, fact_document
from factory.services import script_dark as dark, script_dark_fixture, session_journal
from factory.services.script_dark import HANDLER, ITEM, PATHS, require
import git_objects
import writer_projections


FORM = 1
MAX_OBSERVATIONS = 64 << 10
_DIGEST = re.compile("[0-9a-f]{64}")
_OID = re.compile("[0-9a-f]{40}(?:[0-9a-f]{24})?")


def _bounded_row(row):
    """Admit only names of evidence, closed state words and the actual attempt number."""
    common = {"request", "ordinal", "producer", "state", "settlement"}
    optional = {"input", "tree", "submission", "descriptor", "event", "seal", "files"}
    require(common <= row.keys() <= common | optional and type(row["ordinal"]) is int and row["ordinal"] > 0,
            "observation-shape")
    require(row["state"] in ("waiting", "inapplicable", "interrupted", "admitted", "stale", "lost", "done")
            and row["settlement"] in ("unknown", "released", "done", "retry", "waiting", "blocked", "lease-lost"),
            "observation-state")
    require(row["producer"].keys() == {"classifier", "writer", "rule", "loaded"}
            and all(_DIGEST.fullmatch(v) for v in row["producer"].values()), "observation-edition")
    require(all(_OID.fullmatch(row[k]) for k in ("input", "tree", "descriptor") if k in row)
            and all(_DIGEST.fullmatch(row[k]) for k in ("request", "event") if k in row)
            and ("submission" not in row or re.fullmatch("projection/[0-9a-f]{64}", row["submission"])),
            "observation-identity")
    if "seal" in row:
        seal = row["seal"]
        require(seal.keys() == {"producer", "tree", "proof"} and seal["producer"] == row["producer"]
                and seal["tree"] == row["tree"] and _DIGEST.fullmatch(seal["proof"]), "observation-seal")
    if "files" in row:
        require("event" not in row and set(row["files"]) == set(PATHS)
                and all(_DIGEST.fullmatch(v) for v in row["files"].values()), "observation-files")
    return encoded(row).encode()


def _attempt(row):
    """Keep the existing interval format. Do not collapse retries into a duplicate."""
    fields = ["request", "ordinal", "state"]
    if row["state"] == "inapplicable":
        fields.append("input")
    if row["state"] in ("done", "lost"):
        fields += ["event", "seal"]
    return {field: row[field] for field in fields if field in row}


class _Log:
    """Bound the optional data independently of the existing frozen interval."""

    def __init__(self, limit):
        self.limit = min(MAX_OBSERVATIONS, limit)
        self.rows, self.gaps = [], set()
        self.bytes, self.count, self.chain = 0, 0, None

    def append(self, row):
        raw = _bounded_row(row)
        self.count += 1
        self.chain = key([self.chain, dark.digest(raw)])
        if len(raw) + self.bytes > self.limit or self.count > dark.LIMIT:
            self.gaps.add("storage-bound")
            return
        self.rows.append(raw)
        self.bytes += len(raw)

    def read(self):
        chain = None
        for raw in self.rows:
            chain = key([chain, dark.digest(raw)])
        if (len(self.rows), chain) != (self.count, self.chain):
            self.gaps.add("observation-lost")
        return [json.loads(raw) for raw in self.rows]


class _Attempt:
    """Read selected call boundaries in this thread. Never retain a frame or a lease."""

    def __init__(self, fixture, log):
        self.fixture, self.log = fixture, log
        self.request = self.row = self.files = self.fact = None
        self.settlement = "unknown"
        self.reason = None
        self.valid = True
        self.calls = {
            writer_effects._deliver.__code__: _Attempt.delivery,
            writer_projections.render.__code__: _Attempt.render,
            writer_projections.script_outputs.__code__: _Attempt.outputs,
            writer_outputs.publish.__code__: _Attempt.admission,
            Ledger.fact.__code__: _Attempt.publication,
            writer_effects._settle.__code__: _Attempt.settled,
            Ledger.release_lease.__code__: _Attempt.released,
        }

    def profile(self, frame, event, result):
        try:
            if event in ("call", "return") and (observe := self.calls.get(frame.f_code)):
                observe(self, frame.f_locals, event, result)
        except Exception:
            self.valid = False
            self.log.gaps.add("capture-error")

    def delivery(self, values, event, result):
        if values["lease"]["consumer"] != HANDLER:
            return
        if event == "call":
            lease = values["lease"]
            self.request = lease["event"]
            self.row = dict(request=self.request["id"], ordinal=lease["try"])
            return
        if result:
            state, detail = result
            reason = detail.get("reason", "")
            if reason == "waiting for the test-cost projection for " + self.request["revision"]:
                self.reason = "waiting"
            elif reason.startswith("generated publication is pending: "):
                if json.loads(reason.partition(": ")[2]).get("state") == "stale":
                    self.reason = "stale"
            elif state == "done" and detail.get("state") == "not-applicable":
                self.reason = "inapplicable"

    def edition(self):
        current = dark.edition()
        if self.row.setdefault("producer", current) != current or current != self.fixture.loaded:
            self.valid = False
            self.log.gaps.add("edition-changed")

    def render(self, values, event, result):
        self.edition()
        require(values["event"] == self.request, "request-changed")
        if event == "return" and self.row.get("input"):
            require(values["before"] == self.row["input"], "input-changed")

    def outputs(self, values, event, result):
        self.edition()
        if event == "call":
            self.row["input"] = values["revision"]
        elif result is not None:
            if (not isinstance(result, dict) or set(result) != set(PATHS)
                    or any(type(result[path]) is not bytes for path in PATHS)):
                self.valid = False
                self.log.gaps.add("unexpected-output")
                return
            self.files = {path: dark.digest(result[path]) for path in PATHS}

    def admission(self, values, event, result):
        if event == "call":
            require(re.fullmatch("projection/[0-9a-f]{64}", values["submission"]), "submission-shape")
            self.row["submission"] = values["submission"]
            if self.files is None:
                self.valid = False
                self.log.gaps.add("unexpected-output")
                return
            submission = writer_projections._submission(HANDLER, self.request["revision"], self.row["input"], self.files)
            require(values["submission"] == submission and values["before"] == self.row["input"], "submission-changed")
        elif result:
            self.row["descriptor"] = result["descriptor"]

    def publication(self, values, event, result):
        if event == "return" and result and result["kind"] == "ViewPublished" and result["aggregate"] == ITEM:
            self.fact = result["id"]

    def settled(self, values, event, result):
        if event == "return" and result and result["consumer"] == HANDLER:
            require(result["event"] == self.row["request"] and result["try"] == self.row["ordinal"], "wrong-settlement")
            self.settlement = result["state"]

    def released(self, values, event, result):
        if event == "return" and result and values["lease"]["consumer"] == HANDLER:
            self.settlement = "released"

    def _confirm(self):
        """Preserve evidence of an effect even when it cannot qualify for comparison."""
        row = self.row
        self.edition()
        git = self.fixture.git
        if "input" in row:
            tree = git.ref(row["input"] + "^{tree}")
            require(tree and _OID.fullmatch(tree), "input-unavailable")
            row["tree"] = tree
        if self.fact:
            # Ledger.fact can return before the transaction commits.
            with git.ledger() as ledger:
                page, = ledger.lookup(event=self.fact)
            require(page["id"] == self.fact and page["kind"] == "ViewPublished"
                    and page["aggregate"] == ITEM and page["cause"] == row["submission"], "publication-missing")
            row.update(state="done" if self.settlement == "done" else "lost", event=self.fact)
        if not self.valid or not self.fact and "descriptor" not in row:
            return
        receipt = git.receipt(row["submission"])
        require(receipt and receipt["descriptor"] == row["descriptor"] and receipt["before"] == row["input"]
                and receipt["paths"] == list(PATHS), "admission-missing")
        if self.fact:
            payload = dict(revision=receipt["after"], input=row["input"], requested=self.request["revision"],
                           handler=HANDLER, files=self.files)
            fact = fact_document(self.request["repository"], "ViewPublished", ITEM, row["submission"], payload)
            require(page == fact, "publication-differs")
            row["seal"] = dark.attestation(self.request, fact, receipt, row["tree"], row["producer"])

    def finish(self):
        row = self.row
        if row is None:
            return
        row.update(settlement=self.settlement, state="admitted" if "descriptor" in row else self.reason or "interrupted")
        try:
            self._confirm()
        except Exception:
            self.log.gaps.add("unverified-attempt")
        if self.files is not None and "event" not in row:
            # Only an interrupted or refused render needs a copy of these digests.
            row["files"] = self.files
        if (row["state"], self.settlement) not in (("done", "done"), ("waiting", "retry"), ("inapplicable", "done")):
            self.log.gaps.add("partial-attempt")
        self.log.append(row)


class Observer:
    """Opt in for one isolated producer. Ordinary work never imports or installs this observer."""

    def __init__(self, fixture, *, limit=MAX_OBSERVATIONS):
        require(type(fixture) is script_dark_fixture._Fixture and fixture.lab.isolated()
                and fixture.git is fixture.lab.writer, "requires-disposable-writer")
        self.fixture, self.log = fixture, _Log(limit)

    def consume(self):
        f = self.fixture
        require(f.lab.isolated() and f.git is f.lab.writer, "requires-disposable-writer")
        probe = callback = None
        try:
            if sys.getprofile() is not None:
                self.log.gaps.add("profile-busy")
            else:
                probe = _Attempt(f, self.log)
                callback = probe.profile
                sys.setprofile(callback)
        except Exception:
            self.log.gaps.add("capture-error")
        replies = None
        try:
            replies = writer_effects.consume(f.lab.services, f.git, HANDLER, 1)
            return replies
        finally:
            if probe is not None:
                try:
                    if sys.getprofile() is callback:
                        sys.setprofile(None)
                    else:
                        self.log.gaps.add("profile-lost")
                        probe.valid = False
                    probe.finish()
                    if (replies or replies is None) and not probe.row:
                        self.log.gaps.add("attempt-not-seen")
                except Exception:
                    self.log.gaps.add("capture-error")

    def freeze(self):
        """Join against the ordinary ledger and both ITL histories. No invented outcomes."""
        f = self.fixture
        require(f.lab.isolated() and not f.attempts, "mixed-observers")
        rows = self.log.read()
        f.attempts = [_attempt(row) for row in rows]
        interval, _ = f.freeze()
        # Error text belongs to the producer. A nonterminal delivery only needs its state and try count.
        for delivery in interval["deliveries"].values():
            if delivery["state"] != "done":
                delivery["detail"] = None
        interval["end"]["chain"] = dark.interval_key(interval)
        gaps = self.log.gaps
        pages = [r for r in interval["ledger"] if r["kind"] == "ViewPublished" and r["aggregate"] == ITEM]
        if Counter(r["id"] for r in pages) != Counter(r["event"] for r in rows if "event" in r):
            gaps.add("publication-coverage")
        if len({r["requested"] for r in pages}) != len(pages):
            gaps.add("multiple-publications")
        admitted = {r["submission"] for r in interval["ledger"]
                    if r["kind"] in ("CommitLanded", "SubmissionSatisfied")
                    and r["submission"].startswith("projection/") and set(r["paths"]).intersection(PATHS)}
        if admitted != {r["cause"] for r in pages}:
            gaps.add("admission-coverage")
        seen = Counter(row["request"] for row in rows)
        for name, delivery in interval["deliveries"].items():
            consumer, _, ident = name.partition(":")
            if consumer == HANDLER and (seen.pop(ident, 0) != delivery["tries"] or delivery["state"] != "done"):
                gaps.add("attempt-coverage")
        if seen:
            gaps.add("unexpected-request")
        packet = dict(form=FORM, interval=interval, observations=rows, gaps=sorted(gaps))
        require(len(encoded(packet).encode()) <= dark.BUDGET, "evidence-bound")
        return packet, key(packet)


def _read(raw, pin):
    """The independent producer reply supplies the expected pin, never the evidence file."""
    require(len(raw) <= dark.BUDGET and dark.digest(raw) == pin, "wrong-evidence-pin")
    packet = json.loads(raw)
    require(encoded(packet).encode() == raw and packet["form"] == FORM, "noncanonical-evidence")
    require(packet["interval"]["end"]["source"] == "fixture", "wrong-source")
    return packet


class _Retained:
    """Just the Git object reads used by Q193. No journal, writer, working tree data or refs."""

    def __init__(self, root, repository):
        self.root, self.repository = root, repository
        self.identity = root.stat()
        self.git = self.lab = self

    def isolated(self):
        return (self.root.exists() and self.root.resolve() == self.root
                and os.path.samestat(self.identity, self.root.lstat())
                and not (self.root / ".git/itl-writer-v1").exists())

    def command(self, *args, **options):
        require(self.isolated() and next(a for a in args if not a.startswith("-")) in
                ("cat-file", "ls-tree", "diff", "merge-base", "grep", "rev-parse"), "unexpected-object-read")
        with git_objects.offline():
            return git_objects.git(self.root, *args, **options)

    call = commit_writer.Authority.call
    read = commit_writer.Authority.read
    changes = commit_writer.Authority.changes
    ancestor = commit_writer.Authority.ancestor


@contextmanager
def frozen_sample():
    """A new invented producer per invocation. It has exited before the reader gets a handle."""
    with _sample("clean") as (view, packet, pin, _):
        yield view, packet, pin


@contextmanager
def _sample(scenario):
    with scratch("script-observations-") as folder:
        root = Path(folder)
        env = session_journal._environment(root)
        for name in ("itl", "jj"):
            path = shutil.which(name)
            require(path and Path(path).is_absolute(), "missing-fixture-program")
            env["PATH"] += os.pathsep + str(Path(path).parent)
        env.update(PYTHONPATH=str(ROOT), ITL_LANDING_RELAY="off", ITL_UNDER_TEST="1",
                   GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="file", GIT_NO_REPLACE_OBJECTS="1")
        result = subprocess.run([sys.executable, "-B", "-m", "factory.services.script_observation_lab", scenario],
                                cwd=root, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=45)
        require(result.returncode == 0, "producer-unavailable")
        reply = json.loads(result.stdout)
        pin = reply.pop("pin")
        with (root / "interval").open("rb") as stream:
            packet = _read(stream.read(dark.BUDGET + 1), pin)
        require(reply["repository"] == packet["interval"]["end"]["repository"], "repository-changed")
        yield _Retained(root / "retained", reply["repository"]), packet, pin, reply
