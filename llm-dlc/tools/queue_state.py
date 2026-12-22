"""Read, lock, merge and durably save the watcher queue. Readers may also resolve its committed line."""
from __future__ import annotations

import contextlib
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Literal, TypedDict, Unpack
import copy
import hashlib
import fcntl
import uuid
from datetime import datetime, timezone
import json
import os
import re
import subprocess
from pathlib import Path
import sys
import time

import queue_lock as locks
from queue_settings import Problem, effective, load_kinds
import run_common
import run_record

QUEUE = "llm-dlc/loop-summaries/queue.json"
LOCK_WAIT = float(os.environ.get("BRIEF_QUEUE_LOCK_WAIT") or 60)


def who(terminal=run_record.person_at_terminal) -> str:
    """Who changed the queue, for its log: a person at a terminal, or the session whose shell ran the command, named
    by the id its client gives it (sessions are published under those ids with their logs)."""
    if terminal():
        return "a person, at their terminal"
    if os.environ.get("CLAUDE_CODE_SESSION_ID"):
        return f"Claude Code session {os.environ['CLAUDE_CODE_SESSION_ID']}"
    if os.environ.get("CODEX_THREAD_ID"):
        return f"Codex thread {os.environ['CODEX_THREAD_ID']}"
    if os.environ.get("ANTIGRAVITY_CONVERSATION_ID"):
        return f"Agy conversation {os.environ['ANTIGRAVITY_CONVERSATION_ID']}"
    return "a session"


def watcher_root(root):
    if not (root / ".jj").exists():
        return root
    default = run_common.jj(root, "workspace", "root", "--name", "default", snapshot=False)
    if default.returncode or not default.stdout.strip():
        raise Problem("cannot locate the default workspace that owns the watcher's project queue")
    return Path(default.stdout.strip()).resolve()


def read(root: Path) -> dict:
    try:
        data = json.loads((root / QUEUE).read_text())
    except FileNotFoundError:
        data = {}
    except (OSError, ValueError) as exc:
        raise Problem(f"cannot read the existing queue at {root / QUEUE}: {exc}") from None
    if not isinstance(data, dict) or not isinstance(data.get("entries", []), list):
        raise Problem(f"invalid existing queue at {root / QUEUE}")
    if data.get("version", 0) == 0:
        data.setdefault("defaults", {})
        data.setdefault("entries", [])
    # The kinds' settings as their file has them now (KINDS): read with the queue each time, so `effective` needs
    # no path. The copy this leaves in the queue's own file is only what was last read, and is never read back.
    data.pop("kinds", None)
    if (kinds := load_kinds(root)) is not None:
        data["kinds"] = kinds
    migrate(data)
    if data.get("hold"):
        data["hold"] = run_common.portable_value(data["hold"], root)
    validate(data)
    return data


def writer_tip(root: Path, *, integration_only=True) -> str | None:
    """Only a checkout without an applicable writer may use the jj parent as its line."""
    from commit_writer import LINE, WriterError
    from writer_workspace import configured

    try:
        authority = configured(root)
        if not authority or (integration_only and watcher_root(root) != root.resolve()):
            return None
        if tip := authority.ref(LINE):
            return tip
        raise Problem("the installed writer has no canonical line")
    except (OSError, WriterError) as exc:
        raise Problem(f"cannot resolve the writer line: {exc}") from exc


class Landed:
    """Pin the admitted writer line, or the first committed jj parent in a legacy checkout.
    No working copy is snapshotted. An unavailable line has a reason and no commit."""

    def __init__(self, root: Path):
        self.root, self.commit, self.why = root, None, None
        if not (root / ".jj").exists():
            self.why = "this checkout is no jj repository: nothing is landed in it"
            return
        try:
            self.commit = writer_tip(root) or run_common.working_parents(root)[0]
        except (Problem, run_common.Problem) as exc:
            self.why = str(exc)

    @staticmethod
    def named(path: str) -> str:
        return "root-file:" + json.dumps(path, ensure_ascii=False)  # the path itself, never a pattern

    def files(self, paths: list[str]) -> set[str]:
        """Which of these files the landed commit holds, in one call."""
        paths = list(dict.fromkeys(paths))
        if not self.commit or not paths:
            return set()
        r = run_common.jj(self.root, "file", "list", "-r", self.commit, "--", *map(self.named, paths), snapshot=False)
        if r.returncode != 0:
            raise Problem(f"could not list the landed line's files: {r.stderr.strip()[-350:]}")
        return set(r.stdout.splitlines()) & set(paths)

    def json(self, path: str) -> dict | None:
        """A JSON file as the landed commit holds it: None when it is not there, or is no JSON object."""
        if not self.commit:
            return None
        r = run_common.jj(self.root, "file", "show", "-r", self.commit, "--", self.named(path), snapshot=False)
        if r.returncode != 0:
            return None
        try:
            value = json.loads(r.stdout)
        except ValueError:
            return None
        return value if isinstance(value, dict) else None


def _said(text: str) -> None:
    print(f"brief_queue.py: {text}", file=sys.stderr, flush=True)


@contextlib.contextmanager
def queue_lock(root: Path, what: str | None = None, wait: float | None = None, *, actor=None, say=_said):
    """The queue's own lock, and nothing else: who has it is beside it, and a wait for it ends."""
    path = root / QUEUE
    try:
        with locks.held(path.with_suffix(".lock"), name="the brief queue's lock", by=actor or who(),
                                      what=what or "a change to the queue",
                                      wait=LOCK_WAIT if wait is None else wait, say=say) as mine:
            yield mine
    except locks.Busy as busy:
        raise Problem(f"{busy}. Nothing was changed: run the command again") from None


def write(root: Path, data: dict, *, before=None, events=(), intake=None, records=()):
    """Save a validated state and recover its transition audit across a process cut. Caller holds the queue lock."""
    jobs = str(Path(__file__).resolve().parents[2] / "jobs")
    if jobs not in sys.path:
        sys.path.append(jobs)
    import attempts
    validate(data)
    path = root / QUEUE
    path.parent.mkdir(parents=True, exist_ok=True)
    recover_audit(root)
    old = json.loads(path.read_bytes()) if path.exists() else {}
    if before is None:
        before = migrate(copy.deepcopy(old)) if old else {"entries": []}
    rows = run_common.portable_value([*audit_rows(before, data, events), *records], root)
    # Hash the same v1 bytes we install, while auditing the full logical transitions.
    stored = storage_record(data)
    if rows:
        # Each row's file is named now, so that a recovery writes exactly these files, whenever it runs.
        with journal_lock(root):
            files = planned(root, [row_bytes(row) for row in rows])
        if intake is not None:
            # Remember exact journal files for a retry, even after other entries advance.
            intake["journal"] = files
        attempts.write_durably(intent(root), {"before": digest(old), "after": digest(stored), "rows": rows, "files": files})
    attempts.write_durably(path, stored)
    if rows:
        recover_audit(root)


@contextlib.contextmanager
def locked(root: Path, what: str | None = None, *, lock=queue_lock, reader=read):
    """The queue, read and written under its lock: two sessions changing it at once would lose a change. For the
    queue's own read, change and write alone: nothing that lands, publishes or starts a run belongs in here. One
    command still commits inside it, `prove` (submit_project), so that an entry is in the queue only once its inputs
    are committed: a command behind it waits LOCK_WAIT at most and says who holds the lock."""
    with lock(root, what):
        recover_audit(root)
        data = reader(root)
        before = copy.deepcopy(data)
        with collecting() as events:
            yield data
            write(root, data, before=before, events=events)


class Working:
    """The queue as a `next` works on it: read under the lock, changed outside it, and saved by bringing its changes
    together with what other commands changed meanwhile (queue_merge.merged). `data` is the one dictionary the
    handover's steps change; `save` leaves it holding the queue as saved, others' changes included."""

    def __init__(self, root: Path, *, lock=queue_lock, reader=read, before_write=None, after_write=None):
        self.before_write = before_write
        self.after_write = after_write
        self.lock, self.read = lock, reader
        self.root = root
        with self.lock(root, "reading the queue"):
            recover_audit(root)
            self.base = self.read(root)
        self.data = copy.deepcopy(self.base)
        self.records = []  # command receipts delivered with this save, after the transition rows

    def reserve_domain(self, entry, run):
        """Expose the owner before a detached controller can make its first commit."""
        generation = entry.get("generation")
        bind_run(entry, "domain", run)
        transition(entry, "phase-start", "queue", "reserve domain workspace", phase="domain")
        self.save()
        self.refresh_entry(entry)
        if (entry.get("runs", {}).get("domain") != run or entry.get("state") != "domain"
                or entry.get("generation") != generation or self.data.get("hold")):
            raise Problem("domain ownership changed before launch")

    def refresh_entry(self, entry):
        """Preserve the dispatcher's entry reference across a merged queue refresh."""
        for index, saved in enumerate(self.data["entries"]):
            if saved["name"] != entry["name"]:
                continue
            if saved is not entry:
                entry.clear()
                entry.update(saved)
                self.data["entries"][index] = entry
            return
        raise Problem("queue entry disappeared before launch")

    def save(self, data: dict | None = None, *, admission: dict | None = None) -> dict:
        """Publish a proposed admission only against the queue used to select it. If another
        writer got here first, merge ordinary progress alone and let the watcher reselect."""
        data = self.data if data is None else data
        # The one caller with work that is in no file yet (a landing made, a run started): it waits for the lock
        # until it has it, saying whom it waits for, where every other command gives up after LOCK_WAIT.
        with self.lock(self.root, "saving the queue", wait=float("inf")):
            recover_audit(self.root)
            theirs = self.read(self.root)
            if admission is not None and theirs == self.base:
                merged = admission
            else:
                merged = merge_queue(self.base, data, theirs)
            if merged != theirs:
                if self.before_write:
                    self.before_write(self.root, theirs, merged)
                write(self.root, merged, before=theirs, events=_PENDING.get() or [], records=self.records)
                self.records.clear()
                if self.after_write:
                    self.after_write(self.root, theirs, merged)
            if (events := _PENDING.get()) is not None:
                events.clear()
        self.base = merged
        fresh = copy.deepcopy(merged)
        data.clear()
        data.update(fresh)
        return data


def everywhere(data: dict) -> list[dict]:
    """Every entry the queue knows, in the queue or set aside: a name or a source is taken when either list has it."""
    return [*(data.get("entries") or []), *(data.get("deadLetter") or [])]


# Only the store materializes lifecycle fields. Dead-letter is a placement with a retained
# phase so returning a blocked entry can resume the original run. nextStep is derived.

Actor = Literal["person", "watcher", "run", "queue"]
PHASES = ("generate", "setup", "domain", "review", "final")
STEPS = frozenset([*(f"{p}-{edge}" for p in PHASES for edge in ("start", "land")),
                   "brief", "notes", "checkpoint", "cleanup", "classify", "source-handoff", "reuse-handoff", "publish"])
ACTIVE = frozenset(("queued", *PHASES))
ALL_STATES = ACTIVE | {"awaiting", "removed", "done"}
OPERATORS = frozenset(("person", "watcher", "run"))
ENGINE = frozenset(("queue",))


@dataclass(frozen=True)
class Rule:
    sources: frozenset[str]
    actors: frozenset[str]


RULES = {
    "bind-run": Rule(ACTIVE | {"awaiting"}, ENGINE),
    "follow-run": Rule((ALL_STATES - {"removed"}) | {"dead-letter"}, OPERATORS),
    "phase-start": Rule(ACTIVE, ENGINE),
    "step-finished": Rule(ACTIVE | {"done"}, ENGINE),
    "reuse-setup": Rule(ACTIVE, ENGINE),
    "retry-land": Rule(ACTIVE, ENGINE),
    "restart-domain": Rule(frozenset({"domain"}), ENGINE),
    "retry-review": Rule(frozenset({"domain"}), ENGINE),
    "amend-batch-setup": Rule(ACTIVE, ENGINE),
    "revise-batch": Rule(ACTIVE, OPERATORS | ENGINE),
    "publish-handoff": Rule(ACTIVE | {"done"}, ENGINE),
    "await-round": Rule(ACTIVE, ENGINE),
    "round-release": Rule(frozenset({"awaiting"}), ENGINE),
    "round-seal": Rule(frozenset({"awaiting"}), ENGINE),
    "resume-round": Rule(frozenset({"awaiting"}), ENGINE),
    "abandon-round": Rule(frozenset({"awaiting"}), frozenset({"person", "watcher"})),
    "complete": Rule(ACTIVE, ENGINE),
    "remove": Rule(ALL_STATES | {"dead-letter"}, OPERATORS | ENGINE),
    "reopen": Rule(frozenset({"removed"}), frozenset({"person"})),
    "dead-letter": Rule(ACTIVE | {"awaiting"}, OPERATORS | ENGINE),
    "return": Rule(frozenset({"dead-letter"}), OPERATORS | ENGINE),
    "hold": Rule(frozenset({"queue"}), OPERATORS | ENGINE),
    "resume": Rule(frozenset({"queue"}), OPERATORS),
}

_PENDING = ContextVar("queue_transition_events", default=None)


def transition(entry: dict, event: str, actor: Actor, reason: str, *, phase=None, step=None, record=None, generation=None, round_id=None, plan=None, seal=None):
    """Apply a named operation to the entry or queue, and stage its audit event for the same durable write."""
    original = event_subject(entry, event) if _PENDING.get() is not None else None
    rule = RULES.get(event)
    if rule is None or actor not in rule.actors or not reason:
        raise Problem(f"invalid queue transition {event!r} by {actor!r} ({reason!r})")
    state = "queue" if event in ("hold", "resume") else "dead-letter" if entry.get("deadLetter") else entry.get("state")
    if state not in rule.sources:
        raise Problem(f"{entry.get('name', 'queue')}: cannot {event} from {state}")
    if event == "follow-run" and entry["state"] == "removed":
        raise Problem("a withdrawn entry cannot follow another run")
    if event not in ("hold", "resume", "remove") and (not isinstance(entry.get("done"), list) or not isinstance(entry.get("runs"), dict)):
        raise Problem("a queue entry requires its completed steps and runs")
    wait = entry.get("awaiting") or {}
    if event in ("round-release", "round-seal", "resume-round", "abandon-round"):
        if not round_id or round_id != wait.get("round") or not re.fullmatch("[0-9a-f]{64}", plan or "") or plan != wait.get("planSha256"):
            raise Problem("the named round or plan differs from the one the brief awaits")
        if event == "resume-round" and (not seal or seal != (wait.get("settled") or {}).get("sealSha256")):
            raise Problem("the run's return requires the exact settled receipt")
    if event == "reopen" and (entry.get("disposition") == "superseded" or generation != entry.get("generation")):
        raise Problem("a reopening requires the current, withdrawn generation")
    if event == "resume" and actor == "run" and hold_source(entry.get("hold") or {}) == "person":
        raise Problem("a run cannot end a hold set by a person")
    if event in ("bind-run", "follow-run"):
        if phase not in PHASES or not isinstance(record, str) or not record:
            raise Problem("a run binding requires its phase and run name")
        if entry["runs"].get(phase) == record:
            return
        entry["runs"][phase] = record
    elif event == "phase-start":
        if phase not in PHASES:
            raise Problem(f"unknown queue phase {phase!r}")
        if state in PHASES and PHASES.index(phase) < PHASES.index(state):
            raise Problem(f"cannot start {phase} after {state}")
        if phase == "final" and (state not in ("review", "final") or "review-start" not in entry["done"]
                                 or not entry["runs"].get("review") or "domain-land" in entry["done"]):
            raise Problem("the final pass requires an unlanded review")
        if (state in PHASES and state != phase and state + "-land" not in entry["done"]
                and (state, phase) not in (("domain", "review"), ("review", "final"))):
            raise Problem(f"cannot start {phase} before {state} lands")
        entry["state"] = phase
    elif event == "reuse-setup":
        if (not entry.get("project") or entry["runs"].get("setup") or entry["runs"].get("domain")
                or set(entry["done"]) & {"setup-start", "setup-land", "notes"}):
            raise Problem("only an unstarted project setup can reuse a handoff")
        entry["done"].extend(("setup-start", "setup-land", "notes"))
    elif event == "step-finished":
        if step not in STEPS:
            raise Problem(f"unknown completed step {step!r}")
        if step in entry["done"]:
            return
        phase_name, _, edge = step.partition("-")
        if (phase_name in PHASES
                and not (phase_name == "generate" and entry.get("recoveredGeneration"))
                and not (phase_name == "review" and (entry.get("reviewNote") or {}).get("status") in ("skipped", "waived"))):
            if edge == "land" and phase_name + "-start" not in entry["done"]:
                raise Problem(f"{step} requires its start")
            if edge == "start" and not entry["runs"].get(phase_name):
                raise Problem(f"{step} requires its recorded run")
        entry["done"].append(step)
    elif event == "restart-domain":
        if (entry["done"] != ["domain-start"] or set(entry["runs"]) != {"domain"}
                or not isinstance(generation, str) or not re.fullmatch("[a-f0-9]{12}", generation)
                or generation == entry.get("generation")):
            raise Problem("only a domain with no other steps can restart in a fresh generation")
        entry.update(state="queued", done=[], runs={}, generation=generation)
        for key in ("ranWith", "handover", "problem"):
            entry.pop(key, None)
    elif event == "retry-review":
        if ("review-start" not in entry["done"] or "domain-land" in entry["done"]
                or entry["runs"].get("review") or (entry.get("reviewNote") or {}).get("status") not in ("warning", "waived", "skipped")):
            raise Problem("only an unlanded review without a launch can be retried")
        entry["done"].remove("review-start")
    elif event == "retry-land":
        if step not in ("generate-land", "setup-land") or step not in entry["done"]:
            raise Problem(f"cannot retry incomplete landing {step!r}")
        entry["done"].remove(step)
    elif event == "revise-batch":
        prior = entry.get("wholeBrief", {})
        if (prior.get("revision") != record.get("previous") or "domain" in entry["runs"]
                or any(not c.get("landed") for c in prior.get("claims", {}).values())):
            raise Problem("the current commission has an open owner or already admitted domain")
        entry["wholeBrief"] = record["next"]
        entry["runs"], entry["done"], entry["state"] = {}, [], "queued"
    elif event == "amend-batch-setup":
        batch = entry.get("wholeBrief") or {}
        claim = batch.get("claims", {}).get("setup") or {}
        if not claim.get("landed") or claim["input"] != record["previous"] or "domain" in entry["runs"]:
            raise Problem("only a completed setup before the domain turn can receive a generation amendment")
        batch.setdefault("earlierClaims", []).append(batch["claims"].pop("setup"))
        entry["runs"].pop("setup", None)
        entry["done"] = [s for s in entry["done"] if s not in ("setup-start", "setup-land")]
        entry["state"] = "generate" if "generate" in entry["runs"] else "queued"
    elif event == "publish-handoff":
        if step not in ("source-handoff", "reuse-handoff"):
            raise Problem(f"unknown handoff {step!r}")
        if entry["done"] == ["classify", step, "publish"]:
            return
        if entry["done"] or entry["runs"]:
            raise Problem("a direct handoff cannot overwrite an existing run or completed step")
        entry["done"] = ["classify", step, "publish"]
    elif event == "await-round":
        if (not isinstance(record, dict) or not record.get("round") or not re.fullmatch("[0-9a-f]{64}", record.get("planSha256") or "")
                or not record.get("run") or record["run"] != entry["runs"].get("domain")
                or not {"domain-start", "domain-land"} <= set(entry["done"])):
            raise Problem("a round handoff requires its round")
        entry["awaiting"] = record
        entry["done"] = [s for s in entry["done"] if s not in ("domain-start", "review-start", "final-start", "domain-land")]
        entry["runs"].pop("final", None)
        entry.pop("finalNote", None)
        entry["runs"].pop("review", None)
        entry.pop("reviewNote", None)
        entry.pop("reviewHandover", None)
        entry["state"] = "awaiting"
    elif event == "round-seal":
        if (not isinstance(record, dict) or not re.fullmatch("[0-9a-f]{64}", record.get("sealSha256") or "")
                or seal and seal != record["sealSha256"]):
            raise Problem("a round seal requires a receipt")
        prior = wait.get("settled")
        if prior:
            if prior.get("sealSha256") != record["sealSha256"]:
                raise Problem("the same round already has a different seal")
            return
        entry["awaiting"]["settled"] = record
    elif event == "round-release":
        status = entry.get("rounds", {}).get(round_id)
        if not isinstance(status, dict) or status.get("planSha256") != plan:
            raise Problem("a release requires its declared round record")
        if status.get("membersOnLine"):
            return
        status["membersOnLine"] = True
    elif event in ("resume-round", "abandon-round"):
        if event == "resume-round" and not (entry.get("awaiting") or {}).get("settled"):
            raise Problem("a domain run may resume only after its round is settled")
        entry.pop("awaiting")
        entry["state"] = "domain" if event == "resume-round" else "done"
    elif event in ("complete", "remove"):
        entry["state"] = "done" if event == "complete" else "removed"
    elif event == "reopen":
        expected = next((p for p in reversed(PHASES)
                         if p + "-start" in entry["done"] and (p not in ("review", "final") or (entry.get("runs") or {}).get(p))),
                        "queued")
        if phase != expected:
            raise Problem(f"completed steps do not permit reopening into {phase!r}")
        entry["state"] = phase
    elif event == "dead-letter":
        if not isinstance(record, dict) or not record.get("blocker"):
            raise Problem("a dead letter requires a blocker")
        entry["deadLetter"] = record
    elif event == "return":
        del entry["deadLetter"]
    elif event == "hold":
        if not isinstance(record, dict) or not record.get("since") or not record.get("by"):
            raise Problem("a hold requires its time and issuer")
        prior = entry.get("hold")
        if prior:
            if not record.get("reason") or record["reason"] == prior.get("reason"):
                return
            entry["hold"] = {**prior, "reason": record["reason"]}
        else:
            entry["hold"] = {**record, "source": record.get("source") or hold_source(record)}
    elif event == "resume":
        if not entry.pop("hold", None):
            return
    if (events := _PENDING.get()) is not None:
        args = {k: v for k, v in {"phase": phase, "step": step, "generation": generation, "round_id": round_id,
                                  "plan": plan, "seal": seal}.items() if v is not None}
        if record is not None:
            if event == "dead-letter":
                args["record"] = {"blocker": {"kind": (record["blocker"].get("kind") if isinstance(record["blocker"], dict) else "recorded")}}
            elif event == "round-seal":
                args["record"] = {"sealSha256": record["sealSha256"]}
            else:
                args["record"] = copy.deepcopy(record)
        events.append({"event": event, "actor": actor, "reason": reason, "name": entry.get("name") if state != "queue" else None,
                       "input": original, "result": event_subject(entry, event), "args": args})


class QueueRecord(TypedDict, total=False):
    batchPreparation: dict
    earlySetup: dict
    assembly: dict
    assemblyLedger: dict
    deadLetter: list
    deadLetterChecked: int
    defaults: dict
    entries: list
    families: dict
    flaggedSessions: dict
    hold: dict
    kinds: dict
    landings: dict | int
    proving: dict
    sessionHistory: dict
    sessions: dict
    version: int
    watchSaid: str


class EntryFields(TypedDict, total=False):
    wholeBrief: dict
    preparation: dict
    ownedCases: list[str]
    intake: dict
    approvedBrief: dict
    durableBrief: dict
    jobObservations: list
    added: str
    agent: dict
    asIs: dict
    attention: dict
    auto: list
    beside: str
    blockedBefore: dict
    brief: str | None
    briefSha256: str
    budgetStop: dict
    caseRules: dict
    checkpoint: None | str
    cleanup: dict
    continued: list
    copy: str
    disposition: str
    earlierWork: dict
    ended: str
    family: dict
    finished: list
    generatedBy: str
    generationStop: dict | str
    generatorRun: dict
    handover: dict
    history: list
    jobCheckpoint: dict
    kind: str
    landed: dict
    landings: list
    lastRound: dict
    member: dict
    owed: dict
    ownerReadyLeg: int
    parked: dict
    phases: list
    problem: str
    profile: list
    project: str
    projectFiles: list
    pullRequests: list
    queued: str
    queuedAt: str
    ranWith: dict
    readySince: float | int | str
    reassessedBy: list
    reassessmentOf: str
    recoveredGeneration: str
    reported: dict
    resumeReady: str
    retries: int
    reviewHandover: dict
    reviewNote: dict
    finalNote: dict
    rounds: dict
    routingFile: str
    routingSha256: str
    runsWith: dict
    scopeHeld: dict
    settings: dict
    settingsBy: str
    source: str
    staged: dict
    startFailures: dict
    submission: dict
    submissionNote: str
    supersededBy: str
    texts: dict
    toolRevision: str
    unblocks: list
    view: dict
    waiting: dict
    warnings: list
    work: dict


class EntryRecord(EntryFields, total=False):
    awaiting: dict
    deadLetter: dict
    done: list
    generation: str
    name: str
    runs: dict
    state: str


SESSION_KEYS = ("lastSession", "lastSessionClient", "lastSessionKinds", "lastSessions", "lastSessionsByKind",
                "lastGenerateSession", "lastGenerateSessions")


def session_history(data: dict) -> dict:
    """Domain sessions are scoped by client, then kind. Unknown owners of old sessions remain unknown."""
    if "sessionHistory" in data:
        return data["sessionHistory"]
    domain = {}
    for client, sid in (data.get("lastSessions") or {}).items():
        domain.setdefault(client, {})["last"] = sid
    for client, kind in (data.get("lastSessionKinds") or {}).items():
        domain.setdefault(client, {})["kind"] = kind
    for kind, clients in (data.get("lastSessionsByKind") or {}).items():
        for client, sid in clients.items():
            domain.setdefault(client, {}).setdefault("byKind", {})[kind] = sid
    history = {}
    if domain:
        history["domain"] = domain
    if data.get("lastSession"):
        history["last"] = {"session": data["lastSession"], "client": data.get("lastSessionClient")}
    generate = dict(data.get("lastGenerateSessions") or {})
    if data.get("lastGenerateSession"):
        generate["pull-requests"] = data["lastGenerateSession"]
    if generate:
        history["generate"] = {kind: {"legacy": sid} for kind, sid in generate.items()}
    return history


def legacy_sessions(data: dict) -> dict:
    """The stable CLI view of the session history for older callers."""
    history = session_history(data)
    last, domain = history.get("last", {}), history.get("domain", {})
    out = {}
    if last.get("session"):
        out["lastSession"] = last["session"]
        if last.get("client"):
            out["lastSessionClient"] = last["client"]
    for client, row in domain.items():
        if "last" in row:
            out.setdefault("lastSessions", {})[client] = row["last"]
        if "kind" in row:
            out.setdefault("lastSessionKinds", {})[client] = row["kind"]
        for kind, sid in row.get("byKind", {}).items():
            out.setdefault("lastSessionsByKind", {}).setdefault(kind, {})[client] = sid
    for kind, row in history.get("generate", {}).items():
        sid = row.get("last", row.get("legacy"))
        if kind == "pull-requests":
            out["lastGenerateSession"] = sid
        else:
            out.setdefault("lastGenerateSessions", {})[kind] = sid
    return out


def storage_record(data):
    """Keep v1 readers in private workspaces able to identify the review owner.

    The final controller is part of the same private review on disk. Older workspaces
    reject unknown states, runs, completed steps and top-level entry fields on every
    commit. Preserve those four pieces together under the extensible review record.
    """
    def pack(entry):
        if ("final" not in entry["runs"] and "finalNote" not in entry
                and entry.get("state") != "final" and "final-start" not in entry["done"]):
            return entry
        row = dict(entry, runs=dict(entry["runs"]), done=list(entry["done"]))
        detail = {}
        if "finalNote" in row:
            detail["note"] = row.pop("finalNote")
        if "final" in row["runs"]:
            detail["run"] = row["runs"].pop("final")
        if row["state"] == "final":
            row["state"] = "review"
            detail["active"] = True
        if "final-start" in row["done"]:
            detail["startIndex"] = row["done"].index("final-start")
            row["done"].remove("final-start")
        row["reviewNote"] = {**(row.get("reviewNote") or {}), "finalPass": detail}
        return row

    return {**data, **{k: [pack(e) for e in data[k]] for k in ENTRY_LISTS if k in data}}


def expand_reviews(data):
    """Expand the review extension in a freshly parsed queue, also used by lightweight readers."""
    for key in ENTRY_LISTS:
        if not isinstance(data.get(key), list):
            continue
        for entry in data[key]:
            review = entry.get("reviewNote") if isinstance(entry, dict) else None
            if not isinstance(review, dict) or "finalPass" not in review:
                continue
            detail = review.pop("finalPass")
            runs, done = entry.get("runs"), entry.get("done")
            if (not isinstance(detail, dict) or not isinstance(runs, dict) or not isinstance(done, list)
                    or "finalNote" in entry or "final" in runs or "final-start" in done
                    or detail.get("active") and entry.get("state") != "review"):
                raise ValueError("invalid or duplicated final review")
            if not review:
                del entry["reviewNote"]
            if "note" in detail:
                entry["finalNote"] = detail["note"]
            if "run" in detail:
                runs["final"] = detail["run"]
            if detail.get("active"):
                entry["state"] = "final"
            if "startIndex" in detail:
                index = detail["startIndex"]
                if type(index) is not int or not 0 <= index <= len(done) or "final" not in runs:
                    raise ValueError("invalid final review step")
                done.insert(index, "final-start")
    return data


def migrate(data: dict) -> dict:
    version = data.get("version", 0)
    if type(version) is not int or version not in (0, 1):
        raise Problem(f"unsupported queue version {version!r}")
    if version == 0:
        if "sessionHistory" in data and any(k in data for k in SESSION_KEYS):
            raise Problem("ambiguous legacy and versioned session history")
        for key in ("entries", "deadLetter"):
            if key in data and not isinstance(data[key], list):
                raise Problem(f"queue.{key} must be a list")
        for key in ("lastSessions", "lastSessionKinds", "lastSessionsByKind", "lastGenerateSessions"):
            if data.get(key) is not None and not isinstance(data[key], dict):
                raise Problem(f"queue.{key} must map session keys to records")
        if any(not isinstance(clients, dict) for clients in (data.get("lastSessionsByKind") or {}).values()):
            raise Problem("queue.lastSessionsByKind must map each kind to its clients")
        history = session_history(data)
        for k in SESSION_KEYS:
            data.pop(k, None)
        if history:
            data["sessionHistory"] = history
        if hold := data.get("hold"):
            if not isinstance(hold, dict):
                raise Problem("queue.hold must be an object")
            hold.setdefault("source", hold_source(hold))
            hold.setdefault("reason", None)
        for entry in [*data.get("entries", []), *data.get("deadLetter", [])]:
            if isinstance(entry, dict):
                entry.setdefault("done", [])
                entry.setdefault("runs", {})
        data["version"] = 1
    try:
        return expand_reviews(data)
    except ValueError as exc:
        raise Problem(str(exc)) from exc


def hold_source(hold: dict) -> str:
    if str(hold.get("by", "")).startswith("a person"):
        return "person"
    if hold.get("source"):
        return hold["source"]
    if hold.get("reason") == "holdAfter" or "(holdAfter=yes)" in str(hold.get("by")):
        return "holdAfter"
    return "operator"


def remember_domain(data: dict, client: str, sid: str, kind: str | None = None, *, forget_kinds=False, specific=False):
    if not sid:
        return
    history = data.setdefault("sessionHistory", session_history(data))
    row = history.setdefault("domain", {}).setdefault(client, {})
    if not specific:
        history["last"] = {"session": sid, "client": client}
        row["last"] = sid
    if kind:
        row.setdefault("byKind", {})[kind] = sid
        if not specific:
            row["kind"] = kind
    if forget_kinds:
        row["kind"] = None
        row.pop("byKind", None)


def generation_session(data, settings):
    requested = settings["generateSession"]
    if requested != "previous":
        return None if requested == "new" else requested
    row = session_history(data).get("generate", {}).get(settings.get("generateKind", "pull-requests"), {})
    return row.get("clients", {}).get(settings.get("generateClient", "codex"), row.get("legacy"))


def remember_generation(data, settings, session):
    kind = settings.get("generateKind", "pull-requests")
    if not session and kind != "pull-requests":
        return
    row = data.setdefault("sessionHistory", session_history(data)).setdefault("generate", {}).setdefault(kind, {})
    row.pop("legacy", None)
    row["last"] = session
    row.setdefault("clients", {})[settings.get("generateClient", "codex")] = session


def review_session(data, settings):
    requested = settings["reviewSession"]
    if requested != "previous":
        return None if requested == "new" else requested
    row = session_history(data).get("review", {}).get(settings.get("reviewClient", run_record.REVIEW_CLIENT), {})
    return row.get("last")


def remember_review(data, settings, session):
    if not session:
        return
    row = data.setdefault("sessionHistory", session_history(data)).setdefault("review", {}).setdefault(
        settings.get("reviewClient", run_record.REVIEW_CLIENT), {}
    )
    row["last"] = session


def last_kind_of(data: dict, client: str) -> str | None:
    row = session_history(data).get("domain", {}).get(client, {})
    if "kind" in row:
        return row["kind"]
    # Old queues tracked the client alone. Only ordinary briefs can supply its kind.
    for entry in reversed(data.get("entries", [])):
        if not entry.get("project") and "domain-start" in entry.get("done", []):
            settings = effective(data, entry)
            if settings["client"] == client:
                return settings["kind"]
    return None


def previous_domain(data: dict, client: str, kind: str | None = None):
    history = session_history(data)
    domain = history.get("domain") or {}
    row = domain.get(client) or {}
    if kind:
        if kind in row.get("byKind", {}):
            return row["byKind"][kind]
        if last_kind_of(data, client) not in (None, kind):
            return None
    if "last" in row:
        return row["last"]
    last = history.get("last") or {}
    if last.get("session") and not any("last" in r for r in domain.values()) and not last.get("client"):
        raise Problem(f"the queue's last session {last['session']} was recorded without its client, so `previous` "
                      f"cannot tell whether a {client} run may continue it: give the brief `session=new` or a session "
                      f"id, or record it with `defaults --last-session ID --last-session-client CLIENT`")
    return None


_SCHEMA = None


def schema():
    global _SCHEMA
    if _SCHEMA is None:
        _SCHEMA = json.loads(Path(__file__).with_name("queue.schema.json").read_bytes())
    return _SCHEMA


def check_record(value, spec, where):
    types = {dict: "object", list: "array", str: "string", int: "integer", float: "number", bool: "boolean", type(None): "null"}
    kind = types.get(type(value))
    choices = spec.get("type", [])
    choices = [choices] if isinstance(choices, str) else choices
    if choices and kind not in choices and not (kind == "integer" and "number" in choices):
        raise Problem(f"{where}: expected {' or '.join(choices)}, got {kind}")
    if ("const" in spec and value != spec["const"]) or ("enum" in spec and value not in spec["enum"]):
        raise Problem(f"{where}: unsupported value")
    if isinstance(value, dict) and "properties" in spec:
        missing = set(spec.get("required", ())) - value.keys()
        unknown = value.keys() - spec["properties"].keys() if spec.get("additionalProperties") is False else set()
        if missing or unknown:
            raise Problem(f"{where}: missing keys {sorted(missing)}, unknown keys {sorted(unknown)}")
        for key, item in value.items():
            if key in spec["properties"]:
                check_record(item, spec["properties"][key], where + "." + key)
    if isinstance(value, dict) and isinstance(spec.get("additionalProperties"), dict):
        for key, item in value.items():
            if key not in spec.get("properties", {}):
                check_record(item, spec["additionalProperties"], where + "." + key)
    if isinstance(value, list) and "items" in spec:
        items = spec["items"]
        if items.get("$ref") == "#/$defs/entry":
            items = schema()["$defs"]["entry"]
        for index, item in enumerate(value):
            check_record(item, items, f"{where}[{index}]")
        if spec.get("uniqueItems") and len(set(value)) != len(value):
            raise Problem(f"{where}: duplicate completed step")


def validate(data: QueueRecord) -> None:
    check_record(data, schema(), "queue")
    if policy := data.get("earlySetup"):
        if min(policy.get("maxEarlySetups", 1), policy.get("maxPreparedAhead", 2)) < 1:
            raise Problem("early setup limits must be positive")
    owners = set()
    active = set()
    for placement in ("entries", "deadLetter"):
        for entry in data.get(placement, []):
            name = entry["name"]
            if not name or name in active:
                raise Problem(f"queue.{placement}: missing or duplicate entry name {name!r}")
            active.add(name)
            if p := entry.get("preparation"):
                if (not re.fullmatch("[a-f0-9]{32}", p["generation"]) or not re.fullmatch("[a-f0-9]{64}", p["input"])
                        or p["run"] in owners or p["workspace"] != "early-setup-" + p["generation"]
                        or not run_record.NAME.fullmatch(p["run"])):
                    raise Problem(f"{name}: invalid or duplicate early setup reservation")
                owners.add(p["run"])
            if (placement == "deadLetter") != bool(entry.get("deadLetter")):
                raise Problem(f"{name}: dead-letter placement and blocker disagree")
            if entry["state"] == "awaiting" and not (entry.get("awaiting") or {}).get("round"):
                raise Problem(f"{name}: awaiting requires its round")
            if set(entry["done"]) - STEPS:
                raise Problem(f"{name}: unrecognized completed step")
            for phase in PHASES:
                if phase + "-land" in entry["done"] and phase + "-start" not in entry["done"]:
                    raise Problem(f"{name}: {phase}-land lacks its start")


ENTRY_LISTS = ("entries", "deadLetter")


def _key(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _plain_list(value) -> bool:
    return isinstance(value, list)


def _merge(base, mine, theirs):
    if mine == theirs or theirs == base:
        return mine
    if mine == base:
        return theirs
    if isinstance(mine, dict) and isinstance(theirs, dict):
        was = base if isinstance(base, dict) else {}
        out = {}
        for key in dict.fromkeys([*theirs, *mine]):
            if key in mine and key in theirs:
                out[key] = _merge(was.get(key), mine[key], theirs[key])
            elif key in mine:   # theirs has no such key: it took it away, unless it is new or the handover changed it
                if key not in was or mine[key] != was[key]:
                    out[key] = mine[key]
            elif key not in was or theirs[key] != was[key]:
                out[key] = theirs[key]
        return out
    if _plain_list(mine) and _plain_list(theirs):
        was = {_key(v) for v in base} if isinstance(base, list) else set()
        gone = (was - {_key(v) for v in theirs}) | (was - {_key(v) for v in mine})
        out, seen = [], set()
        for value in [*mine, *theirs]:
            k = _key(value)
            if k not in seen and k not in gone:
                seen.add(k)
                out.append(value)
        return out
    return mine


def _named(doc: dict) -> dict:
    return {e["name"]: (key, e) for key in ENTRY_LISTS for e in doc.get(key) or []}


def _woven(backbone: list[str], other: list[str]) -> list[str]:
    """BACKBONE with each name only OTHER has put right after the name it followed there (or first)."""
    out = list(backbone)
    for i, name in enumerate(other):
        if name in out:
            continue
        before = next((n for n in reversed(other[:i]) if n in out), None)
        out.insert(out.index(before) + 1 if before is not None else 0, name)
    return out


def merge_queue(base: dict, mine: dict, theirs: dict) -> dict:
    """The queue with what both sides changed since BASE. It changes none of its arguments."""
    if theirs == base:
        return copy.deepcopy(mine)
    if mine == base:
        return copy.deepcopy(theirs)
    rest = lambda doc: {k: v for k, v in doc.items() if k not in ENTRY_LISTS}
    out = copy.deepcopy(_merge(rest(base), rest(mine), rest(theirs)))
    # A concurrent hold or release is the operator's current decision.
    if theirs.get("hold") != base.get("hold") and mine.get("hold") != theirs.get("hold"):
        if "hold" in theirs:
            out["hold"] = copy.deepcopy(theirs["hold"])
        else:
            out.pop("hold", None)
    was, ours, others = _named(base), _named(mine), _named(theirs)
    entries, where = {}, {}
    for name in dict.fromkeys([*others, *ours]):
        b, m, t = was.get(name), ours.get(name), others.get(name)
        if m and t:
            entry = copy.deepcopy(_merge(b[1] if b else None, m[1], t[1]))
            removed_there = t[1].get("state") == "removed" and (not b or b[1].get("state") != "removed")
            if removed_there and entry.get("state") != "removed":
                transition(entry, "remove", "queue", "concurrent withdrawal")
                for key in ("disposition",):
                    if key in t[1]:
                        entry[key] = t[1][key]
            where[name] = m[0] if (b is None or m[0] != b[0]) else t[0]
            # A hold the other side set since the base (a person's `hold NAME`) stands whatever this side did with
            # the entry meanwhile: it is in the dead-letter list, with the mark that carries the hold.
            mark = lambda row: (row[1].get("deadLetter") or {}) if row else {}
            if mark(t).get("hold") and mark(t).get("hold") != mark(b).get("hold"):
                where[name] = "deadLetter"
                entry["deadLetter"] = copy.deepcopy({**mark(t), **{k: v for k, v in (entry.get("deadLetter") or {}).items() if k != "hold"},
                                                     "hold": mark(t)["hold"]})
        else:
            entry = copy.deepcopy((m or t)[1])
            where[name] = (m or t)[0]
        if entry.get("state") == "removed":
            where[name] = "entries"  # a removed entry is among the entries, where `reopen` looks for it
        if where[name] == "entries":
            entry.pop("deadLetter", None)  # the mark is the list's: an entry that is in the queue has none
        entries[name] = entry
    for key in ENTRY_LISTS:
        here = lambda doc: [e["name"] for e in doc.get(key) or [] if where.get(e["name"]) == key]
        base_order, my_order, their_order = here(base), here(mine), here(theirs)
        common = [n for n in base_order if n in their_order]
        reordered_there = [n for n in their_order if n in common] != common
        order = _woven(their_order, my_order) if reordered_there else _woven(my_order, their_order)
        if order or key in mine or key in theirs:
            out[key] = [entries[name] for name in order]
    return out


# The queue's log. Until 2026-12-07 it was one file, JOURNAL, with a JSON line appended for each change. Two sessions
# that appended at once (from two working copies, or two jj operations in one) met as a conflict, which jj, having no
# merge drivers, left for a person: on 2026-12-07 at 22:14Z a round's staging and a watcher's `set` did. That file is
# history now, read first and never written again. Each later line is a file of its own,
# JOURNAL_DIR/DAY/STAMP-DIGEST.json, holding that line alone, so two appends add two different files and every merge
# of them is clean. The log is the frozen file, then the folder's files in the order of their names: the day, the time
# to the microsecond (each name after every one the folder has when it is written), then the line's digest. Every
# reader takes it from here (journal_bytes, journal_rows, journal_bytes_at), and only this module writes it.
JOURNAL = "llm-dlc/loops/queue.jsonl"
JOURNAL_DIR = "llm-dlc/loops/queue-journal"
JOURNAL_NAME = re.compile(r"(\d{4}-\d{2}-\d{2})/(\d{8}T\d{6})\.(\d{6})Z-([0-9a-f]{12})\.json")


@contextlib.contextmanager
def collecting():
    events = []
    token = _PENDING.set(events)
    try:
        yield events
    finally:
        _PENDING.reset(token)


def digest(doc):
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def intent(root):
    return (root / QUEUE).with_suffix(".transition-intent.json")


def event_subject(entry, event):
    if event in ("hold", "resume"):
        return {"hold": copy.deepcopy(entry["hold"])} if entry.get("hold") else {}
    row = {k: copy.deepcopy(entry[k]) for k in ("name", "state", "done", "runs", "generation") if k in entry}
    if event in ("step-finished", "retry-review") and entry.get("reviewNote"):
        row["reviewNote"] = {"status": entry["reviewNote"].get("status")}
    if entry.get("disposition") == "superseded":
        row["disposition"] = "superseded"
    if event == "await-round" and isinstance(entry.get("rounds"), dict):
        # What the awaited round's plan was before the handoff, which the result names: without it the record of
        # the transition could not be replayed (until 2026-12-07 it was left out, and queue_history flagged the first
        # live await-round as differing from its rule).
        row["rounds"] = {k: {f: r[f] for f in ("planSha256", "membersOnLine") if f in r}
                         for k, r in entry["rounds"].items() if isinstance(r, dict)}
    if event in ("revise-batch", "amend-batch-setup") and isinstance(entry.get("wholeBrief"), dict):
        row["wholeBrief"] = copy.deepcopy(entry["wholeBrief"])
    if wait := entry.get("awaiting"):
        r = (entry.get("rounds") or {}).get(wait["round"]) or {}
        row["rounds"] = {wait["round"]: {k: r[k] for k in ("planSha256", "membersOnLine") if k in r}}
        row["awaiting"] = {k: wait[k] for k in ("round", "planSha256", "phase", "run", "since") if k in wait}
        if wait.get("settled"):
            row["awaiting"]["settled"] = {"sealSha256": wait["settled"].get("sealSha256")}
    if entry.get("deadLetter"):
        blocker = entry["deadLetter"]["blocker"]
        row["deadLetter"] = {"blocker": {"kind": blocker.get("kind") if isinstance(blocker, dict) else "recorded"}}
    return row


def audit_id():
    return uuid.uuid4().hex


def audit_time():
    return datetime.now(timezone.utc).isoformat()


def audit_view(doc):
    view = {None: copy.deepcopy(doc.get("hold"))}
    for place in ("entries", "deadLetter"):
        for e in doc.get(place, []):
            row = {k: copy.deepcopy(e[k]) for k in ("state", "done", "runs", "generation") if k in e}
            row["placement"] = place
            if waiting := e.get("awaiting"):
                row["awaiting"] = {k: waiting[k] for k in ("round", "planSha256", "phase", "run") if k in waiting}
                if waiting.get("settled"):
                    row["awaiting"]["sealSha256"] = waiting["settled"].get("sealSha256")
                if (e.get("rounds", {}).get(waiting["round"]) or {}).get("membersOnLine"):
                    row["awaiting"]["membersOnLine"] = True
            view[e["name"]] = row
    return view


def audit_rows(before, after, events):
    """Describe the saved before/after, including concurrent changes; never publish an uncommitted transition."""
    left, right = audit_view(before), audit_view(after)
    stamp = audit_time()
    tx = audit_id()
    rows = []
    # The historical journal is public. Keep only role, counters, timestamps
    # and identifiers, never the private request, settings or agent messages.
    if before.get("earlySetup") != after.get("earlySetup"):
        rows.append(dict(action="preparation-policy", time=stamp, by=who(), policy=after.get("earlySetup")))
    prior = {e["name"]: e.get("preparation") for e in everywhere(before)}
    for e in everywhere(after):
        if not (p := e.get("preparation")) or prior.get(e["name"]) == p:
            continue
        rows.append(dict(action="preparation", time=stamp, by=who(), name=e["name"],
                         run=p["run"], state=p["state"], generation=p["generation"],
                         **{k: p[k] for k in ("started", "foregroundAt", "readyAt", "consumedAt",
                                             "invalidatedAt", "cancelledAt", "blockedAt") if k in p}))
    # Archive metadata changes neither the phase nor its placement. Journal the decision
    # through the same durable intent as the snapshot, including on a multi-entry change.
    archived = {e["name"]: e["deadLetter"].get("archive") for e in before.get("deadLetter", [])}
    for entry in after.get("deadLetter", []):
        mark = entry["deadLetter"]
        decision = mark.get("archive")
        if decision and decision != archived.get(entry["name"]):
            rows.append({"action": "archive-dead-letter", "name": entry["name"], "time": decision["at"],
                         "by": decision["by"], "reason": decision["reason"], "outcome": decision["outcome"],
                         "blockedAt": mark.get("commit"), "since": mark["since"], "generation": entry.get("generation")})
    for name in dict.fromkeys([*left, *right]):
        a, b = left.get(name), right.get(name)
        if a == b:
            continue
        causes = [{k: v for k, v in op.items() if k != "name"} for op in events if op["name"] == name]
        if name is not None and a and b and a.get("state") == b.get("state") == "removed":
            for op in causes:
                if op["event"] == "dead-letter" and b["placement"] == "entries":
                    op["supersededBy"] = "concurrent withdrawal"
        rows.append({"action": "transition", "time": stamp, "name": name, "id": f"{tx}/{len(rows)}",
                     "before": a, "after": b, "operations": causes})
    return rows


def journal_files(root: Path) -> list[Path]:
    """The folder's lines, in the log's order (the frozen file comes before them all)."""
    folder = root / JOURNAL_DIR
    if not folder.is_dir():
        return []
    return [path for day in sorted(p for p in folder.iterdir() if p.is_dir()) for path in sorted(day.iterdir())
            if path.is_file() and JOURNAL_NAME.fullmatch(f"{day.name}/{path.name}")]


def _joined(frozen: bytes | None, lines: list[bytes]) -> bytes:
    frozen = frozen or b""
    if frozen and not frozen.endswith(b"\n"):
        frozen += b"\n"
    return frozen + b"".join(line if line.endswith(b"\n") else line + b"\n" for line in lines)


def journal_bytes(root: Path) -> bytes:
    """The whole log in this checkout: the frozen file, then the folder."""
    try:
        frozen = (root / JOURNAL).read_bytes()
    except FileNotFoundError:
        frozen = b""
    return _joined(frozen, [path.read_bytes() for path in journal_files(root)])


def journal_lines(root: Path) -> list[str]:
    return [line for line in journal_bytes(root).decode(errors="replace").splitlines() if line.strip()]


def parsed_rows(lines) -> list[dict]:
    """The log's records: a line that is not a JSON object is passed over, as every reader of it always has."""
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def journal_rows(root: Path) -> list[dict]:
    return parsed_rows(journal_lines(root))


def journal_bytes_at(root: Path, revision: str) -> bytes | None:
    """The log as REVISION holds it, read without a snapshot; None when it holds neither part. `jj file show` gives a
    folder's files in the order of their paths, which is the log's."""
    def shown(pattern):
        r = subprocess.run(["jj", "--ignore-working-copy", "file", "show", "-r", revision, "--", pattern], cwd=root,
                           capture_output=True)
        return r.stdout if r.returncode == 0 and r.stdout else None
    frozen, folder = shown("root-file:" + json.dumps(JOURNAL)), shown("root:" + json.dumps(JOURNAL_DIR))
    if frozen is None and folder is None:
        return None
    return _joined(frozen, folder.splitlines(keepends=True) if folder else [])


def row_bytes(row: dict) -> bytes:
    return (json.dumps(row, ensure_ascii=False) + "\n").encode()


@contextlib.contextmanager
def journal_lock(root: Path):
    """Held while a line's name is chosen and its file written: names follow one another in this checkout."""
    path = (root / QUEUE).with_name("queue.journal.lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        yield


def journal_name(micros: int, raw: bytes) -> str:
    at = datetime.fromtimestamp(micros // 1_000_000, timezone.utc)
    return (f"{JOURNAL_DIR}/{at:%Y-%m-%d}/{at:%Y%m%dT%H%M%S}.{micros % 1_000_000:06d}Z-"
            f"{hashlib.sha256(raw).hexdigest()[:12]}.json")


def _newest(root: Path) -> int:
    """The time of the folder's last line, in microseconds; 0 when it has none. Only the last day that has a line is
    listed, not the whole log."""
    folder = root / JOURNAL_DIR
    days = sorted((p for p in folder.iterdir() if p.is_dir()), reverse=True) if folder.is_dir() else []
    for day in days:
        names = [m for p in day.iterdir() if p.is_file() and (m := JOURNAL_NAME.fullmatch(f"{day.name}/{p.name}"))]
        if names:
            m = max(names, key=lambda m: m[0])
            at = datetime.strptime(m[2], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
            return int(at.timestamp()) * 1_000_000 + int(m[3])
    return 0


def planned(root: Path, raws: list[bytes]) -> list[str]:
    """The names these lines take, in order, each after every line the folder has. Call with journal_lock held."""
    last, names = _newest(root), []
    for raw in raws:
        last = max(time.time_ns() // 1000, last + 1)
        names.append(journal_name(last, raw))
    return names


def _put(root: Path, name: str, raw: bytes) -> None:
    """One line's file, whole or not at all: written beside the queue's state (ignored by Git) and moved into place,
    so that no snapshot ever sees a part of it."""
    target = root / name
    if target.is_file() and target.read_bytes() == raw:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = (root / QUEUE).with_name(f".journal.{os.getpid()}.{uuid.uuid4().hex}.partial")
    partial.parent.mkdir(parents=True, exist_ok=True)
    with partial.open("wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(partial, target)
    with contextlib.suppress(OSError):
        fd = os.open(target.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def append_command(root, record):
    raw = (json.dumps(record) + "\n").encode()
    with journal_lock(root):
        [name] = planned(root, [raw])
        _put(root, name, raw)


def recover_audit(root):
    """Replay a committed intent once, or discard one whose state write never happened, with the queue lock held."""
    prepared = intent(root)
    if not prepared.is_file():
        return
    plan = json.loads(prepared.read_bytes())
    path = root / QUEUE
    current = digest(json.loads(path.read_bytes()) if path.exists() else {})
    if current == plan["after"]:
        raws = [row_bytes(row) for row in plan["rows"]]
        with journal_lock(root):
            if "files" in plan:
                named = list(zip(plan["files"], raws))
            else:
                # An intent written before the log was a folder: its rows the log does not have yet go into the
                # folder, after everything in it.
                have = {row.get("id") for row in journal_rows(root)}
                missing = [raw for row, raw in zip(plan["rows"], raws) if row["id"] not in have]
                named = list(zip(planned(root, missing), missing))
            for name, raw in named:
                _put(root, name, raw)
    elif current != plan["before"]:
        raise Problem("queue transition intent matches neither durable state; retain both for recovery")
    prepared.unlink()


def next_step(entry: EntryRecord, steps) -> str | None:
    return next((step for step in steps if step not in entry["done"]), None)

# Changes to the durable form are also an acceptance contract for the pinned replay harness.
QUEUE_FORMAT = 1

def new_entry(name: str) -> EntryRecord:
    return {"name": name, "state": "queued", "done": [], "runs": {}}


def bind_run(entry: EntryRecord, phase: str, run: str):
    transition(entry, "bind-run", "queue", "bind controller record", phase=phase, record=run)

def update_entry(entry: EntryRecord, **changes: Unpack[EntryFields]):
    """Update typed entry metadata. Lifecycle fields require an event."""
    unknown = changes.keys() - EntryFields.__annotations__.keys()
    if unknown:
        raise Problem(f"unsupported entry metadata: {sorted(unknown)}")
    entry.update(changes)


def assign_generation(entry: EntryRecord, generation: str):
    entry["generation"] = generation


def run_settings(entry: EntryRecord, phase: str, settings: dict):
    entry.setdefault("ranWith", {})[phase] = settings


def settings_of(entry: EntryRecord) -> dict:
    return entry.setdefault("settings", {})


def rounds_of(entry: EntryRecord) -> dict:
    return entry.setdefault("rounds", {})


def history_of(entry: EntryRecord) -> list:
    return entry.setdefault("history", [])


def assembly_ledger(data: QueueRecord) -> dict:
    return data.setdefault("assemblyLedger", {})


def proving_sessions(data: QueueRecord) -> dict:
    return data.setdefault("proving", {})


def set_preparation_policy(data: QueueRecord, policy: dict):
    data["earlySetup"] = policy


def set_queue_fields(data: QueueRecord, *, assembly: dict | None = None, landings: dict | int | None = None,
                     deadLetterChecked: int | None = None, watchSaid: str | None = None, batchPreparation: dict | None = None):
    if batchPreparation is not None:
        data["batchPreparation"] = batchPreparation
    for key, value in (("assembly", assembly), ("landings", landings), ("deadLetterChecked", deadLetterChecked), ("watchSaid", watchSaid)):
        if value is not None:
            data[key] = value

def round_hold(entry: EntryRecord, reason: str | None):
    if reason:
        entry["awaiting"]["held"] = reason
    else:
        entry["awaiting"].pop("held", None)


def round_progress(entry: EntryRecord, progress: dict, *, changed_at: str | None):
    entry["awaiting"]["progress"] = progress
    if changed_at is not None:
        entry["awaiting"]["lastProgress"] = changed_at


def round_problem(entry: EntryRecord, step: str, text: str | None) -> bool:
    waits = entry["awaiting"]
    known = waits.setdefault("problems", {})
    changed = text is not None and known.get(step) != text
    if text is None:
        known.pop(step, None)
    else:
        known[step] = text
    if not known:
        waits.pop("problems")
    return changed

def discard_field(entry: EntryRecord, field: str, *default):
    if field not in EntryFields.__annotations__:
        raise Problem(f"cannot discard protected or unknown entry field {field!r}")
    return entry.pop(field, *default)


def phase_log(entry: EntryRecord, field: Literal["continued", "landings", "phases", "reassessedBy"]) -> list:
    if field not in ("continued", "landings", "phases", "reassessedBy"):
        raise Problem(f"unknown phase log {field!r}")
    return entry.setdefault(field, [])


def remember_landing(entry: EntryRecord, run: str, commit: str | None):
    entry.setdefault("landed", {})[run] = commit


def member_setting(entry: EntryRecord, phase: str, field: str, value, source: str):
    member = entry["member"]
    member["settings"].setdefault(phase, {})[field] = value
    member.setdefault("settingsFrom", {}).setdefault(phase, {})[field] = source


@contextlib.contextmanager
def preserve_session_history(data: QueueRecord):
    """A project phase may start its own session without becoming a brief's previous session."""
    keys = (*SESSION_KEYS, "sessionHistory")
    previous = {key: copy.deepcopy(data[key]) for key in keys if key in data}
    try:
        yield
    finally:
        for key in keys:
            if key in previous:
                data[key] = previous[key]
            else:
                data.pop(key, None)


def family_state(data: QueueRecord) -> dict:
    families = data.setdefault("families", {})
    families.setdefault("epoch", 0)
    return families


def flag_session(data: QueueRecord, session: str | None, *, entry: str, why: str, at: str) -> None:
    """A provider's filter stopped SESSION while it worked on ENTRY. It is never continued or copied again."""
    if session:
        data.setdefault("flaggedSessions", {}).setdefault(session, {"entry": entry, "at": at, "why": why})


def flag_of(data: QueueRecord, session: str | None) -> dict | None:
    """Why SESSION is flagged ({"entry", "at", "why"}), or None."""
    if not session:
        return None
    if session in (data.get("flaggedSessions") or {}):
        return dict(data["flaggedSessions"][session])
    for rec in (data.get("proving") or {}).values():
        for flag in rec.get("flags") or []:
            if flag.get("session") == session:
                return {k: flag.get(k) for k in ("entry", "at", "why")}
    # An entry held by policy before the queue kept the list (2026-12-06): the session its stopped run worked in.
    worked = {row.get("run") for row in ((data.get("sessions") or {}).get(session) or {}).get("worked") or []}
    for entry in everywhere(data) if worked else ():
        mark = entry.get("deadLetter") or {}
        blocker = mark.get("blocker") or {}
        stopped = blocker.get("run") or (entry.get("runs") or {}).get(blocker.get("stage"))
        if blocker.get("kind") == "policy" and stopped in worked:
            return {"entry": entry["name"], "at": mark.get("since"), "why": blocker.get("why")}
    return None


def set_aside(data: QueueRecord, entry: EntryRecord, index: int):
    del data["entries"][index]
    data.setdefault("deadLetter", []).append(entry)


def take_back(data: QueueRecord, entry: EntryRecord):
    data["deadLetter"] = [other for other in data.get("deadLetter", []) if other is not entry]


def forget_blocker_check(data: QueueRecord):
    data.pop("deadLetterChecked", None)

class BlockerUpdate(TypedDict, total=False):
    archive: dict
    hold: dict | None
    blocker: dict
    checked: int | None


def update_blocker(entry: EntryRecord, **changes: Unpack[BlockerUpdate]):
    entry["deadLetter"].update(changes)


def staged_mode(entry: EntryRecord, mode: str):
    entry["staged"]["proofMode"] = mode


def release_generator(entry: EntryRecord, release):
    entry["generatorRun"]["released"] = release


def remove_entry(data: QueueRecord, entry: EntryRecord):
    data["entries"].remove(entry)


def enqueue(data: QueueRecord, entry: EntryRecord):
    data["entries"].append(entry)


def queue_defaults(data: QueueRecord) -> dict:
    return data["defaults"]


def worked_sessions(data: QueueRecord) -> dict:
    return data.setdefault("sessions", {})


def mark_ready(entry: EntryRecord, at: str | float):
    entry.setdefault("readySince", at)
