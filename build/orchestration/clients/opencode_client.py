"""OpenCode v2 identity, shell outcomes and replay of previously captured durable logs."""
from __future__ import annotations

from factory.clients.continuity import Observation, digest, require
from cache_files import sha256


def fixture_model(ref):
    """The server reads a session's model back with the variant "default" where the request named none."""
    return ref in ({"providerID": "fixture", "id": "local"}, {"providerID": "fixture", "id": "local", "variant": "default"})


def identity(info, cwd):
    require(info["id"].startswith("ses_") and info.get("projectID") and info["time"]["created"]
            and info["location"]["directory"] == str(cwd) and not info.get("parentID") and not info.get("fork"),
            "wrong OpenCode session location or origin")
    require(fixture_model(info.get("model")), "wrong OpenCode model")
    require(not info.get("revert"), "OpenCode would drop messages at the next prompt")
    return dict(id=info["id"], project=info["projectID"], created=info["time"]["created"],
                directory=info["location"]["directory"], agent=info.get("agent"),
                **({"permissions": digest(info["permissions"])} if "permissions" in info else {}))


def shell_succeeded(metadata):
    # Tool completion is also reported for nonzero exits and background commands.
    # A command that a signal ended, or whose process was lost, has no exit code.
    return (isinstance(metadata, dict) and metadata.get("status") == "completed"
            and type(metadata.get("exit")) is int and metadata["exit"] == 0)


def interrupted(state):
    """A stopped shell says so in its metadata. A call that had not begun gets only the error type."""
    return ((state.get("metadata") or {}).get("interrupted") is True
            or (state["status"] in ("failed", "error") and isinstance(state.get("error"), dict)
                and state["error"].get("type") == "aborted"))


def check_shell(metadata):
    require(shell_succeeded(metadata), "failed or unfinished OpenCode shell")


def history(native, events, previous=None):
    """Use an unfiltered replay from the bound store. Never splice streams by timestamp."""
    require(events and events[0]["type"] == "session.created", "no OpenCode creation record")
    creation = events[0]["data"]
    require(creation["projectID"] == native["project"] and creation["location"]["directory"] == native["directory"],
            "wrong OpenCode project")
    seen = set()
    seq = -1
    for event in events:
        stamp = event["durable"]
        require(stamp["aggregateID"] == event["data"]["sessionID"] == native["id"]
                and stamp["seq"] > seq and event["id"] not in seen, "conflicting OpenCode log")
        require(event["type"] not in ("session.moved", "session.deleted", "session.message.content.updated")
                and not event["type"].startswith("session.revert."), "OpenCode session changed")
        seen.add(event["id"])
        seq = stamp["seq"]
    count = 0
    if previous:
        count = previous["count"]
        require(len(events) >= count and digest(events[:count]) == previous["sha256"], "changed OpenCode prefix")
    return dict(count=len(events), seq=seq, sha256=digest(events)), events[count:]


# Extra inputs (including automatic synthetic continuations) or effects have no place in the controlled trial.
OUTSIDE = ("shell.started", "skill.activated", "agent.selected", "model.selected", "permissions", "synthetic")


def observe(events, pending):
    """Execution boundaries only name the session. Require one unambiguous delivery inside the attempt."""
    expected = pending["message"]
    compact = pending["operation"] == "compact"
    queued = delivered = started = succeeded = compacting = compacted = finished = False
    step = call = reply = command = finish = None
    names = {}
    for event in events:
        kind, data = event["type"].removeprefix("session."), event["data"]
        require(kind not in OUTSIDE, "OpenCode session changed outside the attempt")
        if kind.startswith("inbox."):
            require(data["inboxID"] == expected and not succeeded, "unexpected OpenCode delivery")
            if kind == "inbox.enqueued":
                item = data["item"]
                require(not queued and item["type"] == ("compaction" if compact else "user"),
                        "ambiguous OpenCode message")
                if not compact:
                    require(sha256(item["payload"]["text"].encode()) == pending["promptSha256"], "wrong OpenCode prompt")
                queued = True
            else:
                require(kind == "inbox.delivered" and queued and not delivered, "ambiguous OpenCode delivery")
                delivered = True
        elif kind == "execution.started":
            require(queued and not started, "competing OpenCode execution")
            started = True
        elif kind.startswith("execution."):
            require(kind == "execution.succeeded" and started and delivered and not succeeded,
                    "missing or conflicting OpenCode execution")
            succeeded = True
            reply = reply if finish == "stop" else None
        elif kind in ("step.started", "text.ended", "tool.input.started", "tool.called", "tool.success",
                      "tool.failed", "compaction.started", "compaction.ended", "compaction.failed", "step.failed",
                      "step.ended"):
            require(delivered and started and not succeeded, "unowned OpenCode event")
            if kind == "step.started":
                require(fixture_model(data["model"]), "OpenCode changed model")
                step, reply, finish = data["assistantMessageID"], None, None
            elif kind.startswith("compaction."):
                require(compact and data["reason"] == "manual", "unexpected OpenCode compaction")
                if kind == "compaction.started":
                    require(not compacting and data.get("inputID") == expected, "unmatched OpenCode compaction")
                    compacting = True
                else:
                    require(kind == "compaction.ended" and compacting and not compacted and data["text"],
                            "failed or ambiguous OpenCode compaction")
                    compacted = True
            else:
                require(kind not in ("tool.failed", "step.failed") and step and data["assistantMessageID"] == step,
                        "failed or unmatched OpenCode step")
                if kind == "step.ended":
                    # A reply cut off by the output limit goes on in another step, which holds only its tail.
                    finish = data.get("finish")
                    require(finish in ("stop", "tool-calls"), "incomplete OpenCode reply")
                elif kind == "text.ended":
                    reply = (reply or "") + data["text"]
                elif kind == "tool.input.started":
                    names[step, data["id"]] = data["name"]
                elif kind == "tool.called":
                    require(not call and names.get((step, data["id"])) in ("bash", "shell"),
                            "unexpected OpenCode tool")
                    call = (step, data["id"])
                    command = data["input"].get("command")
                    reply = None
                else:
                    require(not finished and call == (step, data["id"]), "unmatched OpenCode tool result")
                    check_shell(data.get("metadata"))
                    finished = True
    return Observation(call[1] if call else None, finished, reply if succeeded else None, succeeded and compacted, command)
