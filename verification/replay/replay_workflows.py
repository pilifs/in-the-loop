#!/usr/bin/env python3
"""Replay the pinned workflow corpus against a checkout. The worker runs only inside an isolated filesystem."""
import argparse
import contextlib
import difflib
import gzip
import hashlib
import io
import itertools
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
import uuid
from unittest.mock import patch

import interrupted_start

HERE = Path(__file__).resolve().parent
if HERE != Path("/replay"):
    # Always use the trusted driver's engine. The candidate runs only inside the worker.
    sys.path.insert(0, str(HERE.parents[1] / "llm-dlc/tools"))
    from loop_review import corpus, digest, encode


def contains(found, fields):
    """The worker checks the recorded fields before it returns the full observation."""
    return (isinstance(found, dict) and fields.keys() <= found.keys()
            and json.dumps({k: found[k] for k in fields}, sort_keys=True, allow_nan=False)
            == json.dumps(fields, sort_keys=True, allow_nan=False))


def invoke(program, argv, call):
    out, err = io.StringIO(), io.StringIO()
    with patch.object(sys, "argv", [program, *argv]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            status = call()
        except SystemExit as exc:
            status = exc.code
    return {"argv": argv, "status": status, "stdout": out.getvalue(), "stderr": err.getvalue()}


def worker(recovery):
    root = Path("/case")
    sys.path.insert(0, str(root / "llm-dlc/tools"))
    import brief_queue as queue
    import sync

    version = getattr(queue.queue_state, "QUEUE_FORMAT", 0)
    if version == 1:
        serial = itertools.count(1)
        queue.queue_state.audit_id = lambda: f"{next(serial):032x}"
        queue.queue_state.audit_time = lambda: "2026-12-01T00:00:00Z"

    corpus = json.loads((HERE / "workflow-corpus.json").read_text())
    started = corpus["start"]["event"]

    def setup_cases():
        return {"setup-start-" + outcome: interrupted_start.replay(
            queue, corpus["addedSetupBrief"]["event"], started, invoke, outcome)
            for outcome in interrupted_start.CASES}

    if recovery:
        print(json.dumps([version, setup_cases()], sort_keys=True, allow_nan=False))
        return
    result = {}
    for case in corpus["queue"]:
        # Separate stores for independent cases. A sequence keeps its on-disk state across commands.
        store = Path("/work") / case["name"]
        state = store / queue.QUEUE
        state.parent.mkdir(parents=True)
        state.write_text(json.dumps(case["before"]))
        for name, obj in case.get("files", {}).items():
            (store / name).write_text(json.dumps(obj))
        steps = result[case["name"]] = []
        for step in case["steps"]:
            occurred = step.get("event", {})
            effects = []
            def commit(folder, paths, title, body):
                assert folder == store
                effects.append({"commit": paths, "title": title, "body": body})
            with patch.object(queue, "now", return_value=occurred.get("time", "2026-12-01T00:00:00Z")), \
                    patch.object(queue, "who", return_value=occurred.get("by", "a session")), patch.object(queue, "commit", commit), \
                    patch.object(queue, "enclosing_run", return_value={"run": occurred["run"]} if "run" in occurred else None):
                args = step["argv"]
                observed = invoke("brief_queue.py", args, lambda: queue.main(args, root=store))
            events = [json.loads(line) for line in queue.queue_state.journal_lines(store)]
            historical = [event for event in events if event["action"] != "transition"]
            if occurred and (not historical or not contains(historical[-1], occurred)):
                raise ValueError(f"{case['name']}: emitted event disagrees with journal line {step['line']}: {events[-1:]}")
            declarations = {str(p.relative_to(store)): json.loads(p.read_bytes()) for p in sorted(store.glob("llm-dlc/loops/rounds/*/*/declaration.json"))}
            steps.append({**observed, **({"declarations": declarations} if declarations else {}), "state": json.loads(state.read_bytes()), "journal": events, "effects": effects})

    trace = corpus["trace"]
    for sid, manifest in trace["manifests"].items():
        path = sync.manifest_path(sid)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(manifest))
    row = "\t".join([trace["change"], trace["commit"], "", json.dumps(trace["description"])]) + "\n"
    with patch.object(sync, "jj", return_value=subprocess.CompletedProcess([], 0, row, "")), \
            patch.object(sync, "workspace_roots", return_value=[]):
        result["commit-trace"] = invoke("sync.py", ["trace", trace["commit"]], lambda: sync.run("trace", [trace["commit"]]))

    # Launch and restart the run named by the original admission. The process launcher is the boundary.
    import single_run
    result.update(setup_cases())
    name = started["run"]
    launches = []
    def detach(argv, folder, logfile):
        launches.append([argv, str(folder), str(logfile)])
        return 1234567
    with patch.object(single_run.run_common, "detached", detach), patch.object(single_run.conductor, "now", return_value=started["time"]), \
            patch.object(single_run.uuid, "uuid4", return_value=uuid.UUID(started["session"])):
        runs = result["run-legs"] = []
        for args, expected_status in ((["start", name, "--prompt", "Prepare the recorded comparison", "--cycles", "2"], 0),
                                      (["start", name], 0), (["start", name, "--client", "codex"], 1)):
            obs = invoke("single_run.py", args, lambda: single_run.main(args, root=root))
            run = single_run.Run(root, name)
            runs.append({**obs, "record": run.read(), "launches": list(launches)})
            assert obs["status"] == expected_status and run.read()["session"] == started["session"]

    # The existing dispatcher stand-ins use the actual admission loop and a controllable runner clock.
    sys.path.insert(0, "/standins/llm-dlc/tools")
    from test_wave_operations import Wave
    test = unittest.TestCase()
    try:
        wave = Wave(test)
        wave.case(1)
        wave.run()
        result["admission-wave"] = {"state": wave.data, "starts": wave.starts, "lands": wave.lands,
                                    "events": wave.log, "commits": wave.commits}

        landing = corpus["landing"]
        test.enterContext(patch.object(queue, "now", return_value=landing["time"]))
        wave = Wave(test, sessions=1, generate=1)
        entry = wave.case(0)
        entry["name"] = landing["name"]
        wave.case(1)
        failure = (entry["name"], landing["step"])
        wave.refuse[failure] = "fixture: integration needs a decision"
        wave.api.land_refusal = lambda root, e, run: wave.refuse.get((e["name"], landing["step"]))
        wave.poll()
        wave.tick()
        report = wave.poll()
        # Persist the refused boundary before the stand-in integration writer resolves it.
        refused = json.loads(json.dumps(wave.data))
        del wave.refuse[failure]
        wave.landing("resolved")
        wave.run()
        result["refused-landing"] = {"refused": refused, "report": report, "after": wave.data, "starts": wave.starts,
                                     "lands": wave.lands, "events": wave.log, "commits": wave.commits}
    finally:
        test.doCleanups()

    source = sync.claude_project_dir() / "replay.jsonl"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(json.dumps({"type": "user", "timestamp": "2026-11-24T02:56:20Z", "message": {"role": "user", "content": "Inspect this synthetic example."}}) + "\n")
    # These exercise real command bodies; remote publication and person-only decisions are never requested.
    commands = [["check", "--unknown"], ["commit"], ["stamp", "--unknown"], ["allow"],
                ["scan", "replay"], ["review"], ["push", "--bookmark", "develop"]]
    for command, *args in commands:
        with contextlib.ExitStack() as stack:
            if command == "push":
                stack.enter_context(patch.object(sync, "uncommitted_work", return_value=["pending.md"]))
            result["sync-" + command] = invoke("sync.py", [command, *args], lambda: sync.run(command, args))
    with patch.object(sync, "all_manifests", return_value={}), patch.object(sync, "session_transcripts", return_value=[]):
        result["empty-check"] = invoke("sync.py", ["check"], lambda: sync.run("check", []))
    issue = {"level": "ERROR", "kind": "local-secret", "count": 1, "masked": "made-up", "where": ["fixture"]}
    with patch.object(sync, "open_findings", return_value={"1" * 64: issue}):
        result["stamp-refusal"] = invoke("sync.py", ["stamp"], lambda: sync.run("stamp", []))
    # Replay the commit/check boundary with the original commit's summary; failure after describe is observable.
    calls = []
    def jj(*argv):
        calls.append(["jj", *argv])
        return subprocess.CompletedProcess(argv, 0, "", "")
    def synced(args, **options):
        calls.append(["sync", args, options])
        return redact
    def checked(args, **options):
        assert options.pop("redact") is redact
        calls.append(["check", args, options])
        return 1
    redact = object()
    with patch.object(sync, "jj", jj), patch.object(sync, "jj_commits", return_value=[{"change_id": trace["change"]}]), \
            patch.object(sync, "cmd_sync", synced), patch.object(sync, "cmd_check", checked):
        args = ["-m", trace["description"].splitlines()[0]]
        result["post-commit-check"] = {**invoke("sync.py", ["commit", *args], lambda: sync.run("commit", args)),
                                       "effects": calls}
    # A genuine sync writes the manifest and compressed log of the synthetic source inside the private namespace.
    for label in ("initial", "repeated"):
        args = ["replay"] if label == "initial" else []
        obs = invoke("sync.py", ["sync", *args], lambda: sync.run("sync", args))
        manifest = json.loads(sync.manifest_path("replay").read_bytes())
        sha = manifest["log"]["sha256"]
        actual_sha = hashlib.sha256(gzip.decompress(sync.log_path("replay", sha).read_bytes())).hexdigest()
        result[f"sync-manifest-{label}"] = {**obs, "manifest": manifest, "storedLogSha256": actual_sha}
    print(json.dumps([version, result], sort_keys=True, allow_nan=False))


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("repeated field in workflow observations")
    return result


def replay(checkout, recovery=False):
    # Only source folders enter the namespace. In particular there is no host checkout, .git, home, queue,
    # credential store, socket or remote. Python, git and jj see the same absolute paths on every replay.
    cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr",
           "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
           "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--dir", "/home/replay", "--dir", "/work",
           "--setenv", "HOME", "/home/replay", "--setenv", "PATH", "/tools:/bin", "--setenv", "LC_ALL", "C.UTF-8",
           "--setenv", "PYTHONHASHSEED", "0", "--setenv", "CODEX_THREAD_ID", "replay-worker"]
    for path in ("llm-dlc/tools", "jobs", "lib/tools", "verification/layout.py", "verification/capture.py", "llm-dlc/summary-template.md", "llm-dlc/traces-readme-template.md", "llm-dlc/pricing.json"):
        cmd += ["--ro-bind", str(checkout / path), "/case/" + path]
    cmd += ["--ro-bind", str(HERE.parents[1] / "llm-dlc/tools/test_wave_operations.py"), "/standins/llm-dlc/tools/test_wave_operations.py",
            "--symlink", "/case/lib", "/standins/lib", "--symlink", "/case/jobs", "/standins/jobs"]
    jj = shutil.which("jj")
    if not jj:
        raise SystemExit("workflow replay requires jj on PATH")
    cmd += ["--ro-bind", jj, "/tools/jj"]
    cmd += ["--ro-bind", str(HERE), "/replay", "--chdir", "/case", "--", "/usr/bin/python3", "-B", "/replay/replay_workflows.py", "--worker"]
    if recovery:
        cmd.append("--recovery")
    ran = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if ran.returncode:
        raise SystemExit(ran.stderr or f"replay worker exited {ran.returncode}")
    version, actual = json.loads(ran.stdout, object_pairs_hook=unique)
    if type(version) is not int or version not in (0, 1) or type(actual) is not dict:
        raise SystemExit("invalid workflow observations or unsupported queue format")
    return version, actual


def verify_sources(checkout):
    """Check the recorded projections against their immutable source revision, independent of the golden output."""
    corpus = json.loads((HERE / "workflow-corpus.json").read_text())
    rev = corpus["revision"]
    def blob(path):
        return subprocess.check_output(["git", "show", f"{rev}:{path}"], cwd=checkout)
    journal = blob(corpus["journal"]).splitlines()
    for row in [corpus["addedSetupBrief"], corpus["start"], *(step for case in corpus["queue"] for step in case["steps"] if "event" in step)]:
        if encode(json.loads(journal[row["line"] - 1])) != encode(row["event"]):
            raise SystemExit(f"journal line {row['line']} differs at {rev}")
    landing = corpus["landing"]
    event = json.loads(journal[landing["line"] - 1])
    if (not contains(event, {k: landing[k] for k in ("name", "action", "time")})
            or not contains(event["blocker"], {k: landing[k] for k in ("stage", "step")})):
        raise SystemExit("historical landing refusal differs")
    for case in corpus["queue"]:
        if "source" in case and encode(json.loads(blob(case["source"]))) != encode(case["files"]["round.json"]):
            raise SystemExit(f"{case['source']} differs at {rev}")
    trace = corpus["trace"]
    message = subprocess.check_output(["git", "show", "-s", "--format=%B", trace["commit"]], cwd=checkout, text=True)
    if message.rstrip("\n") != trace["description"].rstrip("\n"):
        raise SystemExit("recorded commit message differs")
    for session, projection in trace["manifests"].items():
        original = json.loads(blob(f"llm-dlc/traces/{session}/manifest.json"))
        if original["title"] != projection["title"] or any(
                not contains(original["logs"][sha], info) for sha, info in projection["logs"].items()):
            raise SystemExit(f"manifest projection differs for {session}")
    print(f"corpus sources verified at {rev[:12]}")


def load_baseline(version):
    expected = json.loads((HERE / "workflow-baseline.json").read_bytes())
    if version:
        # Apply only reviewed differences to the original golden observations.
        for change in json.loads((HERE / "workflow-v1.json").read_bytes()):
            parent = expected
            for key in change["path"][:-1]:
                parent = parent[key]
            parent[change["path"][-1]] = change["value"]
    return expected


def checkpoints(cases):
    """Keep sequence order within a case and a fixed order across independent cases."""
    for name in sorted(cases):
        value = cases[name]
        if not name or "/" in name:
            raise ValueError("invalid case name")
        if isinstance(value, list):
            yield name, "sequence"
            for i, observed in enumerate(value, 1):
                yield f"{name}/{i}", observed
        elif name.startswith("setup-start-") and isinstance(value, dict):
            yield name, "recovery"
            for key in interrupted_start.CHECKPOINTS:
                if key in value:
                    yield f"{name}/{key}", value[key]
            extra = set(value).difference(interrupted_start.CHECKPOINTS)
            if extra:
                yield f"{name}/extra", {k: value[k] for k in extra}
        else:
            yield name, ["case", value]


def before_repair(cases, prior, basis):
    """Compare just the fields preserved by the two original broken experiments."""
    changes = {}
    for key in ("setup-start-running", "setup-start-stopped"):
        old = prior[key]
        fields = old["atInterruption"]

        def original(disk):
            return {k: disk[k] for k in fields}

        current = dict(cases[key])
        current["atInterruption"] = original(current["atInterruption"])
        for label in ("firstPoll", "secondPoll"):
            current[label] = dict(current[label], disk=original(current[label]["disk"]))
        ref = digest(encode([basis, "before-repair", key]))

        def tape(case):
            return corpus.Tape(ref, [(k, case[k]) for k in interrupted_start.CHECKPOINTS])

        changes[key] = tape(old).compare(tape(current))
    return changes


def audit(actual, baseline, version, recovery):
    """Compare the complete case inventory and return an independently reproducible receipt."""
    expected = {k: v for k, v in baseline.items() if not recovery and not k.startswith("setup-start-")}
    expected.update(interrupted_start.expected_cases(baseline))
    driver = ["workflow-corpus.json", "workflow-baseline.json", "replay_workflows.py", "interrupted_start.py"]
    if version:
        driver.append("workflow-v1.json")
    sources = {name: digest((HERE / name).read_bytes()) for name in driver}
    sources["standin"] = digest((HERE.parents[1] / "llm-dlc/tools/test_wave_operations.py").read_bytes())
    inputs = dict(format=version, recovery=recovery, sources=sources)
    schema = "factory-workflow-replay/v1"
    basis = digest(encode([schema, inputs]))
    reference = corpus.Tape(basis, checkpoints(expected))
    candidate = corpus.Tape(basis, checkpoints(actual))
    comparison = reference.compare(candidate)
    matched = reference.root == candidate.root
    report = dict(schema=schema, inputs=inputs, expectedCases=len(expected), observedCases=len(actual),
                  matched=matched, comparison=comparison)
    if matched:
        report["beforeRepair"] = before_repair(actual, baseline, basis)
    return report, expected


def differences(expected, actual):
    for name in sorted(actual.keys() | expected.keys()):
        if name not in actual or name not in expected:
            print(f"{name}: " + ("missing case" if name not in actual else "unexpected case"))
        elif encode(actual[name]) != encode(expected[name]):
            before = json.dumps(expected[name], indent=2, sort_keys=True).splitlines()
            after = json.dumps(actual[name], indent=2, sort_keys=True).splitlines()
            print("\n".join(difflib.unified_diff(before, after, f"recorded/{name}", f"replayed/{name}", lineterm="")))


def main():
    if sys.argv[1:] in (["--worker"], ["--worker", "--recovery"]) and HERE == Path("/replay"):
        worker("--recovery" in sys.argv)
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=HERE.parents[1], help="source checkout to exercise")
    parser.add_argument("--recovery", action="store_true", help="compare interrupted setup launches to an uninterrupted launch")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--observed", action="store_true", help="print observations for manual comparison with a historical baseline")
    mode.add_argument("--verify-sources", action="store_true", help="verify the recorded projections against git history")
    mode.add_argument("--json", action="store_true", help="emit comparison roots and first differences")
    parser.add_argument("--expect", help="require this SHA-256 of the replay report")
    args = parser.parse_args()
    if args.expect and (args.observed or args.verify_sources):
        parser.error("--expect requires a comparison")
    if args.verify_sources:
        verify_sources(args.checkout)
        return 0
    version, actual = replay(args.checkout.resolve(), args.recovery)
    if args.observed:
        print(json.dumps(actual, indent=2, sort_keys=True))
        return 0
    baseline = load_baseline(version)
    report, expected = audit(actual, baseline, version, args.recovery)
    pin = digest(encode(report))
    if args.expect is not None and args.expect != pin:
        raise SystemExit("workflow comparison differs from the supplied digest")
    if args.json:
        sys.stdout.buffer.write(encode(dict(report, reportSha256=pin)) + b"\n")
    elif args.recovery:
        interrupted_start.show(actual, baseline)
    if not report["matched"]:
        if not args.json:
            differences(expected, actual)
        return 1
    if not args.json and not args.recovery:
        print(f"{len(actual)} workflow cases matched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
