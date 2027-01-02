"""Which tests are quick enough for every commit, by what each took on this machine the last three times.

A test's time includes its share of what its class and module set up. The import doesn't count: each file has once been imported in
a third of a second here, and on a busy machine the same import took up to 26. The least of the three times counts, because a busy
machine only adds to it. A test without three times runs, so one slow start doesn't put it out. All three can come from the
same busy hours, and a test left out gets no new time by itself. So a quick run for a change has one second for tests that are left
out but were quick once here, and each has a small chance of being drawn. It is back after one quick time. A test that was never quick
stays out, and so does one that takes over a second. A test whose own text has changed runs too.

    python3 build/checks/quick_tests.py    # once: learn from the recorded runs which tests were quick
"""
import ast
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import contextlib
from dataclasses import dataclass, field
import fcntl
import hashlib
import json
import math
import multiprocessing
import os
from pathlib import Path
import random
import re
import subprocess
import sys

_HERE = str(Path(__file__).resolve().parent)
_ROOT = str(Path(__file__).resolve().parents[2])
if __name__ == "__main__":
    if sys.path[:1] == [_HERE]:
        sys.path.pop(0)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)

from build.checks import run_evidence
from build.checks.unittest_evidence import name

LIMIT = 0.2  # seconds. A test that takes longer waits for `test_costs.py run --changed --slow`.
TRIES = 3  # times that are kept, and that a test needs before it can count as slow
AGAIN = 1  # second. At most so much of the tests left out that were quick once, by their least time, runs with a change for a new time.
CHANCE = 0.1  # of each to be drawn in one run, or a small change would run its one slow test every time
TIMES = Path("in-the-loop/python-case-seconds.json")
PART = 10  # seconds. A test file that takes less isn't worth a second process.
# These read the whole repository, so no import tells when a change concerns them. They run whole with every change.
EVERYWHERE = ("factory/test_borders.py", "llm-dlc/tools/test_architecture.py", "verification/test_workflow_replay.py")


def timing_path():
    """Resolve the active cache at the call, also when a caller redirects it after import."""
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / TIMES


@dataclass
class TimingProblems:
    reason: str = ""
    invalid: dict[str, dict | None] = field(default_factory=dict)  # None for an entire file's bucket
    timing_digest: str | None = None
    draw_source: str = "unused"


def _unique(pairs):
    """A repeated file or method key cannot choose between two different scheduling histories."""
    result = {}
    for key, value in pairs:
        result[key] = None if key in result else value
    return result


def _joined(earlier, own):
    """One history of a test from two places. Nobody knows their order in time. Three samples of its place here decide alone, and
    until then an earlier history that is slow stays slow."""
    if len(own) == TRIES:
        return own
    return earlier if len(earlier) == TRIES and min(earlier) > LIMIT else [*earlier, *own][-TRIES:]


def _here(root, files):
    """[(where it is now, the file)] for the recorded test FILES, those of an earlier place first. Other checkouts of
    this machine share the record, and a move can have reached some of them only."""
    found = [(run_evidence.recorded_path(root, file), file) for file in files]
    return sorted(found, key=lambda pair: pair[0] == pair[1])


def times(path=None, *, problems=None, root=None):
    """Validated {file: {test: samples}}. Record problems from this same read for quick selection. With ROOT, a test file that
    moved has its times where it lies in that checkout."""
    if problems is None:
        problems = TimingProblems()
    try:
        raw = (path or timing_path()).read_bytes()
    except FileNotFoundError:
        problems.reason = "missing"
        return {}
    except OSError:
        problems.reason = "unreadable"
        return {}
    problems.timing_digest = hashlib.sha256(raw).hexdigest()
    try:
        known = json.loads(raw, object_pairs_hook=_unique) if raw.strip() else {}
    except (ValueError, RecursionError):
        problems.reason = "invalid"
        return {}
    if not isinstance(known, dict) or not known:
        problems.reason = "empty" if known == {} else "invalid"
        return {}

    # This is a scheduling hint. An invalid sample must never suppress a test.
    def valid(samples):
        return (isinstance(samples, list) and 1 <= len(samples) <= TRIES
                and all(type(t) in (int, float) and 0 <= t < math.inf for t in samples))

    usable = {}
    for file, tests in known.items():
        if not isinstance(tests, dict):
            problems.invalid[file] = None
            continue
        usable[file] = {key: values for key, values in tests.items() if valid(values)}
        if rejected := tests.keys() - usable[file].keys():
            problems.invalid[file] = {key: tests[key] for key in rejected}
    if root is None:
        return usable
    now = {}
    for at, file in _here(root, usable):
        kept = now.setdefault(at, {})
        kept.update({test: _joined(kept.get(test, []), took) for test, took in usable[file].items()})
    damaged = {}
    for at, file in _here(root, problems.invalid):    # a file that can't be read at all outweighs single tests
        found = problems.invalid[file]
        damaged[at] = None if found is None or damaged.get(at, {}) is None else {**damaged.get(at, {}), **found}
    problems.invalid = damaged
    return now


def quick_once(path=None, *, problems=None, root=None):
    """{test file: its tests that once took at most LIMIT}, as `save` remembers them beside the times. ROOT as in `times`."""
    try:
        raw = (path or timing_path()).with_name("python-cases-once-quick.json").read_bytes()
    except OSError as error:
        if problems is not None:
            problems.draw_source = "absent" if isinstance(error, FileNotFoundError) else "unavailable"
        return {}
    if problems is not None:
        problems.draw_source = hashlib.sha256(raw).hexdigest()
    try:
        known = json.loads(raw)
    except (ValueError, RecursionError):
        return {}
    if not isinstance(known, dict):
        return {}
    once = {file: {test for test in tests if isinstance(test, str)} for file, tests in known.items() if isinstance(tests, list)}
    if root is None:
        return once
    now = defaultdict(set)
    for at, file in _here(root, once):
        now[at] |= once[file]
    return dict(now)


def remember(found, path=None):
    """Add the tests FOUND to be quick, {test file: tests}. The caller holds the lock of the times."""
    path = path or timing_path()
    once = quick_once(path)
    new = {file: tests | once.get(file, set()) for file, tests in found.items() if tests - once.get(file, set())}
    if new:
        run_evidence.save(path.with_name("python-cases-once-quick.json"), {file: sorted(tests) for file, tests in {**once, **new}.items()})


def seconds(row):
    """Comparable passes only. Focused subsets retain their actual setup charge in the receipt."""
    return {name(c["name"]): round(c["seconds"] + row["setup"].get(c["name"].rpartition(".")[0], 0), 3)
            for c in row["cases"] if c["status"] == "passed" and not c.get("partialClass")}


def save(rows, path=None):
    """Add the times of finished test files, ROWS as run_evidence records them."""
    path = path or timing_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        problems = TimingProblems()
        known = times(path, problems=problems)
        # One focused invocation cannot rebuild a missing or unreadable baseline.
        if problems.reason and any("--exact" in row.get("command", ()) for row in rows):
            return
        # Before the oldest times go. A new one is still there the next time.
        remember({file: {test for test, took in tests.items() if min(took) <= LIMIT} for file, tests in known.items()}, path)
        for row in rows:
            old = known.get(row["target"], {})
            took = {test: [*old.get(test, []), new][-TRIES:] for test, new in seconds(row).items()}
            if row["leftOut"] and not took:
                continue  # An excluded sample cannot establish even an empty file history.
            if not row["leftOut"]:
                # The complete roster tells us what disappeared. Only a pass replaces a sample.
                present = {name(case["name"]) for case in row["cases"]}
                old = {test: samples for test, samples in old.items() if test in present}
                if rejected := problems.invalid.get(row["target"]):
                    problems.invalid[row["target"]] = {test: samples for test, samples in rejected.items() if test in present}
            known[row["target"]] = {**old, **took}
        # Saving a different file must not turn damage into ordinary discovery.
        for file, rejected in problems.invalid.items():
            if rejected is None:
                known.setdefault(file, None)
            else:
                known[file] = {**rejected, **known[file]}
        run_evidence.save(path, known)


def quick_in(folder):
    """The quick tests of one recorded run, {test file: tests}"""
    found = defaultdict(set)
    for attempt in folder.glob("*/attempt.json"):
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError, AttributeError):  # an old or unfinished one
            row = json.loads(attempt.read_bytes())
            if row["target"].endswith(".py") and row["complete"]:
                found[row["target"]] |= {test for test, took in seconds(row).items() if took <= LIMIT}
    return found


def learn(path=None, jobs=1):
    """Remember what the recorded runs know of quick tests, for a machine whose tests went out before `save` did. How many there are now."""
    path = path or timing_path()
    folders, found = list(run_evidence.home().iterdir()), defaultdict(set)
    with ProcessPoolExecutor(jobs, multiprocessing.get_context("fork")) if jobs > 1 else contextlib.nullcontext() as pool:
        for one in pool.map(quick_in, folders, chunksize=20) if pool else map(quick_in, folders):
            for file, tests in one.items():
                found[file] |= tests
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        remember(found, path)
    return sum(map(len, quick_once(path).values()))


def texts(source):
    """Each test of a file with its own text, whatever its comments and layout."""
    return {f"{c.name}.{f.name}": ast.dump(f) for c in ast.walk(ast.parse(source)) if isinstance(c, ast.ClassDef)
            for f in c.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name.startswith("test")}


class ComparisonError(Exception):
    """An unresolved comparison could admit a slow method or hide a required edit."""


def rewritten(root, file, parents, candidates=None):
    """Only edits established against every parent. Any one match settles a method, even after a failed read."""
    try:
        now = texts((root / file).read_text())
    except (OSError, UnicodeError, RecursionError):
        raise ComparisonError(f"cannot read current source of {json.dumps(file)}") from None
    if candidates is not None:
        now = {test: now[test] for test in candidates & now.keys()}
    problem = None if parents else "no comparison revision"
    for parent in parents:
        if not now:
            break
        try:
            for place in run_evidence.recorded_places(file):    # the commit that moves a test doesn't edit it
                shown = subprocess.run(["jj", "--ignore-working-copy", "--quiet", "file", "show", "-r", parent,
                                        f"root:{json.dumps(place, ensure_ascii=False)}"],
                                       cwd=root, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
                if not shown.returncode:
                    break
            if shown.returncode:
                # An absent path and an unreadable revision can both fail file show.
                if _new_files(root, {file}, [parent]) != {file}:
                    problem = f"cannot read source at {json.dumps(parent)}"
                continue
            before = texts(shown.stdout)
        except UnicodeError:
            problem = f"cannot decode source at {json.dumps(parent)}"
            continue
        except (OSError, subprocess.SubprocessError):
            problem = f"cannot read source at {json.dumps(parent)}"
            continue
        except (SyntaxError, ValueError, RecursionError):
            problem = f"cannot parse source at {json.dumps(parent)}"
            continue
        now = {test: text for test, text in now.items() if before.get(test) != text}
    if now and problem:
        raise ComparisonError(f"{json.dumps(file)} · {problem} · {len(now)} slow method(s) still need comparison")
    return set(now)


def _new_files(root, files, parents):
    """A file can already be registered in this edit. None means the base could not be checked."""
    if not files or not (root / ".jj").exists():
        return set()
    try:
        places = {file: run_evidence.recorded_places(file) for file in files}    # a moved file isn't new
        for parent in parents or ("@-",):
            asked = {place for file in files for place in places[file]}
            listing = subprocess.run(["jj", "--ignore-working-copy", "--quiet", "file", "list", "-r", parent,
                                      "-T", 'path ++ "\\0"', *(f"root:{json.dumps(f, ensure_ascii=False)}" for f in sorted(asked))],
                                     cwd=root, capture_output=True, text=True)
            if listing.returncode:
                return None
            paths = listing.stdout.split("\0")
            if paths.pop() or not set(paths) <= asked:
                return None
            files = {file for file in files if not set(paths).intersection(places[file])}
            if not files:
                break
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return None
    return files


def _all_skipped(path, names, env):
    """Recognize plain unittest skips and simple environment opt-ins without importing the suite."""
    def skipped(node):
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call) or not decorator.args:
                continue
            which = ast.unparse(decorator.func)
            if which == "unittest.skip":
                return True
            condition = decorator.args[0]
            if (which == "unittest.skipUnless" and isinstance(condition, ast.Call)
                    and ast.unparse(condition.func) == "os.environ.get" and len(condition.args) == 1 and not condition.keywords
                    and isinstance(condition.args[0], ast.Constant) and isinstance(condition.args[0].value, str)):
                key = condition.args[0].value
                if not env.get(key, os.environ.get(key)):
                    return True
        return False

    try:
        tree = ast.parse(path.read_text())
        return bool(names) and names <= {f"{c.name}.{m.name}" for c in tree.body if isinstance(c, ast.ClassDef)
                                         for m in c.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                                         and (skipped(c) or skipped(m))}
    except (OSError, SyntaxError, ValueError, RecursionError):
        return False


def _default(row):
    return row.get("tier", "unit") in ("unit", "tool") or row.get("tier") == "proof" and row.get("retier") == "pending"


def timing_stop(runs, registered, discovered, known, problems, root, direct, parents, *, whole=None):
    """Check the same samples that only() will filter. Never count other files, tiers or discovery markers."""
    whole = EVERYWHERE if whole is None else whole
    reached = {label: env for label, _, env, _ in runs if label.endswith(".py") and label not in whole}
    candidates = {}
    for row in registered:
        file = row["file"]
        if file in reached and _default(row):
            names = candidates.setdefault(file, set())
            if row["name"]:
                names.add(row["name"])
    # If an existing suite is missing from the register, discovery alone doesn't prove it new.
    if (root / ".jj").exists():
        unregistered = reached.keys() - {r["file"] for r in registered}
        for row in discovered:
            if row["file"] in unregistered:
                names = candidates.setdefault(row["file"], set())
                if row["name"]:
                    names.add(row["name"])
    covered, damaged, affected = set(), set(), {}
    for file, names in candidates.items():
        only = set(reached[file].get("ITL_TESTS_ONLY", "").splitlines())
        target = names & only if only else names
        timed = names & known.get(file, {}).keys()
        bad = problems.invalid.get(file, {})
        if bad is None or bad.keys() & target or (not timed and bad.keys() & names):
            damaged.add(file)
        elif timed:
            covered.add(file)
            continue
        elif known.get(file) == {} and file not in problems.invalid and _all_skipped(root / file, target, reached[file]):
            # A completed suite with every test skipped records {}. It supplies no times for other suites.
            continue
        affected[file] = target - timed
    if not affected:
        return None
    direct = candidates.keys() & set(direct)
    new = _new_files(root, direct, parents)
    for file in new or ():
        affected.pop(file, None)
    # A newly committed suite can still be unseen in this cache. A timing from a new file alone
    # cannot vouch for an established selection, nor can a file whose base we failed to read.
    unresolved = {r["file"] for rows in (registered, discovered) for r in rows if r["file"] in affected and not r["name"]}
    if covered - (direct if new is None else new):
        for file in affected.keys() - known.keys() - damaged - unresolved:
            del affected[file]
    if not affected:
        return None
    reason = problems.reason or ("invalid" if damaged & affected.keys() else "no usable")
    summary = (f"Quick tests stopped before launch · {reason} timing history · {len(affected)} affected Python file(s) · "
               f"estimated {sum(map(len, affected.values()))} known methods without usable timings · "
               f"unresolved discovery in {len(unresolved)} file(s)")
    guidance = (f"Supply an already permitted timing-only baseline at {TIMES} under the selected cache and preview again with --dry-run. "
                "Otherwise report the block. Keep the assignment's restrictions on any separately permitted --dry-run.")
    return "\n".join([summary, guidance, *timing_gaps(affected, unresolved, problems)])


def timing_gaps(affected, unresolved, problems):
    """Only the affected candidates of this request. Never enumerate arbitrary keys or values from the cache."""
    for file in sorted(affected):
        bad = problems.invalid.get(file, {})
        for name in sorted(affected[file]):
            selector = f"{file}::{name}"
            if len(selector) > 512 or not PYTHON_SELECTOR.fullmatch(selector):
                selector = "identity unavailable"
            reason = problems.reason or ("invalid" if bad is None or name in bad else "no usable sample")
            yield f"  Timing gap · {selector} · {reason}"
        if file in unresolved:
            shown = file if len(file) <= 512 and PYTHON_FILE.fullmatch(file) else "identity unavailable"
            yield f"  Timing gap · {shown} · discovery incomplete"


def scope_digest(files, changed, tests, reached, rosters):
    """Identify the request before filtering, including targets the timing filter removed entirely."""
    targets = []
    for label, argv, *_ in reached:
        # Cargo can reach a subset of binaries under one label. Leave out paths to tools,
        # worker settings and the environment, which need not agree between checkouts.
        binaries = []
        if argv[:2] == ["cargo", "test"]:
            binaries = sorted({arg for flag, arg in zip(argv, argv[1:]) if flag == "--test"})
        targets.append((label, binaries))
    scope = dict(files=sorted(set(files)) if files else None, changed=sorted(set(changed or ())),
                 tests=sorted(set(tests)), targets=sorted(targets), rosters=sorted(rosters))
    return hashlib.sha256(json.dumps(scope, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def request(problems, parents, files, only, tests, quick_only, no_slow_exceptions, *, changed, reached, rosters):
    """Compare preview with launch without copying private arguments or rereading either cache."""
    policy = "no-slow-exceptions" if no_slow_exceptions else "quick-only" if quick_only else "ordinary"
    bases = [] if files else list(parents)
    if not files and (not bases or not all(re.fullmatch("[0-9a-f]{40}(?:[0-9a-f]{24})?", p) for p in bases)):
        bases = None  # Never resolve a moving revset a second time or store it as a commit.
    return dict(policy=policy, bases=bases, only=only, rustTestFilter=bool(tests),
                scopeSha256=scope_digest(files, changed, tests, reached, rosters),
                timingSha256=problems.timing_digest, drawSource=problems.draw_source)


def roster(rows, files):
    """Order the registered identities of each reached file. Discovery markers never identify a method."""
    groups = defaultdict(list)
    for row in rows:
        if row.get("file") in files and row.get("name"):
            groups[row["file"]].append((row["name"], row.get("tier"), row.get("retier") == "pending"))
    for file, methods in groups.items():
        # Reordering the register is harmless. A change of identity, tier or membership must not shift a slot.
        ordered = sorted(methods, key=lambda entry: entry[0])
        key = hashlib.sha256(json.dumps([file, ordered], separators=(",", ":")).encode()).hexdigest()
        yield file, key, [name for name, _, _ in ordered]


def _selection(rows, out, edited, again, known):
    """Record only what the filter saw, before the worker divides any file or updates the timings."""
    drawn = set(again)
    files = {}
    for file, key, methods in roster(rows, out):
        choices = []
        for method in methods:
            times = known.get(file, {}).get(method, ())
            if method in out[file]:
                why = "filtered"
            elif f"{file}::{method}" in drawn:
                why = "drawn"
            elif file in EVERYWHERE:
                why = "unconditional"
            elif method in edited.get(file, ()):
                why = "edited"
            elif len(times) == TRIES and min(times) > LIMIT:
                why = "unknown"  # the source did not parse
            else:
                why = "timing"
            choices.append([why, len(times), min(times, default=None)])
        files[key] = choices
    return dict(version=1, limit=LIMIT, tries=TRIES, drawCount=len(again), files=files)


def only(runs, inventory, changed, parents, root, known, once, *, record=None, filtered=None):
    """Return the retained runs, the number of filtered timing names and the actual draw.
    RECORD pairs the inventory size before discovery with the destination for private selection facts.
    FILTERED receives the final names and timing minima for display, including files with no remaining tests."""
    names, other_tiers, kept, out = defaultdict(set), defaultdict(set), [], {}
    for row in inventory["python"]:
        names[row["file"]].add(row["name"])
        if not _default(row):
            other_tiers[row["file"]].add(row["name"])
    edited = {}
    for label, *_ in runs:
        slow = {test for test, took in known.get(label, {}).items() if len(took) == TRIES and min(took) > LIMIT} if label not in EVERYWHERE else set()
        if slow and label in changed:
            try:
                edited[label] = rewritten(root, label, parents, slow - other_tiers[label])
                slow -= edited[label]
            except SyntaxError:  # The current file must still report its own import error.
                slow = set()
        out[label] = slow
    room, again = AGAIN, []
    waiting = sorted((label, test) for label, slow in out.items() for test in slow & names[label] & once.get(label, set())) if changed else []  # not one that is gone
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
    if record is not None:
        registered, destination = record
        destination.update(_selection(inventory["python"][:registered], out, edited, again, known))
    if filtered is not None:
        filtered.update({(file, method): min(known[file][method]) for file, methods in out.items() for method in methods})
    return kept, sum(map(len, out.values())), again


OMISSION_GROUPS = ("default tier", "other tier", "duplicate", "ambiguous", "discovered only", "unmatched")
REFUSED = "  Refused selection · "
PYTHON_FILE = re.compile(r"(?:[A-Za-z0-9_][A-Za-z0-9_.-]*/)*[A-Za-z0-9_][A-Za-z0-9_.-]*\.py", re.ASCII)
PYTHON_SELECTOR = re.compile(PYTHON_FILE.pattern + r"::[A-Za-z_]\w*\.[A-Za-z_]\w*", re.ASCII)


def recorded_draw(selection):
    """Project a complete ordered draw, including an empty one. Never print a partial or nonlocal identity."""
    draw, count = selection.get("draw"), selection.get("drawCount")
    if (type(count) is int and isinstance(draw, list) and len(draw) == count
            and all(isinstance(s, str) and len(s) <= 512 and PYTHON_SELECTOR.fullmatch(s) for s in draw)
            and len(set(draw)) == count):
        return draw


def refused_selection(selection, scope):
    """A diagnostic only. A refused request has no run or attachment, even when the selector finished."""
    counts = {kind: len(rows) for kind, rows in selection["omissions"].items()}
    return REFUSED + json.dumps(dict(scope=scope, request=selection["request"], drawCount=selection["drawCount"],
                                     draw=recorded_draw(selection), omissionCounts=counts))


def omission_groups(filtered, registered, discovered):
    """Freeze the post-draw partition while even unmatched and wholly filtered names are available."""
    matches = defaultdict(list)
    for row in registered:
        key = row.get("file"), row.get("name")
        if key in filtered and key[1]:
            matches[key].append(row)
    extra = {(r["file"], r["name"]) for r in discovered if r["name"]}
    groups = {kind: [] for kind in OMISSION_GROUPS}
    for key in sorted(filtered):
        entries = matches.get(key, ())
        if not entries:
            group = "discovered only" if key in extra else "unmatched"
        elif len(entries) != 1:
            group = "duplicate"
        elif entries[0].get("tier") not in ("unit", "tool", "proof", "timing"):
            group = "ambiguous"
        else:
            group = "default tier" if _default(entries[0]) else "other tier"
        groups[group].append(list(key))
    return groups


def omissions(filtered, partition, guards, named):
    """Explain this selection without doing discovery again or changing the filter."""
    groups = {kind: len(pairs) for kind, pairs in partition.items()}
    uncertain = defaultdict(list)
    for kind in ("ambiguous", "duplicate", "discovered only", "unmatched"):
        for file, method in partition[kind]:
            uncertain["ambiguous" if kind == "duplicate" else kind, file].append(method)
    total = len(filtered)
    if groups["default tier"] == total:
        # Keep the familiar line for a clean register, qualifying exactly what matched.
        where = "out" if named else "for --slow"
        summary = f"by default-tier registration, {total} tests that take over {LIMIT} s are left {where}"
    else:
        summary = (f"{total} timing names above {LIMIT} s · {groups['default tier']} default-tier registrations"
                   f" · {groups['other tier']} other tier · {groups['ambiguous'] + groups['duplicate']} ambiguous"
                   f" · {groups['discovered only']} discovered only · {groups['unmatched']} unmatched (possibly stale)"
                   f" · {groups['duplicate']} of the ambiguous names have duplicate registrations")
    yield f"  Quick filter · {summary} · runtime membership unverified"
    for (reason, file), names in sorted(uncertain.items()):
        yield f"  Quick filter detail · {reason} · {ascii(file)} · " + ", ".join(map(ascii, names))

    # One guard can cover several records. A missing comparison cannot establish zero omissions.
    if guards is None:
        yield "  Filtered Python guards · unknown (no comparison)"
        return
    guards_out = set()
    links = 0
    for guard in guards:
        file, _, method = guard["selector"].partition("::")
        if file.endswith(".py") and guard["status"] == "time filter":
            guards_out.add((file, method))
            links += 1
    if not guards_out:
        yield "  Filtered Python guards · none in the comparison"
        return
    above = sorted({key[0] for key in guards_out & filtered.keys() if filtered[key] > 1})
    missing = len(guards_out - filtered.keys())
    files = ", ".join(map(ascii, above)) or ("unknown" if missing else "none")
    gap = f" · {missing} without timing evidence" if missing else ""
    yield (f"  Filtered Python guards · {len(guards_out)} distinct selectors · {links} links"
           f" · at a hypothetical 1 s, files still missing a guard by recorded minimum · {files}{gap}")


def expected(run, known):
    """What each test in a run of one file should take."""
    left = set(run[2].get("ITL_TESTS_LEFT_OUT", "").split("\n"))
    times = known.get(run[0], {})
    if "--exact" in run[1]:
        names = run[2]["ITL_TESTS_ONLY"].splitlines()
        if not names or not all(names):
            raise ValueError("empty focused selection")
        return {test: min(times.get(test, [0])) for test in names}
    return {test: min(took) for test, took in times.items() if test not in left}


# The three suites specified for separate reporting. Adding a file to EVERYWHERE must not move it
# into this group. A whole file explicitly named at the command line is a different choice too.
_WHOLE_GROUP = ("factory/test_borders.py", "llm-dlc/tools/test_architecture.py", "verification/test_workflow_replay.py")


def automatic_whole(files):
    """Only automatic inclusion of the three named suites gets the quick-only exception."""
    return set() if files else set(_WHOLE_GROUP).intersection(EVERYWHERE)


def quick_only_stop(root, runs, registered, known, again, whole, *, named=False):
    """Check the final worker exclusions, before splitting files. Do not change the plan or consult another draw."""
    from build.checks import cost_inventory

    candidates, focused = {}, set()
    for file, _, env, _ in runs:
        if file.endswith(".py") and file not in whole:
            left = set(env.get("ITL_TESTS_LEFT_OUT", "").split("\n"))
            only = set(env.get("ITL_TESTS_ONLY", "").splitlines())
            if only:
                focused.add(file)
            high = {name: min(times) for name, times in known.get(file, {}).items()
                    if name not in left and (not only or name in only) and len(times) == TRIES and min(times) > LIMIT}
            if high:
                candidates[file] = high
    if not candidates:
        return None
    rows = defaultdict(list)
    for row in registered:
        if row["file"] in candidates:
            rows[row["file"], row["name"]].append(row)
    problems = []
    for file, high in candidates.items():
        relative = Path(file)
        local = not relative.is_absolute() and ".." not in relative.parts
        try:
            if not local or (root / file).resolve() != root.resolve() / file:
                raise ValueError
            mod = cost_inventory.PyModule(root / file)
            current = {}
            for cls, node, name, method, methods in cost_inventory.python_cases(mod, root):
                tag = cost_inventory.cost_tag(method)
                source = methods[name][0] if tag else mod
                imported = source.imports.get("cost") in [(module, "cost") for module in ("cost_tier", "lib.tools.cost_tier", "build.checks.cost_tier")]
                current[f"{cls}.{name}"] = (tag or cost_inventory.cost_tag(node)) if imported else None
            dynamic = "load_tests" in mod.funcs
        except (OSError, SyntaxError, ValueError, RuntimeError):
            current, dynamic = {}, True
        for name, least in sorted(high.items()):
            entries = rows[file, name]
            if dynamic:
                reason = "uncertain discovery"
            elif name not in current and not entries and current:
                continue  # Only an old timing name, absent from both the register and the source.
            elif name not in current:
                reason = "uncertain membership"
            elif len(entries) != 1:
                reason = "uncertain tier · " + ("duplicate registration" if entries else "unregistered")
            elif entries[0].get("tier") not in ("unit", "tool", "proof", "timing"):
                reason = "uncertain tier · unknown registration"
            elif not _default(entries[0]):
                if current[name] == entries[0]["tier"]:
                    continue  # A draw can still be skipped by the worker's cost decorator.
                reason = "uncertain tier · source and registration disagree"
            else:
                why = ("focused selection" if file in focused else "drawn" if f"{file}::{name}" in again
                       else "named whole suite" if named and file in _WHOLE_GROUP
                       else "automatic suite under --no-slow-exceptions" if file in _WHOLE_GROUP
                       else "other whole suite" if file in EVERYWHERE else "edited")
                reason = "slow Python method · " + why
            method = name if name.count(".") == 1 and all(s.isidentifier() for s in name.split(".")) else "?"
            identity = json.dumps(f"{file if local else '?'}::{method}")
            problems.append(f"{reason} {identity} · minimum {least} s in {TRIES}")
    if problems:
        return "\n".join([f"Quick tests stopped before launch · --quick-only · {problems[0]}",
                          "Choose an eligible member. A focused check has no draw." if focused else
                          "Check the selection and timing evidence. A preview has its own draw.",
                          *(f"  Quick-only detail · {p}" for p in problems[1:])])
    return None


def _preview_rows(root, runs, rows, choices, known, scope):
    """Describe only retained files, before any division among workers. Never run discovery code."""
    from build.checks import cost_inventory

    kept = {f: env for f, _, env, _ in runs if f.endswith(".py")}
    registered = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row.get("file") in kept and row.get("name"):
            registered[row["file"]][row["name"]].append(row)
    for file, env in kept.items():
        skip = set(env.get("ITL_TESTS_LEFT_OUT", "").splitlines())
        methods = registered[file]
        # The register alone misses new definitions. Conversely a stale time alone names no selected method.
        try:
            mod = cost_inventory.PyModule(root / file)
            current = {f"{cls}.{name}" for cls, _, name, *_ in cost_inventory.python_cases(mod, root)}
            incomplete = "load_tests" in mod.funcs or not current
        except (OSError, ValueError, SyntaxError, RecursionError):
            current, incomplete = set(), True
        if incomplete:
            yield file, "discovery incomplete", None, None, None, None
        for name in sorted((current | methods.keys()) - skip):
            entries = methods.get(name, [])
            if not entries:
                gap = "unregistered"
            elif len(entries) != 1 or name not in current:
                gap = "membership uncertain"
            elif entries[0].get("tier") not in ("unit", "tool", "proof", "timing"):
                gap = "tier unknown"
            else:
                gap = ""
            if entries:
                why, count, least = choices[file][name]
            else:
                samples = known.get(file, {}).get(name, ())
                why, count, least = "unknown", len(samples), min(samples, default=None)
            if why == "unconditional" or file in EVERYWHERE:
                why = ("named whole suite" if scope == "files-quick" else
                       "automatic whole suite" if file in _WHOLE_GROUP else "other whole suite")
            elif why == "timing":
                why = "not filtered"
            tier = "unknown" if gap else "quick" if _default(entries[0]) else "other tier"
            yield file + "::" + name, gap, count, least, why, tier


def show_preview(root, reached, runs, rows, selection, known, once, scope, python_jobs):
    """A bounded summary and the full numbered details from this same draw, on stdout only."""
    choices, possible = {}, 0
    for file, key, names in roster(rows, {r[0] for r in reached}):
        choices[file] = dict(zip(names, selection["files"][key], strict=True))
        # Even a wholly filtered file can return on another draw. Count registrations that fit
        # individually in the budget on identical inputs. Do not simulate another invocation.
        for method in once.get(file, ()):
            if method in choices[file]:
                why, _, least = choices[file][method]
                possible += why == "filtered" and least <= AGAIN
    counts, details = Counter(), []
    for selector, gap, count, least, why, tier in _preview_rows(root, runs, rows, choices, known, scope):
        if count is None:
            counts["incomplete"] += 1
            details.append((0, selector, gap))
            continue
        if count < TRIES:
            speed = "short" if count else "missing"
        else:
            speed = "high" if least > LIMIT else "boundary" if least == LIMIT else "within"
        counts[speed] += 1
        if gap:
            counts["incomplete"] += 1
        if tier == "other tier":
            counts["skips"] += 1
        if speed == "high":
            group = ("uncertain" if gap else "other tier" if tier == "other tier" else
                     "automatic" if why == "automatic whole suite" else "other")
            counts[group] += 1
        if speed == "within" and not gap and tier == "quick":
            continue
        timing = f"minimum {least} s in {count}" if count else "no usable samples"
        detail = " · ".join(filter(None, (speed, timing, why, gap or ("other tier skip" if tier == "other tier" else ""))))
        details.append((0 if gap or speed == "high" else 1, selector, detail))
    draw = ("Named files have no draw." if scope == "files-quick" else
            f"A later run can redraw. With the same inputs, {possible} filtered registration{'s' if possible != 1 else ''} could be drawn.")
    coverage = f"incomplete ({counts['incomplete']} gaps)" if counts["incomplete"] else "no gaps found"
    print(f"Quick Python preview · {scope} · {counts['high']} above {LIMIT} s in all {TRIES} samples")
    print("  Quick request · " + json.dumps(selection["request"], sort_keys=True))
    print(f"  Python worker limit · {max(1, python_jobs)}")
    print(f"  High · {counts['automatic']} automatic in the three whole suites · {counts['other']} other quick inclusions"
          f" · {counts['other tier']} other-tier skips · {counts['uncertain']} uncertain")
    print(f"  Timing · {counts['boundary']} at boundary · {counts['short']} short · {counts['missing']} missing"
          f" · {counts['within']} within · {counts['skips']} other-tier skips across all histories")
    print(f"  Static discovery · {coverage} · {len(details)} numbered details in this output. Fewer means a truncated view.")
    print(f"  {draw} No execution or permission is established.")
    for i, (_, selector, description) in enumerate(sorted(details), 1):
        if not selector.isprintable():
            selector = ascii(selector)
        print(f"  Preview {i}/{len(details)} · {selector} · {description}")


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
        if others and "--exact" in run[1]:
            # Keep class setup together, but expand only within the requested methods.
            return [(sum(group.values()), {"ITL_TESTS_ONLY": "\n".join(
                test for test in took if test in group or test.rpartition(".")[0] + ".*" in group)})
                    for group in (first, *others)]
        if others:
            elsewhere = {test for group in others for test in group}
            left = {*env.get("ITL_TESTS_LEFT_OUT", "").split("\n"), *elsewhere} - {""}
            return [(sum(first.values()), {"ITL_TESTS_LEFT_OUT": "\n".join(sorted(left))}),
                    *((sum(group.values()), {"ITL_TESTS_ONLY": "\n".join(sorted(group))}) for group in others)]
    return [(sum(took.values()), {})]


if __name__ == "__main__":
    print(f"{learn(jobs=8)} tests were once quick on this machine")
