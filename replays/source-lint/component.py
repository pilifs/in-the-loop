"""The same tool status and diagnostic stream should give the same lint verdict."""
from pathlib import Path

import source_lint

WATCH = [source_lint]


def history():
    # Factory records command metadata only. Keep synthetic tool observations.
    return iter(())


def answer(given):
    if isinstance(given, dict):
        return list(source_lint.without_labels(given["diagnostics"], lambda path: given["files"][path].encode()))
    return [source_lint.interpret(Path("/repo"), **item) for item in given]
