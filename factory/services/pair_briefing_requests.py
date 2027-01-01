"""Bounded, single-operator request authority for a disposable installation.

The service can reserve review work, never run it. Only the fixture pump takes a
packet or presents a result. The other end of that interface receives bytes only.
"""
from __future__ import annotations

from contextlib import suppress
from dataclasses import dataclass
import fcntl
import os
import secrets
from threading import RLock

from engine.python import itl_work
from factory.base.refs import key
from factory.contracts.pairs_briefing_v1 import check as wire
from factory.operational import database
from factory.operational.pairs_policy import read as private_read, replace_file
from factory.services.pair_briefing_auth import Gate, AuthError
from factory.services.pair_briefing_source import binding, now_ms

STATUS = {code: status for status, codes in wire.ERRORS.items() for code in codes}
LIMIT = 8 << 20
FAULTS = (database.Error, itl_work.WorkError, OSError, ValueError, KeyError, TypeError, IndexError, RecursionError)


def refusal(code):
    return STATUS[code], wire.encode(dict(schema="pairs.briefing-error/1", code=code))


@dataclass(frozen=True)
class Policy:
    # An opaque enrollment generation, never a terminal name or a command.
    interpreter: str
    lifetime_ms: int = 300_000
    starts_per_minute: int = 30
    capacity: int = 256

    def __post_init__(self):
        if not (self.interpreter and 0 < self.lifetime_ms <= 300_000
                and 0 < self.starts_per_minute <= self.capacity <= 256):
            raise ValueError("invalid fixture policy")


@dataclass(frozen=True)
class Delivery:
    uid: str
    attempt: str
    packet: bytes


def _manifest(record):
    # The receipt state changes. The actual order, grant and audience never do.
    r = record["receipt"]
    return key([record["uid"], record["intent"], record["owners"], record["grant"],
                record["interpreter"], r["targets"], r["createdAtMs"], r["deadlineMs"]])


def _terminal(results):
    outcomes = {r["outcome"] for r in results}
    if outcomes <= {"updated", "unchanged"}:
        return "published"
    if outcomes == {"superseded"}:
        return "superseded"
    if outcomes & {"updated", "unchanged", "changed-again"}:
        return "partial"
    # There is no partial success if every target is absent or unavailable.
    for row in results:
        if row["outcome"] == "superseded":
            row["outcome"] = "failed"
    return "failed"


class _Stopped(Exception):
    """The request lost authority before its publication was committed."""


class Broker:
    """One persistent intent ledger per throwaway Work journal. Sessions never go to disk."""

    def __init__(self, home, source, journal, policy, *, clock=now_ms, origin=None):
        self.clock, self.source, self.journal, self.policy = clock, source, journal, policy
        self.lock, self.auth = RLock(), RLock()
        self.gate = Gate(origin)
        self.lose = False
        self.replaying = False
        self.unsaved = False
        self.path = home / "review-ledger"
        self._owner = os.open(home, os.O_NOFOLLOW | os.O_DIRECTORY)
        try:
            fcntl.flock(self._owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if self.path.exists():
                raw = private_read(self.path, LIMIT, private=True)
                self.data = wire.parse(raw)
                if wire.encode(self.data) != raw:
                    raise ValueError("invalid register")
            else:
                self.data = dict(active=None, rows={}, grant=secrets.token_hex(16), interpreter=policy.interpreter,
                                 mode="ready", access="open", rotating=False, scope=source.read()["scope"])
            self._restore()
        except BaseException:
            self.close()
            raise

    def close(self):
        if self._owner is not None:
            os.close(self._owner)
            self._owner = None

    def _active(self):
        uid = self.data["active"]
        return self.data["rows"][uid] if uid else None

    def _save(self):
        raw = wire.encode(self.data)
        if len(raw) > LIMIT:
            raise ValueError("fixture full")
        try:
            replace_file(self.path, raw, staging=self.path.with_suffix(".next"))
        except OSError:
            # Failure can mean either side of the rename. No later effect
            # may depend on these bytes until a complete save succeeds.
            self.unsaved = True
            raise
        with self.auth:
            self.unsaved = False
            self.visible = tuple(dict(r["receipt"]) for r in self.data["rows"].values()
                                 if r["stage"] not in ("admitting", "retired"))

    def _restore(self):
        self.source.mode = self.data["mode"]
        if self.data["interpreter"] != self.policy.interpreter:
            self.data.update(interpreter=self.policy.interpreter, grant=secrets.token_hex(16), rotating=True)
        active = self._active()
        slot = self.journal.outstanding()
        if slot and slot != self.data["active"]:
            # A newer Work journal outlived its private request. Persist the
            # reset first in case this reconciliation is itself interrupted.
            self.data.update(grant=secrets.token_hex(16), rotating=True)
            self._save()
            self.journal.abandon(slot)
        if active:
            recorded = self._verify(active)
            if ((not recorded and active["stage"] != "admitting")
                    or (recorded and slot != active["uid"] and active["stage"] != "settling")):
                # Work was restored without this order, or the ledger predates
                # an answer. Retain an ID tombstone and never replay the call.
                self.data["rows"][active["uid"]] = dict(stage="retired", intent=active["intent"],
                                                        receipt=active["receipt"])
                self.data.update(active=None, grant=secrets.token_hex(16), rotating=True)
                active = None
                self._save()
        if self.data["rotating"]:
            self._finish_rotation()
            active = None
        else:
            self.source.recover()
        doc = self.source.read()
        if doc["scope"] != self.data["scope"]:
            raise ValueError("wrong installation")
        if active:
            if active["receipt"]["epoch"] != doc["epoch"]:
                self._retire()
            elif active["stage"] == "reviewing":
                # A worker may have spent its one call. Do not dispatch another.
                active["abort"] = "failed"
        self._save()

    def _finish_rotation(self):
        """Keep disclosure closed until both the projection and the slot have recovered."""
        self.source.recover(rotate=True)
        self._retire()
        with self.auth:
            self.data["rotating"] = False
            self.replaying = False
            self._save()

    def _retire(self):
        """Conclude an older epoch before the new one accepts any session."""
        active = self._active()
        if active:
            self.data["grant"] = secrets.token_hex(16)
            self._progress()
            if self._active():
                raise ValueError("previous request still active")

    def _verify(self, record):
        if record["manifest"] != _manifest(record):
            raise ValueError("intent changed")
        return self.journal.accepted(record["uid"], record["manifest"], record["receipt"]["deadlineMs"])

    def issue(self, read_only=False):
        with self.auth:
            self._allowed()
            return self.gate.issue(self.clock(), read_only)

    def _allowed(self):
        if self.unsaved or (self.data["rotating"] and self.replaying and self.data["access"] == "open"):
            raise AuthError("unavailable")
        if self.data["access"] != "open" or self.data["rotating"]:
            raise AuthError("unavailable" if self.data["access"] == "down" else "withheld")

    def _get(self, path, token):
        # Do not wait for an admission or claim to read an existing publication.
        with self.auth:
            self._allowed()
            read_only = self.gate.check(token, None, self.clock(), read=True)
            generation = self.data["grant"]
        doc = self.source.read(read_only)
        with self.auth:
            now = self.clock()
            self._allowed()
            if self.gate.current(token, now) != read_only:
                raise AuthError("withheld")
            if generation != self.data["grant"]:
                # This session survived a projection replay. Discard only
                # the in-flight observation, never imply a withdrawal.
                raise AuthError("unavailable")
            if path == wire.PATH:
                return 200, wire.encode(doc)
            rows = [] if read_only else [r for r in self.visible if wire.same(doc, r, ("scope", "epoch"))]
            rows.sort(key=lambda r: (-r["updatedAtMs"], r["requestId"]))
            # Preserve the active request even across equal timestamps.
            chosen = rows[:20]
            end = min(doc["expiresAtMs"], now + 60_000)
            for row in rows:
                if row["state"] in wire.ACTIVE:
                    end = min(end, row["deadlineMs"])
                    if row not in chosen:
                        chosen[-1] = row
            answer = dict(schema="pairs.refresh-list/1", scope=doc["scope"], epoch=doc["epoch"],
                          checkedAtMs=now, expiresAtMs=end, requests=chosen)
            return 200, wire.encode(answer)

    def handle(self, method, path, raw, *, origin=None, authorization=None):
        """The only callback reachable from the socket. The body has a closed type."""
        try:
            with self.auth:
                self._allowed()
                if method == "POST" and path == wire.PATH+"/session":
                    proof = wire.validate("pairing", raw)["proof"]
                    return 200, wire.encode(self.gate.exchange(proof, origin, self.clock()))
                elif method == "DELETE" and path == wire.PATH+"/session":
                    self.gate.check(authorization, origin, self.clock())
                    self.gate.end(authorization)
                    return 204, b""
            if method == "GET" and path in (wire.PATH, wire.PATH+"/refreshes"):
                return self._get(path, authorization)
            if method == "POST" and path == wire.PATH+"/refreshes":
                intent = wire.validate("refresh", raw)
                with self.lock:
                    with self.auth:
                        self._allowed()
                        if self.gate.check(authorization, origin, self.clock()):
                            raise AuthError("withheld")
                    result = self._accept(intent, authorization)
                    if self.lose and result[0] == 202:
                        self.lose = False
                        return None
                    return result
            return refusal("invalid")
        except AuthError as error:
            return refusal(error.code)
        except FAULTS:
            return refusal("unavailable")

    def _admit(self, record):
        if not self._verify(record):
            self.journal.accept(record["uid"], record["manifest"], record["receipt"]["deadlineMs"])
        record["stage"] = "queued"
        self._save()

    def _accept(self, intent, token):
        doc = self.source.read()
        now = self.clock()
        if not wire.same(doc, intent, ("scope", "epoch")):
            return refusal("selection-changed")
        uid = key([doc["scope"], "fixture-operator", intent["requestId"]])
        rows = self.data["rows"]
        if uid in rows:
            old = rows[uid]
            if old["intent"] != intent or old["stage"] == "retired":
                return refusal("conflict")
            if old["stage"] == "admitting":
                return refusal("unavailable")
            receipt = old["receipt"]
            return (202 if receipt["state"] in wire.ACTIVE else 200), wire.encode(receipt)
        if self._active():
            return refusal("busy")
        if self.data["mode"] in ("offline", "paused"):
            return refusal(self.data["mode"])
        if (len(rows) >= self.policy.capacity or
                sum(now - r["receipt"]["createdAtMs"] < 60_000 for r in rows.values()) >= self.policy.starts_per_minute):
            return refusal("limited")
        if self.journal.known(uid):
            return refusal("conflict")
        roster = wire.index(doc["subjects"])
        targets = sorted(roster) if intent["mode"] == "all" else intent["targets"]
        receipt = dict(schema="pairs.refresh-status/1", scope=doc["scope"], epoch=doc["epoch"],
                       requestId=intent["requestId"], targets=targets, mode=intent["mode"], state="queued",
                       createdAtMs=now, updatedAtMs=now, deadlineMs=now+self.policy.lifetime_ms, results=[])
        try:
            wire.match(doc, intent, receipt)
        except ValueError:
            return refusal("selection-changed")
        record = dict(uid=uid, intent=intent, receipt=receipt, owners={t: binding(roster[t]) for t in targets},
                      grant=self.data["grant"], interpreter=self.policy.interpreter, stage="admitting")
        record["manifest"] = _manifest(record)
        with self.auth:
            self._allowed()
            self.gate.current(token, self.clock())
            rows[uid] = record
            self.data["active"] = uid
        self._save()
        self._admit(record)
        with self.auth:
            self.gate.accepted(token, self.clock())
        return 202, wire.encode(receipt)

    def _complete(self, record):
        final = record["final"]
        uid, stamp = record["uid"], key(final)

        def published():
            return ("plan" in record and self.source.published_at(record["plan"]) == final["updatedAtMs"])

        if not self.journal.finish(uid, record.get("attempt"), final["state"], stamp, published=published):
            # No new decision can win on an expired lease.
            self._stop(record, "failed")
            return
        record.update(receipt=final, stage="done")
        # Keep only the private identity binding and the receipt for exact replay.
        for name in ("packet", "answer", "attempt", "lease", "plan", "final", "abort"):
            record.pop(name, None)
        self.data["active"] = None
        self._save()

    def _settle(self, record, outcome, results, *, at=None):
        r = record["receipt"]
        now = self.clock() if at is None else at
        if at is None:
            # A terminal answer without a new review also needs a fresh
            # observation. Never advance a reviewed mark for that purpose.
            with suppress(*FAULTS):
                self.source.ingest()
        if now >= r["deadlineMs"]:
            outcome = "expired"
            results = [dict(id=t, outcome=outcome) for t in r["targets"]]
        final = dict(r, state=outcome, results=results, updatedAtMs=now)
        wire.validate("receipt", wire.encode(final), now=now, status=200)
        record.update(stage="settling", final=final)
        self._save()
        self._complete(record)

    def _stop(self, record, outcome):
        self._settle(record, outcome, [dict(id=t, outcome=outcome) for t in record["receipt"]["targets"]])

    def _fence(self, record):
        if self.clock() >= record["receipt"]["deadlineMs"]:
            return "expired"
        if record["grant"] != self.data["grant"] or record["interpreter"] != self.policy.interpreter:
            return "superseded"
        if self.data["access"] != "open" or self.data["mode"] == "paused":
            return "cancelled"
        if record.get("abort"):
            return record["abort"]
        if "lease" in record and self.clock() >= record["lease"]:
            return "failed"
        return None

    def _recheck(self, r):
        if not self._verify(r):
            raise ValueError("missing order")
        reason = self._fence(r)
        if not reason:
            view = self.source.read()
            if not wire.same(r["receipt"], view, ("scope", "epoch")):
                reason = "superseded"
        if reason:
            self._stop(r, reason)
            return False
        return True

    def _renew(self, r):
        start = self.clock()
        if not self.journal.renew(r["uid"], r["attempt"]):
            self._stop(r, "failed")
            return False
        r["lease"] = start + 60_000
        return True

    def take(self, interpreter):
        """One pre-enrolled consumer receives a frozen packet exactly once."""
        with self.lock:
            r = self._active()
            if self.unsaved or not r or interpreter != self.policy.interpreter or r["stage"] not in ("queued", "claiming"):
                return None
            if self.data["mode"] == "offline" or not self._recheck(r):
                return None
            if r["stage"] == "queued":
                r.update(attempt=secrets.token_hex(16), stage="claiming")
                self._save()
            start = self.clock()
            if not self.journal.claim(r["uid"], r["attempt"]):
                self._stop(r, "failed")
                return None
            r["lease"] = start + 60_000
            if not self._recheck(r):
                return None
            r["packet"] = self.source.capture(r)
            if self._fence(r):
                self._stop(r, self._fence(r))
                return None
            r["receipt"].update(state="reviewing", updatedAtMs=self.clock())
            r.update(stage="reviewing")
            self._save()
            return Delivery(r["uid"], r["attempt"], wire.encode(r["packet"]))

    def submit(self, delivery, raw):
        """No text, target or command from the socket reaches this interface."""
        with self.lock:
            r = self._active()
            if self.unsaved or not r or r["stage"] != "reviewing":
                return False
            if (delivery.uid != r["uid"] or delivery.attempt != r["attempt"]
                    or delivery.packet != wire.encode(r["packet"])):
                return False
            if not self._recheck(r) or not self._renew(r):
                return False
            try:
                if type(raw) is not bytes or not 0 < len(raw) <= 262144:
                    raise ValueError("empty result")
                r["answer"] = wire.parse(raw)
                self.source.prepare(r)  # Reject a bad result before staging private bytes.
            except FAULTS:
                self._stop(r, "failed")
                return False
            r["stage"] = "publishing"
            r["receipt"].update(state="publishing", updatedAtMs=self.clock())
            self._save()
            return True

    def tick(self):
        """Supervise the one slot independently of browser traffic and interpreter progress."""
        with self.lock:
            if self.unsaved:
                self._save()
            if self.data["rotating"]:
                self._finish_rotation()
            else:
                self._progress()

    def _progress(self):
        r = self._active()
        if not r:
            return
        if r["stage"] == "admitting":
            if self._fence(r) and not self._verify(r):
                del self.data["rows"][r["uid"]]
                self.data["active"] = None
                self._save()
                return
            self._admit(r)
        if r["stage"] == "settling":
            self._complete(r)
            return
        if r["stage"] == "applying":
            plan = r["plan"]
            at = self.source.published_at(plan)
            if at is not None:
                self._settle(r, _terminal(plan["results"]), plan["results"], at=at)
                return
            # The register may have advanced in the gap. Re-evaluate the
            # same result against today's evidence, never retry a stale CAS.
            r["stage"] = "publishing"
        reason = self._fence(r)
        if reason:
            if self._verify(r):
                self._stop(r, reason)
            return
        if (r["stage"] == "reviewing" and self.data["mode"] not in ("silent", "offline")
                and self.clock() >= r["lease"] - 35_000):
            if self._recheck(r) and self._renew(r):
                self._save()
        if r["stage"] != "publishing" or not self._recheck(r):
            return
        try:
            plan = self.source.prepare(r)
        except FAULTS:
            self._stop(r, "failed")
            return
        r.update(plan=plan, stage="applying")
        self._save()
        if not self._renew(r):
            return

        def guard():
            reason = self._fence(r)
            if reason:
                raise _Stopped(reason)

        try:
            guard()
            at = self.source.publish(plan, guard) if plan["batch"] else None
        except _Stopped as error:
            self._stop(r, str(error))
            return
        self._settle(r, _terminal(plan["results"]), plan["results"], at=at)

    def control(self, action, value=None):
        """Local invented fixture controls only. No control operation is in the wire table."""
        with self.lock:
            if action in ("report", "replace", "group"):
                self.source.change(action, value)
            elif action == "lose":
                self.lose = True
            elif action == "advisor" and value in ("ready", "offline", "paused", "failing", "silent"):
                self.data["mode"] = self.source.mode = value
                if value == "paused" and self._active():
                    self._active()["abort"] = "cancelled"
                self._save()
                self.source.ingest()
            elif action in ("revoke", "rebuild") or action == "access" and value in ("open", "withheld", "down"):
                with self.auth:
                    if action == "access":
                        self.data["access"] = value
                    if action != "access" or value == "withheld":
                        # A projection replay in the same fixture keeps its
                        # paired tabs. Revocation and withdrawal end them all.
                        self.replaying = action == "rebuild"
                        if not self.replaying:
                            self.gate.reset()
                        self.data.update(grant=secrets.token_hex(16), rotating=True)
                    if self._active() and self.data["access"] != "open":
                        self._active()["abort"] = "cancelled"
                    self._save()
                if self.data["rotating"]:
                    self._finish_rotation()
                else:
                    self.source.ingest()
            else:
                raise ValueError("invalid fixture control")
            if self._active() and self._fence(self._active()):
                self.tick()
