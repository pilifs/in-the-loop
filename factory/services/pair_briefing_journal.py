"""One disposable ITL Work journal per synthetic installation.

The broker owns the immutable request and checks its grant, roster, interpreter
and deadline separately. A command, actor or lease alone authorizes nothing.
"""
from pathlib import Path
import os
import pwd
import re
import shutil
import stat
import subprocess
import time

from engine.python import itl_work as itl
from factory.base.refs import key

ACTOR = itl.service("briefing-fixture")
CONSUMER = "briefing-interpreter"
SLOT = "briefing/active"
SUCCESS = ("published", "partial")
OUTCOMES = SUCCESS + ("cancelled", "expired", "failed", "superseded")


def _require(test):
    if not test:
        raise itl.Invalid("invalid briefing work input")


def _hex(value, size=64):
    _require(isinstance(value, str) and re.fullmatch(f"[0-9a-f]{{{size}}}", value))


def _work(home):
    """Never initialize Work in a caller's checkout or use the user's Work state."""
    cache = Path(pwd.getpwuid(os.geteuid()).pw_dir) / ".cache/in-the-loop"
    _require(home == home.resolve(strict=True) and cache in home.parents)
    info = home.stat()
    _require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700)
    base = home / "briefing-work"
    root = base / "repository"
    fresh = not base.exists()
    if fresh:
        base.mkdir(mode=0o700)
        root.mkdir(mode=0o700)
        (root / ".git").mkdir()
        (root / ".git/HEAD").touch()
        (root / ".itl/events").mkdir(parents=True)
        declaration = Path(__file__).with_name("pair-briefing-events.toml")
        (root / ".itl/events/pairs-briefing.toml").write_bytes(declaration.read_bytes())
    _require(root.resolve() == root and (root / ".git").is_dir() and not (root / ".git").is_symlink())
    _require((root / ".git/HEAD").is_file() and not (root / ".git/commondir").exists())
    program = shutil.which("itl")
    if not program:
        raise itl.Unavailable("itl is unavailable")
    env = dict(HOME=str(home), TMPDIR=str(base), ITL_HOOKS="off", PATH=os.defpath, PYTHONDONTWRITEBYTECODE="1")
    for area in ("STATE", "CACHE", "DATA", "CONFIG"):
        directory = base / area.lower()
        _require(directory.resolve() == directory)
        env[f"XDG_{area}_HOME"] = str(directory)

    def run(args, text, directory, timeout):
        done = subprocess.run(args, input=text, cwd=root, env=env, capture_output=True, timeout=timeout)
        return done.returncode, done.stdout, done.stderr.decode(errors="replace")

    if fresh:
        for args in (("init",), ("kinds", "update", "--by", "service:briefing-fixture")):
            if run([program, "work", *args], b"", root, 2)[0]:
                raise itl.Unavailable("cannot initialize the briefing fixture")
        (root / "ready").touch()
    _require((root / "ready").is_file())
    return itl.Work(root, program=program, by=ACTOR, timeout=2, attempts=1, run=run)


def _request(uid, manifest, deadline, generation):
    return dict(id=uid, kind="BriefingRequested", version=1, item="briefing/" + uid, actor=ACTOR, inputs=[],
                data=dict(manifest=manifest, request=itl.there("briefing-fixture", uid), deadline=deadline, slot=generation))


def _answer(uid, outcome, digest):
    return dict(id="answer/" + uid, kind="BriefingAnswered", version=1, item="briefing/" + uid, actor=ACTOR, inputs=[uid],
                data=dict(outcome=outcome, digest=digest, result=itl.there("briefing-fixture", digest)))


def _claim(uid, attempt):
    _hex(attempt, 32)
    return key(["briefing-claim", uid, attempt])


class Journal:
    def __init__(self, home):
        try:
            self.work = _work(Path(home))
        except (OSError, subprocess.TimeoutExpired):
            raise itl.Unavailable("cannot open the briefing fixture") from None
        self._bound = {}

    def _apply(self, identity, *changes):
        try:
            return self.work.apply(*changes, id=identity)["replies"]
        except itl.Unrecorded as error:
            if error.request is None:
                raise
            return self.work.send(error.request)["replies"]

    def _read(self, uid):
        _hex(uid)
        return self.work.ask({"show": uid}, {"value": SLOT}, {"show": "answer/" + uid})["answers"]

    def _bind(self, uid, manifest, deadline, command, slot):
        _hex(manifest)
        _require(type(deadline) is int and 0 < deadline < 2**53)
        if command is None:
            return False
        generation = command["event"].get("data", {}).get("slot")
        if (type(generation) is not int or generation < 1
                or command["event"] != dict(_request(uid, manifest, deadline, generation), generation=1)
                or command["recorded"]["request"] != "accept/" + uid
                or command["recorded"]["by"] != ACTOR
                or [c["consumer"] for c in command["consumers"]] != [CONSUMER]
                or not command.get("command", {}).get("selected")):
            raise itl.Conflict("briefing command does not match the private request")
        if command["command"]["state"] != "completed" and (slot["value"], slot["generation"]) != (uid, generation):
            raise itl.Refused("generationMoved", "briefing slot changed")
        self._bound[uid] = generation, deadline
        return True

    def accepted(self, uid, manifest, deadline):
        """Reconcile with the broker's private record, including after a restart."""
        command, slot, _ = self._read(uid)
        return self._bind(uid, manifest, deadline, command, slot)

    def outstanding(self):
        return self.work.ask({"value": SLOT})["answers"][0]["value"]

    def known(self, uid):
        _hex(uid)
        return self.work.ask({"show": uid})["answers"][0] is not None

    def abandon(self, uid):
        """A restored ledger cannot authorize an orphan. Only close our own exact reservation."""
        command, slot, answer = self._read(uid)
        _require(command and not answer and slot["value"] == uid)
        data = command["event"]["data"]
        self._bind(uid, data["manifest"], data["deadline"], command, slot)
        self.finish(uid, None, "failed", key(["missing-manifest", uid, data["manifest"]]))

    def accept(self, uid, manifest, deadline):
        command, slot, _ = self._read(uid)
        if self._bind(uid, manifest, deadline, command, slot):
            return
        if deadline <= time.time_ns() // 1_000_000:
            raise itl.Refused("stateMoved", "briefing request expired")
        if slot["value"] is not None:
            raise itl.Refused("stateMoved", "briefing slot is busy")
        generation = slot["generation"]
        request = _request(uid, manifest, deadline, generation + 1)
        self._apply("accept/" + uid, itl.check(name=SLOT, generation=generation),
                    itl.check(item=request["item"], generation=0), itl.put(SLOT, uid, generation),
                    itl.issue(**request, expect=0, consumers=[CONSUMER]))
        self._bound[uid] = generation + 1, deadline

    def _checks(self, uid):
        _hex(uid)
        if uid not in self._bound:
            raise itl.Refused("unknown", "no private briefing record")
        generation, _ = self._bound[uid]
        return [itl.check(name=SLOT, generation=generation), itl.check(item="briefing/" + uid, generation=1),
                itl.check(command=uid, state=["recorded", "started"])]

    def _delivery(self, uid, seconds):
        # Work repeats an existing request without rerunning its checks. Validate
        # the reservation separately before replaying a claim or renewal.
        _require(type(seconds) in (int, float) and 0 < seconds <= 60)
        generation, deadline = self._bound[uid]
        command, slot, _ = self._read(uid)
        if deadline <= time.time_ns() // 1_000_000 or command["command"]["state"] == "completed":
            return None
        if (slot["value"], slot["generation"]) != (uid, generation) or not command["command"]["selected"]:
            raise itl.Refused("generationMoved", "briefing slot changed")
        return command["consumers"][0]

    def claim(self, uid, attempt, seconds=60):
        checks = self._checks(uid)
        if not self._delivery(uid, seconds):
            return False
        identity = _claim(uid, attempt)
        held = self._apply(identity, *checks, itl.claim(CONSUMER, seconds, event=uid),
                           itl.answer(uid, "started", states=["recorded", "started"]))[-2]
        return held["claim"] == identity and [row["event"]["id"] for row in held["work"]] == [uid]

    def renew(self, uid, attempt, seconds=60):
        checks = self._checks(uid)
        claim = _claim(uid, attempt)
        held = self._delivery(uid, seconds)
        if not held or held.get("claim") != claim or held["state"] != "leased":
            return False
        try:
            reply = self._apply(key(["renew", claim, held["until"], seconds]), *checks,
                                itl.renew(CONSUMER, claim, seconds, [uid]))[-1]
        except itl.Refused as error:
            if error.reason == "leaseLost":
                return False
            raise
        return reply["events"] == [uid]

    def completed(self, uid, outcome, digest):
        _require(outcome in OUTCOMES)
        _hex(digest)
        command, _, answer = self._read(uid)
        if answer is None:
            return False
        if (command is None or answer["event"] != _answer(uid, outcome, digest)
                or command["command"]["state"] != "completed" or command["command"]["answer"] != answer["event"]["id"]
                or command["consumers"][0]["state"] != "done"):
            raise itl.Conflict("different briefing answer")
        return True

    def finish(self, uid, attempt, outcome, digest, *, published=None):
        checks = self._checks(uid)
        if self.completed(uid, outcome, digest):
            return True
        result = _answer(uid, outcome, digest)
        note = result["id"]
        if outcome in SUCCESS:
            if attempt is None:
                return False
            if self._bound[uid][1] > time.time_ns() // 1_000_000:
                try:
                    self._finish(uid, checks, result, [itl.settle(CONSUMER, uid, _claim(uid, attempt), "done", note)])
                    return True
                except itl.Refused as error:
                    if error.reason != "leaseLost":
                        raise
            # Reconcile an already committed decision. This path cannot issue
            # another claim, accept a result or authorize a publication.
            if not published or not published():
                return False
            checks.append(itl.check(event=uid, consumer=CONSUMER, state=["pending", "leased"], tries=1))
        # End an interrupted attempt without spending another review.
        dispose = [itl.retry(CONSUMER, uid, leased=True), itl.cover(CONSUMER, uid, note)]
        self._finish(uid, checks, result, dispose)
        return True

    def _finish(self, uid, checks, result, dispose):
        note = result["id"]
        self._apply("finish/" + uid, *checks, itl.record(**result), *dispose,
                    itl.check(event=uid, consumer=CONSUMER, state=["done"]),
                    itl.answer(uid, "completed", note, states=["recorded", "started"]),
                    itl.put(SLOT, None, self._bound[uid][0]))
