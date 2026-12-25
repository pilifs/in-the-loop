"""One portable dispatcher. A trial has its own journal immediately beside the reader."""
import os
from pathlib import Path
import sys

from factory import run
from .dispatch_installation import COMMAND
from factory.commands import dispatch  # noqa: F401  Register just the dispatch commands.


def main():
    top = Path(sys.argv[0]).absolute().parent
    if sys.argv[0] == str(COMMAND):
        os.environ.pop("ITL_DISPATCH_TRIAL", None)
    elif top.name.startswith("pair-message-"):
        os.environ["ITL_DISPATCH_TRIAL"] = str(top)
        os.environ["TMPDIR"] = str(top)
    else:
        print("Live dispatch is off.", file=sys.stderr)
        return 1
    if sys.argv[1:2] in (["demo"], ["example"]):
        print("Run examples from the checkout.", file=sys.stderr)
        return 1
    return run.run(["dispatch", *sys.argv[1:]])
