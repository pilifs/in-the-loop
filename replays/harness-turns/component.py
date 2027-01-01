"""The same stream of a turn should be read as the same ending, tools and usage."""
from pathlib import Path
import sys

# The operations are resolved with engine.python from the checkout that is asked.
code: Path
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.clients import harness_execution
finally:
    sys.path.pop(0)

WATCH = [harness_execution]


def history():
    # A turn's stream holds an agent's words and commands. Keep made-up streams.
    return iter(())


def answer(given):
    return [harness_execution.summarize(lines) for lines in given]
