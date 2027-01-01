"""An error that is an answer, and what can be shown of any other one."""
import os
from pathlib import Path

OURS = str(Path(__file__).resolve().parents[2]) + os.sep


class Problem(Exception):
    """A no, with its reason in words, for whoever asked. An entry point prints it and stops. Every other exception is a
    fault in the code and keeps its traceback."""


def shown(exc: BaseException) -> dict:
    """What a report that anyone may read can say of an error: its type, where it arose and why. The reason is as much
    of the message as stands word for word in the code that raised it. A path, a value or another program's words are
    put in when it runs, so they are never part of it."""
    codes, step = [], exc.__traceback__
    while step:
        codes.append(step.tb_frame.f_code)
        step = step.tb_next
    said = str(exc)
    written = {c for code in codes for c in code.co_consts if isinstance(c, str) and len(c) > 11 and said.startswith(c)}
    reason = max(written, key=len, default="")
    where = [f"{Path(code.co_filename).stem}.{code.co_name}" for code in codes if code.co_filename.startswith(OURS)]
    return {"gap": type(exc).__name__, **({"reason": " ".join(reason.split()) + ("" if reason == said else " …")} if reason else {}),
            **({"where": " > ".join(where[-3:])} if where else {})}
