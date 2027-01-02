"""Canonical local line, immutable requests and a recoverable journal in private Git refs."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import contextlib
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import threading
import time
import uuid

import git_objects
from factory.base.decided import actor
from factory.base.problem import Problem
from factory.base.refs import BASE, CONTROL, JOURNAL, LINE, OID, PREFIX, WriterError, encoded, full_sha, identifier, key, path_scope  # noqa: F401
from factory.landing import landing_relay
from factory.landing.writer_ledger import Ledger

RECORDS = PREFIX + "record", PREFIX + "ended/"
FORMAT = "itl-commit-writer/v1"
GUARDED = "itl-guarded-writer-barrier/v1"
EFFECTS = ("private-transfer", "projections", "notify")
STEP = "step.json"
SETTLED = {"finished": "finished a step that was cut off halfway", "dropped": "cleared a step that was cut off before it changed anything"}
LEFT_OVER = 10.0  # grace period for a lock left by an interrupted step
# Recovery uses these names as paths under the common Git directory as well as in update-ref's input.
WRITER_REF = re.escape(PREFIX) + r"[a-z0-9_-]+(?:/[a-z0-9_-]+)*"
CHANGE = re.compile(rf"(?:(?:create|verify) {WRITER_REF}|update {WRITER_REF} {OID}) {OID}")


class ChecksRefused(WriterError):
    """A failed comparison with structured evidence for both preview and submission."""

    def __init__(self, reason, **evidence):
        super().__init__(reason)
        self.detail = dict(reason=reason, **evidence)


def git_error(command, result):
    said = result.stderr.decode(errors="replace").strip()[:400] or f"exit status {result.returncode}"
    return WriterError(f"git {command} failed: {said}")


def saved_changes(step):
    """Validate the entire instruction list before touching even the first lock file."""
    try:
        saved = json.loads(step.read_bytes())
        lines, absent, held = saved["lines"], saved.get("absent", []), saved.get("held", {})
        if not isinstance(lines, list) or not lines or not all(isinstance(s, str) and CHANGE.fullmatch(s) for s in lines):
            raise ValueError
        if not isinstance(absent, list) or not all(isinstance(s, str) and re.fullmatch(WRITER_REF, s) for s in absent):
            raise ValueError
        changes = [line.split() for line in lines]
        ids = [oid for change in changes for oid in change[2:]]
        names = [c[1] for c in changes] + absent
        if (len(set(names)) != len(names) or len({len(oid) for oid in ids}) != 1
                or any(not oid.strip("0") for oid in ids)):  # a null new ID would delete a ref
            raise ValueError
        if not isinstance(held, dict) or not held.keys() <= set(names):
            raise ValueError
        if not all(isinstance(at, list) and len(at) == 4 and all(type(n) is int for n in at)
                   and at[0] >= 0 and at[1] >= 0 for at in held.values()):
            raise ValueError
        return lines, changes, absent, held
    except (KeyError, TypeError, ValueError) as exc:
        raise WriterError(f"invalid writer step in {step}") from exc


def _identity(at):
    return [at.st_ino, at.st_size, at.st_mtime_ns, at.st_ctime_ns]


def lock_identity(lock):
    """What tells this lock file from any other one that has had its name."""
    return _identity(lock.lstat())


def possible_lock(lock, new, *, identity=None):
    """Whether a step that gives a ref this value can have left the file. Git leaves it empty, or writes the object ID and a
    newline, and can be killed in between. Never follow a link or wait for a pipe while others wait for the writer."""
    if not stat.S_ISREG(lock.lstat().st_mode):
        return False
    expected = (new + "\n").encode("ascii") if new else b""
    try:
        # The entry can change between the stat and open. Never follow a link or wait on a pipe.
        fd = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENXIO):
            return False
        raise
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or (identity is not None and _identity(info) != identity):
            return False
        if info.st_size > len(expected):
            return False
        found = bytearray()
        while len(found) <= len(expected):
            chunk = os.read(fd, len(expected) + 1 - len(found))
            if not chunk:
                break
            found.extend(chunk)
    finally:
        os.close(fd)
    if len(found) != info.st_size:
        return False
    return expected.startswith(found)


def patience(lines):
    """Git waits for the disk with every ref. A restore creates all of them in one step, 15,000 by December 2026."""
    return 120 + len(lines) / 10


def descriptor_payload(oid, body, schema=FORMAT, family=None):
    """Single and batched reads must reject the same invalid writer descriptors."""
    try:
        doc = json.loads(body)
    except ValueError as exc:
        raise WriterError("invalid authority descriptor " + oid) from exc
    said = doc.get("schema") if isinstance(doc, dict) else None
    if said == GUARDED and schema == FORMAT and doc.get("kind") == "WriterBarrier":
        if (not isinstance(doc.get("excluded"), list) or not doc["excluded"]
                or not isinstance(doc.get("replacements"), list) or len(doc["replacements"]) != len(doc["excluded"])):
            raise WriterError("invalid guarded barrier")
        for revision in doc["excluded"] + doc["replacements"]:
            full_sha(revision)
        return doc
    if said != schema and not (family and str(said).startswith(family)):
        raise WriterError("unsupported authority descriptor " + oid)
    return doc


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


def receipt_aliases(submission, evidence):
    """The other names of a receipt. Git creates them in the step that moves the line, so a second one can't land."""
    names = review_aliases(submission, evidence)
    if returned := evidence.get("campaignReturn"):
        names = {**names, "campaign-return/" + identifier(returned["parent"]): None}
    return names


class Authority:
    _holder = None  # while this object holds the writer's lock: the thread, and the descriptor of the lock file
    _record = _nothing = None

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

    def look(self, *names):
        """What each ref names, as (object ID, descriptor), all read by one Git process. None where there is no such ref.
        A ref of the line names an ordinary commit, which has no descriptor."""
        from factory.landing.landing_record import FAMILY, SCHEMA

        said = self.call("cat-file", "--batch", data="".join(name + "\n" for name in names).encode())
        found, at = {}, 0
        for name in names:
            end = said.index(b"\n", at)
            head, at = said[at:end].decode().split(), end + 1
            if head == [name, "missing"]:
                found[name] = None
                continue
            if len(head) != 3 or head[1] != "commit":
                raise WriterError("expected a commit for " + name)
            oid, size = head[0], int(head[2])
            body, at = said[at:at + size], at + size + 1
            kind = (SCHEMA, FAMILY) if name.startswith(RECORDS) else (FORMAT,)
            found[name] = oid, None if name == LINE else descriptor_payload(oid, body.partition(b"\n\n")[2], *kind)
        return found

    def descriptors(self, oids, schema=FORMAT):
        for oid, _, body in git_objects.commit_objects(self.command, oids, 1000):
            yield oid, descriptor_payload(oid, body, schema)

    @property
    def record(self):
        """What became of every request to land: landing_record.py."""
        if self._record is None:
            from factory.landing.landing_record import Record

            self._record = Record(self)
        return self._record

    def ledger(self):
        return Ledger(self.directory / "events.sqlite")

    @contextlib.contextmanager
    def lock(self):
        if (self._holder or [None])[0] == threading.get_ident():
            yield  # already ours
            return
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

    def compose(self, payload, parents=()):
        """The ID and the bytes of a descriptor that isn't written yet."""
        if self._nothing is None:
            self._nothing = self.call("mktree", data=b"").decode().strip()
        fields = [
            "tree " + self._nothing,
            *("parent " + full_sha(p) for p in dict.fromkeys(parents)),
            "author ITL Writer <writer@localhost> 1 +0000",
            "committer ITL Writer <writer@localhost> 1 +0000",
            "",
            encoded(payload),
            "",
        ]
        raw = "\n".join(fields).encode()
        return hashlib.new("sha1" if len(self._nothing) == 40 else "sha256", b"commit %d\0" % len(raw) + raw).hexdigest(), raw

    def write(self, objects):
        """Store composed descriptors, side by side: Git waits for the disk with each, and what waits together shares a flush."""
        def store(made):
            said = self.call("hash-object", "-w", "-t", "commit", "--stdin", data=made[1]).decode().strip()
            if said != made[0]:
                raise WriterError("Git stored a descriptor under another ID")

        if len(objects) == 1:
            store(objects[0])
        elif objects:
            with ThreadPoolExecutor(min(len(objects), 8)) as pool:
                list(pool.map(store, objects))

    def descriptor(self, payload, parents=()):
        made = self.compose(payload, parents)
        self.write([made])
        return made[0]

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
        from factory.landing.landing_timing import active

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
        doc = descriptor_payload(oid, body)
        return doc, [v[7:].decode() for v in head.splitlines() if v.startswith(b"parent ")]

    def transaction(self, lines):
        """Change several refs in one step, which also survives a hard kill.

        Git writes a lock file for each ref, then moves one ref after another. If it is killed there, the lock files
        stay, or the line is ahead of its journal, and nothing can land any more. So the step is saved first. The next
        holder of the lock settles it. That needs the lock, and old values to compare with: a caller without the lock,
        or one that deletes refs, gets Git's own transaction."""
        if not lines:
            return
        change = "\n".join(["start", *lines, "prepare", "commit", ""]).encode()
        thread, lock = self._holder or (None, None)
        if thread == threading.get_ident():
            self.settle_step()
        if thread != threading.get_ident() or not all(CHANGE.fullmatch(line) for line in lines):
            self.call("update-ref", "--stdin", data=change, timeout=patience(lines))
            return
        from artifacts import write_durably

        self.record.clear(line.split()[1] for line in lines)
        # Older writers reject zero IDs in "lines". Keep absence checks separately for repair.
        absent = {line: line.split()[1] for line in lines if line.startswith("verify ") and not line.split()[-1].strip("0")}
        held = {}  # what is locked now is another process's
        for name in (line.split()[1] for line in lines):
            with contextlib.suppress(FileNotFoundError):
                held[name] = lock_identity(self.lock_file(name))
        step = self.directory / STEP
        write_durably(step, encoded({"at": time.time(), "pid": os.getpid(), "lines": [s for s in lines if s not in absent],
                                     "absent": list(absent.values()), "held": held}).encode())
        try:
            # Git inherits the lock. If only this process is killed, nobody else gets in before Git has ended as well.
            result = self.command("update-ref", "--stdin", data=change, pass_fds=(lock,), timeout=patience(lines))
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

    def lock_file(self, name):
        return self.directory.parent / (name + ".lock")

    def clear_lock(self, name, new="", *, held=None, absent=False):
        """Remove the lock file that an interrupted step has left on this ref. `new` is the value that the step gives it.

        Preserve a lock that still matches the pre-step snapshot (`held`) or names another value.
        Git leaves the file empty if the ref keeps its value.
        A later lock can be empty or contain the same ID. Both can look like the step's own lock.
        Other clients must coordinate access to these refs with the writer."""
        lock = self.lock_file(name)
        try:
            at = lock.lstat()
            original = _identity(at)
            if (original == held or not stat.S_ISREG(at.st_mode)
                    or not possible_lock(lock, new, identity=original) or absent and self.ref(name)):
                return
            until = time.monotonic() + LEFT_OVER - max(0, time.time() - at.st_mtime)
            while time.monotonic() < until and lock_identity(lock) == original:
                time.sleep(0.02)
            # The pathname can have been reused while we waited.
            if lock_identity(lock) == original:
                lock.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:  # proves nothing about the owner. If we took it for another's, our own would stay for good
            raise WriterError(f"cannot check the lock file {lock}: {exc.strerror or exc}") from exc

    def settle_step(self):
        """Finish a step that was cut off, or drop it if nothing had moved. Only for the holder of the lock."""
        step = self.directory / STEP
        try:
            lines, changes, absent, held = saved_changes(step)
        except FileNotFoundError:
            return None
        # The step's own Git process has ended, because it held our lock too.
        for verb, name, new, *_ in changes:
            self.clear_lock(name, "" if verb == "verify" else new, held=held.get(name))
        for name in absent:
            self.clear_lock(name, held=held.get(name), absent=True)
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
        # A step that is all done has nothing to verify any more. Others may have moved on since then.
        if made and lost and (left or not set(lost) <= set(checks)):
            raise WriterError(f"a step was cut off and cannot be finished: {lost[0].split()[1]} is neither at its old "
                              f"nor at its new value. {step} has the step")
        if made and left:
            # Later history can account for a completed step. It cannot authorize advancing just the
            # journal to an older line (or the reverse) when the other ref has already moved on.
            # The landing record can: the gap up to the newer journal is filled by whoever writes to it next.
            if advanced and any(line.startswith("update ") and not line.split()[1].startswith(RECORDS) for line in left):
                raise WriterError(f"a ref advanced past the interrupted step in {step}")
            # Hold the original preconditions and the refs already observed throughout the repair.
            zero = "0" * len(changes[0][2])
            checks.extend(f"verify {name} {zero}" for name in absent)
            repair = "\n".join(["start", *checks, *made, *left, "prepare", "commit", ""]).encode()
            self.call("update-ref", "--stdin", data=repair, pass_fds=(self._holder[1],), timeout=patience(lines))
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
        return self._control(mode=mode)

    def hand_over(self, works):
        """Let itl carry out exactly these kinds of follow-up work from now on. The older side does the rest, and only looks whether
        these have happened. Hold the effects lock alone, so that nobody is in the middle of such work."""
        return self._control(itl=sorted(works))

    def enroll(self, campaigns):
        """From now on keep the private work of exactly these campaigns off the line (campaign_line.py). Only the disposable
        campaign workshop does this. A real campaign needs a person's decision first."""
        return self._control(campaigns=sorted(campaigns))

    def _control(self, **change):
        """A new generation of what holds for everybody who works for this writer. Code from before 24 December 2026 drops `itl` when it
        changes the mode. Then the older side does all of the work again, which is always safe."""
        from factory.landing import landing_record

        with self.lock():
            prior = self.mode()
            if all(prior.get(name, []) == value for name, value in change.items()):
                return prior
            base = self.baseline()
            doc = {
                "schema": prior.get("schema", FORMAT),
                "kind": "WriterBarrier",
                **{k: prior[k] for k in ("excluded", "replacements") if k in prior},
                "repository": base["repository"],
                "mode": prior["mode"],
                "version": 1,
                "generation": prior["generation"] + 1,
                "tip": self.ref(LINE),
                "journal": self.ref(JOURNAL),
                "actor": actor(),
                "occurred": landing_record.now(),
                **{name: prior[name] for name in ("itl", "campaigns") if prior.get(name)},
                **change,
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

    def replacements(self):
        """Translate a historical receipt through each approved replacement, oldest first."""
        mapping = {}
        for oid in self.mode().get("replacements", []):
            doc = self.read(oid)[0]
            if doc.get("kind") != "LineReplaced" or self.ref(PREFIX + "retained/" + oid) != doc["before"]:
                raise WriterError("missing retained history")
            step = doc["mapping"]
            mapping = {old: step.get(rev, rev) for old, rev in mapping.items()} | step
        return mapping

    def checked_parent(self, revision):
        """A rebuilt revision inherits only its own receipt, never that of a merge parent."""
        if known := self.ref(PREFIX + "checked/" + revision):
            record = self.read(known)[0]
            if record["after"] != revision:
                raise WriterError("inconsistent admission receipt")
            return record["before"]
        mapping = self.replacements()
        for original, current in mapping.items():
            if current == revision and (known := self.ref(PREFIX + "checked/" + original)):
                record = self.read(known)[0]
                if record["after"] != original:
                    raise WriterError("inconsistent historical receipt")
                return mapping.get(record["before"], record["before"])
        return None

    def current_revision(self, revision):
        """Map a recorded input to the equivalent revision in the current history."""
        return self.replacements().get(revision, revision)

    def guard_candidate(self, candidate, *, preparing=False, base=None):
        from factory.landing.held_line import refuse
        mode = self.mode()
        if preparing and mode["mode"] != "active":
            raise WriterError("writer intake is paused at the cutover barrier")
        refuse(self, mode, candidate, base)

    def page_check(self):
        """What the guard would say to a generated page: held_line.page_check."""
        from factory.landing.held_line import page_check
        return page_check(self, self.mode())

    def request(
        self, submission, expected, candidate, *, paths=None, attempt=None, producer=None, policy=None, phase=None, predecessor=None, selection=None,
        prepared=False, replaces=None, because=(), origin=None, integration=None
    ):
        """Freeze a request in Git, with a record of who asks and when. `prepared` is a private commit that nobody wants
        to land yet. `replaces` names the attempt before this one if it had another submission. `because` names the commits
        of the line whose landing led to this request. `integration` names the incoming head and any
        committed resolutions selected before making the candidate."""
        base = self.baseline()
        expected, candidate = full_sha(expected), full_sha(candidate)
        self.guard_candidate(candidate)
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
        # The original head is not necessarily an ancestor of a replay. Keep it
        # reachable through the private request, never as an extra line parent.
        originals = [selection["incoming"]] if selection and selection.get("pairRequest") else []
        frozen = self.compose(request, [candidate, expected, *originals])
        oid = frozen[0]
        # Save the observation beside the event. A retry must still find the same request and pin.
        if origin is not None:
            origin = dict(origin, repository=key(base["repository"]), candidate=candidate, tree=tree, parents=parents)
        causes = self.record.landings(because) if because else ()
        with self.lock():
            records = self.record.step(request["attempt"], also=(name, CONTROL, LINE))
            previous, barrier = records.oid(name), (records.refs[CONTROL] or (None, None))[1]
            ended = records.ended(request["attempt"])
            if previous and previous != oid:
                raise WriterError("attempt ID already names different frozen inputs")
            if previous and attempt is None and ended and (ended["kind"] == "LandingGivenUp" or expected == records.oid(LINE)):
                # An attempt that has ended stays that way. If the same inputs could still land, they are a new attempt.
                return self.request(submission, expected, candidate, paths=request["paths"], producer=producer, policy=policy,
                                    phase=phase, predecessor=request["attempt"], selection=selection, prepared=prepared, because=because,
                                    origin=origin, integration=integration)
            if not previous:
                if retired := self.retired_attempt(request["attempt"]):
                    if retired[0] != request:
                        raise WriterError("attempt ID already names different frozen inputs")
                    return retired[0]
                if barrier and barrier["mode"] != "active":
                    raise WriterError("writer intake is paused at the cutover barrier")
                if barrier and barrier.get("excluded"):
                    from factory.landing.held_line import refuse
                    refuse(self, barrier, candidate)
                records.objects.append(frozen)
                records.ask(request, oid, replaces=replaces, prepared=prepared, because=causes, origin=origin, integration=integration)
                self.transaction([f"create {name} {oid}", f"create {by_submission} {oid}", f"create {by_candidate} {oid}",
                                  *records.lines()])
                self.record.asked(records, request["attempt"])
        recorded = {**request, "id": key([request["repository"], name, oid]), "pin": oid}
        try:
            with self.ledger() as ledger, ledger.transaction():
                ledger.db.execute(
                    "INSERT OR IGNORE INTO attempts VALUES (?,?,?,?)",
                    (request["attempt"], submission, "recorded", encoded({"pin": oid})),
                )
                seq = ledger.insert_event(recorded, [])
        except Exception as exc:
            self.unanswered(request, exc)
            raise
        if seq is not None and os.environ.get("ITL_EVENT_CLI"):
            try:
                import writer_events
                writer_events.record_submission(self.root, seq, recorded)
            except Exception as exc:
                # The writer already owns this attempt. Never repeat it for an observation.
                print(f"ITL submission gap ({type(exc).__name__}). Recover the request with import-writer.",
                      file=sys.stderr)
        if prepared:
            landing_relay.deliver(self)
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
                names = receipt_aliases(doc["submission"], doc["evidence"])
                if submission not in names:
                    raise WriterError("receipt does not include this submission")
                if identity := names[submission]:
                    # Expose only this member's manifest to existing single-case readers.
                    doc["evidence"]["preparedManifest"] = identity
            return {**doc, "descriptor": oid}
        return None

    def ancestor(self, old, new):
        r = self.command("merge-base", "--is-ancestor", old, new)
        if r.returncode not in (0, 1):
            raise WriterError("could not determine the ancestry of the pinned commits")
        return r.returncode == 0

    def admit(self, attempt, evaluate, *, fence=None, returning=None):
        """The evaluator reads immutable objects and acquires custody outside the authority lock.
        RETURNING is a campaign's own say about its combined return. Without it nothing private can land."""
        self.settle_before_retry()
        request, retired = self.attempt_data(attempt)
        try:
            result = self._admit(request, retired, evaluate, fence, returning)
        except (Exception, KeyboardInterrupt, SystemExit) as exc:
            self.unanswered(request, exc)
            raise
        # The admission lock is released, including on refusal.
        landing_relay.deliver(self)
        return result

    def unanswered(self, request, exc):
        """Whoever asked gets this error. Leave no request open that nobody works on any more."""
        with contextlib.suppress(Exception):
            reason, said = (exc.reason, str(exc)) if isinstance(exc, WriterError) else (None, f"{type(exc).__name__}: {exc}")
            self.record.refuse(request, reason or ("trouble" if isinstance(exc, Exception) else "interrupted"), said)

    def _admit(self, request, retired, evaluate, fence, returning):
        from factory.landing.campaign_line import check
        submission, attempt = request["submission"], request["attempt"]
        if accepted := self.accepted(request):
            return accepted
        if retired:
            return retired
        authorization = self.mode()
        if authorization["mode"] != "active":
            return self.pending(request, "blocked", why="paused", reason="writer admission is paused")
        old, new, current = request["before"], request["candidate"], self.ref(LINE)
        if (ended := self.record.ask(request)) and (old == current or ended["kind"] == "LandingGivenUp"):
            return self.over(request, ended, current)
        if old != current:
            return self.pending(request, "stale", expected=old, observed=current)
        satisfied = self.ancestor(new, old)
        if not satisfied and not self.ancestor(old, new):
            return self.pending(request, "blocked", why="parent", reason="candidate lacks the expected parent")
        try:
            check(self, authorization, old, new, returning and returning.campaign)
        except WriterError as exc:
            return self.pending(request, "blocked", why=exc.reason or "trouble", reason=str(exc))
        try:
            if authorization.get("excluded"):
                from factory.landing.held_line import refuse
                refuse(self, authorization, new, old)
            evidence = evaluate(request, satisfied)
            if returning:
                evidence = {**evidence, "campaignReturn": returning.document}
            aliases = receipt_aliases(submission, evidence)
        except ChecksRefused as exc:
            current = self.ref(LINE)
            if current != old:
                return self.pending(request, "stale", expected=old, observed=current)
            return self.pending(request, "blocked", why="checks", **exc.detail)
        except (OSError, ValueError, RuntimeError) as exc:
            return self.pending(request, "blocked", why="trouble" if isinstance(exc, OSError) else "checks", reason=str(exc))
        accepted_ref, checked = PREFIX + "accepted/" + key(submission), PREFIX + "checked/" + new
        ended = PREFIX + "ended/" + key(attempt)
        with self.admission_lock(), contextlib.ExitStack() as deciding:
            if accepted := self.accepted(request):
                return accepted
            records = self.record.step(attempt, also=(LINE, CONTROL, checked))
            current = records.oid(LINE)
            if over := records.ended(attempt):
                return self.over(request, over, current)
            if current != old:
                return self.pending(request, "stale", expected=old, observed=current)
            if records.oid(CONTROL) != authorization["ref"]:
                return self.pending(request, "blocked", why="generation", reason="writer generation changed during preparation")
            try:
                reason = fence and fence(request)
            except WriterError as exc:
                exc.reason = exc.reason or "fence"
                raise
            if reason:
                return self.pending(request, "blocked", why="fence", reason=reason)
            if already := [name for name in sorted(aliases) if self.ref(PREFIX + "accepted/" + key(name))]:
                return self.pending(request, "blocked", why="published",
                                    reason="stale review batch member already published: " + ", ".join(already))
            try:  # The last look, with everything held that could still change the answer until the line has moved.
                check(self, authorization, old, new, returning and returning.campaign)
                if returning:
                    deciding.enter_context(returning(request))
            except Problem as exc:
                return self.pending(request, "blocked", why=isinstance(exc, WriterError) and exc.reason or "fence", reason=str(exc))
            previous = records.journal
            if records.line != old:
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
            selected = request.get("selection", {})
            if selected.get("pairRequest") and selected["incoming"] != new:
                from factory.base import pair_replay
                doc["pairReplay"] = dict(version=1, original=selected["incoming"], request=selected["pairRequest"])
                if not fence or not pair_replay.valid(doc, selected["incoming"]):
                    raise WriterError("invalid automatic replay receipt", reason="fence")
            oid = records.descriptor(doc, [previous])
            line = f"verify {LINE} {old}" if satisfied else f"update {LINE} {new} {old}"
            pin = [] if satisfied or records.oid(checked) else [f"create {checked} {oid}"]
            # Admission, lost-ack recovery and replay must agree even across a crash
            # between advancing the line and answering the first or last review.
            members = [f"create {PREFIX}accepted/{key(name)} {oid}" for name in sorted(aliases)]
            records.journal = oid
            records.add(doc["kind"], submission, attempt, inputs=self.record.answers(attempt), landing=oid, line=doc["after"])
            self.transaction([line, f"create {accepted_ref} {oid}", *members, f"update {JOURNAL} {oid} {previous}", *pin,
                              *records.lines(), f"verify {ended} {'0' * len(oid)}"])
            self.record.landed(attempt)
        return {**doc, "descriptor": oid}

    def over(self, request, record, current):
        """This attempt has ended without landing, and stays that way. Whoever still works on it starts over."""
        from factory.landing.landing_record import over

        return self.pending(request, "stale", expected=request["before"], observed=current, reason=over(record))

    def accepted(self, request):
        """The receipt of this submission. If another attempt earned it, that answers this one as well."""
        receipt = self.receipt(request["submission"])
        if receipt and receipt["attempt"] != request["attempt"]:
            self.record.close(request, "SubmissionSatisfied", landing=receipt["descriptor"], line=receipt["after"])
        return receipt

    def pending(self, request, state, *, why=None, **detail):
        """Not landed. Git records how it ended, with one word for the reason and where the full text is."""
        if accepted := self.accepted(request):
            return accepted
        try:
            with self.ledger() as ledger:
                ledger.observe_attempt(request, state, detail)
        finally:  # Git has the outcome even if the ledger is damaged
            if state == "stale":
                self.record.close(request, "LandingRestarted", line=detail["observed"])
            else:
                self.record.refuse(request, why, detail["reason"])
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
