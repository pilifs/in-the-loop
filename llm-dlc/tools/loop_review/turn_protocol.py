"""The launcher and reader agree on what the Codex CLI stream established."""
import re

from . import digest, encode, native
from .bundle import unhex

FRAME = "factory-codex-turn/v1"
OPENING = "factory-turn-opening/v1"
LIMIT = 100_000
LABELS = {"thread", "start", "message", "begin", "end", "item", "complete", "failed", "error", "invalid"}
WITH_ID = {"thread", "message", "begin", "end"}


def identity(kind, value):
    return digest(encode([kind + "/v1", value])) if value else None


def commit(signer, role, nonce, raw):
    """The two independently openable blocks are the exact UTF-8 texts at the adapter."""
    unhex(nonce)
    return digest(encode([OPENING, signer, role, nonce, digest(raw)]))


def validate(request):
    fixed = {"session", "adapter", "observer", "protocol", "prompt", "promptKey", "invocation"}
    optional = {"parent", "resume", "forkOf", "executable", "manualCompaction"}
    if type(request) is not dict or set(request) != fixed | optional | {"attempt", "model", "effort", "launch"}:
        raise ValueError("unexpected turn request fields")
    for name in fixed | optional:
        if name in fixed or request[name] is not None:
            unhex(request[name])
    if request["forkOf"] == request["session"]:
        raise ValueError("inconsistent fork origin")
    n = request["attempt"]
    if (type(n) is not int or n < 1 or (n > 1 and not request["resume"])
            or (request["parent"] and n == 1)
            or (request["forkOf"] and not request["resume"])
            or not isinstance(request["model"], str) or not re.fullmatch(r"gpt-[a-zA-Z0-9_.-]{1,80}", request["model"])
            or request["effort"] not in ("low", "medium", "high", "xhigh", "max", "ultra")):
        raise ValueError("inconsistent client request")
    launch = request["launch"]
    if launch is not None:
        if type(launch) is dict and set(launch) == {"kind", "run"} and launch["kind"] == "run":
            unhex(launch["run"])
            return
        if (type(launch) is not dict or set(launch) != {"run", "leg", "cycle", "kind"}
                or launch["kind"] not in ("cycle", "summary")
                or any(type(launch[k]) is not int or launch[k] < 1 for k in ("leg", "cycle"))):
            raise ValueError("invalid factory launch reference")
        unhex(launch["run"])


def request_id(signer, request):
    # Each choice is about one observed occurrence. Never look up an answer by prompt.
    return digest(encode([FRAME, signer, request]))


INTERRUPTIONS = {
    "Failed": "Client reported failure",
    "Invalid": "Unreadable or unsupported event",
    "Error": "Client reported an error",
    "WrongThread": "Resumed a different thread",
    "Order": "Unexpected stream order",
    "Duplicate": "Repeated tool request",
    "Unmatched": "Unmatched tool result",
    "Incomplete": "No completed turn",
    "Outstanding": "Tool request still outstanding",
    "Exit": "Unsuccessful client or adapter exit",
    "MissingAnswer": "No matching final message in the stream",
}


def validate_result(result):
    if (set(result) != {"stream", "exit", "success", "answer", "elapsedNs"}
            or type(result["exit"]) is not int or type(result["success"]) is not bool
            or type(result["elapsedNs"]) is not int or result["elapsedNs"] < 0):
        raise ValueError("invalid turn result")
    unhex(result["stream"])
    if result["answer"] is not None:
        unhex(result["answer"])


def project(start, line):
    """Consume only the result's event array, using the signed starting context."""
    begin, end, count, decision = native.read(line, {"Stream": start["request"]["resume"]})
    return begin, end, (count, decision["Closed"])


def projected(result, reduction):
    """The frame reader has authenticated the original bytes of this projection."""
    if result["events"] is not None:
        raise ValueError("expected a projected event array")
    validate_result({k: v for k, v in result.items() if k != "events"})
    count, decision = reduction
    return closed(decision, count, result["elapsedNs"])


def assess(request, result):
    """Replay the redacted order. Even an adapter success can lack a supported closing message."""
    events = result.get("events")
    if not isinstance(events, list) or len(events) > LIMIT:
        raise ValueError("invalid turn result")
    validate_result({k: v for k, v in result.items() if k != "events"})
    if native.library():
        close = dict(resume=request["resume"], events=events, answer=result["answer"],
                     success=result["exit"] == 0 and result["success"])
        decision = native.query({"Stream": close})["Closed"]
        return closed(decision, len(events), result["elapsedNs"])
    return _portable(request, result)


def closed(decision, count, elapsed):
    """Present the same transition result from incremental capture and full replay."""
    reason = decision["interruption"]
    thread, reply = decision["thread"], decision["reply"]
    return dict(status="interrupted" if reason else "complete", reason=INTERRUPTIONS[reason] if reason else None,
                thread=bytes(thread).hex() if thread else None, reply=bytes(reply).hex() if reply else None,
                events=count, tools=decision["tools"], elapsedNs=elapsed)


def _portable(request, result):
    """Independent wire-compatible implementation for the standalone reader."""
    events = result["events"]
    thread = final = reason = None
    active, done = set(), set()
    tools = 0
    phase = "waiting"
    for item in events:
        if (not isinstance(item, list) or not item or type(item[0]) is not str or item[0] not in LABELS
                or len(item) != (2 if item[0] in WITH_ID else 1)):
            raise ValueError("invalid projected stream event")
        kind = item[0]
        if kind in WITH_ID:
            unhex(item[1])
        if kind in ("failed", "invalid", "error"):
            reason = reason or {"failed": "Client reported failure", "invalid": "Unreadable or unsupported event",
                                "error": "Client reported an error"}[kind]
        elif kind == "thread" and phase == "waiting":
            thread, phase = item[1], "bound"
            if request["resume"] and thread != request["resume"]:
                reason = reason or "Resumed a different thread"
        elif kind == "start" and phase == "bound":
            phase = "running"
        elif phase != "running" or kind in ("thread", "start"):
            reason = reason or "Unexpected stream order"
        elif kind == "message":
            final = item[1]
        elif kind == "item":
            final = None
        elif kind == "complete":
            phase = "ended"
        elif kind in ("begin", "end"):
            key = item[1]
            if kind == "begin":
                tools += 1
                if key in active or key in done:
                    reason = reason or "Repeated tool request"
                active.add(key)
            else:
                if key not in active:
                    reason = reason or "Unmatched tool result"
                active.discard(key)
                done.add(key)
            # A progress message before or during work cannot close the turn.
            final = None
    if phase != "ended":
        reason = reason or "No completed turn"
    if active:
        reason = reason or "Tool request still outstanding"
    if result["exit"] or not result["success"]:
        reason = reason or "Unsuccessful client or adapter exit"
    if not final or final != result["answer"]:
        reason = reason or "No matching final message in the stream"
    return dict(status="interrupted" if reason else "complete", reason=reason, thread=thread,
                reply=None if reason else final, events=len(events), tools=tools, elapsedNs=result["elapsedNs"])
