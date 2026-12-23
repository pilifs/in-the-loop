"""Canonical local line, immutable requests and a recoverable journal in private Git refs."""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import uuid

import git_objects
from writer_ledger import Ledger, encoded

PREFIX = "refs/itl/writer/v1/"
LINE, JOURNAL, BASE = (PREFIX + name for name in ("line", "journal", "base"))
CONTROL = PREFIX + "control"
FORMAT = "itl-commit-writer/v1"
EFFECTS = ("private-transfer", "projections", "notify")
STEP = "step.json"
SETTLED = {"finished": "finished a step that was cut off halfway", "dropped": "cleared a step that was cut off before it changed anything"}
LEFT_OVER = 10.0  # grace period for a lock left by an interrupted step
# Recovery uses these names as paths under the common Git directory as well as in update-ref's input.
WRITER_REF = re.escape(PREFIX) + r"[a-z0-9_-]+(?:/[a-z0-9_-]+)*"
OID = r"(?:[0-9a-f]{40}|[0-9a-f]{64})"
CHANGE = re.compile(rf"(?:(?:create|verify) {WRITER_REF}|update {WRITER_REF} {OID}) {OID}")


class WriterError(ValueError):
    pass


def git_error(command, result):
    said = result.stderr.decode(errors="replace").strip()[:400] or f"exit status {result.returncode}"
    return WriterError(f"git {command} failed: {said}")


def saved_changes(step):
    """Validate the entire instruction list before touching even the first lock file."""
    try:
        lines = json.loads(step.read_bytes())["lines"]
        if not isinstance(lines, list) or not lines or not all(isinstance(s, str) and CHANGE.fullmatch(s) for s in lines):
            raise ValueError
        changes = [line.split() for line in lines]
        ids = [oid for change in changes for oid in change[2:]]
        if (len({c[1] for c in changes}) != len(changes) or len({len(oid) for oid in ids}) != 1
                or any(not oid.strip("0") for oid in ids)):  # a null new ID would delete a ref
            raise ValueError
        return lines, changes
    except (KeyError, TypeError, ValueError) as exc:
        raise WriterError(f"invalid writer step in {step}") from exc


def key(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def full_sha(value):
    if not isinstance(value, str) or not re.fullmatch(OID, value):
        raise WriterError("the writer requires a full immutable Git object ID")
    return value


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}", value):
        raise WriterError("invalid logical identifier")
    return value


def review_aliases(submission, evidence):
    """Each case keeps its own durable lookup into a single admitted descriptor."""
    reviews = evidence.get("preparedReviews")
    if not submission.startswith("review-batch/") and reviews is None:
        return {}
    if (not isinstance(reviews, dict) or len(reviews) < 2 or submission != "review-batch/" + key(sorted(reviews))
            or any(not re.fullmatch(r"review/[0-9a-f]{64}", name)
                   or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                   for name, digest in reviews.items())):
        raise WriterError("a review batch requires its exact per-case attestations")
    return reviews


def path_scope(paths):
    if any(
        not p
        or p.startswith("/")
        or "\\" in p
        or any(ord(c) < 32 for c in p)
        or any(c in ("", ".", "..", ".git", ".jj") for c in p.split("/"))
        for p in paths
    ):
        raise WriterError("scope must contain repository-relative paths")
    return sorted(set(paths))


class Authority:
    _holder = None  # while this object holds the writer's lock: the thread, and the descriptor of the lock file

    def __init__(self, root):
        self.root = Path(root)
        common = self.call("rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip()
        self.directory = Path(common) / "itl-writer-v1"
        self._baseline = None

    def command(self, *args, data=None, **options):
        return git_objects.git(self.root, "--no-replace-objects", "-c", "core.fsync=committed", *args, data=data, **options)

    def call(self, *args, data=None, **options):
        r = self.command(*args, data=data, **options)
        if r.returncode:
            raise git_error(args[0], r)
        return r.stdout

    def ref(self, name):
        r = self.command("rev-parse", "--verify", "--quiet", name)
        if r.returncode not in (0, 1):
            raise WriterError("could not read authority ref " + name)
        return r.stdout.decode().strip() or None

    def ledger(self):
        return Ledger(self.directory / "events.sqlite")

    @contextlib.contextmanager
    def lock(self):
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (self.directory / "writer.lock").open("ab") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self._holder = threading.get_ident(), lock.fileno()
            try:
                # A step that cannot be settled stops the next change of these refs, not everyone who takes the lock.
                with contextlib.suppress(WriterError):
                    if settled := SETTLED.get(self.settle_step()):
                        print("writer: " + settled, file=sys.stderr)
                yield
            finally:
                self._holder = None

    def descriptor(self, payload, parents=()):
        tree = self.call("mktree", data=b"").decode().strip()
        fields = [
            "tree " + tree,
            *("parent " + full_sha(p) for p in dict.fromkeys(parents)),
            "author ITL Writer <writer@localhost> 1 +0000",
            "committer ITL Writer <writer@localhost> 1 +0000",
            "",
            encoded(payload),
            "",
        ]
        return (
            self.call("hash-object", "-w", "-t", "commit", "--stdin", data="\n".join(fields).encode()).decode().strip()
        )

    @contextlib.contextmanager
    def effect_lock(self, *, exclusive=False, wait=True):
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (self.directory / "effects.lock").open("ab") as lock:
            mode = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
            try:
                fcntl.flock(lock, mode if wait else mode | fcntl.LOCK_NB)
            except BlockingIOError:
                raise WriterError("a writer worker is active. Retry stranded leases once workers are idle") from None
            yield

    @contextlib.contextmanager
    def admission_lock(self):
        from landing_timing import active

        attempt = active()
        if attempt:
            attempt.asks()
        with self.lock():
            if attempt:
                attempt.holds()
            try:
                yield
            finally:
                if attempt:
                    attempt.released()

    def read(self, oid):
        head, _, body = self.call("cat-file", "commit", full_sha(oid)).partition(b"\n\n")
        doc = json.loads(body)
        if not isinstance(doc, dict) or doc.get("schema") != FORMAT:
            raise WriterError("unsupported authority descriptor " + oid)
        return doc, [v[7:].decode() for v in head.splitlines() if v.startswith(b"parent ")]

    def transaction(self, lines):
        """Change several refs in one step, which also survives a hard kill.

        Git writes a lock file for each ref, then moves one ref after another. If it is killed there, the lock files
        stay, or the line is ahead of its journal, and nothing can land any more. So the step is saved first. The next
        holder of the lock settles it. That needs the lock, and old values to compare with: a caller without the lock,
        or one that deletes refs, gets Git's own transaction."""
        change = "\n".join(["start", *lines, "prepare", "commit", ""]).encode()
        thread, lock = self._holder or (None, None)
        if thread == threading.get_ident():
            self.settle_step()
        if thread != threading.get_ident() or not all(CHANGE.fullmatch(line) for line in lines):
            self.call("update-ref", "--stdin", data=change)
            return
        from artifacts import write_durably

        step = self.directory / STEP
        write_durably(step, encoded({"at": time.time(), "pid": os.getpid(), "lines": lines}).encode())
        try:
            # Git inherits the lock. If only this process is killed, nobody else gets in before Git has ended as well.
            result = self.command("update-ref", "--stdin", data=change, pass_fds=(lock,))
        except subprocess.TimeoutExpired as exc:
            error = WriterError(str(exc))
        else:
            if not result.returncode:
                step.unlink()
                return
            error = git_error("update-ref", result)
            # update-ref acknowledges prepare before it can move any ref. On a normal refusal any matching
            # ref or surviving lock was already there. A signal, including one during prepare, can leave locks.
            if result.returncode > 0 and b"prepare: ok" not in result.stdout.splitlines():
                step.unlink()
                raise error
        if self.settle_step() not in ("complete", "finished"):
            raise error

    def settle_step(self):
        """Finish a step that was cut off, or drop it if nothing had moved. Only for the holder of the lock."""
        step = self.directory / STEP
        try:
            lines, changes = saved_changes(step)
        except FileNotFoundError:
            return None
        for _, name, *_ in changes:
            # The step's own Git process has ended, because it held our lock too. Another one may be using this ref.
            lock = self.directory.parent / (name + ".lock")
            with contextlib.suppress(FileNotFoundError):
                original = lock.lstat()
                until = time.monotonic() + LEFT_OVER - max(0, time.time() - original.st_mtime)
                while time.monotonic() < until and lock.lstat() == original:
                    time.sleep(0.02)
                # The pathname can have been reused while we waited.
                if lock.lstat() == original:
                    lock.unlink()
        found = self.call("cat-file", "--batch-check=%(objectname)", data="".join(c[1] + "\n" for c in changes).encode())
        rows = found.decode().splitlines()
        if len(rows) != len(changes):
            raise WriterError(f"incomplete Git ref lookup for {step}")
        made, left, lost, checks = [], [], [], []
        advanced = False
        for line, (verb, name, new, *old), row in zip(lines, changes, rows):
            now = None if row == name + " missing" else full_sha(row)
            if verb == "verify":
                if now != new:
                    lost.append(line)
                checks.append(line)
                continue
            if now == new or verb == "update" and now not in (None, *old) and self.ancestor(new, now):
                advanced |= now != new
                made.append(f"verify {name} {now}")
            else:
                (left if now == (old[0] if old else None) else lost).append(line)
        if made and lost:
            raise WriterError(f"a step was cut off and cannot be finished: {lost[0].split()[1]} is neither at its old "
                              f"nor at its new value. {step} has the step")
        if made and left:
            # Later history can account for a completed step. It cannot authorize advancing just the
            # journal to an older line (or the reverse) when the other ref has already moved on.
            if advanced and any(line.startswith("update ") for line in left):
                raise WriterError(f"a ref advanced past the interrupted step in {step}")
            # Hold the original preconditions and the refs already observed throughout the repair.
            repair = "\n".join(["start", *checks, *made, *left, "prepare", "commit", ""]).encode()
            self.call("update-ref", "--stdin", data=repair, pass_fds=(self._holder[1],))
        step.unlink()
        return "dropped" if not made else "finished" if left else "complete"

    def settle_before_retry(self):
        """A retry can see the new line before its receipt, or the receipt before the journal."""
        if (self.directory / STEP).exists():
            with self.lock():
                self.settle_step()  # surface any error tolerated by unrelated lock holders

    def initialize(
        self, base, repository=None, binding_index=None, *, migration=None, prepare_ledger=None, existing_only=False
    ):
        base = full_sha(base)
        self.call("cat-file", "-e", base + "^{commit}")
        if binding_index:
            path_scope([binding_index])
            index = json.loads(self.call("cat-file", "blob", base + ":" + binding_index))
            if not isinstance(index, dict) or any(
                not isinstance(v, list) or any(not isinstance(h, str) or not re.fullmatch("[a-f0-9]{64}", h) for h in v)
                for v in index.values()
            ):
                raise WriterError("the selected immutable binding index is invalid")
        with self.lock():
            if existing := self.ref(BASE):
                doc, _ = self.read(existing)
                if (
                    base != doc["after"]
                    or repository
                    and doc["repository"] != repository
                    or binding_index
                    and binding_index != doc.get("bindingIndex")
                ):
                    raise WriterError("this authority already has a different baseline")
                self._baseline = doc
                return doc
            if existing_only:
                raise WriterError("writer retired during initialization. Retry from the current integration parent")
            doc = {
                "schema": FORMAT,
                "repository": identifier(repository or uuid.uuid4().hex),
                "line": "develop",
                "kind": "WriterInitialized",
                "before": None,
                "after": base,
                "previous": None,
                **({"bindingIndex": binding_index} if binding_index else {}),
            }
            if migration is not None:
                doc["migration"] = migration
            oid = self.descriptor(doc, [base])
            writes = [f"create {BASE} {oid}", f"create {LINE} {base}", f"create {JOURNAL} {oid}"]
            if migration is not None:
                barrier = self.descriptor(
                    {
                        "schema": FORMAT,
                        "kind": "WriterBarrier",
                        "repository": doc["repository"],
                        "mode": "paused",
                        "version": 1,
                        "generation": 1,
                        "tip": base,
                        "journal": oid,
                    }
                )
                writes.append(f"create {CONTROL} {barrier}")
            if prepare_ledger is not None:
                prepare_ledger(self, doc, oid)
            self.transaction(writes)
            self._baseline = doc
            return doc

    def baseline(self):
        if self._baseline is not None:
            return self._baseline
        base = self.ref(BASE)
        if not base:
            raise WriterError("no checked baseline has been installed for this repository")
        self._baseline = self.read(base)[0]
        return self._baseline

    def mode(self):
        ref = self.ref(CONTROL)
        if ref:
            return {**self.read(ref)[0], "ref": ref}
        return {"mode": "active", "version": 1, "generation": 0, "ref": None}

    def set_mode(self, mode, version=1):
        if mode not in ("paused", "active") or version != 1:
            raise WriterError("this writer can resume only protocol version 1")
        with self.lock():
            prior = self.mode()
            if prior["mode"] == mode:
                return prior
            base = self.baseline()
            doc = {
                "schema": FORMAT,
                "kind": "WriterBarrier",
                "repository": base["repository"],
                "mode": mode,
                "version": version,
                "generation": prior["generation"] + 1,
                "tip": self.ref(LINE),
                "journal": self.ref(JOURNAL),
            }
            descriptor = self.descriptor(doc, [prior["ref"]] if prior["ref"] else [])
            command = (
                f"update {CONTROL} {descriptor} {prior['ref']}" if prior["ref"] else f"create {CONTROL} {descriptor}"
            )
            self.transaction([command])
            return {**doc, "ref": descriptor}

    def changes(self, old, new):
        raw = self.call("diff", "--no-ext-diff", "--name-only", "--no-renames", "-z", old, new, "--")
        return path_scope([s.decode() for s in raw.split(b"\0") if s])

    def request(
        self, submission, expected, candidate, *, paths=None, attempt=None, producer=None, policy=None, phase=None, predecessor=None, selection=None
    ):
        base = self.baseline()
        expected, candidate = full_sha(expected), full_sha(candidate)
        tree, *parents = self.call("show", "-s", "--format=%T %P", candidate).decode().strip().split()
        request = {
            "schema": FORMAT,
            "kind": "SubmissionRecorded",
            "repository": base["repository"],
            "line": base["line"],
            "submission": identifier(submission),
            "before": expected,
            "candidate": candidate,
            "tree": tree,
            "parents": parents,
            "paths": self.changes(expected, candidate) if paths is None else path_scope(paths),
            "producer": identifier(producer) if producer else None,
            "policy": policy,
            "phase": phase,
        }
        if selection:
            request["selection"] = selection
        if predecessor:
            prior = self.saved_attempt(predecessor)
            if prior["submission"] != submission or prior["phase"] != phase:
                raise WriterError("replacement attempt has a different owner or submission")
            request["predecessor"] = predecessor
        request["attempt"] = identifier(attempt or key(request))
        name = PREFIX + "attempts/" + key(request["attempt"])
        by_submission = PREFIX + "submissions/" + key(submission) + "/" + key(request["attempt"])
        by_candidate = PREFIX + "candidates/" + candidate + "/" + key(request["attempt"])
        oid = self.descriptor(request, [candidate, expected])
        with self.lock():
            previous = self.ref(name)
            if previous and previous != oid:
                raise WriterError("attempt ID already names different frozen inputs")
            if not previous:
                if retired := self.retired_attempt(request["attempt"]):
                    if retired[0] != request:
                        raise WriterError("attempt ID already names different frozen inputs")
                    return retired[0]
                if self.mode()["mode"] != "active":
                    raise WriterError("writer intake is paused at the cutover barrier")
                self.transaction(
                    [f"create {name} {oid}", f"create {by_submission} {oid}", f"create {by_candidate} {oid}"]
                )
        with self.ledger() as ledger, ledger.transaction():
            ledger.db.execute(
                "INSERT OR IGNORE INTO attempts VALUES (?,?,?,?)",
                (request["attempt"], submission, "recorded", encoded({"pin": oid})),
            )
            recorded = {**request, "id": key([request["repository"], name, oid]), "pin": oid}
            seq = ledger.insert_event(recorded, [])
        if seq is not None and os.environ.get("ITL_EVENT_CLI"):
            try:
                import writer_events
                writer_events.record_submission(self.root, seq, recorded)
            except Exception as exc:
                # The writer already owns this attempt. Never repeat it for an observation.
                print(f"ITL submission gap ({type(exc).__name__}). Recover the request with import-writer.",
                      file=sys.stderr)
        return request

    def pending_receipt(self, submission):
        prefix = PREFIX + "submissions/" + key(identifier(submission)) + "/"
        pinned = self.call("for-each-ref", "--format=%(objectname)", prefix).decode().split()
        with self.ledger() as ledger:
            attempts = []
            for sha in pinned:
                request = self.read(sha)[0]
                row = ledger.db.execute(
                    "SELECT state,detail FROM attempts WHERE id=?", (request["attempt"],)
                ).fetchone()
                attempts.append(
                    {
                        "attempt": request["attempt"],
                        "pin": sha,
                        "state": row["state"] if row else "recorded",
                        **(json.loads(row["detail"]) if row else {}),
                    }
                )
            found = {item["attempt"] for item in attempts}
            for row in ledger.db.execute(
                "SELECT id FROM attempts WHERE submission=? AND state IN ('stale','superseded')",
                (submission,),
            ):
                if row["id"] not in found:
                    _, retained = self.retired_attempt(row["id"])
                    attempts.append({**retained, "retired": True})
        return {"submission": submission, "state": "pending" if attempts else "unknown", "attempts": attempts}

    def retired_attempt(self, attempt):
        """Collection releases Git object pins, never the identity of a frozen request."""
        with self.ledger() as ledger:
            row = ledger.db.execute("SELECT state,detail FROM attempts WHERE id=?", (attempt,)).fetchone()
            if not row:
                return None
            event = ledger.db.execute(
                "SELECT payload FROM events WHERE kind='SubmissionRecorded' AND json_extract(payload,'$.attempt')=?",
                (attempt,),
            ).fetchone()
            alias = PREFIX + "attempts/" + key(attempt)
            proof = ledger.db.execute(
                "SELECT 1 FROM events WHERE kind='WriterRetentionPlanned' AND json_extract(payload,?)=?",
                (f'$.receipt.pruned."{alias}".oid', json.loads(event[0])["pin"] if event else None),
            ).fetchone()
            if not event or not proof or row["state"] not in ("stale", "superseded"):
                raise WriterError("attempt has lost its private pin")
            request = json.loads(event[0])
            request.pop("id")
            request.pop("pin")
            receipt = {**json.loads(row["detail"]), "schema": FORMAT, "submission": request["submission"],
                       "attempt": attempt, "state": row["state"]}
            return request, receipt

    def attempt_data(self, attempt):
        oid = self.ref(PREFIX + "attempts/" + key(identifier(attempt)))
        if oid:
            return self.read(oid)[0], None
        if retired := self.retired_attempt(attempt):
            return retired
        raise WriterError("unknown attempt " + attempt)

    def saved_attempt(self, attempt):
        return self.attempt_data(attempt)[0]

    def receipt(self, submission):
        oid = self.ref(PREFIX + "accepted/" + key(identifier(submission)))
        if oid:
            doc = self.read(oid)[0]
            if doc["submission"] != submission:
                identity = review_aliases(doc["submission"], doc["evidence"]).get(submission)
                if not identity:
                    raise WriterError("receipt does not include this submission")
                # Expose only this member's manifest to existing single-case readers.
                doc["evidence"]["preparedManifest"] = identity
            return {**doc, "descriptor": oid}
        return None

    def ancestor(self, old, new):
        r = self.command("merge-base", "--is-ancestor", old, new)
        if r.returncode not in (0, 1):
            raise WriterError("could not determine the ancestry of the pinned commits")
        return r.returncode == 0

    def admit(self, attempt, evaluate, *, fence=None):
        """The evaluator reads immutable objects and acquires custody outside the authority lock."""
        self.settle_before_retry()
        request, retired = self.attempt_data(attempt)
        submission = request["submission"]
        if accepted := self.receipt(submission):
            return accepted
        if retired:
            return retired
        authorization = self.mode()
        if authorization["mode"] != "active":
            return self.pending(request, "blocked", reason="writer admission is paused")
        old, new, current = request["before"], request["candidate"], self.ref(LINE)
        if old != current:
            return self.pending(request, "stale", expected=old, observed=current)
        satisfied = self.ancestor(new, old)
        if not satisfied and not self.ancestor(old, new):
            return self.pending(request, "blocked", reason="candidate lacks the expected parent")
        try:
            evidence = evaluate(request, satisfied)
            aliases = review_aliases(submission, evidence)
        except (OSError, ValueError, RuntimeError) as exc:
            return self.pending(request, "blocked", reason=str(exc))
        accepted_ref = PREFIX + "accepted/" + key(submission)
        with self.admission_lock():
            if accepted := self.receipt(submission):
                return accepted
            current = self.ref(LINE)
            if current != old:
                return self.pending(request, "stale", expected=old, observed=current)
            if self.mode() != authorization:
                return self.pending(request, "blocked", reason="writer generation changed during preparation")
            if fence and (reason := fence(request)):
                return self.pending(request, "blocked", reason=reason)
            if already := [name for name in sorted(aliases) if self.ref(PREFIX + "accepted/" + key(name))]:
                return self.pending(
                    request, "blocked", reason="stale review batch member already published: " + ", ".join(already)
                )
            previous = self.ref(JOURNAL)
            prior, _ = self.read(previous)
            if prior["after"] != old:
                raise WriterError("canonical ref and journal disagree; reconcile the authority before admitting work")
            doc = {
                "schema": FORMAT,
                "repository": request["repository"],
                "line": request["line"],
                "kind": "SubmissionSatisfied" if satisfied else "CommitLanded",
                "state": "satisfied" if satisfied else "accepted",
                "submission": submission,
                "attempt": attempt,
                "previous": previous,
                **({"predecessor": request["predecessor"]} if "predecessor" in request else {}),
                "before": old,
                "after": old if satisfied else new,
                "candidate": new,
                "tree": request["tree"],
                "parents": request["parents"],
                "paths": request["paths"],
                "producer": request["producer"],
                "phase": request["phase"],
                "policy": request["policy"],
                "evidence": evidence,
            }
            oid = self.descriptor(doc, [previous])
            line = f"verify {LINE} {old}" if satisfied else f"update {LINE} {new} {old}"
            checked = PREFIX + "checked/" + new
            pin = [] if satisfied or self.ref(checked) else [f"create {checked} {oid}"]
            # Admission, lost-ack recovery and replay must agree even across a crash
            # between advancing the line and answering the first or last review.
            members = [f"create {PREFIX}accepted/{key(name)} {oid}" for name in sorted(aliases)]
            self.transaction([line, f"create {accepted_ref} {oid}", *members, f"update {JOURNAL} {oid} {previous}", *pin])
        return {**doc, "descriptor": oid}

    def pending(self, request, state, **detail):
        if accepted := self.receipt(request["submission"]):
            return accepted
        with self.ledger() as ledger:
            ledger.observe_attempt(request, state, detail)
        return {
            "schema": FORMAT,
            "submission": request["submission"],
            "attempt": request["attempt"],
            "state": state,
            **detail,
        }

    @staticmethod
    def index_descriptor(ledger, doc, oid):
        event = {**doc, "id": key([doc["repository"], doc["line"], oid]), "descriptor": oid}
        consumers = EFFECTS if doc["kind"] == "CommitLanded" else ()
        return ledger.advance(doc["previous"], oid, event, consumers)

    def reconcile(self, ledger):
        """Walk only descriptors beyond the cursor. A restart after Git acceptance rediscovers the landing."""
        inserted = 0
        while True:
            cursor = ledger.cursor()
            with self.lock():
                tip, head = self.ref(LINE), self.ref(JOURNAL)
            if head is None or self.read(head)[0]["after"] != tip:
                raise WriterError("canonical ref and journal disagree")
            pending, at = [], head
            while at != cursor:
                if not at:
                    raise WriterError("journal gap or non-forward movement from the saved cursor")
                doc, parents = self.read(at)
                previous = doc["previous"]
                if parents != ([previous] if previous else [doc["after"]]):
                    raise WriterError("journal descriptor has an unexpected parent")
                pending.append((at, doc))
                at = previous
            for oid, doc in reversed(pending):
                previous = doc["previous"]
                if previous and self.read(previous)[0]["after"] != doc["before"]:
                    raise WriterError("journal transition has an unexpected old SHA")
                if not self.index_descriptor(ledger, doc, oid):
                    break
                inserted += 1
            else:
                return {"indexed": inserted, "cursor": head, "commit": tip}

    def reconcile_from(self, ledger, start):
        """Verify the explicit boundary. Replay missing delivery records while retaining every settled attempt."""
        start = full_sha(start)
        base, head = self.ref(BASE), self.ref(JOURNAL)
        if not base or not self.ref(start) or not self.ancestor(base, start) or not self.ancestor(start, head):
            raise WriterError("selected cursor is outside this canonical descriptor journal")
        result = self.reconcile(ledger)
        selected = result["cursor"]
        tail = self.call("rev-list", "--reverse", "--first-parent", selected, "^" + start).decode().splitlines()
        previous = start
        for oid in tail:
            record, parents = self.read(oid)
            if parents != [previous] or record["previous"] != previous:
                raise WriterError("descriptor gap after the selected cursor")
            event = {**record, "descriptor": oid, "id": key([record["repository"], record["line"], oid])}
            with ledger.transaction():
                ledger.insert_event(event, EFFECTS if record["kind"] == "CommitLanded" else ())
            previous = oid
        return {**result, "from": start, "replayed": len(tail), "externalActions": 0}
