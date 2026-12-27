"""Opt-in ordinary mailbox. Only the separate protected reader can collect a signed body."""
import json
import os
from pathlib import Path
import subprocess
import time

from factory.base import person
from factory.rules import pair_inbox as rules
from factory.services import dispatch_installation as installation, pair_receive as peers

SCHEMA = "factory.pairs.mailbox/v1"
MAX_PAGES = 8
READ = f"{installation.COMMAND} read --next"


def installed(room, cursor, remaining):
    """One read-only operation at the fixed path, in its own installation's repository."""
    root = installation.home()
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    if (room.actor != person.actor() or not room.common.samefile(root / "code/in-the-loop/.git")
            or state.resolve() != (root / ".local/state").resolve()):
        raise ValueError("unconfirmed reader scope")
    return _available(installation.COMMAND, cursor, remaining)


def _available(program, cursor, remaining, *, env=None):
    args = [program, "inbox", "--available", "--json", "--limit", "64"]
    if cursor:
        args += ["--cursor", cursor]
    reply = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=remaining, check=False, env=env)
    if reply.returncode not in (0, 3) or len(reply.stdout) > 32768:
        raise ValueError("availability unavailable")
    data = json.loads(reply.stdout)
    if not isinstance(data, dict) or (reply.returncode == 3) != (data.get("status") in rules.FAILED):
        raise ValueError("unexpected availability result")
    return data


class Probe:
    def __init__(self, room, fetch, clock):
        self.room, self.fetch, self.clock = room, fetch, clock
        self.latest = rules.Observation()

    def pages(self, end):
        cursor = ""
        for _ in range(MAX_PAGES):
            left = end - self.clock()
            # Like the peer watch, allow an instantaneous simulated observation at the last tick.
            instant = left == 0 and self.clock is not time.monotonic
            if left <= 0 and not instant:
                return
            try:
                data = self.fetch(self.room, cursor, left)
            except subprocess.TimeoutExpired:
                return  # Same partial result as exhausting the budget between pages.
            observed = self.clock()
            if observed > end or observed == end and not instant:
                return
            # combine checks each page before the generator may use its cursor.
            yield data
            if not data["more"]:
                return
            cursor = data["cursor"]

    def scan(self, deadline):
        self.latest = rules.Observation()
        now = self.clock()
        # Bound all pages together, leaving time to recheck peer ownership and return useful results.
        end = now + min(3, (deadline - now) * .75)
        try:
            self.latest = rules.combine(self.pages(end))
        except (*peers.FAILED, RecursionError):
            pass
        return self.latest

    def __call__(self, recipient, deadline):
        return self.scan(deadline).source(recipient)


def mailbox(room, point=None, *, request=None, wait=0, after="", fetch=None, clock=time.monotonic, sleep=time.sleep):
    """Run the native peer procedure once. Never run a collection on behalf of the caller."""
    probe = Probe(room, fetch or installed, clock)
    end = clock() + (wait or 5)
    result = peers.receive(room, point, request=request, wait=wait, after=after, availability=probe,
                           clock=clock, sleep=sleep, support=True)
    observation = rules.Observation()
    if result["recipient"]:
        observation = probe.latest
    elif result["gaps"] in (["assignment-unavailable"], ["retry-boundary"]):
        # A previous reader can have an outstanding read or a new assignment even after close.
        # This is a new check by the protected reader. Do not reuse observations after a move.
        try:
            with peers.budget(end, clock):
                observation = probe.scan(end)
        except peers.Deadline:
            pass
    shown = observation.public()
    if shown["status"] != "complete":
        result["gaps"] = sorted(set(result["gaps"]) | {"dispatch-" + shown["status"]})
    result.update(schema=SCHEMA, dispatch=shown,
                  coverage="partial" if result["gaps"] or result["after"] else "complete",
                  collection=READ if shown["available"] else None)
    if not result["recipient"] and shown["available"] is None:
        result["coverage"] = "unavailable"
    return result
