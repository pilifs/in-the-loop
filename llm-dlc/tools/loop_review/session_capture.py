"""Project the public queue journal at one local Git pin. Never read session files."""
import re

from brief_lifecycle import _date
from viewer_snapshot import watcher_history
from . import ROOT, digest, encode
from .capture import LocalTree
from .session_replay import HISTORY


def identity(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("session identity missing")
    return digest(encode(["session/v1", value]))


def _start(record):
    seq, row = record.sequence, record.row
    ran = row.get("ranWith") or {}
    phase = ran.get("phase")
    if ran and ran["entry"] != row["name"]:
        raise ValueError(f"event {seq} names another entry")
    event = dict(sequence=seq, brief=row["name"], run=row["run"], time=_date(row["time"]),
                 session=identity(row["session"]), phase=phase, locator=record.locator,
                 sha256=record.sha256, handover=None)
    if fork := row.get("forkOf"):
        event["forkOf"] = identity(fork)
    if "handover" in row:
        hand = row["handover"]
        prior = identity(hand["session"])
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


def capture(revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("supply an exact factory commit")
    return project(LocalTree(ROOT, revision), revision)


def project(tree, revision, through=None):
    records = watcher_history.journal(tree)
    if through is not None:
        if type(through) is not int or not 1 <= through <= len(records):
            raise ValueError("requested prefix outside the queue journal")
        records = records[:through]
    starts = [_start(record) for record in records if record.row["action"] == "start"]
    return dict(schema=HISTORY, revision=revision, eventSha256=[r.sha256 for r in records], starts=starts)


class ExportedJournal:
    """The job runner exports ordinary files without Git metadata. Read just the historical prefix."""
    def __init__(self, through):
        self.through = through

    def list_paths(self, frozen, journal):
        names = []
        start = ROOT / frozen
        count = 0
        if start.is_file():
            names.append(frozen)
            count = sum(bool(line.strip()) for line in self._read(start).splitlines())
        if count < self.through:
            paths = sorted(str(p.relative_to(ROOT)) for p in (ROOT / journal).rglob("*.json"))
            names.extend(paths[:self.through - count])
        return names

    @staticmethod
    def _read(path):
        if path.resolve() != path or not path.is_file():
            raise ValueError("expected regular journal files in the exported source")
        return path.read_bytes()

    def read_many(self, paths):
        return {path: self._read(ROOT / path) for path in paths}


def checkout(revision, through):
    if type(through) is not int or through < 1:
        raise ValueError("expected a positive journal position")
    return project(ExportedJournal(through), revision, through)
