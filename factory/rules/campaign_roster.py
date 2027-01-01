"""When an earlier ordinary message still binds a pair. Decided on plain values, without the journal."""
from __future__ import annotations

from factory.rules import blanket, standing

UNREAD = ("pending", "attempting", "offered", "accepted", "unknown")
READ = ("read", "completed")


def asked(message, delivery):
    """What a signed message wants of one recipient: (kind, team, round, people). The kind is start, close or answer. PEOPLE are
    all whom that part addresses, by name with their session and role. The words don't count, only what the sender declared
    and the approval covers. None if that names no round."""
    [seat] = [s for s in message["recipients"] if s["delivery"] == delivery]
    team, round_, names = seat["team"], seat["round"], {s["name"] for s in message["recipients"]}
    if "standing" in message:
        request = message["standing"]["request"]
        kind, round_ = "answer" if request["kind"] == "ask" else request["kind"], standing.shape(request)
    else:
        requests = message.get("group", {}).get("requests", [])
        if len(requests) != len(message["sections"]):
            return None
        [(request, names)] = [(r, part["members"]) for r, part in zip(requests, message["sections"]) if seat["name"] in part["members"]]
        kind = request.get("category")
        if kind in blanket.WORK and request.get("round"):
            kind, round_ = "start", request["round"]
        elif kind not in ("close", "answer"):
            return None
    return kind, team, round_, {s["name"]: (s["owner"], s["role"]) for s in message["recipients"] if s["name"] in names}


def owed(state, *, void, request, finished):
    """Why this message still binds its recipient, or None. VOID says that nobody can open it any more, FINISHED that
    everybody it addresses took the requested round and that both partners closed it. A confirmation, an expiry or a long silence
    settles nothing."""
    if state == "withdrawn":
        return None
    if state in UNREAD:
        done = void or request and request[0] == "close" and finished
        return None if done else "has a message that nobody has opened and that can still be opened"
    if state not in READ:
        return "has a message in an unknown state"
    if not request:
        return "has read a message that names no round, so no record shows whether it is done"
    return None if finished else f"has read a message about {request[1]}/{request[2]}, and no record shows that everybody it addresses finished that round afterwards"
