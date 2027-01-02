"""Keep the same decisions and caller coverage when the rule folder moves."""
from __future__ import annotations

import shutil

OLD, NEW = "factory/deprecations", "build/checks/deprecations"

REPORT = """
from build.libs import deprecation
report = deprecation.check(there, *asked)
say = {name: report[name] for name in ("rules", "versions", "ok", "checked", "findings", "gaps")}
"""


def checks(before, after, base, moved):
    from factory.services.rehearse_move import ADMIT, ask, commit, git

    def answers(root, start):
        caller = root / "build/commands/rehearsed.py"
        if caller.exists():
            raise ValueError("rehearsal caller already exists")
        caller.write_text("from build.commands.areas import load, tool\n"
                          "load('doc_links')\ntool('llm-dlc/tools/brief_queue.py', 'hold')\n"
                          "from build.libs import dependencies\n")
        bad = commit(root, "Exercise all three decisions")
        caller.write_text("from build.commands.areas import load\nload('factory.older.doc_links')\n")
        good = commit(root, "Use the public reader")
        git(root, "reset", "-q", "--hard", start)
        return (ask(root, root, REPORT, [start, bad]), ask(root, root, REPORT, [start, good]),
                ask(root, root, ADMIT, [start, good]))

    old_bad, old_good, old_admission = answers(before, base)
    bad, good, admission = answers(after, moved)
    same = git(before, "rev-parse", base + ":" + OLD) == git(after, "rev-parse", moved + ":" + NEW)
    only_one = not git(after, "ls-tree", moved, "--", OLD) and not git(before, "ls-tree", base, "--", NEW)
    if not only_one:
        return {"exactly one rule folder": False}
    shutil.copytree(after / NEW, after / OLD, dirs_exist_ok=True)
    both = commit(after, "Two rule folders")
    git(after, "reset", "-q", "--hard", moved)
    duplicate = ask(after, after, ADMIT, [moved, both])
    return {
        "one rules folder with the same files, modes and bytes": same and only_one,
        "versions, findings, coverage and gaps agree": old_bad == bad and old_good == good and bad["checked"] > 0 and bool(bad["versions"]),
        "both prohibitions and the queue warning still fire": not bad["ok"] and
            {(f["rule"], f["stop"]) for f in bad["findings"]} ==
            {("doc-links-short-name", True), ("deprecation-internals", True), ("queue-operations", False)},
        "both isolated checkers admit the public replacement": old_admission == admission and admission["ok"] and good["ok"],
        "two rule folders are refused": not duplicate["ok"] and "deprecation rules at two places" in duplicate["why"],
    }
