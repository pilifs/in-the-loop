"""One line for each call, on this machine only: the command, whose session ran it, how long it took, how it ended and how
long the answer was. No argument and no answer is kept. It shows which commands are slow, long or unused, and nobody has
to read a session for that. This is also the place that can tell ITL later."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from ..libs import person


def folder() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "in-the-loop/factory"


def keep(call: dict) -> None:
    if call["command"].split()[0] == "store":
        return  # A cold status must leave the state directory absent.
    now = datetime.now(timezone.utc)
    line = json.dumps({"at": now.isoformat(timespec="seconds"), "client": person.client(), **call}) + "\n"
    try:
        folder().mkdir(parents=True, exist_ok=True)
        with open(folder() / f"calls-{now:%Y-%m}.jsonl", "a") as out:
            out.write(line)
    except OSError:  # a sandbox without this folder: the answer matters more than the line
        pass
