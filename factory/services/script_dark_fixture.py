"""Invented writer and journals. The comparison itself never runs a writer or takes a lease."""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

from factory.base.refs import BASE, JOURNAL, LINE, PREFIX, WriterError, key
from factory.landing.writer_ledger import fact_document
from factory.rules.files import Files
from factory.services import dark_box, dark_run, script_dark as check
from factory.services.watcher_runner_lab import rehearsal
from engine.work import ledger_load
import writer_projections as writer


def _repo(folder):
    return (folder/"repo/.git/itl/repository").read_text().strip()


class _Fixture:
    def __init__(self, lab):
        self.lab = lab
        self.git = lab.writer
        lab.services.repo.jj("new", lab.base).check_returncode()
        self.attempts, self.controls = [], []
        self.folders = dict(mirror=lab.top/"writer-events", shadow=lab.top/"private-dark")
        self.clients = {}
        for name, dest in self.folders.items():
            dark_box.prepare(dest)
            self.clients[name] = dark_box.open_journal(dest, "fixture-"+name)
        self.loaded = check.edition()
        self.copied = 0
        # Separate sentinels. Only the existing reader sees this disposable ordinary status.
        assert dark_run.folder().is_relative_to(lab.top)
        dark_run.folder().mkdir(parents=True)
        sample = dict(all=7, same=7, waiting=0, explained={}, unexplained=[], ahead=[])
        status = dict(at="2026-12-27T00:00:00+00:00", form=dark_box.FORM, live=7, briefs=2,
                      repository=lab.repository, compared=dict.fromkeys(dark_run.COMPARED, sample))
        (dark_run.folder()/"status.json").write_text(json.dumps(status))

    def sentinel(self):
        status = dark_run.known()
        with self.git.ledger() as ledger:
            rows = [tuple(r) for r in ledger.db.execute("SELECT * FROM deliveries ORDER BY event, consumer")]
            events = [tuple(r) for r in ledger.db.execute("SELECT * FROM events ORDER BY seq")]
        return (status["form"], status["live"], status["briefs"], key(status), key([rows,events]),
                self.git.call("show-ref"), *(client.ask()["head"] for client in self.clients.values()))

    def _schedule(self):
        self.lab.reconcile()
        with self.git.ledger() as ledger:
            while lease := ledger.claim("projections"):
                answer = writer.schedule(self.git, lease["event"])
                check.require(ledger.settle(lease, "done", answer), "lost-schedule")

    def land(self, changes, *, caller=False):
        rev = self.lab.commit(changes, parents=[self.git.ref(LINE)], trace=False)
        check.require(self.lab.manual(rev)["state"] == "accepted", "fixture-admission")
        self._schedule()
        if caller:
            self.controls.append(rev)
        return rev

    def costs_ready(self):
        # A test-cost decision is an input to this exercise. Never start the cost renderer.
        with self.git.ledger() as ledger:
            lease = ledger.claim("test-costs")
            check.require(lease and ledger.settle(lease, "done", dict(state="fixture")), "cost-input")

    def attempt(self, *, lose=False):
        with self.git.ledger() as ledger:
            lease = ledger.claim(check.HANDLER)
            check.require(lease, "no-script-request")
            request = lease["event"]
            ident = request["id"]
            attempt = dict(request=ident, ordinal=lease["try"])
            # A retry of a completed publication sees the earlier durable fact. The fixture
            # acknowledges that result instead of generating a new page from a later tip.
            prior = ledger.db.execute(
                "SELECT payload FROM events WHERE kind='ViewPublished' AND json_extract(payload,'$.handler')=?"
                " AND json_extract(payload,'$.requested')=? LIMIT 2", (check.HANDLER,request["revision"])).fetchall()
            if prior:
                check.require(len(prior) == 1 and lease["try"] > 1, "ambiguous-recovery")
                publication = json.loads(prior[0][0])
                result = {k:publication[k] for k in ("handler","revision","input","requested","files")}
                check.require(ledger.settle(lease, "done", result), "lost-recovery")
                self.attempts.append(dict(attempt, state="duplicate", repeats=key(result)))
                return "duplicate"
            # Capture the loaded code before the call and bind it to BOTH full facts on return.
            producer = check.edition()
            before = self.git.ref(LINE)
            try:
                result = writer.render(self.lab.services, self.git, request)
            except WriterError as exc:
                if str(exc) != "waiting for the test-cost projection for " + request["revision"]:
                    raise
                check.require(ledger.settle(lease, "retry", dict(state="waiting")), "lost-wait")
                self.attempts.append(dict(attempt, state="waiting"))
                return "waiting"
            check.require(producer == self.loaded == check.edition(), "writer-code-moved")
            if result.get("state") == "not-applicable":
                check.require(not lose, "no-published-output")
                self.attempts.append(dict(attempt, state="inapplicable", input=before))
            else:
                check.require(result["input"] == before, "render-input-moved")
                submission = writer._submission(check.HANDLER, request["revision"], before, result["files"])
                fact = fact_document(request["repository"], "ViewPublished", check.ITEM, submission, result)
                check.require(ledger.lookup(event=fact["id"]) == [fact], "missing-output")
                receipt = self.git.receipt(submission)
                tree = self.git.call("rev-parse", before+"^{tree}").decode().strip()
                seal = check.attestation(request, fact, receipt, tree, producer)
                self.attempts.append(dict(attempt, state="lost" if lose else "done", event=fact["id"], seal=seal))
            check.require(ledger.settle(lease, "retry" if lose else "done", {} if lose else result), "lost-result")
        self._schedule()
        return self.attempts[-1]["state"]

    def _relay(self, history):
        """Import actual writer events with ledger_load's mapping. Never invent historical attempts."""
        itl = dark_box.client()
        for ident, event in history.events[self.copied:]:
            if found := history.landing(ident, event):
                kind, item, causes, actor, data = found
                self.clients["mirror"].apply(itl.record(ident, kind, 1, item, data, actor=actor,
                                                      inputs=causes, occurred=history.occurred(ident,event)))
            self.copied += 1

    def _follow(self):
        with patch.object(dark_box, "REPO", self.lab.root):
            dark_box.feed(self.clients["shadow"])
            dark_box.decide(self.clients["shadow"], Files(self.lab.root))

    def freeze(self, prior=None, *, lag=False):
        """One private export and its external pin. The capped ledger belongs only to this fixture."""
        check.require(self.lab.isolated(), "requires-fixture")
        before = prior or {}
        with self.git.ledger() as ledger:
            check.require(ledger.db.execute("SELECT count(*) FROM events").fetchone()[0] <= check.LIMIT, "fixture-size")
            history = ledger_load.History(ledger)
            self._relay(history)
            deliveries = {consumer+":"+event:dict(state=state, tries=tries, detail=json.loads(detail) if detail else None)
                          for consumer,event,state,tries,detail in ledger.db.execute(
                "SELECT consumer,event,state,tries,detail FROM deliveries WHERE consumer IN ('projections',?)",
                (check.HANDLER,))}
        if not lag:
            self._follow()
        last = self.git.ref(PREFIX+"record")
        records = []
        while last != before.get("last"):
            check.require(last and len(records) < check.LIMIT, "record-gap")
            raw, _, body = self.git.call("cat-file", "commit", last).partition(b"\n\n")
            parents = [p.split()[1].decode() for p in raw.splitlines() if p.startswith(b"parent ")]
            previous = parents[0] if parents else None
            records.append(dict(oid=last, previous=previous))
            last = previous
        records.reverse()
        end = dict(form=check.FORM, source="fixture", repository=self.lab.repository, edition=self.loaded,
                   origin=self.git.ref(BASE), base=self.lab.base, last=self.git.ref(PREFIX+"record"),
                   journal=self.git.ref(JOURNAL), line=self.git.ref(LINE), ledger=len(history.events),
                   records=before.get("records",0)+len(records), attempts=len(self.attempts), controls=len(self.controls),
                   replacements=self.git.replacements())
        interval = dict(previous=prior, end=end, first=records[0]["oid"] if records else None,
                        records=records, ledger=[e for _,e in history.events[before.get("ledger",0):]],
                        deliveries=deliveries, attempts=self.attempts[before.get("attempts",0):],
                        controls=self.controls[before.get("controls",0):])
        for name, work in self.clients.items():
            end[name], interval[name] = check.page(work, _repo(self.folders[name]), before.get(name))
        end["chain"] = check.interval_key(interval)
        return deepcopy(interval), key(interval)


@contextmanager
def fixture():
    with rehearsal() as lab:
        yield _Fixture(lab)
