"""Which tests are quick enough for every commit, by what each took on this machine the last three times.

A test's time includes its share of what its class and module set up. The import doesn't count: each file has once been imported in
a third of a second here, and on a busy machine the same import took up to 26. The least of the three times counts, because a busy
machine only adds to it. A test without three times runs, so one slow start doesn't put it out. All three can come from the
same busy hours, and a test left out gets no new time by itself. So a quick run for a change has one second for tests that are left
out, and each has a small chance of being drawn: one that was quick all along is back in a while, one that takes over a second never
fits. A test whose own text has changed runs too.
"""
import ast
from collections import defaultdict
import fcntl
import json
import math
import os
from pathlib import Path
import random
import subprocess

import run_evidence
from unittest_evidence import name

LIMIT = 0.2  # seconds. A test that takes longer waits for `test_costs.py run --changed --slow`.
TRIES = 3  # times that are kept, and that a test needs before it can count as slow
AGAIN = 1  # second. At most so much of the tests left out, by their least time, runs with a change for a new time.
CHANCE = 0.1  # of each to be drawn in one run, or a small change would run its one slow test every time
TIMES = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop/python-case-seconds.json"
PART = 10  # seconds. A test file that takes less isn't worth a second process.
# These read the whole repository, so no import tells when a change concerns them. They run whole with every change.
EVERYWHERE = ("factory/test_borders.py", "llm-dlc/tools/test_architecture.py", "verification/test_workflow_replay.py")


def times(path=TIMES):
    """{test file: {test: its last times}}"""
    try:
        known = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return {}
    if not isinstance(known, dict):
        return {}

    # This is a scheduling hint. An invalid sample must never suppress a test.
    def valid(samples):
        return (isinstance(samples, list) and 1 <= len(samples) <= TRIES
                and all(type(t) in (int, float) and 0 <= t < math.inf for t in samples))

    return {file: {key: values for key, values in tests.items() if valid(values)}
            for file, tests in known.items() if isinstance(tests, dict)}


def save(rows, path=TIMES):
    """Add the times of finished test files, ROWS as run_evidence records them."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        known = times(path)
        for row in rows:
            old = known.get(row["target"], {})
            took = {name(c["name"]): [*old.get(name(c["name"]), []), round(c["seconds"] + row["setup"].get(c["name"].rpartition(".")[0], 0), 3)][-TRIES:]
                    for c in row["cases"] if c["status"] == "passed"}
            known[row["target"]] = {**old, **took} if row["leftOut"] else took  # a whole run also tells what is gone
        run_evidence.save(path, known)


def texts(source):
    """Each test of a file with its own text, whatever its comments and layout."""
    return {f"{c.name}.{f.name}": ast.dump(f) for c in ast.walk(ast.parse(source)) if isinstance(c, ast.ClassDef)
            for f in c.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name.startswith("test")}


def rewritten(root, file, parents):
    """The tests of FILE whose text none of the revisions PARENTS has."""
    now = texts((root / file).read_text())
    for parent in parents:
        shown = subprocess.run(["jj", "--ignore-working-copy", "--quiet", "file", "show", "-r", parent, f'root:"{file}"'],
                               cwd=root, capture_output=True, text=True)
        before = {} if shown.returncode else texts(shown.stdout)
        now = {test: text for test, text in now.items() if before.get(test) != text}
    return set(now)


def only(runs, inventory, changed, parents, root, known):
    """RUNS without the tests over LIMIT, how many those are, and which run all the same for a new time, though never without a
    change. A file that has no other test isn't started."""
    names, kept, out = defaultdict(set), [], {}
    for row in inventory["python"]:
        names[row["file"]].add(row["name"])
    for label, *_ in runs:
        slow = {test for test, took in known.get(label, {}).items() if len(took) == TRIES and min(took) > LIMIT} if label not in EVERYWHERE else set()
        if slow and label in changed:
            try:
                slow -= rewritten(root, label, parents)
            except SyntaxError:
                slow = set()
        out[label] = slow
    room, again = AGAIN, []
    waiting = sorted((label, test) for label, slow in out.items() for test in slow & names[label]) if changed else []  # not one that is gone
    waiting = [one for one in waiting if random.random() < CHANCE]
    random.shuffle(waiting)
    for label, test in waiting:
        if (least := min(known[label][test])) <= room:
            room -= least
            out[label].remove(test)
            again.append(f"{label}::{test}")
    for label, argv, env, cwd in runs:
        slow = out[label]
        if label in changed or not names[label] or names[label] - slow:
            kept.append((label, argv, {**env, "ITL_TESTS_LEFT_OUT": "\n".join(sorted(slow))} if slow else env, cwd))
    return kept, sum(map(len, out.values())), again


def expected(run, known):
    """What each test in a run of one file should take."""
    left = set(run[2].get("ITL_TESTS_LEFT_OUT", "").split("\n"))
    return {test: min(took) for test, took in known.get(run[0], {}).items() if test not in left}


def share(seconds, jobs):
    """What a test file can take before it is worth dividing, if files of so many SECONDS run in JOBS processes. With less, the
    others would wait for it. With more, the parts would only cost time, as each has to start anew."""
    return max(PART, sum(seconds) / max(1, jobs))


def with_set_up(source):
    """The classes with a set-up for all their tests, also one from another class of the file."""
    classes = {c.name: c for c in ast.walk(ast.parse(source)) if isinstance(c, ast.ClassDef)}
    found = {name for name, c in classes.items() if any(getattr(f, "name", "") == "setUpClass" for f in c.body)}
    while more := {name for name, c in classes.items() if name not in found and found & {getattr(b, "id", "") for b in c.bases}}:
        found |= more
    return found


def parts(run, known, most):
    """The tests of one file in groups that can run side by side, each of about MOST seconds: for each its seconds, and what tells
    the test process its tests. Untimed tests follow their class if it has a set-up, otherwise they run in the first part."""
    label, _, env, root = run
    took = expected(run, known)
    if sum(took.values()) > most:
        try:
            whole = with_set_up((Path(root) / label).read_text())
        except (OSError, SyntaxError, ValueError):
            whole = set(test.rpartition(".")[0] for test in took)
        # Assign the whole class at discovery time, including new and previously skipped methods.
        pieces = defaultdict(float)
        for test, seconds in took.items():
            of = test.rpartition(".")[0]
            pieces[of + ".*" if of in whole else test] += seconds
        groups = [{} for _ in range(min(len(pieces), math.ceil(sum(took.values()) / most)))]
        for piece in sorted(pieces, key=pieces.get, reverse=True):
            min(groups, key=lambda group: sum(group.values()))[piece] = pieces[piece]
        # Times can round to zero and leave groups empty. An empty ONLY would run the whole file.
        first, *others = (group for group in groups if group)
        if others:
            elsewhere = {test for group in others for test in group}
            left = {*env.get("ITL_TESTS_LEFT_OUT", "").split("\n"), *elsewhere} - {""}
            return [(sum(first.values()), {"ITL_TESTS_LEFT_OUT": "\n".join(sorted(left))}),
                    *((sum(group.values()), {"ITL_TESTS_ONLY": "\n".join(sorted(group))}) for group in others)]
    return [(sum(took.values()), {})]
