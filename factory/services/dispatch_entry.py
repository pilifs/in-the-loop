"""One portable dispatcher. A trial has its own journal immediately beside the reader."""
import os
from pathlib import Path
import sys

from factory import run
from factory.commands import dispatch  # noqa: F401  Register just the dispatch commands.


def main():
    top = Path(sys.argv[0]).absolute().parent
    if not top.name.startswith("pair-message-"):
        print("Live dispatch is off.", file=sys.stderr)
        return 1
    os.environ["ITL_DISPATCH_TRIAL"] = str(top)
    os.environ["TMPDIR"] = str(top)
    return run.run(["dispatch", *sys.argv[1:]])
