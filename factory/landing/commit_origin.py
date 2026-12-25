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


def gap(reason):
    return {"version": 1, "basis": "unavailable", "gap": reason}


def checked(value):
    """No diagnostics, paths, commands or client-supplied labels enter the receipt."""
    bad = gap("invalid-observation")
    if not isinstance(value, dict) or type(value.get("version")) is not int or value["version"] != 1:
        return bad
    if "gap" in value and value["gap"] not in (
        "unavailable", "session-unconfirmed", "call-unavailable", "call-unconfirmed", "turn-unavailable", "launch-incomplete"
    ):
        return bad
    common = {"version", "basis", "gap"}
    if value.get("basis") == "unavailable":
        return value if value.keys() == common else bad
    if value.get("client") not in ("codex", "claude", "agy"):
        return bad
    widths = {"journal": 64, "head": 64, "session": 32}
    if value.get("basis") == "observed-call":
        if type(value.get("offset")) is not int or not 0 <= value["offset"] < 2**64:
            return bad
        common.add("offset")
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
    if os.environ.get("ITL_HOOKS") == "off":
        return gap("excluded")
    if any(k in os.environ for k in ("ITL_EVENT_NATIVE", "ITL_EVENT_INPUT", "ITL_EVENT_INVOCATION")):
        return gap("managed")
    # Only the installed command, outside the checkout. Older installations lack this verb.
    search = os.pathsep.join(path for path in os.get_exec_path() if os.path.isabs(path))
    cli = shutil.which("itl", path=search)
    if not cli or not os.path.isabs(cli) or os.path.realpath(cli).startswith(str(root.resolve()) + os.sep):
        return gap("unavailable")
    reply = subprocess.run([cli, "events", "origin"], cwd=root, timeout=2, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if reply.returncode or len(reply.stdout) > 2048:
        return gap("unavailable")
    return checked(json.loads(reply.stdout))


@dataclass(frozen=True)
class Operation:
    operation: str
    workspace: str | None
    caller: dict

    @classmethod
    def start(cls, root):
        workspace = None
        try:
            # Reusing the path of a deleted checkout must not continue its sequence.
            mark = (root / ".git").lstat()
            workspace = key([str(root.resolve()), mark.st_dev, mark.st_ino])
            caller = observe(root, person.actor())
        except Exception:  # An interrupted observer cannot refuse a commit or trigger a second one.
            caller = gap("unavailable")
        return cls(uuid.uuid4().hex, workspace, caller)

    def selected(self, occurrence, snapshot, source, own, generated):
        """Called after filtering a partial merge. The writer supplies the actual tree and ordered parents."""
        return dict(version=1, operation=self.operation, occurrence=occurrence, workspace=self.workspace,
                    caller=self.caller, snapshot=snapshot, source=source,
                    selected=key(sorted(set(own))), generated=key(sorted(set(generated))))
