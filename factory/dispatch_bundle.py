"""Bundle the Pairs reader and its small dependency set for an isolated Python interpreter."""
from pathlib import Path
import json
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from factory.base import layout

MODULES = (
    "engine/python/itl_work", "factory/run", "factory/base/pairing", "factory/base/person",
    "factory/base/problem", "factory/base/refs", "factory/base/pair_replay", "factory/rules/pair_dispatch", "factory/rules/standing", "factory/commands/dispatch",
    "factory/services/dispatch_delivery", "factory/services/dispatch_recipient",
    "factory/rules/blanket", "factory/services/dispatch_sources", "factory/services/dispatch_blanket",
    "factory/services/dispatch_unattended",
    "factory/services/dispatch_blanket_limits", "factory/services/dispatch_blanket_audit", "factory/services/dispatch_impact",
    "factory/services/dispatch_compact", "factory/services/dispatch_pane", "factory/services/dispatch_codex",
    "factory/services/python_limit_start", "factory/services/dispatch_settings", "factory/rules/dispatch_settings",
    "factory/services/dispatch_files", "factory/services/dispatch_lab",
    "factory/services/dispatch_routes", "factory/services/dispatch_signing", "factory/services/dispatch_terminal",
    "factory/services/dispatch_history", "factory/services/dispatch_standing", "factory/services/dispatch_close",
    "factory/services/dispatch_list", "factory/services/dispatch_line", "factory/services/dispatch_wait",
    "factory/services/dispatch_ready", "factory/services/dispatch_window", "factory/services/dispatch_decisions",
    "factory/services/dispatch_permission", "factory/services/dispatch_prompt",
    "factory/services/dispatch_groups", "factory/services/dispatch_pages", "factory/services/dispatch_approval",
    "factory/services/pair_dispatch", "factory/services/dispatch_clients", "factory/services/dispatch_installation",
    "factory/rules/planning_selection", "factory/rules/planning_dispatch", "factory/rules/queue_scope",
    "factory/services/selection_sources", "factory/services/selection_review", "factory/services/selection_ledger",
    "factory/services/planning_selection", "factory/services/planning_dispatch",
    "factory/services/queue_installation", "factory/services/queue_authority", "factory/services/dispatch_queue",
)
PACKAGES = ("engine", "engine/python", "factory/base", "factory/commands", "factory/rules", "factory/services")
# A wait can outlive the archive at its path. zipimport would otherwise
# look up an offset from the old directory in the replacement file.
ENTRY = """import sys
from factory.services.dispatch_entry import main
if sys.argv[1:2] == ["wait"]:
    for name in %r:
        __import__(name)
raise SystemExit(main())
"""


MOVED = re.compile(rb'(?:#!.*\n)?"""Moved to ([\w./-]+\.py)\.')


def members(read, modules=MODULES):
    """The modules to bundle, given a reader that answers None for a missing file. After a move an old name only forwards, so
    the code at its planned place has to come along or the program stops at an import. Nothing beside these files is added.
    Refuse another place, and code at both."""
    found = []
    for module in modules:
        code = read(module + ".py")
        if moved := MOVED.match(code or b""):
            target = moved[1].decode()
            whole = target in layout.places(module + ".py")[1:] and read(target) is not None
            found += [module, target.removesuffix(".py")]
        else:
            whole = code is not None and (not (planned := layout.planned(module + ".py")) or read(planned) is None)
            found.append(module)
        if not whole:
            raise ValueError(f"{module}.py needs its code there, or a forward to the code at its new place")
    return tuple(found)


def build(path, *, trial=None):
    """Include no working directory, client settings, journal or key in the executable."""
    path = Path(path)
    def read(name):
        return (ROOT / name).read_bytes() if (ROOT / name).is_file() else None

    modules, entry = members(read), members(read, ("factory/services/dispatch_entry",))
    moved = [Path(name) for name in (*modules, *entry) if name not in MODULES and name not in entry[:1]]
    packages = dict.fromkeys((*PACKAGES, *(folder.as_posix() for name in moved for folder in reversed(name.parents[:-1]))))
    with path.open("xb") as output:
        output.write(b"#!/usr/bin/python3 -ISB\n")
        with zipfile.ZipFile(output, "w") as archive:
            # Deterministic members, including package markers. Do not import other Factory commands.
            def put(name, data):
                archive.writestr(zipfile.ZipInfo(name + ".py"), data)
            put("__main__", (ENTRY % (tuple(name.replace("/", ".") for name in modules),)).encode("ascii"))
            if trial is not None:
                archive.writestr(zipfile.ZipInfo("trial.json"), json.dumps(trial).encode())
            root = b"from pathlib import Path\nROOT = Path(__file__).parents[1]\n"
            put("factory/__init__", root)
            for package in packages:
                put(package + "/__init__", root if package == "build" else b"")
            for module in (*modules, *entry):
                put(module, (ROOT / (module + ".py")).read_bytes())
    path.chmod(0o700)


def for_trial(lab, launched):
    """The launcher supplies only the sessions it just created. No CLI option or journal lookup."""
    sessions = []
    for name, session in launched.items():
        actor = lab.actors[name]
        if actor["id"] != session:
            raise ValueError("unregistered trial session")
        sessions.append([name, actor["client"], session])
    d = lab.dispatch
    if not (sessions and d.verifier.rehearsal and lab.child is None):
        raise ValueError("expected a trial with an independent signer")
    build(lab.packet.parent / "dispatch", trial=dict(scope=d.scope, public=d.verifier.public, sessions=sessions))


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser(description="Build a standalone Pairs reader. Does not enable or install it.")
    cli.add_argument("output", type=Path, help="new file for the executable")
    build(cli.parse_args().output)
