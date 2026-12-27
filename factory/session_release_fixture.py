"""Rehearse an invented promotion without accepting a repository, route or credentials."""
from contextlib import contextmanager
from dataclasses import asdict, replace
import json
import secrets

from factory.services import session_events as cuts, session_journal, session_release as release
from factory.services import session_release_git, session_release_custody, session_redaction as redaction
from factory.services.session_history import digest, encode
from factory.services.session_release_delivery import Delivery, Interrupted, approved, worker


def ref(n):
    return f"{n:032x}"


def alias(n):
    return f"00000000-0000-4000-8000-{n:012x}"


REPO = ref(1)
WHEN = "2026-12-27T00:00:00.000Z"
ONE = b'{"number":1}\n'
TWO = ONE + b'{"number":2}\n'
JOB = b'{"answer":"made up"}\n'


def event(n, kind, **fields):
    return cuts.event(kind, ref(n), repo=REPO, occurred=WHEN, actor={"kind": "unknown"}, **fields)


def turn(n, data, **prior):
    return [event(n, "CutObserved", session=ref(2), stream=ref(3), generation=1, source=ref(n+99),
                  boundary=len(data), **prior),
            event(n+1, "CutSealed", observation=ref(n), normalizer=ref(101), redaction=ref(102),
                  decisions=ref(103), length=len(data), digest=digest(data))]


def binding(n, cut, commit, line):
    # Same Q103 join for a satisfied side member and its accepted merge.
    return [event(n, "CutBindingPrepared", revision=commit, attempt=ref(n+2), change=ref(n+3),
                  pins=[dict(cut=cut, activity=ref(n+4), authors=[], basis="unknown")]),
            event(n+1, "CutGitObserved", revision=commit, attempt=ref(n+2), landing=line, line=line,
                  outcome="accepted" if commit == line else "satisfied")]


def request(n, cut, binding_id, data):
    target = dict(cut=cut, access="public", purpose="read", permission=1, descriptor=ref(n+4),
                  representation=ref(n+5), encoding="release", length=len(data), digest=digest(data),
                  destination=release.location("replacement"), environment=release.handle("disposable"),
                  storeGeneration=1, receiptFormat="v1")
    return [event(n, "CutPermission", binding=binding_id, target=target, authority=ref(n+6), allow=True),
            event(n+1, "CutEffectRequested", decision=ref(n), descriptor=target["descriptor"])]


class Example:
    def _correction(self):
        word = "invented-fragment"
        policy = redaction.Policy(ref(81), ref(82), (), "", secrets.token_bytes(32), frozenset(), frozenset())
        self.state = redaction.State(policy, frozenset(), frozenset())
        self.stream = redaction.Stream(REPO, ref(80), ref(83), current=lambda: self.state,
                                       permitted=lambda seal, scope, purpose: purpose == "candidate" and scope == ref(81))
        raw = encode(dict(type="user", message=dict(role="user", content="[hidden] " + word))) + b"\n"
        old = self.stream.capture(policy, ref(84), raw)
        self.original = self.stream.read(policy, old, purpose="candidate", full=True)
        policy = replace(policy, edition=ref(85), literals=((word, "[masked]", 0, "hostname"),))
        self.state = replace(self.state, policy=policy, published=frozenset({old.cut}))
        self.corrected, = self.stream.correct(policy, full=True)
        body = self.stream.read(policy, self.corrected, purpose="candidate", full=True)
        release.check(old.cut == self.corrected.revises and word.encode() not in body and b"[hidden]" in body,
                      "prior marker lost")
        return body

    def render(self, member):
        if member.name == "old":
            return self.stream.read(self.state.policy, self.corrected, purpose="candidate", full=True)
        return self.bodies[member.name]

    def __init__(self, git, custody, events, mode):
        self.git, self.custody, self.events = git, custody, events
        self.rows, self.grants, self.bodies, self.aliases = [], {}, {}, {}
        self.delivery = Delivery("replacement", 1)
        self.base = git.commit()
        git.seed(self.base)
        files, trailers = {"verification/results/work/result.json": JOB}, []
        custody.whole("work", JOB)
        if mode != "events":
            corrected = self._correction()
            child = b'{"child":true}\n'
            sid = alias(7)
            manifest = dict(session_id=sid, log=dict(sha256=digest(self.original)),
                            subagents=[dict(log=dict(sha256=digest(child)))])
            files[f"traces/{sid}/manifest.json"] = encode(manifest)
            trailers.append((sid, digest(self.original)))
        left = git.commit((self.base,), files, trailers)
        self.side = git.commit((self.base,))
        self.head = git.commit((left, self.side))
        release.check(mode in ("mixed", "legacy", "events"), "unknown rehearsal")
        release.checkpoint(git, self.base, self.head, self.head)

        if mode != "events":
            self.add("old", 7, self.original, "traces", [left], corrected=corrected)
            self.add("child", 7, child, "traces", [], kind="helper", current=False)
        if mode != "legacy":
            events.extend([*turn(10, ONE), *binding(20, ref(11), self.side, self.head),
                           *turn(30, TWO, previous=ref(11)), *binding(40, ref(31), self.head, self.head)])
            events.extend(list(cuts.replay(REPO, events).joins()))
            for n, data, rev in ((10, ONE, self.side), (30, TWO, self.head)):
                cut = ref(n+1)
                custody.put(cut, data, previous=ref(11) if n == 30 else None)
                accepted = cuts.replay(REPO, events).required(rev)["binding"]
                events.extend(request(n+40, cut, accepted, data))
                self.add(cut, 2, data, "itl", [rev], kind="tail" if n == 30 else "main", current=n == 30)
        self.add("neighbor", 8, ONE, "providers", [], kind="uncommitted")
        self.add("private", 9, None, "raw", [], kind="helper", visibility="private")
        self.add("scratch", 10, None, "providers", [], visibility="excluded")
        self.add("other", 11, None, "providers", [], kind="uncommitted", visibility="unrelated")

        view = cuts.replay(REPO, events)
        prefix = session_journal.Prefix(digest(encode(events)), len(events), view)
        self.prefix = prefix.export()
        revisions = git.range(self.base, self.head)
        coverage = {r: [p["cut"] for p in view.required(r)["pins"]] if r in view.bindings else [] for r in revisions}
        self.doc = dict(repo=REPO, revision=self.head, base=self.base, revisions=list(revisions), coverage=coverage,
                        prefix=prefix.digest(), seq=prefix.seq, eventHead=prefix.head, occurrences=self.rows,
                        required=list(self.grants), approvals=self.grants, aliases=self.aliases,
                        origin="replacement", generation=1, staging=["legacy"], jobs={"work": [digest(JOB), len(JOB)]},
                        workspaces=["one", "two"])
        self.pin = digest(encode(self.doc))
        self.rights = dict(decision=self.pin, reviewed=self.pin, scan=self.head, tested=self.head, passed=True,
                           workspaces={"one": set(), "two": set()}, holds=[], eligible=set(self.grants),
                           staging={"legacy"}, closed=set())
        self.plan = self.freeze()
        self.service = release.Release(self.plan, git, events, custody, self.delivery, lambda: self.rights, self.render)

    def add(self, name, session, data, origin, commits, *, kind="main", current=True, visibility="public", corrected=None):
        cut = name if origin == "itl" else None
        sid = self.aliases[ref(session)] = alias(session)
        self.rows.append(dict(occurrence=name, session=ref(session), stream=ref(3) if cut else None,
                              generation=1 if cut else None, cutId=None, cut=cut, origin=origin, commits=commits,
                              current=current, kind=kind, client="codex", access="restricted" if origin == "raw" else "ordinary",
                              visibility=visibility, state="verified" if data else "excluded",
                              sha256=digest(data) if data else None, bytes=len(data) if data else None))
        if data is None:
            return
        if not cut:
            self.custody.whole(name, data)
        if corrected:
            self.custody.whole("corrected", corrected)
        self.bodies[name] = corrected or data
        self.grants[name] = dict(object=asdict(approved(sid, corrected or data)), body="corrected" if corrected else name)

    def freeze(self):
        return release.freeze(self.git, self.prefix, encode(self.doc), self.pin)

    def late(self):
        self.events.extend(turn(90, TWO + b'{"later":true}\n', previous=ref(31)))

    def member(self, name):
        return next(m for m in self.plan.members if m.name == name)


@contextmanager
def example(mode="mixed"):
    events = []
    with session_release_git.rehearsal() as git, session_release_custody.rehearsal(REPO, events) as custody:
        yield Example(git, custody, events, mode)


def exercise():
    result = dict(worker=worker())
    with example() as trial:
        service, delivery = trial.service, trial.delivery

        def counts():
            return {name: len(store.objects) for name, store in delivery.origins.items()}

        result.update(commits=len(trial.plan.revisions), required=len(trial.plan.members), excluded=trial.plan.excluded,
                      jobs=len(trial.plan.jobs), before=counts())
        service.stage("legacy")
        trial.late()
        delivery.fail.update({"put", "git"})
        for effect in ("put", "git"):
            try:
                service.promote(person=True)
            except Interrupted as lost:
                release.check(str(lost) == effect, "wrong lost reply")
            else:
                raise AssertionError("missing interruption")
        result.update(promoted=counts(), recovery=service.promote(person=True), recovered=counts())
        service.remove(trial.member(ref(11)).original, person=True, withdrawal=True)
        result.update(withdrawn=counts(), preserved=len(service.restricted))
        service.remove(trial.member("child").original, person=True, withdrawal=False)
        result.update(unpublished=counts(), pending=len(delivery.pending),
                      work={name: dict(store.work) for name, store in delivery.origins.items()})
    return result


if __name__ == "__main__":
    print(json.dumps(exercise(), sort_keys=True))
