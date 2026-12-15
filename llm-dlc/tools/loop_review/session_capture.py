"""Project the public queue journal at one local Git pin. Never read session files."""
import re

from brief_lifecycle import _date
from viewer_snapshot import watcher_history
from viewer_snapshot.snapshot_inventory import Audit
from . import ROOT, digest, encode
from .capture import LocalTree
from .session_replay import HISTORY


def _identity(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("session identity missing")
    return digest(encode(["session/v1", value]))


def _start(seq, row, source):
    ran = row.get("ranWith") or {}
    phase = ran.get("phase")
    if ran and ran["entry"] != row["name"]:
        raise ValueError(f"event {seq} names another entry")
    event = dict(sequence=seq, brief=row["name"], run=row["run"], time=_date(row["time"]),
                 session=_identity(row["session"]), phase=phase, locator=source["locator"],
                 sha256=source["sha256"], handover=None)
    if fork := row.get("forkOf"):
        event["forkOf"] = _identity(fork)
    if "handover" in row:
        hand = row["handover"]
        prior = _identity(hand["session"])
        # Older logs express this observation only in the basis. Never infer it
        # from the decision or its explanation, which are outputs of the rule.
        compacted = hand.get("compactedSince", hand.get("basis") == "compacted after its last model call")
        event["handover"] = dict(session=prior, contextTokens=hand["contextTokens"], compactedSince=compacted,
                                 threshold=hand["threshold"], setting=hand["setting"], did=hand["did"])
        if phase in ("domain", "review"):
            from agent_client import Problem, tokens
            setting, limit = ("reviewHandover", "reviewCompactAt") if phase == "review" else ("handover", "handoverCompactAt")
            settings = ran["settings"]
            try:
                if settings[setting] != hand["setting"] or tokens(settings[limit]) != hand["threshold"]:
                    raise ValueError(f"event {seq} disagrees with its launch settings")
            except Problem as exc:
                raise ValueError(f"invalid recorded threshold at event {seq}") from exc
        if row.get("forkOf") or ran.get("agent") or ran.get("proving") or ran.get("openCases"):
            event["override"] = True  # dispatch may override the ordinary rule
    return event


class JournalTree(LocalTree):
    def read_many(self, paths):
        rows = super().read_many(paths)
        if list(rows) != list(paths):
            raise ValueError("missing or out-of-order queue journal files")
        return rows


def capture(revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("supply an exact factory commit")
    audit = Audit()
    rows, problems = watcher_history._journal(JournalTree(ROOT, revision), audit)
    if problems:
        raise ValueError("incomplete queue journal or invalid event digest")
    sources = [s for s in audit.inputs.values() if s["format"] in ("frozen-event", "journal-event")]
    starts = [_start(seq, row, source) for seq, (row, source) in enumerate(zip(rows, sources, strict=True), 1)
              if row["action"] == "start"]
    return dict(schema=HISTORY, revision=revision, eventSha256=[s["sha256"] for s in sources], starts=starts)
