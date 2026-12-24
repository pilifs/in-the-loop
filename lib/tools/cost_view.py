"""Private, disposable file analysis for a shadow test inventory.

Only the running checkout supplies code. The pinned tree supplies data. Each
comparison rediscovers targets and replays all timing and decision evidence.
Publish a complete new SQLite file only after comparison with a fresh estimate.
"""
from contextlib import closing, contextmanager, ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time

import cost_inventory as ci
import cost_observations
import rust_test_run
import test_costs as costs

SCHEMA = "test-cost-view/v1"
DATABASE = "test-cost-analysis.sqlite"
LANGUAGES = ("rust", "python")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def analyzer():
    """A cache cannot outlive the discovery and reduction rules that produced it."""
    sources = [Path(m.__file__).read_bytes() for m in (ci, costs, cost_observations, rust_test_run)]
    return digest(json.dumps([SCHEMA, sys.version, digest(Path(__file__).read_bytes()),
                              *map(digest, sources)]).encode())


def private(path):
    st = path.lstat()
    if st.st_uid != os.geteuid() or st.st_mode & 0o077:
        raise ValueError("the inventory cache must be private to this user")
    return st.st_mode


def checksum(header, records):
    """Check membership as well as contents. Even a file with zero tests has a row."""
    h = hashlib.sha256(header.encode())
    for row in records:
        h.update(json.dumps(row).encode())
    return h.hexdigest()


def load(path, version, rebuild):
    try:
        if not stat.S_ISREG(private(path)):
            raise ValueError("expected a regular inventory cache")
    except FileNotFoundError:
        return {}, "rebuild" if rebuild else "cold"
    if rebuild:
        return {}, "rebuild"
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            (header, expected), = db.execute("SELECT header, checksum FROM generation")
            records = list(db.execute("SELECT language, path, body FROM files ORDER BY language, path"))
        if checksum(header, records) != expected:
            return {}, "damaged"
        if json.loads(header)["analyzer"] != version:
            return {}, "rules changed"
        return {(lang, name): json.loads(body) for lang, name, body in records}, "incremental"
    except (sqlite3.Error, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return {}, "damaged"


def publish(path, header, files):
    # No writer shares this database. Old readers keep their inode through
    # replacement and a failed comparison never changes the installed generation.
    records = [(lang, name, json.dumps(body, separators=(",", ":"))) for (lang, name), body in sorted(files.items())]
    text = json.dumps(header, sort_keys=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        stage = Path(folder) / DATABASE
        stage.touch(mode=0o600)
        with closing(sqlite3.connect(stage)) as db, db:
            # A power cut can lose this cache. Rebuild it on any integrity failure.
            db.execute("PRAGMA synchronous=OFF")
            db.execute("PRAGMA journal_mode=MEMORY")
            db.execute("CREATE TABLE generation(header TEXT, checksum TEXT)")
            db.execute("CREATE TABLE files(language TEXT, path TEXT, body TEXT, PRIMARY KEY(language,path)) WITHOUT ROWID")
            db.executemany("INSERT INTO files VALUES(?,?,?)", records)
            db.execute("INSERT INTO generation VALUES(?,?)", (text, checksum(text, records)))
        size = stage.stat().st_size
        os.replace(stage, path)
        return size


def discover(root, old):
    """Recompute the ordered roster. Reuse only file results with identical inputs."""
    files, tests, hashes = {}, {}, {}
    counts = {lang: dict(parsed=0, reused=0) for lang in LANGUAGES}

    def fingerprint(name):
        if name not in hashes:
            path = root / name
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("invalid dependency in inventory cache")
            hashes[name] = digest(path.read_bytes()) if path.is_file() else None
        return hashes[name]

    def one(lang, path, context, analyze):
        name = path.relative_to(root).as_posix()
        key = lang, name
        prior = old.get(key)
        if (prior and prior["context"] == context and name in prior["inputs"]
                and all(fingerprint(f) == value for f, value in prior["inputs"].items())):
            entry = prior
            counts[lang]["reused"] += 1
        else:
            probes = {path}
            rows = analyze(probes)
            # A failed Python import probe matters if the name begins to resolve
            # nearer to the importing test on a later revision.
            names = sorted(p.relative_to(root).as_posix() for p in probes)
            entry = dict(context=context, inputs={f: fingerprint(f) for f in names}, tests=rows)
            counts[lang]["parsed"] += 1
        files[key] = entry
        tests[lang].extend(entry["tests"])

    tests["rust"] = []
    for target in ci.rust_files(root):
        binary, path, modules = target
        # Discovery has already resolved module paths and workspace membership.
        # Their order and the target binary affect the names in the listing.
        def rust(probes):
            probes.update(modules)
            crate = Path(binary).parents[1] if binary.startswith("engine/") else Path("lib")
            probes.add(root / crate / "Cargo.toml")
            if binary.startswith("engine/"):
                probes.add(root / "engine/Cargo.toml")
            return ci.rust_tests(root, targets=[target])

        one("rust", path, [binary, *[str(m.relative_to(root)) for m in modules]], rust)

    tests["python"] = []
    for path in costs.python_test_files(root):
        one("python", path, None, lambda probes: ci.python_tests(root, [path], probe=probes.add))
    return tests, files, counts


def first_difference(want, got):
    """Report identities and fields only, without dumping source or proof reasons."""
    for lang in LANGUAGES:
        a, b = want[lang], got[lang]
        def name(row):
            return row["file"] + "::" + row["name"]
        for left, right in zip(a, b):
            if name(left) != name(right):
                return dict(language=lang, field="order or membership", expected=name(left), actual=name(right))
            for key in sorted(left.keys() | right.keys()):
                if left.get(key) != right.get(key) or (key in left) != (key in right):
                    return dict(language=lang, test=name(left), field=key)
        if len(a) != len(b):
            return dict(language=lang, field="length", expected=len(a), actual=len(b))
    return dict(field=next((k for k in want if want[k] != got.get(k)), "serialization"))


def reset():
    ci.clear_python_cache()
    ci.rust_items.cache_clear()
    ci.blank.cache_clear()
    ci._kinds.cache_clear()


@contextmanager
def timed(times, name):
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        yield
    finally:
        times[name] = dict(seconds=round(time.perf_counter() - wall, 6),
                           cpuSeconds=round(time.process_time() - cpu, 6))


def compare(root, cache, commit, tree, *, rebuild=False, expect=None):
    """Read a fixed, privately staged tree. Neither path calls the inventory writer."""
    root = root.resolve()
    if not (root / cost_observations.BASELINE).is_file():
        raise ValueError("shadow comparison requires the frozen test-cost baseline")
    if cache.is_symlink():
        raise ValueError("expected a private inventory cache directory")
    cache = cache.resolve()
    if cache.is_relative_to(root):
        raise ValueError("keep the inventory cache outside the input tree")
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not stat.S_ISDIR(private(cache)):
        raise ValueError("expected a private inventory cache directory")
    path = cache / DATABASE
    times = {}
    version = analyzer()
    reset()
    try:
        with timed(times, "view"):
            old, state = load(path, version, rebuild)
            tests, files, counts = discover(root, old)
            doc = costs.estimate_from_tests(root, tests["rust"], tests["python"])
            content = costs.dumps(doc).encode()
        reset()
        with timed(times, "fresh"):
            reference = costs.estimate(root)
            wanted = costs.dumps(reference).encode()
    finally:
        reset()
    header = dict(schema=SCHEMA, commit=commit, tree=tree, analyzer=version, sha256=digest(content))
    tracked = root / "lib/tests/costs.json"
    report = dict(header, match=content == wanted, referenceSha256=digest(wanted), files=counts,
                  tests={lang: len(doc[lang]) for lang in LANGUAGES}, cache=state, times=times,
                  trackedSha256=digest(tracked.read_bytes()) if tracked.is_file() else None)
    if not report["match"]:
        report["difference"] = first_difference(reference, doc)
    if expect is not None:
        report["expectedSha256"] = expect
        report["receiptMatches"] = header["sha256"] == expect
    if report["match"] and report.get("receiptMatches", True):
        with timed(times, "publish"):
            report["cacheBytes"] = publish(path, header, files)
    return report


def run(root, args):
    from cost_view_tree import pinned
    home = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache")
    cache = args.cache or home / "in-the-loop/test-cost-view"
    try:
        if args.expect is not None and not re.fullmatch("[0-9a-f]{64}", args.expect):
            raise ValueError("expected a lowercase SHA-256 digest")
        if cache.resolve().is_relative_to(root.resolve()):
            raise ValueError("keep the inventory cache outside the checkout")
        times = {}
        with ExitStack() as stack:
            with timed(times, "prepare"):
                folder, commit, tree = stack.enter_context(pinned(root, args.revision))
            report = compare(folder, cache, commit, tree, rebuild=args.rebuild, expect=args.expect)
        report["times"] = {**times, **report["times"]}
        report["peakKiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except (OSError, ValueError, SyntaxError, KeyError, sqlite3.Error, subprocess.SubprocessError) as exc:
        print(f"test_costs.py shadow: {exc}", file=sys.stderr)
        return 1
    ok = report["match"] and report.get("receiptMatches", True)
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print(f"{commit}  {report['sha256']}  {report['cache']}")
        for lang, counts in report["files"].items():
            print(f"{lang}  {counts['reused']} files reused, {counts['parsed']} parsed")
        print("  ".join(f"{key} {val['seconds']:.3f} s" for key, val in report["times"].items()))
        print("view matches fresh estimate" if ok else f"comparison failed: {report.get('difference', 'receipt digest')}")
    return 0 if ok else 1
