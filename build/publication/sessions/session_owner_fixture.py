"""Disposable, made-up processes for the owner rehearsal. No link from any live command.

`python3 -m factory.session_owner_fixture TOP STEPS` runs the JSON list STEPS in one fresh process and prints
one line of JSON for each. A step that fails prints its refusal and ends the process with 3. A step can also
ask to be killed at a fault point, and then the process is gone without a word, as a real one would be.
"""
from collections import Counter
import json
import os
from pathlib import Path
import secrets
import signal
import sys
import time
from types import SimpleNamespace

from factory.base.refs import WriterError
from factory.landing.commit_writer import Authority
from factory.older import sync
from factory.services import dark_box, session_events as events, session_owner
from factory.services import session_redaction as redaction
from factory.services.session_capture import Scanner, opaque
from factory import session_commit_fixture as commits


def environment(top):
    """Home, configuration, state, caches, stores and scratch of parent and child are all under TOP."""
    env = commits.environment(SimpleNamespace(top=Path(top)))
    env.update(ITL=dark_box.program())
    return env


def line(text):
    return (json.dumps(dict(type="user", message=dict(role="user", content=text))) + "\n").encode()


class Shop(commits.Checkout):
    """The checkout of the commit fixture, also over one that exists already."""

    def __init__(self, owner, *, existing):
        if not existing:
            super().__init__(owner)
        else:
            self.owner, self.root = owner, owner.workspace
            if not (self.root / ".jj").is_dir():          # a restored checkout has its Git objects and refs only
                self.jj("git", "init", "--colocate", ".").check_returncode()
            self.authority = Authority(self.root)
            with self.authority.ledger() as ledger:
                self.authority.reconcile(ledger)
            state = SimpleNamespace(STATE=owner.top / "state", REDACTION_POLICY=sync.REDACTION_POLICY,
                                    full_audit=sync.full_audit, finding_id=self.finding,
                                    Redactor=lambda at: Scanner(owner._state().policy))
            repo = SimpleNamespace(REPO=self.root, jj=self.jj, trace_owned=sync.trace_owned,
                                   session_trailers=sync.session_trailers)
            self.services = SimpleNamespace(repo=repo, state=state,
                                            traces=SimpleNamespace(seal_run_records=sync.seal_run_records),
                                            decisions=SimpleNamespace(decision_problems=self.decisions))
        self.effects = Counter()
        for name in ("request", "admit"):                  # what a recovery read must never start
            setattr(self.authority, name, self._counted(name, getattr(self.authority, name)))
        self.book = None

    def _counted(self, name, call):
        def counted(*args, **options):
            self.effects[name] += 1
            return call(*args, **options)
        return counted


class Stage:
    def __init__(self, top):
        self.top, self.owner, self.shop = Path(top), None, None
        self.file = self.top / "fixture.json"
        self.lease = {}                                       # term and clock of a lease, when a test sets them
        self.said = json.loads(self.file.read_text()) if self.file.exists() else None

    def state(self):
        p = self.said["policy"]
        policy = redaction.Policy(p["scope"], self.said["policies"][-1], (), "", bytes.fromhex(p["marker"]),
                                  frozenset(), frozenset())
        return redaction.State(policy, frozenset(self.said["withdrawn"]), frozenset(self.said["published"]))

    def save(self):
        self.file.write_text(json.dumps(self.said))

    def options(self):
        return dict(policies=self.said["policies"], excluded=(), **self.lease)

    def book(self):
        if self.shop.book is None:
            self.shop.book = self.owner.book(self.shop.authority, self.shop.services)
        return self.shop.book

    def source(self, name):
        return self.owner.providers.claude / f"{name}.jsonl"

    # One method a step. Each returns what the parent may look at: counts and opaque handles.
    def create(self):
        # An invented policy. Its marker is random bytes made here and now.
        self.said = dict(repo=opaque(), policy=dict(scope=opaque(), marker=secrets.token_hex(32)), policies=[opaque()],
                         withdrawn=[], published=[])
        self.save()
        self.owner = session_owner.create(self.top, self.said["repo"], self.state, **self.options())
        self.shop = Shop(self.owner, existing=False)
        return dict(generation=self.owner.generation)

    def open(self, takeover=False, repo=None, policies=None):
        options = dict(self.options(), **({"policies": policies} if policies else {}))
        self.owner = session_owner.reopen(self.top, repo or self.said["repo"], self.state, takeover=takeover, **options)
        return dict(generation=self.owner.generation, paused=self.owner.paused)

    def restore(self, chain):
        self.owner = session_owner.restore(chain, self.top, self.said["repo"], self.state, **self.options())
        return dict(generation=self.owner.generation, paused=self.owner.paused)

    def establish(self, **accepted):
        report = self.owner.establish(**accepted)
        self.shop = Shop(self.owner, existing=True) if (self.owner.workspace / ".git").exists() else None
        return report

    def inspect(self):
        return self.owner.inspect()

    def say(self, name, text):
        path = self.source(name)
        path.write_bytes((path.read_bytes() if path.exists() else b"") + line(text))
        return dict(bytes=path.stat().st_size)

    def write(self, name, texts):
        self.source(name).write_bytes(b"".join(map(line, texts)))
        return dict(bytes=self.source(name).stat().st_size)

    def capture(self, producer=None):
        sealed = self.owner.reconcile(**({"producer": producer} if producer else {}))
        return dict(cuts=[s.seal.cut for s in sealed], generations=[s.seal.generation for s in sealed],
                    boundaries=[s.seal.boundary for s in sealed], read=self.owner.work["originalRead"])

    def coverage(self):
        return dict(self.owner.coverage())

    def commit(self, file, text, private=False, admit=True, producer="alpha"):
        snapshot = self.shop.snapshot({file: text.encode()})
        request = self.book().prepare(snapshot, producer, private=private)
        said = dict(attempt=request["attempt"], candidate=request["candidate"])
        if admit and not private:
            said["state"] = self.book().admit(request["attempt"])[0]["state"]
        return said

    def admit(self, attempt):
        return dict(state=self.book().admit(attempt)[0]["state"])

    def admit_open(self):
        attempt, = self.attempts()["open"]
        return self.admit(attempt)

    def retry(self, revision, attempt):
        """Ask again for the same prepared revision after a confirmed refusal. Never by itself."""
        request = self.book().submit_prepared(revision, replaces=attempt)
        return dict(attempt=request["attempt"], state=self.book().admit(request["attempt"])[0]["state"])

    def recover(self):
        view = self.book().recover().view
        return dict(seq=len(view.events), prepared=len(view.prepared), bound=sorted(view.bindings),
                    outcomes={rev: view.required(rev)["outcome"] for rev in view.bindings})

    def journal(self):
        prefix = self.owner.journal.read()
        return dict(seq=prefix.seq, kinds=dict(Counter(e["kind"] for e in prefix.view.events.values())),
                    digest=prefix.digest())

    def bytes(self, cut):
        from hashlib import sha256
        return dict(sha256=sha256(self.owner.verify(cut, materialize=True)).hexdigest())

    def checkpoint(self, folder, previous=None):
        return self.owner.checkpoint(folder, authority=self.shop and self.shop.authority, previous=previous)

    def policy(self):
        self.said["policies"].append(opaque())
        self.save()
        self.owner.policies = tuple(self.said["policies"])
        return dict(editions=len(self.said["policies"]))

    def die(self, point):
        def fault(where):
            if where == point:
                os.kill(os.getpid(), signal.SIGKILL)
        self.owner.fault = fault
        return dict(armed=point)

    def during(self, point, steps):
        """Other work at a fault point, once: what a second thread or a later call would do meanwhile."""
        def fault(where):
            if where == point:
                self.owner.fault = lambda where: None
                self.meanwhile = [getattr(self, name)(*arguments) for name, *arguments in steps]
        self.owner.fault = fault
        return dict(armed=point)

    def meanwhile_(self):
        return dict(said=self.meanwhile)

    def attempts(self):
        rows = self.owner.db.execute("SELECT id, revision, recorded, outcome FROM attempts ORDER BY rowid").fetchall()
        return dict(open=[r["id"] for r in rows if r["outcome"] is None], revisions=[r["revision"] for r in rows],
                    outcomes=[r["outcome"] for r in rows], requested=[r["recorded"] is not None for r in rows])

    def close(self):
        self.owner.close()
        return {}

    def effects(self):
        return dict(self.shop.effects) if self.shop else {}

    def line(self):
        from factory.base.refs import LINE
        return dict(line=self.shop.authority.ref(LINE))

    def await_(self, mark, go):
        """Say that this process holds the owner, then stand still until the parent lets it go on."""
        Path(mark).write_text("held")
        for _ in range(600):
            if Path(go).exists():
                return dict(waited=True)
            time.sleep(0.05)
        raise OSError("nobody let this process go on")


def main(top, steps):
    os.umask(0o077)
    stage = Stage(top)
    for name, *arguments in steps:
        options = arguments.pop() if arguments and isinstance(arguments[-1], dict) else {}
        try:
            said = getattr(stage, name)(*arguments, **options)
        except (events.Invalid, WriterError, OSError) as error:
            print(json.dumps(dict(step=name, refused=type(error).__name__, codes=list(getattr(error, "codes", ())),
                                  report=getattr(error, "report", None))), flush=True)
            return 3
        print(json.dumps(dict(step=name, **said)), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], json.loads(sys.argv[2])))
