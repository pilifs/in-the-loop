"""The closed pairs.board/2 success document. The caller checks policy, lineage and current time."""
from enum import IntEnum
import json
import re

CONTRACT = "a27aba7275fe8183cd031159e1414c2f829cd587b0c9d2fc3df6ad3cd9477690"
SCHEMA = "pairs.board/2"
POLICY = "pairs-desk/2"
MAX_BYTES = 262_144
MAX_INTEGER = (1 << 53) - 1
_ID = re.compile("[a-f0-9]{32}")
_ALIAS = re.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,31}")
_REVISION = re.compile("[a-f0-9]{12}")
_GAPS = frozenset(("writer-moved", "writer-unavailable", "writer-conflict", "journal-paused", "binding",
                   "current-owner-report", "queues", "move", "writer-unknown", "writer-base-unknown"))
_REASONS = frozenset(("check-return", "check-offers", "check-holding", "check-binding", "check-move", "blocked",
                      "incomplete", "check-writer", "review", "roster", "verify", "decide", "cleanup", "observe", "move"))


class Progress(IntEnum):
    """An internal distinction for the HTTP header. The v2 status and body stay unchanged."""
    READING = 503


def _require(ok):
    if not ok:
        raise ValueError("invalid pairs board")


def _record(value, keys):
    _require(type(value) is dict and value.keys() == set(keys.split()))


def _array(value, low, high):
    _require(type(value) is list and low <= len(value) <= high)


def _text(value, pattern):
    _require(type(value) is str and pattern.fullmatch(value))


def _integer(value, low=0, high=999_999):
    _require(type(value) is int and low <= value <= high)


def _gaps(value):
    _array(value, 0, len(_GAPS))
    _require(all(type(g) is str and g in _GAPS for g in value))
    gaps = set(value)
    _require(len(value) == len(gaps))
    return gaps


def _seat(s, gaps, included):
    _record(s, "id label role progress phase revision boundary cleanup held inbox")
    _text(s["label"], _ALIAS)
    _require(s["role"] in ("worker", "reviewer", "advisor", "actions", "log", "watcher"))
    _require(s["progress"] in ("assigned", "working", "waiting", "testing", "blocked", "incomplete",
                               "reviewed", "handoff", "unknown"))
    if s["phase"] is not None:
        _text(s["phase"], _ALIAS)
    if s["revision"] is not None:
        _text(s["revision"], _REVISION)
    _require(s["boundary"] in (None, "checkpoint", "handoff", "stop", "start"))
    _require(s["cleanup"] in ("open", "due", "closed", "unknown"))
    _require(s["cleanup"] != "due" or included)
    if s["held"] is None or s["inbox"] is None:
        _require("queues" in gaps)
    if s["held"] is not None:
        _record(s["held"], "checkpoint handoff stop")
        for count in s["held"].values():
            _integer(count)
    if s["inbox"] is not None:
        _integer(s["inbox"])


def _match(row):
    _require(not row["closed"] and row["incoming"] is not None)
    active = [s for s in row["seats"] if s["cleanup"] in ("open", "due")]
    workers = [s for s in active if s["role"] == "worker"]
    reviewers = [s for s in active if s["role"] == "reviewer"]
    _require(len(workers) == 1 and workers[0]["progress"] == "handoff")
    _require(reviewers and all(s["progress"] == "reviewed" for s in reviewers))
    participants = workers + reviewers
    _require(all(s["revision"] == row["incoming"] for s in participants))
    _require(len({s["phase"] for s in participants if s["phase"] is not None}) <= 1)


def _round(row, board_gaps, writer_lost, ids):
    _record(row, "id material label closed review integration incoming admitted baseReplaced seats actions gaps")
    _text(row["label"], _ALIAS)
    _text(row["material"], _ID)
    _require(type(row["closed"]) is bool)
    _require(row["review"] in ("unknown", "no-current-handoff", "unmatched", "partial", "observed-match"))
    gaps = _gaps(row["gaps"])
    _require(gaps <= board_gaps)
    integration = row["integration"]
    _require(integration in ("unknown", "unreported", "outside", "conflict", "accepted", "satisfied", "indirect", "no-change"))
    _require(not writer_lost or integration in ("unknown", "unreported", "no-change"))
    _require((integration == "unreported") == (row["incoming"] is None))
    # A historical receipt problem stays in integration alone. An open
    # receipt problem and an unresolved base can coexist independently.
    for state in ("unknown", "conflict"):
        _require(("writer-" + state in gaps) == (not row["closed"] and integration == state))
    replaced = row["baseReplaced"]
    _require(replaced is None or type(replaced) is bool)
    uncertain = "writer-base-unknown" in gaps
    if replaced is not None or uncertain:
        _require(not row["closed"] and not writer_lost and row["incoming"] is not None)
    _require(not uncertain or replaced is None)
    if row["incoming"] is not None:
        _text(row["incoming"], _REVISION)
    if row["admitted"] is not None:
        _text(row["admitted"], _REVISION)
        _require(integration in ("accepted", "satisfied"))

    seats, actions = row["seats"], row["actions"]
    _array(seats, 1, 12)
    _array(actions, 0, 48)
    for item in (row, *seats, *actions):
        _require(type(item) is dict)
        ident = item.get("id")
        _text(ident, _ID)
        _require(ident not in ids)
        ids.add(ident)
    for seat in seats:
        _seat(seat, gaps, integration in ("accepted", "satisfied", "indirect") and not (replaced or uncertain))
    owners = {s["id"]: s["cleanup"] for s in seats}
    _require(row["closed"] == all(status == "closed" for status in owners.values()))
    _require(not row["closed"] or not actions)
    for action in actions:
        _record(action, "id material seat reason")
        _text(action["material"], _ID)
        _require(type(action["reason"]) is str and action["reason"] in _REASONS)
        owner = action["seat"]
        if owner is not None:
            _text(owner, _ID)
            _require(owner in owners)
        if action["reason"] == "cleanup":
            _require(owners.get(owner) == "due")
        if action["reason"] == "verify":
            _require(integration == "outside" and row["review"] == "observed-match" and replaced is False)
        if action["reason"] == "move":
            _require(replaced is True and any(s["id"] == owner and s["role"] == "worker"
                     and s["progress"] == "handoff" and s["cleanup"] == "open" for s in seats))
        if replaced:
            _require(action["reason"] not in ("review", "roster", "verify"))
    _require(bool(replaced) == any(a["reason"] == "move" for a in actions))
    if row["review"] == "observed-match":
        _match(row)


def _validate(board):
    _record(board, "schema state scope epoch version policy checkedAtMs expiresAtMs workPin writerPin gaps limits rounds")
    _require(board["schema"] == SCHEMA and board["policy"] == POLICY)
    _require(board["limits"] == dict.fromkeys(("readiness", "approval", "clients", "watcher"), "unknown"))
    for field in ("scope", "epoch", "workPin"):
        _text(board[field], _ID)
    for field in ("version", "checkedAtMs", "expiresAtMs"):
        _integer(board[field], 1, MAX_INTEGER)
    _require(0 < board["expiresAtMs"] - board["checkedAtMs"] <= 60_000)
    gaps = _gaps(board["gaps"])
    _require(board["state"] == ("partial" if gaps else "complete"))
    writer_lost = bool(gaps & {"writer-unavailable", "writer-moved"})
    if writer_lost:
        _require(board["writerPin"] is None)
    else:
        _text(board["writerPin"], _ID)
    rounds = board["rounds"]
    _array(rounds, 0, 72)
    ids, closed = set(), 0
    for row in rounds:
        _round(row, gaps, writer_lost, ids)
        _require(row["closed"] or not closed)
        closed += row["closed"]
    _require(closed <= 8 and len(rounds) - closed <= 64)


def encode(board: dict) -> bytes:
    """Validate a prospective publication before storing its exact bytes."""
    _validate(board)
    payload = json.dumps(board, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    _require(len(payload) <= MAX_BYTES)
    return payload


def _unique(pairs):
    record = dict(pairs)
    _require(len(record) == len(pairs))
    return record


def _invalid_number(_):
    raise ValueError("invalid number")


def decode(payload: bytes) -> dict:
    """Validate the complete stored response. Neither refusal envelope is a publication."""
    _require(type(payload) is bytes and len(payload) <= MAX_BYTES)
    try:
        board = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique,
                           parse_float=_invalid_number, parse_constant=_invalid_number)
    except (ValueError, RecursionError):
        raise ValueError("invalid pairs board") from None
    _validate(board)
    return board
