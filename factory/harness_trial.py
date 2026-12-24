"""Run the same offline continuity trial for OpenCode or Pi inside a disposable Linux namespace."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import uuid
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from factory.base.problem import Problem
from factory.clients.continuity import digest, locked, require
from factory.clients.trial_transport import COMMAND, LAB, TREE, isolated, opencode_worker, pi_worker, reconcile
from factory.harness_fixture import ANSWER, FIRST, SECOND, SUMMARY, Provider, commit, git
from cache_files import atomic_write, sha256

PINS = {
    "opencode": ("2.6.7", "528ca8f31e1260ac12e3a1898227637fec5254fd0286f0b56dbe740b8ba87217"),
    "pi": ("1.11.0", "347e2f9f2a33eca08b60587e227ea9262772bf1f344708a9b7fc31f7d2bcb6ba"),
}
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
        args = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
                "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
                "--symlink", "usr/lib64", "/lib64", "--dev", "/dev", "--proc", "/proc", "--bind", scratch, "/lab",
                "--dir", "/lab/home", "--dir", "/lab/a", "--dir", "/lab/home/.cache/in-the-loop", "--chdir", "/lab/a",
                "--setenv", "HOME", "/lab/home", "--setenv", "TMPDIR", "/lab/home/.cache/in-the-loop",
                "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "LANG", "C.UTF-8"]
        for folder in ("factory", "jobs", "llm-dlc/tools", "lib/tools", "verification/layout.py", "verification/schema"):
            args.extend(["--ro-bind", str(ROOT / folder), "/src/" + folder])
        if archive:
            args.extend(["--ro-bind", str(archive.resolve(strict=True)), "/stock.tar.gz"])
        args.extend(["python3", "-I", "/src/factory/harness_trial.py", client, "--inside"])
        if archive:
            args.extend(["--archive", "/stock.tar.gz"])
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=100,
                                env={"PATH": os.defpath}, check=False)
        require(result.returncode == 0, "isolated trial failed")
        return json.loads(result.stdout)


def executable(client, archive):
    version, expected = PINS[client]
    if archive is None:
        script = ROOT / "factory/clients/harness_standin.py"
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


def configure(client, port):
    PROFILE.mkdir(mode=0o700)
    endpoint = f"http://127.0.0.1:{port}/v1"
    env = dict(os.environ, FIXTURE_PORT=str(port))
    if client == "pi":
        provider = dict(baseUrl=endpoint, api="openai-completions", apiKey="local-" + "fixture",
                        models=[dict(id="local", name="local", contextWindow=32768, maxTokens=1024)])
        (PROFILE / "models.json").write_text(json.dumps(dict(providers=dict(fixture=provider))))
        (PROFILE / "settings.json").write_text(json.dumps(dict(cacheWarming="off", retry=dict(enabled=False),
            compaction=dict(enabled=False, keepRecentTokens=1, reserveTokens=1024))))
    else:
        provider = dict(name="Fixture", package="@opencode/ai/providers/openai-compatible",
                        env=["FIXTURE_LOCAL"], settings=dict(baseURL=endpoint), models={"local": {"name": "local"}})
        config = dict(model="fixture/local", providers=dict(fixture=provider))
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
                fixtureSha256=sha256((ROOT / "factory/harness_fixture.py").read_bytes()), summarySeenOnResume=True,
                provider=provider.calls, network="loopback only", prompts=2, shells=1, jobs=1, commits=1,
                recovered="inbox ID" if client == "opencode" else "entries and active branch",
                evidence="session messages and outcome" if client == "opencode" else "session v3 and RPC settlement",
                scope=json.loads(committed)["submitted"], historyExtended=True, reconciledOffline=True,
                refused=refusals, queueEligible=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=PINS)
    parser.add_argument("--archive", type=Path, help="Pinned Linux x64 release archive. Defaults to the scripted client.")
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.inside:
        isolated()
        with ThreadingHTTPServer(("127.0.0.1", 0), Provider) as provider:
            provider.stage, provider.calls, provider.unexpected = "idle", [], 0
            threading.Thread(target=provider.serve_forever, daemon=True).start()
            result = trial(args.client, provider, args.archive)
    else:
        result = sandbox(args.client, args.archive)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Problem as exc:
        sys.exit(str(exc))
