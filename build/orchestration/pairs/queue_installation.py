"""The explicitly enrolled, disposable queue reader. No live journal, signer or client."""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
import subprocess
import threading
import time
from types import MappingProxyType

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import key
from factory.rules.pair_dispatch import canonical, decode, identity, require
from factory.services import dispatch_approval, dispatch_signing, selection_ledger
from factory.services.dispatch_clients import Programs
from factory.services.dispatch_files import Vault
from factory.services.pair_dispatch import Dispatch
from factory.services.planning_selection import Desk, Verifier
from factory.services.selection_review import Operator

VERSION = "pairs.queue-trial/1"
ENROLLMENT = "planning/queue/installation"
CLOCK = "planning/queue/trial-clock"


class QueueJournal(pairing.ReservationJournal):
    """A new journal at setup. A subsequent invocation must recover exactly the same installation."""
    legacy = False
    originals = commissions = frozenset()

    @contextmanager
    def preparing(self):
        """Share repeated reads only while building one conditional write, never through an offer."""
        previous = getattr(self._local, "reads", None)
        self._local.reads = {}
        try:
            yield
        finally:
            self._local.reads = previous

    def _call(self, *args, text=b""):
        reads = getattr(getattr(self, "_local", None), "reads", None)
        if reads is None or args[0] not in ("show", "ask", "list"):
            return super()._call(*args, text=text)
        if not reads:
            reads["head"] = super()._call("ask", text=canonical({"questions": [{"status": {}}]}))["head"]
        request = args, text
        if request not in reads:
            result = super()._call(*args, text=text)
            if args[0] == "ask" and result["head"] != reads["head"]:
                raise itl.Refused("headMoved", "journal changed during assignment")
            reads[request] = result
        return deepcopy(reads[request])

    def __init__(self, service, trial):
        self._local = threading.local()
        top = service.vault.folder.parent
        config = trial["queue"]
        require(service.verifier.rehearsal and top.name.startswith("pair-message-") and top.resolve() == top
                and service.scope == trial["scope"] == key(["trial", str(top / "git")])
                and service.verifier.public == trial["public"] and config["format"] == VERSION,
                "wrong queue rehearsal")
        self.root = top / "git"
        require(service.work._directory == self.root, "different queue journal")
        super().__init__(self.root, by=itl.service("dispatch-lab"), run=service.work._run, timeout=4)
        self.context, self.repository = key(trial), identity(config["repository"])
        self.check_enrollment()
        self.planning = top / "planning"
        require(self.planning.is_dir() and self.planning.resolve() == self.planning, "missing rehearsal planning directory")
        self.pins = MappingProxyType(dict(operator=selection_ledger.OperatorPin(trial["public"], True),
                                          desk=selection_ledger.DeskPin(config["desk"], True)))
        self._controlled = config["controlled"]
        self._gate = None

    def check_enrollment(self):
        require(self.value(ENROLLMENT) == (self.context, 1), "different queue enrollment or sessions")

    def send(self, request):
        """Fence enrollment in every transaction, including Q119 writes and joins."""
        self.check_enrollment()
        reads = getattr(getattr(self, "_local", None), "reads", None)
        if reads:
            head = reads["head"]
            reads.clear()
            if request.get("expect", head) != head:
                raise itl.Refused("headMoved", "different assignment cut")
            request = dict(request, expect=head)
        check = itl.check(name=ENROLLMENT, generation=1)
        if request["changes"][:1] == [check]:
            return super().send(request)  # The original request after a lost reply.
        guarded = dict(request, changes=[check, *request["changes"]])
        result = super().send(guarded)
        return dict(result, replies=result["replies"][1:])

    def clock(self):
        if not self._controlled:
            return time.time()
        value, generation = self.value(CLOCK)
        require(generation and type(value) is int, "missing rehearsal clock")
        return value

    @property
    def intake_gate(self):
        self.check_enrollment()
        require(self._gate and self._gate.work is self, "missing the enrolled queue reader")
        return self._gate

    def enroll(self, gate):
        require(self._gate is None and gate.work is self, "wrong or repeated queue enrollment")
        self._gate = gate


class SimulatedPrograms(Programs):
    """Only the exact fictional actors of this bundle. No system directory, IPC or client process."""

    def ready(self):
        return True

    def queue(self, dispatch, actor, notice):
        self.check(dispatch, notice.name, actor)
        require(actor["client"] == "codex" and notice.route == "queue", "unexpected queue route")
        return True

    def directory(self, dispatch, name, actor):
        self.check(dispatch, name, actor)
        require(actor["client"] == "claude", "expected a Claude session")
        return [dict(sessionId=session, name="Session-" + seat) for seat, client, session in sorted(self.trial)
                if client == "claude"]


class _Review:
    """The foreground operator signs exactly what the selection reader displayed."""
    def __init__(self, top, pin):
        self.top, self.pin, self.pending = top, pin, None

    def show(self, preview):
        dispatch_approval.foreground()
        dispatch_approval.display("Disposable planning selection · inspect the scope and exclusions before signing.")
        document = decode(preview.encode())["document"]
        if document["action"] == "queue":
            from factory.services.dispatch_permission import utc
            facts = document["facts"]
            terms = facts["authority"]
            eligible = sum(not m["hold"] for m in facts["members"])
            dispatch_approval.display(f"Allow the desk to assign up to {eligible} of {len(facts['members'])} members once each "
                                      f"under {terms['number']} until {utc(terms['until'])}. "
                                      "No approval to change a hold or release the result.")
            dispatch_approval.display("Eligible seats · " + ", ".join(sorted(terms["seats"])))
            for item in [*facts["covers"], *facts["members"]]:
                dispatch_approval.display(f"{item['id']} e{item['edition']} · {item['review']} · {item['sha256']}")
                if item.get("hold"):
                    dispatch_approval.display(f"{item['id']} · held · {item['hold']}")
        dispatch_approval.display(preview)
        self.pending = preview

    def clear(self):
        self.pending = None

    def confirm(self, preview, raw):
        dispatch_approval.foreground()
        require(self.pending == preview and canonical(decode(preview.encode())["document"]) == raw,
                "different selection than the foreground review")
        self.clear()
        signed = dispatch_signing.protected_sign(raw, self.top.parent / ("key-" + self.top.name), self.pin)
        dispatch_approval.foreground()
        return signed


def connect(service, trial):
    """Called after the bundled reader has checked its location, public pin and activation."""
    from factory.services.planning_dispatch import Gate
    work = QueueJournal(service, trial)
    top = work.root.parent
    d = Dispatch(work, service.vault, key([VERSION, work.context]), service.verifier, clock=work.clock)
    d.programs = SimulatedPrograms(d.scope, d.verifier, frozenset(tuple(row) for row in trial["sessions"]))
    log = selection_ledger.Ledger(work, Vault(top / "intake"), Vault(top / "execution"), work.pins, d.clock)
    gate = Gate(d, Verifier(log), (), {})

    def sign(raw, *, assignment=False):
        doc, pin = decode(raw), work.pins["desk"]
        if assignment:
            require(set(doc) == {"format", "context", "receipt", "manifest"} and doc["format"] == "dispatch-queue-start/1"
                    and doc["context"] == gate.context and identity(doc["receipt"]) and identity(doc["manifest"]),
                    "invalid trial assignment")
        else:
            require(doc["format"] == selection_ledger.FORMAT and doc["purpose"] == pin.namespace
                    and doc["actor"] == selection_ledger.role(doc["action"]) == "desk"
                    and doc["context"] == log.context and doc["repository"] == log.repository,
                    "not an enrolled desk decision")
        signature = subprocess.run([dispatch_signing.KEYGEN, "-Y", "sign", "-f", top / "desk", "-n", pin.namespace],
                                   input=raw, capture_output=True, timeout=5, env={"LC_ALL": "C"})
        require(signature.returncode == 0, "trial desk signature unavailable")
        pin.verify(raw, signature.stdout)
        return signature.stdout

    gate.operator = Operator(log, work.planning, _Review(top, work.pins["operator"]))
    gate.desk = Desk(log, sign)
    gate.sign_assignment = lambda raw: sign(raw, assignment=True)
    gate.queue_enabled = True
    return d
