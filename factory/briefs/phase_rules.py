"""Read how a phase ended from its own record."""
from __future__ import annotations
import contextlib
from pathlib import Path
from factory.briefs import run_record


def run_end(root: Path, name: str, data: dict | None = None) -> dict:
    """How a run's last leg ended, from its own record: the loop's exit status (0: it ended by itself, by a stop or
    because its cycles ran out), whether a stop was asked of it, whether it stopped for a person to sign in, and how
    many legs it has had. By its state DATA if the caller has read it."""
    run = run_record.Run(root, name)
    data = run.read() if data is None else data
    loop = data.get("loop") or {}
    # A stop is recorded by the command that asks it (single_run.py stop: `stopAsked`, cleared by the next start):
    # the loop deletes its command file once it has taken the stop, and then ends with status 0, as a run that ended
    # by itself does. A stop that is still in the file has not been taken yet.
    asked = bool(data.get("stopAsked"))
    for taken in ("commands", "commands.taken"):
        with contextlib.suppress(OSError):
            asked = asked or any(command.split()[:1] == ["stop"] for command in (run.dir / taken).read_text().splitlines())
    needs = run_record.needs_now(data) or {}  # what the loop left for a person (cmd_loop, sign_in_needed)
    return {"status": loop.get("status"), "ended": loop.get("ended"), "stopAsked": asked, "legs": len(data.get("legs") or []),
            "signIn": ((needs.get("reason") or "the client's login no longer works") if needs.get("kind") == "sign-in" or loop.get("status") == run_record.SIGN_IN_STATUS else None),
            **({"signInNext": needs["next"]} if needs.get("next") else {})}

