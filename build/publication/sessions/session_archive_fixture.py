"""Q175 invented Q103 → Q101 inputs. Only disposable state and the directory transport."""
from contextlib import closing, contextmanager
from dataclasses import replace
import os
from pathlib import Path
from secrets import token_bytes
from types import SimpleNamespace
from unittest.mock import patch

from factory.base.places import scratch
from factory.services import session_capture as capture
from factory.services import session_events as cuts, session_journal, session_redaction
from factory.services.session_archive_store import digest
from factory.services.session_commits import Commits
from factory.test_session_archive import History, layout, ref
from factory.test_session_commits import put, say
import artifacts
import trace_cut


def empty():
    for access in ("ordinary", "restricted"):
        if list(artifacts.store_for(access).list("")):
            raise ValueError("expected an empty store")


class Fixture(History):
    """In-process validated Q100 prefix and invented binding in place of ITL and Git."""

    def __init__(self):
        super().__init__()
        self.repo = self.view.repo
        policy = session_redaction.Policy(capture.opaque(), capture.opaque(), (), "", token_bytes(32),
                                          frozenset(), frozenset())
        self.state = session_redaction.State(policy, frozenset(), frozenset())
        self.fenced = False

    def guard(self):
        if self.fenced:
            raise cuts.Gap("fixture owner fenced")

    def read(self):
        return self

    def append(self, *events):
        for event in events:
            self.view._add(event)
        return self

    def qualify(self, seal):
        revision, attempt = f"{self.number:040x}", capture.opaque()
        prep = self.event("CutBindingPrepared", revision=revision, change=ref(20), attempt=attempt,
                          pins=[dict(cut=seal.cut, activity=ref(21), authors=[], basis="unknown")])
        outcome = self.event("CutGitObserved", revision=revision, attempt=attempt, outcome="accepted",
                             landing="b"*40, line="c"*40)
        binding = self.event("CutBindingAccepted", preparation=prep, outcome=outcome)
        grant, request = permission(self.repo, seal, binding, self.classes)
        self.append(grant, request)
        return request["id"]

    def prepare(self, text, *, edit=False, rotate=False, policy=False):
        if policy:
            self.state = replace(self.state, policy=replace(self.state.policy, edition=capture.opaque()))
        if rotate:
            put(self.path.with_suffix(".next"), say(text)).replace(self.path)
        elif edit:
            put(self.path, say(text))
        elif text is not None:
            with self.path.open("ab") as f:
                f.write(say(text))
        seal = self.owner.reconcile(producer="alpha")[0].seal
        return self.qualify(seal)

    def expected(self, request):
        # Full native normalization independent of capture indexes and archive descriptors.
        # The invented text here contains nothing to redact.
        data = trace_cut.snapshot(self.path, "alpha", "", str.encode)
        t = self.target(request)
        if (len(data), digest(data)) != (t["length"], t["digest"]):
            raise ValueError("independent rendering differs")
        return data

    def source(self, request, where=None):
        return self.book.archive_source(request, self, where or layout().sessions)


def permission(repo, seal, binding, classes):
    where = layout().sessions
    target = dict(cut=seal.cut, access="ordinary", purpose="archive", permission=1, descriptor=capture.opaque(),
                  representation=capture.opaque(), encoding="rendered", length=seal.length, digest=seal.digest,
                  destination=where.destination, environment=where.environment, storeGeneration=1, receiptFormat="v1")
    classes[target["descriptor"]] = "ordinary"
    common = dict(repo=repo, actor={"kind": "unknown"}, occurred=capture.now())
    grant = cuts.event("CutPermission", capture.opaque(), **common, binding=binding, target=target,
                       allow=True, authority=capture.opaque())
    request = cuts.event("CutEffectRequested", capture.opaque(), **common, decision=grant["id"],
                         descriptor=target["descriptor"])
    return grant, request


@contextmanager
def producer():
    with scratch("archive-source-") as folder, patch.dict(os.environ, session_journal._environment(Path(folder)),
                                                         clear=True):
        empty()
        history = Fixture()
        owner = capture.Captures(Path(folder), history, lambda: history.state)
        with closing(owner.db):
            history.owner = owner
            owner.guard = history.guard
            history.path = owner.providers.claude / "alpha.jsonl"
            authority = SimpleNamespace(root=owner.workspace, directory=owner.workspace / ".git/writer")
            history.book = Commits(owner, authority, None)
            yield history


def perform(writer, lease, request, source):
    return writer.perform(request, source, lease, attempt=capture.opaque(), receipt=capture.opaque(),
                          occurred=capture.now())


def fresh(history):
    """A cold consumer gets only the protected facts and dispositions."""
    other = History()
    other.view = cuts.replay(history.repo, history.view.events.values())
    other.classes = history.classes.copy()
    other.legacy, other.closed = history.legacy.copy(), history.closed.copy()
    return other
