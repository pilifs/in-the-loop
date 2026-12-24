"""Isolated fixture profiles at the agent_client boundary. No ambient provider or live model."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from factory.base.problem import Problem
from factory.clients.continuity import persist, require
from cache_files import sha256

ROOT = Path(__file__).resolve().parents[2]
PINS = {
    "opencode": ("2.6.7", "528ca8f31e1260ac12e3a1898227637fec5254fd0286f0b56dbe740b8ba87217"),
    "pi": ("1.11.0", "347e2f9f2a33eca08b60587e227ea9262772bf1f344708a9b7fc31f7d2bcb6ba"),
}


def box(scratch, archive=None):
    """Common process and filesystem isolation for both offline entry points."""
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
    return args


MODEL = "fixture/local"
SCHEMA = "itl-offline-worker/v1"
VIA = {"opencode": "http", "pi": "rpc"}
CHECK = "python3 -I /src/factory/harness_fixture.py --inspect"


def resolve(client, model):
    require(client in PINS and model == MODEL, "only fixture/local is available offline. Live dispatch is disabled")
    return MODEL


def plan(client, model, effort):
    resolve(client, model)
    require(effort == "low", "the offline fixture supports only low effort")
    return dict(client=client, model=model, effort=effort, provider="fixture", modelId="local",
                agent="default", billingProfile="offline", sandbox="read-only", queueEligible=False,
                **({"thinking": "off"} if client == "pi" else {"variant": "default"}))


def instructions(client, cwd):
    problems, sources = [], []
    for name in ("AGENTS.md", "AGENTS.override.md"):
        if os.path.lexists(cwd / name):
            problems.append(f"{name} shadows CLAUDE.md")
    doc = cwd / "CLAUDE.md"
    try:
        if doc.is_symlink() or not doc.is_file() or not doc.stat().st_size:
            raise ValueError
        raw = doc.read_bytes()
        if not raw.decode().strip():
            raise ValueError
        sources.append(dict(path=doc.name, sha256=sha256(raw), bytes=len(raw)))
    except (OSError, ValueError):
        problems.append("expected a nonempty, regular UTF-8 CLAUDE.md in the selected worktree")
    return dict(client=client, profile="offline", sources=sources, problems=problems,
                skills=[], verification="static", queueEligible=False)


def build_of(client, archive):
    if not archive:
        script = Path(__file__).with_name("harness_standin.py")
        return dict(kind="stand-in", sha256=sha256(script.read_bytes()))
    version, expected = PINS[client]
    require(archive.is_file(), "missing offline release archive")
    with archive.open("rb") as src:
        require(hashlib.file_digest(src, "sha256").hexdigest() == expected, "wrong stock archive")
    return dict(kind="stock", version=version, archiveSha256=expected)


def ready(bound, state, cwd, trace):
    if (not bound or bound.get("schema") != SCHEMA or bound.get("status") != "ready"
            or bound.get("session") != trace):
        return False
    try:
        if str(uuid.UUID(trace)) != trace or str(uuid.UUID(bound["thread"])) != bound["thread"]:
            return False
        store = state.resolve() / "offline" / trace
        path = store / "bindings" / (trace + ".json")
        if (bound["folder"] != str(cwd) or path.resolve() != path or not (store / "profile").is_dir()
                or sha256(path.read_bytes()) != bound["checkpoint"]):
            return False
        return True
    except (KeyError, ValueError, TypeError, AttributeError, OSError):
        return False


@contextmanager
def interruptible():
    def stop(signum, frame):
        raise KeyboardInterrupt

    old = signal.signal(signal.SIGTERM, stop)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, old)


def exchange(argv, request, tmp, timeout):
    """Yield only the isolated adapter's JSON records. No inherited accounts, hooks or journal handles."""
    with tempfile.TemporaryFile(dir=tmp) as payload:
        payload.write(json.dumps(request).encode())
        payload.seek(0)
        with subprocess.Popen(argv, stdin=payload, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              env={"PATH": os.defpath}, cwd=tmp) as child:
            deadline, buffer = time.monotonic() + timeout, b""
            try:
                while True:
                    left = deadline - time.monotonic()
                    if left <= 0 or not select.select([child.stdout], [], [], left)[0]:
                        raise TimeoutError
                    chunk = os.read(child.stdout.fileno(), 65536)
                    if not chunk:
                        break
                    buffer += chunk
                    require(len(buffer) <= 1 << 20, "oversized offline response")
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        yield json.loads(line)
                require(not buffer and child.wait(timeout=max(.01, deadline-time.monotonic())) == 0,
                        "offline process ended without confirmation")
            finally:
                if child.poll() is None:
                    child.kill()


def command_for(store, cwd, tmp, client, archive):
    args = box(str(store), archive)
    args.extend(["--bind", str(tmp), "/lab/home/.cache/in-the-loop", "--tmpfs", "/lab/bin",
                 "--ro-bind", str(cwd / "CLAUDE.md"), "/lab/a/CLAUDE.md",
                 "python3", "-I", "/src/factory/harness_trial.py", client, "--inside", "--managed"])
    if archive:
        args.extend(["--archive", "/stock.tar.gz"])
    return args


def run(args, cwd, state, prompt, *, emit, observer, resume, attempt_path, now):
    """One isolated attempt, with only a public handle in the loop's legacy lookup."""
    trace, client = args.session, args.client
    compact = args.command == "compact"
    operation = "compact" if compact else "prompt"
    common = dict(session_id=trace, client=client)
    started = time.monotonic()
    observe = lambda *unused: None
    attempt = None

    def send(row):
        if attempt:
            try:
                fd = os.open(attempt, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, "w") as out:
                    print(json.dumps(row), file=out)
            except OSError:
                print("offline progress log unavailable", file=sys.stderr)
        emit(row)

    supplied = False
    output = "unconfirmed offline attempt"
    subtype = "error_no_result"
    try:
        selected = plan(client, MODEL if compact else args.model, "low" if compact else args.effort)
        if not compact:
            require(prompt.strip(), "a turn needs a text")
            require(args.sandbox in ("auto", "read-only"), "offline workers support read-only access only")
            require(args.compact_at is None, "automatic compaction is not available offline")
        stamp = sha256(prompt.encode())  # before anything is created for a text that cannot be delivered
        timeout = args.timeout if compact else 90
        require(0 < timeout <= 900, "invalid offline deadline")
        require(shutil.which("bwrap", path=os.defpath), "offline isolation requires bubblewrap")
        check = instructions(client, cwd)
        require(not check["problems"], ", ".join(check["problems"]))
        doc = check["sources"][0]["sha256"]
        build = build_of(client, args.archive)
        folder = state / "offline"
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
        store = folder / trace
        path = state / (trace + ".json")
        with (folder / (trace + ".lock")).open("a") as guard:
            try:
                fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Problem("offline session is already in use") from None
            before = resume(trace, cwd)
            selection = dict(schema=SCHEMA, session=trace, folder=str(cwd), build=build, instructionsSha256=doc, **selected)
            if before:
                require(all(before.get(k) == v for k, v in selection.items()), "changed offline session selection")
                require(ready(before, state, cwd, trace), "offline session needs reconciliation")
                # The stock clients can refuse this. Asked after the attempt is pending, their answer would block the session.
                require(not compact or before["operation"] != "compact", "already compacted, with no turn since")
                thread = before["thread"]
            else:
                require(not compact and not args.require_thread, "no bound offline session to resume")
                require(not os.path.lexists(path) and not os.path.lexists(store), "missing or invalid offline binding")
                store.mkdir(mode=0o700)
                thread = str(uuid.uuid4())
            number = (before or {}).get("attempts", 0) + 1
            attempt = attempt_path(trace, cwd, number)
            common.update(model=MODEL, attempt=str(attempt), thread_id=thread)
            given = dict(client=client, model=MODEL, effort=selected["effort"], started=now(),
                         prompt=dict(sha256=stamp, chars=len(prompt)), resumed=thread if before else None,
                         operation=operation, selection=selected, build=build, instructionsSha256=doc)
            persist(attempt.with_suffix(".given.json"), given)
            if not compact:
                observe = observer(dict(os.environ), SimpleNamespace(client=client, session=trace, cwd=cwd),
                                   number, given, None, prompt=prompt)
                observe("policy", client, [], args.sandbox, False, None)
            record = dict(selection, thread=thread, attempts=number, attempt=str(attempt), status="pending",
                          operation=operation, updated=now())
            request = dict(session=trace, thread=thread, fresh=before is None, prompt=prompt, operation=operation,
                           build=build, instructionsSha256=doc)
            done = tool = None
            scratch = Path.home() / ".cache/in-the-loop"
            scratch.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=scratch) as tmp, interruptible():
                argv = command_for(store.resolve(), cwd, tmp, client, args.archive)
                persist(path, record)
                for row in exchange(argv, request, tmp, timeout):
                    kind = row["kind"]
                    require(done is None, "conflicting offline results")
                    if kind == "error":
                        require(row["subtype"] in ("error_authentication", "error_quota", "error_no_run",
                                "error_cancelled", "error_timeout", "error_provider", "error_no_result"),
                                "unknown offline failure")
                        subtype = row["subtype"]
                        raise Problem(row["reason"])
                    if kind == "submitted":
                        require(not supplied and row["sha256"] == stamp and row["operation"] == operation,
                                "wrong offline delivery")
                        supplied = True
                        observe("supplied", VIA[client], stamp)
                        observe("binding", thread)
                        send(dict(common, type="system", subtype="init", cwd=str(cwd)))
                    elif kind == "tool":
                        require(supplied and not compact and not tool and isinstance(row["id"], str)
                                and len(row["id"]) == 64, "unexpected offline tool")
                        tool = dict(type="command_execution", id=row["id"])
                        observe("item", "item.started", tool)
                        block = dict(type="tool_use", name="Bash", id=row["id"], input=dict(command=CHECK))
                        send(dict(common, type="assistant", message=dict(role="assistant", content=[block])))
                    elif kind == "completed":
                        require(supplied and row["operation"] == operation and row["build"] == build,
                                "unmatched offline completion")
                        require((compact and row["compacted"] is True and row["tool"] is None) or
                                (not compact and not row["compacted"] and tool and row["tool"] == tool["id"]
                                 and row["reply"].strip()),
                                "incomplete offline result")
                        done = row
                    else:
                        raise Problem("unexpected offline record")
            require(done, "no confirmed offline result")
            private = store / "bindings" / (trace + ".json")
            require(sha256(private.read_bytes()) == done["checkpoint"], "changed private checkpoint")
            record.update(checkpoint=done["checkpoint"], status="ready", updated=now())
            persist(path, record)
            if compact:
                send(dict(common, type="system", subtype="compact_boundary", compact_metadata={"trigger": "manual"}))
                output = "compacted"
            else:
                observe("item", "item.completed", dict(tool, status="completed"))
                output = done["reply"]
                send(dict(common, type="assistant", message=dict(role="assistant", content=[dict(type="text", text=output)])))
            subtype = "success"
    except (TimeoutError, subprocess.TimeoutExpired):
        subtype, output = "error_timeout", "offline attempt timed out"
    except KeyboardInterrupt:
        subtype, output = "error_cancelled", "offline attempt interrupted"
    except Problem as error:
        output = str(error)
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        output = "offline attempt could not be verified"
    code = int(subtype != "success")
    if supplied:
        observe("finished", code, subtype)
    else:
        observe("failed")
    send(dict(common, type="result", subtype=subtype, is_error=bool(code), result=output,
              duration_ms=int((time.monotonic()-started)*1000), usage=None, total_cost_usd=None, turn_cost_usd=None))
    return code
