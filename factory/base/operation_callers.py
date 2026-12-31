"""Ownership of direct Python calls, checked alongside the area order."""
from __future__ import annotations

from collections import defaultdict
import re

from . import layout, references
from .dependencies import name_of

WRITER = "factory/landing/writer_commit.py"
DELIVERY = "factory/briefs/intake_delivery.py"
COMMAND = "factory/older/sync_commands/commit.py"
INTAKE = "factory/briefs/brief_intake.py"

# One production definition per public operation. Internal delivery steps have
# their own callers inside the implementation, including recovery during apply.
OWNERS = {
    (WRITER, "commit"): {(COMMAND, "run")},
    (DELIVERY, "apply"): {(INTAKE, "_cli")},
    (DELIVERY, "finish"): {(INTAKE, "_cli")},
    (DELIVERY, "_apply"): {(DELIVERY, "apply")},
    (DELIVERY, "_finish"): {(DELIVERY, "_apply"), (DELIVERY, "finish")},
}

# Existing disposable exercises are not witnesses for a production owner.
FIXTURES = {
    (WRITER, "commit"): {
        ("factory/session_effects_lab.py", "Trial.make"),
        ("factory/session_effects_lab.py", "Trial.retry"),
        ("factory/session_effects_cases.py", "merge"),
        ("factory/session_effects_cases.py", "replace_commit"),
    },
    (DELIVERY, "apply"): {("factory/older/event_demo.py", "intake")},
}
_LOADED_MEMBER = re.compile(rb"\)\s*\.\s*(?:" + b"|".join(member.encode() for _, member in OWNERS) + rb")\b")


def check(sources, aliases):
    """Read (repository path, source bytes) pairs once. Aliases name final modules."""
    sites = {at: path for path in (WRITER, DELIVERY, COMMAND, INTAKE) for at in layout.places(path)}
    names = {name_of(at): path for at, path in sites.items() if path in (WRITER, DELIVERY)}
    names.update({old: names[new] for old, new in aliases.items() if new in names})
    operations = {f"{name}.{member}": (target, member) for name, path in names.items()
                  for target, member in OWNERS if target == path}
    # Scanning every syntax tree would cost seconds on each quick run. A direct
    # import (including a relative one) has to spell the module's last component.
    needles = {name.split(".")[-1].encode() for name in names}
    errors, gaps = [], []
    located, defined, seen = defaultdict(list), defaultdict(list), set()
    calls = []
    for path, source in sources:
        home = name_of(path)
        if path in sites and home not in aliases:
            located[sites[path]].append(path)
        if (path not in sites and not any(word in source for word in needles)
                and not ((b"areas" in source or b"importlib" in source) and _LOADED_MEMBER.search(source))):
            continue
        package = home if path.endswith("/__init__.py") else home.rpartition(".")[0]
        try:
            refs = references.scan(source, package, operations=operations, home=home)
        except (SyntaxError, ValueError, UnicodeError) as exc:
            errors.append(f"{path}: cannot check callers ({exc})")
            continue
        for ref in refs:
            if ref.kind == "defines":
                defined[operations[ref.spelling]].append(path)
            elif ref.kind == "call":
                calls.append((path, ref))
    for path, ref in calls:
        where = f"{path}:{ref.line} {ref.definition} -> {ref.spelling}"
        if ref.uncertain:
            gaps.append(f"{where}: {ref.uncertain}")
            continue
        key = operations[ref.spelling]
        module = ref.spelling.rpartition(".")[0]
        caller = sites.get(path, path), ref.definition
        if name_of(path) in aliases:
            errors.append(f"{where}: unexpected call in a forwarder")
        elif caller not in OWNERS[key] and caller not in FIXTURES.get(key, ()):
            errors.append(f"{where}: unexpected direct caller")
        elif aliases.get(module, module) not in map(name_of, located[key[0]]):
            errors.append(f"{where}: unresolved operation module")
        elif caller in OWNERS[key]:
            seen.add((key, caller))
    for original in sorted(set(sites.values())):
        if len(located[original]) != 1:
            errors.append(f"{original}: expected one implementation, found {sorted(located[original])}")
    for key, owners in OWNERS.items():
        target, member = key
        if len(defined[key]) != 1 or defined[key] != located[target]:
            errors.append(f"{target}::{member}: expected one operation definition")
        for caller in sorted(owners):
            if (key, caller) not in seen:
                errors.append(f"{target}::{member}: missing direct caller {caller[0]}::{caller[1]}")
    return {"errors": sorted(errors), "gaps": sorted(gaps)}
