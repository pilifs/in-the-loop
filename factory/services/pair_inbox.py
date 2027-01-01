"""Participant mailbox. Only the separate protected reader can collect a signed body."""
import json
import os
from pathlib import Path
import subprocess
import time

from factory.base import pairing, person
from factory.rules import pair_inbox as rules
from factory.services import dispatch_installation as installation, pair_receive as peers
from factory.services.dispatch_recipient import NO_SEAT

SCHEMA = "factory.pairs.mailbox/v1"
MAX_PAGES = 8
READ = f"{installation.COMMAND} read --next"


class ReaderFailure(ValueError):
    """Only safe, fixed diagnostics can cross into the participant response."""


def installed(room, cursor, remaining):
    """One read-only operation at the fixed path, in its own installation's repository."""
    root = installation.home()
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    if (room.actor != person.actor() or not room.common.samefile(root / "code/in-the-loop/.git")
            or state.resolve() != (root / ".local/state").resolve()):
        raise ReaderFailure("This session, repository or state directory differs from the installed reader's scope. "
                            "Leave signed work pending until the operator reconciles the binding.")
    return _available(installation.COMMAND, cursor, remaining)


def _available(program, cursor, remaining, *, env=None):
    args = [program, "inbox", "--available", "--json", "--limit", "64"]
    if cursor:
        args += ["--cursor", cursor]
    reply = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=remaining, check=False, env=env)
    if reply.returncode not in (0, 3) or len(reply.stdout) > 32768:
        raise ReaderFailure("The protected reader did not return a usable response. Report this once to the operator.")
    data = json.loads(reply.stdout)
    if not isinstance(data, dict) or (reply.returncode == 3) != (data.get("status") in rules.FAILED):
        raise ValueError("unexpected availability result")
    return data


class Probe:
    def __init__(self, room, fetch, clock):
        self.room, self.fetch, self.clock = room, fetch, clock
        self.latest = rules.Observation()
        self.explanation = ""

    def desk(self, deadline):
        """Only the protected desk can translate an intake change into outstanding selections."""
        from factory.services.selection_ledger import STREAM
        if not self.room.work.value(STREAM)[1]:
            return None
        if self.fetch is not installed:
            from factory.services.dispatch_queue import mailbox
            pending = mailbox(self.room.work.intake_gate.d, self.room.actor)
        else:
            left = deadline - self.clock()
            if left <= 0 or not self.room.common.samefile(installation.home() / "code/in-the-loop/.git"):
                raise ValueError("cannot establish desk scope in time")
            reply = subprocess.run([installation.COMMAND, "queue-status", "--mailbox", "--json"],
                                   stdin=subprocess.DEVNULL, capture_output=True, timeout=min(3, left * .75), check=True)
            if len(reply.stdout) > 65536:
                raise ValueError("desk page too large")
            pending = json.loads(reply.stdout)
        if not isinstance(pending, list) or not all(
                isinstance(row, dict) and set(row) == {"receipt", "count", "decided"}
                and type(row["decided"]) is bool and type(row["count"]) is int and 0 < row["count"] <= 32
                and isinstance(row["receipt"], str) and len(row["receipt"]) == 64 for row in pending):
            raise ValueError("invalid desk response")
        return dict(selections=len(pending), members=sum(row["count"] for row in pending),
                    undecided=sum(not row["decided"] for row in pending))

    def pages(self, end):
        cursor = ""
        for _ in range(MAX_PAGES):
            left = end - self.clock()
            # Like the peer watch, allow an instantaneous simulated observation at the last tick.
            instant = left == 0 and self.clock is not time.monotonic
            if left <= 0 and not instant:
                self.explanation = "The signed mailbox check exceeded its time budget. Keep pending work for the next check."
                return
            try:
                data = self.fetch(self.room, cursor, left)
            except subprocess.TimeoutExpired:
                self.explanation = "The protected reader timed out. Leave signed work pending until the next normal check."
                return  # Same partial result as exhausting the budget between pages.
            observed = self.clock()
            if observed > end or observed == end and not instant:
                self.explanation = "The reader replied after the deadline. Its result was discarded."
                return
            if data["status"] == "ownership-changed":
                self.explanation = "The signed mailbox changed owners. Discard the old cursor and leave this delivery alone."
            # combine checks each page before the generator may use its cursor.
            yield data
            if not data["more"]:
                return
            cursor = data["cursor"]

    def scan(self, deadline):
        self.latest = rules.Observation()
        self.explanation = ""
        now = self.clock()
        # Bound all pages together, leaving time to recheck peer ownership and return useful results.
        end = now + min(3, (deadline - now) * .75)
        try:
            self.latest = rules.combine(self.pages(end))
        except ReaderFailure as exc:
            self.explanation = str(exc)
        except FileNotFoundError:
            self.explanation = "The protected mailbox reader is missing. The operator needs to check the installation."
        except (*peers.FAILED, RecursionError):
            self.explanation = "The protected response could not be validated. Leave signed work pending and report this once."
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
                if (fetch is None and result["gaps"] == ["assignment-unavailable"]
                        and room.actor.get("kind") == "agent"
                        and room.work.value(pairing.session(room.actor)) == (None, 0)):
                    raise ReaderFailure(NO_SEAT)
                observation = probe.scan(end)
        except ReaderFailure as exc:
            probe.explanation = str(exc)
        except (peers.Deadline, *peers.FAILED):
            pass
    shown = observation.public()
    if shown["status"] != "complete":
        result["gaps"] = sorted(set(result["gaps"]) | {"dispatch-" + shown["status"]})
    result.update(schema=SCHEMA, dispatch=shown,
                  coverage="partial" if result["gaps"] or result["after"] else "complete",
                  collection=READ if shown["available"] else None)
    if not result["recipient"] and shown["available"] is None:
        result["coverage"] = "unavailable"
    if shown["available"] is None and probe.explanation:
        result["explanation"] = probe.explanation
    return result
