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
SUBMISSION = "factory/older/sync_commands/writer.py"
HOOK = "factory/older/sync_commands/hook_commit.py"
WORKSPACE = "factory/landing/writer_workspace.py"

# One production definition per public operation. Internal delivery steps have
# their own callers inside the implementation, including recovery during apply.
OWNERS = {
    (WRITER, "commit"): {(COMMAND, "run")},
    (WRITER, "after_plain_commit"): {(HOOK, "run")},
    (SUBMISSION, "submit"): {(SUBMISSION, "run"), (WRITER, "commit"), (WRITER, "after_plain_commit"),
                             (WORKSPACE, "land"), (WORKSPACE, "land_candidate")},
    (DELIVERY, "apply"): {(INTAKE, "_cli")},
    (DELIVERY, "finish"): {(INTAKE, "_cli")},
    (DELIVERY, "_apply"): {(DELIVERY, "apply")},
    (DELIVERY, "_finish"): {(DELIVERY, "_apply"), (DELIVERY, "finish")},
}

# Existing disposable exercises are not witnesses for a production owner. Campaign admission runs only in its
# workshop (factory/campaign-admission.md). It becomes an owner when it goes live.
FIXTURES = {
    (WRITER, "commit"): {
        ("factory/session_effects_lab.py", "Trial.make"),
        ("factory/session_effects_lab.py", "Trial.retry"),
        ("factory/session_effects_cases.py", "merge"),
        ("factory/session_effects_cases.py", "replace_commit"),
    },
    (WRITER, "after_plain_commit"): {
        ("factory/session_effects_lab.py", "Trial.make"),
        ("factory/session_effects_lab.py", "commit_case"),
    },
    (SUBMISSION, "submit"): {
        ("factory/session_effects_lab.py", "Trial.satisfy"),
        ("factory/services/watcher_runner_lab.py", "_Trial.manual"),
        ("factory/services/campaign_admission.py", "Admission.submit"),
    },
    (DELIVERY, "apply"): {("factory/older/event_demo.py", "intake")},
}
TARGETS = {target for target, _ in OWNERS}
PRODUCTION = TARGETS | {path for owners in OWNERS.values() for path, _ in owners}
EXERCISES = {path for callers in FIXTURES.values() for path, _ in callers}
_HANDS_OUT = re.compile(rb"sys\.modules\[__name__\] = \w+\s*")
_LOADED_MEMBER = re.compile(rb"\)\s*\.\s*(?:" + b"|".join(member.encode() for _, member in OWNERS) + rb")\b")


def check(sources, aliases):
    """Read (repository path, source bytes) pairs once. Aliases name final modules."""
    sites = {at: path for path in PRODUCTION for at in layout.places(path)}
    exercises = {at: path for path in EXERCISES for at in layout.places(path)}
    names = {name_of(at): path for at, path in sites.items() if path in TARGETS}
    names.update({old: names[new] for old, new in aliases.items() if new in names})
    operations = {f"{name}.{member}": (target, member) for name, path in names.items()
                  for target, member in OWNERS if target == path}
    # Scanning every syntax tree would cost seconds on each quick run. A direct
    # import has to spell the module's last component, and its package's unless the
    # caller lies inside that package. `writer` alone is in every third file.
    needles = {(name.rpartition(".")[0], *(part.encode() for part in name.split(".")[-2:])) for name in names}
    errors, gaps = [], []
    located, defined, seen, present = defaultdict(list), defaultdict(list), set(), set()
    calls = []
    for path, source in sources:
        home = name_of(path)
        if path in sites and home not in aliases:
            located[sites[path]].append(path)
        if path in exercises:
            present.add(exercises[path])
        package = home if path.endswith("/__init__.py") else home.rpartition(".")[0]
        if (path not in sites and not any(all(word in source for word in words) or
                                          words[-1] in source and (package + ".").startswith(parent + ".")
                                          for parent, *words in needles)
                and not ((b"areas" in source or b"importlib" in source) and _LOADED_MEMBER.search(source))):
            continue
        try:
            refs = references.scan(source, package, operations=operations, home=home)
        except (SyntaxError, ValueError, UnicodeError) as exc:
            errors.append(f"{path}: cannot check callers ({exc})")
            continue
        lines = source.splitlines()
        for ref in refs:
            if (home in aliases and aliases[home] == aliases.get(ref.spelling, ref.spelling)
                    and _HANDS_OUT.fullmatch(lines[ref.line - 1])):
                continue  # A declared old name that only hands out the real module calls nothing.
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
        caller = sites.get(path) or exercises.get(path, path), ref.definition
        if name_of(path) in aliases:
            errors.append(f"{where}: unexpected call in a forwarder")
        elif caller not in OWNERS[key] and caller not in FIXTURES.get(key, ()):
            errors.append(f"{where}: unexpected direct caller")
        elif aliases.get(module, module) not in map(name_of, located[key[0]]):
            errors.append(f"{where}: unresolved operation module")
        else:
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
    for key, callers in FIXTURES.items():
        errors += [f"{key[0]}::{key[1]}: listed exercise makes no direct call {path}::{definition}"
                   for path, definition in callers if path in present and (key, (path, definition)) not in seen]
    return {"errors": sorted(errors), "gaps": sorted(gaps)}
