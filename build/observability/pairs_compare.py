"""Compare only facts shared by Work updates and a permitted board. No ingestion or socket calls."""
from factory.base.refs import key
from factory.services import pair_updates
from factory.operational import pairs_board, pairs_read, pairs_wire


def _matches(row, editors, update, labels):
    if (row["label"] != labels.round(update["team"], update["round"], row["id"])
            or len(editors) != len(update["open"]) or row["review"] != update["review"]):
        return False
    # The terminal has actual names. Only approved ones have a direct counterpart on the board.
    approved = pairs_board.TEAMS.get(update["team"], ())
    named = sorted(s["label"] for s in editors if s["label"] != labels.label("seat", s["id"]))
    if named != sorted(name for name in update["open"] if name in approved):
        return False
    # An earlierHandoff in the terminal is historical context, not the successor's candidate.
    handoff = update["handoff"]
    if row["incoming"] != labels.label("revision", handoff and handoff["revision"]):
        return False
    integration = update["integration"]
    return integration is None or row["integration"] == integration


def compare(board, terminal):
    if board["state"] != "complete" or terminal["problems"] or terminal["updates"] is None:
        return {"state": "incomplete"}
    cut = terminal["cut"]
    labels = pairs_board.Labels(board["scope"], board["epoch"])
    if (board["workPin"] != labels.opaque("work", cut["repository"], cut["head"], cut["seq"])
            or board["writerPin"] != labels.opaque("writer", cut["line"], cut["writerJournal"], cut["writerControl"])):
        return {"state": "moved"}

    updates, checks = {}, 0
    for update in terminal["updates"]:
        subject = key([cut["repository"], update["team"], update["round"]])
        ident = labels.opaque("round", subject)
        if ident in updates or update["uncertain"]:
            return {"state": "incomplete"}
        updates[ident] = update
        checks += update["kind"] == "check"

    matched = extra = different = other = 0
    for row in board["rounds"]:
        if row["closed"]:
            continue
        editors = [s for s in row["seats"] if s["role"] in ("worker", "reviewer") and s["cleanup"] != "closed"]
        if not editors:
            other += 1
            continue
        update = updates.pop(row["id"], None)
        if update is None:
            extra += 1
        elif _matches(row, editors, update, labels):
            matched += 1
        else:
            different += 1
    state = "check" if checks else "agrees"
    return dict(state="different" if updates or extra or different else state,
                matched=matched, missing=len(updates), extra=extra, different=different, support_only=other, checks=checks)


def _refusal(status):
    if status is pairs_wire.Progress.READING:
        return {"state": "reading"}
    return {"state": "withheld" if status == 403 else "unavailable"}


def read(root):
    """The terminal read can outlast a grant, a version or the whole validity window."""
    status, first = pairs_read.read(root)
    if status != 200:
        return _refusal(status)
    board = pairs_wire.decode(first)
    result = compare(board, pair_updates.read(root))
    status, last = pairs_read.read(root)
    if status != 200:
        return _refusal(status)
    return result if first == last else {"state": "moved"}
