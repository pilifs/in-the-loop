"""Discover Cargo targets first. A retry can certify only an exact match in the original executable."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import json
from pathlib import Path
import re
import threading
import time
import tomllib

from build.checks import run_evidence as evidence
import javac_cache


PRINTING = threading.Lock()  # a binary's lines stay together, also beside another workspace's


def engine_workspace(root):
    """A sparse tree may omit the engine. An ambiguous or redirected workspace cannot supply a test plan."""
    found = []
    for prefix in evidence.ENGINE_PREFIXES:
        manifest = root / prefix / "Cargo.toml"
        if manifest.exists() or manifest.is_symlink():
            if not manifest.is_file() or manifest.resolve() != root.resolve() / prefix / "Cargo.toml":
                raise ValueError(f"expected a regular engine manifest at {prefix}Cargo.toml")
            found.append(manifest.parent)
    if len(found) > 1:
        raise ValueError("two engine workspaces: engine/Cargo.toml and core/engine/Cargo.toml")
    return found[0] if found else None


def engine_packages(root):
    """The engine workspace root and its direct member crates, excluding build output."""
    if engine := engine_workspace(root):
        yield engine
        for path in sorted(engine.iterdir()):
            if path.name != "target" and (path / "Cargo.toml").is_file():
                if path.is_symlink() or (path / "Cargo.toml").is_symlink():
                    raise ValueError(f"indirect engine package: {path.relative_to(root)}")
                yield path


def executables(output, root, cwd, env, harness_args, build_failed):
    units = []
    for line in output.splitlines():
        try:
            message = json.loads(line)
        except ValueError:
            if build_failed:
                print(line)
            continue
        if not isinstance(message, dict):
            continue
        if message.get("reason") == "compiler-message" and build_failed:
            print(message["message"].get("rendered", ""))
        if (
            message.get("reason") != "compiler-artifact"
            or not message.get("executable")
            or not message.get("profile", {}).get("test")
        ):
            continue
        source = Path(message["target"]["src_path"])
        name = str(source.relative_to(root)) if source.is_relative_to(root) else str(source)
        where = Path(message["manifest_path"]).parent if message.get("manifest_path") else cwd
        units.append((name, [message["executable"], *harness_args], where, {**env, "CARGO_MANIFEST_DIR": str(where)}))
    return units


def retries(name, argv, where, env, journal, first):
    base = argv[:argv.index("--exact")] if "--exact" in argv else argv
    cleared = []
    for case in sorted(evidence.failure_names(first)):
        attempt, _ = journal.attempt(name, [*base, "--exact", case], env, where, 2, case=case)
        observed = [(c["name"], c["status"]) for c in attempt["cases"]]
        if attempt["exit"] == 0 and attempt["complete"] and observed == [(case, "passed")]:
            cleared.append(case)
    return cleared


def target(unit, journal, retry, print_lock):
    name, argv, where, local = unit
    if name == "lib/tests/recorded_claims.rs":
        argv = [*argv, "--show-output"]
    planned = None
    doctests = name.endswith("--doc")
    if not doctests:
        listing, text = journal.attempt(name, [*argv, "--list"], local, where, build=True)
        names = re.findall(r"^(.+): test$", text, re.M)
        total = re.search(r"^(\d+) tests?, \d+ benchmarks?$", text, re.M)
        if listing["exit"] != 0 or not total or int(total[1]) != len(names):
            print(f"FAIL {name}: the harness did not enumerate its selection; see {journal.folder / listing['log']}")
            return evidence.suite(name, listing, "failed/incomplete"), [], 0
        if "--exact" in argv and (gone := sorted(set(argv[argv.index("--exact") + 1:]) - set(names))):
            print(f"FAIL {name}: the inventory lists tests that this binary doesn't have: {gone}")
            return evidence.suite(name, listing, "failed/incomplete"), [], 0
        planned = names
    first, output = journal.attempt(name, argv, local, where, planned=planned)
    label = ("engine doctests" if evidence.engine_prefix(name) else "the doctests") if doctests else f"{name} ({argv[0]})"
    ok = first["exit"] == 0 and first["complete"] and not evidence.failure_names(first)
    with print_lock:
        print(f"     Running {label}", flush=True)
        if ok:
            for line in output.splitlines():
                if line.startswith("test result:"):
                    print(f"{line} [{first['seconds']:.0f}s with the others]")
                elif name == "lib/tests/recorded_claims.rs" and line.startswith("checker replays:"):
                    print(line)
        else:
            print(output, flush=True)
            flag = "--doc" if doctests else "--test " + Path(name).stem
            if name.endswith(("/src/lib.rs", "/src/main.rs")):
                flag = "--lib" if name.endswith("lib.rs") else "--bins"
            print(f"error: test failed, to rerun pass `{flag}`")
    if ok:
        return evidence.suite(name, first, "clean-pass"), [], first["seconds"]

    failed = evidence.failure_names(first)
    cleared = []
    if retry and failed and first["complete"] and first["exit"] == 101 and not doctests:
        cleared = retries(name, argv, where, local, journal, first)
    unresolved = failed - set(cleared)
    if cleared and not unresolved:
        final = {**first, "failed": 0, "errors": 0}
        return evidence.suite(name, final, "verified-retry", first), cleared, first["seconds"]
    record = evidence.suite(name, first, "failed/incomplete", first)
    record["failed"] = len(unresolved)
    if cleared:
        record["recoveredCases"] = cleared
    reason = (
        f"unresolved assertions {sorted(unresolved)}"
        if unresolved
        else f"incomplete target, termination {first['termination']}"
    )
    print(
        f"FAIL {name}: {reason}; {len(first.get('unexecuted', []))} planned cases did not finish; first output: {journal.folder / first['log']}",
        flush=True,
    )
    return record, cleared, first["seconds"]


def missing_targets(root, units, wanted, engine=False):
    sources = {name for name, *_ in units}
    if wanted:
        # The CLI's --test arguments select integration targets. Cargo validates the requested names.
        return wanted - {Path(name).stem for name in sources}
    packages = engine_packages(root) if engine else [root / "lib"]
    return {p.relative_to(root).as_posix() for package in packages for p in expected_targets(package)} - sources


def expected_targets(package):
    manifest_path = package / "Cargo.toml"
    manifest = tomllib.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    settings = manifest.get("package", {})
    expected = set()
    if settings.get("autotests", True):
        expected.update((package / "tests").glob("*.rs"))
        expected.update((package / "tests").glob("*/main.rs"))
    if settings.get("autobins", True):
        expected.update((package / "src/bin").glob("*.rs"))
        expected.update((package / "src/bin").glob("*/main.rs"))
        if (package / "src/main.rs").is_file():
            expected.add(package / "src/main.rs")
    library = manifest.get("lib", {})
    if library.get("test", True) and (library or settings.get("autolib", True)):
        source = package / library.get("path", "src/lib.rs")
        if source.is_file():
            expected.add(source)
    for entry in [*manifest.get("bin", []), *manifest.get("test", [])]:
        if "path" in entry:
            source = package / entry["path"]
            if entry.get("test", True) and not entry.get("required-features"):
                expected.add(source)
            else:
                expected.discard(source)
    return expected


def workspaces(entries, one, jobs, *, limited):
    """ONE of each entry, in their order, with the slots that all of them share. Two workspaces have no build folder in
    common, so both are built at once, and one's tests run while the other still builds. A run with a memory limit has no
    room for two builds, and one with a single job is meant to go in turn."""
    slots = threading.BoundedSemaphore(jobs)
    with ThreadPoolExecutor(max_workers=max(1, len(entries)) if jobs > 1 and not limited else 1) as pool:
        return list(pool.map(lambda entry: one(entry, slots), entries))


def run(command, env, cwd, jobs, seconds, root, journal, retry, cache_name, *, only_cases=None, slots=None):
    """Build one workspace's tests and run them, JOBS binaries at a time. SLOTS is that number shared with a workspace that
    is tested beside this one."""
    jobs = max(1, jobs)
    slots = slots or threading.BoundedSemaphore(jobs)
    split = command.index("--") if "--" in command else len(command)
    front, args = command[:split], command[split + 1 :]
    manifest = front[front.index("--manifest-path") + 1] if "--manifest-path" in front else ""
    prefix = evidence.engine_prefix(manifest)
    engine = bool(prefix)
    if engine and (manifest != prefix + "Cargo.toml" or engine_workspace(root) != root / prefix):
        raise ValueError(f"engine workspace changed after selection: {manifest}")
    build, output = journal.attempt(
        prefix + "cargo build tests", front + ["--no-run", "--message-format=json"], env, cwd, build=True
    )
    units = executables(output, root, cwd, env, args, build["exit"] != 0)
    wanted = {front[i + 1] for i, arg in enumerate(front) if arg == "--test"}
    # This package uses Cargo's ordinary integration-test discovery. Even a successful build must supply
    # the requested targets before an empty or partial selection can confer a passing result.
    missing = missing_targets(root, units, wanted, engine)
    if build["exit"] != 0 or not units or missing:
        print(
            f"cargo discovery incomplete: {sorted(missing) or 'build or missing executables'}; diagnostic {journal.folder / build['log']}"
        )
        record = evidence.suite(prefix + "cargo discovery", build, "failed/incomplete")
        record["unexecutedTargets"] = sorted(missing)
        return False, [], [record]

    if only_cases is not None:
        # A listed test without its executable would leave a passing run that never ran it.
        lost = sorted({t for t in only_cases if bool(evidence.engine_prefix(t)) == engine} - {name for name, *_ in units})
        if lost and not wanted:
            print(f"FAIL {prefix}cargo test: no test binary for the listed tests of {lost}")
            record = evidence.suite(prefix + "cargo discovery", build, "failed/incomplete")
            record["unexecutedTargets"] = lost
            return False, [], [record]
        units = [
            (name, [*argv, "--exact", *only_cases[name]], where, local)
            for name, argv, where, local in units
            if only_cases.get(name)
        ]
        if not units:
            print("cargo test: 0 test binaries matching this tier")
            return True, [], []

    executable = Path(units[0][1][0]).resolve()
    target_dir = executable.parents[2] if executable.parent.name == "deps" else root / (prefix or "lib") / "target"
    cache = target_dir / cache_name
    seconds = {**seconds, **evidence.timings(cache)}
    units.sort(key=lambda u: -seconds.get(u[0], 0))
    if not wanted and "--ignored" not in args:
        units.append((prefix + "--doc", front + ["--doc", "--", *args], cwd, env))
    journal.rust_targets([u[0] for u in units])

    def one(unit):
        with slots:
            return target(unit, journal, retry, PRINTING)

    start = time.monotonic()
    quick = not engine and journal.doc.get("scope") == "changed-quick"
    with (javac_cache.enabled(units) if quick else nullcontext(units)) as commands, ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(one, commands))
    if not wanted and only_cases is None:
        durations = {r["target"]: round(seconds, 1) for r, _, seconds in results if not r["target"].endswith("--doc")}
        try:
            evidence.save_timings(cache, durations)
        except OSError:
            pass
    records = [record for record, _, _ in results]
    cleared = [name for _, names, _ in results for name in names]
    print(f"cargo test: {len(units)} test binaries, {jobs} at a time, in {time.monotonic() - start:.0f}s")
    if cleared:
        print("FLAKY cargo test: " + ", ".join(cleared) + " (verified in the original executable)")
    return all(r["state"] != "failed/incomplete" for r in records), cleared, records
