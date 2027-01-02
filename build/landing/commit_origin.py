"""Private evidence for one writer commit. It never participates in admission or retry identity."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
import re
import shutil
import subprocess
import uuid

from factory.base import person
from factory.base.refs import key

MANAGED = {"launch": "ITL_EVENT_INVOCATION", "wrapper_session": "ITL_EVENT_SESSION",
           "start": "ITL_EVENT_START", "selection": "ITL_EVENT_INPUT"}


def gap(reason):
    return {"version": 1, "basis": "unavailable", "gap": reason}


def checked(value):
    """No diagnostics, paths, commands or client-supplied labels enter the receipt."""
    bad = gap("invalid-observation")
    if not isinstance(value, dict) or type(value.get("version")) is not int or value["version"] != 1:
        return bad
    if "gap" in value and value["gap"] not in (
        "unavailable", "managed", "session-unconfirmed", "call-unavailable", "call-unconfirmed", "turn-unavailable", "launch-incomplete"
    ):
        return bad
    common = {"version", "basis", "gap"}
    if value.get("basis") == "unavailable":
        return value if value.keys() == common else bad
    if value.get("basis") == "worker-start":
        widths = dict(journal=64, head=64, session=32, launch=32, call=32, attempt=32)
        if (value.get("client") not in ("opencode", "pi") or type(value.get("offset")) is not int
                or not 0 < value["offset"] < 2**64
                or value.keys() != widths.keys() | {"version", "client", "basis", "offset"}
                or any(not isinstance(value[k], str) or not re.fullmatch(r"[0-9a-f]{%d}" % n, value[k])
                       for k, n in widths.items())):
            return bad
        return value
    if value.get("client") not in ("codex", "claude", "agy"):
        return bad
    widths = {"journal": 64, "head": 64, "session": 32}
    if value.get("basis") in ("observed-call", "managed-attempt"):
        if type(value.get("offset")) is not int or not 0 <= value["offset"] < 2**64:
            return bad
        common.add("offset")
        if value["basis"] == "managed-attempt":
            if value["client"] != "codex" or value.get("gap") != "turn-unavailable":
                return bad
            widths.update(launch=32, start=64, wrapper_session=32, attempt=32, selection=32, supplied=32, binding=32)
        else:
            widths.update(launch=32, call=32)
            widths.update({name: 32 for name in ("turn", "agent") if name in value})
    elif value.get("basis") != "observed-session":
        return bad
    if value.keys() - common - {"client"} - widths.keys():
        return bad
    if any(not isinstance(value.get(name), str) or not re.fullmatch(r"[0-9a-f]{%d}" % width, value[name])
           for name, width in widths.items()):
        return bad
    return value


def observe(root, actor):
    if actor["kind"] == "service":
        return gap("service")
    if "ITL_EVENT_NATIVE" in os.environ:
        return gap("managed")
    # The controller disables native hooks for a leg with its own recorder.
    managed = any(k in os.environ for k in MANAGED.values())
    if managed:
        if (actor.get("client") != "codex" and actor.get("kind") != "unknown"
                or not os.path.isabs(os.environ.get("ITL_EVENT_CLI", ""))
                or not all(os.environ.get(k) for k in MANAGED.values())):
            return gap("managed")
    elif os.environ.get("ITL_HOOKS") == "off":
        return gap("excluded")
    # Only the installed command, outside the checkout. Older installations lack this verb.
    search = os.pathsep.join(path for path in os.get_exec_path() if os.path.isabs(path))
    cli = shutil.which("itl", path=search)
    if not cli or not os.path.isabs(cli) or os.path.realpath(cli).startswith(str(root.resolve()) + os.sep):
        return gap("unavailable")
    reply = subprocess.run([cli, "events", "origin"], cwd=root, timeout=2, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if reply.returncode or len(reply.stdout) > 2048:
        return gap("unavailable")
    caller = checked(json.loads(reply.stdout))
    if caller["basis"] == "worker-start":
        if (not managed or actor.get("kind") != "unknown"
                or caller["launch"] != os.environ.get(MANAGED["launch"])
                or caller["session"] != os.environ.get(MANAGED["wrapper_session"])
                or caller["call"] != os.environ.get(MANAGED["selection"])):
            return gap("invalid-observation")
    elif caller["basis"] == "managed-attempt":
        if actor.get("client") != "codex" or not managed or any(caller[field] != os.environ.get(k) for field, k in MANAGED.items()):
            return gap("invalid-observation")
    elif managed and caller["basis"] != "unavailable":
        return gap("managed")
    return caller


def place(root):
    """The identity of a checkout. Reusing the path of a deleted one must not continue its sequence."""
    mark = (root / ".git").lstat()
    return key([str(root.resolve()), mark.st_dev, mark.st_ino])


@dataclass(frozen=True)
class Operation:
    operation: str
    workspace: str | None
    caller: dict

    @classmethod
    def start(cls, root):
        workspace = None
        try:
            workspace = place(root)
            caller = observe(root, person.actor())
        except Exception:  # An interrupted observer cannot refuse a commit or trigger a second one.
            caller = gap("unavailable")
        return cls(uuid.uuid4().hex, workspace, caller)

    def selected(self, occurrence, snapshot, source, own, generated):
        """Called after filtering a partial merge. The writer supplies the actual tree and ordered parents."""
        return dict(version=1, operation=self.operation, occurrence=occurrence, workspace=self.workspace,
                    caller=self.caller, snapshot=snapshot, source=source,
                    selected=key(sorted(set(own))), generated=key(sorted(set(generated))))
