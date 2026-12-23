"""`factory`: the one command for agents in this repository (README.md). Each question and each action is declared in
`commands/`, and every one passes through `run.run`."""
import os
import sys
from pathlib import Path

sys.path[0] = str(Path(__file__).resolve().parents[1])

from factory import calls, commands, run  # noqa: E402,F401  `commands` declares them

if __name__ == "__main__":
    try:
        code = run.run(sys.argv[1:], record=calls.keep)
        sys.stdout.flush()
    except BrokenPipeError:  # whoever read the answer has seen enough of it
        # Python flushes stdout again on exit, even after a failed explicit flush.
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        code = run.DONE
    raise SystemExit(code)
