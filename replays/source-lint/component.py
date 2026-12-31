"""The same tool status and diagnostic stream should give the same lint verdict."""
from pathlib import Path

import source_lint
import toolchains

WATCH = [source_lint, toolchains]


def history():
    # Factory records command metadata only. Keep synthetic tool observations.
    return iter(())


def answer(given):
    if isinstance(given, dict) and "sync" in given:
        return [toolchains.sync_action(**item) for item in given["sync"]]
    if isinstance(given, dict) and "install" in given:
        return [str(toolchains.relative_path(**item)) for item in given["install"]]
    if isinstance(given, dict) and "pins" in given:
        return [toolchains.verdict(**case) for case in given["pins"]]
    if isinstance(given, dict):
        return list(source_lint.without_labels(given["diagnostics"], lambda path: given["files"][path].encode()))
    return [source_lint.interpret(Path("/repo"), **item) for item in given]
