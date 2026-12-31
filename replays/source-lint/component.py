"""The same tool status and diagnostic stream should give the same lint verdict."""
from pathlib import Path

import plugin_tools
import source_lint
import toolchains
import tool_updates

WATCH = [plugin_tools, source_lint, toolchains, tool_updates]


def history():
    # Factory records command metadata only. Keep synthetic tool observations.
    return iter(())


def answer(given):
    if isinstance(given, dict) and "plugin_policy" in given:
        return [plugin_tools.blocks(**item) for item in given["plugin_policy"]]
    if isinstance(given, dict) and "plugin_tools" in given:
        return [plugin_tools.assess(**item) for item in given["plugin_tools"]]
    if isinstance(given, dict) and "releases" in given:
        return [tool_updates.direction(*pair) for pair in given["releases"]]
    if isinstance(given, dict) and "sync" in given:
        return [toolchains.sync_action(**item) for item in given["sync"]]
    if isinstance(given, dict) and "install" in given:
        return [str(toolchains.relative_path(**item)) for item in given["install"]]
    if isinstance(given, dict) and "pins" in given:
        return [toolchains.verdict(**case) for case in given["pins"]]
    if isinstance(given, dict):
        return list(source_lint.without_labels(given["diagnostics"], lambda path: given["files"][path].encode()))
    return [source_lint.interpret(Path("/repo"), **item) for item in given]
