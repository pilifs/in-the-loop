#!/usr/bin/env python3
"""What each test costs: its time, CPU, peak memory, and the tools it spawns.

`measure` runs lib/'s Rust suite, ignored tests included, and every Python suite. Past jobs put that at about
3 hours, so it is queued as a pipeline job (lib/README.md's Tests section has the command), never run inline.
`run` and `estimate` also cover the independent engine/ or core/engine/ workspace.

    python3 lib/tools/test_costs.py measure --out DIR      # writes DIR's raw files and DIR/inventory.json
    python3 lib/tools/test_costs.py inventory DIR          # rewrite lib/tests/costs.json from DIR's raw files
    python3 lib/tools/test_costs.py estimate               # write lib/tests/costs.json from past runs, running nothing
    python3 lib/tools/test_costs.py estimate --reuse       # reuse unchanged source analysis for a working inventory
    python3 lib/tools/test_costs.py shadow REV             # compare a private view with a fresh estimate at a Git commit
    python3 lib/tools/test_costs.py tag FILE ...           # give FILE's tests the tier tag their row asks for
    python3 lib/tools/test_costs.py run --changed          # before a commit: the quick tests of what changed, and replays
    python3 lib/tools/test_costs.py run FILE ...           # the quick tests of these Python test files, whatever changed
    python3 lib/tools/test_costs.py run [--tier unit]      # the default run (or the unit tier alone), Rust and Python
    python3 lib/tools/test_costs.py run --tier proof       # the proof tier: a pipeline job, never inline
    python3 lib/tools/test_costs.py lint                   # the tier tags, the sources and the inventory agree
    python3 lib/tools/test_costs.py watch -- CMD ...       # nextest's wrapper: run one test, record what it cost
    python3 lib/tools/test_costs.py python FILE [--out F]  # run an isolated file, optionally recording each test

How it measures:
- Rust, under cargo-nextest (lib/tools/install-nextest.sh), one process per test. The tests without `#[ignore]` run in
  the debug profile, as a plain `cargo test` does; the ignored ones in release, as their pipeline jobs do. Each test's
  time and outcome come from nextest's JUnit output. The wrapper (`watch`, set in lib/.config/nextest.toml) adds its
  CPU time and peak memory from wait4, and the processes it spawned, sampled from /proc every 20 ms, so a process that
  lives less than that may be missed. Tests of one binary run one at a time, because several share a fixture
  directory under target/tmp; binaries run side by side. A test's time therefore includes its fixtures' setup, which
  a plain `cargo test` pays once per binary.
- A plain `cargo test`, debug, after `cargo test --no-run`: the default run's wall time and each binary's time, the
  baseline for the default run's budget.
- Python: each `test_*.py` file in its own process, as `python3 FILE` runs it (a file in a package is imported as part
  of it), one test at a time, timing each test the way `unittest --durations` does and sampling its processes the
  same way.

Tiers (decision 1 of the brief): unit has no subprocess and runs under 1 s; tool runs under 10 s and 1 GB; proof
spawns JBMC or TLC, or goes over the tool tier's limits.
"""
import argparse
import atexit
import contextlib
import functools
import gc
import hashlib
import importlib
import json
import os
import tempfile
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
_ROOT = str(Path(__file__).resolve().parents[2])
if __name__ == "__main__":
    if sys.path[:1] == [_HERE]:
        sys.path.pop(0)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/tools"))
from build.checks import cost_observations, quick_tests, run_evidence, rust_test_run, unittest_evidence
from factory.base import area_map, layout, person

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "lib"
INVENTORY = LIB / "tests" / "costs.json"
POLL_S = 0.02
UNIT_S, TOOL_S, TOOL_MB = 1.0, 10.0, 1024
PROOF_TOOLS = {"jbmc", "tlc", "cbmc"}
INTERPRETERS = re.compile(r"^(?:sh|bash|dash|python3?(?:\.\d+)?|perl)$")
SKIP_DIRS = {"target", ".state", "traces", "node_modules", ".git", ".jj"}


# --- sampling a process tree --------------------------------------------------------------------------------------

def _ppid(pid):
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return None
    return int(stat[stat.rindex(")") + 2:].split()[1])


def _rss_mb(pid):
    try:
        return int(Path(f"/proc/{pid}/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20
    except (OSError, IndexError, ValueError):
        return 0.0


def tool_name(exe, argv):
    """What a spawned process is, by its executable and arguments: `jbmc`, `javac`, `java`, `tlc`, `jvmcontract`, or
    an interpreter with its script (`sh jbmc-stand-in`)."""
    # argv[0] before the executable: /proc/PID/exe resolves links (Ubuntu's `sleep` is `gnusleep`), and a script's
    # exe is its interpreter, which argv[0] names too.
    name = os.path.basename(argv[0] if argv else exe or "") or "?"
    if name.startswith("java") and name not in ("javac",) and any("tla2tools" in a or a.startswith("tlc2.") for a in argv):
        return "tlc"
    if INTERPRETERS.match(name):
        script = next((a for a in argv[1:] if not a.startswith("-")), None)
        if script and os.path.basename(script) == "tlc":
            return "tlc"
        return f"{name} {os.path.basename(script)}" if script else name
    return name


def _describe(pid):
    try:
        exe = os.readlink(f"/proc/{pid}/exe")
    except OSError:
        exe = None
    try:
        argv = [a.decode(errors="replace") for a in Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0") if a]
    except OSError:
        argv = []
    return tool_name(exe, argv)


class Tree:
    """The descendants of a root process, sampled: each new one's name, and the peak of their summed RSS."""

    def __init__(self, root, include_root):
        self.root, self.include_root = root, include_root
        self.members = {root}
        self.seen = set()
        self.names = {}
        self.spawned = {}
        self.peak_mb = 0.0

    def poll(self):
        try:
            pids = {int(p) for p in os.listdir("/proc") if p.isdigit()}
        except OSError:
            return
        new = sorted(pids - self.seen)
        self.seen = pids
        self.members &= pids | {self.root}
        added = True
        while added and new:
            added = False
            for pid in list(new):
                if _ppid(pid) in self.members:
                    self.members.add(pid)
                    new.remove(pid)
                    added = True
                    self.names[pid] = None
        # fork can be sampled before exec: attribute each new child to the last executable actually seen.
        for pid in list(self.names):
            if pid not in self.members:
                del self.names[pid]
                continue
            name = _describe(pid)
            old = self.names[pid]
            if name != "?" and old != name:
                if old is not None:
                    self.spawned[old] -= 1
                    if not self.spawned[old]:
                        del self.spawned[old]
                self.spawned[name] = self.spawned.get(name, 0) + 1
                self.names[pid] = name
        rss = sum(_rss_mb(p) for p in self.members if p != self.root or self.include_root)
        self.peak_mb = max(self.peak_mb, rss)

    def take(self):
        """What was spawned and the peak since the last take, then start again."""
        out = (dict(sorted(self.spawned.items())), round(self.peak_mb, 1))
        self.spawned, self.peak_mb, self.names = {}, 0.0, {}
        return out


# --- watch: nextest's wrapper ---------------------------------------------------------------------------------------

def watch(argv, out_dir=None):
    """Run one test's command, wait for it with wait4, and write what it cost to $TEST_COSTS_DIR/PID.json."""
    out_dir = out_dir or os.environ.get("TEST_COSTS_DIR")
    start = time.monotonic()
    env = _measured_env()
    # posix_spawnp looks a name up on this process's PATH, which has no guards when nobody's run started the wrapper.
    pid = os.posix_spawnp(shutil.which(argv[0], path=env["PATH"]) or argv[0], argv, env)
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, lambda s, _f: os.kill(pid, s))
    tree = Tree(pid, include_root=True)
    while True:
        done, status, usage = os.wait4(pid, os.WNOHANG)
        if done:
            break
        tree.poll()
        time.sleep(POLL_S)
    wall = time.monotonic() - start
    spawned, peak = tree.take()
    if out_dir:
        record = {"binary": os.environ.get("NEXTEST_BINARY_ID"), "name": os.environ.get("NEXTEST_TEST_NAME"),
                  "profile": os.environ.get("NEXTEST_PROFILE"), "build_profile": os.environ.get("TEST_COSTS_BUILD_PROFILE"),
                  "attempt": os.environ.get("NEXTEST_ATTEMPT"),
                  "wall_s": round(wall, 3), "cpu_s": round(usage.ru_utime + usage.ru_stime, 3),
                  "max_rss_mb": round(usage.ru_maxrss / 1024, 1), "tree_peak_mb": peak, "spawned": spawned,
                  "exit": os.waitstatus_to_exitcode(status)}
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        (Path(out_dir) / f"{os.getpid()}.json").write_text(json.dumps(record) + "\n")
    code = os.waitstatus_to_exitcode(status)
    if code < 0:
        signal.signal(-code, signal.SIG_DFL)
        os.kill(os.getpid(), -code)
    return code


# --- python: one test file, test by test -------------------------------------------------------------------------

def _module_for(path):
    """The directory to put on sys.path and the module name, as `python3 FILE` or `unittest discover -t` would."""
    path = path.resolve()
    if path.parent.parts[-2:] == ("build", "checks"):
        # Its neighbours go by the bare names that lib/tools keeps. On the search path this folder would load them a second time.
        top = path.parents[2]
        return top, top / "lib/tools", "build.checks." + path.stem
    parts, top = [path.stem], path.parent
    while (top / "__init__.py").exists():
        parts.insert(0, top.name)
        top = top.parent
    return top, path.parent, ".".join(parts)


class _Sampler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.tree, self.lock, self.stop = Tree(os.getpid(), include_root=False), threading.Lock(), threading.Event()

    def run(self):
        while not self.stop.is_set():
            with self.lock:
                self.tree.poll()
            time.sleep(POLL_S)

    def take(self):
        with self.lock:
            self.tree.poll()
            return self.tree.take()


class _Recorder(unittest_evidence.CaseResult):
    def __init__(self, *args, sampler, records, **kwargs):
        super().__init__(*args, **kwargs)
        self.sampler, self.records = sampler, records

    def startTest(self, test):
        self.sampler.take()
        self._t = (time.perf_counter(), time.process_time(), os.times())
        super().startTest(test)

    def stopTest(self, test):
        outcome = self.current["status"]
        super().stopTest(test)
        if isinstance(test, unittest.loader._FailedTest):
            return
        wall0, cpu0, times0 = self._t
        times1 = os.times()
        children = (times1.children_user - times0.children_user) + (times1.children_system - times0.children_system)
        spawned, peak = self.sampler.take()
        self.records.append({"name": test.id(), "wall_s": round(time.perf_counter() - wall0, 3),
                             "cpu_s": round(time.process_time() - cpu0 + children, 3), "tree_peak_mb": peak,
                             "spawned": spawned, "status": "failed" if outcome == "error" else outcome})


def run_python_file(path, out):
    """Isolate the file before importing it, including its fixtures and any child processes."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory(prefix="itl-tests-own-") as own:
        env = _measured_env()
        env.update(tests_own(own, env), VERIFY_MACHINE_CONFIG="", ITL_ORIGINALS_OFF="1")
        with patch.dict(os.environ, env, clear=True):
            return _run_python_file(path, out)


def _run_python_file(path, out):
    """Record each test as a JSON line in OUT."""
    path = Path(path)
    top, here, module = _module_for(path)
    sys.path[:0] = [str(here)] if top == here else [str(top), str(here)]
    records, sampler = [], _Sampler()
    sampler.start()
    load_error = None
    try:
        suite = unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(module))
    except Exception as e:  # noqa: BLE001: a file that fails to import is recorded, not fatal
        import traceback
        traceback.print_exc()
        suite, load_error = unittest.TestSuite(), f"{type(e).__name__}: {e}"
        # Said where it is run too: until 2026-12-07 only the record had it, and the console read "NO TESTS RAN" for
        # a file whose import failed (an unknown @cost tag, say), which looks like a selection that chose nothing.
        print(f"{path}: the file could not be loaded, so none of its tests ran: {load_error}", file=sys.stderr)
    runner = unittest.TextTestRunner(verbosity=1, resultclass=lambda *a, **k: _Recorder(*a, sampler=sampler,
                                                                                         records=records, **k))
    result = runner.run(suite)
    sampler.stop.set()
    file = str(path.resolve().relative_to(ROOT)) if path.resolve().is_relative_to(ROOT) else str(path)
    with open(out, "a") as f:
        if load_error:
            f.write(json.dumps({"file": file, "name": None, "status": "failed", "error": load_error}) + "\n")
        for err in result.fixture_errors:
            f.write(json.dumps({"file": file, "name": None, "status": "failed", "error": err["name"]}) + "\n")
        for r in records:
            f.write(json.dumps({"file": file, **r}) + "\n")
    return 0 if result.wasSuccessful() and not load_error else 1


def python_test_files(root=ROOT):
    files = []
    examples = os.path.join(root, "examples")
    for dirpath, dirnames, filenames in os.walk(root):
        # Prune numbered examples before walking their source trees. The tools beside them have tests.
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")
                             and not (dirpath == examples and d[:1].isdigit()))
        files += [Path(dirpath) / f for f in sorted(filenames) if re.fullmatch(r"test_\w+\.py", f)]
    return files


# --- the inventory ------------------------------------------------------------------------------------------------

def tier(wall_s, peak_mb, spawned):
    """The tier a test measures into, and why."""
    proof = sorted(PROOF_TOOLS & set(spawned))
    if proof:
        return "proof", "spawns " + ", ".join(proof)
    if wall_s is not None and wall_s >= TOOL_S:
        return "proof", f"{wall_s:.1f} s, over the tool tier's {TOOL_S:.0f} s"
    if peak_mb is not None and peak_mb >= TOOL_MB:
        return "proof", f"{peak_mb:.0f} MB, over the tool tier's {TOOL_MB} MB"
    if spawned:
        return "tool", "spawns " + ", ".join(sorted(spawned))
    if wall_s is not None and wall_s >= UNIT_S:
        return "tool", f"{wall_s:.1f} s, over the unit tier's {UNIT_S:.0f} s"
    return "unit", "in process, under 1 s"


def read_junit(path, profile):
    """Each test case in a nextest JUnit file: binary, name, time and outcome."""
    out = {}
    if not Path(path).exists():
        return out
    for suite in ET.parse(path).getroot().iter("testsuite"):
        for case in suite.iter("testcase"):
            status = "passed"
            if case.find("failure") is not None or case.find("error") is not None:
                status = "failed"
            elif case.find("skipped") is not None:
                status = "skipped"
            out[(suite.get("name"), case.get("name"))] = {"time_s": float(case.get("time") or 0), "status": status,
                                                            "profile": profile}
    return out


def read_watch(directory):
    """The wrapper's records by (binary, name), the last attempt's when a test was retried."""
    out = {}
    for p in sorted(Path(directory).glob("*.json")) if Path(directory).is_dir() else []:
        r = json.loads(p.read_text())
        key = (r["binary"], r["name"])
        if key not in out or int(r.get("attempt") or 1) >= int(out[key].get("attempt") or 1):
            out[key] = r
    return out


CARGO_RUNNING = re.compile(r"^\s*Running (?:unittests )?(\S+)")
CARGO_RESULT = re.compile(r"^test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored; .*finished in ([\d.]+)s")


def read_cargo_test(path):
    """The plain `cargo test` run: each binary's time and counts, from its console output."""
    binaries, current = [], None
    if not Path(path).exists():
        return binaries
    for line in Path(path).read_text(errors="replace").splitlines():
        if m := CARGO_RUNNING.match(line):
            current = m.group(1)
        elif line.strip().startswith("Doc-tests "):
            current = "doc-tests " + line.split()[-1]
        elif (m := CARGO_RESULT.match(line)) and current:
            binaries.append({"binary": current, "passed": int(m.group(2)), "failed": int(m.group(3)),
                             "ignored": int(m.group(4)), "time_s": float(m.group(5))})
            current = None
    return binaries


def inventory(raw, source):
    """costs.json's content from the raw files in RAW: every test with its measured time, cost and tier."""
    raw = Path(raw)
    meta = json.loads((raw / "run.json").read_text()) if (raw / "run.json").exists() else {}
    junit = {**read_junit(raw / "junit-debug.xml", "debug"), **read_junit(raw / "junit-release.xml", "release")}
    watched = read_watch(raw / "watch")
    rust = []
    for (binary, name), j in sorted(junit.items()):
        w = watched.get((binary, name), {})
        peak = max(w.get("max_rss_mb") or 0, w.get("tree_peak_mb") or 0) if w else None
        spawned = w.get("spawned", {})
        measured, why = tier(j["time_s"], peak, spawned) if j["status"] != "skipped" else (None, "not run")
        declared = "ignored" if j["profile"] == "release" else "default"
        rust.append({"binary": binary, "name": name, "declared": declared, "profile": j["profile"],
                     "status": j["status"], "time_s": j["time_s"], "cpu_s": w.get("cpu_s"), "peak_mb": peak,
                     "spawned": spawned, "tier": measured, "why": why, "source": source})
    python = []
    if (raw / "python.jsonl").exists():
        for line in (raw / "python.jsonl").read_text().splitlines():
            r = json.loads(line)
            if r.get("name") is None:
                python.append({**r, "tier": None, "why": "the file failed to load", "source": source})
                continue
            measured, why = tier(r["wall_s"], r.get("tree_peak_mb"), r.get("spawned", {})) \
                if r["status"] != "skipped" else (None, "skipped")
            python.append({"file": r["file"], "name": r["name"], "status": r["status"], "time_s": r["wall_s"],
                           "cpu_s": r.get("cpu_s"), "peak_mb": r.get("tree_peak_mb"), "spawned": r.get("spawned", {}),
                           "tier": measured, "why": why, "source": source})

    def counts(rows, key):
        out = {}
        for r in rows:
            out.setdefault(r[key], {}).setdefault(r["tier"] or "not measured", 0)
            out[r[key]][r["tier"] or "not measured"] += 1
        return out

    default = [r for r in rust if r["declared"] == "default"]
    return {
        "generated": f"by lib/tools/test_costs.py from {source}; regenerate, never edit by hand",
        "thresholds": {"unit": f"no subprocess, under {UNIT_S:.0f} s", "tool": f"under {TOOL_S:.0f} s and {TOOL_MB} MB",
                       "proof": "spawns " + ", ".join(sorted(PROOF_TOOLS)) + ", or over the tool tier's limits"},
        "run": meta,
        "default_cargo_test": meta.get("default_cargo_test"),
        "summary": {
            "rust": {"tests": len(rust), "by_declared": counts(rust, "declared"),
                     "failed": sum(r["status"] == "failed" for r in rust),
                     "default_proof_tier": sum(r["tier"] == "proof" for r in default),
                     "ignored_below_proof": sum(r["declared"] == "ignored" and r["tier"] in ("unit", "tool")
                                                for r in rust)},
            "python": {"tests": len(python), "by_file": counts(python, "file"),
                       "failed": sum(r["status"] == "failed" for r in python)},
        },
        "rust": rust,
        "python": python,
    }


def write_inventory(raw, source, path=INVENTORY):
    doc = inventory(raw, source)
    Path(path).write_text(json.dumps(doc, indent=1) + "\n")
    return doc


# --- estimate: the inventory from past runs and what each test calls --------------------------------------------

TIERS = ("unit", "tool", "proof", "timing")
PROOF_CALLS = {"jbmc": "JBMC", "tlc": "TLC"}


def _by_time(seconds):
    return "proof" if seconds >= TOOL_S else "tool" if seconds >= UNIT_S else "unit"


def _source_text(sources):
    return ", ".join(sources) if sources else "no past run"


def estimate_tier(calls, cost, ignore=None, *, timing=False):
    """A test's tier from what it calls (cost_inventory's `calls`) and what past runs say (its `cost`): the higher of
    the two, or `timing` when explicitly tagged as timing/load-sensitive. Returns the tier, why (what decided it,
    besides the cost), and, when no past run settles it, why it is an estimate."""
    proof = [PROOF_CALLS[c] for c in calls if c in PROOF_CALLS]
    spawns = [c for c in calls if c not in PROOF_CALLS]
    static = "proof" if proof else "tool" if spawns else "unit"
    why = ["calls " + " and ".join(proof) if proof else "spawns " + ", ".join(spawns) if spawns
           else "nothing outside the process"]
    if timing:
        why.append("set aside as timing/load-sensitive")
        return "timing", "; ".join(why), None
    s, kind = cost["seconds"], cost["kind"]
    timed = _by_time(s) if kind == "run alone" else "proof" if kind == "over 60 s" else None
    tier = max(static, timed or "unit", "proof" if ignore is not None else "unit", key=TIERS.index)
    if timed and TIERS.index(timed) > TIERS.index(static):
        why.append(f"over the {static} tier's {UNIT_S if static == 'unit' else TOOL_S:g} s")
    elif ignore is not None and static != "proof" and timed != "proof":
        why.append("ignored as expensive")
    if static == "proof" and s is not None and s < UNIT_S and kind in ("run alone", "at most"):
        return tier, "; ".join(why), (f"took {'' if kind == 'run alone' else 'at most '}{s:g} s, too quick for "
                                      f"{' or '.join(proof)}: it may stop before running it")
    if static == "proof" or timed is not None:
        return tier, "; ".join(why), None
    if kind == "at most" and s < (UNIT_S if tier == "unit" else TOOL_S):
        return tier, "; ".join(why), None
    if kind == "estimated":
        return tier, "; ".join(why), "no past run names it: the tier is from what it calls"
    return tier, "; ".join(why), f"past runs bound it only at {s:g} s: the tier is from what it calls"


def _row(key, test, cost, ignore=None, *, timing=False):
    tier_, why, estimated = estimate_tier(test["calls"], cost, ignore, timing=timing)
    row = {**key, "tier": tier_, "calls": test["calls"], "cost": {**cost, "estimated": estimated} if estimated else cost,
           "why": why}
    if ignore is not None:
        row["ignored"] = ignore
    return row


NONE_YET = "proxy: none yet"


def _listed(rows, previous, listed):
    """Mark the rows that join the `retier: pending` or `proxy: none yet` list without a person's say. Joining is
    for a person to decide: a row is on a list if PREVIOUS (the inventory before, None for none) had it there, or
    LISTED (`FILE::NAME`s, from `estimate --list`) names it. A proof-tier test that calls JBMC or TLC and runs by
    default, or a proof tag with no proxy, that is on neither gets `unlisted`, which the lint refuses. A test that is
    proof tier only by a past run's time joins `retier: pending` freely: the tier is an estimate."""
    if previous is None:
        return
    before = {(r["file"], r["name"]): r for r in previous}
    for r in rows:
        old = next((before[at, r["name"]] for at in run_evidence.recorded_places(r["file"]) if (at, r["name"]) in before), {})
        named = f"{r['file']}::{r['name']}" in listed
        unlisted = []
        if r.get("retier") == "pending" and PROOF_CALLS.keys() & set(r["calls"]):
            if not (named or old.get("retier") == "pending"):
                del r["retier"]
                unlisted.append("retier: pending")
        if r["tier"] != "timing" and NONE_YET in (r.get("ignored") or ""):
            if not (named or (NONE_YET in (old.get("ignored") or "") and "unlisted" not in old)):
                unlisted.append(NONE_YET)
        if unlisted:
            r["unlisted"] = ", ".join(unlisted) + ": for a person to decide (estimate --list), or tag it"


def estimate(root=ROOT, fetch=False, exclude=("test-cost",), previous=None, listed=(), *, timings=None):
    """costs.json's content, from the tests' sources, past sessions' logs and past jobs: nothing is run. PREVIOUS is
    the inventory it replaces, whose `retier: pending` and `proxy: none yet` lists only LISTED tests may join."""
    from build.checks import cost_inventory as ci
    rust_tests = ci.rust_tests(root)
    py_tests = ci.python_tests(root)
    return estimate_from_tests(root, rust_tests, py_tests, fetch, exclude, previous, listed, timings=timings)


def estimate_from_tests(root, rust_tests, py_tests, fetch=False, exclude=("test-cost",), previous=None, listed=(), *, timings=None):
    """Apply the same evidence, tier rules and exceptions to either source listing."""
    from build.checks import cost_inventory as ci
    historical = (root / cost_observations.BASELINE).is_file()
    tests = {"rust": rust_tests, "python": py_tests}
    if historical and not fetch and tuple(exclude) == ("test-cost",):
        # A renderer started before the workspace split supplies only lib's
        # Rust files, neither manifest, and the prior inventory at this exact
        # revision. Recover static inputs for the omitted workspace only.
        # Recompute tiers, timings and authorizations from the usual evidence.
        if previous and not (root / "lib/Cargo.toml").exists() and rust_test_run.engine_workspace(root) is None:
            rust_tests.extend(
                {"file": r["file"], "name": r["name"], "calls": r["calls"], "ignore": r.get("ignored")}
                for r in previous["rust"] if run_evidence.engine_prefix(r["file"])
            )
        frozen = cost_observations.baseline(root)
        samples = cost_observations.project(root, frozen, tests, ci.cost, timings=timings)
        previous = cost_observations.decisions(root, frozen)
        read = {k: frozen["read"][k] for k in ("session_logs", "jobs", "sessions_without_a_log_here", "left_out_loops")
                if k in frozen["read"]}
    else:
        cargo, py_runs, missing = ci.session_evidence(root, fetch, exclude)
        jobs = ci.job_evidence(root)
        rust_ev = ci.rust_evidence(rust_tests, cargo + jobs)
        py_ev = ci.python_evidence(py_tests, py_runs)
        fetched = {"rust": {t["file"] + "::" + t["name"]: rust_ev[(t["binary"], t["name"])] for t in rust_tests},
                   "python": {file + "::" + name: e for (file, name), e in py_ev.items()}}
        samples = cost_observations.project(root, {"evidence": fetched}, tests, ci.cost, timings=timings)
        if historical:
            previous = cost_observations.decisions(root, cost_observations.baseline(root))
        read = {"session_logs": len({e["source"] for e in cargo + py_runs}), "jobs": len({e["source"] for e in jobs}),
                "sessions_without_a_log_here": len(missing), "left_out_loops": list(exclude)}
    rust = []
    for t in rust_tests:
        is_timing = bool(t["ignore"] and t["ignore"].startswith(TIMING_PREFIX))
        row = _row({"file": t["file"], "name": t["name"]}, t, samples[("rust", t["file"], t["name"])],
                   t["ignore"], timing=is_timing)
        if row["tier"] == "proof" and t["ignore"] is None:
            row["retier"] = "pending"
        rust.append(row)
    python = []
    for t in py_tests:
        # Python's counterpart of an ignore reason
        is_timing = t["cost"] == "timing"
        skipped = ((t["reason"] or '@cost("timing")') if is_timing
                   else (t["reason"] or '@cost("proof")') if t["cost"] == "proof" else None)
        row = _row({"file": t["file"], "name": t["name"]}, t, samples[("python", t["file"], t["name"])],
                   skipped, timing=is_timing)
        if row["tier"] == "proof" and skipped is None:
            row["retier"] = "pending"
        python.append(row)
    listed = set(listed)
    _listed(rust, (previous or {}).get("rust") if previous is not None else None, listed)
    _listed(python, (previous or {}).get("python") if previous is not None else None, listed)

    def counts(rows, key):
        out = {}
        for r in rows:
            c = out.setdefault(r[key], {"unit": 0, "tool": 0, "proof": 0, "timing": 0, "estimated": 0, "retier pending": 0})
            c[r["tier"]] += 1
            c["estimated"] += "estimated" in r["cost"]
            c["retier pending"] += r.get("retier") == "pending"
        return out

    used = sorted({src for r in rust + python for src in r["cost"]["sources"] if src.startswith("log:")})
    short = {src: src[:4 + 16] for src in used}
    if len(set(short.values())) < len(short):
        short = {src: src for src in used}
    for r in rust + python:
        r["cost"]["sources"] = [short.get(src, src) for src in r["cost"]["sources"]]
    return {
        "generated": "by `python3 lib/tools/test_costs.py estimate`, from what each test calls and past runs; regenerate, "
                     "never edit by hand. A test's tier is the higher of what it calls (JBMC or TLC: proof; javac, "
                     "java, the jvmcontract binary, a stand-in script or another process: tool; nothing: unit) and "
                     "what a past run took (cost.kind `run alone` or `over 60 s`), or `timing` when explicitly tagged "
                     "as timing/load-sensitive. `at most` is a bound from runs "
                     "with other tests. A source is a past job (`job:ID`) or a session's redacted log (`log:` and the "
                     "start of its sha256, in full under sources.logs); `estimated` says why no past run settles the tier. `retier: pending` marks "
                     "a proof-tier test that runs by default, for the next loop. A test that calls JBMC or TLC joins "
                     "that list, and a proof tag joins the `proxy: none yet` list, only when a person names it "
                     "(`estimate --list FILE::NAME`); until then its row is `unlisted`, which `test_costs.py lint` "
                     "refuses. A later `measure` run replaces the estimates.",
        "thresholds": {"unit": f"no subprocess, under {UNIT_S:g} s", "tool": f"under {TOOL_S:g} s and {TOOL_MB} MB",
                       "proof": "JBMC, TLC, or over the tool tier's limits",
                       "timing": "set aside as timing/load-sensitive (reason-only); run with --tier timing"},
        "sources": {"read": read,
                    "logs": {short[src]: src for src in used}},
        "summary": {"rust": counts(rust, "file"), "python": counts(python, "file")},
        "rust": rust,
        "python": python,
    }


def write_estimate(root, dest, fetch=False, exclude=("test-cost",), listed=(), *, reuse=False, counts=None):
    """Refresh the inventory without running tests. CLI and programmatic writes share this path."""
    token = None
    if os.environ.get("ITL_EVENT_CLI"):
        try:
            from build.checks import cost_events
            history = cost_events.destination(root)
            token = cost_events.request(history)
        except Exception as exc:
            print(f"ITL estimate request gap ({type(exc).__name__}). Continuing the estimate.", file=sys.stderr)
    timings = [] if token else None
    dest = Path(dest)
    previous = json.loads(dest.read_bytes()) if dest.exists() else None
    analysis = None
    if reuse and not (fetch or listed) and tuple(exclude) == ("test-cost",) and (root / cost_observations.BASELINE).is_file():
        from build.checks import cost_view
        analysis = cost_view.working_sources(root)
    if analysis is None:
        doc = estimate(root, fetch, exclude, previous, listed, timings=timings)
    else:
        doc = estimate_from_tests(root, analysis.tests["rust"], analysis.tests["python"], previous=previous, timings=timings)
    if listed and (root / cost_observations.BASELINE).is_file():
        cost_observations.authorize(root, doc, listed)
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + f".{os.getpid()}.partial")
    content = dumps(doc).encode()
    partial.write_bytes(content)
    partial.replace(dest)
    if token:
        try:
            cost_events.completed(history, token, timings, doc, content)
        except Exception as exc:
            print(f"ITL estimate result gap ({type(exc).__name__}). The inventory was written.", file=sys.stderr)
    if analysis is not None:
        analysis.save()
        if counts is not None:
            counts.update(analysis.counts)
    return doc


def dumps(doc):
    """The inventory as JSON with one test per line, so that a regeneration's diff shows the tests that changed."""
    head = {k: v for k, v in doc.items() if k not in ("rust", "python", "summary")}
    text = json.dumps(head, indent=1)[:-2] + ',\n "summary": {'
    for i, key in enumerate(("rust", "python")):
        rows = ",\n".join(f"   {json.dumps(f)}: {json.dumps(c)}" for f, c in doc["summary"][key].items())
        text += f'{"," if i else ""}\n  "{key}": {{\n{rows}\n  }}'
    text += "\n }"
    for key in ("rust", "python"):
        rows = ",\n".join("  " + json.dumps(r, separators=(", ", ": ")) for r in doc[key])
        text += f',\n "{key}": [\n{rows}\n ]'
    return text + "\n}\n"


# --- measure: the job's step ---------------------------------------------------------------------------------------

def _run(cmd, log, env=None, cwd=LIB):
    print(f"$ {' '.join(cmd)}", flush=True)
    start = time.monotonic()
    with open(log, "w") as f:
        code = subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT).returncode
    elapsed = time.monotonic() - start
    print(f"  exit {code} in {elapsed:.0f} s; output in {log}", flush=True)
    return code, round(elapsed, 1)


def _group_config(path, binaries):
    """A nextest tool config putting each test binary in a group of its own, one test at a time."""
    lines = ["[test-groups]"]
    names = {b: re.sub(r"[^A-Za-z0-9_-]", "-", b) for b in binaries}
    lines += [f'{n} = {{ max-threads = 1 }}' for n in names.values()]
    for b, n in names.items():
        lines += ["", "[[profile.measure.overrides]]", f"filter = 'binary_id(={b})'", f'test-group = "{n}"']
    Path(path).write_text("\n".join(lines) + "\n")


def _binaries(env, flags, ignored, nextest):
    """The test binaries a nextest run with these flags would run, from `cargo nextest list`."""
    out = subprocess.run([*nextest, "list", *flags, "--message-format", "json", "--run-ignored", ignored],
                         cwd=LIB, env=env, capture_output=True, text=True, check=True).stdout
    return sorted(json.loads(out)["rust-suites"])


def measure(out, threads, source):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    env = _measured_env()
    from build.checks import toolchains
    spec = toolchains.read(ROOT)["tools"]["nextest"]
    selected = toolchains.managed("nextest", spec)
    nextest = [str(selected or "cargo"), "nextest"]
    env["TEST_COSTS_DIR"] = str(out / "watch")
    env.pop("JVMCONTRACT_SKIP_MISSING_TOOLS", None)
    meta = {"started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "cpus": os.cpu_count(), "test_threads": threads,
            "nextest": subprocess.run([*nextest, "--version"], cwd=LIB, capture_output=True,
                                      text=True).stdout.split("\n")[0], "steps": {}}

    code, t = _run(["cargo", "test", "--no-run"], out / "cargo-test-build.log", env)
    meta["steps"]["cargo-build"] = {"exit":code,"wall_s":t}
    code, t = _run(["cargo", "test"], out / "cargo-test.log", env)
    meta["default_cargo_test"] = {"exit": code, "wall_s": t, "binaries": read_cargo_test(out / "cargo-test.log")}

    for profile, flags, ignored in (("debug", [], "default"), ("release", ["--release"], "only")):
        env["TEST_COSTS_BUILD_PROFILE"] = profile
        _run([*nextest, "run", *flags, "--no-run"], out / f"nextest-{profile}-build.log", env)
        groups = out / f"groups-{profile}.toml"
        _group_config(groups, _binaries(env, flags, ignored, nextest))
        code, t = _run([*nextest, "run", *flags, "--profile", "measure", "--run-ignored", ignored,
                        "--no-fail-fast", "--test-threads", str(threads), "--tool-config-file",
                        f"test-costs:{groups}"], out / f"nextest-{profile}.log", env)
        meta["steps"][f"nextest-{profile}"] = {"exit": code, "wall_s": t}
        junit = LIB / "target" / "nextest" / "measure" / "junit.xml"
        if junit.exists():
            (out / f"junit-{profile}.xml").write_bytes(junit.read_bytes())

    (out / "python.jsonl").unlink(missing_ok=True)
    py_start = time.monotonic()
    meta["python_files"] = {}
    for f in python_test_files():
        rel = str(f.relative_to(ROOT))
        code, t = _run([sys.executable, str(Path(__file__).resolve()), "python", str(f), "--out",
                        str(out / "python.jsonl")], out / f"python-{rel.replace('/', '-')}.log", env, cwd=ROOT)
        meta["python_files"][rel] = {"exit": code, "wall_s": t}
    meta["steps"]["python"] = {"wall_s": round(time.monotonic() - py_start, 1)}
    meta["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    (out / "run.json").write_text(json.dumps(meta, indent=1) + "\n")
    from build.checks import cost_inventory as ci
    attempt, tree = os.environ.get("VERIFY_ATTEMPT_ID"), os.environ.get("VERIFY_SOURCE_COMMIT")
    if attempt and tree:
        cost_observations.collect_raw(ROOT, out, attempt, tree, source, ci)
    doc = write_inventory(out, source, out / "inventory.json")
    s = doc["summary"]
    print(json.dumps(s["rust"], indent=1))
    print(f"python: {s['python']['tests']} tests, {s['python']['failed']} failed")
    return int(any(v.get("exit") for v in [meta["default_cargo_test"], *meta["steps"].values(), *meta["python_files"].values()]))


# --- running a tier -----------------------------------------------------------------------------------------------

RUN_TIERS = ("default", "unit", "proof", "timing")
PY_RAN_LINE = re.compile(r"^Ran \d+ tests? in [\d.]+s$", re.M)
PY_OUTCOME_LINE = re.compile(r"^(?:OK|FAILED|NO TESTS RAN)\b.*$", re.M)


# First on every test's PATH: one script per live client, which fails with the reason (build/checks/test_guards).
GUARDS = Path(__file__).resolve().parent / "test_guards"


def off_live_clients(environ):
    """The part of a test's environment that keeps it off the live clients. GUARDS come first on `PATH`, so a test that
    reaches one without a stand-in fails with the reason. `AGENT_CLIENT_AGY` and its like name another program for a
    client, and one inherited from this machine would go around the guards. It is emptied, which counts as unset,
    because this is laid over a whole environment and can take no name out of it. A test still sets its own."""
    path = environ.get("PATH") or ""
    return {**{k: "" for k in (f"AGENT_CLIENT_{guard.name.upper()}" for guard in GUARDS.iterdir()) if k in environ},
            "PATH": path if path.split(os.pathsep)[0] == str(GUARDS) else os.pathsep.join(filter(None, [str(GUARDS), path]))}


def _observer_key(name):
    return name.startswith("ITL_EVENT_") or name == "AGENT_CLIENT_ITL_JOURNAL_WRITE"


def _measured_env():
    """What a test that is measured starts from: this process's environment without its observer and the live clients."""
    return {**{k: v for k, v in os.environ.items() if not _observer_key(k)}, **off_live_clients(os.environ)}


# What `git rev-parse --local-env-vars` names, without the settings (GIT_CONFIG_*) and how objects are replaced.
# GIT_CONFIG alone is no setting: it names the file that `git config` writes.
ELSEWHERE = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
             "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_PREFIX", "GIT_SHALLOW_FILE", "GIT_GRAFT_FILE", "GIT_CONFIG")


def stay_here():
    """Forget which repository this process was started for. Git sets these names for a hook or an alias, and then every
    Git and jj below works there instead of in its own folder. `tests_own` can't do it: it takes no name out, and Git
    reads an empty one as a path. A test can still set its own."""
    for name in ELSEWHERE:
        os.environ.pop(name, None)


def tests_own(folder, environ=os.environ):
    """The part of a test's environment that keeps it off what is this machine's and not the tests': FOLDER holds
    what the tools would otherwise keep for the user.

    - `ITL_UNDER_TEST`: the tools refuse a write into the traces of the checkout they run from
      (llm-dlc/tools/sync.py, kept_from_tests), and a `jj` they run there snapshots nothing. A test that syncs gives
      sync a repository and traces of its own; one that does not used to rewrite real sessions' manifests, and the
      next commit then synced those sessions again.
    - `XDG_STATE_HOME`: the tools' state (sync's caches, journal, locks and measurements, the detection store) is the
      tests' own, also for a test that forgets to say so.
    - `CODEX_HOME`: this machine's Codex sessions are not the tests' to read as a checkout's, and a Codex started by
      mistake has no login.
    - `ITL_EARLY_SETUP`, `ITL_SETUP_ROUTING_INDEX`: of the setup run whose agent started the tests. The repositories the
      tests build have no such run, and refuse its permit.
    - `PATH`, `AGENT_CLIENT_CODEX`, `AGENT_CLIENT_AGY`: no live client (off_live_clients)."""
    folder = Path(folder)
    return {**{k: "" for k in environ if _observer_key(k) or k in ("ITL_EARLY_SETUP", "ITL_SETUP_ROUTING_INDEX")},
            "ITL_UNDER_TEST": "1", "XDG_STATE_HOME": str(folder / "state"), "CODEX_HOME": str(folder / "codex"),
            "CLAUDE_CONFIG_DIR": str(folder/"claude"), "ITL_TEST_RUNS": str(folder/"run-evidence"),
            "ITL_TRANSFERS_HOME": str(folder/"transfers"), **off_live_clients(environ)}


ENGINE_RUN = "cargo test (engine)"
CARGO_RUNS = {"cargo test", ENGINE_RUN}


def _rust_target(file, root=ROOT):
    """The Cargo target src_path (repository-relative) that compiles a Rust test in FILE."""
    p = Path(file)
    if "tests" in p.parts:
        return file
    if "src" in p.parts:
        idx = p.parts.index("src")
        crate = Path(*p.parts[:idx])
        if p.name == "main.rs" and len(p.parts) == idx + 2:
            return file
        if (Path(root) / crate / "src/lib.rs").is_file():
            return (crate / "src/lib.rs").as_posix()
        return (crate / "src/main.rs").as_posix()
    return file


def tier_runs(tier, doc, root=ROOT, only=None, tests=(), test_threads=None, own=None):
    """The commands that run TIER, as (label, argv, env, cwd): each Cargo workspace, then each Python test file the
    inventory DOC lists, in its own process. `default` is what runs inline: the unit and tool tiers and the
    `retier: pending` tests. `unit` is the unit tier alone. `proof` is the ignored proof Rust tests in release and the
    Python tests tagged `@cost("proof")`: a pipeline job, never run inline. `timing` is the timing/load-sensitive tests
    (`cost:timing:` / `@cost("timing", ...)`), skipped by default and by `proof`. ONLY ("rust" or "python") keeps one
    language; TESTS keeps those Rust test binaries (`--test NAME`)."""
    if tier not in RUN_TIERS:
        raise ValueError(f"tier {tier!r}: the tiers to run are {', '.join(RUN_TIERS)}")
    value = {"default": "tool", "unit": "unit", "proof": "proof", "timing": "timing"}[tier]
    # VERIFY_MACHINE_CONFIG empty: no test reads this machine's runner settings (verification/pipeline.py).
    # ITL_ORIGINALS_OFF: a test that runs the pipeline in a copy of the repository seals nothing into this machine's
    # private archive (llm-dlc/tools/artifacts.py); the tests of capture itself use a spool of their own.
    # ITL_TRANSFERS_HOME: no test takes a slot of this host's transfer budget or writes into its measurements
    # (llm-dlc/tools/transfers.py).
    # tests_own: no test writes this checkout's traces, this machine's state or Codex folder, or starts its clients.
    # OWN is the folder that holds what the tests keep instead: one made for the run (run_tier), or, for a list of
    # the commands, the name such a folder would have.
    env = {"JVMCONTRACT_TEST_TIER": value, "TEST_COST": value, "VERIFY_MACHINE_CONFIG": "", "ITL_ORIGINALS_OFF": "1",
           "ITL_TRANSFERS_HOME": os.path.join(tempfile.gettempdir(), "itl-transfers-of-tests"),
           **tests_own(own or os.path.join(tempfile.gettempdir(), "itl-tests-own"))}
    runs = []
    if only in (None, "rust"):
        # Keep the two dependency graphs and build profiles independent. Unknown --test names still reach Cargo.
        packages = list(rust_test_run.engine_packages(root))
        names = {p.stem for package in packages for p in (package / "tests").glob("*.rs")}
        lib_tests = [t for t in tests if t not in names or (root / "lib/tests" / f"{t}.rs").is_file()]
        engine_tests = [t for t in tests if t in names]
        after = (["--ignored"] if tier in ("proof", "timing") else []) + (["--test-threads", str(test_threads)] if test_threads else [])
        lib_flags = ["--release"] if tier == "proof" else ["--profile", "test-fast"]
        engine_flags = ["--workspace", "--locked"] + (["--release"] if tier == "proof" else [])
        commands = [("cargo test", "lib/Cargo.toml", lib_flags, lib_tests)]
        if packages:
            manifest = (packages[0] / "Cargo.toml").relative_to(root).as_posix()
            commands.append((ENGINE_RUN, manifest, engine_flags, engine_tests))
        for label, manifest, flags, selected in commands:
            if tests and not selected:
                continue
            argv = ["cargo", "test", "--manifest-path", manifest, *flags]
            argv += [a for t in selected for a in ("--test", t)]
            runs.append((label, argv + (["--"] + after if after else []), env, root))
    if only in (None, "python"):
        rows = {}
        for r in doc["python"]:
            if tier == "proof" and not (r["tier"] == "proof" and r.get("retier") != "pending"):
                continue
            if tier == "timing" and r["tier"] != "timing":
                continue
            rows.setdefault(r["file"], []).append(r["name"])
        for rel in sorted(rows):
            top, here, module = _module_for(root / rel)
            paths = [os.path.relpath(d, root) for d in ([top] if top == here else [top, here])]
            argv = [sys.executable, "-m", "unittest", module]
            if tier in ("proof", "timing"):
                argv += [a for name in rows[rel] for a in ("-k", name)]
            runs.append((rel, argv, {**env, "PYTHONPATH": os.pathsep.join(paths)}, root))
    return runs


def _shown(argv, env):
    return " ".join([f"{k}={v}" for k, v in env.items()] + [Path(a).name if a == sys.executable else a for a in argv])


# --- choosing the tests of what changed --------------------------------------------------------------------------

# What makes `cargo test` worth running: lib/ but its Python tools and pages, and the two Python files tests/tiers.rs
# reads for its lint.
RUST_INPUTS = re.compile(r"^lib/(?!tools/|README\.md$|.*\.md$)|^(lib/tools|build/checks)/(test_costs|cost_tier)\.py$")
SKIP_DIRS = {".git", ".jj", "target", "node_modules", "__pycache__", ".state"}
# Files a test is not taken to read by naming them: records and generated files that every few modules name (the
# trace index, the decision records, job results, the findings), and the test inventory, which every test file names
# through the shared cost decorator. A test of them is chosen as any other, by changing or importing what changed.
NOT_BY_NAME = re.compile(r"^(llm-dlc/traces/|llm-dlc/index\.json$|llm-dlc/README\.md$|llm-dlc/decisions/|verification/results/|"
                         r"verification/jobs/|verification/findings\.md$|lib/tests/costs\.json$|examples/index\.json$|"
                         r"examples/README\.md$)")
INVENTORY_PATH = "lib/tests/costs.json"
TIERS_READS = re.compile(r"(?:lib/tools|build/checks)/(test_costs|cost_tier)\.py")
# A case's own folder (the Proof Workflow's cases, one a pull request): its path, and its repository. What is in it
# is the case's alone, whatever its name: the shared tools find it by its path.
CASE_LOCAL = re.compile(r"^(verification/projects/([^/]+/[^/]+)/[^/]+)/")
CASE_NAMED = re.compile(r"(?:^|/)verification/projects/[^/]+/[^/]+/[^/]+/")  # a path that goes through a case's folder
CASES = "verification/projects"  # the cases' folder, as a test that reads every case names it
EXAMPLE_LOCAL = re.compile(r"^examples/([0-9]{3}-[^/]+)/")  # a numbered example's own folder
SHARED = {"cost_tier.py"}  # imported by every test file: what it names says nothing of one test


def parents_of(root):
    """The commits that @ builds on, after recording the files on disk. A failure ends the run: with an empty answer, a
    change that was not recorded would read as nothing to test."""
    r = subprocess.run(["jj", "--quiet", "log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\\n"'],
                       cwd=root, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"jj log: {r.stderr.strip()}")
    return r.stdout.split()


def changed_paths(root, since=None):
    """The files changed in @ (`jj diff`), or since revision SINCE.

    When @ is a merge, `jj diff` shows only what @ changed against the merged parents, its conflict resolution, and
    the tests of what the merge brought in would be missed (2026-11-24, merging the brief queue). So a merge counts
    every file that differs from any of its parents: what either side brought in, never less."""
    def diff(*rev):
        # --name-only drops the old path on a rename, hiding tests that still import the old module.
        paths = r'source.path() ++ "\0" ++ target.path() ++ "\0"'
        r = subprocess.run(["jj", "--quiet", "diff", "-T", paths, *rev], cwd=root, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"jj diff: {r.stderr.strip()}")
        return set(filter(None, r.stdout.split("\0")))

    if since:
        return sorted(diff("--from", since, "--to", "@"))
    parents, seen = parents_of(root), "--ignore-working-copy"  # the log has just recorded the files on disk
    if len(parents) > 1:
        return sorted(set().union(*(diff(seen, "--from", p, "--to", "@") for p in parents)))
    return sorted(diff(seen))


def _python_modules(root):
    """Every Python file of the repository by its module name's last part: an import names a module, not a path, and
    the tests put several folders on sys.path, so a name can mean every file of that name. `_direct` says which of
    them it is taken to mean."""
    out = {}
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for f in files:
            if f.endswith(".py"):
                path = Path(dirpath) / f
                out.setdefault(path.stem if f != "__init__.py" else path.parent.name, []).append(path)
    return out


def case_of(path, root=None):
    """The case a file belongs to (`verification/projects/OWNER/REPO/NUMBER`), or None for a shared file. PATH is a
    repository path, or with ROOT a file under it."""
    if root is not None:
        try:
            path = Path(path).relative_to(root).as_posix()
        except ValueError:
            return None
    found = CASE_LOCAL.match(str(path))
    return found[1] if found else None


class Facts:
    """What parsing a Python file says, kept between runs by the file's content, the kind of fact and this module's
    own source. Parsing took 12 of a selection's 13 seconds on 2026-12-21, and a commit changes a few of some 1,400
    files. The file on disk is a cache: without one, or with a damaged one, the facts are worked out again."""

    LIMIT = 12_000  # several checkouts' worth. Above it, only what the last run read stays

    def __init__(self):
        self.known, self.used, self.new = {}, set(), False
        self.code = hashlib.blake2b(Path(__file__).read_bytes() + repr(sys.version_info[:2]).encode()).digest()

    def of(self, path, kind, compute):
        """COMPUTE(the text of PATH), or of nothing when it cannot be read. The answer has to survive JSON."""
        try:
            raw = Path(path).read_bytes()
            text = raw.decode()
        except (OSError, ValueError):
            return compute("")
        key = hashlib.blake2b(b"\0".join((self.code, kind.encode(), raw)), digest_size=12).hexdigest()
        self.used.add(key)
        if key not in self.known:
            self.known[key], self.new = compute(text), True
        return self.known[key]

    @staticmethod
    def checksum(facts):
        return hashlib.sha256(json.dumps(facts, separators=(",", ":")).encode()).hexdigest()

    def load(self, path):
        try:
            kept = json.loads(path.read_bytes())
            facts = kept.get("facts") if isinstance(kept, dict) else None
            if isinstance(facts, dict) and kept.get("checksum") == self.checksum(facts):
                self.known = {**facts, **self.known}
        except (OSError, ValueError, RecursionError):
            return

    def save(self, path):
        if not self.new:
            return
        if len(self.known) > self.LIMIT:
            self.known = {key: self.known[key] for key in self.used}
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            run_evidence.save(path, {"checksum": self.checksum(self.known), "facts": self.known})
        except OSError:
            return
        self.new = False


FACTS_KEPT = (Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop"
              / "test-selection.json")  # this repository's, shared by its workspaces

LOADERS = {"spec_from_file_location", "run_path", "SourceFileLoader"}  # the calls that load a Python file by its path


def _called(node):
    """The name a call calls: `load` for `load(...)` and for `records.load(...)`."""
    return getattr(node.func, "attr", getattr(node.func, "id", None))


def _facts(cache):
    # Paths only identify source within this selection. Only content-keyed facts survive it.
    if "facts" not in cache:
        cache["facts"] = Facts()
    return cache["facts"]


def _loaders(modules, cache):
    """LOADERS, and the repository's own functions that hand one of their arguments to one of them (`load(name,
    path)` in jobs/records.py, which jobs/pipeline.py loads each of its neighbours with): a call of one of those
    loads a file by its path too. Kept in CACHE."""
    if "loaders" not in cache:
        files = dict.fromkeys(f for found in modules.values() for f in found)
        cache["loaders"] = frozenset(LOADERS).union(*(_facts(cache).of(f, "wrappers", _wrappers) for f in files))
    return cache["loaders"]


def _wrappers(text):
    """The functions of one Python file that hand one of their arguments to one of LOADERS. One step only: a wrapper
    of a wrapper would soon be every function called `run`."""
    import ast
    if not any(name in text for name in LOADERS):
        return []
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    found = set()
    for f in ast.walk(tree):
        if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        own = {a.arg for a in (*f.args.posonlyargs, *f.args.args, *f.args.kwonlyargs)} - {"self", "cls"}
        if any(isinstance(c, ast.Call) and _called(c) in LOADERS
               and any(isinstance(n, ast.Name) and n.id in own for a in c.args for n in ast.walk(a))
               for c in ast.walk(f)):
            found.add(f.name)
    return sorted(found)


def _imports(path, loaders, cache):
    """What a Python file imports, as (name, of, within), and the files it loads by path, as the path each call names.

    OF is None for a name that can only be a module (`import a.b` gives a and b, `from a.b import c` gives a and b),
    and for the c of `from a.b import c` it is b, the module the name is taken from: c is then a module of the
    package b, or one of the things the module b defines. WITHIN is where the import says the name lies: `a.b` for that c,
    `a` for b, with the dots of a relative import in front, and nothing for a name that stands first.

    A load by path is a call of one of LOADERS: the strings ending in `.py` among its arguments, and, where an
    argument is a name, among what the file assigns to that name (`SCRIPT = HERE / "tool.py"`, then
    `spec_from_file_location("tool", SCRIPT)`). The joined parts of a path are kept apart as the code has them
    (`ROOT / "jobs" / "pipeline.py"` is `pipeline.py`; the folders are among the strings the file names). Until
    2026-12-04 a load by path was not followed at all: `jobs/pipeline.py` loads each of its neighbours that way, and
    a change to one of them (`jobs/archives.py`) chose the tests of the pipeline only by the chance of a shared name."""
    path = Path(path)
    if (path, loaders) not in cache:
        names, loads = _facts(cache).of(path, "imports " + " ".join(sorted(loaders)), lambda text: _imported(text, loaders))
        cache[path, loaders] = {tuple(row) for row in names}, set(loads)
    return cache[path, loaders]


def _imported(text, loaders):
    """`_imports` of one file's text: the names, then the loads."""
    import ast
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return [], []
    names, loads, assigned = set(), set(), {}

    def scripts(node):
        return {n.value for n in ast.walk(node)
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.endswith(".py")}
    nodes = list(ast.walk(tree))
    for node in nodes:
        if isinstance(node, ast.Import):
            for a in node.names:
                parts = a.name.split(".")
                names |= {(part, None, ".".join(parts[:i])) for i, part in enumerate(parts)}
        elif isinstance(node, ast.ImportFrom):
            parts, up = [part for part in (node.module or "").split(".") if part], "." * node.level
            names |= {(part, None, up + ".".join(parts[:i])) for i, part in enumerate(parts)}
            names |= {(a.name, parts[-1] if parts else None, up + ".".join(parts)) for a in node.names if a.name}
    calls = [node for node in nodes if isinstance(node, ast.Call) and _called(node) in loaders]
    for node in nodes if calls else ():  # what the file assigns to each name: read only where something is loaded
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                for n in ast.walk(target):
                    if isinstance(n, (ast.Name, ast.Attribute)):
                        assigned.setdefault(n.id if isinstance(n, ast.Name) else n.attr, set()).update(scripts(node.value))
    for node in calls:
        for arg in [*node.args, *(k.value for k in node.keywords)]:
            loads |= scripts(arg)
            for n in ast.walk(arg):
                if isinstance(n, (ast.Name, ast.Attribute)):
                    loads |= assigned.get(n.id if isinstance(n, ast.Name) else n.attr, set())
    return sorted(names, key=lambda row: (row[0], row[1] or "", row[2])), sorted(loads)


def _named_folders(path, cache, neighbour):
    """A local module wins over a word in a message, but a literal folder or path still counts."""
    key = "folders", Path(path), neighbour
    if key not in cache:
        folders = set()
        for line in _strings(path, cache).splitlines():
            for word in line.replace("\\", "/").split():
                if not neighbour or "/" in word or word == line.strip():
                    folders.update(word.split("/"))
        cache[key] = folders
    return cache[key]


def _home(module):
    """The folder that a module or a package lies in."""
    return module.parent.parent if module.name == "__init__.py" else module.parent


def _said(path, within, found):
    """Of the files FOUND, the ones that lie where an import in PATH says (WITHIN, see `_imports`): none if it says nothing, or
    if the repository has no such file."""
    parts = tuple(part for part in within.split(".") if part)
    if up := len(within) - len(within.lstrip(".")):
        return [m for m in found if up <= len(path.parents) and _home(m) == path.parents[up - 1].joinpath(*parts)]
    return [m for m in found if parts and _home(m).parts[-len(parts):] == parts]


def _meant(path, found, cache):
    """Of the files FOUND that a name in PATH can mean, the ones it is taken to mean: those beside PATH and those in
    a folder PATH names in its code, when there are any, and every one of them when there are none.

    Until 2026-12-04 a name meant every file of that name, always. With 59 names that several files share
    (`evidence`, `measure`, `transfers`, `replay`, `pipeline`, 54 times `oracle`), the files a test "imported" ran
    together: `jobs/readiness.py` imports its neighbour `jobs/evidence.py`, and was taken to import a benchmark's
    `evidence.py` too, which leads on to most of the repository. A change to any shared tool then chose 93 of the 134
    test files, whatever it was. Python finds a module in the folders on sys.path, and a file's own folder is there
    whenever the file was itself imported by name, so a neighbour of that name is what the name means; a module of
    another folder is reached because somebody put that folder on the path, and the file that imports it usually
    names the folder. Where neither shows, nothing is known and every file of the name is kept."""
    if len(found) < 2:
        return found
    # A package can extend its own search path. Keep the wider lookup for packages
    # and unresolved names. For a neighbouring file, prose such as "different checks"
    # is not a reason to resolve import replay to build/checks/replay.py as well.
    neighbour = any(m.parent == path.parent and m.name != "__init__.py" for m in found)
    words = _named_folders(path, cache, neighbour)
    near = [m for m in found if _home(m) == path.parent or _home(m).name in words]
    return near or found


def _direct(path, modules, cache, root=None):
    """The repository's Python files PATH imports itself (resolved, in a stable order): by name, by a load by path
    (`_imports`), and the `__init__.py` of the packages it is in. Which files a name means is narrowed four ways, each of which
    keeps what Python would really load:

    - a name whose package the import names. `from pkg.same import x` means the `same.py` in a folder `pkg` where there is
      one, and not a neighbour of that name (`_said`);
    - a name taken from a plain module. `from project_environment import qualify` takes a function, and was read as
      an import of every `qualify.py`. Where the repository has a file `OF.py` for the module the name is taken from,
      the name means only a file in a folder called OF (a module of a package of that name, with or without an
      `__init__.py`), so nothing a package really holds is lost;
    - a case's own helper (a file under `verification/projects/OWNER/REPO/NUMBER/`). The tools load one by its path,
      and its name is its case's alone, so it is what a name means only for a file of the same case, or for a load
      that gives its path;
    - among several files of one name, the neighbours and the ones in a folder the file names (`_meant`).

    The first two were seen on 2026-12-03, when a one-line fix of jsoup #2615's own `public/adapters/qualify.py`
    chose 92 of the 93 test files. CACHE keeps each file's answer; ROOT, resolved, is what a case's folder is told
    by (none: no file is a case's)."""
    path = Path(path)
    if path not in cache:
        own, found = case_of(path, root) if root is not None else None, {}

        def shared(m):
            return root is None or case_of(m, root) in (None, own)

        names, loads = _imports(path, _loaders(modules, cache), cache)
        for name, of, within in sorted(names, key=lambda row: (row[0], row[1] or "", row[2])):
            files = [m for m in map(Path.resolve, modules.get(name, [])) if shared(m)]
            if said := _said(path, within, files):
                files = said
            elif of is not None and any(f.name != "__init__.py" for f in modules.get(of, [])):
                files = [m for m in files if m.parent.name == of or (m.name == "__init__.py" and m.parent.parent.name == of)]
            found.update(dict.fromkeys(_meant(path, files, cache)))
        for load in sorted(loads):
            found.update(dict.fromkeys(_by_path(path, load, modules, shared, cache)))
        folder = _home(path)
        while (package := folder / "__init__.py").is_file():  # Python runs that of every package above a module
            found[package.resolve()], folder = None, folder.parent
        found.pop(path.resolve(), None)
        cache[path] = list(found)
    return cache[path]


def _by_path(path, named, modules, shared=lambda m: True, cache=None):
    """The repository's Python files that NAMED, a path ending in `.py` as PATH's code has it, can mean: with its
    folders, the files that path ends (a case's too); a bare file name, the shared files of that name (`_meant`)."""
    parts = [part for part in named.replace("\\", "/").split("/") if part not in ("", ".", "..")]
    if not parts:
        return []
    files = [m.resolve() for m in modules.get(parts[-1][:-3], []) if m.name == parts[-1]]
    if len(parts) > 1:
        files = [m for m in files if m.as_posix().endswith("/" + "/".join(parts))]
        # A path that only ends a case's file (a fixture's "public/adapters/qualify.py", the place every case keeps
        # its adapter) means that case's file when it goes through the case's folder, and otherwise none of them:
        # a test's made-up case is not jsoup #2615's adapter.
        if not CASE_NAMED.search("/".join(parts) + "/"):
            files = [m for m in files if shared(m)]
    else:
        files = [m for m in files if shared(m)]
    return _meant(Path(path), files, {} if cache is None else cache)


SCRIPT_NAMED = re.compile(r"[\w.+-]+(?:/[\w.+-]+)*\.py")


def _scripts(path, modules, cache, root=None):
    """The Python files PATH's code names, each as a whole string (`"sync.py"`, `"jobs/pipeline.py"`, a part of
    `ROOT / "llm-dlc/tools" / "sync.py"`; not a sentence that mentions one): the scripts a test runs as commands."""
    path = Path(path)
    if ("scripts", path) not in cache:
        own, found = case_of(path, root) if root is not None else None, {}

        def shared(m):
            return root is None or case_of(m, root) in (None, own)

        for named in sorted({s.strip() for s in _strings(path, cache).split("\n")}):
            if SCRIPT_NAMED.fullmatch(named):
                found.update(dict.fromkeys(_by_path(path, named, modules, shared, cache)))
        found.pop(path.resolve(), None)
        cache["scripts", path] = list(found)
    return cache["scripts", path]


def _strings(path, cache):
    """The string literals of a Python file's code, its docstrings left out: where a test names a file it reads or
    runs, as opposed to a page its prose points at."""
    key = "strings", Path(path)
    if key not in cache:
        cache[key] = _facts(cache).of(path, "strings", _literals)
    return cache[key]


def _literals(text):
    """`_strings` of one file's text."""
    import ast
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return ""
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    return "\n".join(n.value for n in ast.walk(tree)
                     if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs)


def importers(changed, files, direct):
    """For each file of CHANGED, those that import it, also through others. The imports of FILES are followed, with
    DIRECT giving one file's own."""
    users, seen, todo = {}, set(), list(files)
    while todo:
        file = todo.pop()
        if file not in seen:
            seen.add(file)
            for used in direct(file):
                users.setdefault(used, []).append(file)
                todo.append(used)
    found = {}
    for target in changed:
        found[target], todo = {target}, [target]
        while todo:
            new = [user for user in users.get(todo.pop(), ()) if user not in found[target]]
            found[target].update(new)
            todo += new
    return found


def unregistered_suite(root, rel):
    # test_costs.py is the CLI itself. A new test (including one that fails to import) still runs before estimate.
    return rel not in run_evidence.recorded_places("lib/tools/test_costs.py") and Path(rel).match("test_*.py") and (root/rel).is_file()


@functools.lru_cache(maxsize=2)  # one test's own strings and its whole text, asked for once per changed guide
def _whole(text):
    return frozenset(part.strip() for part in text.split("\n"))


def _names(c, own, text):
    """Whether a test's code names the changed file C: a script it runs, or a file that it, or a module it imports,
    reads. OWN is the test's own strings, TEXT those and the strings of the modules it imports itself.

    - A guide counts where a string is its whole path or its distinctive name. A help text or an error that sends a
      reader to a guide does not read it, and `README.md` ends every other guide's path: until 2026-12-21 one line of
      it chose 126 of 348 test files. A guide at the repository's root has no folder to tell it by, and a made-up
      checkout has a README.md too, so only the test's own strings count for one.
    - A numbered example's file counts by the example's folder: every example has an `example.json`.
    - Any other file counts by its path or, for a distinctive name, by its file name."""
    name = Path(c).name
    distinctive = len(name) >= 10 and name != "README.md"
    if example := EXAMPLE_LOCAL.match(c):
        return example[1] in text
    if c.endswith(".md"):
        whole = _whole(text if "/" in c else own)
        return c in whole or distinctive and name in whole
    return c in text or distinctive and name in text


def _old_name(source):
    """Whether a file only leads to the place its module moved to. What the module names is then one import further."""
    return area_map.MOVED.search(source[:300]) is not None


def _behind(files, modules, cache, root):
    """What the old names among FILES lead to, through as many old names as there are. The real module ends the way: what it imports
    itself stays a step too far, as it was before the move."""
    found, todo = {}, list(files)
    while todo:
        if _facts(cache).of(old := todo.pop(), "old name", _old_name):
            new = [m for m in _direct(old, modules, cache, root) if m not in found]
            found.update(dict.fromkeys(new))
            todo += new
    return list(found)


# The closed Pairs contract includes an inventory. Even a new file has to select
# the reader, producer and transport checks, before any test knows its name.
PAIRS_INPUT = re.compile(
    r"factory/(?:contracts/pairs_board_v2(?:/.*|[.]sha256)|operational/(?:pairs\w*|database|follow|revision|source)[.]py"
    r"|services/(?:pairs|pairs_provider|pair_evidence)[.]py|commands/store[.]py|rules/pairs[.]py|base/pairing[.]py)"
    r"|[.]itl/(?:events/pairs|operational-store)[.]toml|(?:core/)?engine/python/itl_work[.]py")


def pairs_input(path):
    """Whether this file belongs to the closed Pairs contract, here or at the place that it had before its move."""
    return any(PAIRS_INPUT.fullmatch(at) for at in (path, *layout.earlier(path)))


PAIRS_TESTS = {"factory/test_pairs_provider.py",
               *(f"factory/operational/test_pairs_{part}.py" for part in ("board", "wire", "read", "store"))}


def pairs_test(path):
    """Whether this is one of its checks, which move with their folder."""
    return not PAIRS_TESTS.isdisjoint((path, *layout.earlier(path)))


# The offline briefing has a separate inventory and no provider.
PAIRS_BRIEFING_INPUT = re.compile(r"factory/contracts/pairs_briefing_v1(?:/.*|[.]sha256)")


def _briefing_examples(source):
    """The provider test's example(stem) reads under wire.HERE, including a possible deleted input."""
    import ast
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return []
    return [f"factory/contracts/pairs_briefing_v1/examples/{call.args[0].value}.json"
            for call in ast.walk(tree) if isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name) and call.func.id == "example"
            and len(call.args) == 1 and isinstance(call.args[0], ast.Constant)
            and isinstance(call.args[0].value, str)]


# Use stems here. A complete filename in this module's literals would make
# _names select the selector's own importers for unrelated namesakes.
PILOT_TEST = "factory/test_campaign_pilot" + ".py"
PILOT_MANIFEST = "build/orchestration/campaigns/campaign-pilot/pilot-evidence-v1" + ".json"
EARLIER_RECORDINGS = {
    "factory/test_campaign_evidence" + ".py": ("the-return", "two-pauses", "side-by-side"),
    "factory/test_campaign_evidence_review" + ".py": ("the-return",),  # trace() uses its default
}


def _recording_inputs(root, test):
    """Only the pilot's partial.file and audit.earlier's retained recording and facts pairs."""
    if test == PILOT_TEST:
        source = root / PILOT_MANIFEST
        inputs = dict.fromkeys(run_evidence.recorded_places(PILOT_MANIFEST), "it names")    # a move names the old place too
        try:
            if source.is_file() and not source.is_symlink():
                name = json.loads(source.read_bytes())["partial"]["file"]
                if isinstance(name, str) and name:
                    for place in run_evidence.recorded_places(os.path.normpath(name)):    # the manifest keeps the name of its pin
                        inputs[place] = f"it reads the recording named in {PILOT_MANIFEST} ·"
        except (OSError, KeyError, ValueError, TypeError, RecursionError):
            pass  # Changing or deleting the manifest still selects its reader.
        return inputs
    return {place: "it reads the retained evidence" for name in EARLIER_RECORDINGS.get(test, ()) for suffix in (".json", ".facts.json")
            for place in run_evidence.recorded_places(f"factory/campaign_evidence/records/{name}{suffix}")}


def changed_selection(root, doc, changed):
    """What the change in CHANGED (repository paths) reaches: (`cargo test` arguments or None, the Python test files
    with why each). A Python test file is chosen when it changed itself, imports a changed module, also through other
    modules, names a changed file in its code (`_names`), or runs a script that reaches one (`_scripts`: one its code
    names as a whole string). No file counts by name that NOT_BY_NAME lists. The few tests that read the whole
    repository are chosen for every change (quick_tests.EVERYWHERE).

    A case's own file (`case_of`: its helpers, adapters and records under `verification/projects/OWNER/REPO/NUMBER/`)
    is never chosen for by its file name, which it shares with every other case's and with shared modules
    (`qualify.py`, `measure.py`, `result.json`: a report of jsoup #2615 chose 89 test files on 2026-12-03, 69 of them
    for a `result.json`). It chooses the tests of its case: a test file in the case's folder, one that imports it
    from there, and one whose code, or that of a module it imports directly, names the file's path, the case's
    folder or the case's repository (`OWNER/REPO`, in any letter case: a test that reads a case as its fixture
    finds it by its path or by its pull request's address).

    Rust runs when lib/ changed beyond
    its Python tools and pages; only the test binaries that changed, when nothing else of lib/ did (and `tiers`, the
    one binary that reads them, for the two Python tools). A change to the
    inventory (lib/tests/costs.json) chooses nothing, in either language: it is an indicative file that every test
    file's rows are written into, and a new row is no reason to run all of `cargo test` (the user, 2026-11-18;
    until then it did, which is what filled a stream's memory in VF-037). The lint that reads it is in the default
    run."""
    root = Path(root)
    changed = [c for c in changed if c != INVENTORY_PATH]
    if not changed:  # An empty diff or the inventory alone cannot select any tests.
        return None, {}
    # The saved classes and their claims are private inputs of one Rust test.
    rust_changed = ["lib/tests/recorded_claims.rs" if c.startswith("lib/benchmark/recorded/") else c
                    for c in changed if RUST_INPUTS.search(c)]
    rust = None
    if rust_changed:
        # The two Python tools are Rust's input for one binary alone: tests/tiers.rs reads them for its lint.
        only_tests = all(re.fullmatch(r"lib/tests/[^/]+\.rs", c) or TIERS_READS.fullmatch(c) for c in rust_changed)
        rust = sorted({"tiers" if TIERS_READS.fullmatch(c) else Path(c).stem for c in rust_changed
                       if TIERS_READS.fullmatch(c) or (root / c).is_file()}) if only_tests else []
    cache, chosen, real, everywhere = {}, {}, root.resolve(), "it reads the whole repository"
    changed_abs = {(root / c).resolve(): c for c in changed}
    named = [(c, CASE_LOCAL.match(c)) for c in changed if not NOT_BY_NAME.search(c)]
    cases = {m[1]: c for c, m in reversed(named) if m}  # each case with a changed file: the first one, to say why
    new_tests = {c for c in changed if unregistered_suite(root, c)}
    # A module that is gone resolves to no file: whatever still imports its name uses it.
    deleted = [Path(c) for c in changed
               if c.endswith(".py") and not (root/c).exists() and not case_of(c) and not Path(c).name.startswith("test_")]

    @functools.cache
    def direct_of(file):
        used = _direct(file, modules, cache, real)
        if deleted:
            names, loads = _imports(file, _loaders(modules, cache), cache)
            # A deleted short name like util.py no longer resolves in _direct. The loader still names it.
            named = {module for module, *_ in names} | {Path(path).name for path in loads}
            used = [*used, *(real / c for c in deleted if c.name in named or (c.parent.name if c.name == "__init__.py" else c.stem) in named
                             or c.name == "__init__.py" and (real / c).parent in file.parents)]
        return used

    tests = {rel: test for rel in sorted({r["file"] for r in doc["python"]} | new_tests) if (test := (root / rel).resolve()).exists()}
    fixture_inputs = {}
    # The disposable runner can have no policy directory or strategy reader.
    if (root / "llm-dlc/regressions/strategies").is_dir():
        from build.checks import claim_strategy
        fixture_inputs = claim_strategy.fixture_inputs(real, changed)
    python = [f for f in changed_abs if f.suffix == ".py"]
    if not (fixture_inputs or named or python or new_tests or tests.keys() & set(changed)):  # records alone, which no test imports or is taken to name
        return rust, {rel: everywhere for rel in tests if rel in quick_tests.EVERYWHERE}
    modules = _python_modules(root)
    if keep := FACTS_KEPT if real == ROOT else None:
        _facts(cache).load(keep)
    users = importers(python, tests.values(), direct_of) if python else {}
    scripts = {}  # for each test that nothing else chose, the scripts it runs as commands
    contract = next((c for c in changed if pairs_test(c) or pairs_input(c)), None)
    briefing_input = next((c for c in changed if PAIRS_BRIEFING_INPUT.fullmatch(c)), None)
    for rel, test in tests.items():
        why = None
        if test in changed_abs:
            why = "it changed"
        elif rel in quick_tests.EVERYWHERE:
            why = everywhere
        elif contract and pairs_test(rel):
            why = f"it checks Pairs compatibility for {contract}"
        elif briefing_input and rel == "factory/test_pairs_briefing.py":
            why = f"it checks the offline Pairs briefing for {briefing_input}"
        elif hit := next((changed_abs[f] for f in python if test in users[f]), None):  # the first, as CHANGED lists them
            why = f"it imports {hit}" + ("" if (root / hit).exists() else ", which is gone")
        elif rel in fixture_inputs:
            why = fixture_inputs[rel]
        elif case_of(rel) in cases:
            why = f"it is a test of the case of {cases[case_of(rel)]}"
        else:
            direct = [test] + [m for m in _direct(test, modules, cache, real) if m.name not in SHARED]
            direct += _behind(direct[1:], modules, cache, real)
            own = _strings(test, cache)
            samples = (_facts(cache).of(test, "briefing examples", _briefing_examples)
                       if briefing_input and rel == "factory/test_pair_briefing_provider.py" else ())
            recordings = _recording_inputs(root, rel)
            text = "\n".join(_strings(f, cache) for f in dict.fromkeys(direct))
            lower = text.lower() if cases else ""
            # A test that reads every case names the cases' folder whole (`ROOT / "verification/projects"`), never one
            # case: it holds something of each case's code, so a case's changed Python file chooses it.
            every = cases and CASES in {s.strip().strip("/") for s in own.split("\n")}
            for c, case in named:
                if c in recordings:
                    why = f"{recordings[c]} {c}"
                    break
                # campaign_pilot.SOURCE supplies the manifest basename separately
                # from its directory. Only the exact path above is that input.
                if rel == PILOT_TEST and Path(c).name == Path(PILOT_MANIFEST).name and ("/" not in c or c not in text):
                    continue
                if case:  # a case's own file: by its path, its case's folder or its case's repository, never its name
                    if c in text or case[1] in text or case[2].lower() in lower:
                        why = f"it names {c}" if c in text else f"it names the case of {c}"
                        break
                    if every and c.endswith(".py"):
                        why = f"it reads every case's Python files ({CASES}), and {c} is one"
                        break
                elif c in samples:
                    why = f"it reads the briefing example {c}"
                    break
                elif _names(c, own, text):
                    why = f"it names {c}"
                    break
            if not why and python:
                scripts[rel] = dict.fromkeys(s for f in dict.fromkeys(direct) for s in _scripts(f, modules, cache, real))
        if why:
            chosen[rel] = why
    users = importers(python, {s for named in scripts.values() for s in named}, direct_of)
    for rel, named in scripts.items():
        if hit := next(((script, changed_abs[f]) for script in named for f in python if script in users[f]), None):
            shown = hit[0].relative_to(real).as_posix() if hit[0].is_relative_to(real) else hit[0].name
            chosen[rel] = f"it names {shown}, which imports {hit[1]}"
    chosen = {rel: chosen[rel] for rel in tests if rel in chosen}
    if keep:
        _facts(cache).save(keep)
    return rust, chosen


def case_lines(changed, chosen):
    """For a reader of `run --changed`: one line for each case with changed files of its own, saying how many they
    are and how many test files were chosen for them, so that a change of a case's helper that chooses nothing is
    not read as a selection that failed."""
    cases = {}
    for c in changed:
        if case := case_of(c):
            cases.setdefault(case, []).append(c)
    lines = []
    for case, files in cases.items():
        tests = sum(1 for why in chosen.values() if case + "/" in why)
        lines.append(f"  {len(files)} of them {'is' if len(files) == 1 else 'are'} the case "
                     f"{case.removeprefix('verification/projects/')}'s own: they choose the tests of that case alone "
                     f"(a test file in its folder, or one that imports or names it), here "
                     f"{f'{tests} test file(s)' if tests else 'none: what a case holds is run by its jobs'}")
    return lines


# Rust test binaries at a time: each runs its own tests on every CPU it sees, so a few are enough to keep a run's
# CPUs busy, and each more adds memory (a tool-tier test may have a JVM or javac running). Measured 2026-11-16 on six
# CPUs: three at a time took 403 s where one after another took 707 s, at a peak of 3.4 GB; so half the CPUs, at most
# four, and no more than one for each 1.5 GB of a job's memory limit, which leaves room for the Python files beside.
def _rust_jobs(environ=os.environ, cpus=None):
    jobs = min(4, int(float(environ.get("VERIFY_CPUS") or cpus or os.cpu_count() or 2)) // 2)
    if environ.get("VERIFY_MEMORY_LIMIT_MB"):
        jobs = min(jobs, int(float(environ["VERIFY_MEMORY_LIMIT_MB"])) // 1500)
    return max(1, jobs)


RUST_JOBS = _rust_jobs()
_OUT = threading.Lock()  # one line at a time, from the Rust binaries and the Python files ending together
# Python test files at a time: each is one process, mostly waiting on the processes its tests start. A job with a
# memory limit has two (the Rust binaries have the larger share of it).
PYTHON_JOBS = 2 if os.environ.get("VERIFY_MEMORY_LIMIT_MB") else max(1, min(14, (os.cpu_count() or 2) // 2))
BINARY_SECONDS = "test-binary-seconds.json"  # in cargo's target directory: what each test binary took the last time


def rust_seconds(doc):
    """Each Rust source file's tests' recorded seconds, summed: what orders the test binaries, longest first."""
    out = {}
    for r in doc.get("rust", []):
        out[r["file"]] = out.get(r["file"], 0) + ((r.get("cost") or {}).get("seconds") or 0)  # a new test has no time yet
    return out


def named_suite(name, root):
    """The repository path of a Python test file that somebody names, from the root or from where they are."""
    root = Path(root).resolve()
    path = next((p.resolve() for p in (root / name, Path(name)) if p.is_file()), root)
    rel = path.relative_to(root).as_posix() if path.is_relative_to(root) else ""
    if not unregistered_suite(root, rel):
        raise SystemExit(f"{name}: no Python test file of this checkout")
    return rel


def selected_runs(tier, doc, root, only, tests, test_threads, changed, reasons=False, files=()):
    """Resolve the candidate tests against the working tree, including unregistered tests. With FILES, only theirs."""
    if files or changed is not None:
        known = {r["file"] for r in doc["python"]}
        for rel in files or changed:
            if rel not in known and unregistered_suite(root, rel):
                if tier in ("proof", "timing"):
                    from build.checks import cost_inventory

                    doc["python"].extend(
                        {**r, "tier": r["cost"]}
                        for r in cost_inventory.python_tests(root, [root / rel])
                        if r.get("cost") == tier
                    )
                else:
                    doc["python"].append({"file": rel, "name": "", "tier": "unit"})
    if files:
        registered = {(r["file"], r["name"]) for r in doc["python"]}
        for rel in files:  # a new test beside slow ones is a reason to start the file, and so is an error in it
            try:
                names = quick_tests.texts((root / rel).read_text())
            except (SyntaxError, ValueError):
                names = [""]
            doc["python"] += [{"file": rel, "name": name, "tier": "unit"} for name in names if (rel, name) not in registered]
    runs = tier_runs(tier, doc, root, only, tests, test_threads)
    if files:
        return [r for r in runs if r[0] in files]
    if changed is not None:  # only the tests of what changed (CHANGED: repository paths)
        rust, chosen = changed_selection(root, doc, changed)
        engine = any(run_evidence.engine_prefix(c) and not c.endswith(".md") for c in changed)
        print(
            f"{len(changed)} changed file(s) reach {len(chosen)} Python test file(s)"
            + (f", cargo test{' --test ' + ' --test '.join(rust) if rust else ''}" if rust is not None else "")
            + (", engine workspace" if engine else "")
        )
        for rel, why in chosen.items() if reasons else ():
            print(f"  {rel}: {why}")
        for line in case_lines(changed, chosen):
            print(line)
        if rust and only != "python":
            selected = tier_runs(tier, doc, root, "rust", rust, test_threads)
            runs = [r for r in runs if r[0] != "cargo test"] + [r for r in selected if r[0] == "cargo test"]
        runs = [r for r in runs if (r[0] == "cargo test" and rust is not None)
                or (r[0] == ENGINE_RUN and engine) or r[0] in chosen]
    return runs


def python_results(runs, journal, retry, python_jobs, root, known, brief=False):
    """Run the Python test files. KNOWN times put the longest first and divide a file that would set the end alone.
    BRIEF prints no line for a file that passed."""
    failed, flaky, suites = [], [], []
    python = [r for r in runs if r[0] not in CARGO_RUNS]
    most = quick_tests.share([sum(quick_tests.expected(r, known).values()) for r in python], python_jobs)
    pieces = []  # (seconds, run, its attempt, which part of it)
    for run in python:
        parts = quick_tests.parts(run, known, most)
        attempt = run_evidence.Attempt(journal, *run, python=True, parts=[env for _, env in parts])
        pieces += [(seconds, run, attempt, part) for part, (seconds, _) in enumerate(parts)]
    if python_jobs > 1:
        pieces.sort(key=lambda piece: -piece[0])
    out_lock, again_later = _OUT, []

    def one(piece):
        _, run, attempt, part = piece
        if not attempt.execute(part):
            return  # the last part to end speaks for the file
        label, (first, output) = run[0], attempt.end()

        def summary(text):
            ran, outcome = PY_RAN_LINE.findall(text), PY_OUTCOME_LINE.findall(text)
            return f"{label}: {ran[-1] if ran else 'no tests ran'}, {outcome[-1] if outcome else 'incomplete'}"

        with out_lock:
            if first["exit"] == 0 and first["complete"]:
                detail = f" [{first['executed']} executed; {first['skipped']} skipped]" if first["skipped"] else ""
                if not brief:
                    print(f"ok   {summary(output)}{detail}", flush=True)
                suites.append(run_evidence.suite(label, first, "clean-pass"))
            elif retry and first["complete"] and first["exit"] == 1 and run_evidence.failure_names(first):
                again_later.append((run, first))
            else:
                print(f"FAIL {summary(output)}\n{output}", flush=True)
                failed.append(label)
                suites.append(run_evidence.suite(label, first, "failed/incomplete", first))

    def rerun(run, first):
        label, argv, env, cwd = run
        failed_names = sorted(run_evidence.failure_names(first))
        # One process for all of them: a file with thirty failures would otherwise start thirty, one after another.
        only = {"ITL_TESTS_LEFT_OUT": "", "ITL_TESTS_ONLY": "\n".join(map(unittest_evidence.name, failed_names))}
        again, output = journal.attempt(label, argv, {**env, **only}, cwd, 2, python=True,
                                        case=failed_names[0] if len(failed_names) == 1 else None)
        passed = {c["name"] for c in again["cases"] if c["status"] == "passed"}
        # An exit code that no test explains (a clean-up of the class, say) clears nothing.
        sound = again["complete"] and (again["exit"] == 0 or run_evidence.failure_names(again))
        cleared = [case for case in failed_names if sound and case in passed]
        unresolved = sorted(set(failed_names) - set(cleared))
        if cleared and not unresolved:
            names = ", ".join(cleared)
            final = {**first, "failed": 0, "errors": 0}
            summary = (
                f"{label}: Ran {len(first['cases'])} tests in {again['seconds']:.3f}s, OK "
                f"(skipped={first['skipped']}) [{first['executed']} executed; {first['skipped']} skipped]"
            )
            print(f"FLAKY {summary} (verified retry: {names}; first: {journal.folder / first['log']})", flush=True)
            flaky.append(label)
            suites.append(run_evidence.suite(label, final, "verified-retry", first))
        else:
            print(
                f"FAIL {label}: retry did not clear {unresolved}; "
                f"first: {journal.folder / first['log']}; retry: {journal.folder / again['log']}\n{output}",
                flush=True,
            )
            failed.append(label)
            record = run_evidence.suite(label, first, "failed/incomplete", first)
            unresolved_set = set(unresolved)
            record["failed"] = sum(c["status"] == "failed" for c in first["cases"] if c["name"] in unresolved_set)
            record["errors"] = sum(c["status"] == "error" for c in first["cases"] if c["name"] in unresolved_set)
            if cleared:
                record["recoveredCases"] = cleared
            suites.append(record)

    if python_jobs > 1 and len(pieces) > 1:
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=python_jobs) as pool:
            list(pool.map(one, pieces))
    else:
        for piece in pieces:
            one(piece)
            # One after another, a file's second run follows it at once, as before.
            for item in again_later:
                rerun(*item)
            again_later.clear()
    for item in again_later:
        rerun(*item)
    if Path(root).resolve() == ROOT:  # this repository's times only
        with contextlib.suppress(OSError):
            quick_tests.save([r for r in journal.rows if r["complete"] and "setup" in r and r["target"].endswith(".py")])
    order = [r[0] for r in runs]
    return sorted(failed, key=order.index), sorted(flaky, key=order.index), suites


def linked_guards(root, *change):
    """Compare the guards of earlier defects with a run that is about to start (guard_evidence.planned, CHANGE as there). The answer
    gives their rows, for a finished run with its results, or None. It is advice: whatever goes wrong here, the run says so and goes on."""
    def tried(ask):
        try:
            from build.checks import guard_evidence

            return ask(guard_evidence)
        except Exception as problem:
            print(f"guards of earlier defects: not compared, {type(problem).__name__}: {problem}")

    plan = tried(lambda tool: tool.planned(root, *change))
    return lambda run=None: None if plan is None else tried(lambda tool: tool.selection(root, plan, run))


QUICK_ONLY_SCOPE = "--quick-only needs default-tier Python files or --changed/--from, without --whole, --slow or --only rust"


def full_default(tier, changed, only, tests, files, path):
    """The same scope earns coverage and checks every caller, including ones left untouched."""
    return tier == "default" and changed is None and not (only or tests or files) and Path(path) == INVENTORY


def run_tier(
    tier,
    path=INVENTORY,
    root=ROOT,
    only=None,
    tests=(),
    test_threads=None,
    dry_run=False,
    serial=False,
    retry=True,
    changed=None,
    rust_jobs=1,
    python_jobs=1,
    tally=None,
    evidence=None,
    lock_wait=0,
    workload="ordinary",
    slow=False,
    parents=(),
    files=(),
    quick_only=False,
    no_slow_exceptions=False,
    focus=None,
):
    """Run one tier and report a verified retry separately from a clean pass.

    With CHANGED, what differs from the revisions PARENTS, only the quick tests run (quick_tests.py), unless SLOW. With
    FILES, only the quick tests of these. The default tier of this repository also asks the recorded runs (replay.py), and its whole history where slow tests run.

    Discover Rust executables before scheduling them so one failure never hides unstarted targets.
    Each executable can retry an identified case once. A long Python file can run in parts side by side. Python
    retries a file's failed cases, and only those, after other Python files finish and checks that each executed and passed.
    The attempt journal keeps both results.
    """
    stay_here()
    if no_slow_exceptions and not quick_only:
        print("--no-slow-exceptions requires --quick-only", file=sys.stderr)
        return 2
    if focus and (files or changed is not None or tier != "default" or slow or only or tests or test_threads is not None):
        print("fixture selection cannot be combined with another test scope", file=sys.stderr)
        return 2
    if quick_only and (tier != "default" or slow or only == "rust" or not files and changed is None and not focus):
        print(QUICK_ONLY_SCOPE, file=sys.stderr)
        return 2
    selection_start = time.monotonic()
    doc = json.loads(Path(path).read_text())
    registered = len(doc.get("python", ()))
    runs = selected_runs(tier, doc, root, "python" if focus else only, tests, test_threads, changed, dry_run, files)
    changed_scope = "files-quick" if files else "changed" if slow else "changed-quick"
    part = bool(files) or changed is not None
    here = Path(root).resolve() == ROOT
    full = not focus and full_default(tier, changed, only, tests, files, path)
    # The small writer rehearsal copies this runner without Factory's checker or policies.
    cold = here and full and ((ROOT / "factory/base/deprecation.py").exists() or (ROOT / "factory/deprecations").exists())
    replay_selected = here and tier == "default" and only != "rust" and not tests and not files and not focus
    replay_only = replay_selected and any(f.startswith(("replays/", "llm-dlc/regressions/")) for f in changed or ())
    reached = runs
    again = None  # No quick selection. An empty list means the selector drew nothing.
    selection = None
    filtered = {}
    focused = None
    if focus:
        from build.checks import fixture_selection
        problems = quick_tests.TimingProblems()
        known = quick_tests.times(problems=problems, root=Path(root))
        try:
            focused = fixture_selection.plan(Path(root).resolve(), doc, focus, known, problems)
            runs = fixture_selection.restrict(runs, focused)
        except (ValueError, OSError, KeyError, TypeError, SyntaxError) as exc:
            print(f"Fixture selection refused · {exc}", file=sys.stderr)
            return 2
        stop = fixture_selection.limits(Path(root), runs, doc["python"], focused, known, problems,
                                        quick_only=quick_only, agent=person.in_agent_session(), preview=dry_run)
        if dry_run or stop:
            print(*fixture_selection.describe(focused), sep="\n")
            print(fixture_selection.PREFIX + json.dumps(focused, separators=(",", ":")), flush=True)
            if stop:
                print(stop, file=sys.stderr)
            return int(bool(stop))
        if focused.get("singleAttempt"):
            retry = False
    elif tier == "default" and part and not slow:
        # selected_runs appends discovery rows, including empty placeholders for unregistered files.
        # Decide before creating even an empty receipt or starting the Rust and replay workers.
        problems = quick_tests.TimingProblems()
        known = quick_tests.times(problems=problems, root=Path(root))
        whole = quick_tests.automatic_whole(files) if quick_only else None
        if no_slow_exceptions:
            whole = set()
        stop = quick_tests.timing_stop(runs, doc["python"][:registered], doc["python"][registered:],
                                       known, problems, Path(root), files or changed, parents, whole=whole)
        if not stop:
            try:
                selection = {}
                once = quick_tests.quick_once(problems=problems, root=Path(root)) if here and changed else {}
                runs, _, again = quick_tests.only(runs, doc, changed or (), parents, Path(root), known,
                                                  once, record=(registered, selection), filtered=filtered)
                selection["request"] = quick_tests.request(problems, parents, files, only, tests, quick_only,
                                                           no_slow_exceptions, changed=changed, reached=reached,
                                                           rosters=selection["files"])
            except quick_tests.ComparisonError as error:
                stop = (f"Quick tests stopped before launch · {error}\n"
                        "Check the source and comparison revision, then preview the same change again with --dry-run.")
        if quick_only and not stop:
            stop = quick_tests.quick_only_stop(Path(root), runs, doc["python"][:registered], known, again, whole,
                                               named=bool(files))
            if stop and dry_run:
                quick_tests.show_preview(Path(root), reached, runs, doc["python"][:registered], selection, known,
                                         once if changed else {}, changed_scope, python_jobs)
        if selection:
            selection["draw"] = again
            selection["omissions"] = quick_tests.omission_groups(filtered, doc["python"][:registered], doc["python"][registered:])
        if stop:
            if filtered:
                print(*quick_tests.omissions(filtered, selection["omissions"], None, bool(files)), sep="\n")
            sys.stdout.flush()  # Factory combines both streams and keeps the final diagnostic.
            print(stop, file=sys.stderr)
            if selection:
                print(quick_tests.refused_selection(selection, changed_scope), file=sys.stderr)
            return 1
        if again:
            print("  usually left out, now measured again: " + ", ".join(again))
    else:
        known = quick_tests.times(root=Path(root)) if here else {}
    # The replays run beside the tests, or for a change of theirs alone.
    guards = linked_guards(Path(root).resolve(), changed, doc, reached, runs, replay_selected and bool(runs or replay_only)) if changed else None

    def show_guards(rows):
        if filtered:
            print(*quick_tests.omissions(filtered, selection["omissions"], rows, bool(files)), sep="\n")
        if rows:
            from build.checks import guard_evidence

            print(*guard_evidence.told(rows), sep="\n")

    if dry_run and selection is not None and only != "rust":
        quick_tests.show_preview(Path(root), reached, runs, doc["python"][:registered], selection, known,
                                 once if changed else {}, changed_scope, python_jobs)
    if part:
        if not runs and not replay_only:
            if dry_run:
                show_guards(guards and guards())
            else:
                from build.checks import default_run

                identity = default_run.tree_of("@", root)
                empty = run_evidence.Run(
                    root, changed_scope, [], identity[0] if identity else None, {}, lock_wait, workload=workload,
                    quick_selection=selection
                )
                empty.doc["selectionSeconds"] = empty.begin - selection_start
                empty.finish([], [], [], guards, remeasurement=again)
                if evidence is not None:
                    evidence.update(empty.doc)
                show_guards(empty.doc.get("guardSelection"))
            print(f"{tier} tier: nothing to run " + ("in these files" if files else "for what changed"))
            return 0
    if tier in ("proof", "timing") and not any(label not in CARGO_RUNS for label, *_ in runs) and only != "rust":
        print(f"python: no {tier}-tier tests")
    if dry_run:
        if cold:
            print("deprecations · check every caller before the full default run")
        for label, argv, env, cwd in runs:
            print(_shown(argv, env))
        if replay_selected:
            print("python3 lib/tools/replay.py run" + (" --history" if slow or changed is None else ""))
        show_guards(guards and guards())
        return 0
    # A folder of this run's own for what the tools keep (tests_own), gone with the run: a state folder left by an
    # earlier run could hold a journal of an operation its test never finished, for the next one to recover.
    own = os.environ.pop("ITL_TEST_GUARD_ROOT", None)
    if not own:
        own = tempfile.mkdtemp(prefix="itl-tests-own-")
        atexit.register(shutil.rmtree, own, True)
    # Their temporary files go there too. The verifier keeps the work folder of a check that names none, and a killed
    # test keeps its own: tens of thousands filled a disk twice (VF-036; the user, 2026-12-23).
    scratch = Path(own) / "tmp"
    scratch.mkdir(exist_ok=True)
    runs = [(label, argv, {**env, **tests_own(own), "TMPDIR": str(scratch)}, cwd) for label, argv, env, cwd in runs]
    cargo = [r for r in runs if r[0] in CARGO_RUNS]
    from concurrent.futures import ThreadPoolExecutor
    from build.checks import default_run

    identity = default_run.tree_of("@", root)
    scope = "fixture-selection" if focus else tier + "-selection"
    if part:
        scope = changed_scope
    elif full:
        scope = "full-default"
    if cold:
        from factory.base import deprecation

        report = deprecation.local(ROOT, cold=True)
        print(*deprecation.lines(report), sep="\n", flush=True)
        if not report["ok"]:
            return 1
        if identity and identity[1] != report["candidate"]:
            print("The working copy moved during the deprecation check. Run it again.", file=sys.stderr)
            return 1
    journal = run_evidence.Run(
        root,
        scope,
        [r[0] for r in runs],
        identity[0] if identity else os.getenv("VERIFY_SOURCE_TREE"),
        {"rust": 1 if serial or tier in ("proof", "timing") else max(1, rust_jobs), "python": max(1, python_jobs), "testThreads": test_threads},
        lock_wait,
        workload="fixture" if Path(root) != ROOT and workload == "ordinary" else workload,
        quick_selection=selection,
        fixture_selection=focused,
    )
    journal.doc["selectionSeconds"] = journal.begin - selection_start
    journal.doc["context"] = os.environ.get("ITL_TEST_CONTEXT", "command")
    journal.doc["treeBasis"] = "working-copy snapshot" if identity else ("frozen job input" if journal.doc["tree"] else "unknown")
    journal.doc["sourceCommit"] = os.environ.get("VERIFY_SOURCE_COMMIT")
    if cold:
        journal.doc["deprecations"] = report

    def rust():
        jobs = 1 if serial or tier in ("proof", "timing") else rust_jobs
        only_cases = None
        if tier in ("proof", "timing") and doc.get("rust"):
            only_cases = {}
            for r in doc["rust"]:
                if r["tier"] == tier and r.get("ignored") is not None:
                    only_cases.setdefault(_rust_target(r["file"], root), []).append(r["name"])
            only_cases = {k: sorted(v) for k, v in only_cases.items()}
        def workspace(entry, slots):
            label, argv, env, cwd = entry
            return label, rust_test_run.run(argv, env, cwd, jobs, rust_seconds(doc), root, journal, retry, BINARY_SECONDS,
                                            only_cases=only_cases, slots=slots)

        return rust_test_run.workspaces(cargo, workspace, jobs, limited=bool(os.environ.get("VERIFY_MEMORY_LIMIT_MB")))

    background = ThreadPoolExecutor(max_workers=1) if cargo and not serial else None
    future = background.submit(rust) if background else None
    replays = None
    if replay_selected:
        outcomes = scratch / "replays.json"
        replays = subprocess.Popen([sys.executable, str(ROOT / "lib/tools/replay.py"), "run", "--outcomes", str(outcomes),
                                    *([] if changed is not None and not slow else ["--history"])],
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    failed, flaky, suites = python_results(runs, journal, retry, python_jobs, root, known, brief=changed is not None)
    if replays:  # a difference is a warning: the change may intend it
        said = replays.communicate()[0].rstrip()
        journal.saved_replays(outcomes, replays.returncode)
        if replays.returncode or not said:
            said = f"replays: incomplete (exit {replays.returncode})\n{said}"
        journal.doc["replays"] = said.partition("\n")[0]
        if ": not run," in said:
            journal.doc["replays"] += " (some components did not run)"
        print(said, flush=True)
    if cargo:
        try:
            for label, (ok, retried, records) in (future.result() if future else rust()):
                suites.extend(records)
                if not ok:
                    failed.insert(0, label)
                elif retried:
                    flaky.append(label)
        finally:
            if background:
                background.shutdown()
    if identity:
        end = default_run.tree_of("@", root)
        journal.doc["endTree"] = end[0] if end else None
        journal.doc["treeVerified"] = bool(end and default_run.covers(identity[0],end[0],root))
    journal.finish(sorted(suites, key=lambda r: r["target"]), failed, flaky, guards, remeasurement=again)
    if evidence is not None:
        evidence.update(journal.doc)
    if focused:
        print(*fixture_selection.describe(focused), sep="\n")
    show_guards(journal.doc.get("guardSelection"))
    line = (
        f"{tier} tier: {len(runs) - len(failed)} of {len(runs)} passed"
        + (f"; failed: {', '.join(failed)}" if failed else "")
        + (f"; flaky: {', '.join(flaky)}" if flaky else "")
    )
    if journal.doc.get("treeVerified") is False:
        line += "; incomplete: the tested inputs changed during execution"
    print(line)
    if tally is not None:  # the caller's list, given the summary line
        tally.append(line)
    return int(journal.doc["result"] == "failed/incomplete")


# --- the lint: the tags, the sources and the inventory agree ----------------------------------------------------

PROXY = re.compile(r";\s*proxy:\s*(.+?)\s*$", re.S)
PROOF_PREFIX = "cost:proof: "
TIMING_PREFIX = "cost:timing: "


def _ignored_reason(test, lang):
    """A test's non-default tag as the inventory records it: (kind, reason) where kind is 'proof', 'timing', or None."""
    if lang == "rust":
        ignore = test["ignore"]
        if ignore is None:
            return None, None
        return ("timing" if ignore.startswith(TIMING_PREFIX) else "proof"), ignore
    if test["cost"] == "timing":
        return "timing", (test["reason"] or '@cost("timing")')
    if test["cost"] == "proof":
        return "proof", (test["reason"] or '@cost("proof")')
    return None, None


def _lint_language(rows, tests, lang, root):
    from build.checks import cost_inventory as ci
    problems = []
    inv = {(r["file"], r["name"]): r for r in rows}
    src = {(t["file"], t["name"]): t for t in tests}
    fix = "run `python3 lib/tools/test_costs.py estimate`"
    for f, n in sorted(src.keys() - inv.keys()):
        problems.append(f"{f}::{n}: not in the inventory: {fix}")
    for f, n in sorted(inv.keys() - src.keys()):
        problems.append(f"{f}::{n}: in the inventory, but no such test: {fix}")
    # A proxy is any test of the same language that runs by default, named in full or (Rust) by its last segment.
    runs, non_default = set(), set()
    for (f, n), t in src.items():
        names = {n, n.rsplit("::", 1)[-1]}
        (runs if _ignored_reason(t, lang)[0] is None else non_default).update(names)
    for key in sorted(src.keys() & inv.keys()):
        t, r = src[key], inv[key]
        where = f"{key[0]}::{key[1]}"
        kind, reason = _ignored_reason(t, lang)
        if r.get("ignored") != reason or r["calls"] != t["calls"]:
            problems.append(f"{where}: the inventory is out of date (what it calls, or its proof tag): {fix}")
        if "unlisted" in r:
            problems.append(f"{where}: {r['unlisted']}")
        if lang == "python" and t["skip"] is not None:
            problems.append(f"{where}: skipped unconditionally ({t['skip']!r}): a test set aside for its cost is "
                            f"@cost(\"proof\", \"WHAT IT RUNS, ~TIME; proxy: TEST\") or @cost(\"timing\", \"WHY\")")
        if kind == "timing":
            if lang == "rust" and not reason[len(TIMING_PREFIX):].strip():
                problems.append(f"{where}: its timing tag gives no reason (`{TIMING_PREFIX}WHY`)")
            if lang == "python" and (t["reason"] is None or not t["reason"].strip()):
                problems.append(f"{where}: @cost(\"timing\") without a reason: say why it depends on load or timing "
                                f"and what is no longer checked by default")
            if PROOF_CALLS.keys() & set(t["calls"]):
                tools = " and ".join(PROOF_CALLS[c] for c in t["calls"] if c in PROOF_CALLS)
                problems.append(f"{where}: calls {tools}; tag it as proof tier, not timing tier")
        elif kind == "proof":
            if lang == "rust" and not reason.startswith(PROOF_PREFIX):
                problems.append(f"{where}: its ignore reason doesn't start with {PROOF_PREFIX!r} or {TIMING_PREFIX!r}: {reason!r}")
            if lang == "python" and t["reason"] is None:
                problems.append(f"{where}: @cost(\"proof\") without a reason: give what it runs, about how long, and "
                                f"its proxy")
            m = PROXY.search(reason)
            if not m:
                problems.append(f"{where}: its proof tag names no proxy (`; proxy: TEST`, or `; {NONE_YET}`)")
            elif m[1] != "none yet":
                for proxy in (x.strip() for x in m[1].split(",")):
                    if proxy in runs:
                        continue
                    problems.append(f"{where}: its proxy {proxy} is " + ("itself non-default: a proxy runs by default"
                                                                       if proxy in non_default else "no test"))
        if kind is None and PROOF_CALLS.keys() & set(t["calls"]) and r.get("retier") != "pending":
            tools = " and ".join(PROOF_CALLS[c] for c in t["calls"] if c in PROOF_CALLS)
            problems.append(f"{where}: calls {tools} but isn't proof tier: tag it "
                            + ("#[ignore = \"cost:proof: …; proxy: TEST\"]" if lang == "rust"
                               else "@cost(\"proof\", \"…; proxy: TEST\")")
                            + " and queue it, or a person lists it as retier: pending")
    by_file = {}
    for (f, n), r in inv.items():
        by_file.setdefault(f, {})[n] = r
    for f in sorted({k[0] for k in src}):
        text, rows_of = (root / f).read_text(), by_file.get(f, {})
        _, changed = ci.cost_decorators(text, f, rows_of, root) if lang == "python" else ci.tier_calls(text, f, rows_of)
        if changed:
            problems.append(f"{f}: {changed} tests' tier tags aren't what the inventory asks for: run "
                            f"`python3 lib/tools/test_costs.py tag {f}`")
    return problems


def lint(path=INVENTORY, root=ROOT, only=None):
    """What is wrong with the tests' tier tags, as a list of problems (empty when all is well). Read from the sources,
    against the inventory at PATH:
    - every test is in the inventory, every test it names exists, and what it records of each (what the test calls,
      its proof tag) is current;
    - every proof tag is `cost:proof: WHAT IT RUNS, ~TIME; proxy: TEST` (in Python, `@cost("proof", "...; proxy:
      TEST")`, and no unconditional `@unittest.skip`), and its proxy is a test that runs by default, or `none yet`
      for a test on the inventory's list;
    - no test outside the proof tier calls JBMC or TLC, except the inventory's `retier: pending` tests;
    - every test's tier tag (`tool_tier!`, `@cost`) is the one its row asks for;
    - no row joined the `retier: pending` or `proxy: none yet` list without a person (`unlisted`)."""
    from build.checks import cost_inventory as ci
    doc = json.loads(Path(path).read_text())
    problems = []
    if only != "python":
        problems += _lint_language(doc["rust"], ci.rust_tests(root), "rust", root)
    if only != "rust":
        problems += _lint_language(doc["python"], ci.python_tests(root), "python", root)
    return problems


def tag(files, path=INVENTORY, root=ROOT):
    """Give each test in FILES the tier tag its row in the inventory asks for, and take it away from a unit-tier
    test. In Rust the first statement: `tool_tier!()` for the tool tier, `tool_tier!(pending)` for `retier: pending`,
    none for an ignored test. In Python the decorator: `@cost("tool")`, `@cost("pending")`, or `@cost("proof")` for a
    test the default run already skips, with the import of `cost` while one is left. Returns {file: tests changed}."""
    from build.checks import cost_inventory as ci
    doc = json.loads(Path(path).read_text())
    rows = {}
    for r in doc["rust"] + doc["python"]:
        rows.setdefault(r["file"], {})[r["name"]] = r
    out = {}
    for f in files:
        p = Path(f).resolve()
        rel = str(p.relative_to(root))
        if rel not in rows:
            raise SystemExit(f"{rel}: no tests of it in {path}")
        retag = ci.cost_decorators if rel.endswith(".py") else ci.tier_calls
        src, n = retag(p.read_text(), rel, rows[rel])
        if src != p.read_text():
            p.write_text(src)
        out[rel] = n
    return out


# A test run's processes come after verification jobs (1000, verification/pipeline.py job_oom_score_adj) and before
# the agents, watchers and terminals (0) in the kernel's kill order, should the machine run out of memory.
TEST_OOM_SCORE_ADJ = 500


def join_kill_order(adj=TEST_OOM_SCORE_ADJ, path=Path("/proc/self/oom_score_adj")):
    """Raise this process's oom_score_adj to adj, which everything it starts inherits. Raising needs no privilege; a
    process already later in the order (higher) keeps its place. Returns the value it now has, or None."""
    try:
        current = int(path.read_text().split()[0])
        if current < adj:
            path.write_text(f"{adj}\n")
            current = adj
        return current
    except (OSError, ValueError, IndexError):
        return None


def main(argv=None):
    stay_here()
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["watch"]:
        rest = argv[1:]
        return watch(rest[1:] if rest[:1] == ["--"] else rest)
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    inv = sub.add_parser("investigate", help="record an investigation using a passing replay of the original cases and tree")
    inv.add_argument("original")
    inv.add_argument("--replay",required=True)
    inv.add_argument("--reason",required=True)
    sub.add_parser("feedback", help="summarize recorded attempts and agent wait times")
    history = sub.add_parser("history", help="inspect recorded estimates and test timings without running tests")
    history.add_argument("--itl", default="itl")
    history.add_argument("--offline", type=Path)
    history.add_argument("--at", metavar="HEAD", help="read through this ITL revision in the local journal or snapshot")
    history.add_argument("--json", action="store_true")
    shadow = sub.add_parser("shadow", help="compare cached source analysis with a fresh inventory at a Git commit",
                            description="Apply this checkout's estimator to a pinned writer input. Only a private cache is updated.")
    shadow.add_argument("revision", metavar="REV", help="Git render input commit, independent of the working copy")
    shadow.add_argument("--cache", type=Path, metavar="DIR", help="private directory outside the checkout (default under XDG_CACHE_HOME)")
    shadow.add_argument("--rebuild", action="store_true", help="ignore all previous file analysis")
    shadow.add_argument("--expect", metavar="SHA256", help="also require the inventory digest from a render receipt")
    shadow.add_argument("--json", action="store_true", help="include input identities, timings, counters and comparison details")
    m = sub.add_parser("measure", help="run everything and write the raw files and the inventory")
    m.add_argument("--out", required=True)
    m.add_argument("--test-threads", type=int,
                   default=int(float(os.environ.get("VERIFY_CPUS") or max(1, (os.cpu_count() or 2) // 2))),
                   help="tests at once (default: the job's CPUs, $VERIFY_CPUS)")
    m.add_argument("--source", default=os.environ.get("VERIFY_JOB_ID") or "a run of `measure`")
    i = sub.add_parser("inventory", help="rewrite the inventory from a measure run's raw files")
    i.add_argument("raw")
    i.add_argument("--source", default="a run of `measure`")
    i.add_argument("--path", default=str(INVENTORY))
    o = sub.add_parser("observe", help="publish measured test attempts from a measure run's raw directory")
    o.add_argument("raw", type=Path)
    o.add_argument("--attempt", required=True)
    o.add_argument("--tree", required=True)
    o.add_argument("--source", required=True)
    e = sub.add_parser("estimate", help="write the inventory from past runs and what each test calls, running nothing")
    e.add_argument("--path", default=str(INVENTORY))
    e.add_argument("--reuse", action="store_true", help="reuse unchanged test sources from a private cache. "
                   "Alternate evidence and exception changes always use fresh analysis")
    e.add_argument("--fetch", action="store_true", help="download published session logs not stored here")
    e.add_argument("--exclude", action="append", default=None, metavar="LOOP",
                   help="leave a loop's sessions out (default: test-cost, whose log changes with every commit)")
    e.add_argument("--list", action="append", default=[], metavar="FILE::NAME",
                   help="put a test on the retier-pending or proxy-none-yet list: for a person to decide, or for a "
                        "listed test that was renamed")
    t = sub.add_parser("tag", help="give a test file's tests the tier tag their row asks for (tool_tier! in Rust, "
                                   "@cost in Python)")
    t.add_argument("files", nargs="+")
    t.add_argument("--path", default=str(INVENTORY))
    r = sub.add_parser("run", help="run one tier: default (what runs inline), unit (the unit tier alone), proof "
                                   "(a pipeline job, never inline) or timing (load/timing-sensitive tests)")
    r.add_argument("files", nargs="*", metavar="FILE", help="only the quick tests of these Python test files, whatever changed")
    choice = r.add_mutually_exclusive_group()
    choice.add_argument("--case", metavar="STRATEGY/ID", help="one declared fixture pair, with --mode")
    choice.add_argument("--strategy", metavar="ID", help="all declared fixture pairs in one strategy, with --mode")
    r.add_argument("--mode", choices=("fixture", "real", "both"), help="exact members for --case or --strategy")
    r.add_argument("--tier", choices=RUN_TIERS, default="default")
    r.add_argument("--only", choices=("rust", "python"), help="one language")
    r.add_argument("--test", action="append", default=[], metavar="NAME", help="a Rust test binary (repeatable)")
    r.add_argument("--test-threads", type=int, help="Rust tests at once")
    r.add_argument("--dry-run", action="store_true", help="check quick timings and parent comparisons, show selected Python exceptions and print commands without running them. "
                   "Compare the Quick request scope digest with the saved run. A timing stop lists affected methods and discovery gaps. "
                   "An execution repeats these checks and makes its own draw for remeasurement")
    r.add_argument("--serial", action="store_true", help="cargo test after the Python files, not beside them")
    r.add_argument("--rust-jobs", type=int, default=RUST_JOBS, metavar="N",
                   help=f"Rust test binaries at a time (default {RUST_JOBS}: half of $VERIFY_CPUS or of the "
                        "machine's, at most 4, and one per 1.5 GB of $VERIFY_MEMORY_LIMIT_MB); 1 is plain cargo "
                        "test, one binary after another")
    r.add_argument("--python-jobs", type=int, default=PYTHON_JOBS, metavar="N",
                   help=f"Python worker limit (default {PYTHON_JOBS}). Use the same limit at preview and launch. "
                        "This does not limit the separate replay or Rust processes")
    r.add_argument("--no-retry", action="store_true", help="what fails is not run a second time")
    r.add_argument("--quick-only", action="store_true",
                   help="with files or --changed/--from, refuse the entire request before launch for a retained slow "
                        "Python method or an unresolved conflict. Only the three automatic whole suites are exempt. "
                        "Preview first. A refusal after selection reports its own draw and filter counts. "
                        "Rust timings are outside this check.")
    r.add_argument("--no-slow-exceptions", action="store_true",
                   help="with --quick-only, check the three automatic suites too when all slower methods are excluded")
    r.add_argument("--changed", action="store_true", help="only the quick tests that what changed in @ (jj diff) reaches, "
                   "also through other modules; cargo test when lib/, engine/ or core/engine/ changed. A case's own file "
                   "(verification/projects/OWNER/REPO/NUMBER/...) chooses the tests of its case alone. When @ is a merge, "
                   "what differs from any of its parents, not only the conflict resolution")
    r.add_argument("--from", dest="since", metavar="REV", help="with --changed: what changed since REV, not only in @")
    r.add_argument("--slow", "--indirect", action="store_true", help=f"with --changed: also the tests that take over "
                   f"{quick_tests.LIMIT} s, and all recorded runs. Only when the user says so (once called --indirect)")
    r.add_argument("--whole", action="store_true", help="every test of the default tier. An agent's session has to say so, "
                   "and only when the user asked for it")
    r.add_argument("--path", default=str(INVENTORY))
    lt = sub.add_parser("lint", help="check that the tests' tier tags, their sources and the inventory agree")
    lt.add_argument("--only", choices=("rust", "python"), help="one language")
    lt.add_argument("--path", default=str(INVENTORY))
    py = sub.add_parser("python", help="run one Python test file, test by test")
    py.add_argument("file")
    py.add_argument("--out", default=os.devnull, help="append per-test measurements as JSON lines")
    a = p.parse_args(argv)
    if a.command == "shadow":
        from build.checks import cost_view
        return cost_view.run(ROOT, a)
    if a.command == "measure":
        return measure(a.out, a.test_threads, a.source)
    if a.command == "inventory":
        write_inventory(a.raw, a.source, a.path)
        return 0
    if a.command == "observe":
        from build.checks import cost_inventory as ci
        print(f"{cost_observations.collect_raw(ROOT, a.raw, a.attempt, a.tree, a.source, ci)} measured test records")
        return 0
    if a.command == "history":
        if a.itl == "":
            p.error("--itl must not be empty")
        from build.checks import cost_events
        try:
            pages = cost_events.Events(ROOT, a.itl).pages(
                offline=a.offline, at=a.at, sources=(cost_events.SOURCE, cost_events.TIMING))
            rows = cost_events.observations(row for page in pages for row in page["events"])
        except (OSError, ValueError) as exc:
            print(f"test_costs.py history: {exc}", file=sys.stderr)
            return 1
        if a.json:
            print(json.dumps(rows))
        else:
            cost_events.describe(rows)
        return 0
    if a.command == "estimate":
        counts = {}
        doc = write_estimate(ROOT, a.path, a.fetch, tuple(a.exclude) if a.exclude is not None else ("test-cost",), a.list,
                             reuse=a.reuse, counts=counts)
        for lang, values in counts.items():
            print(f"{lang}  {values['reused']} files reused, {values['parsed']} parsed")
        for key in ("rust", "python"):
            rows = doc[key]
            tiers = {t: sum(r["tier"] == t for r in rows) for t in TIERS}
            print(f"{key}: {len(rows)} tests, {tiers}, {sum('estimated' in r['cost'] for r in rows)} estimated, "
                  f"{sum(r.get('retier') == 'pending' for r in rows)} retier pending")
            for r in rows:
                if "unlisted" in r:
                    print(f"  unlisted: {r['file']}::{r['name']}: {r['unlisted']}")
        return 0
    if a.command == "investigate":
        try:
            run_evidence.investigate(a.original,a.replay,a.reason)
        except (OSError,ValueError) as e:
            print(e,file=sys.stderr)
            return 1
        return 0
    if a.command == "feedback":
        run_evidence.report()
        return 0
    if a.command == "run":
        focus = None
        if a.case is not None or a.strategy is not None or a.mode is not None:
            if not (a.case or a.strategy) or not a.mode:
                p.error("choose --case STRATEGY/ID or --strategy ID and --mode fixture, real or both")
            if (a.whole or a.changed or a.since is not None or a.files or a.slow or a.tier != "default"
                    or a.only or a.test or a.test_threads is not None or Path(a.path) != INVENTORY):
                p.error("fixture selection cannot be combined with another test scope or inventory")
            focus = (a.case, a.strategy, a.mode)
        if a.no_slow_exceptions and not a.quick_only:
            p.error("--no-slow-exceptions requires --quick-only")
        if a.quick_only and (a.whole or a.slow or a.tier != "default" or a.only == "rust" or not (a.changed or a.since or a.files or focus)):
            p.error(QUICK_ONLY_SCOPE)
        if a.slow and not (a.changed or a.since):
            p.error("--slow needs --changed or --from")
        if a.files and (a.changed or a.since or a.only or a.test or a.tier != "default"):
            p.error("test files are a choice of their own: leave out --changed, --from, --only, --test and --tier")
        if a.whole and (a.changed or a.since or a.files):
            p.error("--whole is the run of everything: leave out --changed, --from and files")
        files = [named_suite(name, ROOT) for name in a.files]
        # A queued job and a promotion have been decided on. An older commit's runner, which a promotion can start, has no --whole.
        decided = a.whole or os.environ.get("VERIFY_JOB_ID") or os.environ.get("ITL_TEST_CONTEXT") == "promotion"
        some = focus or a.changed or a.since or files or a.test and a.only == "rust"  # --test alone leaves every Python test in
        if a.tier == "default" and not (some or a.dry_run or decided) and person.in_agent_session():
            print("this runs every test, also the slow ones, and only the user decides when. For the quick ones use `run --changed` or "
                  "`run FILE ...`, for one Rust binary `run --only rust --test NAME`. If the user asked for all of them, add --whole",
                  file=sys.stderr)
            return 2
        join_kill_order()
        changed = changed_paths(ROOT, a.since) if a.changed or a.since else None
        parents = [a.since] if a.since else parents_of(ROOT) if changed else []
        if changed:
            from build.checks import guard_links
            try:
                problems = guard_links.validate(ROOT, changed, parents)
            except (ValueError, OSError, SyntaxError, KeyError, TypeError) as exc:
                problems = [str(exc)]
            if problems:
                print("Guard metadata errors:", *problems, sep="\n  ")
                return 1
        if a.dry_run:
            return run_tier(a.tier, a.path, ROOT, a.only, a.test, a.test_threads, True, a.serial, not a.no_retry,
                            changed, a.rust_jobs, a.python_jobs, slow=a.slow, parents=parents, files=files,
                            quick_only=a.quick_only, no_slow_exceptions=a.no_slow_exceptions, focus=focus)
        from build.checks import default_run  # the lock, one run at a time, and the record a push's gate reads
        observation = None
        if (os.environ.get("ITL_EVENT_CLI") and os.environ.get("ITL_EVENT_ATTEMPTS") == "1"
                and not os.environ.get("ITL_UNDER_TEST")):
            try:
                from build.checks import cost_events
                observation = cost_events.run_request(ROOT, tier=a.tier, changed=changed is not None, only="python" if focus else a.only)
            except Exception as exc:
                print(f"ITL test request gap ({type(exc).__name__}).", file=sys.stderr)
        before_lock=time.monotonic()
        held = default_run.lock(ROOT)
        wait=time.monotonic()-before_lock
        # The whole default run, as it is run before a push, is recorded when it passes; a part of it is not.
        whole = not focus and full_default(a.tier, changed, a.only, a.test, files, a.path)
        started = default_run.Started(ROOT) if whole else None
        code = run_tier(a.tier, a.path, ROOT, a.only, a.test, a.test_threads, False, a.serial, not a.no_retry, changed,
                        a.rust_jobs, a.python_jobs, tally=(tally := []), evidence=(record := {}), lock_wait=wait,
                        workload=os.getenv("ITL_TEST_WORKLOAD","ordinary"), slow=a.slow, parents=parents, files=files,
                        quick_only=a.quick_only, no_slow_exceptions=a.no_slow_exceptions, focus=focus)
        if started and code == 0:
            started.passed(tally[-1] if tally else "passed", evidence=record)
        if whole:
            default_run.attempted(ROOT, code == 0)  # what `default_run.py after-merge` asks: when, and how it ended
        held.close()
        if observation is not None and record:
            try:
                cost_events.run_result(observation, record)
            except Exception as exc:
                print(f"ITL test result gap ({type(exc).__name__}).", file=sys.stderr)
        return code
    if a.command == "lint":
        problems = lint(a.path, ROOT, a.only)
        for line in problems:
            print(line)
        print(f"{len(problems)} problems" if problems else "the tier tags, the sources and the inventory agree")
        return 1 if problems else 0
    if a.command == "tag":
        for f, n in tag(a.files, a.path).items():
            print(f"{f}: {n} tests changed")
        return 0
    return run_python_file(a.file, a.out)


if __name__ == "__main__":
    with contextlib.suppress(ImportError):  # a copy without the recorder works all the same
        sys.path.append(str(ROOT / "engine/python"))
        import factory_launch
        if sys.argv[1:2] != ["shadow"]:
            factory_launch.join(ROOT)
    if sys.argv[1:2] in (["estimate"], ["lint"]):
        # These read the syntax tree of every test once and end. All of it stays in use, so the garbage collector
        # would go through it many times, and again at the exit, and find nothing.
        gc.disable()
        code = main()
        gc.freeze()
        sys.exit(code)
    sys.exit(main())
