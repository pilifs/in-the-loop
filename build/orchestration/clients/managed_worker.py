"""Isolated fixture profiles at the agent_client boundary. No ambient provider or live model."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import ExitStack, closing, contextmanager, nullcontext, suppress
from pathlib import Path
from types import SimpleNamespace

from factory.base.problem import Problem
from factory.clients import offline_policy as policy
from factory.clients.continuity import FAILED, digest, persist, require, sync_directory
from cache_files import sha256

ROOT = Path(__file__).resolve().parents[3]
PINS = {
    "opencode": ("2.6.7", "528ca8f31e1260ac12e3a1898227637fec5254fd0286f0b56dbe740b8ba87217"),
    "pi": ("1.11.0", "347e2f9f2a33eca08b60587e227ea9262772bf1f344708a9b7fc31f7d2bcb6ba"),
}


MOVED = re.compile(r'(?:#!.*\n)?"""Moved to ([\w./-]+\.py)\.')


def mounted(root, listed):
    """LISTED, and the places that its files have moved to. For a file that is the one place the table of moves gives it, with the
    package around it. For a whole folder it is what the table gives its tools under build/. Nothing else becomes visible."""
    from factory.base import layout    # on the host only. A worker has neither this table nor another folder to mount

    found = list(listed)
    for name in listed:
        if (root / name).is_dir():
            places = {place for row in (*layout.PLANNED, *layout.SPLIT) if f"{row}/".startswith(name + "/") for place in layout.places(row)[1:]}
            found += sorted(place for place in places if place.startswith("build/") and (root / place).is_dir())
        elif name.endswith(".py") and (moved := MOVED.match((root / name).read_text())):
            require(moved[1] == layout.planned(name), f"{name} moved to a place that is not its own")
            found += [moved[1], f"{moved[1].rpartition('/')[0]}/__init__.py"]
    if any(place.startswith("build/") for place in found):
        found.append(layout.BUILD_ENTRIES[0])
    for name in found[len(listed):]:
        require((root / name).exists(), f"{name} is missing for the offline worker")
    return list(dict.fromkeys(found))


def box(scratch, archive=None, *, managed=False):
    """Common process and filesystem isolation for both offline entry points."""
    args = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
            "--symlink", "usr/lib64", "/lib64", "--dev", "/dev", "--proc", "/proc"]
    sources = ("factory", "jobs", "llm-dlc/tools", "lib/tools", "verification/layout.py", "verification/schema")
    if managed:
        sources = policy.SOURCES
        args.extend(["--tmpfs", "/lab", "--tmpfs", "/lab/a", "--tmpfs", "/src"])
        for folder in ("profile", "bindings"):
            location = Path(scratch) / folder
            require(location.resolve() == location and location.is_dir(), "missing private offline store")
            args.extend(["--bind", str(location), "/lab/" + folder])
    else:
        args.extend(["--bind", scratch, "/lab"])
    args.extend(["--dir", "/lab/home", "--dir", "/lab/a", "--dir", "/lab/home/.cache/in-the-loop", "--chdir", "/lab/a",
            "--setenv", "HOME", "/lab/home", "--setenv", "TMPDIR", "/lab/home/.cache/in-the-loop",
            "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "LANG", "C.UTF-8"])
    for folder in mounted(ROOT, sources):
        args.extend(["--ro-bind", str(ROOT / folder), "/src/" + folder])
    if archive:
        args.extend(["--ro-bind", str(archive.resolve(strict=True)), "/stock.tar.gz"])
    return args


MODEL = "fixture/local"
SCHEMA = "itl-offline-worker/v1"
GRACE = 10  # seconds for the worker to confirm a stop, save its receipt and end its client
VIA = {"opencode": "http", "pi": "rpc"}
CHECK = policy.CHECK


def ask(client, model, **effort):
    """What an offline worker runs for a request by the one rule (harness_rule.decide), or None if it refuses."""
    from factory.clients import harness_policy  # on the host only. A worker decides nothing
    if client not in PINS or not isinstance(model, str):
        return None
    return harness_policy.ask(client, model, requires=(harness_policy.OFFLINE,), **effort)["effective"]


def resolve(client, model):
    found = ask(client, model)
    require(found, "only fixture/local is available offline. Live dispatch is disabled")
    return found["model"]


def plan(client, model, effort, *, skills=(), sandbox="auto"):
    resolve(client, model)
    require(ask(client, model, effort=effort), "the offline fixture supports only low effort")
    require(sandbox in policy.MODES, "unsupported offline sandbox")
    return dict(client=client, model=model, effort=effort, provider="fixture", modelId="local",
                agent="default", billingProfile="offline", sandbox=policy.MODES[sandbox], queueEligible=False,
                skills=policy.selection(skills), policy=2,
                **({"thinking": "off"} if client == "pi" else {"variant": "default"}))


def instructions(client, cwd, skills=()):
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
    selected = policy.selection(skills)
    for name in selected:
        try:
            sources.append(policy.source(cwd, name))
        except (Problem, OSError, RuntimeError):
            problems.append(f"missing, changed or shadowed offline skill {name}")
    return dict(client=client, profile="offline", sources=sources, problems=problems, approved=sorted(policy.APPROVED),
                skills=selected, verification="static", queueEligible=False)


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


@contextmanager
def exclusive(lock):
    with lock.open("a") as guard:
        try:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Problem("offline session is already in use") from None
        yield guard


@contextmanager
def claimed(folder, trace):
    """Hold the session. A neighbour that is clearing abandoned launches can have its lock for a moment. Wait for that only."""
    with ExitStack() as held:
        with (folder / ".reclaim.lock").open("a") as gate:
            fcntl.flock(gate, fcntl.LOCK_SH)
            guard = held.enter_context(exclusive(folder / (trace + ".lock")))
        yield guard


@contextmanager
def provisional(folder, trace):
    """Keep proof of ownership outside the directories mounted in the sandbox."""
    with tempfile.TemporaryDirectory(dir=folder, prefix=f".launch-{trace}-") as scratch:
        os.link(folder / (trace + ".lock"), Path(scratch) / ".owner", follow_symlinks=False)
        yield scratch


def admit_first(stage, store, path, record):
    """Keep both proof links through the move. Remove them before authorizing delivery."""
    intent = stage / ".intent"
    persist(intent, record)
    try:
        os.link(intent, path)
        sync_directory(path.parent)
        os.rename(stage, store)
    except BaseException:
        # A regular launch error must not leave an orphan when the temporary
        # directory exits. SIGKILL instead leaves both links for undo_preflight.
        if intent.exists() and path.is_file() and os.path.samestat(intent.lstat(), path.lstat()):
            path.unlink()
            sync_directory(path.parent)
        raise
    sync_directory(store.parent)
    (store / ".intent").unlink()
    (store / ".owner").unlink()
    sync_directory(store)


def undo_preflight(folder, trace, guard, record):
    """Both original links prove that permission to send was never issued."""
    if (record.get("status") != "pending" or record.get("operation") != "prompt"
            or record.get("attempts") != 1):
        return False
    path = folder.parent / (trace + ".json")
    store = folder / trace
    # A permanent store takes precedence. A stale sibling cannot release it.
    candidates = (store,) if os.path.lexists(store) else folder.glob(f".launch-{trace}-*")
    for stage in candidates:
        intent = stage / ".intent"
        if (stage.is_symlink() or not stage.is_dir() or intent.is_symlink() or not intent.is_file()
                or not (stage / ".owner").is_file()):
            continue
        if (os.path.samestat((stage / ".owner").lstat(), os.fstat(guard.fileno()))
                and os.path.samestat(intent.lstat(), path.lstat())):
            if stage == store:
                # Restore the provisional layout first. A second interruption
                # can then use the same proof or the ordinary staging cleanup.
                stage = folder / f".launch-{trace}-{uuid.uuid4().hex}"
                os.rename(store, stage)
                sync_directory(folder)
            path.unlink()
            sync_directory(path.parent)
            shutil.rmtree(stage)
            return True
    return False


def reclaim_launches(folder):
    """After a killed preflight, discard only owned, unlocked and unbound staging directories."""
    with (folder / ".reclaim.lock").open("a") as gate:
        try:
            fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return  # another launch is starting or already clearing them
        for stage in folder.glob(".launch-*-*"):
            trace = stage.name.removeprefix(".launch-")[:36]
            lock = folder / (trace + ".lock")
            try:
                if (str(uuid.UUID(trace)) != trace or not stage.name.startswith(f".launch-{trace}-")
                        or stage.is_symlink() or not stage.is_dir() or lock.is_symlink() or not lock.is_file()):
                    continue
                with exclusive(lock) as guard:
                    if (os.path.lexists(folder.parent / (trace + ".json")) or os.path.lexists(folder / trace)
                            or not os.path.samestat((stage / ".owner").lstat(), os.fstat(guard.fileno()))):
                        continue
                    shutil.rmtree(stage)
            except (OSError, Problem, ValueError):
                # An active owner, an older format or an uncertain identity is not ours to remove.
                continue


def completion(store, record):
    """Require an exact, durable terminal observation. A ready native binding alone is insufficient."""
    path = store / "bindings" / (record["session"] + ".json")
    receipt = path.with_suffix(".settled")
    require(path.resolve() == path and receipt.resolve() == receipt, "moved offline evidence")
    raw = path.read_bytes()
    private = json.loads(raw)
    checksum = sha256(raw)
    last = private.get("last") or {}
    require(json.loads(receipt.read_bytes()) == dict(reservation=digest(record), checkpoint=checksum)
            and private["session"] == private["trace"] == record["session"] and private["client"] == record["client"]
            and private["native"] and private["state"] == "ready" and not private.get("pending") and private.get("checkpoint")
            and last["attempt"] == record["attemptId"] and last["operation"] == record["operation"]
            and last["promptSha256"] == record["promptSha256"], "unconfirmed offline completion")
    phase = last.get("phase", "settled")
    require(phase in ("settled", *FAILED), "invalid offline completion")
    return checksum, phase


def undo_unbegun(store, path, record):
    """The worker saves its own intent before it sends a later request. Under its lock, a private binding
    with the bytes of the previous turn proves that this one never began."""
    previous = record.get("previous")
    private = store / "bindings" / (record["session"] + ".json")
    if not previous or private.resolve() != private or sha256(private.read_bytes()) != previous["checkpoint"]:
        return False
    persist(path, previous)
    return True


def release_after_error(store, path, record, now, *, stopped=False):
    """The control pipe may already be closed. Trust only the receipt for this reservation."""
    if record["status"] != "pending" or path.resolve() != path or store.resolve() != store:
        return
    with suppress(Problem, OSError, ValueError, KeyError, TypeError, AttributeError):
        with exclusive(store / "bindings" / (record["session"] + ".lock")):
            if json.loads(path.read_bytes()) != record or undo_unbegun(store, path, record):
                return
            checkpoint, phase = completion(store, record)
            if phase in FAILED or stopped:
                ended = dict(record, checkpoint=checkpoint, status="ready", phase=phase, updated=now())
                ended.pop("previous", None)
                persist(path, ended)


def reconcile(client, trace, cwd, state, now):
    """Only read the existing records. Never launch a client to repair an interrupted handoff."""
    folder = state.resolve() / "offline"
    store = folder / trace
    path = state.resolve() / (trace + ".json")
    try:
        with claimed(folder, trace) as guard:
            require(path.resolve() == path and store.resolve() == store, "moved offline binding")
            record = json.loads(path.read_bytes())
            require(record["schema"] == SCHEMA and record["client"] == client and record["session"] == trace
                    and record["folder"] == str(cwd) and record["queueEligible"] is False, "wrong offline binding")
            recovered = record["status"] == "pending"
            if recovered:
                require(record["operation"] in ("prompt", "compact") and str(uuid.UUID(record["attemptId"])) == record["attemptId"],
                        "invalid offline attempt")
                if undo_preflight(folder, trace, guard, record):
                    return dict(client=client, session=trace, status="unstarted", operation="prompt", recovered=True)
                with exclusive(store / "bindings" / (trace + ".lock")):
                    if undo_unbegun(store, path, record):
                        return dict(client=client, session=trace, thread=record["thread"], status="unstarted",
                                    operation=record["operation"], recovered=True)
                    checkpoint, phase = completion(store, record)
                    record.update(checkpoint=checkpoint, status="ready", phase=phase, updated=now())
                    record.pop("previous", None)
                    require(ready(record, state, cwd, trace), "missing offline checkpoint")
                    persist(path, record)
            else:
                require(ready(record, state, cwd, trace), "offline session is not ready")
            return dict(client=client, session=trace, thread=record["thread"], status="ready",
                        operation=record["operation"], recovered=recovered)
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        raise Problem("no verified offline completion to reconcile") from None


def exchange(argv, request, timeout):
    """Wait for permission from the host before either transport can begin delivery."""
    with subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          env={"PATH": os.defpath}, cwd=ROOT) as child:
        yield from exchange_stream(child, request, timeout)


def exchange_stream(child, request, timeout):
    """Give a preflighted child permission to send only after the host has accepted its reservation."""
    deadline, buffer = time.monotonic() + timeout, b""

    def write(raw):
        data = memoryview(raw)
        while data:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([], [child.stdin], [], left)[1]:
                raise TimeoutError
            sent = os.write(child.stdin.fileno(), data)
            data = data[sent:]

    try:
        os.set_blocking(child.stdin.fileno(), False)
        write(json.dumps(request).encode() + b"\n")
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
                row = json.loads(line)
                yield row
                if row["kind"] == "prepared":
                    # Only reached if the host persisted its matching intent.
                    write(b"deliver\n")
        require(not buffer and child.wait(timeout=max(.01, deadline-time.monotonic())) == 0,
                "offline process ended without confirmation")
    finally:
        if child.poll() is None:
            # Closing the control pipe asks the sandbox to cancel the owned request.
            with suppress(OSError):
                child.stdin.close()
            try:
                child.wait(GRACE)
            except subprocess.TimeoutExpired:
                child.kill()


def command_for(store, cwd, client, archive, selected, fresh):
    git = store / "a/.git"
    if fresh:
        for folder in ("profile", "bindings"):
            (store / folder).mkdir(mode=0o700)
        # A read-only, empty Git root. Never mount the checkout's Git metadata.
        (git / "objects").mkdir(parents=True)
        (git / "refs").mkdir()
        (git / "HEAD").write_text("ref: refs/heads/offline\n")
    require(git.resolve() == git and git.is_dir(), "missing offline Git root")
    args = box(str(store), archive, managed=True)
    if selected["skills"]:
        args.extend(["--tmpfs", "/skills"])
    for name in selected["skills"]:
        source = policy.source(cwd, name)
        args.extend(["--ro-bind", str(cwd / source["path"]), str(policy.skill_path(name))])
    if selected["skills"]:
        args.extend(["--remount-ro", "/skills"])
    work = "--tmpfs" if selected["sandbox"] == "workspace-write" else "--dir"
    args.extend(["--remount-ro", "/src", "--tmpfs", "/lab/bin", "--ro-bind", str(git), "/lab/a/.git",
                 "--ro-bind", str(cwd / "CLAUDE.md"), "/lab/a/CLAUDE.md", work, "/lab/a/work", "--remount-ro", "/lab/a",
                 "--remount-ro", "/",
                 "python3", "-I", "/src/build/orchestration/clients/trials/harness_trial.py", client, "--inside", "--managed"])
    if archive:
        args.extend(["--archive", "/stock.tar.gz"])
    return args


def run(args, cwd, state, prompt, *, emit, observer, resume, attempt_path, now, teller=None):
    """One isolated attempt, with only a public handle in the loop's legacy lookup."""
    trace, client = args.session, args.client
    compact = args.command == "compact"
    operation = "compact" if compact else "prompt"
    common = dict(session_id=trace, client=client)
    started = time.monotonic()
    observe = tell = lambda *unused: None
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
        tell("hear", row)

    supplied = False
    admitted = False
    tools = []
    output = "unconfirmed offline attempt"
    subtype = "error_no_result"
    try:
        selected = plan(client, MODEL if compact else args.model, "low" if compact else args.effort,
                        skills=args.skill, sandbox=args.sandbox)
        commands = [] if compact else (args.offline_commands if args.offline_commands is not None else "ok").split(",")
        groups = policy.inspections(commands, stock=bool(args.archive))
        slots = [(policy.inspection(i), outcome) for group in groups for i, outcome in enumerate(group, 1)]
        if not compact:
            require(prompt.strip(), "a turn needs a text")
            require(not prompt.lstrip().startswith("/skill:"), "the fixture cannot invoke a skill command")
            require(args.compact_at is None, "automatic compaction is not available offline")
        stamp = sha256(prompt.encode())  # before anything is created for a text that cannot be delivered
        timeout = args.timeout if compact else 90
        require(0 < timeout <= 900, "invalid offline deadline")
        require(shutil.which("bwrap", path=os.defpath), "offline isolation requires bubblewrap")
        check = instructions(client, cwd, args.skill)
        require(not check["problems"], ", ".join(check["problems"]))
        doc = check["sources"][0]["sha256"]
        build = build_of(client, args.archive)
        folder = state / "offline"
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
        reclaim_launches(folder)
        store = folder / trace
        path = state / (trace + ".json")
        with claimed(folder, trace) as guard, ExitStack() as final:
            before = resume(trace, cwd)
            selection = dict(schema=SCHEMA, session=trace, folder=str(cwd), build=build, instructionsSha256=doc, **selected)
            if before:
                require(all(before.get(k) == v for k, v in selection.items()), "changed offline session selection")
                if undo_preflight(folder, trace, guard, before):
                    before = resume(trace, cwd)  # recheck a caller's required original thread
            if before:
                require(ready(before, state, cwd, trace), "offline session needs reconciliation")
                # The stock clients can refuse this. Asked after the attempt is pending, their answer would block the session.
                require(not compact or before["operation"] != "compact" or before.get("phase") in FAILED,
                        "already compacted, with no turn since")
                thread = before["thread"]
            else:
                require(not compact and not args.require_thread, "no bound offline session to resume")
                require(not os.path.lexists(path) and not os.path.lexists(store), "missing or invalid offline binding")
                thread = str(uuid.uuid4())
            number = (before or {}).get("attempts", 0) + 1
            attempt = attempt_path(trace, cwd, number)
            worker_attempt = uuid.uuid4()
            common.update(model=MODEL, attempt=str(attempt), thread_id=thread)
            given = dict(client=client, model=MODEL, effort=selected["effort"], started=now(),
                         commands=commands, workerAttempt=worker_attempt.hex,
                         prompt=dict(sha256=stamp, chars=len(prompt)), resumed=thread if before else None,
                         operation=operation, selection=selected, build=build, instructionsSha256=doc)
            persist(attempt.with_suffix(".given.json"), given)
            turn = SimpleNamespace(client=client, session=trace, cwd=cwd, attempt=attempt, observed=worker_attempt.hex)
            if not compact:
                observe = observer(dict(os.environ), turn, number, given, None, prompt=prompt)
                observe("policy", client, [], args.sandbox, False, None)
            if teller:
                tell = teller(turn, number, given)
            record = dict(selection, thread=thread, attempts=number, attempt=str(attempt), status="pending", commands=commands,
                          operation=operation, updated=now(), attemptId=str(worker_attempt), promptSha256=stamp,
                          **({"previous": before} if before else {}))
            request = dict(session=trace, thread=thread, fresh=before is None, prompt=prompt, operation=operation,
                           build=build, instructionsSha256=doc, reservation=digest(record),
                           attemptId=record["attemptId"], timeout=timeout, skills=selected["skills"],
                           sandbox=selected["sandbox"], policy=selected["policy"], commands=commands)
            done = None
            # A fresh private store stays provisional through isolation, client startup and native preflight.
            # On a failed launch there is no prompt intent and no new binding to get stuck behind.
            stage = nullcontext(store) if before else provisional(folder, trace)
            with stage as scratch, interruptible():
                argv = command_for(Path(scratch).resolve(), cwd, client, args.archive, selected, not before)
                with closing(exchange(argv, request, timeout)) as rows:
                    for row in rows:
                        kind = row["kind"]
                        require(done is None, "conflicting offline results")
                        if kind == "prepared":
                            require(not admitted and row["reservation"] == request["reservation"],
                                    "unmatched offline preflight")
                            def recover(kind, error, traceback):
                                stopped = isinstance(error, (KeyboardInterrupt, TimeoutError, subprocess.TimeoutExpired))
                                release_after_error(store, path, record, now, stopped=stopped or subtype == "error_timeout")
                            final.push(recover)  # a stop can strike while the intent is being saved
                            if before:
                                persist(path, record)
                            else:
                                admit_first(Path(scratch), store, path, record)
                            admitted = True
                            tell("launched")
                            continue
                        if kind == "error":
                            require(row["subtype"] in ("error_authentication", "error_quota", "error_no_run",
                                    "error_cancelled", "error_timeout", "error_provider", "error_no_result"),
                                    "unknown offline failure")
                            subtype = row["subtype"]
                            raise Problem(row["reason"])
                        require(admitted, "offline dispatch before preflight")
                        if kind == "submitted":
                            require(not supplied and row["sha256"] == stamp and row["operation"] == operation,
                                    "wrong offline delivery")
                            supplied = True
                            observe("supplied", VIA[client], stamp)
                            observe("binding", thread)
                            send(dict(common, type="system", subtype="init", cwd=str(cwd)))
                        elif kind == "tool":
                            require(supplied and len(tools) < len(slots) and isinstance(row["id"], str)
                                    and len(row["id"]) == 64 and all(t["id"] != row["id"] for t in tools),
                                    "unexpected offline tool")
                            tool = dict(type="command_execution", id=row["id"])
                            tools.append(tool)
                            observe("item", "item.started", tool)
                            block = dict(type="tool_use", name="Bash", id=row["id"], input=dict(command=slots[len(tools)-1][0]))
                            send(dict(common, type="assistant", message=dict(role="assistant", content=[block])))
                        elif kind == "completed":
                            require(supplied and row["operation"] == operation and row["build"] == build,
                                    "unmatched offline completion")
                            require(row["tools"] == [t["id"] for t in tools] and len(tools) == len(slots)
                                    and len(row["results"]) == len(slots)
                                    and all(set(r) == {"status", "exit_code"}
                                            and r["status"] == policy.OUTCOME[c]
                                            and (r["exit_code"] is None or type(r["exit_code"]) is int)
                                            for r, (_, c) in zip(row["results"], slots))
                                    and row["compacted"] is compact
                                    and (compact or row["reply"].strip()),
                                    "incomplete offline result")
                            done = row
                        else:
                            raise Problem("unexpected offline record")
            require(done, "no confirmed offline result")
            require(completion(store.resolve(), record) == (done["checkpoint"], "settled"), "changed private checkpoint")
            if done.get("transcriptGap"):
                print("offline transcript has a gap", file=sys.stderr)
                common["transcriptGap"] = True
            record.update(checkpoint=done["checkpoint"], status="ready", updated=now())
            record.pop("previous", None)
            persist(path, record)
            if compact:
                send(dict(common, type="system", subtype="compact_boundary", compact_metadata={"trigger": "manual"}))
                output = "compacted"
            else:
                output = done["reply"]
                # The loop's existing turn reader needs each tool closed before
                # the final answer. Keep command output in private capture.
                blocks = [dict(type="tool_result", tool_use_id=t["id"], content="",
                               is_error=r["status"] != "completed")
                          for t, r in zip(tools, done["results"], strict=True)]
                send(dict(common, type="user", message=dict(role="user", content=blocks)))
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
    amounts = dict(usage=None, total_cost_usd=None, turn_cost_usd=None)
    if admitted:
        from factory.clients.offline_transcript import result_fields
        amounts = result_fields(client, trace, cwd, state, record["attemptId"])
    recorded = amounts.get("tool_results", [])
    if not code:
        # A gap in optional capture cannot turn a verified failure into a successful command.
        amounts["tool_results"] = done["results"]
    if supplied:
        results = amounts.get("tool_results", [])
        for position, result in enumerate(results, 1):
            index = result.get("call", position) - 1
            if 0 <= index < len(tools):
                observe("item", "item.completed", dict(tools[index], status=result["status"], exit_code=result["exit_code"]))
        # Only results read back from a complete checkpoint can bind a tool to this delivery.
        # Several calls of one message share a checkpoint, so they stay without a link.
        if (tools and len(recorded) == len(tools) == len(commands)
                and all(r["status"] in ("completed", "failed") for r in recorded)):
            observe("worker_checkpoint", state, record["attemptId"])
        observe("finished", code, subtype)
    else:
        observe("failed")
    if not admitted:
        tell("not_started")
    send(dict(common, type="result", subtype=subtype, is_error=bool(code), result=output,
              duration_ms=int((time.monotonic()-started)*1000), **amounts))
    tell("ended", code, subtype, None, subtype == "error_cancelled")
    return code
