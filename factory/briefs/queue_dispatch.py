"""Run one `next` of the brief queue under its handover lock, and recognize the start a controller acknowledged."""
from __future__ import annotations

from pathlib import Path

import queue_lock


def advance(root: Path, finished: bool, *, begin, steps, merge_report, wait: float | None = None) -> dict:
    """`next`, and the report of all of it: when this process took over from a call that had landed the queue's own
    code (hand_over), what that call did comes first, and `handover` says which code became which. One `next` works
    at a time (handover_lock): a second one waits WAIT seconds at most (a look that only polls gives 0), then says
    who is at work, since when and for what, and has done nothing (`busy`)."""
    try:
        with begin(root, wait) as carried:
            report = steps(root, finished, carried)
    except queue_lock.Busy as busy:
        return {"busy": busy.holder or {}, "waited": round(busy.waited, 1),
                "next": f"another `next` is at work ({queue_lock.described(busy.holder)}): nothing was done here. "
                        f"What it lands and starts is in its own report; run `next` again when it has ended"}
    if carried:
        report = merge_report(carried["report"], report)
        report["handover"] = {"from": carried.get("from"), "to": carried["to"][-1], "times": len(carried["to"]),
                              "note": "a landing changed the queue's own code: the steps after it were taken by the landed code"}
    return report


def acknowledged_start(record, expected, workspace, *, generation=0, command=None):
    """Recognize the first controller acknowledgement for this exact ordinary queue start.

    A session and a leg are written *before* detach. Neither establishes that the
    controller started. A stored PID acknowledges spawn even if it has since exited.
    A writer also owns the selection, generation and leg identity.
    """
    phase = expected["phase"]
    fields = ("client", "model", "effort") if phase == "domain" else (phase + "Client", phase, phase + "Effort")
    settings = expected["settings"]
    legs, loop = record.get("legs") or [], record.get("loop") or {}
    queued = record.get("queue") or {}
    if (not record.get("session") or record.get("workspace") != workspace
            or {k: v for k, v in queued.items() if k != "launchHandover"} != expected
            or any(record.get(k) != settings[f] for k, f in zip(("client", "model", "effort"), fields))
            or len(legs) != 1 or not legs[0].get("started") or loop.get("started") != legs[0]["started"]
            or legs[0].get("definitionSha256") != expected.get("definitionSha256")
            or legs[0].get("briefRevision") != expected.get("briefRevision")
            or type(loop.get("pid")) is not int or loop["pid"] <= 0):
        return False
    intent = record.get("launchIntent")
    if command is None:
        return not intent and not loop.get("launchIntent")
    payload, answer = command["payload"], command.get("answer") or {}
    return bool(intent and command["id"] == intent == loop.get("launchIntent")
                and command["kind"] == "ContinueRun" and command["state"] in ("started", "completed")
                and payload.get("run") == answer.get("run") == record["name"]
                and payload.get("leg") == answer.get("leg") == "1"
                and payload.get("entry") == expected["entry"] and payload.get("phase") == phase
                and payload.get("parent") == record.get("startRevision")
                and payload.get("memberGeneration") == record.get("memberGeneration") == generation
                and (answer.get("pid") == loop["pid"] and answer.get("reservation") == intent
                     if command["state"] == "started" else
                     answer.get("kind") == "AgentLegEnded" and answer.get("cause") == intent))
