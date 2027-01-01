"""Run the registered commands from this checkout."""
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path[0] = str(Path(__file__).resolve().parents[1])


def main():
    from build.commands import calls, catalog, run  # noqa: F401  Importing the catalogue registers commands.

    try:
        code = run.run(sys.argv[1:], record=calls.keep)
        sys.stdout.flush()
    except BrokenPipeError:
        # Python flushes stdout again on exit, even after a failed explicit flush.
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        code = run.DONE
    return code


if __name__ == "__main__":
    raise SystemExit(main())
