"""Run the same offline continuity trial for OpenCode or Pi inside a disposable Linux namespace."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import uuid
from contextlib import suppress
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from factory.base.problem import Problem
from factory.clients import offline_policy as policy
from factory.clients.managed_worker import PINS, box
from factory.clients.continuity import FAILED, ClientFailure, digest, locked, persist, require
from factory.clients.trial_transport import COMMAND, LAB, TREE, isolated, opencode_worker, pi_worker, reconcile
from factory.harness_fixture import ANSWER, FIRST, SECOND, SUMMARY, Provider, WorkerProvider, commit, git
from cache_files import atomic_write, sha256

PROFILE = LAB / "profile"


def runner_isolated():
    """Prepared jobs already have jobs.sandbox.alone. Never trust a marker alone."""
    if not (os.environ.get("VERIFY_JOB_ID") and os.environ.get("ITL_READINESS_KEY")
            and os.environ.get("VERIFY_WORKDIR") == str(ROOT)):
        return False
    mounts = {line.split()[4] for line in Path("/proc/self/mountinfo").read_text().splitlines()}
    require({str(Path.home()), "/run", "/proc", "/tmp"} <= mounts
            and [name for _, name in socket.if_nameindex()] == ["lo"] and not Path("/run/user").exists(),
            "missing prepared job isolation")
    return True


def sandbox(client, archive=None):
    """Only a clean home and loopback. Never retry outside the sandbox on failure."""
    if runner_isolated():
        # The runner gives us a private home, /tmp, process and network
        # namespaces. A second user namespace is unavailable on this host.
        tmp = Path.home() / ".cache/in-the-loop"
        tmp.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=tmp) as scratch:
            home, tree = Path(scratch) / "home", Path(scratch) / "a"
            temp = home / ".cache/in-the-loop"
            temp.mkdir(parents=True)
            tree.mkdir()
            args = [sys.executable, "-I", str(Path(__file__).resolve()), client, "--inside"]
            if archive:
                args.extend(["--archive", str(archive.resolve(strict=True))])
            return json.loads(subprocess.check_output(args, cwd=tree, timeout=100, stdin=subprocess.DEVNULL,
                env=dict(HOME=str(home), TMPDIR=str(temp), PATH="/usr/bin:/bin", LANG="C.UTF-8")))
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / ".cache/in-the-loop")
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp) as scratch:
        args = box(scratch, archive)
        args.extend(["python3", "-I", "/src/build/orchestration/clients/trials/harness_trial.py", client, "--inside"])
        if archive:
            args.extend(["--archive", "/stock.tar.gz"])
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=100,
                                env={"PATH": os.defpath}, check=False)
        require(result.returncode == 0, "isolated trial failed")
        return json.loads(result.stdout)


def executable(client, archive):
    version, expected = PINS[client]
    if archive is None:
        script = ROOT / "build/orchestration/clients/harness_standin.py"
        return [sys.executable, "-I", str(script)], dict(kind="stand-in", sha256=sha256(script.read_bytes()))
    with archive.open("rb") as source:
        require(hashlib.file_digest(source, "sha256").hexdigest() == expected, "wrong stock archive")
    with tarfile.open(archive) as bundle:
        bundle.extractall(LAB / "bin", filter="data")
    binary, = [p for p in (LAB / "bin").rglob(client) if p.is_file() and os.access(p, os.X_OK)]
    result = subprocess.run([binary, "--version"], capture_output=True, timeout=10, check=True)
    require(re.search(r"(?<![0-9.])" + re.escape(version) + r"(?![.0-9-])", result.stdout.decode()),
            "stock executable version mismatch")
    return [binary], dict(kind="stock", version=version, archiveSha256=expected)


def configure(client, port, *, resume=False, managed=False, skills=(), width=1):
    if resume or managed:
        require(PROFILE.is_dir() and not PROFILE.is_symlink(), "missing offline profile")
    else:
        PROFILE.mkdir(mode=0o700)
    endpoint = f"http://127.0.0.1:{port}/v1"
    env = dict(os.environ, FIXTURE_PORT=str(port))
    if client == "pi":
        provider = dict(baseUrl=endpoint, api="openai-completions", apiKey="local-" + "fixture",
                        models=[dict(id="local", name="local", contextWindow=policy.CONTEXT_WINDOW, maxTokens=1024)])
        (PROFILE / "models.json").write_text(json.dumps(dict(providers=dict(fixture=provider))))
        (PROFILE / "settings.json").write_text(json.dumps(dict(cacheWarming="off", retry=dict(enabled=False),
            compaction=dict(enabled=False, keepRecentTokens=1, reserveTokens=1024))))
    else:
        provider = dict(name="Fixture", package="@opencode/ai/providers/openai-compatible",
                        env=["FIXTURE_LOCAL"], settings=dict(baseURL=endpoint), models={"local": {"name": "local"}})
        config = dict(model="fixture/local", providers=dict(fixture=provider))
        if managed:
            # Project discovery is disabled. Admit only the read-only file
            # selected by the adapter, even in a fresh untrusted worktree.
            config["instructions"] = [str(TREE / "CLAUDE.md")]
            config["skills"] = [str(policy.ROOT)] if skills else []
            config["permissions"] = policy.opencode_permissions(skills, width)
        (PROFILE / "opencode.json").write_text(json.dumps(config))
        env.update(OPENCODE_CONFIG_DIR=str(PROFILE), XDG_DATA_HOME=str(PROFILE / "data"),
                   XDG_STATE_HOME=str(PROFILE / "state"), FIXTURE_LOCAL="local-" + "fixture")
    return env


def trial(client, provider, archive):
    isolated()
    os.umask(0o077)
    os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_ALLOW_PROTOCOL="",
                      GIT_AUTHOR_NAME="Local", GIT_COMMITTER_NAME="Local", GIT_AUTHOR_EMAIL="local@example.invalid",
                      GIT_COMMITTER_EMAIL="local@example.invalid", GIT_AUTHOR_DATE="2026-12-24T00:00:00Z",
                      GIT_COMMITTER_DATE="2026-12-24T00:00:00Z", ITL_ORIGINALS_OFF="1")
    git("init", "-q", "--template=", "--initial-branch=fixture")
    (TREE / "fixture.txt").write_text("One line.\n")
    base = commit("Start fixture", "fixture.txt")
    git("worktree", "add", "-q", "--detach", str(LAB / "b"), base)
    trace = str(uuid.uuid4())
    command, build = executable(client, archive)
    env = configure(client, provider.server_port)
    worker = pi_worker if client == "pi" else opencode_worker
    settings = dict(client=client, cwd=TREE, profile=PROFILE, build=digest(build))

    def bind(**changes):
        return locked(LAB / "bindings", trace, **{**settings, **changes})

    with bind(fresh=True) as binding, worker(command, binding, env) as session:
        def capture(checkpoint, observed):
            require(observed.call and observed.command == COMMAND and not observed.finished and not (LAB / "prefix").exists(),
                    "missed in-flight capture or duplicate shell")
            record = binding.record
            prefix = dict(trace=trace, client=client, native=record["native"], inFlight=True,
                          promptSha256=record["pending"]["promptSha256"], attempt=record["pending"]["attempt"],
                          checkpoint=digest(checkpoint), call=digest(observed.call))
            atomic_write(LAB / "prefix", json.dumps(prefix), private=True)

        provider.stage = "first"
        session.run("prompt", FIRST, capture)
        pending = binding.record["pending"]

    # Reopen the private binding after the client process has gone away.
    first = reconcile(LAB / "bindings", trace, pending["attempt"], **settings)
    with bind() as binding:
        require(first.reply == SUMMARY and first.finished and first.command == COMMAND, "first turn did not finish its tool")
        tip = git("rev-parse", "HEAD")
        receipt = json.loads(git("show", tip + ":receipt.json"))
        committed = subprocess.check_output(["git", "show", tip + ":" + receipt["jobPath"]])
        require(sha256(committed) == receipt["jobSha256"]
                and json.loads(committed)["submitted"]["session"] == trace and receipt["trace"] == trace
                and receipt["call"] == digest(first.call) and receipt["attempt"] == binding.record["last"]["attempt"],
                "commit does not match the attempt")
        before = binding.record["native"]

    with bind() as binding, worker(command, binding, env) as session:
        provider.stage = "compact"
        session.run("compact", "")
        require(git("rev-parse", "HEAD") == tip, "compaction made a commit")
        provider.stage = "resume"
        second = session.run("prompt", SECOND)
        require(second.reply == ANSWER and not second.call and binding.record["native"] == before,
                "wrong second turn")

    refusals = []

    def refused(name, reason, **changes):
        saved = binding.path.read_bytes()
        try:
            with bind(**changes) as other, worker(command, other, env) as candidate:
                candidate.run("prompt", "Must never be delivered.")
        except Problem as error:
            require(reason in str(error) and binding.path.read_bytes() == saved, "unexpected failure testing " + name)
            refusals.append(name)
            return
        raise Problem("unexpectedly admitted " + name)

    with bind():
        refused("competing writer", "already in use")
    refused("worktree B", "changed session selection", cwd=LAB / "b")
    refused("wrong profile", "changed session selection", profile=LAB / "home")
    refused("changed build", "changed session selection", build="different")
    if client == "pi":
        path = Path(before["file"])
        saved = path.read_bytes()
        path.write_bytes(b"")
        refused("empty file", "empty or partial")
        # Keep the original bytes and identity. A new child of the leaf and
        # a sibling of that leaf are two different reasons to stop.
        leaf = json.loads(saved.rstrip(b"\n").rsplit(b"\n", 1)[-1])
        stamp = "2026-12-24T00:00:00.000Z"
        child = dict(type="custom", id="c41df109", parentId=leaf["id"], timestamp=stamp, customType="fixture")
        path.write_bytes(saved + json.dumps(child).encode() + b"\n")
        refused("stale cursor", "unexpected Pi append")
        sibling = dict(type="branch_summary", id="b19cf072", parentId=leaf["parentId"], timestamp=stamp,
                       fromId=leaf["id"], summary="Returned to the previous entry.")
        path.write_bytes(saved + json.dumps(sibling).encode() + b"\n")
        refused("sibling branch", "Pi changed branch before resume")
        path.write_bytes(saved.replace(b"fixture", b"changed", 1))
        refused("changed prefix", "changed Pi prefix")
        path.write_bytes(saved)
        if build["kind"] == "stand-in":
            (LAB / "different-leaf").touch()
            refused("wrong active leaf", "Pi changed branch")
        path.unlink()
        refused("missing file", "missing or moved")
        require(not path.exists(), "Pi replaced the session")
    else:
        with bind() as other, worker(command, other, env) as candidate:
            moved = candidate.move_fixture()
        refused("moved location", "wrong OpenCode session location")
        with bind() as other, worker(command, other, env) as candidate:
            candidate.delete_fixture(moved)
        refused("missing session", "HTTP 404")
        if build["kind"] == "stand-in":
            require(not (PROFILE / "session.json").exists(), "OpenCode replaced the session")
    require(provider.calls == ["first", "result", "compact", "resume"] and not provider.unexpected,
            "unexpected provider activity")
    require(git("rev-list", "--count", base + "..HEAD") == "1" and git("rev-parse", "HEAD") == tip
            and (LAB / "shells").read_text() == "start\n", "unexpected side effect count")
    return dict(client=client, build=build, target=PINS[client][0], base=base, commit=tip, receipt=receipt,
                fixtureSha256=sha256((ROOT / "build/orchestration/clients/trials/harness_fixture.py").read_bytes()), summarySeenOnResume=True,
                provider=provider.calls, network="loopback only", prompts=2, shells=1, jobs=1, commits=1,
                recovered="inbox ID" if client == "opencode" else "entries and active branch",
                evidence="session messages and outcome" if client == "opencode" else "session v3 and RPC settlement",
                scope=json.loads(committed)["submitted"], historyExtended=True, reconciledOffline=True,
                refused=refusals, queueEligible=False)


def stop_on_eof(confirmed=lambda: False):
    """The host keeps this pipe open until we close stdout. An earlier end is its request to cancel."""
    def interrupt(signum, frame):
        # The caller may stop waiting after we verified the native end.
        # Finish writing its receipt even if the pipe closes in between.
        if not confirmed():
            signal.default_int_handler(signum, frame)

    signal.signal(signal.SIGINT, interrupt)

    def cancelled():
        # Interrupt the transport, so that it can ask its client to stop within the grace period.
        if not os.read(0, 1):
            os.kill(os.getpid(), signal.SIGINT)

    threading.Thread(target=cancelled, daemon=True).start()


def managed(client, provider, archive, request):
    """The sandbox end of agent_client. Only verified progress crosses this pipe."""
    from factory.clients.offline_transcript import Recorder
    os.umask(0o077)
    require(request["policy"] == 2 and request["skills"] == policy.selection(request["skills"]),
            "unexpected offline policy")
    provider.skills = policy.inventory(request["skills"])
    policy.check_mounts(TREE, request["sandbox"], provider.skills)
    command, build = executable(client, archive)
    require(build == request["build"], "changed offline executable")
    trace, operation = request["session"], request["operation"]
    settings = dict(client=client, cwd=TREE, profile=PROFILE, policy=request["policy"],
                    build=digest([build, request["thread"], request["instructionsSha256"],
                                  request["policy"], request["sandbox"], request["skills"]]))
    provider.client, provider.request_data = client, request
    provider.stage = "compact" if operation == "compact" else "first"
    provider.document = sha256((TREE / "CLAUDE.md").read_bytes())
    require(provider.document == request["instructionsSha256"], "changed offline instructions")
    provider.summary = "Verified project instructions for " + request["thread"]
    provider.attempt = uuid.uuid4().hex
    groups = policy.inspections(request["commands"], stock=bool(archive))
    require(bool(groups) == (operation == "prompt"), "invalid inspection sequence")
    retry = request.get("fixtureRetry")
    if retry is not None:
        require(not archive and operation == "prompt" and
                (retry == "error" or client == "opencode" and retry in ("empty", "length")),
                "unsupported scripted continuation")
    slots = [(i, outcome) for group in groups for i, outcome in enumerate(group, 1)]
    env = configure(client, provider.server_port, resume=not request["fresh"], managed=True, skills=provider.skills,
                    width=max(map(len, groups), default=1))
    env["ITL_FIXTURE_MODE"] = "inspect"
    worker = pi_worker if client == "pi" else opencode_worker
    with locked(LAB / "bindings", trace, fresh=request["fresh"], **settings) as binding:
        last = binding.record.get("last") or {}
        provider.after_compact = last.get("operation") == "compact" and last.get("phase") not in FAILED
        provider.failed_prompt = last.get("promptSha256") if last.get("phase") in FAILED and last["operation"] == "prompt" else None
        tools = []

        def receipt():
            checkpoint = sha256(binding.path.read_bytes())
            persist(binding.path.with_suffix(".settled"), dict(reservation=request["reservation"], checkpoint=checkpoint))
            return checkpoint

        def authorize():
            print(json.dumps(dict(kind="prepared", reservation=request["reservation"])), flush=True)
            require(sys.stdin.buffer.readline() == b"deliver\n", "offline dispatch withheld")
            stop_on_eof(lambda: (binding.record.get("last") or {}).get("attempt") == request["attemptId"])
            return request["attemptId"]

        def submitted(text):
            stamp = sha256(text.encode())
            require(stamp == binding.record["pending"]["promptSha256"], "changed offline prompt")
            print(json.dumps(dict(kind="submitted", sha256=stamp, operation=operation)), flush=True)

        def started(checkpoint, observation):
            require(len(tools) < len(slots) and checkpoint and observation.call
                    and not observation.finished, "unexpected offline tool")
            slot, outcome = slots[len(tools)]
            require(observation.command == policy.inspection(slot), "wrong offline inspection")
            gate = LAB / f"inspect-{slot}"
            tool = digest([binding.record["pending"]["attempt"], observation.call])
            require(tool not in tools and not gate.exists(), "repeated offline tool or unused gate")
            tools.append(tool)
            print(json.dumps(dict(kind="tool", id=tool)), flush=True)
            persist(gate, dict(mode=request["sandbox"], skills=request["skills"], outcome=outcome))

        def confirm(result):
            # The fixture lets only Pi ask twice for one compaction, and waits for the second request.
            expected = ((["compact"], ["compact"] * 2) if operation == "compact"
                        else (["first"] * (2 if retry else 1) + ["result"] * len(groups),))
            require(provider.calls in expected and provider.stage == "idle" and not provider.unexpected,
                    "unexpected offline provider activity")
            if operation == "prompt":
                require(len(tools) == len(slots) and result.finished and not any(LAB.glob("inspect-*"))
                        and tools == [digest([binding.record["last"]["attempt"], r.call]) for r in result.results]
                        and [r.status for r in result.results] == [policy.OUTCOME[c] for _, c in slots],
                        "unmatched offline tool")
            return receipt()

        transcript = Recorder(binding)
        with worker(command, binding, env, skills=provider.skills) as session:
            provider.denied = session.denied_skills if client == "opencode" else ()
            try:
                result = session.run(operation, request["prompt"], submitted=submitted, on_tool=started,
                                     authorize=authorize, timeout=request["timeout"], transcript=transcript)
                # A lost final pipe write must never require a second delivery.
                checkpoint = confirm(result)
            except (KeyboardInterrupt, TimeoutError, ClientFailure) as exc:
                # Closing the pipe can race a normal answer. Preserve the caller's
                # interruption and independently verify how the native turn ended.
                if not session.sent:
                    binding.withdraw()
                if binding.record.get("pending") and getattr(exc, "subtype", "error_timeout") == "error_timeout":
                    with suppress(Problem, OSError, ValueError, KeyError, TypeError, IndexError):
                        session.cancel(transcript)
                last = binding.record.get("last") or {}
                if last.get("attempt") == request["attemptId"]:
                    if last.get("phase") in FAILED:
                        receipt()
                    elif session.settled:
                        confirm(session.settled)
                raise
        print(json.dumps(dict(kind="completed", operation=operation, build=build, tools=tools,
                              results=[dict(status=r.status, exit_code=r.exit_code) for r in result.results],
                              reply=result.reply, compacted=result.compacted, checkpoint=checkpoint,
                              transcriptGap=transcript.gap)), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=PINS)
    parser.add_argument("--archive", type=Path, help="Pinned Linux x64 release archive. Defaults to the scripted client.")
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--managed", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    require(not args.managed or args.inside, "managed requests require the isolated launcher")
    if args.inside:
        isolated()
        with ThreadingHTTPServer(("127.0.0.1", 0), WorkerProvider if args.managed else Provider) as provider:
            provider.stage, provider.calls, provider.unexpected = "idle", [], 0
            threading.Thread(target=provider.serve_forever, daemon=True).start()
            if args.managed:
                try:
                    managed(args.client, provider, args.archive, json.loads(sys.stdin.buffer.readline()))
                except Problem as exc:
                    stage = f" (fixture calls {len(provider.calls)}, unexpected {provider.unexpected})"
                    print(json.dumps(dict(kind="error", subtype=getattr(exc, "subtype", "error_no_result"),
                                          reason=getattr(provider, "failure", str(exc)) + stage)), flush=True)
                return
            result = trial(args.client, provider, args.archive)
    else:
        result = sandbox(args.client, args.archive)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Problem as exc:
        sys.exit(str(exc))
